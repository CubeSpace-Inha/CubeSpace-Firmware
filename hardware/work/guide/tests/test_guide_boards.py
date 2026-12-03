"""조립 가이드(START_조립가이드.html)의 기판 단계가 기판 데이터와 맞는지, 공유용 한 파일이 쓸 만한지."""
import json, re
from collections import Counter
from html.parser import HTMLParser
import pytest
from work import build_guide_boards as bg
from work.build_guide_boards import BOARDS, GUIDE, HTML, PCB, PCB_DIR, split_html
from work.build_guide_share import OUT as SHARE
from work import build_pcb as pcb_build

HOLE = re.compile(r'\((\d+),(\d+)\)')


def steps():
    return split_html(HTML.read_text(encoding='utf-8'))[0]


def test_steps_json_parses_with_ids_1_to_n():
    s = steps()
    assert [x['id'] for x in s] == list(range(1, len(s) + 1))


def test_every_part_and_wire_is_in_exactly_one_step():
    parts = {n: Counter() for n in BOARDS}
    wires = {n: Counter() for n in BOARDS}
    for s in steps():
        for n, it in (s['args'].get('boards') or {}).items():
            parts[n].update(it['parts'])
            wires[n].update(it['wires'])
    for n, b in BOARDS.items():
        if n in bg.PCBS:                # PCB 판: 부품은 PCB 단계(아래 시험), 내부 전선·접합점·통과 구멍은 구리. 외부 전선 패드만 만능기판 자리로
            assert parts[n] == Counter(p.ref for p in b.parts if p.pkg == 'WIRE') and not wires[n], n
            continue
        assert parts[n] == Counter(p.ref for p in b.parts), n
        assert wires[n] == Counter(range(1, len(b.wires) + 1)), n


def test_each_pcb_board_holds_each_spec_part_once():
    """PCB 출력(work/build_pcb.py)이 있는 기판마다(큐브 A2, 패드 제어·데이터·입력, 도크 포고 띠·입력) 그 장은 PCB 판이고,
    PCB 명세의 부품이 PCB 단계에 한 번씩 있다. 그 기판만 다루는 단계 글에는 만능기판 구멍 (열,행)이 없다."""
    specs = {}
    for n, key in bg.PCB_OF.items():
        cfg = pcb_build.BOARDS[key]
        specs[n] = json.loads((cfg['out'] / cfg['spec']).read_text(encoding='utf-8'))
    assert set(bg.PCBS) == set(specs) == set(BOARDS)
    got = {n: Counter() for n in specs}
    for s in steps():
        for n, it in s['args'].get('pcb', {}).items():
            got[n].update(it['parts'])
        names = set(s['args'].get('boards') or {}) | set(s['args'].get('pcb', {}))
        if names and names <= set(specs):
            assert not HOLE.search(' '.join([s['title'], s['prepare'], *s['todo'], s['why'], s['check'], s['note']])), s['id']
    for n, s in specs.items():
        assert got[n] == Counter(p['ref'] for p in s['parts']), n


def test_pcb_cube_wire_steps_name_no_holes_and_no_same_net_neighbour():
    """PCB 판: 04·05장 글에 만능기판 (열,행)이 없고, '소리가 나면 안 되는' 이웃 패드는 모두 그 전선 패드와 다른 넷."""
    pads = json.loads((PCB_DIR / 'a2_pads.json').read_text(encoding='utf-8'))
    named = 0
    for s in steps():
        if not s['ch'].startswith(('04', '05')):
            continue
        assert not HOLE.search(' '.join([s['title'], s['prepare'], *s['todo'], s['why'], s['check'], s['note']])), s['id']
        wire = [r for r in (s['args'].get('boards') or {}).get('cube-a2', {}).get('parts', []) if r.startswith('J_')]
        for m in re.finditer(r'다른 넷 패드\(([^)]*)\)', s['check']):
            for x in m[1].split('·'):
                ref, _, n = x.partition(' 패드')
                key = f'{ref}.{n.strip()}' if n.strip() else f'J_{ref}.1'
                assert pads[key]['net'] != pads[f'{wire[0]}.1']['net'], (s['id'], x)
                named += 1
    assert named


