# L-39 Albatros'un dışı. Ölçüler Commons'taki üç görünüşlü çizimden okundu (boy 12,13 m, açıklık 9,46 m, yükseklik 4,77 m); hata ~4 cm.
# Yerden yükseklik resmî toplam yükseklikten bulundu. Panel çizgilerinin bir kısmı, yuva içleri, yazılar ve numara göz kararıdır.
# Tablolar çizimin ekseninde yazılır (x burun ucunda 0); X ve Z modele taşır.
import ucak_genel
from ucak_ek import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Egitim_Ucaklari/Egitim_02/Egitim_02.blend"
X, Z, moved, at3, lift = frame(6.25, 1.13)
GREY, BELLY, ORANGE = (.235, .262, .282), (.330, .372, .400), (.60, .135, .020)
BUTT = -6.92
WZ = lambda y: .265 + .0745 * (y - .5)
lead = lambda y: float(np.interp(y, [.40, .50, .62, .80, 1.0, 4.22], [-5.36, -5.40, -5.53, -5.64, -5.705, -6.045]))
trail = lambda y: float(np.interp(y, [.40, .66, 4.22], [-8.06, -8.165, -7.445]))
ENGINE = (0, .865)


def rows():
    out = [egg(*r) for r in ((-.012, .205, .235, .015, .22), (-.06, .150, .310, .078, .225), (-.20, .112, .408, .135, .245), (-.50, .098, .520, .212, .290), (-.77, .090, .595, .262, .325), (-1.30, .072, .735, .335, .385, 2.1, 2), (-1.80, .058, .858, .386, .440, 2.2, 2), (-2.10, .052, .930, .410, .470, 2.3, 2),
                             (-2.50, .044, .985, .436, .500, 2.4, 2.2), (-3.00, .036, .985, .458, .520, 2.5, 4.0), (-3.60, .030, 1.012, .474, .530, 2.6, 5.6), (-4.20, .026, 1.092, .486, .540, 2.7, 6.0), (-4.80, .022, 1.180, .496, .550, 2.8, 6.0), (-5.35, .020, 1.275, .503, .560, 2.9, 5.0),
                             (-5.58, .019, 1.560, .506, .570, 3.0, 3.0), (-5.72, .018, 1.640, .508, .580, 3.0, 2.6), (-6.30, .020, 1.634, .520, .590, 3.0, 2.5), (BUTT + .012, .036, 1.624, .540, .600, 3.0, 2.5))]
    out += [slice_(BUTT, .038, (.30, .046), (.50, .112), (.556, .600), (.672, .800), (.752, 1.000, 1.080), (.702, 1.338), (.400, 1.478), (.21, 1.583), 1.624), slice_(-7.50, .062, (.30, .072), (.50, .140), (.575, .550), (.650, .800), (.712, .985, 1.045), (.650, 1.300), (.405, 1.472), (.21, 1.585), 1.615),
            slice_(-8.00, .092, (.29, .104), (.48, .175), (.572, .360), (.600, .620), (.668, .950, 1.000), (.610, 1.270), (.430, 1.475), (.21, 1.582), 1.603), slice_(-8.40, .118, (.28, .132), (.45, .205), (.545, .390), (.580, .620), (.632, .905, .950), (.578, 1.225), (.405, 1.450), (.20, 1.565), 1.590)]
    out += [egg(-8.90, .152, 1.572, .592, .870, 2.3, 2.1), egg(-9.40, .188, 1.548, .556, .885, 2.2, 2.0), egg(-10.0, .245, 1.508, .508, .900), egg(-10.6, .330, 1.460, .440, .920), egg(-11.1, .435, 1.410, .372, .930), egg(-11.45, .530, 1.372, .318, .930), egg(-11.64, .592, 1.350, .285, .930)]
    return [lift(r) for r in out]


CANOPY = [(-2.24, .82, .985, .05, .90, 2, 2), (-2.42, .80, 1.110, .235, .90, 2.1, 2.3), (-2.70, .78, 1.270, .345, .91, 2.2, 2.6), (-3.00, .77, 1.412, .408, .93, 2.3, 2.8), (-3.40, .78, 1.540, .442, .96, 2.4, 3), (-3.80, .81, 1.622, .456, 1.00, 2.4, 3), (-4.20, .85, 1.664, .460, 1.05, 2.4, 3),
          (-4.70, .90, 1.684, .462, 1.10, 2.4, 3), (-5.10, .95, 1.678, .462, 1.15, 2.4, 3), (-5.40, .98, 1.664, .460, 1.18, 2.4, 3), (-5.66, 1.05, 1.648, .455, 1.22, 2.4, 2.8)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-2.18, .955), (-2.45, .900), (-3.00, .885), (-3.50, .920), (-4.10, 1.000), (-4.80, 1.085), (-5.40, 1.150), (-5.52, 1.32), (-5.60, 1.62), (-5.62, 2.4), (-2.15, 2.4)])
