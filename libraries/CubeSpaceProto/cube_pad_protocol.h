#pragma once
// 큐브 <-> 패드 BLE 프로토콜
// 이 헤더는 cube_fw와 pad_fw가 함께 쓰는 유일한 원본이다(둘 다 --libraries libraries로 빌드)
// 설계 문서: Obsidian 09_장치_동작_기능/큐브-패드_연결_설계.md
#include <stdint.h>

// 큐브가 GATT 서버(주변기기), 패드가 클라이언트(중앙)다. 패드가 서비스 UUID로 큐브를 찾아 최대 4개까지 연결한다
#define CP_SERVICE_UUID "5c1b0000-7a2e-4f1c-9d3b-2f6a8e4b1c00"
#define CP_RX_UUID "5c1b0001-7a2e-4f1c-9d3b-2f6a8e4b1c00"  // 패드 -> 큐브 (write)
#define CP_TX_UUID "5c1b0002-7a2e-4f1c-9d3b-2f6a8e4b1c00"  // 큐브 -> 패드 (notify)

// 패드 -> 큐브. 첫 바이트가 종류다
enum : uint8_t {
  CMD_ASSIGN = 0x01,  // [01][slot]        슬롯(1~4) 배정. 큐브가 이미 놓여 있으면 PLACED를 다시 보내고, 책상 5 s로 끈 적외선을 다시 켠다
  CMD_ACK = 0x02,     // [02][slot][cell]  패드가 이 큐브를 인식함 -> 큐브가 연결 상태가 됨
  CMD_APP = 0x03,     // [03][이름...]     app 이름(18자 이하). 이름이 없으면 null
  CMD_ICON = 0x04,    // [04][idx][최대 16바이트]  8x8 아이콘 조각. 전체 193바이트(RGB 192 + CRC-8 1)
  CMD_TASK = 0x05,    // [05][state]       0 없음, 1 실행 중, 2 완료(확인 전). 3은 쓰지 않는다(실패는 CMD_ERROR)
  CMD_UNLINK = 0x06,  // [06]              연결 해제. 큐브는 인식 없음으로 돌아가 5 s 뒤 적외선을 끄고 120 s 가만하면 잔다
  CMD_ERROR = 0x07,   // [07][on]          큰 에러 표시(테두리 빨강 깜빡임). on 1 켬, 0 끔
  CMD_IDENT = 0x08,   // [08][t]           식별: 불빛을 t x 10 ms 동안 끈다(최대 2550 ms)
  CMD_LED = 0x09,     // [09][R][G][B][깜빡임][도안 8바이트]  13바이트. 도안은 한 줄 8비트 8줄
                      // 깜빡임이 켜진 도안은 찾기: 어느 상태든(안 묶임 · 패드 밖) 5 s 또는 깜빡임 없는 CMD_LED까지 그린다
  CMD_PIC_BEGIN = 0x0A,  // [0A][장면][길이 u16][CRC u16]  그림 올리기 시작. 새 BEGIN은 앞 전송을 끊는다
  CMD_PIC_DATA = 0x0B,   // [0B][위치 u16][데이터 17바이트 이하]
  CMD_PIC_END = 0x0C,    // [0C][장면]  다 보냄. 큐브가 길이 · CRC · 모양을 보고 EV_PIC으로 답한다
  CMD_PAD_MOTION = 0x0E, // [0E][가속도 seq][수신 뒤 프레임까지 ms][dx i8][dy i8][첫 이동부터 ms], 사용자 기준 오른쪽·아래 +
  CMD_PIC_CLEAR = 0x0D,  // [0D][장면]  저장한 그림 지우기(255 = 모두)
  CMD_BRIGHT = 0x0F,     // [0F][단계]  윗면 밝기 단계 1~8(앱 설정). 8이 원래 밝기. 모르는 큐브는 무시한다
  CMD_OTA_BEGIN = 0x10,  // [10][길이 u32][SHA-256 32]  37바이트. 큐브 펌웨어 올리기 시작. 리틀 엔디언
  CMD_OTA_DATA = 0x11,   // [11][위치 u32][데이터 1~128바이트]
  CMD_OTA_END = 0x12,    // [12]  다 보냄
  CMD_OTA_ABORT = 0x13,  // [13]  올리기 중단
};

