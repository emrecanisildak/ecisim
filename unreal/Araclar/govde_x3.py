# Eurocopter X3'ün dışı: beş palalı ana rotor, kısa kanatların ucunda iki çekici pervane, H biçimli kuyruk. Rotor çapı (12,6 m) EC155'inkidir;
# gövde hatları Commons'taki yandan uçuş fotoğrafından (nokta başına ~1,5 cm) okundu. Kanat, pervane ve kuyruk enleri göz kararıdır.
from govde_ortak import *  # noqa: F403
import ucak_genel

HUB = Vector((0, 0, 4.05))
SILVER, CYAN, INK = (.42, .44, .455), (.045, .30, .56), (.030, .032, .036)
BODY = [  # x, alt, üst, yarı en, en geniş yer, üst köşe, alt köşe, yatma
    (4.28, .98, 1.10, .06, 1.04, 2, 2, 0), (4.22, .85, 1.20, .19, 1.02, 2, 2, 0), (4.02, .73, 1.28, .33, 1.0, 2.1, 2.2, 0), (3.7, .65, 1.36, .48, .99, 2.3, 2.4, 0), (3.35, .59, 1.45, .63, 1.0, 2.5, 2.6, 0), (3.08, .56, 1.60, .74, 1.05, 2.7, 2.8, 0),
    (2.75, .54, 1.90, .85, 1.15, 3, 3, 0), (2.4, .52, 2.18, .93, 1.25, 3.4, 3.1, 0), (2.05, .51, 2.38, .98, 1.32, 3.8, 3.2, 0), (1.65, .50, 2.47, 1.01, 1.38, 4.2, 3.3, 0), (1.2, .50, 2.50, 1.03, 1.4, 4.4, 3.4, 0), (0, .50, 2.50, 1.04, 1.4, 4.4, 3.4, 0),
    (-1.2, .52, 2.48, 1.02, 1.42, 4.2, 3.3, 0), (-2.0, .63, 2.42, .95, 1.45, 3.7, 3, 0), (-2.8, .86, 2.30, .81, 1.52, 3.2, 2.7, 0), (-3.6, 1.05, 2.16, .63, 1.56, 2.8, 2.5, 0), (-4.5, 1.21, 2.04, .48, 1.6, 2.5, 2.3, 0), (-5.6, 1.35, 1.93, .345, 1.63, 2.3, 2.2, 0),
    (-6.5, 1.47, 1.87, .25, 1.67, 2.2, 2.1, 0), (-7.05, 1.55, 1.83, .17, 1.69, 2.1, 2, 0), (-7.22, 1.62, 1.76, .07, 1.69, 2, 2, 0)]
DECK = [(1.72, 2.30, 2.48, .14, 2.40, 2.2, 2, 0), (1.4, 2.25, 2.66, .42, 2.42, 2.4, 2, 0), (1.05, 2.2, 2.90, .60, 2.45, 2.5, 2, 0), (.72, 2.2, 3.18, .68, 2.5, 2.3, 2, 0), (.50, 2.2, 3.46, .68, 2.52, 1.9, 2, 0), (.32, 2.2, 3.66, .70, 2.55, 1.7, 2, 0), (.05, 2.2, 3.71, .78, 2.58, 1.65, 2, 0),
        (-.55, 2.2, 3.70, .85, 2.6, 1.75, 2, 0), (-.95, 2.2, 3.58, .88, 2.6, 2.0, 2, 0), (-1.4, 2.2, 3.37, .88, 2.6, 2.3, 2, 0), (-2.1, 2.2, 3.12, .84, 2.55, 2.6, 2, 0), (-2.8, 2.1, 2.86, .74, 2.45, 2.6, 2, 0), (-3.5, 2.0, 2.55, .57, 2.3, 2.5, 2, 0), (-4.1, 1.9, 2.26, .34, 2.1, 2.3, 2, 0), (-4.4, 1.9, 2.10, .14, 2.02, 2, 2, 0)]
SIDE = {"kapi": rounded([(2.22, 1.38), (1.26, 1.34), (1.24, 2.20), (1.36, 2.30), (1.80, 2.28), (2.08, 2.06)], [.08, .08, .08, .08, .1, .1]), "alt": rounded([(2.96, .92), (2.86, 1.22), (2.34, 1.28), (2.30, .88)], .06),
        "bir": rounded([(1.02, 1.36), (.62, 1.36), (.62, 2.26), (1.02, 2.26)], .12), "iki": rounded([(.40, 1.36), (-.06, 1.36), (-.06, 2.24), (.40, 2.24)], .12), "uc": rounded([(-.20, 1.36), (-.68, 1.36), (-.68, 2.22), (-.20, 2.22)], .12)}
