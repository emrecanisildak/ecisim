# F-35A'nın dışı. Hatlar Commons'taki üç görünüş çiziminden okundu (boy 15,67 m, açıklık 10,67 m, yükseklik 4,38 m); hata ~4 cm.
# Çizim takımları kapalı gösterir: dingil ve iz fotoğraflara göre tahmindir. Yuvaların içi, yazılar ve numaralar göz kararıdır.
# Tablolar çizimin ekseninde yazılır (x burunda 0, z karnın en altında 0); X ve Z modele taşır, eski kokpit yerinde kalır.
import ucak_genel
from ucak_genel import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_05/Savas_05.blend"
X, Z = (lambda x: x + 6.35), (lambda z: z + .73)
GREY, TAPE, RADOME = (.128, .138, .146), (.176, .188, .197), (.150, .160, .168)
ROOT, WZ, BUTT = 2.15, 1.30, -6.0
LIP = [(-4.72, 1.03, 1.475), (-4.25, 1.47, 1.245), (-4.90, 1.19, .56), (-5.06, .60, .50)]
moved = lambda line: [(X(a), Z(b)) for a, b in line]
lead = lambda y: lerp(-8.0, -10.0, (y - 2.33) / 3.0)
trail = lambda y: lerp(-12.45, -11.58, (y - 1.83) / 3.5)
ratio = lambda y: lerp(.046, .040, (y - ROOT) / 3.18)


def lift(r):
    return (X(r[0]), *[(p[0], Z(p[1]), p[2]) for p in r[1:]])


def rows():
    out = [keel(*r) for r in ((-.015, 1.030, 1.062, .014, 1.046), (-.12, .970, 1.125, .068, 1.05), (-.4, .850, 1.250, .200, 1.06), (-.8, .725, 1.385, .355, 1.075), (-1.2, .632, 1.475, .455, 1.09), (-1.6, .567, 1.555, .507, 1.105))]
    for x, zb, zt, w, zc, *p in ((-2.0, .530, 1.610, .548, 1.12, (.505, 1.36), (.365, 1.555), (.20, 1.602)), (-2.5, .495, 1.615, .610, 1.14, (.575, 1.40), (.470, 1.575), (.25, 1.610)), (-3.0, .470, 1.625, .670, 1.16, (.640, 1.42), (.572, 1.585), (.30, 1.620)),
                                 (-3.5, .445, 1.720, .740, 1.19, (.700, 1.48), (.602, 1.680), (.32, 1.715)), (-4.0, .420, 1.865, .805, 1.22, (.755, 1.54), (.620, 1.800), (.33, 1.860)), (-4.4, .402, 2.080, .895, 1.25, (.810, 1.60), (.610, 1.930), (.32, 2.050))):
        out.append(keel(x, zb, zt, w, zc, *p))
    side = [(.35, .0), (.60, .46), (.72, .90), (.93, 1.22)]
    thin = lambda x, b, w, z, p7, p8, p9, top: slice_(x, b, (.35, b + .005), *side[1:], (w, z - .02, z + .02), p7, p8, p9, top)
    out += [thin(-4.72, .390, 1.000, 1.31, (.90, 1.65), (.66, 1.88), (.46, 2.09), 2.300), thin(-5.3, .355, 1.000, 1.34, (.92, 1.66), (.70, 1.855), (.50, 2.02), 2.280), thin(BUTT + .012, .262, 1.000, 1.34, (.95, 1.620), (.735, 1.800), (.52, 1.980), 2.253)]
    h = lambda x: max(float(half((lead(ROOT) - x) / (lead(ROOT) - trail(ROOT)), "ince")) * ratio(ROOT) * (lead(ROOT) - trail(ROOT)), .006)
    out += [slice_(BUTT, .260, (1.24, .264), (1.42, .355), (1.545, .85), (1.625, 1.17), (1.655, 1.265, 1.345), (1.40, 1.450), (.95, 1.620), (.52, 1.980), 2.253),
            slice_(-6.45, .215, (1.27, .22), (1.46, .335), (1.575, .85), (1.68, 1.17), (1.715, 1.265, 1.345), (1.46, 1.565), (.95, 1.670), (.52, 1.945), 2.150), slice_(-7.1, .212, (1.28, .218), (1.475, .335), (1.60, .85), (1.75, 1.15), (1.785, 1.26, 1.345), (1.48, 1.555), (.95, 1.672), (.54, 1.940), 2.142),
            slice_(-7.5, .210, (1.28, .216), (1.48, .335), (1.61, .83), (1.88, 1.08), (1.975, 1.262, 1.340), (1.50, 1.555), (.95, 1.672), (.55, 1.935), 2.138), slice_(-7.86, .208, (1.28, .214), (1.48, .335), (1.61, .82), (1.98, 1.01), (2.147, 1.285, 1.318), (1.50, 1.555), (.95, 1.672), (.56, 1.930), 2.132)]
    for x in (-8.0, -8.3, -8.8, -9.4, -10.0, -10.6, -11.2, -11.7, -12.1, -12.35):
        k = [-12.4, -11.6, -10.6, -9.0, -7.9]
        at = lambda *v: float(np.interp(x, k, v))
        out.append(slice_(x, at(.245, .195, .180, .200, .208), (at(.90, 1.08, 1.20, 1.28, 1.28), at(.27, .205, .185, .206, .214)), (at(1.20, 1.36, 1.44, 1.48, 1.48), at(.50, .37, .335, .335, .335)), (at(1.52, 1.56, 1.60, 1.61, 1.61), at(.93, .84, .81, .82, .82)),
                          (at(1.86, 1.98, 2.04, 2.04, 1.99), at(1.12, 1.03, .985, .985, 1.00)), (ROOT, WZ - h(x), WZ + h(x)), (at(1.42, 1.48, 1.50, 1.50, 1.50), at(1.50, 1.53, 1.55, 1.555, 1.555)), (at(.92, .95, .95, .95, .95), at(1.60, 1.64, 1.66, 1.67, 1.672)), (at(.50, .54, .56, .57, .56), at(1.83, 1.87, 1.885, 1.91, 1.93)), at(2.00, 2.035, 2.065, 2.105, 2.131)))
    out += [slice_(-12.42, .247, (.89, .273), (1.19, .51), (1.51, .94), (1.80, 1.13), (1.90, 1.265, 1.335), (1.41, 1.50), (.92, 1.60), (.50, 1.83), 1.998, .004), slice_(-12.75, .30, (.70, .34), (.95, .60), (1.12, .98), (1.18, 1.14), (1.20, 1.22, 1.32), (1.05, 1.48), (.78, 1.63), (.42, 1.83), 1.965, .02),
            slice_(-13.3, .488, (.29, .555), (.515, .755), (.655, 1.05), (.682, 1.14), (.686, 1.17, 1.24), (.62, 1.49), (.45, 1.70), (.24, 1.832), 1.868, .02)]
    return [lift(r) for r in out]


