// 패드 덧칠 계산: PC가 보낸 bloom(창이 큐브에 묶일 때 사각형 안쪽만 은은하게 차올랐다 꺼짐)과
// grid(창 옮기기 9칸 안내, 선 없이 칸을 면으로 칠함)를 시각에서 곧바로 계산해 384칸 색에 더한다.
// fx_paint의 값은 색 x 세기(255 = 전체)이며 밝기 단계는 곱하지 않는다(부르는 쪽이 곱한다).
// 좌표는 PC 좌표(행 0~15, 열 0~23). rotated면 칸 i를 383 - i에 쓴다.
// 순수 헤더: Arduino 의존 없음, 시각은 now 인자.
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>
#include "pad_lines.h"

constexpr uint32_t FX_FILL_RISE_MS = 600;    // 안쪽 0 -> 45 %
constexpr uint32_t FX_FILL_HOLD_END = 800;   // 45 % 유지 끝
constexpr uint32_t FX_FILL_FALL_END = 1500;  // 45 % -> 0 끝
constexpr uint32_t FX_BLOOM_MS = FX_FILL_FALL_END;  // bloom 끝(바깥으로 퍼지지 않는다)
constexpr uint32_t FX_GRID_REST_MS = 2000;   // rest 뒤 고른 칸 25 -> 60 %. 앱의 확정 시간(PICK_CONFIRM_MS)과 맞춘다

struct FxBloom {
  bool on = false;
  uint8_t r0 = 0, c0 = 0, r1 = 0, c1 = 0;
  uint32_t start = 0;
};

struct PadFx {
  FxBloom bloom[7];  // 칸 1~6 (0은 쓰지 않음)
  uint8_t gridSlot = 0;  // 0 = grid 없음
  uint8_t gridZone = 0;
  bool gridRest = false;
  uint32_t gridRestStart = 0;
};

static inline void fx_clear(PadFx& fx) { fx = PadFx(); }

static inline void fx_bloom(PadFx& fx, uint8_t slot, uint8_t r0, uint8_t c0, uint8_t r1, uint8_t c1, uint32_t now) {
  if (slot < 1 || slot > 6) return;
  FxBloom& b = fx.bloom[slot];
  b.on = true;
  b.r0 = r0; b.c0 = c0; b.r1 = r1; b.c1 = c1;
  b.start = now;  // 같은 칸이어도 처음부터
}

static inline void fx_grid(PadFx& fx, uint8_t slot, uint8_t zone, bool rest, uint32_t now) {
  if (slot < 1 || slot > 6 || zone > 8) return;
  bool same = fx.gridSlot == slot && fx.gridZone == zone && fx.gridRest == rest;
  fx.gridSlot = slot;
  fx.gridZone = zone;
  fx.gridRest = rest;
  if (!same) fx.gridRestStart = now;  // 같은 칸 · zone · rest면 진행 유지
}

static inline void fx_grid_off(PadFx& fx, uint8_t slot) {
  if (fx.gridSlot == slot) fx.gridSlot = 0;
}

static inline bool fx_active(const PadFx& fx, uint32_t now) {
  if (fx.gridSlot) return true;
  for (int s = 1; s <= 6; s++)
    if (fx.bloom[s].on && (uint32_t)(now - fx.bloom[s].start) < FX_BLOOM_MS) return true;
  return false;
}

// 끝난 bloom을 끈다(millis가 한 바퀴 돌아도 옛 bloom이 다시 살아나지 않게)
static inline void fx_expire(PadFx& fx, uint32_t now) {
  for (int s = 1; s <= 6; s++)
    if (fx.bloom[s].on && (uint32_t)(now - fx.bloom[s].start) >= FX_BLOOM_MS) fx.bloom[s].on = false;
}

