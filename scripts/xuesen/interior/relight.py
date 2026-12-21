"""Light maps without a bake. The last one is kept in ignore/xuesen-interior/light (floor.glb, day.webp, night.webp): each
spot of the new model takes the light of the spot of that model which is in the same place and looks the same way. Where
nothing was there before, it takes what surfaces that look that way get around it. Half a minute instead of a quarter hour.

blender -b -P scene.py -- [tall] uvplot check export && python relight.py [tall]
"""
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
work, out = here.parents[2] / 'ignore/xuesen-interior', here.parents[2] / 'assets/models/interior'
kept = work / 'light'
BLENDER = '/Applications/Blender.app/Contents/MacOS/Blender'
N = 4096
UNLIT = ('cap', 'glass', 'glow', 'brick', 'flute', 'bronze')
# Storeys share the plan: what is on 1F or over the void of 2F must not light the others.
POOL = {'ground': 'ground', 'void2': 'void2'}

if 'bpy' in sys.modules or '--dump' in sys.argv:            # In Blender: the kept model as triangles
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(kept / 'floor.glb'))
    T, L, finish, group = [], [], [], []
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        me = ob.data
        me.calc_loop_triangles()
        V = np.array([ob.matrix_world @ v.co for v in me.vertices])
        uv = np.array([tuple(q.uv) for q in me.uv_layers[1].data])
        for t in me.loop_triangles:
            T.append(V[list(t.vertices)])
            L.append(uv[list(t.loops)])
            finish.append(me.materials[t.material_index].name.split('.')[0])
            group.append(ob.name.split('.')[0])
    np.savez(kept / 'lit.npz', T=np.array(T, np.float32), lm=np.array(L, np.float32), finish=finish, group=group)
    sys.exit()

from PIL import Image                                       # noqa: E402
from scipy.ndimage import distance_transform_edt            # noqa: E402
from scipy.spatial import cKDTree                           # noqa: E402

t0 = time.time()
log = lambda *a: print(f'{time.time() - t0:5.1f}s', *a, flush=True)


def texels(lm):
    """Triangle, weights and place of every texel whose centre a triangle covers."""
    P = np.stack((lm[..., 0] * N, (1 - lm[..., 1]) * N), -1) - .5
    lo, hi = np.ceil(P.min(1) - 1e-3).astype(int).clip(0, N - 1), np.floor(P.max(1) + 1e-3).astype(int).clip(0, N - 1)
    size = (hi - lo + 1).clip(0)
    count = size.prod(1)
    ends, i = np.cumsum(count), 0
    while i < len(P):
        j = max(i + 1, np.searchsorted(ends, (ends[i - 1] if i else 0) + 6_000_000))
        t = np.repeat(np.arange(i, j), count[i:j])
        k = np.arange(len(t)) - np.repeat(ends[i:j] - count[i:j] - (ends[i - 1] if i else 0), count[i:j])
        x, y = lo[t, 0] + k % size[t, 0], lo[t, 1] + k // size[t, 0]
        a, b, c = P[t, 0], P[t, 1], P[t, 2]
        full = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        full = np.where(np.abs(full) < 1e-9, 1e-9, full)
        v = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (y - a[:, 1]) * (c[:, 0] - a[:, 0])) / full
        w = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (b[:, 1] - a[:, 1]) * (x - a[:, 0])) / full
        on = (v > -1e-4) & (w > -1e-4) & (v + w < 1 + 1e-4)
        yield t[on], np.stack((1 - v - w, v, w), 1)[on].astype(np.float32), y[on] * N + x[on]
        i = j


def surface(path):
    """Place, way (0-5: -X -Y -Z +X +Y +Z), pool and texel of all there is to light."""
    d = np.load(path)
    T, finish = d['T'], d['finish']
    keep = ~np.isin(finish, UNLIT)
    T, lm, pool = T[keep], d['lm'][keep], np.array([POOL.get(g, '') for g in d['group'][keep]])
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    axis = np.abs(n).argmax(1)
    way = axis + 3 * (n[np.arange(len(n)), axis] > 0)
    t, w, at = map(np.concatenate, zip(*texels(lm)))
    return np.einsum('nij,ni->nj', T[t], w), way[t], pool[t], at


