"""A2 만능기판(12×9홀)의 부품 배치·넷·배선. 열 c는 왼→오 0~11(큐브 X), 행 r은 앞→뒤 0~8(큐브 Y).
면 A = 윗면(충전 모듈 쪽), 면 B = 아랫면(뚜껑 쪽). 스루홀 부품은 몸체를 아랫면에 놓고 윗면에서 납땜한다.
SMD는 이웃한 두 패드 사이에 놓는다. SOT-23은 위에서 볼 때 1·2·3번이 반시계 순서라 놓는 면에 따라 3번 다리 쪽이 정해진다
(work/boards/perf.py sot_geometry). 3번 다리는 옆 줄 두 패드의 한가운데에 오므로, 반대쪽 패드는 같은 넷이거나 빈 패드로 둔다.
배치·전선은 work/boards/perf.check로 검사한다(부품 실물 치수, SOT 방향, 전선 간격·교차, 연결)."""
from pathlib import Path
import csv
from .params import P
from work.boards import perf
from work.boards.perf import Part, Wire, Board

REMOVED = {(0, 0), (1, 0), (0, 1), (10, 0), (11, 0), (11, 1)}   # 앞 모서리 깎기
RESERVED = {(0, 2), (0, 7), (11, 2), (11, 7)}                    # 뚜껑 기둥이 받치는 자리
FREE_OK = {(8, 3), (3, 3)}       # Q3·Q4 3번 다리 반대쪽 패드. 아무것도 잇지 않는다
# 배터리 트레이 옆벽이 0열·11열 윗면에 얹혀 A2를 누른다(기둥이 아래에서 받침). 벽 안쪽 면은 ME-1a(TRAY_WALL 3.4,
# TRAY_GAP 0.2)에서 열 0.62·10.38. 그 바깥 윗면은 평평해야 해서 부품·전선·윗면 납땜·관통 다리를 두지 않는다.
TRAY_WALLS = [('A', -0.5, -0.5, 0.62, 8.5, '트레이 벽'), ('A', 10.38, -0.5, 11.5, 8.5, '트레이 벽')]


def _p(ref, value, pkg, face, h=None, box=None, **pins):
    return Part(ref, value, pkg, face, {k: v for k, v in pins.items()}, h=h, box=box)


def _j(ref, hole, entry='B'):
    """외부 전선 자리. entry 'B'면 아랫면에서 넣어 윗면에서 납땜, ''면 윗면 패드에 얹어 납땜."""
    return Part(ref, '전선', 'WIRE', 'A', {'': hole}, entry=entry)


