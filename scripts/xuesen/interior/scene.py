"""One furnished storey of the tower, cut 1.5 m above the floor.

blender -b -P scene.py -- [preview] [bake] [export]
Plan metres: X south-east, Y north-east, Z up from the finished floor. Reads shell.json from the work folder
(ignore/xuesen-interior) and writes assets/models/interior/floor.glb. Bake and export go in one run, so that the
light maps and the model share their second UV set.
"""
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.modules['shapely_free'] = type(sys)('shapely_free')
import models                                              # noqa: E402
from prims import Builder, box, quad, rbox, rod            # noqa: E402

stages = set(sys.argv[sys.argv.index('--') + 1:])
root = here.parents[2]
S = json.loads((root / 'ignore/xuesen-interior/shell.json').read_text())
tex = root / 'assets/models/interior'
work = root / 'ignore/xuesen-interior/bake'
work.mkdir(exist_ok=True)
CUT, t0 = S['cut'], time.time()
RES = 4096
MARGIN = float(next((s[7:] for s in stages if s.startswith('margin=')), .0006))


def log(*a):
    print(f'## {time.time() - t0:6.1f}s', *a, flush=True)


# Part -> material class and colour. Textured classes multiply the two.
WHITE = '#ffffff'
PARTS = {
    'asset': ('asset', WHITE),                              # Downloaded models carry their own texture
    'floor_wood': ('floor', WHITE), 'wood_oak': ('oak', WHITE), 'wood_light': ('plain', '#d9c19a'), 'wood_dark': ('plain', '#6b4e36'),
    'door_wood': ('oak', '#f3ead9'), 'frame': ('plain', '#b09a7d'), 'marble_white': ('marble', WHITE), 'stone_wall': ('marble', '#d9d7d3'),
    'stone_grey': ('marble', '#b9b7b3'), 'tile_bath': ('tile', WHITE), 'tile_deck': ('deck', WHITE), 'lobby': ('stone', '#cfc4b4'),
    'lift': ('plain', '#8d8984'), 'threshold': ('plain', '#8f8b84'), 'paint': ('plain', '#efe9df'), 'bath_s': ('stone', '#f6f5f2'),
    'bath_m': ('tile', WHITE), 'reveal': ('plain', '#efe9df'), 'lobby_wall': ('stone', '#ddd3c4'), 'ledge': ('plain', '#f4f1ea'),
    'entry': ('plain', '#5b4335'), 'fire': ('plain', '#8a7a69'), 'deck_door': ('plain', '#4b4e52'), 'cap': ('cap', '#2b2e31'), 'lid': ('cap', '#585c60'),
    'void': ('cap', '#6f757a'), 'void_line': ('cap', '#a9afb3'), 'rail': ('plain', '#b9bdc0'), 'glass': ('glass', '#dcebec'),
    'fabric_sofa': ('plain', '#e2d9ca'), 'fabric_pillow': ('plain', '#f2ece1'), 'fabric_accent': ('plain', '#a8896a'), 'fabric_bed': ('plain', '#f6f3ed'),
    'fabric_duvet': ('plain', '#f1ece2'), 'fabric_headboard': ('plain', '#b08a5f'), 'fabric_chair': ('plain', '#a9a6a0'), 'fabric_grey': ('plain', '#8d9093'),
    'rug': ('plain', '#ded6c8'), 'rug_fur': ('plain', '#a2978a'), 'metal_black': ('plain', '#2a2a2c'), 'metal_grey': ('plain', '#6c6f73'),
    'brass': ('plain', '#b48f58'), 'bronze': ('plain', '#6d543a'), 'chrome': ('plain', '#c9cdd0'), 'steel': ('plain', '#b4b7b9'), 'steel_dark': ('plain', '#a6a6a4'),
    'ceramic': ('plain', '#fbfbf9'), 'toilet_seat': ('plain', '#f2f2ef'), 'toilet_accent': ('plain', '#c4c7ca'), 'toilet_seam': ('plain', '#a5a5a2'),
    'ceramic_warm': ('plain', '#d7c8b2'), 'vase': ('plain', '#8f7a63'), 'stone_black': ('plain', '#34353a'), 'appliance_black': ('plain', '#17181b'),
    'screen': ('plain', '#121316'), 'screen_on': ('plain', '#40535f'), 'lacquer_white': ('plain', '#efece6'), 'kitchen_front': ('plain', '#d8d3ca'),
    'kitchen_counter': ('plain', '#f5f3ee'), 'kitchen_splash': ('plain', '#e6e0d5'), 'lamp_shade': ('glow', '#f5ead2'),
    'hex_m': ('plain', '#6b6555'), 'hex_s': ('plain', '#ecedea'), 'planter': ('plain', '#8d8c88'), 'soil': ('plain', '#4a4036'),
    'leaf_a': ('plain', '#6f9447'), 'leaf_b': ('plain', '#8fb356'), 'leaf_c': ('plain', '#557a3c'), 'leaf_d': ('plain', '#a9c46c'), 'blossom': ('plain', '#f4ead6'),
    'decor_a': ('plain', '#b9a88e'), 'decor_b': ('plain', '#5f6f6a'), 'decor_c': ('plain', '#e9e4da'), 'paper': ('plain', '#efe8da'),
    'cloth_a': ('plain', '#5d6b78'), 'cloth_b': ('plain', '#e8e1d5'), 'cloth_c': ('plain', '#b5846a'), 'cloth_d': ('plain', '#8f9a8a'),
    'cloth_e': ('plain', '#33383f'), 'cloth_f': ('plain', '#cdbba0'),
    'pot': ('plain', '#8d8c88'), 'plant_leaf': ('plain', '#5f8a45'),
    # Walls that face a balcony or the street, in the finish of the exterior model beside them (shell.py, exterior.py).
    # Colours and tile maps are those of scripts/xuesen/build.py: 6 x 24 cm graphite tile, ivory tile on the piers.
    'facade': ('brick', '#44474f'), 'facade_ivory': ('flute', '#dbd9d7'), 'facade_stone': ('stone', '#fffdfa'), 'facade_marble': ('marble', '#c6c6c5'),
    'facade_dark': ('plain', '#29292c'), 'facade_bronze': ('plain', '#a3855f'),
}
TEXTURES = {'asset': ('asset', 1, 1), 'floor': ('floor', 1.7, 1.7), 'oak': ('oak', 1.3, 1.3), 'marble': ('marble', 1.5, 1.5), 'tile': ('tile', 1.2, .6), 'stone': ('stone', 1.2, 1.2), 'deck': ('deck', 1.2, 1.2),
            'brick': ('brick', 1.92, 1.92), 'flute': ('flute', 1.92, 1.92)}
