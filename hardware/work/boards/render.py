"""만능기판 납땜 도면(SVG)과 표(Markdown·CSV). 입력은 perf.Board.
면 A 그림은 면 A를 바깥에서 본 실제 모습(c 오른쪽, r 위). 면 B 그림은 board.flip이 'c'면 열을, 'r'이면 행을 뒤집는다."""
import csv, html, math
from work.boards import perf
from work.boards.perf import PITCH, PKG

S = 12.0                     # mm당 화소
NETCOL = ['#c0392b', '#2471a3', '#1e8449', '#b9770e', '#7d3c98', '#117a65', '#a04000', '#2e4053', '#d35400', '#1f618d',
          '#239b56', '#af601a', '#6c3483', '#148f77', '#922b21', '#1a5276', '#7e5109', '#4a235a', '#0e6655', '#5b2c6f']
FIXED = {'GND': '#111111', 'V3': '#c0392b', '3V3S': '#c0392b', '3V3M': '#e74c3c', '+5V_LED': '#d35400', '+5V_STRIP': '#e67e22',
         'P5V_IN': '#a04000', 'VBAT': '#cb4335', 'V5_A1': '#e67e22', 'DOCK5V': '#ca6f1e', 'BUS5V': '#ca6f1e'}


def net_color(b, net):
    if net in FIXED:
        return FIXED[net]
    nets = sorted(b.nets)
    return NETCOL[nets.index(net) % len(NETCOL)] if net in nets else '#555'


def esc(s):
    return html.escape(str(s))


class View:
    """면 하나의 그림 좌표 변환. 기판 mm → 화소."""
    def __init__(self, b, face, ox, oy, scale=None):
        self.b, self.face, self.ox, self.oy = b, face, ox, oy
        self.S = scale or S
        self.w = (b.cols - 1) * PITCH + 2 * 2.5
        self.h = (b.rows - 1) * PITCH + 2 * 2.5

    def xy(self, x, y):
        b = self.b
        X, Y = x + 2.5, y + 2.5                               # 구멍 (0,0) 중심이 테두리에서 2.5 mm
        W, H = self.w, self.h
        if self.face == 'B' and b.flip == 'c':
            X = W - X
        if not (self.face == 'B' and b.flip == 'r'):
            Y = H - Y                                         # r이 위로
        return self.ox + X * self.S, self.oy + Y * self.S

    def rect(self, r):
        (x0, y0), (x1, y1) = self.xy(r[0], r[1]), self.xy(r[2], r[3])
        return min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)


def _label_for(p, n):
    if p.pkg in ('WIRE', 'JOINT', 'VIA'):
        return ''
    return n.replace('GPIO', 'G')


