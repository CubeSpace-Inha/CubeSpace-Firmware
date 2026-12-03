"""P1S 출력 세트: OpenSCAD로 큐브·도크 부품 STL → 검사 → 판 파일(3MF·STL) → 검사 보고서.
hardware/에서 `python3 -B work/build_print_p1s.py`.
검사(닫힌 메시, 실측 부품 끼움, 도크 방향 키, 오버행, 판 안 배치)가 하나라도 실패하면 판 파일을 만들지 않는다."""
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work.print import checks, stlio  # noqa: E402

HW = Path(__file__).resolve().parents[1]
OUT = HW / 'output' / 'print-p1s'
PAD = HW / 'output' / 'pad-split-v2'
# 샌드박스에서는 arm64 판이 sysctl 차단으로 뜨지 않아 Rosetta(x86_64)로 실행한다
OPENSCAD = ['arch', '-x86_64', '/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD', '--backend=Manifold']

BED = 256.0
MARGIN = 5.0     # 판 가장자리 여유(설계 3절)
GAP = 6.0        # 판 안 부품 사이

# 부품: 이름 → (scad, part, button)
SCAD_PARTS = {
    'cube_body_btn': ('cube/cb364.scad', 'body', True),
    'cube_body_nobtn': ('cube/cb364.scad', 'body', False),
    'cube_lid': ('cube/cb364.scad', 'lid', True),
    'cube_tray_btn': ('cube/cb364.scad', 'tray', True),
    'cube_tray_nobtn': ('cube/cb364.scad', 'tray', False),
    'cube_frame': ('cube/cb364.scad', 'frame', True),
    'cube_cap': ('cube/cb364.scad', 'cap', True),
    'cube_plunger': ('cube/cb364.scad', 'plunger', True),
    'dock_top': ('dock/dock.scad', 'top', True),
    'dock_base': ('dock/dock.scad', 'base', True),
    'dock_cover': ('dock/dock.scad', 'cover', True),
    'dock_coupon': ('dock/dock.scad', 'coupon', True),
}
PAD_PARTS = {
    'pad_left': 'left.stl', 'pad_right': 'right.stl',
    'pad_spacers_19mm_x6': '02_spacers_19mm_x6.stl', 'pad_led_jig': '05_led_alignment_jig.stl',
    'pad_pcb_supports_11plus1': '06_pcb_supports_11plus1.stl', 'pad_tie_bases_x2': '07_tie_bases_x2.stl',
    'pad_coupon_left': 'coupon_left.stl', 'pad_coupon_right': 'coupon_right.stl',
}

# 판: (파일 이름, 설명, [(부품, 개수)])
PLATES = [
    ('plate1_small', '작은 부품: 큐브 2대분 + 패드 부속 + 패드 이음 쿠폰 + 도크 포켓 시험 조각', [
        ('cube_body_btn', 1), ('cube_body_nobtn', 1), ('cube_lid', 2), ('cube_tray_btn', 1),
        ('cube_tray_nobtn', 1), ('cube_frame', 2), ('cube_cap', 1), ('cube_plunger', 3),
        ('dock_coupon', 1), ('pad_spacers_19mm_x6', 1), ('pad_led_jig', 2), ('pad_pcb_supports_11plus1', 1),
        ('pad_tie_bases_x2', 1), ('pad_coupon_left', 1), ('pad_coupon_right', 1)]),
    ('plate2_dock_top', '도크 윗판', [('dock_top', 1)]),
    ('plate3_dock_base', '도크 아래 받침', [('dock_base', 1)]),
    ('plate4_dock_cover', '도크 누름 덮개', [('dock_cover', 1)]),
    ('plate5_pad_left', '패드 왼쪽', [('pad_left', 1)]),
    ('plate6_pad_right', '패드 오른쪽', [('pad_right', 1)]),
]

# 오버행: 이 넓이(mm²) 이하는 무시, 두 변이 모두 이 길이 이하면 구멍 천장·짧은 브리지로 본다
OVH_MIN_AREA = 0.5
OVH_SMALL = 10.0
# 일부러 둔 오버행: (부품, 높이 z) → 이유. 보고서에 적는다
OVH_ALLOWED = {
    ('cube_tray_btn', 2.55): '원본 SW2 받침(3.1 내밂) 아래에 떼는 받침 상자를 넣었다. 받침과 상자 사이 0.2는 서포트 틈',
    ('cube_body_btn', 12.95): '원본 버튼 받침 막대 밑면(2.6 × 15.2). 양 끝이 벽에 붙은 15.2 브리지',
}


