"""Check the exported north frontage against the plan and the requested gate clearances."""

import unittest

import barrier
import numpy as np
from shapely import MultiPoint
from surroundings import driveway, plan
from test_openings import plan_triangles


class FrontageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vertices = {
            name: next(plan_triangles(name)).reshape(-1, 3)
            for name in ("Basalt", "Banded granite", "Site asphalt", "Aluminium", "Barrier cabinet", "Barrier arm right", "Barrier arm left")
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

    def test_barrier(self):
        body = self.vertices["Barrier cabinet"]
        # The amber housing, clear of the lids and of the bearing cap that stands proud of it.
        steel = body[abs(body[:, 2] - barrier.AXIS + 0.095) < 0.001]
        right, left = steel[steel[:, 0] < barrier.MIDDLE], steel[steel[:, 0] > barrier.MIDDLE]
        # The clear width asked for by the client.
        self.assertAlmostEqual(left[:, 0].min() - right[:, 0].max(), 5.34, places=3)
        for p in (right, left):
            self.assertTrue(driveway.covers(MultiPoint(p[:, :2]).envelope))
        arms = [self.vertices[f"Barrier arm {side}"] for side in ("right", "left")]
        self.assertAlmostEqual(arms[1][:, 0].min() - arms[0][:, 0].max(), barrier.GAP, places=3)
        for p in arms:
            # Raised, the arm stays below the canopy at 3.30.
            self.assertLess(barrier.AXIS + np.ptp(p[:, 0]) + 0.1, 3.30)

    def test_pedestrian_gate(self):
        self.assertAlmostEqual(self.top("Banded granite", 17.24, 14.175), -1, places=4)
        a = self.top("Aluminium", 16.54, 14.175)
        b = self.top("Aluminium", 17.94, 14.175)
        self.assertAlmostEqual(a, b, places=4)
        self.assertAlmostEqual(self.top("Aluminium", 17.88, 15.49), 0.84, places=4)


if __name__ == "__main__":
    unittest.main()
