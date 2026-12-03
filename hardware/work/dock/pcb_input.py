"""도크 입력 기판 PCB 배치 명세(JSON v2, work/boards/pcbspec.py): 만능기판(boards.input_board)의 외형·단자 자리·넷을 그대로 KiCad
좌표로 옮긴다(6 × 3 구멍, kx = 1.27 + 2.54·c, ky = 6.35 − 2.54·r). F = 면 A(윗면: AWG20 맨선 모선 두 줄과 굵은 선을 얹어 납땜),
B = 면 B(C-D 다리 납땜). 굵은 전류(어댑터 GST25A05 딸꾹질 ≤ 6 A)는 모선이 나른다: 모선 자리마다 면 A에 마스크 없는 띠 패드
(STRIP_<넷>_1)를 두고, 얹는 단자 J_DC±·J_BUS±와 C-D 다리 구멍 J_CD±는 모두 자기 넷 띠 안에 있다. 구리만으로 나르게 하지 않는다.
부품은 없다(C-D 470 µF는 기판 밖, 다리만 구멍에). 저장소 파이썬에서만 돈다. 이 명세를 공통 빌더(work/boards/pcb_kicad.py)가 읽는다."""
import json
from pathlib import Path
from work.boards import perf, pcbspec
from . import boards as db

OUT = Path(__file__).resolve().parents[2] / 'output' / 'dock-pcb' / 'input' / 'dock_input_spec.json'
ROWS = 3
WIDE = ['BUS5V', 'GND']
# 삼영 KMG 8 × 11.5 다리 Φd 0.6(KMG Series 데이터시트 1쪽 DIMENSIONS 표, ΦD 8). 다리는 늘이거나 굽혀 오므로 간격은 안 봄.
# 구멍은 외부 전선 규칙 Ø1.0·패드 Ø1.8(다리에서 0.4 여유)
KMG_LEAD = 0.6
LEG_DRILL, LEG_PAD = 1.0, 1.8
LAP = (1.9, 1.9)        # 얹는 단자: 판 모서리 구멍(가장자리에서 1.27)이라 1.9(가장자리 0.32). 띠 안에 든다
# 띠 폭 2.0, 판 가장자리에서 0.32(규칙 0.3). 가장자리 줄 구멍은 가장자리에서 1.27이라 띠가 안쪽으로 0.05 비낀다
STRIP_W, EDGE_GAP = 2.0, 0.32
# 극성 글은 띠 사이 빈 줄(2.6)에 자기 띠 쪽으로 붙인다. 글 상자가 1.7 높이라 위아래로 못 쌓아 왼쪽 +5V, 오른쪽 GND. 판 이름은 면 B
# 명세 자리 = 보드에 놓인 자리(시험이 봄). +5V는 DC 끝 '+' 표시(아래) 오른쪽으로 비킨 자리
TEXTS = [{'text': '+5V', 'side': 'F', 'x': 3.9, 'y': 4.2}, {'text': 'GND', 'side': 'F', 'x': 12.2, 'y': 3.4},
         {'text': 'DOCK IN R1', 'side': 'B', 'x': 7.62, 'y': 3.81}]
# C-D 다리를 납땜하는 면 B에 극성 표시(명세 silk 선): J_CD± 링 오른쪽(링 가운데에서 MARK_DX), 가로 1.0, '+'는 세로 1.0 더
MARKS = {'J_CD+': '+', 'J_CD-': '-'}
MARK_DX, MARK_ARM, MARK_W = 2.1, 0.5, 0.2
# 어댑터 선을 얹는 면 A의 DC 끝에도 띠마다 극성 표시(같은 모양): J_DC± 열, 제 띠 안쪽 가장자리에서 HUG(패드–실크 0.2 + 0.05).
# +5V·GND 글은 제 띠에 0.25, 남의 띠에 1.03이고 DC 끝에는 +5V만 있어, 극성 눈 확인(06 6.2절 4)이 이 표시를 본다
DC_MARKS = {'J_DC+': '+', 'J_DC-': '-'}
HUG = 0.25
_r = pcbspec._r


def spec():
    b = db.input_board()
    W, H = perf.PITCH * b.cols, perf.PITCH * b.rows
    net_of = {m: n for n, ms in db.IN_NETS.items() for m in ms}
    wires = []
    for p in db.IN_PARTS:
        if p.pkg != 'WIRE':
            continue                              # 모선 접합점(JOINT)은 띠가 대신한다
        x, y = _r(*pcbspec.to_kicad(ROWS, *perf.hole_mm(p.pins[''])))
        w, h = (LEG_PAD, LEG_PAD) if p.entry else LAP
        wires.append({'ref': p.ref, 'x': x, 'y': y, 'side': pcbspec.LAYER[p.entry or p.face], 'smd': not p.entry,
                      'net': net_of[p.ref], 'w': w, 'h': h, 'drill': LEG_DRILL if p.entry else None})
    for n in WIDE:                                # 모선 한 줄 = 띠 하나(판 가로 전체, 가장자리 줄이면 안쪽으로 비낌)
        (row,) = {r for wi in db.IN_WIRES if wi.net == n for _, r in wi.path}
        y = pcbspec.to_kicad(ROWS, 0, perf.PITCH * row)[1]
        y0 = min(max(y - STRIP_W / 2, EDGE_GAP), H - EDGE_GAP - STRIP_W)
        x, y, w = _r(W / 2, y0 + STRIP_W / 2, W - 2 * EDGE_GAP)
        wires.append({'ref': f'STRIP_{n}_1', 'x': x, 'y': y, 'side': 'F', 'smd': True, 'net': n, 'w': w, 'h': STRIP_W,
                      'drill': None})
    def mark(x, y, sign, side, why):
        a = MARK_ARM
        arms = [[[x - a, y], [x + a, y]]] + ([[[x, y - a], [x, y + a]]] if sign == '+' else [])
        return [{'side': side, 'pts': [_r(*u), _r(*v)], 'width': MARK_W, 'why': why} for u, v in arms]
    strip = {w['net']: w for w in wires if w['ref'].startswith('STRIP_')}
    silk = []
    for w in wires:
        if w['ref'] in MARKS:
            silk += mark(w['x'] + MARK_DX, w['y'], MARKS[w['ref']], 'B', w['ref'] + ' ' + MARKS[w['ref']])
    for w in wires:
        if w['ref'] in DC_MARKS:
            sg, st = DC_MARKS[w['ref']], strip[w['net']]
            d = 1 if st['y'] < H / 2 else -1             # 띠 안쪽(판 가운데) 쪽
            silk += mark(w['x'], st['y'] + d * (STRIP_W / 2 + HUG + MARK_W / 2 + (MARK_ARM if sg == '+' else 0)), sg, 'F',
                         w['ref'] + ' ' + sg)
    ol = pcbspec.outline(b.cols, b.rows)
    return {
        'name': 'dock-input', 'zip': 'DOCK_INPUT_R1_gerbers.zip', 'outline': ol, 'parts': [], 'wires': wires, 'keepouts': [], 'silk': silk,
        'zones': [{'layer': pcbspec.LAYER[f], 'rect': [0, 0] + ol[2], 'max_h': h} for f, h in sorted(b.limits.items())],
        'rules': pcbspec.rules(WIDE), 'net_class_wide': WIDE, 'texts': TEXTS, 'fixed': [],
        'silk_w': pcbspec.SILK_W, 'fab_apart': True, 'faces': pcbspec.FACES,
    }


def write_spec(path=OUT):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec(), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
