"""由 showroom-3d 的 bl_furniture.py 減面而來，高櫃與剖切版本在 models.py。
參數化傢俱、設備（Blender 內執行）。尺寸由傢配圖的外框決定。
局部座標：x＝寬、y＝深（-y 正面、+y 靠牆）、z 由地板往上。部位名稱＝材質名稱（materials.yaml）。
簽名：fn(B, w, d, o)；o 是選項（H＝該處天花／梁下高度…）。
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from prims import (Builder, blob, bowl, box, ellipse, ellipsoid, lathe, legs4, loft, loft3, pillow, prism, quad, rbox, rod,
                      rrect, slab_with_hole, tube)


def sub(B, fn, w, d, o, x=0.0, y=0.0, z=0.0, yaw=0.0):
    """把另一個模型放進 B（平移＋繞 z 旋轉）。"""
    T = Builder()
    fn(T, w, d, o)
    me = bpy.data.meshes.new("tmp")
    T.bm.to_mesh(me)
    T.bm.free()
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    me.transform(m)
    before = set(B.bm.faces)
    B.bm.from_mesh(me)
    remap = [B.idx(p) for p in T.parts]
    for f in B.bm.faces:
        if f not in before:
            f.material_index = remap[f.material_index]
    bpy.data.meshes.remove(me)


# ── 小物 ─────────────────────────────────────────────────────

def vase(B, x, y, z, h=0.26, r=0.06, part="vase"):
    lathe(B, part, [(0, z), (r * 0.55, z), (r, z + h * 0.35), (r * 0.8, z + h * 0.7), (r * 0.38, z + h * 0.9), (r * 0.45, z + h), (0, z + h - 0.01)],
          x, y, seg=14)


def books(B, x, y, z, n=3, yaw=0.0):
    zz = z
    for i in range(n):
        wv, dv, hv = 0.24 - 0.02 * i, 0.17 - 0.012 * i, 0.028 + 0.006 * (i % 2)
        rbox(B, ("decor_a", "decor_b", "decor_c")[i % 3], x - wv / 2, x + wv / 2, y - dv / 2, y + dv / 2, zz, zz + hv, r=0.003, seg=1, yaw=yaw + 9 * i)
        zz += hv


def table_lamp(B, w, d, o, z0=0.0, x=0.0, y=0.0):
    lathe(B, "ceramic_warm", [(0, z0), (0.06, z0), (0.07, z0 + 0.02), (0.045, z0 + 0.12), (0.06, z0 + 0.2), (0.015, z0 + 0.24), (0.012, z0 + 0.3), (0, z0 + 0.3)], x, y, seg=14)
    lathe(B, "lamp_shade", [(0.1, z0 + 0.29), (0.13, z0 + 0.29), (0.105, z0 + 0.47), (0.1, z0 + 0.47), (0.0, z0 + 0.465)], x, y, seg=18)
    o.setdefault("_lamps", []).append((x, y, z0 + 0.38, "table"))


def plant(B, w, d, o, z0=0.0, x=0.0, y=0.0, scale=1.0):
    r = min(w, d, 0.6) * 0.3 * scale
    h = 0.42 * scale
    lathe(B, "pot", [(0, z0), (r * 0.7, z0), (r, z0 + h), (r * 0.9, z0 + h), (r * 0.86, z0 + h - 0.03), (0, z0 + h - 0.03)], x, y, seg=16)
    bm = B.bm
    before = set(bm.faces)
    n = 16
    for k in range(n):
        phi = 2 * math.pi * k / n + 0.35 * (k % 3)
        L = (0.75 + 0.3 * ((k * 7) % 5) / 4) * scale
        lean = 0.35 + 0.5 * ((k * 3) % 4) / 3
        wd = 0.11 * scale
        prev = None
        for s in range(7):
            t = s / 6
            rr = L * lean * t
            zz = z0 + h - 0.04 + L * (t * (1 - 0.55 * lean * t))
            c = Vector((x + rr * math.cos(phi), y + rr * math.sin(phi), zz))
            half = wd * math.sin(math.pi * min(t * 1.15 + 0.08, 1.0)) * 0.5 + 0.004
            side = Vector((-math.sin(phi), math.cos(phi), 0)) * half
            cur = (bm.verts.new(c - side), bm.verts.new(c + side))
            if prev:
                bm.faces.new((prev[0], prev[1], cur[1], cur[0]))
            prev = cur
    B.tag_raw(before, "plant_leaf", smooth=True)


# ── 臥室 ─────────────────────────────────────────────────────

def bed(B, w, d, o):
    hb, yh = 0.09, d / 2
    box(B, "metal_black", -w / 2 + 0.1, w / 2 - 0.1, -d / 2 + 0.1, yh - hb - 0.1, 0, 0.1)
    rbox(B, "fabric_headboard", -w / 2 - 0.035, w / 2 + 0.035, -d / 2 - 0.035, yh - hb, 0.08, 0.3, r=0.035)
    rbox(B, "fabric_bed", -w / 2, w / 2, -d / 2, yh - hb - 0.005, 0.28, 0.52, r=0.06, seg=3)
    yd1 = yh - hb - 0.62
    rbox(B, "fabric_duvet", -w / 2 - 0.045, w / 2 + 0.045, -d / 2 - 0.03, yd1, 0.34, 0.585, r=0.075, seg=3)
    rbox(B, "fabric_duvet", -w / 2 - 0.045, w / 2 + 0.045, yd1 - 0.3, yd1 + 0.03, 0.555, 0.625, r=0.03, seg=2)
    rbox(B, "fabric_accent", -w / 2 - 0.055, w / 2 + 0.055, -d / 2 + 0.1, -d / 2 + 0.52, 0.572, 0.606, r=0.015)
    pw = min(0.7, w / 2 - 0.05)
    for sx in (-1, 1):
        pillow(B, "fabric_bed", sx * w / 4, yh - hb - 0.33, 0.52, pw, 0.42, thick=0.17, flat=True)
        pillow(B, "fabric_pillow", sx * w / 4, yh - hb - 0.1, 0.5, pw - 0.06, 0.42, thick=0.15, tilt=-22)
    pillow(B, "fabric_accent", 0, yh - hb - 0.52, 0.575, 0.5, 0.28, thick=0.13, flat=True)
    H, W = 1.08, w + 0.04
    n = max(3, round(W / 0.3))
    box(B, "fabric_headboard", -W / 2, W / 2, yh - 0.03, yh, 0.0, H)
    for i in range(n):
        x0 = -W / 2 + W * i / n
        rbox(B, "fabric_headboard", x0 + 0.004, x0 + W / n - 0.004, yh - hb, yh - 0.02, 0.1, H, r=0.03)


def nightstand(B, w, d, o):
    w, d = min(w, 0.5), min(d, 0.42)
    legs4(B, "metal_black", w, d, 0.14, inset=0.04, r0=0.012, r1=0.01)
    rbox(B, "wood_oak", -w / 2, w / 2, -d / 2, d / 2, 0.14, 0.48, r=0.008, seg=1)
    for z0, z1 in ((0.155, 0.3), (0.31, 0.465)):
        box(B, "wood_oak", -w / 2 + 0.012, w / 2 - 0.012, -d / 2 - 0.006, -d / 2, z0, z1)
        box(B, "brass", -0.05, 0.05, -d / 2 - 0.016, -d / 2 - 0.006, z1 - 0.03, z1 - 0.02)
    table_lamp(B, w, d, o, z0=0.48, x=0.0, y=0.05)


def wardrobe(B, w, d, o):
    H = min(o.get("H", 2.4), 2.4) - 0.01
    box(B, "metal_black", -w / 2 + 0.01, w / 2 - 0.01, -d / 2 + 0.05, d / 2, 0, 0.08)
    box(B, "wood_oak", -w / 2, w / 2, -d / 2 + 0.022, d / 2, 0.08, H)
    n = max(2, round(w / 0.5))
    for i in range(n):
        x0 = -w / 2 + w * i / n
        box(B, "wood_oak", x0 + 0.002, x0 + w / n - 0.002, -d / 2, -d / 2 + 0.02, 0.085, H - 0.004)
        hx = x0 + w / n - 0.04 if i % 2 == 0 else x0 + 0.04
        box(B, "brass", hx - 0.006, hx + 0.006, -d / 2 - 0.022, -d / 2, 0.95, 1.35)


def desk(B, w, d, o):
    """靠牆書桌／化妝桌：桌面＋一側抽屜、一側側板。"""
    d = max(d, 0.45)
    zt = 0.75
    rbox(B, "wood_oak", -w / 2, w / 2, -d / 2, d / 2, zt - 0.04, zt, r=0.004, seg=1)
    box(B, "wood_oak", -w / 2, -w / 2 + 0.03, -d / 2 + 0.02, d / 2, 0, zt - 0.04)
    dw = min(0.36, w * 0.36)
    box(B, "lacquer_white", w / 2 - dw, w / 2, -d / 2 + 0.03, d / 2, 0.1, zt - 0.04)
    box(B, "metal_black", w / 2 - dw + 0.02, w / 2 - 0.02, -d / 2 + 0.06, d / 2, 0, 0.1)
    for z0, z1 in ((0.11, 0.4), (0.41, zt - 0.05)):
        box(B, "lacquer_white", w / 2 - dw + 0.004, w / 2 - 0.004, -d / 2 + 0.015, -d / 2 + 0.03, z0, z1)
    books(B, -w / 2 + 0.22, d / 2 - 0.13, zt, n=3, yaw=8)
    if w > 0.9:
        vase(B, w / 2 - 0.14, d / 2 - 0.12, zt, h=0.2, r=0.05)


def chair(B, w, d, o):
    w, d = min(w, 0.5), min(d, 0.54)
    legs4(B, "metal_black", w, d, 0.42, inset=0.05, r0=0.014, r1=0.009, splay=-0.025)
    rbox(B, "fabric_chair", -w / 2, w / 2, -d / 2, d / 2 - 0.04, 0.4, 0.48, r=0.035, seg=3)
    R = w * 0.72
    for k in range(-2, 3):
        a = math.radians(k * 17)
        x = R * math.sin(a)
        y = d / 2 - 0.035 - R * (1 - math.cos(a))
        rbox(B, "fabric_chair", x - R * 0.165, x + R * 0.165, y - 0.028, y + 0.028, 0.5, 0.84, r=0.026, seg=2, yaw=-k * 17, tilt=-7)
    for sx in (-1, 1):
        tube(B, "metal_black", [(sx * R * 0.55, d / 2 - 0.1, 0.44), (sx * R * 0.57, d / 2 - 0.085, 0.56)], 0.011, seg=12)


# ── 客餐廳 ───────────────────────────────────────────────────

def sofa_l(B, w, d, o):
    """L 型沙發：靠背在 +y，貴妃椅在 -x 側往前伸（mirror 後在 +x）。"""
    D0 = min(1.0, d * 0.63)
    back, arm = 0.26, 0.2
    cw = min(1.05, max(0.8, w * 0.34))
    x0, x1, y1, yc = -w / 2, w / 2, d / 2, -d / 2
    yf = y1 - D0
    box(B, "metal_black", x0 + 0.07, x1 - 0.07, yf + 0.07, y1 - 0.07, 0, 0.06)
    box(B, "metal_black", x0 + 0.07, x0 + cw - 0.07, yc + 0.07, yf + 0.07, 0, 0.06)
    rbox(B, "fabric_sofa", x0, x1, yf, y1, 0.06, 0.27, r=0.04, seg=3)
    rbox(B, "fabric_sofa", x0, x0 + cw, yc, yf + 0.06, 0.06, 0.27, r=0.04, seg=3)
    rbox(B, "fabric_sofa", x0, x1, y1 - back, y1, 0.2, 0.68, r=0.08, seg=3)
    rbox(B, "fabric_sofa", x1 - arm, x1, yf, y1 - 0.1, 0.2, 0.58, r=0.08, seg=3)
    rbox(B, "fabric_sofa", x0 + 0.012, x0 + cw - 0.008, yc + 0.012, y1 - back + 0.02, 0.265, 0.43, r=0.065, seg=3)
    inner = (x1 - arm) - (x0 + cw)
    n = max(1, round(inner / 0.9))
    for i in range(n):
        xs = x0 + cw + inner * i / n
        rbox(B, "fabric_sofa", xs + 0.008, xs + inner / n - 0.008, yf + 0.012, y1 - back + 0.02, 0.265, 0.43, r=0.065, seg=3)
    total = (x1 - arm) - x0
    m = max(2, round(total / 0.9))
    for i in range(m):
        xs = x0 + total * i / m
        rbox(B, "fabric_sofa", xs + 0.015, xs + total / m - 0.015, y1 - back - 0.17, y1 - back + 0.03, 0.42, 0.82, r=0.075, seg=3, tilt=-11)
    pillow(B, "fabric_pillow", x0 + 0.3, y1 - back - 0.26, 0.43, 0.46, 0.46, thick=0.15, tilt=-20, yaw=10)
    pillow(B, "fabric_accent", x0 + 0.62, y1 - back - 0.3, 0.43, 0.4, 0.4, thick=0.14, tilt=-24, yaw=-8)
    pillow(B, "fabric_pillow", x1 - arm - 0.3, y1 - back - 0.26, 0.43, 0.46, 0.46, thick=0.15, tilt=-20, yaw=-12)
    rbox(B, "fabric_accent", x0 + 0.1, x0 + cw - 0.12, yc + 0.06, yc + 0.5, 0.425, 0.45, r=0.012)


def coffee_table(B, w, d, o):
    prism(B, "wood_oak", blob(w * 0.66, d * 0.74, wob=0.045, cx=-w * 0.16, cy=d * 0.1, ph=0.7), 0.0, 0.33, rim=0.045, seg=3)
    prism(B, "marble_white", blob(w * 0.46, d * 0.5, wob=0.05, cx=w * 0.26, cy=-d * 0.22, ph=2.1), 0.0, 0.25, rim=0.035, seg=3)
    lathe(B, "wood_oak", [(0, 0.33), (0.14, 0.33), (0.16, 0.345), (0.15, 0.35), (0, 0.342)], -w * 0.2, d * 0.14, seg=18)
    ellipsoid(B, "ceramic_warm", (-w * 0.22, d * 0.15, 0.375), 0.045, 0.045, 0.035, seg=10)
    books(B, -w * 0.05, d * 0.0, 0.33, n=2, yaw=-20)


def rug_round(B, w, d, o):
    r = min(w, d) / 2
    fur = "fur" in o.get("block", "").lower()
    pts = [(rr * math.cos(a), rr * math.sin(a)) for a, rr in
           ((2 * math.pi * k / 48, r * (1 + (0.01 * math.sin(k * 13.3 / 2.5) if fur else 0))) for k in range(48))]
    prism(B, "rug_fur" if fur else "rug", pts, 0.0, 0.03 if fur else 0.014, rim=0.008 if fur else 0.005, seg=1)


def tv_console(B, w, d, o):
    """懸浮電視櫃＋壁掛電視＋電視牆飾板（背靠 +y）。"""
    H = min(o.get("H", 2.4), 2.4)
    yb = d / 2
    box(B, "accent_wall", -w / 2 - 0.12, w / 2 + 0.12, yb - 0.025, yb, 0.0, H)
    dd = d - 0.035
    prism(B, "wood_oak", rrect(w, dd, dd / 2 - 0.004, n=5, cy=-0.02), 0.24, 0.5, rim=0.012, seg=1)
    prism(B, "marble_white", rrect(w + 0.02, dd + 0.02, dd / 2 + 0.004, n=5, cy=-0.02), 0.5, 0.525, rim=0.006, seg=1)
    box(B, "led", -w / 2 + 0.25, w / 2 - 0.25, yb - 0.07, yb - 0.03, 0.226, 0.24)
    tw = min(1.66, w * 0.6)
    th = tw * 0.5625
    rbox(B, "metal_black", -tw / 2 - 0.008, tw / 2 + 0.008, yb - 0.075, yb - 0.025, 1.0, 1.016 + th, r=0.005, seg=1)
    quad(B, "screen", [(-tw / 2, yb - 0.0765, 1.008), (tw / 2, yb - 0.0765, 1.008), (tw / 2, yb - 0.0765, 1.008 + th), (-tw / 2, yb - 0.0765, 1.008 + th)])
    rbox(B, "metal_black", -0.45, 0.45, yb - 0.14, yb - 0.06, 0.527, 0.585, r=0.012, seg=1)
    vase(B, -w / 2 + 0.3, -0.02, 0.525, h=0.3, r=0.065)
    vase(B, -w / 2 + 0.48, 0.0, 0.525, h=0.18, r=0.05, part="ceramic_warm")
    books(B, w / 2 - 0.4, -0.02, 0.525, n=3, yaw=12)


def sideboard(B, w, d, o):
    box(B, "metal_black", -w / 2 + 0.03, w / 2 - 0.03, -d / 2 + 0.05, d / 2, 0, 0.1)
    box(B, "wood_oak", -w / 2, w / 2, -d / 2 + 0.02, d / 2, 0.1, 0.82)
    n = max(2, round(w / 0.55))
    for i in range(n):
        x0 = -w / 2 + w * i / n
        box(B, "wood_oak", x0 + 0.002, x0 + w / n - 0.002, -d / 2, -d / 2 + 0.02, 0.105, 0.815)
    rbox(B, "marble_white", -w / 2 - 0.005, w / 2 + 0.005, -d / 2 - 0.01, d / 2, 0.82, 0.845, r=0.004, seg=1)
    # 唱盤、花器、書
    rbox(B, "wood_dark", -w / 2 + 0.15, -w / 2 + 0.6, -0.16, 0.16, 0.845, 0.92, r=0.008, seg=1)
    lathe(B, "metal_black", [(0, 0.92), (0.14, 0.92), (0.14, 0.928), (0, 0.928)], -w / 2 + 0.34, 0.0, seg=22)
    vase(B, 0.1, 0.02, 0.845, h=0.34, r=0.07)
    vase(B, 0.32, -0.02, 0.845, h=0.2, r=0.055, part="ceramic_warm")
    books(B, w / 2 - 0.5, 0.0, 0.845, n=3, yaw=-10)
    table_lamp(B, 0, 0, o, z0=0.845, x=w / 2 - 0.2, y=0.03)


def shoe_cabinet(B, w, d, o):
    H = min(o.get("H", 2.4), 2.4) - 0.01
    box(B, "metal_black", -w / 2 + 0.01, w / 2 - 0.01, -d / 2 + 0.04, d / 2, 0, 0.08)
    box(B, "lacquer_white", -w / 2, w / 2, -d / 2 + 0.02, d / 2, 0.08, H)
    n = max(2, round(w / 0.42))
    for i in range(n):
        x0 = -w / 2 + w * i / n
        for z0, z1 in ((0.085, 0.92), (1.22, H - 0.004)):
            box(B, "lacquer_white", x0 + 0.002, x0 + w / n - 0.002, -d / 2, -d / 2 + 0.02, z0, z1)
    box(B, "wood_oak", -w / 2 + 0.02, w / 2 - 0.02, -d / 2 + 0.03, d / 2 - 0.01, 0.925, 0.945)   # 中段開放層板
    box(B, "wood_oak", -w / 2 + 0.02, w / 2 - 0.02, d / 2 - 0.03, d / 2 - 0.021, 0.945, 1.215)
    box(B, "led", -w / 2 + 0.05, w / 2 - 0.05, -d / 2 + 0.05, -d / 2 + 0.07, 1.205, 1.214)
    vase(B, -w / 4, 0.02, 0.945, h=0.2, r=0.045)


def side_cabinet(B, w, d, o):
    legs4(B, "metal_black", w, d, 0.16, inset=0.04, r0=0.012, r1=0.01)
    rbox(B, "wood_oak", -w / 2, w / 2, -d / 2, d / 2, 0.16, 0.76, r=0.006, seg=1)
    for i in range(2):
        x0 = -w / 2 + w * i / 2
        box(B, "wood_oak", x0 + 0.01, x0 + w / 2 - 0.01, -d / 2 - 0.006, -d / 2, 0.175, 0.745)
    plant(B, 0.5, 0.5, o, z0=0.76, x=0.0, y=0.0, scale=0.55)


def dining_set(B, w, d, o):
    """餐桌（長邊沿 x）＋四張椅。"""
    L = w
    td = max(0.75, min(0.85, d - 0.5))
    rbox(B, "marble_white", -L / 2, L / 2, -td / 2, td / 2, 0.715, 0.75, r=0.01, seg=2)
    for sx in (-1, 1):
        rbox(B, "metal_black", sx * (L / 2 - 0.3) - 0.03, sx * (L / 2 - 0.3) + 0.03, -td / 2 + 0.12, td / 2 - 0.12, 0.02, 0.715, r=0.008, seg=1)
        rbox(B, "metal_black", sx * (L / 2 - 0.3) - 0.2, sx * (L / 2 - 0.3) + 0.2, -td / 2 + 0.1, td / 2 - 0.1, 0.0, 0.02, r=0.006, seg=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            sub(B, chair, 0.48, 0.52, o, x=sx * L / 4, y=sy * (td / 2 + 0.1), yaw=0 if sy > 0 else 180)
    vase(B, 0.0, 0.0, 0.75, h=0.24, r=0.07, part="ceramic_warm")


# ── 衛浴 ─────────────────────────────────────────────────────

def _sring(a, bb, bf, kb, kf, yc, n=24):
    """馬桶的水平外框：後半（-y）長 bb、方度 kb；前半（+y）長 bf、圓度 kf（超橢圓）。"""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n - math.pi / 2          # 從正後方開始，各圈頂點對齊
        c, s_ = math.cos(t), math.sin(t)
        k = kf if s_ > 0 else kb
        x = a * math.copysign(abs(c) ** (2 / k), c)
        y = yc + (bf if s_ > 0 else bb) * math.copysign(abs(s_) ** (2 / k), s_)
        pts.append((x, y))
    return pts


def _sx(a, bb, bf, kb, kf, yc, y):
    """超橢圓上 y 處的 x（側面分模線用）。"""
    if y >= yc:
        v, k = min(0.999, (y - yc) / bf), kf
    else:
        v, k = min(0.999, (yc - y) / bb), kb
    return a * (1 - v ** k) ** (1 / k)


def toilet(B, w, d, o):
    """TOTO CES75110ATW（G5）一體式智慧馬桶：W386 × D721 × H518 mm。
    蛋形筒裙（下緣往內收）、扁平大馬桶蓋、後方較高的機身、鉸鏈處灰色弧形飾條、側面直向分模線。
    先以 +y 為正面建模，最後翻成 -y 正面；背面貼齊圖塊的牆側。"""
    W, D, H = o.get("W", 0.386), o.get("D", 0.721), o.get("Hh", 0.518)
    back = -d / 2                       # 圖塊的牆側
    a0 = W / 2
    bb = 0.30                           # 中心到背面
    yc = back + bb
    bf0 = D - bb                        # 中心到前緣（頂部）
    zr = 0.40                           # 本體上緣（座圈下）
    # 本體：z、前緣比例、寬度比例（越往下越往內收，背面維持垂直）
    prof = [(0.000, 0.60, 0.80), (0.012, 0.645, 0.82), (0.05, 0.71, 0.855), (0.11, 0.78, 0.89), (0.18, 0.845, 0.925),
            (0.25, 0.90, 0.955), (0.31, 0.945, 0.978), (0.355, 0.977, 0.992), (0.385, 0.995, 0.999), (zr, 1.0, 1.0)]
    rings = [(z, _sring(a0 * sa, bb, bf0 * sf - 0.006, 7, 2.25, yc)) for z, sf, sa in prof]
    loft(B, "ceramic", rings)
    # 座圈（下）與馬桶蓋：前緣略超出本體；蓋子頂面接近水平、到鉸鏈處微升，後端塞進機身前緣下方
    ylb = back + 0.33
    ylc = ylb + 0.09
    bfl = (back + D + 0.004) - ylc
    al = a0 - 0.002
    prism(B, "toilet_seat", _sring(al * 0.985, 0.09, bfl * 0.985, 2.6, 2.25, ylc), zr - 0.002, zr + 0.022, rim=0.006, seg=2)
    yfr = back + D
    rise = 0.012

    def lift(y):
        t = min(1.0, max(0.0, (yfr - y) / (yfr - ylb)))
        return rise * (t ** 2.0)
    lid = [(0.000, 0.978), (0.004, 0.996), (0.010, 1.0), (0.028, 0.994), (0.038, 0.968), (0.043, 0.915), (0.046, 0.80)]
    loft3(B, "ceramic", [[(x, y, zr + 0.024 + dz + lift(y) * (1 if dz > 0.02 else 0.6)) for x, y in _sring(al * k, 0.09 * k, bfl * k, 2.6, 2.25, ylc)]
                         for dz, k in lid])
    # 後方機身：與本體同寬；前緣由座圈高度（較前）往上後退成弧面，頂面圓角
    zt = H
    # 前緣由蓋子高度往上後退成斜坡（鉸鏈蓋），頂面圓角（多圈內插，曲面才平順）
    hb = [(zr, 0.45, 1.0)]
    z0h = zr + 0.048
    for i in range(15):
        t = i / 14
        e = t * t * (3 - 2 * t)
        hb.append((z0h + (zt - z0h) * (1 - (1 - t) ** 1.25), 0.44 - 0.162 * e ** 0.85, 1 - 0.09 * t ** 7))
    def hring(L, k):
        return _sring(a0 * k - 0.002, L / 2, L / 2, 7, 3.0, back + 0.003 + L / 2)
    faces = loft(B, "ceramic", [(z, hring(L, k)) for z, L, k in hb], cap_top=False)
    # 機身頂面：另外封口（圓角內收）
    prism(B, "ceramic", hring(hb[-1][1], hb[-1][2] * 0.999), zt - 0.0005, zt, rim=0, seg=1)
    # 蓋子與機身之間的灰色弧形飾條：貼在鉸鏈蓋斜坡的兩側邊緣，從頂面往前下方彎到蓋子高度
    for sx in (-1, 1):
        pts = []
        for z, L, k in hb[1:-1]:
            A = a0 * k - 0.002
            x = A * 0.9
            yh = back + 0.003 + L / 2 + (L / 2) * (1 - 0.9 ** 3.0) ** (1 / 3.0)
            pts.append((sx * x, yh + 0.0015, z + 0.0015))
        tube(B, "toilet_accent", pts, 0.0055, seg=10)
    # 鉸鏈側的感應窗（深色小片）
    for sx in (-1, 1):
        x = sx * (a0 - 0.004)
        rbox(B, "appliance_black", x - 0.004, x + 0.004, back + 0.375, back + 0.43, zr + 0.01, zr + 0.022, r=0.003, seg=2)
    # 側面直向分模線（細溝）
    for sx in (-1, 1):
        seam = []
        for z, sf, sa in prof[1:-1]:
            ys = yc + 0.085 + (1 - (z / zr)) * 0.015
            x = _sx(a0 * sa, bb, bf0 * sf, 7, 2.25, yc, ys) + 0.0006
            seam.append((sx * x, ys, z))
        tube(B, "toilet_seam", seam, 0.0011, seg=6)
    B.transform(Matrix.Scale(-1, 4, (0, 1, 0)), flip=True)


def _faucet(B, x, y, z, h=0.16, reach=0.13):
    lathe(B, "chrome", [(0, z), (0.024, z), (0.024, z + 0.012), (0.018, z + 0.02), (0, z + 0.02)], x, y, seg=10)
    rbox(B, "chrome", x - 0.019, x + 0.019, y - 0.019, y + 0.019, z + 0.01, z + h, r=0.005, seg=1)
    rbox(B, "chrome", x - 0.018, x + 0.018, y - reach, y + 0.01, z + h - 0.045, z + h - 0.02, r=0.005, seg=1)
    rbox(B, "chrome", x - 0.014, x + 0.014, y - 0.04, y + 0.02, z + h, z + h + 0.012, r=0.004, seg=1)


def _vanity(B, w, d, o, oval):
    zt, th, n = 0.85, 0.15, 10
    outer = rrect(w, d, 0.004, n=n)
    cnt = 4 * (n + 1)
    if oval:
        inner = ellipse(min(0.27, w * 0.34), min(0.19, d * 0.33), n=cnt, cy=-0.03, a0=math.atan2(d, w) * 0.6)
    else:
        inner = rrect(min(0.56, w * 0.7), min(0.36, d * 0.6), 0.05, n=n, cy=-0.03)
    slab_with_hole(B, "stone_black", outer, inner, zt - th, zt)
    bowl(B, "ceramic", inner, zt - 0.003, 0.13)
    _faucet(B, 0.0, d / 2 - 0.085, zt)
    mw, mh, mz = w * 0.96, 0.98, 1.12
    yb = d / 2
    for (xa, xb, za, zb) in ((-mw / 2, mw / 2, mz, mz + 0.06), (-mw / 2, mw / 2, mz + mh - 0.06, mz + mh),
                             (-mw / 2, -mw / 2 + 0.06, mz + 0.06, mz + mh - 0.06), (mw / 2 - 0.06, mw / 2, mz + 0.06, mz + mh - 0.06)):
        rbox(B, "bronze", xa, xb, yb - 0.035, yb, za, zb, r=0.01, seg=1)
    box(B, "led", -mw / 2 + 0.04, mw / 2 - 0.04, yb - 0.03, yb - 0.012, mz + mh + 0.004, mz + mh + 0.016)     # 鏡頂燈帶
    quad(B, "mirror", [(-mw / 2 + 0.05, yb - 0.012, mz + 0.05), (mw / 2 - 0.05, yb - 0.012, mz + 0.05),
                       (mw / 2 - 0.05, yb - 0.012, mz + mh - 0.05), (-mw / 2 + 0.05, yb - 0.012, mz + mh - 0.05)])


def basin_rect(B, w, d, o):
    _vanity(B, w, d, o, False)


def basin_oval(B, w, d, o):
    _vanity(B, w, d, o, True)


def shower_set(B, w, d, o):
    """恆溫龍頭＋滑桿＋蓮蓬頭（牆在 +y）。"""
    yb = d / 2
    if o.get("hex"):                      # 淋浴區牆面花磚
        hw = o.get("hex_w", 0.88) / 2
        box(B, o["hex"], -hw, hw, yb - 0.006, yb, 0.0, o.get("H", 2.3))
    rod(B, "chrome", (-0.14, yb - 0.05, 1.0), (0.14, yb - 0.05, 1.0), 0.021, seg=10)
    for sx in (-1, 1):
        rod(B, "chrome", (sx * 0.09, yb, 1.0), (sx * 0.09, yb - 0.05, 1.0), 0.016, seg=8)
        rod(B, "chrome", (sx * 0.14, yb - 0.05, 1.0), (sx * 0.175, yb - 0.05, 1.0), 0.024, seg=10)
    rod(B, "chrome", (0.2, yb - 0.05, 1.1), (0.2, yb - 0.05, 1.85), 0.011, seg=8)
    for z in (1.1, 1.85):
        rod(B, "chrome", (0.2, yb, z), (0.2, yb - 0.05, z), 0.012, seg=8)
    tube(B, "chrome", [(0.2, yb - 0.06, 1.72), (0.2, yb - 0.12, 1.78), (0.2, yb - 0.2, 1.8)], [0.014, 0.016, 0.02], seg=8)
    lathe(B, "chrome", [(0, 1.775), (0.055, 1.775), (0.06, 1.79), (0.02, 1.81), (0, 1.81)], 0.2, yb - 0.24, seg=14)
    tube(B, "metal_black", [(0.0, yb - 0.05, 0.98), (0.04, yb - 0.09, 0.8), (0.16, yb - 0.1, 0.95), (0.2, yb - 0.08, 1.7)], 0.007, seg=6)


# ── 廚房 ─────────────────────────────────────────────────────

def _kitchen_layout(w, o):
    """回傳 [(x0, x1, kind)]，kind：filler／sink／cook／door。"""
    sx, cx = o.get("sink_x"), o.get("cook_x")
    lay = o.get("layout")
    if lay:
        tot = sum(s[0] for s in lay)
        k = w / tot
        segs, x = [], -w / 2
        for ln, kind in lay:
            segs.append([x, x + ln * k, kind]); x += ln * k
        if sx is not None:                       # layout 從水槽那一端排起
            sc = next(((a + b) / 2 for a, b, kd in segs if kd == "sink"), None)
            if sc is not None and (sc > 0) != (sx > 0):
                segs = [[-b, -a, kd] for a, b, kd in reversed(segs)]
        return segs
    marks = []
    if sx is not None:
        marks.append((max(-w / 2, sx - 0.4), min(w / 2, sx + 0.4), "sink"))
    if cx is not None:
        marks.append((max(-w / 2, cx - 0.45), min(w / 2, cx + 0.45), "cook"))
    marks.sort()
    segs, x = [], -w / 2
    for a, b, kd in marks + [(w / 2, w / 2, None)]:
        gap = a - x
        if gap > 0.02:
            if gap <= 0.15:
                segs.append([x, a, "filler"])
            else:
                n = max(1, math.ceil(gap / 0.6))
                for i in range(n):
                    segs.append([x + gap * i / n, x + gap * (i + 1) / n, "door"])
        if kd:
            segs.append([a, b, kd])
        x = max(x, b)
    return segs


def kitchen_run(B, w, d, o):
    """一字型廚具（背靠 +y）：下櫃、檯面、水槽、爐、背牆磚、吊櫃、烘碗機、隱藏式油煙機、頂封板。"""
    H = min(o.get("H", 2.4), 2.4)
    yb, yf = d / 2, -d / 2
    zc, pl, zg = 0.87, 0.10, 0.80
    segs = _kitchen_layout(w, o)
    box(B, "metal_black", -w / 2, w / 2, yf + 0.06, yb, 0, pl)
    box(B, "kitchen_front", -w / 2, w / 2, yf + 0.022, yb, pl, zc - 0.04)
    box(B, "metal_black", -w / 2, w / 2, yf + 0.012, yf + 0.022, zg, zc - 0.04)            # 無把手溝槽
    for x0, x1, kd in segs:
        if kd == "cook":
            for z0, z1 in ((pl + 0.003, pl + 0.46), (pl + 0.466, zg - 0.003)):
                box(B, "kitchen_front", x0 + 0.002, x1 - 0.002, yf, yf + 0.02, z0, z1)
        elif kd == "filler":
            box(B, "kitchen_front", x0, x1, yf, yf + 0.02, pl + 0.003, zg - 0.003)
        else:
            n = 2 if (x1 - x0) > 0.62 else 1
            for i in range(n):
                xa = x0 + (x1 - x0) * i / n
                box(B, "kitchen_front", xa + 0.002, xa + (x1 - x0) / n - 0.002, yf, yf + 0.02, pl + 0.003, zg - 0.003)
    # 檯面（挖水槽孔）
    sxm = next(((a + b) / 2 for a, b, kd in segs if kd == "sink"), None)
    cxm = next(((a + b) / 2 for a, b, kd in segs if kd == "cook"), None)
    sx = o.get("sink_x", sxm)
    cx = o.get("cook_x", cxm)
    n = 8
    if sx is not None:
        inner = rrect(0.66, 0.4, 0.07, n=n, cx=sx, cy=0.02)
        slab_with_hole(B, "kitchen_counter", rrect(w, d + 0.02, 0.003, n=n, cy=-0.01), inner, zc - 0.04, zc)
        bowl(B, "steel", inner, zc - 0.002, 0.19, steps=((1.0, 0.0), (0.97, 0.5), (0.93, 1.0), (0.3, 1.0)))
        # 鵝頸龍頭
        fx, fy = sx + 0.0, yb - 0.075
        tube(B, "chrome", [(fx, fy, zc), (fx, fy, zc + 0.26), (fx, fy - 0.04, zc + 0.33), (fx, fy - 0.12, zc + 0.34), (fx, fy - 0.17, zc + 0.3), (fx, fy - 0.18, zc + 0.24)], 0.013, seg=8)
        rbox(B, "chrome", fx + 0.015, fx + 0.07, fy - 0.01, fy + 0.01, zc + 0.08, zc + 0.1, r=0.004, seg=1)
    else:
        box(B, "kitchen_counter", -w / 2, w / 2, yf - 0.02, yb, zc - 0.04, zc)
    if cx is not None:
        rbox(B, "appliance_black", cx - 0.375, cx + 0.375, -0.2, 0.22, zc, zc + 0.008, r=0.003, seg=1)
        for sxx in (-0.19, 0.19):
            lathe(B, "metal_black", [(0.055, zc + 0.008), (0.1, zc + 0.008), (0.1, zc + 0.03), (0.09, zc + 0.034), (0.055, zc + 0.034)], cx + sxx, 0.04, seg=16)
            lathe(B, "steel", [(0, zc + 0.008), (0.04, zc + 0.008), (0.04, zc + 0.022), (0, zc + 0.022)], cx + sxx, 0.04, seg=12)
            lathe(B, "metal_black", [(0, zc + 0.008), (0.02, zc + 0.008), (0.018, zc + 0.03), (0, zc + 0.03)], cx + sxx * 0.4, -0.15, seg=10)
    # 背牆磚、吊櫃
    z0w, z1w, dw = 1.544, min(2.206, H - 0.05), 0.35
    box(B, "kitchen_splash", -w / 2, w / 2, yb - 0.01, yb, zc, z0w)
    box(B, "kitchen_front", -w / 2, w / 2, yb - dw + 0.02, yb, z0w, z1w)
    for x0, x1, kd in segs:
        if kd == "sink":      # 烘碗機（黑玻璃）＋上掀門
            rbox(B, "appliance_black", x0 + 0.002, x1 - 0.002, yb - dw - 0.004, yb - dw + 0.02, z0w, z0w + 0.4, r=0.004, seg=1)
            box(B, "steel", x0 + 0.03, x1 - 0.03, yb - dw - 0.006, yb - dw, z0w + 0.012, z0w + 0.03)
            box(B, "kitchen_front", x0 + 0.002, x1 - 0.002, yb - dw, yb - dw + 0.02, z0w + 0.403, z1w)
        elif kd == "cook":    # 隱藏式油煙機
            box(B, "kitchen_front", x0 + 0.002, x1 - 0.002, yb - dw, yb - dw + 0.02, z0w, z1w)
            box(B, "steel", x0 + 0.01, x1 - 0.01, yb - dw - 0.03, yb - 0.02, z0w - 0.035, z0w)
        else:
            n = 2 if (x1 - x0) > 0.62 else 1
            for i in range(n):
                xa = x0 + (x1 - x0) * i / n
                box(B, "kitchen_front", xa + 0.002, xa + (x1 - x0) / n - 0.002, yb - dw, yb - dw + 0.02, z0w, z1w)
    if H - z1w > 0.03:
        box(B, "kitchen_front", -w / 2, w / 2, yb - dw + 0.01, yb, z1w, H)
    box(B, "led", -w / 2 + 0.05, w / 2 - 0.05, yb - 0.1, yb - 0.08, z0w - 0.006, z0w)


def appliance_tall(B, w, d, o):
    """電器高櫃：下門、烤箱、微波烤箱、上門。"""
    top = min(2.206, o.get("H", 2.4) - 0.05)
    yf = -d / 2
    box(B, "metal_black", -w / 2, w / 2, yf + 0.06, d / 2, 0, 0.1)
    box(B, "kitchen_front", -w / 2, w / 2, yf + 0.022, d / 2, 0.1, top)
    box(B, "kitchen_front", -w / 2 + 0.002, w / 2 - 0.002, yf, yf + 0.02, 0.103, 0.627)
    for z0, z1 in ((0.63, 1.08), (1.083, 1.46)):
        rbox(B, "appliance_black", -w / 2 + 0.003, w / 2 - 0.003, yf - 0.004, yf + 0.02, z0, z1, r=0.004, seg=1)
        box(B, "steel", -w / 2 + 0.05, w / 2 - 0.05, yf - 0.03, yf - 0.018, z1 - 0.07, z1 - 0.055)
        box(B, "screen", -w / 2 + 0.07, w / 2 - 0.07, yf - 0.005, yf - 0.004, z0 + 0.06, z1 - 0.11)
    box(B, "kitchen_front", -w / 2 + 0.002, w / 2 - 0.002, yf, yf + 0.02, 1.463, top - 0.003)
    if o.get("H", 2.4) - top > 0.03:
        box(B, "kitchen_front", -w / 2, w / 2, yf + 0.01, d / 2, top, min(o.get("H", 2.4), 2.4))


def fridge(B, w, d, o):
    h = 1.8
    yf = -d / 2
    rbox(B, "steel_dark", -w / 2 + 0.005, w / 2 - 0.005, yf + 0.06, d / 2 - 0.02, 0.02, h, r=0.01, seg=1)
    for sx in (-1, 1):
        xa, xb = (-w / 2 + 0.006, -0.003) if sx < 0 else (0.003, w / 2 - 0.006)
        rbox(B, "steel_dark", xa, xb, yf, yf + 0.058, 0.03, h - 0.005, r=0.008, seg=1)
        rbox(B, "steel", sx * 0.035 - 0.008, sx * 0.035 + 0.008, yf - 0.028, yf - 0.008, 0.75, 1.45, r=0.004, seg=1)


def cooktop(B, w, d, o):       # 併入 kitchen_run
    pass


def kitchen_sink(B, w, d, o):  # 併入 kitchen_run
    pass


# ── 現成模型（bl_asset_prep 處理過的 .blend）────────────────────

_ASSET_CACHE = {}


def asset(B, w, d, o):
    """把現成模型放進外框：fit＝stretch（寬深各自縮放，高度照寬度比例）或 uniform（等比，取較小邊）；
    height＝指定總高（公尺），沒給就依 fit 規則。"""
    path = o["asset_file"]
    if path not in _ASSET_CACHE:
        with bpy.data.libraries.load(path) as (src, dst):
            dst.objects = ["asset"]
        _ASSET_CACHE[path] = dst.objects[0].data
    me = _ASSET_CACHE[path]
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    W, D, H = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    if o.get("fit", "stretch") == "uniform":
        s = min(w / W, d / D)
        sx = sy = s
        sz = s
    else:
        sx, sy = w / W, d / D
        sz = sx
    if o.get("height"):
        sz = o["height"] / H
    m = Matrix.Diagonal((sx, sy, sz, 1.0))
    tmp = me.copy()
    tmp.transform(m)
    before = set(B.bm.faces)
    B.bm.from_mesh(tmp)
    # 模型自帶的 UV 要拿掉：否則輸出時會多出一組 UV，網頁讀光照貼圖會讀錯通道（傢俱變全黑）
    for lay in list(B.bm.loops.layers.uv.values()):
        B.bm.loops.layers.uv.remove(lay)
    import re as _re                     # 載入的材質若與場景同名會變成「名稱.001」：去掉尾碼
    remap = [B.idx(_re.sub(r"\.\d{3}$", "", mt.name) if mt else "fabric_sofa") for mt in tmp.materials]
    for fc in B.bm.faces:
        if fc not in before:
            fc.material_index = remap[fc.material_index] if remap else 0
            fc.smooth = True
    bpy.data.meshes.remove(tmp)


MODELS = {k: v for k, v in dict(
    bed=bed, nightstand=nightstand, wardrobe=wardrobe, desk=desk, chair=chair, sofa_l=sofa_l, coffee_table=coffee_table,
    rug_round=rug_round, tv_console=tv_console, sideboard=sideboard, shoe_cabinet=shoe_cabinet, side_cabinet=side_cabinet,
    dining_set=dining_set, toilet=toilet, basin_rect=basin_rect, basin_oval=basin_oval, shower_set=shower_set,
    kitchen_run=kitchen_run, appliance_tall=appliance_tall, fridge=fridge, plant=plant, table_lamp=table_lamp, asset=asset,
).items()}
SKIP = {"cooktop", "kitchen_sink"}
