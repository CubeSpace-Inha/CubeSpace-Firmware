import json
import math
import re
import subprocess
import zipfile
from pathlib import Path
import pytest
from work.dock import pcb_input as pcb, boards as db
from work import build_pcb as build

HW = Path(__file__).resolve().parents[3]
# 실크에서 숨긴 이름: 모든 단자가 자기 넷 띠 안이라 어느 글 자리에서도 띠 패드가 제 패드만큼 가깝다(1 mm 차이 불가).
# 1:1 PDF의 Fab 이름으로 찾고, 판에는 극성 글(+5V·GND)이 띠 곁에 있다
HIDDEN = {'DC+', 'DC-', 'BUS+', 'BUS-', 'CD+', 'CD-', 'STRIP_BUS5V_1', 'STRIP_GND_1'}
TERMS = {'J_DC+', 'J_BUS+', 'J_CD+', 'J_DC-', 'J_BUS-', 'J_CD-'}
AWG20 = 0.812 / 2           # 모선 맨선 반지름


def _inside(a, b, tol=1e-6):
    return b[0] - tol <= a[0] and b[1] - tol <= a[1] and a[2] <= b[2] + tol and a[3] <= b[3] + tol


def _rect(w):
    return [w['x'] - w['w'] / 2, w['y'] - w['h'] / 2, w['x'] + w['w'] / 2, w['y'] + w['h'] / 2]


def _rgap(a, b):
    return math.hypot(max(b[0] - a[2], 0, a[0] - b[2]), max(b[1] - a[3], 0, a[1] - b[3]))


def test_spec_keeps_perfboard_outline_terminals_and_nets():
    s = pcb.spec()
    assert s['name'] == 'dock-input' and s['zip'] == 'DOCK_INPUT_R1_gerbers.zip' and s['parts'] == [] and s['fixed'] == []
    assert s['outline'] == [[0, 0], [15.24, 0], [15.24, 7.62], [0, 7.62]]
    w = {x['ref']: x for x in s['wires']}
    # 만능기판 (0,0) → (1.27, 6.35), (5,2) → (13.97, 1.27), (3,0) → (8.89, 6.35): 뒤집힘·거울상 없음
    assert {r: (w[r]['x'], w[r]['y'], w[r]['side'], w[r]['smd']) for r in TERMS} == {
        'J_DC+': (1.27, 6.35, 'F', True), 'J_BUS+': (13.97, 6.35, 'F', True), 'J_CD+': (8.89, 6.35, 'F', False),
        'J_DC-': (1.27, 1.27, 'F', True), 'J_BUS-': (13.97, 1.27, 'F', True), 'J_CD-': (8.89, 1.27, 'F', False)}
    net = {r: x['net'] for r, x in w.items() if r in TERMS}
    assert {n: {r for r, v in net.items() if v == n} for n in set(net.values())} == \
        {n: {r for r in ms if r.startswith('J_')} for n, ms in db.IN_NETS.items()}
    assert s['rules']['width'] == {'BUS5V': 0.5, 'GND': 0.5, '*': 0.3} and s['net_class_wide'] == ['BUS5V', 'GND']
    lim = db.input_board().limits
    assert sorted((z['layer'], z['max_h']) for z in s['zones']) == [('B', lim['B']), ('F', lim['A'])] == [('B', 8.0), ('F', 8.0)]


def test_cd_leg_holes_fit_the_bought_cap():
    # 삼영 KMG 8 × 11.5 다리 Φd 0.6(KMG Series 데이터시트 1쪽 DIMENSIONS 표, ΦD 8). 윗면(면 A)에서 넣어 아랫면 납땜, 외부 전선 규칙 Ø1.0/1.8
    w = {x['ref']: x for x in pcb.spec()['wires']}
    for r in ('J_CD+', 'J_CD-'):
        assert (w[r]['drill'], w[r]['w'], w[r]['h'], w[r]['side']) == (1.0, 1.8, 1.8, 'F')
        assert w[r]['drill'] >= pcb.KMG_LEAD + 0.3
    assert pcb.KMG_LEAD == 0.6


