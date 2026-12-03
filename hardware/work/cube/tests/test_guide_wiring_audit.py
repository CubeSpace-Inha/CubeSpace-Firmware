"""Geometry and connectivity regressions for the guide's actual jumpers."""
from copy import deepcopy
import pytest
pytest.skip('옛 조립 가이드(START 47~84단계)의 A2 배선 감사. A2를 새 배치(perfboard.py, 06-기판-납땜)로 바꿔 대상이 사라짐',
            allow_module_level=True)
from work.check_a2_wiring import (
    audit, distance_to_segment, electrical_check, interior_crossing,
    load_routes, rectangle_interval,
)


def test_crossing_excludes_landings_and_detects_strict_crossing():
    assert interior_crossing((0, 0), (2, 2), (0, 2), (2, 0)) == (1, 1)
    assert interior_crossing((0, 0), (1, 0), (1, 0), (1, 1)) is None
    assert interior_crossing((0, 0), (2, 0), (1, 0), (3, 0)) is None
    assert distance_to_segment((1, 1), (0, 0), (2, 0)) == 1
    assert distance_to_segment((3, 0), (0, 0), (2, 0)) == 1


def test_body_interval_handles_crossing_edge_and_parallel_lines():
    assert rectangle_interval((-1, 1), (3, 1), (0, 0, 2, 2)) == (.25, .75)
    assert rectangle_interval((-1, 0), (3, 0), (0, 0, 2, 2)) is None
    assert rectangle_interval((0, 3), (2, 3), (0, 0, 2, 2)) is None
    assert rectangle_interval((1, -1), (1, 3), (0, 0, 2, 2)) == (.25, .75)


def test_connectivity_check_detects_missing_and_misassigned_jumper():
    routes = load_routes()
    assert electrical_check(routes)[0]['passed']
    missing = electrical_check([r for r in routes if r['step'] != 84])[0]
    assert 'HOLD_ISO' in missing['disconnected_nets']
    wrong = deepcopy(routes)
    wrong[0]['net'] = 'GND'
    assert electrical_check(wrong)[0]['endpoint_errors'] == [47]


def test_unmeasured_fit_is_never_reported_as_pass():
    result = audit()
    assert result['result'] == 'NOT_VERIFIED'
    assert result['electrical']['passed']
    assert result['unknowns']
    assert next(r for r in result['routes'] if r['step'] == 59)['path'] == [(11, 3), (10, 2), (10, 1)]
    # A center-hit cannot be resolved by thinner wire; the guide now uses the CAD routes, which have none.
    assert {x['step'] for x in result['foreign_pin_approaches'] if x['center_hit']} == set()
    for scenario in result['diameter_scenarios']:
        assert scenario['crossing_required_mm'] == pytest.approx(
            2 * scenario['wire_od_mm'] + scenario['height_allowance_mm'])
