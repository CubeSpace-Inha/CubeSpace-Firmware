"""CB-35 Rev E 외함. manifold3d CSG. 모든 입체는 조립 위치 좌표로 만든다."""
from pathlib import Path
import numpy as np, trimesh
import manifold3d as m
from .params import P
from . import perfboard as pb
from work.boards import perf

SEG = 64

def box(x0, y0, z0, x1, y1, z1):
    return m.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])

def cyl(x, y, z0, z1, d, d_top=None):
    r0 = d / 2; r1 = (d_top if d_top is not None else d) / 2
    return m.Manifold.cylinder(z1 - z0, r0, r1, SEG).translate([x, y, z0])

def cylx(x0, x1, y, z, d):
    """X축 방향 원기둥. 옆벽의 버튼에 쓴다."""
    return m.Manifold.cylinder(x1 - x0, d / 2, d / 2, SEG).rotate([0, 90, 0]).translate([x0, y, z])

def button_slit(p: P):
    """오른쪽 벽(+X)에서 빼는 C자 틈. 아래쪽 BTN_HINGE 폭은 남겨 경첩으로 쓴다."""
    x0, x1 = p.L - p.WALL - 0.01, p.L + 0.01
    ring = cylx(x0, x1, p.c, p.btn_z, p.BTN_D) - cylx(x0 - 0.01, x1 + 0.01, p.c, p.btn_z, p.BTN_D - 2 * p.BTN_SLIT)
    return ring - box(x0 - 0.02, p.c - p.BTN_HINGE / 2, p.btn_z - p.BTN_D / 2 - 1, x1 + 0.02, p.c + p.BTN_HINGE / 2, p.btn_z)

def rprism(x0, y0, x1, y1, r, z0, z1):
    cs = m.CrossSection.square([x1 - x0 - 2 * r, y1 - y0 - 2 * r]).translate([x0 + r, y0 + r]).offset(r, m.JoinType.Round, 2.0, SEG)
    return m.Manifold.extrude(cs, z1 - z0).translate([0, 0, z0])

def cprism(x0, y0, x1, y1, c, z0, z1, corners=('fl', 'fr', 'bl', 'br')):
    """모서리를 c만큼 깎은 사각 기둥. f=앞(y0), b=뒤(y1), l=왼(x0), r=오(x1)."""
    pts = []
    pts += [(x0 + c, y0), (x1 - c, y0)] if 'fl' in corners and 'fr' in corners else \
           [(x0 + c, y0), (x1, y0)] if 'fl' in corners else [(x0, y0), (x1 - c, y0)] if 'fr' in corners else [(x0, y0), (x1, y0)]
    pts += [(x1, y0 + c)] if 'fr' in corners else []
    pts += [(x1, y1 - c), (x1 - c, y1)] if 'br' in corners else [(x1, y1)]
    pts += [(x0 + c, y1), (x0, y1 - c)] if 'bl' in corners else [(x0, y1)]
    pts += [(x0, y0 + c)] if 'fl' in corners else []
    seen = []; [seen.append(q) for q in pts if q not in seen]
    return m.Manifold.extrude(m.CrossSection([seen]), z1 - z0).translate([0, 0, z0])

def a2_bodies(p: P):
    """A2 부품 몸체(perf.footprints의 body)를 조립 좌표 상자로. 키는 '아랫면 R3'·'윗면 C4'."""
    out = {}
    ox, oy = p.hole(0, 0)
    for x in pb.PARTS:
        for f, kind, r, h in perf.footprints(x):
            if kind == 'body' and h:
                z0, z1 = (p.z_a2 - h, p.z_a2) if f == 'B' else (p.z_a2_top, p.z_a2_top + h)
                out[('아랫면 ' if f == 'B' else '윗면 ') + x.ref] = box(ox + r[0], oy + r[1], z0, ox + r[2], oy + r[3], z1)
    return out