def test_strips_cover_the_busbars_and_every_heavy_terminal():
    """띠(면 A 얹는 SMD, 폭 2.0 ≥ 1.8, 가장자리 0.3 넘게): + 행 0, − 행 2의 모선 구멍 열 0~5를 AWG20째 덮고, 굵은 전류 단자
    J_DC±·J_BUS±(패드 전체)와 C-D 다리 구멍 J_CD±(링 전체)가 자기 넷 띠 안. 다른 넷 띠끼리 0.5 넘게."""
    s = pcb.spec()
    w = {x['ref']: x for x in s['wires']}
    strips = {x['net']: x for x in s['wires'] if x['ref'].startswith('STRIP_')}
    assert sorted(x['ref'] for x in strips.values()) == ['STRIP_BUS5V_1', 'STRIP_GND_1']
    assert {n: _rect(x) for n, x in strips.items()} == {
        'BUS5V': pytest.approx([0.32, 5.30, 14.92, 7.30]), 'GND': pytest.approx([0.32, 0.32, 14.92, 2.32])}
    for n, x in strips.items():
        assert x['side'] == 'F' and x['smd'] and x['drill'] is None and min(x['w'], x['h']) == 2.0
        r = _rect(x)
        assert min(r[0], r[1], 15.24 - r[2], 7.62 - r[3]) >= 0.3 + 0.02
        for wi in db.IN_WIRES:
            if wi.net == n:
                for c, row in wi.path:
                    hx, hy = 1.27 + 2.54 * c, 6.35 - 2.54 * row
                    assert _inside([hx - AWG20, hy - AWG20, hx + AWG20, hy + AWG20], r), (n, c, row)
    for t in TERMS:
        assert _inside(_rect(w[t]), _rect(strips[w[t]['net']])), t
    assert _rgap(_rect(strips['BUS5V']), _rect(strips['GND'])) >= 0.5


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    """빌드를 한 번 돌린 출력 폴더(저장소의 output/dock-pcb는 건드리지 않음)."""
    if not build.CLI.exists():
        pytest.skip('KiCad 10 없음')
    d = tmp_path_factory.mktemp('dock-input')
    assert build.main('dock-input', d) == 0
    return d


_READ = """
import json, sys, pcbnew as P
b = P.LoadBoard(sys.argv[1])
mm = lambda v: [P.ToMM(v.x), P.ToMM(v.y)]
box = lambda r: [P.ToMM(r.GetLeft()), P.ToMM(r.GetTop()), P.ToMM(r.GetRight()), P.ToMM(r.GetBottom())]
on = lambda q: [s for s, L in (('F', P.F_Cu), ('B', P.B_Cu), ('FM', P.F_Mask), ('BM', P.B_Mask)) if q.IsOnLayer(L)]
silk = {P.F_SilkS: 'F', P.B_SilkS: 'B'}
size = lambda t: [P.ToMM(t.GetTextHeight()), P.ToMM(t.GetTextThickness())]
texts = [[f.GetReference(), t.GetText(), silk[t.GetLayer()], box(t.GetBoundingBox())] + size(t) for f in b.GetFootprints()
         for t in [f.Reference()] + [g for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT']
         if t.IsVisible() and t.GetLayer() in silk]
texts += [['', t.GetText(), silk[t.GetLayer()], box(t.GetBoundingBox())] + size(t) for t in b.Drawings()
          if t.GetClass() == 'PCB_TEXT' and t.GetLayer() in silk]
print(json.dumps({
    'texts': texts,
    'pads': [[f.GetReference(), q.GetNetname(), mm(q.GetPosition()), box(q.GetBoundingBox()), on(q), P.ToMM(q.GetDrillSizeX())]
             for f in b.GetFootprints() for q in f.Pads()],
    'tracks': [[t.GetLayerName()[0], t.GetNetname(), P.ToMM(t.GetWidth())] + mm(t.GetStart()) + mm(t.GetEnd())
               for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK'],
    'vias': [mm(t.GetPosition()) for t in b.GetTracks() if t.GetClass() == 'PCB_VIA'],
    'fab': {f.GetReference(): [g.GetShownText(True) for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT'
                               and g.GetLayer() in (P.F_Fab, P.B_Fab)] for f in b.GetFootprints()},
    'text_at': [[t.GetText(), silk[t.GetLayer()]] + mm(t.GetPosition()) for t in b.Drawings()
                if t.GetClass() == 'PCB_TEXT' and t.GetLayer() in silk],
    'silk': [[silk[g.GetLayer()]] + mm(g.GetStart()) + mm(g.GetEnd()) + [P.ToMM(g.GetWidth())] for g in b.Drawings()
             if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() in silk]}))
"""


