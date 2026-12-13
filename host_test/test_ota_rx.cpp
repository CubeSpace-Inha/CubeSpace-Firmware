// 큐브 펌웨어 받기 판단(ota_rx.h) 시험
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <vector>
#include "cube_pad_protocol.h"
#include "ota_rx.h"

typedef std::vector<uint8_t> Bytes;

// 길이 n 이미지. at >= 0이면 그 위치에 표식을 넣는다
static Bytes image(size_t n, int at) {
  Bytes b(n, 0xAA);
  if (at >= 0) memcpy(b.data() + at, OTA_MARKER, sizeof(OTA_MARKER) - 1);
  return b;
}
static OtaAct send(OtaRx& r, const Bytes& b, uint32_t off, uint8_t n, uint32_t now = 0) {
  return r.data(off, b.data() + off, n, now);
}

static void test_begin_battery() {
  OtaRx r;
  OtaAct a = r.begin(1000, 29, false, 0);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_BATT && !r.active());
  assert(r.begin(1000, 29, true, 0).kind == OtaAct::START);
  assert(r.begin(1000, 30, false, 0).kind == OtaAct::START);
}

static void test_begin_size() {
  OtaRx r;
  OtaAct a = r.begin(OTA_MAX_LEN + 1, 100, true, 0);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_SIZE);
  a = r.begin(0, 100, true, 0);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_SIZE);
  assert(r.begin(OTA_MAX_LEN, 100, true, 0).kind == OtaAct::START);
}

static void test_full_transfer() {
  OtaRx r;
  Bytes img = image(300, 50);
  assert(r.begin(300, 100, true, 0).kind == OtaAct::START && r.active() && r.len() == 300);
  assert(send(r, img, 0, 128).kind == OtaAct::WRITE);
  assert(send(r, img, 128, 128).kind == OtaAct::WRITE);
  assert(send(r, img, 256, 44).kind == OtaAct::WRITE);
  assert(r.got() == 300);
  OtaAct a = r.end(0);
  assert(a.kind == OtaAct::FINISH && a.val == 300 && !r.active());
}

static void test_progress_every_4096() {
  OtaRx r;
  Bytes img = image(10000, 0);
  r.begin(10000, 100, true, 0);
  int progress = 0;
  for (uint32_t off = 0; off < 10000; off += 128) {
    uint8_t n = (uint8_t)(10000 - off < 128 ? 10000 - off : 128);
    OtaAct a = send(r, img, off, n);
    uint32_t after = off + n;
    bool cross = after / 4096 != off / 4096;
    if (cross) {
      assert(a.kind == OtaAct::PROGRESS && a.val == after && a.val >= 4096 * (after / 4096));
      progress++;
    } else {
      assert(a.kind == OtaAct::WRITE);
    }
  }
  assert(progress == 2);
}

static void test_dup_chunk_ignored() {
  OtaRx r;
  Bytes img = image(400, 0);
  r.begin(400, 100, true, 0);
  send(r, img, 0, 128);
  send(r, img, 128, 128);
  assert(send(r, img, 128, 128).kind == OtaAct::NONE);
  assert(r.active() && r.got() == 256);
  assert(send(r, img, 256, 128).kind == OtaAct::WRITE);
}

static void test_out_of_order() {
  OtaRx r;
  Bytes img = image(400, 0);
  r.begin(400, 100, true, 0);
  send(r, img, 0, 128);
  OtaAct a = send(r, img, 256, 128);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_ORDER && !r.active());
}

static void test_overflow() {
  OtaRx r;
  Bytes img = image(400, 0);
  r.begin(200, 100, true, 0);
  send(r, img, 0, 128);
  OtaAct a = send(r, img, 128, 128);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_SIZE && !r.active());
}

static void test_marker_across_chunks() {
  OtaRx r;
  Bytes img = image(300, 120);  // 120~140, 조각 경계 128에 걸친다
  r.begin(300, 100, true, 0);
  send(r, img, 0, 128); send(r, img, 128, 128); send(r, img, 256, 44);
  assert(r.end(0).kind == OtaAct::FINISH);

  OtaRx q;
  Bytes none = image(300, -1);
  q.begin(300, 100, true, 0);
  send(q, none, 0, 128); send(q, none, 128, 128); send(q, none, 256, 44);
  OtaAct a = q.end(0);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_MARKER && !q.active());
}

static void test_short_end() {
  OtaRx r;
  Bytes img = image(300, 0);
  r.begin(300, 100, true, 0);
  send(r, img, 0, 128); send(r, img, 128, 128);
  OtaAct a = r.end(0);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_SIZE && !r.active());
}

