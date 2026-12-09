#pragma once
#include <stdint.h>

constexpr uint8_t PAD_BORDER_LEVEL = 16, PAD_BORDER_PEAK = 22;

// 반 주기마다 방향을 바꾸고 양 끝에서 완만해지는 밝기 곡선. period는 짝수 ms다.
static inline uint8_t pad_pulse(uint32_t ms, uint16_t period, uint8_t low, uint8_t high) {
  const uint32_t phase = ms % period;
  const uint32_t rise = phase <= period / 2 ? phase : period - phase;
  const uint32_t x = 255 * rise / (period / 2);
  const uint32_t eased = x * x * (765 - 2 * x) / (255 * 255);
  return low + ((high - low) * eased + 127) / 255;
}

// 밝기 값(0~255)에 앱이 정한 패드 밝기(%)를 건다. 0이 아닌 값은 최소 1로 남겨 낮춰도 아주 꺼지지 않게 한다
static inline uint8_t pad_dim(uint8_t level, uint8_t pct) {
  if (!level || !pct) return 0;
  if (pct >= 100) return level;
  const uint32_t v = (uint32_t)level * pct / 100;
  return v ? (uint8_t)v : 1;
}
