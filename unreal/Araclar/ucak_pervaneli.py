# Pervaneli küçük uçaklar ve planör: DHC-6 Twin Otter, Beech 1900D, Beechcraft Baron D55, Zlin Z 242 L, Suhoy Su-26, ASK 21, Stearman PT-17.
# Twin Otter, Baron, Zlin, Su-26 ve ASK 21 Commons'taki ölçekli üç görünüşlerden okundu. Beech 1900D ile Stearman yayımlanmış ana ölçülere (boy, açıklık, yükseklik, iz)
# oturtuldu, ara çizgileri göz kararıdır. Tablolar burun ucunda x = 0, yerde z = 0 olan eksende yazılır; kuyruk tekerlekliler düz çizilir, en sonda ana tekerleğin çevresinde yatırılır.
import ucak_nakliye as nakliye
from ucak_nakliye import transport
from ucak_yolcu import crown
from ucak_hafif import SCARLET, ROYAL, SNOW, COAL, SILVER
from ucak_buyuk import *  # noqa: F401,F403

INK, YELLOW, NAVY, GREEN = (.035, .038, .045), (.74, .36, .010), (.010, .026, .090), (.010, .080, .035)
SIDE_SEATS = ("02_Hava_Araclari/Hafif_Ucaklar/Hafif_01/Hafif_01.blend", (-1.15, -.58, .50), (1.45, .58, 2.05), (.218, 0, 1.588))
TWIN_SEATS = ("02_Hava_Araclari/Pervaneli_Yolcu_Ucaklari/Turboprop_04/Turboprop_04.blend", (1.75, -.80, .95), (3.95, .80, 2.75), (2.776, 0, 2.099))
TANDEM = ("02_Hava_Araclari/Egitim_Ucaklari/Egitim_01/Egitim_01.blend", (-1.75, -.62, 1.3), (2.12, .62, 3.3), (1.02, 0, 2.62))
FRONT = ("02_Hava_Araclari/Egitim_Ucaklari/Egitim_01/Egitim_01.blend", (.42, -.62, 1.3), (2.12, .62, 3.3), (1.02, 0, 2.62))
WOOD = [(.17, .10, 0), (.30, .14, 0), (.50, .165, 0), (.75, .150, 0), (.92, .120, 0), (.985, .08, .005), (1, .04, .01)]


# --- Ortak parçalar ---
def domed(T, X, Z, body):
    """nakliye.glazing'in kabarcık kanopi bileni: ("kubbe", yan çizgi, ...) camı gövdenin iki yanından ve tepesinden birlikte keser."""
    openings = []
    for kind, line, lim, r, side in T["panes"]:
        if kind == "kubbe":
            o = opening("yan", rounded([(X(x), Z(z)) for x, z in line], r), -3, 3, twin=False, bead=.008)
            o["reach"] = (X(min(p[0] for p in line)) - .2, X(max(p[0] for p in line)) + .2)
        elif kind == "on":
            line = [(y, Z(z)) for y, z in line] if side is None else meet(body, X, Z, line, T["panes"][side][1])
            o = opening("on", rounded(line, r), X(min(lim)), X(max(lim)), bead=.010)
            o["reach"] = (X(min(lim)) - .3, min(X(max(lim)) + .4, X(-.15)))
        else:
            o = opening("yan", rounded([(X(x), Z(z)) for x, z in line], r), *lim, bead=.010)
            o["reach"] = (X(min(p[0] for p in line)) - .3, X(max(p[0] for p in line)) + .3)
        openings.append(o)
    BODY.append(body)
    a, b = T["room"]
    shell, skin = hollow(body, openings, X(b), X(a), T.get("wall", .03), Z(T["floor"]))
    for line, z0 in T.get("holes", ()):  # açık kokpitler
        ring = rounded([(X(x), y) for x, y in line] + [(X(x), -y) for x, y in line[::-1]], .16)
        bite(shell, coloured(prism("ust", ring, Z(z0), Z(z0) + 4), "M_KokpitGri"))
        rim = drape(skin, "ust", ring, 1, .006)
        if len(rim) > 8:
            bead(rim + rim[:1], .026, "M_MatSiyah", sides=10)
    return shell, skin


def trimmed(body, gap):
    """Örnekten alınan kokpit içinin dar gövdeden taşan yüzlerini atar."""
    for o, _ in parts:
        if not o.data.name.startswith("ic"):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        lim = {}
        def out(p):
            k = round(p.x, 2)
            if k not in lim:
                lim[k] = body.at(k)[:3]
            low, high, half = lim[k]
            return p.z < low + gap or abs(p.y) > half - gap
        gone = [f for f in bm.faces if any(out(v.co) for v in f.verts)]
        print("kokpit içi: atılan yüz", len(gone), "/", len(bm.faces))
        bmesh.ops.delete(bm, geom=gone, context="FACES")
        bm.to_mesh(o.data)
        bm.free()


BODY = []


def build(T, store):
    old, nakliye.glazing = nakliye.glazing, domed
    try:
        out = transport(T, store)
    finally:
        nakliye.glazing = old
    if "trim" in T:
        trimmed(BODY[-1], T["trim"])
    if "rest" in T:  # kuyruk tekerlekli: burun yukarı yatırılır
        deg, px = T["rest"]
        X, Z, *_ = frame(T["ox"], T["oz"])
        turn = Matrix.Translation((X(px), 0, Z(0))) @ Matrix.Rotation(-math.radians(deg), 4, "Y") @ Matrix.Translation((-X(px), 0, -Z(0)))
        moves, way = out["moves"], turn.to_3x3()
        def turned(folder):
            for table in MOVES.values():
                for move_ in table.values():
                    move_[0] = [round(v, 4) for v in way @ V(move_[0])]
            moves(folder)
        out["moves"], out["tilt"] = turned, (turn, ("~",))
    return out


def wheel(name, at, r, w, tail="", rim=.52, mirror=False, out_=0, parent="Root"):
    bones[name + ("_L" if mirror else "")] = (parent, tuple(at))
    if mirror:
        bones[name + "_R"] = (parent, (at[0], -at[1], at[2]))
    aircraft_tyre(*at, r, w, rim, name + ("_L" if mirror else ""), mirror=mirror, **({"out": out_} if out_ else {}))


def pants(X, Z, x0, y, low, long, h, half, bone="Root", mirror=True):
    """Damla biçimli tekerlek kaportası."""
    rows = [(0, .40, .52, .10), (.04, .22, .68, .45), (.14, .04, .90, .86), (.30, 0, 1, 1), (.55, .02, 1, 1), (.78, .12, .92, .72), (.95, .26, .66, .30), (1, .38, .52, .10)]
    first = len(parts)
    add(Big([(X(x0 - f * long), Z(low + a * h), Z(low + b * h), half * k, Z(low + (a + b) / 2 * h), 2.4, 2.6, 0, y) for f, a, b, k in rows], 40, .08).mesh(), "M_Boya", mirror=mirror, bone=bone)
    for o, _ in parts[first:]:
        tag(o, 4)


def flat_leg(points, look="M_Boya", mirror=True, thick=.30):
    """Yassı bacak ya da dikme. points: (nokta, genişlik)."""
    d = (points[-1][0] - points[0][0]).normalized()
    up = V(0, -d.z, d.y) if abs(d.y) + abs(d.z) > .1 else V(0, 0, 1)
    slab([(p + V(w / 2, 0, 0), p - V(w / 2, 0, 0), thick, up, 0, 1, 0) for p, w in points], look, kind="kalin", points=12, mirror=mirror, ada=4)


def nose_leg(X, Z, top, low, at, r, w, thick=.036, parent="Root"):
    """Sabit burun bacağı: dikme, krom piston, makas, tekerlek çatalı."""
    a, b = V(X(top[0]), 0, Z(top[1])), V(X(low[0]), 0, Z(low[1]))
    bones["Oleo_Nose"] = ("Root", tuple(a))
    MOVES["BurunTeker_Yon"] = {"Oleo_Nose": [[0.0, 0.0, 1.0], 24.0, [0, 0, 0]]}
    rod(a, a.lerp(b, .62), thick, "M_InisTakimi", sides=18, bone="Oleo_Nose")
    rod(a.lerp(b, .5), b, .72 * thick, "M_Krom", sides=16, bone="Oleo_Nose")
    e = b.lerp(a, .28) - V(.12, 0, 0)
    for p, q in ((a.lerp(b, .55), e), (e, b)):
        rod(p, q, .012, "M_InisTakimi", sides=8, bone="Oleo_Nose")
    c = V(X(at[0]), 0, Z(at[1]))
    for s in (1, -1):
        pipe([b + V(0, 0, .02), b + V(0, s * (.5 * w + .03), -.03), c + V(0, s * (.5 * w + .03), 0)], .016, "M_InisTakimi", sides=10, bone="Oleo_Nose")
    bones["NoseWheel"] = ("Oleo_Nose", tuple(c))
    aircraft_tyre(*c, r, w, .52, "NoseWheel")


def ports(places, w, h, k=.5, look="M_KabinCam"):
    from ucak_arkajet import ports as round_ports
    return round_ports(places, w, h, k)


