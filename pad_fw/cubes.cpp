// 큐브 BLE 중앙. 연결 태스크: 빈 칸에 차례로 스캔 → 연결 → 구독 → CMD_ASSIGN. 쓰기 태스크: 칸마다 하나, 한 번에 하나(응답 있는 쓰기)
// 쓰기를 칸마다 나눈 것은 막 떠난 큐브에 쓰는 동안(감시 시간까지 응답을 기다림) 다른 칸의 ident가 밀리지 않게다
// 큐브의 받기 특성은 PROPERTY_WRITE만 있어 응답 없는 쓰기는 쓰지 않는다. 모두 코어 0이라 센서를 읽는 loop(코어 1)를 막지 않는다. 알림 콜백(NimBLE 호스트 태스크)은 사건 큐에만 넣는다
// 연결 상태(up·세대·MAC)는 칸 표가 기준이고 loop가 매번 읽어 C 줄을 맞춘다(사건으로 보내면 큐가 찰 때 잃는다)
// 받은 코어의 BLE 호출(쓰기·연결)은 부른 태스크의 알림 값으로 기다리므로, 그 태스크들에는 xTaskNotify를 쓰지 않는다
#include "cubes.h"

#include <Arduino.h>
#include <BLEDevice.h>
#include <esp_timer.h>

#include <atomic>

#include "link_setup.h"
#include "pic_tx.h"

#ifndef CONFIG_BT_NIMBLE_ENABLED
#error "패드 펌웨어는 NimBLE 코어(Arduino-ESP32 3.x, ESP32-S3)를 전제로 한다"
#endif
#if CONFIG_BT_NIMBLE_MAX_CONNECTIONS < 6
#warning "CONFIG_BT_NIMBLE_MAX_CONNECTIONS < 6: 큐브 칸 수를 라이브러리 연결 수로 줄인다(libbuild/로 재빌드한 라이브러리를 넣으면 6)"
constexpr uint8_t SLOTS = CONFIG_BT_NIMBLE_MAX_CONNECTIONS;
#else
constexpr uint8_t SLOTS = 6;
#endif

