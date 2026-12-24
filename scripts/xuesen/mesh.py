"""Small flat-shaded glTF writer. Plan in metres, Z relative to 1F, no external textures."""

import io
import json
import struct
from collections import defaultdict
from math import cos, radians, sin

import grade
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter

# Materials use sRGB swatches. Small repeating maps are sampled in physical units.
# The window and canopy maps use a single 0..1 UV rectangle per pane / spray.
materials = {}
faces = defaultdict(list)
textures = {}
plants = []


class Plant:
    """A plant drawn once and repeated. `form` holds points, normals, UVs, tints and
    triangle indices in plan axes from its foot. Each place is a foot, a turn, a scale
    and a tint. mesh.save does not lower these on the approach: their feet are final."""

    def __init__(self, material, form, places):
        self.material, self.form, self.places = material, form, places
        if places:
            plants.append(self)


def texture(key, array, scale=None):
    image = (
        array if isinstance(array, Image.Image) else Image.fromarray(np.clip(array, 0, 255).astype("uint8"))
    )
    textures[key] = (image, scale)


def mat(name, rgb, rough=0.8, metal=0, tex=None, glow=None, mask=False, two_sided=False, foliage=False):
    srgb = np.array(list(bytes.fromhex(rgb))) / 255
    base = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    pbr = {"baseColorFactor": [*base.tolist(), 1], "metallicFactor": metal, "roughnessFactor": rough}
    m = {"name": name, "pbrMetallicRoughness": pbr}
    keys = list(textures)
    if tex:
        pbr["baseColorTexture"] = {"index": keys.index(tex)}
    if glow:
        tint, amount, pattern = glow
        m.update(emissiveFactor=[v * amount for v in tint], extras={"xuesenGlow": tint})
        if pattern:
            m["emissiveTexture"] = {"index": keys.index(pattern)}
    if mask or two_sided:
        m["doubleSided"] = True
    if mask:
        m.update(alphaMode="MASK", alphaCutoff=0.39)
    if foliage:
        m["extras"] = {"foliage": True}  # Lit from its own normals, see exterior-materials.js.
    materials[name] = (m, textures[tex][1] if tex else None)
    return name


