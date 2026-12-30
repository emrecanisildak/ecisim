# AW139'un dışı, sahil kurtarma boyası. Gövde boyu, eni ve rotor çapları EASA tip belgesindendir; gövde hatları yandan çekilmiş bir fotoğraftan
# (Commons) okundu, hata uçlarda ~15 cm olabilir. Tekerlek izi, küçük parçalar, boya düzeni, yazılar ve tescil göz kararıdır.
from govde_ortak import *  # noqa: F403

HUB, TAIL = Vector((0, 0, 3.70)), Vector((-7.95, -.40, 3.63))
WHITE_COAT, ORANGE, NAVY = (0.58, 0.58, 0.57), (0.62, 0.105, 0.012), (0.010, 0.024, 0.080)
BODY = [  # x, alt, üst, yarı en, en geniş yer, üst köşe, alt köşe, yatma
    (4.91, .70, .79, .05, .75, 2, 2, 0), (4.85, .605, .91, .22, .76, 2, 2, 0), (4.62, .53, 1.055, .43, .78, 2.1, 2.3, 0), (4.2, .49, 1.195, .63, .82, 2.3, 2.6, 0), (3.85, .47, 1.30, .765, .88, 2.6, 2.8, 0), (3.6, .465, 1.40, .855, .96, 2.9, 3, 0), (3.3, .46, 1.75, .93, 1.05, 3.4, 3.2, 0),
    (3.0, .455, 2.06, 1.0, 1.15, 4, 3.3, 0), (2.75, .45, 2.22, 1.05, 1.22, 4.6, 3.4, 0), (2.4, .45, 2.33, 1.09, 1.28, 5, 3.5, 0), (2.0, .45, 2.38, 1.12, 1.3, 5, 3.6, 0), (1.0, .45, 2.42, 1.13, 1.3, 5, 3.6, 0), (-1.0, .45, 2.42, 1.13, 1.3, 5, 3.6, 0), (-2.1, .50, 2.42, 1.10, 1.35, 4.4, 3.4, 0),
    (-2.8, .72, 2.42, 1.0, 1.45, 3.6, 3, 0), (-3.4, 1.02, 2.42, .84, 1.6, 3.1, 2.8, 0), (-4.0, 1.28, 2.41, .66, 1.75, 2.8, 2.6, 0), (-5.0, 1.55, 2.40, .47, 1.9, 2.5, 2.4, 0), (-6.0, 1.72, 2.39, .34, 2.0, 2.3, 2.3, 0), (-6.9, 1.86, 2.36, .24, 2.08, 2.2, 2.2, 0), (-7.6, 1.97, 2.34, .17, 2.14, 2.1, 2.1, 0),
    (-8.3, 2.08, 2.32, .10, 2.2, 2, 2, 0), (-8.43, 2.14, 2.27, .04, 2.2, 2, 2, 0)]
DECK = [  # motor ve şanzıman kaportası
    (2.32, 2.24, 2.36, .12, 2.32, 2.2, 2, 0), (1.9, 2.2, 2.47, .36, 2.35, 2.5, 2, 0), (1.4, 2.1, 2.675, .54, 2.4, 2.6, 2, 0), (1.0, 2.1, 2.91, .63, 2.45, 2.5, 2, 0), (.74, 2.1, 3.19, .67, 2.5, 2.3, 2, 0), (.52, 2.1, 3.335, .71, 2.5, 2.3, 2, 0), (0, 2.1, 3.37, .82, 2.55, 2.4, 2, 0), (-.8, 2.1, 3.35, .90, 2.6, 2.7, 2, 0),
    (-1.6, 2.1, 3.21, .915, 2.62, 3, 2, 0), (-2.4, 2.1, 3.06, .885, 2.62, 3, 2, 0), (-3.0, 2.1, 2.94, .76, 2.6, 2.8, 2, 0), (-3.4, 2.2, 2.80, .55, 2.52, 2.5, 2, 0), (-3.66, 2.3, 2.62, .27, 2.46, 2.2, 2, 0)]
