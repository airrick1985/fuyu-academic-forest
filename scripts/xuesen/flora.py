"""Trees, clipped hedges and cushions, after the 0604 landscape views.

Each form is drawn once, standing on its foot at the origin. landscape.py places it and
mesh.save repeats it by instancing, which keeps the file and the frame time small.
A form is a tuple of points, normals, UVs, tints and triangle indices.
"""

import random
from math import cos, hypot, pi, sin, sqrt

import numpy as np

UP = np.array([0.0, 0, 1])
SOLID = 2  # Added to U on the inside of a clipped plant: the same leaves without their gaps.


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def join(*forms):
    """One form of several, so that each plant is a single draw."""
    offsets = np.cumsum([0] + [len(f[0]) for f in forms])
    return [np.concatenate([f[i] for f in forms]) for i in range(4)] + [
        np.concatenate([f[4] + o for f, o in zip(forms, offsets)])
    ]


class Cards:
    """Leaf cards of one plant."""

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.points, self.normals, self.uv, self.tint = [], [], [], []

    def add(self, foot, up, side, size, normal, tint):
        """A square card standing on the middle of its lower edge."""
        cell = self.rng.randrange(4)
        u0, v0 = cell % 2 / 2, cell // 2 / 2
        a, b = (u0, u0 + 0.5) if self.rng.random() < 0.5 else (u0 + 0.5, u0)
        for s, t, u, v in [(-0.5, 0, a, v0 + 0.5), (0.5, 0, b, v0 + 0.5), (0.5, 1, b, v0), (-0.5, 1, a, v0)]:
            self.points.append(foot + side * s * size + up * t * size)
            self.normals.append(normal)
            self.uv.append((u, v))
            self.tint.append(tint)

    def patch(self, centre, normal, size, tint, lean, shading):
        """A tuft on a clipped surface. Its upper edge stands off, as shingles do."""
        u = self.rng.uniform
        up = UP - normal * normal[2]
        if np.linalg.norm(up) < 0.35:
            a = u(0, 2 * pi)
            up = np.array([cos(a), sin(a), 0]) - normal * (normal @ np.array([cos(a), sin(a), 0]))
        up = unit(up)
        side = np.cross(up, normal)
        roll = u(-0.5, 0.5)
        up, side = up * cos(roll) + side * sin(roll), side * cos(roll) - up * sin(roll)
        up = unit(up * cos(lean) + normal * sin(lean))
        self.add(centre - up * size * 0.5, up, side, size, shading, tint)

    def mesh(self):
        n = len(self.points) // 4
        index = (np.arange(n)[:, None] * 4 + [0, 1, 2, 0, 2, 3]).ravel()
        return [np.array(v, float) for v in (self.points, self.normals, self.uv, self.tint)] + [index]


def lathe(profile, sides, shade):
    """Closed body of revolution: the shaded inside of a clipped plant."""
    points, normals, uv, tint, index = [], [], [], [], []
    for i, (r, z) in enumerate(profile):
        for j in range(sides + 1):
            a = 2 * pi * j / sides
            points.append((r * cos(a), r * sin(a), z))
            normals.append(unit(np.array([cos(a), sin(a), 0.25])))
            uv.append((SOLID + a * max(r for r, _ in profile), -z))
            tint.append([shade * (0.6 + 0.4 * i / (len(profile) - 1))] * 3)
            if i and j:
                a, b = i * (sides + 1) + j, (i - 1) * (sides + 1) + j
                index += [b - 1, b, a, b - 1, a, a - 1]
    return [np.array(v, float) for v in (points, normals, uv, tint)] + [np.array(index)]


