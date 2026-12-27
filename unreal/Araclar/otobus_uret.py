# 12 metrelik şehir içi otobüsünü üretir: kütüphanede otobüs yok. Genel bir biçimdir, belirli bir markanın kopyası değildir.
# Dingil, koltuk ve kapı yerleri sim-core/data/entities/otobus.json'dan okunur. Tekerlek, direksiyon, sürücü koltuğu ve
# aynalar AssetStore'daki TIR'dan alınır. `ecisim.ps1 aktar` çalıştırır:
#   blender -b --factory-startup --python otobus_uret.py -- <cikti klasörü> <AssetStore> <otobus.json>
# Eksenler Blender'ınki: x ileri, y sol, z yukarı, metre; başlangıç noktası ön dingilin altındaki yer.
import hashlib
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

out, store, core = sys.argv[sys.argv.index("--") + 1:]
NAME = "Otobus_01"
digest = hashlib.md5(b"".join(open(p, "rb").read() for p in (os.path.abspath(__file__), core))).hexdigest()
stamp = os.path.join(out, "ozet.txt")
if os.path.isfile(stamp) and open(stamp).read() == digest:
    print(f"URETILDI {NAME}: değişmedi")
    sys.exit()
with open(core, encoding="utf-8") as f:
    DATA = json.load(f)
AXLES = {a["name"]: a for a in DATA["axles"]}
REAR = AXLES["arka"]["x_m"]
SEATS = {s["name"]: s["at_m"] for s in DATA["seats"]}
DRIVER = SEATS["surucu"]

FRONT, BACK, HALF, ROOF, SKIRT = 2.80, -9.33, 1.275, 2.98, 0.30
LOW, HIGH, STEP = 0.34, 0.64, -4.0          # alçak ve yüksek taban; yükseldiği yer
WHEEL, ARCH = 0.478, 0.57                   # lastik ve çamurluk yarıçapı
SILL, TOP = 1.02, 2.42                      # yan camların alt ve üst kenarı
DOORS = {"on": 1.90, "orta": -2.95, "arka": -7.95}
LEAF, DOOR_TOP = 0.64, 2.40                 # kapı kanadının eni

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
parts = []                                  # (nesne, kemik)

# --- Malzemeler ve hazır parçalar ---
truck = os.path.join(store, "01_Kara_Araclari", "TIR", "TIR_Hisar_Tenteli_01_Beyaz.blend")
with bpy.data.libraries.load(truck) as (source, target):
    target.objects = ["Teker_FL", "Teker_RL", "Direksiyon", "Direksiyon_Mili", "Aynalar", "Ic_Mekan"]
    target.materials = [m for m in source.materials if not m.startswith("M_Yazi")]
borrowed = {o.name: o for o in target.objects}


def material(name, color, rough=0.5, metal=0.0, like=None):
    m = bpy.data.materials[like].copy() if like else bpy.data.materials.new(name)
    m.name = name
    m.use_nodes = True
    shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for link in list(shader.inputs["Base Color"].links):
        m.node_tree.links.remove(link)
    shader.inputs["Base Color"].default_value = (*color, 1)
    if not like:
        shader.inputs["Roughness"].default_value, shader.inputs["Metallic"].default_value = rough, metal
    return m


material("M_BoyaSerit", (0.004, 0.16, 0.2), like="M_Boya")
material("M_OtobusZemin", (0.09, 0.1, 0.11), 0.7)
material("M_OtobusIc", (0.46, 0.47, 0.47), 0.55)
material("M_OtobusIcKoyu", (0.06, 0.065, 0.07), 0.6)
material("M_Tutamak", (0.75, 0.42, 0.01), 0.35)
material("M_YolcuKumas", (0.012, 0.06, 0.09), 0.92)
material("M_KabinLambasi", (0.85, 0.85, 0.82), 0.4)
material("M_KapiIsik", (0.6, 0.5, 0.3), 0.3)
material("M_Tabela", (0.25, 0.1, 0.0), 0.5)


# --- Biçim araçları ---
def link(name, mesh, look, bone="Root"):
    o = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(o)
    if look:
        mesh.materials.clear()
        mesh.materials.append(bpy.data.materials[look])
    if bone:
        parts.append((o, bone))
    return o


