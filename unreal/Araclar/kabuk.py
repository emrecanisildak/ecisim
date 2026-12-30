# Hava araçlarının dış kabuğu (Blender): kesitlerden gövde, pencere kesme, yüzeye serme ve boya dokusu.
# Eksenler: x ileri, y sol, z yukarı; metre. Boya dokusu dört yandan izdüşümle açılır: her yüz en çok baktığı adaya düşer.
# Panel çizgisi, perçin ve sac dalgası yükseklik haritasına çizilir; renk ve pürüz aynı haritadan kirlenir.
from concurrent.futures import ThreadPoolExecutor
import math
import os
import struct
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import bicim
from bicim import add


# --- Kesitlerden gövde ---
def pchip(x, y, at):
    """Taşma yapmayan üçüncü derece ara değer (Fritsch-Carlson); x artan."""
    x, y, at = np.asarray(x, float), np.asarray(y, float), np.clip(np.asarray(at, float), x[0], x[-1])
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros(len(x))
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    m[0], m[-1] = d[0], d[-1]
    k = np.clip(np.searchsorted(x, at, "right") - 1, 0, len(h) - 1)
    t = (at - x[k]) / h[k]
    return (1 + 2 * t) * (1 - t) ** 2 * y[k] + t * (1 - t) ** 2 * h[k] * m[k] + t * t * (3 - 2 * t) * y[k + 1] + t * t * (t - 1) * h[k] * m[k + 1]


class Shell:
    """rows: (x, alt z, üst z, yarı genişlik, en geniş yerin z'si, üst köşelilik, alt köşelilik, yukarıda içe yatma[, y ortası]).
    Köşelilik 2 elips, 5 köşesi yuvarlak kutudur."""

    def __init__(self, rows, count=88, step=0.08):
        rows = sorted(tuple(r) + (0.0,) * (9 - len(r)) for r in rows)
        self.table, self.count = np.array(rows, float), count
        self.x = np.unique(np.round(np.r_[self.table[:, 0], np.arange(rows[0][0], rows[-1][0], step)], 4))
        self.x = self.x[np.r_[True, np.diff(self.x) > 0.2 * step]] if len(self.x) > 2 else self.x
        if self.x[-1] != self.table[-1, 0]:
            self.x = np.r_[self.x[:-1], self.table[-1, 0]]

    def at(self, x):
        return [float(pchip(self.table[:, 0], self.table[:, k], x)) for k in range(1, 9)]

    def section(self, x, inset=0.0, count=None):
        low, high, half, middle, up, down, lean, side = self.at(x)
        low, high, half = low + inset, high - inset, max(half - inset, 0.004)
        if high - low < 0.008:
            low, high = middle - 0.004, middle + 0.004
        middle = min(max(middle, low + 0.002), high - 0.002)
        t = np.linspace(-math.pi / 2, 1.5 * math.pi, 1441)
        c, s = np.cos(t), np.sin(t)
        power = np.where(s > 0, 2 / up, 2 / down)
        y = half * np.sign(c) * np.abs(c) ** power
        rise = np.abs(s) ** power
        z = middle + np.where(s > 0, (high - middle) * rise, -(middle - low) * rise)
        y = y * (1 - lean * np.clip((z - middle) / (high - middle), 0, 1) ** 1.4)
        run = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(z)))]
        n = count or self.count
        u = np.linspace(0, run[-1], n + 1)[:-1]
        return np.c_[np.interp(u, run, y) + side, np.interp(u, run, z)]

    def mesh(self, inset=0.0, x0=None, x1=None, count=None, skip=1):
        bm = bmesh.new()
        xs = [x for x in self.x if (x0 is None or x > x0 + 0.01) and (x1 is None or x < x1 - 0.01)]
        xs = ([x0] if x0 is not None else []) + xs[::skip] + ([xs[-1]] if skip > 1 and xs[-1] not in xs[::skip] else []) + ([x1] if x1 is not None else [])
        rings = [[bm.verts.new((x, y, z)) for y, z in self.section(x, inset, count)] for x in xs]
        for a, b in zip(rings, rings[1:]):
            for i in range(len(a)):
                j = (i + 1) % len(a)
                bm.faces.new((a[i], b[i], b[j], a[j]))
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
        return bm

    def solid(self, look, inset=0.0, bone="Root", mirror=False, **how):
        return add(self.mesh(inset, **how), look, bone=bone, mirror=mirror)

    def skin(self, inset=0.0):
        """Yüzeye serme için ışın ağacı."""
        bm = self.mesh(inset)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        tree = BVHTree.FromBMesh(bm)
        bm.free()
        return tree


