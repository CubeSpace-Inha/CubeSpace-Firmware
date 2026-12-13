#include "display.h"

#include <Adafruit_NeoPixel.h>
#include <Arduino.h>

#include "orientation.h"
#include "pins.h"
#include "scenes.h"

// 채널별 최고값과 화면 전체 합 한도(받은 눈 표시 코드 cube_eyes.ino 그대로). 밝기는 setBrightness가 아니라 이 값으로 줄인다
// 평소 최고값은 받은 12에서 8로 낮췄다(눈이 너무 밝아서)
constexpr uint8_t EYE_PEAK = 8;
constexpr uint8_t EYE_SLEEP_PEAK = 6;
constexpr uint16_t NORMAL_LED_DUTY = 40 * 255 / 19;
constexpr uint16_t DIM_LED_DUTY = 15 * 255 / 19;
constexpr uint32_t BLINK_MS = 500;  // CMD_LED 깜빡임

// 보드 LED가 RGB 순서다(matrix_test의 Matrix.cpp와 같다)
static Adafruit_NeoPixel pixels(64, LED_PIN, NEO_RGB + NEO_KHZ800);

// 패드가 보낸 마지막 그림. 깊은 잠 뒤 다시 인식되면 패드가 또 보내기 전에도 바로 그린다
RTC_DATA_ATTR static CpLed rtcLed;
RTC_DATA_ATTR static bool rtcHasLed = false;

// 올려 받은 장면 표. 장면 0(지금 그림)만 깊은 잠 뒤에도 쓰려고 RTC에 한 부 더 둔다
static Scenes scenes;
RTC_DATA_ATTR static uint8_t rtcPic[PIC_MAX];
RTC_DATA_ATTR static uint16_t rtcPicLen = 0;
static uint32_t liveAt = 0;
// 앱이 정한 윗면 밝기 단계(CMD_BRIGHT, 1~8). 깊은 잠 뒤에도 기억한다. 처음 켜면 원래 밝기
RTC_DATA_ATTR static uint8_t rtcBright = CP_BRIGHT_STEPS;  // 장면 0을 받은(되살린) 시각. 장면 0 움직임은 여기서부터 센다

// 지난번에 보낸 색. 같으면 보내지 않는다(show 한 번에 약 2 ms)
static uint8_t shown[64][3];
static bool shownValid = false;
// displayBegin 전에는 LED에 아무것도 보내지 않는다(타이머 점검 · 켜기 하한은 화면을 켜지 않고 끈다)
static bool started = false;

static uint8_t rotation = 2, faceRotation = 2;
static bool showingFace = false;

static uint8_t shownRotation() { return showingFace ? faceRotation : rotation; }

static void showFrame(const uint8_t (&mapped)[64][3]) {
  for (uint8_t i = 0; i < 64; i++)
    pixels.setPixelColor(orientedPixel(i, shownRotation()), mapped[i][0], mapped[i][1], mapped[i][2]);
  pixels.show();
}

void displayRotation(uint8_t quarter, uint8_t faceQuarter) {
  const uint8_t previous = shownRotation();
  rotation = quarter;
  faceRotation = faceQuarter;
  if (started && shownValid && previous != shownRotation()) showFrame(shown);
}

static void push(const uint8_t (&mapped)[64][3], bool face = false) {
  if (!started) return;
  const uint8_t previous = shownRotation();
  showingFace = face;
  if (shownValid && previous == shownRotation() && memcmp(mapped, shown, sizeof(shown)) == 0) return;
  showFrame(mapped);
  memcpy(shown, mapped, sizeof(shown));
  shownValid = true;
}

void displayBegin() {
  pixels.begin();
  started = true;
  if (rtcPicLen && scenes.set(SCENE_LIVE, rtcPic, rtcPicLen)) liveAt = millis();
  displayOff();
}

bool displaySetScene(uint8_t scene, const uint8_t* d, uint16_t n, uint32_t now) {
  if (!scenes.set(scene, d, n)) return false;
  if (scene == SCENE_LIVE) {
    memcpy(rtcPic, d, n);
    rtcPicLen = n;
    liveAt = now;
  }
  return true;
}

bool displayClearScene(uint8_t scene) {
  const bool changed = scenes.clear(scene);
  if (scene == SCENE_LIVE || scene == SCENE_ALL) rtcPicLen = 0;
  return changed;
}

