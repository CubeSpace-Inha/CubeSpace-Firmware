import json
import math
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path
import pytest
from work.cube import a2pcb
from work import build_pcb as build, build_cube_pcb

HW = Path(__file__).resolve().parents[3]
WIDE = {'DOCK5V', 'DOCK_RAW', 'GND', 'V5_A1', 'VBAT'}


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    """빌드를 한 번 돌린 출력 폴더(저장소의 output/cube-pcb는 건드리지 않음)."""
    if not build.CLI.exists():
        pytest.skip('KiCad 10 없음')
    d = tmp_path_factory.mktemp('cube-pcb')
    r = subprocess.run([sys.executable, '-B', 'work/build_cube_pcb.py', str(d)], cwd=HW, capture_output=True, text=True,
                       env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    d.joinpath('build.log').write_text(r.stdout + r.stderr)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    return d


_READ = """
import json, sys, pcbnew as P
b = P.LoadBoard(sys.argv[1])
mm = lambda v: [P.ToMM(v.x), P.ToMM(v.y)]
box = lambda r: [P.ToMM(r.GetLeft()), P.ToMM(r.GetTop()), P.ToMM(r.GetRight()), P.ToMM(r.GetBottom())]
name = {P.B_CrtYd: 'crtyd', P.B_Fab: 'fab', P.B_SilkS: 'silk'}
q1 = next(f for f in b.GetFootprints() if f.GetReference() == 'Q1')
silk = {P.F_SilkS: 'F', P.B_SilkS: 'B'}
size = lambda t: [P.ToMM(t.GetTextHeight()), P.ToMM(t.GetTextThickness())]
texts = [[f.GetReference(), t.GetText(), silk[t.GetLayer()], box(t.GetBoundingBox())] + size(t) for f in b.GetFootprints()
         for t in [f.Reference()] + [g for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT']
         if t.IsVisible() and t.GetLayer() in silk]
texts += [['', t.GetText(), silk[t.GetLayer()], box(t.GetBoundingBox())] + size(t) for t in b.Drawings()
          if t.GetClass() == 'PCB_TEXT' and t.GetLayer() in silk]
fab = {f.GetReference(): [g.GetShownText(True) for g in f.GraphicalItems() if g.GetClass() == 'PCB_TEXT'
                          and g.GetLayer() in (P.F_Fab, P.B_Fab)] for f in b.GetFootprints()}
body = {f.GetReference(): [[g.ShowShape()] + box(g.GetBoundingBox()) + mm(g.GetCenter()) + [P.ToMM(g.GetRadius())]
                           for g in f.GraphicalItems() if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() in (P.F_Fab, P.B_Fab)]
        for f in b.GetFootprints()}
print(json.dumps({
    'texts': texts, 'fab': fab, 'body': body,
    'padbox': {f.GetReference() + '.' + p.GetNumber(): [box(p.GetBoundingBox()), [s for s, L in (('F', P.F_Cu), ('B', P.B_Cu))
               if p.IsOnLayer(L)]] for f in b.GetFootprints() for p in f.Pads()},
    'yard_fb': {s: {f.GetReference(): box(f.GetCourtyard(L).BBox()) for f in b.GetFootprints() if f.GetCourtyard(L).OutlineCount()}
                for s, L in (('F', P.F_CrtYd), ('B', P.B_CrtYd))},
    'tracks': [[t.GetLayerName()[0]] + mm(t.GetStart()) + mm(t.GetEnd()) + [P.ToMM(t.GetWidth())] for t in b.GetTracks()
               if t.GetClass() == 'PCB_TRACK'],
    'pads': {f.GetReference() + '.' + p.GetNumber(): mm(p.GetPosition()) for f in b.GetFootprints() for p in f.Pads()},
    'vias': [mm(t.GetPosition()) for t in b.GetTracks() if t.GetClass() == 'PCB_VIA'],
    'yards': {f.GetReference(): box(f.GetCourtyard(P.B_CrtYd).BBox()) for f in b.GetFootprints()
              if f.GetCourtyard(P.B_CrtYd).OutlineCount()},
    'q1': sorted([name[g.GetLayer()], g.ShowShape()] + [min(a, c) for a, c in zip(mm(g.GetStart()), mm(g.GetEnd()))] +
                 [max(a, c) for a, c in zip(mm(g.GetStart()), mm(g.GetEnd()))]
                 for g in q1.GraphicalItems() if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() in name)}))
"""


def _board(d):
    """저장한 보드 파일을 pcbnew로 다시 읽은 패드 자리·비아·아랫면 마당·Q1 몸체 그림, 보이는 실크 글·패드 사각형·면별 마당·배선."""
    r = subprocess.run([str(build.KPY), '-B', '-c', _READ, str(d / 'a2.kicad_pcb')], capture_output=True, text=True, check=True,
                       env=build.kicad_env())
    return json.loads(r.stdout.strip().splitlines()[-1])


def _gap(c, r):
    """점과 사각형 [x0, y0, x1, y1] 사이 거리(안이면 0)."""
    return math.hypot(max(r[0] - c[0], 0, c[0] - r[2]), max(r[1] - c[1], 0, c[1] - r[3]))


def test_board_builds_with_clean_drc(out):
    d = json.loads((out / 'drc.json').read_text())
    assert d['violations'] == [] and d['unconnected_items'] == []
    # 빈 판에서도 나와 빼 둔 것은 도면 틀(보드 항목 없음)의 변수 미해결뿐
    assert all(v['type'] == 'unresolved_variable' and not v['items'] for v in d['harness_baseline'])
    with zipfile.ZipFile(out / 'CUBE_A2_R1_gerbers.zip') as z:
        names = z.namelist()
    for layer in ('F_Cu', 'B_Cu', 'F_Mask', 'B_Mask', 'F_Silkscreen', 'B_Silkscreen', 'Edge_Cuts'):
        assert any(layer in n for n in names), layer
    assert sum(n.endswith('.drl') for n in names) == 1        # PTH·NPTH 합친 드릴 하나
    assert (out / 'a2_top_1to1.pdf').stat().st_size and (out / 'a2_bottom_1to1.pdf').stat().st_size
    rows = (out / 'a2_parts.csv').read_text(encoding='utf-8').splitlines()
    assert len(rows) == 1 + len(a2pcb.spec()['parts']) and any(r.startswith('C3B (NC),') for r in rows)
    assert any(r.startswith('D2B (NC),PMEG2010ER,Nexperia_CFP3_SOD-123W,아랫면,') for r in rows)


def test_polarity_and_pin_numbers_on_the_board(out):
    pads = json.loads((out / 'a2_pads.json').read_text())
    net = {k: v['net'] for k, v in pads.items()}
    assert net['D1.1'] == 'IR_K' and net['D2.1'] == 'DOCK5V' and net['Q1.2'] == 'IR_B'
    assert (net['D2B.1'], net['D2B.2']) == (net['D2.1'], net['D2.2']) == ('DOCK5V', 'DOCK_RAW')     # 패드 1 = K
    assert net['Q2.1'] == 'PWR_GATE' and net['Q2.3'] == 'V5_A1'
    s = a2pcb.spec()                           # 보드의 패드마다 넷 = 명세(회로 원본과 핀마다 같음은 test_a2pcb)
    want = {f"{p['ref']}.{k}": n for p in s['parts'] for k, n in p['pads'].items()}
    want.update({f"{w['ref']}.1": w['net'] for w in s['wires']})
    assert net == want
    at = _board(out)['pads']                   # 패드 중심도 저장한 보드 그대로(조립 가이드 그림이 이 자리를 씀)
    for k, v in pads.items():
        assert [v['x'], v['y']] == pytest.approx(at[k], abs=1e-3) and v['w'] > 0 and v['h'] > 0, k


def test_drc_report_parser_fails_closed():
    """DRC 글 보고서의 머리줄('** Found N … **')이 바뀌거나 빠지거나 항목 수가 N과 다르면 깨끗하다고 읽지 않고 멈춘다."""
    if not build.KPY.exists():
        pytest.skip('KiCad 10 없음')
    ok = ('** Found 1 DRC violations **\n[silk_overlap]: Silkscreen overlap\n    Rule: x; warning\n'
          '    @(1.0000 mm, 2.0000 mm): Pad 1 of R9\n\n** Found 0 unconnected pads **\n\n** Found 0 Footprint errors **\n\n'
          '** End of Report **\n')
    bad = [ok.replace('DRC violations', 'DRC markers'), ok.replace('** Found 0 Footprint errors **\n', ''),
           ok.replace('Found 1 DRC', 'Found 2 DRC'), re.sub(r'\*\* Found .*\n', '', ok)]
    code = ('import json, sys\nsys.path.insert(0, sys.argv[1])\nimport pcb_kicad as k\n'
            'for t in json.loads(sys.argv[2]):\n'
            '    try:\n        print(json.dumps(k._parse_drc(t)))\n    except Exception:\n        print("멈춤")\n')
    r = subprocess.run([str(build.KPY), '-B', '-c', code, str(HW / 'work' / 'boards'), json.dumps([ok] + bad)],
                       capture_output=True, text=True, env={**build.kicad_env(), 'PYTHONDONTWRITEBYTECODE': '1'})
    lines = r.stdout.strip().splitlines()[-1 - len(bad):]
    assert lines[1:] == ['멈춤'] * len(bad), r.stdout + r.stderr
    d = json.loads(lines[0])
    assert [(v['type'], v['severity'], len(v['items'])) for v in d['violations']] == [('silk_overlap', 'warning', 1)]
    assert d['unconnected_items'] == [] and d['footprint'] == []


def test_fixed_pads_stay_at_perfboard_holes(out):
    at = _board(out)['pads']
    s = a2pcb.spec()
    fixed = {f"{w['ref']}.1": (w['x'], w['y']) for w in s['wires']}
    fixed.update({f"{p['ref']}.{k}": v for p in s['parts'] if p['ref'] in ('D1', 'R3') for k, v in p['targets'].items()})
    assert len(fixed) == 19 + 4
    for k, v in fixed.items():
        assert at[k] == pytest.approx(v, abs=0.01), k
    # D1 마당 = 몸체 중심 원 Ø4.1(TSAL4400 3.6 + 0.25 × 2), 고정 전선 J_CONTACT·J_S1NO 구멍(Ø1.0)은 그 밖
    blk = next(b for b in (out / 'a2.kicad_pcb').read_text().split('\n\t(footprint ')[1:] if '"Reference" "D1"' in b)
    assert blk.count('CrtYd') == 1
    (crt,) = [m for m in re.finditer(r'\(fp_circle\s*\(center ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)(.*?)\n\t\t\)',
                                    blk, re.S) if '"B.CrtYd"' in m.group(5)]
    cx, cy, ex, ey = (float(v) for v in crt.groups()[:4])
    local = {k: (float(x), float(y)) for k, x, y in re.findall(r'\(pad "(\d)" .*?\(at ([-\d.]+) ([-\d.]+)', blk, re.S)}
    assert math.hypot(ex - cx, ey - cy) == pytest.approx(4.1 / 2)
    assert (cx, cy) == pytest.approx(tuple((local['1'][i] + local['2'][i]) / 2 for i in (0, 1)))
    c = [(at['D1.1'][i] + at['D1.2'][i]) / 2 for i in (0, 1)]
    for j in ('J_CONTACT.1', 'J_S1NO.1'):
        assert math.dist(c, at[j]) - 0.5 > 4.1 / 2, j


def test_fab_rules_in_board_file(out):
    s = (out / 'a2.kicad_pcb').read_text()
    vias = re.findall(r'\(via\b.*?\(size ([\d.]+)\)\s*\(drill ([\d.]+)\)', s, re.S)
    assert vias and set(vias) == {('0.6', '0.3')}
    widths = re.findall(r'\(segment\b.*?\(width ([\d.]+)\).*?\(net "([^"]+)"\)', s, re.S)
    assert widths and all(float(w) == (0.5 if n in WIDE else 0.3) for w, n in widths)
    wires = {w['ref']: w for w in a2pcb.spec()['wires']}
    for blk in s.split('\n\t(footprint ')[1:]:
        ref = re.search(r'\(property "Reference" "([^"]+)"', blk).group(1)
        if ref in wires:                       # 외부 전선 패드: 스루홀 구멍 1.0·패드 1.8, U1 4선은 윗면 SMD 2.0 × 2.0(앞 가장자리 둘은 × 1.9)
            want = (r'\(pad "1" smd rect.*?\(size 2 (2|1\.9)\)' if wires[ref]['smd'] else
                    r'\(pad "1" thru_hole circle.*?\(size 1\.8 1\.8\)\s*\(drill 1\)')
            assert re.search(want, blk, re.S), ref
    assert len([b for b in s.split('\n\t(footprint ')[1:] if re.search(r'"Reference" "J_', b)]) == 19
    rules = json.loads((out / 'a2.kicad_pro').read_text())     # KiCad 6+는 간격·비아 규칙을 보드 옆 프로젝트 파일에 둔다
    r = rules['board']['design_settings']['rules']
    assert (r['min_clearance'], r['min_copper_edge_clearance'], r['min_via_diameter'], r['min_through_hole_diameter'],
            r['min_track_width']) == (0.2, 0.3, 0.6, 0.3, 0.3)
    cls = {c['name']: c for c in rules['net_settings']['classes']}
    assert {(n, c['clearance'], c['track_width'], c['via_diameter'], c['via_drill']) for n, c in cls.items()} == \
        {('Default', 0.2, 0.3, 0.6, 0.3), ('Power', 0.2, 0.5, 0.6, 0.3)}
    assert {p['pattern'] for p in rules['net_settings']['netclass_patterns'] if p['netclass'] == 'Power'} == WIDE


def test_q1_courtyard_is_its_flat_body(out):
    s = a2pcb.spec()
    q1 = next(p for p in s['parts'] if p['ref'] == 'Q1')
    assert q1['move'] == [0, 0, 0]               # 옮기면 아래 기댓값(만능기판 몸체 자리)도 옮겨야 한다
    body = q1['flat_body']
    bd = _board(out)
    # 마당·Fab·실크 모두 눕힌 몸체 사각형 하나(세운 TO-92 그림 없음), 몸체는 패드 줄의 +x 쪽
    assert [(k, sh) for k, sh, *_ in bd['q1']] == [('crtyd', 'Rect'), ('fab', 'Rect'), ('silk', 'Rect')]
    for *_, x0, y0, x1, y1 in bd['q1']:
        assert [x0, y0, x1, y1] == pytest.approx(body, abs=0.01)
    assert all(body[0] < bd['pads'][f'Q1.{k}'][0] < body[0] + 1.5 for k in '123') and body[2] > body[0] + 6
    for k in s['keepouts']:                      # 아랫면 기둥 자리 밖
        if k['layer'] == 'B' and k['kind'] == 'copper':
            r = k['rect']
            assert not (r[0] < body[2] and body[0] < r[2] and r[1] < body[3] and body[1] < r[3]), r
    for ref, r in bd['yards'].items():           # 다른 아랫면 부품 마당과 안 겹침
        if ref != 'Q1':
            assert not (r[0] < body[2] and body[0] < r[2] and r[1] < body[3] and body[1] < r[3]), ref
    for w in s['wires']:                         # 전선 패드(Ø1.8)·비아(Ø0.6)가 몸체 밑에 없음
        if not w['smd']:
            assert _gap((w['x'], w['y']), body) > 0.9, w['ref']
    for v in bd['vias']:
        assert _gap(v, body) > 0.3, v


def test_d2b_spare_sits_clear_on_the_bottom(out):
    """D2B(비워 둘 PMEG2010ER 자리): 아랫면 마당이 다른 아랫면 마당·아랫면 금지 사각형(뚜껑 기둥, 뒤 끝 띠)과 안 겹치고,
    아랫면에서 넣는 전선 구멍의 피복(Ø1.2)을 덮지 않는다."""
    s, bd = a2pcb.spec(), _board(out)
    y = bd['yards']['D2B']
    hit = lambda r: r[0] < y[2] and y[0] < r[2] and r[1] < y[3] and y[1] < r[3]
    assert not [ref for ref, r in bd['yards'].items() if ref != 'D2B' and hit(r)]
    assert not [k['why'] for k in s['keepouts'] if k['layer'] == 'B' and hit(k['rect'])]
    assert not [w['ref'] for w in s['wires'] if not w['smd'] and _gap((w['x'], w['y']), y) <= 0.6]


def _hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _rgap(a, b):
    """두 사각형 [x0, y0, x1, y1] 사이 거리(겹치면 0)."""
    return math.hypot(max(b[0] - a[2], 0, a[0] - b[2]), max(b[1] - a[3], 0, a[1] - b[3]))


def test_silk_labels_sit_by_their_own_part_and_off_pads(out):
    """보이는 실크 글은 높이 1.0·굵기 0.15 이상(JLCPCB 표준 최소), 같은 면 패드에서 0.2 넘게 떨어지고(마스크가 글을 잘라 조각이
    남지 않게), 남의 발자국 마당(같은 면)에 걸치지 않는다(전선은 부품을 단 뒤 넣으니 몸체 밑 글은 가려짐). 부품 이름은 같은 면에서
    가장 가까운 마당이 제 부품의 것이다(남의 이름으로 읽히지 않게). 부품·전선 이름 글 가운데에서 같은 면 구리 패드(스루홀은 두 면,
    어느 넷·발자국이든)까지 거리는 제 것이 남의 것보다 1.0 mm 넘게 가깝다. 판 글 셋은 있다. 숨긴 이름 = 06-기판-납땜 2.0절의 목록."""
    bd = _board(out)
    s = a2pcb.spec()
    parts, wires = {p['ref'] for p in s['parts']}, {w['ref'] for w in s['wires']}
    named = 0
    assert {t for ref, t, *_ in bd['texts'] if not ref} == {'TOP (U1 side)', 'CUBE A2 R1', 'BOTTOM'}
    for ref, txt, sd, r, h, w in bd['texts']:
        assert h >= 1.0 - 1e-6 and w >= 0.15 - 1e-6, (ref, txt, h, w)
        assert not [k for k, (q, sides) in bd['padbox'].items() if sd in sides and _rgap(r, q) < 0.2 - 1e-6], (ref, txt)
        assert not [u for u, y in bd['yard_fb'][sd].items() if u != ref and _hit(r, y)], (ref, txt)
        if ref:
            c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            d = {k: _gap(c, q) for k, (q, sides) in bd['padbox'].items() if sd in sides}
            mine = min(v for k, v in d.items() if k.rsplit('.', 1)[0] == ref)
            rival = min((v, k) for k, v in d.items() if k.rsplit('.', 1)[0] != ref)
            assert mine + 1.0 <= rival[0] + 1e-6, (ref, txt, round(mine, 2), rival)
        if ref in parts:
            c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            d = {u: _gap(c, y) for u, y in bd['yard_fb'][sd].items()}
            assert all(d[ref] < v for u, v in d.items() if u != ref), (txt, sorted(d, key=d.get)[:2])
            named += 1
    assert named
    doc = (HW.parent / 'docs' / '01-하드웨어' / '06-기판-납땜.md').read_text(encoding='utf-8')
    line = next(x for x in doc.splitlines() if x.startswith('- 실크 이름은'))
    listed = set(re.findall(r'`([^`]+)`', re.search(r'실크에서 뺀 이름: (.*?)\.', line).group(1)))
    shown = {ref for ref, *_ in bd['texts']}
    nc = {p['ref'] for p in s['parts'] if p['nc']}
    hidden = {r + ' (NC)' if r in nc else r for r in parts - shown} | {w[2:] for w in wires - shown}
    assert listed == hidden, (sorted(listed - hidden), sorted(hidden - listed))


def test_no_track_or_via_between_two_pad_chip_pads(out):
    """두 패드 SMD 칩(0805·1210·SOD-123·SOD-123W)의 두 패드 사이(패드 폭만큼)로 배선·비아가 지나지 않는다. 지나면 납 다리 하나로
    남의 넷이 칩 넷에 붙는다(예: C3 패드 사이의 HOLD_ISO가 DOCK5V에 붙으면 도크에 올릴 때마다 Q3가 켜짐)."""
    bd = _board(out)
    pads = json.loads((out / 'a2_pads.json').read_text())
    chips = [p for p in a2pcb.spec()['parts'] if p['lib'] in ('Resistor_SMD', 'Capacitor_SMD', 'Diode_SMD')]
    assert len(chips) == 17                          # R9~R15, C1~C4, C3B, D3~D6, D2B
    for p in chips:
        a, b = sorted((pads[p['ref'] + '.1'], pads[p['ref'] + '.2']), key=lambda q: (q['x'], q['y']))
        if abs(a['x'] - b['x']) > abs(a['y'] - b['y']):
            g = [a['x'] + a['w'] / 2, min(a['y'] - a['h'] / 2, b['y'] - b['h'] / 2), b['x'] - b['w'] / 2, max(a['y'] + a['h'] / 2, b['y'] + b['h'] / 2)]
        else:
            g = [min(a['x'] - a['w'] / 2, b['x'] - b['w'] / 2), a['y'] + a['h'] / 2, max(a['x'] + a['w'] / 2, b['x'] + b['w'] / 2), b['y'] - b['h'] / 2]
        assert g[0] < g[2] and g[1] < g[3], p['ref']
        for L, x0, y0, x1, y1, w in bd['tracks']:
            seg = [min(x0, x1) - w / 2, min(y0, y1) - w / 2, max(x0, x1) + w / 2, max(y0, y1) + w / 2]
            assert L != p['side'] or not _hit(seg, g), (p['ref'], [x0, y0, x1, y1])
        assert all(_gap(v, g) > 0.3 for v in bd['vias']), p['ref']


def test_different_net_pads_of_different_parts_are_half_a_mm_apart(out):
    """다른 발자국·다른 넷 구리 패드(같은 면, 스루홀은 두 면)는 가장자리끼리 0.5 mm 이상: 손납땜 다리가 생기지 않게
    (예: R10.2 Q3_B–D1.1 IR_K 다리면 큐브가 꺼지지 않음). 패드 사각형은 보드의 외곽 상자(원·둥근 패드는 안전 쪽)."""
    bd = _board(out)
    pads = json.loads((out / 'a2_pads.json').read_text())
    ks = sorted(pads)
    near = [(round(_rgap(bd['padbox'][a][0], bd['padbox'][b][0]), 3), a, b) for i, a in enumerate(ks) for b in ks[i + 1:]
            if a.rsplit('.', 1)[0] != b.rsplit('.', 1)[0] and pads[a]['net'] != pads[b]['net']
            and set(bd['padbox'][a][1]) & set(bd['padbox'][b][1]) and _rgap(bd['padbox'][a][0], bd['padbox'][b][0]) < 0.5 - 1e-6]
    assert not near, near


def test_every_footprint_name_is_on_the_fab_layer_for_the_1to1_pdf(out):
    """1:1 PDF(Fab 층을 같이 찍음)에 실크에서 숨긴 이름까지 모든 부품·전선 패드 이름이 나온다. Fab 층은 기판에 인쇄되지 않는다."""
    bd = _board(out)
    s = a2pcb.spec()
    want = {p['ref']: p['ref'] + (' (NC)' if p['nc'] else '') for p in s['parts']} | {w['ref']: w['ref'][2:] for w in s['wires']}
    assert {r: n for r, n in want.items() if n not in bd['fab'][r]} == {}
    assert all('Fab' in layers for layers in build.PDF_LAYERS.values())


def _body_gap(shapes, r):
    """몸체 그림(Fab 선·사각형·원·호)과 사각형 r 사이 거리. 선·사각형은 외곽 상자, 원·호는 중심 거리 − 반지름(호는 원으로, 안전 쪽)."""
    return min(_gap((cx, cy), r) - rad if sh in ('Circle', 'Arc') else _rgap([x0, y0, x1, y1], r)
               for sh, x0, y0, x1, y1, cx, cy, rad in shapes)


def test_wire_entry_squares_are_clear_of_other_bodies(out):
    """아랫면에서 넣는 전선 구멍마다 들어오는 면에 피복 자리(perf.PKG['WIRE'] D = 1.2 사각형)를 비워 둔다: 아랫면 부품 몸체(Fab 그림)가
    그 사각형에 들어오지 않는다. 고정 D1의 몸체 호(반지름 1.9)도 J_CONTACT·J_S1NO 사각형 밖이다."""
    from work.boards import perf
    bd = _board(out)
    s = a2pcb.spec()
    h = perf.PKG['WIRE']['D'] / 2
    gaps = {}
    for w in s['wires']:
        if w['smd']:
            continue
        sq = [w['x'] - h, w['y'] - h, w['x'] + h, w['y'] + h]
        for p in s['parts']:
            if p['side'] == w['side']:
                gaps[w['ref'], p['ref']] = _body_gap(bd['body'][p['ref']], sq)
    assert not {k: round(v, 3) for k, v in gaps.items() if v <= 0}
    assert min(gaps['J_CONTACT', 'D1'], gaps['J_S1NO', 'D1']) > 0.1


def test_heights_zone_and_rear_strip_on_the_board_positions(out):
    """옮긴 뒤 보드 자리(Fab 몸체 그림의 외곽 상자)로: 윗면 충전 모듈 구역 안 ≤ 1.5, 윗면 ≤ 3.0, 아랫면 ≤ 5.4, 아랫면 뒤 끝 띠에는 R3만.
    (명세 쪽 test_faces_zones_heights_and_keepouts는 만능기판 자리로 같은 것을 본다.)"""
    bd = _board(out)
    s = a2pcb.spec()
    (z,) = s['zones']
    (strip,) = [k for k in s['keepouts'] if k['kind'] == 'body']
    on_strip = []
    for p in s['parts']:
        b = [min(v[1] for v in bd['body'][p['ref']]), min(v[2] for v in bd['body'][p['ref']]),
             max(v[3] for v in bd['body'][p['ref']]), max(v[4] for v in bd['body'][p['ref']])]
        if p['side'] == 'F':
            assert p['h'] <= (z['max_h'] if _hit(b, z['rect']) else 3.0), p['ref']
        else:
            assert p['h'] <= 5.4, p['ref']
            if _hit(b, strip['rect']):
                on_strip.append(p['ref'])
    assert on_strip == ['R3']


def test_generic_builder_reproduces_committed_a2(out, tmp_path, monkeypatch):
    """공통 흐름(build_pcb.main('a2'))으로 만든 A2가 커밋된 output/cube-pcb와 바이트가 같다(Gerber·드릴은 날짜 줄만 뺀다).
    out은 build_cube_pcb.py로 만들고, 그 main은 build_pcb.main('a2', 출력 폴더)를 그대로 부른다(아래에서 확인)."""
    calls = []
    monkeypatch.setattr(build, 'main', lambda board, o=None: calls.append((board, o)) or 0)
    assert build_cube_pcb.main(tmp_path) == 0 and calls == [('a2', tmp_path)]
    git = HW / 'output' / 'cube-pcb'
    for f in ('a2.kicad_pcb', 'a2_pads.json', 'a2_parts.csv', 'drc.json'):
        assert (out / f).read_bytes() == (git / f).read_bytes(), f
    names = lambda d: sorted(f.name for f in (d / 'gerbers').iterdir() if f.is_file())
    undated = lambda f: [x for x in f.read_text().splitlines() if not re.search(r'CreationDate| date \d{4}-', x)]
    assert names(out) == names(git) and len(names(git)) == 9
    for n in names(git):
        assert undated(out / 'gerbers' / n) == undated(git / 'gerbers' / n), n
