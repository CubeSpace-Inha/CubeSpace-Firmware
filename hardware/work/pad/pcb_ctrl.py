"""패드 제어 기판 PCB 배치 명세(JSON v2, work/boards/pcbspec.py): 만능기판(boards.ctrl_board)의 외형·Zero 핀 구멍·끌어내림 구멍·
외부 전선 패드 자리·넷을 그대로 KiCad 좌표로 옮긴다(32 × 10 구멍, kx = 1.27 + 2.54·c, ky = 24.13 − 2.54·r, 판 좌표로는
kx = X − 15.0, ky = 25.9 − Y). F = 면 A(부품 면, 아래로 향함), B = 면 B(납땜 면, 판 밑면 받침 돌기 쪽).
Zero는 직접 만든 패드: 쓰는 핀 구멍(5V·GPIO6 자리는 구리 없음), 밑면 패드 바로 밑 AWG30 끌어내림 구멍 4개, USB 껍데기 다리
비도금 구멍 4개. Zero 몸체 밑 면 A는 라우터 금지(Zero 밑면 패드가 마스크 위 배선에 닿지 않게). 저장소 파이썬에서만 돈다. 이 명세를 공통 빌더(work/boards/pcb_kicad.py)가 읽는다."""
import json
from pathlib import Path
from work.boards import perf, pcbspec
from . import boards as pb

OUT = Path(__file__).resolve().parents[2] / 'output' / 'pad-pcb' / 'ctrl' / 'pad_ctrl_spec.json'
ROWS = 10
WIDE = ['3V3S', '3V3M', 'GND']
# Waveshare ESP32-S3-Zero 공식 치수도(ESP32-S3-Zero-2D-size.jpg, ESP32-S3-Zero_02.jpg): 18.00 × 23.50, 핀 구멍 두 줄 15.24 떨어짐,
# 2.54 간격, 줄은 긴 변에서 1.38, 첫 핀은 USB 끝에서 1.59 → 만능기판 ZERO_BOX·ZERO_PINS와 같다. 핀 구멍에는 다리 자투리
# (또는 0.64 사각 핀, 대각 0.91)를 꽂으므로 구멍 1.0. 패드 1.6(링 0.3): 몸체 밑 면 A가 라우터 금지라 Zero 둘레 배선은 면 B로만
# 나가는데, 1.8이면 핀 사이 틈 0.74로 0.3 배선이 못 지난다(1.6이면 0.94)
PIN_DRILL, PIN_PAD = 1.0, 1.6
# 밑면 패드(같은 치수도 밑면): Ø1.43 한 줄 45·42·41·40·39·38·18·17, USB 끝에서 45가 8.79·17이 23.50 − 3.56(간격 1.593),
# TX 쪽 긴 변에서 3.63. 끌어내림 구멍은 제 패드 바로 밑(만능기판 (7,5)~(10,5)에 두면 쓰지 않는 39·18 패드가 다른 넷 링에
# 0.40·0.25 걸림). 구멍 0.7: AWG30 단선을 Zero 패드에 끝으로 납땜한 뒤 약 3.5 mm(틈 + 기판 + 1.0에 여유) 맨 심선 토막만 남기고 잘라, 피복 없는 맨 구리(Ø0.25)만 틈과 구멍을 지난다(06 3.0절).
# 링 Ø1.1(링 폭 0.2: 납땜 면 B에서 손으로 선을 다는 이웃 DATA2·DATA3 링 사이 0.39 → 0.49), 이웃 밑면 패드(쓰지 않는 것 포함)에서 0.33
BOTTOM = ['GPIO45', 'GPIO42', 'GPIO41', 'GPIO40', 'GPIO39', 'GPIO38', 'GPIO18', 'GPIO17']
B_FIRST, B_LAST, B_EDGE = 8.79, 23.5 - 3.56, 3.63
LEAD_DRILL, LEAD_PAD = 0.7, 1.1
# USB-C 껍데기 다리 4개가 Zero 판을 뚫고 밑으로 나온다(도금 긴 구멍, 치수도 밑면 그림을 픽셀로 잼 ±0.1, 축척 28.3 px/mm).
# 구멍 테 바깥: (USB 끝에서, TX 쪽 긴 변에서) mm. 밑에 비도금 구멍(테 길이 + 2·TAB_GAP 원, 긴 구멍을 덮음, 구리 없음)
TABS = [((0.35, 2.43), (4.02, 5.22)), ((0.39, 2.43), (12.74, 13.87)), ((4.30, 6.77), (4.13, 5.22)), ((4.30, 6.77), (12.74, 13.91))]
TAB_GAP = 0.3
WIRE_DRILL, WIRE_PAD = 1.0, 1.8
# 발자국(다리 간격은 데이터시트): 1/4 W 축 P7.62, TDK FG18 P2.5(카탈로그 FG18 type: 2.5 ± 0.8, 다리 Ø0.5 +0.10/−0.03).
# 구멍 0.8·패드 1.6. 마당은 산 부품 최대 몸체 + 0.25 이상: DIN0207 라이브러리 마당(폭 3.0 × 9.72)은 수입 검사 한도 몸체
# 6.8 × Ø2.5 + 0.25 그대로 덮는다. 눕힌 FG18·KMG는 flat_body = 만능기판 몸체(데이터시트 최대) + YARD
YARD = 0.25
FP = {'R-1/4W': ('Resistor_THT', 'R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'),
      'FG18': ('Capacitor_THT', 'C_Rect_L4.0mm_W2.5mm_P2.50mm')}
