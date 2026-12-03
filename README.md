<div align="center">

<img src=".github/cube-face.svg" width="120" alt="큐브 기본 표정(초록 눈 두 개)" />

# CubeSpace-Firmware

**CUBE SPACE 큐브 · 패드 펌웨어**

[![check](https://github.com/CubeSpace-Inha/CubeSpace-Firmware/actions/workflows/check.yml/badge.svg)](https://github.com/CubeSpace-Inha/CubeSpace-Firmware/actions/workflows/check.yml)
![ESP32-S3](https://img.shields.io/badge/ESP32--S3-E7352C)
![Arduino-ESP32](https://img.shields.io/badge/Arduino--ESP32-3.3.12-00878F)

</div>

큐브는 패드에 놓이면 적외선을 켜고 BLE로 사건(놓기 · 두드림 · 다이얼 · 배터리)을 보낸다. 패드는 50 ms마다 센서 77개를 읽어 PC로 보내고, PC가 보낸 그림을 LED에 그린다. 동반 앱 · PC 서비스는 [CubeSpace-Application](https://github.com/CubeSpace-Inha/CubeSpace-Application)에 있다.

## 📦 구조

```text
CubeSpace-Firmware/
├── cube_fw/            큐브 스케치
├── pad_fw/             패드 스케치
├── libraries/
│   └── CubeSpaceProto/ 큐브 · 패드 공용 헤더(BLE 규격, 큐브 판단, PC 줄 해석)
├── host_test/          보드 없이 PC에서 도는 시험
└── libbuild/           BLE 라이브러리 재빌드
```

## 🚀 빌드

명령은 모두 저장소 루트에서 실행한다. 결과물은 `build/`에 쌓인다(git이 무시).

| 대상 | 보드(FQBN)                            | 라이브러리                    |
| ---- | ------------------------------------- | ----------------------------- |
| 큐브 | `esp32:esp32:esp32s3`                 | 원래 라이브러리(연결 3개)     |
| 패드 | `esp32:esp32:waveshare_esp32_s3_zero` | 재빌드한 라이브러리(연결 6개) |

### 큐브

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc \
  --libraries libraries --build-path build/cube_fw cube_fw
```

> **주의**
>
> - 패드용 라이브러리로 바꿔 넣은 PC에서는 큐브를 **원래 라이브러리로** 빌드한다. 명령은 [`libbuild/README.md`](libbuild/README.md)의 "큐브는 원래 라이브러리로 빌드".
> - 큐브 갱신은 **USB로만** 한다(무선 업로드 없음).

### 패드

```sh
arduino-cli compile --fqbn esp32:esp32:waveshare_esp32_s3_zero:USBMode=hwcdc,CDCOnBoot=default,DebugLevel=none \
  --libraries libraries --build-path build/pad_fw pad_fw
```

> **주의**
>
> - 패드가 큐브 6개를 한 번에 붙들려면 라이브러리를 다시 빌드해 넣어야 한다([`libbuild/README.md`](libbuild/README.md)). 설치본 그대로면 **큐브 칸 수가 3으로 줄고** 컴파일 때 `#warning`이 나온다.
> - `pad_fw.ino`의 `ROTATED_180`은 **`true`가 기본**이다(패드를 180° 돌려 놓고 씀). 판 그대로 쓰려면 `false`로 바꿔 다시 올린다.

### 큐브 개발용 플래그

`--build-property "compiler.cpp.extra_flags=<플래그>"`로 넘긴다. `build.extra_flags`는 USB 설정을 덮어쓰므로 쓰지 않는다.

| 플래그               | 쓰임                                                                                                                                                                             |
| -------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `-DCS_NO_DOCK_SLEEP` | USB로 켠 개발용. USB 전원이 배터리 핀에 4.4 V 넘게 보여 도크로 판단돼 곧 잠드는 것을 막는다. DOCK_N 핀으로 보는 도크는 그대로 동작한다. **조립해 내보내는 큐브에는 쓰지 않는다** |
| `-DCS_PIN_VIEW`      | 진단용 핀 보기. 잠들지 않고 무선도 켜지 않은 채, 큐브가 읽는 입력(도크 핀 · 바닥 버튼 · 배터리 핀)을 윗면에 보인다                                                               |
| `-DCS_SLEEP_TEST`    | 잠-깸 시험. 부팅 3 s 뒤 `sleepNow`를 부르고, 깨면 깬 원인과 횟수를 시리얼에 찍는다. 무선은 켜지 않는다                                                                           |

예:

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc \
  --libraries libraries --build-path build/cube_fw_dev \
  --build-property "compiler.cpp.extra_flags=-DCS_NO_DOCK_SLEEP" cube_fw
```

## 🧪 호스트 시험

보드 없이 PC에서 돈다. `test_*.cpp`마다 `g++ -std=c++17`로 빌드해 실행한다.

```sh
make -C host_test
```

- PR과 `main` push마다 GitHub Actions([`.github/workflows/check.yml`](.github/workflows/check.yml))가 같은 시험을 돌린다. 빨간 표시가 뜨면 시험이 깨진 것이다.
- 윗면 그림 시험(`test_look.cpp`)은 상황별 LED 시안 01~24번을 뽑은 `look_expected.h`와 칸마다 견준다.

## 🧩 소스 구성

**`cube_fw/`** 큐브

| 파일                              | 하는 일                                             |
| --------------------------------- | --------------------------------------------------- |
| `cube_fw.ino`                     | 입력을 모아 `CubeLogic`에 넣고 출력대로 움직이는 층 |
| `face.h` · `eyes.h` · `display.*` | 윗면 표시(상황별 눈 · 앱 아이콘 · 배터리 그림)      |
| `dial.h`                          | 셔틀 다이얼(놓은 방향에서 돌린 각도 → 단계)         |
| `scenes.h` · `scene_store.*`      | 올려 받은 LED 그림 그리기 · 플래시 저장             |
| `pic_rx.h`                        | BLE로 그림 받기                                     |
| `shake.h` · `air_taps.h`          | 공중 흔들기 · 이어 두드림 판정                      |
| `taps.h`                          | 두드림을 한 번 · 두 번 · 세 번으로 묶기             |
| `wake.h` · `sleep.*`              | 깸 · 켜기 하한 판단과 깊은 잠 · 전원                |
| `pins.h`                          | 핀                                                  |

**`pad_fw/`** 패드

| 파일      | 하는 일                            |
| --------- | ---------------------------------- |
| `scan.*`  | 50 ms마다 센서를 읽어 USB로 내보냄 |
| `leds.*`  | LED 그리기                         |
| `cubes.*` | 큐브와 BLE 통신                    |

**`libraries/CubeSpaceProto/`** 큐브 · 패드 공용 헤더

| 파일                  | 하는 일                          |
| --------------------- | -------------------------------- |
| `cube_pad_protocol.h` | BLE 규격                         |
| `cube_logic.h`        | 큐브 판단                        |
| `pic.h` · `pic_tx.h`  | LED 그림 형식과 패드 → 큐브 전송 |
| `pad_lines.h`         | PC → 패드 줄 해석                |
| `pad_out.h`           | 패드 → PC 줄 만들기              |
