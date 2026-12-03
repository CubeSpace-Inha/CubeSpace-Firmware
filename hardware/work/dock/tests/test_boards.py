from work.dock import boards as db
from work.boards import perf


def test_boards_pass_geometry_and_connectivity_check():
    for name, (make, _) in db.BOARDS.items():
        assert perf.check(make()) == [], name


def test_pogo_pins_match_dock_document():
    """03-도크 3.2절: 간격 15.24(2.54 × 6), P1 = (cx − 7.62, cy − L_m/2 + 5), L = 35면 cy − 12.5."""
    pins = {p.ref: p.pins[''] for p in db.POGO_PARTS if p.ref in ('P+', 'P-')}
    (c1, r1), (c2, r2) = pins['P+'], pins['P-']
    assert (c2 - c1) * db.PITCH == 15.24 and r1 == r2
    ox, oy = db.POGO_ORIGIN
    assert abs(ox + c1 * db.PITCH + 7.62) < 1e-9 and abs(oy + r1 * db.PITCH + 12.5) < 1e-9


def test_screws_sit_under_the_wall():
    """나사 중심은 포켓 안쪽 면(cy − 17.8, L = 35)에서 2 이상 밖."""
    oy = db.POGO_ORIGIN[1]
    for _, r in db.SCREWS:
        assert oy + r * db.PITCH <= -17.8 - 2.0


def test_ptc_is_in_series_with_the_plus_pin():
    n = db.POGO_NETS
    assert n['BUS5V'] == {'J_BP', 'J_PTC1'} and n['POGO+'] == {'J_PTC2', 'P+'} and 'P-' in n['GND']
