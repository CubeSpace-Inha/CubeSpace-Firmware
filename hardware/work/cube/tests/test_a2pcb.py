import json
import math
import pytest
from work.cube.params import P
from work.cube import a2pcb, perfboard as pb
from work.boards import perf
from work import circuit_data as cd
from work.cube.tests.test_perfboard import ALIAS, RENAME, ON_A2

LAYER = {'A': 'F', 'B': 'B'}
THT_LIBS = ('Resistor_THT', 'Diode_THT', 'LED_THT', 'Package_TO_SOT_THT')
WIDE = {'DOCK5V', 'DOCK_RAW', 'GND', 'V5_A1', 'VBAT'}


def _part(s, ref):
    return next(p for p in s['parts'] if p['ref'] == ref)


def _overlap(a, b, eps=1e-6):
    return a[0] < b[2] - eps and b[0] < a[2] - eps and a[1] < b[3] - eps and b[1] < a[3] - eps


def _center(r):
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2


def _bodies(parts, face):
    """[(ref, KiCad 사각형, 높이)] perf 방식 몸체."""
    return [(p.ref, a2pcb.rect_to_kicad(r), h) for p in parts for f, k, r, h in perf.footprints(p)
            if f == face and k == 'body']


def test_coordinates_are_not_mirrored():
    assert a2pcb.to_kicad(*P().hole(0, 0)) == pytest.approx((1.27, 21.59))
    s = a2pcb.spec(); w = {x['ref']: (x['x'], x['y']) for x in s['wires']}
    assert w['J_P1'] == pytest.approx(a2pcb.to_kicad(*P().hole(2, 0)))
    assert w['J_S1COM'] == pytest.approx(a2pcb.to_kicad(*P().hole(9, 8)))
    d1 = _part(s, 'D1')
    assert d1['side'] == 'B'   # 아랫면, 패드 중심 = (5,5)·(6,5) 구멍
    assert d1['targets'] == {'1': pytest.approx(a2pcb.to_kicad(*P().hole(6, 5))),     # 패드 1 = K
                             '2': pytest.approx(a2pcb.to_kicad(*P().hole(5, 5)))}     # 패드 2 = A
    assert (d1['x'], d1['y']) == pytest.approx(a2pcb.to_kicad(*P().hole(5.5, 5)))
    r3 = _part(s, 'R3')
    assert r3['pads'] == {'1': 'IR_B', '2': 'GND'}      # 회로 원본 R3 '1'·'2'
    assert r3['targets'] == {'1': pytest.approx(a2pcb.to_kicad(*P().hole(7, 8))),
                             '2': pytest.approx(a2pcb.to_kicad(*P().hole(4, 8)))}
    # 외부 전선 패드 19곳은 perfboard 구멍 그대로, U1 4선만 윗면 SMD
    holes = {x.ref: x.pins[''] for x in pb.PARTS if x.pkg == 'WIRE'}
    assert len(s['wires']) == len(holes) == 19
    for x in s['wires']:
        assert (x['x'], x['y']) == pytest.approx(a2pcb.to_kicad(*P().hole(*holes[x['ref']])))
    assert {x['ref'] for x in s['wires'] if x['smd']} == {'J_INP', 'J_INN', 'J_OUTP', 'J_OUTN'}
    assert all(x['side'] == 'F' for x in s['wires'] if x['smd'])
    assert all(x['side'] == 'B' for x in s['wires'] if not x['smd'])   # 아랫면에서 넣는다
    # 외형: params의 A2 값, 앞(큐브 Y 작은 쪽 = KiCad y 큰 쪽) 모서리 두 곳 깎음
    p = P()
    W, D, ch = p.A2_W, p.A2_D, p.A2_CHAMFER
    assert (W, D, ch) == (30.48, 22.86, 5.0)
    assert [tuple(v) for v in s['outline']] == pytest.approx(
        [(0, 0), (W, 0), (W, D - ch), (W - ch, D), (ch, D), (0, D - ch)])


