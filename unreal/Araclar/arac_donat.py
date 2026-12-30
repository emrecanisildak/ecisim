# Zırhlı ve askerî araçların sahadaki hâli: üstte taşınan takım (alet, yedek bakla, halat, branda, çanta, bidon), kapak ve cıvatalar, kaynak dikişleri
# ve girintilerin gölgesi. zirhli_uret.py modeli kurduktan sonra çağırır. Eşyanın yeri aranır: istenen noktaya en yakın boş ve düz yüzey.
# Yerleşim ve miktarlar görsel seçimdir, belli bir aracın yükleme planı değildir.
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

import bicim
from bicim import add, bolts, box, lathe, material, parts, pipe, rod, sheet

STILL = ("Root", "Turret", "Gun")  # gölgesi hesaplanan bölümler; dönen teker ve paletin gölgesi yerinde kalmaz


def materials():
    material("M_Tahta", (0.13, 0.085, 0.045), 0.88, grain=(260, 0.0004))
    material("M_Kayis", (0.055, 0.050, 0.030), 0.9, grain=(900, 0.0003))
    material("M_Canta", (0.070, 0.066, 0.040), 0.95, grain=(700, 0.0006))
    material("M_CantaKoyu", (0.036, 0.040, 0.026), 0.95, grain=(700, 0.0006))
    material("M_Ag", (0.040, 0.052, 0.024), 0.95)
    material("M_AgAcik", (0.090, 0.082, 0.045), 0.95)
    material("M_AletSapi", (0.16, 0.10, 0.05), 0.8, grain=(260, 0.0003))


# --- Yüzey arama ---
class Surface:
    def __init__(self):
        points, faces, self.bone = [], [], []
        for o, bone in parts:
            start, m = len(points), o.matrix_world
            points += [m @ v.co for v in o.data.vertices]
            for p in o.data.polygons:
                faces.append([start + i for i in p.vertices])
                self.bone.append(bone)
        self.tree, self.taken = BVHTree.FromPolygons(points, faces), []

    def drop(self, x, y, bone):
        at, normal, face, _ = self.tree.ray_cast(Vector((x, y, 6)), Vector((0, 0, -1)))
        return (at.z, normal if normal.z > 0 else -normal) if at and self.bone[face] == bone else None

    def side(self, x, z, s, bone):
        at, normal, face, _ = self.tree.ray_cast(Vector((x, 4 * s, z)), Vector((0, -s, 0)))
        return (at.y, normal if normal.y * s > 0 else -normal) if at and self.bone[face] == bone else None

    def flat(self, find, a, b, la, lb, level):
        """(a, b) ortalı la x lb alan düz ve boşsa yüzeyin yeri ve normali."""
        hits = []
        for i in range(5):
            for j in range(4):
                h = find(a + la * (i / 4 - 0.5), b + lb * (j / 3 - 0.5))
                if h is None:
                    return None
                hits.append(h)
        normal = sum((h[1] for h in hits), Vector()).normalized()
        if min(h[1].dot(normal) for h in hits) < 0.985:
            return None
        middle = find(a, b)
        if middle is None:
            return None
        for i in range(5):
            for j in range(4):
                da, db = la * (i / 4 - 0.5), lb * (j / 3 - 0.5)
                if abs(hits[4 * i + j][0] - level(middle[0], normal, da, db)) > 0.014:
                    return None
        return middle[0], normal

    def seek(self, want, size, bone, side=0, reach=0.9, level_only=False):
        """İstenen yere en yakın uygun alan: dönüşüm matrisi (x boyuna, z yüzeyden dışarı) ya da None. side: 0 üst yüz, 1 sol yan, -1 sağ yan."""
        find = (lambda a, b: self.side(a, b, side, bone)) if side else (lambda a, b: self.drop(a, b, bone))
        level = (lambda y, n, da, db: y - (n.x * da + n.z * db) / n.y) if side else (lambda z, n, da, db: z - (n.x * da + n.y * db) / n.z)
        near = sorted(((i * 0.06, j * 0.03) for i in range(-15, 16) for j in range(-30, 31) if math.hypot(i * 0.06, j * 0.03) <= reach), key=lambda d: d[0] ** 2 + 2 * d[1] ** 2)
        for da, db in near:
            a, b = want[0] + da, want[1] + db
            box2 = (a - size[0] / 2, a + size[0] / 2, b - size[1] / 2, b + size[1] / 2, side, bone)
            if any(t[4:] == box2[4:] and box2[0] < t[1] and t[0] < box2[1] and box2[2] < t[3] and t[2] < box2[3] for t in self.taken):
                continue
            found = self.flat(find, a, b, size[0], size[1], level)
            if found is None or level_only and found[1].z < 0.985:
                continue
            self.taken.append(box2)
            deep, up = found
            along = (Vector((1, 0, 0)) - up * up.x).normalized()
            turn = Matrix((along, up.cross(along), up)).transposed().to_4x4()
            return Matrix.Translation((a, deep, b) if side else (a, b, deep)) @ turn
        return None


