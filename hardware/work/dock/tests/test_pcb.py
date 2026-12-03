import json
import math
import re
import subprocess
import zipfile
from pathlib import Path
import pytest
from work.dock import pcb, boards as db
from work import build_pcb as build

HW = Path(__file__).resolve().parents[3]
# 실크에서 숨긴 이름(자리가 없거나 남의 패드가 1 mm 안쪽으로 더 가까움). 1:1 PDF의 Fab 이름으로 찾는다
HIDDEN = {'PTC1'}       # 판 모서리: 오른쪽은 PTC2·P+, 아래는 BP 패드라 1 mm 차이 나는 자리가 없다


def test_pogo_pins_stay_at_the_dock_document_pitch():
    s = pcb.spec('dock-pogo'); c = {p['ref']: p for p in s['parts']}
    assert c['P+']['custom'][0]['x'] == pytest.approx(3.81) and c['P-']['custom'][0]['x'] == pytest.approx(19.05)
    assert c['P+']['custom'][0]['y'] == pytest.approx(3.81) == c['P-']['custom'][0]['y']
    assert c['P-']['custom'][0]['x'] - c['P+']['custom'][0]['x'] == pytest.approx(15.24)       # 03-도크 3.2 간격
    # Mill-Max 0906-1 꼬리 Ø0.432 ± 0.051, 마감 구멍 ≥ 꼬리 + 0.102(데이터시트 4쪽 주 12) → ≥ 0.585. 면 A 링은 어깨 Ø1.829 밑
    for ref, net in (('P+', 'POGO+'), ('P-', 'GND')):
        (q,) = c[ref]['custom']
        assert q['net'] == net and q['drill'] >= 0.432 + 0.051 + 0.102 and q['drill'] < q['w'] <= 1.829 and q['shape'] == 'circle'
        assert c[ref]['side'] == 'F' and c[ref]['h'] <= 4.6 and c[ref]['flat_body']


def test_pogo_screw_holes_and_head_keepouts():
    # 나사 구멍 (1,0)·(7,0) = 비도금 Ø2.2 at (3.81, 11.43)·(19.05, 11.43), 면 B copper 금지 사각형(머리 지름 + 0.5)
    s = pcb.spec('dock-pogo')
    holes = sorted((q['x'], q['y'], q['w'], q['h'], q['drill'], q['net']) for p in s['parts'] if p['ref'].startswith('H')
                   for q in p['custom'])
    assert holes == [(3.81, 11.43, 2.2, 2.2, 2.2, None), (19.05, 11.43, 2.2, 2.2, 2.2, None)]
    keep = sorted(k['rect'] for k in s['keepouts'] if k['layer'] == 'B')
    h = (3.8 + 0.5) / 2
    assert keep == [pytest.approx([x - h, 11.43 - h, x + h, 11.43 + h]) for x in (3.81, 19.05)]
    assert all(p['side'] == 'B' and p['flat_body'] for p in s['parts'] if p['ref'].startswith('H'))


def test_spec_keeps_perfboard_outline_wires_and_nets():
    s = pcb.spec('dock-pogo')
    # 만능기판 22.86 × 12.7에서 0행(앞벽, KiCad y 큰 쪽) 가장자리만 0.5 늘림: 나사 구멍–가장자리 0.17 → 0.67
    assert s['outline'] == [[0, 0], [22.86, 0], [22.86, 13.2], [0, 13.2]]
    w = {x['ref']: x for x in s['wires']}
    assert {r: (x['x'], x['y'], x['side'], x['smd']) for r, x in w.items()} == {
        'J_BP': (1.27, 3.81, 'B', True), 'J_PTC1': (1.27, 1.27, 'B', True),
        'J_PTC2': (6.35, 1.27, 'B', True), 'J_BN': (21.59, 3.81, 'B', True)}
    assert all(w[r]['h'] >= 3.0 > w[r]['w'] for r in ('J_BP', 'J_BN'))     # 버스 맨선(3~4 벗김)을 세로로 얹는 자리
    net = {r: x['net'] for r, x in w.items()} | {p['ref']: p['custom'][0]['net'] for p in s['parts'] if p['ref'][0] == 'P'}
    assert {n: {r for r, v in net.items() if v == n} for n in set(net.values())} == db.POGO_NETS
    assert s['rules']['width'] == {'BUS5V': 1.0, 'POGO+': 1.0, 'GND': 1.0, '*': 0.3}
    with pytest.raises(AssertionError):
        pcb.spec('dock-input')                    # 도크 입력 기판은 pcb_input.py가 만든다


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    """빌드를 한 번 돌린 출력 폴더(저장소의 output/dock-pcb는 건드리지 않음)."""
    if not build.CLI.exists():
        pytest.skip('KiCad 10 없음')
    d = tmp_path_factory.mktemp('dock-pogo')
    assert build.main('dock-pogo', d) == 0
    return d


