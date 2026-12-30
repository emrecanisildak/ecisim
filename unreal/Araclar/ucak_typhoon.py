# Eurofighter Typhoon'un dışı. Ölçüler Commons'taki dört görünüşlü çizimden okundu (boy 15,55 m, açıklık 10,95 m); hata ~3 cm.
# Yerden yükseklik çizimdeki iki tekerlek hizasının ortasıdır. Yuva içleri, yazılar ve numara göz kararıdır.
# Tablolar çizimin ekseninde yazılır (x burun ucunda 0); X ve Z modele taşır.
import ucak_genel
from ucak_ek import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_03/Savas_03.blend"
X, Z, moved, at3, lift = frame(7.55, .86)
GREY, RADOME, EDGE = (.225, .247, .262), (.196, .214, .228), (.155, .168, .178)
WZ, BUTT = .800, -5.40
lead = lambda y: float(np.interp(y, [.70, 1.10, 5.17], [-5.53, -6.05, -11.325]))
trail = lambda y: lerp(-12.72, -12.55, (y - 1.22) / 3.95)
ratio = lambda y: lerp(.046, .040, (y - .8) / 4.4)
JET = (-13.80, .428, .335, .62)
ENGINE = (.455, .985)


def wing_at(x, y):
    """Kanadın alt ve üst yüzünün x, y'deki yüksekliği."""
    t = min(max((lead(y) - x) / (lead(y) - trail(y)), 0), 1)
    h = max(float(half(t, "ince")) * ratio(y) * (lead(y) - trail(y)), .008)
    return WZ - h, WZ + h


def nose_rows():
    out = [egg(*r) for r in ((-.085, 1.105, 1.135, .013, 1.12), (-.22, 1.045, 1.205, .070, 1.125), (-.55, .972, 1.360, .165, 1.150), (-1.05, .912, 1.530, .285, 1.205), (-1.60, .872, 1.678, .388, 1.262), (-2.15, .855, 1.780, .468, 1.315), (-2.50, .857, 1.835, .520, 1.330, 2, 2.2))]
    out += [egg(-3.00, .862, 1.870, .572, 1.335, 2.1, 2.4), egg(-3.50, .870, 1.890, .612, 1.335, 2.3, 2.6), egg(-4.00, .880, 1.900, .652, 1.330, 2.5, 2.7), egg(-4.50, .884, 1.915, .690, 1.320, 2.8, 2.7), egg(-5.00, .884, 1.945, .730, 1.300, 3.2, 2.6)]
    return out + [egg(BUTT + .012, .884, 1.985, .762, 1.290, 3.4, 2.5)]


def rows():
    out = nose_rows()
    out += [slice_(BUTT, .195, (.35, .214), (.68, .282), (.885, .372), (.925, .560), (.930, .790, .830), (.775, 1.060), (.735, 1.560), (.48, 1.885), 1.985),
            slice_(-5.72, .206, (.35, .224), (.70, .292), (.905, .385), (.955, .580), (.985, .770, .840), (.792, 1.050), (.742, 1.560), (.47, 1.945), 2.105),
            slice_(-6.02, .213, (.36, .230), (.72, .296), (.925, .392), (.985, .590), (1.085, .770, .840), (.820, 1.050), (.755, 1.530), (.45, 1.975), 2.235)]
    k = [-12.7, -11.6, -9.7, -8.6, -7.5, -6.5]
    for x in (-6.5, -7.1, -7.7, -8.3, -8.9, -9.5, -10.1, -10.7, -11.3, -11.62, -11.95, -12.35, -12.68):
        at = lambda *v: float(np.interp(x, k, v))
        b, y, w, top = at(.408, .345, .282, .262, .238, .222), at(1.215, 1.44, 1.43, 1.28, 1.10, 1.095), at(1.015, 1.040, .965, .925, .880, .842), at(1.785, 1.795, 1.915, 1.995, 2.070, 2.175)
        if x < -11.6:
            y = 1.225
        lo, hi = wing_at(x, y)
        out.append(slice_(x, b, (.36, b + .012), (.72, b + .055), (y - .135, b + .165), (y - .015, min(lo - .02, .600)), (y, lo, hi), (lerp(w, y, .22), hi + .055), (.955 * w, 1.33), (.36 + .10 * w, at(1.665, 1.665, 1.735, 1.775, 1.82, 1.88)), top))
    out += [slice_(-13.02, .425, (.36, .437), (.70, .482), (.96, .580), (1.170, .700), (1.215, .775, .825), (1.02, .950), (.960, 1.260), (.50, 1.610), 1.785), slice_(-13.20, .440, (.36, .450), (.68, .495), (.90, .610), (1.070, .720), (1.110, .785, .830), (.985, .980), (.930, 1.260), (.50, 1.590), 1.780),
            slice_(-13.42, .462, (.36, .472), (.66, .515), (.84, .640), (.935, .800), (.955, .950, .985), (.930, 1.110), (.830, 1.330), (.47, 1.535), 1.770), slice_(-13.78, .520, (.40, .532), (.62, .558), (.78, .660), (.880, .830), (.900, .965, 1.000), (.875, 1.120), (.760, 1.330), (.44, 1.450), 1.735)]
    return [lift(r) for r in out]