A, B = 'A', 'B'
PARTS = [
    # 아랫면 스루홀(몸체 아랫면, 윗면에서 납땜)
    _p('D2', '1N5819', 'DO-41', B, A=(1, 1), K=(4, 1)),
    _p('R4', '200k', 'R-SMALL', B, **{'1': (6, 2), '2': (9, 2)}),        # 1/3 분압 위
    _p('R5', '100k', 'R-SMALL', B, **{'1': (10, 4), '2': (10, 2)}),      # 1/3 분압 아래, 세로 2피치
    _p('R1', '47', 'R-1/4W', B, **{'1': (1, 5), '2': (4, 5)}),
    _p('D1', 'TSAL4400', 'LED3', B, A=(5, 5), K=(6, 5)),                 # 큐브 바닥 정중앙, 아래로
    _p('Q1', '2N3904', 'TO92-FLAT', B, box=(7.6, 4.6, 10.4, 7.4), C=(8, 5), B=(8, 6), E=(8, 7)),
    _p('R8', '10k', 'R-1/4W', B, **{'1': (1, 6), '2': (4, 6)}),
    _p('R2', '1k', 'R-1/4W', B, **{'1': (4, 7), '2': (7, 7)}),
    _p('R3', '100k', 'R-1/4W', B, **{'1': (4, 8), '2': (7, 8)}),
    # 전원 문: Q2는 아랫면이라 3번(D)이 7열 쪽. (7,0)도 V5_A1이라 3번이 두 패드 어느 쪽에 붙어도 된다
    _p('Q2', 'AO3401A', 'SOT23-AO', B, G=(6, 0), S=(6, 1), D=(7, 1)),
    _p('R9', '100k', '0805', A, **{'1': (6, 1), '2': (6, 0)}),
    _p('D3', '1N4148W', 'SOD123', B, A=(5, 0), K=(5, 1)),
    _p('D5', '1N4148W', 'SOD123', A, A=(5, 2), K=(5, 1)),
    _p('C4', '100u', '1210', A, **{'1': (7, 0), '2': (8, 0)}),           # 충전 모듈 앞(높이 한도 3.0)
    # 전원 유지: Q3 아랫면, 3번(C)은 (7,3). 반대쪽 (8,3)은 빈 패드
    _p('Q3', 'MMBT3904', 'SOT23-ON', B, B=(7, 4), E=(8, 4), C=(7, 3)),
    _p('D4', '1N4148W', 'SOD123', A, A=(8, 4), K=(7, 4)),
    _p('R11', '100k', '0805', B, **{'1': (6, 3), '2': (6, 4)}),
    _p('R10', '10k', '0805', B, **{'1': (1, 2), '2': (2, 2)}),
    _p('R12', '100k', '0805', A, **{'1': (3, 2), '2': (2, 2)}),
    _p('C3', '10u', '0805', B, h=1.35, **{'1': (4, 2), '2': (3, 2)}),
    _p('D6', '1N4148W', 'SOD123', A, A=(1, 3), K=(1, 2)),
    # 도크 감지: Q4 윗면, 3번(C)은 (3,4). 반대쪽 (3,3)은 빈 패드
    _p('Q4', 'MMBT3904', 'SOT23-ON', A, B=(4, 3), E=(4, 4), C=(3, 4)),
    _p('R13', '47k', '0805', A, **{'1': (4, 2), '2': (4, 3)}),
    _p('R14', '100k', '0805', B, **{'1': (4, 3), '2': (4, 4)}),
    _p('R15', '10k', '0805', A, **{'1': (1, 4), '2': (2, 4)}),
    # 분압·접촉 필터
    _p('C2', '100n', '0805', A, h=0.95, **{'1': (10, 2), '2': (10, 1)}),
    _p('C1', '10n', '0805', B, h=0.75, **{'1': (3, 7), '2': (2, 7)}),
    # 외부 전선 자리. 충전 모듈 4선은 윗면 패드에 얹는다
    _j('J_P1', (2, 0)), _j('J_INP', (3, 0), ''), _j('J_BTN', (4, 0)), _j('J_BTNN', (5, 2)),
    _j('J_OUTP', (6, 1), ''), _j('J_P2', (8, 0)), _j('J_OUTN', (9, 0), ''), _j('J_INN', (9, 1), ''),
    _j('J_5V', (8, 1)), _j('J_GND', (10, 1)), _j('J_HOLD', (1, 3)), _j('J_DOCK', (2, 3)),
    _j('J_VBAT', (9, 3)), _j('J_BTNGND', (9, 4)), _j('J_3V3', (1, 4)), _j('J_CONTACT', (5, 6)),
    _j('J_S1NO', (6, 6)), _j('J_IR', (3, 8)), _j('J_S1COM', (9, 8)),
    Part('V_GATE', '접합점', 'JOINT', A, {'': (7, 2)}),
]

