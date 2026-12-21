"""Models for the cut storey that differ from the showroom kit.

x = width, y = depth, -y faces the room. Tall units stop just below the cut, unless o['full'] asks for their own height.
Part names are colours in palette.json.
"""
import math
import random
from pathlib import Path

import numpy as np
from mathutils import Matrix, Vector

import furniture as K
from prims import (blob, box, ellipse, ellipsoid, lathe, legs4, pillow, prism, quad, rbox, rod, rrect, slab_with_hole, bowl, tube)

TOP = 1.46
FULL = 2.4                                                 # Cabinets up to the beams, as in the showroom kit
WALL_UNITS = 1.544, 2.206, .35                             # Kitchen: bottom, top and depth
CLOTH = ['cloth_a', 'cloth_b', 'cloth_c', 'cloth_d', 'cloth_e', 'cloth_f']


def wardrobe(B, w, d, o):
    """Open above the cut, with the clothes on their rail. At full height, closed."""
    if o.get('full'):
        return tall_cabinet(B, w, d, o)
    box(B, 'wood_oak', -w / 2, w / 2, -d / 2, d / 2, 0, .09)
    box(B, 'wood_oak', -w / 2, w / 2, d / 2 - max(.02, o['off'] + .01), d / 2, .09, TOP)      # Clear of the wall it stands in
    n = max(2, round(w / .5))
    for i in range(n):
        x = -w / 2 + w * i / n
        box(B, 'wood_oak', x + .003, x + w / n - .003, -d / 2, -d / 2 + .025, .09, TOP)
    bays = max(1, round(w / 1.0))
    for i in range(bays + 1):
        x = -w / 2 + (w - .025) * i / bays
        box(B, 'wood_oak', x, x + .025, -d / 2 + .025, d / 2 - .02, .09, TOP)
    rod(B, 'chrome', (-w / 2 + .02, .015, 1.40), (w / 2 - .02, .015, 1.40), .012)
    r = random.Random(round(w * 977 + d * 311 + o['seed']))
    x = -w / 2 + .08
    while x < w / 2 - .08:
        if min(abs(x - (-w / 2 + (w - .025) * i / bays)) for i in range(bays + 1)) > .05:
            part, t = r.choice(CLOTH), r.uniform(.022, .05)
            half, long = r.uniform(.17, .215), r.uniform(.55, 1.0)
            lean = r.uniform(-7, 7)
            rbox(B, part, x - t / 2, x + t / 2, .015 - half, .015 + half, 1.37 - long, 1.37, yaw=lean)
            rbox(B, 'wood_light', x - .006, x + .006, .015 - half * .95, .015 + half * .95, 1.375, 1.39, yaw=lean)
        x += r.uniform(.055, .115)


def tall_cabinet(B, w, d, o):
    top = FULL if o.get('full') else TOP
    box(B, 'metal_black', -w / 2 + .01, w / 2 - .01, -d / 2 + .04, d / 2, 0, .08)
    box(B, 'wood_oak', -w / 2 + .003, w / 2 - .003, -d / 2 + .022, d / 2, .08, top)
    n = max(1, round(w / .5))
    for i in range(n):
        x = -w / 2 + w * i / n
        box(B, 'wood_oak', x + .004, x + w / n - .004, -d / 2, -d / 2 + .02, .085, top - .004)


def low_cabinet(B, w, d, o):
    H = o['z']
    box(B, 'metal_black', -w / 2 + .02, w / 2 - .02, -d / 2 + .04, d / 2, 0, .07)
    box(B, 'wood_oak', -w / 2 + .003, w / 2 - .003, -d / 2 + .02, d / 2, .07, H - .022)
    box(B, 'wood_oak', -w / 2 + .002, w / 2 - .002, -d / 2 - .004, d / 2, H - .022, H)
    n = max(1, round(w / .55))
    for i in range(n):
        x = -w / 2 + w * i / n
        for z0, z1 in ((.08, H / 2 - .002), (H / 2 + .002, H - .028)):
            box(B, 'wood_oak', x + .006, x + w / n - .006, -d / 2, -d / 2 + .02, z0, z1)
            box(B, 'metal_black', x + w / n / 2 - .04, x + w / n / 2 + .04, -d / 2 - .016, -d / 2, z1 - .035, z1 - .025)