PROP = (.42, 2.72, 2.12)


def island(o, k):
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = k
    return o


def fuselage():
    body = Shell(BODY, 100, .07)
    panes = [opening("yan", o, .80 if k == "kapi" else .55 if k == "alt" else .78, 1.4) for k, o in SIDE.items()]
    panes += [opening("on", rounded([(.030, 1.56), (.34, 1.54), (.58, 1.50), (.70, 1.60), (.765, 1.86), (.72, 2.08), (.52, 2.20), (.030, 2.24)], [.03, .1, .08, .08, .12, .1, .1, .03]), 1.9, 3.4),
              opening("ust", rounded([(1.86, .16), (1.84, .58), (1.48, .62), (1.44, .18)], .05), 2.28, 2.8)]
    skin = cabin_shell(body, panes, -1.6, 3.3, .045, floor=.70)
    deck = Shell(DECK, 72, .06)
    deck.solid("M_Boya")
    tree = deck.skin()
    for s in (1, -1):
        # Öne bakan yuvarlak hava ağızları, yan pencere ve egzoz
        at, ax = Vector((.86, s * .40, 2.88)), Vector((.80, s * .30, .52)).normalized()
        at = (tree.ray_cast(at + ax * 3, -ax)[0] or at) - ax * .01
        lathe([(.155, -.12), (.185, -.03), (.185, .03), (.165, .055), (.145, .03), (.135, -.06), (0, -.07)], at, "M_Boya", axis=ax, sides=40)
        lathe([(.140, .0), (.13, -.02), (0, -.03)], at, "M_MotorIc", axis=ax, sides=36)
        at, ax = (-2.10, s * .60, 2.86), (-.62, s * .78, .10)
        lathe([(.19, -.22), (.20, .0), (.215, .20), (.222, .23), (.205, .235), (.185, .03), (0, .01)], at, "M_EgzozMetal", axis=ax, sides=40)
        hoop([(.205, .02), (.25, -.07), (.255, .05), (.235, .09), (.21, .08)], at, "M_Boya", axis=ax, sides=40)
        patch(tree, "yan", rounded([(-.35, 2.62), (-.62, 2.62), (-.62, 2.80), (-.35, 2.80)], .03), "M_MatSiyah", s, .010)
        patch(tree, "yan", rounded([(-1.30, 2.70), (-1.55, 2.70), (-1.55, 2.86), (-1.30, 2.86)], .03), "M_MatSiyah", s, .010)
    return body, skin, tree


