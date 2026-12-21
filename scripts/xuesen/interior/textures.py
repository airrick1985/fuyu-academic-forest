"""Surface textures for the cut storey, seamless and neutral enough to tint. Writes assets/models/interior/*.webp."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter

here = Path(__file__).resolve().parent
root = here.parents[2]
out = root / 'assets/models/interior'
out.mkdir(exist_ok=True)
kit = Path.home() / 'Project/建模/學森/web3d/site/tex'              # CC0: Poly Haven laminate_floor_02, oak_veneer_01, ambientCG Marble012
photos = root / 'assets/images/equipment'


def load(p, size=None):
    im = Image.open(p).convert('RGB')
    if size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, np.float32) / 255


def tone(a, hexa, contrast=1., sat=1.):
    """Centre the picture on a colour and scale its variation."""
    want = np.array([int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
    grey = a.mean(-1, keepdims=True)
    a = grey + (a - grey) * sat
    return np.clip(want + (a - a.mean((0, 1))) * contrast, 0, 1)


def save(a, name, q=78):
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(out / f'{name}.webp', quality=q, method=6)
    print(name, a.shape, (out / f'{name}.webp').stat().st_size // 1024, 'KB')


# KRONOTEX laminate in the light grey oak of the specification
save(tone(load(kit / 'wood_floor.webp'), '#d5cabc', .95, .8), 'floor')
save(tone(load(kit / 'oak.webp', (768, 768)), '#bf935f', 1.35, 1.25), 'oak')
m = load(kit / 'marble_white.webp', (768, 768)).mean(-1)
vein = np.clip((np.median(m) - m) / .28, 0, 1) ** 1.15
vein = gaussian_filter(vein, .8, mode='wrap')
cloud = gaussian_filter(m - m.mean(), 26, mode='wrap')
save(np.clip(np.array([.955, .95, .94]) - vein[..., None] * np.array([.42, .41, .39]) + cloud[..., None] * .5, 0, 1), 'marble')
# Bathroom tiles, 30 x 60 cm, laid with the long side level. Each photograph in the specification shows two of them.
# Eight to a picture of 1.2 x 1.2 m, so that a wall does not repeat: every tile as it is, turned and mirrored.


def tiles(names, joint, colour=None, contrast=1.):
    each, n, w = [], 1024, 2                                # Joints of 2 x 2 pixels, 4.7 mm
    for name in names:
        a = load(photos / f'{name}.webp')
        h = a.shape[0] // 2
        each += [a[12:h - 12, 14:-14], a[h + 12:-12, 14:-14]]
    each = [np.asarray(Image.fromarray((t * 255).astype(np.uint8)).resize((n // 2, n // 4), Image.LANCZOS), np.float32) / 255 for t in each]
    each = (each + [t[::-1, ::-1] for t in each] + [t[:, ::-1] for t in each] + [t[::-1] for t in each])[:8]
    order = (0, 3, 6, 1, 4, 7, 2, 5)
    a = np.concatenate([np.concatenate([each[order[2 * r]], each[order[2 * r + 1]]], 1) for r in range(4)])
    if colour:
        a = tone(a, colour, contrast)
    for k in range(0, n, n // 4):
        a[k:k + w], a[k + n // 4 - w:k + n // 4] = joint, joint
    for k in range(0, n, n // 2):
        a[:, k:k + w], a[:, k + n // 2 - w:k + n // 2] = joint, joint
    return a


save(tiles(('主浴地磚', '主浴壁磚'), (.63, .62, .58), '#77756a', 1.1), 'tile')      # All bathroom floors, and the walls of the main one
save(tiles(('次浴壁磚',), (.72, .72, .71), '#f1f0ee', 1.3), 'pale')                    # Walls of the second bathroom
# Plain 60 cm stoneware, tinted by vertex colour
rng = np.random.default_rng(4)
n = gaussian_filter(rng.normal(size=(512, 512)), 18, mode='wrap')
fine = gaussian_filter(rng.normal(size=(512, 512)), 1.2, mode='wrap')
g = .965 + n / n.std() * .010 + fine / fine.std() * .006
half = 256
for i in range(2):
    for j in range(2):
        g[i * half:(i + 1) * half, j * half:(j + 1) * half] += rng.uniform(-.012, .012)
for k in (0, half):
    g[k:k + 2], g[:, k:k + 2] = .80, .80
save(np.repeat(g[..., None], 3, -1), 'stone')
# Balcony tile, 30 x 30 cm dark grey with lighter joints. Four by four tiles over 1.2 m
rng = np.random.default_rng(30)
n, tiles = 768, 4
step = n // tiles
spread = lambda s: (lambda b: b / b.std())(gaussian_filter(rng.normal(size=(n, n)), s, mode='wrap'))
shade = spread(22) * .010 + spread(5) * .007 + spread(.9) * .012
for i in range(tiles):
    for j in range(tiles):
        shade[i * step:(i + 1) * step, j * step:(j + 1) * step] += rng.uniform(-.022, .022)
line = (np.arange(n) % step < 3) | (np.arange(n) % step >= step - 3)
joint = (line[:, None] | line[None])[..., None]
tone_of = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
save(np.where(joint, tone_of('#7c7d7e') + shade[..., None] * .5, tone_of('#4b4d50') + shade[..., None]), 'deck', 80)

# Facade tile, taken from the exterior model so that a wall reads the same in both: `brick` is its 6 x 24 cm graphite
# tile and `flute` the ivory tile of the piers, each 1.92 m square. Greys, tinted by vertex colour (scene.py).
import io                                                  # noqa: E402
import struct                                              # noqa: E402
import json as _json                                       # noqa: E402

raw = (root / 'assets/models/xuesen.glb').read_bytes()
size = struct.unpack('<I', raw[12:16])[0]
doc, blob = _json.loads(raw[20:20 + size]), raw[20 + size + 8:]
for name in ('brick', 'flute'):
    view = doc['bufferViews'][next(i for i in doc['images'] if i['name'] == name)['bufferView']]
    at = view.get('byteOffset', 0)
    save(np.asarray(Image.open(io.BytesIO(blob[at:at + view['byteLength']])).convert('RGB'), np.float32) / 255, name, 82)

# Sofas, tables and chairs share one picture, made by assets.py. It is kept as asset.webp when the PNG is not here.
if (here / 'asset.png').exists():
    p = out / 'asset.webp'
    Image.open(here / 'asset.png').convert('RGB').save(p, quality=84, method=6)
    print(p.name, p.stat().st_size // 1024, 'KB')

# 1F: the furnished plan of the sales drawings, laid on the floor of the lobby, lounge and gym.
# Registered by plans (cad/registration.json). The numbers of its legend are patched over from the floor beside them.
import json                                                # noqa: E402

import cv2                                                 # noqa: E402

work = root / 'ignore/xuesen-interior'
reg = json.loads((work / 'cad/registration.json').read_text())['site_1F']
ground = next(f for f in json.loads((work / 'shell.json').read_text())['floors'] if f['mat'] == 'ground')
(gx, gy), (gw, gh) = ground['origin'], ground['size']
s = reg['scale']
plan = Image.open(root / 'assets/images/layout/1F.webp').convert('RGB')
a = np.asarray(plan.crop((round(gx * s + reg['ox']), round(-(gy + gh) * s + reg['oy']), round((gx + gw) * s + reg['ox']), round(-gy * s + reg['oy'])))).copy()
near = np.abs(a.astype(int) - (46, 103, 88)).max(-1) < 30
count, labels, stats, centres = cv2.connectedComponentsWithStats(near.astype(np.uint8), 8)
radius = .58 * s
patched = 0
for i in range(1, count):
    x, y, w, h, area = stats[i]
    if not (.75 < w / h < 1.33 and 1.5 * radius < w < 2.3 * radius and area > 1.6 * radius ** 2):
        continue                                           # Not a round badge
    cx, cy = (x + w / 2, y + h / 2)
    r = int(max(w, h) / 2 + 5)
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disc = np.hypot(xx, yy) <= r
    ring = (np.hypot(xx, yy) > r) & (np.hypot(xx, yy) < r + 6)
    x0, y0 = int(cx) - r, int(cy) - r
    around = a[y0 - 6:y0 + 2 * r + 7, x0 - 6:x0 + 2 * r + 7]
    big = np.hypot(*np.mgrid[-r - 6:r + 7, -r - 6:r + 7])
    want = around[(big > r) & (big < r + 6)].mean(0)
    best = None
    for dx, dy in [(d * ux, d * uy) for d in (2 * r + 6, 3 * r) for ux, uy in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7))]:
        sx, sy = int(x0 + dx), int(y0 + dy)
        if sx < 0 or sy < 0 or sx + 2 * r + 1 > a.shape[1] or sy + 2 * r + 1 > a.shape[0]:
            continue
        src = a[sy:sy + 2 * r + 1, sx:sx + 2 * r + 1]
        score = np.abs(src[disc].mean(0) - want).sum() + src[disc].std(0).sum() * 2.5 + near[sy:sy + 2 * r + 1, sx:sx + 2 * r + 1][disc].mean() * 500
        if best is None or score < best[0]:
            best = (score, src.copy())
    soft = cv2.GaussianBlur(disc.astype(np.float32), (0, 0), 2.5)[..., None]
    soft = np.maximum(soft, (np.hypot(xx, yy) <= r - 4)[..., None])
    spot = a[y0:y0 + 2 * r + 1, x0:x0 + 2 * r + 1]
    spot[:] = (best[1] + (want - best[1][disc].mean(0)) * .7) * soft + spot * (1 - soft)
    patched += 1
print('legend numbers patched:', patched)
p = out / 'ground.webp'
Image.fromarray(a).save(p, quality=82, method=6)
print(p.name, a.shape, p.stat().st_size // 1024, 'KB')
