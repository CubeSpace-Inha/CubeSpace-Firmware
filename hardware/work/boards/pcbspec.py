"""PCB 배치 명세(JSON v2) 도움 함수: 만능기판(perf.py) 좌표·부품을 공통 빌더(pcb_kicad.py)가 읽는 KiCad 좌표 dict로 옮긴다.
좌표: 만능기판 mm (x, y) = (2.54·c, 2.54·r) → kx = 1.27 + x, ky = 1.27 + 2.54·(rows − 1) − y. y가 아래로 커지므로 KiCad 앞면
보기가 면 A를 바깥에서 본 모습이다. F.Cu = 면 A, B.Cu = 면 B. 저장소 파이썬에서만 돈다(KiCad 파이썬은 JSON만 읽음).

명세 JSON v2(빌더는 이것만 본다):
  name(출력 이름 앞부분), zip(주문 묶음 이름), outline [[x, y], ...], rules(rules()), net_class_wide [넷],
  texts [{text, side, x, y, keepout?}] 판 글(keepout 참 = 글 상자 밑 배선·비아 없음, 빌드가 배선 전에 글 자리를 잡음),
  fixed [ref] 패드가 targets에서 0.01 안이어야 하는 부품,
  parts [part()], wires [{ref, x, y, side, smd, net, w, h, drill}] 외부 전선 패드(drill null = side 면 SMD 사각형 w × h,
  아니면 스루홀 원 w × h, 전선은 side 면에서 들어옴), zones [{layer, rect, max_h}] 높이 구역(0개 이상),
  keepouts [{layer, rect, why, kind, allow?, via?, nets?}]: kind copper = KiCad 규칙 영역 + 라우터 금지, route = 라우터 금지만
  (via 참 = 비아만 금지, nets = 그 넷 배선·비아만 금지),
  body = 파이썬 검사만(옮긴 몸체가 들어오면 빌드가 멈춤, allow의 부품은 됨),
  silk(선택) [{side, pts [[x, y], [x, y]], width ≥ 0.15, why}] 판 위 실크 선(실크 이름 글이 피함),
  silk_w(선택) 발자국 실크 외곽선 굵기(없으면 라이브러리 그대로, A2), fab_apart(선택, 참이면 1:1 PDF Fab 글이 면마다 겹치지 않게
  옮김·줄임), apart(선택) [{a [넷], b [넷], gap, why}] 한 무리 드러난 패드(놓인 자리) 둘레 gap 안에 다른 무리 배선·비아 없음(라우터),
  via_off_silk(선택, 참이면 비아가 발자국 실크 선에 닿지 않음), faces(선택) {F, B} 자리 표의 면 이름(없으면 윗면·아랫면, A2)."""
import math
from . import perf

LAYER = {'A': 'F', 'B': 'B'}
# JLCPCB PCB Capabilities(jlcpcb.com/capabilities/pcb-capabilities) Silkscreen: Minimum Line Width ≥ 0.15 mm
SILK_W = 0.15
# 패드·도크 기판의 면 이름(06 1.6절: 면 A = 부품 면, 면 B = 납땜 면). 명세 faces로 자리 표에 쓴다
FACES = {'F': '면 A', 'B': '면 B'}


def _r(*v):
    return [round(x, 6) + 0.0 for x in v]


def to_kicad(rows, x, y):
    """만능기판 mm 좌표 → KiCad 좌표."""
    return 1.27 + x, 1.27 + perf.PITCH * (rows - 1) - y


def rect_to_kicad(rows, r):
    """만능기판 mm 사각형 (x0, y0, x1, y1) → KiCad [min x, min y, max x, max y]."""
    (ax, ay), (bx, by) = to_kicad(rows, r[0], r[1]), to_kicad(rows, r[2], r[3])
    return [min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)]


def outline(cols, rows):
    """만능기판 외형 사각형 (0, 0)–(2.54·cols, 2.54·rows)."""
    w, h = _r(perf.PITCH * cols, perf.PITCH * rows)
    return [[0, 0], [w, 0], [w, h], [0, h]]