_READ = """
import json, sys, pcbnew as P
b = P.LoadBoard(sys.argv[1])
mm = lambda v: [P.ToMM(v.x), P.ToMM(v.y)]
box = lambda r: [P.ToMM(r.GetLeft()), P.ToMM(r.GetTop()), P.ToMM(r.GetRight()), P.ToMM(r.GetBottom())]
cu = lambda q: [s for s, L in (('F', P.F_Cu), ('B', P.B_Cu)) if q.IsOnLayer(L)]
silk = {P.F_SilkS: 'F', P.B_SilkS: 'B'}
size = lambda t: [P.ToMM(t.GetTextHeight()), P.ToMM(t.GetTextThickness())]
texts = [[f.GetReference(), t.GetText(), silk[t.GetLayer()], box(t.GetBoundingBox())] + size(t) for f in b.GetFootprints()
         for t in [f.Reference()] + [g for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT']
         if t.IsVisible() and t.GetLayer() in silk]
texts += [['', t.GetText(), silk[t.GetLayer()], box(t.GetBoundingBox())] + size(t) for t in b.Drawings()
          if t.GetClass() == 'PCB_TEXT' and t.GetLayer() in silk]
print(json.dumps({
    'texts': texts,
    'pads': [[f.GetReference(), q.GetNumber(), q.GetNetname(), q.GetAttribute() == P.PAD_ATTRIB_NPTH, mm(q.GetPosition()),
              box(q.GetBoundingBox()), cu(q), P.ToMM(q.GetDrillSizeX())] for f in b.GetFootprints() for q in f.Pads()],
    'tracks': [[t.GetLayerName()[0], t.GetNetname(), P.ToMM(t.GetWidth())] + mm(t.GetStart()) + mm(t.GetEnd())
               for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK'],
    'vias': [mm(t.GetPosition()) for t in b.GetTracks() if t.GetClass() == 'PCB_VIA'],
    'fab': {f.GetReference(): [g.GetShownText(True) for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT'
                               and g.GetLayer() in (P.F_Fab, P.B_Fab)] for f in b.GetFootprints()},
    'body': {f.GetReference(): [box(g.GetBoundingBox()) for g in f.GraphicalItems() if g.GetClass() == 'PCB_SHAPE'
                                and g.GetLayer() in (P.F_Fab, P.B_Fab)] for f in b.GetFootprints()},
    'yard': {s: {f.GetReference(): box(f.GetCourtyard(L).BBox()) for f in b.GetFootprints() if f.GetCourtyard(L).OutlineCount()}
             for s, L in (('F', P.F_CrtYd), ('B', P.B_CrtYd))},
    'edge': [mm(d.GetStart()) + mm(d.GetEnd()) for d in b.Drawings() if d.GetLayer() == P.Edge_Cuts],
    'silk_lines': [[silk[d.GetLayer()], box(d.GetBoundingBox()), P.ToMM(d.GetWidth())] for d in b.Drawings()
                   if d.GetClass() == 'PCB_SHAPE' and d.GetLayer() in silk]}))
"""


