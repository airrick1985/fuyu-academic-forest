"""Downloaded furniture -> assets.npz (light meshes) and asset.png (one shared texture, textures.py makes the webp).

blender -b -P assets.py -- <folder for the downloaded files> [out]
Amazon Berkeley Objects and, for the beds, Sketchfab models in Objaverse 1.0. All CC BY 4.0, see CREDITS.txt.
Each model ends up with its width along x, its front towards -y and its feet at z = 0.
"""
import json
import math
import sys
import urllib.request
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

here = Path(__file__).resolve().parent
args = sys.argv[sys.argv.index('--') + 1:]
src = Path(args[0])
out = Path(args[1]).resolve() if len(args) > 1 else here
URL = 'https://amazon-berkeley-objects.s3.amazonaws.com/3dmodels/original/{}/{}.glb'
WIDE, HIGH, PAD = 2048, 3072, 8
# key: ASIN, turn, mirrored, triangles, atlas cell (x, y, size), colour of the main surface
MODELS = {
    'sofa_block': ('B07BW8MJQT', 90, False, 6000, (0, 0, 1024), (226, 219, 207)),
    'sofa_round': ('B07K8Z4VGB', 0, True, 5500, (1024, 0, 1024), (222, 214, 202)),
    'sofa_three': ('B075NP5K3L', 0, False, 5000, (0, 1024, 1024), (230, 226, 218)),
    'chair': ('B07QBQCG6J', 0, False, 1200, (1024, 1024, 512), (170, 168, 164)),
    'table_oak': ('B07K7M4X4T', 0, False, 1400, (1536, 1024, 512), None),
    'table_marble': ('B07QNWMF2M', 0, False, 1500, (1024, 1536, 512), (226, 227, 226)),
    'pillow_plain': ('B07JLGCKKJ', 0, False, 500, (1536, 1536, 256), (186, 164, 138)),
    'pillow_stripe': ('B074VLPC1Z', 0, False, 500, (1792, 1536, 256), None),
}
# key: path in Objaverse, turn, triangles, atlas cell
BEDS = {
    'bed_oak': ('glbs/000-032/fe3c50e1eb7b4b0eafa647598ca53f11.glb', 90, 4800, (0, 2048, 1024)),
    'bed_soft': ('glbs/000-053/e21e4188d2334babb7540fc75cfef22f.glb', 180, 3600, (1024, 2048, 1024)),
}
atlas = np.full((HIGH, WIDE, 3), .5, np.float32)
store = {}


def image(node):
    while node.type != 'TEX_IMAGE':
        node = next(s.links[0].from_node for s in node.inputs if s.links)
    return node.image


