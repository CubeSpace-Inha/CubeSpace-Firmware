#pragma once
// 윗면 고르기(스펙 7.1 "표시"): CubeLogic 출력 · 링크 · 다이얼 · 배터리 · 에러 · CMD_LED 도안 → 앱 아이콘 또는 눈 상태
// 아두이노 헤더 없이 PC에서 시험한다. 그리기(색 · 밝기 한도)는 display.cpp가 한다. 눈 상태 고르기는 받은 eyes.h의 select · withTilt
#include <stdint.h>

#include "cube_logic.h"
#include "eyes.h"

// 잠드는 눈(SleepEntry · Docking)이 꺼지는 때와 CubeLogic의 잠드는 화면 길이가 같아야 한다
static_assert(cube_eyes::SLEEP_FADE_MS == CubeLogic::SLEEP_ANIM_MS, "잠드는 화면 길이");

struct FaceIn {
  uint32_t now = 0;
  bool booting = false, waking = false;  // 처음 켜짐 0.55 s · 깊은 잠에서 깬 뒤 0.72 s
  bool fault = false;                    // IMU 값이 끊김
  bool radio = false;                    // BLE 연결
  bool recognised = false;               // 패드가 인식함(CubeOut.showLinked: CMD_ACK, 끊긴 뒤 2 s 유지)
  bool onPad = false;                    // CubeOut.onPad: S1 눌림 또는 떼진 뒤 3 s(그동안 표시를 바꾸지 않는다)
  bool sleepAnim = false, docked = false;  // 잠드는 화면 중, 그것이 도크 잠인지
  bool sleepReq = false;                 // 잠 · 끄기가 정해짐: 꺼 둔다
  bool error = false;                    // CMD_ERROR
  bool iconRows = false;                 // 받은 CMD_LED 도안에 켜진 칸이 있음(8줄 모두 0이면 안 묶인 큐브)
  int8_t dial = 0;                       // 셔틀 다이얼 단계
  int8_t tiltX = 0;                      // 눈 기울임(eyes.h Motion.x)
  uint8_t touches = 0;                   // 두드림 횟수 표시(TouchSequence)
  uint8_t batt = 0;                      // battMark 값
};

struct FaceOut {
  bool icon = false;                     // 앱 도안을 그린다(아니면 state의 눈)
  cube_eyes::State state = cube_eyes::State::Offline;
  uint32_t elapsed = 0;                  // 그 상태가 된 지(잠드는 화면 · 도크는 화면 시작부터)
  bool dim = false;                      // 잠드는 화면 · 도크 밝기 한도
  uint8_t batt = 0;                      // 겹칠 배터리 모서리 표시(0 없음, 1 주황, 2 빨강)
};

// 배터리 모서리 표시: 30 % 이하 주황, 10 % 미만 빨강, 켜진 뒤에는 33 %가 돼야 꺼진다(받은 코드의 값)
constexpr uint8_t LOW_BATT_ON_PCT = 30, LOW_BATT_OFF_PCT = 33, LOW_BATT_RED_PCT = 10;
inline uint8_t battMark(uint8_t pct, uint8_t prev) {
  const bool low = prev ? pct < LOW_BATT_OFF_PCT : pct <= LOW_BATT_ON_PCT;
  return !low ? 0 : pct < LOW_BATT_RED_PCT ? 2 : 1;
}

// 모서리 표시에 쓰는 전압은 약 3 s 평균으로 고른다(100 ms마다 한 번). 30 % 켜짐 · 33 % 꺼짐 사이가 전압으로 6 mV쯤이라
// (잔량표 3.77 V = 30 %, 3.79 V = 40 %), 순간 값으로 보면 LED · 적외선 · 무선의 출렁임에 표시가 문턱에서 깜빡였다(사용자 12/02)
struct BattSmooth {
  float v = 0;
  float step(float x) { return v = v > 0 ? v + (x - v) / 30.0f : x; }
};

