// 패드 LED와 어댑터 감지. 핀·배치·켜고 끄는 순서
#include "leds.h"
#include "pad_fx.h"

#include <Adafruit_NeoPixel.h>
#include <Arduino.h>

#include "pad_logo.h"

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
bool logoShown = false;  // 시작 로고는 부팅 뒤 한 번만
bool logoTimed = false;  // 시작 로고의 1초가 아직 안 지났다
bool logoOn = false;     // 로고가 LED를 잡고 있다(그림은 건너뛴다)
bool logoHold = false;   // 앱과 연결되지 않은 동안 로고를 계속 둔다
uint32_t logoUntil = 0;
uint32_t logoStart = 0;  // 로고 그림을 처음 돌리기 시작한 때(애니메이션의 0초)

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

// 켜질 때와 앱이 없는 동안의 로고: 깜빡이는 큐브 얼굴. logoStart부터 지난 시간에 맞는 프레임을 그린다(바뀐 체인만 보낸다).
// 앱이 정한 밝기(levelPct)를 따른다. 판의 LED 줄 0이 패드 먼 쪽이라 쓰는 사람에게는 위아래가 거꾸로 보인다:
// 그림을 180° 돌려(줄 · 열 모두 뒤집어) 그린다
void drawLogo(uint32_t now) {
  const uint8_t f = pad_logo_frame_at(now - logoStart);
  bool changed[CHAINS] = {};
  for (int k = 0; k < ROWS; k++)
    for (int i = 0; i < ROW_LEDS; i++) {
      const uint32_t c = pad_logo_rgb(f, ROWS - 1 - k, ROW_LEDS - 1 - i);
      changed[k / 4] |= setLed(k, i,
                               Adafruit_NeoPixel::Color(pad_dim((c >> 16) & 0xFF, levelPct), pad_dim((c >> 8) & 0xFF, levelPct),
                                                        pad_dim(c & 0xFF, levelPct)));
    }
  for (uint8_t c = 0; c < CHAINS; c++)
    if (changed[c]) leds[c].show();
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
      if (!logoShown) {  // 시작 로고: 1초 동안 ledsDraw가 그림을 덮지 않는다. delay로 막지 않아 USB 줄 처리는 계속 돈다
        logoShown = logoTimed = logoOn = true;
        logoStart = now;
        logoUntil = now + PAD_LOGO_MS;
        drawLogo(now);
      } else if (logoHold) {  // 앱 없이 다시 켜졌다: 앱이 붙을 때까지
        logoOn = true;
        logoStart = now;
        drawLogo(now);
      }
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
  if (logoOn) {
    if (logoHold || (logoTimed && (int32_t)(now - logoUntil) < 0)) {  // 앱이 일찍 붙어도 시작 로고는 1초 본다
      drawLogo(now);  // 얼굴이 깜빡이도록 프레임을 따라간다
      return;
    }
    logoOn = logoTimed = false;  // 로고 칸은 아래 그림이 setLed로 덮는다
  }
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
        const uint8_t e = onEdge(k, i) ? b : 0;  // 흰 테두리면 세 채널 모두 b
        const uint8_t base[3] = {e, e, e};
        uint8_t o[3];
        fx_mix(base, f, win, o);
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

void ledsLogoHold(bool on) {
  if (on == logoHold) return;
  logoHold = on;
  if (on) {
    if (!ready) return;  // 켜질 때 ledsPoll이 그린다
    if (!logoOn) logoStart = millis();  // 시작 로고가 아직 돌고 있으면 그 애니메이션을 이어 간다
    logoOn = true;
    drawLogo(millis());
  }  // 끄면 ledsDraw가 시작 로고의 1초가 지난 뒤 평소 그림으로 덮는다
}

void ledsSetLevel(uint8_t pct) { levelPct = pct > 100 ? 100 : pct; }

void ledsFlashBorder() {
  if (!ready) return;
  logoOn = logoTimed = false;
  const uint32_t w = Adafruit_NeoPixel::Color(PAD_BORDER_PEAK, PAD_BORDER_PEAK, PAD_BORDER_PEAK);
  for (auto& l : leds) l.clear();
  for (int k = 0; k < ROWS; k++)
    for (int i = 0; i < ROW_LEDS; i++)
      if (onEdge(k, i)) setLed(k, i, w);
  showAll();
}

void ledsOff() {
  logoOn = logoTimed = false;
  if (ready) black();
  digitalWrite(LED_EN, LOW);
  ready = false;
}
