# Sikorsky S-64 / CH-54 vinç helikopterinin dışı, yangın söndürme tankıyla. Rotor çapı (22 m) yayımlanan değerdir; kabin, kiriş, takım ve motor yerleri
# Commons'taki ölçekli dört görünüşten (CC BY 3.0) okundu. Su tankı, hortum, boya düzeni, yazılar ve tescil göz kararıdır.
from govde_ortak import *  # noqa: F403

HUB, TAIL = Vector((0, 0, 5.70)), Vector((-12.40, -.62, 5.10))
FIRE, CREAM, NAVY = (.60, .085, .010), (.60, .59, .55), (.012, .026, .085)
CAB = [  # x, alt, üst, yarı en, orta z, köşeler, yatma
    (8.84, 1.74, 1.96, .08, 1.85, 2, 2, 0), (8.78, 1.50, 2.24, .38, 1.84, 2, 2, 0), (8.62, 1.24, 2.54, .65, 1.83, 2.2, 2.2, 0), (8.32, 1.03, 2.86, .87, 1.82, 2.5, 2.5, 0), (7.92, .89, 3.16, 1.0, 1.85, 3, 2.9, 0), (7.52, .82, 3.40, 1.07, 1.95, 3.5, 3.2, 0), (7.13, .78, 3.57, 1.11, 2.05, 4, 3.5, 0),
    (6.6, .77, 3.62, 1.13, 2.1, 4.6, 3.8, 0), (5.9, .77, 3.64, 1.13, 2.1, 5, 4, 0), (5.52, .79, 3.63, 1.11, 2.1, 5, 4, 0), (5.40, .86, 3.58, 1.04, 2.1, 5, 4, 0), (5.36, .98, 3.50, .92, 2.1, 5, 4, 0)]
BEAM = [(6.3, 3.02, 3.60, .72, 3.3, 5, 5, 0), (4.6, 3.06, 3.69, .76, 3.4, 5, 5, 0), (3.0, 3.07, 3.80, .79, 3.4, 5, 5, 0), (.5, 3.07, 3.99, .81, 3.5, 5, 5, 0), (-2.7, 3.05, 3.99, .79, 3.5, 5, 5, 0), (-5.3, 2.90, 3.80, .65, 3.3, 4.6, 4.6, 0), (-8.0, 2.85, 3.58, .45, 3.2, 4, 4, 0),
        (-10.4, 2.82, 3.40, .26, 3.1, 3.4, 3.4, 0), (-11.0, 2.85, 3.34, .19, 3.1, 3, 3, 0), (-11.25, 2.95, 3.24, .08, 3.1, 2.4, 2.4, 0)]
TANK = [(3.95, 1.45, 2.95, 1.05, 2.3, 4, 3, 0), (3.80, 1.18, 3.03, 1.24, 2.3, 5, 3.4, 0), (3.40, 1.02, 3.06, 1.34, 2.3, 6, 3.8, 0), (1.0, .98, 3.06, 1.36, 2.3, 6, 4, 0), (-2.2, .98, 3.06, 1.36, 2.3, 6, 4, 0), (-2.9, 1.04, 3.05, 1.33, 2.3, 6, 3.8, 0), (-3.25, 1.22, 3.02, 1.22, 2.3, 5, 3.4, 0), (-3.38, 1.48, 2.94, 1.05, 2.3, 4, 3, 0)]
SIDE = {"kapi": rounded([(7.66, 2.36), (6.86, 2.30), (6.84, 3.36), (7.22, 3.40), (7.42, 3.22)], [.06, .06, .08, .06, .08]), "alt": rounded([(8.42, 1.96), (7.78, 1.92), (7.74, 2.28), (8.24, 2.46)], .07),
        "orta": rounded([(6.62, 1.66), (6.28, 1.66), (6.28, 2.30), (6.62, 2.30)], .10), "arka": rounded([(6.02, 1.25), (5.56, 1.25), (5.56, 2.86), (6.02, 2.86)], .06)}


