"""출력 전 검사: 점이 메시 안에 있는지, 실측 부품 상자와의 틈, 오버행(서포트가 필요한 아래 면)."""
import numpy as np

from work.print import stlio


def _column_hits(tris, cols):
    """xy 기둥마다 +z 광선이 면과 만나는 높이. (기둥 번호, z) 두 배열."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    # xy 투영 삼각형의 무게중심 좌표 분모
    den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(den) > 1e-12
    a, b, c, den = a[ok], b[ok], c[ok], den[ok]
    lo = np.minimum(np.minimum(a, b), c)
    hi = np.maximum(np.maximum(a, b), c)
    # 광선이 정점·모서리를 정확히 지나는 경우를 피하려고 xy를 아주 조금 비튼다
    px = cols[:, 0] + 1.234e-6
    py = cols[:, 1] + 2.345e-6
    ks, zs = [], []
    for i in range(0, len(cols), 2048):
        x, y = px[i:i + 2048, None], py[i:i + 2048, None]
        r, t = np.nonzero((x >= lo[:, 0]) & (x <= hi[:, 0]) & (y >= lo[:, 1]) & (y <= hi[:, 1]))
        if len(r) == 0:
            continue
        l0 = ((b[t, 1] - c[t, 1]) * (x[r, 0] - c[t, 0]) + (c[t, 0] - b[t, 0]) * (y[r, 0] - c[t, 1])) / den[t]
        l1 = ((c[t, 1] - a[t, 1]) * (x[r, 0] - c[t, 0]) + (a[t, 0] - c[t, 0]) * (y[r, 0] - c[t, 1])) / den[t]
        l2 = 1 - l0 - l1
        hit = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        ks.append(r[hit] + i)
        zs.append((l0 * a[t, 2] + l1 * b[t, 2] + l2 * c[t, 2])[hit])
    if not ks:
        return np.zeros(0, int), np.zeros(0)
    return np.concatenate(ks), np.concatenate(zs)


def inside(tris, pts):
    """pts(n,3)가 닫힌 메시 안에 있는지. +z 방향 광선이 면을 몇 번 지나는지(홀수 = 안).
    같은 xy 기둥의 점은 광선 하나를 같이 쓴다."""
    pts = np.asarray(pts, float)
    out = np.zeros(len(pts), bool)
    if len(pts) == 0:
        return out
    cols, ci = np.unique(np.round(pts[:, :2], 6), axis=0, return_inverse=True)
    ci = ci.ravel()
    k, zh = _column_hits(tris, cols)
    if len(k) == 0:
        return out
    span = float(max(np.abs(zh).max(), np.abs(pts[:, 2]).max()) * 2 + 10)
    key = np.sort(k * span + zh)
    ends = np.searchsorted(key, np.arange(len(cols)) * span + span / 2)  # 기둥마다 마지막 hit 다음 자리
    above = ends[ci] - np.searchsorted(key, ci * span + pts[:, 2], side='right')
    return above % 2 == 1


def box_points(lo, hi, step=0.1):
    # 경계를 포함해 찍는다(가운데만 찍으면 틈이 step/2만큼 넓게 나온다)
    axes = [np.linspace(l, h, max(2, int(np.ceil((h - l) / step)) + 1)) for l, h in zip(lo, hi)]
    if any(len(ax) == 0 for ax in axes):
        return np.zeros((0, 3))
    g = np.meshgrid(*axes, indexing='ij')
    return np.stack([q.ravel() for q in g], 1)


def gap(tris, lo, hi, steps=(0.0, 0.09, 0.19, 0.29, 0.49)):
    """상자(lo, hi)와 메시 사이 틈. 상자를 c만큼 부풀렸을 때 처음 겹치는 c를 돌려준다: 틈 < c.
    -1이면 부풀리지 않아도 겹친다(0.05 안쪽으로 줄인 상자 기준). 끝까지 안 겹치면 inf(틈 ≥ 0.49).
    단계가 0.3이 아니라 0.29인 까닭: 0.3을 돌려주면 틈 0.25도 "0.3"으로 보여 0.3 규칙을 통과해 버린다."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    mn, mx = stlio.bbox(tris)
    for c in steps:
        d = -0.05 if c == 0 else c
        l, h = lo - d, hi + d
        if np.any(h <= mn) or np.any(l >= mx):
            continue
        l, h = np.maximum(l, mn), np.minimum(h, mx)
        if inside(tris, box_points(l, h)).any():
            return -1.0 if c == 0 else c
    return float('inf')


def overhangs(tris, max_angle=45.0, bed=0.05):
    """베드에 닿지 않으면서 수직에서 max_angle보다 더 누운 아래 면을 이어진 덩어리로 묶는다.
    각 덩어리: 넓이, 높이 범위, xy 범위, 짧은 변(브리지 길이 추정)."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    area = np.linalg.norm(n, axis=1) / 2
    nz = n[:, 2] / (2 * area + 1e-12)
    sel = (nz < -np.sin(np.radians(max_angle))) & (tris[:, :, 2].max(1) > bed) & (area > 1e-9)
    t = tris[sel]
    if len(t) == 0:
        return []
    out = []
    for p in stlio.components(t):
        mn, mx = stlio.bbox(p)
        pa = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2
        out.append({'area': float(pa), 'z': (float(mn[2]), float(mx[2])),
                    'x': (float(mn[0]), float(mx[0])), 'y': (float(mn[1]), float(mx[1])),
                    'span': float(min(mx[0] - mn[0], mx[1] - mn[1]))})
    return out


def islands(tris, bed=0.05):
    """베드에 닿지 않는 덩어리(따로 떨어진 메시)의 최저 높이 목록. 서포트 없이는 뽑히지 않는다.
    overhangs()의 '짧은 브리지' 판정은 받침이 있는지 보지 않으므로 이 검사로 떠 있는 섬을 따로 잡는다."""
    return [float(stlio.bbox(p)[0][2]) for p in stlio.components(tris) if stlio.bbox(p)[0][2] > bed]
