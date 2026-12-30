# F/A-18F Super Hornet'in dışı. Yan, üst ve ön görünüş ölçüleri küçük bir üç görünüşlü şemadan (1 piksel = 8 cm) okundu, boy 18,31 m ve açıklık 13,62 m'ye ölçeklendi; hata ~10 cm.
# Alığın kesiti ve gövde ortasının yuvarlaklığı aynı ailenin C/D çiziminden uyarlandı. Panel çizgileri, yuva içleri, yazılar ve numara göz kararıdır.
# Tablolar burun ucunda x = 0, yerde z = 0 olan eksende yazılır; X ve Z modele taşır.
import ucak_genel
from ucak_ek import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_08/Savas_08.blend"
X, Z, moved, at3, lift = frame(9.15, 0)
TOP, LOW, RADOME = (.178, .205, .228), (.292, .330, .350), (.225, .250, .268)
ROOT, BUTT = 2.0, -9.90
WZ = lambda y: lerp(2.205, 2.02, (y - ROOT) / 4.55)
lead = lambda y: -9.05 - .523 * (y - 2.0)
trail = lambda y: lerp(-13.53, -13.30, (y - 1.55) / 5.0)
ratio = lambda y: lerp(.052, .040, (y - ROOT) / 4.5)
ENGINE = (.500, 2.075)
JET = (-16.93, .435, .345, .52)


def wing_at(x, y):
    """Kanadın alt ve üst yüzünün x, y'deki yüksekliği."""
    t = min(max((lead(y) - x) / (lead(y) - trail(y)), 0), 1)
    h = max(float(half(t, "ince")) * ratio(y) * (lead(y) - trail(y)), .008)
    return WZ(y) - h, WZ(y) + h


def rows():
    out = [egg(*r) for r in ((-.03, 1.732, 1.772, .02, 1.75), (-.14, 1.655, 1.868, .108, 1.762), (-.40, 1.595, 2.015, .212, 1.80), (-.90, 1.555, 2.200, .335, 1.86), (-1.5, 1.535, 2.365, .430, 1.92), (-2.1, 1.530, 2.500, .498, 1.98), (-2.7, 1.530, 2.615, .540, 2.03, 2.1, 2.1),
                             (-3.3, 1.530, 2.718, .562, 2.06, 2.3, 2.4), (-3.8, 1.530, 2.758, .574, 2.08, 2.5, 2.8), (-4.2, 1.530, 2.782, .580, 2.10, 2.7, 3.2))]
    wide = lambda x, tip, z, y4, y6, z6, y7, z7, y8, z8, zt, z1=1.545: slice_(x, 1.530, (.30, z1), (.50, 1.70), (.578, 2.02), (y4, z - .055), (tip, z - .010, z + .010), (y6, z6), (y7, z7), (y8, z8), zt)
    out += [wide(-4.38, .580, 2.480, .570, .545, 2.575, .465, 2.735, .26, 2.778, 2.788), wide(-4.60, .690, 2.470, .590, .565, 2.560, .475, 2.752, .26, 2.790, 2.800), wide(-5.10, 1.000, 2.440, .680, .625, 2.560, .492, 2.788, .27, 2.822, 2.832), wide(-5.80, 1.300, 2.400, .790, .665, 2.550, .495, 2.835, .28, 2.878, 2.890),
            wide(-6.50, 1.575, 2.355, .900, .720, 2.530, .485, 2.905, .28, 2.985, 3.010), wide(-7.00, 1.725, 2.325, .960, .770, 2.520, .500, 2.905, .28, 3.060, 3.105), wide(-7.25, 1.785, 2.310, .985, .800, 2.515, .505, 2.880, .29, 3.085, 3.150), wide(-7.80, 1.890, 2.285, 1.020, .860, 2.510, .515, 2.890, .30, 3.095, 3.160),
            wide(-8.40, 1.965, 2.255, 1.060, .920, 2.505, .530, 2.890, .31, 3.095, 3.160), wide(-9.00, 2.000, 2.225, 1.100, .980, 2.510, .545, 2.885, .32, 3.085, 3.152)]
    for x in (-9.12, -9.45, BUTT + .012):
        lo, hi = wing_at(x, ROOT)
        out.append(slice_(x, 1.530, (.30, 1.545), (.50, 1.70), (.578, 2.02), (1.12, 2.155), (ROOT, lo, hi), (1.02, 2.505), (.56, 2.880), (.33, 3.070), 3.142))
    k = [-13.5, -12.6, -11.7, -10.8, -9.9]
    for x in (BUTT, -10.3, -10.8, -11.3, -11.8, -12.3, -12.8, -13.2, -13.48):
        at = lambda *v: float(np.interp(x, k, v))
        lo, hi = wing_at(x, ROOT)
        out.append(slice_(x, at(1.27, 1.22, 1.20, 1.22, 1.25), (.45, at(1.225, 1.160, 1.135, 1.150, 1.205)), (at(.93, .97, 1.01, 1.05, 1.10), at(1.205, 1.105, 1.060, 1.045, 1.075)), (at(1.19, 1.24, 1.31, 1.38, 1.420), at(1.55, 1.49, 1.44, 1.415, 1.420)), (at(1.32, 1.36, 1.42, 1.47, 1.500), min(lo - .035, 2.10)), (ROOT, lo, hi),
                          (at(1.22, 1.26, 1.28, 1.22, 1.03), at(2.505, 2.505, 2.495, 2.485, 2.503)), (at(.80, .80, .78, .70, .565), at(2.625, 2.650, 2.690, 2.770, 2.876)), (at(.28, .31, .34, .36, .332), at(2.680, 2.760, 2.880, 2.985, 3.066)), at(2.740, 2.850, 2.975, 3.070, 3.139)))
    out += [slice_(-13.70, 1.29, (.45, 1.245), (.92, 1.235), (1.165, 1.57), (1.205, 1.92), (1.225, 1.995, 2.095), (1.165, 2.42), (.80, 2.612), (.29, 2.665), 2.720), slice_(-14.6, 1.40, (.45, 1.335), (.90, 1.335), (1.13, 1.63), (1.180, 1.92), (1.190, 1.985, 2.080), (1.13, 2.39), (.80, 2.595), (.29, 2.640), 2.665),
            slice_(-15.6, 1.545, (.45, 1.465), (.86, 1.480), (1.075, 1.73), (1.130, 1.93), (1.140, 1.985, 2.080), (1.075, 2.38), (.76, 2.580), (.29, 2.610), 2.620), slice_(-16.4, 1.70, (.45, 1.580), (.82, 1.620), (1.00, 1.82), (1.050, 1.95), (1.055, 2.000, 2.100), (1.00, 2.36), (.70, 2.545), (.29, 2.540), 2.530),
            slice_(-16.88, 1.82, (.46, 1.650), (.77, 1.705), (.930, 1.88), (.962, 1.99), (.966, 2.030, 2.120), (.925, 2.32), (.68, 2.485), (.29, 2.450), 2.400)]
    return [lift(r) for r in out]


