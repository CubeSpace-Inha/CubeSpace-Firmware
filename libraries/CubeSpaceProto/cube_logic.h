// 큐브 판단 로직: 놓임·적외선·잠듦·도크·저전압. 아두이노 헤더 없이 PC에서 시험한다.
// 스케치가 1 ms마다 step()을 부르고, 시각은 모두 인자(now, ms)로 받는다.
#pragma once
#include <stdint.h>
#include "cube_pad_protocol.h"

struct CubeIn {
  uint32_t now = 0;
  bool s1Raw = false;        // S1 눌림 원값(30 ms 확정은 여기서)
  bool linkUp = false;       // BLE 연결
  bool ackSeen = false;      // 이 틱에 CMD_ACK를 받음(상태가 아니라 사건)
  bool unlinked = false;     // CMD_UNLINK 상태
  bool workActive = false;    // 앱 작업 · 그림 전송 중이거나 이번 틱에 표시 명령으로 내용이 바뀜
  bool moving = false;       // IMU가 정지 아님
  uint16_t vbatMv = 0;       // 배터리 핀 mV(100 ms 평균, 0 = 아직 못 읽음). > 4400 mV는 USB 5 V(도크로 같이 본다)
  bool dockPin = false;      // DOCK_N(GPIO5) LOW = 도크 위. 도크에서는 배터리 핀이 셀 전압이라 이것이 도크 신호다
  bool assignSeen = false;   // 이 틱에 CMD_ASSIGN을 받음(사건)
  bool tap1Raw = false;      // 한 번 두드림 사건(한 틱)
  bool tap2Raw = false;      // 두 번 두드림 사건(한 틱)
  bool tap3Raw = false;      // 세 번 두드림 사건(한 틱)
  int8_t dialLevel = 0;      // 지금 다이얼 단계(매 틱 현재값, 바뀐 것은 여기서 찾는다)
  bool otaHold = false;      // 펌웨어 받는 중이거나 새 이미지 확정 대기 중: 유휴 · 도크 잠을 막는다(저전압 끄기는 그대로)
};

struct CubeOut {
  bool ir = false;
  bool s1 = false;           // 확정된 S1 눌림(CMD_ASSIGN에 놓임을 다시 알릴 때)
  bool onPad = false;
  bool dockFacing = false;    // 유효한 도크 접점이 잡힌 첫 틱부터 화면을 고정한다
  bool docked = false;       // 도크 확정(잠드는 화면을 도크 눈으로 그릴 때)
  bool dockPinBad = false;   // DOCK_N을 믿지 않는 중(도크 밖에서도 LOW로 읽혔다). 스케치가 깊은 잠 너머로 기억한다
  bool showLinked = false;
  bool tapMute = false;      // true인 동안 스케치는 충격을 두드림으로 세지 않는다(놓는 쿵)
  // true면 스케치는 세던 두드림 수를 버린다: 놓는 쿵 동안, S1 확정 뗌(빨리 들 때 위로 치는 충격). 원값 떨림으로는 버리지 않는다
  bool tapClear = false;
  bool sleepAnim = false;    // true인 동안 잠드는 화면을 그린다
  uint8_t sleepReq = 0;      // 0 없음, 1 유휴, 2 도크, 3 저전압 끄기(한 번 서면 유지)
  int8_t dial = 0;           // 이번 틱 EV_DIAL에 실을 단계
  // 한 틱 최악: REMOVED·DIAL·TAP1·TAP2·TAP3·DOCK·LOWBATT·SLEEP = 8
  uint8_t ev[8] = {};
  uint8_t nev = 0;
};