def book_row(B, w, d, o):
    """Upright books along the wall. The block is drawn along its longer side."""
    r = random.Random(o['seed'])
    L, t = max(w, d), min(w, d)
    z, x = o['z'], -L / 2 + .02
    while x < L / 2 - .03:
        k, h, dp = r.uniform(.016, .04), r.uniform(.19, .27), r.uniform(.14, .2)
        part = r.choice(('decor_a', 'decor_b', 'decor_c', 'cloth_a', 'cloth_c', 'cloth_e', 'paper', 'paper'))
        box(B, part, x, x + k, t / 2 - .01 - dp, t / 2 - .01, z, z + h)
        x += k + .002 + (r.random() < .12) * .06


def flowers(B, w, d, o):
    z = o['z']
    lathe(B, 'ceramic_warm', [(0, z), (.045, z), (.075, z + .07), (.07, z + .13), (.035, z + .18), (.04, z + .2), (0, z + .195)], 0, 0, seg=15)
    r = random.Random(o['seed'])
    for i in range(16):
        a, s = r.uniform(0, 2 * math.pi), r.uniform(.03, .15)
        x, y, h = s * math.cos(a), s * math.sin(a), z + .2 + r.uniform(.1, .24)
        ellipsoid(B, 'blossom' if i % 3 else 'leaf_b', (x, y, h), .032, .032, .02)
        if i % 2:
            tube(B, 'leaf_a', [(0, 0, z + .17), (x, y, h)], .004)


def lamp(B, w, d, o):
    K.table_lamp(B, w, d, o, z0=o['z'])


def tv_console(B, w, d, o):
    yb = d / 2 - o['off']                                  # The face of the wall
    box(B, 'stone_wall', -w / 2, w / 2, yb - .02, yb, 0, FULL if o.get('full') else TOP)
    box(B, 'stone_grey', -w / 2 + .005, w / 2 - .005, -d / 2, yb - .02, .22, .46)
    box(B, 'wood_oak', -w / 2 + .005, w / 2 - .005, -d / 2 + .01, yb - .02, .205, .22)
    x, tw = o.get('tv', (0, 1.5))
    tw = min(max(tw, 1.3), 1.6)
    th = tw * .5625
    rbox(B, 'metal_black', x - tw / 2, x + tw / 2, yb - .075, yb - .03, TOP - .02 - th, TOP - .02)
    quad(B, 'screen', [(x + sx * (tw / 2 - .01), yb - .081, z) for sx, z in ((-1, TOP - .01 - th), (1, TOP - .01 - th), (1, TOP - .03), (-1, TOP - .03))])
    rbox(B, 'metal_black', x - .42, x + .42, yb - .15, yb - .06, .46, .52, r=.012)


# ---- Downloaded models, prepared by assets.py and, in plain colours, by fixtures.py
DATA = np.load(Path(__file__).with_name('assets.npz'))
FIXTURES = np.load(Path(__file__).with_name('fixtures.npz'))
SHOWER = 1.0                                               # The bar of the shower mixer above the floor, as in fixtures.py


def asset(B, key, w, d, h, x=0., y=0., z=0., yaw=0., tilt=0.):
    """Stretched to w x d x h and standing at (x, y, z). Returns a function giving the height of its top at a point."""
    P, T, uv = DATA[key + '_v'], DATA[key + '_t'], DATA[key + '_uv']
    P = P * (np.array([w, d, h]) / np.ptp(P, axis=0))
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Rotation(math.radians(tilt), 4, 'X')
    vs = [B.bm.verts.new(M @ Vector(p)) for p in P.tolist()]
    layer = B.bm.loops.layers.uv.get('Own') or B.bm.loops.layers.uv.new('Own')
    part = B.idx('asset')
    for t, q in zip(T.tolist(), uv.tolist()):
        try:
            f = B.bm.faces.new([vs[k] for k in t])
        except ValueError:                                  # Two sides of one sheet
            continue
        f.material_index, f.smooth = part, True
        for lp, c in zip(f.loops, q):
            lp[layer].uv = c
    A = P[T]

    def top(u, v):
        a, b, c = A[:, 0], A[:, 1], A[:, 2]
        n = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        n = np.where(abs(n) < 1e-9, np.nan, n)
        s = ((u - a[:, 0]) * (c[:, 1] - a[:, 1]) - (v - a[:, 1]) * (c[:, 0] - a[:, 0])) / n
        t = ((b[:, 0] - a[:, 0]) * (v - a[:, 1]) - (b[:, 1] - a[:, 1]) * (u - a[:, 0])) / n
        ok = (s >= 0) & (t >= 0) & (s + t <= 1)
        return float((a[:, 2] + s * (b[:, 2] - a[:, 2]) + t * (c[:, 2] - a[:, 2]))[ok].max(initial=0))
    return top