# --- Eşya. Her biri kendi ekseninde: x boyuna, z yüzeyden dışarı ---
def soft(length, width, height, look, seed, **how):
    """Dolu bez çanta: altı oturmuş, buruşuk."""
    bm, rings, sides = bmesh.new(), 15, 16
    grid = []
    for i in range(rings):
        u = i / (rings - 1) * 2 - 1
        fat = (1 - abs(u) ** 5) ** 0.45 if abs(u) < 1 else 0.0
        row = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            c, s = math.cos(a), math.sin(a)
            y, z = math.copysign(abs(c) ** 0.75, c) * width / 2 * max(fat, 0.25), math.copysign(abs(s) ** 0.8, s) * height / 2 * max(fat, 0.25)
            p = Vector((u * length / 2, y, z))
            q = p * 7 + Vector((seed * 3.1, seed, 0))
            swell = 1 + 0.16 * noise.noise(q) + 0.09 * noise.noise(q * 2.7)
            row.append(bm.verts.new((p.x, y * swell, max(z * swell, -height * 0.42) + height * 0.42)))
        grid.append(row)
    for a, b in zip(grid, grid[1:]):
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    bm.faces.new(grid[0][::-1])
    bm.faces.new(grid[-1])
    return add(bm, look, **how)


def strap(x, width, height, **how):
    """Eşyayı saran kayış."""
    line = [(x, -width / 2 - 0.008, 0), (x, -width / 2 - 0.006, height * 0.62), (x, -width * 0.30, height + 0.008), (x, width * 0.30, height + 0.008), (x, width / 2 + 0.006, height * 0.62), (x, width / 2 + 0.008, 0)]
    bm = bmesh.new()
    rows = [[bm.verts.new((x + s * 0.016, y, z)) for s in (-1, 1)] for _, y, z in line]
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.004)
    add(bm, "M_Kayis", **how)


def bag(seed=1, look="M_Canta", length=0.62, width=0.32, height=0.27, **how):
    soft(length, width, height, look, seed, **how)
    for x in (-0.26, 0.24):
        strap(x * length, width * 1.0, height * 0.88, **how)


def roll(length=1.1, r=0.12, look="M_Branda", seed=1, **how):
    """Sarılmış branda: ucunda sarım izi, ortası kayışlarla boğulmuş."""
    bm, rings, sides, grid = bmesh.new(), 23, 16, []
    for i in range(rings):
        u = i / (rings - 1)
        row = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            pinch = 1 - 0.10 * sum(math.exp(-((u - c) / 0.035) ** 2) for c in (0.2, 0.5, 0.8))
            q = Vector((u * length * 5, math.cos(a) * 1.4, math.sin(a) * 1.4 + seed * 5))
            f = r * pinch * (1 + 0.10 * noise.noise(q) + 0.05 * noise.noise(q * 3.1))
            row.append(bm.verts.new(((u - 0.5) * length, f * math.cos(a), max(f * math.sin(a), -0.86 * r) + 0.86 * r)))
        grid.append(row)
    for a, b in zip(grid, grid[1:]):
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    bm.faces.new(grid[0][::-1])
    bm.faces.new(grid[-1])
    add(bm, look, **how)
    for s in (-1, 1):
        turns = [(s * (length / 2 + 0.002), 0.86 * r * k / 26 * math.cos(k * 0.62), 0.86 * r + 0.86 * r * k / 26 * math.sin(k * 0.62)) for k in range(4, 27)]
        pipe(turns, 0.005, "M_Kayis", sides=4, **how)
    for u in (-0.3, 0, 0.3):
        lathe([(r * 0.93, -0.016), (r * 0.955, -0.016), (r * 0.955, 0.016), (r * 0.93, 0.016)], (u * length, 0, 0.86 * r), "M_Kayis", axis=(1, 0, 0), sides=18, **how)


