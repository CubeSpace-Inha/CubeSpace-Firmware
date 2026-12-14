#pragma once
// 패드 → PC 줄 만들기와 옆 버튼 누름 가르기. 순수 함수, Arduino 헤더 없음
// 반환값은 끝 개행을 포함한 글자 수, 자리가 모자라거나 보낼 줄이 아니면 0
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "cube_pad_protocol.h"
#include "pad_light.h"

constexpr size_t PO_SENSORS = 77;     // 센서 7 × 11
constexpr size_t PO_ZEROS = 7;        // 먹스 7개의 영점(ch15)
constexpr size_t PO_LINE_MAX = 512;   // 가장 긴 F 줄(약 400자)이 들어가는 크기

// 패드를 180° 돌려 놓고 쓸 때 PC와 주고받는 격자(센서 7 × 11, 그림 24 × 16)를 돌린다.
// 행 우선 배열은 순서를 거꾸로 하면 180° 돈 것이다: (행, 열) → (끝 행 − 행, 끝 열 − 열)
template <class T> static inline void po_rotate180(T* a, size_t n) {
  for (size_t i = 0; i < n / 2; i++) {
    const T t = a[i];
    a[i] = a[n - 1 - i];
    a[n - 1 - i] = t;
  }
}

// 큐브 적외선 표시(큐브를 올리면 그 아래 LED로 적외선 감지 표시, 큐브는 4 × 4칸으로만). 패드가 스스로 켜는 표시일 뿐이고
// 빛점 찾기 · 짝짓기는 그대로 PC가 한다. 그 프레임에서 가장 어두운 센서를 바닥(주변광)으로 빼고, 둘레 여덟 칸보다 밝은 센서(봉우리)가
// 200 mV 이상이면 큐브 하나로 본다(켜진 뒤에는 120 mV 아래로 내려가야 꺼진다).
// 수는 실물 기록으로 정했다: 큐브가 센서 위에 있으면 그 센서는 1810 mV(ADC 끝)까지 오르고
// 이웃은 대개 20 mV 아래, 큐브가 없을 때 잡음은 56 mV까지였다. 100 · 60 mV는 떠 있는 큐브 · 빛의 끝자락에도 켜졌다.
// 자리는 봉우리 둘레 3 × 3의 무게중심으로 맞춘다(잡음 30 mV 아래는 뺀다). 빛이 센서 간격보다 좁아 이웃이 0에 가까운데,
// 포물선 맞춤(v^-1/2)은 그 몇 mV의 잡음에 반 칸씩 흔들렸다
constexpr uint16_t PO_IR_ON_MV = 200, PO_IR_OFF_MV = 120, PO_IR_NOISE_MV = 30;
constexpr int PO_SENSOR_ROWS = 7, PO_SENSOR_COLS = 11, PO_LED_ROWS = 16, PO_LED_COLS = 24;
constexpr int PO_CUBE_LEDS = 4;  // 큐브 한 변 35 mm ≈ LED 4칸(피치 8.333 mm)

// 센서 간격의 1/16 단위, 판 좌표의 오른쪽과 아래가 양수다.
struct IrPoint { int16_t x, y; };

