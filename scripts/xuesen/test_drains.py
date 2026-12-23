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

    def test_channels_lie_on_the_paving(self):
        points = np.array([q[:3] for poly in faces["Drain covers"] for q in poly])
        for x0, y0, x1, y1 in drains.channels:
            with self.subTest(channel=(x0, y0)):
                x, y = points[:, 0], points[:, 1]
                near = points[(x > x0 - 1e-6) & (x < x1 + 1e-6) & (y > y0 - 1e-6) & (y < y1 + 1e-6)]
                self.assertAlmostEqual(np.ptp(near[:, 0]), x1 - x0, places=6)
                self.assertAlmostEqual(np.ptp(near[:, 1]), y1 - y0, places=6)
                over = [z - drains.ground(x, y) for x, y, z in near]
                self.assertGreater(min(over), -0.0005)
                self.assertTrue(0.016 < max(over) < 0.030, max(over))

    def test_planting_leaves_the_covers_open(self):
        self.assertGreater(min(drains.covers.distance(Point(s[:2])) for s in shrub_bases), 0.149)


if __name__ == "__main__":
    unittest.main()
