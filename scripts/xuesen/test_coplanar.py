"""Find faces that would flicker: two finishes in one plane, both open to view."""

import itertools
import unittest

import build  # noqa: F401  fills the meshes
import numpy as np
import shapely
from mesh import faces, trim_overlaps

GAP = 0.0015  # Closer than this, the depth buffer cannot tell two faces apart.
GROUND = -0.9
LEAVES = ("Bark", "Planting", "T")


def triangles():
    points, names, shades = [], [], []
    for name, polys in trim_overlaps(faces).items():
        if name.startswith(LEAVES):
            continue
        for poly in polys:
            p = np.array(poly, float)
            for i in range(1, len(p) - 1):
                tri = p[[0, i, i + 1]]
                points.append(tri[:, :3])
                names.append(name)
                shades.append(tri[:, 5:8].mean())
    points = np.array(points)
    normals = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    size = np.linalg.norm(normals, axis=1)
    keep = size > 2e-4
    return points[keep], normals[keep] / size[keep, None], np.array(names)[keep], np.array(shades)[keep]


class CoplanarTest(unittest.TestCase):
    def test_no_two_finishes_share_an_open_plane(self):
        points, normals, names, shades = triangles()
        found = {}
        for axis, sign in itertools.product(range(3), (1, -1)):
            uv = [i for i in range(3) if i != axis]
            level = (normals[:, axis] * sign > 0.99999) & (points[:, :, 2].max(1) > GROUND)
            p, name, shade = points[level], names[level], shades[level]
            height = p[:, :, axis].mean(1)
            outline = shapely.polygons(p[:, :, uv])
            i, j = shapely.STRtree(outline).query(outline, predicate="intersects")
            pick = (i < j) & (abs(height[i] - height[j]) < GAP) & ((name[i] != name[j]) | (abs(shade[i] - shade[j]) > 0.04))
            i, j = i[pick], j[pick]
            overlap = shapely.intersection(outline[i], outline[j])
            pick = shapely.area(overlap) > 1e-3
            i, j, overlap = i[pick], j[pick], overlap[pick]
            if not len(i):
                continue
            # Look out from the overlap. It is hidden if a facing surface lies on it,
            # or if the first surface out there is seen from behind.
            spot = shapely.get_coordinates(shapely.point_on_surface(overlap))
            other = abs(normals[:, axis]) > 1e-3
            q, n = points[other], normals[other]
            a, b = shapely.STRtree(shapely.polygons(q[:, :, uv])).query(shapely.points(spot), predicate="intersects")
            slope = ((spot[a] - q[b, 0][:, uv]) * n[b][:, uv]).sum(1) / n[b, axis]
            out = (q[b, 0, axis] - slope) * sign - np.maximum(height[i] * sign, height[j] * sign)[a]
            behind = n[b, axis] * sign > 0
            nearest = np.full(len(i), np.inf)
            hidden = np.zeros(len(i), bool)
            hidden[a[(abs(out) < 0.0031) & ~behind]] = True
            for k in np.argsort(out):
                if out[k] > 0.0031 and nearest[a[k]] == np.inf:
                    nearest[a[k]] = out[k]
                    hidden[a[k]] |= behind[k] or out[k] < 0.012
            for k in np.nonzero(~hidden)[0]:
                key = ("xyz"[axis], sign, *sorted((name[i[k]], name[j[k]])), round(float(height[i[k]]), 2))
                found[key] = found.get(key, 0) + overlap[k].area
        # Slivers and the underside of a parapet over the stair well.
        self.assertEqual({k: round(v, 2) for k, v in found.items() if v > 0.10 and k[:2] != ("z", -1)}, {})


if __name__ == "__main__":
    unittest.main()
