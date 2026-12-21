"""Give every block its model, height and options. Adds `furniture` and `glass` to shell.json.

python arrange.py, after shell.py. The website plans (assets/images/layout) decide where they and the drawing differ.
"""
import json
import math
from collections import Counter
from pathlib import Path

from shapely import Point, Polygon, box

work = Path(__file__).resolve().parents[3] / 'ignore/xuesen-interior'
F = json.loads((work / 'floor.json').read_text())
S = json.loads((work / 'shell.json').read_text())
UPPER = ('A1', 'A2', 'A3')
mine = lambda n: 'a8' if n == 'A8' else 'upper' if n in UPPER else 'main'
baths = [(Polygon(p['outer']), f['unit']) for f in S['floors'] if f['mat'] == 'tile_bath' for p in f['polys']]
# Cabinets the website plans show and the drawing leaves out: x0, y0, x1, y1 and the side they open to.
EXTRA = {
    'A1': [('tall_cabinet', (4.97, 5.30, 5.29, 6.51), (-1, 0)), ('low_cabinet', (4.99, 6.88, 5.39, 10.28), (-1, 0))],
    'A3': [('tv_console', (5.48, 1.62, 7.22, 1.95), (0, -1))],     # In the recess beside the entrance, facing the sofa
}
# Dining sets for two: the centre of the table, and the width and depth of the set with its chairs at either end.
PAIRS = {'A3': (9.6, .42, 1.46, .75)}
# Shower screens. The drawing has them on the floor layer (A3: on -淋浴), which the kit does not read as glass, so only
# A1 and A8 come through floor.json. Each runs from the corner of the pipe shaft across the shower, 6 cm thick, as in A1.
SCREENS = {
    'A2': [(11.09, 7.711, 12.29, 7.771), (12.74, 7.711, 13.89, 7.771)],
    'A3': [(5.46, -3.239, 6.91, -3.179), (7.66, 3.321, 8.96, 3.381)],
    'A5': [(13.58, -11.056, 15.08, -10.996), (9.958, -8.24, 10.018, -7.07)],
    'A6': [(-2.25, -6.62, -2.19, -5.32), (4.36, -8.32, 4.42, -7.22)],
    'A7': [(-8.888, -11.32, -8.828, -10.12), (-8.888, -12.92, -8.828, -11.77)],
}
# Walls of the bathrooms, as shell.py faces them with tile: where a shower mixer hangs, and what it is centred between.
TILED = [f for f in [*S['faces'], *S['sills']] if f['f'] in ('bath_m', 'bath_s')]
# Entrance doors drawn shut. A3's leaf would stand open in front of its television.
SHUT = {'A3'}


def centred(it, panes):
    """The mixer goes to the middle of its shower: between the side wall and the screen, or two walls. Sets opts['wall'], the distance to the wall behind."""
    fx, fy = it['front']
    tx, ty = -fy, fx                                           # Along the wall
    across = lambda p: (p[0] - it['x']) * tx + (p[1] - it['y']) * ty
    depth = lambda p: (p[0] - it['x']) * fx + (p[1] - it['y']) * fy
    behind, sides = [], []
    for f in TILED:
        a, b = f['a'], f['b']
        if abs(across(a) - across(b)) > abs(depth(a) - depth(b)):          # Parallel to the wall behind
            if min(across(a), across(b)) < 0 < max(across(a), across(b)) and -.4 < depth(a) < 0:
                behind.append(-depth(a))
        else:
            sides.append((across(a), sorted((depth(a), depth(b)))))
    for x0, y0, x1, y1 in panes:                               # Screens that stand across the wall
        if max(x1 - x0, y1 - y0) > .5 and abs(across((x0, y0)) - across((x1, y1))) < .1:
            ts = sorted((across((x0, y0)), across((x1, y1))))
            sides += [(t, sorted((depth((x0, y0)), depth((x1, y1))))) for t in ts]
    wall = min(behind)
    near = [t for t, (d0, d1) in sides if d0 < -wall + .3 and d1 > -wall + .05]
    lo, hi = max(t for t in near if t < 0), min(t for t in near if t > 0)
    move = (lo + hi) / 2
    it['x'], it['y'] = it['x'] + tx * move, it['y'] + ty * move
    it['opts']['wall'] = wall
    return move, hi - lo