def island(o, k):
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = k
    return o


def fuselage():
    cab = Shell(CAB, 100, .075)
    panes = [opening("yan", o, .55, 1.6, bead=.012) for o in SIDE.values()]
    panes += [opening("on", rounded([(-.30, 2.56), (.30, 2.56), (.27, 3.22), (-.27, 3.22)], .05), 7.0, 8.7, False, bead=.012), opening("on", rounded([(.37, 2.55), (.86, 2.50), (.80, 3.10), (.34, 3.21)], .05), 7.0, 8.7, bead=.012)]
    skin = cabin_shell(cab, panes, 5.42, 8.55, .05, floor=1.12)
    beam = Shell(BEAM, 72, .12)
    beam.solid("M_Boya")
    tank = Shell(TANK, 84, .10)
    tank.solid("M_Boya")
    # Kabin ile kiriş arasındaki boyun ve arka pilot camının çerçevesi
    hull([(6.2, .95, 3.45), (5.42, .95, 3.42), (5.42, .80, 3.62), (6.2, .80, 3.66), (4.9, .74, 3.10), (4.9, .74, 3.62)], "M_Boya", bevel=.03)
    box(5.33, 5.372, -.78, .78, 1.28, 2.80, "M_CamKenar", bevel=.012)
    box(5.322, 5.336, -.73, .73, 1.33, 2.75, "M_KabinCam" if "M_KabinCam" in bpy.data.materials else "M_KameraCam", bevel=.01)
    return cab, skin, beam, tank