FRONT = moved([(-2.36, .985), (-2.70, .930), (-3.16, .945), (-3.06, 1.22), (-2.93, 1.42), (-2.90, 2.4), (-2.30, 2.4)])
MID = moved([(-3.28, .960), (-3.60, .985), (-4.10, 1.075), (-4.20, 1.53), (-4.20, 2.4), (-3.02, 2.4), (-3.05, 1.42), (-3.18, 1.20)])
REAR = moved([(-4.48, 1.140), (-4.90, 1.195), (-5.36, 1.245), (-5.46, 1.42), (-5.52, 1.64), (-5.52, 2.4), (-4.38, 2.4), (-4.38, 1.53)])


def fuselage():
    table = rows()
    body, belly = Loft(table, .055, fill=2, arc=4), Loft(table, .045, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .045
    xs = [X(x) for x in (-2.66, -2.9, -3.3, -3.8, -4.3, -4.8, -5.2, -5.38)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(.505), X(-5.46), X(-2.52)), hole, X(-5.43), X(-2.58), floor=Z(.53), deep=Z(.64))
    circle = [(.268 * math.cos(a), Z(ENGINE[1]) + .268 * math.sin(a)) for a in (2 * math.pi * i / 56 for i in range(56))]
    cut_wells(shell, [prism("on", circle, X(-11.9), X(-10.9))], "M_MotorIc")
    open_wells(shell, belly, (X(-.92), X(-2.24), .135, Z(.440), Z(.085), 86), (X(-6.10), X(-6.78), .04, .53, Z(.40), Z(.040), 78, "ic"), Z(-.3))
    cowl = side_intake(shell, at3([(-5.74, .560, 1.440), (-5.80, .770, 1.400), (-5.90, .790, .850), (-5.84, .565, .800)]), at3([(BUTT - .1, .42, 1.440), (BUTT - .1, .738, 1.322), (BUTT - .1, .735, .868), (BUTT - .1, .50, .740)]),
                       [(at3([(-6.5, .40, 1.300), (-6.5, .68, 1.27), (-6.5, .68, .86), (-6.5, .43, .80)]), [.10, .16, .16, .10])], [(X(-6.95), .43, Z(1.03), .185), (X(-7.22), .41, Z(1.02), .185)], [.06, .19, .20, .06], [.05, .17, .18, .05], wall=.022, cut=0, outer=(0, .2, .4, .6, .8, .92))
    for s in (1, -1):  # gövde ile alık arasındaki ayırıcı levha
        hull([(X(a), s * y, Z(z)) for a, z in ((-5.66, 1.40), (-5.76, .84), (-6.5, 1.42), (-6.5, .80)) for y in (.538, .552)], "M_BoyaParca", sym=False)
        hull([(X(a), s * y, Z(z)) for a, z in ((-6.02, 1.36), (-6.10, .88), (-6.6, 1.36), (-6.6, .88)) for y in (.46, .60)], "M_BoyaParca", sym=False)
    # Egzoz borusu, türbin diski ve üstündeki sivri kuyruk
    c = (X(-11.64), 0, Z(ENGINE[1]))
    lathe([(.262, .70), (.262, .02), (.258, -.055), (.250, -.062), (.240, -.055), (.236, .70)], c, "M_EgzozMetal", axis=(1, 0, 0), sides=56)
    big_fan((X(-11.02), 0, Z(ENGINE[1])), .235, "Turbine", blades=26, hub=.42)
    lathe([(0, -.42), (.05, -.34), (.095, -.14), (.105, .02), (0, .02)], (X(-11.06), 0, Z(ENGINE[1])), "M_EgzozMetal", axis=(1, 0, 0), sides=30)
    Shell([(X(a), Z(b), Z(t), w, Z(m), 2, 2) for a, b, t, w, m in ((-11.2, 1.06, 1.402, .250, 1.17), (-11.55, 1.10, 1.362, .215, 1.20), (-11.8, 1.165, 1.340, .150, 1.24), (-11.98, 1.235, 1.322, .075, 1.28), (-12.06, 1.285, 1.312, .018, 1.298))], 44, .05).solid("M_Boya")
    return body, dome, skin, skin_of(cowl, True)


