"""조립 가이드(output/pdf/assembly-guide/START_조립가이드.html)의 기판 장을 기판 데이터와 06-기판-납땜 순서로 다시 만든다.

입력: 기판 데이터 work/cube/perfboard.py(큐브 A2), work/pad/boards.py(패드 3장), work/dock/boards.py(도크 2종),
글 기준 docs/01-하드웨어/06-기판-납땜.md(순서·방법), 01-큐브(외부 전선 상대·길이), 02-패드·03-도크(시험·하네스).
한 단계 = 부품 하나 또는 실물 전선 한 가닥. 구멍·핀·전선 번호는 모두 기판 데이터에서 꺼낸다(손으로 적지 않음).
기판마다 PCB 출력(work/build_pcb.py <기판>: output/cube-pcb/, output/pad-pcb/<ctrl|data|input>/, output/dock-pcb/<pogo|input>/)이
있으면 그 장은 PCB 판(06 2.0·3.0·4.0·5.0·6.1·6.2절의 PCB 판): 부품 하나에 한 단계, 그림은 kicad-cli로 낸 앞·뒤 그림에 이번 부품만
강조, 기판 안 전선 단계는 없음(배선이 구리. 굵은 전류 띠 위 모선은 단계로 남음), 외부 전선은 PCB 패드 이름과 보드의 이웃 패드로.
없으면 만능기판 판(06 1.1절 표와 각 절의 만능기판 판).
다른 장(먼저 이해하기·큐브 조립·LED·문제 찾기 등), 사진 목록, CSS·JS는 그대로 두고 옛 핀·구멍 문구만 고친다.
구매처 표(SHOP)는 부품_구매와_규격.csv에서 다시 만든다.

실행: hardware 폴더에서 PYTHONDONTWRITEBYTECODE=1 python3 -B work/build_guide_boards.py
처음 실행 때 원래 단계(STEPS)를 work/guide/steps_base.json, 사진 연결을 photos_base.json에 한 번 저장하고, 그 뒤로는 늘 그 파일에서 만든다.
단계 그림은 output/pdf/assembly-guide/drawings/boards/NNN.svg(단계 번호)로 새로 쓴다."""
import csv, functools, html, json, math, re, sys, tempfile
from pathlib import Path

HW = Path(__file__).resolve().parents[1]
ROOT = HW.parent
sys.path.insert(0, str(HW))
from work.boards import perf, render  # noqa: E402
from work.cube import perfboard as a2, a2pcb  # noqa: E402
from work.pad import boards as pad  # noqa: E402
from work.dock import boards as dock  # noqa: E402
from work import circuit_data as cd  # noqa: E402
from work import build_pcb as pcb_build  # noqa: E402

GUIDE = HW / 'output' / 'pdf' / 'assembly-guide'
HTML = GUIDE / 'START_조립가이드.html'
DRAW_DIR = GUIDE / 'drawings' / 'boards'
SHOP_CSV = GUIDE / '부품_구매와_규격.csv'
BASE = HW / 'work' / 'guide' / 'steps_base.json'
PHOTO_BASE = HW / 'work' / 'guide' / 'photos_base.json'
DOC06 = ROOT / 'docs' / '01-하드웨어' / '06-기판-납땜.md'
LINK06 = '../../../../docs/01-하드웨어/06-기판-납땜.md'
P = perf.PITCH

BOARDS = {'cube-a2': a2.board(), 'pad-ctrl': pad.ctrl_board(), 'pad-data': pad.data_board(),
          'pad-input': pad.input_board(), 'dock-pogo': dock.pogo_board(), 'dock-input': dock.input_board()}
ORIGIN = {'pad-ctrl': pad.CTRL_ORIGIN, 'pad-data': pad.DATA_ORIGIN, 'pad-input': pad.IN_ORIGIN}
NAME = {'cube-a2': '큐브 A2', 'pad-ctrl': '패드 제어 기판', 'pad-data': '패드 데이터 기판', 'pad-input': '패드 입력 기판',
        'dock-pogo': '도크 포고 띠', 'dock-input': '도크 입력 기판'}
SCALE = {'cube-a2': 21, 'pad-ctrl': 11.5, 'pad-data': 12, 'pad-input': 19, 'dock-pogo': 28, 'dock-input': 32}
PART_OF = {n: {p.ref: p for p in b.parts} for n, b in BOARDS.items()}
ADC_GPIO = {k: int(g[4:]) for g, k in pad.ADC.items()}        # 먹스 번호 → Zero GPIO
DATA_GPIO = {i: int(g[4:]) for g, i in pad.DATA.items()}       # LED 체인 → Zero GPIO

CH = {k: f'{k:02d} {t}' for k, t in [(2, 'A2 만들기'), (3, 'A2 내부 전선'), (4, '큐브 보완 회로'), (5, '큐브 외부 전선'),
                                      (6, '큐브 시험과 조립'), (7, '패드 센서·먹스'), (8, '패드 제어 기판'), (9, '패드 데이터 기판'),
                                      (10, '패드 입력 기판'), (11, '기판 사이 연결'), (12, 'LED 줄 배선'), (13, '패드 조립'),
                                      (14, '충전 도크'), (15, '확인과 문제 찾기')]}

# 기판 → work/build_pcb.py의 기판 이름. 그 출력 폴더에 명세·보드·패드 표가 있으면 그 기판은 PCB 판
PCB_OF = {'cube-a2': 'a2', 'pad-ctrl': 'pad-ctrl', 'pad-data': 'pad-data', 'pad-input': 'pad-input',
          'dock-pogo': 'dock-pogo', 'dock-input': 'dock-input'}


def load_pcb(name):
    cfg = pcb_build.BOARDS[PCB_OF[name]]
    if not (cfg['out'] / cfg['spec']).is_file():
        return None
    s = json.loads((cfg['out'] / cfg['spec']).read_text(encoding='utf-8'))
    stem = s.get('name', 'a2')                                  # 커밋된 A2 명세(v1)에는 이름이 없다
    board, pads = cfg['out'] / f'{stem}.kicad_pcb', cfg['out'] / f'{stem}_pads.json'
    if not (board.is_file() and pads.is_file()):
        return None
    return {'spec': s, 'part': {p['ref']: p for p in s['parts']}, 'wire': {w['ref']: w for w in s['wires']},
            'pads': json.loads(pads.read_text(encoding='utf-8')),     # 'R9.2' → 넷·중심 x·y·가로·세로(보드에서 읽음)
            'board': board, 'pdf': cfg['pdf']}


PCBS = {n: x for n in PCB_OF if (x := load_pcb(n))}
PCB = 'cube-a2' in PCBS
PCB_DIR = pcb_build.BOARDS['a2']['out']
PCB_SPEC, PCB_PART, PCB_WIRE, PCB_PADS = (PCBS.get('cube-a2', {}).get(k, {}) for k in ('spec', 'part', 'wire', 'pads'))


def pn(name):
    """단계 그림의 PCB 판 이름(BOARDS의 만능기판 판과 따로)."""
    return name + '-pcb'


PANEL = {pn(n): n for n in PCB_OF}
PCB_NAME = pn('cube-a2')
SIDE = {'F': '윗면', 'B': '아랫면'}
PCB_FACE = {'F': '윗면(충전 모듈 쪽) · 위에서 본 모습', 'B': '아랫면(뚜껑 쪽) · 아래에서 본 모습(윗면 그림과 좌우 거울상)'}


# ---------------------------------------------------------------- 데이터 도우미
def nets(name):
    b = BOARDS[name]
    net_of = {m: n for n, ms in b.nets.items() for m in ms}
    hole_net = {}
    for p in b.parts:
        for n, x in p.pins.items():
            hole_net.setdefault(x, net_of.get(perf.pin_name(p, n)))
    return net_of, hole_net


NET_OF = {n: nets(n)[0] for n in BOARDS}
HOLE_NET = {n: nets(n)[1] for n in BOARDS}


def josa(word, a, b):
    """받침이 있으면 a(을·이·과), 없으면 b(를·가·와)."""
    c = word.rstrip(')').strip()[-1:]
    if '가' <= c <= '힣':
        return word + (a if (ord(c) - 0xAC00) % 28 else b)
    return word + (a if c in '013678LMNR' else b)


def fshort(name, f):
    return BOARDS[name].face_names[f].split('(')[0].strip()


def other(f):
    return 'B' if f == 'A' else 'A'


def near_other_nets(name, holes):
    """holes의 가로·세로 이웃 중 다른 넷 구멍(납 다리 검사 대상)."""
    hn, hs, out = HOLE_NET[name], set(holes), []
    for x in holes:
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            y = (x[0] + d[0], x[1] + d[1])
            if y in hn and y not in hs and hn[y] != hn.get(x) and y not in out:
                out.append(y)
    return out[:6]


def passed_holes(name, w):
    """피복선 경로가 위로 지나가는 구멍(끝 제외). 납땜하지 않는다."""
    b, ends, out = BOARDS[name], {w.path[0], w.path[-1]}, []
    for s, t in perf.segments(w):
        for c in range(b.cols):
            for r in range(b.rows):
                if (c, r) not in ends and (c, r) not in out and perf._seg_point(s, t, perf.hole_mm((c, r))) < 0.05:
                    out.append((c, r))
    return out


def via_holes(name):
    return {p.pins[''] for p in BOARDS[name].parts if p.pkg == 'VIA'}


def via_chains(name):
    """통과 구멍으로 이어진 피복선 표 줄들(한 가닥). 표에서 연달아 있고 방향이 이어진다."""
    b, vias, chains, used = BOARDS[name], via_holes(name), [], set()
    for i, w in enumerate(b.wires):
        if i in used or w.path[0] in vias or w.path[-1] not in vias:
            continue
        ch = [i]
        while b.wires[ch[-1]].path[-1] in vias:
            j = ch[-1] + 1
            assert b.wires[j].path[0] == b.wires[ch[-1]].path[-1], (name, j)
            ch.append(j)
        chains.append(ch)
        used |= set(ch)
    assert all(i in used for i, w in enumerate(b.wires) if {w.path[0], w.path[-1]} & vias), name
    return chains


def bridge_runs(name, idxs):
    """같은 넷·같은 면·한 줄로 이어진 맨선(가로·세로)은 한 가닥으로 묶는다. 대각 맨선은 따로."""
    b, groups = BOARDS[name], {}
    for i in idxs:
        w = b.wires[i]
        if w.kind != 'bridge':
            groups[('one', i)] = [i]
            continue
        (c0, r0), (c1, r1) = w.path
        groups.setdefault((w.net, w.face, 'h', r0) if r0 == r1 else (w.net, w.face, 'v', c0), []).append(i)
    runs = []
    for ii in groups.values():
        comps = []
        for i in sorted(ii):
            hs = set(b.wires[i].path)
            hit = [c for c in comps if c[1] & hs]
            new = ([i], set(hs))
            for c in hit:
                new[0].extend(c[0])
                new[1].update(c[1])
                comps.remove(c)
            comps.append(new)
        runs += [sorted(c[0]) for c in comps]
    return sorted(runs, key=min)


CROSS = {}
for _n, _b in BOARDS.items():
    CROSS[_n] = {}
    for _x, _y in perf.crossings(_b):
        _i, _j = _b.wires.index(_x), _b.wires.index(_y)
        CROSS[_n].setdefault(_i, []).append(_j)
        CROSS[_n].setdefault(_j, []).append(_i)


