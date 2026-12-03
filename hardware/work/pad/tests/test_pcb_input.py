import csv
import json
import math
import re
import subprocess
import zipfile
from pathlib import Path
import pytest
from work.pad import pcb_input, boards as pb
from work.boards import perf
from work import build_pcb as build

HW = Path(__file__).resolve().parents[3]
HEAVY = ['J_DCP', 'J_DCN', 'J_QP4D', 'J_QP4S', 'J_QP3S', 'J_QP3D', 'J_STRIP+', 'J_STRIP-', 'J_CP+', 'J_CP-', 'J_FP']
# 띠: 넷 → 덮는 구멍 (열, 행) 줄(지금 만능기판 면 A 모선 경로)
STRIP_HOLES = {'P5V_IN': [(0, r) for r in (1, 2, 3)], '+5V_LED': [(7, r) for r in (2, 3, 4, 5)],
               '+5V_STRIP': [(14, r) for r in (2, 3, 4)], 'GND': [(c, 9) for c in range(7, 15)]}
# 실크에서 숨긴 이름(1:1 PDF의 Fab 이름으로 찾는다). 얹는 J_ 패드·띠는 서로 덮어 늘 같은 거리라 숨는다(띠 곁 넷 이름 글이 대신).
# 0행 신호 구멍 셋은 2.54 간격으로 나란하고 위는 판 끝, 아래는 1212 마당이라 1 mm 차이 나는 자리가 없다
HIDDEN = {'DCP', 'QP4D', 'QP4S', 'QP3S', 'QP3D', 'STRIP+', 'DCN', 'STRIP-', 'CP+', 'CP-', 'FP', 'OE', 'ADP', 'LEN',
          'STRIP_P5V_IN_1', 'STRIP_+5V_LED_1', 'STRIP_+5V_STRIP_1', 'STRIP_GND_1'}
NET_TEXTS = {'P5V_IN', '+5V_LED', '+5V_STRIP', 'GND'}      # 띠마다 곁에 넷 이름(판 글): 제 띠 0.5 안, 다른 띠에서 2.0 넘게
# 극성 표시(명세 silk 선): 얹는 단자 → 기호. J_STRIP+는 +5V_STRIP 글의 '+' 끝, J_DCN·J_CP-는 그 곁 GND 글
MARKS = {'J_CP+': '+', 'J_STRIP-': '-'}
# 뺀 다리 구멍(다리 토막도 안 꽂음): Q-P4 5·6번(J_LEN 위, LED_EN 통로), Q-P3 1·7번. 1212가 제자리·제 방향으로만 맞음
OMIT = {('Q-P4', '5'), ('Q-P4', '6'), ('Q-P3', '1'), ('Q-P3', '7')}
FIVE = {'P5V_IN', '+5V_LED', '+5V_STRIP'}       # 드러난 구리가 5 V인 넷(신호 배선·비아는 0.5 밖)
POWER = FIVE | {'GND'}


def _kicad(c, r):
    return 1.27 + 2.54 * c, 1.27 + 2.54 * 9 - 2.54 * r


def _in(pt, r, eps=1e-6):
    return r[0] - eps <= pt[0] <= r[2] + eps and r[1] - eps <= pt[1] <= r[3] + eps


def _rect(w):
    return [w['x'] - w['w'] / 2, w['y'] - w['h'] / 2, w['x'] + w['w'] / 2, w['y'] + w['h'] / 2]


def test_input_is_not_mirrored():
    s = pcb_input.spec(); w = {x['ref']: (x['x'], x['y']) for x in s['wires']}
    assert w['J_ADP'] == pytest.approx((3.81, 24.13)) and w['J_OE'] == pytest.approx((8.89, 24.13))
    assert s['name'] == 'pad-input' and s['zip'] == 'PAD_INPUT_R1_gerbers.zip'
    assert s['outline'] == [[0, 0], [38.1, 0], [38.1, 25.4], [0, 25.4]]


def test_input_heavy_current_terminals_sit_on_their_strip():
    """띠 = 면 A 얹는 넓은 SMD(STRIP_<넷>_<k>), 폭 ≥ 1.8, 가장자리 0.3 안쪽, 모선 구멍 줄을 덮는다.
    굵은 전류 단자(얹는 J_ 패드)는 제자리 SMD로 남고 구멍 자리가 같은 넷 띠 사각형 안."""
    s = pcb_input.spec()
    w = {x['ref']: x for x in s['wires']}
    strips = {r: x for r, x in w.items() if r.startswith('STRIP_')}
    assert sorted(strips) == sorted(f'STRIP_{n}_1' for n in STRIP_HOLES)
    for n, holes in STRIP_HOLES.items():
        x = strips[f'STRIP_{n}_1']
        r = _rect(x)
        assert x['net'] == n and x['side'] == 'F' and x['smd'] and x['drill'] is None
        assert min(x['w'], x['h']) >= 1.8, n
        assert r[0] >= 0.3 and r[1] >= 0.3 and r[2] <= 38.1 - 0.3 and r[3] <= 25.4 - 0.3, n
        assert all(_in(_kicad(*h), r) for h in holes), n
    hole = perf.pin_holes(pb.input_board())
    for ref in HEAVY:
        j = w[ref]
        assert (j['x'], j['y']) == pytest.approx(_kicad(*hole[ref])) and j['smd'] and j['side'] == 'F', ref
        assert _in((j['x'], j['y']), _rect(strips[f"STRIP_{j['net']}_1"])), ref
    assert set(s['net_class_wide']) == set(STRIP_HOLES) and all(s['rules']['width'][n] == 0.5 for n in STRIP_HOLES)


