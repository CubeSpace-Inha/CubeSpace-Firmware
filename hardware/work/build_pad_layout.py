"""CUBE SPACE 패드 센서·LED 배치도 생성.

실행(프로젝트 루트에서, reportlab이 든 Codex 번들 파이썬 사용):
  ~/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 work/build_pad_layout.py
산출물: output/pad-layout/ (A3 본도면 PDF·PNG·SVG, A4×2 천공 템플릿 PDF, A4 가로 한 장 천공 도면 PDF, DXF, 좌표 CSV)
"""
from pathlib import Path
import csv, math, subprocess
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image
import numpy as np

ROOT = Path.cwd()
OUT = ROOT / 'output/pad-layout'
OUT.mkdir(parents=True, exist_ok=True)
for name, end in [('KR', 'Medium'), ('KRB', 'Bold')]:
    f = next((Path.home() / 'Library/Fonts').glob('*' + end + '.ttf'))
    pdfmetrics.registerFont(TTFont(name, str(f)))
NAVY = '#18374A'; TEAL = '#007D88'; RED = '#BA493B'; GRAY = '#63717B'; BG = '#EEF4F5'
BLUE = '#1F5FA8'; GREEN = '#2E7D32'; AMBER = '#FFE3A1'; PALE = '#B8C4CB'
DATE = '2026-09-29'

# ---------------------------------------------------------------- 배치 (mm, 위에서 본 기준 좌상단 원점)
# 기준: 패드 설계서 Rev B(output/pad-design/CUBE_SPACE_패드_설계서.md 3절). 외함 246 × 179, 판은 3D 프린트 평판 한 장(이음선 없음).
W, H = 234.0, 167.0
HOLE = 2.54                      # 센서 리드 간격
LED_PITCH = 1000 / 120           # LED 가로·세로 간격 8.33 (WS2812B 120 LED/m)
PITCH = 2 * LED_PITCH            # 센서 간격 16.67
S_COLS, S_ROWS = 11, 7           # 센서 열·행 (각 센서는 LED 4개의 정중앙)
LEDS, L_ROWS = 24, 16            # 줄당 LED 수, 스트립 줄 수 (3:2)
GROUP = 4                        # LED 데이터선 1가닥이 맡는 줄 수 (4가닥 × 96개)
STRIP_W, LED_SIZE = 5.0, 2.0     # LED 크기는 실측 필요(T0)
D_SENSOR, D_PILLAR, D_PILLAR_HOLE, D_WIRE = 3.2, 7.0, 3.4, 4.0   # 센서 구멍은 시작값(쿠폰으로 확정)
BODY = 3.0                       # 센서 몸체 Ø3.0 ± 0.2
FLANGE = 4.0                     # 센서 플랜지. 줄 사이 틈보다 커서 판 밑에서 끼운다
RIDGE_W, RIDGE_H = 3.1, 0.5      # 스트립 안내 턱
AREA_W, AREA_H = LEDS * LED_PITCH, L_ROWS * LED_PITCH   # 조작 영역 = LED 칸 전체(3:2)
SHEET_RULER_Y, TMPL_RULER_Y = 8.0, 268.0   # 100 mm 확인 눈금의 페이지 위치(위에서 mm)

sx = [W / 2 + (c - (S_COLS - 1) / 2) * PITCH for c in range(S_COLS)]
sy = [H / 2 + (r - (S_ROWS - 1) / 2) * PITCH for r in range(S_ROWS)]
ly = [H / 2 + (k - (L_ROWS - 1) / 2) * LED_PITCH for k in range(L_ROWS)]
lx = [W / 2 + (i - (LEDS - 1) / 2) * LED_PITCH for i in range(LEDS)]
STRIP_X0, STRIP_X1 = W / 2 - LEDS * LED_PITCH / 2, W / 2 + LEDS * LED_PITCH / 2
EDGE = 4.5
WIRE_GAP = 4.0                   # 스트립 끝에서 배선 구멍 중심까지
mounts = [(x, y) for y in (EDGE, H - EDGE) for x in (EDGE, W / 2, W - EDGE)]   # 상판 받침 기둥 6
wires = [(x, y) for y in ly for x in (STRIP_X0 - WIRE_GAP, STRIP_X1 + WIRE_GAP)]
gaps = [(ly[k] + ly[k + 1]) / 2 for k in range(L_ROWS - 1)]                           # 줄 사이 틈의 중심 y
RIDGE_GAP = 2.6                  # 센서 있는 틈: 안내 턱을 구멍 중심에서 띄우는 거리
# 안내 턱 (y, x0, x1): 센서 없는 틈 8줄은 전체 길이, 센서 있는 틈 7줄은 구멍 사이
ridges = [(y, x0, x1) for y in gaps for x0, x1 in
          (list(zip([x + RIDGE_GAP for x in sx[:-1]], [x - RIDGE_GAP for x in sx[1:]]))
           if min(abs(y - s) for s in sy) < 1e-6 else [(STRIP_X0, STRIP_X1)])]


UP_LINES = (0, 3)                # 실물 배선: 데이터선 0·3은 묶음 끝 줄(L4·L16) 왼쪽으로 들어가 위로 간다


