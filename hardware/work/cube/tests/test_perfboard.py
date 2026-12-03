from work.cube.params import P
from work.cube import perfboard as pb
from work.boards import perf
from work import circuit_data as cd

# A2 전선 자리 → 회로 원본의 상대 핀. 회로 원본은 V5_A1을 V_A1, V3을 3V3이라 부른다
ALIAS = {'J_P1': 'P1.1', 'J_P2': 'P2.1', 'J_INP': 'U1.IN+', 'J_INN': 'U1.IN-', 'J_OUTP': 'U1.OUT+', 'J_OUTN': 'U1.OUT-',
         'J_5V': 'A1.5V', 'J_GND': 'A1.G', 'J_3V3': 'A1.3V3', 'J_IR': 'A1.GPIO1', 'J_CONTACT': 'A1.GPIO2',
         'J_VBAT': 'A1.GPIO4', 'J_DOCK': 'A1.GPIO5', 'J_HOLD': 'A1.GPIO6', 'J_BTNN': 'A1.GPIO7',
         'J_BTN': 'SW2.1', 'J_BTNGND': 'SW2.2', 'J_S1NO': 'S1.NO', 'J_S1COM': 'S1.COM'}
RENAME = {'V5_A1': 'V_A1', 'V3': '3V3'}
ON_A2 = [r for r in cd.C.parts if r not in ('A1', 'U1', 'B1', 'J-BAT', 'P1', 'P2', 'SW2', 'S1')]


def test_board_passes_geometry_and_connectivity_check():
    assert perf.check(pb.board()) == []


def test_sot23_third_leg_side_follows_datasheet_top_view():
    # 위에서 본 SOT-23은 1번 왼쪽 아래, 2번 오른쪽 아래, 3번 위(onsemi CASE 318, AOS AO3401A 1쪽 그림)
    top = perf.Part('Q', '', 'SOT23-ON', 'A', {'1': (0, 0), '2': (1, 0), '3': (0, 1)})
    assert perf.sot_geometry(top)[2] == ((0, 1), (1, 1))
    bottom = perf.Part('Q', '', 'SOT23-ON', 'B', {'1': (0, 0), '2': (1, 0), '3': (0, -1)})
    assert perf.sot_geometry(bottom)[2] == ((0, -1), (1, -1))
    bad = perf.Board('t', 3, 3, [perf.Part('Q', '', 'SOT23-ON', 'A', {'1': (1, 1), '2': (2, 1), '3': (1, 0)})],
                     {'a': {'Q.1'}, 'b': {'Q.2'}, 'c': {'Q.3'}}, [], limits={})
    assert any('실물 방향과 반대쪽' in e for e in perf.check(bad))


def test_every_pin_matches_the_schematic():
    assert perf.schematic_mismatch(pb.board(), cd.C, ALIAS, RENAME, ON_A2) == []


def test_d1_center_and_values():
    d1 = next(x for x in pb.PARTS if x.ref == 'D1')
    assert d1.pins == {'A': (5, 5), 'K': (6, 5)} and d1.face == 'B'
    val = {x.ref: x.value for x in pb.PARTS}
    assert (val['R1'], val['R2'], val['R3'], val['R8']) == ('47', '1k', '100k', '10k')
    assert (val['R4'], val['R5']) == ('200k', '100k')
    assert (val['R13'], val['R14'], val['R15'], val['Q4'], val['D6']) == ('47k', '100k', '10k', 'MMBT3904', '1N4148W')
    assert (val['C1'], val['C2'], val['C3'], val['C4']) == ('10n', '100n', '10u', '100u')
    assert (val['R9'], val['R10'], val['R11'], val['R12']) == ('100k', '10k', '100k', '100k')
    assert (val['Q2'], val['Q3']) == ('AO3401A', 'MMBT3904')


def test_sot_third_leg_neighbours_are_safe():
    """3번 다리 반대 패드: Q2는 같은 넷(V5_A1), Q3·Q4는 빈 패드."""
    b = pb.board()
    q = {x.ref: x for x in pb.PARTS}
    assert set(perf.sot_geometry(q['Q2'])[2]) == {(7, 0), (7, 1)} and pb.pin_hole('C4.1') == (7, 0)
    assert set(perf.sot_geometry(q['Q3'])[2]) == {(7, 3), (8, 3)} and (8, 3) in b.free_ok
    assert set(perf.sot_geometry(q['Q4'])[2]) == {(3, 4), (3, 3)} and (3, 3) in b.free_ok


def test_csv_written(tmp_path):
    pb.write_csv(tmp_path)
    rows = (tmp_path / 'A2_실장표.csv').read_text(encoding='utf-8-sig').splitlines()
    assert rows[0] == '부품,값,패키지,면,핀,열,행,X(mm),Y(mm)'
    assert len(rows) == 1 + sum(len(x.pins) for x in pb.PARTS)
    wires = (tmp_path / 'A2_배선표.csv').read_text(encoding='utf-8-sig').splitlines()
    assert len(wires) == 1 + len(pb.WIRES)