CANOPY = [(-1.80, 1.50, 1.625, .06, 1.58, 2, 2), (-1.95, 1.48, 1.690, .170, 1.58, 1.8, 2.4), (-2.20, 1.46, 1.845, .300, 1.58, 1.7, 3), (-2.50, 1.45, 2.030, .410, 1.58, 1.65, 3.4), (-2.80, 1.45, 2.215, .500, 1.59, 1.65, 4), (-3.05, 1.45, 2.345, .540, 1.60, 1.68, 4), (-3.35, 1.46, 2.415, .556, 1.63, 1.72, 4),
          (-3.65, 1.48, 2.430, .552, 1.68, 1.76, 4), (-4.00, 1.52, 2.415, .530, 1.76, 1.8, 4), (-4.35, 1.62, 2.370, .485, 1.86, 1.85, 4), (-4.62, 1.75, 2.330, .420, 1.94, 1.9, 4), (-4.90, 1.95, 2.292, .300, 2.04, 2, 3)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-1.70, 1.60), (-2.02, 1.575), (-2.95, 1.565), (-4.50, 1.985), (-4.74, 2.33), (-4.74, 3.2), (-1.70, 3.2)])
GLASS = moved([(-1.98, 1.70), (-2.10, 1.668), (-2.98, 1.655), (-4.43, 2.065), (-4.62, 2.345), (-4.62, 3.2), (-1.90, 3.2)])
MAIN_WELL = [(-7.50, 1.40), (-9.86, 1.40), (-9.86, 2.0), (-7.50, 2.0)]