def tools(**how):
    """Kürek, balta, levye, balyoz: kelepçeleriyle, dar bir sırada."""
    rod((-0.36, 0.105, 0.035), (0.42, 0.105, 0.035), 0.017, "M_AletSapi", sides=10, **how)      # kürek
    box(-0.42, -0.35, 0.055, 0.155, 0.022, 0.048, "M_AletSapi", bevel=0.01, **how)
    sheet([(0.40, 0.085), (0.44, 0.03), (0.60, 0.03), (0.67, 0.105), (0.60, 0.17), (0.44, 0.17), (0.40, 0.125)], 0.028, 0.036, "z", "M_Celik", bevel=0.002, **how)
    rod((-0.62, 0.035, 0.024), (0.38, 0.035, 0.024), 0.013, "M_Celik", sides=8, **how)          # levye
    rod((-0.40, -0.035, 0.035), (0.44, -0.035, 0.035), 0.016, "M_AletSapi", sides=10, **how)    # balta
    sheet([(0.36, -0.02), (0.47, -0.02), (0.50, 0.02), (0.36, 0.02)], 0.02, 0.05, "z", "M_Celik", bevel=0.005, **how)
    box(0.38, 0.47, -0.075, -0.01, 0.02, 0.05, "M_Celik", bevel=0.005, **how)
    rod((-0.36, -0.115, 0.04), (0.30, -0.115, 0.04), 0.017, "M_AletSapi", sides=10, **how)      # balyoz
    box(0.28, 0.35, -0.175, -0.065, 0.008, 0.072, "M_Celik", bevel=0.012, **how)
    for x in (-0.22, 0.18):
        box(x - 0.016, x + 0.016, -0.15, 0.14, 0.0, 0.010, "M_BoyaKoyu", bevel=0.003, **how)
        for y, h in ((0.105, 0.06), (0.035, 0.044), (-0.035, 0.058), (-0.115, 0.064)):
            box(x - 0.014, x + 0.014, y - 0.026, y + 0.026, h - 0.008, h, "M_BoyaKoyu", bevel=0.003, **how)
            for s in (-0.024, 0.024):
                box(x - 0.010, x + 0.010, y + s - 0.003, y + s + 0.003, 0.004, h, "M_BoyaKoyu", **how)


def net(length=1.15, r=0.13, seed=1, **how):
    """Sarılmış kamuflaj ağı: rulonun üstünde düzensiz yaprak parçaları."""
    roll(length, r, "M_CantaKoyu", seed, **how)
    rng = random.Random(seed)
    for look in ("M_Ag", "M_AgAcik"):
        bm = bmesh.new()
        for _ in range(150):
            a, x = rng.uniform(-0.5, math.pi + 0.5), rng.uniform(-0.49, 0.49) * length
            out = Vector((rng.uniform(-0.3, 0.3), math.cos(a), math.sin(a))).normalized()
            at = Vector((x, math.cos(a) * r, math.sin(a) * r + 0.86 * r)) + out * rng.uniform(0.0, 0.022)
            u = out.cross(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))).normalized()
            v = out.cross(u)
            s, w = rng.uniform(0.022, 0.05), rng.uniform(0.012, 0.024)
            q = [at - u * s, at + v * w + out * 0.010, at + u * s, at - v * w - out * 0.004]
            q = [bm.verts.new(Vector((c.x, c.y, max(c.z, 0.004)))) for c in q]
            bm.faces.new(q)
        # Yapraklar tek yüzlüdür; arkası görünmesin diye ikinci yüz eklenir
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.002)
        mesh = bpy.data.meshes.new("ag")
        bm.transform(how["move"])
        bm.to_mesh(mesh)
        bm.free()
        o = bpy.data.objects.new("ag", mesh)
        bpy.context.scene.collection.objects.link(o)
        bicim.finish(o, look, how["bone"])


def handrail(length=1.1, **how):
    """Yan yüzde tutunma ve bağlama borusu."""
    for y in (-0.09, 0.09):
        pipe([(-length / 2, y, 0), (-length / 2, y, 0.07), (length / 2, y, 0.07), (length / 2, y, 0)], 0.011, "M_Boya", **how)
        rod((0, y, 0), (0, y, 0.07), 0.010, "M_Boya", sides=8, **how)
    for x in (-length / 2, 0, length / 2):
        box(x - 0.03, x + 0.03, -0.12, 0.12, 0, 0.008, "M_Boya", bevel=0.003, **how)