# 1F: the furnished plan of the sales drawings, once over the whole public floor (textures.py).
GROUND = next(f for f in S['floors'] if f['mat'] == 'ground')
TEXTURES['ground'] = ('ground', *GROUND['size'])
PARTS['ground'] = ('ground', '#ffffff')
CLASSES = ('asset', 'floor', 'oak', 'marble', 'tile', 'stone', 'deck', 'brick', 'flute', 'ground', 'plain', 'glow', 'cap', 'glass')


def linear(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


def material(name):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = .8
    col = nt.nodes.new('ShaderNodeVertexColor')
    col.layer_name = 'Color'
    link = col.outputs[0]
    if name in TEXTURES:
        file, u, v = TEXTURES[name]
        uv = nt.nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'UVMap'
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1 / u, 1 / v, 1)
        im = nt.nodes.new('ShaderNodeTexImage')
        im.image = bpy.data.images.load(str(tex / f'{file}.webp'), check_existing=True)
        mix = nt.nodes.new('ShaderNodeMix')
        mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
        mix.inputs[0].default_value = 1
        nt.links.new(uv.outputs[0], mp.inputs[0])
        nt.links.new(mp.outputs[0], im.inputs[0])
        nt.links.new(im.outputs[0], mix.inputs[6])
        nt.links.new(link, mix.inputs[7])
        link = mix.outputs[2]
    nt.links.new(link, bsdf.inputs['Base Color'])
    if name == 'glow':
        nt.links.new(link, bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = 0
    target = nt.nodes.new('ShaderNodeTexImage')
    target.name = 'BAKE'
    nt.nodes.active = target
    return mat


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
groups = {}


def add(B, name, group, uv=None):
    """Builder -> object with class materials and per-corner colours."""
    if not B.bm.faces:
        return None
    parts = list(B.parts)
    me = B.mesh(name, uv_world=uv)
    cls = [PARTS[p] for p in parts]
    idx = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('material_index', idx)
    tot = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_total', tot)
    me.materials.clear()
    for c in CLASSES:
        me.materials.append(material(c))
    me.polygons.foreach_set('material_index', np.array([CLASSES.index(c) for c, _ in cls], np.int32)[idx])
    table = np.array([[*linear(h), 1] for _, h in cls], np.float32)
    layer = me.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER')
    layer.data.foreach_set('color', table[np.repeat(idx, tot)].ravel())
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    groups.setdefault(group, []).append(ob)
    return ob


def flat(B, part, r, z):
    """Horizontal polygon with holes, facing up."""
    loops = [r['outer'], *r['holes']]
    pts = [p for q in loops for p in q]
    vs = [B.bm.verts.new((x, y, z)) for x, y in pts]
    before = set(B.bm.faces)
    shoelace = lambda q: abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]))) / 2
    want, got = shoelace(r['outer']) - sum(shoelace(h) for h in r['holes']), 0
    for tri in tessellate_polygon([[Vector((x, y, 0)) for x, y in q] for q in loops]):
        (a, b, c) = (Vector(pts[i]) for i in tri)
        area = (b - a).cross(c - a)
        got += abs(area) / 2
        if abs(area) < 1e-7:
            continue
        try:
            B.bm.faces.new([vs[i] for i in (tri if area > 0 else tri[::-1])])
        except ValueError:
            pass
    if abs(got - want) > .002 + want * .002:
        log(f'TESSELLATION {part}: {got:.3f} m2 for {want:.3f}, {len(r["holes"])} holes, bounds', np.min(r['outer'], 0).round(2), np.max(r['outer'], 0).round(2))
    B.tag_raw(before, part)