@pytest.fixture(scope='module')
def bd(out):
    """저장한 보드를 pcbnew로 다시 읽은 것."""
    r = subprocess.run([str(build.KPY), '-B', '-c', _READ, str(out / 'dock-input.kicad_pcb')], capture_output=True, text=True,
                       check=True, env=build.kicad_env())
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_input_board_builds_clean(out, bd):
    """DRC 0/0, 주문 묶음, 단자 고정 자리(0.01 안)·넷, 띠는 마스크 없음(면 A 드러난 구리), 면 B 구리는 C-D 다리 링뿐, 비아 없음,
    배선은 자기 넷 띠 안에만(구리가 띠 밖으로 전류를 나르지 않음), 굵은 전류 단자가 보드에서도 자기 넷 띠 안."""
    d = json.loads((out / 'drc.json').read_text())
    assert d['violations'] == [] and d['unconnected_items'] == []
    assert all(v['type'] == 'unresolved_variable' and not v['items'] for v in d['harness_baseline'])
    with zipfile.ZipFile(out / 'DOCK_INPUT_R1_gerbers.zip') as z:
        names = z.namelist()
    for layer in ('F_Cu', 'B_Cu', 'F_Mask', 'B_Mask', 'F_Silkscreen', 'B_Silkscreen', 'Edge_Cuts'):
        assert any(layer in n for n in names), layer
    assert sum(n.endswith('.drl') for n in names) == 1
    assert (out / 'dock_input_top_1to1.pdf').stat().st_size and (out / 'dock_input_bottom_1to1.pdf').stat().st_size
    pads = {r: (net, at, bx, on, drill) for r, net, at, bx, on, drill in bd['pads']}
    want = {'J_DC+': ('BUS5V', (1.27, 6.35)), 'J_BUS+': ('BUS5V', (13.97, 6.35)), 'J_CD+': ('BUS5V', (8.89, 6.35)),
            'J_DC-': ('GND', (1.27, 1.27)), 'J_BUS-': ('GND', (13.97, 1.27)), 'J_CD-': ('GND', (8.89, 1.27)),
            'STRIP_BUS5V_1': ('BUS5V', (7.62, 6.30)), 'STRIP_GND_1': ('GND', (7.62, 1.32))}
    assert set(pads) == set(want)
    for k, (net, at) in want.items():
        assert pads[k][0] == net and pads[k][1] == pytest.approx(at, abs=0.01), k
    for k in ('STRIP_BUS5V_1', 'STRIP_GND_1'):
        assert pads[k][3] == ['F', 'FM'], k                              # 면 A 구리 + 마스크 열림
    assert {k for k, v in pads.items() if 'B' in v[3]} == {'J_CD+', 'J_CD-'}
    assert pads['J_CD+'][4] == pads['J_CD-'][4] == 1.0
    strip = {pads[k][0]: pads[k][2] for k in ('STRIP_BUS5V_1', 'STRIP_GND_1')}
    for t in TERMS:
        assert _inside(pads[t][2], strip[pads[t][0]], 0.001), t
    assert bd['vias'] == [] and all(t[0] == 'F' for t in bd['tracks'])
    for L, net, w, x0, y0, x1, y1 in bd['tracks']:
        seg = [min(x0, x1) - w / 2, min(y0, y1) - w / 2, max(x0, x1) + w / 2, max(y0, y1) + w / 2]
        assert _inside(seg, strip[net], 0.001), (net, seg)


