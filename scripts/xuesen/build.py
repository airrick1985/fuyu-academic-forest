"""富宇學森. Run python scripts/xuesen/build.py from the project root."""

import itertools
import random
from pathlib import Path

import barrier
import creek_garden
import gates
import grade
import numpy as np
from drains import channels, drains, hole, trench
from entrance import entrance
from fence import fence, footprint as fence_base
from frontage import gate, low, service, surface, wing
from landscape import beds, plant
from mesh import contact_shadows, face, faces, finishes, mat, prism, save, texture
from paving import entry, footprint, landing as doorstep, level, pave, pave_entry
from PIL import Image
from pond import LIFT, basin, courtyard, rim, slope, terrace
from shapely import LineString, Polygon, box, union_all
from shapely.ops import substring
from surroundings import build_site, creek, driveway

finishes()
rand = random.Random(320)
glaze = random.Random(601)
warm = [1, 0.49, 0.20]
wall = mat("Graphite tile", "44474f", tex="brick")
edge = mat("Fluted spandrel", "44474f", tex="brick")
grey = mat("Graphite flute", "44474f", tex="flute")
white = mat("Ivory ceramic", "dbd9d7", tex="flute")
stone = mat("Honed stone", "fffdfa", tex="stone")
marble = mat("Lobby marble", "c6c6c5", tex="marble")
roof = mat("Roof pavers", "cbc9c2", tex="paver")
blocks = mat("Roof blocks", "d2cfc6", 0.88, tex="blocks")
flags = mat("Stone pavers", "e8e2d6", 0.83, tex="flags")
dark = mat("Reveals", "29292c")
black = mat("Aluminium", "353536", 0.45, 0.19)
copper = mat("Champagne bronze", "a3855f", 0.72, 0.05, tex="flute")
slat = mat("Bronze blades", "6f4523", 0.39, 0.32, tex="satin")
wash = mat("Crown uplight", "6f4523", 0.48, 0.16, glow=([1, 0.44, 0.15], 0.013, "uplight"))
light = mat("Recessed lamps", "fff0db", glow=(warm, 0.65, None))
glass = mat("Insulated glass", "768ba7", 0.13, 0.08, tex="pane")
lit = mat("Interior glass", "7589a2", 0.14, 0.08, tex="pane", glow=([0.72, 0.38, 0.18], 0, "pane"))
lobby = mat("Lobby glazing", "7b8f99", 0.09, 0.05, tex="pane", glow=([0.45, 0.22, 0.075], 0, "pane"))
rail = mat("Smoked balustrade", "bfd2f3", 0.11, 0.08, tex="rail", two_sided=True)
soffit = mat("Soffit splash", "3c3f46", glow=(warm, 0.018, "wash"))
joint = mat("Shadow joint", "514748")
# Heights and reference point agree with the site's map registration.
levels = [4.2, 7.4, 10.6, 13.8, 17, 20.2, 23.4, 26.6, 29.8, 33, 36.3, 39.6, 42.9, 46.2]
R = levels[-1]


# B601 門窗詳圖 (2026-04-08). Lights are (left, right, bottom, top) in metres from
# the lower-left corner of the frame, as drawn on the sheet: seen from outside.
def lights(columns):
    cells, x = [], 0
    for width, rows in columns:
        y = 0
        for height in rows:
            cells.append((x, x + width, y, y + height))
            y += height
        x += width
    return cells


def sliding(width, height, left=None, fixed=0):
    # Two sashes over an optional undivided fixed light.
    left = left or width / 2
    lower = [(0, width, 0, fixed)] if fixed else []
    return lower + [(0, left, fixed, height), (left, width, fixed, height)]


def smoke(width, height, fixed):
    # W9-W11 and W28: two casement pairs, each over its own fixed light.
    half = width / 2
    return [
        cell
        for x in (0, half)
        for cell in [(x, x + half, 0, fixed), (x, x + half / 2, fixed, height), (x + half / 2, x + half, fixed, height)]
    ]


def schedule(width, tag="W1"):
    """Sill height and lights. W1-W4, W7, W18 and W19 differ only in width."""
    if tag in ("DW3", "DW4"):
        return 0.10, sliding(width, 2.30, 0.90 if tag == "DW4" else None)
    if tag == "W32":
        return 0.85, sliding(width, 1.55, width * 90 / 220, 0.45)
    if tag == "W5":
        return 1.25, sliding(width, 1.15)
    if tag == "W6":
        return 1.50, sliding(width, 0.90)
    if tag == "W8":
        return 1.50, [(0, width, 0, 0.90)]
    return 0.85, sliding(width, 1.55, fixed=0.45)


def storefront(bays, awnings):
    # Fixed lights and 140 cm casements below a row of 80 cm awning lights.
    cells, x = [], 0
    for width, rows in bays:
        cells += [(x, x + width, low, high) for low, high in itertools.pairwise([0, *rows, 2.60])]
        x += width
    edges = itertools.accumulate(awnings, initial=0)
    return cells + [(left, right, 2.60, 3.40) for left, right in itertools.pairwise(edges)]


# DW6: door leaf, casement bay, four fixed lights and a second casement bay.
dw6 = [(1.20, []), (1.05, [1.20]), *[(1.05, [])] * 4, (1.05, [1.20])]
ground = {
    "W22": lights([(0.90, [1.20, 1.40, 0.70])]),
    "W25": lights([(0.80, [1.20, 1.40, 0.80])]),
    "W30": lights([(0.90, [0.55, 1.95, 1.10])]),
    "W24": storefront([(1.00, []), (0.90, [1.20])], [1.00, 0.90]),
    "W26": storefront([(2.00, []), (1.00, [1.20])], [1.00] * 3),
    "W27": storefront([(1.00, [1.20]), (2.00, []), (1.00, [1.20])], [1.00] * 4),
    "DW6": storefront(dw6, [width for width, _ in dw6]),
}


