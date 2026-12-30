"""Rooms of each home for the open plan: names, net areas, clear widths and the outline with the walls
round it. Reads floor.json and shell.json, writes assets/models/rooms.js.

    PY=~/.venvs/showroom-3d/bin/python
    $PY rooms.py [check.png]

Areas are net: inside the finished walls, without the walls themselves and without door openings. They add up to
less than the registered area of a home, which is measured to its walls and stays with the sales data.
"""
import json, sys
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polylabel, unary_union

from rooms_config import CAPS, HOMES, OUT, WORK

PING = .3025
REACH = .36                                                 # As far as an outer wall or parapet goes from the floor inside it
floor = json.loads((WORK / 'floor.json').read_text())
shell = json.loads((WORK / 'shell.json').read_text())
caps = shell['caps'] if isinstance(shell['caps'], dict) else {'main': shell['caps'], 'six': shell['caps6']}


def poly(q):
    return Polygon(q['outer'], q.get('holes', [])).buffer(0) if isinstance(q, dict) else Polygon(q).buffer(0)


def parts(g):
    return [g] if g.geom_type == 'Polygon' else [p for p in getattr(g, 'geoms', []) if p.geom_type == 'Polygon']


def join(polys):
    return unary_union([poly(q) for q in polys])


def tidy(g, by=.03):
    return g.buffer(-by, join_style=2).buffer(by, join_style=2)


walls = unary_union([join(floor.get('walls', []))] + [join(u['walls']) for u in floor['units'].values()])
sills = unary_union([poly(d['sill']).buffer(.02) for d in shell['doors'] if d.get('sill')])
solid = {k: join(v) for k, v in caps.items()}


def standing(level):
    """All walls and columns of a floor at the cut."""
    lived = [join(u['walls']) for n, u in floor['units'].items() if level != 1 or n in CAPS.get('lived', {}).get(1, HOMES)]
    return unary_union([solid[k] for k in CAPS.get(level, CAPS[0])] + [join(floor.get('walls', []))] + lived)


inside = {n: join(u['wood'] + u['bath']) for n, u in floor['units'].items()}
decks = {n: join(u['deck']) for n, u in floor['units'].items()}
terraces = {(t['unit'], t['floor']): join(t['polys']) for t in shell['terraces']}


def rooms_of(name):
    """Every closed space of a home, named by what stands in it."""
    unit, conf = floor['units'][name], HOMES[name]
    found = []
    beds = [Point(f['x'], f['y']) for f in unit['furniture'] if f['kind'].startswith('bed')]
    sofas = [Point(f['x'], f['y']) for f in unit['furniture'] if f['kind'].startswith('sofa')]
    baths = join(unit['bath'])
    for p in parts(tidy(inside[name].difference(walls).difference(sills))):
        if p.area < .6:
            continue
        kind = 'bath' if p.intersection(baths).area > p.area / 2 else 'bed' if any(p.contains(b) for b in beds) else \
            'living' if any(p.contains(s) for s in sofas) else '?'
        found.append({'kind': kind, 'shape': p})
    kinds = [r['kind'] for r in found]
    assert '?' not in kinds and kinds.count('living') == 1, (name, kinds)
    # The bath that opens into a bedroom is the master bath, and that bedroom the master bedroom. With two, the larger.
    pairs = []
    for d in shell['doors']:
        if d['unit'] != name or d['kind'] != 'bath':
            continue
        near = [r for r in found if r['shape'].distance(poly(d['sill'])) < .06]
        bath, bed = [r for r in near if r['kind'] == 'bath'], [r for r in near if r['kind'] == 'bed']
        if bath and bed:
            pairs.append((bed[0]['shape'].area, id(bed[0]), bed[0], bath[0]))
    main, suite = max(pairs)[2:]
    for r in found:
        r['name'] = {'bed': '主臥' if r is main else '臥室', 'bath': '主浴' if r is suite else '次浴' if r['kind'] == 'bath' else '', 'living': '客餐廳'}[r['kind']]
    living = next(r for r in found if r['kind'] == 'living')
    if conf.get('kitchen'):
        x0, x1, y0, y1 = conf['kitchen']
        kitchen = tidy(living['shape'].intersection(box(x0, y0, x1, y1)))
        kitchen = max(parts(kitchen), key=lambda p: p.area)
        assert 4 < kitchen.area < 7, (name, 'kitchen', kitchen.area)
        living['shape'] = max(parts(tidy(living['shape'].difference(kitchen))), key=lambda p: p.area)
        found.append({'kind': 'kitchen', 'name': '廚房', 'shape': kitchen})
    else:
        living['name'] = '客餐廚'                            # The kitchen stands along a wall of the living room
    for p in sorted(parts(decks[name]), key=lambda p: -p.area):
        # A service balcony is reached through a door, one in front of the living room through its window.
        door = any(o['kind'] == 'door' and LineString([o['a'], o['b']]).distance(p) < .3 for o in unit['openings'])
        found.append({'kind': 'deck', 'name': conf.get('deck') or ('工作陽台' if door else '陽台'), 'shape': p})
    return found