class CubeLogic {
 public:
  static constexpr uint32_t S1_DEBOUNCE_MS = 30;
  static constexpr uint32_t DOCK_CONFIRM_MS = 500;
  // 'DOCK_N LOW + S1 눌림'이 이만큼 이어지면 핀을 믿지 않는다. 1 s였을 때는 도크에 비스듬히 걸쳐 S1이 눌렸다가
  // 미끄러져 앉은 큐브도 핀을 버려 도크 잠 대신 유휴 잠으로 갔다. 도크 핀 하드웨어는 고쳐져 10 s로 늘렸다
  static constexpr uint32_t DOCK_PIN_BAD_MS = 10000;
  static constexpr uint16_t DOCK_MV = 4400;           // 초과면 USB 5 V가 배터리 핀에 보임(도크에서는 셀 전압이라 핀으로 본다)
  static constexpr uint16_t DOCK_OFF_MV = 4300;       // 도크 확정 뒤에는 이 아래로 내려가야 떨어진 것(떨림 방지)
  static constexpr uint32_t DIAL_REPEAT_MS = 1000;    // 돌려 둔 동안 같은 단계를 다시 보내는 간격(알림을 잃어도 끝없이 넘기지 않게)
  static constexpr uint32_t DIAL_ZERO_AGAIN_MS = 300; // 0으로 돌아온 뒤 0을 한 번 더 보내는 때
  static constexpr uint32_t PAD_HOLD_MS = 2000;       // 뗀 뒤에도 패드 위로 치는 시간(적외선도 이만큼 더 켠다, 3 s에서 줄임)
  static constexpr uint32_t DESK_MS = 5000;           // 눌림 뒤 ACK를 기다리는 시간
  // 표지 빛: 인식 없이 적외선을 끈 큐브도 이 주기의 끝 BEACON_ON_MS 동안 켠다. 패드 가장자리에서 아주 매끄럽게 밀어 넣어
  // 움직임으로 못 잡아도 패드가 빛을 보고 식별할 수 있게(평균 41 mA x 2/10, 잠들 때까지만)
  static constexpr uint32_t BEACON_EVERY_MS = 10000;
  static constexpr uint32_t BEACON_ON_MS = 2000;
  static constexpr uint32_t IDLE_SLEEP_MS = 120000;
  static constexpr uint32_t TAP_IGNORE_MS = 300;      // 내려놓는 충격은 두드림이 아님
  static constexpr uint32_t SLEEP_ANIM_MS = 1500;     // 화면 설계 전 임시값
  static constexpr uint32_t LINK_LOST_MS = 2000;
  static constexpr uint16_t LOW_MV = 3600;
  static constexpr uint32_t BATT_SAMPLE_MS = 100;
  static constexpr int BATT_N = 100;                  // 100 ms x 100 = 10 s

  void identFor(uint32_t now, uint16_t ms) { identUntil_ = now + ms; identOn_ = true; identSeen_ = true; }

  // 깊은 잠 전에 DOCK_N을 믿지 않기로 했으면 부팅 직후 이어받는다
  void dockPinBad(bool bad) { pinBad_ = bad; }

  // 도크 위에서 깼을 때 부팅 직후 한 번: EV_DOCK·잠드는 화면 없이 바로 잠 요청 2
  void wokeDocked() { dock_ = true; sleepKind_ = 2; skipAnim_ = true; }

