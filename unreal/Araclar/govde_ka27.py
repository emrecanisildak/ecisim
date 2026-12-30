# Ka-27'nin dışı. Boy, rotor çapı, iki rotorun arası, dingil açıklığı ve izi Ka-32 için yayımlanan değerlerdir; gövde hatları Commons'taki üç görünüş
# çiziminden okundu (hata ~5 cm). Çizimde rotorların arası 1,85 m'dir, burada yayımlanan 1,40 m kullanıldı. Küçük parçalar, yazılar ve numara göz kararıdır.
from govde_ortak import *  # noqa: F403

LOWER, UPPER = Vector((0, 0, 3.86)), Vector((0, 0, 5.26))
GREY, LIGHT, DEEP = (0.150, 0.172, 0.190), (0.235, 0.262, 0.282), (0.020, 0.024, 0.030)
BODY = [  # x, alt, üst, yarı en, en geniş yer, üst köşe, alt köşe, yatma
    (4.11, 1.20, 1.60, .16, 1.38, 2, 2, 0), (4.05, 1.02, 1.77, .40, 1.38, 2.2, 2.2, 0), (3.93, .865, 1.96, .60, 1.38, 2.5, 2.5, 0), (3.75, .75, 2.15, .735, 1.40, 2.9, 2.9, 0), (3.5, .67, 2.355, .82, 1.45, 3.3, 3.3, 0), (3.25, .63, 2.51, .86, 1.5, 3.6, 3.7, 0), (3.0, .61, 2.555, .875, 1.5, 3.8, 4.1, 0),
    (2.5, .605, 2.60, .88, 1.5, 4, 4.4, 0), (2.0, .605, 2.62, .88, 1.5, 4, 4.4, 0), (0, .62, 2.56, .88, 1.5, 4, 4.4, 0), (-1.5, .635, 2.50, .88, 1.5, 4, 4.4, 0), (-2.6, .64, 2.46, .80, 1.52, 3.7, 4, 0), (-3.05, .67, 2.45, .72, 1.6, 3.4, 3.6, 0), (-3.4, .90, 2.45, .64, 1.7, 3.2, 3.4, 0),
    (-3.75, 1.10, 2.45, .56, 1.78, 3, 3.2, 0), (-4.5, 1.37, 2.44, .42, 1.9, 2.8, 2.8, 0), (-5.2, 1.60, 2.43, .30, 2.0, 2.6, 2.6, 0), (-5.62, 1.74, 2.40, .22, 2.05, 2.4, 2.4, 0), (-5.80, 1.88, 2.30, .10, 2.1, 2, 2, 0)]
DECK = [(2.27, 2.40, 3.06, .70, 2.86, 2.7, 2, 0), (2.18, 2.38, 3.13, .755, 2.88, 2.7, 2, 0), (1.6, 2.36, 3.24, .78, 2.9, 2.6, 2, 0), (.8, 2.34, 3.325, .79, 2.9, 2.5, 2, 0), (-.7, 2.32, 3.34, .80, 2.88, 2.5, 2, 0), (-1.5, 2.30, 3.27, .785, 2.84, 2.5, 2, 0), (-2.3, 2.28, 3.14, .73, 2.78, 2.5, 2, 0),
        (-2.9, 2.28, 2.96, .61, 2.68, 2.4, 2, 0), (-3.35, 2.28, 2.74, .45, 2.56, 2.3, 2, 0), (-3.72, 2.3, 2.50, .20, 2.42, 2.1, 2, 0)]
TANK = [(1.16, 1.60, 2.14, .03, 1.87, 3, 3, 0, .90), (1.08, 1.50, 2.25, .13, 1.87, 4, 4, 0, .90), (.90, 1.455, 2.30, .20, 1.87, 5, 5, 0, .90), (-.35, 1.455, 2.30, .20, 1.87, 5, 5, 0, .90), (-.50, 1.50, 2.25, .13, 1.87, 4, 4, 0, .90), (-.58, 1.60, 2.14, .03, 1.87, 3, 3, 0, .90)]
DOOR = rounded([(3.24, 1.76), (2.48, 1.70), (2.48, 2.34), (2.76, 2.35), (2.95, 2.20)], [.09, .05, .05, .06, .06])


