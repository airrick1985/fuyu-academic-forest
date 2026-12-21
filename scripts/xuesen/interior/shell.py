"""Walls, floors, doors and the unit mask for the cut storey.

python shell.py : floor.json + cad/plans.json -> shell.json (for Blender), mask.png and shell_check.png in the work folder,
and assets/models/interior-boxes.js for the viewer.

Every surface is listed once, by the room it faces. One storey serves all of them, in groups the viewer switches:
    a8        A8 with its work balcony, on every floor
    front8    A8's balconies, the outside of its walls and the piers and column it has, from 2F
    main      A5, A6, A7 and the core, from 2F
    upper     A1, A2, A3, from 3F
    terrace2  the terraces of A5, A6 and A7 on 2F     terrace3  those of A1, A2 and A3 on 3F
    void2     2F above the lobby, where A1 to A3 stand from 3F
    ground    1F: the public rooms, A8's garden terrace, the outside of its walls and the wall it has there alone
The facade, balcony slabs, railings, frames and glass stay with the exterior model.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import LineString, Point, Polygon, box, unary_union
from shapely.geometry.polygon import orient
from shapely.prepared import prep

sys.path.insert(0, str(Path.home() / '.claude/skills/showroom-3d/scripts'))
import extract as kit                                      # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exterior                                            # noqa: E402

root = Path(__file__).resolve().parents[3]
work = root / 'ignore/xuesen-interior'
F = json.loads((work / 'floor.json').read_text())
P = json.loads((work / 'cad/plans.json').read_text())['floors']
CUT = F['cut']
SKIN = .012                                                # Stands clear of the faces of the exterior model
UPPER, LOW = ('A1', 'A2', 'A3'), ('A5', 'A6', 'A7')
PLANKS = {'A1': 90, 'A2': 90, 'A3': 0, 'A5': 0, 'A6': 90, 'A7': 0, 'A8': 0}
poly = lambda r: Polygon(r['outer'], r['holes']).buffer(0)
join = lambda rs: unary_union([poly(r) for r in rs])
parts = kit.polys_of
tidy = lambda g, d=.004: g.buffer(d, join_style=2).buffer(-d, join_style=2)
mine = lambda n: 'a8' if n == 'A8' else 'upper' if n in UPPER else 'main'


def ring(p):
    f = lambda c: [[round(x, 4), round(y, 4)] for x, y in c.coords[:-1]]
    return {'outer': f(p.exterior), 'holes': [f(i) for i in p.interiors]}


def rings(g, least=.002):
    return [ring(p) for p in parts(kit.clean(g, .001)) if p.area > least]


def whole(p):
    """A polygon cut through its holes until no piece has one. Blender fills some floors with holes wrongly."""
    if not p.interiors:
        return [p]
    x0, y0, x1, y1 = p.bounds
    x = p.interiors[0].centroid.x
    sides = (box(x0 - 1, y0 - 1, x, y1 + 1), box(x, y0 - 1, x1 + 1, y1 + 1))
    return [q for side in sides for g in parts(p.intersection(side)) if g.geom_type == 'Polygon' and g.area > 1e-5 for q in whole(g)]


def solid(name):
    return tidy(unary_union([poly(r) for rs in P[name]['solid'].values() for r in rs]))


# The 5/21 standard floor of scripts/xuesen/build.py: what the exterior model takes for indoors.
OUTLINE = Polygon([
    (-14.44, -13.43), (-7.95, -13.43), (-7.95, -11.86), (-3.2, -11.86), (-3.2, -10.58), (-0.8525, -10.58), (-0.8525, -12.49), (14.03, -12.49),
    (14.03, -6.62), (11.35, -6.62), (11.35, -1.80), (13.27, -1.80), (13.27, 4.42), (12.05, 4.42), (12.05, 6.83), (14.38, 6.83), (14.38, 13.32),
    (-3.45, 13.32), (-3.45, 6.83), (-1.35, 6.83), (-1.35, 4.39), (-1.35, 2.2), (-2.83, 2.2), (-2.83, -2.59), (-5.44, -2.59), (-5.44, 2.1),
    (-7.95, 2.1), (-7.95, 4.42), (-14.44, 4.42)])

units = {n: {k: join(u[k]) for k in ('wood', 'bath', 'deck', 'walls')} for n, u in F['units'].items()}
hull = {n: Polygon(max(parts(tidy(unary_union(list(u.values())), .4)), key=lambda g: g.area).exterior) for n, u in units.items()}
# A3's balcony is tiled as far as its side parapet and the one in front (sales plan, build.py). The furniture drawing
# stops the hatch 35 cm short of the first. The outline of the home stays as drawn.
drawn = {n: u['deck'] for n, u in units.items()}
units['A3']['deck'] = units['A3']['deck'].union(box(11.40, -.95, 13.1375, 1.47)).difference(units['A3']['walls'])
homes = unary_union([unary_union([u['wood'], u['bath'], u['deck']]) for u in units.values()]).buffer(.02)
std = solid('4-10F')
walls = tidy(unary_union([std.difference(unary_union(list(hull.values())).buffer(.01)), *[u['walls'] for u in units.values()]]))
# Parapet ends between a service balcony and its light well. The furniture drawings outline them like walls, the sales
# plans draw them as the low parapet they are, and the terrace plans of 2F and 3F have nothing there. A1, A2, A3, A5, A6, A7.
STUBS = [(-1.19, 4.43, -0.99, 5.09), (11.92, 4.43, 12.12, 5.09), (11.37, -1.12, 12.38, -0.93), (11.10, -4.99, 11.29, -4.34),
         (-0.17, -11.60, 0.02, -10.94), (-6.21, -11.15, -5.55, -10.95)]
print('parapet ends removed', [round(walls.intersection(box(*b)).area, 3) for b in STUBS], 'm2')
walls = walls.difference(unary_union([box(*b) for b in STUBS]))
walls = unary_union([g for g in parts(walls) if g.area > .002])
ZONE = {'upper': unary_union([hull[n] for n in UPPER]).buffer(.05, join_style=2), 'a8': hull['A8'].buffer(.05, join_style=2)}
print('2F walls beside the void differ by', round(solid('2F').symmetric_difference(std).difference(ZONE['upper'].buffer(.3)).area, 2), 'm2')

# ---- Private terraces: the floor of each light well on the lowest storey its stack reaches (2F and 3F plans, 露台).
# Each runs on from the service balcony beside it, with nothing between the two.
TERRACE = {
    'A1': (3, [(-3.43, 4.42, -1.02, 6.83)]), 'A2': (3, [(11.95, 4.42, 14.35, 6.83)]),
    'A3': (3, [(11.36, -4.175, 14.84, 4.275)]),
    'A5': (2, [(11.12, -6.62, 14.64, -4.32)]), 'A6': (2, [(-3.2, -12.35, 0.0, -10.58)]), 'A7': (2, [(-7.79, -13.43, -5.54, -10.98)]),
}
firm = walls.buffer(.02, join_style=2)
terrace = {n: (level, unary_union([box(*b) for b in bs]).difference(unary_union([firm, homes])).buffer(-.02).buffer(.02, join_style=2))
           for n, (level, bs) in TERRACE.items()}
terrace = {n: (level, unary_union([p for p in parts(g) if p.area > .6])) for n, (level, g) in terrace.items()}

# ---- Core: what the walls leave of the outline. Lifts and pipe shafts are cut out of it.
lines = lambda name, layer: [LineString(q) for q in P[name]['lines'].get(layer, [])]
cars = lines('4-10F', '電梯')
middle = unary_union(cars).centroid.x
lifts = [max(parts(unary_union([q for q in cars if (q.centroid.x < middle) == left]).envelope.buffer(.1, join_style=2).difference(firm)), key=lambda g: g.area)
         for left in (True, False)]
lifts = [g.buffer(-.06).buffer(.06, join_style=2) for g in lifts]
plugs = unary_union([kit.opening_rect(o, extra=.02, grow=.0) for u in F['units'].values() for o in u['openings']])
rest = OUTLINE.buffer(.3, join_style=2).difference(unary_union([firm, homes, plugs, *lifts, *[t for _, t in terrace.values()]])).buffer(-.04).buffer(.04, join_style=2)
core = unary_union([g for g in parts(rest) if g.area > 20 and g.intersects(Point(0, -3.5).buffer(.3))])
core = core.intersection(OUTLINE.buffer(.02))
print('core', round(core.area, 1), 'm2, lifts', [[round(v, 2) for v in g.bounds] for g in lifts])

# ---- Openings
gaps, doors, sills, tracks, windows, glazing, heads = [], [], [], [], [], [], []
TALL = 3.                                                  # The full height of the walls, up to the slab of a 3.2 m storey, less the 6 cm the viewer lifts this model
BEAM = 2.335                                               # Where the exterior model is cut then: right under its beams, 2.40 m over its own floor
HEAD = {'entry': 2.3, 'room': 2.3, 'bath': 2.2, 'deck': 2.2}      # B601: FD1, D1, D2, D3
for n, u in F['units'].items():
    for o in u['openings']:
        r = kit.opening_rect(o, extra=.03, grow=.004)
        if o['kind'] == 'window':
            gaps.append((n, 'window', r, o['sill']))
            if o['sill'] <= .2:                             # Sliding doors on to a balcony
                tracks.append((n, r))
            if o['sill'] > .2:
                assert o['sill'] < CUT - .1, (n, o['tag'], 'has its sill at the cut and would be a solid wall')
                sills.append(dict(unit=n, a=o['a'], b=o['b'], n=o['n'], thick=o['thick'], z=o['sill']))
            # The bathroom windows, and W5 beside them on the service balconies, where the exterior model gives way.
            # The others are in the facade, with the panes that the exterior model has there.
            if o['tag'] in ('W5', 'W6', 'W7', 'W8'):
                windows.append(dict(unit=n, a=o['a'], b=o['b'], n=o['n'], thick=o['thick'], z=o['sill'], tag=o['tag'], group=mine(n)))
            else:
                glazing.append(dict(unit=n, a=o['a'], b=o['b'], n=o['n'], group=mine(n), door=o['sill'] <= .2))
            # Heads at 2.40 m. Frames of the exterior model stand 6 cm lower than this one.
            own = o['tag'] in ('W5', 'W6', 'W7', 'W8')
            heads.append(dict(unit=n, a=o['a'], b=o['b'], n=o['n'], thick=o['thick'], own=own, z=2.4 if own else 2.34))
            continue
        kind = {'entry': 'entry', 'balcony': 'deck', 'room': 'room'}.get(o['style'], 'bath')
        doors.append(dict(unit=n, hinge=o[o['hinge']], other=o['b' if o['hinge'] == 'a' else 'a'], swing=o['swing'], thick=o['thick'], kind=kind, sill=ring(r)))
        gaps.append((n, 'door', r, 0))
        heads.append(dict(unit=n, a=o['a'], b=o['b'], n=None, thick=o['thick'], own=True, z=HEAD[kind]))
print('doors', {k: sum(d['kind'] == k for d in doors) for k in ('entry', 'deck', 'room', 'bath')}, 'windows', len(sills), 'with frames', [(w['unit'], w['tag']) for w in windows])

grown = tidy(walls.buffer(SKIN, join_style=2), .001)
open_gaps = unary_union([g[2] for g in gaps])

# Bathroom finish follows the basin: rectangular in the master bath.
baths = []
for n, u in F['units'].items():
    for p in parts(tidy(units[n]['bath'], .035)):
        kinds = {it['kind'] for it in u['furniture'] if it['kind'].startswith('basin') and p.contains(Point(it['x'], it['y']))}
        baths.append((n, p, 'm' if 'basin_rect' in kinds else 's'))

# Zone -> finish of the walls around it and the group they show with.
zones = [(g, f'bath_{k}', mine(n)) for n, g, k in baths]
zones += [(units[n]['wood'], 'paint', mine(n)) for n in units]
zones += [(core, 'lobby', 'main'), (unary_union(lifts), 'lift', 'main')]
zones += [(units[n]['deck'], 'facade', 'front8' if n == 'A8' and g.centroid.x < -14 else mine(n)) for n in units for g in parts(units[n]['deck'])]
zones = [(prep(g.buffer(.02)), f, group) for g, f, group in zones]
# An opening on to a balcony is finished like the wall outside for the outer half of its depth.
open_air = unary_union([u['deck'] for u in units.values()])
depth = lambda r: min(math.dist(a, b) for a, b in zip(r.minimum_rotated_rectangle.exterior.coords, r.minimum_rotated_rectangle.exterior.coords[1:]))
tiled, reveals = [], [(prep(q[2]), q[0], depth(q[2]) / 2) for q in gaps]


def finish(p):
    for g, name, group in zones:
        if g.contains(p):
            return name, group
    for g, name, group, mid, nn, thick in tiled:
        if g.contains(p):                                   # As far as the window frame. Past it lies the wall outside
            return 'facade' if (np.array(p.coords[0]) - mid) @ nn > thick / 6 else name, group
    for g, n, half in reveals:
        if g.contains(p):
            return 'facade' if open_air.distance(p) < half else 'reveal', mine(n)
    return None


# Below a window the wall keeps the finish of its room, and bathroom tiles turn into the opening.
for w, (n, _, r, _) in zip(sills, [g for g in gaps if g[1] == 'window' and g[3] > .2]):
    mid, nn = (np.array(w['a']) + w['b']) / 2, np.array(w['n'])
    w['f'] = finish(Point(mid - nn * (w['thick'] / 2 + .08)))[0]
    if w['f'].startswith('bath'):
        tiled.append((prep(r), w['f'], mine(n), mid, nn, w['thick']))
    # On a balcony the exterior model gives way to this one (FACES below), so the wall under the window needs its outer face.
    w['deck'] = (finish(Point(mid + nn * (w['thick'] / 2 + .08))) or [''])[0] == 'facade'


def faces_of(solid_, pick, step=.05):
    """Runs of one finish along the outline of the walls. `pick` names the finish seen from a point in front."""
    out = []
    for pg in parts(solid_):
        pg = orient(pg)
        for r in [pg.exterior, *pg.interiors]:
            c = list(r.coords)
            for (x0, y0), (x1, y1) in zip(c, c[1:]):
                L = math.hypot(x1 - x0, y1 - y0)
                if L < .001:                               # Steps of a few mm count: light comes through them
                    continue
                dx, dy = (x1 - x0) / L, (y1 - y0) / L
                m = max(1, round(L / step))
                run = None
                for i in range(m):
                    t = (i + .5) / m * L
                    f = pick(Point(x0 + dx * t + dy * .035, y0 + dy * t - dx * .035))      # Right-hand side is outside
                    if run and run[2] == f:
                        run[1] = (i + 1) / m * L
                    else:
                        run and out.append(run)
                        run = [i / m * L, (i + 1) / m * L, f, x0, y0, dx, dy]
                out.append(run)
    return [dict(a=[round(x + dx * s, 4), round(y + dy * s, 4)], b=[round(x + dx * e, 4), round(y + dy * e, 4)], f=f[0], group=f[1])
            for s, e, f, x, y, dx, dy in out if f]


faces = faces_of(grown, finish)

# ---- Floors never overlap: thresholds first, then tiles, then planks.
taken = []


def floor(g, mat, unit, group, rot=0, **more):
    g = g.difference(unary_union(taken)) if taken else g
    taken.append(g)
    return dict(polys=[ring(q) for p in parts(kit.clean(g, .001)) if p.area > .002 for q in whole(p)], mat=mat, unit=unit, group=group, rot=rot, **more)


floors = []
for d in doors:
    if d['kind'] != 'room':
        floors.append(floor(poly(d['sill']), 'threshold', d['unit'], mine(d['unit'])))
for n, r in tracks:
    floors.append(floor(r, 'threshold', n, mine(n)))
for n, g, k in baths:
    floors.append(floor(g.buffer(.06, join_style=2), 'tile_bath', n, mine(n)))
decks = {}
BEYOND = box(-7.9, 2.12, -5.5, 2.3)                         # The plan has A8's service balcony end 4 cm outside its parapet
for n in units:
    for g in parts(units[n]['deck'].buffer(.03, join_style=2).difference(walls).difference(BEYOND)):
        floors.append(floor(g, 'tile_deck', n, 'front8' if n == 'A8' else mine(n)))     # 1F has its terrace there
        decks.setdefault(n, []).append(taken[-1])
for n in units:
    g = unary_union([units[n]['wood'].buffer(.07, join_style=2), *[q[2] for q in gaps if q[0] == n and q[1] == 'door']])
    floors.append(floor(g, 'wood', n, mine(n), PLANKS[n]))
floors.append(floor(core.buffer(.05, join_style=2).difference(unary_union(lifts).buffer(.02)), 'lobby', '', 'main'))
lift_floor = [rings(g.buffer(.02)) for g in lifts]
terraces = []
for n, (level, g) in terrace.items():
    g = g.buffer(.03, join_style=2).difference(unary_union([walls, *taken]))
    near = min(decks[n], key=lambda p: p.distance(g))       # Joints run on from the balcony beside it
    terraces.append(dict(polys=rings(g), mat='tile_deck', unit=n, floor=level, start=list(near.bounds[:2])))
    print(n, 'terrace', level, 'F', round(g.area, 1), 'm2')

# Stair treads of the two open stairs, drawn on the floor as in the plans.
treads = [list(map(list, q.coords)) for q in lines('4-10F', '樓梯') if core.buffer(.05).contains(q) and .8 < q.length < 1.6 and len(q.coords) == 2]

# Shafts inside the walls get a lid just below the cut.
inside = unary_union([grown, core, *lifts, homes, *[t for _, t in terrace.values()], open_gaps]).buffer(.03)
lids = [p.buffer(.05, join_style=2) for p in parts(unary_union([Polygon(q.exterior) for q in parts(grown)]).difference(inside)) if .05 < p.area < 1.3]
lids += [p.buffer(.03, join_style=2) for p in parts(rest) if .05 < p.area < 1.3 and OUTLINE.contains(p.centroid)]
lids = unary_union(lids)

# ---- 2F: the lobby rises through the storey where A1 to A3 stand above.
two = solid('2F')
# Up to the walls of the floors above, which have the doors of A1 to A3 where 2F has wall, and round corners that the homes leave out.
caps2 = two.intersection(ZONE['upper'].buffer(1.2, join_style=2).buffer(-.7, join_style=2).union(box(14, -4.3, 15.6, 5))).difference(unary_union([grown.difference(ZONE['upper']), ZONE['a8']]).buffer(.002, join_style=2))
caps2 = tidy(unary_union([g for g in parts(caps2.buffer(-.012, join_style=2).buffer(.012, join_style=2)) if g.area > .004]).buffer(SKIN, join_style=2), .001)
bars = unary_union([q.buffer(.03) for k in ('WINDOW', '陽台-女兒牆') for q in lines('2F', k)])
# The balconies and the terrace of A1 to A3 start on 3F. Below them the void goes on to the outer walls and the entrance.
rise = unary_union([Polygon(g.exterior) for g in parts(unary_union([two, bars]).buffer(.02, join_style=2))])
free = rise.difference(unary_union([two.buffer(.02), bars]))
names = [Point(p) for t, p in P['2F']['texts'] if t == '挑空']
void = unary_union([g for g in parts(free) if any(g.contains(p) for p in names)]).intersection(rise)
void = unary_union([Polygon(g.exterior) for g in parts(void.buffer(-.05).buffer(.05, join_style=2))])
crosses = []
for g in parts(void):
    if g.area > 6:
        x0, y0, x1, y1 = g.buffer(-.1).bounds
        for a, b in (((x0, y0), (x1, y1)), ((x0, y1), (x1, y0))):
            cut = LineString([a, b]).intersection(g.buffer(-.1))
            crosses += [list(map(list, s.coords)) for s in getattr(cut, 'geoms', [cut]) if s.geom_type == 'LineString' and s.length > .5]
# The corridor is wider on 2F, where the entrance walls of A1 to A3 are missing.
wide = unary_union([g for g in parts(ZONE['upper'].difference(unary_union([two.buffer(.02), void.buffer(.05)])).buffer(-.03).buffer(.03, join_style=2))
                    if g.area > 1 and g.distance(core) < .3])
seen = prep(unary_union([void, wide]).buffer(.03))
faces2 = faces_of(caps2, lambda p: ('lobby', 'void2') if seen.contains(p) else None, .1)
print('2F void', round(void.area, 1), 'm2 in', len(parts(void)), 'parts, walls', round(caps2.area, 1), 'm2')

# ---- 1F: lobby, lounge, gym and offices around A8, as far as their outer walls. Their floor carries the furnished
# plan of the sales drawings (textures.py). The driveway under A1 and A2 keeps the ramp of the exterior model.
GROUND = Polygon([(-14.85, -13.3), (14.1, -13.3), (14.1, 8.2), (11.6, 8.2), (6.0, 5.65), (5.0, 5.3), (-2.85, 5.3), (-2.85, -2.55), (-5.45, -2.55),
                  (-5.45, -4.6), (-14.85, -4.6)])
RAMP = box(-3.95, 5.2, 14.1, 13.4)
one = solid('1F')
caps1 = tidy(one.intersection(unary_union([GROUND, RAMP]).buffer(.35, join_style=2)).difference(ZONE['a8']).buffer(SKIN, join_style=2), .001)
ground = GROUND.difference(unary_union([caps1, hull['A8'].buffer(SKIN, join_style=2)])).buffer(-.01).buffer(.01, join_style=2)
public, apart, drive = prep(ground.buffer(.03)), prep(ZONE['a8'].buffer(.03)), prep(RAMP.difference(GROUND))
# The furnished plan reaches a little past the walls beside the driveway. A strip of it under 60 cm wide at its edge is
# outdoors, and the wall behind it is an outer one.
rim = GROUND.exterior.buffer(.02)
strips = [g for g in parts(ground.difference(ground.buffer(-.3).buffer(.33, join_style=2))) if g.intersection(rim).area > .02]   # Along 50 cm of the edge
print('1F floor outside the walls', [[round(v, 2) for v in g.bounds] for g in strips])
outside1 = prep(unary_union(strips).buffer(.03))
faces1 = faces_of(caps1, lambda p: ('lobby', 'ground') if public.contains(p) and not outside1.contains(p) else None if apart.contains(p) else ('facade', 'ground'), .1)
print('1F walls', round(caps1.area, 1), 'm2, public floor', round(ground.area, 1), 'm2,', len(faces1), 'wall faces')

# ---- Walls that face a balcony or the street take the finish of the exterior model beside them (exterior.py): dark
# tile for most, ivory tile on the piers, stone and bronze at the entrance. Measured on 8F, and on 1F for the podium.
STOREY = 26.6                                              # 8F in build.py
clad = exterior.Cladding()
clad_tally = {}


def cladded(fs, level):
    out = []
    for f in fs:
        if f['f'] != 'facade':
            out.append(f)
            continue
        for a, b, part, name in clad.split(f['a'], f['b'], level):
            out.append(dict(a=a, b=b, f=part, group=f['group']))
            key = ('1F' if level == 0 else 'storey', part, name or 'nothing near')
            clad_tally[key] = clad_tally.get(key, 0) + math.dist(a, b)
    return out


faces, faces1 = cladded(faces, STOREY), cladded(faces1, 0)
for w in sills:
    if w.pop('deck'):
        a, b, nn = np.array(w['a']), np.array(w['b']), np.array(w['n'])
        if (b - a)[1] * nn[0] - (b - a)[0] * nn[1] < 0:      # Seen from the balcony
            a, b = b, a
        off = nn * (w['thick'] / 2 + SKIN)
        w['outer'] = [[p, q, part] for p, q, part, _ in clad.split(a + off, b + off, STOREY)]
print('cladding', {' / '.join(k): round(v, 2) for k, v in sorted(clad_tally.items())}, 'm,', sum('outer' in w for w in sills), 'window walls on balconies')

# ---- A8 on 1F (1F plan). Its east wall runs on beside the passage to the end of the garden terrace. The column in the
# service balcony, the parapet across it and the piers outside the windows start on 2F.
FROM2 = unary_union([box(*b) for b in ((-6.26, -.0415, -5.5455, .30), (-6.26, 1.94, -5.5455, 2.16), (-10.64, 4.4335, -10.12, 5.26), (-8.57, 4.4335, -7.90, 5.26),
                                       (-15.37, 1.44, -14.4454, 1.96), (-15.37, -.74, -14.4454, -.07))])
EAST1 = box(-5.5455, 2.13, -5.3714, 5.7895)
home = grown.intersection(ZONE['a8']).difference(ZONE['upper'])
crisp = lambda g: g.buffer(-.003, join_style=2).buffer(.003, join_style=2)      # Off with slivers along a shared edge
piers8 = unary_union([g for g in parts(crisp(home.intersection(FROM2))) if g.area > .01])
home = crisp(home.difference(FROM2))
walls8 = unary_union([home, EAST1]).buffer(.0005, join_style=2).buffer(-.0005, join_style=2)
print('A8 from 2F only', round(piers8.area, 2), 'm2, on 1F only', round(EAST1.difference(home).area, 2), 'm2')


def share(f):
    """A face of A8 by the floors its wall stands on: pieces on a wall that starts on 2F go to front8."""
    a, b = np.array(f['a']), np.array(f['b'])
    m, run = max(1, round(math.dist(a, b) / .02)), []
    for i in range(m):
        g = 'a8' if walls8.boundary.distance(Point(a + (b - a) * (i + .5) / m)) < .006 else 'front8'
        if run and run[-1][2] == g:
            run[-1][1] = i + 1
        else:
            run.append([i, i + 1, g])
    return [dict(f, a=(a + (b - a) * i / m).round(4).tolist(), b=(a + (b - a) * j / m).round(4).tolist(), group=g) for i, j, g in run]


def outside(f):
    """Outer faces of A8 are listed twice, for 1F (close() below) and for the floors above. The two differ in length and in
    the light they get, and a wall made of pieces from two groups shows hairlines. The sides of openings stay shared."""
    a, b = np.array(f['a']), np.array(f['b'])
    d = (b - a) / math.dist(a, b)
    return f['f'].startswith('facade') and not open_gaps.buffer(.02).contains(Point((a + b) / 2 + np.array([d[1], -d[0]]) * .035))


faces = [q for f in faces for q in ([dict(f, group='front8')] if f['group'] == 'a8' and outside(f) else share(f) if f['group'] == 'a8' else [f])]

caps = {
    'main': grown.difference(unary_union(list(ZONE.values()))), 'upper': grown.intersection(ZONE['upper']),
    'a8': home, 'front8': piers8, 'void2': caps2, 'ground': unary_union([caps1, EAST1.difference(home)]),
}
# The garden terrace of A8 on 1F, in an L from the kitchen door to the closet beside the corner pier, behind a 1.20 m wall
# topped with dark tile (build.py). The tiles run on from the service balcony.
yard1 = unary_union([box(-7.8, -.05, -5.5, 5.625), box(-12.8875, 4.4, -7.7, 5.625)]).difference(walls8)
back = next(g for g in decks['A8'] if g.centroid.x > -14)
yard1 = yard1.difference(unary_union([g for g in taken if not any(g is d for d in decks['A8'])]))      # Over the balcony, which starts on 2F
floors.append(dict(polys=[ring(q) for p in parts(kit.clean(yard1, .001)) if p.area > .002 for q in whole(p)], mat='tile_deck', unit='A8', group='ground', rot=0,
                   start=list(back.bounds[:2])))
rims = [[-13.0375, 5.625, -5.5455, 5.775], [-13.0375, 5.2835, -12.8875, 5.625]]
gx0, gy0, gx1, gy1 = GROUND.bounds
# The furnished plan stops at the walls: outdoors, the passage to D9 has its own floor in the exterior model, and the strips
# beside the driveway are the tops of walls down there.
plan1 = ground.difference(unary_union([box(-5.45, -2.585, -2.83, 4.43), *[g.buffer(.002, join_style=2) for g in strips]])).buffer(-.004).buffer(.004, join_style=2)
floors.append(dict(polys=[ring(q) for g in strips for q in whole(g)], mat='cap', unit='', group='ground', rot=0))
plan1 = plan1.difference(unary_union([poly(d['sill']) for d in doors if d['unit'] == 'A8']))       # Two floors at one height flicker
floors.append(dict(polys=[ring(q) for p in parts(plan1) for q in whole(p)], mat='ground', unit='', group='ground', rot=0, origin=[gx0, gy0], size=[gx1 - gx0, gy1 - gy0]))
floors.append(dict(polys=rings(wide.buffer(.05, join_style=2).difference(unary_union([caps2, core.buffer(.05, join_style=2)]))), mat='lobby', unit='', group='void2', rot=0))
# ---- Where the exterior model is hidden under the cut: indoors, as it sees it. Its core is a solid block whose sides
# would stand in the rooms. Balconies keep their parapets and glass. Written to assets/models/interior-boxes.js.
def boxes(region):
    """Rectangles that fill a region whose edges follow the axes, as x0, x1, y0, y1."""
    xs, ys = (sorted({round(c[k], 3) for g in parts(region) for q in (g.exterior, *g.interiors) for c in q.coords}) for k in (0, 1))
    assert len(xs) * len(ys) < 40000, (len(xs), len(ys))
    rows = []
    for y0, y1 in zip(ys, ys[1:]):
        for x0, x1 in zip(xs, xs[1:]):
            if region.contains(Point((x0 + x1) / 2, (y0 + y1) / 2)):
                last = next((r for r in rows if r[1] == x0 and r[2] == y0 and r[3] == y1), None)
                if last:
                    last[1] = x1
                else:
                    rows.append([x0, x1, y0, y1])
    merged = []
    for r in rows:                                          # Rows with the same span join into one
        last = next((q for q in merged if q[0] == r[0] and q[1] == r[1] and q[3] == r[2]), None)
        if last:
            last[3] = r[3]
        else:
            merged.append(list(r))
    assert abs(sum((r[1] - r[0]) * (r[3] - r[2]) for r in merged) - region.area) < .01
    merged = [r for r in merged if min(r[1] - r[0], r[3] - r[2]) > .06]
    return merged


# The parapet and the railing at the side of A3's balcony (build.py) stand past the deck as drawn, beside the pier.
# The pier ends 16 cm short of the exterior's on that side, so the rest of it stays too.
PARAPETS = [(11.72, -1.12, 13.31, -.93), (11.36, -1.1, 11.73, -.93)]
keep = unary_union([box(*g.bounds).buffer(.2, join_style=2) for g in drawn.values() for g in parts(g)] + [box(*b) for b in PARAPETS])
hidden = OUTLINE.buffer(-.03, join_style=2).difference(keep)
indoors = boxes(hidden)
# The walls round the service balconies, as build.py has them: face x or y, the way it faces into the balcony, and
# its span. Their doors and windows are this model's under the cut, so the exterior's go from 13 cm over the deck to
# 20 cm into the wall, 2 cm short of the parapets and railings, which stay. A6's DW3 is not in this model, so the
# exterior's stays.
FACES = [
    ('x', -.0025, 1, -10.905, -10.575), ('x', 2.5375, -1, -12.33, -10.575), ('y', -10.58, -1, 0, .535), ('y', -10.58, -1, 2.035, 2.5375),  # A6, either side of DW3
    ('y', -8.95, -1, -7.7875, -6.2375), ('y', -9.25, -1, -6.2375, -5.5375), ('x', -6.2375, -1, -9.25, -8.95),  # A7
    ('x', -5.5375, -1, -10.96, -9.25), ('x', -7.7875, 1, -10.96, -8.95),
    ('y', -.05, 1, -7.7875, -6.2375), ('y', .25, 1, -6.2375, -5.5375), ('x', -6.2375, -1, -.05, .25),  # A8
    ('x', -5.5375, -1, .25, 1.96), ('x', -7.7875, 1, -.05, 1.96),
    ('y', -6.575, 1, 9.3625, 11.1025), ('x', 9.3625, 1, -6.575, -5.875), ('y', -5.875, 1, 9.1625, 9.3625),  # A5
    ('x', 9.1625, 1, -5.875, -4.325), ('y', -4.325, -1, 9.1625, 11.1025),
    ('y', 4.425, 1, -.9975, .6125), ('x', .6125, -1, 4.425, 5.125), ('y', 5.125, 1, .6125, 1.0125),  # A1
    ('x', 1.0125, -1, 5.125, 6.675), ('y', 6.675, -1, -.9975, 1.0125),
    ('y', 4.425, 1, 10.3125, 11.9225), ('x', 10.3125, 1, 4.425, 5.125), ('y', 5.125, 1, 9.9125, 10.3125),  # A2
    ('x', 9.9125, 1, 5.125, 6.675), ('y', 6.675, -1, 9.9125, 11.9225),
]
# The bathroom walls run on from there into the light wells: past the end of the parapet, to the corner of the tower. A wall
# made of pieces from both models changes tone where they meet, and the frames of the exterior's windows would end at the cut.
WELLS = [('y', 6.675, -1, -3.47, -1.1675, -.9975), ('y', 6.675, -1, 14.41, 12.0925, 11.9225),  # A1, A2: corner, parapet
         ('x', -7.7875, 1, -13.45, -11.13, -10.96), ('x', -7.7875, 1, 4.45, 2.13, 1.96)]  # A7, A8
over = []                                                  # Above the parapets only: their ends stay, the window beside them goes
for axis, p, way, corner, end, start in WELLS:
    FACES.append((axis, p, way, *sorted((corner, end))))
    a, b = sorted((end, start))
    behind_, front_ = sorted((p - .2 * way, p + .02 * way)), sorted((p, p + .13 * way))
    indoors.append([*behind_, a, b] if axis == 'x' else [a, b, *behind_])
    over.append([*front_, a, b] if axis == 'x' else [a, b, *front_])
for axis, p, way, a, b in FACES:
    c0, c1 = sorted((p - .2 * way, p + .13 * way))
    indoors.append([c0, c1, a, b] if axis == 'x' else [a, b, c0, c1])
# Rooms that stand out past the outline: A5's master bath, between the corner pier and the bronze fin. The exterior model
# has both as solid blocks that run back through it. Cut to the middle of its walls, which leaves the facade. From 2F
# only, as on 1F the pier stands free in the garden.
bays = unary_union([unary_union([units[n]['wood'], units[n]['bath']]).buffer(.05, join_style=2) for n in units]).difference(OUTLINE.buffer(-.03, join_style=2))
bays = [[round(v, 3) for v in (x0, x1, y0, y1)] for x0, y0, x1, y1 in (tidy(g, .03).bounds for g in parts(bays) if not g.buffer(-.1).is_empty)]
# The inner faces of the piers stand up to 10 cm inside the outline, so each bay reaches 12 cm further in on that side.
for b in bays:
    x0, x1, y0, y1 = b
    for k, strip in enumerate((box(x0 - .12, y0, x0, y1), box(x1, y0, x1 + .12, y1), box(x0, y0 - .12, x1, y0), box(x0, y1, x1, y1 + .12))):
        if OUTLINE.contains(strip):
            b[k] = round(b[k] + (.12 if k % 2 else -.12), 3)
print('rooms past the outline', bays)
# 1F reaches further than the tower above it, and has rooms where the balconies of the other floors are.
# The sloping wall of the office is taken by the rectangle around it.
yard = unary_union([box(*g.bounds).buffer(.2, join_style=2) for g in parts(units['A8']['deck'])])
home8 = unary_union([box(*g.bounds) for g in parts(ZONE['a8'])])
# On 2F the exterior model has what stands on 3F go down through the void.
indoors2 = [[round(v, 3) for v in (g.bounds[0], g.bounds[2], g.bounds[1], g.bounds[3])]
            for g in parts(void.buffer(.06, join_style=2).difference(hidden).buffer(-.03, join_style=2).buffer(.03, join_style=2)) if g.area > .03]
print('2F void past the block', indoors2)
indoors1 = boxes(unary_union([box(-14.9, -13.4, 14.1, -4.6), box(-5.45, -4.6, 14.1, -2.55), box(-2.85, -2.55, 14.1, 5.3), box(5.0, 5.3, 14.1, 8.2), RAMP]).difference(unary_union([hidden, yard, home8]).buffer(.002, join_style=2)).difference(box(-2.86, -2.63, -2.78, -2.55)))   # Beside W9
# A8's terrace: this model has the walls round it, the low one and the one along the passage. A wall made of pieces from
# both models shows hairlines, so the exterior's go in full, on both sides.
indoors1 += [[-13.06, -5.37, 5.29, 5.8], [-12.9, -5.37, 4.47, 5.3], [-7.76, -5.37, 4.38, 4.47],
             [-6.24, -5.33, -.25, .08], [-5.6, -5.33, -2.6, 4.5], [-7.91, -7.66, 1.9, 4.47],
             [-13.06, -12.86, 4.44, 5.26]]                  # The end of its low wall runs on inside the side of the closet, and its coping shows through
rows = lambda rs: ''.join('    [' + ', '.join(f'{v:.2f}'.rstrip('0').rstrip('.') for v in r) + '],\n' for r in rs)
# Windows of the facade. In the exterior model they are glued on to the wall, with a black board behind the panes: nothing to
# look or shine through. On the open storey this model has them, so there the wall gives way, with all that is on it.
glazed = []
for w in glazing:
    panes, w['out'] = clad.panes(w['a'], w['b'], w['n'], STOREY)
    w['panes'] = [[p[0], p[1], round(p[2] - .06, 3), round(p[3] - .06, 3)] for p in panes]
    a, b, n = (np.array(w[k], float) for k in 'abn')
    d = (b - a) / math.dist(a, b)
    row = []
    for more in (.04, -.022):                               # The window with its sill, and the hole behind its frame
        q = np.array([a - d * more + n * (w['out'] - .08), b + d * more + n * (w['out'] + .11)])
        row += [q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max()]
    glazed.append([*row, {'A1': 3, 'A2': 3, 'A3': 3, 'A8': 1}.get(w['unit'], 2), int(w['door'])])
print('windows of the facade', len(glazed), 'panes', sum(len(w['panes']) for w in glazing))
(root / 'assets/models/interior-boxes.js').write_text(f"""// Written by scripts/xuesen/interior/shell.py. Plan metres as x0, x1, y0, y1.
// Indoors as the exterior model has it: one solid block, whose sides and the
// backs of its piers would stand in the rooms. Balconies are left out.
export const indoors = [
{rows(indoors)}];
// 1F reaches further than the tower above it.
export const indoors1 = [
{rows(indoors1)}];
// On 2F the void takes in what is under the balconies of the floors above.
export const indoors2 = [
{rows(indoors2)}];
// Above the parapets of the service balconies: the window over the end of each.
export const over = [
{rows(over)}];
// From 2F: rooms that stand out past that block.
export const bays = [
{rows(bays)}];
// Windows of the facade that the interior model has: the window, the hole in
// the wall behind it, the lowest floor it is on, and whether it is a door.
export const glazed = [
{rows(glazed)}];
// Extent of the furnished plan laid on the public floor of 1F, in metres.
export const groundSize = [{gx1 - gx0:g}, {gy1 - gy0:g}];
""")
print('indoors', len(indoors), 'boxes, 1F', len(indoors1), '-> assets/models/interior-boxes.js')

# ---- Walls towards a light well, the garden or the street have no room in front of them, so no face so far. Mostly the
# exterior model has the same wall there. Where it has none, or gives way under the cut, the wall would be a lid on nothing.
# The void of 2F does not count as a room: from 3F it is open air, and its own walls on 2F are in caps2.
enclosed = unary_union([*[unary_union([u['wood'], u['bath']]) for u in units.values()], core, wide, *[g.buffer(.12, join_style=2) for g in lifts], lids, open_gaps])
# On 1F the corridor and the home next door are public rooms, whose side of A8's walls shows with `ground`. The piers of
# FROM2 are not there, nor the hollow inside them.
enclosed1 = unary_union([units['A8']['wood'], units['A8']['bath'], lids.difference(FROM2.buffer(.03, join_style=2)), unary_union([q[2] for q in gaps if q[0] == 'A8'])])


trims = []
SECOND = 4.2                                               # 2F in build.py
# What lies in front of a wall that belongs to the public rooms of 1F, or to the corridor and the void of 2F.
indoors_at = {0: public, SECOND: prep(unary_union([void, wide, core, *[g for n in UPPER for g in (units[n]['wood'], units[n]['bath'])]]).buffer(.03))}


def lap(q, way, n, level, part, solid_):
    """How far an outer wall goes on in front of the exterior model's, which stands 2 cm further back: 12 cm, as less lets
    one see through at a slant, but only straight on and over the same finish."""
    far = q + way * .12
    a, b = (q, far) if (far - q)[1] * n[0] - (far - q)[0] * n[1] > 0 else (far, q)
    same = all(solid_.boundary.distance(Point(q + way * t)) < .003 for t in (.06, .12)) and {p for _, _, p, _ in clad.split(a, b, level)} == {part}
    return .12 if same else .04


def bare(solid_, shown, level, hidden, rooms_, step=.05):
    """Runs of the outline of the walls with no face in `shown` and no exterior wall in sight, as
    (a, b, whether a public room of 1F lies in front). Then how far to go on past either end:
    4 cm in front of a wall of the exterior model, as the places that are hidden there count in cells of 3 cm, which left
    slits. Outer walls that are in `shown` already are stretched in the same way. The runs where that wall does show go
    into `trims`."""
    has = prep(unary_union([LineString([f['a'], f['b']]).buffer(.006, cap_style=2) for f in shown if f['a'] != f['b']]))
    inside, off = prep(rooms_), prep(unary_union([box(x0, y0, x1, y1) for x0, x1, y0, y1 in hidden]))
    clad.storey(level)
    out = []
    # Courts that the walls close in are other rooms or shafts, but on 2F the void itself.
    for c in [list(r.coords) for pg in map(orient, parts(solid_)) for r in ([pg.exterior, *pg.interiors] if level == SECOND else [pg.exterior])]:
        for a, b in zip(c, c[1:]):
            a, b = np.array(a), np.array(b)
            L = math.dist(a, b)
            if L < .001:
                continue
            d = (b - a) / L
            n, m, run, trim = np.array([d[1], -d[0]]), max(1, round(L / step)), None, None
            for i in range(m):
                p = a + d * L * (i + .5) / m
                void_ = not has.contains(Point(p)) and not inside.contains(Point(p + n * .035))
                theirs, before = False, theirs if i else False
                covered, last = not void_ and has.contains(Point(p)), covered if i else False
                if void_:
                    seen_ = [z for z in exterior.HEIGHTS if any(not off.contains(Point(p + n * t)) for t, _ in clad.hits(p, n, level + z, .3) if t > -.1)]
                    void_ = len(seen_) < 2
                    theirs = not void_
                if theirs and trim:
                    trim[1] = a + d * L * (i + 1) / m
                elif theirs:
                    trim = [a + d * L * i / m, a + d * L * (i + 1) / m, level]
                    trims.append(trim)
                else:
                    trim = None
                front = level in indoors_at and indoors_at[level].contains(Point(p + n * .06))
                if not void_:
                    if run and theirs:
                        run[5] = .04
                    run = None
                    if last and theirs or before and covered:
                        q, way = a + d * L * i / m, d if theirs else -d
                        for f in shown:
                            for end, other in (('a', 'b'), ('b', 'a')):
                                u = np.array(f[end]) - f[other]
                                if f['f'].startswith('facade') and math.dist(f[end], q) < .06 and u @ way > .999 * math.hypot(*u) and abs(u @ n) < .004:
                                    f[end] = (np.array(f[end]) + way * lap(q, way, n, level, f['f'], solid_)).round(4).tolist()
                elif run and run[2] == front:
                    run[1] = a + d * L * (i + 1) / m
                else:
                    run = [a + d * L * i / m, a + d * L * (i + 1) / m, front, L < .02, .04 * before, 0]
                    out.append(run)
    return [r for r in out if math.dist(r[0], r[1]) > .02 or r[3]]                  # Steps of a few mm count: light comes through them


def close(solid_, shown, level, hidden, rooms_, group):
    added = []
    for a, b, front, _, more_a, more_b in bare(solid_, shown, level, hidden, rooms_):
        g, d = group if isinstance(group, str) else group(Point((a + b) / 2)), (b - a) / math.dist(a, b)
        if front:
            added.append(dict(a=(a - d * more_a).round(4).tolist(), b=(b + d * more_b).round(4).tolist(), f='lobby', group=g))
            continue
        pieces = [dict(a=p, b=q, f=part, group=g) for p, q, part, _ in clad.split(a, b, level)]
        n = np.array([d[1], -d[0]])
        more_a, more_b = more_a and lap(a, -d, n, level, pieces[0]['f'], solid_), more_b and lap(b, d, n, level, pieces[-1]['f'], solid_)
        pieces[0]['a'], pieces[-1]['b'] = (a - d * more_a).round(4).tolist(), (b + d * more_b).round(4).tolist()
        added += pieces
    total = {g: round(sum(math.dist(f['a'], f['b']) for f in added if f['group'] == g), 1) for g in sorted({f['group'] for f in added})}
    print('walls closed at', level, 'm:', total, 'm', {p: round(sum(math.dist(f['a'], f['b']) for f in added if f['f'] == p), 1) for p in {f['f'] for f in added}})
    return added


def under(level, hidden, homes_, group):
    """The same for the walls below windows: outer faces, as high as the sill."""
    off, added = prep(unary_union([box(x0, y0, x1, y1) for x0, x1, y0, y1 in hidden])), []
    clad.storey(level)
    for w in sills:
        if w['unit'] not in homes_ or 'outer' in w and group != 'ground':
            continue
        a, b, n = np.array(w['a']), np.array(w['b']), np.array(w['n'])
        if (b - a)[1] * n[0] - (b - a)[0] * n[1] < 0:        # Seen from outside
            a, b = b, a
        a, b = a + n * (w['thick'] / 2 + SKIN), b + n * (w['thick'] / 2 + SKIN)
        tall = [z for z in exterior.HEIGHTS if z < w['z'] - .03] or [w['z'] / 2]
        spots = [a + (b - a) * t for t in (.1, .3, .5, .7, .9)]
        seen_ = sum(any(not off.contains(Point(p + n * t)) for t, _ in clad.hits(p, n, level + z, .3)) for p in spots for z in tall)
        if seen_ < len(spots) * len(tall) / 2:
            added += [dict(a=p, b=q, f=part, group=group or mine(w['unit']), z=w['z']) for p, q, part, _ in clad.split(a, b, level)]
    print('walls below windows closed at', level, 'm:', [(f['group'], f['a'], f['b'], f['z'], f['f']) for f in added])
    return added


# 2F where A1 to A3 stand from 3F: the outside of its walls, and lids on its hollow piers.
hollow = unary_union([Polygon(r) for q in parts(caps2) for r in q.interiors if Polygon(r).area < 1.6]).difference(unary_union([void, wide]))
lids2 = unary_union([p.buffer(.03, join_style=2) for p in parts(hollow) if p.area > .02])
enclosed2 = unary_union([lids2, two, grown.difference(ZONE['upper'])])
faces2 += close(caps2, faces2 + [f for f in faces if f['group'] == 'main'], SECOND, indoors + bays + indoors2, enclosed2, 'void2')
# Some piers of the front start on 3F, so on 2F the walls of A5 to A8 beside them lack what the floors above have there.
faces2 += close(grown.difference(ZONE['upper']), faces2 + [dict(f) for f in faces if f['group'] in ('main', 'a8', 'front8')], SECOND, indoors + bays + indoors2, unary_union([enclosed, caps2]), 'void2')
print('2F hollow piers', [[round(v, 2) for v in p.bounds] for p in parts(lids2)])
whose = lambda p: 'upper' if ZONE['upper'].contains(p) else 'main' if not ZONE['a8'].buffer(.02).contains(p) else 'a8'
more = close(grown, faces, STOREY, indoors + bays, enclosed, whose)
faces += [dict(f, group='front8') if f['group'] == 'a8' else f for f in more]
# The end of the closet wall is as dark as its side. The nearest exterior face there is the ivory corner pier.
faces1 += [dict(f, f='facade') if f['f'] == 'facade_ivory' else f for f in close(walls8, [f for f in faces if f['group'] == 'a8'] + faces1, 0, indoors + indoors1, enclosed1, 'ground')]
faces += [dict(f, group='front8') if f['group'] == 'a8' else f for f in under(STOREY, indoors + bays, units, None)]
faces1 += under(0, indoors + indoors1, ['A8'], 'ground')
# On 1F the wall round A8's entrance ends at the face of the public room, a few cm past the sides of the opening upstairs.
corners1, shown8 = [np.array(p) for f in faces1 if f['f'] == 'lobby' for p in (f['a'], f['b'])], [f for f in faces if f['group'] == 'a8' and f['f'] == 'reveal']
for f in shown8:
    for end, other in (('a', 'b'), ('b', 'a')):
        p, q = np.array(f[end]), np.array(f[other])
        d = (p - q) / max(math.dist(p, q), 1e-6)
        to = next((c for c in corners1 if .015 < (c - p) @ d < .08 and abs((c - p) @ (d[1], -d[0])) < .003), None)
        if to is not None:
            faces1.append(dict(f, group='ground', **{end: to.round(4).tolist(), other: p.round(4).tolist()}))
            print('1F side of an opening goes on', faces1[-1]['a'], faces1[-1]['b'])
faces1.append(dict(a=[-12.8706, 4.42], b=[-12.8706, 4.4345], f='facade', group='ground'))      # From the side of the closet to the exterior's wall, 9 mm behind
for w in sills:                                            # Those of A8 that face its service balcony are listed for 1F just above
    if w['unit'] == 'A8' and 'outer' in w:
        faces += [dict(a=p, b=q, f=part, group='front8', z=w['z']) for p, q, part in w.pop('outer')]


def tucked(fs, inside_, shown):
    """The sides of openings end 1.2 cm outside the exterior model's wall. Where that wall shows, they would stand out of it
    as white lines, below the window sill too, so their outer end moves back behind it. Where this model has the outer wall,
    the last 4 cm take its finish."""
    inside_, corners, moved, edges = prep(inside_), [(p, f['f']) for f in shown if f['f'].startswith('facade') for p in (f['a'], f['b'])], 0, []
    for f in fs:
        if f['f'] not in ('reveal', 'lobby') or math.dist(f['a'], f['b']) < .05:
            continue
        for end, other in (('a', 'b'), ('b', 'a')):
            p, q = np.array(f[end]), np.array(f[other])
            d = (p - q) / math.dist(p, q)
            if inside_.contains(Point(p + d * .08)):
                continue
            finish_ = next((m for c, m in corners if math.dist(p, c) < .004), None)
            if finish_:
                cut = (p - d * .04).round(4).tolist()
                edges.append(dict(f, **{end: p.round(4).tolist(), other: cut}, f=finish_))
                f[end] = cut
            else:
                f[end], moved = (p - d * .017).round(4).tolist(), moved + 1
    fs += edges
    print('sides of openings:', moved, 'moved behind the exterior wall,', len(edges), 'edged')


# The cut leaves the exterior's walls 1.2 cm short of the lids over them. A band as dark as the lid closes that.
def belongs(a, b, level):
    g = {0: 'ground', SECOND: 'void2'}.get(level) or whose(Point((a + b) / 2))
    return 'front8' if g == 'a8' else g


for a, b, level in trims:
    band = dict(a=a.round(4).tolist(), b=b.round(4).tolist(), f='cap', z0=CUT - .02)
    {0: faces1, SECOND: faces2}.get(level, faces).append(dict(band, group=belongs(a, b, level)))
print('bands under the lids', len(trims), round(sum(math.dist(a, b) for a, b, _ in trims), 1), 'm')
tucked(faces, unary_union([grown, enclosed, *[u['deck'] for u in units.values()]]).buffer(.03), faces)
tucked(faces1, unary_union([caps1, walls8, enclosed1, ground, yard1]).buffer(.03), faces1)
def apart(fs):
    """Faces in one plane flicker, as each has light of its own. What an earlier face covers is taken off the later one."""
    level = dict(main={2, 3}, front8={2, 3}, upper={3}, void2={2}, ground={1}, a8={1, 2, 3})
    alike = lambda f: 'white' if f['f'] in ('paint', 'reveal') else f['f']
    done, cut_ = [], 0
    for f in sorted(fs, key=lambda f: (f['f'] == 'cap', -len(level[f['group']]))):      # What is on more storeys first
        a, b = np.array(f['a'], float), np.array(f['b'], float)
        L = math.dist(a, b)
        if L < .002:
            done.append(f)
            continue
        d = (b - a) / L
        n, runs = np.array([d[1], -d[0]]), [(0, L)]
        for e in done:
            p, q = np.array(e['a']) - a, np.array(e['b']) - a
            if abs(p @ n) > .004 or abs(q @ n) > .004 or (q - p) @ d <= 0 or alike(e) != alike(f) and f['f'] != 'cap':
                continue
            if not level[f['group']] <= level[e['group']] or e.get('z0', 0) > f.get('z0', 0) or e.get('z', CUT) < f.get('z', CUT):
                continue
            s, t = p @ d, q @ d
            runs = [r for lo, hi in runs for r in ((lo, min(hi, s)), (max(lo, t), hi)) if r[1] - r[0] > .001]
        if runs != [(0, L)]:
            cut_ += 1
        done += [dict(f, a=(a + d * lo).round(4).tolist(), b=(a + d * hi).round(4).tolist()) for lo, hi in runs]
    print('faces in one plane:', cut_, 'trimmed,', len(fs), '->', len(done))
    return done


every = apart(faces + faces2 + faces1)

# ---- The storey with its walls at full height, a model of its own (scene.py, stage `tall`). Up to BEAM the outer walls are
# still those of the exterior model, and its ivory piers and bronze strips are to the top. The tiled walls have beams there,
# which stick out and would be cut open, so they go on here, in the finish and shade of the wall below. Then the walls over doors and windows, which the cut never showed.
def upper(a, b, level, z0, group, tone=None):
    # Beside a door the exterior model has the dark back of its recess, but over it the wall goes on in tile.
    return [dict(a=p, b=q, f='facade' if part == 'facade_dark' else part, group=group, z0=z0, tone=tone or clad.tone(p, q, level))
            for p, q, part, _ in clad.split(a, b, level) if math.dist(p, q) > .001]


more = []
for a, b, level in trims:
    # The ivory and marble piers and bronze strips of the exterior model stop a few cm short of the lids on some storeys.
    more += [dict(f, z0=TALL - .1) if f['f'] in ('facade_ivory', 'facade_bronze', 'facade_marble') else f for f in upper(a, b, level, BEAM - .015, belongs(a, b, level))]
for h in heads:
    a, b = np.array(h['a']), np.array(h['b'])
    d = (b - a) / math.dist(a, b)
    for n in (np.array([d[1], -d[0]]), np.array([-d[1], d[0]])):
        p, q = a + d * SKIN + n * (h['thick'] / 2 + SKIN), b - d * SKIN + n * (h['thick'] / 2 + SKIN)
        if (q - p)[1] * n[0] - (q - p)[0] * n[1] < 0:        # Seen from the side n
            p, q = q, p
        part = finish(Point((a + b) / 2 + n * (h['thick'] / 2 + .08)))
        out_ = h['n'] is not None and n @ np.array(h['n']) > 0
        if out_ or part and part[0] == 'facade':
            more += upper(p, q, STOREY, h['z'] if h['own'] else BEAM - .015, mine(h['unit']), .6 if h['own'] else None)
        else:
            more.append(dict(a=p.round(4).tolist(), b=q.round(4).tolist(), f=part[0] if part else 'paint', group=mine(h['unit']), z0=h['z']))
# Over the windows that the front has on 2F alone. They stay with the exterior model, which is cut open right above them.
heads2 = []
front2 = [g.buffer(-.06, join_style=2).bounds for g in parts(unary_union([q.buffer(.06, cap_style=3) for q in lines('2F', 'WINDOW')]))]
front2 = [b for b in front2 if b[1] > 13 and b[2] - b[0] > .5] + [(-3.455, 9.56, -3.31, 10.43), (14.24, 9.56, 14.385, 10.43)]     # The last two have no window layer in the plan
for x0, y0, x1, y1 in front2:
    more_x, more_y = (.02, 0) if y0 > 13 else (0, .02)
    heads2.append(box(x0 - more_x, y0 - more_y, x1 + more_x, y1 + more_y).buffer(SKIN, join_style=2))
    x0, y0, x1, y1 = heads2[-1].bounds
    sides = ((x1, y1), (x0, y1)), ((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x0, y1), (x0, y0))
    out_, in_ = sides[:2] if y0 > 13 else sides[2:] if x0 > 0 else sides[:1:-1]
    more += upper(*(np.array(p) for p in out_), SECOND, BEAM - .015, 'void2')
    more.append(dict(a=list(in_[0]), b=list(in_[1]), f='lobby', group='void2', z0=BEAM - .015))
print('2F lintels', [[round(v, 2) for v in g.bounds] for g in heads2])
full = [f for f in apart([f for f in every if f['f'] != 'cap'] + more) if 'z0' in f]


def lapped(fs, others):
    """Each group is a mesh of its own, and its corners are rounded to about 2 mm when it is packed. Walls that meet in one plane
    then stand apart by as much, and the white rooms show through as a dotted line. So they run on for 4 mm behind one another."""
    ends = [(np.array(f['a']), np.array(f['b']), f.get('z0', 0), f.get('z', TALL), f['f']) for f in others if f['f'].startswith('facade')]
    more = 0
    for f in fs:
        a, b = np.array(f['a']), np.array(f['b'])
        L = math.dist(a, b)
        if not f['f'].startswith('facade') or L < .02:
            continue
        d, n = (b - a) / L, np.array([(b - a)[1], -(b - a)[0]]) / L
        for end, way, at in (('a', -d, a), ('b', d, b)):
            for p, q, low, high, part in ends:
                if part != f['f'] or (q - p) @ d <= 0 or abs((p - at) @ n) > .002 or abs((q - at) @ n) > .002:
                    continue
                if abs(((q if way is not d else p) - at) @ d) < .003 and min(high, f.get('z', TALL)) > max(low, f.get('z0', 0)) - .01:
                    f[end], more = (at + way * .004).round(4).tolist(), more + 1
                    break
    print('ends run on past a seam:', more)


before = [dict(f) for f in every + full]
lapped(every, before)
lapped(full, before)
over_ = {}
for h in heads:
    a, b = np.array(h['a']), np.array(h['b'])
    d = (b - a) / math.dist(a, b)
    over_.setdefault(mine(h['unit']), []).append(LineString([a - d * .02, b + d * .02]).buffer(h['thick'] / 2 + SKIN, cap_style=2))
over_['void2'] = heads2
# At full height the sides of an opening end under the wall over it. Up to the lid, their edges would show through it as dashes.
low_, sides_ = [(prep(LineString([h['a'], h['b']]).buffer(h['thick'] / 2 + SKIN, cap_style=2)), h['z']) for h in heads], 0
for f in every:
    a, b = np.array(f['a']), np.array(f['b'])
    if math.dist(a, b) > .01 and 'z' not in f:
        d = (b - a) / math.dist(a, b)
        z = next((z for g, z in low_ if g.contains(Point((a + b) / 2 + .035 * np.array([d[1], -d[0]])))), None)
        if z:
            f['top'], sides_ = round(z + .01, 3), sides_ + 1
print('sides of openings end under', len(heads), 'heads:', sides_)
full_caps = {k: rings(tidy(unary_union([g, *over_.get(k, [])]), .001)) for k, g in caps.items()}
print('full height:', len(full), 'faces over', len(heads), 'openings and', len(trims), 'runs of outer wall, tones', sorted({f.get('tone') for f in full} - {None}))
covers = lambda cs: {k: rings(unary_union([Polygon(r['outer'], r['holes']) for r in rs]).buffer(.003, join_style=2)) for k, rs in cs.items()}      # Over the same seams between walls and lids
out = dict(cut=CUT, caps={k: rings(g) for k, g in caps.items()}, covers=covers({k: rings(g) for k, g in caps.items()}), void=rings(void.difference(unary_union([caps2, core.buffer(.05, join_style=2)]))), crosses=crosses, faces=every,
           floors=floors, rims=rims, terraces=terraces, doors=doors, windows=windows, glazing=glazing, sills=[dict(w, group=mine(w['unit'])) for w in sills], lifts=lift_floor,
           lids={'void2': rings(lids2), 'main': rings(lids.difference(unary_union(list(ZONE.values())))), 'upper': rings(lids.intersection(ZONE['upper'])),
                 'a8': rings(crisp(lids.intersection(ZONE['a8']).difference(FROM2).buffer(-.02, join_style=2).buffer(.02, join_style=2))), 'front8': rings(lids.intersection(ZONE['a8']).intersection(FROM2))},
           tall=dict(height=TALL, faces=full, caps=full_caps, covers=covers(full_caps), heads=HEAD), treads=treads, core=rings(core), outline=[list(p) for p in OUTLINE.exterior.coords[:-1]])
(work / 'shell.json').write_text(json.dumps(out, ensure_ascii=False))

# ---- Which home each spot belongs to, for dimming the neighbours in the viewer.
size, half = 1024, 16.5
img = Image.new('L', (size, size), 0)
pen = ImageDraw.Draw(img)
for i, n in enumerate(units):
    g = unary_union([units[n]['wood'], units[n]['bath'], units[n]['deck'], *[q[2] for q in gaps if q[0] == n], *([terrace[n][1]] if n in terrace else [])])
    g = Polygon(max(parts(g.buffer(.2, join_style=2)), key=lambda p: p.area).exterior).buffer(-.12, join_style=2)
    for p in parts(g):
        pen.polygon([((x + half) / (2 * half) * size, (half - y) / (2 * half) * size) for x, y in p.exterior.coords], fill=(i + 1) * 32)
img.save(work / 'mask.png')
print(len(faces), 'wall faces', {f: sum(q['f'] == f for q in faces) for f in {q['f'] for q in faces}})

if 'plot' in sys.argv or True:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 3, figsize=(51, 17))
    on = lambda g, level: dict(main=level >= 2, front8=level >= 2, upper=level >= 3, void2=level == 2, ground=level == 1).get(g, True)
    tone = dict(wood='#ead9bd', tile_bath='#cfe3ea', tile_deck='#c9c9c9', threshold='#8f8b84', lobby='#f1e3c4', ground='#e6e6e0', cap='.2')
    for ax, level in zip(axs, (3, 2, 1)):
        for f in floors:
            if not on(f['group'], level):
                continue
            for r in f['polys']:
                ax.fill(*zip(*r['outer']), color=tone[f['mat']])
        for t in terraces:
            if t['floor'] == level:
                for r in t['polys']:
                    ax.fill(*zip(*r['outer']), color='#f2b56b')
        for k, g in caps.items():
            if not on(k, level):
                continue
            for p in parts(g):
                ax.fill(*p.exterior.xy, color='.2')
                for h in p.interiors:
                    ax.fill(*h.xy, color='w')
        if level == 2:
            for p in parts(void.difference(caps2)):
                ax.fill(*p.exterior.xy, color='#b9c4cc')
            for c in crosses:
                ax.plot(*zip(*c), color='w')
        for p in parts(lids):
            ax.fill(*p.exterior.xy, color='r', alpha=.5)
        for g in lifts:
            ax.fill(*g.exterior.xy, color='#888')
        for q in treads:
            ax.plot(*zip(*q), color='m', lw=.6)
        col = dict(paint='#e6a700', cap='#bbbbbb', bath_m='#0077aa', bath_s='#00aacc', lobby='#aa5500', lift='k', facade='g', reveal='r', facade_ivory='#ff00ff',
                   facade_stone='#00d0d0', facade_marble='#7070ff', facade_dark='#404040', facade_bronze='#b07020')
        for f in faces + faces2 + faces1:
            if not on(f['group'], level):
                continue
            (x0, y0), (x1, y1) = f['a'], f['b']
            L = math.hypot(x1 - x0, y1 - y0) or 1
            ox, oy = (y1 - y0) / L * .04, -(x1 - x0) / L * .04
            ax.plot([x0 + ox, x1 + ox], [y0 + oy, y1 + oy], color=col[f['f']], lw=1.2)
        ax.plot(*OUTLINE.exterior.xy, 'b--', lw=.5)
        ax.set_aspect('equal')
        ax.set_xticks(range(-17, 18))
        ax.set_yticks(range(-15, 16))
        ax.grid(alpha=.25)
        ax.set_title(f'{level}F')
    fig.savefig(work / 'shell_check.png', dpi=60, bbox_inches='tight')