  CubeOut step(const CubeIn& in) {
    CubeOut o;
    const uint32_t now = in.now;
    if (!init_) { init_ = true; lastSample_ = now - BATT_SAMPLE_MS; lastNow_ = idleSince_ = now; }
    const uint32_t dt = now - lastNow_;
    lastNow_ = now;

    // 도크: DOCK_N 핀 LOW 또는 배터리 핀이 USB 5 V(> 4400 mV)인 것이 500 ms 이어질 때 바뀐다
    // 전압 0은 아직 못 읽음이라 전압 쪽은 지금 상태를 유지
    // 도크에는 S1이 안 눌리게 구멍이 있다: S1이 눌린 동안은 핀을 보지 않는다(핀이 LOW로 붙거나 누를 때 흔들려도 패드에서 쓰이게)
    const bool voltDock = in.vbatMv == 0 ? dock_ : dock_ ? in.vbatMv >= DOCK_OFF_MV : in.vbatMv > DOCK_MV;
    // 도크에는 S1 구멍이 있어 'DOCK_N LOW + S1 눌림'은 있을 수 없다. 바닥에 놓인 채 10 s 이어지면 핀이 떠 있거나 LOW로 붙은 것이라
    // HIGH를 다시 볼 때까지 핀을 믿지 않는다(안 그러면 손에 들 때마다 도크로 보고 곧바로 잠든다)
    if (!in.dockPin) { pinBad_ = false; pinLowPressedMs_ = 0; }
    else if (!in.s1Raw) pinLowPressedMs_ = 0;
    else if ((pinLowPressedMs_ += dt) >= DOCK_PIN_BAD_MS) pinBad_ = true;
    o.dockPinBad = pinBad_;
    const bool dockRaw = (in.dockPin && !pinBad_ && !in.s1Raw) || voltDock;
    if (debounce(dockRaw, dock_, dockPend_, dockSince_, now, DOCK_CONFIRM_MS)) {
      dock_ = dockRaw;
      if (dock_) {
        if (sleepKind_ != 2) add(o, EV_DOCK);
        if (sleepKind_ == 0) animStart_ = now;
        sleepKind_ = 2;
      } else if (sleepKind_ == 2) {
        sleepKind_ = 0; skipAnim_ = false;  // 들어 올렸으면 도크 잠은 취소(패드 위에서 잠들면 안 됨)
      }
    }
    const bool dockish = dock_ || dockRaw;  // 확정 전에도 적외선·놓임은 막는다

    // S1
    bool pressedNow = false, releasedNow = false;
    if (debounce(in.s1Raw, s1_, s1Pend_, s1Since_, now, S1_DEBOUNCE_MS)) {
      s1_ = in.s1Raw;
      if (s1_) {
        pressedNow = true;
        bool wasPad = hasRel_ ? (now - relAt_ < PAD_HOLD_MS) : false;
        pressAt_ = now;
        if (!(wasPad && ackSince_)) { deskMs_ = 0; ackSince_ = false; }  // ACK 받은 큐브의 2 s 안 재놓음만 인식이 이어진 것
        hasRel_ = false;
        dialMute_ = false;
      } else {
        releasedNow = true;
        relAt_ = now; hasRel_ = true;
        if (placed_) {
          // 뗌을 먼저 알린다: 돌려 둔 채 들면 PC는 고르기를 취소한다. 그다음 다이얼 0
          add(o, EV_REMOVED);
          if (dialSent_ != 0) sendDial(o, 0, now);
          dialMute_ = true;
          placed_ = false;
        }
      }
    }
    // 놓임은 눌린 채 도크가 아니게 된 때 알린다: 눌린 순간, 또는 도크에서 들어 0.5 s 안에 놓아 도크가 늦게 풀린 때
    if (s1_ && !placed_ && !dockish) { add(o, EV_PLACED); placed_ = true; }

    const bool onPad = !dockish && (s1_ || (hasRel_ && now - relAt_ < PAD_HOLD_MS));
    o.onPad = onPad;
    o.s1 = s1_;
    o.docked = dock_;
    o.dockFacing = dockish;
    // 눌림 원값이 닫힌 때부터 확정 300 ms 뒤까지는 충격을 두드림으로 세지 않는다
    if (in.s1Raw) lastRawHigh_ = now;
    if (in.s1Raw && !s1_) muteOn_ = true;  // 떨림으로 raw가 잠깐 떨어져도 유지
    if (s1_ ? now - pressAt_ >= TAP_IGNORE_MS : now - lastRawHigh_ >= S1_DEBOUNCE_MS) muteOn_ = false;
    o.tapMute = muteOn_;
    o.tapClear = muteOn_ || releasedNow;

    // 책상: 눌린 지 5 s 넘게 ACK가 없음
    // 패드가 인식을 풀면(CMD_UNLINK, 가장자리로 밀려 나감) 인식 없음으로 돌아가 5 s를 처음부터 센다(적외선을 끄고 잘 수 있게)
    if (in.unlinked && !unlinkedPrev_) { ackSince_ = false; deskMs_ = 0; }
    unlinkedPrev_ = in.unlinked;
    // PC가 늦게 켜져 이제 슬롯을 받았으면(CMD_ASSIGN) 적외선을 다시 켜고 5 s를 다시 센다(다시 놓지 않아도 짝지어지게)
    if (in.assignSeen && s1_ && !ackSince_) deskMs_ = 0;
    // 인식 없는 큐브가 움직여도 다시 센다: 패드 가장자리에 5 s 넘게 둔 큐브를 들지 않고 밀어 넣으면 적외선이 꺼진 채라 영영 안 보였다
    if (in.moving && s1_ && !ackSince_) deskMs_ = 0;
    // 패드가 이 큐브를 식별하려 한다(CMD_IDENT, 표지 빛을 보고 왔을 수 있다): 끄라는 동안만 끄고 5 s를 다시 세어 켜 둔다
    if (identSeen_) { identSeen_ = false; if (s1_ && !ackSince_) deskMs_ = 0; }
    if (in.ackSeen && onPad) ackSince_ = true;
    if (s1_ && !ackSince_ && in.linkUp) deskMs_ += dt;  // BLE 연결 전에는 ACK가 불가능해 세지 않는다
    const bool desk = s1_ && !ackSince_ && deskMs_ > DESK_MS;
    // 표지 빛은 무선이 붙어 있을 때만(식별해 줄 패드가 있을 때)
    const bool beacon = desk && in.linkUp && (deskMs_ - DESK_MS) % BEACON_EVERY_MS >= BEACON_EVERY_MS - BEACON_ON_MS;

    if (identOn_ && (int32_t)(now - identUntil_) >= 0) identOn_ = false;
    o.ir = onPad && !identOn_ && (!desk || beacon);

    // 연결 표시
    if (in.ackSeen && onPad) { linked_ = true; badOn_ = false; }
    const bool bad = in.unlinked || !in.linkUp;
    if (!bad) badOn_ = false;
    else if (linked_) {
      if (!badOn_) { badOn_ = true; badSince_ = now; }
      else if (now - badSince_ >= LINK_LOST_MS) linked_ = false;
    }
    o.showLinked = linked_;

    // 두드림·다이얼: 패드 위일 때만, 두드림은 놓인 직후 300 ms 뒤부터
    if (onPad) {
      // 두드림은 S1이 눌린(확정) 동안만: 빨리 들 때 위로 치는 충격이 떼진 뒤 꼬리에서 두드림(AI 모드 YES)으로 나가지 않게
      const bool settled = s1_ && !o.tapMute;
      if (in.tap1Raw && settled) add(o, EV_TAP1);
      if (in.tap2Raw && settled) add(o, EV_TAP2);
      if (in.tap3Raw && settled) add(o, EV_TAP3);
      // 다이얼은 S1이 눌린(확정) 동안만 PC로 보낸다. 큐브는 공중에서도 돌림을 세어 윗면에 보이지만 창 전환은 하지 않는다.
      // 놓여 확정되는 틱에는 스케치가 아직 공중 단계를 들고 있어(그 뒤에 0으로 다시 잡는다) 그 틱은 건너뛴다
      const bool dialLive = !dialMute_ && s1_ && !pressedNow;
      if (dialLive && in.dialLevel != dialSent_) sendDial(o, in.dialLevel, now);
      else if (dialLive && dialSent_ != 0 && now - dialAt_ >= DIAL_REPEAT_MS) sendDial(o, dialSent_, now);
    }
    // 0으로 돌아온 뒤 0을 한 번 더(그 0 하나를 잃으면 PC가 끝없이 넘긴다)
    if (zeroAgain_ && now - dialAt_ >= DIAL_ZERO_AGAIN_MS) { zeroAgain_ = false; o.dial = 0; add(o, EV_DIAL); }

    // 배터리 10 s 평균
    if (in.vbatMv != 0 && !dockish && now - lastSample_ >= BATT_SAMPLE_MS) {
      lastSample_ = now;
      sum_ -= samples_[si_]; samples_[si_] = in.vbatMv; sum_ += in.vbatMv;
      si_ = (si_ + 1) % BATT_N;
      if (nSamples_ < BATT_N) nSamples_++;
      if (!lowSent_ && nSamples_ == BATT_N && sum_ / BATT_N < LOW_MV) {
        lowSent_ = true;
        add(o, EV_LOWBATT);
      }
    }

    // S1은 책상에서도 눌린다. 이번 놓임을 패드가 인식했을 때만 패드 위로 보고 유휴 시간을 세지 않는다.
    // 무선 연결 상태와는 별개다. 뗌 유예가 지나거나 패드가 인식을 풀면 그때부터 2분을 센다.
    const bool onRecognisedPad = onPad && ackSince_;
    const bool active = in.moving || pressedNow || releasedNow || in.tap1Raw || in.tap2Raw || in.tap3Raw || in.workActive || in.otaHold;
    if (onRecognisedPad || dockish || active) {
      idleSince_ = now;
      if (sleepKind_ == 1 && !idleSent_) sleepKind_ = 0;
    } else if (sleepKind_ == 0 && now - idleSince_ >= IDLE_SLEEP_MS) {
      sleepKind_ = 1;
      animStart_ = now;
      idleSent_ = false;
    }

    // otaHold 중에는 유휴 · 도크 잠을 미룬다(sleepKind_는 남겨 두어 풀리면 평소 규칙대로 이어진다). 저전압은 그대로 앞선다
    if (lowSent_) o.sleepReq = 3;
    else if (sleepKind_ && !in.otaHold) {
      if (skipAnim_ || now - animStart_ >= SLEEP_ANIM_MS) {
        // EV_SLEEP는 화면이 끝나 잠이 정해질 때 보낸다. 앱은 이걸 받으면 끊김으로 보므로 취소될 수 있는 동안에는 보내지 않는다
        if (sleepKind_ == 1 && !idleSent_) { idleSent_ = true; add(o, EV_SLEEP); }
        o.sleepReq = sleepKind_;
      } else o.sleepAnim = true;
    }
    if (o.sleepReq || (beacon && o.sleepAnim)) o.ir = false;  // 잠을 확정하면 적외선을 끄고, 잠드는 화면 중에는 표지 빛도 끈다
    return o;
  }

