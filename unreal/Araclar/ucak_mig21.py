# MiG-21bis'in dışı. Ölçüler Commons'taki MiG-21 üç görünüş çiziminden okundu (boy borusuyla 14,9 m, açıklık 7,15 m); hata ~3 cm.
# İniş takımının yere uzanışı (~7 cm), yuva içleri, yazılar ve numara göz kararıdır.
# Tablolar çizimin ekseninde yazılır (x hız borusunun ucunda 0); X ve Z modele taşır.
import ucak_genel
from ucak_ek import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_10/Savas_10.blend"
X, Z, moved, at3, lift = frame(6.95, .62)
GREEN, SAND, LOW = (.090, .112, .060), (.300, .235, .140), (.300, .395, .455)
ROOT, WZ = .62, .925
lead = lambda y: float(np.interp(y, [.55, 3.50, 3.577], [-5.29, -9.82, -9.96]))
trail = lambda y: -10.405
ratio = lambda y: lerp(.044, .046, y / 3.57)
wing_z = lambda y: lerp(.932, .845, (y - .6) / 2.97)
JET = (-13.42, .395, .335, .42)


def wing_at(x, y):
    """Kanadın alt ve üst yüzünün x, y'deki yüksekliği."""
    t = min(max((lead(y) - x) / (lead(y) - trail(y)), 0), 1)
    h = max(float(half(t, "ince")) * ratio(y) * (lead(y) - trail(y)), .007)
    return wing_z(y) - h, wing_z(y) + h


def rows():
    out = [egg(*r) for r in ((-1.462, .562, 1.382, .412, .972), (-1.60, .545, 1.412, .424, .977), (-1.95, .512, 1.468, .449, .988), (-2.50, .478, 1.528, .486, 1.002), (-3.10, .456, 1.580, .512, 1.012, 2, 2.2), (-3.60, .445, 1.600, .530, 1.020, 2, 2.6),
                             (-4.20, .434, 1.605, .546, 1.028, 2, 2.9), (-4.80, .430, 1.615, .556, 1.036, 2, 2.9), (-5.15, .430, 1.625, .560, 1.040, 2, 2.8))]
    k = [-10.4, -9.6, -9.0, -8.2, -7.0, -6.4, -5.4]
    for x in (-5.45, -5.9, -6.5, -7.1, -7.7, -8.3, -8.9, -9.5, -10.0, -10.38):
        at = lambda *v: float(np.interp(x, k, v))
        lo, hi = wing_at(x, .64)
        b, y, top = at(.442, .432, .372, .430, .388, .430, .430), at(.625, .640, .645, .650, .648, .625, .605), at(1.640, 1.660, 1.675, 1.690, 1.700, 1.690, 1.655)
        out.append(slice_(x, b, (.17, b + .018), (.335, b + .092), (.470, b + .215), (.560, lo - .045), (y, lo, hi), (.578, hi + .075), (.505, 1.375), (.270, top - .095), top))
    out += [egg(*r) for r in ((-10.60, .442, 1.632, .568, 1.030, 2, 2.05), (-11.20, .447, 1.608, .562, 1.026), (-11.8, .468, 1.572, .546, 1.018), (-12.4, .505, 1.532, .512, 1.012), (-12.9, .540, 1.480, .468, 1.004), (-13.30, .573, 1.422, .424, .997))]
    return [lift(r) for r in out]


CANOPY = [(-3.24, 1.44, 1.610, .05, 1.54, 2, 2), (-3.45, 1.42, 1.735, .155, 1.55, 2, 2.4), (-3.70, 1.41, 1.875, .255, 1.56, 2, 3), (-3.98, 1.40, 2.000, .335, 1.57, 2, 3.4), (-4.25, 1.40, 2.055, .372, 1.58, 2, 4), (-4.60, 1.41, 2.075, .388, 1.59, 2, 4), (-4.95, 1.42, 2.082, .386, 1.60, 2, 4),
          (-5.15, 1.43, 2.083, .372, 1.61, 2, 4), (-5.35, 1.46, 2.082, .345, 1.63, 2, 3)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-3.10, 1.590), (-3.65, 1.595), (-4.00, 1.560), (-4.95, 1.585), (-5.10, 1.63), (-5.10, 2.7), (-3.10, 2.7)])
