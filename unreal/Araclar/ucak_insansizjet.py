# Jet motorlu insansız uçaklar: Bayraktar KIZILELMA, TUSAŞ ANKA-III, Northrop Grumman X-47B.
# KIZILELMA 14,5 x 10 x 3,5 m ve ANKA-III 8,9 x 13,1 x 2,5 m üretici belgelerindendir. KIZILELMA'nın hatları Commons'taki fotoğraflardan okundu (uçlarda ~25 cm hata olabilir).
# ANKA-III'ün yakın fotoğrafı bulunamadı: hatları ai_sim'deki eski modelin yayımlanan boya ve açıklığa çekilmiş hâlidir.
# X-47B Commons'taki üç görünüşten ölçüldü (11,63 x 18,92 m).
# Tablolar burun ucunda x = 0, yerde z = 0 olan eksende yazılır.
from ucak_yerli import *  # noqa: F401,F403

SLATE, NIGHT, SHIP = (.118, .128, .136), (.062, .076, .096), (.300, .322, .340)
CHALK = (.56, .57, .57)


def lines(*table):
    """(x, değer) dizisinden ara değer; x burundan geriye eksi yönde gider."""
    xs, vs = zip(*sorted(table))
    return lambda x: float(np.interp(x, xs, vs))


def bell(u, m=0.0):
    """Ortada 1, kenarda 0: m = 0 eteği açılan çan, m = 1 yarım elips."""
    u = min(abs(u), 1)
    return lerp(.5 * (1 + math.cos(math.pi * u)), math.sqrt(1 - u * u), m)


class Kite:
    """Uçan kanadın orta gövdesi. le, te: (y, x) çizgileri; ratio: (y, kalınlık oranı); plane: kanat düzleminin yüksekliği; top, belly: orta çizgide üst ve alt; hump, keel: kamburun ve karnın yarı eni; round_: kesitin yuvarlaklığı."""

    def __init__(self, le, te, ratio, plane, top, belly, hump, keel, round_, X, Z, stations, step=.12, over=11, under=8, kind="ince"):
        at = lambda t: (lambda y: float(np.interp(y, *zip(*t))))
        self.le, self.te, self.ratio, self.plane, self.kind = at(le), at(te), at(ratio), plane, kind
        self.end = le[-1][0]
        self.data = top, belly, hump, keel, round_
        rows = []
        for x in stations:
            w = self.wide(x)
            low = [(w * t, Z(self.low(x, w * t, w)), .3) for t in np.linspace(0, 1, under + 1)[:-1]]
            high = [(w * t, Z(self.high(x, w * t, w)), .3) for t in np.linspace(1, 0, over + 1)[1:]]
            p, h = self.plane(x), max(self.half(x, w), .004)
            rows.append((X(x), *low, (w, Z(p - h), .003), (w, Z(p + h), .003), *high))
        self.body = Loft(rows, step, sharp=True, fill=1, arc=2)

    def wide(self, x):
        """x'teki yarı en: ön kenar ile arka kenar çizgisinin arasında kalan en dış nokta."""
        q = np.linspace(0, self.end, 600)
        inside = [y for y in q if self.le(y) >= x >= self.te(y)]
        return max(max(inside, default=0), .02)

    def half(self, x, y):
        a, b = self.le(y), self.te(y)
        s = min(max((a - x) / max(a - b, 1e-6), 0), 1)
        return float(half(s, self.kind)) * self.ratio(y) * (a - b)

    def high(self, x, y, w):
        top, _, hump, _, round_ = self.data
        return self.plane(x) + self.half(x, y) + max(top(x) - self.plane(x) - self.half(x, 0), 0) * bell(y / min(hump(x), w), round_(x))

    def low(self, x, y, w):
        _, belly, _, keel, round_ = self.data
        return self.plane(x) - self.half(x, y) - max(self.plane(x) - self.half(x, 0) - belly(x), 0) * bell(y / min(keel(x), w), round_(x))

    def surface(self, qs, X, Z):
        """Arka kenardaki oynar parçalar için aynı kesitte yüzey."""
        return Surface([(q, (X(self.le(q)), q, Z(self.plane(self.te(q)))), (X(self.te(q)), q, Z(self.plane(self.te(q)))), self.ratio(q)) for q in qs], self.kind)


def cap(skin, x, r, high=.05, y=0.0, look="M_BoyaParca"):
    """Sırttaki alçak kubbe; yüksekliği yüzeyden okunur."""
    p, *_ = skin.ray_cast(V(x, y, 9), V(0, 0, -1))
    lathe([(0, high), (.55 * r, .86 * high), (.88 * r, .45 * high), (r, 0), (r, -.03)], p, look, axis=(0, 0, 1), sides=30)


def hood(rows, rake, duct, X, Z, under=None, look="M_Boya", wall="M_HavaKanali"):
    """Sırttaki hava alığı: rows Shell kesitleri (x, alt, üst, yarı en, orta, üst köşelilik, alt köşelilik); rake dudağın (x, z) eğimi; duct aynı biçimde kanal. under: kanalın oyulacağı gövde."""
    put = lambda t: [(X(r[0]), Z(r[1]), Z(r[2]), r[3], Z(r[4]), *r[5:]) for r in t]
    outer, inner = Shell(put(rows), 72, .10), Shell(put(duct), 60, .10)
    o = coloured(outer.mesh(), look)
    (a, b), (c, d) = rake
    bite(o, coloured(prism("yan", [(X(a), Z(b)), (X(c), Z(d)), (X(c), Z(d) + 2), (X(a) + 3, Z(d) + 2), (X(a) + 3, Z(b))], -4, 4), look), least_=.2)
    bite(o, coloured(inner.mesh(), wall), least_=.2)
    if under is not None:
        bite(under, coloured(inner.mesh(), wall))
    parts.append((o, "Root"))
    tag(o, 0)
    return skin_of(o)


def white_name(c, X, Z, x, z, big, small, h, ink=CHALK):
    c.text(big, X(x), Z(z), h, ink, .95, 1.35)
    c.text(small, X(x), Z(z + 1.05 * h), .42 * h, ink, .9, 1.9)


# --- Bayraktar KIZILELMA ---
K_ROOT, K_LE, K_TE, K_T = 1.50, [(1.50, -7.30), (5.0, -10.50)], [(1.50, -12.15), (5.0, -11.69)], .052
K_BUTT = -5.35


