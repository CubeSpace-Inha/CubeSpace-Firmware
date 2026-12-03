#include "scene_store.h"

#include <LittleFS.h>
#include <Preferences.h>
#include <stdio.h>

#include "pic.h"

static bool mounted = false;

static void path(char* out, size_t n, uint8_t scene, const char* ext) { snprintf(out, n, "/s%u.%s", scene, ext); }

// 포맷은 한 번만 한다: 마운트가 일시적으로 실패한 큐브의 그림을 지우지 않으려고 표시를 NVS에 둔다
static bool wasFormatted() {
  Preferences p;
  if (!p.begin("scenes", true)) return false;
  const bool v = p.getBool("fmt", false);
  p.end();
  return v;
}

static void markFormatted() {
  Preferences p;
  if (!p.begin("scenes", false)) return;
  p.putBool("fmt", true);
  p.end();
}

bool sceneStoreBegin() {
  mounted = LittleFS.begin(false);
  if (mounted || wasFormatted()) return mounted;
  if (LittleFS.format()) {
    markFormatted();
    mounted = LittleFS.begin(false);
  }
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

bool sceneStoreSave(uint8_t scene, const uint8_t* d, uint16_t n) {
  if (!mounted) return false;
  char tmp[16], fin[16];
  path(tmp, sizeof(tmp), scene, "tmp");
  path(fin, sizeof(fin), scene, "pic");
  File f = LittleFS.open(tmp, "w");
  if (!f) return false;
  const uint16_t crc = pic_crc16(d, n);
  const uint8_t head[2] = {(uint8_t)(crc & 0xFF), (uint8_t)(crc >> 8)};
  const bool ok = f.write(head, 2) == 2 && f.write(d, n) == n;
  f.close();
  if (!ok || !LittleFS.rename(tmp, fin)) {
    LittleFS.remove(tmp);
    return false;
  }
  return true;
}

bool sceneStoreRemove(uint8_t scene) {
  if (!mounted) return true;
  char p[16];
  path(p, sizeof(p), scene, "pic");
  return !LittleFS.exists(p) || LittleFS.remove(p);
}

bool sceneStoreFormat() {
  mounted = false;
  LittleFS.end();
  if (!LittleFS.format()) return false;
  markFormatted();
  mounted = LittleFS.begin(false);
  return true;
}
