#include <cassert>
#include <cstdio>
#include "wake.h"

// 타이머로 깸(15분, 잠든 전류를 재기 전까지): 하한 아래면 끔, IMU 알림 핀이 HIGH면(움직임) 평소처럼 켬, 아니면 같은 종류로 곧바로 다시 잠.
// 도크 위(DOCK_N LOW, S1 안 눌림)는 다 된 셀이 충전 중이라 하한 아래로 읽혀도 끄지 않고 다시 잔다(재검토 판정)
static void test_timer_wake() {
  uint8_t n = 0;  // 도크 위 하한 아래 점검이 잇달은 수(RTC 메모리)
  assert(timerWake(3650, false, SLEEP_IDLE, false, n) == TimerWake::PowerOff);
  assert(timerWake(3650, true, SLEEP_DOCK, false, n) == TimerWake::PowerOff);  // 끄기가 움직임보다 먼저
  assert(timerWake(0, false, SLEEP_IDLE, false, n) == TimerWake::PowerOff);    // 분압이 끊겨 0이어도 켜 두지 않는다
  assert(timerWake(3700, false, SLEEP_IDLE, false, n) == TimerWake::Resleep);
  assert(timerWake(4100, false, SLEEP_DOCK, false, n) == TimerWake::Resleep);
  assert(timerWake(5000, false, SLEEP_DOCK, false, n) == TimerWake::Resleep);  // USB
  assert(timerWake(4000, true, SLEEP_IDLE, false, n) == TimerWake::Boot);
  assert(timerWake(4000, false, 0, false, n) == TimerWake::Boot);  // 잠든 종류를 모르면 평소처럼
  assert(timerWake(3300, false, SLEEP_DOCK, true, n) == TimerWake::Resleep);  // 도크 위 충전 중
  assert(timerWake(3300, false, SLEEP_IDLE, true, n) == TimerWake::Resleep);
  assert(timerWake(3300, true, SLEEP_DOCK, true, n) == TimerWake::Boot);
  assert(TIMER_WAKE_S == 900);
}

// ext0(DOCK_N) 깨움: 도크 잠은 HIGH(들어 올림), 유휴 잠은 LOW(도크에 올림). 핀이 이미 그 값이면 걸지 않는다(곧바로 깨는 되풀이 막기)
static void test_dock_wake_level() {
  assert(dockWakeLevel(SLEEP_DOCK, false) == 1);
  assert(dockWakeLevel(SLEEP_DOCK, true) == -1);
  assert(dockWakeLevel(SLEEP_IDLE, true) == 0);
  assert(dockWakeLevel(SLEEP_IDLE, false) == -1);
}

// 켜기 하한 3.70 V(하드웨어 문서 01-큐브 5절 V_BOOT_MIN): 배터리로 켜졌는데 아래면 끈다. 도크 위는 충전 중이라 켠다
static void test_boot_floor() {
  assert(bootTooLow(3690, false));
  assert(bootTooLow(0, false));
  assert(!bootTooLow(3700, false));
  assert(!bootTooLow(3690, true));
  assert(!bootTooLow(5000, false));  // USB
  assert(V_BOOT_MIN_MV == 3700);
}

// 잠이 잇달아 5번 실패하면 끈다. 요청이 풀리면 처음부터 센다
static void test_sleep_tries() {
  SleepTries t;
  for (int i = 0; i < 4; i++) assert(!t.failed());
  assert(t.failed());
  t.reset();
  for (int i = 0; i < 4; i++) assert(!t.failed());
  t.reset();
  assert(!t.failed());
}

// 도크 위인데 충전이 안 됨(접점 불량 · 충전기 고장): 하한 아래 점검이 8번 잇달면(900 s면 2시간) 끈다. 하한 이상 한 번이면 다시 센다
static void test_timer_wake_dock_not_charging() {
  uint8_t n = 0;
  for (int i = 0; i < 7; i++) assert(timerWake(3300, false, SLEEP_DOCK, true, n) == TimerWake::Resleep);
  assert(timerWake(3300, false, SLEEP_DOCK, true, n) == TimerWake::PowerOff);
  n = 0;
  for (int i = 0; i < 5; i++) assert(timerWake(3300, false, SLEEP_DOCK, true, n) == TimerWake::Resleep);
  assert(timerWake(3800, false, SLEEP_DOCK, true, n) == TimerWake::Resleep && n == 0);  // 충전돼 올라옴
  for (int i = 0; i < 7; i++) assert(timerWake(3300, false, SLEEP_DOCK, true, n) == TimerWake::Resleep);
  assert(timerWake(3300, false, SLEEP_DOCK, true, n) == TimerWake::PowerOff);
  assert(DOCK_LOW_OFF == 8);
}

