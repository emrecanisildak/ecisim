# AH-64D Apache Longbow'un dışı. Rotor çapı, gövde boyu, kanat açıklığı ve yükseklikler yayımlanan değerlerdir; gövde hatları Commons'taki
# üç görünüş çiziminden okundu (pikseli 3 cm, hata ~5 cm). Küçük parçalar, yazılar ve numara göz kararıdır.
# Gövde kendi ekseninde çizilir (z=0 ana tekerleğin bastığı yer); yerde burnu 5,3 derece yukarı durur ve rotor yatay olur.
from govde_ortak import *  # noqa: F403

PIVOT, NOSE_UP = Vector((0.82, 0, 0)), math.radians(5.35)
MAST = Vector((0, 0, 3.90))
_turn = Matrix.Translation(PIVOT) @ Matrix.Rotation(-NOSE_UP, 4, "Y") @ Matrix.Translation(-PIVOT)
TILT = Matrix.Translation((-(_turn @ MAST).x, 0, 0)) @ _turn
HUB = TILT @ MAST
TAIL = Vector((-9.02, 0.50, 4.14))
SPIN = ("Rotor", "Pal_")

_rows = [  # x, alt, alt yarı en, yarı en, alt köşe z, eşik z, üst yarı en, üst
    (4.15, .93, .30, .50, 1.05, 1.55, .36, 1.78), (3.85, .91, .32, .54, 1.03, 1.58, .38, 1.87), (3.55, .885, .34, .56, 1.02, 1.60, .39, 1.96), (3.30, .87, .35, .565, 1.0, 1.62, .36, 2.24), (3.0, .855, .36, .57, 1.0, 1.65, .34, 2.45),
    (2.5, .86, .37, .58, 1.0, 1.75, .33, 2.72), (2.0, .89, .38, .585, 1.0, 1.88, .32, 2.92), (1.5, .91, .39, .59, 1.02, 1.99, .32, 3.03), (1.0, .92, .40, .60, 1.04, 2.06, .35, 3.10), (0.6, .925, .40, .61, 1.05, 2.1, .44, 3.06), (-0.5, .94, .40, .62, 1.06, 2.12, .48, 3.03),
    (-2.0, 1.02, .38, .61, 1.13, 2.15, .46, 2.95), (-2.7, 1.05, .36, .59, 1.16, 2.10, .40, 2.84), (-3.1, 1.08, .35, .575, 1.2, 2.06, .33, 2.62), (-3.85, 1.145, .33, .55, 1.27, 2.05, .22, 2.38), (-5.0, 1.26, .29, .485, 1.37, 2.05, .17, 2.35),
    (-6.5, 1.385, .24, .405, 1.49, 2.05, .15, 2.335), (-7.9, 1.49, .20, .335, 1.58, 2.04, .14, 2.325), (-8.9, 1.53, .16, .28, 1.61, 2.02, .13, 2.30), (-9.2, 1.60, .13, .24, 1.67, 1.98, .11, 2.2)]
BODY = [(x, (b, low, .05), (w, z1, .16), (w * 1.0, sill, .05), (t, high, .055)) for x, low, b, w, z1, sill, t, high in _rows]
BAY = [  # yan elektronik bölmesi: x, alt, üst, yarı en, orta z, üst köşe, alt köşe, yatma, y
    (3.86, 1.12, 1.32, .05, 1.22, 2.2, 2.2, 0, .57), (3.76, 1.03, 1.42, .15, 1.22, 2.4, 2.4, 0, .58), (3.52, .955, 1.50, .25, 1.22, 3, 3, 0, .60), (3.15, .915, 1.545, .31, 1.22, 4, 3.6, 0, .60), (2.2, .895, 1.56, .335, 1.22, 5, 4, 0, .60),
    (1.25, .92, 1.56, .335, 1.22, 5, 4, 0, .60), (0.75, .97, 1.54, .28, 1.24, 4, 3.4, 0, .60), (0.38, 1.05, 1.48, .16, 1.26, 3, 3, 0, .58), (0.15, 1.15, 1.38, .05, 1.27, 2.3, 2.3, 0, .56)]
POD = [  # motor kaportası
    (0.52, 2.28, 2.84, .285, 2.56, 2.1, 2.1, 0, 1.11), (0.42, 2.22, 2.90, .325, 2.56, 2.3, 2.3, 0, 1.11), (0.15, 2.165, 2.955, .358, 2.56, 3.2, 3.0, 0, 1.11), (-0.4, 2.15, 2.97, .37, 2.56, 4.4, 4.2, 0, 1.11), (-1.7, 2.15, 2.97, .37, 2.56, 4.6, 4.4, 0, 1.11),
    (-2.05, 2.19, 2.95, .36, 2.57, 4.4, 4.2, 0, 1.11), (-2.45, 2.25, 2.92, .345, 2.58, 4.2, 4.0, 0, 1.12)]
CROWN = [  # şanzıman kaportası
    (1.32, 3.0, 3.10, .16, 3.03, 2.6, 2, .1), (1.16, 2.95, 3.19, .31, 3.0, 3, 2, .15), (0.7, 2.9, 3.24, .42, 2.98, 3.6, 2, .18), (0, 2.9, 3.265, .44, 2.98, 4, 2, .18), (-1.15, 2.9, 3.27, .42, 2.98, 4, 2, .18), (-1.55, 2.88, 3.19, .37, 2.96, 3.6, 2, .18), (-2.1, 2.82, 3.03, .29, 2.90, 3, 2, .15), (-2.7, 2.7, 2.87, .17, 2.78, 2.6, 2, .1)]
