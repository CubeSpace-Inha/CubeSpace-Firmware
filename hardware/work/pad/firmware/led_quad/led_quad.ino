// LED 2×2 표시 시험: 패드 LED 24열 × 16줄 전체를 가로·세로 반씩 나눠 네 칸을 다른 색으로 켠다.
// 보드: Waveshare ESP32-C3-Zero(arduino-esp32 3.3.12), 라이브러리: Adafruit NeoPixel. LED: WS2812B계 5 V.
// 배선: 데이터선 0 ~ 3의 DIN ← 보드 0·1·3·4, LED GND ← 보드 GND(5 V 전원 GND와 공통), LED 5V ← 5 V 전원.
#include <Adafruit_NeoPixel.h>

const uint8_t PIN[4] = {0, 1, 3, 4};              // 데이터선 c = 줄 4c+1 ~ 4c+4. 2·8·9 스트래핑, 10 보드 LED, 18·19 USB는 피함
const uint8_t COLS = 24, ROWS = 16, PER_LINE = 96;
const bool UP[4] = {true, false, false, true};    // 실물 배선: 데이터선 0·3은 묶음 끝 줄(4·16)로 들어가 위로 감, 1·2는 첫 줄로 들어감(docs/01-하드웨어/02-패드.md 5.2절)
const uint8_t L = 8;                              // 밝기(0 ~ 255). 384 × 2.5 mA + 480채널 × 20 mA × 8/255 ≈ 1.3 A(보수 추정)

Adafruit_NeoPixel leds[4] = {
  Adafruit_NeoPixel(PER_LINE, PIN[0], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PER_LINE, PIN[1], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PER_LINE, PIN[2], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PER_LINE, PIN[3], NEO_GRB + NEO_KHZ800),
};
Adafruit_NeoPixel onboard(1, 10, NEO_RGB + NEO_KHZ800);   // 보드 LED(GPIO10). 보드마다 R·G 순서가 다를 수 있으니 색이 다르면 NEO_GRB로

void setup() {
  const uint8_t rgb[4][3] = {{L, 0, 0}, {0, L, 0}, {0, 0, L}, {L, L, 0}};   // 위 왼 빨강, 위 오 초록, 아래 왼 파랑, 아래 오 노랑
  for (uint8_t c = 0; c < 4; c++) leds[c].begin();
  for (uint8_t k = 0; k < ROWS; k++)
    for (uint8_t i = 0; i < COLS; i++) {
      uint8_t q = (k >= ROWS / 2) * 2 + (i >= COLS / 2);
      uint8_t j = UP[k / 4] ? 3 - k % 4 : k % 4;   // 데이터가 지나가는 순서로 몇 번째 줄인가
      uint8_t n = j * COLS + (j % 2 == 0 ? i : COLS - 1 - i);   // 들어간 줄은 왼 → 오, 다음 줄은 오 → 왼(지그재그)
      leds[k / 4].setPixelColor(n, rgb[q][0], rgb[q][1], rgb[q][2]);
    }
  onboard.begin();
  onboard.setPixelColor(0, 0, L, 0);              // 보드 LED 초록 = 스케치가 돈다
  onboard.show();
}

// LED 전원이 보드보다 늦게 들어와도 보이게 계속 다시 보낸다
void loop() {
  for (uint8_t c = 0; c < 4; c++) leds[c].show();
  delay(100);
}
