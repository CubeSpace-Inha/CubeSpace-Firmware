#pragma once
#include "pad_out.h"

// 적외선의 새 점과 놓인 칸, 또는 한 칸의 식별 점멸이 유일하게 대응할 때만 추적한다.
// 1/16 센서 피치 좌표. PC에 알리는 짝짓기와 별도로, 이번 이동의 수신자만 고른다.
class PadMotion {
  static constexpr int SLOTS = 6, NEAR = 23;
  static constexpr uint32_t PAIR_MS = 180;  // BLE 놓임과 점 출현의 최대 허용 차이
  static constexpr uint32_t KEEP_MS = 2*PAIR_MS + 50;
  static constexpr uint32_t PROBE_RETRY_MS = 20000;  // 식별해도 짝지어지지 않는 큐브를 다시 식별하기까지(두드릴 때마다 적외선이 꺼지지 않게)
  struct Slot {
    uint16_t gen = 0;
    uint32_t placedMs = 0, accelMs = 0, probeAt = 0;
    uint8_t seq = 0;
    bool placed = false, anchor = false, pending = false, onSurface = false, probeWanted = false;
    bool acknowledged = false, probed = false;
    CpMotion motion = {};
  } slots_[SLOTS+1];
  struct Track {
    IrPoint pos = {}, rest = {};
    uint32_t born = 0, restMs = 0, driftMs = 0;
    uint8_t slot = 0;
    bool fresh = false, armed = false, drifting = false;
  } tracks_[SLOTS];
  bool bound(uint8_t slot) const {
    for (int i = 0; i < count_; ++i)
      if (tracks_[i].slot == slot) return true;
    return false;
  }
  int count_ = 0;
  bool probeSent_ = false, identBusy_ = false;
  uint32_t probeMs_ = 0, identUntil_ = 0;
  uint32_t frameMs_ = 0;
  struct Identify {
    uint8_t slot = 0;
    uint32_t start = 0, duration = 0;
    IrPoint vanished = {};
    bool off = false;
    uint32_t offMs = 0;
  } ident_;

  static int distance2(IrPoint a, IrPoint b) {
    const int x = a.x-b.x, y = a.y-b.y;
    return x*x + y*y;
  }
  void clearTracks() {
    count_ = 0;
    ident_ = {};
    for (auto& s : slots_) s.anchor = s.pending = s.placed = false;
  }

 public:
  void reset(uint8_t slot) {
    slots_[slot] = {};
    for (int i = 0; i < count_; ++i)
      if (tracks_[i].slot == slot) tracks_[i].slot = 0, tracks_[i].fresh = false;
    if (ident_.slot == slot) ident_ = {};
  }
  void placed(uint8_t slot, uint16_t gen, uint32_t ms) {
    auto& s = slots_[slot];
    if (s.gen == gen && bound(slot)) return;  // CMD_ASSIGN에 대한 중복 놓임
    const bool acknowledged = s.gen == gen && s.acknowledged;
    reset(slot);
    s.acknowledged = acknowledged;
    s.onSurface = s.probeWanted = true;
    s.gen = gen;
    s.placed = true;
    s.placedMs = ms;
  }
  void ack(uint8_t slot, uint16_t gen) {
    auto& s = slots_[slot];
    if (s.gen != gen) reset(slot);
    s.gen = gen;
    s.acknowledged = true;
  }
  void unlink(uint8_t slot) { slots_[slot].acknowledged = false; }

  void identify(uint8_t slot, uint16_t gen, uint32_t now, uint32_t duration) {
    const bool overlap = identBusy_ && (int32_t)(identUntil_ - now) > 0;
    if (!overlap || (int32_t)(now + duration + 100 - identUntil_) > 0) identUntil_ = now + duration + 100;
    identBusy_ = true;
    if (!duration || overlap) { ident_ = {}; return; }
    slots_[slot].gen = gen;
    ident_ = {slot, now, duration, {}, false};
  }
  void accel(uint8_t slot, uint16_t gen, uint8_t seq, uint32_t now) {
    auto& s = slots_[slot];
    if (s.gen != gen) return;
    s.seq = seq;
    s.accelMs = now;
    s.anchor = true;
    if (s.onSurface) s.probeWanted = true;
  }

