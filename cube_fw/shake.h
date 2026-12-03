#pragma once
// 공중에서 마구 흔들기 판정: 가속도 크기가 1 g에서 SHAKE_G 넘게 벗어난 봉우리가 WINDOW_MS 안에 PEAKS개면 한 번 참.
// 아두이노 헤더 없이 PC에서 시험한다. 아래 값은 실물로 맞출 시작값이다
#include <math.h>
#include <stdint.h>

class ShakeDetect {
 public:
  static constexpr float SHAKE_G = 1.0f, RELEASE_G = 0.4f;
  static constexpr uint8_t PEAKS = 4;
  static constexpr uint32_t WINDOW_MS = 1200;

  // 샘플마다 부른다. 바닥에서는 센 충격을 버려, 내려놓는 쿵이 흔들기로 세어지지 않게 한다
  bool step(float aMag, uint32_t now, bool inAir) {
    const float d = fabsf(aMag - 1.0f);
    if (!inAir) {
      count_ = 0;
      armed_ = true;
      return false;
    }
    if (d < RELEASE_G) armed_ = true;
    if (!armed_ || d <= SHAKE_G) return false;
    armed_ = false;
    if (count_ && now - first_ >= WINDOW_MS) count_ = 0;
    if (!count_) first_ = now;
    if (++count_ < PEAKS) return false;
    count_ = 0;
    return true;
  }

 private:
  uint8_t count_ = 0;
  bool armed_ = true;
  uint32_t first_ = 0;
};
