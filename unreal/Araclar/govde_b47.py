# Bell 47G'nin dışı: cam küre kabin, açık motor, eyer depolar, kafes kuyruk, kızak. Rotor çapı, göbek yükseklikleri, dengeleyici çubuk, kuyruk rotoru ve
# gövde boyu Commons'taki ölçülü H-13B çiziminden (kamu malı); H-13B'nin kapalı kuyruğu yerine 47G'nin kafesi çizildi. Kafesin, motorun ve deponun ölçüleri göz kararıdır.
from govde_ortak import *  # noqa: F403

HUB, TAIL = Vector((0, 0, 2.57)), Vector((-6.46, .16, 1.93))
RED_, CREAM, STEEL = (.36, .016, .014), (.60, .59, .55), (.30, .31, .31)
BUBBLE = [  # x, alt, üst, yarı en, orta z, köşeler, yatma
    (1.985, 1.06, 1.30, .10, 1.18, 2, 2, 0), (1.96, .94, 1.44, .25, 1.18, 2, 2, 0), (1.88, .79, 1.60, .41, 1.18, 2, 2.1, 0), (1.74, .66, 1.75, .54, 1.18, 2, 2.2, 0), (1.54, .56, 1.88, .645, 1.17, 2.05, 2.4, 0), (1.30, .50, 1.97, .71, 1.16, 2.1, 2.6, 0),
    (1.05, .475, 2.015, .74, 1.15, 2.15, 2.8, 0), (.80, .47, 2.01, .735, 1.14, 2.2, 3, 0), (.60, .475, 1.96, .70, 1.13, 2.3, 3, 0), (.44, .49, 1.87, .65, 1.12, 2.4, 3, 0), (.36, .52, 1.78, .60, 1.12, 2.5, 3, 0)]
TANKS = [(.42, 1.52, 1.62, .06, 1.57, 2, 2, 0, .50), (.38, 1.43, 1.71, .15, 1.57, 2, 2, 0, .50), (.26, 1.35, 1.80, .225, 1.575, 2, 2, 0, .50), (.05, 1.31, 1.84, .26, 1.575, 2, 2, 0, .50), (-.35, 1.31, 1.84, .26, 1.575, 2, 2, 0, .50), (-.56, 1.35, 1.80, .225, 1.575, 2, 2, 0, .50), (-.68, 1.43, 1.71, .15, 1.57, 2, 2, 0, .50), (-.72, 1.52, 1.62, .06, 1.57, 2, 2, 0, .50)]
DOOR = rounded([(1.30, .86), (.54, .86), (.50, 1.62), (.66, 1.82), (.98, 1.86), (1.34, 1.60), (1.42, 1.20)], [.10, .08, .12, .10, .12, .12, .12])


def island(o, k):
    mark = o.data.attributes.new("ada", "INT", "FACE")
    for a in mark.data:
        a.value = k
    return o


def fuselage():
    body = Shell(BUBBLE, 104, .05)
    # Kürenin camı kapı boşluğu dışında bütün üst yarıyı kaplar; altta boyalı tabla kalır
    dome = rounded([(2.4, .84), (1.42, .72), (.47, .72), (.47, 2.4), (2.4, 2.4)], .03)
    skin = cabin_shell(body, [opening("yan", dome, -3, 3, False, bead=.010)], .38, 1.96, .018, floor=.62, lining="M_KokpitGri", gap=.006)
    for s in (1, -1):  # kapı çerçevesi ve ön birleşim çizgisi
        bead(drape(skin, "yan", DOOR, s, .004), .012, "M_BoyaKoyu", sides=8)
        q = drape(skin, "yan", [(1.36, 1.02)], s, .012, closed=False)
        if q:
            handle(skin, "yan", (.72, 1.0), (.60, 1.0), s, .008, .035, "M_Celik")
    ring = [Vector((1.36, y, z)) for y, z in body.section(1.36) if z > .72]
    ring.sort(key=lambda p: math.atan2(p.z - .72, p.y))
    bead(ring, .009, "M_BoyaKoyu", sides=6)
    # Arka duvar: yangın bölmesi
    hull([(.40, .58, .56), (.40, .60, 1.55), (.40, .42, 1.80), (.36, .58, .56), (.36, .60, 1.55), (.36, .42, 1.80), (.40, .40, .50), (.36, .40, .50)], "M_InisTakimi", bevel=.012)
    # Göbek tablası arkaya motorun altına uzanır
    hull([(.42, .50, .54), (.42, .52, .70), (-.62, .36, .58), (-.62, .38, .70), (.42, .34, .48), (-.62, .24, .54)], "M_Boya", bevel=.03)
    return body, skin