def wings():
    st = lambda y, t=.122: (y, (X(lead(y)), y, Z(WZ(y))), (X(trail(y)), y, Z(WZ(y))), t)
    flap_x, ail_x = (lambda y: lerp(-7.81, -7.37, (y - .5) / 2.32)), (lambda y: lerp(-7.235, -7.055, (y - 2.86) / 1.34))
    wing = Surface([st(.42), st(.50), st(.62), st(.80), st(1.0), st(2.0), st(3.2, .118), st(4.22, .115)], "kalin")
    wing.build([move("Flap", .70, 2.80, X(flap_x(.70)), X(flap_x(2.80)), clip={"Flap_Ac": 36}), move("Aileron", 2.85, 4.18, X(ail_x(2.85)), X(ail_x(4.18)), clip={"Kumanda_Yatis": 40})], points=18)
    # Kanat ucundaki yakıt deposu; önünde far
    zc = .555
    Shell([(X(a), Z(zc - q), Z(zc + q), 1.02 * q, Z(zc), 2, 2, 0, y) for a, q, y in ((-5.262, .010, 4.468), (-5.30, .062, 4.465), (-5.42, .108, 4.455), (-5.75, .152, 4.440), (-6.3, .176, 4.430), (-6.9, .172, 4.420), (-7.4, .140, 4.405), (-7.8, .092, 4.390), (-8.05, .045, 4.375), (-8.135, .008, 4.370))], 40, .05).solid("M_Boya", mirror=True)
    lathe([(0, .012), (.034, .006), (.058, -.02), (.066, -.06), (0, -.06)], (X(-5.262), 4.466, Z(zc)), "M_InisFari", axis=(1, 0, 0), sides=26, mirror=True)
    sz = Z(1.285)
    le, te = (lambda y: float(np.interp(y, [.20, 1.70, 1.84, 1.92], [-10.36, -10.755, -10.83, -10.98]))), (lambda y: float(np.interp(y, [.20, 1.80, 1.92], [-11.83, -11.625, -11.50])))
    stab = Surface([(y, (X(le(y)), y, sz), (X(te(y)), y, sz), t) for y, t in ((.20, .10), (.48, .10), (1.1, .098), (1.70, .095), (1.84, .080), (1.92, .035))], "kalin", ada=1)
    stab.build([move("Elevator", .40, 1.80, X(-11.30), X(-11.30), clip="Kumanda_Yunuslama", deg=46)], points=18)
    st = lambda z, a, b, t=.095: (Z(z), (X(a), 0, Z(z)), (X(b), 0, Z(z)), t)
    fin = Surface([st(1.44, -9.02, -11.46, .080), st(1.60, -8.98, -11.49, .080), st(1.80, -9.24, -11.545, .085), st(2.03, -9.50, -11.62), st(3.40, -10.89, -12.03), st(3.52, -11.02, -12.07, .085), st(3.59, -11.14, -12.09, .070), st(3.62, -11.30, -12.10, .04)], "kalin", up=SIDE, mirror=False, ada=3)
    fin.build([move("Rudder", Z(1.83), Z(3.39), X(-11.00), X(-11.61), clip="Kumanda_Sapma", deg=50)], points=20)
    return wing, stab, fin


def gear():
    Leg("Main", (X(-6.44), 1.395, Z(.245)), (X(-6.46), 1.220, Z(-.830)), .300, .190, axles=((0, 0),), tyres=(-.02,), fold=((AHEAD, -84),), thick=.066, share=.60, brace=((X(-6.44), .74, Z(.24)), (X(-6.45), 1.325, Z(-.18))), way=-1, travel=.13)
    for s, tail in ((1, "_L"), (-1, "_R")):  # bacakla kapanan kanat altı kapağı ve bacağın kanattaki yuvası
        hull([(X(a), s * y, Z(z)) for a, z in ((-6.30, .19), (-6.60, .19), (-6.32, -.42), (-6.58, -.42)) for y in (1.475 if z > 0 else 1.375, 1.487 if z > 0 else 1.387)], "M_Boya", sym=False, bone="MainLeg" + tail)
        hull([(X(a), s * y, Z(WZ(y) - .060 * (lead(y) - trail(y)) - .003 + q)) for a in (-6.28, -6.62) for y in (.60, 1.44) for q in (0, .004)], "M_MotorIc", sym=False)
    Leg("Nose", (X(-1.02), 0, Z(.300)), (X(-1.94), 0, Z(-.560)), .215, .135, axles=((-.02, -.355),), tyres=(.0,), fold=((SIDE, 47),), thick=.050, share=.60, brace=((X(-1.62), 0, Z(.36)), (X(-1.44), 0, Z(-.10))), way=-1, travel=.09, mirror=False, style="catal", steer=100)