class Loft(Shell):
    """Düz levhalı gövde. rows: (x, (y, z, köşe yarıçapı), ...); noktalar alt ortadan üst ortaya, sol yan; her satırda aynı sayıda.
    Aynı sıradaki köşeler boydan boya keskin bir kenar oluşturur."""

    def __init__(self, rows, step=0.08, sharp=False, fill=3, arc=4):
        rows = sorted(rows)
        self.keys = np.array([[p + (0.0,) * (3 - len(p)) for p in r[1:]] for r in rows], float)
        self.nodes, self.sharp, self.fill, self.arc = np.array([r[0] for r in rows], float), sharp, fill, arc
        self.x = np.unique(np.round(np.r_[self.nodes, np.arange(self.nodes[0], self.nodes[-1], step)], 4))
        near = np.abs(self.x[:, None] - self.nodes[None]).min(1)
        self.x = self.x[(near < 1e-6) | (near > 0.25 * step)]
        self.count = len(self.section(self.nodes[0]))

    def key(self, x):
        n, d = self.keys.shape[1:]
        between = (lambda y: np.interp(x, self.nodes, y)) if self.sharp else (lambda y: float(pchip(self.nodes, y, x)))
        return np.array([[between(self.keys[:, i, k]) for k in range(d)] for i in range(n)])

    def at(self, x):
        k = self.key(x)
        i = int(np.argmax(k[:, 0]))
        return [k[0, 1], k[-1, 1], k[i, 0], k[i, 1], 5.0, 5.0, 0.0, 0.0]

    def section(self, x, inset=0.0, count=None):
        k = self.key(x)
        p = np.r_[k, k[::-1] * (-1, 1, 1)]  # sol yan aşağıdan yukarı, sağ yan yukarıdan aşağı
        if k[-1, 0] < 1e-6:
            p = np.delete(p, len(k), 0)
        if k[0, 0] < 1e-6:
            p = p[:-1]
        ring, n = [], len(p)
        for i in range(n):
            a, b, c = p[i - 1, :2], p[i, :2], p[(i + 1) % n, :2]
            u, v = a - b, c - b
            lu, lv = max(np.hypot(*u), 1e-9), max(np.hypot(*v), 1e-9)
            cut = min(p[i, 2], 0.45 * lu, 0.45 * lv)
            for t in np.linspace(0, 1, self.arc + 1):
                ring.append((b + u / lu * cut) * (1 - t) ** 2 + 2 * t * (1 - t) * b + (b + v / lv * cut) * t * t)
            e, f = b + v / lv * cut, c - v / lv * min(p[(i + 1) % n, 2], 0.45 * lv)
            ring += [e + (f - e) * t for t in np.linspace(0, 1, self.fill + 2)[1:-1]]
        ring = np.array(ring)
        if inset:
            way = np.roll(ring, -1, 0) - np.roll(ring, 1, 0)
            out = np.c_[way[:, 1], -way[:, 0]] / np.maximum(np.hypot(way[:, 0], way[:, 1]), 1e-9)[:, None]
            area = np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - np.roll(ring[:, 0], -1) * ring[:, 1])
            ring = ring - out * inset * (1 if area > 0 else -1)
        return ring


def wing(sections, look, bone="Root", points=14, mirror=False, close=0.0):
    """Kanat biçimli kesitlerden yüzey. sections: (ön kenar, arka kenar, kalınlık oranı, kalınlığın yönü)."""
    s = 0.5 * (1 - np.cos(np.linspace(0, math.pi, points)))
    half = 5 * (0.2969 * np.sqrt(s) - 0.1260 * s - 0.3516 * s ** 2 + 0.2843 * s ** 3 - 0.1036 * s ** 4) + close * s
    bm, rings = bmesh.new(), []
    for lead, trail, thick, up in sections:
        lead, trail, up = Vector(lead), Vector(trail), Vector(up).normalized()
        chord = trail - lead
        ring = [lead + chord * float(a) + up * float(h) * thick * chord.length for a, h in zip(s, half)]
        ring += [lead + chord * float(a) - up * float(h) * thick * chord.length for a, h in list(zip(s, half))[-1:0:-1]]
        rings.append([bm.verts.new(p) for p in ring])
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], b[i], b[j], a[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    return add(bm, look, bone=bone, mirror=mirror)


def hoop(profile, at, look, axis=(0, 0, 1), sides=32, **how):
    """Kapalı kesit çizgisini döndürür: uçları kapaksız halka (lastik, dudak, boru ağzı)."""
    bm = bmesh.new()
    turn = Vector(axis).to_track_quat("Z", "Y").to_matrix().to_4x4()
    turn.translation = Vector(at)
    rings = [[bm.verts.new(turn @ Vector((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), h))) for i in range(sides)] for r, h in profile]
    for a, b in zip(rings, rings[1:] + rings[:1]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    return add(bm, look, **how)


def curve(points, steps=5):
    """Noktalardan geçen yumuşak çizgi (Catmull-Rom)."""
    p = [Vector(q) for q in points]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for k in range(steps):
            t = k / steps
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [p[-2]]


# --- Pencere ---
def rounded(points, r, steps=4):
    """Çokgenin köşelerini yuvarlar; r tek sayı ya da köşe başına liste."""
    out, n = [], len(points)
    for i, p in enumerate(points):
        a, p, b = Vector(points[i - 1]), Vector(p), Vector(points[(i + 1) % n])
        size = r[i] if hasattr(r, "__len__") else r
        u, v = (a - p).normalized(), (b - p).normalized()
        half = 0.5 * math.acos(max(-1, min(1, u.dot(v))))
        cut = min(size / max(math.tan(half), 1e-3), 0.48 * (a - p).length, 0.48 * (b - p).length)
        for k in range(steps + 1):  # ikinci derece eğri daireye yeterince yakındır
            t = k / steps
            q = (p + u * cut) * (1 - t) ** 2 + p * 2 * t * (1 - t) + (p + v * cut) * t * t
            out.append((q.x, q.y))
    return out


PUT = {"yan": lambda a, b, t: (a, t, b), "on": lambda a, b, t: (t, a, b), "ust": lambda a, b, t: (a, b, t)}


def prism(kind, outline, low, high):
    """Kesici: outline yan bakışta (x, z), önden (y, z), üstten (x, y)."""
    put, bm = PUT[kind], bmesh.new()
    rings = [[bm.verts.new(put(a, b, t)) for a, b in outline] for t in (low, high)]
    bm.faces.new(rings[0])
    bm.faces.new(rings[1][::-1])
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def both(kind, outline, low, high):
    """Kesicinin sol ve sağ eşi."""
    out = [prism(kind, outline, low, high)]
    if kind == "yan":
        out.append(prism(kind, outline, -high, -low))
    else:
        flip = [(-a, b) for a, b in outline] if kind == "on" else [(a, -b) for a, b in outline]
        out.append(prism(kind, flip[::-1], low, high))
    return out


def merged(meshes):
    """Ayrı duran kesicileri tek nesnede toplar: bir kesme hepsini açar."""
    bm = bmesh.new()
    for m in meshes:
        data = bpy.data.meshes.new("kesici")
        m.to_mesh(data)
        m.free()
        bm.from_mesh(data)
        bpy.data.meshes.remove(data)
    return add(bm, None)


def boolean(o, tool, how="DIFFERENCE"):
    m = o.modifiers.new("b", "BOOLEAN")
    m.operation, m.object, m.solver = how, tool, "EXACT"
    m.material_mode = "TRANSFER"  # kesilen yüz, onu kesen parçanın malzemesini alır
    baked = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear()
    o.data = baked
    return o


def pane(outer, inner, tools):
    """Pencerelere cam: iki yüzey arasındaki tabaka, tools'un içinde kalan kadar. Camın kesit yüzü pervazla aynı düzleme düşüp titreştiği için atılır."""
    glass, tools = add(outer, None), tools if isinstance(tools, bpy.types.Object) else merged(tools)
    marks = [bpy.data.materials.new(n) for n in ("cam", "kesit")]
    for o, m in ((glass, marks[0]), (tools, marks[1])):
        o.data.materials.clear()
        o.data.materials.append(m)
    boolean(glass, add(inner, None))
    boolean(glass, tools, "INTERSECT")
    side = [m is marks[1] for m in glass.data.materials]
    bm = bmesh.new()
    bm.from_mesh(glass.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if side[f.material_index]], context="FACES")
    bm.to_mesh(glass.data)
    bm.free()
    for m in marks:
        bpy.data.materials.remove(m)
    return glass