def links(count=4, width=0.42, pitch=0.165, **how):
    """Yedek palet baklaları."""
    for i in range(count):
        x = (i - (count - 1) / 2) * pitch
        box(x - pitch * 0.42, x + pitch * 0.42, -width / 2, width / 2, 0.012, 0.055, "M_Palet", bevel=0.008, **how)
        for y in (-width * 0.25, width * 0.25):
            box(x - pitch * 0.30, x + pitch * 0.30, y - width * 0.17, y + width * 0.17, 0.05, 0.075, "M_Lastik", bevel=0.010, **how)
        rod((x + pitch / 2, -width / 2 - 0.03, 0.034), (x + pitch / 2, width / 2 + 0.03, 0.034), 0.019, "M_Celik", sides=10, **how)
    box(-count * pitch / 2, count * pitch / 2, -0.022, 0.022, 0.076, 0.086, "M_BoyaKoyu", bevel=0.003, **how)
    for s in (-1, 1):
        x = s * (count * pitch / 2 + 0.02)
        box(x - 0.02, x + 0.02, -0.03, 0.03, 0, 0.09, "M_BoyaKoyu", bevel=0.004, **how)


def crate(look="M_BoyaKoyu", **how):
    """Cephane sandığı."""
    box(-0.23, 0.23, -0.12, 0.12, 0.004, 0.17, look, bevel=0.008, **how)
    box(-0.24, 0.24, -0.13, 0.13, 0.15, 0.185, look, bevel=0.006, **how)
    for x in (-0.14, 0.14):
        box(x - 0.018, x + 0.018, 0.118, 0.136, 0.08, 0.16, "M_Celik", bevel=0.003, **how)
    pipe([(-0.24, -0.05, 0.10), (-0.268, -0.05, 0.10), (-0.268, 0.05, 0.10), (-0.24, 0.05, 0.10)], 0.006, "M_Celik", **how)
    pipe([(0.24, -0.05, 0.10), (0.268, -0.05, 0.10), (0.268, 0.05, 0.10), (0.24, 0.05, 0.10)], 0.006, "M_Celik", **how)


def eye(**how):
    """Kaldırma halkası."""
    box(-0.06, 0.06, -0.03, 0.03, 0, 0.016, "M_Boya", bevel=0.005, **how)
    pipe([(-0.042, 0, 0.01), (-0.042, 0, 0.055), (-0.022, 0, 0.082), (0.022, 0, 0.082), (0.042, 0, 0.055), (0.042, 0, 0.01)], 0.012, "M_Boya", **how)


def lid(length, width, **how):
    """Cıvatalı bakım kapağı."""
    box(-length / 2, length / 2, -width / 2, width / 2, -0.004, 0.010, "M_Boya", bevel=0.004, **how)
    a, b = length / 2 - 0.03, width / 2 - 0.03
    spots = [(x, y, 0.010) for x in (-a, 0, a) for y in (-b, b)] + [(x, 0, 0.010) for x in (-a, a)]
    bolts(spots, r=0.012, axis=(0, 0, 1), depth=0.008, **how)
    pipe([(-0.06, 0, 0.008), (-0.06, 0, 0.035), (0.06, 0, 0.035), (0.06, 0, 0.008)], 0.006, "M_Boya", **how)


def cap(**how):
    """Yakıt doldurma kapağı."""
    lathe([(0.085, 0), (0.085, 0.018), (0.070, 0.022), (0.070, 0.040), (0.055, 0.046), (0, 0.046)], (0, 0, 0), "M_Boya", sides=22, **how)
    box(-0.055, 0.055, -0.010, 0.010, 0.044, 0.058, "M_BoyaKoyu", bevel=0.004, **how)


def can(**how):
    """Bidon: üç kollu tutamak, yan yüzünde çapraz kabartma."""
    box(-0.085, 0.085, -0.17, 0.17, 0.004, 0.42, "M_BoyaKoyu", bevel=0.03, segments=3, **how)
    for s in (-1, 1):
        for turn in (38, -38):
            box(s * 0.085 - 0.004, s * 0.085 + 0.004, -0.17, 0.17, 0.20, 0.215, "M_BoyaKoyu", bevel=0.003, turn=(turn, "X"), **how)
    for x in (-0.05, 0, 0.05):
        pipe([(x, -0.10, 0.41), (x, -0.09, 0.455), (x, 0.06, 0.455), (x, 0.07, 0.41)], 0.009, "M_BoyaKoyu", sides=6, **how)
    rod((0, 0.12, 0.41), (0, 0.13, 0.455), 0.026, "M_BoyaKoyu", sides=12, **how)
    strap(0, 0.35, 0.29, **how)


