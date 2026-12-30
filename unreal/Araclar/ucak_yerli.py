# Yerli insansız uçaklar: Bayraktar AKINCI, TUSAŞ AKSUNGUR, Bayraktar TB3.
# Boy, açıklık ve yükseklik üretici belgelerinden ve Vikipedi'dendir (AKINCI 12,2 x 20 x 4,1 m; AKSUNGUR 12,5 x 24,2 x 3,1 m; TB3 8,35 x 14 x 2,6 m).
# Gövde, kanat ve kuyruk hatları Commons'taki yandan fotoğraflardan okundu; hata uçlarda ~20 cm olabilir, AKSUNGUR'un arkası yalnız broşür resmindendir.
# Tablolar burun ucunda x = 0, yerde z = 0 olan eksende yazılır.
from ucak_insansiz import *  # noqa: F401,F403

SKY, STONE = (.50, .525, .54), (.30, .32, .33)


def fold_to(hip, foot, goal):
    """Bacağı hedef yöne yatıran dönüş."""
    turn = (V(foot) - V(hip)).normalized().rotation_difference(V(goal).normalized())
    return ((tuple(turn.axis), math.degrees(turn.angle)),)


def nacelle(rows, X, Z, y, shape=(2.4, 2.6), mouth=None, deep=0.0):
    """İki yanda motor kaportası: nesneler ve kabuklar (sol, sağ). mouth: burundaki hava ağzının (z, yarı en, yarı boy) ölçüsü."""
    made, shells = [], []
    for s in (1, -1):
        o, body = solid(rows, X, Z, 60, .16, ada=4, shape=shape, y=s * y)
        if mouth:
            z, wide, high = mouth
            ring = [(s * y + wide * math.copysign(abs(math.cos(t)) ** .7, math.cos(t)), Z(z) + high * math.copysign(abs(math.sin(t)) ** .8, math.sin(t))) for t in (2 * math.pi * k / 36 for k in range(36))]
            bite(o, coloured(prism("on", ring, X(deep), X(rows[0][0]) + .5), "M_MotorIc"))
        made.append(o)
        shells.append(body)
    return made, shells


def pod_doors(shells, bone, a, b, y0, y1, z, deg, floor, top, thick=.022):
    """Kaportanın iç kenardan açılan iniş takımı kapağı."""
    e = .004
    for s, tail, shell in ((1, "_L", shells[0]), (-1, "_R", shells[1])):
        flat = [(a - e, s * (y0 + e)), (a - e, s * (y1 - e)), (b + e, s * (y1 - e)), (b + e, s * (y0 + e))]
        Hatch(bone + tail, shell, prism("ust", flat[::s], floor, top), ((a + b) / 2, s * (y0 + e), z), AHEAD, -s * deg, "acik", thick, (b, a), (.08, .5, .92))


def tractor(at, r, n, rows, cone, tip, twist=(56, 22), look="M_PervaneSiyah"):
    """Kanattaki iki çekici pervane."""
    for s, tail in ((1, "_L"), (-1, "_R")):
        propeller((at[0], s * at[1], at[2]), r, n, rows, cone, "Prop" + tail, twist=twist, tip=tip, look=look)


def upright(le, te, thick, zs, X, Z, y=0.0, mirror=False):
    at = lambda table, q: float(np.interp(q, *zip(*table)))
    line = sorted({q for t in (le, te, thick) for q, _ in t} | set(zs))
    return Surface([(Z(q), (X(at(le, q)), y, Z(q)), (X(at(te, q)), y, Z(q)), at(thick, q)) for q in line], "kalin", up=SIDE, ada=3, mirror=mirror)


def ready(X, Z, surfaces, spec, sheet, on_motor=None, **how):
    clips = {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip}
    out = finish(surfaces, None, clips)
    def draw(shape, folder, name):
        plan = scheme(X, Z, *surfaces, spec, **how)
        if on_motor:
            plan["draw"].update({n: on_motor for n in ("motor_sol", "motor_sag")})
        return coat_big(folder, name, **plan, wide=sheet, tall=sheet)
    out["paint"] = draw
    return out


def dome(X, Z, body, x, r, high=.05, y=0.0, look="M_BoyaParca"):
    z = float(body.top(X(x)))
    lathe([(0, high), (.55 * r, .86 * high), (.88 * r, .45 * high), (r, 0), (r, -.03)], (X(x), y, z), look, axis=(0, 0, 1), sides=30)


