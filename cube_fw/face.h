#pragma once
// 윗면 고르기: CubeLogic 출력 · 링크 · 다이얼 · 배터리 · 에러 · CMD_LED 도안 → 앱 아이콘 또는 눈 상태
// 아두이노 헤더 없이 PC에서 시험한다. 그리기(색 · 밝기 한도)는 display.cpp가 한다. 눈 상태 고르기는 원래 eyes.h의 select · withTilt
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
  bool onPad = false;                    // CubeOut.onPad: S1 눌림 또는 떼진 뒤 2 s(그동안 표시를 바꾸지 않는다)
  bool sleepAnim = false, docked = false;  // 잠드는 화면 중, 그것이 도크 잠인지
  bool sleepReq = false;                 // 잠 · 끄기가 정해짐: 꺼 둔다
  bool error = false;                    // CMD_ERROR
  bool iconRows = false;                 // 받은 CMD_LED 도안에 켜진 칸이 있음(8줄 모두 0이면 안 묶인 큐브)
  int8_t dial = 0;                       // 셔틀 다이얼 단계
  uint8_t touches = 0;                   // 두드림 횟수 표시(TouchSequence)
  uint32_t touchAt = 0;                  // 마지막으로 센 두드림 시각: 두드림 칸 장면은 여기서부터 돈다(같은 횟수가 이어져도)
  uint8_t batt = 0;                      // battMark 값
  uint8_t task = 0;                      // CMD_TASK: 0 없음, 1 AI 작업 실행 중, 2 완료(확인 전)
};

struct FaceOut {
  bool icon = false;                     // 앱 도안을 그린다(아니면 state의 눈)
  cube_eyes::State state = cube_eyes::State::Offline;
  uint32_t elapsed = 0;                  // 그 상태가 된 지(잠드는 화면 · 도크는 화면 시작부터)
  bool dim = false;                      // 잠드는 화면 · 도크 밝기 한도
  uint8_t batt = 0;                      // 겹칠 배터리 모서리 표시(0 없음, 1 주황, 2 빨강)
  uint8_t gauge = 0;                     // 다이얼 그림에서 채운 칸 수(eyes.h GAUGE)
  bool gaugeEdge = false;                // 방금 채운 앞끝을 밝게
  uint32_t landColor = 0;                // 놓기 그림(Landing)의 '#' 칸 색: 놓인 뒤 상태의 눈 색
  uint8_t iconLevel = 255;               // 앱 도안 밝기(작업 중 숨 쉬기 · 완료 번쩍). 눈 · 장면 그림에는 걸지 않는다
};

// 숨 쉬기 밝기를 한도를 거친 채널 값에 건다. 켜진 채널은 최소 1(숨 쉬는 동안 아이콘이 완전히 꺼지지 않게)
inline uint8_t scaleLit(uint8_t ch, uint8_t level) {
  if (ch == 0) return 0;
  const uint8_t v = (uint8_t)(((uint16_t)ch * level + 127) / 255);
  return v < 1 ? 1 : v;
}

// AI 작업 중 아이콘 숨 쉬기: BREATH_MS 주기로 255 ↔ BREATH_MIN(실행이 시작된 때 가장 밝게 시작). 완료는 TASK_FLASH_MS 동안 꺼졌다 돌아온다
constexpr uint32_t BREATH_MS = 2000, TASK_FLASH_MS = 200;
constexpr uint8_t BREATH_MIN = 64;
inline uint8_t breathLevel(uint32_t ms) {
  const float ph = 6.2831853f * (float)(ms % BREATH_MS) / (float)BREATH_MS;
  return (uint8_t)(BREATH_MIN + (255 - BREATH_MIN) * (1.0f + cosf(ph)) / 2.0f + 0.5f);
}

