# KAAN'ın dışı. Açıklık (13,4 m), boy (20,3 m), yükseklik (5 m) TUSAŞ broşüründendir. Yayımlanmış üç görünüş çizimi yoktur: yükseklikler ve
# genişlikler uçağın karşıdan fotoğrafından (açıklığa göre ölçeklendi), üstten görünüş ölçekli modelin fotoğrafından (kamerası geri çözülerek)
# okundu; hata ~15 cm. Fotoğraflar Commons'ta (Category:TAI_Kaan). Panel çizgileri, yuvaların içi ve takımın toplanışı göz kararıdır.
from ucak_ortak import *  # noqa: F401,F403

TOP, LOW, RADOME = (0.225, 0.248, 0.270), (0.105, 0.118, 0.132), (0.265, 0.292, 0.316)
OLD = "02_Hava_Araclari/Savas_Ucaklari/Turk_KAAN/Turk_KAAN.blend"
WING_Z, ROOT_Y, TIP_Y = 2.35, 2.45, 6.70
SLAT, FLAP, AILERON = ((-1.50, 2.45), (-5.35, 6.70)), ((-5.66, 2.45), (-5.60, 4.88)), ((-5.60, 4.88), (-5.50, 6.42))
JETS, HINGE_R, EXIT_R, PETAL = [(-8.10, 0.80, 2.32), (-8.10, -0.80, 2.32)], 0.53, 0.43, 0.97
FAN, BUTT = (-0.30, 0.80, 2.08), 2.40
LIP = [(5.03, .985, 2.490), (3.95, 1.800, 2.222), (3.55, 1.485, 1.545), (4.55, .715, 1.560)]   # alığın dudağı: iç üst, dış üst, dış alt, iç alt


def on(line, y):
    (x0, y0), (x1, y1) = line
    return lerp(x0, x1, (y - y0) / (y1 - y0))


lead = lambda y: lerp(-0.94, -4.95, (y - ROOT_Y) / (TIP_Y - ROOT_Y))
trail = lambda y: lerp(-6.45, -6.04, (y - ROOT_Y) / (TIP_Y - ROOT_Y))
ratio = lambda y: lerp(0.046, 0.038, (y - ROOT_Y) / (TIP_Y - ROOT_Y))


def wing_half(x):
    chord = lead(ROOT_Y) - trail(ROOT_Y)
    return max(float(thickness((lead(ROOT_Y) - x) / chord)) * ratio(ROOT_Y) * chord, 0.004)


# --- Gövde kesitleri: 11 nokta; 5 ve 6 numaralılar burundan kanada süren keskin kenardır ---
def nose_row(x, zb, zt, w, zc, p7=None, p8=None, p9=None, e=0.004):
    h, d = zt - zc, zc - zb
    low = [(.62 * w, zb + .02 * d), (.80 * w, zb + .46 * d), (.925 * w, zb + .82 * d), (.968 * w, zb + .93 * d)]
    p7, p8, p9 = p7 or (.90 * w, zc + .34 * h), p8 or (.68 * w, zc + .72 * h), p9 or (.37 * w, zc + .955 * h)
    return (x, (0, zb, .3), (*low[0], .16 * min(1, w / .5) + .01), (*low[1], .2), (*low[2], .1), (*low[3], .04), (w, zc - e, .003), (w, zc + e, .003), (*p7, .2), (*p8, .2), (*p9, .2), (0, zt, .3))


def row(x, belly, p1, p2, p3, p4, edge, p7, p8, p9, top, e=.003):
    y, low, high = edge
    return (x, (0, belly, .3), (*p1, .14), (*p2, .14), (*p3, .3), (*p4, .10), (y, low, e), (y, high, e), (*p7, .3), (*p8, .3), (*p9, .25), (0, top, .3))


def body_rows():
    rows = [nose_row(*r) for r in ((10.15, 2.345, 2.375, .015, 2.360), (10.0, 2.235, 2.440, .098, 2.366), (9.7, 2.095, 2.530, .220, 2.38), (9.3, 1.955, 2.630, .362, 2.40), (8.8, 1.820, 2.745, .510, 2.42), (8.2, 1.700, 2.865, .648, 2.45),
                                   (7.6, 1.610, 2.955, .748, 2.475), (7.0, 1.555, 3.015, .820, 2.50))]
    rows += [nose_row(6.5, 1.525, 3.045, .862, 2.52, (.82, 2.80), (.640, 3.015), (.36, 3.045)), nose_row(6.0, 1.505, 3.060, .895, 2.54, (.825, 2.86), (.665, 3.045), (.40, 3.065)),
             nose_row(5.5, 1.490, 3.070, .920, 2.555, (.830, 2.88), (.668, 3.062), (.42, 3.075)), nose_row(5.06, 1.482, 3.078, .940, 2.562, (.835, 2.88), (.670, 3.072), (.42, 3.08))]
    # Alığın üst dudağı: güverte, dudak çizgisi boyunca dışa açılır; altında gövdenin yanı içeride kalır
    side = [(.585, 1.485), (.76, 2.00), (.885, 2.38)]
    def deck(x, y, z, p7, p8, p9, top):
        under = lerp(2.50, z - .012, .5)
        return row(x, 1.478, side[0], side[1], side[2], (lerp(.90, y, .45), min(under, z + .10)), (y, z - .008, z + .010), p7, p8, p9, top)
    rows += [deck(4.80, 1.125, 2.505, (.90, 2.80), (.672, 3.080), (.42, 3.085), 3.085), deck(4.40, 1.445, 2.385, (.98, 2.75), (.678, 3.075), (.42, 3.090), 3.095), deck(3.95, 1.810, 2.247, (1.08, 2.70), (.680, 3.075), (.40, 3.16), 3.21),
             deck(3.60, 1.850, 2.243, (1.12, 2.68), (.670, 3.090), (.33, 3.33), 3.43), deck(3.25, 1.890, 2.240, (1.15, 2.67), (.655, 3.110), (.34, 3.475), 3.595), deck(3.00, 1.920, 2.240, (1.17, 2.67), (.660, 3.110), (.36, 3.480), 3.600),
             deck(BUTT + .012, 1.990, 2.243, (1.25, 2.67), (.750, 3.070), (.38, 3.420), 3.540)]
    trunk = lambda x, edge, p7, p8, p9, top, b=1.450: row(x, b, (1.34, b + .004), (1.60, b + .09), (1.885, 1.960), (1.965, 2.150), edge, p7, p8, p9, top)
    rows += [row(BUTT, 1.447, (1.32, 1.449), (1.575, 1.522), (1.838, 1.960), (1.945, 2.150), (1.992, 2.235, 2.253), (1.25, 2.67), (.750, 3.070), (.38, 3.420), 3.540), trunk(1.0, (2.165, 2.272, 2.290), (1.40, 2.66), (.850, 3.000), (.40, 3.280), 3.390),
             row(-0.2, 1.450, (1.36, 1.454), (1.63, 1.550), (1.95, 1.99), (2.13, 2.190), (2.345, 2.318, 2.336), (1.55, 2.665), (.95, 2.970), (.42, 3.200), 3.300)]
    for x in (-0.90, -1.05, -1.3, -1.7, -2.2, -2.8, -3.5, -4.2, -4.9, -5.6, -6.2, -6.44):
        k = [-6.45, -5.0, -3.5, -0.9]
        at = lambda *v: float(np.interp(x, k, v))
        h = wing_half(x) if x < -.94 else .008
        rows.append(row(x, at(1.745, 1.585, 1.460, 1.450), (at(1.25, 1.34, 1.40, 1.36), at(1.752, 1.590, 1.465, 1.455)), (at(1.52, 1.62, 1.68, 1.65), at(1.86, 1.715, 1.575, 1.555)), (at(1.82, 1.93, 2.0, 1.98), at(2.10, 2.03, 1.99, 1.995)),
                        (at(2.12, 2.18, 2.22, 2.24), at(2.26, 2.23, 2.21, 2.215)), (ROOT_Y, WING_Z - h, WING_Z + h), (at(1.78, 1.76, 1.74, 1.62), at(2.60, 2.63, 2.645, 2.665)), (at(1.10, 1.08, 1.05, 1.0), at(2.90, 2.945, 2.965, 2.965)), (at(.42, .42, .42, .42), at(2.93, 3.03, 3.10, 3.175)), at(2.95, 3.075, 3.165, 3.265)))
    rows += [row(-6.47, 1.747, (1.25, 1.754), (1.52, 1.862), (1.82, 2.10), (2.12, 2.26), (2.435, 2.325, 2.375), (1.78, 2.60), (1.10, 2.90), (.42, 2.93), 2.948, .004),
             row(-6.90, 1.765, (1.19, 1.772), (1.44, 1.88), (1.70, 2.10), (1.90, 2.24), (2.14, 2.325, 2.375), (1.68, 2.59), (1.06, 2.89), (.42, 2.90), 2.905, .004),
             row(-7.3, 1.785, (1.12, 1.79), (1.36, 1.90), (1.55, 2.10), (1.66, 2.22), (1.80, 2.29, 2.38), (1.56, 2.58), (1.02, 2.875), (.42, 2.87), 2.855, .03),
             row(-8.08, 1.830, (.98, 1.785), (1.24, 1.92), (1.335, 2.12), (1.355, 2.25), (1.36, 2.30, 2.36), (1.31, 2.58), (.96, 2.845), (.42, 2.79), 2.700, .03)]
    return rows


