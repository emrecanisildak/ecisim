# Helikopter gövdelerinin ortak parçaları: eski modelin içi, malzemeler, iniş takımı, antenler, pal, boya kalıpları ve kayıt.
# helikopter_uret.py ile govde_*.py kullanır. Eksenler: x ileri, y sol, z yukarı; metre.
from concurrent.futures import ThreadPoolExecutor
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import bicim
import kabuk
from bicim import add, antenna, bolts, bones, box, hull, lathe, material, parts, pipe, rod, sheet  # noqa: F401
from kabuk import Atlas, Canvas, Island, Loft, Shell, bead, boolean, both, curve, drape, dress, hoop, merged, pane, patch, prism, rounded, wing, noise3, smooth  # noqa: F401

GREEN = (0.047, 0.053, 0.035)  # soluk zeytin; FS 34031'in güneşte açılmış hâli


# --- Eski modelin içi ---
def interior(path, moves, front):
    """AssetStore modelinden pilot koltuklarını ve paneli alır. moves: [(kaynaktaki alt sınır, üst sınır, kayma, ölçek)]; ölçek sınırların ortasına göredir.
    front: yeni gövdenin kabuğu, camdan taşan siperlik yüzleri atılır."""
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    bpy.ops.file.make_paths_absolute()
    parts.clear()
    bones.clear()
    source = bpy.data.objects["Govde"]
    me = source.data
    names = [m.name if m else "" for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(source.matrix_world)
    group, seen, gone = {}, set(), []  # köşe -> hangi taşıma
    for v in bm.verts:  # birbirine bağlı parçalar
        if v in seen:
            continue
        stack, faces, low, high = [v], set(), [9e9] * 3, [-9e9] * 3
        seen.add(v)
        while stack:
            a = stack.pop()
            for k in range(3):
                low[k], high[k] = min(low[k], a.co[k]), max(high[k], a.co[k])
            faces.update(a.link_faces)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b)
                    stack.append(b)
        look = {names[f.material_index] for f in faces}
        own = next((i for i, m in enumerate(moves) if all(m[0][k] <= low[k] and high[k] <= m[1][k] for k in range(3))), None)
        for q in {q for f in faces for q in f.verts}:
            group[q] = own
        if own is None or look & {"M_Boya", "M_KanopiCam", "M_CamKenar", "M_Fitil", "M_KokpitGri", "M_YuvaKutu", "M_KirmiziIsik", "M_YesilIsik", "M_InisTakimi", "M_Anten"}:
            gone += list(faces)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    for v in bm.verts:
        low, high, move, size = moves[group[v]]
        middle = (Vector(low) + Vector(high)) / 2
        v.co = middle + (v.co - middle) * size + Vector(move)
    # Eski siperliğin köşeleri gerçek burnun camından dışarı taşar: taşan yüzler atılır
    skin, slot = front.skin(), names.index("M_KokpitSiyah")
    def outside(p):
        hit = skin.ray_cast(Vector((12, p.y, p.z)), Vector((-1, 0, 0)))[0]
        return hit is None or hit.x < p.x + 0.015
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == slot and any(outside(v.co) for v in f.verts)], context="FACES")
    mesh = bpy.data.meshes.new("ic")
    bm.to_mesh(mesh)
    bm.free()
    for m in me.materials:
        mesh.materials.append(m)
    o = bpy.data.objects.new("ic", mesh)
    for old in [x for x in bpy.data.objects if x != o]:
        bpy.data.objects.remove(old)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.material_slot_remove_unused()
    o.data.uv_layers[0].name = "UVMap"
    o["kendi_dokusu"] = 1
    used = {m.name for m in o.data.materials}
    for m in list(bpy.data.materials):
        if m.name not in used:
            bpy.data.materials.remove(m)
    parts.append((o, "Root"))
    return o


def relook(name, *values):
    """Malzemeyi yeniden kurar; eskisini kullanan parçalar yenisine geçer."""
    old = bpy.data.materials.get(name)
    if old:
        old.name = "eski"
    material(name, *values)
    if old:
        old.user_remap(bpy.data.materials[name])
        bpy.data.materials.remove(old)