def engines():
    # Kirişin üstünde yan yana iki açık türbin
    for x0, r0, x1, look in ((3.72, .40, 3.42, "M_InisTakimi"), (3.42, .36, 2.55, "M_BoyaKoyu"), (2.55, .33, 1.65, "M_EgzozMetal")):
        lathe([(0, 0), (r0, .0), (r0 + .015, .04), (r0 + .015, x0 - x1 - .04), (r0, x0 - x1), (0, x0 - x1)], (x1, .59, 4.40), look, axis=(1, 0, 0), sides=40, mirror=True)
    lathe([(.30, -.02), (.31, .10), (.37, .22), (.46, .30), (.485, .33), (.47, .355), (.42, .33), (.33, .20), (.285, .02)], (3.70, .59, 4.40), "M_Celik", axis=(1, 0, 0), sides=48, mirror=True)
    lathe([(.29, .06), (0, .05)], (3.70, .59, 4.40), "M_MotorIc", axis=(1, 0, 0), sides=36, mirror=True)
    lathe([(0, .34), (.07, .32), (.13, .22), (.15, .06), (0, .06)], (3.70, .59, 4.40), "M_BoyaParca", axis=(1, 0, 0), sides=26, mirror=True)
    for k in range(12):
        a = 2 * math.pi * k / 12
        rod((3.80, .59 + .14 * math.cos(a), 4.40 + .14 * math.sin(a)), (3.80, .59 + .33 * math.cos(a), 4.40 + .33 * math.sin(a)), .010, "M_Celik", sides=6, mirror=True)
    for x in (3.2, 3.0, 2.78, 2.35, 2.1, 1.9):  # flanşlar
        r = .395 if x > 2.55 else .365
        lathe([(.30, -.018), (r, -.014), (r, .014), (.30, .018)], (x, .59, 4.40), "M_Celik", axis=(1, 0, 0), sides=40, mirror=True)
    for k, (z, y, r) in enumerate(((4.03, .42, .05), (4.02, .75, .04), (4.76, .50, .03), (4.72, .78, .025))):  # borular, kutular
        pipe(curve([(3.30, y, z), (2.9, y + .03, z + (.02 if k > 1 else -.03)), (2.4, y, z), (1.9, y + .02, z)]), r * .6, "M_Kablo" if k % 2 else "M_Celik", sides=8, mirror=True)
    for x, y, z, a, b, c in ((2.95, .98, 4.20, .30, .10, .22), (2.45, .95, 4.10, .24, .09, .18), (3.15, .59, 3.98, .34, .24, .12)):
        box(x - a / 2, x + a / 2, y - b / 2, y + b / 2, z - c / 2, z + c / 2, "M_BoyaParca", mirror=True, bevel=.02)
    for x in (3.30, 1.95):  # motor ayakları
        for y in (.32, .86):
            rod((x, y, 4.18), (x - .10, y * .86 + .06, 3.84), .028, "M_InisTakimi", sides=12, mirror=True)
    # Yangın bölmesi, türbin arkası ve dışa dönen egzozlar
    box(2.52, 2.56, -1.02, 1.02, 3.86, 4.86, "M_InisTakimi", bevel=.01)
    lathe([(.33, .0), (.36, -.25), (.40, -.60), (.40, -.95), (.30, -1.15), (0, -1.2)], (1.66, .59, 4.42), "M_EgzozMetal", axis=(1, 0, 0), sides=40, mirror=True)
    at, ax = (.72, .84, 4.52), Vector((-.10, 1, .03)).normalized()
    lathe([(.36, -.20), (.38, .0), (.42, .26), (.43, .30), (.41, .30), (.36, .05), (0, .02)], at, "M_EgzozMetal", axis=ax, sides=44, mirror=True)
    # Şanzıman, yağ soğutucusu, kapaklar
    hull([(.35, .62, 3.95), (-1.25, .62, 3.95), (.30, .46, 4.72), (-1.15, .50, 4.70), (.20, .40, 4.80), (-1.05, .42, 4.80)], "M_BoyaParca", bevel=.04, segments=2)
    lathe([(.62, 0), (.60, .18), (.46, .34), (.36, .55), (.30, .62)], (0, 0, 4.72), "M_InisTakimi", sides=44)
    bolts([(.55 * math.cos(a), .55 * math.sin(a), 4.91) for a in (2 * math.pi * k / 20 for k in range(20))], r=.022, axis=(0, 0, 1), look="M_Civata")
    box(-1.86, -2.62, -.42, .42, 3.97, 4.60, "M_Boya", bevel=.05)
    for k in range(9):
        box(-1.852, -1.845, -.36, .36, 4.04 + .055 * k, 4.07 + .055 * k, "M_MatSiyah")
    lathe([(.26, 0), (.26, .10), (.22, .12), (0, .12)], (-2.24, 0, 4.58), "M_MatSiyah", sides=32)
    # Kuyruk milinin borusu ve yatakları
    line = [(-1.25, 4.22), (-2.7, 4.14), (-5.3, 3.93), (-8.0, 3.71), (-10.75, 3.50)]
    for (a, za), (b, zb) in zip(line, line[1:]):
        rod((a, 0, za), (b, 0, zb), .045, "M_InisTakimi", sides=16)
    for x in np.arange(-2.9, -10.7, -1.55):
        z = float(np.interp(-x, [-p[0] for p in line], [p[1] for p in line]))
        hull([(x + .06, .10, z - .16), (x - .06, .10, z - .16), (x + .05, .065, z + .07), (x - .05, .065, z + .07)], "M_BoyaParca", bevel=.012)