FRONT = moved([(-3.36, 1.665), (-3.50, 1.640), (-3.73, 1.650), (-3.93, 1.900), (-3.99, 2.6), (-3.20, 2.6)])
SIDE_ = moved([(-3.90, 1.690), (-4.02, 1.625), (-4.95, 1.655), (-4.97, 2.6), (-4.09, 2.6), (-4.08, 1.930)])


def fuselage():
    table = rows()
    body, belly = Loft(table, .055, fill=2, arc=4), Loft(table, .045, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .045
    xs = [X(x) for x in (-3.5, -3.7, -4.0, -4.3, -4.6, -4.95)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(1.085), X(-5.02), X(-3.22)), hole, X(-4.98), X(-3.30), floor=Z(1.11), deep=Z(1.22))
    circle = [(.362 * math.cos(a), Z(.972) + .362 * math.sin(a)) for a in (2 * math.pi * i / 64 for i in range(64))]
    cut_wells(shell, [prism("on", circle, X(-2.44), X(-1.2))], "M_MotorIc")
    open_wells(shell, belly, (X(-2.62), X(-4.02), .165, Z(.98), Z(.470), 84), (X(-7.86), X(-8.80), .05, .555, Z(.93), Z(.450), 80, "ic"), Z(-.2))
    # Burundaki alık: ince dudak, kanal, koni ve onu taşıyan dört destek
    c = (X(-1.462), 0, Z(.972))
    lathe([(.366, -.97), (.366, -.10), (.374, -.03), (.390, .012), (.402, .010), (.410, -.02), (.4125, -.06), (.400, -.06), (.392, -.97)], c, "M_MotorDudak", axis=(1, 0, 0), sides=72)
    lathe([(.3655, -.97), (.3655, -.12), (.3675, -.12), (.3675, -.97)], c, "M_HavaKanali", axis=(1, 0, 0), sides=72)
    lathe([(0, 1.02), (.012, .995), (.120, .60), (.262, .02), (.272, -.06), (.262, -.30), (.20, -.62), (.12, -.94), (0, -.94)], (c[0], 0, Z(.930)), "M_Zeytin", axis=(1, 0, 0), sides=56)
    lathe([(0, -.95), (.37, -.95), (.37, -.97), (0, -.97)], c, "M_MotorIc", axis=(1, 0, 0), sides=48)
    for a in (0, 90, 180, 270):
        u, v = math.cos(math.radians(a)), math.sin(math.radians(a))
        hull([(c[0] + x, u * r - v * t, Z(.955) + v * r + u * t) for x, t in ((-.34, 0), (-.46, .012), (-.46, -.012), (-.78, .006), (-.78, -.006)) for r in (.18, .37)], "M_HavaKanali", sym=False)
    # Sırt: kanopinin ardından kuyruğa
    Shell([(X(a), Z(b), Z(t), w, Z(m), u, 5) for a, b, t, w, m, u in ((-5.08, 1.42, 2.086, .366, 1.62, 2), (-5.6, 1.44, 2.086, .350, 1.64, 2), (-6.3, 1.46, 2.070, .315, 1.66, 2), (-7.0, 1.46, 2.022, .262, 1.66, 2), (-7.6, 1.46, 1.955, .190, 1.66, 2.1), (-8.2, 1.46, 1.920, .120, 1.66, 2.4), (-9.2, 1.45, 1.917, .110, 1.66, 2.6), (-9.8, 1.44, 1.922, .110, 1.66, 2.6),
                                                                      (-10.4, 1.43, 1.99, .100, 1.66, 2.6), (-11.2, 1.41, 2.02, .080, 1.64, 2.6), (-12.2, 1.36, 1.90, .072, 1.56, 2.4), (-13.1, 1.30, 1.66, .055, 1.45, 2.2), (-13.32, 1.28, 1.52, .035, 1.40, 2))], 48, .1).solid("M_Boya")
    return body, dome, skin


