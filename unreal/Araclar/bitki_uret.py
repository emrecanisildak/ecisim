# Konya bozkırının otlarını, çalılarını ve ekinlerini üretir; doku yoktur, her yaprak gerçek geometridir (Nanite, opak).
# Kullanım: blender -b --factory-startup --python bitki_uret.py -- <çıktı klasörü> [--onizle resim.png] [ad ...]
# Köşe rengi: sRGB yüzey rengi. UV0.x: rüzgârda sallanma (0 kök, 1 tepe), UV0.y: yaprağa özgü rastgele, UV1.x: gölgede kalma (1 açık).
# Alfa boş bırakılır: motor vokselde onu normal dağılımı için kullanır.
# Ekin yamalarında sıralar +X yönündedir; yamalar yan yana dizilince tarla kesintisiz olur.
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

UP = Vector((0, 0, 1))


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


class Plant:
    """Köşeleri toplar; bitince tek nesne olur. Işık yumuşasın diye normaller yukarı eğilir (soft)."""

    def __init__(self, seed, soft=0.6):
        self.r = random.Random(seed)
        self.soft = soft
        self.co, self.nor, self.col, self.uv, self.faces = [], [], [], [], []

    def vertex(self, p, n, color, shade, sway, rnd):
        self.co.append(tuple(p))
        self.nor.append(tuple((Vector(n).normalized() * (1 - self.soft) + UP * self.soft).normalized()))
        self.col.append((*color, shade))
        self.uv.append((sway, rnd))
        return len(self.co) - 1

    def strip(self, path, widths, side, colors, shades, sways, fold=0.0):
        """Yol boyunca şerit; fold > 0 ise orta damarı çöken iki yüzlü yaprak. Son genişlik 0 ise uç üçgendir."""
        rnd = self.r.random()
        rows = []
        for i, p in enumerate(path):
            along = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            across = (side - along * side.dot(along)).normalized()
            n = across.cross(along).normalized()
            if n.z < 0: n = -n
            w = widths[i] / 2
            args = (colors[i], shades[i], sways[i], rnd)
            if w <= 1e-6: rows.append([self.vertex(p, n, *args)])
            elif fold: rows.append([self.vertex(p - across * w, n - across * fold, *args), self.vertex(p - n * w * fold, n, *args), self.vertex(p + across * w, n + across * fold, *args)])
            else: rows.append([self.vertex(p - across * w, n - across * 0.35, *args), self.vertex(p + across * w, n + across * 0.35, *args)])
        for a, b in zip(rows, rows[1:]):
            for k in range(max(len(a), len(b)) - 1):
                if len(b) == 1: self.faces.append((a[k], a[k + 1], b[0]))
                elif len(a) == 1: self.faces.append((a[0], b[k + 1], b[k]))
                else: self.faces.append((a[k], a[k + 1], b[k + 1], b[k]))

    def blade(self, base, angle, length, width, lean, curl, root, tip, segments=3, sway=1.0, shade=0.45, fold=0.0, top=None):
        """Kökten çıkan, dışa yatıp kıvrılan yaprak. lean: başlangıç eğimi, curl: uçtaki ek eğim (radyan)."""
        out = Vector((math.cos(angle), math.sin(angle), 0))
        side = Vector((-out.y, out.x, 0))
        p, path = Vector(base), [Vector(base)]
        for i in range(segments):
            tilt = lean + curl * ((i + 0.5) / segments) ** 1.3
            p = p + (UP * math.cos(tilt) + out * math.sin(tilt)) * (length / segments)
            path.append(p.copy())
        t = [i / segments for i in range(segments + 1)]
        self.strip(path, [width * (1 - x ** 2.2) if top is None else width * (1 - x) + top * x for x in t], side, [mix(root, tip, x) for x in t],
                   [shade + (1 - shade) * min(1, x * 1.6) for x in t], [sway * x ** 1.5 for x in t], fold)
        return path[-1]

    def stem(self, a, b, ra, rb, ca, cb, sway_a, sway_b, sides=3, shade_a=0.6, shade_b=1.0):
        axis = (b - a).normalized()
        x = axis.orthogonal().normalized()
        y = axis.cross(x)
        rnd = self.r.random()
        ring = []
        for p, r, c, s, h in ((a, ra, ca, sway_a, shade_a), (b, rb, cb, sway_b, shade_b)):
            ring.append([self.vertex(p + (x * math.cos(k * 2 * math.pi / sides) + y * math.sin(k * 2 * math.pi / sides)) * r,
                                     x * math.cos(k * 2 * math.pi / sides) + y * math.sin(k * 2 * math.pi / sides), c, h, s, rnd) for k in range(sides)])
        for k in range(sides):
            j = (k + 1) % sides
            self.faces.append((ring[0][k], ring[0][j], ring[1][j], ring[1][k]))

    def bead(self, center, axis, length, radius, color, sway, sides=4, dark=0.8):
        """İğ biçimli tane: başak, tomurcuk, taç."""
        axis = axis.normalized()
        x = axis.orthogonal().normalized()
        y = axis.cross(x)
        rnd = self.r.random()
        low = self.vertex(center - axis * length / 2, -axis, mix((0, 0, 0), color, dark), 0.8, sway, rnd)
        high = self.vertex(center + axis * length / 2, axis, color, 1, sway, rnd)
        rings = []
        for h, k in ((-0.2, 1.0), (0.25, 0.75)):
            rings.append([self.vertex(center + axis * length * h + (x * math.cos(i * 2 * math.pi / sides) + y * math.sin(i * 2 * math.pi / sides)) * radius * k,
                                      x * math.cos(i * 2 * math.pi / sides) + y * math.sin(i * 2 * math.pi / sides), color, 1, sway, rnd) for i in range(sides)])
        for i in range(sides):
            j = (i + 1) % sides
            self.faces += [(low, rings[0][j], rings[0][i]), (rings[0][i], rings[0][j], rings[1][j], rings[1][i]), (rings[1][i], rings[1][j], high)]

    def leaf(self, base, direction, length, width, color, sway, shade=1.0, droop=0.0, fold=0.25, segments=2):
        direction = direction.normalized()
        side = direction.cross(UP)
        side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
        side = Matrix.Rotation(self.r.uniform(-0.7, 0.7), 3, direction) @ side
        path = [base + direction * length * (i / segments) - UP * droop * length * (i / segments) ** 2 for i in range(segments + 1)]
        widths = [width * w for w in ((0.35, 1.0, 0.0) if segments == 2 else (0.3, 0.95, 0.85, 0.0) if segments == 3 else (0.25, 0.8, 1.0, 0.7, 0.0))]
        dark = mix((0, 0, 0), color, 0.8)
        self.strip(path, widths, side, [mix(dark, color, i / segments) for i in range(segments + 1)], [shade] * (segments + 1), [sway] * (segments + 1), fold)

    def finish(self, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.co, [], self.faces)
        mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
        loops = np.empty(len(mesh.loops), np.int32)
        mesh.loops.foreach_get('vertex_index', loops)
        color = mesh.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
        renk = np.asarray(self.col, np.float32)[loops]
        golge = np.stack([renk[:, 3], np.zeros(len(renk), np.float32)], 1)
        renk[:, 3] = 1
        color.data.foreach_set('color_srgb', renk.ravel())
        uv = mesh.uv_layers.new(name='UV')
        uv.data.foreach_set('uv', np.asarray(self.uv, np.float32)[loops].ravel())
        mesh.uv_layers.new(name='Golge').data.foreach_set('uv', golge.ravel())
        mesh.normals_split_custom_set_from_vertices(self.nor)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