def cushion(B, key, top, x, back, size, yaw):
    """A loose cushion on the seat, leaning on the back rest."""
    y = back - .62
    seat = top(x, y)
    while top(x, y) < seat + .1 and y < back:               # Back to the foot of the back rest
        y += .01
    asset(B, key, size, size * .34, size, x, y - .10, seat - .02, yaw, -14)


def sofa_l(B, w, d, o):
    """The chaise is at -x. The plans show a square and a rounded one."""
    if o.get('block') == 'Group 490':
        top = asset(B, 'sofa_block', w, d, .82)
        cushion(B, 'pillow_stripe', top, -w / 2 + .42, d / 2, .46, 14)
        cushion(B, 'pillow_plain', top, -w / 2 + .78, d / 2, .42, -9)
        cushion(B, 'pillow_stripe', top, w / 2 - .45, d / 2, .46, -12)
    else:
        top = asset(B, 'sofa_round', w, d, .74)
        cushion(B, 'pillow_stripe', top, -w / 2 + .55, d / 2, .46, 12)
        cushion(B, 'pillow_plain', top, w / 2 - .52, d / 2, .42, -12)


def sofa(B, w, d, o):
    top = asset(B, 'sofa_three', w, d, .76)
    cushion(B, 'pillow_stripe', top, -w / 2 + .48, d / 2, .44, 12)
    cushion(B, 'pillow_plain', top, w / 2 - .5, d / 2, .42, -12)


def coffee_table(B, w, d, o):
    """An oak table with a lower marble one tucked under its edge, as drawn."""
    a = min(.76, w * .72)
    asset(B, 'table_oak', a, a * .72, .36, -w / 2 + a / 2, d / 2 - a * .36)
    r = min(.48, d * .78)
    asset(B, 'table_marble', r, r, .29, w / 2 - r / 2, -d / 2 + r / 2, yaw=20)


def coffee_stone(B, w, d, o):
    r = min(w, d) * 1.08
    asset(B, 'table_marble', r, r, .40, yaw=20)


def chair(B, w, d, o):
    asset(B, 'chair', min(w, .48), min(d, .55), .87)


def bed(B, w, d, o):
    """Oak in the main bedroom, upholstered elsewhere."""
    if o.get('main'):
        asset(B, 'bed_oak', w + .20, d + .04, .80, y=-.01)
    else:
        asset(B, 'bed_soft', w + .22, d + .04, .88, y=-.01)


def rug(B, w, d, o):
    """Rectangular, long pile when the block says fur."""
    fur = 'fur' in o.get('block', '').lower()
    prism(B, 'rug_fur' if fur else 'rug', rrect(w, d, .06, n=4), 0, .03 if fur else .014, rim=.008 if fur else .005, seg=1)


K.chair = chair                                            # Also the chairs of the dining sets


def dining_pair(B, w, d, o):
    """A table for two on one pedestal, a chair at either end of the width."""
    tw = min(.72, w - .72)
    prism(B, 'marble_white', rrect(tw, d, .07, n=5), .715, .75, rim=.006, seg=1)
    rbox(B, 'metal_black', -.04, .04, -.04, .04, .02, .715, r=.008, seg=1)
    rbox(B, 'metal_black', -.21, .21, -.21, .21, 0, .02, r=.006, seg=1)
    for side in (-1, 1):
        K.sub(B, chair, .48, .52, o, x=side * (tw / 2 + .1), yaw=-90 * side)
    K.vase(B, 0, 0, .75, h=.24, r=.07, part='ceramic_warm')


