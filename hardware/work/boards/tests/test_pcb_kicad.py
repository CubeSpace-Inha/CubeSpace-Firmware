import json
import re
import subprocess
import pytest
from work.boards import pcbspec, perf
from work import build_pcb as build

ROWS = 5


def _tiny():
    """10 × 5 구멍 판: 라이브러리 0805(사각 마당), 면 B에 직접 만든 모듈(넷 스루홀·넷 없는 스루홀·비도금 구멍·면 B SMD),
    스루홀·SMD 전선, 윗면 route 금지, R1 몸체를 allow하는 body 금지, 높이 구역 없음, 판 글 하나."""
    r1 = pcbspec.part(perf.Part('R1', '1k', '0805', 'A', {'1': (2, 3), '2': (3, 3)}), ROWS, {'1': ('1', 'A'), '2': ('2', 'B')},
                      'Resistor_SMD', 'R_0805_2012Metric_Pad1.20x1.40mm_HandSolder', courtyard={'rect': [5.2, 2.8, 10.0, 4.8]})
    m = perf.Part('M1', 'MOD', 'MODULE', 'B', {'1': (6, 1), '2': (7, 1), '3': (8, 3), '4': (6, 3)}, box=(5.5, 0.5, 8.5, 3.5))
    nets = {'1': 'A', '2': None, '3': None, '4': 'B'}
    body = next(r for f, k, r, h in perf.footprints(m) if k == 'body')
    m1 = pcbspec.part(m, ROWS, {k: (k, n) for k, n in nets.items()}, None, None, flat_body=pcbspec.rect_to_kicad(ROWS, body))
    pad = {'1': (1.8, 'circle', 1.0), '2': (1.8, 'rect', 1.0), '3': (2.2, 'circle', 2.2), '4': (1.5, 'rect', None)}
    m1['custom'] = [{'num': k, 'x': x, 'y': y, 'w': pad[k][0], 'h': pad[k][0], 'shape': pad[k][1], 'drill': pad[k][2],
                     'net': nets[k]} for k, (x, y) in m1['targets'].items()]
    wire = lambda ref, h, side, w, hh, drill, net: dict(zip(('x', 'y'), pcbspec.to_kicad(ROWS, *perf.hole_mm(h))), ref=ref,
                                                        side=side, smd=drill is None, net=net, w=w, h=hh, drill=drill)
    return {'name': 'tiny', 'zip': 'TINY_gerbers.zip', 'outline': pcbspec.outline(10, ROWS), 'parts': [r1, m1],
            'wires': [wire('J_A', (1, 1), 'B', 1.8, 1.8, 1.0, 'A'), wire('J_B', (8, 1), 'F', 2.0, 1.5, None, 'B')],
            'keepouts': [{'layer': 'F', 'rect': [11.0, 5.5, 13.0, 12.7], 'why': '시험 통로', 'kind': 'route'},
                         {'layer': 'F', 'rect': [6.0, 3.0, 9.0, 4.6], 'why': '시험 몸체', 'kind': 'body', 'allow': ['R1']}],
            'zones': [], 'texts': [{'text': 'TINY', 'side': 'F', 'x': 12.0, 'y': 2.0}], 'fixed': ['M1'],
            'rules': pcbspec.rules(['A']), 'net_class_wide': ['A']}


def _build(s, d):
    (d / 'tiny.json').write_text(json.dumps(s), encoding='utf-8')
    return subprocess.run([str(build.KPY), '-B', str(build.HERE / 'boards' / 'pcb_kicad.py'), str(d / 'tiny.json'), str(d),
                           str(build.FOOTPRINTS)], capture_output=True, text=True, env=build.kicad_env())