SPONSON = [(.62, .62, .68, .06, .65, 2, 2, 0, 1.08), (.5, .55, .75, .16, .65, 2.2, 2.2, 0, 1.12), (.1, .48, .80, .32, .64, 2.8, 3, 0, 1.14), (-.6, .455, .82, .40, .64, 3.2, 3.6, 0, 1.14), (-1.7, .455, .82, .41, .64, 3.2, 3.6, 0, 1.13), (-2.2, .50, .80, .33, .66, 2.8, 3, 0, 1.08), (-2.48, .60, .74, .12, .68, 2.2, 2.2, 0, 1.0)]
SIDE = {"kapi": rounded([(2.86, 1.16), (2.30, 1.20), (2.18, 1.34), (2.18, 1.92), (2.30, 2.0), (2.64, 1.99)], [.10, .08, .10, .10, .10, .10]),
        "bir": rounded([(1.95, 1.19), (1.36, 1.19), (1.36, 2.0), (1.95, 2.0)], .15), "iki": rounded([(1.02, 1.19), (.32, 1.19), (.32, 2.0), (1.02, 2.0)], .15), "uc": rounded([(.17, 1.19), (-.54, 1.19), (-.54, 2.0), (.17, 2.0)], .15)}


def fuselage():
    body = Shell(BODY, 100, .075)
    panes = [opening("yan", o, .865, 1.5) for o in SIDE.values()]
    panes += [opening("on", rounded([(.030, 1.50), (.36, 1.47), (.66, 1.40), (.80, 1.46), (.845, 1.70), (.80, 1.93), (.58, 2.05), (.030, 2.08)], [.03, .1, .08, .08, .1, .1, .1, .03]), 2.88, 3.85),
              opening("ust", rounded([(2.62, .18), (2.60, .60), (2.22, .66), (2.18, .20)], .05), 2.16, 2.7),
              opening("yan", rounded([(3.98, .62), (3.93, .76), (3.62, .88), (3.33, .90), (3.28, .70), (3.40, .57)], [.05, .06, .08, .05, .06, .06]), .3, 1.3)]
    skin = cabin_shell(body, panes, -1.7, 4.0, .05, floor=.66)
    deck = Shell(DECK, 68, .07)
    deck.solid("M_Boya")
    for s in (1, -1):
        Shell([r[:8] + (s * r[8],) for r in SPONSON], 44, .08).solid("M_Boya")
    tree = deck.skin()
    for s in (1, -1):
        # Hava ağzının kafesi
        o = rounded([(-1.40, 2.56), (-1.84, 2.56), (-1.84, 2.99), (-1.40, 3.02)], .05)
        patch(tree, "yan", o, "M_MatSiyah", s, .024)
        bead(drape(tree, "yan", o, s, .016), .018, "M_BoyaKoyu", sides=6)
        for k in range(1, 7):
            x = -1.40 - .44 * k / 7
            bead(drape(tree, "yan", [(x, 2.58), (x, 2.98)], s, .030, closed=False), .004, "M_Celik", sides=4)
        for k in range(1, 7):
            z = 2.57 + .43 * k / 7
            bead(drape(tree, "yan", [(-1.42, z), (-1.82, z)], s, .030, closed=False), .004, "M_Celik", sides=4)
        # Egzoz: dışa ve geriye bakan geniş boru
        at, ax = (-2.98, s * .60, 2.72), (-.80, s * .58, .06)
        lathe([(.19, -.20), (.20, .0), (.215, .22), (.222, .25), (.205, .255), (.185, .04), (0, .02)], at, "M_EgzozMetal", axis=ax, sides=40)
        hoop([(.205, .02), (.245, -.05), (.25, .06), (.23, .10), (.21, .09)], at, "M_Boya", axis=ax, sides=40)
    return body, skin, tree


