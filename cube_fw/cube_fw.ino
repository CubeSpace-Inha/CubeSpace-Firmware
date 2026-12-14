// 큐브 펌웨어.
// 자이로 판정(두드림 · 셔틀 다이얼 · 영점 · 놓임)과 그 상수는 원래 그대로 두고, 놓임 · 적외선 · 잠듦 · 도크 · 저전압
// 판단은 CubeLogic(libraries/CubeSpaceProto/cube_logic.h, PC에서 시험)에 맡긴다. 이 스케치는 입력을 모아 넣고 출력대로 움직이는 얇은 층이다
// 두드림은 가속도의 위아래 충격으로, 돌림은 자이로를 중력 축(위아래) 방향으로 적분해서 본다
// 탭 엔진은 두 번째 두드림 뒤에도 조용한 구간을 확인하고서야 알려 줘 느려서, 두드림은 직접 판정한다
// 돌림은 모두 셔틀 다이얼이다: 놓은 방향을 0으로 두고, 돌려 둔 정도(제자리 · 조금 · 많이)가 바뀔 때마다 패드로 알린다
#include <BLE2902.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <Wire.h>
#include <esp_app_desc.h>

#include "cube_logic.h"
#include "cube_pad_protocol.h"
#include "dial.h"
#include "orientation.h"
#include "display.h"
#include "ota.h"
#include "eyes.h"
#include "face.h"
#include "pic_rx.h"
#include "pins.h"
#include "scene_store.h"
#include "sleep.h"
#include "air_taps.h"
#include "shake.h"
#include "taps.h"

// ============================================================
// ■ [입력 판정 · 두드림] 기준값
// ============================================================
// 위아래 충격이 이보다 크면 두드림(g)
constexpr float TAP_G = 0.7f;
// 충격이 이보다 작아져야 한 번이 끝난 것으로 본다(울림을 두 번으로 세지 않게)
constexpr float TAP_RELEASE_G = 0.3f;
// 두드림 사이 최소 간격. 이보다 가까운 충격은 같은 두드림의 울림이다
constexpr uint32_t TAP_GAP_MS = 80;
// 돌리는 중(세다 만 각도가 이보다 큼)의 충격은 두드림으로 세지 않는다
constexpr float TAP_TURN_DEG = 15.0f;
// ============================================================
// ■ [입력 판정 · 돌림] 기준값
// ============================================================
// 자이로 ±512 dps에서 1 dps = 64 LSB
constexpr float GYRO_LSB = 64.0f;
// 이보다 느린 회전은 손 떨림 · 영점 흔들림으로 보고 적분하지 않는다(dps). 두드림의 '돌리는 중' 판정에만 쓴다(다이얼은 dial.h)
constexpr float RATE_DEADBAND = 3.0f;
// ============================================================
// ■ [입력 판정 · 셔틀 다이얼] 앱 · 프리셋 · effort 넘기기, Yes/No 고르기
// ============================================================
// 놓은 방향에서 45도 넘게 돌려 두면 조금(PC가 1초마다 한 칸), 90도 넘게면 많이(0.5초마다 한 칸). 0으로 돌아오면 PC가 확정한다
// Yes/No는 넘기지 않고 돌려 둔 단계로 바로 고른다(PC가 정한다). 기준 각도 · 되돌림 · 가만함 판정은 dial.h(속도와 상관없이 각도로)
// 이만큼 멈춰 있으면 세다 만 각도를 버린다(다음 돌림이 처음부터 세지게)
constexpr uint32_t STILL_RESET_MS = 500;
// ============================================================
// ■ [센서 보정] 놓임 판정 기준값 · 자이로 영점 따라가기 · 돌림 방향 부호
// ============================================================
// PC에서 시험하려고 dial.h의 Turn으로 옮겼다(STILL_G · STILL_JUMP_G · STILL_SPIN_DPS · STILL_HOLD_MS · BIAS_SETTLE_MS · RIGHT_SIGN)

// ============================================================
// ■ [전역 상태] IMU · 이벤트 변수
// ============================================================
uint8_t imuAddr = 0;
// 배터리 부족 모서리 표시(face.h battMark: 30% 이하 주황, 10% 미만 빨강, 33%에서 꺼짐). 도크 위에서는 표시하지 않는다
uint8_t battMarkNow = 0;
bool bigError = false;  // 아주 큰 에러: 화면 테두리가 빨갛게 깜빡인다. 무슨 에러인지는 아직 정하지 않았다(error on|off 또는 패드 명령으로 켠다)
bool s1Down = false;        // CubeLogic이 30 ms로 확정한 S1 눌림. 자이로 영점 따라가기가 쓴다(pollTurn)
float gyroBias[3] = {0, 0, 0};
float gravity[3] = {0, 0, 1};
float angle = 0;      // 이번에 돌리는 중인 각도(오른쪽 +). 돌리는 중의 충격을 두드림으로 세지 않는 데만 쓴다
Dial dial;            // 셔틀 다이얼: 놓은 방향에서 돌려 둔 각도(오른쪽 +)와 단계
int8_t dialLevel = 0; // 셔틀 다이얼 단계 -2 ~ +2(dial.level()을 CubeIn · 표시로 넘긴다)
Turn turn(gyroBias, gravity, dial);  // 가만함 · 영점 따라가기 · 다이얼 판정(dial.h). turn.stillSince는 움직임 · 도크 잠 2 s가 쓴다
uint32_t lastMoveMs = 0;
// 이어진 두드림 횟수와 마지막 두드림 시각(taps.h). 다음 두드림을 DTAP_MS 동안 기다리고, 세 번 뒤 이어진 두드림은 버린다
TapCounter taps;
// 공중에서 흔드는 것(shake.h). 흔드는 동안의 충격이 두드림으로 세어지지 않게 shakeUntil까지 두드림을 받지 않는다
ShakeDetect shakeDetect;
uint32_t shakeUntil = 0;
// 공중에서 이어 두드린 단계(air_taps.h). 2단계부터 그림을 띄우고 배터리 그림은 띄우지 않는다
AirTaps airTaps;
// 두드림 판정이 세운 사건. 다음 1 ms 틱에 CubeIn으로 넘기고 지운다
bool tap1Pending = false, tap2Pending = false, tap3Pending = false;
// 센서 끊김 표시에는 마지막 샘플 시각과 정상 중력을 한 번 읽었는지만 필요하다.
uint32_t imuSampleMs = 0;
bool imuValid = false;
cube_eyes::TouchSequence touchSequence;
Face face;
uint32_t touchAtMs = 0;  // 두드림 칸에 센 마지막 두드림 시각(두드림 칸 장면의 시작)
uint32_t bootMs = 0;  // setup이 끝난 때. 켜짐(0.55 s) · 깸(0.72 s) 눈을 센다
constexpr uint32_t BATT_SHOW_MS = 3000;  // 도크 위 건드림의 배터리 그림(그 뒤 다시 잔다)
// 평소 눈에서 한 번 두드림의 배터리 그림. 그 사이 두드림 · 돌림 · 들기 · 놓기가 오면 바로 끝낸다(3 s에서 줄임)
constexpr uint32_t TAP_BATT_MS = 2000;
uint32_t battShowStart = 0;              // 그림을 보이기 시작한 때(올려 받은 배터리 그림의 움직임을 센다)
uint32_t battShowUntil = 0;              // 0이 아니면 이때까지 배터리 그림을 보인다
uint32_t battCutTapMs = 0;               // 그림을 끝낸 두드림 시각: 그 두드림이 한 번으로 확정돼도 그림을 다시 띄우지 않는다
uint8_t battShowPct = 255;
bool battShowDocked = false;             // 도크 위에서 띄운 그림: 그 사이 도크를 떠나면 지우고 깸 눈부터 켠다(battShowing)