def pixels(im, n):
    """Area-averaged to n x n, row 0 at the bottom, encoded values."""
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[..., :3]
    if w < n:
        a = np.repeat(np.repeat(a, n // w, 0), n // w, 1)
        w = h = n
    k = w // n
    return a[:n * k, :n * k].reshape(n, k, n, k, 3).mean((1, 3))


def drop_hidden(bm, tree, rays, rings=0):
    """Delete the faces that no view from above can reach, except for some rings around the visible ones."""
    bm.normal_update()
    seen = set()
    for face in bm.faces:
        c, n = face.calc_center_median(), face.normal
        if any(r.dot(n) > .02 and tree.ray_cast(c + n * 3e-4, r)[0] is None for r in rays):
            seen.add(face)
    for _ in range(rings):
        seen |= {f_ for face in seen for v in face.verts for f_ in v.link_faces}
    bmesh.ops.delete(bm, geom=[face for face in bm.faces if face not in seen], context='FACES')


for key, (asin, turn, mirror, budget, cell, tone) in MODELS.items():
    f = src / f'{asin}.glb'
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL.format(asin[-1], asin), f)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(f))
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    assert len(meshes) == 1 and len(meshes[0].data.materials) == 1, key
    ob = meshes[0]
    ob.data.transform(ob.matrix_world)
    ob.parent = None
    ob.matrix_world = Matrix()
    me = ob.data
    M = Matrix.Rotation(math.radians(turn), 4, 'Z')
    if mirror:
        M = Matrix.Scale(-1, 4, (1, 0, 0)) @ M
    me.transform(M)
    if mirror:
        me.flip_normals()
    P = np.array([v.co for v in me.vertices])
    lo, hi = P.min(0), P.max(0)
    me.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    for p in me.polygons:
        p.use_smooth = True

    # ---- Light the original under an even sky, so seams and folds end up in the texture
    mat = me.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    size = cell[2]
    inner = size - 2 * PAD
    base = pixels(image(bsdf.inputs['Base Color'].links[0].from_node), size)
    for name in ('Base Color', 'Metallic', 'Roughness'):
        for l in list(bsdf.inputs[name].links):
            nt.links.remove(l)
    bsdf.inputs['Base Color'].default_value = (1, 1, 1, 1)
    bsdf.inputs['Metallic'].default_value, bsdf.inputs['Roughness'].default_value = 0, 1
    target = bpy.data.images.new('shade', size, size, float_buffer=True, alpha=False)
    target.colorspace_settings.name = 'Non-Color'
    node = nt.nodes.new('ShaderNodeTexImage')
    node.image = target
    nt.nodes.active = node
    world = bpy.data.worlds.new('w')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
    scene.world = world
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'METAL'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = 64
    scene.world.light_settings.distance = .25
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT'}, margin=400, margin_type='EXTEND')
    shade = pixels(target, size).mean(-1)
    open_ = np.quantile(shade[shade > .02], .9)
    shade = np.clip(shade / open_, 0, 1) ** .55             # The room light adds its own shadows later
    if tone:                                                # Pull the main surface to the colour scheme
        hist = base.reshape(-1, 3)
        main = np.median(hist[np.abs(hist - np.median(hist, 0)).max(1) < .12], 0)
        if key == 'table_marble':                           # The brass fills most of this one
            main = np.median(hist[(hist[:, 2] > hist[:, 0]) & (hist.min(1) > .5)], 0)
        near = np.clip(1 - (np.abs(base - main).max(-1) - .16) / .1, 0, 1)[..., None]
        base = base * (1 + near * (np.array(tone) / 255 / main - 1))
    if key == 'chair':                                      # Legs from red brown to walnut
        red = np.clip((base[..., 0] - base[..., 2] - .1) / .1, 0, 1)[..., None] * .75
        base = base * (1 - red) + base.mean(-1, keepdims=True) * np.array([1.28, .98, .76]) * red
    # The piping of the square sofa is too thin to carry its own shadow.
    tile = np.clip(base, 0, 1) * np.clip(shade, .82 if key == 'sofa_block' else .42, 1)[..., None]
    i = (np.arange(inner) + .5) / inner * size - .5
    i = np.clip(np.round(i).astype(int), 0, size - 1)
    tile = np.pad(tile[np.ix_(i, i)], ((PAD, PAD), (PAD, PAD), (0, 0)), 'edge')
    x, y, _ = cell                                          # From the top left, as in the finished file
    atlas[HIGH - y - size:HIGH - y, x:x + size] = tile

    # ---- Keep what can be seen from above, then thin it out
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    rays = [Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
            for e, n in ((.14, 12), (.45, 12), (.85, 10), (1.3, 5)) for a in (2 * math.pi * (k + e) / n for k in range(n))]
    full = len(bm.faces)
    drop_hidden(bm, tree, rays)
    # Remember each piece of the texture on its own. Thinning mixes up coordinates where pieces meet.
    bmesh.ops.triangulate(bm, faces=bm.faces)
    layer = bm.loops.layers.uv.active
    island, pieces = {}, []
    for start in bm.faces:
        if start in island:
            continue
        stack, piece = [start], []
        island[start] = len(pieces)
        while stack:
            face = stack.pop()
            piece.append(face)
            for lp in face.loops:
                for other in lp.link_loops:
                    if lp.vert is other.vert:
                        same = (lp, other), (lp.link_loop_next, other.link_loop_next)
                    else:
                        same = (lp, other.link_loop_next), (lp.link_loop_next, other)
                    if other.face not in island and all((a[layer].uv - b[layer].uv).length < 1e-5 for a, b in same):
                        island[other.face] = len(pieces)
                        stack.append(other.face)
        pieces.append(piece)
    # The piping has only its own shadow to show. Its surroundings lend it their texture. The legs keep theirs.
    order = list(bm.faces)
    if key == 'sofa_block':
        order = [face for piece in pieces for face in piece
                 if sum(g.calc_area() for g in piece) > .012 or min(v.co.z for g in piece for v in g.verts) < .12]
    flat_tree = BVHTree.FromPolygons([l.vert.co.copy() for f_ in order for l in f_.loops], [(3 * k, 3 * k + 1, 3 * k + 2) for k in range(len(order))])
    which = [island[f_] for f_ in order]
    corner = [[([l.vert.co.copy() for l in f_.loops], [Vector((*l[layer].uv, 0)) for l in f_.loops]) for f_ in piece] for piece in pieces]
    trees = {}
    bm.to_mesh(me)
    bm.free()
    kept = len(me.polygons)
    if key == 'sofa_block':                                 # Its piping is loose, with gaps to look through: fuse it
        mod = ob.modifiers.new('skin', 'SOLIDIFY')
        mod.thickness, mod.offset = .016, -.7
        mod = ob.modifiers.new('fuse', 'REMESH')
        mod.mode, mod.voxel_size = 'VOXEL', .006
        mod = ob.modifiers.new('less', 'DECIMATE')
        mod.ratio = .12
        for mod in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        me = ob.data
        bm = bmesh.new()
        bm.from_mesh(me)
        drop_hidden(bm, BVHTree.FromBMesh(bm), rays, 2)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=24)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        print('## fused', len(me.polygons), flush=True)
    mod = ob.modifiers.new('thin', 'DECIMATE')
    mod.ratio = min(1, budget / len(me.polygons))
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier='thin')
    me = ob.data
    me.calc_loop_triangles()
    tri = np.array([t.vertices for t in me.loop_triangles], np.int32)
    V = [v.co.copy() for v in me.vertices]
    uv = np.empty((len(tri), 3, 2), np.float32)
    known = {}
    for k, t in enumerate(tri):
        pts = [V[q] for q in t]
        centre = (pts[0] + pts[1] + pts[2]) / 3
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
        near = flat_tree.find_nearest_range(centre, .03)
        near = [h for h in near if h[1].dot(n) > .5] or near or [flat_tree.find_nearest(centre)]
        near = {which[h[2]] for h in near}
        for piece in near - trees.keys():
            c = corner[piece]
            trees[piece] = BVHTree.FromPolygons([p for a, _ in c for p in a], [(3 * m, 3 * m + 1, 3 * m + 2) for m in range(len(c))])
        # The piece that lies under the whole triangle, not only under its centre
        piece = min(near, key=lambda q: sum(trees[q].find_nearest(p.lerp(centre, .1))[3] for p in pts) + trees[q].find_nearest(centre)[3])
        for m, q in enumerate(t.tolist()):                  # One value for each point and piece, so triangles share it
            if (q, piece) not in known:
                at, _, face, _ = trees[piece].find_nearest(V[q])
                a, b = corner[piece][face]
                known[q, piece] = tuple(barycentric_transform(at, *a, *b)[:2])
            uv[k, m] = known[q, piece]
    assert uv.min() > -.01 and uv.max() < 1.01, (key, uv.min(), uv.max())
    uv = (np.clip(uv, 0, 1) * inner + PAD + [x, HIGH - y - size]) / [WIDE, HIGH]
    store[key + '_v'] = np.array([v.co for v in me.vertices], np.float32)
    store[key + '_t'] = tri
    store[key + '_uv'] = uv.astype(np.float32)
    P = store[key + '_v']
    print('##', key, asin, len(pieces), 'pieces,', 'faces', full, '-> seen', kept, '->', len(tri), 'size', (P.max(0) - P.min(0)).round(3), flush=True)