def test_1212_legs_follow_the_adafruit_drawing():
    """Adafruit 1212(SOIC+TSSOP-8 300mil DIP.brd): 판 10.795 × 13.97, 두 줄 7.62, 줄마다 4구멍 2.54, 구멍 Ø0.889.
    다리 자리 = 만능기판 구멍, 4번(G)만 넷, 몸체 사각형은 구멍 무리 가운데."""
    s = pcb_input.spec()
    c = {p['ref']: p for p in s['parts']}
    for ref, g in (('Q-P4', 'Q_P4_G'), ('Q-P3', 'Q_P3_G')):
        p = c[ref]
        pins = {q['num']: q for q in p['custom']}
        assert sorted(pins) == [str(k) for k in range(1, 9) if (ref, str(k)) not in OMIT] and p['side'] == 'F' and ref in s['fixed']
        perfp = next(x for x in pb.IN_PARTS if x.ref == ref)
        for k, q in pins.items():
            assert (q['x'], q['y']) == pytest.approx(_kicad(*perfp.pins['G' if k == '4' else f'M{k}'])), (ref, k)
            assert q['net'] == (g if k == '4' else None) and 0.889 <= q['drill'] < q['w'] == q['h'], (ref, k)
        xs, ys = sorted({round(q['x'], 3) for q in pins.values()}), sorted({round(q['y'], 3) for q in pins.values()})
        assert len(xs) == 4 and len(ys) == 2 and ys[1] - ys[0] == pytest.approx(7.62)
        assert [b - a for a, b in zip(xs, xs[1:])] == pytest.approx([2.54] * 3)
        x0, y0, x1, y1 = p['flat_body']
        assert sorted([x1 - x0, y1 - y0]) == pytest.approx([10.795, 13.97])
        assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((sum(xs) / 4, sum(ys) / 2))
        assert p['h'] <= 6.4
        # 다리 토막 자리 = 구멍 자리. 구멍을 뺀 1212는 판을 반 바퀴 돌리거나 뒤집어(좌우·위아래) 꽂으면 토막 하나가 없는 구멍에 온다
        holes = {(round(q['x'], 3), round(q['y'], 3)) for q in pins.values()}
        cx, cy = sum(xs) / 4, sum(ys) / 2
        moves = [lambda x, y: (2 * cx - x, 2 * cy - y), lambda x, y: (2 * cx - x, y), lambda x, y: (x, 2 * cy - y)]
        turned = [{(round(u, 3), round(v, 3)) for u, v in (m(x, y) for x, y in holes)} for m in moves]
        assert all(t != holes for t in turned), ref


def test_spec_keeps_perfboard_nets():
    """부품 핀·전선 패드의 넷 = 만능기판 넷(IN_NETS, 회로 원본과는 test_boards가 비교). 1212 고정 다리(G 말고, 뺀 다리 빼고 5개)는
    넷 없음(1212 안에서 FET S·D에 이어져 살아 있음)."""
    s = pcb_input.spec()
    net_of = {m: n for n, ms in pb.IN_NETS.items() for m in ms}
    got = {}
    for p in s['parts']:
        perfp = next(x for x in pb.IN_PARTS if x.ref == p['ref'])
        if p['custom']:
            got.update({f"{p['ref']}.{'G' if q['num'] == '4' else 'M' + q['num']}": q['net'] for q in p['custom']})
        else:
            names = list(perfp.pins)
            assert len(p['pads']) == len(names)
            got.update({f"{p['ref']}.{names[int(k) - 1]}": n for k, n in p['pads'].items()})
    got.update({w['ref']: w['net'] for w in s['wires'] if w['ref'].startswith('J_')})
    skip = {p.ref for p in pb.IN_PARTS if p.pkg == 'JOINT'} | {f'{r}.M{k}' for r, k in OMIT}   # 모선 납땜 자리는 띠, 뺀 다리
    assert got == {m: (None if n.startswith('NC_') else n) for m, n in net_of.items() if m not in skip}
    sot = {p['ref']: p for p in s['parts'] if p['fp'] == 'SOT-23'}
    assert set(sot) == {'Q-P1', 'Q-P2'} and all(p['side'] == 'B' and p['h'] <= 1.5 for p in sot.values())
    assert all(p['pads'] == {'1': n['B'], '2': n['E'], '3': n['C']} for p in sot.values()
               for n in [{k: net_of[f"{p['ref']}.{k}"] for k in 'BEC'}])        # MMBT3904 SOT-23: 1 B, 2 E, 3 C
    tht = {w['ref']: w for w in s['wires'] if not w['smd']}
    assert set(tht) == {'J_ADP', 'J_LEN', 'J_OE'} and all((w['drill'], w['w'], w['side']) == (1.0, 1.8, 'F') for w in tht.values())


