# TUSAŞ HÜRJET'in dışı. Açıklık, boy ve kanat alanı üretici sayfasından, yükseklik broşüründen (13,6 x 9,5 x 5,1 m; 25 m²); hatlar Commons'taki fotoğraflardan okundu, uçlarda ~20 cm hata olabilir.
# Kokpitin içi ../Kaynak'taki eski modelden alınır. Dijital desenin kare düzeni rastgele üretilir, fotoğraftaki dağılıma benzetilmiştir.
# Tablolar burun ucunda x = 0, yerde z = 0 olan eksende yazılır.
from ucak_yerli import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Egitim_Ucaklari/Turk_Hurjet/Turk_Hurjet.blend"
X, Z, moved, at3, lift = frame(7.0, 0)
DEEP, MID_, PALE_, METAL = (.052, .064, .078), (.210, .235, .232), (.560, .580, .575), (.200, .200, .205)
BUTT, ROOT, WZ, RATIO = -6.0, 1.28, 2.265, .047
LE, TE = [(1.28, -6.42), (4.62, -8.74), (4.75, -8.92)], [(1.28, -9.93), (4.75, -9.93)]
lead = lambda y: float(np.interp(y, *zip(*LE)))
trail = lambda y: -9.93


def rows():
    out = [egg(*r) for r in ((-.008, 1.236, 1.264, .014, 1.25), (-.06, 1.205, 1.312, .062, 1.255), (-.20, 1.165, 1.405, .132, 1.28), (-.50, 1.120, 1.565, .228, 1.335), (-.90, 1.085, 1.745, .328, 1.405), (-1.40, 1.060, 1.940, .428, 1.495, 2.1, 2), (-1.90, 1.045, 2.095, .508, 1.580, 2.2, 2), (-2.22, 1.038, 2.180, .550, 1.640, 2.3, 2.1),
                             (-2.60, 1.030, 2.205, .582, 1.690, 2.4, 2.5), (-3.10, 1.022, 2.235, .608, 1.730, 2.4, 4), (-3.70, 1.018, 2.325, .628, 1.770, 2.5, 5.5), (-4.30, 1.015, 2.425, .642, 1.810, 2.6, 6), (-4.90, 1.012, 2.530, .650, 1.840, 2.7, 6), (-5.45, 1.010, 2.640, .656, 1.870, 2.8, 5), (-5.72, 1.010, 2.860, .660, 1.885, 2.8, 3.2), (BUTT + .012, 1.010, 2.945, .664, 1.90, 2.8, 2.5))]
    h = lambda x: max(float(half((LE[0][1] - x) / 3.51, "ince")) * RATIO * 3.51, .008)
    cut = lambda x, b, p1, p2, p3, p4, y, p7, p8, p9, top, t=None: slice_(x, b, p1, p2, p3, p4, (y, WZ - (t or h(x)), WZ + (t or h(x))), p7, p8, p9, top)
    out += [cut(BUTT, 1.010, (.36, 1.020), (.60, 1.165), (.72, 1.600), (1.02, 1.745), 1.105, (.70, 2.360), (.52, 2.685), (.31, 2.880), 2.942, .03), cut(-6.44, 1.012, (.37, 1.024), (.66, 1.185), (.82, 1.600), (1.05, 1.800), 1.20, (.76, 2.370), (.535, 2.662), (.29, 2.845), 2.900, .02), cut(-7.0, 1.020, (.38, 1.034), (.73, 1.215), (.95, 1.600), (1.085, 1.880), ROOT, (.86, 2.395), (.55, 2.635), (.27, 2.795), 2.848),
            cut(-8.0, 1.042, (.40, 1.056), (.80, 1.245), (1.03, 1.620), (1.120, 1.930), ROOT, (.85, 2.375), (.54, 2.565), (.26, 2.705), 2.755), cut(-9.0, 1.082, (.40, 1.098), (.80, 1.285), (1.03, 1.650), (1.110, 1.955), ROOT, (.83, 2.350), (.52, 2.515), (.25, 2.630), 2.675), cut(-9.92, 1.132, (.38, 1.150), (.75, 1.330), (.98, 1.670), (1.065, 1.965), 1.27, (.81, 2.325), (.51, 2.475), (.25, 2.570), 2.610),
            slice_(-10.35, 1.158, (.37, 1.180), (.71, 1.355), (.94, 1.690), (1.020, 1.950), (1.055, 2.10, 2.17), (.84, 2.320), (.52, 2.460), (.25, 2.545), 2.580, .02), slice_(-11.1, 1.215, (.35, 1.240), (.65, 1.400), (.88, 1.720), (.930, 1.930), (.935, 2.02, 2.08), (.80, 2.300), (.50, 2.440), (.24, 2.515), 2.540, .05), slice_(-11.9, 1.300, (.30, 1.330), (.56, 1.470), (.74, 1.750), (.775, 1.925), (.775, 1.99, 2.04), (.68, 2.240), (.44, 2.400), (.21, 2.470), 2.490, .08)]
    out += [round_slice(-12.45, .565, 1.925, 1.06), round_slice(-12.96, .478, 1.930)]
    return [lift(r) for r in out]


