// 그림 모양 · CRC · 장면 번호 · BLE 패킷 시험
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "pic.h"
#include "cube_pad_protocol.h"

// 2색 · 2장 그림: 칸 0 = 색 1(첫 장), 칸 63 = 색 2(둘째 장), 시간 100 · 300
static uint16_t make_pic(uint8_t* b, uint8_t flags) {
  memset(b, 0, 600);
  b[0] = 1; b[1] = flags; b[2] = 2; b[3] = 2;
  b[4] = 255; b[5] = 0; b[6] = 0;      // 색 1 = 빨강
  b[7] = 0x10; b[8] = 0x20; b[9] = 0x30;  // 색 2
  b[10] = 100; b[11] = 0; b[12] = 0x2C; b[13] = 0x01;  // 100 ms, 300 ms
  b[14] = 0x10;                        // 첫 장 칸 0 = 1
  b[14 + 32 + 31] = 0x02;              // 둘째 장 칸 63 = 2
  return 14 + 64;
}

static void test_crc16() {
  assert(pic_crc16((const uint8_t*)"123456789", 9) == 0x29B1);
}

static void test_pic_parse_ok() {
  uint8_t b[600];
  uint16_t n = make_pic(b, 1);
  PicView v;
  assert(pic_parse(b, n, &v));
  assert(pic_pixel(v, 0, 0) == 1 && pic_pixel(v, 0, 1) == 0);
  assert(pic_pixel(v, 1, 63) == 2 && pic_pixel(v, 1, 62) == 0);
  assert(pic_color(v, 1) == 0xFF0000 && pic_color(v, 2) == 0x102030);
  assert(pic_total_ms(v) == 400);
  assert(pic_frame_at(v, 99) == 0 && pic_frame_at(v, 100) == 1 && pic_frame_at(v, 399) == 1);
  assert(pic_frame_at(v, 450) == 0);  // 되풀이
  n = make_pic(b, 0);
  assert(pic_parse(b, n, &v));
  assert(pic_frame_at(v, 10000) == 1);  // 한 번 돌고 마지막 장
}

static void test_pic_parse_rejects() {
  uint8_t b[700];
  PicView v;
  uint16_t n = make_pic(b, 1);
  assert(pic_parse(b, n, &v));
  assert(!pic_parse(b, n - 1, &v));  // 1 모자람
  assert(!pic_parse(b, n + 1, &v));  // 1 남음
  auto bad = [&](int idx, uint8_t val) {
    uint8_t c[700]; uint16_t m = make_pic(c, 1); c[idx] = val; return pic_parse(c, m, &v);
  };
  assert(!bad(0, 2));     // 판
  assert(!bad(1, 0x02));  // 깃발 다른 비트
  assert(!bad(1, 0x03));
  assert(!bad(2, 0));     // 색 0
  assert(!bad(2, 16));    // 색 16
  assert(!bad(3, 0));     // 장 0
  assert(!bad(3, 17));    // 장 17
  {  // 시간 0
    uint8_t c[700]; uint16_t m = make_pic(c, 1); c[10] = 0; c[11] = 0;
    assert(!pic_parse(c, m, &v));
  }
  assert(!bad(14, 0x30));  // 칸 값 3 > 색 수 2
  assert(!bad(14, 0x03));  // 낮은 4비트도 본다
  {  // 593 초과: 색 15 · 장 16이면 593이 최대, 길이만 늘린 것은 거짓
    uint8_t c[700]; memset(c, 0, sizeof c);
    c[0] = 1; c[2] = 15; c[3] = 16;
    for (int i = 0; i < 16; i++) c[4 + 45 + 2 * i] = 1;
    assert(pic_parse(c, 593, &v));
    assert(!pic_parse(c, 594, &v));
  }
}

static void test_scene_index() {
  const int in[] = {0, 1, 6, 7, 8, 14, 22, 24, 25, 26, 27, 30, 32, 33, 35, 36, 40, 44, 45, 255};
  const int want[] = {0, 1, 6, -1, 7, 13, 14, 16, 17, 18, -1, 19, 21, 22, 24, -1, 25, 29, -1, -1};
  for (unsigned i = 0; i < sizeof in / sizeof in[0]; i++) assert(pic_scene_index((uint8_t)in[i]) == want[i]);
  assert(PIC_SCENES == 30);
}

static void test_pic_packets() {
  uint8_t b[20];
  assert(cp_pic_begin(b, 5, 0x0251, 0xBEEF) == 6);
  assert(b[0] == 0x0A && b[1] == 5 && b[2] == 0x51 && b[3] == 0x02 && b[4] == 0xEF && b[5] == 0xBE);
  uint8_t d[17];
  for (int i = 0; i < 17; i++) d[i] = (uint8_t)(i + 1);
  assert(cp_pic_data(b, 0x0123, d, 17) == 20);
  assert(b[0] == 0x0B && b[1] == 0x23 && b[2] == 0x01 && b[3] == 1 && b[19] == 17);
  assert(cp_pic_end(b, 9) == 2 && b[0] == 0x0C && b[1] == 9);
  assert(cp_pic_clear(b, 255) == 2 && b[0] == 0x0D && b[1] == 255);
  assert(cp_pic_result(b, 7, 2, 30, PIC_BAD_CRC) == 5);
  assert(b[0] == 0x8E && b[1] == 7 && b[2] == 2 && b[3] == 30 && b[4] == 1);
}

int main() {
  test_crc16();
  test_pic_parse_ok();
  test_pic_parse_rejects();
  test_scene_index();
  test_pic_packets();
  puts("pic OK");
  return 0;
}
