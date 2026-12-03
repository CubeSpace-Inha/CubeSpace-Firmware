# measure

측정·교정·분석 도구(Python).

- 센서 로그 `pad_log.py`: 패드가 내는 센서 줄(77개 mV, 50 ms마다)을 CSV로 저장한다. `python3 measure/pad_log.py ~/pad.csv`(꽂힌 패드를 찾아 읽고 Ctrl+C로 끝냄), 앱이 포트를 쓰는 중이면 `--port <pad-usb --record 파일>`. 열과 센서 번호는 파일 머리 설명에 있다. 시험은 `python3 -m unittest measure/test_pad_log.py`.
- 도구 예정: 이득 교정, 위치 교정, 가장자리 추적, 지표 한계 계산, V-* 검증 도구. 절차는 [광학 보정](../docs/02-펌웨어/06-광학-보정.md).
- 교정 파일은 `cal/`에 둔다.
- 시험 기록 원본은 저장소 밖에 둔다.
- 측정 판 동결은 git 태그 `meas-v1`로 한다 [권장안 U-64].
