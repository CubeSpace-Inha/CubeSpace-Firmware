#pragma once
// 큐브 핀. 스케치·display·sleep이 같이 쓰므로 한곳에 둔다(정본: docs/01-하드웨어/01-큐브.md)
#include <stdint.h>

constexpr uint8_t LED_PIN = 14;
// 큐브에 붙어 도크 펄스로 켜진 경우 전원을 붙잡는다(final_test와 같은 GPIO6)
constexpr uint8_t HOLD_PIN = 6;
constexpr uint8_t VBAT_PIN = 4;   // 배터리 전압(분압). cube_test와 같다
// 적외선 LED. 조립가이드 큐브 A2 기준(final_test와 같다)
constexpr uint8_t IR_PIN = 1;
// 도크 감지 DOCK_N: Q4 오픈컬렉터, R15 10 kΩ 외부 풀업(3V3). LOW = 도크 위(docs/01-하드웨어/01-큐브.md).
// 안쪽 풀업도 켠다(R15가 빠진 큐브). 그래도 도크 밖에서 LOW면 CubeLogic이 핀을 믿지 않는다(dockPinBad)
constexpr uint8_t DOCK_PIN = 5;
// SW2(외함 둥근 버튼): BTN_N, D5 거쳐 SW2, 안쪽 풀업, LOW = 눌림. 꺼진 큐브를 켜는 길이기도 하다(docs/01-하드웨어/01-큐브.md)
constexpr uint8_t BTN_PIN = 7;
// 바닥 스위치. COM-NO가 닫히면(패드에 놓으면) LOW
constexpr uint8_t S1_PIN = 2;
constexpr uint8_t IMU_SDA = 11;
constexpr uint8_t IMU_SCL = 12;
// QMI8658 INT2 → GPIO13: Waveshare ESP32-S3-Matrix 회로도 넷(IMU_INT2 = IO13, INT1 = IO10). 실물 대조 전 [실측 필요]
constexpr uint8_t IMU_INT_PIN = 13;
