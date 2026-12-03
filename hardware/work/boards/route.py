"""배치가 정해진 기판의 전선을 찾는 2층 미로 탐색(설계 도구). 결과 전선은 기판 데이터 파일에 옮겨 적고 perf.check로 다시 검사한다.
반 칸(1.27 mm) 격자 점은 면마다 한 넷만 지난다. 그래서 같은 면의 전선은 서로 교차하거나 겹치지 않는다.
피복선은 빈 구멍을 지나 다른 면으로 넘어갈 수 있다(통과 구멍, 납땜 없음). 전선 끝은 늘 납땜 면 패드다.
이웃한 같은 넷 패드는 맨선(가로·세로·대각)을 먼저 쓴다. 겹치는 자리는 PathFinder 방식으로 벌점을 키우며 다시 깐다."""
import heapq, itertools, math
from work.boards import perf
from work.boards.perf import PITCH, Wire, Part

DIRS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


class Grid:
    """반 칸 정수 좌표 (X, Y) = (2c, 2r). 면별 정적 통행 가능 여부를 넷마다 계산해 둔다."""

    def __init__(self, b, solder='B', faces=('B',), via_cost=4.0, face_cost=None):
        self.b, self.solder, self.faces = b, solder, faces
        self.via_cost = via_cost
        self.face_cost = face_cost or {f: (1.0 if f == solder else 1.4) for f in faces}
        pins = perf.pin_holes(b)
        net_of = {m: n for n, ms in b.nets.items() for m in ms}
        self.hole_net = {h: net_of[m] for m, h in pins.items() if m in net_of}
        self.posts = {'A': set(), 'B': set()}            # 면 위로 선 다리·들어오는 전선
        self.bodies = {'A': [], 'B': []}
        for p in b.parts:
            module = perf.PKG.get(p.pkg, {}).get('kind') == 'module'
            for f, kind, r, hgt in perf.footprints(p):
                if kind == 'body':      # 모듈 위로는 지나지 않게 높이를 한도 위로 둔다
                    self.bodies[f].append((r, 99 if module else hgt, perf.limit_at(b, f, r)))
                elif kind.startswith('lead') or kind == 'wire':
                    self.posts[f] |= set(p.pins.values())
        self.keep = {f: [(c0 * PITCH, r0 * PITCH, c1 * PITCH, r1 * PITCH) for ff, c0, r0, c1, r1, _ in b.keepout if ff == f]
                     for f in ('A', 'B')}
        self.cache = {}

    def inside(self, X, Y):
        return 0 <= X <= 2 * (self.b.cols - 1) and 0 <= Y <= 2 * (self.b.rows - 1)

    @staticmethod
    def mm(X, Y):
        return X / 2 * PITCH, Y / 2 * PITCH

    def _body_ok(self, f, seg):
        s, t = seg
        for r, hgt, lim in self.bodies[f]:
            hit = perf._seg_rect(s, t, r) if s != t else (r[0] < s[0] < r[2] and r[1] < s[1] < r[3])
            if hit and hgt + self.b.wire_od + 0.2 > lim + 1e-9:
                return False
        return True

    def _keep_ok(self, f, seg):
        s, t = seg
        for zr in self.keep[f]:
            if (zr[0] - 1e-6 <= s[0] <= zr[2] + 1e-6 and zr[1] - 1e-6 <= s[1] <= zr[3] + 1e-6) or \
               (zr[0] - 1e-6 <= t[0] <= zr[2] + 1e-6 and zr[1] - 1e-6 <= t[1] <= zr[3] + 1e-6) or perf._seg_rect(s, t, zr):
                return False
        return True

    def node_ok(self, net, f, X, Y):
        key = ('n', net, f, X, Y)
        if key in self.cache:
            return self.cache[key]
        ok = self.inside(X, Y)
        if ok and X % 2 == 0 and Y % 2 == 0:
            h = (X // 2, Y // 2)
            hn = self.hole_net.get(h)
            if h in self.b.removed or h in self.b.free_ok:
                ok = False
            elif hn is not None and hn != net:
                ok = False
            elif hn == net and f != self.solder:
                ok = False                                    # 전선 끝·같은 넷 패드는 납땜 면에서만
            elif h in self.posts[f] and hn != net:
                ok = False
        if ok:
            p = self.mm(X, Y)
            ok = self._keep_ok(f, (p, p)) and self._body_ok(f, (p, p))
        self.cache[key] = ok
        return ok

    def edge_ok(self, net, f, a, c):
        key = ('e', net, f, a, c)
        if key in self.cache:
            return self.cache[key]
        ok = self.node_ok(net, f, *a) and self.node_ok(net, f, *c)
        edge_mid = lambda q: q[0] % 2 != q[1] % 2
        if ok and a[0] != c[0] and a[1] != c[1] and edge_mid(a) and edge_mid(c):
            # 가장자리 가운데끼리의 대각선은 모서리 구멍 곁(0.9 mm)을 지난다. 그 구멍이 비었거나 같은 넷일 때만
            h = ((a[0] if a[0] % 2 == 0 else c[0]) // 2, (a[1] if a[1] % 2 == 0 else c[1]) // 2)
            hn = self.hole_net.get(h)
            ok = (hn is None or hn == net) and h not in self.b.removed and not (f != self.solder and h in self.posts[f])
        if ok:
            seg = (self.mm(*a), self.mm(*c))
            s, t = seg
            L = math.dist(s, t)
            u = ((t[0] - s[0]) / L, (t[1] - s[1]) / L)
            if a[0] % 2 == 0 and a[1] % 2 == 0 and self.hole_net.get((a[0] // 2, a[1] // 2)) == net:
                s = (s[0] + u[0] * min(0.6, L / 2), s[1] + u[1] * min(0.6, L / 2))   # 패드 위 납땜 구간은 몸체 검사에서 뺌
            if c[0] % 2 == 0 and c[1] % 2 == 0 and self.hole_net.get((c[0] // 2, c[1] // 2)) == net:
                t = (t[0] - u[0] * min(0.6, L / 2), t[1] - u[1] * min(0.6, L / 2))
            ok = self._keep_ok(f, seg) and self._body_ok(f, (s, t))
        self.cache[key] = ok
        return ok

    def via_ok(self, net, X, Y):
        """빈 구멍이어야 하고, 두 면 모두 지날 수 있어야 하며, 어느 면에도 몸체가 덮지 않아야 한다."""
        if X % 2 or Y % 2:
            return False
        h = (X // 2, Y // 2)
        if h in self.hole_net or h in self.b.reserved or h in self.b.removed or h in self.b.free_ok:
            return False
        p = self.mm(X, Y)
        for f in ('A', 'B'):
            if not self._keep_ok(f, (p, p)):
                return False
            if any(r[0] - 0.4 < p[0] < r[2] + 0.4 and r[1] - 0.4 < p[1] < r[3] + 0.4 for r, _, _ in self.bodies[f]):
                return False
        return all(self.node_ok(net, f, X, Y) for f in self.faces)


def _diag_key(a, c):
    """대각선 한 칸: 칸 왼쪽 아래 점과 방향. 같은 칸의 반대 대각선과 칸 가운데에서 교차한다."""
    x0, y0 = min(a[0], c[0]), min(a[1], c[1])
    slope = (c[0] - a[0]) * (c[1] - a[1]) > 0
    return (x0, y0, slope)


def _passes(path):
    """경로의 각 점을 (점, 들어온 방향, 나간 방향)으로. 끝점·통과 구멍은 방향 None."""
    out = []
    for i, u in enumerate(path):
        din = dout = None
        if 0 < i and path[i - 1][0] == u[0]:
            din = (u[1] - path[i - 1][1], u[2] - path[i - 1][2])
        if i < len(path) - 1 and path[i + 1][0] == u[0]:
            dout = (path[i + 1][1] - u[1], path[i + 1][2] - u[2])
        out.append((u, din, dout))
    return out


class Router:
    """면마다 반 칸 점을 한 넷이 차지한다. 다만 구멍이 아닌 점에서 두 넷이 곧게 지나며 엇갈리는 것(교차)은
    벌점을 주고 허용한다(피복선 두 겹 1.2 mm). 같은 칸의 두 대각선이 엇갈리는 것도 교차다. 맨선·납 다리와는 교차 금지."""

    def __init__(self, grid, keep=(), cross_pen=6.0, allow_cross=True):
        self.g = grid
        self.fixed = list(keep)
        self.cross_pen, self.allow_cross = cross_pen, allow_cross
        self.at = {}                            # 점 → {넷: [(들어온, 나간, 고정맨선?)]}
        self.vias = {}                          # 통과 구멍 (X, Y) → 넷
        self.corners = {}                       # (X, Y) 구멍 곁 0.9 mm를 지나는 대각선 수(면 무관)
        self.diag = {}                          # (면, 칸, 방향) → {넷: 수}
        self.hist = {}
        self.routes = {}

    def _occupy(self, net, path, sign, rigid=False):
        for u, din, dout in _passes(path):
            d = self.at.setdefault(u, {})
            lst = d.setdefault(net, [])
            item = (din, dout, rigid)
            if sign > 0:
                lst.append(item)
            else:
                lst.remove(item)
                if not lst:
                    del d[net]
        for (f1, *a), (f2, *c) in zip(path, path[1:]):
            if f1 != f2:
                if sign > 0:
                    self.vias[tuple(a)] = net
                else:
                    self.vias.pop(tuple(a), None)
            if f1 == f2 and a[0] != c[0] and a[1] != c[1] and a[0] % 2 != a[1] % 2:
                corner = (a[0] if a[0] % 2 == 0 else c[0], a[1] if a[1] % 2 == 0 else c[1])
                self.corners[corner] = self.corners.get(corner, 0) + sign
            if f1 == f2 and a[0] != c[0] and a[1] != c[1]:
                k = (f1,) + _diag_key(a, c)
                d = self.diag.setdefault(k, {})
                d[net] = d.get(net, 0) + sign
                if d[net] <= 0:
                    del d[net]

    def _cross_ok(self, net, v, d):
        """v를 방향 d로 곧게 지날 때 다른 넷 하나와의 정상 교차인가."""
        if not self.allow_cross or (v[1] % 2 == 0 and v[2] % 2 == 0):
            return False
        occ = {n: l for n, l in self.at.get(v, {}).items() if n != net}
        if len(occ) != 1 or net in self.at.get(v, {}):
            return False
        (lst,) = occ.values()
        if len(lst) != 1:
            return False
        din, dout, rigid = lst[0]
        return not rigid and din is not None and din == dout and din[0] * d[1] - din[1] * d[0] != 0

    def _others(self, net, node):
        d = self.at.get(node)
        return sum(1 for n in d if n != net) if d else 0

    def _search(self, net, src, dst, pf):
        g = self.g
        best, prev, pq = {}, {}, []
        tie = itertools.count()
        for s in sorted(src):                 # 정렬: 문자열 해시 순서에 따라 결과가 바뀌지 않게
            st = (s, None, False)
            best[st] = 0.0
            heapq.heappush(pq, (0.0, next(tie), st))
        while pq:
            d0, _, st = heapq.heappop(pq)
            if d0 > best.get(st, math.inf) + 1e-9:
                continue
            u, du, straight = st
            if u in dst:
                path = [u]
                while st in prev:
                    st = prev[st]
                    path.append(st[0])
                return path[::-1]
            f, X, Y = u
            for dx, dy in DIRS:
                if straight and (dx, dy) != du:
                    continue
                v = (f, X + dx, Y + dy)
                if not g.edge_ok(net, f, (X, Y), (X + dx, Y + dy)):
                    continue
                if (v[1], v[2]) in self.vias and v not in dst:
                    continue                      # 통과 구멍 위로는 다른 전선이 지나지 않는다
                if dx and dy and X % 2 != Y % 2:  # 모서리 구멍 곁을 지나는 대각선: 그 구멍이 통과 구멍이면 안 됨
                    corner = (X + dx if X % 2 else X, Y + dy if Y % 2 else Y)
                    if corner in self.vias:
                        continue
                c = (1.796 if dx and dy else 1.27) * g.face_cost[f] * (1 + self.hist.get(v, 0))
                if du is not None and (dx, dy) != du:
                    c += 0.3
                cross = False
                if self._others(net, v):
                    if self._cross_ok(net, v, (dx, dy)):
                        c += self.cross_pen
                        cross = True
                    else:
                        c += pf * (3 + 1.27 * self._others(net, v))
                if dx and dy:
                    x0, y0, slope = _diag_key((X, Y), (X + dx, Y + dy))
                    if any(n != net for n in self.diag.get((f, x0, y0, not slope), {})):
                        c += self.cross_pen if self.allow_cross else pf * 4
                nst = (v, (dx, dy), cross)
                nd = d0 + c
                if nd < best.get(nst, math.inf) - 1e-9:
                    best[nst] = nd
                    prev[nst] = st
                    heapq.heappush(pq, (nd, next(tie), nst))
            if (not straight and (X, Y) not in self.vias and not self.corners.get((X, Y))
                    and not any(self.at.get((ff, X, Y)) for ff in g.faces)):
                for f2 in g.faces:
                    if f2 != f and g.via_ok(net, X, Y):
                        v = (f2, X, Y)
                        cong = self._others(net, v) + self._others(net, u)
                        nst = (v, None, False)
                        nd = d0 + g.via_cost + cong * pf * 4
                        if nd < best.get(nst, math.inf) - 1e-9:
                            best[nst] = nd
                            prev[nst] = st
                            heapq.heappush(pq, (nd, next(tie), nst))
        return None

    def route_net(self, net, holes, pf):
        """같은 넷 구멍들을 잇는 나무. 전선은 패드에서만 갈라진다(납땜 자리). 맨선으로 이미 이어진 묶음은 한 덩이."""
        g = self.g
        parent = {}

        def find(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for w in self.fixed:
            if w.net == net:
                hs = [h for h in w.path if perf.is_hole(h)]
                for a, c in zip(hs, hs[1:]):
                    parent[find(a)] = find(c)
        groups = {}
        for h in holes:
            groups.setdefault(find(h), set()).add(h)
        gl = sorted(groups.values(), key=len, reverse=True)
        if len(gl) <= 1:
            return []
        tree = {(g.solder, 2 * h[0], 2 * h[1]) for h in gl[0]}
        rest = [{(g.solder, 2 * h[0], 2 * h[1]) for h in grp} for grp in gl[1:]]
        paths = []
        while rest:
            p = self._search(net, tree, set().union(*rest), pf)
            if p is None:
                for q in paths:
                    self._occupy(net, q, -1)
                return None
            paths.append(p)
            self._occupy(net, p, 1)          # 같은 넷의 다음 경로도 이 경로를 본다
            hit = next(r for r in rest if p[-1] in r)
            rest.remove(hit)
            tree |= hit
        return paths

    def _overused(self):
        bad = []
        for u, d in self.at.items():
            if len(d) < 2:
                continue
            ok = len(d) == 2 and not (u[1] % 2 == 0 and u[2] % 2 == 0) and all(len(l) == 1 for l in d.values())
            if ok:
                (a, _, ra), (b, _, rb) = [l[0][0:1] + l[0][1:] for l in d.values()]
                (ain, aout, ra), (bin_, bout, rb) = [l[0] for l in d.values()]
                ok = (not ra and not rb and ain is not None and bin_ is not None and ain == aout and bin_ == bout
                      and ain[0] * bin_[1] - ain[1] * bin_[0] != 0)
            if not ok:
                bad.append((u, sorted(d)))
        for (X, Y), net in self.vias.items():          # 통과 구멍은 그 경로 하나만, 곁 대각선도 없이
            n = sum(len(l) for f in self.g.faces for l in self.at.get((f, X, Y), {}).values())
            if n > 2 or self.corners.get((X, Y)):
                bad.append((('V', X, Y), [net]))
        return bad

    def run(self, nets, iters=40, order=None):
        """nets: 넷 → 구멍 집합. 겹침이 없어질 때까지 다시 깐다. 성공하면 True."""
        names = order or sorted(nets, key=lambda n: -len(nets[n]))
        for w in self.fixed:
            pts = [(w.face, int(round(2 * h[0])), int(round(2 * h[1]))) for h in w.path]
            full = []
            for (f, *a), (_, *c) in zip(pts, pts[1:]):        # 지나는 반 칸 점도 차지
                n = max(abs(c[0] - a[0]), abs(c[1] - a[1]))
                full += [(f, a[0] + (c[0] - a[0]) * i // n, a[1] + (c[1] - a[1]) * i // n) for i in range(n)]
            full.append(pts[-1])
            self._occupy(w.net, full, 1, rigid=w.kind != 'ins')
        fixed_bad = {u for u, _ in self._overused()}
        pf = 0.5
        self.history = []
        for _ in range(iters):
            for net in names:
                for p in self.routes.pop(net, []):
                    self._occupy(net, p, -1)
                ps = self.route_net(net, nets[net], pf)
                if ps is None:
                    raise RuntimeError(f'{net}: 길 없음')
                self.routes[net] = ps
            over = [(u, ns) for u, ns in self._overused() if u not in fixed_bad]
            self.history.append(len(over))
            if not over:
                return True
            self.last_over = over
            for u, _ in over:
                self.hist[u] = self.hist.get(u, 0) + 0.4
            pf = min(pf * 1.6, 1e4)
        return False

    def wires(self):
        """경로를 면별 피복선과 통과 구멍(VIA)으로. 지나는 같은 넷 패드에서 끊는다."""
        out, vias = [], []
        for net, ps in sorted(self.routes.items()):
            for p in ps:
                run = [p[0]]
                for u in p[1:]:
                    if u[0] != run[-1][0]:
                        out.append(_wire(net, run))
                        vias.append((net, (u[1] // 2, u[2] // 2)))
                        run = [u]
                        continue
                    run.append(u)
                    h = (u[1] // 2, u[2] // 2)
                    if u[1] % 2 == 0 and u[2] % 2 == 0 and self.g.hole_net.get(h) == net and u is not p[-1]:
                        out.append(_wire(net, run))
                        run = [u]
                out.append(_wire(net, run))
        return [w for w in out if len(w.path) > 1], vias


def _wire(net, run):
    f = run[0][0]
    pts = [(X / 2, Y / 2) for _, X, Y in run]
    pts = [tuple(int(v) if float(v).is_integer() else v for v in q) for q in pts]
    out = [pts[0]]
    for a, c in zip(pts[1:], pts[2:]):
        d1 = (a[0] - out[-1][0], a[1] - out[-1][1])
        d2 = (c[0] - a[0], c[1] - a[1])
        if d1[0] * d2[1] - d1[1] * d2[0] != 0:
            out.append(a)
    if len(pts) > 1:
        out.append(pts[-1])
    return Wire(net, tuple(out), f, 'ins')


def links(b, face, nets=None):
    """이웃한 같은 넷 구멍을 맨선으로: 가로·세로는 'bridge', 대각은 'bare'(같은 칸의 반대 대각선과 겹치지 않게)."""
    g = Grid(b, face)
    by_net = {}
    for h, n in g.hole_net.items():
        by_net.setdefault(n, set()).add(h)
    out, used, cells = [], set(), set()
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for net in sorted(by_net, key=lambda n: -len(by_net[n])):
        if nets is not None and net not in nets:
            continue
        for kind in ('bridge', 'bare'):
            for a, c in itertools.combinations(sorted(by_net[net]), 2):
                dc, dr = abs(a[0] - c[0]), abs(a[1] - c[1])
                if find(a) == find(c) or (kind == 'bridge' and dc + dr != 1) or (kind == 'bare' and not dc == dr == 1):
                    continue
                mid = (face, a[0] + c[0], a[1] + c[1])
                if mid in used:
                    continue
                if kind == 'bare':
                    cell = (face, min(a[0], c[0]), min(a[1], c[1]))
                    if cell in cells:
                        continue
                    cells.add(cell)
                seg = (perf.hole_mm(a), perf.hole_mm(c))
                if not g._keep_ok(face, seg):
                    continue
                if kind == 'bare' and any(perf._seg_point(*seg, perf.hole_mm(h)) < 1.35 for h, n in g.hole_net.items() if n != net):
                    continue
                used.add(mid)
                out.append(Wire(net, (a, c), face, kind))
                parent[find(a)] = find(c)
    return out


def route(b, solder='B', faces=('B',), keep=(), via_cost=4.0, iters=40, use_links=True, order=None, cross_pen=6.0,
          allow_cross=True):
    """b의 넷을 모두 잇는다. 돌려주는 값: (전선 목록, 통과 구멍 부품 목록, 통과 구멍 (넷, 구멍)). 실패하면 RuntimeError."""
    fixed = list(keep) + (links(b, solder) if use_links else [])
    g = Grid(b, solder, faces, via_cost)
    nets = {}
    for h, n in g.hole_net.items():
        nets.setdefault(n, set()).add(h)
    r = Router(g, fixed, cross_pen, allow_cross)
    global LAST
    LAST = r
    if not r.run(nets, iters, order):
        raise RuntimeError(f'겹침을 풀지 못함({r.history[::5]}): {r.last_over[:12]}')
    ws, vias = r.wires()
    parts = [Part(f'V{i + 1}', '통과', 'VIA', solder, {'': h}, note=net) for i, (net, h) in enumerate(vias)]
    return fixed + ws, parts, vias
