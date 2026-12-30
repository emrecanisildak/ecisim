# T-6 Texan II'nin dışı. Ölçekli çizim bulunamadı: boy 10,16 m, açıklık 10,2 m, yükseklik 3,25 m ve kanat alanı 16,3 m² üretici föyündendir,
# gövdenin, kanopinin ve kuyruğun hatları aynı föydeki fotoğraflara göre göz kararı çizildi; hata ~10-15 cm olabilir.
# Tablolar pervane konisinin ucunda x = 0, yerde z = 0 olan eksende yazılır; X ve Z modele taşır.
import ucak_genel
from ucak_ek import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Egitim_Ucaklari/Egitim_01/Egitim_01.blend"
X, Z, moved, at3, lift = frame(4.50, 0)
PAINT, LOW = (.62, .635, .63), (.010, .026, .080)
AXIS, PROP_X = 1.520, -.500
WZ = lambda y: 1.020 + .0875 * (y - .40)
lead = lambda y: float(np.interp(y, [.30, .48, .70, 5.0], [-2.95, -3.02, -3.17, -3.500]))
trail = lambda y: float(np.interp(y, [.30, .48, .80, 5.0], [-5.55, -5.38, -5.185, -4.575]))


def rows():
    out = [egg(*r) for r in ((-.615, 1.255, 1.735, .232, 1.500), (-.640, 1.175, 1.752, .252, 1.490), (-.72, 1.075, 1.785, .285, 1.480), (-.95, .995, 1.840, .330, 1.470), (-1.30, .950, 1.892, .366, 1.460), (-1.80, .912, 1.952, .400, 1.450), (-2.30, .890, 2.005, .426, 1.440, 2.1, 2.1),
                             (-2.60, .880, 2.032, .438, 1.435, 2.2, 2.3), (-3.10, .868, 2.036, .450, 1.430, 2.4, 3.4), (-3.70, .860, 2.055, .456, 1.430, 2.5, 5.0), (-4.30, .858, 2.098, .458, 1.430, 2.5, 5.4), (-4.90, .864, 2.155, .456, 1.440, 2.5, 5.4), (-5.40, .880, 2.245, .452, 1.455, 2.4, 5.0),
                             (-5.66, .900, 2.330, .446, 1.470, 2.3, 2.8), (-5.95, .935, 2.352, .436, 1.490, 2.2, 2.4), (-6.45, 1.040, 2.300, .404, 1.540, 2.1, 2.2), (-7.10, 1.190, 2.212, .350, 1.605), (-7.80, 1.350, 2.135, .290, 1.670), (-8.50, 1.500, 2.080, .230, 1.730),
                             (-9.10, 1.625, 2.035, .172, 1.780), (-9.50, 1.705, 2.000, .125, 1.815), (-9.74, 1.765, 1.965, .072, 1.840), (-9.80, 1.805, 1.925, .025, 1.860))]
    return [lift(r) for r in out]


CANOPY = [(-2.52, 1.86, 2.038, .05, 1.95, 2, 2), (-2.68, 1.84, 2.140, .230, 1.95, 2.1, 2.4), (-2.92, 1.83, 2.300, .335, 1.96, 2.2, 2.7), (-3.20, 1.83, 2.455, .395, 1.98, 2.3, 2.9), (-3.55, 1.85, 2.575, .425, 2.00, 2.4, 3), (-3.95, 1.88, 2.645, .437, 2.03, 2.4, 3), (-4.40, 1.92, 2.672, .440, 2.07, 2.4, 3),
          (-4.85, 1.96, 2.650, .436, 2.11, 2.4, 3), (-5.25, 2.00, 2.580, .425, 2.15, 2.4, 3), (-5.55, 2.05, 2.480, .405, 2.19, 2.4, 2.9), (-5.80, 2.12, 2.385, .350, 2.23, 2.2, 2.6), (-5.98, 2.20, 2.335, .20, 2.27, 2, 2.2)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-2.46, 2.005), (-2.75, 1.960), (-3.20, 1.965), (-3.80, 1.995), (-4.50, 2.060), (-5.20, 2.135), (-5.62, 2.215), (-5.86, 2.330), (-5.96, 2.36), (-5.96, 3.2), (-2.40, 3.2)])
