#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "pad_lines.h"
#include "pad_fx.h"

static uint8_t px[384][3];

static void pal(int slot, uint8_t rgb[3]) { pl_cell_color((char)('1' + slot - 1), 0, 255, rgb); }
static bool near(int a, int b, int tol = 2) { return abs(a - b) <= tol; }
static bool is_color(int r, int c, int slot, double f) {
  uint8_t p[3];
  pal(slot, p);
  for (int k = 0; k < 3; k++) if (!near(px[r * 24 + c][k], (int)(p[k] * f + 0.5))) return false;
  return true;
}
static bool zero(int r, int c) { return !px[r * 24 + c][0] && !px[r * 24 + c][1] && !px[r * 24 + c][2]; }
static int sum(int r, int c) { return px[r * 24 + c][0] + px[r * 24 + c][1] + px[r * 24 + c][2]; }

static void test_bloom_fill_rises() {
  PadFx fx;
  fx_clear(fx);
  fx_bloom(fx, 2, 6, 11, 14, 22, 0);
  fx_paint(fx, 0, false, px);
  assert(zero(10, 16));
  for (uint32_t t = 0; t < 2000; t += 50) {
    fx_paint(fx, t, false, px);
    assert(zero(6, 11));
  }
  fx_paint(fx, 600, false, px);
  assert(is_color(10, 16, 2, 0.45));
  assert(zero(3, 16));
}

// 바깥으로 퍼지지 않는다: 사각형 밖은 어느 때도 켜지지 않고, 1500 ms에 끝난다
static void test_bloom_stays_inside() {
  PadFx fx;
  fx_clear(fx);
  fx_bloom(fx, 2, 6, 11, 14, 22, 0);
  for (uint32_t t = 0; t < 2000; t += 50) {
    fx_paint(fx, t, false, px);
    for (int r = 0; r < 16; r++)
      for (int c = 0; c < 24; c++)
        if (r < 6 || r > 14 || c < 11 || c > 22) assert(zero(r, c));
  }
  fx_paint(fx, 1150, false, px);
  assert(sum(10, 16) > 0);
  assert(fx_active(fx, 1499));
  fx_paint(fx, 1500, false, px);
  for (int i = 0; i < 384; i++) assert(!px[i][0] && !px[i][1] && !px[i][2]);
  assert(!fx_active(fx, 1500));
}

static void test_bloom_restart_same_slot() {
  PadFx fx;
  fx_clear(fx);
  fx_bloom(fx, 2, 6, 11, 14, 22, 0);
  fx_bloom(fx, 2, 6, 11, 14, 22, 1000);
  fx_paint(fx, 1600, false, px);
  assert(is_color(10, 16, 2, 0.45));
}

static void test_two_blooms_independent() {
  PadFx fx;
  fx_clear(fx);
  fx_bloom(fx, 1, 1, 1, 5, 8, 0);
  fx_bloom(fx, 2, 8, 12, 14, 22, 0);
  fx_paint(fx, 600, false, px);
  assert(is_color(3, 4, 1, 0.45));
  assert(is_color(11, 17, 2, 0.45));
}

static void test_grid_zones() {
  PadFx fx;
  fx_clear(fx);
  fx_grid(fx, 1, 4, false, 0);
  assert(fx_active(fx, 0));
  fx_paint(fx, 0, false, px);
  // 고른 칸은 선 없이 칸 전체가 같은 색
  assert(is_color(5, 8, 1, 0.25));
  assert(is_color(7, 10, 1, 0.25));
  assert(is_color(10, 15, 1, 0.25));
  // 나머지는 체크무늬 흰색: 칸 0(짝) 10 %, 칸 1(홀) 25 %. 칸 안은 모두 같은 값(선 없음)
  assert(near(px[0][0], 26) && near(px[0][1], 26) && near(px[0][2], 26));
  assert(!memcmp(px[0], px[2 * 24 + 3], 3) && !memcmp(px[0], px[4 * 24 + 7], 3));
  assert(near(px[8][0], 64) && near(px[8][1], 64) && near(px[8][2], 64));
  assert(!memcmp(px[8], px[2 * 24 + 12], 3));
}

