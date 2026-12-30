# F-22A'nın dışı. Hatlar ve panel çizgileri Commons'taki üç görünüş çiziminden okundu (boy 18,92 m, açıklık 13,56 m, yükseklik 5,08 m); hata ~4 cm.
# Takımın yeri aynı uçağın takımı açık çiziminden ölçüldü. Yuvaların içi, yazılar ve numaralar göz kararıdır.
# Tablolar çizimin ekseninde yazılır (x burunda 0, z karnın en altında 0); X ve Z modele taşır, eski kokpit yerinde kalır.
import ucak_genel
from ucak_genel import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_04/Savas_04.blend"
X, Z = (lambda x: x + 8.42), (lambda z: z + .98)
GREY, DARK, TAPE = (.205, .222, .236), (.142, .156, .168), (.245, .262, .275)
ROOT, BUTT = 2.45, -6.6
LIP = [(-4.80, .93, 1.115), (-5.62, 1.88, .985), (-6.25, 1.16, .075), (-5.52, .42, .235)]
moved = lambda line: [(X(a), Z(b)) for a, b in line]
at3 = lambda t: [(X(a), b, Z(c)) for a, b, c in t]
WZ = lambda y: 1.085 - .067 * (y - 2.4) / 1.0 * .62           # kanat dışa doğru hafifçe iner
lead = lambda y: lerp(-8.80, -12.67, (y - 2.58) / 4.20)
trail = lambda y: lerp(-15.54, -14.54, (y - 3.02) / 3.0) if y < 6.02 else lerp(-14.54, -13.78, (y - 6.02) / .76)
ratio = lambda y: lerp(.050, .038, (y - ROOT) / 4.3)
lift = lambda r: (X(r[0]), *[(p[0], Z(p[1]), p[2]) for p in r[1:]])


