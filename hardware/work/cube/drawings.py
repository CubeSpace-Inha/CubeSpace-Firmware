"""CB-35 Rev E 도면. reportlab canvas, A4 가로. 그림 좌표는 mm, View가 축척과 원점을 맡는다."""
from pathlib import Path
import numpy as np
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from .params import P
from . import perfboard as pb, enclosure as en
from work.boards import perf

for _n, _e in [('KR', 'Medium'), ('KRB', 'Bold')]:
    pdfmetrics.registerFont(TTFont(_n, str(next((Path.home() / 'Library/Fonts').glob('*' + _e + '.ttf')))))
NAVY, TEAL, RED, GRAY, BG = '#18374A', '#007D88', '#BA493B', '#63717B', '#EEF4F5'
NETCOL = ['#1F5FA8', '#BA493B', '#2E7D32', '#8E24AA', '#EF6C00', '#00838F', '#6D4C41', '#C2185B', '#455A64', '#9E9D24', '#5E35B1', '#00695C', '#D84315',
          '#1A237E', '#8C5D00', '#00ACC1', '#B71C1C', '#55A500', '#7F066B', '#3E2723', '#0277BD']
PW, PH = landscape(A4)
_TEXTS: list[str] = []

class View:
    """모델 좌표(mm)를 쪽 좌표(pt)로. flip=True면 세로축이 위로 증가(단면도)."""
    def __init__(self, c, ox_mm, oy_mm, scale, flip=True):
        self.c, self.ox, self.oy, self.s, self.flip = c, ox_mm * mm, oy_mm * mm, scale * mm, flip
    def pt(self, x, y):
        return self.ox + x * self.s, (self.oy + y * self.s) if self.flip else (self.oy - y * self.s)
    def rect(self, x0, y0, x1, y1, fill=None, col=NAVY, lw=0.8, dash=None):
        (a, b), (c_, d) = self.pt(x0, y0), self.pt(x1, y1)
        self.c.setStrokeColor(HexColor(col)); self.c.setLineWidth(lw); self.c.setDash(dash or [])
        if fill: self.c.setFillColor(HexColor(fill))
        self.c.rect(min(a, c_), min(b, d), abs(c_ - a), abs(d - b), stroke=1, fill=1 if fill else 0)
    def line(self, x0, y0, x1, y1, col=NAVY, lw=0.8, dash=None):
        self.c.setStrokeColor(HexColor(col)); self.c.setLineWidth(lw); self.c.setDash(dash or [])
        self.c.line(*self.pt(x0, y0), *self.pt(x1, y1))
    def circle(self, x, y, d, fill=None, col=NAVY, lw=0.8):
        self.c.setStrokeColor(HexColor(col)); self.c.setLineWidth(lw); self.c.setDash([])
        if fill: self.c.setFillColor(HexColor(fill))
        self.c.circle(*self.pt(x, y), d / 2 * self.s, stroke=1, fill=1 if fill else 0)
    def poly(self, pts, fill, col=NAVY, lw=0.5):
        path = self.c.beginPath(); path.moveTo(*self.pt(*pts[0]))
        for q in pts[1:]: path.lineTo(*self.pt(*q))
        path.close(); self.c.setFillColor(HexColor(fill)); self.c.setStrokeColor(HexColor(col)); self.c.setLineWidth(lw)
        self.c.drawPath(path, stroke=1, fill=1)
    def text(self, x, y, s, size=8, bold=False, col=NAVY, anchor='start'):
        text(self.c, *self.pt(x, y), s, size, bold, col, anchor)

def text(c, x_pt, y_pt, s, size=8, bold=False, col=NAVY, anchor='start'):
    _TEXTS.append(s)
    c.setFont('KRB' if bold else 'KR', size); c.setFillColor(HexColor(col))
    {'start': c.drawString, 'middle': c.drawCentredString, 'end': c.drawRightString}[anchor](x_pt, y_pt, s)

def header(c, code, title):
    text(c, 12 * mm, PH - 14 * mm, f'{code} | {title}', 15, True)
    text(c, 12 * mm, PH - 20 * mm, 'CB-35 Rev E | 단위 mm | 2026-09-22 | 표기 치수 우선', 8, col=GRAY)

