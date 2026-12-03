// BLE 연결 시험, 패드 쪽(ESP32-S3-Zero, 중앙). 짝: hardware/work/cube/firmware/ble_link_cube
// 규격 서비스 UUID로 광고하는 큐브를 수동 스캔으로 찾아 연결한다(01-BLE 1절: 개시 제한 2000 ms, MTU 256, 간격 30 ms, latency 0, supervision 2.0 s, +9 dBm).
// 큐브가 50 ms마다 보내는 순번으로 빠짐을 센다. 1 s마다 rssi, mtu, 1 s 동안 받은 수(기대 20), 빠진 수 누계를 찍는다. 끊기면 다시 찾는다.
// 시험 전용: 본 펌웨어는 Arduino BLE 클래스 대신 NimBLE C API를 쓴다(02-펌웨어/01-구조-빌드 금지 표).
// 컴파일: arduino-cli compile --fqbn esp32:esp32:waveshare_esp32_s3_zero:USBMode=hwcdc,CDCOnBoot=default,DebugLevel=none hardware/work/pad/firmware/ble_link_pad
#include <Arduino.h>
#include <BLEDevice.h>

static BLEUUID SERVICE_UUID("92707afe-9ddd-4585-8e49-0b307dcd400e");  // 규격 서비스
static BLEUUID TEST_UUID("85d6e161-9748-456d-aa57-2514a835ea05");     // 시험 특성, ble_link_cube와 같은 값
const uint8_t LED_EN = 17;                                             // 패드 LED 출력 허용. 이 시험에서는 LOW로 막아 둔다

BLEClient *client;
BLEAdvertisedDevice *volatile found = nullptr;   // 스캔 콜백(호스트 태스크)이 쓰고 loop가 읽는다
volatile bool linkDown = false;
volatile uint32_t rx = 0, lost = 0, lastSeq = 0;
volatile bool haveSeq = false;
uint32_t rxPrev = 0;

void initVariant() {
  pinMode(LED_EN, OUTPUT);
  digitalWrite(LED_EN, LOW);
}

class ScanCb : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice d) override {
    if (found || !d.isAdvertisingService(SERVICE_UUID)) return;
    found = new BLEAdvertisedDevice(d);
    BLEDevice::getScan()->stop();
  }
};

class ClientCb : public BLEClientCallbacks {
  void onConnect(BLEClient *) override {}
  void onDisconnect(BLEClient *) override { linkDown = true; }
};

void onNotify(BLERemoteCharacteristic *, uint8_t *p, size_t n, bool) {
  if (n != 4) return;
  uint32_t s;
  memcpy(&s, p, 4);
  if (haveSeq && s > lastSeq + 1) lost += s - lastSeq - 1;
  lastSeq = s;
  haveSeq = true;
  rx++;
}

void startScan() {
  BLEDevice::getScan()->start(0, nullptr, false);   // 무기한, 큐브를 찾으면 콜백이 멈춘다
}

void rescan() {
  linkDown = false;
  delete found;
  found = nullptr;
  startScan();
}

bool connectCube() {
  if (!client->connectTimeout(found, 2000)) return false;
  client->setMTU(256);
  client->updateConnParams(24, 24, 0, 200);   // 24 × 1.25 ms = 30 ms, supervision 200 × 10 ms = 2.0 s
  client->getServices();                      // 재연결 때 지난 연결의 서비스 캐시를 버리고 다시 탐색한다
  BLERemoteService *svc = client->getService(SERVICE_UUID);
  BLERemoteCharacteristic *chr = svc ? svc->getCharacteristic(TEST_UUID) : nullptr;
  if (!chr || !chr->canNotify()) {
    Serial.println("# test characteristic not found");
    client->disconnect();
    return false;
  }
  haveSeq = false;
  rx = lost = rxPrev = 0;
  chr->registerForNotify(onNotify);
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(1500);                                // USB 시리얼이 열릴 시간
  BLEDevice::init("");
  BLEDevice::setPower(ESP_PWR_LVL_P9);
  client = BLEDevice::createClient();
  client->setClientCallbacks(new ClientCb());
  BLEScan *scan = BLEDevice::getScan();
  scan->setAdvertisedDeviceCallbacks(new ScanCb());
  scan->setActiveScan(false);                 // 수동 스캔(큐브는 스캔 응답이 없다)
  scan->setInterval(61);                      // ms. 규격 itvl 0x0061 = 60.625 ms
  scan->setWindow(15);                        // ms. 규격 window 0x0018 = 15 ms
  Serial.printf("# pad %s scanning\n", BLEDevice::getAddress().toString().c_str());
  startScan();
}

void loop() {
  static uint32_t lastPrint = 0;
  if (found && !client->isConnected() && !linkDown) {
    uint32_t t0 = millis();
    Serial.printf("# found cube %s rssi %d\n", found->getAddress().toString().c_str(), found->getRSSI());
    if (connectCube()) {
      Serial.printf("# link up in %lu ms\n", (unsigned long)(millis() - t0));
    } else {
      Serial.println("# connect failed, scanning again");
      rescan();
    }
  }
  if (linkDown) {
    Serial.printf("# link down (lost total %lu), scanning again\n", (unsigned long)lost);
    rescan();
  }
  if (client->isConnected() && millis() - lastPrint >= 1000) {
    lastPrint = millis();
    uint32_t r = rx;
    Serial.printf("rssi %d dBm, mtu %u, rx %lu/s (expect 20), lost %lu\n",
                  client->getRssi(), client->getMTU(), (unsigned long)(r - rxPrev), (unsigned long)lost);
    rxPrev = r;
  }
  delay(10);
}
