# CH-47F Chinook'un dışı. x=0 iki rotorun ortasıdır, z=0 yer. Rotor çapı ve rotorların arası yayımlanan değerlerdir; gövde hatları Commons'taki
# görünüş çiziminden okundu (hata ~6 cm). Arka tekerleğin izi, küçük parçalar, yazılar ve numara göz kararıdır.
from govde_ortak import *  # noqa: F403

FRONT, BACK = (5.93, 0, 4.80), (-5.93, 0, 5.78)
BODY = [  # x, alt, üst, yarı en, en geniş yer, üst köşe, alt köşe, yatma
    (8.04, 1.93, 2.17, .13, 2.05, 2, 2, 0), (7.98, 1.80, 2.29, .36, 2.04, 2.1, 2.1, 0), (7.80, 1.645, 2.45, .63, 2.04, 2.3, 2.2, 0), (7.50, 1.50, 2.585, .87, 2.05, 2.6, 2.4, 0), (7.20, 1.385, 2.69, 1.02, 2.07, 3.2, 2.7, 0), (7.03, 1.33, 2.98, 1.08, 2.1, 3.7, 2.9, 0),
    (6.86, 1.285, 3.29, 1.13, 2.2, 3.7, 3.0, 0), (6.66, 1.24, 3.42, 1.165, 2.3, 3.5, 3.2, 0), (6.40, 1.195, 3.465, 1.185, 2.35, 3.3, 3.4, 0), (5.60, 1.14, 3.51, 1.20, 2.4, 3.2, 3.8, 0), (4.10, 1.06, 3.55, 1.20, 2.4, 3.2, 4, 0), (0, .80, 3.40, 1.20, 2.2, 3.2, 4, 0),
    (-3.1, .635, 3.27, 1.20, 2.0, 3.2, 4, 0), (-4.2, .60, 3.23, 1.20, 1.95, 3.2, 4, 0), (-5.1, .74, 3.20, 1.20, 2.0, 3.2, 4, 0), (-6.0, 1.01, 3.12, 1.17, 2.1, 3.1, 3.8, 0), (-6.9, 1.43, 2.98, 1.05, 2.3, 3, 3.4, 0), (-7.5, 1.86, 2.84, .84, 2.4, 2.8, 3, 0), (-7.85, 2.23, 2.68, .55, 2.45, 2.4, 2.4, 0), (-7.96, 2.36, 2.56, .30, 2.46, 2.1, 2.1, 0)]
NECK = [  # ön rotorun kulesi
    (6.76, 3.45, 4.12, .30, 3.8, 5, 2, 0), (6.71, 3.2, 4.33, .43, 3.6, 5, 2, 0), (6.55, 3.1, 4.45, .515, 3.5, 5, 2, 0), (5.95, 3.1, 4.60, .55, 3.5, 4.4, 2, .03), (5.2, 3.1, 4.47, .555, 3.5, 4.4, 2, .03), (4.5, 3.1, 4.24, .54, 3.5, 4.6, 2, .02), (4.18, 3.1, 4.12, .50, 3.5, 5, 2, 0), (4.10, 3.2, 4.02, .43, 3.6, 5, 2, 0)]
TOWER = [  # arka rotorun kulesi
    (-3.08, 3.1, 3.26, .05, 3.15, 2.2, 2, 0), (-3.22, 2.9, 3.58, .17, 3.1, 2.4, 2, 0), (-3.48, 2.8, 4.17, .29, 3.2, 2.7, 2, 0), (-3.75, 2.7, 4.68, .38, 3.3, 3.2, 2, 0), (-4.2, 2.6, 5.05, .47, 3.4, 4, 2, 0), (-4.9, 2.5, 5.26, .52, 3.4, 4.6, 2, 0), (-5.93, 2.5, 5.42, .535, 3.4, 4.8, 2, 0), (-6.8, 2.45, 5.33, .50, 3.4, 4.6, 2, 0),
    (-7.4, 2.45, 5.19, .40, 3.4, 4, 2, .05), (-7.64, 2.42, 5.10, .30, 3.3, 3.4, 2, .1), (-7.74, 2.40, 4.95, .22, 3.2, 3, 2, .1), (-7.86, 2.38, 4.1, .15, 3.0, 2.6, 2, 0), (-7.95, 2.36, 2.9, .07, 2.6, 2.2, 2, 0)]
