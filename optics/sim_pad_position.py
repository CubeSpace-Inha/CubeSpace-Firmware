"""패드 Rev B 위치 인식 몬테카를로 시뮬레이션.

  python3 optics/sim_pad_position.py

패드 설계 값만 쓴다.
실측 전이라 모르는 값(센서 지향성 m, 상판 빛점 크기, 잡음, 이득 보정 잔차)은 범위로 돌린다.
모형: 상판 아랫면 빛점 = 고른 확산 광원, 센서 = cos^m 수광 → 신호 ∝ cos^(3+m)θ.
m=1이면 1/(1+(r/h)²)² 과 같다.
"""
import numpy as np

PITCH = 50 / 3                                   # 센서 간격 16.67
SX = 33.67 + PITCH * np.arange(11)      # 센서 열
SY = 33.5 + PITCH * np.arange(7)        # 센서 행
SPOT_X, SPOT_Y = (34.5, 199.5), (34.33, 132.67)   # 큐브 몸체가 LED 영역 안일 때 빛점 범위
H = {10: 8.8, 12: 10.8, 15: 13.8, 19: 17.8}               # 광학 공간 → 센서 끝~상판 아랫면
VPK = 1000.0                                     # 센서 바로 위 신호 mV (T1 목표 0.6~1.4 V의 가운데)
N = 4000
rng = np.random.default_rng(0)


def response(px, py, h, m, blur):
    """빛점 (px,py) N개 → 센서 7×11 신호(센서 바로 위 = 1)."""
    k = np.linspace(-2, 2, 7) * blur if blur else np.zeros(1)
    w = np.exp(-0.5 * (k / blur) ** 2) if blur else np.ones(1)
    f = lambda dx, dy: (1 + (dx**2 + dy**2) / h**2) ** (-(3 + m) / 2)
    out, ref = 0, 0
    for ox, wx in zip(k, w):
        for oy, wy in zip(k, w):
            dx = px[:, None, None] + ox - SX[None, None, :]
            dy = py[:, None, None] + oy - SY[None, :, None]
            out = out + wx * wy * f(dx, dy)
            ref = ref + wx * wy * f(ox, oy)
    return out / ref


def centroid(v, fixed=None):
    """가장 센 센서 주변 3×3(격자 안으로 당김) 가중 중심. → 창 중심 (x,y), 치우침 u (간격 단위)."""
    n = len(v)
    r, c = np.unravel_index(v.reshape(n, -1).argmax(1), v.shape[1:])
    r, c = r.clip(1, 5), c.clip(1, 9)
    if fixed:
        r, c = np.full(n, fixed[0]), np.full(n, fixed[1])
    i = np.arange(n)[:, None, None]
    win = v[i, (r[:, None] + [-1, 0, 1])[:, :, None], (c[:, None] + [-1, 0, 1])[:, None, :]].clip(0)
    s = win.sum((1, 2))
    ux = (win.sum(1) @ [-1, 0, 1]) / s
    uy = (win.sum(2) @ [-1, 0, 1]) / s
    return SX[c], SY[r], ux, uy


def curve(h, m, blur):
    """보정 곡선: 잡음 없는 모형에서 한 축으로 빛점을 옮기며 u(t)를 구해 뒤집는다.
    ponytail: 다른 축 위치를 무시한 1차원 곡선. 잔차가 크면 2차원 표로."""
    t = np.linspace(-1, 1, 401)
    _, _, u, _ = centroid(response(SX[5] + t * PITCH, np.full(401, SY[3]), h, m, blur), fixed=(3, 5))
    assert (np.diff(u) > 0).all()
    return u, t


def curve_edge(h, m, blur):
    """가장자리 곡선: 바깥에 센서가 없는 끝 줄. 빛점을 끝 센서(행 0)에서 안쪽 행 1까지 옮기며 u = 안쪽 줄 / 합."""
    t = np.linspace(0, 1, 401)
    v = response(np.full(401, SX[5]), SY[0] + t * PITCH, h, m, blur)[:, 0:2, 4:7].clip(0)
    u = v[:, 1].sum(1) / v.sum((1, 2))
    assert (np.diff(u) > 0).all()
    return u, t


