#!/bin/bash
# Arduino-ESP32 3.3.12 ESP32-S3 라이브러리를 연결 6개 설정으로 다시 빌드한다(안내: README.md).
# 소스는 빌드 폴더(아래 B)에 이미 받아 둔 것을 쓰고(고정 판), 쓰는 곳도 그 아래뿐이다.
# 다시 돌려도 같은 결과가 나온다(조각은 한 번만 붙인다).
set -euo pipefail

# 빌드 폴더는 /tmp 밖에 둔다. 맥의 /tmp는 /private/tmp로 가는 링크인데, CMake는 /private/tmp 아래 경로를 /tmp로 바꿔 다루고
# ESP-IDF 5.5.5의 tools/cmake/toolchain.cmake는 IDF 폴더를 링크를 푼 경로(/private/tmp/…)로 견준다. 둘이 어긋나면 없는 응답 파일
# (esp-idf/tools/cmake/cflags)을 가리켜 컴파일러 검사에서 멈춘다(/tmp로 주든 /private/tmp로 주든 같다).
B=${CUBESPACE_LIBBUILD:-$HOME/Project/cube-space/.worktrees/esp32-libbuild}
# 받아 둔 파이썬(bin/python3, 가상 환경)에 예전 /tmp 경로가 남아 있어, 그 경로가 계속 통하게 링크를 둔다(재부팅하면 /tmp가 비므로 매번)
mkdir -p /tmp/claude-501
[ -e /tmp/claude-501/libbuild ] || ln -s "$B" /tmp/claude-501/libbuild
LB=$B/esp32-arduino-lib-builder
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SNIPPET=$HERE/defconfig.cubespace
TARGET_CFG=$LB/configs/defconfig.esp32s3
MARKER="# CUBE SPACE:"

for p in "$LB/build.sh" "$LB/esp-idf/install.sh" "$LB/components/arduino" "$SNIPPET" "$B/bin/python3" \
         /opt/homebrew/bin/gsed /opt/homebrew/bin/gawk /opt/homebrew/bin/grealpath; do
  [ -e "$p" ] || { echo "없음: $p" >&2; exit 1; }
done

# 빌더가 요구하는 도구를 앞에 둔다(파이썬 3.12, gnu sed/awk/realpath).
export PATH="$B/bin:/opt/homebrew/bin:$PATH"
export IDF_TOOLS_PATH=$B/espressif
export IDF_PATH=$LB/esp-idf
export IDF_COMPONENT_CACHE_PATH=$B/component-cache  # 부품 관리자 캐시도 빌드 폴더 안에(기본은 ~/Library/Caches/Espressif)

cd "$LB"

# 조각을 defconfig.esp32s3 끝에 붙인다. 이미 붙어 있으면 그 블록을 지우고 다시 붙여 조각과 늘 같게 둔다.
if grep -qF "$MARKER" "$TARGET_CFG"; then
  gsed -i "/^$MARKER/,\$d" "$TARGET_CFG"
  gsed -i -e :a -e '/^\n*$/{$d;N;ba' -e '}' "$TARGET_CFG"  # 앞서 붙인 빈 줄 정리
fi
{ echo; cat "$SNIPPET"; } >> "$TARGET_CFG"

# ESP-IDF 도구는 esp32s3 것만 설치한다(네트워크 필요).
"$IDF_PATH/install.sh" esp32s3
# cmake · ninja는 맥에서 '요청할 때만' 받는 도구라(esp-idf/tools/tools.json의 install: on_request) install.sh가 받지 않는다.
# 빌더가 ninja를 요구하므로 같은 자리($IDF_TOOLS_PATH)에 받아 둔다. 이미 있으면 다시 받지 않는다
python3 "$IDF_PATH/tools/idf_tools.py" install cmake ninja
# shellcheck disable=SC1091
set +u; source "$IDF_PATH/export.sh"; set -u

# -s: 받아 둔 ESP-IDF·부품을 git으로 갱신하지 않는다.
# -n(ccache 끔)은 쓰지 않는다: 이 판(6671d0b)의 빌더는 도움말에만 -n이 있고 getopts 목록에는 없어 "Invalid option: -n"으로 끝난다.
# ccache가 없어도 ESP-IDF는 경고만 낸다(esp-idf/tools/cmake/project.cmake "enabled ccache in build but ccache program not found").
./build.sh -s -t esp32s3

OUT=$LB/out/tools/esp32-arduino-libs
echo "== 결과: $OUT/esp32s3"
grep -E "CONFIG_BT_NIMBLE_MAX_CONNECTIONS|CONFIG_BT_CTRL_BLE_MAX_ACT |CONN_REATTEMPT|GPTIMER_CTRL_FUNC_IN_IRAM" \
  "$OUT/esp32s3/qio_qspi/include/sdkconfig.h" || true
echo "== versions.txt"
cat "$OUT/versions.txt"
