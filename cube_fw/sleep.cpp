#include "sleep.h"

#include <Arduino.h>
#include <driver/gpio.h>
#include <driver/rtc_io.h>
#include <esp_sleep.h>
#include <esp_system.h>

#include "display.h"
#include "pins.h"

// 깊은 잠을 지나 남는 값. 전원이 새로 들어오면 0이 된다
RTC_DATA_ATTR static uint8_t rtcSleptKind = 0;
RTC_DATA_ATTR static uint32_t rtcWakeCount = 0;
RTC_DATA_ATTR static uint32_t rtcTimerChecks = 0;
RTC_DATA_ATTR static uint8_t rtcDockLow = 0;  // 도크 위 하한 아래 타이머 점검이 잇달은 수(평소 켜짐이면 0)
RTC_DATA_ATTR static uint8_t rtcWakeCause = 0;
static uint8_t wokeKind = 0;

// setup보다 먼저 불린다(esp32-hal-misc.c initArduino). 깊은 잠에서 깼으면 GPIO6은 hold로 HIGH인 채다
extern "C" void initVariant() {
  // esp_reset_reason()은 여기서 써도 된다: 값은 esp_system의 생성자(esp_reset_reason_init, .ctors)가 app_main 전에 채운다
  const bool brownout = esp_reset_reason() == ESP_RST_BROWNOUT;
  if (brownout) {
    // 전압 저하 리셋: 다 된 셀로 켜짐 → 무선 전류 → 리셋이 되풀이되며 과방전하지 않게 전원을 끈다(도크 펄스로 다시 켠다)
    gpio_hold_dis((gpio_num_t)HOLD_PIN);
    gpio_set_level((gpio_num_t)HOLD_PIN, 0);
    pinMode(HOLD_PIN, OUTPUT);
    digitalWrite(HOLD_PIN, LOW);
  } else {
    // hold가 걸린 채로 출력 HIGH를 먼저 정하고 그다음 hold를 푼다. 순서가 바뀌면 그 순간 전원이 끊긴다
    // 출력 값을 방향보다 먼저 1로 둬 처음 켜질 때도 LOW가 한 번도 나가지 않게 한다
    gpio_set_level((gpio_num_t)HOLD_PIN, 1);
    pinMode(HOLD_PIN, OUTPUT);
    digitalWrite(HOLD_PIN, HIGH);
  }
  pinMode(IR_PIN, OUTPUT);
  digitalWrite(IR_PIN, LOW);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  gpio_hold_dis((gpio_num_t)HOLD_PIN);
  gpio_hold_dis((gpio_num_t)IR_PIN);
  gpio_hold_dis((gpio_num_t)LED_PIN);
  gpio_deep_sleep_hold_dis();
  // 깨어 있는 동안에도 HIGH로 붙잡아 둔다: 패닉 · 워치독 리셋에 전원이 끊기지 않게(조립 뒤에는 고치기 어렵다)
  if (!brownout) gpio_hold_en((gpio_num_t)HOLD_PIN);
  esp_sleep_wakeup_cause_t cause = esp_sleep_get_wakeup_cause();
  rtcWakeCause = (uint8_t)cause;
  if (cause != ESP_SLEEP_WAKEUP_TIMER) rtcDockLow = 0;  // 평소 켜짐 · 움직임 · 도크 핀으로 깸
  if (cause == ESP_SLEEP_WAKEUP_EXT0 || cause == ESP_SLEEP_WAKEUP_EXT1 || cause == ESP_SLEEP_WAKEUP_TIMER) {
    // 잠들 때 RTC IO로 바뀐 깨우기 핀(esp_sleep.h: ext0 · ext1 핀은 esp_deep_sleep_start가 설정)을 일반 GPIO로 돌린다(rtc_io.h rtc_gpio_deinit)
    for (uint8_t pin : {IMU_INT_PIN, DOCK_PIN}) {
      gpio_hold_dis((gpio_num_t)pin);
      rtc_gpio_deinit((gpio_num_t)pin);
    }
    if (cause != ESP_SLEEP_WAKEUP_TIMER) rtcWakeCount++;
    wokeKind = rtcSleptKind;
  }
  rtcSleptKind = 0;
}

bool wokeByTimer() { return rtcWakeCause == ESP_SLEEP_WAKEUP_TIMER; }
uint32_t timerChecks() { return rtcTimerChecks; }

uint8_t wokeFrom() { return wokeKind; }

const char* resetReasonName() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "전원 켬";
    case ESP_RST_EXT: return "외부 핀";
    case ESP_RST_SW: return "소프트웨어";
    case ESP_RST_PANIC: return "패닉";
    case ESP_RST_INT_WDT: case ESP_RST_TASK_WDT: case ESP_RST_WDT: return "워치독";
    case ESP_RST_DEEPSLEEP: return "깊은 잠에서 깸";
    case ESP_RST_BROWNOUT: return "전압 저하(전원 끔)";
    case ESP_RST_USB: return "USB";
    default: return "기타";
  }
}
uint32_t wakeCount() { return rtcWakeCount; }