CANOPY = [  # x, alt, üst, yarı en, en geniş yer, yanağın dikliği (2 elips, 1 düz), alt köşelilik; karşıdan fotoğrafta yanaklar düze yakın, tepe yuvarlaktır
    (6.86, 2.86, 3.035, .015, 2.98, 2, 2), (6.72, 2.80, 3.100, .190, 3.00, 1.7, 2.4), (6.45, 2.75, 3.225, .355, 3.04, 1.45, 3), (6.10, 2.7, 3.395, .485, 3.09, 1.32, 3.4), (5.70, 2.7, 3.575, .570, 3.14, 1.24, 3.6), (5.30, 2.7, 3.715, .615, 3.17, 1.18, 4),
    (4.90, 2.7, 3.815, .633, 3.18, 1.15, 4), (4.50, 2.7, 3.860, .637, 3.18, 1.15, 4), (4.10, 2.7, 3.845, .632, 3.18, 1.15, 4), (3.70, 2.8, 3.780, .614, 3.17, 1.2, 4), (3.30, 2.9, 3.685, .580, 3.15, 1.3, 4), (3.02, 3.0, 3.610, .552, 3.13, 1.4, 4)]


class Bubble(Shell):
    """Yanağı düz, tepesi yuvarlak kesit: (y / yarı en)^2 + (yükseklik)^diklik = 1."""

    def section(self, x, inset=0.0, count=None):
        low, high, half, middle, up, down, *_ = self.at(x)
        low, high, half = low + inset, high - inset, max(half - inset, 0.004)
        middle = min(max(middle, low + 0.002), high - 0.002)
        t = np.linspace(-math.pi / 2, 1.5 * math.pi, 1441)
        c, s = np.cos(t), np.sin(t)
        y = half * np.sign(c) * np.abs(c) ** np.where(s > 0, 1, 2 / down)
        z = middle + np.where(s > 0, (high - middle) * np.abs(s) ** (2 / up), -(middle - low) * np.abs(s) ** (2 / down))
        run = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(z)))]
        n = count or self.count
        u = np.linspace(0, run[-1], n + 1)[:-1]
        return np.c_[np.interp(u, run, y), np.interp(u, run, z)]


half_at = lambda x: float(np.interp(x, [r[0] for r in CANOPY][::-1], [r[3] for r in CANOPY][::-1]))
GLASS = [(6.66, 3.170), (6.46, 3.128), (6.27, 3.086), (5.4, 3.113), (4.6, 3.140), (3.70, 3.165), (3.44, 3.36), (3.16, 3.64)]


def canopy():
    shell = Bubble(CANOPY, 96, 0.05)
    outer = lambda q: shell.mesh(q)
    edge = GLASS                                                   # öndeki köşe keskindir
    pane_ = edge + [(3.10, 3.80), (3.10, 4.4), (7.2, 4.4), (7.2, 3.13)]
    dress(kabuk.pane(outer(0.004), outer(0.016), [prism("yan", pane_, -1, 1)]), "M_KanopiCam", "Canopy")
    frame, inner = add(outer(0.0), None), add(outer(0.034), None)
    for o, name in ((frame, "M_Boya"), (inner, "M_CamKenar")):  # çerçevenin içi koyudur
        o.data.materials.clear()
        o.data.materials.append(bpy.data.materials[name])
    boolean(frame, inner)
    sill = add(prism("yan", [(7.2, 3.02), (6.0, 3.045), (5.0, 3.062), (4.2, 3.066), (3.70, 3.075), (3.03, 3.12), (3.03, 4.4), (7.2, 4.4)], -1, 1), None)
    opening = add(prism("yan", [(7.3, 3.125)] + edge + [(3.085, 3.80), (3.085, 4.5), (7.3, 4.5)], -1, 1), None)
    for o in (sill, opening):
        o.data.materials.clear()
        o.data.materials.append(bpy.data.materials["M_CamKenar"])
    boolean(frame, sill, "INTERSECT")
    boolean(frame, opening)
    inside = [m is not None and m.name == "M_CamKenar" for m in frame.data.materials]
    kind = [int(inside[p.material_index]) for p in frame.data.polygons]
    dress(frame, (["M_Boya", "M_CamKenar"], lambda p: kind[p.index]), "Canopy")
    tree = shell.skin()
    for s in (1, -1):
        line = drape(tree, "yan", edge[1:-1], s, 0.0015, closed=False)
        if len(line) > 5:
            bead(line, 0.006, "M_Fitil", sides=5, bone="Canopy")
        line = [Vector((x, s * (half_at(x) - .045), z)) for x, z in ((6.5, 3.075), (6.0, 3.085), (5.4, 3.10), (4.6, 3.115), (3.8, 3.13))]
        bead(kabuk.curve(line, 4), 0.018, "M_CamKenar", bone="Canopy")
    return shell


# --- Hava alığı: eğik dudaklı, dört köşeli yan kutu; arkaya doğru yuvarlanan kanal ---
def ring(corners, radii, arc=5, side=12):
    """Köşeleri yuvarlatılmış dörtgen halka (uzayda); her halka aynı sayıda noktadır."""
    c, out = [Vector(p) for p in corners], []
    n = len(c)
    for i in range(n):
        p, q, s = c[i - 1], c[i], c[(i + 1) % n]
        a, b = (p - q), (s - q)
        r = min(radii[i], .48 * a.length, .48 * b.length)
        a, b = q + a.normalized() * r, q + b.normalized() * r
        out += [(a * (1 - t) ** 2 + q * 2 * t * (1 - t) + b * t * t) for t in (k / arc for k in range(arc + 1))]
        nxt = c[(i + 2) % n]
        e, f = (q - s), (nxt - s)
        r2 = min(radii[(i + 1) % n], .48 * e.length, .48 * f.length)
        end = s + e.normalized() * r2
        out += [b.lerp(end, k / side) for k in range(1, side)]
    return out


def round_ring(at, r, arc=5, side=12):
    """Dörtgen halkayla aynı sırada noktalar: iç üst, dış üst, dış alt, iç alt köşeleri çemberde."""
    x, y, z = at
    out = []
    for i in range(4):
        mid = math.radians(135 - 90 * i)
        a0, a1 = mid + math.radians(14), mid - math.radians(14)
        out += [Vector((x, y + r * math.cos(t), z + r * math.sin(t))) for t in (lerp(a0, a1, k / arc) for k in range(arc + 1))]
        out += [Vector((x, y + r * math.cos(t), z + r * math.sin(t))) for t in (lerp(a1, a1 - math.radians(62), k / side) for k in range(1, side))]
    return out


def side_intake():
    """Sol alık (y+); sağı aynalanır. Dış kaporta ile iç kanal tek kapalı kabuktur."""
    rad = lambda f: [.05, .06, lerp(.24, .13, f), .08]   # arkada gövdenin yuvarlak alt köşesine oturur
    lerp3 = lambda a, b, t: [Vector(p).lerp(Vector(q), t) for p, q in zip(a, b)]
    aft = [(BUTT, .90, 2.225), (BUTT, 1.975, 2.225), (BUTT, 1.545, 1.452), (BUTT, .72, 1.452)]
    outer = [ring([(x - .05, y - (.02 if y > 1.2 else 0), z + .015 * (1 if z < 2 else -1)) for x, y, z in aft], rad(0))] + [ring(lerp3(aft, LIP, t), rad(t)) for t in (0.0, .25, .5, .75, .90)]
    shrink = lambda pts, d: [Vector((p[0], p[1] + (d if i in (0, 3) else -d), p[2] + (-d if i < 2 else d))) for i, p in enumerate(pts)]
    front, mouth = ring(LIP, rad(1)), ring(shrink(LIP, .048), rad(1))
    middle = [(p + q) / 2 for p, q in zip(front, mouth)]
    back = lambda d: Vector((-d, 0, 0))
    lip = [[m + (p - m) * k + back(d) for m, p in zip(middle, front)] for k, d in ((1.0, .030), (.92, .012), (.62, .003))] + [[m.copy() for m in middle]] + [[m + (p - m) * k + back(d) for m, p in zip(middle, mouth)] for k, d in ((.62, .003), (.92, .012), (1.0, .030))]
    b = shrink(LIP, .052)
    s1 = [(2.9, .93, 2.16), (2.5, 1.72, 2.12), (2.3, 1.45, 1.57), (2.7, .76, 1.57)]
    s2 = [(1.3, .72, 2.27), (1.25, 1.44, 2.25), (1.2, 1.32, 1.62), (1.25, .56, 1.62)]
    inner = [ring(lerp3(b, s1, .33), [.07, .08, .13, .10]), ring(lerp3(b, s1, .66), [.10, .10, .14, .12]), ring(s1, [.14, .14, .18, .16]), ring(lerp3(s1, s2, .5), [.22, .22, .24, .22]), ring(s2, [.31, .31, .30, .30]),
             round_ring((.45, .83, 2.02), .458), round_ring((FAN[0] - .02, FAN[1], FAN[2]), .455)]
    rows = outer + lip + inner
    bm = bmesh.new()
    made = [[bm.verts.new(p) for p in r] for r in rows]
    slots = []
    for k, (p, q) in enumerate(zip(made, made[1:])):
        for i in range(len(p)):
            j = (i + 1) % len(p)
            slots.append((bm.faces.new((p[i], q[i], q[j], p[j])), 1 if k > len(outer) + len(lip) + 1 else 0))
    for i in range(len(made[0])):
        j = (i + 1) % len(made[0])
        slots.append((bm.faces.new((made[-1][i], made[0][i], made[0][j], made[-1][j])), 0))
    bm.faces.index_update()
    for f, s in slots:
        f.material_index = s
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for sign in (1, -1):
        made = bm.copy()
        if sign < 0:
            bmesh.ops.transform(made, matrix=Matrix.Diagonal((1, -1, 1, 1)), verts=made.verts)
            bmesh.ops.reverse_faces(made, faces=made.faces)
        mesh = bpy.data.meshes.new("alik")
        made.to_mesh(mesh)
        made.free()
        o = bpy.data.objects.new("alik", mesh)
        bpy.context.scene.collection.objects.link(o)
        for name in ("M_Boya", "M_HavaKanali"):
            mesh.materials.append(bpy.data.materials[name])
        parts.append((o, "Root"))
    bm.free()
    # Alıkla gövde arasındaki yarığı arkada kapatan kama
    hull([(3.35, .86, 2.43), (3.35, .60, 1.50), (BUTT - .02, .80, 2.40), (BUTT - .02, .55, 1.455), (BUTT - .02, 1.02, 2.40), (BUTT - .02, .86, 1.455)], "M_Boya", sym=False, mirror=True)
    for s, side in ((1, "L"), (-1, "R")):
        fan((FAN[0], s * FAN[1], FAN[2]), 0.455, "Fan_" + side)


