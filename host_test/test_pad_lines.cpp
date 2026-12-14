#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
#include "pad_lines.h"

static bool P(const std::string& s, PadCmd* c) { return pl_parse(s.c_str(), s.size(), c); }
static int sum(const uint8_t* v) { return v[0] + v[1] + v[2]; }

int main() {
  PadCmd c;
  assert(pl_parse("ack,3", 5, &c) && c.kind == PC_ACK && c.slot == 3);
  assert(pl_parse("ident,2,200", 11, &c) && c.kind == PC_IDENT && c.slot == 2 && c.ms == 200);
  assert(pl_parse("led,1,FFDC00,1,183C7EFFFF7E3C18", 31, &c) && c.kind == PC_LED && c.led.g == 0xDC && c.led.blink && c.led.rows[3] == 0xFF);
  std::string w = "W" + std::string(384, '.'); w[1] = 'a';
  assert(pl_parse(w.c_str(), w.size(), &c) && c.kind == PC_FRAME && c.cells[0] == 'a' && c.cells[1] == '.');
  assert(!pl_parse("W...", 4, &c));      // 길이 틀림
  assert(!pl_parse("ack,7", 5, &c));     // 슬롯 1~6
  assert(!pl_parse("ack,0", 5, &c));

  // 앱 pad-usb lines.ts의 out.* 가 만드는 줄 그대로(끝 개행 포함)
  assert(P("hello\n", &c) && c.kind == PC_HELLO);
  assert(P("scan\r\n", &c) && c.kind == PC_SCAN);
  assert(!P("scan,1", &c) && !P("scan,", &c) && !P("scanner", &c));
  assert(P("ping\n", &c) && c.kind == PC_PING);  // 앱이 살아 있다는 신호(1 s마다)
  assert(!P("ping,1\n", &c));
  // 지연 측정 번호: 0~65535
  assert(P("echo,7\n", &c) && c.kind == PC_ECHO && c.ms == 7 && P("echo,65535", &c) && c.ms == 65535);
  assert(!P("echo", &c) && !P("echo,65536", &c) && !P("echo,1,2", &c));
  // 패드 LED 밝기(%): 앱 설정 값. 0~100만 받는다
  assert(P("bright,60\n", &c) && c.kind == PC_BRIGHT && c.pct == 60);
  assert(P("bright,0", &c) && c.pct == 0 && P("bright,100", &c) && c.pct == 100);
  assert(!P("bright,101", &c) && !P("bright", &c) && !P("bright,", &c) && !P("bright,5,1", &c) && !P("bright,-1", &c));
  assert(pad_dim(12, 100) == 12 && pad_dim(12, 50) == 6 && pad_dim(12, 5) == 1);  // 0이 아니면 최소 1
  assert(pad_dim(0, 60) == 0 && pad_dim(36, 0) == 0 && pad_dim(255, 60) == 153);
  assert(P("ack,6\n", &c) && c.kind == PC_ACK && c.slot == 6);
  assert(P("unlink,4\n", &c) && c.kind == PC_UNLINK && c.slot == 4);
  assert(P("ident,1,200\r\n", &c) && c.kind == PC_IDENT && c.ms == 200);
  assert(P("led,2,0A0B0C,0,0001020304050607\n", &c) && c.kind == PC_LED && c.slot == 2 && c.led.r == 0x0A && c.led.b == 0x0C && !c.led.blink && c.led.rows[7] == 0x07);
  assert(P("error,5,1\n", &c) && c.kind == PC_ERROR && c.slot == 5 && c.on);
  assert(P("cbright,2,5\n", &c) && c.kind == PC_CBRIGHT && c.slot == 2 && c.step == 5);
  assert(P("cbright,6,1", &c) && c.step == 1 && P("cbright,1,8", &c) && c.step == 8);
  assert(!P("cbright,2,0", &c) && !P("cbright,2,9", &c) && !P("cbright,0,3", &c) && !P("cbright,2", &c));
  assert(P("error,5,0\n", &c) && c.kind == PC_ERROR && !c.on);
  std::string wl = w + "\n";
  assert(P(wl, &c) && c.kind == PC_FRAME);
  std::string all = "W";
  for (int i = 0; i < 384; i++) all += "1a2b3c4d5e6fA.BrCwDEF"[i % 21];
  assert(P(all, &c) && c.cells[383] == all[384]);
  assert(!P("W" + std::string(383, '.') + "x", &c));   // 모르는 글자
  assert(!P("error,5,2", &c) && !P("error,0,1", &c));
  assert(!P("led,1,FFDC0,1,183C7EFFFF7E3C18", &c));     // 색 6자리
  assert(!P("led,1,FFDC00,1,183C7EFFFF7E3C1", &c));     // 도안 16자리
  assert(!P("led,1,FFDC00,2,183C7EFFFF7E3C18", &c));
  assert(!P("ident,1,x", &c) && !P("ident,1,70000", &c));
  assert(!P("ack,3,4", &c) && !P("hello,1", &c) && !P("", &c) && !P("#boot", &c) && !P("zzz", &c));

  uint8_t rgb[3];
  pl_cell_color('a', 0, 12, rgb); assert(sum(rgb) > 0);
  pl_cell_color('a', 600, 12, rgb); assert(sum(rgb) > 0);
  pl_cell_color('.', 0, 12, rgb); assert(sum(rgb) == 0);
  pl_cell_color('?', 0, 12, rgb); assert(sum(rgb) == 0);

  // 켜 둔 색: 앱 큐브 색 표(슬롯 1~6), 밝기 level = 255 기준 비율
  pl_cell_color('1', 5000, 255, rgb); assert(rgb[0] == 0x7c && rgb[1] == 0x5c && rgb[2] == 0xff);
  pl_cell_color('2', 5000, 255, rgb); assert(rgb[0] == 0x12 && rgb[1] == 0xb5 && rgb[2] == 0xd6);
  pl_cell_color('6', 5000, 255, rgb); assert(rgb[0] == 0xea && rgb[1] == 0xb3 && rgb[2] == 0x08);
  pl_cell_color('2', 5000, 0, rgb); assert(sum(rgb) == 0);
  uint8_t half[3]; pl_cell_color('4', 0, 128, half);
  assert(half[0] == (0xff * 128) / 255 && half[1] == (0x8a * 128) / 255 && half[2] == (0x1f * 128) / 255);

  // 실제 30 ms 프레임에서 꺼지거나 한꺼번에 밝아지지 않고, 가운데까지 밝아졌다가 어두워진다.
  const char pulsing[] = "abcdefABCDEFrw";
  for (size_t k = 0; k < sizeof(pulsing) - 1; ++k) {
    const char code = pulsing[k];
    const unsigned period = code == 'r' ? 1000 : (code >= 'A' && code <= 'F' ? 800 : 1600);
    pl_cell_color(code, 0, 12, rgb);
    const int low = sum(rgb);
    assert(low > 0);
    int previous = low, peak = 0;
    for (unsigned t = 30; t < period + 30; t += 30) {
      const unsigned at = t < period ? t : period;  // 마지막은 주기 끝
      pl_cell_color(code, at, 12, rgb);
      const int current = sum(rgb);
      if (at <= period / 2) assert(current >= previous);
      else if (at - 30 >= period / 2) assert(current <= previous);  // 가운데를 넘는 한 칸은 오르내림이 섞인다
      assert(abs(current - previous) <= 4);
      if (current > peak) peak = current;
      previous = current;
    }
    assert(previous == low && peak > low + 2);
    pl_cell_color(code, period / 2, 0, rgb); assert(sum(rgb) == 0);
  }
  pl_cell_color('r', 500, 12, rgb); assert(rgb[0] == 9 && rgb[1] == 0 && rgb[2] == 0);
  pl_cell_color('w', 800, 12, rgb); assert(rgb[0] == 9 && rgb[1] == 9 && rgb[2] == 9);

  // 그림 올리기 줄
  assert(P("pic,2,6,149,1A2B\n", &c) && c.kind == PC_PIC && c.slot == 2 && c.scene == 6 && c.picLen == 149 && c.picCrc == 0x1A2B);
  assert(P("pic,1,40,593,ffff", &c) && c.picLen == 593 && c.picCrc == 0xFFFF);
  assert(P("Y20010" "01020304\n", &c) && c.kind == PC_PIC_DATA && c.slot == 2 && c.offset == 0x0010 && c.dataLen == 4 && c.data[3] == 4);
  assert(P("pice,2,6", &c) && c.kind == PC_PIC_END && c.slot == 2 && c.scene == 6);
  assert(P("picx,2,255", &c) && c.kind == PC_PIC_CLEAR && c.scene == 255);
  assert(P("picx,2,6", &c) && c.scene == 6);
  assert(!P("pic,7,6,149,1A2B", &c));    // 칸 7
  assert(!P("pic,2,7,149,1A2B", &c));    // 없는 장면
  assert(!P("pic,2,255,149,1A2B", &c));  // 올리기는 255 불가
  assert(!P("pic,2,6,594,1A2B", &c));    // 길이 594
  assert(!P("pic,2,6,0,1A2B", &c));
  assert(!P("pic,2,6,149,1A2", &c));     // CRC 4자리
  assert(!P("pic,2,6,149,1A2G", &c));
  assert(!P("pice,2,255", &c));
  assert(!P("picx,2,7", &c));
  assert(!P("Y20010" "010", &c));        // 홀수 자리
  assert(!P("Y20010", &c));              // 데이터 없음
  assert(!P("Y20010" "0G", &c));         // 16진 아님
  assert(!P("Y70010" "01", &c));
  assert(!P("Y200101", &c));             // 위치만 있고 데이터 없음
  assert(P("Y2" "0010" + std::string(256, 'A'), &c) && c.dataLen == 128);
  assert(!P("Y2" "0010" + std::string(258, 'A'), &c));

  // 펌웨어 올리기: Q<칸><길이 hex 8><SHA hex 64>, O<칸><위치 hex 8><데이터 hex>, otae · otax
  {
    std::string sha;
    for (int i = 0; i < 32; i++) sha += i == 0 ? "A1" : i == 31 ? "5f" : "00";
    assert(P("Q1" "000AC920" + sha, &c) && c.kind == PC_OTA_BEGIN && c.slot == 1 && c.otaLen == 0xAC920 && c.sha[0] == 0xA1 && c.sha[31] == 0x5F && c.sha[1] == 0);
    assert(P("Q6" "000AC920" + sha + "\n", &c) && c.slot == 6);
    assert(!P("Q1" "000AC920" + sha.substr(0, 62), &c));   // 길이 73
    assert(!P("Q1" "000AC920" + sha + "0", &c));            // 길이 75
    assert(!P("Q7" "000AC920" + sha, &c) && !P("Q0" "000AC920" + sha, &c));
    std::string bad = sha; bad[10] = 'G';
    assert(!P("Q1" "000AC920" + bad, &c));
    assert(!P("Q1" "000AC92G" + sha, &c));
    std::string d;
    for (int i = 0; i < 128; i++) d += "AB";
    assert(P("O2" "00000100" + d, &c) && c.kind == PC_OTA_DATA && c.slot == 2 && c.otaOff == 0x100 && c.dataLen == 128 && c.data[0] == 0xAB && c.data[127] == 0xAB);
    assert(P("O3" "000FFF00" "0102", &c) && c.otaOff == 0xFFF00 && c.dataLen == 1 + 1 && c.data[1] == 2);
    assert(P("O3" "00000000" "0a", &c) && c.dataLen == 1 && c.data[0] == 0x0A);
    assert(!P("O2" "00000100" + d + "AB", &c));             // 129바이트
    assert(!P("O2" "00000100" "ABC", &c));                   // 홀수 길이
    assert(!P("O2" "00000100", &c));                         // 데이터 없음
    assert(!P("O2" "00000100" "0G", &c));
    assert(!P("O7" "00000100" "AB", &c) && !P("O0" "00000100" "AB", &c));
    assert(P("otae,3", &c) && c.kind == PC_OTA_END && c.slot == 3);
    assert(P("otax,6\n", &c) && c.kind == PC_OTA_ABORT && c.slot == 6);
    assert(!P("otae,0", &c) && !P("otax,7", &c) && !P("otae", &c) && !P("otae,3,1", &c));
  }

  // task · ring 줄
  assert(P("task,3,1", &c) && c.kind == PC_TASK && c.slot == 3 && c.task == 1);
  assert(P("task,3,0", &c) && c.task == 0);
  assert(P("task,3,2", &c) && c.task == 2);
  assert(!P("task,3,3", &c) && !P("task,7,1", &c) && !P("task,3", &c) && !P("task,3,1,0", &c));
  assert(P("ring,2,off", &c) && c.kind == PC_RING && c.slot == 2 && c.ring == RING_OFF);
  assert(P("ring,2,spin,5,10", &c) && c.ring == RING_SPIN && c.row == 5 && c.col == 10);
  assert(P("ring,6,blink,12,20", &c) && c.ring == RING_BLINK && c.row == 12 && c.col == 20);
  assert(!P("ring,2,spin,13,0", &c) && !P("ring,2,spin,0,21", &c) && !P("ring,2,off,1,1", &c));
  assert(!P("ring,2,spin,5", &c) && !P("ring,2,turn,5,10", &c) && !P("ring,0,off", &c));

  // bloom · grid 줄
  assert(P("bloom,2,3,4,9,12", &c) && c.kind == PC_BLOOM && c.slot == 2 && c.row == 3 && c.col == 4 && c.r1 == 9 && c.c1 == 12);
  assert(P("bloom,1,0,0,15,23", &c));
  assert(!P("bloom,1,16,0,15,23", &c) && !P("bloom,1,0,24,0,23", &c) && !P("bloom,1,5,5,4,5", &c));
  assert(!P("bloom,1,5,5,5,4", &c) && !P("bloom,7,0,0,1,1", &c) && !P("bloom,2,3,4,9", &c));
  assert(P("grid,3,4,move", &c) && c.kind == PC_GRID && c.slot == 3 && c.zone == 4 && !c.rest);
  assert(P("grid,3,8,rest", &c) && c.zone == 8 && c.rest);
  assert(P("grid,3,off", &c) && c.kind == PC_GRID && c.zone == -1);
  assert(!P("grid,3,9,move", &c) && !P("grid,3,4,stop", &c) && !P("grid,3", &c) && !P("grid,3,off,move", &c));
  assert(P("led,1,FFDC00,1,183C7EFFFF7E3C18", &c) && c.kind == PC_LED);  // 5조각 줄은 그대로

  std::puts("test_pad_lines ok");
  return 0;
}
