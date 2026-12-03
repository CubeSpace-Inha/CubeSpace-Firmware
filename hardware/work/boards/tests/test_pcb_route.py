import math
from work.boards.pcb_route import route

RULES = {'clear': 0.2, 'edge': 0.3, 'via_d': 0.6, 'via_drill': 0.3, 'width': {'*': 0.3}}


def _board(w, h, pads, keepouts=(), wide=()):
    """pads: (넷, x, y, 크기 또는 (w, h), 면들)."""
    rules = dict(RULES, width={**{n: 0.5 for n in wide}, '*': 0.3})
    sz = lambda s: s if isinstance(s, tuple) else (s, s)
    return {'bounds': [0, 0, w, h], 'outline': [[0, 0], [w, 0], [w, h], [0, h]], 'rules': rules, 'keepouts': list(keepouts),
            'pads': [dict(net=n, x=x, y=y, w=sz(s)[0], h=sz(s)[1], rot=0, layers=ls) for n, x, y, s, ls in pads]}


def two_pad_board():
    return _board(6, 4, [('N1', 1.5, 2, 1.2, ['F']), ('N1', 4.5, 2, 1.2, ['F'])])


def blocked_board():                    # 두 N1 패드 사이 한가운데에 긴 N2 스루홀 패드. 위쪽 틈은 가장자리 간격 때문에 못 쓴다
    return _board(8, 5, [('N1', 1.5, 1.2, 1.2, ['F']), ('N1', 6.5, 1.2, 1.2, ['F']), ('N2', 4, 2.3, (1.6, 3.0), ['F', 'B'])])


def cross_board():                      # 판 가장자리에 붙은 양면 패드라 한 면으로는 돌아갈 수 없다
    return _board(8, 8, [('N1', 1.0, 4, 1.2, ['F', 'B']), ('N1', 7.0, 4, 1.2, ['F', 'B']),
                         ('N2', 4, 1.0, 1.2, ['F', 'B']), ('N2', 4, 7.0, 1.2, ['F', 'B'])], wide=['N1'])


def keepout_board():                    # 윗면은 세로 벽 전체, 아랫면은 벽 위쪽 대부분이 금지
    return _board(8, 5, [('N1', 1.5, 2.5, 1.2, ['F', 'B']), ('N1', 6.5, 2.5, 1.2, ['F', 'B'])],
                  keepouts=[{'layer': 'F', 'rect': [3.5, 0, 4.5, 5]}, {'layer': 'B', 'rect': [3.5, 1.5, 4.5, 5]}])


def tree_board():                       # 넷 G 셋째 패드는 첫 배선 가운데에서 가지를 친다(T자), S가 그 가지를 가로지른다
    return _board(9, 7, [('G', 1.5, 1.5, 1.2, ['F']), ('G', 6.5, 1.5, 1.2, ['F']), ('G', 4.5, 6.0, 1.2, ['F']),
                         ('S', 1.0, 3.8, 1.2, ['F']), ('S', 8.0, 3.8, 1.2, ['F'])], wide=['G'])


def corridor_board():                   # 두 넷이 한 통로(두 면 모두 위아래 금지)를 나란히 지난다. 둘 다 아래쪽으로 붙으려 한다
    walls = [{'layer': L, 'rect': r} for L in 'FB' for r in ([3, 0, 6, 1.8], [3, 3.4, 6, 6])]
    return _board(9, 6, [('A', 1.8, 4.5, 0.8, ['F']), ('A', 7.2, 4.5, 0.8, ['F']),
                         ('B', 0.8, 5.2, 0.8, ['F']), ('B', 8.2, 5.2, 0.8, ['F'])], keepouts=walls)


def wall_board():                       # 두 면 모두 판을 가로지르는 금지 벽: 이을 수 없다
    return _board(8, 5, [('N1', 1.5, 2.5, 1.2, ['F', 'B']), ('N1', 6.5, 2.5, 1.2, ['F', 'B'])],
                  keepouts=[{'layer': L, 'rect': [3.5, 0, 4.5, 5]} for L in 'FB'])


