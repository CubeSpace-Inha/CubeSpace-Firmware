"""2.54 mm 만능기판 공통 모형: 부품을 실물 치수 사각형으로 놓고 겹침·SOT-23 방향·전선 간격·연결을 검사한다.

기판 좌표: 구멍 (c, r)의 중심은 (c·2.54, r·2.54) mm. 면 A의 바깥 법선을 +z로 둔 오른손 좌표다(면 B는 −z).
그래서 c를 오른쪽, r을 위로 그린 그림이 면 A를 바깥에서 본 실제 모습이고, 면 B 그림은 r을 아래로 뒤집어 그린다.
치수는 데이터시트 최대값(근거는 PKG 주석). 패드 지름은 실측 전이라 1.5(최소)~1.8(최대)로 본다.
검사 결과는 문제 문장 목록이다. 빈 목록이면 통과."""
from dataclasses import dataclass, field
import itertools, math

PITCH = 2.54
PAD_MIN, PAD_MAX = 1.5, 1.8
LEAD = 0.5          # 스루홀 다리가 몸체 쪽 면에서 구멍 가운데를 차지하는 자리(다리 지름)

# 'chip'은 이웃한 두 패드 사이의 칩(L 전체 길이, W 폭, T 단자 길이), 'sod'는 몸체 L·W 밖으로 다리가 HE까지,
# 'sot'는 SOT-23(D 몸체 길이, E 몸체 폭, HE 다리 끝 폭, b 다리 폭, e 1·2번 간격), 'axial'은 눕힌 원통(L, D),
# 'radial'은 세운 부품(L×W), 'box'·'module'은 Part.box 사각형.
# 평면 치수는 공칭 + 0.05(손으로 놓을 때 ±0.2 mm는 패드 안에서 밀어 맞춘다), 높이는 최대값.
PKG = {
    '0805': dict(kind='chip', L=2.05, W=1.30, T=0.45, H=0.6),        # 2.0×1.25 공칭
    '1210': dict(kind='chip', L=3.25, W=2.55, T=0.65, H=2.8),        # CL32A107MQVNNWE 3.2×2.5, 두께 ≤ 2.8
    'SOD123': dict(kind='sod', L=2.75, W=1.60, HE=3.70, b=0.60, H=1.35),  # 1N4148W-7-F 몸체 2.7×1.55, 전체 3.65
    'SOD123W': dict(kind='sod', L=2.65, W=1.75, HE=3.55, b=0.95, H=1.1),  # PMEG2010ER 몸체 2.6×1.7, 전체 3.5, 높이 ≤ 1.1
    'SOT23-ON': dict(kind='sot', D=2.95, E=1.35, HE=2.45, b=0.49, e=1.90, H=1.11),  # onsemi CASE 318 공칭 2.9×1.3, HE 2.4
    'SOT23-AO': dict(kind='sot', D=2.95, E=1.65, HE=2.85, b=0.49, e=1.90, H=1.25),  # AO3401A 2.9×1.6, 전체 2.8
    'R-1/4W': dict(kind='axial', L=6.8, D=2.5),        # 수입 검사 한도 몸체 ≤ 6.8
    'R-SMALL': dict(kind='axial', L=3.4, D=1.9),       # RNMF14FTC200K Ø1.78×3.30, MFR25SFBE52 Ø1.9×3.4
    'DO-41': dict(kind='axial', L=5.2, D=2.7),
    'LED3': dict(kind='radial', L=3.6, W=3.6, H=5.3),  # TSAL4400 T-1
    'TO92-FLAT': dict(kind='box', H=4.2),
    'FLAT': dict(kind='box', H=2.5),                   # 다리를 꺾어 눕힌 부품. 몸체는 Part.box
    'DIP': dict(kind='box', H=5.33),
    'MODULE': dict(kind='module', H=5.0),
    'WIRE': dict(kind='wire', D=1.2),                  # 피복 외경 한도. 들어오는 면에 자리를 차지
    'JOINT': dict(kind='wire', D=0.0),                 # 전선 없이 납으로만 잇는 자리
    'VIA': dict(kind='via', D=0.8),                    # 피복선이 빈 구멍을 지나 다른 면으로 넘어가는 자리(납땜 없음)
}