def rows():
    out = [keel(*r) for r in ((-.015, .715, .745, .014, .73), (-.12, .660, .790, .080, .735), (-.35, .575, .905, .195, .755), (-.7, .500, 1.010, .325, .785), (-1.2, .385, 1.150, .500, .830), (-1.6, .305, 1.255, .610, .865))]
    for x, zb, zt, w, zc, *p in ((-2.0, .255, 1.355, .700, .900, (.600, 1.12), (.420, 1.300), (.20, 1.345)), (-2.6, .190, 1.440, .745, .945, (.655, 1.18), (.500, 1.390), (.27, 1.432)), (-3.2, .155, 1.475, .785, .985, (.710, 1.23), (.575, 1.430), (.32, 1.470)),
                                 (-3.8, .150, 1.560, .830, 1.020, (.765, 1.27), (.625, 1.500), (.34, 1.555)), (-4.4, .145, 1.640, .885, 1.060, (.830, 1.31), (.650, 1.570), (.36, 1.632))):
        out.append(keel(x, zb, zt, w, zc, *p))
    side = lambda q: [(.36, .0), (.46, .30 + q), (.66, .66), (.86, .99)]
    thin = lambda x, b, w, z, p7, p8, p9, top: slice_(x, b, (.34, b + .004), *side(0)[1:], (w, z - .02, z + .02), p7, p8, p9, top)
    out += [thin(-4.85, .142, .945, 1.09, (.88, 1.33), (.660, 1.620), (.37, 1.70), 1.710), thin(-5.4, .137, .985, 1.12, (.92, 1.37), (.670, 1.680), (.37, 1.86), 1.900), thin(-5.75, .134, 1.00, 1.13, (.94, 1.385), (.680, 1.690), (.37, 1.96), 2.020), thin(BUTT + .012, .080, 1.00, 1.15, (.95, 1.585), (.66, 1.763), (.38, 1.930), 1.982)]
    h = lambda x: max(float(half((lead(ROOT) - x) / (lead(ROOT) - trail(3.02)), "ince")) * .050 * 6.7, .006)
    out += [slice_(BUTT, .076, (1.12, .078), (1.22, .105), (1.60, .60), (1.88, .92), (2.005, .965, 1.010), (1.50, 1.300), (.95, 1.585), (.38, 1.930), 1.980), slice_(-7.0, .062, (1.17, .064), (1.27, .095), (1.63, .59), (1.93, .92), (2.04, .985, 1.030), (1.50, 1.370), (.95, 1.590), (.38, 1.790), 1.840),
            slice_(-7.5, .058, (1.19, .060), (1.29, .092), (1.65, .59), (1.98, .93), (2.10, 1.005, 1.050), (1.49, 1.385), (.95, 1.590), (.38, 1.715), 1.745), slice_(-8.4, .062, (1.20, .064), (1.30, .096), (1.66, .60), (2.06, .95), (2.20, 1.035, 1.080), (1.48, 1.395), (.95, 1.590), (.38, 1.695), 1.720),
            slice_(-8.62, .064, (1.20, .066), (1.30, .098), (1.66, .60), (2.24, .98), (2.42, 1.060, 1.095), (1.48, 1.395), (.95, 1.590), (.38, 1.690), 1.715)]
    for x in (-8.75, -9.1, -9.6, -10.2, -10.9, -11.6, -12.3, -13.0, -13.6, -14.2, -14.8, -15.3):
        k = [-15.4, -14.0, -12.6, -11.0, -8.7]
        at = lambda *v: float(np.interp(x, k, v))
        out.append(slice_(x, at(.330, .215, .110, .075, .065), (at(.96, 1.06, 1.15, 1.19, 1.20), at(.334, .219, .113, .078, .067)), (at(1.14, 1.20, 1.27, 1.30, 1.30), at(.45, .30, .165, .115, .10)), (at(1.48, 1.56, 1.62, 1.65, 1.66), at(.78, .69, .63, .60, .60)),
                          (at(2.0, 2.12, 2.20, 2.24, 2.24), at(.99, .96, .955, .965, .98)), (ROOT, 1.085 - h(x), 1.085 + h(x)), (at(1.52, 1.50, 1.49, 1.48, 1.48), at(1.36, 1.375, 1.385, 1.392, 1.395)), (at(.95, .95, .95, .95, .95), at(1.545, 1.565, 1.580, 1.588, 1.590)), (at(.38, .38, .38, .38, .38), at(1.60, 1.628, 1.650, 1.665, 1.69)), at(1.615, 1.645, 1.668, 1.685, 1.714)))
    # Kanadın arkası: motor kaportası ve kuyruk kirişleri
    out += [slice_(-15.45, .340, (.95, .345), (1.13, .46), (1.46, .79), (1.88, 1.02), (2.10, 1.07, 1.20), (1.52, 1.355), (.95, 1.540), (.38, 1.595), 1.610, .004), slice_(-15.75, .395, (1.02, .40), (1.19, .52), (1.24, .85), (1.25, 1.08), (1.255, 1.13, 1.20), (1.23, 1.33), (.90, 1.46), (.38, 1.515), 1.530, .02),
            slice_(-15.9, .43, (1.06, .435), (1.20, .55), (1.235, .85), (1.24, 1.08), (1.24, 1.13, 1.20), (1.22, 1.31), (.90, 1.42), (.38, 1.47), 1.480, .02)]
    return [lift(r) for r in out]


CANOPY = [(-2.42, 1.38, 1.500, .06, 1.44, 2, 2), (-2.60, 1.36, 1.590, .185, 1.44, 1.7, 2.4), (-2.90, 1.35, 1.745, .345, 1.45, 1.55, 3), (-3.30, 1.36, 1.945, .455, 1.48, 1.45, 3.4), (-3.70, 1.38, 2.135, .525, 1.52, 1.42, 4), (-4.00, 1.40, 2.250, .555, 1.56, 1.42, 4), (-4.30, 1.44, 2.312, .565, 1.60, 1.45, 4),
          (-4.65, 1.48, 2.305, .560, 1.64, 1.5, 4), (-5.05, 1.54, 2.235, .530, 1.70, 1.55, 4), (-5.40, 1.62, 2.155, .470, 1.77, 1.65, 4), (-5.65, 1.70, 2.095, .400, 1.84, 1.8, 4), (-5.95, 1.82, 2.030, .28, 1.92, 2, 3)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-2.30, 1.43), (-2.80, 1.405), (-5.42, 1.735), (-5.74, 2.06), (-5.74, 3.2), (-2.30, 3.2)])
