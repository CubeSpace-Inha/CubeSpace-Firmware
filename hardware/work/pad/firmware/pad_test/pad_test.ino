// CUBE SPACE 패드 Rev B — 본판 전체(센서 7 × 11) 스케치 (시험 T1 ~ T5용)
// 기준: output/pad-design/CUBE_SPACE_패드_설계서.md 5절(읽기 회로) · 5.2절(핀) · 9절(본판 1차 구역)
// 전체: 센서 7 × 11, 먹스 7개, LED는 16줄 전부(4체인 × 96). 먹스 m = 센서 행 m, 채널 c = 센서 열 c, ch15 = GND(영점).
// 팀원 시뮬레이션 코드의 스캔 구조(주소선 공유, 먹스별 읽기)를 이어받고 값의 뜻만 바꿨다:
//   빛이 셀수록 전압이 올라간다(이미터 → RL 4.7 kΩ → GND). 임계값 판정은 하지 않고 mV를 그대로 내보낸다.
// 보드: ESP32-S3-Zero(arduino-esp32 3.3.12에서 컴파일 확인), 라이브러리: Adafruit NeoPixel, 코어의 BLE.
// 컴파일: arduino-cli compile --fqbn esp32:esp32:waveshare_esp32_s3_zero:USBMode=hwcdc,CDCOnBoot=default,DebugLevel=none work/pad/firmware/pad_test
//   Zero는 USB-시리얼 칩 없이 내장 USB만 있으므로 "USB CDC On Boot = Enabled"여야 Serial이 USB로 나온다.
//   이 보드 정의에서는 CDCOnBoot=default가 Enabled, cdc가 Disabled다(설치본 3.3.12 boards.txt). cdc로 바꾸지 않는다.

#include <Arduino.h>
#include <Adafruit_NeoPixel.h>
#include <BLEDevice.h>

// ---- 핀 (docs/01-하드웨어/02-패드.md 8절. GPIO3 스트래핑은 eFuse 기본값이면 무시되므로 ADC로 쓴다)
const uint8_t MUX_SIG[] = {3, 4, 5, 7, 8, 9, 10}; // 먹스 M0 ~ M6의 SIG → ADC1
const uint8_t MUX_S[4] = {11, 12, 13, 43};        // 주소선 S0 ~ S3, 모든 먹스가 공유(문서 8절 순서, 패드 메인보드 배선). S3: 윗면 포고 패드 14의 선이 떨어져 옆면 반구멍 GPIO43(TX)로 옮겼다(Serial은 USB라 TX를 쓰지 않는다). 예전 시험판은 S0 ← GPIO13, S1 ← GPIO11, S2 ← GPIO12로 배선돼 {13, 11, 12, 14}였다
const uint8_t LED_PIN[4] = {1, 2, 41, 44};        // LED 데이터 체인 0 ~ 3. 체인 c = 줄 4c ~ 4c+3(설계서 6절). 체인 3: 이 Zero는 GPIO40 신호가 D3에 닿지 않아 GPIO15로 옮겼다가, 15번 윗면 패드가 떨어져 옆면 반구멍 GPIO44(RX) → DIN3 선으로 다시 옮겼다
const uint8_t LED_EN = 17;                        // HIGH = Q-P2가 OE_N을 내려 74AHCT125 출력 허용(설계서 5.2절, 회로 R2). LOW·미설정이면 LED에 데이터가 가지 않는다
const uint8_t BTN = 16;                           // 옆 버튼 SW-P1(02-패드 8절): 내부 풀업, LOW = 눌림
const uint8_t ADAPTER_N = 38;                     // 어댑터 감지(Q-P1 오픈컬렉터, LOW = 있음). 실물은 RA3 10 kΩ 풀업