static void test_abort() {
  OtaRx r;
  assert(r.abort().kind == OtaAct::NONE);
  r.begin(300, 100, true, 0);
  OtaAct a = r.abort();
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_ABORT && !r.active());
}

static void test_timeout_link_low() {
  OtaRx r;
  assert(r.tick(0, true, false).kind == OtaAct::NONE);  // 진행 중 아님
  r.begin(300, 100, true, 0);
  assert(r.tick(9999, true, false).kind == OtaAct::NONE);
  OtaAct a = r.tick(10000, true, false);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_TIMEOUT && !r.active());
  assert(r.tick(20000, false, true).kind == OtaAct::NONE);

  OtaRx l;
  l.begin(300, 100, true, 0);
  a = l.tick(5, false, false);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_LINK && !l.active());

  OtaRx b;
  b.begin(300, 100, true, 0);
  a = b.tick(5, true, true);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_LOWBATT && !b.active());

  // 조각이 오면 시간 초과 시계가 다시 시작한다
  OtaRx c;
  Bytes img = image(300, 0);
  c.begin(300, 100, true, 0);
  send(c, img, 0, 128, 8000);
  assert(c.tick(17999, true, false).kind == OtaAct::NONE);
  assert(c.tick(18000, true, false).kind == OtaAct::FAIL);
}

static void test_rebegin_restarts() {
  OtaRx r;
  Bytes img = image(300, 0);
  r.begin(300, 100, true, 0);
  send(r, img, 0, 128);
  assert(r.got() == 128);
  assert(r.begin(300, 100, true, 5).kind == OtaAct::START);
  assert(r.active() && r.got() == 0);
}

static void test_fail_from_sketch() {
  OtaRx r;
  r.begin(300, 100, true, 0);
  r.fail();
  assert(!r.active());
}

static void test_chunk_too_big() {
  OtaRx r;
  Bytes img = image(400, 0);
  r.begin(400, 100, true, 0);
  OtaAct a = r.data(0, img.data(), 129, 1);
  assert(a.kind == OtaAct::FAIL && a.err == OTA_E_SIZE && !r.active());
}

static void test_marker_every_offset() {
  for (int at = 0; at <= 400 - 21; at++) {
    OtaRx r;
    Bytes img = image(400, at);
    r.begin(400, 100, true, 0);
    for (uint32_t off = 0; off < 400; off += 128)
      send(r, img, off, (uint8_t)(400 - off < 128 ? 400 - off : 128));
    assert(r.end(0).kind == OtaAct::FINISH);
  }
}

static void test_marker_small_chunks() {
  OtaRx r;
  Bytes img = image(60, 10);  // 표식 10~30을 7바이트씩 나눠 보냄
  r.begin(60, 100, true, 0);
  for (uint32_t off = 0; off < 60; off += 7)
    send(r, img, off, (uint8_t)(60 - off < 7 ? 60 - off : 7));
  assert(r.end(0).kind == OtaAct::FINISH);
}

static void test_clock_wraparound() {
  OtaRx r;
  r.begin(300, 100, true, 0xFFFFFFF0u);
  assert(r.tick(0x26FF, true, false).kind == OtaAct::NONE);
  assert(r.tick(0x2700, true, false).kind == OtaAct::FAIL);
  OtaConfirm c;
  c.start(0xFFFFFFF0u);
  assert(!c.expired(0xFFFFFFF0u + 59999));
  assert(c.expired(0xFFFFFFF0u + 60000));
}

static void test_bar() {
  assert(ota_bar(0, 800) == 0);
  assert(ota_bar(400, 800) == 4);
  assert(ota_bar(800, 800) == 8);
  assert(ota_bar(5, 0) == 0);
}

static void test_confirm() {
  OtaConfirm c;
  assert(!c.holdsSleep());
  c.start(0);
  assert(c.holdsSleep());
  assert(!c.expired(59999));
  assert(c.assigned());
  assert(!c.holdsSleep());
  assert(!c.expired(70000));
  assert(!c.assigned());

  OtaConfirm d;
  d.start(0);
  assert(d.expired(60000));
  assert(!d.expired(60001));
  assert(!d.holdsSleep());
}

int main() {
  test_begin_battery();
  test_begin_size();
  test_full_transfer();
  test_progress_every_4096();
  test_dup_chunk_ignored();
  test_out_of_order();
  test_overflow();
  test_marker_across_chunks();
  test_short_end();
  test_abort();
  test_timeout_link_low();
  test_rebegin_restarts();
  test_fail_from_sketch();
  test_chunk_too_big();
  test_marker_every_offset();
  test_marker_small_chunks();
  test_clock_wraparound();
  test_bar();
  test_confirm();
  printf("test_ota_rx: ok\n");
  return 0;
}