def box(x0, x1, y0, y1, z0, z1, look=None, bone=None, bevel=0.0, segments=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), 1)))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=segments, profile=0.5, affect="EDGES")
    mesh = bpy.data.meshes.new("kutu")
    bm.to_mesh(mesh)
    bm.free()
    return link("kutu", mesh, look, bone or ("Root" if look else None))


def rod(a, b, radius, look=None, bone=None, sides=12, end=None):
    a, b = Vector(a), Vector(b)
    bm = bmesh.new()
    turn = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius if end is None else end, depth=(b - a).length, matrix=Matrix.Translation((a + b) / 2) @ turn)
    mesh = bpy.data.meshes.new("cubuk")
    bm.to_mesh(mesh)
    bm.free()
    return link("cubuk", mesh, look, bone or ("Root" if look else None))


def body(off):
    """Otobüsün dış biçimi, her yüzü off kadar içeri alınmış: yuvarlatılmış kutu, ön yüzü hafif yatık."""
    x0, x1, y, z0, z1 = BACK + off, FRONT - off, HALF - off, SKIRT + off, ROOF - off
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(((x0 + x1) / 2, 0, (z0 + z1) / 2)) @ Matrix.Diagonal((x1 - x0, 2 * y, z1 - z0, 1)))
    for v in bm.verts:
        if v.co.z > 1.5:
            v.co.x += -0.16 if v.co.x > 0 else 0.05
            v.co.y *= 0.985
    upright = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1]
    bmesh.ops.bevel(bm, geom=[e for e in upright if e.verts[0].co.x > 0], offset=max(0.36 - off, 0.02), segments=10, profile=0.5, affect="EDGES")
    upright = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1 and max(e.verts[0].co.x, e.verts[1].co.x) < 0]
    bmesh.ops.bevel(bm, geom=upright, offset=max(0.16 - off, 0.02), segments=6, profile=0.5, affect="EDGES")
    top = [e for e in bm.edges if min(e.verts[0].co.z, e.verts[1].co.z) > 2]
    bmesh.ops.bevel(bm, geom=top, offset=max(0.15 - off, 0.02), segments=6, profile=0.5, affect="EDGES")
    mesh = bpy.data.meshes.new("govde")
    bm.to_mesh(mesh)
    bm.free()
    return link("govde", mesh, None, None)


def merge(objects):
    bm = bmesh.new()
    for o in objects:
        bm.from_mesh(o.data)
        bpy.data.objects.remove(o)
    mesh = bpy.data.meshes.new("birlesik")
    bm.to_mesh(mesh)
    bm.free()
    return link("birlesik", mesh, None, None)


def cut(o, other, how="DIFFERENCE"):
    m = o.modifiers.new("b", "BOOLEAN")
    m.operation, m.object, m.solver, m.use_self = how, other, "EXACT", True
    baked = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear()
    o.data = baked
    return o


def finish(o, look, bone="Root"):
    o.data.materials.clear()
    o.data.materials.append(bpy.data.materials[look])
    parts.append((o, bone))


def skin(outer, inner, look, keep=None, remove=(), bone="Root"):
    """Gövdenin yüzeyini izleyen ince kabuk; keep verilirse yalnızca onun içinde kalan bölüm."""
    o, i = body(outer), body(inner)
    cut(o, i)
    bpy.data.objects.remove(i)
    if keep:
        cut(o, keep, "INTERSECT")
    for r in remove:
        cut(o, r)
    finish(o, look, bone)
    return o


def text(words, size, place, turn, look="M_Tabela", depth=0.004):
    curve = bpy.data.curves.new("yazi", "FONT")
    curve.body, curve.size, curve.extrude, curve.align_x, curve.align_y, curve.resolution_u = words, size, depth, "CENTER", "CENTER", 2
    o = bpy.data.objects.new("yazi", curve)
    mesh = bpy.data.meshes.new_from_object(o)
    mesh.transform(Matrix.Translation(place) @ turn.to_4x4())
    return link("yazi", mesh, look)


TO_FRONT = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))   # yazının önü +x'e bakar
TO_BACK = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0)))
TO_RIGHT = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # sağ yana, -y'ye