def office_chair(B, w, d, o):
    for k in range(5):
        a = 2 * math.pi * k / 5 + .3
        tube(B, 'metal_black', [(0, 0, .09), (.27 * math.cos(a), .27 * math.sin(a), .05)], .018)
        ellipsoid(B, 'metal_black', (.27 * math.cos(a), .27 * math.sin(a), .03), .03, .03, .03)
    rod(B, 'chrome', (0, 0, .09), (0, 0, .42), .025)
    rbox(B, 'fabric_grey', -.25, .25, -.25, .23, .42, .5, r=.04)
    rbox(B, 'fabric_grey', -.23, .23, .2, .26, .56, 1.08, r=.03, tilt=-8)
    for sx in (-1, 1):
        rbox(B, 'metal_black', sx * .29 - .03, sx * .29 + .03, -.12, .14, .66, .69, r=.014)
        tube(B, 'metal_black', [(sx * .22, .05, .44), (sx * .29, .05, .5), (sx * .29, .05, .66)], .013)


def computer(B, w, d, o):
    z = o['z']
    rbox(B, 'metal_grey', -.12, .12, .02, .2, z, z + .012)
    box(B, 'metal_grey', -.02, .02, .13, .15, z + .01, z + .22)
    rbox(B, 'metal_black', -.31, .31, .1, .125, z + .13, z + .5)
    quad(B, 'screen_on', [(-.3, .098, z + .145), (.3, .098, z + .145), (.3, .098, z + .49), (-.3, .098, z + .49)])
    rbox(B, 'lacquer_white', -.22, .22, -.16, -.03, z, z + .016)
    rbox(B, 'metal_grey', -.205, .205, -.148, -.042, z + .016, z + .019)
    ellipsoid(B, 'lacquer_white', (.31, -.09, z + .01), .03, .05, .018)


def desk(B, w, d, o):
    z = .75
    rbox(B, 'wood_oak', -w / 2, w / 2, -d / 2, d / 2, z - .04, z)
    box(B, 'wood_oak', -w / 2, -w / 2 + .025, -d / 2 + .02, d / 2, 0, z - .04)
    box(B, 'wood_oak', w / 2 - .025, w / 2, -d / 2 + .02, d / 2, 0, z - .04)
    box(B, 'wood_oak', -w / 2 + .025, w / 2 - .025, -d / 2 + .02, d / 2 - .02, z - .15, z - .04)
    if o.get('bare'):
        return
    K.books(B, w * .28, d * .12, z, n=2, yaw=12)


def work_desk(B, w, d, o):
    z = .75
    rbox(B, 'stone_wall', -w / 2, w / 2, -d / 2, d / 2, z - .05, z)
    for sx in (-1, 1):
        a, b = sorted((sx * w / 2, sx * (w / 2 - .42)))
        box(B, 'lacquer_white', a + .01, b - .01, -d / 2 + .04, d / 2, 0, z - .05)


