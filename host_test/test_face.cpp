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
  assert(!r.last.icon && r.last.state == State::Linked);  // 인식된 순간 0.72 s
  r.run(720, normal());
  assert(r.last.icon);
}

static void test_zero_rows_unassigned() {
  Rig r;
  FaceIn in = normal(); in.iconRows = false;
  r.run(1000, in);
  assert(!r.last.icon && r.last.state == State::Unassigned);
}

static void test_lifted_after_tail() {
  Rig r;
  r.run(1000, normal());
  FaceIn tail = normal(); tail.onPad = true;  // S1은 떼졌지만 3 s 꼬리 동안 CubeLogic은 패드 위로 본다
  r.run(2900, tail);
  assert(r.last.icon);
  FaceIn up = normal(); up.onPad = false;
  r.run(100, up);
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
  FaceIn tilt = normal(); tilt.tiltX = 1;  // 패드 위에서 조금 기울어도 다이얼이 0이면 아이콘
  r.run(1, tilt);
  assert(r.last.icon);
}

// 돌려 둔 동안의 화살표는 다이얼 단계를 따른다(PC가 넘기는 방향). 되돌리는 손놀림(반대쪽 회전)이 눈 기울임으로 잡혀도 뒤집히지 않는다
static void test_dial_arrow_follows_level_not_motion() {
  Rig r;
  r.run(1000, normal());
  FaceIn in = normal(); in.dial = 2; in.tiltX = -1;  // 오른쪽 많이 돌려 둔 채 왼쪽으로 되돌리는 중
  r.run(10, in);
  assert(!r.last.icon && r.last.state == State::TiltRightFar);
  in.dial = 1;
  r.run(10, in);
  assert(r.last.state == State::TiltRight);
  // 안 묶인 큐브(빈 도안)가 제자리(다이얼 0)일 때는 기울임을 따라간다
  FaceIn un = normal(); un.iconRows = false; un.tiltX = -2;
  r.run(10, un);
  assert(r.last.state == State::TiltLeftFar);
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
  r.run(1000, in);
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
  FaceIn un = normal(); un.recognised = false; un.onPad = false;  // 무선은 그대로
  r.run(1, un);
  assert(r.last.state == State::Searching);
  r.run(5000, un);
  assert(r.last.state == State::Searching);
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

// 눈은 받은 그림보다 한 칸 아래(사용자 12/01). 고정 모양(두드림 사각형 · 화살표)은 그대로
static int rowsLit(const uint8_t (&f)[64], int& top, int& bottom) {
  int n = 0; top = 8; bottom = -1;
  for (int i = 0; i < 64; i++) if (f[i]) { n++; if (i / 8 < top) top = i / 8; if (i / 8 > bottom) bottom = i / 8; }
  return n;
}

static void test_eyes_one_row_down() {
  uint8_t f[64]; int top, bottom;
  FaceOut o; o.state = State::Ready; o.elapsed = 0;  // 둥근 눈
  faceEyes(o, 0, 0, f);
  assert(rowsLit(f, top, bottom) == 12 && top == 3 && bottom == 5);  // 받은 그림은 2~4줄
  o.state = State::Failed;  // 자기 y = 1, 기울임 y = 2까지 더해도 아래 끝에서 멈춰 다 보인다(OnSurface는 12/02 판에서 자기 y가 없어졌다)
  faceEyes(o, 0, 2, f);
  assert(rowsLit(f, top, bottom) == 8 && bottom == 7);
  o.state = State::Lifted;  // 자기 y = -1이면 받은 그림 자리(2~4줄)
  faceEyes(o, 0, 0, f);
  rowsLit(f, top, bottom);
  assert(top == 2 && bottom == 4);
  o.state = State::TouchTwo;  // 4x4 사각형은 2~5줄 그대로
  faceEyes(o, 0, 2, f);
  assert(rowsLit(f, top, bottom) == 16 && top == 2 && bottom == 5);
  o.state = State::TiltLeftFar;  // 화살표는 1~6줄 그대로
  faceEyes(o, 0, 2, f);
  rowsLit(f, top, bottom);
  assert(top == 1 && bottom == 6);
}

// 12/02 받은 눈 표정: 바닥에 놓임(OnSurface, 무선 없이 닿아 있음)은 연결됨(Ready)과 같은 초록 둥근 눈과 깜빡임이다
static void test_on_surface_same_as_ready() {
  uint8_t a[64], b[64];
  FaceOut x, y; x.state = State::OnSurface; y.state = State::Ready;
  for (uint32_t ms : {0u, 3900u, 4000u}) {  // 둥근 눈 · 반쯤 감김 · 깜빡임
    x.elapsed = y.elapsed = ms;
    faceEyes(x, 0, 0, a); faceEyes(y, 0, 0, b);
    for (int i = 0; i < 64; i++) assert(a[i] == b[i]);
  }
  assert(cube_eyes::rgb(State::OnSurface) == cube_eyes::rgb(State::Ready));
  assert(cube_eyes::rgb(State::OnSurface) != cube_eyes::rgb(State::Offline));
}

// 인식된 순간 눈웃음(Linked)은 켜지거나 깬 뒤 처음 한 번만. 다시 놓아 다시 인식되면 바로 아이콘(사용자 12/01)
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

// 도크 위 배터리 숫자(받은 drawBattPct, 커밋 49ed676): 칸 번호는 y*8+x(받은 setPixel)
static bool lit(const uint8_t (&f)[64], int x, int y) { return f[y * 8 + x] != 0; }
static int count(const uint8_t (&f)[64], int x0, int x1) {
  int n = 0;
  for (int y = 0; y < 8; y++) for (int x = x0; x <= x1; x++) n += lit(f, x, y);
  return n;
}

// 도크 위 배터리 그림(사용자 12/02: 숫자가 아니라 배터리 모양, 가로로 누운 모습, 초록 → 주황 → 빨강으로 줄어듦).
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
  // 20 %마다 한 칸씩 줄어든다
  battIcon(81, f, c); assert(fillCols(f, c, BATT_GREEN) == 5);
  battIcon(80, f, c); assert(fillCols(f, c, BATT_GREEN) == 4);
  battIcon(60, f, c); assert(fillCols(f, c, BATT_GREEN) == 3);
  battIcon(40, f, c); assert(fillCols(f, c, BATT_GREEN) == 2);
  // 30 % 아래는 주황, 10 % 아래는 빨강(모서리 표시 · 앱 경고와 같은 기준)
  battIcon(30, f, c); assert(fillCols(f, c, BATT_GREEN) == 2);
  battIcon(29, f, c); assert(fillCols(f, c, BATT_ORANGE) == 2);
  battIcon(20, f, c); assert(fillCols(f, c, BATT_ORANGE) == 1);
  battIcon(10, f, c); assert(fillCols(f, c, BATT_ORANGE) == 1);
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

// 한 번 두드림에 배터리 그림(사용자 12/02): 눈을 보이는 평소 상태에서만. 패드가 준 도안을 보이는 큐브는 한 번 두드림이 PC로 가는 입력이다
static void test_tap_shows_batt() {
  assert(tapShowsBatt(false, false, false, false));  // 손에 든 큐브 · 책상 위
  assert(tapShowsBatt(true, true, false, false));    // 패드 위 안 묶인 큐브(빈 도안 = 갸웃하는 눈)
  assert(tapShowsBatt(false, true, true, false));    // 인식이 풀려 눈으로 돌아간 큐브(도안은 남아 있다)
  assert(tapShowsBatt(true, false, true, false));    // 들어 올린 큐브(Lifted 눈)
  assert(!tapShowsBatt(true, true, true, false));    // 앱 아이콘 · AI 물음을 보이는 큐브
  assert(!tapShowsBatt(false, false, false, true));  // 잠드는 화면 · 잠 요청 중(도크는 건드림으로 따로 보인다)
}

int main() {
  test_tap_shows_batt();
  test_batt_smooth();
  test_batt_icon();
  test_find_blink_any_state();
  test_recognised_shows_icon_after_linked_pulse(); test_zero_rows_unassigned(); test_lifted_after_tail();
  test_sleep_screen(); test_docking(); test_sleep_request_is_dark(); test_two_taps(); test_dial_left_far();
  test_error_failed(); test_battery_corner_not_eyes(); test_link_loss_then_reconnecting(); test_boot_and_waking();
  test_eyes_one_row_down(); test_on_surface_same_as_ready(); test_linked_pulse_only_first();
  test_unlink_is_not_reconnecting(); test_dial_arrow_follows_level_not_motion();
  std::puts("face OK");
  return 0;
}