POD = [  # yandaki yakıt bölmesi
    (4.19, 1.30, 1.72, .22, 1.5, 2.2, 2.6, 0, 1.18), (4.12, 1.12, 1.92, .44, 1.42, 2.3, 3.4, 0, 1.22), (3.92, .99, 2.03, .57, 1.35, 2.4, 4.6, 0, 1.26), (3.5, .915, 2.075, .63, 1.30, 2.5, 6, 0, 1.28), (0, .765, 1.90, .63, 1.13, 2.5, 6, 0, 1.28), (-3.6, .61, 1.74, .63, .98, 2.5, 6, 0, 1.28), (-4.25, .63, 1.715, .625, 1.0, 2.5, 6, 0, 1.28),
    (-4.7, .80, 1.67, .59, 1.08, 2.4, 5, 0, 1.26), (-5.0, .90, 1.53, .50, 1.14, 2.3, 4, 0, 1.24), (-5.2, 1.0, 1.33, .30, 1.17, 2.2, 3, 0, 1.2)]
PORTS = ((4.86, 2.50), (2.80, 2.41), (.73, 2.31), (-1.38, 2.21), (-3.44, 2.13))
ENGINE = Vector((0, 1.12, 3.24))

QUARTER = [rounded([(7.13, 1.77), (6.56, 1.74), (6.27, 2.37), (6.85, 2.40)], .05), rounded([(6.84, 2.49), (6.50, 2.47), (6.36, 2.80), (6.50, 3.05), (6.60, 3.05)], .04), rounded([(6.42, 2.46), (6.22, 2.45), (6.07, 2.80), (6.17, 3.02), (6.40, 3.03), (6.27, 2.80)], .03)]


def fuselage():
    body = Shell(BODY, 104, 0.075)
    panes = [opening("yan", o, .55, 1.5) for o in QUARTER]
    panes += [opening("yan", circle(x, z, .325, 36), .9, 1.5) for x, z in PORTS]
    panes += [opening("on", rounded([(-.175, 2.60), (.175, 2.60), (.175, 3.20), (-.175, 3.20)], .03), 6.7, 7.6, False),
              opening("on", rounded([(.235, 2.60), (.95, 2.50), (.96, 3.18), (.235, 3.20)], .03), 6.6, 7.6),
              opening("yan", rounded([(7.93, 2.0), (7.72, 1.75), (7.42, 1.60), (7.05, 2.42), (7.48, 2.33)], .06), .24, 1.5),
              opening("ust", rounded([(6.70, .56), (6.70, .98), (6.28, 1.0), (6.24, .58)], .04), 3.26, 3.6)]
    skin = cabin_shell(body, panes, -5.6, 7.86, .05, floor=1.55, coarse=2)
    neck, tower = Shell(NECK, 56, .06), Shell(TOWER, 56, .06)
    neck.solid("M_Boya")
    tower.solid("M_Boya")
    Shell(POD, 52, .10).solid("M_Boya", mirror=True)
    # Rotorları bağlayan milin tüneli
    ridge = Shell([(4.14, 3.40, 3.64, .27, 3.45, 4, 2, .1), (.5, 3.28, 3.52, .27, 3.33, 4, 2, .1), (-3.35, 3.14, 3.38, .27, 3.19, 4, 2, .1)], 32, .4)
    ridge.solid("M_Boya")
    return body, skin, neck.skin(), tower.skin()


