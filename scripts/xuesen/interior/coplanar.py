"""Faces that would flicker: two that look the same way, less than 5 mm apart, over one another. Closer than that the 14-bit
positions of floor.glb and the depth buffer cannot tell them apart from across the tower.

blender -b -P scene.py -- [tall] check && python coplanar.py [tall]      # Writes and reads ignore/xuesen-interior/bake/triangles.npz"""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from shapely import STRtree
from shapely.geometry import Polygon

NEAR, SMALL = .005, 4e-4
LEVELS = dict(main={2, 3}, front8={2, 3}, upper={3}, void2={2}, ground={1}, terrace2={2}, terrace3={3}, a8={1, 2, 3})
UNLIT = {'cap', 'glow'}                                    # One flat colour each, so alike faces cannot flicker

data = np.load(Path(__file__).resolve().parents[3] / f"ignore/xuesen-interior/bake/{'tall-' if 'tall' in sys.argv else ''}triangles.npz")
T, finish, colour, group = data['T'].astype(float), data['finish'], data['colour'], data['group']
N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
area = np.linalg.norm(N, axis=1) / 2
keep = (area > SMALL) & (finish != 'glass')
T, finish, colour, group, N = T[keep], finish[keep], colour[keep], group[keep], N[keep] / (2 * area[keep, None])

ways, found = defaultdict(list), {}
for i, k in enumerate(map(tuple, np.round(N * 60).astype(int))):
    ways[k].append(i)
for ids in ways.values():
    ids = np.array(ids)
    n = N[ids].mean(0)
    n /= np.linalg.norm(n)
    u = np.cross(n, [0, 0, 1] if abs(n[2]) < .9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    v, depth = np.cross(n, u), T[ids].mean(1) @ n
    flat = [Polygon(np.c_[T[i] @ u, T[i] @ v]) for i in ids]
    for x, y in zip(*STRtree(flat).query(flat, predicate='intersects')):
        i, j = ids[x], ids[y]
        if x >= y or abs(depth[x] - depth[y]) > NEAR or N[i] @ N[j] < .99995 or not LEVELS[group[i]] & LEVELS[group[j]]:
            continue
        if finish[i] == finish[j] and finish[i] in UNLIT and np.abs(colour[i] - colour[j]).max() < .03:
            continue
        both = flat[x].intersection(flat[y])
        if both.area > SMALL:
            c, name = both.centroid, lambda k: f'{group[k]}/{finish[k]} {colour[k].round(2).tolist()}'
            row = found.setdefault(tuple(sorted((name(i), name(j)))), [0, []])
            row[0] += both.area
            row[1].append((round(both.area, 4), (u * c.x + v * c.y + n * depth[x]).round(2).tolist(), round(abs(depth[x] - depth[y]) * 1000, 1)))
print('faces in one plane:', round(sum(a for a, _ in found.values()), 3), 'm2')
for names, (a, spots) in sorted(found.items(), key=lambda r: -r[1][0]):
    if a > .003:
        print(f'{a:7.3f} m2', *names, '| m2, place, mm apart:', *sorted(spots, reverse=True)[:3])