// 도크 위 배터리 그림(사용자 12/02: 숫자 대신 배터리 모양, 가로로 누운 모습). 몸통 둘레 0~6열 2~5줄, 꼭지 7열 3~4줄,
// 속(1~5열 3~4줄 다섯 칸)이 20 %마다 한 칸씩 왼쪽에서부터 찬다. 30 % 이상 초록 · 10 % 이상 주황 · 그 아래 빨강
// (모서리 표시와 같은 기준, 비어도 한 칸은 보인다). 모르면(255) 테두리만. 밝기 한도는 display가 건다
constexpr uint32_t BATT_FRAME = 0xFFFFFF, BATT_GREEN = 0x00FF00, BATT_ORANGE = 0xFF8C00, BATT_RED = 0xFF0000;
constexpr uint8_t BATT_FRAME_LEVEL = 90;  // 테두리는 속보다 어둡게
inline void battIcon(uint8_t pct, uint8_t (&level)[64], uint32_t (&color)[64]) {
  for (int i = 0; i < 64; i++) level[i] = 0, color[i] = 0;
  auto px = [&](int x, int y, uint32_t c, uint8_t l) { level[y * 8 + x] = l, color[y * 8 + x] = c; };
  for (int x = 0; x <= 6; x++) px(x, 2, BATT_FRAME, BATT_FRAME_LEVEL), px(x, 5, BATT_FRAME, BATT_FRAME_LEVEL);
  for (int y = 3; y <= 4; y++)
    px(0, y, BATT_FRAME, BATT_FRAME_LEVEL), px(6, y, BATT_FRAME, BATT_FRAME_LEVEL), px(7, y, BATT_FRAME, BATT_FRAME_LEVEL);
  if (pct == 255) return;
  int cols = (pct + 19) / 20;
  cols = cols < 1 ? 1 : cols > 5 ? 5 : cols;
  const uint32_t c = pct >= 30 ? BATT_GREEN : pct >= 10 ? BATT_ORANGE : BATT_RED;
  for (int k = 0; k < cols; k++) px(1 + k, 3, c, 255), px(1 + k, 4, c, 255);
}

// 한 번 두드림에 배터리 그림을 3 s 보일 때(사용자 12/02 "기본 표정에서 한번 터치하면 배터리 잔량"): 눈을 보이는 평소 상태.
// 패드가 준 도안을 보이는 큐브(인식 + 패드 위 + 도안)는 한 번 두드림이 PC로 가는 입력(AI 물음에 예)이라 보이지 않는다.
// 잠드는 화면 · 잠 요청 중(sleeping)도 아니다: 도크 위는 건드림으로 따로 보인다(wake.h DockTouch)
inline bool tapShowsBatt(bool recognised, bool onPad, bool iconRows, bool sleeping) {
  return !sleeping && !(recognised && onPad && iconRows);
}

// 눈은 받은 그림(2~4줄)보다 한 칸 아래에 그린다(사용자 12/01 "눈 한칸 내려줘"). eyes.h는 고치지 않고 y만 더한다
// 고정 모양(두드림 사각형 · 화살표)은 renderState가 x · y를 쓰지 않아 그대로다. 아래 끝을 넘으면 render가 잘리지 않게 멈춘다
constexpr int EYE_DOWN = 1;

// 눈 상태 한 장(밝기 0~255). eyeX · eyeY: 기울임을 따라 옮겨 갈 만큼(followsMotion일 때만)
inline void faceEyes(const FaceOut& f, int eyeX, int eyeY, uint8_t (&level)[64]) {
  const bool follow = cube_eyes::followsMotion(f.state);
  cube_eyes::renderState(f.state, f.elapsed, follow ? eyeX : 0, (follow ? eyeY : 0) + EYE_DOWN, 0, level);
}