def kizil_rows():
    out = []
    # Burun: üstü kubbe, yanında keskin kenar, altı iki eğik düzlem ve düz karın
    def fore(x, zb, zt, w, zc, b):
        h, r = zt - zc, min(.05, .25 * b)
        side = lambda t: (lerp(b, w, t), lerp(zb, zc - .004, t), .02)
        return (x, (0, zb, .02), (b, zb, r), side(.34), side(.67), side(.95), (w, zc - .004, .003), (w, zc + .004, .003), (.875 * w, zc + .33 * h, .2), (.63 * w, zc + .72 * h, .2), (.33 * w, zc + .945 * h, .2), (0, zt, .3))
    out += [fore(*r) for r in ((-.0, 2.005, 2.095, .045, 2.05, .02), (-.10, 1.965, 2.135, .095, 2.05, .04), (-.30, 1.90, 2.205, .185, 2.05, .08), (-.65, 1.785, 2.315, .335, 2.05, .145), (-1.10, 1.63, 2.44, .50, 2.05, .225), (-1.60, 1.475, 2.54, .650, 2.05, .305), (-2.10, 1.36, 2.612, .770, 2.05, .38),
                              (-2.70, 1.30, 2.668, .880, 2.045, .455), (-3.40, 1.275, 2.70, .965, 2.035, .51), (-4.05, 1.265, 2.70, 1.025, 2.025, .54))]
    # Alığın üstünden çıkan ince raf
    def shelf(x, zt, w):
        h = zt - 2.02
        return (x, (0, 1.265, .02), (.54, 1.265, .05), (.70, 1.50, .02), (.86, 1.74, .02), (1.0, 1.955, .03), (w, 2.0, .003), (w, 2.02, .003), (.93, 2.02 + .27 * h, .25), (.66, 2.02 + .70 * h, .2), (.34, 2.02 + .94 * h, .2), (0, zt, .3))
    out += [shelf(-4.22, 2.70, 1.30), shelf(-4.45, 2.695, 1.425), shelf(-4.9, 2.68, 1.43), shelf(K_BUTT + .012, 2.665, 1.435)]
    thick = lambda x: max(float(half((-7.30 - x) / 4.85, "ince")) * K_T * 4.85, .010) if x > -12.15 else .010
    def aft(x, zb, zt, b, w, zc, p2, p3, p4, p7=(1.02, .16), p8=(.70, .62), p9=(.36, .925)):
        h, t = zt - zc, thick(x)
        return (x, (0, zb, .02), (b, zb, .06), (*p2, .03), (*p3, .03), (*p4, .05), (w, zc - t, .003), (w, zc + t, .003), *[(a, zc + t + k * (h - t), .3) for a, k in (p7, p8, p9)], (0, zt, .3))
    wall = lambda b, zb, w, zc: [(lerp(b, w, t), lerp(zb, zc, u)) for t, u in ((.36, .33), (.70, .66), (.95, .93))]
    for x, zb, zt, b, w, zc in ((K_BUTT, 1.265, 2.665, 1.02, 1.435, 2.01), (-6.2, 1.26, 2.60, 1.02, 1.46, 1.99), (-7.0, 1.255, 2.55, 1.02, 1.49, 1.965), (-7.32, 1.255, 2.53, 1.02, K_ROOT, 1.95), (-7.7, 1.25, 2.51, 1.02, K_ROOT, 1.95), (-8.4, 1.25, 2.475, 1.02, K_ROOT, 1.95), (-9.3, 1.25, 2.44, 1.01, K_ROOT, 1.95), (-10.2, 1.25, 2.405, 1.0, K_ROOT, 1.95), (-11.0, 1.255, 2.38, .97, K_ROOT, 1.95), (-11.7, 1.27, 2.36, .90, K_ROOT, 1.95)):
        out.append(aft(x, zb, zt, b, w, zc, *wall(b, zb, w, zc - thick(x))))
    out += [aft(-12.16, 1.295, 2.345, .80, 1.49, 1.945, (.95, 1.50), (1.12, 1.70), (1.34, 1.88)), aft(-12.8, 1.35, 2.325, .56, 1.42, 1.93, (.66, 1.52), (.78, 1.72), (1.02, 1.87), (.92, .20), (.64, .66), (.33, .93)),
            aft(-13.38, 1.41, 2.30, .30, 1.30, 1.90, (.42, 1.52), (.52, 1.70), (.74, 1.84), (.66, .30), (.46, .74), (.24, .94))]
    return out