def dress(o, looks, bone="Root"):
    """Kesilmiş nesneyi parçalara ekler. looks: tek malzeme ya da (yüz -> sıra) işlevi ve malzeme listesi."""
    o.data.materials.clear()
    names, pick = ([looks], None) if isinstance(looks, str) else looks
    for n in names:
        o.data.materials.append(bpy.data.materials[n])
    for p in o.data.polygons:
        p.material_index = pick(p) if pick else 0
    bicim.parts.append((o, bone))
    return o


def drape(tree, kind, outline, side=1, lift=0.0, closed=True, step=0.05):
    """Çizgiyi dışarıdan yüzeye serer; yan bakışta side 1 sol, -1 sağdır."""
    points = list(outline) + ([outline[0]] if closed else [])
    dense = []
    for a, b in zip(points, points[1:]):
        n = max(1, int(math.dist(a, b) / step))
        dense += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    dense.append(points[-1])
    start, way = {"yan": (lambda a, b: (a, side * 6, b), (0, -side, 0)), "on": (lambda a, b: (12, side * a, b), (-1, 0, 0)), "ust": (lambda a, b: (a, side * b, 9), (0, 0, -1)), "alt": (lambda a, b: (a, side * b, -5), (0, 0, 1))}[kind]
    out = []
    for a, b in dense:
        at, normal, _, _ = tree.ray_cast(Vector(start(a, b)), Vector(way))
        if at is not None:
            if normal.dot(Vector(way)) > 0:
                normal = -normal
            out.append(at + normal * lift)
    return out


def bead(points, r, look, bone="Root", sides=6, flat=1.0):
    """Yüzeye serilmiş çizgi boyunca kabartma: pencere fitili, ray, kaynak dikişi."""
    if len(points) > 2 and (points[0] - points[-1]).length < 1e-4:
        points = points[:-1]
        loop = True
    else:
        loop = False
    bm, rings, last = bmesh.new(), [], None
    n = len(points)
    for i, p in enumerate(points):
        a, b = (points[i - 1], points[(i + 1) % n]) if loop else (points[max(i - 1, 0)], points[min(i + 1, n - 1)])
        along = (b - a).normalized()
        side = along.orthogonal().normalized() if last is None else (last - along * last.dot(along)).normalized()
        last, up = side, along.cross(side)
        rings.append([bm.verts.new(p + r * (math.cos(t) * side + math.sin(t) * up)) for t in (2 * math.pi * k / sides for k in range(sides))])
    pairs = list(zip(rings, rings[1:]))
    if loop:  # başa dönen halkada en yakın köşe birleşir
        shift = min(range(sides), key=lambda s: (rings[-1][0].co - rings[0][s].co).length)
        pairs.append((rings[-1], rings[0][shift:] + rings[0][:shift]))
    for a, b in pairs:
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    if not loop:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    return add(bm, look, bone=bone)