def fuselage():
    table = rows()
    body, belly = Loft(table, .06, fill=2, arc=4), Loft(table, .05, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .05
    xs = [X(x) for x in (-2.05, -2.3, -2.6, -3.0, -3.4, -3.8, -4.2, -4.5)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(1.30), X(-4.75), X(-1.8)), hole, X(-4.62), X(-1.95), floor=Z(1.36), deep=Z(1.45))
    nose = [(-2.48, -.27), (-4.62, -.27), (-4.62, .27), (-2.48, .27)]
    top = lambda line, g=0.0: [(X(a), b) for a, b in line]
    cut_wells(shell, [prism("ust", rounded(top(nose), .03), Z(.2), Z(1.27))] + both("ust", rounded(top(MAIN_WELL), .04), Z(.2), Z(1.245)))
    for s, side_ in ((1, "_L"), (-1, "_R")):
        flat = [(X(-2.483), s * .002), (X(-2.483), s * .267), (X(-4.617), s * .267), (X(-4.617), s * .002)]
        Hatch("NoseDoor" + side_, belly, prism("ust", flat[::s], Z(.2), Z(1.0)), (X(-3.5), s * .267, Z(.46)), (1, 0, 0), s * 88, x=(X(-4.617), X(-2.483)), ribs=(.15, .4, .65, .9))
        flat = [(X(-7.503), s * 1.403), (X(-7.503), s * 1.997), (X(-9.857), s * 1.997), (X(-9.857), s * 1.403)]
        Hatch("MainDoor" + side_, belly, prism("ust", flat[::s], Z(.2), Z(1.12)), (X(-8.7), s * 1.997, Z(1.0)), (1, 0, 0), s * 44, x=(X(-9.857), X(-7.503)), ribs=(.12, .38, .62, .88))
        for q, (y, z) in enumerate(((1.44, .98), (1.445, 1.08), (1.95, 1.17), (1.7, 1.225))):
            pipe([(X(-7.55), s * y, Z(z)), (X(-8.7), s * (y + .006), Z(z - .004)), (X(-9.8), s * y, Z(z))], (.012, .009, .014, .010)[q], ("M_Celik", "M_Hortum", "M_InisTakimi", "M_Hortum")[q], sides=6)
        for x in (-7.9, -8.4, -8.9, -9.4):
            box(X(x) - .012, X(x) + .012, s * 1.70 - .29, s * 1.70 + .29, Z(1.20), Z(1.244), "M_YuvaBeyaz")
        for y, z in ((.25, .95), (.252, 1.10)):
            pipe([(X(-2.52), s * y, Z(z)), (X(-3.6), s * y, Z(z + .004)), (X(-4.58), s * y, Z(z))], .010, "M_Celik" if s > 0 else "M_Hortum", sides=6)
    at = lambda line: [(X(a), b, Z(c)) for a, b, c in line]
    side_intake(shell, at(LIP), at([(BUTT, .80, 1.675), (BUTT, 1.655, 1.335), (BUTT, 1.43, .30), (BUTT, .55, .262)]),
                [(at([(-5.9, .86, 1.42), (-5.7, 1.50, 1.24), (-5.9, 1.26, .50), (-6.0, .60, .44)]), [.10, .10, .20, .12]), (at([(-7.0, .62, 1.50), (-7.0, 1.24, 1.42), (-7.0, 1.12, .62), (-7.0, .46, .56)]), [.26, .24, .26, .24])],
                [(X(-7.9), .66, Z(1.16), .40), (X(-8.7), .52, Z(1.22), .385)], [.05, .07, .20, .10], [.03, .04, .10, .05], wall=.030, cut=2)
    # Alığın önündeki tümsek (gövdenin yanağında) ve alığın arkasındaki kama
    Shell([(X(a), Z(b), Z(c), d, Z(e), 2, 2, 0, y) for a, b, c, d, e, y in ((-3.30, 1.02, 1.22, .02, 1.12, .71), (-3.7, .84, 1.35, .080, 1.09, .725), (-4.2, .68, 1.44, .135, 1.06, .745), (-4.7, .60, 1.48, .190, 1.03, .755), (-5.1, .57, 1.49, .205, 1.02, .75), (-5.6, .60, 1.45, .13, 1.02, .73), (-6.1, .8, 1.3, .03, 1.05, .70))], 56, .06).solid("M_Boya", mirror=True)
    return body, dome, skin


