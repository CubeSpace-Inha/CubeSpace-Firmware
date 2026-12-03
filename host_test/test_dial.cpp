#include <cassert>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include "dial.h"

// 시험 도구: 2 ms마다(pollTurn과 같게) 일정한 속도를 넣는다
struct Rig {
  Dial D;
  int8_t run(float seconds, float rateDps, bool still = true, bool onPad = true) {
    const int n = (int)lroundf(seconds / 0.002f);
    int8_t lv = 0;
    for (int i = 0; i < n; i++) lv = D.step(rateDps, 0.002f, still);  // onPad는 다이얼 세기에 쓰지 않는다(공중에서도 셈)
    return lv;
  }
};

static void test_fast_turn() {
  Rig r;
  assert(r.run(0.7f, 140.0f, false) == 2);  // 98도
}

// 천천히 돌려도 각도로 센다(예전 판은 3 dps 아래를 버리고, 가만함 200 ms마다 0으로 되돌려 못 셌다)
static void test_slow_turn_5dps() {
  Rig r;
  assert(r.run(10.0f, 5.0f) == 1);  // 50도
  assert(fabsf(r.D.angle() - 50.0f) < 1.0f);
}

static void test_slow_turn_2dps() {
  Rig r;
  assert(r.run(47.5f, 2.0f) == 2);  // 95도
}

static void test_hold_then_back() {
  Rig r;
  r.run(5.0f, 10.0f);  // 50도
  assert(r.run(60.0f, 0.0f) == 1);  // 가만히 1분: 그대로
  assert(fabsf(r.D.angle() - 50.0f) < 0.5f && r.D.atRest());
  assert(r.run(4.0f, -5.0f) == 0);  // 30도로 돌아옴
}

// 자이로 영점이 0.2 dps 어긋난 채 10분 가만히 두어도 단계가 생기지 않는다
static void test_bias_drift_at_rest() {
  Rig r;
  assert(r.run(600.0f, 0.2f) == 0);
  assert(fabsf(r.D.angle()) < 1.0f);
  Rig q;  // 왼쪽으로 어긋나도 같다
  assert(q.run(600.0f, -0.2f) == 0);
}

static void test_repress_resets() {
  Rig r;
  r.run(5.0f, 10.0f);  // 50도
  assert(r.D.level() == 1);
  r.D.reset();
  assert(r.D.level() == 0 && r.D.angle() == 0.0f);
  assert(r.run(2.0f, 10.0f) == 0);  // 새 기준에서 20도
}

// 들고 있을 때도 돌림을 센다(큐브 윗면에 보이기). PC로 보낼지는 CubeLogic이 S1 눌림으로 거른다(test_air_dial_not_sent)
static void test_counts_in_air() {
  Rig r;
  assert(r.run(1.0f, 100.0f, false, false) == 2);  // 100도
  assert(fabsf(r.D.angle() - 100.0f) < 1.0f);
}

static void test_left_and_hysteresis() {
  assert(Dial::levelFor(44.9f, 0) == 0 && Dial::levelFor(45.0f, 0) == 1 && Dial::levelFor(90.0f, 1) == 2);
  assert(Dial::levelFor(85.1f, 2) == 2 && Dial::levelFor(84.9f, 2) == 1);  // 내려갈 때 85도
  assert(Dial::levelFor(40.1f, 1) == 1 && Dial::levelFor(39.9f, 1) == 0);  // 내려갈 때 40도
  assert(Dial::levelFor(-45.0f, 0) == -1 && Dial::levelFor(-91.0f, -1) == -2 && Dial::levelFor(-86.0f, -2) == -2);
  Rig r;
  assert(r.run(1.0f, -100.0f, false) == -2);
}

// 아주 느린 떨림(1 dps 미만)은 가만함으로 보아 세지 않고, 0단계에서 가만하면 지금 방향을 새 0으로 잡는다
static void test_rest_rezero_near_zero() {
  Rig r;
  r.run(1.0f, 8.0f);  // 8도
  r.run(2.0f, 0.0f);  // 가만히: 0으로
  assert(r.D.angle() == 0.0f && r.D.level() == 0);
  r.run(2.0f, 10.0f);  // 20도에서 멈추면(0단계) 그 방향이 새 0
  r.run(2.0f, 0.0f);
  assert(r.D.angle() == 0.0f);
  assert(r.run(3.0f, 10.0f) == 0);  // 이어 30도 돌려도 아직 0단계
}