def fuselage():
    body = Shell(BODY, 100, .075)
    panes = [opening("yan", DOOR, .58, 1.3), opening("yan", rounded([(1.54, 1.99), (1.14, 1.99), (1.14, 2.28), (1.54, 2.28)], .07), .7, 1.3), opening("yan", rounded([(-1.57, 2.0), (-1.98, 2.0), (-1.98, 2.29), (-1.57, 2.29)], .07), .7, 1.3)]
    panes += [opening("on", rounded([(.040, 1.80), (.48, 1.80), (.72, 1.77), (.755, 2.02), (.70, 2.26), (.50, 2.40), (.040, 2.44)], [.03, .05, .06, .1, .1, .1, .03]), 3.31, 4.2),
              opening("on", rounded([(.45, 1.14), (.60, 1.16), (.70, 1.28), (.735, 1.52), (.69, 1.66), (.45, 1.69)], [.04, .06, .06, .06, .06, .04]), 3.31, 4.2)]
    skin = cabin_shell(body, panes, -2.4, 3.96, .05, floor=.92)
    deck = Shell(DECK, 68, .07)
    deck.solid("M_Boya")
    Shell(TANK, 40, .10).solid("M_Boya", mirror=True)
    tree = deck.skin()
    # Motorların ağızları: şişkin dudak, karanlık boşluk, ortada koni
    for s in (1, -1):
        c, ax = (2.24, s * .40, 2.80), (1, 0, .03)
        hoop([(.205, .0), (.215, .10), (.235, .135), (.262, .13), (.285, .09), (.295, .0), (.295, -.12), (.205, -.12)], c, "M_Boya", axis=ax, sides=44)
        lathe([(.21, .03), (0, .025)], c, "M_MotorIc", axis=ax, sides=36)
        lathe([(.095, .02), (.09, .09), (.055, .15), (0, .17)], c, "M_BoyaKoyu", axis=ax, sides=28)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            rod((2.30, c[1] + .08 * math.cos(a), c[2] + .08 * math.sin(a)), (2.30, c[1] + .21 * math.cos(a), c[2] + .21 * math.sin(a)), .010, "M_BoyaKoyu", sides=6)
        # Egzoz: yandan dışa bakan kısa oval boru
        at, ax = (.30, s * .74, 2.92), (-.22, s * 1, .05)
        lathe([(.235, -.10), (.245, .05), (.262, .21), (.268, .235), (.25, .24), (.232, .15), (0, .14)], at, "M_EgzozMetal", axis=ax, sides=44)
        hoop([(.25, -.05), (.30, -.05), (.305, .02), (.285, .06), (.255, .05)], at, "M_BoyaParca", axis=ax, sides=44)
        patch(tree, "yan", rect(-1.98, -1.70, 2.72, 2.98, .03), "M_MatSiyah", s, .022)
    # Karın kaplaması, sonar yuvası, burun altındaki radar kubbesi
    hull([(1.80, .50, .62), (1.70, .46, .50), (-2.62, .46, .50), (-2.80, .50, .62), (1.80, .62, .64), (-2.8, .62, .64)], "M_Boya", bevel=.03)
    Shell([(-2.95, .60, .80, .10, .7, 2, 2, 0), (-3.05, .56, 1.0, .34, .8, 2.6, 2.6, 0), (-3.35, .62, 1.10, .38, .85, 3, 3, 0), (-3.60, .76, 1.14, .32, .95, 2.6, 2.6, 0), (-3.74, .95, 1.15, .14, 1.05, 2, 2, 0)], 36, .1).solid("M_Boya")
    lathe([(0, .385), (.30, .39), (.50, .415), (.605, .47), (.635, .54), (.62, .62), (.58, .70)], (2.98, 0, 0), "M_BoyaKoyu", sides=52)
    return body, skin, tree


