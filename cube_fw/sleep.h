#pragma once
// 큐브 깊은 잠·전원 끄기. 본 빌드와 CS_SLEEP_TEST가 같은 함수를 쓴다(스펙 6.1·7.1절). 판단은 wake.h(PC에서 시험)
#include <stdint.h>

#include "wake.h"

// 움직임 알림을 잠든 종류의 설정(wake.h womFor)으로 켜고 래치를 지운다. cube_fw.ino(IMU 코드 옆)에 있다
bool imuArmMotionWake(uint8_t kind);
// 켜기 하한용 배터리 mV: 바로 읽어 하한 아래면 1 s 평균으로 다시 본다. cube_fw.ino(배터리 코드 옆)에 있다
uint16_t vbatFloorMv();

// 깊은 잠에 들어간다. 돌아오면 못 잔 것(알림을 못 켬, 깨우기 핀이 이미 HIGH)이라 1 s 뒤 다시 부른다
bool sleepNow(uint8_t kind);
// 타이머 점검(TIMER_WAKE_S)으로 깼으면 화면 · IMU 없이 배터리만 보고 끄거나 같은 종류로 곧바로 다시 잔다. 평소처럼 켜야 하면 돌아온다
void timerWakeCheck();
bool wokeByTimer();
// PWR_HOLD를 내려 전원 문을 닫는다. why는 시리얼에 찍는 까닭. USB · 눌린 버튼 · 도크 펄스로 전원이 남으면 돌아온다
void powerOff(const char* why);

// 이번 부팅이 깊은 잠에서 깬 것이면 그때 잠든 종류(SLEEP_IDLE·SLEEP_DOCK), 아니면 0
uint8_t wokeFrom();
uint32_t wakeCount();    // 전원이 들어온 뒤 움직임 · 도크 핀으로 깬 횟수(RTC 메모리)
uint32_t timerChecks();  // 타이머 점검으로 깬 횟수(곧바로 다시 잔 것 포함)
const char* wakeCauseName();
const char* resetReasonName();  // 전압 저하 리셋이면 initVariant가 전원을 끈다