# --- Bozkır ---

STRAW = ((0.52, 0.44, 0.29), (0.80, 0.71, 0.49))
PALE = ((0.56, 0.50, 0.36), (0.86, 0.80, 0.62))
OLIVE = ((0.33, 0.34, 0.19), (0.60, 0.58, 0.33))
FRESH = ((0.24, 0.32, 0.13), (0.47, 0.56, 0.25))
GREY = (0.48, 0.52, 0.40)


def tuft(p, at, blades, height, spread, palette, width=0.0035, lean=0.5, curl=0.7, segments=3, sway=0.6):
    r = p.r
    for _ in range(blades):
        a = r.uniform(0, 2 * math.pi)
        d = spread * math.sqrt(r.random())
        root, tip = palette[min(int(r.random() ** 1.6 * len(palette)), len(palette) - 1)]
        k = r.uniform(0.82, 1.12)
        p.blade(at + Vector((math.cos(a) * d, math.sin(a) * d, -0.01)), a + r.uniform(-0.6, 0.6), height * r.uniform(0.5, 1.1), width * r.uniform(0.7, 1.3),
                lean * r.uniform(0.1, 1.0), curl * r.uniform(0.2, 1.2), tuple(c * k for c in root), tuple(min(1, c * k) for c in tip), segments, sway * height / 0.5)


def scatter(p, count, size, gap):
    out = []
    for _ in range(count * 12):
        v = Vector((p.r.uniform(-size, size) / 2, p.r.uniform(-size, size) / 2, 0))
        if all((v - o).length > gap for o in out): out.append(v)
        if len(out) == count: break
    return out


def yumak(seed, green):
    """Kısa yumak otu öbekleri: bozkır zeminini kapatan ana bitki."""
    p = Plant(seed, 0.7)
    for at in scatter(p, 15, 1.35, 0.17):
        big = p.r.random() ** 1.5
        tuft(p, at, int(16 + 26 * big), 0.075 + 0.13 * big, 0.022 + 0.05 * big, ((OLIVE, FRESH, STRAW) if p.r.random() < green else (STRAW, PALE, OLIVE)), 0.0034, 0.75, 0.8, 2)
    return p


