#include <cassert>
#include <cstdint>
#include "pad_logo.h"

static uint8_t maxChan(uint32_t c) {
  uint8_t m = 0;
  for (int s = 0; s < 24; s += 8) m = (c >> s & 0xFF) > m ? (c >> s & 0xFF) : m;
  return m;
}

int main() {
  // 프레임 시간표: blink.gif 42장, 한 바퀴 4.2초(앞 38장 0.1초, 끝 눈 감는 4장 0.08 · 0.08 · 0.16 · 0.08초)
  assert(PAD_LOGO_FRAMES == 42);
  uint32_t sum = 0;
  for (int f = 0; f < PAD_LOGO_FRAMES; f++) sum += PAD_LOGO_FRAME_MS[f];
  assert(sum == PAD_LOGO_LOOP_MS && sum == 4200);
  assert(pad_logo_frame_at(0) == 0 && pad_logo_frame_at(99) == 0 && pad_logo_frame_at(100) == 1);
  assert(pad_logo_frame_at(3799) == 37 && pad_logo_frame_at(3800) == 38);
  assert(pad_logo_frame_at(3959) == 39 && pad_logo_frame_at(3960) == 40 && pad_logo_frame_at(4119) == 40);
  assert(pad_logo_frame_at(4120) == 41 && pad_logo_frame_at(4199) == 41);
  assert(pad_logo_frame_at(4200) == 0 && pad_logo_frame_at(4200 * 3 + 150) == 1);  // 끝나면 처음으로 돈다
  assert(PAD_LOGO_MS == 1000);

  // 모양: 8 × 8 그림의 한 칸 = LED 2 × 2라 16 × 16, 24칸 가운데(열 4 ~ 19)
  assert(PAD_LOGO_X0 == 4 && PAD_LOGO_SCALE == 2);
  int maxLit = 0;
  for (int f = 0; f < PAD_LOGO_FRAMES; f++) {
    int lit = 0;
    for (int k = 0; k < PAD_LOGO_ROWS; k++)
      for (int i = 0; i < PAD_LOGO_COLS; i++) {
        const uint32_t c = pad_logo_rgb(f, k, i);
        if (!c) continue;
        lit++;
        assert(i >= 4 && i < 20 && k >= 6 && k < 12);  // 얼굴은 가운데 줄 3 ~ 5칸(LED 줄 6 ~ 11)에만
        assert(maxChan(c) <= PAD_LOGO_PEAK);           // 가장 밝은 값은 평소 그림 창(12/255)을 넘지 않는다
        const int bx = 4 + (i - 4) / 2 * 2, by = k / 2 * 2;
        assert(c == pad_logo_rgb(f, by, bx));  // 한 칸의 LED 2 × 2는 같은 색
      }
    if (lit > maxLit) maxLit = lit;
  }
  assert(maxLit == 12 * 4);  // 얼굴을 활짝 뜬 모습: 켜진 칸 12 × LED 4

  // 첫 프레임: 두 눈의 왼쪽 위 칸이 흰색(12/255), 그 위 · 옆은 꺼짐
  assert(pad_logo_rgb(0, 6, 6) == 0x0C0C0C && pad_logo_rgb(7, 7, 7) == 0x0C0C0C);    // 왼쪽 눈(그림 열 1)
  assert(pad_logo_rgb(0, 6, 14) == 0x0C0C0C && pad_logo_rgb(7, 7, 15) == 0x0C0C0C);  // 오른쪽 눈(그림 열 5)
  assert(pad_logo_rgb(0, 5, 6) == 0 && pad_logo_rgb(0, 6, 5) == 0 && pad_logo_rgb(0, 6, 10) == 0);
  assert(pad_logo_rgb(0, 6, 8) != 0 && pad_logo_rgb(0, 6, 8) != 0x0C0C0C);  // 그 옆 칸은 색이 있다
  // 눈 감은 프레임(40): 맨 아래 줄만 남는다
  for (int k = 6; k < 10; k++)
    for (int i = 0; i < PAD_LOGO_COLS; i++) assert(pad_logo_rgb(40, k, i) == 0);
  assert(pad_logo_rgb(40, 10, 8) != 0 && pad_logo_rgb(40, 11, 17) != 0);

  // 범위 밖은 꺼짐
  assert(pad_logo_rgb(0, -1, 6) == 0 && pad_logo_rgb(0, 16, 6) == 0 && pad_logo_rgb(0, 6, -1) == 0 && pad_logo_rgb(0, 6, 24) == 0);
  assert(pad_logo_rgb(PAD_LOGO_FRAMES, 6, 6) == 0);
  return 0;
}
