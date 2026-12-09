#include <cassert>
#include <cstdio>
#include "cube_pad_protocol.h"

int main() {
  uint8_t b[20];
  const uint8_t rows[8] = {0x18, 0x3C, 0x7E, 0xFF, 0xFF, 0x7E, 0x3C, 0x18};
  assert(cp_led(b, 255, 220, 0, true, rows) == 13 && b[0] == 0x09 && b[4] == 1 && b[5] == 0x18 && b[12] == 0x18);
  CpLed L;
  assert(cp_parse_led(b, 13, &L) && L.g == 220 && L.blink && L.rows[3] == 0xFF);
  assert(!cp_parse_led(b, 12, &L));  // 짧으면 거부
  b[0] = CMD_ICON;
  assert(!cp_parse_led(b, 13, &L));  // 종류가 다르면 거부

  assert(cp_ident(b, 200) == 2 && b[0] == CMD_IDENT && b[1] == 20);
  assert(cp_ident(b, 9999) == 2 && b[1] == 255);  // 2550 ms에서 자른다

  assert(cp_event(b, EV_DOCK, 5, 2) == 3 && b[0] == 0x8A && b[1] == 5 && b[2] == 2);

  // 원래 큐브 코드의 sendBatt와 같은 바이트(mV 빅 엔디언)
  assert(cp_batt(b, 7, 3, 3712, 85, BATT_STATE_DOCK) == 7);
  assert(b[0] == 0x87 && b[1] == 7 && b[2] == 3 && b[3] == (3712 >> 8) && b[4] == (3712 & 0xFF) && b[5] == 85 && b[6] == 1);

  // 원래 큐브 코드의 sendDial과 같은 바이트
  assert(cp_dial(b, 9, 1, 2) == 4 && b[0] == 0x88 && b[3] == 2);
  assert(cp_dial(b, 9, 1, -2) == 4 && b[3] == 0xFE && (int8_t)b[3] == -2);

  assert(cp_error(b, true) == 2 && b[0] == 0x07 && b[1] == 1);
  assert(cp_error(b, false) == 2 && b[1] == 0);

  // 큐브 윗면 밝기 단계(1~8). 범위 밖은 끝으로 자른다
  assert(cp_bright(b, 3) == 2 && b[0] == 0x0F && b[1] == 3);
  assert(cp_bright(b, 0) == 2 && b[1] == 1 && cp_bright(b, 99) == 2 && b[1] == CP_BRIGHT_STEPS);
  // 단계는 한도를 단계/8로 줄인다: 지금 최고값 8은 단계마다 정확히 1씩, 0이 되지는 않는다
  for (uint8_t k = 1; k <= 8; k++) assert(cp_bright_scale(8, k) == k);
  assert(cp_bright_scale(6, 1) == 1 && cp_bright_scale(6, 8) == 6 && cp_bright_scale(6, 4) == 3);
  assert(cp_bright_scale(536, 8) == 536 && cp_bright_scale(536, 4) == 268);

  assert(cp_accel(b, 1, 2, -120, 450) == 7 && b[0] == 0x8C && (int16_t)(b[3] | b[4] << 8) == -120 && (int16_t)(b[5] | b[6] << 8) == 450);

  assert(cp_task(b, 2) == 2 && b[0] == 0x05 && b[1] == 2);

  puts("protocol ok");
  return 0;
}
