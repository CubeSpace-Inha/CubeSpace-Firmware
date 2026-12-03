// 큐브 그림 받기 상태기계 시험
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <algorithm>
#include <vector>
#include "cube_pad_protocol.h"
#include "pic.h"
#include "pic_rx.h"

typedef std::vector<uint8_t> Bytes;

// 색 2개 · 2장짜리 올바른 그림(길이 4 + 6 + 4 + 64 = 78)
static Bytes make_pic() {
  Bytes b = {PIC_VERSION, PIC_FLAG_LOOP, 2, 2, 255, 0, 0, 0, 0, 255, 100, 0, 200, 0};
  for (int i = 0; i < 64; i++) b.push_back(i % 3 == 0 ? 0x12 : 0x21);
  return b;
}

static std::vector<Bytes> pkt_begin(uint8_t scene, const Bytes& pic, uint16_t crcAdd = 0) {
  uint8_t o[20];
  uint8_t n = cp_pic_begin(o, scene, (uint16_t)pic.size(), (uint16_t)(pic_crc16(pic.data(), (uint16_t)pic.size()) + crcAdd));
  return {Bytes(o, o + n)};
}
static std::vector<Bytes> pkt_data(const Bytes& pic) {
  std::vector<Bytes> v;
  for (size_t off = 0; off < pic.size(); off += PIC_CHUNK) {
    uint8_t o[20];
    uint8_t n = cp_pic_data(o, (uint16_t)off, pic.data() + off, (uint8_t)std::min<size_t>(PIC_CHUNK, pic.size() - off));
    v.push_back(Bytes(o, o + n));
  }
  return v;
}
static Bytes pkt_end(uint8_t scene) { uint8_t o[20]; uint8_t n = cp_pic_end(o, scene); return Bytes(o, o + n); }

static uint8_t feed(PicRx& rx, const Bytes& p, uint32_t now, uint8_t link, PicDone (&d)[2]) {
  return rx.feed(p.data(), (uint8_t)p.size(), now, link, d);
}

static void test_rx_ok() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  assert(feed(rx, pkt_begin(5, pic)[0], 0, 1, d) == 0);
  for (auto& p : pkt_data(pic)) assert(feed(rx, p, 10, 1, d) == 0);
  assert(feed(rx, pkt_end(5), 20, 1, d) == 1);
  assert(d[0].scene == 5 && d[0].code == PIC_OK && d[0].len == pic.size());
  assert(memcmp(d[0].data, pic.data(), pic.size()) == 0);
}

static void test_rx_out_of_order() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  feed(rx, pkt_begin(5, pic)[0], 0, 1, d);
  auto v = pkt_data(pic);
  for (size_t i = v.size(); i-- > 0;) feed(rx, v[i], 1, 1, d);
  assert(feed(rx, pkt_end(5), 2, 1, d) == 1 && d[0].code == PIC_OK);
  assert(memcmp(d[0].data, pic.data(), pic.size()) == 0);
}

static void test_rx_missing_chunk() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  feed(rx, pkt_begin(5, pic)[0], 0, 1, d);
  auto v = pkt_data(pic);
  for (size_t i = 0; i < v.size(); i++) if (i != 2) feed(rx, v[i], 1, 1, d);
  assert(feed(rx, pkt_end(5), 2, 1, d) == 1);
  assert(d[0].scene == 5 && d[0].code == PIC_BAD_CRC && d[0].data == nullptr);
}

static void test_rx_bad_crc_and_format() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  feed(rx, pkt_begin(5, pic, 1)[0], 0, 1, d);
  for (auto& p : pkt_data(pic)) feed(rx, p, 1, 1, d);
  assert(feed(rx, pkt_end(5), 2, 1, d) == 1 && d[0].code == PIC_BAD_CRC);

  Bytes bad2 = make_pic(); bad2[1] = 0x02;  // 깃발의 다른 비트, CRC는 맞음
  feed(rx, pkt_begin(5, bad2)[0], 3, 1, d);
  for (auto& p : pkt_data(bad2)) feed(rx, p, 4, 1, d);
  assert(feed(rx, pkt_end(5), 5, 1, d) == 1 && d[0].code == PIC_BAD_FORMAT && d[0].data == nullptr);
}

static void test_rx_new_begin_cuts() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  feed(rx, pkt_begin(5, pic)[0], 0, 1, d);
  assert(feed(rx, pkt_begin(9, pic)[0], 1, 1, d) == 1);
  assert(d[0].scene == 5 && d[0].code == PIC_CUT);
  for (auto& p : pkt_data(pic)) feed(rx, p, 2, 1, d);
  assert(feed(rx, pkt_end(9), 3, 1, d) == 1 && d[0].scene == 9 && d[0].code == PIC_OK);
}