def tail():
    wing([((a, 0, z), (b, 0, z), t, (0, 1, 0)) for z, a, b, t in ((2.22, -6.35, -8.34, .10), (2.42, -6.62, -8.38, .115), (2.7, -6.93, -8.44, .125), (3.05, -7.26, -8.52, .13), (3.35, -7.55, -8.58, .14), (3.58, -7.76, -8.63, .15))], "M_Boya", points=18, close=.015)
    Shell([(-7.62, 3.56, 3.68, .06, 3.62, 2, 2, 0), (-7.74, 3.47, 3.78, .15, 3.62, 2.2, 2.2, 0), (-8.0, 3.43, 3.85, .185, 3.62, 2.4, 2.4, 0), (-8.35, 3.44, 3.83, .165, 3.62, 2.3, 2.3, 0), (-8.7, 3.52, 3.75, .09, 3.62, 2.1, 2.1, 0), (-8.86, 3.59, 3.67, .03, 3.62, 2, 2, 0)], 36, .08).solid("M_Boya")
    lathe([(.13, .12), (.11, .20), (.085, .26), (.07, .34)], (TAIL.x, 0, TAIL.z), "M_BoyaKoyu", axis=(0, -1, 0), sides=22)
    o = wing([((-7.42 - .10 * abs(y), y, 2.26), (-8.20 + .02 * abs(y), y, 2.26), t, (0, 0, -1)) for y, t in ((-1.50, .04), (-1.46, .10), (-.8, .12), (0, .13), (.8, .12), (1.46, .10), (1.50, .04))], "M_Boya", points=16, close=.015)
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = 1
    pipe(curve([(-7.3, 0, 1.94), (-7.55, 0, 1.84), (-7.80, 0, 1.82)]), .025, "M_BoyaKoyu", sides=10)


def gear():
    bones["NoseWheel"] = ("Root", (3.06, 0, .20))
    lathe([(.055, .30), (.055, .56)], (3.02, 0, 0), "M_InisTakimi", sides=18)
    rod((3.02, 0, .33), (3.06, 0, .20), .035, "M_Krom", sides=14)
    rod((3.06, -.15, .20), (3.06, .15, .20), .025, "M_Celik", sides=12)
    for s in (1, -1):
        aircraft_tyre(3.06, s * .115, .20, .20, .10, .52, "NoseWheel", out=s)
        sheet([(3.24, .47), (2.80, .47), (2.84, .30), (3.18, .30)], s * .20 - .008, s * .20 + .008, "y", "M_Boya", bevel=.004)
        bones["MainWheel_" + ("L" if s > 0 else "R")] = ("Root", (-1.50, s * 1.42, .27))
    rod((-1.12, 1.18, .60), (-1.50, 1.24, .27), .055, "M_InisTakimi", sides=16, mirror=True)
    oleo((-1.62, 1.18, .66), (-1.50, 1.24, .32), .5, .045, .030, mirror=True)
    rod((-1.50, 1.22, .27), (-1.50, 1.44, .27), .032, "M_Celik", sides=14, mirror=True)
    aircraft_tyre(-1.50, 1.42, .27, .27, .19, .52, "MainWheel_L", mirror=True)