GLASS = moved([(-2.62, 1.56), (-2.78, 1.518), (-5.32, 1.855), (-5.52, 2.09), (-5.52, 3.2), (-2.50, 3.2)])
NOSE_WELL, MAIN_WELL = (-3.98, -5.98, .27), (-9.62, -12.02, 1.05, 1.88)
JET = (-15.86, .66, .985)


def fuselage():
    table = rows()
    body, belly = Loft(table, .06, fill=2, arc=4), Loft(table, .05, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .05
    xs = [X(x) for x in (-2.75, -3.0, -3.4, -3.8, -4.2, -4.6, -5.0, -5.35)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(1.12), X(-5.60), X(-2.45)), hole, X(-5.45), X(-2.62), floor=Z(1.17), deep=Z(1.26))
    a, b, w = NOSE_WELL
    c, d, y0, y1 = MAIN_WELL
    cut_wells(shell, [prism("ust", rounded([(X(a), -w), (X(a), w), (X(b), w), (X(b), -w)], .03), Z(-.2), Z(1.08))] + both("ust", rounded([(X(c), y0), (X(d), y0), (X(d), y1), (X(c), y1)], .04), Z(-.2), Z(1.18)))
    for s, tail in ((1, "_L"), (-1, "_R")):
        flat = [(X(a) - .003, s * .002), (X(a) - .003, s * (w - .003)), (X(b) + .003, s * (w - .003)), (X(b) + .003, s * .002)]
        Hatch("NoseDoor" + tail, belly, prism("ust", flat[::s], Z(-.2), Z(.8)), (X(-5), s * (w - .003), Z(.145)), (1, 0, 0), s * 88, x=(X(b), X(a)), ribs=(.15, .4, .65, .9))
        flat = [(X(c) - .003, s * (y0 + .003)), (X(c) - .003, s * (y1 - .003)), (X(d) + .003, s * (y1 - .003)), (X(d) + .003, s * (y0 + .003))]
        Hatch("MainDoor" + tail, belly, prism("ust", flat[::s], Z(-.2), Z(1.05)), (X(-11), s * (y1 - .003), Z(.80)), (1, 0, 0), s * 48, x=(X(d), X(c)), ribs=(.12, .38, .62, .88))
        for q, (y, z) in enumerate(((1.09, .60), (1.095, .75), (1.09, 1.0), (1.5, 1.165), (1.7, 1.16))):
            pipe([(X(c - .04), s * y, Z(z)), (X(-10.8), s * (y + .006), Z(z - .004)), (X(d + .04), s * y, Z(z))], (.012, .009, .014, .010, .012)[q], ("M_Celik", "M_Hortum", "M_InisTakimi", "M_Hortum", "M_Celik")[q], sides=6)
        for x in (-10.0, -10.55, -11.1, -11.65):
            box(X(x) - .012, X(x) + .012, s * 1.465 - .40, s * 1.465 + .40, Z(1.135), Z(1.179), "M_YuvaBeyaz")
        for y, z in ((.25, .60), (.252, .80)):
            pipe([(X(a - .04), s * y, Z(z)), (X(-5), s * y, Z(z + .004)), (X(b + .04), s * y, Z(z))], .010, "M_Celik" if s > 0 else "M_Hortum", sides=6)
    cowl = side_intake(shell, at3(LIP), at3([(BUTT - .1, .80, 1.665), (BUTT - .1, 2.005, 1.0), (BUTT - .1, 1.225, .078), (BUTT - .1, .40, .082)]),
                [(at3([(-6.7, .80, 1.10), (-7.0, 1.66, .97), (-7.2, 1.14, .16), (-6.8, .44, .24)]), [.07, .07, .10, .09]), (at3([(-8.4, .54, 1.20), (-8.4, 1.38, 1.18), (-8.4, 1.18, .32), (-8.4, .46, .34)]), [.24, .22, .22, .22])],
                [(X(-9.3), .82, Z(.86), .43), (X(-10.1), .72, Z(.96), .44)], [.05, .03, .06, .06], [.025, .025, .035, .035], wall=.032, cut=1, outer=(0, .2, .4, .6, .8, .92))
    return body, dome, skin, skin_of(cowl, True)


