# T129 ATAK'ın dışı. Rotor çapı 11,90 m yayımlanan değerdir; gövde, kanat, takım ve silah yerleri Commons'taki ölçekli dört görünüşten
# (Kaboldy, CC BY-SA 3.0) okundu (pikseli 1,3 cm). Küçük parçalar, kamuflajın lekeleri, yazılar ve numara göz kararıdır.
# Gövde kendi ekseninde çizilir (z=0 ana tekerleğin bastığı yer); yerde burnu 4,1 derece yukarı durur ve rotor yatay olur.
from govde_ortak import *  # noqa: F403

PIVOT, NOSE_UP = Vector((1.05, 0, 0)), math.radians(4.1)
MAST = Vector((0, 0, 3.31))
_turn = Matrix.Translation(PIVOT) @ Matrix.Rotation(-NOSE_UP, 4, "Y") @ Matrix.Translation(-PIVOT)
TILT = Matrix.Translation((-(_turn @ MAST).x, 0, 0)) @ _turn
HUB = TILT @ MAST
TAIL = Vector((-7.60, .47, 3.43))
SPIN = ("Rotor", "Pal_")
GREEN_, SAND, BROWN = (.062, .072, .036), (.285, .215, .125), (.070, .046, .028)

_rows = [  # x, alt, alt yarı en, yarı en, alt köşe z, eşik z, üst yarı en, üst
    (3.74, .58, .28, .38, .72, 1.02, .22, 1.28), (3.66, .54, .31, .42, .68, 1.05, .25, 1.41), (3.4, .53, .36, .47, .67, 1.15, .27, 1.60), (3.0, .53, .40, .51, .68, 1.22, .275, 1.86), (2.62, .53, .42, .53, .70, 1.32, .28, 2.085), (2.40, .53, .43, .54, .70, 1.40, .28, 2.125),
    (2.24, .53, .43, .545, .70, 1.50, .285, 2.16), (2.0, .53, .43, .55, .70, 1.62, .285, 2.31), (1.7, .53, .43, .55, .70, 1.70, .29, 2.51), (1.38, .53, .43, .55, .70, 1.76, .30, 2.71), (1.1, .535, .42, .55, .71, 1.80, .32, 2.755), (.7, .60, .41, .55, .77, 1.85, .36, 2.765), (0, .69, .40, .55, .85, 1.95, .40, 2.76),
    (-1.0, .81, .38, .55, .96, 1.98, .42, 2.71), (-1.8, .90, .36, .54, 1.04, 1.98, .39, 2.60), (-2.3, .95, .34, .51, 1.09, 1.95, .33, 2.46), (-2.75, 1.01, .32, .475, 1.14, 1.93, .26, 2.345), (-3.2, 1.07, .30, .44, 1.19, 1.93, .20, 2.29), (-4.0, 1.21, .26, .37, 1.31, 1.93, .16, 2.26), (-5.0, 1.38, .20, .28, 1.46, 1.93, .13, 2.20),
    (-5.6, 1.48, .16, .23, 1.55, 1.92, .115, 2.16), (-6.2, 1.59, .11, .17, 1.65, 1.90, .095, 2.12), (-6.7, 1.69, .07, .11, 1.74, 1.88, .065, 2.05), (-7.0, 1.76, .04, .06, 1.80, 1.86, .04, 1.95)]
BODY = [(x, (b, low, .05), (w, z1, .14), (w, sill, .08), (t, high, .07)) for x, low, b, w, z1, sill, t, high in _rows]
POD = [  # motor kaportası: x, alt, üst, yarı en, orta z, köşeler, yatma, y
    (.56, 2.36, 2.52, .05, 2.44, 2, 2, 0, .50), (.50, 2.24, 2.63, .12, 2.44, 2.2, 2.2, 0, .53), (.34, 2.12, 2.77, .19, 2.45, 2.5, 2.5, 0, .57), (.05, 2.05, 2.86, .235, 2.46, 3, 3, 0, .60), (-.4, 2.03, 2.89, .25, 2.46, 3.4, 3.4, 0, .615), (-1.0, 2.03, 2.87, .25, 2.45, 3.4, 3.4, 0, .62),
    (-1.6, 2.04, 2.82, .25, 2.43, 3.3, 3.3, 0, .61), (-2.1, 2.09, 2.72, .235, 2.40, 3, 3, 0, .59), (-2.30, 2.13, 2.66, .22, 2.39, 2.6, 2.6, 0, .585)]
CROWN = [  # şanzıman kaportası
    (.80, 2.72, 2.79, .12, 2.75, 2.4, 2, 0), (.62, 2.68, 2.92, .25, 2.76, 2.8, 2, 0), (.42, 2.66, 3.04, .35, 2.76, 3.2, 2, 0), (0, 2.62, 3.065, .42, 2.76, 3.4, 2, 0), (-.5, 2.60, 3.05, .42, 2.74, 3.4, 2, 0), (-.9, 2.58, 2.98, .38, 2.70, 3, 2, 0), (-1.5, 2.50, 2.80, .28, 2.60, 2.6, 2, 0), (-2.1, 2.38, 2.58, .15, 2.46, 2.4, 2, 0)]