# --- İniş takımı ---
MAIN = dict(hinge=Vector((-2.80, 1.05, 2.02)), knee=Vector((-2.93, 1.06, .60)), axle=Vector((-2.95, 1.41, .53)), brace=(Vector((-1.95, .985, 2.16)), Vector((-2.855, 1.04, 1.24))), up=-100)
NOSE = dict(hinge=Vector((3.46, 0, 1.86)), axle=Vector((3.40, 0, .30)), brace=(Vector((4.20, 0, 1.96)), Vector((3.44, 0, 1.25))), up=-93)
WELL = [(.93, .5), (.93, 2.36), (1.20, 2.64), (1.58, 2.60), (1.72, 2.20), (1.745, 1.80), (2.6, 1.80), (2.6, .5)]
WELL_X, MID_X, NOSE_WELL, NOSE_MID = (-0.60, -3.34), -2.14, (5.44, 3.20), 4.02
HINGE = (1.755, 1.795)       # ana kapakların menteşesi (y, z)
OPEN, NOSE_OPEN, NOSE_Y = 88, 76, .445   # burun kapakları içe eğik asılır


def fuselage():
    body = Loft(body_rows(), 0.07, fill=2, arc=4)
    xs = (6.62, 6.45, 6.1, 5.7, 5.3, 4.9, 4.5, 4.1, 3.9)
    hole = [(x, half_at(x) - .05) for x in xs] + [(x, -half_at(x) + .05) for x in xs[::-1]]
    cabin = Loft([(x, (0, 2.0, .1), (.58, 2.0, .1), (w - .05, 2.22, .1), (w, 2.58, .1), (a, b, .1), (min(.655, half_at(x) + .07), z - .012, .05), (.55 * min(.655, half_at(x) + .07), z, .05), (0, z, .1))
                  for x, z, w, a, b in ((7.2, 2.98, .76, .64, 2.72), (6.5, 3.04, .825, .735, 2.84), (6.0, 3.055, .840, .775, 2.87), (5.5, 3.065, .845, .795, 2.88), (5.0, 3.075, .845, .80, 2.88), (4.4, 3.085, .845, .80, 2.88), (3.6, 3.09, .845, .80, 2.88))], 0.07, fill=2, arc=4)
    shell, skin = cockpit_shell(body, cabin, hole, 3.86, 6.74, 0.035, floor=2.56, deep=2.75)
    wells = both("on", WELL, WELL_X[1], WELL_X[0])
    wells.append(prism("ust", rounded([(NOSE_WELL[1], -NOSE_Y), (NOSE_WELL[0], -NOSE_Y), (NOSE_WELL[0], NOSE_Y), (NOSE_WELL[1], NOSE_Y)], .03), .5, 2.24))
    cut_wells(shell, wells)
    belly, doors = Loft(body_rows(), 0.06, fill=3, arc=4), []
    under = Loft([(*r[:5], (r[4][0] - .02, 2.62, .05), (0, 2.68, .05)) for r in body_rows()], 0.06, fill=3, arc=4)     # kapağın iç yüzü: ince kenarı olmayan alt gövde
    def panel(bone, hinge, axis, angle, tool, x0, x1, ribs):
        door = Door(bone, hinge, axis, angle)
        leaf = door.cut(belly.mesh(0.0, x0 - .03, x1 + .03), under.mesh(0.024, x0 - .06, x1 + .06), tool)
        leaf.data.materials.append(bpy.data.materials["M_Fitil"])
        for p in leaf.data.polygons:                    # kapağın kenarı koyu fitillidir: kapalıyken aralık beyaz görünmez
            if leaf.data.materials[p.material_index].name == "M_YuvaBeyaz" and (abs(p.normal.x) > .98 or abs(p.normal.y) > .995 or p.center.z > HINGE[1] + .001):
                p.material_index = len(leaf.data.materials) - 1
        first = len(parts)
        for x in np.linspace(x0 + .12, x1 - .12, ribs):
            section = [Vector((x, (1 if hinge[1] > 0 else -1) * y, z)) for y, z in belly.section(x, .038)]
            near_ = [p for p in section if (abs(hinge[1]) > 1 and .97 < abs(p.y) and p.z < HINGE[1] - .03 and p.y * hinge[1] > 0) or (abs(hinge[1]) < 1 and .02 < p.y * (1 if hinge[1] > 0 else -1) < NOSE_Y - .025 and p.z < 2)]
            if len(near_) > 2:
                bead(near_, .015, "M_YuvaBeyaz", bone=bone)
        door.own(first)
        return door
    for s, side in ((1, "L"), (-1, "R")):
        for bone, x0, x1, hang in (("MainDoor_" + side, WELL_X[1] + .003, MID_X - .002, True), ("MainLegDoor_" + side, MID_X + .002, WELL_X[0] - .003, False)):
            outline = [(s * y, z) for y, z in ((.933, .5), (.933, 1.7), (1.4, 1.7), (1.6, 1.797), (2.6, 1.797), (2.6, .5))]
            door = panel(bone, (lerp(x0, x1, .5), s * HINGE[0], HINGE[1]), (1, 0, 0), s * math.radians(OPEN), prism("on", outline[::s], x0, x1), x0, x1, 4)
            if hang:
                doors.append(door)
        for bone, x0, x1, hang in (("NoseDoor_" + side, NOSE_WELL[1] + .003, NOSE_MID - .002, True), ("NoseFront_" + side, NOSE_MID + .002, NOSE_WELL[0] - .003, False)):
            outline = [(x0, s * .0015), (x1, s * .0015), (x1, s * (NOSE_Y - .003)), (x0, s * (NOSE_Y - .003))]
            door = panel(bone, (lerp(x0, x1, .5), s * NOSE_Y, 1.482), (1, 0, 0), s * math.radians(NOSE_OPEN), prism("ust", outline[::s], .5, 1.75), x0, x1, 3)
            if hang:
                doors.append(door)
    for s in (1, -1):  # yuvaların tesisatı
        for x in (-0.95, -1.55, -2.15, -2.75):
            pipe([(x, s * .95, 1.60), (x, s * .95, 2.33), (x, s * 1.21, 2.60), (x, s * 1.56, 2.565)], .022, "M_YuvaBeyaz", sides=5)
        for k, (y, z, r) in enumerate(((.965, 1.72, .012), (.965, 1.79, .009), (.97, 1.86, .015), (.97, 2.22, .010), (1.28, 2.60, .012), (1.36, 2.59, .008))):
            pipe([(WELL_X[0] - .03, s * y, z), (-1.5, s * (y + .008), z + .006), (-2.3, s * y, z), (WELL_X[1] + .03, s * y, z)], r, ("M_Celik", "M_Hortum", "M_InisTakimi")[k % 3], sides=6)
        box(-3.05, -2.80, s * 1.40 - .07, s * 1.40 + .07, 2.42, 2.56, "M_BoyaKoyu", bevel=.01)
        lathe([(.06, -.18), (.06, .18), (.04, .21), (0, .21)], (-3.0, s * 1.02, 2.28), "M_Celik", axis=(1, 0, 0), sides=18)
        for y, z, r in ((.420, 1.75, .010), (.422, 1.95, .013), (.30, 2.215, .009)):
            pipe([(NOSE_WELL[1] + .03, s * y, z), (4.3, s * y, z + .004), (NOSE_WELL[0] - .03, s * y, z)], r, "M_Celik" if s > 0 else "M_Hortum", sides=6)
    for x in (3.9, 4.4, 4.9):
        box(x - .012, x + .012, -.44, .44, 2.19, 2.238, "M_YuvaBeyaz")
    return body, skin, doors


