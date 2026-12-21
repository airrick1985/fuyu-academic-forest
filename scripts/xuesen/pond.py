"""Courtyard, May 21 1F CAD. Z in metres relative to FFL (+100 cm)."""

import json
import random
from math import ceil, sin
from pathlib import Path

import creek_garden
from mesh import face, mat, prism
from shapely import LineString, Point, Polygon, box, union_all

plan = json.loads(Path(__file__).with_name("pond.json").read_text())
water = Polygon(plan["water"])
rim = Polygon(plan["rim"])
rock_base = Polygon(plan["monolith"])
treads = [Polygon(q) for q in plan["stepping"]]
plaza = Polygon(plan["plaza"])
gravel = Polygon(plan["gravel"]).buffer(0)
high_path = Polygon(plan["upperPath"])
deck = Polygon(plan["deck"]).difference(Polygon(plan["treeWell"]))
bank = Polygon(plan["wallOuter"] + plan["wallInner"]).buffer(0)
vents = [(-27.97, -26.55, -6.20, -4.16), (-26.54, -24.69, -6.2, -4.16), (-27.97, -26.55, -7.93, -6.21)]
vent_pads = union_all([box(a, c, b, d) for a, b, c, d in vents]).buffer(0.01).buffer(-0.01)
link, panels = creek_garden.deck_link(deck, plaza)
# 0604 view 03: the garden west of the pool is a terrace, four 15 cm risers above
# the plaza. Rubble walls retain it. Each run has the terrace on its left.
LIFT = 0.60
stairs = [LineString(q) for q in plan["stairs"]]
south_wall = [
    (-20.8, -19.4), (-20.8, -18.43), (-21.2, -18.2), (-22.0, -17.2), (-22.68, -16.03),
    (-23.34, -15.44), (-23.9, -14.76), (-24.35, -13.98), (-24.67, -13.13), (-24.86, -12.24),
    (-24.9, -11.34), (-25.38, -11.24), (-25.95, -10.89), (-26.05, -10.86), (-26.25, -10.81),
]
pool_wall = [
    (-26.2, -9.84), (-26.07, -9.82), (-25.81, -9.89), (-25.57, -9.96), (-25.04, -10.29),
    (-24.79, -10.34), (-24.57, -9.64), *plan["wallInner"][:-1], (-23.76, -1.36), (-25.66, -2.38),
]
north_wall = [(-26.12, -1.53), (-26.72, -0.43), (-27.2, 0.45)]
terrace = Polygon([*south_wall, *pool_wall, *north_wall, (-40, 0.45), (-40, -19.4)]).buffer(0)


def lift(x, y):
    return LIFT if terrace.contains(Point(x, y)) else 0


keep_clear = union_all([link,creek_garden.clear, *map(Polygon,creek_garden.cad["rocks"]), rim, gravel, high_path, deck, plaza, vent_pads, *treads]).buffer(0.045)
rng = random.Random(521)


def standing_stone(mat):
    # Preserve the CAD footprint. Taper and tilt the upper part to match 03.jpg.
    outline = list(rock_base.exterior.coords)[:-1]
    if not rock_base.exterior.is_ccw:
        outline.reverse()
    x, y = rock_base.centroid.coords[0]
    prev = None
    # A slender stone, 60 cm across and a metre out of the water.
    for z, w in [(-0.20, 0.62), (0.05, 0.61), (0.40, 0.55), (0.66, 0.43), (0.80, 0.26), (0.84, 0.16)]:
        ring = []
        for i, (a, b) in enumerate(outline):
            amp = w if prev is None else w * rng.uniform(0.9, 1.04)
            ring.append(
                (
                    x + (a - x) * amp - z * 0.084,
                    y + (b - y) * amp + z * 0.075,
                    z + (0.046 * sin(i * 2.38) if prev else 0),
                )
            )
        if prev:
            for i in range(len(ring)):
                face(
                    mat,
                    [prev[i - 1], prev[i], ring[i], ring[i - 1]],
                    0.78 if z <= 0.05 else rng.uniform(0.9, 1),
                )
        prev = ring
    for i in range(len(ring)):
        face(mat, [ring[i - 1], ring[i], (x - 0.07, y + 0.06, 0.87)])