class Side:
    """Coordinates along each elevation follow the increasing CAD plan axis."""

    def __init__(self, axis, sign):
        self.axis, self.sign = axis, sign
        self.reverse = (axis == 1) == (sign == 1)

    def xyz(self, u, d, z):
        return (u, self.sign * d, z) if self.axis else (self.sign * d, u, z)

    def panel(self, m, a, b, d, z, h, shade=1):
        if self.reverse:
            a, b = b, a
        face(m, [self.xyz(a, d, z), self.xyz(b, d, z), self.xyz(b, d, h), self.xyz(a, d, h)], shade)

    def block(self, m, a, b, d, e, z, h, shade=1):
        assert b > a and e > d and h > z, (m, a, b, d, e, z, h)
        if self.reverse:
            a, b = b, a
        p, q, r, s = [self.xyz(u, v, z) for u, v in [(a, e), (b, e), (b, d), (a, d)]]
        A, B, C, D = [(x, y, h) for x, y, _ in (p, q, r, s)]
        face(m, [p, q, B, A], shade)
        face(m, [r, s, D, C], shade * 0.82)
        face(m, [s, p, A, D], shade * (0.32 if m in (slat, wash) else 0.73))
        face(m, [q, r, C, B], shade * (0.42 if m in (slat, wash) else 0.76))
        face(m, [A, B, C, D], shade * 0.91)
        face(m, [s, r, q, p], shade * 0.45)

    def screen(self, a, b, d, z, h, n=None, material=slat, width=0.037):
        n = n or round((b - a) / 0.13)
        for u in np.linspace(a + width / 2, b - width / 2, n):
            self.block(
                material,
                u - width / 2,
                u + width / 2,
                d - (0.118 if material in (slat, wash) else 0.155),
                d,
                z,
                h,
                rand.uniform(0.82, 1),
            )

    def glazing(self, a, b, d, z, cells, shade=1):
        # Applied frame with a projecting sill. The dark backing shows between
        # the panes as mullions and transoms, jambs have a full return.
        k, width = 0.052, max(c[1] for c in cells)
        scale, h = (b - a) / width, z + max(c[3] for c in cells)
        self.panel(black, a, b, d + 0.011, z, h)
        pane = lit if glaze.random() < 0.24 else glass
        for left, right, low, high in cells:
            left = left * scale + (k if left < 0.01 else 0.021)
            right = right * scale - (k if right > width - 0.01 else 0.021)
            u, v = (b - right, b - left) if self.reverse else (a + left, a + right)
            self.panel(
                pane,
                u,
                v,
                d + 0.027,
                z + low + (k if low < 0.01 else 0.021),
                z + high - (k if z + high > h - 0.01 else 0.021),
                shade * glaze.uniform(0.72, 1),
            )
        self.block(black, a - 0.02, b + 0.02, d - 0.03, d + 0.105, z - 0.04, z + 0.036)
        self.block(black, a, b, d - 0.02, d + 0.085, h - 0.038, h)
        for u in (a, b - 0.043):
            self.block(black, u, u + 0.043, d - 0.025, d + 0.081, z, h)

    def row(self, a, b, d, windows, start=0, end=13, shading=1, head=0.36):
        # head: shade at the top of each storey, under the edge beam.
        for i in range(start, end):
            z, h = levels[i : i + 2]
            self.panel(wall, a, b, d, z, h, (0.83 * shading,) * 2 + (head * shading,) * 2)
            for u, v, *tag in windows:
                sill, cells = schedule(v - u, *tag)
                self.glazing(u, v, d, z + sill, cells, shading)

    def beam(self, a, b, d, e, depth=0.80, wide=0, start=1, shading=1):
        # 結構平面 3F-R1F, 5/21 plan 梁線 and the elevations: the beam in front of
        # the wall hangs down from the slab, its top level with the floor on every
        # side. The window heads are right below it. d is the wall face, e the
        # outer face, which steps out by wide on 14F and R1F.
        for z in levels[start:]:
            self.block(edge, a, b, d - 0.03, e + (wide if z >= levels[-2] else 0), z - depth, z, shading)

    def bars(self, a, b, d, z, h):
        # 5/21 plan 格柵: 3 x 6 cm uprights at 13 cm centres, d is their back.
        for u in np.linspace(a + 0.015, b - 0.015, round((b - a - 0.03) / 0.13) + 1):
            self.block(black, u - 0.015, u + 0.015, d, d + 0.06, z, h)

    def door(self, a, b, d, z):
        # D3 90 x 220 三合一鋁門, sill 10 cm: louvred leaf, applied frame, mid rail.
        self.panel(dark, a, b, d + 0.02, z + 0.10, z + 2.30, 0.8)
        self.block(black, a, b, d - 0.02, d + 0.06, z + 2.25, z + 2.30)
        for u in (a, b - 0.05):
            self.block(black, u, u + 0.05, d - 0.02, d + 0.06, z + 0.10, z + 2.25)
        self.block(black, a + 0.05, b - 0.05, d + 0.01, d + 0.045, z + 1.08, z + 1.15)

    def pier(self, a, b, d, e, top=50.7, base=4.2):
        self.block(white, a, b, d, e, base, top)

    def joints(self, a, b, d, odd, even, base=0, top=48.8):
        # B301-B304 and 01L.jpg: only the corner piers have joints. A level one
        # every two storeys, 1 cm below the window heads, and between them one
        # or two upright ones that change places from run to run.
        cuts = [base, *(z for z in (6.59, 12.99, 19.39, 25.79, 32.19, 38.79, 45.39) if base < z < top), top]
        for z in cuts[1:-1]:
            self.panel(joint, a, b, d + 0.006, z - 0.012, z + 0.012)
        for i, (z, h) in enumerate(itertools.pairwise(cuts)):
            for u in odd if i % 2 else even:
                self.panel(joint, u - 0.012, u + 0.012, d + 0.006, z, h)

    def balustrade(self, a, b, e, z, shades, kerb=0.10):
        # 3/20 elevations, 5/21 plan FACE: framed glass panels 6.5-10.5 cm in
        # front of the edge beam, from 59 cm below the floor (on 2F from the
        # floor) to 1.25 m, over a 15 cm grey metal band at -0.80 m. Behind
        # them the beam is tile up to the kerb.
        # 2F has the podium's dark band below instead of the metal band. The
        # roof beam is smooth grey metal and ends at R1F: the crown's uprights
        # stand on it, and the parapet is back on the wall line (R1F plan).
        if z == R:
            self.block(black, a, b, e - 0.15, e, R - 0.80, R)
            return
        first = z == levels[0]
        if first:
            self.block(dark, a, b, e - 0.15, e, z - 0.83, z)
        else:
            self.block(black, a, b, e - 0.15, e + 0.105, z - 0.80, z - 0.65)
        if kerb > 0 or not first:
            self.block(wall, a, b, e - 0.15, e, z if first else z - 0.65, z + kerb, 0.7)
        # 3 cm frames, 10 cm where two panels meet.
        low, high, n = z if first else z - 0.59, z + 1.25, len(shades)
        k = (b - a) / n
        for h in (low, high - 0.03):
            self.block(black, a, b, e + 0.065, e + 0.105, h, h + 0.03)
        for j in range(n + 1):
            u = a + j * k
            self.block(black, max(a, u - 0.05), min(b, u + 0.05), e + 0.065, e + 0.105, low + 0.03, high - 0.03)
        for j, shade in enumerate(shades):
            self.panel(rail, a + j * k + 0.05, a + j * k + k - 0.05, e + 0.085, low + 0.03, high - 0.03, shade)

    def balcony(self, a, b, d, e, start=0, split=True):
        # Living room balconies (split): DW1/DW2 either side of a 1.0 m column,
        # 15 cm side parapets back to the wall and two recessed downlights in a
        # dropped ceiling. The entrance balcony has its own perforated slab and
        # beam, with its downlights in the soffit of the beam.
        mid = (a + b) / 2
        for i in range(start, 14):
            z = levels[i]
            n = 6 if split else 4
            shades = [rand.uniform(0.77, 1) * (1 - 0.24 * i / 12) for _ in range(n if z < R else 0)]
            self.balustrade(a, b, e, z, shades, 0.10 if split else 0.05)
            if split and z < R:
                for u, v in [(a - 0.15, a), (b, b + 0.15)]:
                    self.block(wall, u, v, d, e - 0.42, z, z + 1.15, 0.7)
                    self.block(edge, u, v, d, e - 0.42, z + 1.15, z + 1.25, 0.8)
            if z == R:
                if split:  # Roof over the 14F balcony, behind its beam
                    self.block(blocks, a - 0.15, b + 0.15, d + 0.02, e - 0.15, R - 0.2, R + 0.032)
                continue
            h = levels[i + 1]
            if split:
                self.block(black, a - 0.15, b + 0.15, d - 0.05, e - 0.15, z - 0.2, z + 0.05)
                # 6/08 day and 6/10 night renderings: a dark ceiling at the bottom
                # of the beam, level with the door heads (10 cm above them in
                # 3.3 m storeys). Each unit's downlight is 35 cm in from the bay's
                # left end seen from outside, a quarter of the depth in from the beam.
                self.block(dark, a - 0.15, b + 0.15, d - 0.05, e - 0.15, h - 0.80, h - 0.20)
                if i == start > 0:
                    # 3F 結構平面: the same 80 cm beams under the lowest balcony.
                    self.block(dark, a - 0.15, b + 0.15, d - 0.05, e - 0.15, z - 0.80, z - 0.20)
                # 5/21 plan: 1.0 x 1.0 m column, its face in line with the beam.
                self.block(wall, mid - 0.5, mid + 0.5, d - 0.035, e, z + 0.05, h - 0.80, 0.68)
                for u, v, inner in [(a, mid - 0.5, True), (mid + 0.5, b, False)]:
                    self.glazing(u, v, d, z + 0.10, self.paired(v - u, inner), 0.7)
                for u in (mid - 0.85, b - 0.35):
                    self.block(light, u - 0.066, u + 0.066, e - 0.396, e - 0.264, h - 0.82, h - 0.80)
                continue
            for u in (a + 0.66, b - 0.66):  # In the soffit of the 80 cm edge beam
                self.block(light, u - 0.066, u + 0.066, e - 0.52, e - 0.39, h - 0.822, h - 0.794)
        # Full-height grey metal strips beside the glass, from 2F (elevations).
        # The entrance balcony has the white uprights there.
        for u in [a - 0.105, b + 0.105] if split else []:
            self.block(black, u - 0.1, u + 0.1, e - 0.42, e + 0.104, 4.2, 53.7)

    def paired(self, width, inner_high):
        # DW1/DW2 and W20/W21 mirror about the party wall, 90 cm sash inside.
        narrow = width * 90 / 220
        return sliding(width, 2.30, narrow if inner_high == self.reverse else width - narrow)

    def crown(self, a, b, d, ends):
        # 5/21 R1F plan 包版 and B301-B304, between the metal strips a and b: four
        # 20 x 30 cm grey uprights and five 10 x 15 cm bronze ones in the gaps
        # stand in front of a 30 x 50 cm beam. Nothing else crosses the opening.
        gap = (b - a - 4 * 0.20) / 5
        self.block(black, *ends, d - 0.30, d, 53.2, 53.7)
        for i in range(5):
            u = a + i * (gap + 0.20)
            self.block(wash, u + gap / 2 - 0.05, u + gap / 2 + 0.05, d, d + 0.15, R, 53.7)
            if i < 4:
                self.block(black, u + gap, u + gap + 0.20, d, d + 0.30, R, 53.7)

    def flank(self, a, b, d, base=4.2, top=53.7, link=0.10):
        self.screen(a, b, d, base, 46.2)
        self.screen(a, b, d, 46.2, top, material=wash)
        # B301-B304 and 01L.jpg: the blades run past every floor without a rail.
        # Only the top has a 50 cm link behind them.
        self.block(slat, a, b, d - 0.118 - link, d - 0.118, top - 0.50, top, 0.6)

    def roof_screen(self, a, b, d, first, count):
        # R1F and R2F plans: 3 x 6 cm blades at 13 cm centres between a bronze
        # and an ivory pier, up to 50.70, with a 30 x 50 cm link behind their top.
        for i in range(count):
            u = first + 0.13 * i
            self.block(wash, u, u + 0.03, d - 0.06, d, R, 50.7)
        self.block(slat, a, b, d - 0.36, d - 0.06, 50.2, 50.7, 0.6)


E, N, W, S = Side(0, 1), Side(1, 1), Side(0, -1), Side(1, -1)
B = N.block


def parapet(x0, x1, y0, y1, z, top):
    # 陽台-女兒牆: 15 cm, façade tile below a 10 cm band (B301–B304).
    B(wall, x0, x1, y0, y1, z, z + top - 0.10, 0.7)
    B(edge, x0, x1, y0, y1, z + top - 0.10, z + top, 0.8)


def railing(x0, x1, y0, y1, z, top):
    # 陽台-欄杆: aluminium rails with 2 cm bars at 11 cm, faced both ways.
    along = x1 - x0 > y1 - y0
    lo, hi = (x0, x1) if along else (y0, y1)
    c = (y0 + y1 if along else x0 + x1) / 2
    for low, high, half in [(z + 0.05, z + 0.09, 0.015), (z + top - 0.05, z + top, 0.025)]:
        B(black, *((lo, hi, c - half, c + half) if along else (c - half, c + half, lo, hi)), low, high)
    for u in np.linspace(lo, hi, round((hi - lo) / 0.11) + 1)[1:-1]:
        for side in (S, N) if along else (W, E):
            side.panel(black, u - 0.01, u + 0.01, side.sign * c + 0.01, z + 0.09, z + top - 0.05)