struct IrSeen {
  IrPoint points[7] = {};   // 일곱 번째 점은 추적 가능한 6칸을 넘었다는 표시
  uint8_t count = 0;
  bool peak[PO_SENSORS] = {};                // 지난 프레임에 봉우리였던 센서(꺼짐 문턱을 쓴다)
  bool led[PO_LED_ROWS * PO_LED_COLS] = {};  // 켤 LED 칸(줄 × 24 + 열): 봉우리마다 4 × 4
  void update(const uint16_t mv[PO_SENSORS]) {
    count = 0;
    uint16_t floor = mv[0];
    for (size_t i = 1; i < PO_SENSORS; i++)
      if (mv[i] < floor) floor = mv[i];
    const auto at = [&](int r, int c) {
      return r < 0 || r >= PO_SENSOR_ROWS || c < 0 || c >= PO_SENSOR_COLS ? -1 : mv[r * PO_SENSOR_COLS + c] - floor;
    };
    memset(led, 0, sizeof led);
    for (int r = 0; r < PO_SENSOR_ROWS; r++)
      for (int c = 0; c < PO_SENSOR_COLS; c++) {
        bool& was = peak[r * PO_SENSOR_COLS + c];
        const int v = at(r, c);
        bool top = v >= (was ? PO_IR_OFF_MV : PO_IR_ON_MV);
        for (int dr = -1; dr <= 1 && top; dr++)
          for (int dc = -1; dc <= 1 && top; dc++) {
            const int w = at(r + dr, c + dc);
            if ((dr || dc) && (w > v || (w == v && (dr < 0 || (dr == 0 && dc < 0))))) top = false;  // 같은 값이면 앞 칸만 봉우리
          }
        was = top;
        if (!top) continue;
        // 센서는 LED 네 칸(줄 2r+1 · 2r+2, 열 2c+1 · 2c+2)의 정중앙이다. 4 × 4는 판 안에 머문다
        const auto clamp = [](int x, int n) { return x < 0 ? 0 : x > n - PO_CUBE_LEDS ? n - PO_CUBE_LEDS : x; };
        float sw = 0, sr = 0, sc = 0;  // 봉우리 둘레 3 × 3의 무게중심(센서 한 칸 = LED 두 칸)
        for (int dr = -1; dr <= 1; dr++)
          for (int dc = -1; dc <= 1; dc++) {
            const int w = at(r + dr, c + dc);
            if (w >= PO_IR_NOISE_MV) sw += w, sr += dr * w, sc += dc * w;
          }
        if (count < 7) {
          points[count++] = {(int16_t)lroundf(16*(c + sc/sw)), (int16_t)lroundf(16*(r + sr/sw))};
        }
        const int k0 = clamp(2 * r + (int)lroundf(2 * sr / sw), PO_LED_ROWS);
        const int i0 = clamp(2 * c + (int)lroundf(2 * sc / sw), PO_LED_COLS);
        for (int k = k0; k < k0 + PO_CUBE_LEDS; k++)
          for (int i = i0; i < i0 + PO_CUBE_LEDS; i++) led[k * PO_LED_COLS + i] = true;
      }
  }
};

static inline int po_fit(int n, size_t cap) { return n > 0 && (size_t)n < cap ? n : 0; }

// G,<칸>,<장면>,<결과>: 그림 올리기 결과(결과 번호는 pic.h)
static inline int po_pic_result(char* out, size_t cap, uint8_t slot, uint8_t scene, uint8_t code) {
  return po_fit(snprintf(out, cap, "G,%u,%u,%u\n", slot, scene, code), cap);
}

// U,<칸>,<단계>,<값>: 큐브 펌웨어 올리기 단계(cube_pad_protocol.h OTA_*)
static inline int po_ota_ev(char* out, size_t cap, uint8_t slot, uint8_t stage, uint32_t val) {
  return po_fit(snprintf(out, cap, "U,%u,%u,%u\n", slot, stage, (unsigned)val), cap);
}

// O,<칸>,<위치>,<1|0>: 조각 하나를 큐브에 썼는지(위치는 10진)
static inline int po_ota_ack(char* out, size_t cap, uint8_t slot, uint32_t off, bool ok) {
  return po_fit(snprintf(out, cap, "O,%u,%u,%u\n", slot, (unsigned)off, ok ? 1u : 0u), cap);
}

// V,<칸>,<해시 16 hex 소문자>: 큐브 빌드 해시(칸 0은 패드)
static inline int po_version(char* out, size_t cap, uint8_t slot, const uint8_t hash[8]) {
  return po_fit(snprintf(out, cap, "V,%u,%02x%02x%02x%02x%02x%02x%02x%02x\n", slot, hash[0], hash[1], hash[2],
                         hash[3], hash[4], hash[5], hash[6], hash[7]), cap);
}

