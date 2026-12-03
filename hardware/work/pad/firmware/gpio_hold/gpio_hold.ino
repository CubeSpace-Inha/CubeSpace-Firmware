// LED 데이터 핀 하나를 HIGH로 고정해, 코드가 그 핀을 실제로 움직이는지 멀티미터(DCV 20V)로 확인하는 시험.
// 라이브러리·RMT 없이 digitalWrite만 쓴다. LED_EN은 키 e 전까지 LOW라 버퍼 출력이 막혀 있다. 데이터선을 고정 HIGH로만 두므로 LED는 켜지지 않는다.
// 키: 0 ~ 3 = 그 체인 핀만 HIGH(약 3.3 V), 나머지 LOW. x = 모두 LOW. e = LED_EN 켜기/끄기(어댑터 있을 때만, 버퍼 5 V 쪽 확인용).

#include <Arduino.h>

const uint8_t LED_PIN[4] = {1, 2, 41, 44};   // 체인 0 ~ 3. 체인 3은 이 Zero에서 GPIO44(RX) → DIN3 선
const uint8_t LED_EN = 17;

void initVariant() {
  pinMode(LED_EN, OUTPUT);
  digitalWrite(LED_EN, LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(38, INPUT);
  for (uint8_t p : LED_PIN) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
}

void loop() {
  static int8_t chain = -1;
  static uint32_t last = 0;
  while (Serial.available()) {
    char k = Serial.read();
    if (k == 'e') {  // 버퍼 출력 열기/닫기(어댑터 있을 때만). 열면 AHCT 11번 등 5 V 쪽도 HIGH를 따라간다
      bool on = !digitalRead(LED_EN) && !digitalRead(38);
      digitalWrite(LED_EN, on);
      Serial.println(on ? "# LED_EN HIGH (버퍼 출력 열림)" : "# LED_EN LOW (어댑터 없거나 닫음)");
    }
    if ((k >= '0' && k <= '3') || k == 'x') {
      chain = k == 'x' ? -1 : k - '0';
      for (uint8_t i = 0; i < 4; i++) digitalWrite(LED_PIN[i], i == chain ? HIGH : LOW);
    }
  }
  if (millis() - last >= 1000) {
    last = millis();
    if (chain < 0) Serial.println("모두 LOW  [0~3 = 체인 핀 HIGH, x = 모두 LOW]");
    else Serial.printf("체인 %d = GPIO%d HIGH (읽은 값 %d)\n", chain, LED_PIN[chain], digitalRead(LED_PIN[chain]));
  }
}
