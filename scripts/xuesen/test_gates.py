"""Check the grille gates of the exported model against the 4/14 plan, open and shut."""

import json
import struct
import unittest
from pathlib import Path

import gates
import grade
import numpy as np
import shapely
from shapely import box
from test_openings import plan_triangles

LEAVES = {"north": 1.475, "south": 1.475, "walk": 1.40}


def hinges():
    data = (Path(__file__).resolve().parents[2] / "assets/models/xuesen.glb").read_bytes()
    doc = json.loads(data[20 : 20 + struct.unpack_from("<I", data, 12)[0]])
    return {m["name"][10:]: m["extras"] for m in doc["materials"] if m["name"].startswith("Gate leaf")}


class GateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hinge = hinges()
        cls.leaf = {name: next(plan_triangles(f"Gate leaf {name}")) for name in LEAVES}
        cls.metal = next(plan_triangles("Aluminium")).reshape(-1, 3)

    def swung(self, name, part):
        """Plan outline with the leaf turned by a part of its swing, as in the viewer."""
        x, y, _ = self.hinge[name]["gateHinge"]
        a = np.radians(self.hinge[name]["gateSwing"] * part)
        dx, dy = np.moveaxis(self.leaf[name][:, :, :2] - (x, y), 2, 0)
        turned = np.stack((x + dx * np.cos(a) - dy * np.sin(a), y + dx * np.sin(a) + dy * np.cos(a)), axis=2)
        shapes = shapely.polygons(turned)
        return shapely.union_all(shapes[shapely.area(shapes) > 1e-7], grid_size=1e-5)

    def test_open_as_drawn(self):
        for name, bounds in {
            "north": (19.539, 0.544, 21.014, 0.674),
            "south": (19.539, -2.275, 21.014, -2.145),
            "walk": (17.80, 14.075, 18.034, 15.475),  # With the pull on the garden side.
        }.items():
            np.testing.assert_allclose(self.swung(name, 0).bounds, bounds, atol=0.007, err_msg=name)

    def test_shut_leaves_fill_the_openings(self):
        north, south, walk = (self.swung(name, 1).bounds for name in LEAVES)
        self.assertAlmostEqual(north[3], 0.674, delta=0.007)
        self.assertAlmostEqual(south[1], -2.275, delta=0.007)
        self.assertTrue(0.002 < north[1] - south[3] < 0.015)
        np.testing.assert_allclose((walk[0], walk[2]), (16.534, 17.934), atol=0.007)
        # In line with the fixed grilles: frame and 10 cm uprights.
        for leaf in (north, south):
            np.testing.assert_allclose((leaf[0], leaf[2]), (21.014, 21.144), atol=1e-3)

    def test_swing_is_clear(self):
        posts = [box(*p) for p in gates.POSTS] + [box(16.414, 14.045, 16.534, 14.165), box(18.004, 14.045, 18.124, 14.165)]
        for name in LEAVES:
            for part in np.linspace(0, 1, 13):
                for post in posts:
                    self.assertLess(self.swung(name, part).intersection(post).area, 1e-6, (name, part))
            p = self.leaf[name].reshape(-1, 3)
            if name == "walk":
                ground = max(grade.level(x, y) for x, y, _ in p)
            else:
                ground = gates.FLOOR + 0.018  # The grating under the gate.
            self.assertGreater(p[:, 2].min(), ground + 0.02, name)

    def test_posts(self):
        for x0, y0, x1, y1 in gates.POSTS:
            for x, y in [(x0, y0), (x1, y1)]:
                near = self.metal[np.hypot(self.metal[:, 0] - x, self.metal[:, 1] - y) < 0.001]
                self.assertAlmostEqual(near[:, 2].max(), gates.HIGH, delta=0.012)


if __name__ == "__main__":
    unittest.main()