const char* wakeCauseName() {
  switch (rtcWakeCause) {
    case ESP_SLEEP_WAKEUP_EXT1: return "IMU 움직임(ext1)";
    case ESP_SLEEP_WAKEUP_EXT0: return "도크 핀(ext0)";
    case ESP_SLEEP_WAKEUP_TIMER: return "타이머 점검";
    case ESP_SLEEP_WAKEUP_UNDEFINED: return "잠에서 깬 것 아님(전원·리셋)";
    default: return "기타";
  }
}

// 핀을 붙잡고 깨우기 원인을 걸고 잔다: IMU 움직임(ext1), 도크 핀(ext0, 지금 반대 값일 때만), 타이머. 돌아오지 않는다
// esp_deep_sleep_start는 거절 없이 잔다(esp_sleep.h 632~638, noreturn)
[[noreturn]] static void deepSleep(uint8_t kind) {
  rtcSleptKind = kind;
  // 8x8 데이터선이 떠서 아무 색이나 받지 않게, 적외선이 켜지지 않게 LOW로 붙잡는다
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  gpio_hold_en((gpio_num_t)HOLD_PIN);
  gpio_hold_en((gpio_num_t)IR_PIN);
  gpio_hold_en((gpio_num_t)LED_PIN);
  gpio_deep_sleep_hold_en();
  const esp_err_t e1 = esp_sleep_enable_ext1_wakeup_io(1ULL << IMU_INT_PIN, ESP_EXT1_WAKEUP_ANY_HIGH);
  // ext0(esp_sleep.h 252~280): S3는 GPIO 0~21, 핀 설정은 바꾸지 않고 RTC 주변 전원이 켜져 있어야 돈다.
  // DOCK_N은 R15 10 kΩ 외부 풀업이 있지만 빠진 큐브에서도 떠 있지 않게 안쪽 풀업을 켜고 풀다운은 끈다(rtc_io.h rtc_gpio_pullup_en · pulldown_dis)
  const int level = dockWakeLevel(kind, digitalRead(DOCK_PIN) == HIGH);
  esp_err_t e0 = ESP_OK;
  if (level >= 0) {
    rtc_gpio_pullup_en((gpio_num_t)DOCK_PIN);  // 잠든 동안에도 떠 있지 않게(R15가 없는 큐브). 도크 위에서 약 70 µA
    rtc_gpio_pulldown_dis((gpio_num_t)DOCK_PIN);
    esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON);
    e0 = esp_sleep_enable_ext0_wakeup((gpio_num_t)DOCK_PIN, level);
  }
  // 타이머(esp_sleep.h 181~192): RTC 타이머 범위 안의 µs
  const esp_err_t et = esp_sleep_enable_timer_wakeup((uint64_t)TIMER_WAKE_S * 1000000ULL);
  Serial.printf("깊은 잠(%s), 깨움: 움직임 %d, 도크 핀 %s %d, 타이머 %lu s %d\n", kind == SLEEP_DOCK ? "도크" : "유휴", e1,
                level < 0 ? "없음" : level ? "HIGH" : "LOW", e0, (unsigned long)TIMER_WAKE_S, et);
  Serial.flush();
  esp_deep_sleep_start();
}

bool sleepNow(uint8_t kind) {
  displayOff();
  digitalWrite(IR_PIN, LOW);
  if (!imuArmMotionWake(kind)) {
    Serial.println("잠 미룸: IMU 움직임 알림을 켜지 못함");
    return false;  // 알림 없이 자면 깨울 길이 없다
  }
  pinMode(IMU_INT_PIN, INPUT);
  if (digitalRead(IMU_INT_PIN) == HIGH) {
    Serial.println("잠 미룸: 깨우기 핀이 이미 HIGH");
    return false;  // 자자마자 다시 깨는 것을 막는다
  }
  deepSleep(kind);
}

// 타이머 점검: 화면 · IMU · 무선을 건드리지 않는다(IMU는 움직임 알림이 걸린 그대로). setup 맨 처음에 부른다
void timerWakeCheck() {
  rtcTimerChecks++;
  pinMode(IMU_INT_PIN, INPUT);
  // 도크 위: DOCK_N LOW이고 S1이 안 눌림(도크에는 S1 구멍이 있어 눌려 있으면 핀이 LOW로 붙은 것)
  const bool docked = digitalRead(DOCK_PIN) == LOW && digitalRead(S1_PIN) == HIGH;
  switch (timerWake(vbatFloorMv(), digitalRead(IMU_INT_PIN) == HIGH, wokeKind, docked, rtcDockLow)) {
    case TimerWake::PowerOff: powerOff("타이머 점검: 켜기 하한 아래"); break;  // 전원이 남으면(USB) 평소처럼 켠다
    case TimerWake::Boot: break;
    case TimerWake::Resleep: deepSleep(wokeKind);
  }
  rtcDockLow = 0;  // 평소처럼 켠다
}

void powerOff(const char* why) {
  displayOff();
  digitalWrite(IR_PIN, LOW);
  Serial.printf("%s: 전원 끔\n", why);
  Serial.flush();
  gpio_hold_dis((gpio_num_t)HOLD_PIN);  // 붙잡힌 채로는 LOW가 핀에 나가지 않는다
  digitalWrite(HOLD_PIN, LOW);
}