def section_xz(solid, y):
    """입체를 Y=y 평면으로 자른 단면의 다각형들. 반환 좌표는 (x, z)."""
    cs = solid.rotate([-90, 0, 0]).slice(-y)      # rotate(-90°): (x,y,z) -> (x, z, -y). 새 Z = -y
    return [[(float(a), float(b)) for a, b in poly] for poly in cs.to_polygons()]

def page_stack(c, p: P):
    header(c, 'M01', '적층 단면도 (Y = 중심, 4.5:1)')     # 6:1은 A4 가로 높이를 넘는다
    v = View(c, 20, 22, 4.5)
    fills = {'body': '#D9E3E8', 'lid': '#3A3F44', 'window': '#FFFFFF', 'baffle': '#9AA7AF', 'tray': '#F2D7A0'}
    for fn, col in fills.items():
        for poly in section_xz(getattr(en, fn)(p), p.c):
            v.poly(poly, col)
    kc = {'A1': '#2E7D32', 'A2': '#00695C', '충전 모듈': '#1F5FA8', '배터리': '#C9CED3', 'D1': '#BA493B', 'SW2': '#7B3FA0'}
    for name, col in kc.items():
        x0, y0, z0, x1, y1, z1 = en.keepouts(p)[name].bounding_box()
        v.rect(x0, z0, x1, z1, fill=col, lw=0.4); v.text((x0 + x1) / 2, (z0 + z1) / 2 - 0.4, name, 7, True, '#FFFFFF' if name != '배터리' else NAVY, 'middle')
    v.line(-3, 0, p.L + 3, 0, GRAY, 0.6, [3, 2]); v.text(p.L + 3.5, -0.4, '패드 조작면 Z=0', 7, col=GRAY)
    rows = [('바닥 안쪽 면', p.z_floor), ('A2 아랫면', p.z_a2), ('A2 윗면', p.z_a2_top), ('트레이 바닥', p.z_bat0), ('배터리 윗면', p.z_bat1),
            ('A1 아랫면 (가정: A1 높이 9.5)', p.z_a1_0), ('A1 LED 면', p.z_a1_top), ('창 아랫면', p.z_win0), ('창 윗면', p.z_win1), ('큐브 윗면', p.L)]
    x_t = 250 * mm
    text(c, x_t - 40 * mm, PH - 40 * mm, 'Z 높이표', 10, True)
    for i, (n, z) in enumerate(rows):
        text(c, x_t - 40 * mm, PH - (48 + i * 6) * mm, n, 8); text(c, x_t + 30 * mm, PH - (48 + i * 6) * mm, f'{z:.1f}', 8, True, anchor='end')
    text(c, x_t - 40 * mm, PH - 115 * mm, f'높이 여유 {p.slack:.1f} (배터리 윗면과 A1 사이, 간격 {p.GAP:.1f} 제외)', 9, True, RED)
    text(c, x_t - 40 * mm, PH - 122 * mm, f'가정: LED 피치 {p.LED_PITCH:.1f}, S1 납땜 높이 {p.S1_SOLDER:.1f}. 플런저 윗대는 시험 C5에서 잘라 맞춤', 8, col=GRAY)
    text(c, x_t - 40 * mm, PH - 132 * mm, f'원형 버튼 Ø{p.BTN_D:.0f}: 오른쪽 벽(+X), 중심 Z {p.btn_z:.2f}, 틈 {p.BTN_SLIT:.1f}, 아래쪽 경첩 {p.BTN_HINGE:.0f}', 8, True, '#7B3FA0')
    text(c, x_t - 40 * mm, PH - 138 * mm, f'SW2 TL1015AF160QG는 트레이 옆벽 주머니. 돌기 {p.btn_nub_h:.2f}, 돌기-SW2 틈 {p.BTN_NUB_GAP:.2f}', 8, col=GRAY)

def notes(c, x_mm, y_mm, lines, size=8, step=5.5):
    """쪽 좌표(mm, 아래에서 위)로 글 여러 줄. (글, 굵게, 색) 또는 글."""
    for i, ln in enumerate(lines):
        s, bold, col = (ln, False, NAVY) if isinstance(ln, str) else ln
        text(c, x_mm * mm, (y_mm - i * step) * mm, s, size, bold, col)

