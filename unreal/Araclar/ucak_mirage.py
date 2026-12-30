# İki koltuklu Mirage 2000B'nin dışı. Ölçüler Commons'taki 2000C üç görünüş çiziminden okundu (boy 14,36 m, açıklık 9,13 m); hata ~4 cm.
# İkinci koltuğun camı ve arkasındaki sırt çizimde yok, fotoğraflardaki düzene göre göz kararıdır. Yuva içleri, yazılar ve numara da öyledir.
# Tablolar çizimin ekseninde yazılır (x burun ucunda 0); X ve Z modele taşır.
import ucak_genel
from ucak_ek import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_07/Savas_07.blend"
X, Z, moved, at3, lift = frame(7.15, 1.12)
PALE, DARK, LOW, RADOME = (.190, .250, .305), (.088, .124, .168), (.330, .372, .402), (.050, .062, .078)
BUTT = -5.90
lead = lambda y: float(np.interp(y, [.70, 1.22, 4.27, 4.43, 4.54, 4.59], [-5.06, -5.90, -10.80, -11.12, -11.45, -11.80]))
trail = lambda y: lerp(-12.23, -11.97, (y - .90) / 3.69)
ratio = lambda y: lerp(.052, .036, (y - .70) / 3.89)
nose_z, tail_z = (lambda y: lerp(.420, .262, (y - .90) / 3.69)), (lambda y: .250)
JET = (-13.80, .520, .450, .60)


def wing_at(x, y):
    """Kanadın alt ve üst yüzünün x, y'deki yüksekliği."""
    t = min(max((lead(y) - x) / (lead(y) - trail(y)), 0), 1)
    h = max(float(half(t, "ince")) * ratio(y) * (lead(y) - trail(y)), .007)
    z = lerp(nose_z(y), tail_z(y), t)
    return z - h, z + h


def nose_rows():
    out = [egg(*r) for r in ((-.01, .405, .435, .013, .420), (-.15, .358, .502, .068, .430), (-.5, .295, .620, .165, .458), (-1.0, .222, .755, .283, .490), (-1.5, .170, .868, .368, .516), (-1.95, .138, .955, .420, .542), (-2.3, .130, 1.035, .438, .562, 2.0, 2.1),
                             (-2.65, .128, 1.120, .447, .590, 2.0, 2.4), (-3.2, .130, 1.150, .453, .610, 2.1, 2.9), (-3.9, .134, 1.160, .456, .630, 2.2, 3.4), (-4.45, .136, 1.185, .458, .640, 2.3, 3.4))]
    return out + [egg(-4.80, .135, 1.200, .462, .650, 2.5, 3.4), egg(-5.35, .130, 1.235, .465, .660, 2.6, 3.4), egg(BUTT + .012, .122, 1.300, .468, .680, 2.8, 3.4)]


def rows():
    out = nose_rows()
    out += [slice_(BUTT, .116, (.40, .126), (.70, .205), (.90, .355), (.985, .540), (1.000, .690, .730), (.965, .970), (.805, 1.215), (.52, 1.335), 1.370),
            slice_(-6.25, .108, (.40, .116), (.70, .180), (.93, .290), (1.040, .370), (1.075, *wing_at(-6.25, 1.075)), (.975, .900), (.815, 1.225), (.52, 1.365), 1.400)]
    k = [-12.0, -11.0, -10.0, -9.0, -8.3, -7.6, -7.0, -6.25]
    for x in (-6.7, -7.2, -7.8, -8.5, -9.2, -9.9, -10.6, -11.2, -11.7, -12.0):
        at = lambda *v: float(np.interp(x, k, v))
        b, y, w, top = at(.200, .168, .122, .092, .090, .092, .096, .108), at(.892, .905, 1.00, 1.12, 1.18, 1.22, 1.215, 1.075), at(.700, .745, .745, .780, .820, .880, .965, 1.0), at(1.570, 1.540, 1.512, 1.495, 1.485, 1.470, 1.435, 1.400)
        lo, hi = wing_at(x, y)
        out.append(slice_(x, b, (.34, b + .004), (.60, b + .030), (.62 * w + .30 * y, lerp(b + .05, lo, .55)), (y - .045, lo - .012), (y, lo, hi), (lerp(w, y, .28), hi + .10), (.985 * w, .97), (.66 * w, top - .150), top))
    out += [slice_(-12.36, .222, (.34, .226), (.58, .240), (.76, .250), (.865, .262), (.890, .275, .312), (.72, .420), (.665, .95), (.44, 1.430), 1.572), slice_(-12.60, .245, (.33, .252), (.55, .272), (.72, .290), (.835, .302), (.862, .312, .342), (.69, .440), (.645, .95), (.43, 1.425), 1.570),
            slice_(-12.82, .272, (.32, .290), (.50, .340), (.62, .420), (.665, .560), (.672, .720, .760), (.655, .920), (.600, 1.180), (.37, 1.450), 1.565)]
    out += [round_slice(-13.05, .625, .932, 1.0), round_slice(-13.40, .588, .955), round_slice(-13.72, .555, .970)]
    return [lift(r) for r in out]