CANOPY = [(-3.40, 2.50, 2.728, .05, 2.62, 2, 2), (-3.65, 2.46, 2.862, .240, 2.63, 2.1, 2.4), (-4.00, 2.45, 3.035, .360, 2.65, 2.3, 3), (-4.40, 2.46, 3.222, .445, 2.68, 2.5, 3.4), (-4.80, 2.48, 3.362, .492, 2.71, 2.5, 3.6), (-5.30, 2.50, 3.432, .508, 2.75, 2.5, 3.6), (-5.80, 2.53, 3.420, .502, 2.79, 2.5, 3.6),
          (-6.20, 2.57, 3.368, .475, 2.83, 2.4, 3.6), (-6.55, 2.64, 3.292, .415, 2.89, 2.3, 3.4), (-6.85, 2.74, 3.222, .290, 2.97, 2.2, 3), (-7.10, 2.90, 3.170, .10, 3.05, 2, 2)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-3.25, 2.712), (-4.60, 2.775), (-5.80, 2.855), (-6.60, 2.985), (-6.98, 3.100), (-7.12, 3.150), (-7.12, 4.0), (-3.25, 4.0)])
FRONT = moved([(-3.62, 2.800), (-3.85, 2.795), (-4.56, 2.830), (-4.44, 3.24), (-4.40, 4.0), (-3.5, 4.0)])
SIDE_ = moved([(-4.76, 2.860), (-5.80, 2.930), (-6.45, 3.035), (-6.74, 3.145), (-6.84, 3.235), (-6.84, 4.0), (-4.58, 4.0), (-4.62, 3.28)])