def track_window(v):
    """펌웨어 추적 창 3행 × 4열 위치(펌웨어 03 6.4). v = 직전 프레임 7×11 값."""
    r, c = np.unravel_index(v.argmax(), v.shape)
    right = v[r, c + 1] if c < 10 else -np.inf
    left = v[r, c - 1] if c > 0 else -np.inf
    return int(np.clip(r - 1, 0, 4)), int(np.clip(c - 1 if right >= left else c - 2, 0, 7)), 3, 4


def estimate(v, win, u_t, u_e):
    """좌표 추정 기준 구현(소프트웨어 02 5절 4~6단계). v = 7×11 값, win = (r0, c0, h, w), 반환 = 패드 판 좌표.
    축마다: 창 안 최댓값이 격자 끝 줄이면 있는 두 줄 + 가장자리 곡선, 아니면 창 안쪽으로 민 세 줄 + 대칭 곡선."""
    r0, c0, hh, ww = win
    sub = v[r0:r0 + hh, c0:c0 + ww]
    r, c = np.unravel_index(sub.argmax(), sub.shape)

    def lines(i, lo, n, last):
        if i in (0, last):
            return ([0, 1] if i == 0 else [last - 1, last]), i
        k = int(np.clip(i, lo + 1, lo + n - 2))
        return [k - 1, k, k + 1], k

    rows, rc = lines(r + r0, r0, hh, 6)
    cols, cc = lines(c + c0, c0, ww, 10)
    w = v[np.ix_(rows, cols)].clip(0)
    s = w.sum()

    def t_of(sums, k):
        if len(sums) == 2:
            return np.interp(sums[1] / s, *u_e) if k == 0 else -np.interp(sums[0] / s, *u_e)
        return np.interp((sums[2] - sums[0]) / s, *u_t)

    return SX[cc] + PITCH * t_of(w.sum(0), cc), SY[rc] + PITCH * t_of(w.sum(1), rc)


def check_estimate(h, m, blur, n=2000):
    """선개발 가상 광학(시험 벡터 문서)의 합격 기준: 잡음 0에서 정지 최대 ≤ 1.0 mm, 200 mm/s p95 ≤ 0.5 mm."""
    u_t, u_e = curve(h, m, blur), curve_edge(h, m, blur)
    g = np.random.default_rng(7)
    px, py = g.uniform(*SPOT_X, n), g.uniform(*SPOT_Y, n)
    a = g.uniform(0, 2 * np.pi, n)
    qx, qy = (px + 10 * np.cos(a)).clip(*SPOT_X), (py + 10 * np.sin(a)).clip(*SPOT_Y)   # 200 mm/s × 50 ms
    vp, vq = response(px, py, h, m, blur), response(qx, qy, h, m, blur)
    still = [np.hypot(*(np.subtract(estimate(vp[i], track_window(vp[i]), u_t, u_e), (px[i], py[i])))) for i in range(n)]
    move = [np.hypot(*(np.subtract(estimate(vq[i], track_window(vp[i]), u_t, u_e), (qx[i], qy[i])))) for i in range(n)]
    return max(still), np.percentile(move, 95)


def run(h, m, blur, noise, gain, cal=None):
    """cal = 보정 곡선을 만든 (h, m, blur). None이면 실제와 같음, 'raw'면 보정 없음."""
    px, py = rng.uniform(*SPOT_X, N), rng.uniform(*SPOT_Y, N)
    ideal = VPK * response(px, py, h, m, blur)
    g = ideal * (1 + rng.normal(0, gain, ideal.shape))          # 이득 보정 잔차
    u_t = ([-1, 1], [-1, 1]) if cal == 'raw' else curve(*(cal or (h, m, blur)))
    est = lambda v: (lambda cx, cy, ux, uy: np.stack(
        [cx + PITCH * np.interp(ux, *u_t), cy + PITCH * np.interp(uy, *u_t)], 1))(*centroid(v))
    e_nf = est(g)
    e = est((g + rng.normal(0, noise, g.shape)).clip(0, 1600))  # 6 dB 범위 0~1600 mV
    err = np.hypot(*(e - np.stack([px, py], 1)).T)
    jit = np.hypot(*(e - e_nf).T)
    return np.percentile(err, 95), err.max(), np.percentile(jit, 95)


