#pragma once
// 큐브 LED 그림(여러 색 · 여러 장)의 바이트 모양, 검사, 읽기. 큐브와 패드가 같이 쓰는 순수 함수(Arduino 헤더 없음)
#include <stdint.h>

constexpr uint16_t PIC_MAX = 593;  // 4 + 3 * 15 + 2 * 16 + 32 * 16
constexpr uint8_t PIC_MAX_COLORS = 15, PIC_MAX_FRAMES = 16, PIC_VERSION = 1, PIC_FLAG_LOOP = 0x01;

// 그림 올리기 결과. 큐브와 패드가 같은 번호를 쓴다
enum : uint8_t { PIC_OK = 0, PIC_BAD_CRC = 1, PIC_BAD_FORMAT = 2, PIC_STORE_FAIL = 3, PIC_CUT = 4, PIC_GONE = 9 };

// 장면 번호는 시안 GIF 번호와 같고 한 번 정하면 바꾸지 않는다
constexpr uint8_t SCENE_LIVE = 0, SCENE_BOOT = 1, SCENE_WAKING = 2, SCENE_OFFLINE_AIR = 3, SCENE_OFFLINE_DOWN = 4,
                  SCENE_LINKED = 5, SCENE_UNASSIGNED = 6, SCENE_SEARCHING = 8, SCENE_LIFTED = 9, SCENE_LOST = 10,
                  SCENE_DIAL_L1 = 11, SCENE_DIAL_L2 = 12, SCENE_DIAL_R1 = 13, SCENE_DIAL_R2 = 14,
                  SCENE_SLEEP = 22, SCENE_ERROR = 23, SCENE_SENSOR = 24, SCENE_SHAKE = 25, SCENE_PUT = 26,
                  SCENE_TOUCH1 = 30, SCENE_TOUCH2 = 31, SCENE_TOUCH3 = 32,
                  SCENE_AIR1 = 33, SCENE_AIR2 = 34, SCENE_AIR3 = 35,  // 공중에서 이어 두드린 2 · 3 · 4번째
                  SCENE_BATT1 = 40,  // 40~44 = 배터리 1~5칸
                  SCENE_ALL = 255;   // 지우기 명령에서만 쓴다
constexpr uint8_t PIC_SCENES = 30;   // 저장하는 장면 수(번호 0은 저장하지 않는 지금 그림이라 표에는 있다)

// 저장 표 칸(0~29, 번호 순). 표에 없는 번호와 255는 -1
static inline int pic_scene_index(uint8_t id) {
  if (id <= 6) return id;
  if (id >= 8 && id <= 14) return id - 1;
  if (id >= 22 && id <= 26) return id - 8;
  if (id >= 30 && id <= 35) return id - 11;
  if (id >= 40 && id <= 44) return id - 15;
  return -1;
}

// CRC-16/CCITT-FALSE: 다항식 0x1021, 처음 0xFFFF, 반사 없음, 끝 XOR 없음
static inline uint16_t pic_crc16(const uint8_t* d, uint16_t n) {
  uint16_t crc = 0xFFFF;
  for (uint16_t i = 0; i < n; i++) {
    crc ^= (uint16_t)d[i] << 8;
    for (uint8_t b = 0; b < 8; b++) crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
  }
  return crc;
}

// 검사를 지난 그림을 가리키는 보기. 바이트를 복사하지 않으니 원본이 살아 있는 동안만 쓴다
struct PicView { uint8_t flags, colors, frames; const uint8_t* palette; const uint8_t* durations; const uint8_t* pixels; };

static inline bool pic_parse(const uint8_t* d, uint16_t n, PicView* out) {
  if (n < 4 || n > PIC_MAX) return false;
  if (d[0] != PIC_VERSION || (d[1] & ~PIC_FLAG_LOOP)) return false;
  uint8_t c = d[2], m = d[3];
  if (c < 1 || c > PIC_MAX_COLORS || m < 1 || m > PIC_MAX_FRAMES) return false;
  if ((uint16_t)(4 + 3 * c + 2 * m + 32 * m) != n) return false;
  const uint8_t* dur = d + 4 + 3 * c;
  const uint8_t* px = dur + 2 * m;
  for (uint8_t i = 0; i < m; i++)
    if (dur[2 * i] == 0 && dur[2 * i + 1] == 0) return false;
  for (uint16_t i = 0; i < 32u * m; i++)
    if ((px[i] >> 4) > c || (px[i] & 0x0F) > c) return false;
  out->flags = d[1]; out->colors = c; out->frames = m;
  out->palette = d + 4; out->durations = dur; out->pixels = px;
  return true;
}

static inline uint16_t pic_frame_ms(const PicView& v, uint8_t frame) {
  return (uint16_t)(v.durations[2 * frame] | (v.durations[2 * frame + 1] << 8));
}

static inline uint32_t pic_total_ms(const PicView& v) {
  uint32_t t = 0;
  for (uint8_t i = 0; i < v.frames; i++) t += pic_frame_ms(v, i);
  return t;
}

// 되풀이면 전체 시간의 나머지로, 아니면 끝난 뒤 마지막 장에 멈춘다
static inline uint8_t pic_frame_at(const PicView& v, uint32_t elapsedMs) {
  uint32_t total = pic_total_ms(v);
  if (v.flags & PIC_FLAG_LOOP) elapsedMs %= total;
  else if (elapsedMs >= total) return v.frames - 1;
  for (uint8_t i = 0; i < v.frames; i++) {
    uint16_t ms = pic_frame_ms(v, i);
    if (elapsedMs < ms) return i;
    elapsedMs -= ms;
  }
  return v.frames - 1;
}

// 칸 0~63(행 우선)의 색 번호 0~15. 한 바이트에 두 칸이고 앞 칸이 높은 4비트
static inline uint8_t pic_pixel(const PicView& v, uint8_t frame, uint8_t cell) {
  uint8_t b = v.pixels[32 * frame + (cell >> 1)];
  return (cell & 1) ? (b & 0x0F) : (b >> 4);
}

// 색 번호 1~colors를 0xRRGGBB로
static inline uint32_t pic_color(const PicView& v, uint8_t index) {
  const uint8_t* p = v.palette + 3 * (index - 1);
  return ((uint32_t)p[0] << 16) | ((uint32_t)p[1] << 8) | p[2];
}
