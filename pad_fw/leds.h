#pragma once
// 패드 LED 24 × 16과 어댑터 감지(pad_test.ino에서 옮김). loop(코어 1)만 부른다
#include <stdint.h>
#include "pad_lines.h"

void ledsBegin();
// 어댑터 감지: 켜기 200 ms 연속 LOW, 끄기 2번 연속 HIGH(펌웨어 03 1절). 켰으면 +1, 껐으면 -1, 그대로면 0
int ledsPoll(uint32_t now);
// W 줄 그림을 그린다. 깜빡임은 now로 패드가 스스로 한다. 창이 없는('.') 바깥 한 줄만 흰 테두리.
// ir: 큐브 적외선이 보이는 자리(pad_out.h IrSeen.led, 큐브마다 4 × 4칸). 그 칸은 그림 대신 파랑으로 켠다
// blink: 옆 버튼 깜빡임(pad_out.h PressBlink.level). 1이면 테두리를 밝게, -1이면 끄고, 0이면 평소 밝기
void ledsDraw(const char cells[PL_CELLS], const bool ir[PL_CELLS], int blink, uint32_t now);
void ledsFlashBorder();  // 다시 시작 알림: 테두리 전체 흰색
void ledsOff();          // 검정 프레임 → LED_EN LOW