@pytest.fixture(scope='module')
def bd(out):
    """저장한 보드를 pcbnew로 다시 읽은 것. 비도금 구멍은 다시 읽으면 번호가 비므로 자리로 본다."""
    r = subprocess.run([str(build.KPY), '-B', '-c', _READ, str(out / 'dock_pogo.kicad_pcb')], capture_output=True, text=True,
                       check=True, env=build.kicad_env())
    return json.loads(r.stdout.strip().splitlines()[-1])


def _gap(c, r):
    return math.hypot(max(r[0] - c[0], 0, c[0] - r[2]), max(r[1] - c[1], 0, c[1] - r[3]))


def _rgap(a, b):
    return math.hypot(max(b[0] - a[2], 0, a[0] - b[2]), max(b[1] - a[3], 0, a[1] - b[3]))


def _hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _seg(t):
    """배선 한 토막의 외곽 상자(폭 포함)."""
    _, _, w, x0, y0, x1, y1 = t
    return [min(x0, x1) - w / 2, min(y0, y1) - w / 2, max(x0, x1) + w / 2, max(y0, y1) + w / 2]


def test_pogo_board_builds_clean(out, bd):
    """DRC 0/0, 포고 핀·나사·전선 패드 고정 자리, 면 A 구리는 포고 패드 링뿐(배선·비아는 면 B), 굵은 넷 배선 1.0."""
    d = json.loads((out / 'drc.json').read_text())
    assert d['violations'] == [] and d['unconnected_items'] == []
    assert all(v['type'] == 'unresolved_variable' and not v['items'] for v in d['harness_baseline'])
    with zipfile.ZipFile(out / 'DOCK_POGO_R1_gerbers.zip') as z:
        names = z.namelist()
    for layer in ('F_Cu', 'B_Cu', 'F_Mask', 'B_Mask', 'F_Silkscreen', 'B_Silkscreen', 'Edge_Cuts'):
        assert any(layer in n for n in names), layer
    # 도금(포고 핀)·비도금(나사) 드릴 파일을 따로: 업체가 도금 여부를 파일로 가른다
    assert sorted(n for n in names if n.endswith('.drl')) == ['dock_pogo-NPTH.drl', 'dock_pogo-PTH.drl']
    with zipfile.ZipFile(out / 'DOCK_POGO_R1_gerbers.zip') as z:
        assert 'T1C0.700' in z.read('dock_pogo-PTH.drl').decode() and 'T1C2.200' in z.read('dock_pogo-NPTH.drl').decode()
    assert (out / 'dock_pogo_top_1to1.pdf').stat().st_size and (out / 'dock_pogo_bottom_1to1.pdf').stat().st_size
    cu = {f'{r}.{n}': (net, at, sides, drill) for r, n, net, np, at, _, sides, drill in bd['pads'] if not np}
    want = {'P+.1': ('POGO+', (3.81, 3.81)), 'P-.1': ('GND', (19.05, 3.81)), 'J_BP.1': ('BUS5V', (1.27, 3.81)),
            'J_PTC1.1': ('BUS5V', (1.27, 1.27)), 'J_PTC2.1': ('POGO+', (6.35, 1.27)), 'J_BN.1': ('GND', (21.59, 3.81))}
    assert set(cu) == set(want)
    for k, (net, at) in want.items():
        assert cu[k][0] == net and cu[k][1] == pytest.approx(at, abs=0.01), k
    assert {k for k, v in cu.items() if 'F' in v[2]} == {'P+.1', 'P-.1'}        # 면 A 구리 = 포고 패드 링 둘
    assert cu['P+.1'][3] == cu['P-.1'][3] == pcb.POGO_DRILL
    holes = sorted((round(at[0], 3), round(at[1], 3), drill) for _, _, _, np, at, _, _, drill in bd['pads'] if np)
    assert holes == [(3.81, 11.43, 2.2), (19.05, 11.43, 2.2)]
    assert bd['vias'] == [] and bd['tracks'] and all(t[0] == 'B' for t in bd['tracks'])
    assert all(t[2] == 1.0 for t in bd['tracks']) and {t[1] for t in bd['tracks']} == {'BUS5V', 'POGO+', 'GND'}