def around(at, light, cell=.35):
    """What surfaces get in each cell, by the brighter of them: the rest lie in a corner of something. Cells behind a cabinet
    do not count."""
    key = np.floor(at / cell).astype(np.int64) + 500
    key = key[:, 0] * 1_000_000 + key[:, 1] * 1000 + key[:, 2]
    order = np.lexsort((light[:, 0], key))
    k, first, count = np.unique(key[order], return_index=True, return_counts=True)
    big = count > 12
    pick = order[(first + count * .7).astype(int)[big]]
    pick = pick[light[pick, 0] > .7 * np.median(light[pick, 0])]
    return cKDTree(at[pick]), light[pick]


def carry(tree, light, at, k, soft):
    d, i = tree.query(at, k=min(k, tree.n), workers=6)
    d, i = d.reshape(len(at), -1), i.reshape(len(at), -1)
    w = 1 / (d * d + soft * soft)
    return d[:, 0], (light[i] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)


tall = 'tall' in sys.argv
if not (kept / 'lit.npz').exists():
    subprocess.run([BLENDER, '-b', '-P', str(here / 'relight.py'), '--', '--dump'], check=True, stdout=subprocess.DEVNULL)
    log('kept model read')
p0, way0, pool0, at0 = surface(kept / 'lit.npz')
maps = np.stack([np.asarray(Image.open(kept / f'{k}.webp').convert('L')).ravel()[at0] for k in ('day', 'night')], 1).astype(np.float32)
p1, way1, pool1, at1 = surface(work / f'bake/{"tall-" if tall else ""}triangles.npz')
log('texels', len(p0), '->', len(p1))
bare = np.zeros(len(p1), np.float32)                       # Walls over 1.7 m: a cabinet that hid them there may end below
if tall:                                                    # The walls were cut at 1.7 m. Their top half is stretched to the slab
    side = way1 % 3 != 2
    bare[side] = np.clip((p1[side, 2] - 1.7) / .15, 0, 1)
    top, low, cut = float(p1[:, 2].max()), 1.1, 1.62
    p1[side, 2] = np.where(p1[side, 2] > low, low + (p1[side, 2] - low) * (cut - low) / (top - low), p1[side, 2])
    p1[~side, 2] = np.minimum(p1[~side, 2], cut)
light, far = np.zeros((len(p1), 2), np.float32), 0
for pool in np.unique(pool1):
    for way in range(6):
        a, b = np.flatnonzero((pool0 == pool) & (way0 == way)), np.flatnonzero((pool1 == pool) & (way1 == way))
        if not len(b):
            continue
        if not len(a):
            a = np.flatnonzero(way0 == way)
        flat = np.where(np.arange(3) == way % 3, 6, 1).astype(np.float32)   # The same plane comes first: the floor under a rug is dark
        d, near = carry(cKDTree(p0[a] * flat), maps[a], p1[b] * flat, 4, .006)
        k, up = np.clip((d - .03) / .07, 0, 1)[:, None], bare[b][:, None]
        far += (k > 0).sum()
        if (new := (k + up)[:, 0] > 0).any():
            tree, field = around(p0[a], maps[a])
            open_, k, up, own = carry(tree, field, p1[b[new]], 8, .15)[1], k[new], up[new], near[new]
            own += (open_ - own) * k
            near[new] = own + np.maximum(open_ - own, 0) * up
        light[b] = near
log(f'{far / len(p1):.0%} of it was not there before')
for q, tag in enumerate(('day', 'night')):
    a = np.zeros(N * N, np.float32)
    a[at1] = light[:, q]
    a = a.reshape(N, N)
    on = np.zeros(N * N, bool)
    on[at1] = True
    i = distance_transform_edt(~on.reshape(N, N), return_distances=False, return_indices=True)
    im = Image.fromarray((a[i[0], i[1]] + .5).clip(0, 255).astype(np.uint8))
    for suffix, size, quality in (('', N, 80), ('-s', N // 2, 82)):
        p = out / f'{"tall-" if tall else ""}{tag}{suffix}.webp'
        (im if size == N else im.resize((size, size), Image.BOX)).convert('RGB').save(p, quality=quality)
        log(p.name, p.stat().st_size // 1024, 'KB')