def seyrek(seed):
    """Tek tek kısa saplar ve yere yatmış kuru ot: öbeklerin arası."""
    p = Plant(seed, 0.75)
    for _ in range(190):
        at = Vector((p.r.uniform(-0.8, 0.8), p.r.uniform(-0.8, 0.8), -0.005))
        flat = p.r.random() < 0.45
        root, tip = p.r.choice((STRAW, PALE, STRAW, OLIVE))
        p.blade(at, p.r.uniform(0, 6.28), p.r.uniform(0.04, 0.13), 0.0036, 1.35 if flat else p.r.uniform(0.1, 0.7), 0.25, root, tip, 2, 0.15, 0.7)
    return p


def sorguc(seed, height):
    """Sorguç otu (Stipa): ince yapraklı, tepesi tüylü yüksek öbek."""
    p = Plant(seed)
    tuft(p, Vector((0, 0, 0)), 120, height * 0.62, 0.07, (STRAW, OLIVE, PALE), 0.003, 0.55, 0.9, 4, 0.9)
    for _ in range(26):
        a = p.r.uniform(0, 6.28)
        at = Vector((math.cos(a), math.sin(a), 0)) * p.r.uniform(0, 0.06)
        end = p.blade(at, a, height * p.r.uniform(0.8, 1.05), 0.0028, p.r.uniform(0.05, 0.3), 0.35, STRAW[0], PALE[1], 3, 1, top=0.002)
        for k in range(3):
            p.blade(end - UP * k * 0.02, a + p.r.uniform(-0.5, 0.5), height * p.r.uniform(0.22, 0.4), 0.004, p.r.uniform(0.5, 0.9), 0.9, PALE[1], (0.93, 0.90, 0.80), 3, 1.0, 1.0)
    return p


def geven(seed, radius):
    """Geven: dikenli, gri-yeşil yastık çalı."""
    p = Plant(seed, 0.35)
    height = radius * 0.72
    for _ in range(int(900 * (radius / 0.3) ** 1.6)):
        a, z = p.r.uniform(0, 6.28), p.r.random() ** 0.8
        ring = math.sqrt(max(0, 1 - z * z))
        n = Vector((math.cos(a) * ring, math.sin(a) * ring, z * 0.8 + 0.1)).normalized()
        depth = p.r.uniform(0.72, 1.0)
        at = Vector((math.cos(a) * ring * radius, math.sin(a) * ring * radius, z * height)) * depth
        k = p.r.uniform(0.75, 1.15)
        if p.r.random() < 0.3: p.blade(at, a, 0.045, 0.0025, math.acos(max(-1, min(1, n.z))), 0.1, (0.50, 0.43, 0.30), (0.74, 0.68, 0.50), 1, 0.05, 0.8)
        else: p.leaf(at, n + Vector((p.r.uniform(-1, 1), p.r.uniform(-1, 1), p.r.uniform(-0.3, 1))) * 0.6, 0.038, 0.012, tuple(c * k for c in GREY), 0.06, 0.35 + 0.65 * max(0, (depth - 0.72) / 0.28) * (0.4 + 0.6 * z))
    for _ in range(int(18 * radius / 0.3)):
        a, z = p.r.uniform(0, 6.28), p.r.uniform(0.3, 1)
        ring = math.sqrt(1 - z * z)
        p.bead(Vector((math.cos(a) * ring * radius, math.sin(a) * ring * radius, z * height)) * 1.02, UP, 0.016, 0.007, (0.80, 0.72, 0.42), 0.06)
    return p


def bush(seed, height, stems, leaf, colors, wood, count, spread=0.55):
    """Dipten dallanan yarı çalı: yavşan, üzerlik."""
    p = Plant(seed, 0.45)
    for _ in range(stems):
        a, lean = p.r.uniform(0, 6.28), p.r.uniform(0.05, spread)
        d = Vector((math.cos(a) * math.sin(lean), math.sin(a) * math.sin(lean), math.cos(lean)))
        length = height * p.r.uniform(0.65, 1.05)
        foot = Vector((math.cos(a), math.sin(a), 0)) * p.r.uniform(0, 0.05)
        knee = foot + d * length * 0.5
        end = knee + (d + Vector((p.r.uniform(-1, 1), p.r.uniform(-1, 1), 0.6)) * 0.25).normalized() * length * 0.5
        p.stem(foot, knee, 0.004, 0.003, wood, wood, 0, 0.3)
        p.stem(knee, end, 0.003, 0.0012, wood, colors[0], 0.3, 0.8)
        for _ in range(count):
            t = p.r.uniform(0.2, 1.0) ** 0.75
            at = foot.lerp(knee, t * 2) if t < 0.5 else knee.lerp(end, t * 2 - 1)
            way = Vector((p.r.uniform(-1, 1), p.r.uniform(-1, 1), p.r.uniform(-0.1, 1.2)))
            k = p.r.uniform(0.8, 1.15)
            p.leaf(at + way * 0.012, way, leaf * p.r.uniform(0.6, 1.2), leaf * 0.24, tuple(min(1, c * k) for c in p.r.choice(colors)), 0.2 + 0.6 * t, 0.4 + 0.6 * t, 0.15)
    return p