FRONT = moved([(-2.64, 2.035), (-2.90, 2.010), (-3.24, 2.025), (-3.20, 2.28), (-3.10, 2.42), (-3.06, 3.2), (-2.56, 3.2)])
MID = moved([(-3.36, 2.035), (-3.80, 2.060), (-4.20, 2.100), (-4.30, 2.58), (-4.30, 3.2), (-3.20, 3.2), (-3.22, 2.44), (-3.31, 2.28)])
REAR = moved([(-4.40, 2.120), (-4.80, 2.165), (-5.24, 2.215), (-5.36, 2.40), (-5.42, 2.54), (-5.42, 3.2), (-4.42, 3.2), (-4.42, 2.60)])
TAIL = moved([(-5.38, 2.245), (-5.58, 2.285), (-5.76, 2.345), (-5.80, 2.42), (-5.80, 3.2), (-5.53, 3.2), (-5.53, 2.52), (-5.47, 2.40)])


def fuselage():
    table = rows()
    body, belly = Loft(table, .055, fill=2, arc=4), Loft(table, .045, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .045
    xs = [X(x) for x in (-2.90, -3.2, -3.6, -4.1, -4.6, -5.0, -5.35)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(1.300), X(-5.56), X(-2.74)), hole, X(-5.40), X(-2.80), floor=Z(1.325), deep=Z(1.44))
    mouth = [(.150 * math.cos(a), Z(1.135) + .058 * math.sin(a)) for a in (2 * math.pi * i / 40 for i in range(40))]
    cut_wells(shell, [prism("on", mouth, X(-1.05), X(-.4))], "M_MotorIc")
    open_wells(shell, belly, (X(-1.52), X(-2.62), .130, Z(1.24), Z(.925), 86), (X(-3.66), X(-4.24), .04, .43, Z(1.22), Z(.880), 80, "ic"), Z(.5))
    # Alt hava girişinin dudağı
    lip = [V(X(-.655 - .035 * (1 - abs(math.sin(a)))), .156 * math.cos(a), Z(1.135) + .064 * math.sin(a)) for a in (2 * math.pi * i / 32 for i in range(33))]
    bead(lip, .014, "M_BoyaParca", sides=8)
    # İki yandaki egzoz boruları
    for s in (1, -1):
        line = kabuk.curve([V(X(-.98), s * .24, Z(1.585)), V(X(-1.01), s * .345, Z(1.590)), V(X(-1.10), s * .415, Z(1.592)), V(X(-1.26), s * .445, Z(1.594))], 6)
        pipe(line, .072, "M_EgzozMetal", sides=24)
        lathe([(0, -.03), (.060, -.03), (.066, .004), (.0725, .004), (.0725, -.03)], line[-1], "M_MotorIc", axis=(V(line[-1]) - V(line[-2])).normalized(), sides=24)
    return body, dome, skin


