#pragma once
// 패드 <-> PC 시리얼 줄 해석과 패드 그림 색 규칙. 순수 함수, Arduino 헤더 없음
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "cube_pad_protocol.h"
#include "pic.h"
#include "pad_ring.h"
#include "pad_light.h"

enum PadCmdKind { PC_NONE, PC_HELLO, PC_ACK, PC_UNLINK, PC_IDENT, PC_LED, PC_FRAME, PC_ERROR, PC_PING, PC_PIC, PC_PIC_DATA, PC_PIC_END, PC_PIC_CLEAR, PC_TASK, PC_RING, PC_SCAN, PC_BRIGHT, PC_ECHO, PC_CBRIGHT, PC_OTA_BEGIN, PC_OTA_DATA, PC_OTA_END, PC_OTA_ABORT, PC_BLOOM, PC_GRID };

constexpr size_t PL_CELLS = 384;  // 24 x 16

struct PadCmd {
  PadCmdKind kind;
  uint8_t slot;  // 1~6
  uint16_t ms;   // ident · echo(번호)
  bool on;       // error
  uint8_t task;  // task: 0 없음, 1 실행 중, 2 완료
  uint8_t pct;   // bright: 패드 LED 밝기 0~100(%)
  uint8_t step;  // cbright: 큐브 윗면 밝기 단계 1~8
  RingMode ring; // ring
  uint8_t row, col;  // ring: 큐브 아래 4 x 4 칸의 왼쪽 위(행 0~12, 열 0~20)
  uint8_t r1, c1;    // bloom: 끝 칸(시작은 row · col)
  int8_t zone;       // grid: 구역 0~8, -1 = 끔
  bool rest;         // grid: true면 쉼(rest), false면 이동(move)
  CpLed led;
  uint8_t scene;                 // pic 계열
  uint16_t picLen, picCrc, offset;
  uint8_t data[128];             // Y · O 줄의 조각
  uint8_t dataLen;
  uint32_t otaLen, otaOff;       // ota: Q 줄의 이미지 길이 · O 줄의 위치
  uint8_t sha[32];               // Q 줄의 이미지 SHA-256
  char cells[PL_CELLS];
};