# 5/21 standard floor. The deep notches by the service balconies remain open.
outline = Polygon(
    [
        (-14.44, -13.43),
        (-7.95, -13.43),
        (-7.95, -11.86),
        (-3.2, -11.86),
        (-3.2, -10.58),
        (-0.8525, -10.58),
        (-0.8525, -12.49),
        (14.03, -12.49),
        (14.03, -6.62),
        (11.35, -6.62),
        (11.35, -1.80),
        (13.27, -1.80),
        (13.27, 4.42),
        (12.05, 4.42),
        (12.05, 6.83),
        (14.38, 6.83),
        (14.38, 13.32),
        (-3.45, 13.32),
        (-3.45, 6.83),
        (-1.35, 6.83),
        (-1.35, 4.39),
        (-1.35, 2.2),
        (-2.83, 2.2),
        (-2.83, -2.59),
        (-5.44, -2.59),
        (-5.44, 2.1),
        (-7.95, 2.1),
        (-7.95, 4.42),
        (-14.44, 4.42),
    ]
)
# Core backing inside the façade plane prevents light leaks in the re-entrant corners.
# A3's balcony is recessed behind the middle shaft. Keep its floor and roof.
backing = outline.difference(box(11.3625, -1.8, 13.3, 1.50))
# 5/21 plan: the service balconies are open between the slabs, up to the faces
# of the walls around them, which are built with their doors further down.
# A1's and A2's are part of the 2F lobby void, and start as 3F terraces.
balconies = {
    "A6": box(-0.0025, -13.5, 2.5375, -10.575) | box(-0.8525, -13.5, -0.0025, -10.925),
    "A7": box(-7.7875, -11.9, -5.5375, -9.25) | box(-7.7875, -9.25, -6.2375, -8.95),
    "A8": box(-7.7875, 0.25, -5.5375, 2.2) | box(-7.7875, -0.05, -6.2375, 0.25),
    "A5": box(9.3625, -6.575, 11.4, -4.325) | box(9.1625, -5.875, 9.3625, -4.325),
    "A1": box(-1.4, 4.425, 0.6125, 6.675) | box(0.6125, 5.125, 1.0125, 6.675),
    "A2": box(10.3125, 4.425, 12.1, 6.675) | box(9.9125, 5.125, 10.3125, 6.675),
}
lobby_void = backing.intersection(balconies["A1"] | balconies["A2"])
prism(wall, backing.difference(union_all(list(balconies.values()))).buffer(-0.045, join_style=2), 4.2, R, 0.58)
prism(wall, lobby_void.buffer(-0.045, join_style=2), 4.2, levels[1] - 0.17, 0.58)
# 16 mm below the finished level: the beams, ledges and columns along the edge end at it.
for z in levels:
    prism(dark, outline, z - 0.17, z - 0.016, 0.78)

# SE entrance elevation. The two white/charcoal uprights in the centre span
# the full height in front of the setback. The terrace steps behind the screen.
E.block(wall, -12.49, -9.61, 13.93, 15.18, 4.2, R, 0.68)
E.row(-12.54, -9.6, 15.21, [(-11, -10.2)], head=0.83)  # W7, flush with beam G9
E.row(-9.6, -7.24, 14.06, [(-9.2, -8)])
E.block(wall, -9.61, -9.2, 13.98, 15.21, 4.2, 6.90)  # Below the bronze column
E.row(8, 12.57, 14.39, [], 0, 1)
# The lobby wall has no window on 2F. Its draws keep the lit windows in place.
glaze.random(), [glaze.uniform(0.72, 1) for _ in range(3)]
E.row(8, 12.57, 14.39, [(9.5, 10.5)], 1)
E.row(6.67, 7.45, 14.39, [])
E.beam(8, 12.57, 14.39, 14.8375, wide=0.10, start=2)
# G9 runs clear of the wall between the two columns, with a slab behind it.
for z in levels[2:]:
    E.block(edge, -9.6, -7.24, 14.6375 - (0.10 if z >= levels[-2] else 0), 15.2375, z - 0.80, z)
    E.block(black, -9.6, -7.24, 14.03, 14.6375, z - 0.20, z)
# 3/20 SE elevation: on 2F and 3F the bays have a dark metal ledge with upright
# bars, up to the window sills. On 2F it is as deep as the beam, starting at the
# edge of the podium's dark band. On 3F it is 30 cm, and carries the bronze column.
for a, b, c, d, back, beam, bar, front in [
    (-11, -9.65, -9.20, -7.88, 14.03, 15.235, 15.2375, 15.3875),
    (8.13, 9.05, 9.50, 11.78, 14.36, 14.8375, 15.0375, 15.2375),
]:
    E.block(black, a, d, 13.98, front, 3.394, 4.212)
    E.block(black, a, d, back, front, 6.60, 6.90)
    E.block(black, a, d, back, beam, 6.90, 7.40)
    E.bars(a, d, bar, 4.20, 5.01)
    E.bars(a, b, bar, 6.90, 8.21)
    E.bars(c, d, bar, 6.90, 8.21)
E.row(-4.175, -1.8, 11.3625, [(-3.725, -2.225)], 1, 13, 0.68)
E.row(1.5, 4.275, 13.28, [(2.525, 4.025)], 1, 13, 0.74)
E.balcony(-1.475, 1.775, 13.32, 14.92, 2, False)  # A3: four panels, 3/20 SE elevation


# 5/21 挑空 and 梁線, in plan metres. The 3F terrace closes the shafts below
# 4F. On 14F and R1F the outer beam steps out 10 cm (結構平面 14F, R1F) and
# at R1F the middle opening shortens.
def entrance_slab(front, roof_level=False):
    slab = box(11.35, -4.175, front + 0.60, 4.275).difference(outline)
    # A3's glazed beam (E.balcony) takes the front 15 cm.
    slab = slab.difference(box(14.77, -1.475, 15, 1.775))
    # Short returns at the two outer columns.
    left = box(11.5125, -4.175, front, -1.8)
    if front > 14.2375:
        left = left.difference(box(14.2375, -4.175, front, -3.725))
    right = box(13.3875, 1.90, front, 4.275).difference(box(13.9875, 4.025, front, 4.275))
    centre = box(13.3875, -0.90 if roof_level else -0.95, front, 1.50)
    return slab.difference(left).difference(centre).difference(right)


# 4F-R1F 結構平面: the outer edge beam G10 (60 x 80) and the smaller beams
# round the shafts, Jg10 30 x 60 behind the left one, Jb1 25 x 50 and Jb8
# 40 x 80 between them, Jg7 25 x 50 behind the others. In the slab they run
# to its top. Under A3's recessed floor they stop under the floor.
def entrance_beams(front):
    in_slab = [
        (box(11.35, -4.175, 11.5125, -1.8), 0.60),  # Jg10
        (box(13.27, -1.8, front, -1.55), 0.50),  # Jb1
        (box(13.27, -1.55, 13.3875, 1.50), 0.50),  # Jg7
        (box(13.27, 1.50, front, 1.90), 0.80),  # Jb8
        (box(13.27, 1.90, 13.3875, 4.275), 0.50),  # Jg7
    ]
    under_floor = [
        (box(11.7125, -1.8, 13.27, -1.55), 0.50),  # Jb1
        (box(13.1375, -1.55, 13.27, 1.50), 0.50),  # Jg7
    ]
    return in_slab, under_floor


# 3/20 SE elevation and 6/08 rendering: across the shafts G10 is an 80 cm
# band of grey tile from the 4F to the 14F slab, and grey metal at R1F.
# The smaller beams are tiled like the shafts, with a dark reveal at the bottom.
for i in range(2, 14):
    z = levels[i]
    top = R if z == R else z + 0.05
    front = 14.3375 if z >= levels[-2] else 14.2375
    slab = entrance_slab(front, z == R)
    # Between the columns, behind A3's glass up to its kerb.
    g10 = [(-3.725, -1.475, front + 0.60), (-1.475, 1.775, 14.77), (1.775, 4.025, front + 0.60)]
    in_slab, under_floor = entrance_beams(front)
    beams = [box(front, a, e, b) for a, b, e in g10] + [b for b, _ in in_slab]
    rest = slab.difference(union_all(beams))
    for a, b, e in g10:
        if z == R:
            E.block(black, a, b, front, e, R - 0.80, R)
        else:  # Up to A3's kerb behind the glass, level with the floor beside it
            E.block(wall, a, b, front, e, z - 0.80, top if a == -1.475 else z, 0.7)
    if z == R:
        # Above the narrower column, keep the 72 cm return of the old roof slab.
        corner = rest.intersection(box(14.2375, -4.175, 14.3375, -3.725))
        prism(black, corner, 45.48, R)
        rest = rest.difference(corner)
    prism(black, rest, z - 0.20, top)
    if z < R:  # The tile of the walls covers what is seen from above
        floor = union_all([rest, *(shape for shape, _ in in_slab)])
        prism(wall, floor, top - 0.01, top + 0.006, 0.75, underside=False)
    if levels[2] < z < R:
        prism(dark, rest, z - 0.245, z - 0.20)
    skin = black if z == R else wall
    for shape, depth in in_slab:
        prism(skin, shape, z - depth + 0.045, top, 1 if z == R else 0.72)
        prism(dark, shape, z - depth, z - depth + 0.045)
    for shape, depth in under_floor:
        prism(skin, shape, z - depth + 0.045, z - 0.17, 1 if z == R else 0.72)
        prism(dark, shape, z - depth, z - depth + 0.045)
for i in range(2, 13):
    z, h = levels[i : i + 2]
    E.glazing(-0.5, 1.0, 11.3625, z + 0.10, sliding(1.50, 2.30))
    E.panel(soffit, -0.95, 1.5, 11.4, z + 2.4, h - 0.25)
    E.block(edge, -1.10, 1.50, 13.1375, 13.2875, z, z + 1.10, 0.73)
    E.block(edge, -1.10, -0.95, 12.3625, 13.1375, z, z + 1.10, 0.73)
    railing(11.7125, 12.3625, -1.10, -0.95, z, 1.10)
    # Recessed lights in the soffit of the edge beam, clear of the shafts.
    for u in (-2.73, 2.87):
        E.block(light, u - 0.07, u + 0.07, 14.40, 14.53, h - 0.822, h - 0.794)
E.block(wall, -1.8, -0.95, 11.35, 11.7125, levels[1], R, 0.68)
E.block(wall, 1.50, 1.65, 11.35, 13.27, levels[1], R, 0.68)
# Return walls separate the open shafts from the service balconies. The
# southern one also closes A5's 2F terrace (2F plan).
E.block(wall, -4.325, -4.175, 11.35, 14.2375, 4.2, R, 0.68)
E.block(wall, 4.275, 4.425, 13.25, 13.9875, levels[1], R, 0.68)
# Continuous terrace inside the lobby parapet.
prism(roof, box(11.35, -4.175, 14.8375, 4.275).difference(backing), levels[1] - 0.19, levels[1] + 0.025)
# 5/21 plan 包版: 20 x 40 cm uprights over the full height, white beside A3's
# glass and grey next to them.
for m, y in [(white, -1.675), (white, 1.775), (black, -2.225), (black, 2.325)]:
    E.block(m, y, y + 0.20, 14.8375, 15.2375, 8.55, 53.7)
