"""도크 포고 띠 PCB 배치 명세(JSON v2, work/boards/pcbspec.py): 만능기판(boards.pogo_board)의 포고 핀·나사 구멍·전선 패드
자리·넷을 그대로 KiCad 좌표로 옮긴다(9 × 5 구멍, kx = 1.27 + 2.54·c, ky = 11.43 − 2.54·r). 외형은 만능기판 22.86 × 12.7에서
0행 쪽(앞벽 쪽, KiCad y 큰 쪽) 가장자리만 FRONT만큼 늘린 22.86 × 13.2(나사 구멍과 가장자리 사이를 남김). F = 면 A(윗면, 바닥판 밑면에 밀착:
구리는 포고 패드 링뿐), B = 면 B(납땜·전선·PTC 다리·나사 머리). 배선은 모두 면 B(면 A 전체를 라우터 금지), 비아 없음.
도크 입력 기판은 work/dock/pcb_input.py가 만들어 여기서는 'dock-pogo'만 만든다(기판 인자는 다른 명세 모듈과 같은 모양으로 둔다).
저장소 파이썬에서만 돈다. 이 명세를 공통 빌더(work/boards/pcb_kicad.py)가 읽는다."""
import json
from pathlib import Path
from work.boards import perf, pcbspec
from . import boards as db

OUT = Path(__file__).resolve().parents[2] / 'output' / 'dock-pcb' / 'pogo' / 'dock_pogo_spec.json'
ROWS = 5
WIDE = ['BUS5V', 'GND', 'POGO+']   # 전압 여유가 빠듯해(03-도크 2.1, 최악 −33 mV) 세 넷 모두 굵게
WIDE_W = 1.0
# Mill-Max 0906-1-15-20-75-14-11-0 데이터시트: 꼬리 Ø0.432(2쪽), 지름 공차 ±0.051(4쪽 주 2), 장착 구멍 ≥ 0.508(1·3쪽),
# 마감 구멍은 꼬리보다 0.102 이상 크게(4쪽 주 12) → 0.432 + 0.051 + 0.102 = 0.585 이상. 구멍 0.7은 업체 구멍 공차 여유.
# 링 Ø1.6 < 어깨 Ø1.829(2쪽): 면 A 링과 구멍을 타고 오른 납은 어깨 밑에 숨고, 어깨 몸체 실크와 겹치지 않는다
POGO_DRILL, POGO_RING = 0.7, 1.6
# M2x5 둥근머리 탭핑: 구멍 Ø2.2(만능기판과 같음). 머리 지름 3.8(JIS B 1122 なべ 호칭 2는 dk ≤ 3.5, 큰 쪽으로), 높이 k ≤ 1.4
SCREW_DRILL, HEAD, HEAD_H = 2.2, 3.8, 1.4
# 면 B 나사 머리 구리 금지 사각형 한 변. 라우터 금지(route)로 둔다: KiCad 규칙 영역(copper)은 그 안의 나사 구멍·발자국
# 자체를 오류로 잡는다. 안에 구리가 없음은 보드 시험이 본다
KEEP = HEAD + 0.5
# 얹는 전선 패드(면 B SMD) 가로 × 세로: 판 끝 구멍(가장자리에서 1.27)이라 가로·PTC 쪽 세로는 1.9(가장자리 간격 0.3).
# 버스 탭은 3~4 벗긴 AWG22를 세로(y)로 얹게 3.0: J_BP 맨선을 가로로 얹으면 옆 P+ 포고 핀(다른 넷)에 닿는다(J_BN 옆 P−는 같은 GND)
LAP = {'J_BP': (1.9, 3.0), 'J_BN': (1.9, 3.0)}
LAP_PTC = (1.9, 1.9)
# 0행 가장자리를 늘린 몫: 나사 구멍(Ø2.2, 가장자리에서 1.27) 가장자리와 판 끝 사이 0.17 → 0.67(업체 NPTH–가장자리 ≥ 0.25)
FRONT = 0.5
# 면 B 맨선 멈춤 실크(J_BP와 P+ 링 사이 가운데 세로선): 버스 맨선을 가로로 얹으면 P+(다른 넷)에 닿아 PTC를 건너뛴다
STOP_W = 0.2
TEXTS = [{'text': 'DOCK POGO R1', 'side': 'F', 'x': 11.43, 'y': 7.6}, {'text': 'BOTTOM', 'side': 'B', 'x': 11.43, 'y': 7.6}]
_r = pcbspec._r