def wings():
    wing = Surface([(y, (X(lead(y)), y, Z(wing_z(y))), (X(trail(y)), y, Z(wing_z(y))), t or ratio(y)) for y, t in ((ROOT - .05, 0), (1.9, 0), (3.50, 0), (3.555, .030), (3.577, .014))])
    wing.build([move("Flap", .66, 1.86, X(-9.90), X(-9.90), clip="Flap_Ac", deg=30), move("Aileron", 1.98, 3.16, X(-9.80), X(-10.06), clip="Kumanda_Yatis", deg=40)], points=18)
    for y, a, b in ((1.92, -9.48, -10.24), (2.90, -8.98, -9.92)):  # kanat üstü perdeleri
        hull([(X(x), y + t, Z(wing_at(x, y)[1]) + z) for x, z in ((a, -.01), (b, -.01), (a - .10, .058), (b + .05, .052)) for t in (-.007, .007)], "M_BoyaParca", sym=False, mirror=True)
    sz = lambda y: Z(1.085)
    le, te = (lambda y: lerp(-11.48, -13.50, (y - .54) / 1.24)), (lambda y: lerp(-13.50, -14.40, (y - .54) / 1.24))
    stab = Surface([(y, (X(le(y)), y, sz(y)), (X(te(y)), y, sz(y)), t) for y, t in ((.565, .046), (1.2, .044), (1.74, .042), (1.785, .03))], ada=1)
    stab.whole("Stab", (X(-12.90), .56, sz(.56)), (0, 1, 0), {"Kumanda_Yunuslama": 44, "Kumanda_Yatis": 15.4}, points=18, step=.4)
    Shell([(X(a), sz(0) - q, sz(0) + q, q, sz(0), 2, 2, 0, 1.812) for a, q in ((-13.04, .006), (-13.12, .030), (-13.4, .038), (-14.2, .036), (-14.40, .022), (-14.43, .008))], 20, .06).solid("M_BoyaParca", bone="Stab_L", mirror=True)
    for s in (1, -1):
        Shell([(X(a), Z(b), Z(c), w, Z(1.085), 2, 2, 0, s * y) for a, b, c, w, y in ((-11.44, 1.07, 1.10, .015, .545), (-11.8, .98, 1.19, .075, .535), (-12.4, .96, 1.21, .085, .515), (-12.9, .99, 1.18, .065, .475), (-13.2, 1.06, 1.11, .015, .435))], 28, .06).solid("M_Boya")
    st = lambda z, a, b, t=.045: (Z(z), (X(a), 0, Z(z)), (X(b), 0, Z(z)), t)
    fin = Surface([st(1.55, -9.30, -13.24, .040), st(1.72, -9.72, -13.38, .042), st(1.92, -10.18, -13.54), st(3.20, -12.97, -14.59, .042), st(3.30, -13.20, -14.60, .040), st(3.38, -13.55, -14.40, .03)], up=SIDE, mirror=False, ada=3)
    fin.build([move("Rudder", Z(1.745), Z(3.175), X(-12.73), X(-14.02), clip="Kumanda_Sapma", deg=50)], points=20)
    Shell([(X(a), Z(b), Z(c), w, Z((b + c) / 2), 2.4, 2.4) for a, b, c, w in ((-13.30, 3.29, 3.33, .015), (-13.6, 3.27, 3.395, .050), (-14.0, 3.255, 3.405, .062), (-14.45, 3.255, 3.385, .055), (-14.72, 3.285, 3.345, .030), (-14.86, 3.305, 3.322, .008))], 28, .05).solid("M_BoyaKoyu")
    # Karın altındaki sabit yüzgeç
    sheet([(X(a), Z(b)) for a, b in ((-9.93, .47), (-10.02, .30), (-10.16, .17), (-10.32, .095), (-10.65, .045), (-11.0, .055), (-11.6, .17), (-12.38, .315), (-12.42, .53))], -.022, .022, "y", "M_Boya", bevel=.010)
    return wing, stab, fin


def back_end():
    kabuk.hoop([(.415, .12), (.421, .0), (.404, -.05), (.375, -.05), (.375, .12)], (X(-13.34), 0, Z(.996)), "M_NozulDikis", axis=(1, 0, 0), sides=64)
    nozzle((X(JET[0]), 0, Z(.996)), JET[1], JET[2], JET[3])