def cabin():
    # Üç kişilik koltuk, konsol, kumandalar
    box(.50, .98, -.60, .60, .62, .84, "M_KokpitGri", bevel=.02)
    hull([(1.00, .60, .84), (1.00, .60, .93), (.50, .60, .84), (.50, .60, .95)], "M_KoltukGri" if "M_KoltukGri" in bpy.data.materials else "M_MatSiyah", bevel=.03, segments=3)
    hull([(.58, .60, .93), (.50, .60, .93), (.45, .56, 1.46), (.40, .56, 1.46)], "M_KoltukGri" if "M_KoltukGri" in bpy.data.materials else "M_MatSiyah", bevel=.03, segments=3)
    hull([(1.52, .11, .62), (1.40, .11, .62), (1.50, .13, 1.06), (1.40, .13, 1.06)], "M_BoyaKoyu", bevel=.015)
    hull([(1.50, .20, 1.06), (1.38, .20, 1.06), (1.47, .22, 1.30), (1.38, .20, 1.30)], "M_MatSiyah", bevel=.02)
    for y, z in ((-.13, 1.23), (0, 1.23), (.13, 1.23), (-.13, 1.12), (0, 1.12), (.13, 1.12)):
        lathe([(.046, 0), (.046, .006), (.040, .008)], (1.385, y, z), "M_Celik", axis=(-1, 0, 0), sides=22)
        lathe([(.040, .004), (0, .005)], (1.385, y, z), "M_MotorIc", axis=(-1, 0, 0), sides=20)
    for y in (.34, -.34):
        pipe(curve([(1.34, y, .62), (1.24, y, .86), (1.10, y, 1.02), (1.10, y, 1.16)]), .012, "M_MatSiyah", sides=10)
        lathe([(.018, 0), (.020, .10), (.012, .12), (0, .12)], (1.10, y, 1.14), "M_KaucukSiyah" if "M_KaucukSiyah" in bpy.data.materials else "M_MatSiyah", sides=14)
        for k in (.09, -.09):
            pipe([(1.58, y + k, .62), (1.62, y + k, .74), (1.60, y + k, .80)], .010, "M_Celik", sides=8)
            box(1.585, 1.60, y + k - .045, y + k + .045, .72, .84, "M_MatSiyah", bevel=.004)
        rod((.92, y + .22 * (1 if y > 0 else -1), .84), (1.22, y + .20 * (1 if y > 0 else -1), 1.0), .013, "M_MatSiyah", sides=10)


def engine():
    # Dik duran altı silindirli motor, fanı üstte
    lathe([(0, .70), (.17, .70), (.19, .74), (.19, 1.18), (.21, 1.22), (.21, 1.30), (.15, 1.34), (.15, 1.46), (0, 1.46)], (0, 0, 0), "M_InisTakimi", sides=36)
    for z in (.78, .955, 1.13):
        for s in (1, -1):
            for k in range(8):  # soğutma dilimleri
                y = .20 + .030 * k
                lathe([(0, .006), (.080 - .0015 * k, .006), (.080 - .0015 * k, -.006), (0, -.006)], (0, s * y, z), "M_Celik" if k % 2 else "M_BoyaKoyu", axis=(0, s, 0), sides=20)
            box(-.075, .075, s * .435 - .025, s * .435 + .025, z - .06, z + .06, "M_BoyaKoyu", bevel=.012)
            pipe(curve([(.07, s * .42, z), (.16, s * .46, z - .03), (.20, s * .44, z - .10)]), .020, "M_EgzozMetal", sides=10)
            rod((-.06, s * .40, z), (-.17, s * .18, z), .016, "M_Celik", sides=8)
    pipe(curve([(.20, .44, 1.04), (.21, .45, .80), (.20, .44, .64), (.05, .42, .54), (-.45, .40, .50), (-.70, .40, .48)]), .035, "M_EgzozMetal", sides=16, mirror=True)
    lathe([(.30, 1.34), (.34, 1.36), (.34, 1.50), (.30, 1.52)], (0, 0, 0), "M_BoyaParca", sides=40)
    for k in range(14):
        a = 2 * math.pi * k / 14
        rod((.10 * math.cos(a), .10 * math.sin(a), 1.43), (.29 * math.cos(a), .29 * math.sin(a), 1.44), .012, "M_BoyaKoyu", sides=6)
    lathe([(.20, 1.50), (.19, 1.62), (.12, 1.74), (.085, 1.84), (.06, 1.88)], (0, 0, 0), "M_InisTakimi", sides=30)
    box(-.42, -.24, -.12, .12, .72, .98, "M_BoyaKoyu", bevel=.02)   # akü, yağ kabı
    lathe([(0, -.16), (.10, -.15), (.115, -.12), (.115, .12), (.10, .15), (0, .16)], (-.34, 0, 1.18), "M_BoyaParca", axis=(0, 1, 0), sides=26)
    # Motor sehpası
    q = [(.36, .40, .66), (.36, .36, 1.52), (-.52, .30, 1.44), (-.56, .30, .66)]
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3)):
        rod(q[a], q[b], .014, "M_BoyaKoyu", sides=10, mirror=True)
    for p in q[1:]:
        rod((p[0], -p[1], p[2]), p, .012, "M_BoyaKoyu", sides=8)
    # Eyer depolar ve kuşakları
    Shell(TANKS, 44, .06).solid("M_Boya", mirror=True)
    for x in (.12, -.42):
        ring = [(x, .50 + .266 * math.cos(a), 1.575 + .271 * math.sin(a)) for a in (2 * math.pi * k / 36 for k in range(37))]
        pipe(ring, .007, "M_Celik", sides=6, mirror=True)
    lathe([(.035, 0), (.035, .03), (.028, .04), (0, .04)], (.02, .50, 1.835), "M_Celik", sides=20, mirror=True)


