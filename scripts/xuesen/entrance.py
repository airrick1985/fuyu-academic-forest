"""Double-height lobby, traced from the 2026-06-04 landscape rendering 02.jpg.

Coordinates are measured in the central 463 x 760 crop (1266, 580).
Horizontal distances are relative to the centre of each opening. Map the
reference onto the existing 4.82 x 8.55 m portal. Depth is in plan metres.
"""

import math

from mesh import face, mat

CENTRE = 0.155
UNIT_X = 4.82 / 410
UNIT_Z = 8.55 / 705


def u(x):
    return CENTRE + x * UNIT_X


def z(row):
    return (733 - row) * UNIT_Z


def flare(start, end, bow, steps=28):
    """Sweep two eased edges in opposite phases for a wide curved waist.

    Each edge has a vertical tangent where it meets the straight stile. Advancing
    the leading edge relative to the trailing one swells the centre of the bend.
    """
    y0, l0, r0 = start
    y1, l1, r1 = end

    def blend(t):
        return t * t * (3 - 2 * t)

    for i in range(1, steps + 1):
        t = i / steps
        lag = bow * t * (1 - t)
        yield (y0 + (y1 - y0) * t, l0 + (l1 - l0) * blend(t - lag), r0 + (r1 - r0) * blend(t + lag))


def ribbon(rose, side, rows, front, back=15.19):
    # Each station is (row, inner edge, outer edge). The front two chamfers
    # continue around the bend, with hairline grain following the centreline.
    previous = None
    length = 0
    for row, inner, outer in rows:
        lo, hi = sorted((u(side * inner), u(side * outer)))
        width = hi - lo
        assert width > 0.002 and front > back
        edge = min(0.0038, width * 0.12)
        h = z(row)
        ring = [
            (front, lo + edge, h),
            (front, hi - edge, h),
            (front - edge * 0.32, hi - edge * 0.32, h),
            (front - edge, hi, h),
            (back, hi, h),
            (back, lo, h),
            (front - edge, lo, h),
            (front - edge * 0.32, lo + edge * 0.32, h),
        ]
        if previous is None:
            cap = ring
        else:
            assert h < previous[0][2]
            run = math.hypot(h - previous[0][2], (lo + hi - previous[0][1] - previous[1][1]) * 0.5)
            for j in range(8):
                k = (j + 1) % 8
                face(
                    rose,
                    [previous[j], ring[j], ring[k], previous[k]],
                    0.66 if j in (3, 4, 5) else 1,
                    [(0, length), (0, length + run), (1, length + run), (1, length)],
                )
            length += run
        previous = ring
    for end in [cap, ring[::-1]]:
        for i in range(1, len(end) - 1):
            face(rose, [end[0], end[i], end[i + 1]], 0.72, [(0, 0), (1, 0), (1, 1)])


def trim(rose, a, b, width, back, front):
    dy, dz = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dy, dz)
    bevel = min(0.009, width * 0.165, length * 0.115)

    def profile(x, cut):
        w = width * 0.5 - cut
        return [
            (x, a[0] + (u * dz + v * dy) / length, a[1] + (v * dz - u * dy) / length)
            for u, v in [(-w, cut), (w, cut), (w, length - cut), (-w, length - cut)]
        ]

    def tex(cut):
        return [
            (cut / width, cut),
            (1 - cut / width, cut),
            (1 - cut / width, length - cut),
            (cut / width, length - cut),
        ]

    prev = profile(back, 0)
    face(rose, prev[::-1], 0.63, tex(0)[::-1])
    for x, cut in [
        (front - bevel, 0),
        (front - 0.002, 0.004 if bevel > 0.004 else bevel * 0.5),
        (front, bevel),
    ]:
        current = profile(x, cut)
        for i in range(4):
            face(
                rose,
                [prev[i - 1], prev[i], current[i], current[i - 1]],
                0.82 if not cut else 1,
                [(0, 0), (0, length), (1, length), (1, 0)],
            )
        prev = current
    face(rose, prev, 1, tex(bevel))