SIDE = {"on": rounded([(3.47, 1.68), (2.19, 1.93), (2.22, 2.66), (3.03, 2.30), (3.40, 2.0)], [.04, .05, .05, .06, .05]),
        "arka": rounded([(2.07, 1.98), (1.24, 2.13), (1.09, 2.38), (1.09, 2.94), (1.50, 2.90), (2.08, 2.74)], [.05, .05, .05, .06, .05, .05])}
WINGS = (0.12, -1.10, 1.87)  # ön kenar, arka kenar, yükseklik


def fuselage():
    body = Loft(BODY, 0.08)
    panes = [opening("yan", o, 0.28, 1.2) for o in SIDE.values()]
    panes += [opening("on", rounded([(-.31, 2.03), (.31, 2.03), (.29, 2.40), (-.29, 2.40)], .03), 2.9, 4.0, False)]
    for x0, x1, z in ((2.98, 2.24, 2.35), (2.06, 1.60, 2.8), (1.52, 1.12, 2.85)):
        panes.append(opening("ust", rounded([(x0, -.27), (x0, .27), (x1, .26), (x1, -.26)], .035), z, 3.12, False))
    skin = cabin_shell(body, panes, 1.0, 3.72, 0.035, floor=1.22)
    for rows, n in ((BAY, 44), (POD, 48)):
        Shell(rows, n, 0.07).solid("M_Boya", mirror=True)
    crown = Shell(CROWN, 48, 0.08)
    crown.solid("M_Boya")
    # Burun: kamera kulesinin oturduğu silindirik boyun
    hull([(4.13, .46, 1.02), (4.13, .46, 1.60), (4.13, .30, 1.76), (4.30, .30, 1.10), (4.30, .30, 1.55), (4.36, .16, 1.62), (4.13, .28, .95), (4.34, .16, 1.08)], "M_Boya", bevel=0.03, segments=3)
    hull([(4.15, .20, 1.70), (4.15, .20, 1.79), (4.78, .13, 1.60), (4.78, .13, 1.65), (4.15, .20, 1.58)], "M_BoyaParca", bevel=0.015)
    # Motorun ağzı, önündeki dişli kutusu ve kovuk içi
    c = (0.50, 1.11, 2.56)
    hoop([(.225, 0.0), (.235, .045), (.255, .065), (.280, .055), (.292, .02), (.29, -.04), (.23, -.06)], c, "M_BoyaParca", axis=(1, 0, 0), sides=40, mirror=True)
    lathe([(.226, .012), (0, .010)], c, "M_MotorIc", axis=(1, 0, 0), sides=32, mirror=True)
    lathe([(0, .42), (.06, .41), (.12, .36), (.155, .27), (.16, .12), (.12, 0), (0, 0)], c, "M_BoyaParca", axis=(1, 0, -.02), sides=26, mirror=True)
    hull([(.86, .55, 2.48), (.86, .55, 2.66), (.60, .55, 2.44), (.60, .55, 2.70), (.82, 1.05, 2.50), (.82, 1.05, 2.64), (.62, 1.05, 2.48), (.62, 1.05, 2.66)], "M_BoyaParca", sym=False, mirror=True, bevel=0.03)
    # Isı bastırıcı: üç egzoz kutusu, ağızları dışa ve geriye bakar
    for k in range(3):
        y = 0.86 + 0.235 * k
        rows = [(-2.35, 2.30, 2.90, .115, 2.6, 4, 4, 0, y), (-2.7, 2.27, 2.91, .115, 2.6, 4, 4, 0, y + .01), (-3.0, 2.26, 2.91, .11, 2.6, 4, 4, 0, y + .05), (-3.16, 2.27, 2.90, .105, 2.6, 4, 4, 0, y + .10)]
        duct = Shell(rows, 28, 0.08)
        duct.solid("M_EgzozMetal", mirror=True)
        hole = Shell([(-3.10, 2.30, 2.87, .082, 2.6, 4, 4, 0, y + .085), (-3.168, 2.30, 2.87, .082, 2.6, 4, 4, 0, y + .102)], 24, 0.2)
        hole.solid("M_MotorIc", mirror=True)
    # Yardımcı güç ünitesinin egzozu, soğutma ızgaraları
    lathe([(.09, -.05), (.09, .05), (.075, .055), (.07, -.02), (0, -.02)], (-2.55, -.28, 2.93), "M_EgzozMetal", axis=(-.5, -.3, .8), sides=20)
    return body, skin, crown.skin()


