import dataclasses
import json
import math
import re
import subprocess
import zipfile
from pathlib import Path
import pytest
from work.boards import perf, pcbspec
from work.pad import pcb_ctrl as pcb, boards as pb
from work.pad.tests.test_boards import CTRL_ALIAS
from work.dock.tests.test_pcb import _READ, _gap, _rgap, _hit, _seg
from work import build_pcb as build, circuit_data as cd

HW = Path(__file__).resolve().parents[3]
# 실크에서 숨긴 이름(자리가 없거나 남의 패드가 1 mm 안쪽으로 더 가까움). 1:1 PDF의 Fab 이름으로 찾는다.
# 2.54 간격 J_SIG 줄(바로 위 RL 패드)과 판 끝 전선 패드(DGND·D0·3V3M·ADP)는 1 mm 차이 나는 자리가 없다
HIDDEN = {'DGND', 'D0', 'SIG0', 'SIG2', 'SIG4', 'SIG5', 'SIG6', '3V3M', 'ADP'}
# Waveshare ESP32-S3-Zero 공식 치수도(files.waveshare.com/wiki/ESP32-S3-Zero/ESP32-S3-Zero-2D-size.jpg 밑면,
# waveshare.com/w/upload/e/e0/ESP32-S3-Zero_02.jpg 윗면): 18.00 × 23.50, 핀 구멍 두 줄 15.24, 2.54 간격, 첫 핀은 USB 끝에서 1.59.
# 윗면 USB를 위로 두고 왼쪽 줄 5V·GND·3V3·1~6, 오른쪽 줄 TX(43)·RX(44)·13~7
W, L, ROWS15, FIRST = 18.0, 23.5, 15.24, 1.59
ROW_5V = ['5V', 'GND', '3V3', 'GPIO1', 'GPIO2', 'GPIO3', 'GPIO4', 'GPIO5', 'GPIO6']
ROW_TX = ['GPIO43', 'GPIO44', 'GPIO13', 'GPIO12', 'GPIO11', 'GPIO10', 'GPIO9', 'GPIO8', 'GPIO7']
# 밑면 패드 Ø1.43 한 줄: USB 끝에서 45가 8.79, 17이 23.50 − 3.56, 그 사이 일곱 칸. TX 쪽 긴 변에서 3.63
BOTTOM = ['GPIO45', 'GPIO42', 'GPIO41', 'GPIO40', 'GPIO39', 'GPIO38', 'GPIO18', 'GPIO17']
B_FIRST, B_LAST, B_EDGE, B_D = 8.79, 23.5 - 3.56, 3.63, 1.43
LEAD_NET = {'GPIO41': 'DATA2', 'GPIO40': 'DATA3', 'GPIO38': 'ADAPTER_N', 'GPIO17': 'LED_EN'}     # 06 3절 인출선


def _zero():
    return next(p for p in pcb.spec()['parts'] if p['ref'] == 'U-P1')


def _bottom_pads(z):
    """치수도의 밑면 패드 중심(KiCad). Zero 몸체: USB 끝 = 작은 x, TX 줄 = 작은 y(6행)."""
    x0, y0, _, _ = z['flat_body']
    step = (B_LAST - B_FIRST) / (len(BOTTOM) - 1)
    return {n: (x0 + B_FIRST + i * step, y0 + B_EDGE) for i, n in enumerate(BOTTOM)}


def test_ctrl_is_not_mirrored():
    s = pcb.spec(); w = {x['ref']: (x['x'], x['y']) for x in s['wires']}
    assert w['J_DGND'] == pytest.approx((1.27, 6.35)) and w['J_ADP'] == pytest.approx((80.01, 11.43))


def test_ctrl_zero_has_no_copper_at_5v_and_gpio6():
    at = [(q['x'], q['y']) for q in _zero()['custom']]
    for c in ((3, 0), (11, 0)):
        k = pcbspec.to_kicad(10, 2.54 * c[0], 2.54 * c[1])
        assert all(math.dist(k, a) > 1.0 for a in at)