def kitchen(B, w, d, o):
    """Base units. Wall units hang above the cut, so they only come at full height."""
    yb, yf, zc, deep = d / 2, -d / 2, .87, .22
    sx, cx = o['sink_x'], o['cook_x']
    inner = rrect(.68, .42, .08, n=5, cx=sx, cy=.0)
    under = zc - deep - .02                                # The carcass is open above this, or it would hide the bowl
    box(B, 'metal_black', -w / 2, w / 2, yf + .06, yb, 0, .1)
    box(B, 'kitchen_front', -w / 2, w / 2, yf + .022, yb, .1, under)
    slab_with_hole(B, 'kitchen_front', rrect(w, d - .022, .003, n=5, cy=.011), inner, under, zc - .06)
    box(B, 'metal_black', -w / 2, w / 2, yf + .012, yf + .03, zc - .07, zc - .04)
    for x0, x1, kind in K._kitchen_layout(w, o):
        rows = ((.103, .46), (.466, zc - .073)) if kind == 'cook' else ((.103, zc - .073),)
        n = 2 if kind != 'cook' and x1 - x0 > .62 else 1
        for i in range(n):
            a = x0 + (x1 - x0) * i / n
            for z0, z1 in rows:
                box(B, 'kitchen_front', a + .003, a + (x1 - x0) / n - .003, yf, yf + .02, z0, z1)
    slab_with_hole(B, 'kitchen_counter', rrect(w, d + .02, .003, n=5, cy=-.01), inner, zc - .04, zc)
    bowl(B, 'steel', inner, zc - .002, deep, steps=((1, 0), (.985, .5), (.97, .93), (.92, 1), (.3, 1)))
    lathe(B, 'metal_grey', [(0, zc - deep + .004), (.045, zc - deep + .004), (.055, zc - deep - .002)], sx, 0, seg=21)
    fy = yb - .07
    tube(B, 'chrome', [(sx, fy, zc), (sx, fy, zc + .26), (sx, fy - .05, zc + .33), (sx, fy - .13, zc + .33), (sx, fy - .18, zc + .25)], .014)
    rbox(B, 'appliance_black', cx - .37, cx + .37, -.21, .21, zc, zc + .01)
    for k in (-.19, .19):
        lathe(B, 'metal_grey', [(.05, zc + .01), (.105, zc + .01), (.1, zc + .034), (.055, zc + .034)], cx + k, .03, seg=21)
        lathe(B, 'steel', [(0, zc + .01), (.036, zc + .01), (.03, zc + .025), (0, zc + .025)], cx + k, .03, seg=15)
        lathe(B, 'metal_grey', [(0, zc + .01), (.022, zc + .01), (.02, zc + .03), (0, zc + .03)], cx + k * .45, -.16, seg=12)
    if not o.get('full'):
        box(B, 'kitchen_splash', -w / 2, w / 2, yb - o['off'] - .008, yb - o['off'], zc, TOP)
        return
    z0, z1, wd = WALL_UNITS
    box(B, 'kitchen_splash', -w / 2, w / 2, yb - o['off'] - .008, yb - o['off'], zc, z0)
    box(B, 'kitchen_front', -w / 2, w / 2, yb - wd + .022, yb, z0, FULL)
    for x0, x1, kind in K._kitchen_layout(w, o):
        n = 2 if kind != 'cook' and x1 - x0 > .62 else 1
        for i in range(n):
            a = x0 + (x1 - x0) * i / n
            box(B, 'kitchen_front', a + .003, a + (x1 - x0) / n - .003, yb - wd, yb - wd + .02, z0, z1)
        if kind == 'cook':                                  # The hood, built in
            box(B, 'steel', x0 + .01, x1 - .01, yb - wd - .03, yb - .02, z0 - .035, z0)


def appliance_tall(B, w, d, o):
    yf = -d / 2
    box(B, 'metal_black', -w / 2, w / 2, yf + .06, d / 2, 0, .1)
    box(B, 'kitchen_front', -w / 2, w / 2, yf + .022, d / 2, .1, FULL if o.get('full') else TOP)
    if o.get('full'):
        box(B, 'kitchen_front', -w / 2 + .003, w / 2 - .003, yf, yf + .02, TOP + .003, WALL_UNITS[1])
    box(B, 'kitchen_front', -w / 2 + .003, w / 2 - .003, yf, yf + .02, .103, .627)
    for z0, z1 in ((.63, 1.08), (1.083, TOP - .003)):
        box(B, 'appliance_black', -w / 2 + .003, w / 2 - .003, yf - .004, yf + .02, z0, z1)
        box(B, 'steel', -w / 2 + .05, w / 2 - .05, yf - .035, yf - .02, z1 - .07, z1 - .055)


def fridge(B, w, d, o):
    yf, top = -d / 2, 1.8 if o.get('full') else TOP
    rbox(B, 'steel_dark', -w / 2 + .005, w / 2 - .005, yf + .06, d / 2 - .02, .02, top, r=.012)
    for sx in (-1, 1):
        a, b = (-w / 2 + .006, -.003) if sx < 0 else (.003, w / 2 - .006)
        rbox(B, 'steel_dark', a, b, yf, yf + .055, .03, top, r=.012)
        box(B, 'steel', sx * .04 - .009, sx * .04 + .009, yf - .035, yf - .015, .7, top - .03)


def _basin(B, w, d, oval):
    zt, n = .85, 5
    count = 4 * (n + 1)
    inner = (ellipse(min(.27, w * .34), min(.19, d * .33), n=count, cy=-.03, a0=math.atan2(d, w) * .6) if oval
             else rrect(min(.58, w * .72), min(.38, d * .62), .05, n=n, cy=-.03))
    slab_with_hole(B, 'stone_black', rrect(w, d, .004, n=n), inner, zt - .14, zt)
    bowl(B, 'ceramic', inner, zt - .003, .13)
    box(B, 'wood_oak', -w / 2 + .02, w / 2 - .02, -d / 2 + .03, d / 2, .28, zt - .14)
    K._faucet(B, 0, d / 2 - .075, zt)


