# JAS 39C Gripen'in dışı. Ölçüler Commons'taki üç görünüş çiziminden okundu (boy 14,1 m, açıklık 8,4 m, yükseklik 4,5 m); hata ~4 cm.
# Çizimin yatay ve dikey ölçeği %2 ayrışır, ikisinin ortası alındı. Yuva içleri, yazılar ve filo numarası göz kararıdır.
# Tablolar çizimin ekseninde yazılır (x hız borusunun ucunda 0); X ve Z modele taşır.
import ucak_genel
from ucak_genel import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_02/Savas_02.blend"
X, Z = (lambda x: x + 7.33), (lambda z: z + .95)
GREY, LOW, RADOME = (.172, .196, .216), (.262, .286, .300), (.120, .134, .146)
ROOT, WZ, BUTT = 1.25, .785, -5.70
moved = lambda line: [(X(a), Z(b)) for a, b in line]
at3 = lambda t: [(X(a), b, Z(c)) for a, b, c in t]
lift = lambda r: (X(r[0]), *[(p[0], Z(p[1]), p[2]) for p in r[1:]])
lead = lambda y: float(np.interp(y, [1.11, 2.0, 2.90, 2.901, 3.87, 4.0], [-7.28, -8.45, -9.45, -9.28, -10.60, -10.78]))
trail = lambda y: lerp(-11.98, -11.82, (y - 1.23) / 2.77)
ratio = lambda y: lerp(.044, .040, (y - ROOT) / 2.75)
JET = (-13.55, .440, .345, .70)


def round_slice(x, r, zc, k=1.0):
    """Lüleye giden yuvarlak kesit (11 nokta)."""
    p = [(k * r * math.cos(math.radians(a)), zc + r * math.sin(math.radians(a))) for a in (-72, -54, -36, -18, 0, 22, 45, 67)]
    return slice_(x, zc - r, *p[:4], (k * r, zc - .012, zc + .012), *p[5:], zc + r, .1)