def gear():
    Leg("Main", (X(-8.24), 1.46, Z(.90)), (X(-8.33), 1.235, Z(-.205)), .400, .19, axles=((0, .100),), tyres=(.0,), fold=((AHEAD, -90),), thick=.072, share=.62, brace=((X(-8.20), .84, Z(.86)), (X(-8.27), 1.38, Z(.44))), way=-1, travel=.10)
    for s, tail in ((1, "_L"), (-1, "_R")):  # bacakla kapanan kanat altı kapağı
        hull([(X(a), s * y, Z(z)) for a, z in ((-8.02, .80), (-8.46, .80), (-7.98, .30), (-8.10, -.02), (-8.48, -.02), (-8.50, .30)) for y in (1.545, 1.557)], "M_Boya", sym=False, bone="MainLeg" + tail)
        box(X(-8.30), X(-8.20), min(s * 1.42, s * 1.55), max(s * 1.42, s * 1.55), Z(.36), Z(.40), "M_InisTakimi", bevel=.006, bone="MainLeg" + tail)
        hull([(X(a), s * y, wing_at(a, y)[0] + Z(0) - .002 + q) for a in (-8.02, -8.46) for y in (.67, 1.52) for q in (0, .004)], "M_MotorIc", sym=False)
    Leg("Nose", (X(-3.86), 0, Z(.86)), (X(-3.83), 0, Z(-.355)), .25, .17, axles=((0, -.02),), tyres=(.0,), fold=((SIDE, -93),), thick=.056, share=.62, brace=((X(-3.05), 0, Z(.92)), (X(-3.83), 0, Z(.30))), way=-1, travel=.085, mirror=False, style="catal", steer=120)


def stores():
    for y, x0, x1, name in ((1.97, -7.70, -9.55, "StoreIn"), (2.72, -8.75, -10.0, "StoreOut")):
        low = Z(wing_at((x0 + x1) / 2, y)[0])
        pylon(y, X(x0), X(x1), low + .03, low - .20, .034, .32)
        for s, side_ in ((1, "_L"), (-1, "_R")):
            bones[name + side_] = ("Root", (X((x0 + x1) / 2), s * y, low - .21))
        if name == "StoreIn":
            missile((X(-8.40), y, low - .31), 2.83, .0635, "StoreIn_L", "M_FuzeGri", seeker=True, front=(1.10, .15, .13), back=(-1.20, .36, .20))
        else:
            missile((X(-9.25), y, low - .30), 2.09, .060, "StoreOut_L", "M_FuzeGri", seeker=True, front=(.70, .13, .14), back=(-.86, .26, .16))
    hull([(X(a), y, Z(z)) for a, z in ((-6.72, .46), (-8.22, .46), (-6.71, .215), (-8.22, .250)) for y in (-.045, .045)], "M_BoyaParca", sym=False, bevel=.008)