def upright(T, x0, half=.35):
    return lambda x, y, z: least(z - crown(T, x), half - y, x0 - x)


def within(w, paints):
    """Gövde şeritleri kanada taşmasın: yalnız orta çizgiye w'den yakın yüzeyler boyanır."""
    return [(ink, (lambda f: lambda x, y, z: least(f(x, y, z), w - y))(f)) for ink, f in paints]


def nothing(*_):
    pass


def bracing(points, r, look="M_Celik", mirror=True):
    for p, q in points:
        rod(p, q, r, look, sides=8, mirror=mirror)


# --- DHC-6 Twin Otter ---
def otter_gear(T, X, Z, wing):
    wheel("MainWheel", (X(-6.42), 1.88, Z(.405)), .405, .29, mirror=True, out_=1)
    flat_leg([(V(X(-6.30), .62, Z(1.12)), .62), (V(X(-6.38), 1.25, Z(.78)), .50), (V(X(-6.42), 1.70, Z(.46)), .30)], thick=.36)
    rod((X(-6.42), 1.62, Z(.44)), (X(-6.42), 1.88, Z(.405)), .05, "M_InisTakimi", sides=16, mirror=True)
    nose_leg(X, Z, (-1.86, 1.20), (-1.90, .80), (-1.97, .345), .345, .24, .055)


def otter_more(T, X, Z, body, skin, surfaces):
    wing = surfaces[0]
    ports([(-4.55, 2.02), *[(-5.32 - .76 * k, 2.02) for k in range(4)], (-9.62, 1.95)], .40, .36, .45)(T, X, Z, body, skin, surfaces)
    a, b = V(X(-6.15), .80, Z(1.10)), wing.point(2.98, X(-6.10), -1)
    d = (b - a).normalized()
    flat_leg([(a - d * .05, .20), (b + d * .04, .20)], thick=.34)
    for p, w in ((a, .30), (b, .26)):
        lathe([(0, .5 * w), (.28 * w, .42 * w), (.40 * w, 0), (.28 * w, -.5 * w), (0, -.62 * w)], p, "M_BoyaParca", axis=(1, 0, 0), sides=22, mirror=True)
    slab([((X(-12.2), 0, Z(1.24)), (X(-13.6), 0, Z(1.24)), .03, SIDE, 0, 1, 0), ((X(-13.1), 0, Z(1.02)), (X(-13.9), 0, Z(1.06)), .03, SIDE, 0, 1, 0)], "M_Boya", kind="kalin", points=10, ada=3)


def coast(T):
    """Twin Otter: sahil gözetleme."""
    line = lambda x: 1.62 + .55 * smooth(-9.4, -14.5, x)
    band = lambda x, z: x + .55 * (z - 1.6)
    return dict(grey=False, rough=.30, age=.34, camo=[], band=(.36, .37, .38), body=[(SCARLET, lambda x, y, z: .16 - np.abs(band(x, z) + 10.45)), (NAVY, lambda x, y, z: .055 - np.abs(band(x, z) + 10.80)), (YELLOW, lambda x, y, z: .055 - np.abs(band(x, z) + 11.0)),
                (NAVY, lambda x, y, z: least(.95 * (line(x) - .42 - z), .9)), (YELLOW, lambda x, y, z: .030 - np.abs(z - line(x) + .37)), (NAVY, lambda x, y, z: least(upright(T, -12.6)(x, y, z), z - 4.72))], engine=[(NAVY, lambda x, y, z: x + 60)], tip=[(SCARLET, lambda x, y, z: y - 9.2)],
                text=[("SAHİL GÖZETLEME", -8.35, 1.62, .27, NAVY, 1.05), ("TC-SGO", -11.6, 1.72, .24, NAVY)], fin=lambda c, X, Z: turkish_flag(c, X(-14.35), Z(4.18), .56), pod=None, wing=None)


OTTER = dict(
    ox=6.6, oz=0, paint=SNOW, count=80, wall=.035, sheet=4096,
    body=[(-.02, 1.50, 1.66, .06), (-.10, 1.42, 1.72, .20), (-.30, 1.28, 1.85, .38), (-.60, 1.18, 1.96, .48), (-1.0, 1.10, 2.05, .57), (-1.5, 1.02, 2.17, .66, 1.55, 2.4, 2.8), (-2.0, .96, 2.32, .74, 1.55, 2.6, 3.0), (-2.4, .92, 2.42, .79, 1.60, 2.8, 3.2), (-2.75, .88, 2.62, .82, 1.62, 3.0, 3.4), (-3.1, .85, 2.80, .84, 1.65, 3.2, 3.6), (-3.45, .82, 2.90, .855, 1.70, 3.4, 3.6), (-4.0, .81, 2.92, .87, 1.70, 3.6, 3.6),
          (-7.6, .81, 2.90, .87, 1.70, 3.6, 3.6), (-8.6, .82, 2.82, .87, 1.72, 3.4, 3.4), (-9.6, .92, 2.73, .79, 1.80, 3.0, 3.0), (-10.6, 1.04, 2.64, .69, 1.84, 2.8, 2.8), (-11.6, 1.17, 2.54, .55, 1.88, 2.6, 2.6), (-12.6, 1.30, 2.43, .41, 1.90, 2.4, 2.4), (-13.6, 1.44, 2.26, .27, 1.88, 2.2, 2.2), (-14.5, 1.60, 2.04, .14, 1.84, 2, 2), (-15.08, 1.74, 1.88, .05, 1.81, 2, 2)],
    middle=None, shape=(2, 2), pod=None, belly=(-3.0, -5.0, -7.0, -8.0, .81, 1.2), room=(-1.55, -4.05), floor=1.05, eye=(-2.92, 2.14), size=1.0, donor=TWIN_SEATS,
    panes=[("on", [(.030, 2.44), (.40, 2.42), (.64, 2.34), (.56, 2.74), (.030, 2.80)], (-2.1, -3.3), .04, 1), ("yan", [(-2.50, 2.06), (-2.66, 1.72), (-3.05, 1.70), (-3.05, 2.50), (-2.80, 2.50)], (.35, 1.4), .05, None), ("yan", [(-3.14, 1.98), (-3.52, 1.98), (-3.52, 2.46), (-3.14, 2.46)], (.35, 1.4), .05, None)],
    dark=[], portholes=[], hole=.3,
    wing=dict(le=[(0, -5.27), (9.5, -5.27)], te=[(0, -7.32), (9.5, -7.25)], z=[(0, 3.02), (9.5, 3.26)], thick=[(0, .155), (9.5, .15)], twist=[(0, 1.5), (9.5, 0)], qs=(.8, 2.2, 3.4, 4.2, 6, 8), bow=.02),
    moves=[("Flap", .95, 4.20, .785, .785), ("Aileron", 4.26, 9.42, .785, .785)],
    tip=[(9.5, 3.26, -5.27, -7.25, .15), (9.66, 3.265, -5.36, -7.16, .13), (9.80, 3.27, -5.52, -6.98, .10), (9.88, 3.27, -5.80, -6.60, .05)], rails=[(1.35, .66, .10, .14, .22), (3.55, .66, .10, .14, .22), (6.5, .66, .10, .12, .18), (8.9, .66, .10, .12, .18)],
    stab=dict(le=[(.05, -13.07), (3.02, -13.10), (3.16, -13.22), (3.22, -13.5)], te=[(.05, -14.58), (3.22, -14.50)], z=[(.05, 2.83), (3.22, 2.83)], thick=[(.05, .12), (3.02, .11), (3.22, .04)], qs=(1, 2)), elevator=(.22, 3.0, .56, .56),
    fin=[(1.62, -12.9, -15.02, .05), (2.10, -12.6, -15.16, .08), (2.44, -12.44, -15.24, .10), (3.5, -13.06, -15.42, .11), (5.10, -14.02, -15.70, .11), (5.36, -14.22, -15.74, .09), (5.50, -14.62, -15.74, .05)], rudder=(1.80, 5.18, -14.22, -15.02),
    engines=[dict(side="", at=(-3.62, 2.76, 2.68), r=.40, body=(.42, .36, .37, 3.0, .2), prop=(-3.52, 1.295, 3, [(.17, .13, 0), (.30, .19, 0), (.50, .22, 0), (.75, .21, 0), (.92, .18, .0), (.985, .12, .015), (1, .06, .03)]), spinner=[(.36, 0), (.35, .03), (.29, .10), (.18, .16), (.04, .20), (-.10, .215)],
                  rows=[(-3.60, 2.44, 2.86, .20), (-3.68, 2.36, 2.93, .26), (-3.85, 2.28, 2.99, .30), (-4.3, 2.24, 3.06, .33), (-5.0, 2.26, 3.12, .34), (-5.7, 2.38, 3.14, .32), (-6.2, 2.60, 3.10, .25), (-6.5, 2.80, 3.02, .12)],
                  mouth=(2.42, .16, .06, -4.2), exhaust=[((-3.92, .24, 2.72), (-4.30, .43, 2.74), .085), ((-3.92, -.24, 2.72), (-4.30, -.43, 2.74), .085)])],
    gear=otter_gear, more=otter_more, tips=(-5.55, 9.86, 3.27), tail=(-15.74, 5.2), antennas=[(-4.6, .24), (-9.1, .22)], below=[(-9.6, .16)], pitot=(-1.1, 1.62), wipers=(0,), glow=.030,
    frames=(-1.2, -2.0, -3.6, -4.8, -6.0, -7.2, -8.4, -9.6, -10.8, -12, -13.2), seams=(1.25, 1.75, 2.35), radome=-.42, gates=[], exits=[(-8.30, .98, 1.28, 1.36)], cargo=[(-1.55, 1.35, .55, .5)], air=(), livery=coast)


