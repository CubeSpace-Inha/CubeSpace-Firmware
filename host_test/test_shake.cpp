#include <cassert>
#include <cstdio>
#include "shake.h"

// 시험 도구: 3.5 g · 1 g를 번갈아 넣는다. 봉우리마다 gap ms 간격, 한 번 센 뒤 같은 간격으로 쉰다
static int peakTickAt(ShakeDetect& d, int peaks, uint32_t gap, bool inAir, float peakG = 3.5f) {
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

static void test_six_peaks_in_air() {
  ShakeDetect d;
  uint32_t now = 1000;
  for (int i = 0; i < 6; i++) {
    assert(d.step(3.5f, now, true) == (i == 5));  // 6번째 봉우리 틱에서만 참
    now += 100;
    assert(!d.step(1.0f, now, true));
    now += 100;
  }
  ShakeDetect e;
  assert(peakTickAt(e, 6, 100, true) == 5);
}

static void test_on_floor_ignored() {
  ShakeDetect d;
  assert(peakTickAt(d, 6, 100, false) == -1);
}

static void test_slow_peaks_ignored() {
  ShakeDetect d;
  assert(peakTickAt(d, 6, 400, true) == -1);  // 봉우리 사이 0.8 s: 6개가 1.5 s에 안 든다
}

static void test_below_three_g_ignored() {
  ShakeDetect d;
  assert(peakTickAt(d, 8, 100, true, 2.9f) == -1);
  ShakeDetect d2;
  assert(peakTickAt(d2, 8, 100, true, 2.5f) == -1);
}

static void test_needs_release_between_peaks() {
  ShakeDetect d;
  uint32_t now = 1000;
  for (int i = 0; i < 8; i++, now += 50) assert(!d.step(3.5f, now, true));  // 내려오지 않으면 한 봉우리
}

static void test_fires_once_then_rearms() {
  ShakeDetect d;
  assert(peakTickAt(d, 6, 100, true) == 5);
  // 계속 흔들어도 바로 다시 참이 되지는 않는다(봉우리 수가 다시 6개가 돼야 한다)
  assert(!d.step(3.5f, 3000, true));
  assert(d.count() == 1);
}

// 충격 하나: 5 ms마다 3.5 · 1.0 g 셋(출렁임), 25 ms 안
static void impactAt(ShakeDetect& d, uint32_t t, bool* fired, int* countedPeaks) {
  for (int i = 0; i < 3; i++) {
    if (d.step(3.5f, t, true)) *fired = true;
    if (d.counted()) ++*countedPeaks;
    t += 5;
    if (d.step(1.0f, t, true)) *fired = true;
    t += 5;
  }
}

static void test_ringing_counts_once() {
  ShakeDetect d;
  uint32_t t = 1000;
  assert(!d.step(3.5f, t, true));
  assert(d.counted());
  t += 5;
  d.step(1.0f, t, true);
  assert(!d.counted());
  t += 5;
  d.step(3.5f, t, true);
  assert(!d.counted());
  t += 5;
  d.step(1.0f, t, true);
  t += 5;
  d.step(3.5f, t, true);
  assert(!d.counted());
  t += 5;
  d.step(1.0f, t, true);

  ShakeDetect e;
  bool fired = false;
  int counts = 0;
  for (int i = 0; i < 5; i++) impactAt(e, 1000 + 200 * i, &fired, &counts);
  assert(!fired);
  assert(counts == 5);
  assert(e.count() == 5);
}

static void test_strong_air_taps_not_shake() {
  ShakeDetect d;
  bool fired = false;
  int counts = 0;
  for (int i = 0; i < 4; i++) impactAt(d, 1000 + 250 * i, &fired, &counts);
  assert(!fired);
}

static void test_window_1500() {
  ShakeDetect d;
  assert(peakTickAt(d, 6, 140, true) == 5);  // 봉우리 간격 280 ms, 6번째가 1400 ms
  ShakeDetect d2;
  assert(peakTickAt(d2, 8, 160, true) == -1);  // 간격 320 ms
}

static void test_sliding_window() {
  ShakeDetect d;
  const uint32_t at[7] = {0, 400, 640, 880, 1120, 1520, 1760};
  for (int i = 0; i < 7; i++) {
    const bool hit = d.step(3.5f, 1000 + at[i], true);
    assert(hit == (i == 6));
    assert(!d.step(1.0f, 1000 + at[i] + 50, true));
  }
}

static void test_gap_after_fire() {
  ShakeDetect d;
  uint32_t t = 1000;
  bool hit = false;
  for (int i = 0; i < 6; i++) {
    hit = d.step(3.5f, t, true);
    if (i < 5) {
      d.step(1.0f, t + 100, true);
      t += 200;
    }
  }
  assert(hit);  // 6번째 봉우리, 시각 T = t
  d.step(1.0f, t + 20, true);
  d.step(3.5f, t + 50, true);
  assert(!d.counted());  // 80 ms 안: 출렁임
  d.step(1.0f, t + 60, true);
  d.step(3.5f, t + 80, true);
  assert(d.counted());
  assert(d.count() == 1);
}

int main() {
  test_six_peaks_in_air();
  test_on_floor_ignored();
  test_slow_peaks_ignored();
  test_below_three_g_ignored();
  test_needs_release_between_peaks();
  test_fires_once_then_rearms();
  test_ringing_counts_once();
  test_strong_air_taps_not_shake();
  test_window_1500();
  test_sliding_window();
  test_gap_after_fire();
  std::puts("shake OK");
  return 0;
}