def behind(it):
    """How far the wall behind a piece stands in front of its back. The drawings put the two within some cm of each other,
    and a panel on the wall that ends up within 5 mm of it flickers."""
    (fx, fy), off = it['front'], []
    for f in S['faces']:
        (ax, ay), (bx, by) = ((p[0] - it['x'], p[1] - it['y']) for p in (f['a'], f['b']))
        d0, d1, t0, t1 = ax * fx + ay * fy, bx * fx + by * fy, ay * fx - ax * fy, by * fx - bx * fy
        if f['f'] == 'paint' and abs(d0 - d1) < .01 and (by - ay) * fx - (bx - ax) * fy > 0 and min(t0, t1) < 0 < max(t0, t1) and abs(d0 + it['d'] / 2) < .15:
            off.append((d0 + d1) / 2 + it['d'] / 2)
    return max(off, default=0)


def rect(it, grow=0.):
    fx, fy = it['front']
    hx, hy = (it['w'] / 2, it['d'] / 2) if abs(fy) > abs(fx) else (it['d'] / 2, it['w'] / 2)
    return box(it['x'] - hx - grow, it['y'] - hy - grow, it['x'] + hx + grow, it['y'] + hy + grow)


out, glass = [], []
for name, u in F['units'].items():
    items = [dict(it, unit=name, opts={}) for it in u['furniture']]
    for kind, (x0, y0, x1, y1), front in EXTRA.get(name, []):
        w, d = (x1 - x0, y1 - y0) if front[0] == 0 else (y1 - y0, x1 - x0)
        items.append(dict(kind=kind, block='EXTRA', x=(x0 + x1) / 2, y=(y0 + y1) / 2, w=w, d=d, front=list(front), mirror=False, unit=name,
                          opts={'z': .82} if kind == 'low_cabinet' else {}))
    of = lambda *k: [it for it in items if it['kind'] in k]
    at = lambda it: Point(it['x'], it['y'])
    entry = next(o for o in u['openings'] if o['kind'] == 'door' and o['style'] == 'entry')
    hall = Point((entry['a'][0] + entry['b'][0]) / 2, (entry['a'][1] + entry['b'][1]) / 2)
    main = next((Polygon(r['outer']) for r in u['rooms'] if r['name'] == '主臥室'), None)
    for it in of('bed', 'bed_single'):
        it['opts']['main'] = bool(main and main.contains(at(it)))
        if it['block'] == 'Single loft bed':
            # The block is a 1 m bed with its steps beside it, drawn with the pillow at the other end.
            # The bed takes the side that is clear of the desk.
            fx, fy = it['front']
            it['front'] = [-fx, -fy]
            spare = it['w'] - 1.0
            sides = [dict(it, w=1.0, x=it['x'] + fy * k * spare / 2, y=it['y'] - fx * k * spare / 2) for k in (-1, 1)]
            others = [rect(o) for o in items if o is not it and o['kind'] in ('desk', 'chair', 'wardrobe', 'cabinet')]
            it.update(min(sides, key=lambda c: sum(rect(c).intersection(o).area for o in others)))
        it['kind'] = 'bed'
    for it in of('sofa_l'):
        if it['block'] in ('Group 490', 'Group 491'):          # The sectional inside the group is mirrored once more
            it['mirror'] = not it['mirror']
    for it in of('dining_set'):
        if name in PAIRS:
            it['kind'], (it['x'], it['y'], it['w'], it['d']) = 'dining_pair', PAIRS[name]
    for it in of('tv'):                                        # The block is the set with its console
        it['kind'], it['opts']['tv'] = 'tv_console', [0, min(it['w'] * .6, 1.5)]
    lamps, vases, desks, rows = of('table_lamp'), of('flowers'), of('desk'), of('books')
    cabinets = of('cabinet')
    for it in cabinets:
        r = rect(it, .05)
        decor = any(r.contains(at(v)) for v in vases + rows)
        row = sum(rect(c, .04).intersects(r) for c in cabinets) > 1
        if any(r.contains(at(v)) for v in lamps):
            it['kind'], it['opts']['z'] = 'low_cabinet', .5
        elif not decor and (row or hall.distance(r) < 1.2) and min(it['w'], it['d']) > .28:
            it['kind'] = 'tall_cabinet'
        else:
            it['kind'], it['opts']['z'] = 'low_cabinet', .75 if any(rect(d, .05).intersects(r) for d in desks) else .82
    height = {'desk': .75, 'tv_console': .46, 'nightstand': .48}
    for it in of('flowers', 'table_lamp', 'books'):
        under = [b for b in items if b['kind'] in (*height, 'low_cabinet') and rect(b, .03).contains(at(it))]
        if not under:
            print(name, 'nothing under', it['kind'], round(it['x'], 2), round(it['y'], 2), '- left out')
            items.remove(it)
            continue
        b = under[0]
        it['opts']['z'] = b['opts'].get('z', height.get(b['kind'], .82))
        if it['kind'] == 'books':
            h = rect(it).bounds
            it['front'] = b['front']
            it['w'], it['d'] = (h[3] - h[1], h[2] - h[0]) if abs(it['front'][0]) > .5 else (h[2] - h[0], h[3] - h[1])
        if b['kind'] == 'desk' and it['kind'] == 'table_lamp':
            b['opts']['bare'] = True
    for it in of('kitchen_run'):
        fx, fy = it['front']
        for kind, key in (('cooktop', 'cook_x'), ('kitchen_sink', 'sink_x')):
            near = [c for c in of(kind) if rect(it, .05).contains(at(c))]
            if near:
                it['opts'][key] = (near[0]['x'] - it['x']) * -fy + (near[0]['y'] - it['y']) * fx
            else:                                              # Drawn bare: the sink goes to the end nearer the entrance
                end = (hall.x - it['x']) * -fy + (hall.y - it['y']) * fx
                it['opts'][key] = math.copysign(it['w'] * .3, end if kind == 'kitchen_sink' else -end)
    # The 6-10 cm squares at the ends of the window frames are on the glass layer too.
    panes = [*(g for g in u['glass'] if max(g[2] - g[0], g[3] - g[1]) > .3), *map(list, SCREENS.get(name, []))]
    for it in of('shower_set'):
        room = min(baths, key=lambda b: b[0].distance(at(it)))[0]
        move, width = centred(it, panes)
        print(name, 'shower', round(it['x'], 3), round(it['y'], 3), 'moved', round(move, 3), 'to the middle of', round(width, 3), 'wall', round(it['opts']['wall'], 3))
    for it in of('plant'):
        it['w'] = it['d'] = min(it['w'], it['d'], .6)
    out += [it for it in items if it['kind'] not in ('cooktop', 'kitchen_sink')]
    for it in of('shower_set'):                                # Every shower stands behind a screen
        room = min(baths, key=lambda b: b[0].distance(at(it)))[0]
        if not any(max(g[2] - g[0], g[3] - g[1]) > .5 and box(*g).intersects(room) for g in panes):
            print(name, '!! shower without a screen', round(it['x'], 2), round(it['y'], 2))
    glass += [dict(r=g, unit=name, group=mine(name)) for g in panes]
for i, it in enumerate(out):
    if it['kind'] in ('tv_console', 'kitchen_run', 'wardrobe'):
        it['opts']['off'] = round(behind(it), 4)
    it['opts']['seed'] = i
    it['opts']['block'] = it.pop('block', '')
    it['group'] = mine(it['unit'])
for d in S['doors']:
    d['shut'] = d['kind'] == 'entry' and d['unit'] in SHUT
S.update(furniture=out, glass=glass)
(work / 'shell.json').write_text(json.dumps(S, ensure_ascii=False))
print(Counter(it['kind'] for it in out))