namespace {
constexpr uint32_t CONNECT_MS = 2000;                         // 기본 30 s를 쓰지 않는다(그동안 다른 큐브가 못 붙는다)
constexpr uint32_t SETUP_MS = 4000;                           // 서비스 탐색부터 첫 슬롯 배정까지
constexpr uint16_t ITVL = 24, LATENCY = 0, SUPERVISION = 200;  // 30 ms, latency 0, 감시 2 s
constexpr uint8_t CMD_MAX = 20;                                // 그림 패킷(BEGIN·DATA)이 가장 길다
constexpr UBaseType_t ACCEL_RESERVE = 16;                      // 사건 큐 빈자리가 이보다 적으면 가속도부터 버린다
// 응답 있는 쓰기는 하나가 GATT 절차 하나를 잡는다. 라이브러리 상한 CONFIG_BT_NIMBLE_GATT_MAX_PROCS(4)에서 연결 태스크 몫 하나를 남긴다
constexpr UBaseType_t WRITE_PERMITS = 3;
constexpr uint8_t WRITE_TRIES = 4;     // 처음 한 번 + 다시 3번(같은 세대일 때만)
constexpr uint32_t RETRY_MS = 30;      // 연결 간격 하나
constexpr uint8_t CLR_MAX = 4;         // 칸마다 기다리는 지우기 수(차면 받지 않고 바로 9)
constexpr uint8_t RES_MAX = 8;         // 결과 우편함: 세대가 바뀌면 전송 하나와 지우기 모두가 한꺼번에 9를 낸다
// 펌웨어 올리기: DATA 패킷(머리 5 + 조각 128)과 ATT 머리 3이 들어가야 한다. 기존 명령은 20바이트 이하라 MTU와 상관없다
constexpr uint16_t OTA_MTU = 247, OTA_MTU_MIN = 3 + 5 + OTA_CHUNK;
constexpr uint8_t OTA_QUEUE = 4;  // 칸마다 결과를 꺼내지 않은 OTA 명령 상한(스크립트는 처음엔 한 조각씩 기다린다)
// 올리기 중인 칸만 연결 간격을 7.5 ms로 줄인다(30 ms면 조각 하나에 약 95 ms). OTA 명령을 이만큼 못 쓰면 30 ms로 되돌린다
constexpr uint16_t OTA_ITVL = 6;
constexpr uint32_t OTA_ITVL_IDLE_MS = 15000;
constexpr uint32_t ITVL_RETRY_MS = 2000;  // 간격을 다시 청하는 최소 간격(앞 갱신 절차가 끝나기 전에 또 청하지 않게)

const BLEUUID SVC_UUID(CP_SERVICE_UUID), RX_UUID(CP_RX_UUID), TX_UUID(CP_TX_UUID);

class SlotCb;

struct Slot {
  BLEClient* client = nullptr;
  SlotCb* cb = nullptr;
  BLERemoteCharacteristic* rx = nullptr;  // mx로 지킨다: 다시 연결할 때 서비스 캐시를 지우므로
  SemaphoreHandle_t mx = nullptr;
  // up·gen·mac은 linkMux로 지킨다(loop가 막히지 않고 읽게). gen은 연결 태스크만 올린다
  volatile bool up = false;
  volatile uint16_t gen = 0;
  char mac[18] = "";
  QueueHandle_t hiQ = nullptr;     // 바로 쓸 명령(ASSIGN·ACK·UNLINK·IDENT)
  SemaphoreHandle_t wake = nullptr;  // 쓰기 태스크 깨우기(태스크 알림은 BLE 쓰기 기다림을 풀어 버린다)
  // LED·에러·task는 칸마다 마지막 값만 남긴다(pendMux로 지킨다)
  bool hasLed = false, hasErr = false, errOn = false, hasTask = false;
  uint8_t task = 0;
  CpLed led;
  MotionInput motionInput;  // linkMux. 콜백이 쓰고 센서 프레임마다 loop가 가져간다
  CpMotion motion;          // pendMux. 더 최근 관측으로 덮어쓸 수 있는 하위 우선순위 명령
  bool hasMotion = false;
  uint16_t motionGen = 0;
  uint32_t motionMs = 0;
  uint16_t pendGen = 0;
  // 그림 차례(pendMux로 지킨다): 지금 전송 하나와 받은 차례대로의 지우기. 패킷은 이 칸의 쓰기 태스크만 꺼내 순서가 지켜진다
  PicTx tx;
  uint16_t txGen = 0;
  bool lastPic = false;
  // 받은 지우기는 하나도 덮어쓰지 않는다(덮인 지우기는 결과 없이 사라졌다). first: 지금 전송보다 먼저 온 것
  struct { uint8_t scene; uint16_t gen; bool first; } clr[CLR_MAX];
  uint8_t clrHead = 0, clrCount = 0;
  // 패드가 직접 내는 그림 결과. 사건 큐는 loop의 세대 거름에 버려질 수 있어 따로 둔다(한 번에 여럿 쌓일 수 있어 작은 고리)
  struct { uint8_t scene, code; } res[RES_MAX];
  uint8_t resHead = 0, resCount = 0;
  volatile uint16_t mtu = 0;  // linkMux. 연결 태스크가 새 세대와 함께 쓴다
  QueueHandle_t otaQ = nullptr;  // 펌웨어 올리기 패킷. Cmd보다 커서 따로 둔다
  uint8_t otaOut = 0;            // 넣었지만 결과를 아직 꺼내지 않은 OTA 명령 수. loop만 읽고 쓴다
  // 연결 간격(linkMux). 쓰기 태스크 · 알림 콜백이 otaFast를 정하고, s.client를 쥔 연결 태스크가 적용해 itvl에 적는다
  bool otaFast = false;
  uint16_t otaGen = 0;
  uint32_t otaMs = 0;  // 이 칸에 마지막으로 OTA 명령을 쓴 시각
  uint16_t itvl = 0;   // 링크의 실제 간격(1.25 ms 단위, 아직 모르면 0). 연결 태스크가 읽어 적는다
  uint32_t itvlAskMs = 0;  // 마지막으로 간격을 청한 시각. 연결 태스크만 쓴다
};
Slot slots[SLOTS];

struct Cmd {
  uint8_t slot, n;
  uint16_t gen;
  uint8_t d[CMD_MAX];
  uint32_t txId;  // 그림 전송의 PicTx::id, 아니면 0
  bool clr;       // 그림 지우기: 못 쓰면 그 장면에 9를 낸다
  uint8_t clrScene;
  uint32_t observedMs = 0;
};

struct OtaCmd {
  uint16_t gen;
  uint8_t n;
  uint32_t off;  // 결과에 돌려줄 위치
  uint8_t d[5 + OTA_CHUNK];
};

QueueHandle_t evQ;
QueueHandle_t otaAckQ;  // 칸마다 otaOut ≤ OTA_QUEUE라 SLOTS × OTA_QUEUE면 넘치지 않는다
SemaphoreHandle_t writePermits;
uint8_t activeSlots = 0;  // 쓰기 태스크를 만든 칸 수(cubesBegin 뒤로는 바뀌지 않음)
portMUX_TYPE pendMux = portMUX_INITIALIZER_UNLOCKED, linkMux = portMUX_INITIALIZER_UNLOCKED;
std::atomic<uint32_t> evDropped{0}, cmdDropped{0}, paramFails{0};
esp_timer_handle_t cancelTimer;
SemaphoreHandle_t deadlineMx;
int64_t deadlineUs = 0;
ble_addr_t deadlinePeer = {};
// 연결 태스크가 한 번에 한 칸만 준비한다. 첫 ASSIGN의 응답보다 먼저 온 placed도 보관한다.
LinkSetup setup;
ScanBackoff scanBackoff;
std::atomic<bool> rescanRequested{false};

volatile bool found = false;  // 스캔 콜백(호스트 태스크)이 쓰고 연결 태스크가 스캔이 끝난 뒤 읽는다
BLEAddress foundAddr;
uint8_t foundType = 0;

void setDown(uint8_t i) {
  portENTER_CRITICAL(&linkMux);
  slots[i].up = false;
  setup.cancel(i + 1);
  portEXIT_CRITICAL(&linkMux);
}

class SlotCb : public BLEClientCallbacks {
 public:
  explicit SlotCb(uint8_t i) : i_(i) {}
  void onDisconnect(BLEClient*) override { setDown(i_); }  // 감시 2 s 뒤에도 여기로 온다

