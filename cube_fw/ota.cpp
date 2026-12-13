#include "ota.h"

#include <Arduino.h>
#include <Preferences.h>
#include <Update.h>
#include <esp_ota_ops.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/task.h>
#include <mbedtls/sha256.h>
#include <string.h>

#include "cube_pad_protocol.h"
#include "ota_rx.h"

// 큐브 펌웨어 표식: 스크립트와 받는 큐브가 이것이 있는 이미지만 받는다(패드 펌웨어 · 옛 펌웨어를 막는다)
// (OTA_MARKER는 constexpr 배열이라 배열 초기화에 못 쓴다: 가리켜서 이미지에 남긴다)
__attribute__((used)) static const char* const otaMarker = OTA_MARKER;

// Update(설치본 Updater.cpp) 확인한 것: begin()은 칸을 지우지 않고 4 KB 버퍼만 잡는다. write()는 4 KB가 차면 그 자리를 쓰기 직전에
// 지운다(64 KB 경계면 64 KB 블록, 아니면 4 KB 섹터). 마지막 4 KB 미만은 남은 길이와 같아질 때 쓴다. 첫 16바이트는 end()에서야 써서
// 덜 쓴 칸은 부팅되지 않는다. end()가 부팅 칸을 바꾼다(esp_ota_set_boot_partition). 그래서 Update 호출은 모두 쓰기 태스크에서만 한다

constexpr uint8_t RX_DEPTH = 72;    // BLE 콜백 → loop(창 8192 B = 64조각 + 패드 쓰기 재시도로 겹친 DATA 여유)
constexpr uint8_t JOB_DEPTH = 32;   // loop → 쓰기 태스크(차 있으면 loop가 RX 큐를 덜 꺼낸다)
constexpr uint8_t DONE_DEPTH = 4;   // 쓰기 태스크 → loop
constexpr uint32_t RESTART_MS = 200;  // OTA_DONE 알림이 무선으로 나갈 시간
constexpr char NVS_NS[] = "cube_ota";
constexpr char NVS_SHA4[] = "sha4";  // 받은 이미지 SHA 앞 4바이트(리틀 엔디언). 새 이미지가 확정 때 EV_OTA 값으로 보낸다

struct OtaPkt {
  uint8_t n;
  uint8_t d[5 + OTA_CHUNK];
};

struct OtaJob {
  enum Kind : uint8_t { BEGIN, DATA, FINISH } kind;
  uint8_t n;          // DATA 바이트 수
  uint32_t session;   // 받기마다 하나 올린다. 이 값이 live와 다르면 쓰기 태스크가 버린다
  uint32_t len;       // BEGIN: 이미지 길이
  uint8_t d[OTA_CHUNK];  // BEGIN: 기대 SHA-256(32바이트), DATA: 데이터
};

struct OtaResult {
  enum Kind : uint8_t { READY, FAIL, DONE } kind;
  uint8_t err;
  uint32_t session;
  uint32_t val;
};

static QueueHandle_t rxQ, jobQ, doneQ;
static OtaRx rx;
static OtaConfirm confirm;
static volatile uint32_t live = 0;  // 지금 받는 중인 받기 번호(0 = 없음). loop만 쓰고 쓰기 태스크가 읽는다
static uint32_t session = 0;
static bool finishing = false;      // END가 맞아 쓰기 태스크가 SHA 확인 · 부팅 칸 바꾸기를 하는 중
static uint32_t restartAt = 0;      // 0이 아니면 이 시각에 재시작

// ---------- 쓰기 태스크(코어 0) ----------

static void report(OtaResult::Kind k, uint32_t s, uint8_t err, uint32_t val) {
  OtaResult r{k, err, s, val};
  xQueueSend(doneQ, &r, portMAX_DELAY);  // loop가 매 틱 꺼내므로 오래 막히지 않는다
}