// ---- 시험에서 바꿔 보는 값
const uint8_t ROWS = sizeof(MUX_SIG), COLS = 11;  // 센서 7 × 11
const uint8_t ZERO_CH = 15;                       // GND에 묶은 채널
uint16_t settleUs = 300;                          // 먹스 전환 뒤 대기. RL·C 시정수 47 µs, T5에서 최소값을 찾는다 ('+' '-')
const uint8_t READS = 4;                          // 4회 읽어 가운데 두 값의 평균 (설계서 5.1절)
const uint16_t ZERO_MAX_MV = 30;                  // 영점 허용 상한. ADC 오차 ±10 mV [자료]에 여유를 둔 시작값 [가정]
const uint8_t NUM_CHAINS = 4;
const uint16_t NUM_LEDS = 96;                     // 체인당 개수(4 × 96 = 384, 설계서 6절)
const uint8_t LED_TEST_LEVEL = 32;                // T4용 밝기(0 ~ 255). 384 × Iq + 384 × 3 × Ich × L/255 = 384 × 2.5 mA + 384 × 3 × 20 mA × 32/255 ≈ 3.85 A ≤ 4 A(03 3.1절 식) [계산]
const float IQ_MA = 2.5, ICH_MA = 20, I_CAP_A = 4.0;   // 03 3.2절 감광 식의 T10 전 기본 상수와 상한. I_est가 상한을 넘는 프레임은 보내지 않는다
const uint8_t ROW_LEDS = 24;                      // 줄당 LED 수(설계서 6절)
const uint16_t PERIOD_MS = 50;                    // 출력 주기

