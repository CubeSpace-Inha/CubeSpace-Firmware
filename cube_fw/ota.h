#pragma once
// 큐브 펌웨어를 BLE로 받기 · 쓰기 · 첫 부팅 확정(하드웨어 층). 판단은 ota_rx.h(PC에서 시험)
// 플래시 지우기 · 쓰기와 SHA-256은 코어 0의 전용 태스크가 해서 1 ms loop와 loop 워치독을 막지 않는다
#include <stddef.h>
#include <stdint.h>

// 부팅 때 한 번(BLE 전에). 큐 · 쓰기 태스크를 만들고, 돌고 있는 칸이 확정 대기(PENDING_VERIFY)면 60 s 시한을 건다
void otaSetup();
// BLE 받기 콜백에서 부른다. OTA 명령(0x10~0x13)이면 OTA 큐에 넣고(차면 버린다) true
bool otaOnWrite(const uint8_t* d, size_t n);
// loop의 1 ms 틱마다. 받은 명령을 판단해 쓰기 태스크로 넘기고 결과를 EV_OTA로 알린다. 성공하면 200 ms 뒤 재시작
void otaLoop(uint32_t now, bool linkUp, bool lowBatt, uint8_t battPct, bool external);
// CMD_ASSIGN을 받았을 때. 확정 대기 중이면 새 이미지를 확정하고 EV_OTA 확정을 보낸다
void otaOnAssign();
// 받는 중 · 마무리 중 · 재시작 대기 · 확정 대기: 유휴 · 도크 잠을 막는다(CubeIn.otaHold)
bool otaHoldSleep();
// 진행 막대 열 수: 받는 중이면 1~8, 아니면 0(평소 화면)
uint8_t otaBar();

// EV_OTA를 패드로 보낸다. cube_fw.ino(BLE 코드 옆)에 있다
void otaEvent(uint8_t stage, uint32_t val);