ITEMS = {"takim": (tools, (1.34, 0.30)), "bakla": (links, (0.80, 0.50)), "canta": (bag, (0.66, 0.36)), "sandik": (crate, (0.56, 0.30)), "bidon": (can, (0.24, 0.40)), "halka": (eye, (0.14, 0.08)),
         "kapak": (lambda **h: lid(0.52, 0.36, **h), (0.54, 0.38)), "kapakkucuk": (lambda **h: lid(0.30, 0.24, **h), (0.32, 0.26)), "yakit": (cap, (0.20, 0.20)), "rulo": (roll, (1.12, 0.28)), "ag": (net, (1.18, 0.30)),
         "korkuluk": (handrail, (1.16, 0.26))}

# (eşya, istenen yer (x, y) ya da yanda (x, z), bölüm, yüz: 0 üst, 1 sol, -1 sağ, z çevresinde dönüş°)
T, R = "Turret", "Root"
KITS = {
    "m1a2": [("yakit", (-0.35, 1.45), R, 0, 0), ("yakit", (-4.0, -1.45), R, 0, 0), ("kapak", (-4.6, 0.0), R, 0, 0), ("halka", (-2.1, 1.3), T, 0, 0), ("halka", (-2.1, -1.3), T, 0, 0),
             ("halka", (-4.5, 1.3), T, 0, 0), ("halka", (-4.5, -1.3), T, 0, 0), ("sandik", (-3.35, 0.2), T, 0, 90), ("canta", (-3.2, 1.1), T, 0, 0), ("canta", (-3.4, -1.15), T, 0, 0), ("bakla", (0.45, 0.6), R, 0, 90), ("ag", (-4.4, 0.0), T, 0, 90)],
    "m60t": [("yakit", (-3.0, 0.9), R, 0, 0), ("yakit", (-3.0, -0.9), R, 0, 0), ("bakla", (-2.4, 1.6), T, 1, 0), ("halka", (-1.4, 0.8), T, 0, 0), ("halka", (-1.4, -0.8), T, 0, 0),
             ("halka", (-3.5, 0.7), T, 0, 0), ("canta", (-3.3, 0.1), T, 0, 90), ("sandik", (-3.0, 0.8), T, 0, 0), ("bidon", (-4.9, 1.5), R, 0, 0), ("canta", (-4.6, -1.5), R, 0, 0), ("rulo", (-3.4, 0.0), T, 0, 90)],
    "t72": [("takim", (-3.6, 0.0), R, 0, 0), ("bakla", (0.55, 0.0), R, 0, 90), ("yakit", (-2.9, 0.75), R, 0, 0), ("kapak", (-3.6, 0.45), R, 0, 0), ("kapak", (-3.6, -0.45), R, 0, 0), ("canta", (-3.6, 1.45), R, 0, 0), ("bidon", (-4.6, -1.45), R, 0, 0),
            ("halka", (-1.6, -0.1), T, 0, 0), ("ag", (-3.0, 0.0), T, 0, 90)],
    "t90m": [("takim", (-3.6, 0.0), R, 0, 0), ("yakit", (-2.9, 0.75), R, 0, 0), ("kapak", (-3.6, 0.45), R, 0, 0), ("kapak", (-3.6, -0.45), R, 0, 0), ("canta", (-3.6, 0.45), T, 0, 90), ("canta", (-3.6, -0.4), T, 0, 90), ("sandik", (-4.1, 0.0), T, 0, 90),
             ("halka", (-1.6, 0.9), T, 0, 0), ("halka", (-1.6, -0.9), T, 0, 0), ("bidon", (-4.4, 1.45), R, 0, 0), ("ag", (-4.2, 0.0), T, 0, 90)],
    "m113": [("takim", (-1.9, 1.44), R, 1, 0), ("takim", (-1.9, -1.44), R, -1, 0), ("canta", (-2.3, 1.05), R, 0, 0), ("canta", (-3.0, 1.0), R, 0, 0), ("canta", (-2.4, -1.05), R, 0, 0), ("ag", (-3.6, 0.0), R, 0, 90), ("bakla", (0.55, 0.0), R, 0, 90),
             ("sandik", (-0.6, 0.2), R, 0, 90), ("yakit", (-3.2, -1.1), R, 0, 0), ("bidon", (-3.2, -1.0), R, 0, 0)],
    "m2a2": [("takim", (-3.2, 1.1), R, 0, 0), ("canta", (-3.9, -1.05), R, 0, 0), ("canta", (-4.6, 1.05), R, 0, 0), ("bidon", (-4.7, -1.0), R, 0, 0), ("rulo", (-4.95, 0.0), R, 0, 90), ("bakla", (0.4, 0.0), R, 0, 90), ("yakit", (-3.3, -1.1), R, 0, 0),
             ("halka", (-1.5, 0.5), T, 0, 0), ("halka", (-2.5, -0.75), T, 0, 0), ("sandik", (-2.5, 0.0), T, 0, 90)],
    "bmp2": [("takim", (-3.9, 0.3), R, 0, 0), ("canta", (-3.9, -0.9), R, 0, 0), ("canta", (-4.5, 0.9), R, 0, 0), ("rulo", (-4.75, 0.0), R, 0, 90), ("bidon", (-4.4, -0.95), R, 0, 0), ("yakit", (-3.1, -1.0), R, 0, 0), ("bakla", (0.4, -0.3), R, 0, 90)],
    "btr80": [("takim", (-3.6, 0.8), R, 0, 0), ("canta", (-4.4, -0.7), R, 0, 0), ("canta", (-4.9, 0.6), R, 0, 0), ("rulo", (-3.4, 0.0), R, 0, 90), ("yakit", (-4.2, 0.9), R, 0, 0), ("bidon", (-3.5, -0.9), R, 0, 0)],
    "m1126": [("takim", (-3.4, 1.2), R, 1, 0), ("canta", (-3.6, 0.95), R, 0, 0), ("canta", (-4.3, 0.95), R, 0, 0), ("canta", (-3.6, -0.95), R, 0, 0), ("canta", (-4.3, -0.95), R, 0, 0), ("ag", (-5.0, 0.0), R, 0, 90), ("bidon", (-2.6, 1.0), R, 0, 0),
              ("sandik", (-2.4, -0.9), R, 0, 0), ("sandik", (-3.0, 0.0), R, 0, 90)],
    "m1025": [("canta", (-2.5, 0.6), R, 0, 90), ("canta", (-2.5, -0.6), R, 0, 90)],
    "cougar": [("canta", (-3.0, 0.7), R, 0, 0), ("canta", (-3.7, 0.7), R, 0, 0), ("canta", (-3.2, -0.7), R, 0, 0), ("rulo", (-4.2, 0.0), R, 0, 90), ("sandik", (-2.4, 0.5), R, 0, 0), ("takim", (-2.8, 1.5), R, 1, 0), ("bidon", (-2.4, -0.7), R, 0, 0)],
    "m1083": [("canta", (-0.6, 0.4), R, 0, 0), ("canta", (-0.6, -0.4), R, 0, 0), ("takim", (-3.2, 0.95), R, 1, 0)],
    "m142": [("canta", (-0.6, 0.3), R, 0, 0), ("rulo", (-0.5, -0.4), R, 0, 90)],
}
CABLES = {"m1a2": [[(-4.0, -1.66), (-1.0, -1.67), (0.2, -1.62), (0.85, -1.1)]], "m60t": [[(-3.55, -0.98), (-4.6, -0.98), (-5.4, -0.9), (-5.5, 0.0), (-5.4, 0.9), (-4.4, 0.98)]],
          "t72": [[(-1.2, -1.02), (-0.4, -1.0), (0.3, -0.95), (0.6, -0.3)]], "t90m": [[(-1.2, -1.02), (-0.4, -1.0), (0.3, -0.95)]]}