def diken(seed, height, dry):
    """Deve dikeni ve boğa dikeni: dikenli yaprak, top başlık."""
    p = Plant(seed, 0.35)
    wood = (0.58, 0.49, 0.34) if dry else (0.42, 0.47, 0.36)
    green = (0.66, 0.57, 0.40) if dry else (0.45, 0.52, 0.40)
    head = (0.55, 0.42, 0.28) if dry else (0.45, 0.42, 0.62)
    for i in range(12):
        p.leaf(Vector((0, 0, 0.01)), Vector((math.cos(i * 0.55 * 2), math.sin(i * 0.55 * 2), 0.28)), 0.17 * p.r.uniform(0.7, 1.2), 0.05, green, 0.05, 0.75, 0.25, 0.3, 4)
    for _ in range(p.r.randint(2, 4)):
        a = p.r.uniform(0, 6.28)
        top = Vector((math.cos(a) * 0.12, math.sin(a) * 0.12, height * p.r.uniform(0.75, 1.05)))
        p.stem(Vector((0, 0, 0)), top, 0.006, 0.003, wood, wood, 0, 0.8, 4)
        for k in range(7):
            t = p.r.uniform(0.15, 0.95)
            p.leaf(top * t, Vector((p.r.uniform(-1, 1), p.r.uniform(-1, 1), 0.5)), 0.09 * (1.2 - t), 0.022, green, t * 0.7, 0.9, 0.2, 0.3)
        for k in range(p.r.randint(2, 4)):
            b = p.r.uniform(0, 6.28)
            tip = top + Vector((math.cos(b) * 0.07, math.sin(b) * 0.07, p.r.uniform(0.02, 0.10)))
            p.stem(top * p.r.uniform(0.7, 1), tip, 0.0025, 0.002, wood, wood, 0.7, 0.85)
            p.bead(tip, UP, 0.035, 0.014, head, 0.85, 6)
            for s in range(9): p.blade(tip - UP * 0.008, s * 0.7, 0.028, 0.003, 1.1, 0.1, green, wood, 1, 0.85, 1)
    return p


def cicek(seed, kind):
    """Yol ve tarla kenarı çiçekleri: gelincik, sarı papatya, mavi peygamber çiçeği."""
    p = Plant(seed, 0.5)
    petal = {'gelincik': (0.80, 0.10, 0.05), 'papatya': (0.90, 0.72, 0.12), 'mavi': (0.30, 0.33, 0.78)}[kind]
    for at in scatter(p, 13, 1.3, 0.16):
        height = p.r.uniform(0.18, 0.42)
        tuft(p, at, 14, height * 0.5, 0.03, (FRESH, OLIVE), 0.004, 0.6, 0.5, 2)
        for _ in range(p.r.randint(1, 3)):
            top = at + Vector((p.r.uniform(-0.06, 0.06), p.r.uniform(-0.06, 0.06), height * p.r.uniform(0.75, 1.1)))
            p.stem(at, top, 0.0018, 0.0014, FRESH[0], FRESH[1], 0, 0.8)
            tilt = Vector((p.r.uniform(-0.4, 0.4), p.r.uniform(-0.4, 0.4), 1)).normalized()
            count, size = (4, 0.034) if kind == 'gelincik' else (9, 0.018)
            for k in range(count):
                a = k * 2 * math.pi / count
                p.leaf(top, Vector((math.cos(a), math.sin(a), 0.45)) + tilt * 0.2, size, size * (1.25 if count == 4 else 0.45), tuple(c * p.r.uniform(0.85, 1.1) for c in petal), 0.8, 1, 0, 0.2)
            p.bead(top + tilt * 0.004, tilt, 0.012, 0.006, (0.10, 0.09, 0.07) if kind == 'gelincik' else (0.60, 0.42, 0.08), 0.8)
    return p


# --- Ekin yamaları ---

def bugday(seed, green):
    """Bir metrekare buğday: 14 cm aralıklı yedi sıra, eğik başaklar."""
    p = Plant(seed, 0.55)
    low, stalk, ear = ((0.20, 0.27, 0.11), (0.36, 0.46, 0.19), (0.50, 0.58, 0.28)) if green else ((0.55, 0.44, 0.25), (0.78, 0.64, 0.36), (0.85, 0.69, 0.38))
    for row in range(7):
        for k in range(38):
            at = Vector(((k + p.r.uniform(-0.4, 0.4)) / 38 - 0.5, (row + 0.5) / 7 - 0.5 + p.r.gauss(0, 0.014), 0))
            h, a, k2 = p.r.gauss(0.80, 0.045), p.r.uniform(0, 6.28), p.r.uniform(0.86, 1.1)
            tone = lambda c: tuple(min(1, x * k2) for x in c)
            end = p.blade(at, a, h, 0.0042, p.r.uniform(0, 0.10), 0.12, tone(low), tone(stalk), 2, 0.85, 0.3, top=0.003)
            bend = Vector((math.cos(a), math.sin(a), 0)) * p.r.uniform(0.2, 0.9) + UP
            p.bead(end + bend.normalized() * 0.038, bend, 0.085, 0.0068, tone(ear), 1, 4)
            for _ in range(3): p.blade(end + bend.normalized() * 0.05, p.r.uniform(0, 6.28), 0.075, 0.0016, p.r.uniform(0.15, 0.55), 0.1, tone(ear), tone(mix(ear, (1, 0.95, 0.8), 0.35)), 1, 1, 1)
            if p.r.random() < 0.7: p.blade(at + UP * h * p.r.uniform(0.35, 0.7), p.r.uniform(0, 6.28), 0.17, 0.008, 0.7, 1.5, tone(stalk), tone(mix(stalk, ear, 0.5)), 3, 0.7, 0.7)
    return p