CANOPY = [(-2.18, 2.02, 2.185, .05, 2.10, 2, 2), (-2.40, 2.00, 2.325, .265, 2.10, 2.1, 2.3), (-2.70, 1.98, 2.495, .390, 2.12, 2.2, 2.6), (-3.05, 1.98, 2.675, .465, 2.15, 2.3, 2.8), (-3.50, 2.00, 2.855, .512, 2.20, 2.4, 3), (-4.00, 2.05, 2.980, .532, 2.26, 2.4, 3), (-4.50, 2.12, 3.042, .537, 2.33, 2.4, 3), (-5.00, 2.20, 3.052, .532, 2.42, 2.4, 3),
          (-5.40, 2.28, 3.030, .516, 2.50, 2.4, 3), (-5.75, 2.38, 2.990, .485, 2.58, 2.3, 3), (-6.02, 2.50, 2.950, .430, 2.66, 2.2, 2.8)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-2.12, 2.160), (-2.50, 2.128), (-3.00, 2.138), (-3.50, 2.192), (-4.10, 2.278), (-4.80, 2.385), (-5.48, 2.500), (-5.70, 2.620), (-5.84, 2.940), (-5.88, 3.6), (-2.12, 3.6)])
FRONT = moved([(-2.34, 2.196), (-2.70, 2.178), (-3.22, 2.200), (-3.18, 2.50), (-3.14, 2.80), (-3.12, 3.6), (-2.28, 3.6)])
MID = moved([(-3.37, 2.226), (-3.90, 2.302), (-4.43, 2.380), (-4.42, 2.70), (-4.41, 3.6), (-3.26, 3.6), (-3.31, 2.50)])
REAR = moved([(-4.51, 2.394), (-5.00, 2.470), (-5.43, 2.545), (-5.58, 2.660), (-5.70, 2.920), (-5.73, 3.6), (-4.49, 3.6), (-4.50, 2.70)])


