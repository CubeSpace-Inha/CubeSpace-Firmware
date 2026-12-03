# CubeSpace-Firmware

CUBE SPACE의 큐브·패드 펌웨어(ESP32-S3, Arduino-ESP32 3.3.12 + arduino-cli)와 하드웨어 제작 파일, 측정·광학 도구, 그에 딸린 문서를 담는 저장소다. 동반 앱·PC 서비스는 [CubeSpace-MVP](https://github.com/CubeSpace-Inha/CubeSpace-MVP)(이름이 CubeSpace-Application으로 바뀔 예정)에 있다.

## 폴더

| 폴더 | 내용 |
|---|---|
| `cube_fw/` | 큐브 스케치. 입력을 모아 `CubeLogic`에 넣고 출력대로 움직이는 층(`cube_fw.ino`), 윗면 표시(`face.h`·`eyes.h`·`display.*`), 깊은 잠·전원(`sleep.*`), 핀(`pins.h`) |
| `pad_fw/` | 패드 스케치. 50 ms마다 센서를 읽어 USB로 내보내고(`scan.*`), LED를 그리고(`leds.*`), 큐브와 BLE로 통신한다(`cubes.*`). 패드를 180° 돌려 놓고 쓰면 `pad_fw.ino`의 `ROTATED_180`을 켠다 |
| `libraries/CubeSpaceProto/` | 큐브·패드가 함께 쓰는 헤더. `cube_pad_protocol.h`(BLE 규격), `cube_logic.h`(큐브 판단), `pad_lines.h`(PC → 패드 줄 해석), `pad_out.h`(패드 → PC 줄 만들기) |
| `host_test/` | 보드 없이 PC에서 도는 시험(`test_*.cpp`) |
| `libbuild/` | Arduino-ESP32 라이브러리 재빌드 안내(`libbuild/README.md`) |
| `hardware/` | 큐브·패드·도크 제작 파일(STL·도면·PCB·조립 가이드)과 생성 스크립트. 사용법은 [`hardware/README.md`](hardware/README.md) |
| `measure/` | 측정·교정 도구(Python). 패드 센서 값을 CSV로 저장하는 `pad_log.py` |
| `optics/` | 광학 상수 생성(Python). 빛 모형 `sim_pad_position.py` |
| `docs/` | 하드웨어·펌웨어·인터페이스 문서. 목차는 [`docs/README.md`](docs/README.md) |

## 빌드

저장소 루트에서 실행한다. 큐브 갱신은 USB로만 한다(무선 업로드 없음).

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc \
  --libraries libraries --build-path $TMPDIR/cube_fw cube_fw

arduino-cli compile --fqbn esp32:esp32:waveshare_esp32_s3_zero:USBMode=hwcdc,CDCOnBoot=default,DebugLevel=none \
  --libraries libraries --build-path $TMPDIR/pad_fw pad_fw
```

큐브 빌드 선택(`compiler.cpp.extra_flags`로 넘긴다. `build.extra_flags`는 USB 설정을 덮어쓰므로 쓰지 않는다):

| 플래그 | 쓰임 |
|---|---|
| `-DCS_NO_DOCK_SLEEP` | USB로 켠 개발용. USB 전원이 배터리 핀에 4.4 V 넘게 보여 도크로 판단돼 곧 잠드는 것을 막는다. DOCK_N 핀으로 보는 도크는 그대로 동작한다. 조립해 내보내는 큐브에는 쓰지 않는다 |
| `-DCS_PIN_VIEW` | 핀 보기(진단용). 잠들지 않고 무선도 켜지 않으며, 큐브가 읽는 입력(도크 핀 · 바닥 버튼 · 배터리 핀)을 윗면에 보인다 |
| `-DCS_SLEEP_TEST` | 잠-깸 시험. 부팅 3 s 뒤 `sleepNow`를 부르고, 깨면 깬 원인과 횟수를 시리얼에 찍는다. 무선은 켜지 않는다 |

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc \
  --libraries libraries --build-path $TMPDIR/cube_fw_dev \
  --build-property "compiler.cpp.extra_flags=-DCS_NO_DOCK_SLEEP" cube_fw
```

호스트 시험(보드 없이 PC에서. `test_*.cpp`마다 `g++ -std=c++17`로 빌드해 실행하고, 결과물은 `$TMPDIR/cubespace_host_test`에 쌓인다):

```sh
make -C host_test
```

라이브러리 재빌드는 [`libbuild/README.md`](libbuild/README.md), 빌드 환경과 소스 구조의 자세한 설명은 [`docs/02-펌웨어/01-구조-빌드.md`](docs/02-펌웨어/01-구조-빌드.md)에 있다.

## 하드웨어

`hardware/`에 큐브·패드·도크의 제작 파일(`output/`)과 그것을 다시 만드는 스크립트(`work/`)가 있다. 무엇을 어떻게 다시 만드는지는 [`hardware/README.md`](hardware/README.md), 설계 설명은 [`docs/01-하드웨어/`](docs/01-하드웨어/01-큐브.md)를 본다.

## 측정 · 광학 도구

- `measure/pad_log.py`: 패드 센서 줄(77개 mV)을 CSV로 저장한다. `python3 measure/pad_log.py ~/pad.csv`. 설명은 [`measure/README.md`](measure/README.md).
- `optics/sim_pad_position.py`: 빛 모형과 좌표 추정. 설명은 [`optics/README.md`](optics/README.md).

## 문서

[`docs/README.md`](docs/README.md)에서 시작한다. `docs/01-하드웨어/`, `docs/02-펌웨어/`, `docs/03-인터페이스/`(BLE · USB · 시험 벡터)가 이 저장소의 기준 문서이고, 공통 · PC 내부 · 소프트웨어 문서는 [CubeSpace-MVP](https://github.com/CubeSpace-Inha/CubeSpace-MVP)에 있다. `[권장안 U-nn]` · `[미정 …]` · `[실측 필요]` 표시의 뜻은 `docs/README.md`에 있다.

## 관련 저장소

- [CubeSpace-MVP](https://github.com/CubeSpace-Inha/CubeSpace-MVP): 동반 앱과 PC 서비스(이름이 CubeSpace-Application으로 바뀔 예정).