LIB_PAD = 1.6                # 위 라이브러리 발자국의 패드 지름
# 삼영 KMG Ø5(C-MB): F 2.0·다리 Ø0.5(KMG 데이터시트 DIMENSIONS) → 직접 만든 패드 2.0 간격, 구멍 0.8, 패드 1(+)은 네모.
# 실크 '+'(명세 silk 선, 1.0 × 0.15)는 패드 1 곁(패드에서 0.25, RL1 마당 밖): 거꾸로 달면 RF 10 Ω 거쳐 3.3 V 역전압
KMG_PITCH, KMG_DRILL = 2.0, 0.8
PLUS, PLUS_ARM, SILK_W = (56.2, 2.9), 0.5, 0.15
# 다리 둘 스루홀 부품 패드 사이(패드 지름 폭)는 두 면 라우터 금지: 다른 넷 배선이 패드 사이를 지나면 납 다리 하나로 붙는다.
# 패드 틈이 배선 0.3 + 양쪽 SAFE 0.4보다 좁은 것만(FG18 0.9·KMG 0.4). 1/4 W(틈 6.02)는 배선이 두 패드에서 0.4 넘게 지나갈 수 있고,
# 막으면 RL 밑 GND 모선 길이 막혀 열 넷이 안 이어진다. 그 부품(FG18·KMG)의 패드는 납땜 면 B에서 둘레 HALO도 라우터 금지
# (라우터는 배선 가장자리를 금지 사각형 0.03까지 붙이므로 0.38 → 배선이 패드에서 0.4 이상, 패드는 면 A로 잇는다).
# 1/4 W·전선 패드에도 두르면 ADC_0~2가 Zero 밑에서 엇갈려 120번 안에 안 풀린다(측정) → 그쪽은 라우터 간격 0.2
GAP_W, SAFE, HALO = 1.6, 0.4, 0.38
STANDOFFS = [(18.4, 3.9), (94.1, 2.7), (25.3, 21.0), (93.7, 23.3), (63.9, 8.7)]   # 받침 돌기 판 좌표(06 8절)
POST = 3.0 + 2 * 0.5         # 돌기 Ø3 + 가장자리 0.5: 면 B 구리 금지 사각형 한 변
NO_CU = 1.0                  # 5V (3,0)·GPIO6 (11,0) 자리 반경: 면 B 라우터 금지 사각형 반 변(면 A는 Zero 몸체 금지 안)
# PCB에서 옮긴 부품: ref → (dx, dy, 돌림). 고정(U-P1·외부 전선 패드)은 옮기지 않는다
MOVE = {
    # CF1·CF2 자리 맞바꿈: Zero 아래 줄 GPIO3·4·5(ADC_0·1·2)는 면 B로만 오른쪽 띠를 지나므로 ADC_2가 가장 아래로 나온다.
    # 그대로면 ADC_0·ADC_1이 Zero 밑에서 엇갈려 라우터가 120번 안에 못 푼다
    # CF0·CF1은 +y 1.3 더: 마당(몸체 + 0.25)이 C-MB 마당(KMG 최대 길이 13.5 + 굽힘)과 겹친다
    'CF2': (5.08, 0, 0), 'CF1': (-5.08, 1.3, 0), 'CF0': (0, 1.3, 0),
    'CF3': (0.3, 0, 0),        # 마당(몸체 4.0 + 0.25)·패드 1이 면 A 안테나 금지 영역(열 13.7, x 36.07)에 걸림
    # DIN0207 마당(폭 3.0)이 2.54 간격으로 겹침 → RL을 J_SIG 줄 가운데(RL0) 둘레로 3.05 간격, RA3은 RF에서 3.05
    **{f'RL{k}': (round(0.51 * (i - 3), 2), 0, 0) for i, k in enumerate(pb.RL_ORDER)},
    'RA3': (0.51, 0, 0),
}
# 판 글. SIG 줄(J_SIG 14~20열) 바로 밑에 먹스 번호(RL_ORDER): 일곱 이름 가운데 다섯이 실크에서 숨는다(1 mm 규칙)
# SIG3·SIG1 이름은 보이고(제 패드 바로 밑) 나머지 다섯 자리에 번호만 → 한 줄로 'SIG3 4 5 0 6 2 SIG1'
SIG_Y = 13.43
TEXTS = [{'text': 'PAD CTRL R1 (A)', 'side': 'F', 'x': 33.0, 'y': 6.0}, {'text': 'B (SOLDER)', 'side': 'B', 'x': 33.0, 'y': 6.0}]
TEXTS += [{'text': str(k), 'side': 'F', 'x': round(1.27 + perf.PITCH * (14 + i), 6), 'y': SIG_Y}
          for i, k in enumerate(pb.RL_ORDER) if k not in (3, 1)]
