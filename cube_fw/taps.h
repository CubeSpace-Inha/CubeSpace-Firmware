#pragma once
// 두드림 수 세기: 스케치의 충격 판정(TAP_G 등, 받은 그대로)이 받아들인 두드림을 한 번 · 두 번 · 세 번으로 묶는다.
// 아두이노 헤더 없이 PC에서 시험한다
#include <stdint.h>

class TapCounter {
 public:
  // 두드림 사이가 이보다 짧으면 이어진 두드림으로 센다. 세 번째가 오면 바로 3, 아니면 마지막 두드림에서 이 시간이 지나 1 · 2로 확정한다
  static constexpr uint32_t DTAP_MS = 600;

  uint8_t count = 0;    // 이어진 두드림 수(0이면 없음)
  uint32_t lastMs = 0;  // 마지막으로 센 두드림 시각(눈의 횟수 표시가 본다)

  // 받아들인 두드림 하나. 3이면 세 번(더 기다릴 게 없어 바로 알린다), 0이면 버림, 그 밖은 세는 중.
  // 세 번 뒤 이어진 두드림은 DTAP_MS 동안 조용해질 때까지 버린다: 네 번째가 새 한 번 두드림(AI 모드 YES)으로 나가지 않게
  uint8_t hit(uint32_t now) {
    if (afterTriple_ && now - dropMs_ < DTAP_MS) {
      dropMs_ = now;
      return 0;
    }
    afterTriple_ = false;
    count = count && now - lastMs < DTAP_MS ? count + 1 : 1;
    lastMs = now;
    if (count < 3) return count;
    count = 0;
    afterTriple_ = true;
    dropMs_ = now;
    return 3;
  }

  // 놓는 쿵 · 뗌(CubeOut.tapClear): 세던 수와 세 번 뒤 버리기를 함께 지운다(쿵이 세 번째로 세어져도 놓고 바로 한 두드림을 버리지 않게)
  void clear() {
    count = 0;
    afterTriple_ = false;
  }

  // 마지막 두드림 뒤 DTAP_MS 안에 다음이 없으면 1 · 2를 한 번 돌려준다(아니면 0). 루프마다 부른다
  uint8_t timeout(uint32_t now) {
    if (afterTriple_ && now - dropMs_ >= DTAP_MS) afterTriple_ = false;  // 조용해졌다(시각이 한 바퀴 돌아도 남지 않게)
    if (!count || now - lastMs < DTAP_MS) return 0;
    const uint8_t n = count;
    count = 0;
    return n;
  }

 private:
  bool afterTriple_ = false;  // 세 번을 알린 뒤 조용해지기 전
  uint32_t dropMs_ = 0;       // 세 번째 또는 마지막으로 버린 두드림 시각
};
