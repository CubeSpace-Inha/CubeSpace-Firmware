#include <cassert>
#include <cstdio>
#include <initializer_list>
#include "cube_logic.h"

// 시험 도구: 1 ms 틱을 ms번 돌리며 사건을 모으고 마지막 출력을 남긴다
struct Rig {
  CubeLogic L;
  uint32_t now = 1000;
  CubeOut last{};
  int cnt[256] = {};
  int dialSent = 0;  // 마지막으로 나간 EV_DIAL 단계
  uint8_t log[256] = {};  // 나간 사건 차례(앞 256개)
  int nlog = 0;
  void run(uint32_t ms, CubeIn in) {
    for (uint32_t i = 0; i < ms; i++) {
      in.now = now++;
      last = L.step(in);
      for (int k = 0; k < last.nev; k++) {
        cnt[last.ev[k]]++;
        if (nlog < 256) log[nlog++] = last.ev[k];
        if (last.ev[k] == EV_DIAL) dialSent = last.dial;
      }
      in.tap1Raw = in.tap2Raw = in.tap3Raw = in.assignSeen = false;  // 두드림 · CMD_ASSIGN은 한 틱짜리 사건
    }
  }
  int n(uint8_t ev) const { return cnt[ev]; }
  int first(uint8_t ev) const {
    for (int i = 0; i < nlog; i++) if (log[i] == ev) return i;
    return -1;
  }
};

static CubeIn base() {
  CubeIn in;
  in.vbatMv = 3800;
  in.linkUp = true;
  return in;
}
static CubeIn pressed() { CubeIn in = base(); in.s1Raw = true; return in; }

static void test_place() {
  Rig r;
  r.run(29, pressed());
  assert(r.n(EV_PLACED) == 0 && !r.last.ir);
  r.run(2, pressed());
  assert(r.n(EV_PLACED) == 1 && r.last.ir && r.last.onPad);
}

static void test_lift_briefly() {
  Rig r;
  r.run(100, pressed());
  r.run(30 + 1900, base());  // 떼짐 확정 30 ms + 1900 ms(들어도 적외선은 2 s 더)
  assert(r.last.ir && r.last.onPad);
  assert(r.n(EV_REMOVED) == 1);  // 떼짐 확정 때 한 번, 적외선 꺼질 때 또 보내지 않음
  r.run(102, base());
  assert(!r.last.ir && !r.last.onPad);
  assert(r.n(EV_REMOVED) == 1);
}

static void test_repress_keeps_ir() {
  Rig r;
  r.run(100, pressed());
  CubeIn ack = pressed(); ack.ackSeen = true;
  r.run(1, ack);
  r.run(100, base());
  r.run(100, pressed());  // 2 s 안 다시 놓음: 새 ACK 없어도 책상으로 치지 않는다
  r.run(6000, pressed());
  assert(r.last.ir && r.last.onPad);
}

static void test_desk_then_sleep() {
  Rig r;
  r.run(5030, pressed());  // 눌림 확정 30 ms 뒤부터 5000 ms
  assert(r.last.ir);
  r.run(2, pressed());
  assert(!r.last.ir);  // 5001 ms 넘음
  r.run(110000, pressed());  // 인식(ACK) 없는 시간이 눌린 때부터 센다
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim);
  r.run(11000, pressed());
  assert(r.last.sleepAnim || r.last.sleepReq == 1);
  assert(r.n(EV_SLEEP) == 1 && r.n(EV_DOCK) == 0);
  r.run(2000, pressed());
  assert(r.last.sleepReq == 1 && !r.last.sleepAnim && !r.last.ir);
}

static void test_desk_moving_delays_sleep() {
  Rig r;
  r.run(5100, pressed());
  CubeIn mv = pressed(); mv.moving = true;
  r.run(200000, mv);
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim);
}

// 인식 없이 5 s가 지나 적외선을 끈 큐브(패드 가장자리)를 들지 않고 밀어 넣으면 적외선을 다시 켠다.
// 멈춘 뒤 5 s 안에 인식이 없으면 다시 끄고, 인식되면 켜 둔다. 패드가 인식을 푼 큐브(CMD_UNLINK)도 같다
static void test_desk_moving_relights_ir() {
  Rig r;
  r.run(6000, pressed());
  assert(!r.last.ir);
  CubeIn mv = pressed(); mv.moving = true;
  r.run(10, mv);
  assert(r.last.ir);
  r.run(4900, pressed());
  assert(r.last.ir);
  r.run(200, pressed());
  assert(!r.last.ir);
  r.run(10, mv);
  CubeIn ack = pressed(); ack.ackSeen = true;
  r.run(1, ack);
  r.run(6000, pressed());
  assert(r.last.ir && r.last.showLinked);

  CubeIn u = pressed(); u.unlinked = true;
  r.run(6000, u);
  assert(!r.last.ir);
  CubeIn um = u; um.moving = true;
  r.run(10, um);
  assert(r.last.ir);
}

