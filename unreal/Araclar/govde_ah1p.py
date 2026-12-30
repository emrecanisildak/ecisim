# AH-1P Cobra'nın dışı (düz camlı kanopi). Rotor, kuyruk rotoru, kızak ve kanat noktalarının yeri sim-core/data/entities/ah1p.json ile aynıdır;
# gövde hatları Commons'taki AH-1S görünüş çiziminden okundu (hata ~5 cm). Küçük parçalar, yazılar ve numara göz kararıdır. z=0 kızağın altıdır.
from govde_ortak import *  # noqa: F403

HUB, TAIL = Vector((0, 0, 3.53)), Vector((-8.146, -.377, 2.654))
_rows = [  # x, alt, alt yarı en, yarı en, alt köşe z, eşik z, üst yarı en, üst
    (4.10, .95, .15, .22, 1.04, 1.27, .11, 1.39), (3.95, .895, .20, .29, 1.02, 1.34, .16, 1.46), (3.65, .815, .245, .36, .99, 1.44, .25, 1.59), (3.44, .77, .265, .385, .97, 1.50, .305, 1.68), (3.10, .70, .275, .405, .94, 1.575, .305, 2.05), (2.60, .565, .28, .42, .88, 1.655, .31, 2.25),
    (2.15, .52, .28, .43, .85, 1.72, .315, 2.42), (1.50, .52, .285, .44, .85, 1.81, .32, 2.44), (0.80, .52, .29, .45, .85, 1.93, .335, 2.45), (0.45, .52, .29, .455, .85, 2.0, .36, 2.44), (-0.5, .52, .29, .455, .85, 2.05, .38, 2.42), (-1.4, .52, .285, .44, .85, 2.02, .36, 2.33),
    (-1.9, .575, .27, .42, .88, 1.95, .335, 2.275), (-2.48, .645, .25, .39, .93, 1.88, .30, 2.265), (-2.56, .655, .245, .385, .94, 1.46, .22, 1.67), (-4.0, .80, .20, .31, 1.03, 1.43, .175, 1.63), (-5.5, .955, .15, .235, 1.12, 1.42, .135, 1.61), (-6.9, 1.10, .11, .165, 1.22, 1.42, .095, 1.60),
    (-7.7, 1.19, .07, .11, 1.28, 1.42, .065, 1.56), (-7.96, 1.26, .045, .075, 1.32, 1.41, .045, 1.49)]
BODY = [(x, (b, low, .05), (w, z1, .14), (w, sill, .035), (t, high, .04)) for x, low, b, w, z1, sill, t, high in _rows]
CROWN = [  # şanzıman kaportası
    (.80, 2.36, 2.48, .13, 2.42, 2.4, 2, 0), (.70, 2.3, 2.66, .25, 2.4, 3, 2, .06), (.52, 2.25, 2.83, .315, 2.4, 3.8, 2, .08), (0, 2.2, 2.87, .335, 2.4, 4.4, 2, .08), (-.8, 2.2, 2.85, .335, 2.4, 4.4, 2, .08), (-1.24, 2.2, 2.80, .32, 2.38, 4, 2, .08), (-1.52, 2.15, 2.54, .29, 2.3, 3.4, 2, .06), (-1.88, 2.1, 2.27, .22, 2.2, 3, 2, 0)]
COWL = [  # motorun yan kaportası, önü hava ağzı
    (-.26, 1.67, 2.27, .165, 1.97, 5, 5, 0, .39), (-.34, 1.62, 2.32, .185, 1.97, 4.4, 4.4, 0, .39), (-.8, 1.57, 2.40, .20, 1.98, 3.6, 3.6, 0, .38), (-1.3, 1.60, 2.37, .185, 1.98, 3.2, 3.2, 0, .365), (-1.75, 1.68, 2.27, .13, 1.96, 3, 3, 0, .345), (-1.96, 1.78, 2.14, .06, 1.95, 2.6, 2.6, 0, .345)]
SIDE = {"on": rounded([(3.40, 1.66), (3.03, 2.0), (2.17, 2.335), (2.17, 1.755), (3.29, 1.575)], [.03, .04, .04, .04, .03]),
        "arka": rounded([(2.07, 2.355), (.86, 2.37), (.84, 2.17), (1.0, 1.945), (2.07, 1.77)], [.04, .04, .05, .05, .04])}


