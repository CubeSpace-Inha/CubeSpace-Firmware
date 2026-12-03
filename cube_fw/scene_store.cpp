#include "scene_store.h"

#include <LittleFS.h>
#include <nvs.h>
#include <stdio.h>
#include <string.h>

#include "pic.h"

static bool mounted = false;
static bool guarded = false;  // 포맷 표시가 NVS에 남아 있음: 이때만 영구 장면을 저장한다

static void path(char* out, size_t n, uint8_t scene, const char* ext) { snprintf(out, n, "/s%u.%s", scene, ext); }

// 포맷은 한 번만 한다: 마운트가 일시적으로 실패한 큐브의 그림을 지우지 않으려고 표시를 NVS에 둔다(Preferences putBool이 쓰는 u8 키 그대로).
// 1 있음, 0 없음을 확인함, -1 못 읽음. Preferences는 이름공간 없음 · 키 없음과 읽기 오류를 가르지 못해 NVS를 바로 읽는다
static int readMark() {
  nvs_handle_t h;
  esp_err_t e = nvs_open("scenes", NVS_READONLY, &h);
  if (e == ESP_ERR_NVS_NOT_FOUND) return 0;
  if (e != ESP_OK) return -1;
  uint8_t v = 0;
  e = nvs_get_u8(h, "fmt", &v);
  nvs_close(h);
  if (e == ESP_ERR_NVS_NOT_FOUND) return 0;
  return e != ESP_OK ? -1 : v ? 1 : 0;
}

// 표시를 쓰고 다시 읽어 남았는지 확인한다
static bool writeMark() {
  nvs_handle_t h;
  if (nvs_open("scenes", NVS_READWRITE, &h) != ESP_OK) return false;
  const bool ok = nvs_set_u8(h, "fmt", 1) == ESP_OK && nvs_commit(h) == ESP_OK;
  nvs_close(h);
  return ok && readMark() == 1;
}

bool sceneStoreBegin() {
  mounted = LittleFS.begin(false);
  const int mark = readMark();
  // 표시가 있거나(포맷한 적 있음) 표시를 못 읽으면 포맷하지 않는다: 저장된 그림을 한 번의 마운트 실패로 지우지 않게
  if (!mounted && mark == 0 && LittleFS.format()) mounted = LittleFS.begin(false);
  // 표시 없이 저장한 그림은 다음에 마운트가 한 번 실패할 때 포맷으로 사라진다: 표시를 남긴 뒤에만 저장을 받는다
  guarded = mounted && (mark == 1 || writeMark());
  return mounted;
}

bool sceneStoreMounted() { return mounted; }

void sceneStoreLoad(bool (*put)(uint8_t scene, const uint8_t* d, uint16_t n)) {
  if (!mounted) return;
  uint8_t buf[2 + PIC_MAX];
  for (uint8_t id = 1; id < SCENE_ALL; id++) {
    if (pic_scene_index(id) < 0) continue;
    char p[16];
    path(p, sizeof(p), id, "pic");
    File f = LittleFS.open(p, "r");
    if (!f) continue;
    const size_t sz = f.size();
    if (sz < 3 || sz > sizeof(buf) || f.read(buf, sz) != sz) {
      f.close();
      continue;
    }
    f.close();
    const uint16_t crc = (uint16_t)(buf[0] | (buf[1] << 8));
    if (pic_crc16(buf + 2, sz - 2) == crc) put(id, buf + 2, sz - 2);
  }
}

// 닫은 임시 파일을 다시 읽어 길이 · 내용을 본다
static bool sameFile(const char* p, const uint8_t (&head)[2], const uint8_t* d, uint16_t n) {
  File f = LittleFS.open(p, "r");
  if (!f) return false;
  uint8_t buf[2 + PIC_MAX];
  const bool ok = f.size() == 2u + n && f.read(buf, 2 + n) == 2u + n && memcmp(buf, head, 2) == 0 && memcmp(buf + 2, d, n) == 0;
  f.close();
  return ok;
}

bool sceneStoreSave(uint8_t scene, const uint8_t* d, uint16_t n) {
  if (!mounted || !guarded || n > PIC_MAX) return false;
  char tmp[16], fin[16];
  path(tmp, sizeof(tmp), scene, "tmp");
  path(fin, sizeof(fin), scene, "pic");
  File f = LittleFS.open(tmp, "w");
  if (!f) return false;
  const uint16_t crc = pic_crc16(d, n);
  const uint8_t head[2] = {(uint8_t)(crc & 0xFF), (uint8_t)(crc >> 8)};
  const bool ok = f.write(head, 2) == 2 && f.write(d, n) == n;
  f.close();
  // write는 버퍼에 넣은 길이를 돌려주고 close는 fclose 오류를 버린다: 다시 읽어 맞을 때만 옛 파일을 바꾼다
  if (!ok || !sameFile(tmp, head, d, n) || !LittleFS.rename(tmp, fin)) {
    LittleFS.remove(tmp);
    return false;
  }
  return true;
}

bool sceneStoreRemove(uint8_t scene) {
  if (!mounted) return false;  // 지웠는지 알 수 없다: 됐다고 하면 다음에 켤 때 그 그림이 되살아난다
  char p[16];
  path(p, sizeof(p), scene, "pic");
  return !LittleFS.exists(p) || LittleFS.remove(p);
}

bool sceneStoreFormat() {
  mounted = guarded = false;
  LittleFS.end();
  if (!LittleFS.format()) return false;
  mounted = LittleFS.begin(false);
  guarded = mounted && writeMark();
  return mounted;
}