def wings(skin):
    x0, x1, z = WINGS
    o = wing([((x0 - .02 * abs(y), y, z), (x1 + .055 * abs(y), y, z - .03), t, (0, 0, 1)) for y, t in ((-2.615, .04), (-2.58, .11), (-2.4, .125), (-.5, .145), (.5, .145), (2.4, .125), (2.58, .11), (2.615, .04))], "M_Boya", points=16, close=.01)
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = 2
    for s, side in ((1, "L"), (-1, "R")):
        for y in (1.32, 2.04):  # askılar
            hull([(.10, y + .055 * q, z - .06) for q in (-1, 1)] + [(-.85, y + .055 * q, z - .06) for q in (-1, 1)] + [(.0, y + .045 * q, z - .30) for q in (-1, 1)] + [(-.75, y + .045 * q, z - .30) for q in (-1, 1)], "M_BoyaParca", sym=False, mirror=s > 0, bevel=.015) if s > 0 else None
        # İç askı: 19'luk roket kovanı
        bones["StoreIn_" + side] = ("Root", (-.25, s * 1.32, z - .53))
        at = (-.25, s * 1.32, z - .53)
        lathe([(0, .74), (.10, .74), (.195, .735), (.205, .72), (.205, -.80), (.16, -.86), (0, -.86)], at, "M_BoyaParca", axis=(1, 0, 0), sides=36, bone="StoreIn_" + side)
        for ring, r in ((1, 0), (6, .078), (12, .150)):
            for k in range(ring):
                a = 2 * math.pi * k / ring
                lathe([(.032, 0), (.032, .006), (0, .006)], (at[0] + .738, at[1] + r * math.cos(a), at[2] + r * math.sin(a)), "M_MotorIc", axis=(1, 0, 0), sides=12, bone="StoreIn_" + side)
        # Dış askı: dört füzelik kızak
        for row, col, dz, dy in ((1, 1, -.42, -.17), (1, 2, -.76, -.17), (2, 1, -.42, .17), (2, 2, -.76, .17)):
            bone = f"StoreAT{row}{col}_{side}"
            q = (-.30, s * (2.04 + dy), z + dz)
            bones[bone] = ("Root", q)
            lathe([(.074, .757), (.088, .69), (.089, -.80), (.07, -.815), (0, -.815)], q, "M_BoyaKoyu", axis=(1, 0, 0), sides=24, bone=bone)
            lathe([(0, .818), (.044, .803), (.074, .757)], q, "M_KameraCam", axis=(1, 0, 0), sides=20, bone=bone)
            lathe([(.0905, .45), (.0905, .40)], q, "M_PervaneUc", axis=(1, 0, 0), sides=24, bone=bone)
            for f in range(4):
                a = math.pi / 4 + f * math.pi / 2
                for x, h, w in ((-.70, .115, .20), (.30, .07, .10)):
                    m = Matrix.Translation(q) @ Matrix.Rotation(a, 4, "X")
                    sheet([(x + w / 2, .07), (x - w / 2, .07), (x - w / 2, .09 + h), (x + .1 * w, .09 + h)], -.004, .004, "y", "M_BoyaKoyu", move=m, bone=bone)
            if (row, col) == (1, 1):
                hull([(.25, s * 1.98 + d, z - .30) for d in (0, .12 * s)] + [(-.85, s * 1.98 + d, z - .30) for d in (0, .12 * s)] + [(.15, s * 1.98 + d, z - .86) for d in (0, .12 * s)] + [(-.80, s * 1.98 + d, z - .86) for d in (0, .12 * s)], "M_BoyaParca", sym=False, bevel=.012, bone=bone)
            sheet([(.45, 0), (.45, .022), (-1.05, .022), (-1.05, 0)], -.032, .032, "y", "M_BoyaParca", move=Matrix.Translation((0, q[1], q[2] + .095)), bone=bone)


def tail(skin):
    rows = [(2.24, -7.92, -9.22, .16), (2.62, -8.26, -9.34, .165), (3.2, -8.52, -9.60, .165), (3.85, -8.82, -9.90, .165), (4.45, -9.10, -10.12, .15), (4.74, -9.24, -10.21, .12), (4.79, -9.30, -10.20, .05)]
    wing([((a, 0, z), (b, 0, z), t, (0, 1, 0)) for z, a, b, t in rows], "M_Boya", points=18, close=.015)
    # Kuyruk mili kapağı, ara dişli kutusu, rotorun dişli kutusu
    ridge = Shell([(x, z - .12, z + .075, .10, z - .02, 2.8, 2, .1) for x, z in ((-3.75, 2.39), (-5, 2.35), (-6.5, 2.335), (-7.85, 2.325), (-8.2, 2.42))], 24, 0.25)
    ridge.solid("M_Boya")
    lathe([(0, .46), (.10, .44), (.17, .34), (.20, .15), (.19, -.1), (.13, -.34), (0, -.42)], (-9.0, .06, 4.14), "M_Boya", axis=(1, 0, .3), sides=26)
    lathe([(.17, 0), (.15, .10), (.11, .20), (.095, .34)], (-9.02, .10, 4.14), "M_BoyaKoyu", axis=(0, 1, 0), sides=22)
    # Bütün parça dönen yatay kuyruk
    for bone, s in (("Stab_L", 1), ("Stab_R", -1)):
        bones[bone] = ("Root", (-9.22, .1 * s, 2.32))
        o = wing([((-8.88 - .05 * y, s * y, 2.32), (-9.90 + .03 * y, s * y, 2.32), t, (0, 0, 1)) for y, t in ((.02, .14), (.6, .135), (1.2, .13), (1.58, .12), (1.68, .09), (1.71, .04))], "M_Boya", bone=bone, points=16, close=.015)
        mark = o.data.attributes.new("ada", "INT", "FACE")
        for a in mark.data:
            a.value = 1
    lathe([(0, .30), (.07, .27), (.095, .1), (.095, -.35), (.05, -.5), (0, -.52)], (-9.32, 0, 2.32), "M_BoyaParca", axis=(1, 0, 0), sides=20)
    # Kuyruk tekerleği: arkaya uzanan çatal ve amortisör
    axle = Vector((-9.86, 0, 1.205))
    bones["Oleo_Tail"], bones["TailWheel"] = ("Root", (-9.12, 0, 1.78)), ("Oleo_Tail", tuple(axle))
    hull([(-9.05, .17, 1.62), (-9.05, .17, 1.95), (-9.32, .10, 1.72), (-9.32, .10, 1.90)], "M_BoyaParca", bevel=.02)
    pipe([(-9.22, 0, 1.80), (-9.50, 0, 1.66), (-9.76, 0, 1.52)], .05, "M_InisTakimi", sides=14, bone="Oleo_Tail")
    oleo((-9.20, 0, 2.02), (-9.72, 0, 1.55), .55, .040, .025, bone="Oleo_Tail")
    lathe([(.055, -.07), (.055, .06), (.035, .075), (0, .075)], (-9.78, 0, 1.52), "M_InisTakimi", sides=16, bone="Oleo_Tail")
    for s in (1, -1):
        sheet([(-9.73, 1.47), (-9.84, 1.47), (axle.x - .03, axle.z), (axle.x, axle.z - .035), (axle.x + .03, axle.z)], s * .085 - .011, s * .085 + .011, "y", "M_InisTakimi", bone="Oleo_Tail", bevel=.006)
    rod(axle + Vector((0, -.10, 0)), axle + Vector((0, .10, 0)), .018, "M_Celik", bone="Oleo_Tail")
    aircraft_tyre(*axle, .20, .14, .52, "TailWheel")