# --- Bayraktar AKINCI ---
def akinci(store):
    blank(SKY, (.42, .44, .45))
    X, Z, *_ = frame(4.35, 0)
    rows = [(-.32, .955, 1.365, .285), (-.60, .945, 1.49, .40), (-1.17, .95, 1.75, .525), (-1.60, .965, 1.88, .575), (-2.30, .985, 2.02, .61), (-2.75, .995, 2.09, .62), (-3.30, 1.0, 2.15, .62), (-4.0, 1.01, 2.17, .62), (-4.6, 1.01, 2.14, .615), (-5.4, 1.01, 2.06, .60), (-6.25, 1.01, 1.96, .575),
            (-6.8, 1.02, 1.905, .55), (-7.5, 1.05, 1.845, .50), (-8.2, 1.09, 1.78, .43), (-8.9, 1.16, 1.72, .34), (-9.4, 1.25, 1.69, .26), (-9.8, 1.34, 1.67, .19), (-10.2, 1.43, 1.64, .11), (-10.42, 1.50, 1.60, .04)]
    o, body = solid(nose(1.12, rows, .30, .62, .42), X, Z, 92, .22, shape=(2.15, 2.7))
    ground = -.6
    well([o], X(-1.80), X(-2.98), -.17, .17, Z(1.40), ground, .04)
    doors(body, "NoseDoor", X(-1.80), X(-2.98), 0, .17, "dis", Z(1.01), 88, ground, Z(1.22), "acik", thick=.022)
    well([o], X(-4.30), X(-6.42), .06, .50, Z(1.52), ground, .05)
    doors(body, "MainDoor", X(-4.30), X(-6.42), .06, .50, "ic", Z(1.04), 82, ground, Z(1.22), "acik", thick=.022)
    skin = skin_of(o)
    # Motor kaportaları: kanadın altından öne uzanır, çenesinde hava ağzı
    ny, nz = 2.30, 1.60
    cowl = [(-2.86, 1.35, 1.85, .25), (-2.93, 1.22, 1.97, .33), (-3.15, 1.09, 2.07, .385), (-3.6, 1.035, 2.13, .40), (-4.3, 1.05, 2.14, .39), (-4.9, 1.18, 2.12, .345), (-5.4, 1.45, 2.08, .26), (-5.8, 1.74, 2.05, .14), (-5.98, 1.88, 1.99, .04)]
    motors, pods = nacelle(cowl, X, Z, ny, mouth=(1.235, .215, .085), deep=-3.75)
    # Martı kanat: kökü gövdenin ortasında, motora doğru yükselir, ucu yukarı kıvrılır
    wing = panel([(.45, -3.25), (.62, -3.42), (.95, -3.55), (2.3, -3.62), (8.9, -4.22), (9.45, -4.38), (9.85, -4.66), (10.0, -4.90)], [(.45, -5.55), (.62, -5.42), (.95, -5.26), (2.3, -5.08), (8.9, -5.04), (9.45, -5.10), (10.0, -5.20)],
                 [(.45, 1.62), (.95, 1.70), (2.0, 1.965), (2.35, 2.02), (8.6, 2.10), (9.0, 2.135), (9.4, 2.23), (9.8, 2.40), (10.0, 2.51)], [(.45, .19), (.95, .17), (2.3, .165), (8.9, .14), (9.6, .11), (10.0, .06)], (.75, 1.3, 1.65, 3.4, 4.6, 5.8, 7.0, 8.0, 9.2, 9.6), X, Z, bow=.018)
    trail = lambda q: float(np.interp(q, [.95, 2.3, 8.9], [-5.26, -5.08, -5.04]))
    wing.build([move("Flap", 2.75, 5.70, X(trail(2.75) + .36), X(trail(5.7) + .30), clip={"Flap_Ac": 36}), move("Aileron", 5.78, 8.75, X(trail(5.78) + .30), X(trail(8.75) + .24), clip={"Kumanda_Yatis": 40})], points=22, step=.5)
    # Dik ve yatay kuyruk
    fin = upright([(1.60, -8.70), (1.80, -9.05), (2.05, -9.33), (2.30, -9.47), (3.44, -9.96), (3.90, -10.03), (3.97, -10.12)], [(1.60, -10.52), (3.97, -10.74)], [(1.60, .075), (2.3, .10), (3.9, .10), (3.97, .05)], (2.7, 3.1), X, Z)
    fin.build([move("Rudder", Z(1.86), Z(3.90), X(-10.30), X(-10.52), clip={"Kumanda_Sapma": 44})], points=20, step=.4)
    tail = panel([(.05, -9.55), (2.80, -11.28), (2.90, -11.42)], [(.05, -10.55), (2.80, -11.98), (2.90, -11.99)], [(.05, 1.52), (2.90, 1.36)], [(.05, .12), (2.8, .10), (2.9, .05)], (.5, 1.2, 2.0), X, Z, ada=1)
    tail.build([move("Elevator", .32, 2.72, X(-10.36), X(-11.76), clip={"Kumanda_Yunuslama": 44})], points=18, step=.35)
    for s in (1, -1):
        for q in (.85, 1.75, 2.6):
            m = tail.point(q, X(float(np.interp(q, (.32, 2.72), (-10.36, -11.76)))), -1)
            lathe([(0, .14), (.018, .10), (.026, .03), (.024, -.06), (0, -.14)], V(m.x, s * m.y, m.z), "M_BoyaParca", axis=(1, 0, 0), sides=14)
    for q in (2.35, 2.95, 3.55):  # dümenin menteşeleri ve statik uçlar
        at = fin.point(Z(q), X(-10.30 - .10 * (q - 1.86)))
        for s in (1, -1):
            lathe([(0, .12), (.016, .09), (.022, .02), (.02, -.05), (0, -.12)], (at.x, s * .035, at.z), "M_BoyaParca", axis=(1, 0, 0), sides=14)
        whip((X(-10.58 - .08 * (q - 1.6)), 0, Z(q)), .30, (-1, 0, .02), .004, "M_BeyazBoya")
    rod((X(-10.10), 0, Z(3.94)), (X(-9.55), 0, Z(3.94)), .009, "M_BoyaParca", sides=10)
    for a, b in (((-10.0, 3.62), (-9.86, 3.60)), ((-9.7, 3.0), (-9.60, 2.98))):
        rod((X(a[0]), 0, Z(a[1])), (X(b[0]), 0, Z(b[1])), .020, "M_BoyaParca", sides=14)
    # Kuyruğun altındaki kubbe
    solid([(-8.98, 1.02, 1.12, .04), (-9.05, .94, 1.22, .11), (-9.2, .895, 1.28, .155), (-9.38, .90, 1.32, .15), (-9.52, .96, 1.36, .10), (-9.60, 1.05, 1.34, .04)], X, Z, 34, .06)
    solid([(-8.86, 1.10, 1.24, .02), (-9.1, 1.06, 1.36, .05), (-9.5, 1.10, 1.40, .05), (-9.75, 1.22, 1.42, .02)], X, Z, 24, .08)
    # İniş takımı
    Leg("Nose", (X(-2.02), 0, Z(1.22)), (X(-1.98), 0, Z(.170)), .170, .11, tyres=(0,), fold=((SIDE, 97),), thick=.050, share=.55, brace=((X(-2.50), 0, Z(1.30)), (X(-2.02), 0, Z(.74))), way=1, travel=.09, mirror=False, steer=60, style="catal")
    hip, foot = V(X(-4.55), .42, Z(1.17)), V(X(-4.72), 1.50, Z(.215))
    Leg("Main", tuple(hip), tuple(foot), .215, .135, tyres=(.085,), fold=fold_to(hip, foot, (-1, -.13, .06)), thick=.060, share=.66, brace=((X(-5.10), .36, Z(1.28)), (X(-4.62), .92, Z(.73))), way=-1, travel=.10, style="kol")
    lamps((X(-1.98), 0, Z(.70)), .085, .042)
    # Pervaneler
    tractor((X(-2.80), ny, Z(nz)), 1.10, 5, [(.20, .13, 0), (.34, .175, 0), (.55, .195, 0), (.80, .165, .015), (.94, .12, .05), (1, .05, .10)], [(.50, 0), (.485, .035), (.42, .095), (.30, .165), (.14, .22), (0, .245), (-.05, .245)], .07)
    for s in (1, -1):
        for dy in (-.36, .36):  # egzozlar
            y = s * ny + dy
            pipe([V(X(-3.42), s * ny + .82 * dy, Z(1.50)), V(X(-3.55), y, Z(1.47)), V(X(-3.74), y + .14 * dy, Z(1.45))], .055, "M_EgzozMetal", sides=20)
        patch(skin, "yan", rounded([(X(a), Z(b)) for a, b in ((-1.02, 1.12), (-1.42, 1.10), (-1.42, 1.15), (-1.02, 1.17))], .015), "M_BoyaKoyu", s, .004)
    ball(-3.45, .735, .235, X, Z, 1.01, lens=((.02, .30, .36), (.05, -.36, .40), (-.42, .28, .13), (.42, .22, .10)))
    for x, r in ((-2.35, .10), (-2.85, .10), (-4.75, .085), (-5.45, .07), (-6.9, .06)):
        dome(X, Z, body, x, r)
    blade(X, Z, [(-7.4, 1.82), (-7.45, 1.98), (-7.62, 1.98), (-7.68, 1.82)], t=.010, look="M_BoyaParca")
    for x in (-6.95, -8.15):
        blade(X, Z, [(x, 1.08), (x - .05, .92), (x - .16, .92), (x - .20, 1.08)], t=.010, look="M_BoyaParca")
    for s in (1, -1):
        rod((X(-.60), s * .33, Z(1.28)), (X(-.40), s * .43, Z(1.28)), .010, "M_Celik", sides=10)
        rod((X(-.40), s * .43, Z(1.28)), (X(-.12), s * .43, Z(1.28)), .012, "M_Celik", sides=10)
        for q, y in enumerate((3.3, 4.3, 5.3, 6.3)):  # menteşe kaportaları
            m = wing.point(y, X(trail(y) + .22), -1)
            lathe([(0, .26), (.028, .20), (.042, .06), (.038, -.12), (0, -.28)], V(m.x, s * m.y, m.z - .01), "M_BoyaParca", axis=(1, 0, 0), sides=18)
    # Askılar ve yükler
    for bone, y, long, r in (("StoreIn", 3.55, 2.05, .135), ("StoreMid", 4.75, 1.0, .080), ("StoreOut", 5.75, 1.0, .080)):
        z = float(wing.point(y, X(-4.5), -1).z)
        for s, t in ((1, "_L"), (-1, "_R")):
            bones[bone + t] = ("Root", (X(-4.45), s * y, z - .12))
        pylon(y, X(-4.05), X(-4.85), z + .03, z - .13, w=.045, lean=.18)
        if bone == "StoreIn":
            bomb((X(-4.45), y, z - .16 - r), long, r, bone + "_L", look="M_FuzeGri", fins=.10)
        else:
            missile((X(-4.45), y, z - .16 - r), long, r, bone + "_L", seeker=True, front=(-.12, .10, .10), back=(.05, .17, .15))
    lights((X(-4.55), 9.55, Z(2.29)), (X(-10.76), 0, Z(3.86)), (X(-3.7), 0, Z(2.165)), (X(-7.3), 0, Z(1.045)), .020)

    def side(c, s):
        rng = np.random.default_rng(5)
        roundel_(c, X(-8.92), Z(1.47), .10)
        c.text("AKINCI", X(-1.72), Z(1.56), .13, NAVY, .95, 1.2)
        c.text("BAYRAKTAR", X(-1.72), Z(1.69), .055, NAVY, .9, 1.3)
        c.text("AKINCI", X(-7.05), Z(1.52), .11, NAVY, .95, 1.2)
        c.text("BAYRAKTAR", X(-7.05), Z(1.63), .045, NAVY, .9, 1.3)
        for x in (-2.78, -2.86):  # pervane düzlemi uyarısı
            c.fill([(X(x), Z(1.25)), (X(x - .035), Z(1.25)), (X(x - .035), Z(1.86)), (X(x), Z(1.86))], RUST, .92)
        c.text("DİKKAT PERVANE", X(-2.45), Z(1.66), .050, RUST, .95)
        c.groove([(X(-.98), Z(1.0)), (X(-1.12), Z(1.4)), (X(-1.20), Z(1.72))], .0044, 1.3)
        c.groove([(X(-1.2), Z(1.30)), (X(-3.2), Z(1.30))], .0036, 1.1)
        c.groove([(X(-5.7), Z(1.36)), (X(-9.0), Z(1.42))], .0036, 1.1)
        panel_grid(c, (X(-8.4), X(-5.8), Z(1.10), Z(1.70)), rng, (.9, .34), (.34, .20), .55)
        panel_grid(c, (X(-3.2), X(-1.3), Z(1.08), Z(1.42)), rng, (.8, .30), (.30, .18), .5)

    def motor(c, s):
        for x in (-3.22, -3.62, -4.25, -4.95):
            c.groove([(X(x), Z(1.06)), (X(x), Z(2.05))], .0042, 1.3)
            c.rivets([(X(x) - .02, Z(1.08)), (X(x) - .02, Z(2.03))], .045)
        c.groove([(X(-3.22), Z(1.62)), (X(-4.95), Z(1.62))], .0040, 1.2)
        for a, b, w, h in ((-3.42, 1.84, .22, .16), (-3.95, 1.36, .30, .18), (-4.6, 1.72, .28, .16)):
            hatch(c, X(a), Z(b), w, h)
        c.text("SICAK YÜZEY", X(-3.95), Z(1.52), .030, RUST, .9)
        c.text("BASMAYIN", X(-4.55), Z(1.92), .030, NAVY, .85)

    def on_wing(c, k_, low):
        roundel_(c, k_ * 7.6, X(-4.62), .24)
        for y in (1.5, 3.0, 4.1, 5.2, 6.3, 7.4, 8.4):
            le = float(np.interp(y, [.95, 2.3, 8.9], [-3.55, -3.62, -4.22]))
            c.rivets([(k_ * y, X(le - .08)), (k_ * y, X(trail(y) + .36))], .055, .0036, .3)
        for a in (.16, .42, .66):
            f = lambda y: X(lerp(float(np.interp(y, [.95, 2.3, 8.9], [-3.55, -3.62, -4.22])), trail(y), a))
            c.groove([(k_ * 1.0, f(1.0)), (k_ * 2.3, f(2.3)), (k_ * 8.9, f(8.9))], .0038, 1.0)
        c.fill([(k_ * 2.72, X(-3.60)), (k_ * 8.95, X(-4.18)), (k_ * 8.95, X(-4.27)), (k_ * 2.72, X(-3.74))], (.06, .062, .066), .85)  # buz çözücü ön kenar

    def on_fin(c):
        turkish_flag(c, X(-10.12), Z(3.30), .20)
        c.fill([(X(-9.40), Z(2.17)), (X(-9.93), Z(3.44)), (X(-10.06), Z(3.44)), (X(-9.66), Z(2.17))], (.030, .032, .036), .9)
        c.text("PT-4", X(-9.88), Z(1.92), .13, NAVY, .95)
        c.text("BAYKAR", X(-10.02), Z(2.62), .070, NAVY, .95, 1.1)

    def on_tail(c, k_):
        c.fill([(k_ * .28, X(-9.68)), (k_ * 2.78, X(-11.27)), (k_ * 2.78, X(-11.36)), (k_ * .28, X(-9.80))], (.06, .062, .066), .85)
    lower = lambda P: smooth(.06, -.06, P[..., 2] - Z(1.12)) * (np.abs(P[..., 1]) < 11)
    spec = {"color": SKY, "faded": faded(SKY, 1.04), "waves": .35, "age": .34, "rough": .44, "camo": [((.545, .565, .575), (.575, .595, .605), lower)], "plumes": [((X(-3.75), s * (ny + d), Z(1.45)), (X(-5.6), s * (ny + 1.1 * d), Z(1.62)), .07, .20, .45) for s in (1, -1) for d in (-.42, .42)], "wear": []}
    return ready(X, Z, (wing, tail, fin), spec, 8192, motor, frames=(-1.25, -3.25, -4.2, -5.7, -6.5, -7.4, -8.3, -9.0), side_z=(1.0, 2.0), hatches=((-3.7, 1.42, .34, .22), (-6.4, 1.30, .30, .20), (-7.9, 1.32, .30, .22)), extra=side, on_wing=on_wing, on_fin=on_fin, on_stab=on_tail, width=.55, belly=(-3.1, -8.6), grid=((-3.1, -4.2, .28, .17), (-6.6, -8.4, .24, .14)))


