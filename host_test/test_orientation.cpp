#include <assert.h>
#include "orientation.h"
#include "cube_logic.h"
#include "dial.h"
#include "pad_motion.h"

// 두 기기의 시계가 다르고 다이얼은 여전히 정지로 보는 부드러운 밀기.
static void smoothSlide() {
  CubeOrientation cube;
  cube.contact(true, false);
  PadMotion pad;
  IrPoint ir{48, 32};
  pad.frame(&ir, 0, 0);
  pad.placed(2, 1, 10);
  float gravity[3] = {0,0,1}, bias[3] = {}, gyro[3] = {};
  Dial dial;
  Turn turn(bias, gravity, dial);
  uint8_t seq = 0;
  uint32_t last = 0;
  bool aligned = false;
  for (uint32_t t = 2; t <= 1250; t += 2) {
    float a[3] = {0,0,1};
    if (t >= 1100) a[0] = fminf(0.15f, (t-1100)*0.0075f);
    assert(turn.step(a, gyro, 0.002f, t, true));
    cube.imu(t+5000, 1000*(a[0]-gravity[0]), 0, turn.rate);
    const bool still = t-turn.stillSince >= Turn::STILL_HOLD_MS;
    if (t > 1100) assert(still);
    if (cube.sendAccel(still, t+5000) && t-last >= 40) {
      last = t;
      cube.sent(++seq, t+5000);
      pad.accel(2, 1, seq, t+5);
    }
    if (t % 50 == 0) {
      if (t == 1200) ir.x += 16;
      pad.frame(&ir, 1, t+10);
      CpMotion m;
      if (pad.take(2, 1, m)) aligned = cube.correct(m, t+5020);
    }
  }
  assert(aligned && cube.rotation() == 0);
}

static void rejectBrakeAndDelay() {
  for (int fault = 0; fault < 3; ++fault) {
    CubeOrientation cube;
    cube.contact(true, false);
    cube.imu(0, 0, 0, 0);
    cube.imu(200, 0, 0, 0);
    cube.imu(220, 120, 0, 0);
    cube.imu(240, 120, 0, 0);
    cube.sent(11, 240);
    if (fault == 0) cube.imu(270, -100, 0, 0);
    if (fault == 1) cube.contact(false, false), cube.contact(true, false);
    assert(!cube.correct({11, 10, 0, 16}, fault == 2 ? 440 : 285));
    assert(cube.rotation() == 2);
  }
}


static void pastStrokeAndClockWrap() {
  CubeOrientation cube;
  cube.contact(true, false);
  const uint32_t base = UINT32_MAX - 240;
  cube.imu(base, 0, 0, 0);
  cube.imu(base+185, 0, 0, 0);
  cube.sent(254, base+190);  // 앞 운동에서 보낸 값
  cube.imu(base+200, 140, 0, 0);
  cube.imu(base+216, 140, 0, 0);
  cube.sent(255, base+220);
  CpMotion sample{254, 45, 16, 0};
  assert(!cube.correct(sample, base+265));
  sample.seq = 255;
  uint8_t wire[6];
  assert(cp_motion(wire, sample) == 6);
  CpMotion received;
  assert(!cp_parse_motion(wire, 5, received));
  assert(cp_parse_motion(wire, 6, received));
  assert(cube.correct(received, base+280) && cube.rotation() == 0);
  for (int i = 0; i < 25; ++i) cube.turn(90, 0.02f);  // 45° 경계에서 흔들림
  cube.turn(100, 0.04f);
  assert(cube.rotation() == 0);
  cube.turn(-100, 0.04f);
  assert(cube.rotation() == 0);
}

int main() {
  pastStrokeAndClockWrap();
  smoothSlide();
  rejectBrakeAndDelay();
  for (int turn = 0; turn < 4; ++turn) {
    bool used[64] = {};
    for (int i = 0; i < 64; ++i) {
      int dest = orientedPixel(i, turn);
      assert(dest < 64 && !used[dest]);
      used[dest] = true;
      assert(orientedPixel(dest, (4 - turn) % 4) == i);
    }
  }
  assert(orientedPixel(0, 1) == 7 && orientedPixel(0, 2) == 63);
  CubeLogic logic;
  CubeIn in;
  in.dockPin = true;
  auto out = logic.step(in);
  assert(out.dockFacing && !out.docked);
  for (int direction = 0; direction < 4; ++direction) {
    CubeOrientation o;
    o.contact(true, false);
    o.turn(90, 0.02f);
    assert(o.rotation() == 2);
    const int dx[] = {16, 0, -16, 0}, dy[] = {0, 16, 0, -16};
    for (int t = 0; t <= 300; t += 10) o.imu(t, 0, 0, 0);
    for (int t = 310; t <= 360; t += 10) o.imu(t, 170, 0, 0);
    o.sent(255, 330);
    CpMotion motion{255, 20, (int8_t)dx[direction], (int8_t)dy[direction]};
    assert(o.correct(motion, 375));
    assert(!o.correct(motion, 380));
    int start = (4 - direction) % 4;
    assert(o.rotation() == start && o.faceRotation() == start);
    for (int i = 0; i < 50; ++i) o.turn(90, 0.02f);
    assert(o.rotation() == (start + 3) % 4 && o.faceRotation() == start);
    o.contact(false, false);
    o.turn(200, 0.02f);
    assert(o.rotation() == (start + 3) % 4 && o.faceRotation() == start);
    o.contact(false, true);
    assert(o.rotation() == 2 && o.faceRotation() == 2 && !o.correct(motion, 380));
    o.contact(true, false);
    for (int i = 0; i < 50; ++i) o.turn(90, 0.02f);
    assert(o.rotation() == 2);
  }
}