 private:
  uint8_t i_;
};

class ScanCb : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice d) override {
    if (found || !d.isAdvertisingService(SVC_UUID)) return;
    BLEAddress address = d.getAddress();
    if (scanBackoff.waiting(address.getNative(), d.getAddressType(), millis())) return;
    String a = address.toString();
    for (auto& s : slots)
      if (s.up && a == s.mac) return;  // 이미 붙은 큐브
    foundAddr = address;
    foundType = d.getAddressType();
    found = true;
    BLEDevice::getScan()->stop();
  }
};

// 이미 GAP 링크가 생겼으면 connect 취소만으로는 MTU·GATT 대기가 풀리지 않는다.
// 주소와 만료 시각을 함께 지켜 늦게 실행된 타이머가 다음 큐브를 끊지 않게 한다.
void cancelConnect(void*) {
  xSemaphoreTake(deadlineMx, portMAX_DELAY);
  if (deadlineUs && esp_timer_get_time() >= deadlineUs) {
    ble_gap_conn_cancel();
    ble_gap_conn_desc desc;
    if (ble_gap_conn_find_by_addr(&deadlinePeer, &desc) == 0)
      ble_gap_terminate(desc.conn_handle, BLE_ERR_REM_USER_CONN_TERM);
    deadlineUs = 0;
  }
  xSemaphoreGive(deadlineMx);
}

bool startDeadline(uint32_t ms) {
  xSemaphoreTake(deadlineMx, portMAX_DELAY);
  deadlinePeer.type = foundType;
  memcpy(deadlinePeer.val, foundAddr.getNative(), sizeof deadlinePeer.val);
  deadlineUs = esp_timer_get_time() + ms * 1000LL;
  const bool armed = esp_timer_start_once(cancelTimer, ms * 1000ULL) == ESP_OK;
  if (!armed) deadlineUs = 0;
  xSemaphoreGive(deadlineMx);
  return armed;
}

bool finishDeadline() {
  xSemaphoreTake(deadlineMx, portMAX_DELAY);
  esp_timer_stop(cancelTimer);
  const bool inTime = deadlineUs != 0 && esp_timer_get_time() < deadlineUs;
  deadlineUs = 0;
  xSemaphoreGive(deadlineMx);
  return inTime;
}

void newClient(uint8_t i) {
  slots[i].client = BLEDevice::createClient();  // 칸마다 하나를 만들어 다시 쓴다
  if (slots[i].client) slots[i].client->setClientCallbacks(slots[i].cb);
}

bool gapLinked(Slot& s) {
  ble_gap_conn_desc d;
  return ble_gap_conn_find(s.client->getConnId(), &d) == 0;
}

bool linkAlive(Slot& s) { return s.client->isConnected() && gapLinked(s); }

// 연결은 됐지만 쓸 수 없는 칸을 정리한다
void dropLink(uint8_t i) {
  Slot& s = slots[i];
  xSemaphoreTake(s.mx, portMAX_DELAY);
  s.rx = nullptr;
  xSemaphoreGive(s.mx);
  setDown(i);
  if (!s.client->isConnected()) return;  // 끊김 콜백까지 왔다: 클라이언트를 그대로 다시 쓴다
  if (gapLinked(s)) {
    s.client->disconnect();
  } else {  // 받은 코어는 연결 확정(MTU 교환) 전에 끊기면 콜백 없이 isConnected()가 true로 남는다: 새로 만든다
    delete s.client;
    newClient(i);
  }
}

void enqueueEvent(const CubeEv& e) {
  if (e.d[0] == EV_ACCEL && uxQueueSpacesAvailable(evQ) < ACCEL_RESERVE) {
    evDropped++;
    return;
  }
  if (xQueueSend(evQ, &e, 0) != pdTRUE) evDropped++;
}

