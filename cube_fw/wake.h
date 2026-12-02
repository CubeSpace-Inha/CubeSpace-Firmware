#pragma once
// 깊은 잠 깨우기 · 켜기 하한 · 잠 실패 판단(감사 C1 · X9 · I3). 아두이노 헤더 없이 PC에서 시험한다. 쓰는 곳은 sleep.cpp · cube_fw.ino
#include <stdint.h>

enum : uint8_t { SLEEP_IDLE = 1, SLEEP_DOCK = 2 };  // CubeOut.sleepReq 값과 같다

// 깊은 잠 동안 이만큼마다 타이머로 깨 배터리만 본다: IMU 알림이 안 와도 셀이 보호 차단(2.5 V 아래면 폐기)까지 닳지 않게
// 잠든 전류(8x8 대기 전류 포함)를 재기 전이라 15분(재검토 판정). 재고 나서 늘린다
#ifdef CS_SLEEP_TEST
constexpr uint32_t TIMER_WAKE_S = 20;  // 잠-깸 시험에서 타이머 길을 실물로 보려고 짧게
#else
constexpr uint32_t TIMER_WAKE_S = 900;
#endif
// 켜기 하한(docs/01-하드웨어/01-큐브.md 5절 V_BOOT_MIN, LED 끈 가벼운 부하). 잠든 큐브도 가벼운 부하라 타이머 점검도 이 값을 쓴다
constexpr uint16_t V_BOOT_MIN_MV = 3700;
// 도크 위인데 하한 아래로 읽힌 타이머 점검이 이만큼 잇달면(900 s면 2시간) 충전이 안 되는 것으로 보고 끈다(접점 불량 · 충전기 고장)
constexpr uint8_t DOCK_LOW_OFF = 8;
// 잠이 이만큼 잇달아 실패하면 전원을 끈다(EV_SLEEP 뒤 깨어 있는 채 어둡게 남아 닳지 않게)
constexpr uint8_t SLEEP_FAIL_OFF = 5;

// 움직임으로 깨우기(QMI8658 WoM) 설정. 문턱은 이어진 두 샘플의 차(기울기, 1 mg 단위)다(QMI8658A Datasheet Rev A 표 39).
// 저전력 21 Hz는 대역이 5.8 Hz라(표 10) 손끝으로 건드리는 짧은 충격이 걸러져 도크 위에서 건드려도 깨지 않았다(사용자 12/02).
// 도크 잠은 저전력 128 Hz(대역 35.2 Hz, 55 µA: 21 Hz의 42 µA보다 13 µA 더, 표 15)와 낮은 문턱을 쓴다. 충전 중이라 헛깸의 값은 작다.
// 유휴 잠은 집어 드는 큰 움직임이면 되고 느린 들기는 21 Hz의 샘플 차가 더 커서 그대로 둔다. 문턱 · 128 Hz는 실물로 맞춘다 [실측 필요]
struct WomCfg {
  uint8_t ctrl2;         // CTRL2: ±8 g + aODR(1100 = 저전력 128 Hz, 1101 = 저전력 21 Hz, 표 22)
  uint8_t thresholdMg;   // CAL1_L
  uint8_t blankSamples;  // CAL1_H[5:0]: 켠 직후 무시할 샘플 수(둘 다 약 0.2 s)
};
inline WomCfg womFor(uint8_t kind) { return kind == SLEEP_DOCK ? WomCfg{0x2C, 30, 26} : WomCfg{0x2D, 50, 4}; }

enum class TimerWake : uint8_t { Resleep, PowerOff, Boot };

// 타이머로 깸: 하한 아래면 끔(mv 0 = 분압 끊김도). 다만 도크 위(DOCK_N LOW, S1 안 눌림)면 충전 중인 다 된 셀이 낮게 읽히므로
// DOCK_LOW_OFF번 잇달 때까지는 끄지 않는다. dockLow는 그 잇단 수(RTC 메모리, 하한 이상 · 평소 켜짐이면 0).
// IMU 알림 핀이 HIGH면 움직인 것이라 평소처럼 켬, 아니면 같은 종류로 곧바로 다시 잠
inline TimerWake timerWake(uint16_t mv, bool imuHigh, uint8_t kind, bool docked, uint8_t& dockLow) {
  const bool low = mv < V_BOOT_MIN_MV;
  dockLow = low && docked ? dockLow + 1 : 0;
  if (low && (!docked || dockLow >= DOCK_LOW_OFF)) return TimerWake::PowerOff;
  if (imuHigh || !kind) return TimerWake::Boot;
  return TimerWake::Resleep;
}