def test_standoff_keepouts_on_face_b():
    """받침 돌기 4곳(판 좌표 − ORIGIN → KiCad), 면 B 한 변 4.0(돌기 Ø3 + 0.5 둘레)."""
    s = pcb_input.spec()
    keep = sorted(k['rect'] for k in s['keepouts'] if k['kind'] == 'copper')
    want = sorted([x - 2.0, y - 2.0, x + 2.0, y + 2.0] for x, y in ((4.6, 16.9), (35.5, 22.8), (2.2, 8.2), (33.0, 6.7)))
    assert keep == [pytest.approx(r) for r in want] and all(k['layer'] == 'B' for k in s['keepouts'] if k['kind'] == 'copper')


def test_1212_route_keepouts():
    """1212 밑 면 A(TSSOP 면이 봄) 라우터 금지 = 몸체 사각형, 산 다리(G 말고 남은 5개, 뺀 다리는 구멍도 없음)마다 면 B 금지 테 = 패드 + 0.5."""
    s = pcb_input.spec()
    route = [k for k in s['keepouts'] if k['kind'] == 'route']
    for p in s['parts']:
        if p['custom']:
            assert [k['rect'] for k in route if k['layer'] == 'F' and k['why'].startswith(p['ref'] + ' ')] == [p['flat_body']]
            for q in p['custom']:
                ring = [k['rect'] for k in route if k['layer'] == 'B' and k['why'].startswith(f"{p['ref']}.{q['num']} ")]
                h = q['w'] / 2 + 0.5
                assert ring == ([] if q['net'] else [pytest.approx([q['x'] - h, q['y'] - h, q['x'] + h, q['y'] + h])]), (p['ref'], q['num'])
    # 면 A 우회선 통로(띠와 1212 판 사이, 1212 판 높이 범위): 맨 우회선이 지나는 곳에 신호 배선 없음
    chan = sorted(k['rect'] for k in route if k['layer'] == 'F' and '우회선' in k['why'])
    want = [[2.22, 12.3825, 3.175, 23.1775], [17.145, 12.3825, 18.1, 23.1775], [20.0, 12.3825, 20.955, 23.1775],
            [34.925, 12.3825, 35.88, 23.1775]]
    assert chan == [pytest.approx(r) for r in want]


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    """빌드를 한 번 돌린 출력 폴더(저장소의 output/pad-pcb는 건드리지 않음)."""
    if not build.CLI.exists():
        pytest.skip('KiCad 10 없음')
    d = tmp_path_factory.mktemp('pad-input')
    assert build.main('pad-input', d) == 0
    return d


