// BLE 연결 시험, 큐브 쪽(ESP32-S3-Matrix, 주변). 짝: hardware/work/pad/firmware/ble_link_pad
// 규격 01-BLE 1절 값으로 광고한다(서비스 UUID만, 50 ms, +9 dBm). 연결되면 50 ms마다 u32 순번을 Notify로 보내 패드가 빠짐을 센다.
// 시험 전용: 본 펌웨어는 Arduino BLE 클래스 대신 NimBLE C API를 쓴다(02-펌웨어/01-구조-빌드 금지 표). 시험 특성 UUID는 규격 밖이다.
// 8×8 첫 칸: 파랑 = 광고 중, 초록 = 연결됨. 시리얼 115200.
// 컴파일: arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc hardware/work/cube/firmware/ble_link_cube
#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLE2902.h>
#include <Adafruit_NeoPixel.h>

const char *SERVICE_UUID = "92707afe-9ddd-4585-8e49-0b307dcd400e";  // 규격 서비스
const char *TEST_UUID = "85d6e161-9748-456d-aa57-2514a835ea05";     // 시험 특성(Notify), ble_link_pad와 같은 값
const uint8_t IR_GATE = 1, PWR_HOLD = 6, MATRIX_DATA = 14;           // 02-펌웨어/02-큐브 1절
const uint8_t LEVEL = 8;                                             // 8×8 밝기(0 ~ 255)
const uint16_t NOTIFY_MS = 50;                                       // 패드는 초당 20개를 기대한다

Adafruit_NeoPixel matrix(64, MATRIX_DATA, NEO_GRB + NEO_KHZ800);
BLECharacteristic *chr;
volatile bool connected = false;
uint32_t seq = 0;

// 큐브에 끼운 채 시험해도 IR LED는 끄고 전원은 유지한다
void initVariant() {
  pinMode(IR_GATE, OUTPUT);
  digitalWrite(IR_GATE, LOW);
  pinMode(PWR_HOLD, OUTPUT);
  digitalWrite(PWR_HOLD, HIGH);
}

class ServerCb : public BLEServerCallbacks {
  void onConnect(BLEServer *) override { connected = true; }
  void onDisconnect(BLEServer *) override { connected = false; }
};

void showState() {
  matrix.setPixelColor(0, connected ? matrix.Color(0, LEVEL, 0) : matrix.Color(0, 0, LEVEL));
  matrix.show();
}

void setup() {
  Serial.begin(115200);
  matrix.begin();
  BLEDevice::init("");                       // 이름 없음(규격: 광고에 이름 안 넣음)
  BLEDevice::setPower(ESP_PWR_LVL_P9);
  BLEServer *server = BLEDevice::createServer();
  server->setCallbacks(new ServerCb());
  BLEService *svc = server->createService(SERVICE_UUID);
  chr = svc->createCharacteristic(TEST_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  chr->addDescriptor(new BLE2902());
  svc->start();
  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(SERVICE_UUID);
  adv->setScanResponse(false);
  adv->setMinInterval(80);                   // 80 × 0.625 ms = 50 ms
  adv->setMaxInterval(80);
  BLEDevice::startAdvertising();
  showState();
  Serial.printf("# cube %s advertising\n", BLEDevice::getAddress().toString().c_str());
}

void loop() {
  static bool was = false;
  static uint32_t last = 0;
  if (connected != was) {
    was = connected;
    showState();
    Serial.println(connected ? "# connected" : "# disconnected, advertising again");
    if (!connected) {
      delay(100);                            // 스택이 끊김 처리를 마치게 둔다(라이브러리 예제와 같음)
      BLEDevice::startAdvertising();
    }
  }
  if (connected && millis() - last >= NOTIFY_MS) {
    last = millis();
    chr->setValue((uint8_t *)&seq, 4);
    chr->notify();
    seq++;
  }
  delay(1);
}