def wings():
    # Kısa kanatlar, uçta pervane dişlisi
    rows = [(.72, 2.45, .28, -.98, .20), (1.05, 2.43, .20, -.92, .17), (1.7, 2.33, .10, -.84, .145), (2.45, 2.215, .02, -.78, .14), (2.72, 2.17, .0, -.76, .13)]
    o = wing([((a, y, z), (b, y, z), t, (0, .15, -1)) for y, z, a, b, t in rows], "M_Boya", points=22, mirror=True, close=.01)
    x, y, z = PROP
    for s in (1, -1):
        Shell([(x - .02, z - .20, z + .20, .20, z, 2, 2, 0, s * y), (x - .15, z - .235, z + .235, .235, z, 2.1, 2.1, 0, s * y), (x - .6, z - .27, z + .25, .255, z, 2.2, 2.4, 0, s * y), (x - 1.2, z - .27, z + .24, .245, z, 2.2, 2.5, 0, s * y), (x - 1.7, z - .16, z + .19, .19, z + .02, 2.1, 2.2, 0, s * y), (x - 2.05, z - .03, z + .13, .10, z + .05, 2, 2, 0, s * y), (x - 2.2, z + .03, z + .08, .03, z + .055, 2, 2, 0, s * y)], 40, .09).solid("M_Boya")
        Shell([(x - .28, z - .32, z - .22, .07, z - .27, 2, 2, 0, s * y), (x - .42, z - .40, z - .10, .17, z - .26, 2.2, 2.4, 0, s * y), (x - .9, z - .42, z - .1, .19, z - .26, 2.2, 2.6, 0, s * y), (x - 1.35, z - .34, z - .1, .14, z - .24, 2.2, 2.4, 0, s * y), (x - 1.6, z - .24, z - .14, .05, z - .19, 2, 2, 0, s * y)], 32, .09).solid("M_Boya")
        lathe([(0, .055), (.022, .05), (.032, .02), (.034, 0), (0, 0)], (x - .55, s * (y + .25), z + .03), "M_KirmiziIsik" if s > 0 else "M_YesilIsik", axis=(0, s, 0), sides=14)
    blades = [(.16, .13, 0), (.24, .17, 0), (.40, .235, 0), (.65, .245, 0), (.88, .225, .0), (1, .17, .01)]
    for bone, s in (("Prop_L", 1), ("Prop_R", -1)):
        ucak_genel.propeller((x, s * y, z), 1.32, 5, blades, [(.46, 0), (.44, .03), (.36, .085), (.24, .145), (.10, .19), (0, .205), (-.03, .205)], bone=bone, twist=(52, 24), tip=0, look="M_RotorPali", way=s)
        for k in range(5):  # beyaz halkalar
            turn = Matrix.Translation((x, s * y, z)) @ Matrix.Rotation(2 * math.pi * k / 5, 4, "X")
            for q in (.36, .56, .76, .94):
                r, c = q * 1.32, float(np.interp(q, [v[0] for v in blades], [v[1] for v in blades]))
                deg = math.radians(ucak_genel.lerp(52, 24, ((q - .16) / .84) ** .75))
                d, n = Vector((math.sin(deg), 0, -s * math.cos(deg))), Vector((math.cos(deg), 0, s * math.sin(deg)))
                rows = []
                for r_ in (r - .055, r + .055):
                    m = Vector((0, r_, 0))
                    rows.append([m + d * (a * c) + n * (b * c) for a, b in ((.462, 0), (.36, .055), (.1, .078), (-.2, .058), (-.558, .006), (-.558, -.006), (-.2, -.058), (.1, -.078), (.36, -.055))])
                bm = bmesh.new()
                vs = [[bm.verts.new(p) for p in line] for line in rows]
                for i in range(9):
                    bm.faces.new((vs[0][i], vs[0][(i + 1) % 9], vs[1][(i + 1) % 9], vs[1][i]))
                for line in vs:
                    bm.faces.new(line)
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                bm.transform(turn)
                dress(add(bm, None), "M_BeyazBoya", bone)
    return o


def tail():
    half = 1.95
    o = wing([((-6.42 - .10 * abs(y), y, 1.72), (-7.12 - .16 * abs(y), y, 1.72), t, (0, 0, -1)) for y, t in ((-half, .10), (-1.0, .12), (0, .13), (1.0, .12), (half, .10))], "M_Boya", points=18, close=.01)
    island(o, 1)
    # Uçtaki dik yüzeyler: üstü geriye yatık uzun, altı kısa
    rows = [(1.12, -7.02, -7.92, .07), (1.22, -6.92, -7.94, .085), (1.72, -6.55, -7.76, .10), (1.95, -6.72, -7.72, .10), (2.5, -7.12, -7.96, .10), (3.05, -7.52, -8.20, .09), (3.18, -7.68, -8.24, .04)]
    wing([((a, half, z), (b, half, z), t, (0, 1, 0)) for z, a, b, t in rows], "M_Boya", points=20, mirror=True, close=.01)
    wing([((-5.75, 0, 1.44), (-7.0, 0, 1.58), .07, (0, 1, 0)), ((-6.12, 0, 1.02), (-7.02, 0, 1.06), .08, (0, 1, 0)), ((-6.2, 0, .95), (-7.0, 0, .98), .04, (0, 1, 0))], "M_Boya", points=14, close=.01)


