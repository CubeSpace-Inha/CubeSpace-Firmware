"""PCB 보드 파일을 만든다(KiCad 내장 파이썬 3.9 + pcbnew로 실행). 기판마다 다른 값은 모두 명세 JSON v2(pcbspec.py 설명)에 있다.
명세를 읽어 외형·발자국(라이브러리 또는 직접 만든 패드)·외부 전선 패드·금지 영역·규칙을 넣고, 놓인 패드를 pcbnew에서 다시 읽어
격자 라우터(pcb_route.py)로 배선한다. 실크 글을 넣고 <name>.kicad_pcb·<name>_pads.json·<name>_parts.csv를 쓴 뒤,
저장한 보드를 pcbnew DRC로 검사해 drc.json을 쓴다. 라우터가 다 못 이으면 못 이은 넷을 찍고 실패로 끝난다.
모든 기판에 같은 손납땜 규칙: 실크 글 1.0/0.15·패드에서 0.2·남의 마당 밖·제 패드가 1 mm 넘게 가까울 때만(labels),
두 패드 SMD 칩 패드 사이 배선 금지(chip_gap), 눕힌 몸체(flat_body) 밑 비아 금지, 비운 자리는 실크·Fab 이름에 (NC).
실행: python3 pcb_kicad.py <명세 JSON> <출력 폴더> <KiCad 발자국 폴더>"""
import csv
import importlib.util
from collections import Counter
import json
import math
import re
import sys
import tempfile
from pathlib import Path
import pcbnew as P

_spec = importlib.util.spec_from_file_location('pcb_route', Path(__file__).with_name('pcb_route.py'))
_route = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_route)

mm = P.FromMM
LAYER = {'F': P.F_Cu, 'B': P.B_Cu}
SILK = {'F': P.F_SilkS, 'B': P.B_SilkS}
CRT = {'F': P.F_CrtYd, 'B': P.B_CrtYd}
SILK_H, SILK_T = 1.0, 0.15       # 실크 글 높이·굵기: JLCPCB 표준 공정 최소(높이 1.0, 굵기 0.15 = pcbspec.SILK_W). 더 작으면 고정밀 옵션
GAP, PAD_GAP, EDGE = 0.1, 0.2, 0.3   # 실크 글과 다른 실크 사이, 구리 패드까지(JLCPCB 패드–실크 최소 0.15보다 넉넉히), 판 가장자리까지
NEAR = 2.5                       # 실크 글을 먼저 찾을 자기 부품 곁(기준점에서)
MARGIN = 1.0                     # 부품·전선 이름 글 가운데는 남의 패드보다 제 패드에 이만큼 넘게 가깝다(남의 이름으로 읽히지 않게)
FAR = 32.0                       # 판 글(명세 texts)은 곁에 없으면 판 전체에서 찾는다(빠지면 안 됨)
SMD2 = ('Resistor_SMD', 'Capacitor_SMD', 'Diode_SMD')     # 두 패드 칩(0805·1210·SOD-123·SOD-123W)
PAD_SEP = 0.5                    # 다른 발자국·다른 넷 구리 패드 가장자리끼리(손납땜 다리 방지)
ENTRY = 1.2                      # 전선 피복 자리(perf.PKG['WIRE']['D'], 이 파이썬은 perf를 못 읽음): 스루홀 전선 패드의 들어오는 면
FAB_R, FAB_SMALL = 15, 0.6      # Fab 글 자리 찾는 반경(0.2 걸음 15 = 3 mm), 줄일 글 높이. 글 상자끼리 틈은 0(상자에 글자 둘레 여백이 있음)


def V(x, y):
    return P.VECTOR2I(mm(x), mm(y))


def xy(v):
    return P.ToMM(v.x), P.ToMM(v.y)


def _mean(ps):
    return sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps)


def text(parent, s, side):
    t = P.PCB_TEXT(parent)
    t.SetText(s)
    t.SetLayer(SILK[side])
    t.SetMirrored(side == 'B')
    parent.Add(t)
    return t


def _mm(r):
    return P.ToMM(r.GetLeft()), P.ToMM(r.GetTop()), P.ToMM(r.GetRight()), P.ToMM(r.GetBottom())


def _box(item):
    return _mm(item.GetBoundingBox())


