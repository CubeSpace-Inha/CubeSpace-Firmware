// 체인마다 다른 색으로 첫 줄(LED 24개)만 켜서, 데이터선이 제 체인으로 가는지 눈으로 확인하는 시험.
// 체인 0 = 빨강, 1 = 초록, 2 = 파랑, 3 = 흰색. 첫 줄은 데이터가 들어가는 줄이다:
//   체인 0 → 줄 4, 체인 1 → 줄 5, 체인 2 → 줄 9, 체인 3 → 줄 16 (02-패드 5.2절, 0·3은 묶음 끝 줄로 들어감).
// 전류: 384 × 2.5 mA + 96개 × 한 색 20 mA × 16/255(흰색 줄은 세 색) ≈ 1.1 A [계산].
// 켜기 순서는 pad_test와 같다: GPIO38 LOW 확인 → LED_EN HIGH → 20 ms → 프레임. 어댑터가 빠지면 LED_EN LOW.

#include <Arduino.h>
#include <Adafruit_NeoPixel.h>

const uint8_t LED_PIN[4] = {1, 2, 41, 44};   // 체인 3: GPIO40 → 15 → 44(옆면 반구멍 RX) → DIN3 선
const uint8_t LED_EN = 17, ADAPTER_N = 38, L = 16;
const uint8_t RGB[4][3] = {{L, 0, 0}, {0, L, 0}, {0, 0, L}, {L, L, L}};

Adafruit_NeoPixel leds[4] = {
  Adafruit_NeoPixel(96, LED_PIN[0], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(96, LED_PIN[1], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(96, LED_PIN[2], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(96, LED_PIN[3], NEO_GRB + NEO_KHZ800),
};

void initVariant() {
  pinMode(LED_EN, OUTPUT);
  digitalWrite(LED_EN, LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(ADAPTER_N, INPUT);
  for (uint8_t c = 0; c < 4; c++) {
    leds[c].begin();
    leds[c].clear();
    leds[c].fill(leds[c].Color(RGB[c][0], RGB[c][1], RGB[c][2]), 0, 24);
  }
}

void loop() {
  static uint32_t last = 0;
  bool adapter = !digitalRead(ADAPTER_N);
  if (adapter && !digitalRead(LED_EN)) {
    digitalWrite(LED_EN, HIGH);
    delay(20);
  } else if (!adapter && digitalRead(LED_EN)) {
    digitalWrite(LED_EN, LOW);
  }
  if (millis() - last >= 500) {
    last = millis();
    if (adapter) for (auto &l : leds) l.show();   // 0.5 s마다 다시 보내 늦게 켜진 줄도 받게 한다
    Serial.println(adapter ? "체인 0 빨강(줄 4) · 1 초록(줄 5) · 2 파랑(줄 9) · 3 흰색(줄 16)" : "어댑터 없음: LED 꺼 둠");
  }
}