def fuselage():
    table = rows()
    body, belly = Loft(table, .06, fill=2, arc=4), Loft(table, .05, fill=3, arc=4)
    dome_ = Bubble(CANOPY, 88, .05)
    side = lambda x: dome_.at(x)[2] - .045
    xs = [X(x) for x in (-2.62, -2.9, -3.3, -3.8, -4.3, -4.8, -5.2, -5.50)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(1.505), X(-5.62), X(-2.48)), hole, X(-5.56), X(-2.54), floor=Z(1.53), deep=Z(1.64))
    open_wells(shell, belly, (X(-3.78), X(-5.32), .19, Z(1.49), Z(1.032), 86), (X(-7.02), X(-8.80), .59, 1.02, Z(1.90), Z(1.60), 104, "dis"), Z(.4))
    side_intake(shell, at3([(-5.24, .705, 2.250), (-5.32, 1.085, 2.235), (-5.62, 1.035, 1.775), (-5.56, .690, 1.690)]), at3([(BUTT - .1, .60, 2.250), (BUTT - .1, 1.095, 2.235), (BUTT - .1, 1.015, 1.755), (BUTT - .1, .58, 1.640)]),
                [(at3([(-6.5, .40, 2.27), (-6.5, .86, 2.22), (-6.5, .84, 1.80), (-6.5, .38, 1.76)]), [.14, .14, .14, .14])], [(X(-7.0), .42, Z(2.02), .250), (X(-7.9), .33, Z(2.02), .265)], [.05, .06, .09, .06], [.04, .06, .08, .05], wall=.026, cut=0, outer=(0, .2, .4, .6, .8, .92))
    for s in (1, -1):  # gövde ile alık arasındaki ayırıcı levha
        hull([(X(a), s * y, Z(z)) for a, z in ((-5.12, 2.24), (-5.44, 1.72), (-6.0, 2.24), (-6.0, 1.70)) for y in (.672, .684)], "M_BoyaParca", sym=False)
        hull([(X(a), s * y, Z(z)) for a, z in ((-5.50, 2.18), (-5.72, 1.76), (-6.0, 2.18), (-6.0, 1.76)) for y in (.62, .74)], "M_BoyaParca", sym=False)
    return body, dome_, skin


def wings():
    # Kanat dibinden kokpite uzanan ince çıkıntı
    lerx = Surface([(y, (X(a), y, Z(WZ + .012)), (X(-7.3), y, Z(WZ)), t) for y, a, t in ((.58, -4.30, .016), (.68, -4.46, .015), (.80, -4.78, .015), (.95, -5.28, .017), (1.08, -5.78, .020), (1.20, -6.18, .024), (1.30, -6.44, .030))])
    lerx.build(points=14)
    z = lambda y: Z(WZ - .022 * (y - ROOT))
    st = lambda y, t: (y, (X(lead(y)), y, z(y)), (X(trail(y)), y, z(y)), t)
    wing = Surface([st(ROOT - .005, RATIO), st(1.9, .046), st(2.7, .044), st(3.6, .042), st(4.62, .040), st(4.75, .034)])
    wing.build([move("Slat", 1.46, 4.60, X(lead(1.46) - .42), X(lead(4.60) - .20), "on", "Flap_Ac", 20), move("Flap", 1.32, 3.05, X(-9.17), X(-9.32), clip={"Flap_Ac": 32}), move("Aileron", 3.10, 4.60, X(-9.33), X(-9.50), clip={"Kumanda_Yatis": 40})], points=20, step=.45)
    sz = lambda y: Z(1.955 - .070 * (y - .9))
    stab = Surface([(y, (X(a), y, sz(y)), (X(b), y, sz(y)), t) for y, a, b, t in ((.80, -11.42, -13.02, .044), (1.0, -11.55, -13.05, .044), (1.9, -12.18, -13.22, .040), (2.66, -12.71, -13.36, .036), (2.76, -12.84, -13.38, .024))], ada=1)
    stab.whole("Stab", (X(-12.40), .82, sz(.82)), (0, 1, -.07), {"Kumanda_Yunuslama": 40, "Kumanda_Yatis": 12}, points=18, step=.35)
    lathe([(0, .05), (.055, .045), (.070, 0), (.070, -.08)], (X(-12.40), .83, sz(.83)), "M_Celik", axis=(0, 1, 0), sides=26, mirror=True, bone="Stab_L")
    st = lambda z_, a, b, t: (Z(z_), (X(a), 0, Z(z_)), (X(b), 0, Z(z_)), t)
    fin = Surface([st(2.38, -9.55, -13.00, .034), st(2.62, -9.80, -13.00, .038), st(2.72, -10.28, -13.01, .042), st(2.90, -10.48, -13.02, .046), st(4.40, -11.86, -13.17, .044), st(4.92, -12.34, -13.22, .042), st(5.05, -12.48, -13.23, .036), st(5.10, -12.62, -13.22, .020)], up=SIDE, mirror=False, ada=3)
    fin.build([move("Rudder", Z(2.92), Z(4.72), X(-12.36), X(-12.80), clip="Kumanda_Sapma", deg=50)], points=20, step=.4)
    return wing, stab, fin