def fuselage():
    table = rows()
    body, belly = Loft(table, .06, fill=2, arc=4), Loft(table, .05, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .045
    xs = [X(x) for x in (-3.95, -4.3, -4.7, -5.2, -5.7, -6.2, -6.5)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(2.20), X(-6.72), X(-3.80)), hole, X(-6.56), X(-3.85), floor=Z(2.23), deep=Z(2.33))
    open_wells(shell, belly, (X(-3.75), X(-5.95), .235, Z(2.16), Z(1.555), 86), (X(-11.02), X(-13.02), .62, 1.13, Z(1.62), Z(1.13), 82, "ic"), Z(.4))
    corners = lambda x, i, o, top, low, lean: at3([(x, i, top), (x, o, top - .03), (x, o - lean, low + .01), (x, i - .10, low)])
    cowl = side_intake(shell, at3([(-8.30, .72, 2.150), (-8.48, 1.52, 2.095), (-9.62, 1.24, 1.165), (-9.44, .58, 1.175)]), corners(BUTT - .1, .56, 1.485, 2.10, 1.092, .30),
                       [(corners(-10.7, .60, 1.36, 2.12, 1.25, .16), [.12] * 4), (corners(-11.7, .46, 1.22, 2.36, 1.62, .06), [.26] * 4)], [(X(-12.7), .55, Z(2.06), .40), (X(-13.3), .52, Z(2.07), .41)], [.05, .04, .14, .12], [.03, .03, .05, .05], wall=.030, cut=0, outer=(0, .2, .4, .6, .8, .92))
    for s in (1, -1):  # gövde ile alık arasındaki ayırıcı levha
        hull([(X(a), s * y, Z(z)) for a, z in ((-8.05, 2.16), (-9.30, 1.24), (-9.95, 2.16), (-9.95, 1.24)) for y in (.585, .600)], "M_BoyaParca", sym=False)
        hull([(X(a), s * y, Z(z)) for a, z in ((-8.75, 2.02), (-9.42, 1.40), (-9.95, 2.02), (-9.95, 1.40)) for y in (.50, .66)], "M_BoyaParca", sym=False)
    # Kanat dibindeki keskin çıkıntı levhası ve hava bıçakları
    for s in (1, -1):
        hull([(X(a), s * y, Z(z)) for a, z in ((-8.72, 2.50), (-9.30, 2.50), (-8.80, 2.585), (-9.26, 2.605)) for y in (.985, 1.000)], "M_BoyaParca", sym=False)
    return body, dome, skin, skin_of(cowl, True)