// IMU 오류(센서 끊김 화면): 값을 아직 못 믿거나(가속도가 1 g에서 벗어난 채 시작) 0.35 s 넘게 안 옴.
// 켜거나 깬 뒤 IMU_GRACE_MS 동안은 보지 않는다: 들어 올려 깨우면 첫 값이 흔들려 빨간 테두리가 잠깐 떴다
constexpr uint32_t IMU_GRACE_MS = 500, IMU_SILENT_MS = 350;
inline bool imuFault(uint32_t sinceBoot, bool valid, uint32_t sinceSample) {
  return sinceBoot >= IMU_GRACE_MS && (!valid || sinceSample > IMU_SILENT_MS);
}

// 배터리 모서리 표시: 30 % 이하 주황, 10 % 미만 빨강, 켜진 뒤에는 33 %가 돼야 꺼진다(받은 코드의 값)
constexpr uint8_t LOW_BATT_ON_PCT = 30, LOW_BATT_OFF_PCT = 33, LOW_BATT_RED_PCT = 10;
inline uint8_t battMark(uint8_t pct, uint8_t prev) {
  const bool low = prev ? pct < LOW_BATT_OFF_PCT : pct <= LOW_BATT_ON_PCT;
  return !low ? 0 : pct < LOW_BATT_RED_PCT ? 2 : 1;
}

// 모서리 표시에 쓰는 전압은 약 3 s 평균으로 고른다(100 ms마다 한 번). 30 % 켜짐 · 33 % 꺼짐 사이가 전압으로 6 mV쯤이라
// (잔량표 3.77 V = 30 %, 3.79 V = 40 %), 순간 값으로 보면 LED · 적외선 · 무선의 출렁임에 표시가 문턱에서 깜빡였다
struct BattSmooth {
  float v = 0;
  float step(float x) { return v = v > 0 ? v + (x - v) / 30.0f : x; }
};

// 도크 위 배터리 그림(숫자 대신 배터리 모양, 가로로 누운 모습). 몸통 둘레 0~6열 2~5줄, 꼭지 7열 3~4줄,
// 속(1~5열 3~4줄 다섯 칸)이 20 %마다 한 칸씩 왼쪽에서부터 찬다. 색은 칸 수로: 3칸 이상 초록 · 2칸 주황 · 1칸 빨강
// (시안 19: 100 · 80 · 60 % 초록, 40 % 주황, 20 % 빨강. 비어도 한 칸은 보인다). 모르면(255) 테두리만. 밝기 한도는 display가 건다
constexpr uint32_t BATT_FRAME = 0xFFFFFF, BATT_GREEN = 0x00FF00, BATT_ORANGE = 0xFF8C00, BATT_RED = 0xFF0000;
constexpr uint8_t BATT_FRAME_LEVEL = 90;  // 테두리는 속보다 어둡게
// 잔량 20 %마다 한 칸, 1~5칸(모르면 255는 0)
inline int battCols(uint8_t pct) {
  if (pct == 255) return 0;
  const int cols = (pct + 19) / 20;
  return cols < 1 ? 1 : cols > 5 ? 5 : cols;
}
inline void battIcon(uint8_t pct, uint8_t (&level)[64], uint32_t (&color)[64]) {
  for (int i = 0; i < 64; i++) level[i] = 0, color[i] = 0;
  auto px = [&](int x, int y, uint32_t c, uint8_t l) { level[y * 8 + x] = l, color[y * 8 + x] = c; };
  for (int x = 0; x <= 6; x++) px(x, 2, BATT_FRAME, BATT_FRAME_LEVEL), px(x, 5, BATT_FRAME, BATT_FRAME_LEVEL);
  for (int y = 3; y <= 4; y++)
    px(0, y, BATT_FRAME, BATT_FRAME_LEVEL), px(6, y, BATT_FRAME, BATT_FRAME_LEVEL), px(7, y, BATT_FRAME, BATT_FRAME_LEVEL);
  if (pct == 255) return;
  const int cols = battCols(pct);
  const uint32_t c = cols >= 3 ? BATT_GREEN : cols == 2 ? BATT_ORANGE : BATT_RED;
  for (int k = 0; k < cols; k++) px(1 + k, 3, c, 255), px(1 + k, 4, c, 255);
}

