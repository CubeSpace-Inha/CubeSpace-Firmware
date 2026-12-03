// 먹스 채널 고정 시험(ESP32-S3-Zero, 패드 본 빌드 핀): 키로 고른 채널 하나에 주소를 묶어 두고 먹스 7개의 SIG를 계속 읽는다.
// 쓰임: 채널 8을 고정한 채 먹스 S0~S3 핀 전압을 테스터로 재고(8이면 S3만 3.3 V), 센서 c8에 빛을 비춰 값이 오르는지 본다.
//   스캔이 없어서 주소선이 멈춰 있으므로 테스터로 잴 수 있다. pad_test로 돌아가려면 pad_test를 다시 올린다.
// 키: 0~9, a~f = 채널 0~15 고정(처음은 8). 시리얼 115200, 0.2 s마다 한 줄.
//   t = 자리 잡기 시험: 주소선 하나만 바꾼 뒤 기다린 시간별로 먹스 7개 평균을 찍는다.
//   느린 주소선이 있으면 짧은 대기에서 값이 0 쪽으로 꺼졌다가 길게 기다리면 고정 값으로 돌아온다.
// 보드·컴파일 옵션은 pad_test와 같다. LED는 쓰지 않는다(LED_EN LOW 유지).
#include <Arduino.h>

const uint8_t MUX_SIG[] = {3, 4, 5, 7, 8, 9, 10};  // 먹스 M0 ~ M6의 SIG (docs/01-하드웨어/02-패드.md 8절)
const uint8_t MUX_S[4] = {11, 12, 13, 43};         // 주소선 S0 ~ S3(문서 8절 순서, 패드 메인보드 배선, pad_test와 같음. S3는 14 선이 떨어져 GPIO43(TX)로 옮김). 예전 시험판은 {13, 11, 12, 14}였다
const uint8_t LED_EN = 17;
uint8_t ch = 8;

void initVariant() {
  pinMode(LED_EN, OUTPUT);
  digitalWrite(LED_EN, LOW);
}

void selectChannel(uint8_t c) {
  for (uint8_t b = 0; b < 4; b++) digitalWrite(MUX_S[b], (c >> b) & 1);
}

// 출발 → 도착 채널. 앞의 넷은 주소선 하나씩만 올리고, 마지막은 pad_test가 실제로 지나는 c7 → c8(네 선이 모두 바뀜)
const uint8_t STEPS[][2] = {{0, 1}, {0, 2}, {0, 4}, {0, 8}, {7, 8}};
const char *STEP_NAME[] = {"S0 up", "S1 up", "S2 up", "S3 up", "c7->c8"};
const uint32_t WAIT_US[] = {50, 100, 300, 1000, 3000, 10000, 30000};

void settleTest() {
  Serial.print("# wait_us:");
  for (uint32_t w : WAIT_US) Serial.printf(" %6lu", (unsigned long)w);
  Serial.println("   (먹스 7개 평균 mV, 300 = pad_test 대기)");
  for (uint8_t s = 0; s < 5; s++) {
    Serial.printf("# %-6s %2u->%-2u:", STEP_NAME[s], STEPS[s][0], STEPS[s][1]);
    for (uint32_t w : WAIT_US) {
      selectChannel(STEPS[s][0]);
      delay(50);  // 출발 채널에 충분히 머문다
      selectChannel(STEPS[s][1]);
      delayMicroseconds(w);
      uint32_t sum = 0;
      for (uint8_t m = 0; m < 7; m++) sum += analogReadMilliVolts(MUX_SIG[m]);
      Serial.printf(" %6lu", (unsigned long)(sum / 7));
    }
    Serial.println();
  }
  selectChannel(ch);
}

// 빈 채널·영점 확인: 키 없이 켜질 때와 2 s마다 먹스 7개 값을 줄마다 찍는다(손전등이 몇 줄에만 닿아도 비교되게).
// 정상이면 ch12(비움)·ch15(GND)가 0 근처다. ch15가 ch7과, ch12가 ch4와 같으면 그 순간 S3이 안 올라간 것이다.
const uint8_t PROBE_CH[] = {7, 15, 4, 12};
const uint32_t PROBE_US[] = {300, 20000};

void probe() {
  for (uint32_t w : PROBE_US) {
    for (uint8_t c : PROBE_CH) {
      selectChannel(c);
      delayMicroseconds(w);
      Serial.printf("# probe %5lu us ch%-2u:", (unsigned long)w, c);
      for (uint8_t m = 0; m < 7; m++) Serial.printf(" %4u", analogReadMilliVolts(MUX_SIG[m]));
      Serial.println();
    }
  }
  selectChannel(ch);
}

void setup() {
  Serial.begin(115200);
  for (uint8_t b = 0; b < 4; b++) pinMode(MUX_S[b], OUTPUT);
  analogSetAttenuation(ADC_6db);
  selectChannel(ch);
  delay(500);
  probe();
}

void loop() {
  while (Serial.available()) {
    char k = Serial.read();
    int n = (k >= '0' && k <= '9') ? k - '0' : (k >= 'a' && k <= 'f') ? k - 'a' + 10 : -1;
    if (n >= 0) {
      ch = n;
      selectChannel(ch);
    }
    if (k == 't') settleTest();
  }
  static uint32_t lastProbe = 0;
  if (millis() - lastProbe >= 2000) {
    lastProbe = millis();
    probe();
  }
  Serial.printf("ch%-2u S3S2S1S0=%u%u%u%u |", ch, (ch >> 3) & 1, (ch >> 2) & 1, (ch >> 1) & 1, ch & 1);
  for (uint8_t m = 0; m < 7; m++) Serial.printf(" m%u %4u", m, analogReadMilliVolts(MUX_SIG[m]));
  Serial.println(" mV");
  delay(200);
}