# --- Gövdedeki açıklıklar ---
door_x = [(c - LEAF, c + LEAF) for c in DOORS.values()]


def windows(side):
    """Yan camlar: direkler 9 cm; sağda kapıların yeri boş kalır."""
    blocked = sorted(door_x) if side < 0 else []
    spans, start = [], -9.0
    for a, b in blocked + [(2.28 if side > 0 else 1.0, 99)]:
        if a - 0.12 - start > 0.5:
            spans.append((start, a - 0.12))
        start = b + 0.12
    panes = []
    for a, b in spans:
        count = max(1, round((b - a) / 1.5))
        width = (b - a) / count
        panes += [(a + i * width + 0.045, a + (i + 1) * width - 0.045) for i in range(count)]
    return panes


def opening(grow=0.0):
    cutters = []
    for side in (1, -1):
        for a, b in windows(side):
            low = SILL if not (side > 0 and a > 0.9) else 1.12  # sürücünün yan camı
            cutters.append(box(a - grow, b + grow, side * 1.0, side * 1.4, low - grow, TOP + grow, bevel=0.045))
    cutters.append(box(2.05 - grow, 3.2, -1.19 - grow, 1.19 + grow, 1.08 - grow, 2.84 + grow, bevel=0.05))  # ön cam, tabela camı içinde
    cutters.append(box(-9.6, -9.0, -0.86 - grow, 0.86 + grow, 1.62 - grow, 2.42 + grow, bevel=0.05))       # arka cam
    return merge(cutters)


def door_holes(grow=0.0):
    return merge([box(a - grow, b + grow, -1.4, -1.0, SKIRT - 0.05, DOOR_TOP + grow) for a, b in door_x])


def arches(grow=0.0):
    return merge([rod((x, s * 0.55, WHEEL), (x, s * 1.5, WHEEL), ARCH + grow, sides=40) for x in (0, REAR) for s in (1, -1)])


def lamp_box(grow=0.0):
    return merge([box(2.2, 3.2, s * (0.60 - grow), s * (1.4 + grow), 0.60 - grow, 0.80 + grow) for s in (1, -1)])


glazing, holes, wheels, lamps = opening(), door_holes(), arches(), lamp_box()
shell = skin(0, 0.05, "M_Boya", remove=(glazing, holes, wheels, lamps))
skin(0.052, 0.065, "M_OtobusIc", keep=box(-9.0, 2.55, -1.4, 1.4, LOW, 3.2), remove=(glazing, holes, wheels))
skin(0.006, 0.012, "M_Cam", keep=opening(-0.003))
# Camların arasındaki direkler ve kenarları siyahtır; dışarıdan tek parça cam gibi görünür.
band = merge([box(-9.12, 2.34, s * 1.1, s * 1.4, SILL - 0.05, TOP + 0.05) for s in (1, -1)] + [box(2.0, 3.2, -1.26, 1.26, 1.02, 2.88)])
skin(-0.0025, 0.004, "M_ParlakSiyah", keep=band, remove=(glazing, holes))
stripe = merge([box(-9.6, 3.2, -1.4, 1.4, 0.2, 0.56), box(-9.6, -6.6, -1.4, 1.4, 0.2, 0.97)])
skin(-0.0018, 0.004, "M_BoyaSerit", keep=stripe, remove=(holes, wheels, lamps))
skin(-0.004, 0.01, "M_PlastikSiyah", keep=box(2.0, 3.2, -1.4, 1.4, 0.2, 0.43), remove=(wheels,))
skin(-0.004, 0.01, "M_PlastikSiyah", keep=box(-9.6, -9.0, -1.4, 1.4, 0.2, 0.52))
for x in (0, REAR):  # davlumbazlar
    for s in (1, -1):
        hood = rod((x, s * 0.60, WHEEL), (x, s * 1.262, WHEEL), ARCH + 0.035, sides=40)
        hole = rod((x, s * 0.63, WHEEL), (x, s * 1.4, WHEEL), ARCH, sides=40)
        cut(cut(hood, hole), box(x - 1, x + 1, -2, 2, -1, SKIRT))
        finish(hood, "M_PlastikSiyah")
        seat_box = (s * 0.32, s * 1.2) if x == 0 else (s * 0.30, s * 1.2)
        case = box(x - ARCH - 0.06, x + ARCH + 0.06, *seat_box, LOW, WHEEL + ARCH + 0.05, bevel=0.03)
        cut(case, rod((x, s * 0.2, WHEEL), (x, s * 1.4, WHEEL), ARCH + 0.02, sides=40))
        finish(case, "M_OtobusIcKoyu")

