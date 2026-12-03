// LED 데이터 핀 4개 자가 진단: 멀티미터 없이 Zero가 제 핀을 직접 읽어 판정한다. 시험 전용(Serial 사용).
// 1초마다 핀마다 잰다. LED_EN은 계속 LOW라 LED는 켜지지 않는다(USB만 꽂아도 된다).
//   신호: RMT로 검정 프레임(0 비트만)을 보내는 동안 핀 레벨을 읽는다. HIGH 비율이 약 33 %면 코드와 칩이 신호를 만들고 있다.
//   선:   핀을 잠깐 HIGH로 채운 뒤 입력으로 놓고 LOW가 될 때까지 시간(µs)을 잰다. 데이터 기판 RP 100 kΩ 풀다운까지
//         이어져 있으면 수 µs 안에 떨어지고, 핀에서 선이 끊겨 있으면 훨씬 오래 걸린다.
//   닿음: 선이 끊긴 핀만 내부 풀업을 켜고 읽는다. 그 핀의 인출 구멍(심선 끝)을 GND에 대면 LOW가 된다.
//         대도 HIGH로 남으면 그 구멍은 칩과 이어져 있지 않다(끊긴 곳이 Zero 밑).

#include <Arduino.h>
#include "driver/gpio.h"

const uint8_t LED_PIN[4] = {1, 2, 41, 44};   // 체인 0 ~ 3. 체인 3은 이 Zero에서 GPIO44(RX) → DIN3 선
const uint8_t LED_EN = 17;
const uint32_t BITS = 96 * 24;               // 체인당 LED 96개 × 24비트
const uint32_t WIRE_US = 60;                 // 이보다 빨리 떨어지면 이어진 것. 이어짐 ≈ 100 kΩ × 수십 pF = 수 µs, 끊김 ≥ 약 200 µs(누설 50 nA·5 pF 최악) [계산]
rmt_data_t frame[BITS];

void initVariant() {
  pinMode(LED_EN, OUTPUT);
  digitalWrite(LED_EN, LOW);
}

// 선: HIGH로 채우고 놓은 뒤 LOW까지 걸린 시간(µs). 200 ms를 넘으면 그만 잰다
uint32_t dischargeUs(uint8_t pin) {
  pinMode(pin, OUTPUT);                      // 풀업·풀다운 없음
  digitalWrite(pin, HIGH);
  delayMicroseconds(20);
  uint32_t t0 = micros();
  gpio_set_direction((gpio_num_t)pin, GPIO_MODE_INPUT);
  while (gpio_get_level((gpio_num_t)pin) && micros() - t0 < 200000) {}
  return micros() - t0;
}

// 닿음: 내부 풀업만 켜고 읽어 LOW면 밖에서 GND에 닿아 있다
bool touchesGnd(uint8_t pin) {
  pinMode(pin, INPUT_PULLUP);
  delayMicroseconds(200);
  bool low = !gpio_get_level((gpio_num_t)pin);
  pinMode(pin, INPUT);
  return low;
}

// 신호: RMT 송신 중 핀이 HIGH인 비율(%). rmtInit 실패는 255
uint8_t highPercent(uint8_t pin) {
  if (!rmtInit(pin, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000)) return 255;
  gpio_input_enable((gpio_num_t)pin);        // 출력은 그대로 두고 핀 레벨만 읽을 수 있게
  rmtWriteAsync(pin, frame, BITS);           // 약 2.8 ms 동안 나간다
  delayMicroseconds(300);
  const uint32_t N = 3000;
  uint32_t hi = 0;
  for (uint32_t i = 0; i < N; i++) hi += gpio_get_level((gpio_num_t)pin);
  while (!rmtTransmitCompleted(pin)) delay(1);
  rmtDeinit(pin);
  return hi * 100 / N;
}

void setup() {
  Serial.begin(115200);
  for (uint32_t i = 0; i < BITS; i++) frame[i] = {4, 1, 8, 0};   // 0 비트: 0.4 µs HIGH, 0.8 µs LOW(10 MHz 기준) = HIGH 33 %
}

void loop() {
  bool sigAll = true, wireAll = true;
  for (uint8_t c = 0; c < 4; c++) {
    uint8_t pin = LED_PIN[c];
    uint32_t us = dischargeUs(pin);
    bool wire = us < WIRE_US;
    bool touch = !wire && touchesGnd(pin);
    uint8_t pct = highPercent(pin);
    bool sig = pct >= 20 && pct <= 45;
    sigAll &= sig;
    wireAll &= wire;
    Serial.printf("체인 %u GPIO%-2u | 신호 %3u %% %s | 선 %6lu us %s%s\n", c, pin, pct, sig ? "정상" : "이상",
                  (unsigned long)us, wire ? "이어짐" : "끊김",
                  wire ? "" : touch ? " | 구멍이 GND에 닿음 = 칩까지 이어짐" : " | 구멍을 GND에 대도 이 글이면 Zero 밑에서 끊김");
  }
  Serial.println(!sigAll ? "판정: 신호가 안 나오는 핀이 있음 = 코드·칩 쪽\n"
                 : !wireAll ? "판정: 코드·칩은 정상. '끊김' 핀은 Zero 핀과 데이터 기판 사이가 끊김\n"
                 : "판정: 네 핀 모두 신호·선 정상\n");
  delay(1000);
}