@dataclass(frozen=True)
class Part:
    ref: str
    value: str
    pkg: str
    face: str                  # 몸체가 놓이는 면 'A' | 'B'. 'WIRE'·'JOINT'는 납땜하는 면
    pins: dict                 # 핀 이름 → (c, r). SOT는 1·2·3번 순서, 3번 값은 납으로 잇는 패드
    h: float | None = None     # 높이 덮어쓰기
    entry: str = ''            # 'WIRE': 전선이 들어오는 면('A'|'B'). 비우면 납땜 면에 얹음
    box: tuple | None = None   # 'box'·'module': 몸체 사각형 (c0, r0, c1, r1) 구멍 단위
    note: str = ''


@dataclass(frozen=True)
class Wire:
    net: str
    path: tuple                # 구멍 (c, r)의 줄. 꺾이는 점도 구멍 위
    face: str
    kind: str = 'ins'          # 'ins' 피복선 | 'bare' 맨선(이웃 구멍) | 'bridge' 납 다리(가로·세로 이웃)


@dataclass
class Board:
    name: str
    cols: int
    rows: int
    parts: list
    nets: dict                 # 넷 → {'부품.핀' 또는 전선 자리 이름}
    wires: list
    limits: dict               # 면별 높이 한도 mm
    removed: frozenset = frozenset()
    reserved: frozenset = frozenset()
    zones: list = field(default_factory=list)     # [(면, c0, r0, c1, r1, 높이 한도, 이유)] 면 한도를 덮어씀
    keepout: list = field(default_factory=list)   # [(면, c0, r0, c1, r1, 이유)] 부품·다리·전선 금지
    free_ok: frozenset = frozenset()              # 넷 없이 비워 두는 구멍(SOT 3번 반대 패드 등)
    wire_od: float = 0.6       # 기판 위 피복선 외경
    min_bend: float = 0.4      # 눕힌 원통 부품의 몸체 끝~구멍 중심 최소 거리(다리 굽힘)
    flip: str = 'c'            # 면 B 그림에서 뒤집는 축: 'c' 열(좌우), 'r' 행(위아래)
    face_names: dict = field(default_factory=lambda: {'A': '면 A', 'B': '면 B'})


def is_hole(h):
    return float(h[0]).is_integer() and float(h[1]).is_integer()


def pin_name(p, n):
    return f'{p.ref}.{n}' if n else p.ref


def hole_mm(h):
    return h[0] * PITCH, h[1] * PITCH


def _sq(x, y, s):
    return (x - s / 2, y - s / 2, x + s / 2, y + s / 2)


def _axis_box(cx, cy, u, n, s0, s1, t0, t1):
    """u(길이 방향)·n(폭 방향) 단위 벡터로 잡은 사각형을 기판 좌표 사각형으로."""
    xs = [cx + s * u[0] + t * n[0] for s in (s0, s1) for t in (t0, t1)]
    ys = [cy + s * u[1] + t * n[1] for s in (s0, s1) for t in (t0, t1)]
    return (min(xs), min(ys), max(xs), max(ys))


def sot_geometry(p, k=None):
    """SOT-23의 몸체·다리 사각형(mm)과 3번 다리 쪽 두 패드. 위에서 본 1·2·3번은 반시계 순서라,
    면 A(+z)에 놓이면 3번은 1→2 방향을 반시계로 90° 돌린 쪽, 면 B면 시계 방향 쪽에 온다."""
    k = k or PKG[p.pkg]
    (n1, p1), (n2, p2), (n3, _) = list(p.pins.items())
    u = (p2[0] - p1[0], p2[1] - p1[1])
    n = (-u[1], u[0]) if p.face == 'A' else (u[1], -u[0])
    cands = ((p1[0] + n[0], p1[1] + n[1]), (p2[0] + n[0], p2[1] + n[1]))
    cx = ((p1[0] + p2[0]) / 2 + n[0] / 2) * PITCH                 # 몸체 중심은 두 줄의 한가운데
    cy = ((p1[1] + p2[1]) / 2 + n[1] / 2) * PITCH
    box = lambda s0, s1, t0, t1: _axis_box(cx, cy, u, n, s0, s1, t0, t1)
    b2, e2 = k['b'] / 2, k['e'] / 2
    body = box(-k['D'] / 2, k['D'] / 2, -k['E'] / 2, k['E'] / 2)
    feet = {n1: box(-e2 - b2, -e2 + b2, -k['HE'] / 2, -k['E'] / 2),
            n2: box(e2 - b2, e2 + b2, -k['HE'] / 2, -k['E'] / 2),
            n3: box(-b2, b2, k['E'] / 2, k['HE'] / 2)}
    return body, feet, cands


