"""패드 입력 기판 PCB 배치 명세(JSON v2, work/boards/pcbspec.py): 만능기판(boards.input_board, 15 × 10 구멍)의 외형·1212 다리·
전선 패드 자리·넷을 그대로 KiCad 좌표로 옮긴다(kx = 1.27 + 2.54·c, ky = 24.13 − 2.54·r). F = 면 A(부품 면: 1212·저항·모선),
B = 면 B(납땜 면, 판 쪽: SOT-23, 받침 돌기). 굵은 전류(어댑터 뒤 9 A)는 배선이 아니라 면 A의 드러난 띠(STRIP_<넷>_<k>, 마스크 없는
SMD 사각형)에 납땜한 AWG20 모선·우회선·16/18 AWG 선이 나른다. 얹는 J_ 패드는 제자리 SMD로 남기고 같은 넷 띠에 겹친다.
만능기판 모선 납땜 자리(JOINT)는 띠가 대신한다. 저장소 파이썬에서만 돈다."""
import json
from pathlib import Path
from work.boards import perf, pcbspec
from . import boards as pb

OUT = Path(__file__).resolve().parents[2] / 'output' / 'pad-pcb' / 'input' / 'pad_input_spec.json'
ROWS = 10
WIDE = ['P5V_IN', '+5V_LED', '+5V_STRIP', 'GND']    # 0.5 배선은 작은 전류용(저항·SOT 이음), 굵은 전류는 띠 위 선
# 모선 띠: 넷 → (첫 구멍, 끝 구멍), 지금 만능기판 면 A 모선 경로. 폭 1.9: 판 끝 구멍(가장자리에서 1.27)에서 가장자리 0.3을
# 지키는 최대 1.94보다 좁게. 16 AWG 도체 Ø1.291·AWG20 Ø0.812(AWG 표)를 띠 위에 얹는다
# +5V_LED 띠만 0행까지 늘린다: 두 1212 사이(3.8 폭)에는 넷 이름 글 자리가 없어 판 끝 줄(0행)에 글을 두고 띠를 그 곁까지 잇는다
STRIPS = {'P5V_IN': ((0, 1), (0, 3)), '+5V_LED': ((7, 0), (7, 5)), '+5V_STRIP': ((14, 2), (14, 4)), 'GND': ((7, 9), (14, 9))}
STRIP_W = 1.9
LAP = 1.9           # 얹는 J_ 패드(띠 위 자리 표시) 한 변
SIG = (1.0, 1.8)    # 스루홀 신호 전선(J_ADP·J_LEN·J_OE) 구멍·패드
# Adafruit 1212(GitHub adafruit/Adafruit-SMT-Breakout-PCBs 'SOIC+TSSOP-8 300mil DIP.brd'): 판 10.795 × 13.97, 다리 구멍 두 줄 7.62,
# 줄마다 4개 2.54, 구멍 Ø0.889. 1212 구멍을 지나는 다리 토막은 Ø1.0 구멍에 들어간다. 패드 Ø1.7(돌기 금지 사각형에서 0.08)
LEG_DRILL, LEG_PAD = 1.0, 1.7
LIVE = 0.5          # 고정 다리(G 말고)는 1212 안에서 FET S·D에 이어져 살아 있다: 배선은 이만큼 떨어진다(면 B 라우터 금지 테)
# J_LEN(2,0)은 J_ADP·J_OE 사이, 위는 판 끝, 2.54 아래는 Q-P4 5·6번 다리라 Ø1.7 패드에 테 0.5를 두면 LED_EN이 나갈 격자 줄이 없다.
# 두 다리는 구멍째 뺀다(1212에 그 두 토막을 꽂지 않음): 6개 구멍은 1212를 반 바퀴 돌리거나 뒤집으면 맞지 않아 G가 늘 제자리.
# Q-P3은 1번 끝 1·7번을 뺀다. 8구멍 그대로면 어느 방향으로도, Q-P4 토막 6개도 맞는다. 짝 {1,7}은 반 바퀴·뒤집음마다
# 다른 짝({3,5}·{4,6}·{2,8})이 되어 제 방향으로만 맞고, Q-P4의 뺀 짝 {5,6}을 돌리거나 뒤집은 {1,2}·{3,4}·{7,8}과도 달라 두 1212를
# 바꿔 꽂을 수 없다(G 곁 {3,5}도 되지만 그러면 LED_EN·OE_N이 계단처럼 꺾여 길이 두 배, {2,8}도 됨). 1212에서도 같은 번호 토막을
# 뺀다(Q-P4 5·6, Q-P3 1·7). Q-P4에서 5·6 대신 7·8을 빼면 뒤집어 맞는다
OMIT_LEGS = {('Q-P4', '5'), ('Q-P4', '6'), ('Q-P3', '1'), ('Q-P3', '7')}
# 신호 배선·비아는 같은 면 드러난 5 V 구리(띠·얹는 패드·5 V 스루홀 패드·산 다리)에서 0.5 밖. 띠·5 V 스루홀 패드 둘레에 LIVE 폭
# 라우터 금지 테를 두른다. +5V_LED는 RA1.1·RE3.1·RB.1을 띠까지 잇는 사각형과 띠를 한 덩이로 면 A에서 두르므로 그 안은 +5V_LED만 지난다
FIVE = ['P5V_IN', '+5V_LED', '+5V_STRIP']
R_PAD = 1.6         # DIN0207 P7.62 라이브러리 패드 지름
# 받침 돌기(판 좌표, 06 8절), 면 B 한 변 4.0(Ø3 + 0.5 둘레) 구리 금지
STANDOFFS = [(164.6, 10.5), (195.5, 4.6), (162.2, 19.2), (193.0, 20.7)]
KEEP = 4.0
_FP = {'R-1/4W': ('Resistor_THT', 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'), 'SOT23-ON': ('Package_TO_SOT_SMD', 'SOT-23')}
# PCB에서 옮긴 부품: ref → (dx, dy, 돌림) KiCad mm. DIN0207 마당은 축에서 ±1.5, 패드 끝에서 1.05라 2.54 간격으로 나란한 저항끼리,
# 5행 패드 쪽 끝이 1212 판(마당 = 판 사각형, ky 12.38부터)과 겹친다: 모두 −y 0.2(1212에서 0.1). 나란한 RA1·RB·RE3은 바깥 둘을
# ±0.55, RE1·RE2·R_G는 R_G를 두고 왼쪽으로 민다(R_G 오른쪽 +5V_STRIP 띠 곁에 넷 이름 글 자리)
MOVE = {'R_G4': (0, -0.2, 0), 'RA2': (0, -0.2, 0), 'RA1': (-0.55, -0.2, 0), 'RE3': (0.55, -0.2, 0),
        'RE1': (-1.1, -0.2, 0), 'RE2': (-0.55, -0.2, 0), 'R_G': (0, -0.2, 0)}
# 판 글(이 순서로 자리를 잡는다). 얹는 J_ 이름은 같은 넷 띠가 늘 같은 거리라 실크에서 숨으므로(labels 1 mm 규칙) 띠마다 곁에 넷
# 이름을 둔다(제 띠 0.5 안, 다른 띠에서 2.0 넘게): 바꿔 얹으면 어댑터·LED 384개 역전압, 470 µF 터짐. GND 글은 J_DCN·J_CP- 사이
# (RE3·RE1 사이 빈 곳), +5V_STRIP 글은 '+' 끝이 J_STRIP+ 쪽. 'G' = 1212 G(4번) 구멍 열, 1212 판 밖(돌려 얹으면 G가 뜸).
# 판 이름은 면 B. keepout: 그 글 밑에 배선·비아 없음(덮인 비아·배선이 넷 이름·'G'를 가르면 띠를 바꿔 읽음)
TEXTS = [{'text': 'G', 'side': 'F', 'x': 6.35, 'y': 11.3}, {'text': 'G', 'side': 'F', 'x': 31.75, 'y': 24.2},
         {'text': 'P5V_IN', 'side': 'F', 'x': 1.27, 'y': 12.6}, {'text': '+5V_LED', 'side': 'F', 'x': 14.6, 'y': 24.2},
         {'text': '+5V_STRIP', 'side': 'F', 'x': 36.9, 'y': 8.9}, {'text': 'GND', 'side': 'F', 'x': 25.1, 'y': 3.3}]
TEXTS = [{**t, 'keepout': True} for t in TEXTS]
TEXTS += [{'text': 'PAD INPUT R1', 'side': 'B', 'x': 19.05, 'y': 17.0}, {'text': 'BOTTOM', 'side': 'B', 'x': 10.16, 'y': 17.78}]
# 극성 표시(명세 silk 선, 굵기 0.2): J_CP+ 곁 '+'(+5V_LED 띠 아래 끝과 RE3.1 사이, 둘에서 0.2 넘게, 세로 1.0), J_STRIP- 곁 '−'
# (GND 띠 오른쪽 끝 위 빈 곳 x 36~37.8, 곁의 90° 글 +5V_STRIP처럼 세로로: 가로면 돌려 읽을 때 '|'). 단자 → (기호, 가운데, 가로 반, 세로 반)
MARKS = {'J_CP+': ('+', (20.7, 11.45), 0.3, 0.5), 'J_STRIP-': ('-', (36.83, 3.2), 0, 0.5)}     # '+' 아래 끝은 RE3 몸체 실크에서 0.1
MARK_W = 0.2
_r = pcbspec._r


def _b1212(p):
    """1212 다리 = 직접 만든 스루홀(1번 네모, OMIT_LEGS는 없음), 4번(G)만 넷. 몸체(flat_body) = 1212 판 사각형."""
    net = next(n for n, ms in pb.IN_NETS.items() if f'{p.ref}.G' in ms)
    pads = {str(k): ('G' if k == 4 else f'M{k}', net if k == 4 else None) for k in range(1, 9) if (p.ref, str(k)) not in OMIT_LEGS}
    body = next(r for f, k, r, h in perf.footprints(p) if k == 'body')
    q = pcbspec.part(p, ROWS, pads, None, 'Adafruit 1212 PTH %g/%g' % (LEG_DRILL, LEG_PAD),
                     flat_body=_r(*pcbspec.rect_to_kicad(ROWS, body)))
    q['custom'] = [{'num': k, 'x': x, 'y': y, 'w': LEG_PAD, 'h': LEG_PAD, 'shape': 'rect' if k == '1' else 'circle',
                    'drill': LEG_DRILL, 'net': pads[k][1]} for k, (x, y) in q['targets'].items()]
    return q


def _frame(rs, m=LIVE):
    """사각형들 합집합 둘레 m 띠(합집합 안은 비움)를 격자 칸 사각형들로. 라우터 금지로 두르면 안쪽은 안에 있는 넷만 쓴다."""
    big = [[x0 - m, y0 - m, x1 + m, y1 + m] for x0, y0, x1, y1 in rs]
    xs, ys = (sorted({v for r in rs + big for v in r[i::2]}) for i in (0, 1))
    inside = lambda r, x, y: r[0] < x < r[2] and r[1] < y < r[3]
    return [_r(a, c, b, d) for a, b in zip(xs, xs[1:]) for c, d in zip(ys, ys[1:])
            if any(inside(r, (a + b) / 2, (c + d) / 2) for r in big) and not any(inside(r, (a + b) / 2, (c + d) / 2) for r in rs)]


def spec():
    b = pb.input_board()
    net_of = {m: n for n, ms in pb.IN_NETS.items() for m in ms}
    parts = []
    for p in pb.IN_PARTS:
        if p.note == '1212':
            parts.append(_b1212(p))
        elif p.pkg in _FP:
            pads = {str(i + 1): (n, net_of[perf.pin_name(p, n)]) for i, n in enumerate(p.pins)}   # SOT: 1 B, 2 E, 3 C
            parts.append(pcbspec.part(p, ROWS, pads, *_FP[p.pkg], move=list(MOVE.get(p.ref, (0, 0, 0)))))
    wires = []
    for p in pb.IN_PARTS:
        if p.pkg == 'WIRE':
            x, y = pcbspec.to_kicad(ROWS, *perf.hole_mm(p.pins['']))
            w = LAP if not p.entry else SIG[1]
            wires.append({'ref': p.ref, 'x': _r(x)[0], 'y': _r(y)[0], 'side': pcbspec.LAYER[p.entry or p.face], 'smd': not p.entry,
                          'net': net_of[p.ref], 'w': w, 'h': w, 'drill': SIG[0] if p.entry else None})
    for n, (a, c) in STRIPS.items():
        x0, y0, x1, y1 = pcbspec.rect_to_kicad(ROWS, perf.hole_mm(a) + perf.hole_mm(c))
        wires.append({'ref': f'STRIP_{n}_1', 'x': _r((x0 + x1) / 2)[0], 'y': _r((y0 + y1) / 2)[0], 'side': 'F', 'smd': True,
                      'net': n, 'w': _r(x1 - x0 + STRIP_W)[0], 'h': _r(y1 - y0 + STRIP_W)[0], 'drill': None})
    ox, oy = pb.IN_ORIGIN
    k = KEEP / 2
    keepouts = []
    for X, Y in STANDOFFS:
        x, y = pcbspec.to_kicad(ROWS, X - ox, Y - oy)
        keepouts.append({'layer': 'B', 'rect': _r(x - k, y - k, x + k, y + k), 'why': '받침 돌기', 'kind': 'copper'})
    for p in parts:
        if p['custom']:
            keepouts.append({'layer': 'F', 'rect': p['flat_body'], 'why': f"{p['ref']} 밑(1212 TSSOP 면이 면 A를 봄)", 'kind': 'route'})
            keepouts += [{'layer': 'B', 'rect': _r(q['x'] - q['w'] / 2 - LIVE, q['y'] - q['h'] / 2 - LIVE, q['x'] + q['w'] / 2 + LIVE,
                                                  q['y'] + q['h'] / 2 + LIVE), 'why': f"{p['ref']}.{q['num']} 산 다리", 'kind': 'route'}
                         for q in p['custom'] if not q['net']]
    # 5 V 테: 5 V 스루홀 패드(옮긴 자리)는 면 B에서 둘레만, 면 A에서는 제 넷 띠까지 잇는 사각형(패드와 그 띠 위 투영의 외곽)과 띠를 한 덩이로
    strip = {w['net']: [w['x'] - w['w'] / 2, w['y'] - w['h'] / 2, w['x'] + w['w'] / 2, w['y'] + w['h'] / 2] for w in wires
             if w['ref'].startswith('STRIP_')}
    region = {n: [strip[n]] for n in FIVE}
    for p in parts:
        for k, n in p['pads'].items():
            if n in FIVE and not p['custom']:
                x, y = (v + d for v, d in zip(p['targets'][k], p['move']))
                pb_ = [x - R_PAD / 2, y - R_PAD / 2, x + R_PAD / 2, y + R_PAD / 2]
                s = strip[n]
                pr = [min(max(pb_[i], s[i % 2]), s[i % 2 + 2]) for i in range(4)]      # 패드 상자를 띠 안으로 누른 것
                region[n].append(_r(min(pb_[0], pr[0]), min(pb_[1], pr[1]), max(pb_[2], pr[2]), max(pb_[3], pr[3])))
                keepouts += [{'layer': 'B', 'rect': r, 'why': f"{p['ref']}.{k} 5 V 둘레", 'kind': 'route'} for r in _frame([pb_])]
    keepouts += [{'layer': 'F', 'rect': r, 'why': f'{n} 둘레', 'kind': 'route'} for n in FIVE for r in _frame(region[n])]
    # 면 A 우회선 통로(띠와 1212 판 사이, 판 높이 범위): 맨 S·D 우회선이 내려오는 곳에 신호 배선 없음
    for p in parts:
        if p['custom']:
            bx = p['flat_body']
            for n in FIVE:
                s = strip[n]
                gap = [s[2], bx[0]] if 0 <= bx[0] - s[2] < 2 else [bx[2], s[0]] if 0 <= s[0] - bx[2] < 2 else None
                if gap:
                    keepouts.append({'layer': 'F', 'rect': _r(gap[0], bx[1], gap[1], bx[3]), 'why': f"우회선 통로 {p['ref']}–{n}",
                                     'kind': 'route'})
    silk = []
    for ref, (sign, (x, y), a, h) in MARKS.items():
        arms = ([[[x - a, y], [x + a, y]]] if a else []) + [[[x, y - h], [x, y + h]]]
        silk += [{'side': 'F', 'pts': [_r(*u), _r(*v)], 'width': MARK_W, 'why': f'{ref} {sign}'} for u, v in arms]
    # 극성 표시 밑에 비아 없음, 배선은 그 띠 넷만(넷 이름 글과 같은 까닭). '+'는 RE3.1을 +5V_LED 띠에 잇는 길 위에 있다
    w, ws = MARK_W / 2, {x['ref']: x for x in wires}
    nets = {n for p in parts for n in p['pads'].values() if n} | {x['net'] for x in wires}
    for x in silk:
        u, v = x['pts']
        r = _r(min(u[0], v[0]) - w, min(u[1], v[1]) - w, max(u[0], v[0]) + w, max(u[1], v[1]) + w)
        own = ws[x['why'].split()[0]]['net']
        keepouts += [{'layer': x['side'], 'rect': r, 'why': x['why'] + ' 밑 비아', 'kind': 'route', 'via': True},
                     {'layer': x['side'], 'rect': r, 'why': x['why'] + ' 밑', 'kind': 'route', 'nets': sorted(nets - {own})}]
    ol = pcbspec.outline(b.cols, b.rows)
    whole = [0, 0] + ol[2]
    return {
        'name': 'pad-input', 'zip': 'PAD_INPUT_R1_gerbers.zip', 'outline': ol, 'parts': parts, 'wires': wires,
        'keepouts': keepouts, 'zones': [{'layer': pcbspec.LAYER[f], 'rect': whole, 'max_h': h} for f, h in sorted(b.limits.items())],
        'rules': pcbspec.rules(WIDE), 'net_class_wide': WIDE, 'texts': TEXTS, 'silk': silk,
        'silk_w': pcbspec.SILK_W, 'fab_apart': True, 'faces': pcbspec.FACES, 'via_off_silk': True,
        'fixed': [p['ref'] for p in parts if p['custom']],
    }


def write_spec(path=OUT):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec(), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