def test_zero_pads_follow_the_official_drawing():
    """캐스텔레이션 줄 핀 구멍은 치수도 자리 그대로(0.01 안), 5V·GPIO6만 없음. 끌어내림 구멍 4개는 06 3절 자리·넷."""
    z = _zero()
    x0, y0, x1, y1 = z['flat_body']
    assert (x1 - x0, y1 - y0) == pytest.approx((L, W), abs=0.01)
    at = {q['num']: q for q in z['custom']}
    want = {}
    for i, n in enumerate(ROW_5V):
        want[n] = (x0 + FIRST + 2.54 * i, y1 - (W - ROWS15) / 2)
    for i, n in enumerate(ROW_TX):
        want[n] = (x0 + FIRST + 2.54 * i, y0 + (W - ROWS15) / 2)
    del want['5V'], want['GPIO6']
    bp = _bottom_pads(z)
    lead = {n: bp[n] for n in LEAD_NET}
    tabs = {q['num'] for q in z['custom'] if q['num'].startswith('TAB')}
    assert set(at) == set(want) | set(lead) | tabs and len(tabs) == len(TABS)
    for n, xy in want.items():
        assert (at[n]['x'], at[n]['y']) == pytest.approx(xy, abs=0.01), n
        assert at[n]['drill'] == pcb.PIN_DRILL and at[n]['w'] == pcb.PIN_PAD
    for n, xy in lead.items():
        assert (at[n]['x'], at[n]['y']) == pytest.approx(xy, abs=0.01), n          # 제 밑면 패드 바로 밑
        assert at[n]['drill'] == pcb.LEAD_DRILL == 0.7 and at[n]['w'] == pcb.LEAD_PAD == 1.1      # 링 0.2
    assert {n: at[n]['net'] for n in lead} == LEAD_NET
    assert at['GND']['net'] == 'GND' and at['3V3']['net'] == '3V3S'
    assert z['side'] == 'F' and z['h'] <= 6.4 and 'U-P1' in pcb.spec()['fixed']


# USB-C 껍데기 다리 도금 긴 구멍 테 바깥(치수도 밑면 그림 픽셀 측정, 28.3 px/mm): (USB 끝에서, TX 쪽 긴 변에서) mm
TABS = [((0.35, 2.43), (4.02, 5.22)), ((0.39, 2.43), (12.74, 13.87)), ((4.30, 6.77), (4.13, 5.22)), ((4.30, 6.77), (12.74, 13.91))]


def test_zero_tab_reliefs_cover_the_usb_shell_tabs():
    """다리 테(긴 구멍 원기둥 모양)마다 비도금 구멍 하나: 가운데가 테 가운데, 지름 ≥ 테 긴 쪽 + 2·0.3(긴 구멍을 다 덮음),
    구리 없음(drill = w, 넷 없음), USB 플러그 면 A 금지 사각형 밖, Zero 외형 안."""
    z = _zero()
    x0, y0, x1, y1 = z['flat_body']
    holes = [q for q in z['custom'] if q['num'].startswith('TAB')]
    usb = next(k['rect'] for k in pcb.spec()['keepouts'] if k['why'] == 'USB 플러그')
    for (u0, u1), (v0, v1) in TABS:
        c = (x0 + (u0 + u1) / 2, y0 + (v0 + v1) / 2)
        (q,) = [q for q in holes if math.dist((q['x'], q['y']), c) < 0.05]
        assert q['drill'] == q['w'] == q['h'] and q['net'] is None and q['shape'] == 'circle'
        assert q['w'] / 2 >= max(u1 - u0, v1 - v0) / 2 + 0.3 - 1e-6
        assert q['x'] - q['w'] / 2 > usb[2] and x0 <= q['x'] - q['w'] / 2 and q['x'] + q['w'] / 2 <= x1
        assert y0 <= q['y'] - q['w'] / 2 and q['y'] + q['w'] / 2 <= y1


def test_lead_out_holes_under_their_own_pads():
    """끌어내림 구멍은 제 밑면 패드 바로 밑. 밑면 패드 8개(쓰는 것·안 쓰는 것) 모두 Zero의 다른 넷·넷 없는 구리 패드에서
    0.25 이상(명세. 보드 전체 구리는 아래 보드 시험)."""
    z = _zero()
    bp = _bottom_pads(z)
    cu = [(q['net'], q['x'], q['y'], q['w'] / 2) for q in z['custom'] if q['w'] > (q['drill'] or 0)]
    for n, c in bp.items():
        gap = min(math.dist(c, (x, y)) - r - B_D / 2 for net, x, y, r in cu if net != LEAD_NET.get(n, '-'))
        assert gap >= 0.25, (n, gap)
    for n, net in LEAD_NET.items():
        (q,) = [q for q in z['custom'] if q['num'] == n]
        assert math.dist(bp[n], (q['x'], q['y'])) < 0.01 and q['net'] == net
    # 납땜 면 B에서 손으로 선을 다는 끌어내림 링(DATA2·DATA3이 1.593 간격으로 이웃)끼리 0.49 이상
    rings = [q for q in z['custom'] if q['num'] in LEAD_NET]
    gaps = [math.dist((a['x'], a['y']), (b['x'], b['y'])) - (a['w'] + b['w']) / 2 for i, a in enumerate(rings) for b in rings[i + 1:]]
    assert min(gaps) >= 0.49, round(min(gaps), 3)