bool connectSlot(uint8_t i) {
  Slot& s = slots[i];
  xSemaphoreTake(s.mx, portMAX_DELAY);
  s.rx = nullptr;  // 진행 중인 쓰기가 끝난 뒤에 지운다
  xSemaphoreGive(s.mx);
  if (!startDeadline(CONNECT_MS)) return false;
  bool ok = s.client->connect(foundAddr, foundType, CONNECT_MS);
  const bool inTime = finishDeadline();
  if (!ok) return false;
  if (!inTime) {
    dropLink(i);
    return false;
  }
  if (!startDeadline(SETUP_MS)) {
    dropLink(i);
    return false;
  }
  s.itvlAskMs = millis();
  if (!s.client->updateConnParams(ITVL, ITVL, LATENCY, SUPERVISION)) paramFails++;
  s.client->getServices();  // 지난 연결의 서비스 캐시를 버리고 다시 찾는다
  BLERemoteService* svc = s.client->getService(SVC_UUID);
  BLERemoteCharacteristic* rx = svc ? svc->getCharacteristic(RX_UUID) : nullptr;
  BLERemoteCharacteristic* tx = svc ? svc->getCharacteristic(TX_UUID) : nullptr;
  if (!rx || !tx) {
    finishDeadline();
    dropLink(i);
    return false;
  }
  xSemaphoreTake(s.mx, portMAX_DELAY);
  s.rx = rx;
  xSemaphoreGive(s.mx);
  char mac[18];
  strlcpy(mac, foundAddr.toString().c_str(), sizeof mac);
  const uint16_t gen = s.gen + 1;
  const uint16_t mtu = s.client->getMTU();  // 연결 때 교환한 값
  portENTER_CRITICAL(&linkMux);  // 구독(알림) 전에 새 세대로 올려 둔다
  s.gen = gen;
  s.mtu = mtu;
  s.motionInput = {};
  s.itvl = 0;  // 실제 값은 applyItvl이 링크에서 읽는다
  memcpy(s.mac, mac, sizeof mac);
  setup.begin(i + 1, gen);
  portEXIT_CRITICAL(&linkMux);
  if (!linkAlive(s)) {  // 위 사이에 끊겼으면 콜백이 up을 내리기 전이었을 수 있다
    finishDeadline();
    dropLink(i);
    return false;
  }
  bool sub = tx->subscribe(true, [i, gen](BLERemoteCharacteristic*, uint8_t* d, size_t n, bool) {
    Slot& s = slots[i];
    if (n < 3 || n > sizeof(CubeEv::d)) return;
    const uint32_t received = millis();
    CubeEv e = {};
    e.slot = i + 1;
    e.n = n;
    memcpy(e.d, d, n);
    e.gen = gen;
    e.ms = received;
    portENTER_CRITICAL(&linkMux);
    const bool preparing = setup.preparing(i + 1, gen);
    if ((!s.up && !preparing) || s.gen != gen) {
      portEXIT_CRITICAL(&linkMux);
      return;
    }
    if (d[0] == EV_ACCEL && n == 7) {
      s.motionInput.accel = true;
      s.motionInput.seq = d[1];
      s.motionInput.accelMs = received;
    } else if (d[0] == EV_PLACED || d[0] == EV_REMOVED || d[0] == EV_DOCK) {
      if (d[0] != EV_PLACED) s.motionInput.released = true;
      s.motionInput.contact = d[0];
      s.motionInput.contactMs = received;
      s.motionInput.accel = false;
    } else if (d[0] == EV_OTA && n == 8 && d[3] == OTA_FAIL) {
      s.otaFast = false;  // 큐브가 올리기를 그만뒀다(재시작 없음)
    }
    if (preparing) {
      if (!setup.hold(e)) evDropped++;
      portEXIT_CRITICAL(&linkMux);
      return;
    }
    portEXIT_CRITICAL(&linkMux);
    enqueueEvent(e);
  });
  uint8_t assign[2] = {CMD_ASSIGN, (uint8_t)(i + 1)};
  bool assigned = false;
  for (uint8_t t = 0; sub && !assigned && t < WRITE_TRIES; t++) {
    if (t) vTaskDelay(pdMS_TO_TICKS(RETRY_MS));
    if (!linkAlive(s)) break;
    assigned = rx->writeValue(assign, sizeof assign, true);  // 연결 태스크에 남겨 둔 GATT 절차 하나
  }
  if (!finishDeadline() || !assigned) {
    dropLink(i);
    return false;
  }
  portENTER_CRITICAL(&linkMux);
  const bool ready = setup.publish(i + 1, gen, enqueueEvent);
  s.up = ready;
  portEXIT_CRITICAL(&linkMux);
  return ready;
}

int freeSlot() {
  int available = -1;
  for (uint8_t i = 0; i < activeSlots; i++) {
    Slot& s = slots[i];
    if (!s.client) newClient(i);  // 만들기가 실패했던 칸은 다시 해 본다
    if (!s.client || s.up) continue;
    const uint16_t handle = s.client->getConnId();
    if (handle != BLE_HS_CONN_HANDLE_NONE) {
      // MTU 교환 실패나 종료 요청 실패로 남은 링크도 정리한다.
      // 끊김 콜백이 핸들을 지운 뒤에만 이 칸을 다시 쓴다.
      ble_gap_terminate(handle, BLE_ERR_REM_USER_CONN_TERM);
    } else if (!s.client->isConnected() && available < 0) {
      available = i;
    }
  }
  return available;
}

// 칸마다 링크의 실제 간격을 읽고 바라는 값과 다르면 청한다. s.client는 이 태스크만 만지므로 여기서 한다
// 큐브가 거절하거나 청하기가 실패하면 ITVL_RETRY_MS 뒤에 다시 청한다
void applyItvl() {
  for (uint8_t i = 0; i < activeSlots; i++) {
    Slot& s = slots[i];
    if (!s.client) continue;
    ble_gap_conn_desc d;
    const uint16_t itvl = ble_gap_conn_find(s.client->getConnId(), &d) == 0 ? d.conn_itvl : 0;
    const uint32_t now = millis();
    portENTER_CRITICAL(&linkMux);
    // 부호 있게 비교한다: 그사이 쓰기 태스크(우선순위가 높다)가 otaMs를 now보다 뒤로 적을 수 있다
    if (s.otaFast && (s.otaGen != s.gen || (int32_t)(now - s.otaMs) >= (int32_t)OTA_ITVL_IDLE_MS))
      s.otaFast = false;  // 큐브가 바뀜 · 스크립트가 멈춤
    const uint16_t want = s.otaFast ? OTA_ITVL : ITVL;
    s.itvl = itvl;
    const bool ask = s.up && itvl && itvl != want;
    portEXIT_CRITICAL(&linkMux);
    if (!ask || now - s.itvlAskMs < ITVL_RETRY_MS) continue;
    s.itvlAskMs = now;
    if (!s.client->updateConnParams(want, want, LATENCY, SUPERVISION)) paramFails++;
  }
}