CANOPY = [(-2.62, 1.04, 1.150, .05, 1.10, 2, 2), (-2.90, 1.03, 1.300, .215, 1.11, 2, 2.4), (-3.20, 1.02, 1.468, .305, 1.12, 2, 3), (-3.55, 1.02, 1.645, .362, 1.14, 2, 3.4), (-3.90, 1.03, 1.728, .385, 1.16, 2, 4), (-4.30, 1.04, 1.752, .392, 1.18, 2, 4), (-4.85, 1.07, 1.758, .392, 1.21, 2, 4),
          (-5.40, 1.11, 1.752, .384, 1.26, 2, 4), (-5.90, 1.17, 1.728, .365, 1.32, 2, 4), (-6.22, 1.23, 1.700, .345, 1.36, 2, 4), (-6.42, 1.29, 1.680, .31, 1.41, 2, 3)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-2.50, 1.140), (-3.60, 1.125), (-4.90, 1.200), (-6.14, 1.365), (-6.22, 1.70), (-6.22, 2.6), (-2.50, 2.6)])
FRONT = moved([(-2.76, 1.190), (-2.90, 1.172), (-3.72, 1.160), (-3.53, 1.55), (-3.45, 2.4), (-2.60, 2.4)])
SIDE1 = moved([(-3.86, 1.185), (-4.80, 1.235), (-4.76, 2.4), (-3.56, 2.4), (-3.64, 1.62)])
SIDE2 = moved([(-4.99, 1.255), (-6.02, 1.390), (-6.02, 2.4), (-4.91, 2.4)])


def fuselage():
    table = rows()
    cabin = [lift(r) for r in nose_rows() + [egg(-6.3, .12, 1.36, .468, .70, 2.8, 3.4), egg(-6.7, .12, 1.38, .468, .70, 2.8, 3.4)]]
    body, belly = Loft(table, .055, fill=2, arc=4), Loft(table, .045, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    xs = [X(x) for x in (-2.95, -3.2, -3.6, -4.0, -4.5, -5.0, -5.5, -6.05)]
    side = lambda x: dome.at(x)[2] - .045
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(cabin, Z(.715), X(-6.16), X(-2.92)), hole, X(-6.10), X(-2.95), floor=Z(.74), deep=Z(.84))
    open_wells(shell, belly, (X(-3.66), X(-5.30), .235, Z(.60), Z(.150), 86), (X(-8.52), X(-9.42), .42, 1.02, Z(.56), Z(.115), 82, "ic"), Z(-.3))
    cowl = side_intake(shell, at3([(-4.76, .512, 1.090), (-4.80, .985, 1.075), (-4.84, .985, .290), (-4.80, .512, .270)]), at3([(BUTT - .1, .40, 1.290), (BUTT - .1, .935, 1.200), (BUTT - .1, .930, .255), (BUTT - .1, .40, .135)]),
                       [(at3([(-6.12, .40, 1.02), (-6.12, .865, 1.00), (-6.12, .865, .40), (-6.12, .42, .38)]), [.10, .30, .30, .10]), (at3([(-6.9, .16, 1.06), (-6.9, .72, 1.02), (-6.9, .70, .50), (-6.9, .18, .50)]), [.24, .24, .24, .24])],
                       [(X(-7.4), .41, Z(.79), .29), (X(-7.95), .39, Z(.81), .29)], [.05, .385, .385, .05], [.03, .34, .34, .03], wall=.028, cut=0, outer=(0, .2, .4, .6, .8, .92))
    for s in (1, -1):  # alığın ayırma levhası, ortasındaki yarım koni ve omuzdaki kanatçık
        hull([(X(a), s * y, Z(z)) for a, z in ((-4.62, .70), (-4.74, 1.10), (-4.78, .26), (-5.8, 1.16), (-5.8, .24)) for y in (.488, .506)], "M_BoyaParca", sym=False)
        hull([(X(a), s * y, Z(z)) for a in (-4.95, -5.8) for y in (.44, .50) for z in (.50, .85)], "M_BoyaParca", sym=False)
        lathe([(0, .46), (.02, .43), (.205, 0), (.225, -.18), (.20, -.55), (.08, -1.0), (0, -1.0)], (X(-4.86), s * .500, Z(.690)), "M_BoyaParca", axis=(1, 0, 0), sides=40)
        hull([(X(a), s * y, Z(z)) for a, y, z in ((-5.10, .95, .935), (-5.95, .95, .955), (-5.34, 1.095, .980), (-5.50, 1.140, .985), (-5.94, 1.150, .985)) for z in (z - .008, z + .008)], "M_Boya", sym=False)
    Shell([(X(a), Z(1.28), Z(t), w, Z(1.42), 3, 5) for a, t, w in ((-6.20, 1.692, .335), (-6.8, 1.655, .30), (-7.5, 1.600, .255), (-8.2, 1.548, .19), (-8.9, 1.518, .125), (-9.4, 1.502, .06))], 44, .1).solid("M_Boya")
    return body, dome, skin, skin_of(cowl, True)


