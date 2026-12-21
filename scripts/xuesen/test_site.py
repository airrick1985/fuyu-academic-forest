"""Run python3 -B scripts/xuesen/test_site.py after changing the 1F or survey curves."""

import unittest

from shapely import LineString, Point
from surroundings import creek, drain, driveway, near, north, plan, road


class SiteTest(unittest.TestCase):
    def test_planned_widths(self):
        for a, b, expected in [((14, 21), (14, 33), 6), ((37, 0), (56, 0), 12), ((37, -11), (58, -11), 12)]:
            self.assertAlmostEqual(LineString([a, b]).intersection(road).length, expected, delta=0.04)

    def test_entrances(self):
        self.assertTrue(road.touches(driveway))
        self.assertTrue(driveway.covers(Point(10, 16)))
        self.assertTrue(driveway.covers(Point(13.1, 23)))
        self.assertTrue(road.covers(Point(40.5, -1)))
        self.assertFalse(drain.intersects(driveway))

    def test_bridge(self):
        crossing = road.intersection(creek)
        self.assertEqual(crossing.geom_type, "Polygon")
        self.assertGreater(crossing.area, 100)
        self.assertLess(crossing.area, 120)
        self.assertFalse(driveway.intersects(creek))
        for side in (near, north):
            self.assertEqual(side.intersection(creek).geom_type, "LineString")

    def test_drain(self):
        length = LineString(plan["street_south"]).length
        self.assertAlmostEqual(drain.area / length, 0.80, delta=0.002)


if __name__ == "__main__":
    unittest.main()