def leg(H, K, A, side_out, r, width, share, name, tail, links, fork=False):
    """Bir bacak: mil, kovan, piston, dingil, makas, frenler, hortumlar, çapraz. side_out: tekerleğin baktığı yan."""
    way, low = (K - H).normalized(), H.lerp(K, share)
    n = (low - H).length
    b = lambda part: name + part + tail
    k = r / .53
    big = .083 if not fork else .062
    rod(H + Vector((0, -.16, 0)), H + Vector((0, .16, 0)), .040, "M_InisTakimi", sides=18, bone=b("Leg"))
    lathe([(big + .006, -.04), (big + .012, 0), (big + .012, .16), (big, .22), (big, n - .06), (big + .012, n - .05), (big + .012, n), (big - .014, n + .012), (0, n + .012)], H, "M_InisTakimi", axis=way, sides=26, bone=b("Strut"))
    hull([H + Vector((0, q, .015)) for q in (-.14, .14)] + [H.lerp(K, .24) + Vector((0, q, 0)) for q in (-.04, .04)] + [H + Vector((.045, q, -.03)) for q in (-.13, .13)] + [H.lerp(K, .24) + Vector((.04, q, 0)) for q in (-.035, .035)], "M_InisTakimi", sym=False, bevel=.01, bone=b("Strut"))
    rod(low - way * .12, K, big * (.76 if not fork else .50), "M_Krom", sides=20, bone=b("Oleo"))
    lathe([(big * .9, -.05), (big + .004, -.03), (big + .004, .04), (big * .7, .07), (0, .07)], K, "M_InisTakimi", axis=way, sides=22, bone=b("Oleo"))
    if fork:  # tek kollu çatal: kol tekerleğin sağındadır
        pipe(kabuk.curve([K + Vector((0, .02, 0)), K + Vector((0, -.07, -.004)), K + Vector((0, -.128, -.05)), A + Vector((0, -.145, .26)), A + Vector((0, -.145, .05))], 5), .030, "M_InisTakimi", sides=12, bone=b("Oleo"))
        sheet([(A.x - .05, A.z + .10), (A.x + .05, A.z + .10), (A.x + .045, A.z - .055), (A.x - .045, A.z - .055)], A.y - .172, A.y - .112, "y", "M_InisTakimi", bevel=.008, bone=b("Oleo"))
        hull([A + Vector((q, y, z)) for q in (-.02, .02) for y, z in ((-.16, .24), (-.16, .13), (-.25, .13), (-.25, .16))], "M_InisTakimi", sym=False, bevel=.006, bone=b("Oleo"))
        rod(A + Vector((0, -.16, 0)), A + Vector((0, .07, 0)), .024, "M_Celik", sides=14, bone=b("Oleo"))
    else:
        box(K.x - .085, K.x + .085, K.y - .088, K.y + .088, K.z - .095, K.z + .095, "M_InisTakimi", bevel=.02, bone=b("Oleo"))
        rod(K, A - Vector((0, side_out * .10, 0)), .062, "M_InisTakimi", end=.052, sides=18, bone=b("Oleo"))
        rod(A - Vector((0, side_out * .20, 0)), A + Vector((0, side_out * .12, 0)), .036, "M_Celik", sides=18, bone=b("Oleo"))
        lathe([(.225, -.03), (.235, -.015), (.235, .04), (.15, .05), (.08, .05)], A - Vector((0, side_out * .135, 0)), "M_Fren", axis=(0, side_out, 0), sides=34, bone=b("Oleo"))
        for q in range(8):
            t = 2 * math.pi * q / 8
            lathe([(.026, -.022), (.026, .022), (.016, .03), (0, .03)], A + Vector((.17 * math.cos(t), -side_out * .175, .17 * math.sin(t))), "M_Celik", axis=(0, -side_out, 0), sides=12, bone=b("Oleo"))
    aircraft_tyre(*A, r, width, .56, b("Wheel"), out=side_out)
    up, down, e, length, look = links
    for a_, b_, bone, wide in ((up, e, b("TorqU"), True), (e, down, b("TorqD"), False)):
        for q in (-1, 1):
            rod(a_ + Vector((0, q * (.05 if wide else .018) * k ** .5, 0)), b_ + Vector((0, q * (.018 if wide else .05) * k ** .5, 0)), .013 * k ** .3, "M_InisTakimi", sides=8, bone=bone)
        rod(a_ - Vector((0, .055, 0)), a_ + Vector((0, .055, 0)), .015, "M_Celik", sides=10, bone=bone)
    pipe(kabuk.curve([H + Vector((-.03, .07, -.05)), H.lerp(K, .3) + Vector((-big - .012, .02, 0)), low + Vector((-big - .02, .01, 0)), low.lerp(K, .5) + Vector((-.13, .02, 0)), K + Vector((-.06, .03, .02))]), .009, "M_Hortum", sides=6, bone=b("Strut"))


def brace(a, b, name, tail, r=.040):
    d, n = (b - a).normalized(), (b - a).length
    lathe([(r - .004, -.04), (r, 0), (r - .003, .52 * n), (r + .006, .53 * n), (r + .006, .56 * n), (.6 * r, .57 * n), (0, .57 * n)], a, "M_InisTakimi", axis=d, sides=18, bone=name + "JackA" + tail)
    rod(b, b - d * .54 * n, .55 * r, "M_Krom", sides=14, bone=name + "JackB" + tail)
    lathe([(.8 * r, -.04), (.8 * r, .04)], b, "M_InisTakimi", axis=(0, 1, 0), sides=14, bone=name + "JackB" + tail)


SHARE, NOSE_SHARE, LINK, NOSE_LINK = .84, .877, .205, .155


def main_points():
    H, K = MAIN["hinge"], MAIN["knee"]
    low = H.lerp(K, SHARE)
    up, down = low + Vector((-.115, 0, .04)), K + Vector((-.115, 0, -.02))
    return H, K, MAIN["axle"], low, up, down


def nose_points():
    H, A = NOSE["hinge"], NOSE["axle"]
    K = A + Vector((.006, 0, .42))
    low = H.lerp(K, NOSE_SHARE)
    return H, K, A, low, low + Vector((-.082, 0, .05)), K + Vector((-.082, 0, 0))


def gear():
    flip = lambda s: (lambda v: Vector((v.x, s * v.y, v.z)))
    for s, side in ((1, "_L"), (-1, "_R")):
        f = flip(s)
        H, K, A, low, up, down = (f(v) for v in main_points())
        e = elbow(up, down, LINK, LINK, (-1, 0, 0))
        bones["MainLeg" + side], bones["MainStrut" + side], bones["MainOleo" + side], bones["MainWheel" + side] = ("Root", tuple(H)), ("MainLeg" + side, tuple(H)), ("MainStrut" + side, tuple(low)), ("MainOleo" + side, tuple(A))
        bones["MainTorqU" + side], bones["MainTorqD" + side] = ("MainStrut" + side, tuple(up)), ("MainTorqU" + side, tuple(e))
        a, b = (f(v) for v in MAIN["brace"])
        bones["MainJackA" + side], bones["MainJackB" + side] = ("Root", tuple(a)), ("Root", tuple(b))
        leg(H, K, A, s, .529, .30, SHARE, "Main", side, (up, down, e, LINK, None))
        brace(a, b, "Main", side)
    H, K, A, low, up, down = nose_points()
    e = elbow(up, down, NOSE_LINK, NOSE_LINK, (-1, 0, 0))
    bones["NoseLeg"], bones["NoseStrut"], bones["NoseOleo"], bones["NoseWheel"] = ("Root", tuple(H)), ("NoseLeg", tuple(H)), ("NoseStrut", tuple(low)), ("NoseOleo", tuple(A))
    bones["NoseTorqU"], bones["NoseTorqD"] = ("NoseStrut", tuple(up)), ("NoseTorqU", tuple(e))
    a, b = NOSE["brace"]
    bones["NoseJackA"], bones["NoseJackB"] = ("Root", tuple(a)), ("Root", tuple(b))
    leg(H, K, A, 1, .30, .17, NOSE_SHARE, "Nose", "", (up, down, e, NOSE_LINK, None), fork=True)
    brace(a, b, "Nose", "", .030)
    # Farlar burun bacağındaki kolun iki ucundadır
    at = H.lerp(K, .69)
    box(at.x + .035, at.x + .075, -.235, .235, at.z - .036, at.z + .036, "M_InisTakimi", bevel=.006, bone="NoseStrut")
    box(at.x - .07, at.x + .05, -.085, .085, at.z - .05, at.z + .05, "M_InisTakimi", bevel=.012, bone="NoseStrut")
    for y in (-.175, .175):
        p = at + Vector((.095, y, 0))
        lathe([(.020, -.05), (.052, -.035), (.056, .02), (.050, .026), (.046, .014), (0, .014)], p, "M_InisTakimi", axis=(1, 0, 0), sides=28, bone="NoseStrut")
        lathe([(.045, .016), (.030, .024), (0, .027)], p, "M_InisFari", axis=(1, 0, 0), sides=24, bone="NoseStrut")


