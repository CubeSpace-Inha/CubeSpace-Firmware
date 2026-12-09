#include <cassert>
#include <cstdio>
#include <initializer_list>
#include "face.h"

using cube_eyes::State;

// 시험 도구: 같은 입력을 ms 동안 1 ms마다 넣고 마지막 출력을 남긴다
struct Rig {
  Face F;
  uint32_t now = 1000;
  FaceOut last{};
  void run(uint32_t ms, FaceIn in) {
    for (uint32_t i = 0; i < ms; i++) {
      in.now = now++;
      last = F.step(in);
    }
  }
};

// 패드 위에서 인식되고 앱 도안이 있는 평소
static FaceIn normal() {
  FaceIn in;
  in.radio = true;
  in.recognised = true;
  in.onPad = true;
  in.iconRows = true;
  return in;
}

static void test_recognised_shows_icon_after_linked_pulse() {
  Rig r;
  r.run(1, normal());
  assert(!r.last.icon && r.last.state == State::Linked);  // 인식된 순간 블루투스 기호 1 s(시안 05)
  r.run(1000, normal());
  assert(r.last.icon);
}

static void test_zero_rows_unassigned() {
  Rig r;
  FaceIn in = normal(); in.iconRows = false;
  r.run(1100, in);  // 첫 인식의 블루투스 기호(1 s)가 지난 뒤
  assert(!r.last.icon && r.last.state == State::Unassigned);
}

static void test_lifted_after_tail() {
  Rig r;
  r.run(1000, normal());
  FaceIn tail = normal(); tail.onPad = true;  // S1은 떼졌지만 2 s 꼬리 동안 CubeLogic은 패드 위로 본다
  r.run(1900, tail);
  assert(r.last.icon);
  FaceIn up = normal(); up.onPad = false;
  r.run(100, up);
  assert(r.last.icon && r.last.state == State::Lifted);  // 배정된 도안은 떼도 지킨다
  FaceIn gone = up; gone.recognised = false;  // 패드가 인식을 풀어도(CMD_UNLINK) 무선이 붙어 있으면 그대로
  r.run(5000, gone);
  assert(r.last.icon && r.last.state == State::Lifted);
}

// 도안이 없는(배정 안 된) 큐브는 떼면 들린 눈(시안 09)
static void test_lifted_unassigned_shows_eyes() {
  Rig r;
  FaceIn in = normal(); in.iconRows = false;
  r.run(1100, in);
  in.onPad = false;
  r.run(100, in);
  assert(!r.last.icon && r.last.state == State::Lifted);
}

static void test_sleep_screen() {
  Rig r;
  FaceIn in = normal(); in.onPad = false; in.recognised = false; in.sleepAnim = true;
  r.run(800, in);
  assert(!r.last.icon && r.last.state == State::SleepEntry && r.last.dim);
  assert(r.last.elapsed >= 790 && r.last.elapsed <= 800);  // 잠드는 화면이 시작한 때부터
}

static void test_docking() {
  Rig r;
  FaceIn in; in.radio = true; in.sleepAnim = true; in.docked = true; in.batt = 1;
  r.run(300, in);
  assert(r.last.state == State::Docking && r.last.dim && r.last.batt == 0);  // 도크에서는 배터리 표시를 겹치지 않는다
}

static void test_sleep_request_is_dark() {
  Rig r;
  FaceIn in = normal(); in.sleepReq = true; in.error = true;
  r.run(100, in);
  assert(!r.last.icon && r.last.state == State::Asleep && r.last.batt == 0);
}

static void test_two_taps() {
  Rig r;
  r.run(1000, normal());
  FaceIn in = normal(); in.touches = 2;
  r.run(1, in);
  assert(!r.last.icon && r.last.state == State::TouchTwo);
}

static void test_dial_left_far() {
  Rig r;
  r.run(1000, normal());
  FaceIn in = normal(); in.dial = -2;
  r.run(1, in);
  assert(!r.last.icon && r.last.state == State::TiltLeftFar);
  r.run(1, normal());  // 다이얼을 놓으면 아이콘 복귀
  assert(r.last.icon);
}

// 돌려 둔 동안의 화살표는 다이얼 단계를 따른다(PC가 넘기는 방향). 되돌리는 손놀림(반대쪽 회전)이 눈 기울임으로 잡혀도 뒤집히지 않는다
static void test_dial_arrow_follows_level_not_motion() {
  Rig r;
  r.run(1000, normal());
  FaceIn in = normal(); in.dial = 2;  // 오른쪽 많이 돌려 둔 채 왼쪽으로 되돌리는 중
  r.run(10, in);
  assert(!r.last.icon && r.last.state == State::TiltRightFar);
  in.dial = 1;
  r.run(10, in);
  assert(r.last.state == State::TiltRight);
  // 기울임만으로는 다이얼 그림을 그리지 않는다(시안에 기울임 그림이 없다)
  FaceIn un = normal(); un.iconRows = false;
  r.run(10, un);
  assert(r.last.state == State::Unassigned);
}