def nums(ns):
    """표 번호 목록을 '1~3·7' 꼴로."""
    ns, out, i = sorted(ns), [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        out.append(f'{ns[i]}~{ns[j]}' if j - i >= 2 else '·'.join(str(n) for n in ns[i:j + 1]))
        i = j + 1
    return '·'.join(out)


def pt(x):
    return f'({x[0]:g},{x[1]:g})'


def toward_text(d):
    return {(1, 0): '열 번호가 커지는 쪽', (-1, 0): '열 번호가 작아지는 쪽', (0, 1): '행 번호가 커지는 쪽',
            (0, -1): '행 번호가 작아지는 쪽'}[d]


def sign(v):
    return (v > 1e-9) - (v < -1e-9)


# ---------------------------------------------------------------- 단계 만들기
class St:
    """생성 단계 하나. 글 속 구멍은 H()로 적어 기판별로 기록한다(시험이 구멍이 실제로 있는지 본다)."""

    def __init__(self, ch, title, status='연결 안내'):
        self.d = {'ch': CH[ch], 'title': title, 'scene': 'board', 'prepare': '', 'todo': [], 'why': '', 'check': '',
                  'note': '', 'status': status, 'args': {}, 'id': 0, 'page': None, 'source': LINK06, 'drawing': ''}
        self.items, self.holes, self.removed, self.panels, self.photos = {}, {}, {}, [], []
        self.pcb = {}                                           # 기판 → 이 단계에서 붙이는 PCB 부품·띠(그림에 강조)

    def P(self, name, *refs):
        self.pcb.setdefault(name, []).extend(refs)

    def H(self, name, x):
        assert float(x[0]).is_integer() and float(x[1]).is_integer(), x
        x = (int(x[0]), int(x[1]))
        self.holes.setdefault(name, set()).add(x)
        return f'({x[0]},{x[1]})'

    def R(self, name, xs):
        """깎아 없애거나 넓히는 구멍(기판 데이터의 removed)."""
        self.removed.setdefault(name, set()).update(xs)
        return '·'.join(f'({x[0]},{x[1]})' for x in xs)

    def HL(self, name, xs, sep='·'):
        return sep.join(self.H(name, x) for x in xs)

    def path(self, name, w):
        return ' → '.join(self.H(name, x) if float(x[0]).is_integer() and float(x[1]).is_integer() else pt(x) for x in w.path)

    def take(self, name, parts=(), wires=()):
        it = self.items.setdefault(name, {'parts': [], 'wires': []})
        it['parts'] += list(parts)
        it['wires'] += list(wires)

    def panel(self, name, face, parts=None, wires=None, marks=()):
        """parts·wires가 None이면 이 단계에서 넣는 것(items)을 강조한다."""
        self.panels.append([name, face, parts, wires, list(marks)])

    def set(self, prepare='', todo=(), why='', check='', note=''):
        self.d.update(prepare=prepare, todo=[t for t in todo if t], why=why, check=check, note=note)
        return self


def finish(st):
    d = st.d
    boards = {}
    for n in list(st.items) + list(st.holes) + list(st.removed):
        it = st.items.get(n, {'parts': [], 'wires': []})
        boards[n] = {'parts': list(it['parts']), 'wires': [i + 1 for i in it['wires']],
                     'holes': sorted([list(x) for x in st.holes.get(n, ())])}
        if n in st.removed:
            boards[n]['removed'] = sorted([list(x) for x in st.removed[n]])
    d['args'] = {'boards': boards}
    pcbs = list(dict.fromkeys(list(st.pcb) + [PANEL[n] for n, *_ in st.panels if n in PANEL]))
    if pcbs:                                                    # 그림에 쓴 PCB 판마다 그 단계의 PCB 명세 부품(띠·전선 패드는 그림에만)
        d['args']['pcb'] = {n: {'parts': [r for r in st.pcb.get(n, []) if r in PCBS[n]['part']],
                                'strips': [r for r in st.pcb.get(n, []) if r.startswith('STRIP_')]} for n in pcbs}
    d['_st'] = st
    return d


# 부품 설명
PKG_NAME = {'0805': '0805 칩', '1210': '1210 칩 콘덴서', 'SOD123': 'SOD-123 다이오드', 'SOD123W': 'SOD-123W 다이오드', 'SOT23-ON': 'SOT-23 NPN 트랜지스터',
            'SOT23-AO': 'SOT-23 P-MOSFET', 'R-1/4W': '1/4 W 저항(다리 있음)', 'R-SMALL': '작은 1/4 W 저항(다리 있음)',
            'DO-41': 'DO-41 다이오드(다리 있음)', 'LED3': '3 mm IR LED', 'TO92-FLAT': 'TO-92 트랜지스터(눕힘)', 'DIP': 'DIP-14 IC(소켓 없이)'}
ROLE = {  # 01-큐브 2절, 02-패드 3~6절의 역할을 쉬운 말로
    'D2': '도크에서 들어오는 + 전류의 방향을 정합니다(역극성 보호).',
    'R4': '배터리 전압을 읽기 위한 위쪽 분압 저항입니다. R5와 함께 전압을 1/3로 낮춥니다(4.2 V → 1.4 V).',
    'R5': '배터리 전압을 읽기 위한 아래쪽 분압 저항입니다. 한쪽은 GND입니다.',
    'C2': '배터리 전압 입력의 흔들림을 줄입니다. 세라믹이라 극성이 없습니다.',
    'R1': 'IR LED로 흐르는 전류를 제한합니다. 47 Ω이며 47 kΩ와 다릅니다.',
    'D1': '큐브 아래로 IR 빛을 보냅니다. A가 + 쪽, K가 Q1 쪽입니다. Vishay 도면의 C는 여기서 K를 뜻합니다.',
    'Q1': 'GPIO1 명령으로 IR LED를 켜는 스위치입니다.',
    'R8': '바닥 스위치가 열렸을 때 GPIO2를 HIGH로 유지합니다.',
    'R2': 'Q1의 B로 들어가는 전류를 제한합니다.',
    'R3': '명령이 없을 때 Q1이 꺼지게 합니다.',
    'C1': '바닥 스위치 입력의 짧은 잡음을 줄입니다.',
    'Q2': '배터리 전원을 Matrix에 공급하거나 끊는 전원 문입니다. AO3401A의 1=G, 2=S, 3=D입니다.',
    'R9': '기본 상태에서 Q2가 꺼지게 합니다.',
    'D3': '옆면 버튼을 누르면 Q2를 켜는 경로입니다. 띠 K는 버튼 쪽입니다.',
    'D5': '버튼과 GPIO7 읽기 신호를 연결합니다. 띠 K는 버튼 쪽입니다.',
    'Q3': 'GPIO6 신호나 도크 펄스로 Q2를 켜 둡니다. MMBT3904의 1=B, 2=E, 3=C입니다.',
    'R10': 'Q3의 B에 들어가는 전류를 제한합니다.',
    'R11': '전원 유지 신호가 없을 때 Q3가 꺼지도록 합니다.',
    'D4': 'Q3 베이스에 걸리는 음전압을 제한합니다.',
    'R12': '도크를 올리는 순간의 짧은 펄스를 Q3에 전달합니다.',
    'C3': '도크가 연결되는 순간에만 켜지는 펄스를 만듭니다. 무극성 세라믹입니다.',
    'Q4': '도크 5 V를 GPIO5가 읽을 LOW 신호로 바꿉니다. MMBT3904의 1=B, 2=E, 3=C입니다.',
    'R13': '도크 5 V에서 Q4의 B로 들어가는 전류를 제한합니다.',
    'R14': '도크가 없을 때 Q4가 꺼져 있게 합니다.',
    'R15': '도크가 없을 때 GPIO5를 3.3 V HIGH로 유지합니다.',
    'D6': 'GPIO6의 전원 유지 신호를 R10으로만 보내고, 꺼진 Matrix의 GPIO6으로 도크 펄스가 거꾸로 흐르지 않게 막습니다.',
    'C4': 'BLE 송신과 LED 점등이 겹칠 때의 순간 전류를 받아 Matrix 전압이 떨어지는 것을 줄입니다. 세라믹이라 방향이 없습니다.',
    'RL': '먹스 M{k}의 빛 전류를 전압으로 바꾸는 부하 저항(SIG–GND)입니다.',
    'CF': '먹스 M{k} 읽기선(SIG–GND)의 빠른 흔들림을 줄입니다. 방향이 없습니다.',
    'RF': 'Zero 3V3(3V3S)에서 먹스 전원 3V3M으로 가는 필터 저항입니다.',
    'RA3': 'ADAPTER_N(GPIO38)을 3.3 V로 올려 두는 풀업입니다. 어댑터가 있으면 Q-P1이 LOW로 내립니다.',
    'C-MB': '먹스 전원 3V3M의 큰 저장 콘덴서입니다. 극성이 있습니다.',
    'C-MF': '먹스 전원 3V3M의 빠른 흔들림을 받습니다. 방향이 없습니다.',
    'RP': 'Zero가 꺼져 있을 때 버퍼 입력(체인 {k})을 LOW로 붙잡는 풀다운입니다.',
    'RD': '버퍼 출력과 첫 LED DIN 사이의 직렬 저항(체인 {k})입니다.',
    'RPD': '버퍼가 꺼져 있을 때 첫 DIN(체인 {k})을 GND로 붙잡습니다.',
    'U-P2': 'Zero의 3.3 V 명령을 LED가 받을 5 V로 바꾸는 4통로 버퍼입니다. OE 네 핀은 OE_N 하나로 묶입니다.',
    'C-U2': '버퍼 전원(14번–7번) 바로 옆의 바이패스 콘덴서입니다. 방향이 없습니다.',
    'Q-P1': '어댑터 감지: +5V_LED가 있으면 켜져 ADAPTER_N(GPIO38)을 LOW로 만듭니다.',
    'Q-P2': '출력 허용: LED_EN(GPIO17)이 HIGH면 켜져 OE_N을 LOW로 내립니다.',
    'RA1': '+5V_LED에서 Q-P1 베이스로 가는 저항입니다.',
    'RA2': 'Q-P1 베이스–GND 저항입니다.',
    'RE1': 'LED_EN(GPIO17)에서 Q-P2 베이스로 가는 저항입니다.',
    'RE2': 'Q-P2 베이스–GND 저항입니다. Zero가 꺼져 있으면 Q-P2를 끕니다.',
    'RE3': 'OE_N을 +5V_LED로 올려 두는 풀업입니다. 기본은 버퍼 출력 꺼짐입니다.',
    'R_G': 'Q-P3 게이트와 OE_N 사이 저항입니다. 켤 때 천천히 올립니다.',
    'R_G4': 'Q-P4 게이트–GND 저항입니다.',
    'RB': '어댑터를 뺀 뒤 +5V_LED를 방전합니다.',
    'Q-P4': '어댑터 입력의 역극성 보호 FET입니다. D(5~8) = 어댑터 +, S(1~3) = +5V_LED, G(4)는 R_G4로 GND.',
    'Q-P3': 'LED 전원 차단 FET입니다. S = +5V_LED, D = +5V_STRIP, G는 R_G를 거쳐 OE_N.',
}


def role(ref):
    if ref in ROLE:
        return ROLE[ref]
    m = re.match(r'([A-Z_-]+?)(\d+)$', ref)
    return ROLE.get(m.group(1), '').format(k=m.group(2)) if m else ''


def pin_label(p, n):
    k = perf.PKG.get(p.pkg, {}).get('kind')
    if p.pkg in ('SOD123', 'DO-41'):
        return 'K(띠)' if n == 'K' else 'A'
    if k == 'sot':
        return f'{list(p.pins).index(n) + 1}번 {n}'
    if n == '-':
        return '−(띠)'
    if p.pkg == 'DIP':
        return f'{n}번'
    if p.note == '1212':
        return 'G(4번)' if n == 'G' else f'{n[1:]}번'
    if n in ('1', '2', ''):
        return ''
    return n


def limit_text(name, p):
    b = BOARDS[name]
    for f, kind, r, hgt in perf.footprints(p):
        if kind == 'body':
            return f'몸체 높이 {hgt:g} mm ≤ 한도 {perf.limit_at(b, f, r):g} mm({fshort(name, f)})'
    return ''


def flat_dir(p):
    """눕힌 부품의 몸체가 다리 줄에서 어느 쪽으로 놓이는가."""
    hs = list(p.pins.values())
    mc, mr = sum(h[0] for h in hs) / len(hs), sum(h[1] for h in hs) / len(hs)
    c0, r0, c1, r1 = p.box
    bc, br = (c0 + c1) / 2, (r0 + r1) / 2
    d = (sign(bc - mc), 0) if abs(bc - mc) > abs(br - mr) else (0, sign(br - mr))
    return toward_text(d)


def part_desc(p):
    if p.pkg == 'FLAT':
        return '삼영 KMG 전해 콘덴서(다리 꺾어 눕힘)' if '+' in p.pins else 'TDK FG18 세라믹 콘덴서(다리 꺾어 눕힘)'
    return PKG_NAME.get(p.pkg, p.pkg) + ((' 콘덴서' if p.ref.startswith('C') else ' 저항') if p.pkg == '0805' else '')


def part_step(ch, name, ref, extra=(), note=''):
    b, p = BOARDS[name], PART_OF[name][ref]
    st = St(ch, f'{ref} {p.value} 붙이기 · {fshort(name, p.face)}')
    st.take(name, [ref])
    st.panel(name, p.face)
    fs, fo = fshort(name, p.face), fshort(name, other(p.face))
    kind = perf.PKG.get(p.pkg, {}).get('kind', 'module')
    desc = part_desc(p)
    pins = [(pin_label(p, n), x) for n, x in p.pins.items()]
    prep = f'{ref} {p.value} · {desc} · {fs} · ' + ', '.join((f'{lab} → ' if lab else '') + st.H(name, x) for lab, x in pins)
    todo = []
    hs = list(p.pins.values())
    if kind in ('chip', 'sod'):
        a, c = hs
        todo.append(f'{fs}이 위로 오게 기판을 놓습니다. 그림은 이 면을 바깥에서 본 모습입니다.')
        todo.append(f'{st.H(name, a)} 패드에 납을 조금 올리고, 부품을 핀셋으로 이웃한 두 패드 {st.H(name, a)}·{st.H(name, c)} 사이에 '
                    '대어 그 납을 녹여 한쪽을 붙인 뒤 다른 쪽을 납땜합니다.')
        if kind == 'sod':
            todo.append(f'몸체 띠 쪽이 K(캐소드)입니다. K를 {st.H(name, p.pins["K"])}, A를 {st.H(name, p.pins["A"])}에 둡니다.')
    elif kind == 'sot':
        (n1, h1), (n2, h2), (n3, h3) = list(p.pins.items())
        _, _, cands = perf.sot_geometry(p)
        opp = cands[1] if h3 == cands[0] else cands[0]
        d = toward_text((sign(h3[0] - opp[0]), sign(h3[1] - opp[1])))
        same = HOLE_NET[name].get(opp)
        why_ok = f'같은 넷({same})이라' if same == HOLE_NET[name].get(h3) else '빈 패드(그림의 빨간 ×)라'
        todo.append(f'{fs}이 위로 오게 기판을 놓습니다. 그림의 몸체 방향을 그대로 따릅니다(위에서 볼 때 1번 왼쪽 아래, 2번 오른쪽 아래, 3번 위).')
        todo.append(f'1번 {n1}·2번 {n2} 다리를 이웃한 {st.H(name, h1)}·{st.H(name, h2)} 패드에 걸칩니다. 3번 {n3} 다리는 옆 줄 '
                    f'{st.H(name, cands[0])}·{st.H(name, cands[1])} 두 패드의 한가운데에 옵니다.')
        todo.append(f'몸을 3번이 갈 {st.H(name, h3)} 쪽({d})으로 0.4~0.5 mm 밀어 놓습니다. 3번이 {st.H(name, h3)}에 걸치고 '
                    f'{st.H(name, opp)}에서 떨어집니다. 0.7 mm 넘게 밀면 1·2번이 패드를 벗어납니다.')
        todo.append(f'{st.H(name, opp)} 패드는 {why_ok} 혹시 닿아도 회로가 바뀌지 않습니다. 한 다리를 먼저 붙여 자리를 잡고 나머지를 납땜합니다.')
    elif kind == 'axial':
        a, c = hs
        lay = '가로(3피치)로' if a[1] == c[1] else '세로(행 방향 3피치)로'
        todo.append(f'다리를 몸체에서 0.4 mm 이상 떨어진 곳에서 꺾어, 몸체를 {fs}에 {lay} 눕히고 {st.H(name, a)}·{st.H(name, c)}에 꽂습니다.')
        if p.pkg == 'DO-41':
            todo.append(f'몸체 띠(K)가 {st.H(name, p.pins["K"])} 쪽입니다. A는 {st.H(name, p.pins["A"])}입니다.')
        todo.append(f'{fo}에서 두 다리를 납땜하고 끝을 짧게 자릅니다. 자른 다리는 맨선 재료로 모아 둡니다.')
    elif kind == 'radial':
        todo.append(f'A → {st.H(name, p.pins["A"])}, K → {st.H(name, p.pins["K"])}. 다리 구분(A·K)은 TSAL4400 자료의 표시로 확인합니다.')
        todo.append(f'{fs}에서 꽂아 몸체가 아래(바닥 IR 구멍 쪽)를 향하게 하고, {fo}에서 납땜합니다.')
    elif p.pkg == 'TO92-FLAT':
        todo.append('다리 순서를 제조사 자료로 대조합니다(onsemi 2N3904: 1=E, 2=B, 3=C).')
        todo.append('다리를 몸체 바로 아래에서 꺾어 ' + ', '.join(f'{n} → {st.H(name, x)}' for n, x in p.pins.items())
                    + f'에 {fs}에서 꽂고, 몸체를 {flat_dir(p)}으로 눕힙니다.')
        todo.append(f'{fo}에서 세 다리를 납땜하고 끝을 짧게 자릅니다.')
    elif p.pkg == 'FLAT':
        todo.append(f'다리를 몸체 바로 아래에서 90° 꺾어, 몸체가 {flat_dir(p)}으로 눕게 합니다(세우면 높이 한도를 넘습니다).')
        if '+' in p.pins:
            todo.append(f'− 띠 쪽 다리를 {st.H(name, p.pins["-"])}, + 다리를 {st.H(name, p.pins["+"])}에 {fs}에서 꽂습니다. 극성을 다시 봅니다.')
        else:
            todo.append(f'두 다리를 {fs}에서 {st.HL(name, hs)}에 꽂습니다.')
        todo.append(f'{fo}에서 납땜하고 다리 끝을 1.0 mm 이하로 자릅니다.')
    elif p.pkg == 'DIP':
        n = len(p.pins)
        todo.append('IC 이름에 AHCT가 있는지 봅니다. 모양이 비슷한 74HC125로 바꾸지 않습니다.')
        todo.append(f'1번(몸체 홈·점 쪽)을 {st.H(name, p.pins["1"])}에 둡니다. 1~{n // 2}번이 {st.H(name, p.pins["1"])} → '
                    f'{st.H(name, p.pins[str(n // 2)])}, {n // 2 + 1}~{n}번이 {st.H(name, p.pins[str(n // 2 + 1)])} → {st.H(name, p.pins[str(n)])}입니다.')
        todo.append(f'소켓 없이 {fs}에서 꽂고 {fo}에서 14곳을 납땜한 뒤 다리 끝을 1.0 mm 이하로 자릅니다.')
    todo += list(extra)
    lim = limit_text(name, p)
    if lim:
        todo.append(lim + '.')
    nb = near_other_nets(name, hs)
    st.set(prepare=prep, todo=todo, why=role(ref),
           check=f'확대경으로 {st.HL(name, hs)}의 납땜을 봅니다. ' +
                 (f'이웃한 다른 넷 구멍({st.HL(name, nb)})과는 연속성 소리가 나지 않습니다.' if nb else '옆 패드와 납 다리가 없습니다.'),
           note=note)
    st.photos = part_photos(name, [ref])
    return finish(st)


def wire_step(ch, name, run):
    """맨선(한 가닥, 같은 줄 여러 칸 포함) 또는 피복선 하나."""
    b = BOARDS[name]
    ws = [b.wires[i] for i in run]
    w = ws[0]
    face = w.face
    fs = fshort(name, face)
    no = [i + 1 for i in run]
    if w.kind == 'ins':
        n = no[0]
        st = St(ch, f'피복선 {n}: {pt(w.path[0])} → {pt(w.path[-1])}')
        L = perf.wire_length(w)
        ps = passed_holes(name, w)
        cr = CROSS[name].get(run[0], [])
        todo = [f'AWG30 단선(피복 외경 0.6 mm 이하)을 약 {L + 4:.0f} mm 자르고 양끝 피복을 2 mm 벗깁니다.',
                f'{fs}에서 경로를 따라 구부립니다: {st.path(name, w)}. x.5 좌표는 구멍 사이 통로에서 꺾는 점이라 납땜하지 않습니다.',
                (f'경로가 위로 지나가는 구멍({st.HL(name, ps)})은 납땜하지 않습니다.' if ps else ''),
                f'양끝을 {st.H(name, w.path[0])}·{st.H(name, w.path[-1])} 패드 위에 얹어 납땜합니다.',
                (f'피복선 {"·".join(str(j + 1) for j in sorted(cr))}번과 위아래로 겹쳐 지나갑니다. 피복을 벗기지 않았으면 겹쳐도 됩니다.' if cr else '')]
        prep = f'{w.net} · AWG30 피복선 · {fs} · 경로 길이 {L:.1f} mm'
        ends = [w.path[0], w.path[-1]]
        chk = f'연속성: {st.H(name, w.path[0])}–{st.H(name, w.path[-1])} 삐 소리(1 Ω 미만). '
    else:
        holes = []
        for x in ws:
            holes += [h for h in x.path if h not in holes]
        if len(ws) > 1:
            axis = 0 if ws[0].path[0][1] == ws[0].path[1][1] else 1
            holes.sort(key=lambda h: h[axis])
            a, z = holes[0], holes[-1]
            st = St(ch, f'{"모선" if is_bar(name, run) else "맨선"} {nums(no)}: {pt(a)}–{pt(z)}')
        else:
            a, z = w.path
            st = St(ch, f'맨선 {no[0]}: {pt(a)}–{pt(z)}' + (' 대각' if w.kind == 'bare' else ''))
        bar = is_bar(name, run)
        if bar:
            prep = f'{w.net} · 모선(AWG20 단선 맨선) · {fs} · 구멍 {st.HL(name, holes)}'
            todo = [f'AWG20 단선 피복을 벗긴 맨선(또는 AWG18 피복을 벗겨 납을 먹여 굳힌 것)을 {st.H(name, a)}부터 {st.H(name, z)}까지 '
                    f'구멍 줄을 따라 {fs} 패드 위에 눕힙니다.',
                    '패드마다 납땜합니다. 구멍에 넣지 않고 패드 위에 얹습니다.',
                    '어댑터 뒤 전력 도체라 섀시 허용 9 A 이상이어야 합니다(02-패드 5.3절).' if name == 'pad-input' else '']
        elif w.kind == 'bare':
            side = [x for x in ((a[0], z[1]), (z[0], a[1])) if x not in b.removed]
            sd = '·'.join(f'{st.H(name, s)}({HOLE_NET[name].get(s) or "빈 구멍"})' for s in side)
            prep = f'{w.net} · 맨선(대각 이웃) · {fs}'
            todo = [f'저항 다리 자투리(Ø0.5~0.6)를 곧게 펴서 {st.H(name, a)}–{st.H(name, z)} 대각으로 놓고 양끝을 납땜합니다.',
                    f'옆 두 패드 {sd}에 닿지 않게 패드 중심을 지나게 합니다.']
        elif len(ws) > 1:
            prep = f'{w.net} · 맨선(가로·세로 이웃) {len(ws)}칸 · {fs} · 구멍 {st.HL(name, holes)}'
            todo = [f'{st.H(name, a)}부터 {st.H(name, z)}까지 {len(holes)}개 패드를 한 줄로 잇습니다.',
                    '저항 다리 자투리를 이웃 패드 사이마다 걸쳐 눕히고 패드마다 납땜합니다. 자투리 한 가닥을 줄 전체에 눕혀도 됩니다.']
        else:
            prep = f'{w.net} · 맨선(가로·세로 이웃) · {fs}'
            todo = [f'저항 다리 자투리(Ø0.5~0.6)를 {st.H(name, a)}–{st.H(name, z)} 두 패드에 걸쳐 눕히고 양끝을 납땜합니다.']
        ends = [a, z]
        chk = f'연속성: {st.H(name, a)}–{st.H(name, z)} 삐 소리(1 Ω 미만). '
    nb = near_other_nets(name, ends)
    if nb:
        chk += f'이웃한 다른 넷 구멍({st.HL(name, nb)})과는 소리가 나지 않습니다.'
    chk = chk.strip()
    st.take(name, wires=run)
    st.panel(name, face)
    st.set(prepare=prep, todo=todo, why=f'{w.net} 넷의 구멍을 잇습니다. 번호는 06-기판-납땜 전선 표·그림의 번호와 같습니다.', check=chk)
    st.photos = part_photos(name, [r for r in touching_parts(name, ends)])
    return finish(st)


def chain_step(ch, name, chain):
    b = BOARDS[name]
    ws = [b.wires[i] for i in chain]
    vias = {p.pins['']: p.ref for p in b.parts if p.pkg == 'VIA'}
    a, z = ws[0].path[0], ws[-1].path[-1]
    st = St(ch, f'통과 구멍 피복선 {nums([i + 1 for i in chain])}: {pt(a)} → {pt(z)}')
    L = sum(perf.wire_length(w) for w in ws)
    todo = [f'AWG30 단선(피복 외경 0.6 mm 이하) 한 가닥을 약 {L + 6:.0f} mm 자르고 양끝 피복을 2 mm 벗깁니다. 표 줄 {len(ws)}개가 이 한 가닥입니다.']
    for k, w in enumerate(ws):
        f = fshort(name, w.face)
        end = w.path[-1]
        seg = f'{f}에서 {st.path(name, w)}'
        if end in vias:
            nxt = fshort(name, ws[k + 1].face)
            todo.append(f'{seg}. 빈 구멍 {st.H(name, end)}(통과 구멍 {vias[end]})에 꿰어 {nxt}으로 넘깁니다.')
        else:
            todo.append(f'{seg}에서 끝납니다.')
    todo.append(f'양끝 {st.H(name, a)}·{st.H(name, z)}만 패드 위에 얹어 납땜합니다. 통과 구멍은 납땜하지 않습니다.')
    vs = [x for w in ws for x in (w.path[0], w.path[-1]) if x in vias]
    vs = list(dict.fromkeys(vs))
    st.take(name, parts=[vias[x] for x in vs], wires=chain)
    st.panel(name, ws[0].face)
    nb = near_other_nets(name, [a, z])
    st.set(prepare=f'{ws[0].net} · AWG30 피복선 한 가닥 · 통과 구멍 {", ".join(vias[x] for x in vs)} · 경로 길이 {L:.1f} mm',
           todo=todo, why='납땜 면에 길이 없는 구간을 부품 면으로 넘겨 지나갑니다(06-기판-납땜 1.4절).',
           check=f'연속성: {st.H(name, a)}–{st.H(name, z)} 삐 소리. 통과 구멍 {st.HL(name, vs)}에 납이 없습니다.'
                 + (f' 이웃한 다른 넷 구멍({st.HL(name, nb)})과는 소리가 나지 않습니다.' if nb else ''))
    st.photos = part_photos(name, touching_parts(name, [a, z]))
    return finish(st)


def board_wire_steps(ch, name, kinds):
    """kinds: 'bare'(맨선·모선만) | 'ins'(납땜 면 피복선, 통과 구멍 제외) | 'chain' | 'bare+ins'(번호 순으로 섞음)
    face: None이면 모든 면."""
    b = BOARDS[name]
    chains = via_chains(name)
    in_chain = {i for c in chains for i in c}
    if kinds == 'chain':
        return [chain_step(ch, name, c) for c in chains]
    sel = [i for i, w in enumerate(b.wires) if i not in in_chain]
    if kinds == 'bare':
        sel = [i for i in sel if b.wires[i].kind != 'ins']
        return [wire_step(ch, name, r) for r in bridge_runs(name, sel)]
    if kinds == 'ins':
        return [wire_step(ch, name, [i]) for i in sel if b.wires[i].kind == 'ins']
    raise ValueError(kinds)


def touching_parts(name, holes):
    hs = set(holes)
    return [p.ref for p in BOARDS[name].parts if p.pkg not in ('WIRE', 'JOINT', 'VIA') and set(p.pins.values()) & hs]


PHOTO_KEY = {'DO-41': 'schottky', 'R-SMALL': 'resistor-th', 'R-1/4W': 'resistor-th', 'LED3': 'ir', 'TO92-FLAT': 'irtransistor',
             'SOT23-AO': 'pmos', 'SOD123': 'signaldiode', '1210': 'capacitor-smd', 'SOT23-ON': 'npn', 'DIP': 'buffer'}


def part_photos(name, refs):
    out = [{'key': 'perfboard', 'ref': NAME[name]}] if name in ('cube-a2', 'dock-pogo', 'dock-input') else []
    for ref in refs[:4]:
        p = PART_OF[name][ref]
        k = PHOTO_KEY.get(p.pkg)
        if p.pkg == '0805':
            k = 'capacitor-smd' if ref.startswith('C') else 'resistor-smd'
        elif p.pkg == 'FLAT':
            k = 'capacitor-electrolytic' if '+' in p.pins else 'capacitor-th'
        elif p.ref == 'U-P1':
            k = 'zero'
        elif p.ref in ('P+', 'P-'):
            k = 'pogo'
        if k and all(o['key'] != k or o.get('ref') != ref for o in out):
            out.append({'key': k, 'ref': ref})
    return out


def K(i):
    """그대로 남기는 원래 단계(번호는 원래 222단계 기준)."""
    return {'_keep': i}


def check_steps(ch, name, cut=None):
    """06 1.1·1.2: 자르기(cut = (제목, 준비, 할 일 목록, 확인))와 자른 뒤 확인."""
    b = BOARDS[name]
    out = []
    if cut:
        title, prep, todo, chk = cut
        st = St(ch, title)
        st.panel(name, 'A', [], [])
        st.set(prepare=prep, todo=list(todo) + ['자르는 법: 마지막 구멍 줄과 다음 줄 사이를 칼로 양면 여러 번 그은 뒤 꺾고, '
                                                 '가장자리가 마지막 구멍 중심에서 1.27 mm 남게 줄로 갑니다. 바깥 구멍의 동박 링은 깎아 내지 않습니다.'],
               why='부품 자리와 전선 경로가 모두 이 구멍 번호(열, 행)로 정해져 있습니다.', check=chk)
        out.append(finish(st))
    st = St(ch, f'자른 {josa(NAME[name], "을", "를")} 납땜 전에 확인합니다')
    st.panel(name, 'A', [], [])
    flip = '열' if b.flip == 'c' else '행'
    st.set(prepare=f'{NAME[name]} {b.cols}열 × {b.rows}행 · 멀티미터 · 캘리퍼 · 다리 자투리 · AWG30 피복선',
           todo=['구멍 도금: 빈 구멍 3곳에서 같은 구멍의 양면 패드 사이 저항을 잽니다. 1 Ω 미만이어야 합니다.',
                 '패드 지름을 캘리퍼로 재서 Ø1.5 mm 이상인지 적습니다.',
                 '빈 구멍에 다리 자투리(Ø0.5~0.6)와 AWG30 피복선(외경 0.6 이하)을 넣어 봅니다. 둘 다 걸리지 않고 지나야 합니다.'
                 + (' 피복선이 안 지나면 통과 구멍을 쓰는 전선만 납땜 면으로 돌려 다시 배선해야 하니 멈추고 알립니다.' if name.startswith('pad') else ''),
                 'AWG20 선 끝이 구멍에 들어가는지 넣어 보고 기록만 합니다(굵은 선은 모두 패드 위에 얹어 납땜합니다).',
                 f'그림 읽기: {fshort(name, "A")} 그림은 그 면을 바깥에서 본 모습이고, {fshort(name, "B")} 그림은 뒤집은 모습이라 {flip} 번호가 거꾸로입니다. '
                 f'기판을 손에서 뒤집을 때도 같은 축으로 뒤집습니다.'],
           why='도금이나 구멍 크기가 다르면 납땜 면을 바꾸거나 전선을 다시 정해야 합니다. 납땜하기 전에 알아야 합니다.',
           check='도금 3곳 값, 패드 지름, 다리·피복선 통과 결과를 시험 기록표에 적었습니다.')
    out.append(finish(st))
    return out


# ---------------------------------------------------------------- 큐브 A2(02·03·04·05장)
def a2_order(pcb=False):
    """06 2절 '납땜 순서' 1~3줄(아랫면 SMD, 윗면 SMD, 아랫면 스루홀). PCB 판은 2.0절, 만능기판 판은 2.1절.
    PCB 판은 줄의 면·종류가 배치 명세와 다르면 멈춘다."""
    s = DOC06.read_text(encoding='utf-8')
    sec = s[s.index('### 2.0'):s.index('### 2.1')] if pcb else s[s.index('### 2.1'):s.index('## 3. ')]
    rows = re.findall(r'^\s+\d\. (아랫면|윗면) (SMD|스루홀): (.+)$', sec, re.M)
    assert len(rows) == 3, rows
    items = [(face, kind, re.sub(r'\(.*?\)', '', x).strip()) for face, kind, row in rows for x in row.split(',')]
    order = [r for _, _, r in items]
    if pcb:
        for face, kind, r in items:
            p = PCB_PART.get(r)
            assert not p or (SIDE[p['side']], '스루홀' if p['lib'].endswith('THT') else 'SMD') == (face, kind), (r, face, kind)
        have = list(PCB_PART)
    else:
        have = [p.ref for p in BOARDS['cube-a2'].parts if p.pkg not in ('WIRE', 'JOINT', 'VIA')]
    miss = [r for r in order if r not in have]
    if miss:
        print('경고: 06 2절 순서에 있지만 A2 데이터에 없는 부품', miss)
    return [r for r in order if r in have] + [r for r in have if r not in order]


D1_EXTRA = ['1호기는 IR-BIN(TSAL4400 10개 비교, 01-큐브 8.3절)으로 고른 것을 답니다.', 'D1 끝 높이는 지그로 6.2 mm 이하입니다(01-큐브 7절 6단계).']


def chapter_a2():
    if PCB:
        return chapter_a2_pcb()
    name, b = 'cube-a2', BOARDS['cube-a2']
    st0 = St(2, f'A2를 {b.cols}열 × {b.rows}행으로 자릅니다')
    st0.panel(name, 'A', [], [])
    rem = sorted(b.removed)
    left, right = [x for x in rem if x[0] < b.cols / 2], [x for x in rem if x[0] >= b.cols / 2]
    st0.set(prepare=f'VLT-PCB008 양면 만능기판 · {b.cols}열 × {b.rows}행 = {b.cols * P:.2f} × {b.rows * P:.2f} mm · 큐브 1대에 1장',
            todo=[f'VLT-PCB008에서 {b.cols}열 × {b.rows}행을 자릅니다. 마지막 구멍 줄과 다음 줄 사이를 칼로 양면 여러 번 그은 뒤 꺾고, '
                  '가장자리가 마지막 구멍 중심에서 1.27 mm 남게 줄로 갑니다. 바깥 구멍의 동박 링은 깎지 않습니다.',
                  f'앞 모서리 두 곳을 깎아 구멍을 없앱니다(그림의 ×): 왼쪽 {st0.R(name, left)}, 오른쪽 {st0.R(name, right)}.',
                  f'열은 왼쪽에서 0~{b.cols - 1}(큐브 X), 행은 앞에서 0~{b.rows - 1}(큐브 Y)입니다. 윗면에 앞쪽 화살표를 표시합니다.',
                  f'회색 구멍 {st0.HL(name, sorted(b.reserved))}은 뚜껑 기둥이 받치는 자리라 아랫면에 아무것도 놓지 않습니다.',
                  '윗면 붉은 영역(트레이 벽)에는 배터리 트레이 옆벽이 얹히므로 부품·전선·윗면 납땜·관통 다리를 두지 않습니다.'],
            why='부품 자리와 전선 경로가 모두 이 구멍 번호로 정해져 있습니다.',
            check=f'깎은 구멍 {len(rem)}개, 기둥 자리 {len(b.reserved)}개를 그림과 대조했습니다.')
    st0.photos = [{'key': 'perfboard', 'ref': 'A2'}]
    out = [finish(st0)] + check_steps(2, name, None)
    out[-1]['_st'].photos = [{'key': 'perfboard', 'ref': 'A2'}]
    st = St(2, '기판을 뒤집으면 열 번호가 반대입니다')
    st.panel(name, 'B', [], [])
    st.set(prepare='앞쪽 화살표를 표시한 A2',
           todo=[f'앞쪽 표시를 아래로 둔 채 좌우로 뒤집습니다. 아랫면 그림은 열이 거꾸로라 왼쪽이 {b.cols - 1}열입니다.',
                 '다리 있는 부품은 몸체를 아랫면(뚜껑 쪽)에 놓고 다리를 윗면에서 납땜합니다. SMD는 단계마다 적힌 면에 놓습니다.',
                 'SOT-23 다리 간격(1.9 mm)은 구멍 간격(2.54 mm)과 다릅니다. 구멍에 끼우지 않고 단계 글의 패드에 맞춰 놓습니다.'],
           why='윗면 그림을 아랫면에 그대로 베끼는 실수를 막습니다.',
           check='각 부품 단계 제목 끝의 면(윗면·아랫면)을 보고 기판을 그 면이 위로 오게 놓습니다.')
    st.photos = [{'key': 'perfboard', 'ref': 'A2'}]
    out.append(finish(st))
    st = St(2, '남은 조각에 Q2를 먼저 시험 납땜합니다')
    st.panel(name, 'B', ['Q2'], [])
    st.set(prepare='A2를 자르고 남은 조각 · AO3401A 1개',
           todo=['남은 조각에 AO3401A를 한 번 납땜해 SOT-23 놓는 법을 익힙니다(01-큐브 7절 4단계).',
                 '1·2번 다리는 이웃한 두 패드에, 3번 다리는 옆 줄 두 패드의 한가운데에 옵니다. 몸을 3번이 갈 패드 쪽으로 0.4~0.5 mm 밉니다.',
                 '한 다리를 먼저 붙여 자리를 잡고, 나머지 두 다리를 납땜합니다.'],
           why='A2 위의 SOT-23 세 개(Q2·Q3·Q4)는 다시 떼기 어렵습니다. 연습 조각에서 손을 맞춥니다.',
           check='확대경으로 세 다리가 각자 패드에 붙고 다른 패드와 붙지 않았습니다.')
    st.photos = [{'key': 'pmos', 'ref': 'Q2'}]
    out.append(finish(st))
    for ref in a2_order():
        out.append(part_step(2, name, ref, D1_EXTRA if ref == 'D1' else ()))
    return out


def chapter_a2_wires():
    name, b = 'cube-a2', BOARDS['cube-a2']
    nb = sum(1 for w in b.wires if w.kind != 'ins')
    ni = len(b.wires) - nb
    zone = b.zones[0]
    st = St(3, 'A2 내부 전선은 모두 윗면에 표 번호 순서로 놓습니다')
    st.panel(name, 'A', [], list(range(len(b.wires))))
    st.set(prepare=f'다리 자투리(맨선) · AWG30 단선 피복선 · 전선 {len(b.wires)}가닥(맨선 {nb}, 피복선 {ni})',
           todo=[f'전선 {len(b.wires)}가닥은 모두 윗면에 놓습니다. 번호는 06-기판-납땜 2절 전선 표, 그림의 동그라미 번호와 같습니다.',
                 '먼저 맨선(이웃 구멍끼리, 부품 다리 자투리)을 놓고, 그다음 피복선을 번호 순서로 놓습니다.',
                 '피복선 경로의 x.5 좌표는 구멍 사이 통로에서 꺾는 점이라 납땜하지 않습니다. 경로가 지나가는 구멍도 납땜하지 않습니다. 교차는 위아래 두 겹까지입니다.',
                 f'윗면 {zone[6]}(열 {zone[1]:g}~{zone[3]:g}, 행 {zone[2]:g}~{zone[4]:g})은 납땜·전선 높이 {zone[5]:g} mm 이하, 그 밖은 {b.limits["A"]:g} mm 이하입니다.'],
           why='모든 경로는 배치 검사(부품 겹침·전선 간격·교차 높이·연결)를 통과한 것입니다. 다른 길로 바꾸면 그 검사가 깨집니다.',
           check=f'맨선 재료와 피복선을 준비했고, 그림(이번 장 전선 전체)과 06 2절 전선 표의 가닥 수 {len(b.wires)}이 같습니다.')
    st.photos = [{'key': 'perfboard', 'ref': 'A2'}, {'key': 'wire'}]
    return [finish(st)] + board_wire_steps(3, name, 'bare') + board_wire_steps(3, name, 'ins')


# ---------------------------------------------------------------- PCB 판 공통(output/…-pcb/, work/build_pcb.py)
def pcb_tht(name, ref):
    x = PCBS[name]
    if ref in x['part']:
        p = x['part'][ref]
        lib = p['lib'] or ''
        return lib.endswith('THT') or lib == 'Package_DIP' or any(c['drill'] for c in p.get('custom') or [])
    return not x['wire'][ref]['smd']


def pcb_side(name, ref):
    return (PCBS[name]['part'].get(ref) or PCBS[name]['wire'][ref])['side']


def pcb_pads(name, ref):
    """패드 번호 → 패드 중심(KiCad mm). 보드에서 읽은 *_pads.json(명세의 targets는 방향·중심 맞추기용이라 패드 자리가 아님)."""
    return {n: (q['x'], q['y']) for (r, n), q in ((k.rsplit('.', 1), q) for k, q in PCBS[name]['pads'].items()) if r == ref}


def pcb_npth(name, ref, n):
    """비도금 구멍(구리 없음, 직접 만든 패드에서 w ≤ 구멍)."""
    return any(c['num'] == n and c['drill'] and c['w'] <= c['drill'] for c in PCBS[name]['part'].get(ref, {}).get('custom') or [])


def pcb_near(name, ref, face='F'):
    """외부 전선 패드 ref 둘레에서 face에 드러난 다른 넷 패드(가까운 순 6개까지). 연속성 '소리 없음' 확인 대상.
    구리 틈 1.0 mm 이하: 납이 번져 이을 수 있는 거리, 만능기판의 이웃 구멍(한 칸 2.54, 패드 Ø1.8이면 틈 0.74)보다 조금 넓게.
    패드 사각형(중심·가로·세로)과 넷은 보드에서 읽은 *_pads.json. 넷 없는 구리(1212의 고정 다리)도 넣고, 비도금 구멍은 뺀다."""
    pads = PCBS[name]['pads']
    a, out = pads[f'{ref}.1'], []
    for r in list(PCBS[name]['part']) + list(PCBS[name]['wire']):
        if r == ref or not (pcb_tht(name, r) or pcb_side(name, r) == face):
            continue
        for n in pcb_pads(name, r):
            q = pads[f'{r}.{n}']
            d = math.hypot(max(abs(q['x'] - a['x']) - (q['w'] + a['w']) / 2, 0), max(abs(q['y'] - a['y']) - (q['h'] + a['h']) / 2, 0))
            if d <= 1.0 and q['net'] != a['net'] and not pcb_npth(name, r, n):
                out.append((d, f'{r.removeprefix("J_")} 패드' if r in PCBS[name]['wire'] else f'{r} 패드 {n}'))
    return [t for _, t in sorted(out)[:6]]


def pcb_box(name, ref):
    """부품을 감싸는 상자(KiCad mm): 실제 패드 사각형들 + 여유(LED는 몸체 Ø3.6이 들게). 눕힌 부품·모듈은 몸체 자리(flat_body)까지."""
    p = PCBS[name]['part'].get(ref, {})
    qs = [PCBS[name]['pads'][f'{ref}.{n}'] for n in pcb_pads(name, ref)]
    m = 1.0 if (p.get('fp') or '').startswith('LED') else 0.6 if pcb_tht(name, ref) else 0.4
    x0, y0 = min(q['x'] - q['w'] / 2 for q in qs) - m, min(q['y'] - q['h'] / 2 for q in qs) - m
    x1, y1 = max(q['x'] + q['w'] / 2 for q in qs) + m, max(q['y'] + q['h'] / 2 for q in qs) + m
    if p.get('flat_body'):
        a, b, c, d = p['flat_body']
        x0, y0, x1, y1 = min(x0, a), min(y0, b), max(x1, c), max(y1, d)
    return x0, y0, x1, y1


def pcb_pin_labels(name, ref):
    """그림에 적을 패드 이름: 다이오드·LED 패드 1 = K, TO-92 1·2·3 = E·B·C, SOT-23 1·2·3 = 회로 1·2·3번,
    1212 다리 = SOIC-8 핀 번호(4 = G), KMG 패드 1 = +, DIP 패드 1 = 1."""
    p = PCBS[name]['part'].get(ref, {})
    fp, lib = p.get('fp') or '', p.get('lib') or ''
    if lib.startswith(('Diode_', 'LED_')):
        return {'1': 'K', '2': 'A'}
    if fp.startswith('TO-92'):
        return {'1': 'E', '2': 'B', '3': 'C'}
    if fp.startswith('SOT-23'):
        return {str(i): f'{i} {n}' for i, n in enumerate(PART_OF[name][ref].pins, 1)}
    if fp.startswith('Adafruit 1212'):
        return {n: 'G' if n == '4' else n for n in p['pads']}
    if fp.startswith('KMG'):
        return {'1': '+'}
    if lib == 'Package_DIP':
        return {'1': '1'}
    return {}


def pcb_face(name, f):
    """KiCad 면(F·B) → 기판 면 이름(A2 윗면·아랫면, 패드·도크 면 A·B 짧은 이름)."""
    return SIDE[f] if name == 'cube-a2' else fshort(name, 'A' if f == 'F' else 'B')


def pcb_at(name, ref, word='패드'):
    """외부 전선 패드의 PCB 이름(실크 이름 = J_ 뺀 것)."""
    return f'{ref.removeprefix("J_")} {word}'


def wire_at(st, name, ref, word='패드'):
    """외부 전선 자리: PCB 판이면 패드 이름, 만능기판이면 구멍 (열,행)."""
    return pcb_at(name, ref, word) if name in PCBS else st.H(name, PART_OF[name][ref].pins[''])


def wire_panel(st, name, refs, marks=()):
    """외부 전선 자리 그림: PCB 판이면 납땜 면 PCB 그림에 그 패드만, 만능기판이면 그 면 그림."""
    p = PART_OF[name][refs[0]]
    if name in PCBS:
        st.panel(pn(name), 'F' if p.face == 'A' else 'B', list(refs), [], marks)
    else:
        st.panel(name, p.face, marks=marks)


def wire_near(st, name, ref):
    """'이웃한 다른 넷 …(…)와' 또는 ''. PCB 판은 보드의 이웃 패드, 만능기판은 이웃 구멍."""
    p = PART_OF[name][ref]
    if name in PCBS:
        nb = pcb_near(name, ref, 'F' if p.face == 'A' else 'B')
        return f'이웃한 다른 넷 패드({"·".join(nb)})와' if nb else ''
    nb = near_other_nets(name, [p.pins['']])
    return f'이웃한 다른 넷 구멍({st.HL(name, nb)})과' if nb else ''


def near_text(st, name, ref):
    """PCB 판 외부 전선 패드의 '소리 없음' 확인 한 문장: '<기판> <이름> 패드: 이웃한 다른 넷 패드(…)와 …'. 이웃이 없거나
    만능기판 판이면 ''(만능기판 글은 그대로)."""
    nb = wire_near(st, name, ref) if name in PCBS else ''
    return f' {NAME[name]} {pcb_at(name, ref)}: {nb} 소리가 나지 않습니다.' if nb else ''


def plate_to_pcb(name, xy):
    """판 좌표(X, Y) → 그 기판 KiCad 좌표: 만능기판 mm = 판 − 원점, kx = 1.27 + x, ky = 1.27 + 2.54·(행 − 1) − y."""
    (ox, oy), b = ORIGIN[name], BOARDS[name]
    return 1.27 + xy[0] - ox, 1.27 + P * (b.rows - 1) - (xy[1] - oy)


# 비워 둘 자리(06 2.0절): 언제 쓰나, 왜
NC_USE = {
    'C3B': ('05-제작-시험-실측값 1.3절 C9-c(도크 펄스)가 불합격이면 C3과 같은 부품을 여기에 더합니다.',
            '도크 펄스가 모자랄 때 C3에 콘덴서를 더할 자리입니다. 구리를 바꾸지 않고 대책을 넣습니다.'),
    'D2B': ('05-제작-시험-실측값 1.3절 C6(충전)에서 충전이 끊겨 D2를 PMEG2010ER로 바꿀 때는 아랫면에서 D2(1N5819)의 두 다리를 '
            '몸체 바로 옆에서 잘라 몸체만 떼고(구멍의 납은 녹이지 않고 다리 토막은 납땜된 채 둡니다), PMEG2010ER을 여기에 붙입니다. '
            '몸체 띠(K)가 그림의 K 패드(패드 1)입니다.',
            'PMEG2010ER은 SMD라 D2 구멍에 들어가지 않아 따로 둔 자리입니다. 구리를 바꾸지 않고 대책을 넣습니다.'),
}
# A2에서 신호와 전원 구리 틈이 0.5 mm보다 좁은 자리(06 2.0절 점검): 그 부품·패드를 납땜한 뒤 납 다리를 본다
A2_TIGHT = {'D2': 'D2 패드 1(K, DOCK5V)과 바로 옆 HOLD_ISO 배선', 'R13': 'R13 패드 2(Q4_B)와 바로 옆 DOCK5V 배선',
            'J_BTN': 'BTN 패드와 바로 옆 DOCK5V 배선'}


def tight_check(ref):
    return f' 확대경: {A2_TIGHT[ref]} 사이에 납이 번지지 않았습니다(틈이 0.5 mm보다 좁은 자리, 06-기판-납땜 2.0절).' if ref in A2_TIGHT else ''


def pcb_part_step(ref, extra=()):
    p, q = PCB_PART[ref], PART_OF['cube-a2'].get(ref)
    pkg = q.pkg if q else a2pcb.SPARE[ref][0].pkg                # 만능기판에 없는 자리(비워 둘 자리)
    kind = perf.PKG.get(pkg, {}).get('kind')
    fs, tht = SIDE[p['side']], pcb_tht('cube-a2', ref)
    zone = PCB_SPEC['zones'][0]
    in_zone = any(zone['rect'][0] <= x <= zone['rect'][2] and zone['rect'][1] <= y <= zone['rect'][3]
                  for x, y in pcb_pads('cube-a2', ref).values())
    desc = PKG_NAME.get(pkg, pkg) + ((' 콘덴서' if ref.startswith('C') else ' 저항') if pkg == '0805' else '')
    st = St(2, f'{ref} 자리는 비워 둡니다 · {fs}' if p['nc'] else f'{ref} {p["value"]} 붙이기 · {fs}')
    st.P('cube-a2', ref)
    st.panel(PCB_NAME, p['side'])
    if tht:
        st.panel(PCB_NAME, 'F')                                  # 스루홀은 윗면에서 납땜
    view = f'{fs}이 위로 오게 기판을 놓습니다. 그림은 이 면을 {"위" if p["side"] == "F" else "아래"}에서 본 모습입니다.'
    solder = '윗면에서 다리를 납땜하고 끝을 짧게 자릅니다.' + (
        f' 충전 모듈 아래라 납 높이 {zone["max_h"]:g} mm 이하로 작게 합니다.' if in_zone else '')
    todo = []
    if p['nc']:
        st.set(prepare=f'{ref} · {desc} 자리 · {fs} · 자리: 그림의 주황 상자',
               todo=[f'{ref}는 {"·".join(dict.fromkeys(p["pads"].values()))}에 걸린 빈 자리입니다. 처음에는 납땜하지 않습니다.',
                     NC_USE[ref][0]],
               why=NC_USE[ref][1],
               check=f'{ref} 두 패드가 비어 있고 납이 묻지 않았습니다.')
        return finish(st)
    if kind in ('chip', 'sod'):
        todo += [view, '한쪽 패드에 납을 조금 올리고, 부품을 핀셋으로 두 패드에 걸쳐 대어 그 납을 녹여 한쪽을 붙인 뒤 다른 쪽을 납땜합니다.']
        if kind == 'sod':
            todo.append('몸체 띠 쪽이 K(캐소드)입니다. 실크의 띠 표시 쪽, 그림의 K 패드에 둡니다.')
    elif kind == 'sot':
        n1, n2, n3 = q.pins
        todo += [view, f'실크의 몸체 모양대로 놓습니다. 다리 둘이 있는 쪽이 1번 {n1}·2번 {n2}, 하나 있는 쪽이 3번 {n3}입니다(그림의 번호).',
                 '한 다리를 먼저 붙여 자리를 잡고 나머지 두 다리를 납땜합니다.']
    elif kind == 'axial':
        todo.append('다리를 몸체에서 0.4 mm 이상 떨어진 곳에서 꺾어, 몸체를 아랫면에 눕히고 두 구멍에 꽂습니다.')
        if pkg == 'DO-41':
            todo.append('몸체 띠(K)가 실크의 띠 쪽, 그림의 K 구멍입니다.')
        todo.append(solder)
    elif kind == 'radial':
        todo += ['A·K 다리 구분은 TSAL4400 자료의 표시로 확인합니다. K는 네모 패드(그림의 K)입니다.',
                 '아랫면에서 꽂아 몸체가 아래(바닥 IR 구멍 쪽)를 향하게 하고, ' + solder]
    elif pkg == 'TO92-FLAT':
        todo += ['다리 순서를 제조사 자료로 대조합니다(onsemi 2N3904: 1=E, 2=B, 3=C). 패드 1(네모)이 E, 2가 B, 3이 C입니다.',
                 '납땜 전에 멀티미터 다이오드 모드로 가운데 다리(+)에서 양쪽 다리로 0.6~0.7 V가 나오는지 봅니다. 아니면 붙이지 않고 알립니다.',
                 '다리를 몸체 바로 아래에서 꺾어 아랫면에서 세 구멍에 꽂고, 몸체를 실크 사각형 쪽(그림의 점선 몸체 자리, 큐브 +X 쪽)으로 눕힙니다. '
                 '반대로 꺾으면 이웃 부품과 겹칩니다.',
                 'onsemi 배치(자료 1·7쪽: 글씨 면을 보고 다리를 아래로 두면 왼쪽부터 E·B·C)라면 글씨가 있는 납작한 면이 기판 쪽, '
                 '둥근 등이 뚜껑 쪽입니다.',
                 '몸을 뒤집어 눕히면 E와 C가 바뀝니다. E 다리가 패드 1(네모)에 들어갔는지 다시 봅니다.', solder]
    todo += list(extra)
    lim = BOARDS['cube-a2'].limits['B'] if p['side'] == 'B' else zone['max_h'] if in_zone else BOARDS['cube-a2'].limits['A']
    todo.append(f'몸체 높이 {p["h"]:g} mm ≤ 한도 {lim:g} mm({fs}).')
    st.set(prepare=f'{ref} {p["value"]} · {desc} · {fs}' + (' · 몸체는 아랫면, 납땜은 윗면' if tht else '') + ' · 자리: 그림의 주황 상자',
           todo=todo, why=role(ref),
           check='확대경으로 ' + ('윗면 납땜이 구멍을 채웠는지' if tht else '다리마다 납땜이 패드에 붙었는지') + ' 보고, 옆 패드와 납 다리가 없습니다.'
                 + tight_check(ref))
    st.photos = [x for x in part_photos('cube-a2', [ref]) if x['key'] != 'perfboard']
    return finish(st)


def chapter_a2_pcb():
    zone = PCB_SPEC['zones'][0]
    st = St(2, 'A2 PCB의 두 면과 앞쪽을 확인합니다')
    st.panel(PCB_NAME, 'F', [], [])
    st.panel(PCB_NAME, 'B', [], [])
    st.set(prepare='A2 PCB(실크 CUBE A2 R1) 1장 · 확대경 · 핀셋 · 멀티미터',
           todo=['윗면 실크는 TOP (U1 side), 아랫면 실크는 BOTTOM입니다. 두 모서리를 깎은 쪽이 앞입니다.',
                 '윗면 그림은 위에서 본 모습이고, 아랫면 그림은 기판을 좌우로 뒤집어 아래에서 본 모습입니다. 그래서 두 그림은 좌우가 반대입니다.',
                 '부품 자리는 단계 그림의 주황 상자로 찾습니다. 실크 이름은 남의 패드·부품과 헷갈리지 않는 자리에만 있어 많이 빠져 있습니다. 이름은 그림과 1:1 PDF(a2_top_1to1.pdf·a2_bottom_1to1.pdf)로 봅니다.',
                 '순서: 아랫면 SMD → 윗면 SMD → 아랫면 스루홀. 외부 전선·캡톤·충전 모듈은 05장입니다.',
                 f'다리 있는 부품은 몸체를 아랫면에 두고 윗면에서 납땜합니다. 윗면 충전 모듈 아래는 납 높이 {zone["max_h"]:g} mm 이하입니다.'],
           why='PCB에는 구멍 번호가 없습니다. 면과 앞쪽을 먼저 맞춰야 부품을 바른 자리에 놓습니다.',
           check='깎인 모서리가 앞이고, TOP 실크가 보이는 면이 윗면입니다.')
    return [finish(st)] + [pcb_part_step(ref, D1_EXTRA if ref == 'D1' else ()) for ref in a2_order(pcb=True)]


# 01-큐브 3.1·3.2·3.3: A2 외부 전선 상대·굵기·길이. 표에 없는 패드는 일반 문구로 만든다(데이터가 바뀌어도 멈추지 않게).
A1_EDGE = ['5V', 'G', '3V3', '7', '6', '5', '4', '3', '2', '1']
EXT = {'J_5V': ('A1', '5V', 'AWG26', 80), 'J_GND': ('A1', 'G', 'AWG26', 80), 'J_3V3': ('A1', '3V3', 'AWG30', 70),
       'J_HOLD': ('A1', '6', 'AWG30', 70), 'J_BTNN': ('A1', '7', 'AWG30', 70), 'J_DOCK': ('A1', '5', 'AWG30', 70),
       'J_VBAT': ('A1', '4', 'AWG30', 70), 'J_CONTACT': ('A1', '2', 'AWG30', 70), 'J_IR': ('A1', '1', 'AWG30', 70),
       'J_BTN': ('SW2', '한쪽 단자', 'AWG30', 60), 'J_BTNGND': ('SW2', '다른 단자', 'AWG30', 60),
       'J_S1NO': ('S1', 'NO', 'AWG30', 40), 'J_S1COM': ('S1', 'COM', 'AWG30', 40),
       'J_P1': ('접점 P1', '+', 'AWG26', 40), 'J_P2': ('접점 P2', '−', 'AWG26', 40),
       'J_INP': ('U1', 'IN+', '', 35), 'J_INN': ('U1', 'IN−', '', 35), 'J_OUTP': ('U1', 'OUT+', '', 35), 'J_OUTN': ('U1', 'OUT−', '', 35)}


CUBE_NET = {'PWR_HOLD': 'A1 출력: D6를 거쳐 Q3를 켜 전원을 유지합니다.', '3V3': 'A1의 3.3 V를 IR 회로와 입력 풀업(R1·R8·R15)에 줍니다.',
            'DOCK_RAW': '도크 + 접점(P1)에서 들어오는 전원입니다.', 'VBAT': 'U1 OUT+의 배터리 전원(Q2 S)입니다.',
            'DOCK5V': 'D2를 지난 도크 5 V(U1 IN+)입니다.'}                         # 01-큐브 2·3절


def net_role(net):
    """넷 이름 → 쉬운 설명(회로 원본 circuit_data의 핀 배정·설명에서)."""
    gp = {v: k for k, v in cd.P.parts['U-P1']['pins'].items() if k.startswith('GPIO')}
    gc = {v: k for k, v in cd.C.parts['A1']['pins'].items() if k.startswith('GPIO')}
    m = re.fullmatch(r'ADC_(\d+)', net)
    if m:
        return f'먹스 M{m[1]}가 고른 센서 값입니다(Zero {gp.get(net, "")}).'
    m = re.fullmatch(r'DATA(\d+)', net)
    if m:
        return f'LED 체인 {m[1]} 명령입니다(Zero {gp.get(net, "")}).'
    m = re.fullmatch(r'LED(\d+)_IN', net)
    if m:
        return f'버퍼와 330 Ω을 지난 체인 {m[1]}의 5 V 명령입니다. 첫 LED의 DIN으로 갑니다.'
    m = re.fullmatch(r'ADDR(\d+)', net)
    if m:
        return f'먹스 주소 S{m[1]}입니다(Zero {gp.get(net, "")}).'
    d = cd.P.descriptions.get(net) or cd.C.descriptions.get(net) or CUBE_NET.get(net) or f'{net} 신호입니다.'
    g = gp.get(net) or gc.get(net)
    return d.rstrip('.') + f'({g}).' if g and g not in d else d


def chapter_a2_ext():
    name, b = 'cube-a2', BOARDS['cube-a2']
    pads = [p for p in b.parts if p.pkg == 'WIRE']
    rank = {r: k for k, r in enumerate(EXT)}
    pads.sort(key=lambda p: rank.get(p.ref, len(rank)))
    out = []

    # PCB 판이면 외부 전선 패드를 실크 이름(J_ 뺀 것)과 PCB 그림으로, 이웃 확인은 PCB 패드로. 만능기판 판은 구멍 (열,행).
    def at(st, p, word='패드'):
        return wire_at(st, name, p.ref, word)

    def near(st, p):
        return wire_near(st, name, p.ref)

    def show(st, p):
        wire_panel(st, name, [p.ref])

    def title(who, pin, p):
        return f'{who} {pin} → A2 {p.ref[2:]} 패드' if PCB else f'{who} {pin} → A2 {p.ref} {pt(p.pins[""])}'
    board_photo = [] if PCB else [{'key': 'perfboard', 'ref': 'A2'}]
    for p in [p for p in pads if p.entry]:
        hole, net = p.pins[''], NET_OF[name].get(p.ref)
        who, pin, awg, mm = EXT.get(p.ref, ('상대 부품', net, '', None))
        st = St(5, title(who, pin, p))
        lim = perf.limit_at(b, 'A', perf._sq(*perf.hole_mm(hole), 1.0))
        efs, sfs = fshort(name, p.entry), fshort(name, p.face)
        todo = [(f'{awg} 선을 {mm} mm로 자르고' if mm else '상대와 길이는 01-큐브 3절 표대로 선을 자르고') +
                f' 양끝 피복을 2 mm 벗깁니다. 선 끝에 "{p.ref[2:]}" 이름표를 붙입니다.'] + \
               (['구멍이 납으로 막혔으면(옆 SMD 패드를 먼저 납땜할 때 흘러든 납) 솔더 윅으로 걷어 낸 뒤 선을 넣습니다.'] if PCB else []) + \
               [f'A2 쪽: {efs}에서 {at(st, p, "구멍")}에 넣고 {sfs}에서 납땜한 뒤 끝을 짧게 자릅니다.'
                + (f' 이 구멍은 충전 모듈 아래라 {sfs} 납 높이 {lim:g} mm 이하로 작게 합니다.' if lim < b.limits['A'] else '')]
        if who == 'A1':
            todo.append(f'A1 쪽: LED 면을 보고 USB가 위로 오게 놓으면 왼쪽 가장자리 위에서 {A1_EDGE.index(pin) + 1}번째 패드({pin})입니다. '
                        '실크를 다시 읽고 납땜합니다. 옆 패드와 납이 붙지 않게 합니다.')
        elif who == 'SW2':
            todo.append(f'SW2 쪽: {pin}에 납땜합니다. 부품의 금속 몸체나 다른 단자와 닿지 않게 합니다.')
        elif who == 'S1':
            todo.append(f'S1 쪽: {pin} 단자에 납땜합니다. NC는 쓰지 않습니다. 먼저 테스터로 COM–NO가 눌렸을 때만 이어지는지 봅니다.')
        elif who.startswith('접점'):
            todo.append('접점 쪽: 뚜껑에 끼우기 전 M2 너트 윗면에 선 고리를 미리 납땜합니다(니켈이라 활성 플럭스, 01-큐브 2.3절).')
        nb = near(st, p)
        st.take(name, [p.ref])
        show(st, p)
        st.set(prepare=f'{awg + " " if awg else ""}{f"{mm} mm · " if mm else ""}A2 {at(st, p) if PCB else f"{p.ref} {at(st, p)}"} · {efs}에서 넣고 {sfs}에서 납땜',
               todo=todo, why=net_role(net),
               check='선을 가볍게 당겨도 빠지지 않습니다. 선 양끝 연속성이 있고, ' +
                     (f'{nb}는 소리가 나지 않습니다.' if nb else '옆 패드와 납 다리가 없습니다.') + (tight_check(p.ref) if PCB else ''))
        st.photos = [{'key': {'A1': 'matrix', 'SW2': 'button', 'S1': 'contact', 'U1': 'charger'}.get(who, 'contacts'), 'ref': who}] + board_photo
        out.append(finish(st))
    out.append(K(96))                                 # 충전 모듈 여섯 단자 구분
    laps = [p for p in pads if not p.entry]
    for p in laps:
        hole, net = p.pins[''], NET_OF[name].get(p.ref)
        who, pin, _, mm = EXT.get(p.ref, ('U1', net, '', 35))
        st = St(5, title(who, pin, p))
        nb = near(st, p)
        st.take(name, [p.ref])
        show(st, p)
        st.set(prepare=f'짧은 절연 전선 {mm} mm 이하 · A2 {at(st, p) if PCB else f"{p.ref} {at(st, p)}"} · {fshort(name, p.face)} 패드에 얹어 납땜',
               todo=[f'절연 전선을 {mm} mm 이하로 자르고 양끝 피복을 2 mm 벗깁니다(01-큐브 3.3절).',
                     f'A2 쪽 끝을 {fshort(name, p.face)} {at(st, p) if PCB else f"{at(st, p)} 패드"} 위에 얹어 납땜합니다. 구멍에 넣지 않습니다.',
                     f'{who} 쪽 끝({pin})은 캡톤·폼테이프 위에 {who}을 놓은 뒤(이 장 뒤쪽 단계) 짧게 납땜합니다.'],
               why=net_role(net) + ' 충전 모듈이 A2 바로 위에 앉아 선을 짧게 씁니다.',
               check=f'{at(st, p)} 납땜이 {nb} 이어지지 않았습니다.' if nb else f'{at(st, p)} 납땜이 옆 패드에 닿지 않았습니다.')
        st.photos = [{'key': 'charger', 'ref': 'U1'}] + board_photo
        out.append(finish(st))
    zone = b.zones[0]
    lap_holes = [p.pins[''] for p in laps]
    if PCB:                                           # 충전 모듈 구역을 판 가장자리에서 잰 mm로, 그림은 보라 점선
        z, (W, H) = PCB_SPEC['zones'][0]['rect'], (max(v) for v in zip(*PCB_SPEC['outline']))
        area = (f'왼쪽 가장자리에서 {z[0]:.1f} mm, 오른쪽에서 {W - z[2]:.1f} mm, 뒤 가장자리에서 {z[1]:.1f} mm, '
                f'앞 가장자리에서 {H - z[3]:.1f} mm 안쪽, 그림의 보라 점선')
        laps_text = f'U1 선 패드({"·".join(p.ref[2:] for p in laps)})는'

        def zone_panel(st, lab):
            st.panel(PCB_NAME, 'F', [], [], [('zone', z, lab)] + [('ring', pcb_pads(name, p.ref)['1'], '') for p in laps])
    else:
        area = f'열 {zone[1]:g}~{zone[3]:g}, 행 {zone[2]:g}~{zone[4]:g}'

        def zone_panel(st, lab):
            st.panel(name, 'A', [], [], [('zone', zone[1:5], lab)] + [('ring', x, '') for x in lap_holes])
    st = St(5, 'A2 윗면 충전 모듈 자리에 캡톤을 붙입니다')
    zone_panel(st, '캡톤')
    st.set(prepare='캡톤 테이프',
           todo=[f'충전 모듈이 앉는 윗면({area})에 캡톤을 한 겹 붙여 납땜점과 전선을 덮습니다.',
                 (laps_text if PCB else f'U1 선 패드 {st.HL(name, lap_holes)}는') + ' 덮지 않습니다.' if lap_holes else ''],
           why=f'모듈 바닥의 금속과 A2 윗면 납땜점이 닿지 않게 합니다(06-기판-납땜 {"2.0절 5단계" if PCB else "2.1절 7단계"}).',
           check='캡톤이 들뜨지 않았고 U1 선이 캡톤 밖으로 나와 있습니다.')
    st.photos = board_photo + [{'key': 'wire'}]
    out.append(finish(st))
    st = St(5, '충전 모듈 U1을 폼테이프로 붙이고 선을 납땜합니다')
    zone_panel(st, 'U1')
    st.set(prepare='개조한 U1(USB-C 제거, Rprog 10 kΩ) · 폼테이프 0.5 mm',
           todo=['캡톤 위에 폼테이프(0.5 mm)를 붙이고 U1을 얹습니다. 모듈 앞 끝이 y 8.6 mm 이상이어야 합니다(01-큐브 7절 8단계).',
                 'A2 윗면에서 올라온 선을 ' + ', '.join(f'{EXT.get(p.ref, ("", NET_OF[name].get(p.ref)))[1]} ← {at(st, p)}' for p in laps)
                 + '에 짧게 납땜합니다.',
                 '배터리(B+·B−)는 아직 잇지 않습니다.'],
           why=f'충전 모듈은 A2 바로 위에 절연해서 붙입니다(06-기판-납땜 {"2.0절 6단계" if PCB else "2.1절 8단계"}).',
           check='선마다 U1 패드–A2 패드 연속성이 있습니다. IN−와 OUT−를 외부 선으로 묶지 않았습니다.')
    st.photos = [{'key': 'charger', 'ref': 'U1'}] + board_photo
    out.append(finish(st))
    out.append(K(107))                                # 배터리 커넥터는 마지막까지 분리
    return out


# ---------------------------------------------------------------- 패드 기판 공통
def pad_part_order(name, skip=()):
    """06 3~5절 순서 원칙: SMD(SOT-23) → 저항(이름 묶음 순) → DIP → 눕힌 무극성 콘덴서 → 극성 콘덴서 → 그 밖의 부품."""
    ps = [p for p in BOARDS[name].parts if p.pkg not in ('WIRE', 'JOINT', 'VIA') and p.ref not in skip]
    pre = lambda r: re.sub(r'\d+$', '', r)
    groups = list(dict.fromkeys(pre(p.ref) for p in ps if perf.PKG.get(p.pkg, {}).get('kind') == 'axial'))
    def key(p):
        k = perf.PKG.get(p.pkg, {}).get('kind')
        if k in ('sot', 'chip', 'sod'):
            return (0, 0)
        if k == 'axial':
            return (1, groups.index(pre(p.ref)))
        if p.pkg == 'DIP':
            return (2, 0)
        if p.pkg == 'FLAT':
            return (4 if '+' in p.pins else 3, 0)
        return (5, 0)
    return [p.ref for p in sorted(ps, key=key)]          # sorted는 안정 정렬이라 같은 묶음 안은 데이터 순서


def wire_pads(name, test):
    return [p for p in BOARDS[name].parts if p.pkg == 'WIRE' and test(p)]


# ---------------------------------------------------------------- 패드·도크 PCB 판(06 3.0·4.0·5.0절, 6.1·6.2절의 PCB 판)
def mm_to_pcb(name, x, y):
    """만능기판 mm(구멍 (열,행) = 2.54 × (열, 행)) → 같은 기판 PCB의 KiCad mm(외형·자리가 같다)."""
    return 1.27 + x, 1.27 + P * (BOARDS[name].rows - 1) - y


def hole_to_pcb(name, h):
    return mm_to_pcb(name, P * h[0], P * h[1])


def pcb_intro(ch, name, todo, check):
    """PCB 판 장의 첫 단계: 두 면, 판 이름 실크, 이름 찾는 법."""
    texts = PCBS[name]['spec']['texts']
    nm = [t for t in texts if re.search(r'R1\b|BOTTOM|SOLDER', t['text'])]
    st = St(ch, f'{NAME[name]} PCB의 두 면을 확인합니다')
    st.panel(pn(name), 'F', [], [])
    st.panel(pn(name), 'B', [], [])
    fa, fb = fshort(name, 'A'), fshort(name, 'B')
    st.set(prepare=f'{NAME[name]} PCB 1장 · 확대경 · 핀셋 · 멀티미터',
           todo=['판 이름 실크: ' + ', '.join(f'{pcb_face(name, t["side"])} {t["text"]}' for t in nm) + '.',
                 f'{fa} 그림은 그 면을 바깥에서 본 모습이고, {fb} 그림은 기판을 좌우로 뒤집어 본 모습입니다. 그래서 두 그림은 좌우가 반대입니다.',
                 *todo,
                 '부품 자리는 단계 그림의 주황 상자로 찾습니다. 실크 이름은 남의 패드·부품과 헷갈리지 않는 자리에만 있어 빠진 이름이 있습니다'
                 f'(06-기판-납땜 목록). 이름은 그림과 1:1 PDF({"·".join(PCBS[name]["pdf"].values())})로 봅니다.'],
           why='PCB에는 구멍 번호가 없습니다. 면을 먼저 맞춰야 부품을 바른 자리에 놓습니다.', check=check)
    return finish(st)


def board_pcb_step(ch, name, ref, extra=(), note=''):
    """패드·도크 PCB 부품 하나: 스루홀은 몸체를 면 A(부품 면)에 두고 면 B(납땜 면)에서 납땜, SOT-23은 면 B 패드."""
    p, q = PCBS[name]['part'][ref], PART_OF[name][ref]
    face = 'A' if p['side'] == 'F' else 'B'
    fs, fo, tht = fshort(name, face), fshort(name, other(face)), pcb_tht(name, ref)
    st = St(ch, f'{ref} {p["value"]} 붙이기 · {fs}')
    st.P(name, ref)
    st.panel(pn(name), p['side'])
    solder = f'{fo}에서 납땜하고 다리 끝을 1.0 mm 이하로 자릅니다.' + (
        ' 납 덩어리를 크게 만들지 않습니다(납땜 면과 판 사이 틈 1.5 mm).' if name.startswith('pad') else '')
    todo = [f'{fs}이 위로 오게 기판을 놓습니다. 그림은 이 면을 바깥에서 본 모습입니다.']
    kind = perf.PKG.get(q.pkg, {}).get('kind')
    if kind == 'sot':
        n1, n2, n3 = q.pins
        todo += [f'실크의 몸체 모양대로 놓습니다. 다리 둘이 있는 쪽이 1번 {n1}·2번 {n2}, 하나 있는 쪽이 3번 {n3}입니다(그림의 번호).',
                 '한 다리를 먼저 붙여 자리를 잡고 나머지 두 다리를 납땜합니다.']
    elif kind == 'axial':
        todo += [f'다리를 몸체에서 0.4 mm 이상 떨어진 곳에서 꺾어 몸체를 {fs}에 눕히고, 실크 몸체 그림 양끝의 두 구멍에 {fs}에서 꽂습니다.', solder]
    elif q.pkg == 'FLAT':
        todo.append('다리를 몸체 바로 아래에서 90° 꺾어 몸체를 실크 사각형 쪽(그림의 점선 몸체 자리)으로 눕힙니다. 세우면 높이 한도를 넘습니다.')
        todo.append(f'+ 다리를 네모 패드(그림의 +, 실크 + 곁)에, − 띠 쪽 다리를 둥근 패드에 {fs}에서 꽂습니다. 극성을 다시 봅니다.'
                    if '+' in q.pins else f'두 다리를 {fs}에서 꽂습니다. 방향이 없습니다.')
        todo.append(solder)
    elif q.pkg == 'DIP':
        todo += ['IC 이름에 AHCT가 있는지 봅니다. 모양이 비슷한 74HC125로 바꾸지 않습니다.',
                 '1번(몸체 홈·점 쪽)을 네모 패드(그림의 1)에 둡니다.',
                 f'소켓 없이 {fs}에서 꽂고 {fo}에서 {len(q.pins)}곳을 납땜한 뒤 다리 끝을 1.0 mm 이하로 자릅니다.']
    todo += list(extra)
    todo.append(f'몸체 높이 {p["h"]:g} mm ≤ 한도 {BOARDS[name].limits[face]:g} mm({fs}).')
    st.set(prepare=f'{ref} {p["value"]} · {part_desc(q)} · {fs}' + (f' · 몸체는 {fs}, 납땜은 {fo}' if tht else '') + ' · 자리: 그림의 주황 상자',
           todo=todo, why=role(ref),
           check='확대경으로 ' + (f'{fo} 납땜이 구멍을 채웠는지' if tht else '다리마다 납땜이 패드에 붙었는지') + ' 보고, 옆 패드와 납 다리가 없습니다.',
           note=note)
    st.photos = [x for x in part_photos(name, [ref]) if x['key'] != 'perfboard']
    return finish(st)


def strip_steps(ch, name, why, extra=()):
    """굵은 전류 띠(면 A, 마스크 없는 구리 STRIP_<넷>_k)마다 AWG20 모선 한 단계(06 1.4절 '모선')."""
    out = []
    for w in [w for w in PCBS[name]['spec']['wires'] if w['ref'].startswith('STRIP_')]:
        net, f = w['net'], pcb_face(name, w['side'])
        terms = [r.removeprefix('J_') for r, q in PCBS[name]['wire'].items() if r.startswith('J_') and q['net'] == net]
        x0, y0, x1, y1 = w['x'] - w['w'] / 2, w['y'] - w['h'] / 2, w['x'] + w['w'] / 2, w['y'] + w['h'] / 2
        legs = [(r, n) for r in PCBS[name]['part'] for n, (x, y) in pcb_pads(name, r).items()   # 띠 안에 있는 부품 다리(스루홀)
                if pcb_tht(name, r) and x0 <= x <= x1 and y0 <= y <= y1]
        st = St(ch, f'{NAME[name]} 모선: {net} 띠에 AWG20 맨선을 얹습니다')
        st.P(name, w['ref'])
        st.panel(pn(name), w['side'])
        st.set(prepare=f'{net} · 모선(AWG20 단선 맨선) · {f} {net} 띠 · 띠 위 자리 {"·".join(terms)}',
               todo=[f'AWG20 단선 피복을 벗긴 맨선(또는 AWG18 피복을 벗겨 납을 먹여 굳힌 것)을 {net} 띠(그림의 주황 상자, 마스크 없이 드러난 구리) 길이만큼 자릅니다.',
                     f'{f} 띠 위에 띠 방향으로 눕히고 띠 끝에서 끝까지 납땜합니다. 구멍에 넣지 않습니다.', *extra,
                     *(f'{r} 다리(패드 {n})가 이 띠 안에 있습니다. 모선이 그 다리 곁을 지나게 하고 다리와 함께 납땜합니다.' for r, n in legs)],
               why=why, check=f'연속성: {net} 띠 양끝 삐(1 Ω 미만). 모선이 띠 밖으로 나가 다른 넷 구리에 닿지 않았습니다.')
        st.photos = [{'key': 'wire'}]
        out.append(finish(st))
    return out


# ---------------------------------------------------------------- 패드 제어 기판(08장)
def zero():
    p = PART_OF['pad-ctrl']['U-P1']
    rows = sorted({x[1] for x in p.pins.values()})
    edge = {rows[0], rows[-1]}
    return p, [(n, x) for n, x in p.pins.items() if x[1] in edge], [(n, x) for n, x in p.pins.items() if x[1] not in edge]


def addr_lines():
    """먹스 주소 S0~S3 = 회로 원본에서 ADDRi 넷을 가진 Zero GPIO."""
    up = cd.P.parts['U-P1']['pins']
    return sorted(((int(v[4:]), k) for k, v in up.items() if re.fullmatch(r'ADDR\d+', v or '')))


def sheet_cut_text():
    return ['PCB-0812S 양면 원판 한 장(30 × 42 구멍)에서 패드 기판 네 조각을 모두 자릅니다(06-기판-납땜 1.1절).',
            '제어 두 장(장착 + 예비): 42 구멍 쪽 0~31열 × 0~9행, 0~31열 × 10~19행. 데이터: 32~37열 × 0~20행. 입력: 0~14열 × 20~29행.',
            '제어 기판은 양옆에 여유가 없습니다(왼쪽 판의 배선 구멍 가장자리 x 15.0, 오른쪽 USB 멈춤턱 x 96.5). 양옆을 1.27 mm보다 남기지 않습니다.']


def chapter_ctrl_pcb():
    """제어 기판 PCB 판(06 3.0절): Zero 인출 심선 토막 → 캡톤 → Zero 반구멍 고정 → 토막 납땜 → 주소선 → 부품."""
    name = 'pad-ctrl'
    zp, cast, leads = zero()
    up = pcb_pads(name, 'U-P1')
    fa, fb = fshort(name, 'A'), fshort(name, 'B')
    out = [K(126), K(127)]
    out.append(pcb_intro(8, name, [
        f'위치: 판 밑면 뒤쪽 띠 x {ORIGIN[name][0] - 1.27:.1f}~{ORIGIN[name][0] + (BOARDS[name].cols - 1) * P + 1.27:.1f}. '
        f'{fa}이 아래(하판 쪽), {fb}이 판 쪽입니다. Zero의 USB가 −x 쪽입니다.',
        'Zero 칩 안테나(USB 반대 끝) 아래와 그 +x 약 5 mm, USB ㄱ자 플러그 자리(USB 쪽 끝)에는 구리가 없습니다. 그 자리에 납·부품·전선을 두지 않습니다.',
        '5V와 GPIO6 반구멍 자리에는 구멍도 구리도 없습니다(USB 5 V가 +5V_LED에 닿지 않게). 두 반구멍은 납땜하지 않습니다.',
        '외부 전선 SIG 줄의 실크는 SIG3 4 5 0 6 2 SIG1로 읽힙니다(숫자 = 그 자리의 SIG 번호).'],
        f'{fa}에 판 이름 실크가 보이고, 안테나·USB 자리에 구리가 없습니다.'))
    for g, _ in leads:
        net = NET_OF[name].get(f'U-P1.{g}')
        st = St(8, f'Zero 밑면 {g} 패드에 인출 심선을 답니다')
        st.panel(pn(name), 'F', [], [], [('ring', up[g], g.replace('GPIO', 'G'))])
        st.set(prepare=f'ESP32-S3-Zero · AWG30 단선 · {net}',
               todo=[f'AWG30 단선 한쪽 끝 피복을 약 4 mm 벗깁니다. 벗긴 심선 끝을 Zero 밑면 {g} 패드에 '
                     '곧게 세워(패드에 수직) 끝만 납땜합니다. 패드 위치는 Zero 뒷면 공식 핀 사진으로 찾습니다.',
                     '이웃 밑면 패드와 약 0.16 mm 떨어져 있습니다. 납을 아주 조금만 쓰고, 납 덩어리를 Zero와 기판 사이 틈 t(0.3~0.6 mm)보다 낮게 둡니다. '
                     '높으면 Zero가 기판에 내려앉지 못합니다.',
                     '식으면 패드에서 약 3.5 mm(틈 t + 기판 1.6 + 납땜 면 1.0에 여유) 되는 곳에서 심선을 잘라, 피복이 없는 곧은 맨 심선 토막만 남깁니다. '
                     '잘려 나간 쪽(피복 달린 선)은 버립니다. 핀셋으로 패드에 수직이 되게 바로잡습니다.',
                     f'이 토막은 나중에 제어 기판의 {g} 인출 구멍(그림의 보라 동그라미, Zero 밑면 {g} 패드 바로 아래)에 꽂힙니다. '
                     '틈과 구멍에는 맨 구리만 지나갑니다.',
                     '18·39·42·45 밑면 패드에는 아무것도 달지 않습니다.' if g == leads[-1][0] else ''],
               why=net_role(net) + ' 이 핀은 Zero 밑면 패드에만 있어, 기판에 올리기 전에 선을 먼저 답니다(06-기판-납땜 3.0절).',
               check=f'확대경: 맨 심선 토막(약 3.5 mm, 피복 없음)이 {g} 패드에 곧게 서고, 납 덩어리가 틈 t보다 낮으며, 옆 패드와 납으로 이어지지 않았습니다.')
        st.photos = [{'key': 'zero', 'detail': f'밑면 {g}'}]
        out.append(finish(st))
    rings = [('ring', up[g], '') for g, _ in leads]
    (x0, y0), (x1, y1) = hole_to_pcb(name, (2.5, 5.5)), hole_to_pcb(name, (11.5, 0.5))
    st = St(8, '제어 기판 부품 면에 캡톤을 붙입니다')
    st.panel(pn(name), 'F', [], [], [('zone', (x0, y0, x1, y1), '캡톤')] + rings)
    st.set(prepare='캡톤 테이프',
           todo=[f'{fa}의 Zero 자리(그림의 보라 사각형)에 캡톤을 한 겹 붙입니다(06-기판-납땜 3.0절).',
                 f'인출 구멍 {len(leads)}곳(그림의 보라 동그라미)에는 바늘로 심선 토막만 지나갈 구멍을 냅니다. 링 크기로 뚫지 않습니다.'],
           why='Zero 밑면의 시험 패드·비아와 쓰지 않는 밑면 패드(18·39·42)가 기판 구리에 닿지 않게 합니다.',
           check=f'캡톤이 들뜨지 않았고 인출 구멍 {len(leads)}곳만 뚫렸습니다.')
    out.append(finish(st))
    st = St(8, 'Zero를 제어 기판에 얹습니다')
    st.panel(pn(name), 'F', ['U-P1'], [], rings)
    st.set(prepare=f'맨 심선 토막 {len(leads)}개를 단 Zero · 캡톤 붙인 제어 기판',
           todo=['맨 심선 토막을 ' + ', '.join(f'{g} → {g} 인출 구멍' for g, _ in leads) + '에 맞춰 넣으며 Zero를 내려 얹습니다. '
                 'USB가 −x 쪽입니다. 구멍에는 맨 구리만 들어갑니다(구멍은 그 토막의 넷, 이웃 구리는 캡톤이 덮음). '
                 '토막이 휘어 안 들어가면 핀셋으로 펴고 다시 내립니다.',
                 '캐스텔레이션 반구멍이 바깥 두 줄 구멍과 맞는지 봅니다.',
                 '기판과의 틈 t는 0.3~0.6 mm입니다(02-패드 1.4절 USB 높이 조건).'],
           why='반구멍과 기판 구멍이 맞아야 다리 자투리로 고정할 수 있습니다.',
           check=f'반구멍 {len(cast)}곳이 기판 구멍 위에 있고 Zero가 기울지 않았습니다.')
    st.photos = [{'key': 'zero'}]
    out.append(finish(st))
    st = St(8, f'Zero 캐스텔레이션 {len(cast)}곳을 다리 자투리로 고정합니다')
    st.P(name, 'U-P1')
    st.panel(pn(name), 'F')
    rows = sorted({x[1] for _, x in cast})
    st.set(prepare=f'U-P1 ESP32-S3-Zero · 다리 자투리 {len(cast)}개 · {limit_text(name, zp)}',
           todo=['다리 자투리를 반구멍에 대고 기판 구멍까지 넣어, 반구멍과 납땜 면 양쪽을 납땜합니다.']
                + ['·'.join(n for n, x in cast if x[1] == r) + f' 줄({sum(1 for _, x in cast if x[1] == r)}곳).' for r in rows]
                + ['5V·GPIO6 반구멍 자리에는 구멍이 없습니다. 넣지 않습니다.',
                   f'{"·".join(n for n, _ in cast if (NET_OF[name].get(f"U-P1.{n}") or "").startswith(("ADDR", "NC_")))} 다리는 기판 회로와 잇지 않는 고정 다리입니다. '
                   f'그중 {"·".join(g for _, g in addr_lines() if g in zp.pins)}는 윗면 끝에서 먹스 주소선을 받습니다(다음 단계).'],
           why='핀헤더 없이 반구멍을 기판 구멍에 직접 고정해 높이를 낮춥니다(USB 높이 조건).',
           check='반구멍마다 Zero 쪽 패드–납땜 면 패드 연속(1 Ω 미만). 이웃 반구멍끼리 납 다리가 없습니다.')
    st.photos = [{'key': 'zero', 'ref': 'U-P1'}]
    out.append(finish(st))
    st = St(8, f'Zero 인출 심선 {len(leads)}개를 납땜 면에서 납땜합니다')
    st.panel(pn(name), 'B', [], [], [('ring', up[g], g.replace('GPIO', 'G')) for g, _ in leads])
    st.set(prepare='Zero를 고정한 제어 기판 · 가는 인두 끝 · 가는 실납',
           todo=[f'{fb}에서 구멍으로 나온 심선 {len(leads)}개를 곧게 세운 채 구멍에서 짧게 납땜하고 1.0 mm 이하로 자릅니다. '
                 '처음부터 맨 구리 토막이라 자른 끝에 피복이 없습니다.',
                 '인출 구멍의 링은 작고 얇습니다(06-기판-납땜 3.0절). 납을 조금만 쓰고 인두를 짧게 대고 뗍니다. 오래 가열하면 링이 들뜹니다.',
                 '납이 구멍을 타고 부품 면으로 올라오지 않게 합니다. 위에 Zero 밑면 패드가 있습니다.'],
           why='밑면 패드 신호가 이 구멍에서 기판 배선으로 이어집니다.',
           check='심선이 납으로 붙고 끝이 1.0 mm 이하입니다. 이웃 인출 구멍끼리(' +
                 '·'.join(f'{a[0].replace("GPIO", "G")}–{c[0].replace("GPIO", "G")}' for a, c in zip(leads, leads[1:])) + ') 소리가 나지 않습니다.')
    out.append(finish(st))
    for i, g in addr_lines():
        st = St(8, f'먹스 주소 S{i}: Zero {g} 쪽 끝을 답니다')
        st.panel(pn(name), 'F', [], [], [('ring', up[g], g.replace('GPIO', 'G'))] if g in up else [])
        where = f'{g} 자투리 다리의 Zero 윗면 쪽 끝' if g in zp.pins else f'Zero 윗면 패드 {g[4:]}'
        st.set(prepare=f'AWG30 · 먹스 주소 S{i} = Zero {g}',
               todo=[f'AWG30 선 끝 피복을 2 mm 벗겨 {where}에 납땜합니다.',
                     f'다른 끝은 11장에서 M0 S{i}에 잇습니다. 길이는 판 위 경로 + 여유 20 mm입니다(06-기판-납땜 7절). 끝에 "S{i}" 이름표를 붙입니다.',
                     '이 기판에는 주소선 배선이 없습니다.'],
               why='먹스 7개가 함께 쓰는 채널 선택 번호입니다. 제어 기판을 거치지 않고 Zero에서 바로 뽑습니다.',
               check=f'선이 {where}에만 붙고 옆 반구멍과 이어지지 않았습니다.')
        st.photos = [{'key': 'zero', 'detail': g}, {'key': 'mux', 'ref': 'M0~M6'}]
        out.append(finish(st))
    for ref in pad_part_order(name, skip=('U-P1',)):
        note = ('값은 시작값입니다. 기둥 높이마다 측정으로 고를 수 있습니다(02-패드 3절).' if ref.startswith('RL') else
                'RL × CF ≤ 47 µs를 지킵니다(02-패드 3절).' if ref.startswith('CF') else '')
        out.append(board_pcb_step(8, name, ref, note=note))
    return out


def chapter_ctrl():
    if 'pad-ctrl' in PCBS:
        return chapter_ctrl_pcb()
    name, b = 'pad-ctrl', BOARDS['pad-ctrl']
    zp, cast, leads = zero()
    out = [K(126), K(127)]
    out += check_steps(8, name, ('PCB-0812S에서 패드 기판 네 조각을 자릅니다', 'PCB-0812S 양면 원판 한 장(30 × 42 구멍) · 칼·자·줄', sheet_cut_text(),
                                 '제어 두 장, 데이터, 입력 조각의 구멍 수가 06-기판-납땜 1.1절과 같고 바깥 구멍 링이 온전합니다.'))
    usb = next((k for k in b.keepout if 'USB' in k[5]), None)
    in_usb = lambda x: usb and usb[1] <= x[0] <= usb[3] and usb[2] <= x[1] <= usb[4]
    half = [x for x in sorted(b.reserved) if not in_usb(x)]
    st = St(8, '제어 기판의 금지 구역을 표시합니다')
    st.panel(name, 'A', [], [])
    st.set(prepare='제어 기판 · 펜',
           todo=['Zero 칩 안테나(USB 반대 끝) 아래와 그 +x 약 5 mm(붉은 영역)에는 두 면 모두 부품·전선·납땜을 두지 않습니다.',
                 f'반구멍 납땜 금지 자리 {st.HL(name, half)}(5V·GPIO6)는 납땜하지 않습니다.' if half else '',
                 'USB ㄱ자 플러그가 부품 면 0~2열 × 0~5행 아래에 옵니다. 그 구멍들(회색)은 납땜하지 않습니다. 납땜 면 전선은 그 위로 지나가도 됩니다.',
                 f'위치: 판 밑면 x {ORIGIN[name][0] - 1.27:.1f}~{ORIGIN[name][0] + (b.cols - 1) * P + 1.27:.1f} · '
                 f'y {ORIGIN[name][1] - 1.27:.1f}~{ORIGIN[name][1] + (b.rows - 1) * P + 1.27:.1f}. 부품 면이 아래(하판 쪽), 납땜 면이 판 쪽입니다.'],
           why='안테나 아래 금속은 BLE 전파를 막고, USB 플러그 위 납 돌기는 플러그를 밀어냅니다.',
           check=f'금지 영역과 납땜 금지 구멍 {len(b.reserved)}개를 기판에 표시했습니다.')
    st.photos = [{'key': 'zero'}]
    out.append(finish(st))
    for g, x in leads:
        net = NET_OF[name].get(f'U-P1.{g}')
        st = St(8, f'Zero 밑면 {g} 패드에 인출선을 답니다')
        st.panel(name, 'A', [], [], [('ring', x, g.replace('GPIO', 'G'))])
        st.set(prepare=f'ESP32-S3-Zero · AWG30 단선 · {net}',
               todo=[f'AWG30 단선 끝 피복을 2 mm 벗겨 Zero 밑면 {g} 패드에 납땜합니다. 패드 위치는 Zero 뒷면 공식 핀 사진으로 찾습니다.',
                     f'이 선은 나중에 제어 기판 {st.H(name, x)} 구멍으로 나갑니다. 기판을 지나 납땜 면까지 닿게 넉넉히 남깁니다.',
                     '18·39·42·45 밑면 패드에는 아무것도 달지 않습니다(17과 18은 같은 구멍 자리로 와서 18은 못 씁니다).' if g == leads[-1][0] else ''],
               why=net_role(net) + ' 이 핀은 Zero 밑면 패드에만 있어, 기판에 올리기 전에 선을 먼저 답니다(06-기판-납땜 3절).',
               check=f'확대경: 인출선이 {g} 패드에만 붙고 옆 패드와 이어지지 않았습니다.')
        st.photos = [{'key': 'zero', 'detail': f'밑면 {g}'}]
        out.append(finish(st))
    lh = [x for _, x in leads]
    st = St(8, '제어 기판 부품 면에 캡톤을 붙입니다')
    st.panel(name, 'A', [], [], [('zone', (2.5, 0.5, 11.5, 5.5), '캡톤')] + [('ring', x, '') for x in lh])
    st.set(prepare='캡톤 테이프',
           todo=['부품 면 3~11열 × 1~5행에 캡톤을 한 겹 붙입니다(06-기판-납땜 3절).', f'인출선 구멍 {st.HL(name, lh)}은 뚫어 둡니다.'],
           why='Zero 밑면의 시험 패드·비아가 기판 링에 닿지 않게 합니다.',
           check=f'캡톤이 들뜨지 않았고 인출선 구멍 {len(lh)}개가 열려 있습니다.')
    out.append(finish(st))
    st = St(8, 'Zero를 제어 기판에 얹습니다')
    st.panel(name, 'A', ['U-P1'], [])
    st.set(prepare=f'인출선 {len(leads)}가닥을 단 Zero · 캡톤 붙인 제어 기판',
           todo=['인출선 ' + ', '.join(f'{g[4:]} → {st.H(name, x)}' for g, x in leads) + '에 꿰고 Zero를 얹습니다. USB가 0열 쪽(−x)입니다.',
                 '캐스텔레이션 반구멍이 바깥 두 줄 구멍과 맞는지 봅니다.',
                 '기판과의 틈 t는 0.3~0.6 mm입니다(02-패드 1.4절 USB 높이 조건).'],
           why='반구멍과 기판 구멍이 맞아야 다리 자투리로 고정할 수 있습니다.',
           check=f'반구멍 {len(cast)}곳이 기판 구멍 위에 있고 Zero가 기울지 않았습니다.')
    st.photos = [{'key': 'zero'}]
    out.append(finish(st))
    st = St(8, f'Zero 캐스텔레이션 {len(cast)}곳을 다리 자투리로 고정합니다')
    st.take(name, ['U-P1'])
    st.panel(name, 'A')
    rows = sorted({x[1] for _, x in cast})
    st.set(prepare=f'U-P1 ESP32-S3-Zero · 다리 자투리 {len(cast)}개 · {limit_text(name, zp)}',
           todo=['다리 자투리를 반구멍에 대고 기판 구멍까지 넣어, 반구멍과 납땜 면 양쪽을 납땜합니다.']
                + [f'{r}행: ' + ', '.join(f'{n} {st.H(name, x)}' for n, x in cast if x[1] == r) + '.' for r in rows]
                + ([f'{st.HL(name, half)}에는 넣지 않습니다.'] if half else [])
                + [f'{"·".join(n for n, _ in cast if (NET_OF[name].get(f"U-P1.{n}") or "").startswith(("ADDR", "NC_")))} 다리는 기판 회로와 잇지 않는 고정 다리입니다. '
                   f'그중 {"·".join(g for _, g in addr_lines() if g in zp.pins)}는 윗면 끝에서 먹스 주소선을 받습니다(다음 단계).'],
           why='핀헤더 없이 반구멍을 기판 구멍에 직접 고정해 높이를 낮춥니다(USB 높이 조건).',
           check='반구멍마다 Zero 쪽 패드–납땜 면 패드 연속(1 Ω 미만). 이웃 반구멍끼리 납 다리가 없습니다.')
    st.photos = [{'key': 'zero', 'ref': 'U-P1'}]
    out.append(finish(st))
    st = St(8, f'Zero 인출선 {len(leads)}개를 납땜 면에서 납땜합니다')
    st.panel(name, 'B', [], [], [('ring', x, '') for x in lh])
    st.set(prepare='Zero를 고정한 제어 기판',
           todo=[f'납땜 면에서 인출선 {st.HL(name, lh)}을 1.0 mm 이하로 자르고 납땜합니다.', '납 덩어리를 크게 만들지 않습니다(납땜 면과 판 사이 틈 1.5 mm).'],
           why='밑면 패드 신호가 이 구멍에서 기판 배선으로 이어집니다.',
           check=f'{st.HL(name, lh)}에 선이 납으로 붙고 끝이 1.0 mm 이하입니다.')
    out.append(finish(st))
    for i, g in addr_lines():
        hole = zp.pins.get(g)
        st = St(8, f'먹스 주소 S{i}: Zero {g} 쪽 끝을 답니다')
        st.panel(name, 'A', [], [], [('ring', hole, g.replace('GPIO', 'G'))] if hole else [])
        where = f'{st.H(name, hole)} 자투리 다리의 Zero 윗면 쪽 끝' if hole else f'Zero 윗면 패드 {g[4:]}'
        st.set(prepare=f'AWG30 · 먹스 주소 S{i} = Zero {g}',
               todo=[f'AWG30 선 끝 피복을 2 mm 벗겨 {where}에 납땜합니다.',
                     f'다른 끝은 11장에서 M0 S{i}에 잇습니다. 길이는 판 위 경로 + 여유 20 mm입니다(06-기판-납땜 7절). 끝에 "S{i}" 이름표를 붙입니다.',
                     '이 기판에는 주소선 배선이 없습니다.'],
               why='먹스 7개가 함께 쓰는 채널 선택 번호입니다. 제어 기판을 거치지 않고 Zero에서 바로 뽑습니다.',
               check=f'선이 {where}에만 붙고 옆 반구멍과 이어지지 않았습니다.')
        st.photos = [{'key': 'zero', 'detail': g}, {'key': 'mux', 'ref': 'M0~M6'}]
        out.append(finish(st))
    for ref in pad_part_order(name, skip=('U-P1',)):
        note = ''
        if ref.startswith('RL'):
            note = '값은 시작값입니다. 기둥 높이마다 측정으로 고를 수 있습니다(02-패드 3절).'
        if ref.startswith('CF'):
            note = 'RL × CF ≤ 47 µs를 지킵니다(02-패드 3절).'
        out.append(part_step(8, name, ref, note=note))
    out += board_wire_steps(8, name, 'bare') + board_wire_steps(8, name, 'ins') + board_wire_steps(8, name, 'chain')
    return out


def chapter_data():
    name = 'pad-data'
    if name in PCBS:                                            # PCB 판(06 4.0절)
        (ox, oy), b = ORIGIN[name], BOARDS[name]
        out = [pcb_intro(9, name, [
            f'위치: 판 밑면 왼쪽 띠 x {ox - 1.27:.1f}~{ox + (b.cols - 1) * P + 1.27:.1f} · y {oy - 1.27:.1f}~{oy + (b.rows - 1) * P + 1.27:.1f}. '
            'DIN 패드 줄이 제어 기판 쪽입니다.',
            '실크 5V와 D3(두 면)는 DIN 줄 끝의 5VL 패드(+5V_BUF)와 DIN3 패드(DATA3)를 가리킵니다. 두 선을 바꿔 달면 5 V가 Zero GPIO40에 들어갑니다.',
            '이 기판의 GND가 PC USB 쪽 GND(제어 기판)와 어댑터 쪽 GND(입력 기판)가 만나는 유일한 점입니다. 다른 곳에서 두 GND를 잇지 않습니다.'],
            '판 이름 실크가 납땜 면에 있고, 5V·D3 실크를 찾았습니다.')]
        return out + [board_pcb_step(9, name, r) for r in pad_part_order(name)]
    out = check_steps(9, name, None)
    d0 = out[0]
    d0['todo'].insert(0, '08장에서 자른 데이터 기판 조각입니다. 위치: 판 밑면 왼쪽 띠 x '
                      f'{ORIGIN[name][0] - 1.27:.1f}~{ORIGIN[name][0] + (BOARDS[name].cols - 1) * P + 1.27:.1f} · y {ORIGIN[name][1] - 1.27:.1f}~'
                      f'{ORIGIN[name][1] + (BOARDS[name].rows - 1) * P + 1.27:.1f}, 0행이 제어 기판 쪽입니다.')
    d0['todo'].append('이 기판의 GND가 PC USB 쪽 GND(제어 기판)와 어댑터 쪽 GND(입력 기판)가 만나는 유일한 점입니다. 다른 곳에서 두 GND를 잇지 않습니다.')
    out += [part_step(9, name, r) for r in pad_part_order(name)]
    out += board_wire_steps(9, name, 'bare') + board_wire_steps(9, name, 'ins') + board_wire_steps(9, name, 'chain')
    return out


# ---------------------------------------------------------------- 패드 입력 기판(10장)
def input_roles():
    """입력 기판 패드 역할을 메모·넷으로 찾는다: 1212 FET, 우회선 자리, 굵은 선, 470 µF 자리."""
    name = 'pad-input'
    fets = [p for p in BOARDS[name].parts if p.note == '1212']
    bypass = {}
    for p in wire_pads(name, lambda p: '우회선' in p.note):
        m = re.match(r'(\S+) ([SD]) 우회선', p.note)
        if m:
            bypass[(m[1], m[2])] = p
    caps = wire_pads(name, lambda p: p.ref.startswith('J_CP') or 'C-P1' in p.note or '470' in p.note)
    heavy = wire_pads(name, lambda p: re.search(r'1[68] AWG', p.note) and '우회선' not in p.note and p not in caps)
    adp_plus = next((p for p in heavy if '어댑터' in p.note and '+' in p.note), None)
    adp_minus = next((p for p in heavy if '어댑터' in p.note and p is not adp_plus), None)
    prot = next((f for f in fets if adp_plus and (f.ref, 'D') in bypass and NET_OF[name].get(bypass[(f.ref, 'D')].ref) == NET_OF[name].get(adp_plus.ref)), fets[0] if fets else None)
    return fets, bypass, heavy, caps, adp_plus, adp_minus, prot


def edge_pads(name, fref, sd, land, gap=0.5):
    """PCB 1212(fref) 몸체(flat_body) 가장자리에서 위에서 보아 gap 안이고 sd(S·D) 다리 줄 쪽에 있는, 우회선 착지 land와 다른 넷의
    외부 전선 패드 [(이름, 틈)]. 우회선을 그쪽 가장자리로 내리면 맨선이 그 패드에 닿는다."""
    x0, y0, x1, y1 = PCBS[name]['part'][fref]['flat_body']
    rows = {k: [xy for n, xy in pcb_pads(name, fref).items() if n in ns] for k, ns in (('S', '123'), ('D', '5678'))}
    net, out = PCBS[name]['pads'][f'{land}.1']['net'], []
    for r in PCBS[name]['wire']:
        q = PCBS[name]['pads'][f'{r}.1']
        g = math.hypot(max(x0 - q['x'] - q['w'] / 2, 0, q['x'] - q['w'] / 2 - x1), max(y0 - q['y'] - q['h'] / 2, 0, q['y'] - q['h'] / 2 - y1))
        side = lambda k: min(math.dist((q['x'], q['y']), xy) for xy in rows[k])
        if g < gap and q['net'] != net and side(sd) < side('D' if sd == 'S' else 'S'):
            out.append((q['x'], q['y'], r.removeprefix('J_'), g))
    return [(n, g) for *_, n, g in sorted(out)]           # 그림 왼쪽부터


def bus_hole(name, net):
    """그 넷의 모선 자리 하나(측정용)."""
    p = next((p for p in BOARDS[name].parts if p.pkg in ('WIRE', 'JOINT') and NET_OF[name].get(p.ref) == net and not getattr(p, 'entry', '')), None)
    return p.pins[''] if p else None


def chapter_input():
    name, b = 'pad-input', BOARDS['pad-input']
    pcb = name in PCBS                                                                           # PCB 판(06 5.0절)
    fets, bypass, heavy, caps, adp_plus, adp_minus, prot = input_roles()
    where = (f'위치: 판 밑면 x {ORIGIN[name][0] - 1.27:.1f}~{ORIGIN[name][0] + (b.cols - 1) * P + 1.27:.1f} · '
             f'y {ORIGIN[name][1] - 1.27:.1f}~{ORIGIN[name][1] + (b.rows - 1) * P + 1.27:.1f}.')
    flow = '전력은 왼쪽 → 오른쪽으로 흐릅니다: 어댑터 + → Q-P4 → +5V_LED → Q-P3 → +5V_STRIP → 18 AWG(06-기판-납땜 5절).'

    def at(st, p):                       # 얹는 자리: PCB는 자리 이름(그림의 주황 상자), 만능기판은 구멍
        return pcb_at(name, p.ref, '자리') if pcb else st.H(name, p.pins[''])

    def ring(p, lab=''):
        return 'ring', (pcb_pads(name, p.ref)['1'] if pcb else p.pins['']), lab

    def board(st, marks, parts=()):      # 부품 면 그림에 확인 자리(보라)
        if pcb:
            st.panel(pn(name), 'F', list(parts), [], marks)
        else:
            st.panel(name, 'A', list(parts), [], marks)

    if pcb:
        out = [pcb_intro(10, name, [where, flow,
                                    '부품 면의 마스크 없는 구리 띠 네 개(곁의 실크 P5V_IN·+5V_LED·+5V_STRIP·GND)가 모선 자리입니다. '
                                    '우회선·470 µF 선·굵은 선은 모두 제 넷 띠 위에 얹습니다.',
                                    '실크 G 두 개는 1212의 G 다리 쪽, CP+ 자리 곁 +와 STRIP- 자리 곁 −는 극성 표시입니다.'],
                         '판 이름 실크가 납땜 면에 있고, 부품 면의 띠 네 개와 넷 이름 실크를 찾았습니다.')]
        out += [board_pcb_step(10, name, r) for r in pad_part_order(name, skip=[f.ref for f in fets])]   # ① SOT-23 ② 저항
    else:
        out = check_steps(10, name, None)
        out[0]['todo'].insert(0, '08장에서 자른 입력 기판 조각입니다. ' + where)
        out[0]['todo'].append(flow)
        out += [part_step(10, name, r) for r in pad_part_order(name, skip=[f.ref for f in fets])]       # ① SOT-23 ② 저항
    for f in fets:                                                                               # 1212 하위 조립
        js, jd = bypass.get((f.ref, 'S')), bypass.get((f.ref, 'D'))
        reach = (lambda p: f'{pcb_at(name, p.ref, "자리")}({NET_OF[name].get(p.ref)} 띠)') if pcb else \
            (lambda p: f'모선 자리 {pt(p.pins[""])}({NET_OF[name].get(p.ref)})')
        if pcb:                          # PCB에는 1212 다리 두 자리에 구멍이 없다: 그 토막을 잘라 1212가 제 자리·제 방향으로만 들어가게
            num = lambda n: '4' if n == 'G' else n[1:]
            have = {'G' if n == '4' else f'M{n}' for n in PCBS[name]['part'][f.ref]['pads']}
            keep = sorted((num(n) for n in f.pins if n in have), key=int)
            cut = [n for n in f.pins if n not in have]
            gone = '·'.join(sorted((num(n) for n in cut), key=int))
            legs = (f'{f.ref} 하위 조립 4: 1212에 다리 {len(keep)}개를 세웁니다',
                    [f'1212 구멍 {"·".join(keep)}번 {len(keep)}곳에 다리 자투리를 꽂아 SOIC 쪽이 바깥(부품 면 바깥)으로 오게 세웁니다. '
                     '번호는 SOIC-8 핀 번호(1~3 S, 4 G, 5~8 D)입니다.',
                     f'{gone}번 구멍에는 토막을 넣지 않습니다(이미 넣었으면 잘라 냅니다). 입력 기판의 그 두 자리에는 구멍이 없습니다(그림의 보라 동그라미). '
                     '그래서 이 1212는 제 자리에 제 방향으로만 들어갑니다. 다른 토막을 자르면 뒤집혀 들어가거나 남의 자리에 맞으니 번호를 다시 봅니다.',
                     f'1212의 4번(G) 다리가 실크 G 쪽입니다. 우회선 포함 {limit_text(name, f)}.'],
                    f'다리 {len(keep)}개가 곧게 서고 {gone}번 자리는 비었습니다. 높이 한도 안입니다.',
                    [('ring', hole_to_pcb(name, f.pins[n]), f'없음 {num(n)}') for n in cut])
        else:
            legs = (f'{f.ref} 하위 조립 4: 1212에 다리 8개를 세웁니다',
                    ['1212 구멍 8개에 다리 자투리를 꽂아 SOIC 쪽이 바깥(부품 면 바깥)으로 오게 세웁니다.',
                     f'1212의 4번(G) 구멍이 도면의 G 자리입니다. 우회선 포함 {limit_text(name, f)}.'],
                    '다리 8개가 곧게 서고 높이 한도 안입니다.', [])
        sides = [(f'{f.ref} 하위 조립 1: FET을 1212에 납땜합니다',
                  ['NTMS10P02R2G를 1212의 SOIC 면에 납땜합니다. 1번 다리 = 1212의 "1" 표시 쪽입니다.', 'FET 다리: 1·2·3 = S, 4 = G, 5~8 = D입니다.'],
                  '확대경: 여덟 다리가 각자 SOIC 패드에 붙었습니다.', []),
                 (f'{f.ref} 하위 조립 2: S 우회선을 답니다',
                  ['AWG20 단선 맨선(또는 AWG18을 벗겨 굳힌 것)을 SOIC 1·2·3번 패드의 바깥 끝(다리 끝과 1212 가장자리 사이, 약 2.8 mm 노출)에 걸쳐 납땜합니다.',
                   '4번(G) 패드와는 0.635 mm 틈이라 우회선 끝을 3번 패드 위에서 끊습니다.',
                   f'우회선은 {reach(js)}까지 닿게 남깁니다.' if js else ''],
                  '연속성: 우회선–1·2·3번 다리 삐, 우회선–4번(G) 소리 없음.', [ring(js)] if js else []),
                 (f'{f.ref} 하위 조립 3: D 우회선을 답니다',
                  ['같은 선을 5~8번 패드 바깥 끝 전체에 걸쳐 납땜합니다.', '칩 쪽 S 패드끼리·D 패드끼리도 납으로 잇습니다.',
                   f'우회선은 {reach(jd)}까지 닿게 남깁니다.' if jd else ''],
                  '연속성: D 우회선–5~8번 다리 삐, S 우회선–D 우회선 사이 소리 없음.', [ring(jd)] if jd else []),
                 legs]
        for t, todo, chk, marks in sides:
            st = St(10, t)
            board(st, marks, [f.ref])
            st.set(prepare=f'{f.ref} {f.value} · Adafruit 1212 한 장', todo=todo, check=chk,
                   why='1212 기판의 가는 배선(0.254 mm)으로는 4 A를 못 보내 S·D를 굵은 선으로 모선에 바로 잇습니다(06-기판-납땜 5절).')
            out.append(finish(st))
    if pcb:                                  # PCB ③ 모선(띠 위)을 1212 전에: +5V_LED 띠는 두 1212 사이 홈이 된다(06 5.0절)
        out += strip_steps(10, name, '띠 구리만으로는 9 A를 나르지 못합니다. 어댑터 뒤 전력 도체는 9 A를 견뎌야 해서 띠마다 모선이 꼭 있어야 합니다'
                                     '(06-기판-납땜 5.0절, 02-패드 5.3절). 1212를 꽂기 전에 답니다: 꽂으면 +5V_LED 띠가 두 1212 사이 좁은 틈에 들어갑니다.')
    for f in fets:                                                                               # ③ 1212 두 장(PCB ④)
        st = St(10, f'{f.ref} 1212를 입력 기판에 꽂습니다')
        if pcb:
            pads = PCBS[name]['part'][f.ref]['pads']
            st.P(name, f.ref)
            st.panel(pn(name), 'F')
            st.set(prepare=f'{f.ref} 하위 조립품(다리 {len(pads)}개) · 실크 G = 1212의 G(4번) 다리 쪽',
                   todo=[f'세운 다리 {len(pads)}개를 부품 면에서 꽂습니다. 1212의 G(4번) 다리가 실크 G 쪽'
                         + (', 1번 다리가 네모 패드' if '1' in pads else '') + '입니다. 구멍이 없는 두 자리가 있어 다른 방향으로는 들어가지 않습니다.',
                         '납땜 면에서 다리를 모두 납땜하고, 다리 끝을 패드 바로 위에서 바짝 자릅니다(납땜 면과 판 사이 틈 1.5 mm).',
                         'G 말고 다리는 고정 다리입니다. 1212 안에서만 S·D로 이어지고 기판 회로와는 잇지 않습니다.',
                         limit_text(name, f) + '.'],
                   why=role(f.ref),
                   check=f'확대경으로 {len(pads)}곳 납땜과 자른 다리 끝을 봅니다. 이웃 패드와 납 다리가 없습니다. '
                         '전원을 넣기 전에 G 다리와 이웃 다리 사이에 소리가 나지 않는지 봅니다.')
            out.append(finish(st))
            continue
        st.take(name, [f.ref])
        st.panel(name, 'A')
        mean = lambda ks: sum(f.pins[k][0] for k in ks if k in f.pins) / max(1, sum(1 for k in ks if k in f.pins))
        sx, dx = mean(['M1', 'M2', 'M3']), mean(['M5', 'M6', 'M7', 'M8'])
        pins = sorted(f.pins.items(), key=lambda kv: (kv[0] != 'G', kv[0]))
        st.set(prepare=f'{f.ref} 하위 조립품 · ' + ', '.join(f'{pin_label(f, n)} → {st.H(name, x)}' for n, x in pins),
               todo=[f'세운 다리 8개를 부품 면에서 꽂습니다. G(4번) → {st.H(name, f.pins["G"])}. '
                     f'S(1~3) 쪽이 {"열 번호가 큰" if sx > dx else "열 번호가 작은"} 쪽, D(5~8) 쪽이 반대쪽입니다.',
                     '납땜 면에서 8곳을 납땜하고 다리 끝을 1.0 mm 이하로 자릅니다.',
                     'G 말고 7개는 고정 다리입니다. 1212 안에서만 S·D로 이어지고 기판 회로와는 잇지 않습니다.',
                     limit_text(name, f) + '.'],
               why=role(f.ref),
               check=f'확대경으로 8곳 납땜을 봅니다. G {st.H(name, f.pins["G"])}와 이웃 구멍 사이 납 다리가 없습니다.')
        out.append(finish(st))
    if not pcb:
        chains = via_chains(name)
        in_chain = {i for c in chains for i in c}
        runs = bridge_runs(name, [i for i, w in enumerate(b.wires) if i not in in_chain and w.kind != 'ins'])
        bars = [r for r in runs if is_bar(name, r)]
        out += [wire_step(10, name, r) for r in bars]                                            # ④ 모선
    for (fref, sd), p in sorted(bypass.items(), key=lambda kv: (kv[0][0] != (prot.ref if prot else ''), kv[0][1] == 'S')):   # ⑤ 우회선
        st = St(10, f'{fref} {sd} 우회선 → 모선 ' + (pcb_at(name, p.ref, '자리') if pcb else pt(p.pins[""])))
        st.take(name, [p.ref])
        wire_panel(st, name, [p.ref])
        edge = edge_pads(name, fref, sd, p.ref) if pcb else []       # 1212 그 쪽 가장자리 바로 곁의 신호 패드(06 5.0절)
        en = '·'.join(n for n, _ in edge)
        st.set(prepare=f'{fref} {sd} 우회선(AWG20 맨선) · {NET_OF[name].get(p.ref)} 모선 {at(st, p)}',
               todo=[f'{fref} {sd} 우회선 끝을 {fshort(name, p.face)} 모선 {at(st, p)} 위에 얹어 납땜합니다. 구멍에 넣지 않습니다.',
                     '우회선이 다른 모선이나 1212의 G 쪽에 닿지 않게 모양을 잡습니다.',
                     f'{fref}의 {sd} 쪽 가장자리는 {en} 패드와 위에서 보아 {min(g for _, g in edge):.2f} mm입니다. 우회선을 그 가장자리로 내리지 않고 '
                     f'1212의 {NET_OF[name].get(p.ref)} 띠 쪽 끝으로 내려 {at(st, p)}에 얹습니다.' if edge else ''],
               why='FET의 큰 전류가 1212 배선 대신 우회선으로 모선에 바로 갑니다.',
               check=f'연속성: {fref} {sd} 우회선–모선 {at(st, p)} 삐. 다른 모선과는 소리가 나지 않습니다.' + near_text(st, name, p.ref)
                     + (f' 우회선–{en} 패드: 소리가 나지 않습니다.' if edge else ''))
        out.append(finish(st))
    if not pcb:
        ins = [[i] for i, w in enumerate(b.wires) if i not in in_chain and w.kind == 'ins']
        out += [wire_step(10, name, r) for r in sorted([r for r in runs if r not in bars] + ins, key=min)]   # ⑥ 번호 순
        out += [chain_step(10, name, c) for c in chains]                                          # ⑦
    groups = {}
    for p in caps:
        groups.setdefault(re.sub(r'[+\-−]$', '', p.ref), []).append(p)
    names = ['C-P1a', 'C-P1b'] if len(groups) == 2 else ['C-P1a·b']
    for cap, ps in zip(names, groups.values()):                                                  # ⑧ 470 µF
        plus = next((p for p in ps if p.ref.endswith('+')), ps[0])
        minus = next((p for p in ps if p is not plus), None)
        lap = not plus.entry
        wired = 'AWG' in plus.note
        st = St(10, f'{cap} 470 µF {"선" if wired else "다리"} → ' + '·'.join(pcb_at(name, p.ref, '자리') if pcb else pt(p.pins['']) for p in ps))
        st.take(name, [p.ref for p in ps])
        wire_panel(st, name, [p.ref for p in ps])
        hp = at(st, plus)
        hm = at(st, minus) if minus else ''
        how = (f'{" · ".join(p.note for p in ps)}: 선 끝을 {fshort(name, plus.face)} 패드 위에 얹어 납땜합니다. 구멍에 넣지 않습니다.' if wired else
               f'다리를 {fshort(name, plus.face)} 패드 위에 얹어 납땜합니다. 구멍에 넣지 않습니다.' if lap else
               f'다리를 {fshort(name, plus.entry)}에서 넣어 {fshort(name, plus.face)}에서 납땜하고, 끝을 1.0 mm 이하로 자릅니다.')
        st.set(prepare=f'{cap} 삼영 KMG 470 µF 16 V(슬리브 포함 Ø 8.5 이하) · + → {hp}' + (f', − → {hm}' if minus else ''),
               todo=[(f'두 콘덴서 모두 ' if len(names) == 1 else '') + f'− 띠 쪽 다리를 {hm}, + 다리를 {hp} 쪽에 맞춥니다. 극성을 다시 봅니다.'
                     + (f' {hp} 곁에 실크 +가 있습니다.' if pcb else ''), how,
                     '몸체는 기판 왼쪽 판 밑면 x 141~159 · y 15~31에 눕힙니다. 핫멜트 고정은 11장에서 기판을 판에 붙일 때 합니다(지름 8.5 + 핫멜트 1.0 ≤ 9.5).'],
               why='+5V_LED 입구의 짧은 전압 흔들림을 받습니다. 판 밑 높이 한도 안에 들어가게 눕힙니다.',
               check=f'{hp}–{hm} 사이가 단락이 아니고, 콘덴서 + 다리가 {hp}에 붙었습니다.' + ''.join(near_text(st, name, p.ref) for p in ps))
        st.photos = [{'key': 'capacitor-electrolytic', 'ref': cap}]
        out.append(finish(st))
    if prot:
        jd, js = bypass.get((prot.ref, 'D')), bypass.get((prot.ref, 'S'))
        st = St(10, f'{prot.ref} 방향을 다이오드 모드로 확인합니다', '시험 담당 필요')
        g = ('ring', pcb_pads(name, prot.ref)['4'] if pcb else prot.pins['G'], 'G')
        gnd = at(st, adp_minus) if adp_minus else st.H(name, bus_hole(name, 'GND'))
        board(st, [ring(jd, 'D'), ring(js, 'S'), g] if jd and js else [])
        gat = f'{prot.ref} G 다리' if pcb else f'G {st.H(name, prot.pins["G"])}'
        st.set(prepare='멀티미터 다이오드 모드 · 어댑터 선은 아직 잇지 않음',
               todo=[f'빨강을 D(어댑터 + 모선 {at(st, jd)}), 검정을 S(+5V_LED 모선 {at(st, js)})에 댑니다. 순방향 전압이 나오고, 바꿔 대면 OL이어야 합니다.' if jd and js else '',
                     f'{gat}–GND 모선 {gnd} 사이가 약 100 kΩ이고, G–S 사이가 단락이 아닌지 봅니다(02-패드 10.1절 1).'],
               why=f'{prot.ref}를 거꾸로 달면 정극성에서는 켜져 D–S 검사도 통과하고 보호만 사라집니다. 어댑터를 잇기 전에 방향을 봅니다.',
               check=f'{prot.ref} 방향(D = 어댑터 +, S = +5V_LED), G–GND 약 100 kΩ, G–S 단락 없음을 기록했습니다.')
        out.append(finish(st))
    out += [K(192), K(193)]
    for p in sorted(heavy, key=lambda p: ('어댑터' not in p.note, '+' not in p.note)):           # ⑨ 굵은 선
        st = St(10, f'{p.note} → 입력 ' + (pcb_at(name, p.ref, '자리') if pcb else pt(p.pins[''])))
        st.take(name, [p.ref])
        wire_panel(st, name, [p.ref])
        net = NET_OF[name].get(p.ref)
        todo = [f'선 끝 피복을 벗겨 {net} 모선 끝 {at(st, p)} 위에 얹어 납땜합니다. 구멍에 넣지 않습니다.'
                + (' 벗긴 끝은 4 mm 이하로 하고 띠 방향으로 모선 위에 눕힙니다.' if pcb else ''),
                '케이블타이로 선을 기판 테두리에 묶어 납땜점에 당김이 가지 않게 합니다.']
        if '어댑터' in p.note:
            todo.insert(0, 'AC 코드를 뽑은 상태입니다. 전원이 걸린 선은 납땜하지 않습니다.' + (' + 심은 앞 단계에서 표시한 심입니다.' if '+' in p.note else ''))
            todo.append('벽 안 선 길이(DC 홈~입력 기판)는 약 55 mm 이하, 원통 코어는 벽 밖입니다(02-패드 6절).')
            jd = bypass.get((prot.ref, 'D')) if prot else None
            if pcb and p is adp_plus and jd and wire_near(st, name, p.ref):    # 곁의 신호 패드(ADP = Zero GPIO38) 쪽으로 내밀지 않게
                todo.insert(2, f'벗긴 끝은 띠를 따라 {pcb_at(name, jd.ref, "자리")} 쪽으로 향하게 눕히고, 곁의 '
                               f'{"·".join(pcb_near(name, p.ref))} 쪽으로 내밀지 않습니다(5 V가 신호선에 닿음).')
        else:
            todo.append('다른 끝(오른쪽 모선 뒤 끝, 약 0.04 m)은 12장에서 잇습니다. 지금은 끝을 절연해 둡니다.')
        st.set(prepare=f'{p.note} · 입력 기판 ' + (at(st, p) if pcb else f'{p.ref} {at(st, p)}'), todo=todo,
               why='LED 전류(최대 4 A)가 지나는 굵은 선입니다. 굵은 선은 모선 위에 얹어 납땜합니다(06-기판-납땜 5절).',
               check=f'연속성: 선 끝–{at(st, p)} 삐. 다른 모선과는 소리가 나지 않습니다.' + near_text(st, name, p.ref))
        st.photos = [{'key': 'power'}] if '어댑터' in p.note else [{'key': 'wire'}]
        out.append(finish(st))
    out.append(K(197))
    return out


def is_bar(name, run):
    """부품 면에 얹는 모선(06 1.4 '모선'): 전선 자리·모선 접합점만 잇는 면 A 맨선."""
    b = BOARDS[name]
    bars = {p.pins[''] for p in b.parts if p.pkg in ('JOINT', 'WIRE') and p.value in ('모선', '전선') and not p.entry}
    return all(b.wires[i].kind == 'bridge' and b.wires[i].face == 'A' and set(b.wires[i].path) <= bars for i in run)


# ---------------------------------------------------------------- 기판 사이 연결(11장)·하네스 표
BOARD_WORD = {'제어': 'pad-ctrl', '데이터': 'pad-data', '입력': 'pad-input'}
WORD_OF = {v: k for k, v in BOARD_WORD.items()}


def bumps():
    """06 8절 받침 돌기 자리(판 좌표)."""
    s = DOC06.read_text(encoding='utf-8')
    line = next((l for l in s.splitlines() if l.startswith('- 받침 돌기 자리')), '')
    out = {}
    for key, name in (('제어 기판', 'pad-ctrl'), ('데이터 기판', 'pad-data'), ('입력 기판', 'pad-input')):
        if key not in line:
            out[name] = []
            continue
        seg = line[line.index(key) + len(key):]
        cut = [seg.index(k) for k in ('제어 기판', '데이터 기판', '입력 기판') if k in seg]
        seg = seg[:min(cut)] if cut else seg
        out[name] = [(float(x), float(y)) for x, y in re.findall(r'\(([\d.]+), ([\d.]+)\)', seg)]
    return out


def psplit(s, sep):
    """괄호 밖의 sep로만 나눈다."""
    out, depth, cur, i = [], 0, '', 0
    while i < len(s):
        ch = s[i]
        depth += ch == '('
        depth -= ch == ')'
        if depth == 0 and s.startswith(sep, i):
            out.append(cur)
            cur, i = '', i + len(sep)
            continue
        cur += ch
        i += 1
    return [x.strip() for x in out + [cur]]


def expand(item):
    """'J_D0~3' → J_D0~J_D3, 'M0~M6 SIG' → M0 SIG…, 괄호 속 '21·54.3·…' 목록은 순서대로 하나씩."""
    m = re.match(r'^(.*?)(\d+)~(\D*?)(\d+)(.*)$', item)
    if not m or '(' in m[1]:
        return [item]
    pre, a, _, b, suf = m.groups()
    n = int(b) - int(a) + 1
    lst = re.search(r'\d+(?:\.\d+)?(?:·\d+(?:\.\d+)?)+', suf)
    out = []
    for k, i in enumerate(range(int(a), int(b) + 1)):
        s = suf
        if lst and len(lst.group(0).split('·')) == n:
            s = suf.replace(lst.group(0), lst.group(0).split('·')[k])
        out.append(f'{pre}{i}{s}')
    return out


def side(text):
    """하네스 표의 한쪽 끝: (기판, [전선 자리 참조]) 또는 (None, [글])."""
    w = text.split(' ', 1)
    if w[0] in BOARD_WORD and len(w) > 1:
        name, refs = BOARD_WORD[w[0]], []
        for it in psplit(w[1], '·'):
            m = re.fullmatch(r'\((\d+),(\d+)\)', it)
            if m:
                h = (int(m[1]), int(m[2]))
                refs.append(next((p.ref for p in BOARDS[name].parts if p.pkg == 'WIRE' and p.pins[''] == h), f'?{it}'))
            elif it.startswith('J_'):
                refs += expand(it)
            else:
                return None, [text]
        return name, refs
    return None, [text]


def harness_table():
    """06 7절 '기판 사이 연결' 표 → [(묶음, [(끝1, 끝2, 이어서)], 선 굵기 목록, 경로, 메모)]. 끝 = (기판, 참조) 또는 (None, 글)."""
    s = DOC06.read_text(encoding='utf-8')
    sec = s[s.index('## 7. 기판 사이 연결'):s.index('## 8.')]
    rows = []
    for line in sec.splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) != 4 or cells[0] in ('묶음', '---') or set(cells[0]) <= set('-'):
            continue
        group, conn, wire, route = [re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', c) for c in cells]
        sent = psplit(conn, '. ')
        notes = sent[1:]
        wsent = psplit(wire, '. ')
        gauges = [g.replace(' 쌍', '').strip() for g in psplit(wsent[0], ' + ')] if wire else ['']
        notes += wsent[1:]
        pairs = []
        for k, clause in enumerate(psplit(sent[0], ', ')):
            parts = [x.strip() for x in clause.split(' → ')]
            if len(parts) < 2:
                continue
            (na, ra), (nb, rb) = side(parts[0]), side(parts[1])
            rest = ' → '.join(parts[2:])
            g = gauges[k] if len(gauges) > k and len(gauges) > 1 else gauges[0]
            if na and nb and len(ra) == len(rb):
                pairs += [((na, x), (nb, y), rest, g) for x, y in zip(ra, rb)]
            elif na or nb:
                pads, pn, txt = (ra, na, parts[1]) if na else (rb, nb, parts[0])
                ex = expand(txt)
                if len(ex) != len(pads):
                    dot = psplit(txt, '·')
                    ex = dot if len(dot) == len(pads) else [txt] * len(pads)
                    if len(dot) == len(pads) and ' ' in dot[0]:
                        ex = [dot[0]] + [x if ' ' in x else dot[0].split(' ')[0] + ' ' + x for x in dot[1:]]
                for x, t in zip(pads, ex):
                    pairs.append(((pn, x), (None, t), rest, g) if na else ((None, t), (pn, x), rest, g))
        rows.append((group, pairs, route, notes))
    return rows


def end_label(e):
    n, x = e
    return f'{WORD_OF.get(n, NAME.get(n, ""))} {x}' if n else x


def harness_step(ch, group, a, b, rest, gauge, route, notes):
    title = f'{group}: {end_label(a)} → {end_label(b)}'
    st = St(ch, title if len(title) < 60 else f'{group}: {end_label(a)}')
    todo = [f'{gauge + " " if gauge else ""}선을 경로({route})에 대 보고 여유 20 mm를 더해 자릅니다. 양끝 피복을 2 mm 벗깁니다.']
    holes, net, nears = [], None, []
    for name, x in (a, b):
        if name and x in PART_OF[name]:
            p = PART_OF[name][x]
            holes.append((name, x))
            net = net or NET_OF[name].get(x)
            st.take(name, [x])
            wire_panel(st, name, [x])
            at = wire_at(st, name, x, '구멍' if p.entry else '패드') if name in PCBS else f'{x} {wire_at(st, name, x)}'
            todo.append(f'{NAME[name]} 쪽: ' + (f'{fshort(name, p.entry)}에서 {at}에 넣고 {fshort(name, p.face)}에서 납땜합니다.' if p.entry
                                              else f'{at}' + ('' if name in PCBS else ' 패드') + f'({fshort(name, p.face)}) 위에 얹어 납땜합니다.'))
            if name in PCBS and wire_near(st, name, x):        # PCB 판: 보드에서 읽은 이웃 다른 넷 패드
                nears.append(f'{NAME[name]} {pcb_at(name, x)}: {wire_near(st, name, x)} 소리가 나지 않습니다.')
        elif name:
            todo.append(f'{NAME[name]} 쪽 {x}: 기판 데이터에 이 자리가 없습니다. 06-기판-납땜 7절과 기판 표를 대조합니다.')
        else:
            todo.append(f'다른 끝: {x}에 납땜합니다.')
            if x == 'F-P1':
                todo.append('F-P1(RXEF050 PTC)은 입력 기판 왼쪽 판 밑면 x 141~159 · y 2~9에 눕혀 캡톤으로 붙이고, 다리와 이음매에 열수축을 씌웁니다. '
                            '단락 때 뜨거워지므로 핫멜트로 붙이지 않습니다(06-기판-납땜 5절).')
    if rest:
        todo.append(f'그다음: {rest}.')
    todo += [n.rstrip('.') + '.' for n in notes]
    st.set(prepare=f'{gauge + " · " if gauge else ""}길이 = 판 위 경로 + 여유 20 mm(06-기판-납땜 7절)', todo=todo,
           why=net_role(net) if net else '06-기판-납땜 7절의 기판 사이 연결입니다.',
           check='연속성: ' + ' – '.join([f'{NAME[n]} {wire_at(st, n, x)}' for n, x in holes] + (['다른 끝 단자'] if len(holes) < 2 else []))
                 + ' 삐 소리(1 Ω 미만).' + ''.join(' ' + t for t in nears))
    pk = {'pad-ctrl': 'zero', 'pad-data': 'buffer', 'pad-input': 'power'}
    st.photos = [{'key': pk[n]} for n, _ in holes] + ([{'key': 'mux'}] if 'M' in str(b[1]) and not b[0] else [])
    return finish(st)


def harness_steps(used):
    """06 7절 표에서 아직 안 쓴 전선 자리만 단계로. 11장(기판 사이)과 12장(체인 첫 DIN 쪽)으로 나눈다."""
    ch11, ch12 = [], []
    for group, pairs, route, notes in harness_table():
        for a, b, rest, g in pairs:
            ends = [e for e in (a, b) if e[0]]
            if not ends or all(e[1] in used.get(e[0], ()) for e in ends):
                continue
            if not any(e[1] in PART_OF[e[0]] for e in ends):
                print(f'경고: 06 7절 "{group}"의 {[e[1] for e in ends]}가 기판 데이터에 없어 건너뜀')
                continue
            to12 = any('체인' in (e[1] or '') for e in (a, b) if not e[0])
            d = harness_step(12 if to12 else 11, group, a, b, rest, g, route, notes)
            for n, it in d['_st'].items.items():
                used.setdefault(n, set()).update(it['parts'])
            (ch12 if to12 else ch11).append(d)
    return ch11, ch12


def leftover_pad_steps(used):
    """하네스 표에도 기판 장에도 없는 전선 자리(데이터가 바뀐 경우): 회로 원본에서 같은 넷의 기판 밖 상대를 찾아 적는다."""
    out = []
    onboard = {p.ref for b in BOARDS.values() for p in b.parts}
    for name in ('pad-ctrl', 'pad-data', 'pad-input'):
        for p in wire_pads(name, lambda p: p.ref not in used.get(name, ())):
            net = NET_OF[name].get(p.ref)
            far = sorted({m.split('.')[0] for m in cd.P.nets().get(net, []) if m.split('.')[0] not in onboard})
            named = [r for r in far if r in p.note]
            other_end = '·'.join(named or far[:4]) or f'{net} 넷의 상대'
            out.append(harness_step(11, '기타 연결', (name, p.ref), (None, other_end), '', p.note.split(' ')[-1] if 'AWG' in p.note else '', '06-기판-납땜 7절', []))
            print(f'경고: {NAME[name]} {p.ref}가 06 7절 표에 없어 일반 단계로 만듦')
    return out


def chapter_harness(used):
    out = []
    bp = bumps()
    for name in ('pad-ctrl', 'pad-data', 'pad-input'):
        b, (ox, oy) = BOARDS[name], ORIGIN[name]
        st = St(11, josa(NAME[name], '을', '를') + ' 판 밑에 붙입니다')
        where = f'위치: 판 밑면 x {ox - 1.27:.1f}~{ox + (b.cols - 1) * P + 1.27:.1f} · y {oy - 1.27:.1f}~{oy + (b.rows - 1) * P + 1.27:.1f}.'
        if name in PCBS:                                       # PCB 판: 돌기 자리 둘레 납땜 면에 구리가 없다(06 8절)
            st.panel(pn(name), 'B', [], [], [('ring', plate_to_pcb(name, xy), '받침') for xy in bp.get(name, [])])
            where += f' {fshort(name, "B")}이 판 쪽입니다. 돌기 자리 둘레에는 {fshort(name, "B")} 구리가 없어 돌기가 마스크 면에 앉습니다.'
        else:
            st.panel(name, 'B', [], [], [('ring', ((x - ox) / P, (y - oy) / P), '받침') for x, y in bp.get(name, [])])
            where += f' 구멍 {st.H(name, (0, 0))} = 판 ({ox:.2f}, {oy:.2f}).'
        todo = [where,
                '납땜 면을 판 밑면 받침 돌기(높이 1.5, Ø3)에 얹고 모서리 두 곳 이상을 핫멜트로 판에 붙입니다.'
                + (' 핫멜트는 1212에서 15 mm 이상 떨어진 모서리에만 씁니다.' if name == 'pad-input' else ''),
                ('받침 돌기 자리(판 좌표): ' + '·'.join(f'({x:g}, {y:g})' for x, y in bp[name]) + ' — 그림의 보라 동그라미. 돌기가 납땜한 패드나 전선 위에 오지 않는 자리입니다. 기판이 기울면 그 자리에 납이 튀어나왔는지 봅니다.') if bp.get(name) else '']
        if name == 'pad-input' and name in PCBS and bp.get(name):
            g = pcb_pads(name, 'Q-P4')['4']
            x, y = min(bp[name], key=lambda xy: math.dist(plate_to_pcb(name, xy), g))
            todo.append(f'받침 돌기 ({x:g}, {y:g})는 납땜 면의 Q-P4 G 다리 패드 바로 곁입니다(06-기판-납땜 8절). 핫멜트 전에 기판 외형을 판의 표시에 '
                        '정확히 맞추고, 돌기가 그 패드 납에 올라타 기판이 뜨지 않았는지 봅니다.')
        if name == 'pad-input':
            todo.append('470 µF 두 개의 몸체를 기판 왼쪽 판 밑면 x 141~159 · y 15~31에 눕혀 핫멜트로 붙입니다(지름 8.5 + 핫멜트 1.0 ≤ 9.5).')
        st.set(prepare=f'{NAME[name]} · 핫멜트', todo=todo,
               why='기판 아래 부품 높이 6.4 mm와 납땜 면 틈 1.5 mm가 이 받침 위에서 정해집니다(06-기판-납땜 8절).',
               check='기판이 받침 돌기 위에서 흔들리지 않고, 받침 자리와 납땜 면 패드·전선이 겹치지 않습니다.')
        out.append(finish(st))
    ch11, ch12 = harness_steps(used)
    zp = PART_OF['pad-ctrl']['U-P1']
    addr = []
    for i, g in addr_lines():                                                                  # 먹스 주소(표에 패드 없음)
        st = St(11, f'먹스 주소 S{i}: Zero {g} 선을 M0~M6 S{i}에 잇습니다')
        if 'pad-ctrl' in PCBS:
            hole = pcb_pads('pad-ctrl', 'U-P1').get(g)
            st.panel(pn('pad-ctrl'), 'F', [], [], [('ring', hole, g.replace('GPIO', 'G'))] if hole else [])
        else:
            hole = zp.pins.get(g)
            st.panel('pad-ctrl', 'A', [], [], [('ring', hole, g.replace('GPIO', 'G'))] if hole else [])
        st.set(prepare=f'08장에서 Zero에 단 "S{i}" 선 · AWG30',
               todo=[f'Zero {g} 쪽 끝(08장)의 다른 끝을 SIG 묶음과 같은 길로 보내 M0 S{i}에 납땜합니다.',
                     f'같은 굵기 선으로 M0 S{i} → M1 S{i} → … → M6 S{i}를 이어 갑니다.'],
               why='먹스 7개가 같은 번호의 채널을 함께 고릅니다(02-패드 4절).',
               check=f'연속성: Zero {g} 쪽 끝 – M0~M6 S{i} 일곱 곳 모두 삐. 다른 주소선과는 소리가 나지 않습니다.')
        st.photos = [{'key': 'mux', 'ref': 'M0~M6'}, {'key': 'zero', 'detail': g}]
        addr.append(finish(st))
    at = max((k + 1 for k, d in enumerate(ch11) if any(NET_OF['pad-ctrl'].get(r, '').startswith('ADC_')
                                                       for r in d['args']['boards'].get('pad-ctrl', {}).get('parts', []))), default=0)
    ch11[at:at] = addr
    out += ch11 + leftover_pad_steps(used)
    fets, bypass, heavy, caps, adp_plus, adp_minus, prot = input_roles()
    js = bypass.get((prot.ref, 'S')) if prot else None
    st = St(11, '세 기판을 이은 뒤 +5V_LED–GND를 다시 잽니다', '시험 담당 필요')
    if 'pad-input' in PCBS:
        ends = [(p, lab) for p, lab in ((js, '+5V_LED'), (adp_minus, 'GND')) if p]
        st.panel(pn('pad-input'), 'F', [], [], [('ring', pcb_pads('pad-input', p.ref)['1'], lab) for p, lab in ends])
        vp = wire_at(st, 'pad-input', js.ref, '자리') if js else ''
        gnd = wire_at(st, 'pad-input', adp_minus.ref, '자리') if adp_minus else ''
    else:
        g = adp_minus.pins[''] if adp_minus else bus_hole('pad-input', 'GND')
        st.panel('pad-input', 'A', [], [], ([('ring', js.pins[''], '+5V_LED')] if js else []) + [('ring', g, 'GND')])
        vp, gnd = st.H('pad-input', js.pins['']) if js else '', st.H('pad-input', g)
    st.set(prepare='AC 코드·USB를 뽑은 상태 · 멀티미터',
           todo=[f'저항 모드로 입력 기판 +5V_LED 모선 {vp} – GND 모선 {josa(gnd, "을", "를")} 잽니다.',
                 '470 µF가 충전되며 값이 오르니 안정된 뒤 1 kΩ 이상이면 합격입니다(02-패드 10.2절 (e)).'],
           why='버퍼 전원선을 이으면서 생긴 단락을 전원 전에 찾습니다.',
           check='+5V_LED–GND 값을 기록했고 1 kΩ 이상입니다. 불합격이면 전원을 넣지 않고 버퍼 전원선부터 다시 봅니다.')
    out.append(finish(st))
    out.append(K(196))
    st = St(11, '시험 프로그램 pad_test 개정본을 올립니다', '프로그램 필요')
    if 'pad-ctrl' in PCBS:
        up = pcb_pads('pad-ctrl', 'U-P1')
        st.panel(pn('pad-ctrl'), 'F', [], [], [('ring', up[g], '') for g in (f'GPIO{cd.LED_EN_GPIO}', 'GPIO38') if g in up])
    else:
        ptest = [x for x in (zp.pins.get(f'GPIO{cd.LED_EN_GPIO}'), zp.pins.get('GPIO38')) if x]
        st.panel('pad-ctrl', 'A', [], [], [('ring', x, '') for x in ptest])
    st.set(prepare='PC · 데이터 전송 가능한 USB-C 케이블 · 어댑터 AC 코드는 뽑은 상태',
           todo=['USB만 꽂고 pad_test 개정본을 Zero에 올립니다.',
                 f'시리얼 창에 "# ADAPTER OFF"가 나오면 개정본입니다. 어댑터가 없으니 LED_EN(GPIO{cd.LED_EN_GPIO})은 LOW 그대로입니다.'],
           why=f'개정본은 GPIO38(어댑터 있음) 확인 → GPIO{cd.LED_EN_GPIO} HIGH → 20 ms 뒤 검정 프레임 순서로 켭니다(02-패드 10.2절).',
           check='"# ADAPTER OFF" 줄을 확인했습니다.')
    st.d['source'] = ''
    st.photos = [{'key': 'zero'}]
    out.append(finish(st))
    return out, ch12


# ---------------------------------------------------------------- LED 줄 배선(12장)
def chapter_led(ch12):
    out = [K(i) for i in [153] + list(range(168, 188))] + ch12 + [K(188)]
    _, _, heavy, _, _, _, _ = input_roles()
    far = [p for p in heavy if '어댑터' not in p.note]
    if far:
        st = St(12, '입력 기판 18 AWG 두 선을 오른쪽 모선 뒤 끝에 잇습니다')
        pcb = 'pad-input' in PCBS
        st.panel(pn('pad-input') if pcb else 'pad-input', 'F' if pcb else 'A', [], [],
                 [('ring', pcb_pads('pad-input', p.ref)['1'] if pcb else p.pins[''], NET_OF['pad-input'].get(p.ref)) for p in far])
        st.set(prepare='10장에서 입력 기판에 단 18 AWG 선 · AC 코드·USB는 뽑은 상태',
               todo=[f'입력 기판 {wire_at(st, "pad-input", p.ref, "자리")}의 {NET_OF["pad-input"].get(p.ref)} 선 끝을 오른쪽 {"+ " if "+" in NET_OF["pad-input"].get(p.ref, "") else "GND "}모선 뒤 끝에 납땜합니다.' for p in far]
                    + ['길이는 약 0.04 m입니다(02-패드 5.3절).'],
               why='LED 전원은 입력 기판 → 오른쪽 모선 → 앞쪽 가로선 → 왼쪽 모선으로 16줄 양 끝에 갑니다.',
               check='연속성: 입력 기판 각 모선–오른쪽 같은 극 모선 삐. + 모선–GND 모선 사이는 단락이 아닙니다.')
        st.photos = [{'key': 'strip'}, {'key': 'wire'}]
        out.append(finish(st))
    return out + [K(198), K(199)]


# ---------------------------------------------------------------- 도크(14장)
def chapter_dock():
    out = [K(205)]
    name, b = 'dock-input', BOARDS['dock-input']
    pcb = name in PCBS                                         # PCB 판(06 6.2절): C-D 다리 → 모선 → 어댑터 선 → 극성
    adp = wire_pads(name, lambda p: '어댑터' in p.note)
    bus_in = wire_pads(name, lambda p: '버스' in p.note)
    cdp = wire_pads(name, lambda p: 'C-D' in p.note)
    if pcb:
        out.append(pcb_intro(14, name, [
            '윗면에는 마스크 없는 구리 띠 두 줄이 판 길이만큼 있습니다. 실크 +5V 쪽이 + 띠, GND 쪽이 − 띠입니다. 모든 선·다리 자리가 제 띠 안에 있습니다.',
            '윗면 DC 끝(어댑터 선 자리 쪽)에는 띠마다 안쪽 곁에 실크 + · −가 있습니다.',
            '아랫면에는 C-D 다리 구멍 링 두 개와 그 곁의 실크 + · −만 있습니다.'],
            '판 이름 실크가 아랫면에 있고, 윗면 +5V·GND 실크와 DC 끝 + · −, 아랫면 + · − 표시를 찾았습니다.'))
    else:
        out += check_steps(14, name, (f'도크 입력 기판을 {b.cols}열 × {b.rows}행으로 자릅니다', 'VLT-PCB008 남은 조각 · 칼·자·줄',
                                      [f'VLT-PCB008 남은 조각에서 {b.cols}열 × {b.rows}행({b.cols * P:.1f} × {b.rows * P:.1f} mm)을 자릅니다.',
                                       '윗면(모선 쪽)에 + 줄과 − 줄을 펜으로 표시합니다(06-기판-납땜 6.2절).'],
                                      f'구멍이 {b.cols}열 × {b.rows}행이고 바깥 구멍 링이 온전합니다.'))
        assert not via_chains(name)
        out += [wire_step(14, name, r) for r in bridge_runs(name, range(len(b.wires)))]
    st = St(14, '도크 어댑터 극성을 자르기 전후 두 번 잽니다', '시험 담당 필요')
    if pcb:
        st.panel(pn(name), 'F', [], [])
    else:
        st.panel(name, 'A', [], [])
    st.set(prepare='GST25A05-P1J 어댑터 · 멀티미터 · 아직 자르지 않은 DC 선',
           todo=['자르기 전 플러그 단자에서 무부하 4.75~5.25 V를 잽니다. 범위 밖이면 자르지 않고 교환을 문의합니다. 잰 뒤 AC 코드를 뽑습니다.',
                 'AC 코드를 뽑은 상태에서 플러그 부트 바로 뒤를 자릅니다.',
                 '두 심을 벌리고 AC를 켜 4.75~5.25 V를 다시 재고 + 심을 표시합니다. 그다음 AC 코드를 뽑습니다(03-도크 5절 1~3).'],
           why='잭·퓨즈 없이 DC 선을 입력 기판에 바로 납땜합니다. 극성은 잰 값으로만 정합니다.',
           check='자르기 전·납땜 전 두 전압과 + 심 표시를 기록했습니다.')
    st.d['source'] = ''
    st.photos = [{'key': 'dock-power'}]
    out.append(finish(st))

    def cd_step():
        pp = next((p for p in cdp if '+' in p.note), cdp[0])
        pm = next((p for p in cdp if p is not pp), None)
        st = St(14, 'C-D 470 µF 다리 → ' + '·'.join(pcb_at(name, p.ref, '구멍') if pcb else pt(p.pins['']) for p in cdp))
        st.take(name, [p.ref for p in cdp])
        wire_panel(st, name, [p.ref for p in cdp])
        hp, hm = wire_at(st, name, pp.ref, '구멍'), wire_at(st, name, pm.ref, '구멍') if pm else ''
        how = (f'{fshort(name, pp.entry)}에서 넣어 {fshort(name, pp.face)}에서 납땜합니다.' if pp.entry else f'{fshort(name, pp.face)} 패드 위에 얹어 납땜합니다.')
        todo = ['몸체는 바닥판 밑면에 핫멜트로 붙입니다(기판 위에 눕히면 아래 공간 10 mm를 넘습니다).',
                f'+ 다리 → {hp}' + (f', − 띠 쪽 다리 → {hm}' if pm else '') + f'. 다리를 {how} 극성을 다시 봅니다.']
        if pcb:
            todo += ['모선보다 먼저 넣습니다. 모선을 먼저 얹으면 구멍이 덮입니다.',
                     f'{fshort(name, pp.face)} 실크의 + · −(각 구멍 곁)로 극성을 다시 보고, 다리 끝을 짧게 자릅니다.']
        st.set(prepare=f'C-D 삼영 KMG 470 µF 16 V · + → {hp}' + (f', − → {hm}' if pm else ''), todo=todo,
               why='어댑터 입구의 짧은 전압 흔들림을 받습니다(03-도크 2절).',
               check=f'+ 다리가 {NET_OF[name].get(pp.ref)} {"띠" if pcb else "모선"}, − 다리가 {NET_OF[name].get(pm.ref) if pm else "GND"} '
                     f'{josa("띠" if pcb else "모선", "과", "와")} 연속입니다.' + ''.join(near_text(st, name, p.ref) for p in cdp))
        st.photos = [{'key': 'capacitor-electrolytic', 'ref': 'C-D'}]
        return finish(st)
    if pcb and cdp:                                            # 다리를 먼저 넣고 모선은 그 곁으로(06 6.2절)
        out.append(cd_step())
        out += strip_steps(14, name, '도크 어댑터 전류(딸꾹질 때 최대 약 6 A)는 띠 구리가 아니라 모선이 나릅니다(06-기판-납땜 6.2절).',
                           ['C-D 다리 자리에서는 모선이 다리 곁을 지나게 하고 다리와 함께 납땜합니다. 다리를 먼저 넣었으므로 구멍 위를 덮지 않습니다.'])
    for p in adp:
        st = St(14, f'{p.note} → 도크 입력 ' + (pcb_at(name, p.ref, '자리') if pcb else pt(p.pins[""])))
        st.take(name, [p.ref])
        wire_panel(st, name, [p.ref])
        at = wire_at(st, name, p.ref, '자리')
        lay = ([f'16 AWG 끝 피복을 4 mm 이하로 벗기고 납을 먹입니다.',
                f'벗긴 끝을 {NET_OF[name].get(p.ref)} 띠 방향(띠를 따라)으로 모선 위에 눕혀 {at}에서 납땜합니다. 띠에 직각으로 두면 벗긴 끝이 다른 띠에 닿을 수 있습니다.']
               if pcb else [f'선 끝을 {NET_OF[name].get(p.ref)} 모선 끝 {at} 위에 얹어 납땜합니다. 구멍에 넣지 않습니다.'])
        st.set(prepare=f'{p.note} · 도크 입력 기판 ' + (at if pcb else f'{p.ref} {at}'),
               todo=['AC 코드를 뽑은 상태입니다.' + (' + 심은 앞 단계에서 표시한 심입니다.' if '+' in p.note else ''), *lay,
                     '케이블타이로 선을 묶어 납땜점에 당김이 가지 않게 합니다.'],
               why='도크 여섯 칸에 나눌 공통 전원의 입구입니다.',
               check=f'연속성: 선 끝–{at} 삐. 두 모선 사이는 단락이 아닙니다.' + near_text(st, name, p.ref))
        st.photos = [{'key': 'dock-power'}]
        out.append(finish(st))
    plus = next((p for p in adp if '+' in p.note), None)
    minus = next((p for p in adp if p is not plus), None)
    st = St(14, ('버스 전에' if pcb else '콘덴서·버스 전에') + ' 입력 기판 극성을 확인합니다', '시험 담당 필요')
    if pcb:
        st.panel(pn(name), 'F', [], [], [('ring', pcb_pads(name, p.ref)['1'], '') for p in adp])
    else:
        st.panel(name, 'A', [], [], [('ring', p.pins[''], '') for p in adp])
    measure = (f'AC를 켜고 + 모선 {wire_at(st, name, plus.ref, "자리")}(빨강)–− 모선 {wire_at(st, name, minus.ref, "자리")}(검정)이 '
               '+4.75~5.25 V인지 잽니다(03-도크 5절 4).' if plus and minus else 'AC를 켜고 + 모선(빨강)–− 모선(검정)이 +4.75~5.25 V인지 잽니다(03-도크 5절 4).')
    st.set(prepare='멀티미터 DC V · 도크 어댑터',
           todo=(['AC를 켜기 전에 표시한 + 심이 DC 끝 실크 +(+5V) 쪽 띠에 납땜됐는지 눈으로 봅니다.', measure,
                  '값이 음수면 두 심이 바뀌어 C-D가 거꾸로 걸린 것입니다. 곧바로 AC 코드를 뽑고 두 심을 바꿔 다시 납땜한 뒤, C-D를 새 470 µF로 바꿉니다. '
                  'C-D 다리는 모선과 함께 납땜돼 있으므로, 그 자리(가운데 C-D 다리 곁)의 모선 납을 녹여 다리를 뽑고 새 C-D를 넣은 뒤 모선과 함께 다시 납땜합니다. '
                  '확인 뒤 AC 코드를 뽑습니다.'] if pcb else
                 [measure, '값이 음수면 두 심이 바뀐 것입니다. AC 코드를 뽑고 다시 납땜합니다. 확인 뒤 AC 코드를 뽑습니다.']),
           why=('PCB 판은 C-D 다리를 모선보다 먼저 넣어 C-D가 붙은 채로 잽니다(06-기판-납땜 6.2절). 버스를 잇기 전에 입력 극성을 확정합니다.' if pcb else
                'C-D(극성 있음)와 버스를 잇기 전에 입력 극성을 확정합니다.'),
           check='+ 모선이 + 전압임을 기록했고 AC 코드를 뽑았습니다.')
    out.append(finish(st))
    if cdp and not pcb:
        out.append(cd_step())
    name, b = 'dock-pogo', BOARDS['dock-pogo']
    pcb = name in PCBS                                         # PCB 판(06 6.1절)
    ox, oy = dock.POGO_ORIGIN
    fa, fb = fshort(name, 'A'), fshort(name, 'B')
    if pcb:
        hole = {r: PCBS[name]['part'][r] for r in ('H1', 'H2') if r in PCBS[name]['part']}
        d = {c['drill'] for p in hole.values() for c in p['custom']}
        out.append(pcb_intro(14, name, [
            '칸마다 1장, 모두 6장을 이 장의 띠 단계 순서대로 똑같이 만듭니다.',
            f'{fa}은 바닥판 밑면에 밀착합니다. 포고 핀 링 말고는 구리가 없습니다.',
            '앞 가장자리(나사 구멍 쪽)는 만능기판 띠보다 조금 넓습니다(06-기판-납땜 6.1절). 포고 핀·나사 구멍 자리는 같습니다.'],
            f'판 이름 실크가 {fa}에 있고, 나사 구멍 두 개가 Ø{"·".join(f"{x:g}" for x in sorted(d))} 비도금 구멍입니다.'))
        st = St(14, '포고 띠 나사 구멍 H1·H2를 확인합니다')
        st.P(name, *hole)
        st.panel(pn(name), 'B')
        st.set(prepare='M2x5 둥근머리 탭핑(칸마다 2개)',
               todo=[f'나사 구멍 {"·".join(hole)}는 이미 Ø{"·".join(f"{x:g}" for x in sorted(d))} 비도금 구멍입니다. 넓히지 않습니다. 포켓 안쪽 면 밖, 벽 아래 자리입니다.',
                     f'나사 머리(Ø3.8)는 {fb}에 옵니다. 그 둘레에는 구리가 없고, 납땜·전선을 두지 않습니다.'],
               why='띠를 바닥판 밑면에 밀착해 고정해야 포고 핀 높이가 맞습니다(03-도크 3.2절).',
               check='M2 나사가 구멍을 걸리지 않고 지납니다.')
        out.append(finish(st))
    else:
        out += check_steps(14, name, (f'도크 포고 띠 6장을 {b.cols}열 × {b.rows}행으로 자릅니다', 'VLT-PCB008 남은 조각 · 칸마다 1장, 모두 6장',
                                      [f'VLT-PCB008 남은 조각에서 {b.cols}열 × {b.rows}행({b.cols * P:.1f} × {b.rows * P:.1f} mm)을 6장 자릅니다. 이 장의 띠 단계는 6장 모두 같은 순서로 합니다.',
                                       f'0열 0행 구멍 중심 = 칸 중심 + ({ox:g}, {oy:g}) mm. 0행이 앞벽 쪽입니다.'],
                                      '6장 모두 구멍 수가 맞고 바깥 구멍 링이 온전합니다.'))
        sc = sorted(b.removed)
        if sc:
            st = St(14, '포고 띠 나사 구멍을 넓힙니다')
            st.panel(name, 'B', [], [])
            st.set(prepare='드릴 Ø2.2 · M2x5 둥근머리 탭핑(칸마다 2개)',
                   todo=[f'나사 구멍 {st.R(name, sc)}을 Ø2.2로 넓힙니다. 포켓 안쪽 면에서 2.3 mm 밖, 벽 아래 자리입니다.',
                         '나사 머리(Ø3.8)는 아랫면에 옵니다. 그 둘레(붉은 영역)에는 납땜·전선을 두지 않습니다.'],
                   why='띠를 바닥판 밑면에 밀착해 고정해야 포고 핀 높이가 맞습니다(03-도크 3.2절).',
                   check='M2 나사가 구멍을 걸리지 않고 지납니다.')
            out.append(finish(st))
    for p in [p for p in b.parts if p.pkg == 'MODULE']:
        x = p.pins['']
        st = St(14, f'포고 핀 {p.ref} → ' + (f'{p.ref} 자리' if pcb else pt(x)))
        if pcb:
            st.P(name, p.ref)
            st.panel(pn(name), 'F')
            at = f'{p.ref} 구멍(실크 {p.ref})'
        else:
            st.take(name, [p.ref])
            st.panel(name, p.face)
            at = st.H(name, x)
        st.set(prepare=f'Mill-Max {p.value} · {p.note} · 칸 중심 + ({ox + x[0] * P:g}, {oy + x[1] * P:g}) mm',
               todo=[f'포고 핀 꼬리를 {fshort(name, p.face)}에서 {at}에 꽂아 어깨가 {fshort(name, p.face)}에 닿게 합니다.',
                     f'{fshort(name, other(p.face))}에서 납땜합니다. 납이 {fshort(name, p.face)}으로 올라오지 않게 짧게 대고 뗍니다.',
                     f'{fshort(name, p.face)}은 바닥판 밑면에 밀착하는 면이라 핀 어깨 말고는 아무것도 없어야 합니다.'],
               why='큐브 바닥 접점(P1 +, P2 GND)이 이 핀 끝에 닿아 충전됩니다.',
               check=f'핀이 기울지 않았고 {fshort(name, p.face)}에 납이 없습니다. 연속성: 핀 끝–'
                     + (f'{fshort(name, other(p.face))} {p.ref} 패드' if pcb else f'{st.H(name, x)} 패드') + ' 삐.')
        st.photos = [{'key': 'pogo', 'ref': p.ref}]
        out.append(finish(st))
    if not pcb:
        out += [wire_step(14, name, r) for r in bridge_runs(name, range(len(b.wires)))]
    ptc = wire_pads(name, lambda p: 'RXEF' in p.note or 'PTC' in p.ref)
    if ptc:
        refs = [p.ref for p in ptc]
        st = St(14, 'PTC(RXEF050) 다리를 ' + '·'.join(pcb_at(name, r, '자리') if pcb else pt(p.pins['']) for r, p in zip(refs, ptc)) + '에 얹습니다')
        st.take(name, refs)
        wire_panel(st, name, refs)
        hs = '·'.join(wire_at(st, name, r) for r in refs) if pcb else st.HL(name, [p.pins[''] for p in ptc])
        st.set(prepare=f'Littelfuse RXEF050 · 칸마다 1개 · {hs}',
               todo=[f'다리를 구멍에 넣지 않고 {fshort(name, ptc[0].face)} {hs}' + ('' if pcb else ' 패드') + '에 눕혀 얹어 납땜합니다.',
                     '몸체는 띠의 PTC 자리 쪽 가장자리(포켓 가운데 쪽) 밖 공중에 두어 바닥판(ASA)에서 띄웁니다. 나사 구멍 쪽으로 두지 않습니다.'],
               why='한 칸에 이상 전류가 흐르면 그 칸의 PTC만 끊어 나머지 칸 충전을 지킵니다.',
               check='저항: ' + ('–'.join(wire_at(st, name, r) for r in refs) if pcb else st.HL(name, [p.pins[''] for p in ptc], '–'))
                     + ' 0.5~1.2 Ω(측정선 저항 뺌).' + ''.join(near_text(st, name, r) for r in refs))
        st.photos = [{'key': 'ptc'}]
        out.append(finish(st))
    bus_pg = wire_pads(name, lambda p: '버스' in p.note)
    for pi in bus_in:
        sign_ = '+' if '+' in pi.note else '−'
        pg = next((p for p in bus_pg if (('+' in p.note) == (sign_ == '+'))), None)
        src = pcb_at('dock-input', pi.ref, '자리') if 'dock-input' in PCBS else pt(pi.pins[""])
        dst = (pcb_at(name, pg.ref, '자리') if pcb else pt(pg.pins[""])) if pg else ''
        st = St(14, f'버스 {sign_} 선: 도크 입력 {src} → 띠 1~6' + (f' {dst}' if pg else ''))
        st.take('dock-input', [pi.ref])
        wire_panel(st, 'dock-input', [pi.ref])
        todo = [f'AWG22 한 가닥 끝을 도크 입력 기판 {wire_at(st, "dock-input", pi.ref, "자리")} 모선 끝에 얹어 납땜합니다.']
        if pg:
            st.take(name, [pg.ref])
            wire_panel(st, name, [pg.ref])
            todo.append(f'칸 순서(1 → 6)로 이어 가며, 칸마다 피복을 3~4 mm 벗긴 자리를 그 칸 띠 {fshort(name, pg.face)} {wire_at(st, name, pg.ref)}'
                        + ('' if pcb else ' 패드') + '에 얹어 납땜합니다.')
            if pcb:
                w = PCBS[name]['wire'][pg.ref]
                todo.append(f'{pcb_at(name, pg.ref)}는 {w["w"]:g} × {w["h"]:g} mm로 세로(그림 위아래)로 깁니다. 벗긴 자리를 패드의 긴 쪽을 따라 세로로 눕힙니다.'
                            + (' 가로로 두면 벗긴 부분이 곁의 P+(다른 넷) 포고 핀 링에 닿아 PTC를 건너뜁니다.' if sign_ == '+' else '')
                            + (f' {pcb_at(name, pg.ref)}와 P+ 사이 실크 세로 줄(멈춤 선)을 넘지 않습니다.' if any(s['why'].startswith('버스') for s in PCBS[name]['spec'].get('silk', [])) and sign_ == '+' else ''))
        todo.append('+ 선과 − 선이 서로 닿지 않게 칸 사이를 정리합니다.')
        st.set(prepare=f'{pi.note} · 칸 1~6 띠', todo=todo,
               why='여섯 칸이 같은 버스에서 전원을 받습니다(06-기판-납땜 7절, 03-도크 2절).',
               check=f'연속성: 입력 {wire_at(st, "dock-input", pi.ref, "자리")} – 칸 1~6 띠' + (f' {wire_at(st, name, pg.ref)}' if pg else '') + ' 여섯 곳 모두 삐.'
                     + near_text(st, 'dock-input', pi.ref) + (near_text(st, name, pg.ref) if pg else ''))
        st.photos = [{'key': 'dock-power'}, {'key': 'pogo'}]
        out.append(finish(st))
    st = St(14, '도크 첫 전원 전 저항을 잽니다', '시험 담당 필요')
    if pcb:
        st.panel(pn(name), 'B', [], [], [('ring', pcb_pads(name, p.ref)['1'], '버스') for p in bus_pg])
    else:
        st.panel(name, 'B', [], [], [('ring', p.pins[''], '버스') for p in bus_pg])
    st.set(prepare='AC 코드를 뽑은 상태 · 멀티미터',
           todo=['버스 + – GND: 10 kΩ 이상(C-D 충전으로 오르다 멈춘 값, 30 s 뒤).',
                 '칸마다 + 포고 – 버스 +: 0.5~1.2 Ω(PTC, 측정선 저항 뺌). − 포고 – 버스 GND: 0.3 Ω 이하.',
                 '이웃 칸 포고끼리 단락이 없습니다(03-도크 5절 6).'],
           why='도크에는 퓨즈가 없습니다. 전원을 넣기 전에 단락과 PTC 연결을 찾습니다.',
           check='세 값과 칸별 결과를 기록했습니다. 불합격이면 전원을 넣지 않습니다.')
    out.append(finish(st))
    return out + [K(215), K(216)]


# ---------------------------------------------------------------- 남기는 단계의 옛 문구 고침
def kept_patches(base):
    """옛 핀(GPIO40 = LED 허용 등)·옛 A2 구멍·옛 기판 문구만 고친다."""
    j_hold = a2.pin_hole('J_HOLD')
    ed = {}

    def sub(i, field, old, new, k=None):
        s = base[i - 1]
        v = s[field] if k is None else s[field][k]
        assert old in v, (i, field, old)
        v = v.replace(old, new)
        if k is None:
            ed.setdefault(i, {})[field] = v
        else:
            lst = list(ed.get(i, {}).get(field, s[field]))
            lst[k] = v
            ed.setdefault(i, {})[field] = lst

    sub(8, 'todo', 'GPIO40 HIGH', 'GPIO17 HIGH', 1)
    if PCB:
        sub(10, 'todo', 'A2는 우리가 부품을 납땜하는 만능기판입니다.', 'A2는 우리가 부품을 납땜하는 기판(주문한 2층 PCB)입니다.', 0)
    sub(86, 'todo', 'J_HOLD (2, 3)', 'HOLD 패드(J_HOLD)' if PCB else f'J_HOLD ({j_hold[0]},{j_hold[1]})', 0)
    sub(199, 'todo', 'GPIO40은 LOW', 'GPIO17(LED_EN)은 LOW', 0)
    sub(199, 'todo', 'GPIO40을 HIGH로', 'GPIO17을 HIGH로', 1)
    sub(199, 'check', 'GPIO40 HIGH', 'GPIO17 HIGH')
    sub(219, 'todo', 'GPIO40 HIGH', 'GPIO17 HIGH', 0)
    for i in range(146, 153):
        r = i - 146
        old = re.search(rf'M{r}\.SIG는 GPIO\d+입니다\.', base[i - 1]['todo'][2]).group(0)
        sub(i, 'todo', old, f'M{r}.SIG는 제어 기판 J_SIG{r}을 거쳐 Zero GPIO{ADC_GPIO[r]}로 갑니다.', 2)
    for i in (200, 201, 202, 204):
        sub(i, 'note', 'Q-P1~Q-P4까지 포함한 제어 기판·입력 기판의 최종 홀 배치·모듈 실제 높이는 별도 확정 사항입니다.',
            '제어·데이터·입력 기판의 구멍 배치는 06-기판-납땜 기준이고, 모듈 실제 높이는 T0에서 잽니다.')
    sub(203, 'note', 'Q-P1~Q-P4를 포함한 기판의 최종 홀 배치·모듈 실제 높이는 별도 확정 사항입니다.',
        '기판 구멍 배치는 06-기판-납땜 기준이고, 모듈 실제 높이는 T0에서 잽니다.')
    ed.setdefault(198, {})['todo'] = base[198 - 1]['todo'][1:]          # (e) 검사는 11장 끝으로 옮김
    ed[118] = {'title': '충전 모듈을 붙인 A2의 자리를 맞춰 봅니다',
               'todo': ['05장에서 캡톤·폼테이프 위에 붙인 충전 모듈이 A2 윗면 2~8행 쪽에 있습니다. 모듈 뒷단은 A2 뒷단보다 약 0.5 mm 안쪽인 CAD 기준입니다.',
                        '셀 커넥터 결합 쌍은 뒤-왼쪽 기둥 공간에 세로로 둡니다(01-큐브 7절 14단계). 실측 크기가 공간을 넘으면 외함을 먼저 수정합니다.',
                        base[118 - 1]['todo'][2]]}
    _, _, leads = zero()
    zp = PART_OF['pad-ctrl']['U-P1'].pins
    top = [g[4:] for _, g in addr_lines() if g not in zp]
    ed[126] = {'todo': [f'공식 핀 사진에서 USB를 위로 둡니다. 이 설계는 외곽 반구멍(캐스텔레이션)과 밑면 패드 {"·".join(n[4:] for n, _ in leads)}'
                        + (f', 윗면 패드 {"·".join(top)}' if top else '') + '를 씁니다(02-패드 8절).',
                        '밑면 패드 선은 Zero를 기판에 올리기 전에 먼저 답니다(이 장 뒤쪽). 18·39·42·45 밑면 패드는 쓰지 않습니다.',
                        '5V와 GPIO6 반구멍은 납땜하지 않습니다. 내부 패드 위치는 사진의 글자와 대조합니다.']}
    ed[127] = {'todo': ['패드에는 Zero 1개만 붙입니다(구매 3, 장착 1). 나머지는 캐스텔레이션·밑면 패드 재작업 대비와 BLE 역할 분리 예비입니다.',
                        '비워 두는 핀: GPIO15·16(윗면 패드), 43·44(반구멍은 기계 고정 다리만), 6(안테나 아래라 납땜 안 함). 39는 재보정 버튼 자리지만 버튼이 없고 밑면 패드라 인출하지 않습니다. 18·42·45·21은 쓰지 않습니다.',
                        '예비 Zero는 역할 분리 때만 판 밑 앞쪽 띠에 답니다. 자기 USB-C로 전원을 받고 GND만 공통으로 합니다(02-패드 8절).'],
               'check': 'GPIO15·16·6·39에 선이 없고, 43·44에는 고정 다리만 있으며, 예비 Zero 자리가 비어 있습니다.'}
    ed[136] = {'title': '먹스마다 100 nF를 VCC–GND에 붙입니다', 'prepare': '100 nF 세라믹 7개(CM0~CM6)',
               'todo': ['각 먹스의 VCC와 GND 바로 옆에 100 nF 세라믹(CMr)을 하나씩 둡니다. 방향이 없습니다.',
                        '콘덴서는 전원선 중간에 직렬로 넣지 않고, VCC와 GND 사이에 두 다리가 각각 붙습니다.',
                        '먹스 전원의 100 µF(C-MB)·100 nF(C-MF)와 10 Ω(RF)은 제어 기판에 있습니다(08장).'],
               'check': '먹스 7개마다 VCC–GND 사이에 100 nF가 하나씩 있습니다.'}
    return ed


# ---------------------------------------------------------------- 그림
HI, HI2, DONE, FACE = '#e67e22', '#c0392b', '#a6acaf', '#e9f2ea'


def esc(s):
    return html.escape(str(s), quote=True)


def tx(x, y, s, size=12, fill='#1b2631', bold=False, anchor='', halo=False):
    a = f' text-anchor="{anchor}"' if anchor else ''
    w = ' font-weight="700"' if bold else ''
    h = ' stroke="#fff" stroke-width="4" stroke-linejoin="round"' if halo else ''
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:g}"{w}{a}{h} fill="{fill}">{esc(s)}</text>'