def ovh_reason(n, r):
    for (pn, z), why in OVH_ALLOWED.items():
        if pn == n and abs(r['z'][0] - z) < 0.1:
            return why
    return None

# ---------- 큐브 조립(큐브 좌표: 원점 앞-왼쪽 아래, 앞 = 접점 쪽) ----------
L = 36.4


def _xf(t, f):
    return f(t.reshape(-1, 3)).reshape(-1, 3, 3)


def cube_assembly(P, button=True):
    v = 'btn' if button else 'nobtn'
    return {
        '몸통': _xf(P[f'cube_body_{v}'], lambda p: np.c_[p[:, 0], L - p[:, 1], L - p[:, 2]]),
        '뚜껑': P['cube_lid'],
        '트레이': _xf(P[f'cube_tray_{v}'], lambda p: p + [6.0, 1.7, 15.4]),
        '틀': _xf(P['cube_frame'], lambda p: np.c_[1.7 + p[:, 0], 1.7 + 33 - p[:, 1], 34.8 - p[:, 2]]),
    }


# 실측 부품(11/10)을 상자로. (이름, 아래, 위, 닿아도 되는 부품, 설명)
# A2 판은 앞 모서리 5.0 깎임이라 두 상자로 나눈다. 판은 뚜껑 기둥(z 7.2) 위, 아랫면 부품 ≤ 5.4, 윗면 ≤ 1.5.
MEASURED = [
    ('A2 판(뒤)', [3.05, 8.8, 7.2], [33.35, 26.8, 8.8], {'뚜껑'}, '30.3 × 23, 뚜껑 기둥에 얹힘'),
    ('A2 판(앞, 깎인 모서리 사이)', [8.05, 3.8, 7.2], [28.35, 8.8, 8.8], {'뚜껑'}, ''),
    # 뚜껑 받침 기둥이 둥근 Ø2.4(x 3.03~5.43, 30.97~33.37)라 아랫면 부품은 그 사이 0.3 안쪽만 본다
    ('A2 아랫면 부품', [5.75, 3.8, 1.8], [30.65, 26.8, 7.2], set(), '높이 ≤ 5.4(문서), 받침 기둥 사이'),
    ('A2 윗면 부품', [8.05, 3.8, 8.8], [28.35, 26.8, 10.3], set(), '높이 ≤ 1.5(문서)'),
    ('충전 모듈 U1', [4.2, 6.8, 10.9], [32.2, 23.8, 14.9], set(), '28 × 17 × 4, A2 위 캡톤·폼 0.6'),
    ('S1', [11.6, 27.9, 1.5], [24.6, 33.9, 13.5], {'뚜껑'}, '6 × 13 × 12, 넓힌 S1 칸에 세움'),
    ('배터리', [8.2, 1.7, 16.4], [28.2, 34.7, 21.4], {'트레이', '몸통'}, '33 × 20 × 5, 트레이 바닥에 놓임'),
    ('매트릭스', [5.7, 5.7, 28.8], [30.7, 30.7, 33.8], {'틀'}, '25 × 25 × 5, 틀 턱에 닿음'),
    ('매트릭스 USB-C 돌출', [13.7, 30.7, 28.8], [22.7, 31.7, 32.1], {'틀'}, '1 돌출, 폭 9 가정(실측 안 함)'),
]


def inner_points(t, d=0.05):
    """면 가운데를 안쪽으로 d만큼 들인 점. 맞닿기만 한 두 부품은 겹침으로 세지 않는다."""
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    area = np.linalg.norm(n, axis=1) / 2
    keep = area > 1e-3      # Manifold가 남긴 아주 가는 삼각형은 법선이 믿을 만하지 않다
    n = n[keep] / (2 * area[keep, None])
    return t[keep].mean(1) - d * n


