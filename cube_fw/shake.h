#pragma once
// 공중에서 세게 흔들기 판정: 가속도 크기가 1 g에서 SHAKE_G(2 g, 곧 3 g 넘음) 넘게 벗어난 봉우리가
// 어느 WINDOW_MS(1.5 s) 구간 안에 PEAKS(6)개면 한 번 참. 마지막 봉우리에서 MIN_GAP_MS(80 ms) 안의
// 봉우리는 충격 뒤 출렁임이라 세지 않는다. 아두이노 헤더 없이 PC에서 시험한다. 아래 값은 실물로 맞출 시작값이다
#include <math.h>
#include <stdint.h>

class ShakeDetect {
 public:
  static constexpr float SHAKE_G = 2.0f, RELEASE_G = 0.4f;
  static constexpr uint8_t PEAKS = 6;
  static constexpr uint32_t WINDOW_MS = 1500, MIN_GAP_MS = 80;

  // 샘플마다 부른다. 바닥에서는 센 충격을 버려, 내려놓는 쿵이 흔들기로 세어지지 않게 한다
  bool step(float aMag, uint32_t now, bool inAir) {
    counted_ = false;
    const float d = fabsf(aMag - 1.0f);
    if (!inAir) {
      n_ = 0;
      hasLast_ = false;
      armed_ = true;
      return false;
    }
    if (d < RELEASE_G) armed_ = true;
    if (!armed_ || d <= SHAKE_G) return false;
    armed_ = false;
    if (hasLast_ && now - last_ < MIN_GAP_MS) return false;  // 출렁임
    last_ = now;
    hasLast_ = true;
    counted_ = true;
    uint8_t keep = 0;  // 창 밖 봉우리는 버린다
    for (uint8_t i = 0; i < n_; i++)
      if (now - t_[i] < WINDOW_MS) t_[keep++] = t_[i];
    n_ = keep;
    t_[n_++] = now;
    if (n_ < PEAKS) return false;
    n_ = 0;
    return true;
  }

  // 마지막으로 봉우리를 셀 때 창 안에 있던 봉우리 수(흔들기로 참을 낸 뒤 0)
  uint8_t count() const { return n_; }
  // 마지막 step이 봉우리를 하나 셌는지(참을 낸 봉우리도 포함)
  bool counted() const { return counted_; }

 private:
  uint32_t t_[PEAKS] = {};
  uint8_t n_ = 0;
  bool armed_ = true, hasLast_ = false, counted_ = false;
  uint32_t last_ = 0;
};