def tail():
    rows = [(3.05, -10.80, -11.75, .20), (3.5, -11.08, -11.98, .20), (4.2, -11.58, -12.40, .19), (4.8, -12.00, -12.76, .18), (5.15, -12.22, -12.92, .15), (5.24, -12.34, -12.86, .06)]
    wing([((a, 0, z), (b, 0, z), t, (0, 1, 0)) for z, a, b, t in rows], "M_Boya", points=20, close=.02)
    wing([((-11.05, 0, 2.92), (-11.72, 0, 2.98), .10, (0, 1, 0)), ((-11.55, 0, 2.42), (-11.98, 0, 2.45), .10, (0, 1, 0)), ((-11.92, 0, 2.10), (-12.12, 0, 2.12), .08, (0, 1, 0))], "M_Boya", points=12, close=.01)
    pipe(curve([(-11.90, 0, 2.16), (-12.05, 0, 2.02), (-12.30, 0, 1.98)]), .035, "M_BoyaKoyu", sides=12)
    lathe([(0, .52), (.12, .48), (.24, .34), (.28, .08), (.26, -.22), (.16, -.44), (0, -.50)], (-12.42, 0, 5.12), "M_Boya", axis=(1, 0, .15), sides=30)
    lathe([(.22, .16), (.20, .30), (.14, .40), (.11, .52)], (TAIL.x, 0, TAIL.z), "M_BoyaKoyu", axis=(0, -1, 0), sides=26)
    o = wing([((-12.18 - .06 * (y - .2), y, 5.02 + .02 * y), (-13.24, y, 5.02 + .02 * y), t, (0, 0, -1)) for y, t in ((.10, .13), (1.2, .13), (2.4, .12), (3.18, .11), (3.25, .04))], "M_Boya", points=16, close=.015)
    island(o, 1)
    rod((-12.55, .12, 4.45), (-12.60, 1.55, 5.00), .045, "M_BoyaParca", sides=14)


def gear():
    # Burun takımı
    c = Vector((6.93, 0, .32))
    bones["Oleo_Nose"], bones["NoseWheel"] = ("Root", (7.02, 0, 1.10)), ("Oleo_Nose", tuple(c))
    lathe([(.11, .72), (.11, 1.02), (.14, 1.08)], (7.02, 0, 0), "M_InisTakimi", sides=22)
    rod((7.02, 0, .80), (7.02, 0, .56), .055, "M_Krom", sides=16, bone="Oleo_Nose")
    for s in (1, -1):
        pipe([(7.02, 0, .60), (7.02, s * .17, .56), (6.93, s * .17, .32)], .035, "M_InisTakimi", sides=12, bone="Oleo_Nose")
    aircraft_tyre(*c, .32, .22, .5, "NoseWheel")
    # Ana takım: kirişten aşağı ve dışa inen kollar, uçta dikme ve tekerlek
    x, y, z = -.62, 3.02, .42
    for s, side in ((1, "L"), (-1, "R")):
        bones["MainWheel_" + side] = ("Root", (x, s * y, z))
    wing([((.05, .60, 3.62), (-1.18, .60, 3.62), .30, (0, .5, .86)), ((.02, 1.10, 3.42), (-1.16, 1.10, 3.42), .30, (0, .5, .86)), ((-.18, 2.30, 2.72), (-1.06, 2.30, 2.72), .30, (0, .5, .86)), ((-.34, 2.92, 2.36), (-.92, 2.92, 2.36), .32, (0, .5, .86)), ((-.42, 3.02, 2.30), (-.84, 3.02, 2.30), .16, (0, .5, .86))], "M_Boya", points=16, mirror=True, close=.02)
    lathe([(0, 3.30), (.06, 3.26), (.10, 3.0), (.15, 2.72), (.17, 2.5), (.17, 2.0), (.14, 1.90), (.11, 1.86), (.11, 1.50)], (x, 3.02, 0), "M_Boya", sides=30, mirror=True)
    rod((x, 3.02, 1.55), (x, 3.02, 1.02), .070, "M_Krom", sides=20, mirror=True)
    lathe([(.105, .92), (.115, .96), (.115, 1.08), (.09, 1.12)], (x, 3.02, 0), "M_InisTakimi", sides=24, mirror=True)
    pipe([(x, 3.02, 1.0), (x - .02, 3.18, .90), (x, 3.21, .68), (x, 3.20, z)], .060, "M_InisTakimi", sides=14, mirror=True)
    rod((x, 3.24, z), (x, 2.98, z), .045, "M_Celik", sides=16, mirror=True)
    for p, q in (((x + .13, 3.02, 1.70), (x + .28, 3.02, 1.36)), ((x + .28, 3.02, 1.36), (x + .10, 3.02, 1.02))):
        rod(p, q, .028, "M_InisTakimi", sides=10, mirror=True)
    aircraft_tyre(x, y, z, .42, .30, .5, "MainWheel_L", mirror=True, out=-1)