# --- 실제 기하(폭 포함) ---

def _pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(a, b, c, d):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def _seg_seg(a, b, c, d):
    if _cross(a, b, c, d):
        return 0.0
    return min(_pt_seg(a, c, d), _pt_seg(b, c, d), _pt_seg(c, a, b), _pt_seg(d, a, b))


def _in_rect(p, r, eps=0.0):
    return r[0] + eps < p[0] < r[2] - eps and r[1] + eps < p[1] < r[3] - eps


def _seg_rect(a, b, r):
    if _in_rect(a, r) or _in_rect(b, r):
        return 0.0
    cs = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    return min(_seg_seg(a, b, cs[i], cs[(i + 1) % 4]) for i in range(4))


def _pad_rect(p):
    return (p['x'] - p['w'] / 2, p['y'] - p['h'] / 2, p['x'] + p['w'] / 2, p['y'] + p['h'] / 2)


def _copper(r, board):
    """(넷, 면들, 종류, 기하, 반지름): 패드 사각형, 배선 선분(폭/2), 비아(지름/2, 두 면)."""
    out = [(p['net'], p['layers'], 'rect', _pad_rect(p), 0.0) for p in board['pads']]
    for t in r['tracks']:
        out += [(t['net'], [t['layer']], 'seg', (a, b), t['width'] / 2) for a, b in zip(t['pts'], t['pts'][1:])]
    out += [(v['net'], ['F', 'B'], 'seg', ((v['x'], v['y']),) * 2, board['rules']['via_d'] / 2) for v in r['vias']]
    return out


def _dist(a, b):
    if a[2] == 'rect':
        a, b = b, a
    return _seg_rect(*a[3], b[3]) if b[2] == 'rect' else _seg_seg(*a[3], *b[3])


def min_gap(r, board):
    """같은 면에 있는 서로 다른 넷 구리 사이의 가장 좁은 틈(패드끼리는 빼고)."""
    cu = _copper(r, board)
    gaps = [_dist(a, b) - a[4] - b[4] for i, a in enumerate(cu) for b in cu[i + 1:]
            if a[0] != b[0] and set(a[1]) & set(b[1]) and 'seg' in (a[2], b[2])]
    return min(gaps, default=math.inf)


def edge_gap(r, board):
    o = board['outline']
    es = list(zip(o, o[1:] + o[:1]))
    return min((_seg_seg(*c[3], *e) - c[4] for c in _copper(r, board) if c[2] == 'seg' for e in es), default=math.inf)


def inside(p, k):
    return _in_rect(p, k['rect'])