def wall(B, part, a, b, z0, z1):
    """Vertical face seen from the right-hand side of a -> b."""
    quad(B, part, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)])


def from_corner(ob, polys, start=None):
    """Start the tiles of each balcony at its own corner, or at the one given."""
    uv = ob.data.uv_layers['UVMap'].data
    lows = [(np.min(r['outer'], 0), np.max(r['outer'], 0)) for r in polys]
    for p in ob.data.polygons:
        lo = next(a for a, b in lows if (a - .01 < p.center[:2]).all() and (p.center[:2] < b + .01).all())
        for i in p.loop_indices:
            uv[i].uv -= Vector(start or lo)


# ---- Shell
spin = Matrix.Rotation(math.radians(90), 4, 'Z')
mine = lambda n: 'a8' if n == 'A8' else 'upper' if n in ('A1', 'A2', 'A3') else 'main'
for k, f in enumerate(S['floors']):
    B = Builder()
    for r in f['polys']:
        flat(B, 'floor_wood' if f['mat'] == 'wood' else f['mat'], r, 0)
    ob = add(B, f'floor{k}', f['group'], spin if f['rot'] else None)
    if ob and f['mat'] == 'tile_deck':
        from_corner(ob, f['polys'], f.get('start'))
    if f['mat'] == 'ground':
        from_corner(ob, f['polys'], f['origin'])
for k, f in enumerate(S['terraces']):
    B = Builder()
    for r in f['polys']:
        flat(B, f['mat'], r, 0)
    from_corner(add(B, f'well_{f["unit"]}', f'terrace{f["floor"]}'), f['polys'], f['start'])   # Not `terrace3`: Blender would rename the group
B = Builder()
for lift in S['lifts']:
    for r in lift:
        flat(B, 'lift', r, 0)
add(B, 'lifts', 'main')
for g, caps in S['caps'].items():
    B = Builder()
    for r in caps:
        flat(B, 'cap', r, CUT)
    for r in S['lids'].get(g, []):
        flat(B, 'lid', r, CUT - .035)
    add(B, f'caps_{g}', g)
B = Builder()
for r in S['void']:
    flat(B, 'void', r, 0)
