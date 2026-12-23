"""Courtyard, May 21 1F CAD. Z in metres relative to FFL (+100 cm)."""

import itertools
import json
import random
from math import atan2, ceil, cos, pi, sin
from pathlib import Path

import creek_garden
import numpy as np
import shapely
from mesh import face, mat, prism
from shapely import LineString, MultiPoint, Point, Polygon, box, union_all
from shapely.ops import substring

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
# 0604 view 03: the garden west of the pool is a terrace, five risers above the
# gravel. Rubble walls retain it. Each run has the terrace on its left.
# Sizes along the pool are measured in that view, with its camera solved from the
# plan (corners of the vent house and ends of the stair lines, within 6 px of 3000).
LIFT = 0.60
stairs = [LineString(q) for q in plan["stairs"]]
south_wall = [
    (-20.8, -19.4), (-20.8, -18.43), (-21.2, -18.2), (-22.0, -17.2), (-22.68, -16.03),
    (-23.34, -15.44), (-23.9, -14.76), (-24.35, -13.98), (-24.67, -13.13), (-24.86, -12.24),
    (-24.9, -11.34), (-25.38, -11.24), (-25.95, -10.89), (-26.05, -10.86), (-26.25, -10.81),
]
pool_wall = [
    (-26.2, -9.84), (-26.07, -9.82), (-25.81, -9.89), (-25.57, -9.96), (-25.04, -10.29),
    (-24.79, -10.34), (-24.57, -9.64), *plan["wallInner"],
]
# Past the vent house the wall comes down with the garden behind it, and ends at
# the foot of the stairs. Its top there: plan position, height.
wall_line = LineString(pool_wall)
FULL = LIFT - 0.15
falls = [
    (-24.2179, -4.9857, FULL), (-24.01, -4.32, 0.415), (-23.98, -3.72, 0.326), (-23.97, -3.20, 0.241),
    (-23.92, -2.72, 0.170), (-23.54, -2.10, 0.066), (-23.24, -1.84, 0.018), (-22.9146, -1.4726, -0.035),
]
fall_at = [wall_line.project(Point(x, y)) for x, y, _ in falls]


def crest(s):
    """Top of the wall beside the pool at this station."""
    return float(np.interp(s, fall_at, [z for *_, z in falls]))


# The lawn slopes down on both sides of the stairs, as in view 03.
LAWN = LIFT - 0.225
(top_pool, top_creek), (foot_creek, foot_pool) = stairs[3].coords, (plan["upperPath"][0], plan["upperPath"][-1])
by_wall = [xy for xy in wall_line.coords if wall_line.project(Point(xy)) >= fall_at[0] - 1e-6]
# Unit vector away from the stairs, square to them, towards the fence.
away = np.subtract(top_creek, top_pool) / stairs[3].length
fence_side = [tuple(np.add(q, 1.6 * away)) for q in (top_creek, foot_creek)]
slopes = [
    [(*top_pool, LAWN), (-24.69, -4.16, LAWN), (-24.69, -4.9857, LAWN)]
    + [(x, y, crest(wall_line.project(Point(x, y))) - 0.075) for x, y in by_wall]
    + [(*foot_pool, -0.20)],
    [(*top_creek, LAWN), (*fence_side[0], LAWN), (*fence_side[1], -0.225), (*foot_creek, -0.225)],
]
slope_areas = [Polygon([q[:2] for q in ring]) for ring in slopes]
assert all(a.is_valid for a in slope_areas)


def planes(ring):
    heights = {q[:2]: q[2] for q in ring}
    for tri in shapely.delaunay_triangles(MultiPoint(list(heights))).geoms:
        corners = list(tri.exterior.coords)[:3]
        yield tri, np.linalg.solve([[x, y, 1] for x, y in corners], [heights[c] for c in corners])


patches = [(tri.intersection(area), c) for ring, area in zip(slopes, slope_areas) for tri, c in planes(ring)]
patches = [(a, c) for a, c in patches if a.area > 1e-6]
north_edge = [top_creek, fence_side[0], (-27.6, 1.2)]
terrace = Polygon([*south_wall, *pool_wall, foot_pool, top_pool, *north_edge, (-40, 1.2), (-40, -19.4)]).buffer(0)
terrace = terrace.difference(union_all(slope_areas))