def kizilelma(store):
    blank(SLATE, (.20, .21, .22))
    relook("M_HavaKanali", (.24, .25, .26), .5)
    X, Z, line, pts, _ = frame(7.4, 0)
    body = Loft([(X(r[0]), *[(p[0], Z(p[1]), p[2]) for p in r[1:]]) for r in kizil_rows()], .08, fill=2, arc=3)
    o = coloured(body.mesh(), "M_Boya")
    parts.append((o, "Root"))
    tag(o, 0)
    ground = -.6
    well([o], X(-2.95), X(-4.42), -.21, .21, Z(1.86), ground, .04)
    doors(body, "NoseDoor", X(-2.95), X(-4.42), 0, .21, "dis", Z(1.285), 88, ground, Z(1.50), "acik", thick=.022)
    well([o], X(-6.90), X(-8.78), .80, 1.17, Z(1.965), ground, .05)
    doors(body, "MainDoor", X(-6.90), X(-8.78), .80, 1.17, "ic", Z(1.265), 84, ground, Z(1.62), "acik", thick=.022)
    # Yandaki alıklar: üst dudak öne uzanır
    side_intake(o, pts([(-4.62, 1.075, 1.965), (-4.40, 1.405, 1.99), (-5.02, 1.015, 1.272), (-5.08, .645, 1.272)]), pts([(K_BUTT, .93, 1.95), (K_BUTT, 1.42, 1.99), (K_BUTT, 1.015, 1.268), (K_BUTT, .50, 1.268)]),
                [(pts([(-5.95, .80, 1.98), (-5.80, 1.22, 1.95), (-5.95, .98, 1.40), (-6.05, .52, 1.40)]), [.10, .10, .12, .12]), (pts([(-6.7, .30, 2.06), (-6.7, .84, 2.02), (-6.7, .78, 1.50), (-6.7, .26, 1.50)]), [.24, .22, .22, .22])],
                [(X(-7.4), .42, Z(1.80), .315), (X(-8.0), .345, Z(1.82), .325)], [.04, .05, .06, .05], [.02, .03, .04, .03], wall=.026, cut=2)
    skin = skin_of(o)
    # Kanat
    t = lambda y: float(np.interp(y, [1.5, 4.8, 4.94, 5.0], [K_T, .046, .034, .018]))
    zw = lambda y: Z(1.95 - .010 * (y - 1.5))
    st = lambda y: (y, (X(float(np.interp(y, *zip(*K_LE)))), y, zw(y)), (X(float(np.interp(y, *zip(*K_TE)))), y, zw(y)), t(y))
    wing = Surface([st(y) for y in (1.495, 2.2, 3.0, 3.8, 4.5, 4.8, 4.94, 5.0)])
    trail = lambda y: float(np.interp(y, *zip(*K_TE)))
    lead = lambda y: float(np.interp(y, *zip(*K_LE)))
    wing.build([move("Slat", 2.05, 4.75, X(lead(2.05) - .22), X(lead(4.75) - .16), "on", "Flap_Ac", 18), move("Flap", 1.62, 3.05, X(trail(1.62) + .78), X(trail(3.05) + .62), clip={"Flap_Ac": 30, "Kumanda_Yunuslama": 26}), move("Aileron", 3.10, 4.78, X(trail(3.10) + .61), X(trail(4.78) + .40), clip={"Kumanda_Yatis": 40, "Kumanda_Yunuslama": 26})], points=20, step=.45)
    # Alığın üstündeki küçük ön yüzey, hafif yukarı bakar
    dz = lambda y: Z(2.012 + .20 * (y - 1.42))
    fore = Surface([(y, (X(a), y, dz(y)), (X(b), y, dz(y)), w) for y, a, b, w in ((1.44, -4.92, -6.40, .040), (1.9, -5.72, -6.74, .040), (2.42, -6.62, -7.12, .038), (2.54, -6.86, -7.20, .022))], ada=1, up=V(0, -.20, 1).normalized())
    fore.whole("Canard", (X(-5.95), 1.44, dz(1.44)), (0, 1, .20), {"Kumanda_Yunuslama": 36}, points=16, step=.3)
    lathe([(0, .06), (.045, .055), (.055, 0), (.055, -.04)], (X(-5.95), 1.425, dz(1.43)), "M_Celik", axis=(0, 1, 0), sides=24, mirror=True, bone="Canard_L")
    # Dışa yatık iki dik kuyruk ve altlarındaki sivri kiriş
    fy = lambda z: lerp(1.40, 2.20, (z - 1.92) / 1.58)
    cant = V(0, 1.58, -.80).normalized()
    fin = Surface([(Z(z), (X(lerp(-12.10, -13.34, (z - 1.92) / 1.58) - e), fy(z), Z(z)), (X(lerp(-13.72, -14.16, (z - 1.92) / 1.58)), fy(z), Z(z)), w) for z, w, e in ((1.92, .056, 0), (2.4, .054, 0), (3.0, .050, 0), (3.42, .044, 0), (3.50, .020, .03))], up=cant, ada=3)
    hinge = lambda z: lerp(-13.42, -13.80, (z - 1.92) / 1.58)
    fin.build([move("Rudder", Z(2.02), Z(3.40), X(hinge(2.02)), X(hinge(3.40)), clip="Kumanda_Sapma", deg=46)], points=18, step=.3)
    boom = [(-11.3, 1.62, 1.90, .04, 1.90, 1.34), (-11.9, 1.44, 1.99, .17, 1.92, 1.33), (-12.6, 1.42, 2.02, .235, 1.925, 1.35), (-13.2, 1.50, 2.02, .235, 1.93, 1.40), (-13.8, 1.66, 1.985, .165, 1.93, 1.46), (-14.25, 1.82, 1.95, .07, 1.925, 1.50), (-14.5, 1.915, 1.925, .008, 1.92, 1.52)]
    first = len(parts)
    Shell([(X(a), Z(b), Z(c), w, Z(m), 1.5, 1.45, 0, y) for a, b, c, w, m, y in boom], 60, .08).solid("M_Boya", mirror=True)
    for s in (1, -1):
        for z in (2.32, 2.98):  # dümen menteşeleri
            for side in (1, -1):
                p = V(X(hinge(z)), fy(z), Z(z)) + cant * (side * .042)
                lathe([(0, .12), (.014, .09), (.021, .02), (.018, -.05), (0, -.11)], (p.x, s * p.y, p.z), "M_BoyaParca", axis=(1, 0, 0), sides=14)
        for z in (3.05, 3.25, 3.44):
            x = lerp(-13.72, -14.16, (z - 1.92) / 1.58)
            whip((X(x) + .01, s * fy(z), Z(z)), .16, (-1, 0, .02), .0032, "M_BeyazBoya")
        lathe([(0, .12), (.030, .085), (.040, .02), (.034, -.09), (0, -.20)], (X(-13.36), s * fy(3.40), Z(3.43)), "M_BoyaParca", axis=(1, 0, 0), sides=20)
        for y, x in ((2.35, trail(2.35)), (3.05, trail(3.05)), (3.9, trail(3.9)), (4.75, trail(4.75))):  # oynar yüzeylerin alttaki eyleyicileri
            m = wing.point(y, X(x + .50), -1)
            lathe([(0, .30), (.026, .24), (.040, .08), (.034, -.12), (0, -.26)], V(m.x, s * m.y, m.z - .006), "M_BoyaParca", axis=(1, 0, 0), sides=18)
    # Egzoz
    at = (X(-13.36), 0, Z(1.855))
    nozzle(at, .425, .300, .56)
    kabuk.hoop([(.462, .10), (.470, .0), (.458, -.05), (.432, -.05), (.432, .10)], at, "M_NozulDikis", axis=(1, 0, 0), sides=56)
    # İniş takımı
    Leg("Nose", (X(-4.22), 0, Z(1.66)), (X(-4.25), 0, Z(.225)), .225, .15, tyres=(0,), fold=((SIDE, -95),), thick=.056, share=.56, brace=((X(-3.50), 0, Z(1.74)), (X(-4.24), 0, Z(.98))), way=-1, travel=.09, mirror=False, steer=60, style="catal")
    hip, foot = V(X(-8.62), .93, Z(1.60)), V(X(-8.70), 1.22, Z(.305))
    Leg("Main", tuple(hip), tuple(foot), .305, .19, tyres=(.155,), fold=fold_to(hip, foot, (1, -.10, .035)), thick=.074, share=.60, brace=((X(-7.90), .95, Z(1.72)), (X(-8.66), 1.07, Z(1.0))), way=-1, travel=.11, style="kol")
    lamps((X(-4.25), 0, Z(.86)), .10, .046)
    # Burun sondası, çenedeki pencereli arayıcı, sırt kubbeleri
    lathe([(0, .62), (.012, .60), (.014, .30), (.026, .28), (.030, .12), (.046, -.02), (.046, -.06)], (X(-.02), 0, Z(2.05)), "M_BeyazBoya", axis=(1, 0, 0), sides=24)
    for a in range(4):
        d = V(0, math.cos(math.pi / 4 + a * math.pi / 2), math.sin(math.pi / 4 + a * math.pi / 2))
        rod(V(X(.40), 0, Z(2.05)), V(X(.36), 0, Z(2.05)) + d * .075, .006, "M_BeyazBoya", sides=8)
        lathe([(0, .025), (.010, .015), (.010, -.02), (0, -.03)], V(X(.36), 0, Z(2.05)) + d * .078, "M_Celik", axis=(1, 0, 0), sides=10)
    chin = [(-1.92, .05, 1.36), (-2.12, .20, 1.26), (-2.52, .22, 1.19), (-2.80, .12, 1.235)]
    face = [(-2.10, .06, 1.17), (-2.42, .11, 1.105), (-2.66, .07, 1.13)]
    both_sides = lambda table: [(X(a), s * b, Z(c)) for a, b, c in table for s in (1, -1)]
    hull(both_sides(chin) + both_sides(face) + both_sides([(-1.98, .10, 1.46), (-2.75, .16, 1.40)]), "M_BoyaParca", bevel=.006)
    tree_ = skin_of(parts[-1][0])
    for q in ([(-2.01, .010), (-2.01, .045), (-2.09, .050), (-2.09, .010)], [(-2.13, .010), (-2.13, .055), (-2.40, .092), (-2.40, .010)]):
        for s in (1, -1):
            patch(tree_, "alt", [(X(a), s * b) for a, b in q], "M_AraciCam", 1, .004)
    for x, r, high in ((-2.35, .11, .055), (-3.65, .075, .03), (-4.6, .095, .045), (-8.6, .07, .03), (-9.9, .085, .04)):
        cap(skin, X(x), r, high)
    for k in range(9):  # sırttaki tırtıklı ağız
        y = -.36 + .09 * k
        patch(skin, "ust", [(X(-6.42), y - .043), (X(-6.42), y + .043), (X(-6.28), y)], "M_MotorIc", 1, .004)
    patch(skin, "ust", rounded([(X(-6.44), -.40), (X(-6.44), .40), (X(-6.62), .34), (X(-6.62), -.34)], .03), "M_IzgaraKoyu" if "M_IzgaraKoyu" in bpy.data.materials else "M_MotorIc", 1, .004)
    for s in (1, -1):
        patch(skin, "yan", rounded([(X(a), Z(b)) for a, b in ((-9.35, 1.52), (-9.75, 1.52), (-9.75, 1.68), (-9.35, 1.68))], .02), "M_BoyaKoyu", s, .004)
        patch(skin, "yan", rect(X(-11.35), X(-10.95), Z(1.62), Z(1.655), .008), "M_FormasyonIsik", s, .004)
    for x in (-5.6, -10.9):
        blade(X, Z, [(x, 1.27), (x - .06, 1.11), (x - .19, 1.11), (x - .25, 1.27)], t=.010, look="M_BoyaParca")
    # Kanat altı askıları
    for bone, y, long, r in (("StoreIn", 2.45, 2.9, .080), ("StoreOut", 3.55, 1.45, .080)):
        z = float(wing.point(y, X(-10.2), -1).z)
        for s, tail_ in ((1, "_L"), (-1, "_R")):
            bones[bone + tail_] = ("Root", (X(-10.1), s * y, z - .14))
        pylon(y, X(-9.75 if y < 3 else -10.05), X(-10.95 if y < 3 else -10.95), z + .03, z - .15, w=.045, lean=.35)
        if y < 3:
            missile((X(-10.15), y, z - .17 - r), long, r, bone + "_L", look="M_FuzeGri", front=(.10, .20, .15), back=(.08, .22, .19))
        else:
            missile((X(-10.45), y, z - .17 - r), long, r, bone + "_L", seeker=True, front=(-.12, .10, .10), back=(.05, .17, .15))
    lights((X(-10.75), 4.985, zw(5.0)), (X(-14.10), fy(3.36), Z(3.30)), (X(-5.35), 0, Z(2.66)), (X(-9.6), 0, Z(1.252)), .022)

    def side(c, s):
        rng = np.random.default_rng(21)
        rings(c, X(-2.62), Z(1.68), [(.135, CHALK), (.112, SLATE)])
        c.text("C", X(-2.62), Z(1.68), .15, CHALK, .95)
        c.text("KIZILELMA", X(-3.62), Z(1.60), .150, CHALK, .95, 1.35)
        c.text("BAYRAKTAR", X(-3.62), Z(1.76), .062, CHALK, .9, 1.9)
        c.text("ÖZDEMİR BAYRAKTAR", X(-1.55), Z(1.83), .050, CHALK, .85, 1.2)
        c.groove([(X(-.62), Z(1.80)), (X(-.70), Z(2.05)), (X(-.70), Z(2.32))], .0046, 1.4)
        for a, b in ((-1.75, -4.0), (-5.5, -11.6)):
            c.groove([(X(a), Z(1.93 if a > -2 else 1.60)), (X(b), Z(1.90 if a > -2 else 1.62))], .0038, 1.1)
        for x in (-5.42, -6.75, -8.95, -10.3, -11.75):
            c.groove([(X(x), Z(1.27)), (X(x), Z(1.93))], .0042, 1.3)
            c.rivets([(X(x) - .022, Z(1.29)), (X(x) - .022, Z(1.92))], .05)
        for a, b, w, h in ((-3.05, 1.45, .34, .14), (-6.1, 1.66, .42, .22), (-10.6, 1.45, .40, .18), (-11.35, 1.78, .26, .13)):
            hatch(c, X(a), Z(b), w, h)
        c.text("BASMAYIN", X(-10.0), Z(1.83), .032, CHALK, .85)
        c.text("ACİL DURUM", X(-9.55), Z(1.46), .032, (.45, .04, .03), .9)
        panel_grid(c, (X(-10.2), X(-5.6), Z(1.30), Z(1.88)), rng, (1.0, .30), (.36, .18), .45)

    def over(c):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        for k in (1, -1):
            c.groove(P([(-5.35, .55), (-8.0, .62), (-12.0, .58)], k), .0042, 1.3)
            c.rivets(P([(-5.35, .52), (-8.0, .59), (-12.0, .55)], k), .05)
            c.groove(P([(-4.4, 1.0), (-7.2, 1.18)], k), .0040, 1.2)
            for a, b, w, h in ((-3.2, .42, .40, .26), (-7.2, .92, .46, .24), (-9.2, .95, .50, .26), (-10.7, .92, .42, .24)):
                hatch(c, X(a), k * b, w, h)
            for q in range(5):  # rafın kenarındaki beyaz kesikli çizgi
                a = -4.55 - .22 * q
                c.fill(P([(a, 1.12), (a - .15, 1.14), (a - .17, 1.19), (a - .02, 1.17)], k), CHALK, .92)
        for x in (-1.7, -5.4, -8.2, -11.0, -12.5):
            c.groove(P([(x, -1.4 if x < -5 else -.6), (x, 1.4 if x < -5 else .6)]), .0042, 1.3)
        c.groove(P([(-7.3, -.30), (-7.3, .30), (-8.15, .30), (-8.15, -.30), (-7.3, -.30)]), .0045, 1.4)

    def under(c):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        for k in (1, -1):  # iki silah yuvası
            c.groove(P([(-5.55, .06), (-5.55, .66), (-9.0, .66), (-9.0, .06), (-5.55, .06)], k), .0060, 1.8)
            c.rivets(P([(-5.60, .10), (-5.60, .62), (-8.95, .62), (-8.95, .10)], k), .055)
            c.text("SİLAH YUVASI", X(-7.2), k * .36, .06, CHALK, .5)
        c.groove(P([(-9.6, -.55), (-9.6, .55), (-12.0, .48), (-12.0, -.48), (-9.6, -.55)]), .0052, 1.5)

    def on_wing(c, k_, low):
        rings(c, k_ * 4.05, X(-10.55), [(.20, CHALK), (.170, SLATE)])
        c.text("C", k_ * 4.05, X(-10.55), .22, CHALK, .92)
        for y in (2.25, 3.05, 3.85, 4.6):
            c.rivets([(k_ * y, X(lead(y) - .32)), (k_ * y, X(trail(y) + .82))], .055, .0036, .3)
        for a in (.22, .44, .62):
            c.groove([(k_ * 1.6, X(lerp(lead(1.6), trail(1.6), a))), (k_ * 4.8, X(lerp(lead(4.8), trail(4.8), a)))], .0038, 1.0)
        for y in (1.95, 2.35, 2.72, 3.5, 3.92, 4.35):  # arka kenar parçalarının ekleri
            c.groove([(k_ * y, X(trail(y) + .60)), (k_ * y, X(trail(y) + .02))], .0036, 1.1)
            c.text("BASMAYIN", k_ * (y + .16), X(trail(y) + .14), .032, CHALK, .8)

    def on_fin(c):
        turkish_flag(c, X(-13.56), Z(3.17), .185)
        c.text("TC-ÖZB", X(-13.58), Z(2.98), .080, CHALK, .95)
        c.text("KIZILELMA", X(-13.05), Z(2.42), .100, CHALK, .95, 1.3)
        c.text("BAYRAKTAR", X(-13.05), Z(2.53), .042, CHALK, .9, 1.9)
        c.text("ÖZDEMİR BAYRAKTAR", X(-12.98), Z(2.26), .042, CHALK, .85, 1.2)
    lower = lambda P: smooth(.03, -.03, P[..., 2] - Z(2.0)) * (P[..., 0] > X(-7.3)) * (np.abs(P[..., 1]) < 1.6)
    spec = {"color": SLATE, "faded": faded(SLATE, 1.08), "waves": .4, "age": .30, "rough": .50, "camo": [((.092, .108, .116), (.105, .120, .128), lower)],
            "plumes": [((X(-12.5), 0, Z(2.2)), (X(-13.4), 0, Z(2.2)), .5, .8, .35)], "wear": [((X(-9.0), s * 1.6, Z(1.96)), .6, .25) for s in (1, -1)]}
    return ready(X, Z, (wing, fore, fin), spec, 8192, frames=(-1.7, -2.9), side_z=(1.4, 2.6), extra=side, over=over, under=under, on_wing=on_wing, on_fin=on_fin, width=1.0, belly=(-5.4, -12.4))


