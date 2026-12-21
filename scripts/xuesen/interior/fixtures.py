"""Downloaded bathroom fitting -> fixtures.npz (a light mesh in plain colours, no texture).

blender -b -P fixtures.py -- <folder for the downloaded file> [out]
"Mitigeur douche" by boitaloran, a Sketchfab model in Objaverse 1.0, CC BY 4.0, see CREDITS.txt. It stands in for the
thermostatic shower mixer of the building specification (assets/images/equipment/TOTO蓮蓬頭.webp): a bar mixer on two
wall unions with a hand shower. The model ends up with the bar along x and centred on x = 0, the wall at y = 0 and the
room towards -y, and the axis of the bar at z = 0. Everything sits on the centre line: the hand shower leaves the side
arm of its slider and stands straight in front of the rail.
"""
import math
import sys
import urllib.request
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

here = Path(__file__).resolve().parent
args = sys.argv[sys.argv.index('--') + 1:]
src = Path(args[0])
out = Path(args[1]).resolve() if len(args) > 1 else here
PATH = 'glbs/000-122/180458047dfe4630894881a05183545b.glb'
BAR = 1.0                 # Height of the bar above the floor in the cut storey (models.py)
TOP = 1.46                # Nothing stands higher than this (models.py)
LOWER = .17               # The slider comes down its rail, so that the hand shower stays below the cut
PARTS = ['chrome', 'ceramic', 'metal_black']
COLOUR = {'Blanc': 'ceramic', 'Noir': 'metal_black'}       # The rest is chrome

f = src / 'shower_mixer.glb'
if not f.exists():
    f.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve('https://huggingface.co/datasets/allenai/objaverse/resolve/main/' + PATH, f)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(f))
turn = Matrix.Rotation(math.radians(-90), 4, 'Z')          # The model has its wall at -x
# The file is split wherever a mesh passed 65 535 points. Welded, it is 67 pieces.
bm = bmesh.new()
for ob in [o for o in bpy.data.objects if o.type == 'MESH']:
    ob.data.transform(turn @ ob.matrix_world)
    before = len(bm.faces)
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    part = PARTS.index(COLOUR.get(ob.data.materials[0].name, 'chrome'))
    for k in range(before, len(bm.faces)):
        bm.faces[k].material_index = part
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)


def sort(lo, hi, n):
    """Where a piece belongs: (does it move with the hand shower, triangles, only its outer hull), or None to leave it out."""
    c, size = (lo + hi) / 2, hi - lo
    if lo[2] < -.05 or hi[2] < -.001 or (c[0] > .03 and .035 < c[2] < .405):      # The hose and its nuts: models.py draws its own
        return None
    if lo[2] > .2 and hi[2] < .3:                                       # The soap dish is not part of the specification
        return None
    if np.linalg.norm(size) < .012 or (abs(c[0]) > .14 and size[0] < .002):       # Nozzles, and the lettering on the ends of the handles
        return None
    if lo[2] > .39 and hi[2] < .65:                                     # The slider
        if c[0] < .03:
            return (False, 64, False) if size[0] > .05 else None        # Its clamp on the rail, without the lever
        if n > 5000:
            return True, 440, False                                     # The hand shower
        if lo[0] < .04 or n < 100:
            return None                                                 # The side arm
        return True, 36, False                                          # The socket and the ring at the end of the handle
    if abs(c[0]) < .03 and lo[2] > .06:                                 # Rail and brackets
        return False, 48 if size[2] > .5 else 12 if size[2] < .01 else 72, False
    if n > 100000:
        return False, 120, True                                         # Handles, knurled: three quarters of a million faces each
    if size[0] > .15:
        return False, 150, False                                        # The body
    return False, 56 if size[0] > .04 else 20 if size[1] < .03 else 40, False      # Wall unions and the rings beside the handles


pieces, done = [], set()
for start in bm.verts:
    if start in done:
        continue
    done.add(start)
    stack, piece = [start], []
    while stack:
        v = stack.pop()
        piece.append(v)
        for e in v.link_edges:
            w = e.other_vert(v)
            if w not in done:
                done.add(w)
                stack.append(w)
    faces = list({g for v in piece for g in v.link_faces})
    P = np.array([v.co for v in piece])
    how = sort(P.min(0), P.max(0), len(faces))
    if how:
        pieces.append((piece, faces, P, *how))