// 큐브 -> 패드. [종류][seq][slot]. seq는 보낼 때마다 1씩 커진다
enum : uint8_t {
  EV_PLACED = 0x81,   // S1 눌림(패드에 놓임)
  EV_REMOVED = 0x82,  // S1 떼어짐
  EV_TAP1 = 0x83,     // 한 번 두드림(두 번째를 0.6 s 기다린 뒤 확정)
  EV_TAP2 = 0x84,
  EV_TURN_R = 0x85,   // 쓰지 않음(2026-12-01): 돌림은 모두 EV_DIAL로 보낸다. 번호는 다시 쓰지 않게 남겨 둔다
  EV_TURN_L = 0x86,   // 쓰지 않음(위와 같다)
  EV_BATT = 0x87,     // [87][seq][slot][mV 상위][mV 하위][퍼센트][상태 0 배터리/1 도크/2 USB]  7바이트. 1분마다, 10% 미만이면 10초마다
  EV_DIAL = 0x88,     // [88][seq][slot][단계]  4바이트. 놓은 방향에서 돌려 둔 정도(셔틀 다이얼). 단계가 바뀔 때 보내고,
                      // 0이 아닌 동안 1 s마다 같은 단계를 다시, 0으로 오면 300 ms 뒤 0을 한 번 더(PC는 되풀이를 무시). 뗄 때는 REMOVED 다음에 0
                      // 앱 · AI 프리셋 · effort 넘기기와 Yes/No 고르기에 모두 쓴다. 무엇을 할지는 PC가 모드를 보고 정한다
  EV_TAP3 = 0x89,     // 세 번 두드림. AI 모드에서 effort 조절 모드로 들어간다(모드는 PC가 정한다)
                      // 단계(int8): -2 왼쪽 많이 · -1 왼쪽 조금 · 0 제자리 · +1 오른쪽 조금 · +2 오른쪽 많이
  EV_DOCK = 0x8A,     // [8A][seq][slot]  도크에 올라감
  EV_LOWBATT = 0x8B,  // [8B][seq][slot]  배터리 부족으로 곧 꺼짐
  EV_ACCEL = 0x8C,    // [8C][seq][slot][ax i16][ay i16]  mg, 리틀 엔디언, 큐브 기준 수평. 패드 위에서 움직이는 동안만
                      // 중력(느린 저역 통과 값)을 뺀 값이라 기울기는 빠지고 움직임만 남는다(고역 통과에 가까움)
  EV_SLEEP = 0x8D,    // [8D][seq][slot]  유휴로 잠듦
  EV_PIC = 0x8E,      // [8E][seq][slot][장면][결과]  그림 올리기 결과(pic.h의 PIC_OK 등)
  EV_OTA = 0x8F,      // [8F][seq][slot][단계][값 u32]  8바이트. 펌웨어 올리기 진행(값은 리틀 엔디언)
  EV_VERSION = 0x90,  // [90][seq][slot][빌드 해시 8바이트]  11바이트. esp_app_desc_t.app_elf_sha256 앞 8바이트
};

// 펌웨어 올리기
constexpr uint8_t OTA_CHUNK = 128;                 // DATA 조각 하나의 데이터 크기(최대)
constexpr uint32_t OTA_MAX_LEN = 1280 * 1024;      // 받을 수 있는 이미지 최대 길이
// EV_OTA 단계(값의 뜻)
constexpr uint8_t OTA_READY = 1;      // 값 0
constexpr uint8_t OTA_PROGRESS = 2;   // 값 = 받은 길이
constexpr uint8_t OTA_DONE = 3;       // 재시작 직전. 값 = 길이
constexpr uint8_t OTA_CONFIRMED = 4;  // 값 = 새 이미지 SHA 앞 4바이트(리틀 엔디언 u32)
constexpr uint8_t OTA_FAIL = 5;       // 값 = 이유(OTA_E_*)
// 실패 이유
constexpr uint8_t OTA_E_BATT = 1, OTA_E_SIZE = 2, OTA_E_ORDER = 3, OTA_E_TIMEOUT = 4, OTA_E_LINK = 5,
                  OTA_E_LOWBATT = 6, OTA_E_HASH = 7, OTA_E_MARKER = 8, OTA_E_FLASH = 9,
                  OTA_E_ABORT = 10, OTA_E_BUSY = 11;

constexpr uint8_t BATT_STATE_BATT = 0, BATT_STATE_DOCK = 1, BATT_STATE_USB = 2;

constexpr uint8_t ICON_CHUNK = 16;    // 조각 하나의 데이터 크기
constexpr uint8_t ICON_BYTES = 193;   // RGB 192 + CRC-8 1
constexpr uint8_t ICON_CHUNKS = 13;   // ceil(193 / 16)
constexpr uint8_t PIC_CHUNK = 17;     // 그림 조각 하나의 데이터 크기(패킷 20바이트 - 머리 3바이트)