def tail():
    # Üç boylamalı kafes: ikisi üstte, biri altta; araları çapraz
    xs = [-.52, -1.20, -1.90, -2.62, -3.36, -4.12, -4.90, -5.62]
    f = lambda x: (x + .52) / (-5.62 + .52)
    top = lambda x, s: Vector((x, s * (.30 + (.07 - .30) * f(x)), 1.44 + .12 * f(x)))
    low = lambda x: Vector((x, 0, .70 + (1.34 - .70) * f(x)))
    for a, b in zip(xs, xs[1:]):
        for s in (1, -1):
            rod(top(a, s), top(b, s), .0165, "M_Celik", sides=10)
            rod(top(a, s), low(b), .011, "M_Celik", sides=8)
            rod(low(a), top(a, s), .011, "M_Celik", sides=8)
        rod(low(a), low(b), .0165, "M_Celik", sides=10)
        rod(top(a, 1), top(b, -1), .010, "M_Celik", sides=8)
        rod(top(a, 1), top(a, -1), .010, "M_Celik", sides=8)
    rod(top(xs[-1], 1), top(xs[-1], -1), .012, "M_Celik", sides=8)
    rod(low(xs[-1]), (-5.62, 0, 1.56), .014, "M_Celik", sides=8)
    # Kuyruk mili borusu: kafesin üstünde gider, sonunda yukarı kırılır
    pipe([(-.10, 0, 1.52), (-.60, 0, 1.58), (-5.45, 0, 1.63), (-5.62, 0, 1.65), (-6.40, 0, 1.91)], .030, "M_BoyaParca", sides=16)
    for x in (-1.2, -2.6, -4.1, -5.4):
        box(x - .02, x + .02, -.045, .045, 1.53, 1.66, "M_BoyaKoyu", bevel=.006)
    lathe([(0, .11), (.05, .10), (.075, .05), (.075, -.05), (.05, -.10), (0, -.11)], (-6.46, 0, 1.93), "M_InisTakimi", axis=(0, 1, 0), sides=24)
    # Yatay kuyruk, karın yüzgeci, kuyruk rotoru koruması
    o = wing([((-4.93, y, 1.60), (-5.35, y, 1.60), t, (0, 0, -1)) for y, t in ((-.60, .05), (-.55, .09), (0, .10), (.55, .09), (.60, .05))], "M_Boya", points=14, close=.01)
    island(o, 1)
    wing([((-5.10, 0, 1.40), (-5.60, 0, 1.42), .05, (0, 1, 0)), ((-5.35, 0, 1.12), (-5.72, 0, 1.14), .05, (0, 1, 0)), ((-5.50, 0, .92), (-5.74, 0, .93), .04, (0, 1, 0))], "M_Boya", points=10, close=.01)
    pipe(curve([(-5.62, 0, 1.36), (-5.90, 0, 1.04), (-6.35, 0, .90), (-6.95, 0, .98)]), .017, "M_Celik", sides=10)
    rod((-6.44, 0, 1.86), (-6.30, 0, .905), .010, "M_Celik", sides=8)