def footprints(p):
    """부품이 면에 차지하는 사각형: [(면, 종류, 사각형 mm, 높이)]. 종류 'body', 'term:핀'(SMD 단자),
    'lead:핀'(스루홀 다리가 몸체 쪽 면에서 구멍을 차지), 'wire'(들어오는 전선 피복)."""
    k = PKG.get(p.pkg, {})
    kind = k.get('kind', 'module')
    hs = list(p.pins.values())
    out = []
    if kind in ('chip', 'sod'):
        a, b = hs
        u = (b[0] - a[0], b[1] - a[1])
        n = (-u[1], u[0])
        cx, cy = (a[0] + b[0]) / 2 * PITCH, (a[1] + b[1]) / 2 * PITCH
        if kind == 'chip':
            core, t0, t1, w = k['L'] / 2 - k['T'], k['L'] / 2 - k['T'], k['L'] / 2, k['W']
        else:
            core, t0, t1, w = k['L'] / 2, k['L'] / 2, k['HE'] / 2, k['b']
        out.append((p.face, 'body', _axis_box(cx, cy, u, n, -core, core, -k['W'] / 2, k['W'] / 2), p.h or k['H']))
        (na, _), (nb, _) = list(p.pins.items())
        out.append((p.face, f'term:{na}', _axis_box(cx, cy, u, n, -t1, -t0, -w / 2, w / 2), 0))
        out.append((p.face, f'term:{nb}', _axis_box(cx, cy, u, n, t0, t1, -w / 2, w / 2), 0))
    elif kind == 'sot':
        body, feet, _ = sot_geometry(p, k)
        out.append((p.face, 'body', body, p.h or k['H']))
        out += [(p.face, f'term:{n}', r, 0) for n, r in feet.items()]
    elif kind == 'axial':
        a, b = hs
        u = (b[0] - a[0], b[1] - a[1])
        ln = math.hypot(*u)
        u = (u[0] / ln, u[1] / ln)
        n = (-u[1], u[0])
        cx, cy = (a[0] + b[0]) / 2 * PITCH, (a[1] + b[1]) / 2 * PITCH
        out.append((p.face, 'body', _axis_box(cx, cy, u, n, -k['L'] / 2, k['L'] / 2, -k['D'] / 2, k['D'] / 2), p.h or k['D']))
    elif kind == 'radial':
        cx = sum(h[0] for h in hs) / len(hs) * PITCH
        cy = sum(h[1] for h in hs) / len(hs) * PITCH
        out.append((p.face, 'body', (cx - k['L'] / 2, cy - k['W'] / 2, cx + k['L'] / 2, cy + k['W'] / 2), p.h or k['H']))
    elif kind in ('box', 'module'):
        c0, r0, c1, r1 = p.box
        out.append((p.face, 'body', (c0 * PITCH, r0 * PITCH, c1 * PITCH, r1 * PITCH), p.h or k.get('H', 0)))
    if kind in ('axial', 'radial', 'box', 'module'):
        out += [(p.face, f'lead:{n}', _sq(*hole_mm(h), LEAD), 0) for n, h in p.pins.items()]
    if kind == 'wire' and p.entry and k['D']:
        out.append((p.entry, 'wire', _sq(*hole_mm(hs[0]), k['D']), 0))
    if kind == 'via':
        out += [(f, 'wire', _sq(*hole_mm(hs[0]), k['D']), 0) for f in ('A', 'B')]
    return out


def _overlap(a, b, eps=1e-6):
    return a[0] < b[2] - eps and b[0] < a[2] - eps and a[1] < b[3] - eps and b[1] < a[3] - eps


def _dist_point_rect(pt, r):
    dx = max(r[0] - pt[0], 0, pt[0] - r[2])
    dy = max(r[1] - pt[1], 0, pt[1] - r[3])
    return math.hypot(dx, dy)


def _seg_point(a, b, pt):
    dx, dy = b[0] - a[0], b[1] - a[1]
    den = dx * dx + dy * dy
    t = max(0., min(1., ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / den)) if den else 0.
    return math.hypot(pt[0] - a[0] - t * dx, pt[1] - a[1] - t * dy)


def _seg_rect(a, b, r):
    """선분이 사각형 안쪽을 지나는가(경계에 닿기만 하는 것은 아님)."""
    lo, hi = 0., 1.
    for ax in (0, 1):
        d = b[ax] - a[ax]
        if abs(d) < 1e-9:
            if not r[ax] < a[ax] < r[ax + 2]:
                return False
        else:
            t1, t2 = (r[ax] - a[ax]) / d, (r[ax + 2] - a[ax]) / d
            lo, hi = max(lo, min(t1, t2)), min(hi, max(t1, t2))
    return hi - lo > 1e-6


