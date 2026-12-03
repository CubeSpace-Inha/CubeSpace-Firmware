// 체인마다 점 하나가 첫 줄(LED 24개)을 계속 달리게 해서, 데이터가 끊기는 순간을 눈으로 보는 시험.
// 체인 0 = 빨강(줄 4), 1 = 초록(줄 5), 2 = 파랑(줄 9), 3 = 흰색(줄 16). 점이 멈추면 그 체인의 데이터가 그 순간 끊긴 것이다.
// 50 ms마다 네 체인 모두 새 프레임을 보낸다. 시리얼에 1초마다 보낸 프레임 수와 GPIO38을 찍는다.
// 전류: 384 × 2.5 mA + 점 4개 ≈ 1.0 A [계산]. 켜기 순서는 pad_test와 같다(GPIO38 200 ms LOW → LED_EN HIGH → 20 ms → 프레임, 2번 연속 HIGH면 끔).

#include <Arduino.h>
#include <Adafruit_NeoPixel.h>

const uint8_t LED_PIN[4] = {1, 2, 41, 44};   // 체인 3은 이 Zero에서 GPIO44(RX) → DIN3 선
const uint8_t LED_EN = 17, ADAPTER_N = 38, L = 24;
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
  for (auto &l : leds) l.begin();
}

void loop() {
  static uint32_t t = 0, lastPrint = 0, lowSince = 0, frames = 0;
  static uint8_t pos = 0, highCount = 0;
  static bool on = false;
  bool adapter = !digitalRead(ADAPTER_N);
  if (adapter) {
    highCount = 0;
    if (!lowSince) lowSince = millis();
    if (!on && millis() - lowSince >= 200) {
      digitalWrite(LED_EN, HIGH);
      delay(20);
      for (auto &l : leds) { l.clear(); l.show(); }
      on = true;
      Serial.println("# LED_EN HIGH");
    }
  } else {
    lowSince = 0;
    if (on && ++highCount >= 2) {
      digitalWrite(LED_EN, LOW);
      on = false;
      Serial.println("# adapter gone: LED_EN LOW");
    }
  }
  if (on && millis() - t >= 50) {
    t = millis();
    pos = (pos + 1) % 24;
    for (uint8_t c = 0; c < 4; c++) {
      leds[c].clear();
      leds[c].setPixelColor(pos, leds[c].Color(RGB[c][0], RGB[c][1], RGB[c][2]));
      leds[c].show();
    }
    frames++;
  }
  if (millis() - lastPrint >= 1000) {
    lastPrint = millis();
    Serial.printf("frames/s %lu  gpio38 %d  led_en %d\n", (unsigned long)frames, digitalRead(ADAPTER_N), digitalRead(LED_EN));
    frames = 0;
  }
}