def keepouts(p: P):
    c = p.c; x0, y0, z0, x1, y1, z1 = p.s1_box
    k = {
        'A1': box(c - p.A1 / 2, c - p.A1 / 2, p.z_a1_0, c + p.A1 / 2, c + p.A1 / 2, p.z_a1_top),
        'A2': cprism(p.a2_x0, p.a2_y0, p.a2_x1, p.a2_y1, p.A2_CHAMFER, p.z_a2, p.z_a2_top, corners=('fl', 'fr')),
        '충전 모듈': box(c - p.CHG_W / 2, p.a2_y1 - p.CHG_D - 0.5, p.z_a2_top, c + p.CHG_W / 2, p.a2_y1 - 0.5, p.z_bat0 - 0.1),
        '배터리': box(c - p.BAT_W / 2, c - p.BAT_D / 2, p.z_bat0 + p.TRAY_FLOOR, c + p.BAT_W / 2, c + p.BAT_D / 2, p.z_bat1),
        'S1': box(x0, y0, z0, x1, y1, z1),
        'D1': cyl(c, c, p.z_d1_tip, p.z_a2, 3.0),
        'SW2': box(*p.sw2_box),
    }
    for i, (bx, by) in enumerate(p.boss_xy):
        # 뚜껑 구간은 생크 Ø1.9, 보스 구간은 골지름 Ø1.5(나사산이 파일럿 Ø1.6을 파고드는 것은 의도된 간섭)
        k[f'뚜껑 나사 {i + 1}'] = cyl(bx, by, p.SKID + 0.3, p.z_floor, 1.9) + cyl(bx, by, p.z_floor, p.z_floor + 4.5, 1.5)
    for i, (px, py) in enumerate(p.contacts):
        k[f'접점 나사 {i + 1}'] = cyl(px, py, p.SKID + 0.3, p.z_floor + 3.0, 2.0) + cyl(px, py, p.z_floor, p.z_floor + 1.6, 4.4)
    k.update({f'A2 {ref}': b for ref, b in a2_bodies(p).items()})
    return k

def body_without_cutouts(p: P):
    outer = rprism(0, 0, p.L, p.L, p.R_OUT, p.z_floor, p.L)
    cavity = rprism(p.WALL, p.WALL, p.L - p.WALL, p.L - p.WALL, 1.5, p.z_floor, p.z_win0)
    return outer - cavity

def body(p: P):
    c = p.c
    s = body_without_cutouts(p)
    step = (p.WIN + 0.3) / 2
    s -= box(c - step, c - step, p.z_win0, c + step, c + step, p.z_win1)
    s -= box(c - p.WIN_OPEN / 2, c - p.WIN_OPEN / 2, p.z_win1 - 0.01, c + p.WIN_OPEN / 2, c + p.WIN_OPEN / 2, p.L + 0.01)
    for bx, by in p.boss_xy:
        wx, wy = (p.WALL if bx < c else p.L - p.WALL), (p.WALL if by < c else p.L - p.WALL)
        web = box(min(bx, wx), min(by, wy), p.z_floor, max(bx, wx), max(by, wy), p.z_a2)
        s += (cyl(bx, by, p.z_floor, p.z_a2, 2 * p.BOSS_R) + web) - cyl(bx, by, p.z_floor - 0.01, p.z_a2 + 0.01, p.BOSS_PILOT)
    s -= button_slit(p)
    s += cylx(p.L - p.WALL - p.btn_nub_h, p.L - p.WALL + 0.01, p.c, p.btn_z, p.BTN_NUB_D)   # SW2를 누르는 돌기
    return s

