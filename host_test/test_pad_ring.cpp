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
  pr_paint(rings, PR_STEP_MS, false, cells);
  assert(cells[106] == '2' && cells[105] == '2' && cells[129] == '2');
  assert(countNot(cells, '.') == 3);
  char a[384];
  fill(a, '.');
  pr_paint(rings, PR_LEN * PR_STEP_MS, false, a);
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
  pr_paint(rings, 6 * PR_STEP_MS, false, cells);
  assert(cells[4] == '1' && countNot(cells, '.') == 1);
}

static void test_blink() {
  Ring rings[7];
  rings[3] = {RING_BLINK, 5, 10};
  int16_t p[PR_LEN];
  pr_positions(5, 10, p);
  uint32_t times[3] = {0, 50, 777};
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

static void test_blink_does_not_black_out_spin() {
  Ring rings[7];
  rings[1] = {RING_SPIN, 5, 5};
  rings[2] = {RING_BLINK, 5, 10};  // 두 둘레가 9열 5~8줄을 같이 쓴다
  int16_t p1[PR_LEN], p2[PR_LEN];
  pr_positions(5, 5, p1);
  pr_positions(5, 10, p2);
  auto shared = [&](int16_t c) {
    for (int k = 0; k < PR_LEN; k++) if (p1[k] == c) return true;
    return false;
  };
  char cells[384];
  // ms 0: 앞머리 0 → 켜진 자리 k = 0, 19, 18
  fill(cells, '.');
  pr_paint(rings, 0, false, cells);
  assert(cells[p1[0]] == '1' && cells[p1[19]] == '1' && cells[p1[18]] == '1');
  for (int i = 0; i < PR_LEN; i++) if (!shared(p2[i])) assert(cells[p2[i]] == 'b');
  // 앞머리가 7인 때(ms 350): 켜진 k = 7, 6, 5 중 6 · 7이 겹치는 자리. 깜빡임 글자가 덮으면 안 된다
  fill(cells, '.');
  pr_paint(rings, 7 * PR_STEP_MS, false, cells);
  assert(shared(p1[6]) && shared(p1[7]));
  assert(cells[p1[5]] == '1' && cells[p1[6]] == '1' && cells[p1[7]] == '1');
}

int main() {
  test_positions_inside();
  test_positions_corners();
  test_spin();
  test_spin_edge_keeps_speed();
  test_blink();
  test_off_and_overlay();
  test_rotated();
  test_blink_does_not_black_out_spin();
  printf("pad_ring OK\n");
  return 0;
}