def patch(tree, kind, outline, look, side=1, lift=0.008, bone="Root", bevel=0.0):
    """Yüzeye oturan ince kapak: kenarları serilir, içi üçgenlenir."""
    top, base = drape(tree, kind, outline, side, lift, step=0.06)[:-1], drape(tree, kind, outline, side, -0.01, step=0.06)[:-1]
    if len(top) != len(base):
        return None
    bm = bmesh.new()
    a, b = [bm.verts.new(p) for p in top], [bm.verts.new(p) for p in base]
    middle = bm.verts.new(sum((p for p in top), Vector()) / len(top))
    hit = drape(tree, kind, [_plane(kind, middle.co, side)], side, lift, closed=False)
    if hit:
        middle.co = hit[0]
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new((a[j], a[i], middle))
    return add(bm, look, bone=bone, bevel=bevel)


def _plane(kind, p, side):
    return {"yan": (p.x, p.z), "on": (side * p.y, p.z), "ust": (p.x, side * p.y), "alt": (p.x, side * p.y)}[kind]


# --- Boya dokusu ---
def write_png(path, pixels):
    """8 bitlik gri ya da RGB görüntü; satırlar üstten başlar. Blender'ın görüntüsü bu boyda bellek taşırır."""
    h, w = pixels.shape[:2]
    kind = 0 if pixels.ndim == 2 else 2
    row = pixels.reshape(h, -1)
    pack = zlib.compressobj(3)
    with open(path, "wb") as f:
        def chunk(tag, data):
            f.write(struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data)))
        f.write(b"\x89PNG\r\n\x1a\n")
        chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, kind, 0, 0, 0))
        for i in range(0, h, 256):
            part = row[i:i + 256]
            data = pack.compress(np.c_[np.zeros((len(part), 1), np.uint8), part].tobytes())
            if data:
                chunk(b"IDAT", data)
        chunk(b"IDAT", pack.flush())
        chunk(b"IEND", b"")


def grow(a, shape, k):
    """Küçük haritayı k kat büyütür (çift doğrusal)."""
    y, x = (np.arange(shape[0]) + 0.5) / k - 0.5, (np.arange(shape[1]) + 0.5) / k - 0.5
    y0, x0 = np.clip(np.floor(y).astype(int), 0, a.shape[0] - 2), np.clip(np.floor(x).astype(int), 0, a.shape[1] - 2)
    fy, fx = np.clip(y - y0, 0, 1).astype(np.float32)[:, None], np.clip(x - x0, 0, 1).astype(np.float32)[None]
    rows = a[y0] * (1 - fy) + a[y0 + 1] * fy
    return rows[:, x0] * (1 - fx) + rows[:, x0 + 1] * fx


def blur(a, r):
    """Kare ortalama: büyütülen haritanın basamaklarını siler."""
    for axis in (0, 1):
        n = 2 * r + 1
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, "edge"), axis, dtype=np.float64)
        a = ((c[n:] - c[:-n]) if axis == 0 else (c[:, n:] - c[:, :-n])).astype(np.float32) / n
    return a


TURN = np.array(((0.36, 0.48, -0.80), (-0.80, 0.60, 0.0), (0.48, 0.64, 0.60)), np.float32)