// ============================================================
// ■ [판단 로직 입출력] CubeLogic
// ============================================================
CubeLogic logic;
CubeOrientation orientation;
CubeOut out;                 // 마지막 출력
bool appActivityPending = false;  // 표시가 바뀐 사건을 다음 1 ms 틱까지 보관한다
bool ackPending = false;     // CMD_ACK를 받음(다음 틱의 사건)
bool assignPending = false;  // CMD_ASSIGN을 받음(다음 틱의 사건)
bool battOnAssign = false;     // CMD_ASSIGN을 받음: 패드가 알림을 구독한 뒤라 배터리를 다시 보낸다(#32)
bool unlinked = false;       // CMD_UNLINK 뒤 다시 CMD_ACK가 올 때까지
uint8_t aiTask = 0;          // CMD_TASK 값(0 없음, 1 AI 작업 실행 중, 2 완료)
// DOCK_N을 믿지 않기로 한 판정(CubeOut.dockPinBad). 깊은 잠을 지나도 남게 RTC 메모리에 둔다(전원이 꺼지면 다시 믿는다)
RTC_DATA_ATTR bool rtcDockPinBad = false;
uint16_t vbatMv = 0;         // 배터리 핀 mV(0 = 아직 못 읽음). pollBattery가 100 ms마다 정한다
constexpr uint32_t DOCK_STILL_MS = 2000;  // 도크에서 올려놓는 충격이 가라앉은 뒤 움직임 알림을 켠다
constexpr uint32_t EVENT_SEND_MS = 300;   // 잠 · 끄기 직전 사건(EV_SLEEP · EV_LOWBATT)이 무선으로 나갈 시간
constexpr uint32_t SLEEP_RETRY_MS = 1000;
constexpr uint32_t IMU_MISSING_OFF_MS = 10000;  // 켤 때 IMU가 없으면 오류 눈을 이만큼 보이고 전원을 끈다
constexpr uint32_t ACCEL_MS = 40;

// BLE: 큐브는 서버(주변기기)다. 패드가 찾아와 연결하고 슬롯을 배정한다
BLECharacteristic* txChar = nullptr;
volatile bool bleConnected = false;
volatile uint8_t bleDroppedLink = 0;  // 마지막으로 끊긴 연결 번호. loop에서 처리한다
uint8_t dropDoneLink = 0;             // 끊김 처리를 마친 연결 번호: 끊김이 겹쳐도 앞 연결의 명령 뒤에 차례로 처리한다
bool bleStarted = false;
uint8_t mySlot = 0;                // 패드가 배정한 슬롯(1~4). 0이면 아직 없음
uint8_t evSeq = 0;

// ============================================================
// ■ [센서] QMI8658 IMU 통신 · 초기화
// ============================================================
bool imuWrite(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(imuAddr);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

bool imuRead(uint8_t addr, uint8_t reg, uint8_t* buf, uint8_t length) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(addr, length) != length) return false;
  for (uint8_t i = 0; i < length; i++) buf[i] = Wire.read();
  return true;
}

bool startImu() {
  Wire.begin(IMU_SDA, IMU_SCL, 400000);
  for (uint8_t addr : {0x6B, 0x6A}) {
    uint8_t id = 0;
    if (imuRead(addr, 0x00, &id, 1) && id == 0x05) imuAddr = addr;
  }
  if (!imuAddr) return false;
  uint8_t ctrl7 = 0;
  for (int attempt = 0; attempt < 3 && ctrl7 != 0x03; attempt++) {
    imuWrite(0x60, 0xB0);  // 소프트 리셋
    uint8_t done = 0;
    for (int i = 0; i < 50 && done != 0x80; i++) delay(2), imuRead(imuAddr, 0x4D, &done, 1);
    imuWrite(0x02, 0x40);  // CTRL1: 주소 자동 증가
    imuWrite(0x03, 0x24);  // CTRL2: 가속도 ±8 g · ODR 코드 4
    imuWrite(0x04, 0x54);  // CTRL3: 자이로 ±512 dps · ODR 코드 4(가속도와 함께 켜면 약 448 Hz)
    imuWrite(0x08, 0x03);  // CTRL7: 가속도 · 자이로 켜기
    delay(5);
    imuRead(imuAddr, 0x08, &ctrl7, 1);
  }
  Serial.printf("QMI8658 0x%02X %s\n", imuAddr, ctrl7 == 0x03 ? "ok" : "설정 실패");
  return true;
}

// 가속도(g) · 자이로(dps, 영점 빼기 전)를 한 번에 읽는다(0x35~0x40)
bool readImu(float a[3], float g[3]) {
  uint8_t b[12];
  if (!imuRead(imuAddr, 0x35, b, 12)) return false;
  for (int i = 0; i < 3; i++) {
    a[i] = (int16_t)(b[i * 2] | b[i * 2 + 1] << 8) / 4096.0f;
    g[i] = (int16_t)(b[6 + i * 2] | b[6 + i * 2 + 1] << 8) / GYRO_LSB;
  }
  return true;
}

// ============================================================
// ■ [센서 보정] 자이로 영점
// ============================================================
// 가만히 둔 채 0.6초 평균을 자이로 영점으로 삼는다
void calibrate() {
  Serial.println("영점 잡는 중: 큐브를 움직이지 마세요");
  float sum[3] = {0, 0, 0}, a[3], g[3];
  int n = 0;
  delay(100);  // 자이로가 켜진 직후 값이 자리 잡을 때까지
  for (int i = 0; i < 300; i++) {
    if (readImu(a, g)) {
      for (int k = 0; k < 3; k++) sum[k] += g[k];
      memcpy(gravity, a, sizeof(gravity));
      n++;
    }
    delay(2);
  }
  for (int k = 0; k < 3; k++) gyroBias[k] = n ? sum[k] / n : 0;
  angle = 0;
  Serial.printf("영점 %.2f %.2f %.2f dps\n", gyroBias[0], gyroBias[1], gyroBias[2]);
}

// ============================================================
// ■ [센서] 깊은 잠에서 움직임으로 깨우기(QMI8658 Wake on Motion)
// ============================================================
// 출처: QMI8658A Datasheet Rev A(QST Doc# 13-52-25) 12.5절 그림 25 WoM 절차, 표 22 CTRL1 · CTRL2 · CTRL8, 표 28 명령 0x08,
// 표 39 CAL1_L/H, 5.10.4절 CTRL9 주고받기, 표 24 STATUS1 bit2
// 측정 속도 · 문턱 · 켠 직후 무시할 샘플 수는 잠든 종류마다 다르다(wake.h womFor: 도크는 건드림, 유휴는 집어 듦)

// CTRL9 명령: 끝남(STATUSINT 0x2D bit7)을 기다렸다가 CTRL_CMD_ACK(0x00)로 닫는다
bool imuCommand(uint8_t cmd) {
  imuWrite(0x09, 0x80);  // CTRL8 bit7: 끝남 알림을 INT1 대신 STATUSINT bit7로(INT1은 쓰지 않는다)
  imuWrite(0x0A, cmd);
  uint8_t st = 0;
  for (int i = 0; i < 50 && !(st & 0x80); i++) delay(1), imuRead(imuAddr, 0x2D, &st, 1);
  imuWrite(0x0A, 0x00);
  return st & 0x80;
}

