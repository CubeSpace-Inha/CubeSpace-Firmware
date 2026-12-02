# firmware

큐브·패드 펌웨어. 기반은 Arduino-ESP32 3.3.12와 arduino-cli다.

## 폴더

- `cube_fw/`: 큐브 스케치. `cube_fw.ino`는 입력을 모아 `CubeLogic`(`libraries/CubeSpaceProto/cube_logic.h`)에 넣고 출력대로 움직이는 층, `face.h`는 윗면에 앱 아이콘과 눈 가운데 무엇을 그릴지 고르기(호스트 시험), `eyes.h`는 받은 눈 표시 코드(12/01, 고치지 않음), `display.*`는 8×8 그리기(색·밝기 한도), `sleep.*`는 깊은 잠·전원(`initVariant`의 GPIO6 hold 풀기 포함), `pins.h`는 핀.
  - 배터리 그림(사용자 12/02, 가로로 누운 배터리, 30 % 이상 초록 · 10 % 이상 주황 · 그 아래 빨강, 3 s). 도크 위: 건드리면 보이고 무선 · 사건 없이 다시 잔다. 잠든 큐브는 깨면서(타이머가 아닌 깸: IMU 움직임, 또는 접점이 흔들려 도크 핀으로 깸), 올려놓은 직후처럼 아직 깨어 있는 큐브는 가만하다가 움직인 때 보인다. 15분 타이머 점검은 어둡게, 그 사이 들어 올리면 평소처럼 켠다. 충전 중에는 조금 높게 읽힌다. 평소: 눈을 보이는 동안 한 번 두드리면 보인다(두 번 · 세 번과 가르려고 0.6 s 뒤). 패드가 준 도안(앱 아이콘 · AI 물음)을 보이는 큐브에서는 한 번 두드림이 PC로 가는 입력이라 보이지 않는다.
  - SW2 4 s 눌러 끄기(REQ-063): 켠 뒤 버튼이 1 s 떼져 있어야 걸리고(켤 때 누른 손 · LOW로 붙은 핀은 무시), 4 s 누르면 화면을 끄고 아무것도 보내지 않고 전원을 끈다(뗄 때 꺼짐). 짧게 누르면 아무 일 없음. 깊은 잠에서 SW2로 깨우기는 S3 ext1 제약으로 없다.
- `pad_fw/`: 패드 스케치. 이 패드는 180° 돌려 놓고 쓴다(`pad_fw.ino`의 `ROTATED_180`): PC가 보는 좌표(첫 줄 = 사용자에게서 먼 쪽, 첫 칸 = 왼쪽)는 그대로 두고, 나가는 센서 줄(`F`)과 들어오는 그림(`W`)의 순서를 패드가 뒤집는다. 판 그대로 쓰려면 `false`로 두고 다시 올린다. `pad_fw.ino`는 loop(코어 1: 50 ms마다 센서 → `F` 줄, LED 그림, 큐브 사건 → `E`·`C`·`D`·`B`·`A` 줄, PC 줄 해석, 옆 버튼: 누르면 테두리가 두 번 깜빡이고(150 ms 밝게 · 150 ms 끔), 1 s 전에 떼면 `K,<n>` 줄(모니터 바꾸기), 3 s 누르면 다시 시작, 1 ~ 3 s는 아무 일 없음), `scan.*`는 센서 7 × 11, `leds.*`는 LED 24 × 16·어댑터 감지(`initVariant`의 LED_EN LOW 포함)와 적외선 감지 표시(큐브 적외선이 보이는 자리에 큐브마다 LED 4 × 4칸을 파랑으로. 가장 어두운 센서를 바닥으로 빼고 둘레보다 밝은 센서가 200 mV 이상이면 큐브 하나로 보며 120 mV 아래로 내려가면 끈다. 자리는 둘레 3 × 3의 무게중심으로 LED 한 칸 단위까지 맞춘다. 수는 12/02 실물 기록으로 정했다(큐브 아래 센서 1810 mV, 이웃 20 mV 아래, 잡음 56 mV까지). 앱 없이 패드가 스스로 켜는 표시이고 빛점 찾기 · 짝짓기는 PC가 한다), `cubes.*`는 BLE 중앙(코어 0의 연결 태스크와 칸마다 쓰기 태스크. 응답 있는 쓰기는 동시에 3개까지, 실패하면 같은 큐브에 3번 다시). 라이브러리 연결 수가 6보다 작으면(설치본 3) 칸 수를 그 값으로 줄이고 컴파일 때 `#warning`을 낸다.
- `libraries/CubeSpaceProto/`: 큐브·패드가 함께 쓰는 헤더. `cube_pad_protocol.h`(BLE 규격), `cube_logic.h`(큐브 판단), `pad_lines.h`(PC → 패드 줄 해석·그림 색), `pad_out.h`(패드 → PC 줄 만들기·옆 버튼 누름 가르기). 스케치의 `#include`는 `--libraries libraries`로 여기서 읽힌다.
- `host_test/`: 보드 없이 PC에서 도는 시험(`test_*.cpp`).