class Face {
 public:
  static constexpr uint32_t LOST_MS = 4200, LINKED_MS = 720, BOOT_MS = 550, WAKE_MS = 720;  // 받은 draw()의 값
  static constexpr uint32_t FIND_MS = 5000;  // 깜빡이는 CMD_LED(찾기)를 상태와 상관없이 그리는 시간

  // CMD_LED를 받을 때마다: 깜빡임이면 찾기(안 묶인 큐브 · 패드 밖 큐브에서도 보이게), 깜빡임 없는 도안이면 찾기를 끝낸다
  void led(uint32_t now, bool blink) { find_ = blink; findAt_ = now; }

  FaceOut step(const FaceIn& in) {
    using namespace cube_eyes;
    const uint32_t now = in.now;
    FaceOut o;
    if (in.sleepAnim && !wasAnim_) animAt_ = now;
    wasAnim_ = in.sleepAnim;
    // 끊김 · 인식된 순간. 끊김은 무선이 끊긴 것만: 패드가 인식만 푼 것(들어서 뺌 · 가장자리로 밀림, CMD_UNLINK)은
    // 무선이 붙어 있어 '다시 붙는 중' 눈을 보이지 않는다(받은 draw()는 둘을 같이 봤다)
    if (!in.radio && (hadRadio_ || (hadLink_ && !in.recognised))) { lostAt_ = now; lost_ = true; }
    if (in.recognised && !hadLink_) {
      lost_ = false;
      // 눈웃음(Linked)은 켜지거나 깬 뒤 처음 인식 때만. 다시 놓아 다시 인식되면 바로 아이콘(사용자 12/01)
      if (!pulsedOnce_) { linkAt_ = now; pulse_ = true; pulsedOnce_ = true; }
    }
    hadLink_ = in.recognised;
    hadRadio_ = in.radio;
    if (now - lostAt_ >= LOST_MS) lost_ = false;
    if (now - linkAt_ >= LINKED_MS) pulse_ = false;
    if (find_ && now - findAt_ >= FIND_MS) find_ = false;

    if (in.sleepReq) {
      o.state = State::Asleep;
      return o;
    }
    Status s;
    s.booting = in.booting;
    s.waking = in.waking;
    s.fault = in.fault;
    s.error = in.error;
    s.touches = in.touches;
    s.docked = in.sleepAnim && in.docked;
    s.sleepEntry = in.sleepAnim && !in.docked;
    s.reconnecting = lost_;
    s.linkedPulse = in.recognised && pulse_;
    s.linked = in.recognised;
    s.radio = in.radio;
    s.contact = in.onPad;
    s.hasApp = in.iconRows;  // 배터리 눈(low · critical)과 작업 상태(task)는 쓰지 않는다
    State st = select(s);
    // 인식된 평소(Ready)에만 도안을 그리고, 다이얼을 돌려 둔 동안은 화살표 눈. 찾기 동안은 어느 상태든 도안
    o.icon = find_ || (st == State::Ready && in.dial == 0);
    // 돌려 둔 동안의 화살표는 다이얼 단계(PC가 넘기는 방향)다. 되돌리는 손놀림이 기울임으로 잡혀 뒤집혀 보이지 않게 단계가 먼저다
    if (!o.icon) st = withTilt(st, in.dial ? in.dial : in.tiltX);
    if (st != prev_) { prev_ = st; stateAt_ = now; }
    o.state = st;
    o.elapsed = (st == State::SleepEntry || st == State::Docking) ? now - animAt_ : now - stateAt_;
    o.dim = st == State::SleepEntry || st == State::Docking;
    o.batt = o.dim ? 0 : in.batt;
    return o;
  }

 private:
  bool hadLink_ = false, hadRadio_ = false, lost_ = false, pulse_ = false, pulsedOnce_ = false, wasAnim_ = false, find_ = false;
  uint32_t lostAt_ = 0, linkAt_ = 0, animAt_ = 0, stateAt_ = 0, findAt_ = 0;
  cube_eyes::State prev_ = cube_eyes::State::Count;
};