def wings():
    st = lambda y, t: (y, (X(lead(y)), y, Z(WZ(y))), (X(trail(y)), y, Z(WZ(y))), t)
    wing = Surface([st(.30, .150), st(.48, .158), st(.70, .162), st(1.6, .155), st(3.0, .143), st(4.3, .132), st(4.88, .124), (4.99, (X(-3.54), 4.99, Z(WZ(4.99))), (X(-4.565), 4.99, Z(WZ(4.99))), .095), (5.055, (X(-3.66), 5.055, Z(WZ(5.055))), (X(-4.545), 5.055, Z(WZ(5.055))), .055), (5.095, (X(-3.86), 5.095, Z(WZ(5.095))), (X(-4.50), 5.095, Z(WZ(5.095))), .02)], "kalin")
    at = lambda y, k: X(lead(y) + k * (trail(y) - lead(y)))
    wing.build([move("Flap", .72, 2.74, at(.72, .78), at(2.74, .76), clip={"Flap_Ac": 40}), move("Aileron", 2.78, 4.86, at(2.78, .755), at(4.86, .735), clip={"Kumanda_Yatis": 38})], points=18)
    # Kanadın ön kenarındaki küçük üçgen çıta
    hull([(X(a), y, Z(WZ(1.2) + z)) for a, z in ((-3.18, .012), (-3.225, .030), (-3.225, -.006)) for y in (1.0, 1.45)], "M_BoyaParca", sym=False, mirror=True)
    sz = Z(1.905)
    le, te = (lambda y: lerp(-8.30, -8.745, (y - .1) / 1.8)), (lambda y: lerp(-9.480, -9.345, (y - .1) / 1.8))
    stab = Surface([(y, (X(le(y) - e), y, sz), (X(te(y) + f), y, sz), t) for y, t, e, f in ((.08, .11, 0, 0), (.30, .11, 0, 0), (1.0, .105, 0, 0), (1.78, .10, 0, 0), (1.88, .08, .06, 0), (1.93, .04, .18, .03))], "kalin", ada=1)
    stab.build([move("Elevator", .24, 1.80, X(-9.02), X(-9.055), clip="Kumanda_Yunuslama", deg=50)], points=18)
    st = lambda z, a, b, t=.10: (Z(z), (X(a), 0, Z(z)), (X(b), 0, Z(z)), t)
    fin = Surface([st(1.92, -7.05, -9.80, .055), st(2.16, -7.10, -9.855, .055), st(2.27, -7.72, -9.88, .070), st(2.42, -8.10, -9.915, .092), st(3.08, -8.735, -10.075), st(3.18, -8.85, -10.10, .085), st(3.23, -9.00, -10.12, .060), st(3.25, -9.20, -10.13, .03)], "kalin", up=SIDE, mirror=False, ada=3)
    fin.build([move("Rudder", Z(2.02), Z(3.08), X(-9.26), X(-9.515), clip="Kumanda_Sapma", deg=52)], points=20)
    strake = [(X(a), Z(z)) for a, z in ((-7.35, 1.30), (-8.15, 1.055), (-8.85, 1.215), (-9.05, 1.66), (-7.6, 1.36))]
    hull([(a, y, z) for a, z in strake for y in (-.012, .012)], "M_Boya", sym=False)
    return wing, stab, fin


def nose():
    at = (X(PROP_X), 0, Z(AXIS))
    propeller(at, 1.232, 4, [(.17, .105, 0), (.30, .170, 0), (.50, .200, 0), (.75, .185, 0), (.92, .150, .0), (.985, .095, .015), (1, .05, .03)],
              [(.500, 0), (.488, .030), (.44, .078), (.34, .130), (.20, .176), (.06, .204), (-.04, .213), (-.105, .216)], tip=.09)


def gear():
    Leg("Main", (X(-3.93), 1.37, Z(1.055)), (X(-3.95), 1.270, Z(.255)), .255, .165, axles=((0, 0),), tyres=(-.02,), fold=((AHEAD, -86),), thick=.058, share=.60, brace=((X(-3.93), .82, Z(1.05)), (X(-3.94), 1.335, Z(.74))), way=-1, travel=.11)
    for s, tail in ((1, "_L"), (-1, "_R")):
        hull([(X(a), s * y, Z(z)) for a, z in ((-3.80, 1.00), (-4.08, 1.00), (-3.82, .50), (-4.06, .50)) for y in (1.445 if z > .8 else 1.385, 1.456 if z > .8 else 1.396)], "M_Boya", sym=False, bone="MainLeg" + tail)
        hull([(X(a), s * y, Z(WZ(y) - .078 * (lead(y) - trail(y)) - .003 + q)) for a in (-3.78, -4.10) for y in (.50, 1.42) for q in (0, .004)], "M_MotorIc", sym=False)
    Leg("Nose", (X(-1.62), 0, Z(1.080)), (X(-1.60), 0, Z(.430)), .205, .135, axles=((-.03, -.225),), tyres=(.0,), fold=((SIDE, 88),), thick=.050, share=.60, brace=((X(-2.10), 0, Z(1.12)), (X(-1.61), 0, Z(.80))), way=1, travel=.09, mirror=False, style="catal", steer=100)
    lamps((X(-1.545), 0, Z(.66)), .085, .042)