// 12/03 QA: 패드에서 밀며 조금씩 틀어진 각도가 쌓여 고르기가 저절로 열렸다(30도 → 2 s 가만 → 20도 = 50도, 1단계).
// 0단계에서 1 s 넘게 가만하면 새 0이라 쌓이지 않는다. 1단계 이상에서 쉬면 그 단계를 지킨다(test_hold_then_back)
static void test_twist_does_not_accumulate() {
  Rig r;
  r.run(1.0f, 30.0f, false);  // 미는 동안 30도 틀어짐
  r.run(2.0f, 0.0f);
  assert(r.run(1.0f, 20.0f, false) == 0);
  assert(fabsf(r.D.angle() - 20.0f) < 0.5f);
}

// pollTurn과 같은 흐름(Turn): 2 ms마다 가속도(가만, 위아래 1 g)와 자이로(실제 영점 + 돌림 + 잡음)를 넣는다
// 영점 치우침 경우들을 실제 코드로 돌린다
struct TurnRig {
  float bias[3] = {0, 0, 0}, grav[3] = {0, 0, 1};
  Dial dial;
  Turn T{bias, grav, dial};
  float trueBias[3] = {0, 0, 0};
  float noise = 0;
  float shake = 0;       // 가속도 x에 샘플마다 번갈아 더하는 흔들림(놓는 쿵 · 들고 움직임: 가만하지 않음)
  uint32_t now = 1000, rng = 12345;
  float turned = 0;      // 실제로 돌린 각도(오른쪽 +)
  int8_t maxAbs = 0;     // 지금까지 나온 가장 큰 |단계|
  bool everHeld = false;
  float gauss() {
    const float u1 = ((rng = rng * 1664525u + 1013904223u) >> 8) / 16777216.0f + 1e-7f;
    const float u2 = ((rng = rng * 1664525u + 1013904223u) >> 8) / 16777216.0f;
    return sqrtf(-2 * logf(u1)) * cosf(6.2831853f * u2);
  }
  // right: 위에서 본 시계 방향 dps
  void sample(float right, bool onPad) {
    const float a[3] = {shake * ((now / 2) % 2 ? 1 : -1), 0, 1};
    float g[3];
    for (int k = 0; k < 3; k++) g[k] = trueBias[k] + (noise ? noise * gauss() : 0);
    g[2] += right * Turn::RIGHT_SIGN;  // 중력이 +z라 rate = (g - 영점)z x RIGHT_SIGN = right
    T.step(a, g, 0.002f, now, onPad);
    now += 2;
    turned += right * 0.002f;
    if (abs(dial.level()) > abs(maxAbs)) maxAbs = dial.level();
    everHeld |= T.held;
  }
  void hold(float s, float dps, bool onPad = true) {
    for (int i = 0, n = (int)lroundf(s / 0.002f); i < n; i++) sample(dps, onPad);
  }
  void ramp(float s, float to, bool onPad = true) {  // 0에서 to까지 고르게
    for (int i = 0, n = (int)lroundf(s / 0.002f); i < n; i++) sample(to * i / n, onPad);
  }
  void shaky(float s, bool onPad) {  // 흔들리며(가만하지 않게) s초
    shake = 0.2f;
    hold(s, 0, onPad);
    shake = 0;
  }
  void place() {  // 놓음: S1 확정 때 스케치가 다이얼 기준을 다시 잡고, 놓는 쿵 0.1 s
    dial.reset();
    shaky(0.1f, true);
  }
};

// 천천히 시작한 돌림(0.5 ~ 3 s에 걸쳐 빨라짐)을 패드 위 영점 따라가기가 먹으면 안 된다. 멈춘 뒤 거꾸로 흘러도 안 된다
static void slowStart(float rampS, float peak, float holdS, int8_t want, float noise = 0) {
  TurnRig r;
  r.noise = noise;
  r.hold(3.0f, 0);  // 놓고 가만히(영점을 한 번 잡은 평소)
  r.ramp(rampS, peak);
  r.hold(holdS, peak);
  const float target = r.turned;
  assert(r.dial.level() == want);
  assert(fabsf(r.bias[2]) < 0.2f);
  r.hold(60.0f, 0);  // 멈추고 1분
  assert(r.dial.level() == want && r.maxAbs == want);
  assert(fabsf(r.dial.angle() - target) < 3.0f);
}