_READ = """
import json, sys, pcbnew as P
b = P.LoadBoard(sys.argv[1])
mm = lambda v: [P.ToMM(v.x), P.ToMM(v.y)]
box = lambda r: [P.ToMM(r.GetLeft()), P.ToMM(r.GetTop()), P.ToMM(r.GetRight()), P.ToMM(r.GetBottom())]
cu = lambda q: [s for s, L in (('F', P.F_Cu), ('B', P.B_Cu)) if q.IsOnLayer(L)]
silk = {P.F_SilkS: 'F', P.B_SilkS: 'B'}
size = lambda t: [P.ToMM(t.GetTextHeight()), P.ToMM(t.GetTextThickness())]
def seg(g):    # 실크 그림 → 선분들(선은 그대로, 사각형은 네 변, 그 밖은 외곽 상자 네 변)
    if g.GetShape() == P.SHAPE_T_SEGMENT:
        return [(mm(g.GetStart()), mm(g.GetEnd()))]
    x0, y0, x1, y1 = box(g.GetBoundingBox()) if g.GetShape() != P.SHAPE_T_RECT else \
        [min(a, c) for a, c in zip(mm(g.GetStart()), mm(g.GetEnd()))] + [max(a, c) for a, c in zip(mm(g.GetStart()), mm(g.GetEnd()))]
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
texts = [[f.GetReference(), t.GetText(), silk[t.GetLayer()], box(t.GetBoundingBox())] + size(t) for f in b.GetFootprints()
         for t in [f.Reference()] + [g for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT']
         if t.IsVisible() and t.GetLayer() in silk]
texts += [['', t.GetText(), silk[t.GetLayer()], box(t.GetBoundingBox())] + size(t) for t in b.Drawings()
          if t.GetClass() == 'PCB_TEXT' and t.GetLayer() in silk]
print(json.dumps({
    'texts': texts,
    'pads': [[f.GetReference(), q.GetNumber(), q.GetNetname(), q.GetAttribute() == P.PAD_ATTRIB_NPTH, mm(q.GetPosition()),
              box(q.GetBoundingBox()), cu(q), P.ToMM(q.GetDrillSizeX()), q.IsOnLayer(P.F_Mask), q.GetAttribute() == P.PAD_ATTRIB_SMD]
             for f in b.GetFootprints() for q in f.Pads()],
    'fp': {f.GetReference(): [f.GetFPID().GetLibItemName().wx_str(), 'B' if f.IsFlipped() else 'F'] for f in b.GetFootprints()},
    'tracks': [[t.GetLayerName()[0], t.GetNetname(), P.ToMM(t.GetWidth())] + mm(t.GetStart()) + mm(t.GetEnd())
               for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK'],
    'vias': [mm(t.GetPosition()) + [P.ToMM(t.GetWidth(P.F_Cu)), t.GetNetname()] for t in b.GetTracks() if t.GetClass() == 'PCB_VIA'],
    'zones': len(b.Zones()) - sum(z.GetIsRuleArea() for z in b.Zones()),
    'silk': [[silk[g.GetLayer()]] + mm(g.GetStart()) + mm(g.GetEnd()) + [P.ToMM(g.GetWidth())] for g in b.Drawings()
             if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() in silk],
    'fab': {f.GetReference(): [g.GetShownText(True) for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT'
                               and g.GetLayer() in (P.F_Fab, P.B_Fab)] for f in b.GetFootprints()},
    'body': {f.GetReference(): [box(g.GetBoundingBox()) for g in f.GraphicalItems() if g.GetClass() == 'PCB_SHAPE'
                                and g.GetLayer() in (P.F_Fab, P.B_Fab)] for f in b.GetFootprints()},
    'yard': {s: {f.GetReference(): box(f.GetCourtyard(L).BBox()) for f in b.GetFootprints() if f.GetCourtyard(L).OutlineCount()}
             for s, L in (('F', P.F_CrtYd), ('B', P.B_CrtYd))},
    'fsilk': [[f.GetReference(), silk[g.GetLayer()], a, c, P.ToMM(g.GetWidth())] for f in b.GetFootprints() for g in f.GraphicalItems()
              if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() in silk for a, c in seg(g)]}))
"""


@pytest.fixture(scope='module')
def bd(out):
    r = subprocess.run([str(build.KPY), '-B', '-c', _READ, str(out / 'pad-input.kicad_pcb')], capture_output=True, text=True,
                       check=True, env=build.kicad_env())
    return json.loads(r.stdout.strip().splitlines()[-1])


def _gap(c, r):
    return math.hypot(max(r[0] - c[0], 0, c[0] - r[2]), max(r[1] - c[1], 0, c[1] - r[3]))


def _rgap(a, b):
    return math.hypot(max(b[0] - a[2], 0, a[0] - b[2]), max(b[1] - a[3], 0, a[1] - b[3]))


def _hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _seg(t):
    _, _, w, x0, y0, x1, y1 = t
    return [min(x0, x1) - w / 2, min(y0, y1) - w / 2, max(x0, x1) + w / 2, max(y0, y1) + w / 2]