def gear():
    bones["NoseWheel"] = ("Root", (2.58, 0, .20))
    lathe([(.050, .30), (.050, .62)], (2.52, 0, 0), "M_InisTakimi", sides=18)
    rod((2.52, 0, .33), (2.58, 0, .20), .034, "M_Krom", sides=14)
    rod((2.58, -.15, .20), (2.58, .15, .20), .024, "M_Celik", sides=12)
    for s in (1, -1):
        aircraft_tyre(2.58, s * .11, .20, .20, .10, .52, "NoseWheel", out=s)
        sheet([(2.85, .56), (2.20, .55), (2.26, .36), (2.78, .36)], s * .21 - .008, s * .21 + .008, "y", "M_Boya", bevel=.004)
        bones["MainWheel_" + ("L" if s > 0 else "R")] = ("Root", (-1.62, s * .98, .24))
        sheet([(-1.22, .66), (-2.05, .74), (-1.98, .40), (-1.30, .36)], s * .80 - .008, s * .80 + .008, "y", "M_Boya", bevel=.004)
    rod((-1.40, .62, .70), (-1.62, .82, .24), .050, "M_InisTakimi", sides=16, mirror=True)
    oleo((-1.80, .58, .84), (-1.64, .80, .30), .5, .042, .028, mirror=True)
    rod((-1.62, .80, .24), (-1.62, 1.0, .24), .030, "M_Celik", sides=14, mirror=True)
    aircraft_tyre(-1.62, .98, .24, .24, .16, .52, "MainWheel_L", mirror=True)


def rotor():
    rotor_bones(HUB)
    lathe([(.36, -.42), (.33, -.36), (.22, -.31), (.15, -.24)], HUB, "M_BoyaKoyu", sides=36)
    lathe([(.14, -.27), (.28, -.265), (.295, -.24), (.295, -.215), (.14, -.21)], HUB, "M_RotorGobek", sides=32)
    spin = dict(bone="Rotor")
    lathe([(.14, -.20), (.30, -.195), (.31, -.17), (.31, -.145), (.14, -.14)], HUB, "M_RotorGobek", sides=32, **spin)
    for z in (-.055, .055):
        lathe([(.08, z - .025), (.34, z - .022), (.36, z), (.34, z + .022), (.08, z + .025)], HUB, "M_RotorGobek", sides=36, **spin)
    lathe([(.36, .085), (.42, .09), (.425, .11), (.39, .16), (.27, .205), (.12, .225), (0, .23)], HUB, "M_Aluminyum" if "M_Aluminyum" in bpy.data.materials else "M_BoyaParca", sides=48, **spin)
    rows = [(.80, .06, .06, .62), (1.05, .08, .12, .34), (1.36, .10, .24, .18), (1.70, .12, .29, .125), (3.2, .12, .29, .115), (4.8, .12, .29, .10), (5.7, .12, .29, .095), (6.0, .07, .28, .085), (6.20, -.05, .26, .065), (6.30, -.13, .23, .03)]
    drop = lambda r: .036 * r - .0092 * r * r - .4 * max(0, r - 6.0) ** 1.5
    for k, own, pal in main_blades(HUB, 5, rows, lambda r: 6 - 10 * r / 6.3, drop, phase=.55, hinge=.40, band=(5.5, 5.76)):
        hull([(.28, .085, -.05), (.28, -.085, -.05), (.28, .085, .05), (.28, -.085, .05), (.54, .10, -.062), (.54, -.10, -.062), (.54, .10, .062), (.54, -.10, .062), (.90, .06, -.05), (.90, -.06, -.05), (.90, .06, .05), (.90, -.06, .05)], "M_RotorGobek", sym=False, bevel=.02, **pal)
        lathe([(.07, -.06), (.082, -.03), (.082, .03), (.07, .06)], (.35, 0, 0), "M_KaucukSiyah", sides=22, **pal)
        for x in (.76, .87):
            lathe([(.023, -.08), (.023, .08), (.014, .087), (0, .087)], (x, 0, 0), "M_Civata", sides=10, **pal)
        lathe([(.024, 0), (.043, .015), (.043, .22), (.022, .24), (.018, .34), (0, .34)], (.35, -.165, 0), "M_RotorGobek", axis=(1, .12, 0), sides=16, **pal)
        hull([(.40, .09, -.03), (.40, .09, .03), (.54, .10, -.03), (.54, .10, .03), (.32, .23, -.03), (.38, .23, -.03), (.32, .23, .02), (.38, .23, .02)], "M_RotorGobek", sym=False, bevel=.008, **pal)
        rod((.355, .22, -.02), (.26, .14, -.17), .013, "M_Celik", sides=8, **own)