def lid(p: P):
    c = p.c
    s = rprism(0, 0, p.L, p.L, p.R_OUT, p.SKID, p.z_floor)
    a, b = p.WALL + 0.2, p.L - p.WALL - 0.2
    lipz = p.z_floor + 1.2
    lip = box(a, a, p.z_floor, b, b, lipz) - box(a + 1.0, a + 1.0, p.z_floor - 0.01, b - 1.0, b - 1.0, lipz + 0.01)
    for bx, by in p.boss_xy:                                   # 보스 자리
        lip -= box(bx - 3.2, by - 3.2, p.z_floor - 0.01, bx + 3.2, by + 3.2, lipz + 0.01)
    for px, py in p.contacts:                                  # 접점 너트 자리
        lip -= box(px - 2.6, a - 0.01, p.z_floor - 0.01, px + 2.6, a + 1.01, lipz + 0.01)
    x0, y0, z0, x1, y1, z1 = p.s1_box                         # S1 뒤쪽
    lip -= box(x0 - 1.5, b - 1.01, p.z_floor - 0.01, x1 + 1.5, b + 0.01, lipz + 0.01)
    s += lip
    for qx, qy in p.pillar_xy:
        s += cyl(qx, qy, p.z_floor, p.z_a2, p.PILLAR_D)
    ch = p.z_floor + p.S1_FACE + 3.0                           # S1 받침
    # 앞벽은 A2 아래로 0.8 들어오므로 R3 몸체 x 구간에서 z_a2 − 2.6 − 0.3까지 낮춘다(R3 겹침, I-12). 홈 폭은 몸체 양옆 0.3씩 더(부품–외함 ≥ 0.3). A2 뒤 끝 밖 0.2도 함께.
    # J_IR(3,8) 전선은 −Y로 뺀다
    r3x0, _, _, r3x1, _, _ = a2_bodies(p)['아랫면 R3'].bounding_box()
    s += box(x0 - 1.0, y0 - 1.2, p.z_floor, x1 + 1.0, y0 - 0.2, ch) - box(r3x0 - 0.3, y0 - 1.21, p.z_a2 - 2.6 - 0.3, r3x1 + 0.3, y0 - 0.19, ch + 0.01)
    s += box(x0 - 1.0, y1 + 0.2, p.z_floor, x1 + 1.0, min(y1 + 1.2, b), ch)   # L=35에서는 턱 자리(b)까지 0.51 두께
    s += box(x0 - 1.2, y0 - 1.2, p.z_floor, x0 - 0.2, y1 + 0.2, ch)
    # +X 끝 벽은 레버가 지나가도록 가운데를 비우고 양쪽 기둥만 남긴다
    s += box(x1 + 0.2, y0 - 1.2, p.z_floor, x1 + 1.2, y0 + 0.6, ch) + box(x1 + 0.2, y1 - 0.6, p.z_floor, x1 + 1.2, y1 + 0.2, ch)
    # S1 레버 쪽 면을 받치는 레일(레버 폭 3의 양옆)
    s += box(x0, y0, p.z_floor, x1, y0 + 0.7, z0) + box(x0, y1 - 0.7, p.z_floor, x1, y1, z0)
    for bx, by in p.boss_xy:
        s -= cyl(bx, by, p.SKID - 0.01, p.z_floor + 0.01, 2.2) + cyl(bx, by, p.SKID - 0.01, p.SKID + 1.0, 4.2, 2.2)
    s -= cyl(c, c, p.SKID - 0.01, p.z_floor + 0.01, p.IR_HOLE)
    px, py = p.plunger_xy
    s -= cyl(px, py, p.SKID - 0.01, p.z_floor + 0.01, p.PLUNGER_D)
    w = p.PLG_FLANGE_D / 2 + 0.2                                  # 레버 끝과 플랜지가 뚜껑 면 아래로 내려갈 홈
    s -= box(px - 3.5, py - w, p.z_pocket, px + w, py + w, p.z_floor + 0.01)
    for qx, qy in p.contacts:
        s -= cyl(qx, qy, p.SKID - 0.01, p.z_floor + 0.01, 2.1)
        s -= cyl(qx, qy, p.SKID - 0.01, p.SKID + 0.3, 4.0) + cyl(qx, qy, p.SKID + 0.29, p.z_floor + 0.01, 4.0, 2.1)
    return s

def window(p: P):
    h = p.WIN / 2
    return cprism(p.c - h, p.c - h, p.c + h, p.c + h, p.WIN_CHAMFER, p.z_win0, p.z_win1)