def cushion(seed, height, radius=0.42, inner=False):
    """A clipped shrub: a dome of tufts over a shaded core. The neighbours of an inner
    one hide its sides, so it only has a crown."""
    cards = Cards(seed)
    u = cards.rng.uniform
    count, low = (9, 0.95) if inner else (18, 1.44)
    for k in range(count):
        t = (k + 0.5) / count  # From the crown of the dome down to the ground.
        polar = 0.08 + (low - 0.08) * t**0.62
        a = 2.39996 * k + u(-0.25, 0.25)
        n = np.array([sin(polar) * cos(a), sin(polar) * sin(a), cos(polar)])
        centre = n * [radius * 0.92, radius * 0.92, height * 0.82] * u(0.90, 1.06)
        depth = 0.55 + 0.45 * (1 - t * (0.5 if inner else 1)) ** 0.6
        shading = unit(n + 0.45 * UP)
        cards.patch(centre, unit(n * [1, 1, radius / height]), u(0.40, 0.49), [depth * u(0.92, 1.06)] * 3, u(0.25, 0.75), shading)
    core = lathe([(radius * 0.88, -0.12), (radius * 0.80, height * 0.45), (0.001, height * 0.76)], 5, 0.62)
    return join(core, cards.mesh())


def column(seed, height, radius=0.37, end=False):
    """One upright yew pine of the hedge, which runs along X. Neighbours hide its flanks,
    except at the end of a run, towards +X."""
    cards = Cards(seed)
    u = cards.rng.uniform

    def girth(t):
        return radius * (0.86 + 0.14 * min(1, t * 4)) * min(1, (1 - t) / 0.24 + 0.02) ** 0.62

    rows = 13
    for i in range(rows):
        t = (i + 0.5) / rows
        for k in range((8 if end else 6) if t < 0.88 else 4):
            face = 0 if k > 5 else pi / 2 if k % 2 else -pi / 2
            # Three to a side and row, spread evenly so that no bald spots remain.
            across = (k // 2 + (0.5 if i % 2 else 0) + u(0.05, 0.45)) / 3 if k < 6 else k - 6 + u(-0.2, 0.2)
            a = face + (across - 0.5) * 2.3 if t < 0.80 else 2 * pi * k / 4 + u(-0.6, 0.6)
            z = (t + u(-0.5, 0.5) / rows) * height
            r = girth(min(0.999, z / height))
            slope = max(0, t - 0.74) * 3.2
            n = unit(np.array([cos(a), sin(a), slope]))
            centre = np.array([r * 0.94 * cos(a), r * 0.94 * sin(a), z])
            low = 0.62 + 0.38 * min(1, t * 1.5)
            cards.patch(centre * [1, 1, 1], n, u(0.46, 0.57), [low * u(0.84, 1.1)] * 3, u(0.12, 0.62), unit(n + 0.35 * UP))
    core = lathe([(girth(t) * 0.74, t * height - 0.1 * (t == 0)) for t in (0, 0.76, 0.985)], 6, 0.55)
    return join(core, cards.mesh())


# Trees ----------------------------------------------------------------------------


def grow(rng, inside, trunk, leaders, wide, lean=(0, 0), count=430):
    """Space colonisation: twigs grow towards free points of the crown until it is filled."""
    u = rng.uniform
    # A small crown has the same number of finer limbs.
    step, reach, kill = max(0.12, 0.083 * wide), max(0.8, 0.63 * wide), 0.176 * wide
    points = []
    while len(points) < count:
        p = np.array([u(-3, 3), u(-3, 3), u(0, 8)])
        depth = inside(p)
        # More of them in the outer crown, where a tree carries its leaves.
        if depth > 0 and rng.random() < 1.15 - 0.8 * min(1, depth):
            points.append(p)
    points = np.array(points)
    nodes, parent = [np.array([0.0, 0, -0.15])], [-1]
    bow = u(0, 2 * pi)
    for k in range(1, 9):
        z = trunk * k / 8
        sway = 0.035 * sin(k * 0.9 + bow)
        nodes.append(np.array([sway * cos(bow) + lean[0] * k / 8, sway * sin(bow) + lean[1] * k / 8, z]))
        parent.append(k - 1)
    fork = len(nodes) - 1
    turn = u(0, 2 * pi)
    for k in range(leaders):
        # The leaders leave the trunk a little apart, steeply upwards.
        at, a = fork - (k % 3), turn + 2 * pi * k / leaders + u(-0.35, 0.35)
        d = unit(np.array([cos(a) * 0.62 + lean[0], sin(a) * 0.62 + lean[1], u(0.9, 1.25)]))
        for _ in range(4):
            nodes.append(nodes[at] + d * step)
            parent.append(at)
            at = len(nodes) - 1
            d = unit(d + [u(-0.12, 0.12), u(-0.12, 0.12), 0.05])
    for _ in range(90):
        at = np.array(nodes)
        gap = np.linalg.norm(points[:, None] - at[None], axis=2)
        gap[:, :fork] = 9  # No shoots from the clean stem.
        nearest, distance = gap.argmin(1), gap.min(1)
        points = points[distance > kill]
        nearest = nearest[distance > kill]
        distance = distance[distance > kill]
        grown = False
        for i in np.unique(nearest[distance < reach]):
            pull = points[(nearest == i) & (distance < reach)] - at[i]
            d = unit((pull / np.linalg.norm(pull, axis=1)[:, None]).mean(0))
            came = unit(at[i] - at[parent[i]])
            d = unit(d + 0.45 * came + [u(-0.13, 0.13), u(-0.13, 0.13), 0.06])
            new = at[i] + d * step
            if np.linalg.norm(at - new, axis=1).min() < step * 0.45:
                continue
            nodes.append(new)
            parent.append(int(i))
            grown = True
        if not grown or not len(points):
            break
    return np.array(nodes), parent


def bark(nodes, parent, stem, tint, scale=0.58):
    """Tapered limbs from the pipe model. A limb runs on along its thickest child."""
    n = len(nodes)
    children = [[] for _ in range(n)]
    for i, p in enumerate(parent):
        if p >= 0:
            children[p].append(i)
    area = np.zeros(n)
    for i in range(n - 1, -1, -1):
        area[i] = sum(area[c] for c in children[i]) or 1
    radius = 0.0042 * area ** (1 / 2.15)
    radius *= np.where(radius > 0.02, 1 + (stem / radius[0] - 1) * np.clip((radius - 0.02) / (radius[0] - 0.02), 0, 1), 1)
    points, normals, uv, colour, index = [], [], [], [], []
    starts = [(0, None)]
    while starts:
        i, root = starts.pop()
        chain = [i] if root is None else [root, i]
        while children[i]:
            order = sorted(children[i], key=lambda c: -area[c])
            starts += [(c, i) for c in order[1:]]
            i = order[0]
            chain.append(i)
        first = radius[chain[1]] if root is not None else radius[0]
        # The last twigs are drawn on the sprigs. Thin limbs keep every other ring, or
        # only their ends.
        if first < 0.0072:
            continue
        if first < 0.03:
            chain = chain[: -1 : 2 if first > 0.012 else 3] + chain[-1:]
        sides = 8 if first > 0.06 else 5 if first > 0.022 else 3
        path = nodes[chain]
        size = np.minimum(radius[chain], first * 1.04)
        size[-1] *= 0.45
        if root is None:
            size[0] *= 1.55  # Root flare.
            size[1] *= 1.08
        along = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
        across = np.array([1.0, 0, 0])
        wrap = max(1, round(2 * pi * first / scale * 1.6))
        for k in range(len(chain)):
            ahead = unit(path[min(k + 1, len(chain) - 1)] - path[max(k - 1, 0)])
            across = unit(across - ahead * (across @ ahead))
            other = np.cross(ahead, across)
            for j in range(sides + 1):
                a = 2 * pi * j / sides
                n_ = across * cos(a) + other * sin(a)
                points.append(path[k] + n_ * size[k])
                normals.append(n_)
                uv.append((j / sides * wrap, -along[k] / scale))
                colour.append(np.array(tint) * (0.72 + 0.28 * min(1, size[k] / 0.05)))
                if k and j:
                    q = len(points) - 1
                    p = q - sides - 1
                    index += [p - 1, p, q, p - 1, q, q - 1]
    return [np.array(v, float) for v in (points, normals, uv, colour)] + [np.array(index)], radius, children


def crown(seed, nodes, radius, children, parent, centre, extent, size, tones, thick=0.0108, share=0.85, clear=0.0, back=None):
    """Sprigs on the fine twigs. They hang outwards and show the limbs between them.
    None reaches below the `clear` height, or behind `back` at a wall."""
    cards = Cards(seed)
    rng, u = cards.rng, cards.rng.uniform
    for i in range(len(nodes)):
        if radius[i] > thick or (children[i] and rng.random() > share):
            continue
        came = unit(nodes[i] - nodes[parent[i]])
        out = unit((nodes[i] - centre) / extent)
        up = unit(came * 0.75 + out * 0.45 + [u(-0.4, 0.4), u(-0.4, 0.4), u(-0.55, 0.15)])
        side = unit(np.cross(up, UP) + np.array([u(-0.3, 0.3), u(-0.3, 0.3), u(-0.75, 0.75)]))
        side = unit(side - up * (side @ up))
        s = size * u(0.82, 1.18)
        foot = nodes[i] - up * s * 0.14
        if min(foot[2], foot[2] + up[2] * s) - abs(side[2]) * s / 2 < clear:
            continue
        if back is not None and min(foot[1], foot[1] + up[1] * s) - abs(side[1]) * s / 2 < back:
            continue
        depth = min(1, np.linalg.norm((nodes[i] + up * s * 0.5 - centre) / extent))
        height = (nodes[i][2] - centre[2]) / extent[2]
        light = (0.52 + 0.48 * depth**1.6) * (0.90 + 0.12 * height) * u(0.90, 1.08)
        tone = np.array(rng.choice(tones)) * light
        cards.add(foot, up, side, s, unit(out + 0.55 * UP), tone)
    return cards.mesh()


def egg(low, high, wide, widest, tiers=0):
    """Depth inside an egg-shaped crown: 0 at its surface, 1 on the axis. With `tiers`
    the leaves gather in layers."""

    def inside(p):
        t = (p[2] - low) / (high - low)
        if not 0 < t < 1 or (tiers and t * tiers % 1 > 0.52 and t < 0.9):
            return -1
        k = t / widest if t < widest else (1 - t) / (1 - widest)
        r = wide * sqrt(max(0, 1 - (1 - k) ** 2.1))
        return 1 - hypot(p[0], p[1]) / max(r, 1e-6)

    return inside


def cone(low, high, wide):
    def inside(p):
        t = (p[2] - low) / (high - low)
        r = wide * min(1, t / 0.12) * (1 - t) ** 0.8 if 0 < t < 1 else 0
        return 1 - hypot(p[0], p[1]) / max(r, 1e-6)

    return inside


# Where each habit is widest, from the foot of the crown, and the number of its leaders.
HABITS = {"vase": (0.66, 5), "fan": (0.45, 4), "dome": (0.36, 5), "oval": (0.48, 4), "tier": (0.30, 4), "cone": (0, 5)}


def tree(seed, height, spread, clear, stem, sprig, habit, rind, wall=False):
    """Leaves and wood of one tree. `clear` is the height below which no leaf hangs. With
    `wall` the crown keeps to the side of +Y, for trees planted close to the building."""
    rng = random.Random(seed)
    wide, low = spread / 2, clear * 0.87
    top = height - 0.35 * sprig  # The last sprigs reach the full height.
    widest, leaders = HABITS[habit]
    reach = wide - 0.45 * sprig
    if habit == "cone":
        shape = cone(low, top, reach)
    else:
        shape = egg(low, top, reach, widest, 4 if habit == "tier" else 0)
    shift = 0.62 * wide if wall else 0
    if wall:
        whole = shape

        def shape(p):
            # A flat back, 0.35 m in front of the trunk so that the sprigs stay off the wall.
            return min(whole(p - [0, shift, 0]), (p[1] - 0.30) * 2)

    trunk = height * 0.7 if habit == "cone" else clear * 0.86
    nodes, parent = grow(rng, shape, trunk, leaders, wide, (0, 0.22 if wall else 0))
    wood, radius, children = bark(nodes, parent, stem, rind)
    centre, extent = np.array([0, shift, (low + top) / 2]), np.array([wide, wide, (top - low) / 2])
    tones = [(1, 1, 1), (0.94, 1.0, 0.91), (1.05, 1.0, 0.88)]
    leaves = crown(seed + 1, nodes, radius, children, parent, centre, extent, sprig, tones, clear=clear, back=0.02 if wall else None)
    return leaves, wood