SIDE = {"on": rounded([(3.37, 1.53), (3.21, 1.19), (2.71, 1.15), (2.35, 1.43), (2.32, 1.86), (2.40, 2.02), (2.68, 2.00)], [.05, .06, .05, .06, .06, .05, .06]),
        "arka": rounded([(2.13, 2.08), (2.09, 1.79), (1.34, 1.79), (1.01, 1.97), (.94, 2.18), (.95, 2.64), (1.38, 2.60)], [.05, .05, .06, .06, .06, .05, .06])}
Z_WING = 1.72


def island(o, k):
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = k
    return o


def fuselage():
    body = Loft(BODY, .08)
    panes = [opening("yan", o, .24, 1.2) for o in SIDE.values()]
    for x0, x1, z in ((3.50, 2.70, 1.46), (2.62, 2.32, 1.95), (2.06, 1.44, 2.15), (1.34, .98, 2.6)):
        panes.append(opening("ust", rounded([(x0, -.215), (x0, .215), (x1, .235), (x1, -.235)], .035), z, 3.0, False))
    skin = cabin_shell(body, panes, .85, 3.60, .032, floor=.66)
    pod = Shell(POD, 56, .06)
    pod.solid("M_Boya", mirror=True)
    crown = Shell(CROWN, 48, .08)
    crown.solid("M_Boya")
    # Burun platformu ve kamera küresinin beşiği
    hull([(3.78, .36, .56), (3.78, .38, .94), (4.36, .27, .56), (4.36, .27, .93), (4.44, .20, .62), (4.44, .20, .88), (3.78, .26, .53), (4.34, .20, .53)], "M_Boya", bevel=.03, segments=3)
    hull([(4.31, .22, .93), (4.42, .18, .93), (4.33, .20, 1.02), (4.39, .17, 1.02)], "M_Boya", bevel=.015)
    # Hava ağzı: kaportanın yanında, öne ve dışa bakan yuvarlak kovuk; içinde parçacık ayırıcının göbeği
    at, ax = (.06, .815, 2.455), Vector((.42, .90, 0)).normalized()
    hoop([(.225, -.03), (.235, .035), (.255, .055), (.280, .045), (.290, .0), (.28, -.06)], at, "M_BoyaParca", axis=ax, sides=44, mirror=True)
    lathe([(.228, -.01), (0, -.012)], at, "M_MotorIc", axis=ax, sides=36, mirror=True)
    lathe([(0, .065), (.07, .06), (.115, .035), (.125, -.01)], at, "M_BoyaKoyu", axis=ax, sides=28, mirror=True)
    # Egzoz borusu
    at, ax = (-2.26, .60, 2.385), Vector((-.95, .30, .02)).normalized()
    lathe([(.215, -.10), (.225, .0), (.235, .26), (.24, .30), (.222, .305), (.205, .06), (0, .05)], at, "M_EgzozMetal", axis=ax, sides=44, mirror=True)
    hoop([(.232, .02), (.252, .015), (.252, .05), (.234, .055)], at, "M_EgzozMetal", axis=ax, sides=44, mirror=True)
    lathe([(0, .16), (.06, .14), (.085, .06)], at, "M_MotorIc", axis=ax, sides=20, mirror=True)
    # Mermi yolu: burun topundan gövdenin sol yanından geriye giden kapak
    line = [(3.98, .74), (3.86, .86), (3.60, .885), (2.62, .885), (1.78, 1.375), (.55, 1.375)]
    for (a, za), (b, zb) in zip(line, line[1:]):
        y = lambda x: float(np.interp(x, (.6, 1.0, 3.0, 3.6, 4.0), (.55, .555, .515, .45, .33)))
        hull([(p, y(p) + dy, z + dz) for p, z in ((a, za), (b, zb)) for dy, h in ((-.05, .072), (.055, .055)) for dz in (-h, h)], "M_Boya", sym=False, bevel=.014)
    return body, skin, crown.skin(), pod.skin()