def tail():
    o = wing([((-5.62 - .02 * abs(y), y, 2.24), (-6.78, y, 2.24), .115, (0, 0, -1)) for y in (-1.48, -.8, 0, .8, 1.48)], "M_Boya", points=16, close=.015)
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = 1
    for side, s in (("L", 1), ("R", -1)):  # uçlardaki dik kuyruklar, önleri içe dönük
        turn = Matrix.Translation((-6.2, s * 1.52, 0)) @ Matrix.Rotation(-s * math.radians(6), 4, "Z") @ Matrix.Translation((6.2, 0, 0))
        rows = [(1.245, -5.62, -5.92, .06), (1.30, -5.47, -6.15, .10), (1.42, -5.395, -6.56, .12), (1.56, -5.37, -6.92, .125), (1.75, -5.37, -7.10, .125), (2.1, -5.385, -7.135, .125), (2.6, -5.41, -7.06, .125), (2.92, -5.43, -6.99, .12), (3.05, -5.455, -6.88, .115), (3.17, -5.52, -6.48, .11), (3.245, -5.64, -6.12, .08), (3.265, -5.76, -5.98, .04)]
        o = wing([(turn @ Vector((a, 0, z)), turn @ Vector((b, 0, z)), t, turn.to_3x3() @ Vector((0, 1, 0))) for z, a, b, t in rows], "M_Boya", points=18, close=.012)
        mark = o.data.attributes.new("ada", "INT", "FACE")
        for a in mark.data:
            a.value = 3
        for z in (1.89, 2.70):  # menteşe gövdeleri
            q = turn @ Vector((-6.30, 0, z))
            lathe([(0, .16), (.03, .10), (.036, -.02), (.02, -.16), (0, -.18)], q + Vector((0, s * .085, 0)), "M_BoyaParca", axis=(1, 0, 0), sides=14)
    for s in (1, -1):
        rod((-5.15, s * .26, 1.72), (-6.0, s * 1.44, 1.72), .024, "M_BoyaParca", sides=10)


def gear():
    # Burun tekerlekleri kendi çevresinde döner
    for s, side in ((1, "L"), (-1, "R")):
        bones["NoseWheel_" + side], bones["MainWheel_" + side] = ("Root", (1.96, s * .68, .18)), ("Root", (-1.05, s * 1.75, .30))
    oleo((2.10, .68, .72), (2.14, .68, .34), .5, .045, .030, mirror=True)
    for k in (.60, .76):
        sheet([(2.18, .40), (2.08, .40), (1.93, .20), (1.95, .15), (2.0, .16)], k - .010, k + .010, "y", "M_InisTakimi", mirror=True, bevel=.004)
    box(2.06, 2.20, .59, .77, .36, .42, "M_InisTakimi", bevel=.012, mirror=True)
    rod((1.96, .58, .18), (1.96, .78, .18), .018, "M_Celik", sides=10, mirror=True)
    aircraft_tyre(1.96, .68, .18, .18, .12, .50, "NoseWheel_L", mirror=True)
    # Ana takım: üstte eğik amortisör kolu, altta üçgen salıncak
    box(-.74, -.58, .80, .96, 2.30, 2.44, "M_InisTakimi", bevel=.015, mirror=True)
    oleo((-.66, .90, 2.40), (-.98, 1.70, 1.42), .45, .062, .044, mirror=True)
    lathe([(.055, -.10), (.085, -.08), (.09, .06), (.06, .10)], (-1.0, 1.70, 1.40), "M_InisTakimi", sides=20, mirror=True)
    rod((-1.0, 1.70, 1.40), (-1.05, 1.70, .70), .040, "M_InisTakimi", sides=16, mirror=True)
    hull([(-.99, 1.62, .74), (-1.11, 1.62, .74), (-.99, 1.78, .74), (-1.11, 1.78, .74), (-.99, 1.62, .66), (-1.11, 1.62, .66), (-.99, 1.78, .66), (-1.11, 1.78, .66)], "M_InisTakimi", sym=False, mirror=True, bevel=.015)
    pipe(curve([(-1.05, 1.62, .70), (-1.05, 1.57, .60), (-1.05, 1.57, .40), (-1.05, 1.60, .30)]), .032, "M_InisTakimi", sides=12, mirror=True)
    rod((-1.05, 1.58, .30), (-1.05, 1.80, .30), .028, "M_Celik", sides=12, mirror=True)
    for x in (-.52, -1.50):
        rod((x, .84, 1.20), (-1.0, 1.66, 1.34), .030, "M_InisTakimi", sides=12, mirror=True)
        rod((x, .80, .74), (-1.04, 1.66, .78), .026, "M_InisTakimi", sides=12, mirror=True)
        box(x - .06, x + .06, .80, .90, 1.12, 1.28, "M_InisTakimi", bevel=.012, mirror=True)
    pipe(curve([(-1.0, 1.66, 1.30), (-1.1, 1.62, 1.0), (-1.1, 1.60, .5)]), .008, "M_Kablo", sides=5, mirror=True)
    aircraft_tyre(-1.05, 1.75, .30, .30, .20, .50, "MainWheel_L", mirror=True)