# ---- Beds: many parts and materials. Colour and folds go from the full model onto a light copy of it.
def gpu(samples):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'METAL'
    scene.cycles.device, scene.cycles.samples = 'GPU', samples
    world = scene.world = bpy.data.worlds.new('w')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)


def linear(rgb):
    return (*(((c / 255 + .055) / 1.055) ** 2.4 if c > 10 else c / 3294.6 for c in rgb), 1)


LINEN, CAMEL, TAUPE, OATMEAL = (243, 239, 231), (176, 142, 108), (150, 139, 126), (203, 189, 170)
for key, (path, turn, budget, cell) in BEDS.items():
    f = src / f'{key}.glb'
    if not f.exists():
        urllib.request.urlretrieve('https://huggingface.co/datasets/allenai/objaverse/resolve/main/' + path, f)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(f))
    parts = [o for o in bpy.data.objects if o.type == 'MESH']
    for o in parts:
        o.data = o.data.copy()
        o.data.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix()
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = high = parts[0]
    bpy.ops.object.join()
    me = high.data
    me.transform(Matrix.Rotation(math.radians(turn), 4, 'Z'))
    P = np.array([v.co for v in me.vertices])
    lo, hi = P.min(0), P.max(0)
    k = 2.3 / (hi[1] - lo[1])                               # Full size in metres
    me.transform(Matrix.Scale(k, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    for p in me.polygons:
        p.use_smooth = True

    # Colours
    def paint(mat, rgb):
        bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        for l in list(bsdf.inputs['Base Color'].links):
            mat.node_tree.links.remove(l)
        bsdf.inputs['Base Color'].default_value = linear(rgb)

    if key == 'bed_oak':
        for m in me.materials:
            if m.name.startswith('Fabric'):
                paint(m, CAMEL if m.name.startswith('Fabric2') else LINEN)
    else:                                                   # One mesh, one texture: paint by loose part
        base = me.materials[0]
        names = {}
        for name, rgb in (('linen', LINEN), ('runner', TAUPE), ('frame', OATMEAL)):
            m = base.copy()
            m.name = name
            paint(m, rgb)
            me.materials.append(m)
            names[name] = len(me.materials) - 1
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        done = set()
        for start in bm.faces:
            if start in done:
                continue
            done.add(start)
            stack, part = [start], []
            while stack:
                g = stack.pop()
                part.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in done:
                            done.add(h)
                            stack.append(h)
            name = {1472: 'frame', 508: 'frame', 656: 'runner'}.get(len(part), 'linen')
            for g in part:
                g.material_index = names[name]
        bm.to_mesh(me)
        bm.free()
    for m in me.materials:
        for node in m.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                for name in ('Metallic', 'Roughness'):
                    for l in list(node.inputs[name].links):
                        m.node_tree.links.remove(l)
                node.inputs['Metallic'].default_value, node.inputs['Roughness'].default_value = 0, 1
                for l in list(node.inputs['Alpha'].links):
                    m.node_tree.links.remove(l)
                node.inputs['Alpha'].default_value = 1

    # The light copy
    low = high.copy()
    low.data = high.data.copy()
    low.name = 'low'
    bpy.context.scene.collection.objects.link(low)
    bm = bmesh.new()
    bm.from_mesh(low.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    full = len(bm.faces)
    rays = [Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
            for e, n in ((.14, 12), (.45, 12), (.85, 10), (1.3, 5)) for a in (2 * math.pi * (k_ + e) / n for k_ in range(n))]
    drop_hidden(bm, BVHTree.FromBMesh(bm), rays, 1)
    bm.to_mesh(low.data)
    bm.free()
    kept = len(low.data.polygons)
    bpy.ops.object.select_all(action='DESELECT')
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    if kept > 50000:
        # A finely layered model gets one skin. Thinned on their own, its sheets would poke through each other.
        mod = low.modifiers.new('skin', 'SOLIDIFY')
        mod.thickness, mod.offset = .02, -.8
        mod = low.modifiers.new('fuse', 'REMESH')
        mod.mode, mod.voxel_size = 'VOXEL', .008
        mod = low.modifiers.new('less', 'DECIMATE')
        mod.ratio = .15
        for mod in list(low.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        bm = bmesh.new()
        bm.from_mesh(low.data)
        drop_hidden(bm, BVHTree.FromBMesh(bm), rays, 2)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=24)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(low.data)
        bm.free()
        for p in low.data.polygons:
            p.use_smooth = True
    mod = low.modifiers.new('thin', 'DECIMATE')
    mod.ratio, mod.use_collapse_triangulate = min(1, budget / len(low.data.polygons)), True
    bpy.ops.object.modifier_apply(modifier='thin')
    while low.data.uv_layers:
        low.data.uv_layers.remove(low.data.uv_layers[0])
    low.data.uv_layers.new(name='tile')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=.004)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Colour, then the shade of an even sky
    gpu(256)
    x, y, size = cell
    layer = {}
    plain = bpy.data.materials.new('plain')
    plain.use_nodes = True
    low.data.materials.clear()
    low.data.materials.append(plain)
    node = plain.node_tree.nodes.new('ShaderNodeTexImage')
    plain.node_tree.nodes.active = node
    for pas in ('COLOR', 'DIRECT'):
        target = bpy.data.images.new(pas, size, size, float_buffer=True, alpha=False)
        target.colorspace_settings.name = 'Non-Color'
        node.image = target
        if pas == 'DIRECT':
            for m in high.data.materials:
                for n in m.node_tree.nodes:
                    if n.type == 'BSDF_PRINCIPLED':
                        for l in list(n.inputs['Base Color'].links):
                            m.node_tree.links.remove(l)
                        n.inputs['Base Color'].default_value = (1, 1, 1, 1)
        bpy.ops.object.select_all(action='DESELECT')
        high.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={pas}, use_selected_to_active=True, cage_extrusion=.03, max_ray_distance=.07, margin=24, margin_type='EXTEND')
        a = np.empty(size * size * 4, np.float32)
        target.pixels.foreach_get(a)
        layer[pas] = a.reshape(size, size, 4)[..., :3]
    # Rays that ended inside a fold found nothing. Their neighbours fill in.
    lost = layer['DIRECT'].mean(-1) < .12
    for _ in range(160):
        if not lost.any():
            break
        near = np.zeros_like(lost, np.float32)
        total = {n: np.zeros_like(a) for n, a in layer.items()}
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            good = np.roll(~lost, step, axis)
            near += good
            for n, a in layer.items():
                total[n] += np.roll(a, step, axis) * good[..., None]
        now = lost & (near > 0)
        for n, a in layer.items():
            a[now] = total[n][now] / near[now][:, None]
        lost &= ~now
    c = np.clip(layer['COLOR'], 0, 1)
    c = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    shade = layer['DIRECT'].mean(-1)
    shade = np.clip(shade / np.quantile(shade[shade > .02], .9), 0, 1) ** .6
    for pick in (np.maximum, np.minimum):                   # Close dark cracks of a few pixels, keep the soft shadows
        for _ in range(4):
            shade = pick.reduce([shade] + [np.roll(shade, n, axis) for axis in (0, 1) for n in (1, -1)])
    atlas[HIGH - y - size:HIGH - y, x:x + size] = c * np.clip(shade, .52, 1)[..., None]
    low.data.calc_loop_triangles()
    uv = np.empty(len(low.data.loops) * 2, np.float32)
    low.data.uv_layers[0].data.foreach_get('uv', uv)
    loops = np.array([t.loops for t in low.data.loop_triangles], np.int32)
    store[key + '_v'] = np.array([v.co for v in low.data.vertices], np.float32)
    store[key + '_t'] = np.array([t.vertices for t in low.data.loop_triangles], np.int32)
    store[key + '_uv'] = ((uv.reshape(-1, 2)[loops] * size + [x, HIGH - y - size]) / [WIDE, HIGH]).astype(np.float32)
    P = store[key + '_v']
    print('##', key, 'faces', full, '-> seen', kept, '->', len(loops), 'size', (P.max(0) - P.min(0)).round(3), flush=True)

np.savez_compressed(out / 'assets.npz', **store)
im = bpy.data.images.new('asset', WIDE, HIGH, alpha=False)
im.pixels.foreach_set(np.concatenate([atlas, np.ones((HIGH, WIDE, 1), np.float32)], 2).ravel())
im.filepath_raw, im.file_format = str(out / 'asset.png'), 'PNG'
im.save()
