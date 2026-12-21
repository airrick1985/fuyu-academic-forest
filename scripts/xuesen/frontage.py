"""Service wing, side gate and north apron, plan coordinates in metres."""

import itertools

import grade
import shapely
from mesh import face, materials, prism
from shapely import Polygon, box

# 5/21 floor plan, including the two oblique wall runs and SD2 side door.
service = Polygon(
    [
        (-4.6125, 13.175),
        (6.9625, 13.175),
        (6.9625, 18.225),
        (5.0125, 18.225),
        (0.647, 17.075),
        (-2.555, 15.325),
        (-3.433, 14.846),
        (-4.6125, 14.175),
    ]
)
low = box(-7.65, 13.175, 21.1, 26).union(box(5.5, 5.2, 14.1, 14.18)).union(box(14, 1.95, 21, 14.18))


def surface(m, shape, lift=0, bottom=None):
    scale = materials[m][1]
    pieces = grade.sections(shape) if shape.bounds[1] >= 5 and shape.bounds[0] < 14 else grade.pavement(shape)
    for piece in pieces:
        for pts in grade.triangles(piece):
            uv = [(x / scale, y / scale) for x, y in pts] if scale else None
            face(m, [(x, y, grade.level(x, y) + lift) for x, y in pts], uv=uv)
    if bottom is not None:
        for p in shapely.get_parts(shapely.orient_polygons(shape)):
            if p.area < 1e-7:
                continue
            for ring in [p.exterior, *p.interiors]:
                for a, b in itertools.pairwise(ring.segmentize(0.65).coords):
                    face(
                        m,
                        [
                            (*a, bottom),
                            (*b, bottom),
                            (*b, grade.level(*b) + lift),
                            (*a, grade.level(*a) + lift),
                        ],
                        0.68,
                    )


def wing(B, wall, stone, roof, white, black, dark):
    prism(white, service, -2.18, 4.20, underside=False)
    prism(roof, service.buffer(-0.03, join_style=2), 4.20, 4.216, underside=False)
    B(wall, -3.9375, 5.6, 4.15, 13.18, -1.99, 4.2)
    B(white, 6.9625, 7.8875, 13.7, 18.225, 3.95, 4.20)
    # Door on the short return faces the driveway. Keep the creek-facing
    # tiled wall uninterrupted all the way down to the service landing.
    B(dark, 6.963, 6.98, 15.975, 17.975, -1.48, 1.14)
    for i in range(24):
        z = -1.46 + i * 0.105
        B(black, 6.98, 7.0, 16.02, 17.93, z, z + 0.098)
    # The pedestrian service door is in the diagonal wall.
    for x, y, u, v, z, h, m in [
        (-2.55, 15.34, -3.43, 14.86, -1.41, 1.02, dark),
        (-2.59, 15.33, -3.4, 14.89, -1.38, 0.97, black),
    ]:
        face(m, [(x, y, z), (u, v, z), (u, v, h), (x, y, h)])
    # Exterior pull on the service door.
    B(black, -3.316, -3.283, 14.94, 15.012, -0.58, -0.19)
    # First drop onto the upper landing is modelled with the garden path.
    # Three risers in each flight and the intermediate landing complete DN8.
    edges = [
        ((-7.6724,14.7207),(-6.7601,13.6047)),
        ((-7.4137,14.8782),(-6.5275,13.7948)),
        ((-7.1444,15.0228),(-6.295,13.9849)),
        ((-6.8751,15.1674),(-6.0625,14.175)),
    ]
    for i, ((a,b),(c,d)) in enumerate(itertools.pairwise(edges)):
        prism(stone,Polygon([a,b,d,c]),-2.18,-.50-.15*i,underside=False)
    prism(stone,Polygon([*edges[-1],(-4.6125,14.175),(-5.4072,15.6297),(-6.5235,15.3561)]),
        -2.18,-.95,underside=False)
    edges = [
        ((-5.4072,15.6297),(-4.6125,14.175)),
        ((-5.1057,15.7036),(-4.3517,14.3233)),
        ((-4.8043,15.7775),(-4.0909,14.4716)),
        ((-4.354,15.839),(-3.722,14.682)),
    ]
    for i, ((a,b),(c,d)) in enumerate(itertools.pairwise(edges)):
        prism(stone,Polygon([a,b,d,c]),-2.18,-1.10-.15*i,underside=False)


def gate(B, black, dark, copper):
    # 4/14 second-stage plan: open 1.40 m leaf, hinge on the high-X side,
    # fixed panels between the corner pier and the eastern boundary fence.
    z = grade.level(17.24, 14.175)
    for x in (16.48, 18.0):
        B(black, x - 0.06, x + 0.06, 14.055, 14.175, z - 0.09, z + 1.88)
    for a, b in [(15.2375, 16.42), (18.06, 20.73)]:
        for h in (0.16, 1.63):
            B(black, a, b, 14.055, 14.10, z + h, z + h + 0.068)
        n = round((b - a) / 0.116)
        for i in range(n):
            x = a + (i + 0.5) * (b - a) / n
            B(black, x - 0.017, x + 0.017, 14.10, 14.18 if i % 3 else 14.21, z + 0.025, z + 1.82)
    for y in (14.095, 15.43):
        B(black, 17.88, 17.94, y, y + 0.06, z + 0.045, z + 1.84)
    for h in (0.045, 1.765):
        B(black, 17.88, 17.94, 14.15, 15.43, z + h, z + h + 0.075)
    for i in range(11):
        y = 14.22 + 0.114 * i
        B(black, 17.93, 18.035 if i % 3 else 18.06, y, y + 0.032, z + 0.12, z + 1.765)
    for h in (0.21, 1.47):
        B(dark, 17.91, 17.98, 14.142, 14.20, z + h, z + h + 0.13)
    for h in (0.77, 1.07):
        B(copper, 17.793, 17.89, 15.337, 15.375, z + h, z + h + 0.035)
    B(copper, 17.77, 17.8, 15.335, 15.378, z + 0.71, z + 1.17)
    surface(dark, box(16.54, 13.975, 17.94, 14.17), 0.004)
    for i in range(22):
        x = 16.55 + i * 0.064
        surface(black, box(x, 13.98, x + 0.031, 14.165), 0.009)