def test_screw_heads_and_ptc_legs_lie_on_bare_mask(bd):
    """면 B 나사 머리 금지 사각형(Ø3.8 + 0.5) 안에 구리 없음. PTC 다리(판 밖 +y = KiCad y 0 쪽에서 눕혀 들어옴)가 지나는
    J_PTC 패드 폭 띠(가장자리 ~ 패드)에 다른 넷 구리 없음."""
    s = pcb.spec('dock-pogo')
    copper = [(net, box) for _, _, net, np, _, box, sides, _ in bd['pads'] if not np and 'B' in sides]
    copper += [(t[1], _seg(t)) for t in bd['tracks'] if t[0] == 'B']
    for k in s['keepouts']:
        if k['layer'] == 'B':
            assert not [n for n, b in copper if _hit(b, k['rect'])], k['rect']
    for w in s['wires']:
        if w['ref'].startswith('J_PTC'):
            leg = [w['x'] - w['w'] / 2, 0, w['x'] + w['w'] / 2, w['y']]
            assert not [n for n, b in copper if n != w['net'] and _hit(b, leg)], w['ref']


def test_npth_holes_clear_the_board_edge(bd):
    """비도금 나사 구멍 가장자리 ↔ 판 가장자리 ≥ 0.4(업체 NPTH–가장자리 ≥ 0.25에 여유). 외형은 보드의 Edge.Cuts로 본다."""
    xs = [v for e in bd['edge'] for v in e[0::2]]
    ys = [v for e in bd['edge'] for v in e[1::2]]
    assert [min(xs), min(ys), max(xs), max(ys)] == pytest.approx([0, 0, 22.86, 13.2])
    holes = [box for _, _, _, np, _, box, _, _ in bd['pads'] if np]
    assert len(holes) == 2
    for x0, y0, x1, y1 in holes:
        assert min(x0 - min(xs), y0 - min(ys), max(xs) - x1, max(ys) - y1) >= 0.4, (x0, y0)


def test_bus_stop_bar_between_bp_and_p_plus(bd):
    """면 B 맨선 멈춤 실크 선: J_BP와 P+ 링 사이 세로선(굵기 ≥ 0.15), 두 패드에서 0.2 이상, P+ 링 높이를 다 가린다.
    실크 이름 글은 그 선에 겹치지 않는다."""
    (bar,) = [(box, w) for sd, box, w in bd['silk_lines'] if sd == 'B']
    box, w = bar
    pad = {f'{r}.{n}': b for r, n, _, np, _, b, _, _ in bd['pads'] if not np}
    bp, pp = pad['J_BP.1'], pad['P+.1']
    assert w >= 0.15 and bp[2] < box[0] and box[2] < pp[0]
    assert _rgap(box, bp) >= 0.2 and _rgap(box, pp) >= 0.2 and _rgap(box, pad['J_PTC1.1']) >= 0.2
    assert box[1] <= pp[1] and pp[3] <= box[3]
    assert not [t for _, t, sd, r, *_ in bd['texts'] if sd == 'B' and _hit(r, box)]