def fuselage():
    body = Loft(BODY, 0.08)
    panes = [opening("yan", o, .2, 1.0) for o in SIDE.values()]
    panes += [opening("on", rounded([(-.27, 1.755), (.27, 1.755), (.265, 2.0), (-.265, 2.0)], .025), 2.95, 3.7, False)]
    panes += [opening("ust", rounded([(a, -.262), (a, .262), (b, .262), (b, -.262)], .03), 2.1, 2.7, False) for a, b in ((3.02, 2.20), (2.10, .92))]
    skin = cabin_shell(body, panes, .82, 3.44, .03, floor=.96)
    crown = Shell(CROWN, 48, .07)
    crown.solid("M_Boya")
    hull([(.62, .22, 2.875), (.30, .34, 2.875), (-.9, .35, 2.862), (-1.36, .20, 2.855), (.62, .22, 2.90), (.30, .34, 2.90), (-.9, .35, 2.887), (-1.36, .20, 2.88)], "M_Boya", bevel=.008)
    Shell(COWL, 44, .08).solid("M_Boya", mirror=True)
    # Hava ağızları: karanlık boşluk, önünde ızgara
    box(-.262, -.250, .255, .525, 1.70, 2.24, "M_MotorIc", mirror=True)
    for k in range(9):
        box(-.262, -.236, .26, .52, 1.725 + k * .0605, 1.737 + k * .0605, "M_BoyaKoyu", mirror=True)
    for y in (.255, .39, .525):
        box(-.264, -.232, y - .008, y + .008, 1.69, 2.25, "M_BoyaKoyu", mirror=True)
    # Yağ soğutucusunun önündeki ağız, şanzımanın önündeki havalandırma
    lathe([(.0, -.10), (.055, -.09), (.085, -.03), (.09, .06), (.075, .075), (.06, .03), (0, .02)], (.74, 0, 2.70), "M_BoyaParca", axis=(1, 0, 0), sides=24)
    # Egzoz: halkalı ısı kalkanı
    c = (0, 0, 2.0)
    lathe([(.24, -2.44), (.265, -2.50), (.26, -2.70), (.245, -2.76)], c, "M_BoyaKoyu", axis=(1, 0, 0), sides=44)
    ring = []
    for k in range(9):
        x = -2.76 - .038 * k
        ring += [(.232, x), (.25, x - .008), (.25, x - .026), (.232, x - .034)]
    lathe(ring + [(.255, -3.10), (.262, -3.13), (.245, -3.135), (.20, -2.80), (0, -2.79)], c, "M_EgzozMetal", axis=(1, 0, 0), sides=44)
    lathe([(.075, -2.78), (.11, -2.86), (.06, -3.02), (0, -3.05)], c, "M_EgzozMetal", axis=(1, 0, 0), sides=20)
    # Motorun üst kaportasındaki hava kapağı
    hull([(-1.98, .19, 2.25), (-2.38, .19, 2.25), (-1.99, .16, 2.38), (-2.36, .16, 2.38)], "M_Boya", bevel=.02)
    return body, skin, crown.skin()


def wings():
    o = wing([((.60 - .15 * abs(y), y, 1.47), (-.62 + .12 * abs(y), y, 1.44), t, (0, 0, 1)) for y, t in ((-1.575, .06), (-1.55, .15), (-1.45, .175), (-.4, .22), (.4, .22), (1.45, .175), (1.55, .15), (1.575, .06))], "M_Boya", points=16, close=.02)
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = 2
    for y in (1.08, 1.52):
        hull([(.25, y - .045, 1.38), (.25, y + .045, 1.38), (-.35, y - .045, 1.38), (-.35, y + .045, 1.38), (.18, y - .035, 1.245), (.18, y + .035, 1.245), (-.28, y - .035, 1.245), (-.28, y + .035, 1.245)], "M_BoyaParca", sym=False, mirror=True, bevel=.012)
    for s, side in ((1, "L"), (-1, "R")):
        # İç nokta: 19'luk roket kovanı
        at, bone = (.0, s * 1.08, 1.035), "StoreIn_" + side
        bones[bone] = ("Root", at)
        lathe([(0, .74), (.10, .74), (.195, .735), (.205, .72), (.205, -.80), (.16, -.86), (0, -.86)], at, "M_BoyaParca", axis=(1, 0, 0), sides=36, bone=bone)
        for n, r in ((1, 0), (6, .078), (12, .150)):
            for k in range(n):
                a = 2 * math.pi * k / n
                lathe([(.032, 0), (.032, .006), (0, .006)], (at[0] + .738, at[1] + r * math.cos(a), at[2] + r * math.sin(a)), "M_MotorIc", axis=(1, 0, 0), sides=12, bone=bone)
        # Dış nokta: dört tüplü fırlatıcı
        for row, col, z, y in ((1, 1, 1.155, -.125), (1, 2, .915, -.125), (2, 1, 1.155, .125), (2, 2, .915, .125)):
            bone, q = f"StoreAT{row}{col}_{side}", (0, s * (1.52 + y), z)
            bones[bone] = ("Root", q)
            lathe([(0, .855), (.082, .855), (.092, .85), (.092, .60), (.084, .595), (.084, -.92), (.070, -.925), (.070, -1.22), (.060, -1.225), (.058, -1.0), (0, -1.0)], q, "M_BoyaKoyu", axis=(1, 0, 0), sides=24, bone=bone)
            lathe([(.078, .853), (.078, .858), (0, .862)], q, "M_MatSiyah", axis=(1, 0, 0), sides=20, bone=bone)
            lathe([(.0855, .40), (.0855, .35)], q, "M_PervaneUc", axis=(1, 0, 0), sides=24, bone=bone)
        for x in (.62, .02):
            box(x - .035, x + .035, s * 1.52 - .235, s * 1.52 + .235, .805, 1.265, "M_BoyaParca", bevel=.025, bone=f"StoreAT11_{side}")