# --- Beech 1900D ---
def beech_more(T, X, Z, body, skin, surfaces):
    ports([(-4.86 - .752 * k, 2.36) for k in range(12)], .33, .38, .55)(T, X, Z, body, skin, surfaces)
    first = len(parts)
    slab([((X(-14.75), .42, Z(2.28)), (X(-15.75), .36, Z(2.30)), .08, V(0, 0, 1), 0, 1, 0), ((X(-15.10), 1.32, Z(2.30)), (X(-15.72), 1.32, Z(2.30)), .08, V(0, 0, 1), 0, 1, 0)], "M_Boya", kind="kalin", points=14, mirror=True, ada=1)   # gövdenin arkasındaki küçük yatay yüzey
    slab([((X(-16.05), 2.05, Z(4.36)), (X(-16.65), 2.05, Z(4.36)), .07, SIDE, 0, 1, 0), ((X(-16.35), 2.05, Z(3.72)), (X(-16.70), 2.05, Z(3.74)), .07, SIDE, 0, 1, 0)], "M_Boya", kind="kalin", points=12, mirror=True, ada=3)   # yatay kuyruğun altındaki dikmeler
    slab([((X(-12.6), .34, Z(1.66)), (X(-15.0), .20, Z(2.0)), .04, V(0, .8, .6), 0, 1, 0), ((X(-13.5), .58, Z(1.26)), (X(-14.9), .44, Z(1.50)), .04, V(0, .8, .6), 0, 1, 0)], "M_Boya", kind="kalin", points=12, mirror=True, ada=3)
    for o, _ in parts[first:]:
        o.data.update()


def shuttle(T):
    """Beech 1900D: bölgesel hat."""
    line = lambda x: 1.98 - .12 * smooth(-3, 0, x) + .85 * smooth(-11, -16, x)
    fin = upright(T, -13.2)
    return dict(grey=False, rough=.26, age=.26, camo=[], band=(.38, .39, .40), body=[(GREEN, lambda x, y, z: .10 - np.abs(z - line(x))), (YELLOW, lambda x, y, z: .030 - np.abs(z - line(x) - .17)), (GREEN, lambda x, y, z: least(fin(x, y, z), 4.10 - z)), (YELLOW, lambda x, y, z: least(fin(x, y, z), .05 - np.abs(z - 4.18)))],
                engine=[(GREEN, lambda x, y, z: x + 60)], tip=[(GREEN, lambda x, y, z: z - 2.02)], text=[("BOZKIR", -10.9, 1.52, .32, GREEN, 1.12), ("TC-BZK", -12.75, 2.70, .20, INK)], flag=(-11.9, 2.74, .17), fin=None, pod=None, wing=None)


BEECH = dict(
    ox=8.0, oz=0, paint=SNOW, count=84, wall=.035, sheet=4096,
    body=[(-.02, 1.66, 1.80, .06), (-.10, 1.58, 1.88, .17), (-.30, 1.47, 2.01, .30), (-.60, 1.38, 2.13, .42), (-1.0, 1.29, 2.24, .53), (-1.5, 1.21, 2.36, .63), (-2.0, 1.15, 2.50, .70), (-2.35, 1.12, 2.72, .735), (-2.7, 1.09, 2.94, .76), (-3.1, 1.07, 3.08, .78), (-3.6, 1.06, 3.15, .80), (-4.2, 1.05, 3.17, .81), (-12.0, 1.05, 3.17, .81),
          (-12.8, 1.14, 3.16, .78), (-13.6, 1.34, 3.12, .69), (-14.4, 1.60, 3.05, .58), (-15.2, 1.88, 2.96, .44), (-16.0, 2.16, 2.84, .28), (-16.5, 2.34, 2.74, .15), (-16.75, 2.44, 2.62, .06)],
    middle=2.0, shape=(2, 2.2), pinch=(1.75, -2.4),
    pod=[(-6.2, 1.10, 1.35, .55), (-6.6, .99, 1.52, .86), (-7.2, .93, 1.58, .96), (-8.8, .93, 1.58, .96), (-9.6, 1.0, 1.50, .88), (-10.2, 1.10, 1.36, .55)], pod_shape=(2.4, 3.6),
    belly=(-6.4, -7.2, -8.8, -9.9, .93, 1.58), room=(-1.75, -4.10), floor=1.48, eye=(-2.98, 2.56), size=.94, donor=TWIN_SEATS,
    panes=[("on", [(.028, 2.44), (.36, 2.42), (.58, 2.38), (.47, 2.76), (.028, 2.82)], (-1.8, -2.75), .04, 1), ("yan", [(-2.22, 2.34), (-2.72, 2.34), (-2.80, 2.80), (-2.60, 2.80)], (.3, 1.2), .035, None), ("yan", [(-2.80, 2.34), (-3.22, 2.38), (-3.24, 2.68), (-3.12, 2.80), (-2.88, 2.80)], (.3, 1.2), .04, None)],
    dark=[], portholes=[], hole=.3,
    wing=dict(le=[(.7, -6.42), (2.6, -6.68), (8.30, -7.78)], te=[(.7, -9.02), (2.6, -8.98), (8.30, -8.86)], z=[(.7, 1.26), (2.6, 1.42), (8.30, 1.98)], thick=[(.7, .17), (8.30, .12)], twist=[(.7, 2), (8.30, -1)], qs=(1.4, 2.1, 3.1, 5, 6.8), bow=.015),
    moves=[("Flap1", .98, 2.18, .79, .785), ("Flap2", 3.05, 5.55, .775, .765), ("Aileron", 5.62, 8.22, .765, .76)],
    tip=[(8.30, 1.98, -7.78, -8.86, .12), (8.48, 2.02, -7.94, -8.90, .11), (8.62, 2.14, -8.14, -8.96, .105), (8.72, 2.36, -8.36, -9.04, .10), (8.80, 2.68, -8.62, -9.16, .09), (8.83, 2.84, -8.80, -9.20, .05)], rails=[(3.6, .62, .10, .11, .17), (5.0, .62, .10, .10, .16)],
    stab=dict(le=[(.04, -15.55), (2.62, -16.20), (2.76, -16.32), (2.82, -16.52)], te=[(.04, -17.25), (2.82, -17.10)], z=[(.04, 4.46), (2.82, 4.46)], thick=[(.04, .11), (2.62, .10), (2.82, .04)], qs=(.9, 1.8)), elevator=(.20, 2.60, .62, .62),
    fin=[(2.60, -11.9, -16.45, .012), (2.95, -12.6, -16.55, .022), (3.20, -13.3, -16.62, .040), (3.40, -13.9, -16.68, .070), (3.62, -14.25, -16.74, .10), (4.05, -14.72, -16.86, .115), (4.40, -15.12, -16.96, .11)], rudder=(2.80, 4.30, -15.88, -16.42),
    bullet=[(-14.98, 4.42, 4.48, .025), (-15.10, 4.34, 4.56, .075), (-15.4, 4.29, 4.63, .11), (-16.0, 4.30, 4.66, .12), (-16.8, 4.36, 4.62, .09), (-17.4, 4.42, 4.56, .045), (-17.62, 4.46, 4.52, .02)],
    engines=[dict(side="", at=(-4.62, 2.62, 1.86), r=.40, body=(.50, .38, .42, 5.0, .2), prop=(-4.45, 1.39, 4, [(.17, .17, 0), (.30, .24, 0), (.50, .28, 0), (.75, .26, .01), (.90, .21, .03), (.98, .13, .07), (1, .05, .10)]), spinner=[(.52, 0), (.50, .04), (.42, .12), (.26, .20), (.08, .25), (-.10, .265)],
                  rows=[(-4.60, 1.58, 2.11, .26), (-4.68, 1.46, 2.17, .32), (-4.90, 1.36, 2.22, .37), (-5.4, 1.32, 2.25, .41), (-6.2, 1.32, 2.24, .43), (-7.2, 1.28, 2.16, .43), (-8.2, 1.26, 2.02, .40), (-9.0, 1.30, 1.86, .32), (-9.6, 1.40, 1.70, .18), (-9.85, 1.50, 1.60, .06)],
                  mouth=(1.50, .20, .075, -5.3), exhaust=[((-5.00, .26, 1.92), (-5.55, .52, 1.98), .105), ((-5.00, -.26, 1.92), (-5.55, -.52, 1.98), .105)])],
    nose=dict(h=(-1.62, 1.35), k=-1.58, r=.245, w=.19, ty=(0,), thick=.055, well=(-1.40, -3.0, .20), top=1.62, fold=-92, doors=[("NoseDoor", -1.40, -3.0, "acik")], brace=((-2.2, 1.32), (-1.60, .82))),
    main=[dict(name="Main", h=(-7.05, 2.62, 1.46), k=(-7.20, 2.62), r=.31, w=.22, ty=(-.165, .165), thick=.070, fold=((AHEAD, -86),), brace=((-7.9, 2.62, 1.40), (-7.15, 2.62, .84)))],
    more=beech_more, lamp=(-1.60, .92), tips=(-8.05, 8.66, 2.22), tail=(-17.64, 4.49), antennas=[(-4.6, .20), (-10.6, .20)], below=[(-4.4, .15), (-11.4, .16)], pitot=(-1.0, 1.60), wipers=(0,), glow=.030,
    frames=(-1.0, -2.1, -4.3, -5.8, -7.3, -8.8, -10.3, -11.8, -13.2, -14.6, -15.9), seams=(1.45, 1.95, 2.80), radome=-.72, gates=[], exits=[(-4.42, 1.48, .66, 1.38), (-12.35, 1.52, 1.16, 1.40)], cargo=[], air=(), livery=shuttle)


