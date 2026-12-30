# Savaş uçağı gövdelerinin ortak parçaları: ince kanat levhaları, hava alığı, lüle, motor içi, kapaklar, iniş takımı klipleri.
# ucak_uret.py ile ucak_*.py kullanır. Eksenler: x ileri, y sol, z yukarı; metre. Yerdeki tekerleğin altı z=0'dır.
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import kabuk
from govde_ortak import *  # noqa: F401,F403
from govde_ortak import add, bicim_box, bones, boolean, carve, dress, lathe, merged, parts, prism, relook, rod, sheet


def lerp(a, b, t):
    return a + (b - a) * t


def looks(paint, light):
    """Uçakların malzemeleri; paint boyalı küçük parçaların, light iç yuvaların rengidir."""
    dark = tuple(0.5 * c for c in paint)
    for name, *values in (
            ("M_Boya", paint, 0.5), ("M_BoyaParca", paint, 0.5, 0.0, 1.0, (420, 0.0001)), ("M_BoyaKoyu", dark, 0.55), ("M_MatSiyah", (0.012, 0.012, 0.013), 0.65), ("M_KaucukSiyah", (0.02, 0.02, 0.019), 0.6),
            ("M_Celik", (0.42, 0.41, 0.40), 0.34, 1.0), ("M_Krom", (0.72, 0.73, 0.74), 0.09, 1.0), ("M_Civata", (0.34, 0.34, 0.35), 0.36, 1.0), ("M_Lastik", (0.020, 0.020, 0.021), 0.84, 0.0, 1.0, (500, 0.0003)), ("M_Jant", (0.60, 0.61, 0.60), 0.4),
            ("M_InisTakimi", (0.62, 0.63, 0.62), 0.38), ("M_YuvaBeyaz", light, 0.45), ("M_Hortum", (0.02, 0.02, 0.022), 0.6), ("M_Kablo", (0.03, 0.03, 0.032), 0.55), ("M_Fren", (0.09, 0.088, 0.088), 0.55, 0.6),
            ("M_KanopiCam", (0.05, 0.06, 0.055), 0.03, 0.0, 0.1), ("M_Cam", (0.05, 0.06, 0.055), 0.04, 0.0, 0.22), ("M_CamKenar", (0.030, 0.031, 0.033), 0.6), ("M_KokpitGri", (0.070, 0.078, 0.084), 0.7), ("M_Fitil", (0.015, 0.015, 0.015), 0.75),
            ("M_HavaKanali", (0.66, 0.67, 0.66), 0.35), ("M_FanBicak", (0.40, 0.41, 0.43), 0.38, 0.6), ("M_FanGobek", (0.12, 0.125, 0.13), 0.4), ("M_Beyaz", (0.70, 0.70, 0.69), 0.5), ("M_FanStator", (0.17, 0.175, 0.18), 0.5, 0.3),
            ("M_NozulPetal", (0.165, 0.150, 0.138), 0.40, 0.9), ("M_NozulDikis", (0.085, 0.078, 0.073), 0.5, 0.85), ("M_NozulIc", (0.36, 0.33, 0.28), 0.75), ("M_YanmaOdasi", (0.24, 0.21, 0.175), 0.72, 0.2), ("M_AlevTutucu", (0.16, 0.12, 0.09), 0.6, 0.8),
            ("M_EgzozMetal", (0.20, 0.18, 0.165), 0.42, 0.95), ("M_MotorIc", (0.020, 0.019, 0.018), 0.7, 0.4), ("M_KirmiziIsik", (0.5, 0.02, 0.012), 0.15), ("M_YesilIsik", (0.01, 0.35, 0.06), 0.15), ("M_InisFari", (0.8, 0.8, 0.76), 0.08),
            ("M_BeyazIsik", (0.8, 0.8, 0.78), 0.10), ("M_FormasyonIsik", (0.35, 0.42, 0.16), 0.5), ("M_KameraCam", (0.012, 0.02, 0.03), 0.04, 0.3), ("M_FuzeBeyaz", (0.56, 0.57, 0.56), 0.42), ("M_FuzeGri", (0.27, 0.29, 0.30), 0.45), ("M_FuzeBurun", (0.60, 0.59, 0.55), 0.5),
            ("M_YakitTanki", (0.30, 0.315, 0.32), 0.45, 0.0, 1.0, (420, 0.0001)), ("M_BantSari", (0.55, 0.38, 0.02), 0.5), ("M_BantKahve", (0.17, 0.07, 0.025), 0.5), ("M_AraciCam", (0.03, 0.032, 0.038), 0.05)):
        relook(name, *values)