def _cross(a, b, c, d):
    def orient(p, q, s):
        return (q[0] - p[0]) * (s[1] - p[1]) - (q[1] - p[1]) * (s[0] - p[0])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    return o1 * o2 < -1e-9 and o3 * o4 < -1e-9


def _seg_seg(a, b, c, d):
    """교차하지 않는 두 선분 사이 최단 거리."""
    return min(_seg_point(a, b, c), _seg_point(a, b, d), _seg_point(c, d, a), _seg_point(c, d, b))


def _cross_point(a, b, c, d):
    den = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
    t = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / den
    return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])


def _trim(s, t, w):
    """구멍에서 끝나는 쪽 0.6 mm는 패드 위 납땜 구간이라 몸체 검사에서 뺀다."""
    L = math.hypot(t[0] - s[0], t[1] - s[1])
    if L < 1e-9:
        return s, t
    ux, uy = (t[0] - s[0]) / L, (t[1] - s[1]) / L
    a = 0.6 if L > 1.3 else L / 2
    hs = {hole_mm(h) for h in w.path if is_hole(h)}
    s2 = (s[0] + ux * a, s[1] + uy * a) if s in hs else s
    t2 = (t[0] - ux * a, t[1] - uy * a) if t in hs else t
    return s2, t2


def segments(w):
    pts = [hole_mm(h) for h in w.path]
    return list(zip(pts, pts[1:]))


def pin_holes(b):
    return {pin_name(p, n): h for p in b.parts for n, h in p.pins.items()}


def limit_at(b, face, rect):
    """사각형이 걸치는 구역 중 가장 낮은 높이 한도."""
    lim = b.limits.get(face, math.inf)
    for f, c0, r0, c1, r1, h, _ in b.zones:
        if f == face and _overlap(rect, (c0 * PITCH, r0 * PITCH, c1 * PITCH, r1 * PITCH)):
            lim = min(lim, h)
    return lim