// 표지 빛: 인식 없이 적외선을 끈 큐브도 10 s마다 끝 2 s 동안 켠다(움직임으로 못 잡은 밀어 넣기도 패드가 보고 식별하게).
// 그 빛을 보고 온 식별(CMD_IDENT)은 5 s를 다시 세게 한다: 끄라는 동안만 끄고 다시 켜 둔다. 무선이 끊겨 있으면 내지 않는다
static void test_desk_beacon() {
  Rig r;
  r.run(5030 + 7900, pressed());   // 책상으로 친 뒤 7.9 s: 꺼 둠
  assert(!r.last.ir);
  r.run(200, pressed());           // 8 s ~ 10 s: 표지 빛
  assert(r.last.ir);
  r.run(1700, pressed());
  assert(r.last.ir);
  r.run(200, pressed());           // 다음 주기: 다시 끔
  assert(!r.last.ir);
  r.run(8000, pressed());          // 두 번째 표지 빛 안에서 식별이 온다
  assert(r.last.ir);
  r.L.identFor(r.now, 200);
  r.run(100, pressed());
  assert(!r.last.ir);              // 끄라는 동안
  r.run(200, pressed());
  assert(r.last.ir);               // 다시 켬
  r.run(4500, pressed());
  assert(r.last.ir);               // 표지 2 s가 지나도 켜 둔다(식별 뒤 5 s)
  r.run(400, pressed());
  assert(!r.last.ir);              // 인식이 끝내 없으면 다시 책상
  assert(r.n(EV_SLEEP) == 0);

  Rig q;                           // 무선이 끊긴 책상 큐브는 표지 빛을 내지 않는다
  q.run(6000, pressed());
  CubeIn nl = pressed(); nl.linkUp = false;
  for (int i = 0; i < 300; i++) { q.run(100, nl); assert(!q.last.ir); }
}

static void test_idle_on_recognized_pad() {
  Rig r;
  r.run(100, pressed());
  CubeIn ack = pressed(); ack.ackSeen = true;
  r.run(1, ack);
  r.run(3 * CubeLogic::IDLE_SLEEP_MS, pressed());
  assert(!r.last.sleepAnim && !r.last.sleepReq && r.last.ir && !r.n(EV_SLEEP));

  // 들었다가 바로 다시 놓으면 앞선 시간은 유휴 시간에 포함되지 않는다.
  r.run(100, base());
  r.run(2 * CubeLogic::IDLE_SLEEP_MS, pressed());
  assert(!r.last.sleepAnim && !r.n(EV_SLEEP));

  r.run(CubeLogic::S1_DEBOUNCE_MS + CubeLogic::PAD_HOLD_MS, base());
  assert(r.last.onPad);
  r.run(CubeLogic::IDLE_SLEEP_MS - 1, base());
  assert(!r.last.onPad && !r.last.sleepAnim && !r.last.sleepReq);
  r.run(2, base());
  assert(r.last.sleepAnim && !r.n(EV_SLEEP));
  r.run(CubeLogic::SLEEP_ANIM_MS, base());
  assert(r.last.sleepReq == 1 && r.n(EV_SLEEP) == 1);
}

// 작업·조작이 잠드는 화면을 취소한다. 작업을 마치고 손을 놓은 뒤부터 다시 2분을 센다.
static void test_work_and_gestures_delay_idle_sleep() {
  Rig r;
  r.now = UINT32_MAX - 100000;  // millis가 한 바퀴 도는 동안에도 같은 기준
  CubeIn desk = pressed();  // S1은 책상 위에서도 눌린다. 패드 인식은 없다.
  r.run(100, desk);
  r.run(CubeLogic::IDLE_SLEEP_MS, desk);
  assert(r.last.sleepAnim);
  CubeIn work = desk; work.workActive = true;
  r.run(2 * CubeLogic::IDLE_SLEEP_MS, work);
  assert(!r.last.sleepAnim && !r.last.sleepReq && !r.n(EV_SLEEP));
  r.run(CubeLogic::IDLE_SLEEP_MS - 1, desk);
  assert(!r.last.sleepAnim);
  CubeIn tap = desk; tap.tap1Raw = true;
  r.run(1, tap);
  r.run(CubeLogic::IDLE_SLEEP_MS - 1, desk);
  assert(!r.last.sleepAnim && r.n(EV_TAP1) == 1);
  r.run(CubeLogic::SLEEP_ANIM_MS + 1, desk);
  assert(r.last.sleepReq == 1 && r.n(EV_SLEEP) == 1 && !r.last.ir);
}

static void test_busy_cube_dock_and_low_battery() {
  Rig dock, low;
  CubeIn busy = base(); busy.workActive = true; busy.dockPin = true;
  dock.run(2500, busy);
  assert(dock.last.sleepReq == 2 && dock.n(EV_DOCK) == 1);
  busy.dockPin = false;
  busy.vbatMv = 3500;
  low.run(11000, busy);
  assert(low.last.sleepReq == 3 && low.n(EV_LOWBATT) == 1);
}

static void test_dock_by_voltage() {
  Rig r;
  CubeIn in = pressed(); in.vbatMv = 4800;  // 도크: S1이 눌려도 놓임 아님
  r.run(499, in);
  assert(r.n(EV_DOCK) == 0);
  r.run(2, in);
  assert(r.n(EV_DOCK) == 1 && r.n(EV_PLACED) == 0 && !r.last.ir);
  assert(r.last.sleepAnim && r.last.sleepReq == 0 && r.last.docked);  // 잠드는 화면이 먼저(윗면은 Docking 눈)
  r.run(1600, in);
  assert(r.last.sleepReq == 2 && !r.last.sleepAnim);
  assert(r.n(EV_DOCK) == 1 && r.n(EV_PLACED) == 0);
}

static void test_dock_threshold() {
  Rig r;
  CubeIn in = base(); in.vbatMv = 4400;  // 초과가 아니면 도크 아님
  r.run(2000, in);
  assert(r.n(EV_DOCK) == 0 && r.last.sleepReq == 0);
}