static void test_grid_rest_progress() {
  PadFx fx;
  fx_clear(fx);
  fx_grid(fx, 1, 4, false, 0);
  fx_grid(fx, 1, 4, true, 100);
  fx_paint(fx, 1100, false, px);  // 2000 ms의 절반
  assert(is_color(7, 10, 1, 0.425));
  fx_grid(fx, 1, 4, true, 1500);  // 같은 rest를 다시 받아도 진행 유지
  fx_paint(fx, 2100, false, px);
  assert(is_color(7, 10, 1, 0.60));
  assert(is_color(5, 8, 1, 0.60));
  fx_paint(fx, 5000, false, px);
  assert(is_color(7, 10, 1, 0.60));
  fx_grid(fx, 1, 4, false, 5000);
  fx_paint(fx, 5000, false, px);
  assert(is_color(7, 10, 1, 0.25));
}

static void test_grid_off_only_owner() {
  PadFx fx;
  fx_clear(fx);
  fx_grid(fx, 1, 4, false, 0);
  fx_grid_off(fx, 2);
  assert(fx_active(fx, 0));
  fx_paint(fx, 0, false, px);
  assert(is_color(5, 8, 1, 0.25));
  fx_grid_off(fx, 1);
  assert(!fx_active(fx, 0));
  fx_paint(fx, 0, false, px);
  for (int i = 0; i < 384; i++) assert(!px[i][0] && !px[i][1] && !px[i][2]);
}

static void test_rotated_edges() {
  PadFx fx;
  fx_clear(fx);
  fx_bloom(fx, 3, 0, 0, 15, 23, 0);
  fx_grid(fx, 3, 2, true, 0);
  static uint8_t a[384][3], b[384][3];
  for (uint32_t t = 0; t < 2000; t += 150) {
    fx_paint(fx, t, false, a);
    fx_paint(fx, t, true, b);
    for (int i = 0; i < 384; i++) assert(!memcmp(a[i], b[383 - i], 3));
  }
}

// 비대칭 bloom(가장자리 쪽 직사각형)을 돌려 견준다
static void test_rotated_asymmetric_bloom() {
  PadFx fx;
  fx_clear(fx);
  fx_bloom(fx, 4, 0, 16, 4, 23, 0);
  static uint8_t a[384][3], b[384][3];
  bool lit = false;
  for (uint32_t t = 50; t < 1500; t += 100) {
    fx_paint(fx, t, false, a);
    fx_paint(fx, t, true, b);
    for (int i = 0; i < 384; i++) {
      assert(!memcmp(a[i], b[383 - i], 3));
      if (a[i][0] | a[i][1] | a[i][2]) lit = true;
    }
  }
  assert(lit);
}

// 낮은 밝기(win 7)에서도 흰 테두리는 흰색으로 남는다
static void test_mix_low_brightness() {
  uint8_t out[3];
  const uint8_t z[3] = {0, 0, 0}, w[3] = {33, 33, 33}, c[3] = {124, 92, 255};
  fx_mix(z, w, 7, out);
  assert(out[0] == 1 && out[1] == 1 && out[2] == 1);
  fx_mix(z, c, 7, out);  // 124*7/255=3 이라 0이 아니면 규칙은 건드리지 않는다
  assert(out[0] == 3 && out[1] == 2 && out[2] == 7);
  const uint8_t d[3] = {20, 10, 30};  // 모두 0이 되는 win 1: 가장 밝은 채널만 1
  fx_mix(z, d, 1, out);
  assert(out[0] == 0 && out[1] == 0 && out[2] == 1);
  fx_mix(z, w, 0, out);
  assert(!out[0] && !out[1] && !out[2]);
  const uint8_t nz[3] = {0, 0, 0};
  fx_mix(z, nz, 7, out);
  assert(!out[0] && !out[1] && !out[2]);
  const uint8_t e[3] = {22, 22, 22}, big[3] = {255, 255, 255};
  fx_mix(e, big, 255, out);  // 22+255가 255로 잘린다
  assert(out[0] == 255 && out[1] == 255 && out[2] == 255);
  fx_mix(e, big, 100, out);  // 22+100
  assert(out[0] == 122);
}

static void test_expire() {
  PadFx fx;
  fx_clear(fx);
  fx_bloom(fx, 1, 2, 2, 5, 5, 1000);
  fx_expire(fx, 2499);
  assert(fx.bloom[1].on);
  fx_expire(fx, 2500);
  assert(!fx.bloom[1].on);
}

int main() {
  test_bloom_fill_rises();
  test_bloom_stays_inside();
  test_bloom_restart_same_slot();
  test_two_blooms_independent();
  test_grid_zones();
  test_grid_rest_progress();
  test_grid_off_only_owner();
  test_rotated_edges();
  test_rotated_asymmetric_bloom();
  test_mix_low_brightness();
  test_expire();
  puts("test_pad_fx ok");
  return 0;
}