for a, b, d, link in [(-7.16, -4.175, 15.31, 0.454), (4.475, 7.43, 15.13, 0.474)]:
    E.flank(a, b, d, 7.40, link=link)
    # SE elevation: the light wells behind the screens are open, with an 80 cm
    # beam at each floor, right behind the blades and between the columns.
    # Keep them outside the adjacent service shafts.
    a, b, inside = (a, -4.775, 14.6375) if a < 0 else (5.025, b, 14.2375)
    for z in levels[1:]:
        E.block(wall, a, b, inside, d - 0.12, z - 0.80, z, 0.7)


# B210–B212: short bronze fins include the wall behind the structural column.
# Dimensions below are plan centimetres. The 30 cm top link is recessed
# between the fins, not aligned to their outer faces. Keep the glazing clear.
def crown_return(side, bronze, ivory, back, front, first, depth, count):
    a, b = (v / 100 for v in bronze)
    c, d = (v / 100 for v in ivory)
    inside, outside = back / 100, front / 100
    left, right = (b, c) if b < c else (d, a)
    assert inside < depth / 100 < outside and left <= first / 100
    assert (first + (count - 1) * 13 + 3) / 100 <= right
    # Retain the lower shafts up to the roof slab. On the SE side the bronze ones
    # stand on the 3F ledge (3/20 elevation). The deeper wall returns
    # above the slab stay on its inside edge and do not extend into the flats.
    side.block(copper, a, b, 13.98 if side is E else 13.266, outside, 6.90 if side is E else 4.2, R)
    side.block(copper, a, b, inside, outside, R, 50.7)
    side.pier(c, d, 13.89 if side is E else 13.24, outside, R, 0 if side is E else 4.2)
    side.pier(c, d, inside, outside, 53.7, R)
    side.roof_screen(left, right, depth / 100, first / 100, count)


crown_return(E, (-965, -920), (-777.5, -717.5), 1408.75, 1538.75, -915.75, 1499.75, 11)
crown_return(E, (905, 950), (742.5, 802.5), 1398.75, 1518.75, 804, 1469.75, 8)
crown_return(N, (-96.25, -51.25), (106.25, 166.25), 1252.5, 1422.5, -45.5, 1353.5, 12)
crown_return(N, (1141.25, 1186.25), (926.25, 986.25), 1252.5, 1422.5, 990.75, 1353.5, 12)
# The columns beside the SE screens, upright grey tile. A 15 and a 20 cm facing
# stands beside the blades. Above the roof only the part behind it goes on.
E.block(grey, -4.775, -3.725, 14.2375, 15.2375, 4.2, 45.48)
E.block(grey, -4.175, -3.725, 14.3375, 15.2375, 45.48, 53.7)
E.block(grey, -4.175, -3.725, 15.2375, 15.3875, 8.55, 53.7)
E.block(grey, 4.025, 5.025, 13.9875, 14.9875, 4.2, R)
E.block(grey, 4.025, 4.475, 13.9875, 14.9875, R, 53.7)
E.block(grey, 4.025, 4.475, 14.9875, 15.1875, 8.55, 53.7)
# R1F plan 包版 and 3/20 SE elevation, from the bottom of the roof beam: a 50 x 80
# cm column, 20 x 30 cm grey uprights and 10 x 15 cm bronze ones in front of the
# 50 cm top beam. Two thin rods tie them, the upper one on the elevation, the
# lower one measured in 01L.jpg.
E.block(grey, -0.25, 0.55, 14.4375, 14.9375, R, 53.7)
for y in (-3.375, -0.475, 0.575, 3.525):
    E.block(black, y, y + 0.20, 14.9375, 15.2375, 45.4, 53.7)
for y in (-2.75, -1.025, 0.1, 1.2, 2.95):
    E.block(wash, y, y + 0.10, 14.9375, 15.0875, 45.4, 53.7)
for a, b in [(-3.725, -0.25), (0.55, 4.025)]:
    E.block(black, a, b, 14.5375, 14.9375, 53.2, 53.7)
    for z in (47.60, 49.49):
        E.block(black, a, b, 14.8375, 14.9375, z, z + 0.06)

# NE and NW share paired living room balconies offset on their respective wings.
for side, mid, d, e in [(N, 5.46, 13.33, 14.17), (W, -4.5, 14.45, 15.28)]:
    side.row(mid - 8.56, mid - 2.7, d, [(mid - 8.17, mid - 6.67), (mid - 5.7, mid - 4.4)])
    side.row(mid + 2.7, mid + 8.56, d, [(mid + 4.4, mid + 5.7), (mid + 6.67, mid + 8.17)])
    # B10, B11, G1 and G2, up to the metal strips beside the balcony.
    for a, b in [(mid - 8.56, mid - 2.9), (mid + 2.9, mid + 8.56)]:
        side.beam(a, b, d, 13.775 if side is N else 14.8875, wide=0.10)
    side.balcony(mid - 2.7, mid + 2.7, d, e, 1 if side == N else 0)
    # Between the strips, with the beam from pier to pier.
    side.crown(mid - 2.70, mid + 2.70, 13.575 if side is N else 14.6875, (mid - 3.80, mid + 3.80))
    for sign in [-1, 1]:
        if side == W:
            u = mid + sign * 4.1
            side.pier(u - 0.30, u + 0.30, d - 0.09, e + 0.05, 53.7)
            u = mid + sign * 6.2
            side.block(copper, u - 0.225, u + 0.225, d - 0.064, e + 0.047, 4.2, 50.7)
        a, b = sorted((mid + sign * 2.92, mid + sign * 3.81))
        side.flank(a, b, e + 0.01)
    if side == N:
        # W20 and W21 are fixed, with the lights of the balcony doors above.
        for a, b, inner in [(2.76, 4.96, True), (5.96, 8.16, False)]:
            side.glazing(a, b, d, 4.30, side.paired(b - a, inner))

# The SW elevation has windows, short parapets and louvred service yards.
# Up to the corner of the light well, past the ivory pier, which stands outside this wall (5/21 plan 包版).
S.row(-12.87, -7.78, 13.43, [(-11.61, -10.61)])
S.beam(-12.89, -7.95, 13.43, 13.875)
# A6's DW3 opens onto its balcony, which runs on into the 2F terrace.
S.row(
    -2.7,
    2.5375,
    10.58,
    [(-2.69, -1.39), (0.54, 2.04, "DW3")],
    shading=0.68,
)
S.beam(-2.7, -0.8525, 10.58, 10.725, 0.60, shading=0.68)  # Jb7, in the light well
# 2F-14F plans: the wall between A7's stair and this light well runs up to the
# column C2, with G3 (60 x 80) on the light well's side of it.
B(wall, -3.2875, -3.1375, -12.35, -10.58, 4.2, R - 0.20, 0.6)
E.beam(-12.35, -10.58, -3.1375, -2.6875, shading=0.68)
S.row(2.5375, 14.08, 12.51, [(3.46, 4.96), (6.04, 8.24, "W32"), (8.79, 10.09), (12.19, 13.49)])
S.beam(8.34, 14.08, 12.51, 12.95, wide=0.10)
S.pier(-8.54, -7.91, 13.40, 14.22)
for u, back, front in [(-10.38, 13.34, 14.22), (-5.31, 13.275, 14.22), (11.97, 11.79, 13.32)]:
    # B303: the one beside A7's notch is upright grey tile, the others bronze.
    S.block(grey if u == -5.31 else copper, u - 0.222, u + 0.222, back, front, 4.17, 50.7)
# The column beside A6 stands clear of its balcony parapet.
for u, back in [(0.15, 12.35), (10.74, 12.16)]:
    S.pier(u - 0.3, u + 0.3, back, 13.31, 53.7)
# 2F-14F plans and SW elevation: a 45 x 50 cm column between the light well
# and A6's side yard, wood-tone tile from 2F to 50.70 m like the other bronze
# ones. B303 hatches it as 木紋色丁掛磚, on a layer named after the light tile.
S.block(copper, -1.3025, -0.8525, 12.8, 13.3, 4.2, 50.7)
for a, b in [(-7.92, -5.55), (-0.8525, -0.15), (11.06, 11.74)]:
    S.flank(a, b, 14.12 if a < -5 else 13.09, 4.2, 50.7)
for u, v in [(2.548, 2.74), (8.24, 8.44)]:
    S.block(black, u, v, 12.42, 13.45, 4.1, 53.7)
# SW elevation: the blades beside the planter ledge cover the beam and the lower
# part of the wall or parapet, to 1.15 m on 2F and 3F and 0.75 m to 10F. On the
# 3.3 m storeys above it is 1.25 m on A6's side and 0.85 m on A5's. Over the
# roof beam they go on to 53.70 in one piece.
for a, b, high in [(0.47, 2.52, 1.25), (8.46, 10.43, 0.85)]:
    for i, z in enumerate(levels[:-1]):
        S.screen(a, b, 13.06, z if i == 0 else z - 0.80, z + (1.15 if i < 2 else 0.75 if z < 33 else high))
    S.flank(a, b, 13.06, R - 0.80, link=0.492)
# Beams at the mouths of A6's balcony and A7's notch, from 3F (SW elevation).
# 3F-R1F 結構平面: B2 is 60 cm wide, the rest under A6's slab. Its 70 cm on
# 14F and R1F would reach A6's blades, so the outer face stays.
for z in levels[1:]:
    S.block(edge, -0.8525, 2.5375, 12.49, 12.94, z - 0.80, z, 0.6)
    for u, v in [(-0.8525, -0.15), (0.45, 2.5375)]:  # Either side of the column
        S.block(edge, u, v, 12.35, 12.49, z - 0.80, z - 0.17, 0.6)
    S.block(edge, -7.9375, -5.5375, 13.275, 14.0, z - 0.80, z, 0.6)