def skids():
    rail = curve([(1.78, 1.02, .24), (1.62, 1.03, .10), (1.35, 1.03, .045), (0, 1.03, .040), (-1.30, 1.03, .040), (-1.48, 1.03, .05)])
    pipe(rail, .036, "M_Boya", sides=16, mirror=True)
    for s, side in ((1, "L"), (-1, "R")):
        bones["Skid_" + side] = ("Root", (0, s * 1.03, .04))
    for x in (1.05, -.55):
        pipe(curve([(x, 1.03, .06), (x, .92, .30), (x, .66, .50), (x, .34, .555), (x, 0, .56)]), .032, "M_Boya", sides=16, mirror=True)
        lathe([(.045, -.05), (.048, 0), (.045, .05)], (x, 1.03, .05), "M_BoyaKoyu", axis=(1, 0, 0), sides=18, mirror=True)
    lathe([(0, .035), (.085, .035), (.095, .02), (.095, -.02), (.085, -.035), (0, -.035)], (-1.05, 1.13, .13), "M_Lastik", axis=(0, 1, 0), sides=26, mirror=True)
    for x in (.55, .25):  # basamak
        rod((x, 1.02, .07), (x, .78, .42), .010, "M_BoyaKoyu", sides=8, mirror=True)
    box(.20, .60, .74, .90, .40, .425, "M_MatSiyah", mirror=True, bevel=.006)


def rotor():
    rotor_bones(HUB)
    lathe([(.055, 1.82), (.055, 1.95)], (0, 0, 0), "M_InisTakimi", sides=22)
    lathe([(.05, -.60), (.13, -.59), (.14, -.57), (.14, -.55), (.05, -.54)], HUB, "M_RotorGobek", sides=28)
    spin = dict(bone="Rotor")
    lathe([(.036, -.70), (.036, .10), (.028, .12), (0, .12)], HUB, "M_Krom", sides=22, **spin)
    lathe([(.05, -.52), (.14, -.51), (.15, -.49), (.15, -.47), (.05, -.46)], HUB, "M_RotorGobek", sides=28, **spin)
    hull([(.24, .075, -.05), (.24, .075, .05), (-.24, .075, -.05), (-.24, .075, .05), (.30, .05, -.04), (.30, .05, .04), (-.30, .05, -.04), (-.30, .05, .04)], "M_RotorGobek", bevel=.015, move=Matrix.Translation(HUB), **spin)
    lathe([(.05, .05), (.055, .08), (.045, .11), (0, .115)], HUB, "M_Civata", sides=18, **spin)
    rows = [(.62, .045, .05, .60), (.82, .06, .13, .28), (1.05, .075, .25, .15), (1.4, .08, .285, .13), (3.0, .08, .285, .12), (5.1, .08, .285, .115), (5.30, .075, .28, .10), (5.352, .05, .24, .04)]
    for k, own, pal in main_blades(HUB, 2, rows, lambda r: 6 - 6 * r / 5.35, lambda r: .030 * r - .0050 * r * r, hinge=.30, band=(5.02, 5.22)):
        lathe([(.055, 0), (.062, .02), (.062, .26), (.045, .30), (.045, .42)], (.26, 0, 0), "M_RotorGobek", axis=(1, 0, 0), sides=20, **pal)
        hull([(.60, .055, -.022), (.60, -.055, -.022), (.60, .055, .022), (.60, -.055, .022), (1.02, .11, -.016), (1.02, -.14, -.016), (1.02, .11, .016), (1.02, -.14, .016)], "M_RotorGobek", sym=False, bevel=.008, **pal)
        for x in (.68, .80, .92):
            lathe([(.013, -.03), (.013, .03), (.008, .035), (0, .035)], (x, 0, 0), "M_Civata", sides=10, **pal)
        rod((.36, .10, -.02), (.12, .10, -.46), .010, "M_Celik", sides=8, **own)
        rod((.30, .06, 0), (.36, .11, -.02), .014, "M_Celik", sides=8, **own)
    # Dengeleyici çubuk: pallere dik, uçlarında ağırlık
    at = HUB + Vector((0, 0, -.13))
    rod(at + Vector((0, -1.24, 0)), at + Vector((0, 1.24, 0)), .011, "M_Celik", sides=10, **spin)
    for s in (1, -1):
        lathe([(0, -.075), (.024, -.07), (.036, -.035), (.036, .035), (.024, .07), (0, .075)], at + Vector((0, s * 1.27, 0)), "M_PervaneUc", axis=(0, 1, 0), sides=20, **spin)
        rod(at + Vector((.05, s * .20, 0)), HUB + Vector((.05, s * .10, -.46)), .009, "M_Celik", sides=8, **spin)
    lathe([(.05, -.03), (.06, 0), (.05, .03)], at, "M_RotorGobek", sides=20, **spin)
    out = Vector((0, 1, 0))
    bones["TailRotor"] = ("Root", tuple(TAIL))
    lathe([(.028, -.16), (.028, -.02), (.045, -.01), (.045, .03), (.03, .05), (0, .055)], TAIL, "M_RotorGobek", axis=out, sides=18, bone="TailRotor")
    rows = [(.12, .02, .025, .45), (.20, .03, .06, .22), (.32, .035, .115, .12), (.55, .035, .118, .11), (.82, .035, .118, .10), (.855, .02, .11, .06), (.865, .005, .10, .03)]
    for e, t, base in tail_blades(TAIL, out, (78, 258), rows, lambda r: 9 - 4 * r / .865, band=(.62, .72, .80), sense=1):
        box(.01, .15, -.024, .024, -.012, .012, "M_RotorGobek", move=frame(e, t, out, base), bevel=.004, bone="TailRotor")


