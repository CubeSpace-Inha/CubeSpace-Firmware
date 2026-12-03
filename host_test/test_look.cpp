// 윗면 그림이 시안 GIF(큐브 24장)와 칸마다 같은지 본다. 기대 그림은 look_expected.h(GIF에서 뽑음)
// 상태 그림은 프레임 첫 시각에 그려 본다. 이번에 새로 정한 움직임(exact)은 프레임 끝 시각에도 같아야 한다.
// 옛 판을 그대로 둔 움직임(켜짐 · 깸 · 바닥 깜빡임 · 잠드는 화면 · 두드림)은 시안 GIF가 옛 펌웨어를 33 ms마다 찍은 것이라 첫 시각만 본다.
// 다이얼은 Face에 단계를 넣어 시간을 흘리며 프레임 가운데 시각을 본다
#include <cassert>
#include <cstdio>
#include <initializer_list>
#include "face.h"
#include "look_expected.h"

using cube_eyes::State;

// 시안 글자 → 펌웨어 색. 시안 GIF는 밝기를 펴서 그렸으므로 색만 견주고 밝기는 켜짐 · 꺼짐만 본다
static uint32_t colorOf(char k) {
  switch (k) {
    case 'W': return 0xFFFFFF;  // 눈 반짝임 · 느낌표
    case 'Y': return 0xFFC395;  // 켜짐 · 깸
    case 'B': return 0x4589FF;  // 무선 없음 · 블루투스 기호
    case 'G': return 0x48E66D;  // 무선 연결
    case 'g': return 0x55FF93;
    case 'b': return 0x55B0FF;
    case 'o': return 0xFFAC3D;
    case 'T': return 0x88E2CA;  // 다이얼
    case 'E': return 0xF4FFFB;  // 다이얼 앞끝
    case 'R': return 0xFF393D;  // 큰 에러
    case 'r': return 0xFF0000;  // 센서 끊김 테두리
    case 'O': return 0xFF8C00;  // 끊김 느낌표
    case 'P': return 0xE1B5FF;  // 잠드는 눈
  }
  assert(false);
  return 0;
}

static bool same(const uint8_t (&lv)[64], const uint32_t (&col)[64], const LookFrame& f, const char* what) {
  for (int i = 0; i < 64; i++) {
    const char k = f.rows[i / 8][i % 8];
    if ((lv[i] != 0) == (k != '.') && (k == '.' || col[i] == colorOf(k))) continue;
    std::printf("%s: %u ms 프레임, 칸 (%d, %d) 시안 %c, 그림 밝기 %u 색 %06X\n", what, f.at, i % 8, i / 8, k, lv[i], col[i]);
    for (int r = 0; r < 8; r++) {
      std::printf("  %s   ", f.rows[r]);
      for (int c = 0; c < 8; c++) std::printf("%c", lv[r * 8 + c] ? '#' : '.');
      std::printf("\n");
    }
    return false;
  }
  return true;
}

template <size_t N>
static bool checkState(const char* what, State st, const LookFrame (&frames)[N], bool exact = true) {
  bool ok = true;
  for (const auto& f : frames) {
    for (uint32_t t : {f.at + 1, f.at + f.ms - 1}) {
      FaceOut o;
      o.state = st;
      o.elapsed = t;
      uint8_t lv[64];
      uint32_t col[64];
      faceFrame(o, 0, 0, lv, col);
      ok = same(lv, col, f, what) && ok;
      if (!exact) break;
    }
  }
  return ok;
}

// 인식된 평소(앱 도안)에서 다이얼 단계를 넣고, 시안 프레임마다 그 가운데 시각의 그림을 본다
template <size_t N>
static bool checkDial(const char* what, int8_t level, const LookFrame (&frames)[N]) {
  Face F;
  uint32_t now = 1000;
  FaceIn in;
  in.radio = in.recognised = in.onPad = in.iconRows = true;
  FaceOut o;
  for (int i = 0; i < 1500; i++) in.now = now++, o = F.step(in);
  assert(o.icon);
  in.dial = level;
  const uint32_t t0 = now;
  bool ok = true;
  for (const auto& f : frames) {
    while (now <= t0 + f.at + f.ms / 2) in.now = now++, o = F.step(in);
    assert(!o.icon);
    uint8_t lv[64];
    uint32_t col[64];
    faceFrame(o, 0, 0, lv, col);
    ok = same(lv, col, f, what) && ok;
  }
  return ok;
}

int main() {
  bool ok = true;
  ok = checkState("01 켜짐", State::Boot, kBoot, false) && ok;
  ok = checkState("02 깸", State::Waking, kWaking, false) && ok;
  ok = checkState("03 무선 없음 · 들림", State::Offline, kOfflineAir) && ok;
  ok = checkState("04 무선 없음 · 바닥", State::OnSurface, kOfflineDown, false) && ok;
  ok = checkState("05 인식한 순간", State::Linked, kLinked) && ok;
  ok = checkState("06 배정 전 · 패드 위", State::Unassigned, kUnassigned) && ok;
  ok = checkState("08 배정 전 · 바닥", State::Searching, kSearchingDown, false) && ok;
  ok = checkState("09 배정 전 · 들림", State::Lifted, kLiftedAir) && ok;
  ok = checkState("10 무선 끊김", State::Reconnecting, kReconnecting) && ok;
  ok = checkState("15 한 번 두드림 칸", State::TouchOne, kTouchOne, false) && ok;
  ok = checkState("15 두 번 두드림 칸", State::TouchTwo, kTouchTwo, false) && ok;
  ok = checkState("16 세 번 두드림 칸", State::TouchThree, kTouchThree, false) && ok;
  ok = checkState("22 잠드는 화면", State::SleepEntry, kSleep, false) && ok;
  ok = checkState("23 큰 에러", State::Failed, kFailed) && ok;
  ok = checkState("24 센서 끊김", State::SensorError, kSensor) && ok;
  ok = checkDial("11 다이얼 왼쪽 조금", -1, kDialLeft1) && ok;
  ok = checkDial("12 다이얼 왼쪽 많이", -2, kDialLeft2) && ok;
  ok = checkDial("13 다이얼 오른쪽 조금", 1, kDialRight1) && ok;
  ok = checkDial("14 다이얼 오른쪽 많이", 2, kDialRight2) && ok;
  assert(ok);
  std::puts("look OK");
  return 0;
}