// 패킷을 바이트로 만들고 읽는 순수 함수(Arduino 헤더 없음, 호스트 시험용). 반환값은 바이트 수다
struct CpLed { uint8_t r, g, b; bool blink; uint8_t rows[8]; };

struct CpMotion {
  uint8_t seq, afterMs;
  int8_t dx, dy;  // 센서 간격의 1/16
  uint8_t travelMs = 0;
};

static inline uint8_t cp_motion(uint8_t* p, const CpMotion& m) {
  p[0] = CMD_PAD_MOTION;
  p[1] = m.seq;
  p[2] = m.afterMs;
  p[3] = (uint8_t)m.dx;
  p[4] = (uint8_t)m.dy;
  p[5] = m.travelMs;
  return 6;
}

static inline bool cp_parse_motion(const uint8_t* p, uint8_t n, CpMotion& m) {
  if (n != 6 || p[0] != CMD_PAD_MOTION || (!p[3] && !p[4])) return false;
  m = {p[1], p[2], (int8_t)p[3], (int8_t)p[4], p[5]};
  return true;
}

static inline uint8_t cp_led(uint8_t* out, uint8_t r, uint8_t g, uint8_t b, bool blink, const uint8_t rows[8]) {
  out[0] = CMD_LED; out[1] = r; out[2] = g; out[3] = b; out[4] = blink ? 1 : 0;
  for (uint8_t i = 0; i < 8; i++) out[5 + i] = rows[i];
  return 13;
}

static inline bool cp_parse_led(const uint8_t* p, uint8_t n, CpLed* out) {
  if (n < 13 || p[0] != CMD_LED) return false;
  out->r = p[1]; out->g = p[2]; out->b = p[3]; out->blink = p[4] != 0;
  for (uint8_t i = 0; i < 8; i++) out->rows[i] = p[5 + i];
  return true;
}

static inline uint8_t cp_ident(uint8_t* out, uint16_t ms) {
  uint16_t t = ms / 10;
  out[0] = CMD_IDENT; out[1] = t > 255 ? 255 : (uint8_t)t;  // 1바이트에 맞춰 2550 ms에서 자른다
  return 2;
}

static inline uint8_t cp_event(uint8_t* out, uint8_t type, uint8_t seq, uint8_t slot) {
  out[0] = type; out[1] = seq; out[2] = slot;
  return 3;
}

// mV는 빅 엔디언: 원래 큐브 코드(sendBatt)와 같게 맞춘다
static inline uint8_t cp_batt(uint8_t* out, uint8_t seq, uint8_t slot, uint16_t mv, uint8_t pct, uint8_t state) {
  out[0] = EV_BATT; out[1] = seq; out[2] = slot;
  out[3] = (uint8_t)(mv >> 8); out[4] = (uint8_t)(mv & 0xFF); out[5] = pct; out[6] = state;
  return 7;
}

static inline uint8_t cp_dial(uint8_t* out, uint8_t seq, uint8_t slot, int8_t level) {
  out[0] = EV_DIAL; out[1] = seq; out[2] = slot; out[3] = (uint8_t)level;
  return 4;
}

static inline uint8_t cp_task(uint8_t* out, uint8_t state) {
  out[0] = CMD_TASK;
  out[1] = state;
  return 2;
}

// 윗면 밝기 단계 수. ESP32-S3-Matrix는 밝으면 금방 뜨거워진다(Waveshare 경고)고 해서 최고 단계는
// 원래 밝기(채널 최고 8, Waveshare 예제 setBrightness 40~60 · 색 30 ≈ 7과 비슷)에 두고, 아래로만 낮춘다
constexpr uint8_t CP_BRIGHT_STEPS = 8;

static inline uint8_t cp_bright(uint8_t* out, uint8_t step) {
  out[0] = CMD_BRIGHT;
  out[1] = step < 1 ? 1 : step > CP_BRIGHT_STEPS ? CP_BRIGHT_STEPS : step;
  return 2;
}

// 한도(채널 최고값 · 화면 합)를 단계/8로 줄인다. 켜진 한도가 0이 되지는 않는다
static inline uint16_t cp_bright_scale(uint16_t base, uint8_t step) {
  if (step >= CP_BRIGHT_STEPS) return base;
  const uint16_t v = (uint16_t)(((uint32_t)base * step + CP_BRIGHT_STEPS / 2) / CP_BRIGHT_STEPS);
  return v ? v : 1;
}

static inline uint8_t cp_error(uint8_t* out, bool on) {
  out[0] = CMD_ERROR; out[1] = on ? 1 : 0;
  return 2;
}