def aniz(seed):
    """Biçilmiş tahıl: sıra sıra kısa sap, arada dökülmüş saman."""
    p = Plant(seed, 0.6)
    for row in range(7):
        for k in range(30):
            at = Vector(((k + p.r.uniform(-0.45, 0.45)) / 30 - 0.5, (row + 0.5) / 7 - 0.5 + p.r.gauss(0, 0.013), -0.01))
            tone = p.r.uniform(0.85, 1.1)
            p.blade(at, p.r.uniform(0, 6.28), p.r.gauss(0.145, 0.025), 0.0052, p.r.uniform(0, 0.3), 0.05, tuple(c * tone for c in (0.52, 0.42, 0.26)), tuple(min(1, c * tone) for c in (0.84, 0.73, 0.49)), 1, 0.05, 0.45, top=0.0045)
    for _ in range(150):
        at = Vector((p.r.uniform(-0.5, 0.5), p.r.uniform(-0.5, 0.5), p.r.uniform(0.004, 0.03)))
        p.blade(at, p.r.uniform(0, 6.28), p.r.uniform(0.06, 0.22), 0.0045, 1.5, p.r.uniform(-0.1, 0.15), (0.70, 0.60, 0.40), (0.88, 0.79, 0.57), 1, 0, 0.8, top=0.004)
    return p


def pancar(seed):
    """Şeker pancarı: 45 cm aralıklı iki sıra, geniş parlak yaprak."""
    p = Plant(seed, 0.4)
    for row in (-0.225, 0.225):
        for k in range(4):
            at = Vector(((k + 0.5) / 4 * 0.9 - 0.45 + p.r.uniform(-0.03, 0.03), row + p.r.uniform(-0.02, 0.02), 0))
            for i in range(15):
                a, inner = i * 2.4 + p.r.uniform(-0.3, 0.3), i / 15
                lean = 1.05 - 0.8 * inner
                d = Vector((math.cos(a) * math.sin(lean), math.sin(a) * math.sin(lean), math.cos(lean)))
                foot = at + d * 0.13 * p.r.uniform(0.8, 1.2)
                tone = p.r.uniform(0.8, 1.15)
                p.stem(at, foot, 0.005, 0.004, (0.45, 0.52, 0.28), (0.45, 0.55, 0.27), 0, 0.2, 3, 0.35, 0.7)
                p.leaf(foot, d + Vector((0, 0, 0.1)), p.r.uniform(0.17, 0.25), p.r.uniform(0.10, 0.14), tuple(c * tone for c in (0.24, 0.38, 0.12)), 0.35, 0.55 + 0.45 * inner, 0.35, 0.3, 4)
    return p


def misir(seed):
    """Mısır: 70 cm aralıklı iki sıra."""
    p = Plant(seed, 0.35)
    for row in (-0.35, 0.35):
        for k in range(6):
            at = Vector(((k + 0.5) / 6 * 1.2 - 0.6 + p.r.uniform(-0.02, 0.02), row + p.r.uniform(-0.02, 0.02), 0))
            h, face = p.r.gauss(1.65, 0.08), p.r.uniform(-0.5, 0.5) + math.pi / 2
            top = at + Vector((p.r.uniform(-0.05, 0.05), p.r.uniform(-0.05, 0.05), h))
            p.stem(at, top, 0.012, 0.005, (0.36, 0.42, 0.18), (0.45, 0.54, 0.24), 0, 0.8, 5, 0.35)
            for i in range(11):
                t = 0.1 + 0.82 * i / 11
                a = face + (i % 2) * math.pi + p.r.uniform(-0.35, 0.35)
                tone = p.r.uniform(0.85, 1.12)
                length = 0.72 * math.sin(math.pi * min(1, 0.25 + t * 0.8)) * p.r.uniform(0.85, 1.1)
                p.blade(at.lerp(top, t), a, length, 0.075, 0.45, 1.75, tuple(c * tone for c in (0.24, 0.35, 0.12)), tuple(c * tone for c in (0.38, 0.50, 0.19)), 6, 0.3 + 0.7 * t, 0.4 + 0.6 * t, 0.25)
            for _ in range(8): p.blade(top, p.r.uniform(0, 6.28), 0.22, 0.007, p.r.uniform(0.1, 0.7), 0.3, (0.62, 0.55, 0.32), (0.74, 0.66, 0.42), 2, 1, 1)
    return p