def engines():
    c, ax = ENGINE, (1, 0, .02)
    how = dict(axis=ax, mirror=True)
    # Toz süzgeci: tel kafesli koni
    lathe([(.0, -3.60), (.10, -3.61), (.17, -3.66), (.20, -3.76), (.385, -4.31)], c, "M_MatSiyah", sides=40, **how)
    for k in range(20):
        a = 2 * math.pi * k / 20
        rod((-3.69, c.y + .185 * math.cos(a), c.z - .07 + .185 * math.sin(a)), (-4.31, c.y + .392 * math.cos(a), c.z - .085 + .392 * math.sin(a)), .008, "M_BoyaKoyu", sides=5, mirror=True)
    for x, r in ((-3.78, .213), (-3.95, .275), (-4.12, .335)):
        hoop([(r - .006, -.008), (r + .010, -.008), (r + .010, .008), (r - .006, .008)], (x, c.y, c.z + x * .02), "M_BoyaKoyu", axis=ax, sides=40, mirror=True)
    lathe([(.385, -4.29), (.415, -4.30), (.42, -4.33), (.42, -4.38), (.40, -4.41), (.375, -4.42)], c, "M_BoyaParca", sides=48, **how)
    lathe([(.375, -4.41), (.385, -4.7), (.375, -5.05), (.345, -5.4), (.305, -5.66), (.27, -5.68)], c, "M_Boya", sides=56, **how)
    lathe([(.265, -5.66), (.235, -5.72), (.235, -5.80), (.27, -6.20), (.285, -6.23), (.265, -6.235), (.215, -5.85), (.0, -5.84)], c, "M_EgzozMetal", sides=44, **how)
    lathe([(.06, -5.80), (.10, -5.95), (.05, -6.16), (0, -6.2)], c, "M_EgzozMetal", axis=ax, sides=20, mirror=True)
    # Kuleye bağlayan kanatçık, altındaki çalışma basamağı
    hull([(-4.45, .40, 3.10), (-4.45, .40, 3.36), (-5.55, .40, 3.10), (-5.55, .40, 3.32), (-4.50, 1.05, 3.0), (-4.50, 1.05, 3.25), (-5.50, 1.0, 3.02), (-5.50, 1.0, 3.25)], "M_Boya", sym=False, mirror=True, bevel=.03)
    hull([(-4.33, 1.08, 2.50), (-5.30, 1.08, 2.56), (-4.33, 1.30, 2.60), (-5.30, 1.28, 2.62), (-4.33, 1.36, 2.92), (-5.30, 1.30, 2.90), (-4.33, .95, 3.0), (-5.30, .95, 3.0)], "M_Boya", sym=False, mirror=True, bevel=.02)
    for x in (-4.60, -5.0):
        box(x - .15, x + .15, 1.24, 1.348, 2.68, 2.82, "M_MatSiyah", bevel=.03, mirror=True)
    # Kulenin arkasındaki yardımcı güç ünitesinin egzozu
    lathe([(.10, -.10), (.10, .06), (.085, .065), (.08, -.05), (0, -.05)], (-7.76, .12, 4.55), "M_EgzozMetal", axis=(-1, .15, .1), sides=22)


def gear():
    for s, side in ((1, "L"), (-1, "R")):
        bones["MainWheel_" + side], bones["AftWheel_" + side] = ("Root", (2.03, s * 1.54, .33)), ("Root", (-4.68, s * 1.60, .32))
    oleo((2.03, 1.54, 1.05), (2.03, 1.54, .36), .52, .065, .045, mirror=True)
    rod((2.03, 1.34, .33), (2.03, 1.74, .33), .035, "M_Celik", sides=14, mirror=True)
    lathe([(.07, -.09), (.08, -.05), (.08, .05), (.07, .09)], (2.03, 1.54, .33), "M_InisTakimi", axis=(0, 1, 0), sides=18, mirror=True)
    for s in (1, -1):
        sheet([(2.09, .64), (2.20, .56), (2.20, .47), (2.09, .40), (2.12, .52)], 1.54 * s - .012, 1.54 * s + .012, "y", "M_InisTakimi", bevel=.006)
    for y in (1.375, 1.705):
        aircraft_tyre(2.03, y, .33, .33, .20, .50, "MainWheel_L", mirror=True, out=1 if y > 1.5 else -1)
    # Arka teker: geriye kaçık çatal
    lathe([(.085, .62), (.085, .92)], (-4.52, 1.44, 0), "M_InisTakimi", sides=20, mirror=True)
    hull([(-4.44, 1.36, .66), (-4.60, 1.36, .66), (-4.44, 1.52, .66), (-4.60, 1.52, .66), (-4.44, 1.36, .56), (-4.60, 1.36, .56), (-4.44, 1.52, .56), (-4.60, 1.52, .56)], "M_InisTakimi", sym=False, mirror=True, bevel=.02)
    rod((-4.52, 1.44, .60), (-4.68, 1.44, .32), .05, "M_InisTakimi", sides=14, mirror=True)
    rod((-4.68, 1.42, .32), (-4.68, 1.68, .32), .035, "M_Celik", sides=14, mirror=True)
    oleo((-4.40, 1.44, .92), (-4.64, 1.46, .42), .5, .042, .028, mirror=True)
    aircraft_tyre(-4.68, 1.60, .32, .32, .21, .50, "AftWheel_L", mirror=True)