def wings():
    wing = Surface([(y, (X(lead(y)), y, Z(nose_z(y))), (X(trail(y)), y, Z(tail_z(y))), t or ratio(y)) for y, t in ((.72, 0), (1.22, 0), (2.4, 0), (4.27, 0), (4.43, 0), (4.54, .030), (4.59, .016))])
    wing.build([move("Slat", 1.26, 4.12, X(-6.70), X(-10.92), "on", "Slat_Ac", 22), move("Elevon1", .93, 2.31, X(-11.38), X(-11.385), clip={"Kumanda_Yunuslama": 28, "Kumanda_Yatis": 24}), move("Elevon2", 2.34, 4.28, X(-11.385), X(-11.40), clip={"Kumanda_Yunuslama": 28, "Kumanda_Yatis": 24})], points=18)
    st = lambda z, a, b, t=.046: (Z(z), (X(a), 0, Z(z)), (X(b), 0, Z(z)), t)
    fin = Surface([st(1.42, -8.95, -13.42, .040), st(1.55, -9.55, -13.47, .042), st(1.70, -10.05, -13.51), st(1.95, -10.60, -13.585), st(3.22, -12.30, -13.90), st(3.38, -12.51, -13.94), st(3.84, -13.13, -14.05), st(3.93, -13.30, -14.02, .036), st(3.97, -13.48, -13.95, .02)], up=SIDE, mirror=False, ada=3)
    fin.build([move("Rudder", Z(1.84), Z(3.20), X(-13.00), X(-13.47), clip="Kumanda_Sapma", deg=50)], points=20)
    pod = lambda rows_, z: Shell([(X(a), Z(z - q), Z(z + q), w, Z(z), 3, 3) for a, q, w in rows_], 36, .05).solid("M_Boya")
    pod(((-11.30, .015, .015), (-11.60, .065, .060), (-12.2, .090, .095), (-13.8, .098, .100), (-14.05, .080, .080), (-14.16, .035, .035)), 1.70)
    pod(((-12.25, .045, .040), (-12.32, .072, .062), (-12.8, .085, .072), (-13.9, .095, .072), (-14.05, .088, .064), (-14.08, .06, .05)), 3.33)
    hull([(X(a), s * y, Z(3.33) + z) for a, y in ((-12.80, .06), (-13.62, .06), (-13.12, .19), (-13.60, .19)) for s in (1, -1) for z in (-.006, .006)], "M_BoyaParca", sym=False)
    return wing, None, fin


def back_end():
    kabuk.hoop([(.550, .10), (.557, .0), (.535, -.06), (.50, -.06), (.50, .10)], (X(-13.74), 0, Z(.970)), "M_NozulDikis", axis=(1, 0, 0), sides=64)
    nozzle((X(JET[0]), 0, Z(.972)), JET[1], JET[2], JET[3])