def test_ctrl_antenna_and_usb_zones_are_copper_keepouts():
    # 안테나: 면 A·B 모두 copper, USB 플러그: 면 A copper, Zero 몸체 아래 면 A: route 금지(자기 패드·끌어내림 구멍 빼고)
    s = pcb.spec()
    k = {(x['layer'], x['why'], x['kind']): x['rect'] for x in s['keepouts']}
    mm = lambda c0, r0, c1, r1: pcbspec.rect_to_kicad(10, (2.54 * c0, 2.54 * r0, 2.54 * c1, 2.54 * r1))
    for f, c0, r0, c1, r1, why in pb.CTRL_KEEPOUT:
        assert k[(pcbspec.LAYER[f], why, 'copper')] == pytest.approx(mm(c0, r0, c1, r1)), (f, why)
    assert k[('F', '안테나', 'copper')] == pytest.approx([30.8102, 12.446, 36.068, 25.527])
    assert k[('B', '안테나', 'copper')] == pytest.approx([28.9052, 14.478, 36.068, 25.527])
    assert k[('F', 'USB 플러그', 'copper')] == pytest.approx([0.0, 9.906, 7.2898, 25.4])
    zb = [r for (f, why, kind), r in k.items() if f == 'F' and kind == 'route' and why.startswith('Zero')]
    assert zb == [pytest.approx(mm(*pb.ZERO_BOX))] and zb[0] == pytest.approx(_zero()['flat_body'])
    no_cu = sorted(r for (f, why, kind), r in [((x['layer'], x['why'], x['kind']), x['rect']) for x in s['keepouts']]
                   if why.startswith('5V'))
    assert no_cu == [pytest.approx([x - 1, 23.13, x + 1, 25.13]) for x in (8.89, 29.21)]
    assert all(x['layer'] == 'B' and x['kind'] == 'route' for x in s['keepouts'] if x['why'].startswith('5V'))


def test_ctrl_standoff_squares():
    """받침 돌기 5곳(판 좌표, 06 8절) → KiCad kx = X − 15.0, ky = 25.9 − Y. 면 B 한 변 4.0(돌기 Ø3 + 0.5) 라우터 금지."""
    s = pcb.spec()
    sq = sorted(x['rect'] for x in s['keepouts'] if x['why'] == '받침 돌기')
    assert all(x['layer'] == 'B' and x['kind'] == 'route' for x in s['keepouts'] if x['why'] == '받침 돌기')
    c = [(3.40, 22.00), (79.10, 23.20), (10.30, 4.90), (78.70, 2.60), (48.90, 17.20)]
    assert sq == [pytest.approx([x - 2, y - 2, x + 2, y + 2]) for x, y in sorted(c)]