def draw_panel(k, name, face, done_p, done_w, now_p, now_w, marks, ox, oy, scale):
    b = BOARDS[name]
    S = SCALE[name] * scale
    v = render.View(b, face, ox, oy, S)
    W, H, p = v.w * S, v.h * S, P * S
    xy = lambda x: v.xy(*perf.hole_mm(x))
    o = [tx(ox, oy - 34, f'{NAME[name]} · {b.face_names[face]}', 16 * max(scale, .85), bold=True),
         f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{W:.1f}" height="{H:.1f}" rx="5" fill="{FACE}" stroke="#2e4a3e" stroke-width="2"/>']
    for f, c0, r0, c1, r1, why in b.keepout:
        x, y, w, h = v.rect((c0 * P, r0 * P, c1 * P, r1 * P))
        dash = '' if f == face else ' stroke-dasharray="6 4"'
        o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#f5b7b1" fill-opacity=".35" stroke="#c0392b"{dash}/>')
        o.append(tx(x + 3, y + 13, why, 11, '#922b21'))
    x0, y0 = ox + 2.5 * S - p / 2, oy + 2.5 * S - p / 2
    o.append(f'<defs><pattern id="g{k}" x="{x0:.2f}" y="{y0:.2f}" width="{p:.3f}" height="{p:.3f}" patternUnits="userSpaceOnUse">'
             f'<circle cx="{p / 2:.2f}" cy="{p / 2:.2f}" r="{.72 * S:.2f}" fill="#f8f9f9" stroke="#aab7b8"/>'
             f'<circle cx="{p / 2:.2f}" cy="{p / 2:.2f}" r="{.36 * S:.2f}" fill="#fff" stroke="#95a5a6" stroke-width=".6"/></pattern></defs>'
             f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{b.cols * p:.2f}" height="{b.rows * p:.2f}" fill="url(#g{k})"/>')
    for x in sorted(b.removed):
        cx, cy = xy(x)
        o.append(f'<rect x="{cx - p / 2:.1f}" y="{cy - p / 2:.1f}" width="{p:.1f}" height="{p:.1f}" fill="{FACE}"/>'
                 f'<path d="M{cx - 5:.1f} {cy - 5:.1f}l10 10m0 -10l-10 10" stroke="#7f8c8d" stroke-width="2"/>')
    for x in sorted(b.reserved):
        cx, cy = xy(x)
        o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{.72 * S:.1f}" fill="#bfc9ca" stroke="#717d7e"/>')
    for x in sorted(b.free_ok):
        cx, cy = xy(x)
        o.append(tx(cx, cy + 4, '×', 12, '#c0392b', True, 'middle'))
    fs = 11 if S >= 11 else 9
    o.append(f'<g font-size="{fs}" fill="#566573" text-anchor="middle">')
    for c in range(b.cols):
        x, _ = v.xy(c * P, 0)
        o.append(f'<text x="{x:.1f}" y="{oy - 8:.1f}">{c}</text><text x="{x:.1f}" y="{oy + H + 15:.1f}">{c}</text>')
    for r in range(b.rows):
        _, y = v.xy(0, r * P)
        o.append(f'<text x="{ox - 12:.1f}" y="{y + 4:.1f}">{r}</text><text x="{ox + W + 12:.1f}" y="{y + 4:.1f}">{r}</text>')
    o.append('</g>')
    labels = []
    # 앞에서 한 것(회색)
    for w in (b.wires[i] for i in sorted(done_w - set(now_w))):
        if w.face != face:
            continue
        d = 'M' + 'L'.join('%.1f %.1f' % xy(x) for x in w.path)
        sw = {'bridge': f'{.8 * S:.1f}', 'bare': '3.5', 'ins': '3'}[w.kind]
        o.append(f'<path d="{d}" fill="none" stroke="{DONE}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>')
    for pp in b.parts:
        mode = 'now' if pp.ref in now_p else 'done' if pp.ref in done_p else None
        if mode:
            o += draw_part(v, S, pp, face, mode, labels)
    # 이번 단계 전선
    vias = {pp.pins[''] for pp in b.parts if pp.pkg == 'VIA'}
    for i in now_w:
        w = b.wires[i]
        d = 'M' + 'L'.join('%.1f %.1f' % xy(x) for x in w.path)
        if w.face != face:
            o.append(f'<path d="{d}" fill="none" stroke="{HI2}" stroke-width="3" stroke-dasharray="7 5" opacity=".8"/>')
            continue
        if w.kind == 'bridge':
            o.append(f'<path d="{d}" fill="none" stroke="{HI2}" stroke-width="{.8 * S:.1f}" stroke-linecap="round" opacity=".9"/>')
        else:
            o.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>'
                     f'<path d="{d}" fill="none" stroke="{HI2}" stroke-width="{4 if w.kind == "ins" else 4.5}" stroke-linecap="round" stroke-linejoin="round"/>')
        for x in (w.path[0], w.path[-1]):
            if x in vias or len(now_w) > 8:
                continue
            cx, cy = xy(x)
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.0 * S:.1f}" fill="none" stroke="{HI2}" stroke-width="2.5"/>')
            labels.append((cx, cy, pt(x)))
        if w.kind == 'ins' and len(now_w) <= 4:
            a, c = max(perf.segments(w), key=lambda st: (st[1][0] - st[0][0]) ** 2 + (st[1][1] - st[0][1]) ** 2)
            cx, cy = v.xy((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{max(.62 * S, 8):.1f}" fill="#fff" stroke="{HI2}" stroke-width="2"/>'
                     + tx(cx, cy + 4, i + 1, max(.7 * S, 10), bold=True, anchor='middle'))
    for kind, a, lab in marks:
        if kind == 'ring':
            cx, cy = v.xy(a[0] * P, a[1] * P)
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.15 * S:.1f}" fill="none" stroke="#8e44ad" stroke-width="3"/>')
            if lab:
                labels.append((cx, cy, lab))
        else:
            x, y, w, h = v.rect(((a[0]) * P, (a[1]) * P, (a[2]) * P, (a[3]) * P))
            o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#8e44ad" fill-opacity=".12" stroke="#8e44ad" stroke-width="2" stroke-dasharray="8 4"/>'
                     + tx(x + 4, y + 15, lab, 12, '#6c3483', True))
    for cx, cy, lab in dict(((round(cx), round(cy)), (cx, cy, lab)) for cx, cy, lab in labels).values():
        o.append(tx(cx + .85 * S, cy - .85 * S, lab, 12, '#fff', True, halo=True) + tx(cx + .85 * S, cy - .85 * S, lab, 12, '#7b241c', True))
    return '\n'.join(o), W, H