def rotor(name, at, way, phase):
    at = Vector(at)
    rotor_bones(at, name)
    spin = dict(bone=name)
    lathe([(.36, -.42), (.33, -.33), (.24, -.27), (.20, -.20)], at, "M_BoyaKoyu", sides=32)
    lathe([(.19, -.28), (.36, -.275), (.375, -.25), (.375, -.22), (.19, -.215)], at, "M_RotorGobek", sides=36, **spin)
    lathe([(.15, -.24), (.15, -.12), (.30, -.10), (.34, -.06), (.34, .06), (.30, .10), (.24, .11), (.22, .15), (.13, .17), (.12, .22), (0, .23)], at, "M_RotorGobek", sides=36, **spin)
    bolts([(at.x + .27 * math.cos(a), at.y + .27 * math.sin(a), at.z + .105) for a in (2 * math.pi * k / 18 for k in range(18))], r=.014, axis=(0, 0, 1), look="M_Civata", **spin)
    rows = [(1.42, .10, .10, .75), (1.62, .12, .14, .55), (1.95, .15, .30, .27), (2.35, .20, .612, .12), (2.6, .20, .612, .11), (4.5, .20, .612, .105), (6.5, .20, .612, .10), (8.3, .20, .612, .09), (9.02, .20, .612, .085), (9.10, .185, .605, .07), (9.144, .15, .59, .03)]
    for k, own, pal in main_blades(at, 3, rows, lambda r: 7 - 12 * r / 9.144, lambda r: .036 * r - .0108 * r * r, bone=name, way=way, phase=phase, hinge=.42, band=(8.50, 8.68)):
        box(.24, .46, -.13, .13, -.085, .085, "M_RotorGobek", bevel=.02, **own)
        lathe([(.05, -.15), (.06, -.13), (.06, .13), (.05, .15), (0, .155)], (.42, 0, 0), "M_Civata", sides=20, **own)
        lathe([(.10, 0), (.135, .02), (.145, .10), (.145, .40), (.12, .44), (.105, .50), (.105, .72)], (.46, 0, 0), "M_RotorGobek", axis=(1, 0, 0), sides=28, **pal)  # pal mili kovanı
        lathe([(.15, .12), (.155, .13), (.155, .17), (.15, .18)], (.46, 0, 0), "M_Celik", axis=(1, 0, 0), sides=28, **pal)
        box(1.14, 1.52, -.12, .12, -.075, .075, "M_RotorGobek", bevel=.018, **pal)
        lathe([(.045, -.12), (.055, -.10), (.055, .10), (.045, .12), (0, .125)], (1.30, 0, 0), "M_Civata", sides=18, **pal)  # dikey menteşe pimi
        for s in (1, -1):
            box(1.42, 1.62, s * .105 - .012, s * .105 + .012, -.06, .06, "M_Celik", bevel=.004, **pal)
        lathe([(.03, 0), (.055, .02), (.055, .30), (.03, .33), (.022, .52), (0, .52)], (.64, -.20, .02), "M_RotorGobek", axis=(1, .08, 0), sides=18, **pal)  # sönümleyici
        lathe([(.0565, .05), (.0565, .10)], (.64, -.20, .02), "M_Krom", axis=(1, .08, 0), sides=18, **pal)
        rod((.60, -.12, .02), (.66, -.22, .02), .03, "M_RotorGobek", sides=10, **pal)
        hull([(.62, .13, -.04), (.62, .13, .04), (.78, .13, -.04), (.78, .13, .04), (.50, .33, -.06), (.58, .33, -.06), (.50, .33, 0), (.58, .33, 0)], "M_RotorGobek", sym=False, bevel=.01, **pal)
        rod((.54, .32, -.04), (.33, .18, -.23), .019, "M_Celik", sides=10, **own)
        pipe(curve([(.10, .06, .19), (.32, .12, .20), (.60, .13, .15), (1.05, .12, .12), (1.45, .08, .10)]), .010, "M_Kablo", sides=6, **own)


