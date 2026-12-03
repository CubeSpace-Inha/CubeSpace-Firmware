"""A2 PCB 배치 명세: 만능기판(perfboard.py)의 부품 자리·면·넷·외형·금지 영역을 KiCad 좌표 dict/JSON(v2, work/boards/pcbspec.py)으로
옮긴다. KiCad 좌표는 큐브 (X, Y)에서 kx = X − a2_x0, ky = a2_y1 − Y(만능기판 mm로는 pcbspec.to_kicad, 9행). y가 아래로 커지므로
KiCad 앞면 보기가 윗면(충전 모듈 쪽)을 위에서 본 모습이고 앞(Y 작은 쪽)이 아래다. F.Cu = 윗면(면 A), B.Cu = 아랫면(면 B).
KiCad 내장 파이썬(3.9)이 아니라 저장소 파이썬에서만 돈다. 이 명세를 공통 빌더(work/boards/pcb_kicad.py)가 읽는다."""
import json
from pathlib import Path
from work.boards import perf, pcbspec
from work import circuit_data as cd
from . import perfboard as pb
from .params import P

_P = P()
OUT = Path(__file__).resolve().parents[2] / 'output' / 'cube-pcb' / 'a2pcb_spec.json'
LAYER = pcbspec.LAYER
ROWS = pb.board().rows  # 만능기판 12 × 9 구멍
REAR_STRIP = 0.8        # 아랫면 뒤 끝 띠(KiCad y 0~0.8): R3 말고 부품 몸체 금지
WIDE = ['DOCK5V', 'DOCK_RAW', 'GND', 'V5_A1', 'VBAT']
FIXED = ['D1', 'R3']    # 외부 전선 패드와 함께 만능기판 구멍 자리 그대로(옮기지 않음)
# D1 마당(courtyard) 지름: TSAL4400 몸체 3.6(perf.PKG['LED3']) + KiCad 여유 0.25 × 2. 라이브러리 LED_D3.0mm의 사각 마당
# (±2.21)은 고정 전선 J_CONTACT·J_S1NO 구멍을 덮는데, 실제 몸체에서 두 구멍까지는 0.24 떠 있다(만능기판 검사와 같음)
D1_COURTYARD = 4.1
SMD_WIRE = {'J_INP': (2.0, 1.9), 'J_OUTN': (2.0, 1.9)}     # U1 4선 윗면 SMD 2.0 × 2.0, 앞 가장자리에서 가까운 둘은 2.0 × 1.9
# 판 글: 'BOTTOM (lid side)'는 1.0 mm 글로 들어갈 빈자리가 없다
TEXTS = [{'text': 'TOP (U1 side)', 'side': 'F', 'x': 6.0, 'y': 3.0}, {'text': 'CUBE A2 R1', 'side': 'F', 'x': 6.0, 'y': 4.4},
         {'text': 'BOTTOM', 'side': 'B', 'x': 29.0, 'y': 9.0}]

# 비워 둘 C3B(처음엔 납땜 안 함): C3과 같은 두 넷·면·높이. C3 바로 뒤 줄에 세로로, 아랫면 다른 부품 몸체·단자와 0.5 mm 이상 뜬다
C3B = perf.Part('C3B', '10u', '0805', 'B', {'1': (3, 3.5), '2': (3, 2.5)}, h=1.35)
# 비워 둘 D2B: 충전이 끊기면 D2(1N5819, DO-41 구멍)를 떼고 붙일 PMEG2010ER(SOD-123W, 구멍에 안 들어감) 자리. D2와 같은 두 넷·면.
# D2 바로 뒤 줄 만능기판 R10 구멍 자리에 가로로(A가 D2 A 위), R10은 MOVE로 옮긴다
D2B = perf.Part('D2B', 'PMEG2010ER', 'SOD123W', 'B', {'K': (2, 2), 'A': (1, 2)})
SPARE = {'C3B': (C3B, 'C3'), 'D2B': (D2B, 'D2')}      # 비워 둘 자리 → (부품, 같은 넷·같은 핀 이름의 원래 부품)

