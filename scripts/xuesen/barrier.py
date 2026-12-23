"""Pair of boom gates at the car ramp, opening from the middle.

Ported from the LAMOUR model (ignore/lamour-3d/barrier.py), as asked for by the
client on 23 December 2026. No drawing places them. The cabinets keep the 5.34 m
between their inner faces that the client asked for earlier.
"""

import numpy as np
import shapely
from mesh import face, mat, materials
from shapely import Polygon

# Inner faces of the cabinets. Seen from the street, increasing X is left.
RIGHT, LEFT = 8.35, 13.69
ARM_Y = 15.15  # The arms hang on the street side of the cabinets.
AXIS = -0.34  # 0.85 m above the lane on the left, 1.05 m on the right where it is lower.
GAP = 0.10  # Between the two tips.
WIDTH, INNER = 0.26, 0.05  # Cabinet along the arm, and the part ahead of the pivot.
NEAR, FAR = 0.045, 0.345  # Cabinet behind the arm.
MIDDLE = (RIGHT + LEFT) / 2


def tint(rgb):
    srgb = np.array(rgb) / 255
    return tuple(np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4).tolist())


AMBER, SEAM = tint((247, 166, 41)), tint((150, 96, 20))
DARK, STEEL, BEARING = tint((44, 45, 48)), tint((132, 134, 137)), tint((62, 63, 66))
CONCRETE = tint((168, 166, 160))
WHITE, RED, UNDER = tint((252, 251, 243)), tint((227, 34, 32)), tint((39, 42, 47))


def solid(m, shape, bottom, top, colour):
    shape = shapely.orient_polygons(shape)
    for t in shapely.constrained_delaunay_triangles(shape).geoms:
        ring = list(shapely.orient_polygons(t).exterior.coords)[:3]
        face(m, [(x, y, top) for x, y in ring], [colour] * 3)
    edge = shape.exterior.coords
    for a, b in zip(edge, edge[1:]):
        face(m, [(*a, bottom), (*b, bottom), (*b, top), (*a, top)], [colour] * 4)


def gate(side, inner, sign, ground):
    """`sign` is the way the arm points along X and `ground` the lane under the cabinet."""
    body = "Barrier cabinet"
    pivot = np.array([inner - sign * INNER, ARM_Y])
    length = abs(MIDDLE - pivot[0]) - GAP / 2

    def at(along, back):
        return pivot[0] + sign * along, pivot[1] - back

    def rect(start, end, near, far):
        return Polygon([at(start, near), at(end, near), at(end, far), at(start, far)])

    def quad(m, pts, colour):
        # The left gate mirrors the right one, so its faces turn round.
        face(m, pts if sign > 0 else pts[::-1], [colour] * len(pts))

    # Chamfered steel body on a concrete pad that takes up the fall of the lane.
    rear, k = INNER - WIDTH, 0.03
    corners = [
        (rear, NEAR + k), (rear + k, NEAR), (INNER - k, NEAR), (INNER, NEAR + k),
        (INNER, FAR - k), (INNER - k, FAR), (rear + k, FAR), (rear, FAR - k),
    ]  # fmt: skip
    housing = Polygon([at(*q) for q in corners])
    base = AXIS - 0.716
    solid(body, housing.buffer(0.012, join_style=2), ground - 0.065, base - 0.087, CONCRETE)
    solid(body, housing, base - 0.087, base, DARK)
    solid(body, housing, base, AXIS - 0.095, AMBER)
    solid(body, housing, AXIS - 0.095, AXIS + 0.102, DARK)
    solid(body, housing.buffer(0.009, join_style=2), AXIS + 0.102, AXIS + 0.136, AMBER)
    # Access panel with ventilation slots, front and back.
    a, b = rear + 0.05, 0.0
    for d in (NEAR, FAR):
        solid(body, rect(a, b, d - 0.003, d + 0.003), base + 0.051, AXIS - 0.148, SEAM)
        solid(body, rect(a + 0.007, b - 0.007, d - 0.005, d + 0.005), base + 0.059, AXIS - 0.156, AMBER)
        for dz in (-0.262, -0.24, -0.218):
            solid(body, rect(a + 0.048, b - 0.048, d - 0.007, d + 0.007), AXIS + dz, AXIS + dz + 0.009, DARK)

    def hub(radius, front, back, colour):
        def ring(d):
            theta = np.arange(20) * np.pi / 10
            return [(*at(radius * np.cos(t), d), AXIS + radius * np.sin(t)) for t in theta]

        near, far = ring(front), ring(back)
        for j in range(len(near)):
            quad(body, [near[j - 1], far[j - 1], far[j], near[j]][::-1], colour)
            quad(body, [near[j], near[j - 1], (*at(0, front), AXIS)][::-1], colour)

    # The bearing cap covers the root of the arm.
    hub(0.083, -0.034, NEAR + 0.002, BEARING)
    hub(0.051, -0.040, -0.034, STEEL)
    hub(0.021, -0.044, -0.040, DARK)

    # The arm is a mesh of its own, so that the viewer can raise it about the pivot.
    arm = mat(f"Barrier arm {side}", "ffffff", 0.43, 0.13)
    materials[arm][0]["extras"] = {"boomPivot": [*pivot.tolist(), AXIS + 1], "boomDirection": [sign, 0]}
    depth = 0.025
    ends = [(0, WHITE), (length, WHITE)]

    def strip(start, end, low, high, colour):
        for d, order in ((-depth, 1), (depth, -1)):
            p, q = at(start, d), at(end, d)
            quad(arm, [(*q, AXIS + low), (*p, AXIS + low), (*p, AXIS + high), (*q, AXIS + high)][::order], colour)

    strip(0, length, -0.047, -0.034, UNDER)
    strip(0, length, -0.034, -0.025, WHITE)
    strip(0, length, 0.036, 0.045, WHITE)
    for i in range(12):
        strip(length * i / 12, length * (i + 1) / 12, -0.025, 0.036, (WHITE, RED)[i % 2])
    for h, colour, order in ((0.045, WHITE, 1), (-0.047, UNDER, -1)):
        ring = [at(0, depth), at(length, depth), at(length, -depth), at(0, -depth)]
        quad(arm, [(*q, AXIS + h) for q in ring][::order], colour)
    for (s, colour), order in zip(ends, (1, -1)):
        p, q = at(s, -depth), at(s, depth)
        quad(arm, [(*p, AXIS - 0.047), (*q, AXIS - 0.047), (*q, AXIS + 0.045), (*p, AXIS + 0.045)][::order], colour)


def ramp(level):
    mat("Barrier cabinet", "ffffff", 0.46, 0.18)
    materials["Barrier cabinet"][0]["extras"] = {"boomCabinet": True}
    y = ARM_Y - (NEAR + FAR) / 2
    gate("right", RIGHT, 1, level(RIGHT - WIDTH / 2, y))
    gate("left", LEFT, -1, level(LEFT + WIDTH / 2, y))