def aycicegi(seed, kuru=False):
    """Ayçiçeği: 70 cm aralıklı iki sıra, başlar aynı yöne bakar. Kurusunda taç dökülmüş, baş yere eğilmiş, yaprak sapa sarkmıştır."""
    p = Plant(seed, 0.35)
    for row in (-0.35, 0.35):
        for k in range(4):
            at = Vector(((k + 0.5) / 4 * 1.2 - 0.6 + p.r.uniform(-0.03, 0.03), row + p.r.uniform(-0.03, 0.03), 0))
            h = p.r.gauss(1.40, 0.09)
            top = at + Vector((0.03, p.r.uniform(-0.03, 0.03), h))
            p.stem(at, top, 0.013, 0.008, *(((0.58, 0.52, 0.41), (0.68, 0.61, 0.48)) if kuru else ((0.38, 0.45, 0.20), (0.45, 0.55, 0.25))), 0, 0.8, 5, 0.35)
            for i in range(12):
                t = 0.18 + 0.74 * i / 12
                a, tone = i * 2.4 + p.r.uniform(-0.3, 0.3), p.r.uniform(0.85, 1.12)
                if kuru and p.r.random() < 0.3: continue  # dökülmüş yaprak
                size = (0.19 if kuru else 0.25) * math.sin(math.pi * min(1, 0.2 + t * 0.75))
                d = Vector((math.cos(a), math.sin(a), 0.35))
                foot = at.lerp(top, t) + d.normalized() * 0.10
                sap = (0.62, 0.55, 0.43) if kuru else (0.42, 0.51, 0.24)
                p.stem(at.lerp(top, t), foot, 0.004, 0.003, sap, sap, t * 0.7, t * 0.8)
                p.leaf(foot, d - UP * (1.9 if kuru else 0.5), size, size * (0.5 if kuru else 0.85), tuple(c * tone for c in (p.r.choice(((0.55, 0.48, 0.37), (0.62, 0.55, 0.43), (0.47, 0.42, 0.33))) if kuru else (0.24, 0.35, 0.13))), t * 0.8, 0.4 + 0.6 * t, 0.3 if kuru else 0.5, 0.6 if kuru else 0.2, 4)
            look = Vector((1, p.r.uniform(-0.25, 0.25), p.r.uniform(-1.6, -0.7) if kuru else p.r.uniform(-0.15, 0.25))).normalized()
            c, u = top + look * 0.035, look.orthogonal().normalized()
            v, rnd = look.cross(u), p.r.random()
            size = p.r.uniform(0.075, 0.10)
            mid = p.vertex(c + look * 0.012, look, (0.30, 0.25, 0.20) if kuru else (0.20, 0.12, 0.05), 1, 0.9, rnd)
            rim = [p.vertex(c + (u * math.cos(i * 0.6283) + v * math.sin(i * 0.6283)) * size, look, (0.40, 0.34, 0.27) if kuru else (0.34, 0.22, 0.08), 1, 0.9, rnd) for i in range(10)]
            p.faces += [(mid, rim[i], rim[(i + 1) % 10]) for i in range(10)]
            if kuru:  # başın kabarık sırtı ve kıvrılmış çanak yaprakları
                back = p.vertex(c - look * 0.035, -look, (0.60, 0.53, 0.40), 1, 0.9, rnd)
                edge = [p.vertex(p.co[i], -look, (0.52, 0.45, 0.34), 1, 0.9, rnd) for i in rim]
                p.faces += [(back, edge[(i + 1) % 10], edge[i]) for i in range(10)]
                for i in range(12):
                    d = u * math.cos(i * 0.5236) + v * math.sin(i * 0.5236)
                    p.leaf(c + d * size * 0.95, d - look * 0.5, size * 0.4, size * 0.22, (0.57, 0.49, 0.37), 0.9, 1, 0, 0.3)
                continue
            for i in range(20):
                a = i * 2 * math.pi / 20
                d = u * math.cos(a) + v * math.sin(a)
                p.leaf(c + d * size * 0.92, d + look * p.r.uniform(-0.1, 0.35), size * 0.85, size * 0.32, (0.95, 0.68, 0.05), 0.9, 1, 0, 0.15)
    return p