def back_end():
    at = (X(-12.98), 0, Z(1.930))
    nozzle(at, .455, .335, .60)
    kabuk.hoop([(.482, .10), (.488, .0), (.476, -.05), (.460, -.05), (.460, .10)], at, "M_NozulDikis", axis=(1, 0, 0), sides=60)


def gear():
    hip, foot = V(X(-8.60), .93, Z(1.50)), V(X(-8.72), 1.34, Z(.300))
    Leg("Main", tuple(hip), tuple(foot), .300, .195, tyres=(.02,), fold=fold_to(hip, foot, (1, -.12, .07)), thick=.076, share=.60, brace=((X(-7.90), .86, Z(1.62)), (X(-8.66), 1.12, Z(.95))), way=-1, travel=.11, style="kol")
    Leg("Nose", (X(-4.02), 0, Z(1.36)), (X(-3.97), 0, Z(.230)), .230, .150, tyres=(0,), fold=((SIDE, 96),), thick=.056, share=.56, brace=((X(-4.66), 0, Z(1.40)), (X(-3.99), 0, Z(.82))), way=1, travel=.09, mirror=False, style="catal", steer=70)
    lamps((X(-3.98), 0, Z(.72)), .10, .046)


def stores(wing):
    for bone, y, long, r in (("StoreIn", 2.15, 2.25, .137), ("StoreOut", 3.25, 2.9, .080)):
        z = float(wing.point(y, X(-8.7), -1).z)
        for s, t in ((1, "_L"), (-1, "_R")):
            bones[bone + t] = ("Root", (X(-8.6), s * y, z - .16))
        pylon(y, X(-7.75 if y < 3 else -8.25), X(-9.35), z + .03, z - .20, w=.048, lean=.40)
        if y < 3:
            bomb((X(-8.50), y, z - .22 - r), long, r, bone + "_L", look="M_Zeytin", fins=.12)
        else:
            missile((X(-8.45), y, z - .22 - r), long, r, bone + "_L", look="M_FuzeGri", front=(.10, .20, .15), back=(.08, .22, .19))
    y, z = 4.80, Z(WZ - .022 * 3.5)  # kanat ucu rayı ve füzesi
    hull([(X(a), y + q, z + p) for a in (-8.35, -10.05) for q in (-.045, .030) for p in (-.040, .040)] + [(X(-8.18), y - .01, z)], "M_BoyaParca", mirror=True, sym=False, bevel=.008)
    for s, t in ((1, "_L"), (-1, "_R")):
        bones["StoreTip" + t] = ("Root", (X(-9.1), s * (y + .05), z))
    missile((X(-9.10), y + .125, z), 3.0, .064, "StoreTip_L", look="M_FuzeGri", nose=.25, seeker=True, front=(.17, .17, .12), back=(.10, .22, .20))