# --- Beechcraft Baron D55 ---
def baron_more(T, X, Z, body, skin, surfaces):
    for s in (1, -1):  # kaportanın altındaki egzoz uçları
        for x in (-2.10, -2.38):
            rod((X(x), 1.75 + s * .22, Z(.86)), (X(x - .18), 1.75 + s * .26, Z(.76)), .032, "M_EgzozMetal", sides=16, mirror=True)
    rod((X(-3.85), .02, Z(.70)), (X(-3.90), .02, Z(.42)), .018, "M_Celik", sides=10)   # basamak
    box(X(-4.0), X(-3.82), -.06, .12, Z(.40), Z(.42), "M_MatSiyah")


def ranger(T):
    """Baron: beyaz-lacivert, kırmızı ince çizgi."""
    line = lambda x: 1.14 + .14 * smooth(-3, -.2, x) * -1 + .34 * smooth(-4.6, -8, x)
    fin = upright(T, -6.7, .25)
    slope = lambda x, z: beyond((-7.0, 2.0), (-8.6, 2.7), x, z)
    return dict(grey=False, rough=.25, age=.28, camo=[], band=(.40, .41, .42), body=within(.62, [(NAVY, lambda x, y, z: .95 * (line(x) - z)), (SCARLET, lambda x, y, z: .022 - np.abs(z - line(x) - .075)), (NAVY, lambda x, y, z: least(fin(x, y, z), slope(x, z))), (SCARLET, lambda x, y, z: least(fin(x, y, z), .03 - np.abs(slope(x, z) + .10)))]),
                engine=[(NAVY, lambda x, y, z: .95 * (1.02 - z))], tip=[(NAVY, lambda x, y, z: y - 5.3)], text=[("TC-BRN", -5.65, 1.52, .21, NAVY)], fin=lambda c, X, Z: turkish_flag(c, X(-7.95), Z(2.68), .24), pod=None, wing=None)


BARON = dict(
    ox=3.0, oz=0, paint=SNOW, count=80, wall=.022, sheet=4096,
    body=[(-.015, 1.05, 1.17, .05), (-.05, 1.01, 1.21, .12), (-.15, .95, 1.27, .19), (-.30, .89, 1.34, .26), (-.60, .81, 1.44, .35), (-1.0, .74, 1.53, .43, 1.10, 2.2, 2.4), (-1.5, .67, 1.61, .50, 1.10, 2.4, 2.8), (-2.0, .64, 1.67, .54, 1.10, 2.6, 3.2), (-2.25, .635, 1.76, .555, 1.12, 2.7, 3.4), (-2.45, .63, 1.93, .565, 1.14, 2.7, 3.4), (-2.65, .63, 2.06, .575, 1.16, 2.7, 3.4), (-2.9, .64, 2.13, .58, 1.18, 2.7, 3.4),
          (-3.3, .65, 2.13, .58, 1.18, 2.7, 3.4), (-3.7, .67, 2.10, .565, 1.18, 2.7, 3.4), (-4.2, .71, 2.05, .53, 1.20, 2.6, 3.2), (-4.7, .77, 1.99, .485, 1.24, 2.5, 3.0), (-5.3, .86, 1.91, .41, 1.30, 2.4, 2.8), (-6.0, .97, 1.82, .31, 1.36, 2.3, 2.5), (-6.7, 1.08, 1.74, .22, 1.40, 2.2, 2.3), (-7.4, 1.19, 1.66, .13, 1.43, 2, 2), (-8.0, 1.36, 1.60, .06, 1.48, 2, 2), (-8.28, 1.48, 1.57, .025, 1.52, 2, 2)],
    middle=None, shape=(2, 2), pod=None, belly=(-1.5, -2.6, -3.4, -4.4, .63, .75), room=(-1.70, -4.95), floor=.80, eye=(-2.98, 1.78), size=.96, donor=SIDE_SEATS,
    panes=[("on", [(.010, 1.74), (.32, 1.73), (.48, 1.70), (.40, 2.00), (.010, 2.06)], (-1.9, -2.85), .035, 1), ("yan", [(-2.42, 1.62), (-3.34, 1.58), (-3.34, 2.00), (-2.86, 2.02), (-2.66, 1.94)], (.25, 1.1), .06, None), ("yan", [(-3.44, 1.57), (-3.98, 1.57), (-3.98, 1.98), (-3.44, 2.00)], (.25, 1.1), .06, None), ("yan", [(-4.10, 1.57), (-4.78, 1.57), (-4.96, 1.78), (-4.90, 1.84), (-4.10, 1.95)], (.2, 1.1), .06, None)],
    dark=[], portholes=[], hole=.3,
    wing=dict(le=[(.45, -2.17), (1.25, -2.40), (5.62, -2.61)], te=[(.45, -4.50), (1.25, -4.38), (2.75, -4.16), (5.62, -3.60)], z=[(.45, .74), (5.62, 1.31)], thick=[(.45, .165), (5.62, .12)], twist=[(.45, 2.5), (5.62, 0)], qs=(.8, 2.2, 2.85, 4, 4.8), bow=.016),
    moves=[("Flap", .66, 2.70, -4.05, -3.80), ("Aileron", 2.80, 4.78, -3.74, -3.44)],
    tip=[(5.62, 1.31, -2.61, -3.60, .12), (5.70, 1.33, -2.65, -3.60, .10), (5.76, 1.36, -2.74, -3.58, .06)], rails=[],
    stab=dict(le=[(.05, -6.93), (2.10, -7.20), (2.24, -7.30), (2.30, -7.50)], te=[(.05, -8.10), (.30, -8.20), (2.18, -8.08), (2.30, -7.90)], z=[(.05, 1.57), (2.30, 1.57)], thick=[(.05, .105), (2.10, .10), (2.30, .03)], qs=(.8, 1.5)), elevator=(.22, 2.10, -7.76, -7.76),
    fin=[(1.55, -6.6, -8.30, .05), (1.72, -4.7, -8.36, .022), (1.86, -4.6, -8.41, .014), (1.97, -6.30, -8.44, .022), (2.06, -6.84, -8.46, .055), (2.24, -7.05, -8.52, .085), (3.10, -7.82, -8.77, .09), (3.22, -7.93, -8.81, .07), (3.27, -8.10, -8.82, .03)], rudder=(1.66, 3.08, -7.67, -8.16),
    engines=[dict(side="", at=(-1.30, 1.75, 1.13), r=.35, body=(.33, .32, .44, 2.2, .2), prop=(-1.18, .99, 2, WOOD), spinner=[(.25, 0), (.24, .02), (.18, .08), (.09, .12), (-.02, .145), (-.10, .15)],
                  rows=[(-1.29, .92, 1.36, .37), (-1.33, .85, 1.41, .425), (-1.45, .81, 1.44, .45), (-1.9, .79, 1.46, .455), (-2.4, .78, 1.46, .455), (-2.9, .82, 1.40, .42), (-3.4, .90, 1.28, .32), (-3.75, .98, 1.17, .18), (-3.88, 1.04, 1.10, .06)],
                  mouth=(1.21, .30, .055, -1.7), exhaust=[])],
    nose=dict(h=(-1.02, .92), k=-1.00, r=.205, w=.145, ty=(0,), thick=.040, well=(-.90, -2.02, .15), top=1.0, fold=-92, doors=[("NoseDoor", -.90, -2.02, "acik")], brace=((-1.5, .88), (-1.02, .52))),
    main=[dict(name="Main", h=(-3.05, 1.36, .82), k=(-3.12, 1.43), r=.262, w=.19, ty=(0,), thick=.050, fold=((AHEAD, -86),), brace=((-3.05, .72, .72), (-3.08, 1.38, .54)), slot=(.62, 1.50, -2.90, -3.42), plate=(.17, .22, .52), style="kol")],
    more=baron_more, lamp=(-1.02, .58), tips=(-2.85, 5.78, 1.35), glow=.024, flash=((3.0 - 8.45, 0, 3.285), (3.0 - 4.1, 0, .69)), tail=(-8.82, 3.05), antennas=[(-3.35, .10), (-5.2, .16)], below=[(-4.8, .12)], pitot=(None, 0), wipers=(),
    frames=(-1.0, -1.7, -2.2, -3.4, -4.05, -5.0, -5.8, -6.6, -7.4), seams=(1.0, 1.46), radome=-.42, gates=[], exits=[(-3.0, .78, .90, 1.10), (-4.42, .92, .62, .55)], cargo=[(-1.05, 1.02, .60, .42)], air=(), livery=ranger)


