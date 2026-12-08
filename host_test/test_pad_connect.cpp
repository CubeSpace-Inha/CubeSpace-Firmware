#include <cassert>
#include "../pad_fw/link_setup.h"

int main() {
  LinkSetup setup;
  CubeEv placed = {2, 3, {EV_PLACED, 7, 2}, 12, 100};
  unsigned delivered = 0;
  auto receive = [&](const CubeEv& e) {
    assert(e.gen == 12 && e.slot == 2);
    ++delivered;
  };
  setup.begin(2, 11);
  assert(!setup.hold(placed));  // 다른 세대의 늦은 알림
  setup.cancel(2);
  assert(!setup.publish(2, 11, receive));
  setup.begin(2, 12);
  CubeEv accel = placed;
  accel.d[0] = EV_ACCEL;
  for (int k = 0; k < 32; ++k) setup.hold(accel);
  assert(setup.hold(placed));  // 가속도 폭주에도 놓임 자리 보존
  setup.cancel(1);             // 다른 칸이 끊겨도 진행한다
  assert(setup.publish(2, 12, receive) && delivered == 9);
  assert(!setup.publish(2, 12, receive));
  setup.begin(2, 13);
  setup.cancel(2);
  assert(!setup.publish(2, 13, receive));

  ScanBackoff failures;
  uint8_t addr[6] = {};
  const uint32_t t = UINT32_MAX - 100;
  for (uint8_t k = 0; k < 6; ++k) {
    addr[5] = k;
    assert(!failures.waiting(addr, 0, t));
    failures.failed(addr, 0, t);
  }
  for (uint8_t k = 0; k < 6; ++k) {
    addr[5] = k;
    assert(failures.waiting(addr, 0, t + 200));
    assert(!failures.waiting(addr, 1, t + 200));
    assert(!failures.waiting(addr, 0, t + 1200));
  }
  const auto normalWindow = failures.beginScan(false);
  assert(failures.waiting(addr, 0, t + 200));
  assert(failures.beginScan(true) > normalWindow);
  for (uint8_t k = 0; k < 6; ++k) {
    addr[5] = k;
    assert(!failures.waiting(addr, 0, t + 200));
  }
  failures.failed(addr, 0, t + 210);
  assert(failures.beginScan(false) == normalWindow);
  assert(failures.waiting(addr, 0, t + 220));
}