def fittings(skin, neck, tower):
    side_lights(3.05, 1.905, 1.42)
    beacon((-7.05, 0, 5.29))
    tail_light((-7.86, 0, 4.10), .032)
    beacon((.55, 0, .845), up=-1)
    for x, y in ((6.0, .45), (6.0, -.45)):
        p = drape(skin, "alt", [(x, y)], 1, 0, closed=False)[0]
        search_light(p + Vector((0, 0, -.01)), (.35, 0, -.94), .10)
    blade_antenna(skin, "alt", 5.72, 0, 1, .34, .26)
    for x, y in ((3.9, .3), (-.8, 0), (-2.6, 0)):
        blade_antenna(skin, "alt", x, y, 1, .18, .16)
    blade_antenna(neck, "ust", 4.75, 0, 1, .28, .22)
    blade_antenna(tower, "ust", -4.65, 0, 1, .28, .22)
    for s in (1, -1):
        # Burundaki hız ölçüm boruları, telsiz çubuğu, ikaz algılayıcıları
        p = drape(skin, "yan", [(7.32, 2.42)], s, 0, closed=False)[0]
        pipe([p, p + Vector((.02, s * .10, .02)), p + Vector((.10, s * .13, .02))], .014, "M_BoyaParca", sides=8)
        lathe([(.016, 0), (.015, .30), (.008, .36), (0, .36)], p + Vector((.10, s * .13, .02)), "M_Celik", axis=(1, 0, 0), sides=10)
        for q, n in ((Vector((7.42, s * .84, 1.86)), (.8, s * .6, 0)), (Vector((-7.62, s * .72, 2.35)), (-.7, s * .7, 0))):
            lathe([(.075, -.06), (.075, .05), (.055, .065), (0, .065)], q, "M_BoyaParca", axis=n, sides=18)
            lathe([(.042, .06), (.028, .078), (0, .082)], q, "M_KameraCam", axis=n, sides=14)
        # Ön kulenin yanındaki tırmanma basamakları ve tutamaklar
        for z in (3.72, 4.02):
            patch(neck, "yan", rect(6.18, 6.38, z - .05, z + .05, .02), "M_MatSiyah", s, .006)
        for z in (2.15, 2.62):
            handle(skin, "yan", (5.62, z), (5.62, z + .30), s, .010, .05, "M_BoyaKoyu")
        louvres(neck, "yan", 5.55, 4.95, 3.82, 4.12, 7, s)
        louvres(tower, "yan", -5.45, -6.35, 4.55, 4.95, 9, s)
        louvres(tower, "yan", -6.6, -7.0, 3.3, 3.9, 12, s)
        wiper(skin, (.55, 2.50), (.62, 2.82), (.42, 2.62), (.80, 3.12), s)
        wiper(skin, (.06, 2.56), (.02, 2.80), (-.10, 2.66), (.12, 3.08), s) if s > 0 else None
        # Telsiz teli: gövdenin yanında, ayaklar üstünde
        posts = drape(skin, "yan", [(x, 3.13 - .035 * (3.4 - x)) for x in (3.4, 1.6, -.2, -2.0, -3.3)], s, .09, closed=False, step=9)
        if s > 0:
            pipe(posts, .009, "M_BoyaParca", sides=6)
            for q in posts:
                rod(q + Vector((0, -.10, -.01)), q, .011, "M_BoyaParca", sides=6)
        # Aldatıcı atıcılar
        q = drape(skin, "yan", [(-6.35, 2.35)], s, 0, closed=False)[0]
        box(q.x - .20, q.x + .20, q.y - .06, q.y + .06, q.z - .14, q.z + .14, "M_BoyaParca", bevel=.012)
        for i in range(6):
            for j in range(5):
                box(q.x - .175 + i * .06, q.x - .130 + i * .06, q.y + s * .058 - .004, q.y + s * .058 + .004, q.z - .12 + j * .05, q.z - .080 + j * .05, "M_MatSiyah")
    for y in (.205, -.205):
        bead(drape(skin, "on", [(abs(y), 2.52), (abs(y), 3.24)], 1 if y > 0 else -1, .003, closed=False), .013, "M_BoyaParca", sides=5)
    # Burundaki kamera küresi, yük kancaları
    p = drape(skin, "alt", [(7.45, 0)], 1, 0, closed=False)[0]
    turret(p.x, 0, p.z - .04, .15, .20)
    for x in (3.0, 0, -3.3):
        q = drape(skin, "alt", [(x, 0)], 1, 0, closed=False)[0]
        sheet([(x + .10, q.z + .02), (x - .10, q.z + .02), (x - .06, q.z - .10), (x + .06, q.z - .10)], -.05, .05, "y", "M_BoyaKoyu", bevel=.01)
        pipe(curve([(x, 0, q.z - .08), (x + .07, 0, q.z - .14), (x + .06, 0, q.z - .22), (x - .02, 0, q.z - .24), (x - .06, 0, q.z - .20)]), .022, "M_Celik", sides=10)
    # Kurtarma vinci sağ kapının üstünde
    q = drape(skin, "yan", [(5.05, 3.22)], -1, 0, closed=False)[0]
    rod(q + Vector((0, .15, 0)), q + Vector((0, -.30, .06)), .045, "M_BoyaParca", sides=14)
    lathe([(.0, -.14), (.09, -.13), (.10, -.08), (.10, .08), (.09, .13), (0, .14)], q + Vector((0, -.34, .05)), "M_BoyaParca", axis=(1, 0, 0), sides=22)