def fittings(skin):
    for a in ((-1.72, -2.02, -2.30, -2.14), (-2.92, -3.22, -3.50, -3.34)):  # burnun altındaki iki kılıç anten
        blade(X, Z, [(a[0], 1.075), (a[1], 1.060), (a[2], .770), (a[3], .765)], t=.011, look="M_BoyaKoyu")
    blade(X, Z, [(-6.95, 2.84), (-7.06, 3.06), (-7.22, 3.06), (-7.28, 2.81)], t=.012)
    blade(X, Z, [(-8.35, 2.72), (-8.42, 2.84), (-8.60, 2.84), (-8.64, 2.70)], t=.020)
    blade(X, Z, [(-9.3, 1.10), (-9.36, .95), (-9.50, .95), (-9.54, 1.12)], t=.011)
    lathe([(0, .55), (.009, .54), (.011, .22), (.018, .20), (.020, -.04)], (X(-.01), 0, Z(1.25)), "M_Celik", axis=(1, 0, 0), sides=16)
    for s in (1, -1):
        pipe([(X(-1.42), s * .42, Z(1.42)), (X(-1.38), s * .485, Z(1.415)), (X(-1.20), s * .490, Z(1.415))], .011, "M_Celik", sides=10)
        patch(skin, "yan", rounded(rect(X(-10.55), X(-10.90), Z(1.55), Z(1.72), .0), .02), "M_BoyaKoyu", s, .004)
        patch(skin, "yan", rect(X(-2.05), X(-2.50), Z(1.66), Z(1.70), .008), "M_FormasyonIsik", s, .004)
        patch(skin, "yan", rect(X(-11.30), X(-11.75), Z(1.72), Z(1.76), .008), "M_FormasyonIsik", s, .004)
        for y in (2.05, 2.75, 3.6, 4.35):  # kanat altı eyleyici kaportaları
            hull([(X(a), s * (y + q), Z(WZ - .022 * (y - ROOT)) + p) for a, p in ((-8.9, -.05), (-9.3, -.115), (-9.72, -.06), (-9.95, -.012), (-9.2, -.01)) for q in (-.026, .026)], "M_BoyaParca", sym=False, bevel=.006)
    lights((X(-8.80), 4.752, Z(WZ - .076)), (X(-13.24), 0, Z(4.86)), (X(-7.75), 0, Z(2.775)), (X(-6.2), 0, Z(1.012)), .020)


CELL = .115