def gear():
    Leg("Main", (X(-8.86), 1.86, Z(.31)), (X(-8.97), 1.60, Z(-.72)), .382, .225, axles=((0, .13),), tyres=(.0,), fold=((AHEAD, -88),), thick=.082, share=.62, brace=((X(-8.86), 1.16, Z(.26)), (X(-8.90), 1.74, Z(-.10))), way=-1, travel=.11)
    for s, tail in ((1, "_L"), (-1, "_R")):  # bacakla birlikte kapanan kanat altı kapağı
        hull([(X(a), s * y, Z(z)) for a, z in ((-8.60, .26), (-9.06, .26), (-8.46, -.55), (-8.74, -.80), (-9.00, -.52)) for y in (1.945 - .02 * (z < 0), 1.957 - .02 * (z < 0))], "M_Boya", sym=False, bone="MainLeg" + tail)
        box(X(-8.92), X(-8.82), min(s * 1.84, s * 1.95), max(s * 1.84, s * 1.95), Z(-.12), Z(-.08), "M_InisTakimi", bevel=.006, bone="MainLeg" + tail)
        hull([(X(a), s * y, wing_at(a, y)[0] + Z(0) - .002 + q) for a in (-8.62, -9.06) for y in (1.04, 1.90) for q in (0, .004)], "M_MotorIc", sym=False)
    Leg("Nose", (X(-3.86), 0, Z(.47)), (X(-3.92), 0, Z(-.92)), .185, .125, axles=((0, -.03),), tyres=(-.145, .145), fold=((SIDE, 95),), thick=.060, share=.62, brace=((X(-4.72), 0, Z(.55)), (X(-3.92), 0, Z(-.12))), way=1, travel=.09, mirror=False, steer=120)
    lamps((X(-3.90), 0, Z(-.14)), .13, .052)


def stores():
    low = lambda x, y: Z(wing_at(x, y)[0])
    pylon(2.05, X(-7.85), X(-9.9), low(-8.9, 2.05) + .03, low(-8.9, 2.05) - .20, .045, .40)
    pylon(3.28, X(-9.75), X(-11.2), low(-10.5, 3.28) + .03, low(-10.5, 3.28) - .16, .040, .25)
    for s, side_ in ((1, "_L"), (-1, "_R")):
        bones["StoreTank" + side_] = ("Root", (X(-8.9), s * 2.05, low(-8.9, 2.05) - .22))
        bones["StoreOut" + side_] = ("Root", (X(-10.5), s * 3.28, low(-10.5, 3.28) - .18))
    tank((X(-8.75), 2.05, low(-8.9, 2.05) - .52), 5.4, .330, "StoreTank_L")
    missile((X(-10.35), 3.28, low(-10.5, 3.28) - .27), 2.75, .0785, "StoreOut_L", "M_FuzeGri", seeker=True, front=(.98, .24, .16), back=(-1.12, .34, .20))
    pylon(0.0, X(-7.6), X(-9.5), Z(.11), Z(-.02), .055, .30)