def test_every_a2_circuit_part_is_placed_once_with_matching_nets():
    s = a2pcb.spec()
    refs = [p['ref'] for p in s['parts']]
    assert len(refs) == len(set(refs))
    assert set(refs) - {'C3B', 'D2B'} == set(ON_A2)
    diode = {'1': 'K', '2': 'A'}               # KiCad 관례: 패드 1 = K
    to92 = {'1': 'E', '2': 'B', '3': 'C'}      # 2N3904 onsemi 배치
    for p in s['parts']:
        if p['ref'] in ('C3B', 'D2B'):
            continue
        cp = cd.C.parts[p['ref']]
        net = {n: RENAME.get(v, v) for n, v in p['pads'].items()}
        assert len(net) == len(cp['pins']), p['ref']
        if cp['kind'] in ('R', 'C'):           # 패드 1·2 = 회로 '1'·'2'(핀마다)
            want = dict(cp['pins'])
        elif cp['kind'] in ('D', 'LED'):
            want = {n: cp['pins'][diode[n]] for n in net}
        elif p['ref'] == 'Q1':
            want = {n: cp['pins'][to92[n]] for n in net}
        else:                                  # SOT-23: 패드 n = 회로 n번 핀(1G·2S·3D, 1B·2E·3C)
            want = {n: next(v for k, v in cp['pins'].items() if k[0] == n) for n in net}
        assert net == want, p['ref']
    c3, c3b = _part(s, 'C3'), _part(s, 'C3B')
    assert c3b['pads'] == c3['pads'] == {'1': 'DOCK5V', '2': 'DOCK_PULSE'}
    d2, d2b = _part(s, 'D2'), _part(s, 'D2B')              # D2B 패드 1 = K = 회로 D2의 K
    assert d2b['pads'] == d2['pads'] == {'1': 'DOCK5V', '2': 'DOCK_RAW'}
    assert {n: RENAME.get(v, v) for n, v in d2b['pads'].items()} == {n: cd.C.parts['D2']['pins'][diode[n]] for n in '12'}
    for w in s['wires']:                       # 외부 전선 패드의 넷도 회로 원본과 같다
        ref, _, pin = ALIAS[w['ref']].partition('.')
        assert RENAME.get(w['net'], w['net']) == cd.C.parts[ref]['pins'][pin], w['ref']