def looks(paint):
    dark = tuple(0.62 * c for c in paint)
    for name, *values in (
            ("M_Boya", paint, 0.62), ("M_BoyaParca", paint, 0.62, 0.0, 1.0, (420, 0.00018)), ("M_BoyaKoyu", dark, 0.6, 0.0, 1.0, (420, 0.0002)),
            ("M_MatSiyah", (0.013, 0.013, 0.013), 0.72), ("M_KaucukSiyah", (0.02, 0.02, 0.019), 0.6), ("M_Celik", (0.20, 0.195, 0.185), 0.42, 0.9), ("M_Krom", (0.62, 0.62, 0.60), 0.12, 1.0), ("M_Civata", (0.16, 0.155, 0.14), 0.45, 0.9),
            ("M_Lastik", (0.018, 0.018, 0.018), 0.85, 0.0, 1.0, (500, 0.0003)), ("M_Jant", (0.10, 0.10, 0.075), 0.5), ("M_InisTakimi", (0.075, 0.073, 0.05), 0.5), ("M_RotorPali", (0.028, 0.0275, 0.022), 0.62, 0.0, 1.0, (260, 0.00025)),
            ("M_PervaneUc", (0.36, 0.26, 0.05), 0.55), ("M_RotorGobek", (0.085, 0.083, 0.075), 0.42, 0.75), ("M_KanopiCam", (0.05, 0.06, 0.055), 0.03, 0.0, 0.1), ("M_Cam", (0.05, 0.06, 0.055), 0.04, 0.0, 0.22),
            ("M_CamKenar", (0.040, 0.043, 0.040), 0.6), ("M_KokpitGri", (0.055, 0.06, 0.056), 0.75), ("M_EgzozMetal", (0.075, 0.062, 0.05), 0.55, 0.8), ("M_MotorIc", (0.018, 0.018, 0.018), 0.6), ("M_KirmiziIsik", (0.5, 0.02, 0.012), 0.15),
            ("M_YesilIsik", (0.01, 0.35, 0.06), 0.15), ("M_InisFari", (0.8, 0.8, 0.76), 0.08), ("M_BeyazIsik", (0.8, 0.8, 0.78), 0.10), ("M_KameraCam", (0.012, 0.02, 0.03), 0.04, 0.3), ("M_Kumas", (0.055, 0.07, 0.045), 0.95, 0.0, 1.0, (900, 0.0004)), ("M_Kablo", (0.015, 0.015, 0.016), 0.55),
            ("M_FormasyonIsik", (0.35, 0.42, 0.16), 0.5)):
        relook(name, *values)


# --- Ortak parçalar ---
def aircraft_tyre(x, y, z, r, width, rim, bone, mirror=False, out=1):
    """Yivli uçak lastiği ve döküm jant; out: jantın süslü yüzünün yönü."""
    w, how = width / 2, dict(axis=(0, out, 0), bone=bone, mirror=mirror)
    line = [(r * rim, -w * 0.70), (r * (rim + 0.05), -w * 0.80), (r * 0.78, -w), (r * 0.90, -w * 0.94), (r * 0.965, -w * 0.76)]
    for g in (-0.5, -0.17, 0.17, 0.5):  # dört yiv
        line += [(r * (1 - 0.02 * abs(g)), (g - 0.05) * w), (r * 0.972, (g - 0.03) * w), (r * 0.972, (g + 0.03) * w), (r * (1 - 0.02 * abs(g)), (g + 0.05) * w)]
    line += [(r * 0.965, w * 0.76), (r * 0.90, w * 0.94), (r * 0.78, w), (r * (rim + 0.05), w * 0.80), (r * rim, w * 0.70)]
    hoop(line, (x, y, z), "M_Lastik", sides=48, **how)
    lathe([(0, -w * 0.62), (r * rim * 0.9, -w * 0.66), (r * (rim + 0.03), -w * 0.78), (r * (rim + 0.03), -w * 0.70), (r * (rim + 0.03), w * 0.74), (r * (rim + 0.015), w * 0.80), (r * rim * 0.93, w * 0.70), (r * rim * 0.86, w * 0.40),
           (r * rim * 0.50, w * 0.34), (r * rim * 0.42, w * 0.52), (r * rim * 0.34, w * 0.66), (0, w * 0.68)], (x, y, z), "M_Jant", sides=40, **how)
    for k in range(9):
        a = 2 * math.pi * k / 9
        bolts([(x + r * rim * 0.68 * math.cos(a), y + out * w * 0.36, z + r * rim * 0.68 * math.sin(a))], r=0.011, axis=(0, out, 0), look="M_Civata", bone=bone, mirror=mirror)


def oleo(a, b, share, thick, thin, look="M_InisTakimi", bone="Root", mirror=False):
    """Yağlı amortisör: üstte kovan, altta krom mil."""
    a, b = Vector(a), Vector(b)
    m = a.lerp(b, share)
    way = (b - a).normalized()
    rod(a, m, thick, look, sides=20, bone=bone, mirror=mirror)
    lathe([(thick * 1.18, -0.05), (thick * 1.22, 0.0), (thick * 1.05, 0.012), (thin, 0.014)], m, look, axis=way, sides=20, bone=bone, mirror=mirror)
    rod(m, b, thin, "M_Krom", sides=16, bone=bone, mirror=mirror)


