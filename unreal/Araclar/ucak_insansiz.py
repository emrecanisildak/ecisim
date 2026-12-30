# İnsansız uçaklar: Bayraktar TB2, ANKA ve ODTÜ Taktik İHA.
# TB2 Commons'taki üç görünüşten okundu (çizimin yan ve üst görünüşü 1,16 katıdır: gövde sondasız 6,5 m, açıklık 12 m).
# ANKA'nın açıklığı, boyu ve yüksekliği TUSAŞ broşüründendir; öteki oranlar aynı broşürün yandan fotoğrafından ölçüldü.
# ODTÜ İHA'nın açıklığı, boyu, kanat ve kuyruk oranları ODTÜ tezindendir; biçimi tezdeki fotoğraf ve üç boyutlu resimdendir.
# Tablolar burun ucunda x = 0, yerde z = 0 olan eksende yazılır.
import ucak_genel
from govde_ortak import relook
from ucak_buyuk import *  # noqa: F401,F403

GREY, PALE, NAVY, RUST = (.36, .385, .40), (.60, .62, .625), (.030, .035, .045), (.40, .020, .022)


def blank(paint, light=None):
    """Kokpiti olmayan araç: boş sahne ve ortak malzemeler."""
    ucak_genel.start()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    parts.clear()
    bones.clear()
    looks_more(paint, light or tuple(.7 * v for v in paint))
    relook("M_BeyazBoya", (.70, .70, .69), .42)


def solid(rows, X, Z, count=64, step=.2, look="M_Boya", ada=0, shape=(2.2, 2.2), y=0.0, keep=True):
    """(x, alt, üst, yarı en[, üst ve alt köşelilik]) çizgisinden kapalı gövde: (nesne, kabuk)."""
    table = [(X(r[0]), Z(r[1]), Z(r[2]), r[3], Z((r[1] + r[2]) / 2 if len(r) < 7 else r[6]), *(r[4:6] if len(r) > 4 else shape), 0, y) for r in rows]
    body = Big(table, count, step, [(t[0], t[0] + .0001, 1) for t in table])
    o = coloured(body.mesh(), look)
    if keep:
        parts.append((o, "Root"))
        tag(o, ada)
    return o, body


def nose(z, rows, below=.5, above=.5, side=.5):
    """Burun ucunu ilk kesite yumuşak bağlayan kesitler: x uzaklığının üssüyle açılır. z: ucun yüksekliği."""
    long, low, high, w, *rest = rows[0]
    f = (.004, .02, .06, .13, .24, .38, .56, .78)
    return [(long * t, z + (low - z) * t ** below, z + (high - z) * t ** above, w * t ** side, *rest) for t in f] + rows


def panel(le, te, z, thick, qs, X, Z, up=UP, ada=2, bow=0.0, kind="kalin", mirror=True):
    """Dizilerden Surface: her biri (y, değer)."""
    at = lambda table, q: float(np.interp(q, *zip(*table)))
    line = sorted({q for t in (le, te, z, thick) for q, _ in t} | set(qs))
    return Surface([(q, (X(at(le, q)), q, Z(at(z, q))), (X(at(te, q)), q, Z(at(z, q))), at(thick, q)) for q in line], kind, bow=bow, up=up, ada=ada, mirror=mirror)


def ball(x, z, r, X, Z, top, y=0.0, lens=((.30, -.10, .34), (-.34, -.05, .22), (.02, -.55, .16)), look="M_BoyaParca"):
    """Çenedeki kamera küresi: Turret döner, TurretEl eğilir."""
    at = V(X(x), y, Z(z))
    bones["Turret"], bones["TurretEl"] = ("Root", (at.x, y, Z(top))), ("Turret", tuple(at))
    lathe([(0, .02), (.72 * r, .02), (.98 * r, 0), (1.02 * r, -.10 * r), (1.02 * r, -(top - z) + .30 * r), (.96 * r, -(top - z) + .20 * r)], (at.x, y, Z(top)), look, axis=(0, 0, 1), sides=44, bone="Turret")
    for s in (1, -1):  # küreyi tutan yanaklar
        hull([(at.x + a * r, y + s * b * r, at.z + c * r) for a, c in ((-.50, .5), (.50, .5), (.36, -.30), (-.36, -.30), (0, -.46)) for b in (.90, 1.03)], look, sym=False, bevel=.02 * r, bone="Turret")
    lathe([(.99 * r * math.sin(a), .99 * r * math.cos(a)) for a in np.linspace(0, math.pi, 22)], at, look, axis=(0, 1, 0), sides=44, bone="TurretEl")
    for dy, dz, w in lens:
        d = V(math.sqrt(max(.05, 1 - dy * dy - dz * dz)), dy, dz)
        p = at + d * (.93 * r)
        lathe([(1.12 * w * r, -.10 * r), (1.12 * w * r, .075 * r), (w * r, .085 * r), (w * r, .055 * r)], p, "M_BoyaKoyu", axis=d, sides=26, bone="TurretEl")
        lathe([(w * r, .050 * r), (.5 * w * r, .060 * r), (0, .064 * r)], p, "M_KameraCam", axis=d, sides=26, bone="TurretEl")


def pusher(at, r, n, rows, cone, tip, twist=(56, 20)):
    """Arkaya bakan pervane ve sivri konisi. cone: (geriye x, yarıçap)."""
    propeller(at, r, n, rows, [(.012, 0), (.012, cone[0][1] * .98), (0, cone[0][1])], twist=twist, tip=tip)
    lathe([(b, -a) for a, b in cone], at, "M_PervaneGobek", axis=(1, 0, 0), sides=44, bone="Prop")


def whip(p, long, lean=(-.35, 0, 1), r=.004, look="M_Celik"):
    d = V(*lean).normalized()
    rod(p, V(p) + d * long, r, look, sides=8)