NETS = {
    'DOCK_RAW': {'J_P1', 'D2.A'},
    'DOCK5V': {'D2.K', 'J_INP', 'R13.1', 'C3.1'},
    'DOCK_N': {'Q4.C', 'R15.2', 'J_DOCK'},
    'Q4_B': {'Q4.B', 'R13.2', 'R14.1'},
    'GND': {'J_P2', 'J_INN', 'J_OUTN', 'J_GND', 'J_S1COM', 'Q1.E', 'R3.1', 'R5.1', 'C1.2', 'C2.2',
            'Q3.E', 'R11.1', 'D4.A', 'J_BTNGND', 'Q4.E', 'R14.2', 'C4.2'},
    'VBAT': {'J_OUTP', 'Q2.S', 'R9.1'},
    'V5_A1': {'Q2.D', 'J_5V', 'R4.1', 'C4.1'},
    'VBAT_ADC': {'R4.2', 'R5.2', 'C2.1', 'J_VBAT'},
    'V3': {'J_3V3', 'R1.1', 'R8.1', 'R15.1'},
    'IR_A': {'R1.2', 'D1.A'},
    'IR_K': {'D1.K', 'Q1.C'},
    'IR_GATE': {'J_IR', 'R2.1'},
    'IR_B': {'R2.2', 'R3.2', 'Q1.B'},
    'CONTACT_N': {'R8.2', 'C1.1', 'J_CONTACT', 'J_S1NO'},
    'PWR_GATE': {'Q2.G', 'R9.2', 'D3.A', 'Q3.C', 'V_GATE'},
    'BTN': {'D3.K', 'D5.K', 'J_BTN'},
    'BTN_N': {'D5.A', 'J_BTNN'},
    'Q3_B': {'Q3.B', 'R10.2', 'R11.2', 'R12.2', 'D4.K'},
    'PWR_HOLD': {'D6.A', 'J_HOLD'},
    'HOLD_ISO': {'D6.K', 'R10.1'},
    'DOCK_PULSE': {'C3.2', 'R12.1'},
}


def W(net, path, kind):
    return Wire(net, path, A, kind)


# 전선은 모두 윗면. 'bridge'·'bare'는 이웃 패드를 잇는 맨선(부품 다리 자투리), 'ins'는 AWG30 피복선.
# 피복선의 x.5 좌표는 구멍 사이 통로에서 꺾는 점이다(납땜하지 않음). work/boards/route.py로 찾았다.
WIRES = [
    W('GND', ((8, 0), (9, 0)), 'bridge'),
    W('GND', ((8, 0), (9, 1)), 'bare'),
    W('GND', ((8, 4), (9, 4)), 'bridge'),
    W('GND', ((8, 7), (9, 8)), 'bare'),
    W('GND', ((9, 0), (10, 1)), 'bare'),
    W('GND', ((9, 4), (10, 4)), 'bridge'),
    W('GND', ((9, 1), (8.5, 1.5), (8.5, 3.5), (8, 4)), 'ins'),
    W('GND', ((8, 4), (8.5, 3.5), (6.5, 3.5), (6, 3)), 'ins'),
    W('GND', ((6, 3), (5.5, 3), (4.5, 4), (4, 4)), 'ins'),
    W('GND', ((9, 4), (9, 4.5), (8.5, 5), (8.5, 6.5), (8, 7)), 'ins'),
    W('GND', ((4, 4), (3.5, 4.5), (3.5, 5), (2, 6.5), (2, 7)), 'ins'),
    W('GND', ((9, 4), (9, 5), (8.5, 5.5), (7.5, 5.5), (6.5, 6.5), (5.5, 6.5), (4, 8)), 'ins'),
    W('V5_A1', ((6, 2), (7, 1)), 'bare'),
    W('V5_A1', ((7, 0), (7, 1)), 'bridge'),
    W('V5_A1', ((7, 1), (8, 1)), 'bridge'),
    W('CONTACT_N', ((3, 7), (4, 6)), 'bare'),
    W('CONTACT_N', ((4, 6), (5, 6)), 'bridge'),
    W('CONTACT_N', ((5, 6), (6, 6)), 'bridge'),
    W('PWR_GATE', ((5, 0), (6, 0)), 'bridge'),
    W('PWR_GATE', ((7, 2), (7, 3)), 'bridge'),
    W('PWR_GATE', ((7, 2), (6.5, 2.5), (5.5, 2.5), (5.5, 0.5), (5, 0)), 'ins'),
    W('DOCK5V', ((3, 0), (4, 1)), 'bare'),
    W('DOCK5V', ((4, 1), (4, 2)), 'bridge'),
    W('VBAT_ADC', ((9, 2), (9, 3)), 'bridge'),
    W('VBAT_ADC', ((9, 2), (10, 2)), 'bridge'),
    W('V3', ((1, 4), (1, 5)), 'bridge'),
    W('V3', ((1, 5), (1, 6)), 'bridge'),
    W('IR_B', ((7, 7), (7, 8)), 'bridge'),
    W('IR_B', ((7, 7), (8, 6)), 'bare'),
    W('Q3_B', ((6, 4), (7, 4)), 'bridge'),
    W('Q3_B', ((6, 4), (5.5, 4), (4.5, 3), (4.5, 2.5), (2.5, 2.5), (2, 2)), 'ins'),
    W('DOCK_N', ((2, 3), (2, 4)), 'bridge'),
    W('DOCK_N', ((2, 3), (3, 4)), 'bare'),
    W('DOCK_RAW', ((1, 1), (2, 0)), 'bare'),
    W('IR_A', ((4, 5), (5, 5)), 'bridge'),
    W('IR_K', ((6, 5), (6.5, 5), (7, 4.5), (7.5, 4.5), (8, 5)), 'ins'),
    W('IR_GATE', ((3, 8), (4, 7)), 'bare'),
    W('BTN', ((4, 0), (5, 1)), 'bare'),
]


