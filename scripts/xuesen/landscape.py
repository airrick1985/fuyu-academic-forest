"""March 30 planting schedule, trees and hatch outlines in local plan metres.

Species, tree centres and beds follow the schedule. The sizes of the crowns, the clipped
beds and the colours follow the landscape views of June 4 (02_0.jpg and 03_0.jpg), which
show grown trees: about 1.7 times the nursery sizes of the schedule.
"""

import heapq
import json
import random
from collections import defaultdict
from math import atan2, hypot, pi, sin
from pathlib import Path

import creek_garden
import drains
import fence
import flora
import gates
import grade
import numpy as np
import paving
import shapely
import sprigs
from mesh import Plant, mat, prism
from pond import bank, keep_clear, rim
from pond import lift as terrace_lift
from shapely import MultiPoint, Point, Polygon, box, union_all

folder = Path(__file__).parent
sites = json.loads((folder / "trees.json").read_text())
beds = json.loads((folder / "beds.json").read_text())
# Chinese labels on the schedule and markup take priority over inconsistent Latin names.
# Count, height, spread, height below which no leaf hangs, stem radius, leaf map, size of
# a sprig, habit, tint of the bark and number of different forms.
species = [
    ("青楓", 10, 5.95, 4.1, 2.30, 0.105, "maple", 0.52, "fan", (0.50, 0.54, 0.57), 2),
    ("樟樹", 8, 5.20, 4.3, 2.15, 0.120, "camphor", 0.55, "dome", (0.52, 0.50, 0.50), 1),
    ("象牙木（錐形）", 2, 4.10, 2.3, 1.90, 0.060, "ivory", 0.48, "cone", (0.48, 0.45, 0.43), 1),
    ("茄冬", 2, 5.40, 4.4, 2.15, 0.140, "bishop", 0.60, "dome", (0.60, 0.48, 0.42), 1),
    ("台灣櫸木", 10, 5.90, 3.9, 2.25, 0.110, "zelkova", 0.54, "vase", (0.62, 0.62, 0.62), 1),
    ("鐵冬青", 3, 3.90, 2.9, 1.70, 0.075, "ilex", 0.46, "dome", (0.66, 0.66, 0.66), 1),
    ("象牙木", 10, 3.90, 2.7, 1.95, 0.070, "ivory", 0.48, "oval", (0.48, 0.45, 0.43), 1),
    ("光臘樹", 1, 6.30, 4.6, 2.30, 0.100, "ash", 0.58, "vase", (0.72, 0.70, 0.66), 1),
    ("楓港柿", 4, 4.50, 3.1, 1.95, 0.085, "persimmon", 0.46, "oval", (0.42, 0.42, 0.43), 1),
    ("小葉紫薇", 3, 4.30, 3.7, 1.90, 0.080, "crape", 0.50, "vase", (0.50, 0.42, 0.38), 1),
    ("象牙木（優型）", 1, 4.20, 2.9, 1.50, 0.100, "ivory", 0.48, "tier", (0.48, 0.45, 0.43), 1),
]
# Hatch pattern on the shrub plan, schedule name, leaf map, height of the clipped bed.
shrubs = {
    "ANSI38": ("熊貓仙丹", "ixora orange", 0.47),
    "ANSI32": ("宮粉仙丹", "ixora pink", 0.45),
    "TRIANGLES": ("鵝掌藤", "schefflera", 0.55),
    "ANSI33": ("福建茶", "carmona", 0.40),
    "HEXAGONS": ("長紅木", "syzygium", 0.64),
    "ANSI36": ("金露花", "duranta", 0.52),
    "ZIGZAG": ("樹蘭", "aglaia", 0.60),
}
YEW = "羅漢松"
# View 02 shows the hedge level with the grilles of the gate. "TALL" is the same yew pine
# above the terrace and balcony walls beside it (coping at +1.16 and +1.09 m), so that it
# screens them.
HEDGE, TALL = 2.35, 2.62
# Where the viewer stands in its close views (門廳, 水景, 林蔭), and the way it looks.
VIEWS = [((26.96, -0.22), (-1, 0.03)), ((-18.41, 1.75), (-0.55, -0.835)), ((38.36, -1.36), (-1, 0.06))]
PITCH = 0.47  # Of the cushions of a bed, which close up into one clipped mass.