def roundel_(c, x, z, r):
    rings(c, x, z, [(r, (.50, .020, .024)), (.68 * r, (.70, .70, .69)), (.36 * r, (.50, .020, .024))])


class Turned:
    """Eğik kuyruk yüzeyinin boya alanı: yatay eksen boyuna, düşey eksen açıklık yönündedir. s: açıklığın yukarı bakan ucu."""
    def __init__(self, c, y, s):
        self.fill = lambda points, *rest: c.fill([(y + s * v, u) for u, v in points], *rest)


def done(X, Z, surfaces, spec, clips, sheet, **how):
    out = finish(surfaces, None, clips)
    out["paint"] = lambda shape, folder, name: coat_big(folder, name, **scheme(X, Z, *surfaces, spec, **how), wide=sheet, tall=sheet)
    return out


# --- Bayraktar TB2 ---
def tb2(store):
    blank(PALE, (.45, .46, .465))
    X, Z, *_ = frame(2.70, 0)
    k = lambda x: 1.1605 * (x + .87)  # çizim ekseninden metreye
    body_rows = [(-.151, .650, .917, .244), (-.441, .636, 1.044, .371), (-.731, .630, 1.120, .447), (-1.311, .624, 1.218, .493), (-1.892, .620, 1.288, .512), (-2.472, .620, 1.330, .505), (-3.0, .650, 1.345, .47), (-3.45, .715, 1.35, .41), (-3.80, .80, 1.33, .33)]
    o, body = solid(nose(.742, body_rows, .22, .62, .34), X, Z, 72, .16, shape=(2.15, 2.5))
    ground = -.6
    well([o], X(-.33), X(-1.18), -.095, .095, Z(.93), ground, .03)
    doors(body, "NoseDoor", X(-.33), X(-1.18), 0, .095, "dis", Z(.65), 86, ground, Z(.80), "acik", thick=.016)
    skin = skin_of(o)
    # Motor kaportası ve üstündeki hava ağzı
    cowl, _ = solid([(-2.30, 1.20, 1.322, .16), (-2.75, 1.10, 1.375, .25), (-3.17, .98, 1.415, .315), (-3.55, .93, 1.42, .335), (-3.80, .93, 1.41, .325), (-3.88, .96, 1.385, .295)], X, Z, 56, .16, shape=(2.5, 2.4))
    bite(cowl, coloured(prism("on", [(y, Z(z)) for y, z in rounded([(-.20, 1.345), (.20, 1.345), (.17, 1.392), (-.17, 1.392)], .018)], X(-3.35), X(-2.2)), "M_MotorIc"))
    lathe([(0, .02), (.235, .02), (.235, -.035), (.17, -.045)], (X(-3.885), 0, Z(1.19)), "M_BoyaKoyu", axis=(1, 0, 0), sides=40)
    # Kanat: gövdeyle yumuşak birleşen orta bölüm ve dış kanat
    mid = [(.30, .815), (.60, .845), (.80, .875), (1.05, .915), (1.40, .965), (6.0, 1.28)]
    wing = panel([(.30, k(-2.25)), (.60, k(-2.64)), (.80, k(-2.83)), (1.05, k(-2.98)), (1.25, k(-3.005)), (6.0, k(-3.24))], [(.30, k(-3.92)), (.45, k(-3.88)), (.80, k(-3.79)), (1.05, k(-3.745)), (6.0, k(-3.785))], mid, [(.30, .22), (.60, .25), (.80, .255), (1.05, .235), (1.40, .165), (6.0, .145)], (.4, .5, .7, .92, 1.15, 1.25, 1.7, 2.6, 3.7, 4.85), X, Z, bow=.018)
    wing.build([move("Flap", 3.74, 4.83, X(-3.18), X(-3.19), clip={"Flap_Ac": 36}), move("Aileron", 4.87, 5.95, X(-3.19), X(-3.21), clip={"Kumanda_Yatis": 40})], points=20, step=.35)
    tip_plate([(6.0, Z(1.28), X(k(-3.24)), X(k(-3.785)), .145), (6.022, Z(1.281), X(k(-3.26)), X(k(-3.78)), .10), (6.036, Z(1.282), X(k(-3.31)), X(k(-3.74)), .03)])
    # Kuyruk kirişleri ve ters V kuyruk
    lathe([(0, 0), (.030, -.05), (.058, -.16), (.074, -.36), (.074, -.75), (.047, -3.02), (.040, -3.10), (0, -3.12)], (X(-2.55), 1.145, Z(.965)), "M_Boya", axis=(1, 0, -.062), sides=32, mirror=True)
    slope = (2.17 - 1.10) / 1.145
    up = V(0, slope, 1).normalized()
    tail = panel([(.0, -5.71), (1.145, -5.62)], [(.0, -6.27), (1.06, -6.50), (1.145, -6.53)], [(.0, 2.17), (1.145, 1.10)], [(.0, .085), (1.145, .095)], (.05, .4, .8, 1.06), X, Z, up=up, ada=1)
    tail.build([move("Ruddervator", .13, 1.02, X(-6.045), X(-6.115), clip={"Kumanda_Yunuslama": 44, "Kumanda_Sapma": 44})], points=18, step=.3)
    solid([(-5.70, 2.14, 2.19, .02), (-5.74, 2.10, 2.225, .040), (-5.95, 2.09, 2.235, .046), (-6.25, 2.10, 2.225, .040), (-6.33, 2.14, 2.18, .015)], X, Z, 28, .1)
    for q in (.40, .80):  # kumanda çubukları
        p = tail.point(q, X(-6.13 - .02 * q), -1)
        rod(p + V(.10, 0, 0) - up * .012, p - V(.07, 0, 0) - up * .012, .010, "M_BoyaKoyu", sides=10, mirror=True)
    # İniş takımı: burundaki öne katlanır, ana takım sabittir
    Leg("Nose", (X(-.94), 0, Z(.665)), (X(-.835), 0, Z(.122)), .122, .070, tyres=(0,), fold=((SIDE, -98),), thick=.030, share=.55, brace=((X(-.62), 0, Z(.78)), (X(-.90), 0, Z(.44))), way=-1, travel=.05, mirror=False, steer=50, style="catal", rim=.55)
    leg = kabuk.curve([V(X(-2.96), .36, Z(.70)), V(X(-2.93), .56, Z(.60)), V(X(-2.88), .80, Z(.395)), V(X(-2.845), .895, Z(.295)), V(X(-2.825), .915, Z(.15))], 5)
    slab([(p + V(w / 2, 0, 0), p - V(w / 2, 0, 0), .30, V(0, -d.z, d.y), 0, 1, 0) for p, w, d in ((p, lerp(.105, .070, i / (len(leg) - 1)), (V(leg[min(i + 1, len(leg) - 1)]) - V(leg[max(i - 1, 0)])).normalized()) for i, p in enumerate(map(V, leg)))], "M_BoyaParca", kind="kalin", points=12, mirror=True)
    bones["MainWheel_L"], bones["MainWheel_R"] = ("Root", (X(-2.82), 1.0, Z(.145))), ("Root", (X(-2.82), -1.0, Z(.145)))
    aircraft_tyre(X(-2.82), 1.0, Z(.145), .145, .108, .56, "MainWheel_L", mirror=True, out=1)
    rod((X(-2.82), .90, Z(.145)), (X(-2.82), 1.03, Z(.145)), .016, "M_InisTakimi", sides=14, mirror=True)
    # Pervane, kamera, sonda, antenler
    pusher((X(-3.93), 0, Z(1.19)), .82, 2, [(.20, .085, 0), (.32, .125, 0), (.55, .165, 0), (.80, .150, 0), (.95, .110, .0), (1, .05, .015)], [(0, .150), (.06, .148), (.16, .122), (.28, .065), (.375, .012), (.385, 0)], .06)
    ball(-1.515, .560, .235, X, Z, .70)
    rod((X(.02), 0, Z(.722)), (X(-.12), 0, Z(.722)), .022, "M_BoyaParca", sides=18)
    rod((X(.80), 0, Z(.722)), (X(.0), 0, Z(.722)), .013, "M_Celik", sides=14)
    lathe([(0, .16), (.006, .15), (.009, 0)], (X(.80), 0, Z(.722)), "M_Celik", axis=(1, 0, 0), sides=12)
    rod((X(.42), 0, Z(.722)), (X(.42), 0, Z(.775)), .006, "M_Celik", sides=8)
    hull([(X(.42 + a), y, Z(.78 + e)) for a in (-.012, .012) for y in (-.07, .07) for e in (-.003, .003)], "M_BoyaKoyu", sym=False)
    blade(X, Z, [(-.19, .93), (-.205, .985), (-.235, .985), (-.24, .95)], t=.005)
    for x, r in ((-1.29, .045), (-2.23, .045)):  # sırttaki uydu alıcıları
        z = body.top(X(x))
        lathe([(0, .012), (.7 * r, .010), (r, .002), (r, -.01)], (X(x), 0, float(z)), "M_BeyazBoya", axis=(0, 0, 1), sides=26)
    for s in (1, -1):
        whip((X(-.36), s * .27, Z(.68)), .13, (-.15, s * .25, -1), .005)
        lathe([(0, .004), (.032, 0), (.032, .012), (0, .012)], (X(-.375), s * .302, Z(.552)), "M_BoyaKoyu", axis=(0, 0, 1), sides=16)
        patch(skin, "yan", rounded([(X(a), Z(b)) for a, b in ((-.64, .72), (-.98, .705), (-.98, .738), (-.64, .753))], .012), "M_BoyaKoyu", s, .003)
        pipe([V(X(-3.35), s * .16, Z(.74)), V(X(-3.45), s * .17, Z(.66)), V(X(-3.62), s * .175, Z(.645)), V(X(-3.76), s * .175, Z(.65))], .026, "M_EgzozMetal", sides=16)
    rod((X(k(-2.92)), 2.65, Z(1.045)), (X(k(-3.10)), 2.65, Z(1.045)), .006, "M_Celik", sides=8)
    for bone, y, x, z, long, r in (("StoreIn", 1.70, -2.62, .665, .86, .080), ("StoreOut", 2.15, -2.60, .735, .97, .036)):
        for s, t in ((1, "_L"), (-1, "_R")):
            bones[bone + t] = ("Root", (X(x), s * y, Z(z + .18)))
        missile((X(x), y, Z(z)), long, r, bone + "_L", seeker=True, front=(-.10, .10, .085), back=(.05, .16, .12))
    for y in (1.70, 2.15):
        pylon(y, X(-2.35), X(-2.95), wing.point(y, X(-2.65), -1).z + .02, Z(.765 if y > 2 else .75), w=.030, lean=.2)
    lights((X(k(-3.30)), 6.03, Z(1.28)), (X(-6.34), 0, Z(2.165)), (X(-2.95), 0, float(np.interp(X(-2.95), [X(-3.17), X(-2.75)], [Z(1.415), Z(1.375)]))), None, .013)

    def side(c, s):
        rng = np.random.default_rng(3)
        roundel_(c, X(k(-3.98)), Z(1.18), .066)
        for x, w, h, z in ((-2.82, .16, .10, 1.14), (-2.09, .22, .07, .85)):
            c.groove(rect(X(k(x)) - w / 2, X(k(x)) + w / 2, Z(z) - h / 2, Z(z) + h / 2, .012), .0035, 1.2, True)
        c.groove([(X(k(a)), Z(1.1605 * b)) for a, b in ((-2.03, 1.05), (-2.10, .99), (-2.30, .94), (-2.60, .915), (-3.0, .905))], .0035, 1.1)
        for a, b in ((-4.13, -4.17), (-4.66, -4.70)):
            c.fill([(X(k(a)), Z(.86)), (X(k(b)), Z(.86)), (X(k(b)), Z(1.16)), (X(k(a)), Z(1.16))], RUST, .95)
        c.text("DİKKAT PERVANE", X(k(-4.42)), Z(1.022), .032, RUST, .95)
        c.text("DANGER PROPELLER", X(k(-4.42)), Z(1.060), .032, RUST, .95)
        c.text("TC-SİHA 06", X(-1.95), Z(1.02), .10, NAVY, .9)

    def on_wing(c, k_, low):
        roundel_(c, k_ * 3.45, X(k(-3.46)), .16)
        for y in (1.7, 2.6, 3.5, 4.4, 5.3):
            c.rivets([(k_ * y, X(k(-3.02 - .046 * y) - .05)), (k_ * y, X(-3.10))], .05, .0032, .3)
        c.groove([(k_ * 1.3, X(k(-3.22))), (k_ * 5.95, X(k(-3.38)))], .0036, 1.0)
        c.groove([(k_ * 1.3, X(-3.13)), (k_ * 3.70, X(-3.165))], .0036, 1.0)

    def on_tail(c, k_):
        turkish_flag(Turned(c, k_ * .42, -k_), X(-5.86), 0, .15)

    def over(c):
        for k_ in (1, -1):
            c.groove([(X(k(-2.08)), k_ * .17), (X(k(-3.57)), k_ * .325)], .0040, 1.2)
            c.groove(rounded([(X(k(a)), k_ * b) for a, b in ((-2.92, .41), (-3.08, .41), (-3.12, .86), (-3.05, .87), (-2.90, .66))], .03), .0034, 1.0, True)
        c.groove(rounded([(X(k(a)), b) for a, b in ((-1.08, -.24), (-1.45, -.345), (-1.53, -.24), (-1.53, .24), (-1.45, .345), (-1.08, .24))], .05), .0036, 1.2, True)
    light = lambda P: smooth(.03, -.03, P[..., 2] - np.interp(P[..., 0], [X(-6), X(-1.5), X(0)], [Z(.86), Z(.72), Z(.72)]))
    spec = {"color": PALE, "faded": faded(PALE, 1.03), "waves": .3, "age": .34, "rough": .46, "camo": [((.72, .735, .735), (.76, .77, .77), light)], "plumes": [((X(-3.70), s * .18, Z(.66)), (X(-4.6), s * .20, Z(.76)), .06, .16, .35) for s in (1, -1)], "wear": []}
    return done(X, Z, (wing, tail, None), spec, {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip}, 4096, frames=(-.80, -1.75, -2.70, -3.40), side_z=(.62, 1.42), hatches=((-1.20, .92, .20, .15),), extra=side, over=over, on_wing=on_wing, on_stab=on_tail, width=.42, belly=(-1.3, -3.6), grid=((-1.8, -3.4, .22, .14),))


