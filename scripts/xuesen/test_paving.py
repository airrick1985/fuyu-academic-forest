"""Compare the GLB pedestrian paving with the March 9 ground-floor plan."""

import unittest

import shapely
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

    def test_connected_walk(self):
        parts = sorted(self.walk.geoms, key=lambda p: p.area)
        self.assertEqual(len(parts), 2)
        self.assertTrue(parts[0].covers(Point(8, 20)))
        for xy in [(-22, -12), (-10, -16.5), (0, -15.5), (17, -6), (15.4, 0), (40, 1.7), (19, 21)]:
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