def test_pcb_pad_dock_wire_steps_name_real_other_net_neighbours():
    """패드·도크 PCB: 외부 전선 패드를 다루는 단계마다, 보드에서 1.0 mm 안에 다른 넷 패드가 있는 패드는 확인 글에
    '<기판> <이름> 패드: 이웃한 다른 넷 패드(…)'가 있고, 적힌 이웃은 그 기판의 실제 패드이며 넷이 다르다.
    리뷰가 짚은 이웃(DCP–ADP, DCN–RE3.2, CP-–RE1.2, STRIP-–R_G.2)은 꼭 적힌다."""
    board_of = {bg.NAME[n]: n for n in bg.PCBS if n != 'cube-a2'}
    clause = re.compile(rf'({"|".join(map(re.escape, board_of))}) (\S+) 패드: 이웃한 다른 넷 패드\(([^)]*)\)')
    listed, named = {}, 0
    for s in steps():
        found = {}
        for m in clause.finditer(s['check']):
            n, pads = board_of[m[1]], bg.PCBS[board_of[m[1]]]['pads']
            own = pads[f'J_{m[2]}.1']
            for x in m[3].split('·'):
                ref, _, k = x.partition(' 패드')
                q = pads[f'{ref}.{k.strip()}' if k.strip() else f'J_{ref}.1']
                assert q['net'] != own['net'], (s['id'], m[2], x)
                named += 1
            found[(n, f'J_{m[2]}')] = m[3].split('·')
        listed.update(found)
        for n, it in (s['args'].get('boards') or {}).items():
            if n not in board_of.values():
                continue
            for r in it['parts']:
                p = bg.PART_OF[n][r]
                if p.pkg == 'WIRE' and bg.pcb_near(n, r, 'F' if p.face == 'A' else 'B'):
                    assert (n, r) in found, (s['id'], n, r)
    for (n, r), x in {('pad-input', 'J_DCP'): 'ADP 패드', ('pad-input', 'J_DCN'): 'RE3 패드 2',
                      ('pad-input', 'J_CP-'): 'RE1 패드 2', ('pad-input', 'J_STRIP-'): 'R_G 패드 2'}.items():
        assert x in listed[(n, r)], (r, listed.get((n, r)))
    assert named


def test_each_pcb_strip_has_one_busbar_step():
    """굵은 전류 띠(PCB 명세의 STRIP_ 전선)마다 모선 단계가 꼭 하나(띠만으로는 굵은 전류를 못 나름)."""
    got = Counter((n, r) for s in steps() for n, it in s['args'].get('pcb', {}).items() for r in it.get('strips', []))
    want = Counter((n, w['ref']) for n, x in bg.PCBS.items() for w in x['spec']['wires'] if w['ref'].startswith('STRIP_'))
    assert want and got == want