def gear_clip():
    """Bacaklar öne toplanır. Tekerlek kapakları yalnız geçişte açılır; bacağın kendi kapakları takım açıkken asılı kalır, en son kapanır."""
    clip = Clip(121)
    nh = NOSE["hinge"]
    for f in range(121):
        t = f / 120
        go, shut = ease((t - .16) / .62), ease((t - .78) / .22)
        swing = ease(t / .16) * (1 - shut)     # geçiş kapakları: 0 kapalı, 1 açık
        for s, side in ((1, "_L"), (-1, "_R")):
            place = lambda v: Vector((v.x, s * v.y, v.z))
            H, (a, b) = place(MAIN["hinge"]), (place(v) for v in MAIN["brace"])
            turn = about(H, (0, 1, 0), math.radians(MAIN["up"]) * go)
            clip.put("MainLeg" + side, f, turn)
            clip.put("MainJackA" + side, f, aim(a, b, a, turn @ b))
            clip.put("MainJackB" + side, f, aim(b, a, turn @ b, a))
            hinge = (0, s * HINGE[0], HINGE[1])
            clip.put("MainDoor" + side, f, about(hinge, (1, 0, 0), -s * math.radians(OPEN) * shut))
            clip.put("MainLegDoor" + side, f, about(hinge, (1, 0, 0), s * math.radians(OPEN) * swing))
            hinge = (0, s * NOSE_Y, 1.482)
            clip.put("NoseDoor" + side, f, about(hinge, (1, 0, 0), -s * math.radians(NOSE_OPEN) * shut))
            clip.put("NoseFront" + side, f, about(hinge, (1, 0, 0), s * math.radians(NOSE_OPEN) * swing))
        turn = about(nh, (0, 1, 0), math.radians(NOSE["up"]) * go)
        a, b = NOSE["brace"]
        clip.put("NoseLeg", f, turn)
        clip.put("NoseJackA", f, aim(a, b, a, turn @ b))
        clip.put("NoseJackB", f, aim(b, a, turn @ b, a))
    return clip


def oleo_clip(frames=61):
    """Klibin başı en sıkışık, sonu serbest, ortası yerde duruş (fizikteki yol: ana ±10 cm, burun ±8,5 cm)."""
    clip = Clip(frames)
    for f in range(frames):
        t = 2 * f / (frames - 1) - 1
        for name, tails, pts, link, travel in (("Main", ("_L", "_R"), main_points(), LINK, .10), ("Nose", ("",), nose_points(), NOSE_LINK, .085)):
            H, K, A, low, up, down = pts
            way = (K - H).normalized()
            go = way * (t * travel / abs(way.z))
            e, g = elbow(up, down, link, link, (-1, 0, 0)), elbow(up, down + go, link, link, (-1, 0, 0))
            for tail in tails:
                m = Matrix.Diagonal((1, -1 if tail == "_R" else 1, 1, 1))
                clip.put(name + "Oleo" + tail, f, m @ Matrix.Translation(go) @ m)
                clip.put(name + "TorqU" + tail, f, m @ aim(up, e, up, g) @ m)
                clip.put(name + "TorqD" + tail, f, m @ aim(e, down, g, down + go) @ m)
    return clip


# --- Kanatlar ve kuyruk ---
def surfaces():
    up = (0, 0, 1)
    def rows(ys, front, back):
        return [((lead(y), y, WING_Z), (trail(y), y, WING_Z), ratio(y), up, (lead(y) - front(y)) / (lead(y) - trail(y)), (lead(y) - back(y)) / (lead(y) - trail(y))) for y in ys]
    for name, line in (("Slat", SLAT), ("Flap", FLAP), ("Aileron", AILERON)):
        for s, side in ((1, "_L"), (-1, "_R")):
            bones[name + side] = ("Root", (line[0][0], s * line[0][1], WING_Z))
    slat, flap, ail = (lambda y: on(SLAT, y)), (lambda y: on(FLAP, y)), (lambda y: on(AILERON, y))
    grid = lambda a, b, n: list(np.linspace(a, b, n))
    plank(rows([2.449, 2.553], lead, lambda y: slat(y) - .02), "M_Boya", mirror=True, points=12)
    plank(rows(grid(2.560, 6.55, 9), lead, lambda y: slat(y) + .004), "M_Boya", "Slat_L", mirror=True, points=12)
    plank(rows([6.556, 6.62, 6.67, 6.70], lead, lambda y: slat(y) - .02), "M_Boya", mirror=True, points=12)
    plank(rows(grid(2.449, 4.87, 6), lambda y: slat(y) - .003, lambda y: flap(y) + .012), "M_Boya", mirror=True, points=14, cove=.8)
    plank(rows(grid(4.87, 6.425, 4), lambda y: slat(y) - .003, lambda y: ail(y) + .012), "M_Boya", mirror=True, points=14, cove=.8)
    plank(rows([6.425, 6.55, 6.65, 6.70], lambda y: slat(y) - .003, trail), "M_Boya", mirror=True, points=14)
    plank(rows(grid(2.462, 4.865, 6), flap, trail), "M_Boya", "Flap_L", nose=.9, mirror=True, points=12)
    plank(rows(grid(4.885, 6.415, 4), ail, trail), "M_Boya", "Aileron_L", nose=.9, mirror=True, points=12)
    for y, long, deep, wide in ((3.32, 1.0, .115, .045), (5.05, .85, .10, .040)):  # eyleyici kaplamaları
        x = on(FLAP if y < 4.88 else AILERON, y)
        hull([(x + .62 * long, y, WING_Z - .06), (x - .38 * long, y, WING_Z - .03), (x + .2, y + wide, WING_Z - deep), (x + .2, y - wide, WING_Z - deep), (x - .1, y + .7 * wide, WING_Z - deep * .8), (x - .1, y - .7 * wide, WING_Z - deep * .8), (x + .35, y, WING_Z - .04)], "M_BoyaParca", sym=False, mirror=True, bevel=.008)
    # Kanat dibindeki geniş kaplama (karşıdan fotoğrafta y=2,0-2,7)
    first = len(parts)
    Shell([(-1.75, 2.16, 2.30, .03, 2.24, 2, 2, 0, 2.42), (-2.2, 2.05, 2.30, .19, 2.20, 2, 2.4, 0, 2.42), (-2.9, 1.985, 2.30, .29, 2.18, 2, 2.6, 0, 2.42), (-4.2, 1.985, 2.30, .30, 2.18, 2, 2.6, 0, 2.42), (-5.1, 2.06, 2.30, .22, 2.20, 2, 2.4, 0, 2.42), (-5.62, 2.20, 2.30, .06, 2.26, 2, 2, 0, 2.42)], 36, .15).solid("M_Boya", mirror=True)
    for o, _ in parts[first:]:
        tag(o, 2)
    # Dışa açık dikey kuyruklar
    z0, z1 = 2.60, 5.0
    q = lambda z: (z - 2.74) / (5.0 - 2.74)
    y_ = lambda z: lerp(1.50, 2.38, q(z))
    f, b, h = (lambda z: lerp(-6.35, -8.45, q(z))), (lambda z: lerp(-9.02, -9.42, q(z))), (lambda z: lerp(-8.42, -8.98, (z - 3.12) / (5.0 - 3.12)))
    n = Vector((0, 2.26, -.88)).normalized()
    thick = lambda z: lerp(.050, .040, q(z))
    cut = lambda z, line: (f(z) - line(z)) / (f(z) - b(z))
    fin = lambda zs, s0, s1: [((f(z), y_(z), z), (b(z), y_(z), z), thick(z), n, s0(z), s1(z)) for z in zs]
    plank(fin(grid(z0, 3.115, 4), lambda z: 0.0, lambda z: 1.0), "M_Boya", mirror=True, points=18, ada=3)
    plank(fin(grid(3.115, 4.90, 7), lambda z: 0.0, lambda z: cut(z, h) - .004), "M_Boya", mirror=True, points=18, ada=3, cove=.8)
    plank(fin([4.90, 4.96, 4.99, 5.0], lambda z: .03 + 3 * max(z - 4.93, 0), lambda z: 1.0 - .8 * max(z - 4.95, 0)), "M_Boya", mirror=True, points=18, ada=3)
    for s, side in ((1, "_L"), (-1, "_R")):
        bones["Rudder" + side] = ("Root", (h(3.12), s * y_(3.12), 3.12))
        bones["Stab" + side] = ("Root", (-8.75, s * 2.02, WING_Z))
    plank(fin(grid(3.125, 4.892, 6), lambda z: cut(z, h), lambda z: 1.0), "M_Boya", "Rudder_L", nose=.9, mirror=True, points=12, ada=3)
    # Yatay kuyruk: bütünüyle döner
    fore, aft = (lambda y: lerp(-7.40, -9.12, (y - 2.02) / 2.38)), (lambda y: lerp(-9.80, -10.15, (y - 2.02) / 2.10) if y < 4.12 else lerp(-10.15, -9.86, (y - 4.12) / .28))
    plank([((fore(y), y, WING_Z), (aft(y), y, WING_Z), lerp(.050, .034, (y - 2.02) / 2.38), up) for y in (2.035, 2.6, 3.2, 3.8, 4.12, 4.26, 4.36, 4.40)], "M_Boya", "Stab_L", mirror=True, points=18, ada=1)
    lathe([(.045, -.05), (.052, 0), (.052, .05)], (-8.75, 2.0, WING_Z), "M_Celik", axis=(0, 1, 0), sides=26, mirror=True, bone="Stab_L")
    # Kuyruk kirişleri, lülelerin arasındaki yassı kuyruk, motor kaportalarının ucu
    Shell([(-5.5, 2.20, 2.56, .20, 2.36, 2.4, 2.4, 0, 1.62), (-6.0, 2.10, 2.695, .30, 2.36, 2.7, 2.7, 0, 1.62), (-6.5, 2.05, 2.76, .345, 2.36, 3, 3, 0, 1.62), (-7.0, 2.04, 2.755, .35, 2.36, 3, 3, 0, 1.64), (-8.0, 2.09, 2.69, .325, 2.36, 3, 3, 0, 1.68), (-8.8, 2.15, 2.62, .30, 2.36, 3, 3, 0, 1.70), (-9.4, 2.235, 2.51, .255, 2.36, 2.8, 2.8, 0, 1.73), (-9.75, 2.315, 2.415, .17, 2.36, 2.5, 2.5, 0, 1.76), (-9.92, 2.345, 2.375, .05, 2.36, 2, 2, 0, 1.78)], 48, .12).solid("M_Boya", mirror=True)
    hull([(-7.9, .26, 2.68), (-7.9, .20, 1.90), (-7.9, .10, 2.68), (-8.75, .20, 2.42), (-8.75, .20, 2.22), (-9.0, .12, 2.36), (-9.0, .12, 2.30)], "M_Boya", bevel=.012)
    for s, side in ((1, "_L"), (-1, "_R")):
        at = (JETS[0][0], s * .80, JETS[0][2])
        lathe([(.555, .34), (.565, .10), (.556, .015), (.54, .0), (.52, .0), (.52, .34)], at, "M_NozulDikis", axis=(1, 0, 0), sides=64)
        nozzle(at, HINGE_R, EXIT_R, PETAL, suffix=side)
    for y in (3.0, 3.8, 4.6, 5.5, 6.1):
        rod((trail(y) + .01, y, WING_Z), (trail(y) - .17, y, WING_Z - .01), .0035, "M_MatSiyah", end=.0015, sides=5, mirror=True)