static void test_error_failed() {
  Rig r;
  r.run(1000, normal());
  FaceIn in = normal(); in.error = true;
  r.run(1, in);
  assert(!r.last.icon && r.last.state == State::Failed);
}

static void test_battery_corner_not_eyes() {
  assert(battMark(25, 0) == 1 && battMark(31, 0) == 0 && battMark(31, 1) == 1 && battMark(33, 1) == 0);
  assert(battMark(9, 1) == 2 && battMark(9, 0) == 2);
  Rig r;
  FaceIn in = normal(); in.batt = battMark(25, 0);
  r.run(1100, in);
  assert(r.last.icon && r.last.batt == 1);  // 25 %: 아이콘 + 주황 모서리, LowBattery 눈은 없다
  FaceIn eyes = in; eyes.iconRows = false;
  r.run(10, eyes);
  assert(r.last.state == State::Unassigned && r.last.batt == 1);
}

static void test_link_loss_then_reconnecting() {
  Rig r;
  r.run(1000, normal());
  FaceIn lost = normal(); lost.radio = false; lost.recognised = false;  // CubeLogic의 2 s 유지가 끝난 뒤
  r.run(1, lost);
  assert(!r.last.icon && r.last.state == State::Reconnecting);
  r.run(4300, lost);
  assert(r.last.state == State::OnSurface);  // 무선 없음 + 패드에 닿아 있음
}

// 패드가 인식만 푼 것(CMD_UNLINK: 들어서 뺌 · 가장자리로 밀림)은 끊김이 아니다. 무선이 붙어 있으면 '다시 붙는 중' 눈 없이 찾는 중 눈
static void test_unlink_is_not_reconnecting() {
  Rig r;
  r.run(1000, normal());
  FaceIn un = normal(); un.recognised = false; un.onPad = false;  // 무선은 그대로, 패드 밖: 들린 눈(시안 09)
  r.run(1, un);
  assert(r.last.state == State::Lifted);
  r.run(5000, un);
  assert(r.last.state == State::Lifted);
  // 그 뒤 무선이 끊기면 그때는 다시 붙는 중
  FaceIn off = un; off.radio = false;
  r.run(1, off);
  assert(r.last.state == State::Reconnecting);
}

static void test_boot_and_waking() {
  Rig r;
  FaceIn in = normal(); in.booting = true;
  r.run(10, in);
  assert(r.last.state == State::Boot);
  in.booting = false; in.waking = true;
  r.run(10, in);
  assert(r.last.state == State::Waking && !r.last.icon);
}

// 눈은 받은 그림보다 한 칸 아래. 고정 모양(두드림 사각형 · 다이얼 그림)은 그대로
static int rowsLit(const uint8_t (&f)[64], int& top, int& bottom) {
  int n = 0; top = 8; bottom = -1;
  for (int i = 0; i < 64; i++) if (f[i]) { n++; if (i / 8 < top) top = i / 8; if (i / 8 > bottom) bottom = i / 8; }
  return n;
}

static void test_eyes_one_row_down() {
  uint8_t f[64]; uint32_t c[64]; int top, bottom;
  FaceOut o; o.state = State::Ready; o.elapsed = 0;  // 둥근 눈
  faceFrame(o, f, c);
  assert(rowsLit(f, top, bottom) == 12 && top == 3 && bottom == 5);  // 받은 그림은 2~4줄
  o.state = State::Failed;  // 큰 에러는 스스로 흔들린다
  faceFrame(o, f, c);
  assert(rowsLit(f, top, bottom) == 12 && top == 3 && bottom == 5);
  o.state = State::Lifted;  // 들린 눈은 2x2로 한 줄 낮게(시안 09)
  faceFrame(o, f, c);
  assert(rowsLit(f, top, bottom) == 8 && top == 4 && bottom == 5);
  o.state = State::TouchTwo;  // 4x4 사각형은 2~5줄 그대로
  faceFrame(o, f, c);
  assert(rowsLit(f, top, bottom) == 16 && top == 2 && bottom == 5);
  o.state = State::TiltLeftFar; o.gauge = 10;  // 다이얼 그림은 위쪽 반원(0~3줄) 그대로
  faceFrame(o, f, c);
  assert(rowsLit(f, top, bottom) == 26 && top == 0 && bottom == 3);  // 4 + 6 + 8 + 8칸
}

// 시안: 바닥에 놓임은 무선이 없으면 파랑(04), 무선이 붙어 있으면 초록(08). 모양 · 깜빡임은 같다
static void test_on_surface_blue_searching_green() {
  uint8_t a[64], b[64]; uint32_t ca[64], cb[64];
  FaceOut x, y; x.state = State::OnSurface; y.state = State::Searching;
  for (uint32_t ms : {0u, 3900u, 4000u}) {  // 둥근 눈 · 반쯤 감김 · 깜빡임
    x.elapsed = y.elapsed = ms;
    faceFrame(x, a, ca); faceFrame(y, b, cb);
    for (int i = 0; i < 64; i++) assert(!a[i] == !b[i]);
  }
  assert(cube_eyes::rgb(State::OnSurface) == cube_eyes::rgb(State::Offline));
  assert(cube_eyes::rgb(State::Searching) == cube_eyes::rgb(State::Ready));
}