def lift(x, y):
    """Height of the garden over the plaza."""
    here = Point(x, y)
    if terrace.contains(here):
        return LIFT
    for area, (a, b, c) in patches:
        if area.intersects(here):
            return float(a * x + b * y + c) + 0.225
    return 0


def slope(lawn, soil, garden):
    """The two sloping lawns, cut to the garden."""
    for area, (a, b, c) in patches:
        for part in shapely.get_parts(area.intersection(garden)):
            if part.geom_type != "Polygon" or part.area < 1e-6:
                continue
            for tri in shapely.constrained_delaunay_triangles(part).geoms:
                corners = list(shapely.orient_polygons(tri).exterior.coords)[:3]
                face(lawn, [(x, y, a * x + b * y + c) for x, y in corners])
            for (x, y), (u, v) in itertools.pairwise(shapely.orient_polygons(part).exterior.coords):
                p, q = a * x + b * y + c, a * u + b * v + c
                if min(p, q) > -0.26 and (x, y) != (u, v):
                    face(soil, [(x, y, -0.26), (u, v, -0.26), (u, v, q), (x, y, p)], 0.82)


# The water stands against the rubble wall. Only the other sides have a coping,
# 20 cm wide and nearly level with the gravel.
WATER, COPING = -0.215, -0.175
shore = substring(wall_line, wall_line.project(Point(-24.4205, -6.1333)), wall_line.length)
by_shore = shore.buffer(0.30, cap_style="flat")
coping_ring = rim.difference(water.buffer(-0.05)).difference(by_shore)
basin = union_all([water, rim.intersection(by_shore), shore.buffer(0.06, cap_style="flat")])


keep_clear = union_all([link,creek_garden.clear, *map(Polygon,creek_garden.cad["rocks"]), rim, gravel, high_path, deck, plaza, vent_pads, *treads]).buffer(0.045)
rng = random.Random(521)


def standing_stone(mat):
    # View 03: 52 cm across at the water and 68 cm out of it, an upright slab
    # with near-vertical sides, broken shoulders and a blunt top. It stands
    # where the CAD outline is.
    outline = shapely.orient_polygons(rock_base)
    x, y = outline.centroid.coords[0]
    # Scale the outline to the width seen from the camera of the view.
    across = np.array([-0.717, 0.697])
    span = np.ptp(np.array(outline.exterior.coords) @ across)
    sides = 44
    shape = np.random.default_rng(604)

    def reach(a):
        ray = LineString([(x, y), (x + 2 * cos(a), y + 2 * sin(a))])
        return ray.intersection(outline.exterior).distance(Point(x, y))

    angles = np.arange(sides) * 2 * pi / sides
    radii = np.array([reach(a) for a in angles])
    # Broad buttresses run the full height, chips and splits come and go.
    folds = 0.055 * np.sin(angles * 3 + 0.7) + 0.045 * np.sin(angles * 7 + 2.1) + shape.uniform(-0.035, 0.035, sides)
    drop = 0.028 * np.sin(angles + 2.3) + 0.022 * np.sin(angles * 4 + 1.2) + shape.uniform(-0.012, 0.012, sides)
    tone = np.clip(0.88 + folds * 1.6 + shape.uniform(-0.10, 0.10, sides), 0.62, 1)
    rings = []
    for z, w in [
        (-0.30, 0.55), (-0.12, 0.53), (-0.02, 0.50), (0.08, 0.48), (0.17, 0.46), (0.25, 0.43),
        (0.32, 0.39), (0.39, 0.335), (0.445, 0.25), (0.478, 0.16),
    ]:
        k = max(0, (z + 0.02) / 0.5)
        r = radii * w / span * (1 + folds * (1 - 0.3 * k) + shape.uniform(-0.03, 0.03, sides))
        rings.append(np.column_stack((x + r * np.cos(angles), y + r * np.sin(angles), z + drop * k**2)))
    for low, high in itertools.pairwise(rings):
        for j in range(sides):
            v = float(np.clip(tone[j] * shape.uniform(0.92, 1.06), 0, 1))
            face(mat, [tuple(q) for q in (low[j - 1], low[j], high[j], high[j - 1])], [(v, v * 0.95, v * 0.86)] * 4)
    crown = (*rings[-1][:, :2].mean(axis=0), 0.488)
    for j in range(sides):
        face(mat, [tuple(rings[-1][j - 1]), tuple(rings[-1][j]), crown], [(0.98, 0.94, 0.86)] * 3)