# --- Alt ve taban ---
floor = merge([box(STEP, 2.62, -1.215, 1.215, LOW - 0.05, LOW), box(-8.75, STEP, -1.215, 1.215, HIGH - 0.05, HIGH)])
well = merge([box(DOORS["arka"] - LEAF - 0.02, DOORS["arka"] + LEAF + 0.02, -1.3, -0.62, 0.3, 1)] + [rod((x, s * 0.60, WHEEL), (x, s * 1.4, WHEEL), ARCH, sides=40) for x in (0, REAR) for s in (1, -1)])
cut(floor, well)
finish(floor, "M_OtobusZemin")
box(STEP - 0.02, STEP, -1.2, 1.2, LOW, HIGH, "M_OtobusIcKoyu")
box(STEP - 0.002, STEP + 0.03, -0.3, 0.3, HIGH - 0.004, HIGH + 0.004, "M_Tutamak")
box(DOORS["arka"] - LEAF, DOORS["arka"] + LEAF, -1.2, -0.62, LOW - 0.04, LOW, "M_OtobusZemin")
box(DOORS["arka"] - LEAF, DOORS["arka"] + LEAF, -0.64, -0.62, LOW, HIGH, "M_OtobusIcKoyu")
box(-8.7, 2.3, -0.55, 0.55, 0.22, 0.29, "M_Sasi")
rod((0, -1.0, WHEEL - 0.12), (0, 1.0, WHEEL - 0.12), 0.06, "M_Sasi")
rod((REAR, -0.9, WHEEL), (REAR, 0.9, WHEEL), 0.09, "M_Sasi")
rod((REAR, 0, WHEEL - 0.17), (REAR, 0, WHEEL + 0.1), 0.2, "M_Sasi", sides=20)
rod((-9.0, 0.7, 0.27), (-9.28, 0.7, 0.24), 0.055, "M_Egzoz", sides=20)

# --- Kapılar: her birinde iki kanat, dış kenarlarındaki mil çevresinde içeri döner ---
bones = {}
for name, c in DOORS.items():
    for index, s in ((1, 1), (2, -1)):  # 1 öndeki kanat
        bone = f"Door_{name}_{index}"
        bones[bone] = ("Root", (c + s * LEAF, -1.235, LOW))
        a, b = sorted((c + s * 0.012, c + s * (LEAF - 0.015)))
        z0, z1, y0, y1 = SKIRT + 0.05, DOOR_TOP - 0.02, -1.262, -1.225
        frame = box(a, b, y0, y1, z0, z1, bevel=0.012)
        cut(frame, box(a + 0.055, b - 0.055, -1.4, -1.0, z0 + 0.16, z1 - 0.09, bevel=0.03))
        finish(frame, "M_ParlakSiyah", bone)
        box(a + 0.045, b - 0.045, y0 + 0.012, y0 + 0.018, z0 + 0.15, z1 - 0.08, "M_Cam", bone)
        edge = c + s * 0.006
        box(edge - 0.008, edge + 0.008, y0 - 0.002, y1 + 0.002, z0, z1, "M_Fitil", bone)
        grip = c + s * 0.10
        rod((grip, y1 + 0.05, 0.95), (grip, y1 + 0.05, 1.75), 0.014, "M_Tutamak", bone)
        for z in (0.97, 1.73):
            rod((grip, y1 - 0.01, z), (grip, y1 + 0.05, z), 0.01, "M_Tutamak", bone)
    box(c - 0.5, c + 0.5, -1.19, -1.02, DOOR_TOP + 0.03, DOOR_TOP + 0.24, "M_OtobusIc", bevel=0.02)  # kapı mekanizması
    box(c - 0.32, c + 0.32, -1.10, -1.04, DOOR_TOP + 0.022, DOOR_TOP + 0.032, "M_KapiIsik")
    box(c - LEAF, c + LEAF, -1.27, -1.2, SKIRT + 0.005, SKIRT + 0.045, "M_Aluminyum")