def test_hand_solder_rules_on_the_board(bd):
    """실크 글 1.0/0.15·같은 면 패드에서 0.2, 판 글(극성 +5V·GND, 판 이름) 모두 있음, 극성 글은 자기 넷 띠에 0.5 넘게 더 가깝다
    (띠 사이 빈 줄 2.6에 글 상자 1.7이라 1.0 차이는 못 냄),
    숨긴 이름 = HIDDEN(두 방향), 다른 넷 패드 0.5 mm 이상, 단자 이름이 모두 Fab(1:1 PDF)에(모선 띠 STRIP_는 Fab 이름 없음)."""
    s = pcb.spec()
    pads = [(r, net, bx, on) for r, net, at, bx, on, _ in bd['pads']]
    assert sorted(t for ref, t, *_ in bd['texts'] if not ref) == sorted(x['text'] for x in s['texts'])
    for ref, txt, sd, r, h, w in bd['texts']:
        assert h >= 1.0 - 1e-6 and w >= 0.15 - 1e-6, (ref, txt)
        assert not [q for q, _, b, on in pads if sd in on and _rgap(r, b) < 0.2 - 1e-6], (ref, txt)
    strip = {net: bx for r, net, bx, _ in pads if r.startswith('STRIP_')}
    for ref, txt, sd, r, *_ in bd['texts']:
        if txt in ('+5V', 'GND'):
            mine, other = ('BUS5V', 'GND') if txt == '+5V' else ('GND', 'BUS5V')
            assert sd == 'F' and _rgap(r, strip[mine]) + 0.5 < _rgap(r, strip[other]), txt
    shown = {ref for ref, *_ in bd['texts'] if ref}
    refs = {w['ref'] for w in s['wires']}
    assert {r[2:] if r.startswith('J_') else r for r in refs - shown} == HIDDEN
    assert {r[2:] if r.startswith('J_') else r for r in refs} >= HIDDEN
    near = [(a[0], b[0]) for i, a in enumerate(pads) for b in pads[i + 1:]
            if a[0] != b[0] and a[1] != b[1] and set(a[3]) & set(b[3]) & {'F', 'B'} and _rgap(a[2], b[2]) < 0.5 - 1e-6]
    assert not near, near
    want = {w['ref']: w['ref'][2:] for w in s['wires'] if w['ref'].startswith('J_')}
    assert {r: n for r, n in want.items() if n not in bd['fab'][r]} == {}
    assert all(bd['fab'][w['ref']] == [] for w in s['wires'] if w['ref'].startswith('STRIP_'))


def test_cd_polarity_marks_on_the_solder_face(bd):
    """C-D 다리를 납땜하는 면 B에 J_CD+ 곁 '+'(가로·세로 1.0), J_CD- 곁 '−'(가로 1.0): 굵기 ≥ 0.15, 패드에서 0.2 이상, 제 링에서
    1.0 안, 남의 링보다 2.0 넘게 가깝다(거꾸로 달면 470 µF가 역전압)."""
    s = pcb.spec()
    ring = {r: bx for r, _, _, bx, on, _ in bd['pads'] if r in ('J_CD+', 'J_CD-')}
    pads = [bx for _, _, _, bx, on, _ in bd['pads'] if 'B' in on]
    on_board = {tuple(round(v, 3) for v in x[1:6]) for x in bd['silk'] if x[0] == 'B'}
    for ref, sign in (('J_CD+', '+'), ('J_CD-', '-')):
        segs = [x for x in s['silk'] if x['why'] == f'{ref} {sign}']
        assert len(segs) == (2 if sign == '+' else 1) and all(x['side'] == 'B' and x['width'] >= 0.15 for x in segs), ref
        assert all(max(abs(x['pts'][1][0] - x['pts'][0][0]), abs(x['pts'][1][1] - x['pts'][0][1])) >= 1.0 - 1e-6 for x in segs), ref
        assert all(tuple(round(v, 3) for v in x['pts'][0] + x['pts'][1] + [x['width']]) in on_board for x in segs), ref
        h = segs[0]['width'] / 2
        pts = [q for x in segs for q in x['pts']]
        r = [min(q[0] for q in pts) - h, min(q[1] for q in pts) - h, max(q[0] for q in pts) + h, max(q[1] for q in pts) + h]
        other = 'J_CD-' if ref == 'J_CD+' else 'J_CD+'
        assert min(_rgap(r, b) for b in pads) >= 0.2 - 1e-6 and _rgap(r, ring[ref]) <= 1.0, ref
        assert _rgap(r, ring[ref]) + 2.0 < _rgap(r, ring[other]), ref


