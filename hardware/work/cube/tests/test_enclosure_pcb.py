"""주문한 A2 PCB(output/cube-pcb)의 실제 부품 자리로 외함 간섭을 본다. 만능기판 자리 검사는 test_enclosure 그대로.
자리 = 저장된 보드의 패드 중심(a2_pads.json), 면·높이·눕힌 Q1 몸체 = 명세(a2pcb_spec.json), 평면 치수 = perf.PKG.
눕힌 원통(저항·DO-41)은 원기둥 + 다리, 칩·SOD·SOT는 다리 끝까지 상자, LED는 Ø L 원기둥."""
import itertools, json, math
from pathlib import Path
import manifold3d as m
import pytest
from work.boards import perf
from work.cube import a2pcb, enclosure as en, perfboard as pb
from work.cube.params import P

OUT = Path(__file__).resolve().parents[3] / 'output' / 'cube-pcb'
SPEC = json.loads((OUT / 'a2pcb_spec.json').read_text(encoding='utf-8'))
PADS = json.loads((OUT / 'a2_pads.json').read_text(encoding='utf-8'))
PKG = {x.ref: x.pkg for x in pb.PARTS} | {r: x.pkg for r, (x, _) in a2pcb.SPARE.items()}
LEAD_D = 0.8        # 눕힌 원통 다리 지름 상한(가정)


def _prism(c, u, a, b, z0, z1):
    """중심 c, 길이 방향 단위 벡터 u, 반길이 a, 반폭 b."""
    n = (-u[1], u[0])
    pts = [(c[0] + s * a * u[0] + t * b * n[0], c[1] + s * a * u[1] + t * b * n[1]) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return m.Manifold.extrude(m.CrossSection([pts]), z1 - z0).translate([0, 0, z0])


def _rod(a, b, z, d):
    """a → b(XY) 수평 원기둥, 축 높이 z."""
    ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return (m.Manifold.cylinder(math.dist(a, b), d / 2, d / 2, en.SEG).rotate([0, 90, 0]).rotate([0, 0, ang])
            .translate([a[0], a[1], z]))


def pcb_bodies(p: P):
    """{ref: 몸체}. KiCad (kx, ky) → 큐브 (a2_x0 + kx, a2_y1 − ky). F = 윗면(z_a2_top 위), B = 아랫면(z_a2 아래)."""
    out = {}
    for s in SPEC['parts']:
        ref, h, k = s['ref'], s['h'], perf.PKG[PKG[s['ref']]]
        q = [(p.a2_x0 + PADS[f'{ref}.{n}']['x'], p.a2_y1 - PADS[f'{ref}.{n}']['y']) for n in s['pads']]
        face, sg = (p.z_a2, -1) if s['side'] == 'B' else (p.z_a2_top, 1)
        z0, z1 = sorted((face, face + sg * h))
        a, b = q[0], q[1]
        u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
        c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if k['kind'] == 'sot':                    # 몸체 중심 = 1·2번 가운데와 3번의 가운데
            body = _prism(((c[0] + q[2][0]) / 2, (c[1] + q[2][1]) / 2), u, k['D'] / 2, k['HE'] / 2, z0, z1)
        elif k['kind'] == 'chip':
            body = _prism(c, u, k['L'] / 2, k['W'] / 2, z0, z1)
        elif k['kind'] == 'sod':
            body = _prism(c, u, k['HE'] / 2, k['W'] / 2, z0, z1)
        elif k['kind'] == 'axial':                # 면에 눕힌 원기둥, 다리는 축 높이로 패드까지 가서 면으로 꺾임
            za = face + sg * k['D'] / 2
            e = (u[0] * k['L'] / 2, u[1] * k['L'] / 2)
            body = _rod((c[0] - e[0], c[1] - e[1]), (c[0] + e[0], c[1] + e[1]), za, k['D']) + _rod(a, b, za, LEAD_D)
            for x, y in (a, b):
                body += en.cyl(x, y, min(za, face), max(za, face), LEAD_D)
        elif k['kind'] == 'radial':
            body = en.cyl(c[0], c[1], z0, z1, k['L'])
        else:                                     # 눕힌 TO-92: 명세 몸체 사각형을 패드 1이 옮긴 만큼
            x0, y0, x1, y1 = s['flat_body']
            dx, dy = (PADS[f'{ref}.1'][v] - s['targets']['1'][i] for i, v in enumerate('xy'))
            body = en.box(p.a2_x0 + x0 + dx, p.a2_y1 - y1 - dy, z0, p.a2_x0 + x1 + dx, p.a2_y1 - y0 - dy, z1)
        out[ref] = body
    return out


@pytest.fixture(scope='module', params=[35.0, 40.0])
def built(request):
    p = P(L=request.param)
    solids = {n: getattr(en, n)(p) for n in en.NAMES}
    solids.update({k: v for k, v in en.keepouts(p).items() if not k.startswith('A2')})   # 만능기판 몸체·A2 판은 뺌
    # 충전 모듈 상자는 A2 윗면부터다. 그 아래 구역 높이(1.5)는 윗면 부품 자리(01-큐브 4.2: 부품 위 캡톤·폼 0.6, 그 위 U1)
    x0, y0, _, x1, y1, z1 = solids['충전 모듈'].bounding_box()
    solids['충전 모듈'] = en.box(x0, y0, p.z_a2_top + SPEC['zones'][0]['max_h'], x1, y1, z1)
    return p, solids, pcb_bodies(p)


def test_every_pcb_part_has_a_body(built):
    _, _, bodies = built
    assert set(bodies) == {s['ref'] for s in SPEC['parts']}
    assert all(b.volume() > 0.1 for b in bodies.values())


def test_pcb_parts_do_not_intersect_enclosure(built):
    _, solids, bodies = built
    for (ref, b), (n, s) in itertools.product(bodies.items(), solids.items()):
        if (ref, n) != ('D1', 'D1'):              # 외함의 D1 입체는 이 LED 자신
            assert (b ^ s).volume() < 0.01, f'{ref} x {n}'


def test_r3_keeps_clearance_to_lid_notch(built):
    """뚜껑 S1 받침 앞벽의 R3 홈 옆면과 R3 몸체 사이는 가로로 ≥ 0.3(01-큐브: 부품–외함 ≥ 0.3)."""
    p, solids, bodies = built
    wy0, wy1 = p.s1_box[1] - 1.2, p.s1_box[1] - 0.2                 # 앞벽 y 구간
    x0, y0, z0, x1, y1, z1 = (bodies['R3'] ^ en.box(0, wy0, 0, 99, wy1, 99)).bounding_box()   # 벽 구간 안 몸체(다리 제외)
    assert (en.box(x0 - 0.3, wy0, z0, x1 + 0.3, wy1, z1) ^ solids['lid']).volume() < 0.01