def stone_bank(rock, joint, run):
    # Dry-stacked rubble against the terrace, warm like the stone in view 03.
    line = LineString(run)
    low, high = -0.22, LIFT - 0.15

    def vertex(s, v, offset):
        q = line.interpolate(s)
        a = line.interpolate(max(0, s - 0.025))
        b = line.interpolate(min(line.length, s + 0.025))
        r = offset / max(a.distance(b), 0.0001)
        return q.x + (b.y - a.y) * r, q.y - (b.x - a.x) * r, low + v * (high - low)

    def warm(v):
        return (min(1, v), min(1, v * 0.89), min(1, v * 0.72))

    for i in range(len(line.coords) - 1):
        a, b = [line.project(Point(line.coords[j])) for j in (i, i + 1)]
        face(joint, [vertex(a, 0, -0.03), vertex(b, 0, -0.03), vertex(b, 1, -0.03), vertex(a, 1, -0.03)])
        face(rock, [vertex(a, 1, -0.03), vertex(b, 1, -0.03), vertex(b, 1, -0.28), vertex(a, 1, -0.28)], [warm(0.9)] * 4)
    rows = 4
    for row in range(rows):
        s = 0
        while s < line.length - 0.04:
            end = min(s + rng.uniform(0.24, 0.52), line.length)
            if line.length - end < 0.12:
                end = line.length
            lo, hi = row / rows + 0.006, (row + 1) / rows - 0.006
            poly = [(0.12, 0), (0.85, 0), (1, 0.23), (0.97, 0.79), (0.8, 1), (0.17, 1), (0, 0.76), (0.01, 0.15)]
            points = [
                vertex(s + (end - s) * u, lo + (hi - lo) * v, rng.uniform(-0.019, 0.003)) for u, v in poly
            ]
            center = vertex((s + end) / 2, (lo + hi) / 2, rng.uniform(0.018, 0.048))
            shade = rng.uniform(0.71, 1.12)
            for i in range(len(points)):
                face(rock, [points[i - 1], points[i], center], [warm(shade)] * 3)
            s = end


def flight(paving, tread):
    # The four stair lines on the upper path are 15 cm risers, 60 cm apart.
    d = stairs[0].coords[1][0] - stairs[0].coords[0][0], stairs[0].coords[1][1] - stairs[0].coords[0][1]
    n = stairs[1].coords[0][0] - stairs[0].coords[0][0], stairs[1].coords[0][1] - stairs[0].coords[0][1]

    def above(line):
        (x, y) = line.coords[0]
        return Polygon(
            [(x - 60 * d[0], y - 60 * d[1]), (x + 60 * d[0], y + 60 * d[1]),
             (x + 60 * d[0] + 60 * n[0], y + 60 * d[1] + 60 * n[1]), (x - 60 * d[0] + 60 * n[0], y - 60 * d[1] + 60 * n[1])]
        )

    zones = [above(line) for line in stairs]
    prism(paving, high_path.difference(zones[0]), -0.245, -0.20, underside=False)
    for k, zone in enumerate(zones):
        piece = high_path.intersection(zone)
        if k + 1 < len(zones):
            piece = piece.difference(zones[k + 1])
        top = -0.20 + LIFT * (k + 1) / len(zones)
        prism(tread if k + 1 < len(zones) else paving, piece, -0.245, top, 0.9 + 0.04 * k, underside=False)
        if k + 1 == len(zones):
            # Nosing line at the head of the flight.
            prism(tread, LineString(stairs[k].coords).buffer(0.02, cap_style="flat"), top, top + 0.004, 0.8, underside=False)