def troop_seat(x, y, z, face=1):
    """Borulu çerçeveye gerili bez koltuk; face 1 öne, -1 arkaya bakar."""
    s, w = face, 0.22
    sheet([(x - s * 0.20, z + 0.40), (x + s * 0.20, z + 0.43), (x + s * 0.20, z + 0.45), (x - s * 0.20, z + 0.42)], y - w, y + w, "y", "M_Kumas")
    sheet([(x - s * 0.20, z + 0.42), (x - s * 0.30, z + 1.12), (x - s * 0.32, z + 1.12), (x - s * 0.22, z + 0.42)], y - w, y + w, "y", "M_Kumas")
    for k in (-1, 1):
        pipe([(x + s * 0.21, y + k * w, z), (x + s * 0.21, y + k * w, z + 0.44), (x - s * 0.21, y + k * w, z + 0.41), (x - s * 0.33, y + k * w, z + 1.15)], 0.012, "M_MatSiyah", sides=6)
        pipe([(x - s * 0.05, y + k * 0.10, z + 0.45), (x - s * 0.20, y + k * 0.09, z + 0.62), (x - s * 0.285, y + k * 0.08, z + 1.10)], 0.018, "M_MatSiyah", sides=4)


def blade_antenna(tree, kind, a, b, side=1, h=0.16, chord=0.14, look="M_BoyaParca"):
    """Yüzeye dik duran levha anten."""
    at = drape(tree, kind, [(a, b)], side, 0.0, closed=False)
    if not at:
        return
    p, s = at[0], -1 if kind == "alt" else 1
    wing([(p + Vector((chord / 2, 0, -0.02 * s)), p + Vector((-chord / 2, 0, -0.02 * s)), 0.14, (0, 1, 0)), (p + Vector((chord * 0.1, 0, h * s)), p + Vector((-chord * 0.55, 0, h * s)), 0.12, (0, 1, 0))], look, points=7)


def handle(tree, kind, a, b, side=1, r=0.007, high=0.035, look="M_BoyaParca"):
    """Tutamak: yüzeyden kalkık boru."""
    ends = drape(tree, kind, [a, b], side, 0.0, closed=False, step=9)
    up = drape(tree, kind, [a, b], side, high, closed=False, step=9)
    if len(ends) == 2:
        pipe([ends[0], up[0].lerp(up[1], 0.03), up[1].lerp(up[0], 0.03), ends[1]], r, look, sides=6)


# --- Kabuk ve pencereler ---
def opening(kind, outline, low, high, twin=True, glass="M_KanopiCam", bead=0.008):
    """Pencere: kabuk.prism'in bakışı ve çizgisi, kesicinin derinliği; twin: öteki yanda eşi de var."""
    return {"kind": kind, "outline": outline, "low": low, "high": high, "twin": twin, "glass": glass, "bead": bead}


def cutter(o):
    if o["twin"]:
        return both(o["kind"], o["outline"], o["low"], o["high"])
    return [prism(o["kind"], o["outline"], o["low"], o["high"])]


def carve(shell, inner, frames, looks):
    """Kabuğun içini oyar ve pencereleri keser. looks: dış yüz, iç kaplama, pencerenin kalınlığı."""
    for o, name in zip((shell, inner, frames), looks):
        o.data.materials.clear()
        o.data.materials.append(bpy.data.materials[name])
    boolean(shell, inner)
    boolean(shell, frames)
    kind = [looks.index(shell.data.materials[p.material_index].name) for p in shell.data.polygons]
    dress(shell, (looks, lambda p: kind[p.index]))