def rotors():
    lathe([(.36, 3.30), (.30, 3.38), (.21, 3.44), (.19, 3.50)], (0, 0, 0), "M_BoyaKoyu", sides=36)
    lathe([(.17, 3.48), (.33, 3.485), (.35, 3.51), (.35, 3.54), (.17, 3.545)], (0, 0, 0), "M_RotorGobek", sides=36)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .4
        rod((.40 * math.cos(a), .40 * math.sin(a), 3.28), (.33 * math.cos(a), .33 * math.sin(a), 3.51), .018, "M_Celik", sides=8)
    rows = [(1.12, .05, .05, .70), (1.35, .07, .10, .40), (1.65, .10, .24, .20), (2.0, .13, .35, .125), (3.5, .13, .35, .115), (6.0, .13, .35, .10), (7.3, .13, .35, .095), (7.80, .10, .35, .08), (7.93, .05, .34, .05), (7.95, .02, .33, .03)]
    drop = lambda r: .030 * r - .0100 * r * r
    for name, at, way, phase in (("RotorA", LOWER, 1, 0.0), ("RotorB", UPPER, -1, math.radians(60))):
        rotor_bones(at, name)
        spin = dict(bone=name)
        lathe([(.14, -.20), (.14, -.13), (.27, -.12), (.32, -.08), (.32, .08), (.27, .12), (.16, .13), (.15, .18)] + ([(.12, .24), (0, .25)] if name == "RotorB" else []), at, "M_RotorGobek", sides=36, **spin)
        bolts([(at.x + .24 * math.cos(a), at.y + .24 * math.sin(a), at.z + .118) for a in (2 * math.pi * k / 14 for k in range(14))], r=.013, axis=(0, 0, 1), look="M_Civata", **spin)
        for k, own, pal in main_blades(at, 3, rows, lambda r: 6 - 7 * r / 7.95, drop, bone=name, way=way, phase=phase, hinge=.42, band=(7.05, 7.30)):
            box(.22, .46, -.12, .12, -.08, .08, "M_RotorGobek", bevel=.02, **own)
            lathe([(.05, -.14), (.055, -.12), (.055, .12), (.05, .14), (0, .145)], (.42, 0, 0), "M_Civata", sides=18, **own)
            lathe([(.09, 0), (.12, .02), (.125, .30), (.10, .36), (.085, .46), (.085, .74)], (.44, 0, 0), "M_RotorGobek", axis=(1, 0, 0), sides=26, **pal)
            for x in (.62, .70):
                lathe([(.124, x - .44), (.135, x - .435), (.135, x - .405), (.124, x - .40)], (.44, 0, 0), "M_Celik", axis=(1, 0, 0), sides=26, **pal)
            box(1.06, 1.30, -.075, .075, -.06, .06, "M_RotorGobek", bevel=.014, **pal)
            for x in (1.13, 1.24):
                lathe([(.022, -.085), (.022, .085), (.013, .092), (0, .092)], (x, 0, 0), "M_Civata", sides=10, **pal)
            lathe([(.03, 0), (.048, .02), (.048, .24), (.024, .26), (.018, .40), (0, .40)], (.52, -.18, .02), "M_RotorGobek", axis=(1, .10, 0), sides=16, **pal)
            hull([(.54, .11, -.03), (.54, .11, .03), (.70, .11, -.03), (.70, .11, .03), (.44, .28, -.03), (.51, .28, -.03), (.44, .28, .02), (.51, .28, .02)], "M_RotorGobek", sym=False, bevel=.008, **pal)
            rod((.475, .27, -.02), (.31, .16, -.28 if name == "RotorB" else -.33), .015, "M_Celik", sides=8, **own)
    # İki rotorun arasındaki mil, dönen tablalar ve dik çubuklar (alt rotorla döner)
    spin = dict(bone="RotorA")
    lathe([(.105, 3.98), (.105, 4.28), (.14, 4.30), (.14, 4.42), (.105, 4.44), (.105, 4.52)], (0, 0, 0), "M_RotorGobek", sides=28, **spin)
    lathe([(.10, 4.50), (.30, 4.505), (.31, 4.53), (.31, 4.56), (.10, 4.565)], (0, 0, 0), "M_RotorGobek", sides=36, **spin)
    spin = dict(bone="RotorB")
    lathe([(.17, 4.58), (.19, 4.62), (.17, 4.68), (.09, 4.70), (.09, 5.08)], (0, 0, 0), "M_RotorGobek", sides=28, **spin)
    lathe([(.10, 4.90), (.31, 4.905), (.33, 4.93), (.33, 4.965), (.10, 4.97)], (0, 0, 0), "M_RotorGobek", sides=36, **spin)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .3
        rod((.28 * math.cos(a), .28 * math.sin(a), 3.55), (.27 * math.cos(a), .27 * math.sin(a), 4.52), .015, "M_Celik", sides=8, bone="RotorA")
        rod((.16 * math.cos(a), .16 * math.sin(a), 4.62), (.25 * math.cos(a), .25 * math.sin(a), 4.92), .014, "M_Celik", sides=8, bone="RotorB")