// 한 번 두드림에 배터리 그림을 2 s 보일 때(기본 표정에서 한 번 건드리면 배터리 잔량): 눈을 보이는 평소 상태.
// 패드가 준 도안을 보이는 큐브(인식 + 패드 위 + 도안)는 한 번 두드림이 PC로 가는 입력(AI 물음에 예)이라 보이지 않는다.
// 잠드는 화면 · 잠 요청 중(sleeping)도 아니다: 도크 위는 건드림으로 따로 보인다(wake.h DockTouch)
inline bool tapShowsBatt(bool recognised, bool onPad, bool iconRows, bool sleeping) {
  return !sleeping && !(recognised && onPad && iconRows);
}

// 눈은 받은 그림(2~4줄)보다 한 칸 아래에 그린다. eyes.h는 고치지 않고 y만 더한다
// 고정 모양(두드림 사각형 · 다이얼 그림 · 블루투스 기호 · 센서 끊김)은 renderState가 x · y를 쓰지 않아 그대로다. 아래 끝을 넘으면 render가 잘리지 않게 멈춘다
constexpr int EYE_DOWN = 1;

// 표정과 그 표정을 대체하는 저장 장면은 마지막 패드 보정 방향을 쓴다.
inline bool isExpression(const FaceOut& f) {
  using namespace cube_eyes;
  return !f.icon && (!fixedShape(f.state) || f.state == State::Landing || f.state == State::Dizzy ||
                     (f.state >= State::AirTouch1 && f.state <= State::AirTouch3));
}

// 눈 · 기호 한 장(칸 밝기 0~255와 색). 눈은 기울임을 따라 움직이지 않는다
inline void faceFrame(const FaceOut& f, uint8_t (&level)[64], uint32_t (&color)[64]) {
  cube_eyes::renderState(f.state, f.elapsed, 0, EYE_DOWN,
                         f.gauge | (f.gaugeEdge ? 0x80 : 0), level, color);
  if (f.state == cube_eyes::State::Landing) {
    // 눈 색이 놓인 뒤 상태(무선 없음 파랑 · 연결 초록)를 따르고, 흰 반짝임 칸은 그대로 둔다
    for (int i = 0; i < 64; i++) {
      if (level[i] && color[i] != cube_eyes::SPARKLE) color[i] = f.landColor;
    }
  }
}

class Face {
 public:
  // LINKED_MS: 인식한 순간 블루투스 기호 0.65 s + 꺼짐 0.35 s(시안 05). 나머지는 받은 draw()의 값
  static constexpr uint32_t LOST_MS = 4200, LINKED_MS = 1000, BOOT_MS = 550, WAKE_MS = 720;
  static constexpr uint32_t GAUGE_STEP_MS = 70;  // 다이얼 그림을 한 칸씩 채우는 간격(시안 11~14)
  static constexpr uint32_t SHAKE_MS = 3740, PUT_MS = 690;  // 어지러움 · 착지 그림 전체 길이(eyes.h)
  static constexpr uint32_t AIR_MS[3] = {1500, 1460, 3200};  // 공중 두드림 2 · 3 · 4단계 그림 전체 길이(eyes.h)
  static constexpr uint32_t FIND_MS = 5000;  // 깜빡이는 CMD_LED(찾기)를 상태와 상관없이 그리는 시간

  // CMD_LED를 받을 때마다: 깜빡임이면 찾기(안 묶인 큐브 · 패드 밖 큐브에서도 보이게), 깜빡임 없는 도안이면 찾기를 끝낸다
  void led(uint32_t now, bool blink) { find_ = blink; findAt_ = now; }