# SW elevation: the same 80 cm tile band crosses the openings either side
# of C2, B1 in front of A7's stair (from the bronze pier) and B2 at the light
# well, behind the 45 x 50 cm column too. 70 cm wide on 14F and R1F.
for z in levels[1:]:
    upper = z >= levels[-2]
    S.block(wall, -5.088, -3.9375, 13.275 - (0.10 if upper else 0), 13.875, z - 0.80, z, 0.7)
    if upper:
        S.block(wall, -5.3875, -5.088, 13.175, 13.275, z - 0.80, z, 0.7)
    S.block(wall, -2.6875, -1.3025, 12.35, 13.05 if upper else 12.94, z - 0.80, z, 0.7)
    S.block(wall, -1.3025, -0.8525, 12.35, 12.80, z - 0.80, z, 0.7)
S.crown(2.74, 8.24, 12.75, (2.52, 8.46))
# 5/21 plan 陽花台 and SW elevation: A6's and A5's 85 cm planter ledge in front
# of W1 and W32, behind the glass of the living room balconies. A 1.0 m column
# (with 7 cm of wall) stands between the two. Own shades keep rand's sequence.
ledge = random.Random(5)
for i, z in enumerate(levels):
    shades = [ledge.uniform(0.77, 1) * (1 - 0.24 * i / 12) for _ in range(6 if z < R else 0)]
    S.balustrade(2.74, 8.24, 13.35, z, shades, 0)
    if z == R:
        S.block(blocks, 2.74, 8.24, 12.52, 13.20, R - 0.2, R + 0.032)
    else:
        S.block(black, 2.74, 8.24, 12.46, 13.20, z - 0.2, z)
        S.block(wall, 4.963, 6.037, 12.47, 13.35, z, levels[i + 1] - 0.2, 0.68)
    if i:
        # 3F-R1F 結構平面: B2 and B3 under the ledge, either side of the column,
        # 70 cm wide on 14F and R1F. The ledge's metal band stays in front.
        outer = 13.05 if z >= levels[-2] else 12.95
        for u, v in [(2.74, 4.963), (6.037, 8.24)]:
            S.block(wall, u, v, 12.46, outer, z - 0.80, z - 0.20, 0.7)

# Wing returns, interior light wells and side-facing service windows.
N.row(-12.87, -7.78, 4.43, [(-11.61, -10.61)])
N.beam(-12.89, -7.92, 4.43, 4.875, wide=0.10)
N.flank(-7.92, -5.55, 5.13, 4.2, 50.7)
N.block(copper, -10.61, -10.16, 4.38, 5.22, 4.19, 50.7)
N.block(grey, -5.55, -5.1, 4.275, 5.22, 4.19, 50.7)  # B304: upright grey tile, not bronze
N.pier(-8.54, -7.91, 4.40, 5.22)
# On 2F this wall stands beside the void over the ramp and has no window. Its
# draws keep the lit windows in place.
glaze.random(), [glaze.uniform(0.72, 1) for _ in range(3)]
W.row(7.95, 11.8, 3.46, [], 0, 1)
W.row(7.95, 11.8, 3.46, [(9.5, 10.5)], 1)
W.row(6.67, 7.45, 3.46, [])  # From the light well to the ivory pier
W.beam(7.42, 11.8, 3.46, 3.9125)
W.block(copper, 9.05, 9.5, 3.4, 4.26, 4.2, 50.7)
W.flank(5.05, 7.42, 4.15, 4.2, 50.7)
W.pier(7.43, 8.03, 3.4, 4.26)
E.row(
    -13.43,
    -8.91,
    -7.78,
    [(-12.58, -11.78, "W6"), (-11.22, -10.43, "W6"), (-9.85, -8.95, "W5")],
    shading=0.64,
)
# Bedroom W5 and bathroom W6 sashes face the light wells and service balconies.
# The walls run in dark tile from the balcony to the corner of the tower.
E.row(-0.07, 4.43, -7.78, [(-0.05, 0.85, "W5"), (1.43, 2.23, "W6"), (2.77, 3.58, "W6")], shading=0.64)
S.row(-3.46, 1.06, -6.67, [(-2.61, -1.81, "W6"), (-1.26, -0.46, "W6"), (0.11, 1.01, "W5")], shading=0.58)
S.row(9.8, 14.39, -6.67, [(9.91, 10.81, "W5"), (11.39, 12.19, "W6"), (12.74, 13.54, "W6")], shading=0.58)
# 30 x 60 beams of the light wells (Jg1, Jg2, Jb6, Jb3), from the lowest open floor.
E.beam(-12.65, -11.88, -7.78, -7.6375, 0.60, shading=0.64)
E.beam(2.13, 3.72, -7.78, -7.6375, 0.60, shading=0.64)
S.beam(-3.3, -1.1675, -6.67, -6.525, 0.60, start=2, shading=0.58)
S.beam(12.0925, 13.94, -6.67, -6.525, 0.60, start=2, shading=0.58)
# Smoke lobby vents: W10 to 10F, the taller W28 above.
for z in levels[:-1]:
    W.glazing(-2.58, -0.22, 2.83, z + 0.70, smoke(2.36, 1.70 if z < 33 else 1.80, 0.60), 0.6)
# Slab extents and clear openings beside the service balconies. Some openings
# start above a 3F terrace. The 14F and roof drawings have wider edge beams.
# The slabs stop at the edge beams behind the screens and never pass their faces.
for z in levels:
    upper = z >= levels[-2]
    south_end = 14.5875 if z == R else 14.5375 if upper else 14.6375
    west = -3.2125 if upper else -3.3125
    for bounds, opening, base, beam in [
        (
            (-7.93, 2.07, -5.3875, 4.875),
            (-7.6375, 2.88, -6.2875, 4.275),
            4.2,
            (-7.91, 4.275, -5.55, 5),
        ),
        (
            (-7.93, -14, -5.3875, -11.79),
            (-7.6375, -13.175 if upper else -13.275, -6.2875, -11.88),
            4.2,
            (-7.9375, -14, -5.5375, -13.275),
        ),
        ((-3.912, 4.33, -1.28, 6.78), (west, 5.175, -1.9175, 6.525), 10.6, (-3.912, 5.05, west, 7.42)),
        ((11.99, 4.33, 14.98, 6.78), (12.8425, 5.175, 14.2375, 6.525), 10.6, (14.2375, 5.025, 15.01, 7.43)),
        (
            (11.3, -7.25, 15.19, -4.175),
            (12.0225, -6.425, south_end, -5.025 if z == 4.2 else -5.075),
            4.2,
            (14.6375, -7.16, 15.19, -4.775),
        ),
    ]:
        slab = box(*bounds)
        if z >= base:
            slab = slab.difference(box(*opening))
        if z > 4.2:
            slab = slab.difference(box(*beam))
        # Seen from above in the wells, so they have the tile of the walls.
        prism(wall, slab, z - 0.19, z + 0.025, 0.75)
    if z < R:  # The rest of the floors out there: A7's well, A6's side yard and A1's edge
        for bounds in [
            (-7.7875, -11.79, -5.5375, -11.13),
            (-0.8525, -12.49, -0.1525, -10.925),
            (-1.28, 4.425, -1.1675, 6.675),
            (11.7125, -1.8, 13.1375, -1.10),
        ]:
            prism(wall, box(*bounds), z - 0.01, z + 0.012, 0.75, underside=False)
# 3F-R1F 結構平面: behind the screens B7 crosses the mouth of A8's notch and G5
# the mouth of A1's light well, both 60 x 80 (70 cm wide on 14F and R1F),
# finished like the beams in the SE light wells.
for z in levels[1:]:
    upper = z >= levels[-2]
    B(wall, -7.91, -5.55, 4.275, 4.975 if upper else 4.875, z - 0.80, z, 0.7)
    B(wall, -3.912, -3.2125 if upper else -3.3125, 5.05, 7.42, z - 0.80, z, 0.7)

# Service balconies, 5/21 plan and B601. Each storey has the walls round the
# balcony, its D3 door, and a 15 cm parapet with a 65 cm railing beside it.
# On a terrace storey (A5, A6, A7 on 2F, A1 and A2 on 3F) it runs on into
# the terrace without them. A6's DW3 is in its row above.
walls = dict(shading=0.6)
for side, a, b, d, start in [
    (E, -10.925, -10.575, -0.0025, 0),  # A6: RC stub and the wall to the east
    (S, -0.8525, -0.0025, 10.925, 0),
    (W, -12.5, -10.575, -2.5375, 0),
    (S, -7.7875, -6.2375, 8.95, 0),  # A7: kitchen, duct and stair walls
    (S, -6.2375, -5.5375, 9.25, 0),
    (W, -9.25, -8.95, 6.2375, 0),
    (W, -11.86, -9.25, 5.5375, 0),
    (N, -7.7875, -6.2375, -0.05, 0),  # A8 mirrors A7
    (N, -6.2375, -5.5375, 0.25, 0),
    (W, -0.05, 0.25, 6.2375, 0),
    (W, 0.25, 2.13, 5.5375, 0),
    (N, 9.3625, 11.35, -6.575, 0),  # A5: bathroom, duct, kitchen and north walls
    (E, -6.575, -5.875, 9.3625, 0),
    (N, 9.1625, 9.3625, -5.875, 0),
    (E, -5.875, -4.325, 9.1625, 0),
    (S, 9.1625, 11.35, 4.325, 0),
    (N, -1.35, 0.6125, 4.425, 1),  # A1, above the lobby void
    (W, 4.425, 5.125, -0.6125, 1),
    (N, 0.6125, 1.0125, 5.125, 1),
    (W, 5.125, 6.675, -1.0125, 1),
    (N, 10.3125, 12.05, 4.425, 1),  # A2 mirrors A1
    (E, 4.425, 5.125, 10.3125, 1),
    (N, 9.9125, 10.3125, 5.125, 1),
    (E, 5.125, 6.675, 9.9125, 1),
]:
    side.row(a, b, d, [], start, **walls)
