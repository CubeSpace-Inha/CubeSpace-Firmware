"""LED 체인 순서: 회로 원본·06 표·가이드 단계가 LED_좌표.csv(build_pad_layout.led_index)와 같아야 한다."""
import csv
import json
import re
from pathlib import Path

import pytest

from work import circuit_data as cd

HW = Path(__file__).resolve().parents[3]
with open(HW / 'output/pad-layout/LED_좌표.csv', encoding='utf-8-sig') as f:
    LEDS = list(csv.DictReader(f))


def test_circuit_notes_match_led_csv():
    assert len(LEDS) == 384
    for r in LEDS:
        note = cd.P.parts[f"L{r['데이터선']}_{int(r['체인번호']):03d}"]['note']
        assert f"뒤에서 {r['줄']}행, 왼쪽에서 {r['열']}열" in note


def test_doc06_first_din_matches_led_csv():
    text = (HW.parent / 'docs/01-하드웨어/06-기판-납땜.md').read_text(encoding='utf-8')
    ys = re.search(r'체인 0~3 첫 DIN\(배선 구멍 x 13, y ([\d.·]+)\)', text).group(1).split('·')
    first = {int(r['데이터선']): float(r['y_mm']) for r in LEDS if r['체인번호'] == '0'}
    assert [float(y) for y in ys] == pytest.approx([first[k] for k in range(4)], abs=0.05)


def test_guide_row_steps_match_led_csv():
    """줄마다 첫 열의 체인 번호가 작으면 왼→오, 크면 오→왼으로 데이터가 지나간다."""
    steps = json.loads((HW / 'work/guide/steps_base.json').read_text(encoding='utf-8'))
    for row in range(1, 17):
        cells = sorted((r for r in LEDS if r['줄'] == str(row)), key=lambda r: int(r['열']))
        left_to_right = int(cells[0]['체인번호']) < int(cells[-1]['체인번호'])
        step = next(s for s in steps if s['title'].startswith(f'{row}번째 LED 줄을'))
        word = '왼쪽에서 오른쪽으로' if left_to_right else '오른쪽에서 왼쪽으로'
        assert word in step['title']
        assert word in step['todo'][0]


def test_guide_drawings_match_led_csv():
    """줄·체인 그림의 화살촉 방향이 데이터가 지나가는 방향과 같다(왼→오면 촉이 x 690, 오→왼이면 x 120)."""
    for num in range(168, 188):
        svg = (HW / f'output/pdf/assembly-guide/drawings/{num}.svg').read_text(encoding='utf-8')
        tips = re.findall(r'<polygon points="([\d.]+),([\d.]+) ', svg)
        assert len(tips) == 4
        for x, y in tips:
            row = (float(y) - 48) / 24 + 1
            cells = sorted((r for r in LEDS if int(r['줄']) == row), key=lambda r: int(r['열']))
            assert float(x) == (690 if int(cells[0]['체인번호']) < int(cells[-1]['체인번호']) else 120)