def headhouse(block, tile, metal, shadow, lawn):
    # Generator and basement ventilation wells share one tiled box on the
    # terrace. It is a ventilation structure, so the roof takes the wall tile
    # and is not planted. Louvred openings and heights follow view 03.
    base, top = LIFT - 0.30, LIFT + 0.80
    prism(tile, vent_pads, base, top, 0.9, underside=False)
    prism(metal, vent_pads.buffer(0.045, join_style=2), top, top + 0.06, underside=False)
    prism(tile, vent_pads.buffer(-0.10, join_style=2), top + 0.06, top + 0.10, underside=False)
    lo, hi = LIFT + 0.18, LIFT + 0.68

    def grille(x0, x1, y0, y1):
        # Thin recess panel on a wall face with horizontal blades in a frame.
        block(shadow, x0, x1, y0, y1, lo, hi)
        along_x = x1 - x0 > y1 - y0
        for j in range(9):
            z = lo + 0.03 + j * (hi - lo - 0.06) / 9
            if along_x:
                block(metal, x0, x1, y0 - 0.012, y1 + 0.012, z, z + 0.022)
            else:
                block(metal, x0 - 0.012, x1 + 0.012, y0, y1, z, z + 0.022)
        if along_x:
            for x in (x0 - 0.03, x1):
                block(metal, x, x + 0.03, y0 - 0.02, y1 + 0.02, lo - 0.03, hi + 0.03)
            for z in (lo - 0.03, hi):
                block(metal, x0 - 0.03, x1 + 0.03, y0 - 0.02, y1 + 0.02, z, z + 0.03)
        else:
            for y in (y0 - 0.03, y1):
                block(metal, x0 - 0.02, x1 + 0.02, y, y + 0.03, lo - 0.03, hi + 0.03)
            for z in (lo - 0.03, hi):
                block(metal, x0 - 0.02, x1 + 0.02, y0 - 0.03, y1 + 0.03, z, z + 0.03)

    # Pond side, creek side, deck side and the basement well's outer face.
    grille(-24.69, -24.675, -5.93, -4.43)
    grille(-27.60, -26.90, -4.175, -4.16)
    grille(-26.20, -25.05, -4.175, -4.16)
    grille(-27.60, -26.90, -7.93, -7.915)
    grille(-27.985, -27.97, -7.55, -6.60)
    grille(-27.985, -27.97, -5.75, -4.60)


def courtyard(pool_mat, rock, paving, joint, dark, metal, block, stone, tile, lawn):
    assert water.within(rim) and rock_base.within(water)
    assert all(water.disjoint(p) for p in [plaza, gravel, high_path, deck, *treads])
    path = mat("Garden stepping stones", "bab5ad", tex="granite")
    gravel_mat = mat("Garden gravel", "888884", tex="chips")
    coping = mat("Pool coping", "e4e0d6", tex="rock")
    timber = mat("Deck boards", "ad8966", tex="satin")
    monolith = mat("Standing stone", "f1e2c4", tex="slab")
    prism(pool_mat, water, -0.22, -0.175, walls=False, underside=False)
    prism(coping, rim.difference(water), -0.25, -0.106, underside=False)
    standing_stone(monolith)
    for run in (south_wall[1:], pool_wall, north_wall[:2]):
        stone_bank(rock, joint, run)
    prism(
        gravel_mat,
        gravel.union(union_all(treads).buffer(0.075)).difference(rim),
        -0.25,
        -0.204,
        underside=False,
    )
    for p in treads:
        prism(path, p, -0.22, -0.151, rng.uniform(0.84, 1.02), underside=False)
    flight(paving, path)
    prism(joint, deck, -0.25, LIFT - 0.182, underside=False)
    for i in range(ceil(6.3 / 0.155)):
        y = -14.10 + i * 0.155
        prism(
            timber,
            deck.intersection(box(-33, y, -25, y + 0.149)),
            LIFT - 0.183,
            LIFT - 0.15,
            rng.uniform(0.73, 1),
            underside=False,
        )
    slab = mat("Garden cut stone", "fffdfa", tex="slab")
    creek_garden.furnish(stone, slab, rock, path, gravel_mat, joint, metal, link, panels, LIFT)
    headhouse(block, tile, metal, joint, lawn)
