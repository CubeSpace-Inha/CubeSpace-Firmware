#pragma once
// 큐브가 BLE로 새 펌웨어를 받는 판단(순수 C++). 순서 · 길이 · 표식 · 시간 초과를 보고,
// 플래시 쓰기와 해시 확인은 스케치가 한다. 새 이미지 첫 부팅의 확정 시한도 여기서 센다.
#include <stdint.h>
#include <string.h>
#include "cube_pad_protocol.h"

constexpr char OTA_MARKER[] = "CUBESPACE_CUBE_OTA_V1";  // 큐브 펌웨어에만 들어간다(패드 이미지를 막는 표식)
constexpr uint32_t OTA_IDLE_MS = 10000;        // 조각 없음 이만큼이면 중단
constexpr uint32_t OTA_PROGRESS_EVERY = 4096;  // 진행 보고 간격(바이트)
constexpr uint32_t OTA_CONFIRM_MS = 60000;     // 첫 부팅 확정 시한(부팅부터)
constexpr uint8_t OTA_MIN_PCT = 30;            // 외부 전원이 아닐 때 받기 시작할 최소 배터리 %

// WRITE · PROGRESS는 둘 다 그 조각을 플래시에 써야 한다. PROGRESS는 진행 보고도 함께 하라는 뜻(val = 받은 길이)
// FINISH: val = 길이. FAIL: err = OTA_E_*
struct OtaAct {
  enum Kind : uint8_t { NONE, START, WRITE, PROGRESS, FINISH, FAIL } kind = NONE;
  uint8_t err = 0;
  uint32_t val = 0;
};

class OtaRx {
 public:
  // 진행 중 새 BEGIN은 앞 것을 버리고 새로 시작한다. 거절(FAIL)이어도 앞 것은 이미 버려진다
  OtaAct begin(uint32_t len, uint8_t battPct, bool external, uint32_t now) {
    active_ = false;
    if (!external && battPct < OTA_MIN_PCT) return fail_(OTA_E_BATT);
    if (len == 0 || len > OTA_MAX_LEN) return fail_(OTA_E_SIZE);
    active_ = true; len_ = len; got_ = 0; tailN_ = 0; marker_ = false; last_ = now;
    OtaAct a; a.kind = OtaAct::START;
    return a;
  }

  OtaAct data(uint32_t off, const uint8_t* d, uint8_t n, uint32_t now) {
    if (!active_ || n == 0) return OtaAct();
    if (n > OTA_CHUNK) return finish_(fail_(OTA_E_SIZE));  // 조각 하나는 OTA_CHUNK 이하(표식 찾기 버퍼 보호)
    if ((uint64_t)off + n <= got_) { last_ = now; return OtaAct(); }  // 이미 받은 조각(재전송)
    if (off != got_) return finish_(fail_(OTA_E_ORDER));
    if ((uint64_t)off + n > len_) return finish_(fail_(OTA_E_SIZE));
    scan_(d, n);
    uint32_t before = got_;
    got_ += n; last_ = now;
    OtaAct a; a.kind = OtaAct::WRITE;
    if (got_ / OTA_PROGRESS_EVERY != before / OTA_PROGRESS_EVERY) { a.kind = OtaAct::PROGRESS; a.val = got_; }
    return a;
  }

  OtaAct end(uint32_t now) {
    (void)now;
    if (!active_) return OtaAct();
    active_ = false;
    if (got_ != len_) return fail_(OTA_E_SIZE);
    if (!marker_) return fail_(OTA_E_MARKER);
    OtaAct a; a.kind = OtaAct::FINISH; a.val = len_;
    return a;
  }

  OtaAct abort() {
    if (!active_) return OtaAct();
    active_ = false;
    return fail_(OTA_E_ABORT);
  }

  OtaAct tick(uint32_t now, bool linkUp, bool lowBatt) {
    if (!active_) return OtaAct();
    if (lowBatt) return finish_(fail_(OTA_E_LOWBATT));
    if (!linkUp) return finish_(fail_(OTA_E_LINK));
    if (now - last_ >= OTA_IDLE_MS) return finish_(fail_(OTA_E_TIMEOUT));
    return OtaAct();
  }

  // 스케치가 플래시 · 해시 실패를 알릴 때 진행 상태를 끝낸다
  void fail() { active_ = false; }

  bool active() const { return active_; }
  uint32_t got() const { return got_; }
  uint32_t len() const { return len_; }

 private:
  static constexpr uint8_t MLEN = sizeof(OTA_MARKER) - 1;  // 표식 바이트 수(NUL 제외)
  static constexpr uint8_t TAIL = MLEN - 1;                // 조각 경계에 걸친 표식을 위해 이어 볼 길이

  static OtaAct fail_(uint8_t err) {
    OtaAct a; a.kind = OtaAct::FAIL; a.err = err;
    return a;
  }
  OtaAct finish_(OtaAct a) { active_ = false; return a; }

  // 앞 조각 끝 TAIL바이트와 이번 조각을 이어 표식을 찾고, 새 끝 TAIL바이트를 남긴다
  void scan_(const uint8_t* d, uint8_t n) {
    uint8_t buf[TAIL + OTA_CHUNK];
    memcpy(buf, tail_, tailN_);
    memcpy(buf + tailN_, d, n);
    uint16_t total = (uint16_t)(tailN_ + n);
    if (!marker_) {
      for (uint16_t i = 0; i + MLEN <= total; i++)
        if (memcmp(buf + i, OTA_MARKER, MLEN) == 0) { marker_ = true; break; }
    }
    tailN_ = total < TAIL ? (uint8_t)total : TAIL;
    memcpy(tail_, buf + total - tailN_, tailN_);
  }

  bool active_ = false, marker_ = false;
  uint32_t len_ = 0, got_ = 0, last_ = 0;
  uint8_t tail_[TAIL] = {0};
  uint8_t tailN_ = 0;
};

// 채운 열 수 0~8
inline uint8_t ota_bar(uint32_t got, uint32_t len) {
  if (len == 0) return 0;
  uint32_t b = (uint32_t)((uint64_t)got * 8 / len);
  return b > 8 ? 8 : (uint8_t)b;
}

// 새 이미지 첫 부팅: 패드가 CMD_ASSIGN을 보내면 확정, 시한 안에 못 받으면 되돌린다
class OtaConfirm {
 public:
  void start(uint32_t now) { holding_ = true; t0_ = now; }
  bool assigned() {  // 확정할 차례면 한 번만 true
    if (!holding_) return false;
    holding_ = false;
    return true;
  }
  bool expired(uint32_t now) {  // 되돌릴 차례면 한 번만 true
    if (!holding_ || now - t0_ < OTA_CONFIRM_MS) return false;
    holding_ = false;
    return true;
  }
  bool holdsSleep() const { return holding_; }  // start 뒤 확정 · 만료 전까지 true

 private:
  bool holding_ = false;
  uint32_t t0_ = 0;
};