def tail():
    rows = [(1.30, -7.05, -7.97, .12), (1.55, -6.88, -8.13, .125), (2.0, -7.34, -8.42, .125), (2.4, -7.76, -8.68, .125), (2.8, -8.18, -8.94, .12), (2.97, -8.38, -9.05, .10), (3.05, -8.56, -9.09, .04)]
    wing([((a, 0, z), (b, 0, z), t, (0, 1, 0)) for z, a, b, t in rows], "M_Boya", points=18, close=.015)
    # Kuyruk mili tüneli, ara dişli kutusu ve rotorun dişli kutusu
    Shell([(x, z - .10, z + .06, .075, z - .02, 2.6, 2, .1) for x, z in ((-2.62, 1.665), (-4, 1.625), (-5.5, 1.605), (-6.75, 1.60), (-7.05, 1.68))], 24, .3).solid("M_Boya")
    lathe([(0, .24), (.07, .22), (.115, .10), (.12, -.08), (.09, -.34), (.04, -.56), (0, -.60)], (-8.17, -.03, 2.66), "M_Boya", axis=(1, 0, 0), sides=26)
    lathe([(.11, .08), (.095, .14), (.07, .20), (.06, .30)], (TAIL.x, 0, TAIL.z), "M_BoyaKoyu", axis=(0, -1, 0), sides=22)
    pipe(curve([(-7.75, 0, 1.24), (-8.05, 0, 1.10), (-8.35, 0, .97), (-8.58, 0, .885)]), .022, "M_InisTakimi", sides=10)
    for bone, s in (("Stab_L", 1), ("Stab_R", -1)):
        bones[bone] = ("Root", (-5.22, .18 * s, 1.31))
        o = wing([((-4.95, s * y, 1.31), (-5.74, s * y, 1.31), t, (0, 0, -1)) for y, t in ((.10, .13), (.5, .13), (.95, .12), (1.04, .09), (1.065, .04))], "M_Boya", bone=bone, points=16, close=.015)
        mark = o.data.attributes.new("ada", "INT", "FACE")
        for a in mark.data:
            a.value = 1


def skids():
    y = 1.118
    pipe(curve([(2.28, y, .27), (2.20, y, .16), (2.02, y, .075), (1.80, y, .055), (1.3, y, .052), (-1.0, y, .052), (-1.22, y, .07), (-1.36, y, .13)]), .052, "M_InisTakimi", sides=16, mirror=True)
    for x0, x1 in ((1.10, 1.20), (-.93, -.80)):
        pipe(curve([(x0, .20, .565), (x0, .50, .56), (x0 + .2 * (x1 - x0), .78, .47), (x0 + .6 * (x1 - x0), .98, .29), (x1, y, .07)]), .045, "M_InisTakimi", sides=14, mirror=True)
        hull([(x1 + .13, y - .055, .06), (x1 + .13, y + .055, .06), (x1 - .13, y - .055, .06), (x1 - .13, y + .055, .06), (x1 + .06, y - .055, .125), (x1 + .06, y + .055, .125), (x1 - .06, y - .055, .125), (x1 - .06, y + .055, .125)], "M_InisTakimi", sym=False, mirror=True, bevel=.012)
        hull([(x0 + .09, .34, .50), (x0 - .09, .34, .50), (x0 + .09, .46, .52), (x0 - .09, .46, .52), (x0 + .07, .34, .66), (x0 - .07, .34, .66), (x0 + .07, .455, .66), (x0 - .07, .455, .66)], "M_Boya", sym=False, mirror=True, bevel=.02)
    for x in (1.7, .3, -.5):
        box(x - .17, x + .17, y - .035, y + .035, -.002, .012, "M_Celik", bevel=.003, mirror=True)