// 한 줄(끝 개행은 있어도 없어도 된다)을 읽는다. 모양이 틀리면 false
static inline bool pl_parse(const char* line, size_t n, PadCmd* out) {
  while (n > 0 && (line[n - 1] == '\n' || line[n - 1] == '\r')) n--;
  if (n == 0) return false;
  out->kind = PC_NONE;
  if (n == 4 && memcmp(line, "scan", 4) == 0) {
    out->kind = PC_SCAN;
    return true;
  }
  if (line[0] == 'W') {
    if (n != 1 + PL_CELLS) return false;
    for (size_t i = 0; i < PL_CELLS; i++) {
      char ch = line[1 + i];
      bool ok = ch == '.' || ch == 'r' || ch == 'w' || (ch >= '1' && ch <= '6') || (ch >= 'a' && ch <= 'f') || (ch >= 'A' && ch <= 'F');
      if (!ok) return false;
      out->cells[i] = ch;
    }
    out->kind = PC_FRAME;
    return true;
  }
  if (line[0] == 'Y') {  // Y<칸><위치 4자리 16진><데이터 16진 2~256자>: 쉼표 줄 48자 제한 밖이라 따로 읽는다
    if (n < 8 || n > 6 + 256 || (n - 6) % 2) return false;
    auto hx = [](char ch) -> int {
      if (ch >= '0' && ch <= '9') return ch - '0';
      if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
      if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
      return -1;
    };
    if (line[1] < '1' || line[1] > '6') return false;
    unsigned off = 0;
    for (int i = 2; i < 6; i++) {
      int h = hx(line[i]);
      if (h < 0) return false;
      off = off << 4 | (unsigned)h;
    }
    const size_t bytes = (n - 6) / 2;
    for (size_t i = 0; i < bytes; i++) {
      int h = hx(line[6 + 2 * i]), l = hx(line[7 + 2 * i]);
      if (h < 0 || l < 0) return false;
      out->data[i] = (uint8_t)(h << 4 | l);
    }
    out->kind = PC_PIC_DATA;
    out->slot = (uint8_t)(line[1] - '0');
    out->offset = (uint16_t)off;
    out->dataLen = (uint8_t)bytes;
    return true;
  }
  if (line[0] == 'Q' || line[0] == 'O') {
    // Q<칸><길이 16진 8자리><SHA 16진 64자리>: 큐브 펌웨어 올리기 시작
    // O<칸><위치 16진 8자리><데이터 16진 2~256자>: 조각 하나(1~128바이트). 둘 다 쉼표 줄 제한 밖이라 따로 읽는다
    const bool begin = line[0] == 'Q';
    if (begin ? n != 10 + 64 : n < 12 || n > 10 + 2 * OTA_CHUNK || (n - 10) % 2) return false;
    auto hx = [](char ch) -> int {
      if (ch >= '0' && ch <= '9') return ch - '0';
      if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
      if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
      return -1;
    };
    if (line[1] < '1' || line[1] > '6') return false;
    uint32_t v = 0;
    for (int i = 2; i < 10; i++) {
      int h = hx(line[i]);
      if (h < 0) return false;
      v = v << 4 | (uint32_t)h;
    }
    const size_t bytes = (n - 10) / 2;
    uint8_t tmp[32 > OTA_CHUNK ? 32 : OTA_CHUNK];  // 끝까지 맞을 때만 out에 쓴다
    for (size_t i = 0; i < bytes; i++) {
      int h = hx(line[10 + 2 * i]), l = hx(line[11 + 2 * i]);
      if (h < 0 || l < 0) return false;
      tmp[i] = (uint8_t)(h << 4 | l);
    }
    out->slot = (uint8_t)(line[1] - '0');
    if (begin) {
      out->kind = PC_OTA_BEGIN;
      out->otaLen = v;
      memcpy(out->sha, tmp, 32);
    } else {
      out->kind = PC_OTA_DATA;
      out->otaOff = v;
      memcpy(out->data, tmp, bytes);
      out->dataLen = (uint8_t)bytes;
    }
    return true;
  }
  // 쉼표로 나눈다(조각 최대 6개, 길이 제한)
  char buf[48];
  if (n >= sizeof buf) return false;
  memcpy(buf, line, n);
  buf[n] = 0;
  const char* f[6];
  size_t nf = 0;
  f[nf++] = buf;
  for (size_t i = 0; i < n; i++)
    if (buf[i] == ',') {
      if (nf == 6) return false;
      buf[i] = 0;
      f[nf++] = buf + i + 1;
    }
  // 부호 없는 십진수(최대 maxv)
  auto num = [](const char* s, unsigned maxv, unsigned* v) {
    if (!*s) return false;
    unsigned x = 0;
    for (; *s; s++) {
      if (*s < '0' || *s > '9') return false;
      x = x * 10 + (unsigned)(*s - '0');
      if (x > maxv) return false;
    }
    *v = x;
    return true;
  };
  auto hex = [](char ch) -> int {
    if (ch >= '0' && ch <= '9') return ch - '0';
    if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
    if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
    return -1;
  };
  unsigned s = 0, v = 0;
  if (!strcmp(f[0], "hello")) {
    if (nf != 1) return false;
    out->kind = PC_HELLO;
    return true;
  }
  if (!strcmp(f[0], "ping")) {  // 앱이 살아 있다는 신호(pad_out.h PcWatch)
    if (nf != 1) return false;
    out->kind = PC_PING;
    return true;
  }
  if (!strcmp(f[0], "echo")) {  // 지연 측정: 패드가 같은 번호로 P 줄을 바로 돌려준다
    if (nf != 2 || !num(f[1], 65535, &v)) return false;
    out->kind = PC_ECHO;
    out->ms = (uint16_t)v;
    return true;
  }
  if (!strcmp(f[0], "bright")) {  // 패드 LED 밝기(%): 앱 설정 값. 100이면 원래 밝기
    if (nf != 2 || !num(f[1], 100, &v)) return false;
    out->kind = PC_BRIGHT;
    out->pct = (uint8_t)v;
    return true;
  }
  if (nf < 2 || !num(f[1], 6, &s) || s < 1) return false;
  out->slot = (uint8_t)s;
  if (!strcmp(f[0], "ack") || !strcmp(f[0], "unlink")) {
    if (nf != 2) return false;
    out->kind = f[0][0] == 'a' ? PC_ACK : PC_UNLINK;
    return true;
  }
  if (!strcmp(f[0], "task")) {
    if (nf != 3 || !num(f[2], 2, &v)) return false;
    out->kind = PC_TASK;
    out->task = (uint8_t)v;
    return true;
  }
  if (!strcmp(f[0], "ring")) {  // 칸 = 앱의 큐브 번호(둘레 색)
    unsigned r = 0, c = 0;
    if (nf == 3 && !strcmp(f[2], "off")) {
      out->ring = RING_OFF;
    } else if (nf == 5 && (!strcmp(f[2], "spin") || !strcmp(f[2], "blink")) && num(f[3], 12, &r) && num(f[4], 20, &c)) {
      out->ring = f[2][0] == 's' ? RING_SPIN : RING_BLINK;
      out->row = (uint8_t)r;
      out->col = (uint8_t)c;
    } else {
      return false;
    }
    out->kind = PC_RING;
    return true;
  }
  if (!strcmp(f[0], "bloom")) {  // bloom,<칸>,<행0>,<열0>,<행1>,<열1>: 시작 칸에서 끝 칸까지 퍼짐(행 0~15, 열 0~23)
    unsigned r0 = 0, c0 = 0, r1 = 0, c1 = 0;
    if (nf != 6 || !num(f[2], 15, &r0) || !num(f[3], 23, &c0) || !num(f[4], 15, &r1) || !num(f[5], 23, &c1)) return false;
    if (r1 < r0 || c1 < c0) return false;
    out->row = (uint8_t)r0; out->col = (uint8_t)c0;
    out->r1 = (uint8_t)r1; out->c1 = (uint8_t)c1;
    out->kind = PC_BLOOM;
    return true;
  }
  if (!strcmp(f[0], "grid")) {  // grid,<칸>,off 또는 grid,<칸>,<구역 0~8>,move|rest
    if (nf == 3 && !strcmp(f[2], "off")) {
      out->zone = -1;
      out->rest = false;
    } else if (nf == 4 && num(f[2], 8, &v) && (!strcmp(f[3], "move") || !strcmp(f[3], "rest"))) {
      out->zone = (int8_t)v;
      out->rest = f[3][0] == 'r';
    } else {
      return false;
    }
    out->kind = PC_GRID;
    return true;
  }
  if (!strcmp(f[0], "ident")) {
    if (nf != 3 || !num(f[2], 65535, &v)) return false;
    out->kind = PC_IDENT;
    out->ms = (uint16_t)v;
    return true;
  }
  if (!strcmp(f[0], "cbright")) {  // cbright,<칸>,<단계 1~8>: 그 큐브의 윗면 밝기
    if (nf != 3 || !num(f[2], 8, &v) || v < 1) return false;
    out->kind = PC_CBRIGHT;
    out->step = (uint8_t)v;
    return true;
  }
  if (!strcmp(f[0], "error")) {
    if (nf != 3 || !num(f[2], 1, &v)) return false;
    out->kind = PC_ERROR;
    out->on = v == 1;
    return true;
  }
  if (!strcmp(f[0], "led")) {
    if (nf != 5 || strlen(f[2]) != 6 || strlen(f[4]) != 16 || !num(f[3], 1, &v)) return false;
    uint8_t rgb[3], rows[8];
    for (int i = 0; i < 6; i++) {
      int h = hex(f[2][i]);
      if (h < 0) return false;
      if (i % 2 == 0) rgb[i / 2] = (uint8_t)(h << 4); else rgb[i / 2] |= (uint8_t)h;
    }
    for (int i = 0; i < 16; i++) {
      int h = hex(f[4][i]);
      if (h < 0) return false;
      if (i % 2 == 0) rows[i / 2] = (uint8_t)(h << 4); else rows[i / 2] |= (uint8_t)h;
    }
    out->led.r = rgb[0]; out->led.g = rgb[1]; out->led.b = rgb[2];
    out->led.blink = v == 1;
    memcpy(out->led.rows, rows, 8);
    out->kind = PC_LED;
    return true;
  }
  if (!strcmp(f[0], "pic") || !strcmp(f[0], "pice") || !strcmp(f[0], "picx")) {
    const bool begin = f[0][3] == 0;
    const bool clear = f[0][3] == 'x';
    if (nf != (begin ? 5u : 3u) || !num(f[2], 255, &v)) return false;
    if (pic_scene_index((uint8_t)v) < 0 && !(clear && v == SCENE_ALL)) return false;
    out->scene = (uint8_t)v;
    if (begin) {
      unsigned len = 0, crc = 0;
      if (!num(f[3], PIC_MAX, &len) || len < 1 || strlen(f[4]) != 4) return false;
      for (int i = 0; i < 4; i++) {
        int h = hex(f[4][i]);
        if (h < 0) return false;
        crc = crc << 4 | (unsigned)h;
      }
      out->picLen = (uint16_t)len;
      out->picCrc = (uint16_t)crc;
    }
    out->kind = begin ? PC_PIC : clear ? PC_PIC_CLEAR : PC_PIC_END;
    return true;
  }
  if (!strcmp(f[0], "otae") || !strcmp(f[0], "otax")) {  // otae: 다 보냄, otax: 올리기 중단
    if (nf != 2) return false;
    out->kind = f[0][3] == 'e' ? PC_OTA_END : PC_OTA_ABORT;
    return true;
  }
  return false;
}