def fittings(skin, deck):
    beacon((-3.05, 0, 2.76), r=.034)
    beacon((-.4, 0, .51), up=-1, r=.034)
    tail_light((-7.22, 0, 1.69), r=.024)
    # Burundaki ölçüm sondası ve destekleri
    rod((4.24, 0, 1.06), (5.35, 0, 1.24), .020, "M_BeyazBoya", end=.012, sides=14)
    for s in (1, -1):
        rod((3.98, s * .20, 1.20), (4.75, 0, 1.145), .010, "M_Celik", sides=8)
        rod((5.20, 0, 1.215), (5.20, s * .10, 1.215), .006, "M_Celik", sides=8)
        search_light((3.52, s * .26, .63), (1, 0, -.35), .070)
        wiper(skin, (.08, 1.57), (.24, 1.76), (.10, 1.64), (.42, 2.06), s)
        for x, z in ((1.38, 1.22), (-.72, 1.24)):
            handle(skin, "yan", (x + .08, z), (x - .08, z), s, .010, .033, "M_MatSiyah")
        bead(drape(skin, "yan", [(1.10, 2.36), (-.4, 2.36), (-1.7, 2.30)], s, .006, closed=False), .012, "M_BoyaKoyu", sides=5)
        louvres(deck, "yan", -1.62, -1.90, 2.62, 2.76, 5, s)
    blade_antenna(skin, "alt", 1.9, 0, 1, .16, .15)
    blade_antenna(skin, "alt", -.9, 0, 1, .16, .15)
    blade_antenna(skin, "ust", -5.2, 0, 1, .20, .17)
    rod((-3.55, .12, 1.06), (-3.95, .20, .66), .007, "M_Celik", sides=6)
    lathe([(.05, -.02), (.05, .02), (.034, .034), (0, .038)], (-6.0, 0, 1.91), "M_BeyazBoya", sides=20)