def wings():
    st = lambda y, e=0, t=None: (y, (X(lead(y) + e), y, Z(WZ(y))), (X(trail(y)), y, Z(WZ(y))), t or ratio(y))
    wing = Surface([st(ROOT - .005), st(3.2), st(4.66), st(4.70, .15), st(5.6, .12), st(6.50, .10)])
    flap_x, slat_x = (lambda y: lerp(-12.12, -12.78, (y - 1.75) / 4.65)), (lambda y: lerp(-9.98, -11.58, (y - 1.95) / 4.45))
    wing.build([move("Slat", 2.04, 6.42, X(slat_x(2.04)), X(slat_x(6.42)), "on", "Flap_Ac", 24), move("Flap", 2.03, 4.32, X(flap_x(2.03)), X(flap_x(4.32)), clip={"Flap_Ac": 32, "Kumanda_Yatis": 20}), move("Aileron", 4.35, 6.40, X(flap_x(4.35)), X(flap_x(6.40)), clip={"Kumanda_Yatis": 42})], points=16)
    # Kanat ucundaki füze rayı
    hull([(X(a), y, Z(z)) for a, w, h in ((-10.55, .012, .012), (-10.85, .05, .05), (-13.05, .05, .05), (-13.30, .02, .03)) for y in (6.56 - w, 6.56 + w) for z in (2.02 - h, 2.02 + h)], "M_BoyaParca", sym=False, mirror=True, bevel=.012)
    for y in (2.75, 3.75, 5.25):  # flap menteşelerinin kaportası
        x, z = flap_x(y), WZ(y)
        Shell([(X(x + .42), Z(z - .11), Z(z), .025, Z(z - .05), 2, 2, 0, y), (X(x + .05), Z(z - .165), Z(z), .048, Z(z - .07), 2, 2.4, 0, y), (X(x - .30), Z(z - .13), Z(z), .042, Z(z - .06), 2, 2.4, 0, y), (X(x - .55), Z(z - .05), Z(z), .015, Z(z - .02), 2, 2, 0, y)], 22, .06).solid("M_BoyaParca", mirror=True)
    # Kanadın katlandığı çizgideki menteşe kabartısı
    hull([(X(a), y, Z(WZ(4.76) + h)) for a in (-11.15, -12.62) for y, h in ((4.73, .0), (4.79, .0))] + [(X(a), 4.76, Z(WZ(4.76) + q * .085)) for a in (-11.35, -12.4) for q in (-1, 1)], "M_BoyaParca", sym=False, mirror=True, bevel=.01)
    sz = Z(2.020)
    fore, aft = (lambda y: lerp(-14.28, -16.93, (y - 1.17) / 2.55)), (lambda y: lerp(-17.05, -18.29, (y - 1.17) / 2.03) if y < 3.2 else lerp(-18.29, -18.02, (y - 3.2) / .52))
    stab = Surface([(y, (X(fore(y)), y, sz), (X(aft(y)), y, sz), t) for y, t in ((1.185, .046), (1.8, .044), (2.6, .040), (3.2, .036), (3.60, .034), (3.68, .024), (3.72, .012))], ada=1)
    stab.whole("Stab", (X(-16.25), 1.18, sz), (0, 1, 0), {"Kumanda_Yunuslama": 44, "Kumanda_Yatis": 15.4}, points=18, step=.4)
    lathe([(.060, -.06), (.068, 0), (.068, .05)], (X(-16.25), 1.165, sz), "M_Celik", axis=(0, 1, 0), sides=26, mirror=True, bone="Stab_L")
    fy, le, te = (lambda z: .985 + .364 * (z - 2.5)), (lambda z: -12.70 - .945 * (z - 2.60)), (lambda z: -15.68 - .19 * (z - 2.60))
    n = V(0, 1, -.364).normalized()
    fin = Surface([(Z(z), (X(le(z)), fy(z), Z(z)), (X(te(z) + e), fy(z), Z(z)), t) for z, t, e in ((2.34, .050, 0), (2.70, .048, 0), (3.7, .042, 0), (4.40, .038, 0), (4.44, .038, -.16), (4.80, .034, -.12), (4.86, .024, -.10), (4.885, .012, .04))], up=n, ada=3)
    fin.build([move("Rudder", Z(2.68), Z(4.20), X(-15.02), X(-15.52), clip="Kumanda_Sapma", deg=50)], points=20)
    for z, a, b, r in ((4.33, -14.95, -16.08, .034), (4.60, -15.4, -16.22, .030)):
        Shell([(X(a), Z(z - .005), Z(z + .005), .005, Z(z), 2, 2, 0, fy(z)), (X(a - .12), Z(z - r), Z(z + r), r, Z(z), 2, 2, 0, fy(z)), (X(b + .05), Z(z - r), Z(z + r), r, Z(z), 2, 2, 0, fy(z)), (X(b), Z(z - .6 * r), Z(z + .6 * r), .6 * r, Z(z), 2, 2, 0, fy(z))], 20, .05).solid("M_BoyaParca", mirror=True)
    return wing, stab, fin


def back_end():
    for s, tail in ((1, "_L"), (-1, "_R")):
        at = (X(JET[0]), s * ENGINE[0], Z(ENGINE[1]))
        lathe([(.455, .20), (.462, .04), (.455, -.02), (.436, -.05), (.41, -.05), (.41, .20)], at, "M_NozulDikis", axis=(1, 0, 0), sides=56)
        nozzle(at, JET[1], JET[2], JET[3], suffix=tail)
    # Kuyruk kancası
    rod((X(-14.10), 0, Z(1.24)), (X(-16.35), 0, Z(1.47)), .036, "M_Celik", sides=14)
    hull([(X(a), y, Z(z)) for a, z in ((-16.30, 1.52), (-16.55, 1.43), (-16.32, 1.40)) for y in (-.06, .06)], "M_Celik", sym=False, bevel=.01)
    for x in (-14.4, -14.95, -15.5):
        kabuk.hoop([(.041, .05), (.041, 0), (.03, 0), (.03, .05)], (X(x), 0, Z(1.24 + (-14.10 - x) * .102)), "M_Lastik", axis=(1, 0, -.1), sides=16)