def demo():
    for gap, want in ((10, .05), (12, .09), (15, .17), (19, .28)):          # 설계 표와 대조
        got = response(np.array([SX[5] + PITCH]), np.array([SY[3]]), H[gap], 1, 0)[0, 3, 5]
        assert abs(got - want) < .01, (gap, got)
    assert run(H[15], 1, 0, 0, 0)[0] < 1.5                       # 잡음·오차 0이면 곡선 잔차만 남음
    still, move = check_estimate(H[19], 1, 4)                     # 선개발 가상 광학 기본값
    assert still <= 1.0 and move <= 0.5, (still, move)


if __name__ == '__main__':
    demo()
    print('# 패드 Rev B 위치 인식 시뮬레이션 결과\n')
    print(f'`optics/sim_pad_position.py` 출력. 빛점 {N}개 무작위(유효 영역 전체), Vpk {VPK:.0f} mV, 단위 mm.')
    print('m = 센서 지향성 지수(1 = 설계 가정, 클수록 좁음), 빛점 σ = 상판 아랫면 빛점 크기. 둘 다 미실측.\n')

    print('## 1. 이웃/중심 비율 (T2 기준 ≥ 8 %)\n\n| 광학 공간 | m | 빛점 σ 0 | σ 4 | σ 8 |\n|---:|---:|---:|---:|---:|')
    for gap, h in H.items():
        for m in (1, 2, 4):
            r = [response(np.array([SX[5] + PITCH]), np.array([SY[3]]), h, m, b)[0, 3, 5] for b in (0, 4, 8)]
            print(f'| {gap} | {m} | ' + ' | '.join(f'{x:.1%}' for x in r) + ' |')

    print('\n## 2. 위치 오차 p95 / 최대 (T6 기준 p95 ≤ 5), 이득 잔차 3 %\n')
    print('| 광학 공간 | m | 빛점 σ | 잡음 2 mV | 5 mV | 10 mV |\n|---:|---:|---:|---:|---:|---:|')
    for gap, h in H.items():
        for m in (1, 2, 4):
            for b in (0, 4, 8):
                cells = ['{:.1f} / {:.1f}'.format(*run(h, m, b, nz, .03)[:2]) for nz in (2, 5, 10)]
                print(f'| {gap} | {m} | {b} | ' + ' | '.join(cells) + ' |')

    print('\n## 3. 이득 잔차의 영향 (m 1, 빛점 σ 4, 잡음 5 mV): 오차 p95\n\n| 광학 공간 | 0 % | 3 % | 5 % | 10 % | 20 % |\n|---:|---:|---:|---:|---:|---:|')
    for gap, h in H.items():
        print(f'| {gap} | ' + ' | '.join(f'{run(h, 1, 4, 5, g)[0]:.1f}' for g in (0, .03, .05, .1, .2)) + ' |')

    print('\n## 4. 정지 큐브의 좌표 떨림 p95 (m 1, 빛점 σ 4) — 밀기 감지 10 mm와 비교\n\n| 광학 공간 | 잡음 2 mV | 5 mV | 10 mV | 20 mV |\n|---:|---:|---:|---:|---:|')
    for gap, h in H.items():
        print(f'| {gap} | ' + ' | '.join(f'{run(h, 1, 4, nz, .03)[2]:.2f}' for nz in (2, 5, 10, 20)) + ' |')

    print('\n## 5. 보정 곡선이 실제와 다를 때 (실제: 빛점 σ 4, 잡음 5 mV, 이득 잔차 3 %): 오차 p95 / 최대\n')
    print('| 광학 공간 | 실제 m | 곡선 일치 | 곡선은 m 1·σ 0으로 만듦 | 보정 없음 |\n|---:|---:|---:|---:|---:|')
    for gap, h in H.items():
        for m in (1, 2, 4):
            cells = ['{:.1f} / {:.1f}'.format(*run(h, m, 4, 5, .03, cal)[:2]) for cal in (None, (h, 1, 0), 'raw')]
            print(f'| {gap} | {m} | ' + ' | '.join(cells) + ' |')

    print('\n## 6. 스캔 시간 [계산, 설계 가정: 안정화 0.3 ms, 읽기 0.08 ms]\n')
    for name, addr, ch in (('전체 77개', 11, 7), ('추적 3행×4열', 4, 3)):
        print(f'- {name}: 1회 읽기 {addr * (.3 + ch * .08):.1f} ms, 4회 읽기 {addr * (.3 + ch * .32):.1f} ms')