// 가속도는 리틀 엔디언(mg). 배터리 mV(빅 엔디언)와 다르니 섞지 않는다
static inline uint8_t cp_accel(uint8_t* out, uint8_t seq, uint8_t slot, int16_t ax, int16_t ay) {
  out[0] = EV_ACCEL; out[1] = seq; out[2] = slot;
  out[3] = (uint8_t)(ax & 0xFF); out[4] = (uint8_t)((uint16_t)ax >> 8);
  out[5] = (uint8_t)(ay & 0xFF); out[6] = (uint8_t)((uint16_t)ay >> 8);
  return 7;
}

// 그림 올리기 패킷. u16은 리틀 엔디언
static inline uint8_t cp_pic_begin(uint8_t* out, uint8_t scene, uint16_t len, uint16_t crc) {
  out[0] = CMD_PIC_BEGIN; out[1] = scene;
  out[2] = (uint8_t)(len & 0xFF); out[3] = (uint8_t)(len >> 8);
  out[4] = (uint8_t)(crc & 0xFF); out[5] = (uint8_t)(crc >> 8);
  return 6;
}

static inline uint8_t cp_pic_data(uint8_t* out, uint16_t offset, const uint8_t* d, uint8_t n) {
  out[0] = CMD_PIC_DATA; out[1] = (uint8_t)(offset & 0xFF); out[2] = (uint8_t)(offset >> 8);
  for (uint8_t i = 0; i < n; i++) out[3 + i] = d[i];
  return 3 + n;
}

static inline uint8_t cp_pic_end(uint8_t* out, uint8_t scene) {
  out[0] = CMD_PIC_END; out[1] = scene;
  return 2;
}

static inline uint8_t cp_pic_clear(uint8_t* out, uint8_t scene) {
  out[0] = CMD_PIC_CLEAR; out[1] = scene;
  return 2;
}

static inline uint8_t cp_pic_result(uint8_t* out, uint8_t seq, uint8_t slot, uint8_t scene, uint8_t code) {
  out[0] = EV_PIC; out[1] = seq; out[2] = slot; out[3] = scene; out[4] = code;
  return 5;
}

// 리틀 엔디언 u32
static inline void cp_put32(uint8_t* p, uint32_t v) {
  p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}
static inline uint32_t cp_get32(const uint8_t* p) {
  return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static inline uint8_t cp_ota_begin(uint8_t* out, uint32_t len, const uint8_t sha[32]) {
  out[0] = CMD_OTA_BEGIN; cp_put32(out + 1, len);
  for (uint8_t i = 0; i < 32; i++) out[5 + i] = sha[i];
  return 37;
}

static inline bool cp_parse_ota_begin(const uint8_t* p, uint8_t n, uint32_t* len, const uint8_t** sha) {
  if (n != 37 || p[0] != CMD_OTA_BEGIN) return false;
  *len = cp_get32(p + 1); *sha = p + 5;
  return true;
}

static inline uint8_t cp_ota_data(uint8_t* out, uint32_t off, const uint8_t* d, uint8_t n) {
  out[0] = CMD_OTA_DATA; cp_put32(out + 1, off);
  for (uint8_t i = 0; i < n; i++) out[5 + i] = d[i];
  return (uint8_t)(5 + n);
}

static inline bool cp_parse_ota_data(const uint8_t* p, uint8_t n, uint32_t* off, const uint8_t** d, uint8_t* dn) {
  if (n < 6 || n > 5 + OTA_CHUNK || p[0] != CMD_OTA_DATA) return false;
  *off = cp_get32(p + 1); *d = p + 5; *dn = (uint8_t)(n - 5);
  return true;
}

static inline uint8_t cp_ota_ev(uint8_t* out, uint8_t seq, uint8_t slot, uint8_t stage, uint32_t val) {
  out[0] = EV_OTA; out[1] = seq; out[2] = slot; out[3] = stage; cp_put32(out + 4, val);
  return 8;
}

static inline bool cp_parse_ota_ev(const uint8_t* p, uint8_t n, uint8_t* stage, uint32_t* val) {
  if (n != 8 || p[0] != EV_OTA) return false;
  *stage = p[3]; *val = cp_get32(p + 4);
  return true;
}

static inline uint8_t cp_version(uint8_t* out, uint8_t seq, uint8_t slot, const uint8_t hash[8]) {
  out[0] = EV_VERSION; out[1] = seq; out[2] = slot;
  for (uint8_t i = 0; i < 8; i++) out[3 + i] = hash[i];
  return 11;
}

static inline bool cp_parse_version(const uint8_t* p, uint8_t n, const uint8_t** hash) {
  if (n != 11 || p[0] != EV_VERSION) return false;
  *hash = p + 3;
  return true;
}