def wings():
    st = lambda y, t=None: (y, (X(lead(y)), y, Z(WZ(y))), (X(trail(y)), y, Z(WZ(y))), t or ratio(y))
    base = (ROOT - .005, (X(lead(2.58) + .10), ROOT - .005, Z(WZ(2.45))), (X(-15.42), ROOT - .005, Z(WZ(2.45))), .050)
    wing = Surface([base, st(2.60), st(3.02), st(4.55), st(6.02), st(6.5), st(6.70, .030), st(6.76, .020), st(6.78, .010)])
    wing.build([move("Slat", 2.62, 6.55, X(-9.33), X(-12.86), "on", "Flap_Ac", 22), move("Flap", 2.62, 4.58, X(-14.58), X(-13.87), clip={"Flap_Ac": 24, "Kumanda_Yatis": 24}), move("Aileron", 4.60, 6.0, X(-14.33), X(-13.83), clip={"Kumanda_Yatis": 40})], points=16)
    for y, x, long in ((3.4, -14.25, .9), (4.35, -13.95, .8), (5.3, -14.08, .7)):
        Shell([(X(x + .55 * long), Z(WZ(y) - .11), Z(WZ(y)), .03, Z(WZ(y) - .04), 2, 2, 0, y), (X(x + .15), Z(WZ(y) - .17), Z(WZ(y)), .06, Z(WZ(y) - .06), 2, 2.4, 0, y), (X(x - .25), Z(WZ(y) - .14), Z(WZ(y)), .055, Z(WZ(y) - .05), 2, 2.4, 0, y), (X(x - .5 * long), Z(WZ(y) - .05), Z(WZ(y)), .02, Z(WZ(y) - .02), 2, 2, 0, y)], 24, .06).solid("M_BoyaParca", mirror=True)
    # Yatay kuyruk: altı kenarlı, bütünüyle döner
    tz = lambda y: Z(1.12)
    fore = lambda y: lerp(-16.70, -15.85, (y - 2.02) / .98) if y < 3.0 else lerp(-15.85, -17.19, (y - 3.0) / 1.52)
    aft = lambda y: lerp(-18.13, -18.92, (y - 2.02) / .87) if y < 2.89 else lerp(-18.92, -18.42, (y - 2.89) / 1.63)
    stab = Surface([(y, (X(fore(y)), y, tz(y)), (X(aft(y)), y, tz(y)), t) for y, t in ((2.03, .052), (2.5, .046), (2.89, .042), (3.0, .042), (3.7, .040), (4.4, .036), (4.48, .024), (4.52, .012))], ada=1)
    stab.whole("Stab", (X(-17.05), 2.03, Z(1.12)), (0, 1, 0), {"Kumanda_Yunuslama": 44, "Kumanda_Yatis": 15.4}, points=18, step=.4)
    lathe([(.055, -.05), (.062, 0), (.062, .06)], (X(-17.05), 2.0, Z(1.12)), "M_Celik", axis=(0, 1, 0), sides=26, mirror=True, bone="Stab_L")
    q = lambda z: (z - 1.25) / 2.79
    fy, le, te = (lambda z: lerp(1.52, 2.92, q(z))), (lambda z: lerp(-13.20, -14.57, q(z))), (lambda z: lerp(-17.42, -15.80, q(z)))
    n = V(0, 2.79, -1.40).normalized()
    fin = Surface([(Z(z), (X(le(z) - e), fy(z), Z(z)), (X(te(z)), fy(z), Z(z)), t) for z, t, e in ((1.15, .055, 0), (1.44, .055, 0), (2.6, .048, 0), (3.90, .040, 0), (4.0, .030, 0), (4.04, .012, .06))], up=n, ada=3)
    fin.build([move("Rudder", Z(1.46), Z(3.98), X(-16.33), X(-15.09), clip="Kumanda_Sapma", deg=50)], points=20)
    # Kuyruk kirişleri: kanadın arkasından yatay kuyruğun menteşesine
    boom = [(-12.6, .98, 1.36, .10, 1.16, 1.62), (-13.4, .82, 1.37, .30, 1.13, 1.66), (-14.4, .74, 1.335, .38, 1.10, 1.70), (-15.4, .72, 1.27, .40, 1.08, 1.68), (-16.2, .78, 1.235, .39, 1.08, 1.64), (-16.9, .86, 1.22, .37, 1.09, 1.62), (-17.45, .94, 1.20, .33, 1.10, 1.60), (-17.75, 1.0, 1.19, .27, 1.11, 1.66), (-18.05, 1.06, 1.17, .16, 1.12, 1.80)]
    Shell([(X(a), Z(b), Z(c), w_, Z(m), 2.8, 2.8, 0, y) for a, b, c, w_, m, y in boom], 56, .08).solid("M_Boya", mirror=True)
    return wing, stab, fin