def check(b):
    """기판 하나를 검사해 문제 문장 목록을 돌려준다."""
    errs = []
    pins = pin_holes(b)
    net_of = {}
    for net, members in b.nets.items():
        for m in members:
            if m not in pins:
                errs.append(f'{net}: 없는 핀 {m}')
            elif m in net_of:
                errs.append(f'{m}: 넷 둘({net_of[m]}, {net})')
            net_of[m] = net
    errs += [f'{m}: 넷 없음' for m in pins if m not in net_of]
    hole_net = {}
    for m, h in pins.items():
        if not (0 <= h[0] < b.cols and 0 <= h[1] < b.rows) or h in b.removed or h in b.reserved:
            errs.append(f'{m}: 쓸 수 없는 구멍 {h}')
        if m in net_of and hole_net.setdefault(h, net_of[m]) != net_of[m]:
            errs.append(f'{h}: 다른 넷이 한 구멍({hole_net[h]}, {net_of[m]})')
    solid = {}                 # 한 구멍에 꽂히는 다리·관통 전선은 하나
    for p in b.parts:
        if PKG.get(p.pkg, {}).get('kind') in ('chip', 'sod', 'sot') or p.pkg == 'JOINT':
            continue
        for n, h in p.pins.items():
            solid.setdefault(h, []).append(pin_name(p, n))
    errs += [f'{h}: 다리·전선 둘 이상 {u}' for h, u in solid.items() if len(u) > 1]
    used_holes = set(pins.values()) | {h for w in b.wires for h in w.path}
    for h in b.free_ok & used_holes:
        errs.append(f'{h}: 비워 둘 구멍에 핀·전선이 있음')
    for p in b.parts:          # SOT-23 3번 다리
        if PKG.get(p.pkg, {}).get('kind') != 'sot':
            continue
        (n1, h1), (n2, h2), (n3, h3) = list(p.pins.items())
        if abs(h1[0] - h2[0]) + abs(h1[1] - h2[1]) != 1:
            errs.append(f'{p.ref}: 1·2번이 이웃 패드가 아님')
            continue
        _, _, cands = sot_geometry(p)
        if h3 not in cands:
            errs.append(f'{p.ref}: 3번({n3}) {h3}은 실물 방향과 반대쪽(면 {p.face}에서 3번은 {cands[0]}·{cands[1]} 사이)')
            continue
        other = cands[1] if h3 == cands[0] else cands[0]
        if other in hole_net and hole_net[other] != hole_net.get(h3):
            errs.append(f'{p.ref}: 3번 반대 패드 {other}가 다른 넷 {hole_net[other]}')
        elif other not in hole_net and other not in b.free_ok:
            errs.append(f'{p.ref}: 3번 반대 패드 {other}를 free_ok로 비워 두지 않음')
    fps = [(p, f) for p in b.parts for f in footprints(p)]
    def same_net(pa, ka, pb_, kb):
        pa_n = net_of.get(pin_name(pa, ka.split(':', 1)[1])) if ':' in ka else None
        pb_n = net_of.get(pin_name(pb_, kb.split(':', 1)[1])) if ':' in kb else None
        return pa_n is not None and pa_n == pb_n
    for (pa, (fa, ka, ra, _)), (pb_, (fb, kb, rb, _)) in itertools.combinations(fps, 2):
        if pa is pb_ or fa != fb or not _overlap(ra, rb):
            continue
        kinds = {ka.split(':')[0], kb.split(':')[0]}
        if kinds == {'term', 'lead'} and same_net(pa, ka, pb_, kb):
            continue           # 같은 넷 패드 위 SMD 단자와 스루홀 다리는 허용. 단자끼리 겹치면 얹히므로 안 됨
        errs.append(f'면 {fa}: {pa.ref} {ka}와 {pb_.ref} {kb}가 겹침')
    holes_mm = {h: hole_mm(h) for h in hole_net}
    for p in b.parts:          # SMD 단자는 제 패드에 걸치고, 다른 넷 패드에서 떨어진다
        if PKG.get(p.pkg, {}).get('kind') not in ('chip', 'sod', 'sot'):
            continue
        sot3 = list(p.pins)[2] if PKG[p.pkg]['kind'] == 'sot' else None
        for face, kind, r, _ in footprints(p):
            if not kind.startswith('term'):
                continue
            n = kind[5:]
            own = p.pins[n]
            if n != sot3 and _dist_point_rect(hole_mm(own), r) > PAD_MIN / 2 - 0.25:
                errs.append(f'{p.ref}.{n}: 단자가 제 패드 {own}에 0.25 mm 이상 걸치지 않음')
            for h, xy in holes_mm.items():
                if h != own and hole_net[h] != net_of.get(pin_name(p, n)) and _dist_point_rect(xy, r) < PAD_MAX / 2 + 0.2:
                    errs.append(f'{p.ref}.{n}: 다른 넷 패드 {h}({hole_net[h]})와 0.2 mm 안')
    edge = (-0.5 * PITCH - 0.25, -0.5 * PITCH - 0.25, (b.cols - 0.5) * PITCH + 0.25, (b.rows - 0.5) * PITCH + 0.25)
    for p, (f, kind, r, _) in fps:     # 기판 밖으로 나간 몸체(0.25 mm까지는 모서리 깎기 오차로 봄)
        if kind == 'body' and p.pkg not in ('WIRE', 'JOINT') and (r[0] < edge[0] or r[1] < edge[1] or r[2] > edge[2] or r[3] > edge[3]):
            errs.append(f'{p.ref}: 몸체가 기판 밖으로 나감')
    for p in b.parts:          # 높이
        for face, kind, r, hgt in footprints(p):
            if kind == 'body' and hgt > limit_at(b, face, r) + 1e-9:
                errs.append(f'{p.ref}: 면 {face} 높이 {hgt} > 한도 {limit_at(b, face, r)}')
    for p in b.parts:          # 눕힌 원통 부품의 다리 굽힘
        k = PKG.get(p.pkg, {})
        if k.get('kind') == 'axial':
            a, c = list(p.pins.values())
            span = math.hypot(a[0] - c[0], a[1] - c[1]) * PITCH
            if (span - k['L']) / 2 < b.min_bend - 1e-9:
                errs.append(f'{p.ref}: 다리 굽힘 여유 {(span - k["L"]) / 2:.2f} < {b.min_bend}')
    for face, c0, r0, c1, r1, why in b.keepout:
        zr = (c0 * PITCH, r0 * PITCH, c1 * PITCH, r1 * PITCH)
        for p, (f, kind, r, _) in fps:
            if (f == face and _overlap(r, zr)) or (kind.startswith('lead') and _overlap(r, zr)):
                errs.append(f'{p.ref} {kind}: 면 {face} 금지 영역({why})')
        for w in b.wires:
            if w.face == face and any(_seg_rect(s, t, zr) or (zr[0] < s[0] < zr[2] and zr[1] < s[1] < zr[3])
                                      for s, t in segments(w)):
                errs.append(f'{w.net} {w.path}: 면 {face} 금지 영역({why})')
        for p in b.parts:      # 전선 자리·접합점은 p.face 쪽에 납 덩어리가 생긴다
            if p.pkg in ('WIRE', 'JOINT') and p.face == face:
                x, y = hole_mm(p.pins[''])
                if zr[0] < x < zr[2] and zr[1] < y < zr[3]:
                    errs.append(f'{p.ref}: 면 {face} 금지 영역에 납땜({why})')
    bodies = [(f, r, h, p.ref) for p, (f, kind, r, h) in fps if kind == 'body']
    modules = {p.ref for p in b.parts if PKG.get(p.pkg, {}).get('kind') == 'module'}   # 모듈 위로는 전선 금지
    posts = {'A': set(), 'B': set()}   # 면 위로 선 다리(스루홀 다리, 들어오는 전선, 통과 구멍)
    for p, (f, kind, r, _) in fps:
        if kind.startswith('lead') or kind == 'wire':
            posts[f] |= {h for h in p.pins.values()}
    for w in b.wires:
        if not (is_hole(w.path[0]) and is_hole(w.path[-1])):
            errs.append(f'{w.net} {w.path}: 전선 양 끝은 구멍이어야 함')
        for i, h in enumerate(w.path):
            if not is_hole(h):
                continue                       # 구멍 사이 통로에서 꺾는 점
            if hole_net.get(h) not in (w.net, None):
                errs.append(f'{w.net} {w.path}: 구멍 {h}는 {hole_net.get(h)}')
            elif h not in hole_net and i in (0, len(w.path) - 1):
                errs.append(f'{w.net} {w.path}: 끝 구멍 {h}가 넷에 없음(접합점으로 넣을 것)')
        step = max(abs(w.path[0][0] - w.path[-1][0]), abs(w.path[0][1] - w.path[-1][1]))
        if w.kind == 'bare' and (len(w.path) != 2 or step != 1):
            errs.append(f'{w.net} {w.path}: 맨선은 이웃 구멍(가로·세로·대각) 하나만')
        if w.kind == 'bridge' and (len(w.path) != 2 or abs(w.path[0][0] - w.path[1][0]) + abs(w.path[0][1] - w.path[1][1]) != 1):
            errs.append(f'{w.net} {w.path}: 납 다리는 가로·세로 이웃만')
        clear = {'ins': 1.0, 'bare': 1.35, 'bridge': 0.0}[w.kind]
        ends = {w.path[0], w.path[-1]}
        for s, t in segments(w):
            for h, xy in holes_mm.items():
                if hole_net[h] != w.net and _seg_point(s, t, xy) < clear:
                    errs.append(f'{w.net} {w.path}: 다른 넷 패드 {h}({hole_net[h]})와 {clear} mm 안')
                elif hole_net[h] == w.net and h not in ends and h in posts[w.face] and _seg_point(s, t, xy) < 1.0:
                    errs.append(f'{w.net} {w.path}: 면 {w.face}에 선 다리·전선 {h} 위를 지남')
            s2, t2 = _trim(s, t, w)
            for f, r, hgt, ref in bodies:
                if f != w.face or not _seg_rect(s2, t2, r):
                    continue
                if w.kind != 'ins' or hgt + b.wire_od + 0.2 > limit_at(b, f, r) + 1e-9 or ref in modules:
                    errs.append(f'{w.net} {w.path}: 면 {f}에서 {ref} 몸체(높이 {hgt}) 위를 지남')
    for wa, wb in itertools.combinations(b.wires, 2):
        if wa.face != wb.face:
            continue
        if (wa.kind != 'ins' or wb.kind != 'ins') and \
                any(_cross(s, t, u, v) for s, t in segments(wa) for u, v in segments(wb)):
            errs.append(f'면 {wa.face}: {wa.net} {wa.path}와 {wb.net} {wb.path}가 교차(맨선 포함)')
        elif wa.net != wb.net and any(not _cross(s, t, u, v) and _seg_seg(s, t, u, v) < b.wire_od - 1e-6
                                      for s, t in segments(wa) for u, v in segments(wb)):
            errs.append(f'면 {wa.face}: {wa.net} {wa.path}와 {wb.net} {wb.path}가 {b.wire_od} mm 안으로 겹침')
    for wa, wb in crossings(b):          # 교차점에 쌓이는 높이
        for s, t in segments(wa):
            for u, v in segments(wb):
                if not _cross(s, t, u, v):
                    continue
                x = _cross_point(s, t, u, v)
                n = 2 + sum(1 for w in b.wires if w is not wa and w is not wb and w.face == wa.face and
                            any(_seg_point(p, q, x) < b.wire_od for p, q in segments(w)))
                spot = (x[0] - 0.01, x[1] - 0.01, x[0] + 0.01, x[1] + 0.01)
                under = max([hgt for f, r, hgt, _ in bodies if f == wa.face and _overlap(spot, r)], default=0)
                if under + n * b.wire_od + 0.2 > limit_at(b, wa.face, spot) + 1e-9:
                    errs.append(f'면 {wa.face}: {x[0] / PITCH:.1f},{x[1] / PITCH:.1f}에 전선 {n}겹(몸체 {under}) > 한도')
    parent = {}                # 연결
    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for w in b.wires:
        hs = [h for h in w.path if is_hole(h)]
        for a, c in zip(hs, hs[1:]):
            parent[find(a)] = find(c)
    for net, members in b.nets.items():
        roots = {find(pins[m]) for m in members if m in pins}
        if len(roots) > 1:
            errs.append(f'{net}: 끊김 {sorted(roots)}')
    return errs