def connected(r, net, board):
    """배선 끝점·꺾임점끼리, 비아는 두 면을, 패드는 그 안의 같은 면 배선 점을 잇는다(선분 중간에 닿은 T자는 안 이은 것으로 본다)."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            x = parent[x]
        return x

    def join(a, b):
        parent[find(a)] = find(b)
    key = lambda L, p: (L, round(p[0], 6), round(p[1], 6))
    pads = [p for p in board['pads'] if p['net'] == net]
    for t in (t for t in r['tracks'] if t['net'] == net):
        for a, b in zip(t['pts'], t['pts'][1:]):
            join(key(t['layer'], a), key(t['layer'], b))
        for i, p in enumerate(pads):
            if t['layer'] in p['layers'] and any(_in_rect(q, _pad_rect(p)) for q in t['pts']):
                join(('pad', i), key(t['layer'], t['pts'][0]))
    for v in (v for v in r['vias'] if v['net'] == net):
        join(key('F', (v['x'], v['y'])), key('B', (v['x'], v['y'])))
    return len({find(('pad', i)) for i in range(len(pads))}) == 1


# --- 시험 ---

def test_two_pads_one_net_get_a_track():
    r = route(two_pad_board())
    assert r['unrouted'] == [] and connected(r, 'N1', two_pad_board())


def test_detours_around_other_net_pad():
    r = route(blocked_board())                     # 두 패드 사이 한가운데에 다른 넷 패드
    assert r['unrouted'] == [] and min_gap(r, blocked_board()) >= 0.2 - 1e-6
    assert connected(r, 'N1', blocked_board()) and edge_gap(r, blocked_board()) >= 0.3 - 1e-6


def test_crossing_nets_use_both_layers_or_vias():
    r = route(cross_board())                       # 십자로 엇갈린 두 넷, 양면 패드
    assert r['unrouted'] == [] and min_gap(r, cross_board()) >= 0.2 - 1e-6
    assert connected(r, 'N1', cross_board()) and connected(r, 'N2', cross_board())
    assert {t['layer'] for t in r['tracks']} == {'F', 'B'}
    assert {t['width'] for t in r['tracks'] if t['net'] == 'N1'} == {0.5}
    assert edge_gap(r, cross_board()) >= 0.3 - 1e-6


def test_keepout_and_edge_respected():
    r = route(keepout_board())
    assert not any(inside(p, k) for t in r['tracks'] for p in t['pts'] for k in keepout_board()['keepouts'] if k['layer'] == t['layer'])
    assert r['unrouted'] == [] and connected(r, 'N1', keepout_board())
    ks = keepout_board()['keepouts']
    assert all(_seg_rect(a, b, k['rect']) >= t['width'] / 2 for t in r['tracks'] for a, b in zip(t['pts'], t['pts'][1:])
               for k in ks if k['layer'] == t['layer'])
    assert all(_seg_rect((v['x'], v['y']), (v['x'], v['y']), k['rect']) >= 0.3 for v in r['vias'] for k in ks)
    assert edge_gap(r, keepout_board()) >= 0.3 - 1e-6


def test_multi_pad_net_is_one_tree():
    r = route(tree_board())
    assert r['unrouted'] == [] and connected(r, 'G', tree_board()) and connected(r, 'S', tree_board())
    assert min_gap(r, tree_board()) >= 0.2 - 1e-6 and edge_gap(r, tree_board()) >= 0.3 - 1e-6
    vs = [(v['x'], v['y']) for v in r['vias']]       # 비아끼리(같은 넷 포함) 구멍이 너무 가깝지 않음
    assert all(math.dist(a, b) >= 0.8 - 1e-6 for i, a in enumerate(vs) for b in vs[i + 1:])


def test_parallel_tracks_keep_clearance():
    r = route(corridor_board())
    assert r['unrouted'] == [] and connected(r, 'A', corridor_board()) and connected(r, 'B', corridor_board())
    assert min_gap(r, corridor_board()) >= 0.2 - 1e-6


def test_unroutable_net_is_reported_without_copper():
    r = route(wall_board())
    assert r['unrouted'] == ['N1'] and r['tracks'] == [] and r['vias'] == []


def test_net_scoped_keepout_blocks_only_its_nets():
    """keepouts의 nets: 그 넷 배선·비아만 사각형에 못 들어간다(배선 가장자리·비아 가장자리까지). 다른 넷 금지면 곧장 지나간다."""
    band = [3.5, 1.6, 4.5, 3.4]
    board = lambda nets: _board(8, 5, [('N1', 1.5, 2.5, 1.2, ['F']), ('N1', 6.5, 2.5, 1.2, ['F'])],
                                keepouts=[{'layer': L, 'rect': band, 'nets': nets} for L in 'FB'])
    r = route(board(['N1']))
    assert r['unrouted'] == [] and connected(r, 'N1', board(['N1']))
    assert all(_seg_rect(a, b, band) >= t['width'] / 2 - 1e-6 for t in r['tracks'] for a, b in zip(t['pts'], t['pts'][1:]))
    assert all(_seg_rect((v['x'], v['y']), (v['x'], v['y']), band) >= 0.3 - 1e-6 for v in r['vias'])
    r = route(board(['N2']))
    assert any(_in_rect(q, band) for t in r['tracks'] for q in t['pts']) or \
        any(_seg_rect(a, b, band) == 0 for t in r['tracks'] for a, b in zip(t['pts'], t['pts'][1:]))