static void test_sleep_anim_precedes_sleepreq() {
  Rig r;
  CubeIn in = base(); in.vbatMv = 4800;
  r.run(500, in);
  uint32_t animTicks = 0, reqAt = 0;
  for (uint32_t i = 0; i < 3000 && !reqAt; i++) {
    r.run(1, in);
    if (r.last.sleepAnim) { animTicks++; assert(r.last.sleepReq == 0); }
    if (r.last.sleepReq) reqAt = i;
  }
  assert(reqAt && animTicks >= CubeLogic::SLEEP_ANIM_MS - 5 && animTicks <= CubeLogic::SLEEP_ANIM_MS + 5);
}

static void test_wake_on_dock_resleeps() {
  Rig r;
  r.L.wokeDocked();
  CubeIn in = base(); in.vbatMv = 4800;
  r.run(3, in);
  assert(r.last.sleepReq == 2 && !r.last.sleepAnim);
  r.run(2000, in);
  assert(r.n(EV_DOCK) == 0 && r.n(EV_PLACED) == 0);
}

static void test_lowbatt() {
  Rig r;
  CubeIn in = base(); in.vbatMv = 3550;
  r.run(9000, in);
  assert(r.n(EV_LOWBATT) == 0);
  r.run(1200, in);
  assert(r.n(EV_LOWBATT) == 1 && r.last.sleepReq == 3);
  Rig q;
  in.vbatMv = 3650;
  q.run(15000, in);
  assert(q.n(EV_LOWBATT) == 0 && q.last.sleepReq == 0);
}

// 펌웨어를 받는 동안(otaHold)에는 유휴 · 도크 잠에 들지 않는다. 저전압 끄기만 앞선다.
static void test_ota_hold_idle() {
  Rig r;
  CubeIn in = base(); in.otaHold = true;
  for (int i = 0; i < 300; i++) {
    r.run(1000, in);
    assert(r.last.sleepReq == 0 && !r.last.sleepAnim);
  }
  assert(r.n(EV_SLEEP) == 0);
  in.otaHold = false;  // 풀리면 유휴 시간을 처음부터 다시 센다
  r.run(CubeLogic::IDLE_SLEEP_MS - 1000, in);
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim);
  r.run(CubeLogic::IDLE_SLEEP_MS, in);
  assert(r.last.sleepReq == 1 && r.n(EV_SLEEP) == 1);
}

static void test_ota_hold_dock() {
  Rig r;
  CubeIn in = base(); in.vbatMv = 4000; in.dockPin = true; in.otaHold = true;
  r.run(10000, in);
  assert(r.n(EV_DOCK) == 1 && r.last.sleepReq == 0 && !r.last.sleepAnim);
  in.otaHold = false;
  r.run(CubeLogic::SLEEP_ANIM_MS + 10, in);
  assert(r.last.sleepReq == 2);
}

// 새 이미지 첫 부팅 확정 전: 부팅부터 도크 위여도 잠들지 않고, 확정 뒤 평소 도크 잠
static void test_ota_hold_until_confirm() {
  Rig r;
  CubeIn in = base(); in.vbatMv = 4000; in.dockPin = true; in.otaHold = true;
  r.run(600, in);
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim);
  r.run(9400, in);
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim);
  in.otaHold = false;
  r.run(CubeLogic::SLEEP_ANIM_MS + 10, in);
  assert(r.last.sleepReq == 2);
}

static void test_ota_hold_lowbatt_wins() {
  Rig r;
  CubeIn in = base(); in.vbatMv = 3500; in.otaHold = true;
  r.run(12000, in);
  assert(r.n(EV_LOWBATT) == 1 && r.last.sleepReq == 3);
}

static void test_landing_shock() {
  Rig r;
  r.run(30 + 1, pressed());  // 눌림 확정
  r.run(199, pressed());
  CubeIn t = pressed(); t.tap2Raw = true;
  r.run(1, t);
  assert(r.n(EV_TAP2) == 0);
  r.run(200, pressed());
  t = pressed(); t.tap2Raw = true;
  r.run(1, t);
  assert(r.n(EV_TAP2) == 1);
  t = pressed(); t.tap3Raw = true;
  r.run(1, t);
  assert(r.n(EV_TAP3) == 1);
}

static void test_off_pad_ignored() {
  Rig r;
  CubeIn t = base(); t.tap2Raw = true; t.tap3Raw = true; t.dialLevel = 2;
  r.run(1, t);
  r.run(1, base());
  CubeIn d = base(); d.dialLevel = 2;
  r.run(50, d);
  assert(r.n(EV_TAP2) == 0 && r.n(EV_TAP3) == 0 && r.n(EV_DIAL) == 0);
}

static void test_dial_on_change_only() {
  Rig r;
  r.run(400, pressed());
  CubeIn d = pressed(); d.dialLevel = 1;
  r.run(50, d);
  assert(r.n(EV_DIAL) == 1 && r.dialSent == 1);
  d.dialLevel = -2;
  r.run(50, d);
  assert(r.n(EV_DIAL) == 2 && r.dialSent == -2);
}