def rows():
    out = [keel(x, zb, zt, w, zc, low=[(.40 * w, zb + .05 * (zc - zb)), (.74 * w, zb + .24 * (zc - zb)), (.93 * w, zb + .55 * (zc - zb)), (.99 * w, zb + .82 * (zc - zb))], p7=(.96 * w, zc + .45 * (zt - zc)), p8=(.76 * w, zc + .80 * (zt - zc)), p9=(.40 * w, zc + .96 * (zt - zc)))
           for x, zb, zt, w, zc in ((-.835, .455, .485, .012, .47), (-.95, .425, .535, .060, .48), (-1.2, .372, .635, .140, .503), (-1.6, .315, .775, .245, .545), (-2.05, .270, .915, .340, .592), (-2.5, .237, 1.030, .412, .636), (-2.92, .217, 1.122, .456, .670))]
    side = lambda x, zb, zt, w, zc: keel(x, zb, zt, w, zc, (.985 * w, zc + .22), (.86 * w, zt - .115), (.55 * w, zt - .012), low=[(.40 * w, zb + .012), (.76 * w, zb + .085), (.95 * w, zb + .24), (.995 * w, zc - .10)])
    out += [side(-3.4, .213, 1.130, .478, .690), side(-3.9, .220, 1.140, .489, .705), side(-4.35, .228, 1.150, .490, .715)]
    thin = lambda x, b, w, p8, p9, top: slice_(x, b, (.20, b + .008), (.37, b + .07), (.465, b + .22), (.488, .62), (w, .70, .74), (.482, .98), p8, p9, top)
    out += [thin(-4.6, .232, .490, (.43, 1.115), (.27, 1.150), 1.170), thin(-5.2, .247, .490, (.44, 1.190), (.30, 1.230), 1.250), thin(BUTT + .012, .258, .490, (.44, 1.240), (.30, 1.300), 1.330)]
    out += [slice_(BUTT, .258, (.45, .262), (.72, .278), (.90, .385), (.950, .600), (.957, 1.050, 1.090), (.74, 1.205), (.42, 1.330), (.29, 1.480), 1.598), slice_(-6.1, .232, (.45, .236), (.72, .252), (.90, .365), (.953, .590), (.958, 1.045, 1.085), (.74, 1.220), (.44, 1.350), (.24, 1.450), 1.560),
            slice_(-6.6, .207, (.45, .211), (.72, .230), (.895, .345), (.950, .570), (.957, 1.000, 1.045), (.76, 1.235), (.47, 1.370), (.18, 1.420), 1.520), slice_(-6.95, .202, (.45, .206), (.72, .226), (.890, .345), (.948, .560), (.965, .880, .920), (.78, 1.225), (.49, 1.375), (.16, 1.400), 1.460),
            slice_(-7.2, .200, (.45, .204), (.71, .226), (.885, .350), (.945, .560), (1.06, .745, .785), (.80, 1.200), (.50, 1.375), (.15, 1.390), 1.420)]
    h = lambda x: max(float(half((lead(ROOT) - x) / (lead(ROOT) - trail(ROOT)), "ince")) * ratio(ROOT) * (lead(ROOT) - trail(ROOT)), .006)
    for x in (-7.50, -7.75, -8.1, -8.6, -9.1, -9.6, -10.1, -10.6, -11.1, -11.55, -11.9):
        k = [-11.95, -11.0, -10.3, -9.4, -8.4, -7.5]
        at = lambda *v: float(np.interp(x, k, v))
        b, w = at(.297, .245, .222, .206, .222, .203), at(.89, .885, .86, .84, .87, .94)
        out.append(slice_(x, b, (.42, b + .006), (.66, b + .035), (w - .06, b + .16), (w + .02, .555), (ROOT if x < -7.7 else 1.22, WZ - h(x), WZ + h(x)), (w - .02, at(.99, .99, .99, 1.0, 1.02, 1.12)), (.64, at(1.30, 1.32, 1.33, 1.34, 1.35, 1.36)), (.22, at(1.365, 1.375, 1.38, 1.385, 1.385, 1.385)), at(1.375, 1.388, 1.392, 1.396, 1.398, 1.40)))
    out += [slice_(-12.15, .315, (.42, .322), (.64, .365), (.80, .49), (.88, .66), (.90, .75, .80), (.86, 1.02), (.62, 1.285), (.22, 1.365), 1.375, .02), slice_(-12.42, .335, (.40, .345), (.62, .395), (.77, .52), (.86, .68), (.88, .77, .82), (.83, 1.05), (.58, 1.275), (.22, 1.365), 1.375, .02)]
    out += [round_slice(-12.75, .505, .885, 1.36), round_slice(-13.05, .488, .902, 1.18), round_slice(-13.42, .472, .916)]
    return [lift(r) for r in out]


CANOPY = [(-2.93, 1.05, 1.140, .05, 1.10, 2, 2), (-3.15, 1.04, 1.235, .205, 1.11, 2, 2.4), (-3.5, 1.03, 1.405, .320, 1.13, 2, 3), (-3.85, 1.03, 1.575, .375, 1.16, 2, 3.4), (-4.10, 1.04, 1.690, .390, 1.19, 2, 4), (-4.30, 1.05, 1.735, .392, 1.21, 2, 4), (-4.60, 1.08, 1.728, .385, 1.24, 2, 4),
          (-5.00, 1.11, 1.685, .365, 1.28, 2, 4), (-5.40, 1.15, 1.645, .345, 1.31, 2, 4), (-5.65, 1.20, 1.618, .325, 1.34, 2, 4), (-6.00, 1.28, 1.583, .27, 1.40, 2, 3)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-2.80, 1.120), (-4.08, 1.130), (-5.64, 1.285), (-5.72, 1.62), (-5.72, 2.6), (-2.80, 2.6)])
