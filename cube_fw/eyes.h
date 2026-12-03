#pragma once
#include <math.h>
#include <stdint.h>

namespace cube_eyes {

enum class State : uint8_t {
  Boot, Offline, Searching, Reconnecting, Linked, Ready, Unassigned, OnSurface,
  Lifted, Working, Done, Failed, LowBattery, CriticalBattery, Docking,
  SleepEntry, Asleep, Waking, TouchOne, TouchTwo, TouchThree, TouchFour,
  SensorError, Updating, ChargeCheck,
  TiltLeft, TiltRight, TiltLeftFar, TiltRightFar, Dizzy, Landing,
  AirTouch1, AirTouch2, AirTouch3, Count
};

enum class EyeArt : uint8_t {
  Dark, Bars, Round, Wide, Happy, Heart, HeartSmall, Sparkle,
  Blink, Wink, Sleeping, HalfLidded, Curious, Scan, Focus, Sad, Squeezed, Low, Count
};

// Each eye uses a 2x3 grid. A period is off and # is lit.
constexpr char EYE_ART[][8][9] = {
  { // Dark
    "........", "........", "........", "........",
    "........", "........", "........", "........"
  },
  { // Bars
    "........", "........", "..#..#..", "..#..#..",
    "..#..#..", "........", "........", "........"
  },
  { // Round
    "........", "........", ".##..##.", ".##..##.",
    ".##..##.", "........", "........", "........"
  },
  { // Wide
    "........", "........", ".##..##.", ".##..##.",
    ".##..##.", "........", "........", "........"
  },
  { // Happy
    "........", "........", "..#..#..", ".##..##.",
    ".#....#.", "........", "........", "........"
  },
  { // Heart
    "........", "........", ".##..##.", ".##..##.",
    "..#..#..", "........", "........", "........"
  },
  { // HeartSmall
    "........", "........", "........", ".##..##.",
    "..#..#..", "........", "........", "........"
  },
  { // Sparkle
    "........", "........", ".#....#.", "..#..#..",
    ".#....#.", "........", "........", "........"
  },
  { // Blink
    "........", "........", "........", "........",
    ".##..##.", "........", "........", "........"
  },
  { // Wink
    "........", "........", ".....##.", "..#..##.",
    ".#...##.", "........", "........", "........"
  },
  { // Sleeping
    "........", "........", "........", "........",
    ".##..##.", "........", "........", "........"
  },
  { // HalfLidded
    "........", "........", "........", ".##..##.",
    "..#..#..", "........", "........", "........"
  },
  { // Curious
    "........", "........", ".....##.", ".##..##.",
    ".##..##.", "........", "........", "........"
  },
  { // Scan
    "........", "........", ".##..##.", ".##..##.",
    ".##..##.", "........", "........", "........"
  },
  { // Focus
    "........", "........", ".##..##.", "..#..#..",
    "..#..#..", "........", "........", "........"
  },
  { // Sad
    "........", "........", "..#..#..", ".##..##.",
    ".#....#.", "........", "........", "........"
  },
  { // Squeezed
    "........", "........", ".#....#.", "..#..#..",
    ".#....#.", "........", "........", "........"
  },
  { // Low: 들려 있음(시안 03 · 09). 2x2 눈이 한 줄 낮게
    "........", "........", "........", ".##..##.",
    ".##..##.", "........", "........", "........"
  },
};
static_assert(sizeof(EYE_ART) / sizeof(EYE_ART[0]) == static_cast<int>(EyeArt::Count));

struct Pose {
  EyeArt art = EyeArt::Round;
  int8_t x = 0, y = 0;
  bool mirror = false;
  uint8_t level = 255;
};

constexpr uint32_t SLEEP_FADE_MS = 1500;
constexpr uint32_t INACTIVITY_MS = 120000;

inline Pose pose(State state, uint32_t ms, uint8_t progress = 0) {
  Pose p;
  switch (state) {
    case State::Boot:
      p.art = ms < 210 ? EyeArt::Bars : ms < 340 ? EyeArt::Round : EyeArt::Wide;
      break;
    case State::Offline:
    case State::Lifted: {
      // 들려 있음(시안 03 무선 없음 파랑 · 09 무선 연결 초록): 낮은 2x2 눈이 짧게 감겼다가 다시 뜬다
      const uint32_t phase = ms % 2410;
      p.art = phase < 2160 ? EyeArt::Low : phase < 2230 ? EyeArt::Blink : phase < 2330 ? EyeArt::Dark : EyeArt::Blink;
      if (state == State::Offline) p.level = 200;
      break;
    }
    case State::OnSurface:
    case State::Searching:
    case State::Ready: {
      // 바닥에 놓임(시안 04 무선 없음 파랑 · 08 무선 연결 초록): 2x3 눈이 천천히 깜빡인다
      const uint32_t phase = ms % 4200;
      p.art = phase < 3860 ? EyeArt::Round : phase < 3940 ? EyeArt::HalfLidded
            : phase < 4090 ? EyeArt::Blink : EyeArt::HalfLidded;
      if (state == State::OnSurface) p.level = 200;
      break;
    }
    case State::Unassigned: {
      // 창 배정 대기 · 패드 위(시안 06): 두 눈이 함께 좌우를 살핀다(가운데 · 왼쪽 · 가운데 · 오른쪽 · 가운데 · 왼쪽 · 오른쪽)
      static constexpr uint16_t END[] = {480, 1100, 1200, 1940, 2650, 2990, 3430};
      static constexpr int8_t DX[] = {0, -1, 0, 1, 0, -1, 1};
      const uint32_t phase = ms % 3430;
      int i = 0;
      while (phase >= END[i]) ++i;
      p.art = EyeArt::Round;
      p.x = DX[i];
      break;
    }
    case State::Working:
      p.art = ms % 2420 < 2020 ? EyeArt::Focus : EyeArt::Scan;
      p.mirror = (ms / 2420) % 2;
      break;
    case State::Done: {
      const uint32_t phase = ms % 1480;
      p.art = phase < 240 ? EyeArt::Sparkle : phase < 400 ? EyeArt::HeartSmall
            : phase < 1050 ? EyeArt::Heart : EyeArt::Happy;
      p.y = phase >= 400 && phase < 650 ? -1 : 0;
      break;
    }
    case State::Failed: {
      // 큰 에러(시안 23): 빨간 눈이 상하좌우와 대각선으로 짧게 흔들린다
      static constexpr uint16_t END[] = {500, 600, 680, 790, 880, 980, 1060, 1310, 1410, 1490, 1620};
      static constexpr int8_t DX[] = {0, -1, 1, 0, 0, -1, 1, 0, 1, -1, 0};
      static constexpr int8_t DY[] = {0, 0, 0, -1, 1, -1, 0, 0, 1, 0, -1};
      const uint32_t phase = ms % 1620;
      int i = 0;
      while (phase >= END[i]) ++i;
      p.art = EyeArt::Round;
      p.x = DX[i];
      p.y = DY[i];
      break;
    }
    case State::LowBattery:
      p.art = ms % 1700 < 1250 ? EyeArt::HalfLidded : EyeArt::Sleeping;
      p.y = 1;
      p.level = 190;
      break;
    case State::CriticalBattery:
      p.art = EyeArt::Sleeping;
      p.y = 1;
      p.level = ms % 650 < 330 ? 255 : 75;
      break;
    case State::Docking:
    case State::SleepEntry:
      if (ms >= SLEEP_FADE_MS) {
        p.art = EyeArt::Dark;
      } else {
        p.art = ms < 300 ? EyeArt::Round : ms < 650 ? EyeArt::HalfLidded : EyeArt::Sleeping;
        p.level = static_cast<uint8_t>(255 - 255 * ms / SLEEP_FADE_MS);
      }
      break;
    case State::Asleep:
      p.art = EyeArt::Dark;
      break;
    case State::Waking:
      p.art = ms < 115 ? EyeArt::Sleeping : ms < 225 ? EyeArt::HalfLidded
            : ms < 535 ? EyeArt::Wide : EyeArt::Happy;
      p.y = ms >= 225 && ms < 535 ? -1 : 0;
      break;
    case State::Updating:
      p.art = progress < 35 ? EyeArt::Scan : progress < 70 ? EyeArt::Wide : EyeArt::Sparkle;
      p.mirror = (ms / 260) % 2;
      break;
    case State::ChargeCheck:
      p.art = progress < 30 ? EyeArt::HalfLidded : progress < 70 ? EyeArt::Round : EyeArt::Happy;
      p.level = ms % 1300 < 1000 ? 215 : 150;
      break;
    default:
      break;
  }
  return p;
}

struct Status {
  bool fault = false, updating = false, docked = false, chargeCheck = false;
  bool asleep = false, sleepEntry = false, booting = false, waking = false;
  bool critical = false, error = false, reconnecting = false, linkedPulse = false;
  bool linked = false, radio = false, contact = false, hasApp = false;
  bool low = false;
  uint8_t touches = 0, task = 0;  // task: idle, running, done, failed
};

inline State select(const Status& s) {
  if (s.updating) return State::Updating;
  if (s.fault) return State::SensorError;
  if (s.critical) return State::CriticalBattery;
  if (s.error) return State::Failed;
  if (s.touches >= 1 && s.touches <= 4) {
    return static_cast<State>(static_cast<uint8_t>(State::TouchOne) + s.touches - 1);
  }
  if (s.docked) return s.chargeCheck ? State::ChargeCheck : State::Docking;
  if (s.sleepEntry) return State::SleepEntry;
  if (s.asleep) return State::Asleep;
  if (s.booting) return State::Boot;
  if (s.waking) return State::Waking;
  if (!s.linked && s.reconnecting) return State::Reconnecting;
  if (s.linkedPulse) return State::Linked;
  if (s.low) return State::LowBattery;
  if (!s.linked) {
    if (s.radio) return State::Searching;
    return s.contact ? State::OnSurface : State::Offline;
  }
  if (!s.contact) return State::Lifted;
  if (s.task == 3) return State::Failed;
  if (s.task == 2) return State::Done;
  if (s.task == 1) return State::Working;
  if (!s.hasApp) return State::Unassigned;
  return State::Ready;
}

inline bool followsMotion(State state) {
  switch (state) {
    case State::Docking: case State::SleepEntry: case State::Asleep:
    case State::CriticalBattery: case State::SensorError:
    case State::Linked: case State::Reconnecting: case State::Failed:
    case State::Updating: case State::ChargeCheck:
    case State::TouchOne: case State::TouchTwo: case State::TouchThree: case State::TouchFour:
    case State::TiltLeft: case State::TiltRight: case State::TiltLeftFar: case State::TiltRightFar:
    case State::Dizzy: case State::Landing:
    case State::AirTouch1: case State::AirTouch2: case State::AirTouch3:
      return false;
    default:
      return true;
  }
}

inline State withTilt(State state, int x) {
  if (!x || !followsMotion(state)) return state;
  switch (state) {
    case State::Boot: case State::Waking: case State::Linked:
    case State::Failed: case State::LowBattery:
      return state;
    default:
      return x < -1 ? State::TiltLeftFar : x < 0 ? State::TiltLeft
           : x > 1 ? State::TiltRightFar : State::TiltRight;
  }
}

inline bool fixedShape(State state) {
  return (state >= State::TouchOne && state <= State::TouchFour)
      || (state >= State::TiltLeft && state <= State::TiltRightFar)
      || state == State::Linked || state == State::Reconnecting || state == State::SensorError
      || state == State::Dizzy || state == State::Landing
      || (state >= State::AirTouch1 && state <= State::AirTouch3);
}

inline int inRange(int v, int lo, int hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

struct Bounds {
  int left = 7, top = 7, right = 0, bottom = 0;
};

inline Bounds artBounds(EyeArt art) {
  Bounds b;
  const auto& cells = EYE_ART[static_cast<int>(art)];
  for (int row = 0; row < 8; ++row) {
    for (int col = 0; col < 8; ++col) {
      if (cells[row][col] == '.') continue;
      if (col < b.left) b.left = col;
      if (col > b.right) b.right = col;
      if (row < b.top) b.top = row;
      if (row > b.bottom) b.bottom = row;
    }
  }
  return b;
}

inline void render(Pose p, int x, int y, uint8_t (&frame)[64]) {
  for (auto& cell : frame) cell = 0;
  if (p.art == EyeArt::Dark) return;
  const Bounds b = artBounds(p.art);
  const int left = p.mirror ? 7 - b.right : b.left;
  const int right = p.mirror ? 7 - b.left : b.right;
  const int dx = inRange(p.x + x, -left, 7 - right);
  const int dy = inRange(p.y + y, -b.top, 7 - b.bottom);
  const auto& cells = EYE_ART[static_cast<int>(p.art)];
  for (int row = b.top; row <= b.bottom; ++row) {
    for (int col = b.left; col <= b.right; ++col) {
      if (cells[row][col] != '#') continue;
      const int screenX = p.mirror ? 7 - col : col;
      frame[(row + dy) * 8 + screenX + dx] = p.level;
    }
  }
}

// 시안의 고정 그림 색
constexpr uint32_t SPARKLE = 0xFFFFFF;      // 눈 반짝임 · 센서 끊김 느낌표
constexpr uint32_t GAUGE_FILL = 0x88E2CA, GAUGE_EDGE = 0xF4FFFB;  // 다이얼 채움 · 방금 채운 앞끝
constexpr uint32_t ALERT_ORANGE = 0xFF8C00, ALERT_RED = 0xFF0000;  // 끊김 느낌표 · 센서 끊김 테두리

// 블루투스 기호(시안 05 인식한 순간 · 10 끊김)
constexpr char BT_ART[8][9] = {"...#....", ".#.##...", "..##.#..", "...##...", "...##...", "..##.#..", ".#.##...", "...#...."};
constexpr uint32_t LINKED_BT_MS = 650;   // 인식한 순간: 기호를 이만큼 켰다가 끈다
constexpr uint32_t LOST_BLINK_MS = 900, LOST_ON_MS = 480;     // 끊김 느낌표 깜빡임
constexpr uint32_t SENSOR_BLINK_MS = 650, SENSOR_ON_MS = 440;  // 센서 끊김 느낌표 깜빡임

// 다이얼(시안 11~14): 왼쪽은 3시에서 시작해 왼쪽 회전 방향으로, 오른쪽은 좌우를 뒤집어 9시에서 시작해 채운다.
// 한 단계 = GAUGE_STEPS칸(¼바퀴), 두 단계 = 두 배(½바퀴). 'e'는 그 단계에서 채운 앞끝
constexpr uint8_t GAUGE_STEPS = 5;
constexpr char GAUGE[2 * GAUGE_STEPS][4][9] = {
  {"........", "........", "........", "......#e"},
  {"........", "........", "......#e", ".....###"},
  {"........", "......e.", ".....###", "....####"},
  {".....e..", ".....##.", "....####", "....####"},
  {"....e#..", "....###.", "....####", "....####"},
  {"...e##..", "...####.", "....####", "....####"},
  {"..e###..", "..#####.", "...#####", "....####"},
  {"..####..", ".e#####.", "..######", "...#####"},
  {"..####..", ".######.", "e#######", "..######"},
  {"..####..", ".######.", "########", "e#######"},
};

// 눈 반짝임(시안): 두 줄 이상인 눈마다 맨 윗줄 왼쪽 칸을 흰색으로. 한 줄로 감긴 눈에는 없다
inline void sparkle(const uint8_t (&frame)[64], uint32_t (&color)[64]) {
  for (int half = 0; half < 2; ++half) {
    int first = -1, top = 8, bottom = -1;
    for (int row = 0; row < 8; ++row) {
      for (int col = half * 4; col < half * 4 + 4; ++col) {
        if (!frame[row * 8 + col]) continue;
        if (first < 0) first = row * 8 + col;
        if (row < top) top = row;
        if (row > bottom) bottom = row;
      }
    }
    if (first >= 0 && bottom > top) color[first] = SPARKLE;
  }
}

// 흔들기(어지러움) 18장과 놓기(착지) 3장. 칸 글자 '1'~'9'는 DIZZY_COLOR 색, '#'은 상태 색, 'W'는 SPARKLE
constexpr uint8_t DIZZY_FRAMES = 18;
constexpr uint16_t DIZZY_MS[DIZZY_FRAMES] = {280, 140, 140, 140, 140, 140, 160, 200, 190, 220, 120, 230, 150, 110, 170, 360, 190, 660};
constexpr uint32_t DIZZY_TOTAL_MS = 3740;
constexpr uint32_t DIZZY_COLOR[9] = {0xB37BFF, 0xECD2FF, 0x894FD5, 0x9A60E7, 0x6D39B0, 0xBC82FF, 0x46D84C, 0xA7FF4E, 0x34A149};
constexpr char DIZZY_ART[DIZZY_FRAMES][8][9] = {
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "........", "........"},
  {"........", "........", "........", ".23..45.", ".65..65.", ".45..23.", "........", "........"},
  {"........", "........", "........", ".62..55.", ".43..43.", ".55..62.", "........", "........"},
  {"........", "........", "........", ".46..53.", ".52..52.", ".53..46.", "........", "........"},
  {"........", "........", "........", ".54..32.", ".56..56.", ".32..54.", "........", "........"},
  {"........", "........", "........", ".55..26.", ".34..34.", ".26..55.", "........", "........"},
  {"........", "........", "........", ".35..64.", ".25..25.", ".64..35.", "........", "........"},
  {"........", "........", ".....11.", ".11..11.", ".11..11.", ".11.....", "........", "........"},
  {"........", "........", "........", ".....11.", ".11..11.", ".11..11.", ".11.....", "........"},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "........", "........"},
  {"........", "........", ".11.....", ".11..11.", ".11..11.", ".....11.", "........", "........"},
  {"........", "........", ".11.....", ".11.....", ".11..11.", ".....11.", ".....11.", "........"},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "........", "........"},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "...77...", "........"},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "...77...", "...88..."},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "...88...", "...77..."},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "...99...", "...99..."},
  {"........", "........", "........", ".11..11.", ".11..11.", ".11..11.", "........", "........"},
};
// 네 번째 장은 평소 둥근 눈과 같아 넣지 않는다
// 공중 두드림 그림 3개(2 · 3 · 4번째 두드림). 칸 글자는 그림마다 따로 둔 색표 번호('1'~'9', 'a'~'b')
constexpr uint8_t AIR_FRAMES[3] = {5, 5, 8};
constexpr uint16_t AIR_MS[3][8] = {{300, 90, 100, 110, 900}, {260, 90, 100, 110, 900}, {260, 180, 140, 760, 100, 560, 200, 1000}};
constexpr uint32_t AIR_COLOR[3][11] = {
  {0xFFFFFF, 0x4488FE, 0xD6CDFF, 0x7989F8, 0x758BFE, 0xA98BBE, 0x816895, 0xB394E6, 0x4E3C49, 0xE3A2B5, 0xFFB868},
  {0xFFB868, 0xD99F5D, 0xFF9F5F, 0x9B764B, 0xFF7B53, 0x5E2E2F, 0xFF5948, 0xFF393D},
  {0xFF393D, 0xE37765, 0x944870, 0xD66F9B},
};
constexpr char AIR_ART[3][8][8][9] = {
  {
    {"........", "........", "........", ".12..12.", ".22..22.", ".22..22.", "........", "........"},
    {"........", "........", "........", ".34..34.", ".55..55.", ".55..55.", "........", "........"},
    {"........", "........", "........", ".67..67.", ".88..88.", ".88..88.", "........", "........"},
    {"........", "........", "........", ".99..99.", ".aa..aa.", ".aa..aa.", "........", "........"},
    {"........", "........", "........", "........", ".bb..bb.", ".bb..bb.", "........", "........"},
  },
  {
    {"........", "........", "........", "........", ".11..11.", ".11..11.", "........", "........"},
    {"........", "........", "........", "........", ".22..22.", ".33..33.", "........", "........"},
    {"........", "........", "........", "........", ".44..44.", ".55..55.", "........", "........"},
    {"........", "........", "........", "........", ".66..66.", ".77..77.", "........", "........"},
    {"........", "........", "........", "........", "........", ".88..88.", "........", "........"},
  },
  {
    {"........", "........", "........", "........", "........", ".11..11.", "........", "........"},
    {"........", "........", "........", "........", "........", ".22..22.", "........", "........"},
    {"........", "........", "........", "........", "..33..33", "..44..44", "........", "........"},
    {"........", "........", "........", "........", "........", "..33..33", "..44..44", "........"},
    {"........", "........", "........", "........", "........", "........", "..44..44", "........"},
    {"........", "........", "........", "........", "........", "..33..33", "..44..44", "........"},
    {"........", "........", "........", "........", "........", ".33..33.", ".44..44.", "........"},
    {"........", "........", "........", "........", "........", "..33..33", "..44..44", "........"},
  },
};
constexpr uint8_t LANDING_FRAMES = 3;
constexpr uint16_t LANDING_MS[LANDING_FRAMES] = {440, 130, 120};
constexpr uint32_t LANDING_TOTAL_MS = 690;
constexpr char LANDING_ART[LANDING_FRAMES][8][9] = {
  {"........", "........", ".W#..W#.", ".##..##.", ".##..##.", "........", "........", "........"},
  {"........", "........", "........", "........", "........", "###..###", "........", "........"},
  {"........", "........", ".W#..W#.", ".##..##.", ".##..##.", ".##..##.", "........", "........"},
};