def fittings(skin):
    # Kanopinin önündeki kızılötesi arayıcı: köşeli, kehribar pencereli
    base = [(7.16, .20, 3.02), (7.70, .135, 2.90), (7.10, .19, 3.0), (7.10, .10, 3.145), (7.28, .115, 3.150), (7.52, .155, 2.985)]
    hull(base + [(7.0, .08, 3.05)], "M_BoyaParca", bevel=.008)
    for a, b, c, d in (((7.315, .008, 3.148), (7.300, .108, 3.138), (7.530, .142, 2.992), (7.560, .008, 2.990)),):
        for s in (1, -1):
            pts = [Vector((x + .012, s * y, z + .010)) for x, y, z in (a, b, c, d)]
            bm = bmesh.new()
            top, low = [bm.verts.new(p) for p in pts], [bm.verts.new(p - Vector((.02, 0, .02))) for p in pts]
            bm.faces.new(top[::s]), bm.faces.new(low[::-s])
            for i in range(4):
                bm.faces.new((top[i], low[i], low[(i + 1) % 4], top[(i + 1) % 4])[::s])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            add(bm, "M_KehribarCam")
    # Burun altındaki hedefleme penceresi
    hull([(8.0, .10, 1.70), (7.86, .20, 1.66), (7.05, .22, 1.58), (6.85, .10, 1.55), (7.72, .15, 1.555), (7.15, .16, 1.475), (7.72, .05, 1.545)], "M_KehribarCam", bevel=.006)
    hull([(8.02, .10, 1.72), (7.86, .225, 1.68), (7.05, .245, 1.59), (6.80, .10, 1.57), (6.80, .08, 1.54), (7.05, .235, 1.565), (7.84, .215, 1.645)], "M_BoyaParca", bevel=.004)
    for s in (1, -1):  # burnun iki yanındaki hız uçları ve açı ölçerler
        p = drape(skin, "yan", [(8.05, 2.10)], s, 0, closed=False)
        if p:
            pipe([p[0], p[0] + Vector((.02, s * .055, -.01)), p[0] + Vector((.15, s * .065, -.01))], .010, "M_BoyaKoyu", sides=8)
        p = drape(skin, "yan", [(7.35, 2.20)], s, 0, closed=False)
        if p:
            lathe([(.034, -.01), (.030, .012), (.013, .08), (0, .11)], p[0], "M_Celik", axis=(.1, s, 0), sides=14)
        patch(skin, "yan", rect(6.55, 6.98, 2.36, 2.41, .012), "M_FormasyonIsik", s, .004)
        patch(skin, "yan", [(3.86, 2.80), (3.58, 2.71), (3.40, 2.71), (3.68, 2.80)], "M_MatSiyah", s, .003)      # güvertedeki hava çıkışı
        louvres(skin, "yan", -4.55, -4.10, 1.80, 1.93, 6, s, .006, "M_BoyaKoyu")
        # Kanat ucu ışıkları
        look = "M_KirmiziIsik" if s > 0 else "M_YesilIsik"
        lathe([(0, .06), (.024, .045), (.034, 0), (.034, -.10), (0, -.10)], (-5.06, s * 6.675, WING_Z), look, axis=(1, 0, 0), sides=14)
        lathe([(0, .05), (.020, .035), (.028, 0), (.028, -.09), (0, -.09)], (-5.98, s * 6.66, WING_Z), "M_BeyazIsik", axis=(-1, 0, 0), sides=14)
    beacon((-.55, 0, 3.275), 1, .045)
    tail_light((-9.01, 0, 2.33), .022)
    for x, y, h, c in ((1.75, 0, .19, .26), (6.1, 0, .13, .20)):
        z = 1.46 if x < 3 else 1.50
        sheet([(x + c / 2, z + .012), (x + .1 * c, z - h), (x - .45 * c, z - h), (x - c / 2, z + .012)], y - .007, y + .007, "y", "M_BoyaKoyu", bevel=.002)
    blade_antenna(skin, "ust", .6, 0, 1, .16, .26, "M_BoyaKoyu")


def kaan(store):
    glass = Bubble(CANOPY, 48, .1)
    interior(os.path.join(store, OLD), [((5.1, .55, 2.925), (5.3, .75, 3.09), (0, -.11, -.02), 1.0), ((4.35, -.80, 2.55), (6.45, .80, 3.64), (0, 0, 0), 1.0)], glass)
    old = parts[0]
    looks(TOP, (0.50, 0.51, 0.50))
    relook("M_HavaKanali", (0.27, 0.28, 0.29), 0.42)
    relook("M_KehribarCam", (0.50, 0.21, 0.025), 0.06)
    bones["Canopy"] = ("Root", (3.05, 0, 3.20))
    parts.clear()
    body, skin, doors = fuselage()
    parts.append(old)
    for s in (1, -1):  # yan konsollar: eskileri bu gövdeye sığmayacak kadar genişti
        sheet([(4.70, 2.56), (4.70, 2.80), (4.76, 2.893), (5.99, 2.893), (5.99, 2.56)], s * .625 - .145, s * .625 + .145, "y", "M_KokpitSiyah", bevel=.008)
        box(4.70, 6.02, s * .465 - .012, s * .465 + .012, 2.56, 2.905, "M_KokpitGri", bevel=.005)
    canopy()
    side_intake()
    surfaces()
    gear()
    fittings(skin)
    return {"paint": lambda shape, folder, name: coat(body, folder, name), "doors": doors,
            "clips": {"InisTakimi_Kapa": gear_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip(JETS[0], HINGE_R, suffixes=("_L", "_R"), centres=JETS)}}


# --- Boya ---
def zigzag(a, b, teeth, deep, side=1):
    """a'dan b'ye testere dişli çizgi: radar yansıtmayan kapakların kenarı."""
    a, b = np.array(a, float), np.array(b, float)
    n = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a) * deep * side
    return [tuple(a + (b - a) * k / (2 * teeth) + (n if k % 2 else 0)) for k in range(2 * teeth + 1)]


def turned(c, words, a, b, angle, *how):
    """Döndürülmüş yazı."""
    plain, k = kabuk.letters, np.array([[math.cos(angle), math.sin(angle)], [-math.sin(angle), math.cos(angle)]])
    kabuk.letters = lambda *v: plain(*v) @ k
    try:
        c.text(words, a, b, *how)
    finally:
        kabuk.letters = plain