// 인식된 순간 눈웃음(Linked)은 켜지거나 깬 뒤 처음 한 번만. 다시 놓아 다시 인식되면 바로 아이콘
static void test_linked_pulse_only_first() {
  Rig r;
  r.run(1, normal());
  assert(r.last.state == State::Linked);
  r.run(1000, normal());
  FaceIn lost = normal(); lost.recognised = false;
  r.run(3000, lost);
  r.run(1, normal());
  assert(r.last.icon);
}

// 찾기: 깜빡이는 CMD_LED는 안 묶인 큐브 · 패드 밖 큐브에서도 그린다. 깜빡임 없는 CMD_LED가 오거나 5 s 지나면 끝
static void test_find_blink_any_state() {
  Rig r;
  FaceIn off; off.radio = true;  // 무선만 붙고 패드 밖 · 인식 없음(Searching 눈)
  r.run(1000, off);
  assert(!r.last.icon);
  r.F.led(r.now, true);
  r.run(1, off);
  assert(r.last.icon);
  r.run(4990, off);
  assert(r.last.icon);
  r.run(20, off);
  assert(!r.last.icon);  // 5 s 지남
  r.F.led(r.now, true);
  r.run(100, off);
  assert(r.last.icon);
  r.F.led(r.now, false);  // 깜빡임 없는 도안이 오면 바로 끝
  r.run(1, off);
  assert(!r.last.icon);
  FaceIn dark = off; dark.sleepReq = true;  // 잠 · 끄기가 정해진 뒤에는 그리지 않는다
  r.F.led(r.now, true);
  r.run(1, dark);
  assert(!r.last.icon && r.last.state == State::Asleep);
}

// 도크 위 배터리 숫자(원래 drawBattPct): 칸 번호는 y*8+x(원래 setPixel)
static bool lit(const uint8_t (&f)[64], int x, int y) { return f[y * 8 + x] != 0; }
static int count(const uint8_t (&f)[64], int x0, int x1) {
  int n = 0;
  for (int y = 0; y < 8; y++) for (int x = x0; x <= x1; x++) n += lit(f, x, y);
  return n;
}

// 도크 위 배터리 그림(숫자가 아니라 배터리 모양, 가로로 누운 모습, 초록 → 주황 → 빨강으로 줄어듦).
// 몸통 둘레 0~6열 2~5줄, 꼭지 7열 3~4줄, 속은 1~5열 3~4줄 다섯 칸이 왼쪽에서부터 찬다
static int fillCols(const uint8_t (&f)[64], const uint32_t (&c)[64], uint32_t want) {
  int n = 0;
  for (int x = 1; x <= 5; x++) {
    assert(lit(f, x, 3) == lit(f, x, 4));
    if (lit(f, x, 3)) { assert(c[3 * 8 + x] == want && c[4 * 8 + x] == want); n++; }
  }
  for (int x = 2; x <= 5; x++) assert(!lit(f, x, 3) || lit(f, x - 1, 3));  // 왼쪽에서부터 이어서 찬다
  return n;
}

static void test_batt_icon() {
  uint8_t f[64]; uint32_t c[64];
  battIcon(100, f, c);
  // 테두리: 몸통 둘레 + 오른쪽 꼭지, 흰색. 위아래 두 줄씩(0 · 1 · 6 · 7줄)은 꺼 둔다
  for (int x = 0; x <= 6; x++) assert(lit(f, x, 2) && lit(f, x, 5) && c[2 * 8 + x] == BATT_FRAME);
  for (int y = 3; y <= 4; y++) assert(lit(f, 0, y) && lit(f, 6, y) && lit(f, 7, y) && c[y * 8 + 7] == BATT_FRAME);
  assert(!lit(f, 7, 2) && !lit(f, 7, 5));
  for (int x = 0; x < 8; x++) assert(!lit(f, x, 0) && !lit(f, x, 1) && !lit(f, x, 6) && !lit(f, x, 7));
  assert(fillCols(f, c, BATT_GREEN) == 5);
  // 20 %마다 한 칸씩 줄고, 색은 칸 수로: 3칸 이상 초록 · 2칸 주황 · 1칸 빨강(시안 19)
  battIcon(81, f, c); assert(fillCols(f, c, BATT_GREEN) == 5);
  battIcon(80, f, c); assert(fillCols(f, c, BATT_GREEN) == 4);
  battIcon(60, f, c); assert(fillCols(f, c, BATT_GREEN) == 3);
  battIcon(41, f, c); assert(fillCols(f, c, BATT_GREEN) == 3);
  battIcon(40, f, c); assert(fillCols(f, c, BATT_ORANGE) == 2);
  battIcon(21, f, c); assert(fillCols(f, c, BATT_ORANGE) == 2);
  battIcon(20, f, c); assert(fillCols(f, c, BATT_RED) == 1);
  battIcon(9, f, c);  assert(fillCols(f, c, BATT_RED) == 1);
  battIcon(0, f, c);  assert(fillCols(f, c, BATT_RED) == 1);   // 비어도 한 칸은 빨강으로 보인다
  // 모름(255): 테두리만
  battIcon(255, f, c); assert(fillCols(f, c, 0) == 0 && lit(f, 0, 3));
}