_R0805 = ('Resistor_SMD', 'R_0805_2012Metric_Pad1.20x1.40mm_HandSolder')
_C0805 = ('Capacitor_SMD', 'C_0805_2012Metric_Pad1.18x1.45mm_HandSolder')
_SOT23 = ('Package_TO_SOT_SMD', 'SOT-23')
_FP = {
    '1210': ('Capacitor_SMD', 'C_1210_3225Metric_Pad1.33x2.70mm_HandSolder'),
    'SOD123': ('Diode_SMD', 'D_SOD-123'), 'SOD123W': ('Diode_SMD', 'Nexperia_CFP3_SOD-123W'), 'SOT23-ON': _SOT23, 'SOT23-AO': _SOT23,
    'R-1/4W': ('Resistor_THT', 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'),
    'R-SMALL': ('Resistor_THT', 'R_Axial_DIN0204_L3.6mm_D1.6mm_P7.62mm_Horizontal'),
    'DO-41': ('Diode_THT', 'D_DO-41_SOD81_P7.62mm_Horizontal'),
    'LED3': ('LED_THT', 'LED_D3.0mm'),
    'TO92-FLAT': ('Package_TO_SOT_THT', 'TO-92_Inline_Wide'),
}
# R5는 만능기판에서 세로 2피치(5.08)라 P7.62 발자국이 안 맞는다
_FP_REF = {'R5': ('Resistor_THT', 'R_Axial_DIN0204_L3.6mm_D1.6mm_P5.08mm_Horizontal')}
# PCB에서 옮긴 부품: ref → (dx, dy, 돌림). 만능기판 자리(targets)를 패드 중심 둘레로 돌림°(KiCad 앞면 보기 반시계)만큼 돌리고
# (dx, dy) mm 민다. 고정(외부 전선 패드·D1·R3)은 옮기지 않는다. 이유는 KiCad 발자국 마당(courtyard)·금지 영역·실크
MOVE = {
    # 아랫면: 2.54 간격으로 쌓던 DIN0207(마당 3.0)이 안 들어가 R2는 R3 마당과 J_CONTACT·J_S1NO 구멍 사이, R1은 D1 아래 줄로
    'R2': (-0.40, 0.50, 0), 'R8': (0, 1.05, 0), 'C1': (-0.46, -0.36, 0), 'R1': (7.19, 3.91, 0),
    'R11': (-10.51, -1.80, 0), 'R14': (-2.53, -2.65, 90), 'Q3': (1.10, 0, 0),     # R1에 밀림
    'C3B': (0, -0.45, 0), 'D3': (0.25, 0, 0),                                      # 마당 겹침
    'D2B': (0.37, -0.29, 0),                  # D2 마당·뚜껑 기둥 금지 영역 사이, 패드 A가 D2 패드 A 바로 위
    'R10': (13.57, -7.21, 90),                # 자리를 D2B에 내줌. D2 둘레에 빈자리가 없어 Q3 옆(D1과 Q1 사이, Q3_B 쪽)에 세로로
    'D2': (0.24, 0.02, 0),                    # 패드 2(Ø2.2)가 윗면 트레이 벽, 마당이 아랫면 기둥 금지 영역에 걸림
    'C3': (0, -0.08, 0),                      # D2를 J_BTN에서 띄운 만큼 뒤로(C3B·D2B도 같은 몫, 마당 겹침)
    # 윗면: 금지 영역·구멍이 마당 안·판 가장자리
    'C2': (-5.67, -2.78, 270), 'D6': (1.44, 0.96, 90), 'R12': (0.98, 0.09, 90), 'R15': (1.13, 0.43, 0),
    'Q4': (-0.11, -2.70, 0), 'D5': (0, 1.82, 0), 'D4': (-0.42, -0.61, 0), 'R9': (0, 0.25, 0),
    'R13': (0.30, 0.50, 0),                   # +x: R12–R13 사이 윗면 통로에 배선 세 가닥(DOCK5V·HOLD_ISO·Q3_B, 칩 패드 사이 금지)
    'C4': (-0.92, -1.29, 270),                # 세로로 세워 충전 모듈 구역(높이 1.5) 밖, 앞 가장자리 0.3 안쪽
    # 위 값 가운데 다른 부품·다른 넷 패드와 가장자리 0.5 mm(손납땜 다리 방지)로 더 민 몫: R2 +x 0.90(J_S1NO), C1 +y 0.30(J_IR),
    # R10 +x 0.25(D1 패드 1), D2 −y 0.08(J_BTN), R15 −y 0.04(J_HOLD·J_DOCK), Q4 +y 0.05(R8 패드 2), R13 +y 0.30(R1 패드 1),
    # C4 +x 0.20(J_OUTP)
}
# 패드 번호 순서(핀 이름). 다이오드·LED 패드 1 = K, TO-92 패드 1·2·3 = E·B·C, SOT는 perfboard 핀 순서(1·2·3).
# 저항·콘덴서 패드 1·2 = 회로 원본의 '1'·'2'라서 perfboard가 두 핀을 거꾸로 부른 부품(R3·R5·R11)은 _part에서 뒤집는다
_PAD_ORDER = {'SOD123': 'KA', 'SOD123W': 'KA', 'DO-41': 'KA', 'LED3': 'KA', 'TO92-FLAT': 'EBC'}
_CIRCUIT_NET = {'V5_A1': 'V_A1', 'V3': '3V3'}     # perfboard 넷 이름 → 회로 원본 넷 이름


def to_kicad(x, y):
    """큐브 좌표 (X, Y) → KiCad 좌표."""
    return x - _P.a2_x0, _P.a2_y1 - y


def rect_to_kicad(r):
    """perf mm 사각형 (x0, y0, x1, y1) → KiCad [min x, min y, max x, max y]."""
    return pcbspec.rect_to_kicad(ROWS, r)


_r = pcbspec._r


def _fp(p):
    if p.pkg == '0805':
        return _C0805 if p.ref[0] == 'C' else _R0805
    return _FP_REF.get(p.ref) or _FP[p.pkg]


def _part(p, net_of):
    order = list(_PAD_ORDER.get(p.pkg) or p.pins)
    cp = cd.C.parts[SPARE[p.ref][1] if p.ref in SPARE else p.ref]
    if cp['kind'] in ('R', 'C'):
        nets = [net_of[perf.pin_name(p, n)] for n in order]
        if [_CIRCUIT_NET.get(n, n) for n in nets] != [cp['pins']['1'], cp['pins']['2']]:
            order.reverse()
    pads = {str(i + 1): (n, net_of[perf.pin_name(p, n)]) for i, n in enumerate(order)}
    body = next(r for f, k, r, h in perf.footprints(p) if k == 'body')
    # 눕힌 TO-92는 KiCad 발자국이 세운 모양이라 몸체 자리가 다르다: 만능기판 몸체 사각형을 보드의 마당·몸체 그림으로 넘긴다
    flat = _r(*rect_to_kicad(body)) if p.pkg == 'TO92-FLAT' else None
    return pcbspec.part(p, ROWS, pads, *_fp(p), nc=p.ref in SPARE, move=list(MOVE.get(p.ref, (0, 0, 0))), flat_body=flat,
                        courtyard={'circle': D1_COURTYARD} if p.ref == 'D1' else None)


def spec():
    board = pb.board()
    net_of = {m: n for n, ms in pb.NETS.items() for m in ms}
    net_of.update({f'{r}.{n}': net_of[f'{o}.{n}'] for r, (x, o) in SPARE.items() for n in x.pins})
    parts = [_part(p, net_of) for p in pb.PARTS if p.pkg not in ('WIRE', 'JOINT')] + [_part(x, net_of) for x, _ in SPARE.values()]
    wires = []
    for p in pb.PARTS:
        if p.pkg == 'WIRE':              # 아랫면에서 넣는 스루홀 구멍 1.0·패드 1.8, entry 없음 = 윗면 SMD 패드
            x, y = pcbspec.to_kicad(ROWS, *perf.hole_mm(p.pins['']))
            w, h = SMD_WIRE.get(p.ref, (2.0, 2.0)) if not p.entry else (1.8, 1.8)
            wires.append({'ref': p.ref, 'x': _r(x)[0], 'y': _r(y)[0], 'side': LAYER[p.entry or 'A'],
                          'smd': not p.entry, 'net': net_of[p.ref], 'w': w, 'h': h, 'drill': 1.0 if p.entry else None})
    mm = lambda c0, r0, c1, r1: rect_to_kicad((c0 * perf.PITCH, r0 * perf.PITCH, c1 * perf.PITCH, r1 * perf.PITCH))
    keepouts = [{'layer': LAYER[f], 'rect': _r(*mm(c0, r0, c1, r1)), 'why': why, 'kind': 'copper'}
                for f, c0, r0, c1, r1, why in board.keepout]
    x0, yf = to_kicad(_P.a2_x0, _P.a2_y0)      # 앞(큐브 Y 작은 쪽)이 KiCad y 큰 쪽
    x1, yb = to_kicad(_P.a2_x1, _P.a2_y1)
    keepouts.append({'layer': 'B', 'rect': _r(x0, yb, x1, yb + REAR_STRIP), 'why': '뒤 끝 띠(R3 말고 부품 몸체 금지)', 'kind': 'body',
                     'allow': ['R3']})
    ch = _P.A2_CHAMFER
    outline = [[x0, yb], [x1, yb], [x1, yf - ch], [x1 - ch, yf], [x0 + ch, yf], [x0, yf - ch]]
    return {
        'name': 'a2', 'zip': 'CUBE_A2_R1_gerbers.zip',
        'outline': [_r(*v) for v in outline], 'parts': parts, 'wires': wires, 'keepouts': keepouts,
        'zones': [{'layer': LAYER[f], 'rect': _r(*mm(c0, r0, c1, r1)), 'max_h': h} for f, c0, r0, c1, r1, h, _ in board.zones],
        'rules': pcbspec.rules(WIDE), 'net_class_wide': WIDE, 'texts': TEXTS, 'fixed': FIXED,
    }


def write_spec(path=OUT):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec(), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
