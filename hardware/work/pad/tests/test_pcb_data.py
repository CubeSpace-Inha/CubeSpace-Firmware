import json
import re
import subprocess
import zipfile
from pathlib import Path
import pytest
from work.pad import pcb_data as pcb, boards as pb
from work.pad.tests.test_boards import DATA_ALIAS
from work.boards import pcbspec
from work import circuit_data as cd, build_pcb as build
from work.dock.tests.test_pcb import _READ, _gap, _rgap, _hit, _seg
from work.pad.tests.test_pcb_ctrl import _YARD
from work.pad.tests.test_pcb_input import _READ as _READ_CU, _near

HW = Path(__file__).resolve().parents[3]
# 실크에서 숨긴 이름(자리가 없거나 남의 패드가 1 mm 안쪽으로 더 가까움). 1:1 PDF의 Fab 이름으로 찾는다
# 전선 패드 줄(0행·16행)은 2.54 간격이라 이웃 패드보다 1 mm 가까운 자리가 없다. 부품은 판 끝·DIP 곁 빈자리가 없다
HIDDEN = {'DIN0', 'DIN1', 'DIN2', 'DIN3', 'CGND', '5VL', 'DOUT0', 'DOUT1', 'DOUT2', 'DOUT3',
          'RP3', 'RD0', 'RD1', 'RD3', 'RPD0', 'RPD1'}


def test_data_is_not_mirrored():
    s = pcb.spec(); w = {x['ref']: (x['x'], x['y']) for x in s['wires']}
    assert w['J_CGND'] == pytest.approx((1.27, 52.07)) and w['J_DGND'] == pytest.approx((11.43, 1.27))
    u = next(p for p in s['parts'] if p['ref'] == 'U-P2')
    assert u['targets']['1'] == pytest.approx(pcbspec.to_kicad(21, 2.54, 14 * 2.54))   # DIP 1번 = 구멍 (1,14)
    assert s['name'] == 'pad-data' and s['zip'] == 'PAD_DATA_R1_gerbers.zip'
    assert s['outline'] == [[0, 0], [15.24, 0], [15.24, 53.34], [0, 53.34]]


def test_data_nets_match_circuit_pin_by_pin():
    """부품마다 KiCad 패드 번호 → 넷이 회로 원본 P와 핀마다 같음(R·C 패드 1·2 = 회로 '1'·'2', DIP 패드 n = 회로 핀 n),
    전선 패드 넷 = 회로(별칭표), 넷 구성원(GND 포함)이 만능기판 넷 그대로(통과 구멍 V만 뺌)."""
    s = pcb.spec()
    on = {'U-P2', 'C-U2'} | {f'{r}{i}' for r in ('RP', 'RD', 'RPD') for i in range(4)}
    assert {p['ref'] for p in s['parts']} == on
    for p in s['parts']:
        cp = cd.P.parts[p['ref']]['pins']
        assert len(p['pads']) == len(cp), p['ref']
        for k, n in p['pads'].items():
            (pin,) = [c for c in cp if re.match(rf'{k}(\D|$)', c)]
            assert cp[pin] == n, (p['ref'], k, pin)
    for w in s['wires']:
        ref, pin = DATA_ALIAS[w['ref']].split('.', 1)
        assert cd.P.parts[ref]['pins'][pin] == w['net'], w['ref']
    assert len(s['wires']) == 12
    nets = {}
    for p in s['parts']:
        for k, n in p['pads'].items():
            nets.setdefault(n, set()).add(f"{p['ref']}.{k}")
    for w in s['wires']:
        nets.setdefault(w['net'], set()).add(w['ref'])
    vias = {p.ref for p in pb.DATA_PARTS if p.pkg == 'VIA'}
    assert nets == {n: ms - vias for n, ms in pb.DATA_NETS.items()}
    assert {'J_CGND', 'J_DGND'} <= nets['GND']                 # GND 한 점: USB 쪽·어댑터 쪽이 이 기판에서만 만남
    assert s['zones'] == [{'layer': 'B', 'rect': [0, 0, 15.24, 53.34], 'max_h': 1.5},
                          {'layer': 'F', 'rect': [0, 0, 15.24, 53.34], 'max_h': 6.4}]
    assert s['rules']['width'] == {'+5V_BUF': 0.5, 'GND': 0.5, '*': 0.3}