def cable(surface, path):
    """Çekme halatı: yüzeye yatar, uçlarında halka."""
    line = []
    for a, b in zip(path, path[1:]):
        n = max(2, int(math.dist(a, b) / 0.12))
        for k in range(n):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            hit = surface.drop(x, y, "Root")
            if hit:
                line.append(Vector((x, y + 0.012 * math.sin(k * 0.9), hit[0] + 0.016)))
    if len(line) < 6:
        return
    for _ in range(2):  # basamaklarda köprü kurar
        line = [line[0]] + [Vector((q.x, q.y, max(q.z, (p.z + r.z) / 2))) for p, q, r in zip(line, line[1:], line[2:])] + [line[-1]]
    pipe(line, 0.014, "M_Celik")
    for p, q in ((line[0], line[1]), (line[-1], line[-2])):
        d = (p - q).normalized()
        s = Vector((-d.y, d.x, 0)).normalized()
        pipe([p - d * 0.06, p + d * 0.02 + s * 0.035, p + d * 0.09 + s * 0.045, p + d * 0.14, p + d * 0.09 - s * 0.045, p + d * 0.02 - s * 0.035, p - d * 0.06], 0.014, "M_Celik")
        rod(p - d * 0.14, p - d * 0.02, 0.022, "M_Celik", sides=10)


