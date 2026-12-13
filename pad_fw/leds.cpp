// 패드 LED와 어댑터 감지. 핀·배치·켜고 끄는 순서
#include "leds.h"

#include <Adafruit_NeoPixel.h>
#include <Arduino.h>

namespace {
// GPIO40은 인출선을 단 판에서 DATA3에 이어져 있으므로 출력으로 몰지 않는다
const uint8_t LED_PIN[4] = {1, 2, 41, 44};  // 체인 c = 줄 4c ~ 4c+3
const uint8_t LED_EN = 17;                  // HIGH = 74AHCT125 출력 허용
const uint8_t ADAPTER_N = 38;               // LOW = 어댑터 있음
constexpr uint8_t CHAINS = 4, ROW_LEDS = 24, ROWS = 16;
constexpr uint16_t CHAIN_LEDS = 96;
// 전류: W 줄이 384칸을 모두 흰색으로 채워도 384 × 2.5 mA + 384 × 3 × 20 mA × 12/255 ≈ 2.0 A(실측 전) [계산]
constexpr uint8_t WIN_LEVEL = 12;
// 적외선 감지 표시: 파랑만 켠다. 센서 PT204-6B는 검정 몸체라 760 nm 아래 빛에 거의 반응하지 않는데(Everlight 데이터시트),
// 그 가운데서도 파랑이 가장 멀다: 센서 바로 옆 LED 빛이 센서 값에 섞이는 것을 줄인다. 섞이는 양은 실물로 본다 [실측 필요]
// 384칸이 모두 켜져도 한 색 36/255라 LED 상한 4.0 A 안이다(384칸 흰색, 곧 세 색 12/255가 약 2.0 A)
constexpr uint8_t IR_LEVEL = 36;

Adafruit_NeoPixel leds[CHAINS] = {
    Adafruit_NeoPixel(CHAIN_LEDS, LED_PIN[0], NEO_GRB + NEO_KHZ800),
    Adafruit_NeoPixel(CHAIN_LEDS, LED_PIN[1], NEO_GRB + NEO_KHZ800),
    Adafruit_NeoPixel(CHAIN_LEDS, LED_PIN[2], NEO_GRB + NEO_KHZ800),
    Adafruit_NeoPixel(CHAIN_LEDS, LED_PIN[3], NEO_GRB + NEO_KHZ800),
};
bool ready = false;  // LED_EN HIGH이고 검정 프레임을 보낸 뒤
uint8_t levelPct = 100;  // 앱이 보낸 밝기(bright 줄). 다시 켜지면 100부터
uint32_t lowSince = 0;
uint8_t highCount = 0;

// LED 줄 k(0 ~ 15, 0 = 패드 먼 쪽), 열 i(0 ~ 23). 체인 0·3은 묶음 끝 줄로 들어가 위로 간다
bool setLed(int k, int i, uint32_t color) {
  if (k < 0 || k >= ROWS || i < 0 || i >= ROW_LEDS) return false;
  const bool UP[CHAINS] = {true, false, false, true};
  uint8_t j = UP[k / 4] ? 3 - k % 4 : k % 4;  // 데이터가 지나가는 순서로 몇 번째 줄인가
  const uint8_t pixel = j * ROW_LEDS + (j % 2 == 0 ? i : ROW_LEDS - 1 - i);
  auto& chain = leds[k / 4];
  if (chain.getPixelColor(pixel) == color) return false;
  chain.setPixelColor(pixel, color);
  return true;
}

bool onEdge(int k, int i) { return k == 0 || k == ROWS - 1 || i == 0 || i == ROW_LEDS - 1; }

void showAll() {
  for (auto& l : leds) l.show();  // show()는 전송이 끝날 때까지 기다린다(체인당 약 3 ms)
}

void black() {
  for (auto& l : leds) l.clear();
  showAll();
}
}  // namespace

// setup보다 먼저: GPIO17을 LOW로 잡아 LED에 데이터가 가지 않게
extern "C" void initVariant() {
  pinMode(LED_EN, OUTPUT);
  digitalWrite(LED_EN, LOW);
}

void ledsBegin() {
  for (auto& l : leds) l.begin();
  pinMode(ADAPTER_N, INPUT);
}

int ledsPoll(uint32_t now) {
  if (!digitalRead(ADAPTER_N)) {
    highCount = 0;
    if (!lowSince) lowSince = now ? now : 1;
    if (!ready && now - lowSince >= 200) {
      digitalWrite(LED_EN, HIGH);  // 켜기: LED_EN HIGH → 20 ms → 검정 프레임(03 2.15)
      delay(20);
      black();
      ready = true;
      return 1;
    }
    return 0;
  }
  lowSince = 0;
  if (ready && ++highCount >= 2) {
    ledsOff();
    return -1;
  }
  return 0;
}

void ledsDraw(const char cells[PL_CELLS], const bool ir[PL_CELLS], const uint8_t fx[PL_CELLS][3], uint8_t borderLevel, uint32_t now) {
  if (!ready) return;
  const uint8_t b = pad_dim(borderLevel, levelPct), win = pad_dim(WIN_LEVEL, levelPct);
  bool changed[CHAINS] = {};
  for (int k = 0; k < ROWS; k++)
    for (int i = 0; i < ROW_LEDS; i++) {
      if (ir[k * ROW_LEDS + i]) {
        changed[k / 4] |= setLed(k, i, Adafruit_NeoPixel::Color(0, 0, pad_dim(IR_LEVEL, levelPct)));
        continue;
      }
      char ch = cells[k * ROW_LEDS + i];
      if (ch == '.') {
        const uint8_t* f = fx[k * ROW_LEDS + i];
        const uint8_t base = onEdge(k, i) ? b : 0;  // 흰 테두리면 세 채널 모두 b
        uint8_t o[3];
        for (int j = 0; j < 3; j++) {
          unsigned v = base + (unsigned)f[j] * win / 255;
          o[j] = v > 255 ? 255 : v;
        }
        // 켜야 할 덧칠이 있으면 가장 밝은 채널이 최소 1(밝기 0이면 아무것도 켜지 않는다)
        if (win > 0 && (f[0] | f[1] | f[2]) && !(o[0] | o[1] | o[2])) {
          int m = f[0] >= f[1] && f[0] >= f[2] ? 0 : (f[1] >= f[2] ? 1 : 2);
          o[m] = 1;
        }
        changed[k / 4] |= setLed(k, i, Adafruit_NeoPixel::Color(o[0], o[1], o[2]));
        continue;
      }
      uint8_t rgb[3];
      pl_cell_color(ch, now, win, rgb);
      changed[k / 4] |= setLed(k, i, Adafruit_NeoPixel::Color(rgb[0], rgb[1], rgb[2]));
    }
  for (uint8_t c = 0; c < CHAINS; c++)
    if (changed[c]) leds[c].show();
}

void ledsSetLevel(uint8_t pct) { levelPct = pct > 100 ? 100 : pct; }

void ledsFlashBorder() {
  if (!ready) return;
  const uint32_t w = Adafruit_NeoPixel::Color(PAD_BORDER_PEAK, PAD_BORDER_PEAK, PAD_BORDER_PEAK);
  for (auto& l : leds) l.clear();
  for (int k = 0; k < ROWS; k++)
    for (int i = 0; i < ROW_LEDS; i++)
      if (onEdge(k, i)) setLed(k, i, w);
  showAll();
}

void ledsOff() {
  if (ready) black();
  digitalWrite(LED_EN, LOW);
  ready = false;
}