FRONT = moved([(-3.02, 1.17), (-3.12, 1.155), (-4.01, 1.170), (-3.80, 1.59), (-3.70, 2.4), (-2.95, 2.4)])
SIDE_ = moved([(-4.12, 1.205), (-5.53, 1.335), (-5.53, 2.4), (-3.82, 2.4), (-3.90, 1.64)])
NOSE_WELL, MAIN_WELL = (-4.12, -5.90, .245), (-7.56, -9.32, .30, .80)


def fuselage():
    table = rows()
    body, belly = Loft(table, .055, fill=2, arc=4), Loft(table, .045, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .045
    xs = [X(x) for x in (-3.2, -3.5, -3.8, -4.1, -4.4, -4.8, -5.2, -5.5)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(.735), X(-5.66), X(-3.0)), hole, X(-5.56), X(-3.10), floor=Z(.76), deep=Z(.86))
    a, b, w = NOSE_WELL
    c, d, y0, y1 = MAIN_WELL
    cut_wells(shell, [prism("ust", rounded([(X(a), -w), (X(a), w), (X(b), w), (X(b), -w)], .03), Z(-.2), Z(.70))] + both("ust", rounded([(X(c), y0), (X(d), y0), (X(d), y1), (X(c), y1)], .04), Z(-.2), Z(.56)))
    for s, tail in ((1, "_L"), (-1, "_R")):
        flat = [(X(a) - .003, s * .002), (X(a) - .003, s * (w - .003)), (X(b) + .003, s * (w - .003)), (X(b) + .003, s * .002)]
        Hatch("NoseDoor" + tail, belly, prism("ust", flat[::s], Z(-.2), Z(.5)), (X(-5), s * (w - .003), Z(.245)), (1, 0, 0), s * 86, x=(X(b), X(a)), ribs=(.15, .4, .65, .9))
        flat = [(X(c) - .003, s * (y0 + .003)), (X(c) - .003, s * (y1 - .003)), (X(d) + .003, s * (y1 - .003)), (X(d) + .003, s * (y0 + .003))]
        Hatch("MainDoor" + tail, belly, prism("ust", flat[::s], Z(-.2), Z(.52)), (X(-8.4), s * (y0 + .003), Z(.215)), (1, 0, 0), -s * 80, x=(X(d), X(c)), ribs=(.12, .38, .62, .88))
        for q, (y, z) in enumerate(((.33, .40), (.335, .50), (.55, .545))):
            pipe([(X(c - .04), s * y, Z(z)), (X(-8.4), s * (y + .006), Z(z - .004)), (X(d + .04), s * y, Z(z))], (.012, .009, .012)[q], ("M_Celik", "M_Hortum", "M_InisTakimi")[q], sides=6)
        for y, z in ((.225, .42), (.227, .58)):
            pipe([(X(a - .04), s * y, Z(z)), (X(-5), s * y, Z(z + .004)), (X(b + .04), s * y, Z(z))], .010, "M_Celik" if s > 0 else "M_Hortum", sides=6)
    cowl = side_intake(shell, at3([(-4.52, .548, 1.075), (-4.64, .865, 1.055), (-4.66, .865, .335), (-4.54, .548, .318)]), at3([(BUTT - .1, .40, 1.245), (BUTT - .1, .950, 1.075), (BUTT - .1, .950, .272), (BUTT - .1, .40, .268)]),
                       [(at3([(-6.1, .40, 1.03), (-6.1, .845, 1.02), (-6.1, .835, .47), (-6.1, .44, .47)]), [.08, .10, .16, .08]), (at3([(-7.2, .16, 1.14), (-7.2, .80, 1.10), (-7.2, .76, .60), (-7.2, .20, .60)]), [.22, .22, .22, .22])],
                       [(X(-8.3), .44, Z(.92), .33), (X(-9.3), .40, Z(.94), .33)], [.05, .06, .25, .05], [.03, .05, .17, .03], wall=.030, cut=0, outer=(0, .2, .4, .6, .8, .92))
    for s in (1, -1):  # alık ile gövde arasındaki levha
        hull([(X(a_), s * y, Z(z)) for a_, z in ((-4.42, .72), (-4.55, 1.06), (-4.57, .33), (-5.6, 1.14), (-5.6, .31)) for y in (.528, .545)], "M_BoyaParca", sym=False)
        hull([(X(a_), s * y, Z(z)) for a_ in (-4.75, -5.6) for y in (.47, .54) for z in (.55, .75)], "M_BoyaParca", sym=False)
    # Sırttaki elektronik kanalı
    Shell([(X(a_), Z(1.33), Z(t), w_, Z(1.42), 5, 5) for a_, t, w_ in ((-5.75, 1.600, .285), (-6.5, 1.540, .235), (-7.2, 1.528, .145), (-8.5, 1.518, .135), (-9.6, 1.510, .135), (-10.4, 1.505, .10), (-11.2, 1.45, .06))], 40, .1).solid("M_Boya")
    return body, dome, skin, skin_of(cowl, True)