def board():
    """윗면은 충전 모듈(26×17, 앞 끝 Y ≥ 8.6) 아래 1.5, 그 밖은 트레이 바닥까지의 CHG_H에서 전선 몫을 뺀 3.0.
    아랫면은 LOWER_GAP − 0.3. 뚜껑 기둥 자리는 아랫면 금지."""
    u1 = ('A', 0.38, 1.5, 10.6, 8.2, 1.5, '충전 모듈 아래')
    return Board('A2', 12, 9, PARTS, NETS, WIRES, limits={'A': 3.0, 'B': 5.4}, zones=[u1],
                 removed=frozenset(REMOVED), reserved=frozenset(RESERVED), free_ok=frozenset(FREE_OK),
                 keepout=[('B', c - .5, r - .5, c + .5, r + .5, '뚜껑 기둥') for c, r in sorted(RESERVED)] + TRAY_WALLS,
                 flip='c', face_names={'A': '윗면(충전 모듈 쪽, 납땜 면)', 'B': '아랫면(뚜껑 쪽, 스루홀 몸체)'})


_PIN = {perf.pin_name(x, n): h for x in PARTS for n, h in x.pins.items()}


def pin_hole(pin: str):
    return _PIN[pin]


def write_csv(outdir, p: P = P()):
    outdir = Path(outdir)
    face = {'A': '윗면', 'B': '아랫면'}
    with open(outdir / 'A2_실장표.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['부품', '값', '패키지', '면', '핀', '열', '행', 'X(mm)', 'Y(mm)'])
        for x in PARTS:
            for n, (c, r) in x.pins.items():
                hx, hy = p.hole(c, r)
                side = ('전선(아랫면에서 넣음)' if x.entry == 'B' else '전선(윗면에 얹음)') if x.pkg == 'WIRE' else \
                    '접합점' if x.pkg == 'JOINT' else face[x.face]
                w.writerow([x.ref, x.value, x.pkg, side, n, c, r, f'{hx:.2f}', f'{hy:.2f}'])
    kind = {'ins': '피복선', 'bare': '맨선', 'bridge': '맨선(가로·세로 이웃)'}
    with open(outdir / 'A2_배선표.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['넷', '경로(열,행)', '면', '종류', '길이(mm)'])
        for x in WIRES:
            w.writerow([x.net, ' → '.join(f'({c:g},{r:g})' for c, r in x.path), face[x.face], kind[x.kind],
                        f'{perf.wire_length(x):.1f}'])
