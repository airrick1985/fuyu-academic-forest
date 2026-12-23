"""Check the rock-face tiles W of the pool and between the plaza and the deck."""

import unittest

import numpy as np
import pond
import shapely
import build  # noqa: F401  fills the meshes
from mesh import faces
from shapely import Polygon


class TileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Upward faces of the tiles themselves, not of the base under the joints.
        tops = [Polygon([q[:2] for q in p]) for p in faces["Rock-face tile"] if len({q[2] for q in p}) == 1]
        cls.cover = shapely.union_all(tops)

    def test_all_three_paths_are_tiled(self):
        for name, area in [("path and stairs", pond.high_path), ("link", shapely.union_all(pond.panels))]:
            self.assertGreater(self.cover.intersection(area).area / area.area, 0.999, name)
        self.assertLess(self.cover.difference(shapely.union_all([pond.high_path, *pond.panels]).buffer(0.001)).area, 1e-6)

    def test_tiles_are_30_by_60(self):
        level = pond.LIFT - 0.20
        run = pond.high_path.intersection(shapely.union_all(pond.courses()))
        for cell in pond.courses():
            piece = cell.intersection(run)
            if piece.area < 1e-3:
                continue
            x, y = piece.minimum_rotated_rectangle.exterior.coords.xy
            sides = sorted(np.hypot(np.diff(x), np.diff(y))[:2])
            # A tapered tile is cut from a whole one, but its box turns with the bend.
            self.assertLess(sides[0], 0.32)
            self.assertLess(sides[1], 0.67)
        self.assertTrue(any(abs(q[2] - level) < 1e-6 for p in faces["Rock-face tile"] for q in p))


if __name__ == "__main__":
    unittest.main()