def draw_part(v, S, pp, face, mode, labels):
    o = []
    xy = lambda x: v.xy(*perf.hole_mm(x))
    if pp.pkg == 'WIRE':
        cx, cy = xy(pp.pins[''])
        if mode == 'done':
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{.9 * S:.1f}" fill="none" stroke="#48c9b0" stroke-width="2"/>')
        else:
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.15 * S:.1f}" fill="none" stroke="#117a65" stroke-width="4"/>')
            labels.append((cx, cy, f'{pp.ref.removeprefix("J_")} {pt(pp.pins[""])}'))
        return o
    if pp.pkg == 'JOINT':
        return o
    if pp.pkg == 'VIA':
        cx, cy = xy(pp.pins[''])
        col = '#7f8c8d' if mode == 'done' else HI2
        o.append(f'<rect x="{cx - .55 * S:.1f}" y="{cy - .55 * S:.1f}" width="{1.1 * S:.1f}" height="{1.1 * S:.1f}" fill="none" stroke="{col}" stroke-width="2"/>')
        if mode == 'now':
            labels.append((cx, cy, f'통과 {pp.ref}'))
        return o
    body = None
    for f, kind, r, _ in perf.footprints(pp):
        x, y, w, h = v.rect(r)
        if kind == 'body':
            body = (x, y, w, h, f == face)
            if f == face:
                fill = f'fill="{HI}" fill-opacity=".9" stroke="#873600" stroke-width="2"' if mode == 'now' else f'fill="{DONE}" fill-opacity=".55" stroke="#7f8c8d"'
                o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" {fill}/>')
            else:
                col = HI if mode == 'now' else '#b3b6b7'
                o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="none" stroke="{col}" stroke-dasharray="5 4" stroke-width="{2 if mode == "now" else 1.2}"/>')
        elif kind.startswith('term') and f == face:
            fill = 'fill="#fdebd0" stroke="#873600"' if mode == 'now' else 'fill="#d5d8dc" stroke="#909497"'
            o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {fill} stroke-width=".8"/>')
    smd = perf.PKG.get(pp.pkg, {}).get('kind') in ('chip', 'sod', 'sot')
    for n, x in pp.pins.items():
        cx, cy = xy(x)
        if mode == 'now':
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.0 * S:.1f}" fill="none" stroke="{HI2}" stroke-width="2.5"/>')
            lab = pin_label(pp, n)
            labels.append((cx, cy, (lab or pt(x)).replace('GPIO', 'G') if len(pp.pins) > 4 else f'{lab} {pt(x)}'.strip()))
        elif not smd or pp.face == face:
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{.42 * S:.1f}" fill="#d4ac0d"/>')
    if body and body[4]:
        x, y, w, h, _ = body
        if mode == 'now':
            o.append(tx(x + w / 2, y + h / 2 + 5, pp.ref, 14, '#fff', True, 'middle'))
        else:
            o.append(tx(x + w / 2, y + h / 2 + 4, pp.ref, 10, '#2c3e50', False, 'middle'))
    elif body and mode == 'now':
        x, y, w, h, _ = body
        o.append(tx(x + w / 2, y + h / 2 + 5, pp.ref + '(반대 면)', 13, '#fff', True, 'middle', True) + tx(x + w / 2, y + h / 2 + 5, pp.ref + '(반대 면)', 13, HI, True, 'middle'))
    return o