static void test_dial_zero_on_release() {
  Rig r;
  r.run(400, pressed());
  CubeIn d = pressed(); d.dialLevel = 2;
  r.run(10, d);
  d.s1Raw = false;  // 돌려 둔 채 듦: 뗌을 먼저, 그다음 0을 내고 이후 단계는 막는다
  r.run(40, d);
  assert(r.n(EV_DIAL) == 2 && r.dialSent == 0 && r.n(EV_REMOVED) == 1);
  int removedAt = r.first(EV_REMOVED), zeroAt = -1;
  for (int i = 0; i < r.nlog; i++) if (r.log[i] == EV_DIAL) zeroAt = i;  // 마지막 EV_DIAL = 0
  assert(removedAt >= 0 && removedAt < zeroAt);  // PC는 뗌을 먼저 받아 고르기를 취소한다
  r.run(500, d);
  assert(r.n(EV_DIAL) == 3 && r.dialSent == 0);  // 0을 300 ms 뒤 한 번 더, 그 뒤 단계는 나가지 않는다
  r.run(3000, d);
  assert(r.n(EV_DIAL) == 3);
}

// 돌려 둔 동안 1 s마다 같은 단계를 다시 보낸다(알림 하나를 잃어도 PC가 끝없이 넘기지 않게). 0으로 오면 300 ms 뒤 한 번 더
static void test_dial_repeats_while_turned() {
  Rig r;
  r.run(400, pressed());
  CubeIn d = pressed(); d.dialLevel = 1;
  r.run(1, d);
  assert(r.n(EV_DIAL) == 1 && r.dialSent == 1);
  r.run(999, d);
  assert(r.n(EV_DIAL) == 1);
  r.run(1, d);
  assert(r.n(EV_DIAL) == 2 && r.dialSent == 1);
  r.run(3000, d);
  assert(r.n(EV_DIAL) == 5 && r.dialSent == 1);
  d.dialLevel = 0;
  r.run(1, d);
  assert(r.n(EV_DIAL) == 6 && r.dialSent == 0);
  r.run(298, d);
  assert(r.n(EV_DIAL) == 6);
  r.run(2, d);
  assert(r.n(EV_DIAL) == 7 && r.dialSent == 0);
  r.run(5000, d);
  assert(r.n(EV_DIAL) == 7);  // 0은 되풀이하지 않는다
  d.dialLevel = -1;  // 0 다시 보내기 전에 또 돌리면 0은 다시 보내지 않는다
  r.run(1, d);
  d.dialLevel = 0;
  r.run(1, d);
  d.dialLevel = 2;
  r.run(400, d);
  assert(r.n(EV_DIAL) == 10 && r.dialSent == 2);
}

// 한 번 두드림(EV_TAP1)도 두 번 · 세 번과 같은 문: 패드 위, 놓는 쿵 300 ms 뒤
static void test_single_tap() {
  Rig r;
  r.run(31, pressed());
  r.run(199, pressed());
  CubeIn t = pressed(); t.tap1Raw = true;
  r.run(1, t);
  assert(r.n(EV_TAP1) == 0);
  r.run(200, pressed());
  r.run(1, t);
  assert(r.n(EV_TAP1) == 1);
  Rig q;
  CubeIn off = base(); off.tap1Raw = true;
  q.run(1, off);
  assert(q.n(EV_TAP1) == 0);
}

// 빨리 들 때 위로 치는 충격(> 0.7 g)이 두드림으로 세어져 0.6 s 뒤 EV_TAP1(AI 모드 YES)이 나갔다.
// 두드림 사건은 S1이 눌린(확정) 동안만 보낸다: 떼는 순간 · 떼진 뒤 2 s 꼬리에는 어떤 두드림도 나가지 않는다
static void test_no_tap_at_or_after_release() {
  for (int kind = 1; kind <= 3; kind++) {
    for (uint32_t after : {0u, 1u, 100u, 600u, 1900u}) {
      Rig r;
      r.run(400, pressed());       // 놓고 쿵 300 ms가 지남
      r.run(29, base());           // 떼짐 원값, 확정 직전
      CubeIn t = base();           // 확정되는 틱부터 after ms 뒤에 두드림 사건
      r.run(1 + after, base());
      if (kind == 1) t.tap1Raw = true;
      if (kind == 2) t.tap2Raw = true;
      if (kind == 3) t.tap3Raw = true;
      r.run(1, t);
      assert(!r.last.s1 && r.last.onPad);  // 꼬리 안: 패드 위로는 친다
      assert(r.n(EV_TAP1) == 0 && r.n(EV_TAP2) == 0 && r.n(EV_TAP3) == 0);
    }
  }
  Rig q;  // 눌린 동안의 두드림은 그대로 나간다(놓은 뒤 300 ms 쿵 막기도 그대로)
  q.run(31, pressed());
  CubeIn t = pressed(); t.tap1Raw = true;
  q.run(1, t);
  assert(q.n(EV_TAP1) == 0);
  q.run(300, pressed());
  t = pressed(); t.tap1Raw = t.tap2Raw = t.tap3Raw = true;
  q.run(1, t);
  assert(q.n(EV_TAP1) == 1 && q.n(EV_TAP2) == 1 && q.n(EV_TAP3) == 1);
}

// 스케치가 세던 두드림 수를 버리는 때는 놓는 쿵 동안과 S1 확정 뗌뿐. 세게 두드릴 때 S1 원값이 1~5 ms 떨려도
// 버리지 않는다(두 번 두드림이 사라지거나 두 번째만 남아 0.6 s 뒤 한 번 = YES가 되지 않게)
static void test_tap_clear_only_on_confirmed_release() {
  Rig r;
  r.run(400, pressed());
  assert(!r.last.tapClear);
  for (int flick = 1; flick <= 5; flick++) {  // 눌린 채 원값만 1~5 ms 떨림
    for (int i = 0; i < flick; i++) { r.run(1, base()); assert(!r.last.tapClear && r.last.s1); }
    r.run(50, pressed());
    assert(!r.last.tapClear);
  }
  int clears = 0;
  for (int i = 0; i < 40; i++) {  // 정말 뗌: 확정되는 한 틱에만
    r.run(1, base());
    if (r.last.tapClear) { clears++; assert(!r.last.s1); }
  }
  assert(clears == 1);
  r.run(31, pressed());  // 다시 놓음: 놓는 쿵 동안은 버린다
  assert(r.last.tapClear && r.last.tapMute);
}