# --- Zlin Z 242 L ---
def single(at, r, n, rows, spinner, tip=.09, twist=(48, 16)):
    def motor(T, X, Z):
        propeller((X(at[0]), 0, Z(at[1])), r, n, rows, spinner, tip=tip, twist=twist)
    return motor


def zlin_gear(T, X, Z, wing):
    wheel("MainWheel", (X(-2.44), 1.20, Z(.20)), .20, .145, mirror=True, out_=1)
    pants(X, Z, -1.96, 1.20, .115, 1.08, .35, .115)
    flat_leg([(V(X(-2.36), .46, Z(.76)), .16), (V(X(-2.40), .84, Z(.62)), .13), (V(X(-2.44), 1.13, Z(.34)), .10)])
    nose_leg(X, Z, (-.92, .86), (-.78, .44), (-.73, .175), .175, .125, .034)
    pants(X, Z, -.38, 0, .115, .74, .27, .10, "Oleo_Nose", False)


def zlin_more(T, X, Z, body, skin, surfaces):
    for x in (-2.86,):  # kanopinin orta çerçevesi
        ring = body.section(X(x))
        ring = [V(X(x), y, z) for y, z in ring if z > Z(1.40)]
        ring.sort(key=lambda p: math.atan2(p.z - Z(1.40), p.y))
        bead(ring, .016, "M_BoyaKoyu", sides=8)
    for s in (1, -1):
        patch(skin, "on", rounded([(s * .12, Z(1.16)), (s * .30, Z(1.18)), (s * .30, Z(1.34)), (s * .14, Z(1.38))][::s], .03), "M_MotorIc", 1, .006)
    patch(skin, "on", rounded([(-.16, Z(.98)), (.16, Z(.98)), (.13, Z(1.09)), (-.13, Z(1.09))], .03), "M_MotorIc", 1, .006)
    rod((X(-1.02), .20, Z(.80)), (X(-1.20), .22, Z(.60)), .028, "M_EgzozMetal", sides=16)


def school(T):
    """Zlin: uçuş okulu, sarı-lacivert."""
    line = lambda x: 1.16 + .22 * smooth(-3.4, -6.2, x)
    fin = upright(T, -5.2, .2)
    return dict(grey=False, rough=.27, age=.30, camo=[], band=(.44, .30, .03), body=within(.68, [(NAVY, lambda x, y, z: .95 * (line(x) - z)), (SNOW, lambda x, y, z: .028 - np.abs(z - line(x) - .02)), (NAVY, lambda x, y, z: least(fin(x, y, z), z - 2.42)), (SNOW, lambda x, y, z: least(fin(x, y, z), .025 - np.abs(z - 2.40)))]),
                tip=[(NAVY, lambda x, y, z: y - 3.75)], text=[("TC-ZLN", -4.72, 1.44, .20, NAVY), ("UÇUŞ OKULU", -4.70, 1.12, .095, SNOW, 1.1)], fin=lambda c, X, Z: turkish_flag(c, X(-6.25), Z(2.12), .20), pod=None, wing=None)


ZLIN = dict(
    ox=2.3, oz=0, paint=YELLOW, count=80, wall=.022, sheet=4096,
    body=[(-.40, 1.02, 1.50, .34, 1.28, 2.6, 2.6), (-.43, .97, 1.54, .42, 1.26, 2.8, 2.8), (-.50, .91, 1.56, .465, 1.24, 3, 3), (-.62, .85, 1.575, .495, 1.22, 3, 3), (-.9, .77, 1.60, .54, 1.20, 3, 3), (-1.2, .715, 1.62, .58, 1.18, 3, 3), (-1.5, .69, 1.635, .615, 1.18, 2.9, 3), (-1.75, .68, 1.76, .64, 1.20, 2.5, 3), (-2.0, .67, 1.88, .652, 1.20, 2.4, 3), (-2.3, .67, 1.96, .656, 1.20, 2.4, 3), (-2.6, .68, 1.99, .652, 1.20, 2.4, 3), (-2.9, .70, 1.98, .642, 1.20, 2.4, 3),
          (-3.2, .73, 1.94, .62, 1.20, 2.4, 3), (-3.5, .76, 1.87, .585, 1.20, 2.4, 3), (-4.0, .82, 1.80, .53, 1.22, 2.4, 2.9), (-4.5, .89, 1.74, .465, 1.26, 2.4, 2.8), (-5.0, .96, 1.67, .40, 1.30, 2.3, 2.6), (-5.5, 1.02, 1.60, .33, 1.32, 2.2, 2.4), (-6.0, 1.09, 1.53, .25, 1.34, 2.1, 2.2), (-6.4, 1.17, 1.48, .17, 1.35, 2, 2), (-6.65, 1.26, 1.41, .09, 1.34, 2, 2), (-6.72, 1.31, 1.37, .04, 1.34, 2, 2)],
    middle=None, shape=(2, 2), flat=True, pod=None, belly=(-1.2, -1.8, -2.6, -3.4, .67, .8), room=(-1.38, -3.52), floor=.80, eye=(-2.42, 1.66), size=.94, donor=SIDE_SEATS,
    panes=[("kubbe", [(-1.56, 1.40), (-2.4, 1.355), (-3.40, 1.42), (-3.44, 1.86), (-3.38, 3.0), (-1.50, 3.0), (-1.52, 1.62)], None, .05, None)],
    dark=[], portholes=[], hole=.3,
    wing=dict(le=[(.55, -1.40), (1.17, -1.765), (4.10, -1.765)], te=[(.55, -3.26), (4.10, -3.23)], z=[(.55, .80), (4.10, 1.21)], thick=[(.55, .165), (4.10, .15)], twist=[(.55, 1.5), (4.10, 0)], qs=(.8, 1.8, 2.3, 3.2), bow=.018),
    moves=[("Flap", .70, 2.26, -2.91, -2.91), ("Aileron", 2.30, 3.84, -2.91, -2.91)],
    tip=[(4.10, 1.21, -1.765, -3.23, .15), (4.32, 1.235, -1.80, -3.23, .135), (4.48, 1.255, -1.92, -3.23, .11), (4.60, 1.27, -2.14, -3.23, .08), (4.67, 1.275, -2.55, -3.23, .035)], rails=[],
    stab=dict(le=[(.05, -6.01), (1.30, -6.02), (1.48, -6.10), (1.60, -6.26), (1.66, -6.50)], te=[(.05, -6.83), (1.66, -6.83)], z=[(.05, 1.46), (1.66, 1.46)], thick=[(.05, .11), (1.30, .10), (1.66, .03)], qs=(.5, .9)), elevator=(.16, 1.30, -6.47, -6.47),
    fin=[(1.45, -5.9, -6.62, .06), (1.60, -4.6, -6.65, .025), (1.78, -4.4, -6.68, .014), (1.86, -5.50, -6.70, .03), (1.95, -5.62, -6.71, .075), (2.85, -6.08, -6.83, .09), (2.98, -6.15, -6.84, .06), (3.02, -6.22, -6.84, .03)], rudder=(1.52, 2.80, -6.04, -6.34),
    engines=[dict(side="", at=(-.45, 0, 1.33), r=.2, body=(.2, .2, .2, .3, .2), prop=1, exhaust=[((-1.0, .20, .70), (-1.8, .22, .60), .03)])],
    motor=single((-.31, 1.33), .93, 3, WOOD, [(.31, 0), (.30, .025), (.24, .085), (.13, .135), (0, .165), (-.09, .175)]), gear=zlin_gear, more=zlin_more,
    tips=(-2.2, 4.62, 1.26), glow=.022, flash=((2.3 - 6.5, 0, 3.02), None), tail=(-6.72, 1.35), antennas=[(-4.0, .16)], below=[(-3.4, .10)], pitot=(None, 0), wipers=(),
    frames=(-1.02, -1.45, -3.55, -4.2, -4.85, -5.5, -6.1), seams=(1.02, 1.36), radome=-.58, gates=[], exits=[], cargo=[], air=(), livery=school)