def test_data_standoffs_are_copper_keepouts():
    ks = [k for k in pcb.spec()['keepouts'] if k['layer'] == 'B' and k['kind'] == 'copper']
    cs = sorted(((k['rect'][0] + k['rect'][2]) / 2, (k['rect'][1] + k['rect'][3]) / 2) for k in ks)
    assert cs == pytest.approx(sorted([(4.30, 45.64), (5.70, 5.04)]), abs=1e-6)
    assert all(abs(k['rect'][2] - k['rect'][0] - 4.0) < 1e-9 and abs(k['rect'][3] - k['rect'][1] - 4.0) < 1e-9 for k in ks)
    assert pcb.STANDOFFS == [(20.3, 37.2), (21.7, 77.8)] and pb.DATA_ORIGIN == (17.27, 30.77)


def test_footprints_fit_the_bought_parts():
    """TI SCLS264R N(R-PDIP-T**): 핀 간격 2.54, 줄 간격 7.62~8.26, 몸체 폭 6.10~6.60, 높이 ≤ 5.08.
    TDK FG 목록(20181102) FG18: 다리 간격 2.5 ± 0.8(테이핑 2.5 +0.5/−0.2), 다리 Ø0.5 +0.10, 몸체 4.0 × 5.5 × 2.5 이하."""
    c = {p['ref']: p for p in pcb.spec()['parts']}
    assert (c['U-P2']['lib'], c['U-P2']['fp']) == ('Package_DIP', 'DIP-14_W7.62mm') and c['U-P2']['h'] >= 5.08
    assert (c['C-U2']['lib'], c['C-U2']['fp']) == ('Capacitor_THT', 'C_Rect_L4.0mm_W2.5mm_P2.50mm')
    fb = c['C-U2']['flat_body']                  # 눕힌 몸체(+r = KiCad −y, 마당이 됨) = 4.0 × 5.5(다리 줄에서 0.5~6.0) + 0.25
    ly = c['C-U2']['targets']['1'][1]
    assert fb[2] - fb[0] == pytest.approx(4.0 + 0.5) and ly - fb[1] == pytest.approx(6.0 + 0.25)
    assert ly - fb[3] == pytest.approx(0.5 - 0.25) and c['C-U2']['h'] >= 2.5
    t = c['U-P2']['targets']
    assert t['2'][1] - t['1'][1] == pytest.approx(2.54) and t['14'][0] - t['1'][0] == pytest.approx(7.62)


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    """빌드를 한 번 돌린 출력 폴더(저장소의 output/pad-pcb는 건드리지 않음)."""
    if not build.CLI.exists():
        pytest.skip('KiCad 10 없음')
    d = tmp_path_factory.mktemp('pad-data')
    assert build.main('pad-data', d) == 0
    return d


@pytest.fixture(scope='module')
def bd(out):
    r = subprocess.run([str(build.KPY), '-B', '-c', _READ, str(out / 'pad-data.kicad_pcb')], capture_output=True, text=True,
                       check=True, env=build.kicad_env())
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.fixture(scope='module')
def cu(out):
    """패드 입력 시험의 읽기(비아의 넷·지름, 패드 SMD 여부 포함)."""
    r = subprocess.run([str(build.KPY), '-B', '-c', _READ_CU, str(out / 'pad-data.kicad_pcb')], capture_output=True, text=True,
                       check=True, env=build.kicad_env())
    return json.loads(r.stdout.strip().splitlines()[-1])


GPIO = {f'DATA{i}' for i in range(4)}                     # Zero GPIO(3.3 V) 넷
FIVE = {'+5V_BUF'} | {f'Y{i}' for i in range(4)} | {f'LED{i}_IN' for i in range(4)}     # 5 V 넷(AHCT125 전원·출력, 330 Ω 뒤)


