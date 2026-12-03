"""만능기판 납땜 도면(SVG)과 부품 자리·전선표(CSV, 문서 표)를 만든다. 모든 기판이 perf.check를 통과해야 만든다.
실행: hardware 폴더에서 python3 work/build_boards.py"""
from pathlib import Path
import re, sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work.boards import perf, render
from work.cube import perfboard as a2
from work.cube.params import P
from work.pad import boards as pad
from work.dock import boards as dock

ROOT = Path(__file__).resolve().parents[2]
SVG_DIR = ROOT / 'docs' / '01-하드웨어' / '기판'
CSV_DIR = ROOT / 'hardware' / 'output' / 'boards'
DOC = ROOT / 'docs' / '01-하드웨어' / '06-기판-납땜.md'

TITLES = {'cube-a2': '큐브 A2 기판', 'pad-ctrl': '패드 제어 기판', 'pad-data': '패드 데이터 기판', 'pad-input': '패드 입력 기판',
          'dock-pogo': '도크 포고 띠(칸마다 1장)', 'dock-input': '도크 입력 기판'}
SCALE = {'cube-a2': 22, 'pad-ctrl': 13, 'pad-data': 18, 'pad-input': 20, 'dock-pogo': 30, 'dock-input': 30}


def boards():
    out = {'cube-a2': (a2.board, None)}
    out.update(pad.BOARDS)
    out.update(dock.BOARDS)
    return out


def xy(name, origin, c, r):
    if name == 'cube-a2':
        return P().hole(c, r)
    return origin[0] + c * perf.PITCH, origin[1] + r * perf.PITCH


def part_rows(name, b, origin):
    net_of = {m: n for n, ms in b.nets.items() for m in ms}
    face = {f: b.face_names[f].split('(')[0].strip() for f in 'AB'}
    rows = []
    for p in b.parts:
        if p.pkg == 'JOINT':
            continue
        for n, (c, r) in p.pins.items():
            x, y = xy(name, origin, c, r)
            where = ('전선(얹어 납땜)' if not p.entry else '전선') if p.pkg == 'WIRE' else '통과 구멍' if p.pkg == 'VIA' else face[p.face]
            rows.append((p.ref, p.value, p.pkg, where, n, c, r, f'{x:.2f}', f'{y:.2f}', net_of.get(perf.pin_name(p, n), ''), p.note))
    return rows


def md_block(name, b, origin):
    pr = part_rows(name, b, origin)
    wr = render.wire_rows(b)
    head = (f'![{TITLES[name]}](기판/{name}.svg)\n\n'
            f'부품 자리 {len(pr)}개, 전선 {len(wr)}가닥(피복선 {sum(1 for w in b.wires if w.kind == "ins")}). '
            f'CSV: `hardware/output/boards/{name}_부품.csv`, `{name}_전선.csv`\n\n')
    parts = render.md_table(['부품', '값', '패키지', '자리', '핀', '열', '행', 'X', 'Y', '넷', '비고'], pr)
    wires = render.md_table(['번호', '넷', '경로(열,행)', '면', '종류', '길이 mm'], wr)
    return head + '<details><summary>부품 자리 표</summary>\n\n' + parts + '\n\n</details>\n\n' + \
        '<details><summary>전선 표</summary>\n\n' + wires + '\n\n</details>\n'


def fill_doc(blocks):
    """06-기판-납땜.md의 <!-- 기판:이름 --> … <!-- /기판:이름 --> 사이를 새 표로 바꾼다."""
    if not DOC.exists():
        return
    s = DOC.read_text(encoding='utf-8')
    for name, text in blocks.items():
        pat = re.compile(f'(<!-- 기판:{re.escape(name)} -->\n).*?(<!-- /기판:{re.escape(name)} -->)', re.S)
        s = pat.sub(lambda m: m.group(1) + text + m.group(2), s)
    DOC.write_text(s, encoding='utf-8')


def main():
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    blocks = {}
    for name, (make, origin) in boards().items():
        b = make()
        errs = perf.check(b)
        if errs:
            raise SystemExit(f'{name}: 검사 실패 {errs[:5]}')
        (SVG_DIR / f'{name}.svg').write_text(render.svg(b, TITLES[name], scale=SCALE[name]), encoding='utf-8')
        render.write_csv(CSV_DIR / f'{name}_부품.csv', ['부품', '값', '패키지', '자리', '핀', '열', '행', 'X(mm)', 'Y(mm)', '넷', '비고'],
                         part_rows(name, b, origin))
        render.write_csv(CSV_DIR / f'{name}_전선.csv', ['번호', '넷', '경로(열,행)', '면', '종류', '길이(mm)'], render.wire_rows(b))
        blocks[name] = md_block(name, b, origin)
        print(name, 'ok', len(b.wires), '전선')
    fill_doc(blocks)


if __name__ == '__main__':
    main()
