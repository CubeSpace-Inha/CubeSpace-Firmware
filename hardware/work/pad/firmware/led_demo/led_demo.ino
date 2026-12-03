// 패드 LED 연출: 실제 사용 상황(CubeSpace-MVP `docs/04-소프트웨어/05-표시.md` 2·3절)을 장면마다 5초씩 돌아가며 보여 준다.
// 보드·배선은 led_quad와 같다(ESP32-C3-Zero, 데이터선 0 ~ 3 = 보드 0·1·3·4, LED 5 V는 따로 어댑터, GND 공통).
// 시리얼(115200)에 지금 장면 이름을 찍는다. 색은 명세에 없어 잠정, 점멸 0.6 s·번쩍 0.3 s도 잠정 값(05 2절).
#include <Adafruit_NeoPixel.h>

const uint8_t PIN[4] = {0, 1, 3, 4};              // 데이터선 c = 줄 4c+1 ~ 4c+4
const uint8_t COLS = 24, ROWS = 16, PER_LINE = 96;
const bool UP[4] = {true, false, false, true};    // 실물 배선: 데이터선 0·3은 묶음 끝 줄(4·16)로 들어가 위로 감, 1·2는 첫 줄로 들어감(docs/01-하드웨어/02-패드.md 5.2절)
const uint8_t SCALE = 128;                        // 전체 감광(255 = 명세 밝기 그대로). 실물 펌웨어의 led_scale 자리
const uint32_t SCENE_MS = 5000, FRAME_MS = 50;    // 장면 길이, 프레임 주기(≤ 20 fps)

struct C { uint8_t r, g, b; };
const C RED = {255, 0, 0}, YELLOW = {255, 180, 0}, WHITE = {255, 255, 255}, PURPLE = {160, 0, 255},
        BLUE = {0, 90, 255}, ORANGE = {255, 90, 0}, GREEN = {0, 220, 60}, CYAN = {0, 200, 200};

Adafruit_NeoPixel leds[4] = {
  Adafruit_NeoPixel(PER_LINE, PIN[0], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PER_LINE, PIN[1], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PER_LINE, PIN[2], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PER_LINE, PIN[3], NEO_GRB + NEO_KHZ800),
};
Adafruit_NeoPixel onboard(1, 10, NEO_RGB + NEO_KHZ800);   // 보드 LED(GPIO10). 보드마다 R·G 순서가 다를 수 있으니 색이 다르면 NEO_GRB로

// 한 칸 그리기. v = 명세 밝기(코드값/255). 아래 층부터 그리고 위 층이 덮어쓴다(05 2절 "위가 이긴다")
void px(int k, int i, C c, uint8_t v) {
  if (k < 0 || k >= ROWS || i < 0 || i >= COLS) return;
  uint8_t j = UP[k / 4] ? 3 - k % 4 : k % 4;     // 데이터가 지나가는 순서로 몇 번째 줄인가
  uint8_t n = j * COLS + (j % 2 == 0 ? i : COLS - 1 - i);   // 들어간 줄은 왼 → 오, 다음 줄은 오 → 왼(지그재그)
  uint16_t s = v * SCALE / 255;
  leds[k / 4].setPixelColor(n, c.r * s / 255, c.g * s / 255, c.b * s / 255);
}

// 테두리 1줄(줄 k0~k1, 열 i0~i1 포함)
void rect(int k0, int i0, int k1, int i1, C c, uint8_t v) {
  for (int i = i0; i <= i1; i++) { px(k0, i, c, v); px(k1, i, c, v); }
  for (int k = k0; k <= k1; k++) { px(k, i0, c, v); px(k, i1, c, v); }
}

// 큐브 둘레: 35 mm 큐브 ≈ LED 4칸, 몸체 바로 바깥 한 줄 = 6 × 6 테두리(왼쪽 위 k, i)
void ring(int k, int i, C c, uint8_t v) { rect(k, i, k + 5, i + 5, c, v); }

bool blink(uint32_t t) { return t % 600 < 300; }

// 창 2개가 열 s에서 나뉜 기본 화면(4단 창 테두리, 1~2개 55 % = 140)
void twoWindows(int s) {
  rect(0, 0, ROWS - 1, s - 1, BLUE, 140);
  rect(0, s, ROWS - 1, COLS - 1, ORANGE, 140);
}