def fittings(skin):
    # Burun üstündeki hız borusu
    lathe([(.012, 0), (.013, .30), (.020, .31), (.026, 1.70), (.045, 1.76), (.050, 2.05), (.030, 2.20), (0, 2.20)], (X(0), 0, Z(1.392)), "M_Celik", axis=(-1, 0, .062), sides=20)
    hull([(X(a), y, Z(z)) for a, z in ((-1.60, 1.40), (-2.10, 1.46), (-1.68, 1.49), (-2.10, 1.52)) for y in (-.020, .020)], "M_BoyaParca", sym=False)
    for x in (-.95, -1.12):
        for a in (45, 135, 225, 315):
            rod((X(x), 0, Z(1.392 - .062 * x)), (X(x - .05), .10 * math.cos(math.radians(a)), Z(1.392 - .062 * x) + .10 * math.sin(math.radians(a))), .0035, "M_Celik", sides=6)
    Shell([(X(a), Z(1.45), Z(t), w, Z(1.50), 2.4, 4) for a, t, w in ((-2.12, 1.50, .03), (-2.30, 1.555, .10), (-2.52, 1.578, .125), (-2.545, 1.54, .10))], 24, .05).solid("M_BoyaKoyu")
    for s in (1, -1):
        rod((X(-3.10), s * .43, Z(1.38)), (X(-3.02), s * .52, Z(1.42)), .012, "M_Celik", end=.007, sides=10)
        patch(skin, "yan", rect(X(-2.62), X(-2.44), Z(.80), Z(1.10), .025), "M_BoyaKoyu", s, .010)        # fazla havayı bırakan kapak
        patch(skin, "yan", rect(X(-4.76), X(-4.58), Z(.72), Z(.93), .02), "M_BoyaKoyu", s, .008)
        for k in range(7):
            patch(skin, "yan", [(X(-5.32 - .040 * k), Z(1.46)), (X(-5.345 - .040 * k), Z(1.46)), (X(-5.385 - .040 * k), Z(1.545)), (X(-5.360 - .040 * k), Z(1.545))], "M_BoyaKoyu", s, .003)
        Shell([(X(a), Z(z - q), Z(z + q), .6 * q, Z(z), 2, 2, 0, s * y) for a, q, z, y in ((-6.95, .02, 1.27, .545), (-7.15, .17, 1.27, .545), (-7.5, .23, 1.27, .535), (-7.9, .16, 1.26, .540), (-8.12, .02, 1.25, .545))], 32, .06).solid("M_Boya")      # tekerleğin gövdedeki şişkinliği
        Shell([(X(a), Z(1.36 - q), Z(1.36 + q), q, Z(1.36), 2, 2, 0, s * y) for a, q, y in ((-10.50, .052, .545), (-10.56, .060, .540), (-10.9, .052, .515), (-11.24, .010, .50))], 24, .05).solid("M_BoyaParca")   # soğutma girişi
        lathe([(0, .02), (.036, .018), (.036, .024), (.050, .024), (.050, -.05)], (X(-10.50), s * .575, Z(1.36)), "M_BoyaKoyu", axis=(1, 0, 0), sides=20)
    # Karındaki çift namlulu top
    Shell([(X(a), Z(b), Z(.50), w, Z(.44), 2, 3) for a, b, w in ((-8.45, .43, .05), (-8.62, .37, .14), (-9.0, .335, .17), (-9.4, .355, .15), (-9.85, .43, .06))], 32, .06).solid("M_BoyaParca")
    for y in (-.035, .035):
        lathe([(.012, -.75), (.012, .02), (.021, .02), (.021, -.75)], (X(-7.95), y, Z(.395)), "M_Celik", axis=(1, 0, 0), sides=14)
    blade(X, Z, [(-7.58, 1.93), (-7.98, 2.41), (-8.02, 2.41), (-7.68, 1.93)], t=.007)
    blade(X, Z, [(-5.60, 2.07), (-5.66, 2.12), (-5.80, 2.12), (-5.86, 2.07)], t=.05, look="M_BoyaKoyu")
    for x in (-2.05, -2.12, -2.19):
        blade(X, Z, [(x, .52), (x, .41), (x - .015, .41), (x - .015, .52)], t=.010)
    for x in (-14.20, -14.28, -14.35):
        rod((X(x), 0, Z(3.37)), (X(x), 0, Z(3.50)), .005, "M_Celik", sides=6)
    lights((X(-9.95), 3.572, Z(.846)), (X(-14.60), 0, Z(3.235)), (X(-6.9), 0, Z(2.02)), (X(-5.6), 0, Z(.44)), .018)