def wings():
    lead, trail = (lambda y: .68 - .17 * abs(y)), (lambda y: -.62 + .10 * abs(y))
    island(wing([((lead(y) - (.10 if t < .05 else 0), y, Z_WING), (trail(y) + (.08 if t < .05 else 0), y, Z_WING - .03), t, (0, 0, 1)) for y, t in ((-1.93, .03), (-1.90, .10), (-1.7, .13), (-.5, .165), (.5, .165), (1.7, .13), (1.90, .10), (1.93, .03))], "M_Boya", points=18, close=.01), 2)
    for y, w in ((1.16, .06), (1.80, .05)):  # askılar
        hull([(x, y + w * q, z) for q in (-1, 1) for x, z in ((.38, Z_WING - .05), (-.42, Z_WING - .05), (.26, Z_WING - .22), (-.34, Z_WING - .22))], "M_BoyaParca", sym=False, mirror=True, bevel=.012)
    for s, side in ((1, "L"), (-1, "R")):
        # İç askı: 70 mm'lik on dokuz roketin kovanı
        at = (.02, s * 1.16, Z_WING - .44)
        bones["StoreIn_" + side] = ("Root", at)
        how = dict(bone="StoreIn_" + side)
        lathe([(0, .82), (.12, .82), (.205, .81), (.218, .79), (.222, -.72), (.19, -.80), (0, -.80)], at, "M_BoyaParca", axis=(1, 0, 0), sides=40, **how)
        for x in (.40, -.40):
            lathe([(.2235, x - .025), (.2265, x - .02), (.2265, x + .02), (.2235, x + .025)], at, "M_BoyaKoyu", axis=(1, 0, 0), sides=40, **how)
        for ring, r in ((1, 0), (6, .085), (12, .163)):
            for k in range(ring):
                a = 2 * math.pi * k / ring
                q = (at[0] + .822, at[1] + r * math.cos(a), at[2] + r * math.sin(a))
                lathe([(.034, 0), (.034, .005), (0, .005)], q, "M_MotorIc", axis=(1, 0, 0), sides=14, **how)
                if ring > 1 and k % 3:
                    lathe([(0, .035), (.012, .022), (.024, -.0)], q, "M_BoyaKoyu", axis=(1, 0, 0), sides=12, **how)
        # Dış askı: dörtlü UMTAS kızağı, füzeler kovanlarında
        for row, col, dz, dy in ((1, 1, -.33, -.145), (1, 2, -.62, -.145), (2, 1, -.33, .145), (2, 2, -.62, .145)):
            bone = f"StoreAT{row}{col}_{side}"
            q = (.02, s * (1.80 + dy), Z_WING + dz)
            bones[bone] = ("Root", q)
            lathe([(.108, .84), (.112, .82), (.112, -.80), (.10, -.83), (0, -.83)], q, "M_BoyaParca", axis=(1, 0, 0), sides=28, bone=bone)
            lathe([(0, .846), (.09, .842), (.108, .84)], q, "M_BoyaKoyu", axis=(1, 0, 0), sides=24, bone=bone)
            lathe([(.1135, .60), (.1135, .57)], q, "M_PervaneUc", axis=(1, 0, 0), sides=28, bone=bone)
            for x in (.62, .02, -.60):
                lathe([(.113, x - .02), (.119, x - .015), (.119, x + .015), (.113, x + .02)], q, "M_BoyaKoyu", axis=(1, 0, 0), sides=28, bone=bone)
            if (row, col) == (1, 1):
                for x in (.42, -.36):
                    box(x - .035, x + .035, s * 1.80 - .02, s * 1.80 + .02, Z_WING - .76, Z_WING - .20, "M_BoyaParca", bevel=.006, bone=bone)
                    for z in (-.215, -.475, -.745):
                        box(x - .03, x + .03, s * 1.80 - .24, s * 1.80 + .24, Z_WING + z - .012, Z_WING + z + .012, "M_BoyaParca", bevel=.004, bone=bone)


def tail():
    rows = [(1.94, -5.84, -7.04), (2.2, -6.07, -7.24), (2.6, -6.45, -7.55), (3.0, -6.84, -7.86), (3.35, -7.18, -8.10), (3.50, -7.33, -8.14)]
    wing([((a, 0, z), (b, 0, z), t, (0, 1, 0)) for (z, a, b), t in zip(rows, (.13, .14, .14, .14, .13, .11))], "M_Boya", points=20, close=.014)
    wing([((a, 0, z), (b, 0, z), t, (0, 1, 0)) for z, a, b, t in ((1.66, -5.48, -6.88, .12), (1.45, -5.54, -6.80, .12), (1.22, -5.72, -6.70, .12), (1.06, -5.87, -6.58, .11), (1.01, -5.96, -6.42, .05))], "M_Boya", points=16, close=.012)
    Shell([(-7.30, 3.43, 3.49, .05, 3.46, 2, 2, 0), (-7.43, 3.34, 3.60, .13, 3.46, 2.2, 2.2, 0), (-7.68, 3.31, 3.69, .165, 3.48, 2.4, 2.3, 0), (-7.98, 3.40, 3.68, .135, 3.53, 2.3, 2.2, 0), (-8.20, 3.51, 3.63, .065, 3.57, 2, 2, 0), (-8.28, 3.555, 3.595, .02, 3.575, 2, 2, 0)], 36, .07).solid("M_Boya")
    lathe([(.14, .06), (.13, .16), (.095, .24), (.080, .34)], (TAIL.x, 0, TAIL.z), "M_BoyaKoyu", axis=(0, 1, 0), sides=24)
    o = wing([((-6.28 - .02 * abs(y), y, 1.77), (-6.88, y, 1.77), t, (0, 0, -1)) for y, t in ((-1.34, .03), (-1.32, .10), (-.7, .115), (0, .12), (.7, .115), (1.32, .10), (1.34, .03))], "M_Boya", points=16, close=.012)
    island(o, 1)
    # Kuyruk tekerleği
    axle = Vector((-6.46, 0, .74))
    bones["Oleo_Tail"], bones["TailWheel"] = ("Root", (-6.18, 0, 1.12)), ("Oleo_Tail", tuple(axle))
    oleo((-6.33, 0, 1.22), (-6.40, 0, .93), .5, .042, .028, bone="Oleo_Tail")
    rod((-6.12, 0, 1.05), (-6.40, 0, .93), .024, "M_InisTakimi", sides=14, bone="Oleo_Tail")
    lathe([(.045, -.05), (.05, 0), (.045, .05)], (-6.13, 0, 1.05), "M_InisTakimi", axis=(0, 1, 0), sides=16, bone="Oleo_Tail")
    for s in (1, -1):
        sheet([(-6.34, .95), (-6.45, .95), (axle.x - .03, axle.z), (axle.x, axle.z - .035), (axle.x + .03, axle.z)], s * .080 - .010, s * .080 + .010, "y", "M_InisTakimi", bone="Oleo_Tail", bevel=.005)
    rod(axle + Vector((0, -.095, 0)), axle + Vector((0, .095, 0)), .016, "M_Celik", bone="Oleo_Tail")
    aircraft_tyre(*axle, .20, .13, .52, "TailWheel")