def page_bottom(c, p: P):
    header(c, 'M02', '바닥면과 뚜껑 (위에서 본 XY, 5:1)')
    v = View(c, 20, 186, 5.0, flip=False)
    L, h = p.L, p.SKID_PAD / 2
    v.rect(0, 0, L, L, fill=BG, lw=1.2)
    v.rect(p.WALL, p.WALL, L - p.WALL, L - p.WALL, col=GRAY, lw=0.5, dash=[2, 2])
    for x, y in p.skid_xy:
        v.rect(x - h, y - h, x + h, y + h, fill='#C9CED3', col=GRAY, lw=0.4)
    x0, y0, _, x1, y1, _ = p.s1_box
    v.rect(x0, y0, x1, y1, col=TEAL, lw=0.8, dash=[3, 2]); v.text(x0 + 0.3, y0 - 0.5, 'S1 받침', 7, True, TEAL)
    for x, y in p.boss_xy:
        v.circle(x, y, 4.2, fill='#FFFFFF'); v.circle(x, y, 2.2)
        v.text(x + (2.6 if x < p.c else -2.6), y + 0.5, 'M2', 7, anchor='start' if x < p.c else 'end')
    for x, y in p.pillar_xy:
        v.circle(x, y, p.PILLAR_D, fill=NAVY)
    v.circle(p.c, p.c, p.IR_HOLE, fill='#FFFFFF', col=RED, lw=1.0); v.text(p.c, p.c - 2.6, f'IR Ø{p.IR_HOLE:.1f}', 7, True, RED, 'middle')
    px, py = p.plunger_xy
    v.circle(px, py, p.PLUNGER_D, fill='#FFFFFF', col=TEAL); v.text(px - 2.0, py + 0.5, f'플런저 Ø{p.PLUNGER_D:.1f}', 7, col=TEAL, anchor='end')
    for (x, y), name in zip(p.contacts, ['P1 +5V', 'P2 GND']):
        v.circle(x, y, 4.0, fill='#E8C66A'); v.circle(x, y, 2.1)
        v.text(x, y - 2.6, f'{name} ({x:.1f}, {y:.1f})', 7, True, anchor='middle')
    v.text(p.c, L + 2.0, '뒤 (+Y)', 8, col=GRAY, anchor='middle')
    px, py = p.plunger_xy
    notes(c, 205, 180, [
        ('읽는 법', True, NAVY),
        '위에서 내려다본 그림. 그림의 위쪽이 앞(-Y)이다.',
        '앞(-Y)이 도크 핀 쪽. 90°·180° 돌려 꽂으면',
        '접점이 닿지 않음.',
        '',
        ('표시', True, NAVY),
        '노란 원: 접점 나사(M2x4 접시머리 일자 SUS304) Ø2.1, 접시 자리 Ø4.0',
        '흰 원(모서리): 뚜껑 나사 M2 Ø2.2, 접시 자리 Ø4.2',
        f'채운 원: A2 받침 기둥 Ø{p.PILLAR_D:.1f} × 4',
        f'회색 사각: 미끄럼 패드 {p.SKID_PAD:.0f}×{p.SKID_PAD:.0f}, 두께 {p.SKID:.1f}',
        '점선: 안쪽 벽(벽 두께 1.5)',
        '',
        ('좌표 (X, Y)', True, NAVY),
        '뚜껑 나사: ' + ' '.join(f'({x:.1f}, {y:.1f})' for x, y in p.boss_xy[:2]),
        '            ' + ' '.join(f'({x:.1f}, {y:.1f})' for x, y in p.boss_xy[2:]),
        '기둥: ' + ' '.join(f'({x:.2f}, {y:.2f})' for x, y in p.pillar_xy[:2]),
        '        ' + ' '.join(f'({x:.2f}, {y:.2f})' for x, y in p.pillar_xy[2:]),
        f'IR 구멍: ({p.c:.1f}, {p.c:.1f})',
        f'플런저: ({px:.2f}, {py:.2f}) = S1 레버 A점. 윗대 {p.plg_stem:.1f}를 C5에서 잘라 맞춤',
        '미끄럼 패드 중심: ' + ' '.join(f'({x:.1f}, {y:.1f})' for x, y in p.skid_xy[:2]),
        '            ' + ' '.join(f'({x:.1f}, {y:.1f})' for x, y in p.skid_xy[2:]),
        '',
        (f'가정: S1 납땜 높이 {p.S1_SOLDER:.1f}. 플런저 윗대는 시험 C5에서 잘라 맞춤', False, GRAY),
    ], size=7.5, step=5.2)

