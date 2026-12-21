"""長春街與冷水坑溪。平面公尺座標，詳見 assets/models/README.md。"""

import itertools
import json
import math
from pathlib import Path

import numpy as np
from mesh import face, mat, prism, texture
from shapely import LineString, Polygon, box
from shapely.ops import substring

plan = json.loads(Path(__file__).with_name("site.json").read_text())
creek = Polygon(plan["bank_site"] + plan["bank_far"])
# Both splays follow the 車道 layer. Retain the basement gate and ticket islands.
drive_return = [(7.713, 15.016), (7.557, 14.724), (7.381, 14.443), (7.186, 14.175)]
driveway = Polygon(
    plan["drive_left"]
    + drive_return
    + [(6.9625, 14.175), (5.72, 13.175), (5.72, 5.4), (14.04, 5.4)]
    + plan["drive_right"][::-1]
)
drain = Polygon(plan["street_south"] + plan["drain_outer"][::-1])


def curve(a, b, c, d):
    # Preserve the cubic arcs in the survey, sampled at 20 equal parameters.
    return [
        tuple(
            (1 - t) ** 3 * i + 3 * t * (1 - t) ** 2 * j + 3 * t * t * (1 - t) * k + t**3 * l
            for i, j, k, l in zip(a, b, c, d)
        )
        for t in np.linspace(0, 1, 21)
    ]


# Use the newer 1F frontage at the inside of the junction. The opposite kerbs
# and the bridge are from the 1:500 survey, clipped to its drawing frame.
near = LineString(
    [plan["lane_near"][0], (9.241, 23.924), (22.356, 24.789), (24.848, 24.779)]
    + plan["corner"][::-1]
    + plan["street_south"][::-1]
    + [(41.767, -19.284), plan["street_near"][-1]]
)
lane = plan["lane_far"]
street = plan["street_far"]
north = LineString(lane[:1:-1] + curve(lane[2], *plan["lane_arc"][::-1], lane[1])[1:])
east = LineString(street[:1] + curve(street[1], *plan["street_arc"], street[2]) + street[3:])
road = Polygon([*near.coords, *reversed(east.coords), *reversed(north.coords)])
assert road.is_valid and creek.is_valid and driveway.is_valid


def ribbon(line, width):
    return line.buffer(width / 2, cap_style="flat", join_style="mitre")


def solids(name, shape, bottom, top, light=1):
    if not shape.is_empty:
        prism(name, shape, bottom, top, light, underside=False)


