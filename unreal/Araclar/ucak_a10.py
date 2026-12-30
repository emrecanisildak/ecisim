# A-10C'nin dışı. Hatlar, kapaklar ve panel çizgileri (ucak_a10.json) Commons'taki üç görünüş çiziminden okundu; hata ~3 cm. Boy 16,26 m, açıklık 17,53 m, yükseklik 4,47 m.
# Çizim takımları kapalı gösterir: dingil 5,35 m, iz 5,2 m yayımlanan değerlere göredir. Yuvaların içi, yazılar ve kuyruk numarası göz kararıdır.
# Tablolar çizimin ekseninde yazılır (x burunda 0, z kapalı tekerleğin altında 0); X ve Z modele taşır.
import ucak_genel
from ucak_genel import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_09/Savas_09.blend"
X, Z = (lambda x: x + 7.65), (lambda z: z + .84)
LIGHT, DARK = (.300, .325, .340), (.118, .134, .148)   # FS 36375, 36320


def row(x, belly, flat, knee, w, z1, z2, up, top_y, z3, top, r=.3):
    """alt orta, düz karnın yarısı, etek, yanağın altı ve üstü, omuz, sırtın yanı, tepe"""
    return (X(x), (0, Z(belly), r), (flat, Z(belly + .005), .14), (knee[0], Z(knee[1]), .10), (w, Z(z1), .22), (w, Z(z2), .30), (up[0], Z(up[1]), .30), (top_y, Z(z3), .22), (0, Z(top), .3))


BODY = [
    row(-.20, 1.03, .010, (.018, 1.05), .02, 1.07, 1.10, (.018, 1.12), .010, 1.13, 1.14), row(-.27, .90, .06, (.11, .93), .135, 1.00, 1.12, (.12, 1.20), .07, 1.25, 1.27),
    row(-.40, .82, .11, (.20, .86), .245, .97, 1.16, (.215, 1.29), .12, 1.38, 1.41), row(-.55, .765, .15, (.27, .81), .325, .95, 1.19, (.285, 1.36), .16, 1.47, 1.505), row(-.86, .70, .20, (.36, .755), .430, .92, 1.26, (.375, 1.48), .21, 1.60, 1.635),
    row(-1.25, .655, .25, (.45, .715), .535, .90, 1.36, (.46, 1.62), .26, 1.735, 1.775), row(-1.60, .63, .28, (.51, .70), .600, .90, 1.44, (.50, 1.70), .30, 1.83, 1.875), row(-2.10, .61, .32, (.575, .69), .655, .92, 1.55, (.565, 1.78), .42, 1.88, 1.925),
    row(-2.55, .60, .34, (.61, .69), .678, .93, 1.62, (.61, 1.85), .46, 1.945, 1.985), row(-3.10, .60, .35, (.62, .69), .684, .94, 1.68, (.63, 1.93), .48, 2.03, 2.07), row(-3.80, .61, .35, (.62, .70), .684, .95, 1.73, (.645, 2.01), .47, 2.165, 2.205),
    row(-4.50, .62, .35, (.62, .71), .684, .95, 1.75, (.65, 2.08), .45, 2.30, 2.345), row(-4.88, .625, .35, (.62, .715), .684, .95, 1.76, (.65, 2.09), .44, 2.36, 2.42), row(-6.10, .64, .36, (.62, .73), .684, .96, 1.74, (.65, 2.06), .44, 2.31, 2.375),
    row(-7.30, .68, .36, (.62, .77), .684, .98, 1.70, (.65, 2.01), .43, 2.245, 2.305), row(-8.60, .735, .36, (.61, .82), .682, 1.01, 1.64, (.64, 1.94), .42, 2.165, 2.225), row(-9.65, .785, .35, (.60, .87), .678, 1.03, 1.58, (.63, 1.87), .41, 2.10, 2.165),
    row(-10.9, .845, .33, (.565, .92), .640, 1.06, 1.53, (.59, 1.79), .38, 2.03, 2.095), row(-12.2, .905, .30, (.515, .97), .580, 1.09, 1.49, (.53, 1.72), .34, 1.95, 2.02), row(-13.25, .952, .27, (.460, 1.01), .520, 1.12, 1.46, (.475, 1.67), .30, 1.89, 1.96),
    row(-14.3, 1.005, .23, (.385, 1.05), .445, 1.15, 1.43, (.405, 1.62), .25, 1.82, 1.885), row(-15.3, 1.075, .19, (.330, 1.11), .385, 1.19, 1.42, (.350, 1.58), .21, 1.745, 1.795), row(-15.75, 1.14, .15, (.265, 1.17), .310, 1.23, 1.42, (.280, 1.54), .16, 1.66, 1.70),
    row(-16.0, 1.215, .10, (.180, 1.235), .210, 1.28, 1.42, (.190, 1.50), .11, 1.575, 1.60), row(-16.12, 1.30, .05, (.09, 1.31), .105, 1.34, 1.42, (.095, 1.46), .055, 1.49, 1.50)]