SEGS = re.compile(r'(?:<path d="M[\d.-]+ [\d.-]+\s*L[\d.-]+ [\d.-]+\s*" />\s*)+')
SEG = re.compile(r'<path d="M([\d.-]+) ([\d.-]+)\s*L([\d.-]+) ([\d.-]+)\s*" />')


def svg_inner(t):
    """kicad-cli SVG의 안쪽만, 작게: 날짜 제목·숨은 검색용 글 빼기, 이어진 선분(실크 글자)을 한 path로, 숫자 0.01 mm."""
    def merge(m):
        d, end = [], None
        for a, b, c, e in SEG.findall(m.group(0)):
            d.append(('' if (a, b) == end else f'M{a} {b}') + f'L{c} {e}')
            end = (c, e)
        return f'<path d="{"".join(d)}"/>'
    t = t[t.index('>', t.index('<svg')) + 1:t.rindex('</svg>')]
    t = re.sub(r'<title>.*?</title>|<desc>.*?</desc>|<text\b.*?</text>', '', t, flags=re.S)
    t = re.sub(r'-?\d+\.\d+', lambda m: f'{float(m.group(0)):.2f}'.rstrip('0').rstrip('.'), SEGS.sub(merge, t))
    return re.sub(r'\s+', ' ', t).replace('> <', '><')