def test_gpio_keeps_off_exposed_5v_both_ways(cu):
    """패드 입력의 5 V 테를 두 방향으로: DATA0~3 배선·비아·패드는 같은 면 5 V 넷 드러난 패드(스루홀은 두 면)에서 0.5 이상, 5 V 넷
    배선·비아는 DATA0~3 패드에서 0.5 이상. 비아는 덮여(tented) 드러난 구리가 아니다. 납이 번지면 5 V가 ESP32-S3 GPIO로 들어간다.
    +5V_BUF와 LED3_IN·OE_N(U-P2 14번·J_5VL 곁)도 같은 규칙."""
    nets = {n for _, _, n, *_ in cu['pads']}
    assert GPIO | FIVE <= nets
    for one, other in ((GPIO, FIVE), ({'+5V_BUF'}, {'LED3_IN', 'OE_N'})):
        for sd in 'FB':
            pads = lambda ns: [(r, n, box) for r, n, net, np, _, box, sides, *_ in cu['pads'] if not np and sd in sides and net in ns]
            near = _near(cu, sd, pads(other), one) + _near(cu, sd, pads(one), other)
            near += [(a[0], a[1], c[0], c[1]) for a in pads(one) for c in pads(other) if _rgap(a[2], c[2]) < 0.5 - 1e-6]
            assert not near, (sorted(one), sd, near)


def test_data_board_builds_clean(out, bd):
    """DRC 0/0, zip, 전선 패드 12곳 spec 자리 0.01 안·넷 그대로, 돌기 사각형 안 B.Cu 패드·비아·배선 없음, 구리 붓기 없음."""
    s = pcb.spec()
    d = json.loads((out / 'drc.json').read_text())
    assert d['violations'] == [] and d['unconnected_items'] == []
    assert all(v['type'] == 'unresolved_variable' and not v['items'] for v in d['harness_baseline'])
    with zipfile.ZipFile(out / 'PAD_DATA_R1_gerbers.zip') as z:
        names = z.namelist()
    for layer in ('F_Cu', 'B_Cu', 'F_Mask', 'B_Mask', 'F_Silkscreen', 'B_Silkscreen', 'Edge_Cuts'):
        assert any(layer in n for n in names), layer
    assert (out / 'pad_data_top_1to1.pdf').stat().st_size and (out / 'pad_data_bottom_1to1.pdf').stat().st_size
    at = {r: (net, xy, drill) for r, n, net, np, xy, _, _, drill in bd['pads'] if r.startswith('J_')}
    assert len(at) == 12
    for w in s['wires']:
        assert at[w['ref']][0] == w['net'] and at[w['ref']][1] == pytest.approx((w['x'], w['y']), abs=0.01), w['ref']
        assert at[w['ref']][2] == 1.0
    copper = [box for _, _, _, np, _, box, sides, _ in bd['pads'] if not np and 'B' in sides]
    copper += [_seg(t) for t in bd['tracks'] if t[0] == 'B']
    copper += [[x - 0.3, y - 0.3, x + 0.3, y + 0.3] for x, y in bd['vias']]
    for k in s['keepouts']:
        assert not [b for b in copper if _hit(b, k['rect'])], k['rect']
    txt = (out / 'pad-data.kicad_pcb').read_text()             # 구리 붓기 없음: 영역은 돌기 금지 규칙 영역뿐
    assert len(re.findall(r'\(zone\b', txt)) == len(re.findall(r'\(keepout\b', txt)) == len(s['keepouts'])
    nets = {t[1] for t in bd['tracks']}
    assert all(t[2] == (0.5 if t[1] in ('+5V_BUF', 'GND') else 0.3) for t in bd['tracks']) and 'GND' in nets