def cabin_shell(body, openings, x0, x1, inset=0.05, floor=None, lining="M_KokpitGri", look="M_Boya", gap=0.012, coarse=1):
    """Gövde kabuğu: içi x0..x1 arasında oyulur, pencereler kesilir, camları ve fitilleri takılır. coarse: iç yüzey bu kadar seyrek.
    Işın ağacını döndürür."""
    shell = add(body.mesh(), None)
    inner = body.mesh(inset, x0=x0, x1=x1, count=body.count // coarse if coarse > 1 else None, skip=coarse)
    bmesh.ops.recalc_face_normals(inner, faces=inner.faces)
    inner, frames = add(inner, None), merged([m for o in openings for m in cutter(o)])
    skin = body.skin()
    carve(shell, inner, frames, [look, lining, "M_CamKenar"])
    for name in sorted({o["glass"] for o in openings if o["glass"]}):
        dress(pane(body.mesh(gap), body.mesh(gap + 0.007), [m for o in openings if o["glass"] == name for m in cutter(o)]), name)
    for o in openings:
        for s in (1, -1) if o["twin"] else (1,):
            if o["bead"]:
                line = drape(skin, o["kind"], o["outline"], s, 0.002)
                if len(line) > 5:
                    bead(line, o["bead"], "M_CamKenar", sides=6)
    if floor is not None:
        slab = add(body.mesh(inset + 0.004, x0=x0 + 0.01, x1=x1 - 0.01), None)
        boolean(slab, add(bicim_box(x0 - 1, x1 + 1, -4, 4, -2, floor), None), "INTERSECT")
        if len(slab.data.polygons):
            dress(slab, lining)
    return skin


def bicim_box(x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
    return bm


def mirrored(points):
    return [Vector((p.x, -p.y, p.z)) for p in points]


def circle(a, b, r, n=28):
    return [(a + r * math.cos(t), b + r * math.sin(t)) for t in (2 * math.pi * k / n for k in range(n))]


def rect(x0, x1, z0, z1, r=0.03):
    return rounded([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], r)


# --- Rotorlar ---
def spread(rows, band):
    """Boya kuşağının sınırlarına kesit ekler."""
    r = np.array([q[0] for q in rows], float)
    more = [tuple(float(np.interp(b, r, [q[k] for q in rows])) for k in range(len(rows[0]))) for b in band if np.abs(r - b).min() > 0.004]
    return sorted([tuple(q) for q in rows] + more)


def painted_blade(spots, radii, band, bone, move=None, look="M_RotorPali", tip="M_PervaneUc", points=12):
    """Palı renk kuşağına göre böler; move dönüşümü yüzeye uygulanır."""
    cut = [0] + [min(range(len(radii)), key=lambda i: abs(radii[i] - b)) for b in band] + [len(radii) - 1]
    for i, (a, b) in enumerate(zip(cut, cut[1:])):
        if b > a:
            o = wing(spots[a:b + 1], tip if i % 2 else look, bone=bone, points=points, close=0.004)
            if move:
                o.data.transform(move)


def main_blades(at, n, rows, twist, droop, bone="Rotor", way=1, phase=0.0, hinge=0.5, band=(), look="M_RotorPali", tip="M_PervaneUc", points=12):
    """n palı kurar ve her kol için (sıra, göbek ayarı, pal ayarı) verir; göbeğin parçaları bu ayarlarla kolun kendi ekseninde (x dışarı) çizilir.
    rows: (yarıçap, eksenin önü, arkası, kalınlık oranı); way 1 üstten bakınca saat yönünün tersi. twist derece, droop metre döndürür."""
    rows, own = spread(rows, band), []
    for k in range(n):
        turn = Matrix.Translation(at) @ Matrix.Rotation(phase + 2 * math.pi * k / n, 4, "Z") @ Matrix.Diagonal((1, way, 1, 1))
        pal = f"Pal{bone}_{k + 1}" if bone != "Rotor" else f"Pal_{k + 1}"
        bones[pal] = (bone, tuple(turn @ Vector((hinge, 0, 0))))
        spots = []
        for r, fore, aft, thick in rows:
            a, z = math.radians(twist(r)), droop(r)
            c, s = math.cos(a), math.sin(a)
            spots.append((turn @ Vector((r, fore * c, z + fore * s)), turn @ Vector((r, -aft * c, z - aft * s)), thick, turn.to_3x3() @ Vector((0, -s, c))))
        painted_blade(spots, [q[0] for q in rows], band, pal, None, look, tip, points)
        own.append((k, dict(move=turn, bone=bone), dict(move=turn, bone=pal)))
    return own


def rotor_bones(at, name="Rotor"):
    bones[name + "Pitch"], bones[name + "Roll"], bones[name] = ("Root", tuple(at)), (name + "Pitch", tuple(at)), (name + "Roll", tuple(at))


def tail_blades(at, out, angles, rows, twist, band=(), sense=1, bone="TailRotor", offsets=None, points=10, look="M_RotorPali"):
    """Yana bakan rotor. out dışarı bakan birim yön; angles derece. Her pal için (kol yönü, veter yönü, taban) verir."""
    out = Vector(out).normalized()
    fore = Vector((1, 0, 0))
    up = fore.cross(out) if fore.cross(out).z > 0 else -fore.cross(out)
    rows, found = spread(rows, band), []
    for k, deg in enumerate(angles):
        a = math.radians(deg)
        e, t = fore * math.cos(a) + up * math.sin(a), (up * math.cos(a) - fore * math.sin(a)) * sense
        base = Vector(at) + out * (offsets[k] if offsets else 0)
        spots = []
        for r, ahead, aft, thick in rows:
            w = math.radians(twist(r))
            d = t * math.cos(w) + out * math.sin(w)
            spots.append((base + e * r + d * ahead, base + e * r - d * aft, thick, out * math.cos(w) - t * math.sin(w)))
        painted_blade(spots, [q[0] for q in rows], band, bone, None, look, points=points)
        found.append((e, t, base))
    return found


def frame(e, t, out, at):
    """Kolun kendi eksen takımı: x kol, y veter, z dışarı."""
    return Matrix((*(tuple(v) + (w,) for v, w in zip(zip(e, t, out), at)), (0, 0, 0, 1)))


# --- Işıklar ve küçük parçalar ---
def side_lights(x, y, z, r=0.045):
    """Solda kırmızı, sağda yeşil seyir ışığı."""
    for look, s in (("M_KirmiziIsik", 1), ("M_YesilIsik", -1)):
        lathe([(0.0, 1.1 * r), (0.67 * r, r), (r, 0.45 * r), (1.05 * r, 0.0), (0, 0.0)], (x, s * y, z), look, axis=(0, s, 0), sides=16)
        lathe([(1.4 * r, -0.3 * r), (1.4 * r, 0.18 * r), (1.1 * r, 0.27 * r)], (x, s * y, z), "M_BoyaKoyu", axis=(0, s, 0), sides=20)


def beacon(at, up=1, r=0.036):
    lathe([(1.5 * r, -0.5 * r), (1.4 * r, 0.8 * r), (r, r)], at, "M_BoyaKoyu", axis=(0, 0, up), sides=16)
    lathe([(r, 0.8 * r), (0.95 * r, 2.2 * r), (0.55 * r, 2.9 * r), (0, 3.0 * r)], at, "M_KirmiziIsik", axis=(0, 0, up), sides=16)


def tail_light(at, r=0.026):
    """Kuyruktaki beyaz seyir ışığı; arkaya bakar."""
    lathe([(1.35 * r, -1.2 * r), (1.35 * r, 0.2 * r), (1.05 * r, 0.35 * r)], at, "M_BoyaKoyu", axis=(-1, 0, 0), sides=18)
    lathe([(r, 0.2 * r), (0.8 * r, 0.8 * r), (0, 1.15 * r)], at, "M_BeyazIsik", axis=(-1, 0, 0), sides=16)


def search_light(at, axis, r=0.10, bone="Root"):
    lathe([(r, -0.3 * r), (r, 0.12 * r), (0.86 * r, 0.17 * r), (0.84 * r, 0.05 * r), (0, 0.05 * r)], at, "M_BoyaParca", axis=axis, sides=28, bone=bone)
    lathe([(0.83 * r, 0.08 * r), (0.6 * r, 0.17 * r), (0, 0.21 * r)], at, "M_InisFari", axis=axis, sides=24, bone=bone)


def louvres(tree, kind, x0, x1, z0, z1, n, side=1, r=0.0085, look="M_MatSiyah"):
    for k in range(n):
        z = z0 + (z1 - z0) * (k + 0.5) / n
        line = drape(tree, kind, [(x0, z), (x1, z)], side, 0.004, closed=False, step=0.12)
        if len(line) > 1:
            bead(line, r, look, sides=4)


def wiper(tree, root, elbow, low, high, side=1):
    """Silecek: kol ve lastik; noktalar önden bakışta (y, z)."""
    arm = drape(tree, "on", [root, elbow], side, 0.030, closed=False, step=0.08)
    if len(arm) > 1:
        bead(arm, 0.007, "M_MatSiyah", sides=5)
        lathe([(0.024, -0.03), (0.024, 0.02), (0.014, 0.03), (0, 0.03)], arm[0], "M_MatSiyah", axis=(0.6, 0, 0.8), sides=12)
    rubber = drape(tree, "on", [low, high], side, 0.013, closed=False, step=0.06)
    if len(rubber) > 1:
        bead(rubber, 0.008, "M_KaucukSiyah", sides=5)


def turret(x, y, z, r=0.115, drop=0.14):
    """Altta duran kameralı küre: Turret döner, TurretEl eğilir."""
    bones["Turret"], bones["TurretEl"] = ("Root", (x, y, z)), ("Turret", (x, y, z - drop))
    lathe([(0.88 * r, 0.10), (1.1 * r, 0.06), (1.1 * r, -0.02), (0.88 * r, -0.045)], (x, y, z), "M_BoyaKoyu", sides=28, bone="Turret")
    for s in (1, -1):
        box(x - 0.45 * r, x + 0.45 * r, y + s * 1.12 * r - 0.013, y + s * 1.12 * r + 0.013, z - drop - 0.35 * r, z - 0.01, "M_BoyaKoyu", bevel=0.01, bone="Turret")
    at = (x, y, z - drop)
    lathe([(0.0, -r), (0.45 * r, -0.92 * r), (0.8 * r, -0.63 * r), (r, -0.18 * r), (r, 0.26 * r), (0.8 * r, 0.65 * r), (0.45 * r, 0.92 * r), (0, r)], at, "M_BoyaKoyu", axis=(0, 1, 0), sides=28, bone="TurretEl")
    for dy, w in ((0.32 * r, 0.40 * r), (-0.45 * r, 0.24 * r)):
        lathe([(w, 0.0), (w, 0.14 * r), (0, 0.16 * r)], (x + 0.9 * r, y + dy, z - drop + 0.05 * r), "M_KameraCam", axis=(1, 0, 0), sides=20, bone="TurretEl")


# --- Boya ---
def pack(islands, wide, tall, gap=8):
    """Adaları raflara dizer; sığan en büyük ölçeği (metrede piksel) ve yerleri döndürür."""
    order = sorted(islands, key=lambda i: -(i[4][1] - i[4][0]))
    for scale in range(520, 100, -4):
        x = y = shelf = 0
        at = {}
        for name, _, _, a, b, *_ in order:
            w, h = int((a[1] - a[0]) * scale) + gap, int((b[1] - b[0]) * scale) + gap
            if x + w > wide:
                x, y, shelf = 0, y + shelf, 0
            if w > wide or y + h > tall:
                break
            at[name], x, shelf = (x // 2 * 2, y // 2 * 2), x + w, max(shelf, h)
        if len(at) == len(islands):
            return scale, at
    raise ValueError("adalar sığmıyor")


def seen_surface():
    """Boyanın gördüğü yüzey: boyalı parçalar ve camlar (ışın açık pencereden karşı duvara geçmesin)."""
    bm = bmesh.new()
    for o, _ in parts:
        slots = {i for i, m in enumerate(o.data.materials) if m and m.name in ("M_Boya", "M_KanopiCam", "M_Cam")}
        if slots and not o.get("kendi_dokusu"):
            part = bmesh.new()
            part.from_mesh(o.data)
            bmesh.ops.delete(part, geom=[f for f in part.faces if f.material_index not in slots], context="FACES")
            data = bpy.data.meshes.new("gecici")
            part.to_mesh(data)
            part.free()
            bm.from_mesh(data)
            bpy.data.meshes.remove(data)
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    return tree


def paint(folder, name, islands, spec, seed=1, wide=8192, tall=8192):
    """Boya dokusunu üretir ve M_Boya'ya bağlar. islands: (ad, bakış, eksenler, yatay sınır, düşey sınır, ters, çizim işlevi); işlev (tuval, yan) alır,
    isterse ton listesi döndürür. yan: 1 sol, 0 ötekiler."""
    scale, at = pack(islands, wide, tall)
    atlas = Atlas(wide, scale, [Island(n, v, axes, a, b, at[n], flip) for n, v, axes, a, b, flip, _ in islands], tall)
    tree, jobs = seen_surface(), {}
    for n, *_, draw in islands:
        c = Canvas(atlas.islands[n], scale)
        jobs[n] = (c, draw(c, 1 if n == "sol" else 0) or [])
    with ThreadPoolExecutor(3) as pool:  # bpy yalnız yukarıda, iş parçacıkları yalnız sayı işler
        waits = {n: pool.submit(atlas.finish, c, tree, {**spec, "tints": tints}, seed) for n, (c, tints) in jobs.items()}
        out = {n: w.result() for n, w in waits.items()}
    paths = atlas.save(os.path.join(folder, "textures"), name, out)
    bpy.data.materials["M_Boya"].name = "eski_boya"
    fresh = kabuk.textured("M_Boya", paths)
    for o, _ in parts:
        for k, m in enumerate(o.data.materials):
            if m and m.name == "eski_boya":
                o.data.materials[k] = fresh
    bpy.data.materials.remove(bpy.data.materials["eski_boya"])
    print(f"BOYA {name}: metrede {scale} piksel")
    return atlas


class Lines:
    """Bir gövdenin yan görünüşünde çerçeve, kiriş ve ek çizgileri. v: altta 0, üstte 1."""

    def __init__(self, body):
        self.body = body

    def level(self, x, v):
        low, high = self.body.at(x)[:2]
        return low + (high - low) * v

    def line(self, x0, x1, v, n=14):
        return [(x0 + (x1 - x0) * k / n, self.level(x0 + (x1 - x0) * k / n, v)) for k in range(n + 1)]

    def frames(self, c, xs, v0=0.02, v1=0.97, pitch=0.028, double=False, seam=0):
        """seam: her kaçıncı çerçevede sac eki var."""
        for k, x in enumerate(xs):
            z = [(x, self.level(x, v)) for v in (v0, (v0 + v1) / 2, v1)]
            c.rivets(z, pitch, off=0.011)
            joint = seam and k % seam == 0
            if double or joint:
                c.rivets(z, pitch, off=-0.011)
            if joint:
                c.groove(z, 0.0035, 1.5)

    def stringers(self, c, x0, x1, vs, pitch=0.028, seams=()):
        for v in vs:
            c.rivets(self.line(x0, x1, v), pitch)
        for v in seams:
            c.groove(self.line(x0, x1, v), 0.0034, 1.4)

    def tones(self, xs, vs, seed, amount=0.12):
        """Komşu saclar aynı günün boyası değildir."""
        rng = np.random.default_rng(seed)
        return [([(a, self.level(a, v0)), (b, self.level(b, v0)), (b, self.level(b, v1)), (a, self.level(a, v1))], 1 + amount * rng.uniform(-1, 1)) for a, b in zip(xs, xs[1:]) for v0, v1 in zip(vs, vs[1:])]


def door(c, o, plate=1.3, gap=0.007, depth=2.6):
    c.plate(o, plate)
    c.groove(o, gap, depth, True)


def hatch(c, x, z, w, h, r=0.025):
    """Vidalı kapak."""
    o = rect(x - w / 2, x + w / 2, z - h / 2, z + h / 2, r)
    c.plate(o, 0.9)
    c.groove(o, 0.004, 1.6, True)
    c.rivets([(x + (p[0] - x) * (1 - 0.034 / w), z + (p[1] - z) * (1 - 0.034 / h)) for p in o], 0.04, 0.004, 0.35, True)


def port(c, x, z, r):
    """Yuvarlak ağız: yakıt, basınçlı ikmal."""
    o = circle(x, z, r)
    c.plate(o, 1.2)
    c.groove(o, 0.005, 2.0, True)
    c.rivets(circle(x, z, 1.35 * r), 0.03, 0.0035, 0.4, True)


def framed(c, outlines, grow=0.045, pitch=0.045):
    """Pencerelerin çevresindeki perçin sırası."""
    for o in outlines:
        m = [sum(p[k] for p in o) / len(o) for k in (0, 1)]
        half = [max(abs(p[k] - m[k]) for p in o) for k in (0, 1)]
        c.rivets([(m[0] + (p[0] - m[0]) * (1 + grow / half[0]), m[1] + (p[1] - m[1]) * (1 + grow / half[1])) for p in o], pitch, 0.0042, 0.45, True)


BLACK, WHITE, RED = (0.010, 0.010, 0.010), (0.55, 0.55, 0.53), (0.42, 0.012, 0.014)
AMBER = (0.45, 0.30, 0.03)


# --- İşaretler ---
def flag(c, x, z, h, red, white):
    """Türk bayrağı (2:3); ay ve yıldız yasadaki oranlarla, uçkurluk burun tarafında."""
    w, s = 1.5 * h, 1 if c.i.name == "sol" else -1
    c.fill([(x - w / 2, z - h / 2), (x + w / 2, z - h / 2), (x + w / 2, z + h / 2), (x - w / 2, z + h / 2)], red, 0.95)
    # Uçkurluk bayrağın önündedir (burun): sol yanda resmin solu, sağ yanda sağı
    at = lambda u: x + w / 2 - u * h
    where = c.window([(x - w / 2, z - h / 2), (x + w / 2, z + h / 2)], 2)
    yy, xx = np.mgrid[where[0], where[1]].astype(np.float32) + 0.5
    d = lambda u, r: r * h - np.hypot(xx - c.px(at(u), z)[0], yy - c.px(at(u), z)[1]) / c.s
    edge = lambda q: np.clip(q * c.s + 0.5, 0, 1)
    c.paint(edge(d(0.5, 0.25)) * (1 - edge(d(0.5625, 0.2))), where, white, 0.95)
    star = []
    for k in range(10):
        a, r = math.pi + math.pi * k / 5, (0.125 if k % 2 == 0 else 0.0478) * h
        star.append((at(0.5 - 0.25 + 1 / 3 + 0.125 + 0.2167 * 0.0) - r * math.cos(a) * -1, z + r * math.sin(a)))
    c.fill(star, white, 0.95)


def roundel(c, x, z, r, red, white):
    ring = lambda q: [(x + q * math.cos(a), z + q * math.sin(a)) for a in (2 * math.pi * k / 48 for k in range(48))]
    for q, ink in ((r, red), (0.74 * r, white), (0.42 * r, red)):
        c.fill(ring(q), ink, 0.92)


# --- Kayıt ---
def split_looks(me):
    """İki malzemenin birleştiği kenar keskindir: ışık pencerenin kalınlığından iç kaplamaya yumuşamaz."""
    if len(me.materials) < 2:
        return
    edge, look, count = np.empty(len(me.loops), int), np.empty(len(me.polygons), int), np.empty(len(me.polygons), int)
    me.loops.foreach_get("edge_index", edge)
    me.polygons.foreach_get("material_index", look)
    me.polygons.foreach_get("loop_total", count)
    low, high, own = np.full(len(me.edges), 999), np.full(len(me.edges), -1), np.repeat(look, count)
    np.minimum.at(low, edge, own)
    np.maximum.at(high, edge, own)
    mark = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    sharp = np.empty(len(me.edges), bool)
    mark.data.foreach_get("value", sharp)
    mark.data.foreach_set("value", sharp | (low < high))


def skeleton(name, tilt=None):
    """Kemik tablosundan iskeleti kurar."""
    scene = bpy.context.scene
    if tilt:
        for b, (parent, at) in list(bones.items()):
            if not b.startswith(tilt[1]):
                bones[b] = (parent, tuple(tilt[0] @ Vector(at)))
    rig = bpy.data.objects.new("Armature", bpy.data.armatures.new(name + "_Rig"))
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    root = rig.data.edit_bones.new("Root")
    root.head, root.tail = (0, 0, 0), (0, 0.4, 0)
    for bone_name, (parent, at) in bones.items():
        bone = rig.data.edit_bones.new(bone_name)
        bone.head, bone.tail = at, Vector(at) + Vector((0, 0.15, 0))
        bone.parent = rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def save(name, out, draft, painted, tilt=None):
    """tilt: (dönüşüm, dönüşmeyen kemikler); gövde kendi ekseninde çizilir, yerde burnu yukarı durur. Parçaları tek iskeletli modelde birleştirir. bicim.save'den farkı: boyanın ve eski göstergelerin doku yerleri korunur."""
    scene = bpy.context.scene
    kept = {id(o) for o, _ in parts}
    for o in [o for o in scene.objects if o.type == "MESH" and id(o) not in kept]:
        bpy.data.objects.remove(o)
    rig = skeleton(name, tilt)
    bpy.ops.object.select_all(action="DESELECT")
    for o, bone in parts:
        me = o.data
        o.vertex_groups.clear()
        o.vertex_groups.new(name=bone).add(range(len(me.vertices)), 1.0, "REPLACE")
        if not o.get("kendi_dokusu"):
            layer = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
            co = np.array([v.co[:] for v in me.vertices])
            for p in me.polygons:  # küp izdüşümü, bir metre bir doku karesi
                k = max(range(3), key=lambda i: abs(p.normal[i]))
                a, b = [i for i in range(3) if i != k]
                for i, v in zip(p.loop_indices, p.vertices):
                    layer.data[i].uv = (co[v, a], co[v, b])
            slot = next((i for i, m in enumerate(me.materials) if m.name == "M_Boya"), None)
            if painted and slot is not None:
                painted.unwrap(o, slot, {0: None, 1: "stab", 2: "kanat", 3: "dik"})
        if tilt and not bone.startswith(tilt[1]):
            me.transform(tilt[0])
        for p in me.polygons:
            p.use_smooth = True
        if not o.get("kendi_dokusu"):
            me.set_sharp_from_angle(angle=math.radians(32))
            split_looks(me)
        o.select_set(True)
    body = parts[0][0]
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = body.data.name = name
    m = body.modifiers.new("normal", "WEIGHTED_NORMAL")
    m.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier="normal")
    bpy.ops.object.material_slot_remove_unused()
    body.parent = rig
    body.modifiers.new("Armature", "ARMATURE").object = rig
    os.makedirs(os.path.join(out, "FBX"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + ".blend"), copy=True)
    body.data.calc_loop_triangles()
    count = {}
    for t in body.data.loop_triangles:
        look = body.data.materials[t.material_index].name
        count[look] = count.get(look, 0) + 1
    if draft:
        return count
    scene.unit_settings.scale_length = 0.01
    for data in (rig.data, body.data):
        data.transform(Matrix.Scale(100, 4))
    rig.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, "FBX", f"SK_{name}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE", use_mesh_modifiers=False)
    return count
