"""Furniture plans (20260314富宇長春段(學森)傢配.dwg) to one storey in tower metres.

python extract.py : writes floor.json in the work folder (ignore/xuesen-interior).

Plan X runs south-east and Y north-east from the tower centre, as in assets/models/units.js. The showroom-3d kit reads
each home from its own sheet: walls, rooms, doors, windows and blocks. cad/registration.json moves the sheet on to the
4-10F floor plan (found by matching wall corners, rotation 0), and plans.py gives the other storeys.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from ezdxf import bbox
from ezdxf.math import Vec3
from shapely import LineString, Point, Polygon, box, unary_union
from shapely.affinity import translate

sys.path.insert(0, str(Path.home() / '.claude/skills/showroom-3d/scripts'))
import extract as kit                                      # noqa: E402

here = Path(__file__).resolve().parent
work = here.parents[2] / 'ignore/xuesen-interior'
CUT = 1.7                                                  # Above the sills of the bathroom windows W6 and W8, 1.5 m
R = lambda v: round(float(v), 4)
UNITS = ['A1', 'A2', 'A3', 'A5', 'A6', 'A7', 'A8']
parts = kit.polys_of
poly = lambda r: Polygon(r['outer'], r['holes']).buffer(0)


def ring(pg):
    rr = lambda c: [[R(x), R(y)] for x, y in c.coords[:-1]]
    return {'outer': rr(pg.exterior), 'holes': [rr(i) for i in pg.interiors]}


def rings(g, tol=.002, least=.001):
    return [ring(p) for p in parts(kit.clean(g, tol)) if p.area > least]


cfg = kit.load_cfg(work / 'kit.yaml')
read, docs = kit.ezdxf.readfile, {}
kit.ezdxf.readfile = lambda path, *a, **k: docs.get(str(path)) or docs.setdefault(str(path), read(path, *a, **k))    # One read for seven homes
cfg['layers']['doors'] = [x for u in UNITS for x in (u, u + '_1')]    # A7's bathroom doors are on layer A8
reg = json.loads((work / 'cad/registration.json').read_text())
plans = json.loads((work / 'cad/plans.json').read_text())
C = plans['centre']


def half(it):
    return (it['w'] / 2, it['d'] / 2) if abs(it['front'][1]) > abs(it['front'][0]) else (it['d'] / 2, it['w'] / 2)


def rect(it, grow=0.):
    hx, hy = half(it)
    return box(it['x'] - hx - grow, it['y'] - hy - grow, it['x'] + hx + grow, it['y'] + hy + grow)


def turn(it, front):
    hx, hy = half(it)
    it['front'] = [float(front[0]), float(front[1])]
    it['w'], it['d'] = (2 * hx, 2 * hy) if front[0] == 0 else (2 * hy, 2 * hx)


def face_room(it, floor, walls, others):
    """Turn a cabinet so its back is against a wall and its front is open."""
    hx, hy = half(it)
    best = None
    for f in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if max(hx, hy) > 1.3 * min(hx, hy) and (hx > hy) != (f[0] == 0):
            continue                                        # A long cabinet opens along its long side
        reach = (hx if f[0] else hy)
        span = (hy if f[0] else hx) * 2
        n = np.linspace(-.35, .35, 5) * span
        pts = [Point(it['x'] + f[0] * (reach + .3) - f[1] * s, it['y'] + f[1] * (reach + .3) + f[0] * s) for s in n]
        free = np.mean([floor.contains(p) and not walls.contains(p) and not any(o.contains(p) for o in others) for p in pts])
        back = np.mean([walls.contains(Point(it['x'] - f[0] * (reach + .06) - f[1] * s, it['y'] - f[1] * (reach + .06) + f[0] * s)) for s in n])
        score = free * 2 + back
        if best is None or score > best[0]:
            best = (score, f)
    turn(it, best[1])


def unit(name):
    tx, ty = reg[name]
    cfg['units'][name] = {'plan_xf': [0, False, (tx + C[0]) * 100 + 120000, (ty + C[1]) * 100, 100]}
    out, ctx = kit.extract(cfg, name)
    kit.debug_plot(out, ctx, work / 'build' / f'{name}_debug.png')
    move = lambda g: translate(g, tx, ty)
    at = lambda p: [p[0] + tx, p[1] + ty]
    walls = move(unary_union([poly(r) for r in [*out['walls'], *out['columns']]])).buffer(.002, join_style=2).buffer(-.002, join_style=2)
    room = [dict(r, poly=move(poly(r))) for r in out['rooms']]
    bath = unary_union([r['poly'] for r in room if r['type'] == 'bath'])
    deck = unary_union([r['poly'] for r in room if r['outdoor']])
    wood = unary_union([r['poly'] for r in room if not r['outdoor'] and r['type'] != 'bath'])
    inside = unary_union([wood, bath])
    if name == 'A8':                                        # Its front balcony has no floor outline. It mirrors A7's about the partition.
        deck = unary_union([deck, box(-15.14, -4.0, -14.46, -1.8)])

    openings = []
    for o in out['openings']:
        types = ['out' if i is None else 'deck' if room[i]['outdoor'] else room[i]['type'] for i in o['rooms']]
        g = dict(kind=o['kind'], a=at(o['a']), b=at(o['b']), thick=o['thick'], width=o['width'], tag=o['tag'], sides=types)
        if o['kind'] == 'door':
            g.update(style=o['style'], hinge=o['hinge'], swing=o['swing'])
        else:
            a, b = np.array(g['a']), np.array(g['b'])
            n = np.array([-(b - a)[1], (b - a)[0]]) / math.dist(a, b)
            if inside.contains(Point(*((a + b) / 2 + n * (o['thick'] / 2 + .15)))):
                n = -n
            # Whatever opens on to a balcony at 1.5 m or wider is a sliding door (DW1 220, DW3 150).
            onto = ('deck' in types or name == 'A8') and o['width'] > 1.4 and o['sill'] < .5 or 'deck' in types and o['width'] > 1.4
            g.update(n=[float(v) for v in n], sill=0. if onto else o['sill'], tag='DW' if onto and o['width'] < 2 else o['tag'])
            if g['tag'] == 'DW1' and not onto:              # A5's living room: W32, a 220 cm window over a fixed light
                g.update(tag='W32', sill=.85)
            if g['tag'] == 'W6' and name == 'A5':           # Its master bath: W7, as wide as a W6 but 155 cm high over a sill of 85 (plans, B601)
                g.update(tag='W7', sill=.85)
        openings.append(g)

    furniture = []
    for it in out['furniture']:
        if it['type'] in (None, 'skip'):
            if it['type'] is None:
                print(name, '!! unused block', it['block'])
            continue
        furniture.append(dict(kind=it['type'], block=kit.base_name(it['block']), x=it['x'] + tx, y=it['y'] + ty, w=it['w'], d=it['d'],
                              front=[float(v) for v in it['front']], mirror=it['mirror']))
    glass = [[R(v) for v in move(poly(g)).bounds] for g in out['glass']]
    return dict(name=name, walls=walls, wood=wood, bath=bath, deck=deck, openings=openings, furniture=furniture, glass=glass, rooms=room)


def kitchen_runs(units):
    """Group 118 is a counter with its hob and sink inside. The kit explodes it, so the counter is read here."""
    doc = kit.ezdxf.readfile(kit.dxf_path(cfg, 'furniture'))
    for e in doc.modelspace().query('INSERT'):
        if kit.base_name(e.dxf.name) != 'Group 118':
            continue
        b = bbox.extents(e.virtual_entities())
        x0, y0, x1, y1 = b.extmin.x / 1000, b.extmin.y / 1000, b.extmax.x / 1000, b.extmax.y / 1000
        u = units[e.dxf.layer[:2]]
        tx, ty = reg[u['name']]
        u['furniture'].append(dict(kind='kitchen_run', block='Group 118', x=(x0 + x1) / 2 + tx, y=(y0 + y1) / 2 + ty, w=x1 - x0, d=y1 - y0,
                                   front=[0., -1.], mirror=False))


def settle(u):
    """Fronts the kit cannot know: cabinets against their wall, bedside tables beside their bed."""
    items = u['furniture']
    pick = lambda *k: [it for it in items if it['kind'] in k]
    inside = unary_union([u['wood'], u['bath']])
    solid = [rect(b) for b in pick('cabinet', 'wardrobe', 'kitchen_run', 'desk', 'tv_console', 'fridge', 'appliance_tall')]
    for it in pick('cabinet', 'wardrobe', 'kitchen_run', 'desk', 'tv_console', 'fridge', 'appliance_tall', 'tv', 'books'):
        face_room(it, inside, u['walls'], [o for o in solid if not o.equals(rect(it))] if it['kind'] not in ('tv', 'books') else [])
    near = lambda it, *kind: min(pick(*kind), key=lambda o: math.dist((it['x'], it['y']), (o['x'], o['y'])))
    for it in pick('nightstand'):
        turn(it, np.round(near(it, 'bed', 'bed_single')['front']))
    for it in pick('appliance_tall'):
        if pick('fridge'):
            turn(it, np.round(near(it, 'fridge')['front']))
    # Thin strips in a bathroom are shelves drawn as rectangles, not desks, and a wardrobe may have an outline around it.
    closets = [rect(w) for w in pick('wardrobe')]
    u['furniture'] = [it for it in items if not (it['kind'] == 'desk' and (
        u['bath'].buffer(.05).contains(Point(it['x'], it['y'])) or any(c.intersection(rect(it)).area > .5 * c.area for c in closets)))]


def stray_basins():
    """The oval basins of A2 and A5 are drawn on A6's layer. A basin belongs to the home of the toilet beside it."""
    blocks = kit.ezdxf.readfile(kit.dxf_path(cfg, 'furniture')).modelspace().query('INSERT')
    middle = lambda e: bbox.extents([e], fast=True).center
    of = lambda *names: [(e, middle(e)) for e in blocks if kit.base_name(e.dxf.name) in names or e.dxf.name in names]
    toilets = of('Washlet G450')
    for e, c in of('Block_2', 'Rectangular sink L'):
        home = min(toilets, key=lambda t: t[1].distance(c))[0].dxf.layer
        if e.dxf.layer != home:
            print('basin moved from layer', e.dxf.layer, 'to', home)
            e.dxf.layer = home


