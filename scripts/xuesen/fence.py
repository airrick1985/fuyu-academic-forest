"""格柵圍牆, 都審報告書 P2-10 圍牆詳圖. Metres along the boundary, Z relative to 1F.

The 63.88 m run follows the cadastral line from the S notch round the W side and
along the creek to the service wing. Depth d is measured inwards from that line.
The sheet unrolls the fence from inside the garden: the rails are on the outside.
"""

import itertools

import grade
import numpy as np
from mesh import face, materials
from shapely import LineString, Point, Polygon

run = LineString(
    [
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
        (0.6381, 17.2658),  # 7.4299 m on, where the wall of the service wing meets the line
    ]
)
nodes = np.array(run.coords)
legs = np.diff(nodes, axis=0)
lengths = np.hypot(*legs.T)
ahead = legs / lengths[:, None]
inward = np.column_stack((ahead[:, 1], -ahead[:, 0]))
stations = np.concatenate(([0], np.cumsum(lengths)))
total = stations[-1]

# 15 x 15 cm posts at 223 cm centres on a 15 x 25 cm kerb, ten 4 x 8 cm slats
# in pairs between them (8 and 24 cm apart) and two 2 x 2 cm rails behind.
BAY, POST, KERB, HEIGHT = 2.23, 0.15, 0.25, 2.0
slats = [0.23 + 0.40 * i + gap for i in range(5) for gap in (0, 0.28)]
rails = (0.30, 1.52)
posts = [BAY * i for i in range(int(total / BAY) + 1)]

# The sheet has no levels. The kerb stands 25 cm out of the garden inside, so the
# fence steps down at the posts: beside the stairs W of the pool, then with those
# to the service landing. Pairs of first bay and highest ground inside it.
grounds = [(0, 0.375), (14, 0.21), (15, -0.225), (25, -0.80), (26, -1.25), (27, -1.434)]


def crest(bay):
    """Top of the kerb in this bay."""
    return max((i, z) for i, z in grounds if i <= bay)[1] + KERB


def leg_at(s):
    return min(int(np.searchsorted(stations, s, side="right")) - 1, len(legs) - 1)


def at(s, d):
    """Plan point at station s. Corners are mitred."""
    k = int(np.argmin(abs(stations - s)))
    if abs(stations[k] - s) < 1e-6 and 0 < k < len(legs):
        n = inward[k - 1] + inward[k]
        return nodes[k] + d * n / (1 + inward[k - 1] @ inward[k])
    k = leg_at(s)
    return nodes[k] + (s - stations[k]) * ahead[k] + d * inward[k]


def bar(m, s0, s1, d0, d1, z0, z1, light=1, ends=(True, True), under=True):
    """A straight member, or one bent round the corners. z0 may vary with s."""
    scale = materials[m][1] or 1
    foot = z0 if callable(z0) else lambda s: z0
    cuts = [s0, *(s for s in stations[1:-1] if s0 + 1e-6 < s < s1 - 1e-6), s1]

    def side(a, b, d, e, shade):
        # Counter-clockwise from outside, tiles set out from the top edge.
        pts = [(*at(a, d), foot(a)), (*at(b, e), foot(b)), (*at(b, e), z1), (*at(a, d), z1)]
        u = (a, b) if a != b else (d, e)
        uv = [(q / scale, (z1 - p[2]) / scale) for q, p in zip((u[0], u[1], u[1], u[0]), pts)]
        face(m, pts, light * shade, uv)

    for a, b in itertools.pairwise(cuts):
        side(b, a, d0, d0, 0.95)
        side(a, b, d1, d1, 0.82)
        for z, order, shade in [(z1, 1, 0.91)] + ([(z0, -1, 0.45)] if under else []):
            corners = [(a, d1), (b, d1), (b, d0), (a, d0)][::order]
            face(m, [(*at(*c), z) for c in corners], light * shade, [(s / scale, d / scale) for s, d in corners])
    if ends[0]:
        side(s0, s0, d0, d1, 0.76)
    if ends[1]:
        side(s1, s1, d1, d0, 0.76)


def clear_of_corner(s, width):
    """Keep a member on one leg where the setting-out falls on a corner."""
    for corner in stations[1:-1]:
        if s < corner < s + width:
            return corner if corner - s < width / 2 else corner - width
    return s


def footing(s):
    # Down into the ground, but on the coping where the line is the creek bank.
    if stations[8] - 1e-6 <= s <= stations[9] + 1e-6:
        return -0.76 + grade.road_delta(at(s, 0)[0])
    return -2.20


footprint = Polygon([at(s, 0) for s in stations] + [at(s, POST) for s in stations[::-1]])


GAP = 0.55
planting_line = run.offset_curve(-GAP, join_style=2)


def behind(x, y):
    """Hedge plants stand back from the slats, also from both legs of a corner."""
    p = Point(x, y)
    if not 0 < run.project(p) < total or run.distance(p) >= GAP:
        return x, y
    return planting_line.interpolate(planting_line.project(p)).coords[0]


def fence(tile, metal):
    edges = [*posts, total]
    last = len(posts) - 1
    levels = [crest(i) for i in range(len(posts))]
    # Kerb in runs of one height. The bank has its own footing, so it is cut out.
    breaks = [0, *(posts[i] for i in range(1, len(posts)) if levels[i] != levels[i - 1]), total]
    for a, b in itertools.pairwise(breaks):
        cuts = [a, *(s for s in stations[8:10] if a < s < b), b]
        top = levels[next(i for i, p in enumerate(edges) if p >= a - 1e-6)]
        for c, d in itertools.pairwise(cuts):
            mid = footing((c + d) / 2)
            foot = footing if mid > -2 else -2.20
            bar(tile, c, d, 0, POST, foot, top, ends=(c == 0, d == total), under=False)
    for i, start in enumerate(posts):
        base, before = levels[i], levels[max(0, i - 1)]
        s = clear_of_corner(start, POST)
        bar(metal, s, s + POST, 0, POST, base, max(base, before) + HEIGHT, under=False)
        end = total - POST if i == last else clear_of_corner(posts[i + 1], POST)
        for low in rails:
            bar(metal, s + POST, end, 0, 0.02, base + low, base + low + 0.02, ends=(False, False))
        for offset in slats:
            a = clear_of_corner(start + offset, 0.04)
            if a + 0.04 < end:
                bar(metal, a, a + 0.04, 0.02, 0.10, base + 0.05, base + HEIGHT)
    bar(metal, total - POST, total, 0, POST, levels[last], levels[last] + HEIGHT, under=False)