// 한 칸의 최종 색: out = base + f * win / 255(채널마다 255로 자름).
// 켜야 할 덧칠(f != 0)이 있는데 win > 0이라도 전부 0이 되면, f가 가장 큰 채널(동률이면 모두)을 1로 올린다.
static inline void fx_mix(const uint8_t base[3], const uint8_t f[3], uint8_t win, uint8_t out[3]) {
  for (int j = 0; j < 3; j++) {
    unsigned v = base[j] + (unsigned)f[j] * win / 255;
    out[j] = v > 255 ? 255 : (uint8_t)v;
  }
  if (win > 0 && (f[0] | f[1] | f[2]) && !(out[0] | out[1] | out[2])) {
    uint8_t mx = f[0] > f[1] ? f[0] : f[1];
    if (f[2] > mx) mx = f[2];
    for (int j = 0; j < 3; j++)
      if (f[j] == mx) out[j] = 1;
  }
}

// (1 - cos pi x) / 2, x는 0~1로 자른다
static inline float fx_ease(float x) {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  return (1.0f - cosf(3.14159265f * x)) / 2.0f;
}

static inline void fx_add(uint8_t out[384][3], int r, int c, bool rotated, const uint8_t rgb[3], float v) {
  if (r < 0 || r > 15 || c < 0 || c > 23 || v <= 0) return;
  int i = r * 24 + c;
  if (rotated) i = 383 - i;
  for (int k = 0; k < 3; k++) {
    int s = out[i][k] + (int)(rgb[k] * v + 0.5f);
    out[i][k] = (uint8_t)(s > 255 ? 255 : s);
  }
}

// 사각형 전체(양 끝 포함)
static inline void fx_rect(uint8_t out[384][3], int r0, int c0, int r1, int c1, bool rotated, const uint8_t rgb[3], float v) {
  for (int r = r0; r <= r1; r++)
    for (int c = c0; c <= c1; c++) fx_add(out, r, c, rotated, rgb, v);
}

static inline void fx_interior(uint8_t out[384][3], int r0, int c0, int r1, int c1, bool rotated, const uint8_t rgb[3], float v) {
  for (int r = r0 + 1; r < r1; r++)
    for (int c = c0 + 1; c < c1; c++) fx_add(out, r, c, rotated, rgb, v);
}

static inline void fx_paint(const PadFx& fx, uint32_t now, bool rotated, uint8_t out[384][3]) {
  memset(out, 0, 384 * 3);
  for (int s = 1; s <= 6; s++) {
    const FxBloom& b = fx.bloom[s];
    if (!b.on) continue;
    uint32_t t = now - b.start;
    if (t >= FX_BLOOM_MS) continue;
    uint8_t rgb[3];
    pl_cell_color((char)('1' + s - 1), 0, 255, rgb);
    float fill;
    if (t < FX_FILL_RISE_MS) fill = 0.45f * fx_ease((float)t / FX_FILL_RISE_MS);
    else if (t < FX_FILL_HOLD_END) fill = 0.45f;
    else if (t < FX_FILL_FALL_END) fill = 0.45f * (1.0f - fx_ease((float)(t - FX_FILL_HOLD_END) / (FX_FILL_FALL_END - FX_FILL_HOLD_END)));
    else fill = 0;
    fx_interior(out, b.r0, b.c0, b.r1, b.c1, rotated, rgb, fill);
  }
  if (fx.gridSlot) {
    static const uint8_t RB[4] = {0, 5, 11, 16}, CB[4] = {0, 8, 16, 24};
    static const uint8_t white[3] = {255, 255, 255};
    uint8_t rgb[3];
    pl_cell_color((char)('1' + fx.gridSlot - 1), 0, 255, rgb);
    float k = 0;
    if (fx.gridRest) {
      uint32_t t = now - fx.gridRestStart;
      k = t >= FX_GRID_REST_MS ? 1.0f : (float)t / FX_GRID_REST_MS;
    }
    for (int z = 0; z < 9; z++) {
      int r0 = RB[z / 3], r1 = RB[z / 3 + 1] - 1, c0 = CB[z % 3], c1 = CB[z % 3 + 1] - 1;
      if (z == fx.gridZone) fx_rect(out, r0, c0, r1, c1, rotated, rgb, 0.25f + 0.35f * k);
      else fx_rect(out, r0, c0, r1, c1, rotated, white, (z / 3 + z % 3) % 2 ? 0.25f : 0.10f);  // 체크무늬로 칸을 가른다
    }
  }
}
