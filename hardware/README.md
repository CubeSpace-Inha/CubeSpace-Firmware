# hardware

패드 외함은 3D 출력, 센서 장착판은 3 mm 포맥스로 변경했다. [새 외함 시안과 검증 조건](work/pad/패드_출력외함_시안.md)을 따른다. 큐브 기존 STL도 아래 실측 및 CAD 갱신 전 최종 출력용이 아니다.

패드 좌우 2분할 외함의 가조립 시제품과 포맥스 가공 자료: [PAD_split_v2.zip](output/PAD_split_v2.zip) ([출력 안내](output/pad-split-v2/README.md)). 광학 공간과 케이블 구멍은 가정값이며 실물 시험이 필요하다.

큐브 가조립 시제품: [CUBE_print_prototype.zip](output/CUBE_print_prototype.zip) ([출력·서포트 안내](output/cube-print-prototype/README.md)). 실제 부품과의 간섭·동작 검증 전 시제품이다.

P1S 출력 세트(2026-11-10): 큐브 CB-36.4 시험 2대(버튼 판·버튼 없는 판), 도크 6칸, 패드 v2를 판 6개로 묶었다. [출력 안내](output/print-p1s/README.md), 다시 만들기 `python3 -B work/build_print_p1s.py`.

오프라인 3D 조립 뷰어: [큐브](output/assembly-3d/cube/index.html) · [패드](output/assembly-3d/pad/index.html). 외함 STL과 배치 자료를 사용하며 실물 부품 형상과 전선 경로는 단순화한 도식이다.

큐브·패드를 만드는 데 쓰는 제작 파일과 생성 스크립트. 설명은 [docs/01-하드웨어](../docs/01-하드웨어/).

## 바로 쓰는 제작 파일 (`output/`)

