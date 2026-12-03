#pragma once
// 공중에서 이어 두드린 횟수 단계(1~4). 아두이노 헤더 없이 PC에서 시험한다
#include <stdint.h>

class AirTaps {
 public:
  // 반응을 보고 나서 치는 것도 이어지게 한다: 빠른 두드림 기준(0.6 s)이면 두 번째가 늘 첫 번째가 된다
  static constexpr uint32_t CHAIN_MS = 3000;

  // 두드림 하나. 앞 두드림에서 CHAIN_MS 안이면 단계 + 1(최대 4), 아니면 1
  uint8_t hit(uint32_t now) {
    level_ = level_ && now - last_ < CHAIN_MS ? (level_ < 4 ? level_ + 1 : 4) : 1;
    last_ = now;
    return level_;
  }
  void reset() { level_ = 0; }

 private:
  uint8_t level_ = 0;
  uint32_t last_ = 0;
};