# A7's stair wall continues past the balcony to the mouth of its notch.
B(wall, -5.5375, -5.3875, -13.275, -11.86, 4.2, R, 0.6)
for i, z in enumerate(levels[:-1]):
    S.door(-7.1375, -6.2375, 8.95, z)
    N.door(-7.1375, -6.2375, -0.05, z)
    E.door(-5.875, -4.975, 9.1625, z)
    if i:
        W.door(5.125, 6.025, -1.0125, z)
        E.door(5.125, 6.025, 9.9125, z)
    # Parapet height and railing (u0, u1 or y0, y1) per unit, from the elevations.
    for x0, x1, y0, y1, top, first in [
        (-0.1525, -0.0025, -12.35, -11.575, 1.15 if z < 33 else 1.25, 1),  # A6
        (0.4475, 2.5375, -12.5, -12.35, 1.15 if z < 33 else 1.25, 1),
        (-7.7875, -6.1875, -11.13, -10.98, 1.20, 1),  # A7
        (-7.7875, -6.1875, 1.98, 2.13, 1.15, 0),  # A8, and on the light well side
        (-5.5375, -5.3875, 2.13, 4.275, 1.15, 0),
        (11.1225, 11.2725, -6.575, -4.975, 1.15, 1),  # A5
        (-1.1675, -1.0175, 5.075, 6.675, 1.15, 2),  # A1
        (11.9425, 12.0925, 5.075, 6.675, 1.15, 2),  # A2
    ]:
        if i >= first:
            parapet(x0, x1, y0, y1, z, top)
    for x0, x1, y0, y1, top, first in [
        (-0.1525, -0.0025, -11.575, -10.925, 1.15 if z < 33 else 1.25, 1),
        (-6.1875, -5.5375, -11.13, -10.98, 1.20, 1),
        (-6.1875, -5.5375, 1.98, 2.13, 1.15, 0),
        (11.1225, 11.2725, -4.975, -4.325, 1.15, 1),
        (-1.1675, -1.0175, 4.425, 5.075, 1.15, 2),
        (11.9425, 12.0925, 4.425, 5.075, 1.15, 2),
    ]:
        if i >= first:
            railing(x0, x1, y0, y1, z, top)
# 3F plan: the terraces round A1's and A2's light wells have their own parapets.
for x0, x1 in [(-3.4625, -3.3125), (14.2375, 14.3875)]:
    parapet(x0, x1, 5.025, 6.675, levels[1], 1.15)
# 3F-14F plans: a 6 cm grille closes A6's side yard towards the light well.
for y in np.linspace(-12.73, -10.91, 15):
    B(slat, -0.8525, -0.7925, y - 0.015, y + 0.015, levels[1], R - 0.2, 0.85)
# B301–B304, 5/21 plans and 01L.jpg: the corner piers end at 48.80 on all sides.
corner_top = R + 2.60
E.pier(11.775, 14.175, 13.9875, 15.2375, corner_top, -1.48)
E.pier(-13.45, -11.76, 14.0875, 15.10, corner_top, 0)
E.pier(-11.76, -11, 14.0875, 15.10, 4.2, 0)
E.pier(-11.76, -11, 14.0875, 15.10, corner_top, R)
E.pier(-13.45, -11, 15.10, 15.3375, corner_top, 0)
# NW elevation: the corner is 20 cm wider on the ground floor, up to DW6.
W.pier(-14.275, -13.025, 12.8875, 15.2875, corner_top)
W.pier(-14.275, -12.825, 12.8875, 15.2875, 4.2, -0.94)
W.pier(4.025, 5.275, 12.8875, 15.2875, corner_top, -0.94)
W.pier(11.775, 14.175, 3.0625, 4.3125, corner_top, -0.94)
S.pier(-3.9375, -2.6875, 13.275, 14.275, corner_top, 0)
S.pier(-3.6875, -2.6875, 12.35, 13.275, R, 0)
# R1F and R2F plans: over the roof the column inside is 70 cm wide, but its 15 cm
# casing goes round the full 1.25 x 1.925 m, on the slab CS2.
S.pier(-3.9375, -2.6875, 12.35, 13.275, corner_top, R)
B(wall, -3.9375, -3.6875, -13.275, -12.35, R - 0.20, R, 0.7)
B(wall, -3.9375, -2.6875, -12.35, -11.86, R - 0.20, R + 0.025, 0.75)
for side, a, b, d, odd, even, base in [
    (E, 11.775, 14.175, 15.2375, [12.98], [12.38, 13.58], 0),
    (N, 13.9875, 15.2375, 14.175, [14.61], [], 4.2),
    (E, -13.45, -11, 15.3375, [-12.20], [-12.80, -11.60], 0),
    (S, 14.0875, 15.3375, 13.45, [14.71], [], 4.2),
    (N, -4.3125, -3.0625, 14.175, [-3.69], [], 4.2),
    (W, 11.775, 14.175, 4.3125, [12.98], [12.38, 13.58], 0),
    (N, -15.2875, -12.8875, 5.275, [-14.09], [-14.69, -13.49], 0),
    (W, 4.025, 5.275, 15.2875, [4.65], [], 0),
    (W, -14.275, -13.025, 15.2875, [-13.65], [], 0),
    (S, -15.2875, -12.8875, 14.275, [-14.09], [-14.69, -13.49], 0),
    (S, -3.9375, -2.6875, 14.275, [-3.31], [], 0),
    (E, -14.275, -13.275, -2.6875, [], [-13.68], 4.2),
]:
    side.joints(a, b, d, odd, even, base, corner_top)

# Roof walk and parapets. Only the stair/lift head projects above the screens.
# Clip the projecting pavers where the shaft meets a wall. The client has small
# insulating blocks (麵包磚) on R1F and on the lift head, not floor tiles.
roof_clearance = (
    box(11.5125, -4.175, 14.3375, -1.8)
    | box(-7.6375, -13.175, -6.2875, -11.88)
    | box(-2.6875, -12.35, -0.8525, -10.725)
    | box(-3.9375, -12.35, -2.6875, -11.86)
)
# R1F plan: beside the light well the roof reaches the edge of G3, with its parapet there.
roof_line = outline | box(-3.2, -11.86, -2.6875, -10.58)
prism(blocks, roof_line.buffer(0.03, join_style=2) - roof_clearance, R - 0.06, R + 0.032)
# The parapet is tile to its top, like those of the service balconies.
prism(wall, roof_line.difference(roof_line.buffer(-0.16, join_style=2)), R, 47.6)
prism(edge, roof_line.difference(roof_line.buffer(-0.16, join_style=2)), 47.6, 47.7, 0.9)
# R1F and R2F plans: the screens between the bronze and the ivory piers.
for side, a, b, d, first, count in [
    (W, -10.475, -8.90, 14.65, -10.418, 12),
    (W, -0.10, 1.475, 14.65, -0.043, 12),
    (N, -10.16, -8.54, 4.635, -10.08, 12),
    (S, -10.158, -8.54, 13.63, -10.08, 12),
    (W, 8.03, 9.05, 3.67, 8.068, 8),
]:
    side.roof_screen(a, b, d, first, count)
# R1F-R3F and roof plans, B301-B304: the stair and lift head. Its slabs and beams
# reach 45 cm past the walls on 60 x 80 cm columns. The stair is open to the NW
# above a parapet, between the wall of the lifts and the 15 cm north wall.
head = box(-2.8375, -4.325, 7.9125, 4.425)
stair = box(-2.84, 2.175, -1.4375, 4.275)
eaves = box(-3.2875, -4.775, 8.3625, 4.875)
prism(wall, head.difference(stair), R, 54.4)
for z in (R, 49.4, 52.25):
    parapet(-1.4375, -1.2875, 2.175, 4.275, z, 1.15)
W.panel(dark, 2.175, 4.275, 1.445, R, 54.4, 0.6)
for z, h in [(48.7, 49.4), (51.55, 52.25)]:
    prism(grey, eaves.difference(head.buffer(-0.02, join_style=2) | stair), z, h, 0.9)
prism(grey, eaves, 54.4, 55.1)
prism(blocks, eaves.buffer(-0.15, join_style=2), 55.1, 55.11, underside=False)
prism(edge, head.difference(head.buffer(-0.15, join_style=2)), 55.1, 55.2)
for y0, y1, columns in [(4.275, 4.875, (-3.4875, 2.1125, 5.1625)), (-4.775, -4.175, (-3.4875, 2.1125, 5.3125))]:
    for x in columns:
        B(grey, x, x + 0.80, y0, y1, R, 55.09, 0.9)
B(grey, -4.2625, -2.6875, 4.725, 5.025, R, 55.09, 0.9)
# 10 x 20 cm grey uprights at 30 cm centres round the machine room only.
for side, d in [(E, 8.5625), (W, 3.4875)]:
    for i in range(28):
        side.block(black, -4.05 + 0.3 * i, -3.95 + 0.3 * i, d - 0.20, d, 51.55, 55.1)
# R1F plant rooms and smoke lobby, R2F meter room, R3F lift machine room.
E.glazing(-3.85, -3.05, 7.91, R + 1.70, sliding(0.80, 0.80))
for a in (-2.25, 1.27):
    E.glazing(a, a + 2.40, 7.91, R + 0.90, smoke(2.40, 1.80, 0.60))
W.glazing(-2.58, -0.22, 2.84, R + 1.05, smoke(2.36, 1.45, 0.40))
vent = [(0, 0.65, 0, 0.80)]
E.glazing(3.02, 3.67, 7.91, 49.4 + 1.35, vent)
for z in (49.4, 52.25):
    W.glazing(-2.60, -1.95, 2.84, z + 1.35, vent)
for z in (49.4, 52.25):
    S.glazing(1.47, 2.12, 4.33, z + 1.35, vent)
S.glazing(2.92, 4.12, 4.33, 52.25 + 1.25, sliding(1.20, 0.90))
N.door(2.9625, 3.8625, 4.425, R)
S.door(2.9625, 4.0625, 4.325, R)