def stone_bank(rock, run, top=None):
    # Rubble as in view 03: irregular warm stones, 10 to 25 cm, dark in the joints.
    # `top` gives the height along the run, otherwise the terrace wall in full.
    line = LineString(run)
    low = -0.30
    top = top or (lambda s: FULL)

    def vertex(s, z, offset):
        q = line.interpolate(s)
        a = line.interpolate(max(0, s - 0.025))
        b = line.interpolate(min(line.length, s + 0.025))
        r = offset / max(a.distance(b), 0.0001)
        return q.x + (b.y - a.y) * r, q.y - (b.x - a.x) * r, z

    def warm(v):
        return (min(1, v), min(1, v * 0.89), min(1, v * 0.74))

    corners = [line.project(Point(q)) for q in line.coords]
    marks = sorted({*corners, *np.linspace(0, line.length, ceil(line.length / 0.4) + 1)})
    marks = [s for i, s in enumerate(marks) if i == 0 or s - marks[i - 1] > 1e-6]
    for a, b in itertools.pairwise(marks):
        p, q = top(a), top(b)
        face(rock, [vertex(a, low, -0.03), vertex(b, low, -0.03), vertex(b, q, -0.03), vertex(a, p, -0.03)], [warm(0.13)] * 4)
        bed = [vertex(a, p - 0.012, 0), vertex(b, q - 0.012, 0), vertex(b, q - 0.012, -0.13), vertex(a, p - 0.012, -0.13)]
        face(rock, bed, [warm(0.16)] * 4)
        face(rock, [vertex(b, q - 0.12, -0.13), vertex(a, p - 0.12, -0.13), vertex(a, p, -0.13), vertex(b, q, -0.13)], [warm(0.6)] * 4)
    # Capping stones, seen from above, with the same open joints.
    s = 0
    while s < line.length - 0.04:
        e = min(line.length, s + rng.uniform(0.13, 0.27))
        a, b = s + 0.006, e - 0.006
        near, far = rng.uniform(0.004, 0.022), -0.13 - rng.uniform(-0.006, 0.012)
        lift_ = rng.uniform(-0.008, 0.006)
        cap = [vertex(a, top(a) + lift_, near), vertex(b, top(b) + lift_, near), vertex(b, top(b) + lift_, far), vertex(a, top(a) + lift_, far)]
        shade = rng.uniform(0.62, 1.0)
        face(rock, cap, [warm(shade)] * 4, [(x / 1.15, y / 1.15) for x, y, _ in cap])
        under = [(x, y, z - 0.03) for x, y, z in cap]
        for i in range(4):
            face(rock, [under[i - 1], under[i], cap[i], cap[i - 1]], [warm(shade * 0.75)] * 4)
        s = e
    band = Polygon([(s, low) for s in marks] + [(s, top(s) - 0.006) for s in reversed(marks)])
    columns, rows = round(line.length / 0.175), 6
    height = (FULL - low) / rows
    seeds = [
        ((i + (j % 2) / 2 + rng.uniform(0.08, 0.92)) * line.length / columns, low + (j + rng.uniform(0.15, 0.85)) * height)
        for i in range(-1, columns + 1)
        for j in range(rows)
    ]
    for cell in shapely.voronoi_polygons(MultiPoint(seeds), extend_to=band).geoms:
        for stone in shapely.get_parts(cell.intersection(band)):
            # Knock the corners off and leave a joint of about 1 cm.
            stone = stone.buffer(-0.018).buffer(0.013, quad_segs=1).simplify(0.006)
            if stone.geom_type != "Polygon" or stone.area < 0.0012:
                continue
            stone = shapely.orient_polygons(stone)
            edge = list(stone.exterior.coords)[:-1]
            c = stone.centroid
            bulge, shade = rng.uniform(0.016, 0.042), rng.uniform(0.58, 1.05)
            rim_, crown = [], []
            for s, z in edge:
                rim_.append(vertex(s, z, rng.uniform(-0.018, -0.004)))
                crown.append(vertex(c.x + (s - c.x) * 0.66, c.y + (z - c.y) * 0.66, bulge + rng.uniform(-0.007, 0.007)))
            middle = vertex(c.x, c.y, bulge + 0.006)
            for i in range(len(edge)):
                face(rock, [rim_[i - 1], rim_[i], crown[i], crown[i - 1]], [warm(shade * rng.uniform(0.80, 0.94))] * 4)
                face(rock, [crown[i - 1], crown[i], middle], [warm(shade)] * 3)


