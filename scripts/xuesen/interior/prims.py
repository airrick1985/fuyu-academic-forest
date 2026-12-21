"""由 showroom-3d 的 bl_prims.py 減面而來：俯視距離遠，圓角與分段都降低。
bmesh 基本形（Blender 內執行）。每個「部位」名稱就是材質名稱。
模型局部座標：x＝寬、y＝深（-y 是正面，+y 靠牆）、z 由地板 0 往上。網頁用，面數要省。
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


class Builder:
    def __init__(self):
        self.bm = bmesh.new()
        self.parts = []

    def idx(self, part):
        if part not in self.parts:
            self.parts.append(part)
        return self.parts.index(part)

    def tag(self, before, part, smooth=True):
        new = [f for f in self.bm.faces if f not in before]
        bmesh.ops.recalc_face_normals(self.bm, faces=new)
        i = self.idx(part)
        for f in new:
            f.material_index = i
            f.smooth = smooth
        return new

    def tag_raw(self, before, part, smooth=False):
        """不重算法線（開放曲面：地板、盆內側，面的方向由建立順序決定）。"""
        new = [f for f in self.bm.faces if f not in before]
        i = self.idx(part)
        for f in new:
            f.material_index = i
            f.smooth = smooth
        return new

    def transform(self, m, flip=False):
        bmesh.ops.transform(self.bm, matrix=m, verts=self.bm.verts)
        if flip:
            bmesh.ops.reverse_faces(self.bm, faces=self.bm.faces)

    def mesh(self, name, uv_world=None):
        """輸出網格。UV＝公尺盒狀投影（依面朝向取 xy、yz、xz），貼圖照實際尺寸重複。
        uv_world：轉到世界座標的矩陣（讓地板、牆的紋路跨物件連續）。"""
        bm = self.bm
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(56):
                e.smooth = False
        for f in bm.faces:
            if len(f.verts) > 4:
                f.smooth = False
        bm.normal_update()
        own = bm.loops.layers.uv.get("Own")              # 外來模型自帶的貼圖座標（見 assets.py）
        uv = bm.loops.layers.uv.new("UVMap")
        own = own and bm.loops.layers.uv["Own"]
        mine = self.parts.index("asset") if "asset" in self.parts else -1
        for f in bm.faces:
            if f.material_index == mine:
                for lp in f.loops:
                    lp[uv].uv = lp[own].uv
                continue
            n = f.normal if uv_world is None else (uv_world.to_3x3() @ f.normal)
            ax = max(range(3), key=lambda i: abs(n[i]))
            for lp in f.loops:
                co = lp.vert.co if uv_world is None else (uv_world @ lp.vert.co)
                lp[uv].uv = (co.x, co.y) if ax == 2 else (co.y, co.z) if ax == 0 else (co.x, co.z)
        if own:
            bm.loops.layers.uv.remove(own)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for p in self.parts:
            me.materials.append(get_mat(p))
        return me


_MATS = {}


def get_mat(name):
    """材質先以名稱佔位；bl_build 之後依 materials.json 填內容。"""
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
    return m


def add_object(B, name, coll, matrix=None, uv_world=None):
    me = B.mesh(name, uv_world=uv_world)
    ob = bpy.data.objects.new(name, me)
    if matrix is not None:
        ob.matrix_world = matrix
    coll.objects.link(ob)
    return ob


# ── 基本形 ───────────────────────────────────────────────────

def box(B, part, x0, x1, y0, y1, z0, z1, bevel=0.002):
    rbox(B, part, x0, x1, y0, y1, z0, z1)


def rbox(B, part, x0, x1, y0, y1, z0, z1, r=0.0, seg=2, tilt=0.0, yaw=0.0, roll=0.0):
    """圓角方塊。tilt 繞 x、roll 繞 y、yaw 繞 z（度）。"""
    bm = B.bm
    before = set(bm.faces)
    if x1 < x0: x0, x1 = x1, x0
    if y1 < y0: y0, y1 = y1, y0
    if z1 < z0: z0, z1 = z1, z0
    vs = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    for v in vs:
        v.co = Vector((x0 + (v.co.x + 0.5) * (x1 - x0), y0 + (v.co.y + 0.5) * (y1 - y0), z0 + (v.co.z + 0.5) * (z1 - z0)))
    r = min(r, (x1 - x0) / 2.05, (y1 - y0) / 2.05, (z1 - z0) / 2.05)
    r = r if r >= 0.012 else 0.0
    seg = 1 + (r >= 0.03) + (r >= 0.07)
    if r > 0.001:
        edges = list({e for v in vs for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=r, offset_type="OFFSET", segments=seg, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
        vs = list({v for f in bm.faces if f not in before for v in f.verts})
    if tilt or yaw or roll:
        c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        rot = Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(roll), 3, "Y") @ Matrix.Rotation(math.radians(tilt), 3, "X")
        bmesh.ops.rotate(bm, verts=vs, cent=c, matrix=rot)
    B.tag(before, part, smooth=r > 0.001)


def prism(B, part, pts, z0, z1, rim=0.0, seg=2):
    """平面外框（逆時針）擠出成柱體；rim＝上下緣倒角。"""
    bm = B.bm
    before = set(bm.faces)
    bot = [bm.verts.new((x, y, z0)) for x, y in pts]
    top = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    if rim > 0.001:
        edges = [bm.edges.get((ring[i], ring[(i + 1) % n])) for ring in (bot, top) for i in range(n)]
        bmesh.ops.bevel(bm, geom=[e for e in edges if e], offset=min(rim, (z1 - z0) / 2.05), offset_type="OFFSET",
                        segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
    B.tag(before, part)


def lathe(B, part, prof, cx=0.0, cy=0.0, seg=40, sx=1.0, sy=1.0):
    seg = max(8, seg * 2 // 3)
    """旋轉體：prof＝由下往上的 (半徑, 高度)；半徑 0 做成封口。"""
    bm = B.bm
    before = set(bm.faces)
    rings = []
    for r, z in prof:
        if r < 1e-5:
            rings.append([bm.verts.new((cx, cy, z))])
        else:
            rings.append([bm.verts.new((cx + r * sx * math.cos(2 * math.pi * k / seg),
                                        cy + r * sy * math.sin(2 * math.pi * k / seg), z)) for k in range(seg)])
    for ra, rb in zip(rings[:-1], rings[1:]):
        if len(ra) == 1 and len(rb) == 1:
            continue
        for k in range(seg):
            k1 = (k + 1) % seg
            if len(ra) == 1:
                bm.faces.new((ra[0], rb[k1], rb[k]))
            elif len(rb) == 1:
                bm.faces.new((ra[k], ra[k1], rb[0]))
            else:
                bm.faces.new((ra[k], ra[k1], rb[k1], rb[k]))
    B.tag(before, part)


def rod(B, part, p0, p1, r, seg=14):
    seg = 6
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    if d.length < 1e-6:
        return
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    bm = B.bm
    before = set(bm.faces)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length,
                          matrix=Matrix.Translation((p0 + p1) / 2) @ rot)
    B.tag(before, part)


def tube(B, part, pts, radii, seg=14):
    seg = 6
    """沿折線的管（兩端封口）。"""
    bm = B.bm
    before = set(bm.faces)
    pts = [Vector(p) for p in pts]
    if isinstance(radii, (int, float)):
        radii = [radii] * len(pts)
    rings = []
    for i, (p, r) in enumerate(zip(pts, radii)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        q = Vector((0, 0, 1)).rotation_difference(t)
        rings.append([bm.verts.new(p + q @ Vector((r * math.cos(a), r * math.sin(a), 0)))
                      for a in [2 * math.pi * k / seg for k in range(seg)]])
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(seg):
            bm.faces.new((r0[k], r0[(k + 1) % seg], r1[(k + 1) % seg], r1[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    B.tag(before, part)


def ellipsoid(B, part, c, rx, ry, rz, seg=24):
    seg = 10
    bm = B.bm
    before = set(bm.faces)
    vs = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=1.0)["verts"]
    for v in vs:
        v.co = Vector((c[0] + v.co.x * rx, c[1] + v.co.y * ry, c[2] + v.co.z * rz))
    B.tag(before, part)


def loft(B, part, rings, cap_bot=True, cap_top=True):
    """等點數的水平外框（由下往上 [(z, pts)]）逐圈相連。"""
    bm = B.bm
    before = set(bm.faces)
    vs = [[bm.verts.new((x, y, z)) for x, y in pts] for z, pts in rings]
    n = len(vs[0])
    for a, b in zip(vs[:-1], vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_bot:
        bm.faces.new(list(reversed(vs[0])))
    if cap_top:
        bm.faces.new(vs[-1])
    return B.tag(before, part)


def loft3(B, part, rings, cap_bot=True, cap_top=True):
    """等點數的立體外框（每圈 [(x, y, z)]，由下往上）逐圈相連。"""
    bm = B.bm
    before = set(bm.faces)
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(vs[0])
    for a, b in zip(vs[:-1], vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_bot:
        bm.faces.new(list(reversed(vs[0])))
    if cap_top:
        bm.faces.new(vs[-1])
    B.tag(before, part)


def quad(B, part, pts, smooth=False):
    """單一面（頂點順序＝逆時針看得到正面）。"""
    bm = B.bm
    before = set(bm.faces)
    bm.faces.new([bm.verts.new(p) for p in pts])
    B.tag_raw(before, part, smooth)


def ellipse(rx, ry, n=56, cx=0.0, cy=0.0, a0=0.0):
    return [(cx + rx * math.cos(a0 + 2 * math.pi * k / n), cy + ry * math.sin(a0 + 2 * math.pi * k / n)) for k in range(n)]


def rrect(w, d, r, n=4, cx=0.0, cy=0.0):
    """圓角矩形外框（逆時針，共 4(n+1) 點）。"""
    r = max(min(r, w / 2 - 1e-3, d / 2 - 1e-3), 0.002)
    pts = []
    for qx, qy, a0 in ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180),
                       (w / 2 - r, -d / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + qx + r * math.cos(a), cy + qy + r * math.sin(a)))
    return pts


def blob(w, d, n=32, k=2.6, wob=0.0, cx=0.0, cy=0.0, ph=0.0):
    """超橢圓（卵石形桌面）；wob＝不規則程度。"""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        r = 1 + wob * math.sin(2 * a + ph) + wob * 0.6 * math.cos(3 * a + ph * 1.7)
        pts.append((cx + w / 2 * r * math.copysign(abs(c) ** (2 / k), c), cy + d / 2 * r * math.copysign(abs(s) ** (2 / k), s)))
    return pts


def slab_with_hole(B, part, outer, inner, z0, z1):
    """有洞的板（檯面挖面盆孔）：outer、inner 點數相同且起點角度一致。"""
    bm = B.bm
    before = set(bm.faces)
    n = len(outer)
    ot = [bm.verts.new((x, y, z1)) for x, y in outer]
    it = [bm.verts.new((x, y, z1)) for x, y in inner]
    ob = [bm.verts.new((x, y, z0)) for x, y in outer]
    ib = [bm.verts.new((x, y, z0)) for x, y in inner]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ot[i], ot[j], it[j], it[i]))      # 上
        bm.faces.new((ob[j], ob[i], ib[i], ib[j]))      # 下
        bm.faces.new((ob[i], ob[j], ot[j], ot[i]))      # 外側
        bm.faces.new((it[i], it[j], ib[j], ib[i]))      # 洞壁
    B.tag_raw(before, part)


def bowl(B, part, outline, z_top, depth, steps=((1.0, 0.0), (0.93, 0.55), (0.72, 0.93), (0.3, 1.0))):
    """盆（內側可見）：外框逐圈縮小往下。"""
    bm = B.bm
    before = set(bm.faces)
    cx = sum(p[0] for p in outline) / len(outline)
    cy = sum(p[1] for p in outline) / len(outline)
    rings = [[bm.verts.new((cx + (x - cx) * s, cy + (y - cy) * s, z_top - depth * t)) for x, y in outline] for s, t in steps]
    n = len(outline)
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))      # 法線朝盆內
    bm.faces.new(rings[-1])
    B.tag_raw(before, part, smooth=True)


def pillow(B, part, x, y, z, sx, sz, thick=0.12, tilt=0.0, yaw=0.0, flat=False):
    """枕頭／抱枕：中間飽滿、四邊收薄。flat＝平放（枕頭），否則立著（抱枕，tilt 往後靠）。"""
    bm = B.bm
    before = set(bm.faces)
    vs = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=1.0)["verts"]
    hx, hz, hy = sx / 2, sz / 2, thick / 2
    c = Vector((x, y, z + (hy if flat else hz)))
    for v in vs:
        px, py, pz = v.co
        qx, qz = math.copysign(abs(px) ** 0.5, px), math.copysign(abs(pz) ** 0.5, pz)
        puff = max(0.0, 1 - 0.5 * (qx * qx + qz * qz))
        v.co = c + Vector((qx * hx, py * hy * (0.35 + 0.65 * puff), qz * hz))
    # 平放＝立著的枕頭繞 x 軸轉 90 度（用旋轉而不是交換座標，面的方向才不會反）
    rot = Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(tilt + (90 if flat else 0)), 3, "X")
    bmesh.ops.rotate(bm, verts=vs, cent=c, matrix=rot)
    B.tag(before, part)


def legs4(B, part, w, d, h, inset=0.05, r0=0.018, r1=0.012, splay=0.0):
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (w / 2 - inset), sy * (d / 2 - inset)
            tube(B, part, [(x + sx * splay, y + sy * splay, 0), (x, y, h)], [r1, r0], seg=8)
