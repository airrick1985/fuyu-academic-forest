"""The finish the exterior model has beside a wall of the cut storey.

Walls that face a balcony, a terrace or the street stand 12 mm in front of the same wall of assets/models/xuesen.glb,
and hide it. `Cladding` reads that model and names, for a spot on such a wall, the material of the exterior face that
looks the same way closest to it, so the two agree. Plan metres, Z from the finished floor of 1F.
"""
import json
import struct
from collections import Counter
from math import cos, radians, sin
from pathlib import Path

import numpy as np

GLB = Path(__file__).resolve().parents[3] / 'assets/models/xuesen.glb'
BEARING = 122.68
# Exterior material -> part of scene.py. Tile is the wall of the tower and of the podium, so it also stands in where
# the exterior has nothing within reach.
PART = {
    'Graphite tile': 'facade', 'Fluted spandrel': 'facade', 'Graphite flute': 'facade', 'Ivory ceramic': 'facade_ivory', 'Honed stone': 'facade_stone',
    'Lobby marble': 'facade_marble', 'Reveals': 'facade_dark', 'Champagne bronze': 'facade_bronze', 'Rose gold entrance': 'facade_bronze',
}
DEFAULT = 'facade'
PANES = ('Insulated glass', 'Interior glass')               # Behind them the exterior has a black board, and the wall
HEIGHTS = (.3, .75, 1.2)                                    # Above the floor, under the cut