# --- TUSAŞ ANKA-III ---
def anka3(store):
    blank(NIGHT, (.17, .19, .21))
    relook("M_HavaKanali", (.085, .095, .11), .5)
    X, Z, line, pts, _ = frame(4.75, 0)
    le = [(0, 0), (6.40, -6.60), (6.55, -6.86)]
    te = [(0, -8.20), (.40, -8.18), (.50, -7.95), (.80, -7.66), (1.50, -7.26), (2.60, -6.78), (6.40, -7.90), (6.55, -7.86)]
    edge = 2.60
    inner = [(y, x) for y, x in te if y < edge] + [(edge, -6.78)]
    cut = lambda t: [p for p in t if p[0] < edge] + [(edge, float(np.interp(edge, *zip(*t))))]
    plane = lines((0, 1.665), (-2.7, 1.65), (-8.3, 1.65))
    stations = [-.0, -.06, -.15, -.3, -.5, -.75, *np.arange(-1.0, -2.6, -.2), -2.68, -2.75, -2.85, *np.arange(-3.0, -6.7, -.22), -6.70, -6.76, *np.arange(-6.86, -8.18, -.10), -8.19]
    ratio = [(0, .030), (.9, .042), (edge, .088)]
    kite = Kite(cut(le), inner, ratio, plane, lines((0, 1.70), (-.35, 1.755), (-.9, 1.845), (-1.5, 1.915), (-2.0, 1.95), (-2.7, 2.30), (-3.4, 2.455), (-4.4, 2.475), (-5.3, 2.445), (-6.2, 2.375), (-7.0, 2.26), (-7.7, 2.13), (-8.2, 2.055)),
                lines((0, 1.63), (-.5, 1.53), (-1.2, 1.375), (-2.0, 1.305), (-3.2, 1.285), (-5.2, 1.285), (-6.6, 1.305), (-7.6, 1.32), (-8.2, 1.33)), lines((0, .5), (-2, 1.40), (-3.6, 1.90), (-5.6, 1.85), (-6.6, 1.35), (-7.3, .85), (-8.2, .50)), lines((0, .6), (-1.5, 1.5), (-3, 2.35), (-6, 2.35), (-7.3, 1.1), (-8.2, .5)),
                lines((0, .1), (-2, .0), (-6, .05), (-7.4, .5), (-8.0, 1), (-8.2, 1)), X, Z, stations)
    body = kite.body
    o = coloured(body.mesh(), "M_Boya")
    parts.append((o, "Root"))
    tag(o, 0)
    ground = -.6
    well([o], X(-1.42), X(-2.86), -.185, .185, Z(1.74), ground, .04)
    doors(body, "NoseDoor", X(-1.42), X(-2.86), 0, .185, "dis", Z(1.315), 88, ground, Z(1.52), "acik", thick=.020)
    well([o], X(-4.22), X(-6.02), .86, 1.50, Z(1.735), ground, .05)
    doors(body, "MainDoor", X(-4.22), X(-6.02), .86, 1.50, "ic", Z(1.40), 86, ground, Z(1.60), "acik", thick=.020)
    # Hava alığı kamburun önünde
    cover = hood([(-1.55, 1.70, 2.12, .60, 1.86, 3.0, 2.0), (-1.9, 1.70, 2.30, .72, 1.88, 2.8, 2.0), (-2.4, 1.70, 2.42, .80, 1.90, 2.6, 2.0), (-3.0, 1.70, 2.475, .82, 1.92, 2.4, 2.0), (-3.7, 1.70, 2.485, .78, 1.94, 2.2, 2.0), (-4.5, 1.75, 2.465, .62, 1.98, 2.0, 2.0), (-5.1, 1.85, 2.425, .35, 2.05, 2.0, 2.0)], ((-1.62, 1.85), (-2.16, 2.42)),
         [(-1.3, 1.93, 2.10, .52, 2.0, 3.4, 3.4), (-1.9, 1.955, 2.255, .635, 2.08, 3.4, 3.4), (-2.3, 1.95, 2.36, .67, 2.12, 3.2, 3.2), (-3.0, 1.80, 2.38, .50, 2.08, 2.6, 2.6), (-3.7, 1.60, 2.18, .34, 1.88, 2.1, 2.1), (-4.3, 1.52, 2.08, .285, 1.80, 2.0, 2.0)], X, Z, o)
    fan((X(-4.24), 0, Z(1.80)), .275, "Fan")
    skin = skin_of(o)
    # Dış kanat ve arka kenar yüzeyleri
    thick = [(edge, .088), (6.2, .078), (6.45, .055), (6.55, .025)]
    wing = Surface([(q, (X(float(np.interp(q, *zip(*le)))), q, Z(1.65)), (X(float(np.interp(q, *zip(*te)))), q, Z(1.65)), float(np.interp(q, *zip(*thick)))) for q in (edge - .004, 3.3, 4.2, 5.2, 6.2, 6.40, 6.48, 6.55)])
    trail = lambda y: float(np.interp(y, *zip(*te)))
    lead = lambda y: float(np.interp(y, *zip(*le)))
    wing.build([move("Flap", 2.72, 4.45, X(trail(2.72) + .52), X(trail(4.45) + .44), clip={"Kumanda_Yunuslama": 36, "Flap_Ac": 16}), move("Aileron", 4.50, 6.28, X(trail(4.5) + .44), X(trail(6.28) + .34), clip={"Kumanda_Yatis": 42, "Kumanda_Yunuslama": 24})], points=20, step=.5)
    # Egzoz borusu
    at = (X(-8.20), 0, Z(1.69))
    kabuk.hoop([(.345, .14), (.350, 0), (.325, -.30), (.292, -.62), (.283, -.625), (.283, -.60), (.300, -.28), (.305, .55), (.32, .55)], at, "M_EgzozMetal", axis=(1, 0, 0), sides=52)
    kabuk.hoop([(.352, .02), (.358, -.01), (.352, -.05), (.33, -.05)], at, "M_NozulDikis", axis=(1, 0, 0), sides=52)
    lathe([(.305, .50), (0, .50)], at, "M_MotorIc", axis=(1, 0, 0), sides=40)
    bones["Turbine"] = ("Root", (at[0] + .34, 0, at[2]))
    lathe([(0, -.42), (.05, -.34), (.10, -.10), (.12, .12), (0, .12)], (at[0] + .34, 0, at[2]), "M_EgzozMetal", axis=(1, 0, 0), sides=30, bone="Turbine")
    for k in range(28):
        turn = Matrix.Translation((at[0] + .40, 0, at[2])) @ Matrix.Rotation(2 * math.pi * k / 28, 4, "X") @ Matrix.Translation((0, .205, 0)) @ Matrix.Rotation(.7, 4, "Y")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Diagonal((.06, .19, .005, 1)))
        add(bm, "M_EgzozMetal", bone="Turbine", move=turn)
    # İniş takımı
    Leg("Nose", (X(-1.66), 0, Z(1.56)), (X(-1.60), 0, Z(.205)), .205, .13, tyres=(0,), fold=((SIDE, 96),), thick=.050, share=.55, brace=((X(-2.28), 0, Z(1.62)), (X(-1.63), 0, Z(.92))), way=1, travel=.09, mirror=False, steer=60, style="catal")
    hip, foot = V(X(-5.84), 1.22, Z(1.575)), V(X(-5.90), 1.42, Z(.285))
    Leg("Main", tuple(hip), tuple(foot), .285, .17, tyres=(.0,), fold=fold_to(hip, foot, (1, -.05, .03)), twist=84, thick=.064, share=.60, brace=((X(-5.15), 1.22, Z(1.66)), (X(-5.87), 1.33, Z(.95))), way=-1, travel=.10, style="yarim")
    lamps((X(-1.61), 0, Z(.80)), .09, .042)
    # Sonda, antenler, kubbeler, çenedeki kamera
    lathe([(0, .70), (.010, .68), (.012, .30), (.020, .28), (.022, .05), (.035, -.06)], (X(-.02), 0, Z(1.665)), "M_BeyazBoya", axis=(1, 0, 0), sides=20)
    ball(-3.25, 1.10, .185, X, Z, 1.30, lens=((.02, .30, .36), (.05, -.36, .40), (-.42, .28, .13)))
    for x, y, r in ((-2.95, 0, .085), (-4.0, 0, .10), (-5.0, .28, .06), (-5.0, -.28, .06), (-6.1, 0, .075)):
        cap(skin if x < -5.2 or y else cover, X(x), r, .035, y)
    blade(X, Z, [(-5.55, 2.41), (-5.62, 2.60), (-5.80, 2.60), (-5.86, 2.39)], t=.010, look="M_BoyaParca")
    for x in (-3.9, -6.4):
        blade(X, Z, [(x, 1.30), (x - .05, 1.15), (x - .17, 1.15), (x - .22, 1.30)], t=.010, look="M_BoyaParca")
    for s in (1, -1):
        for y in (3.1, 4.05, 4.95, 5.85):
            m = wing.point(y, X(trail(y) + .42), -1)
            lathe([(0, .26), (.024, .20), (.036, .06), (.030, -.10), (0, -.22)], V(m.x, s * m.y, m.z - .006), "M_BoyaParca", axis=(1, 0, 0), sides=16)
            whip((X(trail(y)) + .01, s * y, Z(1.65)), .13, (-1, 0, .02), .003)
    for bone, y, long, r in (("StoreIn", 2.30, 2.2, .135),):
        z = float(kite.low(-5.0, y, 9)) + 0
        for s, t in ((1, "_L"), (-1, "_R")):
            bones[bone + t] = ("Root", (X(-5.0), s * y, Z(z) - .14))
        pylon(y, X(-4.45), X(-5.65), Z(z) + .04, Z(z) - .16, w=.048, lean=.30)
        bomb((X(-5.0), y, Z(z) - .18 - r), long, r, bone + "_L", look="M_FuzeGri", fins=.11)
    lights((X(-7.05), 6.54, Z(1.65)), None, (X(-4.55), 0, Z(2.47)), (X(-4.6), 0, Z(1.287)), .020)
    lathe([(0, .045), (.024, .03), (.030, 0), (0, 0)], (X(-7.35), 1.34, Z(1.66)), "M_BeyazIsik", axis=(-1, 0, 0), sides=16, mirror=True)

    def over(c):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        rng = np.random.default_rng(4)
        for k in (1, -1):
            c.groove(P([(-1.5, 1.05), (-3.0, 1.55), (-6.3, 1.55), (-7.2, 1.1)], k), .0044, 1.3)
            c.groove(P([(-2.75, 2.56), (-6.7, 2.56)], k), .0044, 1.4)
            c.rivets(P([(-2.8, 2.52), (-6.65, 2.52)], k), .05)
            for a, b, w, h in ((-3.6, 1.95, .55, .34), (-5.0, 1.95, .55, .34), (-2.2, 1.35, .42, .26), (-6.2, 2.0, .45, .28)):
                hatch(c, X(a), k * b, w, h)
        for x in (-1.25, -3.6, -5.3, -6.5, -7.5):
            c.groove(P([(x, -max(.3, kite.wide(x) - .15)), (x, max(.3, kite.wide(x) - .15))]), .0040, 1.2)
        c.text("ANKA III", X(-6.2), 0, .22, CHALK, .9)
        panel_grid(c, (X(-6.4), X(-2.9), -2.4, 2.4), rng, (1.1, .46), (.40, .24), .35)

    def side(c, s):
        c.text("ANKA III", X(-5.6), Z(1.98), .13, CHALK, .92)
        c.text("TUSAŞ", X(-4.4), Z(1.98), .10, CHALK, .92)
        turkish_flag(c, X(-6.7), Z(1.92), .13)

    def under(c):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        for k in (1, -1):
            c.groove(P([(-3.55, .05), (-3.55, .62), (-6.35, .62), (-6.35, .05), (-3.55, .05)], k), .0058, 1.8)
            c.rivets(P([(-3.6, .09), (-3.6, .58), (-6.3, .58), (-6.3, .09)], k), .055)
            c.groove(P([(-1.6, 1.0), (-3.2, 2.2), (-6.4, 2.2)], k), .0042, 1.2)
            hatch(c, X(-2.6), k * .85, .5, .3)
            hatch(c, X(-6.75), k * .95, .4, .26)

    def on_wing(c, k_, low):
        roundel_(c, k_ * 5.25, X(-6.65), .22)
        for y in (3.3, 4.0, 4.7, 5.4, 6.1):
            c.rivets([(k_ * y, X(lead(y) - .14)), (k_ * y, X(trail(y) + .56))], .055, .0036, .3)
        for a in (.16, .40, .60):
            c.groove([(k_ * edge, X(lerp(lead(edge), trail(edge), a))), (k_ * 6.3, X(lerp(lead(6.3), trail(6.3), a)))], .0038, 1.0)
        c.fill([(k_ * 2.75, X(trail(2.75) + .62)), (k_ * 6.25, X(trail(6.25) + .43)), (k_ * 6.25, X(trail(6.25) + .39)), (k_ * 2.75, X(trail(2.75) + .57))], CHALK, .8)
        c.text("BASMAYIN", k_ * 3.6, X(trail(3.6) + .20), .045, CHALK, .8)
    spec = {"color": NIGHT, "faded": faded(NIGHT, 1.10), "waves": .4, "age": .30, "rough": .48, "camo": [], "plumes": [((X(-7.6), 0, Z(2.0)), (X(-8.2), 0, Z(1.95)), .35, .5, .4)], "wear": []}
    return ready(X, Z, (wing, None, None), spec, 8192, extra=side, over=over, under=under, on_wing=on_wing, width=1.0, belly=(-2.9, -7.2), side_z=(1.3, 2.4))