# --- TUSAŞ ANKA ---
def anka(store):
    blank(GREY, (.30, .315, .33))
    X, Z, *_ = frame(4.20, 0)
    rows = [(-.38, .765, 1.47, .355, 2.2, 2.4), (-.60, .742, 1.63, .405, 2.2, 2.5), (-.81, .735, 1.765, .432, 2.15, 2.6), (-1.10, .725, 1.86, .452, 2.1, 2.7), (-1.47, .72, 1.895, .46, 2.1, 2.8), (-1.80, .72, 1.872, .46, 2.15, 2.8), (-2.15, .72, 1.80, .46, 2.3, 2.8), (-2.43, .72, 1.712, .46, 2.5, 2.8), (-2.66, .72, 1.635, .46, 2.8, 2.8), (-2.85, .72, 1.605, .46, 3, 2.8), (-3.40, .72, 1.59, .46, 3, 2.8),
            (-6.0, .72, 1.575, .46, 3, 2.8), (-6.40, .735, 1.575, .455, 2.9, 2.7), (-6.85, .80, 1.58, .435, 2.8, 2.6), (-7.35, .90, 1.60, .385, 2.6, 2.4), (-7.80, 1.03, 1.61, .315, 2.4, 2.2), (-8.06, 1.16, 1.60, .235, 2.1, 2.1)]
    o, body = solid(nose(1.065, rows, .42, .60, .42), X, Z, 88, .22)
    ground = -.6
    well([o], X(-1.16), X(-2.36), -.15, .15, Z(1.12), ground, .04)
    doors(body, "NoseDoor", X(-1.16), X(-2.36), 0, .15, "dis", Z(.75), 88, ground, Z(.93), "acik", thick=.022)
    well([o], X(-4.22), X(-5.86), .05, .445, Z(1.18), ground, .05)
    doors(body, "MainDoor", X(-4.22), X(-5.86), .05, .445, "ic", Z(.75), 82, ground, Z(.86), "acik", thick=.022)
    skin = skin_of(o)
    # Sırttaki büyük hava ağzı
    scoop, _ = solid([(-6.10, 1.60, 1.885, .165), (-6.16, 1.585, 1.90, .182), (-6.5, 1.54, 1.905, .215), (-7.0, 1.50, 1.88, .225), (-7.5, 1.46, 1.80, .205), (-7.95, 1.42, 1.69, .15)], X, Z, 52, .15, shape=(2.2, 2.4))
    bite(scoop, coloured(prism("on", [(.142 * math.cos(t), Z(1.742) + .122 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 36, endpoint=False)], X(-6.62), X(-5.8)), "M_MotorIc"))
    # Karındaki iki soğutma ağzı
    for s in (1, -1):
        low, _ = solid([(-7.02, .605, .785, .092), (-7.08, .598, .798, .102), (-7.3, .625, .875, .122), (-7.6, .75, 1.02, .125), (-7.82, .93, 1.16, .11), (-7.98, 1.12, 1.27, .08)], X, Z, 36, .12, y=s * .125)
        bite(low, coloured(prism("on", [(s * .125 + .076 * math.cos(t), Z(.697) + .074 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 28, endpoint=False)], X(-7.34), X(-6.9)), "M_MotorIc"))
    # Kanat: omuzdan geçer, kökünde yumuşatma parçası vardır
    wz = [(.30, 1.515), (8.75, 1.735)]
    wing = panel([(.30, -3.60), (1.0, -3.63), (8.35, -3.93), (8.62, -4.02), (8.75, -4.18)], [(.30, -4.88), (8.35, -4.62), (8.62, -4.64), (8.75, -4.66)], wz, [(.30, .155), (4.5, .150), (8.35, .135), (8.62, .11), (8.75, .05)], (.6, 1.6, 2.7, 4.2, 5.8, 7.1), X, Z, bow=.02)
    trail = lambda q: float(np.interp(q, [.30, 8.35], [-4.88, -4.62]))
    wing.build([move("Flap", 1.0, 5.2, X(trail(1.0) + .30), X(trail(5.2) + .25), clip={"Flap_Ac": 36}), move("Aileron", 5.3, 8.2, X(trail(5.3) + .25), X(trail(8.2) + .19), clip={"Kumanda_Yatis": 40})], points=20, step=.5)
    fair = [(-3.30, 1.40, 1.585, .30), (-3.55, 1.30, 1.655, .50), (-3.9, 1.27, 1.685, .575), (-4.4, 1.28, 1.665, .57), (-4.9, 1.34, 1.62, .50), (-5.3, 1.42, 1.58, .34)]
    solid(fair, X, Z, 56, .15, shape=(3, 2.6))
    # V kuyruk
    slope = 1.36 / 1.45
    up = V(0, -slope, 1).normalized()
    ty = lambda q: 1.62 + slope * (q - .16)
    tail = panel([(.10, -6.44), (1.55, -6.72), (1.61, -6.80)], [(.10, -7.25), (1.55, -7.50), (1.61, -7.50)], [(.10, ty(.10)), (1.61, ty(1.61))], [(.10, .12), (1.55, .11), (1.61, .06)], (.3, .8, 1.2), X, Z, up=up, ada=1)
    tail.build([move("Ruddervator", .30, 1.52, X(-7.02), X(-7.255), clip={"Kumanda_Yunuslama": 44, "Kumanda_Sapma": 44})], points=18, step=.3)
    end = lambda x, q=1.58: tail.point(q, X(x), 1)
    for s in (1, -1):
        p = end(-7.0)
        p = V(p.x, s * p.y, p.z)
        lathe([(.022, 0), (.022, .10), (.014, .11), (.014, .17), (0, .18)], p, "M_BoyaParca", axis=(0, 0, 1), sides=16)
        if s > 0:
            lathe([(.045, .10), (.045, .125), (0, .13)], p, "M_BoyaParca", axis=(0, 0, 1), sides=16)
        for q in (.62, 1.12):  # menteşe kaportaları
            m = tail.point(q, X(-7.07 - .16 * (q - .3)), -1)
            lathe([(0, .20), (.022, .15), (.034, .05), (.032, -.08), (0, -.20)], V(m.x, s * m.y, m.z), "M_BoyaParca", axis=(1, 0, 0), sides=18)
        for q in (1.35, 1.5):
            m = tail.at(q)[1]
            whip((m.x + .01, s * m.y, m.z), .13, (-1, 0, -.10), .003)
    # İniş takımı gövdeye katlanır
    Leg("Nose", (X(-1.36), 0, Z(.93)), (X(-1.30), 0, Z(.190)), .190, .125, tyres=(0,), fold=((SIDE, 97),), thick=.045, share=.58, brace=((X(-1.80), 0, Z(1.04)), (X(-1.34), 0, Z(.62))), way=1, travel=.09, mirror=False, steer=60, style="catal")
    hip, foot = V(X(-4.50), .355, Z(.865)), V(X(-4.60), 1.215, Z(.245))
    goal = V(-1, -.12, .06).normalized()
    turn = (foot - hip).normalized().rotation_difference(goal)
    Leg("Main", tuple(hip), tuple(foot), .240, .155, tyres=(.085,), fold=((tuple(turn.axis), math.degrees(turn.angle)),), thick=.052, share=.62, brace=((X(-4.95), .30, Z(.98)), (X(-4.54), .72, Z(.59))), way=-1, travel=.10, style="kol")
    lamps((X(-1.30), 0, Z(.60)), .075, .040)
    # Pervane, kamera, radar kubbesi, sonda ve antenler
    pusher((X(-8.12), 0, Z(1.40)), 1.15, 3, [(.18, .105, 0), (.30, .160, 0), (.55, .185, 0), (.80, .160, 0), (.95, .115, .0), (1, .05, .02)], [(0, .200), (.05, .196), (.16, .165), (.28, .10), (.37, .035), (.40, 0)], .085)
    lathe([(0, .02), (.205, .02), (.215, 0), (.205, -.03)], (X(-8.07), 0, Z(1.40)), "M_BoyaKoyu", axis=(1, 0, 0), sides=44)
    ball(-.40, .60, .235, X, Z, .80, lens=((.02, .30, .36), (.05, -.36, .40), (-.42, .28, .13), (.42, .22, .10)))
    lathe([(.085, .30), (.080, .16), (.10, .05), (.16, -.02), (.26, -.06), (.315, -.12), (.30, -.18), (.20, -.225), (0, -.24)], (X(-6.24), 0, Z(.56)), "M_BoyaParca", axis=(0, 0, 1), sides=40)
    rod((X(1.05), 0, Z(1.15)), (X(-.08), 0, Z(1.10)), .016, "M_Celik", sides=16)
    rod((X(.42), 0, Z(1.122)), (X(-.05), 0, Z(1.10)), .024, "M_BoyaParca", sides=16)
    rod((X(.50), 0, Z(1.125)), (X(.50), 0, Z(1.29)), .005, "M_Celik", sides=8)
    hull([(X(.50 + a), y, Z(1.29 + e)) for a in (-.045, .045) for y in (-.012, .012) for e in (-.004, .004)], "M_BoyaKoyu", sym=False)
    blade(X, Z, [(-5.10, 1.55), (-5.14, 1.79), (-5.33, 1.79), (-5.33, 1.55)], t=.018, look="M_BeyazBoya")
    hull([(X(x), y, Z(1.795 + e)) for x in (-5.09, -5.38) for y in (-.045, .045) for e in (0, .016)], "M_BeyazBoya", sym=False)
    lathe([(.035, 0), (.030, .05), (.05, .06), (.05, .08), (0, .09)], (X(-2.92), 0, Z(1.605)), "M_BoyaParca", axis=(0, 0, 1), sides=20)
    for y in (4.9,):  # kanat altındaki T biçimli antenler
        p = wing.point(y, X(-4.35), -1)
        hull([(p.x + a, y + b, p.z + e) for a, e in ((.06, .01), (-.09, .01), (.0, -.42), (-.12, -.42)) for b in (-.012, .012)], "M_BeyazBoya", sym=False, mirror=True)
        rod((p.x + .14, y, p.z - .425), (p.x - .24, y, p.z - .425), .010, "M_BeyazBoya", sides=10, mirror=True)
    for y in (4.0, 6.6):
        p = wing.point(y, X(-4.05), 1)
        lathe([(0, .055), (.05, .04), (.075, 0)], p, "M_BoyaParca", axis=(0, 0, 1), sides=22, mirror=True)
    for s in (1, -1):
        for q in range(6):  # motor bölmesinin ızgaraları
            a = -7.56 - .056 * q
            patch(skin, "yan", [(X(a), Z(1.27)), (X(a - .030), Z(1.27)), (X(a - .022), Z(1.42)), (X(a + .008), Z(1.42))], "M_MotorIc", s, .003)
        patch(skin, "yan", [(X(-1.36), Z(1.06)), (X(-1.36), Z(1.10)), (X(-1.62), Z(1.16)), (X(-1.62), Z(1.0))], "M_BoyaKoyu", s, .003)
        patch(skin, "yan", rect(X(-3.12), X(-2.90), Z(1.18), Z(1.32), .008), "M_BoyaKoyu", s, .003)
        whip((X(-.80), s * .42, Z(1.075)), .16, (1, s * .15, .02), .006)
        for t in (-.10, .10):
            p = wing.at(8.55)[1]
            whip((p.x + .02 + t, s * (p.y + .1), p.z), .22, (-1, s * .25, -.25), .0035)
    for bone, y in (("StoreIn", 2.2), ("StoreOut", 3.2)):
        for s, t in ((1, "_L"), (-1, "_R")):
            bones[bone + t] = ("Root", (X(-4.25), s * y, Z(1.36)))
        pylon(y, X(-3.88), X(-4.80), wing.point(y, X(-4.2), -1).z + .02, Z(1.27), w=.045, lean=.25)
        missile((X(-4.30), y, Z(1.165)), 1.0, .080, bone + "_L", seeker=True, front=(-.12, .10, .10), back=(.05, .17, .15))
    lights((X(-4.02), 8.70, Z(1.735)), (X(-7.52), 1.585, ty(1.585)), (X(-6.75), 0, Z(1.895)), (X(-3.6), 0, Z(.715)), .020)

    def side(c, s):
        rng = np.random.default_rng(5)
        roundel_(c, X(-5.95), Z(1.33), .115)
        c.text("20", X(-2.18 if s else -2.72), Z(.985), .115, NAVY, .95)
        c.text("050", X(-2.45), Z(1.01), .175, NAVY, .95)
        c.text("THS009", X(-1.98 if s else -2.92), Z(1.045), .055, NAVY, .9)
        c.text("TEHLİKE / DANGER", X(-7.40), Z(1.165), .062, RUST, .95)
        c.groove([(X(-.62), Z(1.13)), (X(-2.62), Z(1.13)), (X(-2.70), Z(1.18)), (X(-2.70), Z(1.60))], .0044, 1.3)
        for x, z in ((-1.52, 1.33), (-2.30, 1.40)):
            c.groove(rect(X(x) - .11, X(x) + .11, Z(z) - .075, Z(z) + .075, .012), .0036, 1.2, True)
            c.rivets([(X(x) - .06, Z(z)), (X(x) + .06, Z(z))], .06, .006, .6)
        panel_grid(c, (X(-7.0), X(-3.4), Z(.82), Z(1.20)), rng, (1.0, .36), (.34, .22), .55)
        c.streak(X(-7.7), Z(1.30), .7, .06, .35) if hasattr(c, "streak") else None

    def on_wing(c, k_, low):
        roundel_(c, k_ * 6.7, X(-4.18), .22)
        for y in (1.4, 2.2, 3.2, 4.2, 5.2, 6.2, 7.2, 8.0):
            le = float(np.interp(y, [.3, 1.0, 8.35], [-3.60, -3.63, -3.93]))
            c.rivets([(k_ * y, X(le - .08)), (k_ * y, X(trail(y) + .32))], .055, .0036, .3)
        for a in (.16, .42, .66):
            f = lambda y: X(lerp(float(np.interp(y, [1.0, 8.35], [-3.63, -3.93])), trail(y), a))
            c.groove([(k_ * .65, f(1.0)), (k_ * 8.3, f(8.3))], .0038, 1.0)
        c.fill([(k_ * .6, X(-3.60)), (k_ * 8.4, X(-3.91)), (k_ * 8.4, X(-4.0)), (k_ * .6, X(-3.71))], (.20, .19, .185), .65)  # buz çözücü ön kenar

    def on_tail(c, k_):
        turkish_flag(Turned(c, k_ * 1.24, k_), X(-6.93), 0, .22)
        c.fill([(k_ * .2, X(-6.44)), (k_ * 1.58, X(-6.72)), (k_ * 1.58, X(-6.79)), (k_ * .2, X(-6.52))], (.20, .19, .185), .65)
    lower = lambda P: smooth(.05, -.05, P[..., 2] - Z(1.02)) * (np.abs(P[..., 1]) < 9)
    spec = {"color": GREY, "faded": faded(GREY, 1.05), "waves": .4, "age": .42, "rough": .48, "camo": [((.415, .44, .455), (.45, .47, .485), lower)], "plumes": [((X(-7.6), s * .36, Z(1.34)), (X(-8.05), s * .26, Z(1.36)), .10, .13, .45) for s in (1, -1)], "wear": []}
    return done(X, Z, (wing, tail, None), spec, {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip}, 4096, frames=(-.95, -2.75, -3.55, -4.4, -5.2, -5.95, -6.75, -7.45), side_z=(.72, 1.60), strings=((-3.0, 1.42, -7.2, 1.44),), hatches=((-3.25, .92, .30, .20), (-5.6, .98, .30, .22), (-6.6, 1.22, .26, .20)), extra=side, on_wing=on_wing, on_stab=on_tail, width=.42, belly=(-2.5, -7.0), grid=((-2.6, -4.1, .22, .14), (-5.9, -7.0, .20, .14)))