# --- TUSAŞ AKSUNGUR ---
def aksungur(store):
    blank(STONE, (.28, .295, .31))
    X, Z, *_ = frame(5.35, 0)
    rows = [(-.34, 1.075, 1.72, .355), (-.62, 1.04, 1.96, .445), (-1.0, 1.02, 2.17, .505), (-1.4, 1.015, 2.29, .53), (-1.8, 1.01, 2.32, .54), (-2.2, 1.01, 2.265, .54), (-2.65, 1.01, 2.11, .53), (-3.05, 1.01, 1.97, .525), (-3.5, 1.01, 1.905, .52), (-5.0, 1.01, 1.90, .52), (-6.2, 1.01, 1.90, .52), (-6.8, 1.05, 1.88, .49), (-7.5, 1.17, 1.83, .41), (-8.1, 1.31, 1.76, .29), (-8.5, 1.43, 1.68, .16), (-8.70, 1.52, 1.60, .05)]
    o, body = solid(nose(1.32, rows, .34, .52, .40), X, Z, 92, .22, shape=(2.15, 2.7))
    ground = -.6
    well([o], X(-1.18), X(-2.45), -.16, .16, Z(1.42), ground, .04)
    doors(body, "NoseDoor", X(-1.18), X(-2.45), 0, .16, "dis", Z(1.04), 88, ground, Z(1.24), "acik", thick=.022)
    skin = skin_of(o)
    # Kanadın gövdeye oturduğu kaporta
    solid([(-4.35, 1.70, 1.915, .28), (-4.6, 1.66, 2.03, .42), (-5.0, 1.64, 2.12, .47), (-5.8, 1.64, 2.13, .47), (-6.5, 1.66, 2.06, .42), (-7.0, 1.70, 1.93, .26)], X, Z, 56, .15, shape=(2.8, 2.4))
    # Motor kaportaları kuyruk kirişine uzanır
    ny, nz = 2.25, 1.78
    boom = [(-3.98, 1.52, 2.03, .25), (-4.06, 1.36, 2.11, .33), (-4.3, 1.17, 2.18, .385), (-4.8, 1.08, 2.21, .40), (-5.6, 1.09, 2.21, .39), (-6.2, 1.20, 2.20, .345), (-6.8, 1.45, 2.18, .26), (-7.5, 1.71, 2.14, .175), (-8.3, 1.79, 2.09, .14), (-10.5, 1.83, 2.05, .105), (-12.0, 1.86, 2.02, .085), (-12.3, 1.90, 1.98, .04)]
    motors, pods = nacelle(boom, X, Z, ny, mouth=(1.285, .30, .065), deep=-4.75)
    well(motors, X(-4.55), X(-6.10), ny - .20, ny + .20, Z(1.62), ground, .05)
    pod_doors(pods, "MainDoor", X(-4.55), X(-6.10), ny - .20, ny + .20, Z(1.13), 86, ground, Z(1.36))
    # Kanat
    le, te = [(.30, -4.92), (6.6, -4.98), (11.7, -5.28), (12.0, -5.40), (12.1, -5.62)], [(.30, -6.52), (6.6, -6.42), (11.7, -6.12), (12.1, -6.12)]
    wing = panel(le, te, [(.30, 2.035), (2.3, 2.05), (12.1, 2.36)], [(.30, .155), (6.6, .15), (11.7, .135), (12.0, .10), (12.1, .05)], (1.2, 2.6, 3.8, 5.0, 7.8, 9.0, 10.3), X, Z, bow=.02)
    trail = lambda q: float(np.interp(q, *zip(*te)))
    lead = lambda q: float(np.interp(q, *zip(*le)))
    wing.build([move("Flap", 2.85, 7.40, X(trail(2.85) + .38), X(trail(7.4) + .34), clip={"Flap_Ac": 36}), move("Aileron", 7.5, 11.55, X(trail(7.5) + .34), X(trail(11.55) + .24), clip={"Kumanda_Yatis": 40})], points=22, step=.6)
    wing_tip = [((X(-5.42), 12.09, Z(2.34)), (X(-6.13), 12.09, Z(2.34))), ((X(-5.62), 12.14, Z(2.50)), (X(-6.16), 12.14, Z(2.50))), ((X(-5.82), 12.17, Z(2.64)), (X(-6.18), 12.17, Z(2.64)))]
    slab([(a, b, .05, SIDE, 0, 1, 0) for a, b in wing_tip], "M_Boya", kind="kalin", points=12, mirror=True, ada=2)
    # İki dik kuyruk ve aralarındaki yatay yüzey
    fin = upright([(1.56, -11.42), (1.74, -11.12), (1.94, -10.70), (2.10, -10.95), (2.30, -11.20), (2.60, -11.42), (3.02, -11.66), (3.10, -11.76)], [(1.56, -12.30), (1.74, -12.42), (3.10, -12.50)], [(1.56, .05), (1.94, .085), (2.4, .10), (3.02, .095), (3.10, .05)], (2.8,), X, Z, ny, True)
    fin.build([move("Rudder", Z(1.80), Z(3.04), X(-12.10), X(-12.17), clip={"Kumanda_Sapma": 44})], points=18, step=.3)
    tail = panel([(0, -11.45), (2.24, -11.45)], [(0, -12.32), (2.24, -12.32)], [(0, 1.94), (2.24, 1.94)], [(0, .12), (2.24, .12)], (.7, 1.4), X, Z, ada=1)
    tail.build([move("Elevator", .01, 2.10, X(-12.03), X(-12.03), clip={"Kumanda_Yunuslama": 44})], points=18, step=.35)
    for s in (1, -1):
        for q in (2.05, 2.75):
            at = fin.point(Z(q), X(-12.13))
            lathe([(0, .15), (.018, .11), (.026, .03), (.024, -.07), (0, -.16)], (at.x, s * (ny + .04), at.z), "M_BoyaParca", axis=(1, 0, 0), sides=14)
        for q in (2.35, 2.9):
            whip((X(-12.49), s * ny, Z(q)), .16, (-1, 0, .02), .0035)
    # İniş takımı
    Leg("Nose", (X(-1.42), 0, Z(1.22)), (X(-1.36), 0, Z(.195)), .195, .125, tyres=(0,), fold=((SIDE, 97),), thick=.050, share=.55, brace=((X(-1.90), 0, Z(1.32)), (X(-1.40), 0, Z(.74))), way=1, travel=.09, mirror=False, steer=60, style="catal")
    hip, foot = V(X(-4.72), ny, Z(1.40)), V(X(-4.86), ny, Z(.265))
    Leg("Main", tuple(hip), tuple(foot), .265, .165, tyres=(0,), fold=fold_to(hip, foot, (-1, 0, .02)), thick=.065, share=.55, brace=((X(-5.35), ny, Z(1.50)), (X(-4.80), ny, Z(.86))), way=-1, travel=.12, style="kol")
    lamps((X(-1.36), 0, Z(.72)), .085, .042)
    # Pervaneler
    tractor((X(-3.93), ny, Z(nz)), 1.22, 3, [(.18, .12, 0), (.32, .175, 0), (.55, .195, 0), (.80, .165, 0), (.95, .115, .0), (1, .05, .02)], [(.42, 0), (.405, .04), (.34, .10), (.24, .16), (.11, .215), (0, .24), (-.05, .24)], .085)
    for s in (1, -1):
        for dy in (-.38, .38):
            pipe([V(X(-4.95), s * ny + .85 * dy, Z(1.45)), V(X(-5.08), s * ny + dy, Z(1.42)), V(X(-5.26), s * ny + 1.1 * dy, Z(1.40))], .040, "M_EgzozMetal", sides=18)
        patch(skin, "yan", [(X(-1.42), Z(1.36)), (X(-1.60), Z(1.42)), (X(-1.60), Z(1.29))], "M_BoyaKoyu", s, .003)
        patch(skin, "yan", rect(X(-3.42), X(-3.22), Z(1.55), Z(1.67), .008), "M_BoyaKoyu", s, .003)
        for y in (3.6, 5.2, 6.8, 8.6, 10.4):
            m = wing.point(y, X(trail(y) + .26), -1)
            lathe([(0, .26), (.026, .20), (.038, .06), (.034, -.12), (0, -.28)], V(m.x, s * m.y, m.z - .008), "M_BoyaParca", axis=(1, 0, 0), sides=16)
        rod((X(-.50), s * .34, Z(1.55)), (X(-.22), s * .44, Z(1.55)), .010, "M_Celik", sides=10)
    ball(-.62, .80, .265, X, Z, 1.06, lens=((.02, .30, .36), (.05, -.36, .40), (-.42, .28, .13), (.42, .22, .10)))
    lathe([(.09, .30), (.085, .16), (.11, .05), (.17, -.02), (.27, -.06), (.325, -.12), (.31, -.18), (.21, -.225), (0, -.24)], (X(-7.0), 0, Z(.90)), "M_BoyaParca", axis=(0, 0, 1), sides=40)
    rod((X(.95), 0, Z(1.36)), (X(-.06), 0, Z(1.33)), .016, "M_Celik", sides=16)
    rod((X(.35), 0, Z(1.345)), (X(-.05), 0, Z(1.33)), .026, "M_BoyaParca", sides=16)
    for a, b in (((.55, -.10), (.55, .10)),):
        rod((X(a[0]), a[1], Z(1.352)), (X(b[0]), b[1], Z(1.352)), .006, "M_Celik", sides=8)
    dome(X, Z, body, -3.6, .10)
    blade(X, Z, [(-7.2, 1.83), (-7.24, 2.03), (-7.42, 2.03), (-7.46, 1.83)], t=.014, look="M_BeyazBoya")
    for x in (-3.4, -5.6):
        blade(X, Z, [(x, 1.02), (x - .05, .86), (x - .17, .86), (x - .22, 1.02)], t=.010, look="M_BoyaParca")
    for bone, y, long, r in (("StoreIn", 3.65, 1.0, .080), ("StoreMid", 4.9, 1.0, .080), ("StoreOut", 6.1, 1.0, .080)):
        z = float(wing.point(y, X(-5.7), -1).z)
        for s, t in ((1, "_L"), (-1, "_R")):
            bones[bone + t] = ("Root", (X(-5.55), s * y, z - .16))
        pylon(y, X(-5.18), X(-6.05), z + .03, z - .20, w=.048, lean=.20)
        for d in (-.13, .13):
            missile((X(-5.55), y + d, z - .25 - r), long, r, bone + "_L", seeker=True, front=(-.12, .10, .09), back=(.05, .16, .12))
    lights((X(-5.60), 12.12, Z(2.37)), (X(-12.51), ny, Z(3.0)), (X(-1.9), 0, Z(2.315)), (X(-3.0), 0, Z(1.01)), .020)

    def side(c, s):
        rng = np.random.default_rng(8)
        roundel_(c, X(-7.15), Z(1.50), .11)
        c.text("AKSUNGUR", X(-2.35), Z(1.42), .150, NAVY, .95, 1.05)
        c.text("TUSAŞ", X(-2.35), Z(1.60), .070, NAVY, .9, 1.1)
        c.text("21-003", X(-6.2), Z(1.24), .100, NAVY, .95)
        c.groove([(X(-.62), Z(1.30)), (X(-2.62), Z(1.30)), (X(-2.70), Z(1.36)), (X(-2.70), Z(1.95))], .0044, 1.3)
        c.groove([(X(-2.7), Z(1.36)), (X(-7.8), Z(1.40))], .0036, 1.1)
        panel_grid(c, (X(-6.9), X(-3.0), Z(1.08), Z(1.34)), rng, (.95, .28), (.34, .18), .55)

    def motor(c, s):
        for x in (-4.42, -5.25, -6.15, -7.0):
            c.groove([(X(x), Z(1.10)), (X(x), Z(2.15))], .0042, 1.3)
            c.rivets([(X(x) - .02, Z(1.12)), (X(x) - .02, Z(2.12))], .045)
        for x in np.arange(-7.9, -11.6, -.62):
            c.rivets([(X(x), Z(1.80)), (X(x), Z(2.06))], .045)
        c.groove([(X(-4.42), Z(1.70)), (X(-7.0), Z(1.78))], .0040, 1.2)
        c.text("TEHLİKE / DANGER", X(-4.82), Z(1.88), .060, RUST, .95)
        c.text("SICAK YÜZEY", X(-5.62), Z(1.42), .032, RUST, .9)
        for a, b, w, h in ((-5.0, 1.55, .22, .16), (-5.75, 1.92, .30, .16), (-6.5, 1.98, .24, .14)):
            hatch(c, X(a), Z(b), w, h)

    def on_wing(c, k_, low):
        roundel_(c, k_ * 9.2, X(-5.68), .28)
        for y in (1.2, 3.0, 4.2, 5.4, 6.6, 7.8, 9.0, 10.2, 11.3):
            c.rivets([(k_ * y, X(lead(y) - .08)), (k_ * y, X(trail(y) + .40))], .055, .0036, .3)
        for a in (.16, .42, .66):
            f = lambda y: X(lerp(lead(y), trail(y), a))
            c.groove([(k_ * .65, f(.65)), (k_ * 6.6, f(6.6)), (k_ * 11.6, f(11.6))], .0038, 1.0)
        c.fill([(k_ * 2.7, X(-4.90)), (k_ * 6.6, X(-4.95)), (k_ * 11.7, X(-5.25)), (k_ * 11.7, X(-5.36)), (k_ * 6.6, X(-5.10)), (k_ * 2.7, X(-5.07))], (.17, .165, .16), .75)

    def on_fin(c):
        turkish_flag(c, X(-11.92), Z(2.86), .17)
        c.text("003", X(-11.72), Z(2.22), .15, NAVY, .95)
    lower = lambda P: smooth(.05, -.05, P[..., 2] - Z(1.26)) * (np.abs(P[..., 1]) < 13)
    spec = {"color": STONE, "faded": faded(STONE, 1.06), "waves": .4, "age": .40, "rough": .46, "camo": [((.375, .395, .41), (.41, .43, .445), lower)], "plumes": [((X(-5.25), s * (ny + d), Z(1.40)), (X(-7.2), s * (ny + d), Z(1.66)), .06, .16, .5) for s in (1, -1) for d in (-.40, .40)], "wear": []}
    return ready(X, Z, (wing, tail, fin), spec, 8192, motor, frames=(-.95, -3.05, -3.9, -4.7, -5.5, -6.3, -7.0, -7.8), side_z=(1.02, 1.95), hatches=((-3.35, 1.24, .30, .18), (-4.3, 1.20, .28, .18), (-5.4, 1.62, .28, .18)), extra=side, on_wing=on_wing, on_fin=on_fin, width=.46, belly=(-2.6, -7.8), grid=((-2.7, -4.4, .24, .15), (-5.8, -6.8, .22, .14)))