def test_bought_part_spacing_on_the_board(bd):
    """보드의 DIP-14 패드: 핀 간격 2.54, 줄 간격 7.62, 구멍 0.8 ≥ 다리(0.53 × 0.25 대각 0.59). FG18 패드 간격 2.50, 구멍 0.8 ≥ Ø0.6."""
    q = {(r, n): (xy, drill) for r, n, _, np, xy, _, _, drill in bd['pads'] if not np}
    u = lambda n: q['U-P2', str(n)][0]
    for n in range(1, 7):
        assert abs(u(n + 1)[1] - u(n)[1]) == pytest.approx(2.54, abs=1e-4) and u(n + 1)[0] == pytest.approx(u(n)[0], abs=1e-4)
    assert abs(u(14)[0] - u(1)[0]) == pytest.approx(7.62, abs=1e-4) and u(14)[1] == pytest.approx(u(1)[1], abs=1e-4)
    assert all(q['U-P2', str(n)][1] >= 0.8 for n in range(1, 15))
    a, b = q['C-U2', '1'], q['C-U2', '2']
    assert ((a[0][0] - b[0][0]) ** 2 + (a[0][1] - b[0][1]) ** 2) ** 0.5 == pytest.approx(2.50, abs=1e-4)
    assert a[1] >= 0.6 and b[1] >= 0.6
    # 1번 방향(180° 뒤집힘 막기): 1번 = 구멍 (1,14), 7번 (1,8), 8번 (4,8), 14번 (4,14)
    for n, at in ((1, (3.81, 16.51)), (7, (3.81, 31.75)), (8, (11.43, 31.75)), (14, (11.43, 16.51))):
        assert u(n) == pytest.approx(at, abs=0.01), n


# 산 부품 몸체 최대(가로 × 세로가 아니라 짧은 변·긴 변)와 마당 여유(최대 몸체 + 0.25, RD0~3은 판 끝 열이라 + 0.2)
# DIP: TI SCLS264R N 패키지 폭 6.60·14핀 길이 19.69. 저항: perf R-1/4W 수입 검사 한도 Ø2.5 × 6.8. FG18: TDK 4.0 × 5.5
MAX_BODY = {'U-P2': (6.60, 19.69), 'C-U2': (4.0, 5.5), **{f'{r}{i}': (2.5, 6.8) for r in ('RP', 'RD', 'RPD') for i in range(4)}}


@pytest.fixture(scope='module')
def yard(out):
    """앞면 마당 사각형(그린 선의 가운데 자리, 선 굵기 뺌). GetCourtyard().BBox()는 선 굵기만큼 0.05 크다."""
    r = subprocess.run([str(build.KPY), '-B', '-c', _YARD, str(out / 'pad-data.kicad_pcb')], capture_output=True, text=True,
                       check=True, env=build.kicad_env())
    return {k: v[0] for k, v in json.loads(r.stdout.strip().splitlines()[-1]).items() if len(v) == 1}


def test_courtyards_cover_the_bought_max_body(bd, yard):
    """보드 마당(그린 사각형)이 데이터시트 최대 몸체 + 여유를 덮는다(실패하면 닫힘). DIP 마당은 TI 최대 길이 19.69 + 2·0.25를 패드 줄
    가운데에 두고, 그 안에 다른 부품 몸체(Fab)가 없다."""
    assert set(yard) == set(MAX_BODY)
    for ref, (a, b) in MAX_BODY.items():
        m = 0.2 if ref.startswith('RD') and ref[2:].isdigit() else 0.25
        s, l = sorted((yard[ref][2] - yard[ref][0], yard[ref][3] - yard[ref][1]))
        assert s >= a + 2 * m - 1e-6 and l >= b + 2 * m - 1e-6, (ref, s, l)
    d = yard['U-P2']
    assert d[3] - d[1] >= 19.69 + 2 * 0.25 - 1e-6 and d[1] <= 24.13 - 19.69 / 2 - 0.25 + 1e-6 and d[3] >= 24.13 + 19.69 / 2 + 0.25 - 1e-6
    for ref, bs in bd['body'].items():
        if ref != 'U-P2':
            assert not [b for b in bs if _hit(b, d)], ref


def test_every_fab_body_lies_inside_the_outline(bd):
    """부품 몸체 그림(Fab, 선 굵기 0.1의 반 0.05까지)이 외형 0~15.24 × 0~53.34 안: 판 끝 열 RD·RPD 몸체가 판 밖으로 나가지 않음."""
    for ref, bs in bd['body'].items():
        for b in bs:
            assert b[0] >= -0.05 - 1e-6 and b[1] >= -0.05 - 1e-6 and b[2] <= 15.24 + 0.05 + 1e-6 and b[3] <= 53.34 + 0.05 + 1e-6, ref