// 큐브 알림 하나 → E·D·B·A 줄. slot은 패드가 아는 칸(배정 전 큐브는 패킷 slot이 0이라 쓰지 않는다)
// ms는 패드가 받은 시각으로 A 줄에만 쓴다(F 줄과 같은 시계)
static inline int po_notify(char* out, size_t cap, uint8_t slot, const uint8_t* d, size_t n, uint32_t ms,
                           bool linked = true) {
  if (n < 3) return 0;
  // USB 대기 중에 끊긴 큐브의 옛 조작은 재생하지 않는다. 뗌·다이얼 정지·잠·그림 결과는 끝까지 전한다.
  if (!linked && (d[0] == EV_PLACED || d[0] == EV_ACCEL || d[0] == EV_TAP1 || d[0] == EV_TAP2 ||
                  d[0] == EV_TAP3 || (d[0] == EV_DIAL && n >= 4 && d[3] != 0))) return 0;
  unsigned seq = d[1];
  const char* ev = nullptr;
  switch (d[0]) {
    case EV_PLACED: ev = "placed"; break;
    case EV_REMOVED: ev = "removed"; break;
    case EV_TAP1: ev = "tap1"; break;  // 뜻은 PC가 모드를 보고 정한다
    case EV_TAP2: ev = "tap2"; break;
    case EV_TAP3: ev = "tap3"; break;
    case EV_DOCK: ev = "dock"; break;
    case EV_LOWBATT: ev = "lowbatt"; break;
    case EV_SLEEP: ev = "sleep"; break;
    case EV_DIAL:
      if (n < 4) return 0;
      return po_fit(snprintf(out, cap, "D,%u,%u,%d\n", slot, seq, (int)(int8_t)d[3]), cap);
    case EV_BATT:
      if (n < 7) return 0;
      return po_fit(snprintf(out, cap, "B,%u,%u,%u,%u,%u\n", slot, seq, (unsigned)(d[3] << 8 | d[4]), d[5], d[6]), cap);
    case EV_ACCEL: {
      if (n < 7) return 0;
      int ax = (int16_t)(uint16_t)(d[3] | d[4] << 8), ay = (int16_t)(uint16_t)(d[5] | d[6] << 8);
      return po_fit(snprintf(out, cap, "A,%lu,%u,%u,%d,%d\n", (unsigned long)ms, slot, seq, ax, ay), cap);
    }
    case EV_PIC:
      if (n < 5) return 0;
      return po_pic_result(out, cap, slot, d[3], d[4]);
    case EV_OTA: {
      uint8_t stage;
      uint32_t val;
      if (!cp_parse_ota_ev(d, (uint8_t)n, &stage, &val)) return 0;
      return po_ota_ev(out, cap, slot, stage, val);
    }
    case EV_VERSION: {
      const uint8_t* hash;
      if (!cp_parse_version(d, (uint8_t)n, &hash)) return 0;
      return po_version(out, cap, slot, hash);
    }
    default: return 0;  // EV_TURN_*는 쓰지 않는 번호
  }
  return po_fit(snprintf(out, cap, "E,%u,%u,%s\n", slot, seq, ev), cap);
}

// F,<ms>,<v0..v76>: 센서 mV, 행 우선
static inline int po_frame(char* out, size_t cap, uint32_t ms, const uint16_t mv[PO_SENSORS]) {
  int n = po_fit(snprintf(out, cap, "F,%lu", (unsigned long)ms), cap);
  for (size_t i = 0; n && i < PO_SENSORS; i++) {
    int k = po_fit(snprintf(out + n, cap - n, ",%u", mv[i]), cap - n);
    n = k ? n + k : 0;
  }
  if (!n || (size_t)n + 2 > cap) return 0;
  out[n++] = '\n';
  out[n] = 0;
  return n;
}

// H,<fw>,<패드 MAC>,<z0..z6>: 부팅·hello 때. z는 먹스마다 영점 mV(자가진단)
static inline int po_hello(char* out, size_t cap, const char* fw, const char* mac, const uint16_t z[PO_ZEROS]) {
  return po_fit(snprintf(out, cap, "H,%s,%s,%u,%u,%u,%u,%u,%u,%u\n", fw, mac, z[0], z[1], z[2], z[3], z[4], z[5], z[6]), cap);
}

// C,<slot>,up,<큐브 MAC> / C,<slot>,down(mac이 nullptr)
static inline int po_link(char* out, size_t cap, uint8_t slot, const char* mac) {
  return po_fit(mac ? snprintf(out, cap, "C,%u,up,%s\n", slot, mac) : snprintf(out, cap, "C,%u,down\n", slot), cap);
}

// L,<칸 1>,...: 수동 탐색 때의 연결 목록. 빈 칸은 -, MAC은 콜론을 뺀 12자리.
static inline int po_links(char* out, size_t cap, const char* const macs[], uint8_t count) {
  if (count > 6 || cap < 3) return 0;
  size_t n = 0;
  out[n++] = 'L';
  for (uint8_t i = 0; i < count; ++i) {
    if (n + 3 >= cap) return 0;
    out[n++] = ',';
    for (const char* p = macs[i] ? macs[i] : "-"; *p; ++p) {
      if (*p == ':') continue;
      if (n + 2 >= cap) return 0;
      out[n++] = *p;
    }
  }
  out[n++] = '\n';
  out[n] = 0;
  return (int)n;
}

// K,<n>: 옆 버튼 짧게 누름(모니터 바꾸기). n은 누른 횟수(uint8, 넘으면 0부터)
static inline int po_key(char* out, size_t cap, uint8_t n) { return po_fit(snprintf(out, cap, "K,%u\n", n), cap); }

