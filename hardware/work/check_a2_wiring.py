"""Audit the actual assembly-guide jumpers, without modifying circuit/CAD data.

Run: python3 -B hardware/work/check_a2_wiring.py
The result is a nominal geometry review, not a measured fit certificate.
Only standard-library modules are required.
"""
from collections import Counter
import hashlib
import html
import itertools
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from work.cube import perfboard as pb
from work.cube.params import P

OUT = ROOT / 'output/pdf/assembly-guide'
GUIDE = OUT / 'START_조립가이드.html'
PITCH = P().PITCH
EPS = 1e-8


def distance_to_segment(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    den = dx * dx + dy * dy
    t = max(0., min(1., ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / den)) if den else 0.
    return math.hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy)


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def interior_crossing(a, b, c, d):
    """Strict crossing: exclude endpoint landings and collinear overlaps."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    delta = (c[0] - a[0], c[1] - a[1])
    den = cross(r, s)
    if abs(den) < EPS:
        return None
    t, u = cross(delta, s) / den, cross(delta, r) / den
    if EPS < t < 1 - EPS and EPS < u < 1 - EPS:
        return (a[0] + t * r[0], a[1] + t * r[1])
    return None


def rectangle_interval(a, b, rect):
    """Segment interval in a rectangle's strict interior, or None."""
    low, high = 0., 1.
    for axis in (0, 1):
        delta = b[axis] - a[axis]
        if abs(delta) < EPS:
            if not rect[axis] < a[axis] < rect[axis + 2]:
                return None
        else:
            t1 = (rect[axis] - a[axis]) / delta
            t2 = (rect[axis + 2] - a[axis]) / delta
            low, high = max(low, min(t1, t2)), min(high, max(t1, t2))
    return (low, high) if high - low > EPS else None


def segments(route):
    return zip(route['path'], route['path'][1:])


def load_routes():
    text = GUIDE.read_text()
    match = re.search(r'const STEPS\s*=\s*', text)
    if not match:
        raise ValueError('Guide STEPS data was not found')
    steps, _ = json.JSONDecoder().raw_decode(text[match.end():])
    routes = []
    for step in steps:
        if 47 <= step['id'] <= 84:
            net, a, b = step['args']['wire']
            routes.append(dict(step=step['id'], title=step['title'], net=net,
                               a=tuple(a), b=tuple(b), path=[tuple(a), tuple(b)]))
    if len(routes) != 38:
        raise ValueError('Expected the 38 actual guide routes in steps 47–84')
    return routes


def electrical_check(routes):
    hole_net = {}
    for net, pins in pb.NETS.items():
        for pin in pins:
            hole = pb.pin_hole(pin)
            if hole in hole_net and hole_net[hole] != net:
                raise ValueError(f'Different nets share hole {hole}')
            hole_net[hole] = net
    parent = {hole: hole for hole in hole_net}

    def find(hole):
        while hole != parent[hole]:
            parent[hole] = parent[parent[hole]]
            hole = parent[hole]
        return hole

    invalid = []
    for route in routes:
        a, b, net = route['a'], route['b'], route['net']
        if hole_net.get(a) != net or hole_net.get(b) != net:
            invalid.append(route['step'])
        else:
            parent[find(a)] = find(b)
    disconnected = [net for net, pins in pb.NETS.items()
                    if len({find(pb.pin_hole(pin)) for pin in pins}) > 1]
    edge = lambda net, a, b: (net, tuple(sorted((tuple(a), tuple(b)))))
    guide_edges = {edge(r['net'], r['a'], r['b']) for r in routes}
    cad_edges = {edge(*wire) for wire in pb.WIRES}
    return dict(nets=len(pb.NETS), endpoint_errors=invalid, disconnected_nets=disconnected,
                passed=not invalid and not disconnected,
                guide_only_edges=len(guide_edges - cad_edges),
                cad_only_edges=len(cad_edges - guide_edges)), hole_net


