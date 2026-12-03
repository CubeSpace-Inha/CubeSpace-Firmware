from work.pad import boards as pb
from work.boards import perf
from work import circuit_data as cd

# 전선 자리 → 회로 원본에서 같은 넷을 가진 핀(회로에 따로 이름이 없는 외부선)
CTRL_ALIAS = {**{f'J_SIG{k}': f'M{k}.SIG' for k in range(7)},
              **{f'J_D{i}': f'RP{i}.1' for i in range(4)},
              'J_DGND': 'U-P2.7GND', 'J_MGND': 'M0.GND', 'J_3V3M': 'M0.VCC', 'J_3V3S': 'S0_0.2C',
              'J_LEN': 'RE1.1', 'J_ADP': 'Q-P1.3C', 'C-MB.+': 'C-MB.1', 'C-MB.-': 'C-MB.2'}
DATA_ALIAS = {**{f'J_DIN{i}': f'RP{i}.1' for i in range(4)}, **{f'J_DOUT{i}': f'RPD{i}.1' for i in range(4)},
              'J_CGND': 'U-P1.GND', 'J_DGND': 'L0_000.GND', 'J_5VL': 'F-P1.2', 'J_OE': 'R_G.1'}
IN_ALIAS = {'J_DCP': 'PS-P.+', 'J_DCN': 'PS-P.-', 'J_QP4D': 'Q-P4.5~8D', 'J_QP4S': 'Q-P4.1·2·3S', 'J_QP3S': 'Q-P3.1·2·3S',
            'J_QP3D': 'Q-P3.5~8D', 'J_STRIP+': 'L0_000.VDD', 'J_STRIP-': 'L0_000.GND',
            'J_CP+': 'C-P1a.1', 'J_CP-': 'C-P1a.2', 'J_FP': 'F-P1.1',
            'J_OE': 'U-P2.1OE', 'J_ADP': 'RA3.2', 'J_LEN': 'U-P1.GPIO17'}


def test_all_boards_pass_geometry_and_connectivity_check():
    for name, (make, _) in pb.BOARDS.items():
        assert perf.check(make()) == [], name


def test_control_board_matches_schematic():
    on = [f'RL{k}' for k in range(7)] + [f'CF{k}' for k in range(7)] + ['RF', 'RA3', 'C-MB', 'C-MF', 'U-P1']
    assert perf.schematic_mismatch(pb.ctrl_board(), cd.P, CTRL_ALIAS, expect=on) == []


def test_data_board_matches_schematic():
    on = ['U-P2', 'C-U2'] + [f'{r}{i}' for r in ('RP', 'RD', 'RPD') for i in range(4)]
    assert perf.schematic_mismatch(pb.data_board(), cd.P, DATA_ALIAS, expect=on) == []


def test_input_board_matches_schematic():
    on = ['Q-P4', 'Q-P3', 'Q-P1', 'Q-P2', 'RA1', 'RA2', 'RE1', 'RE2', 'RE3', 'R_G', 'R_G4', 'RB']
    assert perf.schematic_mismatch(pb.input_board(), cd.P, IN_ALIAS, expect=on) == []


def test_pin_assignment_is_the_same_in_board_and_schematic():
    assert sorted(pb.ADC, key=pb.ADC.get) == [f'GPIO{g}' for g in cd.ADC]
    assert sorted(pb.DATA, key=pb.DATA.get) == [f'GPIO{g}' for g in cd.DATA]
    assert cd.P.parts['U-P1']['pins'][f'GPIO{cd.LED_EN_GPIO}'] == 'LED_EN' and 'U-P1.GPIO17' in pb.CTRL_NETS['LED_EN']


def test_antenna_and_usb_areas_stay_clear():
    """안테나 끝 +x 약 5 mm(문서 1.4절)와 USB 플러그 자리. 금지 영역 검사는 check가 하므로 영역 자체가 빠지지 않았는지만 본다."""
    b = pb.ctrl_board()
    zones = {(f, why) for f, *_, why in b.keepout}
    assert {('A', '안테나'), ('B', '안테나'), ('A', 'USB 플러그')} <= zones
    assert (11, 0) in b.reserved and 'GPIO6' not in pb.ZERO_PINS


def test_input_board_gate_and_detect_transistors_face_the_right_way():
    q = {p.ref: p for p in pb.IN_PARTS}
    for ref in ('Q-P1', 'Q-P2'):
        _, _, cands = perf.sot_geometry(q[ref])
        assert q[ref].pins['C'] in cands
        assert set(cands) - {q[ref].pins['C']} <= set(pb.IN_FREE)


def test_cap_and_buffer_feeds_sit_on_busbars_and_ground_meets_once():
    """어댑터 뒤 도체는 9 A 이상: 470 µF 쌍·버퍼 전원선은 AWG30을 거치지 않고 면 A 모선 구멍에 얹는다.
    입력 기판–데이터 기판 사이 GND 선(J_PGND)은 없다(데이터 기판 GND는 J_DGND → 체인 0 GND로만 어댑터에 닿음)."""
    b = pb.input_board()
    holes = perf.pin_holes(b)
    bus = {h for w in b.wires if w.face == 'A' and w.kind == 'bridge' for h in w.path}
    for ref in ('J_CP+', 'J_CP-', 'J_FP'):
        assert holes[ref] in bus, ref
        assert not any(w.kind == 'ins' and holes[ref] in w.path for w in b.wires), ref
    assert 'J_5VL' not in holes
    for make in (pb.input_board, pb.data_board):
        assert 'J_PGND' not in perf.pin_holes(make())
