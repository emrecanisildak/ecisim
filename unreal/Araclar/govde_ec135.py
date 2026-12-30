# EC135'in dışı, acil sağlık boyası. Rotor çapı yayımlanan değerdir; gövde hatları Commons'taki üç görünüş çiziminden okundu (hata ~3 cm).
# Küçük parçalar, boya düzeni, yazılar ve tescil göz kararıdır. z=0 kızağın altıdır.
from govde_ortak import *  # noqa: F403

HUB, TAIL = Vector((0, 0, 2.95)), Vector((-5.93, 0, 1.97))
WHITE_COAT, RED_COAT, DEEP = (0.60, 0.60, 0.585), (0.40, 0.012, 0.016), (0.030, 0.034, 0.045)
BODY = [  # x, alt, üst, yarı en, en geniş yer, üst köşe, alt köşe, yatma
    (3.185, 1.13, 1.19, .05, 1.16, 2, 2, 0), (3.14, 1.04, 1.28, .20, 1.16, 2, 2, 0), (3.0, .915, 1.475, .385, 1.17, 2.1, 2.1, 0), (2.8, .775, 1.645, .52, 1.18, 2.2, 2.3, 0), (2.5, .625, 1.82, .645, 1.2, 2.5, 2.5, 0), (2.2, .53, 1.955, .715, 1.25, 2.7, 2.8, 0), (1.9, .475, 2.065, .75, 1.3, 2.9, 3, 0),
    (1.5, .445, 2.20, .77, 1.4, 3, 3.1, 0), (1.0, .435, 2.37, .775, 1.5, 3, 3.2, 0), (.5, .425, 2.455, .775, 1.55, 3, 3.2, 0), (0, .415, 2.49, .775, 1.6, 3, 3.2, 0), (-.5, .405, 2.49, .77, 1.6, 3, 3.1, 0), (-.9, .48, 2.475, .75, 1.6, 3, 3, 0), (-1.3, .685, 2.43, .69, 1.65, 2.9, 2.8, 0),
    (-1.7, .935, 2.34, .59, 1.7, 2.7, 2.6, 0), (-2.1, 1.21, 2.20, .45, 1.75, 2.5, 2.5, 0), (-2.4, 1.44, 2.11, .32, 1.78, 2.3, 2.3, 0), (-2.6, 1.565, 2.085, .255, 1.82, 2.2, 2.2, 0), (-3.4, 1.585, 2.065, .235, 1.82, 2.1, 2.1, 0), (-4.4, 1.60, 2.045, .215, 1.82, 2.1, 2.1, 0), (-4.9, 1.61, 2.03, .20, 1.82, 2.1, 2.1, 0)]
SHROUD = [  # kapalı kuyruk pervanesinin gövdesi
    (-4.70, 1.61, 2.03, .195, 1.82, 2.2, 2.2, 0), (-4.95, 1.575, 2.13, .20, 1.84, 2.6, 2.6, 0), (-5.15, 1.50, 2.38, .205, 1.9, 3.4, 3.4, 0), (-5.35, 1.42, 2.62, .21, 1.95, 4.4, 4.4, 0), (-5.6, 1.32, 2.70, .215, 1.97, 5, 5, 0), (-5.93, 1.255, 2.72, .215, 1.97, 5, 5, 0), (-6.25, 1.315, 2.71, .20, 1.97, 5, 5, 0),
    (-6.5, 1.46, 2.60, .165, 1.95, 4.4, 4.4, 0), (-6.62, 1.555, 2.38, .135, 1.93, 4, 4, 0), (-6.8, 1.69, 2.16, .08, 1.91, 3, 3, 0), (-6.93, 1.80, 2.0, .03, 1.9, 2.4, 2.4, 0)]
