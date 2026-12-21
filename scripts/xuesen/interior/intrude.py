"""What the exterior model has standing on the terraces of 2F and 3F.

On those floors a service balcony runs on into the terrace beside it, so the
parapet that guards the open shaft on the floors above must not show once the
floor is cut open. Prints every group of exterior faces in each terrace between
the floor and the cut, next to the same place on a standard floor. Choose from
it the boxes for `terraces` in assets/models/interior.js. Run again after the
exterior model changes.
"""
import json
import math
import struct
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
root = here.parents[2]
B = math.radians(122.68)
LEVEL = [1, 5.2, 8.4, 11.6, 14.8, 18, 21.2, 24.4, 27.6, 30.8, 34, 37.3, 40.6, 43.9, 47.2]
KIND = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}


def load(path):
    """Triangles of every primitive in plan metres: x south-east, y north-east, z up."""
    b = path.read_bytes()
    n = struct.unpack('<I', b[12:16])[0]
    j, data = json.loads(b[20:20 + n]), b[28 + n:]

    def acc(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        w = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
        t = np.dtype(KIND[a['componentType']])
        at = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        step = v.get('byteStride') or t.itemsize * w
        raw = np.frombuffer(data, np.uint8, count=step * (a['count'] - 1) + t.itemsize * w, offset=at)
        return np.lib.stride_tricks.as_strided(raw, (a['count'], t.itemsize * w), (step, 1)).copy().view(t).reshape(-1, w)
    for node in j['nodes']:
        if 'mesh' not in node:
            continue
        assert not {'matrix', 'rotation', 'scale'} & set(node), node
        move = np.array(node.get('translation', [0, 0, 0]))
        for p in j['meshes'][node['mesh']]['primitives']:
            assert 'extensions' not in p, 'compressed primitives are not read'
            v = acc(p['attributes']['POSITION']).astype(float) + move
            f = acc(p['indices']).reshape(-1, 3).astype(int)
            x, y, z = v[:, 0], -v[:, 2], v[:, 1]
            t = np.stack([x * math.sin(B) + y * math.cos(B), -x * math.cos(B) + y * math.sin(B), z], 1)
            yield j['materials'][p['material']]['name'], node.get('name'), t[f]


def standing(jobs, rect, z, margin=.25, low=.12, high=1.7):
    x0, y0, x1, y1 = rect
    rows = {}
    for mat, _, tri in jobs:
        lo, hi = tri.min(1), tri.max(1)
        near = (hi[:, 0] > x0 - margin) & (lo[:, 0] < x1 + margin) & (hi[:, 1] > y0 - margin) & (lo[:, 1] < y1 + margin) & (hi[:, 2] > z + low) & (lo[:, 2] < z + high)
        for i in np.flatnonzero(near):
            key = (mat, *(round(v, 1) for v in (lo[i][0], hi[i][0], lo[i][1], hi[i][1])))
            r = rows.setdefault(key, [9, -9, 0])
            r[0], r[1], r[2] = min(r[0], lo[i][2] - z), max(r[1], hi[i][2] - z), r[2] + 1
    return rows


if __name__ == '__main__':
    shell = json.loads((root / 'ignore/xuesen-interior/shell.json').read_text())
    jobs = list(load(root / 'assets/models/xuesen.glb'))
    for t in shell['terraces']:
        points = np.array([q for p in t['polys'] for q in p['outer']])
        (x0, y0), (x1, y1) = points.min(0), points.max(0)
        here_, usual = (standing(jobs, (x0, y0, x1, y1), LEVEL[f - 1]) for f in (t['floor'], 6))
        print(f"{t['unit']} {t['floor']}F  x {x0:.2f}..{x1:.2f}  y {y0:.2f}..{y1:.2f}")
        for k, r in sorted(here_.items(), key=lambda kv: kv[0][1:]):
            same = '  also on 6F' if k in usual else ''
            print(f'    {k[0][:24]:24s} x {k[1]:6.1f}..{k[2]:6.1f}  y {k[3]:6.1f}..{k[4]:6.1f}  {r[0]:5.2f}..{r[1]:5.2f} m up  {r[2]} faces{same}')