def ch47f(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_05", "Helikopter_05.blend")
    front = Shell(BODY, 104, .075)
    interior(source, [((4.55, -1.0, 1.05), (6.45, 1.0, 2.95), (.72, 0, .42), .98)], front)
    looks(GREEN)
    body, skin, neck, tower = fuselage()
    engines()
    gear()
    rotor("RotorF", FRONT, 1, math.radians(20))
    rotor("RotorB", BACK, -1, math.radians(40))
    fittings(skin, neck, tower)
    return {"paint": lambda shape, folder, name: coat(body, folder, name)}


def coat(body, folder, name):
    g = Lines(body)
    neck, tower = Lines(Shell(NECK, 72)), Lines(Shell(TOWER, 72))
    ribs = [x for x in np.arange(5.55, -7.3, -.508)]

    def sides(c, s):
        g.frames(c, ribs, .04, .93, seam=4)
        g.stringers(c, 6.1, -6.9, (.10, .20, .33, .46, .74, .86), seams=(.50, .90))
        for o in QUARTER + [circle(x, z, .325) for x, z in PORTS]:
            framed(c, [o], .06, .042)
        for x, z in PORTS:
            c.groove(circle(x, z, .40, 40), .004, 1.6, True)
        door(c, rounded([(5.36, 2.07), (4.32, 2.03), (4.30, 2.92), (5.32, 2.96)], .10), .9, .006, 2.4)  # kaçış kapağı
        if s == 0:
            door(c, rounded([(5.42, 1.22), (4.28, 1.17), (4.26, 3.05), (5.38, 3.10)], .10), 1.2)
        door(c, rounded([(6.93, 1.62), (6.45, 1.58), (6.0, 2.44), (5.98, 2.90), (6.10, 3.12), (6.68, 3.14), (6.98, 2.44)], .06), .8, .005, 1.8)
        # Burun kapağı
        c.groove([(7.30, 1.45), (7.16, 2.0), (7.24, 2.68)], .005, 2.0)
        # Yakıt bölmesi: üç parça, kapaklar
        for x in (2.45, -.2, -2.85):
            c.groove([(x + .05, .70), (x, 2.02)], .006, 2.2)
            c.rivets([(x + .08, .72), (x + .03, 2.0)], .034)
            c.rivets([(x + .02, .72), (x - .03, 2.0)], .034)
        c.rivets([(3.9, 1.93), (-4.7, 1.60)], .034)
        c.rivets([(3.9, 1.10), (-4.2, .74)], .034)
        c.groove([(4.0, 1.98), (-4.8, 1.64)], .004, 1.6)
        for x, z, w, h in ((3.35, 1.55, .42, .34), (1.5, 1.42, .30, .24), (.55, 1.40, .30, .24), (-1.3, 1.32, .30, .24), (-2.2, 1.28, .30, .24), (-3.6, 1.20, .60, .50), (-4.45, 1.25, .34, .40), (5.6, 1.45, .32, .24), (-6.9, 2.4, .26, .22), (3.8, 2.65, .26, .20), (1.75, 2.75, .26, .20)):
            hatch(c, x, z, w, h)
        for x, z in ((1.95, 1.62), (-.75, 1.50), (-2.55, 1.42)):
            port(c, x, z, .055)
        # Kuleler
        for x in (6.05, 5.65, 4.60):
            c.groove([(x, 3.52), (x, neck.level(x, .97))], .005, 2.0)
            c.rivets([(x - .025, 3.52), (x - .025, neck.level(x, .97))], .032)
        c.groove([(6.70, 3.72), (4.12, 3.62)], .005, 2.0)
        c.rivets([(6.70, 3.76), (4.12, 3.66)], .032)
        door(c, rect(4.70, 5.55, 3.74, 4.22, .04), .9, .005, 2.0)
        for x in (-4.22, -5.1, -5.9, -6.6, -7.1):
            c.groove([(x, 2.95), (x - .03, tower.level(x, .97))], .005, 2.0)
            c.rivets([(x - .03, 2.95), (x - .06, tower.level(x, .97))], .032)
        for z in (3.62, 4.04, 4.48):
            c.groove([(-3.5 - .3 * (z - 3.6), z), (-7.72, z - .05)], .005, 1.8)
            c.rivets([(-3.5 - .3 * (z - 3.6), z + .03), (-7.72, z - .02)], .032)
        for x, z, w, h in ((-4.75, 4.26, .44, .26), (-5.5, 4.26, .44, .26), (-6.35, 4.26, .38, .26), (-7.4, 3.8, .3, .4)):
            hatch(c, x, z, w, h)
        # Motor kaportası
        for x in (-4.72, -5.35):
            c.groove([(x, 2.84), (x, 3.58)], .005, 2.2)
            c.rivets([(x - .025, 2.84), (x - .025, 3.58)], .032)
        c.groove([(-4.42, 3.23), (-5.64, 3.20)], .005, 2.0)
        for x in (-4.60, -4.95, -5.25):
            c.fill(rect(x - .05, x + .05, 3.205, 3.245, .008), (.05, .05, .045), .8)
        # Arka rampa
        c.groove([(-5.47, .84), (-5.48, 1.12), (-6.72, 1.60), (-7.88, 2.24)], .008, 2.8)
        c.groove([(-6.72, 1.60), (-6.80, 1.36)], .006, 2.2)
        c.rivets([(-5.52, 1.17), (-6.72, 1.65), (-7.80, 2.25)], .032)
        # Yazılar ve işaretler
        c.text("KARA KUVVETLERİ", -.45, 2.80, .20, BLACK, .80, 1.05)
        c.text("20147", -5.95, 3.70, .24, BLACK, .82)
        flag(c, -4.88, 4.74, .36, RED, WHITE)
        roundel(c, -5.62, 2.36, .22, RED, WHITE)
        for words, x, z, size, ink in (("KURTARMA", 4.84, 3.00, .035, AMBER), ("ACİL ÇIKIŞ", 4.84, 2.04, .035, AMBER), ("YAKIT JP-8", 1.95, 1.72, .024, WHITE), ("YAKIT JP-8", -.75, 1.60, .024, WHITE), ("BASMAYIN", -5.0, 3.46, .035, WHITE), ("TOPRAKLAMA", 3.8, 1.35, .018, WHITE), ("KALDIRMA NOKTASI", -4.9, 1.95, .020, BLACK), ("DİKKAT: ARKA ROTOR", -7.0, 2.72, .035, (.40, .03, .02))):
            c.text(words, x, z, size, ink, .75)
        for x, z in ((4.05, 2.55), (-4.2, 2.42), (-7.35, 4.5)):
            c.fill(rect(x - .03, x + .03, z - .20, z + .20, .008), (.30, .36, .17), .85)
        return g.tones(ribs[::4] + [-7.3], (0, .46, .74, 1), 47) + [(rect(-5.1, -4.22, 3.62, 4.48, .01), 1.06), (rect(-6.6, -5.9, 3.62, 4.48, .01), .95), (rect(-.2, 2.45, .7, 2.0, .01), 1.05), (rect(-2.85, -.2, .7, 2.0, .01), .96)]

    def top(c, s):
        for x in np.arange(3.9, -7.0, -.508):
            c.rivets([(x, -1.15), (x, 1.15)], .030)
        for y in (.32, .62, .92):
            for k in (1, -1):
                c.rivets([(6.2, k * y), (-7.0, k * y)], .030)
        for k in (1, -1):
            c.groove([(4.1, k * .30), (-3.2, k * .30)], .005, 2.0)
            c.fill([(3.9, k * .36), (-3.0, k * .36), (-3.0, k * .82), (3.9, k * .82)], (.018, .018, .018), .55, .004)
            c.rivets([(3.9, k * 1.60), (-4.8, k * 1.60)], .034)
        for x in np.arange(3.6, -3.2, -.85):
            c.groove([(x, -.28), (x, .28)], .005, 2.0)
        for x in (6.05, 5.2, -4.3, -5.1, -6.7):
            c.groove([(x, -.5), (x, .5)], .005, 2.0)
        for x in (1.95, -.75, -2.55):
            port(c, x, 1.52, .06)
            port(c, x, -1.52, .06)
        for y in (.60, -.60):
            c.text("BASMAYIN", 4.02, y, .05, BLACK, .7)

    def bottom(c, s):
        for x in np.arange(6.6, -7.2, -.508):
            c.rivets([(x, -1.1), (x, 1.1)], .032)
        for y in (-.9, -.45, 0, .45, .9):
            c.rivets([(6.6, y), (-5.3, y)], .032)
        for x in (4.1, 2.0, 0, -2.0, -4.2):
            c.groove([(x, -1.15), (x, 1.15)], .0035, 1.5)
        c.groove([(-5.47, -1.0), (-5.47, 1.0)], .010, 3.0)
        c.groove([(-6.76, -1.0), (-6.76, 1.0)], .007, 2.4)
        o = rect(-.65, .65, -.45, .45, .06)
        c.plate(o, 1.0)
        c.groove(o, .007, 2.4, True)
        for x0, x1, y0, y1 in ((5.4, 4.9, -.4, .4), (3.6, 3.2, -.3, .3), (-1.6, -2.1, -.35, .35), (-3.6, -4.0, -.3, .3)):
            o = rect(x1, x0, y0, y1)
            c.plate(o, .9)
            c.groove(o, .005, 1.8, True)

    def nose(c, s):
        c.rivets([(-.95, 2.40), (0, 2.46), (.95, 2.40)], .034)
        o = rounded([(-.24, 1.75), (.24, 1.75), (.24, 2.32), (-.24, 2.32)], .05)
        door(c, o, .9, .005, 2.0)
        for k in (1, -1):
            c.fill(rounded([(k * .22, 3.55), (k * .30, 3.55), (k * .30, 3.95), (k * .22, 3.95)][::k], .02), (.015, .015, .015), .85)
            c.groove([(k * .40, 3.5), (k * .40, 4.3)], .005, 1.8)
        c.groove([(0, 3.5), (0, 4.36)], .005, 2.0)
        c.text("147", 0, 2.36, .10, BLACK, .8)

    spec = {"color": GREEN, "faded": (0.092, 0.095, 0.064), "waves": .9,
            "plumes": [((-6.15, s * 1.12, 3.15), (-8.4, s * .55, 3.0), .30, .62, .85) for s in (1, -1)] + [((-6.0, s * 1.1, 3.2), (-8.0, s * .3, 4.3), .35, .7, .45) for s in (1, -1)] + [((-7.7, .1, 4.55), (-8.3, .2, 4.5), .15, .3, .7), ((5.8, 0, 1.1), (3.8, 0, 1.05), .3, .5, .3)],
            "wear": [((4.8, -1.2, 1.4), .55, .8), ((6.4, 1.1, 1.8), .35, .6), ((6.4, -1.1, 1.8), .35, .6), ((-5.8, 0, 1.0), .9, .6)] + [((x, s * 1.7, 1.8), .5, .55) for s in (1, -1) for x in (3.4, 1.9, -.7)] + [((-4.4, s * 1.12, 3.3), .35, .6) for s in (1, -1)]}
    whole, span = (-8.0, 8.08), (.53, 5.46)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), whole, (-1.95, 1.95), False, top), ("alt", "alt", (0, 1), whole, (-1.95, 1.95), False, bottom),
                                 ("on", "on", (1, 2), (-1.95, 1.95), (.53, 4.66), False, nose)], spec, 47)


MODELS = {"CH47F_01": ch47f}
