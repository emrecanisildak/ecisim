# Dört pervaneli iki küçük araç: Phantom 3 Advanced ve Mavic 3 Pro.
# Pervane yerleri ve ayak noktaları çekirdekteki tanımlarındandır (sim-core/data/entities, gear). Boy, en ve yükseklik üreticinin yayımladığı ölçüdür;
# kabuğun biçimi, kamera ve ayrıntılar göz kararıdır. Çizim desimetre ekseninde yapılır, sonunda metreye küçültülür; başlangıç aracın kendi başlangıcıdır.
import ucak_genel
from mathutils.bvhtree import BVHTree
from govde_ortak import relook
from ucak_genel import *  # noqa: F401,F403

UP = V(UP)
NODES = np.array([(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)])
EDGES = [(i, j) for i in range(8) for j in range(i + 1, 8) if np.abs(NODES[i] - NODES[j]).sum() == 1]


# --- Hacim alanı: p (N, 3), sonuç yüzeye uzaklık (içeride eksi) ---
def melt(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def egg(p, c, r):
    q = p - np.array(c)
    a, b = np.linalg.norm(q / r, axis=1), np.linalg.norm(q / np.square(r), axis=1)
    return a * (a - 1) / np.maximum(b, 1e-6)


def cone_(p, a, b, ra, rb, flat=1.0):
    """Uçları yuvarlak, incelen çubuk. flat: yüksekliğinin enine oranı."""
    k = np.array((1, 1, 1 / flat))
    q, a, b = p * k, np.array(a) * k, np.array(b) * k
    t = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return (np.linalg.norm(q - a - t[:, None] * (b - a), axis=1) - ra - (rb - ra) * t) * min(1, flat)


def brick(p, c, half_, r):
    q = np.abs(p - np.array(c)) - np.array(half_) + r
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(axis=1), 0) - r


def drum(p, c, r, z0, z1, e=.03):
    d = np.stack([np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]) - r + e, np.abs(p[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2 + e], 1)
    return np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(axis=1), 0) - e


def loft(p, rows, n=3.0):
    """rows: (x, alt, üst, yarı en) kesitlerinden gövde."""
    x, low, high, w = np.array(sorted(rows)).T
    at = lambda v: kabuk.pchip(x, v, np.clip(p[:, 0], x[0], x[-1]))
    a, b, c = at(low), at(high), np.maximum(at(w), .02)
    h = np.maximum((b - a) / 2, .02)
    d = (((np.abs(p[:, 1]) / c) ** n + (np.abs(p[:, 2] - (a + b) / 2) / h) ** n) ** (1 / n) - 1) * np.minimum(c, h)
    return np.maximum(d, np.maximum(x[0] - p[:, 0], p[:, 0] - x[-1]))