def painter(wing, stab, fin):
    drawn_side = lambda l: limits(l)[1] < X(-1.6) and limits(l)[3] < Z(1.62) and limits(l)[0] > X(-13.3) and not (limits(l)[2] > Z(.82) and limits(l)[3] < Z(1.05) and limits(l)[0] < X(-5.4))
    drawn_top = lambda l: max(abs(limits(l)[2]), abs(limits(l)[3])) < .60 and limits(l)[1] < X(-1.6) and limits(l)[0] > X(-13.3) and not (limits(l)[1] > X(-5.2) and limits(l)[0] < X(-3.2))
    lines = drawn_lines("ucak_mig21")["ust"]
    def red_star(c, x, z, r):
        star(c, x, z, 1.18 * r, YELLOW, .90)
        star(c, x, z, 1.10 * r, RED, .95)
    def extra(c, s):
        number(c, "57", X(-4.72), Z(1.13), .40)
        triangle(c, X(-4.45), Z(1.46), .11)
    def number(c, text, x, z, h):
        c.text(text, x, z, 1.12 * h, (.60, .60, .58), .9)
        c.text(text, x, z, h, (.33, .040, .025), .95)
    def on_wing(c, k, low):
        panel_lines(c, lines, lambda l: limits(l)[2] > .66 and limits(l)[1] < X(-5.3) and limits(l)[0] > X(-10.5) and limits(l)[3] < 3.6, 1.0, .0038, .048, (lambda x, y, k=k: (k * y, x)))
        red_star(c, k * 2.42, X(-9.05), .33)
    def on_stab(c, k):
        panel_lines(c, lines, lambda l: limits(l)[2] > .60 and limits(l)[1] < X(-11.5) and limits(l)[3] < 1.8, 1.0, .0038, .048, (lambda x, y, k=k: (k * y, x)))
    def on_fin(c):
        panel_lines(c, drawn_lines("ucak_mig21")["yan"], lambda l: limits(l)[2] > Z(1.76) and limits(l)[1] < X(-10.1) and limits(l)[3] < Z(3.3), 1.0, .0038, .048)
        red_star(c, X(-12.62), Z(2.28), .30)
    edge = lambda P: P[..., 2] - np.where(np.abs(P[..., 1]) > .60, np.where(P[..., 0] < X(-11.4), Z(1.085), np.interp(np.abs(P[..., 1]), [.6, 3.57], [Z(.932), Z(.845)])), Z(.80) + .10 * noise3(P * (.5, .5, .5), 1.1, 4))
    under = lambda P: smooth(.015, -.015, edge(P))
    patches = lambda P: smooth(-.02, .02, .9 * noise3(P * (.55, .75, .35), 1.0, 31) + .12 * noise3(P, .4, 32) + .02)
    tip = lambda P: smooth(Z(3.21), Z(3.225), P[..., 2])
    spec = {"color": GREEN, "faded": faded(GREEN, 1.25), "waves": .55, "age": .72, "rough": .56, "camo": [(SAND, faded(SAND, 1.06), patches), (LOW, faded(LOW, 1.04), under), ((.055, .085, .050), (.075, .105, .068), tip)],
            "plumes": [((X(-7.9), 0, Z(.42)), (X(-9.8), 0, Z(.44)), .10, .28, .75), ((X(-12.6), 0, Z(1.2)), (X(-13.3), 0, Z(1.2)), .45, .55, .55)],
            "wear": [((X(-4.4), s * .5, Z(1.5)), .5, .55) for s in (1, -1)] + [((X(-7.5), s * .8, Z(1.0)), 1.0, .5) for s in (1, -1)]}
    words = [("OPASNO", -2.1, 1.20, .034, RED), ("AZOT", -6.1, .72, .026), ("KISLOROD", -5.9, 1.22, .026), ("TOPLIVO", -8.9, 1.20, .028), ("NE VSTAVAT", -10.9, 1.05, .026), ("220 V", -6.0, .62, .026)]
    return scheme(X, Z, wing, stab, fin, spec, "ucak_mig21", (drawn_side, drawn_top), (-2.5, -3.6, -4.5, -5.6, -6.88, -8.0, -9.95, -11.68, -12.56, -12.98), (.44, 1.60), ((-1.6, .98, -4.5, 1.0),), (), words, extra, None, None, on_wing, on_fin, on_stab, width=.50, belly=(-1.7, -13.0), grid=((-10.0, -12.8, .26, .16),))


def mig21(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((2.3, -.62, 1.6), (4.4, .62, 3.2), (-.53, 0, -.09), .83)], room(CANOPY))
    looks_more((.105, .120, .075), (.55, .57, .57))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-4.5), -.36, Z(1.60)))
    body, dome, skin = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(FRONT, "Root"), (SIDE_, "Canopy")], SILL, wall=.032, back=X(-3.99), rails=moved([(-4.1, 1.60), (-4.5, 1.60), (-4.95, 1.62)]))
    surfaces = wings()
    back_end()
    gear()
    stores()
    fittings(skin)
    return finish(surfaces, painter, {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip((X(JET[0]), 0, Z(.996)), JET[1])})


MODELS = {"MIG21_01": mig21}
