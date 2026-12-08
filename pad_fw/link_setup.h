#pragma once
#include <string.h>
#include "cubes.h"

// 연결 태스크는 한 번에 한 큐브를 준비한다. 호출자는 구독 콜백과의 접근을 linkMux로 지킨다.
class LinkSetup {
 public:
  void begin(uint8_t slot, uint16_t gen) {
    slot_ = slot;
    gen_ = gen;
    count_ = 0;
  }
  bool preparing(uint8_t slot, uint16_t gen) const { return slot_ == slot && gen_ == gen; }
  void cancel(uint8_t slot) { if (slot_ == slot) slot_ = 0; }
  bool hold(const CubeEv& e) {
    if (!preparing(e.slot, e.gen) || count_ == CAPACITY) return false;
    if (e.d[0] == EV_ACCEL && count_ >= CAPACITY / 2) return false;
    events_[count_++] = e;
    return true;
  }
  template<class Send>
  bool publish(uint8_t slot, uint16_t gen, Send send) {
    if (!preparing(slot, gen)) return false;
    for (uint8_t i = 0; i < count_; ++i) send(events_[i]);
    slot_ = 0;
    return true;
  }

 private:
  static constexpr uint8_t CAPACITY = 16;
  CubeEv events_[CAPACITY] = {};
  uint8_t slot_ = 0, count_ = 0;
  uint16_t gen_ = 0;
};

// 실패한 광고만 한 스캔 동안 양보시켜 다른 큐브가 먼저 붙을 기회를 준다.
class ScanBackoff {
 public:
  static constexpr uint16_t INTERVAL_MS = 30;
  uint16_t beginScan(bool requested) {
    if (!requested) return 20;
    for (auto& p : peers_) p.used = false;
    return INTERVAL_MS;  // 수동 탐색 한 차례만 광고를 간격 내내 듣는다.
  }
  bool waiting(const uint8_t addr[6], uint8_t type, uint32_t now) const {
    for (const auto& p : peers_)
      if (p.used && now - p.at < 1000 && p.type == type && memcmp(p.addr, addr, 6) == 0) return true;
    return false;
  }
  void failed(const uint8_t addr[6], uint8_t type, uint32_t now) {
    auto& p = peers_[next_];
    memcpy(p.addr, addr, 6);
    p.type = type;
    p.at = now;
    p.used = true;
    next_ = (next_ + 1) % 6;
  }

 private:
  struct Peer { uint8_t addr[6], type; uint32_t at; bool used; } peers_[6] = {};
  uint8_t next_ = 0;
};