CANOPY = [  # x, alt, üst, yarı en, en geniş yer, üst, alt köşelilik
    (-1.55, 1.70, 1.885, .10, 1.80, 2.4, 2), (-1.66, 1.70, 1.965, .255, 1.83, 2.7, 2.4), (-1.95, 1.72, 2.195, .335, 1.90, 2.6, 3), (-2.30, 1.69, 2.470, .410, 1.97, 2.4, 3.4), (-2.62, 1.69, 2.715, .462, 2.02, 2.2, 3.6), (-2.80, 1.70, 2.795, .478, 2.05, 2.1, 4),
    (-3.10, 1.76, 2.840, .490, 2.10, 2.0, 4), (-3.55, 1.95, 2.815, .485, 2.17, 2.0, 4), (-4.00, 2.02, 2.735, .462, 2.25, 2.0, 4), (-4.40, 2.10, 2.625, .425, 2.32, 2.0, 4), (-4.70, 2.20, 2.525, .385, 2.38, 2.0, 4), (-4.95, 2.30, 2.445, .320, 2.40, 2.0, 4)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
moved = lambda line: [(X(a), Z(b)) for a, b in line]
SILL = moved([(-1.3, 1.80), (-1.70, 1.845), (-2.91, 2.005), (-4.81, 2.375), (-4.81, 3.4), (-1.3, 3.4)])
WING_Z, FIN_Y, POD_Y = Z(1.0), 2.835, 2.59
JET = (X(-9.64), 1.435, Z(2.235))


def fuselage():
    body = Loft(BODY, .07, fill=2, arc=4)
    dome = Shell(CANOPY, 80, .06)
    side = lambda x: dome.at(x)[2] - .05
    xs = [X(x) for x in (-1.80, -2.10, -2.45, -2.80, -3.2, -3.6, -4.0, -4.4, -4.66)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    cabin = tub(BODY, Z(1.0), X(-5.0), X(-1.55))
    shell, skin = cockpit_shell(body, cabin, hole, X(-4.92), X(-1.62), floor=Z(1.09), deep=Z(1.2))
    cut_wells(shell, [prism("ust", rounded([(X(-1.02), -.10), (X(-1.02), -.47), (X(-3.02), -.47), (X(-3.02), -.10)], .04), Z(.3), Z(.99))])
    for s, side_ in ((1, "L"), (-1, "R")):  # burun takımının iki kapağı
        y0, y1 = (-.28, -.108) if s > 0 else (-.462, -.288)
        tool = prism("ust", [(X(-1.03), y0), (X(-1.03), y1), (X(-3.01), y1), (X(-3.01), y0)], Z(.2), Z(1.0))
        Hatch("NoseDoor_" + side_, Loft(BODY, .05, fill=4, arc=4), tool, (X(-2.0), y1 if s > 0 else y0, Z(.64)), (1, 0, 0), s * 86, x=(X(-3.01), X(-1.03)), ribs=(.2, .5, .8))
    for y in (-.13, -.18, -.42):  # yuvanın tesisatı
        pipe([(X(-1.05), y, Z(.96)), (X(-2.0), y * 1.02, Z(.965)), (X(-3.0), y, Z(.96))], .010, "M_Celik" if y > -.15 else "M_Hortum", sides=6)
    return body, dome, skin


def gun():
    """GAU-8: yedi namlu ve kelepçeleri; ateşleyen namlu tam ortadadır."""
    at = (X(-.02), -.10, Z(.72))
    bones["Gun"] = ("Root", at)
    for k in range(7):
        a = 2 * math.pi * k / 7
        p = V(0, .088 * math.cos(a), .088 * math.sin(a))
        lathe([(.013, -.02), (.022, 0), (.025, .06), (.025, 1.1), (0, 1.1)], V(at) + p, "M_Celik", axis=(-1, 0, 0), sides=14, bone="Gun")
        lathe([(0, .03), (.013, .03), (.013, -.021)], V(at) + p, "M_MotorIc", axis=(-1, 0, 0), sides=12, bone="Gun")
    for x in (.05, .22):
        lathe([(.128, -.02), (.130, .02), (0, .02), (0, -.02), (.128, -.02)], V(at) - V(x, 0, 0), "M_BoyaKoyu", axis=(1, 0, 0), sides=28, bone="Gun")
    Shell([(X(-.25), Z(.60), Z(.86), .135, Z(.72), 2, 2, 0, -.10), (X(-.6), Z(.585), Z(.90), .165, Z(.72), 2, 2, 0, -.10), (X(-1.2), Z(.585), Z(.86), .15, Z(.70), 2.2, 2.2, 0, -.08), (X(-1.9), Z(.60), Z(.74), .06, Z(.67), 2, 2, 0, -.05)], 40, .1).solid("M_Boya")
    lathe([(.128, 0), (.128, .02), (0, .02)], (X(-.262), -.10, Z(.72)), "M_MotorIc", axis=(1, 0, 0), sides=28)


def wings():
    inner, outer = (-6.88, -9.93), 2.95
    lead = lambda y: -6.88 if y <= outer else lerp(-6.96, -7.53, (y - outer) / (8.41 - outer))
    z = lambda y: 1.0 if y <= outer else lerp(1.01, 1.60, (y - outer) / (8.41 - outer))
    back = lambda y: -9.93 if y <= 3.03 else lerp(-9.93, -9.585, (y - 3.03) / (8.41 - 3.03))
    rows = [(y, (X(lead(y)), y, Z(z(y))), (X(back(y)), y, Z(z(y)) - .02), .165 if y < 3 else lerp(.163, .150, (y - 3) / 5.4)) for y in (.55, outer - .001, outer + .001, 3.03, 5.0, 8.0, 8.41)]
    rows += [(8.55, (X(-7.63), 8.55, Z(1.585)), (X(-9.575), 8.55, Z(1.57)), .125), (8.68, (X(-7.86), 8.68, Z(1.545)), (X(-9.565), 8.68, Z(1.53)), .10), (8.755, (X(-8.16), 8.755, Z(1.49)), (X(-9.56), 8.755, Z(1.48)), .075), (8.79, (X(-8.55), 8.79, Z(1.42)), (X(-9.555), 8.79, Z(1.41)), .045)]
    wing = Surface(rows, "kalin", bow=.030)
    wing.build([move("Flap1", .69, 2.68, X(-8.76), X(-8.75), clip="Flap_Ac", deg=32), move("Flap2", 2.87, 4.95, X(-8.75), X(-8.73), clip="Flap_Ac", deg=32), move("Aileron", 5.08, 8.01, X(-8.72), X(-8.70), clip="Kumanda_Yatis", deg=44)], points=22)
    for y in (2.775, 5.015):  # kanatçık raylarının kaplamaları
        Shell([(X(-8.0), Z(.80), Z(.95), .02, Z(.88), 2, 2, 0, y), (X(-8.5), Z(.72), Z(1.2), .07, Z(.95), 3, 3, 0, y), (X(-9.4), Z(.80), Z(1.16), .075, Z(.98), 3, 3, 0, y), (X(-9.98), Z(.93), Z(1.05), .055, Z(.99), 3, 3, 0, y)], 24, .15).solid("M_BoyaParca", mirror=True)
    # Yatay kuyruk ve irtifa dümeni
    tail_rows = [(y, (X(-14.09), y, Z(1.375)), (X(-15.99 if y < 2.6 else -15.93), y, Z(1.375)), .085) for y in (.36, 1.5, 2.57, 2.76)]
    stab = Surface(tail_rows, "kalin", ada=1).build([move("Elevator", .42, 2.72, X(-15.26), X(-15.26), clip="Kumanda_Yunuslama", deg=48)], points=18)
    # Uçlardaki dikey kuyruklar
    line = [(.61, -14.22, -14.62, .16), (.66, -14.06, -14.80, .13), (.76, -13.95, -15.10, .125), (.90, -13.87, -15.52, .12), (1.06, -13.84, -15.99, .118), (2.2, -14.03, -15.81, .105), (3.41, -14.23, -15.60, .085), (3.54, -14.31, -15.585, .075), (3.60, -14.42, -15.575, .055), (3.625, -14.60, -15.57, .035)]
    fin = Surface([(Z(q), (X(a), FIN_Y, Z(q)), (X(b), FIN_Y, Z(q)), t) for q, a, b, t in line], "kalin", up=SIDE, ada=3)
    fin.build([move("Rudder", Z(1.07), Z(3.36), X(-15.365), X(-15.17), clip="Kumanda_Sapma", deg=50)], points=18)
    return wing, stab, fin


def pods():
    """Ana takımın kanat altındaki yuvaları."""
    shell = Shell([(X(-5.86), Z(.60), Z(.68), .03, Z(.64), 2, 2, 0, POD_Y), (X(-5.98), Z(.50), Z(.80), .165, Z(.66), 2, 2, 0, POD_Y), (X(-6.25), Z(.40), Z(.99), .265, Z(.70), 2.1, 2.2, 0, POD_Y), (X(-6.7), Z(.345), Z(1.16), .320, Z(.76), 2.3, 2.4, 0, POD_Y),
                   (X(-7.4), Z(.365), Z(1.24), .330, Z(.80), 2.5, 2.6, 0, POD_Y), (X(-8.2), Z(.515), Z(1.22), .310, Z(.86), 2.5, 2.4, 0, POD_Y), (X(-9.0), Z(.735), Z(1.12), .225, Z(.93), 2.2, 2.2, 0, POD_Y), (X(-9.58), Z(.905), Z(1.0), .05, Z(.95), 2, 2, 0, POD_Y)], 64, .08)
    o = coloured(shell.mesh(), "M_Boya")
    cut_wells(o, [prism("ust", rounded([(X(-6.36), POD_Y - .175), (X(-8.42), POD_Y - .175), (X(-8.42), POD_Y + .175), (X(-6.36), POD_Y + .175)], .05), Z(0), Z(.93))])
    parts.append((o, "Root"))
    twin(o)
    return shell


def engines():
    turbofan(JET, .53, [(0, -.62, .635, .60), (-.09, -.70, .705, .70), (-.26, -.745, .735, .755), (-.9, -.765, .715, .770), (-2.0, -.835, .650, .770), (-2.5, -.875, .600, .765), (-2.9, -.840, .505, .690), (-3.33, -.690, .345, .560)][::1],
             [(0, -.535, .545, .53), (-.12, -.51, .51, .505), (-.55, -.535, .535, .535), (-1.6, -.60, .56, .58), (-2.8, -.62, .42, .52), (-3.33, -.600, .260, .47)], -.60, blades=28,
             lip="M_BoyaParca", core=[(-2.5, .30), (-3.2, .33), (-3.57, .215), (-3.55, .19), (-3.2, .20), (-3.19, .02)])
    # Motoru gövdeye bağlayan kısa kol
    arm = Surface([(.42, (X(-8.9), .42, Z(1.90)), (X(-13.7), .42, Z(1.62)), .075), (.72, (X(-9.35), .72, Z(1.99)), (X(-13.3), .72, Z(1.70)), .075), (.95, (X(-9.85), .95, Z(2.04)), (X(-12.8), .95, Z(1.79)), .085)], "kalin")
    arm.build(points=16)
    hull([(X(x), y, Z(z)) for x, y, z in ((-8.02, .66, 1.98), (-8.02, .66, 1.86), (-9.7, 1.12, 1.98), (-9.7, 1.12, 1.88), (-9.9, .62, 2.03), (-9.9, .62, 1.80))], "M_Boya", sym=False, mirror=True, bevel=.02)


def gear():
    Leg("Main", (X(-7.90), POD_Y, Z(.75)), (X(-8.29), POD_Y, Z(-.40) + .02), .457, .28, fold=((SIDE, -96),), thick=.072, share=.62, brace=((X(-7.05), POD_Y, Z(.86)), (X(-8.02), POD_Y, Z(.38))), way=-1, tyres=(.0,), style="catal", rim=.50, travel=.10)
    Leg("Nose", (X(-2.86), -.285, Z(.93)), (X(-2.95), -.285, Z(-.32)), .305, .20, axles=((-.02, -.215),), fold=((SIDE, -97),), thick=.060, share=.60, brace=((X(-1.90), -.285, Z(1.02)), (X(-2.90), -.285, Z(.40))), way=1, style="catal", mirror=False, travel=.085, steer=120)
    H = V(X(-2.90), -.285, Z(.35))
    for y in (-.10, .10):  # farlar burun bacağında
        lathe([(.018, -.05), (.052, -.03), (.056, .02), (.046, .014), (0, .014)], H + V(.10, y, 0), "M_InisTakimi", axis=(1, 0, 0), sides=26, bone="NoseStrut")
        lathe([(.045, .015), (.03, .023), (0, .026)], H + V(.10, y, 0), "M_InisFari", axis=(1, 0, 0), sides=24, bone="NoseStrut")
    box(H.x + .03, H.x + .07, H.y - .15, H.y + .15, H.z - .02, H.z + .02, "M_InisTakimi", bevel=.005, bone="NoseStrut")


def stores():
    low = lambda y: Z(.70 if y < 3 else lerp(.72, 1.31, (y - 2.95) / 5.46) - .02)
    for y, x0, x1, drop in ((.0, -6.9, -9.2, .36), (.62, -7.0, -9.2, .34), (1.64, -7.05, -9.2, .36), (3.58, -7.4, -9.3, .36), (4.76, -7.5, -9.3, .36), (5.88, -7.6, -9.2, .36)):
        top = low(y) if y > .7 else Z(.70)
        if y > .7:
            pylon(y, X(x0), X(x1), top + .06, top - drop + .10, .042)
        else:
            hull([(X(x0) + (.0 if k else -.3), y + q * .04, Z(.70) if k else Z(.38)) for k in (0, 1) for q in (-1, 1)] + [(X(x1), y + q * .04, Z(.70) if k else Z(.38)) for k in (0, 1) for q in (-1, 1)], "M_BoyaParca", sym=False, mirror=y > .1, bevel=.012)
    for bone, y in (("StoreE", 1.64), ("StoreA", 3.58), ("StoreB", 4.76), ("StoreC", 5.88)):
        for s, side_ in ((1, "_L"), (-1, "_R")):
            bones[bone + side_] = ("Root", (X(-8.2), s * y, low(y) - .30))
        z = low(y) - .30
        if bone == "StoreE":
            bomb((X(-8.2), y, z - .16), 2.25, .137, "StoreE_L", "M_Zeytin")
        elif bone == "StoreA":  # güdümlü bomba
            bomb((X(-8.3), y, z - .16), 2.7, .137, "StoreA_L", "M_FuzeGri", .14)
        elif bone == "StoreB":  # Maverick
            missile((X(-8.3), y, z - .23), 2.49, .152, "StoreB_L", "M_FuzeBeyaz", .22, seeker=True, back=(-.62, 1.0, .20))
            box(X(-9.2), X(-7.4), y - .05, y + .05, z - .07, z + .02, "M_BoyaParca", bevel=.01, bone="StoreB_L", mirror=True)
        else:
            box(X(-9.2), X(-7.2), y - .30, y + .30, z - .02, z + .03, "M_BoyaParca", bevel=.01, bone="StoreC_L", mirror=True)
            for q in (-.27, .27):
                missile((X(-8.1), y + q, z - .11), 2.95, .0635, "StoreC_L", "M_FuzeGri", seeker=True, front=(1.0, .17, .15), back=(-1.24, .42, .19))


def fittings(body, dome, skin):
    for s in (1, -1):  # gövde yanındaki soğutma ağızları ve antenler (üstten görünüş)
        lathe([(.055, .16), (.060, 0), (.045, -.10), (.015, -.26), (0, -.27)], (X(-5.9), s * .665, Z(2.02)), "M_Boya", axis=(1, 0, 0), sides=20)
        lathe([(0, .10), (.050, .10), (.050, .161)], (X(-5.9), s * .665, Z(2.02)), "M_MotorIc", axis=(1, 0, 0), sides=20)
        lathe([(.040, .14), (.045, 0), (.034, -.08), (.012, -.2), (0, -.21)], (X(-4.75), s * .655, Z(2.02)), "M_Boya", axis=(1, 0, 0), sides=20)
        lathe([(0, .09), (.036, .09), (.036, .141)], (X(-4.75), s * .655, Z(2.02)), "M_MotorIc", axis=(1, 0, 0), sides=20)
        patch(skin, "yan", rect(X(-4.95), X(-4.55), Z(1.52), Z(1.58), .012), "M_FormasyonIsik", s, .004)
        patch(skin, "yan", rect(X(-13.6), X(-13.1), Z(1.50), Z(1.56), .012), "M_FormasyonIsik", s, .004)
    side_lights(X(-8.55), 8.80, Z(1.44), .045)
    for s in (1, -1):
        lathe([(0, .035), (.03, .02), (.034, -.01), (0, -.01)], (X(-15.60), s * FIN_Y, Z(3.45)), "M_BeyazIsik", axis=(-1, 0, 0), sides=16)
    lathe([(0, .05), (.03, .035), (.04, .0), (.04, -.06), (0, -.06)], (X(-16.13), 0, Z(1.42)), "M_BeyazIsik", axis=(-1, 0, 0), sides=18)
    beacon((X(-5.45), 0, Z(2.40)), 1, .045)
    beacon((X(-6.9), .0, Z(.665)), -1, .045)
    # Sırttaki ve karındaki antenler
    sheet([(X(-6.22), Z(2.34)), (X(-6.27), Z(2.60)), (X(-6.44), Z(2.60)), (X(-6.50), Z(2.33))], -.012, .012, "y", "M_BoyaKoyu", bevel=.003)
    Shell([(X(-7.02), Z(2.30), Z(2.33), .01, Z(2.31), 2, 2), (X(-7.12), Z(2.28), Z(2.41), .055, Z(2.31), 2, 2), (X(-7.20), Z(2.28), Z(2.42), .06, Z(2.31), 2, 2)], 24, .04).solid("M_BoyaKoyu")
    for x0, x1, x2, x3, z0, z1 in ((-4.58, -4.59, -4.64, -4.64, .64, .42), (-12.29, -12.35, -12.52, -12.52, .93, .47), (-12.62, -12.80, -12.98, -12.76, .94, .63), (-13.0, -13.32, -13.40, -13.22, .95, .53)):
        sheet([(X(x0), Z(z0)), (X(x1), Z(z1)), (X(x2), Z(z1 - .01)), (X(x3), Z(z0))], -.010, .010, "y", "M_BoyaKoyu", bevel=.003)
    # Hız ölçüm borusu (sağ kanat ucu), hava sıcaklık uçları
    pipe([(X(-7.42), -7.75, Z(1.40)), (X(-7.35), -7.75, Z(1.33)), (X(-6.75), -7.75, Z(1.33))], .014, "M_BoyaKoyu", sides=10)
    lathe([(.012, -.02), (.012, .10), (0, .12)], (X(-6.75), -7.75, Z(1.33)), "M_Celik", axis=(1, 0, 0), sides=10)
    # Biniş merdiveni kapağı ve gövde altı lazer podunun askısı
    for x in (-2.35, -2.58, -2.81):
        handle(skin, "yan", (X(x) - .055, Z(1.33)), (X(x) + .055, Z(1.33)), 1, .008, .03)


def coat_a10(body, wing, stab, fin):
    drawn = drawn_lines("ucak_a10")
    ink, black, amber = (.075, .083, .090), (.02, .021, .022), (.50, .33, .03)
    def sides(c, s):
        panel_lines(c, drawn["yan"], lambda l: limits(l)[0] > X(-13.9) and limits(l)[3] < Z(2.6) and not (X(-13.1) < (limits(l)[0] + limits(l)[1]) / 2 < X(-9.55) and limits(l)[3] > Z(1.42)), 1.1, .0036, .042)
        frame_lines(c, [X(x) for x in (-1.1, -1.6, -5.35, -7.8, -8.2, -9.05, -10.05, -10.7, -11.3, -11.9, -12.5, -13.0, -13.5, -14.0, -14.6, -15.1)], Z(.6), Z(2.4), [((X(-9.5), Z(1.12)), (X(-15.2), Z(1.20)), True), ((X(-6.1), Z(1.62)), (X(-15.2), Z(1.45)), True), ((X(-9.6), Z(1.95)), (X(-15.2), Z(1.68)), True)], seams=2)
        for x, z, w, h in ((-10.6, 1.28, .30, .22), (-11.6, 1.30, .34, .22), (-12.7, 1.30, .28, .20), (-14.4, 1.30, .30, .18), (-1.0, 1.12, .26, .18), (-5.55, 1.08, .30, .20)):
            hatch(c, X(x), Z(z), w, h)
        star_bar(c, X(-10.35), Z(1.66), .19, ink)
        triangle(c, X(-3.35), Z(1.86), .17)
        c.text("KURTARMA", X(-3.75), Z(1.80), .045, amber, .85)
        c.text("U.S. AIR FORCE", X(-5.35), Z(1.76), .10, ink, .85, 1.1)
        c.text("BASMAYIN", X(-11.5), Z(1.90), .035, black, .6)
        for w, x, z in (("DIŞ GÜÇ", -5.6, .96), ("YAKIT JP-8", -4.0, 1.14), ("TOPRAKLAMA", -4.9, .72), ("OKSİJEN", -4.45, 1.12), ("MÜHİMMAT", -4.95, 1.30), ("HİDROLİK", -8.4, 1.30)):
            c.text(w, X(x), Z(z), .022, black, .7)
        return [(rect(X(-6.1), X(-4.8), Z(.75), Z(1.65), .01), 1.04), (rect(X(-3.7), X(-2.6), Z(.7), Z(1.45), .01), .96), (rect(X(-12.5), X(-11.0), Z(.9), Z(1.45), .01), 1.05), (rect(X(-.55), X(-.1), Z(.6), Z(1.6), .01), .93)]
    def top(c, s):
        panel_lines(c, drawn["ust"], lambda l: max(abs(limits(l)[2]), abs(limits(l)[3])) < .70 and limits(l)[1] < X(-4.0), 1.0, .0036, .042)
        frame_lines(c, [X(x) for x in (-5.5, -7.8, -9.4, -10.7, -11.4, -12.6, -13.3, -14.8)], -.62, .62)
        for k in (1, -1):
            c.text("BASMAYIN", X(-10.2), k * .52, .035, black, .6)
        c.fill(rect(X(-7.0), X(-6.55), -.10, .10, .02), (.42, .42, .40), .5)
    def bottom(c, s):
        frame_lines(c, [X(x) for x in np.arange(-.9, -15.6, -.62)], -.55, .55, [((X(-.8), .36), (X(-15), .22), True), ((X(-.8), -.36), (X(-15), -.22), True)], seams=2)
        rng = np.random.default_rng(3)
        panel_grid(c, (X(-15), X(-3.2), -.45, .45), rng, (1.3, .40), (.34, .20), .7)
    def planform(under):
        def draw(c, s):
            for k in (1, -1):
                outline(c, wing, k)
                if not under:
                    panel_lines(c, drawn["ust"], lambda l: limits(l)[2] > .72 and limits(l)[1] < X(-6.8) and limits(l)[0] > X(-10.1) and not (limits(l)[0] < X(-9.55) and limits(l)[3] < 2.25), .9, .0034, .044, (lambda x, y, k=k: (k * y, x)))
                    c.text("BASMAYIN", k * 3.9, X(-9.55), .05, black, .55)
                    c.text("BASMAYIN", k * 6.5, X(-9.35), .05, black, .55)
                else:
                    for q in np.arange(3.6, 8.2, .9):
                        hatch(c, k * q, X(-8.1), .26, .34)
            star_bar(c, 6.4 if not under else -6.4, X(-8.25), .30, ink)
            rng = np.random.default_rng(17 + under)
            return [([(k * a, X(-6.8)), (k * b, X(-6.8)), (k * b, X(-8.7)), (k * a, X(-8.7))], 1 + .05 * rng.uniform(-1, 1)) for k in (1, -1) for a, b in ((.7, 1.8), (1.8, 2.95), (2.95, 4.5), (4.5, 6.1), (6.1, 7.4), (7.4, 8.8))]
        return draw
    def tailplane(c, s):
        for k in (1, -1):
            outline(c, stab, k)
    def upright(c, s):
        outline(c, fin, swap=True)
        panel_lines(c, drawn["yan"], lambda l: limits(l)[0] > X(-16.1) and limits(l)[1] < X(-13.8) and limits(l)[3] - limits(l)[2] < 1.6, 1.0, .0036, .042)
        c.text("DM", X(-14.86), Z(2.55), .42, ink, .92, 1.05)
        c.text("AF 80", X(-14.98), Z(1.98), .09, ink, .9)
        c.text("168", X(-14.72), Z(1.94), .20, ink, .92)
    def motors(c, s):
        for x in (-9.9, -10.18, -10.68, -10.76, -11.5, -12.14):
            c.groove([(X(x), Z(1.2)), (X(x), Z(3.1))], .0038, 1.2)
            c.rivets([(X(x) - .02, Z(1.3)), (X(x) - .02, Z(3.0))], .05, .0036, .3)
        c.groove([(X(-9.9), Z(2.18)), (X(-12.9), Z(2.02))], .004, 1.2)
        for x in (-10.3, -10.95, -11.7, -12.05):
            c.fill(rect(X(x) - .05, X(x) + .05, Z(1.98), Z(2.03), .008), black, .6)
        hatch(c, X(-12.05), Z(1.98), .28, .20), hatch(c, X(-11.1), Z(1.75), .36, .24)
        c.text("HAVA ALIĞI", X(-9.98), Z(1.9), .05, (.42, .03, .02), .8)
        c.fill(rect(X(-9.86), X(-9.83), Z(1.2), Z(3.1), .004), (.42, .03, .02), .6)
    def motor_top(c, s):
        for k in (1, -1):
            for x in (-9.9, -10.18, -10.68, -11.5, -12.14):
                c.groove([(k * .7, X(x)), (k * 2.2, X(x))], .0038, 1.2)
            hatch(c, k * 1.5, X(-11.1), .5, .6)
    wave = lambda P, a, b, k: a * noise3(P * (.5, .5, 1.0), 1.2, k) + b * noise3(P, .35, k + 1)
    def dark(P):  # sırt, kanadın üstü ve kuyrukların içi koyudur
        x, y, z = P[..., 0], np.abs(P[..., 1]), P[..., 2]
        edge = np.where(y > .72, np.where(x < X(-13.5), Z(1.37), np.where((x < X(-9.5)) & (y < 2.3), Z(2.05), Z(1.0) + np.clip(y - 2.95, 0, 9) * .108)), Z(1.55)) + wave(P, .07, .03, 21) * np.where(y > .72, .25, 1)
        return smooth(-.03, .03, z - edge) * smooth(-.05, .05, X(-1.0) + wave(P, .12, .04, 23) - x)
    solmus = lambda c_, k: tuple(k * v + .014 for v in c_)
    spec = {"color": LIGHT, "faded": solmus(LIGHT, 1.05), "waves": .35, "age": .62, "rough": .50, "camo": [(DARK, solmus(DARK, 1.16), dark)],
            "plumes": [((X(-.25), -.10, Z(.80)), (X(-3.2), -.2, Z(.95)), .10, .45, .80), ((X(-.3), .0, Z(1.0)), (X(-1.7), .0, Z(1.75)), .15, .40, .42)] + [((X(-12.9), s * 1.4, Z(2.0)), (X(-14.8), s * 2.2, Z(1.6)), .5, .7, .28) for s in (1, -1)] + [((X(-8.4), s * POD_Y, Z(.5)), (X(-9.7), s * POD_Y, Z(.9)), .12, .3, .45) for s in (1, -1)],
            "wear": [((X(-3.0), s * .6, Z(1.6)), .6, .5) for s in (1, -1)] + [((X(-7.4), s * 2.6, Z(.6)), .7, .5) for s in (1, -1)] + [((X(-8), s * 1.4, Z(1.2)), 1.0, .35) for s in (1, -1)]}
    return {"spec": spec, "draw": {"sol": sides, "sag": sides, "ust": top, "alt": bottom, "kanat_ust": planform(False), "kanat_alt": planform(True), "stab_ust": tailplane, "stab_alt": tailplane, "dik_sol": upright, "dik_sag": upright,
                                   "motor_sol": motors, "motor_sag": motors, "motor_ust": motor_top, "motor_alt": motor_top}}


def a10(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((3.0, -.60, 1.9), (6.0, .60, 3.9), (0, 0, 0), 1.0)], room(CANOPY))
    looks_more(LIGHT, (.55, .56, .54))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-4.80), 0, Z(2.42)))
    body, dome, skin = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    front = moved([(-1.79, 1.955), (-2.82, 2.095), (-2.60, 2.62), (-2.50, 2.57)])
    canopy(dome, [(rounded(front, [.03, .03, .03, .02]), "Root"), (moved([(-2.955, 2.09), (-3.3, 2.17), (-3.8, 2.345), (-4.25, 2.49), (-4.55, 2.565), (-4.62, 2.70), (-4.62, 3.3), (-2.56, 3.3), (-2.72, 2.72)]), "Canopy")], SILL, back=X(-2.85),
           rails=moved([(-3.0, 2.06), (-3.5, 2.14), (-4.0, 2.26), (-4.5, 2.36)]), front=[(X(-1.74), .145), (X(-1.74), -.145), (X(-2.60), -.21), (X(-2.60), .21)])
    gun()
    surfaces = wings()
    pods()
    engines()
    gear()
    stores()
    fittings(body, dome, skin)
    clips = {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip}
    done = lambda shape, folder, name: coat(folder, name, **coat_a10(body, *surfaces))
    return {"paint": done, "doors": [h.door for h in HATCHES], "clips": clips, "moves": lambda folder: write_moves(folder, clips)}


MODELS = {"A10_01": a10}