def baffle(p: P):
    h = p.WIN / 2
    s = cprism(p.c - h, p.c - h, p.c + h, p.c + h, p.WIN_CHAMFER, p.z_a1_top, p.z_win0)
    cell = p.LED_PITCH - 0.6
    for i in range(8):
        for j in range(8):
            x = p.c + (i - 3.5) * p.LED_PITCH; y = p.c + (j - 3.5) * p.LED_PITCH
            s -= box(x - cell / 2, y - cell / 2, p.z_a1_top - 0.01, x + cell / 2, y + cell / 2, p.z_win0 + 0.01)
    return s

def tray(p: P):
    c = p.c
    a, b = p.WALL + p.TRAY_GAP, p.L - p.WALL - p.TRAY_GAP
    outline = cprism(a, a, b, b, p.TRAY_CHAMFER, p.z_a2_top, p.z_a1_0)
    walls = box(a, a, p.z_a2_top, a + p.TRAY_WALL, b, p.z_a1_0) + box(b - p.TRAY_WALL, a, p.z_a2_top, b, b, p.z_a1_0)
    floor = box(a, a, p.z_bat0, b, b, p.z_bat0 + p.TRAY_FLOOR)
    reach = (p.inner - p.A1) / 2 + 2.0                         # 안쪽 벽 기준 턱 끝
    zl = p.z_bat1 + 0.3
    ledges = m.Manifold()
    for sx in (1, -1):
        xw = (a + p.TRAY_WALL) if sx == 1 else (b - p.TRAY_WALL)      # 벽 안쪽 면
        xe = (p.WALL + reach) if sx == 1 else (p.L - p.WALL - reach)  # 턱 끝
        d = abs(xe - xw)
        prof = m.CrossSection([[(0, zl + d), (d, zl + d), (d, p.z_a1_0), (0, p.z_a1_0)]]) if zl + d < p.z_a1_0 else None
        tri = m.CrossSection([[(0, zl), (d, zl + d), (0, zl + d)]])
        for cs in filter(None, [prof, tri]):
            solid = m.Manifold.extrude(cs, b - a).rotate([90, 0, 0]).translate([0, b, 0])   # 단면(XZ)을 Y로 밀기
            solid = solid if sx == 1 else solid.mirror([1, 0, 0])
            ledges += solid.translate([xw, 0, 0])
    x0, y0, z0, x1, y1, z1 = p.sw2_box
    pocket = box(x0, y0 - 0.2, z0 - 0.2, b + 0.01, y1 + 0.2, z1 + 0.2)          # SW2 주머니. 벽 쪽으로 열림
    groove = box(b - 1.0, a, p.btn_z - 0.8, b + 0.01, p.c, p.btn_z + 0.8)        # 전선 2가닥이 앞쪽 통로로 나가는 홈
    return ((walls + floor + ledges) ^ outline) - pocket - groove

def plunger(p: P):
    """S1 플런저. 들었을 때(플랜지가 홈 바닥에 놓인 위치)로 만든다. 윗대는 C5에서 잘라 맞춘다."""
    px, py = p.plunger_xy
    z1 = p.z_pocket + p.PLG_FLANGE_T
    return (cyl(px, py, -p.PLG_OUT, p.z_pocket, p.PLG_D) + cyl(px, py, p.z_pocket, z1, p.PLG_FLANGE_D)
            + cyl(px, py, z1, z1 + p.plg_stem, p.PLG_D))

NAMES = {'body': '몸통', 'lid': '바닥뚜껑', 'window': '상면창', 'baffle': '칸막이격자', 'tray': '배터리트레이', 'plunger': 'S1플런저'}

def export_all(p: P, outdir):
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    g = globals()
    for fn, name in NAMES.items():
        me = g[fn](p).to_mesh()
        t = trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts))
        if fn == 'body':                                       # 윗면을 베드에: 뒤집어서 내보냄
            t.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0], [p.c, p.c, p.L / 2]))
        t.apply_translation([0, 0, -t.bounds[0][2]])
        t.export(outdir / f'{name}.stl')