def gear():
    x, y, z = 1.05, 1.08, .27
    for s, side in ((1, "L"), (-1, "R")):
        bones["MainWheel_" + side] = ("Root", (x, s * y, z))
    oleo((.80, .62, 1.60), (1.02, .92, .40), .55, .060, .040, mirror=True)
    lathe([(.07, -.07), (.075, 0), (.07, .07)], (.80, .60, 1.60), "M_InisTakimi", axis=(1, 0, 0), sides=18, mirror=True)
    rod((1.42, .54, .84), (x + .04, .92, z + .04), .058, "M_InisTakimi", end=.044, sides=18, mirror=True)
    lathe([(.075, -.08), (.08, 0), (.075, .08)], (1.42, .54, .84), "M_InisTakimi", axis=(1, .2, 0), sides=18, mirror=True)
    rod((.78, .54, .80), (x - .03, .92, z + .05), .034, "M_InisTakimi", sides=14, mirror=True)
    lathe([(.062, -.10), (.066, 0), (.062, .10)], (x, .925, z + .06), "M_InisTakimi", axis=(0, 0, 1), sides=18, mirror=True)
    rod((x, .90, z), (x, y + .05, z), .034, "M_Celik", sides=16, mirror=True)
    lathe([(.10, -.025), (.10, .025), (.06, .03)], (x, .975, z), "M_Celik", axis=(0, 1, 0), sides=26, mirror=True)
    pipe(curve([(x + .06, .95, z + .10), (1.12, .84, .75), (.92, .66, 1.30)]), .008, "M_Kablo", sides=5, mirror=True)
    aircraft_tyre(x, y, z, .27, .19, .50, "MainWheel_L", mirror=True)