def wings():
    st = lambda y, t=None: (y, (X(lead(y)), y, Z(WZ)), (X(trail(y)), y, Z(WZ)), t or ratio(y))
    wing = Surface([st(ROOT - .005), st(2.0), st(2.898), st(2.902), st(3.87), st(3.998)])
    wing.build([move("Slat", 2.02, 3.86, X(-8.93), X(-10.87), "on", "Slat_Ac", 22), move("Elevon1", 1.29, 2.49, X(-11.30), X(-11.36), clip={"Kumanda_Yunuslama": 28, "Kumanda_Yatis": 24}), move("Elevon2", 2.52, 3.94, X(-11.42), X(-11.475), clip={"Kumanda_Yunuslama": 28, "Kumanda_Yatis": 24})], points=16)
    # Kanat ucundaki ray
    hull([(X(-9.25), 4.06, Z(WZ))] + [(X(a), 4.06 + y, Z(WZ + z)) for a in (-9.48, -12.30) for y in (-.062, .062) for z in (-.045, .045)] + [(X(-12.44), 4.06 + y, Z(WZ - .03)) for y in (-.05, .05)], "M_BoyaParca", sym=False, mirror=True, bevel=.010)
    cz = lambda y: Z(1.005 + .125 * (y - 1.18))
    le, te = (lambda y: lerp(-5.33, -6.97, (y - 1.18) / 1.04)), (lambda y: lerp(-6.84, -7.40, (y - 1.18) / 1.04))
    canard = Surface([(y, (X(le(y)), y, cz(y)), (X(te(y)), y, cz(y)), t) for y, t in ((1.185, .050), (1.6, .046), (2.12, .042), (2.19, .034), (2.22, .018))], ada=1)
    canard.whole("Canard", (X(-6.28), 1.18, cz(1.18)), (0, 1, .12), {"Kumanda_Yunuslama": 40}, points=18, step=.4)
    lathe([(.052, -.05), (.058, 0), (.058, .05)], (X(-6.28), 1.165, cz(1.165)), "M_Celik", axis=(0, 1, .12), sides=26, mirror=True, bone="Canard_L")
    Shell([(X(a), Z(b), Z(c), w, Z(m), 2, 2, 0, y) for a, b, c, w, m, y in ((-5.02, .955, .995, .012, .975, .955), (-5.33, .925, 1.055, .11, .985, 1.03), (-5.9, .915, 1.080, .150, .995, 1.02), (-6.5, .92, 1.085, .150, 1.0, 1.015), (-6.84, .93, 1.080, .145, 1.0, 1.01), (-7.1, .95, 1.06, .09, 1.0, .985), (-7.45, .98, 1.02, .015, 1.0, .93))], 40, .06).solid("M_Boya", mirror=True)
    st = lambda z, a, b, t: (Z(z), (X(a), 0, Z(z)), (X(b), 0, Z(z)), t)
    fin = Surface([st(1.36, -9.86, -13.36, .044), st(1.505, -10.12, -13.35, .046), st(1.72, -10.50, -13.33, .046), st(2.73, -11.75, -13.23, .046), st(2.92, -11.98, -13.23, .046), st(3.02, -12.10, -13.23, .046), st(3.43, -12.61, -13.22, .046), st(3.47, -12.70, -13.215, .03)], up=SIDE, mirror=False, ada=3)
    fin.build([move("Rudder", Z(1.52), Z(2.72), X(-12.71), X(-12.78), clip="Kumanda_Sapma", deg=50)], points=20)
    Shell([(X(a), Z(2.925 - q), Z(2.925 + q), w, Z(2.925), 3, 3) for a, q, w in ((-11.49, .012, .012), (-11.54, .055, .055), (-11.70, .078, .085), (-12.0, .085, .092), (-13.0, .085, .088), (-13.20, .075, .070), (-13.25, .055, .05))], 36, .05).solid("M_Boya", bone="Root")
    return wing, canard, fin


