# Betikle üretilen araçların biçim araçları (Blender): levha, dışbükey gövde, tekerlek, palet, kabin ve kayıt.
# Eksenler Blender'ınki: x ileri, y sol, z yukarı, metre; başlangıç noktası ön tekerleğin altındaki yer.
# mirror=True parçayı sağa da kurar; kemik ve malzeme adlarının sonundaki L orada R olur.
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

parts = []   # (nesne, kemik); kemik None ise ağırlıklar nesnededir
bones = {}   # ad: (üst kemik, yer)


def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts.clear()
    bones.clear()


def material(name, color, rough=0.5, metal=0.0, alpha=1.0, grain=None, shine=0.5):
    """grain: (metre başına nokta, derinlik m) yüzey pürüzü; malzeme_oku.py okur."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value, shader.inputs["Metallic"].default_value, shader.inputs["Alpha"].default_value = rough, metal, alpha
    shader.inputs["Specular IOR Level"].default_value = shine
    m.diffuse_color = (*color, 1)
    if grain:
        noise, bump = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
        noise.inputs["Scale"].default_value = grain[0]
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.0, grain[1]
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return m


def other(name):
    return name[:-1] + "R" if name and name.endswith("L") else name


def add(bm, look, bone="Root", bevel=0.0, segments=2, angle=22, mirror=False, move=None):
    """Biçimi temizler, kenarlarını kırar, nesne yapar."""
    if move is not None:
        bm.transform(move)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel:
        sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(angle)]
        bmesh.ops.bevel(bm, geom=sharp, offset=bevel, segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)
    made = []
    for side in (1, -1) if mirror else (1,):
        copy = bm.copy()
        if side < 0:
            copy.transform(Matrix.Diagonal((1, -1, 1, 1)))
            bmesh.ops.reverse_faces(copy, faces=copy.faces)
        slot, joint = (look, bone) if side > 0 else (other(look), other(bone))
        mesh = bpy.data.meshes.new("parca")
        copy.to_mesh(mesh)
        copy.free()
        o = bpy.data.objects.new("parca", mesh)
        bpy.context.scene.collection.objects.link(o)
        if slot:
            mesh.materials.append(bpy.data.materials[slot])
            parts.append((o, joint))
        made.append(o)
    bm.free()
    return made[0]


# --- Temel biçimler ---
def hull(points, look, sym=True, **how):
    """Köşelerin dışbükey örtüsü; sym köşeleri iki yana da koyar."""
    bm = bmesh.new()
    seen = {tuple(round(c, 4) for c in q) for p in points for q in ((p, (p[0], -p[1], p[2])) if sym else (p,))}
    for p in seen:
        bm.verts.new(p)
    out = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({g for g in out["geom_interior"] + out["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.6), verts=bm.verts, edges=bm.edges)
    return add(bm, look, **how)


def sheet(outline, low, high, axis, look, **how):
    """Düz bir çizgiyi eksen boyunca kalınlaştırır: axis "y" ise çizgi (x, z), "z" ise (x, y), "x" ise (y, z)."""
    put = {"y": lambda a, b, t: (a, t, b), "z": lambda a, b, t: (a, b, t), "x": lambda a, b, t: (t, a, b)}[axis]
    bm = bmesh.new()
    rings = [[bm.verts.new(put(a, b, t)) for a, b in outline] for t in (low, high)]
    bm.faces.new(rings[0])
    bm.faces.new(rings[1])
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    return add(bm, look, **how)


def box(x0, x1, y0, y1, z0, z1, look, turn=None, **how):
    """turn: (derece, eksen) kutuyu kendi ortasında çevirir."""
    bm = bmesh.new()
    middle = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    rotate = Matrix.Rotation(math.radians(turn[0]), 4, turn[1]) if turn else Matrix.Identity(4)
    bmesh.ops.create_cube(bm, size=1, matrix=middle @ rotate @ Matrix.Diagonal((abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), 1)))
    return add(bm, look, **how)


def lathe(profile, at, look, axis=(0, 0, 1), sides=24, **how):
    """(yarıçap, eksen boyunca yer) çizgisini döndürür; uçlar kapanır."""
    bm = bmesh.new()
    turn = Matrix.Translation(at) @ Vector(axis).to_track_quat("Z", "Y").to_matrix().to_4x4()
    rings = []
    for r, h in profile:
        if r < 1e-5:
            rings.append([bm.verts.new(turn @ Vector((0, 0, h)))])
        else:
            rings.append([bm.verts.new(turn @ Vector((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), h))) for i in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            corner = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
            corner = list(dict.fromkeys(corner))
            if len(corner) > 2:
                bm.faces.new(corner)
    for ring in (rings[0], rings[-1]):
        if len(ring) > 1:
            bm.faces.new(ring)
    return add(bm, look, **how)


def rod(a, b, r, look, end=None, sides=12, **how):
    a, b = Vector(a), Vector(b)
    return lathe([(r, 0), (r if end is None else end, (b - a).length)], a, look, axis=b - a, sides=sides, **how)


def pipe(points, r, look, sides=8, **how):
    """Kırık çizgi boyunca boru: tutamak, korkuluk, halat."""
    points = [Vector(p) for p in points]
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(points):
        along = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        side = along.orthogonal().normalized() if not rings else (last - along * last.dot(along)).normalized()
        last, up = side, along.cross(side)
        rings.append([bm.verts.new(p + r * (math.cos(t) * side + math.sin(t) * up)) for t in (2 * math.pi * k / sides for k in range(sides))])
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return add(bm, look, **how)


# --- Kesme ---
def cut(o, tool, how="DIFFERENCE"):
    m = o.modifiers.new("b", "BOOLEAN")
    m.operation, m.object, m.solver, m.use_self = how, tool, "EXACT", True
    baked = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear()
    o.data = baked
    return o


def finish(o, look, bone="Root"):
    o.data.materials.clear()
    o.data.materials.append(bpy.data.materials[look])
    parts.append((o, bone))


def shrink(points, off):
    middle = [sum(p[i] for p in points) / len(points) for i in (0, 2)]
    return [(p[0] - math.copysign(off, p[0] - middle[0]), p[1] - math.copysign(off, p[1]) if abs(p[1]) > off else p[1], p[2] - math.copysign(off, p[2] - middle[1])) for p in points]


def cabin(points, windows, look="M_Boya", wall=0.06, glass=0.02, bevel=0.03, open_floor=None):
    """İçi boş kabin. windows: (biçim, sınırlar...) kesici listesi; "yan" = (x, z) çizgisi iki yanda, "on" = (y, z) çizgisi ve x aralığı."""
    shell = hull(points, None, bevel=bevel)
    room = hull(shrink(points, wall), None)
    tools = []
    for kind, outline, *span in windows:
        if kind == "yan":
            tools.append(sheet(outline, -3, 3, "y", None))
        else:
            for s in (1, -1):
                tools.append(sheet([(s * y, z) for y, z in outline][::s], *span, "x", None))
    cut(shell, room)
    if open_floor:
        tools.append(box(*open_floor, None))
    panes = hull(shrink(points, glass), None)
    cut(panes, hull(shrink(points, glass + 0.03), None))
    for i, tool in enumerate(tools):
        cut(shell, tool)
        if not (open_floor and i == len(tools) - 1):
            piece = panes.copy()
            piece.data = panes.data.copy()
            bpy.context.scene.collection.objects.link(piece)
            finish(cut(piece, tool, "INTERSECT"), "M_Cam")
    finish(shell, look)
    return shell


# --- Ayrıntılar ---
def hatch(x, y, z, r=0.28, look="M_Boya", bone="Root", handle=True, tilt=0, **how):
    move = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(tilt), 4, "Y")
    lathe([(r + 0.05, -0.05), (r + 0.05, 0.025), (r + 0.015, 0.03), (r + 0.012, 0.012), (r, 0.012), (r, 0.045), (r - 0.05, 0.06), (0, 0.062)], (0, 0, 0), look, bone=bone, sides=28, move=move, **how)
    box(-r - 0.1, -r + 0.06, -0.12, 0.12, 0, 0.07, look, bone=bone, bevel=0.012, move=move, **how)
    if handle:
        pipe([(0.06, -0.08, 0.055), (0.06, -0.08, 0.1), (0.06, 0.08, 0.1), (0.06, 0.08, 0.055)], 0.009, look, bone=bone, move=move, **how)


def periscope(x, y, z, yaw=0, w=0.09, bone="Root", h=0.09, **how):
    move = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    sheet([(-0.06, -0.04), (0.05, -0.04), (0.05, 0.02), (0.02, h), (-0.06, h)], -w, w, "y", "M_BoyaKoyu", bone=bone, bevel=0.008, move=move, **how)
    box(0.034, 0.045, -w * 0.82, w * 0.82, 0.015, h * 0.62, "M_Periskop", bone=bone, turn=(-20, "Y"), move=move, **how)


def smoke(x, y, z, yaw, count=4, rows=1, bone="Turret", r=0.042, length=0.2, rise=35, step=0.1, **how):
    """Sis havanı kümesi."""
    move = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(-rise), 4, "Y")
    for k in range(rows):
        for i in range(count):
            at = (0, (i - (count - 1) / 2) * step, k * step)
            lathe([(0, 0), (r, 0), (r, length), (r * 0.8, length), (r * 0.8, length - 0.03), (0, length - 0.03)], at, "M_BoyaKoyu", axis=(1, 0, 0), sides=12, bone=bone, move=move, **how)
    box(-0.03, 0.02, -count * step / 2 - 0.02, count * step / 2 + 0.02, -0.06, rows * step - 0.04, "M_Boya", bone=bone, bevel=0.01, move=move, **how)
    flat = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    box(-0.30, 0.0, -0.035, 0.035, -0.09, -0.03, "M_Boya", bone=bone, bevel=0.01, move=flat, **how)  # kuleye bağlayan kol


def machine_gun(x, y, z, bone="Turret", heavy=True, yaw=0, shield=False, ammo=True):
    """Ayaklı makineli tüfek: gövde, soğutma gömleği, namlu, şerit kutusu."""
    s, k = (1.0, 0.95) if heavy else (0.72, 0.6)
    move = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Diagonal((s, s, s, 1))
    how = dict(bone=bone, move=move)
    rod((0, 0, -0.28), (0, 0, -0.05), 0.03, "M_Silah", **how)
    box(-0.38, 0.22, -0.045, 0.045, -0.07, 0.07, "M_Silah", bevel=0.01, **how)
    rod((0.22, 0, 0.0), (0.48, 0, 0.0), 0.04, "M_Silah", **how)
    rod((0.48, 0, 0.0), (0.48 + k * 0.75, 0, 0.0), 0.019, "M_Silah", **how)
    rod((0.42 + k * 0.75, 0, 0.0), (0.5 + k * 0.75, 0, 0.0), 0.028, "M_Silah", **how)
    pipe([(-0.38, 0.05, 0.03), (-0.48, 0.09, 0.03), (-0.48, 0.09, -0.05)], 0.014, "M_Silah", mirror=False, **how)
    pipe([(-0.38, -0.05, 0.03), (-0.48, -0.09, 0.03), (-0.48, -0.09, -0.05)], 0.014, "M_Silah", **how)
    if ammo:
        box(-0.16, 0.12, 0.07, 0.24, -0.16, 0.06, "M_BoyaKoyu", bevel=0.01, **how)
    if shield:
        box(0.23, 0.245, -0.34, 0.34, -0.2, 0.3, "M_Boya", bevel=0.006, **how)


def antenna(x, y, z, height=2.2, bone="Turret"):
    lathe([(0.05, 0), (0.05, 0.05), (0.028, 0.07), (0.028, 0.24), (0.012, 0.26), (0.006, height), (0, height)], (x, y, z), "M_MatSiyah", bone=bone, sides=8)


def headlamp(x, y, z, r=0.075, housing=True, look="M_Mercek", **how):
    if housing:
        lathe([(0, -0.1), (r * 0.7, -0.09), (r * 1.18, -0.02), (r * 1.18, 0.012), (r, 0.012)], (x, y, z), "M_BoyaKoyu", axis=(1, 0, 0), sides=20, **how)
    lathe([(r, 0.0), (r * 0.8, 0.012), (0, 0.018)], (x, y, z), look, axis=(1, 0, 0), sides=20, **how)


def lamp(x, y, z, look, size=(0.02, 0.05, 0.035), **how):
    dx, dy, dz = size
    box(x - dx, x + dx, y - dy - 0.012, y + dy + 0.012, z - dz - 0.012, z + dz + 0.012, "M_MatSiyah", bevel=0.006, **how)
    sign = -1 if x < 0 else 1
    box(x + sign * (dx - 0.004), x + sign * (dx + 0.008), y - dy, y + dy, z - dz, z + dz, look, bevel=0.004, **how)


def lights(front, rear, housing=True, r=0.075, signal=0.13):
    """Far, sinyal, stop ve geri vites lambaları: front ve rear (x, y, z) sol taraftadır."""
    x, y, z = front
    headlamp(x, y, z, r, housing, mirror=True)
    lamp(x - 0.01, y + signal, z, "M_Sinyal", (0.02, 0.03, 0.045), mirror=True)
    lamp(x - 0.01, y - signal, z, "M_GunduzFari", (0.02, 0.028, 0.045), mirror=True)
    x, y, z = rear
    lamp(x, y, z, "M_StopIsik", (0.025, 0.06, 0.045), mirror=True)
    lamp(x, y, z + 0.115, "M_Sinyal", (0.025, 0.06, 0.03), mirror=True)
    lamp(x, y, z - 0.115, "M_GeriVites", (0.025, 0.06, 0.03), mirror=True)


def grille(x0, x1, y0, y1, z, count, look="M_Boya", along="x", height=0.05, **how):
    """Motor kaputundaki ızgara: çerçeve ve eğik kanatlar."""
    box(x0, x1, y0, y1, z - 0.02, z + 0.004, "M_MatSiyah", **how)
    t = 0.03
    for a in ((x0, x1, y0 - t, y0), (x0, x1, y1, y1 + t), (x0 - t, x0, y0 - t, y1 + t), (x1, x1 + t, y0 - t, y1 + t)):
        box(*a, z - 0.02, z + height, look, bevel=0.006, **how)
    for i in range(count):
        s = (i + 0.5) / count
        if along == "x":
            box(x0 + s * (x1 - x0) - 0.03, x0 + s * (x1 - x0) + 0.03, y0, y1, z + 0.016, z + 0.026, look, turn=(28, "Y"), **how)
        else:
            box(x0, x1, y0 + s * (y1 - y0) - 0.03, y0 + s * (y1 - y0) + 0.03, z + 0.016, z + 0.026, look, turn=(28, "X"), **how)


def rail(points, r=0.012, look="M_Boya", posts=0.0, **how):
    """Eşya sepeti veya tutamak borusu; posts > 0 ise köşelerden aşağı ayak iner."""
    pipe(points, r, look, **how)
    if posts:
        for p in points:
            rod((p[0], p[1], p[2] - posts), p, r, look, sides=8, **how)


def hook(x, y, z, look="M_Celik", **how):
    pipe([(x, y - 0.06, z), (x + 0.1, y - 0.06, z), (x + 0.15, y, z), (x + 0.1, y + 0.06, z), (x, y + 0.06, z)], 0.02, look, **how)


def bolts(points, r=0.014, axis=(0, 1, 0), look="M_Boya", depth=0.012, **how):
    for p in points:
        lathe([(r, 0), (r, depth), (r * 0.6, depth + 0.004), (0, depth + 0.004)], p, look, axis=axis, sides=6, **how)


def barrel(x0, x1, z, r, look="M_Boya", extractor=None, brake=None, sleeves=0, y=0.0, bone="Gun", tip=None):
    """Namlu: x0 kalkan, x1 ağız. extractor: (yer, boy, yarıçap); brake: ağız freni boyu; tip: uçtaki yarıçap."""
    tip = tip or r * 0.86
    at = lambda x: r + (tip - r) * (x - x0) / (x1 - x0)
    line = [(r * 1.0, 0)]
    for i in range(sleeves):  # ısı kılıfının kelepçeleri
        a = (x1 - x0) * (i + 1) / (sleeves + 1)
        line += [(at(x0 + a), a - 0.025), (at(x0 + a) + 0.01, a - 0.022), (at(x0 + a) + 0.01, a + 0.022), (at(x0 + a), a + 0.025)]
    line += [(tip, x1 - x0 - 0.0)]
    if extractor:
        a, length, big = extractor
        a -= x0
        line = [p for p in line if not a - 0.05 < p[1] < a + length + 0.05]
        line += [(at(x0 + a), a), (big, a + 0.07), (big, a + length - 0.1), (at(x0 + a + length), a + length)]
        line.sort(key=lambda p: p[1])
    line += [(tip * 0.62, x1 - x0), (tip * 0.62, x1 - x0 - 0.25), (0, x1 - x0 - 0.25)]
    lathe(line, (x0, y, z), look, axis=(1, 0, 0), sides=24, bone=bone)
    if brake:
        for i in range(2):
            a = x1 - brake + i * brake * 0.5
            lathe([(tip, 0), (tip * 1.75, 0.02), (tip * 1.75, brake * 0.3), (tip, brake * 0.34)], (a, y, z), "M_Celik", axis=(1, 0, 0), sides=20, bone=bone)
        lathe([(tip * 1.3, 0), (tip * 1.3, brake * 1.02), (tip * 0.7, brake * 1.02), (tip * 0.7, brake)], (x1 - brake, y, z), "M_Celik", axis=(1, 0, 0), sides=20, bone=bone)


# --- Yürüyen aksam ---
def road_wheel(x, y, z, r, width, bone, dual=True, holes=0, dish=0.05):
    """Yol tekerleği: lastik çember, çelik tabak, göbek. y ortasıdır; dual arada palet dişine boşluk bırakır."""
    gap = 0.05 if dual else 0
    each = (width - 2 * gap) / 2 if dual else width
    for s in ((1, -1) if dual else (0,)):
        inner = y + s * (gap + each / 2)
        lathe([(r * 0.84, -each / 2), (r * 0.985, -each / 2 + 0.004), (r, -each / 2 + 0.018), (r, each / 2 - 0.018), (r * 0.985, each / 2 - 0.004), (r * 0.84, each / 2)], (x, inner, z), "M_Lastik", axis=(0, 1, 0), sides=40, bone=bone, mirror=True)
        lathe([(0, each / 2 - dish), (r * 0.3, each / 2 - dish), (r * 0.42, each / 2 - dish * 0.3), (r * 0.6, each / 2 - dish), (r * 0.78, each / 2 - 0.02), (r * 0.85, each / 2 + 0.004), (r * 0.85, -each / 2 - 0.004),
               (r * 0.74, -each / 2 + 0.02), (r * 0.3, -each / 2 + dish), (0, -each / 2 + dish)], (x, inner, z), "M_Boya", axis=(0, 1, 0), sides=40, bone=bone, mirror=True)
    out = y + width / 2
    lathe([(r * 0.27, -dish), (r * 0.27, 0.0), (r * 0.2, 0.035), (0, 0.045)], (x, out, z), "M_Boya", axis=(0, 1, 0), sides=20, bone=bone, mirror=True)
    bolts([(x + r * 0.36 * math.cos(a), out - dish * 0.55, z + r * 0.36 * math.sin(a)) for a in (2 * math.pi * k / 10 for k in range(10))], bone=bone, mirror=True)
    for k in range(holes):
        a = 2 * math.pi * k / holes
        lathe([(r * 0.085, -0.004), (r * 0.085, 0.006), (0, 0.006)], (x + r * 0.62 * math.cos(a), out - dish + 0.002, z + r * 0.62 * math.sin(a)), "M_MatSiyah", axis=(0, 1, 0), sides=10, bone=bone, mirror=True)


def sprocket(x, y, z, r, width, bone, teeth=11):
    for s in (1, -1):
        at = y + s * width * 0.36
        bm = bmesh.new()
        ring = []
        for k in range(teeth * 4):
            a = 2 * math.pi * (k + 0.5) / (teeth * 4)
            rr = r * (1.0 if k % 4 in (1, 2) else 0.86)
            ring.append((x + rr * math.cos(a), z + rr * math.sin(a)))
        bm.free()
        sheet(ring, at - 0.02, at + 0.02, "y", "M_Celik", bone=bone, mirror=True)
    lathe([(0, width * 0.42), (r * 0.3, width * 0.42), (r * 0.38, width * 0.36), (r * 0.62, width * 0.38), (r * 0.7, width * 0.3), (r * 0.7, -width * 0.38), (0, -width * 0.38)], (x, y, z), "M_Boya", axis=(0, 1, 0), sides=32, bone=bone, mirror=True)
    bolts([(x + r * 0.52 * math.cos(a), y + width * 0.37, z + r * 0.52 * math.sin(a)) for a in (2 * math.pi * k / 12 for k in range(12))], bone=bone, mirror=True)


def convex(points):
    points = sorted(set(points))
    def chain(items):
        out = []
        for p in items:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return chain(points) + chain(reversed(points))


def track(circles, y, width, pitch, arms, sag=0.03, pad="cift", look="M_Palet", horn=0.09, reach=0.5):
    """Palet: baklalar tekerleklerin çevresine dizilir. Her noktanın bir sonraki baklaya olan yolu "adim_L/R" özniteliğine
    yazılır; kayıtta biçim hedefi olur ve paletin dönüşünü o çizer. arms: (kemik, x) altta paleti taşıyan tekerlekler. Baklanın adımını döndürür."""
    half = 0.028
    ring = convex([(round(x + (r + half) * math.cos(a), 5), round(z + (r + half) * math.sin(a), 5)) for x, z, r in circles for a in (2 * math.pi * k / 180 for k in range(180))])[::-1]  # saat yönü: altta geriye
    length = [0.0]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        length.append(length[-1] + math.dist(a, b))
    total = length[-1]
    top = max(z + r for _, z, r in circles)
    count = round(total / pitch)
    step = total / count

    def at(s):
        s %= total
        k = next(i for i in range(len(ring)) if length[i + 1] >= s - 1e-9)
        a, b = ring[k], ring[(k + 1) % len(ring)]
        u = (s - length[k]) / max(length[k + 1] - length[k], 1e-9)
        x, z = a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1])
        if length[k + 1] - length[k] > 0.4 and z > 0.35 * top:  # tekerlekler arasındaki üst kol biraz sarkar
            z -= sag * 4 * u * (1 - u)
        return Vector((x, 0, z))

    bm = bmesh.new()
    where = bm.verts.layers.float_vector.new("adim_L")
    frames = []
    for i in range(count):
        a, b = at(i * step - step / 2), at(i * step + step / 2)
        along = (b - a).normalized()
        out = Vector((along.z, 0, -along.x))  # dışa
        middle = (a + b) / 2
        out = -out if out.dot(middle - Vector((sum(c[0] for c in circles) / len(circles), 0, top / 2))) < 0 else out
        frames.append(Matrix((( along.x, 0, out.x, middle.x), (0, 1, 0, y), (along.z, 0, out.z, middle.z), (0, 0, 0, 1))))

    link = bmesh.new()  # bakla: u boyunca, y enine, v dışa
    looks = []

    def block(u0, u1, y0, y1, v0, v1, slot, taper=0.0):
        made = [link.verts.new((u, w, v)) for v, t in ((v0, 0), (v1, taper)) for u, w in ((u0 + t, y0 + t), (u1 - t, y0 + t), (u1 - t, y1 - t), (u0 + t, y1 - t))]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            link.faces.new([made[k] for k in f])
            looks.append(slot)

    p, w = step / 2, width / 2
    if pad == "cift":  # iki lastik pabuç, arada diş, uçlarda bağlantı parçası
        for s in (1, -1):
            block(-p * 0.86, p * 0.86, min(s * 0.05, s * w * 0.94), max(s * 0.05, s * w * 0.94), -0.022, 0.016, 0)
            block(-p * 0.74, p * 0.74, min(s * 0.08, s * w * 0.88), max(s * 0.08, s * w * 0.88), 0.016, 0.034, 1, 0.012)
            block(-p * 0.99, p * 0.42, min(s * w * 0.94, s * w), max(s * w * 0.94, s * w), -0.026, 0.024, 0, 0.004)
        block(-p * 0.5, p * 0.6, -0.05, 0.05, -0.022, 0.012, 0)
        block(-p * 0.36, p * 0.36, -0.032, 0.032, -horn, -0.02, 0)
    else:  # çelik tek parça, enine tırnaklı
        block(-p * 0.9, p * 0.9, -w, w, -0.02, 0.012, 0)
        block(-p * 0.3, p * 0.12, -w * 0.96, w * 0.96, 0.012, 0.034, 0, 0.01)
        for s in (1, -1):
            block(-p * 0.96, p * 0.96, min(s * w * 0.62, s * w * 0.9), max(s * w * 0.62, s * w * 0.9), -0.028, 0.02, 0, 0.004)
        block(-p * 0.36, p * 0.36, -0.03, 0.03, -horn, -0.02, 0)
    link.verts.index_update()
    first, last = max(x for _, x in arms), min(x for _, x in arms)
    order = sorted(arms, key=lambda a: a[1])
    weights = []
    for i, frame in enumerate(frames):
        later = frames[(i + 1) % count]
        made = []
        for v in link.verts:
            n = bm.verts.new(frame @ v.co)
            n[where] = later @ v.co - frame @ v.co
            made.append(n)
        for f, slot in zip(link.faces, looks):
            bm.faces.new([made[v.index] for v in f.verts]).material_index = slot
        x, z = frame.translation.x, frame.translation.z
        share = {}
        if z < 0.12 and last - reach < x < first + reach:
            if x >= first or x <= last:
                name, at_x = order[-1] if x >= first else order[0]
                share = {name: 1 - abs(x - at_x) / reach}
            else:
                k = next(k for k in range(len(order) - 1) if order[k + 1][1] >= x)
                u = (x - order[k][1]) / (order[k + 1][1] - order[k][1])
                share = {order[k][0]: 1 - u, order[k + 1][0]: u}
        weights.append(share)
    size = len(link.verts)
    link.free()
    for side in (1, -1):
        mesh = bpy.data.meshes.new("palet")
        copy = bm.copy()
        if side < 0:
            layer = copy.verts.layers.float_vector["adim_L"]
            swap = copy.verts.layers.float_vector.new("adim_R")
            layer = copy.verts.layers.float_vector["adim_L"]
            for v in copy.verts:
                v[swap] = v[layer]
            copy.verts.layers.float_vector.remove(layer)
            copy.transform(Matrix.Diagonal((1, -1, 1, 1)))
            bmesh.ops.reverse_faces(copy, faces=copy.faces)
        copy.to_mesh(mesh)
        copy.free()
        o = bpy.data.objects.new("palet", mesh)
        bpy.context.scene.collection.objects.link(o)
        for slot in (look, "M_Lastik"):
            mesh.materials.append(bpy.data.materials[slot])
        for i, share in enumerate(weights):
            for name, w in {**share, "Root": max(0.0, 1 - sum(share.values()))}.items():
                if w > 0.001:
                    name = name if side > 0 else other(name)
                    group = o.vertex_groups.get(name) or o.vertex_groups.new(name=name)
                    group.add(range(i * size, (i + 1) * size), w, "REPLACE")
        parts.append((o, None))
    bm.free()
    return step


def tyre(x, y, z, r, width, bone, rim=0.55, lugs=18, dish=0.06, look="M_Boya", mirror=True, blocks=True):
    """Arazi lastiği ve çelik jant; dış yüz +y. x, z merkezdir."""
    w = width / 2
    shoulder = r * 0.955 if blocks else r
    how = dict(axis=(0, 1, 0), bone=bone, mirror=mirror)
    lathe([(r * rim, -w * 0.72), (r * (rim + 0.06), -w * 0.86), (r * 0.8, -w), (r * 0.9, -w * 0.96), (shoulder, -w * 0.78), (shoulder, w * 0.78), (r * 0.9, w * 0.96), (r * 0.8, w), (r * (rim + 0.06), w * 0.86), (r * rim, w * 0.72)], (x, y, z), "M_Lastik", sides=40, **how)
    if blocks:
        bm = bmesh.new()
        for k in range(lugs):
            for s in (1, -1):
                a = 2 * math.pi * (k + (0.25 if s > 0 else -0.25)) / lugs
                size = 2 * math.pi * r / lugs * 0.52
                place = Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, "Y") @ Matrix.Translation((0, s * w * 0.47, r * 0.955)) @ Matrix.Rotation(math.radians(s * 24), 4, "Z") @ Matrix.Diagonal((size, w * 0.98, r * 0.09, 1))
                bmesh.ops.create_cube(bm, size=1, matrix=place)
        add(bm, "M_Lastik", bone=bone, mirror=mirror)
    lathe([(r * rim, -w * 0.7), (r * (rim + 0.035), w * 0.78), (r * (rim + 0.01), w * 0.8), (r * (rim - 0.05), w * 0.62), (r * (rim - 0.08), w * 0.62 - dish), (r * 0.34, w * 0.62 - dish * 0.4), (r * 0.24, w * 0.62), (r * 0.2, w * 0.86), (0, w * 0.9)], (x, y, z), look, sides=32, **how)
    bolts([(x + r * 0.4 * math.cos(a), y + w * 0.62 - dish * 0.75, z + r * 0.4 * math.sin(a)) for a in (2 * math.pi * k / 10 for k in range(10))], r=0.017, bone=bone, mirror=mirror)


def seat(x, y, z, look="M_Kumas"):
    """z oturma yüzeyinin yüksekliği."""
    box(x - 0.24, x + 0.24, y - 0.24, y + 0.24, z - 0.12, z, look, bevel=0.04, segments=3)
    box(x - 0.36, x - 0.24, y - 0.23, y + 0.23, z - 0.06, z + 0.58, look, turn=(-10, "Y"), bevel=0.04, segments=3)
    box(x - 0.2, x + 0.18, y - 0.16, y + 0.16, z - 0.34, z - 0.1, "M_MatSiyah", bevel=0.02)


def steering(x, y, z, r=0.22, tilt=40, bone="SteeringWheel"):
    """Direksiyon; ekseni yukarı ve geriye bakar."""
    axis = Vector((-math.sin(math.radians(tilt)), 0, math.cos(math.radians(tilt))))
    bones[bone] = ("Root", (x, y, z))
    side = Vector((0, 1, 0))
    up = axis.cross(side)
    pipe([Vector((x, y, z)) + r * (math.cos(t) * side + math.sin(t) * up) for t in (2 * math.pi * k / 28 for k in range(29))], 0.016, "M_MatSiyah", bone=bone)
    for t in (math.radians(90), math.radians(210), math.radians(330)):
        rod((x, y, z), Vector((x, y, z)) + r * (math.cos(t) * side + math.sin(t) * up), 0.012, "M_MatSiyah", sides=8, bone=bone)
    lathe([(0.05, -0.03), (0.05, 0.02), (0, 0.026)], (x, y, z), "M_MatSiyah", axis=axis, sides=20, bone=bone)
    rod((x, y, z), Vector((x, y, z)) - axis * 0.5, 0.025, "M_MatSiyah", sides=10)


# --- Kayıt ---
def save(name, out):
    """Parçaları tek iskeletli modele çevirir; .blend ve santimetre ölçekli FBX yazar."""
    scene = bpy.context.scene
    rig = bpy.data.objects.new("Armature", bpy.data.armatures.new(name + "_Rig"))  # Unreal bu adı kök kemik saymaz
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

    kept = {id(o) for o, _ in parts}
    for o in [o for o in scene.objects if o.type == "MESH" and id(o) not in kept]:
        bpy.data.objects.remove(o)  # kesiciler
    bpy.ops.object.select_all(action="DESELECT")
    for o, bone in parts:
        if bone:
            if bone != "Root" and bone not in bones:
                raise RuntimeError(f"{name}: '{bone}' kemiği tanımlanmamış")
            o.vertex_groups.clear()
            o.vertex_groups.new(name=bone).add(range(len(o.data.vertices)), 1.0, "REPLACE")
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.set_sharp_from_angle(angle=math.radians(30))
        o.select_set(True)
    body = parts[0][0]
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = body.data.name = name
    m = body.modifiers.new("normal", "WEIGHTED_NORMAL")
    m.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier="normal")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=1.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.material_slot_remove_unused()
    body.parent = rig
    body.modifiers.new("Armature", "ARMATURE").object = rig
    os.makedirs(os.path.join(out, "FBX"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + ".blend"), copy=True)

    # FBX kütüphanedekiler gibi santimetredir; metre yazılırsa kök kemiğin ölçeği 100 olur.
    scene.unit_settings.scale_length = 0.01
    for data in (rig.data, body.data):
        data.transform(Matrix.Scale(100, 4))
    for side in ("L", "R"):  # paletin bir bakla ilerlemiş biçimi
        steps = body.data.attributes.get("adim_" + side)
        if steps:
            if not body.data.shape_keys:
                body.shape_key_add(name="Basis", from_mix=False)
            key = body.shape_key_add(name="Palet_" + side, from_mix=False)
            for v, item in zip(key.data, steps.data):
                v.co = v.co + Vector(item.vector) * 100
    rig.select_set(True)
    body.select_set(True)
    # Biçim hedefleri yalnızca değiştiriciler uygulanmadan yazılır; ağırlıklı normaller zaten işlendi.
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, "FBX", f"SK_{name}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE", use_mesh_modifiers=False)
    body.data.calc_loop_triangles()
    return len(body.data.loop_triangles), len(body.data.materials), len(bones) + 1