def wings():
    st = lambda y: (y, (X(lead(y)), y, Z(WZ - .008 * (y - ROOT))), (X(trail(y)), y, Z(WZ - .008 * (y - ROOT))), ratio(y))
    wing = Surface([st(y) for y in (ROOT - .005, 2.40, 3.4, 4.4, 5.24)] + [(5.30, (X(-10.0), 5.30, Z(1.275)), (X(-11.59), 5.30, Z(1.275)), .034), (5.335, (X(-10.06), 5.335, Z(1.275)), (X(-11.585), 5.335, Z(1.275)), .018)])
    wing.build([move("Slat", 2.42, 5.22, X(-8.46), X(-10.30), "on", "Flap_Ac", 22), move("Flap", 2.18, 4.72, X(-11.645), X(-11.0), clip={"Flap_Ac": 26, "Kumanda_Yatis": 26})], points=16)
    for y, long in ((2.72, .95), (4.05, .85)):  # eyleyici kaplamaları
        x = -11.51 + (y - 2.72) * .254
        Shell([(X(x + .55 * long), Z(1.17), Z(1.27), .03, Z(1.24), 2, 2, 0, y), (X(x + .2), Z(1.09), Z(1.28), .07, Z(1.21), 2, 2.4, 0, y), (X(x - .25), Z(1.12), Z(1.28), .065, Z(1.22), 2, 2.4, 0, y), (X(x - .42 * long), Z(1.21), Z(1.275), .02, Z(1.25), 2, 2, 0, y)], 24, .06).solid("M_BoyaParca", mirror=True)
    tail = lambda y: Z(1.33 + .025 * (y - 1.0))
    back = lambda y: lerp(-15.67, -15.02, (y - 1.0) / 2.65)
    fore = lambda y: -14.33 + (y - .98) * .30 if y < 1.63 else lerp(-13.13, -14.15, (y - 2.15) / 1.5)
    stab = Surface([(y, (X(fore(y)), y, tail(y)), (X(back(y)), y, tail(y)), t) for y, t in ((.985, .052), (1.3, .050), (1.625, .048), (1.66, .040), (2.15, .040), (2.9, .037), (3.55, .034), (3.62, .026), (3.65, .012))], ada=1)
    stab.whole("Stab", (X(-13.95), 1.64, tail(1.64)), (0, 1, 0), {"Kumanda_Yunuslama": 44, "Kumanda_Yatis": 15.4}, points=18, step=.4)
    lathe([(.05, -.05), (.058, 0), (.058, .05)], (X(-13.95), 1.62, tail(1.6)), "M_Celik", axis=(0, 1, 0), sides=26, mirror=True, bone="Stab_L")
    q = lambda z: (z - 1.42) / 2.23
    fy = lambda z: lerp(1.45, 2.235, q(z))
    fin = Surface([(Z(z), (X(lerp(-11.52, -13.53, q(z)) - e), fy(z), Z(z)), (X(lerp(-14.02, -14.90, q(z))), fy(z), Z(z)), t) for z, t, e in ((1.36, .050, 0), (1.62, .050, 0), (2.6, .046, 0), (3.54, .040, 0), (3.62, .030, 0), (3.65, .014, .05))], up=V(0, 2.23, -.785).normalized(), ada=3)
    fin.build([move("Rudder", Z(1.64), Z(3.55), X(-13.46), X(-14.42), clip="Kumanda_Sapma", deg=50)], points=18)
    # Kuyruk kirişleri ve kuyrukların dibi
    boom = [(-10.9, 1.00, 1.34, .12, 1.22, 1.62), (-11.6, .92, 1.44, .30, 1.22, 1.55), (-12.3, .90, 1.49, .43, 1.22, 1.44), (-12.9, .93, 1.50, .46, 1.23, 1.34), (-13.5, .99, 1.485, .42, 1.25, 1.25), (-13.95, 1.05, 1.46, .37, 1.27, 1.20), (-14.22, 1.10, 1.43, .30, 1.28, 1.16), (-14.31, 1.16, 1.40, .24, 1.29, 1.14)]
    Shell([(X(a), Z(b), Z(c), w, Z(m), 2.6, 2.6, 0, y) for a, b, c, w, m, y in boom], 56, .08).solid("M_Boya", mirror=True)
    Shell([(X(a), Z(1.36), Z(c), w, Z(1.42), 1.6, 2, 0, y) for a, c, w, y in ((-11.35, 1.46, .02, 1.45), (-11.9, 1.54, .07, 1.455), (-12.8, 1.585, .105, 1.46), (-13.6, 1.575, .09, 1.46), (-14.05, 1.50, .02, 1.46))], 32, .07).solid("M_Boya", mirror=True)
    return wing, stab, fin