def test_hand_solder_rules_on_the_board(bd):
    """실크 글 1.0/0.15·같은 면 패드에서 0.2·남의 마당 밖·제 패드가 남의 패드보다 1 mm 넘게 가까움, 판 글 둘, 숨긴 이름 = HIDDEN,
    다른 발자국·다른 넷 패드 0.5 mm 이상, 전선은 모두 얹는 SMD(피복 자리 검사 대상 없음), 모든 이름이 Fab(1:1 PDF)에."""
    s = pcb.spec('dock-pogo')
    pads = [(r, box, sides) for r, _, _, np, _, box, sides, _ in bd['pads'] if not np]
    allpad = [(r, box, sides) for r, _, _, _, _, box, sides, _ in bd['pads']]
    assert {t for ref, t, *_ in bd['texts'] if not ref} == {x['text'] for x in s['texts']}
    for ref, txt, sd, r, h, w in bd['texts']:
        assert h >= 1.0 - 1e-6 and w >= 0.15 - 1e-6, (ref, txt)
        assert not [q for q, b, sides in pads if sd in sides and _rgap(r, b) < 0.2 - 1e-6], (ref, txt)
        assert not [u for u, y in bd['yard'][sd].items() if u != ref and _hit(r, y)], (ref, txt)
        if ref:
            c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            mine = min(_gap(c, b) for q, b, sides in allpad if sd in sides and q == ref)
            rival = min(_gap(c, b) for q, b, sides in allpad if sd in sides and q != ref)
            assert mine + 1.0 <= rival + 1e-6, (ref, txt, mine, rival)
    shown = {ref for ref, *_ in bd['texts'] if ref}
    refs = {p['ref'] for p in s['parts']} | {w['ref'] for w in s['wires']}
    assert {r[2:] if r.startswith('J_') else r for r in refs - shown} == HIDDEN
    net = {(r, n): v for r, n, v, np, *_ in bd['pads'] if not np}
    pl = [(r, net[r, n], box, set(sides)) for r, n, _, np, _, box, sides, _ in bd['pads'] if not np]
    near = [(a[0], b[0]) for i, a in enumerate(pl) for b in pl[i + 1:]
            if a[0] != b[0] and a[1] != b[1] and a[3] & b[3] and _rgap(a[2], b[2]) < 0.5 - 1e-6]
    assert not near, near
    assert all(w['smd'] and w['drill'] is None for w in s['wires'])
    want = {p['ref']: p['ref'] for p in s['parts']} | {w['ref']: w['ref'][2:] for w in s['wires']}
    assert {r: n for r, n in want.items() if n not in bd['fab'][r]} == {}


def test_heights_on_the_board_positions(bd):
    """보드의 몸체 그림(Fab) 자리 = 명세 몸체(옮기지 않음), 면 높이 한도 A 4.6·B 8.0(만능기판 pogo_board.limits)."""
    s = pcb.spec('dock-pogo')
    lim = db.pogo_board().limits
    assert sorted((z['layer'], z['max_h']) for z in s['zones']) == [('B', lim['B']), ('F', lim['A'])]
    for p in s['parts']:
        b = bd['body'][p['ref']]
        u = [min(v[0] for v in b), min(v[1] for v in b), max(v[2] for v in b), max(v[3] for v in b)]
        assert u == pytest.approx(p['flat_body'], abs=0.06), p['ref']          # Fab 선 굵기 0.1의 반
        assert p['h'] <= lim['A' if p['side'] == 'F' else 'B'], p['ref']


def test_committed_order_bundle_is_this_build(out):
    """저장소 output/dock-pcb/pogo가 지금 코드로 만든 것과 같다(Gerber·드릴은 날짜 줄만 뺀다): 검사 안 한 파일로 주문하지 않게.
    줄 끝은 보지 않는다(csv는 CRLF로 쓰이지만 저장소는 LF로 둔다, .gitattributes)."""
    git = HW / 'output' / 'dock-pcb' / 'pogo'
    for f in ('dock_pogo.kicad_pcb', 'dock_pogo_pads.json', 'dock_pogo_parts.csv', 'drc.json', 'dock_pogo_spec.json'):
        assert (out / f).read_text(encoding='utf-8').splitlines() == (git / f).read_text(encoding='utf-8').splitlines(), f
    names = lambda d: sorted(f.name for f in (d / 'gerbers').iterdir() if f.is_file())
    undated = lambda f: [x for x in f.read_text().splitlines() if not re.search(r'CreationDate| date \d{4}-', x)]
    assert names(out) == names(git) and len(names(git)) == 10
    for n in names(git):
        assert undated(out / 'gerbers' / n) == undated(git / 'gerbers' / n), n
