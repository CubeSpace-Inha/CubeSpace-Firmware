#pragma once
// 큐브가 BLE로 그림 한 장을 받는 상태기계. 조각 순서가 뒤바뀌어도 되고, 다 맞아야만 결과 0을 낸다(순수 C++)
#include <stdint.h>
#include <string.h>
#include "cube_pad_protocol.h"
#include "pic.h"

// link: 그 전송을 받은 BLE 연결 번호. 결과는 그 연결이 아직 붙어 있을 때만 보낸다(다음 패드가 남의 결과를 받지 않게)
struct PicDone { uint8_t scene, code; const uint8_t* data; uint16_t len; uint8_t link; };

class PicRx {
 public:
  static constexpr uint32_t IDLE_MS = 2000;

  bool receiving() const { return active_; }

  // 패킷 하나를 먹고 끝난 전송 수(0~2)를 돌려준다. link는 패킷을 받은 BLE 연결 번호
  uint8_t feed(const uint8_t* p, uint8_t n, uint32_t now, uint8_t link, PicDone (&done)[2]) {
    if (n < 1) return 0;
    // 앞 연결은 이미 끊겨 알릴 곳이 없으니 말없이 버린다
    if (active_ && link != link_) active_ = false;
    uint8_t cnt = 0;
    switch (p[0]) {
      case CMD_PIC_BEGIN: {
        if (n < 6) return 0;
        if (active_) { done[cnt++] = {scene_, PIC_CUT, nullptr, 0, link_}; active_ = false; }
        uint8_t scene = p[1];
        uint16_t len = (uint16_t)(p[2] | (p[3] << 8));
        if (len == 0 || len > PIC_MAX || pic_scene_index(scene) < 0) {
          done[cnt++] = {scene, PIC_BAD_FORMAT, nullptr, 0, link};
          return cnt;
        }
        active_ = true; link_ = link; scene_ = scene; len_ = len;
        crc_ = (uint16_t)(p[4] | (p[5] << 8)); last_ = now;
        memset(got_, 0, sizeof(got_));
        return cnt;
      }
      case CMD_PIC_DATA: {
        if (n < 3 || !active_) return 0;
        uint16_t off = (uint16_t)(p[1] | (p[2] << 8));
        for (uint8_t i = 0; i < n - 3; i++) {
          uint32_t pos = (uint32_t)off + i;
          if (pos >= len_) continue;
          buf_[pos] = p[3 + i];
          got_[pos >> 3] |= (uint8_t)(1u << (pos & 7));
        }
        last_ = now;
        return 0;
      }
      case CMD_PIC_END: {
        if (n < 2) return 0;
        uint8_t scene = p[1];
        if (!active_ || scene != scene_) {
          active_ = false;
          done[0] = {scene, PIC_BAD_CRC, nullptr, 0, link};
          return 1;
        }
        active_ = false;
        done[0] = finish();
        return 1;
      }
    }
    return 0;
  }

  // 받는 중 마지막 패킷에서 IDLE_MS가 지났으면 끊긴 것으로 끝낸다
  bool tick(uint32_t now, PicDone* done) {
    if (!active_ || (uint32_t)(now - last_) < IDLE_MS) return false;
    active_ = false;
    *done = {scene_, PIC_CUT, nullptr, 0, link_};
    return true;
  }

 private:
  PicDone finish() const {
    for (uint16_t i = 0; i < len_; i++)
      if (!(got_[i >> 3] & (1u << (i & 7)))) return {scene_, PIC_BAD_CRC, nullptr, 0, link_};
    if (pic_crc16(buf_, len_) != crc_) return {scene_, PIC_BAD_CRC, nullptr, 0, link_};
    PicView v;
    if (!pic_parse(buf_, len_, &v)) return {scene_, PIC_BAD_FORMAT, nullptr, 0, link_};
    return {scene_, PIC_OK, buf_, len_, link_};
  }

  bool active_ = false;
  uint8_t link_ = 0, scene_ = 0;
  uint16_t len_ = 0, crc_ = 0;
  uint32_t last_ = 0;
  uint8_t buf_[PIC_MAX];
  uint8_t got_[(PIC_MAX + 7) / 8];
};