def drop(x, y):
    """Fall of the approach towards the street, as mesh.save gives it to the ground."""
    return min(0.9, (x - 20.95) * 0.9 / (39.98 - 20.95)) if x > 20.95 and -5 < y < 3 else 0


def sector(x, y):
    """Plants on different sides of the tower are separate meshes. Those out of the
    picture, or behind the glass of the entrance in its reflection, are not drawn."""
    return "east" if x > 13.2 else "south" if y < -12.4 else "west"


def tree_foot(x, y):
    dz = grade.level(x, y) - 0.006 if 14 < x < 20.95 and y > 1.95 else 0
    if -14.39 <= x < -4 and y > 4.425:
        dz = -0.155
    # Trees on the west terrace stand 60 cm above the plaza.
    return (-0.24 if x < -14.39 else -0.12) + dz + terrace_lift(x, y) - drop(x, y)


def shrub_foot(x, y):
    z = -0.228 if x < -14.39 or (x < -4 and y > 4.425) else -0.06
    z += terrace_lift(x, y) - drop(x, y)
    if 14 < x < 20.95 and y > 1.95:
        z += grade.level(x, y) - 0.006
    return z + 0.07 * bank.contains(Point(x, y))


def centreline(band):
    """Longest path through the Voronoi edges of a hedge outline."""
    dense = shapely.segmentize(band, 0.12)
    edges = shapely.voronoi_polygons(MultiPoint(shapely.get_coordinates(dense)), only_edges=True)
    core = band.buffer(-0.12)
    links = defaultdict(dict)
    for line in shapely.get_parts(shapely.line_merge(edges)):
        q = [tuple(np.round(p, 4)) for p in line.coords]
        for a, b in zip(q, q[1:]):
            if a != b and core.covers(shapely.LineString([a, b])):
                links[a][b] = links[b][a] = hypot(a[0] - b[0], a[1] - b[1])

    def farthest(start):
        best, back, queue = {start: 0}, {}, [(0, start)]
        while queue:
            d, p = heapq.heappop(queue)
            for q, step in links[p].items():
                if d + step < best.get(q, 1e9):
                    best[q], back[q] = d + step, p
                    heapq.heappush(queue, (d + step, q))
        end = max(best, key=best.get)
        path = [end]
        while path[-1] != start:
            path.append(back[path[-1]])
        return path

    # The outline may hold together by less than the core: take its largest part.
    seen = max((farthest(p) for p in list(links)[:: max(1, len(links) // 12)]), key=lambda path: shapely.LineString(path).length if len(path) > 1 else 0)
    return shapely.LineString(farthest(seen[0])).simplify(0.05)


def plant_trees(garden, walk, soil, building, paths):
    """`paths` have to stay open below the crowns."""
    rng = random.Random(452)
    u = rng.uniform
    result = []
    for i, (label, count, height, spread, clear, stem, leaf, sprig, habit, rind, forms) in enumerate(species, 1):
        code = "T" + str(i)
        assert len(sites[code]) == count
        free = [flora.tree(10 * i + k, height, spread, clear, stem, sprig, habit, rind) for k in range(forms)]
        kinds, places = [], defaultdict(list)
        for n, (x, y) in enumerate(sites[code]):
            spot = Point(x, y)
            # Beside the tower the crown grows away from the wall.
            walled = building.distance(spot) < 0.42 * spread
            kind = len(free) if walled else n % forms
            size = u(0.95, 1.06)
            scale = (size, size, size * u(0.96, 1.04))
            foot = (x, y, tree_foot(x, y))
            if walled:
                if len(kinds) <= kind:
                    kinds = free + [flora.tree(10 * i + 7, height, spread, clear, stem, sprig, habit, rind, wall=True)]
                turns = [k * pi / 2 + u(-0.08, 0.08) for k in range(4)]
            else:
                kinds = kinds or free
                start = u(0, 2 * pi)
                turns = [start + k * pi / 6 for k in range(12)]
            turn = best_turn(*(form[0] * scale for form in kinds[kind]), (x, y), turns, building, paths)
            tint = (u(0.95, 1.04), 1, u(0.93, 1.04))
            places[kind, sector(x, y)].append((foot, turn, scale, tint))
            result.append((x, y, 0.3 * spread))
            if x >= -14.39 and (x > 20 or not walk.contains(spot)) and not creek_garden.tree_well.contains(spot):
                z = foot[2] + 0.12 + drop(x, y)  # mesh.save lowers this one.
                prism(soil, spot.buffer(0.34, quad_segs=3), -0.09 + z, 0.017 + z, 0.66, underside=False)
        leaves = mat(code + " " + label, "ffffff", 0.62, tex=sprigs.atlas(leaf), mask=True, foliage=True)
        for (kind, _), at in places.items():
            crown, wood = kinds[kind]
            Plant(leaves, crown, at)
            Plant("Bark", wood, [(p, a, s, None) for p, a, s, _ in at])
    return result


def best_turn(points, limbs, foot, turns, building, paths):
    """Turn a crown so that it stays off the building, hangs least over the paths and
    has no limb right in front of the viewer."""
    limbs = limbs[(limbs[:, 2] > 0.8) & (limbs[:, 2] < 4)]
    low = points[:, 2] < 1.95 + 0.12
    outer = np.hypot(points[:, 0], points[:, 1]) > 0.3
    best = (1e9, 0)
    for a in turns:
        c, s = np.cos(a), np.sin(a)
        x, y = foot[0] + c * points[:, 0] - s * points[:, 1], foot[1] + s * points[:, 0] + c * points[:, 1]
        cost = 5 * shapely.contains_xy(building, x[outer], y[outer]).sum()
        cost += shapely.contains_xy(paths, x[low], y[low]).sum()
        for eye, ahead in VIEWS:
            if hypot(foot[0] - eye[0], foot[1] - eye[1]) > 5:
                continue
            x = foot[0] + c * limbs[:, 0] - s * limbs[:, 1] - eye[0]
            y = foot[1] + s * limbs[:, 0] + c * limbs[:, 1] - eye[1]
            far = np.maximum(np.hypot(x, y), 0.2)
            cost += (1 / far**2)[(x * ahead[0] + y * ahead[1]) / far > 0.72].sum()
        best = min(best, (cost, a))
        if not cost:
            break
    return best[1]


def plant_hedges(garden, kept_free, piers):
    rng = random.Random(163)
    u = rng.uniform
    rows, bases = defaultdict(list), []
    for key, outline in beds:
        if key not in ("SOLID", "TALL"):
            continue
        band = Polygon(outline).buffer(0)
        line = centreline(band)
        pitch, girth, high = (0.42, 0.74, TALL) if key == "TALL" else (0.50, 0.94, HEDGE)
        # Out to the ends of the band, half a plant short of them.
        run = shapely.LineString(line.coords)
        n = max(1, round((run.length + 0.2) / pitch))
        row = []
        for k in range(n):
            s = (k + 0.5) / n * run.length
            p, q = run.interpolate(s), run.interpolate(min(run.length, s + 0.15))
            o = run.interpolate(max(0, s - 0.15))
            x, y = p.x + u(-0.03, 0.03), p.y + u(-0.03, 0.03)
            if key == "SOLID":
                x, y = fence.behind(x, y)
            near = piers.distance(Point(x, y))
            if 0 < near < 0.46:
                pier = shapely.ops.nearest_points(piers, Point(x, y))[0]
                x, y = x + (x - pier.x) * (0.46 / near - 1), y + (y - pier.y) * (0.46 / near - 1)
            spot = Point(x, y)
            open_ = not kept_free.contains(spot) and (x >= 20.95 or garden.contains(spot))
            row.append((x, y, atan2(q.y - o.y, q.x - o.x), open_))
        for k, (x, y, along, open_) in enumerate(row):
            if not open_:
                continue
            turn, form = along + pi * rng.randrange(2), rng.randrange(2)
            # The full side of an end faces out of the run.
            for step, out in ((1, 0), (-1, pi)):
                if not (0 <= k + step < n and row[k + step][3]):
                    turn, form = along + out, 2
            s = girth * u(0.96, 1.05)
            place = ((x, y, shrub_foot(x, y)), turn + u(-0.1, 0.1), (s, s, high / HEDGE * u(0.94, 1.04)), (u(0.90, 1.08),) * 3)
            rows[form, sector(x, y)].append(place)
            bases.append((x, y, 0.42))
    columns = [flora.column(3, HEDGE), flora.column(5, HEDGE), flora.column(8, HEDGE, end=True)]
    yew = mat("Planting " + YEW, "ffffff", 0.5, tex=sprigs.atlas("yew"), mask=True, foliage=True)
    for (form, _), at in rows.items():
        Plant(yew, columns[form], at)
    return bases


def plant_beds(garden, clear, hedges):
    rng = random.Random(330)
    u = rng.uniform
    bases, placed = [], []
    used = shapely.Polygon()
    # Away from the rim of the planting only the crowns of the cushions show.
    core = union_all([Polygon(o).buffer(0.02) for _, o in beds]).difference(clear).buffer(-0.40)
    shapely.prepare(core)
    for key, (name, leaf, height) in shrubs.items():
        area = union_all([Polygon(o).buffer(0) for k, o in beds if k == key]).difference(hedges | used)
        used |= area
        area = area.difference(clear)
        shapely.prepare(area)
        rows = defaultdict(list)
        x0, y0, x1, y1 = area.bounds
        for j in range(int((y1 - y0) / (PITCH * 0.87)) + 2):
            for i in range(int((x1 - x0) / PITCH) + 2):
                x = x0 + (i + 0.5 * (j % 2) + u(-0.12, 0.12)) * PITCH
                y = y0 + (j + u(-0.12, 0.12)) * PITCH * 0.87
                spot = Point(x, y)
                if not area.contains(spot):
                    # Edges follow the outline of the bed and not the grid.
                    if area.distance(spot) > 0.45 * PITCH:
                        continue
                    spot = shapely.ops.nearest_points(area, spot)[0]
                    x, y = spot.x, spot.y
                if x < 20.95 and not garden.contains(spot):
                    continue
                if any(hypot(x - a, y - b) < 0.66 * PITCH for a, b in placed[-900:]):
                    continue
                placed.append((x, y))
                s = u(0.94, 1.10)
                swell = 1 + 0.10 * sin(1.9 * x + y) * sin(1.3 * y - x)
                place = ((x, y, shrub_foot(x, y)), u(0, 2 * pi), (s, s, s * swell), (u(0.92, 1.06),) * 3)
                rows[core.contains(spot), sector(x, y)].append(place)
                bases.append((x, y, 0.36))
        if key == "ANSI33":
            # Low planting follows the retained strip between the grille and the pool.
            for j in range(0, 22, 2):
                x, y = -24.32 - 0.57 * max(0, (j - 9) / 12), -2.48 - j * 0.197
                if not rim.buffer(0.10).contains(Point(x, y)):
                    rows[False, sector(x, y)].append(((x, y, terrace_lift(x, y) - 0.23), j, (0.85, 0.85, 1.25), (1, 1, 1)))
        m = mat("Planting " + name, "ffffff", 0.62, tex=sprigs.atlas(leaf), mask=True, foliage=True)
        forms = {inner: flora.cushion(11 if inner else 4, height, inner=inner) for inner in (False, True)}
        for (inner, _), at in rows.items():
            Plant(m, forms[inner], at)
    return bases


def plant(garden, walk, soil, building, columns):
    """Returns the trees and shrubs as circles, for the contact shadows on the ground."""
    mat("Bark", "b09a84", tex="bark")
    building = building | columns
    shapely.prepare(building)
    taken = paving.entry.buffer(0.12) | gates.footprint.buffer(0.12) | keep_clear
    hedges = union_all([Polygon(outline).buffer(0.10) for key, outline in beds if key in ("SOLID", "TALL")])
    paths = walk | creek_garden.trail | creek_garden.path
    result = plant_trees(garden, walk, soil, building, paths)
    bases = plant_hedges(garden, taken | drains.clear[True] | walk.buffer(0.25), columns)
    # No plant over a drain pit, on the entrance stone or in the gates.
    bases += plant_beds(garden, walk.buffer(0.26) | taken.buffer(0.10) | drains.clear[False].buffer(0.10), hedges)
    return result, bases