def courses():
    """Tiles of the upper path from the head of the stairs: courses that follow its
    centre line, 60 + 30 cm across its 90 cm with the joints staggered. They are 30 cm
    deep, tapered in the bends so that no tile is larger than that."""
    ring = [np.array(q) for q in plan["upperPath"]]
    sides = list(zip(ring[: len(ring) // 2], reversed(ring[len(ring) // 2 :])))
    middle = LineString([(a + b) / 2 for a, b in sides])
    start = middle.project(stairs[3].interpolate(0.5, normalized=True))
    def cut(s):
        # The line runs on straight past both ends.
        t = float(np.clip(s, 0, middle.length))
        a, b = (np.array(middle.interpolate(float(np.clip(t + e, 0, middle.length))).coords[0]) for e in (-0.35, 0.35))
        ahead = (b - a) / np.linalg.norm(b - a)
        return np.array(middle.interpolate(t).coords[0]) + (s - t) * ahead, np.array([-ahead[1], ahead[0]])

    stops = [start - 0.60]
    while stops[-1] < middle.length + 0.4:
        p, u = cut(stops[-1])
        for depth in np.arange(0.30, 0.20, -0.002):
            q, v = cut(stops[-1] + depth)
            if max(np.linalg.norm(q + a * v - p - a * u) for a in (-0.45, 0.45)) < 0.301:
                break
        stops.append(stops[-1] + depth)
    cells = []
    for i, (s, e) in enumerate(itertools.pairwise(stops)):
        (p, u), (q, v) = cut(s), cut(e)
        joint = (0.15, -0.15)[i % 2]
        for a, b in [(-0.62, joint), (joint, 0.62)]:
            cells.append(Polygon([p + a * u, q + a * v, q + b * v, p + b * u]))
    return cells


def flight(tile, joint):
    # View 03 has five equal risers: the end of the path, then the four stair
    # lines of the plan, 60 cm apart. Light grey rock-face tiles, as asked for by
    # the client on 23 December 2026: three whole ones on each 60 x 90 cm tread.
    rng = random.Random(1223)
    d = stairs[0].coords[1][0] - stairs[0].coords[0][0], stairs[0].coords[1][1] - stairs[0].coords[0][1]
    n = stairs[1].coords[0][0] - stairs[0].coords[0][0], stairs[1].coords[0][1] - stairs[0].coords[0][1]
    across = tuple(np.array(d) / np.hypot(*d))

    def above(line):
        (x, y) = line.coords[0]
        return Polygon(
            [(x - 60 * d[0], y - 60 * d[1]), (x + 60 * d[0], y + 60 * d[1]),
             (x + 60 * d[0] + 60 * n[0], y + 60 * d[1] + 60 * n[1]), (x - 60 * d[0] + 60 * n[0], y - 60 * d[1] + 60 * n[1])]
        )

    zones = [above(line) for line in stairs]
    rise = LIFT / (len(zones) + 1)
    flags = [high_path.difference(zones[0])]
    flags += [high_path.intersection(a).difference(b) for a, b in itertools.pairwise(zones)]
    for k, piece in enumerate(flags):
        creek_garden.rock_tiles(tile, joint, piece, creek_garden.abreast(piece, across), -0.245, -0.20 + rise * (k + 1), rng)
    creek_garden.rock_tiles(tile, joint, high_path.intersection(zones[-1]), courses(), -0.245, LIFT - 0.20, rng)


def headhouse(block, tile, metal):
    # Generator and basement ventilation wells share one tiled box on the
    # terrace. It is a ventilation structure, so the roof takes the wall tile
    # and is not planted. View 03: tile up to the top without a coping, and dark
    # louvres in 5 cm frames, across the pond side and at the far end of the N side.
    base, top = LIFT - 0.30, 1.47
    prism(tile, vent_pads, base, top, underside=False)
    lo, hi = 0.83, 1.32

    def grille(x0, x1, y0, y1, side):
        # `side` is the outward direction of the wall face at x0 or y1.
        along_x = x1 - x0 > y1 - y0
        f = 0.05

        def bar(a, b, z, h, near, far, shade=1):
            # Between two distances from the wall face, along a to b.
            u, v = sorted((side * near, side * far))
            if along_x:
                block(metal, a, b, y0 + u, y0 + v, z, h, shade)
            else:
                block(metal, x0 + u, x0 + v, a, b, z, h, shade)

        a, b = (x0, x1) if along_x else (y0, y1)
        bar(a, b, lo, hi, 0, 0.006, 0.25)
        count = 11
        for j in range(count):
            z = lo + (j + 0.5) * (hi - lo) / count
            bar(a, b, z - 0.006, z + 0.006, 0.006, 0.03, 0.9)
        bar(a - f, a, lo - f, hi + f, 0, 0.045)
        bar(b, b + f, lo - f, hi + f, 0, 0.045)
        bar(a, b, lo - f, lo, 0, 0.045)
        bar(a, b, hi, hi + f, 0, 0.045)

    # Pond side, creek side, then the basement well's outer faces out of the view.
    grille(-24.69, -24.69, -6.14, -4.33, 1)
    grille(-27.92, -26.71, -4.16, -4.16, 1)
    grille(-27.60, -26.90, -7.93, -7.93, -1)
    grille(-27.97, -27.97, -7.55, -6.60, -1)
    grille(-27.97, -27.97, -5.75, -4.60, -1)


def courtyard(pool_mat, rock, joint, dark, metal, block, paver, tile, lawn):
    assert water.within(rim) and rock_base.within(water)
    assert all(water.disjoint(p) for p in [plaza, gravel, high_path, deck, *treads])
    path = mat("Garden stepping stones", "bab5ad", tex="granite")
    gravel_mat = mat("Garden gravel", "888884", tex="chips")
    coping = mat("Pool coping", "fffaf2", 0.9, tex="grit")
    clinker = mat("Vent house tile", "6f655e", 0.86, tex="clinker")
    timber = mat("Deck boards", "ad8966", tex="satin")
    monolith = mat("Standing stone", "f6e6cc", 0.9, tex="schist")
    prism(pool_mat, basin.difference(coping_ring), -0.26, WATER, walls=False, underside=False)
    prism(coping, coping_ring, -0.26, COPING, underside=False)
    standing_stone(monolith)
    rubble = mat("Rubble wall", "f2dcc0", 0.92, tex="rock")
    stone_bank(rubble, south_wall[1:])
    stone_bank(rubble, pool_wall, crest)
    prism(
        gravel_mat,
        gravel.union(union_all(treads).buffer(0.075)).difference(rim),
        -0.25,
        -0.204,
        underside=False,
    )
    for p in treads:
        prism(path, p, -0.22, -0.151, rng.uniform(0.84, 1.02), underside=False)
    slab = mat("Garden cut stone", "fffdfa", tex="slab")
    tile = mat("Rock-face tile", "e4e5e3", 0.88, tex="riven")
    flight(tile, joint)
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
    creek_garden.furnish(paver, slab, rock, path, gravel_mat, joint, metal, link, panels, tile, LIFT)
    headhouse(block, clinker, dark)
