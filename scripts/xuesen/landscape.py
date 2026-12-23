"""March 30 planting schedule, trees and hatch outlines in local plan metres."""

import json
import random
from math import cos, hypot, pi, sin
from pathlib import Path

import grade
import creek_garden
import drains
import fence
import gates
import paving
import shapely
from mesh import face, mat, prism, texture
from PIL import Image, ImageDraw
from pond import bank, gravel, keep_clear, rim
from pond import lift as terrace_lift
from shapely import LineString, MultiPoint, Point, Polygon, union_all

folder = Path(__file__).parent
sites = json.loads((folder / "trees.json").read_text())
beds = json.loads((folder / "beds.json").read_text())
# Chinese labels on the schedule and markup take priority over inconsistent Latin names.
# Count, nursery height, spread, clear stem, trunk diameter, leaf type, habit.
species = [
    ("青楓", 10, (3.2, 3.5), (2, 2.5), 2, 0.10, "maple", "fan"),
    ("樟樹", 8, (3.2, 3.5), (3.5, 4), 2, 0.10, "round", "dome"),
    ("象牙木（錐形）", 2, (2, 2.5), (1.8, 2), 1.6, 0.08, "small", "cone"),
    ("茄冬", 2, (3.2, 3.5), (2.5, 2.8), 2, 0.12, "round", "dome"),
    ("台灣櫸木", 10, (3.2, 3.5), (2, 2.5), 2, 0.10, "narrow", "fan"),
    ("鐵冬青", 3, (2, 2.5), (1.8, 2), 1.5, 0.08, "fruit", "dome"),
    ("象牙木", 10, (2, 2.5), (1.8, 2), 0.6, 0.08, "small", "oval"),
    ("光臘樹", 1, (3, 5), (3, 3.5), 2, 0.08, "narrow", "fan"),
    ("楓港柿", 4, (1.8, 2.2), (1.2, 1.6), 1.5, 0.08, "small", "dome"),
    ("小葉紫薇", 3, (1.8, 2), (1.2, 1.6), 1.5, 0.08, "bloom", "fan"),
    ("象牙木（優型）", 1, (2.5, 3), (1.5, 1.8), 1, 0.10, "small", "tier"),
]
# Hatch pattern on the shrub plan, schedule name, leaf type, height.
shrubs = {
    "ANSI38": ("熊貓仙丹", "red", 0.33),
    "ANSI32": ("宮粉仙丹", "pink", 0.33),
    "TRIANGLES": ("鵝掌藤", "round", 0.31),
    "ANSI33": ("福建茶", "small", 0.33),
    "HEXAGONS": ("長紅木", "small", 0.45),
    "ANSI36": ("金露花", "violet", 0.42),
    "ZIGZAG": ("樹蘭", "round", 0.45),
    "SOLID": ("羅漢松", "needle", 1.91),
}
# The 0330 markup asks for green crowns accented by leaf and flower colour,
# not crowns in full bloom. Each entry lists the mature greens, the weighted
# accents that species shows (new flush, turning leaves, samaras), the share of
# accented sprays per tree and the bark. Flowers and berries are in the leaf map.
ivory = (
    ["6aa65a", "77b464", "5f9a52"],
    [("b8d464", 4), ("d09c5c", 2), ("ecc958", 0.7)],
    (0.14, 0.24),
    "4a4441",
)
foliage = {
    # Yellow-green maple, turning gold to red from the outer sprays.
    "T1": (
        ["cfe873", "bfe062", "dcef7e"],
        [("fff05a", 5), ("ffcf4a", 3), ("ff9a3e", 1.2), ("f2603e", 0.6)],
        (0.32, 0.56),
        "8e8c7a",
    ),
    # Camphor's lime and bronze spring flush over dark leaves, a few red old leaves.
    "T2": (
        ["8fbe62", "9dca6c", "80b058"],
        [("d6ee6e", 5), ("ece670", 3), ("e6a862", 2), ("e2583c", 0.6)],
        (0.22, 0.36),
        "6b5a4b",
    ),
    "T3": ivory,
    # Bishop wood: bronze new leaves and scattered red old ones.
    "T4": (
        ["80b858", "8cc460", "74ac50"],
        [("c9e268", 4), ("e2965a", 2), ("ee5238", 1.2)],
        (0.2, 0.32),
        "7d5d4a",
    ),
    # Zelkova turns yellow, amber and rust.
    "T5": (
        ["b4dc6a", "c1e474", "a6d060"],
        [("fbe25c", 4), ("fab84c", 3), ("de8640", 1.5)],
        (0.3, 0.52),
        "8d857a",
    ),
    # Ilex keeps green leaves. The red berries are in its leaf map.
    "T6": (["ffffff", "e9f2e2", "f3f6e6"], [], (0, 0), "8f8a80"),
    "T7": ivory,
    # Griffith's ash carries cream panicles, then pale pink samaras.
    "T8": (
        ["b6e074", "c3ea7e", "a8d46a"],
        [("f6f0b4", 4), ("f4d2a8", 2), ("e4f296", 1.5)],
        (0.2, 0.3),
        "9a8f7c",
    ),
    # Fenggang persimmon's red-bronze new shoots.
    "T9": (
        ["6aa65a", "77b464"],
        [("e6704c", 4), ("f2a452", 2), ("f6d058", 1)],
        (0.26, 0.38),
        "4d4743",
    ),
    # Crape myrtle panicles are in the leaf map. Each tree has its own cast.
    "T10": (["ffffff", "f6e2f6", "fff0e6"], [], (0, 0), "b09a84"),
    "T11": ivory,
}
# Shrub sprays grade from the stem colour to a weighted tip colour.
shrub_tones = {
    "ANSI38": ("d5dccd", [("ffffff", 1)]),
    "ANSI32": ("d5dccd", [("ffffff", 1)]),
    "TRIANGLES": ("6aaa4e", [("a6d862", 3), ("d2ec72", 1)]),
    "ANSI33": ("4e8449", [("6ba456", 4), ("9cc65e", 1)]),
    # Syzygium flushes orange-red, fading through salmon to green.
    "HEXAGONS": ("649c4a", [("ff6a44", 4.5), ("ffa868", 2.5), ("ee6478", 1), ("a8c85e", 2)]),
    "ANSI36": ("dfe4cf", [("ffffff", 1)]),
    "ZIGZAG": ("66a44c", [("9cd05a", 3.4), ("e6ea66", 1.6)]),
    "SOLID": ("467a48", [("6aa658", 3), ("9ac860", 1.2), ("c0e26c", 0.8)]),
}
bark_base = "b09a84"
rng = random.Random(452)
u = rng.uniform
# Colour draws stay separate from the placement sequence above.
tone = random.Random(330)