bool imuArmMotionWake(uint8_t kind) {
  if (!imuAddr) return false;
  const WomCfg w = womFor(kind);
  uint8_t st = 0;
  imuRead(imuAddr, 0x2F, &st, 1);                         // 알림마다 핀이 뒤집히므로(12.4절) 깬 뒤 남은 알림부터 읽어 지운다
  bool ok = imuWrite(0x08, 0x00);                         // CTRL7: 가속도 · 자이로 끔
  ok = ok && imuWrite(0x02, 0x40 | 0x10);                 // CTRL1: 주소 자동 증가 + INT2 출력 켬(bit4)
  ok = ok && imuWrite(0x03, w.ctrl2);                     // CTRL2: ±8 g · 저전력 128 Hz(도크) 또는 21 Hz(유휴)
  ok = ok && imuWrite(0x0B, w.thresholdMg);               // CAL1_L: 문턱(이어진 두 샘플의 차, mg)
  ok = ok && imuWrite(0x0C, 0x40 | w.blankSamples);       // CAL1_H[7:6] 01: INT2, 처음 값 LOW(움직이면 HIGH로 바뀜)
  const bool done = ok && imuCommand(0x08);               // CTRL_CMD_WRITE_WOM_SETTING
  ok = done && imuWrite(0x08, 0x01);                      // CTRL7: 가속도만 켬
  imuRead(imuAddr, 0x2F, &st, 1);                         // STATUS1을 읽어 지난 알림 래치를 지운다
  return ok;
}

// ============================================================
// ■ [입력 판정 · 돌림 + 놓임 자동 보정] 좌우 90도 돌림 · 셔틀 다이얼
// ============================================================
// 셔틀 다이얼 단계를 정한다. 패드로 보내는 것은 CubeLogic이 단계가 바뀔 때만 한다(EV_DIAL)
// 큐브가 반복 신호를 보내면 BLE 패킷이 하나만 빠져도 칸 수가 틀어지므로, 단계가 바뀔 때만 보낸다
void sendDial(int8_t level) {
  dialLevel = level;
  Serial.printf("DIAL %+d (%.0f도)\n", level, dial.angle());
}

// 자이로를 중력 축으로 투영해 위에서 본 회전 속도만 적분한다. 큐브가 어느 면으로 놓여도 같은 판정이 된다
void pollTurn() {
  static uint32_t lastUs = 0;
  uint32_t nowUs = micros();
  if (nowUs - lastUs < 2000) return;
  float dt = lastUs ? (nowUs - lastUs) / 1e6f : 0;
  lastUs = nowUs;
  float a[3], g[3];
  if (!readImu(a, g)) return;

  // 센 흔들림은 중력 방향을 못 믿는 구간이라 아래 turn.step이 건너뛰기 전에 본다
  const uint32_t shakeNow = millis();
  const float mag = sqrtf(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]);
  imuSampleMs = shakeNow;
  if (mag > 0.86f && mag < 1.14f) imuValid = true;
  const bool shook = shakeDetect.step(mag, shakeNow, !s1Down);
  if (shakeDetect.counted()) {
    if (shook) Serial.printf("SHAKE 봉우리 %.1fg 6/6 → 흔들기\n", mag);
    else Serial.printf("SHAKE 봉우리 %.1fg %u/6\n", mag, (unsigned)shakeDetect.count());
  }
  if (shook) {
    face.shake(shakeNow);
    taps.clear();
    shakeUntil = shakeNow + Face::SHAKE_MS;
  }

  // 가만함 · 돌림 속도 · 셔틀 다이얼 · 자이로 영점 따라가기(dial.h Turn). 떨어뜨리는 중 등 중력 방향을 모르면 건너뛴다
  const uint32_t now = millis();
  if (!turn.step(a, g, dt, now, s1Down)) return;
  const float len = turn.len, rate = turn.rate;
  orientation.turn(rate, dt);
  // eyes.h의 보드 기준과 동일하다. USB 쪽이 원래 그림의 위, 오른쪽 +X · 아래 -Y.
  orientation.imu(now, (a[0]-gravity[0])*1000, (gravity[1]-a[1])*1000, rate);
  const bool held = turn.held;
  checkTap(a, len, now);
  if (dial.level() != dialLevel) sendDial(dial.level());
  if (held) {
    angle = 0;
    return;
  }

  if (fabsf(rate) < RATE_DEADBAND) {
    if (angle != 0 && now - lastMoveMs > STILL_RESET_MS) angle = 0;
    return;
  }
  lastMoveMs = now;
  angle += rate * dt;  // 돌림 신호는 셔틀 다이얼(dial.h)이 정한다. 여기 각도는 두드림 판정에만 쓴다
}

// ============================================================
// ■ [입력 판정 · 두드림] 한 번 · 두 번 두드림
// ============================================================
// 위아래 충격으로 두드림을 센다. 세 번째가 오면 바로 3, 아니면 마지막 두드림에서 DTAP_MS 뒤 pollTapTimeout이 1 · 2를 알린다
void checkTap(const float a[3], float len, uint32_t now) {
  static bool inShock = false;
  static uint32_t lastTapMs = 0;
  float up = 0, dyn2 = 0;
  for (int k = 0; k < 3; k++) {
    float d = a[k] - gravity[k];
    up += d * gravity[k] / len;
    dyn2 += d * d;
  }
  if (now < shakeUntil) return;
  float hit = fabsf(up), side = sqrtf(fmaxf(dyn2 - up * up, 0));
  if (inShock) {
    if (hit < TAP_RELEASE_G) inShock = false;
    return;
  }
  if (hit < TAP_G || now - lastTapMs < TAP_GAP_MS) return;
  inShock = true;
  // 옆면을 친 것(옆 방향 충격이 더 큼) · 돌리는 중의 충격은 버린다
  if (side > hit || fabsf(angle) > TAP_TURN_DEG) {
    Serial.printf("두드림 무시: 위아래 %.2fg 옆 %.2fg%s\n", hit, side, fabsf(angle) > TAP_TURN_DEG ? " (돌리는 중)" : "");
    return;
  }
  lastTapMs = now;
  // 공중(S1 안 눌림)의 두드림은 단계를 세어 2 · 3 · 4번째에 그림을 보인다. 세 번 뒤 버려지는 두드림도 여기서는 센다
  uint8_t airLevel = 0;
  if (!s1Down && (airLevel = airTaps.hit(now)) >= 2) face.airTap(now, airLevel);
  const uint8_t tapN = taps.hit(now);
  if (airLevel >= 2 && taps.lastMs == now) battCutTapMs = now;  // 그림을 보인 두드림은 한 번으로 확정돼도 배터리 그림을 띄우지 않는다
  if (tapN == 3) {  // 세 번째는 더 기다릴 게 없어 바로 알린다
    Serial.printf("TRIPLE TAP (%.2fg)\n", hit);
    tap3Pending = true;
  }
}

// 마지막 두드림 뒤 DTAP_MS 안에 다음 두드림이 없으면 한 번 · 두 번으로 확정한다(한 번 = YES, 두 번 = NO · 모드)
void pollTapTimeout() {
  const uint8_t n = taps.timeout(millis());
  if (!n) return;
  Serial.println(n == 1 ? "SINGLE TAP" : "DOUBLE TAP");
  if (n == 1) tap1Pending = true;
  else tap2Pending = true;
  // 평소 눈에서 한 번 두드림은 배터리 그림(face.h tapShowsBatt). 두 번 · 세 번과 가르려고 확정된 때(0.6 s 뒤) 띄운다
  if (n == 1 && taps.lastMs != battCutTapMs && tapShowsBatt(out.showLinked, out.onPad, displayIconRows(), out.sleepAnim || out.sleepReq))
    showBatt(millis(), false);
}

// ============================================================
// ■ [시리얼 명령] 점검용 cal · zero · status · error
// ============================================================
const char* HELP = "명령: error <on|off> | status | cal | zero";

void printStatus() {
  Serial.printf("slot=%u ble=%d linked=%d s1=%d pad=%d ir=%d dial=%+d (%.0f도) vbat=%umV sleep=%u wake=%s x%lu dockpin=%s%s\n", mySlot,
                (int)bleConnected, out.showLinked, out.s1, out.onPad, out.ir, dialLevel, dial.angle(), vbatMv, out.sleepReq,
                wakeCauseName(), (unsigned long)wakeCount(), dockPinRaw() ? "LOW" : "HIGH", rtcDockPinBad ? "(안 믿음)" : "");
}