def gear():
    x, y, z = .82, 1.02, .335
    for s, side in ((1, "L"), (-1, "R")):
        bones["MainWheel_" + side] = ("Root", (x, s * y, z))
    rod((1.72, .52, .92), (x + .10, .80, z + .04), .075, "M_InisTakimi", end=.055, sides=18, mirror=True)
    lathe([(.09, -.10), (.10, -.06), (.10, .06), (.09, .10)], (1.72, .54, .93), "M_InisTakimi", axis=(0, 1, 0), sides=20, mirror=True)
    lathe([(.07, -.06), (.075, 0), (.07, .06)], (x, .80, z), "M_InisTakimi", axis=(0, 1, 0), sides=18, mirror=True)
    rod((x, .76, z), (x, y + .06, z), .04, "M_Celik", sides=16, mirror=True)
    lathe([(.12, -.03), (.12, .03), (.07, .035)], (x, .885, z), "M_Celik", axis=(0, 1, 0), sides=28, mirror=True)
    oleo((1.10, .60, 1.32), (x + .05, .80, z + .10), .55, .058, .038, mirror=True)
    pipe(curve([(x + .1, .84, z + .1), (1.1, .78, .62), (1.55, .62, .98)]), .008, "M_Kablo", sides=5, mirror=True)
    aircraft_tyre(x, y, z, .335, .23, .47, "MainWheel_L", mirror=True)
    hull([(1.95, .45, 1.0), (1.95, .60, .95), (1.45, .45, .90), (1.45, .62, .90), (1.45, .62, 1.05), (1.95, .60, 1.05), (.75, .5, .98), (.75, .6, 1.02)], "M_Boya", sym=False, mirror=True, bevel=.03)


def gun_and_eyes():
    # 30 mm zincirli top: taret karında döner, namlu eğilir
    bones["Turret"], bones["TurretEl"] = ("Root", (2.30, 0, .86)), ("Turret", (2.24, 0, .50))
    lathe([(.24, .05), (.25, .0), (.23, -.05), (.14, -.07)], (2.30, 0, .86), "M_BoyaKoyu", sides=32, bone="Turret")
    for s in (1, -1):
        hull([(2.42, s * .13, .84), (2.14, s * .13, .84), (2.42, s * .165, .84), (2.14, s * .165, .84), (2.31, s * .12, .42), (2.17, s * .12, .42), (2.31, s * .15, .42), (2.17, s * .15, .42)], "M_BoyaKoyu", sym=False, bevel=.01, bone="Turret")
    how = dict(bone="TurretEl")
    box(1.92, 2.62, -.095, .095, .37, .58, "M_MatSiyah", bevel=.015, **how)
    box(2.02, 2.38, -.075, .075, .56, .64, "M_MatSiyah", bevel=.012, **how)
    lathe([(.07, 0), (.075, .06), (.055, .10), (.055, .50), (.045, .52), (.034, .54), (.030, 1.02), (.042, 1.03), (.042, 1.17), (.034, 1.18), (.018, 1.18), (.018, .9), (0, .9)], (2.60, 0, .46), "M_Celik", axis=(1, 0, 0), sides=20, **how)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        rod((2.66, .052 * math.cos(a), .46 + .052 * math.sin(a)), (3.08, .046 * math.cos(a), .46 + .046 * math.sin(a)), .009, "M_MatSiyah", sides=6, **how)
    pipe(curve([(2.14, .12, .52), (2.05, .24, .58), (2.02, .26, .74), (2.10, .22, .88)]), .045, "M_BoyaKoyu", sides=10, bone="Turret")
    # Burundaki hedef kamerası: iki tambur, üstünde pilotun gece kamerası
    bones["Camera"], bones["CameraEl"] = ("Root", (4.52, 0, 1.28)), ("Camera", (4.56, 0, 1.24))
    lathe([(.20, .30), (.22, .26), (.22, .20), (.16, .16)], (4.50, 0, 1.28), "M_BoyaKoyu", sides=32, bone="Camera")
    box(4.40, 4.66, -.10, .10, .98, 1.56, "M_BoyaKoyu", bevel=.03, bone="Camera")
    for s, w in ((1, .30), (-1, .27)):
        lathe([(0, -.005), (.20, .0), (.245, .03), (.255, .07), (.255, w - .06), (.235, w - .015), (.18, w), (0, w)], (4.56, s * .105, 1.24), "M_BoyaKoyu", axis=(0, s, 0), sides=36, bone="CameraEl")
        bolts([(4.56 + .17 * math.cos(a), s * (.105 + w), 1.24 + .17 * math.sin(a)) for a in (2 * math.pi * k / 10 for k in range(10))], r=.010, axis=(0, s, 0), look="M_Civata", bone="CameraEl")
    for y0, y1, z0, z1 in ((.15, .37, 1.14, 1.35), (-.33, -.14, 1.10, 1.37)):  # düz camlar
        box(4.775, 4.818, y0 - .018, y1 + .018, z0 - .018, z1 + .018, "M_BoyaKoyu", bevel=.008, bone="CameraEl")
        box(4.812, 4.824, y0, y1, z0, z1, "M_KameraCam", bevel=.004, bone="CameraEl")
    lathe([(.10, -.04), (.115, 0), (.115, .05), (.09, .07)], (4.62, 0, 1.68), "M_BoyaKoyu", sides=26)
    lathe([(0, -.115), (.06, -.105), (.105, -.06), (.12, 0), (.105, .06), (.06, .105), (0, .115)], (4.62, 0, 1.80), "M_BoyaKoyu", axis=(0, 1, 0), sides=26)
    lathe([(.055, 0), (.055, .022), (0, .024)], (4.722, .0, 1.81), "M_KameraCam", axis=(1, 0, 0), sides=20)


