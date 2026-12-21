"""Floor plans (底圖_各樓層平面圖.dwg) to tower metres: walls, voids, room names and outdoor edges of 1F, 2F, 3F and 4-10F.

python plans.py : writes cad/plans.json in the work folder. Plan X runs south-east and Y north-east from the tower
centre, as in assets/models/units.js. The centre is the middle of the 4-10F outline, as in ignore/gmap3d-model.
"""
import json
import logging
import sys
from pathlib import Path

from ezdxf import bbox, readfile
from ezdxf import path as ezpath
from shapely import LineString, Polygon, unary_union

logging.disable(logging.CRITICAL)
sys.path.insert(0, str(Path.home() / '.claude/skills/showroom-3d/scripts'))
import extract as kit                                      # noqa: E402

here = Path(__file__).resolve().parent
root = here.parents[2]
work = root / 'ignore/xuesen-interior'
SHEETS = {'1F': 60000, '2F': 80000, '3F': 100000, '4-10F': 120000, '11-13F': 140000, '14F': 160000}
outline = json.loads((root / 'ignore/gmap3d-model/floors.json').read_text())['4-10F']
b = unary_union([Polygon(p) for p in outline]).bounds
CENTRE = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
R = lambda v: round(float(v), 4)


def main():
    doc = readfile(work / 'build/dxf/底圖_各樓層平面圖.dxf')
    msp = doc.modelspace()
    out = {'centre': CENTRE, 'floors': {}}
    for name, X in SHEETS.items():
        to = lambda x, y: (R((x - X) / 100 - CENTRE[0]), R(y / 100 - CENTRE[1]))
        box = (X + 3500, X + 9000, -8600, -3600)
        solid, lines, texts, inserts = [], {}, [], []
        for e in msp:
            layer, kind = e.dxf.layer, e.dxftype()
            try:
                bb = bbox.extents([e], fast=True)
            except Exception:
                continue
            if not bb.has_data or not (box[0] < bb.center.x < box[1] and box[2] < bb.center.y < box[3]):
                continue
            if kind == 'HATCH' and layer in ('solid', 'solid-wall', 'HATCH', 'solid-複壁牆'):
                for pg in kit.hatch_polys(e, 1.0):
                    solid.append((layer, Polygon([to(*p) for p in pg.exterior.coords], [[to(*p) for p in h.coords] for h in pg.interiors]).buffer(0)))
            elif kind in ('LINE', 'LWPOLYLINE', 'ARC') and layer in ('挑空', '陽台-女兒牆', '柱', '電梯', '樓梯', '管道間', 'WINDOW', '格柵', '陽台-墩', '欄杆', '牆-外牆', '牆-隔間牆', 'WALL', '包版', '石材', 'FACE', '梁線', '窗-一次窗'):
                pts = [to(v.x, v.y) for v in ezpath.make_path(e).flattening(1.0)]
                if len(pts) > 1:
                    lines.setdefault(layer, []).append(pts)
            elif kind in ('TEXT', 'MTEXT') and layer == '文字-空間名稱':
                t = (e.dxf.text if kind == 'TEXT' else e.plain_text()).strip()
                h = e.dxf.height if kind == 'TEXT' else e.dxf.char_height
                p = e.dxf.insert
                texts.append((t, to(p.x + h * len(t) * .5, p.y + h * .5)))
            elif kind == 'INSERT' and layer in ('門', 'DOOR', '戶別', '衛浴設備', '廚房設備', 'WINDOW', '窗-一次窗', '格柵'):
                try:
                    vb = bbox.extents(e.virtual_entities(), fast=True)
                except Exception:
                    continue
                if vb.has_data:
                    inserts.append((layer, e.dxf.name, [*to(vb.extmin.x, vb.extmin.y), *to(vb.extmax.x, vb.extmax.y)]))
        ring = lambda g: [kit.ring(p) for p in kit.polys_of(g) if p.area > 1e-4]
        out['floors'][name] = dict(
            solid={k: ring(unary_union([g for l, g in solid if l == k])) for k in {l for l, _ in solid}},
            lines=lines, texts=texts, inserts=inserts)
        print(name, {k: len(v) for k, v in out['floors'][name]['solid'].items()}, {k: len(v) for k, v in lines.items()}, len(texts), len(inserts))
    (work / 'cad/plans.json').write_text(json.dumps(out, ensure_ascii=False))
    print('centre', CENTRE)


if __name__ == '__main__':
    main()