print('## pieces', len(pieces), 'faces', sum(len(p[1]) for p in pieces), 'of', len(bm.faces), flush=True)

# ---- Onto the centre line
tube = max(pieces, key=lambda p: np.ptp(p[2][:, 2]))[2]
axis = (tube[:, :2].min(0) + tube[:, :2].max(0)) / 2                    # The rail
body = max(pieces, key=lambda p: np.ptp(p[2][:, 0]))[2]
level = (body[:, 2].min() + body[:, 2].max()) / 2                       # The axis of the bar
wall = max(p[2][:, 1].max() for p in pieces)
clamp = next(p[2] for p in pieces if not p[3] and p[2][:, 2].min() > .39 and np.ptp(p[2][:, 0]) > .05)
moving = np.concatenate([p[2] for p in pieces if p[3]])
head = max((p for p in pieces if p[3]), key=lambda p: len(p[1]))[2]
shift = Vector((axis[0] - (head[:, 0].min() + head[:, 0].max()) / 2, clamp[:, 1].min() - moving[moving[:, 2] < .45][:, 1].max(), 0))
home = Matrix.Translation((-axis[0], -wall, -level))
cut = TOP - BAR
print('## rail', axis.round(4), 'wall', round(wall, 4), 'level', round(level, 4), 'hand shower moves', tuple(round(a, 4) for a in shift), flush=True)

scene = bpy.context.scene
store_v, store_t, store_m, count = [], [], [], 0
for piece, faces, P, moves, budget, hull in pieces:
    M = home
    if P[:, 2].min() > .39 and P[:, 2].max() < .65:
        M = M @ Matrix.Translation((0, 0, -LOWER))
    if moves:
        M = M @ Matrix.Translation(shift)
    elif M != home:                                        # The clamp, centred on its rail
        M = M @ Matrix.Translation((axis[0] - (P[:, 0].min() + P[:, 0].max()) / 2, 0, 0))
    one = bmesh.new()
    if hull:                                               # Without the red and green marks on top
        low = [v for v in piece if v.co.z < body[:, 2].max() - .004]
        got = bmesh.ops.convex_hull(one, input=[one.verts.new(M @ v.co) for v in low])
        bmesh.ops.delete(one, geom=got['geom_interior'], context='VERTS')
        bmesh.ops.recalc_face_normals(one, faces=one.faces)
    else:
        new = {v: one.verts.new(M @ v.co) for v in piece}
        for g in faces:
            one.faces.new([new[v] for v in g.verts]).material_index = g.material_index
    me = bpy.data.meshes.new('piece')
    one.to_mesh(me)
    one.free()
    for name in PARTS:
        me.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
    ob = bpy.data.objects.new('piece', me)
    scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    one = bmesh.new()
    one.from_mesh(ob.data)
    geom = bmesh.ops.bisect_plane(one, geom=[*one.verts, *one.edges, *one.faces], plane_co=(0, 0, cut), plane_no=(0, 0, 1), clear_outer=True)
    edges = [e for e in geom['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        bmesh.ops.holes_fill(one, edges=edges, sides=0)
    bmesh.ops.triangulate(one, faces=one.faces)
    one.to_mesh(ob.data)
    full = len(one.faces)
    one.free()
    if not full:
        continue
    mod = ob.modifiers.new('thin', 'DECIMATE')
    mod.ratio, mod.use_collapse_triangulate = min(1, budget / full), True
    bpy.ops.object.modifier_apply(modifier='thin')
    me = ob.data
    me.calc_loop_triangles()
    V = np.array([v.co for v in me.vertices], np.float32)
    T = np.array([t.vertices for t in me.loop_triangles], np.int32)
    store_t.append(T + count)
    store_v.append(V)
    store_m.append(np.array([me.polygons[t.polygon_index].material_index for t in me.loop_triangles], np.int32))
    count += len(V)
    print('##', len(faces), '->', full, '->', len(T), 'from', V.min(0).round(3), 'to', V.max(0).round(3), flush=True)

V, T, m = np.concatenate(store_v), np.concatenate(store_t), np.concatenate(store_m)
np.savez_compressed(out / 'fixtures.npz', shower_v=V, shower_t=T, shower_m=m, shower_parts=np.array(PARTS))
print('## shower', len(T), 'triangles, from', V.min(0).round(3), 'to', V.max(0).round(3), flush=True)