def test_faces_zones_heights_and_keepouts():
    s = a2pcb.spec()
    perf_face = {x.ref: x.face for x in pb.PARTS}
    for p in s['parts']:                       # 부품 면은 perfboard의 면
        if p['ref'] not in ('C3B', 'D2B'):
            assert p['side'] == LAYER[perf_face[p['ref']]], p['ref']
    # 높이: 윗면 u1 구역 ≤ 1.5, 윗면 그 밖 ≤ 3.0, 아랫면 ≤ 5.4
    (z,) = s['zones']
    assert (z['layer'], z['max_h']) == ('F', 1.5)
    placed = [x for x in pb.PARTS if x.ref in perf_face and x.pkg not in ('WIRE', 'JOINT')] + [a2pcb.C3B, a2pcb.D2B]
    for ref, rect, h in _bodies(placed, 'A'):
        assert h <= (z['max_h'] if _overlap(rect, z['rect']) else 3.0), ref
        assert h == _part(s, ref)['h']
    for ref, rect, h in _bodies(placed, 'B'):
        assert h <= 5.4, ref
        assert h == _part(s, ref)['h']
    # 외부 전선 패드·스루홀 패드는 구리 금지 사각형(기둥 4곳·트레이 벽 2곳) 밖
    copper = [k for k in s['keepouts'] if k['kind'] == 'copper']
    assert sorted((k['layer'], k['why']) for k in copper) == [('B', '뚜껑 기둥')] * 4 + [('F', '트레이 벽')] * 2
    pads = [(w['x'], w['y'], 1.0 if w['smd'] else 0.9) for w in s['wires']]      # 반폭: SMD 2.0 사각, 스루홀 Ø1.8
    pads += [(x, y, 0.9) for p in s['parts'] if p['lib'] in THT_LIBS for x, y in p['targets'].values()]
    assert len(pads) == 19 + 8 * 2 + 3      # 스루홀 부품: R1·R2·R3·R4·R5·R8·D1·D2 두 다리, Q1 세 다리
    for k in copper:
        for x, y, hw in pads:
            assert not _overlap((x - hw, y - hw, x + hw, y + hw), k['rect']), (x, y, k['why'])
    # 아랫면 뒤 끝 0.8 띠: R3 말고 부품 몸체 없음
    (strip,) = [k for k in s['keepouts'] if k['kind'] == 'body']
    assert strip['layer'] == 'B' and strip['rect'][1] == 0 and strip['rect'][3] == pytest.approx(0.8)
    assert {ref for ref, rect, _ in _bodies(placed, 'B') if _overlap(rect, strip['rect'])} == {'R3'}
    assert all(k['rect'][0] <= k['rect'][2] and k['rect'][1] <= k['rect'][3] for k in s['keepouts'])
    # C3B: 같은 두 넷, C3과 같은 면·높이, 같은 면의 다른 부품과 안 겹침
    c3, c3b = _part(s, 'C3'), _part(s, 'C3B')
    assert c3b['nc'] and not c3['nc']
    assert c3b['pads'] == c3['pads'] == {'1': 'DOCK5V', '2': 'DOCK_PULSE'}
    assert (c3b['side'], c3b['h'], c3b['lib'], c3b['fp']) == (c3['side'], c3['h'], c3['lib'], c3['fp'])
    mine = [r for f, k, r, h in perf.footprints(a2pcb.C3B) if f == 'B']
    others = [r for x in pb.PARTS for f, k, r, h in perf.footprints(x) if f == 'B']
    assert mine and not any(_overlap(a, b) for a in mine for b in others)
    # D2B: D2와 같은 두 넷·면, PMEG2010ER SOD-123W(Nexperia 자료 v.3 8쪽 높이 ≤ 1.1). 다른 부품과 안 겹침은 보드 시험(마당)
    d2, d2b = _part(s, 'D2'), _part(s, 'D2B')
    assert d2b['nc'] and not d2['nc'] and d2b['side'] == d2['side'] == 'B'
    assert (d2b['value'], d2b['lib'], d2b['fp'], d2b['h']) == ('PMEG2010ER', 'Diode_SMD', 'Nexperia_CFP3_SOD-123W', 1.1)
    assert [p['ref'] for p in s['parts'] if p['nc']] == ['C3B', 'D2B']
    # 규칙
    assert s['rules'] == {'clear': 0.2, 'edge': 0.3, 'via_d': 0.6, 'via_drill': 0.3,
                          'width': {**{n: 0.5 for n in WIDE}, '*': 0.3}}
    assert s['net_class_wide'] == sorted(WIDE)


def test_pad_targets_rot_and_pin_conventions():
    s = a2pcb.spec()
    for p in s['parts']:                       # rot = KiCad 앞면 보기에서 패드 1 → 마지막 패드 방향
        t = list(p['targets'].values())
        want = math.degrees(math.atan2(-(t[-1][1] - t[0][1]), t[-1][0] - t[0][0])) % 360
        assert 0 <= p['rot'] < 360 and abs((p['rot'] - want + 180) % 360 - 180) < 1e-4, p['ref']
    # SOT-23: x,y = 몸체 중심, 패드 자리 = 다리 사각형 중심
    body, feet, _ = perf.sot_geometry(next(x for x in pb.PARTS if x.ref == 'Q2'))
    q2 = _part(s, 'Q2')
    assert (q2['x'], q2['y']) == pytest.approx(_center(a2pcb.rect_to_kicad(body)))
    assert q2['targets']['3'] == pytest.approx(_center(a2pcb.rect_to_kicad(feet['D'])))
    assert q2['pads'] == {'1': 'PWR_GATE', '2': 'VBAT', '3': 'V5_A1'}
    assert _part(s, 'Q1')['pads'] == {'1': 'GND', '2': 'IR_B', '3': 'IR_K'}
    assert _part(s, 'D1')['pads'] == {'1': 'IR_K', '2': 'IR_A'}
    assert _part(s, 'D2')['pads'] == _part(s, 'D2B')['pads'] == {'1': 'DOCK5V', '2': 'DOCK_RAW'}


def test_write_spec_is_utf8_json(tmp_path):
    out = tmp_path / 'sub' / 'a2pcb_spec.json'
    a2pcb.write_spec(out)
    text = out.read_text(encoding='utf-8')
    assert json.loads(text) == json.loads(json.dumps(a2pcb.spec()))
    assert '뚜껑 기둥' in text
