// CUBE SPACE 패드 Rev B — ESP32-C3 보드로 먹스 7개·센서 77개를 읽는 임시 시험 스케치(Zero가 오기 전)
// 보드 인쇄(사용자 확인): 줄 1 "5V G 3.3 4 3 2 1 0", 줄 2 "5 6 7 8 9 10 20 21". 숫자 = GPIO 번호. LOLIN C3 Mini와 배치가 다르다.
// 읽기 방식은 pad_test.ino와 같다: 주소 하나를 고르고 300 µs 대기, 먹스마다 4번 읽어 가운데 둘 평균, ch15 = GND(영점).
// 기본은 한 먹스씩: IO0 한 핀에 SIG 하나만 꽂고, 지금 꽂은 먹스 번호를 숫자 키 0 ~ 6으로 알려 준다(값의 이름표만 바뀜).
// 키 g로 묶음 읽기도 된다: 묶음 A: IO0·IO1·IO3·IO4 ← M0·M1·M2·M3 SIG,  묶음 B: IO0·IO1·IO3 ← M4·M5·M6 SIG
// 핀을 고른 이유(ESP32-C3 데이터시트 3.1절 표 3-3, LOLIN C3 Mini V1.0.0·v2.1.0 회로도. 두 판은 J2 핀 순서만 다르고 GPIO 역할은 같다):
//   - SIG에는 RL 4.7 kΩ가 GND로 물려 있다. IO2는 부팅 때 HIGH 권장(스트래핑)이고 보드에 10 kΩ 풀업이 있어 SIG로 쓰지 않는다.
//   - IO5는 ADC2(일부 칩 판에서 동작 안 함), IO8은 스트래핑·보드 10 kΩ 풀업, IO7은 보드 LED(V1 일반 LED, v2.1 RGB LED)라 피한다.
//   - IO9는 헤더에 없다(부트 버튼). IO18·19는 USB.
// ADC 감쇠는 Arduino 기본값(11 dB)이다. 최종 패드(S3-Zero)는 6 dB라 같은 빛에서도 값이 조금 다르다.
// 보드 설정: Arduino "ESP32C3 Dev Module", USB CDC On Boot = Enabled(내장 USB로 Serial을 보려면 필요). 시리얼 115200.
//   arduino-cli: --fqbn esp32:esp32:esp32c3:CDCOnBoot=cdc
// LED 스트립·어댑터 시험(T4·T12)은 하지 않는다. 이 시험 동안 어댑터 AC 코드는 뽑아 둔다.

#include <Arduino.h>

const uint8_t SIG_PIN[4] = {0, 1, 3, 4};          // ADC1 채널 0·1·3·4
const uint8_t S[4] = {5, 6, 10, 20};              // 주소 S0 ~ S3, 7개 먹스 공유
const uint8_t GROUP_A[4] = {0, 1, 2, 3};          // 묶음 A: SIG_PIN[i]에 꽂힌 먹스 번호
const uint8_t GROUP_B[3] = {4, 5, 6};             // 묶음 B: SIG_PIN[0..2]에 꽂힌 먹스 번호
const uint8_t COLS = 11;                          // 센서 열 0 ~ 10 = 채널 0 ~ 10
const uint8_t ZERO_CH = 15;                       // GND에 묶은 채널
const uint16_t ZERO_MAX_MV = 30;                  // pad_test.ino와 같은 영점 허용 상한
const uint8_t READS = 4;
const uint16_t PERIOD_MS = 100;
uint16_t settleUs = 300;
uint8_t mode = 0;                                 // 0 = 한 먹스(IO0), 1 = 묶음 A, 2 = 묶음 B
uint8_t singleMux = 0;                            // 한 먹스 모드에서 IO0에 꽂은 먹스 번호
int8_t hold = -1;                                 // 주소선 붙잡기: -1 = 스캔, 0 = 모두 LOW, 1 = 모두 HIGH (멀티미터로 먹스 S 핀을 잴 때)

uint8_t groupSize() { return mode == 0 ? 1 : mode == 1 ? 4 : 3; }
uint8_t muxOf(uint8_t i) { return mode == 0 ? singleMux : mode == 1 ? GROUP_A[i] : GROUP_B[i]; }

