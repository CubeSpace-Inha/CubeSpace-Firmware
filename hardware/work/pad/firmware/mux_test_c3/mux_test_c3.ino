// 먹스 하나 시험: LOLIN C3 Mini V1 + CD74HC4067 모듈 1개(M0) + 센서 몇 개(C0~)
// 읽기 방식은 pad_test.ino와 같다(채널 고르고 300 µs 대기, 4번 읽어 가운데 둘 평균).
// 보드: Arduino IDE "LOLIN C3 Mini", Tools > USB CDC On Boot = Enabled(내장 USB로 Serial을 보려면 필요).
// ADC 감쇠는 Arduino 기본값(11 dB)을 쓴다. 최종 패드(S3-Zero)는 6 dB다.

#include <Arduino.h>

const uint8_t SIG = 0;                    // 먹스 SIG → GPIO0(ADC1 채널 0), RL 4.7 kΩ·CF 10 nF를 GND로
const uint8_t S[4] = {1, 3, 4, 10};       // 먹스 S0~S3
const uint8_t ZERO_CH = 15;               // GND에 묶은 채널
const uint16_t ZERO_MAX_MV = 30;          // pad_test.ino와 같은 영점 허용 상한
const uint8_t READS = 4;

void selectChannel(uint8_t ch) {
  for (uint8_t b = 0; b < 4; b++) digitalWrite(S[b], (ch >> b) & 1);
  delayMicroseconds(300);
}

uint16_t readMv() {
  uint16_t v[READS];
  for (uint8_t i = 0; i < READS; i++) {   // 삽입 정렬
    uint16_t x = analogReadMilliVolts(SIG);
    int8_t j = i;
    while (j > 0 && v[j - 1] > x) { v[j] = v[j - 1]; j--; }
    v[j] = x;
  }
  return (v[READS / 2 - 1] + v[READS / 2]) / 2;
}

void setup() {
  Serial.begin(115200);
  for (uint8_t b = 0; b < 4; b++) pinMode(S[b], OUTPUT);
  delay(1500);
  Serial.println("# 채널 C0..C15 mV (C15 = 영점)");
}

void loop() {
  uint16_t mv[16];
  for (uint8_t ch = 0; ch < 16; ch++) {
    selectChannel(ch);
    mv[ch] = readMv();
  }
  for (uint8_t ch = 0; ch < 16; ch++) Serial.printf("%s%u", ch ? "," : "", mv[ch]);
  Serial.printf("  | zero %s\n", mv[ZERO_CH] <= ZERO_MAX_MV ? "PASS" : "FAIL");
  delay(300);
}
