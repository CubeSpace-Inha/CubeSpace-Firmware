#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
#include "pad_out.h"

static std::string S(const char* b, int n) { return n > 0 ? std::string(b, (size_t)n) : std::string(); }

int main() {
  {  // 큐브 적외선 표시: 빛 봉우리마다 LED 4 × 4칸 하나
    const auto lit = [](const IrSeen& s, int k0, int i0) {  // 켜진 칸이 (k0, i0)에서 시작하는 4 × 4뿐인가
      for (int k = 0; k < 16; k++)
        for (int i = 0; i < 24; i++)
          if (s.led[k * 24 + i] != (k >= k0 && k < k0 + 4 && i >= i0 && i < i0 + 4)) return false;
      return true;
    };
    const auto count = [](const IrSeen& s) {
      int n = 0;
      for (bool on : s.led) n += on;
      return n;
    };
    // 주변광 200 mV 위에 큐브 빛 하나를 (행 y, 열 x) 자리(센서 칸 단위)에 얹는다: 봉우리 800 mV, v^-1/2가 거리의 2차식
    const auto ambient = [](uint16_t mv[PO_SENSORS]) {
      for (size_t i = 0; i < PO_SENSORS; i++) mv[i] = 200;
    };
    const auto light = [](uint16_t mv[PO_SENSORS], float y, float x) {
      for (int r = 0; r < 7; r++)
        for (int c = 0; c < 11; c++) {
          const float q = 1 + ((r - y) * (r - y) + (c - x) * (c - x)) / 0.6f;
          mv[r * 11 + c] += (uint16_t)(800 / (q * q));
        }
    };
    uint16_t mv[PO_SENSORS];
    IrSeen s;
    ambient(mv);
    s.update(mv);
    assert(count(s) == 0);  // 주변광만: 아무것도 안 켜진다
    light(mv, 3, 5);        // 센서 (3, 5) 바로 위: 그 센서가 가운데인 4 × 4(센서는 LED 줄 7 · 8, 열 11 · 12 사이)
    s.update(mv);
    assert(lit(s, 6, 10));
    ambient(mv), light(mv, 3, 5.4f);  // 센서 사이: LED 한 칸 옮긴다
    s.update(mv);
    assert(lit(s, 6, 11));
    ambient(mv), light(mv, 3.4f, 5);
    s.update(mv);
    assert(lit(s, 7, 10));
    ambient(mv), light(mv, 0, 0);  // 모서리 센서: 판 안에 머문다
    s.update(mv);
    assert(lit(s, 0, 0));
    ambient(mv), light(mv, 6, 10);
    s.update(mv);
    assert(lit(s, 12, 20));
    // 실물 기록: 센서 하나만 1810 mV, 이웃은 잡음 몇 mV. 잡음이 달라져도 4 × 4가 흔들리지 않는다
    for (int noise = 0; noise <= 14; noise += 7) {
      for (size_t i = 0; i < PO_SENSORS; i++) mv[i] = (uint16_t)((i * 5 + noise) % 15);
      mv[3 * 11 + 8] = 1810, mv[3 * 11 + 7] = (uint16_t)noise;
      s.update(mv);
      assert(lit(s, 6, 16));
    }
    ambient(mv), light(mv, 1, 2), light(mv, 1, 4);  // 붙어 놓인 큐브 둘(35 mm = 센서 두 칸): 4 × 4 둘
    s.update(mv);
    assert(count(s) == 32 && s.led[2 * 24 + 4] && s.led[5 * 24 + 7] && s.led[2 * 24 + 8] && s.led[5 * 24 + 11]);
    // 약한 빛: 바닥보다 200 mV 높아야 켜지고, 켜진 뒤에는 120 mV 아래로 내려가야 꺼진다
    IrSeen w;
    ambient(mv), mv[38] = 380;
    w.update(mv);
    assert(count(w) == 0);
    mv[38] = 420;
    w.update(mv);
    assert(count(w) == 16);
    mv[38] = 330;
    w.update(mv);
    assert(count(w) == 16);
    mv[38] = 300;
    w.update(mv);
    assert(count(w) == 0);
  }

  {  // 옆 버튼 테두리는 평소 밝기에서 시작해 두 번 부드럽게 밝아진 뒤 돌아온다.
    PressBlink k;
    const uint32_t start = UINT32_MAX - 300;
    assert(k.level(start) == 16);
    k.step(start, true);
    int previous = k.level(start);
    for (uint32_t t = 50; t <= 1600; t += 50) {
      k.step(start + t, true);
      int level = k.level(start + t);
      assert(level >= 16 && level <= 22 && abs(level - previous) <= 2);
      if (t % 800 == 400) assert(level == 22);
      if (t % 800 == 0) assert(level == 16);
      previous = level;
    }
    assert(k.level(start + 2000) == 16);  // 길게 눌러도 두 번만
    k.step(3000, false); k.step(3100, true); k.step(3200, false);
    assert(k.level(3500) == 22 && k.level(4700) == 16);  // 짧게 눌러도 끝까지
  }

  {  // 패드를 180° 돌려 쓸 때: 행 우선 격자는 순서를 거꾸로 하면 (행, 열) → (끝 행 − 행, 끝 열 − 열)
    uint16_t mv[PO_SENSORS];
    for (size_t i = 0; i < PO_SENSORS; i++) mv[i] = (uint16_t)i;
    po_rotate180(mv, PO_SENSORS);
    assert(mv[0] == 6 * 11 + 10 && mv[76] == 0 && mv[38] == 38);  // 먼 쪽 왼쪽 ↔ 가까운 쪽 오른쪽, 한가운데는 그대로
    assert(mv[2 * 11 + 3] == (6 - 2) * 11 + (10 - 3));
    char pic[384];
    for (int i = 0; i < 384; i++) pic[i] = '.';
    pic[0 * 24 + 5] = '1';  // 그림 첫 줄(화면 위) 여섯째 칸
    po_rotate180(pic, sizeof pic);
    assert(pic[15 * 24 + 18] == '1' && pic[0 * 24 + 5] == '.');  // 판에서는 끝 줄, 오른쪽에서 여섯째 칸
  }

  char b[PO_LINE_MAX];
  uint8_t p[8];

  // 큐브 알림 → 줄. 칸 번호는 패킷의 slot(배정 전이면 0)이 아니라 패드가 아는 칸이다
  int n = po_notify(b, sizeof b, 3, p, cp_event(p, EV_PLACED, 7, 0), 0);
  assert(S(b, n) == "E,3,7,placed\n");
  struct { uint8_t t; const char* name; } evs[] = {{EV_REMOVED, "removed"}, {EV_TAP2, "tap2"}, {EV_TAP3, "tap3"},
                                                  {EV_DOCK, "dock"}, {EV_LOWBATT, "lowbatt"}, {EV_SLEEP, "sleep"}};
  for (auto& e : evs) {
    n = po_notify(b, sizeof b, 6, p, cp_event(p, e.t, 255, 6), 0);
    assert(S(b, n) == std::string("E,6,255,") + e.name + "\n");
  }
  // 쓰지 않는 번호와 짧은 패킷은 버린다
  n = po_notify(b, sizeof b, 1, p, cp_event(p, EV_TAP1, 4, 1), 0);  // 한 번 두드림
  assert(S(b, n) == "E,1,4,tap1\n");
  assert(po_notify(b, sizeof b, 1, p, cp_event(p, EV_TURN_R, 1, 1), 0) == 0);
  assert(po_notify(b, sizeof b, 1, p, 2, 0) == 0);
  // 다이얼 단계는 부호 있는 수
  n = po_notify(b, sizeof b, 2, p, cp_dial(p, 9, 2, -2), 0);
  assert(S(b, n) == "D,2,9,-2\n");
  n = po_notify(b, sizeof b, 2, p, cp_dial(p, 10, 2, 1), 0);
  assert(S(b, n) == "D,2,10,1\n");
  assert(po_notify(b, sizeof b, 2, p, 3, 0) == 0);  // 단계 바이트가 없음
  // 배터리: mV는 빅 엔디언
  n = po_notify(b, sizeof b, 4, p, cp_batt(p, 12, 4, 3987, 81, BATT_STATE_DOCK), 0);
  assert(S(b, n) == "B,4,12,3987,81,1\n");
  assert(po_notify(b, sizeof b, 4, p, 6, 0) == 0);
  // 가속도: 리틀 엔디언 mg, 앞에 패드가 받은 시각
  n = po_notify(b, sizeof b, 5, p, cp_accel(p, 200, 5, -1234, 567), 123456);
  assert(S(b, n) == "A,123456,5,200,-1234,567\n");
  assert(po_notify(b, sizeof b, 5, p, 6, 0) == 0);
  assert(po_notify(b, sizeof b, 1, p, cp_event(p, EV_PLACED, 1, 1), 0) > 0);
  assert(po_notify(b, 5, 1, p, cp_event(p, EV_PLACED, 1, 1), 0) == 0);  // 자리가 모자라면 0

  // 펌웨어 올리기 보고: U 줄(단계 · 값), O 줄(위치는 10진)
  assert(S(b, po_ota_ev(b, sizeof b, 3, OTA_PROGRESS, 4096)) == "U,3,2,4096\n");
  assert(S(b, po_ota_ack(b, sizeof b, 1, 256, true)) == "O,1,256,1\n");
  assert(S(b, po_ota_ack(b, sizeof b, 1, 256, false)) == "O,1,256,0\n");
  assert(po_ota_ev(b, 5, 3, OTA_PROGRESS, 4096) == 0);  // 자리가 모자라면 0
  n = po_notify(b, sizeof b, 4, p, cp_ota_ev(p, 9, 0, OTA_FAIL, OTA_E_HASH), 0);  // 패킷 slot은 쓰지 않는다
  assert(S(b, n) == "U,4,5,7\n");
  assert(po_notify(b, sizeof b, 4, p, cp_ota_ev(p, 9, 0, OTA_DONE, 0xAC920), 0, false) > 0);  // 끊겨도 전한다
  assert(po_notify(b, sizeof b, 4, p, 7, 0) == 0);  // 8바이트가 아니면 버린다

  // V 줄: 빌드 해시 16 hex 소문자
  const uint8_t vh[8] = {1, 2, 3, 4, 5, 6, 7, 8}, vx[8] = {0xAB, 0xCD, 0xEF, 0, 0xFF, 0x10, 0x0A, 0xF0};
  assert(S(b, po_version(b, sizeof b, 0, vh)) == "V,0,0102030405060708\n");
  assert(S(b, po_version(b, sizeof b, 6, vx)) == "V,6,abcdef00ff100af0\n");
  assert(po_version(b, 10, 0, vh) == 0);  // 자리가 모자라면 0
  n = po_notify(b, sizeof b, 3, p, cp_version(p, 4, 0, vh), 0);  // 패킷 slot은 쓰지 않는다
  assert(S(b, n) == "V,3,0102030405060708\n");
  assert(po_notify(b, sizeof b, 3, p, cp_version(p, 4, 0, vh), 0, false) > 0);  // 끊겨도 전한다
  assert(po_notify(b, sizeof b, 3, p, 10, 0) == 0);  // 11바이트가 아니면 버린다

  // F 줄: 77개 mV, 행 우선
  uint16_t mv[PO_SENSORS];
  for (size_t i = 0; i < PO_SENSORS; i++) mv[i] = (uint16_t)(i * 20);
  n = po_frame(b, sizeof b, 4294967295u, mv);
  std::string f = S(b, n);
  assert(f.rfind("F,4294967295,0,20,40,", 0) == 0);
  assert(f.size() >= 4 && f.substr(f.size() - 6) == ",1520\n");
  size_t commas = 0;
  for (char ch : f) commas += ch == ',';
  assert(commas == 1 + PO_SENSORS);
  for (size_t i = 0; i < PO_SENSORS; i++) mv[i] = 65535;  // 가장 긴 줄도 들어간다
  assert(po_frame(b, sizeof b, 4294967295u, mv) > 0);
  assert(po_frame(b, 100, 0, mv) == 0);

  // H 줄: 앱 lines.ts는 쉼표로 나눈 조각 10개를 기대한다
  uint16_t z[7] = {0, 1, 2, 3, 4, 5, 30};
  n = po_hello(b, sizeof b, "pad-1", "aa:bb:cc:dd:ee:ff", z);
  assert(S(b, n) == "H,pad-1,aa:bb:cc:dd:ee:ff,0,1,2,3,4,5,30\n");

  n = po_link(b, sizeof b, 2, "11:22:33:44:55:66");
  assert(S(b, n) == "C,2,up,11:22:33:44:55:66\n");
  n = po_link(b, sizeof b, 2, nullptr);
  assert(S(b, n) == "C,2,down\n");

  // L은 빈 칸을 유지하고, 여섯 칸이 모두 연결돼도 개행을 포함해 80바이트다.
  const char* macs[] = {"ab:cd:00:01:02:03", nullptr, "11:22:33:44:55:66", nullptr, nullptr, nullptr};
  assert(S(b, po_links(b, sizeof b, macs, 3)) == "L,abcd00010203,-,112233445566\n");
  assert(S(b, po_links(b, sizeof b, macs, 0)) == "L\n");
  for (auto& mac : macs) mac = "11:22:33:44:55:66";
  assert(po_links(b, 81, macs, 6) == 80 && b[79] == '\n' && b[80] == 0);
  assert(po_links(b, 80, macs, 6) == 0);

  // 옆 버튼 K 줄
  n = po_key(b, sizeof b, 255);
  assert(S(b, n) == "K,255\n");

  // 옆 버튼: 30 ms 떨림 거름. 1 s 전에 떼면 짧게(K 줄), 3 s 누르면 다시 시작, 1 ~ 3 s는 아무 일 없음
  PadButton k;
  assert(k.update(0, false) == PB_NONE);
  assert(k.update(40, false) == PB_NONE);    // 떼짐 확정 → 이제 센다
  assert(k.update(100, true) == PB_NONE);
  assert(k.update(130, true) == PB_NONE);    // 눌림 확정(누른 시각 100)
  assert(k.update(500, false) == PB_NONE);
  assert(k.update(530, false) == PB_SHORT);  // 400 ms 누름
  assert(k.update(600, false) == PB_NONE);   // 한 번만
  assert(k.update(1000, true) == PB_NONE);   // 떨림: 확정 전에 떼짐
  assert(k.update(1010, false) == PB_NONE);
  assert(k.update(1100, false) == PB_NONE);
  assert(k.update(2000, true) == PB_NONE);
  assert(k.update(2030, true) == PB_NONE);
  assert(k.update(3200, false) == PB_NONE);
  assert(k.update(3230, false) == PB_NONE);  // 1200 ms: 아무 일 없음
  assert(k.update(4000, true) == PB_NONE);
  assert(k.update(4030, true) == PB_NONE);
  assert(k.update(6999, true) == PB_NONE);
  assert(k.update(7000, true) == PB_RESTART);  // 누른 때부터 3000 ms
  assert(k.update(7100, true) == PB_NONE);     // 한 번만
  assert(k.update(7500, false) == PB_NONE);
  assert(k.update(7530, false) == PB_NONE);    // 다시 시작 뒤 뗌은 짧게가 아니다
  // 999 ms는 짧게, 1000 ms는 아님
  assert(k.update(8000, true) == PB_NONE);
  assert(k.update(8030, true) == PB_NONE);
  assert(k.update(8999, false) == PB_NONE);
  assert(k.update(9029, false) == PB_SHORT);
  assert(k.update(10000, true) == PB_NONE);
  assert(k.update(10030, true) == PB_NONE);
  assert(k.update(11000, false) == PB_NONE);
  assert(k.update(11030, false) == PB_NONE);
  // 눌림 중 짧은 튐(30 ms 안)은 누름을 끊지 않는다
  assert(k.update(12000, true) == PB_NONE);
  assert(k.update(12030, true) == PB_NONE);
  assert(k.update(13000, false) == PB_NONE);
  assert(k.update(13010, true) == PB_NONE);
  assert(k.update(14999, true) == PB_NONE);
  assert(k.update(15000, true) == PB_RESTART);

  // 누른 채 켜짐(다시 시작 직후): 떼기 전에는 짧게도 다시 시작도 세지 않는다
  PadButton b2;
  assert(b2.update(0, true) == PB_NONE);
  assert(b2.update(30, true) == PB_NONE);
  assert(b2.update(3030, true) == PB_NONE);
  assert(b2.update(5000, false) == PB_NONE);
  assert(b2.update(5030, false) == PB_NONE);   // 첫 뗌은 짧게가 아니다
  assert(b2.update(6000, true) == PB_NONE);
  assert(b2.update(6030, true) == PB_NONE);
  assert(b2.update(9000, true) == PB_RESTART);

  // 앱이 살아 있는지: ping을 한 번도 안 보낸 PC(시험 프로그램)는 끊김으로 보지 않는다. 받은 뒤 5 s 동안 없으면 한 번 끊김, 다시 오면 돌아옴
  PcWatch w;
  assert(w.alive && !w.lost(100000));
  assert(!w.ping(1000));             // 첫 ping은 돌아온 것이 아니다
  assert(!w.lost(5999));
  assert(w.lost(6000) && !w.alive);  // 5 s
  assert(!w.lost(7000));             // 한 번만
  assert(w.ping(9000) && w.alive);   // 돌아옴: H부터 다시 맞춘다
  assert(!w.ping(10000));
  assert(!w.lost(14999) && w.lost(15000));

  // loop 처음에 잰 시각이 그 뒤 받은 ping보다 앞서도 끊김이 아니다(부호 없는 뺄셈이 한 바퀴 돌지 않게)
  PcWatch v;
  v.ping(1001);
  assert(!v.lost(1000));
  assert(v.lost(6001));
  // 앱이 없는 동안 5 s마다 인식 풀기를 다시 보낸다(그 사이 다시 붙은 큐브 · 버려진 명령). 돌아오면 그만
  assert(!v.again(6002) && !v.again(11000) && v.again(11001));
  assert(!v.again(11002));
  v.ping(12000);
  assert(!v.again(20000));
  // hello도 살아 있다는 신호: 앱이 없던 패드에 hello 다음 ping이 와도 H를 두 번 내지 않는다(두 번째가 붙은 칸 알림을 지운다)
  PcWatch h;
  h.ping(0);
  assert(h.lost(5000));
  h.hello(6000);
  assert(h.alive && !h.ping(6001));
  assert(!h.lost(11000) && h.lost(11001));
  PcWatch u;  // ping 없이 hello만 보내는 시험 프로그램은 걸지 않는다
  u.hello(0);
  assert(!u.armed && u.alive && !u.lost(100000));

  {  // 그림 올리기 결과: G,<칸>,<장면>,<결과>
    char b[64];
    const uint8_t r[] = {EV_PIC, 5, 2, 6, 0};
    assert(S(b, po_notify(b, sizeof b, 2, r, sizeof r, 0)) == "G,2,6,0\n");
    assert(po_notify(b, sizeof b, 2, r, 4, 0) == 0);
    assert(S(b, po_pic_result(b, sizeof b, 3, 6, 9)) == "G,3,6,9\n");
  }

  {  // USB가 밀린 사이 떠난 큐브의 이동·조작으로 창이 다시 움직이지 않아야 한다
    char b[96];
    uint8_t p[7] = {};
    const uint8_t actions[] = {EV_ACCEL, EV_PLACED, EV_TAP1, EV_TAP2, EV_TAP3, EV_DIAL};
    for (auto kind : actions) {
      p[0] = kind;
      p[3] = 1;
      assert(po_notify(b, sizeof b, 2, p, sizeof p, 50, false) == 0);
      assert(po_notify(b, sizeof b, 2, p, sizeof p, 50, true) > 0);
    }
    p[0] = EV_DIAL; p[3] = 0;
    assert(po_notify(b, sizeof b, 2, p, sizeof p, 50, false) > 0);
    const uint8_t finalEvents[] = {EV_REMOVED, EV_SLEEP, EV_DOCK, EV_PIC, EV_LOWBATT};
    for (auto kind : finalEvents) {
      p[0] = kind;
      assert(po_notify(b, sizeof b, 2, p, sizeof p, 50, false) > 0);
    }
  }

  printf("test_pad_out ok\n");
  return 0;
}