# --- Işıklar ---
skin(0.004, 0.009, "M_FarCami", keep=lamp_box(-0.004))
skin(0.10, 0.11, "M_FarYuva", keep=lamp_box(0.03))
for s in (1, -1):
    for y, x in ((0.72, 2.76), (0.88, 2.745), (1.02, 2.70)):
        rod((x - 0.10, s * y, 0.71), (x - 0.055, s * y, 0.71), 0.052, "M_Krom", sides=24)
        if y < 1:
            rod((x - 0.06, s * y, 0.71), (x - 0.035, s * y, 0.71), 0.045, "M_Mercek", sides=24, end=0.03)
        else:
            rod((x - 0.06, s * y, 0.71), (x - 0.035, s * y, 0.71), 0.045, "M_Sinyal", sides=24, end=0.03)
    box(2.70, 2.74, s * 0.64, s * 0.98, 0.625, 0.640, "M_GunduzFari")
    # Arka kümeler
    box(-9.345, -9.30, s * 0.98, s * 1.16, 0.72, 1.50, "M_PlastikSiyah", bevel=0.015)
    for z, look in ((1.38, "M_StopIsik"), (1.18, "M_StopIsik"), (1.0, "M_Sinyal"), (0.84, "M_GeriVites")):
        rod((-9.34, s * 1.07, z), (-9.358, s * 1.07, z), 0.066, look, sides=28, end=0.06)
    box(-9.345, -9.335, s * 0.80, s * 0.94, 0.56, 0.62, "M_Reflektor")
    for x in (-0.95, -4.4, -7.0):
        box(x - 0.05, x + 0.05, s * 1.27, s * 1.281, 0.60, 0.635, "M_Reflektor")
    box(2.42, 2.52, s * 1.0, s * 1.02, 2.915, 2.94, "M_BeyazLamba")
box(-9.30, -9.27, -0.35, 0.35, 2.52, 2.55, "M_StopIsik")  # üçüncü fren lambası

# --- Dış ayrıntılar ---
for i in range(9):
    box(-9.345, -9.325, -0.72, 0.72, 0.70 + i * 0.075, 0.735 + i * 0.075, "M_MatSiyah")  # motor kapağının ızgarası
for z in (0.62, 1.50):
    box(-9.335, -9.325, -0.92, 0.92, z, z + 0.008, "M_MatSiyah")
for i in range(5):
    box(-8.95, -8.35, 1.268, 1.279, 0.66 + i * 0.06, 0.69 + i * 0.06, "M_MatSiyah")
box(-2.9, -0.4, -0.85, 0.85, ROOF - 0.03, ROOF + 0.15, "M_Boya", bevel=0.06, segments=4)  # klima
for i in (0, 1, 2):
    rod((-2.35 + i * 0.7, 0, ROOF + 0.145), (-2.35 + i * 0.7, 0, ROOF + 0.158), 0.27, "M_MatSiyah", sides=32)
box(-8.8, -7.2, -0.7, 0.7, ROOF - 0.03, ROOF + 0.10, "M_Boya", bevel=0.05, segments=4)
for x in (0.9, -4.6):
    box(x - 0.42, x + 0.42, -0.38, 0.38, ROOF - 0.02, ROOF + 0.045, "M_PlastikSiyah", bevel=0.02)
for y in (-0.98, 0.06):  # silecekler, camın altında yatık
    rod((2.79, y, 1.03), (2.772, y + 0.42, 1.115), 0.011, "M_MatSiyah")
    rod((2.765, y + 0.02, 1.10), (2.765, y + 0.84, 1.135), 0.009, "M_MatSiyah")