# --- Bayraktar TB3 ---
def tb3(store):
    blank(PALE, (.47, .48, .485))
    X, Z, *_ = frame(3.45, 0)
    rows = [(-.16, .87, 1.125, .19, 2.1, 2.8, .955), (-.42, .82, 1.32, .315, 2.0, 3.0, .955), (-.75, .795, 1.475, .41, 2.0, 3.2, .955), (-1.05, .785, 1.58, .475, 2.0, 3.4, .96), (-1.47, .78, 1.67, .535, 2.0, 3.6, .97), (-2.1, .78, 1.715, .575, 2.05, 3.6, .98), (-2.9, .78, 1.72, .58, 2.1, 3.6, 1.0), (-3.5, .795, 1.68, .56, 2.2, 3.4, 1.03), (-4.1, .86, 1.61, .49, 2.4, 3.0, 1.10), (-4.5, .94, 1.55, .41, 2.5, 2.7, 1.18), (-4.72, 1.0, 1.50, .33, 2.5, 2.5, 1.24)]
    o, body = solid(nose(.955, rows, .34, .55, .42), X, Z, 84, .17)
    ground = -.6
    well([o], X(-.98), X(-2.0), -.125, .125, Z(1.10), ground, .03)
    doors(body, "NoseDoor", X(-.98), X(-2.0), 0, .125, "dis", Z(.81), 88, ground, Z(.98), "acik", thick=.018)
    skin = skin_of(o)
    # Motor kaportası
    cowl, _ = solid([(-3.32, 1.56, 1.715, .20), (-3.45, 1.46, 1.765, .28), (-3.75, 1.20, 1.80, .35), (-4.1, 1.02, 1.79, .375), (-4.45, .97, 1.73, .37), (-4.74, .98, 1.60, .335), (-4.82, 1.02, 1.53, .29)], X, Z, 60, .13, shape=(2.4, 2.4))
    bite(cowl, coloured(prism("on", [(y, Z(z)) for y, z in rounded([(-.19, 1.70), (.19, 1.70), (.15, 1.755), (-.15, 1.755)], .02)], X(-3.95), X(-3.2)), "M_MotorIc"))
    lathe([(0, .02), (.24, .02), (.24, -.04), (.17, -.05)], (X(-4.825), 0, Z(1.27)), "M_BoyaKoyu", axis=(1, 0, 0), sides=40)
    # Kanat gövdenin alt kenarından yumuşak çıkar
    wz = [(.36, .945), (.60, .965), (.90, 1.015), (1.30, 1.095), (1.8, 1.165), (7.0, 1.66)]
    le, te = [(.36, -2.35), (.55, -2.80), (.75, -3.05), (1.0, -3.24), (1.30, -3.35), (1.6, -3.40), (6.75, -3.93), (6.93, -4.02), (7.0, -4.16)], [(.36, -4.62), (.60, -4.56), (1.30, -4.50), (6.75, -4.52), (7.0, -4.54)]
    wing = panel(le, te, wz, [(.36, .13), (.60, .16), (.90, .18), (1.30, .17), (1.8, .155), (6.75, .135), (6.93, .10), (7.0, .05)], (.45, .67, .82, 1.15, 1.45, 2.4, 3.3, 4.2, 5.1, 6.0), X, Z, bow=.018)
    trail = lambda q: float(np.interp(q, *zip(*te)))
    lead = lambda q: float(np.interp(q, *zip(*le)))
    wing.build([move("Flap", 1.55, 4.10, X(trail(1.55) + .26), X(trail(4.1) + .22), clip={"Flap_Ac": 36}), move("Aileron", 4.16, 6.65, X(trail(4.16) + .22), X(trail(6.65) + .17), clip={"Kumanda_Yatis": 40})], points=22, step=.35)
    # Kuyruk kirişleri, ters V kuyruk
    by, bz = 1.30, 1.09
    lathe([(0, 0), (.040, -.05), (.082, -.16), (.106, -.36), (.108, -.9), (.075, -3.6), (.066, -4.95), (.05, -5.08), (0, -5.12)], (X(-3.22), by, Z(bz + .02)), "M_Boya", axis=(1, 0, .003), sides=34, mirror=True)
    slope = (2.60 - 1.10) / by
    up = V(0, slope, 1).normalized()
    tail = panel([(.0, -7.34), (1.12, -7.06), (by, -6.72)], [(.0, -8.18), (by, -8.33)], [(.0, 2.60), (by, 1.10)], [(.0, .095), (by, .105)], (.05, .4, .8), X, Z, up=up, ada=1)
    tail.build([move("Ruddervator", .10, 1.20, X(-7.87), X(-7.93), clip={"Kumanda_Yunuslama": 44, "Kumanda_Sapma": 44})], points=20, step=.3)
    solid([(-7.28, 2.56, 2.63, .02), (-7.36, 2.52, 2.67, .06), (-7.7, 2.51, 2.685, .075), (-8.1, 2.52, 2.68, .066), (-8.28, 2.57, 2.64, .02)], X, Z, 28, .1)
    lathe([(.018, 0), (.018, .05), (.010, .06), (0, .07)], (X(-7.62), 0, Z(2.685)), "M_BoyaKoyu", axis=(0, 0, 1), sides=14)
    for q in (.35, .72, 1.05):
        p = tail.point(q, X(-7.88 - .05 * q), -1)
        rod(p + V(.10, 0, 0) - up * .014, p - V(.08, 0, 0) - up * .014, .012, "M_BoyaKoyu", sides=10, mirror=True)
    blade(X, Z, [(-8.05, 1.03), (-8.12, .86), (-8.22, .86), (-8.24, 1.03)], y=by, t=.012, look="M_BoyaParca", mirror=True)
    # İniş takımı: ana bacaklar kiriş diplerinden iner
    Leg("Nose", (X(-1.18), 0, Z(.92)), (X(-1.10), 0, Z(.155)), .155, .090, tyres=(0,), fold=((SIDE, 97),), thick=.040, share=.55, brace=((X(-1.52), 0, Z(.98)), (X(-1.16), 0, Z(.56))), way=1, travel=.06, mirror=False, steer=50, style="catal", rim=.55)
    hip, foot = V(X(-3.42), by, Z(1.02)), V(X(-3.32), by, Z(.165))
    Leg("Main", tuple(hip), tuple(foot), .165, .105, tyres=(.075,), fold=fold_to(hip, foot, (-1, 0, .10)), thick=.046, share=.58, brace=((X(-3.85), by, Z(1.04)), (X(-3.38), by, Z(.60))), way=-1, travel=.08, style="kol", rim=.55)
    lamps((X(-1.10), 0, Z(.55)), .065, .034)
    # Pervane, kamera, sonda
    pusher((X(-4.88), 0, Z(1.27)), .95, 3, [(.19, .10, 0), (.32, .145, 0), (.55, .180, 0), (.80, .160, 0), (.95, .115, .0), (1, .05, .015)], [(0, .165), (.06, .163), (.16, .135), (.28, .075), (.385, .015), (.395, 0)], .07)
    ball(-2.70, .575, .24, X, Z, .79)
    rod((X(.02), 0, Z(.945)), (X(-.12), 0, Z(.945)), .024, "M_BoyaParca", sides=18)
    rod((X(.62), 0, Z(.94)), (X(.0), 0, Z(.945)), .014, "M_BeyazBoya", sides=14)
    lathe([(0, .16), (.006, .15), (.010, 0)], (X(.62), 0, Z(.94)), "M_Celik", axis=(1, 0, 0), sides=12)
    for dy, dz in ((.06, 0), (-.06, 0), (0, .06)):
        rod((X(.42), 0, Z(.942)), (X(.42), dy, Z(.942 + dz)), .005, "M_Celik", sides=8)
    for x, r in ((-1.75, .055), (-2.75, .055)):
        dome(X, Z, body, x, r, .03, look="M_BeyazBoya")
    for s in (1, -1):
        for q in range(7):  # gövdenin alt kenarındaki kilitler
            p = drape(skin, "yan", [(X(-.75 - .36 * q), Z(.90))], s, .001, closed=False)
            if p:
                lathe([(0, .004), (.016, .003), (.018, 0)], p[0], "M_BoyaKoyu", axis=(0, s, 0), sides=12)
        pipe([V(X(-4.10), s * .30, Z(.98)), V(X(-4.24), s * .32, Z(.90)), V(X(-4.46), s * .33, Z(.88)), V(X(-4.62), s * .33, Z(.89))], .032, "M_EgzozMetal", sides=16)
        for y in (1.95, 3.2, 4.6, 6.0):
            m = wing.point(y, X(trail(y) + .17), -1)
            lathe([(0, .16), (.018, .12), (.026, .04), (.024, -.08), (0, -.18)], V(m.x, s * m.y, m.z - .004), "M_BoyaParca", axis=(1, 0, 0), sides=14)
    for bone, y, long, r in (("StoreIn", 1.95, 1.0, .080), ("StoreMid", 2.6, 1.0, .080), ("StoreOut", 3.2, .97, .036)):
        z = float(wing.point(y, X(-3.8), -1).z)
        for s, t in ((1, "_L"), (-1, "_R")):
            bones[bone + t] = ("Root", (X(-3.75), s * y, z - .10))
        pylon(y, X(-3.52), X(-4.10), z + .02, z - .10, w=.032, lean=.15)
        missile((X(-3.78), y, z - .15 - r), long, r, bone + "_L", seeker=True, front=(-.10, .10, .085), back=(.05, .16, .12))
    lights((X(-3.98), 6.97, Z(1.66)), (X(-8.29), 0, Z(2.605)), (X(-3.9), 0, Z(1.795)), (X(-3.6), 0, Z(.80)), .015)

    def side(c, s):
        rng = np.random.default_rng(3)
        roundel_(c, X(-4.36), Z(1.38), .075)
        c.text("BAYRAKTAR TB3", X(-1.75), Z(1.36), .075, NAVY, .9, 1.2)
        c.text("BAYRAKTAR TB3", X(-6.15), Z(1.09), .075, NAVY, .95, 1.2)
        for a in (-4.60, -5.28):
            c.fill([(X(a), Z(.94)), (X(a - .035), Z(.94)), (X(a - .035), Z(1.24)), (X(a), Z(1.24))], RUST, .95)
        c.fill(rect(X(-5.24), X(-4.68), Z(1.035), Z(1.145), .006), RUST, .92)
        c.text("DİKKAT PERVANE", X(-4.96), Z(1.112), .036, (.66, .66, .65), .98)
        c.text("DANGER PROPELLER", X(-4.96), Z(1.066), .036, (.66, .66, .65), .98)
        c.groove(rect(X(-2.35), X(-1.98), Z(1.12), Z(1.18), .012), .0040, 1.6, True)
        c.groove([(X(-.42), Z(.98)), (X(-3.3), Z(1.0))], .0036, 1.1)
        c.groove([(X(-.80), Z(1.0)), (X(-1.02), Z(1.52))], .0036, 1.1)
        panel_grid(c, (X(-3.1), X(-1.2), Z(1.08), Z(1.5)), rng, (.7, .30), (.24, .16), .4)

    def on_wing(c, k_, low):
        roundel_(c, k_ * 4.6, X(-4.05), .17)
        for y in (1.9, 2.9, 3.9, 4.9, 5.9):
            c.rivets([(k_ * y, X(lead(y) - .06)), (k_ * y, X(trail(y) + .26))], .05, .0032, .3)
        for a in (.18, .52):
            f = lambda y: X(lerp(lead(y), trail(y), a))
            c.groove([(k_ * 1.5, f(1.5)), (k_ * 6.7, f(6.7))], .0036, 1.0)
        c.groove([(k_ * 1.50, X(-3.38)), (k_ * 1.50, X(-4.5))], .0060, 2.2)  # katlama hattı
        c.fill([(k_ * 1.6, X(-3.37)), (k_ * 6.75, X(-3.90)), (k_ * 6.75, X(-3.98)), (k_ * 1.6, X(-3.47))], (.10, .103, .108), .80)

    def on_tail(c, k_):
        turkish_flag(Turned(c, k_ * .30, -k_), X(-7.55), 0, .15)
        c.fill([(k_ * .04, X(-7.31)), (k_ * 1.24, X(-6.95)), (k_ * 1.24, X(-7.12)), (k_ * .04, X(-7.46))], (.10, .103, .108), .85)

    def over(c):
        for k_ in (1, -1):
            c.groove([(X(-1.0), k_ * .20), (X(-3.3), k_ * .24)], .0038, 1.2)
        c.groove(rounded([(X(a), b) for a, b in ((-1.45, -.22), (-1.45, .22), (-2.35, .26), (-2.35, -.26))], .05), .0036, 1.2, True)
    light = lambda P: smooth(.03, -.03, P[..., 2] - Z(.93)) * (P[..., 0] > X(-5))
    spec = {"color": PALE, "faded": faded(PALE, 1.03), "waves": .3, "age": .30, "rough": .44, "camo": [((.70, .715, .72), (.74, .75, .75), light)], "plumes": [((X(-4.60), s * .33, Z(.90)), (X(-5.6), s * .36, Z(1.0)), .07, .18, .35) for s in (1, -1)], "wear": []}
    return ready(X, Z, (wing, tail, None), spec, 4096, None, frames=(-1.02, -1.95, -2.55, -3.25, -4.05), side_z=(.80, 1.66), hatches=((-1.55, 1.10, .20, .14), (-2.8, 1.22, .22, .16)), extra=side, over=over, on_wing=on_wing, on_stab=on_tail, width=.44, belly=(-2.05, -4.4), grid=((-2.95, -4.1, .24, .14),))


MODELS = {"AKINCI_01": akinci, "AKSUNGUR_01": aksungur, "TB3_01": tb3}