void pollSerial() {
  static String line;
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\n' && c != '\r') {
      if (line.length() < 64) line += c;
      continue;
    }
    line.trim();
    if (line == "cal") calibrate();
    else if (line == "zero") angle = 0, dial.reset(), dialLevel = 0, Serial.println("다이얼 기준 0");
    else if (line == "status") printStatus();
    else if (line.startsWith("error ")) { bigError = line.substring(6) == "on"; Serial.println(bigError ? "ERROR 표시 켬" : "ERROR 표시 끔"); }
    else if (line.length()) Serial.println(HELP);
    line = "";
  }
}

// ============================================================
// ■ [BLE] 패드와 통신 (큐브가 서버, 패드가 클라이언트)
// ============================================================
// 콜백은 BLE 작업에서 불리므로 받은 패킷은 큐에 넣어 두고 loop에서 처리한다
struct RxPkt {
  uint32_t receivedMs;
  uint8_t n;
  uint8_t link;  // 받은 BLE 연결 번호(onConnect마다 하나 올린다)
  uint8_t d[24];
};
RxPkt rxQ[16];
volatile uint8_t bleLink = 0;  // 지금 연결 번호(onConnect가 올린다). 그림 결과를 보낼 연결을 가린다
volatile uint8_t rxHead = 0, rxTail = 0;

class RxCb : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* c) override {
    String v = c->getValue();
    size_t n = v.length();
    if (otaOnWrite((const uint8_t*)v.c_str(), n)) return;  // 펌웨어 조각(최대 133바이트)은 크기 검사 전에 OTA 큐로
    uint8_t next = (rxHead + 1) % 16;
    if (n == 0 || n > sizeof(rxQ[0].d) || next == rxTail) return;  // 빈 패킷 · 너무 큼 · 큐가 가득 참
    rxQ[rxHead].receivedMs = millis();
    rxQ[rxHead].n = n;
    rxQ[rxHead].link = bleLink;
    memcpy(rxQ[rxHead].d, v.c_str(), n);
    rxHead = next;
  }
};

class SrvCb : public BLEServerCallbacks {
  void onConnect(BLEServer*) override { bleLink++, bleConnected = true; }
  void onDisconnect(BLEServer*) override {
    bleConnected = false;
    bleDroppedLink = bleLink;
    BLEDevice::startAdvertising();  // 끊기면 다시 광고해서 패드가 다시 찾을 수 있게 한다
  }
};

void bleSend(uint8_t* pkt, uint8_t n) {
  txChar->setValue(pkt, n);
  txChar->notify();
}

// 패드로 이벤트를 알린다. [종류][seq][slot]
void bleEvent(uint8_t type) {
  if (!txChar || !bleConnected) return;
  uint8_t pkt[3];
  bleSend(pkt, cp_event(pkt, type, ++evSeq, mySlot));
}

// ============================================================
// ■ [배터리] 패드로 주기적으로 알린다. 1분마다, 10% 미만이면 10초마다. 연결 직후 · 도크 변화 때는 바로 보낸다
// ============================================================
constexpr float VBAT_DIVIDER = 3.0f;  // R4 200k · R5 100k 분압(핀 전압 x 3)
constexpr float USB_V = 4.4f;         // 이보다 높으면 USB 5 V(도크에서는 배터리 핀이 셀 전압이라 DOCK_N 핀으로 본다)

bool dockPinRaw() { return digitalRead(DOCK_PIN) == LOW; }             // CubeLogic에 넣는 원값
bool dockPinLow() { return dockPinRaw() && !rtcDockPinBad; }           // 믿을 때만 도크로 본다(배터리 보고 · 켜기 · 깸 판단)
constexpr uint32_t BATT_NORMAL_MS = 60000;
constexpr uint32_t BATT_LOW_MS = 10000;
constexpr uint8_t BATT_LOW_PCT = 10;

float readVbat() {
  uint32_t sum = 0;
  for (int i = 0; i < 16; i++) sum += analogReadMilliVolts(VBAT_PIN);
  return sum / 16.0f / 1000.0f * VBAT_DIVIDER;
}

// 켜기 하한 판단용(V_BOOT_MIN "LED 소등 1 s 평균"): 바로 읽어 넉넉하면 그대로, 하한 아래면 1 s 평균으로 다시 본다
uint16_t vbatFloorMv() {
  const uint16_t mv = readVbat() * 1000;
  if (mv >= V_BOOT_MIN_MV) return mv;
  float sum = 0;
  for (int i = 0; i < 20; i++) sum += readVbat(), delay(50);
  return sum / 20 * 1000;
}

// 1셀 리튬 배터리(공칭 3.7 V, 완충 4.2 V)의 전압별 잔량표. 이 배터리로 실측한 값은 아니다
// 0%는 표에 3.00~3.20 V로 적혀 있어 높은 쪽(3.20 V)을 쓴다. 50%는 3.80~3.84 V의 가운데 값이다
uint8_t toPercent(float v) {
  const float VOLTS[] = {3.20f, 3.50f, 3.68f, 3.73f, 3.77f, 3.79f, 3.82f, 3.87f, 3.95f, 4.02f, 4.11f, 4.20f};
  const uint8_t PCTS[] = {0, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100};
  const int N = sizeof(VOLTS) / sizeof(VOLTS[0]);
  if (v <= VOLTS[0]) return 0;
  for (int i = 1; i < N; i++) {
    if (v < VOLTS[i]) return PCTS[i - 1] + (v - VOLTS[i - 1]) / (VOLTS[i] - VOLTS[i - 1]) * (PCTS[i] - PCTS[i - 1]);
  }
  return 100;
}

void sendBatt() {
  float v = readVbat();
  // 도크는 DOCK_N 핀(LOW), USB는 배터리 핀이 5 V(> USB_V)인 것으로 본다(분압은 Q2 뒤, 도크는 TP4056으로 충전)
  uint8_t state = dockPinLow() ? BATT_STATE_DOCK : v > USB_V ? BATT_STATE_USB : BATT_STATE_BATT;
  uint8_t pct = toPercent(v);
  uint16_t mv = (uint16_t)(v * 1000);
  Serial.printf("BATT %.2fV %u%% %s\n", v, pct, state == BATT_STATE_DOCK ? "dock" : state == BATT_STATE_USB ? "usb" : "batt");
  if (!txChar || !bleConnected) return;
  uint8_t pkt[7];
  bleSend(pkt, cp_batt(pkt, ++evSeq, mySlot, mv, pct, state));
}

// 빌드 해시(app_elf_sha256 앞 8바이트)를 패드로 알린다. PC가 큐브에 든 펌웨어를 알아보는 데 쓴다
void sendVersion() {
  if (!txChar || !bleConnected) return;
  uint8_t pkt[11];
  bleSend(pkt, cp_version(pkt, ++evSeq, mySlot, esp_app_get_description()->app_elf_sha256));
}

