"""기판 PCB 주문 묶음을 만든다: 배치 명세 JSON(기판별 write_spec) → KiCad 보드·배선·DRC(boards/pcb_kicad.py, KiCad 파이썬의
pcbnew) → kicad-cli로 Gerber·드릴·1:1 PDF → zip. DRC 오류나 미연결이 하나라도 있으면 zip을 만들지 않고 0이 아닌 값으로 끝난다.
실행: hardware 폴더에서 python3 -B work/build_pcb.py <기판(BOARDS)> [출력 폴더(기본 BOARDS의 폴더)]"""
from pathlib import Path
import importlib, json, os, subprocess, sys, tempfile, zipfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work.boards import pcbspec
from work.cube import a2pcb
from work.dock import pcb as dock_pcb

K = Path('/Applications/KiCad/KiCad.app/Contents')
CLI = K / 'MacOS' / 'kicad-cli'
KPY = K / 'Frameworks' / 'Python.framework' / 'Versions' / '3.9' / 'bin' / 'python3'
FOOTPRINTS = K / 'SharedSupport' / 'footprints'
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'output'
GERBER_LAYERS = 'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts'
# 1:1 PDF 배율. 꼭 1이면 KiCad가 보드를 종이 왼쪽 위 (0, 0)에 그려 인쇄 여백에 잘린다. 1이 아니면 종이 가운데로 옮기므로
# 1에서 1 ppm 다르게 준다(30 mm 판에서 0.00003 mm)
PDF_SCALE = '1.000001'
# 1:1 PDF 층. Fab 층에는 모든 부품·전선 패드 이름이 있다(실크에서 숨긴 이름 포함, 기판에는 인쇄되지 않음)
PDF_LAYERS = {'top': 'F.Cu,F.Silkscreen,F.Fab,Edge.Cuts', 'bottom': 'B.Cu,B.Silkscreen,B.Fab,Edge.Cuts'}
# 기판 → 명세 쓰기(경로 하나를 받음), 기본 출력 폴더, 명세 파일 이름, 1:1 PDF 이름(앞·뒤)
BOARDS = {
    'a2': {'write_spec': a2pcb.write_spec, 'out': OUT / 'cube-pcb', 'spec': 'a2pcb_spec.json',
           'pdf': {'top': 'a2_top_1to1.pdf', 'bottom': 'a2_bottom_1to1.pdf'}},
    'dock-pogo': {'write_spec': lambda path: dock_pcb.write_spec('dock-pogo', path), 'out': OUT / 'dock-pcb' / 'pogo',
                  'spec': 'dock_pogo_spec.json', 'pdf': {'top': 'dock_pogo_top_1to1.pdf', 'bottom': 'dock_pogo_bottom_1to1.pdf'}},
}


def _lazy(module):
    """기판 모듈을 쓸 때 불러온다(기판마다 따로 만든 모듈이 아직 없어도 다른 기판 빌드는 돈다)."""
    return lambda path: importlib.import_module(module).write_spec(path)


for _b, _m, _d in (('pad-ctrl', 'work.pad.pcb_ctrl', OUT / 'pad-pcb' / 'ctrl'), ('pad-data', 'work.pad.pcb_data', OUT / 'pad-pcb' / 'data'),
                   ('pad-input', 'work.pad.pcb_input', OUT / 'pad-pcb' / 'input'),
                   ('dock-input', 'work.dock.pcb_input', OUT / 'dock-pcb' / 'input')):
    _n = _b.replace('-', '_')
    BOARDS[_b] = {'write_spec': _lazy(_m), 'out': _d, 'spec': _n + '_spec.json',
                  'pdf': {'top': _n + '_top_1to1.pdf', 'bottom': _n + '_bottom_1to1.pdf'}}


def kicad_env():
    """KiCad 설정 폴더를 임시 폴더로(기본 설정 폴더는 샌드박스 밖)."""
    return {**os.environ, 'KICAD_CONFIG_HOME': os.environ.get('KICAD_CONFIG_HOME') or str(Path(tempfile.gettempdir()) / 'kicadcfg')}


def cli(*args):
    return subprocess.run([str(CLI), 'pcb', *args], env=kicad_env(), capture_output=True, text=True)


def main(board, out=None):
    cfg = BOARDS[board]
    out = Path(out or cfg['out'])
    out.mkdir(parents=True, exist_ok=True)
    spec = out / cfg['spec']
    cfg['write_spec'](spec)
    s = json.loads(spec.read_text(encoding='utf-8'))
    pcbspec.validate(s)
    for f in (s['zip'], 'drc.json'):
        (out / f).unlink(missing_ok=True)
    r = subprocess.run([str(KPY), '-B', str(HERE / 'boards' / 'pcb_kicad.py'), str(spec), str(out), str(FOOTPRINTS)],
                       env={**kicad_env(), 'PYTHONDONTWRITEBYTECODE': '1'})
    if r.returncode:
        return r.returncode
    pcb = str(out / (s['name'] + '.kicad_pcb'))
    d = json.loads((out / 'drc.json').read_text(encoding='utf-8'))
    if d['violations'] or d['unconnected_items']:
        for v in d['violations'] + d['unconnected_items']:
            print(' ', v['type'], v['description'], [i['description'] for i in v['items']])
        return 1
    g = out / 'gerbers'
    for f in g.glob('*'):
        if f.is_file():                          # 폴더(다른 도구가 만든 것)는 두고 지난 파일만 지운다
            f.unlink()
    # 비도금 구멍이 있는 기판은 PTH·NPTH 드릴 파일을 따로(업체가 도금 여부를 파일로 가름). 없는 기판(A2)은 지금처럼 하나
    npth = any(c['drill'] is not None and c['w'] <= c['drill'] for p in s['parts'] for c in p['custom'] or [])
    steps = [('export', 'gerbers', '--layers', GERBER_LAYERS, '-o', str(g), pcb),
             ('export', 'drill', '--format', 'excellon', '--excellon-units', 'mm', *(['--excellon-separate-th'] if npth else []),
              '-o', str(g), pcb),
             ('export', 'pdf', '--mode-single', '--scale', PDF_SCALE, '--layers', PDF_LAYERS['top'],
              '-o', str(out / cfg['pdf']['top']), pcb),
             ('export', 'pdf', '--mode-single', '--scale', PDF_SCALE, '--mirror', '--layers', PDF_LAYERS['bottom'],
              '-o', str(out / cfg['pdf']['bottom']), pcb)]
    for st in steps:
        r = cli(*st)
        if r.returncode:
            print(r.stdout, r.stderr)
            return r.returncode
    with zipfile.ZipFile(out / s['zip'], 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(g.iterdir()):
            if f.is_file():
                z.write(f, f.name)
    (out / (s['name'] + '.kicad_prl')).unlink(missing_ok=True)       # KiCad 화면 설정 파일(쓰지 않음)
    print('주문 묶음:', out / s['zip'])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