def bay(c, x0, x1, y0, y1, teeth=2, deep=.10, middle=False):
    """Uçları testere dişli büyük kapak."""
    ends = zigzag((x1, y0), (x1, y1), teeth, deep, -1) + zigzag((x0, y1), (x0, y0), teeth, deep, -1)
    c.plate(ends, .25)
    c.groove(ends, .006, 2.2, True)
    if middle:
        c.groove([(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)], .005, 1.8)


def coat(body, folder, name):
    black, ink = (0.016, 0.017, 0.018), (0.060, 0.066, 0.073)
    def hexagon(c, x, y, w, h):
        o = [(x - w, y), (x - .55 * w, y + h), (x + .55 * w, y + h), (x + w, y), (x + .55 * w, y - h), (x - .55 * w, y - h)]
        c.plate(o, .25)
        c.groove(o, .0036, 1.2, True)
        c.rivets([(x + (px - x) * .88, y + (py - y) * .80) for px, py in o], .05, .0034, .28, True)

    def sides(c, s):
        c.groove(zigzag((8.42, 1.62), (8.42, 2.42), 2, .14), .006, 2.2)                                # burun konisi
        bay(c, 1.75, -.55, 1.66, 2.02, 2, .10, True)                                                   # yan silah yuvası
        for x in (6.86, 5.9, 5.12):
            c.groove(zigzag((x, 1.45), (x, 2.42), 2, .07), .0036, 1.2)
        for x in (2.05, .2, -1.6, -4.0, -5.3, -6.45, -7.3):
            c.groove(zigzag((x, 1.40), (x, 2.24), 2, .06), .0034, 1.1)
        o = [(7.9, 1.86), (7.05, 1.80), (6.95, 2.02), (7.05, 2.26), (7.75, 2.24)]                        # yan burun dizileri
        c.plate(o, .25), c.groove(o, .0036, 1.2, True)
        o = [(6.62, 1.72), (5.45, 1.68), (5.30, 1.95), (5.45, 2.24), (6.50, 2.26), (6.72, 2.0)]
        c.plate(o, .25), c.groove(o, .0036, 1.2, True)
        for x, y, w, h in ((-2.0, 1.95, .16, .07), (-3.75, 1.86, .20, .10), (-4.35, 2.05, .13, .06), (-5.75, 1.98, .20, .09), (3.1, 1.85, .16, .10), (-6.9, 2.02, .16, .08)):
            hexagon(c, x, y, w, h)
        # Kanopinin dibi ve arkasındaki kaporta
        c.groove([(6.86, 3.03), (6.0, 3.048), (5.0, 3.066), (3.75, 3.075), (3.42, 3.33), (3.06, 3.62)], .006, 2.2)
        c.groove([(2.6, 2.75), (2.3, 3.10), (2.1, 3.50)], .0036, 1.2)
        c.groove([(.4, 2.70), (.2, 3.0), (.1, 3.30)], .0034, 1.1)
        c.fill([(5.55, 2.79), (5.37, 2.79), (5.37, 2.69), (5.55, 2.69)], AMBER, .85)
        c.text("KURTARMA", 5.02, 2.715, .055, black, .8)
        for words, x, z, size, colour in (("TEHLİKE", 4.45, 2.90, .030, (.42, .03, .02)), ("HAVA ALIĞI", 3.10, 2.08, .045, (.42, .03, .02)), ("BASMAYIN", 2.2, 2.42, .030, black), ("DIŞ GÜÇ", 4.0, 1.62, .020, black), ("KALDIRMA NOKTASI", -4.9, 1.75, .020, black), ("TOPRAKLAMA", -.9, 1.60, .018, black)):
            c.text(words, x, z, size, colour, .7)
        c.text("24-001", -2.6, 1.78, .085, ink, .9)
        return [(rect(5.12, 5.9, 1.4, 2.5, .01), 1.05), (rect(-1.6, .2, 1.4, 2.24, .01), .95), (rect(-5.3, -4.0, 1.4, 2.24, .01), 1.05), (rect(.4, 2.3, 2.65, 3.5, .01), .97)]

    def top(c, s):
        c.groove(zigzag((8.42, -.80), (8.42, .80), 4, .14), .006, 2.2)
        for x, w in ((2.2, 1.9), (.35, 2.1), (-1.35, 2.3), (-3.1, 2.3), (-4.7, 2.3), (-6.2, 2.1), (-7.3, 1.6)):
            c.groove(zigzag((x, -w), (x, w), 7, .09), .0036, 1.2)
        for k in (1, -1):
            c.groove([(2.2, k * .52), (-7.9, k * .52)], .0034, 1.1)
            c.rivets([(2.2, k * .54), (-7.9, k * .54)], .05, .0034, .28)
            c.groove([(1.6, k * 1.45), (-6.3, k * 1.62)], .0034, 1.1)
            c.groove([(4.9, k * 1.02), (3.9, k * 1.74), (-.9, k * 2.38)], .005, 1.4)
            for x, y, w, h in ((1.35, .26, .30, .15), (-.6, 1.05, .34, .18), (-2.2, .26, .32, .15), (-2.25, 1.10, .40, .22), (-3.9, 1.05, .36, .20), (-5.4, .27, .30, .15), (-5.5, 1.10, .30, .18), (-1.9, 1.95, .26, .13), (-4.2, 1.98, .30, .13)):
                hexagon(c, x, k * y, w, h)
            for a, b in (((1.4, 1.75), (-5.5, 2.12)),):
                c.groove([(a[0], k * a[1]), (b[0], k * b[1])], .012, .05, False, .5)
            c.text("BASMAYIN", .6, k * 1.92, .045, black, .55)
            c.text("BASMAYIN", -8.6, k * 1.70, .035, black, .5)
        rng = np.random.default_rng(23)
        for k in (1, -1):  # adı ve arkasından kanada doğru dağılan çizgiler
            turned(c, "KAAN", 1.62, k * 1.24, math.pi if k > 0 else 0, .34, black, .93, 1.12)
            turned(c, "TÜRK SAVAŞ UÇAĞI", 1.62, k * 1.33, math.pi if k > 0 else 0, .055, black, .8, 1.25)
            for i in range(15):
                y, x = .84 + .088 * i, .70 - 1.1 * abs(i / 7 - 1) * rng.uniform(.5, 1) - .4 * rng.uniform()
                while x > -4.7:
                    long, fade = rng.uniform(.10, .75), float(np.interp(x, [-4.8, -1.2], [.10, .60]))
                    if rng.uniform() < .62:
                        c.fill([(x, k * y), (x - long, k * y), (x - long - .03, k * (y + .055)), (x - .03, k * (y + .055))], (.44, .47, .49) if rng.uniform() < .72 else (.115, .128, .142), fade)
                    x -= long + rng.uniform(.05, .55)
        half = [(3.96, .57), (3.47, .54), (3.30, .35), (3.19, .15)]                                      # camın altında kalan güverte koyudur
        c.fill(half + [(x, -y) for x, y in half[::-1]], (.020, .021, .022), 1.0)
        o = [(-.95, .20), (-1.55, .20), (-1.70, 0), (-1.55, -.20), (-.95, -.20), (-.80, 0)]             # havada yakıt ikmal kapağı
        c.plate(o, .4), c.groove(o, .006, 2.2, True)
        for k in (1, -1):
            c.fill([(-.35, k * .235), (-.80, k * .205), (-.80, k * .225), (-.35, k * .255)], (.42, .42, .41), .7)
        return [(rect(-1.35, .35, .52, 1.5, .01), .95), (rect(-4.7, -3.1, -1.5, -.52, .01), 1.05), (rect(-3.1, -1.35, -.5, .5, .01), 1.04), (rect(-6.2, -4.7, .52, 1.55, .01), .96)]

    def bottom(c, s):
        c.groove(zigzag((8.42, -.80), (8.42, .80), 4, .14), .006, 2.2)
        for k in (1, -1):
            bay(c, 2.45, -1.95, min(k * .035, k * .72), max(k * .035, k * .72), 3, .09)                  # ana silah yuvası
            c.groove([(2.45, k * .375), (-1.95, k * .375)], .005, 1.8)
            c.groove(rect(WELL_X[1], MID_X, min(k * .93, k * 1.76), max(k * .93, k * 1.76), .01), .006, 2.2, True)
            c.groove(rect(MID_X, WELL_X[0], min(k * .93, k * 1.76), max(k * .93, k * 1.76), .01), .006, 2.2, True)
            for x0, x1 in ((NOSE_WELL[1], NOSE_MID), (NOSE_MID, NOSE_WELL[0])):
                c.groove(rect(x0, x1, min(0, k * NOSE_Y), max(0, k * NOSE_Y), .01), .006, 2.0, True)
            for x, y, w, h in ((1.4, 1.20, .30, .14), (.2, 1.22, .26, .12), (-2.6, .40, .34, .18), (-3.9, .45, .40, .22), (-5.2, .60, .40, .24), (-6.3, .75, .32, .20), (6.2, .30, .26, .12), (-4.1, 1.15, .26, .15)):
                hexagon(c, x, k * y, w, h)
        for x, w in ((6.86, .75), (5.9, .85), (2.62, 1.6), (-2.1, .85), (-3.4, 1.8), (-4.6, 1.7), (-5.8, 1.7), (-7.0, 1.5)):
            c.groove(zigzag((x, -w), (x, w), 6, .08), .0036, 1.2)
        for x, y in ((-3.05, .75), (-3.05, -.75), (2.9, 0)):
            c.fill(circle(x, y, .04), (.42, .03, .02), .65)
        return [(rect(-4.6, -3.4, -.85, 0, .01), .95), (rect(-5.8, -4.6, 0, 1.2, .01), 1.05), (rect(5.9, 6.86, -.8, .8, .01), 1.04)]

    def planform(under):
        def draw(c, s):
            for k in (1, -1):
                c.groove([(k * 2.45, SLAT[0][0]), (k * 6.70, SLAT[1][0])], .006, 2.2)
                c.groove([(k * 2.45, FLAP[0][0]), (k * 4.88, FLAP[1][0]), (k * 6.42, AILERON[1][0]), (k * 6.42, -6.1)], .006, 2.2)
                c.groove([(k * 4.88, FLAP[1][0]), (k * 4.88, -6.3)], .006, 2.2)
                for y in np.arange(3.0, 6.5, .60):
                    c.groove([(k * y, lead(y)), (k * y, on(SLAT, y))], .003, .9)
                for y0, y1 in ((2.95, 3.0), (3.75, 3.85), (4.6, 4.7), (5.5, 5.6)):                       # kaburga ekleri
                    line = [(k * y0, on(SLAT, y0)), (k * y1, on(FLAP if y1 < 4.88 else AILERON, y1))]
                    c.groove(line, .0034, 1.1), c.rivets(line, .045, .0034, .28, False, .012)
                for t in (.28, .56, .80):                                                               # kiriş hatları
                    line = [(k * y, lerp(on(SLAT, y), on(FLAP if y < 4.88 else AILERON, y), t)) for y in (2.5, 4.4, 6.5)]
                    c.groove(line, .0034, 1.0), c.rivets(line, .045, .0034, .28, False, .012)
                for y in np.arange(2.75, 6.3, .5):
                    a = on(FLAP if y < 4.88 else AILERON, y)
                    c.rivets([(k * y, a - .05), (k * y, trail(y) + .06)], .045, .0034, .28)
                hexagon(c, k * 3.4, -3.1, .16, .20), hexagon(c, k * 4.3, -4.3, .16, .20), hexagon(c, k * 5.2, -4.95, .13, .16)
                c.text("BASMAYIN", k * 3.5, -5.98, .050, black, .5)
                c.text("BASMAYIN", k * 3.3, lerp(lead(3.3), on(SLAT, 3.3), .7), .035, black, .5)
                roundel(c, k * 4.75, -4.72 if not under else -4.55, .30, RED, WHITE)
            rng, tints = np.random.default_rng(31 + under), []
            for k in (1, -1):
                for y0, y1 in ((2.45, 3.4), (3.4, 4.3), (4.3, 5.2), (5.2, 6.7)):
                    tints.append(([(k * y0, 0), (k * y1, 0), (k * y1, -5.6), (k * y0, -5.6)][::k], 1 + .045 * rng.uniform(-1, 1)))
                tints.append(([(k * 2.45, FLAP[0][0]), (k * 6.42, AILERON[1][0]), (k * 6.42, -6.3), (k * 2.45, -6.6)][::-k], .95))
                tints.append(([(k * 2.45, -.90), (k * 6.7, -4.90), (k * 6.7, -5.35), (k * 2.45, -1.50)][::-k], 1.05))
            return tints
        return draw

    def tailplane(c, s):
        for k in (1, -1):
            for t in (.22, .5, .76):
                line = [(k * 2.03, lerp(-7.40, -9.80, t)), (k * 4.3, lerp(-9.05, -10.10, t))]
                c.groove(line, .0034, 1.0), c.rivets(line, .045, .0034, .28, False, .012)
            for y in (2.55, 3.1, 3.65):
                c.rivets([(k * y, lerp(-7.40, -9.12, (y - 2.02) / 2.38) - .10), (k * y, -9.8)], .045, .0034, .28)
            c.text("BASMAYIN", k * 3.0, -9.55, .045, black, .5)

    def upright(c, s):
        q = lambda z: (z - 2.74) / 2.26
        f, b, h = (lambda z: lerp(-6.35, -8.45, q(z))), (lambda z: lerp(-9.02, -9.42, q(z))), (lambda z: lerp(-8.42, -8.98, (z - 3.12) / 1.88))
        c.groove([(b(3.12), 3.12), (h(3.12), 3.12), (h(4.9), 4.9), (b(4.9), 4.9)], .007, 2.4)
        for t in (.16, .46, .74):
            line = [(lerp(f(z), h(max(z, 3.12)), t), z) for z in (2.85, 4.88)]
            c.groove(line, .0034, 1.1), c.rivets(line, .045, .0034, .28, False, .012)
        for z in (3.25, 3.75, 4.25, 4.65):
            c.rivets([(f(z) - .06, z), (h(z) + .05, z)], .045, .0034, .28)
            c.rivets([(h(z) - .05, z), (b(z) + .05, z)], .045, .0034, .28)
        c.groove(zigzag((f(4.55), 4.55), (h(4.55), 4.55), 3, .06), .0036, 1.2)
        flag(c, lerp(f(4.12), h(4.12), .52), 4.12, .36, RED, WHITE)
        c.text("KAAN", lerp(f(3.62), h(3.62), .55), 3.55, .20, black, .92, 1.1)
        c.text("24-001", lerp(f(3.2), h(3.2), .56), 3.17, .11, ink, .92, 1.05)
        return [([(h(3.12), 3.12), (h(4.9), 4.9), (b(4.9), 4.9), (b(3.12), 3.12)], .95), (rect(-9.6, -8.0, 4.56, 5.1, .01), .93)]

    wave = lambda P, a, b, k: a * noise3(P * (.4, .4, .8), 1.4, k) + b * noise3(P, .4, k + 1)
    def lower(P):
        x, y, z = P[..., 0], np.abs(P[..., 1]), P[..., 2]
        edge = np.interp(x, [-10, -6.4, -.9, 2.4, 3.95, 5.06, 6.5, 8.2, 10.15], [2.355, 2.35, 2.345, 2.244, 2.246, 2.562, 2.52, 2.45, 2.36])
        return smooth(-.006, .006, edge - .012 - z)
    def cloud(P):  # üstte belli belirsiz koyu bulutlar
        return .55 * smooth(.10, .22, wave(P, .6, .12, 41)) * smooth(2.30, 2.40, P[..., 2])
    def radome(P):  # burun konisi üstte bir ton açıktır, sınırı testere dişidir
        return smooth(-.004, .004, P[..., 0] - 8.42 + .14 * (1 - np.abs(((P[..., 1] + .8) / .4 % 1) * 2 - 1))) * smooth(2.38, 2.40, P[..., 2])
    solmus = lambda c, k: tuple(k * v + .012 for v in c)
    spec = {"color": TOP, "faded": solmus(TOP, 1.08), "waves": .20, "age": .32, "rough": .50,
            "camo": [(RADOME, solmus(RADOME, 1.08), radome), ((0.176, 0.194, 0.212), solmus((0.176, 0.194, 0.212), 1.1), cloud), (LOW, solmus(LOW, 1.12), lower)],
            "plumes": [((-4.4, 0, 1.5), (-7.8, 0, 1.8), .5, .9, .22)] + [((-3.2, s * 1.3, 1.5), (-5.5, s * 1.25, 1.66), .12, .26, .25) for s in (1, -1)] + [((-7.6, s * .8, 2.8), (-8.2, s * .8, 2.8), .4, .5, .30) for s in (1, -1)],
            "wear": [((4.6, s * .8, 2.8), .6, .45) for s in (1, -1)] + [((-1.0, s * 1.5, 2.7), 1.0, .28) for s in (1, -1)] + [((3.6, 0, 1.5), .5, .35)]}
    whole, span = (-9.92, 10.20), (1.38, 3.68)
    return paint(folder, name, [
        ("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides),
        ("ust", "ust", (0, 1), whole, (-2.50, 2.50), False, top), ("alt", "alt", (0, 1), whole, (-2.50, 2.50), False, bottom),
        ("on", "on", (1, 2), (-2.1, 2.1), (1.40, 3.68), True, lambda c, s: None),
        ("kanat_ust", "ust", (1, 0), (-6.75, 6.75), (-6.55, -.85), True, planform(False)), ("kanat_alt", "alt", (1, 0), (-6.75, 6.75), (-6.55, -.85), False, planform(True)),
        ("stab_ust", "ust", (1, 0), (-4.45, 4.45), (-10.2, -7.35), True, tailplane), ("stab_alt", "alt", (1, 0), (-4.45, 4.45), (-10.2, -7.35), False, tailplane),
        ("dik_sol", "sol", (0, 2), (-9.5, -6.2), (2.55, 5.03), True, upright), ("dik_sag", "sag", (0, 2), (-9.5, -6.2), (2.55, 5.03), False, upright)], spec, 24)


MODELS = {"KAAN_01": kaan}