def gun_and_eyes():
    # 20 mm üç namlulu taret
    bones["Turret"], bones["TurretEl"] = ("Root", (2.82, 0, .72)), ("Turret", (2.86, 0, .53))
    lathe([(.27, .06), (.275, .0), (.265, -.05), (.22, -.10), (.10, -.12)], (2.82, 0, .72), "M_BoyaParca", sides=36, bone="Turret")
    for s in (1, -1):
        hull([(2.98, s * .13, .66), (2.70, s * .13, .66), (2.98, s * .19, .66), (2.70, s * .19, .66), (2.93, s * .12, .47), (2.78, s * .12, .47), (2.93, s * .17, .47), (2.78, s * .17, .47)], "M_BoyaParca", sym=False, bevel=.015, bone="Turret")
    how = dict(bone="TurretEl")
    box(2.60, 3.10, -.10, .10, .43, .62, "M_BoyaKoyu", bevel=.03, **how)
    lathe([(.085, 0), (.09, .06), (.075, .12), (.075, .22), (.05, .25)], (3.08, 0, .53), "M_MatSiyah", axis=(1, 0, 0), sides=24, **how)
    for k in range(3):
        a = 2 * math.pi * k / 3 + math.pi / 2
        lathe([(.019, 0), (.016, .6), (.015, 1.22), (.009, 1.22), (.009, 1.1), (0, 1.1)], (3.20, .044 * math.cos(a), .53 + .044 * math.sin(a)), "M_Celik", axis=(1, 0, 0), sides=12, **how)
    for x in (3.62, 4.22):
        lathe([(.03, -.012), (.068, -.012), (.068, .012), (.03, .012)], (x, 0, .53), "M_MatSiyah", axis=(1, 0, 0), sides=20, **how)
    pipe(curve([(2.66, .10, .56), (2.56, .20, .62), (2.54, .22, .74), (2.62, .18, .84)]), .040, "M_BoyaKoyu", sides=10, bone="Turret")
    # Burundaki nişan kamerası: dönen küt tambur, iki cam
    bones["Camera"], bones["CameraEl"] = ("Root", (4.02, 0, 1.15)), ("Camera", (4.02, 0, 1.15))
    lathe([(.0, -.235), (.17, -.23), (.205, -.205), (.215, -.15), (.215, .14), (.205, .19), (.16, .215), (0, .22)], (4.02, 0, 1.15), "M_BoyaParca", sides=40, bone="Camera")
    hull([(4.10, .19, .955), (4.10, .19, 1.33), (4.245, .165, .985), (4.245, .165, 1.31)], "M_BoyaParca", bevel=.015, bone="Camera")
    for y0, y1, r in ((-.145, -.015, .02), (.02, .145, .05)):
        o = [(y, z) for y, z in rounded([(y0, 1.02), (y1, 1.02), (y1, 1.28), (y0, 1.28)], r)]
        sheet([(a, b) for a, b in o], 4.236, 4.252, "x", "M_KameraCam", bone="CameraEl")
    bolts([(4.248, y, z) for y in (-.155, .155) for z in (1.0, 1.10, 1.20, 1.30)], r=.007, axis=(1, 0, 0), look="M_Civata", bone="Camera")