// 모서리 표시(오른쪽 위 두 칸)에 쓰는 전압은 고르게 한다: 문턱에서 ±20 mV로 출렁여도 고른 값은 2 mV 안에 머물러 표시가 깜빡이지 않는다
static void test_batt_smooth() {
  BattSmooth m;
  assert(m.step(3.775f) == 3.775f);  // 첫 값은 그대로
  float lo = 9, hi = 0;
  for (int i = 0; i < 400; i++) {
    const float v = m.step(i % 2 ? 3.795f : 3.755f);
    if (i >= 100) { if (v < lo) lo = v; if (v > hi) hi = v; }
  }
  assert(hi - lo < 0.002f && lo > 3.773f && hi < 3.777f);
  BattSmooth n;                      // 전압이 실제로 바뀌면 약 3 s(30샘플)에 63 %쯤 따라간다
  n.step(4.000f);
  float v = 0;
  for (int i = 0; i < 30; i++) v = n.step(3.700f);
  assert(v < 3.83f && v > 3.78f);
}

// 한 번 두드림에 배터리 그림: 눈을 보이는 평소 상태에서만. 패드가 준 도안을 보이는 큐브는 한 번 두드림이 PC로 가는 입력이다
static void test_tap_shows_batt() {
  assert(tapShowsBatt(false, false, false, false));  // 손에 든 큐브 · 책상 위
  assert(tapShowsBatt(true, true, false, false));    // 패드 위 안 묶인 큐브(빈 도안 = 갸웃하는 눈)
  assert(tapShowsBatt(false, true, true, false));    // 인식이 풀려 눈으로 돌아간 큐브(도안은 남아 있다)
  assert(tapShowsBatt(true, false, true, false));    // 들어 올린 큐브(Lifted 눈)
  assert(!tapShowsBatt(true, true, true, false));    // 앱 아이콘 · AI 물음을 보이는 큐브
  assert(!tapShowsBatt(false, false, false, true));  // 잠드는 화면 · 잠 요청 중(도크는 건드림으로 따로 보인다)
}

// 인식된 다이얼 입력이 없으면 공중과 패드에서 각각의 표정을 고른다.
static void test_expression_without_dial() {
  Rig r;
  FaceIn air; air.radio = true; air.dial = 2;  // 공중에서 돌림
  r.run(1000, air);
  assert(r.last.state == State::Lifted);
  air.dial = -1;
  r.run(10, air);
  assert(r.last.state == State::Lifted);
  FaceIn lifted = normal(); lifted.onPad = false;  // 인식된 큐브를 들어 올림
  r.run(1100, lifted);  // 첫 인식의 블루투스 기호(1 s)가 지난 뒤
  assert(r.last.state == State::Lifted);
  FaceIn down = normal(); down.iconRows = false;  // 다시 바닥에: 기울여도 두리번 눈 그대로
  r.run(10, down);
  assert(r.last.state == State::Unassigned && isExpression(r.last));
  down.dial = 1;
  r.run(10, down);
  assert(r.last.state == State::TiltRight && !isExpression(r.last));
  r.run(10, normal());
  assert(r.last.icon && !isExpression(r.last));
}

// 다이얼 그림은 70 ms마다 한 칸씩 채우고(한 단계 5칸, 두 단계 10칸), 단계가 줄면 바로 그 칸 수, 0이면 비운다
static void test_dial_gauge_steps() {
  Rig r;
  r.run(1500, normal());
  FaceIn in = normal(); in.dial = 2;
  r.run(1, in);
  assert(r.last.state == State::TiltRightFar && r.last.gauge == 1 && r.last.gaugeEdge);
  r.run(700, in);
  assert(r.last.gauge == 10 && !r.last.gaugeEdge);
  in.dial = 1;
  r.run(1, in);
  assert(r.last.state == State::TiltRight && r.last.gauge == 5);
  in.dial = -1;  // 방향이 바뀌면 처음부터
  r.run(1, in);
  assert(r.last.state == State::TiltLeft && r.last.gauge == 1);
  in.dial = 0;
  r.run(1, in);
  assert(r.last.icon && r.last.gauge == 0);
}

// 패드가 인식하지 않은 큐브(책상 위, 무선만)는 앱이 다이얼을 버리므로 반원을 그리지 않는다
static void test_gauge_only_when_recognised() {
  Rig r;
  FaceIn desk; desk.radio = true; desk.onPad = true; desk.dial = 1;
  r.run(500, desk);
  assert(r.last.state == State::Searching);
}