def pixels(P, seed, share, big=4):
    """Dijital desen: kare hücreler; big hücrelik kümelerin ağırlıklı ortalaması share'in üstündeyse hücre boyanır."""
    v = P[..., 2] + .80 * np.abs(P[..., 1])
    i, j = np.floor(P[..., 0] / CELL).astype(int) + 400, np.floor(v / CELL).astype(int) + 60
    rng = np.random.default_rng(seed)
    side_ = P[..., 1] < -.02
    out = np.zeros(P.shape[:-1])
    for k, mask in enumerate((~side_, side_)):
        base, fine = rng.random((900 // big + 3, 400 // big + 3)), rng.random((900, 400))
        i_, j_ = np.clip(i, 0, 880), np.clip(j, 0, 380)
        # kümeler birbirine kaydırılmış iki ızgaradan gelir, kenarları basamaklı olur
        shift = (j_ // 2) % big
        a, b = base[(i_ + shift) // big, j_ // max(big - 1, 1)], fine[i_ // 2, j_] * .5 + fine[i_, j_ // 2] * .5
        value = .62 * a + .38 * b
        out = np.where(mask, value, out)
    return (out > 1 - share).astype(float)


def painter(wing, stab, fin):
    rng = np.random.default_rng(23)
    yellow, red = (.62, .42, .02), (.42, .018, .022)
    def tri(c, x, z, h):
        c.fill([(X(x) - h * .55, Z(z + h * .5)), (X(x) + h * .55, Z(z + h * .5)), (X(x), Z(z - h * .5))], red, .95)
    def extra(c, s):
        way = 1
        c.fill([(X(-4.62), Z(2.03)), (X(-4.62), Z(2.13)), (X(-4.98), Z(2.13)), (X(-4.98), Z(2.03))], yellow, .95)
        c.fill([(X(-4.62), Z(1.99)), (X(-4.62), Z(2.17)), (X(-4.46), Z(2.08))], yellow, .95)
        c.text("KURTARMA", X(-4.80), Z(2.08), .050, INK, .95)
        tri(c, -3.55, 1.98, .11), tri(c, -4.35, 2.06, .11)
        c.text("HÜRJET", X(-6.20), Z(2.462), .080, PALE_, .98, 1.1)
        for x in (-1.55, -2.20, -3.0, -3.85, -4.75, -5.45, -6.6, -7.6, -8.6, -9.6, -10.5, -11.3, -12.1):
            c.groove([(X(x), Z(1.05)), (X(x), Z(2.55 if x < -5.6 else 2.1))], .0040, 1.25)
            c.rivets([(X(x) - .02, Z(1.07)), (X(x) - .02, Z(2.5 if x < -5.6 else 2.08))], .046)
        for a, b, z0, z1 in ((-1.6, -5.4, 1.45, 1.50), (-6.0, -12.2, 1.62, 1.74), (-1.6, -5.3, 1.95, 2.05)):
            c.groove([(X(a), Z(z0)), (X(b), Z(z1))], .0036, 1.1)
        for a, b, w, h in ((-2.6, 1.62, .42, .24), (-3.4, 1.30, .36, .20), (-6.9, 2.02, .40, .20), (-9.4, 1.90, .46, .24), (-10.9, 1.45, .40, .20), (-11.6, 2.12, .30, .18)):
            hatch(c, X(a), Z(b), w, h)
        for w, x, z in (("BASMAYIN", -6.1, 1.84), ("TEHLİKE", -5.75, 2.02), ("YAKIT", -7.35, 1.78), ("TOPRAKLAMA", -9.95, 1.52), ("ACİL DURUM", -5.2, 1.86), ("OKSİJEN", -2.95, 1.86)):
            c.text(w, X(x), Z(z), .028, PALE_, .8)
        panel_grid(c, (X(-12.0), X(-6.2), Z(1.20), Z(2.10)), rng, (.86, .30), (.34, .18), .5)
        panel_grid(c, (X(-5.3), X(-1.7), Z(1.10), Z(1.95)), rng, (.80, .28), (.30, .17), .45)
    def over(c):
        for k in (1, -1):
            panel_grid(c, (X(-12.0), X(-6.2), *sorted((k * .10, k * .70))), rng, (.90, .30), (.36, .18), .5)
        c.groove([(X(-7.6), -.22), (X(-7.6), .22), (X(-8.2), .22), (X(-8.2), -.22), (X(-7.6), -.22)], .0044, 1.4)
    def on_wing(c, k, low):
        roundel_(c, k * 3.75, X(-8.98), .22)
        for y in (1.9, 2.45, 3.05, 3.55, 4.1, 4.5):
            c.rivets([(k * y, X(lead(y) - .42)), (k * y, X(-9.20))], .05, .0036, .3)
        for a in (.26, .46, .64):
            c.groove([(k * 1.4, X(lerp(lead(1.4), -9.93, a))), (k * 4.6, X(lerp(lead(4.6), -9.93, a)))], .0036, 1.0)
        c.text("BASMAYIN", k * 2.6, X(-9.62), .040, PALE_, .8)
    def on_fin(c):
        q = lambda t: [(X(a), Z(b)) for a, b in t]
        c.fill(q([(-11.76, 4.30), (-12.24, 4.80), (-13.22, 4.80), (-13.17, 4.30)]), (.46, .012, .018), .97)
        turkish_flag(c, X(-12.62), Z(4.55), .44)
        c.text("TÜRK HAVACILIK", X(-12.86), Z(4.96), .050, PALE_, .9)
        # kartal başı: gaga, baş ve geriye savrulan tüyler
        c.fill(q([(-11.32, 3.70), (-11.40, 3.86), (-11.62, 4.00), (-11.95, 4.06), (-12.45, 4.02), (-12.05, 3.94), (-12.60, 3.86), (-12.05, 3.82), (-12.50, 3.68), (-11.98, 3.69), (-12.22, 3.52), (-11.80, 3.58), (-11.62, 3.68), (-11.50, 3.66), (-11.44, 3.58), (-11.36, 3.60)]), PALE_, .97)
        c.fill(q([(-11.62, 3.83), (-11.70, 3.87), (-11.80, 3.85), (-11.72, 3.81)]), DEEP, .97)
        c.text("003", X(-12.70), Z(3.10), .16, PALE_, .95)
        for z in (3.4, 3.9, 4.4):
            c.rivets([(X(-10.48 - .92 * (z - 2.90) - .14), Z(z)), (X(-12.36 - .244 * (z - 2.92) + .05), Z(z))], .05, .0036, .28)
    # Desen gövdenin yanında, kokpitten kanadın arkasına ve kuyruğun altına yayılır; burun, karın ve kanatlar düz koyu kalır
    along = lambda P: smooth(X(-1.75), X(-2.55), P[..., 0]) * smooth(X(-12.35), X(-11.9), P[..., 0])
    body_ = lambda P: along(P) * (np.abs(P[..., 1]) < 1.24) * smooth(1.42, 1.62, P[..., 2]) * (P[..., 2] < 2.95) * np.where(P[..., 0] > X(-5.9), P[..., 2] < 2.62, 1)
    tail_ = lambda P: (P[..., 2] > 2.62) * (P[..., 0] < X(-9.6)) * (np.abs(P[..., 1]) < .12) * smooth(3.95, 3.35, P[..., 2])
    where = lambda P: np.maximum(body_(P), tail_(P))
    dense = lambda P, a: np.where(where(P) > .55, a, np.where(where(P) > .15, .45 * a, 0))
    grey_ = lambda P: pixels(P, 5, .44) * (where(P) > .3)
    pale_ = lambda P: pixels(P, 9, .27, 3) * (where(P) > .55)
    rear = lambda P: smooth(X(-12.44), X(-12.46), P[..., 0]) * (np.abs(P[..., 1]) < .66) * (P[..., 2] < 2.52)
    spec = {"color": DEEP, "faded": faded(DEEP, 1.12), "waves": .35, "age": .32, "rough": .50, "camo": [(MID_, faded(MID_, 1.05), grey_), (PALE_, faded(PALE_, 1.02), pale_), (METAL, faded(METAL, 1.1), rear)],
            "plumes": [((X(-12.5), 0, Z(2.3)), (X(-13.0), 0, Z(2.3)), .5, .7, .30)], "wear": [((X(-4.4), s * .60, Z(2.3)), .7, .30) for s in (1, -1)] + [((X(-7.6), s * 1.2, Z(2.3)), .7, .25) for s in (1, -1)]}
    return scheme(X, Z, wing, stab, fin, spec, None, None, (), (1.05, 2.5), (), (), (), extra, over, None, on_wing, on_fin, None, width=.85, belly=(-2.2, -12.2), grid=((-6.2, -12.0, .45, .28), (-2.0, -5.6, .24, .16)))


def hurjet(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((1.0, -.62, .9), (4.95, .62, 2.75), (.02, 0, .285), .97)], room(CANOPY))
    looks_more((.066, .078, .092), (.42, .44, .45))
    relook("M_BeyazBoya", (.70, .70, .69), .42)
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-5.98), 0, Z(2.66)))
    body, dome_, skin = fuselage()
    inside(old[0], body, dome_)
    parts.append(old)
    canopy(dome_, [(FRONT, "Root"), (MID, "Canopy"), (REAR, "Canopy")], SILL, wall=.036, frame="M_BoyaKoyu", back=X(-3.29), rails=moved([(-3.5, 2.21), (-4.3, 2.33), (-5.3, 2.49)]))
    surfaces = wings()
    back_end()
    gear()
    stores(surfaces[0])
    fittings(skin)
    clips = {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip((X(-12.98), 0, Z(1.930)), .455)}
    out = finish(surfaces, None, clips)
    out["paint"] = lambda shape, folder, name: coat_big(folder, name, **painter(*surfaces), wide=8192, tall=8192)
    return out


MODELS = {"HURJET_01": hurjet}