def test_footprints_match_the_bought_parts():
    """다리 간격(데이터시트): 1/4 W 축 7.62(만능기판 3칸), TDK FG18 2.5 ± 0.8·다리 Ø0.5 +0.10(카탈로그 22/32쪽),
    삼영 KMG Ø5 F 2.0·Ø0.5(KMG 데이터시트 DIMENSIONS). 눕힌 FG18·KMG는 flat_body = 만능기판 몸체."""
    s = pcb.spec()
    p = {x['ref']: x for x in s['parts']}
    for r in [f'RL{k}' for k in range(7)] + ['RF', 'RA3']:
        assert (p[r]['lib'], p[r]['fp']) == ('Resistor_THT', 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'), r
        assert p[r]['courtyard'] is None, r                                # 라이브러리 마당 그대로(아래 시험이 크기를 본다)
    for r in [f'CF{k}' for k in range(7)] + ['C-MF']:
        assert (p[r]['lib'], p[r]['fp']) == ('Capacitor_THT', 'C_Rect_L4.0mm_W2.5mm_P2.50mm') and p[r]['flat_body'], r
    a, b = p['C-MB']['custom']                                       # 직접 만든 패드, 패드 1(네모) = +
    assert (a['num'], a['net'], a['shape'], b['num'], b['net'], b['shape']) == ('1', '3V3M', 'rect', '2', 'GND', 'circle')
    assert math.dist((a['x'], a['y']), (b['x'], b['y'])) == pytest.approx(2.0) and a['drill'] == b['drill'] == 0.8
    assert p['C-MB']['flat_body'] and p['C-MB']['move'] == [0, 0, 0]
    assert s['rules']['width'] == {'3V3S': 0.5, '3V3M': 0.5, 'GND': 0.5, '*': 0.3}


def test_spec_keeps_perfboard_outline_wires_and_nets():
    """외형·외부 전선 17곳(면 A에서 넣는 스루홀 1.0/1.8)·넷이 만능기판 그대로이고, 넷이 회로 원본과 같다."""
    s = pcb.spec()
    assert s['outline'] == [[0, 0], [81.28, 0], [81.28, 25.4], [0, 25.4]]
    b = pb.ctrl_board()
    net_of = {m: n for n, ms in pb.CTRL_NETS.items() for m in ms}
    wires = [p for p in b.parts if p.pkg == 'WIRE']
    assert len(s['wires']) == len(wires) == 17
    w = {x['ref']: x for x in s['wires']}
    for p in wires:
        x, y = pcbspec.to_kicad(10, *perf.hole_mm(p.pins['']))
        assert (w[p.ref]['x'], w[p.ref]['y']) == pytest.approx((x, y)) and w[p.ref]['net'] == net_of[p.ref]
        assert (w[p.ref]['side'], w[p.ref]['smd'], w[p.ref]['w'], w[p.ref]['drill']) == ('F', False, 1.8, 1.0)
    got = {}
    for q in s['parts']:
        src = next(p for p in b.parts if p.ref == q['ref'])
        names = list(q['pads']) if q['ref'] == 'U-P1' else list(src.pins)     # Zero 패드 번호 = 핀 이름
        for (k, net), n in zip(q['pads'].items(), names):
            got.setdefault(net, set()).add(perf.pin_name(src, n))
    for r, x in w.items():
        got.setdefault(x['net'], set()).add(r)
    want = {n: {m for m in ms if not m.startswith('V')} for n, ms in pb.CTRL_NETS.items()}
    assert got == {n: ms for n, ms in want.items() if ms}
    on = [f'RL{k}' for k in range(7)] + [f'CF{k}' for k in range(7)] + ['RF', 'RA3', 'C-MB', 'C-MF', 'U-P1']
    assert perf.schematic_mismatch(dataclasses.replace(b, nets=got), cd.P, CTRL_ALIAS, expect=on) == []


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    """빌드를 한 번 돌린 출력 폴더(저장소의 output/pad-pcb는 건드리지 않음)."""
    if not build.CLI.exists():
        pytest.skip('KiCad 10 없음')
    d = tmp_path_factory.mktemp('pad-ctrl')
    assert build.main('pad-ctrl', d) == 0
    return d


@pytest.fixture(scope='module')
def bd(out):
    r = subprocess.run([str(build.KPY), '-B', '-c', _READ, str(out / 'pad-ctrl.kicad_pcb')], capture_output=True, text=True,
                       check=True, env=build.kicad_env())
    return json.loads(r.stdout.strip().splitlines()[-1])


def _copper(bd, side):
    """면 side의 구리: (넷, 외곽 상자). 배선은 폭 포함 상자, 비아는 지름 0.6."""
    cu = [(net, box) for _, _, net, np, _, box, sides, _ in bd['pads'] if not np and side in sides]
    cu += [(t[1], _seg(t)) for t in bd['tracks'] if t[0] == side]
    return cu + [('via', [x - 0.3, y - 0.3, x + 0.3, y + 0.3]) for x, y in bd['vias']]


def _near(bd, side, pt):
    """면 side에서 점 pt까지 가장 가까운 구리 가장자리 거리."""
    d = [_gap(pt, box) for _, _, _, np, _, box, sides, _ in bd['pads'] if not np and side in sides]
    d += [perf._seg_point(t[3:5], t[5:7], pt) - t[2] / 2 for t in bd['tracks'] if t[0] == side]
    return min(d + [math.dist(v, pt) - 0.3 for v in bd['vias']])


def test_ctrl_board_builds_clean(out, bd):
    """DRC 0/0, 고정(J_ 17곳, U-P1 패드, 끌어내림 구멍) 0.01 안·넷, 5V·GPIO6 자리 반경 1.0 안 구리 없음, 안테나 사각형 안
    두 면 구리 없음, USB 플러그 면 A 구리 없음, Zero 몸체 아래 F.Cu 배선·비아 없음, 돌기 5곳 사각형 안 B.Cu 구리 없음."""
    s = pcb.spec()
    d = json.loads((out / 'drc.json').read_text())
    assert d['violations'] == [] and d['unconnected_items'] == []
    assert all(v['type'] == 'unresolved_variable' and not v['items'] for v in d['harness_baseline'])
    with zipfile.ZipFile(out / 'PAD_CTRL_R1_gerbers.zip') as z:
        names = z.namelist()
    for layer in ('F_Cu', 'B_Cu', 'F_Mask', 'B_Mask', 'F_Silkscreen', 'B_Silkscreen', 'Edge_Cuts'):
        assert any(layer in n for n in names), layer
    assert (out / 'pad_ctrl_top_1to1.pdf').stat().st_size and (out / 'pad_ctrl_bottom_1to1.pdf').stat().st_size
    cu = {f'{r}.{n}': (net, at) for r, n, net, np, at, *_ in bd['pads'] if not np}
    want = {f'{w["ref"]}.1': (w['net'], (w['x'], w['y'])) for w in s['wires']}
    want |= {f'U-P1.{q["num"]}': (q['net'], (q['x'], q['y'])) for q in _zero()['custom'] if q['net']}
    # 비도금 구멍 = USB 껍데기 다리 구멍 넷(자리로: 다시 읽으면 비도금 패드 번호가 빈다)
    tabs = sorted((round(q['x'], 3), round(q['y'], 3), q['drill']) for q in _zero()['custom'] if q['num'].startswith('TAB'))
    assert sorted((round(at[0], 3), round(at[1], 3), drill) for _, _, _, np, at, _, _, drill in bd['pads'] if np) == tabs
    for k, (net, at) in want.items():
        assert cu[k][0] == net and cu[k][1] == pytest.approx(at, abs=0.01), k
    for p in s['parts']:
        for n, net in p['pads'].items():
            assert cu[f'{p["ref"]}.{n}'][0] == net, (p['ref'], n)
    for c in ((3, 0), (11, 0)):
        k = pcbspec.to_kicad(10, 2.54 * c[0], 2.54 * c[1])
        assert min(_near(bd, 'F', k), _near(bd, 'B', k)) > 1.0, c
    for x in s['keepouts']:
        if x['why'] in ('안테나', 'USB 플러그', '받침 돌기') or x['why'].startswith('5V'):
            assert not [n for n, b in _copper(bd, x['layer']) if _hit(b, x['rect'])], (x['why'], x['rect'])
    zb = next(x['rect'] for x in s['keepouts'] if x['why'].startswith('Zero'))
    assert not [t for t in bd['tracks'] if t[0] == 'F' and _hit(_seg(t), zb)]
    assert not [v for v in bd['vias'] if _hit([v[0] - 0.3, v[1] - 0.3, v[0] + 0.3, v[1] + 0.3], zb)]
    assert {t[1] for t in bd['tracks'] if t[2] == 0.5} <= {'3V3S', '3V3M', 'GND'}
    assert all(t[2] == (0.5 if t[1] in ('3V3S', '3V3M', 'GND') else 0.3) for t in bd['tracks'])


def test_zero_underside_pads_clear_other_net_copper(bd):
    """Zero 밑면 패드 8개(치수도, Ø1.43, 쓰는 것·안 쓰는 것)가 면 A의 다른 넷 구리(모든 패드·배선·비아)에서 0.25 이상.
    쓰는 패드 넷은 제 끌어내림 구멍 넷, 안 쓰는 패드는 넷 없음(모든 구리가 남)."""
    bp = _bottom_pads(_zero())
    for n, c in bp.items():
        mine = LEAD_NET.get(n)
        d = [_gap(c, box) for _, _, net, np, _, box, sides, _ in bd['pads'] if not np and 'F' in sides and net != mine]
        d += [perf._seg_point(t[3:5], t[5:7], c) - t[2] / 2 for t in bd['tracks'] if t[0] == 'F' and t[1] != mine]
        d += [math.dist(v, c) - 0.3 for v in bd['vias']]
        assert min(d) - B_D / 2 >= 0.25 - 1e-6, (n, round(min(d) - B_D / 2, 3))


def test_tab_reliefs_on_the_board(bd):
    """USB 껍데기 다리 구멍(비도금) 둘레 0.25(DRC 구멍 간격) 안에 두 면 모두 구리 없음, 판 금지 사각형(USB 플러그) 밖."""
    holes = [(at, drill) for _, _, _, np, at, _, _, drill in bd['pads'] if np]
    assert len(holes) == len(TABS)
    for side in ('F', 'B'):
        for (x, y), drill in holes:
            d = [_gap((x, y), box) for _, _, _, np, _, box, sides, _ in bd['pads'] if not np and side in sides]
            d += [perf._seg_point(t[3:5], t[5:7], (x, y)) - t[2] / 2 for t in bd['tracks'] if t[0] == side]
            d += [math.dist(v, (x, y)) - 0.3 for v in bd['vias']]
            assert min(d) - drill / 2 >= 0.25 - 1e-6, (side, x, y)


def test_no_foreign_face_a_pad_under_the_zero(bd):
    """Zero 몸체(외형) 밑 면 A에는 Zero 자기 패드뿐(다른 부품·전선 패드 없음)."""
    zb = _zero()['flat_body']
    assert not [(r, n) for r, n, _, np, _, box, sides, _ in bd['pads'] if r != 'U-P1' and 'F' in sides and _hit(box, zb)]


def test_cmb_polarity_plus_on_silk(bd):
    """C-MB(100 µF 전해) '+': 면 A 실크 선 둘(가로·세로 1.0 이상, 굵기 0.15 이상)이 가운데에서 엇갈림, 모든 패드에서 0.2 이상,
    가장 가까운 패드가 C-MB 패드 1(네모, 3V3M)이고 패드 2보다 1 mm 넘게 가까움, 남의 마당 밖."""
    lines = [(box, w) for sd, box, w in bd['silk_lines'] if sd == 'F']
    assert len(lines) == 2 and all(w >= 0.15 - 1e-6 for _, w in lines)
    (h, _), (v, _) = sorted(lines, key=lambda b: b[0][3] - b[0][1])          # 가로(높이 = 굵기) 먼저
    assert h[2] - h[0] >= 1.0 and v[3] - v[1] >= 1.0
    c = ((h[0] + h[2]) / 2, (h[1] + h[3]) / 2)
    assert c == pytest.approx(((v[0] + v[2]) / 2, (v[1] + v[3]) / 2), abs=0.01)
    plus = [min(h[0], v[0]), min(h[1], v[1]), max(h[2], v[2]), max(h[3], v[3])]
    pads = [(r, n, net, box) for r, n, net, np, _, box, sides, _ in bd['pads'] if 'F' in sides]
    assert min(_rgap(plus, box) for *_, box in pads) >= 0.2 - 1e-6
    near = sorted((_gap(c, box), r, n, net) for r, n, net, box in pads)
    assert near[0][1:] == ('C-MB', '1', '3V3M')
    p2 = next(g for g, r, n, _ in near if (r, n) == ('C-MB', '2'))
    assert near[0][0] + 1.0 < p2
    assert not [u for u, y in bd['yard']['F'].items() if u != 'C-MB' and _hit(plus, y)]


def test_close_pitch_two_pin_parts_keep_tracks_out(bd):
    """FG18·KMG(패드 틈 < 배선 0.3 + 2·0.4): 다른 넷 배선이 두 패드 사이(두 면)를 지나지 않고, 납땜 면 B의 다른 넷 배선은
    두 패드에서 0.4 이상."""
    pad = {(r, n): (net, at, box) for r, n, net, np, at, box, _, _ in bd['pads'] if not np}
    for r in [f'CF{k}' for k in range(7)] + ['C-MF', 'C-MB']:
        (n1, a, b1), (n2, b, b2) = pad[r, '1'], pad[r, '2']
        assert abs(a[1] - b[1]) < 1e-6, r                                       # 가로
        gap = [min(b1[2], b2[2]), max(b1[1], b2[1]), max(b1[0], b2[0]), min(b1[3], b2[3])]   # 두 패드 사이(패드 폭)
        assert not [t for t in bd['tracks'] if t[1] not in (n1, n2) and _hit(_seg(t), gap)], r
        for net, at, box in (pad[r, '1'], pad[r, '2']):
            c, rad = at, (box[2] - box[0]) / 2
            d = [perf._seg_point(t[3:5], t[5:7], c) - t[2] / 2 - rad for t in bd['tracks'] if t[0] == 'B' and t[1] != net]
            assert min(d) >= 0.4 - 1e-3, (r, net, round(min(d), 3))


def test_sig_legend_under_the_sig_row(bd):
    """J_SIG 일곱 자리 밑 한 줄: 보이는 전선 이름 'SIGk' 또는 판 글 'k'가 제 패드 x에 맞고(0.3 안) 패드 밑 0.2 넘게, 한 줄(0.3 안)."""
    s = pcb.spec()
    pad = {r: box for r, n, _, np, _, box, _, _ in bd['pads'] if not np and r.startswith('J_SIG')}
    texts = {(ref, t): box for ref, t, sd, box, *_ in bd['texts'] if sd == 'F'}
    ys = []
    for k in pb.RL_ORDER:
        p = pad[f'J_SIG{k}']
        box = texts.get((f'J_SIG{k}', f'SIG{k}')) or texts.get(('', str(k)))
        assert box, k
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        assert abs(cx - (p[0] + p[2]) / 2) <= 0.3 and box[1] >= p[3] + 0.2 - 1e-6, (k, box)
        ys.append(cy)
    assert max(ys) - min(ys) <= 0.3
    assert {t['text'] for t in s['texts'] if t['text'].isdigit()} | {'3', '1'} == {str(k) for k in pb.RL_ORDER}


def test_lead_spacing_on_the_board(bd):
    """보드의 다리 구멍 간격·구멍 지름: FG18 2.50, KMG 2.00, 1/4 W 7.62, 구멍 0.8 ≥ 다리 최대 0.6 + 0.2."""
    at = {(r, n): (pos, drill) for r, n, _, np, pos, _, _, drill in bd['pads'] if not np}
    pitch = {**{f'CF{k}': 2.5 for k in range(7)}, 'C-MF': 2.5, 'C-MB': 2.0,
             **{f'RL{k}': 7.62 for k in range(7)}, 'RF': 7.62, 'RA3': 7.62}
    for r, p in pitch.items():
        assert math.dist(at[r, '1'][0], at[r, '2'][0]) == pytest.approx(p, abs=0.001), r
        assert at[r, '1'][1] == at[r, '2'][1] == 0.8, r


# 산 부품 최대 몸체: 1/4 W 축 길이 6.8·Ø2.5(수입 검사 한도), 눕힌 FG18 다리 줄 방향 폭 4.0(카탈로그 4.0 max)·다리 줄에서
# 몸체 끝 6.0(높이 5.5 max + 굽힘), 눕힌 KMG Ø5 × 12 폭 5.5(ΦD + 0.5)·다리 줄에서 끝 15.0(L′ ≤ L + 1.5 = 13.5 + 굽힘)
AXIAL = (6.8, 2.5)
FLAT = {'FG18': (4.0, 6.0), 'KMG': (5.5, 15.0)}


_YARD = """
import json, sys, pcbnew as P
b = P.LoadBoard(sys.argv[1])
out = {}
for f in b.GetFootprints():
    for g in f.GraphicalItems():
        if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() == P.F_CrtYd:
            assert g.GetShape() == P.SHAPE_T_RECT, (f.GetReference(), g.GetShape())
            (x0, y0), (x1, y1) = [(P.ToMM(v.x), P.ToMM(v.y)) for v in (g.GetStart(), g.GetEnd())]
            out.setdefault(f.GetReference(), []).append([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)])
print(json.dumps(out))
"""


@pytest.fixture(scope='module')
def yard(out):
    """앞면 마당 사각형(그린 선의 가운데 자리, 선 굵기 뺌). GetCourtyard().BBox()는 선 굵기만큼 0.05 크다."""
    r = subprocess.run([str(build.KPY), '-B', '-c', _YARD, str(out / 'pad-ctrl.kicad_pcb')], capture_output=True, text=True,
                       check=True, env=build.kicad_env())
    return {k: v[0] for k, v in json.loads(r.stdout.strip().splitlines()[-1]).items() if len(v) == 1}


def test_courtyards_cover_the_bought_bodies(bd, yard):
    """보드 마당 ⊇ 산 부품 최대 몸체 + 0.25(라이브러리 마당이 산 부품보다 작으면 실패). 몸체는 보드의 패드 자리에서 위 값으로
    따로 그린다: 저항은 두 패드 가운데 축, 눕힌 부품은 다리 줄 가운데 폭 W, 몸체 쪽(Fab 그림 쪽)으로 다리 줄에서 E까지."""
    at = {(r, n): pos for r, n, _, np, pos, *_ in bd['pads'] if not np}
    k = 0.25 - 1e-3
    for p in pcb.spec()['parts']:
        r = p['ref']
        if r == 'U-P1':
            continue                                                     # Zero 마당 = 치수도 외형(위 시험)
        (ax, ay), (bx, by) = at[r, '1'], at[r, '2']
        mx, my = (ax + bx) / 2, (ay + by) / 2
        y = yard[r]
        if p['lib'] == 'Resistor_THT':
            L, D = AXIAL
            u, v = (D, L) if abs(ax - bx) < 1e-6 else (L, D)
            need = [mx - u / 2, my - v / 2, mx + u / 2, my + v / 2]
            assert y[0] <= need[0] - k and y[1] <= need[1] - k and y[2] >= need[2] + k and y[3] >= need[3] + k, (r, y, need)
        else:
            W, E = FLAT['KMG' if r == 'C-MB' else 'FG18']
            assert abs(ay - by) < 1e-6, r                                 # 다리 줄은 가로
            fab = bd['body'][r]
            s = 1 if (min(v[1] for v in fab) + max(v[3] for v in fab)) / 2 > my else -1
            assert y[0] <= mx - W / 2 - k and y[2] >= mx + W / 2 + k, (r, y)
            assert (y[3] >= my + E + k) if s > 0 else (y[1] <= my - E - k), (r, y)


def test_hand_solder_rules_on_the_board(bd):
    """실크 글 1.0/0.15·같은 면 패드에서 0.2·남의 마당 밖·제 패드가 남의 패드보다 1 mm 넘게 가까움, 판 글, 숨긴 이름 = HIDDEN,
    다른 발자국·다른 넷 패드 0.5 mm 이상, 전선 패드(면 A에서 넣음)의 1.2 사각형에 남의 몸체 없음, 모든 이름이 Fab(1:1 PDF)에."""
    s = pcb.spec()
    pads = [(r, box, sides) for r, _, _, np, _, box, sides, _ in bd['pads'] if not np]
    assert {t for ref, t, *_ in bd['texts'] if not ref} == {x['text'] for x in s['texts']}
    for ref, txt, sd, r, h, w in bd['texts']:
        assert h >= 1.0 - 1e-6 and w >= 0.15 - 1e-6, (ref, txt)
        assert not [q for q, b, sides in pads if sd in sides and _rgap(r, b) < 0.2 - 1e-6], (ref, txt)
        assert not [u for u, y in bd['yard'][sd].items() if u != ref and _hit(r, y)], (ref, txt)
        if ref:
            c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            mine = min(_gap(c, b) for q, b, sides in pads if sd in sides and q == ref)
            rival = min(_gap(c, b) for q, b, sides in pads if sd in sides and q != ref)
            assert mine + 1.0 <= rival + 1e-6, (ref, txt, mine, rival)
    shown = {ref for ref, *_ in bd['texts'] if ref}
    refs = {p['ref'] for p in s['parts']} | {w['ref'] for w in s['wires']}
    assert {r[2:] if r.startswith('J_') else r for r in refs - shown} == HIDDEN
    net = {(r, n): v for r, n, v, np, *_ in bd['pads'] if not np}
    pl = [(r, net[r, n], box, set(sides)) for r, n, _, np, _, box, sides, _ in bd['pads'] if not np]
    near = [(a[0], b[0]) for i, a in enumerate(pl) for b in pl[i + 1:]
            if a[0] != b[0] and a[1] != b[1] and a[3] & b[3] and _rgap(a[2], b[2]) < 0.5 - 1e-6]
    assert not near, near
    for w in s['wires']:
        sq = [w['x'] - 0.6, w['y'] - 0.6, w['x'] + 0.6, w['y'] + 0.6]
        assert not [r for r, bs in bd['body'].items() if r != w['ref'] and any(_hit(sq, b) for b in bs)
                    and next(p for p in s['parts'] if p['ref'] == r)['side'] == w['side']], w['ref']
    want = {p['ref']: p['ref'] for p in s['parts']} | {w['ref']: w['ref'][2:] for w in s['wires']}
    assert {r: n for r, n in want.items() if n not in bd['fab'][r]} == {}


def test_bodies_and_heights_on_the_board(bd):
    """높이 한도 A 6.4·B 1.5(만능기판 ctrl_board.limits), 모든 부품은 면 A. 눕힌 몸체 그림(Fab) = 명세 flat_body + 이동."""
    s = pcb.spec()
    lim = pb.ctrl_board().limits
    assert sorted((z['layer'], z['max_h']) for z in s['zones']) == [('B', lim['B']), ('F', lim['A'])]
    for p in s['parts']:
        assert p['side'] == 'F' and p['h'] <= lim['A'], p['ref']
        if p['flat_body']:
            dx, dy, rot = p['move']
            assert rot == 0, p['ref']
            b = bd['body'][p['ref']]
            u = [min(v[0] for v in b), min(v[1] for v in b), max(v[2] for v in b), max(v[3] for v in b)]
            fb = p['flat_body']
            assert u == pytest.approx([fb[0] + dx, fb[1] + dy, fb[2] + dx, fb[3] + dy], abs=0.06), p['ref']


def test_committed_order_bundle_is_this_build(out):
    """저장소 output/pad-pcb/ctrl가 지금 코드로 만든 것과 같다(Gerber·드릴은 날짜 줄만 뺀다, 줄 끝은 보지 않음)."""
    git = HW / 'output' / 'pad-pcb' / 'ctrl'
    for f in ('pad-ctrl.kicad_pcb', 'pad-ctrl_pads.json', 'pad-ctrl_parts.csv', 'drc.json', 'pad_ctrl_spec.json'):
        assert (out / f).read_text(encoding='utf-8').splitlines() == (git / f).read_text(encoding='utf-8').splitlines(), f
    names = lambda d: sorted(f.name for f in (d / 'gerbers').iterdir() if f.is_file())
    undated = lambda f: [x for x in f.read_text().splitlines() if not re.search(r'CreationDate| date \d{4}-', x)]
    assert names(out) == names(git) and len(names(git)) == 10
    assert [n for n in names(git) if n.endswith('.drl')] == ['pad-ctrl-NPTH.drl', 'pad-ctrl-PTH.drl']     # 다리 구멍은 비도금 파일
    for n in names(git):
        assert undated(out / 'gerbers' / n) == undated(git / 'gerbers' / n), n