def back_end():
    kabuk.hoop([(.470, .10), (.474, .0), (.455, -.05), (.43, -.05), (.43, .10)], (X(-13.44), 0, Z(.916)), "M_NozulDikis", axis=(1, 0, 0), sides=64)
    nozzle((X(JET[0]), 0, Z(.916)), JET[1], JET[2], JET[3])


def gear():
    Leg("Main", (X(-9.13), .60, Z(.50)), (X(-9.20), 1.03, Z(-.52)), .33, .22, axles=((0, -.10),), tyres=(.17,), fold=((V(1, 0, 0), -23), (SIDE, -92)), twist=86, thick=.080, share=.66, brace=((X(-8.4), .56, Z(.53)), (X(-9.16), .86, Z(-.08))), way=-1, travel=.10)
    Leg("Nose", (X(-4.36), 0, Z(.60)), (X(-4.27), 0, Z(-.70)), .185, .13, axles=((0, -.065),), tyres=(-.115, .115), fold=((SIDE, 94),), thick=.056, share=.66, brace=((X(-5.1), 0, Z(.66)), (X(-4.32), 0, Z(.05))), way=1, travel=.085, mirror=False, steer=120)
    at = V(X(-4.30), 0, Z(-.02))
    for y in (-.11, .11):
        lathe([(.02, -.05), (.050, -.03), (.054, .02), (.045, .014), (0, .014)], at + V(.09, y, 0), "M_InisTakimi", axis=(1, 0, 0), sides=26, bone="NoseStrut")
        lathe([(.044, .015), (.03, .023), (0, .026)], at + V(.09, y, 0), "M_InisFari", axis=(1, 0, 0), sides=24, bone="NoseStrut")
    box(at.x + .03, at.x + .06, -.14, .14, at.z - .02, at.z + .02, "M_InisTakimi", bevel=.005, bone="NoseStrut")


def stores():
    low = lambda y: Z(WZ) - .5 * ratio(y) * (lead(y) - trail(y))
    for y, x0, x1, name in ((1.91, -8.75, -11.05, "StoreMid"), (2.83, -9.75, -11.35, "StoreIn")):
        pylon(y, X(x0), X(x1), low(y) + .04, low(y) - .20, .042, .30)
        for s, side_ in ((1, "_L"), (-1, "_R")):
            bones[name + side_] = ("Root", (X((x0 + x1) / 2), s * y, low(y) - .21))
        if name == "StoreMid":
            bomb((X(-9.75), y, low(y) - .37), 2.25, .137, "StoreMid_L", "M_Zeytin")
        else:
            missile((X(-10.2), y, low(y) - .33), 3.66, .089, "StoreIn_L", "M_FuzeGri", .50, front=(-.05, .42, .16), back=(-1.60, .26, .15))
    for s, side_ in ((1, "_L"), (-1, "_R")):
        bones["StoreTip" + side_] = ("Root", (X(-10.9), s * 4.06, Z(WZ)))
    missile((X(-10.75), 4.205, Z(WZ)), 2.94, .064, "StoreTip_L", "M_FuzeGri", seeker=True, front=(1.06, .14, .13), back=(-1.22, .34, .16))


