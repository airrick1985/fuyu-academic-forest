"""Places where a wall of the open storey can be looked into: neither this model nor the exterior model has a face there.

python holes.py : reads shell.json, interior-boxes.js and xuesen.glb. Goes along every wall centimetre by centimetre, on the
storeys that differ, with the walls cut and at full height, and lists the gaps. Run it after shell.py.
"""
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from shapely import Polygon, contains_xy, prepare, unary_union
from shapely.geometry.polygon import orient

import exterior

root = Path(__file__).resolve().parents[3]
S = json.loads((root / 'ignore/xuesen-interior/shell.json').read_text())
text = (root / 'assets/models/interior-boxes.js').read_text()
boxes = {n: json.loads(re.sub(r',\s*\]', ']', body)) for n, body in re.findall(r'export const (\w+) = (\[\n.*?\n\]);', text, re.S)}
SHOWN = {1: ('a8', 'ground'), 2: ('a8', 'front8', 'main', 'void2'), 3: ('a8', 'front8', 'main', 'upper')}
STANDING = {'Ivory ceramic', 'Lobby marble', 'Champagne bronze'}            # `standing` in interior.js
STEP, LIFT, CUT, OVER, REACH = .01, .06, S['cut'], .647, .3
LEAST = .025                                               # The exterior's walls stand 2 cm back, which reads as a gap at every corner
HEIGHTS = {False: (.1, .4, .8, 1.2, 1.6), True: (.1, .4, .8, 1.2, 1.6, 2., 2.3, 2.36, 2.6, 2.95)}

levels = json.loads(re.search(r'const levels = (\[.*?\]);', (root / 'assets/models/units.js').read_text())[1])
LEVEL = {f: levels[f - 1] - 1 for f in (1, 2, 3, 8, 14)}
poly = lambda rs: unary_union([Polygon(r['outer'], r['holes']).buffer(0) for r in rs])

# ---- What interior.js takes out of the exterior model, on the same grid
half, cells = 16.5, 1024
grid = {}
def paint(name, rows):
    m = grid.setdefault(name, np.zeros((cells, cells), bool))
    at = lambda v: (v + half) / (2 * half) * cells - .5
    for x0, x1, y0, y1 in rows:
        m[max(0, int(np.ceil(at(y0)))):int(np.floor(at(y1))) + 1, max(0, int(np.ceil(at(x0)))):int(np.floor(at(x1))) + 1] = True


for name in ('indoors', 'indoors1', 'indoors2', 'over', 'bays'):
    paint(name, boxes[name])
for low in (1, 2, 3):
    paint(f'hole{low}', [g[4:8] for g in boxes['glazed'] if g[8] == low and not g[9]])
    paint(f'door{low}', [g[4:8] for g in boxes['glazed'] if g[8] == low and g[9]])


def gone(q, floor, up):
    """Whether the exterior model is left out at the spots q (n, 2), `up` over its own floor."""
    i, j = (np.clip(np.floor((q[:, k] + half) / (2 * half) * cells).astype(int), 0, cells - 1) for k in (0, 1))
    on = lambda n: grid[n][j, i]
    out = on('bays') if floor > 1 else np.zeros(len(q), bool)
    if up > LIFT:                                           # Down to 1.7 m under the cut
        out = out | on('indoors') | (on(f'indoors{floor}') if floor < 3 else False)
    if up > 1.28:
        out = out | on('over')
    for low in (1, 2, 3):
        if floor >= low:
            out = out | (on(f'hole{low}') & (.85 < up < 2.39)) | (on(f'door{low}') & (.1 < up < 2.39))
    return out


C = exterior.Cladding()
T, M, N, _ = C.all
lo, hi, stands = T.min(1), T.max(1), np.array([n in STANDING for n in C.names])[M]
KEPT = {}


def slab(floor, z, tall):
    """The faces of the exterior model that cross the height z of a storey. Looked up once for all walls."""
    if (floor, z, tall) not in KEPT:
        up = z + LIFT
        h = LEVEL[floor] + up
        KEPT[floor, z, tall] = np.flatnonzero((lo[:, 2] <= h) & (hi[:, 2] >= h) & (stands | (up < CUT + LIFT - .012 + (OVER if tall else 0))))
    return KEPT[floor, z, tall]