_r = pcbspec._r


def _mm(c0, r0, c1, r1):
    return _r(*pcbspec.rect_to_kicad(ROWS, (c0 * perf.PITCH, r0 * perf.PITCH, c1 * perf.PITCH, r1 * perf.PITCH)))


def _sq(x, y, h):
    return _r(x - h, y - h, x + h, y + h)


def bottom_pads():
    """치수도의 Zero 밑면 패드 중심(KiCad). Zero 외형: USB 끝 = 작은 x, TX 줄(6행) = 작은 y."""
    x0, y0, _, _ = _mm(*pb.ZERO_BOX)
    step = (B_LAST - B_FIRST) / (len(BOTTOM) - 1)
    return {n: _r(x0 + B_FIRST + i * step, y0 + B_EDGE) for i, n in enumerate(BOTTOM)}


def _zero(p, net_of):
    """Zero: 캐스텔레이션 줄 핀 구멍(만능기판 자리) + 끌어내림 구멍(제 밑면 패드 밑) + USB 껍데기 다리 비도금 구멍.
    몸체 = Zero 외형(ZERO_BOX)."""
    pads = {n: (n, net_of[perf.pin_name(p, n)]) for n in p.pins}
    q = pcbspec.part(p, ROWS, pads, None, 'ESP32-S3-Zero', flat_body=_mm(*p.box))
    lead = {n: xy for n, xy in bottom_pads().items() if n in p.pins}
    assert set(lead) == {n for n, h in p.pins.items() if h[1] == 5}, lead      # 만능기판 5행 인출선 4개
    q['targets'].update(lead)
    q['custom'] = [{'num': n, 'x': x, 'y': y, 'w': w, 'h': w, 'shape': 'circle', 'drill': d, 'net': pads[n][1]}
                   for n, (x, y) in q['targets'].items() for w, d in [(LEAD_PAD, LEAD_DRILL) if n in lead else (PIN_PAD, PIN_DRILL)]]
    x0, y0, _, _ = q['flat_body']
    for i, ((u0, u1), (v0, v1)) in enumerate(TABS):
        d = round(max(u1 - u0, v1 - v0) + 2 * TAB_GAP, 2)
        x, y = _r(x0 + (u0 + u1) / 2, y0 + (v0 + v1) / 2)
        q['targets'][f'TAB{i + 1}'] = [x, y]
        q['custom'].append({'num': f'TAB{i + 1}', 'x': x, 'y': y, 'w': d, 'h': d, 'shape': 'circle', 'drill': d, 'net': None})
    return q