void connectTask(void*) {
  BLEDevice::init("");
  BLEDevice::setMTU(OTA_MTU);  // 연결마다 이 값으로 MTU를 교환한다(실제 값은 큐브와의 협상 결과)
  BLEDevice::setPower(ESP_PWR_LVL_P9);
  for (uint8_t i = 0; i < activeSlots; i++) {
    slots[i].cb = new SlotCb(i);
    newClient(i);
  }
  BLEScan* scan = BLEDevice::getScan();
  scan->setAdvertisedDeviceCallbacks(new ScanCb());
  scan->setActiveScan(false);  // 서비스 UUID는 광고에 있다
  scan->setInterval(ScanBackoff::INTERVAL_MS);
  for (;;) {
    applyItvl();  // 스캔(1 s)·연결 사이마다라 늦어도 몇 초 안에 적용된다
    const bool requested = rescanRequested.exchange(false);
    int i = freeSlot();
    if (i >= 0) {
      scan->setWindow(scanBackoff.beginScan(requested));
      found = false;
      scan->start(1, false);  // 1 s씩 끊어 찾는다(결과 목록이 쌓이지 않게). 새 큐브를 보면 콜백이 멈춘다
      if (found && !connectSlot(i)) scanBackoff.failed(foundAddr.getNative(), foundType, millis());
    }
    vTaskDelay(pdMS_TO_TICKS(i >= 0 ? 10 : 200));
  }
}

// pendMux를 잡은 채로 부른다. 가득 차면 가장 오래된 결과를 버린다(loop가 매 바퀴 비우므로 일어나기 어렵다)
void postResult(Slot& s, uint8_t scene, uint8_t code) {
  if (s.resCount == RES_MAX) s.resHead = (s.resHead + 1) % RES_MAX, s.resCount--;
  s.res[(s.resHead + s.resCount) % RES_MAX] = {scene, code};
  s.resCount++;
}

// pendMux를 잡은 채로 부른다. 지우기 대기열의 맨 앞을 뺀다
void popClear(Slot& s) {
  s.clrHead = (s.clrHead + 1) % CLR_MAX;
  s.clrCount--;
}

// pendMux를 잡은 채로 부른다. 그림 차례에서 다음 패킷 하나를 만든다. 없으면 false
bool nextPic(Slot& s, Cmd* c) {
  if (s.tx.busy() && s.txGen != s.gen) {  // 다른 큐브가 붙었다: 남은 조각은 보내지 않는다
    s.tx.abort();
    postResult(s, s.tx.scene(), PIC_GONE);
  }
  while (s.clrCount && s.clr[s.clrHead].gen != s.gen) {  // 앞 큐브에 받은 지우기도 보내지 않고 9로 끝낸다
    postResult(s, s.clr[s.clrHead].scene, PIC_GONE);
    popClear(s);
  }
  if (s.clrCount && (s.clr[s.clrHead].first || !s.tx.busy())) {
    const uint8_t scene = s.clr[s.clrHead].scene;
    c->n = cp_pic_clear(c->d, scene);
    c->gen = s.clr[s.clrHead].gen;
    c->clr = true;
    c->clrScene = scene;
    popClear(s);
    return true;
  }
  if (!s.tx.busy()) return false;
  c->n = s.tx.next(c->d);
  c->gen = s.txGen;
  c->txId = s.tx.id();
  return c->n > 0;
}

// 바로 쓸 명령 다음에는 에러·LED와 그림 차례를 번갈아 하나씩(LED가 계속 바뀌어도 그림 조각이 밀리지 않게)
bool takePending(uint8_t i, Cmd* c) {
  Slot& s = slots[i];
  bool got = true;
  c->txId = 0;
  c->clr = false;
  portENTER_CRITICAL(&pendMux);
  const bool ledErr = s.hasErr || s.hasTask || s.hasLed;
  const bool pic = s.tx.busy() || s.clrCount;
  c->slot = i + 1;
  if (pic && !(ledErr && s.lastPic) && nextPic(s, c)) {
    s.lastPic = true;
  } else if (s.hasErr) {
    c->n = cp_error(c->d, s.errOn);
    s.hasErr = false;  // task는 같이 대기해도 그대로 둔다(다음 차례에 나간다)
    s.lastPic = false;
    c->gen = s.pendGen;
  } else if (s.hasTask) {
    c->n = cp_task(c->d, s.task);
    s.hasTask = false;
    s.lastPic = false;
    c->gen = s.pendGen;
  } else if (s.hasLed) {
    c->n = cp_led(c->d, s.led.r, s.led.g, s.led.b, s.led.blink, s.led.rows);
    s.hasLed = false;
    s.lastPic = false;
    c->gen = s.pendGen;
  } else if (s.hasMotion) {
    c->n = cp_motion(c->d, s.motion);
    c->gen = s.motionGen;
    c->observedMs = s.motionMs;
    s.hasMotion = false;
  } else {
    got = false;
  }
  portEXIT_CRITICAL(&pendMux);
  return got;
}

