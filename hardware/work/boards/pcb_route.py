"""PCB 2층 격자 라우터(모든 기판 공통). KiCad 내장 파이썬(3.9)에서도 돌게 표준 라이브러리만 쓴다(work.boards는 import하지 않음).
격자 점을 면마다 가로·세로로만 잇는다. 대각선이 없으니 같은 면 두 선이 칸 가운데서 엇갈리지 않고, 격자 선분·격자점 비아
사이의 최소 거리는 늘 격자점 사이 거리다. 그래서 배선·비아끼리 간격은 점끼리만 본다: 점에 놓인 것(배선 폭/2, 비아 지름/2)이
'간격 + 두 반지름' 안의 점들에 도장을 찍고, 다른 넷이 도장 찍힌 점을 쓰면 겹침이다.
겹침은 벌점으로 허용하고, 벌점을 키우며 겹친 넷만 다시 깐다(PathFinder, work/boards/route.py와 같은 생각).
패드·판 가장자리·금지 사각형은 고정 장애물이다. 패드는 w × h 사각형(원·타원·둥근 사각형 패드를 감싸므로 안전 쪽),
rot은 KiCad 방향(앞면 보기에서 반시계, y는 아래로)."""
import heapq
import math

LAYERS = ('F', 'B')
EPS = 0.001     # KiCad가 mm를 nm로 반올림해도 간격이 모자라지 않게 더 띄움
BEND = 2.0      # 꺾임 벌점(격자 한 칸 = 1)


def _box(u, v, x0, y0, x1, y1):
    return math.hypot(max(x0 - u, 0.0, u - x1), max(y0 - v, 0.0, v - y1))


def _local(px, py, p):
    """패드 p 기준 좌표(KiCad 방향 rot을 되돌림)."""
    t = math.radians(p.get('rot', 0))
    c, s = math.cos(t), math.sin(t)
    dx, dy = px - p['x'], py - p['y']
    return dx * c - dy * s, dx * s + dy * c


def _edge(px, py, poly):
    """외형 안이면 가장자리까지 거리, 밖이면 -1."""
    es = list(zip(poly, poly[1:] + poly[:1]))
    if sum(1 for (ax, ay), (bx, by) in es if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay)) % 2 == 0:
        return -1.0
    out = math.inf
    for (ax, ay), (bx, by) in es:
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy or 1.0)))   # 닫는 점이 겹쳐도
        out = min(out, math.hypot(px - ax - t * dx, py - ay - t * dy))
    return out