def widths(name, found):
    """Clear widths along the four sides, room by room as they come first when looking in from that side.
    A room that stands further back and overlaps the one in front is measured on a second line."""
    rooms = [r for r in found if r['kind'] != 'deck']
    x0, y0, x1, y1 = unary_union([r['shape'] for r in rooms]).bounds
    lines = []
    ends = {'up': y1, 'down': -y0, 'left': -x0, 'right': x1}
    for side in ('up', 'down', 'left', 'right'):
        level = side in ('up', 'down')
        a, b = (x0, x1) if level else (y0, y1)
        runs, step = [], .02
        n = int((b - a) / step)
        for i in range(n + 1):
            t = a + (i + .5) * step
            ray = LineString([(t, y0 - 1), (t, y1 + 1)]) if level else LineString([(x0 - 1, t), (x1 + 1, t)])
            first = None
            for k, r in enumerate(rooms):
                hit = r['shape'].intersection(ray)
                if hit.is_empty or hit.length < .3:
                    continue
                edge = {'up': hit.bounds[3], 'down': -hit.bounds[1], 'left': -hit.bounds[0], 'right': hit.bounds[2]}[side]
                if first is None or edge > first[0]:
                    first = (edge, k)
            k = first and first[1]
            if first and ends[side] - first[0] > 3.2:       # Too far behind this side to belong to it
                k = None
            if runs and runs[-1][0] == k:
                runs[-1][2] = t
            else:
                runs.append([k, t, t])
        for k, s, e in runs:
            if k is None or e - s < .8:
                continue
            # Exact ends, off the shape: the straight run of the room nearest to this side.
            shape = rooms[k]['shape']
            mid = (s + e) / 2
            if rooms[k]['kind'] == 'bath':                  # Past the shaft in its corner
                b = shape.bounds
                lines.append((side, round(b[0 if level else 1], 3), round(b[2 if level else 3], 3), {'up': b[3], 'down': -b[1], 'left': -b[0], 'right': b[2]}[side]))
                continue
            c = shape.intersection(LineString([(mid, y0 - 1), (mid, y1 + 1)]) if level else LineString([(x0 - 1, mid), (x1 + 1, mid)]))
            edge = {'up': c.bounds[3] - .3, 'down': c.bounds[1] + .3, 'left': c.bounds[0] + .3, 'right': c.bounds[2] - .3}[side]
            across = shape.intersection(LineString([(x0 - 1, edge), (x1 + 1, edge)]) if level else LineString([(edge, y0 - 1), (edge, y1 + 1)]))
            pieces = [across] if across.geom_type == 'LineString' else list(across.geoms)
            best = next(p for p in pieces if p.distance(Point(mid, edge) if level else Point(edge, mid)) < 1e-6)
            u, v = (best.bounds[0], best.bounds[2]) if level else (best.bounds[1], best.bounds[3])
            lines.append((side, round(u, 3), round(v, 3), {'up': c.bounds[3], 'down': -c.bounds[1], 'left': -c.bounds[0], 'right': c.bounds[2]}[side]))
    rows = []
    for side, u, v, edge in sorted(lines, key=lambda one: -one[3]):
        row = 0
        while any(s == side and r == row and u < q - .05 and p < v - .05 for s, p, q, r in rows):
            row += 1
        rows.append((side, u, v, row))
    return sorted(rows, key=lambda one: (['up', 'down', 'left', 'right'].index(one[0]), one[1]))