def fittings(skin):
    for s in (1, -1):
        for k in range(6):
            patch(skin, "yan", rect(X(-1.60 - .055 * k), X(-1.625 - .055 * k), Z(1.60), Z(1.76), .004), "M_BoyaKoyu", s, .004)
        patch(skin, "yan", rounded([(X(-2.18) + q * .09, Z(1.30) + p * .05) for q, p in ((1, -1), (1, 1), (-1, 1), (-1, -1))], .03), "M_BoyaKoyu", s, .004)
    rod((X(-3.42), -3.75, Z(WZ(3.75) - .06)), (X(-3.10), -3.75, Z(WZ(3.75) - .10)), .011, "M_Celik", sides=10)
    pipe([V(X(-3.62), -3.75, Z(WZ(3.75) - .04)), V(X(-3.52), -3.75, Z(WZ(3.75) - .10)), V(X(-3.40), -3.75, Z(WZ(3.75) - .10))], .012, "M_Celik", sides=10)
    blade(X, Z, [(-6.30, 2.31), (-6.42, 2.52), (-6.54, 2.52), (-6.56, 2.29)])
    blade(X, Z, [(-5.95, .94), (-6.03, .76), (-6.16, .76), (-6.20, 1.00)])
    blade(X, Z, [(-6.95, 2.23), (-7.0, 2.30), (-7.14, 2.30), (-7.18, 2.20)], t=.03)
    lights((X(-3.70), 5.085, Z(WZ(5.08))), (X(-10.115), 0, Z(3.13)), (X(-6.75), 0, Z(2.262)), (X(-5.0), 0, Z(.868)), .018)


