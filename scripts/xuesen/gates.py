"""格柵門, 20260414 墨線-二工 (vectors of the 景觀平面-A3硬體 layer). Plan metres, Z from 1F.

The main entrance on the 12 m street has two 1.475 m leaves between 15 cm posts,
with fixed grilles out to the boundary on both sides. The walk beside the car
ramp has one 1.40 m leaf. All three open through 90 degrees, as drawn. Each leaf
is a mesh of its own in the open position, so that the viewer can swing it.
"""

import grade
import numpy as np
from barrier import tint
from mesh import face, mat, materials
from shapely import box, union_all

PITCH = 0.35  # One 5 x 10 cm upright and two of 3 x 6 cm.
FRAME = 0.03
STEEL, BRONZE = tint((53, 53, 54)), tint((163, 133, 95))
# The 0604 view 02 gives the heights at the entrance, scaled from the 2.95 m opening.
# The fixed grilles there are as high as the boundary fence on its kerb.
FLOOR = -0.054  # The walk, a step below the door sill.
HIGH, LEAF = FLOOR + 2.25, FLOOR + 2.60
RAILS = (FLOOR + 0.53, FLOOR + 1.96)
OPENING = (-2.275, 0.674)
LINE = 21.014  # Garden face of the posts and of the closed leaves.
POSTS = [(LINE, y, LINE + 0.15, y + 0.15) for y in (-3.854, -2.425, 0.674, 1.588)]
# Nothing is planted in the grilles.
footprint = union_all([box(LINE, -3.854, LINE + 0.15, -2.275), box(LINE, 0.674, LINE + 0.15, 1.738)])


class Grille:
    """A run from `origin`. Its uprights stand on the `side` face of the frame."""

    def __init__(self, material, origin, along, side, colour=None):
        self.m, self.colour = material, colour
        self.o, self.u, self.n = (np.array(v, float) for v in (origin, along, side))
        self.turn = self.u[0] * self.n[1] - self.u[1] * self.n[0] < 0

    def bar(self, a, b, d, e, z, h, colour=None):
        colour = colour or self.colour
        ring = [(a, d), (b, d), (b, e), (a, e)]
        ring = [self.o + s * self.u + t * self.n for s, t in (ring[::-1] if self.turn else ring)]
        low, top = [[(*p, k) for p in ring] for k in (z, h)]
        sides = [([low[i - 1], low[i], top[i], top[i - 1]], 0.95 if i % 2 else 0.78) for i in range(4)]
        for pts, light in [*sides, (top, 0.91), (low[::-1], 0.45)]:
            face(self.m, pts, [tuple(light * v for v in colour)] * 4 if colour else light)

    def uprights(self, first, start, end, z, h):
        for i in range(-1, int((end - start) / PITCH) + 1):
            for offset, width, depth in [(0, 0.05, 0.10), (0.13, 0.03, 0.06), (0.24, 0.03, 0.06)]:
                s = first + i * PITCH + offset
                if s > start and s + width < end:
                    self.bar(s, s + width, 0, depth, z, h)


def leaf(gate, name, hinge, along, side, swing, length, first, z, h, rails, proud=0):
    """`swing` is the turn in degrees, anticlockwise on plan, that closes the leaf.
    `proud` is how far the front of the frame stands ahead of the hinge."""
    m = mat(f"Gate leaf {name}", "ffffff", 0.45, 0.19)
    materials[m][0]["extras"] = {"gate": gate, "gateHinge": [*hinge, z + 1], "gateSwing": swing}
    g = Grille(m, np.array(hinge) + proud * np.array(side), along, side, STEEL)
    a, b, w = 0.006, length - 0.004, 0.05
    for s, t in [(a, a + w), (b - w, b)]:
        g.bar(s, t, -FRAME, 0, z, h)
    for low in (z, h - 0.04, *rails):
        g.bar(a + w, b - w, -FRAME, 0, low, low + 0.04)
    g.uprights(first, 0.03, b, z, h)
    return g


def main_entrance(block, metal):
    for x0, y0, x1, y1 in POSTS:
        block(metal, x0, x1, y0, y1, -0.30, HIGH)
    for y, sign, length, first in [(0.824, 1, 0.764, 0.172), (-2.425, -1, 1.279, 0.139)]:
        g = Grille(metal, (LINE + FRAME, y), (0, sign), (1, 0))
        for low in RAILS:
            g.bar(0, length, -FRAME, 0, low, low + FRAME)
        g.uprights(first, 0, length, FLOOR - 0.03, HIGH)
    for name, y, side, swing in [("north", OPENING[1], -1, 90), ("south", OPENING[0], 1, -90)]:
        z = FLOOR + 0.045
        leaf("entrance", name, (LINE, y), (-1, 0), (0, side), swing, 1.475, 0.125, z, LEAF, RAILS, proud=FRAME)


def side_walk(block, metal):
    z = grade.level(17.24, 14.175)
    for x in (16.414, 18.004):
        block(metal, x, x + 0.12, 14.045, 14.165, z - 0.09, z + 1.88)
    block(metal, 17.94, 18.004, 14.045, 14.075, z - 0.09, z + 1.84)
    for a, b, first in [(15.234, 16.414, 0.13), (18.124, 20.773, 0.24)]:
        g = Grille(metal, (a, 14.075), (1, 0), (0, 1))
        for low in (0.16, 1.63):
            g.bar(0, b - a, -FRAME, 0, z + low, z + low + 0.05)
        g.uprights(first, 0, b - a, z + 0.025, z + 1.82)
    g = leaf(
        "walk", "walk", (17.934, 14.075), (0, 1), (1, 0), 90, 1.40, 0.27, z + 0.045, z + 1.84, (z + 0.77, z + 1.07)
    )
    # Pull on the garden side, kept from the earlier model.
    for h in (0.77, 1.07):
        g.bar(1.262, 1.30, -0.11, -FRAME, z + h, z + h + 0.035, BRONZE)
    g.bar(1.26, 1.303, -0.134, -0.104, z + 0.71, z + 1.17, BRONZE)