text("10  MERKEZ", 0.24, (2.625, 0.0, 2.70), TO_FRONT)
box(2.55, 2.60, -1.0, 1.0, 2.55, 2.84, "M_MatSiyah")
text("10 MERKEZ", 0.15, (0.30, -1.245, 2.30), TO_RIGHT)
box(-0.35, 0.92, -1.235, -1.20, 2.20, 2.40, "M_MatSiyah")
text("10", 0.24, (-9.30, 0.0, 2.27), TO_BACK)
box(-9.285, -9.25, -0.3, 0.3, 2.13, 2.41, "M_MatSiyah")
for x, turn, place in ((2.806, TO_FRONT, 0.50), (-9.352, TO_BACK, 0.60)):
    box(x - 0.012, x, -0.26, 0.26, place - 0.055, place + 0.055, "M_BeyazLamba" if x < 0 else "M_OtobusIc")
    text("00 SIM 012", 0.09, (x + (0.001 if x > 0 else -0.001), 0, place), turn, "M_MatSiyah", 0.0008)

# --- Yolcu bölümü ---
for y in (-0.62, 0.62):
    box(-8.7, 1.1, y - 0.07, y + 0.07, 2.885, 2.905, "M_KabinLambasi")
    box(-8.7, 1.1, y * 1.62 - 0.2, y * 1.62 + 0.2, 2.62, 2.86, "M_OtobusIc", bevel=0.05, segments=3)
for y in (-0.36, 0.36):
    rod((-8.6, y, 2.12), (1.0, y, 2.12), 0.016, "M_Tutamak")
    for i in range(24):
        x = 0.7 - i * 0.38
        box(x - 0.012, x + 0.012, y - 0.004, y + 0.004, 1.98, 2.11, "M_MatSiyah")
        rod((x - 0.05, y, 1.93), (x + 0.05, y, 1.93), 0.012, "M_Tutamak", sides=8)
        for e in (-0.05, 0.05):
            rod((x + e, y, 1.93), (x + e * 0.24, y, 1.985), 0.009, "M_Tutamak", sides=8)
for x, y in ((0.95, 0.36), (-0.65, 0.36), (-0.65, -0.36), (-2.25, 0.36), (-1.55, -0.36), (-4.02, 0.36), (-4.02, -0.36), (-5.6, 0.36), (-5.6, -0.36), (-7.2, 0.36), (-7.2, -0.62), (-3.7, -0.62), (-2.2, -0.62), (1.15, -0.62)):
    rod((x, y, LOW if x > STEP else HIGH), (x, y, 2.88), 0.017, "M_Tutamak")


def passenger_seat(x, y, z):
    """Oturma yüzü z yüksekliğinde, sırtı x'in gerisinde."""
    ground = LOW if x > STEP else HIGH
    box(x - 0.20, x + 0.24, y - 0.205, y + 0.205, z - 0.06, z - 0.02, "M_PlastikSiyah", bevel=0.018)
    box(x - 0.17, x + 0.22, y - 0.18, y + 0.18, z - 0.025, z + 0.015, "M_YolcuKumas", bevel=0.016)
    lean = Matrix.Translation((x - 0.20, y, z)) @ Matrix.Rotation(math.radians(-10), 4, "Y")
    for size, look in (((-0.045, -0.005, -0.21, 0.21, -0.05, 0.62), "M_PlastikSiyah"), ((-0.012, 0.022, -0.185, 0.185, 0.03, 0.58), "M_YolcuKumas")):
        box(*size, look, bevel=0.016).data.transform(lean)
    grip = rod((-0.03, -0.17, 0.655), (-0.03, 0.17, 0.655), 0.013, "M_Tutamak")
    grip.data.transform(lean)
    for e in (-0.17, 0.17):
        rod((-0.03, e, 0.60), (-0.03, e, 0.655), 0.012, "M_Tutamak").data.transform(lean)
    if abs(x) > ARCH + 0.05 and abs(x - REAR) > ARCH + 0.05:
        box(x - 0.05, x + 0.09, y - 0.05, y + 0.05, ground, z - 0.05, "M_Celik")
    else:
        box(x - 0.18, x + 0.2, y - 0.19, y + 0.19, WHEEL + ARCH - 0.02, z - 0.05, "M_OtobusIcKoyu")


for name, (x, y, z) in SEATS.items():
    if name != "surucu":
        passenger_seat(x - 0.05, y, max(z - 0.2, WHEEL + ARCH + 0.12 if abs(x) < 0.7 or abs(x - REAR) < 0.7 else 0))
