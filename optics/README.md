# optics

광학 상수 생성(Python). 결과는 `optics.h`(펌웨어 판정 상수, [03-패드-프레임-광학](../docs/02-펌웨어/03-패드-프레임-광학.md) 6.1절)로 나간다.

- `sim_pad_position.py`: 빛 모형·보정 곡선(`curve`, `curve_edge`)·좌표 추정 기준 구현(`estimate`). 검사: `python3 -c "import sim_pad_position as s; s.demo()"`(numpy 필요, Windows는 `py -c …`).
- 이 폴더로 옮길 도구: 광학 상수 생성기([광학 보정](../docs/02-펌웨어/06-광학-보정.md)).