def covered(a, b, n, s, floor, z, tall):
    """Which spots, at the distances s along a -> b, have a face of the exterior model in front of or just behind them."""
    up = z + LIFT
    d = (b - a) / np.linalg.norm(b - a)
    q = np.array([*a, LEVEL[floor] + up])
    ends = np.array([a, b])
    k = slab(floor, z, tall)
    near = k[(N[k][:, :2] @ n > .7) & (lo[k][:, :2] <= ends.max(0) + REACH).all(1) & (hi[k][:, :2] >= ends.min(0) - REACH).all(1)]
    out = np.zeros(len(s), bool)
    P = a + s[:, None] * d
    for i in near:
        u, v, w = T[i]
        den = N[i, :2] @ n
        t = ((u[:2] - P) @ N[i, :2] + (u[2] - q[2]) * N[i, 2]) / den
        X = np.column_stack((P + t[:, None] * n, np.full(len(s), q[2])))
        e0, e1, x = w - u, v - u, X - u
        d00, d01, d11, d20, d21 = e0 @ e0, e0 @ e1, e1 @ e1, x @ e0, x @ e1
        k = d00 * d11 - d01 * d01
        g, h = (d11 * d20 - d01 * d21) / k, (d00 * d21 - d01 * d20) / k
        hit = (g > -1e-5) & (h > -1e-5) & (g + h < 1 + 1e-5) & (t > -.1) & (t < REACH)
        if hit.any():
            out |= hit & ~gone(X[:, :2], floor, up)
    return out


def scan(floor, tall):
    groups = SHOWN[min(floor, 3)]
    walls = unary_union([poly(S['caps'][g]) for g in groups]).buffer(.0015, join_style=2).buffer(-.0015, join_style=2)
    lids = unary_union([poly(S['lids'][g]) for g in groups if g in S['lids']]).buffer(.03)
    prepare(lids)
    faces = [(np.array(f['a']), np.array(f['b']), f.get('z0', 0), f.get('z', 9)) for f in S['faces'] + (S['tall']['faces'] if tall else [])
             if f['group'] in groups and f['f'] != 'cap']
    A, B = np.array([f[0] for f in faces]), np.array([f[1] for f in faces])
    Z = np.array([f[2:] for f in faces])
    found = []
    for pg in getattr(walls, 'geoms', [walls]):
        pg = orient(pg)
        for r in (pg.exterior, *pg.interiors):
            c = np.array(r.coords)
            for a, b in zip(c, c[1:]):
                L = np.linalg.norm(b - a)
                if L < STEP:
                    continue
                d = (b - a) / L
                n = np.array([d[1], -d[0]])
                s = np.arange(STEP / 2, L, STEP)
                P = a + s[:, None] * d
                skip = contains_xy(lids, *(P + n * .035).T)     # Shafts, under a lid
                mine = np.flatnonzero((abs((A - a) @ n) < .02) & (abs((B - a) @ n) < .02) & ((B - A) @ d > 0))
                for z in HEIGHTS[tall]:
                    ok = skip.copy()
                    for f in mine:
                        if Z[f, 0] <= z <= Z[f, 1]:
                            ok |= (s >= (A[f] - a) @ d - .003) & (s <= (B[f] - a) @ d + .003)
                    if not ok.all():
                        ok |= covered(a, b, n, s, floor, z, tall)
                    bare = np.flatnonzero(~ok)
                    for run in np.split(bare, np.flatnonzero(np.diff(bare) > 1) + 1):
                        if len(run) * STEP > LEAST:
                            found.append((tuple(n.round(2)), z, P[run[0]], P[run[-1]]))
    spots = {}
    for h in found:                                         # The same gap at several heights is one
        spots.setdefault((h[0], tuple(np.round([*h[2], *h[3]], 2))), []).append(h[1])
    lines = [f"{floor}F {'full height' if tall else 'cut'} - {len(spots)} gaps"]
    for (n, k), zs in sorted(spots.items(), key=lambda q: -np.hypot(q[0][1][2] - q[0][1][0], q[0][1][3] - q[0][1][1])):
        lines.append('   (%.2f, %.2f) to (%.2f, %.2f)' % k + f' facing {tuple(map(float, n))} %.0f cm, at {zs}' % (100 * (np.hypot(k[2] - k[0], k[3] - k[1]) + STEP)))
    return lines


if __name__ == '__main__':
    with ProcessPoolExecutor(5) as pool:
        jobs = [pool.submit(scan, floor, tall) for floor in LEVEL for tall in (False, True)]
        gaps = [job.result() for job in jobs]
    print('\n'.join(line for g in gaps for line in g))
    sys.exit(any(len(g) > 1 for g in gaps))
