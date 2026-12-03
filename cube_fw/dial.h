#pragma once
// 셔틀 다이얼 판정: 빨리 돌린 것이 아니라 놓은 방향에서 돌린 각도로 본다. 45도 넘으면 ±1, 90도 넘으면 ±2,
// 내려갈 때는 5도 더(85 · 40도). 천천히(2 dps) 돌려도 같은 단계가 된다. 아두이노 헤더 없이 PC에서 시험한다
// 처음 30 · 60도였던 것을 덜 민감하게 올렸다
#include <math.h>
#include <stdint.h>

class Dial {
 public:
  static constexpr float SLOW_DEG = 45.0f, FAST_DEG = 90.0f, HYST_DEG = 5.0f;
  // 정말 가만함: 가속도가 가만하고 위에서 본 회전이 1 dps 미만인 채 1 s. 일부러 천천히(2 dps) 돌리는 것은 여기에 들지 않는다
  // 1 dps는 켜질 때 잡은 자이로 영점의 남은 오차(0.1 dps 안팎)보다 넉넉히 크다
  static constexpr float REST_DPS = 1.0f;
  static constexpr float REST_MS = 1000.0f;
  // 가만할 때 이 안이면 각도를 0으로 다시 잡는다. 0단계(SLOW_DEG 아래)에서 가만하면 어느 각도든 지금 방향이 새 0이다:
  // 패드에서 밀며 조금씩 틀어진 각도가 쌓여 고르기가 저절로 열리지 않게. 1단계 이상에서 쉬면 그 단계를 지킨다
  static constexpr float REZERO_DEG = 10.0f;

  static int8_t levelFor(float angle, int8_t cur) {
    const float a = fabsf(angle);
    const int c = cur < 0 ? -cur : cur;
    int lv = a >= FAST_DEG ? 2 : a >= SLOW_DEG ? 1 : 0;
    if (c == 2 && lv < 2 && a >= FAST_DEG - HYST_DEG) lv = 2;
    if (c >= 1 && lv < 1 && a >= SLOW_DEG - HYST_DEG) lv = 1;
    return angle < 0 ? -lv : lv;
  }

  // 놓음 · 뗌(S1 확정 바뀜)마다: 지금 방향이 새 0이다
  void reset() { angle_ = 0; level_ = 0; }

  // rate: 위에서 본 회전 속도(dps, 영점 뺀 값, 오른쪽 +), dt: s, still: 가속도가 가만함, onPad: S1 눌림(이때만 센다)
  int8_t step(float rate, float dt, bool still, bool onPad) {
    const bool quiet = still && fabsf(rate) < REST_DPS;
    quietMs_ = quiet ? quietMs_ + dt * 1000.0f : 0;
    rest_ = quietMs_ >= REST_MS;
    if (!onPad) return level_;
    if (rest_) {
      // 가만한 동안은 적분하지 않아 영점 오차가 쌓이지 않는다
      if (level_ == 0 || fabsf(angle_) < REZERO_DEG) angle_ = 0;
    } else {
      angle_ += rate * dt;
    }
    level_ = levelFor(angle_, level_);
    return level_;
  }

  bool atRest() const { return rest_; }  // 패드 위에서 자이로 영점을 따라가도 되는 때
  float angle() const { return angle_; }
  int8_t level() const { return level_; }

 private:
  float angle_ = 0, quietMs_ = 0;
  bool rest_ = false;
  int8_t level_ = 0;
};

// 위에서 본 돌림 · 가만함 · 자이로 영점을 샘플(약 2 ms)마다 판정한다(pollTurn에서 옮겨 PC에서 시험한다)
// 영점 · 중력 · 다이얼은 스케치의 것을 가리킨다(영점 잡기 · 두드림 · 수평 가속도 · 눈이 같은 값을 쓴다)
class Turn {
 public:
  // 놓여 있음 판정: 가속도 크기가 1 g ± STILL_G, 샘플 사이 변화가 STILL_JUMP_G 미만,
  // 자이로(영점 뺀 값)가 STILL_SPIN_DPS 미만인 상태가 STILL_HOLD_MS 이어짐. 다이얼은 이 판정과 따로 Dial의 '정말 가만함'을 쓴다
  static constexpr float STILL_G = 0.05f;
  static constexpr float STILL_JUMP_G = 0.03f;
  static constexpr float STILL_SPIN_DPS = 10.0f;
  static constexpr uint32_t STILL_HOLD_MS = 200;
  // 켜진 뒤 이만큼 가만하면(위 판정) 빠른 영점 따라가기를 마친 것으로 본다
  static constexpr uint32_t BIAS_SETTLE_MS = 1000;
  // 위에서 봤을 때 시계 방향을 오른쪽으로 본다. 반대로 나오면 -1로 바꾼다
  static constexpr float RIGHT_SIGN = -1.0f;
  // 영점 따라가기 빠르기(샘플마다 남은 차이의 몫, 2 ms 샘플). 빠르게 약 0.2 s, 패드 위 가만할 때는 약 4 s
  static constexpr float BIAS_FAST = 0.01f;
  static constexpr float BIAS_SLOW = 0.0005f;