def stores():
    for y in (1.62, 2.62):  # kanat altındaki boş askılar
        z = Z(WZ(y) - .045)
        pylon(y, X(-6.05), X(-7.15), z + .03, z - .13, .034, .24)


def fittings(skin, cowl):
    for s in (1, -1):
        rod((X(-5.95), s * 3.34, Z(WZ(3.34))), (X(-5.14), s * 3.34, Z(WZ(3.34) - .01)), .012, "M_Celik", sides=10)  # hız ölçüm boruları
        for x, z, w, h in ((-3.32, .295, .22, .13), (-4.77, .640, .24, .12)):
            patch(skin, "yan", rounded([(X(x) + q * w / 2, Z(z) + p * h / 2) for q, p in ((1, -1), (1, 1), (-1, 1), (-1, -1))], .05), "M_BoyaKoyu", s, .004)
        patch(skin, "yan", rounded([(X(-8.15) + q * .13, Z(1.375) + p * .07) for q, p in ((1, -1), (1, 1), (-1, 1), (-1, -1))], .06), "M_BoyaKoyu", s, .005)
        for k in range(8):
            patch(cowl, "yan", rect(X(-6.45 - .045 * k), X(-6.470 - .045 * k), Z(1.12), Z(1.24), .002), "M_BoyaKoyu", s, .004)
        hull([(X(a), s * y, Z(z)) for a, y, z in ((-9.95, .505, .43), (-10.30, .47, .43), (-10.05, .56, .39), (-10.28, .55, .39)) for z in (z - .008, z + .008)], "M_BoyaParca", sym=False)
    blade(X, Z, [(-7.95, 1.60), (-8.08, 1.80), (-8.20, 1.80), (-8.22, 1.59)])
    blade(X, Z, [(-6.55, 1.62), (-6.62, 1.72), (-6.80, 1.72), (-6.84, 1.62)], t=.03)
    blade(X, Z, [(-8.75, .14), (-8.82, -.02), (-8.96, -.03), (-8.98, .16)])
    blade(X, Z, [(-3.10, .04), (-3.16, -.08), (-3.28, -.08), (-3.30, .04)])
    lathe([(.0, .05), (.016, .04), (.020, 0), (.020, -.10)], (X(-.02), 0, Z(.22)), "M_Celik", axis=(1, 0, 0), sides=14)
    # Burun camının önündeki silecek ve ısıtma çıkıntısı
    hull([(X(a), y, Z(z)) for a, z in ((-2.02, .908), (-2.20, .965), (-2.20, .990)) for y in (-.10, .10)], "M_BoyaParca", sym=False, bevel=.006)
    lights((X(-5.60), 4.585, Z(.555)), (X(-12.09), 0, Z(3.50)), (X(-7.35), 0, Z(1.620)), (X(-7.6), 0, Z(.062)), .020)


