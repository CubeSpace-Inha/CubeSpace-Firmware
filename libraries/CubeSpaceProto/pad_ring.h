// 패드 둘레 불빛: 큐브 아래 4x4 LED 블록 바깥 한 칸, 6x6 테두리 20자리를 그린다.
// 자리는 PC 좌표(행 x 24 + 열)로 세고, 시계 방향(테두리 왼쪽 위 모서리부터)이다.
// 판 밖으로 나간 자리는 -1이며 그리지 않는다(돌기 속도는 그대로, 보이는 칸만 줄어든다).
// pr_paint는 384자 칸 글자 버퍼(판 좌표)에 얹는다. rotated면 칸 i를 383 - i에 쓴다.
// 순수 헤더: Arduino 의존 없음.
#pragma once
#include <stddef.h>
#include <stdint.h>

enum RingMode : uint8_t { RING_OFF = 0, RING_SPIN = 1, RING_BLINK = 2 };

// row · col = PC 좌표의 4x4 왼쪽 위
struct Ring {
  RingMode mode = RING_OFF;
  uint8_t row = 0, col = 0;
};

constexpr uint8_t PR_LEN = 20, PR_SPIN_LIT = 3;
constexpr uint32_t PR_STEP_MS = 50;  // 돌기 한 칸 = 패드 한 장(50 ms), 한 바퀴 1000 ms

// 20자리의 PC 좌표 칸 번호. 위 줄 0~5, 오른쪽 6~9, 아래 줄 10~15, 왼쪽 16~19. 판 밖은 -1
static inline void pr_positions(uint8_t row, uint8_t col, int16_t out[PR_LEN]) {
  int n = 0;
  int r, c;
  auto put = [&](int rr, int cc) {
    out[n++] = (rr >= 0 && rr < 16 && cc >= 0 && cc < 24) ? (int16_t)(rr * 24 + cc) : (int16_t)-1;
  };
  for (c = col - 1; c <= col + 4; c++) put(row - 1, c);
  for (r = row; r <= row + 3; r++) put(r, col + 4);
  for (c = col + 4; c >= col - 1; c--) put(row + 4, c);
  for (r = row + 3; r >= row; r--) put(r, col - 1);
}

// 칸 1~6의 둘레를 cells(판 좌표)에 칸 글자로 얹는다. off · 판 밖 자리 · rings[0]은 건드리지 않는다
static inline void pr_paint(const Ring rings[7], uint32_t ms, bool rotated, char cells[384]) {
  // 깜빡임을 먼저, 돌기를 나중에 그린다: 꺼진 깜빡임 둘레가 겹친 돌기 자리를 덮어 지우지 않게
  for (int pass = 0; pass < 2; pass++)
  for (int slot = 1; slot <= 6; slot++) {
    const Ring& g = rings[slot];
    if (g.mode == RING_OFF || (g.mode == RING_SPIN) != (pass == 1)) continue;
    int16_t p[PR_LEN];
    pr_positions(g.row, g.col, p);
    int head = (int)((ms / PR_STEP_MS) % PR_LEN);
    for (int k = 0; k < PR_LEN; k++) {
      char ch;
      if (g.mode == RING_SPIN) {
        int back = (head - k + PR_LEN) % PR_LEN;  // head부터 거꾸로 센 거리
        if (back >= PR_SPIN_LIT) continue;
        ch = (char)('0' + slot);
      } else {
        ch = (char)('a' + slot - 1);
      }
      if (p[k] < 0) continue;
      cells[rotated ? 383 - p[k] : p[k]] = ch;
    }
  }
}
