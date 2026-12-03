# CubeSpace-Firmware

CUBE SPACE의 **큐브 · 패드 펌웨어**와 **하드웨어 제작 파일**, 측정 · 광학 도구, 그에 딸린 문서를 담는 저장소다.

- 펌웨어 환경: ESP32-S3, Arduino-ESP32 3.3.12 + arduino-cli
- 동반 앱 · PC 서비스: [CubeSpace-Application](https://github.com/CubeSpace-Inha/CubeSpace-Application)

## 폴더

| 폴더 | 내용 | 자세히 |
|---|---|---|
| `cube_fw/` | 큐브 스케치 | [소스 구성](#소스-구성) |
| `pad_fw/` | 패드 스케치 | [소스 구성](#소스-구성) |
| `libraries/CubeSpaceProto/` | 큐브 · 패드가 함께 쓰는 헤더 | [소스 구성](#소스-구성) |
| `host_test/` | 보드 없이 PC에서 도는 시험 | [호스트 시험](#호스트-시험) |
| `libbuild/` | 패드용 Arduino-ESP32 라이브러리 재빌드 | [`libbuild/README.md`](libbuild/README.md) |
| `hardware/` | 큐브 · 패드 · 도크 제작 파일(STL · 도면 · PCB 주문 묶음) | [`hardware/README.md`](hardware/README.md), 설계는 [`docs/01-하드웨어/`](docs/01-하드웨어/01-큐브.md) |
| `measure/` | 측정 · 교정 도구(Python). 패드 센서 값을 CSV로 저장하는 `pad_log.py` | [`measure/README.md`](measure/README.md) |
| `optics/` | 광학 상수 생성 · 빛 모형(Python) | [`optics/README.md`](optics/README.md) |
| `docs/` | 하드웨어 · 펌웨어 · 인터페이스 문서 | [`docs/README.md`](docs/README.md) |

## 빌드

명령은 모두 저장소 루트에서 실행한다. 결과물은 `build/`에 쌓인다(git이 무시).

### 큐브

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc \
  --libraries libraries --build-path build/cube_fw cube_fw
```

> **주의**
> - 패드용 라이브러리로 바꿔 넣은 PC에서는 큐브를 **원래 라이브러리로** 빌드한다. 명령은 [`libbuild/README.md`](libbuild/README.md)의 "큐브는 원래 라이브러리로 빌드".
> - 큐브 갱신은 **USB로만** 한다(무선 업로드 없음).

### 패드

```sh
arduino-cli compile --fqbn esp32:esp32:waveshare_esp32_s3_zero:USBMode=hwcdc,CDCOnBoot=default,DebugLevel=none \
  --libraries libraries --build-path build/pad_fw pad_fw
```

> **주의**
> - 패드가 큐브 6개를 한 번에 붙들려면 라이브러리를 다시 빌드해 넣어야 한다([`libbuild/README.md`](libbuild/README.md)). 설치본 그대로면 **큐브 칸 수가 3으로 줄고** 컴파일 때 `#warning`이 나온다.
> - `pad_fw.ino`의 `ROTATED_180`은 **`true`가 기본**이다(패드를 180° 돌려 놓고 씀). 판 그대로 쓰려면 `false`로 바꿔 다시 올린다.

### 큐브 개발용 플래그

`--build-property "compiler.cpp.extra_flags=<플래그>"`로 넘긴다. `build.extra_flags`는 USB 설정을 덮어쓰므로 쓰지 않는다.

| 플래그 | 쓰임 |
|---|---|
| `-DCS_NO_DOCK_SLEEP` | USB로 켠 개발용. USB 전원이 배터리 핀에 4.4 V 넘게 보여 도크로 판단돼 곧 잠드는 것을 막는다. DOCK_N 핀으로 보는 도크는 그대로 동작한다. **조립해 내보내는 큐브에는 쓰지 않는다** |
| `-DCS_PIN_VIEW` | 진단용 핀 보기. 잠들지 않고 무선도 켜지 않은 채, 큐브가 읽는 입력(도크 핀 · 바닥 버튼 · 배터리 핀)을 윗면에 보인다 |
| `-DCS_SLEEP_TEST` | 잠-깸 시험. 부팅 3 s 뒤 `sleepNow`를 부르고, 깨면 깬 원인과 횟수를 시리얼에 찍는다. 무선은 켜지 않는다 |

예:

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc \
  --libraries libraries --build-path build/cube_fw_dev \
  --build-property "compiler.cpp.extra_flags=-DCS_NO_DOCK_SLEEP" cube_fw
```

### 호스트 시험

보드 없이 PC에서 돈다. `test_*.cpp`마다 `g++ -std=c++17`로 빌드해 실행한다.

```sh
make -C host_test
```

빌드 환경의 자세한 설명은 [`docs/02-펌웨어/01-구조-빌드.md`](docs/02-펌웨어/01-구조-빌드.md)에 있다.

## 소스 구성

**`cube_fw/`** 큐브

- `cube_fw.ino`: 입력을 모아 `CubeLogic`에 넣고 출력대로 움직이는 층
- `face.h` · `eyes.h` · `display.*`: 윗면 표시
- `sleep.*`: 깊은 잠 · 전원
- `pins.h`: 핀

**`pad_fw/`** 패드

- `scan.*`: 50 ms마다 센서를 읽어 USB로 내보냄
- `leds.*`: LED 그리기
- `cubes.*`: 큐브와 BLE 통신

**`libraries/CubeSpaceProto/`** 큐브 · 패드 공용 헤더

- `cube_pad_protocol.h`: BLE 규격
- `cube_logic.h`: 큐브 판단
- `pad_lines.h`: PC → 패드 줄 해석
- `pad_out.h`: 패드 → PC 줄 만들기

## 문서

[`docs/README.md`](docs/README.md)에서 시작한다.

- 이 저장소가 기준인 문서: 하드웨어(`docs/01-하드웨어/`), 펌웨어(`docs/02-펌웨어/`), 인터페이스(`docs/03-인터페이스/`: BLE · USB · 시험 벡터)
- 공통 · PC 내부 · 소프트웨어 문서는 [CubeSpace-Application](https://github.com/CubeSpace-Inha/CubeSpace-Application)에 있다.
- `[권장안 U-nn]` · `[미정 …]` · `[실측 필요]` 표시의 뜻은 `docs/README.md`에 있다.