void pollBattery() {
  static uint32_t lastMs = 0;
  static bool wasConn = false;
  static int lastDock = -1;
  static uint8_t lastPct = 100;
  static uint32_t lastDockCheck = 0;
  static int dock = 0;
  if (millis() - lastDockCheck >= CubeLogic::BATT_SAMPLE_MS) {  // CubeLogic이 이 값으로 도크 · 저전압을 판단한다
    lastDockCheck = millis();
    float v = readVbat();
    vbatMv = (uint16_t)(v * 1000);
    dock = dockPinLow() || v > USB_V;
    const uint8_t was = battMarkNow;
    static BattSmooth markV;  // 순간 값으로 보면 문턱에서 표시가 깜빡인다(face.h)
    const float vm = markV.step(v);
    battMarkNow = dock ? 0 : battMark(toPercent(vm), battMarkNow);
    if (battMarkNow != was) {
      Serial.printf("배터리 부족 표시 %s\n", battMarkNow == 2 ? "빨강(10%% 미만)" : battMarkNow == 1 ? "주황(30%% 이하)" : "꺼짐");
    }
  }
  bool now = false;
  if (bleConnected && !wasConn) now = true;  // 연결 직후
  // 연결 직후의 보고는 패드가 서비스를 찾고 알림을 구독하기 전이라 사라질 수 있다(다음 보고는 60 s 뒤).
  // 패드는 구독한 뒤에 슬롯을 배정하므로 배정을 받으면 한 번 더 보낸다(#32)
  if (battOnAssign) {
    battOnAssign = false;
    now = true;
    sendVersion();  // 빌드 해시도 같은 까닭으로 배정을 받은 뒤 보낸다
  }
  if (dock != lastDock && lastDock != -1) now = true;  // 도크에 꽂거나 뺌
  wasConn = bleConnected;
  lastDock = dock;
  uint32_t period = lastPct < BATT_LOW_PCT ? BATT_LOW_MS : BATT_NORMAL_MS;
  if (now || millis() - lastMs >= period) {
    lastMs = millis();
    lastPct = toPercent(readVbat());
    sendBatt();
  }
}

// 펌웨어 올리기 진행을 패드로 알린다(ota.h)
void otaEvent(uint8_t stage, uint32_t val) {
  Serial.printf("OTA 단계 %u 값 %lu\n", stage, (unsigned long)val);
  if (!txChar || !bleConnected) return;
  uint8_t pkt[8];
  bleSend(pkt, cp_ota_ev(pkt, ++evSeq, mySlot, stage, val));
}