def _gaps(parts):
    """다리 둘 스루홀 부품 가운데 패드 틈이 좁은 것: 두 패드 사이 사각형(패드 지름 폭) 두 면, 패드 둘레 HALO 면 B 라우터 금지.
    패드 자리 = targets 가운데 + 이동 ± 간격/2(빌더 place와 같음), 직접 만든 C-MB는 그 패드."""
    out = []
    for p in parts:
        if p['custom'] and p['ref'] != 'C-MB':
            continue
        if p['custom']:
            (ax, ay), (bx, by) = [(c['x'], c['y']) for c in p['custom']]
        else:
            (tx, ty), (ux, uy) = p['targets'].values()
            pitch = {'Resistor_THT': 7.62, 'Capacitor_THT': 2.5}[p['lib']]
            cx, cy = (tx + ux) / 2 + p['move'][0], (ty + uy) / 2 + p['move'][1]
            vx, vy = (ux - tx) / abs(ux - tx + uy - ty), (uy - ty) / abs(ux - tx + uy - ty)     # 가로 또는 세로
            (ax, ay), (bx, by) = (cx - vx * pitch / 2, cy - vy * pitch / 2), (cx + vx * pitch / 2, cy + vy * pitch / 2)
        h, r = GAP_W / 2, LIB_PAD / 2
        if abs(bx - ax) + abs(by - ay) - 2 * r >= 0.3 + 2 * SAFE:
            continue
        rect =[min(ax, bx) + r, ay - h, max(ax, bx) - r, ay + h] if ay == by else [ax - h, min(ay, by) + r, ax + h, max(ay, by) - r]
        out += [{'layer': L, 'rect': _r(*rect), 'why': f"{p['ref']} 패드 사이", 'kind': 'route'} for L in ('F', 'B')]
        out += [{'layer': 'B', 'rect': _sq(x, y, r + HALO), 'why': f"{p['ref']} 패드 둘레", 'kind': 'route'} for x, y in ((ax, ay), (bx, by))]
    return out


def _part(p, net_of):
    pads = {str(i + 1): (n, net_of[perf.pin_name(p, n)]) for i, n in enumerate(p.pins)}
    x0, y0, x1, y1 = pcbspec.rect_to_kicad(ROWS, next(r for f, k, r, h in perf.footprints(p) if k == 'body'))
    body = _r(x0 - YARD, y0 - YARD, x1 + YARD, y1 + YARD)       # 눕힌 몸체의 마당(FG18·KMG만 쓴다)
    mv = list(MOVE.get(p.ref, (0, 0, 0)))
    if p.ref == 'C-MB':        # KMG 눕힘: 직접 만든 패드는 빌더가 옮기지 않으므로 이동을 패드·몸체에 바로 더한다
        q = pcbspec.part(p, ROWS, pads, None, 'KMG D5 P2.00', flat_body=_r(body[0] + mv[0], body[1] + mv[1],
                                                                            body[2] + mv[0], body[3] + mv[1]))
        (x1, y1), (x2, y2) = q['targets'].values()
        assert y1 == y2 and x1 < x2, p.ref       # + 다리가 −x 쪽인 가로
        cx, cy = (x1 + x2) / 2 + mv[0], y1 + mv[1]
        q['custom'] = [{'num': k, 'x': _r(cx + s * KMG_PITCH / 2)[0], 'y': _r(cy)[0], 'w': LIB_PAD, 'h': LIB_PAD, 'shape': sh,
                        'drill': KMG_DRILL, 'net': pads[k][1]} for k, s, sh in (('1', -1, 'rect'), ('2', 1, 'circle'))]
        return q
    if p.pkg == 'FLAT':        # FG18: 다리를 꺾어 눕힌 몸체
        return pcbspec.part(p, ROWS, pads, *FP['FG18'], move=mv, flat_body=body)
    return pcbspec.part(p, ROWS, pads, *FP[p.pkg], move=mv)


