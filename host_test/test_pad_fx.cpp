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

static void test_bloom_wave_moves_out() {
  PadFx fx;
  fx_clear(fx);
  fx_bloom(fx, 2, 6, 11, 14, 22, 0);
  fx_paint(fx, 1350, false, px);
  assert(sum(0, 16) > sum(4, 16));
  assert(sum(0, 16) > 0);
  assert(fx_active(fx, 1899));
  fx_paint(fx, 1900, false, px);
  for (int i = 0; i < 384; i++) assert(!px[i][0] && !px[i][1] && !px[i][2]);
  assert(!fx_active(fx, 1900));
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
  assert(is_color(5, 8, 1, 0.5));
  assert(is_color(7, 10, 1, 0.25));
  assert(near(px[0][0], 33) && near(px[0][1], 33) && near(px[0][2], 33));
}

static void test_grid_rest_progress() {
  PadFx fx;
  fx_clear(fx);
  fx_grid(fx, 1, 4, false, 0);
  fx_grid(fx, 1, 4, true, 100);
  fx_paint(fx, 600, false, px);
  assert(is_color(7, 10, 1, 0.425));
  fx_grid(fx, 1, 4, true, 700);  // 같은 rest를 다시 받아도 진행 유지
  fx_paint(fx, 1100, false, px);
  assert(is_color(7, 10, 1, 0.60));
  assert(is_color(5, 8, 1, 0.90));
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
  assert(is_color(5, 8, 1, 0.5));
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

int main() {
  test_bloom_fill_rises();
  test_bloom_wave_moves_out();
  test_bloom_restart_same_slot();
  test_two_blooms_independent();
  test_grid_zones();
  test_grid_rest_progress();
  test_grid_off_only_owner();
  test_rotated_edges();
  puts("test_pad_fx ok");
  return 0;
}