def noise3(p, size, seed, turn=True):
    """Üç boyutlu değer gürültüsü, -1..1; adaların birleştiği yerde desen kopmaz.
    turn: ızgara eksenlere eğik durur ve ince bir kat eklenir, yoksa düz yüzeyde kareler seçilir."""
    if turn:
        return 0.68 * noise3(p @ TURN, size, seed, False) + 0.42 * noise3(p @ TURN.T, 0.43 * size, seed + 50, False)
    table = np.random.default_rng(seed).random((32, 32, 32), np.float32)
    q = p / size + 100.5
    i = np.floor(q).astype(int)
    f = (q - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * table[(i[..., 0] + dx) & 31, (i[..., 1] + dy) & 31, (i[..., 2] + dz) & 31]
    return 2 * out - 1


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c < 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


SRGB = np.round(255 * srgb(np.arange(8192) / 8191)).astype(np.uint8)


class Island:
    """Dokunun bir bölümü. axes: yatay ve düşey eksen (0 x, 1 y, 2 z); view: nereden bakıldığı; flip: yatay eksen soldan sağa azalır."""
    START = {"sol": (1, 8), "sag": (1, -8), "on": (0, 12), "ust": (2, 9), "alt": (2, -5)}

    def __init__(self, name, view, axes, a, b, at, flip=False):
        self.name, self.view, self.axes, self.a, self.b, self.at, self.flip = name, view, axes, a, b, at, flip

    def size(self, scale):
        return int(round((self.b[1] - self.b[0]) * scale)), int(round((self.a[1] - self.a[0]) * scale))

    def uv(self, p, scale, whole, tall):
        a, b = p[self.axes[0]], p[self.axes[1]]
        u = (self.a[1] - a if self.flip else a - self.a[0]) * scale + self.at[0]
        v = (self.b[1] - b) * scale + self.at[1]
        return u / whole, 1 - v / tall


class Canvas:
    """Bir adanın yükseklik (mm), renk çarpanı ve pürüz haritaları."""

    def __init__(self, island, scale):
        self.i, self.s = island, scale
        self.shape = island.size(scale)
        self.h = np.zeros(self.shape, np.float32)
        self.dirt = np.zeros(self.shape, np.float32)   # çizgilerde biriken kir
        self.ink = []                                  # (maske bölgesi, renk, güç)

    def px(self, a, b):
        i = self.i
        return ((i.a[1] - a if i.flip else a - i.a[0]) * self.s, (i.b[1] - b) * self.s)

    def window(self, points, pad):
        x, y = zip(*(self.px(*p) for p in points))
        x0, x1 = max(int(min(x) - pad), 0), min(int(max(x) + pad) + 1, self.shape[1])
        y0, y1 = max(int(min(y) - pad), 0), min(int(max(y) + pad) + 1, self.shape[0])
        return (slice(y0, y1), slice(x0, x1)) if x1 > x0 and y1 > y0 else None

    def distance(self, points, where, closed):
        """Kırık çizgiye piksel uzaklığı."""
        yy, xx = np.mgrid[where[0], where[1]].astype(np.float32) + 0.5
        best = np.full(yy.shape, 1e9, np.float32)
        p = [self.px(*q) for q in points]
        for a, b in zip(p, p[1:] + ([p[0]] if closed else [])):
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = np.clip(((xx - a[0]) * dx + (yy - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            best = np.minimum(best, np.hypot(xx - a[0] - t * dx, yy - a[1] - t * dy))
        return best

    def inside(self, points, where):
        yy, xx = np.mgrid[where[0], where[1]].astype(np.float32) + 0.5
        p, hit = [self.px(*q) for q in points], np.zeros(yy.shape, bool)
        for a, b in zip(p, p[1:] + p[:1]):
            if a[1] != b[1]:
                hit ^= ((a[1] > yy) != (b[1] > yy)) & (xx < (b[0] - a[0]) * (yy - a[1]) / (b[1] - a[1]) + a[0])
        return hit

    def groove(self, points, width=0.004, depth=1.6, closed=False, dirt=0.8):
        """Panel aralığı: width metre, depth milimetre."""
        pad = max(6, 0.03 * self.s)
        for a, b in zip(points, points[1:] + ([points[0]] if closed else [])):  # parça parça: pencere küçük kalır
            where = self.window([a, b], pad)
            if where is None:
                continue
            d = self.distance([a, b], where, False) / self.s
            self.h[where] = np.minimum(self.h[where], -depth * np.clip(1.5 - d / (0.5 * width), 0, 1))
            self.dirt[where] = np.maximum(self.dirt[where], dirt * np.exp(-(d / (0.95 * width)) ** 2) + 0.16 * dirt * np.exp(-d / 0.016))

    def plate(self, points, height=0.8, closed=True):
        """Kenarı belli, yüzeyden biraz yüksek sac: takviye, kapak."""
        where = self.window(points, 6)
        if where is None:
            return
        d = self.distance(points, where, closed) / self.s
        sign = np.where(self.inside(points, where), 1, -1)
        self.h[where] += height * smooth(-0.002, 0.002, sign * d)
        self.dirt[where] = np.maximum(self.dirt[where], 0.45 * np.exp(-(d / 0.005) ** 2))

    def rivets(self, points, pitch=0.028, size=0.0045, height=0.55, closed=False, off=0.0):
        """Çizgi boyunca perçin; off çizgiden yana kayma."""
        xs, ys = [], []
        for a, b in zip(points, points[1:] + ([points[0]] if closed else [])):
            run = math.dist(a, b)
            n = max(1, int(run / pitch))
            if run < 1e-6:
                continue
            nx, ny = -(b[1] - a[1]) / run * off, (b[0] - a[0]) / run * off
            for k in range(n):
                t = (k + 0.5) / n
                x, y = self.px(a[0] + (b[0] - a[0]) * t + nx, a[1] + (b[1] - a[1]) * t + ny)
                xs.append(x)
                ys.append(y)
        if not xs:
            return
        xs, ys, r = np.array(xs), np.array(ys), max(size * self.s, 1.1)
        k = int(math.ceil(r)) + 1
        ix, iy = np.floor(xs).astype(int), np.floor(ys).astype(int)
        keep = (ix > k) & (iy > k) & (ix < self.shape[1] - k - 1) & (iy < self.shape[0] - k - 1)
        xs, ys, ix, iy = xs[keep], ys[keep], ix[keep], iy[keep]
        for dy in range(-k, k + 1):
            for dx in range(-k, k + 1):
                d = np.hypot(ix + dx + 0.5 - xs, iy + dy + 0.5 - ys) / r
                np.maximum.at(self.h, (iy + dy, ix + dx), (height * np.clip(1.25 - d, 0, 1)).astype(np.float32))
                np.maximum.at(self.dirt, (iy + dy, ix + dx), (0.5 * np.clip(1 - np.abs(d - 1.25) / 0.6, 0, 1)).astype(np.float32))

    def paint(self, mask, where, color, strength=1.0):
        """Baskı: yazı, işaret, kaydırmaz yüzey. color doğrusal renk."""
        self.ink.append((where, (np.clip(mask, 0, 1) * strength).astype(np.float32), color))

    def fill(self, points, color, strength=1.0, soft=0.002):
        where = self.window(points, 6)
        if where is not None:
            d = self.distance(points, where, True) / self.s
            self.paint(smooth(-soft, soft, np.where(self.inside(points, where), d, -d)), where, color, strength)

    FACE = "C:/Windows/Fonts/bahnschrift.ttf"

    def text(self, words, a, b, size, color, strength=1.0, spacing=1.0, flip=False):
        """Yazı: a yatayda ortası, b taban çizgisi, size harf boyu (m)."""
        triangles = letters(words, size, spacing)
        if not len(triangles):
            return
        s = self.s
        x, y = self.px(a, b)
        p = triangles * s
        p[..., 1] *= -1
        p += (x, y)
        low, high = np.floor(p.min((0, 1))).astype(int) - 1, np.ceil(p.max((0, 1))).astype(int) + 2
        low, high = np.maximum(low, 0), np.minimum(high, (self.shape[1], self.shape[0]))
        if (high <= low).any():
            return
        k = 3  # kenar yumuşatma
        mask = np.zeros(((high[1] - low[1]) * k, (high[0] - low[0]) * k), bool)
        q = (p - low) * k
        for t in q:
            x0, y0 = np.maximum(np.floor(t.min(0)).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, (mask.shape[1], mask.shape[0]))
            if x1 <= x0 or y1 <= y0:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
            e = [(t[(i + 1) % 3, 0] - t[i, 0]) * (yy - t[i, 1]) - (t[(i + 1) % 3, 1] - t[i, 1]) * (xx - t[i, 0]) for i in range(3)]
            mask[y0:y1, x0:x1] |= (np.minimum.reduce(e) >= 0) | (np.maximum.reduce(e) <= 0)
        mask = mask.reshape(mask.shape[0] // k, k, -1, k).mean((1, 3), dtype=np.float32)
        self.paint(mask, (slice(low[1], high[1]), slice(low[0], high[0])), color, strength)


def letters(words, size, spacing=1.0):
    """Yazının üçgenleri (n, 3, 2), yatayda ortalı."""
    curve = bpy.data.curves.new("yazi", "FONT")
    curve.body, curve.size, curve.align_x, curve.space_character = words, size / 0.72, "CENTER", spacing
    curve.resolution_u = 3
    if os.path.isfile(Canvas.FACE):
        curve.font = bpy.data.fonts.load(Canvas.FACE, check_existing=True)
    o = bpy.data.objects.new("yazi", curve)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mesh.calc_loop_triangles()
    co = np.array([v.co[:2] for v in mesh.vertices]).reshape(-1, 2)
    out = np.array([co[list(t.vertices)] for t in mesh.loop_triangles]) if len(mesh.loop_triangles) else np.zeros((0, 3, 2))
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(mesh)
    bpy.data.curves.remove(curve)
    return out


class Atlas:
    """Boyanın adaları ve dokuları. view: (ışının başlangıcı, yönü) adanın baktığı yeri bulur."""
    COARSE = 8

    def __init__(self, whole, scale, islands, tall=None):
        self.whole, self.tall, self.scale, self.islands = whole, tall or whole, scale, {i.name: i for i in islands}

    def choose(self, tag, n):
        """Yüzün adası: önden görünen burun ayrı, ötekiler en çok baktığı yan."""
        if tag == "dik":  # yandaki dik levhalar
            return "dik_sol" if n.y > 0 else "dik_sag"
        if tag:
            return tag + ("_ust" if n.z >= 0 else "_alt")
        if n.x > 0.80 and "on" in self.islands:
            return "on"
        if abs(n.y) >= abs(n.z):
            return "sol" if n.y > 0 else "sag"
        return "ust" if n.z > 0 else "alt"

    def unwrap(self, o, slot, tags):
        """slot malzemesinin yüzlerine doku yeri yazar. tags: yüz özniteliği "ada" değerleri (0 gövde)."""
        me = o.data
        layer = me.uv_layers.active.data
        mark = me.attributes.get("ada")
        for p in me.polygons:
            if p.material_index != slot:
                continue
            island = self.islands[self.choose(tags[mark.data[p.index].value] if mark else None, p.normal)]
            for i, v in zip(p.loop_indices, p.vertices):
                layer[i].uv = island.uv(me.vertices[v].co, self.scale, self.whole, self.tall)

    def look(self, island, tree):
        """Adanın kaba ızgarasında yüzeyin yeri ve normali."""
        h, w = island.size(self.scale)
        k = self.COARSE
        rows, cols = -(-h // k), -(-w // k)
        a = (np.arange(cols) + 0.5) * k / self.scale
        a = island.a[1] - a if island.flip else island.a[0] + a
        b = island.b[1] - (np.arange(rows) + 0.5) * k / self.scale
        deep, far = island.START[island.view]
        place, normal = np.zeros((rows, cols, 3), np.float32), np.zeros((rows, cols, 3), np.float32)
        place[..., island.axes[0]], place[..., island.axes[1]] = a[None], b[:, None]
        way = [0.0, 0.0, 0.0]
        way[deep] = -1.0 if far > 0 else 1.0
        normal[..., deep] = -way[deep]
        way, start, hit = Vector(way), [0.0, 0.0, 0.0], np.zeros((rows, cols), bool)
        start[deep] = far
        for i in range(rows):
            for j in range(cols):
                start[island.axes[0]], start[island.axes[1]] = a[j], b[i]
                at, n, _, _ = tree.ray_cast(start, way)
                if at is not None:
                    place[i, j], normal[i, j], hit[i, j] = at, n if n.dot(way) < 0 else -n, True
        for _ in range(8):  # kenarda boşa düşen hücre komşusunun yüzeyini alır, yoksa ön kenarlar kesik kesik boyanır
            for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
                near = np.roll(hit, step, axis)
                near[(0 if step > 0 else -1) if axis == 0 else slice(None), (0 if step > 0 else -1) if axis == 1 else slice(None)] = False
                near &= ~hit
                place[near], normal[near] = np.roll(place, step, axis)[near], np.roll(normal, step, axis)[near]
                hit |= near
        if "_" in island.name:  # kanat ve kuyruk: yuvarlak ön kenarın değişen eğimi kaba ızgarada basamak yapar
            normal[:] = (0, 0, 0)
            normal[..., deep] = -way[deep]
        return place, normal

    def finish(self, canvas, tree, spec, seed=1):
        """Boyayı yaşlandırır: güneşte solma, panel tonları, toz, is, akıntı, sıyrık. Renk (8 bit), pürüz ve yükseklik döndürür.
        spec: color, faded, plumes [(baş, son, r0, r1, güç)], wear [(merkez, r, güç)], tints [(noktalar, çarpan)], waves (mm),
        camo [(renk, solmuş renk, yer -> 0..1)], stripes [(renk, (x, y, z) -> sınırdan içeri metre)] keskin kenarlı renk alanı, age (kir, toz ve sıyrık payı; 1 askerî), rough (temiz boyanın pürüzü)."""
        i, shape, k = canvas.i, canvas.shape, self.COARSE
        P, N = self.look(i, tree)
        big = lambda m: grow(m.astype(np.float32), shape, k)
        rng = np.random.default_rng(seed + sum(map(ord, i.name)))
        tone = 1 + 0.12 * noise3(P, 1.7, 1) + 0.10 * noise3(P, 0.55, 2) + 0.07 * noise3(P, 0.17, 3)
        fade = np.clip(0.75 * smooth(0.1, 0.95, N[..., 2]) + 0.16 * noise3(P, 0.9, 4) + 0.10, 0, 1)
        dust = np.clip(0.30 * smooth(1.15, 0.45, P[..., 2]) * (0.7 + 0.5 * noise3(P, 0.35, 5)) + 0.07 * smooth(0.6, 1.0, N[..., 2]) * (0.6 + 0.6 * noise3(P, 0.6, 6)), 0, 1)
        soot = np.zeros(P.shape[:2], np.float32)
        for a, b, r0, r1, power in spec.get("plumes", ()):
            a, b = np.array(a, float), np.array(b, float)
            run = b - a
            t = ((P - a) @ run) / (run @ run)
            d = np.linalg.norm(P - a - np.clip(t, 0, 1)[..., None] * run, axis=-1)
            r = r0 + (r1 - r0) * np.clip(t, 0, 1)
            soot = np.maximum(soot, power * np.exp(-(d / r) ** 2) * smooth(-0.08, 0.05, t) * (1 - np.clip(t, 0, 1)) ** 0.6)
        age = spec.get("age", 1.0)
        tone, dust = 1 + (tone - 1) * (0.25 + 0.75 * age), dust * age
        soot = np.clip(1.35 * soot * (0.8 + 0.45 * noise3(P * (0.35, 1, 1), 0.16, 7)), 0, 0.93)
        wear = 0.12 + 0.12 * smooth(0.5, 0.95, np.abs(N[..., 0]))
        for at, r, power in spec.get("wear", ()):
            wear = np.maximum(wear, power * np.exp(-(np.linalg.norm(P - np.array(at), axis=-1) / r) ** 2))
        wear = wear * age
        upright = smooth(0.35, 0.75, np.abs(N[..., 1]))
        # Akıntı: yukarıdan aşağı uzayan ince lekeler, perçin ve kapak çizgilerinin altında
        cell = np.stack([P[..., 0] / 0.030, P[..., 2] / 0.55, np.full(P.shape[:2], 3.0)], -1)
        run = upright * smooth(0.25, 0.85, noise3(cell, 1.0, 8, False)) * smooth(-0.2, 0.6, noise3(P, 0.8, 9)) * age
        waves = spec.get("waves", 0.8)
        dent = waves * upright * (0.7 * noise3(P, 0.42, 10) + 0.45 * noise3(P, 0.2, 11))
        base, faded = np.array(spec["color"], np.float32), np.array(spec["faded"], np.float32)
        color = base * (1 - fade[..., None]) + faded * fade[..., None]
        for base, faded, mask in spec.get("camo", ()):
            m = np.clip(mask(P), 0, 1)[..., None].astype(np.float32)
            color = color * (1 - m) + (np.array(base, np.float32) * (1 - fade[..., None]) + np.array(faded, np.float32) * fade[..., None]) * m
        def aged(color):
            color = color * tone[..., None]
            grey = color.mean(-1, keepdims=True)
            color = color * (1 - 0.42 * run[..., None]) + grey * 0.02 * run[..., None]
            return color * (1 - dust[..., None]) + np.array((0.150, 0.128, 0.092), np.float32) * dust[..., None]
        color = aged(color)
        rough = np.clip(spec.get("rough", 0.60) + 0.10 * fade + 0.22 * dust - 0.13 * run + 0.05 * age * noise3(P, 0.25, 12), 0.16, 0.95)
        color, rough = np.stack([big(color[..., c]) for c in range(3)], -1), big(rough)
        if spec.get("stripes"):
            at = [None] * 3
            a = (np.arange(shape[1], dtype=np.float32) + 0.5) / self.scale
            at[i.axes[0]] = np.broadcast_to(i.a[1] - a if i.flip else i.a[0] + a, shape)
            at[i.axes[1]] = np.broadcast_to((i.b[1] - (np.arange(shape[0], dtype=np.float32) + 0.5) / self.scale)[:, None], shape)
            deep = i.START[i.view][0]
            at[deep] = big(P[..., deep])
            for ink, inside in spec["stripes"]:
                cover = np.clip(inside(*at) * self.scale + 0.5, 0, 1).astype(np.float32)
                if cover.any():
                    layer = aged(np.broadcast_to(np.array(ink, np.float32), P.shape))
                    for c in range(3):
                        color[..., c] += (big(layer[..., c]) - color[..., c]) * cover
        for points, factor in spec.get("tints", ()):
            where = canvas.window(points, 2)
            if where is not None:
                color[where] *= np.where(canvas.inside(points, where), factor, 1)[..., None].astype(np.float32)
        # İşaretler boyanın üstünde, kirin altındadır
        for where, mask, ink in canvas.ink:
            color[where] = color[where] * (1 - mask[..., None]) + np.array(ink, np.float32) * mask[..., None]
        grain = rng.random((shape[0] // 2 + 2, shape[1] // 2 + 2), np.float32)
        fine = grow(grain, shape, 2) - 0.5
        del grain
        speck = grow(rng.random((shape[0] // 5 + 2, shape[1] // 5 + 2), np.float32), shape, 5)
        soot, wear = big(soot), big(wear)
        dirt = np.clip(canvas.dirt * (0.55 + 0.6 * speck) * (0.35 + 0.65 * age), 0, 1)
        color *= (1 - 0.62 * dirt)[..., None] * (1 + 0.10 * age * fine)[..., None]
        chip = smooth(0.80, 0.90, speck) * np.clip(wear * (0.35 + 1.6 * canvas.dirt), 0, 1) * smooth(0.25, 0.6, wear + 0.4 * canvas.dirt)
        color = color * (1 - chip[..., None]) + np.array((0.17, 0.165, 0.135), np.float32) * chip[..., None]
        color = color * (1 - soot[..., None]) + np.array((0.012, 0.0115, 0.011), np.float32) * soot[..., None]
        rough = np.clip(rough + 0.06 * age * fine + 0.10 * dirt + 0.22 * soot - 0.20 * chip, 0.16, 0.97)
        high = canvas.h + blur(big(dent), k) + 0.05 * fine - 0.12 * chip
        return SRGB[(np.clip(color, 0, 1) * 8191).astype(np.uint16)], rough, high

    def save(self, folder, name, parts):
        """parts: ada adı -> (renk, pürüz, yükseklik). Üç doku yazar, yollarını döndürür."""
        os.makedirs(folder, exist_ok=True)
        color, rough = np.full((self.tall, self.whole, 3), 60, np.uint8), np.full((self.tall // 2, self.whole // 2), 150, np.uint8)
        normal = np.empty((self.tall, self.whole, 3), np.uint8)
        normal[:] = (128, 128, 255)
        for key, (c, r, h) in parts.items():
            x, y = self.islands[key].at
            rows, cols = h.shape
            where = slice(y, y + rows), slice(x, x + cols)
            color[where] = c
            half = r[:rows // 2 * 2, :cols // 2 * 2].reshape(rows // 2, 2, cols // 2, 2).mean((1, 3))
            rough[y // 2:y // 2 + rows // 2, x // 2:x // 2 + cols // 2] = np.clip(half * 255, 0, 255).astype(np.uint8)
            slope = 0.0016 * self.scale  # milimetre -> piksel eğimi; perçin birkaç metreden seçilsin diye 1,6 kat abartılı
            gy, gx = np.gradient(h)
            nx, ny = -gx * slope, gy * slope
            size = 1 / np.sqrt(nx * nx + ny * ny + 1)
            for k, v in enumerate((nx * size, ny * size, size)):
                normal[where[0], where[1], k] = np.clip(np.round(127.5 + 127.5 * v), 0, 255).astype(np.uint8)
        paths = {}
        with ThreadPoolExecutor(3) as pool:
            for tag, image in (("C", color), ("R", rough), ("N", normal)):
                paths[tag] = os.path.join(folder, f"T_{name}_{tag}.png")
                pool.submit(write_png, paths[tag], image)
        return paths


def textured(name, paths, metal=0.0):
    """Üç dokulu boya malzemesi; malzeme_oku.py bu düğümleri okur."""
    m = bicim.material(name, (0.06, 0.06, 0.04), 0.6, metal)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    for tag, socket in (("C", "Base Color"), ("R", "Roughness"), ("N", None)):
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(paths[tag])
        if tag != "C":
            image.image.colorspace_settings.name = "Non-Color"
        if socket:
            links.new(image.outputs["Color"], shader.inputs[socket])
        else:
            bump = nodes.new("ShaderNodeNormalMap")
            links.new(image.outputs["Color"], bump.inputs["Color"])
            links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return m