box(-9.2, -8.72, -1.2, 1.2, LOW, 1.55, "M_OtobusIc", bevel=0.03)    # motor bölmesi
box(-8.75, -7.25, 0.30, 1.2, HIGH, 1.30, "M_OtobusIc", bevel=0.03)

# --- Sürücü bölmesi ---
move = Vector((DRIVER[0] - 0.05, DRIVER[1] - 0.62, -0.53))  # TIR'daki koltuktan buradakine
deck = 0.62
box(1.18, 2.66, 0.12, 1.21, LOW, deck, "M_OtobusZemin", bevel=0.01)
box(1.14, 1.18, 0.12, 1.21, LOW, 1.55, "M_OtobusIcKoyu", bevel=0.01)
box(1.15, 1.165, 0.14, 1.20, 1.55, 2.30, "M_Cam")
box(1.18, 2.05, 0.10, 0.14, deck, 1.32, "M_OtobusIcKoyu", bevel=0.01)
rod((1.16, 0.12, LOW), (1.16, 0.12, 2.88), 0.02, "M_Tutamak")
rod((2.05, 0.12, LOW), (2.05, 0.12, 1.36), 0.018, "M_Tutamak")
box(2.38, 2.68, -1.10, 1.16, 0.62, 1.05, "M_Torpido", bevel=0.05, segments=4)
box(2.33, 2.60, 0.28, 1.20, 0.86, 1.17, "M_Torpido", bevel=0.05, segments=4)
hood = box(-0.02, 0.12, -0.27, 0.27, -0.10, 0.115, "M_Torpido", bevel=0.03, segments=4)
hood.data.transform(Matrix.Translation((2.47, DRIVER[1], 1.25)) @ Matrix.Rotation(math.radians(22), 4, "Y"))
box(2.10, 2.42, 0.14, 0.32, 0.80, 1.00, "M_TorpidoAlt", bevel=0.03, segments=3)
for i in range(3):  # kapı düğmeleri
    rod((2.18 + i * 0.075, 0.23, 1.0), (2.18 + i * 0.075, 0.23, 1.012), 0.022, "M_Tutamak" if i else "M_YolcuKumas", sides=20)
box(1.92, 2.02, 0.17, 0.27, 1.0, 1.28, "M_OtobusIcKoyu", bevel=0.01)  # bilet okuyucu
box(1.905, 1.92, 0.18, 0.26, 1.14, 1.26, "M_ParlakSiyah")
for y, x in ((0.63, 2.36), (0.87, 2.33)):  # pedallar
    pedal = box(-0.012, 0.012, -0.045, 0.045, -0.12, 0.12, "M_MatSiyah", bevel=0.006)
    pedal.data.transform(Matrix.Translation((x, 2 * DRIVER[1] - y - 0.0, deck + 0.13)) @ Matrix.Rotation(math.radians(35), 4, "Y"))
box(2.36, 2.44, 0.2, 1.15, 2.60, 2.80, "M_TavanKumas", bevel=0.03)     # güneşlik kutusu


def take(o, bone, where, scale=1.0, about=(0, 0, 0)):
    mesh = o.data.copy()
    mesh.transform(Matrix.Translation(Vector(where)) @ Matrix.Scale(scale, 4) @ Matrix.Translation(-Vector(about)) @ o.matrix_world)
    new = bpy.data.objects.new(o.name, mesh)
    scene.collection.objects.link(new)
    parts.append((new, bone))
    return new


for o in borrowed.values():
    scene.collection.objects.link(o)
bpy.context.view_layer.update()
for o in borrowed.values():  # kemiğe bağlı parçalar model eksenine alınır
    o.matrix_world = o.matrix_world.copy()
bpy.context.view_layer.update()