@functools.cache
def pcb_base(name, face):
    """PCB 한 면 그림(단위 mm): kicad-cli pcb export svg로 구리·실크·외곽을 흑백으로 내고 층마다 색칠.
    뒷면(B)은 --mirror(그 면을 바깥에서 본 모습, x → 판 폭 − x)."""
    color = {'Cu': '#d4ac0d', 'Silkscreen': '#1b2631', 'Edge_Cuts': '#2e4a3e'}
    board = PCBS[name]['board']
    with tempfile.TemporaryDirectory() as d:
        r = pcb_build.cli('export', 'svg', '--mode-multi', '--black-and-white', '--page-size-mode', '2', '--exclude-drawing-sheet',
                          *(['--mirror'] if face == 'B' else []), '--layers', f'{face}.Cu,{face}.Silkscreen,Edge.Cuts',
                          '-o', d, str(board))
        board.with_suffix('.kicad_prl').unlink(missing_ok=True)   # KiCad 화면 설정 파일(쓰지 않음)
        assert r.returncode == 0, r.stdout + r.stderr
        return ''.join(f'<g opacity="{.6 if k == "Cu" else 1}">' + svg_inner(next(Path(d).glob(f'*{k}.svg')).read_text(encoding='utf-8'))
                       .replace('#000000', c) + '</g>' for k, c in color.items())