def gear():
    Leg("Main", (X(-11.28), 1.02, Z(1.43)), (X(-11.50), 1.40, Z(.385)), .385, .27, axles=((0, 0),), tyres=(.165,), fold=((AHEAD, -21), (SIDE, 94)), twist=86, thick=.092, share=.60, brace=((X(-12.2), .95, Z(1.55)), (X(-11.40), 1.19, Z(.90))), way=-1, travel=.12)
    Leg("Nose", (X(-5.76), 0, Z(1.86)), (X(-5.48), 0, Z(.300)), .285, .155, axles=((0, 0),), tyres=(-.150, .150), fold=((SIDE, -96),), thick=.072, share=.62, brace=((X(-4.55), 0, Z(1.95)), (X(-5.62), 0, Z(1.05))), way=1, travel=.10, mirror=False, steer=120)
    lamps((X(-5.50), 0, Z(.95)), .10, .046)
    rod((X(-5.36), 0, Z(.46)), (X(-4.92), 0, Z(.78)), .024, "M_InisTakimi", sides=12, bone="NoseStrut")  # mancınık çubuğu


def stores():
    low = lambda x, y: Z(wing_at(x, y)[0])
    for y, x0, x1, drop_ in ((3.10, -9.75, -12.15, .30), (4.12, -10.35, -12.35, .24), (5.02, -10.95, -12.55, .20)):
        z = low((x0 + x1) / 2, y)
        pylon(y, X(x0), X(x1), z + .03, z - drop_, .050, .28)
    for name, x, y, d in (("StoreTank", -10.9, 3.10, .32), ("StoreOut", -11.6, 5.02, .22)):
        for s, side_ in ((1, "_L"), (-1, "_R")):
            bones[name + side_] = ("Root", (X(x), s * y, low(x, y) - d))
    for s, side_ in ((1, "_L"), (-1, "_R")):
        bones["StoreTip" + side_] = ("Root", (X(-11.7), s * 6.66, Z(2.02)))
    tank((X(-10.75), 3.10, low(-10.9, 3.10) - .645), 4.72, .335, "StoreTank_L")
    missile((X(-11.55), 5.02, low(-11.6, 5.02) - .315), 3.66, .089, "StoreOut_L", "M_FuzeGri", .50, front=(-.05, .42, .16), back=(-1.60, .26, .15))
    missile((X(-11.55), 6.70, Z(2.02)), 3.02, .064, "StoreTip_L", "M_FuzeGri", seeker=True, front=(1.02, .22, .13), back=(-1.30, .34, .16))
    # Gövdenin iki omzundaki füze ve nişan podu
    missile((X(-11.75), 1.36, Z(1.285)), 3.66, .089, "Root", "M_FuzeGri", .50, front=(-.05, .36, .12), back=(-1.60, .24, .11))


def fittings(skin, cowl):
    for s in (1, -1):
        patch(skin, "yan", rect(X(-2.55), X(-1.85), Z(2.02), Z(2.075), .008), "M_FormasyonIsik", s, .004)
        patch(skin, "yan", rect(X(-14.9), X(-14.2), Z(2.20), Z(2.255), .008), "M_FormasyonIsik", s, .004)
        for k in range(11):   # çevre soğutucunun ızgaraları
            patch(cowl, "yan", rect(X(-9.30 - .050 * k), X(-9.325 - .050 * k), Z(1.86), Z(2.02), .002), "M_BoyaKoyu", s, .004)
        for k in range(9):
            patch(skin, "ust", rect(X(-9.65 - .055 * k), X(-9.68 - .055 * k), s * .62 if s > 0 else -.90, s * .90 if s > 0 else -.62, .002), "M_BoyaKoyu", 1, .004)
        for q, (x, y, r) in enumerate(((-12.55, .62, .10), (-12.55, .62, .055))):
            patch(skin, "ust", [(X(x) + r * math.cos(a), s * y + r * math.sin(a)) for a in (2 * math.pi * i / 24 for i in range(24))], ("M_BoyaKoyu", "M_MotorIc")[q], 1, .004 + .003 * q)
        hull([(X(a), s * y, Z(z)) for a, y, z in ((-1.86, .465, 1.80), (-2.02, .485, 1.80), (-1.93, .60, 1.74), (-2.02, .60, 1.74)) for z in (z - .005, z + .005)], "M_Celik", sym=False)
        rod((X(-2.34), s * .505, Z(1.78)), (X(-2.34), s * .62, Z(1.74)), .012, "M_Celik", sides=10)
    # Topun namlu ağzı, ikmal borusu kapağı, dost düşman tanıma antenleri
    patch(skin, "ust", rect(X(-1.55), X(-.98), -.052, .052, .03), "M_BoyaKoyu", 1, .004)
    lathe([(.030, -.06), (.030, .03), (.044, .03), (.044, -.06)], (X(-1.05), 0, Z(2.225)), "M_MotorIc", axis=(1, 0, .28), sides=18)
    for k in range(5):
        blade(X, Z, [(-2.98 - .05 * 0, 2.655), (-3.02, 2.79), (-3.08, 2.80), (-3.10, 2.67)], y=.05 * (k - 2), t=.006, look="M_BoyaParca")
    blade(X, Z, [(-8.65, 3.14), (-8.78, 3.27), (-8.90, 3.27), (-8.92, 3.13)])
    blade(X, Z, [(-9.70, 3.13), (-9.86, 3.44), (-10.02, 3.45), (-10.02, 3.11)])
    blade(X, Z, [(-2.75, 1.54), (-2.82, 1.33), (-2.96, 1.31), (-3.00, 1.54)])
    blade(X, Z, [(-7.05, 1.54), (-7.12, 1.40), (-7.25, 1.40), (-7.30, 1.54)])
    lights((X(-12.9), 6.615, Z(2.05)), (X(-16.26), .985 + .364 * 2.10, Z(4.60)), (X(-10.6), 0, Z(3.07)), (X(-8.4), 0, Z(1.525)), .020)