def gun_and_eyes():
    # 20 mm'lik üç namlulu top
    bones["Turret"], bones["TurretEl"] = ("Root", (4.07, 0, .53)), ("Turret", (4.10, 0, .41))
    lathe([(.23, .02), (.24, -.02), (.22, -.07), (.17, -.09)], (4.07, 0, .53), "M_BoyaKoyu", sides=34, bone="Turret")
    for s in (1, -1):
        hull([(4.24, s * .13, .47), (3.92, s * .13, .47), (4.24, s * .16, .47), (3.92, s * .16, .47), (4.18, s * .12, .33), (4.0, s * .12, .33), (4.18, s * .15, .33), (4.0, s * .15, .33)], "M_BoyaKoyu", sym=False, bevel=.01, bone="Turret")
    how = dict(bone="TurretEl")
    box(3.86, 4.42, -.10, .10, .29, .47, "M_MatSiyah", bevel=.018, **how)
    box(3.96, 4.24, -.07, .07, .24, .30, "M_MatSiyah", bevel=.012, **how)
    c = Vector((4.42, 0, .40))
    lathe([(.078, -.02), (.082, .10), (.066, .13), (.060, .24), (.045, .25)], c, "M_BoyaKoyu", axis=(1, 0, 0), sides=26, **how)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .5
        q = c + Vector((0, .034 * math.cos(a), .034 * math.sin(a)))
        lathe([(.018, .20), (.017, 1.20), (.011, 1.205), (.011, 1.05), (0, 1.05)], q, "M_Celik", axis=(1, 0, 0), sides=14, **how)
    for x in (.62, 1.12):
        lathe([(.056, x - .015), (.058, x), (.056, x + .015), (.020, x + .015), (.020, x - .015)], c, "M_Celik", axis=(1, 0, 0), sides=24, **how)
    # Burnun üstünde ASELFLIR küresi
    bones["Camera"], bones["CameraEl"] = ("Root", (4.02, 0, .98)), ("Camera", (4.02, 0, 1.225))
    lathe([(.19, -.05), (.20, 0), (.19, .03), (.12, .04)], (4.02, 0, .97), "M_BoyaKoyu", sides=32, bone="Camera")
    for s in (1, -1):
        sheet([(3.93, .96), (4.11, .96), (4.10, 1.22), (4.05, 1.30), (3.99, 1.30), (3.94, 1.22)], s * .255 - .022, s * .255 + .022, "y", "M_BoyaKoyu", bone="Camera", bevel=.012)
    r = .262
    lathe([(r * math.sin(a), -r * math.cos(a)) for a in (math.pi * k / 20 for k in range(21))], (4.02, 0, 1.225), "M_BoyaKoyu", axis=(0, 1, 0), sides=44, bone="CameraEl")
    for y0, y1, z0, z1 in ((-.13, .02, 1.16, 1.33), (.05, .14, 1.24, 1.33), (.05, .13, 1.13, 1.20)):
        x = 4.02 + math.sqrt(r * r - max(abs(y0), abs(y1)) ** 2 - max(abs(z0 - 1.225), abs(z1 - 1.225)) ** 2)
        box(x - .02, 4.02 + r + .002, y0 - .014, y1 + .014, z0 - .014, z1 + .014, "M_BoyaKoyu", bevel=.008, bone="CameraEl")
        box(4.02 + r - .004, 4.02 + r + .006, y0, y1, z0, z1, "M_KameraCam", bevel=.004, bone="CameraEl")


def rotor():
    rotor_bones(HUB)
    lathe([(.26, -.34), (.22, -.27), (.16, -.22), (.14, -.16)], HUB, "M_BoyaKoyu", sides=32)
    lathe([(.13, -.20), (.26, -.195), (.275, -.175), (.275, -.150), (.13, -.145)], HUB, "M_RotorGobek", sides=34)
    spin = dict(bone="Rotor")
    lathe([(.13, -.135), (.28, -.13), (.29, -.11), (.29, -.085), (.13, -.08)], HUB, "M_RotorGobek", sides=34, **spin)
    lathe([(.09, -.10), (.09, -.06), (.24, -.05), (.27, -.03), (.27, .03), (.24, .05), (.10, .06)], HUB, "M_RotorGobek", sides=34, **spin)
    lathe([(.30, .055), (.355, .06), (.372, .075), (.36, .10), (.30, .165), (.19, .22), (.08, .243), (0, .245)], HUB, "M_BoyaParca", sides=52, **spin)
    rows = [(.88, .06, .07, .60), (1.10, .08, .11, .36), (1.5, .10, .21, .18), (2.0, .12, .33, .125), (2.55, .13, .395, .11), (4.0, .13, .40, .105), (5.30, .13, .40, .095), (5.50, .11, .40, .09), (5.72, .02, .385, .07), (5.87, -.10, .35, .05), (5.95, -.19, .30, .03)]
    for k, own, pal in main_blades(HUB, 5, rows, lambda r: 6.5 - 10 * r / 5.95, lambda r: .032 * r - .0100 * r * r, phase=.18, hinge=.36, band=(5.06, 5.28)):
        hull([(.26, .085, -.045), (.26, -.085, -.045), (.26, .085, .045), (.26, -.085, .045), (.50, .095, -.06), (.50, -.095, -.06), (.50, .095, .06), (.50, -.095, .06), (.96, .055, -.045), (.96, -.055, -.045), (.96, .055, .045), (.96, -.055, .045)], "M_RotorGobek", sym=False, bevel=.018, **pal)
        lathe([(.07, -.058), (.078, -.03), (.078, .03), (.07, .058)], (.34, 0, 0), "M_KaucukSiyah", sides=22, **pal)
        for x in (.78, .90):
            lathe([(.022, -.072), (.022, .072), (.013, .080), (0, .080)], (x, 0, 0), "M_Civata", sides=10, **pal)
        lathe([(.024, 0), (.040, .012), (.040, .20), (.020, .22), (.016, .34), (0, .34)], (.34, -.155, 0), "M_RotorGobek", axis=(1, .12, 0), sides=16, **pal)
        hull([(.40, .085, -.028), (.40, .085, .028), (.52, .095, -.028), (.52, .095, .028), (.30, .22, -.028), (.36, .22, -.028), (.30, .22, .018), (.36, .22, .018)], "M_RotorGobek", sym=False, bevel=.008, **pal)
        rod((.335, .21, -.02), (.25, .13, -.115), .013, "M_Celik", sides=8, **own)
    # Kuyruk rotoru: iki pal, solda
    out = Vector((0, 1, 0))
    bones["TailRotor"] = ("Root", tuple(TAIL))
    lathe([(.07, -.12), (.085, -.05), (.085, .04), (.065, .06), (.05, .11), (0, .115)], TAIL, "M_RotorGobek", axis=out, sides=24, bone="TailRotor")
    rows = [(.20, .05, .05, .40), (.32, .065, .13, .20), (.44, .07, .225, .115), (.8, .07, .235, .10), (1.10, .07, .235, .095), (1.145, .04, .22, .06), (1.16, .01, .20, .03)]
    for e, t, base in tail_blades(TAIL, out, (32, 212), rows, lambda r: 11 - 7 * r / 1.16, band=(.86, 1.0), sense=-1):
        m = frame(e, t, out, base)
        box(.02, .27, -.055, .055, -.022, .022, "M_RotorGobek", move=m, bevel=.008, bone="TailRotor")
        lathe([(.018, -.035), (.018, .035), (0, .04)], (.22, 0, 0), "M_Civata", sides=8, move=m, bone="TailRotor")
        rod(TAIL + out * .10 + e * .05, base + e * .23 + t * .08, .010, "M_Celik", sides=8, bone="TailRotor")