def fittings(skin):
    side_lights(.80, .60, .60)
    beacon((-5.55, 0, 1.70), r=.028)
    tail_light((-5.74, 0, .93), r=.020)
    search_light((1.60, 0, .50), (.8, 0, -.45), .075)
    rod((1.95, -.12, .86), (2.24, -.12, .84), .009, "M_Celik", end=.006, sides=8)
    lathe([(.012, 0), (.008, .04), (.0035, .08), (.003, .85), (0, .85)], (-1.9, 0, 1.62), "M_MatSiyah", axis=(-.3, 0, .95), sides=6)


def b47(store):
    looks(RED_)
    for name, color, rough in (("M_BoyaParca", CREAM, .35), ("M_BoyaKoyu", (.040, .042, .045), .45), ("M_InisTakimi", STEEL, .42)):
        relook(name, color, rough)
    body, skin = fuselage()
    cabin()
    engine()
    tail()
    skids()
    rotor()
    fittings(skin)
    return {"paint": lambda shape, folder, name: coat(body, folder, name)}


def coat(body, folder, name):
    def sides(c, s):
        c.groove([(1.90, .80), (.46, .70)], .004, 1.6)
        c.rivets([(1.86, .775), (.48, .685)], .030)
        for x in (.95, .62):
            c.rivets([(x, .50), (x, .68)], .024)
        for x in (.32, -.62):
            c.groove([(x, 1.33), (x, 1.82)], .003, 1.4)
        c.rivets([(.30, 1.575), (-.60, 1.575)], .030)
        c.text("TC-CEK", -.15, 1.60, .16, CREAM, 1.0)
        c.text("YAKIT 100LL", -.15, 1.44, .035, CREAM, .9)
        c.text("BELL 47G", .94, .585, .055, CREAM, 1.0)

    def top(c, s):
        for y in (.5, -.5):
            c.groove([(.36, y), (-.68, y)], .003, 1.2)

    def bottom(c, s):
        for x in np.arange(1.7, -.6, -.25):
            c.rivets([(x, -.45), (x, .45)], .030)

    def nose(c, s):
        c.text("47", 0, .66, .14, CREAM, 1.0)

    def tailplane(c, s):
        for y in np.arange(-.5, .55, .2):
            c.rivets([(y, -4.98), (y, -5.32)], .024)

    stripes = [(CREAM, lambda x, y, z: np.minimum(.045 - np.abs(z - 1.60 + .24), .9 + x * 0)), (CREAM, lambda x, y, z: np.minimum(-5.52 - x, z - .5))]
    spec = {"color": RED_, "faded": (.38, .030, .024), "stripes": stripes, "waves": .3, "age": .34, "rough": .30, "plumes": [((-.70, s * .40, .52), (-1.8, s * .30, .80), .16, .4, .5) for s in (1, -1)], "wear": [((.4, s * .5, .6), .3, .5) for s in (1, -1)]}
    whole, span = (-5.85, 2.05), (0, 2.08)
    return paint(folder, name, [("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides), ("ust", "ust", (0, 1), (-1.65, 2.05), (-1.10, 1.10), False, top), ("alt", "alt", (0, 1), (-1.65, 2.05), (-1.10, 1.10), False, bottom),
                                 ("on", "on", (1, 2), (-1.10, 1.10), (0, 2.08), False, nose), ("stab_ust", "ust", (1, 0), (-.64, .64), (-5.40, -4.88), True, tailplane), ("stab_alt", "alt", (1, 0), (-.64, .64), (-5.40, -4.88), False, tailplane)], spec, 29, 4096, 4096)


MODELS = {"B47_01": b47}
