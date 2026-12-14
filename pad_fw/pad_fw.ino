// 패드(ESP32-S3-Zero) 펌웨어: 센서 77개 → F 줄, PC가 보낸 그림(W 줄)을 LED에, 큐브 최대 6개 BLE 중앙
// loop(코어 1): 30 ms마다 센서 읽기 → F 줄과 LED 다시 그림, 큐브 사건 → E·C·D·B·A 줄, PC 줄 해석. 시리얼은 loop만 쓴다
// PC의 task 줄은 큐브 숨 쉬기로, ring 줄은 패드 둘레 불빛으로 간다(ring은 앱의 큐브 칸 1~6, 큐브 연결과 상관없다)
// 앱의 ping 줄이 5 s 끊기면 그림을 지우고 큐브 인식을 푼다(pad_out.h PcWatch)
// 무선(코어 0)은 cubes.cpp. 패드는 문턱값 판정·짝짓기를 하지 않는다(PC가 한다)
#include <Arduino.h>
#include <esp_app_desc.h>
#include <esp_log.h>
#include <esp_mac.h>
#include <stdarg.h>

#include "cubes.h"
#include "leds.h"
#include "pad_fx.h"
#include "pad_lines.h"
#include "pad_out.h"
#include "pad_motion.h"
#include "pic_tx.h"
#include "scan.h"

constexpr char FW[] = "pad-1";
// 이 패드는 180° 돌려 놓고 쓴다: 판의 뒤쪽이 사용자 쪽에 온다. PC가 보는 좌표(첫 줄 = 사용자에게서 먼 쪽, 첫 칸 = 왼쪽)는
// 그대로 두고 PC와 주고받는 경계에서만 돌린다: 나가는 센서 줄(F)과 들어오는 그림(W). 적외선 표시 · 테두리 · 먹스 영점(H)은 판 그대로다
constexpr bool ROTATED_180 = true;
constexpr uint32_t FRAME_MS = 30;
const uint8_t BTN = 16;  // 옆 버튼 SW-P1: 내부 풀업, LOW = 눌림. 짧게 = K 줄(모니터 바꾸기), 3 s = 패드 다시 시작

// F 말고 줄(H·C·E·D·B·A·#)은 시리얼 자리가 날 때까지 여기 두었다가 다음 틱에 통째로 쓴다
constexpr uint8_t OUT_LINES = 16, OUT_LEN = 96;
char outBuf[OUT_LINES][OUT_LEN];
uint8_t outLen[OUT_LINES], outHead = 0, outCount = 0;
uint32_t dropF = 0, dropOut = 0, lastDropMs = 0;  // 버린 수는 1 s에 한 번 # 줄로 알린다
CubeStats seen = {};

// PC에 C 줄로 알린 칸 상태. 기준은 cubes의 칸 표이고, reconcile()이 다르면 C 줄을 내어 맞춘다
struct Announced {
  bool up;
  uint16_t gen;
  char mac[18];
} ann[7];
// 칸마다 큐브가 EV_VERSION으로 알린 빌드 해시. 칸의 큐브가 바뀌면 지운다(announceLink)
uint8_t verHash[7][8];
bool verKnown[7];
bool linksRequested = false;
PicAsm picAsm[7];  // 칸마다 PC가 보낸 그림을 모은다
uint32_t otaLen[7];  // 칸마다 마지막 Q 줄의 이미지 길이(otae 결과 줄의 위치)
uint16_t itvlSaid[7];  // 칸마다 마지막으로 본 연결 간격(ms)
char cells[PL_CELLS];  // 마지막 W 그림. loop만 읽고 쓴다
PadFx fx;              // 앱이 보낸 bloom · grid 덧칠 상태. loop만 읽고 쓴다
Ring rings[7];         // 앱 큐브 칸(1~6)마다 둘레 불빛. 무선 칸(ann)과 번호가 다를 수 있다. loop만 읽고 쓴다
PadButton button;
PressBlink pressBlink;  // 옆 버튼을 누르면 테두리가 두 번 깜빡인다
PcWatch pc;  // 앱이 살아 있는지(pad_out.h)
IrSeen irSeen;  // 큐브 적외선이 보이는 자리: 큐브마다 그 아래 LED 4 × 4칸을 켠다(앱이 없어도 패드가 스스로)
PadMotion padMotion;
uint32_t lastPcIdent = 0, pcIdentWait = 0;
uint8_t keyCount = 0;  // K 줄 번호: PC가 빠진 누름을 알 수 있게
uint32_t lastFrame = 0;