seat = take(borrowed["Ic_Mekan"], "Root", move)
bm = bmesh.new()
bm.from_mesh(seat.data)
seen, drop = set(), []
low, high = Vector((-0.46, 0.33, 1.10)) + move, Vector((0.36, 0.93, 2.75)) + move
for v in bm.verts:  # iç mekândan yalnızca sürücü koltuğunun parçaları kalır
    if v in seen:
        continue
    group, queue = [], [v]
    seen.add(v)
    while queue:
        a = queue.pop()
        group.append(a)
        for e in a.link_edges:
            b = e.other_vert(a)
            if b not in seen:
                seen.add(b)
                queue.append(b)
    if any(not all(low[i] <= p.co[i] <= high[i] for i in range(3)) for p in group):
        drop += group
bmesh.ops.delete(bm, geom=drop, context="VERTS")
bm.to_mesh(seat.data)
bm.free()
take(borrowed["Direksiyon"], "SteeringWheel", move)
take(borrowed["Direksiyon_Mili"], "Root", move)
rod((2.22, DRIVER[1], 1.13), (2.42, DRIVER[1], 0.90), 0.045, "M_TorpidoAlt")
take(borrowed["Aynalar"], "Root", (1.52, 0, -0.10))

bones["SteeringWheel"] = ("Root", tuple(Vector((0.52, 0.62, 1.72)) + move))
for side, s in (("L", 1), ("R", -1)):
    front, rear = (0, s * AXLES["on"]["half_track_m"], WHEEL), (REAR, s * AXLES["arka"]["half_track_m"], WHEEL)
    bones[f"Steer_F{side}"] = ("Root", front)
    bones[f"Wheel_F{side}"] = (f"Steer_F{side}", front)
    bones[f"Wheel_R{side}"] = ("Root", rear)
    for bone, source, old, new in ((f"Wheel_F{side}", "Teker_FL", (0, 1.08, 0.5), front), (f"Wheel_R{side}", "Teker_RL", (-3.7, 1.0, 0.5), rear)):
        wheel = take(borrowed[source], bone, (0, 0, 0), WHEEL / 0.5, old)
        if s < 0:
            wheel.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
        wheel.data.transform(Matrix.Translation(new))
for o in borrowed.values():
    bpy.data.objects.remove(o)

# --- İskelet, birleştirme, kayıt ---
rig = bpy.data.objects.new("Armature", bpy.data.armatures.new(NAME + "_Rig"))  # Unreal bu adı kök kemik saymaz
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
root = rig.data.edit_bones.new("Root")
root.head, root.tail = (0, 0, 0), (0, 0.4, 0)
for name, (parent, at) in bones.items():
    bone = rig.data.edit_bones.new(name)
    bone.head, bone.tail = at, Vector(at) + Vector((0, 0.15, 0))
    bone.parent = rig.data.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")

kept = {id(o) for o, _ in parts}
for o in [o for o in scene.objects if o.type == "MESH" and id(o) not in kept]:
    bpy.data.objects.remove(o)  # kesiciler
bpy.ops.object.select_all(action="DESELECT")
for o, bone in parts:
    o.vertex_groups.clear()
    o.vertex_groups.new(name=bone).add(range(len(o.data.vertices)), 1.0, "REPLACE")
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(32))
    o.select_set(True)
bus = parts[0][0]
bpy.context.view_layer.objects.active = bus
bpy.ops.object.join()
bus.name = bus.data.name = NAME
m = bus.modifiers.new("normal", "WEIGHTED_NORMAL")
m.keep_sharp = True
bpy.ops.object.modifier_apply(modifier="normal")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.cube_project(cube_size=1.0)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.material_slot_remove_unused()
bus.parent = rig
bus.modifiers.new("Armature", "ARMATURE").object = rig

os.makedirs(os.path.join(out, "FBX"), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"), copy=True)
# FBX kütüphanedekiler gibi santimetredir; metre yazılırsa kök kemiğin ölçeği 100 olur.
scene.unit_settings.scale_length = 0.01
for data in (rig.data, bus.data):
    data.transform(Matrix.Scale(100, 4))
rig.select_set(True)
bpy.ops.export_scene.fbx(filepath=os.path.join(out, "FBX", f"SK_{NAME}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                         add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE")
bus.data.calc_loop_triangles()
with open(stamp, "w") as f:
    f.write(digest)
print(f"URETILDI {NAME}: {len(bus.data.loop_triangles)} üçgen, {len(bus.data.materials)} malzeme, {len(bones) + 1} kemik")