static void test_rx_idle_cut() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  feed(rx, pkt_begin(5, pic)[0], 0, 1, d);
  feed(rx, pkt_data(pic)[0], 1000, 1, d);
  assert(!rx.tick(2999, d));
  assert(rx.tick(3000, d) && d[0].scene == 5 && d[0].code == PIC_CUT);
  assert(!rx.tick(9000, d));
  assert(feed(rx, pkt_end(5), 3001, 1, d) == 1 && d[0].code == PIC_BAD_CRC);
}

static void test_rx_reject_begin() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  uint8_t o[20];
  uint8_t n = cp_pic_begin(o, 5, 594, 0);
  assert(rx.feed(o, n, 0, 1, d) == 1 && d[0].scene == 5 && d[0].code == PIC_BAD_FORMAT);
  n = cp_pic_begin(o, 5, 0, 0);
  assert(rx.feed(o, n, 0, 1, d) == 1 && d[0].code == PIC_BAD_FORMAT);
  n = cp_pic_begin(o, 7, 78, 0);
  assert(rx.feed(o, n, 0, 1, d) == 1 && d[0].scene == 7 && d[0].code == PIC_BAD_FORMAT);
  n = cp_pic_begin(o, 255, 78, 0);
  assert(rx.feed(o, n, 0, 1, d) == 1 && d[0].scene == 255 && d[0].code == PIC_BAD_FORMAT);
  // 거절한 BEGIN 뒤에는 받는 중이 아니다
  assert(feed(rx, pkt_end(5), 1, 1, d) == 1 && d[0].code == PIC_BAD_CRC);
}

static void test_rx_cut_and_reject() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  feed(rx, pkt_begin(5, pic)[0], 0, 1, d);
  uint8_t o[20]; uint8_t n = cp_pic_begin(o, 9, 594, 0);
  assert(rx.feed(o, n, 1, 1, d) == 2);
  assert(d[0].scene == 5 && d[0].code == PIC_CUT);
  assert(d[1].scene == 9 && d[1].code == PIC_BAD_FORMAT);
}

static void test_rx_new_link_drops_old() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  feed(rx, pkt_begin(5, pic)[0], 0, 1, d);
  assert(feed(rx, pkt_begin(9, pic)[0], 1, 2, d) == 0);
  for (auto& p : pkt_data(pic)) assert(feed(rx, p, 2, 2, d) == 0);
  assert(feed(rx, pkt_end(9), 3, 2, d) == 1 && d[0].scene == 9 && d[0].code == PIC_OK);
}

// 결과는 그 전송을 받은 연결의 것: A가 보내다 끊기고 B가 붙은 뒤의 2 s 끊김(4)이 B로 나가지 않게 스케치가 연결 번호를 본다
static void test_rx_result_keeps_link() {
  PicRx rx; PicDone d[2]; Bytes pic = make_pic();
  feed(rx, pkt_begin(5, pic)[0], 0, 1, d);
  assert(rx.tick(2000, d) && d[0].code == PIC_CUT && d[0].link == 1);
  feed(rx, pkt_begin(5, pic)[0], 3000, 2, d);
  assert(feed(rx, pkt_begin(6, pic)[0], 3001, 2, d) == 1 && d[0].scene == 5 && d[0].code == PIC_CUT && d[0].link == 2);
  for (auto& p : pkt_data(pic)) feed(rx, p, 3002, 2, d);
  assert(feed(rx, pkt_end(6), 3003, 2, d) == 1 && d[0].code == PIC_OK && d[0].link == 2);
  uint8_t o[20]; uint8_t n = cp_pic_begin(o, 7, 78, 0);
  assert(rx.feed(o, n, 3004, 3, d) == 1 && d[0].code == PIC_BAD_FORMAT && d[0].link == 3);
  assert(feed(rx, pkt_end(9), 3005, 4, d) == 1 && d[0].code == PIC_BAD_CRC && d[0].link == 4);
}

int main() {
  test_rx_ok();
  test_rx_out_of_order();
  test_rx_missing_chunk();
  test_rx_bad_crc_and_format();
  test_rx_new_begin_cuts();
  test_rx_idle_cut();
  test_rx_reject_begin();
  test_rx_cut_and_reject();
  test_rx_new_link_drops_old();
  test_rx_result_keeps_link();
  printf("pic_rx OK\n");
  return 0;
}