// 쓰기가 끝내 안 됐을 때: 그 전송이 지금 전송이면 끊고 9를 알린다(이미 END까지 나간 전송이어도 알린다)
void picFailed(uint8_t i, uint32_t id) {
  Slot& s = slots[i];
  portENTER_CRITICAL(&pendMux);
  if (s.tx.id() == id) {
    s.tx.abort();
    postResult(s, s.tx.scene(), PIC_GONE);
  }
  portEXIT_CRITICAL(&pendMux);
}

// 꺼낸 지우기를 끝내 못 썼을 때(큐브가 바뀜 · 쓰기 실패): 그 장면의 결과를 한 번 낸다
void clearFailed(uint8_t i, uint8_t scene) {
  portENTER_CRITICAL(&pendMux);
  postResult(slots[i], scene, PIC_GONE);
  portEXIT_CRITICAL(&pendMux);
}

// 옛 세대 명령은 버린다. 실패(GATT 절차 부족 등)는 같은 큐브가 붙어 있는 동안만 다시 하고, 끝내 못 쓰면 센다
void writeCmd(const Cmd& c) {
  Slot& s = slots[c.slot - 1];
  // 짧은 수명의 보정은 다른 칸이나 제어 쓰기를 기다리지 않는다.
  if (c.d[0] == CMD_PAD_MOTION) {
    if (xSemaphoreTake(s.mx, 0) != pdTRUE) return;
    if (s.up && s.gen == c.gen && s.rx && millis() - c.observedMs <= 100 && xSemaphoreTake(writePermits, 0) == pdTRUE) {
      s.rx->writeValue((uint8_t*)c.d, c.n, false);
      xSemaphoreGive(writePermits);
    }
    xSemaphoreGive(s.mx);
    return;
  }
  bool tried = false;
  for (uint8_t t = 0; t < WRITE_TRIES; t++) {
    if (t) vTaskDelay(pdMS_TO_TICKS(RETRY_MS));
    xSemaphoreTake(s.mx, portMAX_DELAY);
    const bool current = s.up && s.gen == c.gen && s.rx;
    bool ok = false;
    if (current) {
      xSemaphoreTake(writePermits, portMAX_DELAY);  // 떠난 큐브에 막힌 쓰기는 감시 시간까지 하나만 잡는다
      const uint32_t sent = millis();
      ok = s.rx->writeValue((uint8_t*)c.d, c.n, true);
      if (ok && c.d[0] == CMD_IDENT) {
        portENTER_CRITICAL(&linkMux);
        if (s.up && s.gen == c.gen) {
          s.motionInput.identMs = sent;
          s.motionInput.identDuration = 10U*c.d[1];
        }
        portEXIT_CRITICAL(&linkMux);
      }
      xSemaphoreGive(writePermits);
    }
    xSemaphoreGive(s.mx);
    if (ok) return;
    if (!current) break;
    tried = true;
  }
  if (c.txId) picFailed(c.slot - 1, c.txId);
  if (c.clr) clearFailed(c.slot - 1, c.clrScene);
  if (tried) cmdDropped++;
}

// OTA 패킷 하나를 쓴다. 옛 세대 · MTU 부족이면 쓰지 않고 실패. 실패는 writeCmd처럼 같은 큐브가 붙어 있는 동안만 다시 한다
bool writeOta(Slot& s, const OtaCmd& c) {
  for (uint8_t t = 0; t < WRITE_TRIES; t++) {
    if (t) vTaskDelay(pdMS_TO_TICKS(RETRY_MS));
    xSemaphoreTake(s.mx, portMAX_DELAY);
    const bool current = s.up && s.gen == c.gen && s.rx && s.mtu >= OTA_MTU_MIN;
    bool ok = false;
    if (current) {
      xSemaphoreTake(writePermits, portMAX_DELAY);
      ok = s.rx->writeValue((uint8_t*)c.d, c.n, true);
      xSemaphoreGive(writePermits);
    }
    xSemaphoreGive(s.mx);
    if (ok) return true;
    if (!current) return false;
  }
  cmdDropped++;
  return false;
}

// BEGIN을 쓰면 짧은 간격을 켜고, ABORT면(못 써도) 끈다. 쓴 명령마다 멈춤 시계를 새로 잰다
void otaWritten(Slot& s, const OtaCmd& c, bool ok) {
  const uint32_t now = millis();
  portENTER_CRITICAL(&linkMux);
  if (c.d[0] == CMD_OTA_BEGIN && ok) s.otaFast = true, s.otaGen = c.gen, s.otaMs = now;
  else if (c.gen == s.otaGen && c.d[0] == CMD_OTA_ABORT) s.otaFast = false;
  else if (c.gen == s.otaGen && ok) s.otaMs = now;
  portEXIT_CRITICAL(&linkMux);
}