def x3(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_07", "Helikopter_07.blend")
    front = Shell(BODY, 100, .07)
    interior(source, [((2.60, -1.05, .85), (4.75, 1.05, 2.85), (-1.50, 0, -.36), .88)], front)
    looks(SILVER)
    for name, color, rough in (("M_BoyaParca", SILVER, .30), ("M_BoyaKoyu", (.045, .047, .05), .42), ("M_InisTakimi", (.45, .45, .44), .38), ("M_Jant", (.50, .50, .49), .38), ("M_BeyazBoya", (.68, .68, .67), .40), ("M_PervaneGobek", (.62, .63, .64), .25)):
        relook(name, color, rough)
    body, skin, deck = fuselage()
    wings()
    tail()
    gear()
    rotor()
    fittings(skin, deck)
    for y in (-.55, 0, .55):
        troop_seat(-.55, y, .70, 1)
    return {"paint": lambda shape, folder, name: coat(body, folder, name)}


def coat(body, folder, name):
    g = Lines(body)
    ribs = list(np.arange(-1.9, -7.0, -.42))

    def sides(c, s):
        g.frames(c, ribs, .04, .96, .026, seam=3)
        g.stringers(c, -1.9, -6.9, (.2, .5, .78), .026)
        for o in SIDE.values():
            framed(c, [o], .045, .04)
        door(c, rounded([(2.40, .66), (2.40, 1.30), (2.22, 2.02), (1.86, 2.36), (1.14, 2.36), (1.14, .66)], [.06, .08, .1, .1, .06, .06]), .7, .006, 2.4)
        door(c, rounded([(1.10, .66), (-.82, .66), (-.82, 2.34), (1.10, 2.34)], .07), .7, .006, 2.4)
        c.groove([(3.42, .62), (3.44, 1.0), (3.36, 1.42)], .005, 2.0)
        c.groove([(1.8, 2.44), (-3.9, 2.22)], .006, 2.2)
        for x in (.95, .35, -.75, -1.25, -1.70, -2.45, -3.1):
            h = float(np.interp(-x, [-r[0] for r in DECK], [r[2] for r in DECK])) - .05
            c.groove([(x, 2.5), (x, h)], .005, 2.0)
            c.rivets([(x - .022, 2.5), (x - .022, h)], .028)
        c.groove([(.8, 2.78), (-2.6, 2.70)], .004, 1.6)
        for x, z, w, h in ((-1.45, 3.05, .24, .12), (-1.35, 1.75, .40, .26), (-1.9, 1.2, .24, .14), (-2.6, 1.75, .30, .22), (1.75, .90, .34, .20), (-.4, .98, .30, .20), (-4.0, 1.62, .28, .16), (-5.2, 1.66, .24, .14)):
            hatch(c, x, z, w, h, .02)
        for z in (1.45, 2.2, 2.6, 2.9):
            c.rivets([(float(np.interp(z, (1.22, 1.72, 3.05), (-6.92, -6.55, -7.52))) - .06, z), (float(np.interp(z, (1.22, 1.72, 3.05), (-7.94, -7.76, -8.20))), z)], .026)
        c.groove([(-7.52, 1.3), (-7.42, 1.9), (-7.95, 3.05)], .004, 1.5)
        c.text("F-ZXXX", 1.72, .80, .17, INK, 1.0)
        c.text("H31", -2.32, 1.52, .30, INK, 1.0)
        c.text("X3", -.95, 3.24, .28, CYAN, 1.0)
        c.text("X3", -7.42, 2.42, .30, SNOW_, 1.0)
        for words, x, z, size in (("YAKIT", -1.35, 1.55, .026), ("DİKKAT: PERVANE", -.45, 2.42, .040), ("BASMAYIN", -1.0, 2.62, .024)):
            c.text(words, x, z, size, INK, .85)

    def top(c, s):
        for k in (1, -1):
            c.groove([(1.3, k * .48), (-3.6, k * .44)], .005, 1.8)
            c.rivets([(1.6, k * .88), (-1.9, k * .88)], .028)
            for y in (1.2, 1.7, 2.2):
                c.rivets([(.12, k * y), (-.80, k * y)], .028)
            c.groove([(-.02, k * 1.0), (-.10, k * 2.5)], .004, 1.6)
            c.groove([(-.62, k * 1.0), (-.58, k * 2.5)], .004, 1.6)
        for x in (.95, .35, -.75, -1.25, -1.70, -2.45, -3.1):
            c.groove([(x, -.85), (x, .85)], .005, 2.0)

    def bottom(c, s):
        for x in np.arange(3.2, -2.2, -.42):
            c.rivets([(x, -.85), (x, .85)], .028)
        for x0, x1 in ((1.8, 1.2), (.5, -.1), (-.6, -1.1)):
            c.groove(rect(x1, x0, -.38, .38), .005, 1.8, True)

    def nose(c, s):
        c.groove(rounded([(-.26, .80), (.26, .80), (.30, 1.14), (-.30, 1.14)], .05), .004, 1.6, True)

    def tailplane(c, s):
        for y in np.arange(-1.7, 1.8, .34):
            c.rivets([(y, -6.62), (y, -7.22)], .026)
        c.groove([(-1.9, -7.18), (1.9, -7.18)], .004, 1.6)

    line = lambda x: np.interp(x, (-7.2, -5.5, -3.9, -2.4, -1.2, 0, 2.0, 4.3), (1.66, 1.60, 1.46, 1.16, 1.02, .97, .97, 1.0)).astype(np.float32)
    wide = lambda x: np.interp(x, (-7.2, -5.0, -3.2, -1.4, 0, 2.0, 3.2), (.02, .06, .075, .045, .030, .022, .0)).astype(np.float32)
    stripes = [(CYAN, lambda x, y, z: np.minimum(wide(x) - np.abs(z - line(x)), 2.0 - np.abs(y))), ((.62, .64, .65), lambda x, y, z: np.minimum(.016 - np.abs(z - line(x) - wide(x) - .03), x + 6.5)),
               (CYAN, lambda x, y, z: np.minimum(np.minimum(.13 - np.abs(np.abs(y) - .24 - .10 * np.abs(x)), z - 2.45), np.minimum(x + .2, 1.75 - x)))]
    spec = {"color": SILVER, "faded": (.40, .42, .435), "stripes": stripes, "waves": .3, "age": .24, "rough": .26,
            "plumes": [((-2.4, s * .8, 2.86), (-5.0, s * .45, 2.0), .20, .42, .45) for s in (1, -1)], "wear": [((2.0, s * 1.0, .8), .3, .4) for s in (1, -1)]}
    whole, span = (-8.30, 4.32), (.45, 3.76)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), (-8.30, 4.32), (-3.02, 3.02), False, top), ("alt", "alt", (0, 1), (-8.30, 4.32), (-3.02, 3.02), False, bottom),
                                 ("on", "on", (1, 2), (-3.02, 3.02), (.45, 3.76), False, nose), ("stab_ust", "ust", (1, 0), (-2.0, 2.0), (-7.48, -6.36), True, tailplane), ("stab_alt", "alt", (1, 0), (-2.0, 2.0), (-7.48, -6.36), False, tailplane)], spec, 73)


SNOW_ = (.66, .67, .68)
MODELS = {"X3_01": x3}