MASTHEAD = [(.54, 2.38, 2.50, .16, 2.42, 2.3, 2, 0), (.42, 2.3, 2.62, .27, 2.4, 2.6, 2, .1), (.22, 2.3, 2.725, .325, 2.4, 3, 2, .15), (-.3, 2.3, 2.79, .345, 2.4, 3.2, 2, .15), (-.6, 2.3, 2.80, .34, 2.4, 3.2, 2, .15), (-.82, 2.3, 2.72, .31, 2.4, 3, 2, .12), (-.96, 2.35, 2.52, .22, 2.42, 2.6, 2, 0)]
SIDE = {"kapi": rounded([(2.28, 1.19), (1.43, 1.29), (1.43, 1.88), (1.69, 1.88), (1.88, 1.76)], [.06, .06, .06, .12, .10]),
        "surgu": rounded([(1.28, 1.30), (.51, 1.355), (.51, 1.875), (1.28, 1.885)], .07),
        "arka": rounded([(.20, 1.375), (-.09, 1.375), (-.27, 1.76), (-.22, 1.865), (.20, 1.865)], .05)}


def fuselage():
    body = Shell(BODY, 96, .07)
    panes = [opening("yan", o, .685, 1.3) for o in SIDE.values()]
    panes += [opening("on", rounded([(.035, 1.43), (.165, 1.27), (.17, 1.02), (.50, 1.035), (.655, 1.10), (.665, 1.60), (.635, 1.84), (.54, 1.955), (.34, 1.985), (.035, 1.87)], [.03, .04, .04, .1, .06, .1, .1, .1, .1, .03]), 1.5, 3.3),
              opening("on", rounded([(.20, .69), (.40, .69), (.56, .78), (.63, .88), (.625, .96), (.40, .935), (.20, .925)], .04), 2.2, 3.3)]
    skin = cabin_shell(body, panes, -1.25, 3.05, .045, floor=.64)
    Shell(MASTHEAD, 44, .08).solid("M_Boya")
    # Motor ağızları: kaportanın önünde iki karanlık yarık; yanda ızgaralar
    for s in (1, -1):
        o = [(.80, .20), (.80, .44), (.66, .50), (.62, .20)]
        patch(skin, "ust", rounded(o, .03), "M_MatSiyah", s, .006)
        louvres(skin, "yan", .70, .45, 2.12, 2.30, 5, s)
        # Egzoz: yana ve geriye bakan kısa boru
        at, ax = (-1.70, s * .43, 2.145), (-.80, s * .56, .10)
        lathe([(.175, -.16), (.185, .0), (.20, .17), (.205, .20), (.192, .205), (.17, .02), (0, .0)], at, "M_EgzozMetal", axis=ax, sides=36)
        hoop([(.19, -.02), (.225, -.05), (.23, .02), (.21, .05), (.19, .04)], at, "M_Boya", axis=ax, sides=36)
    return body, skin


