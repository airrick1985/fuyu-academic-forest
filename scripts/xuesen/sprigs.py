"""Leaf maps for the plants in flora.py: four drawings per species in one atlas.

Every leaf is a small folded blade, foreshortened by its own attitude and drawn from
back to front. The layers in front shade those behind, so that a flat card keeps
some depth. "Sprigs" grow from the foot of the cell on a twig, for the open crowns
of trees. "Patches" fill the cell, for the skin of hedges and cushions.
"""

import hashlib
import os
import random
import tempfile
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from mesh import texture
from PIL import Image, ImageChops, ImageDraw, ImageFilter

CELL = 512
OVER = 2  # Drawn at twice the size.
N = CELL * OVER
LAYERS = 6

# Half width along a blade from the stalk to the tip, over its length.
OVATE = [0, 0.17, 0.25, 0.275, 0.26, 0.215, 0.15, 0.075, 0]
ELLIPTIC = [0, 0.13, 0.20, 0.235, 0.24, 0.22, 0.17, 0.09, 0]
STRAP = [0, 0.055, 0.085, 0.10, 0.105, 0.10, 0.085, 0.05, 0]
SPOON = [0, 0.10, 0.17, 0.235, 0.285, 0.31, 0.29, 0.19, 0]
LOBE = [0.02, 0.09, 0.135, 0.15, 0.14, 0.115, 0.08, 0.04, 0]
# Formosan maple: five lobes, the outer pair small.
PALM = [(-1.75, 0.50), (1.75, 0.50), (-0.86, 0.82), (0.86, 0.82), (0, 1)]