  // 점보다 늦게 연결된 큐브도 찾는다. 앱이 동작 중이면 앱의 슬롯 인식 뒤에 시도한다.
  // 놓임 또는 실제 움직임 뒤 한 번만 시도해 책상 위 큐브를 반복해서 깨우지 않는다.
  // 한 번 식별했는데도 짝지어지지 않은 큐브는 PROBE_RETRY_MS 동안 다시 식별하지 않는다(새로 놓으면 바로 시도한다).
  uint8_t probe(uint32_t now, bool appActive = false) {
    if (identBusy_ || (probeSent_ && now - probeMs_ < 1500)) return 0;
    bool unbound = false;
    for (int i = 0; i < count_; ++i)
      if (!tracks_[i].slot && now - tracks_[i].born >= 180) unbound = true;
    if (!unbound) return 0;
    for (uint8_t k = 1; k <= SLOTS; ++k) {
      auto& s = slots_[k];
      if ((appActive && !s.acknowledged) || !s.probeWanted || bound(k) || now - s.placedMs < 250) continue;
      if (s.probed && now - s.probeAt < PROBE_RETRY_MS) continue;
      s.probeWanted = false;
      s.probed = true;
      s.probeAt = now;
      probeSent_ = true;
      probeMs_ = now;
      return k;
    }
    return 0;
  }