def spec():
    b = pb.ctrl_board()
    net_of = {m: n for n, ms in pb.CTRL_NETS.items() for m in ms}
    parts = [_zero(p, net_of) if p.pkg == 'MODULE' else _part(p, net_of) for p in b.parts if p.pkg not in ('WIRE', 'VIA')]
    wires = []
    for p in b.parts:
        if p.pkg == 'WIRE':
            assert (p.entry, p.face) == ('A', 'B'), p.ref     # 면 A에서 넣어 면 B에서 납땜
            x, y = pcbspec.to_kicad(ROWS, *perf.hole_mm(p.pins['']))
            wires.append({'ref': p.ref, 'x': _r(x)[0], 'y': _r(y)[0], 'side': 'F', 'smd': False, 'net': net_of[p.ref],
                          'w': WIRE_PAD, 'h': WIRE_PAD, 'drill': WIRE_DRILL})
    keepouts = [{'layer': pcbspec.LAYER[f], 'rect': _mm(c0, r0, c1, r1), 'why': why, 'kind': 'copper'}
                for f, c0, r0, c1, r1, why in b.keepout]
    keepouts.append({'layer': 'F', 'rect': _mm(*pb.ZERO_BOX), 'why': 'Zero 몸체 밑(밑면 패드가 마스크 위 배선에 닿지 않게)',
                     'kind': 'route'})
    keepouts += [{'layer': 'B', 'rect': _sq(*pcbspec.to_kicad(ROWS, *perf.hole_mm(h)), NO_CU), 'why': '5V·GPIO6 자리',
                  'kind': 'route'} for h in sorted(b.reserved & {(3, 0), (11, 0)})]
    ox, oy = pb.CTRL_ORIGIN
    keepouts += [{'layer': 'B', 'rect': _sq(*pcbspec.to_kicad(ROWS, X - ox, Y - oy), POST / 2), 'why': '받침 돌기', 'kind': 'route'}
                 for X, Y in STANDOFFS]
    keepouts += _gaps(parts)
    # 비도금 다리 구멍 둘레: DRC 구멍 간격 0.25 > 라우터 간격 0.2(면 A는 Zero 몸체 금지 안)
    keepouts += [{'layer': 'B', 'rect': _sq(c['x'], c['y'], c['w'] / 2 + 0.25), 'why': f"U-P1 {c['num']} 둘레", 'kind': 'route'}
                 for c in parts[0]['custom'] if c['num'].startswith('TAB')]
    x, y = PLUS
    silk = [{'side': 'F', 'pts': [_r(x - PLUS_ARM, y), _r(x + PLUS_ARM, y)], 'width': SILK_W, 'why': 'C-MB +'},
            {'side': 'F', 'pts': [_r(x, y - PLUS_ARM), _r(x, y + PLUS_ARM)], 'width': SILK_W, 'why': 'C-MB +'}]
    ol = pcbspec.outline(b.cols, b.rows)
    whole = [0, 0] + ol[2]
    return {
        'name': 'pad-ctrl', 'zip': 'PAD_CTRL_R1_gerbers.zip', 'outline': ol, 'parts': parts, 'wires': wires,
        'keepouts': keepouts,
        'zones': [{'layer': pcbspec.LAYER[f], 'rect': whole, 'max_h': h} for f, h in sorted(b.limits.items())],
        'rules': pcbspec.rules(WIDE), 'net_class_wide': WIDE, 'texts': TEXTS, 'silk': silk, 'fixed': ['U-P1'],
        'silk_w': pcbspec.SILK_W, 'fab_apart': True, 'faces': pcbspec.FACES,
    }


def write_spec(path=OUT):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec(), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