def rotor():
    rotor_bones(HUB)
    lathe([(.30, -.42), (.27, -.36), (.19, -.31), (.15, -.24)], HUB, "M_BoyaKoyu", sides=32)
    lathe([(.14, -.28), (.27, -.275), (.285, -.25), (.285, -.225), (.14, -.22)], HUB, "M_RotorGobek", sides=32)
    spin = dict(bone="Rotor")
    lathe([(.14, -.21), (.29, -.205), (.30, -.18), (.30, -.155), (.14, -.15)], HUB, "M_RotorGobek", sides=32, **spin)
    lathe([(.10, -.17), (.10, -.07), (.24, -.06), (.27, -.03), (.27, .03), (.24, .06), (.12, .07)], HUB, "M_RotorGobek", sides=32, **spin)
    lathe([(.42, .085), (.47, .09), (.475, .11), (.43, .17), (.30, .235), (.13, .27), (0, .275)], HUB, "M_BoyaParca", sides=48, **spin)
    for k in range(5):
        a = 2 * math.pi * (k + .5) / 5 + .25
        rod(HUB + Vector((.22 * math.cos(a), .22 * math.sin(a), .05)), HUB + Vector((.30 * math.cos(a), .30 * math.sin(a), .12)), .014, "M_Celik", sides=8, **spin)
    rows = [(.86, .06, .06, .62), (1.10, .08, .11, .34), (1.42, .10, .22, .18), (1.75, .11, .295, .125), (3.2, .11, .295, .115), (5.0, .11, .295, .10), (6.25, .11, .295, .095), (6.55, .07, .29, .085), (6.78, -.04, .27, .065), (6.90, -.12, .25, .03)]
    drop = lambda r: .036 * r - .0095 * r * r - .5 * max(0, r - 6.55) ** 1.5
    for k, own, pal in main_blades(HUB, 5, rows, lambda r: 6 - 10 * r / 6.9, drop, phase=.25, hinge=.42, band=(6.02, 6.30)):
        hull([(.30, .085, -.05), (.30, -.085, -.05), (.30, .085, .05), (.30, -.085, .05), (.56, .10, -.065), (.56, -.10, -.065), (.56, .10, .065), (.56, -.10, .065), (.95, .06, -.05), (.95, -.06, -.05), (.95, .06, .05), (.95, -.06, .05)], "M_RotorGobek", sym=False, bevel=.02, **pal)
        lathe([(.075, -.06), (.085, -.03), (.085, .03), (.075, .06)], (.36, 0, 0), "M_KaucukSiyah", sides=22, **pal)
        for x in (.80, .92):
            lathe([(.024, -.08), (.024, .08), (.014, .088), (0, .088)], (x, 0, 0), "M_Civata", sides=10, **pal)
        lathe([(.025, 0), (.045, .015), (.045, .22), (.022, .24), (.018, .36), (0, .36)], (.36, -.17, 0), "M_RotorGobek", axis=(1, .12, 0), sides=16, **pal)
        hull([(.42, .09, -.03), (.42, .09, .03), (.56, .10, -.03), (.56, .10, .03), (.33, .24, -.03), (.39, .24, -.03), (.33, .24, .02), (.39, .24, .02)], "M_RotorGobek", sym=False, bevel=.008, **pal)
        rod((.365, .23, -.02), (.26, .14, -.18), .013, "M_Celik", sides=8, **own)
    # Kuyruk rotoru sağda, dört pal
    out = Vector((0, -1, 0))
    bones["TailRotor"] = ("Root", tuple(TAIL))
    lathe([(.07, -.10), (.085, -.03), (.085, .04), (.06, .06), (.05, .10), (0, .105)], TAIL, "M_RotorGobek", axis=out, sides=22, bone="TailRotor")
    rows = [(.20, .04, .04, .45), (.32, .055, .09, .20), (.46, .06, .15, .115), (.9, .06, .15, .10), (1.28, .06, .15, .09), (1.335, .03, .14, .06), (1.35, .0, .13, .03)]
    for e, t, base in tail_blades(TAIL, out, (20, 110, 200, 290), rows, lambda r: 10 - 5 * r / 1.35, band=(.62, .76, .90, 1.04, 1.18, 1.27), sense=-1):
        m = frame(e, t, out, base)
        box(.03, .28, -.045, .045, -.02, .02, "M_RotorGobek", move=m, bevel=.007, bone="TailRotor")
        rod(TAIL + out * .09 + e * .05, base + e * .24 + t * .07, .009, "M_Celik", sides=8, bone="TailRotor")