def rotor():
    rotor_bones(HUB)
    lathe([(.33, -.62), (.28, -.50), (.24, -.42)], HUB, "M_BoyaKoyu", sides=32)
    lathe([(.22, -.46), (.50, -.45), (.53, -.42), (.53, -.37), (.22, -.36)], HUB, "M_RotorGobek", sides=40)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .4
        rod(HUB + Vector((.50 * math.cos(a), .50 * math.sin(a), -.95)), HUB + Vector((.46 * math.cos(a), .46 * math.sin(a), -.42)), .035, "M_Celik", sides=10)
    spin = dict(bone="Rotor")
    lathe([(.22, -.35), (.56, -.34), (.58, -.31), (.58, -.27), (.22, -.26)], HUB, "M_RotorGobek", sides=40, **spin)
    for z in (-.17, .17):
        lathe([(.12, z - .04), (.56, z - .035), (.60, z - .01), (.60, z + .015), (.56, z + .035), (.12, z + .04)], HUB, "M_RotorGobek", sides=44, **spin)
    lathe([(.17, -.2), (.17, .2)], HUB, "M_RotorGobek", sides=28, **spin)
    lathe([(.56, .24), (.61, .25), (.62, .28), (.54, .38), (.36, .47), (.16, .51), (0, .515)], HUB, "M_BoyaParca", sides=52, **spin)
    rows = [(1.55, .10, .10, .60), (1.85, .14, .20, .32), (2.35, .20, .50, .15), (2.75, .22, .66, .125), (5.0, .22, .66, .12), (8.0, .22, .66, .12), (10.5, .22, .66, .12), (10.92, .20, .66, .10), (11.0, .12, .56, .04)]
    for k, own, pal in main_blades(HUB, 6, rows, lambda r: 8 - 12 * r / 11.0, lambda r: .030 * r - .0062 * r * r, phase=.0, hinge=.62, band=(9.9, 10.35)):
        lathe([(.10, -.19), (.12, -.16), (.12, .16), (.10, .19), (0, .20)], (.52, 0, 0), "M_Civata", sides=22, **own)
        hull([(.50, .12, -.09), (.50, -.12, -.09), (.50, .12, .09), (.50, -.12, .09), (.80, .13, -.10), (.80, -.13, -.10), (.80, .13, .10), (.80, -.13, .10)], "M_RotorGobek", sym=False, bevel=.025, **pal)
        lathe([(.105, .0), (.12, .03), (.12, .62), (.095, .66), (.095, .86)], (.78, 0, 0), "M_RotorGobek", axis=(1, 0, 0), sides=24, **pal)
        for x in (1.52, 1.72):
            lathe([(.036, -.11), (.036, .11), (.022, .12), (0, .12)], (x, 0, 0), "M_Civata", sides=12, **pal)
        lathe([(.05, 0), (.075, .02), (.075, .36), (.035, .40), (.026, .62), (0, .62)], (.56, -.26, 0), "M_RotorGobek", axis=(1, .16, 0), sides=18, **pal)
        hull([(.85, .10, -.04), (.85, .10, .04), (1.05, .10, -.04), (1.05, .10, .04), (.70, .40, -.05), (.80, .40, -.05), (.70, .40, .03), (.80, .40, .03)], "M_RotorGobek", sym=False, bevel=.012, **pal)
        rod((.74, .38, -.04), (.50, .24, -.30), .020, "M_Celik", sides=10, **own)
    out = Vector((0, -1, 0))
    bones["TailRotor"] = ("Root", tuple(TAIL))
    lathe([(.12, -.14), (.15, -.05), (.15, .06), (.11, .10), (.08, .17), (0, .18)], TAIL, "M_RotorGobek", axis=out, sides=26, bone="TailRotor")
    rows = [(.36, .07, .07, .45), (.56, .09, .16, .20), (.80, .10, .39, .12), (1.6, .10, .39, .11), (2.36, .10, .39, .10), (2.42, .06, .37, .07), (2.44, .02, .34, .03)]
    for e, t, base in tail_blades(TAIL, out, (28, 118, 208, 298), rows, lambda r: 11 - 6 * r / 2.44, band=(1.85, 2.0, 2.15, 2.30), sense=1):
        m = frame(e, t, out, base)
        box(.05, .48, -.075, .075, -.035, .035, "M_RotorGobek", move=m, bevel=.012, bone="TailRotor")
        rod(TAIL + out * .15 + e * .08, base + e * .42 + t * .12, .015, "M_Celik", sides=8, bone="TailRotor")


