"""CB-35 Rev E 치수의 단일 출처. 단위 mm.
원점: 큐브 바깥 앞-왼쪽 모서리의 패드 조작면. X 오른쪽, Y 뒤, Z 위.
값을 바꾼 뒤에는 work/build_cube_design.py를 다시 실행한다."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class P:
    L: float = 35.0            # 한 변. 40으로 바꿔도 모든 검사가 통과해야 한다
    WALL: float = 1.5
    R_OUT: float = 3.0
    SKID: float = 0.4          # 미끄럼 패드 두께
    FLOOR: float = 1.5         # 바닥 뚜껑 판 두께
    TOP: float = 1.5           # 상판 두께(안에 창 단차 포함)
    LIP_T: float = 0.7         # 창 위에 남는 테두리 두께
    WIN: float = 26.0          # 상면 창 한 변
    WIN_OPEN: float = 24.0     # 보이는 개구
    WIN_T: float = 0.8
    WIN_CHAMFER: float = 1.0
    LOWER_GAP: float = 5.7     # 바닥 안쪽 면에서 A2 아랫면까지
    A2_W: float = 30.48        # 12홀
    A2_D: float = 22.86        # 9홀
    A2_T: float = 1.6
    A2_COLS: int = 12
    A2_ROWS: int = 9
    A2_CHAMFER: float = 5.0    # 앞쪽 모서리 2곳
    PITCH: float = 2.54
    CHG_W: float = 26.0        # TP4056 모듈(USB-C 제거)
    CHG_D: float = 17.0
    CHG_H: float = 3.6         # 기판 1.2 + SOP-8 1.5 + 폼테이프 0.5 + 여유
    BAT_W: float = 25.0
    BAT_D: float = 30.0
    BAT_T: float = 6.0
    TRAY_FLOOR: float = 0.5
    TRAY_GAP: float = 0.3      # 트레이와 안쪽 벽 사이
    TRAY_WALL: float = 2.6
    TRAY_CHAMFER: float = 6.0
    GAP: float = 1.0           # 배터리 위 배선 간격(여유 제외)
    A1: float = 25.0
    A1_H: float = 9.5          # 가정. 시험 C1에서 실측
    LED_PITCH: float = 3.0     # 가정. 시험 C1에서 실측
    BAFFLE_H: float = 2.5
    BOSS_R: float = 1.8        # M2 셀프태핑 보스 Ø3.6
    BOSS_PILOT: float = 1.6
    BOSS_INSET: float = 0.4    # 보스를 모서리 쪽으로 들인 양. 0이면 보스 끝(5.1)이 배터리 옆면(5.0)에 걸린다
    PILLAR_D: float = 2.4      # 뚜껑에서 A2를 받치는 기둥
    D1_LEN: float = 5.3        # 3 mm LED 몸체(플랜지 포함)
    D1_RECESS: float = 1.0     # LED 끝이 바닥면보다 들어간 깊이
    IR_HOLE: float = 3.4
    S1_W: float = 12.8         # D2F-01FL 몸체
    S1_D: float = 5.8
    S1_H: float = 6.5
    # S1 = Omron D2F-01FL-D(힌지 레버, 소형 납땜 단자). 데이터시트 en-d2f: 레버 A점 OF 최대 0.25 N,
    # OP 6.8±1.5·FP 최대 10(장착 구멍 중심 기준, 레버 쪽 몸체 면은 구멍 중심에서 5.0), MD 최대 0.5, OT 최소 0.55.
    # A점은 왼쪽 장착 구멍(몸체 끝에서 3.15)에서 10.8. 레버 쪽 면이 아래(뚜껑 쪽), 단자가 위.
    S1_FACE: float = 2.6       # 뚜껑 안쪽 면에서 S1 레버 쪽 몸체 면까지. 단자·납땜이 트레이 바닥 아래에 들어가는 최대값
    S1_TERM: float = 0.9       # 소형 납땜 단자가 몸체 위로 나온 길이(2.4 - 1.5)
    S1_SOLDER: float = 0.5     # 가정. 단자 구멍에 전선을 납땜한 뒤 더 올라오는 높이
    S1_A: float = 3.15 + 10.8  # 몸체 -X 끝에서 레버 A점까지. 지렛목은 -X 쪽
    PLUNGER_D: float = 2.4     # 뚜껑 바닥 구멍
    PLG_D: float = 2.0         # 플런저 축
    PLG_FLANGE_D: float = 3.8  # 빠짐 방지 플랜지. 뚜껑 홈에 놓인다
    PLG_FLANGE_T: float = 0.4
    PLG_OUT: float = 0.9       # 들었을 때 패드 면(Z 0) 아래로 나오는 길이 = 놓을 때 레버를 밀어 올리는 양
    POCKET_FLOOR: float = 0.4  # 레버·플랜지 홈 아래에 남기는 뚜껑 두께
    CONTACT_Y: float = 5.0
    CONTACT_X: float = 10.0    # P1. P2는 L - CONTACT_X
    SKID_PAD: float = 5.0      # 미끄럼 패드 한 변
    BTN_D: float = 14.0        # 오른쪽 벽(+X) 원형 버튼 지름
    BTN_SLIT: float = 0.5      # 벽에서 버튼을 오려 내는 틈
    BTN_HINGE: float = 5.0     # 버튼 아래쪽에 남기는 경첩 폭
    BTN_NUB_D: float = 2.0     # 버튼 안쪽 돌기
    BTN_NUB_GAP: float = 0.15  # 돌기 끝과 SW2 사이. 시험 C10에서 조정
    SW2_H: float = 2.0         # 택트 스위치 3×4×2.0. 누르는 방향(X) 높이. 2.5면 트레이 밖으로 나와 못 넣는다
    SW2_Y: float = 4.0
    SW2_Z: float = 3.0
    SW2_BACK: float = 0.6      # 주머니 뒤에 남기는 트레이 벽

    @property
    def c(self): return self.L / 2
    @property
    def inner(self): return self.L - 2 * self.WALL
    # 아래에서 위로
    @property
    def z_floor(self): return self.SKID + self.FLOOR
    @property
    def z_a2(self): return self.z_floor + self.LOWER_GAP
    @property
    def z_a2_top(self): return self.z_a2 + self.A2_T
    @property
    def z_bat0(self): return self.z_a2_top + self.CHG_H          # 트레이 바닥 아랫면
    @property
    def z_bat1(self): return self.z_bat0 + self.TRAY_FLOOR + self.BAT_T
    # 위에서 아래로
    @property
    def z_win1(self): return self.L - self.LIP_T
    @property
    def z_win0(self): return self.L - self.TOP
    @property
    def z_a1_top(self): return self.z_win0 - self.BAFFLE_H
    @property
    def z_a1_0(self): return self.z_a1_top - self.A1_H
    @property
    def slack(self): return self.z_a1_0 - self.z_bat1 - self.GAP
    # A2: 5행과 5.5열이 큐브 중심에 오도록 놓는다
    @property
    def a2_x0(self): return self.c - self.A2_W / 2
    @property
    def a2_x1(self): return self.c + self.A2_W / 2
    @property
    def a2_y0(self): return self.c - (self.PITCH / 2 + 5 * self.PITCH)
    @property
    def a2_y1(self): return self.a2_y0 + self.A2_D
    def hole(self, col, row):
        return (self.a2_x0 + self.PITCH / 2 + col * self.PITCH,
                self.a2_y0 + self.PITCH / 2 + row * self.PITCH)
    @property
    def z_d1_tip(self): return self.SKID + self.D1_RECESS
    @property
    def s1_box(self):
        y0 = self.a2_y1 + 0.4
        z0 = self.z_floor + self.S1_FACE
        return (self.c - self.S1_W / 2, y0, z0, self.c + self.S1_W / 2, y0 + self.S1_D, z0 + self.S1_H)
    @property
    def plunger_xy(self):
        x0, y0, _, x1, y1, _ = self.s1_box
        return (x0 + self.S1_A, (y0 + y1) / 2)    # 레버 A점(몸체 +X 끝에서 1.15 바깥)
    @property
    def z_pocket(self): return self.SKID + self.POCKET_FLOOR          # 뚜껑 홈 바닥 = 플랜지 아랫면
    @property
    def plg_stem(self):
        """플랜지 위 윗대의 출력 길이(최대). 눌렸을 때 윗대 끝이 S1 면에서 0.5 아래에 멈춘다. C5에서 잘라 맞춘다."""
        return self.s1_box[2] - (self.z_pocket + self.PLG_FLANGE_T) - self.PLG_OUT - 0.5
    @property
    def lever_rest_range(self):
        """들었을 때 A점 레버가 S1 면에서 떨어진 거리(윗대를 다 자른 경우, 자르지 않은 경우)."""
        top0 = self.z_pocket + self.PLG_FLANGE_T
        return (self.s1_box[2] - top0, self.s1_box[2] - top0 - self.plg_stem)
    @property
    def boss_xy(self):
        o = self.WALL + self.BOSS_R - self.BOSS_INSET
        return [(o, o), (self.L - o, o), (o, self.L - o), (self.L - o, self.L - o)]
    @property
    def boss_reach(self):
        """안쪽 모서리에서 대각선 방향으로 보스가 차지하는 x+y 값."""
        return 2 * (self.BOSS_R - self.BOSS_INSET) + self.BOSS_R * math.sqrt(2)
    @property
    def pillar_xy(self):
        return [self.hole(c_, r_) for c_ in (0, self.A2_COLS - 1) for r_ in (2, 7)]
    @property
    def contacts(self): return [(self.CONTACT_X, self.CONTACT_Y), (self.L - self.CONTACT_X, self.CONTACT_Y)]
    @property
    def skid_xy(self):
        """미끄럼 패드 중심. 앞쪽 둘은 (8,8)이면 접점 접시 자리(Ø4)와 겹쳐서 Y를 10.5로, 뒤쪽 둘은 플런저 구멍을 피해 L-10.5로 뒀다."""
        return [(8.0, 10.5), (self.L - 8.0, 10.5), (8.0, self.L - 10.5), (self.L - 8.0, self.L - 10.5)]
    @property
    def btn_z(self): return (self.z_a2_top + self.z_a1_0) / 2    # 트레이 옆벽 높이의 가운데
    @property
    def tray_x1(self): return self.L - self.WALL - self.TRAY_GAP  # 트레이 오른쪽 바깥면
    @property
    def sw2_box(self):
        x0 = self.tray_x1 - (self.TRAY_WALL - self.SW2_BACK)      # 주머니 바닥
        return (x0, self.c - self.SW2_Y / 2, self.btn_z - self.SW2_Z / 2,
                x0 + self.SW2_H, self.c + self.SW2_Y / 2, self.btn_z + self.SW2_Z / 2)
    @property
    def btn_nub_h(self): return (self.L - self.WALL) - self.sw2_box[3] - self.BTN_NUB_GAP

    def check(self):
        d = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])
        x0, y0, z0, x1, y1, z1 = self.s1_box
        return {
            '높이 여유': self.slack,
            'D1 길이 여유': (self.z_a2 - self.z_d1_tip) - self.D1_LEN,
            'A2-옆벽': self.a2_x0 - self.WALL - 0.3,
            'A2-앞벽(배선 통로 2.0)': self.a2_y0 - self.WALL - 2.0,
            'S1-A2': y0 - self.a2_y1 - 0.3,
            'S1-뒷벽': (self.L - self.WALL) - y1 - 0.3,
            'S1 단자·납땜-트레이 바닥': self.z_bat0 - (z1 + self.S1_TERM + self.S1_SOLDER) - 0.3,
            # 공칭 OP(면에서 1.8)인 S1을 들었을 때 끊기게(1.8 + MD 0-0.5 + 0.2) 윗대를 맞출 수 있는지
            'S1 공칭 OP 조정 범위': min(self.lever_rest_range[0] - 2.5, 2.0 - self.lever_rest_range[1]),
            '플런저 홈-S1 받침 레일': ((y1 - y0) / 2 - 0.7) - (self.PLG_FLANGE_D / 2 + 0.2),
            '플런저-미끄럼 패드': min(max(abs(self.plunger_xy[0] - s[0]), abs(self.plunger_xy[1] - s[1])) for s in self.skid_xy) - self.SKID_PAD / 2 - self.PLUNGER_D / 2,
            '플런저 홈-안쪽 벽': (self.L - self.WALL) - (self.plunger_xy[0] + self.PLG_FLANGE_D / 2 + 0.2),
            '충전 모듈-트레이 벽': (self.c - self.CHG_W / 2) - (self.WALL + self.TRAY_GAP + self.TRAY_WALL),
            '배터리-트레이 벽': (self.c - self.BAT_W / 2) - (self.WALL + self.TRAY_GAP + self.TRAY_WALL),
            '접점 나사-뚜껑 나사': min(d(p_, b) for p_ in self.contacts for b in self.boss_xy) - (2.0 + 2.1),
            '플런저-기둥': min(d(self.plunger_xy, q) for q in self.pillar_xy) - (self.PLUNGER_D + self.PILLAR_D) / 2 - 0.5,
            '미끄럼 패드-접점 접시 자리': min(math.hypot(max(abs(q[0] - s[0]) - self.SKID_PAD / 2, 0), max(abs(q[1] - s[1]) - self.SKID_PAD / 2, 0))
                                  for q in self.contacts for s in self.skid_xy) - 2.0 - 0.5,
            'IR 구멍-접점 나사': min(d((self.c, self.c), p_) for p_ in self.contacts) - (self.IR_HOLE / 2 + 2.0),
            'SW2가 트레이 면 안쪽': self.tray_x1 - self.sw2_box[3],
            'SW2 주머니 뒤 벽 0.6': (self.sw2_box[0] - (self.tray_x1 - self.TRAY_WALL)) - 0.6,
            '버튼 돌기 높이 0.1 이상': self.btn_nub_h - 0.1,
            '버튼 아래-보스': (self.btn_z - self.BTN_D / 2) - self.z_a2 - 0.3,
            '버튼 위-창 단차': self.z_win0 - (self.btn_z + self.BTN_D / 2) - 0.3,
            'SW2 주머니-트레이 다리 끝': (self.sw2_box[2] - 0.2) - self.z_a2_top,
        }