def audit():
    drawn = load_routes()
    routes = [dict(r, path=list(r['path'])) for r in drawn]
    # The current step-59 text explicitly requires this bend; its SVG is older.
    next(r for r in routes if r['step'] == 59)['path'].insert(1, (10, 2))
    electrical, hole_net = electrical_check(routes)
    p = P()
    # Same rectangle used by enclosure.py, expressed in hole-grid coordinates.
    charger = ((p.c - p.CHG_W / 2 - p.a2_x0 - PITCH / 2) / PITCH,
               (p.a2_y1 - p.CHG_D - .5 - p.a2_y0 - PITCH / 2) / PITCH,
               (p.c + p.CHG_W / 2 - p.a2_x0 - PITCH / 2) / PITCH,
               (p.a2_y1 - .5 - p.a2_y0 - PITCH / 2) / PITCH)
    crossings = []
    for first, second in itertools.combinations(routes, 2):
        seen = set()
        for a, b in segments(first):
            for c, d in segments(second):
                point = interior_crossing(a, b, c, d)
                if point is None:
                    continue
                rounded = tuple(round(v, 6) for v in point)
                if rounded in seen:
                    continue
                seen.add(rounded)
                crossings.append(dict(steps=[first['step'], second['step']],
                                      nets=[first['net'], second['net']], point=rounded,
                                      under_charger=charger[0] <= point[0] <= charger[2]
                                      and charger[1] <= point[1] <= charger[3]))
    approaches, bodies = [], []
    for route in routes:
        for hole, net in hole_net.items():
            if net == route['net']:
                continue
            distance = min(distance_to_segment(hole, a, b) for a, b in segments(route)) * PITCH
            if distance < 1.016 - EPS:
                approaches.append(dict(step=route['step'], hole=hole, net=net,
                                       center_distance_mm=round(distance, 4),
                                       center_hit=distance < EPS))
        for part in pb.PARTS:
            if part.side != 'smd-top' or not part.body:
                continue
            length = sum((interval[1] - interval[0]) * math.dist(a, b) * PITCH
                         for a, b in segments(route)
                         if (interval := rectangle_interval(a, b, part.body)) is not None)
            if length > EPS:
                bodies.append(dict(step=route['step'], part=part.ref,
                                   projected_overlap_mm=round(length, 4),
                                   nominal_body_height_mm=part.height))
    degree = Counter(h for r in routes for h in (r['a'], r['b']))
    junctions = [dict(hole=h, jumper_ends=n,
                      terminals=[pin for net, pins in pb.NETS.items() for pin in sorted(pins)
                                 if pb.pin_hole(pin) == h])
                 for h, n in degree.items() if n >= 3]
    scenarios = []
    for diameter in (.5, .6, .8):
        scenarios.append(dict(wire_od_mm=diameter, crossing_wire_height_mm=2 * diameter,
                              height_allowance_mm=.2, crossing_required_mm=round(2 * diameter + .2, 3),
                              legacy_1_1mm_budget_margin_mm=round(1.1 - 2 * diameter - .2, 3),
                              document_1_5mm_budget_margin_mm=round(1.5 - 2 * diameter - .2, 3),
                              over_1mm_body_required_mm=round(1. + diameter + .2, 3)))
    risky_steps = sorted({x['step'] for x in approaches + bodies})
    return dict(review_date='2026-10-11', result='NOT_VERIFIED', routes=routes,
                electrical=electrical, crossings=crossings, foreign_pin_approaches=approaches,
                nominal_top_body_overlaps=bodies, crowded_junctions=junctions,
                route_review_steps=risky_steps, diameter_scenarios=scenarios,
                assumptions=dict(pitch_mm=PITCH, charger_grid_rectangle=charger,
                                 step59_uses_current_text_waypoint=[10, 2],
                                 component_bodies='nominal rectangles in perfboard.py, not measured outlines',
                                 height_allowance_mm=.2,
                                 allowance_is='illustrative margin for bending/assembly; not measured solder height',
                                 legacy_top_height_budget_mm=1.1, document_top_height_budget_mm=1.5,
                                 common_od_scenarios='geometric comparisons only; not an AWG30 assignment to power nets',
                                 pad_diameter_and_solder_envelope='unknown; center distances do not certify pad clearance',
                                 finite_width_corridor_and_bend_radius='not globally routed or certified'),
                unknowns=['actual wire OD and conductor/current suitability by net',
                          'actual board pad/hole diameter and solder envelope',
                          'measured SMD outlines, component/pin heights and rework access',
                          'fully specified routes and layers; crossing stack and bend radius',
                          'U1 underside clearance, actual tape/foam compression and ME-1a CAD update',
                          'assembled A2 height and CT-13b enclosure fit'],
                references=[dict(label='Jonard: AWG30 Kynar OD 0.50mm',
                                 url='https://jonard.com/libraries/catalog_2021_1/files/basic-html/page79.html'),
                            dict(label='Adafruit: AWG30 silicone OD 0.80mm',
                                 url='https://www.adafruit.com/product/2051')],
                input_hashes={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in (GUIDE, ROOT / 'work/cube/perfboard.py', ROOT / 'work/cube/params.py')})