static void writerTask(void*) {
  static mbedtls_sha256_context sha;
  static uint8_t want[32];
  static uint32_t cur = 0;  // 쓰기 태스크가 맡은 받기 번호(0 = 없음)
  OtaJob j;
  for (;;) {
    const bool got = xQueueReceive(jobQ, &j, pdMS_TO_TICKS(100)) == pdTRUE;
    // loop가 중단했으면(live가 바뀜) 쓰던 칸을 버린다. 부팅 칸은 end()에서만 바뀌므로 그대로다
    if (cur && cur != live) {
      Update.abort();
      mbedtls_sha256_free(&sha);
      cur = 0;
    }
    if (!got || j.session != live) continue;
    if (j.kind == OtaJob::BEGIN) {
      if (cur) Update.abort(), mbedtls_sha256_free(&sha);
      cur = j.session;
      memcpy(want, j.d, sizeof(want));
      mbedtls_sha256_init(&sha);
      mbedtls_sha256_starts(&sha, 0);
      if (Update.begin(j.len, U_FLASH)) {
        report(OtaResult::READY, cur, 0, 0);
      } else {
        Serial.printf("OTA begin 실패: %s\n", Update.errorString());
        mbedtls_sha256_free(&sha);
        report(OtaResult::FAIL, cur, OTA_E_FLASH, 0);
        cur = 0;
      }
      continue;
    }
    if (j.session != cur) continue;  // 시작에 실패한 받기의 남은 조각
    if (j.kind == OtaJob::DATA) {
      mbedtls_sha256_update(&sha, j.d, j.n);
      if (Update.write(j.d, j.n) != j.n) {
        Serial.printf("OTA 쓰기 실패: %s\n", Update.errorString());
        Update.abort();
        mbedtls_sha256_free(&sha);
        report(OtaResult::FAIL, cur, OTA_E_FLASH, 0);
        cur = 0;
      }
      continue;
    }
    // FINISH: 받은 바이트의 SHA-256이 BEGIN의 값과 같을 때만 부팅 칸을 바꾼다
    uint8_t h[32];
    mbedtls_sha256_finish(&sha, h);
    mbedtls_sha256_free(&sha);
    const uint32_t s = cur;
    cur = 0;
    if (memcmp(h, want, sizeof(h)) != 0) {
      Update.abort();
      report(OtaResult::FAIL, s, OTA_E_HASH, 0);
      continue;
    }
    Preferences p;
    if (p.begin(NVS_NS)) {
      p.putUInt(NVS_SHA4, (uint32_t)h[0] | (uint32_t)h[1] << 8 | (uint32_t)h[2] << 16 | (uint32_t)h[3] << 24);
      p.end();
    }
    if (Update.end()) {
      report(OtaResult::DONE, s, 0, j.len);
    } else {
      Serial.printf("OTA 마무리 실패: %s\n", Update.errorString());
      report(OtaResult::FAIL, s, OTA_E_FLASH, 0);
    }
  }
}

// ---------- loop 쪽 ----------

void otaSetup() {
  rxQ = xQueueCreate(RX_DEPTH, sizeof(OtaPkt));
  jobQ = xQueueCreate(JOB_DEPTH, sizeof(OtaJob));
  doneQ = xQueueCreate(DONE_DEPTH, sizeof(OtaResult));
  // 코어 0, 우선순위 0(loop 1보다 낮다). 같은 우선순위의 IDLE0과 번갈아 돌아 IDLE0 워치독도 굶지 않는다
  xTaskCreatePinnedToCore(writerTask, "ota_wr", 6144, nullptr, tskIDLE_PRIORITY, nullptr, 0);
  esp_ota_img_states_t st;
  if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY) {
    confirm.start(0);  // 부팅(millis 0)부터 센다
    Serial.println("OTA: 새 펌웨어 확정 대기(60 s 안에 패드 배정을 받아야 함)");
  }
}

bool otaOnWrite(const uint8_t* d, size_t n) {
  if (n == 0 || d[0] < CMD_OTA_BEGIN || d[0] > CMD_OTA_ABORT) return false;
  if (!rxQ || n > sizeof(OtaPkt::d)) return true;  // 너무 큰 패킷은 버린다(받는 쪽에서 순서 어긋남으로 드러난다)
  OtaPkt p;
  p.n = (uint8_t)n;
  memcpy(p.d, d, n);
  xQueueSend(rxQ, &p, 0);  // 차면 버린다
  return true;
}

static void fail(uint8_t err) {
  live = 0;
  otaEvent(OTA_FAIL, err);
}

// OtaRx 행동 하나를 쓰기 태스크 · 패드로 넘긴다. data는 WRITE · PROGRESS의 조각
static void act(const OtaAct& a, const uint8_t* data, uint8_t n) {
  OtaJob j;
  j.session = session;
  switch (a.kind) {
    case OtaAct::WRITE:
    case OtaAct::PROGRESS:
      j.kind = OtaJob::DATA;
      j.n = n;
      memcpy(j.d, data, n);
      xQueueSend(jobQ, &j, 0);  // 자리는 꺼내기 전에 확인했다
      if (a.kind == OtaAct::PROGRESS) otaEvent(OTA_PROGRESS, a.val);
      break;
    case OtaAct::FINISH:
      j.kind = OtaJob::FINISH;
      j.len = a.val;
      xQueueSend(jobQ, &j, 0);
      finishing = true;
      break;
    case OtaAct::FAIL:
      fail(a.err);
      break;
    default:
      break;
  }
}