CANOPY = [(-2.20, 1.58, 1.800, .05, 1.72, 2, 2), (-2.50, 1.56, 1.955, .250, 1.74, 2.1, 2.4), (-2.90, 1.55, 2.160, .370, 1.77, 2.3, 3), (-3.40, 1.56, 2.402, .447, 1.80, 2.5, 3.4), (-3.80, 1.58, 2.528, .475, 1.83, 2.5, 4), (-4.30, 1.62, 2.582, .482, 1.87, 2.5, 4), (-4.80, 1.67, 2.538, .466, 1.92, 2.4, 4),
          (-5.20, 1.74, 2.455, .420, 1.98, 2.3, 4), (-5.55, 1.84, 2.372, .345, 2.06, 2.2, 3.4), (-5.85, 1.95, 2.305, .230, 2.15, 2, 3), (-6.04, 2.06, 2.262, .09, 2.18, 2, 2)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-2.05, 1.795), (-3.60, 1.845), (-4.60, 1.905), (-5.45, 2.020), (-5.93, 2.190), (-6.06, 2.235), (-6.06, 3.2), (-2.05, 3.2)])
FRONT = moved([(-2.40, 1.875), (-2.60, 1.880), (-3.52, 1.900), (-3.38, 2.42), (-3.36, 3.0), (-2.30, 3.0)])
SIDE_ = moved([(-3.70, 1.935), (-4.60, 1.985), (-5.35, 2.090), (-5.66, 2.215), (-5.78, 2.300), (-5.78, 3.0), (-3.52, 3.0), (-3.54, 2.46)])