def fittings(skin, crown, pod):
    side_lights(-.02, 1.94, Z_WING)
    beacon((-.9, 0, 2.985))
    beacon((-7.95, 0, 3.69), r=.028)
    tail_light((-8.285, 0, 3.575))
    p = drape(skin, "alt", [(3.0, 0)], 1, 0, closed=False)[0]
    search_light(p, (.45, 0, -.9), .085)
    for x, h, c in ((2.55, .10, .16), (-1.95, .22, .20), (-3.30, .20, .18), (.2, .16, .16)):
        blade_antenna(skin, "alt", x, 0, 1, h, c)
    blade_antenna(skin, "ust", -3.55, 0, 1, .26, .19)
    lathe([(.09, -.03), (.09, .03), (.06, .05), (0, .055)], (-4.35, 0, 2.27), "M_BoyaParca", sides=24)
    lathe([(.018, 0), (.012, .06), (.004, .1), (.003, .95), (0, .95)], (-2.9, .08, 2.34), "M_MatSiyah", axis=(-.35, .1, .9), sides=6)
    # Tel kesiciler ve silecek
    wing([((1.02, 0, 2.72), (.74, 0, 2.80), .10, (0, 1, 0)), ((1.10, 0, 3.02), (1.02, 0, 3.01), .08, (0, 1, 0))], "M_BoyaParca", points=6)
    wing([((3.72, 0, .56), (3.44, 0, .54), .10, (0, 1, 0)), ((3.58, 0, .34), (3.48, 0, .345), .08, (0, 1, 0))], "M_BoyaParca", points=6)
    for x in (2.66, 1.39):
        bead(drape(skin, "ust", [(x, -.24), (x, .24)], 1, .004, closed=False), .013, "M_BoyaParca", sides=5)
    for s in (1, -1):
        rod((.34, s * 1.915, Z_WING), (.66, s * 1.915, Z_WING), .011, "M_Celik", end=.006, sides=8)
        louvres(pod, "yan", -.48, -.82, 2.26, 2.66, 5, s)
        for x, z in ((-7.6, 1.86), (3.55, .98)):  # ikaz algılayıcıları
            hit = drape(skin, "yan", [(max(x, -6.4), z)], s, 0, closed=False)
            for r in hit[:1]:
                d = (-.5, s * .8, 0) if x < 0 else (.7, s * .7, 0)
                lathe([(.055, -.05), (.055, .035), (.038, .05), (0, .05)], r, "M_BoyaParca", axis=d, sides=18)
                lathe([(.030, .045), (.018, .06), (0, .062)], r, "M_KameraCam", axis=d, sides=14)
        for x, z in ((1.62, 1.60), (1.18, 1.60), (2.86, .98)):  # tutamaklar
            handle(skin, "yan", (x, z), (x - .17, z), s, .009, .035, "M_BoyaKoyu")
        for x, z in ((1.75, .82), (2.75, .72), (.30, 1.22), (-3.3, 1.42)):  # basamaklar
            patch(skin, "yan", rect(x - .07, x + .07, z - .040, z + .040, .018), "M_MatSiyah", s, .006)
    q = drape(skin, "yan", [(-4.9, 1.78)], -1, 0, closed=False)[0]  # aldatıcı kovanları
    box(q.x - .15, q.x + .15, q.y - .10, q.y + .04, q.z - .10, q.z + .10, "M_BoyaParca", bevel=.01)
    for i in range(6):
        for j in range(5):
            box(q.x - .138 + i * .047, q.x - .099 + i * .047, q.y - .104, q.y - .097, q.z - .092 + j * .038, q.z - .060 + j * .038, "M_MatSiyah")


