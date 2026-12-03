#pragma once
// 패드가 PC에서 받은 그림을 모으고(PicAsm), 큐브로 20바이트 패킷씩 나눠 보내는(PicTx) 순수 부분
#include <stdint.h>
#include <string.h>
#include "cube_pad_protocol.h"
#include "pic.h"

// 칸 하나의 pic · Y · pice 줄을 모은다. 조각은 순서가 섞여도, 겹쳐도 된다
class PicAsm {
 public:
  // gen은 pic 줄을 받은 때 그 칸의 연결 세대: 그 사이 큐브가 바뀌었는지 패드가 비교한다
  void begin(uint8_t scene, uint16_t len, uint16_t crc, uint16_t gen) {
    memset(buf_, 0, sizeof buf_);  // 앞 그림 찌꺼기가 CRC를 우연히 맞추지 않게
    memset(got_, 0, sizeof got_);
    scene_ = scene; len_ = len > PIC_MAX ? PIC_MAX : len; crc_ = crc; gen_ = gen; on_ = true;
  }
  bool data(uint16_t offset, const uint8_t* d, uint8_t n) {
    if (!on_ || n == 0 || (uint32_t)offset + n > len_) return false;
    memcpy(buf_ + offset, d, n);
    for (uint16_t i = offset; i < offset + n; i++) got_[i >> 3] |= (uint8_t)(1u << (i & 7));
    return true;
  }
  // 결과와 상관없이 모으기를 닫는다: pic · Y를 잃은 뒤 pice만 와도 앞 그림을 다시 내지 않게
  uint8_t end(uint8_t scene) {
    const bool was = on_;
    on_ = false;
    if (!was || scene != scene_ || len_ == 0) return PIC_BAD_CRC;
    // 빠진 줄 자리는 0으로 남는다. CRC-16이 우연히 맞아도 받지 않은 자리가 있으면 버린다
    for (uint16_t i = 0; i < len_; i++)
      if (!(got_[i >> 3] & (1u << (i & 7)))) return PIC_BAD_CRC;
    if (pic_crc16(buf_, len_) != crc_) return PIC_BAD_CRC;
    PicView v;
    return pic_parse(buf_, len_, &v) ? PIC_OK : PIC_BAD_FORMAT;
  }
  void cancel() { on_ = false; }
  const uint8_t* bytes() const { return buf_; }
  uint16_t len() const { return len_; }
  uint16_t crc() const { return crc_; }
  uint8_t scene() const { return scene_; }
  uint16_t gen() const { return gen_; }

 private:
  uint8_t buf_[PIC_MAX] = {};
  uint8_t got_[(PIC_MAX + 7) / 8] = {};  // 받은 자리
  uint8_t scene_ = 0;
  uint16_t len_ = 0, crc_ = 0, gen_ = 0;
  bool on_ = false;
};

// BEGIN → DATA(17바이트씩) → END를 next() 한 번에 한 패킷씩 만든다. 자기 복사본을 들고 있어
// PicAsm 버퍼가 다음 그림으로 덮여도 보내는 중인 그림은 그대로다
class PicTx {
 public:
  void start(uint8_t scene, const uint8_t* d, uint16_t len, uint16_t crc) {
    if (len > PIC_MAX) len = PIC_MAX;
    memcpy(buf_, d, len);
    scene_ = scene; len_ = len; crc_ = crc; pos_ = 0; step_ = BEGIN; begun_ = false; id_++;
  }
  bool busy() const { return step_ != IDLE; }
  bool begun() const { return begun_; }  // BEGIN을 이미 내줬는가(abort 뒤에도 그대로)
  uint8_t next(uint8_t* out) {
    switch (step_) {
      case BEGIN:
        step_ = len_ ? DATA : END;
        begun_ = true;
        return cp_pic_begin(out, scene_, len_, crc_);
      case DATA: {
        uint8_t n = (uint8_t)(len_ - pos_ < PIC_CHUNK ? len_ - pos_ : PIC_CHUNK);
        uint8_t w = cp_pic_data(out, pos_, buf_ + pos_, n);
        pos_ = (uint16_t)(pos_ + n);
        if (pos_ >= len_) step_ = END;
        return w;
      }
      case END:
        step_ = IDLE;
        return cp_pic_end(out, scene_);
      default:
        return 0;
    }
  }
  void abort() { step_ = IDLE; }
  uint8_t scene() const { return scene_; }
  uint32_t id() const { return id_; }

 private:
  enum Step : uint8_t { IDLE, BEGIN, DATA, END };
  uint8_t buf_[PIC_MAX] = {};
  uint8_t scene_ = 0;
  uint16_t len_ = 0, crc_ = 0, pos_ = 0;
  uint32_t id_ = 0;
  Step step_ = IDLE;
  bool begun_ = false;
};