def test_pcb_drawing_pin_labels_and_boxes_sit_on_real_pads(monkeypatch):
    """PCB 단계 그림(기판마다, 면마다, 뒷면은 거울상): 패드 이름(K·A·E·B·C·SOT 번호·1212 다리·+·1번)은 보드에서 읽은 그 패드
    사각형 안에, 주황 상자는 그 부품의 실제 패드를 모두 감싼다."""
    if not bg.PCBS:
        pytest.skip('PCB 판 없음')
    monkeypatch.setattr(bg, 'pcb_base', lambda name, face: '')      # KiCad 그림 바탕은 이 검사와 상관없음
    if PCB:
        assert bg.pcb_pin_labels('cube-a2', 'D2B') == bg.pcb_pin_labels('cube-a2', 'D2') == {'1': 'K', '2': 'A'}
    named = 0
    for name, it in bg.PCBS.items():
        pads, S, W = it['pads'], bg.SCALE[name], max(v for v, _ in it['spec']['outline'])
        for ref, p in it['part'].items():
            mine = {k.partition('.')[2]: v for k, v in pads.items() if k.partition('.')[0] == ref}
            labs = {v: n for n, v in bg.pcb_pin_labels(name, ref).items()}
            for face in {p['side'], 'F' if bg.pcb_tht(name, ref) else p['side']}:
                svg = bg.draw_pcb(0, bg.pn(name), face, [], [], [ref], [], [], 0, 0, 1.0)[0]
                X = (lambda x: W - x / S) if face == 'B' else (lambda x: x / S)
                for x, y, t in re.findall(r'<text x="([-\d.]+)" y="([-\d.]+)" font-size="12"[^>]*>([^<]+)</text>', svg):
                    if t in labs:
                        q = mine[labs[t]]
                        assert abs(X(float(x)) - q['x']) <= q['w'] / 2 and abs(float(y) / S - q['y']) <= q['h'] / 2, \
                            (name, ref, face, t, X(float(x)), float(y) / S, q)
                        named += 1
                x, y, w, h = map(float, re.search(r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="3"',
                                                  svg).groups())
                (x0, x1), y0, y1 = sorted((X(x), X(x + w))), y / S, (y + h) / S
                for n, q in mine.items():
                    assert x0 <= q['x'] - q['w'] / 2 and q['x'] + q['w'] / 2 <= x1 and \
                        y0 <= q['y'] - q['h'] / 2 and q['y'] + q['h'] / 2 <= y1, (name, ref, face, n)
    assert named


def test_every_named_hole_exists_on_its_board():
    for s in steps():
        boards = s['args'].get('boards')
        if not boards:
            continue
        named = set()
        for n, it in boards.items():
            b = BOARDS[n]
            for c, r in it['holes']:
                assert 0 <= c < b.cols and 0 <= r < b.rows and (c, r) not in b.removed, (s['id'], n, (c, r))
            for c, r in it.get('removed', []):
                assert (c, r) in b.removed, (s['id'], n, (c, r))
            named |= {tuple(h) for h in it['holes'] + it.get('removed', [])}
        text = ' '.join([s['title'], s['prepare'], *s['todo'], s['why'], s['check'], s['note']])
        for m in HOLE.finditer(text):
            assert (int(m[1]), int(m[2])) in named, (s['id'], m[0])


def test_every_drawing_exists():
    for s in steps():
        assert (GUIDE / s['drawing']).is_file(), (s['id'], s['drawing'])


def test_share_file_is_one_parseable_page_under_12_mb():
    s = SHARE.read_text(encoding='utf-8')
    assert SHARE.stat().st_size <= 12_000_000
    assert 'src="drawings/' not in s and 'href="../' not in s
    HTMLParser().feed(s)
    shared = json.JSONDecoder().raw_decode(s[s.index('const STEPS=') + len('const STEPS='):])[0]
    assert len(shared) == len(steps()) and all(x['drawing'].startswith('data:') for x in shared)
    assert not any(t in s.lower() for t in ('<!doctype', '<html', '<head>', '<body'))


def test_saved_progress_key_and_label_are_the_guide_revision():
    """진행 저장 키(cubeAssemblyR*)와 머리 글(ASSEMBLY GUIDE R*)이 모두 bg.REV. 단계 id가 바뀌면 REV를 올려 예전 진행이 다른 단계를 가리키지 않게."""
    s = HTML.read_text(encoding='utf-8')
    assert set(re.findall(r'cubeAssemblyR\d+', s)) == {f'cubeAssembly{bg.REV}'}
    assert set(re.findall(r'ASSEMBLY GUIDE R\d+', s)) == {f'ASSEMBLY GUIDE {bg.REV}'}