# --- Levhalar: kanat, kanatçık, dümen, sabit kuyruk ---
def tag(o, value):
    """Boya adası: 1 yatay kuyruk, 2 kanat, 3 dik levha."""
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = value
    return o


def thickness(s, tail=0.0025):
    """Kanat kesitinin yarı kalınlığı (oran 1 iken en çok 0,5); ince uçlu, en kalın yeri önden %40'ta."""
    s = np.clip(np.asarray(s, float), 0, 1)
    front = 0.5 * np.sqrt(np.clip(1 - ((0.4 - s) / 0.4) ** 2, 0, 1)) ** 1.12
    back = 0.5 * (1 - 0.18 * np.clip((s - 0.4) / 0.6, 0, 1) - 0.82 * np.clip((s - 0.4) / 0.6, 0, 1) ** 1.75)
    return np.where(s < 0.4, front, back) + tail * s


def plank(rows, look, bone="Root", s0=0.0, s1=1.0, nose=0.0, points=16, mirror=False, ada=2, cove=0.0):
    """Kanadın önden s0, s1 oranları arasındaki dilimi. rows: (ön kenar, arka kenar, kalınlık oranı, kalınlığın yönü[, s0, s1]).
    nose: dilimin önü bu oranda yuvarlanır (kanatçığın menteşe yanı); cove: dilimin arkası bu kadar çukurdur."""
    bm, rings = bmesh.new(), []
    for lead, trail, thick, up, *own in rows:
        lead, trail, up = Vector(lead), Vector(trail), Vector(up).normalized()
        a, b = own if own else (s0, s1)
        chord = trail - lead
        size = chord.length
        t = np.linspace(0, 1, points)
        s = a + (b - a) * ((1 - np.cos(math.pi * t / 2)) if a < 1e-6 else t)  # ön kenarda nokta sık
        half = thickness(s) * thick
        up_, down = [(float(q), float(h)) for q, h in zip(s, half)], [(float(q), -float(h)) for q, h in zip(s, half)]
        front = []
        if nose:
            h, r = up_[0][1], nose * up_[0][1]
            front = [(a - r * math.cos(k), h * math.sin(k)) for k in np.linspace(-math.pi / 2, math.pi / 2, 7)[1:-1]]
        tail = []
        if cove:
            h = up_[-1][1]
            tail = [(b - cove * h * math.cos(k), h * math.sin(k)) for k in np.linspace(math.pi / 2, -math.pi / 2, 7)[1:-1]]
        line = front + (up_ if a > 1e-6 else up_[1:]) + tail + down[::-1] if a > 1e-6 else up_ + tail + down[:0:-1]
        rings.append([bm.verts.new(lead + chord * q + up * (h * size)) for q, h in line])
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], b[i], b[j], a[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    first = len(parts)
    o = add(bm, look, bone=bone, mirror=mirror)
    for made, _ in parts[first:]:
        tag(made, ada)
    return o


# --- Kokpit oyuğu ---
def cockpit_shell(body, cabin, hole, x0, x1, inset=0.035, floor=1.8, deep=2.0):
    """Gövde kabuğu: kokpit oyulur, üstü hole çizgisinden açılır. cabin: oyuğun çizildiği gövde; yanaktaki ince kenarları olmayan kesitler,
    çünkü ince kenar içeri kaydırılınca kendini keser. Kabuğu ve dış yüzün ışın ağacını döndürür."""
    shell = add(body.mesh(), None)
    carve(shell, add(cabin.mesh(inset, x0=x0, x1=x1), None), merged([prism("ust", hole, deep, deep + 1.4)]), ["M_Boya", "M_KokpitGri", "M_CamKenar"])
    slab = add(cabin.mesh(inset + 0.004, x0=x0 + 0.01, x1=x1 - 0.01), None)
    boolean(slab, add(bicim_box(x0 - 1, x1 + 1, -4, 4, -2, floor), None), "INTERSECT")
    dress(slab, "M_KokpitGri")
    return shell, body.skin()


# --- Hava alığı ---
def intake(outer, inner, lean, look="M_Boya", lining="M_HavaKanali", lip=0.012, fade=0.7, share=0.18, seen=0.35):
    """Dış kaporta ile iç kanal tek parça kapalı kabuktur, dudakta yuvarlak birleşir. outer, inner: Loft (aynı köşe sayısı), önleri dudaktadır.
    lean(y, z): dudağın öne kayması; fade: bu boyda söner. seen: kanalın dıştan boyalı ilk boyu."""
    bm = bmesh.new()
    front = outer.x[-1]
    def ring(shape, x, inset=0.0):
        return [Vector((x + lean(y, z) * float(smooth(front - fade, front, x)), y, z)) for y, z in shape.section(x, inset)]
    a, b = ring(outer, front), ring(inner, front)
    rows = [ring(outer, x) for x in outer.x[:-1] if x < front - 0.05]
    n = len(rows)
    middle = [(p + q) / 2 for p, q in zip(a, b)]
    rows += [[m + (p - m) * k + Vector((-lip * 1.8 * (1 - h), 0, 0)) for m, p in zip(middle, a)] for k, h in ((1.0, 0.0), (0.9, 0.55), (0.62, 0.88))]
    rows.append([m.copy() for m in middle])
    rows += [[m + (q - m) * k + Vector((-lip * 1.8 * (1 - h), 0, 0)) for m, q in zip(middle, b)] for k, h in ((0.62, 0.88), (0.9, 0.55), (1.0, 0.0))]
    rows += [ring(inner, x) for x in inner.x[:-1][::-1] if x < front - 0.05]
    made = [[bm.verts.new(p) for p in r] for r in rows]
    slot = []
    for k, (p, q) in enumerate(zip(made, made[1:])):
        for i in range(len(p)):
            j = (i + 1) % len(p)
            f = bm.faces.new((p[i], q[i], q[j], p[j]))
            slot.append((f, 1 if k > n + 5 and rows[k][0].x < front - seen else 0))
    last = made[-1]
    for i in range(len(last)):  # arkada iki kabuk birleşir: kapalı katı
        j = (i + 1) % len(last)
        slot.append((bm.faces.new((last[i], made[0][i], made[0][j], last[j])), 1))
    bm.faces.index_update()
    for f, s in slot:
        f.material_index = s
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("alik")
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new("alik", mesh)
    bpy.context.scene.collection.objects.link(o)
    for name in (look, lining):
        mesh.materials.append(bpy.data.materials[name])
    return o


def fan(at, r, bone="Fan", blades=34, hub=0.30):
    """Motorun ilk kademesi: giriş kılavuzları, bıçaklar, göbek konisi."""
    x, y, z = at
    bones[bone] = ("Root", tuple(at))
    lathe([(0, 0.24 * r), (0.10 * r, 0.225 * r), (0.2 * r, 0.16 * r), (hub * r, 0), (hub * r, -0.16 * r), (0, -0.16 * r)], at, "M_FanGobek", axis=(1, 0, 0), sides=32, bone=bone)
    lathe([(r * 1.02, -0.20 * r), (0, -0.20 * r)], at, "M_MotorIc", axis=(1, 0, 0), sides=32)
    for k in range(blades):
        turn = Matrix.Translation(at) @ Matrix.Rotation(2 * math.pi * k / blades, 4, "X")
        w0, w1 = 0.085 * r, 0.13 * r
        bm = bmesh.new()
        rows = [[bm.verts.new((dx * c + dt * s, q * r, dt * c - dx * s)) for dx, dt in ((w, 0.0), (0, 0.008 * r), (-w, 0.0), (0, -0.008 * r))] for q, w, c, s in ((hub, w0, 0.93, 0.36), (0.62, (w0 + w1) / 2, 0.80, 0.60), (0.985, w1, 0.62, 0.78))]
        for a, b in zip(rows, rows[1:]):
            for i in range(4):
                bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
        bm.faces.new(rows[-1])
        add(bm, "M_FanBicak", bone=bone, move=turn)
    for k in range(20):  # sabit kılavuz kanatlar
        turn = Matrix.Translation((x + 0.17 * r, y, z)) @ Matrix.Rotation(2 * math.pi * (k + 0.5) / 20, 4, "X")
        box_ = bmesh.new()
        bmesh.ops.create_cube(box_, size=1, matrix=Matrix.Translation((0, 0.62 * r, 0)) @ Matrix.Diagonal((0.15 * r, 0.76 * r, 0.012 * r, 1)))
        add(box_, "M_FanStator", move=turn)


# --- Lüle ---
def nozzle(at, r0, r1, long, n=15, suffix="", throat=0.80, inside=1.75):
    """Açılıp kapanan egzoz ağzı: dışta örtülü petaller, içte daralıp açılan astar; önünde yanma odası, alev tutucular, türbin."""
    x, y, z = at
    step = 2 * math.pi / n
    for k in range(n):
        name, a = f"Petal{k + 1:02d}{suffix}", step * k
        bones[name] = ("Root", (x, y + r0 * math.cos(a), z + r0 * math.sin(a)))
        def band(rows, w0, w1, look, thick, m=6, bevel=0.0):
            """rows: (önden pay, yarıçap); w0, w1 petalin yarı açısı (adım payı)."""
            bm = bmesh.new()
            top, low = [], []
            for f, r in rows:
                w = lerp(w0, w1, f) * step
                line = [a + w * (2 * i / m - 1) for i in range(m + 1)]
                top.append([bm.verts.new((x - f * long, y + r * math.cos(t), z + r * math.sin(t))) for t in line])
                low.append([bm.verts.new((x - f * long, y + (r - thick) * math.cos(t), z + (r - thick) * math.sin(t))) for t in line])
            for a_, b_ in zip(range(len(rows)), range(1, len(rows))):
                for i in range(m):
                    bm.faces.new((top[a_][i], top[b_][i], top[b_][i + 1], top[a_][i + 1]))
                    bm.faces.new((low[a_][i], low[a_][i + 1], low[b_][i + 1], low[b_][i]))
                for i, s in ((0, 1), (m, -1)):
                    bm.faces.new((top[a_][i], low[a_][i], low[b_][i], top[b_][i])[::s])
            for r_, s in ((0, 1), (len(rows) - 1, -1)):
                for i in range(m):
                    bm.faces.new((top[r_][i], top[r_][i + 1], low[r_][i + 1], low[r_][i])[::s])
            add(bm, look, bone=name, bevel=bevel)
        curve_ = lambda f: lerp(r0, r1, f) + 0.055 * long * math.sin(math.pi * min(1, f * 0.95)) * 0.8
        band([(f, curve_(f)) for f in (0, 0.12, 0.3, 0.5, 0.7, 0.88, 0.97)], 0.43, 0.41, "M_NozulPetal", 0.012, bevel=0.002)
        band([(f, curve_(f) + 0.0045) for f in (0.03, 0.3, 0.6, 0.93)], 0.075, 0.055, "M_NozulPetal", 0.010, 2)                      # petalin sırt kaburgası
        name_, a = name, a + step / 2                                                                                              # aradaki sızdırmazlık şeridi petalin altında kalır
        band([(f, curve_(f) - 0.0085) for f in (0, 0.3, 0.6, 0.96)], 0.16, 0.18, "M_NozulDikis", 0.008, 3)
        a -= step / 2
        inner = [(1.0, r1 - 0.010), (0.8, lerp(r1, throat * r1, 0.45) - 0.010), (0.52, throat * r1 - 0.006), (0.42, throat * r1), (0.2, lerp(throat * r1, r0, 0.55)), (0.02, 0.93 * r0)]
        band([(f, r) for f, r in inner[::-1]], 0.505, 0.505, "M_NozulIc", 0.006, 4)
        for f in (0.60, 0.76, 0.92):  # iç astarın enine ekleri
            r = float(np.interp(f, [q[0] for q in inner[::-1]], [q[1] for q in inner[::-1]])) - 0.0065
            band([(f - 0.006, r), (f + 0.006, r)], 0.47, 0.47, "M_NozulDikis", 0.003, 4)
    def lath(profile, look, **how):
        return lathe(profile, at, look, axis=(1, 0, 0), sides=56, **how)
    def tube(profile, look, sides=56):
        return kabuk.hoop(profile, at, look, axis=(1, 0, 0), sides=sides)
    tube([(r0 + 0.004, -0.02), (r0 + 0.004, 0.03), (0.92 * r0, 0.03), (0.92 * r0, -0.02)], "M_NozulDikis")
    tube([(0.915 * r0, 0.05), (0.90 * r0, 0.5), (0.90 * r0, inside), (0.94 * r0, inside), (0.94 * r0, 0.05)], "M_YanmaOdasi")
    for k in range(int(inside / 0.16)):  # yanma odasının soğutma halkaları
        h = 0.10 + 0.16 * k
        tube([(0.903 * r0, h), (0.885 * r0, h + 0.012), (0.903 * r0, h + 0.024)], "M_YanmaOdasi", 48)
    for q in (0.34, 0.60):  # alev tutucu halkaları
        tube([(q * r0 - 0.012, inside - 0.34), (q * r0 + 0.012, inside - 0.34), (q * r0 + 0.004, inside - 0.29), (q * r0 - 0.004, inside - 0.29)], "M_AlevTutucu", 40)
    for k in range(12):
        t = 2 * math.pi * k / 12
        rod((x + inside - 0.31, y + 0.16 * r0 * math.cos(t), z + 0.16 * r0 * math.sin(t)), (x + inside - 0.31, y + 0.89 * r0 * math.cos(t), z + 0.89 * r0 * math.sin(t)), 0.0085, "M_AlevTutucu", sides=6)
    lath([(0.93 * r0, inside), (0.93 * r0, inside + 0.02), (0, inside + 0.02)], "M_MotorIc")
    bones["Turbine" + suffix], bones["Flame" + suffix] = ("Root", (x + inside - 0.12, y, z)), ("Root", (x + 1.02, y, z))
    lathe([(0, -0.30), (0.08 * r0, -0.27), (0.20 * r0, -0.12), (0.26 * r0, 0.10), (0, 0.10)], (x + inside - 0.12, y, z), "M_EgzozMetal", axis=(1, 0, 0), sides=32, bone="Turbine" + suffix)
    for k in range(36):
        turn = Matrix.Translation((x + inside - 0.06, y, z)) @ Matrix.Rotation(2 * math.pi * k / 36, 4, "X") @ Matrix.Translation((0, 0.57 * r0, 0)) @ Matrix.Rotation(0.7, 4, "Y")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Diagonal((0.075, 0.66 * r0, 0.006, 1)))
        add(bm, "M_EgzozMetal", bone="Turbine" + suffix, move=turn)