// 체인 안 지그재그 배치(체인 0·3은 묶음 끝 줄부터 위로)는 setLed()에 있다. work/build_pad_layout.py의 led_index와 384개 모두 같다.
Adafruit_NeoPixel leds[NUM_CHAINS] = {
  Adafruit_NeoPixel(NUM_LEDS, LED_PIN[0], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(NUM_LEDS, LED_PIN[1], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(NUM_LEDS, LED_PIN[2], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(NUM_LEDS, LED_PIN[3], NEO_GRB + NEO_KHZ800),
};
uint8_t pat = 0, col = 0;                         // 키 p: 0 검정 → 1 체인별 첫 LED → 2 체인별 한 줄 → 3 전체. 키 c: W·R·G·B
bool hi = false;                                  // 키 9: 한 줄 패턴에서만 255
bool ledOn = false;

// ---- 위치 표시(키 t로 켜고 끔, 처음은 켜짐): 패드 테두리(바깥 한 줄 76개)는 늘 켜 두고,
//   기준보다 가장 밝아진 센서 둘레 3 × 3의 가중 중심에 4 × 4를 채워 그린다(35 mm 큐브 바로 밑, LED 약 4칸).
//   센서 (r, c)는 LED 줄 k = 2r + 1.5, 열 i = 2c + 1.5(LED 4개의 정중앙, docs/01-하드웨어/02-패드.md 2절).
//   전류: 384 × 2.5 mA + 76 × 3 × 20 mA × 16/255 + 16 × 3 × 20 mA × 40/255 ≈ 1.40 A ≤ 4 A(03 3.1절 식) [계산]
//   기준은 부팅 뒤 첫 스캔(키 b로 다시 잡음). 패드에 빛을 올린 채 켜면 그 빛이 기준에 들어간다.
const uint16_t TRACK_ON_MV = 100, TRACK_OFF_MV = 60;  // 기준보다 이만큼 밝아지면 켜고, 이 아래면 끈다 [가정, T4 누설 시험 전]
const uint8_t TRACK_LEVEL = 40, BORDER_LEVEL = 16;    // 4 × 4 큐브 자리, 테두리 밝기(흰색)
bool track = true, ledReady = false, needBase = true, shown = false;
int shownK = 0, shownI = 0;
uint16_t base[ROWS][COLS];
bool ledOff = false;                              // 키 o로 끈 뒤에는 어댑터가 있어도 다시 켜지 않는다(T12 시험)

// ---- 화면 창 표시(위치 표시 모드에서): PC(pad_view.py)가 보낸 창 그림을 LED 24 × 16칸 전체에 그린다. 창 칸은 테두리를 덮는다.
//   줄 형식: 'W' + 384글자 + '\n'. 글자 하나 = 한 칸(위 줄부터, 왼쪽부터), '.' = 끔, '1' ~ '6' = WIN_COLOR 번호.
//   화면을 패드 LED 전체에 그대로 늘려 맞춘다(화면 위 = 패드 먼 쪽 = LED 줄 0). 어느 창의 테두리를 그릴지·가려진 창 빼기는 PC가 정한다.
//   전류: 384칸을 모두 흰색 WIN_LEVEL로 켜도 384 × 2.5 mA + 384 × 3 × 20 mA × 12/255 ≈ 2.0 A ≤ 4 A [계산]
const uint8_t WIN_COLS = ROW_LEDS, WIN_ROWS = NUM_CHAINS * 4;   // 24 × 16
const uint8_t WIN_LEVEL = 12;
const uint8_t WIN_COLOR[6][3] = {{0, 1, 1}, {1, 1, 0}, {1, 0, 1}, {1, 0, 0}, {1, 1, 1}, {0, 0, 1}};   // 청록·노랑·자홍·빨강·흰·파랑(× WIN_LEVEL)
char winCell[WIN_ROWS][WIN_COLS];                 // 받은 창 그림. 처음은 비어 있음
int winLen = -1;                                  // 'W' 줄을 받는 중이면 지금까지 받은 글자 수, 아니면 -1
char winBuf[WIN_ROWS * WIN_COLS];
bool btnDown = false;                             // 옆 버튼이 눌려 있는 동안 테두리가 파랑
volatile bool bleLinked = false;                 // BLE 큐브와 연결됨. 테두리가 흰색 → 초록으로 바뀐다(BLE 태스크가 쓰고 loop가 그린다)

// 부팅 직후 GPIO17 LOW(setup 전까지 떠 있지 않게)
void initVariant() {
  pinMode(LED_EN, OUTPUT);
  digitalWrite(LED_EN, LOW);
}

void selectChannel(uint8_t ch) {
  for (uint8_t b = 0; b < 4; b++) digitalWrite(MUX_S[b], (ch >> b) & 1);
  delayMicroseconds(settleUs);
}

uint16_t readMv(uint8_t pin) {
  uint16_t v[READS];
  for (uint8_t i = 0; i < READS; i++) {            // 삽입 정렬
    uint16_t x = analogReadMilliVolts(pin);
    int8_t j = i;
    while (j > 0 && v[j - 1] > x) { v[j] = v[j - 1]; j--; }
    v[j] = x;
  }
  return (v[READS / 2 - 1] + v[READS / 2]) / 2;
}

// 부팅 자가진단(설계서 5.4절): ch15 영점이 범위를 벗어나면 그 먹스 경로 불량
void selfCheck() {
  selectChannel(ZERO_CH);
  for (uint8_t m = 0; m < ROWS; m++) {
    uint16_t z = readMv(MUX_SIG[m]);
    Serial.printf("# selfcheck mux%u zero=%u mV %s\n", m, z, z <= ZERO_MAX_MV ? "PASS" : "FAIL");
  }
}

// 03 3.2절 I_est = N_on × Iq + (Σ r·Ir + Σ g·Ig + Σ b·Ib)/255. I_CAP_A를 넘으면 검정을 보낸다
void showPattern() {
  uint8_t L = hi ? 255 : LED_TEST_LEVEL;
  uint8_t r = (col == 0 || col == 1) ? L : 0, g = (col == 0 || col == 2) ? L : 0, b = (col == 0 || col == 3) ? L : 0;
  uint16_t n = pat == 0 ? 0 : pat == 1 ? 1 : pat == 2 ? ROW_LEDS : NUM_LEDS;   // 체인마다 켜는 개수
  float iEst = (NUM_CHAINS * NUM_LEDS * IQ_MA + NUM_CHAINS * n * (r + g + b) * ICH_MA / 255) / 1000;
  bool blocked = iEst > I_CAP_A;
  if (blocked) n = 0;
  ledOn = n > 0;
  for (uint8_t c = 0; c < NUM_CHAINS; c++) {
    leds[c].clear();
    if (n) leds[c].fill(leds[c].Color(r, g, b), 0, n);   // fill()의 개수 0은 '끝까지'라 n = 0이면 부르지 않는다
    leds[c].show();          // show()는 전송이 끝날 때까지 기다리므로 4체인 순차 호출로 충분(시험용. 실물은 동시 RMT 송신, 설계서 6절)
  }
  Serial.printf("# pattern %u color %c level %u I_est %.2f A%s\n", pat, "WRGB"[col], L, iEst, blocked ? " BLOCKED" : "");
}

// LED 줄 k(0 ~ 15), 열 i(0 ~ 23). 판 밖은 그리지 않는다
void setLed(int k, int i, uint32_t color) {
  if (k < 0 || k >= NUM_CHAINS * 4 || i < 0 || i >= ROW_LEDS) return;
  const bool UP[NUM_CHAINS] = {true, false, false, true};  // 체인 0·3은 묶음 끝 줄로 들어가 위로 간다(02-패드 5.2절)
  uint8_t j = UP[k / 4] ? 3 - k % 4 : k % 4;               // 데이터가 지나가는 순서로 몇 번째 줄인가
  leds[k / 4].setPixelColor(j * ROW_LEDS + (j % 2 == 0 ? i : ROW_LEDS - 1 - i), color);
}

void drawTrack(bool on, int k0, int i0) {  // k0·i0 = 4 × 4의 왼쪽 위. 테두리는 on과 상관없이 그린다
  for (uint8_t c = 0; c < NUM_CHAINS; c++) leds[c].clear();
  const int K = NUM_CHAINS * 4;              // 16줄
  uint32_t edge = btnDown   ? leds[0].Color(0, 0, BORDER_LEVEL)                    // 옆 버튼 누르는 중 = 파랑
               : bleLinked ? leds[0].Color(0, BORDER_LEVEL, 0)                    // BLE 연결됨 = 초록(전류는 흰색보다 적다)
                           : leds[0].Color(BORDER_LEVEL, BORDER_LEVEL, BORDER_LEVEL);
  for (int i = 0; i < ROW_LEDS; i++) { setLed(0, i, edge); setLed(K - 1, i, edge); }
  for (int k = 1; k < K - 1; k++) { setLed(k, 0, edge); setLed(k, ROW_LEDS - 1, edge); }
  for (int r = 0; r < WIN_ROWS; r++)         // 창 그림은 테두리 위에, 큐브 자리는 그 위에 그린다
    for (int c = 0; c < WIN_COLS; c++) {
      char ch = winCell[r][c];
      if (ch < '1' || ch > '6') continue;
      const uint8_t *w = WIN_COLOR[ch - '1'];
      setLed(r, c, leds[0].Color(w[0] * WIN_LEVEL, w[1] * WIN_LEVEL, w[2] * WIN_LEVEL));
    }
  if (on) {
    uint32_t w = leds[0].Color(TRACK_LEVEL, TRACK_LEVEL, TRACK_LEVEL);
    for (int dk = 0; dk < 4; dk++)
      for (int di = 0; di < 4; di++) setLed(k0 + dk, i0 + di, w);
  }
  for (uint8_t c = 0; c < NUM_CHAINS; c++) leds[c].show();
  ledOn = true;
}

void trackUpdate(uint16_t mv[ROWS][COLS]) {
  if (needBase) {
    memcpy(base, mv, sizeof(base));
    needBase = false;
    Serial.println("# track base saved");
  }
  int dmax = 0, r0 = 0, c0 = 0;
  for (int r = 0; r < ROWS; r++)
    for (int c = 0; c < COLS; c++)
      if ((int)mv[r][c] - base[r][c] > dmax) { dmax = (int)mv[r][c] - base[r][c]; r0 = r; c0 = c; }
  bool on = dmax >= (shown ? TRACK_OFF_MV : TRACK_ON_MV);
  int k0 = 0, i0 = 0;
  if (on) {
    float sw = 0, sr = 0, sc = 0;
    for (int r = r0 - 1; r <= r0 + 1; r++)
      for (int c = c0 - 1; c <= c0 + 1; c++) {
        if (r < 0 || r >= ROWS || c < 0 || c >= COLS) continue;
        int d = (int)mv[r][c] - base[r][c];
        if (d > 0) { sw += d; sr += r * d; sc += c * d; }
      }
    k0 = lroundf(2 * sr / sw);      // 중심 2r + 1.5에서 4 × 4 반 폭 1.5를 뺀 왼쪽 위
    i0 = lroundf(2 * sc / sw);
  }
  if (on == shown && (!on || (k0 == shownK && i0 == shownI))) return;
  shown = on; shownK = k0; shownI = i0;
  if (ledReady) drawTrack(on, k0, i0);
  if (on) Serial.printf("# track r%d c%d +%d mV -> LED rows %d-%d cols %d-%d\n", r0, c0, dmax, k0, k0 + 3, i0, i0 + 3);
  else Serial.println("# track off");
}

// ---- BLE 연결 시험(ble_link_pad와 같은 동작. 큐브 쪽 짝: hardware/work/cube/firmware/ble_link_cube)
//   규격 서비스 UUID로 광고하는 큐브 하나를 수동 스캔으로 찾아 연결한다(01-BLE 1절: 개시 제한 2000 ms, MTU 256, 간격 30 ms, supervision 2.0 s, +9 dBm).
//   큐브가 50 ms마다 보내는 순번으로 빠짐을 센다. 끊기면 다시 찾는다.
//   연결은 최대 2 s 막히므로 따로 태스크에서 돈다. 태스크는 Serial을 쓰지 않고 줄을 큐에 넣고, loop가 CSV 줄 사이에만 찍는다(CSV 줄이 깨지지 않게).
//   시험 전용: 본 펌웨어는 Arduino BLE 클래스 대신 NimBLE C API를 쓴다(02-펌웨어/01-구조-빌드 금지 표).
static BLEUUID BLE_SERVICE("92707afe-9ddd-4585-8e49-0b307dcd400e");   // 규격 서비스
static BLEUUID BLE_TEST("85d6e161-9748-456d-aa57-2514a835ea05");      // 시험 특성, ble_link_cube와 같은 값
const uint8_t BLE_MSG_LEN = 96;
QueueHandle_t bleMsgQ;
BLEClient *bleClient;
BLEAdvertisedDevice *volatile bleFound = nullptr;   // 스캔 콜백(호스트 태스크)이 쓰고 bleTask가 읽는다
volatile bool bleDown = false, bleHaveSeq = false;
volatile uint32_t bleRx = 0, bleLost = 0, bleLastSeq = 0;

void bleSay(const char *fmt, ...) {
  char m[BLE_MSG_LEN];
  va_list a;
  va_start(a, fmt);
  vsnprintf(m, sizeof m, fmt, a);
  va_end(a);
  xQueueSend(bleMsgQ, m, 0);                        // 큐가 차면 그 줄은 버린다
}

class BleScanCb : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice d) override {
    if (bleFound || !d.isAdvertisingService(BLE_SERVICE)) return;
    bleFound = new BLEAdvertisedDevice(d);
    BLEDevice::getScan()->stop();
  }
};

class BleClientCb : public BLEClientCallbacks {
  void onConnect(BLEClient *) override {}
  void onDisconnect(BLEClient *) override { bleDown = true; }
};

void bleOnNotify(BLERemoteCharacteristic *, uint8_t *p, size_t n, bool) {
  if (n != 4) return;
  uint32_t s;
  memcpy(&s, p, 4);
  if (bleHaveSeq && s > bleLastSeq + 1) bleLost += s - bleLastSeq - 1;
  bleLastSeq = s;
  bleHaveSeq = true;
  bleRx++;
}

void bleRescan() {
  bleDown = false;
  delete bleFound;
  bleFound = nullptr;
  BLEDevice::getScan()->start(0, nullptr, false);   // 무기한, 큐브를 찾으면 콜백이 멈춘다
}

bool bleConnect() {
  if (!bleClient->connectTimeout(bleFound, 2000)) return false;
  bleClient->setMTU(256);
  bleClient->updateConnParams(24, 24, 0, 200);      // 24 × 1.25 ms = 30 ms, supervision 200 × 10 ms = 2.0 s
  bleClient->getServices();                         // 재연결 때 지난 연결의 서비스 캐시를 버리고 다시 탐색한다
  BLERemoteService *svc = bleClient->getService(BLE_SERVICE);
  BLERemoteCharacteristic *chr = svc ? svc->getCharacteristic(BLE_TEST) : nullptr;
  if (!chr || !chr->canNotify()) {
    bleSay("# ble test characteristic not found");
    bleClient->disconnect();
    return false;
  }
  bleHaveSeq = false;
  bleRx = bleLost = 0;
  chr->registerForNotify(bleOnNotify);
  return true;
}

void bleTask(void *) {
  BLEDevice::init("");
  BLEDevice::setPower(ESP_PWR_LVL_P9);
  bleClient = BLEDevice::createClient();
  bleClient->setClientCallbacks(new BleClientCb());
  BLEScan *scan = BLEDevice::getScan();
  scan->setAdvertisedDeviceCallbacks(new BleScanCb());
  scan->setActiveScan(false);                       // 수동 스캔(큐브는 스캔 응답이 없다)
  scan->setInterval(61);                            // ms. 규격 itvl 0x0061 = 60.625 ms
  scan->setWindow(15);                              // ms. 규격 window 0x0018 = 15 ms
  bleSay("# ble pad %s scanning", BLEDevice::getAddress().toString().c_str());
  scan->start(0, nullptr, false);
  uint32_t rxPrev = 0, lastStat = 0;
  for (;;) {
    if (bleFound && !bleClient->isConnected() && !bleDown) {
      uint32_t t0 = millis();
      bleSay("# ble found cube %s rssi %d", bleFound->getAddress().toString().c_str(), bleFound->getRSSI());
      if (bleConnect()) {
        bleSay("# ble link up in %lu ms", (unsigned long)(millis() - t0));
        bleLinked = true;
        rxPrev = 0;
        lastStat = millis();
      } else {
        bleSay("# ble connect failed, scanning again");
        bleRescan();
      }
    }
    if (bleDown) {
      bleSay("# ble link down (lost total %lu), scanning again", (unsigned long)bleLost);
      bleLinked = false;
      bleRescan();
    }
    if (bleClient->isConnected() && millis() - lastStat >= 10000) {   // pad_view 메시지 칸이 10줄이라 드물게 찍는다
      uint32_t r = bleRx;
      bleSay("# ble rssi %d dBm, mtu %u, rx %lu / 10 s (expect 200), lost %lu",
             bleClient->getRssi(), bleClient->getMTU(), (unsigned long)(r - rxPrev), (unsigned long)bleLost);
      rxPrev = r;
      lastStat = millis();
    }
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}

void setup() {
  esp_log_level_set("*", ESP_LOG_NONE);           // 코어 로그가 CSV에 섞이지 않게
  Serial.setRxBufferSize(1024);                   // 창 그림 줄(386 B)이 센서를 읽는 동안 한꺼번에 와도 넘치지 않게(기본 256 B). begin 전에 해야 한다
  Serial.begin(115200);
  memset(winCell, '.', sizeof winCell);
  for (uint8_t b = 0; b < 4; b++) pinMode(MUX_S[b], OUTPUT);
  analogSetAttenuation(ADC_6db);                  // 첫 읽기 전 전역 6 dB(설계서 5.1절). 핀별 감쇠는 쓰지 않는다
  for (uint8_t c = 0; c < NUM_CHAINS; c++) leds[c].begin();
  pinMode(BTN, INPUT_PULLUP);
  pinMode(ADAPTER_N, INPUT);
  if (digitalRead(ADAPTER_N)) {
    Serial.println("# ADAPTER OFF");              // 어댑터 없음: LED_EN은 LOW 그대로
  } else {
    digitalWrite(LED_EN, HIGH);                   // 켜기: GPIO38 LOW 확인 → LED_EN HIGH → 20 ms → 검정 프레임(03 2.15)
    delay(20);
    showPattern();                                // pat 0 = 검정
    ledReady = true;                              // 위치 표시가 LED를 그려도 된다
    if (track) drawTrack(false, 0, 0);            // 검정 프레임 뒤 테두리
  }
  delay(500);
  selfCheck();
  Serial.println("# keys: p = pattern, c = color W/R/G/B, 9 = 255 (row pattern only), l = all on/off (T4), o = black + LED_EN LOW (T12), h = halt (T12), + / - = settle ±50 us (T5), z = selfcheck, t = track on/off, b = track base, W<384 chars> = screen windows");
  Serial.print("ms,led,settle_us");
  for (uint8_t r = 0; r < ROWS; r++) for (uint8_t c = 0; c < COLS; c++) Serial.printf(",r%uc%u", r, c);
  Serial.println(",gpio38");
  // 재부팅 원인 가르기(pad_view는 메시지 마지막 10줄만 보여 주므로 setup 끝에 찍는다): USB = 포트를 여는 쪽 신호, BROWNOUT·PWR_GLITCH = 전원, PANIC·*WDT = 펌웨어
  const char *RST[] = {"UNKNOWN", "POWERON", "EXT", "SW", "PANIC", "INT_WDT", "TASK_WDT", "WDT",
                       "DEEPSLEEP", "BROWNOUT", "SDIO", "USB", "JTAG", "EFUSE", "PWR_GLITCH", "CPU_LOCKUP"};
  esp_reset_reason_t why = esp_reset_reason();
  Serial.printf("# reset reason %d %s\n", why, why < 16 ? RST[why] : "?");
  bleMsgQ = xQueueCreate(8, BLE_MSG_LEN);
  xTaskCreatePinnedToCore(bleTask, "ble", 8192, nullptr, 1, nullptr, 0);   // loop(코어 1)와 다른 코어
  enableLoopWDT();                                // 설치본 기본 5 s. 키 h로 멈추면 약 5 s 뒤 패닉 재부팅(T12 7행)
}

void loop() {
  while (Serial.available()) {
    char k = Serial.read();
    if (winLen >= 0) {                              // 창 그림 줄을 받는 중: 줄 끝까지 키로 읽지 않는다('9'·'b' 같은 글자가 섞여도)
      if (k == '\n') {
        if (winLen == WIN_ROWS * WIN_COLS) {
          memcpy(winCell, winBuf, sizeof winCell);
          if (ledReady && track) drawTrack(shown, shownK, shownI);
        } else {
          Serial.printf("# window line ignored: %d chars (expect %d)\n", winLen, WIN_ROWS * WIN_COLS);
        }
        winLen = -1;
      } else if (k != '\r' && winLen < (int)sizeof winBuf) {
        winBuf[winLen++] = k;
      } else if (k != '\r') {
        winLen++;                                   // 너무 긴 줄: 세기만 하고 줄 끝에서 버린다
      }
      continue;
    }
    if (k == 'W') { winLen = 0; continue; }
    if (k == 'p' || k == 'l' || k == 'c' || k == 'o') track = false;   // 시험 패턴을 고르면 위치 표시가 덮어쓰지 않게 끈다
    if (k == 'p') { pat = (pat + 1) % 4; hi = false; showPattern(); }
    else if (k == 'l') { pat = pat ? 0 : 3; hi = false; showPattern(); }
    else if (k == 'c') { col = (col + 1) % 4; showPattern(); }
    else if (k == '9' && pat == 2) { hi = !hi; showPattern(); }
    else if (k == 'o') { pat = 0; hi = false; showPattern(); digitalWrite(LED_EN, LOW); ledReady = false; ledOff = true; }   // 끄기: 검정 프레임 → LED_EN LOW
    else if (k == 'h') while (1) {}                 // 펌웨어 정지
    else if (k == '+') settleUs += 50;
    else if (k == '-' && settleUs >= 50) settleUs -= 50;
    else if (k == 'z') selfCheck();
    else if (k == 't') {
      track = !track; shown = false; pat = 0;
      if (ledReady) { if (track) drawTrack(false, 0, 0); else showPattern(); }   // 켜면 테두리, 끄면 검정
      Serial.println(track ? "# track on" : "# track off");
    }
    else if (k == 'b') needBase = true;
  }

  uint32_t t0 = millis();
  uint16_t mv[ROWS][COLS];
  for (uint8_t c = 0; c < COLS; c++) {             // 주소 하나를 고르고 먹스마다 읽는다
    selectChannel(c);
    for (uint8_t r = 0; r < ROWS; r++) mv[r][c] = readMv(MUX_SIG[r]);
  }

  Serial.printf("%lu,%u,%u", (unsigned long)t0, ledOn, settleUs);
  for (uint8_t r = 0; r < ROWS; r++) for (uint8_t c = 0; c < COLS; c++) Serial.printf(",%u", mv[r][c]);
  Serial.printf(",%d\n", digitalRead(ADAPTER_N));
  // 어댑터 감지를 계속 본다(펌웨어 03 1절: 켜기 200 ms 연속 LOW, 끄기 2번 연속 HIGH). 부팅 때 한 번만 읽으면 그 순간 튄 값에 LED가 리셋까지 꺼진다
  static uint32_t adpLowSince = 0;
  static uint8_t adpHighCount = 0;
  bool adapter = !digitalRead(ADAPTER_N);
  if (adapter) {
    adpHighCount = 0;
    if (!adpLowSince) adpLowSince = millis();
    if (!ledReady && !ledOff && millis() - adpLowSince >= 200) {
      digitalWrite(LED_EN, HIGH);                  // 켜기 순서는 setup과 같다: LED_EN HIGH → 20 ms → 검정 프레임
      delay(20);
      pat = 0; hi = false; showPattern();
      ledReady = true;
      if (track) { shown = false; drawTrack(false, 0, 0); }
      Serial.println("# ADAPTER ON: LED_EN HIGH");
    }
  } else {
    adpLowSince = 0;
    if (ledReady && ++adpHighCount >= 2) {
      pat = 0; hi = false; showPattern();          // 끄기: 검정 프레임 → LED_EN LOW
      digitalWrite(LED_EN, LOW);
      ledReady = false;
      Serial.println("# ADAPTER OFF: LED_EN LOW");
    }
  }
  if (track) trackUpdate(mv);
  // 옆 버튼: 30 ms 떨림 거름. 길게(2 s 이상)·짧게는 [미정 F10]의 기준값으로 메시지만 나눈다(잠들기·화면 전환은 아직 안 함)
  static bool btnRaw = false;
  static uint32_t btnChange = 0, btnSince = 0;
  bool raw = !digitalRead(BTN);
  if (raw != btnRaw) { btnRaw = raw; btnChange = millis(); }
  if (raw != btnDown && millis() - btnChange >= 30) {
    btnDown = raw;
    if (btnDown) { btnSince = millis(); Serial.println("# button down"); }
    else {
      uint32_t held = millis() - btnSince;
      Serial.printf("# button up after %lu ms (%s)\n", (unsigned long)held, held >= 2000 ? "long" : "short");
    }
  }
  static bool linkShown = false, btnShown = false;  // BLE·버튼 상태가 바뀌면 테두리 색을 다시 그린다(위치 표시 모드에서만)
  if (bleLinked != linkShown || btnDown != btnShown) {
    linkShown = bleLinked;
    btnShown = btnDown;
    if (ledReady && track) drawTrack(shown, shownK, shownI);
  }
  char bleMsg[BLE_MSG_LEN];
  while (xQueueReceive(bleMsgQ, bleMsg, 0)) Serial.println(bleMsg);   // BLE 태스크가 남긴 줄

  while (millis() - t0 < PERIOD_MS) delay(1);
}