// PC가 늦게 켜짐: 무선은 붙었는데 ACK 없이 5 s → 적외선 끔. 그 뒤 CMD_ASSIGN이 오면 다시 켜고 5 s를 다시 센다
static void test_assign_restarts_desk() {
  Rig r;
  r.run(6000, pressed());
  assert(!r.last.ir);
  CubeIn as = pressed(); as.assignSeen = true;
  r.run(1, as);
  assert(r.last.ir);
  r.run(4900, pressed());
  assert(r.last.ir);
  r.run(200, pressed());
  assert(!r.last.ir);  // 그래도 ACK가 없으면 다시 끈다
  r.run(1, as);
  CubeIn a = pressed(); a.ackSeen = true;
  r.run(1, a);
  r.run(10000, pressed());
  assert(r.last.ir && r.last.showLinked);
}

// 패드 가장자리로 밀려 나가 패드가 인식을 풀면(CMD_UNLINK) 책상처럼 5 s 뒤 적외선을 끄고 120 s면 잔다
static void test_unlink_clears_recognition() {
  Rig r;
  r.run(100, pressed());
  CubeIn a = pressed(); a.ackSeen = true;
  r.run(1, a);
  CubeIn u = pressed(); u.unlinked = true;
  r.run(4900, u);
  assert(r.last.ir);
  r.run(200, u);
  assert(!r.last.ir && !r.last.showLinked);
  r.run(120000, u);
  assert(r.last.sleepReq == 1 && r.n(EV_SLEEP) == 1);
}

// 도크에서 들어 0.5 s 안에 패드에 놓음: 도크가 풀릴 때 EV_PLACED를 보낸다
static void test_dock_lift_then_place_quickly() {
  Rig r;
  CubeIn dk = base(); dk.dockPin = true;
  r.run(1000, dk);
  assert(r.n(EV_DOCK) == 1);
  r.run(300, base());
  r.run(5000, pressed());
  assert(r.n(EV_PLACED) == 1 && r.last.onPad && r.last.ir && r.last.sleepReq == 0);
}

// 스케치의 놓기 그림은 EV_PLACED가 나간 틱에 시작한다: 도크에서 0.5 s 안에 옮겨 놓으면 S1 확정 틱은 아직 도크라
// 'S1 확정 + 도크 아님'으로 보면 놓기 그림이 통째로 빠진다
static void test_place_reaction_tick_after_dock() {
  CubeLogic L;
  CubeOut o{};
  uint32_t now = 1000;
  CubeIn dk = base(); dk.dockPin = true;
  for (int i = 0; i < 1000; i++) dk.now = now++, o = L.step(dk);
  CubeIn up = base();
  for (int i = 0; i < 300; i++) up.now = now++, o = L.step(up);
  CubeIn p = pressed();
  bool wasS1 = o.s1;
  int s1Edge = 0, placedTicks = 0;
  for (int i = 0; i < 2000; i++) {
    p.now = now++;
    o = L.step(p);
    if (o.s1 && !wasS1 && !o.docked) s1Edge++;
    for (int k = 0; k < o.nev; k++)
      if (o.ev[k] == EV_PLACED) placedTicks++, assert(o.s1 && !o.docked);
    wasS1 = o.s1;
  }
  assert(s1Edge == 0 && placedTicks == 1);
}

// DOCK_N이 LOW로 붙은 큐브: 도크에는 S1이 안 눌리므로 S1이 눌린 동안은 핀을 보지 않는다
static void test_dock_pin_stuck_low_on_pad() {
  Rig r;
  CubeIn in = pressed(); in.dockPin = true;
  r.run(5000, in);
  assert(r.n(EV_PLACED) == 1 && r.n(EV_DOCK) == 0 && r.last.onPad && r.last.ir && r.last.sleepReq == 0);
  CubeIn bounce = pressed();  // 누르는 순간 핀이 흔들려도 놓임은 나간다
  Rig q;
  bounce.dockPin = true;
  q.run(40, bounce);
  bounce.dockPin = false;
  q.run(1000, bounce);
  assert(q.n(EV_PLACED) == 1 && q.last.ir);
}

// 도크 핀이 도크 밖에서도 LOW로 읽히는 큐브(풀업이 빠짐 · 핀이 붙음).
// 도크에는 S1 구멍이 있어 '핀 LOW + S1 눌림'은 있을 수 없으므로, 바닥에 놓여 그 상태가 10 s 이어지면 핀을 믿지 않는다.
// 그 뒤로는 손에 들어도(S1 뗌) 도크로 보지 않고, 핀이 HIGH로 읽히면 다시 믿는다
static void test_dock_pin_stuck_low_in_hand() {
  Rig r;
  CubeIn held = base(); held.dockPin = true;     // 손에 듦, 핀은 LOW로 붙어 있음
  CubeIn down = pressed(); down.dockPin = true;  // 바닥에 놓음
  r.run(9900, down);
  assert(!r.last.dockPinBad);
  r.run(200, down);
  assert(r.last.dockPinBad && r.n(EV_DOCK) == 0);
  r.run(5000, held);                             // 들어도 도크가 아니다: 잠 화면도 잠 요청도 없다
  assert(r.n(EV_DOCK) == 0 && r.last.sleepReq == 0 && !r.last.sleepAnim && !r.last.docked);
  r.run(10, base());                             // 핀이 HIGH로 읽힘: 다시 믿는다
  assert(!r.last.dockPinBad);
  r.run(600, held);
  assert(r.n(EV_DOCK) == 1);                     // 이제 LOW는 진짜 도크
}