def led_order(k):
    """데이터선 안에서 데이터가 지나가는 순서로 몇 번째 줄인가(0~3)."""
    return GROUP - 1 - k % GROUP if k // GROUP in UP_LINES else k % GROUP


def led_dir(k):
    """데이터가 들어가는 줄은 왼→오, 그 뒤로 지그재그."""
    return 1 if led_order(k) % 2 == 0 else -1


def led_index(k, i):
    """데이터선 안의 체인 번호(0~95). 데이터선 번호는 k // GROUP."""
    return led_order(k) * LEDS + (i if led_dir(k) == 1 else LEDS - 1 - i)


def mux_of(r, c):
    """센서 행마다 먹스 1개(C1~C11 → ch0~10)."""
    return (r, c)


def check_layout():
    dist = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])
    sensors = [(x, y) for y in sy for x in sx]
    checks = {                                            # 이름: (값, 최소)
        '안내 턱-스트립 여유': ((LED_PITCH - STRIP_W) / 2 - RIDGE_W / 2, 0.1),
        '안내 턱-센서 구멍': (RIDGE_GAP - D_SENSOR / 2, 1.0),
        '센서 구멍-보드 끝': (min(sx[0], sy[0]) - D_SENSOR / 2, 1.3),
        '기둥-센서 플랜지': (min(dist(m, s) for m in mounts for s in sensors) - D_PILLAR / 2 - FLANGE / 2, 1.3),
        '기둥-스트립': ((ly[0] - STRIP_W / 2) - (EDGE + D_PILLAR / 2), 1.3),
        '배선 구멍-스트립 끝': (WIRE_GAP - D_WIRE / 2, 1.3),
        '배선 구멍-보드 끝': (STRIP_X0 - WIRE_GAP - D_WIRE / 2, 1.3),
        '배선 구멍끼리': (LED_PITCH - D_WIRE, 1.3),
        '배선 구멍-기둥': (min(dist(w, m) for w in wires for m in mounts) - D_WIRE / 2 - D_PILLAR / 2, 1.3),
    }
    for k, (v, lo) in checks.items():
        print(f'  {k}: {v:.2f} mm (최소 {lo})')
        assert v >= lo, k
    # 센서 구멍-스트립 최악 여유 = (8.333 − W_s)/2 − 실제 구멍 지름/2 − 놀이 ≥ 0.1 (부품 호환성 검증 6.1절 스트립 행, I-22).
    # 놀이 = 스트립이 센서 쪽 턱에 붙을 때 공칭 위치에서 밀리는 거리. 판정은 T0 실측(W_s, 실제 구멍 지름, 쿠폰 턱 폭 중
    # 가장 빡빡한 폭)으로 하므로 여기서는 설계 시작값으로 계산만 한다. 미달이면 세로 줄 간격 확대(6.1절).
    play = (LED_PITCH - RIDGE_W - STRIP_W) / 2
    v = (LED_PITCH - STRIP_W) / 2 - D_SENSOR / 2 - play
    print(f'  센서 구멍-스트립 최악 여유(놀이 포함): {v:.2f} mm (최소 0.1, T0 실측으로 판정{"" if v >= 0.1 else ", 시작값으로는 미달"})')
    # LED 가로 간격 = 세로 간격, 각 센서는 LED 4개의 정중앙(줄 사이 틈 위)
    assert abs((lx[1] - lx[0]) - (ly[1] - ly[0])) < 1e-9
    assert abs(sx[0] - (lx[1] + lx[2]) / 2) < 1e-9 and abs(sy[0] - (ly[1] + ly[2]) / 2) < 1e-9
    assert all(min(abs(y - g) for g in gaps) < 1e-9 for y in sy)
    assert len(ridges) == 8 + 7 * 10 and len(sensors) == 77 and LEDS * L_ROWS == 384 and L_ROWS % GROUP == 0
    assert len({mux_of(r, c) for r in range(S_ROWS) for c in range(S_COLS)}) == 77 and S_COLS <= 16
    assert len(mounts) == 6 and len(wires) == 32


# ---------------------------------------------------------------- 그리기 도구
USED = set()


