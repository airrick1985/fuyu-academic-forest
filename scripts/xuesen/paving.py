"""1F exterior paving. March 9 ANXI plan in metres, registered to the May site."""

import itertools
from math import floor

import grade
import numpy as np
import shapely
from mesh import face, mat, texture
from pond import plaza
from shapely import Polygon, box
from surroundings import drive_return, driveway, plan

# PDF page 1, origin (554.6, 422.64) pt and 14.26 pt/m. Keep the shared
# survey lines on the garage splays, street and the curved courtyard apron.
east = Polygon(
    [
        (14.0875, -16.3501),
        (15.2, -16.3501),
        (18.54, -13.50),
        (18.54, -8.525),
        (17.94, -7.925),
        (17.94, -3.87),
        (19.54, -2.27),
        (22.44, -2.27),
        (22.99, -1.725),
        (25.92, -1.725),
        (26.44, -2.24),
        (34.86, -2.24),
        (36.62, -4.005),
        (40.622, -4.005),
        (40.174, 1.929),
        (33.61, 1.915),
        (33.61, 1.27),
        (32.51, 0.16),
        (27.24, 0.16),
        (26.72, 0.675),
        (19.54, 0.675),
        (17.94, 3.93),
        (17.94, 14.175),
        (19.695, 14.175),
        (19.695, 19.69),
        (19.79, 20.03),
        (20.055, 20.375),
        (20.45, 20.565),
        (20.94, 20.59),
        *plan["drive_right"],
        (16.54, 14.175),
        (16.54, 3.93),
        (15.59, 3.93),
        (15.59, 2.625),
        (16.54, 2.025),
        (16.54, -1.875),
        (15.59, -2.325),
        (15.59, -3.62),
        (16.54, -4.125),
        (16.54, -11.325),
        (15.345, -12.345),
        (15.345, -13.45),
        (14.0875, -13.45),
    ]
)
west = Polygon(
    [
        (6.9625, 14.175),
        (6.9625, 18.225),
        (4.94, 18.225),
        (6.158, 21.626),
        (8.627, 22.243),
        *plan["drive_left"],
        *drive_return,
    ]
)
threshold = Polygon(
    [(15.14, -2.325), (15.59, -2.325), (16.54, -1.875), (16.54, 2.025), (15.59, 2.625), (15.14, 2.625)]
)


def footprint(lot):
    # Keep the full door landing rather than closing the plaza on a diagonal.
    landing = Polygon([(-15.4875, -5.0001), (-14.8875, -5.0001), (-14.8875, -7.0501)])
    return shapely.union_all([plaza, landing, east, west, threshold]).intersection(lot).difference(driveway)


def finish():
    # Two repeating strips in one texture, 5.4 m for the garden, 3.6 m
    # for the street approach. Stones are 30 x 60 cm, long side across the bands,
    # as asked for by the client. The March plan still shows 60 x 120 cm.
    rng = np.random.default_rng(309)
    tile = 96
    y, x = np.mgrid[: 6 * tile, : 15 * tile]
    shade = rng.uniform(0.92, 1.0, (6, 30))[y // tile, x // (tile // 2)]
    joints = (x % (tile // 2) == 0) | (y % tile == 0)
    band = np.zeros_like(joints)
    for start, width in [(0, 1), (2, 0.5), (5, 0.5), (6, 1), (13, 1), (14.5, 0.5)]:
        a, b = int(start * tile), int((start + width) * tile)
        band[:, a:b] = True
    # Warm pale stone, cooler grey inserts, dark grout and a fine dressed edge.
    rgb = np.where(band[:, :, None], [139, 138, 136], [217, 211, 199])
    grain = rng.normal(0, 8, x.shape)
    bevel = np.roll(joints, 1, axis=0) | np.roll(joints, 1, axis=1)
    value = shade * np.where(joints, 0.46, np.where(bevel, 1.07, 1.0))
    texture("walk", rgb * value[:, :, None] + grain[:, :, None])
    return mat("Banded granite", "ffffff", 0.83, tex="walk")


def level(x, y):
    # The original courtyard is 15 cm below the lobby. The long entrance
    # slope to the 12 m street is applied together with planting in mesh.save.
    if y >= 14.175 or (x >= 15.344 and y > grade.path_y[0]):
        return grade.level(x, y)
    return 0.006 - 0.156 * min(1, max(0, (-14.39 - x) / 4))


# Vertices at changes of grade are shared by the tread and its exposed edge.
GRADE_BREAKS = (-18.39, -14.39, 20.95, 39.98)


def paving_sections(walk):
    # Both patterns meet at x=20.04 and share the same row datum. The apron
    # beside the garage lane keeps the garden pattern out to the boundary.
    left, bottom, right, top = walk.bounds
    for lo, hi, c, d, origin, period, offset in [
        (left, 20.04, bottom, 14.175, 14.14, 5.4, 0),
        (left, right, 14.175, top, 14.14, 5.4, 0),
        (20.04, right, bottom, 14.175, 20.04, 3.6, 5.4),
    ]:
        start = origin + floor((lo - origin) / period) * period
        while start < hi:
            end = min(start + period, hi)
            cuts = [max(start, lo)] + [x for x in GRADE_BREAKS if max(start, lo) < x < end] + [end]
            for a, b in itertools.pairwise(cuts):
                for piece in grade.pavement(walk.intersection(box(a, c, b, d))):
                    yield piece, start - offset
            start += period


def pave(walk, stone):
    material = finish()
    # Clip only at texture repeats and changes in slope, not at every tile.
    for section, origin in paving_sections(walk):
        for pts in grade.triangles(section):
            uv = [((x - origin) / 9, (0.675 - y) / 3.6) for x, y in pts]
            face(material, [(x, y, level(x, y)) for x, y in pts], uv=uv)
    # Only expose the edge at planting and the perimeter. The driveway
    # and the two aprons share a continuous triangulated surface.
    outline = shapely.orient_polygons(walk).boundary.difference(driveway.buffer(0.0001))
    for line in shapely.get_parts(outline):
        for (x, y), (u, v) in itertools.pairwise(line.coords):
            cuts = [(s - x) / (u - x) for s in GRADE_BREAKS if min(x, u) < s < max(x, u)]
            cuts += [(s - y) / (v - y) for s in grade.path_y if min(y, v) < s < max(y, v)]
            a = (x, y)
            for t in sorted(set(cuts + [1])):
                b = (x + t * (u - x), y + t * (v - y))
                face(stone, [(*a, -2.18), (*b, -2.18), (*b, level(*b)), (*a, level(*a))], 0.71)
                a = b
    return material