def route(board, grid=0.2, via_cost=8.0, iters=120):    # 겹침이 풀리면 바로 멈춘다
    """board의 넷을 모두 잇는다. 입력·출력 모양은 아래와 같다(rules의 모르는 키는 무시).
    board = {"bounds": [x0, y0, x1, y1], "outline": [[x, y], ...], "pads": [{"net", "x", "y", "w", "h", "rot", "layers"}],
             "keepouts": [{"layer", "rect", "via"?, "nets"?}], "rules": {"clear", "edge", "via_d", "width": {"<넷>": 폭, "*": 폭}}}
    keepouts의 "via"가 참이면 그 사각형에는 비아만 못 둔다(배선은 지나감). "nets"가 있으면 그 넷들의 배선·비아만 못 들어간다
    (다른 넷은 지나감, 예: GPIO 넷이 5 V 패드 둘레에 못 오게).
    결과 = {"tracks": [{"net", "layer", "width", "pts"}], "vias": [{"net", "x", "y"}], "unrouted": [넷, ...]}.
    못 이은 넷(길이 없거나 iters 안에 겹침이 안 풀림)은 구리 없이 unrouted에 넣는다. 넷 이름 순으로 깔아 결과가 늘 같다."""
    ru = board['rules']
    clear, vr, g = ru['clear'], ru['via_d'] / 2, grid
    x0, y0, x1, y1 = board['bounds']
    nx, ny = int((x1 - x0) / g + 1e-9) + 1, int((y1 - y0) / g + 1e-9) + 1
    N = nx * ny
    pads = board['pads']
    nets = sorted({p['net'] for p in pads if p['net']})
    width = {n: ru['width'].get(n, ru['width']['*']) for n in nets}
    radii = sorted({w / 2 for w in width.values()} | {vr})
    K = {r: k for k, r in enumerate(radii)}
    xy = lambda n: (x0 + n % nx * g, y0 + n // nx * g)
    # 볼록 장애물에서 격자점 두 개가 R + 이만큼 떨어져 있으면 둘을 잇는 한 칸 선분도 R 이상 떨어진다
    reach = lambda R: math.hypot(R, g / 2) + EPS

    # 고정 장애물: near[k][면 * N + 점] = None(빈 곳) | 넷(그 넷 패드 곁이라 그 넷만) | '*'(아무도 못 씀)
    near = [[None] * (2 * N) for _ in radii]
    poly = [tuple(p) for p in board['outline']]
    keep = [(LAYERS.index(k['layer']), k['rect'], k.get('via', False)) for k in board['keepouts'] if 'nets' not in k]
    for n in range(N):
        i, j = n % nx, n // nx
        px, py = xy(n)
        de = _edge(px, py, poly) if 0 < i < nx - 1 and 0 < j < ny - 1 else -1.0
        for L in (0, 1):
            dk = min([_box(px, py, *r) for LL, r, v in keep if LL == L and not v], default=math.inf)
            dv = min([_box(px, py, *r) for LL, r, v in keep if LL == L and v], default=math.inf)
            for k, r in enumerate(radii):
                if de < reach(ru['edge'] + r) or dk < reach(r) or (r == vr and dv < reach(r)):
                    near[k][L * N + n] = '*'
    for p in pads:
        ext = math.hypot(p['w'], p['h']) / 2 + reach(clear + radii[-1])
        hw, hh = p['w'] / 2, p['h'] / 2
        for i in range(max(0, math.ceil((p['x'] - ext - x0) / g)), min(nx, math.floor((p['x'] + ext - x0) / g) + 1)):
            for j in range(max(0, math.ceil((p['y'] - ext - y0) / g)), min(ny, math.floor((p['y'] + ext - y0) / g) + 1)):
                d = _box(*_local(*xy(j * nx + i), p), -hw, -hh, hw, hh)
                for k, r in enumerate(radii):
                    if d < reach(clear + r):
                        for L in p['layers']:
                            li = LAYERS.index(L) * N + j * nx + i
                            cur, pn = near[k][li], p['net'] or '*'     # 넷 없는 패드는 모두에게 장애물
                            near[k][li] = pn if cur is None or cur == pn else '*'

    # 넷마다 못 쓰는 점(keepouts의 nets): ban[넷] = (배선 점, 비아 점) 면 * N + 점
    ban = {}
    for k in board['keepouts']:
        L, (rx0, ry0, rx1, ry1) = LAYERS.index(k['layer']), k['rect']
        for net in set(k.get('nets', ())) & set(nets):
            for R, dst in zip((width[net] / 2, vr), ban.setdefault(net, (set(), set()))):
                e = reach(R)
                for i in range(max(0, math.ceil((rx0 - e - x0) / g)), min(nx, math.floor((rx1 + e - x0) / g) + 1)):
                    for j in range(max(0, math.ceil((ry0 - e - y0) / g)), min(ny, math.floor((ry1 + e - y0) / g) + 1)):
                        if _box(*xy(j * nx + i), rx0, ry0, rx1, ry1) < e:
                            dst.add(L * N + j * nx + i)

    # 깔린 배선·비아: stamp[k][면 * N + 점] = {넷: 수}. 반지름 radii[k]인 것이 그 점에 오면 겹치는 넷들
    stamp = [[None] * (2 * N) for _ in radii]
    hist = [0.0] * (2 * N)
    offs = {}
    nodes = {n: set() for n in nets}
    vias = {n: set() for n in nets}
    paths = {n: [] for n in nets}

    def put(net, li, ra, sign):
        if (ra, 0) not in offs:
            for k, rb in enumerate(radii):
                R = clear + ra + rb + EPS
                m = int(R / g) + 1
                offs[ra, k] = [(di, dj) for di in range(-m, m + 1) for dj in range(-m, m + 1) if math.hypot(di, dj) * g < R]
        base, n = li - li % N, li % N
        i, j = n % nx, n // nx
        for k in range(len(radii)):
            st = stamp[k]
            for di, dj in offs[ra, k]:
                if 0 <= i + di < nx and 0 <= j + dj < ny:
                    q = base + n + dj * nx + di
                    d = st[q]
                    if d is None:
                        d = st[q] = {}
                    c = d.get(net, 0) + sign
                    if c:
                        d[net] = c
                    else:
                        del d[net]

    def occupy(net, path):
        for li in path:
            if li not in nodes[net]:
                nodes[net].add(li)
                put(net, li, width[net] / 2, 1)
        for a, b in zip(path, path[1:]):
            if a % N == b % N and a % N not in vias[net]:
                vias[net].add(a % N)
                put(net, a % N, vr, 1)
                put(net, N + a % N, vr, 1)
        paths[net].append(path)

    def rip(net):
        for li in nodes[net]:
            put(net, li, width[net] / 2, -1)
        for n in vias[net]:
            put(net, n, vr, -1)
            put(net, N + n, vr, -1)
        nodes[net], vias[net], paths[net] = set(), set(), []

    def others(d, net):
        return len(d) - (net in d) if d else 0

    def search(net, seeds, targets, pf):
        """seeds(이미 이은 나무)에서 targets(다음 패드) 중 하나까지 A*. 상태 = 점 * 5 + 들어온 방향(4 = 없음)."""
        k, kv = K[width[net] / 2], K[vr]
        nr, st, nv, sv = near[k], stamp[k], near[kv], stamp[kv]
        bt, bv = ban.get(net, ((), ()))
        own = [(v % nx, v // nx) for v in vias[net]]
        vmin = (2 * vr + clear + EPS) / g           # 같은 넷 비아끼리도 구멍 간격
        ts = [t % N for t in targets]
        ti0, ti1 = min(t % nx for t in ts), max(t % nx for t in ts)
        tj0, tj1 = min(t // nx for t in ts), max(t // nx for t in ts)

        def h(n):
            i, j = n % nx, n // nx
            return max(ti0 - i, 0, i - ti1) + max(tj0 - j, 0, j - tj1)
        best, prev, pq = {}, {}, []
        for li in seeds:
            best[li * 5 + 4] = 0.0
            pq.append((h(li % N), 0.0, li * 5 + 4))
        heapq.heapify(pq)
        while pq:
            _, ng, s = heapq.heappop(pq)
            gc = -ng
            if gc > best[s]:
                continue
            li, d = divmod(s, 5)
            if li in targets:
                path = [li]
                while s in prev:
                    s = prev[s]
                    path.append(s // 5)
                return path[::-1]
            n = li % N
            base = li - n
            for dd, step in enumerate((1, -1, nx, -nx)):    # 가장자리 줄은 늘 '*'라 넘쳐 다른 줄로 가지 않는다
                lm = li + step
                o = nr[lm]
                if o is not None and o != net or lm in bt:
                    continue
                c = (1.0 + hist[lm]) * (1.0 + pf * others(st[lm], net))
                if d != 4 and d != dd:
                    c += BEND
                ns, nd = lm * 5 + dd, gc + c
                if nd < best.get(ns, math.inf):
                    best[ns], prev[ns] = nd, s
                    heapq.heappush(pq, (nd + h(lm - base), -nd, ns))
            lm = n + N - base                               # 다른 면 같은 점
            o = nr[lm]
            if nv[n] is None and nv[N + n] is None and (o is None or o == net) and n not in bv and N + n not in bv and lm not in bt and \
                    all(math.hypot(n % nx - a, n // nx - b) >= vmin for a, b in own):
                c = (via_cost + hist[li] + hist[lm]) * (1.0 + pf * (others(sv[n], net) + others(sv[N + n], net)))
                ns, nd = lm * 5 + 4, gc + c
                if nd < best.get(ns, math.inf):
                    best[ns], prev[ns] = nd, s
                    heapq.heappush(pq, (nd + h(n), -nd, ns))
        return None

    def terminals(p, net):
        """패드 안에 끝날 수 있는 점: 내접 타원을 1/√2로 줄인 안(원·타원 패드여도 구리 깊숙이), 그 넷이 쓸 수 있는 점."""
        hw, hh = p['w'] / 2, p['h'] / 2
        nr = near[K[width[net] / 2]]
        out = set()
        for i in range(max(0, math.ceil((p['x'] - hw - hh - x0) / g)), min(nx, math.floor((p['x'] + hw + hh - x0) / g) + 1)):
            for j in range(max(0, math.ceil((p['y'] - hw - hh - y0) / g)), min(ny, math.floor((p['y'] + hw + hh - y0) / g) + 1)):
                u, v = _local(*xy(j * nx + i), p)
                if (u / hw) ** 2 + (v / hh) ** 2 <= 0.5:
                    for L in p['layers']:
                        li = LAYERS.index(L) * N + j * nx + i
                        if nr[li] == net:
                            out.add(li)
        return out

    def route_net(net, pf):
        """같은 넷 패드를 나무로: 이은 부분 전체에서, 아직 안 이은 패드 중 이은 패드에 가장 가까운 것까지."""
        ps = sorted((p for p in pads if p['net'] == net), key=lambda p: (p['x'], p['y']))
        terms = [terminals(p, net) for p in ps]
        if not all(terms):
            return False
        tree, done, rest = set(terms[0]), [ps[0]], list(range(1, len(ps)))
        while rest:
            r = min(rest, key=lambda i: (min(math.hypot(ps[i]['x'] - q['x'], ps[i]['y'] - q['y']) for q in done), i))
            if not tree & terms[r]:
                path = search(net, tree, terms[r], pf)
                if path is None:
                    return False
                occupy(net, path)
                tree |= set(path)
            tree |= terms[r]
            done.append(ps[r])
            rest.remove(r)
        return True

    def conflicts():
        bad = {}
        for net in nets:
            st, sv = stamp[K[width[net] / 2]], stamp[K[vr]]
            hit = [li for li in nodes[net] if others(st[li], net)]
            hit += [li for n in vias[net] for li in (n, N + n) if others(sv[li], net)]
            if hit:
                bad[net] = hit
        return bad

    unrouted, todo, pf = set(), nets, 0.5
    for _ in range(iters):
        for net in todo:
            rip(net)
            if not route_net(net, pf):
                rip(net)
                unrouted.add(net)
        bad = conflicts()
        if not bad:
            break
        for lis in bad.values():
            for li in lis:
                hist[li] += 0.5
        todo, pf = sorted(bad), pf * 1.6
    for net in bad:
        rip(net)
        unrouted.add(net)

    def pt(li):
        x, y = xy(li % N)
        return [round(x, 6), round(y, 6)]
    tracks, vout = [], []
    for net in nets:
        ends = {p[0] for p in paths[net]} | {p[-1] for p in paths[net]}   # 가지가 붙는 점은 꼭짓점으로 남긴다(끝점끼리 이어지게)
        for p in paths[net]:
            runs = [[p[0]]]
            for a, b in zip(p, p[1:]):
                if a % N == b % N:
                    runs.append([b])
                else:
                    runs[-1].append(b)
            for run in (r for r in runs if len(r) > 1):
                keep = [run[0]] + [b for a, b, c in zip(run, run[1:], run[2:]) if b in ends or b - a != c - b] + [run[-1]]
                tracks.append({'net': net, 'layer': LAYERS[run[0] // N], 'width': width[net], 'pts': [pt(li) for li in keep]})
        vout += [dict(zip(('net', 'x', 'y'), [net] + pt(n))) for n in sorted(vias[net])]
    return {'tracks': tracks, 'vias': vout, 'unrouted': sorted(unrouted)}