def back_end():
    at = (X(-13.30), 0, Z(1.178))
    nozzle(at, .645, .365, .76)
    kabuk.hoop([(.690, .06), (.694, .0), (.680, -.05), (.655, -.05), (.655, .06)], at, "M_NozulDikis", axis=(1, 0, 0), sides=60)
    for k in range(15):  # tırtıklı ek yeri
        turn = Matrix.Translation(at) @ Matrix.Rotation(2 * math.pi * (k + .5) / 15, 4, "X")
        hull([(.02, y, .693) for y in (-.12, .12)] + [(-.11, 0, .672)] + [(.02, y, .680) for y in (-.12, .12)] + [(-.11, 0, .664)], "M_BoyaParca", sym=False, move=turn)
    # Kancanın karındaki kaplaması
    Shell([(X(-10.55), Z(.17), Z(.30), .06, Z(.24), 2, 2), (X(-10.9), Z(.085), Z(.32), .26, Z(.22), 2, 2.6), (X(-11.4), Z(.030), Z(.34), .34, Z(.22), 2, 2.6), (X(-11.9), Z(.095), Z(.42), .30, Z(.28), 2, 2.6), (X(-12.5), Z(.235), Z(.50), .17, Z(.36), 2, 2.4), (X(-12.95), Z(.375), Z(.55), .04, Z(.46), 2, 2)], 44, .08).solid("M_Boya")


def gear():
    Leg("Main", (X(-9.52), 1.62, Z(1.10)), (X(-9.62), 1.66, Z(-.24)), .406, .25, axles=((0, -.08),), tyres=(.215,), fold=((SIDE, -93),), twist=84, thick=.085, share=.66, brace=((X(-8.55), 1.58, Z(1.16)), (X(-9.56), 1.64, Z(.52))), way=-1, travel=.10)
    Leg("Nose", (X(-4.36), 0, Z(1.02)), (X(-4.40), 0, Z(-.24)), .295, .19, axles=((-.02, -.195),), fold=((SIDE, -95),), thick=.062, share=.66, brace=((X(-3.45), 0, Z(1.12)), (X(-4.38), 0, Z(.42))), way=-1, travel=.085, mirror=False, style="catal", steer=120)
    at = V(X(-4.385), 0, Z(.18))
    box(at.x + .03, at.x + .07, -.17, .17, at.z - .025, at.z + .025, "M_InisTakimi", bevel=.006, bone="NoseStrut")
    for y in (-.13, .13):
        lathe([(.02, -.05), (.052, -.03), (.056, .02), (.046, .014), (0, .014)], at + V(.10, y, 0), "M_InisTakimi", axis=(1, 0, 0), sides=26, bone="NoseStrut")
        lathe([(.045, .015), (.03, .023), (0, .026)], at + V(.10, y, 0), "M_InisFari", axis=(1, 0, 0), sides=24, bone="NoseStrut")


def fittings(skin):
    # Burun altındaki yedi pencereli arayıcı
    ring_ = [(-1.18, .055, .60), (-1.32, .16, .555), (-1.62, .20, .505), (-1.93, .15, .515), (-2.05, .05, .545)]
    low = [(-1.42, .05, .485), (-1.62, .085, .455), (-1.80, .05, .462)]
    pts = lambda t: [(X(a), s * b, Z(c)) for a, b, c in t for s in (1, -1)]
    hull(pts(ring_) + pts(low) + pts([(-1.3, .10, .66), (-1.9, .12, .60)]), "M_Boya", bevel=.006)
    tree_ = skin_of(parts[-1][0])
    for q in ([(-1.24, .012), (-1.24, .055), (-1.40, .045), (-1.40, .012)], [(-1.27, .085), (-1.34, .140), (-1.55, .165), (-1.57, .100), (-1.42, .062)], [(-1.61, .103), (-1.61, .170), (-1.86, .130), (-1.78, .062)], [(-1.45, .010), (-1.45, .040), (-1.62, .072), (-1.78, .040), (-1.78, .010)]):
        for s in (1, -1):
            patch(tree_, "alt", [(X(a), s * b) for a, b in q], "M_AraciCam", 1, .004)
    for s in (1, -1):  # formasyon ışıkları, dağıtık kameralar
        patch(skin, "yan", rect(X(-5.65), X(-4.80), Z(1.045), Z(1.085), .012), "M_FormasyonIsik", s, .004)
        patch(skin, "yan", [(X(a), Z(b)) for a, b in ((-1.86, .92), (-1.93, .985), (-2.0, .92), (-1.93, .855))], "M_AraciCam", s, .004)
    for q in ([(-1.50, -.05), (-1.50, .05), (-1.60, .07), (-1.60, -.07)], [(-6.33, -.035), (-6.33, .035), (-6.42, .035), (-6.42, -.035)]):
        patch(skin, "ust", [(X(a), b) for a, b in q], "M_AraciCam", 1, .004)
    for s in (1, -1):  # dikey kuyruktaki şeritler
        n = V(0, 2.23, -.785).normalized()
        for out in (1, -1):
            p = [V(X(a), lerp(1.45, 2.235, (z - 1.42) / 2.23), Z(z)) + n * (out * .062) for a, z in ((-12.62, 2.08), (-12.70, 2.08), (-13.22, 2.70), (-13.14, 2.70))]
            sheet_quad([V(v.x, s * v.y, v.z) for v in p], "M_FormasyonIsik")
    side_lights(X(-10.55), 5.335, Z(1.275), .035)
    lathe([(0, .03), (.022, .02), (.026, 0), (0, 0)], (X(-14.86), 2.21, Z(3.55)), "M_BeyazIsik", axis=(-1, 0, 0), sides=14, mirror=True)
    beacon((X(-9.0), 0, Z(2.10)), 1, .035)
    beacon((X(-9.6), .55, Z(.195)), -1, .035)
    for s in (1, -1):  # hız ölçüm uçları
        pipe([(X(-1.45), s * .47, Z(.98)), (X(-1.40), s * .535, Z(.965)), (X(-1.22), s * .545, Z(.965))], .011, "M_Celik", sides=8)
    for y in (2.55, 3.4, 4.2, 5.0):
        x = trail(y)
        rod((X(x) + .01, y, Z(1.29)), (X(x) - .15, y, Z(1.282)), .0035, "M_MatSiyah", end=.0015, sides=5, mirror=True)


