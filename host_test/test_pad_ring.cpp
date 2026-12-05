#include <cassert>
#include <cstdio>
#include <cstring>
#include "pad_ring.h"

static void fill(char cells[384], char c) { memset(cells, c, 384); }

static int countNot(const char cells[384], char c) {
  int n = 0;
  for (int i = 0; i < 384; i++) if (cells[i] != c) n++;
  return n;
}

static void test_positions_inside() {
  int16_t p[PR_LEN];
  pr_positions(5, 10, p);
  assert(p[0] == 105 && p[5] == 110 && p[6] == 134 && p[9] == 206);
  assert(p[10] == 230 && p[15] == 225 && p[16] == 201 && p[19] == 129);
  for (int i = 0; i < PR_LEN; i++) assert(p[i] != -1);
}

static void test_positions_corners() {
  int16_t p[PR_LEN];
  int n = 0;
  pr_positions(0, 0, p);
  for (int i = 0; i < PR_LEN; i++) if (p[i] != -1) n++;
  assert(n == 9);
  for (int i = 0; i <= 5; i++) assert(p[i] == -1);
  for (int i = 15; i <= 19; i++) assert(p[i] == -1);
  n = 0;
  pr_positions(12, 20, p);
  for (int i = 0; i < PR_LEN; i++) if (p[i] != -1) n++;
  assert(n == 9);
}

static void test_spin() {
  Ring rings[7];
  rings[2] = {RING_SPIN, 5, 10};
  char cells[384];
  fill(cells, '.');
  pr_paint(rings, 0, false, cells);
  assert(cells[105] == '2' && cells[129] == '2' && cells[153] == '2');
  assert(countNot(cells, '.') == 3);
  fill(cells, '.');
  pr_paint(rings, 60, false, cells);
  assert(cells[106] == '2' && cells[105] == '2' && cells[129] == '2');
  assert(countNot(cells, '.') == 3);
  char a[384];
  fill(a, '.');
  pr_paint(rings, 1200, false, a);
  fill(cells, '.');
  pr_paint(rings, 0, false, cells);
  assert(memcmp(a, cells, 384) == 0);
}

static void test_spin_edge_keeps_speed() {
  Ring rings[7];
  rings[1] = {RING_SPIN, 0, 0};
  char cells[384];
  fill(cells, '.');
  pr_paint(rings, 0, false, cells);
  assert(countNot(cells, '.') == 0);
  fill(cells, '.');
  pr_paint(rings, 6 * 60, false, cells);
  assert(cells[4] == '1' && countNot(cells, '.') == 1);
}

static void test_blink() {
  Ring rings[7];
  rings[3] = {RING_BLINK, 5, 10};
  int16_t p[PR_LEN];
  pr_positions(5, 10, p);
  uint32_t times[3] = {0, 60, 777};
  for (uint32_t ms : times) {
    char cells[384];
    fill(cells, '.');
    pr_paint(rings, ms, false, cells);
    assert(countNot(cells, '.') == PR_LEN);
    for (int i = 0; i < PR_LEN; i++) assert(cells[p[i]] == 'c');
  }
}

static void test_off_and_overlay() {
  Ring rings[7];
  rings[1] = {RING_OFF, 5, 10};
  rings[0] = {RING_SPIN, 5, 10};  // 칸 0은 건드리지 않는다
  char cells[384];
  fill(cells, 'w');
  pr_paint(rings, 0, false, cells);
  assert(countNot(cells, 'w') == 0);
  rings[4] = {RING_SPIN, 5, 10};
  pr_paint(rings, 0, false, cells);
  assert(countNot(cells, 'w') == 3);
}

static void test_rotated() {
  Ring rings[7];
  rings[2] = {RING_SPIN, 5, 10};
  char cells[384];
  fill(cells, '.');
  pr_paint(rings, 0, true, cells);
  assert(cells[383 - 105] == '2' && cells[383 - 129] == '2' && cells[383 - 153] == '2');
  assert(countNot(cells, '.') == 3);
}

int main() {
  test_positions_inside();
  test_positions_corners();
  test_spin();
  test_spin_edge_keeps_speed();
  test_blink();
  test_off_and_overlay();
  test_rotated();
  printf("pad_ring OK\n");
  return 0;
}