def test_builder_reads_only_the_spec(tmp_path):
    if not build.KPY.exists():
        pytest.skip('KiCad 10 없음')
    s = _tiny()
    pcbspec.validate(s)
    r = _build(s, tmp_path)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    d = json.loads((tmp_path / 'drc.json').read_text())
    assert d['violations'] == [] and d['unconnected_items'] == []
    pads = json.loads((tmp_path / 'tiny_pads.json').read_text())
    for k, (x, y) in s['parts'][1]['targets'].items():
        assert (pads[f'M1.{k}']['x'], pads[f'M1.{k}']['y']) == pytest.approx((x, y), abs=0.01), k
    assert [pads[f'M1.{k}']['net'] for k in '1234'] == ['A', '', '', 'B']
    assert (pads['J_B.1']['w'], pads['J_B.1']['h']) == (2.0, 1.5)
    assert (tmp_path / 'tiny_parts.csv').read_text(encoding='utf-8').count('\n') == 3
    pcb = (tmp_path / 'tiny.kicad_pcb').read_text()
    m1 = next(b for b in pcb.split('\n\t(footprint ')[1:] if '"Reference" "M1"' in b)
    assert re.search(r'\(pad "3" np_thru_hole circle', m1) and re.search(r'\(pad "4" smd rect.*?\(layers "B\.Cu"', m1, re.S)
    assert re.search(r'\(pad "2" thru_hole rect', m1)
    r1 = next(b for b in pcb.split('\n\t(footprint ')[1:] if '"Reference" "R1"' in b)
    assert r1.count('CrtYd') == 1
    at = [float(v) for v in re.search(r'\(at ([-\d.]+) ([-\d.]+)', r1).groups()]     # 발자국 안 좌표는 발자국 자리 기준
    (yd,) = re.findall(r'\(fp_rect\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)(?:(?!fp_).)*?"F\.CrtYd"', r1, re.S)
    assert [float(v) + at[i % 2] for i, v in enumerate(yd)] == pytest.approx([5.2, 2.8, 10.0, 4.8])
    assert '"TINY"' in pcb
    x0, y0, x1, y1 = s['keepouts'][0]['rect']           # route 금지: 윗면 배선이 들어오지 않음
    for a, b, c, e, w in re.findall(r'\(segment\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)\s*'
                                    r'\(width ([\d.]+)\)\s*\(layer "F\.Cu"\)', pcb):
        a, b, c, e, w = map(float, (a, b, c, e, w))
        assert not (min(a, c) - w / 2 < x1 and x0 < max(a, c) + w / 2 and min(b, e) - w / 2 < y1 and y0 < max(b, e) + w / 2)


def _wire_c(s):                                          # 면 B로 들어오는 전선 J_C의 1.2 사각형이 M1 몸체(x ≥ 15.24)에 걸림
    s['wires'].append({'ref': 'J_C', 'x': 14.8, 'y': 6.35, 'side': 'B', 'smd': False, 'net': 'A', 'w': 1.8, 'h': 1.8, 'drill': 1.0})


# 빌드가 멈춰야 하는 명세(작은 판 하나씩 바꿈) → 멈춘 까닭 글
BAD = {
    'pad_gap': (lambda s: s['wires'][1].update(x=4.8, y=3.81), '다른 넷 패드'),        # J_B(B)가 R1.1(A)에서 0.2
    'wire_entry': (_wire_c, '전선 피복 자리'),
    'zone_height': (lambda s: s['zones'].append({'layer': 'B', 'rect': [15, 2, 23, 10], 'max_h': 0.1}), '높이 구역'),   # M1 h 5.0
    'body_keepout': (lambda s: s['keepouts'].append({'layer': 'B', 'rect': [16, 4, 18, 6], 'why': '시험 몸체 B', 'kind': 'body'}),
                     '시험 몸체 B'),
    'custom_no_body': (lambda s: s['parts'][1].update(flat_body=None), '몸체(flat_body) 없음'),
    'unknown_fixed': (lambda s: s.update(fixed=['M1', 'X9']), 'fixed에 없는 부품'),
    'smd_vs_drill': (lambda s: s['wires'][0].update(smd=True), '전선 smd와 drill이 다름'),
    # 판 글(극성·넷 이름 같은 명세 texts)이 판 어디에도 들어가지 않으면 조용히 빼지 않고 멈춘다(판 25.4 × 12.7, 글 약 28 mm)
    'text_dropped': (lambda s: s['texts'].append({'text': 'W' * 30, 'side': 'F', 'x': 12.0, 'y': 6.0}), '판 글(명세 texts) 자리 없음'),
}


@pytest.mark.parametrize('case', sorted(BAD))
def test_builder_stops_on_broken_rules(case, tmp_path):
    """손납땜·면 규칙·명세 약속을 어기면 보드를 만들지 않고 멈춘다(DRC가 못 보는 것들)."""
    if not build.KPY.exists():
        pytest.skip('KiCad 10 없음')
    s = _tiny()
    change, why = BAD[case]
    change(s)
    r = _build(s, tmp_path)
    assert r.returncode != 0 and why in r.stderr, r.stdout[-1500:] + r.stderr[-1500:]
    assert not (tmp_path / 'tiny.kicad_pcb').exists()


def test_spec_validate_matches_builder_promises():
    for case in ('custom_no_body', 'unknown_fixed', 'smd_vs_drill'):
        s = _tiny()
        change, why = BAD[case]
        change(s)
        with pytest.raises(AssertionError, match=re.escape(why)):
            pcbspec.validate(s)


_DROP = """
import gc, importlib.util, sys
from pathlib import Path
s = importlib.util.spec_from_file_location('pk', sys.argv[1]); pk = importlib.util.module_from_spec(s); s.loader.exec_module(pk)
lib = str(Path(sys.argv[2]) / 'Capacitor_THT.pretty')
b = pk.P.BOARD()
fp = pk.P.FootprintLoad(lib, 'CP_Radial_D5.0mm_P2.00mm')
b.Add(fp)
pk._drop(fp, pk.P.F_CrtYd, pk.P.F_Fab, pk.P.F_SilkS)
gc.collect()
print(type(pk.P.FootprintLoad(lib, 'C_Rect_L4.0mm_W2.5mm_P2.50mm')).__name__)
"""