def test_input_board_builds_clean(out, bd):
    """DRC 0/0, 1212 다리 16개 고정 자리 0.01 안·G만 넷, Q-P1·Q-P2 면 B SOT-23, 신호 구멍 제자리, 구리 붓기 없음,
    굵은 전류 단자 자리가 보드의 같은 넷 띠 패드(마스크 열림) 안."""
    d = json.loads((out / 'drc.json').read_text())
    assert d['violations'] == [] and d['unconnected_items'] == []
    assert all(v['type'] == 'unresolved_variable' and not v['items'] for v in d['harness_baseline'])
    with zipfile.ZipFile(out / 'PAD_INPUT_R1_gerbers.zip') as z:
        names = z.namelist()
    for layer in ('F_Cu', 'B_Cu', 'F_Mask', 'B_Mask', 'F_Silkscreen', 'B_Silkscreen', 'Edge_Cuts'):
        assert any(layer in n for n in names), layer
    assert sorted(n for n in names if n.endswith('.drl')) == ['pad-input.drl']        # 비도금 구멍 없음
    assert (out / 'pad_input_top_1to1.pdf').stat().st_size and (out / 'pad_input_bottom_1to1.pdf').stat().st_size
    pad = {(r, n): (net, at, box, sides, drill, mask, smd) for r, n, net, np, at, box, sides, drill, mask, smd in bd['pads'] if not np}
    assert not [r for r, _, _, np, *_ in bd['pads'] if np]
    s = pcb_input.spec()
    for p in s['parts']:
        if p['custom']:
            assert {n for r, n in pad if r == p['ref']} == {q['num'] for q in p['custom']}, p['ref']      # 뺀 다리는 구멍도 없음
            for q in p['custom']:
                net, at, *_ = pad[p['ref'], q['num']]
                assert math.dist(at, (q['x'], q['y'])) < 0.01 and net == (q['net'] or ''), (p['ref'], q['num'])
        else:                                     # 라이브러리 부품: 패드 k가 만능기판 자리 + 이동표 자리(SOT-23 1 B·2 E·3 C 방향 포함)
            dx, dy, _ = p['move']
            for k, (x, y) in p['targets'].items():
                assert math.dist(pad[p['ref'], k][1], (x + dx, y + dy)) < 0.05 and pad[p['ref'], k][0] == p['pads'][k], (p['ref'], k)
    assert bd['fp']['Q-P1'] == bd['fp']['Q-P2'] == ['SOT-23', 'B']
    assert all(pad[r, n][3] == ['B'] for r in ('Q-P1', 'Q-P2') for n in '123')
    for ref, hole in (('J_ADP', (1, 0)), ('J_LEN', (2, 0)), ('J_OE', (3, 0))):
        net, at, _, sides, drill, *_ = pad[ref, '1']
        assert at == pytest.approx(_kicad(*hole), abs=0.01) and sides == ['F', 'B'] and drill == 1.0, ref
    assert bd['zones'] == 0
    strip = {r: (net, box, mask) for (r, _), (net, _, box, sides, _, mask, smd) in pad.items() if r.startswith('STRIP_')}
    assert len(strip) == 4 and all(m for _, _, m in strip.values())
    assert all(pad[r, '1'][3] == ['F'] and pad[r, '1'][6] for r in strip)
    for ref in HEAVY:
        net, at, *_ = pad[ref, '1']
        assert [r for r, (n, box, _) in strip.items() if n == net and _in(at, box)], ref


def test_standoffs_have_no_copper_on_face_b(bd):
    """돌기 금지 사각형(면 B) 안에 패드·배선·비아 없음(스루홀 패드는 면 B에도 구리)."""
    s = pcb_input.spec()
    # (중심선 상자, 반폭): 배선 끝·비아는 둥글다. 라우터 배선은 가로·세로뿐이라 중심선 상자까지 거리가 실제 거리
    copper = [(box, 0) for _, _, _, np, _, box, sides, *_ in bd['pads'] if 'B' in sides and not np]
    copper += [(_seg(t[:2] + [0] + t[3:]), t[2] / 2) for t in bd['tracks'] if t[0] == 'B']
    copper += [([x, y, x, y], w / 2) for x, y, w, _ in bd['vias']]
    assert all(t[3] == t[5] or t[4] == t[6] for t in bd['tracks'])
    for k in s['keepouts']:
        if k['kind'] == 'copper':
            assert not [b for b, h in copper if _rgap(b, k['rect']) < h + 1e-6 or _hit(b, k['rect'])], k['rect']


def _copper(bd, side, nets=None):
    """그 면 배선·비아(비아는 두 면): (중심선 상자, 반폭). 라우터 배선은 가로·세로뿐이라 중심선 상자까지 거리가 실제 거리.
    nets가 있으면 그 넷만."""
    out = [(_seg(t[:2] + [0] + t[3:]), t[2] / 2) for t in bd['tracks'] if t[0] == side and (nets is None or t[1] in nets)]
    return out + [([x, y, x, y], w / 2) for x, y, w, n in bd['vias'] if nets is None or n in nets]


def _near(bd, sd, hot, nets, gap=0.5):
    """sd 면 패드 hot [(ref, 번호, 상자)]에서 nets 넷 배선·비아(_copper)가 gap 안인 것 [(ref, 번호, 간격)](5 V 테 재기)."""
    return [(r, n, round(_rgap(b, box) - h, 3)) for r, n, box in hot for b, h in _copper(bd, sd, nets) if _rgap(b, box) - h < gap - 1e-6]


def test_signal_tracks_keep_off_exposed_5v(bd):
    """신호 넷(5 V·GND 말고 모두) 배선·비아는 같은 면 드러난 5 V 구리(띠·얹는 패드·5 V 스루홀 패드, 스루홀은 두 면, 1212 산 다리)에서
    0.5 이상: 맨선·우회선·16 AWG를 납땜하다 납이 번지면 GPIO에 5 V가 닿는다."""
    s = pcb_input.spec()
    live = {(p['ref'], q['num']) for p in s['parts'] if p['custom'] for q in p['custom'] if not q['net']}
    nets = {n for _, _, n, *_ in bd['pads']} | {t[1] for t in bd['tracks']}
    signal = nets - POWER - {''}
    assert {'LED_EN', 'ADAPTER_N', 'OE_N', 'Q_P3_G', 'Q_P4_G', 'QA_B', 'QE_B'} <= signal
    for sd in 'FB':
        hot = [(r, n, box) for r, n, net, np, _, box, sides, *_ in bd['pads']
               if not np and sd in sides and (net in FIVE or (r, n) in live)]
        assert hot
        near = _near(bd, sd, hot, signal)
        assert not near, (sd, near)


