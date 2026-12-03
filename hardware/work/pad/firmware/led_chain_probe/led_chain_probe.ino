// LED 데이터 체인 하나에 검정 프레임을 쉬지 않고 보내, 데이터선 경로를 멀티미터 DC 전압으로 따라가 보는 시험.
// 보드: ESP32-S3-Zero(패드 제어 기판), 라이브러리: Adafruit NeoPixel.
// 검정(모두 0 비트)만 보내므로 LED는 켜지지 않지만 선에는 펄스가 계속 흘러 DC 전압계에 평균값(0 V보다 큰 값)이 보인다.
// 키: 0 ~ 3 = 그 체인만 계속 보냄, x = 멈춤(선이 LOW로 쉼 = 0 V 기준). 같은 점을 잘 되는 체인과 번갈아 재서 비교한다.
// 켜기 순서는 docs/01-하드웨어/02-패드.md 10.2절·pad_test와 같다: GPIO38 LOW 확인 → LED_EN HIGH → 20 ms → 검정 프레임.

#include <Arduino.h>
#include <Adafruit_NeoPixel.h>

const uint8_t LED_PIN[4] = {1, 2, 41, 44};   // 체인 0 ~ 3 = 줄 1~4, 5~8, 9~12, 13~16 (02-패드 5.2절). 체인 3은 이 Zero에서 GPIO44(RX) → DIN3 선
const uint8_t LED_EN = 17;
const uint8_t ADAPTER_N = 38;

Adafruit_NeoPixel leds[4] = {
  Adafruit_NeoPixel(96, LED_PIN[0], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(96, LED_PIN[1], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(96, LED_PIN[2], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(96, LED_PIN[3], NEO_GRB + NEO_KHZ800),
};
int8_t chain = -1;   // -1 = 보내지 않음

void initVariant() {  // setup 전에 LED_EN을 LOW로 묶는다
  pinMode(LED_EN, OUTPUT);
  digitalWrite(LED_EN, LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(ADAPTER_N, INPUT);
  for (auto &l : leds) { l.begin(); l.clear(); }
}

void loop() {
  static uint32_t last = 0;
  while (Serial.available()) {
    char k = Serial.read();
    if (k >= '0' && k <= '3') chain = k - '0';
    else if (k == 'x') chain = -1;
  }
  bool adapter = !digitalRead(ADAPTER_N);
  if (adapter && !digitalRead(LED_EN)) {
    digitalWrite(LED_EN, HIGH);
    delay(20);
    for (auto &l : leds) l.show();   // 검정 프레임
  } else if (!adapter && digitalRead(LED_EN)) {
    digitalWrite(LED_EN, LOW);       // 어댑터가 빠지면 바로 닫는다(T12 5행)
  }
  if (chain >= 0 && adapter) leds[chain].show();   // 약 3 ms 걸림. 계속 불러 펄스를 이어 보낸다
  if (millis() - last >= 1000) {
    last = millis();
    if (!adapter) Serial.println("어댑터 없음: 보내지 않음 (어댑터를 꽂아야 버퍼가 켜짐)");
    else if (chain < 0) Serial.println("멈춤 (키 0~3 = 체인 고르기)");
    else Serial.printf("체인 %d (GPIO%d) 검정 프레임 계속 보내는 중  [0~3 바꾸기, x 멈춤]\n", chain, LED_PIN[chain]);
  }
}