# --- Kaynak dikişi ---
def welds(limit=900):
    """Aynı bölümdeki büyük boyalı parçaların kesişme çizgisine ince ve düzensiz dikiş."""
    big = []
    for o, bone in parts:
        if bone in STILL and o.data.materials and o.data.materials[0].name in ("M_Boya", "M_BoyaKoyu"):
            size = sorted(o.dimensions, reverse=True)
            if size[0] > 0.42 and size[1] > 0.10:
                bm = bmesh.new()
                bm.from_mesh(o.data)
                bm.transform(o.matrix_world)
                bmesh.ops.triangulate(bm, faces=bm.faces[:])
                bm.faces.ensure_lookup_table()
                big.append((bm, BVHTree.FromBMesh(bm), bone))
    lines = {}
    for i, (a, ta, bone) in enumerate(big):
        for b, tb, other in big[i + 1:]:
            if other != bone:
                continue
            for fa, fb in ta.overlap(tb):
                fa, fb = a.faces[fa], b.faces[fb]
                if abs(fa.normal.dot(fb.normal)) > 0.94:
                    continue
                cuts = []
                for f, g in ((fa, fb), (fb, fa)):
                    v = [x.co for x in f.verts]
                    for p, q in zip(v, v[1:] + v[:1]):
                        dp, dq = (p - g.verts[0].co).dot(g.normal), (q - g.verts[0].co).dot(g.normal)
                        if dp * dq < 0:
                            at = p + (q - p) * (dp / (dp - dq))
                            w = [x.co for x in g.verts]
                            if all((w[(k + 1) % 3] - w[k]).cross(at - w[k]).dot(g.normal) >= -1e-7 for k in range(3)):
                                cuts.append(at)
                if len(cuts) == 2 and (cuts[0] - cuts[1]).length > 0.012:
                    lines.setdefault(bone, []).append((cuts[0], cuts[1], (fa.normal + fb.normal).normalized()))
    for bm, _, _ in big:
        bm.free()
    everything = Surface()
    rng, total = random.Random(5), 0
    for bone, segments in lines.items():
        bm = bmesh.new()
        segments.sort(key=lambda s: -(s[0] - s[1]).length)
        for p, q, out in segments:
            if total >= limit:
                break
            middle = (p + q) / 2 + out * 0.02
            if everything.tree.ray_cast(middle, out, 0.35)[0] is not None:  # içeride kalan çizgi
                continue
            along = (q - p).normalized()
            s = out.cross(along).normalized()
            n = max(1, min(40, int((q - p).length / 0.022)))
            before = None
            for k in range(n + 1):
                r = 0.0068 * rng.uniform(0.75, 1.3)
                c = p + (q - p) * k / n
                ring = [bm.verts.new(c + s * r * x + out * r * z) for x, z in ((-1.5, -0.6), (-0.7, 0.75), (0.7, 0.75), (1.5, -0.6))]
                if before:
                    for m in range(3):
                        bm.faces.new((before[m], before[m + 1], ring[m + 1], ring[m]))
                before = ring
            total += 1
        if bm.faces:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            mesh = bpy.data.meshes.new("dikis")
            bm.to_mesh(mesh)
            o = bpy.data.objects.new("dikis", mesh)
            bpy.context.scene.collection.objects.link(o)
            bicim.finish(o, "M_Boya", bone)
        bm.free()
    return total


