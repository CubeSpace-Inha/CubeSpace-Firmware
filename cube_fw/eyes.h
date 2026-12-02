#pragma once
#include <math.h>
#include <stdint.h>

namespace cube_eyes {

enum class State : uint8_t {
  Boot, Offline, Searching, Reconnecting, Linked, Ready, Unassigned, OnSurface,
  Lifted, Working, Done, Failed, LowBattery, CriticalBattery, Docking,
  SleepEntry, Asleep, Waking, TouchOne, TouchTwo, TouchThree, TouchFour,
  SensorError, Updating, ChargeCheck,
  TiltLeft, TiltRight, TiltLeftFar, TiltRightFar, Count
};

enum class EyeArt : uint8_t {
  Dark, Bars, Round, Wide, Happy, Heart, HeartSmall, Sparkle,
  Blink, Wink, Sleeping, HalfLidded, Curious, Scan, Focus, Sad, Squeezed, Count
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
    case State::Searching:
      p.art = ms % 2600 < 2400 ? EyeArt::Curious : EyeArt::Blink;
      p.level = 200;
      break;
    case State::Reconnecting:
      p.art = EyeArt::Wink;
      p.mirror = (ms / 450) % 2;
      break;
    case State::Linked:
      p.art = EyeArt::Squeezed;
      p.y = ms < 340 ? -1 : 0;
      break;
    case State::OnSurface:
    case State::Ready: {
      const uint32_t phase = ms % 4200;
      p.art = phase < 3860 ? EyeArt::Round : phase < 3940 ? EyeArt::HalfLidded
            : phase < 4090 ? EyeArt::Blink : EyeArt::HalfLidded;
      break;
    }
    case State::Unassigned:
      p.art = EyeArt::Curious;
      p.mirror = (ms / 1800) % 2;
      break;
    case State::Lifted:
      p.art = EyeArt::Wide;
      p.y = -1;
      break;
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
    case State::Failed:
      p.art = EyeArt::Sad;
      p.y = 1;
      p.level = ms % 1100 < 850 ? 255 : 155;
      break;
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
    case State::SensorError:
      p.art = EyeArt::Squeezed;
      p.level = ms % 650 < 440 ? 255 : 95;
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
    case State::Updating: case State::ChargeCheck:
    case State::TouchOne: case State::TouchTwo: case State::TouchThree: case State::TouchFour:
    case State::TiltLeft: case State::TiltRight: case State::TiltLeftFar: case State::TiltRightFar:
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
      || (state >= State::TiltLeft && state <= State::TiltRightFar);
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

inline void triangle(uint8_t (&frame)[64], int start, bool left, bool narrow) {
  const uint8_t wideWidths[6] = {1, 2, 4, 4, 2, 1};
  const uint8_t narrowWidths[6] = {1, 2, 3, 3, 2, 1};
  const uint8_t* widths = narrow ? narrowWidths : wideWidths;
  for (int y = 0; y < 6; ++y) {
    for (int x = start; x < start + widths[y]; ++x) {
      frame[(y + 1) * 8 + (left ? 7 - x : x)] = 255;
    }
  }
}

inline void renderState(State state, uint32_t elapsed, int x, int y,
                        uint8_t progress, uint8_t (&frame)[64]) {
  if (!fixedShape(state)) {
    render(pose(state, elapsed, progress), x, y, frame);
    return;
  }
  for (auto& cell : frame) cell = 0;
  if (state <= State::TouchFour) {
    const int touches = static_cast<int>(state) - static_cast<int>(State::TouchOne) + 1;
    for (int row = 4 - touches; row < 4 + touches; ++row) {
      for (int col = 4 - touches; col < 4 + touches; ++col) frame[row * 8 + col] = 255;
    }
    return;
  }
  const bool left = state == State::TiltLeft || state == State::TiltLeftFar;
  const bool doubleArrow = state == State::TiltLeftFar || state == State::TiltRightFar;
  if (doubleArrow) {
    triangle(frame, 0, left, true);
    triangle(frame, 5, left, true);
  } else {
    triangle(frame, 2, left, false);
  }
}

inline uint32_t rgb(State state) {
  switch (state) {
    case State::TouchOne: return 0x55FF93;
    case State::TouchTwo: return 0x55B0FF;
    case State::TouchThree: return 0xFFAC3D;
    case State::TouchFour: return 0xFF579C;
    case State::TiltLeft: case State::TiltRight: case State::TiltLeftFar: case State::TiltRightFar:
      return 0xA8FFE7;
    case State::Linked: case State::Ready: case State::OnSurface:
    case State::Unassigned: case State::Lifted:
      return 0x48E66D;
    case State::Offline: case State::Searching:
      return 0x4589FF;
    case State::Done: return 0xFF8FB7;
    case State::Reconnecting: case State::Updating: return 0x90CDFF;
    case State::LowBattery: return 0xFF994A;
    case State::Docking: case State::SleepEntry: return 0xE1B5FF;
    case State::Failed: return 0xFF8289;
    case State::CriticalBattery: case State::SensorError: return 0xFF514D;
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
