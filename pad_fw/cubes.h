#pragma once
// 큐브 BLE 중앙. 무선은 코어 0의 연결 태스크와 칸마다 쓰기 태스크가 하고, loop는 상태를 읽고 사건을 꺼내고 명령을 넣기만 한다
#include <stdint.h>
#include "cube_pad_protocol.h"

// 큐브 알림 하나. gen은 칸 세대: 칸에 큐브가 새로 붙을 때마다 1씩 큼
struct CubeEv {
  uint8_t slot, n;  // slot 1 ~ 6, n = 바이트 수
  uint8_t d[12];  // 가장 긴 알림은 EV_VERSION 11바이트
  uint16_t gen;
  uint32_t ms;  // 패드가 받은 시각(millis)
};

// 버린 수(누적): 알림(사건 큐가 참), 명령(쓰기 대기열이 참), 연결 변수 바꾸기 실패
struct CubeStats {
  uint32_t events, cmds, params;
};

// 방향 보정은 시리얼 출력이 밀려도 놓임과 마지막 가속도 시각을 읽는다.
struct MotionInput {
  uint8_t contact = 0, seq = 0;  // contact는 EV_PLACED · EV_REMOVED · EV_DOCK
  bool accel = false, released = false;  // 한 프레임 사이 뗐다 다시 놓아도 이전 대응을 끊는다
  uint32_t contactMs = 0, accelMs = 0, identMs = 0;
  uint16_t identDuration = 0;
};
bool cubesMotionInput(uint8_t slot, uint16_t& gen, MotionInput& input);
void cubesSetMotion(uint8_t slot, uint16_t gen, const CpMotion* motion, uint32_t now);

uint8_t cubesSlots();  // 쓸 수 있는 칸 수(라이브러리 연결 수가 6보다 작으면 그 값, 태스크를 못 만들었으면 더 적게)
bool cubesBegin();     // 태스크를 모두 만들었으면 true
void cubesRequestScan();  // 연결 태스크가 빈 칸에 한 번 우선 탐색한다.
// 칸의 지금 연결 상태(이것이 기준이다). 붙어 있으면 true와 세대·큐브 MAC. 막히지 않는다
bool cubesLink(uint8_t slot, uint16_t* gen, char mac[18]);
bool cubesPeek(CubeEv* e);  // 다음 알림을 보기만 한다(없으면 false)
bool cubesPoll(CubeEv* e);  // 다음 알림을 꺼낸다
CubeStats cubesStats();
// gen은 loop가 PC에 알린 세대. 칸의 큐브가 그 뒤 바뀌었으면 쓰기 태스크가 버린다
void cubesSend(uint8_t slot, uint16_t gen, const uint8_t* d, uint8_t n);  // ASSIGN·ACK·UNLINK·IDENT: 에러·LED보다 먼저
void cubesSetLed(uint8_t slot, uint16_t gen, const CpLed& led);           // 칸마다 마지막 값만 보낸다
void cubesSetError(uint8_t slot, uint16_t gen, bool on);
void cubesSetTask(uint8_t slot, uint16_t gen, uint8_t state);  // 칸마다 마지막 값만 보낸다
// 그림 올리기: 칸마다 전송 하나와 받은 차례대로의 지우기(최대 4개)를 보낸다. 같은 칸에 새 그림이 오면 앞 전송을 끊는다
void cubesSendPic(uint8_t slot, uint16_t gen, uint8_t scene, const uint8_t* d, uint16_t len, uint16_t crc);
// 255 = 모두. 받은 지우기는 큐브의 결과나 패드의 9(대기열 참 · 큐브 바뀜 · 쓰기 실패)로 꼭 한 번 끝난다
void cubesClearPic(uint8_t slot, uint16_t gen, uint8_t scene);
// 패드가 직접 내는 그림 결과(4 · 9)를 하나 꺼낸다. 사건 큐를 거치지 않으므로 세대로 걸러지지 않는다
bool cubesPicResult(uint8_t* slot, uint8_t* scene, uint8_t* code);
// 칸에 붙은 큐브와 협상한 MTU(붙은 적 없으면 0). 진단용
uint16_t cubesMtu(uint8_t slot);
// 칸 링크의 실제 연결 간격(ms, 7.5는 7). 올리기 중이면 7, 아니면 30을 청한다. 붙어 있지 않거나 아직 모르면 0. 진단용
uint16_t cubesItvlMs(uint8_t slot);
// 펌웨어 올리기 패킷(BEGIN · DATA · END · ABORT)을 칸 쓰기 차례에 넣는다(응답 있는 쓰기). off는 결과에 그대로 돌려준다
// 칸마다 결과를 아직 꺼내지 않은 명령이 4개면 받지 않고 false(→ 바로 O,…,0)
bool cubesOtaSend(uint8_t slot, uint16_t gen, const uint8_t* p, uint8_t n, uint32_t off);
// 넣은 명령마다 결과가 꼭 하나 나온다. 큐브가 바뀌었거나 MTU가 모자라거나 쓰기가 끝내 안 되면 ok=false
struct OtaAck {
  uint8_t slot;
  uint32_t off;
  bool ok;
};
bool cubesOtaPoll(OtaAck* a);
