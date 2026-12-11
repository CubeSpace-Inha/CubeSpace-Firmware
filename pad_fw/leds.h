#pragma once
// 패드 LED 24 × 16과 어댑터 감지(pad_test.ino에서 옮김). loop(코어 1)만 부른다
#include <stdint.h>
#include "pad_lines.h"

void ledsBegin();
// 어댑터 감지: 켜기 200 ms 연속 LOW, 끄기 2번 연속 HIGH. 켰으면 +1, 껐으면 -1, 그대로면 0
int ledsPoll(uint32_t now);
// W 줄 그림을 그린다. 깜빡임은 now로 패드가 스스로 한다. 창이 없는('.') 바깥 한 줄만 흰 테두리.
// ir: 큐브 적외선이 보이는 자리(pad_out.h IrSeen.led, 큐브마다 4 × 4칸). 그 칸은 그림 대신 파랑으로 켠다
// fx: bloom · grid 덧칠(pad_fx.h, 255 = 전체). 창이 없는('.') 칸의 색에만 더한다
// borderLevel: 옆 버튼 표시를 반영한 흰 테두리 밝기(pad_out.h PressBlink.level)
void ledsDraw(const char cells[PL_CELLS], const bool ir[PL_CELLS], const uint8_t fx[PL_CELLS][3], uint8_t borderLevel, uint32_t now);
// 앱 설정의 패드 LED 밝기(%, 0~100). 창 그림 · 테두리 · 적외선 표시에 모두 건다. 켤 때는 100
void ledsSetLevel(uint8_t pct);
// 앱과 연결되지 않은 동안 true로 부르면 로고를 계속 보이고, false로 부르면 평소 그림으로 돌아간다(시작 로고 1초는 채운다). 바뀔 때만 일한다
void ledsLogoHold(bool on);
void ledsFlashBorder();  // 다시 시작 알림: 테두리 전체 흰색
void ledsOff();          // 검정 프레임 → LED_EN LOW