# --- X-47B ---
def x47(store):
    blank(SHIP, (.38, .40, .41))
    relook("M_HavaKanali", (.15, .16, .17), .5)
    X, Z, line, pts, _ = frame(6.1, 0)
    le = [(0, 0), (4.58, -6.48), (8.55, -8.73), (9.46, -10.05)]
    te = [(0, -11.63), (4.53, -9.04), (7.97, -11.0), (9.46, -10.10)]
    edge = 4.52
    cut = lambda t: [p for p in t if p[0] < edge] + [(edge, float(np.interp(edge, *zip(*t))))]
    plane = lines((0, 2.13), (-6.4, 2.02), (-9.05, 2.02), (-11.63, 1.90))
    stations = [-.0, -.05, -.12, -.25, -.45, -.7, *np.arange(-1.0, -6.3, -.24), -6.30, -6.38, -6.44, -6.52, -6.62, *np.arange(-6.8, -9.0, -.22), -9.0, -9.05, *np.arange(-9.2, -11.5, -.16), -11.52, -11.60, -11.625]
    kite = Kite(cut(le), cut(te), [(0, .028), (1.5, .040), (3.0, .070), (edge, .115)], plane,
                lines((0, 2.16), (-.5, 2.29), (-1.5, 2.44), (-2.9, 2.56), (-3.6, 2.62), (-4.4, 3.05), (-5.0, 3.16), (-6.0, 3.15), (-7.5, 3.03), (-9.0, 2.79), (-10.4, 2.46), (-11.2, 2.10), (-11.63, 1.91)),
                lines((0, 2.09), (-.6, 2.02), (-1.35, 1.93), (-2.6, 1.70), (-3.9, 1.47), (-5.2, 1.29), (-6.5, 1.24), (-8.0, 1.31), (-9.5, 1.52), (-10.9, 1.82), (-11.63, 1.89)),
                lines((0, .8), (-2.5, 1.7), (-5, 2.15), (-9, 2.15), (-11.6, 1.5)), lines((0, 1.2), (-3, 2.6), (-5, 4.0), (-9, 4.0), (-11.6, 2.2)), lines((0, .15), (-11.6, .05)), X, Z, stations, .13, 13, 9)
    body = kite.body
    o = coloured(body.mesh(), "M_Boya")
    parts.append((o, "Root"))
    tag(o, 0)
    ground = -.6
    well([o], X(-2.32), X(-4.02), -.30, .30, Z(2.12), ground, .05)
    doors(body, "NoseDoor", X(-2.32), X(-4.02), 0, .30, "dis", Z(1.62), 90, ground, Z(1.90), "acik", thick=.024)
    well([o], X(-5.02), X(-7.05), 1.98, 2.80, Z(2.20), ground, .06)
    doors(body, "MainDoor", X(-5.02), X(-7.05), 1.98, 2.80, "ic", Z(1.52), 88, ground, Z(1.86), "acik", thick=.024)
    # Arka kenarın iç parçaları gövdeden ayrılır
    hinge = lambda y: float(np.interp(y, [1.49, 4.58], [-10.05, -8.26]))
    y0, y1 = 1.50, 4.44
    slot_ = merged(both("ust", [(X(hinge(y0)), y0), (X(hinge(y0)) - 2.5, y0), (X(hinge(y1)) - 2.5, y1), (X(hinge(y1)), y1)], 0, 6))
    slot_.data.materials.clear()
    slot_.data.materials.append(bpy.data.materials["M_Boya"])
    bite(o, slot_)
    aft = kite.surface((1.45, 2.2, 3.0, 3.8, 4.5), X, Z)
    aft.build([move("Elevator", y0 + .006, y1 - .006, X(hinge(y0)) - .012, X(hinge(y1)) - .012, clip={"Kumanda_Yunuslama": 40, "Kumanda_Yatis": 24})], fixed=False, points=18, step=.4)
    # Egzoz oluğu ve alık
    bite(o, coloured(prism("yan", [(X(a), Z(b)) for a, b in ((-9.2, 2.12), (-9.2, 2.36), (-10.02, 2.38), (-10.06, 3.2), (-11.34, 3.2), (-11.34, 2.0), (-10.3, 2.05))], -.66, .66), "M_EgzozMetal"))
    hood([(-2.5, 2.10, 2.78, 1.04, 2.40, 2.2, 7), (-3.0, 2.08, 2.95, 1.18, 2.42, 2.1, 7), (-3.6, 2.06, 3.09, 1.28, 2.44, 2.0, 6), (-4.3, 2.06, 3.165, 1.30, 2.46, 2.0, 5), (-5.2, 2.10, 3.175, 1.24, 2.52, 1.9, 3), (-6.2, 2.20, 3.145, 1.0, 2.62, 1.9, 2.0), (-7.0, 2.40, 3.06, .6, 2.70, 1.9, 2.0)], ((-2.60, 2.12), (-3.86, 3.12)),
         [(-2.0, 2.50, 2.74, .94, 2.52, 2.1, 6), (-3.0, 2.545, 2.90, 1.08, 2.56, 2.1, 6), (-3.6, 2.56, 3.02, 1.14, 2.60, 2.1, 5), (-4.3, 2.40, 3.02, .90, 2.62, 2.2, 3), (-5.0, 2.10, 2.86, .60, 2.46, 2.1, 2.3), (-5.8, 1.86, 2.68, .42, 2.27, 2, 2), (-6.3, 1.85, 2.67, .41, 2.26, 2, 2)], X, Z, o)
    fan((X(-6.22), 0, Z(2.26)), .400, "Fan")
    skin = skin_of(o)
    # Dış kanatlar: uçları sivri, katlanır
    thick = [(edge, .115), (8.4, .090), (9.0, .080), (9.46, .30)]
    at = lambda t, q: float(np.interp(q, *zip(*t)))
    wing = Surface([(q, (X(at(le, q)), q, Z(2.02)), (X(at(te, q)), q, Z(2.02)), at(thick, q)) for q in (edge - .004, 5.4, 6.4, 7.4, 7.97, 8.55, 9.0, 9.3, 9.46)])
    wing.build([move("Aileron", 4.66, 7.90, X(-8.31), X(-10.23), clip={"Kumanda_Yatis": 40, "Kumanda_Yunuslama": 24, "Flap_Ac": 14})], points=20, step=.5)
    # İniş takımı: burunda çift, yanlarda tek teker
    Leg("Nose", (X(-2.58), 0, Z(1.94)), (X(-2.64), 0, Z(.275)), .275, .15, tyres=(-.205, .205), fold=((SIDE, 96),), thick=.075, share=.58, brace=((X(-3.40), 0, Z(1.98)), (X(-2.62), 0, Z(1.06))), way=1, travel=.12, mirror=False, steer=70, style="kol")
    hip, foot = V(X(-6.80), 2.42, Z(1.92)), V(X(-6.84), 2.54, Z(.366))
    Leg("Main", tuple(hip), tuple(foot), .366, .23, tyres=(.0,), fold=fold_to(hip, foot, (1, -.03, .03)), twist=84, thick=.090, share=.60, brace=((X(-6.0), 2.38, Z(1.98)), (X(-6.82), 2.48, Z(1.14))), way=-1, travel=.13, style="yarim")
    lamps((X(-2.62), 0, Z(1.02)), .12, .052)
    for s in (1, -1):  # fırlatma kolu, yakalama kancası, sensörler
        rod((X(-2.50), s * .05, Z(.62)), (X(-2.20), s * .05, Z(.34)), .018, "M_Celik", sides=10, bone="NoseStrut")
        pipe([(X(-.95), s * .60, Z(2.09)), (X(-.80), s * .66, Z(2.09)), (X(-.58), s * .66, Z(2.09))], .013, "M_Celik", sides=10)
    rod((X(-8.6), 0, Z(1.36)), (X(-10.35), 0, Z(1.58)), .034, "M_BoyaKoyu", sides=14)
    hull([(X(-10.30), y, Z(z)) for y in (-.06, .06) for z in (1.52, 1.62)] + [(X(-10.52), y, Z(z)) for y in (-.07, .07) for z in (1.50, 1.58)], "M_Celik", sym=False, bevel=.008)
    for x, y, r in ((-1.75, 0, .10), (-7.9, .45, .075), (-7.9, -.45, .075), (-8.8, 0, .10), (-7.2, 1.7, .08), (-7.2, -1.7, .08)):
        cap(skin, X(x), r, .030, y)
    for x in (-4.35, -8.0):
        blade(X, Z, [(x, float(kite.low(x, 0, 9)) + .02), (x - .06, float(kite.low(x, 0, 9)) - .16), (x - .20, float(kite.low(x, 0, 9)) - .16), (x - .28, float(kite.low(x - .28, 0, 9)) + .02)], t=.011, look="M_BoyaParca")
    lights((X(-9.42), 9.02, Z(2.02)), None, (X(-5.6), 0, Z(3.165)), (X(-7.2), 0, Z(1.265)), .022)
    lathe([(0, .045), (.024, .03), (.030, 0), (0, 0)], (X(-11.60), 0, Z(1.90)), "M_BeyazIsik", axis=(-1, 0, 0), sides=16)
    ink, pale = (.075, .085, .095), (.46, .485, .505)

    def over(c):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        rng = np.random.default_rng(47)
        for k in (1, -1):
            for t in ([(-7.62, 4.04), (-8.30, 4.04), (-9.76, 1.44), (-9.06, 1.44), (-7.62, 4.04)], [(-1.4, .80), (-5.6, 3.55), (-6.6, 4.42)], [(-6.45, 4.44), (-8.95, 4.44)], [(-3.0, 1.6), (-6.4, 1.75), (-9.4, 1.35)]):
                c.groove(P(t, k), .0052, 1.5)
                c.rivets(P(t, k), .06)
            for a, b, w, h in ((-4.9, 2.35, .70, .42), (-6.3, 2.5, .70, .42), (-7.2, 3.35, .60, .40), (-3.4, 1.55, .55, .30), (-8.0, 1.75, .60, .36)):
                hatch(c, X(a), k * b, w, h)
            c.text("NO STEP", X(-7.95), k * 3.0, .06, ink, .7)
        for x in (-1.45, -2.45, -5.0, -6.75, -8.4, -9.7):
            w = kite.wide(x) - .2
            c.groove(P([(x, -w), (x, w)]), .0044, 1.2)
        star_bar(c, X(-5.6), 3.15, .24, ink)
        c.text("NAVY", X(-7.5), -2.75, .42, ink, .85)
        c.text("502", X(-1.95), 0, .30, ink, .85)
        panel_grid(c, (X(-8.8), X(-3.4), -3.2, 3.2), rng, (1.3, .60), (.46, .30), .30)

    def side(c, s):
        c.text("502", X(-1.75), Z(2.02), .20, ink, .85)
        c.text("NAVY", X(-7.6), Z(1.78), .24, ink, .85)
        c.text("X-47B", X(-4.6), Z(1.80), .15, ink, .85)
        for x in (-2.1, -4.3, -8.6):
            c.groove([(X(x), Z(1.3)), (X(x), Z(2.6))], .0044, 1.2)

    def under(c):
        P = lambda t, k=1: [(X(a), k * b) for a, b in t]
        for k in (1, -1):  # silah yuvaları
            c.groove(P([(-4.10, .10), (-4.10, 1.50), (-5.0, 1.50), (-8.1, 1.50), (-8.1, .10), (-4.10, .10)], k), .0064, 1.8)
            c.rivets(P([(-4.16, .15), (-4.16, 1.45), (-8.04, 1.45), (-8.04, .15)], k), .06)
            c.groove(P([(-1.4, .75), (-5.4, 3.45), (-8.8, 4.1)], k), .0046, 1.3)
            hatch(c, X(-8.7), k * 1.5, .6, .4)
            hatch(c, X(-3.4), k * .95, .5, .3)

    def on_wing(c, k_, low):
        if (k_ > 0) != low:
            star_bar(c, k_ * 6.6, X(-8.75), .26, ink)
        else:
            c.text("NAVY", k_ * 6.5, X(-8.75), .40, ink, .85)
        for y in (5.2, 5.9, 6.7, 7.4, 8.1):
            c.rivets([(k_ * y, X(at(le, y) - .16)), (k_ * y, X(max(at(te, y), -10.0) + .86))], .06, .0038, .3)
        for a in (.16, .40, .60):
            c.groove([(k_ * edge, X(lerp(at(le, edge), at(te, edge), a))), (k_ * 7.95, X(lerp(at(le, 7.95), at(te, 7.95), a)))], .0040, 1.0)
        c.groove([(k_ * 4.80, X(-6.7)), (k_ * 4.80, X(-9.1))], .0070, 2.0)      # katlanma yeri
        c.fill([(k_ * edge, X(at(le, edge) + .02)), (k_ * 8.55, X(-8.71)), (k_ * 8.55, X(-8.82)), (k_ * edge, X(at(le, edge) - .10))], (.10, .11, .12), .75)
    spec = {"color": SHIP, "faded": faded(SHIP, 1.05), "waves": .4, "age": .36, "rough": .50, "camo": [(pale, faded(pale, 1.04), lambda P: smooth(.10, -.10, P[..., 2] - Z(1.98)) * (np.abs(P[..., 1]) < 11))], "plumes": [((X(-10.1), 0, Z(2.4)), (X(-11.6), 0, Z(2.0)), .7, .8, .5)], "wear": []}
    return ready(X, Z, (wing, None, None), spec, 8192, extra=side, over=over, under=under, on_wing=on_wing, width=1.6, belly=(-3.0, -9.6), side_z=(1.3, 2.9))


MODELS = {"KIZILELMA_01": kizilelma, "ANKA3_01": anka3, "X47B_01": x47}