# --- Kapaklar ---
class Door:
    """Gövdenin kabuğundan kesilen kapak. Kapalı yerinde boyanır, sonra menteşesinde açılır: iskeletin duruş hâli takımın açık olduğu hâldir."""

    def __init__(self, bone, hinge, axis, angle):
        self.bone, self.hinge, self.axis, self.angle = bone, Vector(hinge), Vector(axis).normalized(), angle  # angle: kapalıdan açığa, radyan
        self.parts = []
        bones[bone] = ("Root", tuple(self.hinge))

    def cut(self, outer, inner, tool, look="M_Boya", back="M_YuvaBeyaz"):
        """outer, inner: gövdenin dış ve iç yüzü (bmesh); tool: kapağın sınırı."""
        o, tool = add(outer, None), add(tool, None)
        inside = add(inner, None)
        for part, name in ((o, look), (inside, back), (tool, back)):
            part.data.materials.clear()
            part.data.materials.append(bpy.data.materials[name])
        boolean(o, inside)
        boolean(o, tool, "INTERSECT")
        parts.append((o, self.bone))
        self.parts.append(o)
        return o

    def own(self, first):
        """first'ten sonra kurulan ve bu kemiğe bağlı parçalar da kapakla döner."""
        self.parts += [o for o, b in parts[first:] if b == self.bone and o not in self.parts]

    def open(self, atlas):
        turn = Matrix.Translation(self.hinge) @ Matrix.Rotation(self.angle, 4, self.axis) @ Matrix.Translation(-self.hinge)
        for o in self.parts:
            me = o.data
            slot = next((i for i, m in enumerate(me.materials) if m and m.name == "M_Boya"), None)
            if atlas and slot is not None:
                me.uv_layers.new(name="UVMap")
                atlas.unwrap(o, slot, {})
                other = [p for p in me.polygons if p.material_index != slot]
                for p in other:
                    k = max(range(3), key=lambda i: abs(p.normal[i]))
                    a, b = [i for i in range(3) if i != k]
                    for i, v in zip(p.loop_indices, p.vertices):
                        me.uv_layers.active.data[i].uv = (me.vertices[v].co[a], me.vertices[v].co[b])
                me.set_sharp_from_angle(angle=math.radians(32))
                o["kendi_dokusu"] = 1
            me.transform(turn)