def test_tracks_keep_off_1212_bodies_and_live_legs(bd):
    """면 A 1212 몸체 밑에 배선·비아 없음(TSSOP 면이 봄). G 말고 남은 다리 5개는 1212 안에서 FET S·D에 이어져 살아 있다:
    두 면 배선·비아가 그 패드에서 0.5 이상."""
    s = pcb_input.spec()
    for p in s['parts']:
        if p['custom']:
            assert not [b for b, h in _copper(bd, 'F') if _rgap(b, p['flat_body']) < h - 1e-6], p['ref']
            for q in p['custom']:
                if not q['net']:
                    leg = [q['x'] - q['w'] / 2, q['y'] - q['h'] / 2, q['x'] + q['w'] / 2, q['y'] + q['h'] / 2]
                    near = [round(_rgap(b, leg) - h, 3) for sd in 'FB' for b, h in _copper(bd, sd) if _rgap(b, leg) - h < 0.5 - 1e-6]
                    assert not near, (p['ref'], q['num'], near)


def test_hand_solder_rules_on_the_board(bd):
    """실크 글 1.0/0.15·같은 면 패드에서 0.2·남의 마당 밖·제 패드가 남의 패드보다 1 mm 넘게 가까움, 판 글 모두, 숨긴 이름 = HIDDEN,
    다른 발자국·다른 넷 패드 0.5 mm 이상, 모든 이름이 Fab(1:1 PDF)에(모선 띠 STRIP_는 Fab 이름 없음, 띠 곁 넷 이름 글이 가름)."""
    s = pcb_input.spec()
    pads = [(r, box, sides) for r, _, _, np, _, box, sides, *_ in bd['pads'] if not np]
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
    # 띠마다 넷 이름 글: 제 띠 0.5 안, 다른 띠에서 2.0 이상(어댑터·출력·470 µF 선을 바꿔 얹지 않게)
    strip = {net: box for r, _, net, _, _, box, *_ in bd['pads'] if r.startswith('STRIP_')}
    net_texts = {t: r for ref, t, sd, r, *_ in bd['texts'] if not ref and t in strip}
    assert set(net_texts) == NET_TEXTS == set(strip)
    for t, r in net_texts.items():
        assert _rgap(r, strip[t]) <= 0.5 and all(_rgap(r, b) >= 2.0 for n, b in strip.items() if n != t), t
    pl = [(r, net, box, set(sides)) for r, _, net, np, _, box, sides, *_ in bd['pads'] if not np]
    near = [(a[0], b[0]) for i, a in enumerate(pl) for b in pl[i + 1:]
            if a[0] != b[0] and a[1] != b[1] and a[3] & b[3] and _rgap(a[2], b[2]) < 0.5 - 1e-6]
    assert not near, near
    want = {p['ref']: p['ref'] for p in s['parts']} | {w['ref']: w['ref'][2:] for w in s['wires'] if w['ref'].startswith('J_')}
    assert {r: n for r, n in want.items() if n not in bd['fab'][r]} == {}
    assert all(bd['fab'][w['ref']] == [] for w in s['wires'] if w['ref'].startswith('STRIP_'))