inline uint32_t rgb(State state);

// 한 장(칸 밝기 0~255와 색). progress: 다이얼(Tilt*)은 채운 칸 수 | 앞끝이면 0x80, 그 밖은 진행 값
inline void renderState(State state, uint32_t elapsed, int x, int y,
                        uint8_t progress, uint8_t (&frame)[64], uint32_t (&color)[64]) {
  const uint32_t base = rgb(state);
  for (auto& c : color) c = base;
  if (!fixedShape(state)) {
    render(pose(state, elapsed, progress), x, y, frame);
    if (state != State::Failed) sparkle(frame, color);  // 큰 에러 눈에는 반짝임이 없다(시안 23)
    return;
  }
  for (auto& cell : frame) cell = 0;
  auto put = [&](int col, int row, uint8_t level, uint32_t c) {
    frame[row * 8 + col] = level;
    color[row * 8 + col] = c;
  };
  if (state == State::Dizzy || state == State::Landing) {
    const bool dizzy = state == State::Dizzy;
    const uint8_t n = dizzy ? DIZZY_FRAMES : LANDING_FRAMES;
    uint8_t fr = 0;
    for (uint32_t t = dizzy ? DIZZY_MS[0] : LANDING_MS[0]; fr + 1 < n && elapsed >= t; ) {
      ++fr;
      t += dizzy ? DIZZY_MS[fr] : LANDING_MS[fr];
    }
    for (int row = 0; row < 8; ++row) {
      for (int col = 0; col < 8; ++col) {
        const char ch = dizzy ? DIZZY_ART[fr][row][col] : LANDING_ART[fr][row][col];
        if (ch == '.') continue;
        put(col, row, 255, ch == 'W' ? SPARKLE : ch == '#' ? base : DIZZY_COLOR[ch - '1']);
      }
    }
    return;
  }
  if (state >= State::AirTouch1 && state <= State::AirTouch3) {
    const int a = static_cast<int>(state) - static_cast<int>(State::AirTouch1);
    uint8_t fr = 0;
    for (uint32_t t = AIR_MS[a][0]; fr + 1 < AIR_FRAMES[a] && elapsed >= t; ) t += AIR_MS[a][++fr];
    for (int row = 0; row < 8; ++row) {
      for (int col = 0; col < 8; ++col) {
        const char ch = AIR_ART[a][fr][row][col];
        if (ch == '.') continue;
        put(col, row, 255, AIR_COLOR[a][ch >= 'a' ? ch - 'a' + 9 : ch - '1']);
      }
    }
    return;
  }
  if (state >= State::TouchOne && state <= State::TouchFour) {
    const int touches = static_cast<int>(state) - static_cast<int>(State::TouchOne) + 1;
    for (int row = 4 - touches; row < 4 + touches; ++row) {
      for (int col = 4 - touches; col < 4 + touches; ++col) frame[row * 8 + col] = 255;
    }
    return;
  }
  if (state >= State::TiltLeft && state <= State::TiltRightFar) {
    const int step = progress & 0x7F;
    if (!step) return;
    const bool left = state == State::TiltLeft || state == State::TiltLeftFar;
    const auto& g = GAUGE[(step > 2 * GAUGE_STEPS ? 2 * GAUGE_STEPS : step) - 1];
    for (int row = 0; row < 4; ++row) {
      for (int col = 0; col < 8; ++col) {
        if (g[row][col] == '.') continue;
        put(left ? col : 7 - col, row, 255, g[row][col] == 'e' && (progress & 0x80) ? GAUGE_EDGE : GAUGE_FILL);
      }
    }
    return;
  }
  if (state == State::SensorError) {
    // 센서 끊김(시안 24): 빨간 테두리 안의 작은 흰 느낌표가 깜빡인다
    for (int i = 0; i < 8; ++i) put(i, 0, 255, ALERT_RED), put(i, 7, 255, ALERT_RED), put(0, i, 255, ALERT_RED), put(7, i, 255, ALERT_RED);
    if (elapsed % SENSOR_BLINK_MS < SENSOR_ON_MS) {
      static constexpr int8_t MARK[] = {2, 3, 5};
      for (int row : MARK) put(3, row, 255, SPARKLE), put(4, row, 255, SPARKLE);
    }
    return;
  }
  // 인식한 순간(시안 05): 블루투스 기호를 켰다가 끈다. 끊김(시안 10): 한 칸 왼쪽의 기호 옆에서 주황 느낌표가 깜빡인다
  if (state == State::Linked && elapsed >= LINKED_BT_MS) return;
  const int dx = state == State::Reconnecting ? -1 : 0;
  for (int row = 0; row < 8; ++row) {
    for (int col = 0; col < 8; ++col) {
      if (BT_ART[row][col] == '#') put(col + dx, row, 200, base);
    }
  }
  if (state == State::Reconnecting && elapsed % LOST_BLINK_MS < LOST_ON_MS) {
    static constexpr int8_t MARK[] = {1, 2, 3, 4, 6};
    for (int row : MARK) put(6, row, 255, ALERT_ORANGE), put(7, row, 255, ALERT_ORANGE);
  }
}