| 파일 | 쓰임 |
|---|---|
| `output/pdf/assembly-guide/DESIGN_전체설계.html` | 전체 설계 설명. 2026-10-11 재료 변경·CAD 미반영 치수·배선 수납 조건 대조 |
| [단계별 제작 과정](output/pdf/assembly-guide/START_조립가이드.html) | 275단계·15개 장(R6). 기판 장(큐브 A2·패드 세 장·도크 두 종)은 PCB 판: 부품 하나에 한 단계, 그림은 KiCad 보드에 그 부품만 강조. 그 밖 장의 그림·R2 PDF는 이전 CAD 기준 |
| `output/pdf/assembly-guide/share/조립가이드.html` | 같은 가이드를 그림·사진까지 한 파일에 넣은 공유용(저장소 밖 링크 없음) |
| [A2 내부 배선 검증](output/pdf/assembly-guide/A2_배선검증.html) | 옛 A2 배치(옛 가이드 47~84단계) 검토 기록. 새 A2는 `work/build_boards.py`의 검사가 대신함 |
| `output/cube-pcb/` | 큐브 A2 PCB 주문 묶음: Gerber·드릴 zip(`CUBE_A2_R1_gerbers.zip`), 1:1 PDF(윗면·아랫면), 부품 자리 표(`a2_parts.csv`), KiCad 보드, DRC 결과. 주문 값·납땜 순서는 [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 2.0절 |
| `output/pad-pcb/ctrl/` | 패드 제어 PCB 주문 묶음: `PAD_CTRL_R1_gerbers.zip`, 1:1 PDF `pad_ctrl_top_1to1.pdf`·`pad_ctrl_bottom_1to1.pdf`, 자리 표 `pad-ctrl_parts.csv`, `pad-ctrl.kicad_pcb`, `pad_ctrl_spec.json`, `pad-ctrl_pads.json`, `drc.json`. 납땜은 [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 3.0절 |
| `output/pad-pcb/data/` | 패드 데이터 PCB 주문 묶음: `PAD_DATA_R1_gerbers.zip`, 1:1 PDF `pad_data_top_1to1.pdf`·`pad_data_bottom_1to1.pdf`, 자리 표 `pad-data_parts.csv`, `pad-data.kicad_pcb`, `pad_data_spec.json`, `pad-data_pads.json`, `drc.json`. 납땜은 [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 4.0절 |
| `output/pad-pcb/input/` | 패드 입력 PCB 주문 묶음: `PAD_INPUT_R1_gerbers.zip`, 1:1 PDF `pad_input_top_1to1.pdf`·`pad_input_bottom_1to1.pdf`, 자리 표 `pad-input_parts.csv`, `pad-input.kicad_pcb`, `pad_input_spec.json`, `pad-input_pads.json`, `drc.json`. 납땜은 [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 5.0절 |
| `output/dock-pcb/pogo/` | 도크 포고 띠 PCB 주문 묶음: `DOCK_POGO_R1_gerbers.zip`, 1:1 PDF `dock_pogo_top_1to1.pdf`·`dock_pogo_bottom_1to1.pdf`, 자리 표 `dock_pogo_parts.csv`, `dock_pogo.kicad_pcb`, `dock_pogo_spec.json`, `dock_pogo_pads.json`, `drc.json`. 납땜은 [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 6.1절 |
| `output/dock-pcb/input/` | 도크 입력 PCB 주문 묶음: `DOCK_INPUT_R1_gerbers.zip`, 1:1 PDF `dock_input_top_1to1.pdf`·`dock_input_bottom_1to1.pdf`, 자리 표 `dock-input_parts.csv`, `dock-input.kicad_pcb`, `dock_input_spec.json`, `dock-input_pads.json`, `drc.json`. 납땜은 [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 6.2절 |
| [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md), `../docs/01-하드웨어/기판/*.svg`, `output/boards/<기판>_부품.csv`·`_전선.csv` | 만능기판 예비 판 6장(큐브 A2, 패드 제어·데이터·입력, 도크 포고 띠·입력)의 두 면 도면·부품 자리·전선 표 |
| `output/cube-design/stl/*.stl` | 큐브 외함 3D 출력(L = 35). 상면 창은 아크릴 재단품으로 변경하여 `상면창.stl`은 형상 참고용. `stl/L40/`은 L = 40 판 |
| `output/cube-design/CUBE_SPACE_큐브_도면_RevE.pdf` | 큐브 도면 |
| `output/cube-design/CUBE_SPACE_큐브_배선도_RevE.html` | 큐브 배선도(브라우저로 열기) |
| `output/cube-design/부품표_RevE.csv`, `A2_실장표.csv`, `A2_배선표.csv` | 큐브 부품표, 만능기판 부품 자리·배선 |
| `output/pad-layout/CUBE_SPACE_패드_가공.dxf` | 패드 판 가공 |
| `output/pad-layout/CUBE_SPACE_패드_천공템플릿_A4x2.pdf` | 구멍 뚫기 본(100 % 인쇄) |
| `output/pad-layout/CUBE_SPACE_패드_배치도_A3.pdf`·`.svg`·`.png` | 패드 배치도 |
| `output/pad-layout/LED_좌표.csv`, `구멍_좌표.csv` | LED 384개·구멍 좌표(펌웨어 LED 순서의 기준) |
| `output/pdf/assembly-guide/circuits/` | 큐브·패드 전체 회로도 PDF·SVG, 부품표·단자 연결표 CSV, 회로 연결 JSON |

현재 STL·도면은 기존 CAD 가정값 기준이다. 제작 문서의 ME-1a 치수와 아크릴 실두께를 반영한 뒤 재생성·실측 검증해야 한다.

## 다시 만들기 (`work/`)

치수·회로를 바꿀 때만 쓴다. 이 폴더(`hardware/`)에서 실행한다.

| 스크립트 | 만드는 것 | 입력 |
|---|---|---|
| `python3 work/build_cube_design.py` | 큐브 STL·도면 PDF·A2 CSV(먼저 `work/cube/tests` 통과해야 만듦). 사진 배선도 HTML은 별도 관리 | `work/cube/params.py` |
| `python3 -B work/build_boards.py` | 기판 6장 SVG(`../docs/01-하드웨어/기판/`)·CSV(`output/boards/`)·06 문서 안 표(모든 기판이 `work/boards/perf.py` 검사를 통과해야 만듦) | `work/cube/perfboard.py`, `work/pad/boards.py`, `work/dock/boards.py` |
| `python3 -B work/build_pcb.py <기판>` | 기판 PCB 보드·배선·DRC(`drc.json`). DRC 오류·미연결이 없을 때만 Gerber·드릴·1:1 PDF·zip. 기판과 출력 폴더: `a2`(= `work/build_cube_pcb.py`) → `output/cube-pcb/`, `pad-ctrl`·`pad-data`·`pad-input` → `output/pad-pcb/ctrl/`·`data/`·`input/`, `dock-pogo`·`dock-input` → `output/dock-pcb/pogo/`·`input/`. 보드·배선은 모든 기판 공통(`work/boards/pcb_kicad.py`·`pcb_route.py`) | 배치 명세 `work/cube/a2pcb.py`, `work/pad/pcb_ctrl.py`·`pcb_data.py`·`pcb_input.py`, `work/dock/pcb.py`·`pcb_input.py`(고정 자리는 각 만능기판 데이터) |
| `python3 -B work/build_guide_boards.py` → `python3 -B work/build_guide_share.py` | 조립 가이드의 기판 장·그림(`drawings/boards/`)·쇼핑 목록, 그다음 공유용 한 파일. 기판마다 PCB 출력이 있으면 그 장은 PCB 판(그림은 `kicad-cli pcb export svg`) | 기판 데이터, PCB 출력 폴더(위 `build_pcb.py`), `06-기판-납땜.md` 2·7·8절, `부품_구매와_규격.csv`, `work/guide/steps_base.json` |
| `python3 work/build_pad_layout.py` | `output/pad-layout/` 전부 | 스크립트 안 상수 |
| `python3 work/build_design_overview.py` | 전체 설계 HTML·제품 근거·기존 구매처 비교표, 회로 HTML의 제품 사진·설계 대조 안내. CAD·PDF는 변경하지 않음 | `product_design_template.html`, `design_products.py`, `purchase_comparison.py`, `cube/params.py` |
| `python3 -B work/check_a2_wiring.py` | 옛 A2 배치용 배선 검증 HTML·JSON(새 배치에는 쓰지 않음). 회로·CAD·단계 그림을 변경하지 않음 | `START_조립가이드.html` 47~84단계, `cube/perfboard.py`, `cube/params.py` |
| `python3 work/build_circuit_schematics.py` | `output/pdf/assembly-guide/circuits/` | `work/circuit_data.py` |
| `openscad work/pad/pad_plate.scad` | 패드 판 3D | `work/pad/pad_plate.scad` 변수 |
| `work/pad/firmware/pad_test/pad_test.ino` | 패드 광학 시험 스케치(CSV 출력) | [펌웨어 01](../docs/02-펌웨어/01-구조-빌드.md)의 FQBN으로 빌드 |
| `work/pad/firmware/led_quad/led_quad.ino` | LED 2×2 네 색 표시 시험(ESP32-C3-Zero) | `esp32:esp32:waveshare_esp32_c3_zero` |
| `work/pad/firmware/led_demo/led_demo.ino` | 패드 LED 사용 상황 연출(소프트웨어 05 2·3절, 장면 11개 × 5 s) | 같은 FQBN |

필요한 것:
- Python 3.13, `pip install pytest reportlab numpy pillow trimesh manifold3d`
- Windows: `python3` 대신 `py`. 스크립트가 인코딩을 지정하지 않고 파일을 읽고 쓰므로 실행 전에 PowerShell `$env:PYTHONUTF8=1`(cmd `set PYTHONUTF8=1`)
- `pdftoppm`(poppler), 패드 판은 OpenSCAD
- PCB(여섯 기판)와 가이드의 PCB 그림: KiCad 10(`kicad-cli`와 KiCad 파이썬). 경로는 `work/build_pcb.py` 맨 위(맥 `/Applications/KiCad/KiCad.app` 기준)
- 한글 글꼴: 스크립트가 `~/Library/Fonts`에서 `*Medium.ttf`·`*Bold.ttf`를 찾는다(맥 기준). Windows에서는 각 스크립트의 글꼴 경로 줄을 고쳐야 한다.