void draw(uint8_t scene, uint32_t t) {
  switch (scene) {
    case 0:                                       // 창 2개
      twoWindows(12);
      break;
    case 1:                                       // 창 4개(40 % = 102)
      rect(0, 0, 7, 11, BLUE, 102); rect(0, 12, 7, 23, ORANGE, 102);
      rect(8, 0, 15, 11, GREEN, 102); rect(8, 12, 15, 23, CYAN, 102);
      break;
    case 2:                                       // 큐브를 올려 창에 묶음: 배정 순간 테두리만 흰색 번쩍 0.3 s
      twoWindows(12);
      if (t >= 1500 && t < 1800) rect(0, 0, ROWS - 1, 11, WHITE, 140);
      break;
    case 3: {                                     // 큐브로 경계를 밂: 밀리는 선 30 %(77)
      int s = 12 + (t < 2500 ? t / 625 : (SCENE_MS - t) / 625);   // 열 12 → 16 → 12
      twoWindows(s);
      for (int k = 0; k < ROWS; k++) px(k, s, WHITE, 77);
      break;
    }
    case 4:                                       // 밀기 한계: 막은 큐브 빨강 점멸 + 이음매 양옆 열 빨강 점멸(1단)
      twoWindows(16);
      if (blink(t)) {
        ring(5, 17, RED, 255);
        for (int k = 0; k < ROWS; k++) { px(k, 15, RED, 255); px(k, 16, RED, 255); }
      }
      break;
    case 5:                                       // 가장자리 경고: 큐브가 오른쪽 끝에 가까움 → 그 변 바깥 테두리 빨강 점멸
      twoWindows(12);
      if (blink(t)) for (int k = 0; k < ROWS; k++) px(k, COLS - 1, RED, 255);
      break;
    case 6:                                       // 재인식 대기: 마지막 위치 노랑 점멸
      twoWindows(12);
      if (blink(t)) ring(5, 3, YELLOW, 255);
      break;
    case 7:                                       // 거부: 흰 점멸 1.5 s 한 번(40 % = 102)
      twoWindows(12);
      if (t >= 1000 && t < 2500 && blink(t)) ring(5, 15, WHITE, 102);
      break;
    case 8:                                       // 배터리: 충전 필요 어두운 노랑 정지(50 %), 10 % 이하 빨강 정지
      twoWindows(12);
      ring(5, 3, YELLOW, 128);
      ring(5, 15, RED, 255);
      break;
    case 9:                                       // 들림 대기: 큐브를 든 영역의 테두리가 서서히 어두워짐
      rect(0, 0, ROWS - 1, 11, BLUE, 140 - 130 * t / SCENE_MS);
      rect(0, 12, ROWS - 1, COLS - 1, ORANGE, 140);
      break;
    case 10:                                      // AI 모드: 패드 전체 보라 테두리 1개, 확인 대기 노랑 점멸 → 실패 빨강 점멸
      rect(0, 0, ROWS - 1, COLS - 1, PURPLE, 140);
      if (blink(t)) ring(5, 9, t < 2500 ? YELLOW : RED, 255);
      break;
  }
}

const char *NAMES[] = {"창 2개", "창 4개", "큐브 묶음(확정 번쩍)", "경계 밀기", "밀기 한계", "가장자리 경고",
                       "재인식 대기", "거부", "배터리 부족", "들림 대기", "AI 모드(확인 대기 → 실패)"};
const uint8_t SCENES = sizeof(NAMES) / sizeof(NAMES[0]);

void setup() {
  Serial.begin(115200);
  for (uint8_t c = 0; c < 4; c++) leds[c].begin();
  onboard.begin();
  onboard.setPixelColor(0, 0, 32, 0);             // 보드 LED 초록 = 스케치가 돈다
  onboard.show();
}

// 프레임마다 다시 그려 보내므로 LED 전원이 늦게 들어와도 보인다
void loop() {
  static uint8_t last = 255;
  uint32_t now = millis();
  uint8_t scene = now / SCENE_MS % SCENES;
  if (scene != last) { Serial.printf("# %u %s\n", scene, NAMES[scene]); last = scene; }
  for (uint8_t c = 0; c < 4; c++) leds[c].clear();
  draw(scene, now % SCENE_MS);
  for (uint8_t c = 0; c < 4; c++) leds[c].show();
  delay(FRAME_MS);
}
