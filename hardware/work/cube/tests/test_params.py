import math, pytest
from work.cube.params import P

def test_stack_35():
    p = P(L=35.0)
    assert p.z_floor == pytest.approx(1.9)
    assert p.z_a2 == pytest.approx(7.6) and p.z_a2_top == pytest.approx(9.2)
    assert p.z_bat0 == pytest.approx(12.8) and p.z_bat1 == pytest.approx(19.3)
    assert p.z_win1 == pytest.approx(34.3) and p.z_win0 == pytest.approx(33.5)
    assert p.z_a1_top == pytest.approx(31.0) and p.z_a1_0 == pytest.approx(21.5)
    assert p.slack == pytest.approx(1.2)

def test_slack_40():
    assert P(L=40.0).slack == pytest.approx(6.2)

def test_d1_is_at_cube_center():
    for L in (35.0, 40.0):
        p = P(L=L)
        (xa, ya), (xk, yk) = p.hole(5, 5), p.hole(6, 5)
        assert ((xa + xk) / 2, ya) == pytest.approx((p.c, p.c))

def test_d1_fits_under_a2():
    p = P()
    assert p.z_a2 - p.z_d1_tip >= p.D1_LEN       # 3 mm LED 몸체 길이

def test_s1_clear_of_a2_and_wall():
    p = P()
    x0, y0, z0, x1, y1, z1 = p.s1_box
    assert y0 - p.a2_y1 >= 0.3 and (p.L - p.WALL) - y1 >= 0.3
    assert z1 <= p.z_bat0 - 0.3                   # 트레이 바닥 아래

def test_insert_chamfers_clear_boss():
    p = P()
    for margin, cham in [(p.a2_x0 - p.WALL, p.A2_CHAMFER), (p.TRAY_GAP, p.TRAY_CHAMFER),
                         ((p.inner - p.WIN) / 2, p.WIN_CHAMFER), ((p.inner - p.A1) / 2, 0.0)]:
        assert 2 * margin + cham >= p.boss_reach + 0.4

def test_check_all_positive():
    for L in (35.0, 40.0):
        for name, v in P(L=L).check().items():
            assert v >= 0, name

def test_button_and_sw2():
    for L in (35.0, 40.0):
        p = P(L=L)
        assert p.btn_z == pytest.approx((p.z_a2_top + p.z_a1_0) / 2)
        x0, y0, z0, x1, y1, z1 = p.sw2_box
        assert x1 <= p.tray_x1 + 1e-9                          # 트레이와 함께 아래에서 넣을 수 있다
        assert x0 - (p.tray_x1 - p.TRAY_WALL) >= 0.6 - 1e-9    # 주머니 뒤에 남는 벽
        assert 0.1 <= p.btn_nub_h <= p.TRAY_GAP
        assert p.btn_z - p.BTN_D / 2 >= p.z_a2 + 0.3           # 버튼이 보스 구간 위
        assert p.btn_z + p.BTN_D / 2 <= p.z_win0 - 0.3         # 버튼이 창 단차 아래

def test_sw1_is_gone():
    assert not hasattr(P(), 'sw1_x') and not hasattr(P(), 'SW1_SLOT_W')