def rotor():
    rotor_bones(HUB)
    lathe([(.17, -.66), (.15, -.60), (.115, -.57), (.105, -.50)], HUB, "M_BoyaKoyu", sides=32)
    lathe([(.11, -.52), (.23, -.515), (.245, -.49), (.245, -.465), (.11, -.46)], HUB, "M_RotorGobek", sides=32)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .3
        rod(HUB + Vector((.25 * math.cos(a), .25 * math.sin(a), -.68)), HUB + Vector((.225 * math.cos(a), .225 * math.sin(a), -.49)), .016, "M_Celik", sides=8)
    spin = dict(bone="Rotor")
    lathe([(.066, -.56), (.066, .08), (.09, .09), (.09, .13), (.06, .15), (.05, .19), (0, .20)], HUB, "M_Celik", sides=28, **spin)
    lathe([(.12, -.455), (.26, -.45), (.27, -.43), (.27, -.405), (.12, -.40)], HUB, "M_RotorGobek", sides=32, **spin)
    # Sallanan göbek ve kapı menteşeli yoke
    box(-.13, .13, -.20, .20, HUB.z - .085, HUB.z + .075, "M_RotorGobek", bevel=.025, **spin)
    for s in (1, -1):
        lathe([(.055, -.05), (.065, -.03), (.065, .03), (.055, .05), (0, .055)], (0, s * .21, HUB.z), "M_Civata", axis=(0, s, 0), sides=20, **spin)
    rows = [(.84, .10, .10, .46), (1.02, .13, .16, .30), (1.26, .172, .40, .15), (1.42, .172, .514, .105), (2.6, .172, .514, .095), (4.0, .172, .514, .095), (5.5, .172, .514, .09), (6.25, .172, .514, .085), (6.62, .14, .40, .08), (6.69, .11, .36, .06), (6.706, .06, .32, .03)]
    for k, own, pal in main_blades(HUB, 2, rows, lambda r: 7 - 10 * r / 6.706, lambda r: .046 * r - .0050 * r * r, hinge=.36, band=(6.02, 6.18)):
        sheet([(.06, -.14), (.06, .14), (.34, .15), (.50, .11), (.88, .09), (.88, -.09), (.50, -.11), (.34, -.15)], -.026, .026, "z", "M_Celik", bevel=.006, **own)
        for z in (-.055, .055):
            sheet([(.34, -.12), (.34, .12), (.62, .15), (1.02, .11), (1.02, -.11), (.62, -.15)], z - .014, z + .014, "z", "M_RotorGobek", bevel=.004, **pal)
        for y in (-.09, 0, .09):
            lathe([(.022, -.085), (.022, .085), (.014, .092), (0, .092)], (.42, y, 0), "M_Civata", sides=10, **pal)
        lathe([(.036, -.10), (.036, .10), (.022, .115), (0, .115)], (.92, 0, 0), "M_Civata", sides=14, **pal)
        rod((.42, -.13, .02), (1.18, -.30, .02), .018, "M_Celik", sides=8, **pal)
        hull([(.44, .11, -.03), (.44, .11, .03), (.62, .13, -.03), (.62, .13, .03), (.30, .27, -.03), (.37, .27, -.03), (.30, .27, .02), (.37, .27, .02)], "M_RotorGobek", sym=False, bevel=.01, **pal)
        rod((.335, .26, -.02), (.24, .14, -.42), .014, "M_Celik", sides=10, **own)
    # Kuyruk rotoru sağ yanda, iki pal
    out = Vector((0, -1, 0))
    bones["TailRotor"] = ("Root", tuple(TAIL))
    lathe([(.05, -.12), (.055, .02), (.07, .03), (.07, .08), (.04, .10), (0, .105)], TAIL, "M_RotorGobek", axis=out, sides=22, bone="TailRotor")
    rows = [(.18, .05, .05, .45), (.30, .07, .12, .20), (.42, .075, .217, .10), (.9, .075, .217, .09), (1.25, .075, .217, .085), (1.285, .06, .20, .06), (1.295, .03, .18, .03)]
    for e, t, base in tail_blades(TAIL, out, (48, 228), rows, lambda r: 8, band=(1.08, 1.19), sense=-1):
        m = frame(e, t, out, base)
        box(.02, .26, -.05, .05, -.02, .02, "M_RotorGobek", move=m, bevel=.008, bone="TailRotor")
        lathe([(.016, -.035), (.016, .035), (0, .04)], (.21, 0, 0), "M_Civata", sides=8, move=m, bone="TailRotor")
        rod(TAIL + out * .085 + e * .05, base + e * .22 + t * .09, .009, "M_Celik", sides=8, bone="TailRotor")