// D1: 도크 잠에서 깼는데 아직 도크 위면 — 건드려 깼으면(타이머가 아닌 깸: IMU 움직임, 또는 접점이 흔들려 도크 핀으로 깸)
// 배터리 그림 3 s 뒤 다시 잠, 15분 타이머 점검이면 어둡게 바로 다시 잠. 도크를 떠났거나 다른 잠(유휴)에서 깼으면 평소처럼 켠다
static void test_dock_wake() {
  assert(dockWake(SLEEP_DOCK, false, true) == DockWake::ShowBatt);  // 건드림(IMU와 도크 핀이 겹치면 ESP-IDF는 도크 핀으로 알린다)
  assert(dockWake(SLEEP_DOCK, true, true) == DockWake::Resleep);    // 15분 점검(타이머)은 어둡게
  assert(dockWake(SLEEP_DOCK, false, false) == DockWake::Boot);     // 들어 올려 깸
  assert(dockWake(SLEEP_IDLE, false, true) == DockWake::Boot);      // 유휴 잠 중 도크에 올림: 평소 도크 흐름(EV_DOCK)
  assert(dockWake(0, false, true) == DockWake::Boot);               // 전원 켬 · 리셋
}

// 도크 위에서 깨어 있는 채 잠들기를 기다리는 동안: 가만하다가 움직인 틱에만 true
static void test_dock_touch() {
  DockTouch t;
  assert(!t.step(true, true));   // 올려놓는 움직임이 이어지는 중
  assert(!t.step(true, false));  // 가만해짐
  assert(t.step(true, true));    // 건드림
  assert(!t.step(true, true));   // 같은 건드림은 한 번만
  assert(!t.step(true, false));
  assert(!t.step(false, true));  // 기다리는 중이 아니면(그림을 보이는 중 · 도크를 떠남) 아님
  assert(!t.step(true, true));   // 그 뒤에도 먼저 가만해져야 한다
}

// D2: SW2 4 s 눌러 끄기. ms마다 원값(LOW = 눌림)을 넣는다(1001번 = 첫 샘플부터 1 s가 지남)
struct Btn {
  PowerButton B;
  uint32_t now = 500;
  int fires = 0;
  void run(uint32_t ms, bool pressed) {
    for (uint32_t i = 0; i < ms; i++) fires += B.step(now++, pressed);
  }
};

static void test_power_button() {
  { Btn b; b.run(20000, true); assert(b.fires == 0); }  // 켤 때부터 LOW로 붙음: 걸리지 않는다
  { Btn b; b.run(6000, true); b.run(500, false); assert(b.fires == 0); }  // 켤 때 누른 손 6 s
  { Btn b; b.run(1001, false); b.run(4040, true); assert(b.fires == 1); b.run(10000, true); assert(b.fires == 1); }  // 한 번만
  { Btn b; b.run(1001, false); b.run(3900, true); b.run(1000, false); assert(b.fires == 0); }  // 3.9 s는 아무 일 없음
  { Btn b; b.run(900, false); b.run(5000, true); assert(b.fires == 0); }  // 떼져 있던 것이 1 s가 안 됨
  { Btn b; b.run(6000, true); b.run(1001, false); b.run(4040, true); assert(b.fires == 1); }  // 켤 때 누른 뒤 떼고 1 s, 다시 4 s
  {  // 떨림: 누르기 시작 20 ms 떨림, 누르는 동안 3 ms 떨림. 안정된 LOW부터 4 s
    Btn b;
    b.run(1001, false);
    for (int i = 0; i < 10; i++) b.run(1, true), b.run(1, false);
    b.run(2000, true); b.run(3, false); b.run(1960, true);
    assert(b.fires == 0);
    b.run(60, true);
    assert(b.fires == 1);
    Btn c;  // 짧은 떨림(30 ms 안)만 되풀이: 아무 일 없음
    c.run(1001, false);
    for (int i = 0; i < 500; i++) c.run(20, true), c.run(5, false);
    assert(c.fires == 0);
  }
}

// 움직임으로 깨우기 설정(QMI8658A 데이터시트 Rev A 표 10 · 15 · 22 · 39). 도크 위는 손끝으로 건드리는 짧은 충격을 잡아야 해서
// 저전력 128 Hz(대역 35.2 Hz, 55 µA) · 낮은 문턱, 유휴는 집어 드는 큰 움직임이면 되므로 저전력 21 Hz(대역 5.8 Hz, 42 µA) · 50 mg 그대로.
// 켠 직후 무시하는 시간은 둘 다 약 0.2 s
static void test_wom_settings() {
  const WomCfg d = womFor(SLEEP_DOCK), i = womFor(SLEEP_IDLE);
  assert(d.ctrl2 == 0x2C && i.ctrl2 == 0x2D);       // ±8 g, aODR 1100(128 Hz) · 1101(21 Hz)
  assert(d.thresholdMg == 30 && i.thresholdMg == 50);
  assert(d.blankSamples == 26 && i.blankSamples == 4);
  assert(d.blankSamples <= 63 && d.thresholdMg != 0);  // CAL1_H[5:0], 0은 끄기
}

int main() {
  test_wom_settings();
  test_timer_wake(); test_dock_wake(); test_dock_touch(); test_power_button(); test_timer_wake_dock_not_charging(); test_dock_wake_level(); test_boot_floor(); test_sleep_tries();
  std::puts("wake OK");
  return 0;
}