# --- ODTÜ Taktik İHA ---
def odtu(store):
    blank((.64, .66, .655), (.45, .46, .46))
    X, Z, *_ = frame(1.10, 0)
    rows = [(-.45, .338, .702, .155, 3.2, 3.2), (-.70, .330, .725, .158, 3.6, 3.6), (-.95, .330, .735, .158, 3.8, 3.8), (-1.45, .335, .735, .158, 3.8, 3.8), (-1.66, .360, .725, .150, 3.8, 3.8)]
    o, body = solid(nose(.495, rows, .50, .55, .46), X, Z, 72, .08)
    skin = skin_of(o)
    quarter, chord = -1.10, lambda y: lerp(.706, .318, y / 2.15)
    wing = panel([(.10, quarter + .25 * chord(.10)), (2.15, quarter + .25 * chord(2.15))], [(.10, quarter - .75 * chord(.10)), (2.15, quarter - .75 * chord(2.15))], [(.10, .688), (2.15, .706)], [(.10, .155), (2.15, .14)], (.16, .5, 1.0, 1.5), X, Z, bow=.02)
    hinge = lambda y: X(quarter - .53 * chord(y))
    wing.build([move("Flap", .54, 1.20, hinge(.54), hinge(1.20), clip={"Flap_Ac": 36}), move("Aileron", 1.24, 2.06, hinge(1.24), hinge(2.06), clip={"Kumanda_Yatis": 40})], points=18, step=.2)
    # Kirişler, iki dikme ve üstlerindeki yatay yüzey
    lathe([(0, 0), (.017, -.012), (.026, -.05), (.026, -.40), (.021, -.42), (.021, -1.92), (.014, -1.95), (0, -1.952)], (X(-.93), .50, Z(.652)), "M_BoyaParca", axis=(1, 0, 0), sides=26, mirror=True)
    top = 1.095
    fin = Surface([(Z(z), (X(a), .50 - .035 * (z - .65), Z(z)), (X(b), .50 - .035 * (z - .65), Z(z)), t) for z, a, b, t in ((.605, -2.42, -2.80, .06), (.64, -2.38, -2.86, .11), (.75, -2.43, -2.885, .12), (1.05, -2.58, -2.945, .12), (top, -2.605, -2.95, .12))], "kalin", up=SIDE, mirror=True, ada=3)
    fin.build([move("Rudder", Z(.70), Z(1.02), X(-2.735), X(-2.82), clip={"Kumanda_Sapma": 50})], points=16, step=.12)
    stab = panel([(.0, -2.655), (.44, -2.655), (.485, -2.665)], [(.0, -2.935), (.485, -2.935)], [(.0, top), (.485, top)], [(.0, .12), (.485, .12)], (.2, .35), X, Z, ada=1)
    stab.build([move("Elevator", .02, .45, X(-2.845), X(-2.845), clip={"Kumanda_Yunuslama": 44})], points=16, step=.15)
    lathe([(0, .20), (.018, .185), (.030, .13), (.030, -.09), (.018, -.14), (0, -.15)], (X(-2.78), .484, Z(top)), "M_BoyaParca", axis=(1, 0, 0), sides=20, mirror=True)
    # Motor: iki silindirli, pervanesi arkada
    lathe([(0, .02), (.075, .02), (.085, -.01), (.085, -.12), (.06, -.16), (.035, -.18), (.035, -.235)], (X(-1.655), 0, Z(.555)), "M_InisTakimi", axis=(1, 0, 0), sides=26)
    for s in (1, -1):
        line = [(.034, .05)]
        for n in range(8):
            line += [(.034, .085 + .013 * n), (.055, .087 + .013 * n), (.055, .091 + .013 * n), (.034, .093 + .013 * n)]
        lathe(line + [(.046, .195), (.046, .225), (.02, .232), (0, .232)], (X(-1.745), 0, Z(.560)), "M_BoyaKoyu", axis=(0, s, 0), sides=22)
        pipe([V(X(-1.745), s * .165, Z(.53)), V(X(-1.75), s * .165, Z(.47)), V(X(-1.78), s * .13, Z(.44)), V(X(-1.86), s * .10, Z(.435))], .016, "M_EgzozMetal", sides=14)
        rod((X(-1.745), s * .23, Z(.56)), (X(-1.745), s * .258, Z(.56)), .008, "M_Celik", sides=8)
    lathe([(0, .03), (.05, .03), (.05, -.03), (0, -.03)], (X(-1.735), 0, Z(.665)), "M_BoyaKoyu", axis=(0, 0, 1), sides=20)
    pusher((X(-1.905), 0, Z(.555)), .33, 2, [(.12, .040, 0), (.25, .066, 0), (.50, .064, 0), (.75, .052, 0), (.92, .036, 0), (1, .020, .004)], [(0, .036), (.02, .036), (.05, .022), (.06, 0)], .03, (44, 16))
    # İniş takımı: karbon yay ana takım, süspansiyonlu burun çatalı
    leaf = kabuk.curve([V(X(-1.24), .06, Z(.345)), V(X(-1.245), .19, Z(.350)), V(X(-1.255), .315, Z(.305)), V(X(-1.265), .375, Z(.215)), V(X(-1.268), .392, Z(.100))], 6)
    slab([(p + V(w / 2, 0, 0), p - V(w / 2, 0, 0), .17, V(0, -d.z, d.y), 0, 1, 0) for p, w, d in ((V(p), lerp(.085, .050, i / (len(leaf) - 1)), (V(leaf[min(i + 1, len(leaf) - 1)]) - V(leaf[max(i - 1, 0)])).normalized()) for i, p in enumerate(leaf))], "M_BoyaKoyu", kind="kalin", points=12, mirror=True)
    for s, t in ((1, "_L"), (-1, "_R")):
        bones["MainWheel" + t] = ("Root", (X(-1.268), s * .425, Z(.090)))
    aircraft_tyre(X(-1.268), .425, Z(.090), .090, .046, .58, "MainWheel_L", mirror=True, out=1)
    rod((X(-1.268), .385, Z(.090)), (X(-1.268), .435, Z(.090)), .008, "M_Celik", sides=10, mirror=True)
    bones["Oleo_Nose"], bones["NoseWheel"] = ("Root", (X(-.145), 0, Z(.36))), ("Oleo_Nose", (X(-.11), 0, Z(.080)))
    MOVES["BurunTeker_Yon"] = {"Oleo_Nose": [[0.0, 0.0, 1.0], 40.0, [0, 0, 0]]}
    rod((X(-.145), 0, Z(.44)), (X(-.145), 0, Z(.265)), .019, "M_InisTakimi", sides=18, bone="Oleo_Nose")
    rod((X(-.19), 0, Z(.268)), (X(-.10), 0, Z(.268)), .014, "M_InisTakimi", sides=12, bone="Oleo_Nose")
    for y in (.036, -.036):
        hull([(X(a), y + e, Z(b)) for a, b in ((-.105, .275), (-.135, .275), (-.155, .19), (-.175, .19), (-.10, .070), (-.12, .070)) for e in (-.004, .004)], "M_InisTakimi", sym=False, bone="Oleo_Nose")
    rod((X(-.165), 0, Z(.19)), (X(-.105), 0, Z(.262)), .010, "M_Krom", sides=12, bone="Oleo_Nose")
    aircraft_tyre(X(-.11), 0, Z(.080), .080, .040, .58, "NoseWheel")
    rod((X(-.11), -.042, Z(.080)), (X(-.11), .042, Z(.080)), .007, "M_Celik", sides=10, bone="Oleo_Nose")
    ball(-.62, .275, .072, X, Z, .345, lens=((.0, .05, .52), (-.50, .30, .16)))
    rod((X(.13), .0, Z(.50)), (X(-.02), .0, Z(.498)), .005, "M_Celik", sides=10)
    blade(X, Z, [(-1.05, .73), (-1.07, .83), (-1.12, .83), (-1.135, .73)], t=.005)
    lathe([(0, .014), (.03, .010), (.036, 0)], (X(-.66), 0, float(body.top(X(-.66)))), "M_BeyazBoya", axis=(0, 0, 1), sides=22)
    for s, look in ((1, "M_KirmiziIsik"), (-1, "M_YesilIsik")):
        lathe([(0, .02), (.008, .012), (.010, 0)], (X(-1.06), s * 2.15, Z(.706)), look, axis=(1, 0, 0), sides=12)

    def side(c, s):
        x = X(-.33)
        c.fill([(x + .030 * math.cos(t), Z(.565) + .058 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)], RUST, .95)
        c.fill([(x + .009 * math.cos(t), Z(.565) + .040 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 30, endpoint=False)], (.72, .73, .72), .95)
        c.text("ODTÜ", X(-.62), Z(.565), .075, NAVY, .92)
        c.text("TAKTİK İHA", X(-1.40), Z(.42), .035, NAVY, .85)
        for x0, x1, z0, z1 in ((-.50, -.86, .40, .50), (-1.02, -1.50, .45, .58)):
            c.groove(rect(X(x1), X(x0), Z(z0), Z(z1), .012), .0024, 1.2, True)

    def on_wing(c, k_, low):
        c.groove([(k_ * .2, hinge(.2)), (k_ * .54, hinge(.54))], .0024, 1.0)
        for y in (.54, 1.22, 2.08):
            c.groove([(k_ * y, X(quarter + .18 * chord(y))), (k_ * y, hinge(y))], .0022, .9)
        if not low:
            turkish_flag(c, k_ * 1.72, X(-1.10), .095)
    spec = {"color": (.64, .66, .655), "faded": (.68, .70, .69), "waves": .15, "age": .22, "rough": .40, "camo": [], "plumes": [], "wear": []}
    out = done(X, Z, (wing, stab, fin), spec, {}, 4096, frames=(-.45, -.93, -1.52), side_z=(.34, .73), extra=side, over=lambda c: c.groove(rect(X(-.88), X(-.50), -.10, .10, .02), .0026, 1.2, True), on_wing=on_wing, width=.13, belly=(-.5, -1.6))
    return out


MODELS = {"TB2_01": tb2, "ANKA_01": anka, "ODTU_01": odtu}
