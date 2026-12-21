"""Work folder bake/*.npy and mask.png -> assets/models/interior/{day,night}{,-s}.webp and mask.webp. Values are stored as a square root.

python post.py [tall]      # tall: the light maps of the storey at full height, tall-*
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path.home() / '.claude/skills/showroom-3d/scripts'))
here = Path(__file__).resolve().parent
out = here.parents[2] / 'assets/models/interior'
work = here.parents[2] / 'ignore/xuesen-interior'


def denoise(a):
    import oidn
    h, w, _ = a.shape
    src, dst = np.ascontiguousarray(a, np.float32), np.zeros_like(a, np.float32)
    dev = oidn.NewDevice()
    oidn.CommitDevice(dev)
    f = oidn.NewFilter(dev, 'RTLightmap')
    oidn.SetSharedFilterImage(f, 'color', src, oidn.FORMAT_FLOAT3, w, h)
    oidn.SetSharedFilterImage(f, 'output', dst, oidn.FORMAT_FLOAT3, w, h)
    oidn.CommitFilter(f)
    oidn.ExecuteFilter(f)
    oidn.ReleaseFilter(f)
    oidn.ReleaseDevice(dev)
    return dst


def fill(a):
    from scipy.ndimage import distance_transform_edt
    i = distance_transform_edt(a.max(-1) <= 1e-6, return_distances=False, return_indices=True)
    return a[i[0], i[1]]


for tag, top in (('tall-day', .985), ('tall-night', .93)) if 'tall' in sys.argv else (('day', .985), ('night', .93)):
    a = np.load(work / f'bake/{tag}.npy').astype(np.float32)
    empty = a.max(-1) <= 1e-6
    a = denoise(fill(a)).mean(-1)                           # The bake leaves no margin: spread each island into the gaps first
    lit = a[~empty]
    white = np.quantile(lit, top)
    print(tag, 'white', round(float(white), 3), 'quantiles', np.round(np.quantile(lit / white, (.05, .25, .5, .75, .95)), 3))
    im = Image.fromarray((np.sqrt(np.clip(a / white, 0, 1)) * 255 + .5).astype(np.uint8))
    for suffix, size, q in (('', 4096, 80), ('-s', 2048, 82)):
        p = out / f'{tag}{suffix}.webp'
        (im if size == im.size[0] else im.resize((size, size), Image.BOX)).convert('RGB').save(p, quality=q, method=6)
        print('  ', p.name, p.stat().st_size // 1024, 'KB')
m = Image.open(work / 'mask.png')
m.convert('RGB').save(out / 'mask.webp', lossless=True)
print('mask', (out / 'mask.webp').stat().st_size // 1024, 'KB')