class View:
    """보드 좌표(mm, 좌상단 원점, Y 아래)를 페이지 좌표로 옮긴다. left/top은 페이지 좌상단 기준 mm."""

    def __init__(self, c, page_h, left=0.0, top=0.0, scale=1.0):
        self.c, self.ph, self.left, self.top, self.s = c, page_h, left, top, scale

    def X(self, x): return (self.left + x * self.s) * mm
    def Y(self, y): return (self.ph - self.top - y * self.s) * mm

    def style(self, col=NAVY, lw=0.6, dash=None, fill=None):
        self.c.setStrokeColor(HexColor(col)); self.c.setLineWidth(lw)
        self.c.setDash(dash or [])
        if fill: self.c.setFillColor(HexColor(fill))

    def line(self, x0, y0, x1, y1, **st):
        self.style(**st); self.c.line(self.X(x0), self.Y(y0), self.X(x1), self.Y(y1))

    def rect(self, x0, y0, x1, y1, fill=None, stroke=True, **st):
        self.style(fill=fill, **st)
        self.c.rect(self.X(x0), self.Y(y1), (x1 - x0) * self.s * mm, (y1 - y0) * self.s * mm,
                    stroke=int(stroke), fill=int(bool(fill)))

    def circle(self, x, y, d, fill=None, **st):
        self.style(fill=fill, **st)
        self.c.circle(self.X(x), self.Y(y), d / 2 * self.s * mm, stroke=1, fill=int(bool(fill)))

    def poly(self, pts, fill):
        self.c.setFillColor(HexColor(fill))
        p = self.c.beginPath(); p.moveTo(self.X(pts[0][0]), self.Y(pts[0][1]))
        for x, y in pts[1:]: p.lineTo(self.X(x), self.Y(y))
        p.close(); self.c.drawPath(p, stroke=0, fill=1)

    def text(self, x, y, s, size=8, col=NAVY, anchor='middle', bold=False, rot=0, vmid=True):
        USED.update(s)
        c = self.c
        c.saveState(); c.setFillColor(HexColor(col)); c.setFont('KRB' if bold else 'KR', size)
        c.translate(self.X(x), self.Y(y)); c.rotate(rot)
        dy = -size * 0.35 if vmid else 0
        {'start': c.drawString, 'middle': c.drawCentredString, 'end': c.drawRightString}[anchor](0, dy, s)
        c.restoreState()

    def clip(self, x0, y0, x1, y1):
        p = self.c.beginPath()
        p.rect(self.X(x0), self.Y(y1), (x1 - x0) * self.s * mm, (y1 - y0) * self.s * mm)
        self.c.clipPath(p, stroke=0, fill=0)


