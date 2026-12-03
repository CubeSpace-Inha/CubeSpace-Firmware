#include <cassert>
#include <cstdio>
#include <algorithm>
#include <cstring>
#include <vector>
#include "pic_tx.h"

// 한 장짜리 올바른 그림: 색 1, 장 1(4 + 3 + 2 + 32 = 41바이트)
static std::vector<uint8_t> good() {
  std::vector<uint8_t> v = {1, 0, 1, 1, 255, 0, 0, 100, 0};
  v.resize(41, 0x11);
  return v;
}
// 길이만 맞는 149바이트(모양은 시험하지 않는 자리)
static std::vector<uint8_t> blob(size_t n) {
  std::vector<uint8_t> v(n);
  for (size_t i = 0; i < n; i++) v[i] = (uint8_t)(i * 7 + 3);
  return v;
}

static void feed(PicAsm& a, const std::vector<uint8_t>& v, const std::vector<int>& order) {
  const size_t chunks = (v.size() + 16) / 17;
  for (int k : order) {
    if ((size_t)k >= chunks) continue;
    size_t off = (size_t)k * 17, n = v.size() - off < 17 ? v.size() - off : 17;
    assert(a.data((uint16_t)off, v.data() + off, (uint8_t)n));
  }
}

static void test_asm_ok() {
  PicAsm a;
  auto v = good();
  a.begin(6, (uint16_t)v.size(), pic_crc16(v.data(), (uint16_t)v.size()), 7);
  assert(a.scene() == 6 && a.len() == 41 && a.gen() == 7);
  feed(a, v, {2, 0, 1});  // 섞인 차례
  assert(a.end(6) == PIC_OK);
  assert(a.crc() == pic_crc16(v.data(), 41) && memcmp(a.bytes(), v.data(), 41) == 0);
}

static void test_asm_missing() {
  PicAsm a;
  auto v = good();
  a.begin(6, 41, pic_crc16(v.data(), 41), 1);
  feed(a, v, {0, 2});
  assert(a.end(6) == PIC_BAD_CRC);
  PicAsm b;  // 시작 안 함 · 장면 다름
  assert(b.end(6) == PIC_BAD_CRC);
  b.begin(6, 41, pic_crc16(v.data(), 41), 1);
  feed(b, v, {0, 1, 2});
  assert(b.end(5) == PIC_BAD_CRC);
  assert(b.data(600, v.data(), 1) == false);  // 범위 밖 조각은 받지 않는다
}

// 빠진 Y 줄의 자리가 0으로 남아도 CRC가 우연히 맞는 그림: 받은 자리 표로 걸러야 한다
static void test_asm_missing_line_same_crc() {
  std::vector<uint8_t> v = {1, 0, 15, 7};  // 색 15 · 장 7 = 4 + 45 + 14 + 224 = 287바이트
  for (int i = 0; i < 45; i++) v.push_back((uint8_t)(i * 5 + 1));
  for (int i = 0; i < 7; i++) v.push_back(100), v.push_back(0);
  for (int i = 0; i < 224; i++) v.push_back((uint8_t)(i * 37 + 11));
  assert(v.size() == 287);
  std::vector<uint8_t> zero = v;
  std::fill(zero.begin() + 128, zero.begin() + 256, 0);
  const uint16_t want = pic_crc16(zero.data(), 287);
  bool hit = false;  // 128 · 129 두 바이트를 골라 0으로 채운 그림과 CRC가 같게 한다
  for (uint32_t x = 0; x < 65536 && !hit; x++) {
    v[128] = (uint8_t)(x >> 8), v[129] = (uint8_t)x;
    hit = pic_crc16(v.data(), 287) == want;
  }
  assert(hit && v != zero);
  PicView pv;
  assert(pic_parse(v.data(), 287, &pv) && pic_parse(zero.data(), 287, &pv));
  PicAsm a;
  a.begin(6, 287, pic_crc16(v.data(), 287), 1);
  assert(a.data(0, v.data(), 128));
  assert(a.data(256, v.data() + 256, 31));  // 128 ~ 255 줄이 빠짐
  assert(a.end(6) == PIC_BAD_CRC);
}

// END는 결과와 상관없이 모으기를 닫는다: 다음 pic · Y를 잃고 pice만 와도 앞 그림을 다시 내지 않는다
static void test_asm_end_closes() {
  PicAsm a;
  auto v = good();
  a.begin(6, 41, pic_crc16(v.data(), 41), 1);
  feed(a, v, {0, 1, 2});
  assert(a.end(6) == PIC_OK);
  assert(a.end(6) == PIC_BAD_CRC);
  assert(!a.data(0, v.data(), 17));
  a.begin(6, 41, pic_crc16(v.data(), 41), 1);
  feed(a, v, {0, 1});
  a.cancel();  // 큐브가 떠난 칸의 pic: 뒤 Y 줄이 섞이지 않게 닫는다
  assert(!a.data(34, v.data() + 34, 7));
  assert(a.end(6) == PIC_BAD_CRC);
}

static void test_asm_bad_format() {
  PicAsm a;
  auto v = blob(149);  // CRC는 맞지만 그림 모양이 아니다
  a.begin(6, 149, pic_crc16(v.data(), 149), 1);
  feed(a, v, {0, 1, 2, 3, 4, 5, 6, 7, 8});
  assert(a.end(6) == PIC_BAD_FORMAT);
}

static void test_tx_sequence() {
  PicTx t;
  auto v = blob(149);
  t.start(6, v.data(), 149, 0x1234);
  assert(t.busy() && !t.begun() && t.scene() == 6);
  uint8_t p[20];
  std::vector<uint8_t> got;
  assert(t.next(p) == 6 && p[0] == CMD_PIC_BEGIN && p[1] == 6 && p[2] == 149 && p[3] == 0 && p[4] == 0x34 && p[5] == 0x12);
  assert(t.begun());
  int data = 0;
  uint8_t n;
  while ((n = t.next(p)) && p[0] == CMD_PIC_DATA) {
    assert(n <= 20 && (size_t)(p[1] | p[2] << 8) == got.size());
    got.insert(got.end(), p + 3, p + n);
    data++;
  }
  assert(data == 9 && got == v);
  assert(n == 2 && p[0] == CMD_PIC_END && p[1] == 6);
  assert(!t.busy() && t.next(p) == 0);
}

static void test_tx_copies() {
  PicTx t;
  auto v = blob(149);
  t.start(6, v.data(), 149, 1);
  auto orig = v;
  std::fill(v.begin(), v.end(), 0xEE);
  uint8_t p[20];
  t.next(p);
  assert(t.next(p) == 20 && memcmp(p + 3, orig.data(), 17) == 0);
}

static void test_tx_abort() {
  PicTx t;
  auto v = blob(40);
  t.start(3, v.data(), 40, 1);
  uint32_t id = t.id();
  uint8_t p[20];
  assert(!t.begun());
  t.next(p);
  assert(t.begun());
  t.abort();
  assert(!t.busy() && t.next(p) == 0);
  t.start(3, v.data(), 40, 1);
  assert(t.id() == id + 1 && !t.begun() && t.busy());
}

int main() {
  test_asm_ok();
  test_asm_missing();
  test_asm_bad_format();
  test_asm_missing_line_same_crc();
  test_asm_end_closes();
  test_tx_sequence();
  test_tx_copies();
  test_tx_abort();
  std::puts("pic_tx OK");
  return 0;
}