def fittings(skin, deck):
    for look, s in (("M_KirmiziIsik", 1), ("M_YesilIsik", -1)):
        lathe([(0, .055), (.022, .05), (.032, .02), (.034, 0), (0, 0)], (-7.80, s * 1.495, 2.26), look, axis=(0, s, 0), sides=14)
    beacon((-8.25, 0, 3.835), r=.032)
    tail_light((-8.845, 0, 3.63))
    beacon((-2.35, 0, .55), up=-1, r=.034)
    for s in (1, -1):
        search_light((.52, s * 1.13, .655), (1, 0, -.12), .075)
        wiper(skin, (.10, 1.50), (.26, 1.70), (.12, 1.58), (.42, 1.92), s)
        for x, z in ((2.36, 1.04), (.06, 1.10)):
            handle(skin, "yan", (x + .09, z), (x - .09, z), s, .010, .035, "M_MatSiyah")
        for z, x0, x1 in ((2.12, 1.18, -2.15), (.93, 1.16, -.62)):  # sürgü rayı
            bead(drape(skin, "yan", [(x0, z), (x1, z)], s, .006, closed=False), .013, "M_BoyaKoyu", sides=5)
        for x, z in ((2.9, .56), (1.2, .54)):
            patch(skin, "yan", rect(x - .14, x + .14, z - .02, z + .02, .012), "M_MatSiyah", s, .010)
        louvres(deck, "yan", -2.02, -2.30, 2.50, 2.66, 5, s)
        q = drape(skin, "yan", [(4.12, .98)], s, 0, closed=False)[0]
        pipe([q, q + Vector((.02, s * .09, 0)), q + Vector((.06, s * .10, 0))], .011, "M_Celik", sides=8)
        lathe([(.012, 0), (.012, .18), (.006, .22), (0, .22)], q + Vector((.06, s * .10, 0)), "M_Celik", axis=(1, 0, 0), sides=8)
    # Burnun altında kamera küresi, sağ kapının üstünde kurtarma vinci
    turret(4.12, 0, .50, .17, .20)
    q = Vector((.72, -.98, 2.42))
    rod((.72, -.60, 2.52), q + Vector((0, -.42, .10)), .050, "M_BoyaParca", sides=14)
    rod((.42, -.62, 2.48), q + Vector((-.05, -.40, .08)), .024, "M_BoyaParca", sides=10)
    lathe([(0, -.20), (.09, -.19), (.105, -.15), (.105, .15), (.09, .19), (0, .20)], q + Vector((0, -.44, .06)), "M_BoyaParca", axis=(1, 0, 0), sides=26)
    lathe([(.05, 0), (.05, -.10), (.02, -.12)], q + Vector((0, -.44, -.03)), "M_BoyaKoyu", sides=14)
    pipe(curve([q + Vector((0, -.44, -.14)), q + Vector((.04, -.44, -.18)), q + Vector((.035, -.44, -.24)), q + Vector((-.02, -.44, -.25))]), .013, "M_Celik", sides=8)
    blade_antenna(skin, "alt", 2.2, 0, 1, .16, .15)
    blade_antenna(skin, "alt", -.2, 0, 1, .16, .15)
    blade_antenna(skin, "ust", -4.9, 0, 1, .20, .18)
    blade_antenna(deck, "ust", 1.35, .10, 1, .24, .16)
    for x in (-5.3, -6.0):
        lathe([(.06, -.02), (.06, .02), (.04, .035), (0, .04)], (x, 0, 2.395), "M_Boya", sides=20)
    # Kuyruk kirişinin altındaki uzun dalga anteni
    ends = [Vector((x, .18, float(np.interp(-x, (4.2, 6.9), (1.18, 1.70))))) for x in (-4.2, -5.1, -6.0, -6.9)]
    pipe(ends, .012, "M_BoyaKoyu", sides=6)
    for p in ends:
        rod(p, p + Vector((0, -.05, .20)), .012, "M_BoyaKoyu", sides=6)
    # Tel kesiciler
    wing([((2.95, 0, 2.08), (2.70, 0, 2.23), .10, (0, 1, 0)), ((2.92, 0, 2.38), (2.82, 0, 2.40), .08, (0, 1, 0))], "M_BoyaKoyu", points=6)