def fittings(skin, beam, tank):
    deck, box_ = beam.skin(), tank.skin()
    side_lights(-.62, 3.10, 2.72)
    beacon((-3.3, 0, 3.97))
    beacon((4.4, 0, 3.05), up=-1)
    tail_light((-13.26, 1.6, 5.05))
    for s in (1, -1):
        wiper(skin, (s * .06, 2.52), (s * .20, 2.70), (s * .05, 2.60), (s * .24, 3.10))
        search_light((7.9, s * .52, .84), (.8, 0, -.5), .10)
        for z in (1.05, 1.45, 1.85, 2.25):  # kapı önündeki basamaklar
            handle(skin, "yan", (6.76, z), (6.52, z), s, .013, .07, "M_BoyaKoyu")
        rod((6.84, s * 1.16, 1.20), (6.84, s * 1.16, 2.22), .014, "M_BoyaKoyu", sides=8)
        q = drape(skin, "yan", [(8.25, 1.55)], s, 0, closed=False)[0]
        pipe([q, q + Vector((.02, s * .12, 0)), q + Vector((.08, s * .13, 0))], .014, "M_Celik", sides=8)
        lathe([(.016, 0), (.016, .22), (.008, .26), (0, .26)], q + Vector((.08, s * .13, 0)), "M_Celik", axis=(1, 0, 0), sides=8)
        for x in (3.1, 1.1, -.9, -2.6):  # tankı kirişe bağlayan askılar
            hull([(x + .10, s * .80, 3.30), (x - .10, s * .80, 3.30), (x + .10, s * .84, 3.30), (x - .10, s * .84, 3.30), (x + .07, s * .92, 2.98), (x - .07, s * .92, 2.98), (x + .07, s * .97, 2.98), (x - .07, s * .97, 2.98)], "M_InisTakimi", sym=False, bevel=.01)
    # Tankın kapakları, taşma bacası, dolum hortumu
    for x0, x1 in ((3.0, 1.45), (1.35, -.20), (-.30, -1.85)):
        o = rect(x1, x0, .06, .74, .05)
        for s in (1, -1):
            patch(box_, "alt", [(x, s * y) for x, y in o], "M_BoyaParca", 1, .012)
    for x in (2.6, .2, -2.0):
        lathe([(.20, 0), (.20, .16), (.17, .19), (0, .19)], (x, 0, 3.03 if x < 0 else 3.0), "M_BoyaParca", sides=26)
    hose = curve([(-1.6, 1.36, 2.72), (-1.65, 1.62, 2.66), (-1.66, 1.70, 2.35), (-1.60, 1.70, 1.60), (-1.55, 1.70, .95), (-1.50, 1.70, .72)])
    pipe(hose, .115, "M_MatSiyah", sides=18)
    lathe([(.13, .10), (.17, .06), (.19, -.06), (.19, -.22), (.12, -.25), (0, -.25)], hose[-1], "M_BoyaKoyu", sides=26)
    for k in range(3, len(hose) - 1, 2):
        d = (Vector(hose[k + 1]) - Vector(hose[k])).normalized()
        lathe([(.115, -.018), (.128, -.012), (.128, .012), (.115, .018)], hose[k], "M_BoyaKoyu", axis=d, sides=18)
    for z in (2.4, 1.3):
        rod((-1.62, 1.34, z), (-1.62, 1.62, z), .022, "M_InisTakimi", sides=10)
    for x, h in ((2.2, .30), (-6.2, .34)):
        blade_antenna(deck, "ust" if x < 0 else "alt", x if x < 0 else 4.75, 0, 1, h, .24)
    lathe([(.022, 0), (.014, .08), (.005, .14), (.004, 1.5), (0, 1.5)], (-4.2, .2, 3.88), "M_MatSiyah", axis=(-.4, .1, .9), sides=6)