bool queueLine(const char* s, int n) {
  if (n <= 0 || n >= OUT_LEN) return false;
  if (outCount == OUT_LINES) {
    dropOut++;
    return false;
  }
  uint8_t k = (outHead + outCount) % OUT_LINES;
  memcpy(outBuf[k], s, n);
  outLen[k] = n;
  outCount++;
  return true;
}

bool say(const char* fmt, ...) {
  char b[OUT_LEN];
  va_list a;
  va_start(a, fmt);
  int n = vsnprintf(b, sizeof b, fmt, a);
  va_end(a);
  return queueLine(b, n);
}

void flushOut() {
  while (outCount && Serial.availableForWrite() >= outLen[outHead]) {
    Serial.write((const uint8_t*)outBuf[outHead], outLen[outHead]);
    outHead = (outHead + 1) % OUT_LINES;
    outCount--;
  }
}

// 칸 표와 PC에 알린 상태를 맞춘다: 끊겼거나 다른 큐브로 바뀌었으면 C,down, 새로 붙었으면 C,up
bool announceLink(uint8_t s, bool up, uint16_t g, const char* mac) {
  char b[OUT_LEN];
  Announced& a = ann[s];
  if (a.up && (!up || g != a.gen)) {
    if (!queueLine(b, po_link(b, sizeof b, s, nullptr))) return false;
    a.up = false;
    verKnown[s] = false;
  }
  if (up && !a.up) {
    if (!queueLine(b, po_link(b, sizeof b, s, mac))) return false;
    if (g != a.gen) verKnown[s] = false;  // hello 뒤(C,down 없이) 다른 큐브가 붙었다
    a.up = true;
    a.gen = g;
    memcpy(a.mac, mac, sizeof a.mac);
    say("# cube %u mtu %u\n", s, cubesMtu(s));  // 펌웨어 올리기에는 136 이상이 필요하다
    if (verKnown[s]) queueLine(b, po_version(b, sizeof b, s, verHash[s]));  // hello 뒤 다시 알림
  }
  return true;
}

void reconcile() {
  char mac[18];
  CubeEv pending;
  bool deferred = false;
  const uint8_t count = cubesSlots();
  for (uint8_t s = 1; s <= count; s++) {
    uint16_t g = 0;
    const bool up = cubesLink(s, &g, mac);
    // 마지막 lowbatt·sleep 등이 아직 사건 큐에 있으면 PC가 그 칸을 먼저 지우지 않게 한다.
    if (ann[s].up && (!up || g != ann[s].gen) && cubesPeek(&pending)) {
      deferred = true;
      continue;
    }
    if (!announceLink(s, up, g, mac)) return;
  }
  if (linksRequested && !deferred && outCount < OUT_LINES) {
    const char* macs[6] = {};
    for (uint8_t s = 1; s <= count; ++s) macs[s - 1] = ann[s].up ? ann[s].mac : nullptr;
    char b[OUT_LEN];
    if (queueLine(b, po_links(b, sizeof b, macs, count))) linksRequested = false;
  }
}

void pumpEvents() {
  CubeEv e;
  char b[OUT_LEN], mac[18];
  while (outCount < OUT_LINES && cubesPeek(&e)) {  // 줄 대기열이 차면 나머지는 사건 큐에 남긴다
    const Announced& a = ann[e.slot];
    uint16_t g = 0;
    const bool linked = cubesLink(e.slot, &g, mac) && g == e.gen;  // 보낸 큐브가 지금도 붙어 있다
    if (linked && !(a.up && a.gen == e.gen)) {
      if (!announceLink(e.slot, true, g, mac) || outCount == OUT_LINES) break;
    }
    cubesPoll(&e);
    if (!linked && e.gen != a.gen) continue;  // 알리기 전에 떠난 큐브. 끊긴 큐브의 마지막 사건(sleep 등)은 낸다
    const uint8_t* hash;
    if (linked && cp_parse_version(e.d, e.n, &hash)) {
      memcpy(verHash[e.slot], hash, 8);
      verKnown[e.slot] = true;
    }
    queueLine(b, po_notify(b, sizeof b, e.slot, e.d, e.n, e.ms, linked));
  }
}