def build_site(lot):
    # Isolate all off-site materials from the approach ramp and the map overlay.
    rng = np.random.default_rng(873)
    grain = rng.normal(0, 14, (384, 384))
    noise = grain + sum(np.roll(grain, n, axis=i) * 0.17 for n in (1, 2, 3) for i in (0, 1))
    texture("asphalt", np.repeat((219 + noise)[:, :, None], 3, axis=2), 3.4)
    asphalt = mat("Site asphalt", "55585c", 0.93, tex="asphalt")
    concrete = mat("Site concrete", "c3bdb0", 0.88, tex="stone")
    slate = mat("Site masonry", "818184", 0.84, tex="brick")
    steel = mat("Site steel", "555755", 0.51, 0.36)
    paint = mat("Site white", "f1f0db", 0.73, tex="asphalt")
    gold = mat("Site yellow", "edb145", 0.72, tex="asphalt")
    water = mat("Site creek", "408884", 0.18, 0.03, tex="pebbles")
    grass = mat("Site verge", "84955b", 0.92, tex="garden")
    # Use the two surveyed banks, not the cadastral boundary of the green belt.
    # The display waterline is relative to the flat base, not a survey elevation.
    prism(water, creek, -3.84, -3.8, walls=False, underside=False)
    for key in ("bank_site", "bank_far"):
        bank = LineString(plan[key])
        # Both bank paths run with the channel on their left.
        wall = bank.buffer(-0.31, single_sided=True, join_style="mitre")
        solids(slate, wall, -3.97, -1.31)
        solids(slate, wall.difference(road), -1.31, -0.81)
        solids(concrete, ribbon(bank.offset_curve(-0.15), 0.37).difference(road), -0.83, -0.715)
        solids(slate, ribbon(bank, 0.12), -3.94, -3.51, 0.48)
        verge = bank.buffer(-1.35, single_sided=True, join_style="mitre").difference(wall)
        solids(grass, verge.difference(road).difference(lot), -1.045, -0.974)
    # The frame clips two reaches. Close the vertical cuts at the survey limits.
    for a, b in [(plan["bank_site"][0], plan["bank_far"][-1]), (plan["bank_site"][-1], plan["bank_far"][0])]:
        solids(slate, ribbon(LineString([a, b]), 0.10), -3.97, -1.041)
    # Green land between the survey bank and the irregular 1F cadastral line.
    green = Polygon(
        plan["bank_site"][5:9]
        + [
            (9.241, 23.924),
            (8.627, 22.243),
            (6.158, 21.626),
            (4.976, 18.329),
            (-6.578, 15.497),
            (-7.712, 14.888),
            (-13.187, 10.826),
            (-16.91, 6.175),
            (-23.847, 1.118),
            (-29.241, -1.79),
            (-36.465, -9.605),
        ]
    )
    solids(
        grass, green.buffer(0).difference(creek.buffer(1.34)).difference(lot).difference(road), -1.04, -0.965
    )
    # Deck, road edges and recesses for both entrances. Use a continuous top
    # face, with the under-deck exposed only where the street crosses the creek.
    prism(asphalt, road.difference(lot), -1.29, -0.91)
    bridge = road.intersection(creek)
    prism(slate, bridge.buffer(-0.025), -1.55, -1.28)
    openings = box(9.09, 23.52, 21.05, 25.1).union(box(39.86, -4.07, 41.2, 2.06))
    for edge, sign in [(near, 1), (north, -1), (east, -1)]:
        curb = edge.buffer(sign * 0.22, single_sided=True, join_style="mitre")
        solids(concrete, curb.difference(openings).difference(drain), -0.924, -0.79)
        stripe = ribbon(edge.offset_curve(sign * 0.46), 0.104).difference(openings).difference(drain)
        solids(paint, stripe, -0.91, -0.902)
    # 12 m street only. Centre markings, kerbs, railing section and grate
    # details are illustrative finishes, not traffic or civil engineering plans.
    centre = LineString([plan["street_near"][-1], plan["street_near"][0]]).offset_curve(-6)
    centre = substring(centre, 7.1, centre.length)
    bend = curve(centre.coords[-1], (44.9, 19.93), (54, 30.1), (63.8, 30.1))
    axis = LineString([centre.coords[0]] + bend)
    for off in (-0.11, 0.11):
        solids(gold, ribbon(axis.offset_curve(off), 0.10).intersection(road), -0.91, -0.899)
    # The 80 cm roadside drain between two surveyed polylines. The grate is
    # interrupted at regular maintenance joints and stops at the pedestrian apron.
    solids(concrete, drain, -0.91, -0.838)
    run = LineString(plan["street_south"]).offset_curve(-0.40)
    solids(steel, ribbon(run, 0.56), -0.839, -0.825, 0.38)
    for i in range(126):
        t = i * run.length / 126
        solids(steel, ribbon(substring(run, t, t + (0.068 if i % 9 == 0 else 0.033)), 0.58), -0.827, -0.804)

    # The pair of 1F 水溝 lines beside the entry walk is 30 cm apart.
    # Follow the same slope as the planting bed. Leave the 75 cm inspection
    # cover solid at the break in the linework.
    def strip(x0, x1, y0, y1, height, strength):
        vertices = [
            (x, y, height - min(0.90, max(0, x - 20.95) * 0.9 / (39.98 - 20.95)))
            for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        ]
        face(steel, vertices, strength)

    for start, end in [(20.942, 30.242), (30.992, 40.597)]:
        cuts = np.linspace(start, end, round((end - start) / 0.12) + 1)
        for x0, x1 in itertools.pairwise(cuts):
            strip(x0, x1, -3.965, -3.665, -0.012, 0.39)
            strip(x0, x0 + 0.04, -3.965, -3.665, -0.004, 1)
    strip(30.243, 30.991, -3.965, -3.215, -0.009, 0.88)
    # Rail ends are derived from the actual road/stream intersection.
    for edge, sign in [(near, 1), (north, -1)]:
        crossing = edge.intersection(creek)
        rail = LineString(crossing.coords).offset_curve(sign * 0.13)
        solids(concrete, ribbon(rail, 0.27), -0.94, -0.565)
        for h in (-0.27, 0.10):
            solids(steel, ribbon(rail, 0.085), h, h + 0.078)
        count = math.ceil(rail.length / 1.56)
        for j in range(count + 1):
            post = rail.interpolate(j / count, normalized=True)
            x, y = post.coords[0]
            solids(steel, box(x - 0.055, y - 0.055, x + 0.055, y + 0.055), -0.57, 0.147)
    # Close the short gap between the existing ramp and the skew street line.
    apron = Polygon([(39.94, -2.83), (40.534, -2.83), (40.276, 0.58), (39.94, 0.58)])
    solids(concrete, apron, -0.979, -0.895)