def test_drop_keeps_footprint_loading_alive():
    """_drop가 뗀 그림을 파이썬이 지우면(Remove 감싸개가 thisown=1) 다음 FootprintLoad가 SwigPyObject를 받아 깨진다."""
    if not build.KPY.exists():
        pytest.skip('KiCad 10 없음')
    r = subprocess.run([str(build.KPY), '-B', '-c', _DROP, str(build.HERE / 'boards' / 'pcb_kicad.py'), str(build.FOOTPRINTS)],
                       capture_output=True, text=True, env=build.kicad_env())
    assert r.returncode == 0 and r.stdout.strip().splitlines()[-1] == 'FOOTPRINT', r.stderr[-400:]


_SILK_FAB = """
import json, sys, pcbnew as P
box = lambda r: [P.ToMM(r.GetLeft()), P.ToMM(r.GetTop()), P.ToMM(r.GetRight()), P.ToMM(r.GetBottom())]
fab, silk, out = {P.F_Fab: 'F', P.B_Fab: 'B'}, (P.F_SilkS, P.B_SilkS), {}
for path in sys.argv[1:]:
    b = P.LoadBoard(path)
    fps = list(b.GetFootprints())
    out[path] = {'fab': [[fab[t.GetLayer()], f.GetReference(), t.GetShownText(True), box(t.GetBoundingBox())] for f in fps
                         for t in list(f.GetFields()) + [g for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT']
                         if t.GetLayer() in fab and t.IsVisible()],
                 'silk_w': [P.ToMM(g.GetWidth()) for g in [g for f in fps for g in f.GraphicalItems()] + list(b.Drawings())
                            if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() in silk]}
print(json.dumps(out))
"""
NEW = ('pad-ctrl', 'pad-data', 'pad-input', 'dock-input', 'dock-pogo')      # A2(따로 만든 기판)는 빼고 이 다섯 기판


def test_new_boards_fab_texts_apart_and_silk_lines_at_the_fab_minimum():
    """저장소 보드 파일(기판별 시험이 지금 빌드와 같음을 본다)마다: 1:1 PDF의 Fab 글(부품 이름·값, 전선 이름)이 면별로 서로 겹치지 않고,
    모선 띠(STRIP_)에는 Fab 이름이 없다(띠 곁 실크 넷 이름이 가름). 실크 선은 모두 JLCPCB 최소 선 굵기 0.15 이상
    (jlcpcb.com/capabilities/pcb-capabilities Silkscreen 'Minimum Line Width ≥0.15mm')."""
    if not build.KPY.exists():
        pytest.skip('KiCad 10 없음')
    assert pcbspec.SILK_W == 0.15
    paths = {}
    for board in NEW:
        cfg = build.BOARDS[board]
        s = json.loads((cfg['out'] / cfg['spec']).read_text(encoding='utf-8'))
        assert s['silk_w'] == pcbspec.SILK_W and s['fab_apart'] is True, board
        paths[str(cfg['out'] / (s['name'] + '.kicad_pcb'))] = board
    r = subprocess.run([str(build.KPY), '-B', '-c', _SILK_FAB, *paths], capture_output=True, text=True, check=True, env=build.kicad_env())
    hit = lambda a, c: a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
    for path, d in json.loads(r.stdout.strip().splitlines()[-1]).items():
        ts = d['fab']
        assert ts and not [t for t in ts if t[1].startswith('STRIP_')], paths[path]
        near = [(a[1], a[2], c[1], c[2]) for i, a in enumerate(ts) for c in ts[i + 1:] if a[0] == c[0] and hit(a[3], c[3])]
        assert not near, (paths[path], near)
        assert min(d['silk_w'], default=pcbspec.SILK_W) >= pcbspec.SILK_W - 1e-6, (paths[path], min(d['silk_w']))


def test_builder_entry_square_is_the_perf_wire_insulation():
    src = (build.HERE / 'boards' / 'pcb_kicad.py').read_text(encoding='utf-8')
    assert float(re.search(r'^ENTRY = ([\d.]+)', src, re.M).group(1)) == perf.PKG['WIRE']['D']


def test_committed_zips_hold_the_committed_gerbers():
    """저장소의 주문 zip마다 들어 있는 파일이 같은 폴더 gerbers/의 파일과 바이트까지 같다(지난 zip을 주문하지 않게)."""
    import zipfile
    found = 0
    for board, cfg in build.BOARDS.items():
        for z in sorted(cfg['out'].glob('*_gerbers.zip')):
            g = cfg['out'] / 'gerbers'
            with zipfile.ZipFile(z) as f:
                assert sorted(f.namelist()) == sorted(p.name for p in g.iterdir() if p.is_file()), (board, z.name)
                assert [n for n in f.namelist() if f.read(n) != (g / n).read_bytes()] == [], (board, z.name)
            found += 1
    assert found >= 2                                    # A2, 도크 포고 띠