  // 공중에서 흔들림이 잡힌 때 · 바닥이나 패드에 놓인 때. step이 그 시간 동안 해당 그림으로 덮어쓴다
  void shake(uint32_t now) { shakeAt_ = now; shaking_ = true; }
  // 놓으면 공중 두드림 그림은 버린다: 착지 그림이 끝난 뒤 남은 부분이 되살아나지 않게
  void put(uint32_t now) { putAt_ = now; putting_ = true; airLevel_ = 0; }
  // 공중에서 이어 두드린 단계(2~4)가 정해진 때. 그 단계의 그림을 한 번 보인다
  void airTap(uint32_t now, uint8_t level) {
    if (level < 2 || level > 4) return;
    airAt_ = now, airLevel_ = level;
  }

  FaceOut step(const FaceIn& in) {
    using namespace cube_eyes;
    const uint32_t now = in.now;
    FaceOut o;
    if (in.sleepAnim && !wasAnim_) animAt_ = now;
    wasAnim_ = in.sleepAnim;
    if (in.dial != dialLv_) dialLv_ = in.dial, dialAt_ = now;  // 다이얼 장면은 두드림에 가렸다 돌아와도 이어진다
    // 끊김 · 인식된 순간. 끊김은 무선이 끊긴 것만: 패드가 인식만 푼 것(들어서 뺌 · 가장자리로 밀림, CMD_UNLINK)은
    // 무선이 붙어 있어 '다시 붙는 중' 눈을 보이지 않는다(원래 draw()는 둘을 같이 봤다)
    if (!in.radio && (hadRadio_ || (hadLink_ && !in.recognised))) { lostAt_ = now; lost_ = true; }
    if (in.recognised && !hadLink_) {
      lost_ = false;
      // 인식한 순간 표시(Linked, 시안 05 블루투스 기호)는 켜지거나 깬 뒤 처음 인식 때만. 다시 놓아 다시 인식되면 바로 아이콘
      if (!pulsedOnce_) { linkAt_ = now; pulse_ = true; pulsedOnce_ = true; }
    }
    hadLink_ = in.recognised;
    hadRadio_ = in.radio;
    if (now - lostAt_ >= LOST_MS) lost_ = false;
    if (now - linkAt_ >= LINKED_MS) pulse_ = false;
    if (find_ && now - findAt_ >= FIND_MS) find_ = false;

    if (in.task != task_) {
      if (in.task == 1) taskAt_ = now;
      else if (in.task == 2) flashAt_ = now, flash_ = true;
      if (in.task != 2) flash_ = false;  // 2를 벗어나면 어두운 구간도 바로 끝난다
      task_ = in.task;
    }
    if (flash_ && now - flashAt_ >= TASK_FLASH_MS) flash_ = false;
    if (flash_) o.iconLevel = 0;
    else if (in.task == 1) o.iconLevel = breathLevel(now - taskAt_);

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
    // 무선은 붙었는데 패드가 인식하지 않은 큐브: 바닥에 놓였으면 초록 깜빡임(시안 08), 들려 있으면 들린 눈(시안 09)
    if (st == State::Searching && !in.onPad) st = State::Lifted;
    if (shaking_ && now - shakeAt_ >= SHAKE_MS) shaking_ = false;
    if (putting_ && now - putAt_ >= PUT_MS) putting_ = false;
    if (airLevel_ && now - airAt_ >= AIR_MS[airLevel_ - 2]) airLevel_ = 0;
    // 잠 · 도킹 · 에러 · 켜짐 · 깸 화면은 흔들기 · 놓기 그림이 덮지 않는다
    const bool plain = st != State::SleepEntry && st != State::Docking && st != State::SensorError
                    && st != State::Failed && st != State::Boot && st != State::Waking;
    const bool dizzy = shaking_ && plain, landing = !dizzy && putting_ && plain;
    const bool air = !dizzy && !landing && airLevel_ && plain;
    if (landing) o.landColor = rgb(st);
    if (dizzy) st = State::Dizzy;
    else if (landing) st = State::Landing;
    else if (air) st = static_cast<State>(static_cast<int>(State::AirTouch1) + airLevel_ - 2);
    // 인식된 평소(Ready)에 도안을 그리고, 다이얼을 돌려 둔 동안은 다이얼 그림. 찾기 동안은 어느 상태든 도안.
    // 도안을 받은 큐브(창 · 프리셋이 배정됨)는 패드에서 떼도 들린 눈 대신 도안을 지킨다(빈 도안이면 들린 눈, 시안 09). 돌리는 동안은 어느 쪽이든 다이얼 그림
    o.icon = find_ || ((st == State::Ready || (st == State::Lifted && in.iconRows)) && in.dial == 0);
    if (dizzy || landing || air) o.icon = false;
    // 다이얼 그림은 다이얼 단계만 따른다.
    // 시안에 기울임 그림이 없고, 손에 든 큐브를 기울이거나 돌려도 회전으로 보이지 않게
    // 패드가 인식하지 않은 큐브(책상 위)의 다이얼은 앱이 버리므로 그리지 않는다
    if (!o.icon && in.recognised && !dizzy && !landing && !air) st = withTilt(st, in.dial);
    gauge(in.dial, now, o);
    if (st != prev_) { prev_ = st; stateAt_ = now; }
    o.state = st;
    o.elapsed = (st == State::SleepEntry || st == State::Docking) ? now - animAt_
              : st == State::Dizzy ? now - shakeAt_ : st == State::Landing ? now - putAt_
              : (st >= State::AirTouch1 && st <= State::AirTouch3) ? now - airAt_
              : (st >= State::TouchOne && st <= State::TouchFour) ? now - in.touchAt
              : (st >= State::TiltLeft && st <= State::TiltRightFar) ? now - dialAt_ : now - stateAt_;
    o.dim = st == State::SleepEntry || st == State::Docking;
    o.batt = o.dim ? 0 : in.batt;
    return o;
  }