// 도크에 비스듬히 걸쳐 S1이 몇 초 눌렸다가 미끄러져 제자리에 앉아도 도크로 본다(1 s면 핀을 버려 도크 잠 대신 유휴 잠)
static void test_tilted_on_dock_then_seated() {
  Rig r;
  CubeIn tilted = pressed(); tilted.dockPin = true;
  r.run(3000, tilted);
  CubeIn seated = base(); seated.dockPin = true;
  r.run(600, seated);
  assert(!r.last.dockPinBad && r.last.docked && r.n(EV_DOCK) == 1);
}

// 깊은 잠 전의 판정을 이어받는다(스케치가 RTC 메모리에 둔다)
static void test_dock_pin_bad_restored() {
  Rig r;
  r.L.dockPinBad(true);
  CubeIn held = base(); held.dockPin = true;
  r.run(5000, held);
  assert(r.n(EV_DOCK) == 0 && r.last.dockPinBad && r.last.sleepReq == 0);
}

// 배터리 핀이 도크 머물기 값(DOCK_OFF_MV) 바로 아래면 전압으로는 도크가 아니다: 핀 도크는 핀이 풀리면 풀리고, 핀이 없으면 도크가 아니다
static void test_pin_dock_releases_below_off_mv() {
  Rig r;
  CubeIn dk = base(); dk.vbatMv = (uint16_t)(CubeLogic::DOCK_OFF_MV - 1); dk.dockPin = true;
  r.run(1000, dk);
  assert(r.last.docked);
  dk.dockPin = false;
  r.run(10000, dk);
  assert(!r.last.docked && r.last.sleepReq == 0);
  dk.s1Raw = true;
  r.run(1000, dk);
  assert(r.last.onPad && r.last.ir);
  Rig q;  // 도크가 아니면 USB 전압도 도크가 아니다
  CubeIn usb = pressed(); usb.vbatMv = (uint16_t)(CubeLogic::DOCK_OFF_MV - 1);
  q.run(3000, usb);
  assert(!q.last.docked && q.last.ir && q.n(EV_DOCK) == 0);
}

static void test_identify() {
  Rig r;
  r.run(100, pressed());
  assert(r.last.ir);
  r.L.identFor(r.now, 200);
  r.run(100, pressed());
  assert(!r.last.ir);
  r.run(150, pressed());
  assert(r.last.ir);
}

static void test_show_linked() {
  Rig r;
  r.run(100, pressed());
  CubeIn a = pressed(); a.ackSeen = true;
  r.run(1, a);
  assert(r.last.showLinked);
  CubeIn down = pressed(); down.linkUp = false;
  r.run(1900, down);
  assert(r.last.showLinked);
  r.run(101, down);
  assert(!r.last.showLinked);
}

// CMD_ASSIGN에 EV_PLACED를 다시 보낼지 스케치가 확정된 S1으로 정한다
static void test_s1_confirmed() {
  Rig r;
  r.run(29, pressed());
  assert(!r.last.s1);
  r.run(2, pressed());
  assert(r.last.s1);
  r.run(29, base());
  assert(r.last.s1);  // 떼짐도 30 ms 확정
  r.run(2, base());
  assert(!r.last.s1 && r.last.onPad);  // 떼졌어도 2 s는 패드 위
}

// 잠드는 화면 동안 움직이면 유휴 잠은 취소되고 EV_SLEEP도 나가지 않는다. 다시 가만히 120 s면 잔다
static void test_idle_sleep_cancelled_by_motion() {
  Rig r;
  r.run(121000, base());  // 패드 밖, 움직임 없음
  assert(r.last.sleepAnim && r.n(EV_SLEEP) == 0);  // 화면 중에는 아직 안 보낸다
  CubeIn mv = base(); mv.moving = true;
  r.run(1, mv);
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim);
  r.run(2000, base());
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim && r.n(EV_SLEEP) == 0);
  r.run(121000, base());
  assert(r.last.sleepReq == 1 && r.n(EV_SLEEP) == 1);
}

// 잠드는 화면 동안 패드에 놓이거나(S1 눌림) 인식되면 잠들지 않고 EV_SLEEP도 없다
static void test_idle_sleep_cancelled_by_place_and_ack() {
  Rig r;
  r.run(120500, base());
  assert(r.last.sleepAnim);
  r.run(31, pressed());
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim && r.last.ir && r.n(EV_SLEEP) == 0);

  Rig q;
  q.run(120500, pressed());  // 책상: ACK 없이 120 s
  assert(q.last.sleepAnim);
  CubeIn ack = pressed(); ack.ackSeen = true;
  q.run(1, ack);
  assert(q.last.sleepReq == 0 && !q.last.sleepAnim);
  q.run(119999, pressed());
  assert(!q.last.sleepReq && !q.last.sleepAnim && q.last.ir);
  q.run(2 * CubeLogic::IDLE_SLEEP_MS, pressed());
  assert(!q.last.sleepReq && !q.last.sleepAnim && !q.n(EV_SLEEP));
}