def fmt(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.')


def dim_h(v, x0, x1, y, label, ext_from, size=7.5):
    """가로 치수선. y는 치수선 위치, ext_from은 보조선이 시작하는 보드 쪽 y(모두 보드 좌표)."""
    for x in (x0, x1):
        v.line(x, ext_from, x, y + (1.5 if y > ext_from else -1.5), col=GRAY, lw=0.3)
        v.line(x - 0.9, y + 0.9, x + 0.9, y - 0.9, col=NAVY, lw=0.7)
    v.line(x0, y, x1, y, col=GRAY, lw=0.35)
    v.text((x0 + x1) / 2, y - 1.9, label, size)


def dim_v(v, y0, y1, x, label, ext_from, size=7.5, side=-1):
    for y in (y0, y1):
        v.line(ext_from, y, x + (1.5 if x > ext_from else -1.5), y, col=GRAY, lw=0.3)
        v.line(x - 0.9, y + 0.9, x + 0.9, y - 0.9, col=NAVY, lw=0.7)
    v.line(x, y0, x, y1, col=GRAY, lw=0.35)
    v.text(x + side * 1.9, (y0 + y1) / 2, label, size, rot=90)


def cross(v, x, y, arm, col, lw=0.25):
    v.line(x - arm, y, x + arm, y, col=col, lw=lw)
    v.line(x, y - arm, x, y + arm, col=col, lw=lw)


def draw_board(v, mode):
    """mode: sheet(A3 본도면) / detail(확대) / template(천공 템플릿)."""
    template = mode == 'template'
    v.rect(0, 0, W, H, col=NAVY, lw=0.9)
    for k, y in enumerate(ly):
        v.rect(STRIP_X0, y - STRIP_W / 2, STRIP_X1, y + STRIP_W / 2,
               fill=None if template else BG, col=PALE if template else GRAY, lw=0.4)
        for x in lx:
            h = LED_SIZE / 2
            v.rect(x - h, y - h, x + h, y + h, fill=None if template else AMBER, col=PALE if template else GRAY, lw=0.3)
        d = led_dir(k)                                   # 데이터 방향 화살표
        for i in (7, 15, 23):
            x = lx[i] + LED_PITCH / 2
            v.poly([(x - 1.6 * d, y - 1.5), (x + 1.6 * d, y), (x - 1.6 * d, y + 1.5)], PALE if template else GRAY)
        if mode != 'detail':
            v.text(STRIP_X0 - 12, y, str(led_index(k, 0)), 6.5, col=GRAY)
            v.text(STRIP_X1 + 12, y, str(led_index(k, LEDS - 1)), 6.5, col=GRAY)
    for y, x0, x1 in ridges:                             # 안내 턱
        v.rect(x0, y - RIDGE_W / 2, x1, y + RIDGE_W / 2, fill=None if template else PALE, col=PALE, lw=0.2)
    for y in sy:
        for x in sx:
            if mode == 'detail':
                v.circle(x, y, FLANGE, col=RED, lw=0.3, dash=[1.5, 1.2])
                for yy in (y - HOLE / 2, y + HOLE / 2):
                    v.circle(x, yy, 0.9, fill=NAVY, col=NAVY, lw=0.1)
            v.circle(x, y, D_SENSOR, col=RED, lw=0.7)
            cross(v, x, y, 2.6 if template else 0.5, RED)
    for x, y in mounts:
        v.circle(x, y, D_PILLAR, col=BLUE, lw=0.7); v.circle(x, y, D_PILLAR_HOLE, col=BLUE, lw=0.5); cross(v, x, y, 3.0, BLUE)
    for x, y in wires:
        v.circle(x, y, D_WIRE, col=GREEN, lw=0.7); cross(v, x, y, 2.8 if template else 0.5, GREEN)
    if mode == 'sheet':
        ax, ay = (W - AREA_W) / 2, (H - AREA_H) / 2
        v.rect(ax, ay, ax + AREA_W, ay + AREA_H, col=TEAL, lw=0.8, dash=[6, 2, 1, 2])


def ruler(v, x, y):
    """인쇄 배율 확인용 100 mm 눈금(페이지 좌표)."""
    v.rect(x, y, x + 100, y + 1.2, fill=NAVY, col=NAVY, lw=0.1)
    for i in range(11):
        v.line(x + i * 10, y + 1.2, x + i * 10, y + (4 if i % 5 == 0 else 2.8), col=NAVY, lw=0.4)
    for i in (0, 50, 100):
        v.text(x + i, y + 6, str(i), 6.5)
    v.text(x, y + 10.5, '인쇄 후 자로 재서 100 mm인지 확인 (배율 100 % / 실제 크기)', 7.5, anchor='start')


# ---------------------------------------------------------------- A3 본도면
def build_sheet(path):
    PW, PH = 420.0, 297.0
    c = canvas.Canvas(str(path), pagesize=(PW * mm, PH * mm))
    c.setTitle('CUBE SPACE 패드 센서·LED 배치도')
    pg = View(c, PH)
    pg.text(14, 13, 'CUBE SPACE 패드 센서·LED 배치도', 17, bold=True, anchor='start')
    pg.text(14, 21, f'판 234 × 167 mm(외함 246 × 179, 3D 프린트 한 장) | 위에서 본 부품면 | 원점: 좌상단, X 오른쪽, Y 아래(사용자 쪽) | 단위 mm | '
                    f'척도 1:1 (A3, 배율 100 %) | {DATE} v5 (패드 설계서 Rev B, LED 24 × 16)', 9, col=GRAY, anchor='start')

    v = View(c, PH, left=32, top=52)
    draw_board(v, 'sheet')
    for i, x in enumerate(sx):
        v.text(x, -3.2, f'C{i + 1}', 7, col=RED)
    for r, y in enumerate(sy):
        v.text(W + 7.5, y, f'S{r + 1}', 6, col=RED, anchor='start')
    for k, y in enumerate(ly):
        v.text(W + 1.5, y, f'L{k + 1}', 6, col=GRAY, anchor='start')
    # 위: 센서 열 / 전체 폭
    dim_h(v, 0, sx[0], -10, fmt(sx[0]), -6); dim_h(v, sx[-1], W, -10, fmt(W - sx[-1]), -6)
    dim_h(v, sx[0], sx[-1], -10, f'센서 열 {S_COLS - 1} × {fmt(PITCH)} = {fmt(sx[-1] - sx[0])}', -6)
    dim_h(v, 0, W, -19, '234', 0)
    # 아래: 스트립 길이
    dim_h(v, 0, STRIP_X0, H + 10, fmt(STRIP_X0), H); dim_h(v, STRIP_X1, W, H + 10, fmt(W - STRIP_X1), H)
    dim_h(v, STRIP_X0, STRIP_X1, H + 10, f'스트립 {LEDS} LED × {fmt(LED_PITCH)} = {fmt(STRIP_X1 - STRIP_X0)}', H)
    # 왼쪽: 센서 행 / 전체 높이
    dim_v(v, 0, sy[0], -10, fmt(sy[0]), 0); dim_v(v, sy[-1], H, -10, fmt(H - sy[-1]), 0)
    dim_v(v, sy[0], sy[-1], -10, f'센서 행 {S_ROWS - 1} × {fmt(PITCH)} = {fmt(sy[-1] - sy[0])}', 0)
    dim_v(v, 0, H, -19, '167', 0)
    # 오른쪽: 스트립 줄
    dim_v(v, 0, ly[0], W + 16, fmt(ly[0]), W + 13, side=1); dim_v(v, ly[-1], H, W + 16, fmt(H - ly[-1]), W + 13, side=1)
    dim_v(v, ly[0], ly[-1], W + 16, f'스트립 줄 {L_ROWS - 1} × {fmt(LED_PITCH)} = {fmt(ly[-1] - ly[0])}', W + 13, side=1)

    # 오른쪽 단: 상세도
    DX0, DY0, DX1, DY1, DS = 3.0, 10.0, 43.0, 52.0, 1.5
    left, top = 353.0, 58.0
    pg.text(left, top - 5, f'상세 A  스트립 시작부 L1 왼쪽 (척도 {DS}:1)', 9, bold=True, anchor='start')
    d = View(c, PH, left=left - DX0 * DS, top=top - DY0 * DS, scale=DS)
    c.saveState(); d.clip(DX0, DY0, DX1, DY1); draw_board(d, 'detail'); c.restoreState()
    d.rect(DX0, DY0, DX1, DY1, col=GRAY, lw=0.5)
    d.text(wires[0][0], wires[0][1] + 4.4, f'Ø{fmt(D_WIRE)} 배선', 6.5, col=GREEN)
    d.text(sx[0] - 2.8, sy[0], f'Ø{fmt(D_SENSOR)} 센서', 6, col=RED, anchor='end')
    d.text(sx[0] + 2.6, sy[0] - HOLE / 2, 'C', 6.5, anchor='start'); d.text(sx[0] + 2.6, sy[0] + HOLE / 2, 'E', 6.5, anchor='start')
    dim_v(d, ly[1], sy[0], 7, fmt(sy[0] - ly[1]), wires[0][0] - D_WIRE / 2 - 0.5, size=6.5)
    dim_v(d, ly[0], ly[1], 7, fmt(ly[1] - ly[0]), wires[0][0] - D_WIRE / 2 - 0.5, size=6.5)
    dim_h(d, STRIP_X0, lx[0], 14, fmt(lx[0] - STRIP_X0), ly[0] - STRIP_W / 2, size=6.5)
    dim_h(d, lx[0], lx[1], 14, fmt(LED_PITCH), ly[0] - STRIP_W / 2, size=6.5)
    y = top + (DY1 - DY0) * DS + 5
    for s in [f'줄 사이 틈 {fmt(LED_PITCH - STRIP_W)}. 스트립이 센서 쪽 턱에 붙으면',
              f'구멍 Ø{fmt(D_SENSOR)}(시작값)과 {fmt((RIDGE_W - D_SENSOR) / 2)} mm라 반대쪽 턱에 붙임.',
              f'점선 원 = 플랜지 약 Ø{fmt(FLANGE)}(틈보다 커서 판 밑에서 끼움).',
              '검은 점 = 센서 리드(판 아래). C 위, E 아래.',
              f'회색 막대 = 안내 턱 폭 {RIDGE_W} × 높이 {RIDGE_H}.',
              f'스트립 시작 x = {fmt(STRIP_X0)}, 첫 LED 중심 x = {fmt(lx[0])}.']:
        pg.text(left, y, s, 7.5, anchor='start'); y += 4

    def block(title, lines, y):
        pg.text(left, y, title, 9, bold=True, anchor='start'); y += 5
        for s in lines:
            pg.text(left, y, s, 7.5, anchor='start'); y += 4
        return y + 3

    y = block('센서 배선', [
        '센서는 판 밑에서 끼우고 리드 2개는 세로(간격 2.54).',
        '위 리드(C)는 행마다 컬렉터 모선으로 묶고,',
        '아래 리드(E)는 하나씩 먹스 채널로.',
    ], y + 4)
    y = block(f'먹스 배정 (CD74HC4067 {S_ROWS}개, 담당 행 아래)', [
        f'M0~M{S_ROWS - 1}: 센서 행 S1~S{S_ROWS}의 C1~C{S_COLS} → ch 0~{S_COLS - 1}',
        f'먹스 출력 {S_ROWS}개 → ESP32-S3 내장 ADC {S_ROWS}채널.',
    ], y)
    y = block(f'LED 데이터 ({L_ROWS // GROUP}가닥 × {GROUP * LEDS}개)', [
        f'D0~D{L_ROWS // GROUP - 1}: 4줄씩(L1~4, L5~8, L9~12, L13~16).',
        '입력은 왼쪽 끝 L4·L5·L9·L16(D0·D3은 위로), 줄마다 지그재그.',
        '줄 옆 숫자 = 데이터선 안의 체인 번호(0~95).',
    ], y)
    y = block('수량', [
        f'센서 {S_COLS} × {S_ROWS} = {S_COLS * S_ROWS}개 (구멍 Ø{fmt(D_SENSOR)})',
        f'LED {LEDS} × {L_ROWS} = {LEDS * L_ROWS}개 (스트립 약 {LEDS * L_ROWS * LED_PITCH / 1000:.1f} m)',
        f'끼움 기둥 관통 구멍 Ø{D_PILLAR_HOLE}(기둥 Ø{fmt(D_PILLAR)}, 판과 따로 출력): {len(mounts)}개',
        f'줄 끝 배선 구멍 Ø{fmt(D_WIRE)}: {len(wires)}개',
    ], y)

    # 아래 단: 범례, 주의, 눈금
    y0 = 273
    pg.text(14, y0 - 5.5, '범례', 9, bold=True, anchor='start')
    items = [
        (lambda x, y: pg.circle(x, y, D_SENSOR, col=RED, lw=0.7), 'IR 포토트랜지스터 PT204-6B 구멍'),
        (lambda x, y: pg.rect(x - 1, y - 1, x + 1, y + 1, fill=AMBER, col=GRAY, lw=0.3), 'WS2812B LED (120 LED/m, 폭 5)'),
        (lambda x, y: (pg.circle(x, y, 4, col=BLUE, lw=0.7), cross(pg, x, y, 3, BLUE)), '끼움 기둥 관통 구멍 Ø3.4 / 회색 막대 = 안내 턱'),
        (lambda x, y: pg.circle(x, y, D_WIRE, col=GREEN, lw=0.7), '줄 끝 배선 구멍'),
        (lambda x, y: pg.line(x - 4, y, x + 4, y, col=TEAL, lw=0.6, dash=[6, 2, 1, 2]), f'조작 영역 {fmt(AREA_W)} × {fmt(AREA_H)} (LED 칸 전체)'),
        (lambda x, y: pg.poly([(x - 1.6, y - 1.5), (x + 1.6, y), (x - 1.6, y + 1.5)], GRAY), '데이터 방향. 숫자는 데이터선 안의 체인 번호'),
    ]
    for n, (draw, label) in enumerate(items):
        x, y = 19 + (n // 3) * 62, y0 + (n % 3) * 6.5
        draw(x, y); pg.text(x + 6, y, label, 7.5, anchor='start')
    pg.text(142, y0 - 5.5, '주의', 9, bold=True, anchor='start')
    for n, s in enumerate([
        f'1. LED 가로·세로 간격 {fmt(LED_PITCH)} mm(120 LED/m, 스트립 폭 {fmt(STRIP_W)}), 센서 간격 {fmt(PITCH)} mm. 센서는 LED 4개의 정중앙(줄 사이 틈 위)에 있고 차광 벽은 없음.',
        f'2. 판은 3D 프린트 평판 234 × 167 × 3 한 장(이음선 없음). 센서 구멍 Ø{fmt(D_SENSOR)}(시작값)과 안내 턱은 공차 쿠폰(T0)으로 확정한 뒤 전체 출력.',
        f'3. LED 데이터는 {L_ROWS // GROUP}가닥({GROUP}줄 {GROUP * LEDS}개씩). 묶음 안에서 지그재그 연결. 5 V와 GND는 좌우 모선에서 줄 양쪽 끝으로 공급.',
        '4. 0.5 m마다 있는 스트립 공장 이음부는 피치가 어긋날 수 있으니 붙이기 전에 LED 위치를 도면과 대조.',
        f'5. 조작 영역 = LED 칸 전체 {fmt(AREA_W)} × {fmt(AREA_H)} mm(3:2). 스트립이 센서 쪽 턱에 붙으면 구멍 Ø{fmt(D_SENSOR)}과 {fmt((RIDGE_W - D_SENSOR) / 2)} mm로 겹쳐 센서를 먼저 꽂고 스트립은 반대쪽 턱에 붙임(I-20, 최악 여유 ≥ 0.1은 T0 실측으로 판정). LED 크기 2 × 2와 스트립 폭은 T0 실측.',
    ]):
        pg.text(142, y0 - 1 + n * 4.2, s, 7.5, anchor='start')
    ruler(pg, 300, SHEET_RULER_Y)
    c.showPage(); c.save()


# ---------------------------------------------------------------- A4 × 2 천공 템플릿
def build_template(path):
    PW, PH = 210.0, 297.0
    c = canvas.Canvas(str(path), pagesize=(PW * mm, PH * mm))
    c.setTitle('CUBE SPACE 패드 1:1 확인 템플릿')
    for n, (x0, x1, side) in enumerate([(-6, 120, '왼쪽'), (114, W + 6, '오른쪽')]):
        pg = View(c, PH)
        pg.text(14, 14, f'CUBE SPACE 패드 1:1 확인 템플릿 {n + 1}/2 ({side}, x = {max(x0, 0):.0f}~{min(x1, W):.0f})', 13, bold=True, anchor='start')
        for i, s in enumerate(['배율 100 %(실제 크기)로 인쇄하고 아래 눈금이 100 mm인지 확인합니다.',
                               '두 장을 x = 117 맞춤 표시(C6 열)에 겹쳐 붙이고, 출력한 판에 대어 구멍·안내 턱·스트립 위치를 확인합니다.',
                               f'빨강 Ø{fmt(D_SENSOR)} 센서 / 파랑 Ø{fmt(D_PILLAR)} 끼움 기둥(관통 Ø{D_PILLAR_HOLE}, 판과 따로 출력) / 초록 Ø{fmt(D_WIRE)} 배선 / 회색 = 스트립·안내 턱']):
            pg.text(14, 21 + i * 4.5, s, 8, col=GRAY, anchor='start')
        v = View(c, PH, left=(PW - (x1 - x0)) / 2 - x0, top=46)
        c.saveState(); v.clip(x0, -9, x1, H + 9); draw_board(v, 'template')
        for y in (-5, H + 5):                              # 맞춤 표시
            v.circle(W / 2, y, 3, col=NAVY, lw=0.4); cross(v, W / 2, y, 3.5, NAVY, lw=0.4)
        c.restoreState()
        for i, x in enumerate(sx):
            if x0 + 2 < x < x1 - 2 and abs(x - W / 2) > 1:
                v.text(x, -3, f'C{i + 1}', 7, col=RED)
        v.text(W / 2, -11, 'C6 · x = 117', 7)
        for r, y in enumerate(sy):
            v.text(x0 - 7 if n == 0 else x1 + 7, y, f'S{r + 1}', 6, col=RED, anchor='end' if n == 0 else 'start')
        for k, y in enumerate(ly):
            v.text(x0 - 1 if n == 0 else x1 + 1, y, f'L{k + 1}', 6, col=GRAY, anchor='end' if n == 0 else 'start')
        ruler(pg, 22, TMPL_RULER_Y)
        c.showPage()
    c.save()


# ---------------------------------------------------------------- A4 가로 한 장 천공 도면(포맥스 판에 붙여 뚫기)
# LED 전원·데이터 선이 모두 왼쪽 끝으로 내려가고 이미 납땜되어 구멍에 꿸 수 없어, 배선 구멍 대신 왼쪽 가장자리를 따낸다.
DRILL_RULER_Y, DRILL_TOP = 6.0, 31.0                 # 눈금 위치, 판 위 끝(페이지 위에서 mm)
CUT = (0.0, ly[0] - 4, STRIP_X0 - 2, ly[-1] + 4)   # x0, y0, x1, y1: 첫·끝 줄 중심에서 4, 스트립 앞 2


def build_drill(path):
    PW, PH = 297.0, 210.0
    c = canvas.Canvas(str(path), pagesize=(PW * mm, PH * mm))
    c.setTitle('CUBE SPACE 패드 판 천공 도면 A4')
    pg = View(c, PH)
    pg.text(14, 8, f'CUBE SPACE 패드 판 천공 도면 (1:1, 판 {fmt(W)} × {fmt(H)})', 13, bold=True, anchor='start')
    x0, y0, x1, y1 = CUT
    for i, s in enumerate(['배율 100 %(실제 크기)로 인쇄 → 오른쪽 위 눈금 100 mm, 판 외곽 가로·세로를 자로 확인 → 판에 붙이고 십자 가운데를 뚫습니다.',
                           f'빨강 Ø{fmt(D_SENSOR)} 센서 {len(sx) * len(sy)}개 / 파랑 Ø{fmt(D_PILLAR_HOLE)} 기둥 {len(mounts)}개 / '
                           f'회색 = 왼쪽 가장자리 따내기({fmt(x1 - x0)} × {fmt(y1 - y0)}, 이미 납땜한 선을 옆에서 밀어 넣는 자리).',
                           '왼쪽이 LED 줄 끝(전원·데이터가 판 아래로 내려가는 쪽)입니다. 배선 구멍은 없습니다.']):
        pg.text(14, 14 + i * 5, s, 8, col=GRAY, anchor='start')
    ruler(pg, 185, DRILL_RULER_Y)
    v = View(c, PH, left=(PW - W) / 2, top=DRILL_TOP)
    v.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], PALE)
    for a, b in zip(*(lambda p: (p, p[1:] + p[:1]))([(0, 0), (W, 0), (W, H), (0, H), (0, y1), (x1, y1), (x1, y0), (0, y0)])):
        v.line(*a, *b, col=NAVY, lw=0.6)
    v.text((x0 + x1) / 2, (y0 + y1) / 2, '잘라 냄', 7, col=NAVY)
    v.text(x1 + 1, y0 - 2.5, f'x {fmt(x1)}, y {fmt(y0)}', 6.5, col=NAVY, anchor='start')
    v.text(x1 + 1, y1 + 2.5, f'x {fmt(x1)}, y {fmt(y1)}', 6.5, col=NAVY, anchor='start')
    for x in sx:
        for y in sy:
            v.circle(x, y, D_SENSOR, col=RED, lw=0.5); cross(v, x, y, 2.6, RED)
    for x, y in mounts:
        v.circle(x, y, D_PILLAR_HOLE, col=BLUE, lw=0.5); cross(v, x, y, 3.0, BLUE)
    for i, x in enumerate(sx):
        v.text(x, -3, f'C{i + 1}', 7, col=RED)
    for r, y in enumerate(sy):
        v.text(-3, y, f'S{r + 1}', 7, col=RED, anchor='end')
    v.text(W / 2, H + 5, f'판 외곽 {fmt(W)} × {fmt(H)} mm (자르는 선)', 7.5, col=NAVY)
    c.showPage()
    c.save()