def fittings(skin, deck):
    for look, s in (("M_KirmiziIsik", 1), ("M_YesilIsik", -1)):
        lathe([(0, .060), (.026, .055), (.038, .02), (.040, 0), (0, 0)], (.62, s * 1.10, 1.87), look, axis=(0, s, 0), sides=16)
    beacon((-2.5, 0, 3.10), r=.036)
    tail_light((-5.79, 0, 2.09), .030)
    beacon((-.4, 0, .50), up=-1, r=.034)
    for y in (.30, -.30):
        p = drape(skin, "alt", [(3.72, y)], 1, 0, closed=False)[0]
        search_light(p + Vector((.02, 0, -.01)), (.75, 0, -.66), .085)
    turret(3.86, 0, .80, .11, .15)
    blade_antenna(skin, "ust", -4.85, 0, 1, .30, .16)
    blade_antenna(deck, "ust", -3.0, 0, 1, .20, .16)
    hull([(-4.02, .06, 2.42), (-4.32, .03, 2.42), (-4.03, .05, 2.54), (-4.12, .04, 2.55)], "M_BoyaParca", bevel=.01)
    hull([(-2.32, .16, 3.12), (-2.70, .14, 3.02), (-2.38, .12, 3.28), (-2.62, .11, 3.26)], "M_BoyaParca", bevel=.02)
    for s in (1, -1):
        q = drape(skin, "yan", [(3.86, 1.60)], s, 0, closed=False)[0]  # uzun hız ölçüm boruları
        lathe([(.015, -.03), (.015, .55), (.007, .62), (0, .62)], q + Vector((.0, s * .03, 0)), "M_BoyaParca", axis=(1, 0, 0), sides=10)
        wiper(skin, (.12, 1.82), (.26, 2.02), (.14, 1.92), (.42, 2.28), s)
        handle(skin, "yan", (2.52, 1.42), (2.52, 1.62), s, .010, .04, "M_BoyaKoyu")
        handle(skin, "yan", (-1.20, 1.60), (-1.20, 1.80), s, .010, .04, "M_BoyaKoyu")
        for z in (2.405, 1.355):  # kapı rayları
            bead(drape(skin, "yan", [(2.36, z), (1.60, z)], s, .010, closed=False), .015, "M_BoyaParca", sides=5)
            bead(drape(skin, "yan", [(-2.44, z), (-3.20, z)], s, .010, closed=False), .015, "M_BoyaParca", sides=5)
        for z in (.95, 1.12):
            patch(skin, "yan", rect(2.72, 2.92, z - .045, z + .045, .02), "M_MatSiyah", s, .006)
        louvres(deck, "yan", 1.72, 1.36, 2.72, 2.96, 6, s)
        louvres(deck, "yan", -.95, -1.35, 2.86, 3.06, 6, s)
        lathe([(.05, -.04), (.05, .03), (.035, .045), (0, .045)], (-5.30, s * .30, 2.02), "M_BoyaParca", axis=(-.3, s * .95, 0), sides=16)
    q = Vector((-1.75, -.90, 2.55))  # sağ kapının üstünde kurtarma vinci
    rod(q + Vector((0, .20, .05)), q + Vector((0, -.36, .10)), .045, "M_BoyaParca", sides=14)
    lathe([(0, -.17), (.085, -.16), (.095, -.12), (.095, .12), (.085, .16), (0, .17)], q + Vector((0, -.38, .04)), "M_BoyaParca", axis=(1, 0, 0), sides=24)