def painter(wing, stab, fin):
    drawn_side = lambda l: limits(l)[1] < X(-.3) and limits(l)[3] < Z(1.62) and limits(l)[2] > Z(.09) and not (limits(l)[1] > X(-5.7) and limits(l)[3] > Z(.80)) and not (limits(l)[0] < X(-5.2) and limits(l)[1] > X(-5.9) and limits(l)[3] < Z(.8)) and limits(l)[1] - limits(l)[0] < 1.6
    lines = drawn_lines("ucak_l39")
    rng = np.random.default_rng(39)
    def extra(c, s):
        rings(c, X(-9.05), Z(1.00), [(.235, RED), (.158, WHITE), (.080, BLUE)], .88)
        c.text("2441", X(-7.95), Z(1.30), .26, INK, .85)
        triangle(c, X(-3.42), Z(.76), .11)
        triangle(c, X(-4.62), Z(.90), .11)
        for a, b, z0, z1 in ((-2.2, -5.3, .14, .72), (-7.0, -11.3, .30, 1.42)):
            panel_grid(c, (X(b), X(a), Z(z0), Z(z1)), rng, (.74, .28), (.30, .18), .55)
    def over(c):
        for k in (1, -1):
            panel_grid(c, (X(-11.2), X(-5.9), *sorted((k * .06, k * .42))), rng, (.80, .30), (.32, .18), .55)
        panel_grid(c, (X(-2.05), X(-.6), -.22, .22), rng, (.70, .40), (.42, .26), .9)
    def on_wing(c, k, low):
        rings(c, k * 3.45, X(-6.62), [(.27, RED), (.182, WHITE), (.092, BLUE)], .88)
        if low:
            c.text("2441", k * 2.15, X(-6.75), .46, INK, .8)
        for y in (1.3, 1.9, 2.5, 3.0, 3.9):
            c.rivets([(k * y, X(lead(y) - .30)), (k * y, X(trail(y) + .45))], .045, .0034, .28)
        for a, b in ((.17, .17), (.40, .42)):
            p, q = .75, 4.15
            c.groove([(k * p, X(lead(p) - a * (lead(p) - trail(p)))), (k * q, X(lead(q) - b * (lead(q) - trail(q))))], .0036, 1.0)
    def on_fin(c):
        c.text("41", X(-11.18), Z(2.98), .34, INK, .85)
        for z in (2.3, 2.75, 3.15):
            c.rivets([(X(-9.50 - 1.0146 * (z - 2.03) - .22), Z(z)), (X(-11.02 - .39 * (z - 1.83)), Z(z))], .045, .0034, .28)
        c.groove([(X(-9.72), Z(1.80)), (X(-11.12), Z(3.38))], .004, 1.0)
        c.groove([(X(-10.90), Z(3.40)), (X(-12.0), Z(3.40))], .004, 1.0)
    nose = lambda P: smooth(X(-.52), X(-.50), P[..., 0])
    tips = lambda P: smooth(4.20, 4.22, np.abs(P[..., 1]))
    under = lambda P: smooth(.012, -.012, P[..., 2] - np.where((np.abs(P[..., 1]) > .66) & (P[..., 0] < X(-5.4)) & (P[..., 0] > X(-8.3)) & (P[..., 2] < Z(.72)), Z(WZ(np.abs(P[..., 1]))), np.where(np.abs(P[..., 1]) > .52, Z(1.285), Z(.30))) ) * (P[..., 2] < Z(1.4))
    fin_top = lambda P: smooth(Z(3.40), Z(3.41), P[..., 2])
    spec = {"color": GREY, "faded": faded(GREY), "waves": .35, "age": .55, "rough": .46, "camo": [(BELLY, faded(BELLY), under), (ORANGE, faded(ORANGE, 1.08), nose), (ORANGE, faded(ORANGE, 1.08), tips), (ORANGE, faded(ORANGE, 1.08), fin_top)],
            "plumes": [((X(-11.3), 0, Z(.60)), (X(-11.64), 0, Z(.60)), .16, .26, .45), ((X(-7.6), 0, Z(.06)), (X(-9.2), 0, Z(.17)), .05, .18, .35)],
            "wear": [((X(-3.6), s * .46, Z(.95)), .5, .40) for s in (1, -1)] + [((X(-6.2), s * .9, Z(.35)), .6, .40) for s in (1, -1)]}
    words = [("RESCUE", -3.05, .70, .034, RED), ("DANGER", -5.35, 1.02, .036, RED), ("NO STEP", -5.35, .55, .026), ("FUEL", -7.3, .74, .028), ("GROUND HERE", -8.75, .55, .024), ("HYD", -9.8, .60, .028), ("OXYGEN", -2.45, .60, .026), ("AIR 28V", -4.1, .44, .024)]
    return scheme(X, Z, wing, stab, fin, spec, "ucak_l39", (drawn_side, lambda l: False), (-.77, -1.4, -2.05, -2.8, -3.6, -4.5, -5.3, -6.0, -7.4, -8.3, -8.82, -9.35, -10.0, -10.65, -11.1), (.16, 1.50), (), ((-1.55, .40, .40, .18), (-7.15, .52, .36, .16), (-10.3, .80, .36, .20)), words, extra, over, None, on_wing, on_fin, None,
                  width=.52, belly=(-2.4, -11.2), grid=((-2.4, -5.6, .20, .15), (-7.0, -11.0, .22, .16)))


def l39(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((.3, -.62, 1.4), (4.02, .62, 3.4), (.036, 0, .05), .90)], room(CANOPY))
    looks_more((.215, .240, .258), (.44, .47, .49))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-4.3), -.47, Z(1.06)))
    body, dome, skin, cowl = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(FRONT, "Root"), (MID, "Canopy"), (REAR, "Canopy")], SILL, wall=.034, back=X(-3.22), rails=moved([(-3.4, .95), (-4.2, 1.06), (-5.2, 1.18)]))
    surfaces = wings()
    gear()
    stores()
    fittings(skin, cowl)
    return finish(surfaces, painter, {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip})


MODELS = {"L39_01": l39}
