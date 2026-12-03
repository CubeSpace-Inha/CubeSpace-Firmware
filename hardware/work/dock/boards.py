"""도크 만능기판: 칸마다 포고 띠 1장(6장), 입력 기판 1장. 재료는 VLT-PCB008 남은 조각.
포고 띠 좌표: 열 c는 도크 x(칸 중심 cx 기준 c − 4), 행 r은 도크 y(칸 중심 cy − 12.5가 3행, 0행이 앞벽 쪽).
면 A = 윗면(바닥판 밑면에 밀착, 포고 핀 어깨만), 면 B = 아랫면(납땜·전선·PTC 다리). 납땜은 모두 아랫면에서만.
입력 기판: 면 A = 윗면(모선·굵은 선을 얹어 납땜), 면 B = 아랫면."""
from work.boards import perf
from work.boards.perf import Part, Wire, Board

PITCH = perf.PITCH


def W(net, path, face, kind):
    return Wire(net, path, face, kind)


def lap(ref, hole, face, note=''):
    """선·부품 다리를 구멍에 넣지 않고 패드 위에 얹어 납땜하는 자리."""
    return Part(ref, '전선', 'WIRE', face, {'': hole}, entry='', note=note)


def leg(ref, hole, note=''):
    """기판 밖 부품(470 µF)의 다리를 윗면에서 넣어 아랫면에서 납땜."""
    return Part(ref, '다리', 'WIRE', 'B', {'': hole}, entry='A', note=note)


def joint(ref, net, hole, face):
    return Part(ref, '모선', 'JOINT', face, {'': hole}, note=net)


# ============================================================ 포고 띠 9 × 5 (22.9 × 12.7, 칸 6장)
POGO_ORIGIN = (-10.16, -20.12)          # 구멍 (0,0)의 칸 중심 기준 좌표(x, y). 3행 = cy − 12.5, 1·7열 = cx ∓ 7.62
FLANGE = 1.829 / 2 / PITCH             # Mill-Max 0906 어깨 Ø1.829
POGO_PARTS = [
    Part('P+', '0906-1-15-20-75-14-11-0', 'MODULE', 'A', {'': (1, 3)}, h=4.5,
         box=(1 - FLANGE, 3 - FLANGE, 1 + FLANGE, 3 + FLANGE), note='큐브 P1(+)에 닿는 핀'),
    Part('P-', '0906-1-15-20-75-14-11-0', 'MODULE', 'A', {'': (7, 3)}, h=4.5,
         box=(7 - FLANGE, 3 - FLANGE, 7 + FLANGE, 3 + FLANGE), note='큐브 P2(GND)에 닿는 핀'),
    lap('J_BP', (0, 3), 'B', '버스 + AWG22(피복 3~4 벗긴 자리)'),
    lap('J_PTC1', (0, 4), 'B', 'RXEF050 다리 1(눕혀 얹음)'),
    lap('J_PTC2', (2, 4), 'B', 'RXEF050 다리 2'),
    lap('J_BN', (8, 3), 'B', '버스 − AWG22'),
]
POGO_NETS = {'BUS5V': {'J_BP', 'J_PTC1'}, 'POGO+': {'J_PTC2', 'P+'}, 'GND': {'J_BN', 'P-'}}
POGO_WIRES = [W('BUS5V', ((0, 3), (0, 4)), 'B', 'bridge'),
              W('POGO+', ((2, 4), (1, 3)), 'B', 'bare'),
              W('GND', ((8, 3), (7, 3)), 'B', 'bridge')]
SCREWS = frozenset({(1, 0), (7, 0)})   # M2x5 둥근머리 탭핑, 구멍을 Ø2.2로 넓힘(포켓 안쪽 면에서 2.3 밖, 벽 아래)


def pogo_board():
    head = 3.8 / 2 / PITCH              # 나사 머리 Ø3.8(아랫면) 자리는 비움
    keep = [('B', c - head, r - head, c + head, r + head, '나사 머리') for c, r in sorted(SCREWS)]
    return Board('도크 포고 띠', 9, 5, POGO_PARTS, POGO_NETS, POGO_WIRES, limits={'A': 4.6, 'B': 8.0},
                 removed=SCREWS, keepout=keep, flip='r', face_names={'A': '윗면(바닥판에 밀착)', 'B': '아랫면(납땜)'})


# ============================================================ 입력 기판 6 × 3 (15.2 × 7.6)
IN_PARTS = [lap('J_DC+', (0, 0), 'A', '어댑터 + 16 AWG'), lap('J_BUS+', (5, 0), 'A', '버스 + AWG22'),
            leg('J_CD+', (3, 0), 'C-D 470 µF + 다리'),
            lap('J_DC-', (0, 2), 'A', '어댑터 − 16 AWG'), lap('J_BUS-', (5, 2), 'A', '버스 − AWG22'),
            leg('J_CD-', (3, 2), 'C-D − 다리')]
# C-D 다리 구멍 (3,0)·(3,2)도 모선이 지나며 납으로 잇는 자리라 접합점을 둔다(전선표에서 두 줄 모두 모선).
IN_PARTS += [joint(f'B+{c}', 'BUS5V', (c, 0), 'A') for c in (1, 2, 3, 4)] + [joint(f'B-{c}', 'GND', (c, 2), 'A') for c in (1, 2, 3, 4)]
IN_NETS = {'BUS5V': {'J_DC+', 'J_BUS+', 'J_CD+'}, 'GND': {'J_DC-', 'J_BUS-', 'J_CD-'}}
for _p in IN_PARTS:
    if _p.pkg == 'JOINT':
        IN_NETS[_p.note].add(_p.ref)
IN_WIRES = [W('BUS5V', ((c, 0), (c + 1, 0)), 'A', 'bridge') for c in range(5)] + \
           [W('GND', ((c, 2), (c + 1, 2)), 'A', 'bridge') for c in range(5)]


def input_board():
    return Board('도크 입력 기판', 6, 3, IN_PARTS, IN_NETS, IN_WIRES, limits={'A': 8.0, 'B': 8.0}, flip='r',
                 face_names={'A': '윗면(모선)', 'B': '아랫면'})


BOARDS = {'dock-pogo': (pogo_board, POGO_ORIGIN), 'dock-input': (input_board, (0.0, 0.0))}