def page_perfboard(c, p: P):
    header(c, 'E01', 'A2 실장·배선도 (윗면에서 봄, 6:1)')
    v = View(c, 16, 180, 6.0, flip=False)
    o = p.PITCH / 2
    H = lambda col, row: (col * p.PITCH + o, row * p.PITCH + o)
    W, D, ch = p.A2_W, p.A2_D, p.A2_CHAMFER
    v.poly([(ch, 0), (W - ch, 0), (W, ch), (W, D), (0, D), (0, ch)], BG, lw=1.0)
    v.text(W / 2, -1.0, '앞 (-Y, 배선 통로 쪽)', 8, col=GRAY, anchor='middle')
    for col in range(p.A2_COLS):
        v.text(H(col, 0)[0], D + 2.0, str(col), 6.5, col=GRAY, anchor='middle')
        for row in range(p.A2_ROWS):
            x, y = H(col, row)
            if (col, row) in pb.REMOVED:
                v.line(x - 0.5, y - 0.5, x + 0.5, y + 0.5, GRAY, 0.6); v.line(x - 0.5, y + 0.5, x + 0.5, y - 0.5, GRAY, 0.6)
            elif (col, row) in pb.RESERVED:
                v.circle(x, y, p.PILLAR_D, fill='#C9CED3', col=GRAY); v.text(x, y + 2.1, '기둥', 5.5, col=GRAY, anchor='middle')
            elif (col, row) in pb.FREE_OK:
                v.circle(x, y, 1.0, col=RED, lw=0.6); v.text(x, y - 0.4, '×', 6, True, RED, 'middle')
            else:
                v.circle(x, y, 1.0, col=GRAY, lw=0.3)
    for row in range(p.A2_ROWS):
        v.text(-1.2, H(0, row)[1] + 0.35, str(row), 6.5, col=GRAY, anchor='end')
    smd = lambda x: perf.PKG.get(x.pkg, {}).get('kind') in ('chip', 'sod', 'sot')
    for x in pb.PARTS:
        for f, kind, r, _ in perf.footprints(x):
            if kind != 'body' or x.pkg in ('WIRE', 'JOINT'):
                continue
            x0, y0, x1, y1 = r[0] + o, r[1] + o, r[2] + o, r[3] + o
            if f == 'A':
                v.rect(x0, y0, x1, y1, fill='#FFD54F', col=NAVY, lw=0.6)
            elif smd(x):
                v.rect(x0, y0, x1, y1, col='#B26A00', lw=0.8, dash=[1.2, 1])
            else:
                v.rect(x0, y0, x1, y1, col=NAVY, lw=0.6, dash=[2, 1.5])
    nets = list(pb.NETS)
    for w in pb.WIRES:
        pts = [H(*h) for h in w.path]
        col = NETCOL[nets.index(w.net) % len(NETCOL)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            v.line(ax, ay, bx, by, col=GRAY if w.kind != 'ins' else col, lw=1.8 if w.kind != 'ins' else 1.3)
    for x in pb.PARTS:
        for n, hole in x.pins.items():
            hx, hy = H(*hole)
            if x.pkg == 'JOINT':
                v.circle(hx, hy, 1.1, fill='#FFFFFF', col=GRAY, lw=0.8)
            elif x.pkg == 'WIRE':
                v.circle(hx, hy, 1.5, fill='#FFFFFF', col=TEAL, lw=1.0); v.text(hx, hy - 0.95, x.ref, 5, True, TEAL, 'middle')
            else:
                v.circle(hx, hy, 1.3, fill=NAVY)
        body = next((r for f, k, r, _ in perf.footprints(x) if k == 'body'), None)
        if body and x.pkg not in ('WIRE', 'JOINT'):
            mx, my = (body[0] + body[2]) / 2 + o, (body[1] + body[3]) / 2 + o
            v.text(mx, my + 0.35, x.ref, 5 if smd(x) else 6.5, True, '#B26A00' if x.face == 'B' and smd(x) else NAVY, 'middle')
    face = {'A': '윗면', 'B': '아랫면'}
    rows = [(f'{x.ref}  {x.value}  ({face[x.face]}{" SMD" if smd(x) else ""})', False, NAVY)
            for x in pb.PARTS if x.pkg not in ('WIRE', 'JOINT')]
    notes(c, 206, 183, [('부품 (점선 = 아랫면 스루홀, 노랑 = 윗면 SMD, 갈색 점선 = 아랫면 SMD)', True, NAVY)] + rows, size=6, step=3.0)
    y = 183 - 3.0 * (len(rows) + 1) - 3
    c.setStrokeColor(HexColor(TEAL)); c.setLineWidth(0.8); c.rect(204 * mm, (y - 34) * mm, 86 * mm, 37 * mm)
    bot = ', '.join(x.ref for x in pb.PARTS if smd(x) and x.face == 'B')
    top = ', '.join(x.ref for x in pb.PARTS if smd(x) and x.face == 'A')
    notes(c, 206, y - 2, [('납땜 순서', True, TEAL), f'① 아랫면 SMD({bot})', f'② 윗면 SMD({top})',
                          '③ 아랫면 스루홀(D2, R4, R5, R1, R8, R2, R3, Q1, D1) → ④ 윗면 맨선 → ⑤ 윗면 피복선',
                          '→ ⑥ 외부 전선 → ⑦ 캡톤 테이프 → ⑧ 충전 모듈(폼테이프)',
                          'SOT-23 3번 다리는 옆 줄 두 패드 사이에 온다. 표의 패드로 납을 잇는다.',
                          '× 패드는 3번 다리 반대쪽 빈 패드. 아무것도 잇지 않는다.',
                          '회색 굵은 선 = 맨선(이웃 패드), 색선 = 피복선(x.5 점은 구멍 사이 통로).'], size=6.2, step=4.0)

def page_schematic(c, p: P):
    header(c, 'E02', '회로도')
    val = {x.ref: x.value for x in pb.PARTS}
    X = lambda x: x * mm
    Y = lambda y: PH - y * mm                      # 이 쪽은 위에서 아래로 내려가는 mm 좌표
    def wire(*pts):
        c.setStrokeColor(HexColor(NAVY)); c.setLineWidth(0.9); c.setDash([])
        for (ax, ay), (bx, by) in zip(pts, pts[1:]): c.line(X(ax), Y(ay), X(bx), Y(by))
    def node(x, y):
        c.setFillColor(HexColor(NAVY)); c.circle(X(x), Y(y), 1.6, stroke=0, fill=1)
    def blk(x0, y0, x1, y1, lines, fill='#FFFFFF', size=7):
        c.setStrokeColor(HexColor(NAVY)); c.setFillColor(HexColor(fill)); c.setLineWidth(0.9); c.setDash([])
        c.rect(X(x0), Y(y1), X(x1 - x0), (y1 - y0) * mm, stroke=1, fill=1)
        for i, s in enumerate(lines):
            text(c, X((x0 + x1) / 2), Y((y0 + y1) / 2 - (len(lines) - 1) * 1.7 + i * 3.4 + 1.0), s, size, i == 0, anchor='middle')
    def res(x, y, ref, vert=False):
        w, h = (2, 6) if vert else (6, 2)
        blk(x - w, y - h, x + w, y + h, [])
        if vert: text(c, X(x + 3), Y(y + 1), f'{ref} {val[ref]}', 7, True)
        else: text(c, X(x), Y(y - 3.2), f'{ref} {val[ref]}', 7, True, anchor='middle')
    def cap(x, y, ref, left=False):                # 세로 커패시터. (x, y)가 가운데
        c.setStrokeColor(HexColor(NAVY)); c.setLineWidth(1.4)
        for dy in (-0.8, 0.8): c.line(X(x - 3), Y(y + dy), X(x + 3), Y(y + dy))
        text(c, X(x - 4 if left else x + 4), Y(y + (4.5 if left else 1)), f'{ref} {val[ref]}', 7, True, anchor='end' if left else 'start')
    def gnd(x, y):
        c.setStrokeColor(HexColor(NAVY)); c.setLineWidth(0.9)
        for i, w in enumerate((3, 2, 1)): c.line(X(x - w), Y(y + i * 1.1), X(x + w), Y(y + i * 1.1))
    def port(x, y, s, anchor='end'):
        text(c, X(x), Y(y + 1), s, 8, True, TEAL, anchor)
    def net(x, y, s):
        text(c, X(x), Y(y), s, 6, col=GRAY, anchor='middle')

    text(c, X(15), Y(33), '전원과 충전', 10, True)
    port(37, 45, 'P1 +5V (도크)'); wire((38, 45), (48, 45)); blk(48, 42, 62, 48, ['D2 1N5819']); wire((62, 45), (110, 45)); net(43, 43, 'DOCK_RAW'); net(95, 43, 'DOCK5V')
    port(37, 65, 'P2 GND (도크)'); wire((38, 65), (44, 65), (44, 68)); gnd(44, 68)
    node(95, 45); wire((95, 45), (95, 56)); res(95, 62, 'R13', True); wire((95, 68), (95, 90)); node(95, 90); wire((95, 90), (84, 90))
    wire((95, 90), (95, 94)); res(95, 100, 'R14', True); wire((95, 106), (95, 107)); gnd(95, 107)
    blk(66, 83, 84, 97, ['Q4', 'MMBT3904']); text(c, X(76.5), Y(86), 'C', 6); text(c, X(76.5), Y(96.5), 'E', 6); text(c, X(82.5), Y(91), 'B', 6, anchor='end')
    wire((75, 97), (75, 101)); gnd(75, 101)
    wire((75, 83), (75, 68)); node(75, 76); wire((75, 76), (60, 76)); port(59, 76, 'A1 GPIO5'); net(66, 74.5, 'DOCK_N')
    res(75, 62, 'R15', True); wire((75, 56), (75, 53)); port(75, 51, 'A1 3V3', 'middle')
    text(c, X(40), Y(82), '도크 위: Q4 ON → GPIO5 LOW', 6.5, col=GRAY)
    blk(110, 35, 150, 75, ['U1 TP4056 + DW01 모듈', 'USB-C 제거', 'Rprog 10k', 'CHRG는 연결하지 않음'], BG)
    text(c, X(111), Y(46), 'IN+', 6.5); text(c, X(149), Y(46), 'OUT+', 6.5, anchor='end'); text(c, X(118), Y(73.5), 'B+', 6.5, anchor='middle'); text(c, X(130), Y(73.5), 'B-', 6.5, anchor='middle'); text(c, X(143), Y(73.5), 'IN-/OUT-', 6.5, anchor='middle')
    wire((118, 75), (118, 85)); wire((130, 75), (130, 85)); blk(110, 85, 138, 96, ['B1 리튬폴리머 3.7 V', '보호회로 포함 셀']); wire((143, 75), (143, 80)); gnd(143, 80)
    wire((150, 45), (180, 45)); net(158, 43, 'VBAT'); node(168, 45)
    blk(180, 39, 204, 51, ['Q2 AO3401A', 'S → D']); text(c, X(194), Y(55.5), 'G', 6)
    wire((168, 45), (168, 50)); res(168, 56, 'R9', True); wire((168, 62), (168, 66), (192, 66), (192, 51)); node(192, 66)
    wire((192, 66), (192, 72)); text(c, X(192), Y(76.5), 'PWR_GATE', 7, True, RED, 'middle')
    wire((204, 45), (262, 45)); net(222, 43, 'V5_A1'); port(263, 45, 'A1 5V', 'start')
    node(232, 45); wire((232, 45), (232, 54)); res(232, 60, 'R4', True); wire((232, 66), (232, 78)); node(232, 72)
    wire((232, 72), (262, 72)); port(263, 72, 'A1 GPIO4', 'start'); net(251, 70.5, 'VBAT_ADC'); res(232, 84, 'R5', True); wire((232, 90), (232, 94)); gnd(232, 94)
    node(222, 72); wire((232, 72), (222, 72), (222, 82.2)); cap(222, 83, 'C2', left=True); wire((222, 83.8), (222, 92), (232, 92)); node(232, 92)
    node(212, 45); wire((212, 45), (212, 54.2)); cap(212, 55, 'C4', left=True); wire((212, 55.8), (212, 92), (222, 92)); node(222, 92)
    text(c, X(180), Y(33), '전원 문: 평소 닫힘. PWR_GATE가 GND로 당겨지면 열림', 7, col=GRAY)

    text(c, X(15), Y(110), 'IR 구동', 10, True)
    port(37, 120, 'A1 3V3'); wire((38, 120), (45, 120)); res(51, 120, 'R1'); wire((57, 120), (67, 120)); blk(67, 117, 81, 123, ['D1 940 nm']); wire((81, 120), (95, 120), (95, 130)); net(62, 118.5, 'IR_A'); net(89, 118.5, 'IR_K')
    blk(89, 130, 107, 146, ['Q1', '2N3904']); text(c, X(96), Y(133), 'C', 6); text(c, X(96), Y(145.5), 'E', 6); text(c, X(90), Y(139), 'B', 6)
    wire((95, 146), (95, 152)); gnd(95, 152)
    port(37, 138, 'A1 GPIO1'); wire((38, 138), (45, 138)); res(51, 138, 'R2'); wire((57, 138), (89, 138)); net(41.5, 142, 'IR_GATE'); net(82, 136.5, 'IR_B')
    node(72, 138); wire((72, 138), (72, 144)); res(72, 150, 'R3', True); wire((72, 156), (72, 160)); gnd(72, 160)

    text(c, X(112), Y(110), '접촉 입력', 10, True)
    port(129, 120, 'A1 3V3'); wire((130, 120), (134, 120)); res(140, 120, 'R8'); wire((146, 120), (178, 120)); port(179, 120, 'GPIO2', 'start'); net(170, 118.5, 'CONTACT_N')
    node(146, 120); wire((146, 120), (146, 134.2)); cap(146, 135, 'C1', left=True); wire((146, 135.8), (146, 148)); gnd(146, 148)
    node(162, 120); wire((162, 120), (162, 128)); blk(152, 128, 172, 140, ['S1 D2F-01FL-D', 'NO / COM']); wire((162, 140), (162, 148)); gnd(162, 148)
    text(c, X(112), Y(160), '눌리면 S1이 닫혀 GPIO2가 LOW.', 7.5, col=GRAY)

    text(c, X(196), Y(110), '전원 문 제어', 10, True)
    text(c, X(205), Y(117.5), 'PWR_GATE', 7, True, RED); wire((222, 120), (262, 120)); node(240, 120)
    blk(246, 117, 262, 123, ['D3']); wire((262, 120), (268, 120), (268, 128)); blk(252, 128, 270, 138, ['SW2', '원형 버튼']); wire((268, 138), (268, 144)); gnd(268, 144)
    blk(250, 152, 266, 158, ['D5']); wire((266, 155), (274, 155), (274, 126), (268, 126)); node(268, 126); wire((250, 155), (246, 155)); port(245, 155, 'GPIO7 BTN_N')
    wire((240, 120), (240, 130)); blk(231, 130, 249, 144, ['Q3', 'MMBT3904']); wire((240, 144), (240, 148)); gnd(240, 148)
    text(c, X(241.5), Y(133), 'C', 6); text(c, X(241.5), Y(143.5), 'E', 6); text(c, X(232), Y(138), 'B', 6)
    wire((231, 137), (200, 137)); node(224, 137); node(212, 137)
    res(206, 137, 'R10'); wire((185, 137), (188, 137)); blk(188, 134, 198, 140, ['D6']); wire((198, 137), (200, 137))
    port(184, 137, 'GPIO6'); text(c, X(184), Y(141.5), 'PWR_HOLD', 6, col=GRAY, anchor='end'); net(199, 143.5, 'HOLD_ISO')
    wire((224, 137), (224, 143)); res(224, 149, 'R11', True); wire((224, 155), (224, 158)); gnd(224, 158)
    wire((212, 137), (212, 143)); res(212, 149, 'R12', True); wire((212, 155), (212, 160.2)); cap(212, 161, 'C3', left=True); wire((212, 161.8), (212, 166)); text(c, X(212), Y(169.5), 'DOCK5V', 7, True, RED, 'middle')
    text(c, X(226), Y(164), 'D4: GND → B', 6.5, col=GRAY)

    c.setStrokeColor(HexColor(RED)); c.setLineWidth(1.4); c.setFillColor(HexColor('#FBEDEA')); c.rect(X(15), Y(194), X(267), 20 * mm, stroke=1, fill=1)
    text(c, X(20), Y(182), '안전 규칙: A1의 USB-C를 꽂기 전에 배터리 커넥터를 뽑는다. Q2가 꺼져 있어도 내부 다이오드로 5 V가 배터리에 닿는다', 10, True, RED)
    text(c, X(20), Y(189), '외함에는 USB 구멍이 없다. 펌웨어는 뚜껑을 열고 올린다. 켜기: 원형 버튼 0.5초 또는 도크 펄스. 끄기: 펌웨어가 PWR_HOLD를 놓는다(2초 길게 누름, 자동 꺼짐, 리셋).', 8, col=NAVY)

def page_assembly(c, p: P):
    header(c, 'A01', '조립 순서 (분해 단면, Y = 중심, 3:1)')
    S, OX, OY = 3.0, 25, 82
    keep = en.keepouts(p)
    def part(fn, dz, col):
        v = View(c, OX, OY - dz * S, S)
        for poly in section_xz(getattr(en, fn)(p), p.c): v.poly(poly, col)
    def comp(name, dz, col, tcol='#FFFFFF'):
        v = View(c, OX, OY - dz * S, S)
        x0, y0, z0, x1, y1, z1 = keep[name].bounding_box()
        v.rect(x0, z0, x1, z1, fill=col, lw=0.4)
        if z1 - z0 > 2.5: v.text((x0 + x1) / 2, (z0 + z1) / 2 - 0.8, name, 7, True, tcol, 'middle')
    part('body', 0, '#D9E3E8')
    steps = [('① 상면 창', 0, p.z_win0), ('② 칸막이 격자', 4, p.z_a1_top), ('③ A1 (LED 면이 위)', 8, p.z_a1_0), ('④ 트레이 + 배터리 + SW2', 12, p.z_a2_top),
             ('⑤ A2 + 충전 모듈', 16, p.z_a2), ('⑥ 바닥 뚜껑, M2 나사 4개', 20, p.SKID)]
    part('window', 0, '#FFFFFF'); part('baffle', 4, '#9AA7AF'); comp('A1', 8, '#2E7D32')
    part('tray', 12, '#F2D7A0'); comp('배터리', 12, '#C9CED3', NAVY); comp('SW2', 12, '#7B3FA0')
    comp('A2', 16, '#00695C'); comp('충전 모듈', 16, '#1F5FA8'); comp('D1', 16, '#BA493B'); part('lid', 20, '#3A3F44')
    v0 = View(c, OX, OY, S)
    for label, dz, z in steps:
        v0.line(p.L + 1, z - dz + 0.6, p.L + 9, z - dz + 0.6, GRAY, 0.4, [2, 2]); v0.text(p.L + 10, z - dz, label, 9, True)
    notes(c, 190, 180, [
        ('넣는 순서', True, NAVY),
        '몸통을 뒤집어(윗면이 아래) 놓고 바닥 쪽에서 차례로 넣는다.',
        '그림은 조립된 방향(윗면이 위)으로, 부품을 아래로 벌려 그렸다.',
        '① 상면 창 → ② 격자 → ③ A1 → ④ 트레이+배터리+SW2 → ⑤ A2 → ⑥ 뚜껑',
        '',
        ('모서리 깎기 (보스를 지나가기 위한 값)', True, NAVY),
        f'상면 창 {p.WIN_CHAMFER:.1f} / 격자 {p.WIN_CHAMFER:.1f} / A1 없음 / 트레이 {p.TRAY_CHAMFER:.1f} / A2 앞쪽 {p.A2_CHAMFER:.1f}',
        '',
        ('주의', True, RED),
        '배터리는 트레이에 Y 방향으로 밀어 넣은 뒤 함께 넣는다.',
        'A1의 9선, S1의 2선, SW2의 2선, P1·P2 선은 A2 앞쪽 2.0 통로로 지나간다.',
        '충전 모듈은 캡톤 테이프 위에 폼테이프로 맨 마지막에 붙인다.',
        'SW2를 트레이 주머니에 끼우고 전선 2가닥을 홈으로 빼낸 뒤 넣는다.',
        '배터리 커넥터는 뚜껑을 닫기 직전에 꽂는다. USB를 꽂을 때는 먼저 뽑는다.',
        f'가정: A1 높이 {p.A1_H:.1f}, LED 피치 {p.LED_PITCH:.1f}, S1 납땜 높이 {p.S1_SOLDER:.1f}',
    ], size=8, step=5.6)

def build_pdf(p: P, path):
    _TEXTS.clear()
    c = canvas.Canvas(str(path), pagesize=(PW, PH))
    c.setTitle('CUBE SPACE 큐브 도면 CB-35 Rev E')
    for fn in (page_stack, page_bottom, page_perfboard, page_schematic, page_assembly):
        fn(c, p); c.showPage()
    from work.matrix_product_photo import design_photo_page
    design_photo_page(c, PW, PH)
    c.showPage()
    c.save()

def missing_glyphs():
    """마지막 build_pdf에서 쓴 글자 중 KR 폰트에 없는 것."""
    if not _TEXTS:
        import tempfile; build_pdf(P(), Path(tempfile.mkdtemp()) / 'x.pdf')
    face = pdfmetrics.getFont('KR').face
    return {ch for s in _TEXTS for ch in s if ch != ' ' and ord(ch) not in face.charToGlyph}