# Ground floor, glazing in the double-height lobby and entrance portal.
# 1F plan: the wall faces. The passage to door D9 beside the lifts and A8's
# service balcony are open to the light wells above them.
podium = Polygon(
    [
        (-14.4375, -13.9),
        (-3.3, -13.9),
        (-3.3, -13.45),
        (14, -13.45),
        (14, 5.2),
        (7.2, 5.2),
        (6, 4.16),
        (-3.91, 4.16),
        (-3.91, 4.425),
        (-14.4375, 4.425),
        (-14.4375, -5.0),
        (-14.8875, -5.0),
        (-14.8875, -12.825),
        (-14.4375, -12.825),
    ]
)
passage = box(-5.3875, -2.59, -3.91, 4.43) | box(-3.95, -2.59, -2.8375, 4.02)
yard = box(-7.7875, -0.05, -5.5375, 4.43)
ground_floor = podium.difference(passage | yard)
prism(wall, ground_floor, -0.94, 4.12, 0.65)
# 2F plan FACE and B301-B304: the 80 cm band below 2F. It has no part on the SE
# side, runs out over A8's terrace and ends beside the service wing.
band = union_all(
    [
        ground_floor,
        yard,
        box(-15.4875, -13.175, -14, 4.325),
        box(-12.8875, -14.275, -3.9375, -13),
        box(-2.6875, -13.9, 14.2375, -13),
        box(-13.1875, 4, -4.6125, 5.775),
        box(-4.65, 4.43, -4.6125, 14.175) | box(-4.6125, 4.43, -3.92, 14.175),
    ]
).difference(box(-7.6375, 2.88, -6.2875, 4.275))
# Where it crosses the ivory corner pier beside the service wing it is light tile
# too, as asked for by the client. B302 has the metal run on over part of the pier.
capped = box(-4.7, 11.775, -3.9, 14.2)
# Its top covers those of the ground floor columns and walls, which end at 4.20.
prism(dark, band - capped, 3.40, 4.206)
prism(white, band & capped, 3.40, 4.206)
prism(flags, passage, -0.94, -0.05, 0.6, underside=False)
# 5/21 plan positions. DW6 runs from its door jamb to the corner pier.
for side, d, a, b, tag in [
    (E, 14.03, -9.93, -8.03, "W24"),
    (E, 14.03, -6.92, -5.03, "W24"),
    (E, 14.03, -3.38, -2.48, "W22"),
    (E, 14.03, 2.77, 3.67, "W22"),
    (S, 13.45, -0.86, 3.14, "W27"),
    (S, 13.45, 6.46, 9.46, "W26"),
    (S, 13.45, 10.49, 13.49, "W26"),
    (W, 14.8875, -12.82, -5.32, "DW6"),
]:
    side.glazing(a, b, d, 0, ground[tag])
# A8 on the ground floor has the windows of the flats above.
for side, d, a, b, tag in [
    (W, 14.44, -3.70, -1.80, "DW4"),
    (W, 14.44, -0.10, 1.20, "W2"),
    (W, 14.44, 2.17, 3.67, "W1"),
    (N, 4.425, -11.6125, -10.6125, "W3"),
]:
    sill, cells = schedule(b - a, tag)
    side.glazing(a, b, d, sill, cells)
# DW6's door leaf is the 120 cm bay beside the column. Stiles, rails and a
# pull bar on the latch side set it apart from the fixed lights.
leaf = -5.32 - 1.20
for u, v, z, h in [
    (leaf, leaf + 0.075, 0, 2.60),
    (-5.395, -5.32, 0, 2.60),
    (leaf, -5.32, 0, 0.14),
    (leaf, -5.32, 2.525, 2.60),
]:
    W.block(black, u, v, 14.91, 14.94, z, h)
W.block(copper, leaf + 0.13, leaf + 0.165, 14.948, 14.988, 0.45, 1.35)
for z in (0.52, 1.25):
    W.block(copper, leaf + 0.135, leaf + 0.16, 14.918, 14.948, z, z + 0.03)
# 5/21 plan: a 1.3 m column separates A8 from the lounge door, and A8's ground
# floor terrace (陽台) runs in front of W1, W2 and DW4 behind a 1.20 m wall.
B(wall, -15.4875, -14.40, -5.0, -3.70, -0.94, 3.40, 0.68)
B(roof, -15.94, -14.4375, -3.71, 4.025, -0.94, -0.035)
for x0, x1, y0, y1 in [
    (-16.09, -15.94, -3.86, 4.17),
    (-15.94, -15.2875, 4.025, 4.17),
    (-15.94, -15.4875, -3.86, -3.71),
]:
    B(wall, x0, x1, y0, y1, -0.94, 1.10)
    B(edge, x0, x1, y0, y1, 1.10, 1.20, 0.9)
# W25 lights 管委會使用空間1, between the lobby and the ramp.
E.block(wall, 5.20, 7.87, 13.90, 14.03, -0.94, 3.40, 0.65)
E.glazing(6.17, 6.97, 14.03, 0, ground["W25"])
# SW elevation: the opening of stair A2 with a 10 cm lintel and sill, the column
# between W27 and W26, and the duct with the air intake beside the corner pier.
S.panel(dark, -9.0275, -7.9775, 13.912, 0.90, 3.10)
for z in (0.80, 3.10):
    S.block(edge, -9.0275, -7.9775, 13.89, 13.925, z, z + 0.10)
B(wall, 4.9625, 5.9625, -13.65, -13.40, -0.94, 3.40, 0.68)
B(wall, -5.5375, -3.9375, -14.275, -13.88, -0.94, 2.30, 0.7)
S.panel(dark, -5.2375, -3.9375, 14.287, 0, 1.25)
S.block(black, -5.2375, -3.9375, 14.265, 14.30, 1.20, 1.25)
S.block(black, -5.2375, -5.1875, 14.265, 14.30, 0, 1.20)
# A8's terrace on this side is L-shaped: past W3 and into the service balcony
# under the light well, up to the wall along the passage. Same 1.20 m wall.
B(wall, -5.5375, -5.3875, 4.425, 5.775, -0.94, 3.40, 0.7)
B(roof, -12.8875, -7.7875, 4.425, 5.625, -0.94, -0.035)
B(roof, -7.7875, -5.5375, -0.05, 5.625, -0.94, -0.035)
for x0, x1, y0, y1 in [(-13.0375, -12.8875, 5.275, 5.775), (-12.8875, -5.5375, 5.625, 5.775)]:
    B(wall, x0, x1, y0, y1, -0.94, 1.10)
    B(edge, x0, x1, y0, y1, 1.10, 1.20, 0.9)
B(flags, -5.3875, -3.9375, 4.425, 5.575, -0.94, -0.05)
# 1F-3F plans and 3/20 SE elevation: stone piers round the outer columns, and
# round the inner ones with a 20 cm bronze channel up the front.
# On 2F it only lines the front and the outer side, on 3F both sides.
for a, b, wall_face, front in [(-7.875, -7.075, 14.07, 15.1375), (7.325, 8.125, 14.39, 15.0375)]:
    E.block(marble, a, b, 14.07, 15.5875, -0.60, 4.19)
    E.block(marble, a, b, front, 15.5875, 4.20, 7.40)
    E.block(marble, *((a, a + 0.10) if a < 0 else (b - 0.10, b)), wall_face, front, 4.20, 7.40)
    E.block(marble, a, b, wall_face, 15.5875, 7.40, 8.55)
for a, u, v, b, side in [
    (-4.875, -4.675, -4.475, -3.625, (-4.875, -4.775, 14.7375)),
    (3.925, 4.775, 4.975, 5.181, (5.025, 5.181, 14.39)),
]:
    E.block(marble, a, b, 14.07, 15.3875, -0.60, 4.19)
    E.block(marble, a, b, 14.99, 15.3875, 4.20, 8.55)
    E.block(marble, *side, 14.99, 7.40, 8.55)
    E.block(marble, a, u, 15.3875, 15.5875, -0.60, 8.55)
    E.block(marble, v, b, 15.3875, 15.5875, -0.60, 8.55)
    E.block(slat, u, v, 15.3875, 15.408, -0.60, 8.55)
    for w in (u, v - 0.02):
        E.block(slat, w, w + 0.02, 15.408, 15.6075, -0.60, 8.55)
# Between them three 20 x 45 cm bronze fins up to 3F, in front of dark bars and
# the metal bands at the 2F and 3F beams.
for a, b, fins, bar in [
    (-7.075, -4.875, (-6.69, -5.99, -5.29), 15.2375),
    (5.175, 7.325, (5.59, 6.29, 6.99), 15.0375),
]:
    E.block(black, a, b, 13.98, bar + 0.10, 3.394, 4.212)
    E.block(black, a, b, bar - 0.13, bar, 6.60, 7.40)
    for u in fins:
        E.block(slat, u - 0.10, u + 0.10, 15.0375, 15.4875, -0.60, 7.40)
    for u, v in zip([a - 0.05, *(u + 0.10 for u in fins)], [*(u - 0.10 for u in fins), b + 0.05]):
        E.bars(u + 0.08, v - 0.08, bar, 4.20, 7.40)
# The gaps beside the portal have a metal ledge with bars in front of the terrace.
for a, b in [(-3.625, -2.325), (2.625, 3.925)]:
    E.block(black, a, b, 14.94, 15.3875, 6.90, 7.20)
    E.bars(a + 0.05, b - 0.05, 15.0375, 7.20, 8.55)
# W30 stands on the 2F beam, from 3.30 up to the ledge. The lobby wall behind.
E.block(wall, -3.86, 4.14, 13.26, 14.94, 3.30, levels[1])
E.block(wall, -3.86, 4.14, 14.80, 14.94, levels[1], 8.58)
for a, b in [(-3.38, -2.48), (2.77, 3.67)]:
    E.glazing(a, b, 14.95, 3.30, ground["W30"])
E.block(dark, -2.22, 2.56, 14, 15.14, 0, 8.3)
entrance(E, lobby, marble, dark, black, light)
# The stone in front falls with the walk on the +Y side. Take the portal down to it.
E.block(marble, 1.977, 2.565, 14.6, 15.59, -0.25, 0)
E.block(dark, 1.95, 2.56, 14, 14.6, -0.25, 0)
E.glazing(-0.5, 1.0, 11.3625, levels[1] + 0.10, sliding(1.50, 2.30))
# A5's bathroom W8 faces its service balcony. Glazed last, so that the lit
# windows elsewhere stay where they were.
for z in levels[:-1]:
    N.glazing(9.365, 9.965, -6.575, z + 1.50, schedule(0.60, "W8")[1], 0.6)
# A8's service balcony on the ground floor, the smoke vent and door D9.
for a, b, tag in [(-0.05, 0.85, "W5"), (1.43, 2.23, "W6"), (2.77, 3.58, "W6")]:
    sill, cells = schedule(b - a, tag)
    E.glazing(a, b, -7.7875, sill, cells, 0.64)