for p, q in S['crosses']:
    p, q = Vector(p), Vector(q)
    s = (q - p).normalized().orthogonal() * .03
    quad(B, 'void_line', [(*(p - s), .01), (*(q - s), .01), (*(q + s), .01), (*(p + s), .01)])
add(B, 'void', 'void2')

name_of = {'lobby': 'lobby_wall', 'lift': 'lift'}
walls = {}
for f in S['faces']:
    wall(walls.setdefault(f['group'], Builder()), name_of.get(f['f'], f['f']), f['a'], f['b'], f.get('z0', 0), f.get('z', CUT))
for w in S['sills']:
    B = walls.setdefault(w['group'], Builder())
    a, b, n = Vector(w['a']), Vector(w['b']), Vector(w['n'])
    half = w['thick'] / 2 + .012
    inner, outer = -n * half, n * (w['thick'] / 2 - .02)
    part = w['f']
    p = [a + inner, b + inner]
    if (b - a).cross(n) < 0:                               # Seen from indoors: wall() faces the right-hand side of p[0] -> p[1]
        p.reverse()
    wall(B, part, p[0], p[1], 0, w['z'])
    q = [(*(a + inner), w['z']), (*(b + inner), w['z']), (*(b + outer), w['z']), (*(a + outer), w['z'])]
    quad(B, 'ledge' if part == 'paint' else part, q if (b - a).cross(outer - inner) > 0 else q[::-1])
    for p, q, finish in w.get('outer', []):                # On a balcony: the same wall from outside
        wall(B, finish, p, q, 0, w['z'])
for x0, y0, x1, y1 in S['rims']:                           # Low walls round A8's terrace on 1F. Heights of build.py, less the 6 cm the viewer lifts this model
    box(walls['ground'], 'facade', x0, x1, y0, y1, -.01, 1.14)
for g, B in walls.items():
    add(B, f'walls_{g}', g)


def balcony_door(B, width, t):
    """D3 of the B601 schedule (三合一鋁門, 90 x 220 cm), open 90 degrees: two lights of glass behind 2 cm bars at
    12 cm centres, 6 cm stiles and a knob on the middle rail."""
    part, top = 'deck_door', CUT + .006
    for x in (0, width - .05):
        box(B, part, x, x + .05, -t / 2, t / 2, 0, top)
    box(B, part, .05, width - .05, -t / 2, t / 2, 0, .10)
    leaf, y = width - .10, t / 2 - .02
    for a in (0, leaf - .06):
        box(B, part, .05, .09, y + a, y + a + .06, .11, top)
    for z, h in ((.11, .06), (.98, .07)):
        box(B, part, .05, .09, y + .06, y + leaf - .06, z, z + h)
    for z in [.27 + .12 * k for k in range(6)] + [1.14 + .12 * k for k in range(3)]:
        box(B, part, .057, .083, y + .06, y + leaf - .06, z, z + .02)
    for a, b in ((.17, .98), (1.05, CUT - .004)):
        box(B, 'glass', .0675, .0725, y + .06, y + leaf - .06, a, b)
    rod(B, 'chrome', (.005, y + leaf - .11, 1.015), (.135, y + leaf - .11, 1.015), .025, seg=12)


for k, d in enumerate(S['doors']):
    h, o, s = Vector(d['hinge']), Vector(d['other']), Vector(d['swing'])
    along = (o - h).normalized()
    width, t = (o - h).length, d['thick'] + .04             # Frames stand 8 mm out of the wall on both sides
    B = Builder()
    part = {'entry': 'entry'}.get(d['kind'], 'door_wood')
    trim = {'entry': 'entry'}.get(d['kind'], 'frame')
    if d['kind'] == 'deck':
        balcony_door(B, width, t)
    for x in (0, width - .035) if d['kind'] != 'deck' else ():
        box(B, trim, x, x + .035, -t / 2, t / 2, 0, CUT + .006)
    if d['kind'] == 'deck':
        pass
    elif d['kind'] == 'bath' or d.get('shut'):             # Shut, so the leaf does not stand in front of the basin, wardrobe or television
        y0, y1 = t / 2 - .055, t / 2 - .015
        box(B, part, .035, width - .035, y0, y1, .01, CUT + .006)
        for a, b in ((y1, y1 + .045), (y0 - .045, y0)):
            box(B, 'chrome', width - .17, width - .08, a, b, .98, 1.0)
    else:
        box(B, part, .035, .075, t / 2 - .02, t / 2 - .02 + width - .08, .01, CUT + .006)      # Leaf, open 90 degrees
        for side in (.005, .105):
            box(B, 'chrome', min(side, .075), max(side, .035), t / 2 + width - .19, t / 2 + width - .165, .98, 1.0)
    M = Matrix(((along.x, s.x, 0, h.x), (along.y, s.y, 0, h.y), (0, 0, 1, 0), (0, 0, 0, 1)))
    B.transform(M, flip=M.determinant() < 0)
    add(B, f'door{k}', mine(d['unit']))