def coat_f35(wing, stab, fin):
    black, ink, red = (.02, .021, .022), (.062, .067, .072), (.30, .03, .02)
    at = lambda t: [(X(a), Z(b)) for a, b in t]
    tape = lambda c, line, w=.045: [c.fill(strip(a, b, w), TAPE, .85) for a, b in zip(line, line[1:])]
    def strip(a, b, w):
        (x0, y0), (x1, y1) = a, b
        n = math.hypot(x1 - x0, y1 - y0) or 1
        ox, oy = -(y1 - y0) / n * w / 2, (x1 - x0) / n * w / 2
        return [(x0 + ox, y0 + oy), (x1 + ox, y1 + oy), (x1 - ox, y1 - oy), (x0 - ox, y0 - oy)]
    def closed(c, line, w=.045, screws=.05):
        loop = line + line[:1]
        tape(c, loop, w)
        c.groove(line, .0045, 1.5, True)
        c.rivets(line, screws, .0036, .28, True, -.02)
    hexa = lambda x, z, a, b: at([(x + a, z), (x + .55 * a, z + b), (x - .55 * a, z + b), (x - a, z), (x - .55 * a, z - b), (x + .55 * a, z - b)])
    def sides(c, s):
        closed(c, hexa(-3.50, 1.10, .30, .22)), closed(c, hexa(-3.50, .72, .30, .16))
        closed(c, hexa(-5.85, .78, .32, .17))
        closed(c, at([(-6.02, .97), (-6.12, 1.03), (-7.35, 1.03), (-7.35, .98), (-7.85, .95), (-7.95, .80), (-7.75, .66), (-6.9, .70), (-6.75, .63), (-6.12, .63)]))
        closed(c, at([(-9.05, 1.0), (-10.3, .97), (-10.45, .84), (-10.3, .72), (-9.35, .69), (-9.25, .84)])), closed(c, at([(-10.85, .92), (-11.6, .95), (-11.7, .85), (-11.55, .76), (-10.9, .74), (-10.95, .83)]))
        for line in (at([(-2.0, .62), (-2.15, .69), (-3.0, .60), (-4.6, .54)]), at([(-6.25, .30), (-6.4, .40), (-6.3, .47), (-8.0, .53), (-9.9, .60), (-10.25, .55), (-10.35, .40), (-10.2, .32)]), at([(-5.3, 1.55), (-5.0, 1.47)]), at([(-4.9, 2.27), (-6.1, 2.18)])):
            tape(c, line)
            c.groove(line, .0045, 1.5)
        for x in (-1.32, -4.66, -8.6, -11.2, -12.1):  # tırtıklı ek yerleri
            z = [Z(v) for v in np.arange(.3, 1.6, .11)]
            line = [(X(x) + (.035 if i % 2 else -.035), v) for i, v in enumerate(z)]
            tape(c, line, .05)
            c.groove(line, .004, 1.2)
        tape(c, at([(-.05, 1.05), (-4.25, 1.245)]), .035)
        tape(c, at([(-13.05, .5), (-13.05, 1.9)]), .10)
        star_bar(c, X(-2.98), Z(.95), .11, ink)
        for w, x, z in (("KURTARMA", -2.62, 1.42), ("BASMAYIN", -8.6, 1.52), ("TEHLİKE", -4.42, 1.10), ("YAKIT", -5.3, .82), ("TOPRAKLAMA", -7.2, .56), ("KORUYUCU KAPAK", -4.35, .92)):
            c.text(w, X(x), Z(z), .030, ink, .8)
        for x, z in ((-4.1, .72), (-6.55, .52), (-9.0, .52), (-10.6, 1.05), (-5.1, 1.18)):
            c.text("BASMAYIN", X(x), Z(z), .020, ink, .7)
        return [(at([(-.02, .4), (-1.32, .4), (-1.32, 1.7), (-.02, 1.7)]), RADOME[0] / GREY[0])]
    def top(c, s):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        for k in (1, -1):
            closed(c, P([(-5.35, 1.58), (-5.75, 1.50), (-5.80, 1.36), (-5.62, 1.36)], k)), closed(c, P([(-6.15, 1.60), (-7.0, 1.60), (-7.1, 1.45), (-7.0, 1.30), (-6.15, 1.38), (-6.25, 1.5)], k))
            for a in np.arange(-6.2, -6.98, -.05):
                c.fill(P([(a, 1.55), (a - .022, 1.55), (a - .022, 1.36), (a, 1.36)], k), black, .85)
            for line in (P([(-4.95, .30), (-6.35, .06)], k), P([(-6.45, .62), (-9.0, .66), (-12.2, .60)], k), P([(-8.75, 1.25), (-9.6, 1.0), (-11.6, .95), (-12.4, 1.1)], k), P([(-6.45, .62), (-6.45, .33)], k), P([(-7.95, 2.12), (-9.0, 1.55), (-11.6, 1.52), (-12.35, 2.0)], k)):
                tape(c, line)
                c.groove(line, .0045, 1.5)
            closed(c, P([(-7.7, .70), (-7.85, .85), (-7.75, .98), (-7.6, .84)], k))
            c.text("BASMAYIN", X(-8.2), k * 1.75, .05, ink, .7)
        closed(c, P([(-7.30, 0), (-7.42, .24), (-8.05, .24), (-8.25, 0), (-8.05, -.24), (-7.42, -.24)]))      # yakıt alma ağzı
        for k in (1, -1):
            c.fill(P([(-6.5, .24), (-6.5, .32), (-7.32, .20), (-7.32, .13)], k), (.36, .37, .37), .75)
        for x in (-8.7, -10.2, -11.7):
            line = [(X(x) + (.04 if i % 2 else -.04), v) for i, v in enumerate(np.arange(-1.45, 1.5, .145))]
            tape(c, line, .05)
            c.groove(line, .004, 1.2)
        return [(P([(-.02, -.6), (-1.32, -.6), (-1.32, .6), (-.02, .6)]), RADOME[0] / GREY[0])]
    def bottom(c, s):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        for k in (1, -1):
            closed(c, P([(-6.05, .30), (-6.30, .62), (-6.05, .95), (-6.3, 1.22), (-10.1, 1.24), (-10.35, .92), (-10.1, .60), (-10.35, .30)], k), .055)   # silah yuvası
            c.groove(P([(-6.2, .76), (-10.2, .76)], k), .005, 1.6)
            tape(c, P([(-6.2, .76), (-10.2, .76)], k), .05)
            closed(c, P([(-4.8, .12), (-5.0, .34), (-5.7, .34), (-5.85, .12)], k))
            closed(c, P([(-10.7, .55), (-10.9, .95), (-11.7, .92), (-11.8, .5)], k))
        for x in (-1.32, -5.9, -10.5, -12.2):
            line = [(X(x) + (.04 if i % 2 else -.04), v) for i, v in enumerate(np.arange(-1.3, 1.35, .13))]
            tape(c, line, .05)
            c.groove(line, .004, 1.2)
    def planform(under):
        def draw(c, s):
            for k in (1, -1):
                P = lambda t: [(k * b, X(a)) for a, b in t]
                for m in wing.moving:  # oynar yüzeylerin çevresindeki şerit
                    q = np.linspace(*m["q"], 6)
                    line = [(k * v, wing.on(m, v)) for v in q]
                    ends = [(k * v, wing.at(v)[1 if m["where"] == "arka" else 0].x) for v in m["q"]]
                    tape(c, [ends[0]] + line + [ends[1]], .06)
                    c.groove([ends[0]] + line + [ends[1]], .006, 2.0)
                tape(c, [(k * v, wing.at(v)[0].x - .035) for v in (2.2, 5.3)], .08), tape(c, [(k * v, wing.at(v)[1].x + .035) for v in (2.2, 5.3)], .08)
                for a, b in ((2.6, .35), (3.45, .5), (4.3, .4)):
                    x = lerp(lead(a), trail(a), .45)
                    closed(c, P([(x + .3, a), (x + .1, a + .18), (x - .3, a + .18), (x - .5, a), (x - .3, a - .18), (x + .1, a - .18)]), .04)
                line = P([(lead(y) - (.34 if i % 2 else .30) * (lead(y) - trail(y)), y) for i, y in enumerate(np.arange(2.25, 5.3, .16))])
                tape(c, line, .04), c.groove(line, .004, 1.0)
                c.text("BASMAYIN", k * 3.2, X(trail(3.2) + .35), .045, ink, .7)
                if under:
                    for y in (2.95, 4.05):
                        closed(c, P([(-9.5 - (y - 2.95) * .4, y + .06), (-10.6 - (y - 2.95) * .2, y + .06), (-10.6 - (y - 2.95) * .2, y - .06), (-9.5 - (y - 2.95) * .4, y - .06)]), .03)
            star_bar(c, -4.35 if not under else 4.35, X(-10.45), .16, ink)
        return draw
    def tailplane(c, s):
        for k in (1, -1):
            for a, b in ((0, .04), (1, -.04)):
                tape(c, [(k * q, stab.at(q)[a].x - b) for q in (1.68, 2.2, 3.6)], .08)
            c.groove([(k * 1.7, X(-14.4)), (k * 3.3, X(-14.75))], .004, 1.2)
    def upright(c, s):
        outline(c, fin, swap=True)
        m = fin.moving[0]
        line = [(m["x"][0], m["q"][0]), (m["x"][1], m["q"][1])]
        tape(c, line, .06)
        for a, b in ((0, .04), (1, -.04)):
            tape(c, [(fin.at(q)[a].x - b, q) for q in (Z(1.45), Z(3.6))], .08)
        c.text("HL", X(-13.35), Z(3.08), .34, ink, .9, 1.05)
        c.text("AF 19", X(-13.02), Z(2.55), .085, ink, .9)
        c.text("5410", X(-13.55), Z(2.52), .15, ink, .9)
    spec = {"color": GREY, "faded": tuple(1.10 * v + .008 for v in GREY), "waves": .30, "age": .42, "rough": .52,
            "plumes": [((X(-12.9), 0, Z(1.2)), (X(-13.3), 0, Z(1.2)), .8, 1.0, .30)] + [((X(-11.3), s * .9, Z(.5)), (X(-13.0), s * .9, Z(.8)), .3, .5, .25) for s in (1, -1)],
            "wear": [((X(-3.4), s * .6, Z(1.6)), .6, .35) for s in (1, -1)] + [((X(-7.4), s * 1.5, Z(1.5)), .8, .3) for s in (1, -1)]}
    return {"spec": spec, "draw": {"sol": sides, "sag": sides, "ust": top, "alt": bottom, "kanat_ust": planform(False), "kanat_alt": planform(True), "stab_ust": tailplane, "stab_alt": tailplane, "dik_sol": upright, "dik_sag": upright}}