def fittings(skin, crown):
    side_lights(-.02, 1.575, 1.455, .040)
    beacon((-.62, 0, 2.885), r=.040)
    tail_light((-9.045, 0, 2.95))
    p = drape(skin, "alt", [(1.75, 0)], 1, 0, closed=False)[0]
    search_light(p + Vector((0, 0, -.015)), (.40, 0, -.92), .095)
    blade_antenna(skin, "ust", -4.9, 0, 1, .26, .18)
    blade_antenna(skin, "alt", -2.9, 0, 1, .20, .18)
    blade_antenna(skin, "alt", .2, .12, 1, .16, .15)
    lathe([(.018, 0), (.012, .06), (.004, .1), (.003, .95), (0, .95)], (-3.6, .06, 1.66), "M_MatSiyah", axis=(-.35, .05, .9), sides=6)
    # Isıya karşı yanıltıcı ışık kaynağı, motorun üstünde
    lathe([(.10, -.03), (.115, .0), (.115, .05), (.105, .07), (.105, .26), (.115, .27), (.115, .30), (.08, .33), (0, .335)], (-1.62, 0, 2.42), "M_BoyaKoyu", sides=28)
    lathe([(.108, .08), (.112, .10), (.112, .23), (.108, .25)], (-1.62, 0, 2.42), "M_KameraCam", sides=28)
    # Hız ölçüm borusu burnun üstünde
    pipe([(3.72, 0, 1.54), (3.74, 0, 1.66), (3.80, 0, 1.68)], .012, "M_BoyaParca", sides=8)
    lathe([(.013, 0), (.013, .20), (.007, .25), (0, .25)], (3.79, 0, 1.68), "M_Celik", axis=(1, 0, 0), sides=10)
    for s in (1, -1):
        for x, z in ((2.60, 1.42), (1.30, 1.55)):
            handle(skin, "yan", (x, z), (x - .16, z), s, .008, .03, "M_BoyaKoyu")
        for x, z in ((2.35, 1.10), (1.05, 1.05), (.65, 1.55)):
            patch(skin, "yan", rect(x - .07, x + .07, z - .042, z + .042, .018), "M_MatSiyah", s, .006)
        louvres(skin, "yan", -2.02, -2.24, 1.84, 2.14, 8, s)
        louvres(skin, "yan", -1.50, -1.92, .95, 1.22, 7, s)
        for x in (3.0, 1.6):
            bead(drape(skin, "yan", [(x + .1, 1.52 + .11 * (3.0 - x)), (x - .22, 1.56 + .11 * (3.0 - x))], s, .006, closed=False), .008, "M_BoyaParca", sides=5)
        r = drape(skin, "yan", [(-7.2, 1.33)], s, 0, closed=False)[0]
        lathe([(.045, -.03), (.045, .02), (.03, .035), (0, .035)], r, "M_BoyaParca", axis=(-.5, s * .8, 0), sides=16)
    for x in (2.14,):
        bead(drape(skin, "ust", [(x, -.29), (x, .29)], 1, .003, closed=False), .012, "M_BoyaParca", sides=5)
    wiper(skin, (.02, 1.72), (.08, 1.84), (.0, 1.78), (.15, 1.96))
    # Tel kesiciler
    wing([((.98, 0, 2.44), (.72, 0, 2.47), .10, (0, 1, 0)), ((.98, 0, 2.66), (.90, 0, 2.655), .08, (0, 1, 0))], "M_BoyaParca", points=6)
    wing([((3.52, 0, .80), (3.28, 0, .78), .10, (0, 1, 0)), ((3.36, 0, .62), (3.27, 0, .63), .08, (0, 1, 0))], "M_BoyaParca", points=6)