def rotor():
    rotor_bones(HUB)
    # Duran direk ve eğik tabla
    lathe([(.30, -.70), (.25, -.58), (.185, -.50), (.165, -.30)], HUB, "M_BoyaKoyu", sides=32)
    lathe([(.18, -.36), (.33, -.355), (.35, -.33), (.35, -.30), (.18, -.295)], HUB, "M_RotorGobek", sides=36)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .3
        rod(HUB + Vector((.40 * math.cos(a), .40 * math.sin(a), -.66)), HUB + Vector((.34 * math.cos(a), .34 * math.sin(a), -.33)), .021, "M_Celik", sides=8)
    spin = dict(bone="Rotor")
    lathe([(.19, -.285), (.37, -.28), (.38, -.255), (.38, -.23), (.19, -.225)], HUB, "M_RotorGobek", sides=36, **spin)
    lathe([(.14, -.24), (.14, -.12), (.33, -.11), (.36, -.09), (.36, -.055), (.22, -.045), (.22, .045), (.36, .055), (.36, .09), (.33, .11), (.17, .12), (.15, .20), (0, .20)], HUB, "M_RotorGobek", sides=36, **spin)
    bolts([(HUB.x + .28 * math.cos(a), HUB.y + .28 * math.sin(a), HUB.z + .112) for a in (2 * math.pi * k / 16 for k in range(16))], r=.014, axis=(0, 0, 1), look="M_Civata", **spin)
    rows = [(1.16, .10, .10, .50), (1.36, .12, .15, .32), (1.62, .135, .30, .15), (1.90, .135, .398, .10), (3.0, .135, .398, .095), (4.2, .135, .398, .095), (5.4, .135, .398, .095), (6.4, .135, .398, .095), (6.90, .135, .398, .09), (7.12, .06, .43, .085), (7.27, .0, .47, .07), (7.315, -.03, .47, .04)]
    for k, own, pal in main_blades(HUB, 4, rows, lambda r: 6 - 9 * r / 7.315, lambda r: .034 * r - .0088 * r * r, hinge=.62, band=(6.72, 6.90)):
        for z in (-.072, .072):  # şerit demetinin plakaları
            sheet([(.20, -.17), (.20, .17), (.62, .10), (.62, -.10)], z - .014, z + .014, "z", "M_Celik", **own)
        lathe([(.045, -.12), (.055, -.10), (.055, .10), (.045, .12), (0, .125)], (.60, 0, 0), "M_Civata", sides=18, **own)
        hull([(.46, .10, -.055), (.46, -.10, -.055), (.46, .10, .055), (.46, -.10, .055), (.80, .125, -.07), (.80, -.125, -.07), (.80, .125, .07), (.80, -.125, .07), (1.08, .085, -.06), (1.08, -.085, -.06), (1.08, .085, .06), (1.08, -.085, .06)], "M_RotorGobek", sym=False, bevel=.02, **pal)
        for s in (1, -1):  # gecikme sönümleyicileri
            lathe([(.03, -.02), (.055, 0), (.055, .24), (.03, .26), (.024, .40), (0, .40)], (.70, s * .165, 0), "M_RotorGobek", axis=(1, -s * .16, 0), sides=18, **pal)
            lathe([(.062, .05), (.062, .19)], (.70, s * .165, 0), "M_KaucukSiyah", axis=(1, -s * .16, 0), sides=18, **pal)
        box(1.02, 1.34, -.10, .10, -.05, .05, "M_RotorGobek", bevel=.014, **pal)
        for x in (1.12, 1.25):
            lathe([(.028, -.075), (.028, .075), (.018, .085), (0, .085)], (x, 0, 0), "M_Civata", sides=10, **pal)
        hull([(.60, .10, -.03), (.60, .10, .03), (.74, .10, -.03), (.74, .10, .03), (.50, .30, -.05), (.57, .30, -.05), (.50, .30, 0), (.57, .30, 0)], "M_RotorGobek", sym=False, bevel=.01, **pal)
        rod((.535, .29, -.03), (.33, .17, -.25), .017, "M_Celik", sides=10, **own)
        pipe(curve([(.14, .05, .19), (.34, .10, .22), (.62, .10, .14), (.95, .07, .10), (1.2, .06, .07)]), .010, "M_Kablo", sides=6, **own)
    # Dönmeyen direğin ucundaki milimetrik dalga radarı
    lathe([(.09, .18), (.09, .34), (.16, .38), (.22, .42), (.22, .46)], HUB, "M_BoyaKoyu", sides=28)
    lathe([(.60 * abs(math.cos(a)) ** .62, .72 + .285 * math.copysign(abs(math.sin(a)) ** .85, a)) for a in (-math.pi / 2 + math.pi * k / 22 for k in range(23))], HUB, "M_BoyaParca", sides=48)
    lathe([(.600, .68), (.606, .69), (.606, .75), (.600, .76)], HUB, "M_BoyaKoyu", sides=48)
    # Kuyruk rotoru: iki kiriş 55 dereceyle çaprazlanır
    out, up = Vector((0, 1, 0)), Vector((0, 0, 1))
    bones["TailRotor"] = ("Root", tuple(TAIL))
    lathe([(.09, -.10), (.11, -.06), (.11, .04), (.08, .07), (.08, .12), (.05, .14), (0, .145)], TAIL, "M_RotorGobek", axis=out, sides=24, bone="TailRotor")
    rows = [(.24, .05, .05, .40), (.36, .06, .12, .20), (.50, .064, .19, .11), (.9, .064, .19, .10), (1.36, .064, .19, .095), (1.39, .03, .17, .06), (1.395, .0, .15, .04)]
    for k, (e, t, base) in enumerate(tail_blades(TAIL, out, (10, 65, 190, 245), rows, lambda r: 12 - 8 * r / 1.395, band=(1.16, 1.28), offsets=(.04, -.04, .04, -.04), sense=-1)):
        m = frame(e, t, out, base)
        box(.02, .30, -.055, .055, -.02, .02, "M_RotorGobek", move=m, bevel=.008, bone="TailRotor")
        lathe([(.018, -.035), (.018, .035), (0, .04)], (.26, 0, 0), "M_Civata", sides=8, move=m, bone="TailRotor")
        rod(TAIL + out * .12 + e * .05, base + e * .26 + t * .08, .011, "M_Celik", sides=8, bone="TailRotor")