def f35(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((1.9, -.62, 1.7), (4.9, .62, 3.7), (0, 0, -.15), .93)], room(CANOPY))
    looks_more(GREY)
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-1.92), 0, Z(1.60)))
    body, dome, skin = fuselage()
    inside(old[0], body, dome, hud=False)
    parts.append(old)
    canopy(dome, [(GLASS, "Canopy")], SILL, wall=.036, rails=moved([(-2.3, 1.62), (-3.0, 1.62), (-3.8, 1.83), (-4.4, 2.0)]))
    inner = dome.mesh(.03)                                      # camın içindeki yay
    o = coloured(inner, "M_CamKenar")
    boolean(o, coloured(dome.mesh(.075), "M_CamKenar"))
    boolean(o, coloured(prism("yan", moved([(-2.58, 1.58), (-2.70, 1.58), (-3.08, 2.6), (-2.98, 2.6)]), -2, 2), "M_CamKenar"), "INTERSECT")
    dress(o, "M_CamKenar", "Canopy")
    surfaces = wings()
    back_end()
    gear()
    fittings(skin)
    clips = {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip((X(-13.30), 0, Z(1.178)), .645)}
    done = lambda shape, folder, name: coat(folder, name, **coat_f35(*surfaces))
    return {"paint": done, "doors": [h.door for h in HATCHES], "clips": clips, "moves": lambda folder: write_moves(folder, clips)}


MODELS = {"F35_01": f35}