def crossings(b):
    """같은 면 피복선끼리 교차하는 쌍(높이 예산 확인용)."""
    return [(wa, wb) for wa, wb in itertools.combinations(b.wires, 2)
            if wa.face == wb.face and any(_cross(s, t, u, v) for s, t in segments(wa) for u, v in segments(wb))]


def wire_length(w):
    return sum(math.hypot(t[0] - s[0], t[1] - s[1]) for s, t in segments(w))


def schematic_mismatch(b, circuit, alias=None, rename=None, expect=()):
    """기판 핀마다 넷이 회로 원본(work/circuit_data.py의 Circuit)과 같은지. 빈 목록이면 일치.
    alias: 기판 핀 이름 → 회로 핀('부품.핀'), 전선 자리처럼 회로에서 다른 부품 핀인 것. rename: 기판 넷 → 회로 넷 이름.
    저항·무극성 콘덴서(kind 'R'·'C')는 두 다리를 바꿔 꽂아도 같으므로 넷 짝으로 비교한다. expect: 기판에 있어야 할 회로 부품."""
    alias, rename = alias or {}, rename or {}
    net_of = {m: rename.get(n, n) for n, ms in b.nets.items() for m in ms}
    errs = []
    seen = set()
    pairs = {}
    for p in b.parts:
        for n in p.pins:
            m = pin_name(p, n)
            if p.pkg in ('JOINT', 'VIA') or net_of.get(m, '').startswith('NC_'):
                continue           # 접합점·통과 구멍, 회로에 없는 고정 다리(NC_ 넷)
            target = alias.get(m, m)
            ref, _, pin = target.partition('.')
            cp = circuit.parts.get(ref)
            if cp is None:
                errs.append(f'{m}: 회로에 없는 부품')
                continue
            seen.add(ref)
            if cp['kind'] in ('R', 'C') and m not in alias:
                pairs.setdefault(ref, []).append(net_of.get(m))
                continue
            cpin = next((k for k in cp['pins'] if k == pin or k.lstrip('0123456789·~') == pin
                         or k.endswith(pin) or (pin.isdigit() and k.rstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ') == pin)), None)
            if cpin is None:
                errs.append(f'{m}: 회로 {ref}에 {pin} 핀 없음')
            elif cp['pins'][cpin] != net_of.get(m):
                errs.append(f'{m}: 기판 넷 {net_of.get(m)} ≠ 회로 {ref}.{cpin} {cp["pins"][cpin]}')
    for ref, nets in pairs.items():
        want = sorted(v for v in circuit.parts[ref]['pins'].values())
        if sorted(nets) != want:
            errs.append(f'{ref}: 기판 넷 {sorted(nets)} ≠ 회로 {want}')
    errs += [f'{r}: 기판에 없음' for r in expect if r not in seen]
    return errs


# 배치 도우미. 모두 몸체를 면 A에 놓는 스루홀·모듈 부품이다(납땜은 반대 면).
def res(ref, value, a, b, face='A', pkg='R-1/4W', note=''):
    """눕힌 저항. a·b는 같은 줄의 두 구멍. 핀 '1'이 a."""
    return Part(ref, value, pkg, face, {'1': a, '2': b}, note=note)


def flat(ref, value, a, b, toward, L, E, H, gap=0.3, face='A', pkg='FLAT', names=('1', '2'), note=''):
    """다리를 90° 꺾어 눕힌 부품(세라믹 FG18, 전해). a·b는 이웃한 두 다리 구멍, toward는 몸체가 놓이는 방향
    ('+r', '-r', '+c', '-c'). L은 다리 줄 방향 몸체 길이, E는 다리에서 몸체 끝까지(꺾임 포함), H는 높이(mm)."""
    (c0, r0), (c1, r1) = a, b
    mc, mr = (c0 + c1) / 2, (r0 + r1) / 2
    half, g, e = L / 2 / PITCH, gap, E / PITCH
    if toward in ('+r', '-r'):
        s = 1 if toward == '+r' else -1
        box = (mc - half, min(mr + s * g, mr + s * e), mc + half, max(mr + s * g, mr + s * e))
    else:
        s = 1 if toward == '+c' else -1
        box = (min(mc + s * g, mc + s * e), mr - half, max(mc + s * g, mc + s * e), mr + half)
    return Part(ref, value, pkg, face, {names[0]: a, names[1]: b}, h=H, box=box, note=note)


def dip(ref, value, pin1, n=14, along='c', face='A', h=5.33, body=(19.94, 6.6), note='', rot=0):
    """DIP. 면 A 바깥에서 볼 때(c 오른쪽, r 위) 1번이 왼쪽 아래이고 반시계로 번호가 돈다.
    along='c'면 1~n/2번이 r = pin1 줄을 따라 c가 늘고, 나머지가 그 위 3칸 줄을 거꾸로 돈다.
    rot=180이면 같은 몸을 반 바퀴 돌린 것: pin1이 반대쪽 모서리에 오고 번호 방향도 함께 돈다."""
    c0, r0 = pin1
    k = n // 2
    if rot == 180:
        if along == 'c':           # 1번 오른쪽 위, 1~k번이 왼쪽으로, 나머지는 3칸 아래 줄을 오른쪽으로
            pins = {str(i + 1): (c0 - i, r0) for i in range(k)}
            pins.update({str(n - i): (c0 - i, r0 - 3) for i in range(k)})
            mid = c0 - (k - 1) / 2
            box = (mid - body[0] / 2 / PITCH, r0 - 1.5 - body[1] / 2 / PITCH, mid + body[0] / 2 / PITCH, r0 - 1.5 + body[1] / 2 / PITCH)
        else:                      # 1번 오른쪽 아래, 1~k번이 위로, 나머지는 3칸 왼쪽 줄을 아래로
            pins = {str(i + 1): (c0, r0 + i) for i in range(k)}
            pins.update({str(n - i): (c0 - 3, r0 + i) for i in range(k)})
            mid = r0 + (k - 1) / 2
            box = (c0 - 1.5 - body[1] / 2 / PITCH, mid - body[0] / 2 / PITCH, c0 - 1.5 + body[1] / 2 / PITCH, mid + body[0] / 2 / PITCH)
        return Part(ref, value, 'DIP', face, pins, h=h, box=box, note=note)
    if along == 'c':
        pins = {str(i + 1): (c0 + i, r0) for i in range(k)}
        pins.update({str(n - i): (c0 + i, r0 + 3) for i in range(k)})
        mid = c0 + (k - 1) / 2
        box = (mid - body[0] / 2 / PITCH, r0 + 1.5 - body[1] / 2 / PITCH, mid + body[0] / 2 / PITCH, r0 + 1.5 + body[1] / 2 / PITCH)
    else:                       # 1번 왼쪽 위, 1~k번이 r을 따라 내려가고 n번이 오른쪽 위(면 A에서 반시계)
        pins = {str(i + 1): (c0, r0 - i) for i in range(k)}
        pins.update({str(n - i): (c0 + 3, r0 - i) for i in range(k)})
        mid = r0 - (k - 1) / 2
        box = (c0 + 1.5 - body[1] / 2 / PITCH, mid - body[0] / 2 / PITCH, c0 + 1.5 + body[1] / 2 / PITCH, mid + body[0] / 2 / PITCH)
    return Part(ref, value, 'DIP', face, pins, h=h, box=box, note=note)


def pad(ref, hole, solder='B', entry='A', note=''):
    """외부 전선 자리. 기본은 면 A에서 넣어 면 B에서 납땜."""
    return Part(ref, '전선', 'WIRE', solder, {'': hole}, entry=entry, note=note)


def joint(ref, hole, face='B'):
    return Part(ref, '접합점', 'JOINT', face, {'': hole})
