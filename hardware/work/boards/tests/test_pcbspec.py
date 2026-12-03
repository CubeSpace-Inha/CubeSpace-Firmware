import json
from pathlib import Path
import pytest
from work.boards import pcbspec, perf
from work.cube import a2pcb, perfboard as pb
from work.cube.params import P


def test_to_kicad_matches_a2():
    """공통 좌표식(행 수만 받음)이 큐브 좌표로 가는 A2 식과 모든 구멍에서 같고, A2 부품마다 pcbspec.part로 다시 만든
    자리(targets·x·y·rot·h)가 A2 명세와 같다. targets는 큐브 좌표 식으로 따로 구한 핀 자리와도 맞춘다."""
    assert pcbspec.to_kicad(9, 0, 0) == (1.27, 21.59)
    h0 = P().hole(0, 0)
    for c in range(12):
        for r in range(9):
            assert pcbspec.to_kicad(9, c * perf.PITCH, r * perf.PITCH) == pytest.approx(a2pcb.to_kicad(*P().hole(c, r)))
    perf_part = {x.ref: x for x in pb.PARTS} | {r: x for r, (x, _) in a2pcb.SPARE.items()}
    s = a2pcb.spec()
    for q in s['parts']:
        p = perf_part[q['ref']]
        if perf.PKG[p.pkg]['kind'] == 'sot':
            _, feet, _ = perf.sot_geometry(p)
            cube = {n: a2pcb.to_kicad(h0[0] + (f[0] + f[2]) / 2, h0[1] + (f[1] + f[3]) / 2) for n, f in feet.items()}
        else:
            cube = {n: a2pcb.to_kicad(*P().hole(*h)) for n, h in p.pins.items()}
        pin = {k: next(n for n, v in cube.items() if v == pytest.approx(t, abs=1e-6)) for k, t in q['targets'].items()}
        assert sorted(pin.values()) == sorted(p.pins), q['ref']
        r = pcbspec.part(p, 9, {k: (n, q['pads'][k]) for k, n in pin.items()}, q['lib'], q['fp'])
        assert (r['targets'], r['pads'], r['x'], r['y'], r['rot'], r['h']) == \
            (q['targets'], q['pads'], q['x'], q['y'], q['rot'], q['h']), q['ref']
    # 따로 맞춘 값: v2에서 더한 키를 빼면 주문한 보드를 만든 명세(output/cube-pcb, 큐브 좌표 식 시절 v1)와 같다
    v1 = lambda d: {**{k: v for k, v in d.items() if k not in ('name', 'zip', 'texts', 'fixed', 'parts', 'wires', 'keepouts')},
                    'parts': [{k: v for k, v in p.items() if k not in ('courtyard', 'custom')} for p in d['parts']],
                    'wires': [{k: v for k, v in w.items() if k not in ('w', 'h', 'drill')} for w in d['wires']],
                    'keepouts': [{k: v for k, v in x.items() if k != 'allow'} for x in d['keepouts']]}
    git = json.loads((Path(__file__).resolve().parents[3] / 'output' / 'cube-pcb' / 'a2pcb_spec.json').read_text(encoding='utf-8'))
    assert v1(json.loads(json.dumps(s))) == v1(git)


def test_outline_and_rules():
    assert pcbspec.outline(8, 4) == [[0, 0], [20.32, 0], [20.32, 10.16], [0, 10.16]]
    assert pcbspec.rect_to_kicad(4, (0, 0, 2.54, 5.08)) == pytest.approx([1.27, 3.81, 3.81, 8.89])
    assert pcbspec.rules(['GND']) == {'clear': 0.2, 'edge': 0.3, 'via_d': 0.6, 'via_drill': 0.3,
                                      'width': {'GND': 0.5, '*': 0.3}}