// 앱이 살아 있는지: pad-usb는 포트를 열 때 한 번, 그 뒤 앱(core)이 붙어 있는 동안 1 s마다 ping 줄을 보낸다.
// ping을 한 번이라도 받은 뒤 PO_PC_QUIET_MS 동안 없으면 앱이 없는 것으로 본다(앱 종료 · PC 잠듦 · pad-usb 멈춤).
// 그동안 패드는 그림을 지우고 큐브 인식을 풀어, 패드만 켜진 채 큐브가 적외선을 켜 두고 방전하지 않게 한다.
// ping을 보내지 않는 시험 프로그램에는 걸지 않는다
constexpr uint32_t PO_PC_QUIET_MS = 5000;

struct PcWatch {
  bool armed = false, alive = true;  // alive가 false면 hello · ping 말고는 받지 않는다
  uint32_t pingMs = 0, sweepMs = 0;
  // ping 줄을 받았다. 없다가 돌아온 것이면 true(H부터 다시 맞춘다)
  bool ping(uint32_t now) {
    pingMs = now;
    armed = true;
    const bool back = !alive;
    alive = true;
    return back;
  }
  // hello 줄도 살아 있다는 신호다(H는 hello가 늘 다시 낸다): 앱이 없던 패드에서 뒤따르는 ping이 H를 또 내어
  // 붙은 칸 알림을 지우지 않게 한다. ping을 보내지 않는 시험 프로그램은 hello로 걸지 않는다
  void hello(uint32_t now) {
    if (armed) ping(now);
  }
  // loop마다. 이번에 없는 것으로 바뀌었으면 true(한 번).
  // 부호 있는 차이로 본다: now가 마지막 ping보다 조금 앞서도(loop 처음에 잰 시각) 한 바퀴 돈 값이 되지 않게
  bool lost(uint32_t now) {
    if (!armed || !alive || (int32_t)(now - pingMs) < (int32_t)PO_PC_QUIET_MS) return false;
    alive = false;
    sweepMs = now;
    return true;
  }
  // 앱이 없는 동안 PO_PC_QUIET_MS마다 true: 그 사이 다시 붙은 큐브 · 버려진 명령에도 인식 풀기가 가게 다시 보낸다
  bool again(uint32_t now) {
    if (alive || (int32_t)(now - sweepMs) < (int32_t)PO_PC_QUIET_MS) return false;
    sweepMs = now;
    return true;
  }
};

// 옆 버튼: 30 ms 떨림을 거른 뒤 1 s 전에 떼면 짧게(K 줄), 3 s 누르고 있으면 다시 시작, 1 ~ 3 s는 아무 일 없음
// 시간은 거르기 전 눌림·뗌 시각으로 잰다. 떼짐을 한 번 본 뒤에만 센다: 누른 채 다시 시작돼도 되풀이하지 않게
constexpr uint32_t PO_DEBOUNCE_MS = 30, PO_SHORT_MS = 1000, PO_HOLD_MS = 3000;

enum PadPress { PB_NONE, PB_SHORT, PB_RESTART };

struct PadButton {
  bool raw = false, down = false, armed = false, fired = false;
  uint32_t changeMs = 0, downMs = 0;
  PadPress update(uint32_t now, bool pressed) {
    if (pressed != raw) raw = pressed, changeMs = now;
    PadPress r = PB_NONE;
    if (now - changeMs >= PO_DEBOUNCE_MS) {
      if (raw != down) {
        down = raw;
        if (down) downMs = changeMs;
        else if (armed && !fired && changeMs - downMs < PO_SHORT_MS) r = PB_SHORT;
      }
      if (!down) armed = true, fired = false;
    }
    if (down && armed && !fired && now - downMs >= PO_HOLD_MS) {
      fired = true;
      r = PB_RESTART;
    }
    return r;
  }
};

// 옆 버튼을 누르면 테두리가 평소 밝기에서 두 번 부드럽게 밝아졌다 돌아온다.
// 손을 떼도 두 번을 마치고, 계속 누르고 있는 동안 되풀이하지 않는다.
struct PressBlink {
  static constexpr uint16_t PERIOD_MS = 800, BLINKS = 2;
  bool was = false, on = false;
  uint32_t at = 0;
  void step(uint32_t now, bool down) {
    if (down && !was) at = now, on = true;
    was = down;
  }
  uint8_t level(uint32_t now) {
    if (!on) return PAD_BORDER_LEVEL;
    const uint32_t since = now - at;
    if (since >= PERIOD_MS * BLINKS) {
      on = false;
      return PAD_BORDER_LEVEL;
    }
    return pad_pulse(since, PERIOD_MS, PAD_BORDER_LEVEL, PAD_BORDER_PEAK);
  }
};