def test_dc_end_polarity_marks_hug_their_strip(bd):
    """어댑터 선을 얹는 면 A의 DC 끝: J_DC+ 열에 '+'(가로·세로 1.0), J_DC- 열에 '−'(가로 1.0)가 보드에 있고, 면 A 패드에서 0.2 이상,
    제 띠에서 0.3 안, 남의 띠는 그보다 1.0 넘게 멀다(+5V 글은 0.25 / 1.03뿐)."""
    s = pcb.spec()
    w = {x['ref']: x for x in s['wires']}
    strip = {net: bx for r, net, _, bx, on, _ in bd['pads'] if r.startswith('STRIP_')}
    pads = [bx for _, _, _, bx, on, _ in bd['pads'] if 'F' in on]
    on_board = {tuple(round(v, 3) for v in x[1:6]) for x in bd['silk'] if x[0] == 'F'}
    for ref, sign, mine, other in (('J_DC+', '+', 'BUS5V', 'GND'), ('J_DC-', '-', 'GND', 'BUS5V')):
        segs = [x for x in s['silk'] if x['why'] == f'{ref} {sign}']
        assert len(segs) == (2 if sign == '+' else 1) and all(x['side'] == 'F' and x['width'] >= 0.15 for x in segs), ref
        assert all(tuple(round(v, 3) for v in x['pts'][0] + x['pts'][1] + [x['width']]) in on_board for x in segs), ref
        h = segs[0]['width'] / 2
        pts = [q for x in segs for q in x['pts']]
        r = [min(q[0] for q in pts) - h, min(q[1] for q in pts) - h, max(q[0] for q in pts) + h, max(q[1] for q in pts) + h]
        assert (r[0] + r[2]) / 2 == pytest.approx(w[ref]['x']), ref
        assert min(_rgap(r, b) for b in pads) >= 0.2 - 1e-6 and _rgap(r, strip[mine]) <= 0.3, ref
        assert _rgap(r, strip[mine]) + 1.0 < _rgap(r, strip[other]), ref


def test_spec_text_anchors_are_the_placed_texts(bd):
    """명세 판 글 자리(x, y) = 보드에 놓인 글 자리(0.01 안): 명세를 읽는 사람(조립 가이드)이 보드와 같은 자리를 본다."""
    at = {(t, sd): (x, y) for t, sd, x, y in bd['text_at']}
    for t in pcb.spec()['texts']:
        assert at[t['text'], t['side']] == pytest.approx((t['x'], t['y']), abs=0.01), t['text']


def test_committed_order_bundle_is_this_build(out):
    """저장소 output/dock-pcb/input이 지금 코드로 만든 것과 같다(Gerber·드릴은 날짜 줄만 뺀다, 줄 끝은 보지 않음)."""
    git = HW / 'output' / 'dock-pcb' / 'input'
    for f in ('dock-input.kicad_pcb', 'dock-input_pads.json', 'dock-input_parts.csv', 'drc.json', 'dock_input_spec.json'):
        assert (out / f).read_text(encoding='utf-8').splitlines() == (git / f).read_text(encoding='utf-8').splitlines(), f
    names = lambda d: sorted(f.name for f in (d / 'gerbers').iterdir() if f.is_file())
    undated = lambda f: [x for x in f.read_text().splitlines() if not re.search(r'CreationDate| date \d{4}-', x)]
    assert names(out) == names(git) and len(names(git)) == 9
    for n in names(git):
        assert undated(out / 'gerbers' / n) == undated(git / 'gerbers' / n), n