def painter(wing, stab, fin):
    rng = np.random.default_rng(6)
    split = lambda x: np.interp(x, [X(-9.8), X(-8.0), X(-5.8), X(-3.0), X(-1.2), X(0)], [1.90, 1.72, 1.42, 1.28, 1.36, 1.46])
    def extra(c, s):
        star_bar(c, X(-6.85), Z(1.86), .19, LOW, .9)
        c.text("U.S. AIR FORCE", X(-4.30), Z(1.70), .20, LOW, .92)
        triangle(c, X(-3.30), Z(1.88), .10)
        triangle(c, X(-4.36), Z(1.93), .10)
        for a, b, z0, z1 in ((-.95, -2.5, 1.15, 1.85), (-2.7, -5.4, 1.45, 1.90), (-5.9, -9.0, 1.60, 2.05)):
            panel_grid(c, (X(b), X(a), Z(z0), Z(z1)), rng, (.66, .28), (.30, .17), .60)
        c.groove([(X(-.66), Z(1.50)), (X(-2.45), Z(1.47))], .0044, 1.3)
    def over(c):
        c.fill([(X(-.70), -.17), (X(-.70), .17), (X(-2.50), .21), (X(-2.50), -.21)], (.020, .022, .024), .92)  # göz kamaşmasını önleyen mat siyah
        for k in (1, -1):
            panel_grid(c, (X(-8.0), X(-6.0), *sorted((k * .05, k * .30))), rng, (.80, .24), (.32, .15), .5)
    def on_wing(c, k, low):
        if (k > 0) != low:
            star_bar(c, k * 3.55, X(-3.98), .33, WHITE if low else LOW, .9)
        else:
            c.text("USAF", k * 3.4, X(-3.98), .52, WHITE if low else LOW, .88)
        for y in (1.1, 1.7, 2.3, 2.9, 3.6, 4.3):
            c.rivets([(k * y, X(lead(y) - .16)), (k * y, X(trail(y) + .42))], .045, .0034, .28)
        for a in (.12, .34, .62):
            p, q = .75, 4.85
            c.groove([(k * p, X(lead(p) + a * (trail(p) - lead(p)))), (k * q, X(lead(q) + a * (trail(q) - lead(q))))], .0036, 1.0)
        if not low:  # basma yeri
            c.fill([(k * .52, X(-3.45)), (k * .92, X(-3.45)), (k * .92, X(-4.75)), (k * .52, X(-4.75))], (.035, .037, .040), .9)
    def on_fin(c):
        c.text("XL", X(-9.00), Z(2.74), .30, LOW, .92)
        c.text("AF 05  737", X(-9.02), Z(2.42), .10, LOW, .9)
        for z in (2.4, 2.7, 3.0):
            c.rivets([(X(-8.10 - .962 * (z - 2.42) - .14), Z(z)), (X(-9.26 - .24 * (z - 2.02)), Z(z))], .045, .0034, .28)
    def lower(P):
        y, x, z = np.abs(P[..., 1]), P[..., 0], P[..., 2]
        line = Z(0) + split(x)
        line = np.where((y > .44) & (x < X(-2.9)) & (x > X(-5.6)) & (z < Z(1.5)), Z(0) + WZ(y), line)
        line = np.where((y > .24) & (x < X(-8.2)), Z(1.905), line)
        return smooth(.008, -.008, z - line)
    spec = {"color": PAINT, "faded": faded(PAINT, 1.02), "waves": .25, "age": .34, "rough": .34, "camo": [(LOW, faded(LOW, 1.25), lower)],
            "plumes": [((X(-1.25), s * .42, Z(1.60)), (X(-4.6), s * .46, Z(1.74)), .09, .22, .62) for s in (1, -1)],
            "wear": [((X(-3.9), s * .70, Z(1.12)), .7, .35) for s in (1, -1)]}
    words = [("RESCUE", -2.95, 1.80, .032, RED), ("DANGER", -.86, 1.70, .034, RED), ("PROPELLER", -.86, 1.655, .020, RED), ("OIL", -1.95, 1.72, .026), ("FUEL", -5.70, 1.56, .028), ("AIR 28V", -2.18, 1.40, .022), ("NO STEP", -5.6, 1.62, .024), ("OXYGEN", -7.6, 1.86, .026)]
    return scheme(X, Z, wing, stab, fin, spec, None, None, (-1.42, -2.48, -3.3, -4.2, -5.1, -5.85, -6.5, -7.2, -7.9, -8.6, -9.2), (1.0, 2.10), (), ((-1.15, 1.32, .36, .20), (-6.15, 1.55, .36, .20), (-7.5, 1.62, .28, .16)), words, extra, over, None, on_wing, on_fin, None,
                  width=.42, belly=(-1.2, -9.2), grid=((-1.0, -3.4, .20, .15), (-5.4, -8.8, .14, .12)))


def t6(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((-1.75, -.62, 1.3), (2.12, .62, 3.3), (0, 0, -.165), .98)], room(CANOPY))
    looks_more(PAINT, (.03, .06, .13))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-4.3), -.455, Z(2.06)))
    body, dome, skin = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(FRONT, "Root"), (MID, "Canopy"), (REAR, "Canopy"), (TAIL, "Canopy")], SILL, wall=.034, back=X(-3.30), rails=moved([(-3.5, 2.02), (-4.4, 2.10), (-5.2, 2.18)]))
    surfaces = wings()
    nose()
    gear()
    fittings(skin)
    return finish(surfaces, painter, {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip})


MODELS = {"T6_01": t6}