// EV_SLEEP는 잠드는 화면이 끝나 잠 요청 1이 서는 틱에 한 번 나가고, 그 뒤로는 취소되지 않는다
static void test_sleep_event_at_commit() {
  Rig r;
  r.run(120000, base());
  int commitTick = -1;
  for (int i = 0; i < 3000 && commitTick < 0; i++) {
    int before = r.n(EV_SLEEP);
    r.run(1, base());
    if (r.n(EV_SLEEP) != before) commitTick = i;
    if (commitTick < 0) assert(r.last.sleepReq == 0);
  }
  assert(commitTick >= 0 && r.last.sleepReq == 1 && !r.last.sleepAnim);
  CubeIn mv = base(); mv.moving = true;
  r.run(100, mv);
  r.run(100, pressed());
  assert(r.last.sleepReq == 1 && r.n(EV_SLEEP) == 1);  // 보낸 뒤에는 잠든다(앱의 잠듦 표시와 어긋나지 않게)
}

static void test_repress_without_ack_restarts_desk() {
  Rig r;
  r.run(6000, pressed());  // 책상
  r.run(1500, base());
  r.run(100, pressed());   // 2 s 안에 패드로 옮김: ACK가 없었으니 5 s를 다시 센다
  assert(r.last.ir && r.last.onPad);
  r.run(4000, pressed());
  assert(r.last.ir);
  r.run(1200, pressed());
  assert(!r.last.ir);
}

static void test_desk_waits_for_link() {
  Rig r;
  CubeIn nolink = pressed(); nolink.linkUp = false;
  r.run(8000, nolink);  // BLE 전에는 ACK가 불가능하니 책상으로 세지 않는다
  assert(r.last.ir);
  r.run(4900, pressed());
  assert(r.last.ir);
  r.run(200, pressed());
  assert(!r.last.ir);
}

static void test_late_ack_reenables_ir() {
  Rig r;
  r.run(6000, pressed());
  assert(!r.last.ir);
  CubeIn a = pressed(); a.ackSeen = true;
  r.run(1, a);
  r.run(10, pressed());
  assert(r.last.ir && r.last.showLinked);
}

static void test_woke_docked_then_lifted() {
  Rig r;
  r.L.wokeDocked();
  CubeIn d = base(); d.vbatMv = 4800;
  r.run(50, d);
  r.run(3000, base());  // 들어 올려 접점이 떨어짐
  r.run(100, pressed());
  assert(r.last.ir && r.last.onPad && r.last.sleepReq == 0);
}

static void test_lifted_during_sleep_screen() {
  Rig r;
  CubeIn d = base(); d.vbatMv = 4800;
  r.run(700, d);
  assert(r.last.sleepAnim);
  r.run(700, base());  // 화면 도중 들어 올림
  r.run(3000, base());
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim && r.n(EV_DOCK) == 1);
}

static void test_dock_hysteresis() {
  Rig r;
  CubeIn d = base(); d.vbatMv = 4800;
  r.run(2500, d);
  assert(r.last.sleepReq == 2);
  d.vbatMv = 4350;  // 4300 위면 도크 유지
  r.run(2000, d);
  assert(r.last.sleepReq == 2 && r.n(EV_DOCK) == 1);
  d.vbatMv = 4200;
  r.run(600, d);
  assert(r.last.sleepReq == 0);
}

static void test_tap_mute_window() {
  Rig r;
  r.run(1, pressed());
  assert(r.last.tapMute);  // 눌림 확정 전부터
  r.run(299, pressed());
  assert(r.last.tapMute);
  r.run(40, pressed());
  assert(!r.last.tapMute);
  r.run(100, base());
  assert(!r.last.tapMute);
}

static void test_unlinked_desk_sleeps() {
  Rig r;
  CubeIn nolink = pressed(); nolink.linkUp = false;  // 패드·PC가 꺼져 연결이 안 됨
  r.run(119000, nolink);
  assert(r.last.sleepReq == 0 && !r.last.sleepAnim);
  r.run(2000, nolink);
  assert(r.n(EV_SLEEP) == 0 && r.last.sleepAnim);
  r.run(2000, nolink);
  assert(r.last.sleepReq == 1 && r.n(EV_SLEEP) == 1);
}

static void test_tap_mute_bounce() {
  Rig r;
  for (int i = 0; i < 20; i++) {  // 접점 떨림
    CubeIn b = (i % 3 == 0) ? base() : pressed();
    if (i == 0) b = pressed();
    r.run(1, b);
    assert(r.last.tapMute);
  }
  r.run(20, pressed());
  assert(r.last.tapMute);
  r.run(340, pressed());
  assert(!r.last.tapMute);
}

static void test_woke_docked_voltage_unread() {
  Rig r;
  r.L.wokeDocked();
  CubeIn z = base(); z.vbatMv = 0;  // 아직 못 읽음은 도크 아님이 아니다
  r.run(2000, z);
  assert(r.last.sleepReq == 2);
}

// 무선만 끊겨도 바닥 접촉이 이어지는 동안에는 마지막 패드 인식을 유지한다.
static void test_link_loss_while_still_on_pad() {
  Rig r;
  r.run(100, pressed());
  CubeIn ack = pressed(); ack.ackSeen = true;
  r.run(1, ack);
  CubeIn down = pressed(); down.linkUp = false;
  r.run(2 * CubeLogic::IDLE_SLEEP_MS, down);
  assert(!r.last.sleepReq && !r.last.sleepAnim && !r.n(EV_SLEEP));
  r.run(CubeLogic::IDLE_SLEEP_MS, pressed());
  assert(!r.last.sleepReq && !r.last.sleepAnim && !r.n(EV_SLEEP));
}