 private:
  // 다이얼 그림: 단계에 닿을 때까지 GAUGE_STEP_MS마다 한 칸씩 채우고, 단계가 줄면 바로 그 칸 수로, 방향이 바뀌거나 0이면 비운다
  void gauge(int8_t dial, uint32_t now, FaceOut& o) {
    const int8_t dir = dial > 0 ? 1 : dial < 0 ? -1 : 0;
    const uint8_t target = (dial < 0 ? -dial : dial) * cube_eyes::GAUGE_STEPS;
    if (dir != gaugeDir_) gaugeDir_ = dir, gaugeStep_ = 0;
    if (gaugeStep_ > target) gaugeStep_ = target;
    if (gaugeStep_ < target && (gaugeStep_ == 0 || now - gaugeAt_ >= GAUGE_STEP_MS)) gaugeStep_++, gaugeAt_ = now;
    o.gauge = gaugeStep_;
    o.gaugeEdge = gaugeStep_ && now - gaugeAt_ < GAUGE_STEP_MS;
  }

  bool hadLink_ = false, hadRadio_ = false, lost_ = false, pulse_ = false, pulsedOnce_ = false, wasAnim_ = false, find_ = false, shaking_ = false, putting_ = false;
  uint8_t task_ = 0;  // 직전 task
  bool flash_ = false;
  uint32_t taskAt_ = 0, flashAt_ = 0;  // task가 1이 된 때 · 2가 된 때
  uint8_t airLevel_ = 0;  // 보이는 공중 두드림 단계(0 없음)
  int8_t gaugeDir_ = 0, dialLv_ = 0;
  uint8_t gaugeStep_ = 0;
  uint32_t gaugeAt_ = 0;
  uint32_t lostAt_ = 0, linkAt_ = 0, animAt_ = 0, stateAt_ = 0, findAt_ = 0, shakeAt_ = 0, putAt_ = 0, airAt_ = 0, dialAt_ = 0;
  cube_eyes::State prev_ = cube_eyes::State::Count;
};
