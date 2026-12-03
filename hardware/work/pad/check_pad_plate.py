"""센서·LED 판 SCAD/STL 검증. hardware 폴더에서 실행한다. build_pad_layout을 불러오므로 README '필요한 것'의 파이썬
(reportlab·Pillow·numpy)과 ~/Library/Fonts의 한글 글꼴(*Medium.ttf·*Bold.ttf)이 있어야 한다. STL·echo를 먼저 만든다(`--backend=Manifold`는 최근 OpenSCAD가 있어야 한다):
  mkdir -p output/pad-design/stl
  openscad --backend=Manifold -o output/pad-design/stl/센서LED판.stl work/pad/pad_plate.scad
  openscad --backend=Manifold -D 'piece="pillars"' -o output/pad-design/stl/끼움기둥_10_12_15_19.stl work/pad/pad_plate.scad
  openscad -o <임시>/pad.echo work/pad/pad_plate.scad      (좌표 echo 내보내기)
  python3 work/pad/check_pad_plate.py <임시>/pad.echo
"""
import csv, re, struct, sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / 'work'))
import build_pad_layout as L          # 배치도 스크립트의 좌표를 그대로 기준으로 쓴다

TOL = 0.01


def read_verts(path):
    data = path.read_bytes()
    n = struct.unpack('<I', data[80:84])[0]
    if len(data) == 84 + 50 * n:                                   # 바이너리
        return [struct.unpack('<3f', data[84 + 50 * i + 12 + 12 * j:][:12]) for i in range(n) for j in range(3)]
    return [tuple(map(float, m)) for m in re.findall(rb'vertex\s+(\S+)\s+(\S+)\s+(\S+)', data)]  # ASCII


def bbox(path):
    v = read_verts(path)
    return len(v) // 3, [min(p[i] for p in v) for i in range(3)], [max(p[i] for p in v) for i in range(3)]


def same(a, b):
    return len(a) == len(b) and all(abs(p - q) <= TOL for u, w in zip(sorted(a), sorted(b)) for p, q in zip(u, w))


echo = {m[0]: eval(m[1]) for m in re.findall(r'ECHO: (\w+) = (\[.*\])', Path(sys.argv[1]).read_text())}

print('[2] STL 바운딩 박스 (판)')
n, lo, hi = bbox(ROOT / 'output/pad-design/stl/센서LED판.stl')
size = [h - l for l, h in zip(lo, hi)]
print(f'  삼각형 {n}, min {[round(x, 3) for x in lo]}, max {[round(x, 3) for x in hi]}, 크기 {[round(x, 3) for x in size]}')
assert abs(size[0] - 234) < TOL and abs(size[1] - 167) < TOL and abs(size[2] - 3.5) < TOL and max(size) <= 256

print('[2b] 끼움 기둥 STL')
pv = read_verts(ROOT / 'output/pad-design/stl/끼움기둥_10_12_15_19.stl')
plo = [min(p[i] for p in pv) for i in range(3)]; phi = [max(p[i] for p in pv) for i in range(3)]
psize = [h - l for l, h in zip(plo, phi)]
print(f'  삼각형 {len(pv) // 3}, min {[round(x, 3) for x in plo]}, max {[round(x, 3) for x in phi]}, 크기 {[round(x, 3) for x in psize]}')
cells = {(round(x / 12), round(y / 12)) for x, y, z in pv}   # pad_plate.scad pillars()의 12 mm 격자(4행 × 6열)로 개수 확인
print(f'  기둥 개수(격자 칸): {len(cells)}개')
assert len(cells) == 24 and max(psize) <= 256

print('[3] 좌표 대조 (오차 0.01 이내)')
rows = list(csv.DictReader(open(ROOT / 'output/pad-layout/구멍_좌표.csv', encoding='utf-8-sig')))
for kind, key in (('센서', 'SENSORS'), ('기둥', 'MOUNTS'), ('배선', 'WIRES')):
    ref = [(float(r['x_mm']), float(r['y_mm'])) for r in rows if r['종류'] == kind]
    ok = same(ref, [tuple(p) for p in echo[key]])
    print(f'  {kind}: CSV {len(ref)}개 vs SCAD {len(echo[key])}개 → {"일치" if ok else "불일치"}')
    assert ok
ok = same(L.ridges, [tuple(r) for r in echo['RIDGES']])
print(f'  안내 턱: 배치 스크립트 {len(L.ridges)}개 vs SCAD {len(echo["RIDGES"])}개 → {"일치" if ok else "불일치"}')
assert ok
print('통과')