// 들어 올려 깨우면 첫 IMU 값이 1 g에서 벗어나 '센서 끊김'(빨간 테두리)이 잠깐 떴다. 깬 뒤 IMU_GRACE_MS는 판정하지 않는다
static void test_imu_fault_grace_after_wake() {
  assert(!imuFault(100, false, 100));                    // 깬 직후: 흔들려 아직 못 믿어도 오류가 아니다
  assert(!imuFault(IMU_GRACE_MS - 1, false, 400));
  assert(imuFault(IMU_GRACE_MS, false, 0));              // 유예 뒤에도 못 믿으면 오류
  assert(imuFault(IMU_GRACE_MS, true, 351));             // 값이 0.35 s 넘게 안 옴
  assert(!imuFault(IMU_GRACE_MS, true, 100));
}

// 들어 올린 인식된 큐브도 돌리면 반원 그림이 뜬다(돌림 인식은 보이고, 창 전환은 CubeLogic이 막는다)
static void test_air_dial_gauge_shows() {
  Rig r;
  r.run(1100, normal());
  FaceIn up = normal(); up.onPad = false; up.dial = 1;
  r.run(10, up);
  assert(r.last.state == State::TiltRight && r.last.gauge > 0);
}

// 칸 데이터(시안 GIF, 줄 0이 위). 글자 '.'은 꺼짐
static const char* const SHAKE_FRAMES[18][8] = {
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "........", "........"},
  {"........", "........", "........", ".23..45.", ".65..65.", ".45..23.", "........", "........"},
  {"........", "........", "........", ".62..55.", ".43..43.", ".55..62.", "........", "........"},
  {"........", "........", "........", ".46..53.", ".52..52.", ".53..46.", "........", "........"},
  {"........", "........", "........", ".54..32.", ".56..56.", ".32..54.", "........", "........"},
  {"........", "........", "........", ".55..26.", ".34..34.", ".26..55.", "........", "........"},
  {"........", "........", "........", ".35..64.", ".25..25.", ".64..35.", "........", "........"},
  {"........", "........", ".....11.", ".11..11.", ".11..11.", ".11.....", "........", "........"},
  {"........", "........", "........", ".....11.", ".11..11.", ".11..11.", ".11.....", "........"},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "........", "........"},
  {"........", "........", ".11.....", ".11..11.", ".11..11.", ".....11.", "........", "........"},
  {"........", "........", ".11.....", ".11.....", ".11..11.", ".....11.", ".....11.", "........"},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "........", "........"},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "...77...", "........"},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "...77...", "...88..."},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "...88...", "...77..."},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "...99...", "...99..."},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "........", "........"},
};
static const uint32_t SHAKE_COLORS[10] = {0, 0xB37BFF, 0xECD2FF, 0x894FD5, 0x9A60E7, 0x6D39B0, 0xBC82FF, 0x46D84C, 0xA7FF4E, 0x34A149};
static const char* const PUT_FRAMES[3][8] = {
  {"........", "........", ".W#..W#.", ".##..##.", ".##..##.", "........", "........", "........"},
  {"........", "........", "........", "........", "........", "###..###", "........", "........"},
  {"........", "........", ".W#..W#.", ".##..##.", ".##..##.", ".##..##.", "........", "........"},
};

static void test_shake_dizzy() {
  Rig r;
  r.run(1100, normal());
  assert(r.last.icon);
  r.F.shake(r.now);
  r.run(1, normal());
  assert(r.last.state == State::Dizzy && !r.last.icon);
  r.run(3000, normal());
  assert(r.last.state == State::Dizzy && !r.last.icon);
  FaceIn t = normal(); t.touches = 2;
  r.run(500, t);
  assert(r.last.state == State::Dizzy);  // 3501 ms째
  r.run(300, normal());                  // 3740 ms 지남
  assert(r.last.icon && r.last.state == State::Ready);
  Rig s;
  s.run(1100, normal());
  FaceIn z = normal(); z.onPad = false; z.recognised = false; z.sleepAnim = true;
  s.F.shake(s.now);
  s.run(100, z);
  assert(s.last.state == State::SleepEntry);
  Rig e;
  e.run(1100, normal());
  FaceIn bad = normal(); bad.fault = true;
  e.F.shake(e.now);
  e.run(100, bad);
  assert(e.last.state == State::SensorError);
}

static void test_put_landing() {
  Rig r;
  FaceIn in; in.radio = true; in.onPad = true;  // 무선 연결 · 인식 전 · 바닥
  r.run(100, in);
  r.F.put(r.now);
  r.run(1, in);
  assert(r.last.state == State::Landing && !r.last.icon && r.last.landColor == cube_eyes::rgb(State::Searching));
  r.run(600, in);
  assert(r.last.state == State::Landing);
  r.run(100, in);
  assert(r.last.state != State::Landing);
  Rig o;
  FaceIn off; off.onPad = true;
  o.run(100, off);
  o.F.put(o.now);
  o.run(1, off);
  assert(o.last.state == State::Landing && o.last.landColor == cube_eyes::rgb(State::OnSurface));
  Rig w;
  FaceIn wk = off; wk.waking = true;
  w.F.put(w.now);
  w.run(10, wk);
  assert(w.last.state == State::Waking);
}