// 도크 핀(DOCK_N = GPIO5 LOW): 도크에서는 배터리 핀이 셀 전압(4.2 V 이하)이라 전압으로는 알 수 없다
static CubeIn docked() { CubeIn in = base(); in.vbatMv = 4000; in.dockPin = true; return in; }

static void test_dock_by_pin() {
  Rig r;
  r.run(499, docked());
  assert(r.n(EV_DOCK) == 0 && !r.last.docked);
  r.run(2, docked());
  assert(r.n(EV_DOCK) == 1 && r.last.docked && r.last.sleepAnim);
  r.run(1600, docked());
  assert(r.last.sleepReq == 2 && r.n(EV_DOCK) == 1);
}

static void test_dock_pin_bounce() {
  Rig r;
  for (int i = 0; i < 10; i++) { r.run(300, docked()); CubeIn b = docked(); b.dockPin = false; r.run(5, b); }
  assert(r.n(EV_DOCK) == 0 && !r.last.docked && r.last.sleepReq == 0);
}

static void test_leave_dock_by_pin() {
  Rig r;
  r.run(2500, docked());
  assert(r.last.sleepReq == 2);
  CubeIn off = docked(); off.dockPin = false;
  r.run(499, off);
  assert(r.last.sleepReq == 2);
  r.run(2, off);
  assert(r.last.sleepReq == 0 && !r.last.docked);
}

static void test_woke_docked_pin() {
  Rig r;
  r.L.wokeDocked();
  r.run(3000, docked());
  assert(r.last.sleepReq == 2 && r.n(EV_DOCK) == 0);
  Rig q;
  q.L.wokeDocked();
  CubeIn off = docked(); off.dockPin = false;
  q.run(501, off);
  assert(q.last.sleepReq == 0 && q.n(EV_DOCK) == 0);
}

// 공중에서 돌린 단계(큐브는 윗면에 보인다)는 PC로 가지 않는다: 떼진 꼬리 · 패드 밖 · 다시 놓는 그 틱 모두.
// 스케치는 놓인 틱 뒤에 다이얼을 0으로 다시 잡으므로, 놓는 틱에 남아 있던 공중 단계가 창 고르기를 열면 안 된다
static void test_air_dial_not_sent() {
  Rig r;
  r.run(500, pressed());
  CubeIn ack = pressed(); ack.ackSeen = true;
  r.run(1, ack);
  const int before = r.n(EV_DIAL);
  r.run(31, base());                   // 뗌 확정(스케치는 이때 다이얼을 0으로 다시 잡는다)
  CubeIn air = base(); air.dialLevel = 2;
  r.run(5000, air);                    // 들어서 많이 돌림(꼬리 2 s 포함)
  CubeIn landing = pressed(); landing.dialLevel = 2;
  r.run(31, landing);                  // 놓음: 30 ms 확정되는 틱에도 공중 단계가 남아 있다
  r.run(1000, pressed());              // 스케치가 0으로 다시 잡음
  assert(r.n(EV_DIAL) == before);
  CubeIn turn = pressed(); turn.dialLevel = 1;  // 바닥에서 돌리면 그대로 간다
  r.run(10, turn);
  assert(r.n(EV_DIAL) == before + 1 && r.dialSent == 1);
}

int main() {
  test_air_dial_not_sent();
  test_tilted_on_dock_then_seated();
  test_place(); test_lift_briefly(); test_repress_keeps_ir();
  test_desk_then_sleep(); test_desk_moving_delays_sleep(); test_idle_on_recognized_pad();
  test_work_and_gestures_delay_idle_sleep(); test_busy_cube_dock_and_low_battery();
  test_dock_by_voltage(); test_dock_threshold(); test_sleep_anim_precedes_sleepreq();
  test_wake_on_dock_resleeps(); test_lowbatt(); test_landing_shock();
  test_off_pad_ignored(); test_dial_on_change_only(); test_dial_zero_on_release();
  test_identify(); test_show_linked();
  test_dock_by_pin(); test_dock_pin_bounce(); test_leave_dock_by_pin(); test_woke_docked_pin();
  test_s1_confirmed(); test_idle_sleep_cancelled_by_motion(); test_idle_sleep_cancelled_by_place_and_ack();
  test_sleep_event_at_commit();
  test_repress_without_ack_restarts_desk(); test_desk_waits_for_link(); test_late_ack_reenables_ir();
  test_woke_docked_then_lifted(); test_lifted_during_sleep_screen(); test_dock_hysteresis(); test_tap_mute_window();
  test_unlinked_desk_sleeps(); test_tap_mute_bounce(); test_woke_docked_voltage_unread();
  test_link_loss_while_still_on_pad();
  test_dial_repeats_while_turned(); test_single_tap(); test_assign_restarts_desk(); test_unlink_clears_recognition();
  test_dock_lift_then_place_quickly();
  test_place_reaction_tick_after_dock(); test_dock_pin_stuck_low_on_pad(); test_pin_dock_releases_below_off_mv();
  test_no_tap_at_or_after_release(); test_tap_clear_only_on_confirmed_release();
  test_desk_moving_relights_ir(); test_desk_beacon(); test_dock_pin_stuck_low_in_hand(); test_dock_pin_bad_restored();
  test_ota_hold_idle(); test_ota_hold_dock(); test_ota_hold_until_confirm(); test_ota_hold_lowbatt_wins();
  puts("cube_logic OK");
}
