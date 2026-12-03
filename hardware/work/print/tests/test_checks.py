import numpy as np

from work.print import checks
from work.print.tests.test_stlio import cube


def test_inside_cube():
    t = cube((0, 0, 0), 10)
    r = checks.inside(t, [[5, 5, 5], [5, 5, 11], [-1, 5, 5], [9.9, 9.9, 0.1]])
    assert r.tolist() == [True, False, False, True]


def test_gap_measures_clearance_between_box_and_mesh():
    t = cube((0, 0, 0), 10)
    assert checks.gap(t, [10.25, 0, 0], [12, 10, 10]) == 0.29    # 틈 0.25 → "0.29 미만", 0.3 규칙 실패
    assert checks.gap(t, [10.3, 0, 0], [12, 10, 10]) == 0.49     # 틈 0.3 → 0.3 규칙 통과
    assert checks.gap(t, [9, 0, 0], [12, 10, 10]) == -1.0        # 겹침
    assert checks.gap(t, [11, 0, 0], [12, 10, 10]) == float('inf')


def test_overhang_finds_floating_ceiling_but_not_bed_face():
    floating = cube((0, 0, 5), 2)          # 공중에 뜬 상자: 밑면 하나가 오버행
    on_bed = cube((5, 0, 0), 2)
    o = checks.overhangs(np.concatenate([floating, on_bed]))
    assert len(o) == 1
    assert o[0]['z'] == (5.0, 5.0) and abs(o[0]['area'] - 4.0) < 1e-9


def test_islands_catch_floating_box_that_overhang_size_rule_would_pass():
    floating = cube((0, 0, 5), 2)          # 2 × 2 밑면: '짧은 브리지' 크기라 넓이 규칙만으로는 통과한다
    on_bed = cube((5, 0, 0), 2)
    assert checks.islands(np.concatenate([floating, on_bed])) == [5.0]
    assert checks.islands(on_bed) == []