def ka27(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_06", "Helikopter_06.blend")
    front = Shell(BODY, 100, .075)
    interior(source, [((1.55, -1.02, .75), (3.60, 1.02, 2.70), (.22, 0, -.08), .82)], front)
    looks(GREY)
    for name, color, rough in (("M_BoyaKoyu", (.040, .044, .048), .55), ("M_InisTakimi", (.20, .22, .235), .45), ("M_Jant", (.06, .16, .08), .5), ("M_PervaneUc", (.42, .30, .04), .5)):
        relook(name, color, rough)
    body, skin, deck = fuselage()
    tail()
    gear()
    rotors()
    fittings(skin, deck)
    for y in (-.45, .45):
        troop_seat(.6, y, .92, 1)
    return {"paint": lambda shape, folder, name: coat(body, folder, name)}


def coat(body, folder, name):
    g = Lines(body)
    ribs = list(np.arange(2.1, -5.6, -.46))

    def sides(c, s):
        g.frames(c, ribs, .03, .97, .030, seam=4)
        g.stringers(c, 2.2, -5.5, (.12, .28, .44, .72, .88), .030, seams=(.58,))
        framed(c, [DOOR], .05, .04)
        for x in (1.34, -1.775):
            framed(c, [rect(x - .205, x + .205, 1.995, 2.285, .07)], .05, .04)
        door(c, [(3.44, 1.31), (3.44, 1.66), (2.87, 2.42), (2.37, 2.42), (2.37, 1.31)], .8, .006, 2.4)
        door(c, rounded([(-1.13, 1.27), (-2.43, 1.27), (-2.43, 2.43), (-1.13, 2.43)], .13), 1.0, .008, 2.6)
        c.groove([(3.42, .66), (3.42, .90), (3.96, .90)], .005, 2.0)
        # Motor bölmesi kapakları
        for x in (2.04, .78, -.04, -.68, -2.25, -2.85, -3.48):
            c.groove([(x, 2.46), (x, 3.30 - .11 * max(0, -x - 1.4) ** 1.4)], .005, 2.0)
            c.rivets([(x - .024, 2.46), (x - .024, 3.28 - .11 * max(0, -x - 1.4) ** 1.4)], .030)
        c.groove([(2.24, 2.44), (-3.75, 2.44)], .007, 2.4)
        c.rivets([(2.2, 2.475), (-3.6, 2.475)], .030)
        door(c, rect(-1.43, -.70, 2.74, 3.22, .03), .9, .005, 2.0)
        for x, z, w, h in ((.98, 2.60, .16, .14), (1.20, .95, .34, .26), (.2, .92, .34, .26), (-2.0, .92, .34, .26), (-3.0, 1.6, .30, .24), (-4.1, 2.0, .34, .22), (-4.9, 2.1, .24, .18), (-2.55, 2.62, .24, .16)):
            hatch(c, x, z, w, h)
        for x, z, r in ((-2.50, 2.86, .11), (-3.0, 2.66, .07), (.62, 1.62, .05), (-1.0, .98, .045)):
            port(c, x, z, r)
        # Yan deponun kayışları
        for x in (.72, .02):
            c.fill(rect(x - .03, x + .03, 1.44, 2.32, .004), (.05, .055, .06), .7)
            c.rivets([(x - .045, 1.5), (x - .045, 2.26)], .030)
            c.rivets([(x + .045, 1.5), (x + .045, 2.26)], .030)
        # Yazılar ve işaretler
        c.text("DENİZ KUVVETLERİ", -4.28, 2.09, .15, DEEP, .85, 1.05)
        c.text("704", 1.96, 1.52, .34, WHITE, .75)
        roundel(c, -3.30, 1.92, .20, RED, WHITE)
        for words, x, z, size, ink in (("KURTARMA", 2.70, 1.38, .028, AMBER), ("ACİL ÇIKIŞ", -1.78, 1.86, .028, AMBER), ("YAKIT", .62, 1.72, .026, WHITE), ("BASMAYIN", -.2, 2.52, .028, WHITE), ("TOPRAKLAMA", 1.2, .76, .016, WHITE), ("KALDIRMA NOKTASI", -3.9, 1.35, .020, WHITE)):
            c.text(words, x, z, size, ink, .75)
        return g.tones([2.1] + ribs[::4] + [-5.6], (0, .28, .58, 1), 27, .07)

    def top(c, s):
        for x in (2.04, .78, -.04, -.68, -2.25, -2.85, -3.48):
            c.groove([(x, -.75), (x, .75)], .005, 2.0)
        for k in (1, -1):
            c.groove([(2.2, k * .22), (-3.3, k * .22)], .005, 1.8)
            c.rivets([(2.2, k * .52), (-3.0, k * .46)], .030)
            c.fill([(1.9, k * .28), (-1.9, k * .28), (-1.9, k * .56), (1.9, k * .60)], (.030, .034, .038), .6, .004)
        for x in ribs[13:]:
            c.rivets([(x, -.38), (x, .38)], .030)
        c.text("BASMAYIN", -2.55, 0, .05, WHITE, .7)

    def bottom(c, s):
        for x in np.arange(3.3, -3.0, -.46):
            c.rivets([(x, -.78), (x, .78)], .030)
        for y in (-.66, -.3, .3, .66):
            c.rivets([(3.3, y), (-2.9, y)], .030)
        for x0, x1, y0, y1 in ((1.4, .7, -.36, .36), (.3, -.5, -.36, .36), (-1.0, -2.2, -.36, .36)):
            o = rect(x1, x0, y0, y1)
            c.plate(o, .9)
            c.groove(o, .006, 2.0, True)

    def nose(c, s):
        door(c, rounded([(-.40, 1.10), (.40, 1.10), (.40, 1.74), (-.40, 1.74)], .03), .9, .005, 2.0)
        c.groove(rounded([(-.44, .68), (.44, .68), (.44, .88), (-.44, .88)], .02), .005, 1.8, True)
        c.fill(rect(-.12, .12, 2.70, 2.82, .01), (.03, .03, .03), .8)
        c.groove([(-.25, 2.66), (-.25, 3.3)], .004, 1.6)
        c.groove([(.25, 2.66), (.25, 3.3)], .004, 1.6)
        c.text("704", 0, 1.34, .20, WHITE, .75)

    def tailplane(c, s):
        for y in np.arange(-1.3, 1.4, .29):
            c.rivets([(y, -5.72), (y, -6.70)], .028)
        for x in (-5.85, -6.15):
            c.rivets([(-1.4, x), (1.4, x)], .028)
        c.groove([(-1.42, -6.42), (1.42, -6.42)], .008, 2.4)

    def fin(c, s):
        for z in np.arange(1.45, 3.15, .24):
            c.rivets([(-5.48, z), (-6.98, z)], .028)
        c.groove([(-6.22, 1.36), (-6.22, 3.14)], .008, 2.4)
        for x in (-5.62, -5.92):
            c.rivets([(x, 1.32), (x, 3.18)], .028)
        flag(c, -5.95, 2.72, .40, RED, WHITE)
        c.text("704", -6.62, 2.0, .24, WHITE, .75)

    spec = {"color": GREY, "faded": (0.205, 0.226, 0.242), "waves": .8, "age": .85, "rough": .52,
            "camo": [(LIGHT, (.29, .315, .335), lambda P: smooth(1.02, .90, P[..., 2] + .04 * noise3(P, 1.2, 4)))],
            "plumes": [((.28, s * .95, 2.92), (-3.2, s * .75, 2.70), .24, .55, 1.0) for s in (1, -1)] + [((-3.0, s * .6, 2.6), (-6.4, s * 1.4, 2.4), .4, .6, .35) for s in (1, -1)],
            "wear": [((2.8, s * .88, 1.3), .35, .7) for s in (1, -1)] + [((-1.7, s * .88, 1.35), .5, .6) for s in (1, -1)] + [((.6, s * 1.08, 1.9), .4, .5) for s in (1, -1)] + [((2.25, s * .5, 2.8), .4, .6) for s in (1, -1)]}
    whole, span = (-5.85, 4.15), (.46, 3.42)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), whole, (-1.14, 1.14), False, top), ("alt", "alt", (0, 1), whole, (-1.14, 1.14), False, bottom),
                                 ("on", "on", (1, 2), (-1.14, 1.14), (.46, 3.42), False, nose), ("stab_ust", "ust", (1, 0), (-1.52, 1.52), (-6.84, -5.56), True, tailplane), ("stab_alt", "alt", (1, 0), (-1.52, 1.52), (-6.84, -5.56), False, tailplane),
                                 ("dik_sol", "sol", (0, 2), (-7.22, -5.30), (1.20, 3.30), True, fin), ("dik_sag", "sag", (0, 2), (-7.22, -5.30), (1.20, 3.30), False, fin)], spec, 27)


MODELS = {"KA27_01": ka27}