def back_end():
    """Dikdörtgen kesitli, dikeyde yönlenen lüleler: üst ve alt kapak ayrı kemiktir."""
    hull([(X(-15.7), y, Z(z)) for y in (-.16, .16) for z in (.72, 1.40)] + [(X(-16.6), y, Z(z)) for y in (-.12, .12) for z in (.86, 1.27)] + [(X(-17.55), y, Z(z)) for y in (-.12, .12) for z in (1.02, 1.14)] + [(X(-17.70), 0, Z(1.08))], "M_Boya", sym=False, bevel=.01)
    for s, tail in ((1, "_L"), (-1, "_R")):
        x, y, z = X(JET[0]), s * JET[1], Z(JET[2])
        o = [corner_ring([(X(a), y - w, Z(t)), (X(a), y + w, Z(t)), (X(a), y + w, Z(b)), (X(a), y - w, Z(b))], [r] * 4) for a, w, t, b, r in ((-14.9, .40, 1.40, .55, .30), (-15.5, .48, 1.40, .52, .14), (-15.88, .50, 1.36, .545, .06))]
        bm = bmesh.new()   # kanalın içi: yuvarlaktan dörtgene
        rings = [[bm.verts.new(p) for p in round_ring((X(-14.2), y, z), .44)]] + [[bm.verts.new(p) for p in r] for r in o]
        for p, q in zip(rings, rings[1:]):
            for i in range(len(p)):
                j = (i + 1) % len(p)
                bm.faces.new((p[i], p[j], q[j], q[i]))
        inside = add(bm, "M_YanmaOdasi")
        mod = inside.modifiers.new("kalin", "SOLIDIFY")
        mod.thickness, mod.offset = .02, 1
        bpy.context.view_layer.objects.active = inside
        bpy.ops.object.modifier_apply(modifier="kalin")
        bones["Turbine" + tail], bones["Flame" + tail] = ("Root", (X(-14.15), y, z)), ("Root", (X(-14.75), y, z))
        lathe([(.44, .06), (.44, .09), (0, .09)], (X(-14.2), y, z), "M_MotorIc", axis=(1, 0, 0), sides=48)
        lathe([(0, -.30), (.05, -.26), (.10, -.10), (.12, .08), (0, .08)], (X(-14.2), y, z), "M_EgzozMetal", axis=(1, 0, 0), sides=32, bone="Turbine" + tail)
        for k in range(32):
            turn = Matrix.Translation((X(-14.15), y, z)) @ Matrix.Rotation(2 * math.pi * k / 32, 4, "X") @ Matrix.Translation((0, .27, 0)) @ Matrix.Rotation(.7, 4, "Y")
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Diagonal((.07, .31, .006, 1)))
            add(bm, "M_EgzozMetal", bone="Turbine" + tail, move=turn)
        for q_ in (.17, .30):
            kabuk.hoop([(q_ - .012, -.20), (q_ + .012, -.20), (q_, -.14)], (X(-14.2), y, z), "M_AlevTutucu", axis=(1, 0, 0), sides=40)
        for bone, sgn, root in (("NozU", 1, 1.375), ("NozD", -1, .50)):
            bones[bone + tail] = ("Root", (X(-15.86), y, Z(root)))
            tip = z + sgn * .20
            face = [(-.52, -15.86), (.52, -15.86), (.52, -16.45), (.30, -16.72), (0, -16.98), (-.30, -16.72), (-.52, -16.45)]
            drop = lambda a: lerp(Z(root), tip, (-15.86 - a) / .95) - Z(root)
            for k, (look, t0, t1) in enumerate((("M_NozulPetal", 0, .045), ("M_NozulIc", -.055, 0))):
                hull([(X(a), y + v, Z(root) + drop(a) + sgn * t) for v, a in face for t in (t0, t1 if a > -16.6 else t0 + .4 * (t1 - t0))], look, sym=False, bone=bone + tail, bevel=.004)
            for v in (-.35, -.17, 0, .17, .35):
                a1 = -16.40 if abs(v) > .3 else -16.62
                hull([(X(a), y + v + e, Z(root) + drop(a) + sgn * h_) for a in (-15.92, a1) for e in (-.012, .012) for h_ in (.044, .053)], "M_NozulDikis", sym=False, bone=bone + tail)
        for v in (-.545, .545):  # yan levhalar
            sheet([(X(-15.80), Z(1.38)), (X(-15.80), Z(.50)), (X(-16.35), Z(.66)), (X(-16.55), Z(.98)), (X(-16.35), Z(1.26))], y + v - .018, y + v + .018, "y", "M_NozulPetal", bevel=.004)


