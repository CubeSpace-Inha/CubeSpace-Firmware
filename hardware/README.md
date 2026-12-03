# hardware

큐브·패드·도크의 제작 파일(PCB 주문 묶음, 외함 STL, 도면, 패드 판 가공 자료). 설명은 [docs/01-하드웨어](../docs/01-하드웨어/). `output/…`는 이 폴더(`hardware/`) 기준 경로다.

## 제작 파일 (`output/`)

| 폴더·파일 | 쓰임 | 설명 문서 |
|---|---|---|
| `output/cube-pcb/` | 큐브 A2 PCB 주문 묶음: Gerber·드릴 zip(`CUBE_A2_R1_gerbers.zip`), 1:1 PDF(윗면·아랫면), 부품 자리 표(`a2_parts.csv`), KiCad 보드, DRC 결과 | [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 2.0절 |
| `output/pad-pcb/ctrl/` | 패드 제어 PCB 주문 묶음: `PAD_CTRL_R1_gerbers.zip`, 1:1 PDF `pad_ctrl_top_1to1.pdf`·`pad_ctrl_bottom_1to1.pdf`, 자리 표 `pad-ctrl_parts.csv`, `pad-ctrl.kicad_pcb`, `pad_ctrl_spec.json`, `pad-ctrl_pads.json`, `drc.json` | 같은 문서 3.0절 |
| `output/pad-pcb/data/` | 패드 데이터 PCB 주문 묶음: `PAD_DATA_R1_gerbers.zip`, 1:1 PDF `pad_data_top_1to1.pdf`·`pad_data_bottom_1to1.pdf`, 자리 표 `pad-data_parts.csv`, `pad-data.kicad_pcb`, `pad_data_spec.json`, `pad-data_pads.json`, `drc.json` | 같은 문서 4.0절 |
| `output/pad-pcb/input/` | 패드 입력 PCB 주문 묶음: `PAD_INPUT_R1_gerbers.zip`, 1:1 PDF `pad_input_top_1to1.pdf`·`pad_input_bottom_1to1.pdf`, 자리 표 `pad-input_parts.csv`, `pad-input.kicad_pcb`, `pad_input_spec.json`, `pad-input_pads.json`, `drc.json` | 같은 문서 5.0절 |
| `output/dock-pcb/pogo/` | 도크 포고 띠 PCB 주문 묶음: `DOCK_POGO_R1_gerbers.zip`, 1:1 PDF `dock_pogo_top_1to1.pdf`·`dock_pogo_bottom_1to1.pdf`, 자리 표 `dock_pogo_parts.csv`, `dock_pogo.kicad_pcb`, `dock_pogo_spec.json`, `dock_pogo_pads.json`, `drc.json` | 같은 문서 6.1절 |
| `output/dock-pcb/input/` | 도크 입력 PCB 주문 묶음: `DOCK_INPUT_R1_gerbers.zip`, 1:1 PDF `dock_input_top_1to1.pdf`·`dock_input_bottom_1to1.pdf`, 자리 표 `dock-input_parts.csv`, `dock-input.kicad_pcb`, `dock_input_spec.json`, `dock-input_pads.json`, `drc.json` | 같은 문서 6.2절 |
| `output/boards/<기판>_부품.csv`·`_전선.csv` | 만능기판 예비 판 6장(큐브 A2, 패드 제어·데이터·입력, 도크 포고 띠·입력)의 부품 자리·전선 표. 두 면 도면(SVG)은 `../docs/01-하드웨어/기판/` | [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 1~6절 |
| `output/cube-design/stl/*.stl` | 큐브 외함 3D 출력(L = 35). 상면 창은 아크릴 재단품이라 `상면창.stl`은 형상 참고용. `stl/L40/`은 L = 40 판 | [큐브](../docs/01-하드웨어/01-큐브.md) 4절, [제작 시험 실측값](../docs/01-하드웨어/05-제작-시험-실측값.md) 4.1절 |
| `output/cube-design/coupons/` | 큐브 끼움 시험 조각(CT-0) | [큐브](../docs/01-하드웨어/01-큐브.md) 4절 |
| `output/cube-design/CUBE_SPACE_큐브_도면_RevE.pdf` | 큐브 도면 | [큐브](../docs/01-하드웨어/01-큐브.md) |
| `output/cube-design/CUBE_SPACE_큐브_배선도_RevE.html` | 큐브 배선도(브라우저로 열기) | [큐브](../docs/01-하드웨어/01-큐브.md) |
| `output/cube-design/부품표_RevE.csv`, `A2_실장표.csv`, `A2_배선표.csv` | 큐브 부품표, 만능기판 부품 자리·배선 | [부품 주문](../docs/01-하드웨어/04-부품-주문.md), [기판 납땜](../docs/01-하드웨어/06-기판-납땜.md) 2.1절 |
| `output/pad-design/stl/` | 패드 센서·LED 판과 끼움 기둥(10/12/15/19) STL | [패드](../docs/01-하드웨어/02-패드.md) |
| `output/pad-layout/CUBE_SPACE_패드_가공.dxf` | 패드 판 가공 | [패드](../docs/01-하드웨어/02-패드.md) |
| `output/pad-layout/CUBE_SPACE_패드_천공템플릿_A4x2.pdf`, `CUBE_SPACE_패드_천공_A4.pdf` | 구멍 뚫기 본(100 % 인쇄) | [패드](../docs/01-하드웨어/02-패드.md) |
| `output/pad-layout/CUBE_SPACE_패드_배치도_A3.pdf`·`.svg`·`.png` | 패드 배치도 | [패드](../docs/01-하드웨어/02-패드.md) |
| `output/pad-layout/LED_좌표.csv`, `구멍_좌표.csv` | LED 384개·구멍 좌표(펌웨어 LED 순서의 기준) | [패드](../docs/01-하드웨어/02-패드.md) |
| `output/pad-split-v2/` | 패드 좌우 2분할 외함 STL과 포맥스 센서판 가공 자료([출력 안내](output/pad-split-v2/README.md)) | [패드](../docs/01-하드웨어/02-패드.md) |

주의:
- STL·도면은 CAD 가정값 기준이다. 제작 문서의 ME-1a 치수와 아크릴 실두께를 반영한 뒤 실측으로 검증해야 한다.
- 패드 외함은 `output/pad-split-v2/`의 2분할 출력이다. 센서 장착판은 3 mm 포맥스이고, 광학 공간과 케이블 구멍은 가정값이라 실물 시험이 필요하다.
