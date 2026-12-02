#pragma once
// 센서 7 × 11 읽기(pad_test.ino에서 옮김). loop(코어 1)만 부른다. 판정은 하지 않고 mV를 그대로 낸다
#include <stdint.h>
#include "pad_out.h"

void scanBegin();
void scanFrame(uint16_t mv[PO_SENSORS]);  // 77개, 행 우선(r × 11 + c). 약 12 ms
void scanZeros(uint16_t z[PO_ZEROS]);     // 먹스마다 ch15(GND) 영점 mV(설계서 5.4절 자가진단)
constexpr uint16_t ZERO_MAX_MV = 30;      // 영점 허용 상한 [가정]