def test_polarity_marks_at_output_and_cap_landings(bd):
    """J_CP+ 곁 '+', J_STRIP- 곁 '−'(명세 silk 선이 보드에 있음): 제 띠 1.0 안, 다른 넷 띠에서 2.0 이상, 패드에서 0.2 이상.
    J_STRIP+는 +5V_STRIP 글, J_DCN·J_CP-는 GND 글이 1.5 안에 있다."""
    s = pcb_input.spec()
    w = {x['ref']: x for x in s['wires']}
    strip = {net: box for r, _, net, _, _, box, *_ in bd['pads'] if r.startswith('STRIP_')}
    pads = [box for _, _, _, np, _, box, sides, *_ in bd['pads'] if not np and 'F' in sides]
    on_board = {tuple(round(v, 3) for v in x[1:6]) for x in bd['silk'] if x[0] == 'F'}
    for ref, sign in MARKS.items():
        segs = [x for x in s['silk'] if x['why'] == f'{ref} {sign}']
        assert len(segs) == (2 if sign == '+' else 1), ref
        # '+' = 가로 + 세로(세로 1.0 이상), '−' = 세로 하나: 곁의 90° 글(+5V_STRIP)과 같은 쪽으로 읽혀 '|'로 보이지 않게
        vert = [x for x in segs if x['pts'][0][0] == x['pts'][1][0]]
        assert len(vert) == 1 and abs(vert[0]['pts'][1][1] - vert[0]['pts'][0][1]) >= 1.0 - 1e-6, ref
        for x in segs:
            assert tuple(round(v, 3) for v in x['pts'][0] + x['pts'][1] + [x['width']]) in on_board, ref
            h = x['width'] / 2
            r = [min(p[0] for p in x['pts']) - h, min(p[1] for p in x['pts']) - h, max(p[0] for p in x['pts']) + h,
                 max(p[1] for p in x['pts']) + h]
            assert _rgap(r, strip[w[ref]['net']]) <= 1.0 and all(_rgap(r, b) >= 2.0 for n, b in strip.items() if n != w[ref]['net'])
            assert min(_rgap(r, b) for b in pads) >= 0.2 - 1e-6, ref
            assert all(_rgap(r, [vx - vw / 2, vy - vw / 2, vx + vw / 2, vy + vw / 2]) > 0 for vx, vy, vw, _ in bd['vias']), ref
    text = {t: r for ref, t, sd, r, *_ in bd['texts'] if not ref}
    jbox = lambda ref: _rect(w[ref])
    assert _rgap(text['+5V_STRIP'], jbox('J_STRIP+')) <= 1.5
    assert _rgap(text['GND'], jbox('J_DCN')) <= 1.5 and _rgap(text['GND'], jbox('J_CP-')) <= 1.5


def test_1212_gate_marks(bd):
    """1212마다 G 구멍 곁 실크 'G'(1212 판 밖이라 얹은 뒤에도 보임): 가운데가 G 구멍 열(±0.3)에 있고 그 1212 다리 가운데 G가 가장
    가깝고 G 패드에서 2.5 안. 돌려 얹으면 G가 뜬다."""
    s = pcb_input.spec()
    gs = [r for ref, t, sd, r, *_ in bd['texts'] if not ref and t == 'G' and sd == 'F']
    assert len(gs) == 2
    for p in s['parts']:
        if p['custom']:
            g = next(q for q in p['custom'] if q['net'])
            c = lambda r: ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            mine = [r for r in gs if abs(c(r)[0] - g['x']) <= 0.3 and not _hit(r, p['flat_body'])
                    and min(p['custom'], key=lambda q: math.dist(c(r), (q['x'], q['y']))) is g]
            assert len(mine) == 1, p['ref']
            assert not [v for v in bd['vias'] if _rgap(mine[0], [v[0] - v[2] / 2, v[1] - v[2] / 2, v[0] + v[2] / 2, v[1] + v[2] / 2]) <= 0]
            assert _rgap(mine[0], [g['x'] - g['w'] / 2, g['y'] - g['h'] / 2, g['x'] + g['w'] / 2, g['y'] + g['h'] / 2]) <= 2.5


def test_1212_breakouts_fit_only_their_own_site(bd):
    """1212마다 다리 토막 무늬(남은 구멍 자리)를 반 바퀴 돌리거나 뒤집어(좌우·위아래) 판의 아무 구멍 자리에 대 보면, 토막이 모두
    구멍에 드는 곳은 제 자리·제 방향 하나뿐(G가 늘 제 구멍). Q-P4 토막 6개가 Q-P3 자리에, Q-P3 토막이 Q-P4 자리에 맞지 않는다."""
    s = pcb_input.spec()
    holes = {(round(at[0], 2), round(at[1], 2)) for _, _, _, _, at, _, _, drill, *_ in bd['pads'] if drill > 0}
    moves = {'제 방향': lambda u, v: (u, v), '반 바퀴': lambda u, v: (-u, -v), '좌우 뒤집음': lambda u, v: (-u, v), '위아래 뒤집음': lambda u, v: (u, -v)}
    for p in s['parts']:
        if p['custom']:
            x0, y0, x1, y1 = p['flat_body']
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            stubs = [(q['x'] - cx, q['y'] - cy) for q in p['custom']]
            fits = set()
            for name, m in moves.items():
                pat = [m(u, v) for u, v in stubs]
                for hx, hy in holes:
                    dx, dy = hx - pat[0][0], hy - pat[0][1]
                    if all((round(u + dx, 2), round(v + dy, 2)) in holes for u, v in pat):
                        fits.add((name, round(dx, 2), round(dy, 2)))
            assert fits == {('제 방향', round(cx, 2), round(cy, 2))}, (p['ref'], fits)