def finishes():
    rng = np.random.default_rng(873)
    n = 512
    y, x = np.mgrid[:n, :n] / n

    def noise(cells):
        a = rng.normal(0, 1, (cells, cells)).astype("f")
        return np.array(Image.fromarray(a).resize((n, n), Image.Resampling.BICUBIC))

    def mono(a):
        return np.repeat(a[:, :, None], 3, axis=2)

    grain = noise(512)
    # 6 x 24 cm tiles, stacked bond with recessed joints.
    # The glazed facade tile ("flute") is far more even than the fired brick.
    for key, cols, rows, spread, seam in [
        ("brick", 8, 32, 6, 0.67),
        ("flute", 32, 8, 1.5, 0.83),
        ("paver", 4, 8, 6, 0.67),
    ]:
        i, j = (x * cols).astype(int), (y * rows).astype(int)
        v = 231 + rng.normal(0, 1, (rows, cols))[j, i] * spread + grain * min(5, spread * 1.4)
        v[(x * cols % 1 < 2 * cols / n) | (y * rows % 1 < 2 * rows / n)] += 13 if seam < 0.7 else 4
        v[(x * cols % 1 < cols / n) | (y * rows % 1 < rows / n)] *= seam
        texture(key, mono(v), 1.92 if key != "paver" else 3.6)
    vein = np.sin(x * 17 + y * 6 + noise(6) * 2 + noise(16) * 0.46 + noise(80) * 0.16)
    stone = 234 + grain * 5 + noise(42) * 5 + noise(9) * 5 - 18 * np.exp(-abs(vein) * 12)
    # Cut garden stones are single pieces, so they take the vein without tile joints.
    texture("slab", mono(stone), 2.4)
    stone[(x * 4 % 1 < 0.009) | (y * 2 % 1 < 0.005)] *= 0.74
    texture("stone", mono(stone), 2.4)
    texture("garden", mono(210 + grain * 18 + noise(32) * 16 + noise(6) * 16), 2.4)
    # Sky gradient, curtain folds behind the pane and dark gasket contact shadows.
    rim = np.minimum.reduce((x, 1 - x, y, 1 - y))
    sky = 249 - 89 * y + noise(5) * 4 - 60 * np.exp(-rim * 42)
    curtain = np.where((x < 0.26) | (x > 0.81), 19 * np.sin(88 * x) + 16, 0)
    texture("pane", mono(sky * 0.89 + curtain + grain * 1.3))
    texture("rail", mono(249 - 56 * y + noise(5) * 5 + grain - 29 * np.exp(-rim * 35)))
    texture("wash", mono(255 * np.exp(-y * 2.2 - ((x - 0.5) * 1.65) ** 2)))
    # Narrow strip keeps the vertical gradient on blades only a few pixels wide.
    texture("uplight", mono(254 * np.exp((y[:, :4] - 1) * 1.96)))
    # Periodic cellular field for water-worn pebbles and craggy schist.
    size = 29
    grid = rng.random((size, size, 3))
    nearest = np.full_like(x, 8.0)
    next_edge = nearest.copy()
    shade = np.zeros_like(x)
    u, v = x * size + noise(36) * 0.065, y * size + noise(45) * 0.047
    for j in [-1, 0, 1]:
        for i in [-1, 0, 1]:
            a, b = np.floor(u).astype(int) + i, np.floor(v).astype(int) + j
            du, dv, t = grid[b % size, a % size].transpose(2, 0, 1)
            d = (u - a - du) ** 2 + (v - b - dv) ** 2
            shade = np.where(d < nearest, 85 + 125 * t + 42 * (b + dv - v), shade)
            next_edge = np.minimum(next_edge, np.maximum(nearest, d))
            nearest = np.minimum(nearest, d)
    bed = shade * (1 - 0.71 * np.exp(-27 * (next_edge - nearest))) + grain * 9
    texture("pebbles", mono(bed) * [1, 0.963, 0.92], 1.56)
    rock = 171 + noise(8) * 26 + noise(25) * 18 + grain * 17 + noise(90) * 13
    texture("chips", mono(bed + grain * 14) * [1, 0.98, 0.96], 0.54)
    texture("granite", mono(187 + grain * 22 + noise(64) * 9 + noise(8) * 5), 0.81)
    texture("rock", mono(rock - 54 * np.exp(-abs(vein) * 8)) * [1, 0.968, 0.91], 1.15)
    grain_map = np.array(
        Image.fromarray(rng.normal(size=(10, 82)).astype("f")).resize((n, n), Image.Resampling.BICUBIC)
    )
    texture(
        "bark",
        mono(177 + grain_map * 26 + noise(33) * 13 + grain * 16 - 37 * np.exp(-abs(grain_map) * 6)),
        0.58,
    )
    texture("satin", mono(238 + grain * 3 + grain_map * 3 + noise(6) * 2), 0.85)
    # Grey lobby marble: clouded ground, thin pale veins, 1.2 x 2.4 m slabs.
    drift = noise(5) * 1.7 + noise(15) * 0.55 + noise(60) * 0.12
    veins = np.exp(-abs(np.sin(x * 9 + y * 5 + drift)) * 11) + 0.6 * np.exp(-abs(np.sin(y * 13 - x * 4 + drift * 1.3)) * 16)
    marble = 214 + noise(4) * 6 + noise(20) * 4 + grain * 2 + 26 * veins
    marble[(x * 2 % 1 < 0.004) | (y % 1 < 0.004)] *= 0.74
    texture("marble", mono(marble), 2.4)
    # 抿石子: washed 1 cm chippings, mostly white and pale grey.
    chippings = 172 + (shade - 85) * 0.45 - 74 * np.exp(-27 * (next_edge - nearest)) + grain * 5
    texture("grit", mono(chippings) * [1, 0.985, 0.965], 0.30)
    # 二丁掛 of the vent house, 24 x 6 cm stacked with open dark joints of 1 cm.
    i, j = (x * 8).astype(int), (y * 32).astype(int)
    v = 228 + rng.normal(0, 4, (32, 8))[j, i] + grain * 8
    v[(x * 8 % 1 < 0.0417) | (y * 32 % 1 < 0.167)] *= 0.36
    texture("clinker", mono(v), 1.92)
    # Insulating roof blocks (麵包磚), 20 x 20 cm: a crowned face with rounded
    # edges, 48 px each so that the joints hold in the smaller mip levels.
    cells, px = 16, 48
    v, u = np.mgrid[: cells * px, : cells * px]
    edge = np.minimum.reduce([u % px, px - 1 - u % px, v % px, px - 1 - v % px]) / px * 0.20
    crown = 226 - 46 * np.exp(-edge / 0.012) - 78 * (edge < 0.004)
    crown += (rng.normal(0, 5, (cells, cells))[v // px, u // px] + rng.normal(0, 5, edge.shape)) * (edge >= 0.004)
    texture("blocks", mono(crown), 3.2)
    # 30 x 60 cm stone paving in stacked bond. The joints start from the garden
    # wall of the walk beside the ramp and share the rows of the banded paving.
    a, b = (x * 2.4 - 0.0125) % 2.4 / 0.3, (y * 2.4 - 0.075) % 2.4 / 0.6
    i, j = a.astype(int), b.astype(int)
    flag = 236 + rng.normal(0, 5, (4, 8))[j, i] + grain * 5 + noise(48) * 3
    flag[(a % 1 < 8 / n) | (b % 1 < 4 / n)] *= 0.5
    texture("flags", mono(flag), 2.4)
    # Pool floor in view 03: 4 x 8 cm grey setts in running bond.
    j = (y * 20).astype(int)
    a, b = (x * 10 + j % 2 / 2) % 10, y * 20
    sett = 176 + rng.normal(0, 17, (20, 10))[j, a.astype(int)] + grain * 9
    sett[(a % 1 < 0.08) | (b % 1 < 0.16)] *= 0.62
    texture("setts", mono(sett) * [0.97, 1, 1.02], 0.8)
    # Weathered standing stone: fine upright streaks with ochre and pale bands.
    streak = np.array(
        Image.fromarray(rng.normal(size=(7, 105)).astype("f")).resize((n, n), Image.Resampling.BICUBIC)
    )
    band = np.array(Image.fromarray(rng.normal(size=(4, 26)).astype("f")).resize((n, n), Image.Resampling.BICUBIC))
    v = 222 + streak * 8 + band * 9 + noise(12) * 6 + grain * 6 - 26 * np.exp(-abs(streak + band * 0.5) * 9)
    warmth = np.clip(band * 0.5 + 0.5, 0, 1)[:, :, None]
    texture("schist", mono(v) * (np.array([1, 0.96, 0.88]) * (1 - warmth) + np.array([1, 0.92, 0.79]) * warmth), 0.62)

    # 岩面 tile: riven stone, low ledges lit from one side, with no joints. Periodic.
    def riven(cells):
        a = np.tile(rng.normal(0, 1, (cells, cells)).astype("f"), (3, 3))
        im = Image.fromarray(a).resize((3 * n, 3 * n), Image.Resampling.BICUBIC)
        return np.array(im)[n : 2 * n, n : 2 * n]

    height = riven(5) + 0.62 * riven(11) + 0.34 * riven(25) + 0.10 * riven(70)
    step = height * 1.7
    ledge = np.floor(step) + np.clip((step % 1 - 0.80) / 0.20, 0, 1)
    relief = ledge * 0.55 + height * 0.9 + 0.05 * riven(170)
    fall = (np.roll(relief, 1, 0) - np.roll(relief, -1, 0)) + 0.6 * (np.roll(relief, 1, 1) - np.roll(relief, -1, 1))
    v = 218 + 62 * np.tanh(fall * 1.5) + 5 * riven(4) + 4 * grain
    texture("riven", mono(v) * [1, 0.995, 0.98], 1.2)


def contact_shadows(names, shapes, trees=()):
    # A second, plan-projected UV set bakes soft shade under the tree canopies,
    # along retaining walls and around the headhouse without runtime shadow maps.
    n = 1024

    def xy(x, y):
        return ((x + 40) * n / 84, (30 - y) * n / 60)

    layers = []
    for blur, weight in [(3, 0.46), (16, 0.29), (38, 0.23)]:
        im = Image.new("L", (n, n), 255)
        pen = ImageDraw.Draw(im)
        for shape in shapes:
            for g in shapely.get_parts(shape):
                pen.polygon([xy(x, y) for x, y in g.exterior.coords], 0)
                for ring in g.interiors:
                    pen.polygon([xy(x, y) for x, y in ring.coords], 255)
        for x, y, r in trees:
            pen.ellipse([xy(x - r, y + r), xy(x + r, y - r)], fill=54)
        layers.append(weight * np.asarray(im.filter(ImageFilter.GaussianBlur(blur))))
    index = len(textures)
    texture("shade" + str(index), sum(layers) + 5)
    for name in names:
        materials[name][0]["occlusionTexture"] = {"index": index, "texCoord": 1, "strength": 0.87}


def face(m, pts, light=1, uv=None):
    scale = materials[m][1]
    if uv is None:
        if scale:
            a, b = pts[:2]
            if all(v[2] == a[2] for v in pts):
                uv = [(x / scale, y / scale) for x, y, z in pts]
            else:
                i = 0 if abs(a[0] - b[0]) > abs(a[1] - b[1]) else 1
                uv = [(p[i] / scale, -p[2] / scale) for p in pts]
        else:
            uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
    # One shade per face or per vertex. Each is a grey level, or a linear RGB
    # tint for foliage whose hue varies within a single material.
    shades = light if isinstance(light, (tuple, list)) else (light,) * len(pts)
    faces[m].append(
        [
            (x, y, z, u, v, *(s if isinstance(s, tuple) else (s, s, s)))
            for (x, y, z), (u, v), s in zip(pts, uv, shades)
        ]
    )


def prism(m, shape, bottom, top, light=1, walls=True, underside=True):
    if m.startswith("Site ") and m != "Site creek" and not shape.is_empty and shape.bounds[3] > 10:
        for patch in grade.road_sections(shape):
            _prism(m, patch, bottom, top, light, walls, underside, grade.road_delta)
    else:
        _prism(m, shape, bottom, top, light, walls, underside, None)


def _prism(m, shape, bottom, top, light, walls, underside, offset):
    def pt(x, y, z):
        return (x, y, z + (offset(x) if offset and z > -3.8 else 0))

    for poly in shapely.get_parts(shapely.orient_polygons(shape)):
        if poly.area < 1e-6:
            continue
        for t in shapely.constrained_delaunay_triangles(poly).geoms:
            ps = list(shapely.orient_polygons(t).exterior.coords)[:3]
            scale = materials[m][1]
            uv = [(x / scale, y / scale) for x, y in ps] if offset and scale else None
            face(m, [pt(x, y, top) for x, y in ps], light, uv)
            if underside:
                face(m, [pt(x, y, bottom) for x, y in reversed(ps)], light * 0.5)
        if walls:
            for ring in [poly.exterior, *poly.interiors]:
                for a, b in zip(ring.coords, list(ring.coords)[1:]):
                    if a != b:
                        face(m, [pt(*a, bottom), pt(*b, bottom), pt(*b, top), pt(*a, top)], light * 0.82)


def trim_overlaps(source):
    """Cut backing rectangles around coplanar trim once, before glTF export.

    Group by plane and facing. Opposite sides, transparency and irregular
    surfaces are independent. The smaller rectangle takes precedence.
    """
    groups = defaultdict(list)
    result = {name: [] for name in source}
    for name, polys in source.items():
        for index, points in enumerate(polys):
            if len(points) != 4 or materials[name][0].get("doubleSided"):
                result[name].append(points)
                continue
            a,b,c,d = points
            u = [i for i in range(3) if a[i]!=b[i]]
            v = [i for i in range(3) if a[i]!=d[i]]
            if (len(u)!=1 or len(v)!=1 or u==v or
                any(c[i]!= (b[i] if i==u[0] else d[i]) for i in range(3))):
                result[name].append(points)
                continue
            u,v=u[0],v[0]
            axis=3-u-v
            signed=(b[u]-a[u])*(d[v]-a[v])
            normal=(signed>0)==((u+1)%3==v)
            x,y=(axis+1)%3,(axis+2)%3
            rect=shapely.box(a[x],a[y],c[x],c[y])
            groups[axis,round(a[axis],6),normal].append((abs(signed),name,index,rect,u,v))

    for (axis,_,normal), group in groups.items():
        group.sort()
        tree=shapely.STRtree([item[3] for item in group])
        x,y=(axis+1)%3,(axis+2)%3
        for i,(_,name,index,rect,u,v) in enumerate(group):
            points=source[name][index]
            visible=rect
            for j in tree.query(rect):
                if j<i and not visible.touches(group[j][3]):
                    visible=visible.difference(group[j][3])
            if visible.area >= rect.area-1e-9:
                result[name].append(points)
                continue

            # Interpolate the original UVs and baked vertex shading at each cut.
            a,b,c,d=np.asarray(points)
            for patch in shapely.get_parts(visible):
                if patch.area<1e-9:
                    continue
                for tri in shapely.constrained_delaunay_triangles(patch).geoms:
                    corners=[]
                    for px,py in list(shapely.orient_polygons(tri,exterior_cw=not normal).exterior.coords)[:3]:
                        du=((px if u==x else py)-a[u])/(b[u]-a[u])
                        dv=((px if v==x else py)-a[v])/(d[v]-a[v])
                        corners.append(tuple((1-dv)*((1-du)*a+du*b)+dv*((1-du)*d+du*c)))
                    result[name].append(corners)
    return result


def save(path, creek):
    blob = bytearray()
    views, access, images, meshes = [], [], [], []

    def block(data, target=None):
        entry = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}
        if target:
            entry["target"] = target
        views.append(entry)
        blob.extend(data)
        blob.extend(b"\0" * (-len(blob) % 4))
        return len(views) - 1

    def attr(arr, kind, code, **meta):
        v = block(arr.tobytes(), 34963 if kind == "SCALAR" else 34962)
        access.append(dict(bufferView=v, componentType=code, count=len(arr), type=kind, **meta))
        return len(access) - 1

    webp = []
    for name, (im, _) in textures.items():
        buf = io.BytesIO()
        png = im.mode == "RGBA"
        quality = im.info.get("webp")
        webp.append(bool(quality))
        if quality:
            im.save(buf, "WEBP", quality=quality, method=4, exact=True)
        else:
            im.save(buf, "PNG" if png else "JPEG", quality=88)
        images.append(
            {
                "name": name,
                "bufferView": block(buf.getvalue()),
                "mimeType": "image/webp" if quality else "image/png" if png else "image/jpeg",
            }
        )
    angle = radians(122.68)
    c, s = cos(angle), sin(angle)
    count = 0
    for name, polys in trim_overlaps(faces).items():
        # No shared smooth normals. glTF flat normals keep stone returns and fins sharp.
        unique, indices = {}, []
        for poly in polys:
            ids = [unique.setdefault(v, len(unique)) for v in poly]
            indices.extend(ids[:3])
            if len(ids) == 4:
                indices.extend((ids[0], ids[2], ids[3]))
        count += len(indices) // 3
        x, y, z, u, v, *tint = np.array(list(unique)).T
        # The long entry walk descends from lobby FFL to the street. Keep the
        # underside of the lot fixed and lower its planting and pavers together.
        approach = (x > 20.95) & (y > -4.01) & (y < 1.94) & (z > -0.9)
        if name.startswith(("T", "Bark", "Planting")):
            approach = (x > 20.95) & (y > -5) & (y < 3.0)
        # The gate leaves hang level from their posts.
        if name.startswith(("Site ", "Gate leaf")):
            approach[:] = False
        z[approach] -= np.minimum(0.9, (x[approach] - 20.95) * 0.9 / (39.98 - 20.95))
        pos = np.column_stack((s * x - c * y, z + 1, -c * x - s * y)).astype("<f4")
        rgb = np.full((len(x), 4), 255, "u1")
        rgb[:, :3] = np.rint(np.column_stack(tint) * 255).clip(0, 255)
        att = {
            "POSITION": attr(pos, "VEC3", 5126, min=pos.min(0).tolist(), max=pos.max(0).tolist()),
            "COLOR_0": attr(rgb, "VEC4", 5121, normalized=True),
        }
        if (
            "baseColorTexture" in materials[name][0]["pbrMetallicRoughness"]
            or "emissiveTexture" in materials[name][0]
        ):
            att["TEXCOORD_0"] = attr(np.column_stack((u, v)).astype("<f4"), "VEC2", 5126)
        if "occlusionTexture" in materials[name][0]:
            uv = np.column_stack(((x + 40) / 84, (30 - y) / 60)).astype("<f4")
            att["TEXCOORD_1"] = attr(uv, "VEC2", 5126)
        short = len(unique) < 65535
        ix = attr(np.array(indices, dtype="<u2" if short else "<u4"), "SCALAR", 5123 if short else 5125)
        meshes.append(
            {
                "name": name,
                "primitives": [{"attributes": att, "indices": ix, "material": list(materials).index(name)}],
            }
        )
    nodes = [{"name": m["name"], "mesh": i} for i, m in enumerate(meshes)]
    drawn = count
    forms = {}

    def shape(form):
        # Plan axes to glTF: Y up. The turn of the site goes into every instance.
        points, normals, uv, tint, index = form
        pos, nor = (np.column_stack((v[:, 0], v[:, 2], -v[:, 1])).astype("<f4") for v in (points, normals))
        rgb = np.full((len(pos), 4), 255, "u1")
        rgb[:, :3] = np.rint(tint * 255).clip(0, 255)
        att = {
            "POSITION": attr(pos, "VEC3", 5126, min=pos.min(0).tolist(), max=pos.max(0).tolist()),
            "NORMAL": attr(nor, "VEC3", 5126),
            "COLOR_0": attr(rgb, "VEC4", 5121, normalized=True),
            "TEXCOORD_0": attr(uv.astype("<f4"), "VEC2", 5126),
        }
        return {"attributes": att, "indices": attr(index.astype("<u2"), "SCALAR", 5123)}

    for plant in plants:
        # Groups of one form share its vertices.
        if id(plant.form) not in forms:
            forms[id(plant.form)] = shape(plant.form)
            count += len(plant.form[-1]) // 3
        drawn += len(plant.form[-1]) // 3 * len(plant.places)
        feet, turns, scales, tints = zip(*plant.places)
        x, y, z = np.array(feet).T
        half = (np.array(turns) + np.arctan2(c, s)) / 2
        size = np.array(scales)
        each = {
            "TRANSLATION": np.column_stack((s * x - c * y, z + 1, -c * x - s * y)),
            "ROTATION": np.column_stack((0 * x, np.sin(half), 0 * x, np.cos(half))),
            "SCALE": size[:, [0, 2, 1]],
        }
        if tints[0] is not None:
            each["_COLOR_0"] = np.array(tints)
        each = {k: attr(v.astype("<f4"), "VEC4" if k == "ROTATION" else "VEC3", 5126) for k, v in each.items()}
        material = list(materials).index(plant.material)
        meshes.append({"name": plant.material, "primitives": [{**forms[id(plant.form)], "material": material}]})
        nodes.append(
            {
                "name": plant.material,
                "mesh": len(meshes) - 1,
                "extensions": {"EXT_mesh_gpu_instancing": {"attributes": each}},
            }
        )
    doc = {
        "asset": {"version": "2.0", "generator": "Xuesen / architectural model"},
        "scene": 0,
        "scenes": [{"name": "富宇學森", "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "accessors": access,
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
        "images": images,
        "textures": [
            {"extensions": {"EXT_texture_webp": {"source": i}}} if w else {"source": i} for i, w in enumerate(webp)
        ],
        "materials": [a for a, b in materials.values()],
    }
    used = ["EXT_texture_webp"] * any(webp) + ["EXT_mesh_gpu_instancing"] * bool(plants)
    if used:
        doc["extensionsUsed"] = doc["extensionsRequired"] = used
    # The viewer cuts a matching hole in its horizontal ground plane.
    doc["scenes"][0]["extras"] = {
        "creekBank": list(creek.exterior.coords)[:-1],
        "gradedGround": grade.field(creek),
    }
    data = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    data += b" " * (-len(data) % 4)
    path.write_bytes(
        struct.pack("<4s3I4s", b"glTF", 2, len(data) + len(blob) + 28, len(data), b"JSON")
        + data
        + struct.pack("<I4s", len(blob), b"BIN\0")
        + blob
    )
    print(path, count, "triangles,", drawn, "drawn,", len(meshes), "meshes,", path.stat().st_size, "bytes")
