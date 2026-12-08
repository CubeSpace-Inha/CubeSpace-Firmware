#pragma once
// 올려 받은 LED 그림 표(장면별)와 그리기. 아두이노 헤더 없이 PC에서 시험한다
#include <stdint.h>
#include <string.h>

#include "face.h"
#include "pic.h"

class Scenes {
 public:
  // 모양 검사를 지난 그림만 복사해 넣는다. 표에 없는 장면 번호도 거짓
  bool set(uint8_t scene, const uint8_t* d, uint16_t n) {
    const int i = pic_scene_index(scene);
    PicView v;
    if (i < 0 || !pic_parse(d, n, &v)) return false;
    memcpy(buf_[i], d, n);
    len_[i] = n;
    return true;
  }
  // SCENE_ALL은 장면 0까지 모두 지운다
  bool clear(uint8_t scene) {
    if (scene == SCENE_ALL) {
      bool changed = false;
      for (auto& len : len_) {
        if (len) changed = true;
        len = 0;
      }
      return changed;
    }
    const int i = pic_scene_index(scene);
    if (i < 0 || !len_[i]) return false;
    len_[i] = 0;
    return true;
  }
  bool has(uint8_t scene) const {
    const int i = pic_scene_index(scene);
    return i >= 0 && len_[i] != 0;
  }
  bool view(uint8_t scene, PicView* out) const {
    const int i = pic_scene_index(scene);
    return i >= 0 && len_[i] != 0 && pic_parse(buf_[i], len_[i], out);
  }
  const uint8_t* bytes(uint8_t scene, uint16_t* n) const {
    const int i = pic_scene_index(scene);
    if (i < 0 || len_[i] == 0) return nullptr;
    *n = len_[i];
    return buf_[i];
  }

 private:
  uint8_t buf_[PIC_SCENES][PIC_MAX];
  uint16_t len_[PIC_SCENES] = {};
};

// 눈 상태에 맞는 장면 번호, 없으면 -1
inline int sceneFor(cube_eyes::State st) {
  using cube_eyes::State;
  switch (st) {
    case State::Boot: return SCENE_BOOT;
    case State::Waking: return SCENE_WAKING;
    case State::Offline: return SCENE_OFFLINE_AIR;
    case State::OnSurface: return SCENE_OFFLINE_DOWN;
    case State::Linked: return SCENE_LINKED;
    case State::Unassigned: return SCENE_UNASSIGNED;
    case State::Searching: return SCENE_SEARCHING;
    case State::Lifted: return SCENE_LIFTED;
    case State::Reconnecting: return SCENE_LOST;
    case State::TiltLeft: return SCENE_DIAL_L1;
    case State::TiltLeftFar: return SCENE_DIAL_L2;
    case State::TiltRight: return SCENE_DIAL_R1;
    case State::TiltRightFar: return SCENE_DIAL_R2;
    case State::SleepEntry:
    case State::Docking: return SCENE_SLEEP;
    case State::Failed: return SCENE_ERROR;
    case State::SensorError: return SCENE_SENSOR;
    case State::Dizzy: return SCENE_SHAKE;
    case State::Landing: return SCENE_PUT;
    case State::TouchOne: return SCENE_TOUCH1;
    case State::TouchTwo: return SCENE_TOUCH2;
    case State::TouchThree: return SCENE_TOUCH3;
    case State::AirTouch1: return SCENE_AIR1;
    case State::AirTouch2: return SCENE_AIR2;
    case State::AirTouch3: return SCENE_AIR3;
    default: return -1;
  }
}

// 배터리 그림 장면(1~5칸), 잔량을 모르면(255) -1
inline int battScene(uint8_t pct) { return pct == 255 ? -1 : SCENE_BATT1 + battCols(pct) - 1; }

// 켜진 칸은 밝기 255와 색표 색, 꺼진 칸(색 번호 0)은 0
inline void drawPic(const PicView& v, uint32_t elapsed, uint8_t (&level)[64], uint32_t (&color)[64]) {
  const uint8_t fr = pic_frame_at(v, elapsed);
  for (uint8_t c = 0; c < 64; c++) {
    const uint8_t k = pic_pixel(v, fr, c);
    level[c] = k ? 255 : 0;
    color[c] = k ? pic_color(v, k) : 0;
  }
}

// 앱 도안을 안 그리는 때만 올려 받은 그림으로 눈을 대신한다
inline bool sceneFrame(const Scenes& sc, const FaceOut& f, uint8_t (&level)[64], uint32_t (&color)[64]) {
  if (f.icon) return false;
  const int s = sceneFor(f.state);
  PicView v;
  if (s < 0 || !sc.view((uint8_t)s, &v)) return false;
  drawPic(v, f.elapsed, level, color);
  return true;
}

inline bool liveFrame(const Scenes& sc, uint32_t elapsed, uint8_t (&level)[64], uint32_t (&color)[64]) {
  PicView v;
  if (!sc.view(SCENE_LIVE, &v)) return false;
  drawPic(v, elapsed, level, color);
  return true;
}
