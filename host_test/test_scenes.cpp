#include <cassert>
#include <cstdio>
#include <cstring>
#include "scenes.h"

using cube_eyes::State;

static Scenes sc;

// 시험용 그림: 색 1개(0x112233), 장 n개, 장마다 시간 ms, 장 k는 k번째 칸만 켠다
static uint16_t build(uint8_t* b, uint8_t frames, uint16_t ms, uint8_t flags) {
  memset(b, 0, PIC_MAX);
  b[0] = 1, b[1] = flags, b[2] = 1, b[3] = frames;
  b[4] = 0x11, b[5] = 0x22, b[6] = 0x33;
  uint8_t* dur = b + 7;
  for (int i = 0; i < frames; i++) dur[2 * i] = ms & 0xFF, dur[2 * i + 1] = ms >> 8;
  uint8_t* px = dur + 2 * frames;
  for (int k = 0; k < frames; k++) px[32 * k + (k >> 1)] = (k & 1) ? 0x01 : 0x10;
  return 7 + 2 * frames + 32 * frames;
}

static void test_set_rejects() {
  uint8_t b[PIC_MAX];
  uint16_t n = build(b, 2, 100, 0);
  b[2] = 0;  // 색 0개
  assert(!sc.set(6, b, n) && !sc.has(6));
  n = build(b, 2, 100, 0);
  assert(!sc.set(7, b, n) && !sc.has(7));
  assert(!sc.set(6, b, n - 1) && !sc.has(6));
  assert(sc.set(6, b, n) && sc.has(6));
  assert(sc.clear(6) && !sc.clear(6));
  assert(sc.set(SCENE_LIVE, b, n));
  assert(sc.clear(SCENE_LIVE) && !sc.clear(SCENE_LIVE));
}

static void test_scene_for() {
  assert(sceneFor(State::Boot) == 1 && sceneFor(State::Offline) == 3 && sceneFor(State::OnSurface) == 4);
  assert(sceneFor(State::Searching) == 8 && sceneFor(State::Lifted) == 9 && sceneFor(State::Reconnecting) == 10);
  assert(sceneFor(State::TiltLeft) == 11 && sceneFor(State::TiltLeftFar) == 12);
  assert(sceneFor(State::TiltRight) == 13 && sceneFor(State::TiltRightFar) == 14);
  assert(sceneFor(State::Docking) == 22 && sceneFor(State::SleepEntry) == 22);
  assert(sceneFor(State::Failed) == 23 && sceneFor(State::SensorError) == 24);
  assert(sceneFor(State::TouchOne) == 30 && sceneFor(State::TouchTwo) == 31 && sceneFor(State::TouchThree) == 32);
  assert(sceneFor(State::Dizzy) == 25 && sceneFor(State::Landing) == 26);
  assert(sceneFor(State::AirTouch1) == 33 && sceneFor(State::AirTouch2) == 34 && sceneFor(State::AirTouch3) == 35);
  assert(sceneFor(State::Ready) == -1 && sceneFor(State::Asleep) == -1);
}

static void test_batt_scene() {
  assert(battScene(100) == 44 && battScene(80) == 43 && battScene(41) == 42);
  assert(battScene(40) == 41 && battScene(20) == 40 && battScene(0) == 40 && battScene(255) == -1);
}

static void test_scene_frame_draws_custom() {
  uint8_t b[PIC_MAX], lv[64];
  uint32_t co[64];
  uint16_t n = build(b, 2, 100, PIC_FLAG_LOOP);
  assert(sc.set(6, b, n));
  FaceOut f;
  f.state = State::Unassigned;
  f.elapsed = 50;
  assert(sceneFrame(sc, f, lv, co));
  assert(lv[0] == 255 && co[0] == 0x112233 && lv[1] == 0 && co[1] == 0);
  f.elapsed = 150;
  assert(sceneFrame(sc, f, lv, co));
  assert(lv[1] == 255 && co[1] == 0x112233 && lv[0] == 0);
  f.elapsed = 250;  // 되풀이
  assert(sceneFrame(sc, f, lv, co) && lv[0] == 255);
  f.state = State::Boot;
  assert(!sceneFrame(sc, f, lv, co));
  f.state = State::Unassigned, f.icon = true;
  assert(!sceneFrame(sc, f, lv, co));
  sc.clear(6);
}

static void test_scene_hold_last() {
  uint8_t b[PIC_MAX], lv[64];
  uint32_t co[64];
  uint16_t n = build(b, 2, 100, 0);
  assert(sc.set(23, b, n));
  FaceOut f;
  f.state = State::Failed, f.elapsed = 99999;
  assert(sceneFrame(sc, f, lv, co) && lv[1] == 255 && lv[0] == 0);
  sc.clear(23);
}

static void test_live_counts_as_icon() {
  uint8_t b[PIC_MAX], lv[64];
  uint32_t co[64];
  uint16_t n = build(b, 1, 100, 0);
  assert(!liveFrame(sc, 0, lv, co));
  assert(sc.set(SCENE_LIVE, b, n) && sc.set(6, b, n));
  assert(liveFrame(sc, 0, lv, co) && lv[0] == 255);
  sc.clear(SCENE_LIVE);
  assert(!liveFrame(sc, 0, lv, co) && sc.has(6));
  assert(sc.set(SCENE_LIVE, b, n));
  sc.clear(SCENE_ALL);
  assert(!sc.has(SCENE_LIVE) && !sc.has(6));
  PicView v;
  uint16_t m;
  assert(!sc.view(6, &v) && sc.bytes(6, &m) == nullptr);
}

int main() {
  test_set_rejects();
  test_scene_for();
  test_batt_scene();
  test_scene_frame_draws_custom();
  test_scene_hold_last();
  test_live_counts_as_icon();
  puts("scenes OK");
}