def yonca(seed):
    """Yonca: sık, yeşil, mor çiçekli örtü."""
    p = Plant(seed, 0.55)
    for _ in range(110):
        at = Vector((p.r.uniform(-0.52, 0.52), p.r.uniform(-0.52, 0.52), 0))
        h, a, lean = p.r.uniform(0.26, 0.44), p.r.uniform(0, 6.28), p.r.uniform(0, 0.35)
        top = at + Vector((math.cos(a) * math.sin(lean), math.sin(a) * math.sin(lean), math.cos(lean))) * h
        p.stem(at, top, 0.002, 0.0014, (0.25, 0.32, 0.14), (0.34, 0.46, 0.20), 0, 0.7, 3, 0.3)
        for k in range(11):
            t, tone = p.r.uniform(0.3, 1), p.r.uniform(0.8, 1.15)
            way = Vector((p.r.uniform(-1, 1), p.r.uniform(-1, 1), p.r.uniform(0.1, 0.9)))
            p.leaf(at.lerp(top, t), way, 0.032, 0.016, tuple(c * tone for c in (0.24, 0.40, 0.14)), t * 0.7, 0.3 + 0.7 * t, 0.1)
        if p.r.random() < 0.25: p.bead(top, UP, 0.03, 0.009, (0.45, 0.28, 0.62), 0.8, 5)
    return p


# --- Taş ---

def tas(p, at, s, rng, kat=0.0, bolum=3):
    """Düzlemlerle kesilmiş tek kireç taşı; yüzeyler ayrı normal alır, kenarı keskin durur. kat: yatık katman basamaklarının kalınlığı (m)."""
    from mathutils import noise
    stretch = Vector((rng.uniform(0.9, 1.5), rng.uniform(0.7, 1.1), rng.uniform(0.45, 0.8))) * s
    turn = Matrix.Rotation(rng.uniform(0, 6.28), 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.25, 0.25), 3, 'X')
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=bolum, radius=0.5)
    ball = bpy.context.object
    shift = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), 0))
    planes = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 0.9))).normalized(), rng.uniform(0.24, 0.36)) for _ in range(11)]
    pts = []
    for v in ball.data.vertices:
        q = v.co.copy()
        for n, d in planes:
            over = q.dot(n) - d
            if over > 0: q -= n * over
        q *= 1 + 0.05 * noise.noise(q * 6 + shift)
        q = Vector((q.x * stretch.x, q.y * stretch.y, q.z * stretch.z))
        if kat:  # tabakalı kaya: yan yüzler basamaklanır
            basamak = (q.z / kat + 0.6 * noise.noise(q * 0.9 + shift)) % 1.0
            q.x, q.y = q.x * (1 - 0.13 * basamak), q.y * (1 - 0.13 * basamak)
        pts.append(turn @ q + at + UP * stretch.z * 0.12)
    tone, rnd = rng.uniform(0.84, 1.06), rng.random()
    for f in ball.data.polygons:
        a, b, c = (pts[i] for i in f.vertices)
        n = (b - a).cross(c - a)
        if n.length < 1e-12: continue
        first = len(p.co)
        for q in (a, b, c):
            g = tone * (0.90 + 0.20 * noise.noise(q * 9 + shift))
            soil = max(0, min(1, 1 - (q.z - at.z) / (0.35 * stretch.z)))
            liken = max(0, noise.noise(q * 5 / max(s, 0.3) + shift * 2) - 0.18) * 1.6 * max(0, n.normalized().z)
            renk = mix(mix(tuple(k * g for k in (0.66, 0.63, 0.56)), (0.40, 0.39, 0.33), min(0.8, liken)), (0.52, 0.43, 0.32), soil * 0.6)
            p.vertex(q, n, renk, 1 - 0.5 * soil, 0, rnd)
        p.faces.append((first, first + 1, first + 2))
    bpy.data.objects.remove(ball)


def taslar(seed, count, low, high, size):
    """Kireç taşı kırıntıları: köşeli, yarısı toprağa gömülü."""
    p = Plant(seed, 0.0)
    for at in scatter(p, count, size, low * 1.5):
        s = low + (high - low) * p.r.random() ** 3
        tas(p, at, s, p.r, bolum=3 if s > 0.12 else 2)
    return p


def kaya(seed, count, low, high, size):
    """Yamaçta toprağı delen tabakalı kireç taşı: birkaç büyük kütle ve dibine dökülmüş kırıntı."""
    p = Plant(seed, 0.0)
    kok = scatter(p, count, size, low * 0.45)
    for at in kok: tas(p, at - UP * 0.1, p.r.uniform(low, high), p.r, p.r.uniform(0.12, 0.24), 5)
    for _ in range(count * 5):
        at = p.r.choice(kok) + Vector((p.r.gauss(0, 0.55), p.r.gauss(0, 0.55), 0)) * high
        tas(p, Vector((at.x, at.y, 0)), p.r.uniform(0.08, 0.38), p.r, bolum=2)
    return p


