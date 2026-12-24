"""Check the planting: schedule, sizes, clear height over the paths and free ground."""

import json
import unittest
from pathlib import Path

import build
import drains
import gates
import landscape
import numpy as np
import paving
import shapely
from mesh import plants
from shapely import Point

SHRUBS = tuple("Planting " + name for name, _, _ in landscape.shrubs.values())
HEDGE = "Planting " + landscape.YEW


def placed(plant):
    points = plant.form[0]
    for foot, turn, size, _ in plant.places:
        x, y, z = foot
        p = points * size
        c, s = np.cos(turn), np.sin(turn)
        yield np.column_stack((x + c * p[:, 0] - s * p[:, 1], y + s * p[:, 0] + c * p[:, 1], z + p[:, 2])), foot


def of(name):
    found = [item for plant in plants if plant.material.startswith(name) for item in placed(plant)]
    assert found, name
    return found


def trees():
    for i, (label, _, height, _, clear, *_) in enumerate(landscape.species, 1):
        for points, foot in of(f"T{i} "):
            yield label, height, clear, points, foot


class FloraTest(unittest.TestCase):
    def test_trees_stand_on_the_centres_of_the_schedule(self):
        sites = json.loads((Path(__file__).parent / "trees.json").read_text())
        for i, (label, count, *_) in enumerate(landscape.species, 1):
            feet = sorted(foot[:2] for _, foot in of(f"T{i} "))
            self.assertEqual(len(feet), count, label)
            self.assertLess(np.abs(np.array(feet) - sorted(map(tuple, sites[f"T{i}"]))).max(), 1e-6, label)
        self.assertEqual(len(of("Bark")), sum(s[1] for s in landscape.species))

    def test_trees_have_the_size_of_the_views_and_clear_the_head(self):
        for label, height, clear, points, (_, _, z) in trees():
            tall = points[:, 2].max() - z
            self.assertTrue(0.86 * height < tall < 1.14 * height, (label, height, tall))
            self.assertGreater(points[:, 2].min() - z, 0.95 * 0.96 * clear - 0.01, label)

    def test_nobody_walks_into_leaves(self):
        for label, _, _, points, (_, _, z) in trees():
            p = points[points[:, 2] - z < 1.85]
            over = shapely.contains_xy(build.walk, p[:, 0], p[:, 1]).sum()
            self.assertLess(over, 12, (label, z, over))

    def test_crowns_and_hedges_stay_out_of_the_building(self):
        ground, above = build.podium | build.columns, build.band | build.podium | build.columns
        for name, points in [(label, p) for label, *_, p, _ in trees()] + [(HEDGE, p) for p, _ in of(HEDGE)]:
            for solid, low, high in ((ground, -2, 3.3), (above, 3.3, 9)):
                p = points[(points[:, 2] > low) & (points[:, 2] < high)]
                inside = shapely.contains_xy(solid.buffer(-0.02), p[:, 0], p[:, 1])
                self.assertFalse(inside.any(), (name, p[inside][:3].tolist()))

    def test_hedge_is_level_with_the_grilles(self):
        tops = [points[:, 2].max() - z for points, (_, _, z) in of(HEDGE)]
        self.assertTrue(2.1 < min(tops) and max(tops) < 3.1, (min(tops), max(tops)))

    def test_no_shrub_on_the_walk_the_pits_or_in_the_gates(self):
        closed = {
            "walk": build.walk,
            "pit": drains.covers,
            "gate": gates.footprint,
            "entrance stone": paving.entry,
            "building": build.podium,
        }
        for name in (*SHRUBS, HEDGE):
            for _, (x, y, _) in of(name):
                for what, area in closed.items():
                    self.assertFalse(area.contains(Point(x, y)), (name, what, x, y))

    def test_planting_stays_light(self):
        # The model has to turn smoothly on a tablet.
        for plant in plants:
            limit = 1300 if plant.material.startswith(("T", "Bark")) else 230
            self.assertLessEqual(len(plant.form[-1]) // 3, limit, plant.material)
        self.assertLess(sum(len(p.form[-1]) // 3 * len(p.places) for p in plants), 260_000)
        self.assertLess(len(plants), 100)


if __name__ == "__main__":
    unittest.main()
