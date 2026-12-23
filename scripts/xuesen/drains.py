"""陰井蓋 over the covered drain (暗溝) that runs round the inside of the boundary.

The drain itself stays out of sight, 30 cm wide on layer 水溝 of the 5/21 plan. The
14 April landscape plan draws the 60 x 60 cm pits as crossed squares and opens the
yew-pine hedge for them, so the positions are read from its vectors. The 5/21 plan
has its pits closer together along the S boundary, 23 in all, without the planting.

Neither sheet details the cover: a galvanised grating in a concrete frame is assumed.
"""

from functools import cache

import grade
import numpy as np
import shapely
from mesh import face, faces, mat
from shapely import Polygon, STRtree, affinity, box

# Centre and turn in degrees. Some stand up to 8 cm further in than drawn, clear of
# the kerb of the fence and of the edge of the lawn. The second is 38 cm
# further E, at the foot of the terrace wall.
pits = [
    (-28.61, -18.79, 0), (-20.36, -18.79, 0), (-1.06, -18.79, 0), (20.52, -18.79, 0),  # S
    (30.62, -18.83, 0),  # on the strip that drains to the road
    (20.52, -11.58, 0), (20.52, -3.55, 0), (30.69, -3.55, 0), (20.51, 2.05, 0), (20.48, 10.61, 0),
    (20.46, 17.41, 0), (10.37, 23.57, 48.9), (5.90, 18.74, 48.8),
    (-12.67, 10.63, 37.4), (-16.30, 6.19, 52.6), (-23.90, 0.56, 29.1), (-28.76, -2.06, 29.6),  # creek
    (-35.88, -9.67, 48.9), (-36.01, -15.15, 0), (-28.68, -15.16, 0),
]  # fmt: skip
SIZE, FRAME, ANGLE = 0.60, 0.055, 0.012
TOP, WELL = 0.018, 0.006  # Above the ground, so that no surface needs a hole.
CONCRETE, STEEL, ROD, DARK = 0.34, 0.36, 0.26, 0.012
# Surfaces a pit can stand in.
GROUND = ("Lawn", "Garden gravel", "Basalt", "Banded granite", "Stone pavers")


def square(pit, half=SIZE / 2):
    x, y, turn = pit
    return affinity.rotate(box(x - half, y - half, x + half, y + half), turn)


# This one lies across the break where the walk starts to fall, so the lawn would
# come up through the middle of its cover. It has a hole instead.
hole = square((20.51, 2.05, 0))
covers = shapely.union_all([square(p) for p in pits])
# The clipped hedge needs more room than the low shrubs.
clear = {True: covers.buffer(0.25), False: covers.buffer(0.15)}
shapely.prepare(list(clear.values()))


@cache
def upward():
    """Upward triangles of the finished ground, with an index over their outlines."""
    found = []
    for name in GROUND:
        for poly in faces.get(name, []):
            p = np.array(poly)[:, :3]
            for tri in ([0, 1, 2], [0, 2, 3])[: len(p) - 2]:
                t = p[tri]
                normal = np.cross(t[1] - t[0], t[2] - t[0])
                if normal[2] > 1e-9 and normal[2] > 0.5 * np.linalg.norm(normal):
                    found.append((t[0], normal))
                    found[-1] += (Polygon(t[:, :2]),)
    return found, STRtree([f[2] for f in found])


def ground(x, y):
    if hole.buffer(0.001).covers(shapely.Point(x, y)):
        return grade.level(x, y) - 0.079  # As the lawn beside the walk is laid.
    found, tree = upward()
    hits = [found[i] for i in tree.query(shapely.Point(x, y).buffer(0.002), predicate="intersects")]
    return max(p[2] - (n[0] * (x - p[0]) + n[1] * (y - p[1])) / n[2] for p, n, _ in hits)


def plane(pit):
    """The cover lies in the slope of the ground: least squares over nine points."""
    x, y, turn = pit
    c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    grid = [(u, v) for u in (-0.27, 0, 0.27) for v in (-0.27, 0, 0.27)]
    z = [ground(x + c * u - s * v, y + s * u + c * v) for u, v in grid]
    fit = np.linalg.lstsq(np.array([(1, u, v) for u, v in grid]), np.array(z), rcond=None)[0]
    return lambda u, v, h: (x + c * u - s * v, y + s * u + c * v, fit @ (1, u, v) + h)


def drains():
    m = mat("Drain covers", "ffffff", 0.55, 0.25)
    for pit in pits:
        at = plane(pit)

        def bar(u0, u1, v0, v1, low, high, light, sides=True):
            top = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            face(m, [at(*q, high) for q in top], light)
            if sides:
                for a, b in zip(top, top[1:] + top[:1]):
                    face(m, [at(*a, low), at(*b, low), at(*b, high), at(*a, high)], light * 0.6)

        def ring(outer, width, low, high, light):
            i = outer - width
            for q in [(-outer, outer, -outer, -i), (-outer, outer, i, outer), (-outer, -i, -i, i), (i, outer, -i, i)]:
                bar(*q, low, high, light)

        half = SIZE / 2
        inner = half - FRAME
        bar(-inner, inner, -inner, inner, 0, WELL, DARK, sides=False)
        ring(half, FRAME, -0.05, TOP, CONCRETE)
        ring(inner - 0.004, ANGLE, WELL, TOP, STEEL)
        reach = inner - 0.004 - ANGLE
        for v in np.linspace(-reach, reach, 5)[1:-1]:
            bar(-reach, reach, v - 0.005, v + 0.005, WELL, TOP - 0.004, ROD, sides=False)
        # Bearing bars at 34 mm centres.
        for u in np.linspace(-reach, reach, 15)[1:-1]:
            bar(u - 0.006, u + 0.006, -reach, reach, WELL, TOP - 0.001, STEEL)


# 截水溝 layer of the 4/14 plan: under the entrance gate, across the walk on both
# sides of the entrance and halfway along the approach.
channels = [
    (21.034, -2.255, 21.194, 0.654),
    (16.554, -4.306, 17.914, -4.146),
    (16.554, 3.945, 17.914, 4.105),
    (32.326, -2.224, 32.486, 0.136),
]


def trench(bounds, level):
    """截水溝: a grated channel with the same bars as the pits, laid from edge to edge
    of the paving. The bars cross it, as in the hatch on the plan."""
    x0, y0, x1, y1 = bounds
    m, k = "Drain covers", 0.012

    def bar(a, b, c, d, high, light, sides=True):
        top = [(a, c), (b, c), (b, d), (a, d)]
        ground = [level(*q) for q in top]
        face(m, [(*q, z + high) for q, z in zip(top, ground)], light)
        if sides:
            for i in range(4):
                p, q, z, w = top[i - 1], top[i], ground[i - 1], ground[i]
                face(m, [(*p, z), (*q, w), (*q, w + high), (*p, z + high)], light * 0.6)

    bar(x0 + k, x1 - k, y0 + k, y1 - k, WELL, DARK, sides=False)
    for q in [(x0, x1, y0, y0 + k), (x0, x1, y1 - k, y1), (x0, x0 + k, y0 + k, y1 - k), (x1 - k, x1, y0 + k, y1 - k)]:
        bar(*q, TOP, STEEL)
    along_y = y1 - y0 > x1 - x0
    a, b = (y0, y1) if along_y else (x0, x1)
    for s in np.linspace(a + k, b - k, round((b - a) / 0.034) + 1)[1:-1]:
        q = (x0 + k, x1 - k, s - 0.006, s + 0.006) if along_y else (s - 0.006, s + 0.006, y0 + k, y1 - k)
        bar(*q, TOP - 0.001, STEEL)