bool displaySetLed(const CpLed& led) {
  const bool changed = !rtcHasLed || scenes.has(SCENE_LIVE) || led.r != rtcLed.r || led.g != rtcLed.g ||
                       led.b != rtcLed.b || led.blink != rtcLed.blink || memcmp(led.rows, rtcLed.rows, sizeof(led.rows)) != 0;
  rtcLed = led;
  rtcHasLed = true;
  return changed;
}

bool displayIconRows() {
  if (scenes.has(SCENE_LIVE)) return true;
  if (!rtcHasLed) return false;
  for (uint8_t r : rtcLed.rows)
    if (r) return true;
  return false;
}

bool displaySetBright(uint8_t step) {
  const uint8_t b = step < 1 ? 1 : step > CP_BRIGHT_STEPS ? CP_BRIGHT_STEPS : step;
  const bool changed = b != rtcBright;
  rtcBright = b;
  return changed;
}

void displayOff() {
  const uint8_t dark[64][3] = {};
  push(dark);
}

// 색 · 밝기 한도(원래 draw()와 같은 계산): 켜진 칸이 많아도 합이 한도를 넘지 않게 고르게 줄인다
static void capAndPush(const uint8_t (&level)[64], const uint32_t (&color)[64], bool dim, uint8_t iconLevel = 255, bool face = false) {
  using namespace cube_eyes;
  // 앱의 밝기 단계만큼 채널 최고값과 화면 합 한도를 같이 낮춘다(8단계 = 원래 밝기)
  const uint8_t peak = (uint8_t)cp_bright_scale(dim ? EYE_SLEEP_PEAK : EYE_PEAK, rtcBright);
  const uint16_t limit = cp_bright_scale(dim ? DIM_LED_DUTY : NORMAL_LED_DUTY, rtcBright);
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
  // 도안 숨 쉬기는 한도를 거친 뒤 채널에 건다(앞에서 걸면 한도에 먹혀 안 보이고 어두운 색은 0이 된다)
  if (iconLevel != 255)
    for (auto& px : mapped)
      for (auto& c : px) c = iconLevel ? scaleLit(c, iconLevel) : 0;  // 0은 완료 번쩍의 꺼짐: 바닥 1을 주지 않는다
  push(mapped, face);
}

void displayBatt(uint8_t pct, uint32_t elapsed) {
  uint8_t level[64];
  uint32_t color[64];
  PicView v;
  const int s = battScene(pct);
  if (s >= 0 && scenes.view((uint8_t)s, &v)) drawPic(v, elapsed, level, color);
  else battIcon(pct, level, color);
  capAndPush(level, color, false);
}

// 펌웨어 받는 중: 가운데 두 줄에 8칸 막대. cols칸까지 파랗게, 나머지는 어둡게
void displayOtaBar(uint8_t cols) {
  constexpr uint32_t OTA_BAR = 0x0080FF, OTA_TRACK = 0xFFFFFF;
  constexpr uint8_t OTA_TRACK_LEVEL = 40;
  uint8_t level[64] = {};
  uint32_t color[64] = {};
  for (uint8_t y = 3; y <= 4; y++)
    for (uint8_t x = 0; x < 8; x++) {
      const bool on = x < cols;
      level[y * 8 + x] = on ? 255 : OTA_TRACK_LEVEL;
      color[y * 8 + x] = on ? OTA_BAR : OTA_TRACK;
    }
  capAndPush(level, color, false);
}

void displayFace(const FaceOut& f, uint32_t now) {
  using namespace cube_eyes;
  uint8_t level[64];
  uint32_t color[64];
  if (f.icon) {
    if (!liveFrame(scenes, now - liveAt, level, color)) {
      const bool on = !rtcLed.blink || now / BLINK_MS % 2 == 0;
      const uint32_t c = (uint32_t)rtcLed.r << 16 | (uint32_t)rtcLed.g << 8 | rtcLed.b;
      for (uint8_t i = 0; i < 64; i++) {
        level[i] = on && (rtcLed.rows[i / 8] >> (7 - i % 8) & 1) ? 255 : 0;
        color[i] = c;
      }
    }
  } else if (!sceneFrame(scenes, f, level, color)) {
    faceFrame(f, level, color);
  }
  // 배터리 부족: 오른쪽 위 두 칸을 도안 · 눈 위에 겹친다
  if (f.batt) {
    for (uint8_t i : {6, 7}) level[i] = 255, color[i] = f.batt == 2 ? BATT_RED : BATT_ORANGE;
  }
  capAndPush(level, color, f.dim, f.icon ? f.iconLevel : 255, isExpression(f));
}