def svg_face(b, face, ox, oy, title, scale=None, numbers=None):
    """numbers: 전선 → 번호. 피복선 가운데에 번호를 적어 전선표와 맞춘다."""
    v = View(b, face, ox, oy, scale)
    S = v.S
    out = []
    W, H = v.w * S, v.h * S
    out.append(f'<text x="{ox}" y="{oy - 30}" font-size="20" font-weight="700" fill="#1b2631">{esc(title)}</text>')
    out.append(f'<rect x="{ox}" y="{oy}" width="{W:.1f}" height="{H:.1f}" rx="6" fill="#e8f0e8" stroke="#2e4a3e" stroke-width="2"/>')
    for face_, c0, r0, c1, r1, why in b.keepout:
        x, y, w, h = v.rect((c0 * PITCH, r0 * PITCH, c1 * PITCH, r1 * PITCH))
        dash = '' if face_ == face else ' stroke-dasharray="6 4"'
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#f5b7b1" fill-opacity="0.35" stroke="#c0392b"{dash}/>')
        out.append(f'<text x="{x + 4:.1f}" y="{y + 16:.1f}" font-size="12" fill="#922b21">{esc(why)}</text>')
    # 열·행 번호
    for c in range(b.cols):
        x, _ = v.xy(c * PITCH, 0)
        out.append(f'<text x="{x:.1f}" y="{oy - 8}" font-size="12" text-anchor="middle" fill="#566573">{c}</text>')
        out.append(f'<text x="{x:.1f}" y="{oy + H + 18}" font-size="12" text-anchor="middle" fill="#566573">{c}</text>')
    for r in range(b.rows):
        _, y = v.xy(0, r * PITCH)
        out.append(f'<text x="{ox - 8}" y="{y + 4:.1f}" font-size="12" text-anchor="end" fill="#566573">{r}</text>')
        out.append(f'<text x="{ox + W + 8}" y="{y + 4:.1f}" font-size="12" fill="#566573">{r}</text>')
    pins = perf.pin_holes(b)
    net_of = {m: n for n, ms in b.nets.items() for m in ms}
    hole_net = {h: net_of.get(m) for m, h in pins.items()}
    # 구멍
    for c in range(b.cols):
        for r in range(b.rows):
            x, y = v.xy(c * PITCH, r * PITCH)
            if (c, r) in b.removed:
                out.append(f'<path d="M{x - 6:.1f} {y - 6:.1f}L{x + 6:.1f} {y + 6:.1f}M{x - 6:.1f} {y + 6:.1f}L{x + 6:.1f} {y - 6:.1f}" stroke="#aab7b8" stroke-width="2"/>')
                continue
            fill = '#d4ac0d' if (c, r) in hole_net else '#f4f6f6'
            stroke = '#7d6608' if (c, r) in hole_net else '#aab7b8'
            if (c, r) in b.reserved:
                fill, stroke = '#bfc9ca', '#717d7e'
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{0.8 * S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="1"/>')
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{0.45 * S:.1f}" fill="#fdfefe" stroke="#7f8c8d" stroke-width="0.6"/>')
            if (c, r) in b.free_ok:
                out.append(f'<text x="{x:.1f}" y="{y + 4:.1f}" font-size="11" font-weight="700" text-anchor="middle" fill="#c0392b">×</text>')
    # 다른 면 부품(점선), 이 면 부품(채움)
    for other in (True, False):
        for p in b.parts:
            if p.pkg in ('WIRE', 'JOINT'):
                continue
            for f, kind, r, hgt in perf.footprints(p):
                if (f != face) != other or kind.startswith('lead'):
                    continue
                x, y, w, h = v.rect(r)
                if kind == 'body':
                    if other:
                        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="none" stroke="#7f8c8d" stroke-dasharray="5 4" stroke-width="1.2"/>')
                    else:
                        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="#2c3e50" fill-opacity="0.82" stroke="#17202a"/>')
                elif kind.startswith('term') and not other:
                    out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#d5dbdb" stroke="#566573" stroke-width="0.8"/>')
    # 전선: 다른 면은 옅게
    for other in (True, False):
        for w in b.wires:
            if (w.face != face) != other:
                continue
            pts = [v.xy(*perf.hole_mm(h)) for h in w.path]
            d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
            col = net_color(b, w.net)
            if other:
                out.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-opacity="0.35" stroke-width="2" stroke-dasharray="4 4"/>')
            elif w.kind == 'bridge':
                out.append(f'<path d="{d}" fill="none" stroke="#7b7d7d" stroke-width="{1.4 * S:.1f}" stroke-linecap="round" stroke-opacity="0.85"/>')
            elif w.kind == 'bare':
                out.append(f'<path d="{d}" fill="none" stroke="#7b7d7d" stroke-width="4" stroke-linecap="round"/>')
            else:
                out.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
    for w in b.wires:            # 전선 번호(이 면 피복선만)
        n = (numbers or {}).get(id(w))
        if n is None or w.face != face or w.kind != 'ins':
            continue
        segs = perf.segments(w)
        a, c = max(segs, key=lambda st: math.dist(*st))
        x, y = v.xy((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{0.62 * S:.1f}" fill="#ffffff" stroke="{net_color(b, w.net)}" stroke-width="2"/>')
        out.append(f'<text x="{x:.1f}" y="{y + 0.27 * S:.1f}" font-size="{0.72 * S:.1f}" font-weight="700" text-anchor="middle" fill="#17202a">{n}</text>')
    # 부품 이름·핀 이름·극성
    for p in b.parts:
        if p.pkg in ('WIRE', 'JOINT'):
            continue
        fps = perf.footprints(p)
        body = next((r for f, k, r, _ in fps if k == 'body'), None)
        on = p.face == face
        if body:
            x, y, w, h = v.rect(body)
            col = '#ffffff' if on else '#566573'
            out.append(f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + 5:.1f}" font-size="{13 if on else 11}" font-weight="700" text-anchor="middle" fill="{col}">{esc(p.ref)}</text>')
        if on:
            for n, hole in p.pins.items():
                lab = _label_for(p, n)
                if not lab:
                    continue
                hx, hy = v.xy(*perf.hole_mm(hole))
                out.append(f'<text x="{hx + 8:.1f}" y="{hy - 8:.1f}" font-size="11" font-weight="700" fill="#b03a2e">{esc(lab)}</text>')
    # 전선 자리 이름
    for p in b.parts:
        if p.pkg != 'WIRE':
            continue
        hole = p.pins['']
        hx, hy = v.xy(*perf.hole_mm(hole))
        out.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{0.95 * S:.1f}" fill="none" stroke="#117a65" stroke-width="2.5"/>')
        dy = 1.75 * S if (hole[0] + hole[1]) % 2 == 0 else -1.15 * S
        lab = p.ref.removeprefix('J_')
        fs = max(9, 0.85 * S)
        tw = 0.62 * fs * len(lab)
        out.append(f'<rect x="{hx - tw / 2 - 2:.1f}" y="{hy + dy - fs * 0.85:.1f}" width="{tw + 4:.1f}" height="{fs * 1.1:.1f}" '
                   f'rx="2" fill="#ffffff" fill-opacity="0.85"/>')
        out.append(f'<text x="{hx:.1f}" y="{hy + dy:.1f}" font-size="{fs:.1f}" font-weight="700" text-anchor="middle" '
                   f'fill="#0e6655">{esc(lab)}</text>')
    return '\n'.join(out), W, H


def numbering(b):
    """전선표 순서대로 1부터 번호. 피복선·맨선·납 다리 모두 같은 번호 줄을 쓴다."""
    return {id(w): i + 1 for i, w in enumerate(b.wires)}


def svg(b, title, notes=(), scale=None):
    nums = numbering(b)
    ga, wa, ha = svg_face(b, 'A', 60, 80, f'{b.face_names["A"]}', scale, nums)
    gap = 90
    if wa > 900:      # 긴 기판은 위아래로
        gb, wb, hb = svg_face(b, 'B', 60, 80 + ha + gap + 40, f'{b.face_names["B"]}', scale, nums)
        W, H = 60 + max(wa, wb) + 80, 80 + ha + gap + 40 + hb + 80
    else:
        gb, wb, hb = svg_face(b, 'B', 60 + wa + gap, 80, f'{b.face_names["B"]}', scale, nums)
        W, H = 60 + wa + gap + wb + 80, 80 + max(ha, hb) + 80
    ny = H - 30
    note_svg = []
    for i, t in enumerate(notes):
        note_svg.append(f'<text x="60" y="{H + 20 * i:.1f}" font-size="14" fill="#1b2631">{esc(t)}</text>')
    H += 20 * len(notes) + 10
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}" '
            f'font-family="Apple SD Gothic Neo, Malgun Gothic, Noto Sans KR, sans-serif">'
            f'<rect width="100%" height="100%" fill="#ffffff"/>'
            f'<text x="60" y="32" font-size="24" font-weight="700" fill="#1b2631">{esc(title)}</text>')
    return head + ga + gb + '\n'.join(note_svg) + '</svg>'


def parts_rows(b):
    net_of = {m: n for n, ms in b.nets.items() for m in ms}
    rows = []
    for p in b.parts:
        if p.pkg in ('WIRE', 'JOINT'):
            continue
        pins = ', '.join(f'{n}→({h[0]},{h[1]}) {net_of.get(perf.pin_name(p, n), "")}' for n, h in p.pins.items())
        rows.append((p.ref, p.value, p.pkg, b.face_names[p.face].split(' ')[0], pins, p.note))
    return rows


def wire_rows(b):
    """(번호, 넷, 경로, 면, 종류, 길이 mm). 번호는 도면의 동그라미 번호와 같다."""
    rows = []
    kind = {'ins': 'AWG30 피복선', 'bare': '맨선(대각 이웃)', 'bridge': '맨선(가로·세로 이웃)'}
    bars = {p.pins[''] for p in b.parts if p.pkg in ('JOINT', 'WIRE') and p.value in ('모선', '전선') and not p.entry}
    for i, w in enumerate(b.wires, 1):
        path = ' → '.join(f'({h[0]:g},{h[1]:g})' for h in w.path)
        k = kind[w.kind]
        if w.kind == 'bridge' and w.face == 'A' and set(w.path) <= bars:
            k = '모선(AWG20 단선 맨선)'
        rows.append((i, w.net, path, b.face_names[w.face].split('(')[0].strip(), k, f'{perf.wire_length(w):.1f}'))
    return rows


def md_table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    out += ['| ' + ' | '.join(str(c).replace('|', '/') for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def write_csv(path, head, rows):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