// 부팅·hello: H · V,0 줄, 붙어 있는 큐브마다 C,up(reconcile이 다시 냄)과 CMD_ASSIGN(놓여 있으면 큐브가 placed를 다시 보낸다)
// hello는 PC가 새로 읽기 시작했다는 뜻이라 쌓여 있던 줄은 버리고 H부터 보낸다
void sendHello() {
  outCount = 0;
  fx_clear(fx);
  memset(rings, 0, sizeof rings);  // 새로 읽는 앱에게 옛 둘레 불빛을 남기지 않는다
  uint16_t z[PO_ZEROS];
  scanZeros(z);
  uint8_t m[6];
  esp_read_mac(m, ESP_MAC_BT);
  char mac[18], b[OUT_LEN];
  snprintf(mac, sizeof mac, "%02x:%02x:%02x:%02x:%02x:%02x", m[0], m[1], m[2], m[3], m[4], m[5]);
  queueLine(b, po_hello(b, sizeof b, FW, mac, z));
  queueLine(b, po_version(b, sizeof b, 0, esp_app_get_description()->app_elf_sha256));  // 패드 빌드 해시. 큐브 칸은 C,up 뒤에(announceLink)
  for (uint8_t k = 0; k < PO_ZEROS; k++)
    if (z[k] > ZERO_MAX_MV) say("# selfcheck mux%u zero %u mV FAIL\n", k, z[k]);
  for (uint8_t s = 1; s <= cubesSlots(); s++) {
    uint16_t g;
    ann[s].up = false;  // C,down 없이 C,up만 다시
    if (!cubesLink(s, &g, mac)) continue;
    const uint8_t assign[2] = {CMD_ASSIGN, s};
    cubesSend(s, g, assign, 2);
  }
}

// 붙어 있는 큐브의 인식을 푼다. 큐브는 인식 없음으로 돌아가 5 s 뒤 적외선을 끄고 120 s 가만하면 잔다.
// 이미 풀린 큐브는 다시 받아도 달라지지 않는다
void unlinkCubes() {
  // PC에 알린 상태(ann)가 아니라 칸 표를 본다: hello 직후에는 ann이 잠깐 비어 있어 큐브를 건너뛸 수 있다
  char mac[18];
  for (uint8_t s = 1; s <= cubesSlots(); s++) {
    uint16_t g = 0;
    if (!cubesLink(s, &g, mac)) continue;
    const uint8_t unlink[1] = {CMD_UNLINK};
    cubesSend(s, g, unlink, 1);
    cubesSetError(s, g, false);
    cubesSetTask(s, g, 0);  // 대기 중인 task 1이 인식 풀기 뒤에 가면 큐브가 계속 숨 쉰다
  }
}

// 앱이 없어졌다(ping이 5 s 없음): 그림을 지우고 큐브 인식을 푼다(패드만 켜진 채 큐브가 밤새 방전하지 않게)
void pcLost() {
  memset(cells, '.', sizeof cells);
  memset(rings, 0, sizeof rings);
  fx_clear(fx);
  unlinkCubes();
  say("# app quiet %lu ms: frame cleared, cubes unlinked\n", (unsigned long)PO_PC_QUIET_MS);
}

// 패드가 직접 내는 그림 결과(4 · 9)를 G 줄로. 줄 대기열이 차면 우편함에 남긴다
void pumpPicResults() {
  uint8_t s, scene, code;
  char b[OUT_LEN];
  while (outCount < OUT_LINES && cubesPicResult(&s, &scene, &code)) queueLine(b, po_pic_result(b, sizeof b, s, scene, code));
}

// 큐브가 쓴 OTA 패킷마다 O 줄. 줄 대기열이 차면 우편함에 남긴다
void pumpOtaAcks() {
  OtaAck a;
  char b[OUT_LEN];
  while (outCount < OUT_LINES && cubesOtaPoll(&a)) queueLine(b, po_ota_ack(b, sizeof b, a.slot, a.off, a.ok));
}

// 연결 간격이 바뀌면 # 줄 하나(올리기 중인 칸만 7.5 ms). 새로 붙은 칸의 첫 값은 알리지 않는다
void reportItvl() {
  for (uint8_t s = 1; s <= cubesSlots() && outCount < OUT_LINES; s++) {
    const uint16_t ms = cubesItvlMs(s);
    if (!ms || ms == itvlSaid[s]) continue;
    if (itvlSaid[s]) say("# cube %u itvl %u\n", s, ms);
    itvlSaid[s] = ms;
  }
}

