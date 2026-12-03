#include <cassert>
#include <cstdio>
#include "shake.h"

// 시험 도구: 2.5 g · 1 g를 번갈아 넣는다. 봉우리마다 gap ms 간격, 한 번 센 뒤 같은 간격으로 쉰다
static int peakTickAt(ShakeDetect& d, int peaks, uint32_t gap, bool inAir, float peakG = 2.5f) {
  uint32_t now = 1000;
  int hit = -1;
  for (int i = 0; i < peaks; i++) {
    if (d.step(peakG, now, inAir)) hit = i;
    now += gap;
    if (d.step(1.0f, now, inAir)) hit = i;
    now += gap;
  }
  return hit;
}

static void test_four_peaks_in_air() {
  ShakeDetect d;
  uint32_t now = 1000;
  for (int i = 0; i < 4; i++) {
    assert(!d.step(2.5f, now, true) || i == 3);  // 4번째 봉우리 틱에서만 참
    now += 100;
    assert(!d.step(1.0f, now, true));
    now += 100;
  }
  ShakeDetect e;
  assert(peakTickAt(e, 4, 100, true) == 3);
}

static void test_on_floor_ignored() {
  ShakeDetect d;
  assert(peakTickAt(d, 6, 100, false) == -1);
}

static void test_slow_peaks_ignored() {
  ShakeDetect d;
  assert(peakTickAt(d, 6, 400, true) == -1);  // 봉우리 사이 0.8 s: 4개가 1.2 s에 안 든다
}

static void test_small_swing_not_a_peak() {
  ShakeDetect d;
  assert(peakTickAt(d, 8, 100, true, 1.3f) == -1);
}

static void test_needs_release_between_peaks() {
  ShakeDetect d;
  uint32_t now = 1000;
  for (int i = 0; i < 8; i++, now += 50) assert(!d.step(2.5f, now, true));  // 내려오지 않으면 한 봉우리
}

static void test_fires_once_then_rearms() {
  ShakeDetect d;
  assert(peakTickAt(d, 4, 100, true) == 3);
  // 계속 흔들어도 바로 다시 참이 되지는 않는다(봉우리 수가 다시 4개가 돼야 한다)
  uint32_t now = 3000;
  assert(!d.step(2.5f, now, true));
}

int main() {
  test_four_peaks_in_air();
  test_on_floor_ignored();
  test_slow_peaks_ignored();
  test_small_swing_not_a_peak();
  test_needs_release_between_peaks();
  test_fires_once_then_rearms();
  std::puts("shake OK");
  return 0;
}