for k, g in enumerate(S['glass']):
    x0, y0, x1, y1 = g['r']
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    B = Builder()
    if x1 - x0 > y1 - y0:
        box(B, 'glass', x0, x1, cy - .006, cy + .006, .02, CUT - .02)
        box(B, 'rail', x0, x1, cy - .012, cy + .012, CUT - .02, CUT)
    else:
        box(B, 'glass', cx - .006, cx + .006, y0, y1, .02, CUT - .02)
        box(B, 'rail', cx - .012, cx + .012, y0, y1, CUT - .02, CUT)
    add(B, f'glass{k}', g['group'])

# ---- Lifts and stairs
B = Builder()
for lift in S['lifts']:                                    # Cars, their doors on the lobby side
    xs = [p[0] for r in lift for p in r['outer']]
    ys = [p[1] for r in lift for p in r['outer']]
    x0, x1, y0, y1 = min(xs) + .12, max(xs) - .12, min(ys) + .3, max(ys) - .12
    for a, b, c, e in ((x0, x1, y1 - .04, y1), (x0, x0 + .04, y0, y1 - .04), (x1 - .04, x1, y0, y1 - .04)):
        box(B, 'steel', a, b, c, e, .02, CUT - .03)
    box(B, 'lift', x0 + .01, x1 - .01, y0 + .01, y1 - .01, 0, .03)
    c = (x0 + x1) / 2
    for a, b in ((c - .5, c - .006), (c + .006, c + .5)):
        box(B, 'steel_dark', a, b, min(ys) + .06, min(ys) + .1, .02, CUT - .03)
for p, q in S['treads']:                                   # The open stairs, as lines on the floor
    p, q = Vector(p), Vector(q)
    s = (q - p).normalized().orthogonal() * .012
    quad(B, 'metal_grey', [(*(p - s), .006), (*(q - s), .006), (*(q + s), .006), (*(p + s), .006)])
add(B, 'core', 'main')

# ---- Furniture
lamps = []
for i, it in enumerate(S['furniture']):
    B = Builder()
    o = dict(it['opts'], H=CUT)
    models.MODELS[it['kind']](B, it['w'], it['d'], o)
    fx, fy = it['front']
    M = Matrix.Translation((it['x'], it['y'], .001)) @ Matrix.Rotation(math.atan2(fy, fx) + math.pi / 2, 4, 'Z')
    if it['mirror']:
        M = M @ Matrix.Scale(-1, 4, (1, 0, 0))
    B.transform(M, flip=it['mirror'])
    # Grain runs along the width of each piece, and no two pieces share a cut.
    uv = Matrix.Rotation(math.radians(90), 4, 'Z') @ Matrix.Translation((i * .37 % 1, i * .61 % 1, 0)) @ M.inverted()
    add(B, f'f{i}', it['group'], uv)
    lamps += [M @ Vector(p[:3]) for p in o.get('_lamps', [])]
log('built', sum(len(v) for v in groups.values()), 'objects')


# ---- Drop what can never be seen from above
storey = [r for g in ('main', 'upper', 'a8', 'front8') for r in S['caps'][g]]
ring_set = lambda rs: [(np.array(r['outer']), [np.array(h) for h in r['holes']]) for r in rs]
solids = ring_set(storey)


