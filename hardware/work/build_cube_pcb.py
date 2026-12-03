"""큐브 A2 PCB 주문 묶음을 만든다(공통 흐름 work/build_pcb.py a2와 같음, 문서·조립 가이드가 부르는 이름이라 남긴다).
실행: hardware 폴더에서 python3 -B work/build_cube_pcb.py [출력 폴더(기본 output/cube-pcb)]"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work import build_pcb


def main(out=None):
    return build_pcb.main('a2', out)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