def aw139(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_07", "Helikopter_07.blend")
    front = Shell(BODY, 100, .075)
    interior(source, [((2.60, -1.05, .85), (4.75, 1.05, 2.85), (-.80, 0, -.56), .95)], front)
    looks(WHITE_COAT)
    for name, color, rough in (("M_BoyaParca", WHITE_COAT, .32), ("M_BoyaKoyu", (.045, .047, .05), .42), ("M_InisTakimi", (.42, .42, .41), .38), ("M_Jant", (.40, .40, .39), .4)):
        relook(name, color, rough)
    body, skin, deck = fuselage()
    tail()
    gear()
    rotor()
    fittings(skin, deck)
    for x in (.35, -.85):
        for y in (-.62, 0, .62):
            troop_seat(x, y, .66, 1)
    return {"paint": lambda shape, folder, name: coat(body, folder, name)}


def coat(body, folder, name):
    g = Lines(body)
    lead = lambda z: float(np.interp(z, (2.42, 3.58), (-6.62, -7.76)))
    trail = lambda z: float(np.interp(z, (2.42, 3.58), (-8.38, -8.63)))
    ribs = list(np.arange(-2.3, -7.9, -.45))

    def sides(c, s):
        g.frames(c, ribs, .04, .96, .026, seam=3)
        g.stringers(c, -2.2, -7.9, (.2, .45, .75), .026)
        for o in SIDE.values():
            framed(c, [o], .05, .04)
        door(c, rounded([(3.06, .98), (2.98, 1.18), (2.68, 2.06), (2.10, 2.06), (2.10, .62), (2.95, .62)], [.08, .1, .1, .05, .06, .1]), .7, .006, 2.4)
        door(c, rounded([(1.18, .60), (-.66, .60), (-.66, 2.08), (1.18, 2.08)], .07), .7, .006, 2.4)     # büyük sürgülü kapı
        c.groove([(4.0, .60), (4.05, 1.0), (3.95, 1.24)], .005, 2.0)
        c.groove([(3.72, 1.32), (3.22, 1.15), (3.10, .62)], .005, 1.8)
        c.groove([(2.3, 2.36), (-3.6, 2.42)], .006, 2.2)
        for x in (.55, -.75, -1.30, -1.95, -2.45, -2.92):
            c.groove([(x, 2.44), (x, 3.38 - .16 * max(0, -x - .8))], .005, 2.0)
            c.rivets([(x - .022, 2.44), (x - .022, 3.36 - .16 * max(0, -x - .8))], .028)
        c.groove([(1.1, 2.62), (-1.35, 2.62)], .004, 1.6)
        for x, z, w, h in ((-.68, 2.52, .16, .06), (-2.15, 2.92, .22, .10), (-2.18, 2.72, .18, .12), (-2.62, 2.68, .24, .12), (-2.05, 1.92, .40, .26), (-2.45, 1.0, .24, .14), (-2.95, 1.75, .30, .22), (-1.0, 2.24, .52, .10), (1.62, .90, .34, .22), (-1.1, .98, .30, .22), (-4.3, 1.9, .30, .18), (-5.8, 2.02, .26, .16)):
            hatch(c, x, z, w, h, .02)
        port(c, -2.12, 2.82, .05)
        port(c, -1.35, 1.75, .06)
        # Dik kuyruk
        for z in (2.75, 3.05, 3.32):
            c.rivets([(lead(z) + .05, z), (trail(z), z)], .026)
        for f in (.22, .70):
            c.groove([(lead(z) + f * (trail(z) - lead(z)), z) for z in (2.48, 3.40)], .0045, 1.6)
        # Yazılar
        c.text("SAHİL KURTARMA", -4.62, 2.06, .20, NAVY, 1.0, 1.05)
        c.text("TC-HSK", -.30, 2.74, .30, NAVY, 1.0)
        z = 2.98
        c.fill(rect((lead(z) + trail(z)) / 2 - .255, (lead(z) + trail(z)) / 2 + .255, z - .17, z + .17, .01), WHITE_COAT, 1.0)
        flag(c, (lead(z) + trail(z)) / 2, z, .30, (.38, .008, .012), WHITE_COAT)
        for words, x, z, size, ink in (("KURTARMA", 2.42, .92, .026, NAVY), ("ACİL ÇIKIŞ", -.18, 1.10, .026, NAVY), ("YAKIT", -1.35, 1.86, .026, NAVY), ("DİKKAT: KUYRUK ROTORU", -6.7, 2.20, .036, (.40, .03, .02)), ("BASMAYIN", -1.1, 2.48, .024, NAVY), ("TOPRAKLAMA", 1.62, .72, .014, NAVY)):
            c.text(words, x, z, size, ink, .85)

    def top(c, s):
        for k in (1, -1):
            c.groove([(1.6, k * .50), (-3.3, k * .50)], .005, 1.8)
            c.rivets([(2.0, k * .95), (-2.2, k * .95)], .028)
            c.fill([(-.2, k * .55), (-1.3, k * .60), (-1.3, k * .80), (-.2, k * .74)], (.02, .02, .022), .6, .004)
        for x in (.55, -.75, -1.30, -1.95, -2.45, -2.92):
            c.groove([(x, -.9), (x, .9)], .005, 2.0)
        for x in ribs[3:]:
            c.rivets([(x, -.35), (x, .35)], .026)

    def bottom(c, s):
        for x in np.arange(3.6, -2.4, -.42):
            c.rivets([(x, -.95), (x, .95)], .028)
        for y in (-.5, 0, .5):
            c.rivets([(3.6, y), (-2.4, y)], .028)
        for x0, x1, y0, y1 in ((2.2, 1.6, -.4, .4), (.6, 0, -.4, .4), (-.6, -1.2, -.4, .4)):
            c.groove(rect(x1, x0, y0, y1), .005, 1.8, True)

    def nose(c, s):
        c.groove(rounded([(-.30, .62), (.30, .62), (.34, 1.02), (-.34, 1.02)], .05), .004, 1.6, True)

    def tailplane(c, s):
        for y in np.arange(-1.35, 1.4, .3):
            c.rivets([(y, -7.62), (y, -8.12)], .026)
        c.groove([(-1.42, -8.02), (1.42, -8.02)], .004, 1.6)

    line = lambda x: np.interp(x, (-8.5, -6.8, -4.0, -2.4, 0, 3.0, 4.95), (2.30, 2.02, 1.60, 1.26, 1.02, 1.02, .84)).astype(np.float32)
    band = lambda a, b: (lambda x, y, z: np.minimum(np.minimum(x + .30 * (z - 1.2) - b, a - x - .30 * (z - 1.2)), 2.33 - z))
    fin = lambda a, b: (lambda x, y, z: np.minimum(np.minimum(-(x + .98 * (z - 2.42)) - a, b + x + .98 * (z - 2.42)), z - 2.30))
    stripes = [(ORANGE, lambda x, y, z: line(x) - z), (NAVY, lambda x, y, z: .030 - np.abs(z - line(x) - .075)), (ORANGE, band(-1.50, -2.30)), (NAVY, band(-2.36, -2.52)), (ORANGE, fin(6.95, 7.45)), (NAVY, fin(7.52, 7.66)),
               (NAVY, lambda x, y, z: np.minimum(np.minimum(x - 3.62, z - line(x) - .11), .60 - np.abs(y)))]
    spec = {"color": WHITE_COAT, "faded": (.565, .565, .55), "stripes": stripes, "waves": .4, "age": .28, "rough": .27,
            "plumes": [((-3.2, s * .75, 2.74), (-6.2, s * .35, 2.35), .22, .45, .55) for s in (1, -1)], "wear": [((2.4, s * 1.1, .8), .3, .5) for s in (1, -1)] + [((.2, s * 1.13, .75), .5, .5) for s in (1, -1)]}
    whole, span = (-8.90, 4.95), (.42, 3.90)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), (-8.90, 4.95), (-1.58, 1.58), False, top), ("alt", "alt", (0, 1), (-8.90, 4.95), (-1.58, 1.58), False, bottom),
                                 ("on", "on", (1, 2), (-1.58, 1.58), (.42, 3.45), False, nose), ("stab_ust", "ust", (1, 0), (-1.53, 1.53), (-8.24, -7.38), True, tailplane), ("stab_alt", "alt", (1, 0), (-1.53, 1.53), (-8.24, -7.38), False, tailplane)], spec, 39)


MODELS = {"AW139_01": aw139}