# ---------------------------------------------------------------- DXF (R12, mm, Y 위쪽)
def build_dxf(path):
    out = []
    add = lambda *pairs: out.extend(str(p) for p in pairs)
    wire_layer = f'WIRE_D{D_WIRE:.1f}'
    layers = [('OUTLINE', 7), ('SENSOR_D3.2', 1), ('PILLAR_D7.0', 5), ('PILLAR_HOLE_D3.4', 5), (wire_layer, 3), ('STRIP_GUIDE', 4), ('RIDGE_H0.5', 6)]
    add(0, 'SECTION', 2, 'HEADER', 9, '$ACADVER', 1, 'AC1009', 0, 'ENDSEC')
    add(0, 'SECTION', 2, 'TABLES')
    add(0, 'TABLE', 2, 'LTYPE', 70, 1, 0, 'LTYPE', 2, 'CONTINUOUS', 70, 0, 3, 'Solid line', 72, 65, 73, 0, 40, 0.0, 0, 'ENDTAB')
    add(0, 'TABLE', 2, 'LAYER', 70, len(layers))
    for name, color in layers:
        add(0, 'LAYER', 2, name, 70, 0, 62, color, 6, 'CONTINUOUS')
    add(0, 'ENDTAB', 0, 'ENDSEC', 0, 'SECTION', 2, 'ENTITIES')

    def rect(layer, x0, y0, x1, y1):
        add(0, 'POLYLINE', 8, layer, 66, 1, 70, 1)
        for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
            add(0, 'VERTEX', 8, layer, 10, f'{x:.4f}', 20, f'{H - y:.4f}')
        add(0, 'SEQEND', 8, layer)

    def circles(layer, pts, d):
        for x, y in pts:
            add(0, 'CIRCLE', 8, layer, 10, f'{x:.4f}', 20, f'{H - y:.4f}', 40, f'{d / 2:.4f}')

    rect('OUTLINE', 0, 0, W, H)
    circles('SENSOR_D3.2', [(x, y) for y in sy for x in sx], D_SENSOR)
    circles('PILLAR_D7.0', mounts, D_PILLAR); circles('PILLAR_HOLE_D3.4', mounts, D_PILLAR_HOLE)
    circles(wire_layer, wires, D_WIRE)
    for y in ly:
        rect('STRIP_GUIDE', STRIP_X0, y - STRIP_W / 2, STRIP_X1, y + STRIP_W / 2)
    for y, x0, x1 in ridges:
        rect('RIDGE_H0.5', x0, y - RIDGE_W / 2, x1, y + RIDGE_W / 2)
    add(0, 'ENDSEC', 0, 'EOF')
    path.write_text('\n'.join(out) + '\n', encoding='ascii')