static void test_dizzy_frames() {
  using namespace cube_eyes;
  Rig r;
  r.run(1100, normal());
  const uint32_t at[] = {0, 300, 2530, 3000};
  const int idx[] = {0, 1, 15, 16};
  for (int k = 0; k < 4; k++) {
    Rig q;
    q.run(1100, normal());
    q.F.shake(q.now);
    q.run(at[k] + 1, normal());
    uint8_t lv[64]; uint32_t co[64];
    faceFrame(q.last, lv, co);
    for (int row = 0; row < 8; row++) for (int col = 0; col < 8; col++) {
      const char ch = SHAKE_FRAMES[idx[k]][row][col];
      if (ch == '.') assert(lv[row * 8 + col] == 0);
      else assert(lv[row * 8 + col] == 255 && co[row * 8 + col] == SHAKE_COLORS[ch - '0']);
    }
  }
  assert(rgb(State::Dizzy) == 0xB37BFF && fixedShape(State::Dizzy) && !followsMotion(State::Dizzy));
}

static void test_landing_frames() {
  using namespace cube_eyes;
  const uint32_t at[] = {0, 440, 570};
  for (int k = 0; k < 3; k++) {
    Rig q;
    FaceIn in; in.radio = true; in.onPad = true;
    q.run(100, in);
    q.F.put(q.now);
    q.run(at[k] + 1, in);
    assert(q.last.state == State::Landing);
    uint8_t lv[64]; uint32_t co[64];
    faceFrame(q.last, lv, co);
    for (int row = 0; row < 8; row++) for (int col = 0; col < 8; col++) {
      const char ch = PUT_FRAMES[k][row][col];
      if (ch == '.') assert(lv[row * 8 + col] == 0);
      else assert(lv[row * 8 + col] == 255 && co[row * 8 + col] == (ch == 'W' ? SPARKLE : q.last.landColor));
    }
  }
  assert(rgb(State::Landing) == 0x4589FF && fixedShape(State::Landing) && !followsMotion(State::Landing));
}

// 공중 두드림 그림(시안 GIF, 줄 0이 위). 글자는 그 그림의 색표 번호
static const char* const AIR1_FRAMES[5][8] = {
  {"........", "........", "........", ".12..12.", ".22..22.", ".22..22.", "........", "........"},
  {"........", "........", "........", ".34..34.", ".55..55.", ".55..55.", "........", "........"},
  {"........", "........", "........", ".67..67.", ".88..88.", ".88..88.", "........", "........"},
  {"........", "........", "........", ".99..99.", ".aa..aa.", ".aa..aa.", "........", "........"},
  {"........", "........", "........", "........", ".bb..bb.", ".bb..bb.", "........", "........"},
};
static const uint32_t AIR1_COLORS[11] = {0xFFFFFF, 0x4488FE, 0xD6CDFF, 0x7989F8, 0x758BFE, 0xA98BBE, 0x816895, 0xB394E6, 0x4E3C49, 0xE3A2B5, 0xFFB868};
static const char* const AIR2_FRAMES[5][8] = {
  {"........", "........", "........", "........", ".11..11.", ".11..11.", "........", "........"},
  {"........", "........", "........", "........", ".22..22.", ".33..33.", "........", "........"},
  {"........", "........", "........", "........", ".44..44.", ".55..55.", "........", "........"},
  {"........", "........", "........", "........", ".66..66.", ".77..77.", "........", "........"},
  {"........", "........", "........", "........", "........", ".88..88.", "........", "........"},
};
static const uint32_t AIR2_COLORS[8] = {0xFFB868, 0xD99F5D, 0xFF9F5F, 0x9B764B, 0xFF7B53, 0x5E2E2F, 0xFF5948, 0xFF393D};
static const char* const AIR3_FRAMES[8][8] = {
  {"........", "........", "........", "........", "........", ".11..11.", "........", "........"},
  {"........", "........", "........", "........", "........", ".22..22.", "........", "........"},
  {"........", "........", "........", "........", "..33..33", "..44..44", "........", "........"},
  {"........", "........", "........", "........", "........", "..33..33", "..44..44", "........"},
  {"........", "........", "........", "........", "........", "........", "..44..44", "........"},
  {"........", "........", "........", "........", "........", "..33..33", "..44..44", "........"},
  {"........", "........", "........", "........", "........", ".33..33.", ".44..44.", "........"},
  {"........", "........", "........", "........", "........", "..33..33", "..44..44", "........"},
};
static const uint32_t AIR3_COLORS[4] = {0xFF393D, 0xE37765, 0x944870, 0xD66F9B};

static int hexv(char c) { return c >= 'a' ? c - 'a' + 9 : c - '1'; }