// 펌웨어 올리기 줄 → 패킷 → 칸 쓰기 차례. 큐브가 없는 칸이거나 차례가 차면 바로 O,…,0
void handleOta(const PadCmd& c) {
  const uint8_t s = c.slot;
  uint8_t p[5 + OTA_CHUNK], n = 1;
  uint32_t off = 0;
  switch (c.kind) {
    case PC_OTA_BEGIN:
      otaLen[s] = c.otaLen;
      n = cp_ota_begin(p, c.otaLen, c.sha);
      break;
    case PC_OTA_DATA:
      n = cp_ota_data(p, c.otaOff, c.data, c.dataLen);
      off = c.otaOff;
      break;
    case PC_OTA_END:
      p[0] = CMD_OTA_END;
      off = otaLen[s];
      break;
    default:
      p[0] = CMD_OTA_ABORT;
      off = 0xFFFFFFFF;
      break;
  }
  if (ann[s].up && cubesOtaSend(s, ann[s].gen, p, n, off)) return;
  char b[OUT_LEN];
  queueLine(b, po_ota_ack(b, sizeof b, s, off, false));
}

void handlePic(const PadCmd& c) {
  const uint8_t s = c.slot;
  char b[OUT_LEN];
  PicAsm& a = picAsm[s];
  if (!ann[s].up) {
    // 큐브가 없는 칸: 모으던 그림은 닫아 뒤 Y 줄이 섞이지 않게 하고, 못 보낸다는 결과는 전송 하나에 한 번만 낸다(pic은 pice가 알린다)
    if (c.kind == PC_PIC || c.kind == PC_PIC_DATA) a.cancel();
    else queueLine(b, po_pic_result(b, sizeof b, s, c.scene, PIC_GONE));
    return;
  }
  const uint16_t g = ann[s].gen;
  switch (c.kind) {
    case PC_PIC: a.begin(c.scene, c.picLen, c.picCrc, g); break;
    case PC_PIC_DATA:
      if (a.gen() == g) a.data(c.offset, c.data, c.dataLen);
      else a.cancel();  // pic 뒤에 다른 큐브가 붙었다: 세대는 남겨 pice가 9를 낸다
      break;
    case PC_PIC_END: {
      const uint8_t code = a.gen() != g ? PIC_GONE : a.end(c.scene);  // 모으는 사이 다른 큐브가 붙었으면 보내지 않는다
      a.cancel();
      if (code == PIC_OK) cubesSendPic(s, g, c.scene, a.bytes(), a.len(), a.crc());
      else queueLine(b, po_pic_result(b, sizeof b, s, c.scene, code));
      break;
    }
    default: cubesClearPic(s, g, c.scene); break;
  }
}

void handle(const PadCmd& c) {
  if (c.kind == PC_HELLO) {
    pc.hello(millis());
    return sendHello();
  }
  if (c.kind == PC_PING) {
    // 앱이 돌아왔으면 H부터 다시 맞춘다: 큐브는 CMD_ASSIGN에 적외선을 다시 켜고 placed를 다시 보낸다
    if (pc.ping(millis())) sendHello();
    return;
  }
  if (c.kind == PC_ECHO) {  // 지연 측정(USB 왕복): 다음 틱의 줄 내보내기와 함께 나가 실제 사건 줄과 같은 길을 잰다
    say("P,%u\n", (unsigned)c.ms);
    return;
  }
  if (c.kind == PC_BRIGHT) return ledsSetLevel(c.pct);  // 앱이 살아나기 전(H 직후)에 와도 받는다
  if (!pc.alive) return;  // 앱이 없는 동안 pad-usb만 남아 보내는 ack · 그림은 받지 않는다
  if (c.kind == PC_SCAN) {
    linksRequested = true;
    return cubesRequestScan();
  }
  if (c.kind == PC_FRAME) {
    memcpy(cells, c.cells, PL_CELLS);
    if (ROTATED_180) po_rotate180(cells, PL_CELLS);
    return;
  }
  if (c.kind >= PC_PIC && c.kind <= PC_PIC_CLEAR) return handlePic(c);  // 그림 줄은 이어진 번호, task·ring은 그 뒤라 빼야 한다
  if (c.kind >= PC_OTA_BEGIN && c.kind <= PC_OTA_ABORT) return handleOta(c);
  const uint8_t s = c.slot;
  if (c.kind == PC_RING) {  // 앱 칸 번호라 ann 검사 앞에서 받는다
    rings[s] = {(RingMode)c.ring, c.row, c.col};
    return;
  }
  if (c.kind == PC_BLOOM) {  // 앱 칸 번호라 ann 검사 앞
    fx_bloom(fx, s, c.row, c.col, c.r1, c.c1, millis());
    return;
  }
  if (c.kind == PC_GRID) {
    if (c.zone < 0) fx_grid_off(fx, s);
    else fx_grid(fx, s, (uint8_t)c.zone, c.rest, millis());
    return;
  }
  if (!ann[s].up) return;  // PC가 붙었다고 알지 못하는 칸의 명령은 버린다
  const uint16_t g = ann[s].gen;
  uint8_t p[3];
  switch (c.kind) {
    case PC_ACK:
      padMotion.ack(s, g);
      p[0] = CMD_ACK, p[1] = s, p[2] = 0;
      cubesSend(s, g, p, 3);
      break;
    case PC_UNLINK:
      padMotion.unlink(s);
      p[0] = CMD_UNLINK;
      cubesSend(s, g, p, 1);
      break;
    case PC_IDENT:
      lastPcIdent = millis();
      pcIdentWait = c.ms + 500U;  // 앱의 식별과 자체 식별 점멸을 겹치지 않는다
      cubesSend(s, g, p, cp_ident(p, c.ms));
      break;
    case PC_LED: cubesSetLed(s, g, c.led); break;
    case PC_ERROR: cubesSetError(s, g, c.on); break;
    case PC_CBRIGHT: cubesSend(s, g, p, cp_bright(p, c.step)); break;  // 드물게 오므로 바로 보낸다
    case PC_TASK: cubesSetTask(s, g, c.task); break;
    default: break;
  }
}