def rules(wide, width_wide=0.5):
    """설계 규칙: 간격 0.2, 가장자리 0.3, 비아 0.6/0.3, 배선 0.3, wide 넷은 width_wide."""
    return {'clear': 0.2, 'edge': 0.3, 'via_d': 0.6, 'via_drill': 0.3, 'width': {**{n: width_wide for n in wide}, '*': 0.3}}


def validate(s):
    """명세 약속(어기면 멈춤, 빌더의 check_spec과 같음): fixed는 있는 부품, 전선 smd ⇔ drill 없음, 직접 만든 패드 부품은
    몸체 사각형(flat_body)이 있다."""
    refs = {p['ref'] for p in s['parts']}
    assert set(s['fixed']) <= refs, ('fixed에 없는 부품', sorted(set(s['fixed']) - refs))
    bad = [w['ref'] for w in s['wires'] if w['smd'] != (w['drill'] is None)]
    assert not bad, ('전선 smd와 drill이 다름', bad)
    bad = [p['ref'] for p in s['parts'] if p['custom'] and not p['flat_body']]
    assert not bad, ('직접 만든 패드 부품에 몸체(flat_body) 없음', bad)
    bad = [x['why'] for x in s.get('silk', []) if x['width'] < 0.15]
    assert not bad, ('실크 선 굵기 0.15 미만', bad)


def part(p, rows, pads, lib, fp, **kw):
    """부품 한 줄. pads = {KiCad 패드 번호: (만능기판 핀 이름, 넷)}(이 순서가 패드 순서). targets = 패드 자리: SOT-23은
    perf.sot_geometry 다리 사각형 중심, 그 밖은 핀 구멍. x, y = SOT는 몸체 중심, 그 밖은 핀 구멍들의 가운데.
    rot = 패드 1 → 마지막 패드 방향(KiCad 앞면 보기 반시계 °), h = perf 몸체 높이. kw는 키를 더하거나 덮어쓴다:
    move [dx, dy, 돌림°](패드 중심 둘레로 돌리고 민다), nc(비워 둘 자리), flat_body(몸체 사각형, 마당·Fab·실크를 이것으로),
    courtyard(null | {circle: 지름}(패드 중심) | {rect: [x0, y0, x1, y1]}, move·돌림 전 KiCad 좌표),
    custom(null | [{num, x, y, w, h, shape: circle|rect, drill: null(SMD)|지름, net: 넷|null}] 라이브러리 대신 만드는 패드,
    KiCad 좌표 그대로. drill이 있고 w ≤ drill이면 비도금 구멍. custom이면 flat_body가 있어야 하고 move는 0)."""
    if perf.PKG[p.pkg]['kind'] == 'sot':
        body, feet, _ = perf.sot_geometry(p)
        x, y = to_kicad(rows, (body[0] + body[2]) / 2, (body[1] + body[3]) / 2)
        at = {k: to_kicad(rows, (feet[n][0] + feet[n][2]) / 2, (feet[n][1] + feet[n][3]) / 2) for k, (n, _) in pads.items()}
    else:
        x, y = to_kicad(rows, *[perf.PITCH * sum(h[i] for h in p.pins.values()) / len(p.pins) for i in (0, 1)])
        at = {k: to_kicad(rows, *perf.hole_mm(p.pins[n])) for k, (n, _) in pads.items()}
    first, last = list(at.values())[0], list(at.values())[-1]
    rot = round(math.degrees(math.atan2(-(last[1] - first[1]), last[0] - first[0])), 6) % 360
    h = next(h for f, k, r, h in perf.footprints(p) if k == 'body')
    return {'ref': p.ref, 'value': p.value, 'lib': lib, 'fp': fp, 'side': LAYER[p.face], 'x': _r(x)[0], 'y': _r(y)[0],
            'rot': rot, 'pads': {k: n for k, (_, n) in pads.items()}, 'targets': {k: _r(*v) for k, v in at.items()}, 'h': h,
            'nc': False, 'move': [0, 0, 0], 'flat_body': None, 'courtyard': None, 'custom': None, **kw}
