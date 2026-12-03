import numpy as np

from work.print import stlio


def cube(o=(0, 0, 0), s=1.0):
    """바깥을 향하는 닫힌 정육면체 12삼각형."""
    o = np.asarray(o, float)
    v = np.array([[x, y, z] for z in (0, 1) for y in (0, 1) for x in (0, 1)], float) * s + o
    f = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4),
         (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    return v[np.array(f)]


def test_closed_cube_has_no_bad_edges_and_positive_volume():
    t = cube()
    assert stlio.bad_edges(t) == 0
    assert abs(stlio.volume(t) - 1.0) < 1e-9


def test_open_mesh_is_detected():
    assert stlio.bad_edges(cube()[:-1]) > 0


def test_components_split_two_separate_cubes():
    t = np.concatenate([cube((5, 0, 0)), cube((0, 0, 0))])
    parts = stlio.components(t)
    assert len(parts) == 2
    assert stlio.bbox(parts[0])[0][0] == 0


def test_stl_and_3mf_round_trip(tmp_path):
    a, b = cube(), cube((3, 0, 0), 2)
    stlio.save(tmp_path / 'a.stl', a)
    assert np.allclose(stlio.load(tmp_path / 'a.stl'), a)
    stlio.write_3mf(tmp_path / 'p.3mf', [('a', a), ('b', b)])
    back = stlio.read_3mf(tmp_path / 'p.3mf')
    assert [n for n, _ in back] == ['a', 'b']
    assert abs(stlio.volume(back[1][1]) - 8.0) < 1e-6
    assert stlio.bad_edges(back[1][1]) == 0