def entrance(e, glass, stone, dark, black, light):
    rose = mat("Rose gold entrance", "e8aa97", 0.28, 0.89, tex="satin")

    def bar(left, right, top, bottom, back, front):
        if right - left > bottom - top:
            mid = (z(top) + z(bottom)) * 0.5
            trim(rose, (u(left), mid), (u(right), mid), z(top) - z(bottom), back, front)
        else:
            mid = u((left + right) * 0.5)
            trim(rose, (mid, z(bottom)), (mid, z(top)), (right - left) * UNIT_X, back, front)

    def rect(material, l, r, t, b, back, front, shade=1):
        e.block(material, u(l), u(r), back, front, z(b), z(t), shade)

    def surround(material, outer, inner, top, header, depth, front):
        rect(material, -outer, outer, top, header, depth, front)
        for sign in [-1, 1]:
            a, b = sorted((sign * outer, sign * inner))
            rect(material, a, b, header, 733, depth, front)

    # Three stepped stone returns and a recessed graphite grille above the fanlight.
    surround(stone, 205, 155, 28, 77, 14.6, 15.59)
    surround(stone, 155, 145, 77, 90, 14.9, 15.49)
    surround(stone, 145, 136, 90, 104, 14.99, 15.405)
    surround(black, 136, 119, 148, 168, 15.08, 15.355)
    rect(dark, -136, 136, 104, 148, 15.05, 15.20)
    rect(black, -136, 136, 104, 114, 15.13, 15.34)
    for i in range(11):
        center = (i - 5) * 26.4
        rect(black, center - 3.8, center + 3.8, 114, 148, 15.17, 15.34)
    for sign in [-1, 1]:
        # 3/20 SE elevation: a lantern on a rod below its bracket.
        y = CENTRE + sign * 2.165
        e.block(black, y - 0.07, y + 0.07, 15.56, 15.72, 4.92, 5.10)
        e.block(black, y - 0.01, y + 0.01, 15.64, 15.66, 3.82, 4.92)
        e.block(black, y - 0.15, y + 0.15, 15.56, 15.74, 2.60, 3.82)
        e.block(light, y - 0.08, y + 0.08, 15.74, 15.77, 2.72, 3.70)

    # Four lights above one continuous glazed panel. The outer side of each
    # fork remains vertical past the transom while the inner branch bends sooner.
    e.panel(glass, u(-94), u(94), 15.18, z(379), z(195))
    bar(-117, 117, 188, 198, 15.12, 15.298)
    bar(-93, 93, 273.5, 279, 15.195, 15.256)
    bar(-4.6, 4.6, 197.5, 274, 15.19, 15.263)
    for side in (-1, 1):
        a, b = sorted((side * 92, side * 117))
        bar(a, b, 197.5, 379, 15.12, 15.297)
        # Inner and outer arms share a straight stem to row 248.
        ribbon(
            rose,
            side,
            [
                (197, 43.5, 58),
                (248, 43.5, 58),
                *flare((248, 43.5, 58), (330, 11.8, 16.2), -0.29),
                (377, 11.8, 16.2),
            ],
            15.279,
        )
        ribbon(
            rose,
            side,
            [(259, 53.6, 58), (286, 53.6, 58), *flare((286, 53.6, 58), (376.8, 85, 89.3), 0.48)],
            15.275,
        )

    # Deep canopy with two thin projecting lips, a dark shadow joint and
    # a set-back rose gold fascia. Keep the glass at the reflection plane.
    bar(-129, 129, 376, 384, 15.125, 15.94)
    rect(dark, -126, 126, 384, 398, 15.13, 15.74)
    bar(-124, 124, 389, 397, 15.15, 15.78)
    bar(-129, 129, 396, 406, 15.125, 15.90)
    bar(-116, 116, 405, 472, 15.12, 15.319)
    rect(dark, -117, 117, 472, 481, 15.12, 15.30)

    # Recessed double doors, graduated jambs and a fine centre joint.
    e.panel(glass, u(-86), u(86), 15.18, z(730), z(508))
    for outer, inner, top, stop, front in [
        (113, 105, 478, 487, 15.385),
        (104, 96, 488, 498, 15.322),
        (96, 85, 498, 511, 15.266),
    ]:
        bar(-outer, outer, top, stop, 15.12, front)
        for side in (-1, 1):
            a, b = sorted((side * inner, side * outer))
            bar(a, b, stop, 732, 15.12, front)
    bar(-113, 113, 729, 733, 15.13, 15.30)
    rect(black, -1, 1, 511, 729, 15.175, 15.198)
    for side in (-1, 1):
        # Three independent, staggered flares on each glass leaf.
        ribbon(
            rose,
            side,
            [
                (510, 76.5, 80.8),
                (531, 76.5, 80.8),
                *flare((531, 76.5, 80.8), (612, 46.2, 50.2), -0.48),
                (730, 46.2, 50.2),
            ],
            15.25,
        )
        ribbon(
            rose,
            side,
            [
                (510, 7.8, 11.6),
                (575, 7.8, 11.6),
                *flare((575, 7.8, 11.6), (664, 36.6, 40.5), 0.49),
                (730, 36.6, 40.5),
            ],
            15.253,
        )
        ribbon(
            rose,
            side,
            [(588, 84.6, 88.9), *flare((588, 84.6, 88.9), (676, 62.3, 66.3), -0.57), (730, 62.3, 66.3)],
            15.258,
        )
        # Paired pull plates widen toward the sill and stand proud of the glass.
        ribbon(
            rose,
            side,
            [
                (510, 0.58, 4.15),
                (624, 0.58, 4.15),
                *flare((624, 0.58, 4.15), (660, 0.58, 11.3), 0, 14),
                (730, 0.58, 11.3),
            ],
            15.301,
        )