def fittings(skin, cowl):
    lathe([(.010, .42), (.013, .40), (.016, .10), (.028, -.03), (0, -.03)], (X(-.02), 0, Z(.420)), "M_Celik", axis=(1, 0, 0), sides=18)
    # Sabit yakıt alma borusu
    pipe([(X(-3.05), -.345, Z(1.10)), (X(-2.84), -.345, Z(1.28)), (X(-2.50), -.338, Z(1.38)), (X(-1.72), -.315, Z(1.44))], .040, "M_BoyaParca", sides=18)
    lathe([(0, .17), (.022, .15), (.030, .05), (.048, .03), (.048, -.03), (.040, -.05), (0, -.05)], (X(-1.70), -.315, Z(1.442)), "M_Celik", axis=(1, 0, .05), sides=18)
    for s in (1, -1):
        rod((X(-2.12), s * .425, Z(.62)), (X(-2.05), s * .54, Z(.63)), .014, "M_Celik", end=.009, sides=10)
        patch(skin, "yan", rect(X(-2.62), X(-2.42), Z(.40), Z(.52), .02), "M_BoyaKoyu", s, .004)
        patch(skin, "yan", rect(X(-3.95), X(-3.40), Z(.92), Z(.975), .008), "M_FormasyonIsik", s, .004)
        patch(skin, "yan", rect(X(-12.80), X(-12.40), Z(1.12), Z(1.175), .008), "M_FormasyonIsik", s, .004)
        patch(cowl, "yan", rect(X(-5.52), X(-5.28), Z(.55), Z(.68), .015), "M_BoyaKoyu", s, .004)
        Shell([(X(a), Z(1.20 - q), Z(1.20 + q), q, Z(1.20), 2, 2, 0, s * y) for a, q, y in ((-9.8, .006, .66), (-10.0, .045, .655), (-10.25, .055, .63), (-10.9, .012, .60))], 20, .05).solid("M_BoyaParca")
        lathe([(.020, -.20), (.020, .02), (.032, .02), (.032, -.20)], (X(-4.80), s * .30, Z(.165)), "M_MotorIc", axis=(1, 0, 0), sides=16)
    blade(X, Z, [(-7.10, 1.62), (-7.34, 1.96), (-7.50, 1.96), (-7.44, 1.59)])
    blade(X, Z, [(-9.05, 1.49), (-9.13, 1.62), (-9.20, 1.62), (-9.22, 1.49)], look="M_BoyaParca")
    blade(X, Z, [(-2.75, .14), (-2.86, .00), (-2.98, .00), (-2.95, .14)])
    blade(X, Z, [(-6.00, .12), (-6.14, -.05), (-6.26, -.05), (-6.24, .12)])
    Shell([(X(a), Z(b), Z(.22), w, Z(.16), 2, 2) for a, b, w in ((-10.90, .13, .02), (-11.15, .055, .075), (-11.5, .02, .09), (-11.80, .055, .085), (-11.86, .10, .06))], 24, .05).solid("M_BoyaParca")
    lights((X(-11.62), 4.575, Z(.258)), (X(-14.09), 0, Z(3.33)), (X(-8.35), 0, Z(1.545)), (X(-7.0), 0, Z(.10)), .020)