class Sheet:
    def __init__(self, seed):
        self.rng = random.Random("xuesen " + seed)
        self.leaves = []  # Depth, then the call that draws it.

    def leaf(self, x, y, angle, length, colour, depth, profile=OVATE, lobes=None, gloss=0.25, fold=0.35):
        """One blade from (x, y). Angles are clockwise from straight up, sizes in cells."""
        u = self.rng.uniform
        lean = u(-0.95, 0.75)  # Out of the sheet: foreshortens the blade.
        roll = u(-1.0, 1.0)
        droop = u(0.05, 0.42)
        warm = u(-1, 1)
        value = u(0.84, 1.14)
        r, g, b = colour
        tint = (r * (1 + 0.07 * warm), g * (1 + 0.015 * warm), b * (1 - 0.12 * warm))

        def draw(pen):
            for turn, share in lobes or [(0, 1)]:
                self.blade(pen, x, y, angle + turn, length * share, tint, value, lean, roll, droop, profile, gloss, fold)

        self.leaves.append((depth, draw))

    @staticmethod
    def blade(pen, x, y, angle, length, tint, value, lean, roll, droop, profile, gloss, fold):
        n = len(profile) - 1
        cl, sl, cr, sr = cos(lean), sin(lean), cos(roll), sin(roll)
        dx, dy = sin(angle), -cos(angle)
        rows = []
        for i, w in enumerate(profile):
            t = i / n
            a = t * length
            row = []
            for s in (-1, -0.5, 0, 0.5, 1):
                across = s * w * length
                rise = abs(s) * w * length * fold - droop * t * t * length
                # Roll about the midrib, then lean the blade out of the sheet.
                side, up = across * cr - rise * sr, across * sr + rise * cr
                ahead = a * cl - up * sl
                row.append(((x + dx * ahead - dy * side) * N, (y + dy * ahead + dx * side - 0.35 * droop * t * t * length * cl) * N))
            rows.append(row)
        for i in range(n):
            t = (i + 0.5) / n
            for j in range(4):
                s = (j - 1.5) / 2
                # The two halves of the fold catch different light. It falls from the upper left.
                facing = 0.5 + 0.5 * sin(roll + (fold if s > 0 else -fold) * 1.6 + 0.35 * cos(angle + 0.7))
                light = value * (0.66 + 0.42 * facing) * (0.90 + 0.14 * t)
                light *= 1.05 - 0.13 * abs(s) * 2 + 0.05 * (i % 2)  # Faint side veins.
                shine = gloss * max(0, facing - 0.62) * 230
                pen.polygon(
                    [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]],
                    tuple(int(min(255, max(0, c * light + shine))) for c in tint) + (255,),
                )
        rib = [rows[i][2] for i in range(n)]
        pen.line(rib, tuple(int(min(255, c * value * 1.16 + 12)) for c in tint) + (255,), max(1, round(length * N * 0.014)))

    def twig(self, points, colour, width, depth):
        points = [(x * N, y * N) for x, y in points]
        self.leaves.append((depth, lambda pen: pen.line(points, (*colour, 255), max(1, round(width * N)), "curve")))

    def floret(self, x, y, size, colour, depth, petals=4):
        u = self.rng.uniform
        turn, value = u(0, pi), u(0.80, 1.14)
        squash = u(0.6, 1)

        def draw(pen):
            for k in range(petals):
                a = turn + 2 * pi * k / petals
                cx, cy = x + size * 0.62 * cos(a), y + size * 0.62 * sin(a) * squash
                r = size * 0.50
                light = value * (1.04 if sin(a) < 0 else 0.86)
                pen.ellipse(
                    [(cx - r) * N, (cy - r * squash) * N, (cx + r) * N, (cy + r * squash) * N],
                    tuple(int(min(255, c * light)) for c in colour) + (255,),
                )

        self.leaves.append((depth, draw))

    def render(self):
        self.leaves.sort(key=lambda item: item[0])
        depths = np.array([d for d, _ in self.leaves])
        edges = np.quantile(depths, np.linspace(0, 1, LAYERS + 1)[1:-1])
        layer_of = np.searchsorted(edges, depths, side="right")
        out = Image.new("RGBA", (N, N))
        for k in range(LAYERS):
            layer = Image.new("RGBA", (N, N))
            pen = ImageDraw.Draw(layer)
            for (_, draw), index in zip(self.leaves, layer_of):
                if index == k:
                    draw(pen)
            # What lies behind falls into the shade of this layer.
            mask = layer.getchannel("A").filter(ImageFilter.GaussianBlur(N / 85))
            shade = ImageChops.offset(mask, 0, N // 120).point(lambda v: 255 - int(v * 0.40))
            rgb = [ImageChops.multiply(c, shade) for c in out.split()[:3]]
            out = Image.merge("RGBA", (*rgb, out.getchannel("A")))
            out.paste(layer, (0, 0), layer)
        # Nothing touches the edge of the cell, or it would show as a straight cut.
        return out.resize((CELL, CELL), Image.Resampling.BOX)


def mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def rgb(code):
    return tuple(bytes.fromhex(code))


def inside(x, y, reach=0.455):
    return (x - 0.5) ** 2 + (y - 0.5) ** 2 < reach**2


def branchlet(sheet, x, y, angle, length, steps, visit, colour, width, depth=0.0, bend=0.16):
    """Walk along a curving twig. `visit` hangs leaves at each step."""
    u = sheet.rng.uniform
    points = [(x, y)]
    for k in range(steps):
        angle += u(-bend, bend)
        x, y = x + sin(angle) * length / steps, y - cos(angle) * length / steps
        points.append((x, y))
        visit(x, y, angle, (k + 1) / steps)
    sheet.twig(points, colour, width, depth)


def maple(seed):
    sheet = Sheet("maple" + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    tones = [rgb("a4b044"), rgb("b7bc4c"), rgb("8fa340"), rgb("c6c35a")]
    bark = rgb("5b4a38")

    def pair(x, y, angle, t):
        # Opposite leaves on long stalks. They hang from the shoot.
        for side in (-1, 1):
            if t > 0.99 and side > 0:
                a = angle + u(-0.3, 0.3)
            else:
                a = angle + side * u(0.65, 1.25)
            hang = 0.30 * sin(a)
            stalk = u(0.028, 0.05)
            px, py = x + sin(a) * stalk, y - cos(a) * stalk
            if not inside(px, py, 0.40):
                continue
            depth = u(-1, 1)
            sheet.twig([(x, y), (px, py)], rgb("8c7a44"), 0.0035, depth - 0.05)
            sheet.leaf(px, py, a + hang + u(-0.2, 0.2), u(0.10, 0.14), rng.choice(tones), depth, LOBE, PALM, 0.14, 0.2)

    def side_shoots(x, y, angle, t):
        if t < 0.98:
            for side in (-1, 1):
                if rng.random() < 0.86:
                    reach = (0.31 - 0.13 * t) * u(0.8, 1.1)
                    branchlet(sheet, x, y, angle + side * u(0.55, 0.95), reach, 3, pair, bark, 0.005, -0.4)
        pair(x, y, angle, t)

    branchlet(sheet, 0.5, 0.985, u(-0.1, 0.1), 0.70, 5, side_shoots, bark, 0.010, -0.6, 0.12)
    return sheet.render()


def sprig(name, seed, tones, size, profile=OVATE, steps=8, sub=6, reach=0.36, keep=1.0, wide=(0.45, 0.95), lobes=None,
          gloss=0.28, bark="51463c", tip=None):  # fmt: skip
    """A branchlet with leafy side shoots. `tip` adds flowers or fruit at a shoot's end."""
    sheet = Sheet(name + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    tones, bark = [rgb(t) for t in tones], rgb(bark)

    def leaves(x, y, angle, t):
        for side in (-1, 1):
            if inside(x, y, 0.42) and rng.random() < keep:
                sheet.leaf(x, y, angle + side * u(0.4, 1.1), u(*size), rng.choice(tones), u(-1, 1), profile, lobes, gloss)
        if tip and t > 0.99:
            tip(sheet, x, y, angle)

    def side_shoots(x, y, angle, t):
        for side in (-1, 1):
            if t < 0.98:
                branchlet(sheet, x, y, angle + side * u(*wide), (reach - 0.44 * reach * t) * u(0.8, 1.1), sub, leaves, bark, 0.004, -0.4)
        leaves(x, y, angle, t)

    branchlet(sheet, 0.5, 0.985, u(-0.1, 0.1), 0.74, steps, side_shoots, bark, 0.008, -0.6, 0.1)
    return sheet.render()


def cluster(colours, count, radius, size, petals=4, share=1.0, long=1.0):
    """Flowers or berries in a loose head, drawn out along the shoot by `long`."""
    colours = [rgb(c) for c in colours]

    def draw(sheet, x, y, angle):
        rng, u = sheet.rng, sheet.rng.uniform
        if rng.random() > share or not inside(x, y, 0.43):
            return
        for _ in range(count):
            a, d = u(0, 2 * pi), radius * u(0, 1) ** 0.5
            side, ahead = d * cos(a), d * sin(a) * long
            shade = 0.84 + 0.22 * u(0, 1)
            tone = tuple(c * shade for c in rng.choice(colours))
            px, py = x + side * cos(angle) + ahead * sin(angle), y + side * sin(angle) - ahead * cos(angle)
            sheet.floret(px, py, u(*size), tone, 1.2 + u(0, 0.3), petals)

    return draw


# Colours of the crowns: one leading hue to a tree. The persimmons by the pool are the
# golden trees of view 03, the crape myrtles its flowering one.
def ivory(seed):
    return sprig("ivory", seed, ["4f7a38", "5c8740", "456f34", "7d9c48"], (0.05, 0.075), gloss=0.3)


def camphor(seed):
    return sprig("camphor", seed, ["5f8a3a", "6b9642", "557e35", "8fae4c", "a3b655"], (0.075, 0.108), steps=7, sub=5, reach=0.36, gloss=0.36)


def bishop(seed):
    # Three leaflets to a leaf.
    three = [(-0.95, 0.88), (0.95, 0.88), (0, 1)]
    return sprig("bishop", seed, ["4b7834", "57863b", "426b2f", "6f9444", "7f8c42"], (0.085, 0.115), steps=5, sub=3, reach=0.32, keep=0.8, lobes=three, gloss=0.34)


def zelkova(seed):
    return sprig("zelkova", seed, ["8aa445", "9ab04c", "7c983f", "aab650", "b9a848"], (0.065, 0.095), steps=7, sub=6, reach=0.40, wide=(0.6, 1.1), gloss=0.12)


def ilex(seed):
    berries = cluster(["a82a1e", "bb3524", "8f2119"], 9, 0.030, (0.0085, 0.011), petals=1, share=0.5)
    return sprig("ilex", seed, ["3f6b34", "4a773b", "38602f", "5d8644"], (0.065, 0.09), ELLIPTIC, steps=7, sub=5, gloss=0.42, tip=berries)


def ash(seed):
    # The leaflets stand in pairs along thin stalks. Cream panicles on some shoots.
    panicle = cluster(["d8d3a4", "c9c890", "e2dcb8"], 26, 0.040, (0.006, 0.009), share=0.35, long=1.5)
    return sprig("ash", seed, ["7c9c46", "8aa84e", "6f9040"], (0.055, 0.08), ELLIPTIC, steps=5, sub=7, reach=0.38, wide=(0.6, 1.15), gloss=0.2, bark="7c7a4a", tip=panicle)


def persimmon(seed):
    return sprig("persimmon", seed, ["b9792f", "c78a38", "a9692b", "d29c48", "93813a"], (0.06, 0.088), SPOON, steps=7, sub=5, reach=0.34, keep=0.92, gloss=0.16, bark="4a3d33")


def crape(seed):
    panicle = cluster(["dc9cc6", "e8b4d6", "d088b8", "f0cbe4"], 62, 0.058, (0.012, 0.017), petals=5, share=0.58, long=1.5)
    return sprig("crape", seed, ["6f9a42", "7fa84c", "638b3b"], (0.055, 0.082), SPOON, steps=6, sub=5, reach=0.34, gloss=0.2, bark="6b4f3f", tip=panicle)


def shoots(sheet, count, make, reach=0.36, fan=0.95):
    """Shoot tips over the whole cell. They lean outwards and upwards."""
    u = sheet.rng.uniform
    for k in range(count):
        # A sunflower spiral spaces them evenly.
        r = reach * ((k + 0.5) / count) ** 0.5
        a = 2.39996 * k + u(-0.35, 0.35)
        x, y = 0.5 + r * cos(a), 0.52 + r * sin(a)
        make(x, y, (x - 0.5) / reach * fan + u(-0.35, 0.35), u(-1, 1) + 0.5 * (0.5 - y))


def yew(seed):
    """羅漢松: whorls of dark straps, with a paler tuft of new leaves on some tips."""
    sheet = Sheet("yew" + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    old = [rgb("2f5226"), rgb("38602b"), rgb("29491f"), rgb("426a30")]
    new = [rgb("5f8038"), rgb("728f3f")]

    def whorl(x, y, angle, depth):
        fresh = rng.random() < 0.20
        for k in range(15):
            t = k / 14
            a = angle + (2.45 - 1.75 * t) * (1 if k % 2 else -1) * u(0.55, 1.05)
            length = u(0.115, 0.155) * (1 - 0.35 * t)
            tone = rng.choice(new if fresh and t > 0.55 else old)
            foot = 0.055 * (1 - t)
            sheet.leaf(x - sin(angle) * foot, y + cos(angle) * foot, a, length, tone, depth + 0.35 * t, STRAP, gloss=0.42)

    shoots(sheet, 30, whorl, 0.345)
    return sheet.render()


def syzygium(seed):
    """長紅木: glossy pairs, green below and red to coral on the new tips."""
    sheet = Sheet("syzygium" + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    green = [rgb("42622c"), rgb("4d6f33"), rgb("5f7c38")]
    red = [rgb("a63d24"), rgb("bb4a2b"), rgb("c9653a"), rgb("8f3524")]

    def tip(x, y, angle, depth):
        flush = u(0.25, 1.0)
        for k in range(12):
            t = k / 11
            a = angle + (1.75 - 1.35 * t) * (1 if k % 2 else -1) * u(0.7, 1.05)
            tone = mix(rng.choice(green), rng.choice(red), min(1, max(0, (t - 0.30) * 2.4)) * flush)
            foot = 0.075 * (1 - t)
            sheet.leaf(x - sin(angle) * foot, y + cos(angle) * foot, a, u(0.085, 0.12) * (1 - 0.3 * t), tone, depth + 0.4 * t, ELLIPTIC, gloss=0.4)

    shoots(sheet, 30, tip, 0.36)
    return sheet.render()


def ixora(seed, name, petals, share):
    """仙丹: round heads of small four-petalled flowers over plain leaves."""
    sheet = Sheet(name + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    green = [rgb("44672f"), rgb("517636"), rgb("608440")]

    def tip(x, y, angle, depth):
        for k in range(9):
            t = k / 8
            a = angle + (1.9 - 1.3 * t) * (1 if k % 2 else -1) * u(0.7, 1.05)
            sheet.leaf(x, y + 0.03 * (1 - t), a, u(0.08, 0.115), rng.choice(green), depth + 0.2 * t, ELLIPTIC, gloss=0.3)
        if rng.random() < share:
            hx, hy, r = x + sin(angle) * 0.03, y - cos(angle) * 0.03, u(0.034, 0.05)
            for _ in range(34):
                a, d = u(0, 2 * pi), r * u(0, 1) ** 0.5
                shade = 0.80 + 0.28 * (0.5 - 0.5 * sin(a) * d / r)
                tone = tuple(c * shade for c in rng.choice(petals))
                sheet.floret(hx + d * cos(a), hy + d * sin(a) * 0.8, u(0.009, 0.0125), tone, depth + 0.5 + 0.2 * (1 - d / r))

    shoots(sheet, 34, tip, 0.365)
    return sheet.render()


def carmona(seed):
    """福建茶: close small spoon-shaped leaves, lime on the clipped surface."""
    sheet = Sheet("carmona" + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    old = [rgb("5f7f2c"), rgb("6d8c30"), rgb("547427")]
    new = [rgb("93a13f"), rgb("a3ad49"), rgb("83973b")]

    def tip(x, y, angle, depth):
        for k in range(11):
            t = k / 10
            a = angle + (2.0 - 1.5 * t) * (1 if k % 2 else -1) * u(0.6, 1.05)
            tone = mix(rng.choice(old), rng.choice(new), min(1, 0.15 + t))
            foot = 0.06 * (1 - t)
            sheet.leaf(x - sin(angle) * foot, y + cos(angle) * foot, a, u(0.045, 0.066), tone, depth + 0.35 * t, SPOON, gloss=0.3)

    shoots(sheet, 62, tip, 0.385)
    return sheet.render()


def schefflera(seed):
    """鵝掌藤: hands of glossy leaflets, some of them splashed with yellow as in view 03."""
    sheet = Sheet("schefflera" + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    green, gold = [rgb("4b7434"), rgb("58823b"), rgb("668f42")], [rgb("bfa544"), rgb("cdb552"), rgb("a99a3e")]

    def hand(x, y, angle, depth):
        bright = rng.random() < 0.55
        for k in range(8):
            a = angle + (k - 3.5) * 0.62 + u(-0.1, 0.1)
            tone = mix(rng.choice(green), rng.choice(gold), u(0.45, 1) if bright else u(0, 0.25))
            sheet.leaf(x, y, a, u(0.08, 0.105), tone, depth + 0.1 * cos(a), SPOON, gloss=0.4)

    shoots(sheet, 34, hand, 0.365)
    return sheet.render()


def duranta(seed):
    """金露花: fine golden-green leaves with a few small violet racemes."""
    sheet = Sheet("duranta" + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    tones = [rgb("a0a83c"), rgb("b1b346"), rgb("8d9c38"), rgb("c2bd55")]
    raceme = cluster(["8d7fbb", "a294c9", "7a6cab"], 15, 0.022, (0.006, 0.009), share=0.20, long=1.9)

    def tip(x, y, angle, depth):
        for k in range(12):
            t = k / 11
            a = angle + (1.9 - 1.5 * t) * (1 if k % 2 else -1) * u(0.65, 1.05)
            foot = 0.075 * (1 - t)
            sheet.leaf(x - sin(angle) * foot, y + cos(angle) * foot, a, u(0.05, 0.072), rng.choice(tones), depth + 0.35 * t, OVATE, gloss=0.18)
        raceme(sheet, x, y, angle)

    shoots(sheet, 52, tip, 0.38)
    return sheet.render()


def aglaia(seed):
    """樹蘭: small blunt glossy leaflets, bright at the tips."""
    sheet = Sheet("aglaia" + str(seed))
    rng, u = sheet.rng, sheet.rng.uniform
    old, new = [rgb("47702f"), rgb("527d36"), rgb("3e652b")], [rgb("7d9d44"), rgb("8dab4c")]

    def tip(x, y, angle, depth):
        fresh = u(0, 0.9)
        for k in range(13):
            t = k / 12
            a = angle + (2.1 - 1.7 * t) * (1 if k % 2 else -1) * u(0.65, 1.05)
            foot = 0.08 * (1 - t)
            tone = mix(rng.choice(old), rng.choice(new), fresh * t)
            sheet.leaf(x - sin(angle) * foot, y + cos(angle) * foot, a, u(0.06, 0.085), tone, depth + 0.35 * t, SPOON, gloss=0.42)

    shoots(sheet, 42, tip, 0.375)
    return sheet.render()


PINK = [rgb("c9839a"), rgb("d59bab"), rgb("b96c88"), rgb("dcaeb8")]
ORANGE = [rgb("c4552c"), rgb("d1683a"), rgb("b04524")]
# Drawing and size of the map. Plants beside the main walks get the finer ones: all of
# them together take some 45 MB on the graphics card.
kinds = {
    "maple": (maple, 1024),
    "yew": (yew, 1024),
    "carmona": (carmona, 768),
    "syzygium": (syzygium, 768),
    "ixora pink": (lambda k: ixora(k, "ixora pink", PINK, 0.82), 768),
    "ixora orange": (lambda k: ixora(k, "ixora orange", ORANGE, 0.62), 768),
    "zelkova": (zelkova, 768),
    "persimmon": (persimmon, 768),
    "crape": (crape, 768),
    "ivory": (ivory, 512),
    "camphor": (camphor, 512),
    "bishop": (bishop, 512),
    "ilex": (ilex, 512),
    "ash": (ash, 512),
    "schefflera": (schefflera, 512),
    "duranta": (duranta, 512),
    "aglaia": (aglaia, 512),
}


def bleed(image):
    """Carry the leaf colours out into the gaps. Smaller mips then have no dark rims."""
    a = np.asarray(image, float)
    alpha = a[..., 3:] / 255
    levels = [np.dstack([a[..., :3] * alpha, alpha])]
    while len(levels[-1]) > 1:
        q = levels[-1]
        levels.append((q[::2, ::2] + q[1::2, ::2] + q[::2, 1::2] + q[1::2, 1::2]) / 4)
    fill = levels[-1][..., :3] / levels[-1][..., 3:]
    for q in levels[-2::-1]:
        fill = fill.repeat(2, 0).repeat(2, 1)
        fill = np.where(q[..., 3:] > 0.02, q[..., :3] / np.maximum(q[..., 3:], 1e-6), fill)
    return Image.fromarray(np.dstack([fill, a[..., 3]]).clip(0, 255).astype("uint8"))


def atlas(kind):
    """Register the map of this species under its own name. Drawing one takes seconds,
    so it is kept in the temporary folder until this file changes."""
    version = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
    kept = Path(tempfile.gettempdir()) / f"xuesen-sprigs-{version}" / f"{kind}.png"
    if not kept.exists():
        sheet = Image.new("RGBA", (2 * CELL, 2 * CELL))
        for k in range(4):
            sheet.paste(kinds[kind][0](k), (k % 2 * CELL, k // 2 * CELL))
        kept.parent.mkdir(exist_ok=True)
        part = kept.with_suffix(f".{os.getpid()}")
        bleed(sheet).save(part, "PNG", compress_level=1)
        part.rename(kept)
    size = kinds[kind][1]
    # Band by band: Pillow would clear the colour of the transparent parts.
    bands = [b.resize((size, size), Image.Resampling.LANCZOS) for b in Image.open(kept).convert("RGBA").split()]
    sheet = Image.merge("RGBA", bands)
    sheet.info["webp"] = 84
    texture(kind, sheet)
    return kind