N.door(-7.1375, -6.2375, -0.05, 0)
W.glazing(-2.58, -0.22, 2.8375, 0.70, smoke(2.36, 1.70, 0.60), 0.6)
N.door(-5.35, -4.15, -2.59, -0.06)

# North garage portal, recessed rolling gate, ticket island and curb.
wing(B, wall, stone, roof, white, black, dark)
gate(B, black, dark)

# NE elevation, read from outside (+Y), so X decreases from left to right.
# The last metre of blades steps down under the projecting side canopy.
B(white, 7.8875, 14.5875, 13.23, 15.25, 3.40, 4.20)
B(white, 6.9625, 7.8875, 13.23, 15.25, 3.40, 3.95)
B(dark, 6.9625, 14.11, 13.1, 15.25, 3.30, 3.40)
for start, count, top in [(14.5875, 15, 4.20), (8.8875, 10, 4.20), (7.8875, 10, 3.95)]:
    for i in range(count):
        x = start - i * 0.10
        B(slat, max(6.9625, x - 0.03), x, 15.25, 15.37, 3.30, top)

# Ten-centimetre frame with a recessed 4.00 x 0.70 m illuminated face.
B(dark, 8.9045, 13.1045, 15.25, 15.36, 3.30, 4.20)
for z in (3.30, 4.10):
    B(black, 8.9045, 13.1045, 15.36, 15.39, z, z + 0.10)
for x in (8.9045, 13.0045):
    B(black, x, x + 0.10, 15.36, 15.39, 3.40, 4.10)
with Image.open(Path(__file__).with_name("garage-sign.png")) as artwork:
    texture("garage", artwork.convert("RGBA"))
sign = mat("Garage sign", "ffffff", 0.57, tex="garage", glow=([0.95, 0.95, 0.95], 0.38, "garage"))
N.panel(sign, 9.0045, 13.0045, 15.366, 3.40, 4.10)

# 1F plan: the room of the management committee stands between the lobby and the
# ramp, with an oblique wall. Tile all round, as in 01L.jpg.
room = Polygon([(5.7, 5.19), (14.0, 5.19), (14.0, 8.125), (11.8375, 8.125), (5.7, 5.31)])
prism(wall, room, -2.16, 3.40)
# On the SE side a parapet up to 1.50 leaves the ramp open to the garden.
B(wall, 13.9875, 14.1375, 8.125, 11.775, -2.16, 1.40)
B(edge, 13.9875, 14.1375, 8.125, 11.775, 1.40, 1.50, 0.9)
barrier.ramp(grade.level)
for x in [7.33, 9.8, 12.55]:
    B(light, x, x + 0.2, 14.2, 14.4, 3.28, 3.31)

# Keep the actual cadastral plate, including the narrow pedestrian approach.
lot = Polygon(
    [
        (9.241, 23.924),
        (22.356, 24.789),
        (24.848, 24.779),
        (24.783, 24.667),
        (20.902, 24.65),
        (20.916, 15.533),
        (20.959, 1.888),
        (40.174, 1.929),
        (40.622, -4.005),
        (20.976, -4.004),
        (21.023, -18.063),
        (41.677, -18.093),
        (41.767, -19.284),
        (8.82, -19.27),
        (-29.066, -19.284),
        (-29.115, -15.619),
        (-36.477, -15.608),
        (-36.465, -9.605),
        (-29.241, -1.79),
        (-23.847, 1.118),
        (-16.91, 6.175),
        (-13.187, 10.826),
        (-7.712, 14.888),
        (-6.578, 15.497),
        (4.976, 18.329),
        (6.158, 21.626),
        (8.627, 22.243),
    ]
)
drive = mat("Basalt", "68646a", tex="brick")
grass = mat("Lawn", "809856", tex="garden")
hedge = mat("Hedges", "506936", tex="garden")
pond = mat("Garden pool", "c4cccd", 0.15, 0.04, tex="setts")
rock = mat("Garden rock", "c0b7ad", tex="rock")
slab = lot.buffer(-0.008, join_style=2)  # Behind the edging of the walks.
prism(drive, slab, -2.26, -2.20)
# The kerb of the fence takes the place of the slab along the boundary.
prism(drive, slab.difference(low).difference(fence_base), -2.20, -0.94, underside=False)
fence(wall, black)
walk = footprint(lot)
walk_finish = pave(walk, stone)
entry_stone = pave_entry(walk, joint)
garden = lot.buffer(-0.14, join_style=2).difference(driveway).intersection(box(-38, -19.1, 20.83, 25))
# Keep lawn out of the lowered plaza and both flared garage approaches.
garden = garden.difference(walk).difference(doorstep).difference(service)
# A8's walled terrace and the column beside the lounge door stand on the lawn strip.
garden = garden.difference(box(-16.09, -3.86, -14.3, 4.17)).difference(box(-15.30, -5.0, -14.3, -3.70))
beds_ground = garden  # With the bays beside the portal, so that every plant keeps its draws.
garden = garden.difference(entry).difference(hole)
# The soil stops at the walls. It showed under the window where the stone falls away.
flat = garden.difference(ground_floor).difference(low).difference(creek_garden.path).difference(creek_garden.landing).difference(basin)
prism(hedge, flat, -0.94, -0.26)
low_garden = box(-38, -19.3, -14.39, 16).union(box(-15.3, 4.425, -3.9375, 16))
prism(grass, flat.intersection(low_garden), -0.26, -0.225, underside=False)
# The lawn west of the pool sits on the terrace behind the rubble walls.
raised = flat.intersection(terrace.buffer(-0.06, join_style=2))
prism(hedge, raised, -0.26, LIFT - 0.26)
prism(grass, raised, LIFT - 0.26, LIFT - 0.225, underside=False)
slope(grass, hedge, flat)
prism(grass, flat.difference(low_garden), -0.26, -0.073, underside=False)
for y0, y1 in [(1.95, 14.175), (14.175, 25)]:
    surface(grass, garden.intersection(box(14.1, y0, 20.83, y1)), -0.079, -2.20)
# Narrow service landing between the surveyed boundary and the folded wall.
landing = (
    lot.intersection(box(-7.65, 13.175, 6.9625, 19))
    .difference(service)
    .difference(walk)
    .difference(driveway)
    .difference(fence_base)
)
# Keep the service landing behind the creek-side coping at the survey tangent.
surface(flags, landing.difference(creek.buffer(0.045)), 0, -2.20)
surface(drive, driveway.intersection(lot))
# Behind the canopy the ramp bends out of sight. A tiled wall closes the view.
B(wall, 5.54, 5.85, 5.19, 14.21, -2.16, 3.30)
B(dark, 5.75, 14.0, 5.25, 13.86, 3.30, 3.42)
# 01L.jpg: warm light down the tiled walls, by day as well.
for u in (6.72, 9.40, 12.08):
    E.panel(soffit, u - 1.34, u + 1.34, 5.86, -2.16, 3.28, 0.50)
N.panel(soffit, 11.835, 13.98, 8.135, -2.16, 3.28, 0.50)
for i in range(2):
    (x0, y0), (x1, y1) = [(11.833 - 2.99 * k, 8.134 - 1.3695 * k) for k in (i, i + 1)]
    face(soffit, [(x0, y0, -2.16), (x1, y1, -2.16), (x1, y1, 3.28), (x0, y0, 3.28)], 0.50)
for x in (7.4, 9.78, 12.18):
    B(light, x, x + 0.18, 10, 10.18, 3.27, 3.30)
# Follow the curved lane rather than extending the garage axis into planting.
centre = barrier.MIDDLE
guide = LineString([(centre, 14.4), (centre, 15.40), (12.98, 21.65), (13.32, 22.6), (13.282, 24.19)])
for distance in np.arange(0.35, guide.length - 0.35, 0.72):
    stripe = substring(guide, distance, distance + 0.38).buffer(0.055, cap_style="flat")
    surface(edge, stripe, 0.008)
surface(dark, box(6.963, 13.875, 13.988, 14.175), 0.005)
for x in np.arange(6.97, 13.9, 0.16):
    surface(black, box(x, 13.875, x + 0.093, 14.175), 0.012)
# Border planting follows the notches on both sides of the approach.
approach_beds = lot.intersection(box(20.83, -4.005, 40.622, 1.929)).difference(walk)
prism(grass, approach_beds, -0.94, -0.065, underside=False)

# 4/14 plan: grille gates at the neck of the lot. The yew-pine hedge of the shrub
# plan (SOLID beds in beds.json) lines the rest of the east boundary, with no kerb.
gates.main_entrance(B, black)
courtyard(pond, rock, joint, dark, black, B, flags, wall, grass)
# The columns that stand on the ground, from the undersides of their blocks.
feet = [Polygon([q[:2] for q in p]) for p in faces["Ivory ceramic"] if max(q[2] for q in p) < 0.01]
columns = union_all([p for p in feet if p.area > 0.01])
trees, shrub_bases = plant(beds_ground, walk | doorstep, hedge, podium | band, columns)
# 0414 plan: gravel, not lawn, runs from the tree well to the paved corner.
apron = garden.intersection(creek_garden.tree_centre.buffer(2.6)).difference(
    union_all([creek_garden.clear, *(Polygon(outline).buffer(0) for _, outline in beds)])
)
prism("Garden gravel", apron, -0.26, -0.203, underside=False)
drains()
for channel in channels:
    trench(channel, level)

contact_shadows(
    [grass, walk_finish, entry_stone, drive],
    [
        podium.buffer(0.45),
        fence_base.buffer(0.03),
        rim.buffer(0.055),
        box(-4, 5.2, 5.7, 17.9),
        box(5.7, 5, 14, 14.2),
        box(19.4, 2, 20.72, 14),
        box(19.4, -15, 20.72, -2.4),
    ],
    trees + shrub_bases,
)
contact_shadows(
    [roof, blocks], [box(-3.56, -4.41, 7.98, 4.52), roof_line.buffer(1).difference(roof_line.buffer(-0.24, join_style=2))]
)

build_site(lot)

if __name__ == "__main__":
    save(Path(__file__).resolve().parents[2] / "assets/models/xuesen.glb", creek)