def fittings(skin, crown):
    side_lights(-.42, 2.63, WINGS[2])
    beacon((-1.0, 0, 3.27))
    beacon((-9.70, 0, 4.79), r=.028)
    tail_light((-10.13, 0, 4.50))
    p = drape(skin, "alt", [(3.55, 0)], 1, 0, closed=False)[0]
    search_light(p, (.45, 0, -.9), .095)
    for x, y in ((-3.4, 0), (-5.2, 0), (.2, 0)):
        blade_antenna(skin, "alt", x, y, 1, .19, .17)
    blade_antenna(skin, "ust", -5.6, 0, 1, .28, .20)
    lathe([(.09, -.03), (.09, .03), (.06, .05), (0, .055)], (-6.6, 0, 2.42), "M_BoyaParca", sides=24)
    lathe([(.018, 0), (.012, .06), (.004, .1), (.003, .95), (0, .95)], (-4.4, .10, 2.38), "M_MatSiyah", axis=(-.35, .1, .9), sides=6)
    for s in (1, -1):
        # Hava veri borusu kanat ucunda, aldatıcılar, ikaz algılayıcıları, tel kesiciler
        rod((.10, s * 2.60, 1.87), (.42, s * 2.60, 1.87), .012, "M_Celik", end=.007, sides=8)
        r = drape(skin, "yan", [(-8.55, 1.86)], s, 0, closed=False)[0]
        lathe([(.06, -.04), (.06, .03), (.04, .045), (0, .045)], r, "M_BoyaParca", axis=(-.5, s * .8, 0), sides=18)
        lathe([(.034, .04), (.022, .055), (0, .058)], r, "M_KameraCam", axis=(-.5, s * .8, 0), sides=14)
        q = Vector((3.80, s * .60, 1.24))
        lathe([(.05, -.05), (.05, .07), (.035, .085), (0, .085)], q, "M_BoyaParca", axis=(.9, s * .3, 0), sides=18)
        louvres(skin, "yan", -2.62, -2.95, 1.62, 1.90, 7, s)
        for x, z in ((1.35, 1.72), (.95, 1.72)):  # tutamaklar, basamaklar
            handle(skin, "yan", (x, z), (x - .17, z), s, .009, .035, "M_BoyaKoyu")
        for x, z in ((.72, 1.65), (.72, 1.95), (-3.6, 1.55), (-3.6, 1.85)):
            patch(skin, "yan", rect(x - .07, x + .07, z - .042, z + .042, .018), "M_MatSiyah", s, .006)
        for x in (3.05, 2.55):
            bead(drape(skin, "yan", [(x, 1.60 + .04 * (3.05 - x)), (x - .32, 1.63 + .04 * (3.05 - x))], s, .006, closed=False), .010, "M_BoyaParca", sides=5)
    q = drape(skin, "yan", [(-7.25, 1.80)], 1, 0, closed=False)[0]
    box(q.x - .15, q.x + .15, q.y - .04, q.y + .10, q.z - .10, q.z + .10, "M_BoyaParca", bevel=.01)
    for i in range(6):
        for j in range(5):
            box(q.x - .138 + i * .047, q.x - .099 + i * .047, q.y + .097, q.y + .104, q.z - .092 + j * .038, q.z - .060 + j * .038, "M_MatSiyah")
    # Kanopinin pervazları ve silecek
    for x in (2.13, 1.56):
        bead(drape(skin, "ust", [(x, -.30), (x, .30)], 1, .004, closed=False), .014, "M_BoyaParca", sides=5)
    wiper(skin, (.02, 1.98), (.10, 2.18), (.0, 2.12), (.18, 2.34))
    wing([((1.18, 0, 3.12), (.86, 0, 3.18), .10, (0, 1, 0)), ((1.22, 0, 3.42), (1.10, 0, 3.41), .08, (0, 1, 0))], "M_BoyaParca", points=6)
    wing([((3.95, 0, .93), (3.60, 0, .90), .10, (0, 1, 0)), ((3.72, 0, .72), (3.60, 0, .73), .08, (0, 1, 0))], "M_BoyaParca", points=6)


