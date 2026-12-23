"""Compare the GLB pedestrian paving with the March 9 ground-floor plan."""

import unittest

import numpy as np
import shapely
from paving import entry
from pond import rim
from shapely import LineString, Point
from surroundings import driveway
from test_openings import plan_triangles


class PavingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faces = next(plan_triangles("Banded granite"))
        # Resolve the float32 transform at 0.01 mm. Coarser snap rounding
        # can split the acute triangles along the west driveway curve.
        cls.walk = shapely.union_all(shapely.polygons(faces[:, :, :2]), grid_size=0.00001)

    def test_entrance_stone(self):
        # 4/14 plan: the landing and both bays beside the portal, in stone up to the tiles.
        stone = shapely.union_all(shapely.polygons(next(plan_triangles("Entrance stone"))[:, :, :2]), grid_size=0.00001)
        for xy in [(15.4, 0), (16.5, 0), (14.3, -3), (14.3, 3.3), (15.5, -3.5), (15.5, 3.8)]:
            self.assertTrue(stone.covers(Point(xy)), xy)
            self.assertFalse(self.walk.covers(Point(xy)), xy)
        self.assertLess(entry.difference(stone).difference(self.walk.buffer(0.0085)).area, 1e-4)
        lawn = shapely.union_all(shapely.polygons(next(plan_triangles("Lawn"))[:, :, :2]), grid_size=0.00001)
        self.assertLess(lawn.intersection(entry).area, 1e-4)

    def test_landing_is_a_step_of_6_cm(self):
        def heights(name, x, y):
            p = next(plan_triangles(name)).reshape(-1, 3)
            return p[np.hypot(p[:, 0] - x, p[:, 1] - y) < 0.02, 2]

        for x, y in [(15.59, -2.255), (16.54, -1.875), (16.54, 2.025), (15.59, 2.565)]:
            top = heights("Entrance stone", x, y).max()
            self.assertAlmostEqual(top - heights("Banded granite", x, y).max(), 0.06, delta=0.006, msg=(x, y))
        self.assertAlmostEqual(heights("Entrance stone", 16.54, -1.875).max(), 0.006, places=4)  # Level with the sill.
        # Back at the surveyed levels beside the ramp and at the street.
        self.assertAlmostEqual(heights("Banded granite", 16.54, 4.025).max(), -0.60, places=4)
        self.assertAlmostEqual(heights("Banded granite", 40.174, 1.929).max(), 0.006 - 0.9, places=3)

    def test_connected_walk(self):
        parts = sorted(self.walk.geoms, key=lambda p: p.area)
        self.assertEqual(len(parts), 2)
        self.assertTrue(parts[0].covers(Point(8, 20)))
        for xy in [(-22, -12), (-10, -16.5), (0, -15.5), (17, -6), (17, 0), (40, 1.7), (19, 21)]:
            self.assertTrue(parts[1].covers(Point(xy)), xy)
        for zone in [driveway, rim]:
            self.assertTrue(self.walk.disjoint(zone.buffer(-0.001)))

    def test_widths_and_planting_recesses(self):
        for a, b, width in [
            ((15, 7), (20, 7), 1.40),
            ((0, -18), (0, -14), 1.60),
            ((-10, -18), (-10, -14), 1.20),
            ((24, -4), (24, 2), 2.40),
            ((29, -4), (29, 2), 2.40),
            ((39, -5), (39, 3), 5.93),
        ]:
            self.assertAlmostEqual(LineString([a, b]).intersection(self.walk).length, width, delta=0.01)
        for xy in [(24, -2), (29, 0.5), (34, -2.7)]:
            self.assertFalse(self.walk.contains(Point(xy)), xy)


if __name__ == "__main__":
    unittest.main()