def draw_pcb(k, panel, face, done_p, done_w, now_p, now_w, marks, ox, oy, scale):
    """draw_panel과 같은 자리에 PCB 한 면. 이번 부품은 주황 상자(반대 면 부품은 점선), 앞에서 붙인 것은 회색."""
    name = PANEL[panel]
    spec, wires = PCBS[name]['spec'], PCBS[name]['wire']
    S = SCALE[name] * scale
    W, H = (max(v) for v in zip(*spec['outline']))
    X = (lambda x: W - x) if face == 'B' else (lambda x: x)
    poly = ' '.join(f'{X(x):g},{y:g}' for x, y in spec['outline'])
    head = PCB_FACE[face] if name == 'cube-a2' else (
        f'{BOARDS[name].face_names["A" if face == "F" else "B"]} · 바깥에서 본 모습' + ('(앞면 그림과 좌우 거울상)' if face == 'B' else ''))
    o = [tx(ox, oy - 34, f'{NAME[name]} PCB · {head}', 16 * max(scale, .85), bold=True),
         f'<g transform="translate({ox:.1f} {oy:.1f}) scale({S:.3f})"><polygon points="{poly}" fill="{FACE}"/>{pcb_base(name, face)}</g>']
    if name == 'cube-a2':
        o.append(tx(ox + W * S / 2, oy + H * S + 18, '앞(깎인 모서리 쪽)', 12, '#566573', anchor='middle'))

    def rect(ref):
        x0, y0, x1, y1 = pcb_box(name, ref)
        a, b = sorted((X(x0), X(x1)))
        return ox + a * S, oy + y0 * S, (b - a) * S, (y1 - y0) * S

    def on_face(ref):                                          # 외부 전선 스루홀 패드는 두 면 모두
        return pcb_side(name, ref) == face or pcb_tht(name, ref) and ref in wires
    for ref in sorted(set(done_p) - set(now_p)):
        if on_face(ref):
            x, y, w, h = rect(ref)
            o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="{DONE}" fill-opacity=".45"/>')
    labels = []
    for kind, a, lab in marks:                                 # 보라 = 확인할 자리(KiCad mm): 'zone' 사각형, 'ring' 점
        if kind == 'ring':
            o.append(f'<circle cx="{ox + X(a[0]) * S:.1f}" cy="{oy + a[1] * S:.1f}" r="{1.15 * S:.1f}" fill="none" stroke="#8e44ad" stroke-width="3"/>')
            if lab:
                labels.append((ox + X(a[0]) * S, oy + (a[1] - 1.3) * S, lab, 12))
        else:
            x0, x1 = sorted((X(a[0]), X(a[2])))
            x, y = ox + x0 * S, oy + a[1] * S
            o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{(x1 - x0) * S:.1f}" height="{(a[3] - a[1]) * S:.1f}" fill="#8e44ad" '
                     f'fill-opacity=".12" stroke="#8e44ad" stroke-width="2" stroke-dasharray="8 4"/>' + tx(x + 4, y + 15, lab, 12, '#6c3483', True))
    for ref in now_p:
        same = on_face(ref)
        name_ = (f'{wires[ref]["net"]} 띠' if ref.startswith('STRIP_') else ref.removeprefix('J_')) if ref in wires else ref   # 외부 전선 패드는 실크 이름, 띠는 넷 이름
        x, y, w, h = rect(ref)
        o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3" '
                 + (f'fill="{HI}" fill-opacity=".22" stroke="{HI}" stroke-width="3"/>' if same else f'fill="none" stroke="{HI}" stroke-width="2.5" stroke-dasharray="6 4"/>'))
        fb = PCBS[name]['part'].get(ref, {}).get('flat_body')
        if fb:
            a, b = sorted((X(fb[0]), X(fb[2])))
            o.append(f'<rect x="{ox + a * S:.1f}" y="{oy + fb[1] * S:.1f}" width="{(b - a) * S:.1f}" height="{(fb[3] - fb[1]) * S:.1f}" '
                     f'fill="none" stroke="{HI2}" stroke-width="2" stroke-dasharray="4 3"/>')
            labels.append((ox + (a + b) / 2 * S, oy + (fb[1] + fb[3]) / 2 * S, '몸체 자리', 12))
        labels.append((x + w / 2, y - 6, name_ if same else f'{name_}(반대 면)', 14))
        for n, lab in pcb_pin_labels(name, ref).items():
            px, py = pcb_pads(name, ref)[n]
            labels.append((ox + X(px) * S, oy + py * S + 4, lab, 12))
    for cx, cy, lab, size in labels:
        o.append(tx(cx, cy, lab, size, '#fff', True, 'middle', True) + tx(cx, cy, lab, size, '#7b241c', True, 'middle'))
    return '\n'.join(o), W * S, H * S


