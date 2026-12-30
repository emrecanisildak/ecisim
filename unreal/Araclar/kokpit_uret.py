"""AssetStore'daki uçakların ön panelini söküp yerine geniş ekranlı kokpit kurar.

blender -b --factory-startup --python Araclar/kokpit_uret.py -- <Saved/Uretilen> <AssetStore> [ad ...]

Uçağın FBX'i kopyalanır, eski panelin parçaları köşe listesinde tek noktaya toplanır (Unreal alırken atar); iskelet ve klipler aynı kalır.
Yeni panel ayrı bir sabit modeldir (SM_Kokpit_*); ekranları Data/visuals.json "displays" ile oyunda çizilir.
Yerleşim genel bir düzendir: gerçek uçağın yayımlanmış bir ölçüsü değil, görsel tahmindir.
"""
import hashlib
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(bpy.utils.system_resource("SCRIPTS"), "addons_core"))
import bicim  # noqa: E402
from bicim import add, box, lathe, material, pipe, rod  # noqa: E402
from depo_duzelt import copy_element  # noqa: E402

# panel: ekranın ortasının x'i ve z'si; scale: aynı takımın dar kanopiye sığması için bu noktanın çevresinde küçültülmesi
# (screen, sill ve nose küçültülmeden önceki ölçülerdir). Göze göre yeri gorsel_uret.py ve visuals.json aynı ölçekle kurar.
# front: kanopi camının ön kenarı (x ve sol yarının y, z noktaları); burnun içi görünmesin diye koyu levhayla kapanır
# droop: siperliğin cama doğru ek alçalması; back: panelin arkasındaki levhanın yarı eni ve panelin ortasına göre üst kenarı; mirror: aynanın yeri
# remove: içine bütünüyle giren parçaların söküldüğü kutular (en küçük, en büyük köşe; m, modelin Blender ekseni)
MODELS = {
    "KAAN_01": {
        "source": "Uretilen/Govde/KAAN_01/FBX/SK_KAAN_01.fbx",
        "remove": [((5.94, -0.47, 2.59), (6.33, 0.47, 3.60)), ((5.60, -0.05, 2.60), (5.74, 0.05, 3.22))],
        "panel": (5.86, 3.20), "tilt": 14, "screen": (0.56, 0.235), "sill": (0.655, 3.044), "nose": 6.62, "scale": 0.8,
        "droop": 0.42, "back": (0.56, -0.18), "mirror": (5.685, 0.475, 3.293),
    },
    "F35_01": {
        "source": "Uretilen/Govde/F35_01/FBX/SK_F35_01.fbx",
        "remove": [((3.66, -0.45, 1.98), (4.09, 0.45, 2.89))],
        "panel": (3.605, 2.476), "tilt": 14, "screen": (0.56, 0.235), "sill": (0.65, 2.396), "nose": 4.385, "scale": 0.744,
    },
}


# --- Eski panel ---
def strip(source, target, boxes):
    from io_scene_fbx import encode_bin, parse_fbx
    root, version = parse_fbx.parse(source)
    gone = 0
    for objects in (e for e in root.elems if e.id == b"Objects"):
        for geometry in (e for e in objects.elems if e.id == b"Geometry"):
            data = {e.id: e for e in geometry.elems}
            if b"Vertices" not in data or b"PolygonVertexIndex" not in data:
                continue
            flat = data[b"Vertices"].props[0]
            count = len(flat) // 3
            parent = list(range(count))

            def find(i):
                while parent[i] != i:
                    parent[i] = parent[parent[i]]
                    i = parent[i]
                return i

            first = None
            for i in data[b"PolygonVertexIndex"].props[0]:
                v = i if i >= 0 else ~i
                first = v if first is None else first
                parent[find(v)] = find(first)
                if i < 0:
                    first = None
            groups = {}
            for i in range(count):
                groups.setdefault(find(i), []).append(i)
            for group in groups.values():
                low = [min(flat[3 * i + k] for i in group) / 100 for k in range(3)]
                high = [max(flat[3 * i + k] for i in group) / 100 for k in range(3)]
                if any(all(a[k] <= low[k] and high[k] <= b[k] for k in range(3)) for a, b in boxes):
                    for i in group:
                        for k in range(3):
                            flat[3 * i + k] = flat[3 * group[0] + k]
                    gone += 1
    os.makedirs(os.path.dirname(target), exist_ok=True)
    encode_bin.write(target, copy_element(root), version)
    return gone