def basin_rect(B, w, d, o):
    _basin(B, w, d, False)


def basin_oval(B, w, d, o):
    _basin(B, w, d, True)


def shower_set(B, w, d, o):
    """Thermostatic bar mixer with its hand shower, all on one centre line (fixtures.py). arrange.py centres it in the shower."""
    wall = o['wall'] - .001
    P, T, m, parts = (FIXTURES['shower_' + k] for k in ('v', 't', 'm', 'parts'))
    vs = [B.bm.verts.new((x, wall + y, SHOWER + z)) for x, y, z in P.tolist()]
    index = [B.idx(str(p)) for p in parts]
    for t, k in zip(T.tolist(), m.tolist()):
        try:
            f = B.bm.faces.new([vs[q] for q in t])
        except ValueError:                                  # Two sides of one sheet
            continue
        f.material_index, f.smooth = index[k], True
    # The hose hangs on the same line: out of the socket, down in front of the rail and the bar, and back up into the bar.
    front, back, low, r = wall - .093, wall - .049, SHOWER - .27, .022
    turn = [(0, (front + back) / 2 - r * math.cos(a), low - r * math.sin(a)) for a in (math.pi * k / 6 for k in range(7))]
    tube(B, 'chrome', [(0, wall - .088, SHOWER + .228), (0, front, SHOWER + .16), *turn, (0, back, SHOWER - .018)], .0065)


def island(B, w, d, o):
    """L-shaped counter. The outline is already in plan coordinates."""
    from shapely_free import inset
    pts = o['outline']
    prism(B, 'marble_white', pts, .715, .755)
    prism(B, 'lacquer_white', inset(pts, o['inset']), 0, .715)


def shrubs(B, w, d, o):
    """A strip of planting w long, seen mostly from above."""
    r = random.Random(o['seed'])
    h = .2
    slab_with_hole(B, 'planter', rrect(w, d, .01, n=1), rrect(w - .05, d - .05, .01, n=1), 0, h)
    quad(B, 'soil', [(-w / 2 + .02, -d / 2 + .02, h - .04), (w / 2 - .02, -d / 2 + .02, h - .04), (w / 2 - .02, d / 2 - .02, h - .04), (-w / 2 + .02, d / 2 - .02, h - .04)])
    from mathutils import Vector
    n = max(2, round(w / .24))
    for i in range(n):
        cx, cy = -w / 2 + w * (i + .5) / n + r.uniform(-.04, .04), r.uniform(-.2, .2) * (d - .15)
        size, part = r.uniform(.17, .25), r.choice(('leaf_a', 'leaf_b', 'leaf_c', 'leaf_d'))
        bm = B.bm
        before = set(bm.faces)
        for tier, (m, rise) in enumerate(((9, .25), (8, .7), (6, 1.3))):
            for k in range(m):
                a = 2 * math.pi * (k + .5 * tier) / m + r.uniform(-.15, .15)
                L = size * (1 - .24 * tier) * r.uniform(.85, 1.1)
                out, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
                at = lambda t, s: Vector((cx, cy, h + .02 + tier * .05)) + out * L * t * math.cos(rise * .8) + side * L * .24 * s + Vector((0, 0, L * (t * rise - t * t * .35)))
                q = [bm.verts.new(at(*p)) for p in ((.04, 0), (.5, -1), (1, 0), (.5, 1))]
                bm.faces.new(q)
        B.tag_raw(before, part, smooth=False)


MODELS = dict(
    bed=bed, nightstand=K.nightstand, chair=chair, sofa_l=sofa_l, coffee_table=coffee_table, rug_round=K.rug_round,
    dining_set=K.dining_set, dining_pair=dining_pair, toilet=K.toilet, wardrobe=wardrobe, tall_cabinet=tall_cabinet, low_cabinet=low_cabinet, books=book_row,
    flowers=flowers, table_lamp=lamp, tv_console=tv_console, sofa=sofa, coffee_stone=coffee_stone, office_chair=office_chair,
    computer=computer, desk=desk, work_desk=work_desk, kitchen_run=kitchen, appliance_tall=appliance_tall, fridge=fridge,
    basin_rect=basin_rect, basin_oval=basin_oval, shower_set=shower_set, shrubs=shrubs, rug=rug, plant=K.plant)
