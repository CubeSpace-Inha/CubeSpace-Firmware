#include <cassert>
#include <cstdio>
#include "taps.h"

// 한 번 · 두 번은 마지막 두드림에서 0.6 s 뒤에 한 번만 알린다
static void test_single_and_double() {
  TapCounter t;
  assert(t.hit(1000) == 1);
  assert(t.timeout(1599) == 0);
  assert(t.timeout(1600) == 1);
  assert(t.timeout(1700) == 0);
  assert(t.hit(3000) == 1 && t.hit(3200) == 2);
  assert(t.timeout(3799) == 0);
  assert(t.timeout(3800) == 2);
  assert(t.timeout(5000) == 0);
}

// 세 번째는 기다리지 않고 바로 알리고, 그 뒤 한 번 · 두 번이 따로 나오지 않는다
static void test_triple() {
  TapCounter t;
  assert(t.hit(1000) == 1 && t.hit(1200) == 2 && t.hit(1400) == 3);
  assert(t.timeout(2100) == 0);
}

// 사이가 0.6 s 이상이면 따로 센다
static void test_slow_taps_are_separate() {
  TapCounter t;
  assert(t.hit(1000) == 1);
  assert(t.timeout(1600) == 1);
  assert(t.hit(1700) == 1);
  assert(t.timeout(2300) == 1);
}

// 세 번 뒤 이어진 두드림(네 번째 · 다섯 번째 …)은 버린다: 세지 않고(0), 횟수 표시 시각도 그대로, 한 번 두드림(YES)으로 나가지 않는다.
// 조용해진 지 0.6 s가 지나야 새 두드림을 다시 센다
static void test_taps_after_triple_are_dropped() {
  TapCounter t;
  t.hit(1000), t.hit(1200);
  assert(t.hit(1400) == 3);
  assert(t.hit(1600) == 0 && t.lastMs == 1400);  // 네 번째
  assert(t.hit(2100) == 0);                      // 네 번째에서 0.6 s 안: 아직 이어진 것
  for (uint32_t now = 2100; now < 4000; now += 10) assert(t.timeout(now) == 0);
  assert(t.hit(4000) == 1);                      // 조용해진 뒤의 새 두드림
  assert(t.timeout(4600) == 1);
}

// 놓는 쿵 · 뗌으로 지우면(CubeOut.tapClear) 세 번 뒤 버리기도 함께 끝난다: 손에서 흔들린 두 번 + 놓는 쿵이 세 번으로 세어져도
// 놓고 바로 한 첫 두드림이 버려지지 않게
static void test_clear_ends_drop_window() {
  TapCounter t;
  t.hit(1000), t.hit(1200);
  assert(t.hit(1400) == 3);
  t.clear();
  assert(t.hit(1800) == 1);
  assert(t.timeout(2400) == 1);
}

// 버리기는 조용해지면 스스로 끝난다: 시각이 한 바퀴(2^32 ms) 돌아 같은 자리에 온 두드림을 버리지 않는다
static void test_drop_window_ends_when_quiet() {
  TapCounter t;
  t.hit(1000), t.hit(1200);
  assert(t.hit(1400) == 3);
  assert(t.timeout(2000) == 0);
  assert(t.hit(1400 + 200) == 1);  // 2^32 ms 뒤의 +200 ms와 같은 값
}

int main() {
  test_single_and_double(); test_triple(); test_slow_taps_are_separate(); test_taps_after_triple_are_dropped();
  test_clear_ends_drop_window(); test_drop_window_ends_when_quiet();
  puts("taps OK");
}