# --- Yeni panel ---
def rounded(width, height, r, steps=6):
    out = []
    for cx, cy, start in ((width / 2 - r, height / 2 - r, 0), (-width / 2 + r, height / 2 - r, 90), (-width / 2 + r, -height / 2 + r, 180), (width / 2 - r, -height / 2 + r, 270)):
        out += [(cx + r * math.cos(math.radians(start + 90 * i / steps)), cy + r * math.sin(math.radians(start + 90 * i / steps))) for i in range(steps + 1)]
    return out


def ring(outer, inner, low, high, look, **how):
    """İki kapalı çizginin arasındaki çerçeve; çizgiler (y, z), kalınlık x boyuncadır."""
    bm = bmesh.new()
    loops = [[bm.verts.new((x, a, b)) for a, b in line] for x, line in ((low, outer), (low, inner), (high, inner), (high, outer))]
    n = len(outer)
    for a, b in zip(loops, loops[1:] + loops[:1]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    return add(bm, look, **how)


def plate(width, height, r, at, low, high, look, **how):
    return bicim.sheet([(at[0] + a, at[1] + b) for a, b in rounded(width, height, r)], low, high, "x", look, **how)


def label(text, y, z, size, move, x=-0.0045):
    """Panele basılı yazı; pilotun gördüğü yönde okunur."""
    curve = bpy.data.curves.new("yazi", "FONT")
    curve.body, curve.size, curve.align_x, curve.align_y, curve.resolution_u = text, size, "CENTER", "CENTER", 2
    o = bpy.data.objects.new("yazi", curve)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    mesh = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bpy.data.objects.remove(o)
    # Yazının sağı pilotun sağına (-y), yukarısı yukarıya gelir.
    bm.transform(move @ Matrix.Translation((x, y, z)) @ Matrix(((0, 0, -1, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    copy = bpy.data.meshes.new("yazi")
    bm.to_mesh(copy)
    bm.free()
    made = bpy.data.objects.new("yazi", copy)
    bpy.context.scene.collection.objects.link(made)
    copy.materials.append(bpy.data.materials["M_Yazi"])
    bicim.parts.append((made, "Root"))


def screw(y, z, move, r=0.0032):
    lathe([(r, 0), (r, -0.0016), (r * 0.7, -0.0022), (0, -0.0022)], (0, y, z), "M_Vida", axis=(1, 0, 0), sides=12, move=move)


def knob(y, z, r, move, ribs=16):
    lathe([(r * 1.35, 0), (r * 1.35, -0.003), (0, -0.003)], (-0.004, y, z), "M_Tus", axis=(1, 0, 0), sides=24, move=move)
    lathe([(r, -0.002), (r, -0.013), (r * 0.86, -0.016), (0, -0.016)], (-0.004, y, z), "M_Tus", axis=(1, 0, 0), sides=ribs, move=move)
    box(-0.0212, -0.0198, y - 0.0007, y + 0.0007, z, z + r * 0.85, "M_Yazi", move=move)


def toggle(y, z, move, up=True, guard=False):
    lathe([(0.0055, 0), (0.0055, -0.004), (0.0035, -0.005), (0, -0.005)], (-0.004, y, z), "M_Vida", axis=(1, 0, 0), sides=6, move=move)
    lift = 0.009 if up else -0.009
    if guard:  # kırmızı kapak
        bicim.sheet([(-0.004, z - 0.013), (-0.010, z - 0.016), (-0.026, z + 0.004), (-0.022, z + 0.016), (-0.004, z + 0.018)], y - 0.0085, y + 0.0085, "y", "M_KirmiziKapak", bevel=0.0015, move=move)
    else:
        rod((-0.008, y, z), (-0.024, y, z + lift), 0.0016, "M_Vida", end=0.0026, sides=10, move=move)


def button(y, z, w, h, look, move, words=None, depth=0.009):
    ring([(y + a, z + b) for a, b in rounded(w + 0.006, h + 0.006, 0.003, 3)], [(y + a, z + b) for a, b in rounded(w + 0.001, h + 0.001, 0.0015, 3)], -0.004, -0.0075, "M_Tus", move=move)
    plate(w, h, 0.0015, (y, z), -0.004, -0.004 - depth, look, bevel=0.0008, move=move)
    if words:
        for i, line in enumerate(words.split("|")):
            label(line, y, z + (len(words.split("|")) - 1) * 0.0034 - i * 0.0068, 0.0062, move, x=-0.0045 - depth)


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def sweep(points, radii, look, sides=16, **how):
    """Kalınlığı değişen boru."""
    bm = bmesh.new()
    rings, last = [], None
    for i, p in enumerate(points):
        along = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        side = along.orthogonal().normalized() if last is None else (last - along * last.dot(along)).normalized()
        last, up = side, along.cross(side)
        rings.append([bm.verts.new(p + radii[i] * (math.cos(t) * side + math.sin(t) * up)) for t in (2 * math.pi * k / sides for k in range(sides))])
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return add(bm, look, **how)


def cockpit(spec):
    material("M_Siperlik", (0.0060, 0.0060, 0.0065), 0.95, grain=(420, 0.0009), shine=0.15)
    material("M_PanelBoya", (0.0095, 0.0100, 0.0108), 0.68, grain=(1400, 0.00012), shine=0.25)
    material("M_Cerceve", (0.0045, 0.0045, 0.0050), 0.46, shine=0.35)
    material("M_Tus", (0.0075, 0.0075, 0.0080), 0.5, shine=0.35)
    material("M_Vida", (0.16, 0.16, 0.17), 0.42, 1.0)
    material("M_Yazi", (0.30, 0.31, 0.30), 0.8, shine=0.2)
    material("M_IkazSari", (0.22, 0.075, 0.006), 0.35)
    material("M_IkazKirmizi", (0.16, 0.010, 0.006), 0.35)
    material("M_KirmiziKapak", (0.24, 0.010, 0.007), 0.4)
    material("M_Izgara", (0.002, 0.002, 0.002), 0.9, shine=0.1)

    px, pz = spec["panel"]
    move = Matrix.Translation((px, 0, pz)) @ Matrix.Rotation(math.radians(spec["tilt"]), 4, "Y")
    wide, high = spec["screen"]

    # Siperlik: ortası çukur iki kambur; yanlarda aşağı ve pilota doğru iner. Ön ucu camın dibine uzanır.
    half = 0.545

    def top(y):
        a = abs(y)
        return pz + 0.192 + 0.030 * smooth(0.015, 0.13, a) - 0.155 * smooth(0.32, half, a) ** 1.3 - 0.02 * smooth(0.45, half, a)

    def lip(y):
        return px - 0.115 - 0.02 * smooth(0.1, 0.3, abs(y)) - 0.10 * smooth(0.36, half, abs(y))

    bm = bmesh.new()
    rows, n = [], 64
    #             ileri pay, aşağı kayma: dudağın altından üstüne, oradan cama
    shape = [(0.055, -0.040), (0.018, -0.040), (0.004, -0.034), (-0.004, -0.020), (-0.002, -0.008), (0.010, 0.0), (0.05, 0.003), (0.16, 0.0), (0.32, -0.012), (0.50, -0.045), (0.72, -0.12)]
    shape = [(dx, dz - spec.get("droop", 0) * max(dx, 0) ** 2) for dx, dz in shape]
    for i in range(n + 1):
        y = -half + 2 * half * i / n
        rows.append([bm.verts.new((min(lip(y) + dx, spec["nose"]), y * (1 - 0.18 * smooth(0.2, 0.72, dx)), top(y) + dz)) for dx, dz in shape])
    for a, b in zip(rows, rows[1:]):
        for k in range(len(shape) - 1):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    add(bm, "M_Siperlik")
    # Dudaktaki dikiş
    pipe([(lip(y) - 0.001, y, top(y) - 0.026) for y in (-half + 2 * half * i / 48 for i in range(49))], 0.0016, "M_Tus", sides=6)

    # Yan kollar: siperliğin ucundan kanopi eşiğine
    sill_y, sill_z = spec["sill"]
    arm = [Vector((lip(0.47) + 0.02, 0.47, top(0.47) - 0.022)), Vector((lip(half) + 0.012, half - 0.006, top(half) - 0.026)), Vector((px - 0.27, half + 0.012, pz - 0.05)), Vector((px - 0.36, sill_y - 0.02, sill_z + 0.02)), Vector((px - 0.52, sill_y + 0.01, sill_z - 0.02)), Vector((px - 0.95, sill_y + 0.02, sill_z - 0.04))]
    path = []
    for i in range(len(arm) - 1):
        p0, p1, p2, p3 = arm[max(i - 1, 0)], arm[i], arm[i + 1], arm[min(i + 2, len(arm) - 1)]
        for k in range(8):
            t = k / 8
            path.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    path.append(arm[-1])
    sweep(path, [0.016 + 0.021 * smooth(0, 14, i) for i in range(len(path))], "M_Siperlik", mirror=True)
    # Panelin arkası: öndeki boşluktan gövdenin içi görünmesin
    back, crest = spec.get("back", (0.62, 0.06))
    box(px + 0.26, px + 0.27, -back, back, pz - 0.662, pz + crest, "M_Izgara")
    # Kolun altındaki yan duvar, konsola kadar
    base = pz - 0.362
    bm = bmesh.new()
    link = [[bm.verts.new((px + dx, y, z)) for z in (high_, (high_ + base) / 2, base)] for dx, y, high_ in ((0.05, 0.498, top(0.498) - 0.03), (-0.08, 0.522, top(0.52) - 0.03))]
    rows = link + [[bm.verts.new((p.x, min(p.y - 0.004, sill_y - 0.015 + 0.01 * smooth(0, 10, i)), z)) for z in (p.z, (p.z + base) / 2, base)] for i, p in list(enumerate(path))[7:]]
    for a, b in zip(rows, rows[1:]):
        for k in range(2):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    add(bm, "M_PanelBoya", mirror=True)

    if "front" in spec:
        x, line = spec["front"]
        k = spec.get("scale", 1)  # bütün takım sonda küçültüleceği için ters ölçekle yazılır
        line = [(y / k, pz + (z - pz) / k) for y, z in line]
        x = px + (x - px) / k
        bicim.sheet(line + [(-y, z) for y, z in reversed(line) if y > 0], x, x + 0.004, "x", "M_Izgara")

    # Panelin gövdesi: siperliğin altını izler, aşağıda dizlere yer açmak için daralır.
    edge = [(y, (top(y) - 0.028 - pz) / math.cos(math.radians(spec["tilt"])) - 0.012) for y in (-0.50 + i * 0.05 for i in range(21))]
    outline = edge + [(0.505, -0.06), (0.47, -0.165), (0.20, -0.19), (0.20, -0.62), (-0.20, -0.62), (-0.20, -0.19), (-0.47, -0.165), (-0.505, -0.06)]
    bicim.sheet(outline, 0.0, 0.055, "x", "M_PanelBoya", bevel=0.004, move=move)
    # Ekranın çerçevesi
    ring(rounded(wide + 0.046, high + 0.046, 0.016), rounded(wide + 0.004, high + 0.004, 0.006), 0.002, -0.016, "M_Cerceve", bevel=0.0025, move=move)
    plate(wide + 0.02, high + 0.02, 0.006, (0, 0), 0.001, -0.004, "M_Izgara", move=move)
    for side in (-1, 1):
        for z in (-1, 1):
            lathe([(0.0035, 0), (0.0035, -0.0015), (0, -0.0015)], (-0.016, side * (wide / 2 + 0.013), z * (high / 2 + 0.013)), "M_Vida", axis=(1, 0, 0), sides=12, move=move)
    low = -high / 2 - 0.0125
    for i, words in enumerate(("PRL", "KNT", "GECE", "HRT", "MTR", "GÖR", "SAY", "SIL")):
        y = (3.5 - i) * 0.066
        plate(0.030, 0.0085, 0.002, (y, low), -0.015, -0.0205, "M_Tus", bevel=0.0008, move=move)
        label(words, y, low, 0.0062, move, x=-0.0209)

    # Siperliğin altındaki ikaz şeridi
    strip_z = high / 2 + 0.0385
    plate(0.46, 0.021, 0.004, (0, strip_z), 0.0, -0.007, "M_Cerceve", bevel=0.001, move=move)
    for i in range(12):
        y = 0.2035 - i * 0.037
        look = {5: "M_IkazKirmizi", 6: "M_IkazKirmizi"}.get(i, "M_Tus")
        plate(0.032, 0.0145, 0.0015, (y, strip_z), -0.006, -0.0105, look, bevel=0.0007, move=move)
    for y, words in ((0.0185, "ANA|İKAZ"), (-0.0185, "YANGIN")):
        lines = words.split("|")
        for i, line in enumerate(lines):
            label(line, y, strip_z + (len(lines) - 1) * 0.0027 - i * 0.0054, 0.0052, move, x=-0.0109)

    # Yan paneller
    for side, title in ((1, "İNİŞ TAKIMI"), (-1, "SİSTEM")):
        y0 = side * 0.403
        ring([(y0 + a, -0.012 + b) for a, b in rounded(0.166, 0.262, 0.010)], [(y0 + a, -0.012 + b) for a, b in rounded(0.160, 0.256, 0.008)], 0.0, -0.0045, "M_Cerceve", move=move)
        plate(0.160, 0.256, 0.008, (y0, -0.012), 0.0, -0.0040, "M_PanelBoya", move=move)
        for a in (-0.073, 0.073):
            for b in (-0.120, 0.0, 0.120):
                screw(y0 + a, -0.012 + b, move @ Matrix.Translation((-0.004, 0, 0)))
        label(title, y0, 0.083, 0.0075, move)
    # Sol: iniş takımı kolu, kancası, ışıkları
    button(0.443, 0.098, 0.030, 0.014, "M_IkazSari", move, "ANA|UYARI")
    slot_y = 0.430
    ring([(slot_y + a, -0.010 + b) for a, b in rounded(0.026, 0.150, 0.010)], [(slot_y + a, -0.010 + b) for a, b in rounded(0.012, 0.136, 0.005)], -0.004, -0.0075, "M_Cerceve", move=move)
    plate(0.013, 0.138, 0.005, (slot_y, -0.010), -0.0035, -0.0046, "M_Izgara", move=move)
    rod((-0.004, slot_y, 0.030), (-0.040, slot_y, 0.034), 0.0036, "M_Vida", move=move)
    lathe([(0.013, -0.006), (0.016, -0.003), (0.016, 0.003), (0.013, 0.006)], (-0.046, slot_y, 0.035), "M_Tus", axis=(0, 1, 0), sides=28, bevel=0.001, move=move)
    label("YUKARI", slot_y, 0.071, 0.0050, move)
    label("AŞAĞI", slot_y, -0.092, 0.0050, move)
    for y, z, words in ((0.365, 0.052, "KANCA"), (0.365, 0.010, "FREN"), (0.347, -0.108, "TAKSİ"), (0.383, -0.108, "İNİŞ")):
        toggle(y, z, move, up=words != "KANCA")
        label(words, y, z - 0.0155, 0.0050, move)
    ring([(0.367 + a, -0.045 + b) for a, b in rounded(0.056, 0.052, 0.006)], [(0.367 + a, -0.045 + b) for a, b in rounded(0.050, 0.046, 0.004)], -0.004, -0.0085, "M_Cerceve", move=move)
    for i in range(6):
        box(-0.0052, -0.0040, 0.408, 0.462, -0.128 + i * 0.0052, -0.1254 + i * 0.0052, "M_Izgara", move=move)
    # Sağ: motor, elektrik, yakıt
    button(-0.375, 0.098, 0.030, 0.014, "M_IkazSari", move, "MOTOR")
    button(-0.425, 0.098, 0.030, 0.014, "M_IkazSari", move, "HİDRO")
    toggle(-0.365, 0.040, move, guard=True)
    label("ACİL GÜÇ", -0.365, 0.016, 0.0050, move)
    for i, words in enumerate(("AKÜ", "ALT")):
        toggle(-0.400 - 0.030 * i, 0.044, move, up=i == 0)
        label(words, -0.400 - 0.030 * i, 0.027, 0.0050, move)
    knob(-0.452, 0.062, 0.0085, move)
    for i, words in enumerate(("YAKIT|BASMA", "BUZ|ÖNLE", "OKSİJEN", "İTFAİYE")):
        button(-0.366 - 0.040 * (i % 2), -0.022 - 0.030 * (i // 2), 0.030, 0.018, "M_Tus", move, words)
    for i, words in enumerate(("PANEL", "SEL", "EKRAN")):
        knob(-0.358 - 0.045 * i, -0.100, 0.0105, move)
        label(words, -0.358 - 0.045 * i, -0.121, 0.0050, move)
    knob(-0.452, -0.015, 0.0085, move)
    label("ISI", -0.452, -0.033, 0.0050, move)
    toggle(-0.452, -0.058, move, up=False)

    # Orta konsol: yedek gösterge ve ikaz panosunun çerçeveleri (ekranlarını oyun çizer)
    for z, w, h in ((-0.268, 0.300, 0.102), (-0.405, 0.270, 0.1458)):
        ring([(a, z + b) for a, b in rounded(w + 0.034, h + 0.028, 0.008)], [(a, z + b) for a, b in rounded(w + 0.006, h + 0.006, 0.003)], 0.001, -0.012, "M_Cerceve", bevel=0.002, move=move)
        for side in (-1, 1):
            for b in (-1, 1):
                screw(side * (w / 2 + 0.010), z + b * (h / 2 + 0.006), move @ Matrix.Translation((-0.012, 0, 0)))
    for i in range(4):
        knob(0.105 - 0.07 * i, -0.525, 0.012, move)

    # Aynaların gövdesi ve ayağı; camını oyun koyar (visuals.json, mirrors)
    x, y, z = spec.get("mirror", (px - 0.175, 0.520, pz + 0.093))
    face = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(20), 4, "Z")
    bicim.sheet(rounded(0.138, 0.056, 0.016), 0.0, 0.016, "x", "M_Cerceve", bevel=0.004, segments=3, mirror=True, move=face)
    ring(rounded(0.138, 0.056, 0.016), rounded(0.130, 0.048, 0.013), 0.002, -0.003, "M_Cerceve", mirror=True, move=face)
    rod((x + 0.012, y + 0.01, z - 0.01), (x + 0.030, y + 0.025, z - 0.075), 0.007, "M_Cerceve", mirror=True)


def export(name, out, spec):
    """Sabit model: iskeletsiz; .blend malzeme değerleri için saklanır."""
    bpy.ops.object.select_all(action="DESELECT")
    kept = {id(o) for o, _ in bicim.parts}
    for o in [o for o in bpy.context.scene.objects if id(o) not in kept]:
        bpy.data.objects.remove(o)
    for o, _ in bicim.parts:
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.set_sharp_from_angle(angle=math.radians(32))
        o.select_set(True)
    body = bicim.parts[0][0]
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = body.data.name = "SM_" + name
    around = Matrix.Translation((spec["panel"][0], 0, spec["panel"][1]))
    body.data.transform(around @ Matrix.Scale(spec.get("scale", 1), 4) @ around.inverted())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=1.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + ".blend"), copy=True)
    # Santimetre: metre yazılırsa alma sırasında milimetrelik yazıların üçgenleri atılıyor.
    bpy.context.scene.unit_settings.scale_length = 0.01
    body.data.transform(Matrix.Scale(100, 4))
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, f"SM_{name}.fbx"), use_selection=True, object_types={"MESH"}, bake_anim=False, mesh_smooth_type="FACE")
    body.data.calc_loop_triangles()
    return len(body.data.loop_triangles)


def digest(*files):
    h = hashlib.md5()
    for file in files:
        with open(file, "rb") as f:
            h.update(f.read())
    return h.hexdigest()


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out, store, chosen = args[0], args[1], [a for a in args[2:] if a in MODELS] if args[2:] else list(MODELS)
    for name in chosen:
        spec = MODELS[name]
        folder, source = os.path.join(out, name), spec["source"]  # Uretilen/: dışını ucak_uret.py'nin çizdiği model
        source = os.path.join(os.path.dirname(os.path.abspath(out)), source) if source.startswith("Uretilen/") else os.path.join(store, source)
        mark, now = os.path.join(folder, "ozet.txt"), digest(source, __file__, os.path.join(HERE, "bicim.py"))
        if os.path.isfile(mark) and open(mark, encoding="ascii").read() == now:
            continue
        gone = strip(source, os.path.join(folder, "FBX", f"SK_{name}.fbx"), spec["remove"])
        bicim.start()
        cockpit(spec)
        faces = export("Kokpit_" + name, os.path.join(out, "Kokpit_" + name), spec)
        for where in (folder, os.path.join(out, "Kokpit_" + name)):
            with open(os.path.join(where, "ozet.txt"), "w", encoding="ascii") as f:
                f.write(now)
        print(f"URETILDI {name}: {gone} eski parça söküldü, yeni kokpit {faces} üçgen")


if __name__ == "__main__":
    main()