# --- Suhoy Su-26 ---
def radial(X, Z, x, z, r, n, inner, blades_look="M_MatSiyah"):
    """Yıldız motorun ağzı: göbek, silindirler, önlerindeki ayarlı kanatçıklar."""
    lathe([(0, .06), (.42 * inner, .05), (.50 * inner, 0), (.50 * inner, -.16), (0, -.16)], (X(x), 0, Z(z)), "M_MotorGri" if "M_MotorGri" in bpy.data.materials else "M_Celik", axis=(1, 0, 0), sides=28)
    for k in range(n):
        a = 2 * math.pi * k / n + math.pi / 2
        d = V(0, math.cos(a), math.sin(a))
        c = V(X(x - .10), 0, Z(z))
        for i in range(7):  # soğutma dilimleri
            q = lerp(.48, .97, i / 6)
            lathe([(0, .008), (.17 * r, .008), (.17 * r, -.008), (0, -.008)], c + d * (q * r), "M_MatSiyah" if i % 2 else "M_Celik", axis=d, sides=14)
        rod(c + d * (.45 * r) + V(.06, 0, 0), c + d * (.92 * r) + V(.06, .02, 0), .012, "M_Celik", sides=8)


def sukhoi_motor(T, X, Z):
    single((-.26, 1.55), 1.13, 3, [(.16, .11, 0), (.30, .16, 0), (.50, .195, 0), (.75, .19, 0), (.92, .155, 0), (.985, .10, .01), (1, .05, .02)], [(.26, 0), (.25, .03), (.19, .095), (.09, .15), (-.02, .175), (-.12, .182)], .12)(T, X, Z)
    lathe([(.19, .02), (.20, 0), (.20, -.16), (.17, -.16)], (X(-.39), 0, Z(1.555)), "M_BoyaKoyu", axis=(1, 0, 0), sides=32)
    for k in range(30):  # ağızdaki ayarlı panjur
        turn = Matrix.Translation((X(-.60), 0, Z(1.555))) @ Matrix.Rotation(2 * math.pi * k / 30, 4, "X") @ Matrix.Rotation(.45, 4, "Y")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, .275, 0)) @ Matrix.Diagonal((.060, .19, .006, 1)))
        add(bm, "M_BoyaKoyu", move=turn)


def spring_gear(main, tail, span=.45):
    """Kuyruk tekerlekli takım. main: (x, y, r, w, üst x, üst z), tail: (x, z, r, bağlantı x, z)."""
    def gear(T, X, Z, wing):
        x, y, r, w, tx, tz = main
        wheel("MainWheel", (X(x), y, Z(r)), r, w, mirror=True, out_=1)
        line = kabuk.curve([V(X(tx), .20, Z(tz)), V(X(lerp(tx, x, .35)), .50, Z(lerp(tz, r, .22))), V(X(lerp(tx, x, .75)), .80, Z(lerp(tz, r, .60))), V(X(x), y - .13, Z(r + .02))], 6)
        flat_leg([(p, lerp(.15, .075, k / (len(line) - 1))) for k, p in enumerate(line)], "M_InisTakimi" if T is SU26 else "M_Boya", thick=.28)
        rod((X(x), y - .18, Z(r)), (X(x), y, Z(r)), .024, "M_InisTakimi", sides=12, mirror=True)
        x, z, r, bx, bz = tail
        bones["TailWheel"] = ("Root", (X(x), 0, Z(z)))
        aircraft_tyre(X(x), 0, Z(z), r, .75 * r, .5, "TailWheel")
        for s in (1, -1):
            pipe([V(X(bx), s * .02, Z(bz)), V(X(lerp(bx, x, .7)), s * .055, Z(lerp(bz, z, .55))), V(X(x), s * .055, Z(z))], .013, "M_InisTakimi", sides=10)
    return gear


def sukhoi_more(T, X, Z, body, skin, surfaces):
    for s in (1, -1):  # kaportanın yan ızgaraları
        for z in (1.76, 1.55, 1.34):
            for k in range(6):
                patch(skin, "yan", rounded_box(X(-1.215 + .024 * k - .06), Z(z), .007, .070), "M_MotorIc", s, .004)
    a, b, _ = surfaces[0].at(2.6)
    for s in (1, -1):  # kanat altındaki nişangâhlar
        pass
    pipe([V(X(-1.25), .30, Z(1.12)), V(X(-1.32), .36, Z(1.05)), V(X(-1.52), .38, Z(1.02))], .045, "M_EgzozMetal", sides=18, mirror=True)
    rod((X(-1.35), 2.25, Z(1.42)), (X(-1.95), 2.25, Z(1.42)), .012, "M_Celik", sides=10)


def aerobat(T):
    """Su-26: kırmızı-beyaz-siyah gösteri boyası."""
    fan = lambda x, z, k: beyond((-1.0 - k, .8), (-5.2 - k, 2.6), x, z)
    fin = upright(T, -5.3, .2)
    rays = lambda k: (lambda x, y, z: least(.10 - np.abs(x + 1.72 + .245 * (y - .5) - k * .36 * (y - .2) / 3.4), y - .75))
    return dict(grey=False, rough=.20, age=.22, camo=[], band=(.30, .02, .02), body=within(.50, [(SNOW, lambda x, y, z: least(fan(x, z, .3), .3 - fan(x, z, .3), -1.35 - x)), (COAL, lambda x, y, z: least(fan(x, z, 1.05), .16 - fan(x, z, 1.05), -1.35 - x)), (SNOW, lambda x, y, z: least(fan(x, z, 1.75), .10 - fan(x, z, 1.75), -1.35 - x)), (SNOW, lambda x, y, z: least(fin(x, y, z), .09 - np.abs(z - 2.62))), (COAL, lambda x, y, z: least(fin(x, y, z), .05 - np.abs(z - 2.42)))]),
                tip=[], text=[("TC-SUH", -4.62, 1.66, .20, SNOW)], fin=lambda c, X, Z: turkish_flag(c, X(-6.30), Z(2.22), .20), pod=None, wing=lambda c, k, lower, X: [c.fill([(k * .75, X(-1.95 - .30 * i)), (k * 3.66, X(-1.90 - .30 * i)), (k * 3.66, X(-2.02 - .30 * i)), (k * .75, X(-2.13 - .30 * i))], (SNOW, COAL, SNOW)[i], .97) for i in range(3)])


SU26 = dict(
    trim=.028,
    ox=1.9, oz=0, paint=SCARLET, count=80, wall=.022, sheet=4096, rest=(13.1, -1.72),
    body=[(-.525, 1.17, 1.94, .385, 1.555, 2, 2), (-.545, 1.145, 1.965, .41, 1.555, 2, 2), (-.60, 1.115, 1.995, .44, 1.555, 2, 2), (-.70, 1.09, 2.025, .465, 1.555, 2, 2), (-.90, 1.075, 2.04, .48, 1.555, 2, 2), (-1.6, 1.08, 2.04, .48, 1.555, 2.1, 2.1), (-2.0, 1.10, 2.04, .48, 1.555, 2.2, 2.3), (-2.42, 1.13, 2.045, .478, 1.555, 2.2, 2.4), (-2.6, 1.145, 2.10, .47, 1.56, 2.0, 2.4), (-2.9, 1.17, 2.18, .455, 1.57, 2, 2.4), (-3.2, 1.19, 2.27, .44, 1.58, 2, 2.4), (-3.5, 1.21, 2.335, .42, 1.60, 2, 2.4), (-3.75, 1.23, 2.33, .395, 1.62, 2, 2.4),
          (-4.05, 1.255, 2.26, .36, 1.64, 2, 2.3), (-4.4, 1.28, 2.215, .31, 1.66, 2, 2.2), (-4.8, 1.31, 2.165, .245, 1.68, 2, 2.1), (-5.2, 1.34, 2.12, .185, 1.70, 2, 2), (-5.6, 1.375, 2.09, .13, 1.72, 2, 2), (-5.95, 1.405, 2.07, .085, 1.72, 2, 2), (-6.10, 1.43, 2.06, .05, 1.72, 2, 2)],
    middle=None, shape=(2, 2), flat=True, pod=None, mouths=[([(.345 * math.cos(a), 1.555 + .345 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 49)[:-1]], (-.68, -.2), False)],
    belly=(-1.2, -1.8, -2.6, -3.4, 1.1, 1.2), room=(-2.30, -4.18), floor=1.24, eye=(-3.42, 2.10), size=.80, donor=FRONT,
    panes=[("kubbe", [(-2.50, 1.925), (-3.98, 1.925), (-4.10, 2.14), (-4.18, 3.0), (-2.40, 3.0), (-2.44, 2.02)], None, .03, None)], dark=[], portholes=[], hole=.3,
    wing=dict(le=[(.40, -1.625), (3.56, -1.83)], te=[(.40, -3.52), (3.56, -2.92)], z=[(.40, 1.42), (3.56, 1.42)], thick=[(.40, .165), (3.56, .125)], twist=[(.40, 0), (3.56, 0)], qs=(1.15, 2.4), bow=0),
    moves=[("Aileron", 1.17, 3.52, -2.92, -2.47)], tip=[(3.56, 1.42, -1.83, -2.92, .125), (3.66, 1.42, -1.87, -2.90, .10), (3.72, 1.42, -2.0, -2.86, .05)], rails=[],
    stab=dict(le=[(.05, -5.45), (1.26, -5.58), (1.34, -5.62), (1.39, -5.72)], te=[(.05, -6.38), (.16, -6.48), (1.39, -6.31)], z=[(.05, 1.99), (1.39, 1.99)], thick=[(.05, .12), (1.26, .11), (1.39, .05)], qs=(.6, .9)), elevator=(.14, 1.34, -5.94, -5.94),
    fin=[(1.44, -5.9, -6.75, .06), (1.56, -5.7, -6.82, .08), (2.10, -5.50, -6.68, .10), (2.80, -5.88, -6.50, .11), (2.90, -5.95, -6.47, .09), (2.95, -6.05, -6.42, .05)], rudder=(1.50, 2.62, -6.14, -6.14),
    engines=[dict(side="", at=(-.55, 0, 1.555), r=.2, body=(.2, .2, .2, .3, .2), prop=1, exhaust=[((-1.4, .38, 1.02), (-1.9, .38, 1.0), .05)])], motor=sukhoi_motor,
    more=sukhoi_more, tips=(-2.1, 3.70, 1.42), glow=.018, flash=(None, None), tail=(-6.82, 1.58), antennas=[], below=[], pitot=(None, 0), wipers=(),
    frames=(-.93, -1.82, -4.2, -5.35), seams=(1.40, 1.86), radome=-.91, gates=[], exits=[], cargo=[], air=(), livery=aerobat)