def lin(code):
    """Linear RGB of an sRGB swatch, for vertex tints under a white material."""
    return tuple(
        v / 3294.6 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in bytes.fromhex(code)
    )


def blend(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def pick(options, lean=0.5):
    # A tree leaning late favours the accents listed last, the deeper autumn tones.
    middle = (len(options) - 1) / 2
    weights = [w * 2.2 ** ((lean - 0.5) * (i - middle)) for i, (_, w) in enumerate(options)]
    return lin(tone.choices(options, weights)[0][0])


def leaves(kind):
    # Keep texture sampling independent from plant placement. Clusters of
    # alternating leaves leave gaps that survive the smaller mip levels.
    rng = random.Random("xuesen-" + kind)
    u = rng.uniform
    im = Image.new("RGBA", (512, 512))
    pen = ImageDraw.Draw(im)
    width = {"needle": 0.09, "narrow": 0.19, "round": 0.35, "maple": 0.46}.get(kind, 0.28)
    # Petal or berry colour, share of shoots that carry them, cluster size
    # and the leaf green. Crape myrtle panicles and ixora heads are large.
    flowers = {
        "bloom": ((236, 104, 180), 0.4, 1.5, (120, 166, 84)),
        "fruit": ((212, 44, 26), 0.44, 1, (88, 140, 70)),
        "red": ((255, 72, 36), 0.6, 1.6, (92, 146, 68)),
        "pink": ((255, 138, 164), 0.6, 1.6, (111, 161, 84)),
        "violet": ((158, 126, 224), 0.45, 1.3, (190, 206, 80)),
    }
    profile = [(0, 0), (0.23, 0.76), (0.54, 1), (0.8, 0.64), (1, 0)]
    if kind == "maple":
        profile = [(0, 0), (0.13, 0.94), (0.29, 0.42), (0.72, 1), (0.51, 0.26), (1, 0)]

    def colour(rgb, value):
        return tuple(min(255, int(v * value)) for v in rgb) + (255,)

    def leaf(x, y, angle, light):
        length = u(12, 23) if kind in ("small", "fruit") else u(17, 31)
        dx, dy = cos(angle) * length, sin(angle) * length
        # Young leaves are warmer. The two sides of the blade catch different light.
        warm = u(-1, 1) + (0.52 - y / 512)
        palette = (218 + 32 * warm, 245, 210 - 42 * warm)
        if kind in flowers:
            r, g, b = flowers[kind][3]
            palette = (r + 28 * warm, g + 10 * warm, b - 13 * warm)
        for side in (-1, 1):
            w = side * width * u(0.68, 1.15)
            points = [(x + dx * a - dy * b * w, y + dy * a + dx * b * w) for a, b in profile]
            pen.polygon(points, colour(palette, light * (0.78 if side < 0 else 1)))
        if kind != "needle":
            pen.line([(x, y), (x + dx * 0.83, y + dy * 0.83)], colour(palette, light * 1.12))

    def blossom(x, y):
        petal, _, size, _ = flowers[kind]

        def dot(cx, cy, r, fill):
            pen.ellipse((cx - r * size, cy - r * size, cx + r * size, cy + r * size), fill)

        if kind == "violet":
            # Golden dewdrop: a drooping lavender raceme, then orange berries.
            lean = u(-0.5, 0.5)
            for n in range(9):
                cx, cy = x + lean * n * 4 + u(-3, 3), y + n * 5 * size
                dot(cx, cy, 4, colour(petal, u(0.8, 1.12)))
                dot(cx, cy, 1, (244, 240, 255, 255))
            for n in range(4):
                cx, cy = x + lean * (36 + n * 5) + u(-4, 4), y + (46 + n * 6) * size
                dot(cx, cy, 4, colour((236, 164, 44), u(0.85, 1.1)))
            return
        for _ in range(7 if kind == "fruit" else 11):
            cx, cy = rng.gauss(x, 9 * size), rng.gauss(y, 8 * size)
            tone = u(0.72, 1.12)
            if kind == "fruit":
                dot(cx, cy, 5, colour(petal, tone))
                dot(cx - 2, cy - 3, 1, (255, 176, 150, 255))
                continue
            for sx, sy in ((3, 0), (0, 3), (-3, 0), (0, -3)):
                dot(cx + sx * size, cy + sy * size, 3, colour(petal, tone))
            dot(cx, cy, 1, (255, 201, 113, 255))

    # Stagger the tips and curve each shoot out from a shared stem.
    count = 16 if kind == "needle" else 10
    for j in range(count):
        a = ((j + u(0.1, 0.9)) / count - 0.5) * 2.78
        length = u(0.73, 1) * (452 - 220 * abs(sin(a)))
        x, y = 256, 510
        for k in range(9):
            a += u(-0.17, 0.17)
            direction = a * min(1, (k + 0.15) / 2)
            x1, y1 = x + sin(direction) * length / 9, y - cos(direction) * length / 9
            pen.line([(x, y), (x1, y1)], (108, 90, 55, 255), max(1, 4 - k // 2))
            x, y = x1, y1
            if k < 2:
                continue
            for side in [-1, 1]:
                b = a + side * u(0.42, 1.18) - pi / 2
                d = u(29, 71)
                tx, ty = x + d * cos(b), y + d * sin(b)
                if not (31 < tx < 481 and 31 < ty < 464):
                    continue
                pen.line([(x, y), (tx, ty)], (141, 133, 80, 255), 2)
                lit = u(0.71, 1.23) * (1.12 - ty * 0.00069)
                for n in range(8):
                    t = n / 8
                    angle = b if n == 0 else b + (-1) ** n * u(0.55, 1.35)
                    leaf(tx + (x - tx) * t, ty + (y - ty) * t, angle, lit * u(0.78, 1.15))
                if kind in flowers and k >= 6 and rng.random() < flowers[kind][1]:
                    blossom(tx, ty)
    texture(
        kind,
        im.resize((256, 256), Image.Resampling.LANCZOS)
        .quantize(128, method=Image.Quantize.FASTOCTREE)
        .convert("RGBA"),
    )


def limb(bark, p, q, base, tip, trunk=False, tint=(1, 1, 1)):
    # Rings perpendicular to the branch keep near-horizontal twigs round.
    # Save two sides per twig, retaining the six-sided trunk.
    dx, dy, dz = (b - a for a, b in zip(p, q))
    run = hypot(dx, dy)
    length = hypot(run, dz)
    if trunk:
        # Adjacent trunk segments share a level ring and continuous bark UVs.
        sides = 6
        ux, uy, vx, vy, vz = 1, 0, 0, 1, 0
        v0, v1 = -p[2], -q[2]
    else:
        sides = 4
        ux, uy = -dy / run, dx / run
        vx, vy, vz = -uy * dz / length, ux * dz / length, run / length
        v0, v1 = 0, -length

    def ring(c, r):
        points = []
        for j in range(sides):
            a = j * 2 * pi / sides
            s, t = r * cos(a), r * sin(a)
            points.append((c[0] + ux * s + vx * t, c[1] + uy * s + vy * t, c[2] + vz * t))
        return points

    a, b = ring(p, base), ring(q, tip)
    for j in range(sides):
        u0, u1 = j / sides, (j + 1) / sides
        face(
            bark,
            [a[j - 1], a[j], b[j], b[j - 1]],
            [tuple(v * (0.84 if trunk else 0.72) for v in tint)] * 4,
            [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
        )


def spray(m, p, r, h, a, tilt, lum, stem=(1, 1, 1), tip=(1, 1, 1)):
    # Roll around the shoot's axis so side-on cards keep their proportions.
    x, y, z = p
    ca, sa = cos(a), sin(a)
    ct, st = cos(tilt), sin(tilt)
    roll = u(-0.43, 0.43)
    if m is None:
        return
    dx = r * (-sa * cos(roll) - ca * ct * sin(roll))
    dy = r * (ca * cos(roll) - sa * ct * sin(roll))
    dz = r * st * sin(roll)
    sx, sy, sz = h * st * ca, h * st * sa, h * ct
    vs = [
        (x - dx, y - dy, z - dz),
        (x + dx, y + dy, z + dz),
        (x + dx + sx, y + dy + sy, z + sz + dz),
        (x - dx + sx, y - dy + sy, z + sz - dz),
    ]
    uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
    bend = 0.34 * r
    mid = (x + 0.5 * sx + bend * ca * ct, y + 0.5 * sy + bend * sa * ct, z + 0.5 * sz - bend * st)
    # Shaded at the stem, graded towards the tip colour of this spray.
    core, *shade = [
        tuple(v * min(1, lum * k) for v in c)
        for c, k in [(blend(stem, tip, 0.62), 0.84), (stem, 0.32), (stem, 0.36), (tip, 1), (tip, 0.94)]
    ]
    for i in range(4):
        face(m, [vs[i - 1], vs[i], mid], [shade[i - 1], shade[i], core], [uv[i - 1], uv[i], (0.5, 0.5)])


def plant(garden, walk, hedge, building, columns):
    shapely.prepare([building, columns])
    for key in dict.fromkeys([s[6] for s in species] + [s[1] for s in shrubs.values()]):
        leaves(key)
    bark = mat("Bark", bark_base, tex="bark")
    result = []
    for i, (label, count, heights, widths, clear, dbh, leaf, habit) in enumerate(species, 1):
        code = "T" + str(i)
        assert len(sites[code]) == count
        m = mat(code + " " + label, "ffffff", tex=leaf, mask=True)
        greens, accents, share, bark_code = foliage[code]
        rind = tuple(min(1, a / b) for a, b in zip(lin(bark_code), lin(bark_base)))
        for n, (x, y) in enumerate(sites[code]):
            # Neighbours of one species differ in how far the colour has come on.
            turned, lean = tone.uniform(*share), tone.random()
            green = lin(greens[n % len(greens)])
            h = u(*heights)
            r = u(*widths) / 2
            if code == "T9":
                # Use the compact end of the nursery range beside the stepping stones.
                r = widths[0] / 2 + (r - widths[0] / 2) * 0.25
                h = heights[0] + (h - heights[0]) * 0.60
            result.append((x, y, r))
            a = u(0, 2 * pi)
            low = min(h * (0.64 if code == "T9" else 0.50), clear) * u(0.88, 1.02)
            dz = grade.level(x, y) - 0.006 if 14 < x < 20.95 and y > 1.95 else 0
            if -14.39<=x<-4 and y>4.425:
                dz = -.155
            # Trees on the west terrace stand 60 cm above the plaza.
            dz += terrace_lift(x, y)
            p = (x, y, -0.24 + dz if x < -14.39 else -0.12 + dz)
            radius = dbh * 0.90
            for j in range(3):
                q = (x + cos(a) * 0.043 * (j + 1), y + sin(a) * 0.043 * (j + 1), low * (j + 1) / 3 + dz)
                limb(bark, p, q, radius, dbh * (0.56 - 0.058 * j), trunk=True, tint=rind)
                radius = dbh * (0.56 - 0.058 * j)
                p = q
                a += u(-0.51, 0.51)
            # Extend the leader through the crown. Branches fork at different heights.
            tip = (p[0] + 0.07 * cos(a), p[1] + 0.07 * sin(a), h * 0.88 + dz)
            limb(bark, p, tip, radius, 0.011, trunk=True, tint=rind)
            for j in range(10):
                f = j / 10
                a += 2.4 + u(-0.31, 0.31)
                spread = {
                    "cone": 1 - f * 0.85,
                    "fan": 0.71 + 0.24 * sin(pi * f) - 0.35 * f**3,
                    "oval": 0.74 + 0.25 * sin(pi * f),
                    "tier": 1 - 0.45 * f,
                }.get(habit, 1 - 0.45 * f * f)
                reach = spread * r * u(0.33, 0.59)
                # Prune low branches over the pond footpath.
                over_path = code == "T9" and gravel.distance(Point(x + r * cos(a), y + r * sin(a))) < 0.58
                if over_path:
                    reach *= 0.56
                root = tuple(v + (w - v) * f * 0.83 for v, w in zip(p, tip))
                end = (
                    root[0] + reach * cos(a),
                    root[1] + reach * sin(a),
                    root[2] + (h + dz - root[2]) * u(0.16, 0.34),
                )
                if not columns.intersects(LineString([root[:2], end[:2]])):
                    limb(bark, root, end, dbh * (0.28 - 0.13 * f), 0.007, tint=rind)
                for side in [-1, 1]:
                    angle = a + side * u(0.31, 0.94)
                    b = (
                        end[0] + cos(angle) * reach * 0.41,
                        end[1] + sin(angle) * reach * 0.41,
                        end[2] + (h + dz - end[2]) * 0.17,
                    )
                    if not columns.intersects(LineString([end[:2], b[:2]])):
                        limb(bark, end, b, 0.012 - 0.005 * f, 0.0035, tint=rind)
                    # Two sprays at a twig tip, one in the shaded inner crown.
                    for k in range(3):
                        turn = angle + (0, 2.10, -2.10)[k] + u(-0.47, 0.47)
                        # Let lower tips droop away from the crown. Keep the leader upright.
                        tilt = u(0.20, 0.87) + (0.65, 0.80, 0.10)[k] * (1 - 0.72 * f)
                        rr = r * spread**0.55 * u(0.34, 0.52)
                        size = min(0.96 * r, max(0.51 * r, (h - low) * u(0.33, 0.55)))
                        if over_path:
                            size *= 0.72
                            rr *= 0.76
                        bx, by, bz = end if k == 1 else b
                        start = (
                            bx - 0.14 * size * sin(tilt) * cos(turn),
                            by - 0.14 * size * sin(tilt) * sin(turn),
                            bz - size * u(0.14, 0.32) * cos(tilt),
                        )
                        exposure = (0.65 + f * 0.51) * (0.68 if k == 1 else 1)
                        # Colour comes first to the outer and upper sprays.
                        stem = blend(green, lin(tone.choice(greens)), tone.random())
                        hue, lift = stem, 1
                        if tone.random() < turned * (0.5 + f) * (0.35 if k == 1 else 1.2):
                            # Young and turning leaves are thinner and catch more light.
                            hue, lift = pick(accents, lean), 1.22
                            stem = blend(stem, hue, 0.4)
                        # Crowns stay out of the columns, and no spray comes out of the
                        # building again on the other side of a wall.
                        ends = [(start[0] + s * rr * -sin(turn), start[1] + s * rr * cos(turn)) for s in (-1, 1)]
                        reach = size * sin(tilt)
                        ends += [(a_ + reach * cos(turn), b_ + reach * sin(turn)) for a_, b_ in ends]
                        card = MultiPoint(ends).convex_hull
                        through = columns.intersects(card) or (
                            building.intersects(card) and len(shapely.get_parts(card.difference(building))) > 1
                        )
                        spray(None if through else m, start, rr, size, turn, tilt, exposure * u(0.85, 1.22) * lift, stem, hue)
            if x >= -14.39 and (x > 20 or not walk.contains(Point(x, y))) and not creek_garden.tree_well.contains(Point(x,y)):
                prism(
                    hedge,
                    Point(x, y).buffer(0.34, quad_segs=3),
                    -0.09 + dz,
                    0.017 + dz,
                    0.66,
                    underside=False,
                )
    mats = {k: mat("Planting " + v[0], "ffffff", tex=v[1], mask=True) for k, v in shrubs.items()}

    def tint(key):
        stem, tips = shrub_tones[key]
        return lin(stem), pick(tips)

    shrub_bases = []
    clear_path = walk.buffer(0.12)
    taken = paving.entry.buffer(0.12) | gates.footprint.buffer(0.12)
    # Bedding plants stop at the clipped hedges and do not grow through them.
    hedges = union_all([Polygon(outline).buffer(0) for key, outline in beds if key in ("SOLID", "TALL")])
    for key, outline in beds:
        # "TALL" is the same yew pine grown above the terrace and balcony walls
        # beside it (coping at +1.16 and +1.09 m), so that it screens them.
        tiers = 6 if key == "TALL" else 4
        key = "SOLID" if key == "TALL" else key
        patch = Polygon(outline).buffer(0)
        a, b, c, d = patch.bounds
        step = 0.34 if key == "SOLID" else 0.32
        for i in range(1 + int((c - a) / step)):
            for j in range(1 + int((d - b) / step)):
                x, y = a + (i + u(0.15, 0.85)) * step, b + (j + u(0.15, 0.85)) * step
                p = Point(x, y)
                if (
                    not patch.contains(p)
                    or keep_clear.contains(p)
                    or clear_path.contains(p)
                    or (x < 21 and not garden.contains(p))
                    or (key != "SOLID" and hedges.contains(p))
                ):
                    continue
                if key == "SOLID":
                    x, y = fence.behind(x, y)
                    p = Point(x, y)
                # No plant over a drain pit. It still takes its draws, so the others stay put.
                # Nor on the entrance stone or in the gates.
                m = None if drains.clear[key == "SOLID"].contains(p) or taken.contains(p) else mats[key]
                if m:
                    shrub_bases.append((x, y, 0.32 if key != "SOLID" else 0.45))
                ground = -0.228 if x < -14.39 or (x<-4 and y>4.425) else -0.06
                ground += terrace_lift(x, y)
                if 14 < x < 20.95 and y > 1.95:
                    ground += grade.level(x, y) - 0.006
                if bank.contains(p):
                    ground += 0.07
                # Adjacent plants grow in drifts, with a little individual variation.
                drift = sin(2.8 * x + y) * cos(2.2 * y - x)
                h = shrubs[key][2] * (u(0.88, 1.16) + 0.15 * drift)
                angle = u(0, 2 * pi)
                if key == "SOLID":
                    # Overlapping tiers of clipped yew pine sprays.
                    for k in range(tiers):
                        spray(
                            m,
                            (x, y, ground + k * 0.35 + 0.09 * drift),
                            0.50 - k * 0.022,
                            0.91,
                            angle + k * 2.4,
                            u(-0.68, 0.68),
                            0.72 + min(k, 3) * 0.14,
                            *tint(key),
                        )
                    continue
                for k in range(2):
                    spray(
                        m,
                        (x, y, ground),
                        0.37,
                        h * 1.32,
                        angle + k * 2.03,
                        u(0.08, 0.70),
                        u(0.82, 1.27) + 0.12 * drift,
                        *tint(key),
                    )
    # Low planting follows the retained strip between the grille and the pool.
    for j in range(22):
        x, y = -24.32 - 0.57 * max(0, (j - 9) / 12), -2.48 - j * 0.197
        if not rim.buffer(0.10).contains(Point(x, y)):
            for k in range(3):
                h, lum = u(0.48, 0.75), u(0.85, 1.2)
                spray(mats["ANSI33"], (x, y, terrace_lift(x, y) - 0.23), 0.42, h, j + k * 2, 0.44, lum, *tint("ANSI33"))
    return result, shrub_bases