def cut_wells(o, tools, look="M_YuvaBeyaz"):
    """Gövdede iniş takımı yuvası açar; yuvanın duvarları look malzemesidir."""
    tool = merged(tools)
    tool.data.materials.clear()
    tool.data.materials.append(bpy.data.materials[look])
    return boolean(o, tool)


# --- Klipler ---
class Clip:
    """İskeletin duruşundan (metre) sapmaları kare kare yazar; ucak_uret.py iskeletle aynı ölçekte FBX'e çıkarır."""

    def __init__(self, frames):
        self.frames, self.pose = frames, {}

    def put(self, bone, k, world):
        """world: kemiğin k. karedeki yeri, duruş hâlinin üstüne uygulanan dönüşüm (4x4, model ekseni)."""
        self.pose.setdefault(bone, {})[k] = world


def about(point, axis, angle):
    p = Vector(point)
    return Matrix.Translation(p) @ Matrix.Rotation(angle, 4, Vector(axis)) @ Matrix.Translation(-p)


def aim(a, b, c, d):
    """a->b doğrusunu c->d'ye taşıyan dönüşüm (en kısa dönüş)."""
    a, b, c, d = map(Vector, (a, b, c, d))
    return Matrix.Translation(c) @ (b - a).rotation_difference(d - c).to_matrix().to_4x4() @ Matrix.Translation(-a)