def test_no_copper_under_net_texts_and_marks(bd):
    """띠 넷 이름 글·1212 'G' 밑(같은 면)에 배선·비아가 없고, 극성 표시 +/− 밑에는 비아가 없고 배선은 그 띠 넷만: 비아 구멍이 글을
    뚫거나 남의 배선이 글자를 가르면 띠를 바꿔 읽는다. 넷 이름 글 자리는 빌드가 배선 전에 잡고, 그 상자를 라우터 금지로 넘긴다.
    '+'는 RE3.1을 +5V_LED 띠에 잇는 길 위라(막으면 +5V_LED가 안 이어짐) 그 띠 넷 배선만 밑을 지난다."""
    s = pcb_input.spec()
    w = {x['ref']: x for x in s['wires']}
    texts = [(t, sd, r) for ref, t, sd, r, *_ in bd['texts'] if not ref and t in NET_TEXTS | {'G'}]
    assert len(texts) == len(NET_TEXTS) + 2
    near = [(t, round(_rgap(b, r) - h, 3)) for t, sd, r in texts for b, h in _copper(bd, sd) if _rgap(b, r) - h < 1e-6]
    nets = {t[1] for t in bd['tracks']} | {v[3] for v in bd['vias']}
    for x in s['silk']:
        r = [min(p[0] for p in x['pts']) - x['width'] / 2, min(p[1] for p in x['pts']) - x['width'] / 2,
             max(p[0] for p in x['pts']) + x['width'] / 2, max(p[1] for p in x['pts']) + x['width'] / 2]
        own = w[x['why'].split()[0]]['net']
        near += [(x['why'], round(_rgap(b, r) - h, 3)) for b, h in _copper(bd, x['side'], nets - {own}) if _rgap(b, r) - h < 1e-6]
        near += [(x['why'], 'via') for vx, vy, vw, _ in bd['vias'] if _rgap([vx, vy, vx, vy], r) - vw / 2 < 1e-6]
    assert not near, near


def test_vias_stay_off_footprint_silk_lines(bd):
    """비아(지름 0.6) 가장자리가 발자국 실크 선(저항 몸체 외곽선 등, 선 굵기 포함)에 닿지 않는다: 업체가 구멍 둘레 실크를 깎아 선이 끊긴다."""
    near = [(ref, [round(v, 2) for v in (x, y)]) for x, y, w, _ in bd['vias'] for ref, sd, a, c, lw in bd['fsilk']
            if perf._seg_point(a, c, (x, y)) < w / 2 + lw / 2 + 1e-6]
    assert not near, near


def test_parts_table_puts_1212_at_its_body_centre(out):
    """자리 표(parts.csv)의 1212 자리 = 1212 판 가운데(뺀 다리 때문에 구멍 평균은 한쪽으로 쏠린다)."""
    rows = {r[0]: r for r in csv.reader((out / 'pad-input_parts.csv').read_text(encoding='utf-8').splitlines())}
    assert (rows['Q-P4'][3], rows['Q-P1'][3]) == ('면 A', '면 B')          # 면 이름은 문서와 같은 면 A·B(명세 faces)
    for p in pcb_input.spec()['parts']:
        if p['custom']:
            x0, y0, x1, y1 = p['flat_body']
            assert (float(rows[p['ref']][4]), float(rows[p['ref']][5])) == pytest.approx(((x0 + x1) / 2, (y0 + y1) / 2), abs=0.006), p['ref']


def test_heights_on_the_board_positions(bd):
    """면 높이 한도 A 6.4·B 1.5(input_board.limits), 몸체 그림이 놓인 자리로 본다. 1212는 명세 몸체 그대로(옮기지 않음)."""
    s = pcb_input.spec()
    lim = pb.input_board().limits
    assert sorted((z['layer'], z['max_h']) for z in s['zones']) == [('B', lim['B']), ('F', lim['A'])]
    for p in s['parts']:
        assert p['h'] <= lim['A' if p['side'] == 'F' else 'B'], p['ref']
        if p['custom']:
            b = bd['body'][p['ref']]
            u = [min(v[0] for v in b), min(v[1] for v in b), max(v[2] for v in b), max(v[3] for v in b)]
            assert u == pytest.approx(p['flat_body'], abs=0.06), p['ref']


def test_committed_order_bundle_is_this_build(out):
    """저장소 output/pad-pcb/input이 지금 코드로 만든 것과 같다(Gerber·드릴은 날짜 줄만 뺀다, 줄 끝은 보지 않음)."""
    git = HW / 'output' / 'pad-pcb' / 'input'
    for f in ('pad-input.kicad_pcb', 'pad-input_pads.json', 'pad-input_parts.csv', 'drc.json', 'pad_input_spec.json'):
        assert (out / f).read_text(encoding='utf-8').splitlines() == (git / f).read_text(encoding='utf-8').splitlines(), f
    names = lambda d: sorted(f.name for f in (d / 'gerbers').iterdir() if f.is_file())
    undated = lambda f: [x for x in f.read_text().splitlines() if not re.search(r'CreationDate| date \d{4}-', x)]
    assert names(out) == names(git) and len(names(git)) == 9
    for n in names(git):
        assert undated(out / 'gerbers' / n) == undated(git / 'gerbers' / n), n