def diagram(data):
    p = P()
    xy = lambda h: (3 + PITCH / 2 + h[0] * PITCH, 3 + PITCH / 2 + h[1] * PITCH)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 37 30" role="img" aria-label="A2 점퍼 경로와 간섭 검토">',
             '<path d="M3 8 L8 3 H28.48 L33.48 8 V25.86 H3 Z" fill="#f8fafc" stroke="#64748b" stroke-width=".12"/>']
    for c in range(12):
        parts.append(f'<text x="{xy((c, 0))[0]}" y="2.4" text-anchor="middle" font-size=".8">{c}</text>')
    for r in range(9):
        parts.append(f'<text x="1.8" y="{xy((0, r))[1] + .3}" font-size=".8">{r}</text>')
        for c in range(12):
            if (c, r) in pb.REMOVED:
                continue
            x, y = xy((c, r))
            parts.append(f'<circle cx="{x}" cy="{y}" r=".22" fill="#a8b4c5"/>')
    for part in pb.PARTS:
        if part.side == 'smd-top' and part.body:
            x0, y0 = xy(part.body[:2]); x1, y1 = xy(part.body[2:])
            parts.append(f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" fill="#ede9fe" stroke="#8b5cf6" stroke-width=".08"><title>{html.escape(part.ref)}: 기존 모델 몸체</title></rect>')
    for route in data['routes']:
        points = ' '.join(f'{x:.5f},{y:.5f}' for x, y in map(xy, route['path']))
        color = '#b91c1c' if route['step'] in data['route_review_steps'] else '#0e7490'
        parts.append(f'<polyline class="wire" data-step="{route["step"]}" points="{points}" stroke="{color}" stroke-width=".5" opacity=".55" fill="none" stroke-linecap="round" stroke-linejoin="round"><title>{route["step"]}: {html.escape(route["net"])}</title></polyline>')
    for crossing in data['crossings']:
        x, y = xy(crossing['point'])
        parts.append(f'<circle cx="{x}" cy="{y}" r=".45" fill="#fbbf24" stroke="#92400e" stroke-width=".08"><title>단계 {crossing["steps"]} 교차</title></circle>')
    for hit in data['foreign_pin_approaches']:
        if hit['center_hit']:
            x, y = xy(hit['hole'])
            parts.append(f'<circle cx="{x}" cy="{y}" r=".7" fill="none" stroke="#dc2626" stroke-width=".14"><title>{hit["step"]}단계: 다른 넷 {hit["net"]} 패드</title></circle>')
    parts.append('<text x="3" y="28.3" font-size=".85">좌표도: 열 0→11, 행 0→8 · 윗면 · 선 외경 0.5mm 표시</text></svg>')
    return ''.join(parts)


def render(data):
    esc = lambda v: html.escape(str(v), quote=True)
    step_link = lambda n: f'<a href="START_조립가이드.html#step-{n}">{n}단계</a>'
    rows = lambda items: ''.join('<tr>' + ''.join(f'<td>{v}</td>' for v in row) + '</tr>' for row in items)
    pin_rows = rows([(step_link(x['step']), esc(x['hole']), esc(x['net']), f'{x["center_distance_mm"]:.2f}mm') for x in data['foreign_pin_approaches']])
    body_rows = rows([(step_link(x['step']), esc(x['part']), f'{x["projected_overlap_mm"]:.2f}mm', f'{x["nominal_body_height_mm"]:.2f}mm') for x in data['nominal_top_body_overlaps']])
    cross_rows = rows([(' + '.join(step_link(n) for n in x['steps']), esc(x['point']), '기존 U1 영역 안' if x['under_charger'] else '기존 U1 영역 밖') for x in data['crossings']])
    height_rows = rows([(f'{x["wire_od_mm"]:.2f}mm', f'{x["crossing_required_mm"]:.2f}mm', f'{x["legacy_1_1mm_budget_margin_mm"]:+.2f}mm', f'{x["document_1_5mm_budget_margin_mm"]:+.2f}mm', f'{x["over_1mm_body_required_mm"]:.2f}mm') for x in data['diameter_scenarios']])
    route_rows = []
    for route in data['routes']:
        n = route['step']
        notes = []
        notes += [f'다른 넷 {x["net"]}의 {x["hole"]} 패드 중심 통과' for x in data['foreign_pin_approaches'] if x['step'] == n and x['center_hit']]
        notes += [f'{x["part"]} 몸체 투영 영역 통과' for x in data['nominal_top_body_overlaps'] if x['step'] == n]
        notes += [f'{next(k for k in x["steps"] if k != n)}단계와 교차' for x in data['crossings'] if n in x['steps']]
        if n == 59:
            notes.append('(10,2) 경유 문구 반영; 기존 단계 그림은 직선')
        route_rows.append((step_link(n), esc(route['net']), esc(' → '.join(map(str, route['path']))), esc(' / '.join(notes) or '위 항목 미검출; 실물 합격 의미 아님')))
    selected = ''.join(f'<option value="{r["step"]}">{r["step"]} · {esc(r["net"])}</option>' for r in data['routes'])
    refs = ' · '.join(f'<a href="{esc(r["url"])}">{esc(r["label"])}</a>' for r in data['references'])
    pin_steps = '·'.join(map(str, sorted({x['step'] for x in data['foreign_pin_approaches'] if x['center_hit']}))) or '없음'
    body_steps = '·'.join(map(str, sorted({x['step'] for x in data['nominal_top_body_overlaps']}))) or '없음'
    under_charger = sum(x['under_charger'] for x in data['crossings'])
    junction_text = ' '.join(f'{esc(x["hole"])}의 {esc(", ".join(x["terminals"]))} 패드에는 내부 점퍼 {x["jumper_ends"]}개가 모입니다.' for x in data['crowded_junctions']) or '내부 점퍼 3개 이상이 모이는 곳은 검출되지 않았습니다.'
    return f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>A2 내부 배선 검증</title>
<style>body{{font:15px/1.7 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo",sans-serif;color:#1e293b;background:#f1f5f9;margin:0}}main{{max-width:1040px;margin:auto;padding:24px}}section{{background:white;padding:22px;margin:18px 0;border-radius:12px}}h1{{font-size:28px}}h2{{font-size:20px}}a{{color:#0369a1}}.notice{{background:#fff7ed;border-left:5px solid #ea580c;padding:16px}}table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;border-bottom:1px solid #e2e8f0;padding:10px;font-size:13px}}.scroll{{overflow:auto}}svg{{width:100%;max-height:700px}}select{{padding:9px;max-width:100%;font-size:15px}}.small{{font-size:13px;color:#475569}}nav{{display:flex;gap:18px;flex-wrap:wrap}}</style>
<main><nav><a href="START_조립가이드.html#step-46">단계별 제작 과정</a><a href="DESIGN_전체설계.html#cube-review">전체 설계</a><a href="A2_배선검증.json">검증 데이터</a></nav>
<h1>A2 내부 배선 · 제작 전 검증</h1><p>2026-10-11 · 실제 47~84단계 38개 점퍼를 분석했습니다.</p>
<div class="notice"><b>결과: 현재 경로는 제작 검증 미완료입니다.</b><br>다른 넷 패드 중심 통과 단계: {pin_steps}. 기존 윗면 부품 몸체 영역 통과 단계: {body_steps}. 전선 교차는 {len(data['crossings'])}곳이며 기존 충전 모듈 영역 안은 {under_charger}곳입니다. 얇은 선으로 바꾸는 것만으로 전체 제작 가능성을 확정할 수 없습니다.</div>
<section><h2>검증 범위와 한계</h2><p>38개 점퍼의 양끝 넷과 A2의 {data['electrical']['nets']}개 넷 연결성을 확인했습니다. 단계별 가이드와 기존 CAD는 각각 {data['electrical']['guide_only_edges']}개의 서로 다른 연결 구간을 사용합니다. 기존 CAD 테스트만으로 이 가이드의 물리 경로를 검증했다고 볼 수 없습니다.</p><p>좌표는 2.54mm 간격, 몸체는 기존 모델의 단순 사각형입니다. 59단계는 현재 문구대로 (10,2)를 경유해 분석했습니다. 피복 외경·실제 패드 크기·납땜 덩어리·굽힘 반경·모듈 아래 공간은 실측 전입니다. 모든 선의 외경을 동일하게 놓은 비교 계산이며 전원 구간에 AWG30을 지정하는 검증은 아닙니다.</p></section>
<section><h2>간섭 위치 확인</h2><label for="wire-select">강조할 단계 </label><select id="wire-select"><option value="all">38개 전체</option>{selected}</select><div>{diagram(data)}</div><p class="small">빨강 선: 경로 검토 대상 · 보라색: 윗면 SMD 몸체 · 빨강 원: 다른 넷 패드 중심 · 노랑 원: 전선 교차. 패드는 중심점만 표시하며 실제 구리 패드·납땜 크기는 포함하지 않았습니다.</p></section>
<section><h2>다른 넷의 납땜 패드 중심을 지나는 선</h2><p>피복이 있으면 곧바로 전기적 단락이 생기는 것은 아닙니다. 하지만 그 패드의 다리·납땜 위를 지나려면 높이를 확보하거나 옆으로 우회해야 합니다. 현재 직선의 평면 배치만으로는 간섭 없음 판정을 낼 수 없습니다.</p><div class="scroll"><table><tr><th>단계</th><th>패드 좌표</th><th>다른 넷</th><th>중심 간격</th></tr>{pin_rows}</table></div></section>
<section><h2>윗면 부품 몸체와 겹치는 선</h2><p>몸체 위로 넘어가는 방식은 높이 예산에 부품 높이와 전선 외경을 함께 더해야 합니다. 우회 경로는 아직 지정·검증하지 않았습니다. 실제 부품 윤곽은 배송품·제조사 도면으로 다시 확인합니다.</p><table><tr><th>단계</th><th>부품</th><th>몸체 안 통과 길이</th><th>모델 부품 높이</th></tr>{body_rows}</table></section>
<section><h2>전선 교차 {len(data['crossings'])}곳</h2><p>교차점에 납땜하지 않습니다. 절연 전선을 서로 다른 높이에 두거나 한쪽 경로를 바꿔야 합니다. 아랫면 우회도 아랫면 부품·기둥과의 간섭을 확인한 뒤 지정해야 합니다.</p><table><tr><th>단계</th><th>교차 좌표</th><th>기존 모듈 위치 기준</th></tr>{cross_rows}</table></section>
<section><h2>외경별 높이 예산 비교</h2><p>두 선 교차 = 외경×2 + 가정 여유 0.2mm. 부품 위 통과 = 부품 높이 1.0mm + 외경 + 가정 여유 0.2mm. 0.2mm는 비교용 가정이며 실제 납땜·굴곡을 실측한 값이 아닙니다. 1.1mm는 기존 모델 검사 한도, 1.5mm는 현재 문서의 윗면 높이 목표입니다. 양수 여유도 최종 수납 합격을 의미하지 않습니다.</p><div class="scroll"><table><tr><th>피복 포함 외경</th><th>두 선 교차 필요 높이</th><th>기존 1.1mm 여유</th><th>문서 1.5mm 여유</th><th>1mm 부품 위 필요 높이</th></tr>{height_rows}</table></div><p class="small">전선 규격 예시: {refs}</p></section>
<section><h2>한 패드에 모이는 연결</h2><p>{junction_text} 부품 단자와 함께 납땜할 공간·수리 접근성을 실물에서 확인해야 합니다. 이 표는 내부 점퍼만 세며 외부 인출선의 납땜 공간은 별도입니다.</p></section>
<section><h2>38개 구간별 검토</h2><div class="scroll"><table><tr><th>단계</th><th>넷</th><th>검사한 경로</th><th>확인 사항</th></tr>{rows(route_rows)}</table></div></section>
<section><h2>실물 검증 순서</h2><ol><li>기판의 홀·패드 크기와 선택 전선의 피복 외경을 측정합니다. 전원 구간은 도체 굵기·전류 적합성도 확인합니다.</li><li>52·54·56·79·84단계를 우회하도록 실제 부품을 놓고 경로를 정합니다. 부품 위 통과를 선택하면 적층 높이를 실측합니다.</li><li>자투리 기판에 가장 밀집한 접합점과 교차부를 시험 납땜하고 최고 높이를 측정합니다.</li><li>A2 한 장을 조립하고 전원 없이 각 넷의 연속성과 다른 넷 사이의 의도치 않은 연결을 검사합니다. 반도체·저항 때문에 모든 다른 넷이 무조건 무한 저항인 것은 아니므로 회로와 대조합니다.</li><li>전류 제한 벤치 시험과 실제 U1·절연재 적층을 확인한 뒤 CT-13b로 선 눌림·덮개 닫힘을 검증합니다.</li></ol><p><a href="../../../../docs/01-하드웨어/05-제작-시험-실측값.md">현재 실측·시험 기준</a> · <a href="../../../../docs/01-하드웨어/01-큐브.md">큐브 제작 기준</a></p></section>
</main><script>document.getElementById('wire-select').addEventListener('change',event=>{{const chosen=event.target.value;document.querySelectorAll('.wire').forEach(wire=>{{wire.style.opacity=chosen==='all'?'.55':wire.dataset.step===chosen?'1':'.07';}});}});</script></html>'''


def main():
    data = audit()
    (OUT / 'A2_배선검증.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    (OUT / 'A2_배선검증.html').write_text(render(data))
    print(json.dumps(dict(result=data['result'], electrical=data['electrical'],
                          crossings=len(data['crossings']),
                          under_charger_crossings=sum(x['under_charger'] for x in data['crossings']),
                          foreign_pin_hits=len(data['foreign_pin_approaches']),
                          body_overlap_steps=[x['step'] for x in data['nominal_top_body_overlaps']],
                          report=str(OUT / 'A2_배선검증.html')), ensure_ascii=False))


if __name__ == '__main__':
    main()
