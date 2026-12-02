#include "display.h"

#include <Adafruit_NeoPixel.h>
#include <Arduino.h>

#include "pins.h"

// 채널별 최고값과 화면 전체 합 한도(받은 눈 표시 코드 cube_eyes.ino 그대로). 밝기는 setBrightness가 아니라 이 값으로 줄인다
constexpr uint8_t EYE_PEAK = 12;
constexpr uint8_t EYE_SLEEP_PEAK = 6;
constexpr uint16_t NORMAL_LED_DUTY = 40 * 255 / 19;
constexpr uint16_t DIM_LED_DUTY = 15 * 255 / 19;
constexpr uint32_t BLINK_MS = 500;  // CMD_LED 깜빡임

// 보드 LED가 RGB 순서다(matrix_test의 Matrix.cpp와 같다)
static Adafruit_NeoPixel pixels(64, LED_PIN, NEO_RGB + NEO_KHZ800);

// 패드가 보낸 마지막 그림. 깊은 잠 뒤 다시 인식되면 패드가 또 보내기 전에도 바로 그린다
RTC_DATA_ATTR static CpLed rtcLed;
RTC_DATA_ATTR static bool rtcHasLed = false;

// 지난번에 보낸 색. 같으면 보내지 않는다(show 한 번에 약 2 ms)
static uint8_t shown[64][3];
static bool shownValid = false;
// displayBegin 전에는 LED에 아무것도 보내지 않는다(타이머 점검 · 켜기 하한은 화면을 켜지 않고 끈다)
static bool started = false;

static void push(const uint8_t (&mapped)[64][3]) {
  if (!started || (shownValid && memcmp(mapped, shown, sizeof(shown)) == 0)) return;
  for (uint8_t i = 0; i < 64; i++) pixels.setPixelColor(i, mapped[i][0], mapped[i][1], mapped[i][2]);
  pixels.show();
  memcpy(shown, mapped, sizeof(shown));
  shownValid = true;
}

void displayBegin() {
  pixels.begin();
  started = true;
  displayOff();
}

void displaySetLed(const CpLed& led) {
  rtcLed = led;
  rtcHasLed = true;
}

bool displayIconRows() {
  if (!rtcHasLed) return false;
  for (uint8_t r : rtcLed.rows)
    if (r) return true;
  return false;
}

void displayOff() {
  const uint8_t dark[64][3] = {};
  push(dark);
}

// 색 · 밝기 한도(받은 draw()와 같은 계산): 켜진 칸이 많아도 합이 한도를 넘지 않게 고르게 줄인다
static void capAndPush(const uint8_t (&level)[64], const uint32_t (&color)[64], bool dim) {
  using namespace cube_eyes;
  const uint8_t peak = dim ? EYE_SLEEP_PEAK : EYE_PEAK;
  const uint16_t limit = dim ? DIM_LED_DUTY : NORMAL_LED_DUTY;
  uint8_t mapped[64][3];
  uint16_t duty = 0;
  for (uint8_t i = 0; i < 64; i++) {
    mapped[i][0] = channel(color[i], 16, level[i], peak);
    mapped[i][1] = channel(color[i], 8, level[i], peak);
    mapped[i][2] = channel(color[i], 0, level[i], peak);
    duty += mapped[i][0] + mapped[i][1] + mapped[i][2];
  }
  if (duty > limit)
    for (auto& px : mapped)
      for (auto& c : px) c = uint32_t(c) * limit / duty;
  push(mapped);
}

void displayBatt(uint8_t pct) {
  uint8_t level[64];
  uint32_t color[64];
  battIcon(pct, level, color);
  capAndPush(level, color, false);
}

void displayRaw(const uint8_t (&level)[64], const uint32_t (&color)[64]) { capAndPush(level, color, false); }

void displayFace(const FaceOut& f, int8_t eyeX, int8_t eyeY, uint32_t now) {
  using namespace cube_eyes;
  uint8_t level[64];
  uint32_t color[64];
  if (f.icon) {
    const bool on = !rtcLed.blink || now / BLINK_MS % 2 == 0;
    const uint32_t c = (uint32_t)rtcLed.r << 16 | (uint32_t)rtcLed.g << 8 | rtcLed.b;
    for (uint8_t i = 0; i < 64; i++) {
      level[i] = on && (rtcLed.rows[i / 8] >> (7 - i % 8) & 1) ? 255 : 0;
      color[i] = c;
    }
  } else {
    faceEyes(f, eyeX, eyeY, level);
    for (uint32_t& c : color) c = rgb(f.state);
  }
  // 배터리 부족: 오른쪽 위 두 칸을 도안 · 눈 위에 겹친다
  if (f.batt) {
    for (uint8_t i : {6, 7}) level[i] = 255, color[i] = f.batt == 2 ? BATT_RED : BATT_ORANGE;
  }
  capAndPush(level, color, f.dim);
}