static void test_air_tap_windows() {
  const uint32_t ms[] = {0, 1500, 1460, 3200};
  const State st[] = {State::Ready, State::AirTouch1, State::AirTouch2, State::AirTouch3};
  for (int lv = 2; lv <= 4; lv++) {
    Rig r;
    r.run(1100, normal());
    r.F.airTap(r.now, lv);
    r.run(1, normal());
    assert(r.last.state == st[lv - 1] && !r.last.icon);
    FaceIn t = normal(); t.touches = 2;
    r.run(ms[lv - 1] - 2, t);  // 끝 직전까지 두드림 칸이 앞서지 않는다
    assert(r.last.state == st[lv - 1]);
    r.run(2, normal());
    assert(r.last.icon && r.last.state == State::Ready);
  }
  // 흔들기가 앞선다
  Rig d;
  d.run(1100, normal());
  d.F.airTap(d.now, 2);
  d.F.shake(d.now);
  d.run(1, normal());
  assert(d.last.state == State::Dizzy);
  // 놓기가 앞선다
  Rig p;
  FaceIn in; in.radio = true; in.onPad = true;
  p.run(100, in);
  p.F.airTap(p.now, 3);
  p.F.put(p.now);
  p.run(1, in);
  assert(p.last.state == State::Landing);
  p.run(700, in);
  assert(p.last.state != State::Landing && p.last.state != State::AirTouch2);  // 착지 뒤 공중 그림이 되살아나지 않는다
  // 잠드는 화면 · 깸 중에는 아니다
  Rig s;
  s.run(1100, normal());
  FaceIn z = normal(); z.onPad = false; z.recognised = false; z.sleepAnim = true;
  s.F.airTap(s.now, 2);
  s.run(100, z);
  assert(s.last.state == State::SleepEntry);
  Rig w;
  FaceIn wk; wk.waking = true;
  w.F.airTap(w.now, 2);
  w.run(10, wk);
  assert(w.last.state == State::Waking);
}

static void check_air(int lv, const char* const (*fr)[8], const uint32_t* pal, const uint32_t* at, const int* idx, int n) {
  using namespace cube_eyes;
  for (int k = 0; k < n; k++) {
    Rig q;
    q.run(1100, normal());
    q.F.airTap(q.now, lv);
    q.run(at[k] + 1, normal());
    uint8_t lv8[64]; uint32_t co[64];
    faceFrame(q.last, lv8, co);
    for (int row = 0; row < 8; row++) for (int col = 0; col < 8; col++) {
      const char ch = fr[idx[k]][row][col];
      if (ch == '.') assert(lv8[row * 8 + col] == 0);
      else assert(lv8[row * 8 + col] == 255 && co[row * 8 + col] == pal[hexv(ch)]);
    }
  }
}

static void test_air_frames() {
  using namespace cube_eyes;
  const uint32_t a1[] = {0, 300, 550, 1498}, a2[] = {0, 260, 500, 1458}, a3[] = {0, 260, 1000, 3198};
  const int i1[] = {0, 1, 3, 4}, i2[] = {0, 1, 3, 4}, i3[] = {0, 1, 3, 7};
  check_air(2, AIR1_FRAMES, AIR1_COLORS, a1, i1, 4);
  check_air(3, AIR2_FRAMES, AIR2_COLORS, a2, i2, 4);
  check_air(4, AIR3_FRAMES, AIR3_COLORS, a3, i3, 4);
  assert(rgb(State::AirTouch1) == 0x4488FE && rgb(State::AirTouch2) == 0xFFB868 && rgb(State::AirTouch3) == 0xFF393D);
  for (State s : {State::AirTouch1, State::AirTouch2, State::AirTouch3}) assert(fixedShape(s) && !followsMotion(s));
  assert(State::Landing < State::AirTouch1 && State::AirTouch3 < State::Count);
}

// 두드림 칸 장면은 마지막으로 센 두드림부터 돈다: 0.65 s 간격의 한 번 두드림 두 개는 둘 다 첫 장부터(칸 상태는 0.76 s라 그대로 이어진다)
static void test_touch_scene_from_last_tap() {
  Rig r;
  r.run(1100, normal());
  FaceIn t = normal(); t.touches = 1; t.touchAt = r.now;
  r.run(650, t);
  assert(r.last.state == State::TouchOne && r.last.elapsed == 649);
  t.touchAt = r.now;  // 두 번째 한 번 두드림
  r.run(1, t);
  assert(r.last.state == State::TouchOne && r.last.elapsed == 0);
}

// 다이얼 장면은 그 단계가 된 때부터 돈다: 두드림에 잠깐 가렸다 돌아와도 처음부터 다시 돌지 않는다
static void test_dial_scene_from_level() {
  Rig r;
  r.run(1100, normal());
  FaceIn d = normal(); d.dial = 1;
  r.run(500, d);
  assert(r.last.state == State::TiltRight && r.last.elapsed == 499);
  FaceIn t = d; t.touches = 1; t.touchAt = r.now;
  r.run(100, t);
  assert(r.last.state == State::TouchOne);
  r.run(1, d);
  assert(r.last.state == State::TiltRight && r.last.elapsed == 600);
  d.dial = 2;  // 조금 → 많이는 처음부터
  r.run(1, d);
  assert(r.last.state == State::TiltRightFar && r.last.elapsed == 0);
}