static void handle(const OtaPkt& p, uint32_t now, uint8_t battPct, bool external) {
  switch (p.d[0]) {
    case CMD_OTA_BEGIN: {
      uint32_t len;
      const uint8_t* sha;
      if (!cp_parse_ota_begin(p.d, p.n, &len, &sha)) return otaEvent(OTA_FAIL, OTA_E_SIZE);
      // 확정 전의 새 이미지에서 받으면 되돌아갈 칸(이전 펌웨어)을 덮는다. 마무리 · 재시작 중에도 받지 않는다
      if (confirm.holdsSleep() || finishing || restartAt) return otaEvent(OTA_FAIL, OTA_E_BUSY);
      const OtaAct a = rx.begin(len, battPct, external, now);
      if (a.kind != OtaAct::START) return fail(a.err);  // 받던 것이 있었으면 rx가 이미 버렸다
      OtaJob j;
      j.kind = OtaJob::BEGIN;
      if (++session == 0) ++session;  // 0은 '없음'이라 건너뛴다
      j.session = live = session;
      j.len = len;
      memcpy(j.d, sha, 32);
      xQueueSend(jobQ, &j, 0);
      return;
    }
    case CMD_OTA_DATA: {
      uint32_t off;
      const uint8_t* d;
      uint8_t dn;
      if (cp_parse_ota_data(p.d, p.n, &off, &d, &dn)) act(rx.data(off, d, dn, now), d, dn);
      return;
    }
    case CMD_OTA_END:
      return act(rx.end(now), nullptr, 0);
    case CMD_OTA_ABORT:
      return act(rx.abort(), nullptr, 0);
  }
}

void otaLoop(uint32_t now, bool linkUp, bool lowBatt, uint8_t battPct, bool external) {
  if (!rxQ) return;
  if (restartAt && (int32_t)(now - restartAt) >= 0) {
    Serial.println("OTA: 새 펌웨어로 재시작");
    esp_restart();  // 소프트웨어 리셋: GPIO6 전원 유지 hold(sleep.cpp initVariant)는 패닉 리셋과 같은 경로로 남아야 한다[하드웨어 확인]
  }
  if (confirm.expired(now)) {
    Serial.println("OTA: 60 s 안에 배정을 못 받음 → 이전 펌웨어로 되돌림");
    esp_ota_mark_app_invalid_rollback_and_reboot();
    // 돌아오면(USB로 올린 뒤 첫 OTA라 otadata에 이전 칸 기록이 없음: ESP_ERR_OTA_ROLLBACK_FAILED) 그냥 리셋한다. 절대 확정하지 않는다.
    // 부트로더가 확정 대기(PENDING_VERIFY)인 칸을 ABORTED로 바꾸고 ota_0 또는 다른 OTA 칸으로 넘어간다(ESP-IDF v5.5.5
    // bootloader_utility.c 399~417, 608~620). 여기서 확정하면 확인 못 한 새 이미지가 굳어 큐브가 망가질 수 있다
    Serial.println("OTA: 되돌리기 기록이 없어 리셋(부트로더가 이 이미지를 버린다)");
    esp_restart();
  }
  // 쓰기 태스크 결과. 지난 받기의 결과는 버린다
  OtaResult r;
  while (xQueueReceive(doneQ, &r, 0) == pdTRUE) {
    if (r.session != live) continue;
    if (r.kind == OtaResult::READY) {
      if (rx.active()) otaEvent(OTA_READY, 0);
    } else if (r.kind == OtaResult::FAIL) {
      rx.fail();
      finishing = false;
      fail(r.err);
    } else {
      finishing = false;
      live = 0;
      restartAt = now + RESTART_MS;
      if (!restartAt) restartAt = 1;
      otaEvent(OTA_DONE, r.val);
    }
  }
  // 받은 명령: 쓰기 태스크 큐에 자리가 있을 때만 꺼낸다(명령 하나가 일거리 하나 이하)
  OtaPkt p;
  while (uxQueueSpacesAvailable(jobQ) > 0 && xQueueReceive(rxQ, &p, 0) == pdTRUE) handle(p, now, battPct, external);
  act(rx.tick(now, linkUp, lowBatt), nullptr, 0);
}

void otaOnAssign() {
  if (!confirm.assigned()) return;
  if (esp_ota_mark_app_valid_cancel_rollback() != ESP_OK) {
    Serial.println("OTA: 확정 실패");
    return;
  }
  Preferences p;
  uint32_t sha4 = 0;
  if (p.begin(NVS_NS, true)) {
    sha4 = p.getUInt(NVS_SHA4, 0);
    p.end();
  }
  Serial.printf("OTA: 새 펌웨어 확정(SHA 앞 4바이트 %08lX)\n", (unsigned long)sha4);
  otaEvent(OTA_CONFIRMED, sha4);
}

bool otaHoldSleep() { return rx.active() || finishing || restartAt || confirm.holdsSleep(); }

uint8_t otaBar() {
  if (finishing || restartAt) return 8;
  if (!rx.active()) return 0;
  const uint8_t b = ota_bar(rx.got(), rx.len());
  return b ? b : 1;
}