def nozzles(frames=46):
    clip = Clip(frames)
    for f in range(frames):
        t = f / (frames - 1)
        for s, tail in ((1, "_L"), (-1, "_R")):
            for bone, sgn, root in (("NozU", 1, 1.375), ("NozD", -1, .50)):
                clip.put(bone + tail, f, about((X(-15.86), s * JET[1], Z(root)), SIDE, sgn * math.radians(9) * t))
    return clip


def gear():
    Leg("Main", (X(-11.72), 1.50, Z(1.00)), (X(-11.84), 1.56, Z(-.40)), .47, .29, axles=((0, -.11),), tyres=(.235,), fold=((SIDE, -92),), twist=78, thick=.095, share=.66, brace=((X(-10.7), 1.46, Z(1.08)), (X(-11.77), 1.53, Z(.40))), way=-1, travel=.10)
    Leg("Nose", (X(-5.72), 0, Z(.80)), (X(-5.78), 0, Z(-.38)), .30, .20, axles=((-.02, -.30),), fold=((SIDE, -94),), thick=.066, share=.64, brace=((X(-4.7), 0, Z(.96)), (X(-5.75), 0, Z(.26))), way=-1, travel=.085, mirror=False, style="catal", steer=120)
    at = V(X(-5.75), 0, Z(.02))
    box(at.x + .03, at.x + .07, -.17, .17, at.z - .025, at.z + .025, "M_InisTakimi", bevel=.006, bone="NoseStrut")
    for y in (-.13, .13):
        lathe([(.02, -.05), (.052, -.03), (.056, .02), (.046, .014), (0, .014)], at + V(.10, y, 0), "M_InisTakimi", axis=(1, 0, 0), sides=26, bone="NoseStrut")
        lathe([(.045, .015), (.03, .023), (0, .026)], at + V(.10, y, 0), "M_InisFari", axis=(1, 0, 0), sides=24, bone="NoseStrut")




