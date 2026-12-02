#pragma once
// 윗면 8x8 그리기(스펙 7.1 "표시"). 무엇을 그릴지는 face.h가 고르고, 여기서는 도안 · 눈을 색과 밝기 한도로 칠한다
#include <stdint.h>

#include "cube_pad_protocol.h"
#include "face.h"

void displayBegin();
void displaySetLed(const CpLed& led);  // RTC 메모리에 두어 깊은 잠 뒤에도 남는다
bool displayIconRows();                // 받은 도안에 켜진 칸이 있음(모두 0이면 안 묶인 큐브)
// eyeX · eyeY: 눈이 기울임을 따라 옮겨 갈 만큼(eyes.h Motion). 큐브 방향으로 돌리지 않는다
void displayFace(const FaceOut& f, int8_t eyeX, int8_t eyeY, uint32_t now);
void displayOff();
// 도크 위 배터리 그림(face.h battIcon). pct 255 = 모름
void displayBatt(uint8_t pct);
// 칸 밝기 · 색을 그대로 그린다(밝기 한도는 같다). 핀 보기(CS_PIN_VIEW)가 쓴다
void displayRaw(const uint8_t (&level)[64], const uint32_t (&color)[64]);