def within(P, ring):
    a, b = ring, np.roll(ring, -1, 0)
    c = np.zeros(len(P), bool)
    for (ax, ay), (bx, by) in zip(a, b):
        m = (ay > P[:, 1]) != (by > P[:, 1])
        c[m] ^= P[m, 0] < (bx - ax) * (P[m, 1] - ay) / (by - ay) + ax
    return c


def in_wall(P, solids=solids):
    c = np.zeros(len(P), bool)
    for outer, holes in solids:
        lo, hi = outer.min(0), outer.max(0)
        m = np.flatnonzero(((P >= lo) & (P <= hi)).all(1))
        if not len(m):
            continue
        t = within(P[m], outer)
        for h in holes:
            t &= ~within(P[m], h)
        c[m] |= t
    return c


def join(obs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    return ob


parts = {}
for g, obs in groups.items():
    ob = join(obs, g)
    me = ob.data
    n = len(me.polygons)
    N, C = np.empty(n * 3, np.float32), np.empty(n * 3, np.float32)
    me.polygons.foreach_get('normal', N)
    me.polygons.foreach_get('center', C)
    N, C = N.reshape(-1, 3), C.reshape(-1, 3)
    gone = N[:, 2] < -.35
    side = np.abs(N[:, 2]) < .3
    skip = np.array([m.name in ('cap', 'glass') for m in me.materials])
    mi = np.empty(n, np.int32)
    me.polygons.foreach_get('material_index', mi)
    gone &= np.array([m.name != 'asset' for m in me.materials])[mi]                  # assets.py has dropped theirs
    gone |= side & ~skip[mi] & in_wall(C[:, :2] + N[:, :2] * .03, ring_set(S['caps'][g]) if g in ('void2', 'ground') else solids)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(gone)], context='FACES')
    bm.to_mesh(me)
    bm.free()
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    log(g, 'triangles', tris, 'dropped faces', int(gone.sum()))
    parts[g] = ob

# ---- Light
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'METAL'
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == 'METAL'
scene.cycles.device = 'GPU'
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 4
scene.cycles.sample_clamp_indirect = 5
world = bpy.data.worlds.new('World')
world.use_nodes = True
scene.world = world
sky = world.node_tree.nodes['Background']
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
sun.data.angle = math.radians(11)
sun.rotation_euler = Vector((.42, -.62, -1.15)).to_track_quat('-Z', 'Y').to_euler()
scene.collection.objects.link(sun)

# Ceiling and upper walls, so that lamps stay in their own room.
B = Builder()
for r in storey:
    for q in [r['outer'], *r['holes']]:
        for a, b in zip(q, q[1:] + q[:1]):
            quad(B, 'paint', [(*a, CUT), (*b, CUT), (*b, 2.75), (*a, 2.75)])
quad(B, 'paint', [(-17, -17, 2.75), (17, -17, 2.75), (17, 17, 2.75), (-17, 17, 2.75)])
shade = add(B, 'shade', 'shade')
lights = []


def lamp(p, watts, size):
    d = bpy.data.lights.new('lamp', 'POINT')
    d.energy, d.shadow_soft_size = watts, size
    ob = bpy.data.objects.new('lamp', d)
    ob.location = p
    scene.collection.objects.link(ob)
    lights.append(ob)


rooms = [(np.array(r['outer']), f['mat']) for f in S['floors'] if f['mat'] in ('wood', 'tile_bath', 'lobby') and f['group'] != 'void2' for r in f['polys']]
for ring, mat in rooms:
    lo, hi = ring.min(0), ring.max(0)
    step = .9 if mat == 'tile_bath' else 1.5
    X, Y = np.meshgrid(np.arange(lo[0] + step / 2, hi[0], step), np.arange(lo[1] + step / 2, hi[1], step))
    P = np.stack([X.ravel(), Y.ravel()], 1)
    ok = within(P, ring)
    for k in range(8):
        ok &= ~in_wall(P + .42 * np.array([math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)]))
    for x, y in P[ok]:
        lamp((x, y, 2.55), 15 if mat == 'tile_bath' else 24, .12)
for p in lamps:
    lamp(p, 9, .07)
log('lamps', len(lights))


