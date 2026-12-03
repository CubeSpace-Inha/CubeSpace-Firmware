"""CUBE SPACE 큐브 CB-35 Rev E 제작 자료 생성.

실행(프로젝트 루트에서):
  work/.venv-cad/bin/python work/build_cube_design.py
산출물: output/cube-design/ (stl/, stl/L40/, 도면 PDF, A2 실장표·배선표 CSV)
치수를 바꾸려면 work/cube/params.py를 고치고 다시 실행한다.
"""
import sys, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from work.cube.params import P
from work.cube import perfboard, enclosure, drawings

OUT = ROOT / 'output/cube-design'

def main():
    r = subprocess.run([sys.executable, '-m', 'pytest', str(ROOT / 'work/cube/tests'), '-q'], cwd=ROOT)
    if r.returncode:
        sys.exit('검사 실패: 산출물을 만들지 않았습니다.')
    p = P()
    for name, v in p.check().items():
        print(f'  {name}: {v:.2f}')
    perfboard.write_csv(OUT)
    enclosure.export_all(p, OUT / 'stl')
    enclosure.export_all(P(L=40.0), OUT / 'stl/L40')
    drawings.build_pdf(p, OUT / 'CUBE_SPACE_큐브_도면_RevE.pdf')
    print('완료:', OUT)

if __name__ == '__main__':
    main()
