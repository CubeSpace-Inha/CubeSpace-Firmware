import itertools, numpy as np, pytest, trimesh
from work.cube.params import P
from work.cube import perfboard as pb
from work.cube import enclosure as en

PARTS = ['body', 'lid', 'window', 'baffle', 'tray', 'plunger']

def mesh(m):
    me = m.to_mesh()
    return trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts))

@pytest.fixture(scope='module', params=[35.0, 40.0])
def built(request):
    p = P(L=request.param)
    return p, {n: getattr(en, n)(p) for n in PARTS}, en.keepouts(p)

def test_each_part_is_one_watertight_solid(built):
    p, parts, _ = built
    for n, m in parts.items():
        assert m.status().name == 'NoError', n
        assert len(m.decompose()) == 1, f'{n} is in pieces'
        assert mesh(m).is_watertight, n

def test_outer_envelope(built):
    p, parts, _ = built
    allp = parts['body'] + parts['lid']
    x0, y0, z0, x1, y1, z1 = allp.bounding_box()
    assert (x0, y0, z0) == pytest.approx((0, 0, p.SKID), abs=1e-6)
    assert (x1, y1, z1) == pytest.approx((p.L, p.L, p.L), abs=1e-6)

def test_printed_parts_do_not_intersect(built):
    _, parts, _ = built
    for a, b in itertools.combinations(PARTS, 2):
        assert (parts[a] ^ parts[b]).volume() < 0.01, f'{a} x {b}'

def test_components_do_not_intersect_printed_parts(built):
    _, parts, keep = built
    for (kn, k), (pn, m) in itertools.product(keep.items(), parts.items()):
        assert (k ^ m).volume() < 0.01, f'{kn} x {pn}'

def test_a2_bottom_parts_are_keepouts(built):
    _, _, keep = built
    assert {f'A2 아랫면 {x.ref}' for x in pb.PARTS if x.face == 'B' and x.pkg not in ('WIRE', 'JOINT')} <= set(keep)   # I-12: 뚜껑 받침벽–R3 겹침을 위 검사가 잡는다
    assert 'A2 윗면 C4' in keep                                                       # 충전 모듈 앞 1210(높이 2.8)과 트레이

def test_everything_inserted_from_below_clears_the_bosses(built):
    p, parts, keep = built
    body = parts['body']
    low = body.trim_by_plane([0, 0, -1], -p.z_a2)          # Z <= z_a2 인 부분(보스가 있는 구간)
    for n in ['window', 'baffle', 'tray']:
        m = parts[n]; z0 = m.bounding_box()[2]
        assert (m.translate([0, 0, p.z_floor - z0]) ^ low).volume() < 0.01, n
    for n in ['A1', 'A2', '배터리', 'SW2']:
        k = keep[n]; z0 = k.bounding_box()[2]
        assert (k.translate([0, 0, p.z_floor - z0]) ^ low).volume() < 0.01, n

def test_tray_with_sw2_slides_past_the_button_nub(built):
    p, parts, keep = built
    moving = parts['tray'] + keep['SW2']
    for dz in np.arange(0.0, p.btn_z, 1.0):                           # 조립 위치에서 아래로 빼 본다
        assert (moving.translate([0, 0, -dz]) ^ parts['body']).volume() < 0.01, dz

def test_side_walls_have_only_the_button_slit(built):
    p, parts, _ = built
    removed = en.body_without_cutouts(p) - parts['body']
    side = removed.trim_by_plane([0, 0, -1], -(p.z_win0 - 0.1))      # 상면 개구 제외
    pieces = [q for q in side.decompose() if q.volume() > 0.05]
    assert len(pieces) == 1                                           # 버튼 틈 하나뿐. USB 구멍 없음
    x0, y0, z0, x1, y1, z1 = pieces[0].bounding_box()
    assert x0 >= p.L - p.WALL - 1e-6                                  # 오른쪽 벽 안에만 있다
    assert (y1 - y0) == pytest.approx(p.BTN_D, abs=0.05) and (z0 + z1) / 2 == pytest.approx(p.btn_z, abs=0.3)
    ring_area = np.pi * ((p.BTN_D / 2) ** 2 - (p.BTN_D / 2 - p.BTN_SLIT) ** 2)
    assert pieces[0].volume() < ring_area * p.WALL                    # 고리 전체보다 작다 = 경첩이 남아 있다

def test_button_nub_reaches_toward_sw2(built):
    p, parts, keep = built
    probe = en.cylx(p.L - p.WALL - p.btn_nub_h + 0.02, p.L - p.WALL, p.c, p.btn_z, p.BTN_NUB_D - 0.2)
    assert (probe - parts['body']).volume() < 1e-4                    # 돌기가 채워져 있다
    gap = (p.L - p.WALL - p.btn_nub_h) - keep['SW2'].bounding_box()[3]
    assert gap == pytest.approx(p.BTN_NUB_GAP, abs=1e-6)

def test_ir_hole_is_centered_and_open(built):
    p, parts, _ = built
    probe = en.cyl(p.c, p.c, 0, p.z_floor + 1, p.IR_HOLE - 0.2)
    assert (probe ^ parts['lid']).volume() < 1e-6

def test_export(tmp_path):
    en.export_all(P(), tmp_path)
    for n in ['몸통', '바닥뚜껑', '상면창', '칸막이격자', '배터리트레이', 'S1플런저']:
        t = trimesh.load(tmp_path / f'{n}.stl')
        assert t.is_watertight and t.volume > 10, n

def test_plunger_lifts_and_presses_s1(built):
    p, parts, keep = built
    top = parts['plunger'].bounding_box()[5]
    assert parts['plunger'].bounding_box()[2] == pytest.approx(-p.PLG_OUT)        # 들면 패드 면 아래로 나온다
    assert top + p.PLG_OUT <= p.s1_box[2] - 0.5 + 1e-9                           # 눌려도 S1 몸체에 닿지 않는다
    pressed = parts['plunger'].translate([0, 0, p.PLG_OUT])
    for n in ['body', 'lid']:
        assert (pressed ^ parts[n]).volume() < 0.01, n                           # 눌린 위치에서도 걸리지 않는다