static void test_turn_ramped_slow_start() {
  slowStart(0.5f, 2.0f, 47.25f, 2);         // 2 dps, 0.5 s에 걸쳐 시작해 95도
  slowStart(1.0f, 2.0f, 47.0f, 2, 0.2f);    // 잡음 0.2 dps
  slowStart(2.0f, 5.0f, 11.0f, 1);          // 5 dps, 2 s 램프로 60도
  slowStart(3.0f, 10.0f, 8.0f, 2);          // 10 dps, 3 s 램프로 95도
  slowStart(2.0f, -5.0f, 11.0f, -1);        // 왼쪽도 같다
}

// 손에 든 채 깨어 위아래 축 영점을 12 dps 틀리게 잡음. 패드 위에 가만히 두면 바로잡혀 다이얼이 생기지 않는다
static void test_turn_wake_bias_error_on_pad() {
  TurnRig r;
  r.noise = 0.2f;
  r.bias[2] = -12;
  r.hold(60.0f, 0);
  assert(r.maxAbs == 0 && r.dial.level() == 0);
  assert(fabsf(r.bias[2]) < 0.3f && r.T.settled && r.T.held);
}

// x축 영점이 12 dps 틀린 채 패드 밖(책상 · 손)에 가만히: 가만함이 서야 유휴 잠 · 도크 잠 2 s · EV_ACCEL 멈춤이 된다
static void test_turn_wake_bias_error_off_pad() {
  TurnRig r;
  r.noise = 0.2f;
  r.bias[0] = -12;
  r.hold(10.0f, 0, false);
  assert(r.everHeld && r.T.held && fabsf(r.bias[0]) < 0.3f && r.T.settled);
}

// 영점을 한 번 잡은 뒤 패드 밖에서 10 dps 넘게 돌리는 것(가속도는 1 g 그대로)은 영점으로 먹지 않는다
static void test_turn_hand_rotation_not_absorbed() {
  TurnRig r;
  r.hold(3.0f, 0, false);
  assert(r.T.settled);
  r.hold(2.0f, 30.0f, false);
  assert(fabsf(r.bias[2]) < 0.1f);
}

// 영점을 잡은 뒤 손에서 천천히(10 dps 미만, 가속도 가만) 돌리면 그만큼 영점이 틀어진다(패드 밖 따라가기가 먹음).
// 그대로 놓으면 패드 위에서는 1 dps 미만일 때만 따라가 다이얼이 흘렀다. 놓을 때마다 1 s 가만할 때까지 빠르게 다시 잡는다
static void handTurnThenPlace(float handDps, bool settleFirst) {
  TurnRig r;
  r.noise = 0.2f;
  if (settleFirst) r.hold(3.0f, 0, false);
  r.hold(2.0f, handDps, false);
  r.place();
  r.hold(60.0f, 0);
  assert(r.maxAbs == 0 && r.dial.level() == 0 && fabsf(r.bias[2]) < 0.3f);
}

static void test_turn_hand_turn_then_place() {
  handTurnThenPlace(3.0f, true);
  handTurnThenPlace(5.0f, true);
  handTurnThenPlace(8.0f, true);
  handTurnThenPlace(4.0f, false);  // 깨자마자 손에서 4 dps로 돌리는 중에 가라앉음 판정 → 바로 놓음
}

// 패드 위에서 틀어진 영점(놓은 직후 1 s 안에 시작한 느린 돌림을 먹는 등)은 들어 다시 놓으면 바로잡힌다
static void test_turn_replace_recovers_bias() {
  TurnRig r;
  r.noise = 0.2f;
  r.place();
  r.hold(3.0f, 0);
  r.bias[2] = 4.0f;    // 패드 위에서 4 dps 틀어짐
  r.shaky(0.3f, false);  // 들어서 옮김(가만하지 않음)
  r.maxAbs = 0;
  r.place();
  r.hold(60.0f, 0);
  assert(r.maxAbs == 0 && r.dial.level() == 0 && fabsf(r.bias[2]) < 0.3f);
}

int main() {
  test_fast_turn(); test_slow_turn_5dps(); test_slow_turn_2dps(); test_hold_then_back(); test_bias_drift_at_rest();
  test_repress_resets(); test_counts_in_air(); test_left_and_hysteresis(); test_rest_rezero_near_zero(); test_twist_does_not_accumulate();
  test_turn_ramped_slow_start(); test_turn_wake_bias_error_on_pad(); test_turn_wake_bias_error_off_pad();
  test_turn_hand_rotation_not_absorbed(); test_turn_hand_turn_then_place(); test_turn_replace_recovers_bias();
  std::puts("dial OK");
  return 0;
}