void bleBegin() {
  char name[16];
  snprintf(name, sizeof(name), "CUBE-%04X", (unsigned)(ESP.getEfuseMac() >> 32 & 0xFFFF));
  BLEDevice::init(name);
  BLEDevice::setMTU(247);  // 펌웨어 조각(133바이트)이 패킷 하나에 들어가게. 실제 값은 패드와의 협상 결과
  BLEServer* srv = BLEDevice::createServer();
  srv->setCallbacks(new SrvCb());
  BLEService* svc = srv->createService(CP_SERVICE_UUID);
  // 응답 없는 쓰기도 받는다: 패드가 막 떠난 큐브의 응답을 기다리느라 다른 칸까지 막지 않게 쓸 수 있도록(BLECharacteristic.h 168 · 187)
  BLECharacteristic* rx =
      svc->createCharacteristic(CP_RX_UUID, BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR);
  rx->setCallbacks(new RxCb());
  txChar = svc->createCharacteristic(CP_TX_UUID, BLECharacteristic::PROPERTY_NOTIFY);
#if defined(CONFIG_BLUEDROID_ENABLED)
  txChar->addDescriptor(new BLE2902());  // 알림을 켜는 설명자(NimBLE는 자동으로 만든다)
#endif
  svc->start();
  BLEAdvertising* adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(CP_SERVICE_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
  Serial.printf("BLE 광고 시작: %s\n", name);
}

// 그림 올리기: 받은 그림은 PicRx 버퍼에 있고 다음 feed · tick까지만 유효하다
PicRx picRx;
bool flashJobDone = false;   // 이번 loop에서 플래시 저장을 했다(loop마다 플래시 일은 하나)
bool clearAllActive = false;  // 모두 지우기 중: loop마다 파일 하나씩
uint8_t clearAllId = 0;
bool clearAllFailed = false;
uint8_t clearAllLink = 0;     // 모두 지우기를 받은 연결

// 결과는 요청을 받은 연결에만 보낸다: 그 사이 다른 패드가 붙었으면 버린다(남의 결과로 읽지 않게)
void sendPicResult(uint8_t scene, uint8_t code, uint8_t link) {
  if (!txChar || !bleConnected || link != bleLink) return;
  uint8_t pkt[8];
  bleSend(pkt, cp_pic_result(pkt, ++evSeq, mySlot, scene, code));
}

bool putScene(uint8_t scene, const uint8_t* d, uint16_t n) { return displaySetScene(scene, d, n, millis()); }

void finishPic(const PicDone& d) {
  uint8_t code = d.code;
  if (code == PIC_OK) {
    if (d.scene == SCENE_LIVE) {
      if (!displaySetScene(d.scene, d.data, d.len, millis())) code = PIC_BAD_FORMAT;
    } else {
      flashJobDone = true;
      // 저장이 끝나기 전에는 화면을 바꾸지 않아 실패해도 옛 그림이 그대로 남는다
      if (!sceneStoreSave(d.scene, d.data, d.len)) code = PIC_STORE_FAIL;
      else if (!displaySetScene(d.scene, d.data, d.len, millis())) code = PIC_BAD_FORMAT;
    }
  }
  if (code == PIC_OK) appActivityPending = true;
  sendPicResult(d.scene, code, d.link);
}

void startClear(uint8_t scene, uint8_t link) {
  if (scene == SCENE_ALL) {
    if (!sceneStoreMounted()) {
      flashJobDone = true;
      displayClearScene(SCENE_ALL);
      sendPicResult(scene, sceneStoreFormat() ? PIC_OK : PIC_STORE_FAIL, link);
      return;
    }
    clearAllActive = true;
    clearAllId = 0;
    clearAllFailed = false;
    clearAllLink = link;
  } else if (scene == SCENE_LIVE) {  // 지금 그림은 RAM · RTC에만 있다: 플래시와 상관없이 지운다
    if (displayClearScene(SCENE_LIVE)) appActivityPending = true;
    sendPicResult(scene, PIC_OK, link);
  } else if (pic_scene_index(scene) < 0) {
    sendPicResult(scene, PIC_BAD_FORMAT, link);
  } else {
    flashJobDone = true;  // 지우기도 메타데이터를 다시 써서 저장만큼 걸릴 수 있다
    if (!sceneStoreRemove(scene)) {
      sendPicResult(scene, PIC_STORE_FAIL, link);
    } else {
      displayClearScene(scene);
      sendPicResult(scene, PIC_OK, link);
    }
  }
}

// 모두 지우기의 한 걸음: 파일 하나를 지우고, 다 지웠으면 결과를 한 번 알린다
void stepClearAll() {
  if (!clearAllActive) return;
  while (++clearAllId < SCENE_ALL && pic_scene_index(clearAllId) < 0) {}
  if (clearAllId < SCENE_ALL) {
    if (sceneStoreRemove(clearAllId)) displayClearScene(clearAllId);
    else clearAllFailed = true;
    return;
  }
  clearAllActive = false;
  if (displayClearScene(SCENE_LIVE)) appActivityPending = true;
  sendPicResult(SCENE_ALL, clearAllFailed ? PIC_STORE_FAIL : PIC_OK, clearAllLink);
}

// 패드가 보낸 명령 하나를 처리한다. 0x03~0x05(앱 · 아이콘 · 작업)는 번호만 남아 무시한다
void handlePacket(const uint8_t* d, uint8_t n, uint8_t link) {
  switch (d[0]) {
    case CMD_ASSIGN:
      if (n < 2) return;
      mySlot = d[1];
      Serial.printf("SLOT %u\n", mySlot);
      if (out.s1 && out.onPad) bleEvent(EV_PLACED);  // 패드가 연결되기 전에 이미 놓여 있었다면 다시 알린다
      assignPending = true;  // 책상 5 s로 꺼 둔 적외선을 다시 켠다(PC가 늦게 켜짐)
      battOnAssign = true;
      otaOnAssign();  // 새 펌웨어 첫 부팅이면 여기서 확정한다
      break;
    case CMD_ACK:
      if (n < 3) return;
      mySlot = d[1];
      Serial.printf("ACK slot=%u cell=%u\n", d[1], d[2]);
      ackPending = true;
      unlinked = false;
      break;
    case CMD_UNLINK:
      Serial.println("UNLINK");
      unlinked = true;
      aiTask = 0;
      ackPending = false;  // 같은 묶음에서 ACK 뒤에 온 UNLINK가 이긴다(안 지우면 그 틱에 다시 인식돼 적외선을 계속 켠다)
      break;
    case CMD_PAD_MOTION: {
      CpMotion m;
      if (bleConnected && link == bleLink && cp_parse_motion(d, n, m)) orientation.correct(m, millis());
      break;
    }
    case CMD_TASK:
      if (n >= 2 && d[1] <= 2 && aiTask != d[1]) {
        aiTask = d[1];
        appActivityPending = true;
      }
      break;
    case CMD_ERROR:
      if (n < 2) return;
      if (bigError != (d[1] == 1)) appActivityPending = true;
      bigError = d[1] == 1;
      Serial.println(bigError ? "ERROR 표시 켬" : "ERROR 표시 끔");
      break;
    case CMD_BRIGHT:
      if (n < 2) return;
      if (displaySetBright(d[1])) Serial.printf("밝기 단계 %u\n", d[1]);
      break;
    case CMD_IDENT:
      if (n < 2) return;
      logic.identFor(millis(), d[1] * 10);
      break;
    case CMD_LED: {
      CpLed led;
      if (cp_parse_led(d, n, &led)) {
        if (displaySetLed(led) || led.blink) appActivityPending = true;
        displayClearScene(SCENE_LIVE);  // 올려 받은 지금 그림 대신 이 도안이 보인다
        face.led(millis(), led.blink);
      }
      break;
    }
    case CMD_PIC_BEGIN:
    case CMD_PIC_DATA:
    case CMD_PIC_END: {
      PicDone done[2];
      const uint8_t cnt = picRx.feed(d, n, millis(), link, done);
      for (uint8_t i = 0; i < cnt; i++) finishPic(done[i]);
      break;
    }
    case CMD_PIC_CLEAR:
      if (n >= 2) startClear(d[1], link);
      break;
  }
}

// 패드와 끊김: 슬롯을 지운다. 표시는 CubeLogic이 2 s 뒤 다시 붙는 중 눈으로 바꾼다. upTo: 이 연결 번호까지 끊김을 처리했다
void handleDrop(uint8_t upTo) {
  orientation.forgetMotion();
  dropDoneLink = upTo;
  mySlot = 0;
  aiTask = 0;
  bigError = false;  // 에러 표시는 PC가 다시 붙을 때 다시 보낸다. 남겨 두면 PC가 꺼져도 에러 눈이 끊김 표시를 가린다
  Serial.println("BLE 끊김");
}

void pollBle() {
  flashJobDone = false;
  // 플래시 일(저장 · 파일 지우기)은 loop마다 하나라 그 뒤 패킷은 큐에 남겨 다음 loop에 처리한다
  while (rxTail != rxHead && !flashJobDone && !clearAllActive) {
    const RxPkt p = rxQ[rxTail];
    // 끊김 처리는 끊긴 연결의 명령을 다 처리한 뒤, 다음 연결의 첫 패킷 앞에서 한다(이 연결이 붙기 전에 앞 연결은 끊겼다).
    // 연결 번호로 가려 끊김이 두 번 겹쳐도 앞 연결의 명령(CMD_ERROR 등)이 끊김 처리 뒤에 남지 않는다
    if ((int8_t)(uint8_t)(p.link - 1 - dropDoneLink) > 0) handleDrop(p.link - 1);
    rxTail = (rxTail + 1) % 16;
    if (p.d[0] != CMD_PAD_MOTION || millis() - p.receivedMs <= 180) handlePacket(p.d, p.n, p.link);
  }
  if (!flashJobDone) stepClearAll();
  // 끊긴 번호를 큐보다 먼저 읽는다: 그 연결의 패킷은 끊김 콜백보다 먼저 큐에 들어간다
  const uint8_t dropped = bleDroppedLink;
  if (rxTail == rxHead && (int8_t)(uint8_t)(dropped - dropDoneLink) > 0) handleDrop(dropped);
}

// ============================================================
// ■ [움직임] 가만히 있음 · 수평 가속도
// ============================================================
bool imuStillFor(uint32_t ms) { return millis() - turn.stillSince >= ms; }

// 패드 위에서 움직이는 동안 40 ms마다 큐브 기준 수평 가속도(mg)를 보낸다. PC가 빛점 이동과 맞춰 큐브 방향을 낸다
// 수평 두 축은 중력이 가장 크게 걸린 축을 뺀 나머지 둘을 번호 순서로 쓴다. 축과 8x8의 관계는 실물로 한 번 잰다 [실측 필요]
// 바닥 버튼(S1)이 눌린 동안만 보낸다: 떼진 뒤 2 s(onPad 유지)에 공중에서 돌리거나 흔든 것으로 PC가 방향을 바꾸지 않게
void pollAccel(uint32_t now) {
  static uint32_t lastMs = 0;
  if (!out.s1 || now - lastMs < ACCEL_MS || !txChar || !bleConnected) return;
  if (!orientation.sendAccel(imuStillFor(Turn::STILL_HOLD_MS), now)) return;
  lastMs = now;
  float a[3], g[3];
  if (!readImu(a, g)) return;
  int up = 0;
  for (int k = 1; k < 3; k++) if (fabsf(gravity[k]) > fabsf(gravity[up])) up = k;
  int16_t h[2];
  for (int k = 0, j = 0; k < 3; k++) if (k != up) h[j++] = (int16_t)lroundf((a[k] - gravity[k]) * 1000);
  uint8_t pkt[7];
  const uint8_t seq = ++evSeq;
  orientation.sent(seq, now);
  bleSend(pkt, cp_accel(pkt, seq, mySlot, h[0], h[1]));
}

// ============================================================
// ■ [1 ms 틱] 입력을 CubeLogic에 넣고 출력대로 GPIO1 · 사건 · 표시 · 잠을 처리한다
// ============================================================
void sendEvents() {
  for (uint8_t i = 0; i < out.nev; i++) {
    uint8_t ev = out.ev[i];
    Serial.printf("EV 0x%02X\n", ev);
    if (ev == EV_DIAL) {
      if (txChar && bleConnected) {
        uint8_t pkt[4];
        bleSend(pkt, cp_dial(pkt, ++evSeq, mySlot, out.dial));
      }
      continue;
    }
    bleEvent(ev);
  }
}

// 윗면: face.h가 앱 아이콘과 눈 가운데 고르고 display가 그린다. 원래 draw()처럼 33 ms마다
void drawNow(uint32_t now) {
  static uint32_t lastDraw = 0;
  FaceIn f;
  f.now = now;
  const bool woke = wokeFrom() != 0;
  f.booting = !woke && now - bootMs < Face::BOOT_MS;
  f.waking = woke && now - bootMs < Face::WAKE_MS;
  f.fault = !f.booting && imuFault(now - bootMs, imuValid, now - imuSampleMs);
  f.radio = bleConnected;
  f.recognised = out.showLinked;
  f.onPad = out.onPad;
  f.sleepAnim = out.sleepAnim;
  f.docked = out.docked;
  f.sleepReq = out.sleepReq != 0;  // 잠들 차례를 기다리는 동안(도크 2 s 가만히, 다시 시도)은 꺼 둔다
  f.error = bigError;
  f.iconRows = displayIconRows();
  f.dial = dialLevel;
  f.touches = touchSequence.count(now);
  f.touchAt = touchAtMs;
  f.batt = battMarkNow;
  f.task = aiTask;
  const FaceOut o = face.step(f);  // 끊김 · 인식된 순간을 놓치지 않게 매 틱 부른다
  if (now - lastDraw < 33) return;
  lastDraw = now;
  if (const uint8_t bar = otaBar()) displayOtaBar(bar);  // 펌웨어 받는 동안은 다른 그림 대신 진행 막대
  else displayFace(o, now);
}

// 배터리 그림을 보이기 시작한다(도크 위 3 s, 평소 2 s). docked: 도크 위에서 띄움
void showBatt(uint32_t now, bool docked) {
  battShowPct = toPercent(readVbat());  // 충전 중에는 충전 전류 때문에 배터리 핀이 조금 높게 읽힌다. 잰 %를 그대로 보인다
  battShowStart = now;
  battShowUntil = now + (docked ? BATT_SHOW_MS : TAP_BATT_MS);
  battShowDocked = docked;
}

// 배터리 그림: 보이는 동안 그림만 그리고 잠은 미룬다. 도크 위에서 띄웠는데 그 사이 들어 올려 도크가 풀리면(잠 요청 0) 깸 눈부터 평소처럼 켠다
bool battShowing(uint32_t now) {
  if (!battShowUntil) return false;
  if (battShowDocked && out.sleepReq == 0) battShowUntil = 0, bootMs = now;
  else if ((int32_t)(now - battShowUntil) >= 0) battShowUntil = 0;  // 끝: 도크 위면 잠 요청이라 화면은 꺼진다
  else displayBatt(battShowPct, now - battShowStart);
  return battShowUntil != 0;
}

void handleSleep(uint32_t now) {
  static uint32_t lowAt = 0, retryAt = 0, reqAt = 0;
  static SleepTries tries;
  if (out.sleepReq == 0) {
    reqAt = 0;
    tries.reset();
    return;
  }
  if (battShowUntil) return;  // 그림을 다 보인 뒤 도크 2 s 가만을 기다려 움직임 알림을 다시 켜고 잔다(아래)
  if (!reqAt) reqAt = now;  // 잠 요청이 선 틱(유휴 잠은 이 틱에 EV_SLEEP을 보냈다)
  if (out.sleepReq == 3) {  // EV_LOWBATT는 처음 이 값이 선 틱에 나갔다
    static bool offDone = false;  // 한 번만(USB로 켜져 있으면 꺼지지 않고 여기 남는다)
    if (!lowAt) lowAt = now;
    if (!offDone && now - lowAt >= EVENT_SEND_MS) powerOff("저전압"), offDone = true;
    return;
  }
  if ((tries.fails && (int32_t)(now - retryAt) < 0) || now - reqAt < EVENT_SEND_MS) return;
  // 도크: 올려놓는 충격이 가라앉은 뒤에 잔다. 그 사이 들어 올리면 CubeLogic이 500 ms 안에 취소한다(EV_DOCK 뒤 300 ms도 여기서 지나간다)
  if (out.sleepReq == SLEEP_DOCK && !imuStillFor(DOCK_STILL_MS)) return;
  // 못 잤으면 IMU를 곧바로 평소 설정으로 되돌린다(움직임 알림 모드에서는 두드림 · 다이얼 · 움직임을 못 본다). 다시 시도 때 또 켠다
  // 잇달아 5번 못 자면(알림 · 깨우기 핀 고장) 전원을 끈다: EV_SLEEP 뒤에는 취소가 없어 깨어 있는 채 어둡게 닳는다
  if (!sleepNow(out.sleepReq)) {
    retryAt = now + SLEEP_RETRY_MS, startImu();
    if (tries.failed()) powerOff("잠 5번 실패");
  }
}

void tick(uint32_t now) {
  // 펌웨어 받기: 배터리 %와 외부 전원(도크 · USB)은 sendBatt와 같은 규칙, 저전압은 CubeLogic의 끄기 요청
  otaLoop(now, bleConnected, out.sleepReq == 3, toPercent(vbatMv / 1000.0f), dockPinLow() || vbatMv > USB_V * 1000);
  CubeIn in;
  in.now = now;
  in.s1Raw = digitalRead(S1_PIN) == LOW;
  in.linkUp = bleConnected;
  in.ackSeen = ackPending;
  in.unlinked = unlinked;
  in.moving = !imuStillFor(Turn::STILL_HOLD_MS);
  // 느린 회전이나 부드러운 밀기는 도크용 정지 판정에 들 수도 있다.
  const bool imuActive = now - imuSampleMs <= IMU_SILENT_MS &&
                         (fabsf(turn.rate) >= Dial::REST_DPS || orientation.sliding(now));
  in.workActive = appActivityPending || imuActive || aiTask == 1 || picRx.receiving() || clearAllActive || flashJobDone;
  appActivityPending = false;
  in.vbatMv = vbatMv;
  in.dockPin = dockPinRaw();
  in.assignSeen = assignPending;
  in.tap1Raw = tap1Pending;
  in.tap2Raw = tap2Pending;
  in.tap3Raw = tap3Pending;
  in.dialLevel = dialLevel;
  in.otaHold = otaHoldSleep();
  ackPending = assignPending = tap1Pending = tap2Pending = tap3Pending = false;

  const bool wasS1 = out.s1;
  out = logic.step(in);
  orientation.contact(out.s1 && out.onPad, out.dockFacing);
  displayRotation(2, 2);  // 화면 방향 고정: 얼굴 · 아이콘 모두 180도. 큐브를 돌리거나 밀어도 따라 돌지 않는다
  rtcDockPinBad = out.dockPinBad;
  // 놓는 쿵 동안 · S1 확정 뗌에 세던 두드림을 버린다(CubeOut.tapClear). 원값은 보지 않는다: 세게 두드릴 때 1~5 ms 떨려 두 번이 사라지지 않게
  if (out.tapClear) taps.clear();
  s1Down = out.s1;
  // 놓였으면 공중 흔들기의 두드림 막기를 끝낸다: 바닥 두드림은 CubeLogic이 놓는 쿵 300 ms만 거른다
  if (out.s1 && !wasS1) airTaps.reset(), shakeUntil = 0;
  // 도크 위의 건드림은 공중 두드림이 아니다: 들어서 친 첫 두드림이 도크에서의 두드림에 이어 세어지지 않게
  if (out.docked || out.sleepReq == SLEEP_DOCK) airTaps.reset();
  // 놓기 그림은 놓임 사건(EV_PLACED)과 같은 틱에: 도크에서 0.5 s 안에 옮겨 놓으면 S1 확정 때는 아직 도크라 도크가 풀릴 때 나간다
  for (uint8_t i = 0; i < out.nev; i++)
    if (out.ev[i] == EV_PLACED) face.put(now);
  if (out.s1 != wasS1) dial.reset(), dialLevel = 0;  // 놓은 방향이 셔틀 다이얼의 0. 뗄 때의 0은 CubeLogic이 보낸다
  // 두드림 횟수 눈: 센 두드림마다(taps.lastMs가 바뀜). 내려놓는 쿵 · 세 번 뒤 버린 두드림은 세지 않는다
  static uint32_t seenTapMs = 0;
  bool tapped = false;
  if (taps.lastMs != seenTapMs) {
    seenTapMs = taps.lastMs;
    if (!out.tapMute) touchSequence.hit(taps.lastMs, TapCounter::DTAP_MS), touchAtMs = taps.lastMs, tapped = true;
  }
  // 한 번 두드림의 배터리 그림은 그 사이 두드림 · 돌림(다이얼) · 들기 · 놓기가 오면 바로 끝내고 그 동작의 화면으로 넘어간다.
  // 그림을 띄운 두드림은 0.6 s 전에 세어져 여기 걸리지 않는다
  if (battShowUntil && !battShowDocked && (tapped || out.s1 != wasS1 || dialLevel != 0)) {
    battShowUntil = 0;
    if (tapped) battCutTapMs = taps.lastMs;
  }

  static bool irOn = false;
  const bool ir = out.ir && out.sleepReq == 0;
  if (ir != irOn) irOn = ir, digitalWrite(IR_PIN, ir ? HIGH : LOW);

  PicDone picCut;
  if (picRx.tick(now, &picCut)) finishPic(picCut);
  sendEvents();
  pollAccel(now);
  // 도크 위에서 잠들기를 기다리는 동안 건드리면 배터리 그림(wake.h DockTouch). 잠든 뒤의 건드림은 깨면서 setup이 띄운다
  static DockTouch dockTouch;
  if (dockTouch.step(out.sleepReq == SLEEP_DOCK && !battShowUntil, in.moving)) showBatt(now, true);
  if (!battShowing(now)) drawNow(now);
  handleSleep(now);
  // 도크 위에서 깨 곧 다시 잘 때는 무선을 켜지 않는다. 틱 끝에서 켜 IMU 값이 끊긴 것처럼 그려지지 않게 한다
  if (!bleStarted && out.sleepReq == 0) bleBegin(), bleStarted = true;
}

// ============================================================
// ■ [시작 · 메인 루프] 초기화 · loop. 전원 유지(GPIO6)는 sleep.cpp의 initVariant가 setup보다 먼저 한다
// ============================================================
void setup() {
  pinMode(S1_PIN, INPUT_PULLUP);
  pinMode(BTN_PIN, INPUT_PULLUP);  // SW2: D5 거쳐 버튼, LOW = 눌림
  // 안쪽 풀업도 켠다: R15(외부 풀업)가 빠졌거나 안 붙은 큐브에서 핀이 떠 LOW로 읽히면 손에 든 것을 도크로 본다. 도크 위에서는 Q4가 그대로 LOW로 당긴다
  pinMode(DOCK_PIN, INPUT_PULLUP);
  analogSetPinAttenuation(VBAT_PIN, ADC_11db);
  // 타이머 점검(wake.h TIMER_WAKE_S)으로 깼으면 화면 · IMU · 무선 전에 배터리만 보고 끄거나 곧바로 다시 잔다(돌아오면 켠다).
  // 그 밖의 켜짐 · 깸은 배터리로 하한 아래면 아무것도 보이지 않고 끈다(다 된 셀로 되풀이해 켜지지 않게)
  if (wokeByTimer()) timerWakeCheck();
  else if (bootTooLow(vbatFloorMv(), dockPinLow())) powerOff("켜기 하한 3.70 V 아래");
  Serial.begin(115200);
  // USB가 PC에 꽂혀 있는데 시리얼을 읽는 프로그램이 없으면 출력이 버퍼가 빌 때까지 loop를 붙잡아
  // S1 · 두드림 반응이 늦어진다. 기다리지 않고 버리게 한다
  Serial.setTxTimeoutMs(0);
  otaSetup();
  displayBegin();
  sceneStoreBegin();
  sceneStoreLoad(putScene);
  // 도크 잠에서 깼는데 아직 도크 위(DOCK_N LOW, S1 안 눌림)면 EV_DOCK · 잠드는 화면 · 무선 없이 다시 잔다. 건드려 깼으면(타이머가 아닌 깸:
  // IMU 움직임 · 도크 핀 흔들림) 그 전에 배터리 그림을 3 s 보인다. 도크를 떠났으면 CubeLogic이 500 ms 뒤 취소하고 평소처럼 켠다
  const bool voltDock = readVbat() * 1000 > CubeLogic::DOCK_MV;
  const bool stillDocked = (dockPinLow() && digitalRead(S1_PIN) == HIGH) || voltDock;
  const DockWake dw = dockWake(wokeFrom(), wokeByTimer(), stillDocked);
  logic.dockPinBad(rtcDockPinBad);
  if (dw != DockWake::Boot) logic.wokeDocked();
  if (dw == DockWake::ShowBatt) {
    showBatt(millis(), true);
    displayBatt(battShowPct, 0);  // IMU 켜기 · 영점(약 1 s) 동안에도 보이게 바로 그린다
  }
  if (dw != DockWake::Boot) Serial.printf("아직 도크 위: %s 다시 잠듦\n", dw == DockWake::ShowBatt ? "배터리 그림 3 s 뒤" : "곧바로");
  if (!startImu()) {
    // IMU 없이는 잠들지도 깨지도 못한다: 오류 눈을 10 s 보이고 전원을 끈다(GPIO6 hold로는 리셋해도 IMU 전원이 안 끊긴다)
    Serial.println("QMI8658을 찾지 못함(I2C 0x6A · 0x6B): 10 s 뒤 전원 끔");
    FaceOut o;
    o.state = cube_eyes::State::SensorError;
    for (uint32_t t = 0;; t += 50) {
      displayFace(o, t), delay(50);
      if (t == IMU_MISSING_OFF_MS) powerOff("IMU 없음");  // USB로 전원이 남으면 오류 눈을 계속 보인다
    }
  }
  calibrate();
  Serial.printf("CUBE ID %012llX\n", ESP.getEfuseMac());
  Serial.printf("RESET %s, WAKE %s, 깬 횟수 %lu, 타이머 점검 %lu, 잠든 종류 %u, GPIO5 %s, 배터리 핀 %.0f mV\n", resetReasonName(),
                wakeCauseName(), (unsigned long)wakeCount(), (unsigned long)timerChecks(), wokeFrom(),
                dockPinLow() ? "LOW(도크)" : "HIGH", readVbat() * 1000);
  Serial.println(HELP);
  bootMs = millis();
  // loop가 5 s 멈추면(sdkconfig CONFIG_ESP_TASK_WDT_TIMEOUT_S 5, 패닉 리셋) 다시 시작한다. loop의 가장 긴 막힘은 cal 영점 약 0.7 s
  enableLoopWDT();
}

// 새 펌웨어 첫 부팅은 시작할 때 바로 확정하지 않는다(esp32-hal-misc.c initArduino). 패드 배정을 받으면 otaOnAssign이 확정한다.
// 코어는 이 함수를 C(.c)에서 약한 심볼로 두므로 C 이름으로 정의해야 덮어쓴다
extern "C" bool verifyRollbackLater() { return true; }

// SW2 4 s: 화면 · 적외선을 끄고 아무것도 보내지 않고 전원을 끈다. 누르는 동안은 SW2가 전원 문을 열어 두어 뗄 때 꺼진다.
// USB로 전원이 남으면 뗀 뒤 1 s까지 아무것도 하지 않다가 평소대로 돌아간다(끄기를 되풀이하지 않고, loop를 막지 않아 워치독도 그대로).
// 깊은 잠에서 SW2로 깨우기는 넣지 않았다: S3 ext1은 핀마다 다른 깨움 값을 못 써(soc_caps.h에 EXT1_WAKEUP_MODE_PER_PIN 없음,
// esp_sleep.h 377~380) IMU(HIGH)와 SW2(LOW)를 같이 걸 수 없고, ext0은 DOCK_N이 쓴다. 잠든 동안 SW2는 이미 열린 전원 문만 연다
bool pollPowerButton() {
  static PowerButton button;
  static bool off = false;
  static uint32_t pressedAt = 0;
  const uint32_t now = millis();
  const bool pressed = digitalRead(BTN_PIN) == LOW;
  if (button.step(now, pressed)) powerOff("버튼 4 s"), off = true;
  if (pressed) pressedAt = now;
  else if (off && now - pressedAt >= 1000) off = false;
  return off;
}

void loop() {
  if (pollPowerButton()) return;
  pollTurn();
  pollTapTimeout();
  pollBle();
  pollBattery();
  pollSerial();
  static uint32_t lastTick = 0;
  const uint32_t now = millis();
  if (now != lastTick) lastTick = now, tick(now);
}