def fittings(skin, cowl):
    P = lambda t, k=1: [(X(a), k * b) for a, b in t]
    for s in (1, -1):
        patch(skin, "yan", rect(X(-4.15), X(-3.86), Z(.86), Z(.91), .008), "M_FormasyonIsik", s, .004)
        patch(skin, "ust", P([(-6.73, .36), (-6.78, .54), (-6.73, .72), (-7.22, .72), (-7.27, .54), (-7.22, .36)], s), "M_BoyaKoyu", 1, .004)   # sırttaki taşma ızgaraları
        patch(cowl, "ust", P([(-6.16, 1.55), (-6.30, 1.60), (-6.46, 1.42), (-6.44, 1.24)], s), "M_BoyaKoyu", 1, .004)
        n = V(0, 2.79, -1.40).normalized()
        for out in (1, -1):
            q = [V(X(a), lerp(1.52, 2.92, (z - 1.25) / 2.79), Z(z)) + n * (out * .075) for a, z in ((-14.35, 3.05), (-14.50, 3.05), (-14.86, 3.78), (-14.71, 3.78))]
            sheet_quad([V(v.x, s * v.y, v.z) for v in q], "M_FormasyonIsik")
        pipe([(X(-1.62), s * .52, Z(.62)), (X(-1.55), s * .60, Z(.60)), (X(-1.32), s * .62, Z(.60))], .012, "M_Celik", sides=8)
    patch(skin, "ust", P([(-10.50, 1.58), (-10.66, 1.80), (-10.95, 1.80), (-11.10, 1.58), (-10.95, 1.36), (-10.66, 1.36)]), "M_BoyaKoyu", 1, .004)
    patch(skin, "ust", P([(-11.83, .15), (-11.88, 0), (-11.83, -.15), (-12.25, -.15), (-12.42, 0), (-12.25, .15)]), "M_BoyaKoyu", 1, .004)
    side_lights(X(-13.1), 6.78, Z(WZ(6.78)), .035)
    lathe([(0, .03), (.022, .02), (.026, 0), (0, 0)], (X(-15.86), 2.86, Z(3.9)), "M_BeyazIsik", axis=(-1, 0, 0), sides=14, mirror=True)
    beacon((X(-8.3), 0, Z(1.725)), 1, .035)
    beacon((X(-8.0), .0, Z(.055)), -1, .035)
    for y in (3.3, 4.2, 5.2, 5.9):
        x = trail(y)
        rod((X(x) + .01, y, Z(WZ(y))), (X(x) - .15, y, Z(WZ(y)) - .008), .0035, "M_MatSiyah", end=.0015, sides=5, mirror=True)