def s64(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_07", "Helikopter_07.blend")
    front = Shell(CAB, 100, .075)
    interior(source, [((2.60, -1.05, .85), (4.75, 1.05, 2.85), (3.72, 0, .56), 1.0)], front)
    looks(FIRE)
    for name, color, rough in (("M_BoyaParca", (.42, .42, .40), .40), ("M_BoyaKoyu", (.045, .047, .05), .45), ("M_InisTakimi", (.36, .36, .35), .42), ("M_Jant", (.40, .40, .39), .4)):
        relook(name, color, rough)
    cab, skin, beam, tank = fuselage()
    engines()
    tail()
    gear()
    rotor()
    fittings(skin, beam, tank)
    return {"paint": lambda shape, folder, name: coat(cab, beam, tank, folder, name)}


def coat(cab, beam, tank, folder, name):
    g, h, t = Lines(cab), Lines(beam), Lines(tank)
    lead = lambda z: float(np.interp(z, (3.05, 4.8), (-10.80, -12.0)))
    trail = lambda z: float(np.interp(z, (3.05, 4.8), (-11.75, -12.76)))
    ribs = list(np.arange(4.9, -10.9, -.62))

    def sides(c, s):
        g.frames(c, (8.1, 7.72, 6.76, 6.2, 5.48), .04, .96, .034, seam=2)
        h.frames(c, ribs, .05, .95, .034, seam=3)
        h.stringers(c, 5.0, -10.8, (.12, .5, .88), .034)
        t.frames(c, np.arange(3.3, -3.2, -.55), .05, .95, .036, double=True)
        for o in SIDE.values():
            framed(c, [o], .05, .045)
        door(c, rounded([(7.80, .98), (7.74, 2.26), (7.30, 3.48), (6.74, 3.48), (6.74, .98)], .08), .8, .007, 2.6)
        for x, z, w, k in ((8.2, 1.32, .30, .22), (6.35, 1.10, .34, .30), (3.6, 3.42, .5, .24), (-1.7, 3.55, .5, .3), (-3.9, 3.35, .5, .3), (-7.0, 3.25, .4, .22)):
            hatch(c, x, z, w, k, .03)
        for z in (3.5, 4.0, 4.5):
            c.rivets([(lead(z) + .08, z), (trail(z), z)], .034)
        c.groove([(lead(z) + .30 * (trail(z) - lead(z)), z) for z in (3.4, 4.9)], .006, 1.8)
        c.text("ORMAN YANGINLARI", 1.62, 2.40, .30, CREAM, 1.0, 1.06)
        c.text("10.000 LİTRE", 1.62, 1.75, .17, CREAM, 1.0, 1.05)
        c.text("TC-HVN", -5.05, 3.34, .34, NAVY, 1.0)
        c.text("07", 5.86, 3.20, .32, NAVY, 1.0)
        z = 4.35
        flag(c, (lead(z) + trail(z)) / 2, z, .36, (.40, .008, .012), CREAM)
        for words, x, z, size, ink in (("KURTARMA", 7.25, 2.14, .040, NAVY), ("DİKKAT: KUYRUK ROTORU", -9.7, 3.10, .055, NAVY), ("BASMAYIN", 3.9, 3.62, .035, NAVY)):
            c.text(words, x, z, size, ink, .9)

    def top(c, s):
        for k in (1, -1):
            c.rivets([(4.8, k * .66), (-5.0, k * .56)], .034)
            c.fill([(4.5, k * .30), (3.95, k * .30), (3.95, k * .62), (4.5, k * .62)], (.02, .02, .022), .6, .004)
            c.fill([(-2.8, k * .22), (-6.5, k * .20), (-6.5, k * .44), (-2.8, k * .58)], (.02, .02, .022), .6, .004)
        for x in ribs:
            w = beam.at(x)[2]
            c.rivets([(x, -w), (x, w)], .034)

    def bottom(c, s):
        for x in np.arange(8.2, 5.6, -.42):
            c.rivets([(x, -.9), (x, .9)], .034)
        for x0, x1 in ((3.0, 1.45), (1.35, -.20), (-.30, -1.85)):
            c.groove(rect(x1, x0, -.78, .78), .007, 2.2, True)

    def nose(c, s):
        c.groove(rounded([(-.55, 1.15), (.55, 1.15), (.60, 1.95), (-.60, 1.95)], .08), .006, 1.8, True)
        c.text("07", 0, 1.56, .40, NAVY, 1.0)

    def tailplane(c, s):
        for y in np.arange(.4, 3.2, .4):
            c.rivets([(y, -12.3), (y, -13.2)], .034)
        c.groove([(.25, -12.95), (3.2, -12.95)], .005, 1.6)

    sweep = lambda x, z: x - .55 * (z - 2.0)
    stripes = [(CREAM, lambda x, y, z: np.minimum(np.minimum(sweep(x, z) - 6.02, 6.46 - sweep(x, z)), x - 5.2)), (NAVY, lambda x, y, z: np.minimum(np.minimum(sweep(x, z) - 5.84, 5.94 - sweep(x, z)), x - 5.2)),
               (CREAM, lambda x, y, z: np.minimum(np.minimum(.42 - np.abs(z - 2.44 - 0 * x), 4.2 - x), np.minimum(x + 3.6, -np.ones_like(x)))), (CREAM, lambda x, y, z: np.minimum(np.minimum(-4.2 - x, x + 6.1), z - 2.6)),
               (CREAM, lambda x, y, z: np.minimum(np.minimum(z - 3.95, 4.78 - z), -10.9 - x)), (NAVY, lambda x, y, z: np.minimum(z - 4.86, -10.9 - x))]
    spec = {"color": FIRE, "faded": (.60, .10, .018), "stripes": stripes, "waves": .5, "age": .42, "rough": .34,
            "plumes": [((.6, s * 1.0, 4.4), (-4.5, s * .70, 3.6), .5, .55, .8) for s in (1, -1)] + [((2.0, 0, 1.0), (-2.6, 0, 1.0), .7, .35, .4)],
            "wear": [((7.2, s * 1.1, 1.2), .5, .6) for s in (1, -1)] + [((.5, s * 1.3, 1.3), 1.2, .5) for s in (1, -1)]}
    whole, span = (-13.35, 8.95), (.72, 5.40)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), (-13.35, 8.95), (-3.15, 3.15), False, top), ("alt", "alt", (0, 1), (-13.35, 8.95), (-3.15, 3.15), False, bottom),
                                 ("on", "on", (1, 2), (-3.15, 3.15), (.72, 5.40), False, nose), ("stab_ust", "ust", (1, 0), (0.0, 3.35), (-13.32, -12.10), True, tailplane), ("stab_alt", "alt", (1, 0), (0.0, 3.35), (-13.32, -12.10), False, tailplane)], spec, 83)


MODELS = {"S64_01": s64}