# ---------------------------------------------------------------- CSV
def build_csv():
    with open(OUT / '구멍_좌표.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['종류', 'ID', '행', '열', 'x_mm', 'y_mm', '지름_mm', '먹스(0~6)', '채널(0~10)'])
        for r, y in enumerate(sy):
            for c, x in enumerate(sx):
                m, ch = mux_of(r, c)
                w.writerow(['센서', f'S{r + 1}-C{c + 1}', r + 1, c + 1, f'{x:.2f}', f'{y:.2f}', D_SENSOR, m, ch])
        for n, (x, y) in enumerate(mounts):
            w.writerow(['기둥', f'P{n + 1}', '', '', f'{x:.2f}', f'{y:.2f}', D_PILLAR])
        for n, (x, y) in enumerate(wires):
            w.writerow(['배선', f'W{n // 2 + 1}{"LR"[n % 2]}', n // 2 + 1, '', f'{x:.2f}', f'{y:.2f}', D_WIRE])
    with open(OUT / 'LED_좌표.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['데이터선', '체인번호', '줄', '열', 'x_mm', 'y_mm'])
        rows = [(k // GROUP, led_index(k, i), k + 1, i + 1, f'{lx[i]:.2f}', f'{ly[k]:.2f}') for k in range(L_ROWS) for i in range(LEDS)]
        w.writerows(sorted(rows))


# ---------------------------------------------------------------- 검증
def check_scale(pdf, page, ruler_y, expect_px=1000):
    """254 dpi(10 px/mm)로 그려 100 mm 눈금 막대(페이지 위에서 ruler_y mm)의 픽셀 길이를 잰다."""
    stem = OUT / f'_scale_{page}'
    subprocess.run(['pdftoppm', '-r', '254', '-f', str(page), '-l', str(page), '-gray', '-png', '-singlefile', str(pdf), str(stem)], check=True)
    png = stem.with_suffix('.png')
    dark = np.asarray(Image.open(png).convert('L')) < 90
    png.unlink()
    best = 0
    for row in dark[int(ruler_y * 10) + 3:int(ruler_y * 10) + 10]:
        run = cur = 0
        for d in row:
            cur = cur + 1 if d else 0
            run = max(run, cur)
        best = max(best, run)
    print(f'  {pdf.name} p{page}: 100 mm 눈금 = {best / 10:.1f} mm')
    assert abs(best - expect_px) <= 2, best


if __name__ == '__main__':
    print('배치 여유 검사'); check_layout()
    sheet = OUT / 'CUBE_SPACE_패드_배치도_A3.pdf'
    tmpl = OUT / 'CUBE_SPACE_패드_천공템플릿_A4x2.pdf'
    drill = OUT / 'CUBE_SPACE_패드_천공_A4.pdf'
    build_sheet(sheet); build_template(tmpl); build_drill(drill); build_dxf(OUT / 'CUBE_SPACE_패드_가공.dxf'); build_csv()
    for name in ('KR', 'KRB'):
        missing = sorted(ch for ch in USED if ord(ch) not in pdfmetrics.getFont(name).face.charToGlyph)
        assert not missing, (name, missing)
    print('인쇄 척도 검사')
    check_scale(sheet, 1, SHEET_RULER_Y); check_scale(tmpl, 1, TMPL_RULER_Y); check_scale(tmpl, 2, TMPL_RULER_Y)
    check_scale(drill, 1, DRILL_RULER_Y)
    subprocess.run(['pdftoppm', '-r', '150', '-png', '-singlefile', str(sheet), str(OUT / 'CUBE_SPACE_패드_배치도')], check=True)
    subprocess.run(['pdftocairo', '-svg', str(sheet), str(OUT / 'CUBE_SPACE_패드_배치도.svg')], check=True)
    print('완료:', *sorted(p.name for p in OUT.iterdir()), sep='\n  ')