void readPc() {
  static char line[1 + PL_CELLS + 2];
  static size_t len = 0;
  static bool tooLong = false;
  static PadCmd cmd;  // cells[384]를 품으므로 하나만 둔다
  while (Serial.available()) {
    int ch = Serial.read();
    if (ch == '\n') {
      if (!tooLong && pl_parse(line, len, &cmd)) handle(cmd);
      len = 0;
      tooLong = false;
    } else if (len < sizeof line) {
      line[len++] = (char)ch;
    } else {
      tooLong = true;  // 줄 끝까지 버린다
    }
  }
}

// 무게중심을 F와 같은 사용자 좌표로 바꾼다. 시리얼 역압과 독립된 BLE 수신 시각을 쓴다.
void updateMotion() {
  static uint16_t generations[7] = {};
  bool up[7] = {};
  for (uint8_t s = 1; s <= cubesSlots(); ++s) {
    MotionInput input;
    uint16_t gen = 0;
    up[s] = cubesMotionInput(s, gen, input);
    if (!up[s] || gen != generations[s]) padMotion.reset(s);
    generations[s] = gen;
    if (!up[s]) continue;
    if (input.released) padMotion.reset(s);
    if (input.contact == EV_PLACED) padMotion.placed(s, gen, input.contactMs);
    if (input.identDuration) padMotion.identify(s, gen, input.identMs, input.identDuration);
    if (input.accel) padMotion.accel(s, gen, input.seq, input.accelMs);
  }
  IrPoint points[7];
  for (uint8_t i = 0; i < irSeen.count; ++i) {
    points[i] = irSeen.points[i];
    if (ROTATED_180) {
      points[i].x = 16*(PO_SENSOR_COLS-1) - points[i].x;
      points[i].y = 16*(PO_SENSOR_ROWS-1) - points[i].y;
    }
  }
  const uint32_t now = millis();
  padMotion.frame(points, irSeen.count, now);
  if (now - lastPcIdent >= pcIdentWait) {
    const uint8_t slot = padMotion.probe(now, pc.armed && pc.alive);
    if (slot && up[slot]) {
      uint8_t p[2];
      cubesSend(slot, generations[slot], p, cp_ident(p, 150));
    }
  }
  for (uint8_t s = 1; s <= cubesSlots(); ++s) {
    CpMotion m;
    bool ready = up[s] && padMotion.take(s, generations[s], m);
    cubesSetMotion(s, generations[s], ready ? &m : nullptr, now);
  }
}