def grown(field, low, high, step, look, keep=.4):
    """Alanın sıfır yüzeyini ağa çevirir, noktalarını yüzeye oturtur, düz yerlerini seyreltir."""
    low = np.array(low, float)
    n = np.ceil((np.array(high) - low) / step).astype(int) + 1
    grid = np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing="ij"), -1).reshape(-1, 3)
    v = np.concatenate([field(low + step * part) for part in np.array_split(grid, max(1, len(grid) // 200000))]).reshape(n)
    inside = v < 0
    corner = np.stack([v[a:n[0] - 1 + a, b:n[1] - 1 + b, c:n[2] - 1 + c] for a, b, c in NODES], -1)
    count = (corner < 0).sum(-1)
    cells = np.argwhere((count > 0) & (count < 8))
    val = corner[tuple(cells.T)]
    total, hits = np.zeros((len(cells), 3)), np.zeros(len(cells))
    for i, j in EDGES:
        a, b = val[:, i], val[:, j]
        cross = (a < 0) != (b < 0)
        t = np.where(cross, a / np.where(cross, a - b, 1), 0)[:, None]
        total += np.where(cross[:, None], NODES[i] + t * (NODES[j] - NODES[i]), 0)
        hits += cross
    p = low + step * (cells + total / hits[:, None])
    e = step * .2
    for _ in range(3):
        d = field(p)
        g = np.stack([(field(p + e * axis) - field(p - e * axis)) / (2 * e) for axis in np.eye(3)], 1)
        move_ = -(d / np.maximum((g * g).sum(1), .05))[:, None] * g
        p += np.clip(move_, -.5 * step, .5 * step)
    index = np.full(np.array(n) - 1, -1)
    index[tuple(cells.T)] = np.arange(len(cells))
    faces = []
    for k in range(3):
        i, j = [m for m in range(3) if m != k]
        a, b = [slice(None)] * 3, [slice(None)] * 3
        a[k], b[k] = slice(0, -1), slice(1, None)
        turned = np.argwhere(inside[tuple(a)] != inside[tuple(b)])
        turned = turned[(turned[:, i] > 0) & (turned[:, j] > 0) & (turned[:, i] < n[i] - 1) & (turned[:, j] < n[j] - 1)]
        q = []
        for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
            c = turned.copy()
            c[:, i] -= di
            c[:, j] -= dj
            q.append(index[tuple(c.T)])
        faces.append(np.stack(q, 1))
    faces = np.concatenate(faces)
    mesh = bpy.data.meshes.new("kabuk")
    mesh.from_pydata(p.tolist(), [], faces[(faces >= 0).all(1)].tolist())
    o = bpy.data.objects.new("kabuk", mesh)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("seyrelt", "DECIMATE")
    m.ratio, m.use_symmetry, m.symmetry_axis = keep, True, "Y"
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="seyrelt")
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bpy.data.objects.remove(o)
    return add(bm, look)


def split_line(o, point, normal, width, look, where=lambda c: True, depth=0.0):
    """Kabuğu iki düzlemle keser, aradaki şeridi başka malzemeye geçirir. depth: şerit bu kadar içeri çöker."""
    bm, n = bmesh.new(), V(normal).normalized()
    bm.from_mesh(o.data)
    slot = o.data.materials.find(look)
    if slot < 0:
        o.data.materials.append(bpy.data.materials[look])
        slot = len(o.data.materials) - 1
    for s in (-.5, .5):
        near = [f for f in bm.faces if where(f.calc_center_median())]
        geom = list({v for f in near for v in f.verts} | {e for f in near for e in f.edges} | set(near))
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=V(point) + n * (s * width), plane_no=n)
    strip = [f for f in bm.faces if abs((f.calc_center_median() - V(point)).dot(n)) < .5 * width and where(f.calc_center_median())]
    for f in strip:
        f.material_index = slot
    if depth and strip:
        bm.normal_update()
        made = bmesh.ops.inset_region(bm, faces=strip, thickness=.15 * width, depth=-depth)
        for f in made["faces"]:
            f.material_index = slot
    bm.to_mesh(o.data)
    bm.free()


# --- Ortak parçalar ---
BLADE = ((.10, .10, 24), (.20, .185, 22), (.34, .225, 17), (.55, .185, 13), (.80, .135, 10), (.94, .100, 8), (1, .035, 7))


def rotor(k, at, r, turn, look, hub, band=None):
    """Pervane k. turn: +1 üstten bakınca saatin tersine döner."""
    bone = f"Prop{k}"
    bones[bone] = (f"Arm{k}", at)
    c = V(at)
    for s in (0, 1):
        a = math.pi * s + math.radians(35 * (1 if at[1] > 0 else -1))
        along = V(math.cos(a), math.sin(a), 0)
        go = V(-along.y, along.x, 0) * turn  # ön kenarın gittiği yön
        rows = []
        for f, w, twist in BLADE:
            t = math.radians(twist)
            tilt, up = go * math.cos(t) + UP * math.sin(t), UP * math.cos(t) - go * math.sin(t)
            mid = c + along * (r * f) + UP * (.05 * r * f * f)
            rows.append((mid + tilt * (.38 * w), mid - tilt * (.62 * w), .085 if f < .9 else .06, up, 0, 1, .035))
        slab(rows, look, bone=bone, kind="kalin", points=10, ada=0)
        if band:
            p = c + along * (r * .955) + UP * (.05 * r * .91)
            slab([(p + go * .043 - along * .02, p - go * .068 - along * .02, .15, UP, 0, 1, .035), (p + go * .041 + along * .02, p - go * .066 + along * .02, .15, UP, 0, 1, .035)], band, bone=bone, kind="kalin", points=8, ada=0)
    lathe([(0, .055), (.035, .055), (.062, .035), (.068, 0), (.068, -.03), (.05, -.04)], at, hub, sides=28, bone=bone)


def motor(k, at, low, r, bell, base):
    """Üstü açık dönen çanı olan motor."""
    bone = f"Prop{k}"
    x, y, top = at
    lathe([(r * .80, low - .02), (r * .80, low + .03), (r * .72, low + .035)], (x, y, 0), base, sides=36)
    lathe([(r * .60, low + .03), (r * .95, low + .03), (r, low + .04), (r, top - .075), (r * .93, top - .055), (r * .62, top - .045), (r * .34, top - .035), (0, top - .035)], (x, y, 0), bell, sides=40, bone=bone)
    for n in range(9):
        a = 2 * math.pi * n / 9
        d, w = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        hull([V(x, y, top - .052) + d * (r * u) + w * (r * v) + UP * h for u, v in ((.50, -.09), (.50, .09), (.84, -.15), (.84, .15)) for h in (0, .012)], "M_MotorIc", sym=False, bone=bone)


def lens_(at, r, depth, bone, look="M_MatSiyah", ring=None):
    lathe([(r, -.02), (r, depth), (.92 * r, depth + .012), (.80 * r, depth + .010), (.76 * r, depth - .02), (.70 * r, depth - .035)], at, look, axis=(1, 0, 0), sides=40, bone=bone)
    if ring:
        kabuk.hoop([(1.02 * r, depth - .01), (1.02 * r, depth - .035), (.98 * r, depth - .035), (.98 * r, depth - .01)], at, ring, axis=(1, 0, 0), sides=40, bone=bone)
    lathe([(.72 * r, depth - .032), (.5 * r, depth - .018), (.25 * r, depth - .012), (0, depth - .010)], at, "M_KameraCam", axis=(1, 0, 0), sides=32, bone=bone)


def eye_(at, r, axis, frame_="M_MatSiyah"):
    lathe([(1.35 * r, -.03), (1.35 * r, .004), (1.05 * r, .010), (r, -.004)], at, frame_, axis=axis, sides=26)
    lathe([(r, -.006), (.5 * r, .003), (0, .006)], at, "M_KameraCam", axis=axis, sides=22)


def onto(o, start, direction):
    """Dışarıdan atılan ışının kabuğa değdiği yer ve yüzeyin yönü."""
    hit, normal, *_ = BVHTree.FromPolygons([v.co for v in o.data.vertices], [p.vertices for p in o.data.polygons]).ray_cast(V(start), V(direction).normalized())
    return hit, normal


def begin():
    ucak_genel.start()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    parts.clear()
    bones.clear()
    ucak_genel.looks((.5, .5, .5), (.35, .35, .35))
    relook("M_KameraCam", (.010, .014, .028), .04, .3)
    relook("M_PervaneUc", (.42, .43, .44), .35, .5)  # dönerken pervaneyle gizlenir; M_Gumus gövdede de var
    relook("M_KuyrukIsik", (.70, .70, .68), .12)


def end(shrink=.1):
    for o in {id(o): o for o, _ in parts}.values():
        o.data.transform(Matrix.Scale(shrink, 4))
        o.data.update()
    for b, (parent, at) in list(bones.items()):
        bones[b] = (parent, tuple(shrink * V(at)))
    return {"paint": lambda shape, folder, name: None}


# --- Phantom 3 Advanced ---
def phantom(store):
    begin()
    relook("M_DronKabuk", (.74, .74, .73), .22, 0.0)
    relook("M_PervaneBeyaz", (.70, .70, .69), .30)
    relook("M_DronGri", (.30, .31, .32), .45)
    relook("M_Gumus", (.46, .47, .48), .30, .75)
    A = 1.25

    def shell_(p):
        q = np.abs(p) * (1, 1, 0) + p * (0, 0, 1)
        d = melt(egg(q, (0, 0, .10), (.86, .74, .37)), brick(p, (0, 0, -.12), (.62, .43, .24), .16), .22)
        d = melt(d, brick(p, (-.52, 0, -.02), (.36, .33, .22), .10), .08)
        d = melt(d, cone_(q, (.36, .36, .10), (A, A, .10), .27, .135, .92), .30)
        return melt(d, drum(q, (A, A), .185, -.10, .245, .05), .10)
    o = grown(shell_, (-1.6, -1.6, -.5), (1.6, 1.6, .62), .026, "M_DronKabuk", .34)
    split_line(o, (0, 0, .055), (0, 0, 1), .011, "M_DronGri", depth=.006)  # iki kabuğun ek yeri
    for sx in (1, -1):
        for sy in (1, -1):
            d = V(sx, sy, 0).normalized()
            for far, w in ((1.17, .034), (1.25, .034)):  # kollardaki gümüş şeritler
                split_line(o, d * far, d, w, "M_Gumus", where=lambda c, d=d: c.dot(d) > .9 and c.z > .055 and abs(c.x * d.y - c.y * d.x) < .4)
    split_line(o, (-.60, 0, 0), (1, 0, 0), .011, "M_DronGri", where=lambda c: c.x < -.5 and abs(c.y) < .34 and -.30 < c.z < .22, depth=.006)  # pil
    lathe([(.105, -.01), (.105, .012), (.085, .018), (.080, .008), (0, .010)], (-.888, 0, .0), "M_DronGri", axis=(-1, 0, 0), sides=32)
    lathe([(.050, .008), (.046, .020), (0, .022)], (-.888, 0, .0), "M_DronKabuk", axis=(-1, 0, 0), sides=26)
    for n in range(4):
        lathe([(.012, -.01), (.012, .010), (0, .012)], (-.882, -.09 + .06 * n, .125), "M_BeyazIsik", axis=(-1, 0, 0), sides=12)
    for s in (1, -1):  # yan ızgaralar, alt kapak vidaları
        for n in range(6):
            hull([(-.20 + .07 * n + a, s * (.425 + b), -.13 + c) for a in (0, .034) for b in (0, .012) for c in (-.055, .055)], "M_MatSiyah", sym=False)
    for k, (sx, sy, name) in enumerate(((1, 1, "on_sol"), (1, -1, "on_sag"), (-1, 1, "arka_sol"), (-1, -1, "arka_sag")), 1):
        x, y = sx * A, sy * A
        bones[f"Arm{k}"] = ("Root", (x * .3, y * .3, .10))
        motor(k, (x, y, .40), .240, .140, "M_Gumus", "M_MatSiyah")
        rotor(k, (x, y, .40), 1.19, 1 if name in ("on_sag", "arka_sol") else -1, "M_PervaneBeyaz", "M_DronGri", band="M_PervaneUc")
        lathe([(.125, .012), (.120, -.012), (.09, -.030), (0, -.036)], (x, y, -.098), "M_KirmiziIsik" if sx > 0 else "M_YesilIsik", sides=30)
        for n in range(3):
            a = 2 * math.pi * n / 3 + .5
            lathe([(.014, .0), (.014, -.006), (0, -.004)], (x + .155 * math.cos(a), y + .155 * math.sin(a), -.098), "M_MatSiyah", sides=10)
    # Ayaklar: iki yanda, yuvarlak köşeli çerçeve
    for s in (1, -1):
        line = kabuk.curve([V(.40, s * .40, -.26), V(.46, s * .52, -.48), V(.55, s * .70, -.86), V(.64, s * .84, -1.18), V(.66, s * .885, -1.33), V(.60, s * .90, -1.395), V(.45, s * .90, -1.40), V(0, s * .90, -1.40)], 5)
        line = line + [V(-p.x, p.y, p.z) for p in reversed(line[:-1])]
        pipe(line, .052, "M_DronKabuk", sides=14)
        for x in (.36, -.36):
            hull([(x + a, s * (.90 + b), -1.40 + c) for a in (-.13, .13) for b in (-.058, .058) for c in (-.050, .010)], "M_DronGri", sym=False, bevel=.012)
        pipe([V(.50, s * .60, -.65), V(.25, s * .62, -.67), V(-.25, s * .62, -.67), V(-.50, s * .60, -.65)], .024, "M_DronKabuk", sides=10)
    # Karındaki konum algılayıcıları
    hull([(-.38 + a, b, -.36 + c) for a in (-.17, .17) for b in (-.20, .20) for c in (-.022, .02)], "M_MatSiyah", bevel=.015)
    for y in (-.12, .12):
        lathe([(.055, .0), (.055, -.030), (.045, -.030), (.042, -.018), (0, -.018)], (-.44, y, -.378), "M_Celik", sides=24)
    lathe([(.035, .0), (.035, -.020), (.026, -.018), (0, -.012)], (-.30, 0, -.378), "M_KameraCam", sides=20)
    # Kamera ve üç eksenli askısı
    bones["Gimbal"], bones["GimbalRoll"], bones["GimbalCam"] = ("Root", (.30, 0, -.50)), ("Gimbal", (-.02, 0, -.88)), ("GimbalRoll", (.34, 0, -.88))
    hull([(.32 + a, b, -.375 + c) for a, b in rounded([(-.28, -.27), (.28, -.27), (.28, .27), (-.28, .27)], .09) for c in (-.014, .014)], "M_MatSiyah", sym=False)
    hull([(.32 + a, b, -.485 + c) for a, b in rounded([(-.24, -.24), (.24, -.24), (.24, .24), (-.24, .24)], .08) for c in (-.012, .012)], "M_MatSiyah", sym=False)
    for a in (-.19, .19):
        for b in (-.19, .19):
            lathe([(.022, .095), (.040, .070), (.044, .048), (.040, .026), (.022, 0)], (.32 + a, b, -.478), "M_DronGri", sides=18)
    lathe([(.0, .0), (.115, .0), (.120, -.012), (.120, -.090), (.105, -.105), (0, -.105)], (.30, 0, -.495), "M_Gumus", sides=36, bone="Gimbal")
    arm = kabuk.curve([V(.30, 0, -.615), V(.10, 0, -.63), V(-.08, 0, -.67), V(-.135, 0, -.76), V(-.135, 0, -.88)], 5)
    slab([(p + V(0, .075, 0), p - V(0, .075, 0), .30, V(d.z, 0, -d.x) if abs(d.z) > .01 else UP, 0, 1, 0) for p, d in ((p, (arm[min(i + 1, len(arm) - 1)] - arm[max(i - 1, 0)]).normalized()) for i, p in enumerate(arm))], "M_Gumus", bone="Gimbal", kind="kalin", points=12, ada=0)
    lathe([(0, .02), (.105, .02), (.115, .008), (.115, -.075), (.10, -.09), (0, -.09)], (-.135, 0, -.88), "M_Gumus", axis=(-1, 0, 0), sides=36, bone="Gimbal")
    lathe([(0, .04), (.095, .04), (.10, .03), (.10, 0), (0, 0)], (-.105, 0, -.88), "M_MatSiyah", axis=(1, 0, 0), sides=32, bone="GimbalRoll")
    side_ = kabuk.curve([V(-.055, .0, -.88), V(-.05, .16, -.88), V(.0, .245, -.88), V(.12, .262, -.88), V(.34, .262, -.88)], 5)
    slab([(p + V(0, 0, .072), p - V(0, 0, .072), .30, V(d.y, -d.x, 0), 0, 1, 0) for p, d in ((p, (side_[min(i + 1, len(side_) - 1)] - side_[max(i - 1, 0)]).normalized()) for i, p in enumerate(side_))], "M_Gumus", bone="GimbalRoll", kind="kalin", points=12, ada=0)
    lathe([(0, .05), (.095, .05), (.105, .038), (.105, -.035), (0, -.035)], (.34, .262, -.88), "M_Gumus", axis=(0, 1, 0), sides=34, bone="GimbalRoll")
    cam = grown(lambda p: melt(brick(p, (.33, 0, -.88), (.155, .19, .165), .06), egg(p, (.24, 0, -.88), (.16, .17, .15)), .05), (.0, -.3, -1.15), (.6, .3, -.6), .022, "M_DronKabuk", .4)
    parts[[id(o) for o, _ in parts].index(id(cam))] = (cam, "GimbalCam")
    lens_((.475, 0, -.875), .125, .075, "GimbalCam", ring="M_Gumus")
    lathe([(0, .02), (.07, .02), (.075, 0)], (.33, -.185, -.88), "M_DronGri", axis=(0, -1, 0), sides=26, bone="GimbalCam")
    return end()


# --- Mavic 3 Pro ---
def mavic(store):
    begin()
    relook("M_DronKabuk", (.105, .109, .116), .46, 0.0, 1.0, (420, .00005))
    relook("M_DronGri", (.055, .057, .060), .50)
    relook("M_PervaneSiyah", (.030, .031, .033), .38)
    relook("M_Gumus", (.40, .41, .42), .30, .8)
    front, rear = (1.36, 1.30), (-1.22, 1.36)
    rows = [(-1.17, .02, .14, .10), (-1.15, -.06, .21, .24), (-1.08, -.17, .30, .345), (-.92, -.25, .365, .40), (-.4, -.285, .395, .425), (.1, -.285, .385, .425), (.45, -.25, .355, .415), (.70, -.14, .325, .395), (.88, -.03, .285, .355), (1.0, .03, .235, .285), (1.055, .075, .19, .17), (1.07, .115, .15, .06)]

    def shell_(p):
        q = p * (1, 0, 1) + np.abs(p) * (0, 1, 0)
        d = loft(p, rows, 3.3)
        d = melt(d, brick(p, (-.28, 0, .33), (.62, .30, .085), .07), .10)  # sırttaki pil
        d = melt(d, brick(q, (.62, .40, .16), (.17, .085, .16), .07), .07)  # ön kolların omzu
        d = melt(d, brick(q, (-.52, .40, -.08), (.16, .08, .14), .06), .07)
        d = melt(d, cone_(q, (.66, .45, .17), (*front, .27), .115, .100, 1.15), .07)
        d = melt(d, cone_(q, (-.54, .44, -.06), (*rear, .10), .115, .100, 1.10), .07)
        d = melt(d, drum(q, front, .165, .175, .405, .04), .07)
        d = melt(d, drum(q, rear, .165, .010, .245, .04), .07)
        leg = cone_(q * (1, 1, 1), (1.33, 1.27, .15), (1.16, 1.15, -.50), .080, .042)
        d = melt(d, leg, .07)
        return melt(d, cone_(q, (-.86, .27, -.20), (-.93, .33, -.515), .085, .035), .06)
    o = grown(shell_, (-1.5, -1.6, -.62), (1.6, 1.6, .55), .025, "M_DronKabuk", .34)
    split_line(o, (0, 0, .175), (0, 0, 1), .009, "M_DronGri", where=lambda c: abs(c.y) < .47 and c.x < .40, depth=.005)
    split_line(o, (.36, 0, 0), (1, 0, 0), .009, "M_DronGri", where=lambda c: abs(c.y) < .30 and c.z > .33, depth=.005)
    for s in (1, -1):
        split_line(o, (.79, s * .52, 0), (.62, s * .80, 0), .010, "M_DronGri", where=lambda c, s=s: .42 < s * c.y < .72 and c.x > .4 and c.z > .0, depth=.005)
        split_line(o, (-.66, s * .52, 0), (-.60, s * .80, 0), .010, "M_DronGri", where=lambda c, s=s: .42 < s * c.y < .72 and c.x < -.4 and c.z < .15, depth=.005)
        for n in range(5):  # yan hava ızgaraları
            hull([(.10 + .055 * n + a + .3 * c, s * (.418 + b), .02 + c) for a in (0, .026) for b in (0, .012) for c in (-.06, .06)], "M_MatSiyah", sym=False)
    for k, (c, z, low, name) in enumerate(((front, .55, .375, "on_sol"), (front, .55, .375, "on_sag"), (rear, .39, .215, "arka_sol"), (rear, .39, .215, "arka_sag")), 1):
        s = 1 if name.endswith("sol") else -1
        x, y = c[0], s * c[1]
        bones[f"Arm{k}"] = ("Root", (.66 if k < 3 else -.54, s * .42, .17 if k < 3 else -.06))
        motor(k, (x, y, z), low, .135, "M_DronGri", "M_Gumus")
        rotor(k, (x, y, z), 1.19, 1 if name in ("on_sag", "arka_sol") else -1, "M_PervaneSiyah", "M_DronGri", band="M_PervaneUc")
        if k < 3:
            box(x + .150, x + .172, y - .045, y + .045, .235, .275, "M_KirmiziIsik", bevel=.006)
        else:
            lathe([(.09, .01), (.085, -.010), (0, -.018)], (x, y, .010), "M_YesilIsik", sides=26)
    # Algılayıcı gözler: önde, arkada, üstte ve altta
    for s in (1, -1):
        for start, way, r in (((1.6, s * .215, .62), (-1, 0, -.62), .050), ((-1.7, s * .20, .50), (1, 0, -.55), .044), ((.30 if s > 0 else -.02, 0, -1), (0, 0, 1), .046)):
            eye_(*(lambda hit, n: (hit + .004 * n, r, n))(*onto(o, start, way)))
    hull([(-.42 + a, b, -.285 + c) for a in (-.10, .10) for b in (-.09, .09) for c in (-.012, .02)], "M_MatSiyah", bevel=.012)
    lathe([(.040, .0), (.036, -.012), (0, -.014)], (-.42, 0, -.297), "M_BeyazIsik", sides=22)
    lathe([(.062, .0), (.060, .010), (.050, .012), (.047, .005), (0, .007)], (-.62, 0, .412), "M_DronGri", sides=28)
    for n in range(4):
        lathe([(.009, .0), (.009, .006), (0, .007)], (-.50, -.045 + .03 * n, .413), "M_BeyazIsik", sides=10)
    hull([(-1.163 + a, b, .075 + c) for a in (-.012, .02) for b in (-.12, .12) for c in (-.016, .016)], "M_KuyrukIsik", bevel=.008)
    # Üç mercekli kamera ve askısı
    bones["Gimbal"], bones["GimbalRoll"], bones["GimbalCam"] = ("Root", (.70, 0, -.10)), ("Gimbal", (.74, 0, -.16)), ("GimbalRoll", (.90, 0, -.16))
    box(.52, .74, -.21, .21, -.20, -.06, "M_MatSiyah", bevel=.03, bone="Gimbal")
    lathe([(0, .06), (.105, .06), (.115, .045), (.115, -.06), (0, -.06)], (.72, 0, -.16), "M_DronGri", axis=(1, 0, 0), sides=34, bone="GimbalRoll")
    for s in (1, -1):
        arm = kabuk.curve([V(.775, 0, -.16), V(.78, s * .20, -.16), V(.80, s * .275, -.16), V(.92, s * .285, -.16)], 5)
        slab([(p + V(0, 0, .065), p - V(0, 0, .065), .32, V(d.y, -d.x, 0), 0, 1, 0) for p, d in ((p, (arm[min(i + 1, len(arm) - 1)] - arm[max(i - 1, 0)]).normalized()) for i, p in enumerate(arm))], "M_DronGri", bone="GimbalRoll", kind="kalin", points=12, ada=0)
        lathe([(0, .022), (.080, .022), (.088, .012), (.088, -.03), (0, -.03)], (.90, s * .285, -.16), "M_DronGri", axis=(0, s, 0), sides=32, bone="GimbalRoll")
    cam = grown(lambda p: brick(p, (.955, 0, -.16), (.125, .245, .235), .075), (.75, -.35, -.5), (1.2, .35, .18), .022, "M_DronGri", .4)
    parts[[id(o) for o, _ in parts].index(id(cam))] = (cam, "GimbalCam")
    hull([(1.072 + a, b, c) for a in (0, .016) for b, c in rounded([(-.205, -.360), (.205, -.360), (.205, .045), (-.205, .045)], .07)], "M_MatSiyah", sym=False, bone="GimbalCam")
    lens_((1.085, 0, -.250), .108, .045, "GimbalCam", ring="M_Gumus")
    lens_((1.085, .100, -.050), .072, .028, "GimbalCam")
    lens_((1.085, -.095, -.045), .060, .028, "GimbalCam")
    return end()


MODELS = {"PHANTOM3_01": phantom, "MAVIC3_01": mavic}