  Turn(float (&bias)[3], float (&gravity)[3], Dial& dial) : bias_(bias), gravity_(gravity), dial_(dial) {}

  // a: g, gy: dps(영점 빼기 전), dt: s, onPad: S1 눌림(다이얼은 이때만 센다). 중력 방향을 모르면(떨어뜨리는 중) false
  bool step(const float a[3], const float gy[3], float dt, uint32_t now, bool onPad) {
    float aNorm = 0, aJump = 0, spin = 0;
    len = 0;
    for (int k = 0; k < 3; k++) {
      gravity_[k] += (a[k] - gravity_[k]) * 0.02f;
      len += gravity_[k] * gravity_[k];
      aNorm += a[k] * a[k];
      aJump = fmaxf(aJump, fabsf(a[k] - aPrev_[k]));
      spin = fmaxf(spin, fabsf(gy[k] - bias_[k]));
      aPrev_[k] = a[k];
    }
    len = sqrtf(len);
    if (len < 0.5f) return false;

    // 놓여 있는지는 가속도로 본다(자이로 영점이 틀려도 판단이 흔들리지 않게)
    const bool accelSteady = fabsf(sqrtf(aNorm) - 1.0f) < STILL_G && aJump < STILL_JUMP_G;
    const bool steady = accelSteady && spin < STILL_SPIN_DPS;
    if (!steady) stillSince = now;
    held = now - stillSince > STILL_HOLD_MS;
    if (!accelSteady) aStillSince_ = now;
    const bool accelHeld = now - aStillSince_ > STILL_HOLD_MS;

    rate = 0;
    for (int k = 0; k < 3; k++) rate += (gy[k] - bias_[k]) * gravity_[k] / len;
    rate *= RIGHT_SIGN;

    // 셔틀 다이얼: 속도와 상관없이 놓은 방향에서 돌린 각도로 센다. 패드 위에서만 센다
    dial_.step(rate, dt, accelSteady, onPad);

    // 자이로 영점 따라가기. 켜진 뒤 처음 가라앉기 전에는 가속도만 가만해도 빠르게: 손에 든 채 깨어 10 dps 넘게 틀린 영점은
    // '가만함'(10 dps 미만)을 영영 못 세워 바로잡히지 않았다. 그 뒤 패드 밖은 예전처럼(가속도 가만 + 10 dps 미만) 빠르게 —
    // 가속도만 보면 손에서 돌리는 것까지 먹는다. 패드 위는 정말 가만할 때(1 dps 미만 1 s)만 아주 천천히: 천천히 시작한 돌림을 먹지 않게.
    // 다만 손에서 10 dps 미만으로 돌린 것은 패드 밖 따라가기가 먹으므로, 놓을 때마다 1 s 가만할 때까지는 빠르게 다시 잡는다
    // (값: 놓고 1 s 안에 시작한 10 dps 미만 돌림은 먹힌다 — 재검토 N1 판정)
    if (onPad && !prevPad_) padSettled_ = false;
    prevPad_ = onPad;
    const float k = (accelHeld && !settled) || (held && (!onPad || !padSettled_)) ? BIAS_FAST : onPad && dial_.atRest() ? BIAS_SLOW : 0;
    for (int i = 0; i < 3; i++) bias_[i] += (gy[i] - bias_[i]) * k;
    if (now - stillSince > BIAS_SETTLE_MS) settled = true;
    if (onPad && now - stillSince > BIAS_SETTLE_MS) padSettled_ = true;
    return true;
  }

  float len = 0, rate = 0;  // 이번 샘플: 중력 크기(g), 위에서 본 회전(dps, 오른쪽 +)
  bool held = false;        // 가속도 + 자이로가 STILL_HOLD_MS 넘게 가만함
  uint32_t stillSince = 0;  // 마지막으로 가만하지 않았던 때(움직임 · 도크 잠 2 s가 쓴다)
  bool settled = false;     // 켜진 뒤 한 번 가라앉아 영점을 잡았는지

 private:
  float (&bias_)[3];
  float (&gravity_)[3];
  Dial& dial_;
  float aPrev_[3] = {0, 0, 0};
  uint32_t aStillSince_ = 0;  // 마지막으로 가속도가 가만하지 않았던 때
  bool padSettled_ = false, prevPad_ = false;  // 이번에 놓은 뒤 1 s 가만해 영점을 다시 잡았는지
};