def elbow(a, b, la, lb, way):
    """İki kollu mafsalın dirseği: a ve b uçları, way dirseğin baktığı yön."""
    a, b = Vector(a), Vector(b)
    d = min((b - a).length, la + lb - 1e-5)
    k = (la * la - lb * lb + d * d) / (2 * d)
    e = (b - a).normalized()
    side = (Vector(way) - e * e.dot(Vector(way))).normalized()
    return a + e * k + side * math.sqrt(max(la * la - k * k, 0))


def ease(t):
    t = min(max(t, 0), 1)
    return t * t * (3 - 2 * t)


def set_pose(rig, clip, k, scale=100):
    """Klibin k. karesini iskelete uygular; değişen kemikleri döndürür."""
    size, world, moved = Matrix.Scale(scale, 4), {}, []
    for b in rig.data.bones:  # ana kemik önce gelir
        own, rest = clip.pose.get(b.name, {}).get(k), b.matrix_local
        base = b.parent.matrix_local.inverted() @ rest if b.parent else rest
        follow = world[b.parent.name] @ base if b.parent else rest.copy()  # üst kemiğiyle birlikte gider
        world[b.name] = size @ own @ size.inverted() @ rest if own is not None else follow
        if own is not None:
            local = follow.inverted() @ world[b.name]
            p = rig.pose.bones[b.name]
            p.rotation_mode = "QUATERNION"
            p.location, p.rotation_quaternion = local.to_translation(), local.to_quaternion()
            moved.append(p)
    return moved


