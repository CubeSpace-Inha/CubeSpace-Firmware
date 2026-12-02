// 센서 읽기. 먹스 m = 센서 행 m, 채널 c = 센서 열 c, ch15 = GND(영점). 빛이 셀수록 전압이 올라간다
#include "scan.h"

#include <Arduino.h>

namespace {
// docs/01-하드웨어/02-패드.md 8절. GPIO3 스트래핑은 eFuse 기본값이면 무시되므로 ADC로 쓴다
constexpr uint8_t ROWS = PO_ZEROS;  // 먹스 하나 = 센서 한 행
const uint8_t MUX_SIG[ROWS] = {3, 4, 5, 7, 8, 9, 10};  // 먹스 M0 ~ M6 SIG → ADC1
const uint8_t MUX_S[4] = {11, 12, 13, 43};                 // 주소선 S0 ~ S3(S3는 12/01 14 → 43, 14는 쓰지 않음)
constexpr uint8_t COLS = 11, ZERO_CH = 15, READS = 4;
constexpr uint16_t SETTLE_US = 300;  // 먹스 전환 뒤 대기. RL·C 시정수 47 µs

void selectChannel(uint8_t ch) {
  for (uint8_t b = 0; b < 4; b++) digitalWrite(MUX_S[b], (ch >> b) & 1);
  delayMicroseconds(SETTLE_US);
}

// 4회 읽어 가운데 두 값의 평균(설계서 5.1절)
uint16_t readMv(uint8_t pin) {
  uint16_t v[READS];
  for (uint8_t i = 0; i < READS; i++) {  // 삽입 정렬
    uint16_t x = analogReadMilliVolts(pin);
    int8_t j = i;
    while (j > 0 && v[j - 1] > x) { v[j] = v[j - 1]; j--; }
    v[j] = x;
  }
  return (v[READS / 2 - 1] + v[READS / 2]) / 2;
}
}  // namespace

void scanBegin() {
  for (uint8_t b = 0; b < 4; b++) pinMode(MUX_S[b], OUTPUT);
  analogSetAttenuation(ADC_6db);  // 첫 읽기 전 전역 6 dB(설계서 5.1절)
}

void scanFrame(uint16_t mv[PO_SENSORS]) {
  for (uint8_t c = 0; c < COLS; c++) {  // 주소 하나를 고르고 먹스마다 읽는다
    selectChannel(c);
    for (uint8_t r = 0; r < ROWS; r++) mv[r * COLS + c] = readMv(MUX_SIG[r]);
  }
}

void scanZeros(uint16_t z[PO_ZEROS]) {
  selectChannel(ZERO_CH);
  for (uint8_t m = 0; m < ROWS; m++) z[m] = readMv(MUX_SIG[m]);
}