void writeTask(void* arg) {
  const uint8_t i = (uint8_t)(uintptr_t)arg;
  Slot& s = slots[i];
  for (;;) {
    Cmd c;
    OtaCmd o;
    if (xQueueReceive(s.hiQ, &c, 0) == pdTRUE) {
      writeCmd(c);
      continue;
    }
    if (xQueueReceive(s.otaQ, &o, 0) == pdTRUE) {  // 바로 쓸 명령 다음, 에러 · LED · 그림보다 먼저
      const OtaAck a = {(uint8_t)(i + 1), o.off, writeOta(s, o)};
      otaWritten(s, o, a.ok);
      xQueueSend(otaAckQ, &a, 0);  // 자리는 cubesOtaSend가 보장한다
      continue;
    }
    if (takePending(i, &c)) {
      writeCmd(c);
      continue;
    }
    xSemaphoreTake(s.wake, pdMS_TO_TICKS(100));
  }
}

bool slotOk(uint8_t slot) { return slot >= 1 && slot <= activeSlots; }
}  // namespace

uint8_t cubesSlots() { return activeSlots; }

void cubesRequestScan() { rescanRequested.store(true); }

bool cubesBegin() {
  for (auto& s : slots) {
    s.mx = xSemaphoreCreateMutex();
    s.hiQ = xQueueCreate(8, sizeof(Cmd));
    s.otaQ = xQueueCreate(OTA_QUEUE, sizeof(OtaCmd));
    s.wake = xSemaphoreCreateBinary();
  }
  evQ = xQueueCreate(64, sizeof(CubeEv));
  otaAckQ = xQueueCreate(SLOTS * OTA_QUEUE, sizeof(OtaAck));
  esp_timer_create_args_t t = {};
  t.callback = cancelConnect;
  t.name = "cube_conn";
  deadlineMx = xSemaphoreCreateMutex();
  if (!deadlineMx || esp_timer_create(&t, &cancelTimer) != ESP_OK) return false;
  writePermits = xSemaphoreCreateCounting(WRITE_PERMITS, WRITE_PERMITS);
  uint8_t n = 0;  // 만들지 못한 쓰기 태스크가 있으면 그 앞 칸까지만 쓴다
  while (n < SLOTS && xTaskCreatePinnedToCore(writeTask, "cube_wr", 4096, (void*)(uintptr_t)n, 2, nullptr, 0) == pdPASS) n++;
  activeSlots = n;  // 연결 태스크가 읽기 전에 정한다
  if (xTaskCreatePinnedToCore(connectTask, "cube_conn", 8192, nullptr, 1, nullptr, 0) != pdPASS) activeSlots = 0;
  return activeSlots == SLOTS;
}

bool cubesLink(uint8_t slot, uint16_t* gen, char mac[18]) {
  if (!slotOk(slot)) return false;
  Slot& s = slots[slot - 1];
  portENTER_CRITICAL(&linkMux);
  const bool up = s.up;
  if (up) *gen = s.gen, memcpy(mac, s.mac, sizeof s.mac);
  portEXIT_CRITICAL(&linkMux);
  return up;
}

bool cubesPeek(CubeEv* e) { return xQueuePeek(evQ, e, 0) == pdTRUE; }

bool cubesPoll(CubeEv* e) { return xQueueReceive(evQ, e, 0) == pdTRUE; }

CubeStats cubesStats() { return {evDropped, cmdDropped, paramFails}; }

void cubesSend(uint8_t slot, uint16_t gen, const uint8_t* d, uint8_t n) {
  if (!slotOk(slot) || n > CMD_MAX) return;
  Cmd c = {slot, n, gen, {}, 0, false, 0};
  memcpy(c.d, d, n);
  Slot& s = slots[slot - 1];
  if (xQueueSend(s.hiQ, &c, 0) == pdTRUE) xSemaphoreGive(s.wake);
  else cmdDropped++;
}

bool cubesMotionInput(uint8_t slot, uint16_t& gen, MotionInput& input) {
  if (!slotOk(slot)) return false;
  Slot& s = slots[slot-1];
  portENTER_CRITICAL(&linkMux);
  const bool up = s.up;
  if (up) {  // ASSIGN 응답을 기다리는 동안 받은 놓임은 첫 연결 프레임에 넘긴다.
    input = s.motionInput;
    gen = s.gen;
    s.motionInput = {};
  }
  portEXIT_CRITICAL(&linkMux);
  return up;
}

void cubesSetMotion(uint8_t slot, uint16_t gen, const CpMotion* motion, uint32_t now) {
  if (!slotOk(slot)) return;
  Slot& s = slots[slot-1];
  portENTER_CRITICAL(&pendMux);
  s.hasMotion = motion != nullptr;
  if (motion) {
    s.motion = *motion;
    s.motionGen = gen;
    s.motionMs = now;
  }
  portEXIT_CRITICAL(&pendMux);
  if (motion) xSemaphoreGive(s.wake);
}

void cubesSetLed(uint8_t slot, uint16_t gen, const CpLed& led) {
  if (!slotOk(slot)) return;
  Slot& s = slots[slot - 1];
  portENTER_CRITICAL(&pendMux);
  if (s.pendGen != gen) s.hasLed = s.hasErr = s.hasTask = false, s.pendGen = gen;  // 다른 큐브에 남은 값은 버린다
  s.led = led;
  s.hasLed = true;
  portEXIT_CRITICAL(&pendMux);
  xSemaphoreGive(s.wake);
}