static void test_breath_level() {
  assert(breathLevel(0) == 255);
  assert(breathLevel(1000) >= 63 && breathLevel(1000) <= 65);
  assert(breathLevel(500) >= 158 && breathLevel(500) <= 161);
  assert(breathLevel(2000) == 255);
  assert(breathLevel(3000) == breathLevel(1000));
  for (uint32_t ms = 50; ms <= 1000; ms += 50) assert(breathLevel(ms) <= breathLevel(ms - 50));
}

static FaceOut stepAt(Face& F, uint32_t t, uint8_t task) {
  FaceIn in = normal();
  in.now = t;
  in.task = task;
  return F.step(in);
}

static void test_task_breathes_icon() {
  Rig r;
  r.run(1500, normal());
  Face& F = r.F;
  const uint32_t t = 5000;
  assert(stepAt(F, t, 1).icon && stepAt(F, t, 1).iconLevel == 255);
  FaceOut o = stepAt(F, t + 1000, 1);
  assert(o.icon && o.iconLevel >= 63 && o.iconLevel <= 65);
  assert(stepAt(F, t + 2000, 1).iconLevel == 255);
}

static void test_task_done_flash() {
  Rig r;
  r.run(1500, normal());
  Face& F = r.F;
  stepAt(F, 5000, 1);
  stepAt(F, 5500, 1);
  const uint32_t T = 6000;
  assert(stepAt(F, T, 2).iconLevel == 0);
  assert(stepAt(F, T + 199, 2).iconLevel == 0);
  assert(stepAt(F, T + 200, 2).iconLevel == 255);
  assert(stepAt(F, T + 5000, 2).iconLevel == 255);
  // 0에서 곧바로 2로
  stepAt(F, 20000, 0);
  assert(stepAt(F, 20100, 2).iconLevel == 0);
  assert(stepAt(F, 20299, 2).iconLevel == 0);
  assert(stepAt(F, 20300, 2).iconLevel == 255);
  // 2가 이어지는 동안 다시 번쩍이지 않는다
  assert(stepAt(F, 21000, 2).iconLevel == 255);
  assert(stepAt(F, 21100, 2).iconLevel == 255);
}

static void test_task_none() {
  Rig r;
  r.run(1500, normal());
  for (uint32_t t = 5000; t < 7000; t += 100) assert(stepAt(r.F, t, 0).iconLevel == 255);
}

// 번쩍이던 중 task가 2를 벗어나면 어두운 구간이 바로 끝난다
static void test_flash_ends_when_task_leaves_2() {
  Rig r;
  r.run(1500, normal());
  Face& F = r.F;
  stepAt(F, 5000, 1);
  assert(stepAt(F, 6000, 2).iconLevel == 0);
  assert(stepAt(F, 6100, 0).iconLevel == 255);
  stepAt(F, 7000, 1);
  assert(stepAt(F, 8000, 2).iconLevel == 0);
  assert(stepAt(F, 8100, 1).iconLevel == 255);  // 숨쉬기 시작은 가장 밝게
}

// 밝기는 도안 칸 밝기가 아니라 한도를 거친 채널 값에 건다(F1)
static void test_scale_lit() {
  assert(scaleLit(0, 64) == 0);
  assert(scaleLit(2, 64) == 1);
  assert(scaleLit(8, 64) == 2);
  assert(scaleLit(8, 255) == 8);
  assert(scaleLit(1, 0) == 1);  // 바닥 1: 숨쉬는 동안 아이콘이 완전히 꺼지지 않는다
  // 예전 문제: display.cpp EYE_PEAK = 8일 때 어두운 색(0x30)에 level 64를 먼저 걸면 채널이 0이라 아이콘이 사라졌다
  assert(cube_eyes::channel(0x30, 0, 64, 8) == 0);
  assert(scaleLit(cube_eyes::channel(0x30, 0, 255, 8), 64) >= 1);
}

int main() {
  test_touch_scene_from_last_tap();
  test_dial_scene_from_level();
  test_shake_dizzy();
  test_put_landing();
  test_dizzy_frames();
  test_landing_frames();
  test_air_tap_windows();
  test_air_frames();
  test_air_dial_gauge_shows();
  test_gauge_only_when_recognised();
  test_imu_fault_grace_after_wake();
  test_expression_without_dial();
  test_dial_gauge_steps();
  test_tap_shows_batt();
  test_batt_smooth();
  test_batt_icon();
  test_find_blink_any_state();
  test_recognised_shows_icon_after_linked_pulse(); test_zero_rows_unassigned(); test_lifted_after_tail(); test_lifted_unassigned_shows_eyes();
  test_sleep_screen(); test_docking(); test_sleep_request_is_dark(); test_two_taps(); test_dial_left_far();
  test_error_failed(); test_battery_corner_not_eyes(); test_link_loss_then_reconnecting(); test_boot_and_waking();
  test_eyes_one_row_down(); test_on_surface_blue_searching_green(); test_linked_pulse_only_first();
  test_unlink_is_not_reconnecting(); test_dial_arrow_follows_level_not_motion();
  test_breath_level(); test_task_breathes_icon(); test_task_done_flash(); test_task_none();
  test_flash_ends_when_task_leaves_2(); test_scale_lit();
  std::puts("face OK");
  return 0;
}