def tail(skin):
    shroud = add(Shell(SHROUD, 64, .06).mesh(), None)
    hole = bmesh.new()
    bmesh.ops.create_cone(hole, cap_ends=True, segments=64, radius1=.565, radius2=.565, depth=1.2, matrix=Matrix.Translation(TAIL) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    boolean(shroud, add(hole, None))
    dress(shroud, "M_Boya")
    hoop([(.568, -.21), (.548, -.15), (.535, -.06), (.535, .06), (.55, .15), (.572, .21), (.59, .20), (.59, -.20)], TAIL, "M_KokpitGri", axis=(0, 1, 0), sides=64)
    for s in (1, -1):
        hoop([(.55, .195), (.575, .214), (.60, .216), (.625, .205), (.62, .18), (.56, .17)], TAIL, "M_BoyaKoyu", axis=(0, s, 0), sides=64)
    # Duran göbek ve kollar sağda, dönen pervane ortada
    lathe([(0, .19), (.10, .185), (.17, .165), (.20, .12), (.205, .05), (.205, .03), (0, .03)], TAIL, "M_BoyaKoyu", axis=(0, -1, 0), sides=36)
    for k in range(10):
        a = 2 * math.pi * (k + .3) / 10
        e = Vector((math.cos(a), 0, math.sin(a)))
        t = Vector((-e.z, 0, e.x))
        wing([(TAIL + e * r + Vector((0, -.14, 0)) + t * .012, TAIL + e * r + Vector((0, -.06, 0)) - t * .012, .22, tuple(t)) for r in (.18, .54)], "M_BoyaKoyu", points=8)
    bones["TailRotor"] = ("Root", tuple(TAIL))
    how = dict(bone="TailRotor", axis=(0, 1, 0))
    lathe([(0, .11), (.07, .105), (.13, .08), (.175, .03), (.18, -.03), (0, -.03)], TAIL, "M_RotorGobek", sides=36, **how)
    for k in range(10):
        a = math.radians((0, 33, 74, 105, 146, 180, 213, 254, 285, 326)[k])  # eşit olmayan aralık sesi dağıtır
        e = Vector((math.cos(a), 0, math.sin(a)))
        t = Vector((-e.z, 0, e.x))
        wing([(TAIL + e * r + t * .028 + Vector((0, .022 + .02 * (.5 - r), 0)), TAIL + e * r - t * .032 - Vector((0, .022 + .02 * (.5 - r), 0)), .11, (0, 1, 0)) for r in (.15, .35, .525)], "M_RotorPali", bone="TailRotor", points=10)
    # Dik kuyruk, alttaki yüzgeç, tampon
    wing([((a, 0, z), (b, 0, z), t, (0, 1, 0)) for z, a, b, t in ((2.45, -5.22, -6.50, .15), (2.68, -5.37, -6.55, .15), (3.0, -5.58, -6.67, .145), (3.3, -5.78, -6.78, .14), (3.47, -5.93, -6.85, .125), (3.545, -6.06, -6.88, .09), (3.565, -6.2, -6.86, .04))], "M_Boya", points=18, close=.015)
    wing([((a, 0, z), (b, 0, z), t, (0, 1, 0)) for z, a, b, t in ((1.50, -5.36, -6.62, .10), (1.25, -5.50, -6.54, .10), (1.05, -5.60, -6.42, .10), (.965, -5.68, -6.30, .08), (.945, -5.78, -6.20, .04))], "M_Boya", points=14, close=.015)
    tail_light((-6.96, 0, 1.91))
    # Yatay kuyruk ve uç levhaları
    o = wing([((-4.42, y, 1.80), (-4.87, y, 1.80), .12, (0, 0, -1)) for y in (-1.22, -.6, 0, .6, 1.22)], "M_Boya", points=14, close=.015)
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = 1
    for s in (1, -1):
        sheet(rounded([(-4.33, 1.77), (-4.55, 2.09), (-4.89, 2.09), (-4.79, 1.78), (-4.98, 1.26), (-4.70, 1.26)], [.05, .03, .02, .08, .02, .03]), s * 1.225 - .014, s * 1.225 + .014, "y", "M_Boya", bevel=.006)


def skids():
    y = 1.0
    pipe(curve([(2.21, y, .20), (2.18, y, .13), (2.06, y, .075), (1.86, y, .050), (1.5, y, .045), (-.66, y, .045)]), .045, "M_InisTakimi", sides=16, mirror=True)
    for x in (1.65, -.35):
        pipe(curve([(x, 0, .395), (x, .50, .40), (x, .68, .375), (x, .82, .27), (x, .93, .12), (x, y, .055)]), .042, "M_InisTakimi", sides=14, mirror=True)
        hull([(x + .10, .38, .36), (x - .10, .38, .36), (x + .10, .50, .37), (x - .10, .50, .37), (x + .08, .38, .48), (x - .08, .38, .48), (x + .08, .50, .50), (x - .08, .50, .50)], "M_Boya", sym=False, mirror=True, bevel=.02)
        lathe([(.055, -.05), (.055, .05)], (x, y, .05), "M_BoyaKoyu", axis=(1, 0, 0), sides=16, mirror=True)
    box(-.53, 2.05, .80, .94, .325, .355, "M_InisTakimi", bevel=.008, mirror=True)
    for x in np.arange(-.45, 2.0, .12):
        box(x, x + .05, .81, .93, .354, .360, "M_MatSiyah", mirror=True)
    for x in (1.5, .2, -.5):
        box(x - .13, x + .13, y - .03, y + .03, -.002, .010, "M_Celik", bevel=.003, mirror=True)


def rotor():
    rotor_bones(HUB)
    lathe([(.20, -.22), (.17, -.17), (.13, -.15), (.11, -.10)], HUB, "M_BoyaKoyu", sides=32)
    spin = dict(bone="Rotor")
    lathe([(.10, -.16), (.21, -.155), (.22, -.13), (.22, -.105), (.10, -.10)], HUB, "M_RotorGobek", sides=32, **spin)
    lathe([(.085, -.13), (.09, -.04), (.15, -.035), (.15, .04), (.09, .05), (.08, .08)], HUB, "M_RotorGobek", sides=28, **spin)
    lathe([(.36, .055), (.395, .06), (.40, .072), (.34, .125), (.22, .185), (.10, .215), (0, .222)], HUB, "M_BoyaKoyu", sides=44, **spin)  # kubbe kapak
    rows = [(.20, .045, .045, .85), (.42, .055, .060, .62), (.80, .065, .095, .36), (1.15, .072, .150, .22), (1.50, .078, .210, .13), (3.0, .078, .210, .115), (4.35, .078, .210, .105), (4.65, .055, .205, .10), (4.90, .0, .20, .085), (5.05, -.055, .19, .06), (5.10, -.085, .18, .03)]
    for k, own, pal in main_blades(HUB, 4, rows, lambda r: 6 - 10 * r / 5.1, lambda r: .028 * r - .0098 * r * r, phase=math.radians(38), hinge=.45, band=(4.42, 4.60)):
        for z in (-.045, .045):
            lathe([(.018, -.02), (.018, .02), (.010, .026), (0, .026)], (.28, .02, z), "M_Civata", sides=10, **pal)
        hull([(.36, .06, -.025), (.36, .06, .025), (.50, .06, -.025), (.50, .06, .025), (.26, .19, -.03), (.32, .19, -.03), (.26, .19, .015), (.32, .19, .015)], "M_RotorGobek", sym=False, bevel=.008, **pal)
        rod((.29, .18, -.02), (.19, .10, -.12), .011, "M_Celik", sides=8, **own)
        lathe([(.012, 0), (.012, .06)], (.60, -.09, .0), "M_Celik", axis=(0, -1, 0), sides=8, **pal)


def fittings(skin, body):
    for look, s in (("M_KirmiziIsik", 1), ("M_YesilIsik", -1)):
        lathe([(0, .055), (.022, .05), (.032, .02), (.034, 0), (0, 0)], (-4.60, s * 1.238, 1.79), look, axis=(0, s, 0), sides=14)
    beacon((-6.45, 0, 3.565), r=.030)
    beacon((.4, 0, .428), up=-1, r=.030)
    p = drape(skin, "alt", [(2.05, .0)], 1, 0, closed=False)[0]
    search_light(p + Vector((0, 0, -.01)), (.45, 0, -.9), .09)
    p = drape(skin, "alt", [(1.15, .38)], 1, 0, closed=False)[0]  # döner projektör
    lathe([(.05, -.02), (.05, .10)], p + Vector((0, 0, -.09)), "M_BoyaKoyu", sides=16)
    search_light(p + Vector((.02, 0, -.15)), (.8, 0, -.6), .10)
    blade_antenna(skin, "ust", -2.95, 0, 1, .20, .16)
    blade_antenna(skin, "alt", -.15, 0, 1, .16, .15)
    blade_antenna(skin, "alt", .75, -.2, 1, .14, .14)
    lathe([(.06, -.02), (.06, .02), (.04, .035), (0, .04)], (-3.7, 0, 2.06), "M_Boya", sides=20)
    # Kablolu kesici, hız borusu, silecekler, orta pervaz
    wing([((2.02, 0, 2.02), (1.80, 0, 2.09), .10, (0, 1, 0)), ((2.02, 0, 2.27), (1.93, 0, 2.27), .08, (0, 1, 0))], "M_BoyaKoyu", points=6)
    wing([((2.78, 0, .78), (2.52, 0, .65), .10, (0, 1, 0)), ((2.66, 0, .54), (2.58, 0, .54), .08, (0, 1, 0))], "M_BoyaKoyu", points=6)
    for s in (1, -1):
        wiper(skin, (.10, 1.05), (.22, 1.34), (.10, 1.14), (.34, 1.62), s)
        q = drape(skin, "yan", [(2.86, 1.06)], s, 0, closed=False)[0]
        pipe([q, q + Vector((.02, s * .07, -.01)), q + Vector((.05, s * .08, -.01))], .009, "M_Celik", sides=8)
        lathe([(.010, 0), (.010, .16), (.005, .19), (0, .19)], q + Vector((.05, s * .08, -.01)), "M_Celik", axis=(1, 0, 0), sides=8)
        for x, z in ((1.50, 1.10), (.62, 1.10)):
            handle(skin, "yan", (x + .07, z), (x - .07, z), s, .009, .03, "M_MatSiyah")
        louvres(skin, "yan", -.45, -.85, 2.10, 2.26, 5, s)
        louvres(skin, "yan", -1.05, -1.32, 2.08, 2.26, 5, s)
        for z, x0, x1 in ((2.005, 1.42, .05), (.86, 1.40, .30)):  # sürgülü kapının rayı
            bead(drape(skin, "yan", [(x0, z), (x1, z)], s, .006, closed=False), .010, "M_BoyaKoyu", sides=5)


def ec135(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_04", "Helikopter_04.blend")
    front = Shell(BODY, 96, .07)
    interior(source, [((.55, -.74, .55), (2.45, .74, 2.20), (.22, 0, -.17), .93)], front)
    looks(WHITE_COAT)
    for name, color, rough in (("M_BoyaParca", WHITE_COAT, .32), ("M_BoyaKoyu", (.045, .047, .05), .42), ("M_InisTakimi", (.10, .105, .11), .38)):
        relook(name, color, rough)
    body, skin = fuselage()
    tail(skin)
    skids()
    rotor()
    fittings(skin, body)
    # Kabinde sedye ve sağlık görevlisi koltukları
    box(-1.0, .72, -.62, -.12, .88, .94, "M_Celik", bevel=.02)
    box(-.98, .70, -.60, -.14, .94, 1.03, "M_Kumas", bevel=.03)
    for x in (.45, -.75):
        for y in (-.55, -.19):
            rod((x, y, .64), (x, y, .90), .015, "M_Celik", sides=8)
    troop_seat(.30, .42, .64, 1)
    troop_seat(-.50, .38, .64, 1)
    return {"paint": lambda shape, folder, name: coat(body, folder, name)}


def edge(x):
    """Kırmızı alanın üst sınırı: burnun altından kuyruğa yükselir."""
    return np.interp(x, (-5.0, -4.85, -4.2, -2.6, -1.2, .4, 2.2, 3.2), (5.0, 1.95, 1.81, 1.63, 1.12, .87, .75, .78)).astype(np.float32)


def coat(body, folder, name):
    g = Lines(body)
    ribs = list(np.arange(-2.7, -4.7, -.42))

    def sides(c, s):
        g.frames(c, ribs, .04, .96, .024, seam=3)
        for v in (.15, .5, .85):
            c.rivets(g.line(-2.6, -4.8, v), .024, .0035)
        for o in SIDE.values():
            framed(c, [o], .035, .036)
        door(c, rounded([(2.49, .99), (2.30, .79), (1.37, .79), (1.37, 1.95), (1.68, 1.95), (1.93, 1.83)], [.12, .12, .02, .02, .12, .12]), .5, .006, 2.4)
        door(c, rounded([(1.345, .79), (.41, .79), (.41, 1.95), (1.345, 1.95)], [.02, .12, .12, .02]), .5, .006, 2.4)
        # Arkadaki çift kanatlı kapı
        c.groove(rounded([(-1.35, .71), (-.90, .715), (-.79, .84), (-1.24, 1.35), (-1.50, 1.44), (-2.42, 1.44)], .06), .006, 2.4)
        c.groove([(.78, 2.07), (.35, 2.03), (0, 2.0), (-.45, 1.90), (-1.36, 1.57), (-2.55, 1.57)], .006, 2.2)
        for x in (.79, -.38, -1.42, -2.02):
            c.groove([(x, 1.62 if x < -1 else 2.0), (x, g.level(x, .98))], .005, 2.0)
        for x, z, w, h in ((-.27, 2.21, .22, .09), (-.15, .75, .30, .20), (1.0, .60, .26, .12)):
            hatch(c, x, z, w, h, .02)
        port(c, -.42, 1.58, .05)
        # Kuyruk
        c.groove([(-4.88, 1.62), (-4.88, 2.05)], .005, 2.0)
        c.groove([(-5.36, 2.63), (-6.53, 2.63)], .005, 1.8)
        c.rivets([(-5.36, 2.66), (-6.53, 2.66)], .026, .0036)
        c.rivets(circle(-5.93, 1.97, .66, 60), .04, .004, .5, True)
        for z in (2.95, 3.25):
            c.rivets([(-5.56 - .66 * (z - 2.95), z), (-6.66 - .35 * (z - 2.95), z)], .026, .0036)
        c.groove([(-6.40, 2.70), (-6.68, 3.50)], .005, 1.8)
        # Yazılar
        c.text("ACİL SAĞLIK", -.27, 1.165, .165, RED_COAT, 1.0, 1.05)
        c.text("112", -1.10, 1.64, .26, RED_COAT, 1.0)
        c.text("TC-HSA", -3.35, 1.845, .13, DEEP, 1.0)
        c.fill(rect(-6.475, -5.965, 2.85, 3.19, .01), WHITE_COAT, 1.0)
        flag(c, -6.22, 3.02, .30, (.38, .008, .012), WHITE_COAT)
        # Kapıda kırmızı artı
        for o in (rect(.86, .94, 1.0, 1.24, .004), rect(.78, 1.02, 1.08, 1.16, .004)):
            c.fill(o, RED_COAT, 1.0)
        for words, x, z, size, ink in (("DİKKAT: KUYRUK PERVANESİ", -4.0, 1.67, .034, WHITE_COAT), ("YAKIT", -.42, 1.66, .025, DEEP), ("KURTARMA", 1.85, 1.05, .024, DEEP), ("BASMAYIN", -1.0, 2.36, .024, DEEP), ("TOPRAKLAMA", .05, .53, .014, DEEP)):
            c.text(words, x, z, size, ink, .85)

    def top(c, s):
        for k in (1, -1):
            c.groove([(.78, k * .60), (.2, k * .62), (-1.6, k * .45), (-2.5, k * .22)], .005, 1.8)
        c.groove([(.80, 0), (-2.4, 0)], .004, 1.6)
        for x in (.79, -.98, -1.42, -2.02):
            c.groove([(x, -.62), (x, .62)], .005, 2.0)
            c.rivets([(x - .02, -.6), (x - .02, .6)], .026, .0036)
        for x in ribs:
            c.rivets([(x, -.2), (x, .2)], .024, .0035)

    def bottom(c, s):
        for x in np.arange(2.3, -1.2, -.40):
            c.rivets([(x, -.70), (x, .70)], .028, .0036)
        for y in (-.35, .35):
            c.rivets([(2.3, y), (-1.2, y)], .028, .0036)
        for x0, x1, y0, y1 in ((1.4, .9, -.3, .3), (.2, -.2, -.3, .3), (-.6, -1.0, -.3, .3)):
            c.groove(rect(x1, x0, y0, y1), .005, 1.8, True)

    def nose(c, s):
        c.groove(rounded([(-.15, .70), (.15, .70), (.15, 1.22), (-.15, 1.22)], .04), .004, 1.6, True)

    def tailplane(c, s):
        c.groove([(-1.2, -4.74), (1.2, -4.74)], .004, 1.6)
        for y in np.arange(-1.05, 1.1, .3):
            c.rivets([(y, -4.45), (y, -4.72)], .026, .0036)

    # Beyaz gövde; altı ve kuyruğu kırmızı, sınırında ince kırmızı çizgi
    stripes = [(RED_COAT, lambda x, y, z: edge(x) - z), (RED_COAT, lambda x, y, z: .022 - np.abs(z - edge(x) - .062))]
    spec = {"color": WHITE_COAT, "faded": (.585, .585, .57), "stripes": stripes, "waves": .35, "age": .22, "rough": .27,
            "plumes": [((-1.85, s * .55, 2.16), (-4.4, s * .30, 1.95), .16, .34, .40) for s in (1, -1)], "wear": [((1.9, s * .76, .9), .3, .5) for s in (1, -1)]}
    whole, span = (-7.0, 3.25), (.36, 3.62)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), (-7.0, 3.25), (-1.26, 1.26), False, top), ("alt", "alt", (0, 1), (-7.0, 3.25), (-1.26, 1.26), False, bottom),
                                 ("on", "on", (1, 2), (-1.26, 1.26), (.36, 3.62), False, nose), ("stab_ust", "ust", (1, 0), (-1.26, 1.26), (-4.90, -4.38), True, tailplane), ("stab_alt", "alt", (1, 0), (-1.26, 1.26), (-4.90, -4.38), False, tailplane)], spec, 35, tall=6144)


MODELS = {"EC135_01": ec135}