def coat_f22(wing, stab, fin):
    drawn = drawn_lines("ucak_f22")
    ink, red = (.055, .060, .065), (.30, .03, .02)
    def sides(c, s):
        panel_lines(c, drawn["yan"], lambda l: limits(l)[3] < Z(2.2) and limits(l)[1] < X(-.1) and not (limits(l)[0] < X(-15.6)), 1.2, .0044, .046)
        frame_lines(c, [X(x) for x in (-7.6, -8.6, -12.8, -13.8, -14.8)], Z(.2), Z(1.4), seams=2)
        star_bar(c, X(-3.35), Z(.70), .13, ink)
        c.text("KURTARMA", X(-3.55), Z(1.16), .045, ink, .8), c.text("TEHLİKE", X(-5.35), Z(.66), .05, red, .8), c.text("BASMAYIN", X(-8.4), Z(1.26), .035, ink, .7)
        for w, x, z in (("DIŞ GÜÇ", -5.6, .24), ("YAKIT", -7.3, .30), ("TOPRAKLAMA", -9.0, .32), ("HİDROLİK", -12.2, .50)):
            c.text(w, X(x), Z(z), .024, ink, .75)
    def top(c, s):
        panel_lines(c, drawn["ust"], lambda l: max(abs(limits(l)[2]), abs(limits(l)[3])) < 2.1 and limits(l)[1] < X(-.1) and limits(l)[0] > X(-15.5), 1.2, .0044, .046)
        for k in (1, -1):
            for x in (-9.62, -9.76, -9.90, -10.04, -10.18):
                c.groove([(X(x + (.04 if i % 2 else 0)), k * v) for i, v in enumerate(np.arange(.45, 1.10, .08))], .012, 2.2)
            c.text("BASMAYIN", X(-8.8), k * 1.25, .05, ink, .7)
    def bottom(c, s):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        for k in (1, -1):
            zig = lambda a, y0, y1: [(X(a) + (.05 if i % 2 else -.05), k * v) for i, v in enumerate(np.linspace(y0, y1, 9))]
            c.groove(zig(-6.75, .04, .92) + zig(-11.0, .92, .04), .006, 1.8, True)
            c.groove(P([(-6.75, .48), (-11.0, .48)], k), .005, 1.6)
            c.groove(P([(-6.75, .04), (-11.0, .04)], k), .006, 1.8)
        frame_lines(c, [X(x) for x in (-1.4, -2.6, -3.5, -12.6, -13.5, -14.4, -15.2)], -1.0, 1.0)
    def planform(under):
        def draw(c, s):
            for k in (1, -1):
                outline(c, wing, k)
                if not under:
                    panel_lines(c, drawn["ust"], lambda l: limits(l)[2] > 2.42 and limits(l)[1] < X(-8.6) and limits(l)[0] > X(-15.7), .9, .004, .046, (lambda x, y, k=k: (k * y, x)))
                for m in wing.moving:
                    line = [(k * v, wing.on(m, v)) for v in np.linspace(*m["q"], 4)]
                    for a, b in zip(line, line[1:]):
                        c.fill(band(a, b, .05), TAPE, .6)
                c.text("BASMAYIN", k * 4.0, X(trail(4.0) + .45), .05, ink, .7)
            star_bar(c, 5.35 if not under else -5.35, X(-13.0), .24, ink)
        return draw
    def band(a, b, w):
        (x0, y0), (x1, y1) = a, b
        n = math.hypot(x1 - x0, y1 - y0) or 1
        ox, oy = -(y1 - y0) / n * w / 2, (x1 - x0) / n * w / 2
        return [(x0 + ox, y0 + oy), (x1 + ox, y1 + oy), (x1 - ox, y1 - oy), (x0 - ox, y0 - oy)]
    def tailplane(c, s):
        for k in (1, -1):
            c.groove([(k * q, stab.at(q)[0].x - .10) for q in (2.1, 3.0, 4.4)], .004, 1.2), c.groove([(k * q, stab.at(q)[1].x + .10) for q in (2.1, 2.89, 4.4)], .004, 1.2)
            c.rivets([(k * 2.2, X(-17.0)), (k * 4.3, X(-17.8))], .05, .0034, .28)
    def upright(c, s):
        outline(c, fin, swap=True)
        panel_lines(c, drawn["yan"], lambda l: limits(l)[2] > Z(1.25) and limits(l)[1] < X(-13.1), 1.0, .004, .046)
        c.text("FF", X(-15.10), Z(2.55), .46, ink, .9, 1.05)
        c.text("AF 09", X(-14.72), Z(1.98), .09, ink, .9), c.text("4191", X(-15.32), Z(1.95), .17, ink, .9)
    wave = lambda P, a, b, k: a * noise3(P * (.5, .5, 1.0), 1.4, k) + b * noise3(P, .4, k + 1)
    def dark(P):  # sırtta ve kanatta yumuşak koyu lekeler
        n = noise3(P * (.30, .42, .4), 1.0, 31) + .35 * noise3(P, .7, 33)
        up = smooth(Z(.95), Z(1.15), P[..., 2] + wave(P, .06, .02, 21))
        return smooth(-.06, .20, n + .05) * up
    spec = {"color": GREY, "faded": tuple(1.08 * v + .008 for v in GREY), "waves": .25, "age": .40, "rough": .36, "camo": [(DARK, tuple(1.10 * v + .006 for v in DARK), dark)],
            "plumes": [((X(-15.4), s * .66, Z(1.4)), (X(-15.9), s * .66, Z(1.35)), .5, .6, .35) for s in (1, -1)],
            "wear": [((X(-4.0), s * .6, Z(1.6)), .6, .35) for s in (1, -1)] + [((X(-8.0), s * 1.5, Z(1.4)), .8, .3) for s in (1, -1)]}
    return {"spec": spec, "draw": {"sol": sides, "sag": sides, "ust": top, "alt": bottom, "kanat_ust": planform(False), "kanat_alt": planform(True), "stab_ust": tailplane, "stab_alt": tailplane, "dik_sol": upright, "dik_sag": upright}}


def f22(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((3.1, -.70, 1.7), (6.3, .70, 3.8), (-.35, 0, -.12), .85)], room(CANOPY))
    looks_more(GREY)
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-5.72), 0, Z(1.98)))
    body, dome, skin, cowl = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(GLASS, "Canopy")], SILL, wall=.036, rails=moved([(-3.0, 1.47), (-3.8, 1.57), (-4.6, 1.67), (-5.25, 1.76)]))
    surfaces = wings()
    back_end()
    gear()
    fittings(skin, cowl)
    clips = {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": nozzles}
    done = lambda shape, folder, name: coat(folder, name, **coat_f22(*surfaces))
    return {"paint": done, "doors": [h.door for h in HATCHES], "clips": clips, "moves": lambda folder: write_moves(folder, clips)}


MODELS = {"F22_01": f22}