## 빌드

저장소 루트에서 실행한다. 큐브 갱신은 USB로만 한다(무선 업로드 없음).

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc \
  --libraries libraries --build-path $TMPDIR/cube_fw cube_fw

arduino-cli compile --fqbn esp32:esp32:waveshare_esp32_s3_zero:USBMode=hwcdc,CDCOnBoot=default,DebugLevel=none \
  --libraries libraries --build-path $TMPDIR/pad_fw pad_fw
```

큐브 빌드 선택(`compiler.cpp.extra_flags`로 넘긴다. `build.extra_flags`는 USB 설정을 덮어쓰므로 쓰지 않는다):

- `-DCS_NO_DOCK_SLEEP`: USB로 켠 개발용. 도크는 DOCK_N(GPIO5 LOW) 또는 배터리 핀 > 4.4 V(USB 5 V)로 본다. 이 플래그는 전압 쪽만 끈다: USB 전원이 배터리 핀에 4.4 V 넘게 보여 도크로 판단돼 곧 잠드는 것을 막고(그 값을 4.299 V로 잘라 넣으므로 저전압 끄기도 일어나지 않고, 도크 머물기 값 4.3 V보다 낮아 핀 도크는 내리면 풀린다), DOCK_N 핀으로 보는 도크는 그대로 동작한다. 배터리로만 쓰는 큐브에는 필요 없고, 조립해 내보내는 큐브에는 쓰지 않는다.
- `-DCS_PIN_VIEW`: 핀 보기(진단용). 잠들지 않고 무선도 켜지 않으며, 큐브가 읽는 입력을 윗면에 보인다: 모서리 네모 = 도크 핀(빨강 LOW · 초록 HIGH), 맨 끝 줄 = 바닥 버튼(빨강 눌림 · 초록 안 눌림), 가운데 네모 = 배터리 핀(파랑 4.4 V 초과 · 흰색 그 아래). 실물에서 도크를 못 알아볼 때 어느 신호가 어긋났는지 본다
- `-DCS_SLEEP_TEST`: 잠-깸 시험(관문 1). 본 빌드와 같은 `sleepNow`를 부팅 3 s 뒤 부른다. 배터리 핀 > 4.4 V면 도크 경로(2 s 가만히 뒤). 깨면 깬 원인과 횟수를 시리얼에 찍는다. 무선은 켜지 않는다. 깊은 잠 타이머 점검을 실물로 보려고 15분 대신 20 s마다 깬다(곧바로 다시 자고, 다음 부팅 줄의 `타이머 점검` 수가 는다).

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc \
  --libraries libraries --build-path $TMPDIR/cube_fw_dev \
  --build-property "compiler.cpp.extra_flags=-DCS_NO_DOCK_SLEEP" cube_fw
```

## 호스트 시험

```sh
make -C host_test
```

`test_*.cpp`마다 `g++ -std=c++17`로 빌드해 실행한다. 결과물은 `$TMPDIR/cubespace_host_test`에 쌓이고 저장소에는 남지 않는다.

## 라이브러리 재빌드

재빌드 안내는 `libbuild/README.md`에 둔다.