def outline(name, level):
    """The home with the walls round it: whole columns, but no more of a party wall than its thickness."""
    deck = unary_union([decks[name]] + [t for (n, f), t in terraces.items() if (n, f) == (name, level)])
    home = unary_union([inside[name], deck])
    others = unary_union([g for n, g in inside.items() if n != name] + [g for n, g in decks.items() if n != name]
                         + [join(floor['units'][name].get('rest', []))])
    everything = standing(level)
    near = home.buffer(REACH, join_style=2)
    thick = everything.buffer(-.19, join_style=2).buffer(.19, join_style=2)
    columns = unary_union([p for p in parts(thick) if p.distance(home) < .2 and p.area < 4])
    keep = unary_union([everything.intersection(near), columns])
    # Stubs of walls that only belong to a neighbour
    beyond = keep.difference(home.buffer(.17, join_style=2)).difference(columns)
    keep = keep.difference(unary_union([p for p in parts(beyond) if p.distance(others) < .12 and p.distance(deck) > .05]))
    windows = []
    for s in shell['sills'] + shell.get('glazing', []) + shell.get('windows', []):
        if s['unit'] == name:
            line = LineString([s['a'], s['b']])
            windows.append(line.buffer(REACH - .06, cap_style=2))
    gaps = unary_union([poly(d['sill']).buffer(.06, join_style=2) for d in shell['doors'] if d['unit'] == name and d.get('sill')])
    rail = deck.buffer(.24, join_style=2).difference(others.buffer(.1))
    shape = unary_union([home, keep, rail, gaps, *windows]).difference(others.difference(keep).difference(home))
    shape = shape.buffer(.06, join_style=2).buffer(-.12, join_style=2).buffer(.064, join_style=2)
    return square(max(parts(shape), key=lambda p: p.area), home)


def square(shape, home):
    """Joining walls leaves slanted corners behind. Every wall here is square, so they are cut back to a corner."""
    while True:
        ring = list(shape.exterior.coords)[:-1]
        for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
            if min(abs(a[0] - b[0]), abs(a[1] - b[1])) < .012:
                continue
            made = [max(parts(Polygon(ring[:i + 1] + [c] + ring[i + 1:], shape.interiors).buffer(0)), key=lambda p: p.area) for c in ((a[0], b[1]), (b[0], a[1]))]
            small, large = sorted(made, key=lambda p: p.area)
            shape = small if home.difference(small).area < .002 else large
            break
        else:
            return shape


def spot(room, conf):
    p = room['shape']
    if room['kind'] in ('living',):
        at = polylabel(p, .05)
    else:
        q = p.minimum_rotated_rectangle.centroid
        at = q if p.buffer(-.2).contains(q) else polylabel(p, .05)
    return [round(at.x, 2), round(at.y, 2)]