def _custom(p, fp, net, w, drill):
    """한 구멍짜리 직접 만든 패드 부품. 몸체(flat_body) = 만능기판 몸체 사각형(포고 어깨, 나사 머리)."""
    body = next(r for f, k, r, h in perf.footprints(p) if k == 'body')
    q = pcbspec.part(p, ROWS, {'1': ('', net)}, None, fp, flat_body=_r(*pcbspec.rect_to_kicad(ROWS, body)))
    q['custom'] = [{'num': '1', 'x': x, 'y': y, 'w': w, 'h': w, 'shape': 'circle', 'drill': drill, 'net': net}
                   for x, y in q['targets'].values()]
    return q


def spec(board='dock-pogo'):
    assert board == 'dock-pogo', board
    b = db.pogo_board()
    net_of = {m: n for n, ms in db.POGO_NETS.items() for m in ms}
    parts = [_custom(p, 'PTH %g/%g' % (POGO_DRILL, POGO_RING), net_of[p.ref], POGO_RING, POGO_DRILL)
             for p in db.POGO_PARTS if p.pkg == 'MODULE']
    r = HEAD / 2 / perf.PITCH
    for i, (c, row) in enumerate(sorted(db.SCREWS)):
        h = perf.Part(f'H{i + 1}', 'M2x5 둥근머리 탭핑', 'MODULE', 'B', {'': (c, row)}, h=HEAD_H, box=(c - r, row - r, c + r, row + r))
        parts.append(_custom(h, 'NPTH %g' % SCREW_DRILL, None, SCREW_DRILL, SCREW_DRILL))
    wires = []
    for p in db.POGO_PARTS:
        if p.pkg == 'WIRE':
            assert not p.entry, p.ref         # 모두 면 B에 얹어 납땜(구멍에 넣지 않음)
            x, y = pcbspec.to_kicad(ROWS, *perf.hole_mm(p.pins['']))
            wires.append({'ref': p.ref, 'x': _r(x)[0], 'y': _r(y)[0], 'side': pcbspec.LAYER[p.face], 'smd': True,
                          'net': net_of[p.ref], 'w': LAP.get(p.ref, LAP_PTC)[0], 'h': LAP.get(p.ref, LAP_PTC)[1], 'drill': None})
    ow, oh = pcbspec.outline(b.cols, b.rows)[2]
    ol = [[0, 0], [ow, 0], [ow, _r(oh + FRONT)[0]], [0, _r(oh + FRONT)[0]]]
    whole = [0, 0] + ol[2]
    bp, pp = next(x for x in wires if x['ref'] == 'J_BP'), next(p for p in parts if p['ref'] == 'P+')['custom'][0]
    stop = (bp['x'] + bp['w'] / 2 + pp['x'] - pp['w'] / 2) / 2
    silk = [{'side': 'B', 'pts': [_r(stop, bp['y'] - bp['h'] / 2), _r(stop, bp['y'] + bp['h'] / 2)], 'width': STOP_W,
             'why': '버스 맨선 멈춤(BP–P+ 사이)'}]
    k = KEEP / 2
    keepouts = [{'layer': 'F', 'rect': whole, 'why': '면 A는 바닥판 밑면에 밀착: 배선·비아 없음', 'kind': 'route'}]
    keepouts += [{'layer': 'B', 'rect': _r(x - k, y - k, x + k, y + k), 'why': '나사 머리', 'kind': 'route'}
                 for p in parts if p['ref'].startswith('H') for x, y in p['targets'].values()]
    return {
        'name': 'dock_pogo', 'zip': 'DOCK_POGO_R1_gerbers.zip', 'outline': ol, 'parts': parts, 'wires': wires,
        'keepouts': keepouts,
        'zones': [{'layer': pcbspec.LAYER[f], 'rect': whole, 'max_h': h} for f, h in sorted(b.limits.items())],
        'rules': pcbspec.rules(WIDE, WIDE_W), 'net_class_wide': WIDE, 'texts': TEXTS, 'silk': silk,
        'silk_w': pcbspec.SILK_W, 'fab_apart': True, 'faces': pcbspec.FACES,
        'fixed': [p['ref'] for p in parts],
    }


def write_spec(board='dock-pogo', path=OUT):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec(board), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
