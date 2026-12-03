#pragma once
// 올려 받은 LED 그림의 플래시 저장(LittleFS). 파일 하나 = [CRC u16][그림]. Arduino 전용
#include <stdint.h>

// 마운트한다. 실패하면 포맷한 적이 없다고 NVS 표시로 확인될 때만 포맷한다. 거짓이면 저장 없이 펌웨어 표정으로 돈다.
// 표시를 남기지 못하면 마운트돼도 영구 장면은 저장하지 않는다(sceneStoreSave 거짓)
bool sceneStoreBegin();
bool sceneStoreMounted();
// CRC가 맞는 파일마다 put을 부른다(put이 거짓이면 그 장면은 버린다)
void sceneStoreLoad(bool (*put)(uint8_t scene, const uint8_t* d, uint16_t n));
// 임시 파일에 다 쓰고 다시 읽어 맞으면 이름을 바꾼다. 실패하면 옛 파일은 그대로다
bool sceneStoreSave(uint8_t scene, const uint8_t* d, uint16_t n);
// 파일이 없으면 이미 지워진 것으로 보고 참. 마운트가 안 됐으면 거짓
bool sceneStoreRemove(uint8_t scene);
// 마운트가 안 된 큐브의 모두 지우기: 포맷하고 다시 마운트한다. 다시 마운트됐을 때만 참
bool sceneStoreFormat();
