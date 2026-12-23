"""Check the boundary fence against sheet P2-10 of the urban design report."""

import unittest

import fence
import numpy as np
from build import lot
from shapely import Point
from test_openings import plan_triangles

LEGS = [366.47, 736.15, 600.24, 1064.27, 612.88, 858.40, 595.77, 681.76, 128.71, 742.99]


class FenceTest(unittest.TestCase):
    def test_run_follows_the_boundary(self):
        for length, drawn in zip(fence.lengths, LEGS, strict=True):
            self.assertAlmostEqual(length * 100, drawn, delta=0.5)
        self.assertAlmostEqual(fence.total, 63.88, delta=0.01)
        self.assertLess(max(lot.exterior.distance(Point(q)) for q in fence.run.coords[:-1]), 0.002)
        self.assertTrue(lot.buffer(0.005).covers(fence.footprint))

    def test_bay(self):
        self.assertEqual(len(fence.slats), 10)
        gaps = np.diff(fence.slats) - 0.04
        self.assertEqual(sorted(set(np.round(gaps, 2))), [0.08, 0.24])
        self.assertTrue(all(fence.POST < s < fence.BAY - 0.04 for s in fence.slats))

    def test_steps_down_with_the_ground(self):
        tops = [fence.crest(i) for i in range(len(fence.posts))]
        self.assertEqual(tops, sorted(tops, reverse=True))
        self.assertAlmostEqual(tops[0], 0.625)

    def test_plants_stand_back(self):
        for s in np.linspace(0.5, fence.total - 0.5, 90):
            x, y = fence.behind(*fence.at(s, 0.05))
            self.assertGreater(fence.run.distance(Point(x, y)), 0.54)
            self.assertTrue(lot.contains(Point(x, y)))

    def test_model_has_the_kerb(self):
        tiles = next(plan_triangles("Graphite tile"))
        for s in (3.0, 12.0, 30.0, 45.0):
            q = fence.at(s, 0.07)
            top = fence.crest(int(s / fence.BAY))
            near = np.hypot(*(tiles[:, :, :2] - q).transpose(2, 0, 1)).min(axis=1) < 3
            self.assertLess(abs(tiles[near][:, :, 2] - top).min(), 0.002)


if __name__ == "__main__":
    unittest.main()