def painter(wing, stab, fin):
    INK_, WORN = (.105, .122, .138), (.13, .15, .165)
    def level(P):
        """Koyu üst rengin sınırı: kanatta ve kuyrukta yüzeyin ortası, gövdede dalgasız bir çizgi."""
        y, x = np.abs(P[..., 1]), P[..., 0]
        line = np.interp(x, [X(-16.9), X(-13.6), X(-9.9), X(-7.5), X(-4.4), X(-2.2), X(0)], [2.24, 2.26, 2.26, 2.33, 2.46, 2.20, 1.90])
        line = np.where((y > 1.22) & (x < X(-8.6)), WZ(y), line)
        return np.where((y > 1.16) & (x < X(-13.65)), 2.02, line)
    upper = lambda P: smooth(-.012, .012, P[..., 2] - level(P))
    radome = lambda P: smooth(X(-1.66), X(-1.64), P[..., 0])
    rng = np.random.default_rng(18)
    def extra(c, s):
        star_bar(c, X(-7.35), Z(1.93), .20, INK_, .55)
        c.text("NAVY", X(-14.35), Z(1.78), .20, INK_, .62)
        c.text("210", X(-1.75) - .30, Z(2.20), .22, INK_, .62)
        triangle(c, X(-4.35), Z(2.64), .11)
        for a, b, z0, z1 in ((-1.7, -4.3, 1.60, 2.45), (-4.4, -9.0, 1.60, 2.20), (-10.1, -13.4, 1.20, 1.98), (-13.6, -16.7, 1.55, 2.45), (-7.4, -13.0, 2.58, 2.98)):
            panel_grid(c, (X(b), X(a), Z(z0), Z(z1)), rng, (.78, .30), (.34, .20), .62)
        for z in (1.98, 2.12):
            c.groove([(X(-1.66), Z(z)), (X(-8.9), Z(z - .02))], .0036, .9)
    def over(c):
        for k in (1, -1):
            panel_grid(c, (X(-13.2), X(-10.0), *sorted((k * .40, k * 1.30))), rng, (.80, .32), (.34, .20), .66)
            panel_grid(c, (X(-16.7), X(-13.6), *sorted((k * .10, k * .95))), rng, (.72, .30), (.32, .20), .66)
            panel_grid(c, (X(-8.9), X(-5.2), *sorted((k * .72, k * 1.55))), rng, (.85, .32), (.32, .18), .50)
            c.groove([(X(-4.5), k * .60), (X(-9.8), k * 1.08)], .004, 1.0)
        for text, x, y, size in (("NO STEP", -8.2, 1.35, .05), ("NO STEP", -8.2, -1.35, .05)):
            c.text(text, X(x), y, size, WORN, .6)
    def on_wing(c, k, low):
        star_y = 4.05 if (k > 0) != low else None
        if star_y:
            star_bar(c, k * star_y, X(-11.35), .30, INK_, .55)
        elif low or k < 0:
            c.text("NAVY", k * 3.9, X(-11.35), .42, INK_, .55)
        c.groove([(k * 4.76, X(lead(4.76) - .10)), (k * 4.76, X(trail(4.76) + .1))], .0044, 1.3)
        for y in (2.4, 3.0, 3.6, 4.2, 5.2, 5.8):
            c.rivets([(k * y, X(lead(y) - .95)), (k * y, X(-12.15 - .142 * (y - 1.75)))], .045, .0034, .28)
        for x0 in (-10.7, -11.4):
            c.groove([(k * 2.02, X(x0)), (k * 6.4, X(x0 - .9))], .0036, .9)
        panel_grid(c, (*sorted((k * 2.2, k * 4.6)), X(-12.05), X(-10.75)), rng, (.62, .42), (.30, .24), .45)
    def on_fin(c):
        c.text("AD", X(-14.55), Z(3.72), .46, INK_, .62)
        c.text("166", X(-14.75), Z(3.10), .13, INK_, .62)
        for z in (3.0, 3.5, 4.0, 4.4):
            c.rivets([(X(-12.70 - .945 * (z - 2.60) - .18), Z(z)), (X(-15.0 - .33 * (z - 2.68)), Z(z))], .045, .0034, .28)
        c.groove([(X(-13.25), Z(2.62)), (X(-14.95), Z(4.40))], .004, 1.0)
    spec = {"color": LOW, "faded": faded(LOW), "waves": .30, "age": .64, "rough": .52, "camo": [(TOP, faded(TOP), upper), (RADOME, faded(RADOME, 1.04), radome)],
            "plumes": [((X(-1.0), 0, Z(2.25)), (X(-3.2), 0, Z(2.66)), .06, .16, .45)] + [((X(-15.9), s * .5, Z(2.0)), (X(-16.85), s * .5, Z(2.05)), .5, .52, .40) for s in (1, -1)] + [((X(-12.6), s * .62, Z(2.68)), (X(-14.2), s * .64, Z(2.62)), .08, .20, .35) for s in (1, -1)],
            "wear": [((X(-5.6), s * .75, Z(2.5)), .6, .45) for s in (1, -1)] + [((X(-7.6), s * 1.2, Z(2.35)), .9, .40) for s in (1, -1)] + [((X(-12.0), s * .9, Z(2.6)), 1.1, .30) for s in (1, -1)]}
    words = [("RESCUE", -4.75, 2.62, .036, RED), ("DANGER", -8.75, 1.40, .04, RED), ("JET INTAKE", -9.05, 1.30, .034, RED), ("GROUND HERE", -10.6, 1.62, .026), ("HYD", -12.2, 1.55, .030), ("FUEL", -11.4, 1.80, .030), ("OXYGEN", -3.6, 2.10, .028), ("CAUTION", -15.7, 1.90, .032, RED), ("AIR 28V", -6.3, 1.72, .026)]
    return scheme(X, Z, wing, stab, fin, spec, None, None, (-1.66, -2.4, -3.2, -6.0, -6.9, -7.8, -8.6, -10.8, -11.8, -12.8, -13.6, -14.6, -15.6, -16.4), (1.6, 2.55), (), ((-2.9, 1.86, .44, .20), (-5.4, 1.90, .50, .24), (-6.5, 1.90, .46, .22), (-11.2, 1.72, .44, .18), (-14.9, 1.75, .40, .20)), words, extra, over, None, on_wing, on_fin, None,
                  width=1.0, belly=(-1.8, -16.6), grid=((-10.2, -16.2, .62, .32), (-1.8, -9.2, .22, .20)))


def fa18(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((1.9, -.62, 2.0), (5.45, .62, 3.9), (.12, 0, -.06), .88)], room(CANOPY))
    looks_more((.190, .215, .235), (.42, .45, .46))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-6.98), 0, Z(3.02)))
    body, dome, skin, cowl = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(FRONT, "Root"), (SIDE_, "Canopy")], SILL, wall=.036, back=X(-4.62), rails=moved([(-4.85, 2.83), (-5.8, 2.90), (-6.4, 3.00)]))
    surfaces = wings()
    back_end()
    gear()
    stores()
    fittings(skin, cowl)
    centres = [(X(JET[0]), s * ENGINE[0], Z(ENGINE[1])) for s in (1, -1)]
    return finish(surfaces, painter, {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip(None, JET[1], suffixes=("_L", "_R"), centres=centres)})


MODELS = {"FA18_01": fa18}