def fuselage():
    table = rows()
    cabin = [lift(r) for r in nose_rows() + [egg(-6.0, .884, 2.12, .765, 1.29, 3.4, 2.5)]]
    body, belly = Loft(table, .055, fill=2, arc=4), Loft(table, .045, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .045
    xs = [X(x) for x in (-2.75, -3.1, -3.6, -4.1, -4.6, -5.1, -5.45)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(cabin, Z(1.495), X(-5.52), X(-2.60)), hole, X(-5.48), X(-2.65), floor=Z(1.52), deep=Z(1.62))
    open_wells(shell, belly, (X(-5.62), X(-6.98), .150, Z(.62), Z(.235), 84), (X(-8.92), X(-9.80), .28, 1.13, Z(.70), Z(.300), 80, "ic"), Z(-.2))
    cowl = side_intake(shell, at3([(-4.47, .028, .742), (-4.47, .800, .790), (-4.72, .890, .372), (-4.86, .028, .145)]), at3([(BUTT - .1, .028, .790), (BUTT - .1, .905, .860), (BUTT - .1, .915, .345), (BUTT - .1, .028, .205)]),
                       [(at3([(-5.8, .17, .80), (-5.8, .80, .84), (-5.8, .80, .42), (-5.8, .17, .32)]), [.08, .08, .08, .08]), (at3([(-6.9, .12, 1.20), (-6.9, .72, 1.20), (-6.9, .74, .66), (-6.9, .12, .66)]), [.22, .22, .22, .22])],
                       [(X(-7.7), ENGINE[0], Z(.98), .325), (X(-8.3), ENGINE[0], Z(.98), .325)], [.010, .055, .070, .010], [.030, .070, .080, .030], wall=.026, cut=0, outer=(0, .2, .4, .6, .8, .92))
    for s in (1, -1):  # alığın ortadaki bölmesi ve gövdeyle arasındaki kama
        hull([(X(a), s * y, Z(z)) for a, z in ((-4.44, .75), (-4.86, .150), (-5.6, .78), (-5.6, .22)) for y in (0, .030)], "M_BoyaParca", sym=False)
    hull([(X(a), y, Z(z)) for a, w in ((-4.62, .05), (-5.5, .62)) for y in (-w, w) for z in (.74, .90)], "M_BoyaParca", sym=False)
    # Dikey kuyruğun dibindeki hava girişi
    st = [(-10.88, 1.875, 2.19, .105), (-11.4, 1.86, 2.195, .112), (-12.1, 1.76, 2.15, .110), (-13.0, 1.74, 2.12, .085), (-13.45, 1.75, 2.10, .035)]
    Shell([(X(a), Z(b), Z(c), w, Z((b + c) / 2), 5, 5) for a, b, c, w in st], 40, .08).solid("M_Boya")
    hull([(X(-10.872), y, Z(z)) for y in (-.082, .082) for z in (1.935, 2.165)] + [(X(-10.95), y, Z(z)) for y in (-.07, .07) for z in (1.95, 2.15)], "M_MotorIc", sym=False)
    # Burnun iki yanındaki kabartı (solda kızılötesi arayıcının yuvası)
    for s in (1, -1):
        Shell([(X(a), Z(z - q), Z(z + q), .85 * q, Z(z), 2.2, 2.2, 0, s * y) for a, q, z, y in ((-2.12, .035, 1.715, .345), (-2.28, .082, 1.715, .375), (-2.6, .085, 1.725, .425), (-3.0, .055, 1.740, .475), (-3.34, .010, 1.752, .505))], 32, .05).solid("M_Boya")
    lathe([(0, .072), (.030, .064), (.056, .035), (.066, 0), (.060, -.02), (0, -.02)], (X(-2.13), .345, Z(1.715)), "M_AraciCam", axis=(1, 0, .05), sides=28)
    return body, dome, skin, skin_of(cowl, True)


def wings():
    wing = Surface([(y, (X(lead(y)), y, Z(WZ)), (X(trail(y)), y, Z(WZ)), ratio(y)) for y in (.78, 1.10, 2.4, 3.8, 5.17)])
    wing.build([move("Slat", 1.84, 5.02, X(-7.42), X(-11.36), "on", "Slat_Ac", 22), move("Elevon1", 1.245, 3.20, X(-11.70), X(-11.84), clip={"Kumanda_Yunuslama": 28, "Kumanda_Yatis": 24}), move("Elevon2", 3.23, 5.10, X(-11.845), X(-11.99), clip={"Kumanda_Yunuslama": 28, "Kumanda_Yatis": 24})], points=18)
    hull([(X(a), s * y, Z(WZ + z)) for s in (1,) for a, y in ((-5.45, .90), (-5.86, 1.092), (-6.20, 1.10), (-6.20, .85), (-5.45, .85)) for z in (-.020, .020)], "M_Boya", sym=False, mirror=True, bevel=.008)
    Shell([(X(a), Z(.865 - q), Z(.865 + q), .92 * q, Z(.865), 2.3, 2.3, 0, 5.295) for a, q in ((-10.60, .008), (-10.72, .050), (-10.95, .090), (-11.4, .122), (-11.9, .128), (-12.4, .118), (-12.75, .092), (-12.93, .070), (-12.945, .030))], 40, .05).solid("M_Boya", mirror=True)
    cz = lambda y: Z(1.290 - .255 * (y - .55))
    le, te = (lambda y: float(np.interp(y, [.55, 1.80, 1.872], [-2.42, -3.70, -3.92]))), (lambda y: lerp(-3.86, -4.24, (y - .60) / 1.27))
    canard = Surface([(y, (X(le(y)), y, cz(y)), (X(te(y)), y, cz(y)), t) for y, t in ((.600, .050), (1.0, .048), (1.5, .044), (1.80, .040), (1.872, .022))], ada=1)
    canard.whole("Canard", (X(-3.30), .60, cz(.60)), (0, 1, -.255), {"Kumanda_Yunuslama": 40}, points=18, step=.4)
    lathe([(.050, -.06), (.056, 0), (.056, .05)], (X(-3.30), .600, cz(.600)), "M_Celik", axis=(0, 1, -.255), sides=26, mirror=True, bone="Canard_L")
    st = lambda z, a, b, t=.040: (Z(z), (X(a), 0, Z(z)), (X(b), 0, Z(z)), t)
    fin = Surface([st(1.70, -10.95, -14.19, .036), st(2.17, -11.42, -14.42, .038), st(4.10, -14.13, -15.33), st(4.42, -14.555, -15.485), st(4.52, -14.72, -15.53, .034), st(4.555, -14.95, -15.45, .02)], up=SIDE, mirror=False, ada=3)
    fin.build([move("Rudder", Z(1.86), Z(4.08), X(-13.53), X(-14.86), clip="Kumanda_Sapma", deg=50)], points=20)
    Shell([(X(a), Z(4.155 - q), Z(4.155 + q), q, Z(4.155), 2.2, 2.2) for a, q in ((-14.80, .005), (-14.90, .034), (-15.3, .040), (-15.42, .032), (-15.45, .010))], 20, .05).solid("M_BoyaParca")
    Shell([(X(a), Z(b), Z(c), w, Z((b + c) / 2), 3, 3) for a, b, c, w in ((-13.3, 1.45, 1.78, .12), (-13.9, 1.40, 1.745, .115), (-14.25, 1.40, 1.69, .085), (-14.42, 1.44, 1.64, .05), (-14.45, 1.48, 1.60, .03))], 28, .06).solid("M_Boya")
    return wing, canard, fin


def back_end():
    for s, tail in ((1, "_L"), (-1, "_R")):
        at = (X(JET[0]), s * ENGINE[0], Z(ENGINE[1]))
        lathe([(.446, .16), (.449, .02), (.444, -.03), (.425, -.05), (.40, -.05), (.40, .16)], at, "M_NozulDikis", axis=(1, 0, 0), sides=56)
        nozzle(at, JET[1], JET[2], JET[3], suffix=tail)


def gear():
    Leg("Main", (X(-9.24), 1.84, Z(.655)), (X(-9.35), 1.755, Z(-.530)), .335, .22, axles=((0, .115),), tyres=(.0,), fold=((AHEAD, -88),), thick=.080, share=.62, brace=((X(-9.20), 1.20, Z(.62)), (X(-9.27), 1.79, Z(.18))), way=-1, travel=.11)
    for s, tail in ((1, "_L"), (-1, "_R")):  # bacakla kapanan kanat altı kapağı
        hull([(X(a), s * y, Z(z)) for a, z in ((-8.98, .58), (-9.55, .58), (-9.04, -.12), (-9.12, -.42), (-9.52, -.42), (-9.56, -.12)) for y in (1.945, 1.957)], "M_Boya", sym=False, bone="MainLeg" + tail)
        box(X(-9.32), X(-9.22), min(s * 1.79, s * 1.95), max(s * 1.79, s * 1.95), Z(.05), Z(.09), "M_InisTakimi", bevel=.006, bone="MainLeg" + tail)
        hull([(X(a), s * y, wing_at(a, y)[0] + Z(0) - .002 + q) for a in (-8.98, -9.55) for y in (1.40, 1.92) for q in (0, .004)], "M_MotorIc", sym=False)
    Leg("Nose", (X(-5.66), 0, Z(.50)), (X(-5.32), 0, Z(-.645)), .215, .125, axles=((0, -.02),), tyres=(.0,), fold=((SIDE, 78),), thick=.058, share=.62, brace=((X(-6.35), 0, Z(.56)), (X(-5.50), 0, Z(-.02))), way=1, travel=.085, mirror=False, style="catal", steer=120)
    lamps((X(-5.52), 0, Z(.05)), .11, .050)


def stores():
    low = lambda x, y: Z(wing_at(x, y)[0])
    for y, x0, x1, drop_ in ((2.73, -7.98, -10.30, .22), (3.62, -9.55, -11.05, .17), (4.45, -10.55, -11.62, .14)):
        z = low((x0 + x1) / 2, y)
        pylon(y, X(x0), X(x1), z + .03, z - drop_, .044, .30)
    for name, x, y, d in (("StoreTank", -9.2, 2.73, .24), ("StoreIn", -10.3, 3.62, .19), ("StoreOut", -11.1, 4.45, .16)):
        for s, side_ in ((1, "_L"), (-1, "_R")):
            bones[name + side_] = ("Root", (X(x), s * y, low(x, y) - d))
    for s, side_ in ((1, "_L"), (-1, "_R")):
        bones["StoreTip" + side_] = ("Root", (X(-11.8), s * 5.295, Z(.865)))
    tank((X(-8.90), 2.73, low(-9.1, 2.73) - .49), 4.75, .272, "StoreTank_L")
    missile((X(-10.35), 3.62, low(-10.3, 3.62) - .28), 3.66, .089, "StoreIn_L", "M_FuzeGri", .50, front=(-.05, .42, .16), back=(-1.60, .26, .15))
    missile((X(-10.55), 4.45, low(-11.1, 4.45) - .24), 2.90, .083, "StoreOut_L", "M_FuzeGri", seeker=True, back=(-1.28, .28, .14))
    for x, y, z in ((-6.75, .985, .455), (-11.35, 1.03, .335)):  # gövdeye yarı gömülü füzeler
        missile((X(x), y, Z(z)), 3.60, .089, "Root", "M_FuzeGri", .50, front=(-.05, .36, .13), back=(-1.58, .24, .12))


def fittings(skin, cowl):
    for s in (1, -1):
        hull([(X(a), s * y, Z(z)) for a, y, z in ((-2.80, .545, 1.18), (-3.05, .56, 1.18), (-2.92, .80, 1.12), (-3.03, .80, 1.12)) for z in (z - .006, z + .006)], "M_Celik", sym=False)
        patch(skin, "yan", rect(X(-4.75), X(-4.40), Z(1.500), Z(1.575), .008), "M_FormasyonIsik", s, .004)
        patch(skin, "yan", rect(X(-5.42), X(-4.50), Z(1.375), Z(1.418), .02), "M_BoyaParca", s, .010)
        for k in range(12):
            patch(skin, "yan", rect(X(-5.775 - .040 * k), X(-5.755 - .040 * k), Z(.86 + .012 * k), Z(1.10), .002), "M_BoyaKoyu", s, .004)
        for k in range(12):
            patch(cowl, "yan", rect(X(-4.975 - .040 * k), X(-4.955 - .040 * k), Z(.70), Z(.80), .002), "M_BoyaKoyu", s, .004)
        Shell([(X(a), Z(z - .55 * q), Z(z + .55 * q), .7 * q, Z(z), 2, 2, 0, s * y) for a, q, z, y in ((-5.15, .01, 1.02, .80), (-5.28, .10, 1.02, .815), (-5.45, .10, 1.02, .83), (-5.60, .02, 1.03, .82))], 24, .05).solid("M_BoyaParca")
        for q, (y, r) in enumerate(((.46, .085), (.46, .105))):   # sırttaki yuvarlak çıkışlar
            patch(skin, "ust", [(X((-11.15, -12.22)[q]) + r * math.cos(a), s * y + r * math.sin(a)) for a in (2 * math.pi * i / 24 for i in range(24))], "M_BoyaKoyu", 1, .004)
        for k in range(6):
            patch(skin, "ust", rect(X(-13.20), X(-13.05), s * (.45 + .075 * k) - .012, s * (.45 + .075 * k) + .012, .003), "M_BoyaKoyu", 1, .004)
        Shell([(X(a), Z(b), Z(.70), w, Z(.62), 2, 2, 0, s * 2.02) for a, b, w in ((-10.6, .67, .015), (-11.1, .60, .060), (-11.7, .585, .065), (-12.3, .64, .035), (-12.5, .70, .01))], 24, .06).solid("M_BoyaParca")
        Shell([(X(a), Z(b), Z(.70), w, Z(.63), 2, 2, 0, s * 3.66) for a, b, w in ((-10.7, .69, .015), (-11.2, .63, .055), (-11.8, .62, .06), (-12.3, .66, .035), (-12.45, .72, .01))], 24, .06).solid("M_BoyaParca")
    blade(X, Z, [(-7.95, 2.03), (-8.10, 2.33), (-8.24, 2.33), (-8.22, 2.01)])
    blade(X, Z, [(-5.52, .20), (-5.555, .02), (-5.64, .03), (-5.66, .20)], y=.27)
    blade(X, Z, [(-9.60, .29), (-9.65, .19), (-10.20, .18), (-10.36, .31)], t=.05, look="M_BoyaParca")
    lathe([(.020, -.20), (.020, .03), (.034, .03), (.034, -.20)], (X(-5.25), -.80, Z(1.02)), "M_MotorIc", axis=(1, 0, 0), sides=16)
    lights((X(-10.72), 5.345, Z(.865)), (X(-15.45), 0, Z(4.155)), (X(-9.05), 0, Z(1.965)), (X(-8.2), 0, Z(.252)), .020)


def painter(wing, canard, fin):
    drawn_side = lambda l: limits(l)[1] < X(-1.9) and limits(l)[3] < Z(1.93) and limits(l)[0] > X(-13.8) and not (limits(l)[2] > Z(.55) and limits(l)[3] < Z(1.06) and limits(l)[0] < X(-5.8)) and not (limits(l)[2] > Z(.88) and limits(l)[3] < Z(1.34) and limits(l)[1] > X(-4.3)) and limits(l)[2] > Z(.18)
    drawn_top = lambda l: max(abs(limits(l)[2]), abs(limits(l)[3])) < 1.10 and limits(l)[1] < X(-5.7) and limits(l)[0] > X(-13.8)
    lines = drawn_lines("ucak_typhoon")
    PINK, NAVY = (.36, .085, .085), (.055, .075, .150)
    cockade = lambda c, x, z, r: rings(c, x, z, [(r, NAVY), (.52 * r, PINK)], .80)
    def extra(c, s):
        cockade(c, X(-4.98), Z(1.19), .125)
        triangle(c, X(-3.62), Z(1.72), .12)
        c.text("ZK344", X(-9.6), Z(1.46), .15, INK, .75)
    def on_wing(c, k, low):
        panel_lines(c, lines["ust"], lambda l: limits(l)[2] > 1.15 and limits(l)[1] < X(-6.0) and limits(l)[3] < 5.15 and limits(l)[0] > X(-12.8), 1.0, .0038, .048, (lambda x, y, k=k: (k * y, x)))
        cockade(c, k * 3.75, X(-10.85), .30)
        for y in (1.7, 2.3, 3.0, 3.7, 4.4):
            c.rivets([(k * y, X(lead(y) - .65)), (k * y, X(-11.55))], .045, .0034, .28)
        for x0, y1 in ((-8.6, 2.7), (-9.8, 3.6), (-10.8, 4.4)):
            c.groove([(k * 1.12, X(x0)), (k * y1, X(x0))], .0036, .9)
    def on_fin(c):
        panel_lines(c, lines["yan"], lambda l: limits(l)[2] > Z(2.12) and limits(l)[1] < X(-11.3) and limits(l)[3] < Z(4.5), 1.0, .0038, .048)
        for q, ink in enumerate((NAVY, (.42, .43, .43), PINK)):
            x = X(-12.62) - .105 * q
            c.fill([(x, Z(2.42)), (x - .105, Z(2.42)), (x - .105, Z(2.72)), (x, Z(2.72))], ink, .75)
        c.text("344", X(-14.15), Z(3.55), .16, INK, .75)
        for z in (2.5, 3.0, 3.5):
            c.rivets([(X(-11.42 - 1.41 * (z - 2.17) - .2), Z(z)), (X(-13.45 - .59 * (z - 1.86)), Z(z))], .045, .0034, .28)
    radome = lambda P: smooth(X(-2.16), X(-2.14), P[..., 0])
    front_edges = lambda P: (np.abs(P[..., 1]) > 1.9) * smooth(-.075, -.065, P[..., 0] - np.interp(np.abs(P[..., 1]), [1.1, 5.17], [X(-6.05), X(-11.325)])) * (P[..., 2] < Z(1.2)) * (P[..., 0] < X(-6.0))
    spec = {"color": GREY, "faded": faded(GREY), "waves": .35, "age": .52, "rough": .50, "camo": [(RADOME, faded(RADOME, 1.05), radome), (EDGE, faded(EDGE, 1.05), front_edges)],
            "plumes": [((X(-13.0), s * .45, Z(1.2)), (X(-13.75), s * .45, Z(1.2)), .45, .5, .40) for s in (1, -1)] + [((X(-5.3), -.80, Z(1.02)), (X(-6.6), -.86, Z(1.04)), .05, .16, .60)],
            "wear": [((X(-4.2), s * .62, Z(1.75)), .5, .35) for s in (1, -1)] + [((X(-8.0), s * .9, Z(1.0)), .8, .3) for s in (1, -1)]}
    words = [("RESCUE", -4.05, 1.62, .034, RED), ("DANGER", -4.62, .60, .034, RED), ("FUEL", -7.0, 1.36, .028), ("GROUND HERE", -8.7, 1.20, .024), ("HYD", -11.2, 1.18, .028), ("NO STEP", -10.4, 1.30, .026), ("AIR 28V", -6.4, .58, .024)]
    return scheme(X, Z, wing, canard, fin, spec, "ucak_typhoon", (drawn_side, drawn_top), (-2.15, -2.8, -3.5, -6.6, -7.9, -9.2, -10.6, -11.9, -13.0), (.88, 1.85), (), ((-7.55, .42, .40, .16), (-8.35, .44, .36, .16), (-10.6, .52, .44, .18), (-12.2, .60, .40, .18)), words, extra, None, None, on_wing, on_fin, None, width=.85, belly=(-2.2, -13.6), grid=((-10.2, -13.3, .52, .30),))


def typhoon(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((2.0, -.62, 1.9), (4.95, .62, 3.8), (-.04, 0, .13), .90)], room(CANOPY))
    looks_more((.205, .226, .240), (.55, .57, .57))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-5.95), 0, Z(2.20)))
    body, dome, skin, cowl = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(FRONT, "Root"), (SIDE_, "Canopy")], SILL, wall=.034, back=X(-3.56), rails=moved([(-3.8, 1.90), (-4.6, 1.95), (-5.3, 2.04)]))
    surfaces = wings()
    back_end()
    gear()
    stores()
    fittings(skin, cowl)
    centres = [(X(JET[0]), s * ENGINE[0], Z(ENGINE[1])) for s in (1, -1)]
    return finish(surfaces, painter, {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip(None, JET[1], suffixes=("_L", "_R"), centres=centres)})


MODELS = {"TYPHOON_01": typhoon}
