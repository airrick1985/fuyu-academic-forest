"""Check the exported GLB against the 5/21 plan, including the soffits and roof."""

import json
import struct
import unittest
from pathlib import Path

import numpy as np
import shapely


def plan_triangles(name=None):
    data = (Path(__file__).resolve().parents[2] / "assets/models/xuesen.glb").read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])

    def read(index, width):
        attr = doc["accessors"][index]
        view = doc["bufferViews"][attr["bufferView"]]
        offset = 28 + size + view["byteOffset"] + attr.get("byteOffset", 0)
        dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[attr["componentType"]]
        return np.frombuffer(data, dtype, attr["count"] * width, offset)

    # Invert the map bearing and 1F datum used in mesh.save.
    angle = np.radians(122.68)
    s, c = np.sin(angle), np.cos(angle)
    for node in doc["nodes"]:
        mesh = doc["meshes"][node["mesh"]]
        if name is not None and mesh["name"] != name:
            continue
        # Plants are drawn once and placed many times. The turns are all about Y.
        each = node.get("extensions", {}).get("EXT_mesh_gpu_instancing", {}).get("attributes")
        for primitive in mesh["primitives"]:
            local = read(primitive["attributes"]["POSITION"], 3).reshape(-1, 3)
            if each:
                feet, sizes = (read(each[k], 3).reshape(-1, 3) for k in ("TRANSLATION", "SCALE"))
                turn = 2 * np.arctan2(*read(each["ROTATION"], 4).reshape(-1, 4)[:, [1, 3]].T)
                u, v, w = (local[None] * sizes[:, None]).transpose(2, 0, 1)
                cos, sin = np.cos(turn)[:, None], np.sin(turn)[:, None]
                placed = np.stack((u * cos + w * sin, v, w * cos - u * sin), 2) + feet[:, None]
            else:
                placed = local[None]
            for points in placed:
                x, z, y = points.T
                points = np.column_stack((s * x - c * y, -c * x - s * y, z - 1))
                yield points[read(primitive["indices"], 1)].reshape(-1, 3, 3)


class OpeningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        triangles = np.concatenate(list(plan_triangles()))
        cls.low = triangles[:, :, 2].min(axis=1)
        cls.high = triangles[:, :, 2].max(axis=1)
        cls.plan = shapely.convex_hull(shapely.polygons(triangles[:, :, :2]))
        cls.index = shapely.STRtree(cls.plan)

    def check_clear(self, area, bottom, top):
        # Allow 1 mm at the perimeter for the GLB's float32 positions.
        hits = self.index.query(area.buffer(-0.001, join_style=2), predicate="intersects")
        blocked = hits[(self.high[hits] > bottom + 0.001) & (self.low[hits] < top - 0.001)]
        self.assertFalse(len(blocked), f"{area.bounds} blocked at {np.unique(self.low[blocked])}")

    def test_garage_header(self):
        panel = next(plan_triangles("Garage sign")).reshape(-1, 3)
        np.testing.assert_allclose(panel.min(axis=0), [9.0045, 15.366, 3.40], atol=1e-5)
        np.testing.assert_allclose(panel.max(axis=0), [13.0045, 15.366, 4.10], atol=1e-5)

        # Each blade has two front triangles. Check their positions and the canopy step.
        blades = next(plan_triangles("Bronze blades"))
        front = blades[np.isclose(blades[:, :, 1], 15.37).all(axis=1)]
        edges = front.max(axis=1)[:, [0, 2]]
        expected = [(x - i * 0.10, top) for x, n, top in
                    [(14.5875, 15, 4.20), (8.8875, 10, 4.20), (7.8875, 10, 3.95)] for i in range(n)]
        np.testing.assert_allclose(sorted(edges.tolist()), sorted(expected * 2), atol=1e-5)

    def test_front_shafts(self):
        box = shapely.box
        # Above the 8.58 m lobby portal, then through the wider roof openings.
        for roof, lo, hi in [(False, 8.6, 45.48), (True, 45.48, 54)]:
            front = 14.3375 if roof else 14.2375
            left = box(11.5125, -4.175, front, -1.8) - box(14.2375, -4.175, 15, -3.725)
            self.check_clear(left, lo, hi)
            self.check_clear(box(13.3875, -0.90 if roof else -0.95, front, 1.5), lo, hi)
            right = box(13.3875, 1.90, front, 4.275) - box(13.9875, 4.025, 15, 4.275)
            self.check_clear(right, lo, hi)

    def test_service_shafts(self):
        for bounds in [
            (-2.6875, -12.35, -0.8525, -10.725),
            (-5.3875, -13.175, -3.9375, -12.035),
            (-7.6375, 2.88, -6.2875, 4.275),
            (-7.6375, -13.175, -6.2875, -11.88),
            (-3.2125, 5.175, -1.9175, 6.525),
            (12.8425, 5.175, 14.2375, 6.525),
            (12.0225, -6.425, 14.5375, -5.075),
        ]:
            self.check_clear(shapely.box(*bounds), 7.5, 54)

    def test_terrace_and_front_beams_remain(self):
        for x, y in [(12.8, -3), (13.8, 0), (13.8, 3)]:
            terrace = self.index.query(shapely.Point(x, y), predicate="intersects")
            self.assertTrue(np.any(np.isclose(self.high[terrace], 7.425)))
            beam = self.index.query(shapely.Point(14.55, y), predicate="intersects")
            for z in [10.6, 13.8, 17, 20.2, 23.4, 26.6, 29.8, 33, 36.3, 39.6, 42.9]:
                # A3's kerb is 5 cm high. Beside it the beam is level with the floor.
                self.assertTrue(np.any(np.isclose(self.high[beam], z + (0.05 if y == 0 else 0))))

    def test_edge_beams_level(self):
        """Elevations B301-B304: every tile beam is 80 cm deep from the floor, on all sides."""
        tile = np.concatenate([t for name in ("Fluted spandrel", "Graphite tile") for t in plan_triangles(name)])
        low, high = tile[:, :, 2].min(axis=1), tile[:, :, 2].max(axis=1)
        # Plan axis, outer face on 4F-13F and 14F-R1F (5/21 plan 梁線), a point along the beam.
        for axis, face, upper, spots in [
            (0, 15.2375, 15.2375, [-8.5]),
            (0, 14.8375, 14.9375, [-2.9, 3, 8.5, 11]),
            (1, 13.775, 13.875, [-2, 0.3, 10.6, 13]),
            (0, -14.8875, -14.9875, [-12, -9.5, 0.5, 3]),
            (1, -13.875, -13.875, [-12, -9.3]),
            (1, -12.95, -13.05, [9.5, 13]),
            (1, 4.875, 4.975, [-12, -9.3]),
            (0, -3.9125, -3.9125, [8.5, 11]),
            # Behind the tall screens
            (0, 15.19, 15.19, [-6.5]),
            (0, 15.01, 15.01, [6]),
            (1, 4.875, 4.975, [-6.5]),
            (0, -3.912, -3.912, [6]),
            (1, -14, -14, [-6.7]),
        ]:
            for z in [10.6, 13.8, 17, 20.2, 23.4, 26.6, 29.8, 33, 36.3, 39.6, 42.9, 46.2]:
                d = upper if z >= 42.9 else face
                flat = np.isclose(tile[:, :, axis], d, atol=1e-3).all(axis=1)
                along = tile[:, :, 1 - axis]
                for u in spots:
                    if z == 46.2 and axis == 0 and u in (-2.9, 3):
                        continue  # Grey metal on R1F
                    here = flat & (along.min(axis=1) <= u) & (along.max(axis=1) >= u) & (low < z) & (high > z - 0.8)
                    self.assertTrue(here.any(), (axis, d, u, z))
                    np.testing.assert_allclose([low[here].min(), high[here].max()], [z - 0.8, z], atol=1e-3)

    def test_screens_have_no_rails(self):
        """Nothing passes the blades between 3F and the roof: no rails, no slab edges."""
        lying = np.concatenate([t for name in ("Aluminium", "Reveals", "Crown uplight") for t in plan_triangles(name)])
        low, high = lying.min(axis=1), lying.max(axis=1)
        for x0, x1, y0, y1 in [
            (15.02, 15.4, -7.1, -4.85),
            (15.02, 15.2, 5.1, 7.4),
            (-7.85, -5.6, 4.89, 5.2),
            (-4.2, -3.93, 5.3, 7.35),
            (-7.85, -5.6, -14.2, -14.01),
        ]:
            inside = (low[:, 0] < x1) & (high[:, 0] > x0) & (low[:, 1] < y1) & (high[:, 1] > y0)
            inside &= (low[:, 2] > 7.5) & (high[:, 2] < 46.1)
            self.assertFalse(inside.any(), np.unique(low[inside].round(3), axis=0)[:4])

    def test_portal_piers_and_fins(self):
        """3/20 SE elevation: stone piers, three fins a side up to 3F, bronze columns from the 3F ledge."""

        def spans(name, d, bottom, top):
            tris = next(plan_triangles(name))
            low, high = tris[:, :, 2].min(axis=1), tris[:, :, 2].max(axis=1)
            front = np.isclose(tris[:, :, 0], d, atol=1e-3).all(axis=1) & np.isclose(low, bottom, atol=1e-3)
            u = tris[front & np.isclose(high, top, atol=1e-3)][:, :, 1]
            return sorted({(round(float(a), 3), round(float(b), 3)) for a, b in zip(u.min(axis=1), u.max(axis=1))})

        self.assertEqual(spans("Lobby marble", 15.5875, 7.40, 8.55), [(-7.875, -7.075), (7.325, 8.125)])
        fins = [(u - 0.1, u + 0.1) for u in (-6.69, -5.99, -5.29, 5.59, 6.29, 6.99)]
        np.testing.assert_allclose(spans("Bronze blades", 15.4875, -0.60, 7.40), fins, atol=2e-3)
        self.assertEqual(spans("Champagne bronze", 15.3875, 6.90, 46.2), [(-9.65, -9.2)])
        self.assertEqual(spans("Champagne bronze", 15.1875, 6.90, 46.2), [(9.05, 9.5)])

    def test_roof_heights(self):
        """B301-B304: the corner piers end at 48.80, the bronze columns at 50.70, the piers by the screens at 53.70."""
        ivory = next(plan_triangles("Ivory ceramic"))
        top = ivory[:, :, 2].max(axis=1)
        plan = shapely.STRtree(shapely.convex_hull(shapely.polygons(ivory[:, :, :2])))
        for name, x, y in [("E", 14.6, 13), ("S", 14.7, -12), ("W", -14, -13.6), ("N", -14, 4.6), ("N wing", -3.7, 13), ("SW", -3.3, -13.8)]:
            here = plan.query(shapely.Point(x, y), predicate="intersects")
            self.assertAlmostEqual(float(top[here].max()), 48.80, places=3, msg=name)
        self.assertAlmostEqual(float(top.max()), 53.70, places=3)
        self.assertAlmostEqual(float(next(plan_triangles("Champagne bronze"))[:, :, 2].max()), 50.70, places=3)

    def test_grey_piers_and_light_corner(self):
        """B303, B304: grey tile beside the light wells. The band on the corner pier by the service wing is light."""
        for y0, y1 in [(4.27, 5.23), (-14.23, -13.27)]:
            for name, there in [("Champagne bronze", False), ("Graphite flute", True)]:
                found = False
                for t in plan_triangles(name):
                    x, y, _ = t.mean(axis=1).T
                    found |= bool(((x > -5.56) & (x < -5.08) & (y > y0) & (y < y1)).any())
                self.assertEqual(found, there, (name, y0))
        for name, there in [("Reveals", False), ("Ivory ceramic", True)]:
            faces = np.concatenate([t.mean(axis=1) for t in plan_triangles(name)])
            x, y, z = faces.T
            self.assertEqual(bool(((abs(x + 4.6125) < 0.05) & (y > 11.8) & (y < 14.17) & (z > 3.4) & (z < 4.2)).any()), there, name)

    def test_wood_tone_column_by_the_light_well(self):
        """B303: the column between the light well and A6's blades has the wood-tone tile, from 2F to 50.70."""
        for name, there in [("Champagne bronze", True), ("Ivory ceramic", False)]:
            faces = np.concatenate([t for t in plan_triangles(name)])
            x, y, _ = faces.mean(axis=1).T
            here = faces[(x > -1.31) & (x < -0.84) & (y > -13.31) & (y < -12.79)]
            self.assertEqual(len(here) > 0, there, name)
            if there:
                np.testing.assert_allclose([here[:, :, 2].min(), here[:, :, 2].max()], [4.20, 50.70], atol=2e-3)

    def test_stair_pier_over_the_roof(self):
        """R1F, R2F and 2F-14F plans: C2 keeps its full casing up to 48.80 and the stair wall reaches it."""
        ivory = np.concatenate(list(plan_triangles("Ivory ceramic")))
        x, y, z = ivory.mean(axis=1).T
        here = ivory[(x > -3.95) & (x < -2.67) & (y > -14.29) & (y < -12.34)]
        level = np.ptp(here[:, :, 2], axis=1) < 1e-4
        # As wide at the top as at the roof, so there is no ledge at 46.20.
        top = shapely.union_all(shapely.polygons(here[level & (here[:, 0, 2] > 48.7)][:, :, :2]))
        self.assertAlmostEqual(top.area, 1.25 * 1.925, places=2)
        tile = np.concatenate(list(plan_triangles("Graphite tile")))
        x, y, _ = tile.mean(axis=1).T
        for face in (-3.2875, -3.1375):
            wall = tile[(abs(x - face) < 2e-3) & (np.ptp(tile[:, :, 0], axis=1) < 1e-3) & (y < -10.6) & (y > -12.35)]
            np.testing.assert_allclose(wall[:, :, 1].min(), -12.35, atol=2e-3)

    def test_crowns_have_no_rails(self):
        """B301-B304: between the uprights over the roof lie the top beam and, on SE only, two thin rods."""
        lying = np.concatenate([t for name in ("Aluminium", "Crown uplight", "Bronze blades", "Graphite flute")
                                for t in plan_triangles(name)])
        level = np.ptp(lying[:, :, 2], axis=1) < 1e-4
        x, y, z = lying[level].mean(axis=1).T
        roof = (z > 47.75) & (z < 53.1)
        for name, crown, rods in [
            ("SE", (x > 14.42) & (y > -3.7) & (y < 4), {49.49, 49.55}),
            ("NE", (y > 13.2) & (x > 2.8) & (x < 8.1), set()),
            ("NW", (x < -14.3) & (y > -8.3) & (y < -2.9), set()),
            ("SW", (y < -12.4) & (x > 2.8) & (x < 8.2), set()),
        ]:
            self.assertEqual({round(float(v), 2) for v in z[roof & crown]}, rods, name)

    def test_light_wells_are_tiled(self):
        """From above, every floor in the light wells and shafts is graphite tile, 4F to 14F."""
        faces = {}
        for name in ("Graphite tile", "Aluminium", "Reveals", "Fluted spandrel"):
            t = next(plan_triangles(name))
            flat = (np.ptp(t[:, :, 2], axis=1) < 1e-4) & (np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2] > 1e-7)
            faces[name] = (shapely.STRtree(shapely.polygons(t[flat][:, :, :2])), t[flat][:, 0, 2])
        spots = [(-7.78, 3.5), (-6.9, 2.5), (-5.42, 3.5),  # A8
                 (-6.6, -11.6), (-7.75, -12.5), (-5.42, -12.5),  # A7
                 (-3.4, 6), (-1.6, 6), (-1.22, 5.5),  # A1
                 (12.4, 6), (14.6, 6),  # A2
                 (11.7, -5.8), (12.0, -5.8),  # A5
                 (-0.5, -12), (-0.5, -11.2),  # A6's side yard
                 (11.43, -3), (12.4, -1.5), (14, -1.7), (13.33, 0.3), (14, 1.7), (13.33, 3)]  # A3
        for level in [10.6, 13.8, 17, 20.2, 23.4, 26.6, 29.8, 33, 36.3, 39.6, 42.9]:
            for spot in spots:
                tops = {}
                for name, (tree, height) in faces.items():
                    z = height[tree.query(shapely.Point(spot), predicate="intersects")]
                    z = z[(z > level - 0.3) & (z < level + 0.2)]
                    if len(z):
                        tops[name] = z.max()
                self.assertTrue(tops, (level, spot))
                self.assertEqual(max(tops, key=tops.get), "Graphite tile", (level, spot, tops))

    def test_ground_openings(self):
        """1F plan: the passage to D9 and A8's service yard are outdoors, and the ramp opens to the SE garden."""
        box = shapely.box
        self.check_clear(box(-5.37, -2.40, -3.95, 4.40), 0, 3.39)
        self.check_clear(box(-7.55, 0.15, -5.56, 4.40), 0, 3.39)
        self.check_clear(box(13.9, 8.2, 14.2, 11.7), 1.55, 3.29)


if __name__ == "__main__":
    unittest.main()