void frameTick(uint32_t t0) {
  static uint16_t mv[PO_SENSORS];
  static char f[PO_LINE_MAX];
  scanFrame(mv);
  irSeen.update(mv);  // 돌리기 전 값으로: 센서 바로 위 LED를 켠다
  updateMotion();
  if (ROTATED_180) po_rotate180(mv, PO_SENSORS);
  int n = po_frame(f, sizeof f, t0, mv);
  const CubeStats st = cubesStats();
  if ((dropF || dropOut || st.events != seen.events || st.cmds != seen.cmds || st.params != seen.params) &&
      t0 - lastDropMs >= 1000 && outCount < OUT_LINES &&
      say("# dropped F %lu, lines %lu, cube events %lu, cube cmds %lu; conn param fails %lu\n", (unsigned long)dropF,
          (unsigned long)dropOut, (unsigned long)(st.events - seen.events), (unsigned long)(st.cmds - seen.cmds),
          (unsigned long)(st.params - seen.params))) {
    dropF = dropOut = 0;
    seen = st;
    lastDropMs = t0;
  }
  flushOut();  // 사건 줄을 F보다 먼저
  if (n && Serial.availableForWrite() >= n) Serial.write((const uint8_t*)f, n);
  else dropF++;
  int a = ledsPoll(t0);
  if (a) say(a > 0 ? "# adapter on: LED_EN HIGH\n" : "# adapter off: LED_EN LOW\n");
  static char painted[PL_CELLS];  // 스택이 작아 정적으로 둔다. 둘레를 얹은 복사본만 그린다
  memcpy(painted, cells, sizeof painted);
  pr_paint(rings, millis(), ROTATED_180, painted);
  static uint8_t fxBuf[PL_CELLS][3];  // 스택이 작아 정적으로 둔다
  const uint32_t now = millis();
  fx_expire(fx, now);
  if (fx_active(fx, now)) fx_paint(fx, now, ROTATED_180, fxBuf);
  else memset(fxBuf, 0, sizeof fxBuf);
  ledsDraw(painted, irSeen.led, fxBuf, pressBlink.level(now), now);
}

void restartPad() {
  ledsFlashBorder();
  flushOut();
  Serial.setTxTimeoutMs(50);  // 0이면 flush가 남은 줄을 버린다
  Serial.print("# side button held 3 s: restarting pad\n");
  Serial.flush();
  delay(300);
  ledsOff();
  ESP.restart();
}

void setup() {
  esp_log_level_set("*", ESP_LOG_NONE);  // 코어 로그가 줄에 섞이지 않게
  Serial.setRxBufferSize(2048);          // W 줄(386 B) · 연달은 O 줄 4개(267 B씩)가 센서를 읽는 동안 와도 넘치지 않게. begin 전에
  Serial.setTxBufferSize(2048);          // 기본 256 B로는 F 줄(약 400 B)이 통째로 들어갈 자리가 없다
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);  // PC가 읽지 않아도 loop가 멈추지 않게
  memset(cells, '.', sizeof cells);
  pinMode(BTN, INPUT_PULLUP);
  scanBegin();
  ledsBegin();
  sendHello();  // 줄 대기열을 비우므로 다른 부팅 줄보다 먼저
  say("# boot reset %d\n", (int)esp_reset_reason());
  if (!cubesBegin()) say("# cube task create failed: %u slots\n", cubesSlots());
  else if (cubesSlots() < 6) say("# cube slots %u: library allows fewer than 6 connections\n", cubesSlots());
  enableLoopWDT();
}

void loop() {
  uint32_t now = millis();
  readPc();
  const PadPress press = button.update(now, !digitalRead(BTN));
  if (press == PB_RESTART) restartPad();
  pressBlink.step(now, button.down);
  // readPc가 ping을 받은 뒤의 시각으로 본다. 앱이 없는 동안은 5 s마다 다시 푼다(그 사이 다시 붙은 큐브 · 버려진 명령)
  const uint32_t t = millis();
  if (pc.lost(t)) pcLost();
  else if (pc.again(t)) unlinkCubes();
  if (press == PB_SHORT) {
    char b[OUT_LEN];
    queueLine(b, po_key(b, sizeof b, ++keyCount));
  }
  if (now - lastFrame >= FRAME_MS) {
    lastFrame = now - lastFrame >= 2 * FRAME_MS ? now : lastFrame + FRAME_MS;  // 밀렸으면 따라잡지 않는다
    frameTick(now);
  }
  pumpEvents();
  pumpPicResults();
  pumpOtaAcks();
  reportItvl();
  reconcile();
  flushOut();
  delay(1);
}