# --- Girinti gölgesi ---
def shade(cell=0.13, rays=22, seed=3):
    """Köşelerin ne kadar kapalı olduğunu "Golge" rengine yazar: r geniş, g yakın çevre (1 açık). Büyük yüzler önce karelere bölünür ki gölge yüzün ortasında da görünsün."""
    bpy.context.view_layer.update()
    for o, bone in parts:
        if bone not in STILL or max(o.dimensions) < 0.3:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        for axis in range(3):
            large = [f for f in bm.faces if max(max(v.co[axis] for v in f.verts) - min(v.co[axis] for v in f.verts) for _ in (0,)) > cell * 1.4 and f.calc_area() > 0.004]
            if not large:
                continue
            low, high = min(v.co[axis] for f in large for v in f.verts), max(v.co[axis] for f in large for v in f.verts)
            n = int((high - low) / cell)
            normal = Vector([1 if k == axis else 0 for k in range(3)])
            for k in range(1, n + 1):
                at = low + (high - low) * k / (n + 1)
                faces = [f for f in bm.faces if f.calc_area() > 0.004 and min(v.co[axis] for v in f.verts) < at - 1e-4 and max(v.co[axis] for v in f.verts) > at + 1e-4]
                if faces:
                    geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
                    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=normal * at, plane_no=normal)
        bm.to_mesh(o.data)
        bm.free()
    everything = Surface().tree
    rng = np.random.default_rng(seed)
    z, a = rng.uniform(0.08, 1, rays), np.arange(rays) * 2.39996
    ways = [Vector((math.sqrt(1 - q * q) * math.cos(t), math.sqrt(1 - q * q) * math.sin(t), q)) for q, t in zip(np.sqrt(z), a)]
    for o, bone in parts:
        me = o.data
        value = np.ones((len(me.vertices), 4), np.float32)
        value[:, 2] = 0.5  # ölçek: rengin yolda hangi eğriden geçtiğini malzeme bundan anlar
        if bone in STILL:
            m = o.matrix_world
            normals = [(m.to_3x3() @ n.vector).normalized() for n in me.vertex_normals]
            for v, n in zip(me.vertices, normals):
                start, turn = m @ v.co + n * 0.012, n.to_track_quat("Z", "Y")
                wide = near = 0.0
                for w in ways:
                    d = turn @ w
                    _, _, _, far = everything.ray_cast(start, d, 1.6)
                    if far is None and d.z < -0.05:  # yer de kapatır ama uzaktadır
                        far = 0.9 + 0.35 * start.z / -d.z
                    if far is not None:
                        wide += max(0.0, 1 - far / 1.6)
                        near += max(0.0, 1 - far / 0.22)
                value[v.index, 0], value[v.index, 1] = max(0.0, 1 - 1.15 * wide / rays), max(0.0, 1 - 1.3 * near / rays)
        layer = me.color_attributes.new("Golge", "BYTE_COLOR", "CORNER")
        own = np.empty(len(me.loops), int)
        me.loops.foreach_get("vertex_index", own)
        layer.data.foreach_set("color_srgb", value[own].ravel())
        me.color_attributes.active_color = layer


def fit(key):
    """Eşyayı ve dikişleri ekler; konamayan eşyayı bildirir."""
    materials()
    bpy.context.view_layer.update()
    surface, seed = Surface(), 0
    for path in CABLES.get(key, []):
        cable(surface, path)
    lost = []
    for name, want, bone, side, turn in KITS.get(key, []):
        build, size = ITEMS[name]
        seed += 1
        move = surface.seek(want, size[::-1] if turn else size, bone, side, level_only=not side and name in ("canta", "bidon", "sandik", "rulo", "ag"))
        if move is None:
            lost.append(name)
            continue
        move = move @ Matrix.Rotation(math.radians(turn + (0 if name in ("takim", "bakla", "kapak", "kapakkucuk", "korkuluk") else 4 * math.sin(seed * 2.3))), 4, "Z")
        how = dict(bone=bone, move=move)
        if name == "canta":
            how |= dict(seed=seed, look=("M_Canta", "M_CantaKoyu")[seed % 2], length=0.54 + 0.05 * (seed % 3))
        if name in ("rulo", "ag"):
            how |= dict(seed=seed)
        build(**how)
    seams = welds()
    shade()
    print(f"URETILDI donatım {key}: {len(KITS.get(key, [])) - len(lost)} eşya, {seams} dikiş" + (f"; yer bulunamadı: {', '.join(lost)}" if lost else ""))