 private:
  // 같은 값이 ms 이어지면 true(바뀔 때 한 틱)
  static bool debounce(bool raw, bool cur, bool& pend, uint32_t& since, uint32_t now, uint32_t ms) {
    if (raw == cur) { pend = false; return false; }
    if (!pend) { pend = true; since = now; return false; }
    if (now - since >= ms) { pend = false; return true; }
    return false;
  }
  static void add(CubeOut& o, uint8_t ev) { if (o.nev < sizeof(o.ev)) o.ev[o.nev++] = ev; }
  // 단계가 바뀌었거나 다시 보낼 때. 0이 아닌 단계에서 0으로 온 때만 0을 한 번 더 보낼 차례를 건다
  void sendDial(CubeOut& o, int8_t lv, uint32_t now) {
    zeroAgain_ = lv == 0 && dialSent_ != 0;
    dialSent_ = lv; dialAt_ = now; o.dial = lv; add(o, EV_DIAL);
  }

  bool init_ = false;
  bool s1_ = false, s1Pend_ = false, dock_ = false, dockPend_ = false;
  bool pinBad_ = false; uint32_t pinLowPressedMs_ = 0;
  uint32_t s1Since_ = 0, dockSince_ = 0;
  uint32_t pressAt_ = 0, relAt_ = 0, deskMs_ = 0, lastNow_ = 0, lastRawHigh_ = 0;
  bool muteOn_ = false;
  bool hasRel_ = false, ackSince_ = false, placed_ = false, unlinkedPrev_ = false;
  bool identOn_ = false, identSeen_ = false; uint32_t identUntil_ = 0;
  bool linked_ = false, badOn_ = false; uint32_t badSince_ = 0;
  int8_t dialSent_ = 0; bool dialMute_ = false, zeroAgain_ = false; uint32_t dialAt_ = 0;
  uint16_t samples_[BATT_N] = {}; uint32_t sum_ = 0; int si_ = 0, nSamples_ = 0;
  uint32_t lastSample_ = 0; bool lowSent_ = false;
  uint32_t idleSince_ = 0;
  uint8_t sleepKind_ = 0; uint32_t animStart_ = 0; bool skipAnim_ = false, idleSent_ = false;
};
