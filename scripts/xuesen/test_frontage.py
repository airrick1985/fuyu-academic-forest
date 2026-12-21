"""Check the exported north frontage against the plan and the requested gate clearances."""

import unittest

import numpy as np
from shapely import box
from surroundings import driveway, plan
from test_openings import plan_triangles


class FrontageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vertices = {
            name: next(plan_triangles(name)).reshape(-1, 3)
            for name in ("Basalt", "Banded granite", "Site asphalt", "Champagne bronze", "Aluminium")
        }

    def top(self, material, x, y):
        p = self.vertices[material]
        heights = p[np.hypot(p[:, 0] - x, p[:, 1] - y) < 0.001, 2]
        self.assertTrue(heights.size, (material, x, y))
        return heights.max()

    def test_apron(self):
        # Heights here are relative to 1F. GL is one metre lower.
        for x, y, z in [(9.241, 23.924, -2.0), (20.955, 24.696, -1.5)]:
            for m in ("Basalt", "Banded granite", "Site asphalt"):
                self.assertAlmostEqual(self.top(m, x, y), z, places=4)
        for x, y in plan["drive_left"] + plan["drive_right"]:
            self.assertAlmostEqual(self.top("Basalt", x, y), self.top("Banded granite", x, y), delta=0.001)
        self.assertAlmostEqual(self.top("Banded granite", 9.394, 19.912), -1.75, places=4)
        self.assertAlmostEqual(self.top("Basalt", 9.77, 11.984), -1.40, places=4)

    def test_barrier_clearance(self):
        p = self.vertices["Champagne bronze"]
        ends = np.unique(p[(p[:, 2] < -0.3) & (abs(p[:, 1] - 15.41) < 0.001), 0].round(3))
        np.testing.assert_allclose(ends, [8, 8.35, 13.69, 14.04])
        self.assertAlmostEqual(ends[2] - ends[1], 5.34, places=3)
        for x in (ends[0], ends[2]):
            self.assertTrue(driveway.covers(box(x, 14.48, x + 0.35, 15.41)))

    def test_pedestrian_gate(self):
        self.assertAlmostEqual(self.top("Banded granite", 17.24, 14.175), -1, places=4)
        a = self.top("Aluminium", 16.54, 14.175)
        b = self.top("Aluminium", 17.94, 14.175)
        self.assertAlmostEqual(a, b, places=4)
        self.assertAlmostEqual(self.top("Aluminium", 17.88, 15.49), 0.84, places=4)


if __name__ == "__main__":
    unittest.main()