  void frame(const IrPoint* points, int n, uint32_t now) {
    const bool gap = now - frameMs_ > 125;
    frameMs_ = now;
    if (n > SLOTS || gap) clearTracks();
    if (n > SLOTS) return;
    if (identBusy_ && (int32_t)(now - identUntil_) >= 0) identBusy_ = false;
    if (ident_.slot && now - ident_.start > ident_.duration + 250) ident_ = {};

    Track next[SLOTS] = {};
    int candidates[SLOTS] = {}, uses[SLOTS] = {}, match[SLOTS] = {};
    for (int i = 0; i < n; ++i) {
      for (int j = 0; j < count_; ++j) {
        if (distance2(points[i], tracks_[j].pos) > NEAR*NEAR) continue;
        ++candidates[i];
        ++uses[j];
        match[i] = j;
      }
    }
    int born = 0, lost = 0, absent = -1;
    bool ambiguous = false;
    for (int j = 0; j < count_; ++j) {
      if (uses[j] == 0) { ++lost; absent = j; }
      if (uses[j] != 1 && tracks_[j].slot) {
        auto& s = slots_[tracks_[j].slot];
        s.pending = s.anchor = false;
      }
      if (uses[j] > 1) ambiguous = true;
    }
    for (int i = 0; i < n; ++i) {
      if (!candidates[i]) ++born;
      else if (candidates[i] > 1) ambiguous = true;
    }
    if (ambiguous || (born && lost)) ident_ = {};
    if (ident_.slot && lost) {
      // 요청받은 큐브의 점이 그대로 보이면 다른 점의 감지 누락이다.
      for (int j = 0; j < count_; ++j)
        if (tracks_[j].slot == ident_.slot && uses[j]) ident_ = {};
    }
    if (ident_.slot && lost) {
      if (lost == 1 && !ident_.off && now - ident_.start <= 200 &&
          (!tracks_[absent].slot || tracks_[absent].slot == ident_.slot)) {
        ident_.vanished = tracks_[absent].pos;
        ident_.off = true;
        ident_.offMs = now;
      } else ident_ = {};
    }
    for (int i = 0; i < n; ++i) {
      Track& t = next[i];
      if (candidates[i] == 1 && uses[match[i]] == 1) {
        t = tracks_[match[i]];
        observe(t, points[i], now);
        t.pos = points[i];
      } else {
        t.pos = t.rest = points[i];
        t.born = t.restMs = now;
        t.fresh = !gap && !ambiguous && born == 1 && !lost;
        if (ident_.slot && ident_.off && t.fresh &&
            now - ident_.start >= ident_.duration && now - ident_.offMs + 75 >= ident_.duration &&
            distance2(t.pos, ident_.vanished) <= 8*8) {
          t.slot = ident_.slot;
          slots_[t.slot].placed = false;
          ident_ = {};
        }
      }
    }
    // 모호한 분기나 합류에서 사라진 칸의 보정은 다음 식별까지 멈춘다.
    for (int j = 0; j < count_; ++j) {
      if (uses[j] != 1 || !tracks_[j].slot) continue;
      for (int i = 0; i < n; ++i)
        if (candidates[i] > 1 && distance2(points[i], tracks_[j].pos) <= NEAR*NEAR)
          slots_[tracks_[j].slot].pending = slots_[tracks_[j].slot].anchor = false;
    }
    int waiting = 0, fresh = 0, slot = 0, track = 0;
    for (int k = 1; k <= SLOTS; ++k) {
      auto& s = slots_[k];
      if (s.placed && now - s.placedMs > KEEP_MS) s.placed = false;
      if (s.placed) ++waiting, slot = k;
    }
    for (int i = 0; i < n; ++i) {
      if (next[i].fresh && !next[i].slot && now - next[i].born <= KEEP_MS) ++fresh, track = i;
    }
    if (waiting == 1 && fresh == 1 && !ambiguous && !lost && !identBusy_) {
      // 뒤늦게 도착한 두 번째 놓임이나 점까지 본 뒤 확정한다. 먼저 온 것끼리 바로 묶으면 서로 바뀔 수 있다.
      const uint32_t placeAge = now - slots_[slot].placedMs;
      const uint32_t pointAge = now - next[track].born;
      const uint32_t difference = placeAge > pointAge ? placeAge - pointAge : pointAge - placeAge;
      if (difference <= PAIR_MS && placeAge >= PAIR_MS && pointAge >= PAIR_MS) {
        next[track].slot = slot;
        slots_[slot].placed = false;
      }
    } else if (waiting > 1 || fresh > 1 || ambiguous || born > 1) {
      for (auto& s : slots_) s.placed = false;
      for (int i = 0; i < n; ++i) next[i].fresh = false;
    }
    if (identBusy_)
      for (int i = 0; i < n; ++i) next[i].fresh = false;
    memcpy(tracks_, next, sizeof tracks_);
    count_ = n;
  }

  bool take(uint8_t slot, uint16_t gen, CpMotion& m) {
    auto& s = slots_[slot];
    if (s.gen != gen || !s.pending) return false;
    m = s.motion;
    s.pending = false;
    return true;
  }

 private:
  void observe(Track& t, IrPoint pos, uint32_t now) {
    const int moved = distance2(pos, t.rest);
    if (moved <= 2*2) {
      t.drifting = false;
      if (now - t.restMs >= 150) t.armed = true;
      return;
    }
    if (!t.drifting) {
      t.drifting = true;
      t.driftMs = now;
    }
    if (t.armed && moved < 8*8 && now - t.driftMs <= 150) return;
    auto& s = slots_[t.slot];
    if (t.slot && t.armed && s.anchor && now - s.accelMs <= 120 && now - t.driftMs <= 150 && moved >= 8*8 && moved <= 32*32) {
      s.motion = {s.seq, (uint8_t)(now-s.accelMs), (int8_t)(pos.x-t.rest.x), (int8_t)(pos.y-t.rest.y),
                  (uint8_t)(now-t.driftMs)};
      s.pending = true;
      s.anchor = false;
    }
    t.rest = pos;
    t.restMs = now;
    t.armed = t.drifting = false;
  }
};