def run_scad(name, scad, part, button, dst):
    cmd = OPENSCAD + ['-D', f'part="{part}"', '-D', f'button={str(button).lower()}', '-o', str(dst),
                      str(HW / 'work' / scad)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or 'ERROR' in r.stderr or 'WARNING' in r.stderr:
        raise SystemExit(f'OpenSCAD 실패: {name}\n{r.stderr}')


def load_parts(tmp):
    P = {}
    for name, (scad, part, button) in SCAD_PARTS.items():
        f = tmp / f'{name}.stl'
        run_scad(name, scad, part, button, f)
        P[name] = stlio.load(f)
    for name, f in PAD_PARTS.items():
        P[name] = stlio.load(PAD / f)
    for name, t in P.items():   # 부품 원점 = 최소 모서리(바닥 z = 0)
        P[name] = t - stlio.bbox(t)[0]
    return P


def check_closed(P):
    return [(n, stlio.bad_edges(t)) for n, t in P.items()]


def check_fit(P):
    rows, fails = [], []
    for button in (True, False):
        A = cube_assembly(P, button)
        for name, lo, hi, touch, note in MEASURED:
            g = {pn: checks.gap(pt, lo, hi) for pn, pt in A.items()}
            # 닿으면 안 되는 부품은 0.3, 닿는 부품(얹힘·끼움)은 겹치지만 않으면 된다
            bad = [pn for pn, v in g.items() if v < 0 or (pn not in touch and v < 0.3)]
            rows.append((button, name, g, note, bad))
            fails += [f'{"버튼" if button else "버튼 없음"} {name} ↔ {pn}' for pn in bad]
        # 출력 부품끼리: 서로의 정점이 다른 부품 안에 들어가면 겹침
        names = list(A)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = A[names[i]], A[names[j]]
                n = int(checks.inside(b, inner_points(a)).sum()) + int(checks.inside(a, inner_points(b)).sum())
                if n:
                    fails.append(f'{"버튼" if button else "버튼 없음"} {names[i]} ↔ {names[j]} 겹침 점 {n}')
    return rows, fails


# 뚜껑 판 윗면(1.5)부터 트레이 밑(15.4, 뚜껑 기둥 끝)까지 A2 + 폼 + U1이 쌓인다
STACK = {'A2 실측 높이': 9.0, '캡톤 + 폼': 0.6, 'U1 실측 높이': 4.0}
STACK_ROOM = 15.4 - 1.5


def check_stack():
    used = sum(STACK.values())
    fails = [] if used <= STACK_ROOM else [f'A2 + 폼 + U1 = {used:.1f} > 공간 {STACK_ROOM:.1f}']
    return used, fails


def check_dock_key(P):
    """큐브(뚜껑+몸통)를 포켓 시험 조각에 네 방향으로 넣어 본다. 0°만 들어가야 한다."""
    cp = P['dock_coupon']
    c = 37.0 / 2 + 3          # 시험 조각 안 포켓 중심
    A = cube_assembly(P, True)
    pts = np.concatenate([inner_points(A['뚜껑']), inner_points(A['몸통'])])
    out = {}
    for deg in (0, 90, 180, 270):
        r = np.radians(deg)
        q = pts - [L / 2, L / 2, 0]
        q = np.c_[q[:, 0] * np.cos(r) - q[:, 1] * np.sin(r), q[:, 0] * np.sin(r) + q[:, 1] * np.cos(r), q[:, 2]]
        q = q + [c, c, 3.0 + 0.4]    # 바닥판 3 + 미끄럼 패드 0.4
        out[deg] = int(checks.inside(cp, q).sum())
    fails = []
    if out[0]:
        fails.append(f'바른 방향인데 포켓과 겹침 점 {out[0]}')
    fails += [f'{d}° 돌려 넣었는데 막히지 않음' for d in (90, 180, 270) if out[d] == 0]
    return out, fails


def check_overhangs(P):
    rows, fails = [], []
    for n, t in P.items():
        for z in checks.islands(t):
            fails.append(f'{n}: 베드에 닿지 않는 덩어리(최저 z {z:.2f}) — 서포트 없이 안 뽑힘')
        for r in checks.overhangs(t, max_angle=46):   # 딱 45° 경사면은 서포트 없이 뽑힌다
            if r['area'] <= OVH_MIN_AREA:
                continue
            dx, dy = r['x'][1] - r['x'][0], r['y'][1] - r['y'][0]
            ok = max(dx, dy) <= OVH_SMALL or ovh_reason(n, r) is not None
            rows.append((n, r, dx, dy, ok))
            if not ok:
                fails.append(f'{n}: z {r["z"][0]:.1f} x {r["x"][0]:.1f}~{r["x"][1]:.1f} '
                             f'y {r["y"][0]:.1f}~{r["y"][1]:.1f} 넓이 {r["area"]:.1f}')
    return rows, fails


def flat(t):
    """긴 변을 x로 돌린다(z축 회전이라 출력 방향은 그대로)."""
    s = stlio.bbox(t)[1]
    if s[1] <= s[0]:
        return t
    q = t.reshape(-1, 3)
    return np.c_[q[:, 1], s[0] - q[:, 0], q[:, 2]].reshape(-1, 3, 3)


def layout(P, items):
    """줄 단위 배치(키 큰 것부터). 부품 [(이름, 판 좌표 삼각형)]."""
    if len(items) > 1:
        P = {n: flat(P[n]) for n, _ in items}
    seq = sorted([(n, k) for n, cnt in items for k in range(cnt)],
                 key=lambda nk: -(stlio.bbox(P[nk[0]])[1][1]))
    placed, x, y, row_h = [], MARGIN, MARGIN, 0.0
    lim = BED - MARGIN
    if len(seq) == 1:   # 큰 부품 하나는 판 가운데
        n = seq[0][0]
        s = stlio.bbox(P[n])[1]
        return [(n, P[n] + [(BED - s[0]) / 2, (BED - s[1]) / 2, 0])]
    for n, k in seq:
        s = stlio.bbox(P[n])[1]
        if x + s[0] > lim:
            x, y, row_h = MARGIN, y + row_h + GAP, 0.0
        placed.append((f'{n}_{k + 1}' if dict(items)[n] > 1 else n, P[n] + [x, y, 0]))
        x += s[0] + GAP
        row_h = max(row_h, s[1])
    return placed


def check_plate(placed):
    fails = []
    boxes = []
    for n, t in placed:
        mn, mx = stlio.bbox(t)
        if mn[0] < MARGIN - 1e-6 or mn[1] < MARGIN - 1e-6 or mx[0] > BED - MARGIN + 1e-6 or mx[1] > BED - MARGIN + 1e-6:
            fails.append(f'{n} 판 밖(여유 {MARGIN}): {mn[:2].round(1)}~{mx[:2].round(1)}')
        if mx[2] > BED:
            fails.append(f'{n} 높이 {mx[2]:.1f} > {BED}')
        if stlio.bad_edges(t):   # 옮기거나 돌린 뒤에도 닫혀 있어야 한다
            fails.append(f'{n} 판에 놓은 뒤 메시가 닫히지 않음')
        boxes.append((n, mn, mx))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[1][0] < b[2][0] + 1 and b[1][0] < a[2][0] + 1 and a[1][1] < b[2][1] + 1 and b[1][1] < a[2][1] + 1:
                fails.append(f'{a[0]} ↔ {b[0]} 너무 가까움')
    return fails


def fmt_gap(v):
    return {-1.0: '겹침', 0.09: '< 0.1(맞닿음)', 0.19: '0.1~0.2', 0.29: '0.2~0.3', 0.49: '0.3~0.5'}.get(v, '≥ 0.5')


def report(closed, fit_rows, stack, key, ovh_rows, plates, fails):
    L_ = ['# P1S 출력 세트 검사 보고서', '',
          '`python3 -B work/build_print_p1s.py`가 만든다. 손으로 고치지 않는다.', '',
          f'결과: **{"통과" if not fails else "실패"}**', '']
    if fails:
        L_ += ['## 실패', ''] + [f'- {f}' for f in fails] + ['']
    L_ += ['## 1. 닫힌 메시', '', '| 부품 | 어긋난 모서리 |', '|---|---:|'] + [f'| {n} | {b} |' for n, b in closed] + ['']
    L_ += ['## 2. 실측 부품과 출력 부품 사이 틈', '',
           '큐브 좌표(앞-왼쪽 아래 원점)에 실측 상자를 놓고 상자를 0.09·0.19·0.29·0.49 부풀려 처음 닿는 구간을 적었다(해상도 약 0.1). '
           '닿아도 되는 부품(얹힘·끼움) 말고는 "0.3~0.5" 이상이어야 한다. "< 0.1(맞닿음)"은 얹힘·턱이다.', '',
           '| 판 | 실측 부품 | 몸통 | 뚜껑 | 트레이 | 틀 | 메모 |', '|---|---|---|---|---|---|---|']
    for button, name, g, note, bad in fit_rows:
        L_.append(f'| {"버튼" if button else "버튼 없음"} | {name} | ' + ' | '.join(fmt_gap(g[k]) for k in ('몸통', '뚜껑', '트레이', '틀'))
                  + f' | {note}{" — 실패" if bad else ""} |')
    L_ += ['', f'A2 쌓임: {" + ".join(f"{k} {v}" for k, v in STACK.items())} = {stack:.1f}, '
           f'뚜껑 판 위~트레이 밑 {STACK_ROOM:.1f} → 여유 {STACK_ROOM - stack:.1f}. '
           '다만 A2 판이 뚜껑 기둥(z 7.2) 위에 얹혀서 높이가 나뉜다: 아랫면 부품 ≤ 5.7(뚜껑 판에 닿음, 0.3 두려면 5.4), '
           '윗면 부품 + 폼 + U1 ≤ 15.4 − 8.8 = 6.6. 실측 9를 어느 면이 얼마나 차지하는지는 재지 않았다 — 출력 뒤 확인.',
           '', '## 3. 도크 방향 키', '', '큐브(뚜껑+몸통)를 포켓 시험 조각에 돌려 넣었을 때 포켓 안으로 들어간 큐브 점 수. 0°만 0이어야 한다.', '',
           '| 방향 | 겹친 점 |', '|---|---:|'] + [f'| {d}° | {n} |' for d, n in key.items()] + ['']
    L_ += ['## 4. 오버행(서포트 없이 뽑을 때 공중에 뜨는 아래 면)', '',
           f'수직에서 46°보다 누운 아래 면 중 넓이 {OVH_MIN_AREA} mm² 넘는 것. 두 변이 {OVH_SMALL:.0f} 이하면 구멍 천장이나 짧은 브리지로 본다.', '',
           '| 부품 | 높이 z | x 범위 | y 범위 | 넓이 | 판정 |', '|---|---|---|---|---:|---|']
    for n, r, dx, dy, ok in ovh_rows:
        why = ovh_reason(n, r) or ('구멍 천장·짧은 브리지·1 안팎 내밂' if max(dx, dy) <= OVH_SMALL else '')
        L_.append(f'| {n} | {r["z"][0]:.2f} | {r["x"][0]:.1f}~{r["x"][1]:.1f} | {r["y"][0]:.1f}~{r["y"][1]:.1f} | '
                  f'{r["area"]:.1f} | {"괜찮음" if ok else "실패"}{": " + why if why else ""} |')
    L_ += ['', '## 5. 판', '']
    for fname, desc, placed in plates:
        L_ += [f'### {fname} — {desc}', '', '| 부품 | x | y | 크기(x × y × z) |', '|---|---|---|---|']
        for n, t in placed:
            mn, mx = stlio.bbox(t)
            s = mx - mn
            L_.append(f'| {n} | {mn[0]:.1f} | {mn[1]:.1f} | {s[0]:.1f} × {s[1]:.1f} × {s[2]:.1f} |')
        L_.append('')
    return '\n'.join(L_)


def main():
    tmp = OUT / '_tmp'
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    P = load_parts(tmp)
    fails = []
    closed = check_closed(P)
    fails += [f'{n} 메시가 닫히지 않음(모서리 {b})' for n, b in closed if b and not n.startswith('pad_')]
    fit_rows, f = check_fit(P)
    fails += f
    key, f = check_dock_key(P)
    fails += f
    stack, f = check_stack()
    fails += f
    ovh_rows, f = check_overhangs(P)
    fails += f
    plates = []
    for fname, desc, items in PLATES:
        placed = layout(P, items)
        fails += check_plate(placed)
        plates.append((fname, desc, placed))
    (OUT / 'check_report.md').write_text(report(closed, fit_rows, stack, key, ovh_rows, plates, fails), encoding='utf-8')
    shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print('검사 실패 — 판 파일을 만들지 않았다. output/print-p1s/check_report.md 참고')
        for x in fails:
            print('  -', x)
        sys.exit(1)
    (OUT / 'parts').mkdir(exist_ok=True)
    for n in SCAD_PARTS:
        stlio.save(OUT / 'parts' / f'{n}.stl', P[n])
    shutil.rmtree(OUT / 'plates', ignore_errors=True)
    (OUT / 'plates').mkdir()
    for fname, desc, placed in plates:
        stlio.write_3mf(OUT / 'plates' / f'{fname}.3mf', placed)
    # 쓴 파일을 다시 읽어 닫혀 있는지 본다(저장 과정에서 꼬이지 않았는지)
    bad = [f.name for f in (OUT / 'parts').glob('*.stl') if stlio.bad_edges(stlio.load(f))]
    bad += [f'{f.name}:{n}' for f in (OUT / 'plates').glob('*.3mf') for n, t in stlio.read_3mf(f) if stlio.bad_edges(t)]
    if bad:
        raise SystemExit(f'저장한 파일이 닫히지 않음: {bad}')
    print('통과 — output/print-p1s/ 에 parts/, plates/, check_report.md')


if __name__ == '__main__':
    main()
