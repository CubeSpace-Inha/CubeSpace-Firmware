#pragma once
// 윗면 8x8 그리기. 무엇을 그릴지는 face.h가 고르고, 여기서는 도안 · 눈을 색과 밝기 한도로 칠한다
#include <stdint.h>

#include "cube_pad_protocol.h"
#include "face.h"

void displayBegin();
void displaySetLed(const CpLed& led);  // RTC 메모리에 두어 깊은 잠 뒤에도 남는다
bool displayIconRows();                // 올려 받은 지금 그림(장면 0)이 있거나 받은 도안에 켜진 칸이 있음(모두 0이면 안 묶인 큐브)
// 올려 받은 그림을 장면 표에 넣는다(모양이 틀리면 거짓). 장면 0은 깊은 잠 뒤에도 남게 RTC에 복사하고 시각을 기억한다
bool displaySetScene(uint8_t scene, const uint8_t* d, uint16_t n, uint32_t now);
void displayClearScene(uint8_t scene);  // SCENE_ALL = 모두, 장면 0의 RTC 복사까지
// eyeX · eyeY: 눈이 기울임을 따라 옮겨 갈 만큼(eyes.h Motion). 큐브 방향으로 돌리지 않는다
void displayFace(const FaceOut& f, int8_t eyeX, int8_t eyeY, uint32_t now);
void displayOff();
// 도크 위 배터리 그림(face.h battIcon). pct 255 = 모름. 배터리 장면을 올렸으면 그것(elapsed = 보이기 시작한 뒤 ms)
void displayBatt(uint8_t pct, uint32_t elapsed);
// 칸 밝기 · 색을 그대로 그린다(밝기 한도는 같다). 핀 보기(CS_PIN_VIEW)가 쓴다
void displayRaw(const uint8_t (&level)[64], const uint32_t (&color)[64]);