def test_legend_marks_the_5v_wire(bd):
    """J_5VL(+5V_BUF)과 J_DIN3(Zero GPIO40)은 0행에 이웃하고 이름이 숨겨져 있다: 두 면에 '5V'·'D3' 판 글이 제 패드 바로 위
    (가로 0.6 안, 0행 패드 가운데 가장 가까운 것이 제 패드, J_OE보다 제 패드가 가까움)."""
    pads = {r: box for r, _, _, np, _, box, _, _ in bd['pads'] if not np and r.startswith('J_')}
    row0 = {r for r, b in pads.items() if b[1] > 51}
    for txt, own in (('5V', 'J_5VL'), ('D3', 'J_DIN3')):
        got = [(sd, r) for ref, t, sd, r, *_ in bd['texts'] if not ref and t == txt]
        assert sorted(sd for sd, _ in got) == ['B', 'F'], txt
        for sd, r in got:
            c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            ox = (pads[own][0] + pads[own][2]) / 2
            assert abs(c[0] - ox) <= 0.6 and r[3] < pads[own][1], (txt, sd, c)
            near = sorted(row0 | {'J_OE'}, key=lambda q: _gap(c, pads[q]))
            assert near[0] == own and _gap(c, pads[own]) + 0.5 <= _gap(c, pads[near[1]]), (txt, sd, near[:2])


def test_hand_solder_rules_on_the_board(bd):
    """실크 글 1.0/0.15·같은 면 패드에서 0.2·남의 마당 밖·제 패드가 남의 패드보다 1 mm 넘게 가까움, 판 글, 숨긴 이름 = HIDDEN,
    다른 발자국·다른 넷 패드 0.5 mm 이상, 모든 이름이 Fab(1:1 PDF)에."""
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
    want = {p['ref']: p['ref'] for p in s['parts']} | {w['ref']: w['ref'][2:] for w in s['wires']}
    assert {r: n for r, n in want.items() if n not in bd['fab'][r]} == {}


def test_heights_and_moves_on_the_board(bd):
    """보드의 몸체 그림(Fab) 높이가 면 한도(A 6.4·B 1.5) 안, 부품은 모두 면 A, 이동표에 없는 부품은 만능기판 자리 그대로."""
    s = pcb.spec()
    q = {}
    for r, n, _, np, xy, *_ in bd['pads']:
        q.setdefault(r, {})[n] = xy
    for p in s['parts']:
        assert p['side'] == 'F' and p['h'] <= 6.4, p['ref']
        if p['ref'] not in pcb.MOVE:
            c = [sum(v[i] for v in p['targets'].values()) / len(p['targets']) for i in (0, 1)]
            got = [sum(v[i] for v in q[p['ref']].values()) / len(q[p['ref']]) for i in (0, 1)]
            assert got == pytest.approx(c, abs=0.01), p['ref']
    assert 'U-P2' in s['fixed'] and 'U-P2' not in pcb.MOVE


def test_committed_order_bundle_is_this_build(out):
    """저장소 output/pad-pcb/data가 지금 코드로 만든 것과 같다(Gerber·드릴은 날짜 줄만 뺀다, 줄 끝은 보지 않음)."""
    git = HW / 'output' / 'pad-pcb' / 'data'
    for f in ('pad-data.kicad_pcb', 'pad-data_pads.json', 'pad-data_parts.csv', 'drc.json', 'pad_data_spec.json'):
        assert (out / f).read_text(encoding='utf-8').splitlines() == (git / f).read_text(encoding='utf-8').splitlines(), f
    names = lambda d: sorted(f.name for f in (d / 'gerbers').iterdir() if f.is_file())
    undated = lambda f: [x for x in f.read_text().splitlines() if not re.search(r'CreationDate| date \d{4}-', x)]
    assert names(out) == names(git) and len(names(git)) == 9
    for n in names(git):
        assert undated(out / 'gerbers' / n) == undated(git / 'gerbers' / n), n