def fittings(skin, cowl):
    lathe([(.013, 0), (.013, .30), (.027, .31), (.034, .84), (0, .84)], (X(0), 0, Z(.385)), "M_Celik", axis=(-1, 0, .055), sides=20)
    for s in (1, -1):
        sheet([(X(-.80), Z(.475)), (X(-1.06), Z(.49)), (X(-1.06), Z(.465)), (X(-.90), Z(.455))], s * .10 - .006, s * .10 + .006, "y", "M_Celik")
        rod((X(-3.18), s * .47, Z(.70)), (X(-3.22), s * .60, Z(.715)), .016, "M_Celik", end=.010, sides=10)
        patch(cowl, "yan", [(X(a), Z(b)) for a, b in ((-5.30, .52), (-5.30, .60), (-5.52, .60), (-5.52, .52))], "M_BoyaKoyu", s, .004)
        patch(skin, "yan", rect(X(-6.75), X(-6.38), Z(.60), Z(.655), .008), "M_FormasyonIsik", s, .004)
        patch(skin, "yan", rect(X(-6.50), X(-6.28), Z(.73), Z(.82), .015), "M_BoyaKoyu", s, .004)
        Shell([(X(a), Z(1.06 - q), Z(1.06 + q), q, Z(1.06), 2, 2, 0, s * y) for a, q, y in ((-12.28, .006, .74), (-12.5, .032, .72), (-12.75, .038, .66), (-13.2, .012, .53))], 20, .05).solid("M_BoyaParca")   # motorun soğutma girişleri
        sheet([(X(-12.05), Z(.31)), (X(-12.28), Z(.115)), (X(-12.40), Z(.135)), (X(-12.32), Z(.35))], s * .34 - .010, s * .34 + .010, "y", "M_BoyaParca", bevel=.003)
    for line, y in (([(-7.28, 1.50), (-7.50, 1.89), (-7.62, 1.89), (-7.53, 1.50)], .010), ([(-8.10, 1.50), (-8.18, 1.61), (-8.24, 1.61), (-8.24, 1.50)], .010), ([(-9.60, 1.49), (-9.68, 1.60), (-9.74, 1.60), (-9.74, 1.49)], .010),
                    ([(-2.90, .23), (-2.94, .15), (-3.03, .15), (-2.97, .23)], .008), ([(-3.40, .23), (-3.56, .085), (-3.67, .085), (-3.58, .23)], .010)):
        sheet([(X(a), Z(b)) for a, b in line], -y, y, "y", "M_BoyaKoyu", bevel=.003)
    lathe([(.014, 0), (.014, .56), (.030, .57), (.036, .80), (.02, 1.0), (0, 1.02)], (X(-10.52), 0, Z(2.24)), "M_Celik", axis=(-1, 0, 0), sides=16)     # kuyruktaki hız borusu
    lathe([(.030, 0), (.045, .02), (.055, .10), (.055, .40), (0, .40)], (X(-11.32), 0, Z(2.47)), "M_BoyaKoyu", axis=(-1, 0, 0), sides=18)
    # Topun solda, alığın altındaki kaplaması
    Shell([(X(a), Z(b), Z(c), w, Z(m), 2, 2, 0, .44) for a, b, c, w, m in ((-4.30, .19, .27, .04, .23), (-4.7, .165, .33, .085, .25), (-5.6, .165, .36, .105, .26), (-6.6, .17, .32, .09, .24), (-7.2, .195, .25, .03, .22))], 32, .06).solid("M_Boya")
    lathe([(.022, -.15), (.022, .02), (.034, .02), (.034, -.15)], (X(-4.33), .44, Z(.235)), "M_MotorIc", axis=(1, 0, 0), sides=16)
    for s, look in ((1, "M_KirmiziIsik"), (-1, "M_YesilIsik")):
        lathe([(0, .040), (.020, .028), (.024, 0), (0, 0)], (X(-9.42), s * 4.06, Z(WZ)), look, axis=(1, 0, 0), sides=16)
    lathe([(0, .045), (.028, .03), (.034, 0), (0, 0)], (X(-13.25), 0, Z(2.925)), "M_BeyazIsik", axis=(-1, 0, 0), sides=16)
    beacon((X(-7.9), 0, Z(1.52)), 1, .038)
    beacon((X(-6.6), 0, Z(.21)), -1, .038)