def ah64d(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_03", "Helikopter_03.blend")
    body = Loft(BODY, 0.08)
    interior(source, [((1.15, -.46, 1.9), (2.62, .46, 3.2), (-.22, 0, -.42), .92), ((2.70, -.46, 1.55), (4.30, .46, 3.0), (-.62, 0, -.58), .88)], body)
    looks(GREEN)
    body, skin, crown = fuselage()
    wings(skin)
    tail(skin)
    gear()
    gun_and_eyes()
    rotor()
    fittings(skin, crown)
    box(1.02, 1.06, -.34, .34, 1.25, 2.75, "M_KokpitGri", bevel=.01)
    return {"paint": lambda shape, folder, name: coat(body, folder, name), "tilt": (TILT, SPIN)}


def coat(body, folder, name):
    g = Lines(body)
    lead, trail = (lambda z: float(np.interp(z, (2.24, 2.62, 4.74), (-7.92, -8.26, -9.24)))), (lambda z: float(np.interp(z, (2.24, 2.62, 4.74), (-9.22, -9.34, -10.21))))
    fin = lambda f, z0, z1, n=6: [(lead(z) + f * (trail(z) - lead(z)), z) for z in (z0 + (z1 - z0) * k / n for k in range(n + 1))]
    ribs = list(np.arange(-3.3, -9.1, -.42))

    def sides(c, s):
        g.frames(c, ribs, seam=4)
        g.stringers(c, -3.1, -9.1, (.18, .40, .62, .84), seams=(.62,))
        g.frames(c, (0.6, -.2, -1.0, -1.8, -2.6), .05, .55, double=True)
        for o in SIDE.values():
            framed(c, [o], .035, .04)
        for o in (rounded([(3.52, 1.62), (2.13, 1.88), (2.15, 2.72), (3.05, 2.35), (3.46, 2.02)], .05), rounded([(2.10, 1.92), (1.20, 2.06), (1.04, 2.36), (1.04, 3.0), (1.5, 2.96), (2.12, 2.80)], .05)):
            c.groove(o, .006, 2.2, True)
        # Yan elektronik bölmenin kapakları
        for x0, x1 in ((3.42, 2.72), (2.68, 1.95), (1.91, 1.20)):
            o = rect(x1, x0, 1.0, 1.46, .035)
            door(c, o, 1.1, .006, 2.2)
            c.rivets([(x + (p - x) * .955, z + (q - z) * .93) for x, z in (((x0 + x1) / 2, 1.23),) for p, q in o], .045, .005, .5, True)
        c.groove([(3.70, 1.02), (3.70, 1.43)], .005, 1.8)
        c.text("BASMAYIN", 1.55, 1.50, .024, BLACK, .7)
        # Motor kaportası
        door(c, rect(-1.72, .12, 2.24, 2.88, .06), 1.0)
        c.groove([(-.80, 2.24), (-.80, 2.88)], .005, 2.0)
        c.groove([(-.78, 2.56), (-1.70, 2.56)], .005, 1.8)
        for x in (.22, -1.80, -2.08):
            c.groove([(x, 2.12), (x, 2.99)], .005, 2.0)
            c.rivets([(x - .02, 2.12), (x - .02, 2.99)], .034)
        hatch(c, -.32, 2.42, .36, .20)
        hatch(c, -1.30, 2.40, .30, .16)
        c.fill(rect(-.10, .02, 2.40, 2.68, .02), (.02, .02, .02), .55)
        c.groove([(1.0, 3.04), (-1.9, 3.03)], .006, 2.2)
        c.rivets([(.95, 3.075), (-1.5, 3.07)], .036)
        # Orta gövde kapakları
        for x, z, w, h in ((.10, 1.30, .34, .26), (-.55, 1.42, .40, .34), (-1.15, 1.42, .40, .34), (-1.80, 1.50, .42, .40), (-2.40, 1.36, .30, .22), (-3.72, 1.40, .30, .22), (-5.0, 1.62, .34, .22), (.62, 1.78, .24, .36)):
            hatch(c, x, z, w, h)
        port(c, -.02, 1.66, .055)
        port(c, -3.28, 1.36, .045)
        # Dik kuyruk
        for f in (.18, .66):
            c.groove(fin(f, 2.5, 4.7), .005, 1.8)
            c.rivets(fin(f + .03, 2.5, 4.7), .028)
        c.rivets(fin(.42, 2.4, 4.7), .028)
        for z in np.arange(2.62, 4.72, .27):
            c.rivets([(lead(z) + .18 * (trail(z) - lead(z)), z), (trail(z) + .02, z)], .028)
        # İşaretler
        c.text("KARA KUVVETLERİ", -6.0, 1.52, .125, BLACK, .80, 1.05)
        c.text("10264", fin(.56, 3.02, 3.02)[0][0], 2.98, .105, BLACK, .82)
        z = 3.50
        flag(c, fin(.52, z, z)[0][0], z, .30, RED, WHITE)
        roundel(c, -2.80 - 1.52, 1.72, .155, RED, WHITE)
        for words, x, z, size, ink in (("KURTARMA", 1.62, 1.90, .030, AMBER), ("KANOPİ AÇMA", 2.95, 1.55, .020, AMBER), ("YAKIT JP-8", -.02, 1.78, .020, WHITE), ("DİKKAT: KUYRUK ROTORU", -7.75, 1.93, .026, (.40, .03, .02)), ("TOPRAKLAMA", -.55, 1.18, .014, WHITE), ("KALDIRMA NOKTASI", -4.6, 1.33, .016, BLACK), ("BASMAYIN", -1.25, 2.92, .024, BLACK)):
            c.text(words, x, z, size, ink, .75)
        c.fill([(-8.02, 1.55), (-8.07, 1.55), (-8.07, 2.28), (-8.02, 2.28)], (.40, .03, .02), .55)
        for x, z in ((-3.50, 1.78), (-8.30, 1.80)):
            c.fill(rect(x - .025, x + .025, z - .15, z + .15, .008), (.30, .36, .17), .85)
        return g.tones([-3.1] + ribs[::3] + [-9.1], (0, .40, .62, 1), 64) + [(rect(-1.72, -.80, 2.24, 2.88, .01), 1.05), (rect(-.80, .12, 2.24, 2.88, .01), .95), (rect(1.95, 2.68, 1.0, 1.46, .01), 1.05)]

    def top(c, s):
        for k in (1, -1):
            c.groove([(.45, k * .40), (-2.6, k * .34)], .006, 2.0)
            c.rivets([(.45, k * .43), (-2.6, k * .37)], .034)
            c.groove([(.5, k * 1.11), (-2.0, k * 1.11)], .005, 1.8)
            c.rivets([(-3.2, k * .24), (-7.8, k * .15)], .028)
            c.rivets([(3.4, k * .72), (.6, k * .72)], .034)
            c.fill([(-.10, k * .92), (-1.60, k * .92), (-1.60, k * 1.30), (-.10, k * 1.30)], (.017, .017, .017), .60, .004)
            c.text("BASMAYIN", -1.95, k * 1.10, .035, BLACK, .7)
        for x in (.95, .1, -.8, -1.7, -2.3):
            c.groove([(x, -1.48), (x, 1.48)], .005, 1.8)
            c.rivets([(x - .02, -1.48), (x - .02, 1.48)], .034)
        for x in np.arange(-3.6, -8.0, -.55):
            c.groove([(x, -.10), (x, .10)], .005, 1.8)
        c.groove(rect(-1.05, -.35, -.20, .20), .005, 1.8, True)

    def bottom(c, s):
        g_ = lambda x: .85 * body.at(x)[2]
        for x in np.arange(3.6, -9.0, -.42):
            c.rivets([(x, -g_(x)), (x, g_(x))], .030)
        for y in (-.36, 0, .36):
            c.rivets([(3.6, y), (-3.0, y)], .030)
        for x0, x1, y0, y1 in ((1.6, .9, -.3, .3), (.5, -.2, -.3, -.03), (.5, -.2, .03, .3), (-.8, -1.6, -.28, .28), (-2.1, -2.7, -.25, .25), (-4.0, -4.5, -.2, .2), (-5.8, -6.2, -.15, .15)):
            o = rect(x0, x1, y0, y1)
            c.plate(o, .9)
            c.groove(o, .005, 1.8, True)

    def nose(c, s):
        for k in (1, -1):
            c.groove([(k * .46, 1.0), (k * .46, 1.6)], .004, 1.5)

    def tailplane(c, s):
        for y in np.arange(-1.5, 1.6, .37):
            c.rivets([(y, -8.95), (y, -9.85)], .028)
        for x in (-9.05, -9.35, -9.65):
            c.rivets([(-1.6, x), (1.6, x)], .028)
        c.groove([(-1.65, -9.06), (1.65, -9.06)], .0035, 1.4)
        c.groove([(-1.65, -9.70), (1.65, -9.70)], .0035, 1.4)
        for y in (-.9, .9):
            c.text("BASMAYIN", y, -9.52, .045, BLACK, .7)

    def planks(c, s):
        for y in np.arange(-2.4, 2.5, .30):
            c.rivets([(y, .02), (y, -.95)], .030)
        for x in (-.12, -.50, -.78):
            c.rivets([(-2.5, x), (2.5, x)], .030)
        c.groove([(-2.55, -.78), (2.55, -.78)], .005, 1.8)
        c.groove([(-2.55, -.10), (2.55, -.10)], .0035, 1.4)
        for y in (-1.68, 1.68):
            c.text("BASMAYIN", y, -.92, .04, BLACK, .7)
        for y in (-1.0, 1.0):
            c.fill(rect(y - .22, y + .22, -.72, -.14, .02), (.017, .017, .017), .60, .004)

    spec = {"color": GREEN, "faded": (0.092, 0.095, 0.064), "waves": .8,
            "plumes": [((-3.05, s * 1.0, 2.60), (-7.0, s * .20, 2.15), .32, .60, 1.0) for s in (1, -1)] + [((-7.8, 0, 2.3), (-9.6, 0, 3.6), .35, .5, .45), ((-2.55, -.30, 2.95), (-4.0, -.2, 2.6), .14, .3, .7), ((3.3, 0, .80), (1.9, 0, .88), .22, .40, .5)],
            "wear": [((2.2, s * .93, 1.5), .45, .75) for s in (1, -1)] + [((1.5, s * .58, 2.0), .35, .8) for s in (1, -1)] + [((.7, s * .62, 1.8), .3, .7) for s in (1, -1)] + [((.5, s * 1.11, 2.56), .35, .6) for s in (1, -1)] + [((-.3, s * 1.0, 1.9), .4, .6) for s in (1, -1)]}
    whole, span = (-10.35, 4.45), (.80, 4.86)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), (-9.4, 4.45), (-1.52, 1.52), False, top), ("alt", "alt", (0, 1), (-9.4, 4.45), (-1.52, 1.52), False, bottom),
                                 ("on", "on", (1, 2), (-1.52, 1.52), (.80, 3.36), False, nose), ("stab_ust", "ust", (1, 0), (-1.75, 1.75), (-9.95, -8.85), True, tailplane), ("stab_alt", "alt", (1, 0), (-1.75, 1.75), (-9.95, -8.85), False, tailplane),
                                 ("kanat_ust", "ust", (1, 0), (-2.65, 2.65), (-1.14, .16), True, planks), ("kanat_alt", "alt", (1, 0), (-2.65, 2.65), (-1.14, .16), False, planks)], spec, 64)


MODELS = {"AH64D_01": ah64d}
