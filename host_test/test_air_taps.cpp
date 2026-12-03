// 공중 두드림 단계 시험
#include <cassert>
#include <cstdio>

#include "air_taps.h"

int main() {
  AirTaps a;
  assert(a.hit(0) == 1);
  assert(a.hit(1000) == 2);
  assert(a.hit(2500) == 3);
  assert(a.hit(4000) == 4);
  assert(a.hit(4100) == 4);  // 5번째부터는 4단계 그대로
  assert(a.hit(4100 + AirTaps::CHAIN_MS + 1) == 1);  // 3 s 넘게 쉬면 처음부터
  a.hit(10000);
  a.reset();
  assert(a.hit(10100) == 1);
  std::puts("air_taps OK");
  return 0;
}