stray_basins()
units = {n: unit(n) for n in UNITS}
kitchen_runs(units)
for u in units.values():
    settle(u)

out = dict(cut=CUT, units={})
for n, u in units.items():
    out['units'][n] = dict(
        wood=rings(u['wood']), bath=rings(u['bath']), deck=rings(u['deck']), walls=rings(u['walls']), glass=u['glass'],
        rooms=[dict(name=r['name'], type=r['type'], outdoor=r['outdoor'], **ring(kit.clean(r['poly']))) for r in u['rooms']],
        openings=[{k: ([R(x) for x in v] if k in ('a', 'b', 'swing', 'n') else R(v) if k in ('thick', 'width', 'sill') else v) for k, v in o.items()}
                  for o in u['openings']],
        furniture=[{k: ([R(x) for x in v] if k == 'front' else R(v) if k in 'xywd' else v) for k, v in it.items()} for it in u['furniture']])
    print(n, 'rooms', [(r['name'], round(r['poly'].area, 1)) for r in u['rooms']])
    print(n, 'doors', [o['style'] for o in u['openings'] if o['kind'] == 'door'], 'windows', [(o['tag'], o['width'], o['sill'], '/'.join(o['sides'])) for o in u['openings'] if o['kind'] == 'window'])
(work / 'floor.json').write_text(json.dumps(out, ensure_ascii=False))