void cubesSetError(uint8_t slot, uint16_t gen, bool on) {
  if (!slotOk(slot)) return;
  Slot& s = slots[slot - 1];
  portENTER_CRITICAL(&pendMux);
  if (s.pendGen != gen) s.hasLed = s.hasErr = s.hasTask = false, s.pendGen = gen;
  s.errOn = on;
  s.hasErr = true;
  portEXIT_CRITICAL(&pendMux);
  xSemaphoreGive(s.wake);
}

void cubesSetTask(uint8_t slot, uint16_t gen, uint8_t state) {
  if (!slotOk(slot)) return;
  Slot& s = slots[slot - 1];
  portENTER_CRITICAL(&pendMux);
  if (s.pendGen != gen) s.hasLed = s.hasErr = s.hasTask = false, s.pendGen = gen;
  s.task = state;
  s.hasTask = true;
  portEXIT_CRITICAL(&pendMux);
  xSemaphoreGive(s.wake);
}

void cubesSendPic(uint8_t slot, uint16_t gen, uint8_t scene, const uint8_t* d, uint16_t len, uint16_t crc) {
  if (!slotOk(slot)) return;
  Slot& s = slots[slot - 1];
  portENTER_CRITICAL(&pendMux);
  if (s.tx.busy()) {  // BEGIN 전이면 큐브가 모르는 전송이라 패드가 4를 낸다. 뒤면 큐브가 새 BEGIN에 알린다
    if (s.txGen != gen) postResult(s, s.tx.scene(), PIC_GONE);
    else if (!s.tx.begun()) postResult(s, s.tx.scene(), PIC_CUT);
  }
  s.tx.start(scene, d, len, crc);
  s.txGen = gen;
  for (uint8_t k = 0; k < s.clrCount; k++) s.clr[(s.clrHead + k) % CLR_MAX].first = true;  // 기다리던 지우기는 이 그림보다 먼저 온 것
  portEXIT_CRITICAL(&pendMux);
  xSemaphoreGive(s.wake);
}

void cubesClearPic(uint8_t slot, uint16_t gen, uint8_t scene) {
  if (!slotOk(slot)) return;
  Slot& s = slots[slot - 1];
  portENTER_CRITICAL(&pendMux);
  if (s.clrCount == CLR_MAX) {  // 대기열이 찼다: 받지 않았으니 보내던 전송은 그대로 두고 이 지우기만 9로 끝낸다
    postResult(s, scene, PIC_GONE);
  } else {
    if (s.tx.busy() && (scene == SCENE_ALL || scene == s.tx.scene())) {
      if (s.txGen != gen) postResult(s, s.tx.scene(), PIC_GONE);
      else if (!s.tx.begun()) postResult(s, s.tx.scene(), PIC_CUT);
      s.tx.abort();
    }
    s.clr[(s.clrHead + s.clrCount) % CLR_MAX] = {scene, gen, false};
    s.clrCount++;
  }
  portEXIT_CRITICAL(&pendMux);
  xSemaphoreGive(s.wake);
}

bool cubesPicResult(uint8_t* slot, uint8_t* scene, uint8_t* code) {
  bool got = false;
  for (uint8_t i = 0; i < activeSlots && !got; i++) {
    Slot& s = slots[i];
    portENTER_CRITICAL(&pendMux);
    if (s.resCount) {
      *slot = i + 1, *scene = s.res[s.resHead].scene, *code = s.res[s.resHead].code;
      s.resHead = (s.resHead + 1) % RES_MAX;
      s.resCount--;
      got = true;
    }
    portEXIT_CRITICAL(&pendMux);
  }
  return got;
}

uint16_t cubesMtu(uint8_t slot) {
  if (!slotOk(slot)) return 0;
  portENTER_CRITICAL(&linkMux);
  const uint16_t mtu = slots[slot - 1].mtu;
  portEXIT_CRITICAL(&linkMux);
  return mtu;
}

uint16_t cubesItvlMs(uint8_t slot) {
  if (!slotOk(slot)) return 0;
  Slot& s = slots[slot - 1];
  portENTER_CRITICAL(&linkMux);
  const uint16_t itvl = s.up ? s.itvl : 0;
  portEXIT_CRITICAL(&linkMux);
  return itvl * 5 / 4;
}

bool cubesOtaSend(uint8_t slot, uint16_t gen, const uint8_t* p, uint8_t n, uint32_t off) {
  if (!slotOk(slot) || n > sizeof(OtaCmd::d)) return false;
  Slot& s = slots[slot - 1];
  if (s.otaOut >= OTA_QUEUE) return false;
  OtaCmd c = {gen, n, off, {}};
  memcpy(c.d, p, n);
  if (xQueueSend(s.otaQ, &c, 0) != pdTRUE) return false;  // otaOut이 상한 아래면 자리가 있다
  s.otaOut++;
  xSemaphoreGive(s.wake);
  return true;
}

bool cubesOtaPoll(OtaAck* a) {
  if (xQueueReceive(otaAckQ, a, 0) != pdTRUE) return false;
  slots[a->slot - 1].otaOut--;
  return true;
}