SU26["gear"] = spring_gear((-1.72, 1.07, .175, .13, -1.93, 1.16), (-6.54, 1.215, .092, -5.98, 1.44))


# --- Schleicher ASK 21 ---
def glider_gear(T, X, Z, wing):
    for name, x, z, r, w in (("NoseWheel", -.92, .155, .155, .11), ("MainWheel", -3.18, .19, .19, .14), ("TailWheel", -7.81, .56, .085, .06)):
        bones[name] = ("Root", (X(x), 0, Z(z)))
        aircraft_tyre(X(x), 0, Z(z), r, w, .5, name)


def glider_more(T, X, Z, body, skin, surfaces):
    wing = surfaces[0]
    for x in (-1.815,):
        ring = [V(X(x), y, z) for y, z in body.section(X(x)) if z > Z(.80)]
        ring.sort(key=lambda p: math.atan2(p.z - Z(.8), p.y))
        bead(ring, .018, "M_Beyaz", sides=8)
    for s in (1, -1):  # kapalı hava frenlerinin çizgisi
        for y0, y1 in ((2.74, 4.16),):
            a, b = wing.point(y0, X(-3.02), 1), wing.point(y1, X(-3.07), 1)
            hull([V(p.x + dx, s * p.y, p.z + dz) for p in (a, b) for dx in (-.035, .035) for dz in (-.002, .004)], "M_BoyaParca", sym=False)
    rod((X(-7.55), 0, Z(1.62)), (X(-7.10), 0, Z(1.70)), .010, "M_Celik", sides=8)
    slab([((X(-2.62), 8.46, Z(1.33)), (X(-3.10), 8.46, Z(1.33)), .06, SIDE, 0, 1, 0), ((X(-2.72), 8.49, Z(1.17)), (X(-3.02), 8.49, Z(1.18)), .06, SIDE, 0, 1, 0)], "M_Boya", kind="kalin", points=12, mirror=True)


def soaring(T):
    """ASK 21: beyaz planör, kırmızı burun ve kanat uçları."""
    fin = upright(T, -7.2, .2)
    return dict(grey=False, rough=.18, age=.14, camo=[], band=(.44, .45, .45), body=[(SCARLET, lambda x, y, z: x + .34), (SCARLET, lambda x, y, z: least(fin(x, y, z), .16 - np.abs(z - 1.55)))], tip=[(SCARLET, lambda x, y, z: y - 7.55)],
                text=[("TC-PLN", -4.9, .74, .24, NAVY), ("İNÖNÜ", -3.62, .56, .13, SCARLET, 1.1)], fin=lambda c, X, Z: turkish_flag(c, X(-7.92), Z(1.55), .22), pod=None, wing=None)


ASK = dict(
    trim=.022,
    ox=3.0, oz=0, paint=(.76, .77, .77), count=80, wall=.016, sheet=4096,
    body=[(-.015, .41, .47, .03), (-.05, .39, .50, .06), (-.15, .35, .57, .11), (-.30, .31, .66, .16), (-.50, .265, .76, .21), (-.80, .21, .88, .265), (-1.1, .185, .985, .305), (-1.5, .165, 1.085, .335), (-1.8, .16, 1.14, .347), (-2.2, .175, 1.19, .352), (-2.6, .19, 1.20, .352), (-3.0, .15, 1.17, .35), (-3.3, .14, 1.135, .345), (-3.6, .28, 1.095, .335), (-3.8, .375, 1.065, .315),
          (-4.2, .43, 1.02, .275), (-5, .49, .965, .23), (-6, .55, .90, .18), (-7, .59, .85, .135), (-7.4, .61, .83, .115), (-7.75, .60, .80, .085), (-7.98, .64, .76, .04)],
    middle=None, shape=(2, 2), pod=None, belly=(-1.2, -1.8, -2.6, -3.4, .15, .3), room=(-.52, -3.0), floor=.26, eye=(-1.45, .92), size=.80, donor=("02_Hava_Araclari/Egitim_Ucaklari/Egitim_01/Egitim_01.blend", (-1.75, -.62, 1.3), (2.12, .62, 3.3), (1.02, 0, 2.62)),
    panes=[("kubbe", [(-.68, .80), (-.92, .625), (-1.70, .725), (-1.775, .80), (-1.79, 2.2), (-.62, 2.2)], None, .04, None), ("kubbe", [(-1.86, 1.0), (-1.94, .775), (-2.48, .82), (-2.86, .97), (-2.90, 1.08), (-2.90, 2.2), (-1.84, 2.2)], None, .04, None)], dark=[], portholes=[], hole=.3,
    wing=dict(le=[(.30, -2.555), (5.0, -2.565), (8.30, -2.60)], te=[(.30, -4.03), (5.18, -3.57), (8.30, -3.12)], z=[(.30, .765), (8.30, 1.33)], thick=[(.30, .19), (5.0, .165), (8.30, .13)], twist=[(.30, 2), (8.30, 0)], qs=(1.5, 3, 6.6), bow=.022),
    moves=[("Aileron", 5.22, 7.95, -3.32, -3.06)], tip=[(8.30, 1.33, -2.60, -3.12, .13), (8.40, 1.335, -2.62, -3.11, .11), (8.47, 1.335, -2.70, -3.08, .06)], rails=[],
    stab=dict(le=[(.03, -7.46), (1.42, -7.69), (1.50, -7.74), (1.53, -7.84)], te=[(.03, -8.10), (.12, -8.21), (1.53, -8.11)], z=[(.03, 2.00), (1.53, 2.00)], thick=[(.03, .12), (1.42, .11), (1.53, .04)], qs=(.6, 1)), elevator=(.12, 1.44, -7.995, -7.995),
    fin=[(.70, -7.1, -8.33, .05), (.85, -7.12, -8.335, .07), (1.02, -7.28, -8.33, .10), (1.50, -7.41, -8.32, .13), (1.92, -7.52, -8.31, .13), (2.01, -7.60, -8.31, .10)], rudder=(.78, 1.93, -8.0, -8.06),
    engines=[dict(side="", at=(-2, 0, .6), r=.1, body=(.1, .1, .1, .2, .1), prop=1, exhaust=[])], motor=nothing, gear=glider_gear, more=glider_more,
    tips=(-2.8, 8.46, 1.34), glow=.004, flash=(None, None), tail=(-8.32, 1.4), antennas=[], below=[], pitot=(None, 0), wipers=(),
    frames=(-3.95, -7.1), seams=(.42,), radome=-.02, gates=[], exits=[], cargo=[], air=(), livery=soaring)


# --- Stearman PT-17 ---
def stearman_motor(T, X, Z):
    single((-.12, 1.72), 1.29, 2, [(.12, .10, 0), (.25, .15, 0), (.45, .19, 0), (.70, .19, 0), (.90, .155, 0), (.98, .10, .005), (1, .05, .01)], [(.10, 0), (.095, .03), (.07, .07), (.02, .10), (-.05, .115)], .14)(T, X, Z)
    radial(X, Z, -.36, 1.72, .52, 7, .42)
    lathe([(0, .30), (.05, .28), (.10, .10), (.19, .04), (.22, 0), (0, 0)], (X(-.38), 0, Z(1.72)), "M_Celik", axis=(1, 0, 0), sides=28)
    ring = [V(X(-.52), .50 * math.cos(a), Z(1.72) + .50 * math.sin(a)) for a in np.linspace(-.35, 2 * math.pi - .75, 30)]
    pipe(ring, .040, "M_EgzozMetal", sides=14)
    pipe([ring[0], V(X(-.66), .50, Z(1.42)), V(X(-1.05), .47, Z(1.26))], .042, "M_EgzozMetal", sides=16)


