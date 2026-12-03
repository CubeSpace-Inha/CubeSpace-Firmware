"""STL 읽기·쓰기, 부품 나누기, 닫힘 검사, 3MF 쓰기. numpy만 쓴다(trimesh 없이)."""
import re
import struct
import zipfile

import numpy as np


def load(path):
    """삼각형 배열 (n, 3, 3)을 돌려준다. 이진·ASCII STL 모두."""
    b = open(path, 'rb').read()
    if b[:5] == b'solid' and b'facet' in b[:400]:   # ASCII
        v = re.findall(rb'vertex\s+(\S+)\s+(\S+)\s+(\S+)', b)
        return np.array(v, dtype=float).reshape(-1, 3, 3)
    n = struct.unpack('<I', b[80:84])[0]
    a = np.frombuffer(b[84:84 + n * 50], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]))
    return a['v'].astype(float)


def save(path, tris):
    """ASCII STL, 좌표 소수 9자리. 이진 STL(float32)로 쓰면 Manifold가 남긴 아주 가까운 정점들이
    하나로 뭉개져 닫힌 메시가 꼬인다(Codex 검토 11/10). 파일은 커지지만 모양이 그대로 간다."""
    tris = np.asarray(tris, dtype=float)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    out = ['solid cube_space']
    for nn, t in zip(n, tris):
        out.append(f'facet normal {nn[0]:.6f} {nn[1]:.6f} {nn[2]:.6f}\nouter loop')
        out += [f'vertex {x:.9f} {y:.9f} {z:.9f}' for x, y, z in t]
        out.append('endloop\nendfacet')
    out.append('endsolid cube_space\n')
    with open(path, 'w') as f:
        f.write('\n'.join(out))


def index(tris, nd=None):
    """(정점 배열, 삼각형 정점 번호). 좌표가 똑같은 정점을 하나로 합친다.
    반올림하지 않는다: Manifold가 남긴 아주 가까운(1e-6 안) 서로 다른 정점이 반올림으로 합쳐지면
    멀쩡한 메시도 꼬여 보이고, 부품을 옮긴 뒤에는 합쳐지는 정점이 달라진다. nd는 시험용."""
    pts = tris.reshape(-1, 3) if nd is None else np.round(tris.reshape(-1, 3), nd)
    verts, inv = np.unique(pts, axis=0, return_inverse=True)
    return verts, inv.reshape(-1, 3)


def components(tris):
    """정점을 공유하는 삼각형끼리 묶어 부품 목록을 돌려준다(최소 x, y 순)."""
    verts, f = index(tris)
    parent = np.arange(len(verts))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in f:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[find(rc)] = ra
    root = np.array([find(i) for i in range(len(verts))])[f[:, 0]]
    parts = [tris[root == r] for r in np.unique(root)]
    parts.sort(key=lambda p: tuple(p.reshape(-1, 3).min(0)[:2]))
    return parts


def bad_edges(tris):
    """닫힌 메시면 모든 모서리가 반대 방향 두 번 쓰인다. 어긋난 모서리 수를 돌려준다."""
    _, f = index(tris)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    fwd = {}
    for a, b in map(tuple, e):
        fwd[(a, b)] = fwd.get((a, b), 0) + 1
    bad = 0
    for (a, b), k in fwd.items():
        if k != 1 or fwd.get((b, a), 0) != 1:
            bad += 1
    return bad


def volume(tris):
    return float(np.einsum('ij,ij->i', tris[:, 0], np.cross(tris[:, 1], tris[:, 2])).sum() / 6)


def bbox(tris):
    p = tris.reshape(-1, 3)
    return p.min(0), p.max(0)


def write_3mf(path, objects):
    """objects: [(이름, 삼각형 배열)]. 부품마다 따로 된 객체로, 좌표는 판 좌표 그대로 쓴다."""
    res, items = [], []
    for i, (name, tris) in enumerate(objects, start=1):
        v, f = index(tris)
        vs = ''.join(f'<vertex x="{x:.9f}" y="{y:.9f}" z="{z:.9f}"/>' for x, y, z in v)
        ts = ''.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
        res.append(f'<object id="{i}" name="{name}" type="model"><mesh><vertices>{vs}</vertices>'
                   f'<triangles>{ts}</triangles></mesh></object>')
        items.append(f'<item objectid="{i}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             f'<resources>{"".join(res)}</resources><build>{"".join(items)}</build></model>')
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
              '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ctypes)
        z.writestr('_rels/.rels', rels)
        z.writestr('3D/3dmodel.model', model)


def read_3mf(path):
    """write_3mf로 쓴 파일을 다시 읽는다(시험용). [(이름, 삼각형 배열)]."""
    with zipfile.ZipFile(path) as z:
        x = z.read('3D/3dmodel.model').decode()
    out = []
    for name, body in re.findall(r'<object id="\d+" name="([^"]*)" type="model">(.*?)</object>', x):
        v = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"/>', body), dtype=float)
        f = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"/>', body), dtype=int)
        out.append((name, v[f]))
    return out