def mode(day):
    sky.inputs[0].default_value = (1, 1, 1, 1) if day else (.5, .65, 1, 1)
    sky.inputs[1].default_value = .62 if day else .015
    sun.data.energy = 2.1 if day else 0
    sun.hide_render = not day
    shade.hide_render = day
    for o in lights:
        o.hide_render = day


if 'preview' in stages:
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.type = 'ORTHO'
    cam.rotation_euler = (0, 0, 0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'JPEG'
    mode(True)
    always = ('main', 'a8', 'front8')
    views = {'std': (*always, 'upper'), '3f': (*always, 'upper', 'terrace3'), '2f': (*always, 'terrace2', 'void2'), '1f': ('a8', 'ground')}
    shots = [('std', 0, 0, 33, 2400, 2400), ('3f', 0, 0, 33, 2000, 2000), ('2f', 0, 0, 33, 2000, 2000), ('1f', 0, 0, 33, 2000, 2000)]
    shots += [(n.lower(), x, y, 12.5, 1500, 1500) for n, x, y in (('A1', .8, 9.2), ('A2', 10.2, 9.2), ('A3', 10.2, -.3), ('A5', 10.2, -8.6), ('A6', 1.2, -8.6),
                                                                 ('A7', -10.2, -9.2), ('A8', -10.2, .3))]
    wanted = {s[5:] for s in stages if s.startswith('view=')}
    for tag, x, y, s, w, h in shots:
        if wanted and tag not in wanted:
            continue
        on = views.get(tag, views['std'])
        for g, ob in parts.items():
            ob.hide_render = g not in on
        cam.location, cam.data.ortho_scale = (x, y, 20), s
        scene.render.resolution_x, scene.render.resolution_y = w, h
        scene.render.filepath = str(work / f'top_{tag}.jpg')
        bpy.ops.render.render(write_still=True)
        log('preview', tag)
    for ob in parts.values():
        ob.hide_render = False

baked = [ob for g, ob in parts.items() if g != 'shade']
if stages & {'bake', 'export', 'uvplot'}:
    for ob in baked:
        me = ob.data
        me.uv_layers.active = me.uv_layers.new(name='LM')
        me.uv_layers['UVMap'].active_render = True
    bpy.ops.object.select_all(action='DESELECT')
    for ob in baked:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = baked[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    log('unwrapped')
    # Spend the pixels on floors and tops. Unlit classes need none.
    for ob in baked:
        bm = bmesh.from_edit_mesh(ob.data)
        uv = bm.loops.layers.uv['LM']
        names = [m.name for m in ob.data.materials]
        # Whole islands at a time: single triangles of a curved surface would come apart and bleed into each other.
        done = set()
        for start in bm.faces:
            if start in done:
                continue
            done.add(start)
            stack, island = [start], []
            while stack:
                f = stack.pop()
                island.append(f)
                for l in f.loops:
                    a, b = l[uv].uv, l.link_loop_next[uv].uv
                    for o in l.link_loops:
                        g = o.face
                        if g in done or g.material_index != f.material_index:
                            continue
                        p, q = o[uv].uv, o.link_loop_next[uv].uv
                        if l.vert is not o.vert:
                            p, q = q, p
                        if (a - p).length < 1e-6 and (b - q).length < 1e-6:
                            done.add(g)
                            stack.append(g)
            size = sum(f.calc_area() for f in island)
            steep = sum(f.calc_area() for f in island if abs(f.normal.z) < .3)
            k = .02 if names[start.material_index] in ('cap', 'glass', 'glow') else 1 - .5 * steep / max(size, 1e-9)
            if k > .99:
                continue
            loops = [l for f in island for l in f.loops]
            u = sum((l[uv].uv for l in loops), Vector((0, 0))) / len(loops)
            for l in loops:
                l[uv].uv = u + (l[uv].uv - u) * k
        bmesh.update_edit_mesh(ob.data)
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=MARGIN)
    bpy.ops.object.mode_set(mode='OBJECT')
    area = used = 0
    for ob in baked:
        uv = ob.data.uv_layers['LM'].data
        for p in ob.data.polygons:
            if p.normal.z > .9 and p.area > .05:
                q = [uv[i].uv for i in p.loop_indices]
                used += abs(sum(a.cross(b) for a, b in zip(q, q[1:] + q[:1]))) / 2
                area += p.area
    if 'uvplot' in stages:
        tri = [([tuple(uv[i].uv) for i in p.loop_indices], ob.data.materials[p.material_index].name, p.area)
               for ob in baked for uv in [ob.data.uv_layers['LM'].data] for p in ob.data.polygons]
        json.dump(tri, open(work / 'uv.json', 'w'))
    log(f'packed, floors get {math.sqrt(used / area) * RES:.0f} px/m')

if 'check' in stages:                                      # For coplanar.py: every triangle with its finish
    T, names, colours, where = [], [], [], []
    for ob in baked:
        me = ob.data
        me.calc_loop_triangles()
        V, C = np.array([ob.matrix_world @ v.co for v in me.vertices]), me.color_attributes['Color'].data
        for t in me.loop_triangles:
            T.append(V[list(t.vertices)])
            names.append(me.materials[t.material_index].name)
            colours.append(tuple(C[t.loops[0]].color)[:3])
            where.append(ob.name)
    np.savez(work / 'triangles.npz', T=np.array(T, np.float32), finish=names, colour=np.array(colours, np.float32), group=where)
    log('triangles', len(T))

if 'bake' in stages:
    scene.cycles.use_denoising = False
    for tag, day, spp in (('day', True, 160), ('night', False, 224)):
        mode(day)
        sun.hide_render, sun.data.energy = True, 0             # Skylight alone. The viewer adds the sun for the hour it shows.
        scene.cycles.samples = spp
        img = bpy.data.images.new(tag, RES, RES, float_buffer=True, alpha=False)
        img.colorspace_settings.name = 'Non-Color'
        for ob in baked:
            ob.data.uv_layers.active = ob.data.uv_layers['LM']
        for c in CLASSES:
            n = material(c).node_tree.nodes['BAKE']
            n.image = img
            material(c).node_tree.nodes.active = n
        bpy.ops.object.select_all(action='DESELECT')
        # 2F is lit without the homes that start on 3F, and they without the walls around the void. 1F has A8 alone
        # beside its public rooms.
        passes = ((['void2'], ['upper', 'terrace3', 'ground']),
                  (['ground'], [g for g in parts if g not in ('ground', 'a8', 'shade')]),
                  ([g for g in parts if g not in ('void2', 'ground', 'shade')], ['void2', 'ground']))
        for group, absent in passes:
            bpy.ops.object.select_all(action='DESELECT')
            for g in group:
                parts[g].select_set(True)
            bpy.context.view_layer.objects.active = parts[group[0]]
            for g in absent:
                parts[g].hide_render = True
            # No margin: each object is written on its own and would paint over the edges of the ones before it.
            # post.py fills the gaps.
            bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, use_clear=False, margin=0)
            for g in absent:
                parts[g].hide_render = False
        a = np.empty(RES * RES * 4, np.float32)
        img.pixels.foreach_get(a)
        np.save(work / f'{tag}.npy', a.reshape(RES, RES, 4)[::-1, :, :3].astype(np.float16))
        log('baked', tag, spp)

if 'export' in stages:
    bpy.ops.object.select_all(action='DESELECT')
    for g, ob in parts.items():
        if g == 'shade':
            continue
        ob.select_set(True)
        me = ob.data
        me.uv_layers.active = me.uv_layers['UVMap']
        used = {p.material_index for p in me.polygons}
        for i in reversed(range(len(me.materials))):
            if i not in used:
                me.materials.pop(index=i)
    for c in CLASSES:                                      # Textures travel separately
        nt = material(c).node_tree
        for n in list(nt.nodes):
            if n.type == 'TEX_IMAGE':
                nt.nodes.remove(n)
    path = tex / 'floor.glb'
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format='GLB', use_selection=True, export_normals=False, export_texcoords=True, export_yup=True,
        export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_materials='EXPORT', export_image_format='NONE',
        export_cameras=False, export_lights=False, export_animations=False, export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=7, export_draco_position_quantization=14, export_draco_texcoord_quantization=13, export_draco_color_quantization=8)
    log('exported', f'{path.stat().st_size / 1e6:.2f} MB')
