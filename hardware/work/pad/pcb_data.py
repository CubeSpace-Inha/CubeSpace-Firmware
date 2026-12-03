"""패드 데이터 기판 PCB 배치 명세(JSON v2, work/boards/pcbspec.py): 만능기판(boards.data_board)의 외형·부품·전선 패드 자리·넷을
그대로 KiCad 좌표로 옮긴다(6 × 21 구멍, kx = 1.27 + 2.54·c, ky = 52.07 − 2.54·r). F = 면 A(부품 면, 아래로 향함), B = 면 B
(납땜 면, 판 쪽, 받침 돌기 1.5 위). 전선은 모두 면 A에서 넣어 면 B에서 납땜(구멍 1.0·패드 1.8).
이 기판의 GND가 패드 GND 한 점이다(J_CGND = USB 쪽, J_DGND = 어댑터 쪽): 구리 붓기 없음, 넷은 만능기판 넷 그대로.
저장소 파이썬에서만 돈다. 이 명세를 공통 빌더(work/boards/pcb_kicad.py)가 읽는다."""
import json
from pathlib import Path
from work.boards import perf, pcbspec
from . import boards as pb

OUT = Path(__file__).resolve().parents[2] / 'output' / 'pad-pcb' / 'data' / 'pad_data_spec.json'
ROWS = 21
WIDE = ['+5V_BUF', 'GND']
# 받침 돌기(Ø3, 높이 1.5) 판 좌표(06 8절, 02 1.2절). 면 B에 한 변 KEEP 정사각형 구리 금지(돌기 + 0.5, 돌기가 마스크 면에 닿게)
STANDOFFS = [(20.3, 37.2), (21.7, 77.8)]
KEEP = 4.0
# TI SCLS264R N(R-PDIP-T**): 2.54 간격, 줄 7.62. TDK FG 목록 FG18: 다리 2.5 ± 0.8, 몸체 4.0 × 5.5 × 2.5 이하(다리를 꺾어 눕힘)
# 마당 = 산 부품 데이터시트 최대 몸체 + YARD. 라이브러리 마당이 모자라는 것만 바꾼다: DIP-14(라이브러리 길이 18.3 < TI 최대
# 19.69 + 0.5), FG18(눕힌 몸체 flat_body가 마당이 되므로 몸체에 여유를 더함). DIN0207 마당 9.72 × 3.0은 Ø2.5 × 6.8 + 0.5를 덮음
YARD = 0.25
DIP_A = 19.69           # TI N 패키지 14핀 몸체 길이 최대(SCLS264R 36쪽 A MAX)
FG18_L, FG18_H, FG18_E = 4.0, 5.5, 6.0     # 다리 줄 방향 폭·몸체 길이(꺾임 포함) 최대, 다리 줄에서 눕힌 몸체 끝까지(perf fg18 E)
RD_HALF = 1.45          # RD0~3 마당 반폭(몸체 Ø2.5 + 0.2): 만능기판 판 끝 열 그대로 두고 DIP 마당(2.75~12.48)과 떨어짐
_FP = {'R-1/4W': ('Resistor_THT', 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'),
       'DIP': ('Package_DIP', 'DIP-14_W7.62mm'), 'FLAT': ('Capacitor_THT', 'C_Rect_L4.0mm_W2.5mm_P2.50mm')}
FIXED = ['U-P2']        # DIP-14는 소켓 없이 지금 자리(외부 전선 패드와 함께 옮기지 않음)
# PCB에서 옮긴 부품: ref → (dx, dy, 돌림°)(KiCad mm, 앞면 보기 반시계). 만능기판은 DIN0207(몸체 Ø2.5)을 2.54 간격으로 붙여
# 쌓았는데 KiCad 마당(몸체 + 0.25)은 폭 3.0이라 겹친다. 마당이 0.04 이상 뜨게 3.04~3.1 간격으로 벌린다
MOVE = {
    # 아래(면 A 0~5행): RP0~3·RPD3 묶음을 3.04 간격으로, DIP 마당(TI 최대 몸체 + 0.25, 아래 끝 y 34.23) 밑에서 시작하게 0행 쪽
    # (+y)으로 0.95. RP0 마당 끝 49.44 < 0행 J_ 패드 51.17. RP3은 RD1 마당(아래 끝 y 37.88) 옆이라 +x로 비켜 RD1·RD2 마당
    # 사이(2.72~12.52)에, 맨 위 줄(y 34.28~37.28)에는 위에서 내려온 RPD3을 눕힌다
    'RP0': (0, 0.95, 0), 'RP1': (0, 0.45, 0), 'RP2': (0, -0.05, 0), 'RP3': (2.55, -0.55, 0),
    'RPD3': (-1.26, 30.70, 90),             # 위(17~20행)에 RPD 넷과 C-U2 몸체가 다 들어가지 않음. 패드 1(LED3_IN)이 오른쪽
    # 위(17~20행): RPD0은 그 자리, RPD1·2를 3.1 간격(RPD2 마당 끝 8.97 < C-U2 마당 10.45). C-U2는 DIP 14번 곁 그 자리
    'RPD1': (0.56, 0, 0), 'RPD2': (1.12, 0, 0),
}
# 판 글. 기판 이름은 면 B(면 A는 마당 밖에 11자 글 자리가 없음). 0행 J_5VL(+5V_BUF)과 J_DIN3(Zero GPIO40)은 이웃하고 이름이 숨겨지므로(1 mm 규칙) 두 면에 '5V'·'D3'을 제 패드 바로 위에:
# 두 선을 바꿔 꽂으면 GPIO에 5 V가 들어간다
TEXTS = [{'text': 'PAD DATA R1', 'side': 'B', 'x': 7.62, 'y': 20.0}, {'text': 'BOTTOM', 'side': 'B', 'x': 7.62, 'y': 30.0}]
TEXTS += [{'text': t, 'side': sd, 'x': x, 'y': 50.25} for t, x in (('5V', 13.97), ('D3', 11.43)) for sd in ('F', 'B')]
# Zero GPIO(3.3 V) DATA0~3와 5 V 넷(버퍼 전원 +5V_BUF, AHCT125 출력 Y0~3, 330 Ω 뒤 LED0~3_IN)은 서로 드러난 패드 둘레 0.5 안에
# 배선·비아가 없다(빌더 apart, 두 방향). 납이 번지면 5 V가 GPIO로 들어간다
GPIO = [f'DATA{i}' for i in range(4)]
FIVE = ['+5V_BUF'] + [f'Y{i}' for i in range(4)] + [f'LED{i}_IN' for i in range(4)]
# 버퍼 전원 +5V_BUF도 LED3_IN(RPD3 패드 1이 U-P2 14번 곁)·OE_N(J_OE가 J_5VL 곁)과 0.5: 붙으면 데이터 3이 늘 HIGH, OE_N이 늘 꺼짐
APART = [{'a': GPIO, 'b': FIVE, 'gap': 0.5, 'why': 'GPIO–5 V'}, {'a': ['+5V_BUF'], 'b': ['LED3_IN', 'OE_N'], 'gap': 0.5, 'why': '+5V_BUF 곁'}]
_r = pcbspec._r


def _part(p, net_of):
    pads = {n: (n, net_of[perf.pin_name(p, n)]) for n in sorted(p.pins, key=int)}    # 패드 n = 만능기판 핀 n = 회로 핀 n
    xs, ys = zip(*[pcbspec.to_kicad(ROWS, *perf.hole_mm(h)) for h in p.pins.values()])
    flat = yard = None
    if p.pkg == 'FLAT':                # 눕힌 FG18: 다리 줄에서 FG18_E − FG18_H ~ FG18_E(+r = KiCad −y), 둘레에 YARD
        body = next(r for f, k, r, h in perf.footprints(p) if k == 'body')
        x0, y0, x1, y1 = pcbspec.rect_to_kicad(ROWS, body)
        assert y1 < ys[0] and abs(x1 - x0 - FG18_L) < 1e-6, p.ref
        flat = _r(x0 - YARD, ys[0] - FG18_E - YARD, x1 + YARD, ys[0] - (FG18_E - FG18_H) + YARD)
    elif p.pkg == 'DIP':               # 가로는 라이브러리 마당(패드 + 0.26), 세로는 TI 최대 길이 + YARD를 패드 줄 가운데에
        yc = (min(ys) + max(ys)) / 2
        yard = {'rect': _r(min(xs) - 1.06, yc - DIP_A / 2 - YARD, max(xs) + 1.05, yc + DIP_A / 2 + YARD)}
    elif p.ref.startswith('RD'):       # 세로 저항: 길이는 라이브러리 마당(패드 + 0.25), 반폭 RD_HALF
        assert xs[0] == xs[1], p.ref
        yard = {'rect': _r(xs[0] - RD_HALF, min(ys) - 1.05, xs[0] + RD_HALF, max(ys) + 1.05)}
    return pcbspec.part(p, ROWS, pads, *_FP[p.pkg], move=list(MOVE.get(p.ref, (0, 0, 0))), flat_body=flat, courtyard=yard)


def spec():
    b = pb.data_board()
    net_of = {m: n for n, ms in pb.DATA_NETS.items() for m in ms}
    parts = [_part(p, net_of) for p in pb.DATA_PARTS if p.pkg in _FP]
    wires = []
    for p in pb.DATA_PARTS:
        if p.pkg == 'WIRE':
            assert p.entry == 'A' and p.face == 'B', p.ref
            x, y = pcbspec.to_kicad(ROWS, *perf.hole_mm(p.pins['']))
            wires.append({'ref': p.ref, 'x': _r(x)[0], 'y': _r(y)[0], 'side': 'F', 'smd': False, 'net': net_of[p.ref],
                          'w': 1.8, 'h': 1.8, 'drill': 1.0})
    ol = pcbspec.outline(b.cols, b.rows)
    whole = [0, 0] + ol[2]
    k = KEEP / 2
    keepouts = []
    for X, Y in STANDOFFS:
        x, y = pcbspec.to_kicad(ROWS, X - pb.DATA_ORIGIN[0], Y - pb.DATA_ORIGIN[1])
        keepouts.append({'layer': 'B', 'rect': _r(x - k, y - k, x + k, y + k), 'why': '받침 돌기', 'kind': 'copper'})
    return {
        'name': 'pad-data', 'zip': 'PAD_DATA_R1_gerbers.zip', 'outline': ol, 'parts': parts, 'wires': wires,
        'keepouts': keepouts,
        'zones': [{'layer': pcbspec.LAYER[f], 'rect': whole, 'max_h': h} for f, h in sorted(b.limits.items(), reverse=True)],
        'rules': pcbspec.rules(WIDE), 'net_class_wide': WIDE, 'texts': TEXTS, 'fixed': FIXED,
        'silk_w': pcbspec.SILK_W, 'fab_apart': True, 'faces': pcbspec.FACES, 'apart': APART,
    }


def write_spec(path=OUT):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec(), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
