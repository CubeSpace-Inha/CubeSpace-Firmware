#pragma once
#include <math.h>
#include <stdint.h>
#include "cube_pad_protocol.h"

// 논리 도안의 칸을 물리 LED 번호로 바꾼다. +1은 위에서 본 시계 방향 90도.
inline uint8_t orientedPixel(uint8_t i, uint8_t quarter) {
  const int x = i % 8, y = i / 8;
  switch (quarter & 3) {
    case 1: return 8*x + 7-y;
    case 2: return 63-i;
    case 3: return 8*(7-x) + y;
    default: return i;
  }
}

class CubeOrientation {
 public:
  uint8_t rotation() const { return quarter_; }
  uint8_t faceRotation() const { return faceQuarter_; }  // 패드가 마지막으로 확인한 표시 방향

  void forgetMotion() {
    for (auto& a : anchors_) a.valid = false;
    quiet_ = ready_ = launched_ = false;
  }

  void contact(bool onSurface, bool dock) {
    const bool active = onSurface && !dock;
    if (active != active_) forgetMotion();
    if (active && !active_) degrees_ = quarter_ * 90;  // 놓일 때 지금 보이는 방향이 정면이다(남은 각도는 버린다)
    active_ = active;
    if (dock) {
      faceQuarter_ = quarter_ = 2;
      degrees_ = 180;
    }
  }

  // 지금은 패드 보정 없이 자이로만 쓴다: 패드 위에 놓인 동안 돌린 만큼 그림을 반대로 돌린다(명세 맨 위 절)
  void turn(float rate, float dt) {
    if (!active_ || fabsf(rate) < 1 || dt <= 0) return;  // 긴 간격도 센다: 다이얼(Dial::step)과 같은 규칙이라 둘이 어긋나지 않는다
    setDegrees(degrees_ - rate * dt);
  }

  // 화면 원래 배선 기준의 수평 가속도(mg). 정지 후 첫 가속만 모은다.
  // 제동이나 회전과 겹친 운동은 다음 정지까지 방향 기준으로 쓰지 않는다.
  void imu(uint32_t now, float x, float y, float rate) {
    if (!active_) return;
    if (fabsf(rate) > 25) {
      quiet_ = ready_ = launched_ = false;
      return;
    }
    const float mag2 = x*x + y*y;
    if (mag2 < 30*30) {
      if (!quiet_) quietSince_ = now;
      quiet_ = true;
      if (now - quietSince_ >= 180) {
        ready_ = true;
        launched_ = false;
      }
      return;
    }
    if (mag2 < 60*60 && ready_) return;
    quiet_ = false;
    if (ready_) {
      ready_ = false;
      launched_ = true;
      launchMs_ = now;
      lastSample_ = now;
      sx_ = x;
      sy_ = y;
    } else if (launched_) {
      if (now - launchMs_ > 320 || x*sx_ + y*sy_ <= 0) {
        launched_ = false;
      } else if (now - launchMs_ <= 80) {
        sx_ += x;
        sy_ += y;
        lastSample_ = now;
      }
    }
  }

  bool sliding(uint32_t now) const { return active_ && launched_ && now - launchMs_ <= 320; }

  bool sendAccel(bool still, uint32_t now) const { return !still || sliding(now); }

  void sent(uint8_t seq, uint32_t now) {
    anchors_[next_] = {now, seq, active_ && launched_};
    next_ = (next_ + 1) % 8;
  }

  bool correct(const CpMotion& m, uint32_t now) {
    if (!active_ || !launched_ || now - launchMs_ > 320 || lastSample_ - launchMs_ < 10) return false;
    for (auto& a : anchors_) {
      if (!a.valid || a.seq != m.seq || (int32_t)(a.ms - launchMs_) < 0) continue;
      const uint32_t roundTrip = now - a.ms;
      if (roundTrip > 180 || m.afterMs > roundTrip || roundTrip - m.afterMs > 100) return false;
      // 프레임은 빨라도 송신 시각 + afterMs. 반대 가속이 회신 전에 관측되면 launched_가 이미 풀렸다.
      const uint32_t firstMove = a.ms + m.afterMs - m.travelMs;
      if ((int32_t)(firstMove - launchMs_) < 0) return false;
      const float pad = atan2f(m.dy, m.dx), body = atan2f(sy_, sx_);
      setDegrees((body - pad) * 57.29578f);
      faceQuarter_ = nearestQuarter(degrees_, faceQuarter_);
      launched_ = false;
      for (auto& anchor : anchors_) anchor.valid = false;
      return true;
    }
    return false;
  }

 private:
  void setDegrees(float v) {
    degrees_ = fmodf(v + 360, 360);
    quarter_ = nearestQuarter(degrees_, quarter_);
  }

  static uint8_t nearestQuarter(float degrees, uint8_t previous) {
    if (fabsf(remainderf(degrees - previous * 90, 360)) <= 52) return previous;
    return (uint8_t)lroundf(degrees / 90) & 3;
  }
  struct Anchor { uint32_t ms; uint8_t seq; bool valid; } anchors_[8] = {};
  uint8_t next_ = 0, quarter_ = 2, faceQuarter_ = 2;
  float degrees_ = 180, sx_ = 0, sy_ = 0;
  bool active_ = false, quiet_ = false, ready_ = false, launched_ = false;
  uint32_t quietSince_ = 0, launchMs_ = 0, lastSample_ = 0;
};