void selectChannel(uint8_t ch) {
  for (uint8_t b = 0; b < 4; b++) digitalWrite(S[b], (ch >> b) & 1);
  delayMicroseconds(settleUs);
}

uint16_t readMv(uint8_t pin) {
  uint16_t v[READS];
  for (uint8_t i = 0; i < READS; i++) {           // 삽입 정렬 뒤 가운데 둘 평균
    uint16_t x = analogReadMilliVolts(pin);
    int8_t j = i;
    while (j > 0 && v[j - 1] > x) { v[j] = v[j - 1]; j--; }
    v[j] = x;
  }
  return (v[READS / 2 - 1] + v[READS / 2]) / 2;
}

void selfCheck() {
  selectChannel(ZERO_CH);
  for (uint8_t i = 0; i < groupSize(); i++) {
    uint16_t z = readMv(SIG_PIN[i]);
    Serial.printf("# selfcheck mux%u (IO%u) zero=%u mV %s\n", muxOf(i), SIG_PIN[i], z, z <= ZERO_MAX_MV ? "PASS" : "FAIL");
  }
}

void printHeader() {
  Serial.printf("# mode %s: ", mode == 0 ? "single" : mode == 1 ? "group A" : "group B");
  for (uint8_t i = 0; i < groupSize(); i++) Serial.printf("IO%u=M%u ", SIG_PIN[i], muxOf(i));
  Serial.println();
  Serial.printf("# 줄 형식: ms | M먹스 열0,…,열10 z영점(mV), settle %u us\n", settleUs);
}

void setup() {
  Serial.begin(115200);
  for (uint8_t b = 0; b < 4; b++) { pinMode(S[b], OUTPUT); digitalWrite(S[b], LOW); }
  delay(1500);
  Serial.println("# pad_test_c3: keys 0~6 = mux on IO0 (single), g = single/A/B, z = selfcheck, + / - = settle 50 us, h / l = hold S0~S3 HIGH / LOW, r = resume");
  selfCheck();
  printHeader();
}

void loop() {
  while (Serial.available()) {
    char k = Serial.read();
    if (k >= '0' && k <= '6') { mode = 0; singleMux = k - '0'; selfCheck(); printHeader(); }
    else if (k == 'g') { mode = (mode + 1) % 3; selfCheck(); printHeader(); }
    else if (k == 'z') selfCheck();
    else if (k == 'h' || k == 'l') {
      hold = (k == 'h');
      for (uint8_t b = 0; b < 4; b++) digitalWrite(S[b], hold);
      Serial.printf("# hold S0~S3 = %s (IO5·6·10·20). M0 S 핀 4개를 GND 기준으로 재세요. r = 다시 스캔\n", hold ? "HIGH 3.3 V" : "LOW 0 V");
    }
    else if (k == 'r') { hold = -1; Serial.println("# resume scan"); }
    else if (k == '+') settleUs += 50;
    else if (k == '-' && settleUs >= 50) settleUs -= 50;
  }
  if (hold >= 0) { delay(50); return; }           // 붙잡는 동안은 주소를 바꾸지 않는다
  uint32_t t0 = millis();
  uint16_t mv[4][COLS], z[4];
  for (uint8_t c = 0; c < COLS; c++) {            // 주소 하나를 고르고 꽂힌 먹스마다 읽는다
    selectChannel(c);
    for (uint8_t i = 0; i < groupSize(); i++) mv[i][c] = readMv(SIG_PIN[i]);
  }
  selectChannel(ZERO_CH);                         // 줄마다 영점도 함께 찍어, 출력 몇 줄만 봐도 판정되게 한다
  for (uint8_t i = 0; i < groupSize(); i++) z[i] = readMv(SIG_PIN[i]);
  Serial.printf("%lu", (unsigned long)t0);        // 형식: ms | M먹스 c0,…,c10 z영점 | …
  for (uint8_t i = 0; i < groupSize(); i++) {
    Serial.printf(" | M%u ", muxOf(i));
    for (uint8_t c = 0; c < COLS; c++) Serial.printf("%s%u", c ? "," : "", mv[i][c]);
    Serial.printf(" z%u", z[i]);
  }
  Serial.println();
  uint32_t dt = millis() - t0;
  if (dt < PERIOD_MS) delay(PERIOD_MS - dt);
}