def coat_gripen(wing, canard, fin):
    drawn = drawn_lines("ucak_gripen")
    ink, blue, yellow, red = (.030, .034, .038), (.010, .060, .220), (.560, .380, .030), (.40, .02, .015)
    def crowns(c, x, z, r):
        """Üç taçlı yuvarlak işaret."""
        rings(c, x, z, [(r, yellow), (.90 * r, blue)], .92)
        for a, b in ((0, .36), (-.38, -.24), (.38, -.24)):
            u, v, q = x + a * r, z + b * r, .30 * r
            c.fill([(u - .8 * q, v - .7 * q), (u + .8 * q, v - .7 * q), (u + q, v + .5 * q), (u + .5 * q, v), (u, v + .8 * q), (u - .5 * q, v), (u - q, v + .5 * q)], yellow, .95)
    def sides(c, s):
        panel_lines(c, drawn["yan"], lambda l: limits(l)[1] < X(-2.3) and limits(l)[3] < Z(1.62) and not (limits(l)[0] > X(-5.75) and limits(l)[3] > Z(1.16)) and limits(l)[0] > X(-13.4), 1.2, .0040, .048)
        frame_lines(c, [X(x) for x in (-2.48, -7.05, -7.9, -8.7, -9.5, -10.3, -11.1, -11.9, -12.6)], Z(.25), Z(1.35), seams=1)
        for x, z, w, h in ((-3.2, .72, .30, .24), (-3.4, .45, .34, .16), (-4.2, .40, .30, .18), (-6.1, .38, .36, .20), (-7.4, 1.15, .34, .20), (-8.6, 1.12, .40, .20), (-10.0, 1.10, .40, .22), (-11.4, 1.08, .36, .22)):
            hatch(c, X(x), Z(z), w, h)
        crowns(c, X(-5.18), Z(.76), .20)
        c.text("39255", X(-9.1), Z(1.12), .10, ink, .85)
        triangle(c, X(-4.32), Z(1.02), .13)
        for w, x, z in (("RESCUE", -4.0, 1.04), ("NO STEP", -8.0, 1.20), ("FUEL", -7.4, .95), ("GROUND", -9.8, .45), ("HYD", -10.9, .50), ("EXT POWER", -6.2, .30)):
            c.text(w, X(x), Z(z), .028, ink, .75)
    def top(c, s):
        panel_lines(c, drawn["ust"], lambda l: max(abs(limits(l)[2]), abs(limits(l)[3])) < 1.22 and limits(l)[1] < X(-2.3) and limits(l)[0] > X(-13.4) and not (limits(l)[1] > X(-5.7) and max(abs(limits(l)[2]), abs(limits(l)[3])) < .42), 1.2, .0040, .048)
        for k in (1, -1):
            c.text("BEHÖRIG", X(-8.4), k * .72, .045, ink, .55)
            frame_lines(c, [X(x) for x in (-7.9, -8.7, -9.5, -10.3, -11.1, -11.9)], k * .2 if k > 0 else -.9, k * .9 if k > 0 else -.2)
    def bottom(c, s):
        frame_lines(c, [X(x) for x in np.arange(-2.5, -13.2, -.62)], -.85, .85, [((X(-2.4), .28), (X(-12.6), .30), True), ((X(-2.4), -.28), (X(-12.6), -.30), True)], seams=2)
        rng = np.random.default_rng(7)
        for k in (1, -1):
            panel_grid(c, (X(-12.6), X(-9.5), k * .52 - .22, k * .52 + .22), rng, (.8, .30), (.34, .20), .75)
    def planform(under):
        def draw(c, s):
            for k in (1, -1):
                outline(c, wing, k)
                panel_lines(c, drawn["ust"], lambda l: limits(l)[2] > 1.25 and limits(l)[1] < X(-7.4) and limits(l)[3] < 3.95, .9, .0038, .048, (lambda x, y, k=k: (k * y, x)))
                crowns(c, k * 2.65, X(-10.45), .27)
        return draw
    def foreplane(c, s):
        for k in (1, -1):
            c.groove([(k * 1.25, X(-5.62)), (k * 2.15, X(-7.02))], .0036, 1.1)
            for q in (1.4, 1.7, 2.0):
                c.rivets([(k * q, canard.at(q)[0].x - .1), (k * q, canard.at(q)[1].x + .1)], .045, .0034, .28)
    def upright(c, s):
        outline(c, fin, swap=True)
        panel_lines(c, drawn["yan"], lambda l: limits(l)[2] > Z(1.55) and limits(l)[1] < X(-10.1) and limits(l)[3] < Z(3.4), 1.0, .0038, .048)
        c.text("255", X(-12.12), Z(2.33), .26, (.48, .50, .50), .85)
        c.text("7", X(-11.75), Z(1.82), .26, yellow, .80)
    under = lambda P: smooth(.03, -.03, P[..., 2] - np.where(np.abs(P[..., 1]) > 1.05, Z(WZ) + (np.abs(P[..., 1]) < 2.25) * (P[..., 0] > X(-7.45)) * .22, Z(.56) + .02 * noise3(P * (.6, .6, 1), 1.2, 4)))
    radome = lambda P: smooth(X(-2.50), X(-2.48), P[..., 0])
    solmus = lambda c_, k: tuple(k * v + .010 for v in c_)
    spec = {"color": GREY, "faded": solmus(GREY, 1.12), "waves": .40, "age": .60, "rough": .50, "camo": [(LOW, solmus(LOW, 1.05), under), (RADOME, solmus(RADOME, 1.05), radome)],
            "plumes": [((X(-4.4), .47, Z(.28)), (X(-6.2), .60, Z(.30)), .08, .22, .55), ((X(-12.9), 0, Z(1.2)), (X(-13.6), 0, Z(1.2)), .5, .6, .30)],
            "wear": [((X(-4.4), s * .5, Z(1.0)), .5, .40) for s in (1, -1)] + [((X(-8.2), s * .8, Z(1.1)), .8, .35) for s in (1, -1)]}
    return {"spec": spec, "draw": {"sol": sides, "sag": sides, "ust": top, "alt": bottom, "kanat_ust": planform(False), "kanat_alt": planform(True), "stab_ust": foreplane, "stab_alt": foreplane, "dik_sol": upright, "dik_sag": upright}}


def gripen(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((1.8, -.62, 1.6), (4.6, .62, 3.2), (-.25, 0, -.10), .90)], room(CANOPY))
    looks_more((.18, .205, .225), (.55, .57, .57))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-4.9), .40, Z(1.22)))
    body, dome, skin, cowl = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(FRONT, "Root"), (SIDE_, "Canopy")], SILL, wall=.032, back=X(-4.05), rails=moved([(-4.2, 1.17), (-4.9, 1.24), (-5.5, 1.30)]))
    surfaces = wings()
    back_end()
    gear()
    stores()
    fittings(skin, cowl)
    clips = {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip((X(JET[0]), 0, Z(.916)), JET[1])}
    done = lambda shape, folder, name: coat(folder, name, **coat_gripen(*surfaces))
    return {"paint": done, "doors": [h.door for h in HATCHES], "clips": clips, "moves": lambda folder: write_moves(folder, clips)}


MODELS = {"GRIPEN_01": gripen}