def ah1p(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_03", "Helikopter_03.blend")
    interior(source, [((1.15, -.46, 1.9), (2.62, .46, 3.2), (-.36, 0, -.97), .84), ((2.70, -.46, 1.55), (4.30, .46, 3.0), (-.78, 0, -1.00), .80)], Loft(BODY, .08))
    looks(GREEN)
    body, skin, crown = fuselage()
    wings()
    tail()
    skids()
    gun_and_eyes()
    rotor()
    fittings(skin, crown)
    return {"paint": lambda shape, folder, name: coat(body, folder, name)}


def coat(body, folder, name):
    g = Lines(body)
    lead, trail = (lambda z: float(np.interp(z, (1.55, 3.0), (-6.88, -8.40)))), (lambda z: float(np.interp(z, (1.55, 3.0), (-8.13, -9.07))))
    fin = lambda f, z0, z1, n=6: [(lead(z) + f * (trail(z) - lead(z)), z) for z in (z0 + (z1 - z0) * k / n for k in range(n + 1))]
    ribs = list(np.arange(-2.95, -7.7, -.40))

    def sides(c, s):
        g.frames(c, ribs, seam=4)
        g.stringers(c, -2.6, -7.7, (.16, .40, .66, .86), seams=(.52,))
        for o in SIDE.values():
            framed(c, [o], .032, .036)
        c.groove(rounded([(3.46, 1.63), (3.05, 2.04), (2.13, 2.385), (2.13, 1.69), (3.27, 1.52)], .04), .005, 2.0, True)
        c.groove(rounded([(2.11, 2.395), (.80, 2.41), (.78, 2.14), (.96, 1.88), (2.11, 1.70)], .04), .005, 2.0, True)
        # Boydan boya geçen ek çizgisi, dikey bölmeler
        c.groove([(3.25, 1.31), (-2.52, 1.31)], .0045, 1.8)
        c.rivets([(3.25, 1.335), (-2.52, 1.335)], .030)
        c.rivets([(3.25, 1.285), (-2.52, 1.285)], .030)
        for x, z0, z1 in ((3.25, .76, 1.46), (.84, .55, 1.88), (-2.55, .68, 1.64), (.35, .55, 2.3), (-.15, .55, 1.6), (-1.2, .55, 1.6)):
            c.groove([(x, z0), (x, z1)], .0045, 1.8)
            c.rivets([(x - .025, z0), (x - .025, z1)], .030)
        door(c, rect(2.0, 3.12, .82, 1.26, .04), 1.0, .005, 2.0)     # mühimmat bölmesi
        c.groove([(2.55, .82), (2.55, 1.26)], .004, 1.6)
        door(c, rect(.95, 1.90, .62, 1.24, .04), .9, .005, 2.0)
        door(c, rect(-.10, .30, 1.42, 2.22, .04), .9, .005, 2.0)
        for x, z, w, h in ((.60, .85, .28, .30), (.10, .85, .30, .34), (-.60, .90, .50, .40), (-2.22, 1.15, .36, .30), (-2.2, 1.62, .30, .16), (-6.0, 1.28, .26, .14), (-6.4, 1.32, .26, .16)):
            hatch(c, x, z, w, h)
        port(c, .53, 1.88, .11)
        port(c, -.62, 1.22, .035)
        # Motor kaportası
        door(c, rect(-1.72, -.46, 1.70, 2.27, .06), 1.0, .006, 2.2)
        c.groove([(-1.06, 1.70), (-1.06, 2.27)], .005, 1.8)
        for x in (-.62, -.92, -1.22, -1.55):
            for z in (1.735, 2.235):
                c.fill(rect(x - .035, x + .035, z - .014, z + .014, .006), (.05, .05, .045), .8)
        c.groove([(-1.96, 1.40), (-1.96, 2.24)], .005, 2.0)
        for x in (.38, -.42, -1.02):
            c.groove([(x, 2.44), (x, 2.80)], .0045, 1.8)
            c.rivets([(x - .022, 2.44), (x - .022, 2.80)], .030)
        # Dik kuyruk
        for f in (.20, .70):
            c.groove(fin(f, 1.70, 2.98), .0045, 1.6)
            c.rivets(fin(f + .035, 1.70, 2.98), .028)
        c.rivets(fin(.45, 1.65, 2.98), .028)
        for z in np.arange(1.80, 3.0, .24):
            c.rivets([(lead(z) + .20 * (trail(z) - lead(z)), z), (trail(z) + .02, z)], .028)
        # Yazılar ve işaretler
        c.text("KARA KUVVETLERİ", -4.05, 1.225, .115, BLACK, .80, 1.05)
        c.text("10961", fin(.52, 2.02, 2.02)[0][0], 1.98, .095, BLACK, .82)
        flag(c, fin(.50, 2.42, 2.42)[0][0], 2.42, .24, RED, WHITE)
        roundel(c, -3.02, 1.24, .135, RED, WHITE)
        for words, x, z, size, ink in (("KURTARMA", 1.72, 1.63, .026, AMBER), ("KANOPİ AÇMA", 2.78, 1.50, .018, AMBER), ("YAKIT JP-8", .53, 2.04, .020, WHITE), ("DİKKAT: KUYRUK ROTORU", -6.5, 1.52, .024, (.40, .03, .02)), ("BASMAYIN", -1.05, 1.63, .022, BLACK), ("TOPRAKLAMA", -.62, 1.15, .012, WHITE), ("20 MM", 2.55, 1.03, .040, AMBER)):
            c.text(words, x, z, size, ink, .75)
        c.fill([(-6.98, 1.12), (-7.03, 1.12), (-7.03, 1.6), (-6.98, 1.6)], (.40, .03, .02), .55)
        for x, z in ((-2.72, 1.15), (-7.45, 1.38)):
            c.fill(rect(x - .022, x + .022, z - .11, z + .11, .008), (.30, .36, .17), .85)
        return g.tones([-2.6] + ribs[::3] + [-7.7], (0, .52, 1), 12) + [(rect(-1.72, -1.06, 1.70, 2.27, .01), 1.05), (rect(.95, 1.90, .62, 1.24, .01), .95), (rect(2.0, 3.12, .82, 1.26, .01), 1.04)]

    def top(c, s):
        for k in (1, -1):
            c.rivets([(-2.7, k * .15), (-6.8, k * .08)], .028)
            c.groove([(.4, k * .30), (-1.9, k * .28)], .0045, 1.8)
            c.fill([(-.40, k * .40), (-1.5, k * .38), (-1.5, k * .54), (-.40, k * .56)], (.017, .017, .017), .55, .004)
        for x in (.38, -.42, -1.02, -1.96, -2.4):
            c.groove([(x, -.44), (x, .44)], .0045, 1.8)
            c.rivets([(x - .022, -.44), (x - .022, .44)], .030)
        for x in np.arange(-3.1, -6.8, -.55):
            c.groove([(x, -.075), (x, .075)], .0045, 1.6)

    def bottom(c, s):
        for x in np.arange(2.4, -7.6, -.40):
            c.rivets([(x, -.8 * body.at(x)[2]), (x, .8 * body.at(x)[2])], .030)
        for y in (-.24, 0, .24):
            c.rivets([(2.4, y), (-2.5, y)], .030)
        for x0, x1, y0, y1 in ((1.5, .95, -.22, .22), (.6, 0, -.22, .22), (-.2, -.75, -.22, .22), (-1.4, -1.9, -.2, .2), (-3.4, -3.8, -.12, .12)):
            o = rect(x1, x0, y0, y1)
            c.plate(o, .9)
            c.groove(o, .0045, 1.8, True)

    def nose(c, s):
        return None

    def tailplane(c, s):
        for y in np.arange(-.9, 1.0, .30):
            c.rivets([(y, -5.0), (y, -5.70)], .026)
        for x in (-5.12, -5.45):
            c.rivets([(-1.0, x), (1.0, x)], .026)
        c.groove([(-1.03, -5.12), (1.03, -5.12)], .0035, 1.4)

    def planks(c, s):
        for y in np.arange(-1.5, 1.6, .25):
            c.rivets([(y, .40), (y, -.42)], .028)
        for x in (.30, -.05, -.35):
            c.rivets([(-1.52, x), (1.52, x)], .028)
        c.groove([(-1.5, -.33), (1.5, -.33)], .0045, 1.6)
        for y in (-.98, .98):
            c.text("BASMAYIN", y, -.15, .04, BLACK, .7)

    spec = {"color": GREEN, "faded": (0.092, 0.095, 0.064), "waves": .8,
            "plumes": [((-3.0, 0, 2.0), (-6.6, 0, 1.62), .28, .50, 1.0), ((-6.6, 0, 1.7), (-8.9, 0, 2.7), .30, .45, .5), ((3.4, 0, .60), (1.6, 0, .55), .20, .36, .5)] + [((-1.9, s * .35, 1.95), (-3.2, s * .25, 1.7), .12, .28, .4) for s in (1, -1)],
            "wear": [((2.5, s * .42, 1.5), .30, .7) for s in (1, -1)] + [((1.2, s * .45, 1.6), .32, .8) for s in (1, -1)] + [((.65, s * .45, 1.5), .28, .7) for s in (1, -1)] + [((-.8, s * .57, 2.0), .40, .5) for s in (1, -1)] + [((.3, s * .8, 1.6), .4, .6) for s in (1, -1)]}
    whole, span = (-9.12, 4.28), (.42, 3.08)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), (-9.12, 4.28), (-.62, .62), False, top), ("alt", "alt", (0, 1), (-9.12, 4.28), (-.62, .62), False, bottom),
                                 ("on", "on", (1, 2), (-.62, .62), (.42, 2.95), False, nose), ("stab_ust", "ust", (1, 0), (-1.10, 1.10), (-5.78, -4.90), True, tailplane), ("stab_alt", "alt", (1, 0), (-1.10, 1.10), (-5.78, -4.90), False, tailplane),
                                 ("kanat_ust", "ust", (1, 0), (-1.62, 1.62), (-.66, .64), True, planks), ("kanat_alt", "alt", (1, 0), (-1.62, 1.62), (-.66, .64), False, planks)], spec, 61)


MODELS = {"AH1P_01": ah1p}