def t129(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_03", "Helikopter_03.blend")
    body = Loft(BODY, .08)
    interior(source, [((1.15, -.46, 1.9), (2.62, .46, 3.2), (-.30, 0, -.64), .88), ((2.70, -.46, 1.55), (4.30, .46, 3.0), (-.60, 0, -1.02), .84)], body)
    looks(GREEN_)
    body, skin, crown, pod = fuselage()
    wings()
    tail()
    gear()
    gun_and_eyes()
    rotor()
    fittings(skin, crown, pod)
    box(.87, .91, -.30, .30, .72, 2.55, "M_KokpitGri", bevel=.01)
    return {"paint": lambda shape, folder, name: coat(body, folder, name), "tilt": (TILT, SPIN)}


def coat(body, folder, name):
    g = Lines(body)
    lead, trail = (lambda z: float(np.interp(z, (1.94, 3.35), (-5.84, -7.18)))), (lambda z: float(np.interp(z, (1.94, 3.35), (-7.04, -8.10))))
    fin = lambda f, z0, z1, n=6: [(lead(z) + f * (trail(z) - lead(z)), z) for z in (z0 + (z1 - z0) * k / n for k in range(n + 1))]
    ribs = list(np.arange(-2.7, -6.7, -.40))

    def sides(c, s):
        g.frames(c, ribs, seam=4)
        g.stringers(c, -2.6, -6.6, (.18, .40, .62, .84), seams=(.62,))
        g.frames(c, (.6, -.2, -1.0, -1.8, -2.4), .05, .60, double=True)
        for o in SIDE.values():
            framed(c, [o], .035, .04)
        for o in (rounded([(3.46, 1.53), (3.26, 1.10), (2.68, 1.06), (2.25, 1.40), (2.22, 1.88), (2.36, 2.10), (2.70, 2.07)], .05), rounded([(2.20, 2.12), (2.17, 1.71), (1.30, 1.71), (.92, 1.92), (.85, 2.18), (.86, 2.72), (1.40, 2.68)], .05)):
            c.groove(o, .006, 2.2, True)
        c.groove([(2.42, .55), (2.42, .84)], .005, 1.8)
        for o in (rounded([(2.13, .60), (1.55, .60), (1.58, 1.06), (2.08, 1.05)], .04), rounded([(1.20, .68), (.60, .72), (.58, 1.12), (1.20, 1.14)], .06), rect(3.12, 3.56, .60, .80, .03)):
            door(c, o, 1.1, .006, 2.2)
        # Motor kaportası
        door(c, rect(-1.72, -.29, 2.09, 2.82, .05), 1.0)
        c.groove([(-1.72, 2.05), (-1.72, 2.84)], .005, 2.0)
        c.rivets([(-1.74, 2.05), (-1.74, 2.82)], .034)
        c.rivets([(-.27, 2.05), (-.27, 2.88)], .034)
        hatch(c, -1.25, 2.42, .34, .18)
        hatch(c, -2.0, 2.40, .22, .22)
        c.groove([(.60, 1.55), (-2.65, 1.50)], .005, 2.0)
        for x, z, w, h in ((.05, 1.18, .34, .26), (-.62, 1.22, .40, .34), (-1.22, 1.28, .40, .34), (-1.85, 1.36, .42, .34), (-2.42, 1.70, .30, .30), (-3.05, 1.62, .30, .22), (-4.3, 1.72, .34, .22), (-5.4, 1.80, .26, .16)):
            hatch(c, x, z, w, h)
        port(c, -.35, 1.68, .055)
        # Dik kuyruk
        for f in (.18, .68):
            c.groove(fin(f, 2.2, 3.32), .005, 1.8)
            c.rivets(fin(f + .03, 2.2, 3.32), .028)
        for z in np.arange(2.30, 3.34, .25):
            c.rivets([(lead(z) + .18 * (trail(z) - lead(z)), z), (trail(z) + .02, z)], .028)
        # İşaretler
        c.text("KARA KUVVETLERİ", -3.95, 1.52, .125, BLACK, .85, 1.05)
        z = 2.92
        flag(c, fin(.52, z, z)[0][0], z, .27, RED, WHITE)
        c.text("22-1048", fin(.55, 2.52, 2.52)[0][0], 2.52, .10, BLACK, .85)
        roundel(c, -2.95, 1.95, .145, RED, WHITE)
        for words, x, z, size, ink in (("KURTARMA", 1.85, 1.62, .028, AMBER), ("KANOPİ AÇMA", 3.02, 1.03, .020, AMBER), ("YAKIT JP-8", -.35, 1.80, .020, WHITE), ("DİKKAT: KUYRUK ROTORU", -5.7, 1.98, .026, (.40, .03, .02)), ("TOPRAKLAMA", -.62, 1.00, .014, WHITE), ("BASMAYIN", -1.6, 1.99, .024, BLACK)):
            c.text(words, x, z, size, ink, .75)
        c.fill([(-5.72, 1.56), (-5.77, 1.56), (-5.77, 2.10), (-5.72, 2.10)], (.40, .03, .02), .55)
        return g.tones([-2.6] + ribs[::3] + [-6.7], (0, .40, .62, 1), 64) + [(rect(-1.72, -.29, 2.09, 2.82, .01), 1.05), (rect(1.55, 2.13, .60, 1.06, .01), 1.05)]

    def top(c, s):
        for k in (1, -1):
            c.groove([(.55, k * .38), (-1.8, k * .30)], .006, 2.0)
            c.rivets([(.55, k * .41), (-1.8, k * .33)], .034)
            c.groove([(.4, k * .62), (-2.2, k * .60)], .005, 1.8)
            c.rivets([(-2.8, k * .22), (-6.0, k * .10)], .028)
            c.text("BASMAYIN", -1.45, k * .62, .032, BLACK, .7)
        for x in (.30, -.29, -.95, -1.72, -2.2):
            c.groove([(x, -.88), (x, .88)], .005, 1.8)
            c.rivets([(x - .02, -.88), (x - .02, .88)], .034)
        for x in np.arange(-2.9, -6.2, -.50):
            c.groove([(x, -.12), (x, .12)], .005, 1.8)

    def bottom(c, s):
        g_ = lambda x: .85 * body.at(x)[2]
        for x in np.arange(3.2, -6.4, -.42):
            c.rivets([(x, -g_(x)), (x, g_(x))], .030)
        for y in (-.33, 0, .33):
            c.rivets([(3.2, y), (-2.4, y)], .030)
        for x0, x1, y0, y1 in ((2.3, 1.5, -.3, .3), (.7, .0, -.3, .3), (-.8, -1.6, -.28, .28), (-2.2, -2.8, -.24, .24), (-3.8, -4.3, -.18, .18)):
            o = rect(x0, x1, y0, y1)
            c.plate(o, .9)
            c.groove(o, .005, 1.8, True)

    def nose(c, s):
        c.groove(rect(-.16, .16, .62, .84, .02), .004, 1.5, True)

    def tailplane(c, s):
        for y in np.arange(-1.2, 1.25, .30):
            c.rivets([(y, -6.34), (y, -6.84)], .028)
        c.groove([(-1.3, -6.70), (1.3, -6.70)], .0035, 1.4)
        for y in (-.8, .8):
            c.text("BASMAYIN", y, -6.60, .040, BLACK, .7)

    def planks(c, s):
        for y in np.arange(-1.8, 1.85, .28):
            c.rivets([(y, .30), (y, -.42)], .030)
        for x in (.18, -.12, -.36):
            c.rivets([(-1.85, x), (1.85, x)], .030)
        c.groove([(-1.88, -.36), (1.88, -.36)], .005, 1.8)
        for y in (-1.3, 1.3):
            c.text("BASMAYIN", y, -.30, .036, BLACK, .7)

    blotch = lambda size, seed, level: (lambda P: smooth(-.045, .045, .9 * noise3(P * (.60, .8, .80), size, seed) + .10 * noise3(P, .35, seed + 1) + level))
    dull = lambda ink: tuple(1.18 * v + .012 for v in ink)
    spec = {"color": GREEN_, "faded": dull(GREEN_), "camo": [(SAND, dull(SAND), blotch(1.35, 41, .02)), (BROWN, dull(BROWN), blotch(1.45, 63, -.12))], "waves": .8,
            "plumes": [((-2.55, s * .72, 2.40), (-6.2, s * .20, 2.05), .26, .55, 1.0) for s in (1, -1)] + [((3.9, 0, .50), (2.6, 0, .55), .20, .40, .5)],
            "wear": [((2.0, s * .54, 1.1), .45, .7) for s in (1, -1)] + [((1.3, s * .55, 1.6), .35, .8) for s in (1, -1)] + [((.05, s * .82, 2.45), .32, .6) for s in (1, -1)] + [((.1, s * .8, 1.75), .4, .6) for s in (1, -1)]}
    whole, span = (-8.40, 4.55), (.44, 3.76)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), (-8.40, 4.55), (-1.02, 1.02), False, top), ("alt", "alt", (0, 1), (-8.40, 4.55), (-1.02, 1.02), False, bottom),
                                 ("on", "on", (1, 2), (-1.02, 1.02), (.44, 3.76), False, nose), ("stab_ust", "ust", (1, 0), (-1.37, 1.37), (-6.93, -6.20), True, tailplane), ("stab_alt", "alt", (1, 0), (-1.37, 1.37), (-6.93, -6.20), False, tailplane),
                                 ("kanat_ust", "ust", (1, 0), (-1.97, 1.97), (-.66, .72), True, planks), ("kanat_alt", "alt", (1, 0), (-1.97, 1.97), (-.66, .72), False, planks)], spec, 71)


MODELS = {"T129_01": t129}