def export_clip(clip, path):
    """save() sonrası çağrılır: iskelet santimetreye büyütülmüştür."""
    scene = bpy.context.scene
    rig = next(o for o in scene.objects if o.type == "ARMATURE")
    rig.animation_data_clear()
    scene.render.fps, scene.frame_start, scene.frame_end = 30, 1, clip.frames
    for k in range(clip.frames):
        for p in set_pose(rig, clip, k):
            p.keyframe_insert("location", frame=k + 1)
            p.keyframe_insert("rotation_quaternion", frame=k + 1)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False, bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)
    rig.animation_data_clear()
    for b in rig.pose.bones:
        b.location, b.rotation_quaternion = (0, 0, 0), (1, 0, 0, 0)


def nozzle_clip(at, r0, n=15, suffixes=("",), centres=None, degrees=8.0, frames=46):
    clip = Clip(frames)
    for s, c in zip(suffixes, centres or [at]):
        for k in range(n):
            a = 2 * math.pi * k / n
            hinge, axis = (c[0], c[1] + r0 * math.cos(a), c[2] + r0 * math.sin(a)), (0, -math.sin(a), math.cos(a))
            for f in range(frames):
                clip.put(f"Petal{k + 1:02d}{s}", f, about(hinge, axis, -math.radians(degrees) * f / (frames - 1)))
    return clip