def _hit(a, b, gap=0.0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def _lines(g):
    """실크 그림의 선 상자들: 사각형은 네 변만(안쪽은 비어 있음), 그 밖은 외곽 상자."""
    x0, y0, x1, y1 = bx = _box(g)
    w = P.ToMM(g.GetWidth()) if g.GetClass() == 'PCB_SHAPE' and g.GetShape() == P.SHAPE_T_RECT else 0
    return [(x0, y0, x1, y0 + w), (x0, y1 - w, x1, y1), (x0, y0, x0 + w, y1), (x1 - w, y0, x1, y1)] if w else [bx]


def labels(b, texts, outline):
    """실크 글 [(글, 면, 기준점, 자기 사각형, 무리)]을 차례로 놓는다: 기준점에서 가까운 자리부터(0.2 mm 걸음, 가로·세로) 같은 면의 패드와
    PAD_GAP, 먼저 놓은 글과 GAP 넘게, 판 가장자리에서 EDGE 넘게 떨어지고 같은 면 남의 발자국 마당(courtyard)에 걸치지 않는 첫 자리
    (외부 전선은 부품을 단 뒤 넣으니 남의 몸체 밑 글은 가려진다; 부품 이름은 제 마당 안이어도 됨). 무리(전선/부품)가 있으면 글 가운데가
    같은 면 같은 무리의 다른 것보다 자기 것(전선 패드/부품 마당 사각형)에 가까워야 하고, 같은 면 구리 패드(스루홀은 두 면, 어느 넷·
    발자국이든) 가운데 제 패드가 남의 패드보다 MARGIN 넘게 가까워야 한다(남의 이름으로 읽히지 않게).
    실크 선을 피한 자리 → 실크 선 위(실크 겹침 경고) 순으로, 단계마다 자기 곁(NEAR 안)을 먼저 보고 8 mm 안까지. 끝내 없으면 그 글을
    숨긴다(패드 위에 두면 마스크가 잘라 남의 극성 표시처럼 보이는 조각이 남음). 판 글(무리 없음)은 판 전체에서도 없으면 빌드를 멈춘다.
    발자국 라이브러리의 실크 글이 패드에 PAD_GAP 안으로 다가가거나 남의 마당에 걸려도 뺀다. 숨기거나 뺀 글 목록을 돌려준다. 부품은 조립 가이드 그림·자리 표·1:1 PDF(Fab 글)로 찾는다."""
    mine = {t.m_Uuid.AsString() for t, _, _, _, _ in texts}
    hidden = []
    for fp in b.GetFootprints():                 # 라이브러리 실크 글(D2 DO-41의 K)이 패드에 걸리면 뺀다. K는 실크 띠·네모 패드로 보인다
        for g in list(fp.GraphicalItems()):
            sd = next((k for k, L in SILK.items() if g.GetLayer() == L), None)
            if g.GetClass() == 'PCB_TEXT' and sd and g.m_Uuid.AsString() not in mine and \
                    (any(_hit(_box(g), _box(q), PAD_GAP) for f in b.GetFootprints() for q in f.Pads() if q.IsOnLayer(LAYER[sd])) or
                     any(_hit(_box(g), _mm(f.GetCourtyard(CRT[sd]).BBox())) for f in b.GetFootprints()
                         if f is not fp and f.GetCourtyard(CRT[sd]).OutlineCount())):
                hidden.append(fp.GetReference() + ' ' + g.GetText())
                fp.Remove(g)
    hard, done, line, yard, owner = ({'F': [], 'B': []} for _ in range(5))
    for fp in b.GetFootprints():
        for q in fp.Pads():
            for sd, L in LAYER.items():
                if q.IsOnLayer(L):
                    hard[sd].append(_box(q))
                    owner[sd].append(fp.m_Uuid.AsString())
        for g in fp.GraphicalItems():
            for sd, L in SILK.items():
                if g.GetLayer() == L and g.m_Uuid.AsString() not in mine:
                    line[sd] += _lines(g)                    # 사각형은 네 변만(안쪽에 글을 둘 수 있게)
        for sd, L in CRT.items():
            if fp.GetCourtyard(L).OutlineCount():
                yard[sd].append((fp.m_Uuid.AsString(), _mm(fp.GetCourtyard(L).BBox())))
    for g in b.Drawings():                       # 명세 silk 선(판 위 실크 선)도 글이 피한다
        sd = next((k for k, L in SILK.items() if g.GetLayer() == L), None)
        if g.GetClass() == 'PCB_SHAPE' and sd:
            line[sd].append(_box(g))
    n = int(FAR / 0.2)
    spots = sorted(((i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)), key=lambda v: (math.hypot(*v), v))

    def free(t, sd, a, me, rivals, own, lines, r):
        own_p = [o for u, o in zip(owner[sd], hard[sd]) if u == own]
        other_p = [o for u, o in zip(owner[sd], hard[sd]) if u != own]
        for i, j in spots:
            if math.hypot(i, j) * 0.2 > r:
                return False
            for ang in (0, 90):
                t.SetTextAngleDegrees(ang)
                t.SetPosition(V(a[0] + 0.2 * i, a[1] + 0.2 * j))
                bx = _box(t)
                c = ((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2)
                if min(_route._edge(x, y, outline) for x in bx[::2] for y in bx[1::2]) >= EDGE and \
                        all(_route._box(*c, *me) < _route._box(*c, *v) for v in rivals) and \
                        (not own_p or min(_route._box(*c, *o) for o in own_p) + MARGIN <= min(_route._box(*c, *o) for o in other_p)) and \
                        not any(_hit(bx, o, PAD_GAP) for o in hard[sd]) and not any(_hit(bx, o, GAP) for o in done[sd] + lines) and \
                        not any(u != own and _hit(bx, o) for u, o in yard[sd]):
                    return True
        return False
    for t, sd, a, me, grp in texts:
        t.SetTextSize(V(SILK_H, SILK_H))
        t.SetTextThickness(mm(SILK_T))
        fp = t.GetParentFootprint()
        own = fp.m_Uuid.AsString() if fp else ''
        rivals = [v for u, d, _, v, g in texts if grp and g == grp and d == sd and u is not t]
        if any(free(t, sd, a, me, rivals, own, ls, r) for ls in (line[sd], []) for r in (NEAR, 8.0)) or \
                not grp and any(free(t, sd, a, me, rivals, own, ls, FAR) for ls in (line[sd], [])):
            done[sd].append(_box(t))
        else:                                    # 부품 이름(필드)은 숨기고, 따로 넣은 글은 뺀다(글의 숨김은 파일에 남지 않음)
            assert grp, ('판 글(명세 texts) 자리 없음', t.GetText())      # 극성·넷 이름 같은 판 글은 빠지면 안 된다
            hidden.append(t.GetText())
            if t.GetClass() == 'PCB_FIELD':
                t.SetVisible(False)
            else:
                t.GetParent().Remove(t)
    return hidden


def fab_apart(b, fps):
    """1:1 PDF의 Fab 글(부품 이름·값, 전선 이름) 상자가 면마다 서로 겹치지 않게 한다(명세 fab_apart, A2는 그대로).
    이름을 먼저, 값을 나중에, fps(명세 부품·전선 순서) 차례로 본다. 먼저 놓은 글과 겹치지 않으면 제자리, 겹치면 제 패드 가운데에서
    가까운 곳부터(0.2 걸음, 제 방향·가로/세로, 제 크기 → FAB_SMALL) 같은 면 패드(스루홀·비도금 구멍 포함)에 걸치지 않고 글 가운데에서
    가장 가까운 패드·몸체 그림(Fab 선)이 제 발자국 것인 첫 자리로 옮긴다(남의 이름·값으로 읽히지 않게, 판 끝 전선 패드 이름은 판 밖
    종이에 와도 됨). FAB_R 안에 자리가 없으면 빌드를 멈춘다."""
    # ponytail: 앞에서부터 첫 자리(되돌아보지 않음), 막히면 빌드가 멈춤. 더 빽빽한 기판이면 겹치는 무리를 함께 다시 놓기
    spots = sorted(((i, j) for i in range(-FAB_R, FAB_R + 1) for j in range(-FAB_R, FAB_R + 1)), key=lambda v: (math.hypot(*v), v))
    for L, cu in ((P.F_Fab, P.F_Cu), (P.B_Fab, P.B_Cu)):
        pads = [(fp.m_Uuid.AsString(), _box(q)) for fp in b.GetFootprints() for q in fp.Pads()
                if q.IsOnLayer(cu) or q.GetAttribute() == P.PAD_ATTRIB_NPTH]
        marks = pads + [(fp.m_Uuid.AsString(), _box(g)) for fp in b.GetFootprints() for g in fp.GraphicalItems()
                        if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() == L]
        ts = [(fp, t) for fp in fps for t in fp.GraphicalItems() if t.GetClass() == 'PCB_TEXT' and t.GetLayer() == L]
        ts += [(fp, t) for fp in fps for t in fp.GetFields() if t.GetLayer() == L and t.IsVisible()]
        done = []

        def free(t, own):
            bx = _box(t)
            c = ((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2)
            return not any(_hit(bx, o) for o in done) and not any(_hit(bx, o) for _, o in pads) and \
                min(marks, key=lambda v: (_route._box(*c, *v[1]), v[0] != own))[0] == own
        for fp, t in ts:
            if any(_hit(_box(t), o) for o in done):
                (x, y), a = _mean([xy(q.GetPosition()) for q in fp.Pads()]), t.GetTextAngleDegrees()

                def fits(s):
                    t.SetTextSize(V(s, s))
                    t.SetTextThickness(mm(0.15 * s))
                    for i, j in spots:
                        for d in (a, 90 if a % 180 == 0 else 0):
                            t.SetTextAngleDegrees(d)
                            t.SetPosition(V(x + 0.2 * i, y + 0.2 * j))
                            if free(t, fp.m_Uuid.AsString()):
                                return True
                    return False
                assert fits(P.ToMM(t.GetTextHeight())) or fits(FAB_SMALL), ('Fab 글 자리 없음', fp.GetReference(), t.GetShownText(True))
            done.append(_box(t))


def rules(b, r, wide):
    ds = b.GetDesignSettings()
    b.SetCopperLayerCount(2)
    ds.SetBoardThickness(mm(1.6))
    ds.m_MinClearance, ds.m_CopperEdgeClearance = mm(r['clear']), mm(r['edge'])
    ds.m_TrackMinWidth, ds.m_ViasMinSize, ds.m_MinThroughDrill = mm(r['width']['*']), mm(r['via_d']), mm(r['via_drill'])
    ns, pw = ds.m_NetSettings, P.NETCLASS('Power')
    for nc, w in ((ns.GetDefaultNetclass(), r['width']['*']), (pw, r['width'][wide[0]])):
        nc.SetClearance(mm(r['clear']))
        nc.SetTrackWidth(mm(w))
        nc.SetViaDiameter(mm(r['via_d']))
        nc.SetViaDrill(mm(r['via_drill']))
    ns.SetNetclass('Power', pw)
    for n in wide:
        ns.SetNetclassPatternAssignment(n, 'Power')


def custom(b, p, net):
    """직접 만드는 패드(명세 custom, KiCad 자리 그대로): drill 없음 = 부품 면 SMD, drill이 있고 w ≤ drill = 비도금 구멍(구리 없음),
    그 밖 = 도금 스루홀. 면 B 부품은 앞면에 좌우 거울로 만들어 뒤집는다(라이브러리 발자국과 같은 길). 이름은 실크(Reference)와
    Fab(1:1 PDF)에 둔다."""
    fp = P.FOOTPRINT(b)
    fp.SetReference(p['ref'])
    fp.SetValue(p['value'])
    fp.Value().SetVisible(False)
    b.Add(fp)
    cx, cy = _mean([(c['x'], c['y']) for c in p['custom']])
    fp.SetPosition(V(cx, cy))
    m = -1 if p['side'] == 'B' else 1
    for c in p['custom']:
        q = P.PAD(fp)
        if c['drill'] is None:
            q.SetAttribute(P.PAD_ATTRIB_SMD)
            q.SetLayerSet(P.PAD.SMDMask())
        elif c['w'] <= c['drill']:
            q.SetAttribute(P.PAD_ATTRIB_NPTH)
            q.SetLayerSet(P.PAD.UnplatedHoleMask())
        else:
            q.SetAttribute(P.PAD_ATTRIB_PTH)
            q.SetLayerSet(P.PAD.PTHMask())
        q.SetShape(P.F_Cu, P.PAD_SHAPE_CIRCLE if c['shape'] == 'circle' else P.PAD_SHAPE_RECT)
        q.SetSize(P.F_Cu, V(c['w'], c['h']))
        if c['drill'] is not None:
            q.SetDrillSize(V(c['drill'], c['drill']))
        if c['net']:
            q.SetNet(net[c['net']])
        q.SetNumber(c['num'])                    # 형식(비도금)을 정한 뒤에(비도금으로 바꾸면 번호가 지워짐)
        fp.Add(q)
        q.SetPosition(V(cx + m * (c['x'] - cx), c['y']))
    fab = P.PCB_TEXT(fp)
    fab.SetText('${REFERENCE}')
    fab.SetLayer(P.F_Fab)
    fab.SetTextSize(V(0.8, 0.8))
    fab.SetTextThickness(mm(0.12))
    fab.SetPosition(V(cx, cy))
    fp.Add(fab)
    if p['side'] == 'B':
        fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    return fp


def place(b, p, fpdir, net, silk_w=None):
    """발자국을 targets에 맞춰 놓는다: 0/90/180/270 중 패드 배치가 targets와 가장 닮은 회전, 패드 중심 평균 = targets 평균 + move.
    직접 만드는 패드(custom)는 그 자리 그대로(move 없음). silk_w(명세 silk_w)가 있으면 실크 외곽선을 그 굵기로(라이브러리 선이
    더 가늘면 넓힘), 없으면 라이브러리 그대로·눕힌 몸체 0.12(A2)."""
    tc = _mean(list(p['targets'].values()))
    if p['custom']:
        assert not any(p['move']), (p['ref'], '직접 만든 패드는 옮기지 않음')
        fp = custom(b, p, net)
        dx, dy, rot = 0, 0, lambda x, y: (x, y)
    else:
        fp = P.FootprintLoad(str(Path(fpdir) / (p['lib'] + '.pretty')), p['fp'])
        fp.SetReference(p['ref'])
        fp.SetValue(p['value'])
        b.Add(fp)
        if p['side'] == 'B':
            fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        dx, dy, turn = p['move']
        ct, st = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        rot = lambda x, y: (tc[0] + (x - tc[0]) * ct + (y - tc[1]) * st, tc[1] - (x - tc[0]) * st + (y - tc[1]) * ct)
        tg = {k: rot(x, y) for k, (x, y) in p['targets'].items()}

        def err(r):
            fp.SetOrientationDegrees(r)
            at = {q.GetNumber(): xy(q.GetPosition()) for q in fp.Pads()}
            c = _mean(list(at.values()))
            return sum(math.hypot(at[k][0] - c[0] - tg[k][0] + tc[0], at[k][1] - c[1] - tg[k][1] + tc[1]) for k in tg)
        fp.SetOrientationDegrees(min((0, 90, 180, 270), key=err))
        c = _mean([xy(q.GetPosition()) for q in fp.Pads()])
        fp.Move(V(tc[0] + dx - c[0], tc[1] + dy - c[1]))
        for q in fp.Pads():
            q.SetNet(net[p['pads'][q.GetNumber()]])
    label = fp.Reference()
    if p['nc']:                                  # 비워 둘 자리: 실크·Fab(1:1 PDF) 이름에 (NC)
        label.SetVisible(False)
        fp.SetDNP(True)
        label = text(fp, p['ref'] + ' (NC)', p['side'])
        for g in fp.GraphicalItems():
            if g.GetClass() == 'PCB_TEXT' and g.GetText() == '${REFERENCE}':
                g.SetText('${REFERENCE} (NC)')
    crt, fab, silk = ((P.F_CrtYd, P.F_Fab, P.F_SilkS) if p['side'] == 'F' else (P.B_CrtYd, P.B_Fab, P.B_SilkS))
    yd = p['courtyard']
    if yd:                                       # 이 보드에서만 마당을 바꾼다(라이브러리는 그대로): 패드 중심 원 또는 사각형
        _drop(fp, crt)
        if 'circle' in yd:
            cx, cy = _mean([xy(q.GetPosition()) for q in fp.Pads()])
            c = _shape(fp, P.SHAPE_T_CIRCLE, crt, 0.05)
            c.SetCenter(V(cx, cy))
            c.SetEnd(V(cx + yd['circle'] / 2, cy))
        else:
            ps = [(u + dx, v + dy) for u, v in (rot(*yd['rect'][:2]), rot(*yd['rect'][2:]))]
            r = _shape(fp, P.SHAPE_T_RECT, crt, 0.05)
            r.SetStart(V(min(v[0] for v in ps), min(v[1] for v in ps)))
            r.SetEnd(V(max(v[0] for v in ps), max(v[1] for v in ps)))
    if p['flat_body']:                           # 눕힌 TO-92: 발자국 그림(세운 모양, 패드 줄 반대쪽)을 만능기판 몸체 사각형으로
        _drop(fp, crt, fab, silk)                # 바꿔 굽힌 쪽이 보드에 보이고 마당 검사가 실제 몸체를 본다(같은 move·돌림)
        ps = [(u + dx, v + dy) for u, v in (rot(*p['flat_body'][:2]), rot(*p['flat_body'][2:]))]
        for L, w in ((crt, 0.05), (fab, 0.1), (silk, silk_w or 0.12)):
            r = _shape(fp, P.SHAPE_T_RECT, L, w)
            r.SetStart(V(min(v[0] for v in ps), min(v[1] for v in ps)))
            r.SetEnd(V(max(v[0] for v in ps), max(v[1] for v in ps)))
    if silk_w:
        for g in fp.GraphicalItems():
            if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() == silk and g.GetWidth() < mm(silk_w):
                g.SetWidth(mm(silk_w))
    return fp, label


def _drop(fp, *layers):
    for g in list(fp.GraphicalItems()):
        if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() in layers:
            fp.Remove(g)
            g.thisown = 0                        # Remove 감싸개가 소유를 파이썬에 넘긴다: 지우면 다음 FootprintLoad가 깨짐


def _shape(fp, kind, layer, w):
    g = P.PCB_SHAPE(fp, kind)
    g.SetLayer(layer)
    g.SetWidth(mm(w))
    fp.Add(g)
    return g


def chip_gap(fp):
    """두 패드 칩의 두 패드 사이 틈(패드 폭만큼) 사각형. 라우터만 쓰는 금지 사각형으로 넘긴다: 칩 패드 사이로 남의 넷 배선이
    지나면 납 다리 하나로 그 넷이 칩 넷에 붙는다."""
    a, c = sorted(_box(q) for q in fp.Pads())
    if a[2] <= c[0]:                             # 가로로 나란한 두 패드
        return [a[2], min(a[1], c[1]), c[0], max(a[3], c[3])]
    a, c = sorted((a, c), key=lambda r: r[1])
    return [min(a[0], c[0]), a[3], max(a[2], c[2]), c[1]]


def wire(b, w, net):
    """외부 전선 패드: drill이 있으면 스루홀 원(w × h, 구멍 drill), 없으면 SMD 사각형 w × h. 전선이 들어오는 면(side)에 놓는다.
    이름(J_ 뗀 것)은 실크와 Fab(1:1 PDF, 실크 이름을 숨겨도 남음)에. 모선 띠(STRIP_)는 Fab 이름 없음(띠 곁 실크 넷 이름이 가름)."""
    fp = P.FOOTPRINT(b)
    fp.SetReference(w['ref'])
    fp.SetValue(w['net'])
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    b.Add(fp)
    q = P.PAD(fp)
    q.SetNumber('1')
    if w['drill'] is None:
        q.SetAttribute(P.PAD_ATTRIB_SMD)
        q.SetShape(P.F_Cu, P.PAD_SHAPE_RECT)
        q.SetLayerSet(P.PAD.SMDMask())
        q.SetSize(P.F_Cu, V(w['w'], w['h']))
    else:
        q.SetAttribute(P.PAD_ATTRIB_PTH)
        q.SetShape(P.F_Cu, P.PAD_SHAPE_CIRCLE)
        q.SetLayerSet(P.PAD.PTHMask())
        q.SetSize(P.F_Cu, V(w['w'], w['h']))
        q.SetDrillSize(V(w['drill'], w['drill']))
    q.SetNet(net[w['net']])
    fp.Add(q)
    fp.SetPosition(V(w['x'], w['y']))
    name = w['ref'][2:] if w['ref'].startswith('J_') else w['ref']
    label = text(fp, name, 'F')
    if not name.startswith('STRIP_'):
        fab = P.PCB_TEXT(fp)                     # 1:1 PDF용 이름(Fab 층, 기판에 인쇄 안 됨): 실크 이름을 숨겨도 남는다
        fab.SetText(name)
        fab.SetLayer(P.F_Fab)
        fab.SetTextSize(V(0.8, 0.8))
        fab.SetTextThickness(mm(0.12))
        fab.SetPosition(V(w['x'], w['y'] - 1.5))
        fp.Add(fab)
    if w['side'] == 'B':
        fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    return label


def keepout(b, k):
    z = P.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetLayer(LAYER[k['layer']])
    for f in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints,
              z.SetDoNotAllowZoneFills):
        f(True)
    x0, y0, x1, y1 = k['rect']
    o = z.Outline()
    o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(mm(x), mm(y))
    b.Add(z)


def check_spec(s):
    """명세 약속(어기면 멈춤, pcbspec.validate와 같음): fixed는 있는 부품, 전선 smd ⇔ drill 없음, 직접 만든 패드 부품은
    몸체 사각형(flat_body)이 있다(없으면 높이·금지·전선 피복·실크 검사가 볼 몸체가 없다)."""
    refs = {p['ref'] for p in s['parts']}
    assert set(s['fixed']) <= refs, ('fixed에 없는 부품', sorted(set(s['fixed']) - refs))
    bad = [w['ref'] for w in s['wires'] if w['smd'] != (w['drill'] is None)]
    assert not bad, ('전선 smd와 drill이 다름', bad)
    bad = [p['ref'] for p in s['parts'] if p['custom'] and not p['flat_body']]
    assert not bad, ('직접 만든 패드 부품에 몸체(flat_body) 없음', bad)
    bad = [x['why'] for x in s.get('silk', []) if x['width'] < SILK_T]
    assert not bad, ('실크 선 굵기 %g 미만' % SILK_T, bad)


def check_faces(s, fps):
    """옮긴 뒤에도 면 규칙을 지키는지 발자국의 몸체 그림(Fab 선)으로 본다: 높이 구역(zones)마다 한도 넘는 부품 없음,
    몸체 금지(kind body)에 allow 말고 부품 없음. 부품마다 몸체 그림·마당이 있어야 한다(없으면 멈춤)."""
    body = [k for k in s['keepouts'] if k['kind'] == 'body']
    for p, fp in zip(s['parts'], fps):
        fab = P.F_Fab if p['side'] == 'F' else P.B_Fab
        bs = [_box(g) for g in fp.GraphicalItems() if g.GetLayer() == fab and g.GetClass() == 'PCB_SHAPE']
        assert bs, (p['ref'], '몸체 그림(Fab) 없음')
        assert fp.GetCourtyard(CRT[p['side']]).OutlineCount(), (p['ref'], '마당(courtyard) 없음')
        c = min(v[0] for v in bs), min(v[1] for v in bs), max(v[2] for v in bs), max(v[3] for v in bs)
        for z in s['zones']:
            assert not (p['side'] == z['layer'] and p['h'] > z['max_h'] and _hit(c, z['rect'])), (p['ref'], '높이 구역')
        for k in body:
            assert not (p['side'] == k['layer'] and p['ref'] not in k.get('allow', []) and _hit(c, k['rect'])), (p['ref'], k['why'])


def _rgap(a, c):
    return math.hypot(max(c[0] - a[2], 0, a[0] - c[2]), max(c[1] - a[3], 0, a[1] - c[3]))


def check_hand_solder(s, b, fps):
    """손납땜 규칙(모든 기판, 어기면 멈춤): 다른 발자국·다른 넷 구리 패드(같은 면, 스루홀은 두 면, 외곽 상자) 사이 PAD_SEP 이상,
    스루홀 전선 패드의 들어오는 면에 ENTRY 사각형 안으로 다른 부품 몸체(Fab 그림, 원·호는 원으로)가 들어오지 않음."""
    ps = [(fp.GetReference(), q.GetNetname(), _box(q), {sd for sd, L in LAYER.items() if q.IsOnLayer(L)})
          for fp in b.GetFootprints() for q in fp.Pads() if q.GetAttribute() != P.PAD_ATTRIB_NPTH]
    near = [(a[0], c[0], round(_rgap(a[2], c[2]), 3)) for i, a in enumerate(ps) for c in ps[i + 1:]
            if a[0] != c[0] and a[1] != c[1] and a[3] & c[3] and _rgap(a[2], c[2]) < PAD_SEP - 1e-6]
    assert not near, ('다른 넷 패드 사이 %g mm 안' % PAD_SEP, near)
    body = {}
    for p, fp in zip(s['parts'], fps):
        fab = P.F_Fab if p['side'] == 'F' else P.B_Fab
        for g in fp.GraphicalItems():
            if g.GetLayer() == fab and g.GetClass() == 'PCB_SHAPE':      # 원·호 = 중심 점과 반지름, 그 밖 = 외곽 상자
                if g.GetShape() in (P.SHAPE_T_CIRCLE, P.SHAPE_T_ARC):
                    cx, cy = xy(g.GetCenter())
                    body.setdefault(p['side'], []).append((p['ref'], (cx, cy, cx, cy), P.ToMM(g.GetRadius())))
                else:
                    body.setdefault(p['side'], []).append((p['ref'], _box(g), 0))
    h = ENTRY / 2
    for w in s['wires']:
        if w['drill'] is not None:
            sq = (w['x'] - h, w['y'] - h, w['x'] + h, w['y'] + h)
            hit = [ref for ref, bx, rad in body.get(w['side'], []) if _rgap(bx, sq) - rad <= 0]
            assert not hit, (w['ref'], '전선 피복 자리에 몸체', hit)


def _pad(q):
    """<name>_pads.json 한 줄: 넷, 패드 중심 x·y, 보드 위 가로·세로(KiCad mm). 조립 가이드 그림·이웃 패드가 이 자리를 쓴다."""
    x0, y0, x1, y1 = _box(q)
    x, y = xy(q.GetPosition())
    return {'net': q.GetNetname(), 'x': round(x, 4), 'y': round(y, 4), 'w': round(x1 - x0, 4), 'h': round(y1 - y0, 4)}


def router_pads(b):
    out = []
    for fp in b.GetFootprints():
        for q in fp.Pads():
            L = q.GetPrincipalLayer()
            s = q.GetSize(L)
            x, y = xy(q.GetPosition())
            out.append({'net': q.GetNetname(), 'x': x, 'y': y, 'w': P.ToMM(s.x), 'h': P.ToMM(s.y),
                        'rot': q.GetOrientationDegrees(),
                        'layers': [k for k, l in LAYER.items() if q.IsOnLayer(l)]})
    return out


_SECTION = {'DRC violations': 'violations', 'unconnected pads': 'unconnected_items', 'Footprint errors': 'footprint'}


def _parse_drc(text):
    """pcbnew DRC 글 보고서 → {'violations', 'unconnected_items', 'footprint'}(항목마다 type·description·severity·items).
    세 칸의 머리줄('** Found N … **')이 모두 있고 칸마다 읽은 항목 수가 N과 같아야 한다. 형식이 바뀌면 깨끗하다고 읽지 않고 멈춘다."""
    out, want, sec, cur = {k: [] for k in _SECTION.values()}, {}, None, None
    for line in text.splitlines():
        m = re.match(r'\*\* Found (\d+) (.+?) \*\*$', line)
        if m:
            sec = _SECTION[m.group(2)]
            want[sec] = int(m.group(1))
            continue
        m = re.match(r'\[(\w+)\]: (.*)', line)
        if m and sec:
            cur = {'type': m.group(1), 'description': m.group(2), 'severity': '', 'items': []}
            out[sec].append(cur)
            continue
        m = re.match(r'\s+@\(([-\d.]+) mm, ([-\d.]+) mm\): (.*)', line)
        if m and cur:
            cur['items'].append({'description': m.group(3), 'pos': {'x': float(m.group(1)), 'y': float(m.group(2))}})
        elif cur and line.startswith('    ') and not cur['severity']:
            cur['severity'] = line.rsplit('; ', 1)[-1].strip()
    got = {k: len(v) for k, v in out.items()}
    if want != got:
        raise ValueError('DRC 보고서 형식이 다름(머리줄의 N, 읽은 항목 수): %s, %s' % (want, got))
    return out


def drc(pcb, s, path):
    """저장한 보드를 pcbnew DRC로 검사해 drc.json을 쓴다(kicad-cli pcb drc는 샌드박스에서 표식이 하나라도 있으면 죽는다).
    프로젝트 없이 읽으므로 규칙은 다시 넣고, 프로젝트가 있어야 도는 발자국 라이브러리 비교(lib_footprint_issues·
    lib_footprint_mismatch, KiCad 기본 경고)는 돌지 않는다. 보드 항목이 없는 unresolved_variable(프로그램 객체가 없어 도면 틀
    변수를 못 푸는 것, 빈 판에서도 나옴)만 이 실행 환경의 것이라 harness_baseline으로 따로 둔다. violations = 오류, 경고는 종류별 개수."""
    P.GetSettingsManager()
    b = P.PCB_IO_MGR.Load(P.PCB_IO_MGR.KICAD_SEXP, str(pcb))     # 프로젝트 없이 읽음
    rules(b, s['rules'], s['net_class_wide'])
    with tempfile.TemporaryDirectory() as tmp:
        rpt = Path(tmp) / 'drc.rpt'
        P.WriteDRCReport(b, str(rpt), P.EDA_UNITS_MM, True)
        r = _parse_drc(rpt.read_text(encoding='utf-8'))
    base = [v for v in r['violations'] + r['footprint'] if v['type'] == 'unresolved_variable' and not v['items']]
    found = [v for v in r['violations'] + r['footprint'] if v not in base]
    d = {'source': 'pcbnew WriteDRCReport (KiCad %s), 저장한 %s' % (P.Version(), Path(pcb).name),
         'violations': [v for v in found if v['severity'] != 'warning'],
         'unconnected_items': r['unconnected_items'],
         'warnings': dict(sorted(Counter(v['type'] for v in found if v['severity'] == 'warning').items())),
         'harness_baseline': base}
    Path(path).write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return d


def build(spec_path, out, fpdir):
    P.KIID.SeedGenerator(1)                      # 다시 만들어도 같은 파일
    s = json.loads(Path(spec_path).read_text(encoding='utf-8'))
    check_spec(s)
    out = Path(out)
    b = P.BOARD()
    rules(b, s['rules'], s['net_class_wide'])
    names = sorted({n for p in s['parts'] for n in ([c['net'] for c in p['custom'] if c['net']] if p['custom'] else p['pads'].values())}
                   | {w['net'] for w in s['wires']})
    net = {}
    for n in names:
        net[n] = P.NETINFO_ITEM(b, n)
        b.Add(net[n])
    ol = s['outline']
    for a, c in zip(ol, ol[1:] + ol[:1]):
        e = P.PCB_SHAPE(b, P.SHAPE_T_SEGMENT)
        e.SetLayer(P.Edge_Cuts)
        e.SetWidth(mm(0.1))
        e.SetStart(V(*a))
        e.SetEnd(V(*c))
        b.Add(e)
    placed = [place(b, p, fpdir, net, s.get('silk_w')) for p in s['parts']]
    fps = [fp for fp, _ in placed]
    for p, fp in zip(s['parts'], fps):           # 고정 자리(외부 전선 패드는 늘 그 자리)
        if p['ref'] in s['fixed']:
            for q in fp.Pads():
                assert math.dist(xy(q.GetPosition()), p['targets'][q.GetNumber()]) < 0.01, (p['ref'], q.GetNumber())
    check_faces(s, fps)
    wl = [wire(b, w, net) for w in s['wires']]
    wfps = [t.GetParentFootprint() for t in wl]  # labels가 숨긴 전선 이름은 발자국에서 빠진다
    check_hand_solder(s, b, fps)
    copper = [k for k in s['keepouts'] if k['kind'] == 'copper']
    for k in copper:
        keepout(b, k)
    route_only = [k for k in s['keepouts'] if k['kind'] == 'route']

    yard = lambda fp, sd: _mm(fp.GetCourtyard(P.F_CrtYd if sd == 'F' else P.B_CrtYd).BBox())
    xs, ys = [v[0] for v in ol], [v[1] for v in ol]
    gaps = [{'layer': p['side'], 'rect': chip_gap(fp)} for p, fp in zip(s['parts'], fps) if p['lib'] in SMD2]
    gaps += [{'layer': p['side'], 'rect': list(yard(fp, p['side'])), 'via': True}       # 눕힌 몸체(Q1) 밑에는 비아 없음
             for p, fp in zip(s['parts'], fps) if p['flat_body']]
    for x in s.get('apart', []):                 # 넷 무리 a·b: 한쪽 드러난 패드(놓인 자리 상자 + gap, 제 면들)에 다른 쪽 배선·비아 없음
        for one, other in ((x['a'], x['b']), (x['b'], x['a'])):
            gaps += [{'layer': sd, 'rect': [v + d for v, d in zip(_box(q), (-x['gap'], -x['gap'], x['gap'], x['gap']))], 'nets': other}
                     for f in b.GetFootprints() for q in f.Pads() if q.GetNetname() in one
                     for sd, L in LAYER.items() if q.IsOnLayer(L)]
    if s.get('via_off_silk'):                    # 비아가 발자국 실크 선을 뚫지 않게(업체가 구멍 둘레 실크를 깎아 선이 끊김)
        gaps += [{'layer': sd, 'rect': list(r), 'via': True} for f in b.GetFootprints() for g in f.GraphicalItems()
                 if g.GetClass() == 'PCB_SHAPE' for sd, L in SILK.items() if g.GetLayer() == L for r in _lines(g)]
    cen = lambda fp: _mean([xy(q.GetPosition()) for q in fp.Pads()])

    def legend():
        """명세 실크 선과 실크 글(labels: 패드·실크·마당·외형만 보고 배선은 안 봄). 판 글(명세 texts 차례)을 돌려준다."""
        for x in s.get('silk', []):              # 명세 실크 선(예: 맨선 멈춤 표시)
            g = P.PCB_SHAPE(b, P.SHAPE_T_SEGMENT)
            g.SetLayer(SILK[x['side']])
            g.SetWidth(mm(x['width']))
            g.SetStart(V(*x['pts'][0]))
            g.SetEnd(V(*x['pts'][1]))
            b.Add(g)
        bt = [text(b, t['text'], t['side']) for t in s['texts']]
        hidden = labels(b, [(t, w['side'], (w['x'], w['y']), _box(t.GetParentFootprint().Pads()[0]), 'wire')
                            for t, w in zip(wl, s['wires'])] +
                        [(t, p['side'], cen(fp), yard(fp, p['side']), 'part')
                         for (fp, t), p in sorted(zip(placed, s['parts']), key=lambda v: not v[1]['nc'])] +
                        [(g, t['side'], (t['x'], t['y']), None, None) for g, t in zip(bt, s['texts'])], ol)
        if hidden:
            print('실크 글 숨김(자리 없음·패드 위):', ' · '.join(hidden))
        return bt
    pre = any(t.get('keepout') for t in s['texts'])     # 판 글 밑 배선·비아 금지(명세 texts keepout): 글 자리를 배선 전에 잡는다
    if pre:
        gaps += [{'layer': t['side'], 'rect': list(_box(g))} for g, t in zip(legend(), s['texts']) if t.get('keepout')]
    r = _route.route({'bounds': [min(xs), min(ys), max(xs), max(ys)], 'outline': ol, 'pads': router_pads(b),
                      'keepouts': [{n: k[n] for n in ('layer', 'rect', 'via', 'nets') if n in k} for k in copper + route_only] + gaps,
                      'rules': s['rules']})
    for t in r['tracks']:
        for a, c in zip(t['pts'], t['pts'][1:]):
            g = P.PCB_TRACK(b)
            g.SetStart(V(*a))
            g.SetEnd(V(*c))
            g.SetWidth(mm(t['width']))
            g.SetLayer(LAYER[t['layer']])
            g.SetNet(net[t['net']])
            b.Add(g)
    for v in r['vias']:
        g = P.PCB_VIA(b)
        g.SetViaType(P.VIATYPE_THROUGH)
        g.SetLayerPair(P.F_Cu, P.B_Cu)
        g.SetPosition(V(v['x'], v['y']))
        g.SetWidth(mm(s['rules']['via_d']))
        g.SetDrill(mm(s['rules']['via_drill']))
        g.SetNet(net[v['net']])
        b.Add(g)
    print('배선 %d, 비아 %d' % (sum(len(t['pts']) - 1 for t in r['tracks']), len(r['vias'])))
    if not pre:
        legend()
    if s.get('fab_apart'):
        fab_apart(b, fps + wfps)
    out.mkdir(parents=True, exist_ok=True)
    name = s['name']
    P.SaveBoard(str(out / (name + '.kicad_pcb')), b)
    if r['unrouted']:                            # 보드는 살펴보게 저장하되 실패로 끝낸다
        print('못 이은 넷:', ' '.join(r['unrouted']))
        return 1
    pads = {f.GetReference() + '.' + q.GetNumber(): _pad(q) for f in b.GetFootprints() for q in f.Pads()}
    (out / (name + '_pads.json')).write_text(json.dumps(pads, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    with open(out / (name + '_parts.csv'), 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f, lineterminator='\n')      # 저장소는 LF로 둔다(.gitattributes eol=lf)
        cw.writerow(['부품', '값', '발자국', '면', 'x', 'y', '회전'])
        faces = s.get('faces', {'F': '윗면', 'B': '아랫면'})     # 면 이름(명세 faces, 없으면 A2의 윗면·아랫면)
        for p, fp in zip(s['parts'], fps):       # 자리 = 패드 가운데, 직접 만든 패드 부품은 몸체 가운데(뺀 다리에 쏠리지 않게)
            fb = p['flat_body']
            x, y = ((fb[0] + fb[2]) / 2, (fb[1] + fb[3]) / 2) if p['custom'] else cen(fp)
            cw.writerow([p['ref'] + (' (NC)' if p['nc'] else ''), p['value'], p['fp'], faces[p['side']],
                         '%.2f' % x, '%.2f' % y, '%g' % (fp.GetOrientationDegrees() % 360)])
    d = drc(out / (name + '.kicad_pcb'), s, out / 'drc.json')
    print('DRC 오류 %d, 미연결 %d, 경고 %s' % (len(d['violations']), len(d['unconnected_items']), d['warnings']))
    return 0


if __name__ == '__main__':
    sys.exit(build(*sys.argv[1:4]))
