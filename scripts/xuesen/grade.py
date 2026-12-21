"""North frontage. CAD spot levels are centimetres above GL, model Z is relative to 1F."""

import itertools
from functools import lru_cache

import numpy as np
import shapely
from shapely import MultiPoint, Point, box

# 5/21 markp002 points plus intermediate values on 高程標示(不列印圖層).
# Snap the two road marks to the ends of the opening, not the text origins.
# The interior shutter is illustrative. The model stops before the basement.
spots = [
    (9.241, 23.924, -100),
    (20.955, 24.696, -50),
    (9.394, 19.912, -75),
    (20.606, 20.567, -35),
    (9.77, 11.984, -40),
    (1.05, 14.281, -30),
    (-3.572, 15.531, -40),
    (4.373, 20.259, -68),
    (7.174, 16.916, -40),
    (15.344, 14.281, 0),
    (12.71, 14.175, -20),
    (8.39, 15.97, -40),
    (9.76, 17.39, -50),
    (13.86, 17.45, -40),
    (17.94, 17.44, -20),
    (17.68, 19.8, -45),
    (15.71, 20.52, -55),
    (11.16, 20.39, -80),
    (11.04, 22.85, -80),
    (13.6, 22.89, -79.5),
    (15.81, 22.89, -69),
    (18.41, 22.88, -58.5),
    (20.29, 22.87, -48),
]
# Edge constraints from the NE elevation and extensions to the cut limits.
controls = spots + [
    (6.96, 14.175, -35),
    (13.988, 14.175, -7),
    (17.24, 14.175, 0),
    (21.2, 14.175, 0),
    (21.2, 20.57, -35),
    (21.2, 24.8, -50),
    (-8, 12.7, -35),
    (-8, 16.5, -46),
    (-5, 14.175, -35),
    (-5, 18.4, -58),
    (5.01, 18.225, -52),
    (5.5, 5, -96),
    (14.2, 5, -96),
    (5.5, 12, -40),
    (14, 12, -40),
]


# Shift the original -0.91 m lane surface to meet the surveyed frontage.
def road_delta(x):
    return float(np.interp(x, [-14, -6, 9.241, 20.955, 35], [0, -1.09, -1.09, -0.59, 0]))


def planes():
    heights = {(x, y): cm / 100 - 1 for x, y, cm in controls}
    for tri in shapely.delaunay_triangles(MultiPoint(list(heights))).geoms:
        pts = list(tri.exterior.coords)[:3]
        matrix = [[x, y, 1] for x, y in pts]
        yield tri, np.linalg.solve(matrix, [heights[p] for p in pts])


patches, coefficients = zip(*planes())
index = shapely.STRtree(patches)

# East walkway returns to the lobby. Preserve the current threshold and blend
# into the auxiliary contour levels before the pedestrian gate.
path_y = (1.95, 4.025, 7.325, 10.366, 12.445, 14.175)
path_z = (0.006, -0.6, -0.7, -0.8, -0.9, -1.0)


@lru_cache(None)
def level(x, y):
    if y <= 14.175 and (x >= 15.344 or (x >= 14.1 and y < 13.175)):
        return float(np.interp(y, path_y, path_z))
    point = Point(x, y)
    hits = index.query(point, predicate="intersects")
    i = hits[0] if len(hits) else index.nearest(point)
    a, b, c = coefficients[i]
    return float(a * x + b * y + c)


def triangles(shape):
    for t in shapely.constrained_delaunay_triangles(shape).geoms:
        if t.area > 1e-8:
            yield list(shapely.orient_polygons(t).exterior.coords)[:3]


def sections(shape):
    # All finishes intersect the same planes, including road paint and paving.
    for i in sorted(index.query(shape, predicate="intersects")):
        yield shape.intersection(patches[i])


def pavement(shape):
    if shape.is_empty:
        return
    if shape.bounds[1] >= 14.175:
        yield from sections(shape)
    elif shape.bounds[2] > 15.344 and shape.bounds[3] > path_y[0]:
        for a, b in itertools.pairwise((-20, *path_y)):
            yield shape.intersection(box(-40, a, 42, b))
    else:
        yield shape


def road_sections(shape):
    # A common longitudinal grade for the bridge, parapet, road and verge.
    if shape.bounds[2] <= -14 or shape.bounds[0] >= 35:
        yield shape
        return
    for a, b in itertools.pairwise((-1500, -14, -6, 9.241, 20.955, 35, 1500)):
        if a < shape.bounds[2] and b > shape.bounds[0]:
            yield shape.intersection(box(a, -1500, b, 1500))


def field(creek):
    # Grade the shadow receiver outside the model to avoid clipping low roads.
    data = []
    for a, b in [(-1400, 4), (4, 13), (13, 1400)]:
        for patch in road_sections(
            box(-1400, a, 1400, b).difference(creek).difference(box(5.5, 5.2, 14.1, 14.18))
        ):
            for t in triangles(patch):
                for x, y in t:
                    data.extend((x, y, road_delta(x) * min(1, max(0, (y - 4) / 9))))
    return data