class Cladding:
    def __init__(self, path=GLB):
        raw = Path(path).read_bytes()
        n = struct.unpack('<I', raw[12:16])[0]
        doc, blob = json.loads(raw[20:20 + n]), raw[20 + n + 8:]

        def read(i):
            a = doc['accessors'][i]
            v = doc['bufferViews'][a['bufferView']]
            kind = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}[a['componentType']]
            k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
            return np.frombuffer(blob, kind, a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k)

        c, s = cos(radians(BEARING)), sin(radians(BEARING))
        tris, owner, tones, self.names, glass = [], [], [], [], []
        for m in doc['meshes']:
            for p in m['primitives']:
                name = doc['materials'][p['material']]['name']
                if name not in PART and name not in PANES:  # Not a wall: lamps, frames, blades, joints, the garden
                    continue
                at = read(p['attributes']['POSITION']).astype('f8')
                plan = np.column_stack((s * at[:, 0] - c * at[:, 2], -c * at[:, 0] - s * at[:, 2], at[:, 1] - 1))   # mesh.py, undone
                index = read(p['indices']).ravel().astype(int)
                t = plan[index].reshape(-1, 3, 3)
                if name in PANES:
                    glass.append(t)
                    continue
                tris.append(t)
                tones.append(read(p['attributes']['COLOR_0'])[index, 0].reshape(-1, 3).mean(1) / 255 if 'COLOR_0' in p['attributes'] else np.ones(len(t)))
                owner += [len(self.names)] * len(t)
                self.names.append(name)
        T, M, C = np.concatenate(tris), np.array(owner), np.concatenate(tones)
        N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        size = np.linalg.norm(N, axis=1)
        keep = size > 1e-9
        T, M, C, N = T[keep], M[keep], C[keep], N[keep] / size[keep, None]
        keep = np.abs(N[:, 2]) < .3                         # Upright faces
        self.all = T[keep], M[keep], N[keep], C[keep]
        self.level, self.glass = None, np.concatenate(glass)

    def panes(self, a, b, n, level):
        """The panes of the window from a to b in a wall that faces n: (from, to, bottom, top) along it and over `level`, and how
        far in front of the line a-b they are."""
        a, b, n = (np.array(v, float) for v in (a, b, n))
        long = np.linalg.norm(b - a)
        d, P = (b - a) / long, self.glass
        at = np.stack(((P[..., :2] - a) @ d, P[..., 2] - level, (P[..., :2] - a) @ n), -1)
        mid = at.mean(1)
        on = (np.ptp(at[..., 2], 1) < .01) & (abs(mid[:, 2]) < .3) & (mid[:, 0] > 0) & (mid[:, 0] < long) & (mid[:, 1] > 0) & (mid[:, 1] < 3)
        boxes = {(*t[:, 0].min(keepdims=True).round(3), t[:, 0].max().round(3), t[:, 1].min().round(3), t[:, 1].max().round(3)) for t in at[on]}   # Both halves of a pane give one
        assert boxes, (a, b, 'no window in the exterior model')
        return sorted(tuple(map(float, q)) for q in boxes), round(float(mid[on, 2].mean()), 3)

    def storey(self, level):
        """Keep the faces that reach into the storey whose floor is at `level`. The rest only slow the search."""
        if level == self.level:
            return
        T, M, N, C = self.all
        keep = (T[:, :, 2].min(1) <= level + HEIGHTS[-1]) & (T[:, :, 2].max(1) >= level + HEIGHTS[0])
        self.T, self.M, self.N, self.C = T[keep], M[keep], N[keep], C[keep]
        self.lo, self.hi = self.T.min(1), self.T.max(1)
        self.level = level

    def hits(self, p, n, z, reach, tone=False):
        """(distance along n, material) of the faces that look along n and cross the line through p within reach. With `tone`,
        the shading of each in place of its material."""
        q, d = np.array([*p, z], float), np.array([*n, 0.])
        near = np.flatnonzero((self.N @ d > .7) & (self.lo[:, 2] <= z) & (self.hi[:, 2] >= z)
                              & ((self.lo[:, :2] <= q[:2] + reach).all(1)) & ((self.hi[:, :2] >= q[:2] - reach).all(1)))
        out = []
        for i in near:
            a, b, c = self.T[i]
            t = ((a - q) @ self.N[i]) / (d @ self.N[i])
            if abs(t) > reach:
                continue
            v0, v1, v2 = c - a, b - a, q + d * t - a
            d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
            den = d00 * d11 - d01 * d01
            u, v = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                out.append((t, float(self.C[i]) if tone else self.names[self.M[i]]))
        return out

    def at(self, p, n, level, reach=.3):
        """Material beside the spot p of a wall that faces n, on the storey whose floor is at `level`. None: nothing there."""
        self.storey(level)
        votes = Counter()
        for z in HEIGHTS:
            found = self.hits(p, n, level + z, reach)
            if found:
                # The closest face, or the one just in front of it: the piers have a dark core 3.5 cm inside their tile.
                close = min(abs(t) for t, _ in found) + .06
                votes[max(h for h in found if abs(h[0]) <= close)[1]] += 1
        return votes.most_common(1)[0][0] if votes else None

    def tone(self, a, b, level, default=.6):
        """How dark the exterior model shades the wall beside the face a -> b, 1 for not at all."""
        self.storey(level)
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        found = [min(h, key=lambda h: abs(h[0]))[1] for t in (.2, .5, .8) for z in HEIGHTS
                 if (h := self.hits(a + (b - a) * t, np.array([d[1], -d[0]]), level + z, .3, True))]
        return round(float(np.median(found)), 3) if found else default

    def split(self, a, b, level, step=.05):
        """Runs of one finish along the face a -> b, seen from its right-hand side, as (a, b, part, exterior material).
        A spot with nothing beside it takes the finish within 30 cm of it on the face, else is tile."""
        a, b = np.array(a, float), np.array(b, float)
        length = float(np.linalg.norm(b - a))
        d = (b - a) / length
        n = np.array([d[1], -d[0]])
        m = max(1, round(length / step))
        names = [self.at(a + d * (i + .5) / m * length, n, level) for i in range(m)]
        if not any(names):
            names = [self.at(a + d * (i + .5) / m * length, n, level, .8) for i in range(m)]
        known = [i for i, name in enumerate(names) if name]
        # Not from more than 30 cm off: a corner pier says nothing about the rest of a long wall.
        near = [min(known, key=lambda k: abs(k - i)) if known else None for i in range(m)]
        names = [None if k is None or abs(k - i) * length / m > .3 else names[k] for i, k in enumerate(near)]
        runs = []
        for i, name in enumerate(names):
            if runs and runs[-1][2] == name:
                runs[-1][1] = i + 1
            else:
                runs.append([i, i + 1, name])
        return [((a + d * i / m * length).round(4).tolist(), (a + d * j / m * length).round(4).tolist(), PART.get(name, DEFAULT), name)
                for i, j, name in runs]