KINDS = {
    'yumak_a': lambda: yumak(1, 0.15), 'yumak_b': lambda: yumak(2, 0.3), 'yumak_c': lambda: yumak(3, 0.6),
    'seyrek_a': lambda: seyrek(4), 'seyrek_b': lambda: seyrek(5),
    'sorguc_a': lambda: sorguc(6, 0.52), 'sorguc_b': lambda: sorguc(7, 0.68),
    'geven_a': lambda: geven(8, 0.24), 'geven_b': lambda: geven(9, 0.38),
    'yavsan_a': lambda: bush(10, 0.34, 20, 0.032, ((0.52, 0.56, 0.45), (0.44, 0.50, 0.38), (0.60, 0.62, 0.50)), (0.42, 0.36, 0.28), 42),
    'yavsan_b': lambda: bush(11, 0.46, 26, 0.034, ((0.50, 0.54, 0.42), (0.58, 0.57, 0.42), (0.62, 0.64, 0.52)), (0.42, 0.36, 0.28), 44),
    'uzerlik_a': lambda: bush(12, 0.36, 24, 0.048, ((0.30, 0.42, 0.19), (0.38, 0.49, 0.23)), (0.42, 0.45, 0.25), 38, 0.8),
    'diken_a': lambda: diken(13, 0.55, True), 'diken_b': lambda: diken(14, 0.72, True), 'diken_c': lambda: diken(15, 0.48, False),
    'gelincik_a': lambda: cicek(16, 'gelincik'), 'papatya_a': lambda: cicek(17, 'papatya'), 'mavi_a': lambda: cicek(18, 'mavi'),
    'bugday_a': lambda: bugday(20, False), 'bugday_b': lambda: bugday(21, False), 'bugday_yesil_a': lambda: bugday(22, True),
    'aniz_a': lambda: aniz(23), 'aniz_b': lambda: aniz(24),
    'pancar_a': lambda: pancar(25), 'pancar_b': lambda: pancar(26), 'misir_a': lambda: misir(27), 'misir_b': lambda: misir(28),
    'aycicegi_a': lambda: aycicegi(29), 'aycicegi_b': lambda: aycicegi(30), 'yonca_a': lambda: yonca(31),
    'aycicegi_kuru_a': lambda: aycicegi(36, True), 'aycicegi_kuru_b': lambda: aycicegi(37, True),
    'kaya_a': lambda: kaya(38, 3, 1.1, 2.4, 2.6), 'kaya_b': lambda: kaya(39, 5, 0.7, 1.7, 3.2), 'kaya_c': lambda: kaya(40, 2, 1.8, 3.2, 2.2),
    'cakil_a': lambda: taslar(32, 26, 0.02, 0.09, 1.5), 'cakil_b': lambda: taslar(33, 18, 0.03, 0.16, 1.8), 'tas_a': lambda: taslar(34, 1, 0.45, 0.46, 0.1), 'tas_b': lambda: taslar(35, 3, 0.25, 0.7, 1.6),
}


def preview(objects, path):
    scene = bpy.context.scene
    material = bpy.data.materials.new('m')
    nodes, links = material.node_tree.nodes, material.node_tree.links
    attribute = nodes.new('ShaderNodeVertexColor')
    attribute.layer_name = 'Col'
    links.new(attribute.outputs[0], nodes['Principled BSDF'].inputs['Base Color'])
    nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.85
    columns = 6
    for i, obj in enumerate(objects):
        obj.data.materials.append(material)
        obj.location = ((i % columns) * 2.0, -(i // columns) * 2.4, 0)
    rows = (len(objects) - 1) // columns + 1
    bpy.ops.mesh.primitive_plane_add(size=60)
    ground = bpy.data.materials.new('g')
    ground.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.32, 0.24, 0.16, 1)
    bpy.context.object.data.materials.append(ground)
    sun = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN'))
    sun.data.energy, sun.rotation_euler = 4, (0.8, 0.2, 0.9)
    scene.collection.objects.link(sun)
    scene.world = bpy.data.worlds.new('w')
    scene.world.color = (0.35, 0.42, 0.55)
    camera = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type, camera.data.ortho_scale = 'ORTHO', columns * 2.0 + 0.6
    tilt = math.radians(62)
    camera.rotation_euler = (tilt, 0, 0)
    center = Vector(((columns - 1), -(rows - 1) * 1.2, 0.4))
    camera.location = center + Vector((0, -math.sin(tilt), math.cos(tilt))) * 30
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = 1900, int(1900 * (rows * 2.4 * math.cos(tilt) + 1.6) / (columns * 2.0 + 0.6))
    scene.view_settings.view_transform = 'Standard'
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index('--') + 1:]
    folder, args = os.path.abspath(args[0]), args[1:]
    image = None
    if '--onizle' in args:
        i = args.index('--onizle')
        image = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    os.makedirs(folder, exist_ok=True)
    for obj in list(bpy.data.objects): bpy.data.objects.remove(obj)
    made = []
    for name in args or KINDS:
        obj = KINDS[name]().finish('SM_' + name)
        made.append(obj)
        if image: continue
        for other in bpy.context.selected_objects: other.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(filepath=os.path.join(folder, obj.name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='OFF', colors_type='SRGB',
                                 axis_forward='-Y', axis_up='Z', apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', bake_anim=False)
    print('URETILDI', len(made), {o.name[3:]: len(o.data.loop_triangles) or sum(len(f.vertices) - 2 for f in o.data.polygons) for o in made})
    if image: preview(made, image)


main()