def wrap(s, n):
    out, line = [], ''
    for word in s.split(' '):
        if len(line) + len(word) + 1 > n and line:
            out.append(line)
            line = word
        else:
            line = (line + ' ' + word).strip()
    return out + ([line] if line else [])


def svg_step(panels, foot):
    """panels: [(board, face, done_p, done_w, now_p, now_w, marks)]. 한 파일 안에 모두 들어가는 SVG."""
    scale = 1.0 if len(panels) == 1 else .72
    body, y, maxw, side = [], 50, 0, None
    for k, (name, face, dp, dw, np_, nw, marks) in enumerate(panels):
        oy = y + 46
        g, W, H = (draw_pcb if name in PANEL else draw_panel)(k, name, face, dp, dw, np_, nw, marks, 50, oy, scale)
        body.append(g)
        maxw = max(maxw, W)
        y = oy + H + 30
    if len(panels) == 1 and maxw < 380:
        side = 50 + maxw + 70
        width = side + 380
        lines = [l for t in foot for l in wrap(t, 24)]
        body.append(''.join(tx(side, 110 + 22 * i, l, 15, '#1b2631', i == 0) for i, l in enumerate(lines)))
        height = max(y, 110 + 22 * len(lines)) + 20
    else:
        width = max(50 + maxw + 60, 700)
        lines = [l for t in foot for l in wrap(t, int((width - 100) / 15))]
        body.append(''.join(tx(50, y + 14 + 22 * i, l, 15, '#1b2631', i == 0) for i, l in enumerate(lines)))
        height = y + 22 * len(lines) + 24
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}" '
            'font-family="Apple SD Gothic Neo, Malgun Gothic, Noto Sans KR, sans-serif">'
            f'<rect width="100%" height="100%" fill="#fff"/>'
            + tx(50, 26, '주황·빨강 = 이번 단계 · 회색 = 앞에서 한 것 · 점선 = 반대 면 · 보라 = 확인할 자리', 13, '#566573'))
    return head + '\n'.join(body) + '</svg>'


def render_all(steps):
    """그림을 모두 만든 뒤에만 옛 그림을 지우고 쓴다(중간에 멈춰도 HTML과 그림이 어긋나지 않게)."""
    files = {}
    done = {n: (set(), set()) for n in list(BOARDS) + list(PANEL)}
    for s in steps:
        st = s.get('_st')
        if not st:
            continue
        panels = []
        for name, face, parts, wires, marks in st.panels:
            it = {'parts': st.pcb.get(PANEL[name], []), 'wires': []} if name in PANEL else st.items.get(name, {'parts': [], 'wires': []})
            np_ = it['parts'] if parts is None else parts
            nw = it['wires'] if wires is None else wires
            panels.append((name, face, set(done[name][0]), set(done[name][1]), list(np_), list(nw), marks))
        if not panels:
            raise ValueError(s['title'])
        fn = f'{s["id"]:03d}.svg'
        files[fn] = svg_step(panels, [s['title'], s['prepare']])
        s['drawing'] = f'drawings/boards/{fn}'
        for name, it in st.items.items():
            done[name][0].update(it['parts'])
            done[name][1].update(it['wires'])
        for n in PCBS:
            done[pn(n)][0].update(st.pcb.get(n, ()))
            done[pn(n)][0].update(r for r in st.items.get(n, {}).get('parts', ()) if r in PCBS[n]['wire'])   # 외부 전선
    DRAW_DIR.mkdir(parents=True, exist_ok=True)
    for f in DRAW_DIR.glob('*.svg'):
        f.unlink()
    for fn, text in files.items():
        (DRAW_DIR / fn).write_text(text, encoding='utf-8')


# ---------------------------------------------------------------- 조립
def assign_joints(steps):
    """접합점(JOINT)은 그 구멍을 처음 덮는 전선 단계에 넣는다."""
    for name, b in BOARDS.items():
        if name in PCBS:                                       # PCB 판은 내부 전선이 구리(모선 자리는 띠)라 접합점 단계가 없음
            continue
        for p in b.parts:
            if p.pkg != 'JOINT':
                continue
            x = p.pins['']
            for s in steps:
                st = s.get('_st')
                if st and name in st.items and any(x in BOARDS[name].wires[i].path for i in st.items[name]['wires']):
                    st.take(name, [p.ref])
                    s['args']['boards'][name]['parts'].append(p.ref)
                    break
            else:
                raise ValueError((name, p.ref))


def split_html(s):
    i = s.index('const STEPS=') + len('const STEPS=')
    steps, n = json.JSONDecoder().raw_decode(s[i:])
    j = i + n
    assert s[j:j + 6] == ',SHOP='
    k = j + 6
    shop, m = json.JSONDecoder().raw_decode(s[k:])
    a = s.index('<script id="guidePhotoData" type="application/json">') + len('<script id="guidePhotoData" type="application/json">')
    b = s.index('</script>', a)
    return steps, (i, j), shop, (k, k + m), json.loads(s[a:b]), (a, b)


def build_steps():
    s = HTML.read_text(encoding='utf-8')
    steps0, _, _, _, photo0, _ = split_html(s)
    BASE.parent.mkdir(parents=True, exist_ok=True)
    if not BASE.exists():
        BASE.write_text(json.dumps(steps0, ensure_ascii=False, indent=1), encoding='utf-8')
        PHOTO_BASE.write_text(json.dumps(photo0['steps'], ensure_ascii=False, indent=1), encoding='utf-8')
    base = json.loads(BASE.read_text(encoding='utf-8'))
    photos_base = json.loads(PHOTO_BASE.read_text(encoding='utf-8'))
    assert len(base) == 222 and [x['id'] for x in base] == list(range(1, 223))
    ed = kept_patches(base)

    def keep(i, ch=None):
        d = dict(base[i - 1])
        d.update(ed.get(i, {}))
        d['_old'] = base[i - 1]['title']
        if ch:
            d['ch'] = ch
        return d

    def keeps(ids, ch=None):
        return [keep(i, ch) for i in ids]

    def chap(ch, items):
        return [keep(d['_keep'], CH[ch]) if '_keep' in d else d for d in items]

    st86 = keep(86)
    st = St(4, st86['title'])
    if PCB:
        st.panel(PCB_NAME, 'F', [r for r in ('D6', 'R10', 'J_HOLD') if r in PCB_PART or r in PCB_WIRE], [])
    else:
        st.panel('cube-a2', 'A', [r for r in ('D6', 'R10', 'J_HOLD') if r in PART_OF['cube-a2']], [])
    st86['_st'] = st
    out = keeps(range(1, 17)) + chapter_a2() + ([] if PCB else chapter_a2_wires()) + [keep(85), st86]
    out += chap(5, chapter_a2_ext())
    out += keeps(range(108, 121))
    out += keeps([121, 122, 123, 124, 125, 130, 131, 136] + list(range(146, 153)), CH[7])
    out += chap(8, chapter_ctrl())
    out += chapter_data()
    out += chap(10, chapter_input())
    used = {}
    for d in out:
        for n, it in d.get('_st').items.items() if d.get('_st') else ():
            used.setdefault(n, set()).update(it['parts'])
    h11, h12 = chapter_harness(used)
    out += chap(11, h11)
    out += chap(12, chapter_led(h12))
    out += keeps(range(200, 205), CH[13])
    out += chap(14, chapter_dock())
    out += keeps(range(217, 223), CH[15])
    for k, d in enumerate(out, 1):
        d['id'] = k
    assign_joints(out)
    titles = [d['title'] for d in out]
    dup = {t for t in titles if titles.count(t) > 1}
    assert not dup, dup
    photos = {}
    for d in out:
        if '_st' in d and d['_st'].photos:
            photos[d['title']] = d['_st'].photos
        elif '_old' in d and d['_old'] in photos_base:
            photos[d['title']] = photos_base[d['_old']]
    return out, photos


def shop_rows():
    """부품_구매와_규격.csv → SHOP(열 이름·순서는 페이지 JS가 쓰는 그대로). 저장소 경로 링크는 이 페이지 기준 상대 경로로."""
    with open(SHOP_CSV, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    keys = ['위치', '제품·규격', '전체 수량', '구매처', '구매 전 확인', '확인 상태']
    out = []
    for r in rows:
        assert list(r) == keys, list(r)
        link = r['구매처']
        if link.startswith('output/'):
            link = '../../' + link[len('output/'):]
        out.append({k: (link if k == '구매처' else r[k]) for k in keys})
    return out


# 가이드 판. 단계 id가 바뀌면 올린다: 진행 저장 키(cubeAssemblyR*Done·Index)와 머리 글(ASSEMBLY GUIDE R*)이 이 값이라
# 예전 판에서 저장한 진행이 다른 단계를 가리키지 않는다(R5: A2 PCB 판에 D2B 단계가 들어가 25단계부터 id가 하나씩 밀림,
# R6: 패드 세 장·도크 두 종이 PCB 판이 되어 08장부터 단계가 바뀜)
REV = 'R6'
PATCHES = [  # (옛 문구, 새 문구) — HTML의 STEPS 밖. 이미 바뀌었으면 건너뜀
    ("$('position').textContent=`단계 ${s.id} / ${STEPS.length} · PDF ${s.page}쪽`;",
     "$('position').textContent=`단계 ${s.id} / ${STEPS.length}`+(s.page==null?'':` · PDF ${s.page}쪽`);"),
    (',ADC=[1,2,4,5,6,7,8];', f',ADC=[{",".join(str(ADC_GPIO[k]) for k in range(7))}];'),
    ('GPIO${15+ch} → AHCT', f'GPIO${{[{",".join(str(DATA_GPIO[i]) for i in range(4))}][ch]}} → AHCT'),
    ('<b>2026-10-11 · 기존 222단계 제작 과정 복원</b>', '<b>2026-10-11 · 기존 제작 과정 복원 · 기판 장은 새 기판 배치로 갱신</b>'),
    ('<a href="A2_배선검증.html">A2 내부 배선 검증표 ↗</a>', f'<a href="{LINK06}">기판 납땜 기준(도면·전선 표) ↗</a>'),
    ('<a href="A2_한선씩_연결목록.csv" download>A2 구멍 연결표</a>', '<a href="../../boards/cube-a2_전선.csv" download>A2 전선 표</a>'),
    ('<li>패드: 제어·데이터·입력 기판의 실물 납땜 확인(구멍 도금·패드 지름·피복선 통과), 모듈 높이, 광학 시험, 실제 LED 전류.</li>',
     '<li>패드: 제어·데이터·입력 기판 PCB의 실물 확인(주문 전 1:1 인쇄본에 실물 부품 대 보기, 손납땜 결과), 모듈 높이, 광학 시험, 실제 LED 전류.</li>'),
    ('A2는 기존 좌표를 사용한 모형입니다.', 'A2·패드·도크 기판 그림은 기판 배치 데이터(06-기판-납땜)에서 만들었습니다.'),
    ('GPIO38 확인 → GPIO40 HIGH', 'GPIO38 확인 → GPIO17 HIGH'),
]


def write_html(steps, photos):
    s = HTML.read_text(encoding='utf-8')
    _, (i, j), _, (k, m), photo, (a, b) = split_html(s)
    clean = [{x: d[x] for x in ('ch', 'title', 'scene', 'prepare', 'todo', 'why', 'check', 'note', 'status', 'args', 'id', 'page', 'source', 'drawing')}
             for d in steps]
    js = json.dumps(clean, ensure_ascii=False)
    shop = json.dumps(shop_rows(), ensure_ascii=False)
    photo['steps'] = photos
    pj = json.dumps(photo, ensure_ascii=False, separators=(',', ':'))
    for t in (js, shop, pj):
        assert '</' not in t
    s = s[:a] + pj + s[b:i] + js + ',SHOP=' + shop + s[m:]
    for old, new in PATCHES:
        if old in s:
            s = s.replace(old, new)
        else:
            assert new in s, old
    s = re.sub(r'cubeAssemblyR\d+(Done|Index)', rf'cubeAssembly{REV}\1', s)    # 어느 옛 판(R2·R3·R4…)이든 REV로
    s = re.sub(r'ASSEMBLY GUIDE R\d+', f'ASSEMBLY GUIDE {REV}', s)
    HTML.write_text(s, encoding='utf-8')
    return clean


def main():
    for n, b in BOARDS.items():
        errs = perf.check(b)
        assert not errs, (n, errs[:3])
    steps, photos = build_steps()
    render_all(steps)
    clean = write_html(steps, photos)
    by = {}
    for d in clean:
        by[d['ch']] = by.get(d['ch'], 0) + 1
    size = sum(f.stat().st_size for f in DRAW_DIR.glob('*.svg'))
    print(f'단계 {len(clean)}개, 새 그림 {len(list(DRAW_DIR.glob("*.svg")))}장 {size / 1e6:.2f} MB')
    for ch, n in by.items():
        print(f'  {ch}: {n}')


if __name__ == '__main__':
    main()