inline uint32_t rgb(State state) {
  switch (state) {
    case State::TouchOne: return 0x55FF93;
    case State::TouchTwo: return 0x55B0FF;
    case State::TouchThree: return 0xFFAC3D;
    case State::TouchFour: return 0xFF579C;
    case State::TiltLeft: case State::TiltRight: case State::TiltLeftFar: case State::TiltRightFar:
      return GAUGE_FILL;
    // 시안: 초록은 무선 연결, 파랑은 무선 없음 · 블루투스 기호
    case State::Ready: case State::Searching: case State::Unassigned: case State::Lifted:
      return 0x48E66D;
    case State::Offline: case State::OnSurface: case State::Linked: case State::Reconnecting:
    case State::Landing:
      return 0x4589FF;
    case State::Dizzy: return 0xB37BFF;
    case State::AirTouch1: return 0x4488FE;
    case State::AirTouch2: return 0xFFB868;
    case State::AirTouch3: return 0xFF393D;
    case State::Done: return 0xFF8FB7;
    case State::Updating: return 0x90CDFF;
    case State::LowBattery: return 0xFF994A;
    case State::Docking: case State::SleepEntry: return 0xE1B5FF;
    case State::Failed: return 0xFF393D;
    case State::SensorError: return ALERT_RED;
    case State::CriticalBattery: return 0xFF514D;
    default: return 0xFFC395;
  }
}

