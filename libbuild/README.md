# 라이브러리 재빌드 (BLE 연결 6개)

패드는 큐브 6개를 한 번에 붙들고(연결 6 + 스캔 1) 있어야 한다. 설치된 Arduino-ESP32 3.3.12의 ESP32-S3 라이브러리(`esp32s3-libs`)는 NimBLE 연결 3개·활동 6개로 빌드돼 있어서, 네 값을 바꿔 라이브러리만 다시 빌드한다(`defconfig.cubespace`, 값마다 이유는 그 파일에).

| 값 | 설치본 | 재빌드 |
|---|---|---|
| `CONFIG_BT_NIMBLE_MAX_CONNECTIONS` | 3 | 6 |
| `CONFIG_BT_CTRL_BLE_MAX_ACT` | 6 | 7 |
| `CONFIG_BT_NIMBLE_ENABLE_CONN_REATTEMPT` | y | n |
| `CONFIG_GPTIMER_CTRL_FUNC_IN_IRAM` | 꺼짐 | y |

## 빌드

```
bash libbuild/build.sh > $TMPDIR/libbuild.log 2>&1
```

- 먼저 `~/Project/cube-space/.worktrees/esp32-libbuild`에 소스(ESP-IDF v5.5.5, arduino-esp32 e7c1e8cd4, TinyUSB 88c7f0b81, lib-builder 6671d0b)와 파이썬 3.12가 받아져 있어야 하고, `brew`의 `gnu-sed gawk coreutils`가 필요하다.
- ESP-IDF 도구(esp32s3용 컴파일러·cmake·ninja 등)를 내려받으므로 네트워크가 필요하고, 수십 분 이상 걸린다.
- 쓰는 곳은 `~/Project/cube-space/.worktrees/esp32-libbuild` 아래뿐이다. 다시 돌려도 된다(`defconfig.esp32s3`에 붙인 조각은 늘 한 번만 들어간다).
- 판은 고정이라 `-s`로 소스를 갱신하지 않는다.
- 빌드 폴더는 `/tmp` 밖이어야 한다. 맥의 `/tmp`는 `/private/tmp`로 가는 링크인데 CMake는 그 아래 경로를 `/tmp`로 바꿔 다루고, ESP-IDF 5.5.5의 `tools/cmake/toolchain.cmake`는 링크를 푼 경로와 견줘서 컴파일러 검사(`cflags: linker input file not found`)에서 멈춘다. 다른 자리를 쓰려면 `CUBESPACE_LIBBUILD=<폴더>`를 준다.
- ESP-IDF의 `install.sh`는 맥에서 `cmake` · `ninja`를 받지 않아(`tools.json`의 `install: on_request`) `build.sh`가 `idf_tools.py install cmake ninja`로 같은 자리에 받는다. 빌더(6671d0b)는 도움말과 달리 `-n`을 받지 않는다.

## 확인

`build.sh`가 끝에 아래 grep과 `versions.txt`를 출력한다. 따로 보려면:

```
OUT=~/Project/cube-space/.worktrees/esp32-libbuild/esp32-arduino-lib-builder/out/tools/esp32-arduino-libs
grep -E "CONFIG_BT_NIMBLE_MAX_CONNECTIONS|CONFIG_BT_CTRL_BLE_MAX_ACT |CONN_REATTEMPT|GPTIMER_CTRL_FUNC_IN_IRAM" $OUT/esp32s3/qio_qspi/include/sdkconfig.h
```

기대값은 `6`, `7`, `CONN_REATTEMPT` 줄 없음, `GPTIMER_CTRL_FUNC_IN_IRAM 1`이다. `$OUT/versions.txt`의 `esp-idf`·`arduino`·`tinyusb` 판이 설치본(`esp32s3-libs/3.3.12/versions.txt`)과 같아야 한다.

## 교체

이 라이브러리는 이 Mac의 ESP32-S3 스케치 전부가 쓴다. 교체하면 다른 스케치도 연결 6개 설정으로 빌드된다. 원본은 도구 폴더 밖(`~/Library/Arduino15/esp32s3-libs-3.3.12.orig`)에 남긴다. 도구 폴더 안에 판 번호가 아닌 이름(`3.3.12.orig`)을 두면 arduino-cli가 그 폴더를 판으로 읽으려 할 수 있어 밖에 둔다(읽는지는 확인하지 않았다).

```
L=~/Library/Arduino15/packages/esp32/tools/esp32s3-libs
KEEP=~/Library/Arduino15/esp32s3-libs-3.3.12.orig
OUT=~/Project/cube-space/.worktrees/esp32-libbuild/esp32-arduino-lib-builder/out/tools/esp32-arduino-libs
mv $L/3.3.12 $KEEP
cp -R $OUT/esp32s3 $L/3.3.12
cp $OUT/versions.txt $L/3.3.12/versions.txt
```

설치본 폴더는 `esp32s3` 출력 폴더와 같은 구성(`bin dio_opi dio_qspi esp_sr flags include ld lib opi_opi qio_opi qio_qspi sdkconfig`)에 `versions.txt`만 더 들어 있다(출력에는 `dependencies.lock` · `pioarduino-build.py`가 더 있다). 출력의 `versions.txt`는 한 단계 위에 있어서 위처럼 따로 복사한다.

## 큐브는 원래 라이브러리로 빌드

교체한 라이브러리는 패드용이다. 큐브 펌웨어는 실물에서 돌려 본 원래 라이브러리(연결 3개)로 계속 빌드한다. 교체를 되돌리지 않고 빌드 때만 원본을 가리킨다(`platform.txt`의 `tools.esp32-arduino-libs.path`). 빌드 폴더의 `sdkconfig`에 `CONFIG_BT_NIMBLE_MAX_CONNECTIONS=3`이 보이면 원본으로 빌드된 것이다.

```
arduino-cli compile --clean --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc --libraries libraries \
  --build-property "tools.esp32-arduino-libs.path=$HOME/Library/Arduino15/esp32s3-libs-3.3.12.orig" \
  --build-path $TMPDIR/cube_fw cube_fw
```

## 되돌리기

```
L=~/Library/Arduino15/packages/esp32/tools/esp32s3-libs
KEEP=~/Library/Arduino15/esp32s3-libs-3.3.12.orig
mv $L/3.3.12 ~/Library/Arduino15/esp32s3-libs-3.3.12.rebuilt && mv $KEEP $L/3.3.12
```

Arduino IDE/CLI가 패키지를 다시 내려받거나 `3.3.12`를 갱신하면 교체본이 덮어써지므로, 그때는 위 교체를 다시 한다.