# --- Boya ---
def panel_lines(c, lines, keep, depth=1.0, width=0.0032, screws=0.0, turn=None, inset=0.012):
    """Üç görünüş çiziminden okunan panel çizgilerini işler. keep(noktalar): bu adaya düşen çizgi mi; screws: vida aralığı (m)."""
    for line in lines:
        if not keep(line):
            continue
        p = [turn(*q) for q in line] if turn else [tuple(q) for q in line]
        closed = len(p) > 4 and math.dist(p[0], p[-1]) < 0.02
        if closed:
            p = p[:-1]
            c.plate(p, 0.25)
        c.groove(p, width, depth, closed, 0.55)
        if screws:
            if closed:
                m = [sum(q[i] for q in p) / len(p) for i in (0, 1)]
                size = max(max(abs(q[i] - m[i]) for q in p) for i in (0, 1))
                p = [(m[0] + (q[0] - m[0]) * (1 - inset / size), m[1] + (q[1] - m[1]) * (1 - inset / size)) for q in p]
                c.rivets(p, screws, 0.0034, 0.28, True)
            else:
                c.rivets(p, screws, 0.0034, 0.28, False, inset)
                c.rivets(p, screws, 0.0034, 0.28, False, -inset)


def near(a, b, x):
    return smooth(a, b, x)


def smooth(a, b, x):
    return kabuk.smooth(a, b, np.asarray(x, float))