def stearman_more(T, X, Z, body, skin, surfaces):
    low = surfaces[0]
    top = planform(X, Z, dict(le=[(0, -1.02), (4.48, -1.02), (4.74, -1.14), (4.88, -1.42), (4.905, -1.78)], te=[(0, -2.38), (.55, -2.50), (4.50, -2.50), (4.76, -2.40), (4.88, -2.16), (4.905, -1.90)], z=[(0, 2.92), (4.905, 2.98)], thick=[(0, .13), (4.48, .12), (4.905, .03)], qs=(1.5, 3), bow=.02), ada=2)
    top.build([], points=22, step=.6)
    def strut(p, q, w=.11):
        flat_leg([(p, w), (q, w)], thick=.36)
    # N dikmeleri, orta dikmeler, gergi telleri
    y = 3.25
    a0, a1 = V(X(-1.92), y, Z(1.42)), V(X(-2.82), y, Z(1.42))
    b0, b1 = V(X(-1.30), y, Z(2.90)), V(X(-2.12), y, Z(2.90))
    for p, q in ((a0, b0), (a1, b1), (a0, b1)):
        strut(p, q)
    c0, c1, d0, d1 = V(X(-1.42), .36, Z(2.14)), V(X(-2.12), .38, Z(2.14)), V(X(-1.28), .72, Z(2.90)), V(X(-2.10), .72, Z(2.90))
    for p, q in ((c0, d0), (c1, d1), (c0, d1)):
        strut(p, q, .085)
    root0, root1 = V(X(-1.92), .40, Z(1.30)), V(X(-2.82), .40, Z(1.30))
    wires = [(root0, b0), (root1, b1), (d0, a0), (d1, a1), (c0, V(X(-1.60), -.36, Z(2.88)))]
    bracing([(p + V(dx, 0, 0), q + V(dx, 0, 0)) for p, q in wires[:4] for dx in (-.05, .05)], .005)
    bracing([(V(X(-6.55), .12, Z(2.02)), V(X(-6.62), 1.05, Z(1.80))), (V(X(-6.50), .10, Z(1.46)), V(X(-6.62), 1.05, Z(1.78))), (V(X(-6.62), 1.05, Z(1.82)), V(X(-6.75), .02, Z(2.52)))], .006)
    # Ön camlar ve baş yastıkları
    for x in (-2.30, -3.22):
        for s in (0, 1, -1):
            line = [(X(x + .10 * abs(s)) - .02 * abs(s), -.15 + .15 * 0 + s * .20, 0)]
            p = [V(X(x - .16 * abs(s)), s * .15 - (0 if s else .15), Z(2.12)), V(X(x - (.30 if s else 0)), s * .33 + (0 if s else .15), Z(2.12 if not s else 2.10)), V(X(x - (.42 if s else .13)), s * .28 + (0 if s else .13), Z(2.36)), V(X(x - .13 - .02 * abs(s)), s * .13 - (0 if s else .13), Z(2.40))]
            kabuk.hull if False else None
            hull([v + V(dx, 0, 0) for v in p for dx in (0, .004)], "M_KanopiCam", sym=False)
            pipe(p + p[:1], .008, "M_Celik", sides=6)
    lathe([(0, .10), (.09, .06), (.11, 0), (.09, -.12), (0, -.20)], (X(-4.12), 0, Z(2.14)), "M_MatSiyah", axis=(1, 0, 0), sides=20)
    flat_leg([(V(X(-2.10), .42, Z(1.20)), .14), (V(X(-1.62), .96, Z(.42)), .11)], thick=.4)


def trainer(T):
    """Stearman: Hava Harp Okulu eğitim uçağı, mavi gövde, sarı kanat."""
    blue, orange = (.010, .070, .22), (.72, .30, .010)
    fin = upright(T, -6.1, .25)
    bars = lambda x, y, z: least(fin(x, y, z), -6.86 - x)
    return dict(grey=False, rough=.30, age=.38, band=(.10, .16, .26), camo=[(orange, faded(orange, 1.05), lambda P: smooth(.47, .49, np.abs(P[..., 1])))], body=[(orange, fin), *[((SCARLET if k % 2 == 0 else SNOW), (lambda k: lambda x, y, z: least(bars(x, y, z), .072 - np.abs(z - 1.62 - .144 * k)))(k)) for k in range(9)]],
                tip=[], text=[("HARP OKULU", -3.95, 1.86, .17, SNOW, 1.08), ("17", -4.95, 1.76, .42, orange)], pod=None, wing=lambda c, k, lower, X: (c.fill([(k * a, X(b)) for a, b in ((3.55, -1.45), (4.25, -1.45), (4.25, -2.15), (3.55, -2.15))], SNOW, .97), c.fill([(k * a, X(b)) for a, b in ((3.61, -1.51), (4.19, -1.51), (4.19, -2.09), (3.61, -2.09))], SCARLET, .97)))


STEARMAN = dict(
    trim=.024,
    ox=1.9, oz=0, paint=(.010, .070, .22), count=76, wall=.018, sheet=4096, rest=(11.6, -1.62),
    body=[(-.60, 1.36, 2.06, .33, 1.72, 2, 2), (-.62, 1.32, 2.10, .37, 1.72, 2.2, 2.2), (-.75, 1.27, 2.14, .41, 1.70, 2.3, 2.4), (-1.1, 1.21, 2.17, .425, 1.66, 2.3, 2.6), (-1.6, 1.17, 2.17, .43, 1.64, 2.3, 2.8), (-2.2, 1.15, 2.16, .43, 1.62, 2.3, 2.8), (-3.0, 1.16, 2.14, .425, 1.62, 2.3, 2.8), (-3.9, 1.20, 2.12, .405, 1.64, 2.2, 2.6), (-4.4, 1.24, 2.06, .36, 1.66, 2.1, 2.5), (-5.0, 1.31, 1.98, .285, 1.67, 2, 2.4), (-5.6, 1.38, 1.90, .205, 1.67, 2, 2.2), (-6.2, 1.45, 1.83, .13, 1.66, 2, 2), (-6.7, 1.52, 1.77, .07, 1.65, 2, 2), (-6.88, 1.56, 1.73, .035, 1.65, 2, 2)],
    middle=None, shape=(2, 2), flat=True, pod=None, belly=(-1.2, -1.8, -2.6, -3.4, 1.15, 1.3), room=(-1.80, -4.02), floor=1.32, eye=(-2.72, 2.24), size=.72, donor=TANDEM, panes=[],
    holes=[([(-2.42, .20), (-2.60, .30), (-3.00, .30), (-3.12, .20)], 1.95), ([(-3.36, .20), (-3.54, .30), (-3.92, .30), (-4.02, .20)], 1.95)], dark=[], portholes=[], hole=.3,
    wing=dict(le=[(.30, -1.62), (4.36, -1.62), (4.60, -1.74), (4.73, -2.02), (4.755, -2.38)], te=[(.30, -3.12), (4.38, -3.12), (4.62, -3.02), (4.73, -2.78), (4.755, -2.50)], z=[(.30, 1.28), (4.755, 1.44)], thick=[(.30, .13), (4.36, .12), (4.755, .03)], twist=[(.30, 1), (4.755, 1)], qs=(1.5, 3), bow=.02),
    moves=[("Aileron", 1.75, 4.30, -2.80, -2.80)], tip=[(4.60, 1.435, -2.2, -2.7, .05), (4.70, 1.438, -2.3, -2.6, .03)], rails=[],
    stab=dict(le=[(.04, -6.02), (.95, -6.18), (1.45, -6.38), (1.68, -6.62), (1.73, -6.86)], te=[(.04, -7.02), (.22, -7.22), (1.0, -7.30), (1.55, -7.18), (1.73, -6.96)], z=[(.04, 1.79), (1.73, 1.79)], thick=[(.04, .08), (1.0, .07), (1.73, .03)], qs=(.5, 1.2)), elevator=(.16, 1.50, -6.74, -6.74),
    fin=[(1.50, -6.2, -7.18, .06), (1.62, -6.0, -7.30, .06), (1.86, -5.98, -7.44, .055), (2.10, -6.15, -7.52, .055), (2.45, -6.42, -7.50, .055), (2.70, -6.66, -7.36, .05), (2.80, -6.86, -7.20, .03)], rudder=(1.56, 2.66, -6.86, -6.86),
    engines=[dict(side="", at=(-.4, 0, 1.72), r=.2, body=(.2, .2, .2, .3, .2), prop=1, exhaust=[((-.9, .47, 1.28), (-1.4, .47, 1.24), .045)])], motor=stearman_motor, more=stearman_more,
    tips=(-2.3, 4.74, 1.44), glow=.020, flash=(None, None), tail=(-7.50, 2.2), antennas=[], below=[], pitot=(None, 0), wipers=(),
    frames=(-1.05, -1.75, -4.3, -5.1, -5.9), seams=(1.40, 1.94), radome=-.76, gates=[], exits=[], cargo=[], air=(), livery=trainer)
STEARMAN["gear"] = spring_gear((-1.62, .99, .31, .19, -2.0, 1.16), (-6.66, 1.17, .115, -6.40, 1.50))

PLANES = {"DHC6_01": OTTER, "B1900_01": BEECH, "BARON_01": BARON, "Z242_01": ZLIN, "SU26_01": SU26, "ASK21_01": ASK, "PT17_01": STEARMAN}
MODELS = {name: (lambda t: lambda store: build(t, store))(t) for name, t in PLANES.items()}