// 패드 그림 한 칸의 색. ms는 깜빡임 기준 시각, level은 밝기(255 = 전체)
// 1~6은 고정색, a~f·w는 느린 숨쉬기, A~F는 빠른 숨쉬기, r은 빨강 알림이다.
static inline void pl_cell_color(char code, uint32_t ms, uint8_t level, uint8_t rgb[3]) {
  static const uint8_t PAL[6][3] = {{0x7c, 0x5c, 0xff}, {0x12, 0xb5, 0xd6}, {0xf0, 0x45, 0x7a},
                                    {0xff, 0x8a, 0x1f}, {0x22, 0xc5, 0x5e}, {0xea, 0xb3, 0x08}};
  rgb[0] = rgb[1] = rgb[2] = 0;
  uint8_t base[3];
  uint16_t period = 0;  // 0이면 계속 켜 둔다
  if (code >= '1' && code <= '6') memcpy(base, PAL[code - '1'], 3);
  else if (code >= 'a' && code <= 'f') { memcpy(base, PAL[code - 'a'], 3); period = 1600; }
  else if (code >= 'A' && code <= 'F') { memcpy(base, PAL[code - 'A'], 3); period = 800; }
  else if (code == 'r') { base[0] = 255; base[1] = base[2] = 0; period = 1000; }
  else if (code == 'w') { base[0] = base[1] = base[2] = 255; period = 1600; }
  else return;
  if (period) level = pad_pulse(ms, period, (level + 2) / 4, (3 * level + 2) / 4);
  for (int i = 0; i < 3; i++) rgb[i] = (uint8_t)((base[i] * (uint32_t)level) / 255);
}