ring = lambda r: [[round(x, 3), round(y, 3)] for x, y in list(r.simplify(.002).coords)[:-1]]
homes, drawn = {}, {}
for name, conf in HOMES.items():
    found = rooms_of(name)
    order = {'living': 0, 'kitchen': 1, 'bed': 2, 'bath': 3, 'deck': 4}
    found.sort(key=lambda r: (order[r['kind']], -r['shape'].area))
    labels = []
    for r in found:
        at = conf.get('at', {}).get(r['name'] if r['name'] not in ('臥室',) else r['name'] + str(sum(l['name'] == '臥室' for l in labels) + 1), spot(r, conf))
        labels.append({'name': r['name'], 'ping': round(r['shape'].area * PING + 1e-6, 1), 'at': at})
    lines = widths(name, found)
    bounds = unary_union([r['shape'] for r in found if r['kind'] != 'deck']).bounds
    outlines = {}
    levels = sorted({0} | {f for n, f in terraces if n == name} | set(conf.get('levels', [])))
    for level in levels:
        shape = outline(name, level)
        outlines[level] = {'ring': ring(shape.exterior)}
        drawn[name, level] = shape
        if level:
            terrace = terraces.get((name, level))
            if terrace is not None:                         # By name only. Its area is on the card, from the sales data
                extra = [p for p in parts(tidy(terrace.difference(decks[name].buffer(.02)).difference(standing(level)))) if p.area > 1]
                spots = [polylabel(p, .05) for p in extra]
                outlines[level]['terraces'] = [[round(at.x, 2), round(at.y, 2)] for at in spots]
    homes[name] = {'rooms': labels, 'widths': lines, 'box': [round(v, 2) for v in bounds], 'outlines': outlines}
    print(name, ' '.join(f"{l['name']} {l['ping']}" for l in labels), '| 室內', round(sum(r['shape'].area for r in found if r['kind'] != 'deck') * PING, 2))
    print('   ', ' '.join(f'{s}:{v - u:.2f}' for s, u, v, _ in lines), {k: v.get('terraces') for k, v in outlines.items() if k})

text = '// Written by ' + str(Path(__file__).resolve().relative_to(OUT.parents[2])) + '. Do not edit.\n' \
    '// Plan metres. `ping` is the net area inside the walls. `widths` are clear, by side: from, to, and the row of the line.\n' \
    '// `outlines` by floor, 0 for all others: the home with the walls round it, and its terraces.\n' \
    'export const homes = {\n' + ''.join(f'    {n}: {json.dumps(h, ensure_ascii=False, separators=(",", ":"))},\n' for n, h in homes.items()) + '};\n'
OUT.write_text(text)
print(OUT, len(text))

if len(sys.argv) > 1:
    from PIL import Image, ImageDraw, ImageFont
    k, font = 62, ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc', 17)
    tiles = []
    for (name, level), shape in drawn.items():
        x0, y0, x1, y1 = shape.buffer(1).bounds
        im = Image.new('RGB', (int((x1 - x0) * k), int((y1 - y0) * k)), 'white')
        pen = ImageDraw.Draw(im)
        on = lambda c: [((x - x0) * k, (y1 - y) * k) for x, y in c]
        everything = standing(level)
        for p in parts(everything.intersection(box(x0, y0, x1, y1))):
            pen.polygon(on(p.exterior.coords), fill='#bbb')
            for h in p.interiors:
                pen.polygon(on(h.coords), fill='white')
        pen.polygon(on(shape.exterior.coords), fill='#f6e3c4')
        for h in shape.interiors:
            pen.polygon(on(h.coords), fill='white')
        for p in parts(everything.intersection(shape)):
            pen.polygon(on(p.exterior.coords), fill='#333')
            for h in p.interiors:
                pen.polygon(on(h.coords), fill='#f6e3c4')
        for r in homes[name]['rooms'] + [{'name': '露臺', 'ping': '', 'at': at} for at in homes[name]['outlines'][level].get('terraces', [])]:
            pen.text(on([r['at']])[0], f"{r['name']}\n{r['ping']}", fill='blue', font=font, anchor='mm', align='center')
        pen.text((6, 6), f'{name} {level or ""}', fill='black', font=font)
        tiles.append(im)
    cols, w, h = 5, max(t.width for t in tiles), max(t.height for t in tiles)
    sheet = Image.new('RGB', (w * cols, h * -(-len(tiles) // cols)), 'white')
    for i, t in enumerate(tiles):
        sheet.paste(t, (i % cols * w, i // cols * h))
    sheet.save(sys.argv[1])
    print(sheet.size)