// ext0(GPIO5 DOCK_N, LOW = 도크 위)으로 깨울 값: 도크 잠은 HIGH(들어 올림), 유휴 잠은 LOW(도크에 올림).
// 핀이 이미 그 값이면 걸지 않는다(-1): 자자마자 깨는 되풀이 막기
inline int dockWakeLevel(uint8_t kind, bool dockPinHigh) {
  const int level = kind == SLEEP_DOCK ? 1 : 0;
  return (dockPinHigh ? 1 : 0) == level ? -1 : level;
}

// 배터리로 켜졌는데(도크 아님) 하한 아래면 아무것도 보이지 않고 끈다. USB는 4.4 V를 넘어 걸리지 않는다
inline bool bootTooLow(uint16_t mv, bool docked) { return !docked && mv < V_BOOT_MIN_MV; }

// 도크 잠에서 깨어 setup이 고른다(사용자 12/02 D1). 아직 도크 위면 건드려 깬 때(타이머가 아닌 깸)에 배터리 그림을 3 s 보이고 다시 자고,
// 15분 타이머 점검으로 깬 때는 어둡게 곧바로 다시 잔다. 건드림은 IMU 움직임만이 아니다: 포고 핀 접점이 흔들려 도크 핀이 잠깐 HIGH가 되면
// 도크 핀으로 깨고, 둘이 겹쳐도 도크 핀으로 알려진다(esp_sleep_get_wakeup_cause는 ext0을 ext1보다 먼저 본다, ESP-IDF sleep_modes.c).
// 도크를 떠났거나 다른 잠에서 깼으면 평소처럼 켠다(유휴 잠 중 도크에 올림 = EV_DOCK 흐름)
enum class DockWake : uint8_t { Boot, ShowBatt, Resleep };
inline DockWake dockWake(uint8_t sleptKind, bool byTimer, bool docked) {
  if (sleptKind != SLEEP_DOCK || !docked) return DockWake::Boot;
  return byTimer ? DockWake::Resleep : DockWake::ShowBatt;
}

// 도크 위에서 깨어 있는 채 잠들기를 기다리는 동안(waiting: 올려놓은 직후 · 배터리 그림 뒤 2 s 가만히)에도 건드리면 배터리 그림을 보인다:
// 가만하다가 움직인 틱에 true. 이게 없으면 그 몇 초의 건드림은 잠만 미루고 아무것도 보이지 않는다
struct DockTouch {
  bool still = false;
  bool step(bool waiting, bool moving) {
    const bool hit = waiting && still && moving;
    still = waiting && !moving;
    return hit;
  }
};

// SW2 4 s 눌러 끄기(팀 요구 REQ-063). SW2는 꺼진 큐브를 켜는 길이기도 해서, 켠 뒤 원값이 1 s 이어서 떼져 있어야 걸린다:
// 켤 때 누른 손 · LOW로 붙은 핀으로는 꺼지지 않게. 30 ms 확정, 안정된 LOW부터 4 s면 그 누름에 한 번 true
class PowerButton {
 public:
  static constexpr uint32_t DEBOUNCE_MS = 30, ARM_MS = 1000, HOLD_MS = 4000;
  // pressed: 원값(GPIO7 LOW). ms마다 부른다
  bool step(uint32_t now, bool pressed) {
    if (!init_) init_ = true, relSince_ = now;
    if (pressed) relSince_ = now;
    else if (now - relSince_ >= ARM_MS) armed_ = true;
    if (pressed == down_) pend_ = false;
    else if (!pend_) pend_ = true, since_ = now;
    else if (now - since_ >= DEBOUNCE_MS) {
      pend_ = false;
      down_ = pressed;
      if (down_) downAt_ = since_, fired_ = false;
    }
    if (!armed_ || !down_ || fired_ || now - downAt_ < HOLD_MS) return false;
    fired_ = true;
    return true;
  }

 private:
  bool init_ = false, armed_ = false, down_ = false, pend_ = false, fired_ = false;
  uint32_t relSince_ = 0, since_ = 0, downAt_ = 0;
};

// 잠 시도 실패 세기. 잠 요청이 풀리면 reset
struct SleepTries {
  uint8_t fails = 0;
  bool failed() { return ++fails >= SLEEP_FAIL_OFF; }  // true면 끈다
  void reset() { fails = 0; }
};