def painter(wing, stab, fin):
    drawn_side = lambda l: limits(l)[1] < X(-1.9) and limits(l)[3] < Z(1.50) and not (X(-6.3) < limits(l)[1] < X(-2.4) and limits(l)[3] > Z(1.05)) and limits(l)[0] > X(-13.75)
    drawn_top = lambda l: max(abs(limits(l)[2]), abs(limits(l)[3])) < 1.02 and limits(l)[1] < X(-6.4) and limits(l)[0] > X(-13.75)
    cockade = lambda c, x, z, r: rings(c, x, z, [(1.06 * r, YELLOW), (r, RED), (.68 * r, WHITE), (.34 * r, BLUE)], .90)
    def extra(c, s):
        cockade(c, X(-5.42), Z(.40), .115)
        triangle(c, X(-3.80), Z(1.02), .13)
        triangle(c, X(-5.05), Z(1.02), .13)
        c.text("115-KR", X(-4.05), Z(.60), .22, INK, .85)
        c.groove([(X(-9.6), Z(1.38)), (X(-9.6), Z(.60)), (X(-8.7), Z(.60)), (X(-8.7), Z(1.36)), (X(-9.6), Z(1.38))], .0042, 1.2)
    def on_wing(c, k, low):
        cockade(c, k * 3.05, X(-10.30), .30)
        c.groove([(k * 1.28, X(-8.02)), (k * 1.84, X(-8.05)), (k * 1.84, X(-8.46)), (k * 1.28, X(-8.30)), (k * 1.28, X(-8.02))], .0045, 1.3)  # hava freni
        for y in (1.75, 2.35, 3.0, 3.6):
            c.rivets([(k * y, X(lead(y) - .55)), (k * y, X(-11.3))], .045, .0034, .30)
        for x0, x1 in ((-7.6, 1.9), (-8.8, 2.65), (-10.0, 3.4)):
            c.groove([(k * 1.0, X(x0)), (k * x1, X(x0))], .0038, 1.0)
        c.text("NE PAS MARCHER", X(-11.22), k * 1.8, .040, INK, .6)
    def on_fin(c):
        for q, ink in enumerate((BLUE, WHITE, RED)):
            x = X(-13.50) - .115 * q
            c.fill([(x, Z(2.72)), (x - .115, Z(2.72)), (x - .115, Z(3.05)), (x, Z(3.05))], ink, .88)
        for z in (1.98, 2.45, 2.9):
            c.rivets([(X(lead_fin(z) - .15), Z(z)), (X(-12.95 - .34 * (z - 1.84)), Z(z))], .045, .0034, .30)
        c.groove([(X(-11.55), Z(1.85)), (X(-13.02), Z(3.55))], .0040, 1.1)
        c.text("528", X(-12.55), Z(2.05), .13, INK, .85)
        c.text("MIRAGE 2000", X(-12.05), Z(1.90), .055, INK, .75)
    lead_fin = lambda z: float(np.interp(z, [1.55, 1.70, 1.95, 3.22], [-9.55, -10.05, -10.60, -12.30]))
    edge = lambda P: P[..., 2] - np.where(np.abs(P[..., 1]) > 1.12, np.interp(np.abs(P[..., 1]), [.9, 4.59], [Z(.335), Z(.256)]), Z(.40) + .10 * noise3(P * (.5, .5, .5), 1.1, 4))
    under = lambda P: smooth(.02, -.02, edge(P))
    patches = lambda P: smooth(-.015, .015, .9 * noise3(P * (.46, .62, .30), 1.0, 21) + .10 * noise3(P, .4, 22) - .02)
    radome = lambda P: smooth(X(-1.97), X(-1.95), P[..., 0])
    spec = {"color": PALE, "faded": faded(PALE), "waves": .40, "age": .60, "rough": .48, "camo": [(DARK, faded(DARK, 1.16), patches), (LOW, faded(LOW, 1.04), under), (RADOME, faded(RADOME, 1.1), radome)],
            "plumes": [((X(-4.9), .30, Z(.17)), (X(-6.6), .42, Z(.14)), .07, .20, .60), ((X(-13.2), 0, Z(1.2)), (X(-13.7), 0, Z(1.2)), .5, .6, .35)],
            "wear": [((X(-4.4), s * .45, Z(1.1)), .5, .40) for s in (1, -1)] + [((X(-8.0), s * .9, Z(.9)), .8, .35) for s in (1, -1)]}
    words = [("DANGER", -4.05, 1.045, .030, RED), ("SECOURS", -4.35, .98, .034, RED), ("CARBURANT", -6.7, .62, .028), ("PRISE 115V", -7.6, .56, .026), ("HYDRAULIQUE", -9.2, .72, .026), ("NE PAS POUSSER", -12.2, .85, .026), ("OXYGENE", -3.3, .48, .026)]
    return scheme(X, Z, wing, stab, fin, spec, "ucak_mirage", (drawn_side, drawn_top), (-1.97, -2.55, -3.1, -5.95, -6.6, -7.3, -8.0, -9.9, -10.7, -11.4, -12.1, -12.9), (.14, 1.45), ((-2.0, .70, -4.7, .72),),
                  ((-2.35, .72, .34, .22), (-2.95, .45, .40, .24), (-3.6, .40, .36, .20), (-6.35, 1.05, .40, .22), (-7.1, 1.15, .40, .24), (-7.9, 1.20, .36, .22), (-10.6, .95, .44, .26), (-11.4, 1.05, .44, .28), (-12.1, .80, .36, .24)), words, extra, None, None, on_wing, on_fin, width=.70, belly=(-2.2, -13.2), grid=((-9.6, -12.7, .36, .22),))


def mirage(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((1.35, -.62, 1.6), (5.1, .62, 3.4), (-.40, 0, -.06), .86)], room(CANOPY))
    looks_more((.150, .195, .240), (.55, .57, .57))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-6.20), 0, Z(1.40)))
    body, dome, skin, cowl = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(FRONT, "Root"), (SIDE1, "Canopy"), (SIDE2, "Canopy")], SILL, wall=.032, back=X(-3.70), rails=moved([(-3.95, 1.16), (-4.9, 1.23), (-6.0, 1.36)]))
    surfaces = wings()
    back_end()
    gear()
    stores()
    fittings(skin, cowl)
    return finish(surfaces, painter, {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip((X(JET[0]), 0, Z(.972)), JET[1])})


MODELS = {"MIRAGE_01": mirage}
