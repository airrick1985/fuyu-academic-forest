"""Check the drain covers against the ground, the fence and the planting."""

import unittest

import drains
import fence
import numpy as np
from build import lot, shrub_bases
from mesh import faces
from shapely import Point


class DrainTest(unittest.TestCase):
    def test_covers_stand_inside_the_boundary(self):
        self.assertEqual(len(drains.pits), 20)
        for pit in drains.pits:
            cover = drains.square(pit)
            self.assertTrue(lot.covers(cover), pit)
            self.assertTrue(cover.disjoint(fence.footprint), pit)

    def test_covers_lie_on_the_ground(self):
        points = np.array([q[:3] for poly in faces["Drain covers"] for q in poly])
        for pit in drains.pits:
            with self.subTest(pit=pit):
                near = points[np.hypot(*(points[:, :2] - pit[:2]).T) < 0.45]
                over = np.array([z - drains.ground(x, y) for x, y, z in near])
                tops = over[over > 0]
                # Nowhere proud of the ground by more than 35 mm, and skirted down into it.
                self.assertGreater(max(tops), 0.012, pit)
                self.assertLess(max(tops), 0.035, pit)
                self.assertLess(min(over), -0.03, pit)

    def test_planting_leaves_the_covers_open(self):
        self.assertGreater(min(drains.covers.distance(Point(s[:2])) for s in shrub_bases), 0.149)


if __name__ == "__main__":
    unittest.main()