inline uint8_t channel(uint32_t color, uint8_t shift, uint8_t level, uint8_t peak) {
  const uint32_t numerator = (color >> shift & 255) * uint32_t(level) * peak;
  return static_cast<uint8_t>((numerator + 32512) / 65025);
}

class TouchSequence {
 public:
  void hit(uint32_t now, uint32_t maxGap) {
    if (!count_ || now - lastHit_ >= maxGap) count_ = 1;
    else if (count_ < 4) ++count_;
    lastHit_ = now;
  }

  uint8_t count(uint32_t now) const {
    return now - lastHit_ < 760 ? count_ : 0;
  }

 private:
  uint32_t lastHit_ = 0;
  uint8_t count_ = 0;
};

class Motion {
 public:
  int8_t x = 0, y = 0;
  uint32_t lastMovement = 0;
  bool valid = false;
  uint32_t sampleMs = 0;

  void update(const float a[3], const float g[3], const float bias[3],
              float dt, uint32_t now) {
    const float magnitude = sqrtf(a[0]*a[0] + a[1]*a[1] + a[2]*a[2]);
    const bool trusted = magnitude > 0.86f && magnitude < 1.14f;
    sampleMs = now;
    if (!valid) {
      if (!trusted) return;
      for (int i = 0; i < 3; ++i) gravity_[i] = a[i] / magnitude;
      valid = true;
      lastMovement = now;
    }
    // Skip integration over stalls, e.g. when recalibrating through Serial.
    dt = fminf(dt, 0.035f);
    constexpr float radians = 0.0174532925f;
    float omega[3];
    float spin = 0.0f;
    for (int i = 0; i < 3; ++i) {
      const float speed = g[i] - bias[i];
      spin = fmaxf(spin, fabsf(speed));
      omega[i] = speed * radians;
    }
    const float gx = gravity_[0], gy = gravity_[1], gz = gravity_[2];
    gravity_[0] += dt * (gy * omega[2] - gz * omega[1]);
    gravity_[1] += dt * (gz * omega[0] - gx * omega[2]);
    gravity_[2] += dt * (gx * omega[1] - gy * omega[0]);
    const float alpha = trusted ? dt / (0.25f + dt) : 0.0f;
    if (trusted) {
      for (int i = 0; i < 3; ++i) gravity_[i] += alpha * (a[i] / magnitude - gravity_[i]);
    }
    const float norm = sqrtf(gravity_[0]*gravity_[0] + gravity_[1]*gravity_[1] + gravity_[2]*gravity_[2]);
    for (float& component : gravity_) component /= norm;
    if (spin > 12.0f || fabsf(magnitude - 1.0f) > 0.17f) lastMovement = now;

    const float yaw = -(gx*omega[0] + gy*omega[1] + gz*omega[2]);
    turn_ += dt * (yaw - turn_ / 0.28f);
    // Matrix axes use the USB connector as the top edge. Change this mapping
    // here if the board is mounted with a different orientation.
    const int8_t nextX = axis(gravity_[0] + turn_ * 1.10f, x);
    const int8_t nextY = axis(-gravity_[1], y);
    if (nextX != x || nextY != y) lastMovement = now;
    x = nextX;
    y = nextY;
  }

 private:
  static int8_t axis(float value, int8_t old) {
    const float magnitude = fabsf(value);
    const int8_t direction = value < 0 ? -1 : 1;
    const int oldMagnitude = old * direction;
    if (magnitude >= 0.52f || (oldMagnitude == 2 && magnitude >= 0.41f)) return 2 * direction;
    if (magnitude >= 0.20f || (oldMagnitude >= 1 && magnitude >= 0.13f)) return direction;
    return 0;
  }

  float gravity_[3] = {0, 0, 1};
  float turn_ = 0;
};
}  // namespace cube_eyes
