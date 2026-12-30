# Gerçek ölçülü yolcu gövdelerinden türeyenler: altı havayolunun uçakları, A321, A330-200, A340-300 ve Barış Kartalı (E-7T).
# Uzatılan ve kısaltılan gövdelerde eklenen halkaların yeri ve boyu üreticinin yayımladığı farklardır (A321: 4,27 + 2,67 m; A330-300/A340-300: 3,20 + 2,13 m; 737-700: 3,05 + 2,79 m).
# Barış Kartalı'nın sırtındaki radarın ölçüsü fotoğraftan okundu (~10,7 m). Havayolu işaretleri elle çizilen benzetmelerdir; Meltem, Ufuk ve Poyraz uydurmadır.
import copy

import kabuk
import ucak_yolcu as yolcu
from ucak_nakliye import RING
from ucak_yolcu import A320, A330, A380, B737, B747, B777, FLAG, GOLD, NAVY, PAPER, crown, marks  # noqa: F401
from ucak_buyuk import *  # noqa: F401,F403

INK = (.035, .038, .045)


def stretch(T, *cuts):
    """Gövdeye halka ekler ya da çıkarır. cuts: (x, boy); artı boy x'in arkasını geriye iter, eksi boy x'ten geriye o kadarını çıkarır."""
    def s(x):
        out = x
        for at, d in cuts:
            out += (-d if x < at else 0) if d > 0 else (-d if x < at + d else min(at - x, -d) if x < at else 0)
        return out
    row = lambda r, *i: tuple(s(v) if k in i and v < 0 else v for k, v in enumerate(r))
    T = copy.deepcopy(T)
    root = T["wing"]["le"][0][1]
    slide = s(root) - root  # kanat, ucu, motorları ve ana bacakları gövdenin kesildiği yere bakmadan tek parça kayar
    whole = lambda r, *i: tuple(v + slide if k in i and v < 0 else v for k, v in enumerate(r))
    for key, i in (("body", (0,)), ("lobes", (0,)), ("fin", (1, 2)), ("gates", (0,)), ("exits", (0,)), ("cargo", (0,))):
        if key in T:
            T[key] = [row(r, *i) for r in T[key]]
    for key, i in (("belly", (0, 1, 2, 3)), ("rudder", (2, 3)), ("lamp", (0,)), ("tail", (0,)), ("flag", (0,))):
        if key in T:
            T[key] = row(T[key], *i)
    T["windows"] = [(z, s(a), s(b), p, tuple((s(c), s(d)) for c, d in gaps)) for z, a, b, p, gaps in T["windows"]]
    T["moves"] = [whole(r, 3, 4, 6, 7) if len(r) > 5 and r[5] == "ust" else whole(r, 3, 4) for r in T["moves"]]
    T["tip"], T["tips"] = [whole(r, 2, 3) for r in T["tip"]], whole(T["tips"], 0)
    for key in ("le", "te"):
        T["wing"][key] = [(y, x + slide) for y, x in T["wing"][key]]
        T["stab"][key] = [(y, s(x)) for y, x in T["stab"][key]]
    for e in T["engines"]:
        e["at"], e["pylon"] = whole(e["at"], 0), [whole(r, 1, 2) for r in e["pylon"]]
    for g in T["main"]:
        g.update({k: whole(g[k], *i) for k, i in (("h", (0,)), ("k", (0,)), ("well", (0, 1)), ("well2", (0, 1)), ("slot", (2, 3))) if k in g})
        g["brace"], g["doors"] = tuple(whole(r, 0) for r in g["brace"]), [whole(d, 1, 2) for d in g["doors"]]
    frames = sorted({round(s(x), 2) for x in T["frames"]}, reverse=True)
    T["frames"] = [x for a, b in zip(frames, frames[1:]) for x in np.linspace(a, b, max(1, round((a - b) / 3.2)) + 1)[:-1]] + frames[-1:]
    T["air"], T["ox"] = (T["air"][0] - slide, T["air"][1]), -s(-T["ox"])
    return T


# --- İşaretler: (-1..1) arasındaki çizgiler, +x burun yönü ---
BIRD = [[(-.80, -.30), (-.30, -.08), (.12, -.10), (.50, .34), (.82, .36), (.62, .22), (.40, -.10), (.06, -.34), (-.36, -.28)], [(-.62, .34), (-.12, .16), (.22, .10), (.10, -.02), (-.24, .02)]]
CRANE = [[(.86, .52), (.52, .34), (.16, -.02), (-.30, -.38), (-.84, -.66), (-.28, -.22), (.02, .10), (.40, .46)], [(.04, .06), (-.02, .44), (-.36, .86), (-.24, .36), (-.24, -.04)], [(-.10, -.10), (-.46, .20), (-.88, .28), (-.52, -.02), (-.30, -.26)]]
ORYX = [[(-.62, -1.0), (-.44, -.42), (-.30, .02), (-.46, .20), (-.20, .22), (-.30, .52), (-.62, .86), (-1.02, 1.08), (-.52, .98), (-.14, .66), (.02, .30), (.16, .22), (.44, -.10), (.62, -.36), (.60, -.50), (.44, -.52), (.20, -.36), (.10, -.46), (.18, -.78), (.32, -1.0)]]
CROWN = [[(-.62, -.10), (.62, -.10), (.62, .02), (-.62, .02)], [(-.06, .52), (.06, .52), (.06, .96), (-.06, .96)], [(-.20, .68), (.20, .68), (.20, .79), (-.20, .79)]]
WINGS = [[(.55 - .10 * k, -.62 + .30 * k), (.10 - .10 * k, -.36 + .30 * k), (-.62 + .06 * k, -.22 + .33 * k), (-.20, -.52 + .31 * k), (.30 - .06 * k, -.74 + .30 * k)] for k in range(5)]
ARABIC = {"katar": "ﺔﻳﺮﻄﻘﻟﺍ", "emirlik": "ﺕﺍﺭﺎﻣﻹﺍ ﻥﺍﺮﻴﻃ"}  # harflerin bitişik biçimleri, soldan sağa dizili


def emblem(c, shapes, x, z, r, ink, strength=.97):
    for line in shapes:
        c.fill([(x + r * a, z + r * b) for a, b in line], ink, strength)


def hoop_mark(c, x, z, r, ink, wide=.09):
    ring = lambda q: [(x + q * math.cos(a), z + q * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 73)]
    c.fill(ring(r) + ring(r * (1 - wide))[::-1], ink, .97)


def arabic(c, words, x, z, size, ink):
    face, kabuk.Canvas.FACE = kabuk.Canvas.FACE, "C:/Windows/Fonts/arial.ttf"
    c.text(ARABIC[words], x, z, size, ink, .97)
    kabuk.Canvas.FACE = face


def named(c, words, x, z, size, ink, face):
    old, kabuk.Canvas.FACE = kabuk.Canvas.FACE, "C:/Windows/Fonts/" + face
    c.text(words, x, z, size, ink, .97)
    kabuk.Canvas.FACE = old


def upright(T, x0, half=.8):
    return lambda x, y, z: least(z - crown(T, x), half - y, x0 - x)


# --- Kimlikler ---
def thy(T):
    red, fin = (.56, .008, .018), upright(T, -57.2)
    def mark(c, X, Z):
        hoop_mark(c, X(-69.0), Z(14.2), 1.65, PAPER)
        emblem(c, BIRD, X(-69.0), Z(14.2), 1.42, PAPER)
    petals = [((.60, .61, .62), (lambda k: lambda x, y, z: least(.16 - np.abs(beyond((-55.5 - 2.3 * k, 2.9), (-60.5 - 2.3 * k, 8.8), x, z) - .55 * np.sin((z - 3) * .8)), 8.4 - z, z - 3.1))(k)) for k in range(4)]
    return dict(body=[*petals, (red, fin)], engine=[], text=[("TURKISH AIRLINES", -23.6, 6.86, 1.08, (.012, .035, .16), 1.06), ("TC-JJK", -54.6, 7.05, .42, INK)], flag=(-51.4, 7.24, .42), pod=("TURKISH AIRLINES", .34, (.012, .035, .16)), fin=mark)


def emirates(T):
    green, red, gold = (.0, .165, .045), (.56, .008, .015), (.52, .30, .055)
    fin = upright(T, -52.4, 1.0)
    wave = lambda x, z: z + .35 * np.sin((x + 55) * .55) + .32 * (x + 60)  # bayrağın dalgası: bantlar arkaya doğru yükselir
    rail = lambda x, z: beyond((-58.0, 9.2), (-69.4, 22.6), x, z)
    return dict(body=[(PAPER, fin), (BLACK_, lambda x, y, z: least(fin(x, y, z), 12.6 - wave(x, z))), (green, lambda x, y, z: least(fin(x, y, z), wave(x, z) - 16.6)), (red, lambda x, y, z: least(fin(x, y, z), 2.1 + .5 * np.sin(z * .55) - np.abs(rail(x, z))))],
                tip=[(red, lambda x, y, z: y - 39.72)], text=[("A6-EUV", -50.2, 5.75, .46, INK)], pod=None, side=lambda c, X, Z: (named(c, "Emirates", X(-26.2), Z(5.66), 1.55, gold, "georgiab.ttf"), arabic(c, "emirlik", X(-41.0), Z(5.80), 1.30, gold)))


BLACK_ = (.012, .013, .015)


def qatar(T):
    plum = (.105, .004, .034)
    return dict(body=[(PAPER, lambda x, y, z: least(-7.0 - x, 0 * z - 1))], tip=[(plum, lambda x, y, z: z - 6.75)], text=[("QATAR", -15.6, 6.50, .98, plum, 1.12), ("A7-ACK", -44.4, 6.55, .38, INK)], pod=("QATAR", .52, plum), band=(.30, .29, .30),
                side=lambda c, X, Z: arabic(c, "katar", X(-24.0), Z(6.55), .98, plum), fin=lambda c, X, Z: emblem(c, ORYX, X(-54.6), Z(12.9), 2.55, plum))


def lufthansa(T):
    fin, tail = upright(T, -51.4, .9), lambda x, z: beyond((-54.0, 1.0), (-59.6, 8.0), x, z)
    blue = (.004, .013, .072)
    def mark(c, X, Z):
        hoop_mark(c, X(-65.0), Z(12.6), 1.85, PAPER, .06)
        emblem(c, CRANE, X(-65.0), Z(12.6), 1.45, PAPER)
    return dict(body=[(blue, lambda x, y, z: least(tail(x, z), 9.0 - z)), (blue, fin)], text=[("Lufthansa", -25.6, 4.86, 1.30, blue, 1.03), ("D-ABVY", -48.6, 5.05, .42, INK)], pod=None, band=(.42, .43, .44), fin=mark)


def klm(T):
    sky, deep = (.004, .335, .690), (.003, .040, .175)
    line = lambda x: 2.86 + .55 * smooth(-6.5, -.4, x) * -1 + 1.0 * smooth(-28.5, -37.0, x)
    def mark(c, X, Z):
        c.text("KLM", X(-36.2), Z(8.05), 1.12, deep, .97, 1.02)
        emblem(c, CROWN, X(-36.2), Z(9.62), .86, deep)
        for k in (-.42, -.14, .14, .42):
            rings(c, X(-36.2 + .86 * k), Z(9.80), [(.10, deep)])
    return dict(body=[(sky, lambda x, y, z: .95 * (z - line(x))), (deep, lambda x, y, z: .17 - np.abs(z - line(x) + .13)), (PAPER, lambda x, y, z: least(.055 - np.abs(z - line(x) + .36), 1)), ((.42, .44, .46), lambda x, y, z: .95 * (line(x) - .42 - z)), (PAPER, upright(T, -28.0, .6))],
                engine=[(sky, lambda x, y, z: x + 60)], text=[("KLM", -9.3, 3.86, .74, PAPER, 1.05), ("PH-BXZ", -29.6, 3.94, .27, PAPER)], pod=None, side=lambda c, X, Z: named(c, "Royal Dutch Airlines", X(-15.0), Z(3.92), .30, PAPER, "arial.ttf"), fin=mark)


def pegasus(T):
    yellow, red = (.80, .40, .008), (.56, .010, .018)
    fin, tail = upright(T, -27.9, .6), lambda x, z: beyond((-29.6, 1.8), (-33.4, 6.2), x, z)
    return dict(body=[(yellow, lambda x, y, z: least(tail(x, z), 5.95 - z)), (yellow, fin)], engine=[(yellow, lambda x, y, z: x + 60)], tip=[(yellow, lambda x, y, z: z - 4.75)],
                text=[("Pegasus", -10.1, 2.72, 1.22, red, 1.0), ("TC-NBK", -26.6, 4.98, .30, INK), ("flypgs.com", -20.4, 4.98, .42, red)], flag=(-24.6, 5.12, .30), pod=("flypgs.com", .36, red), fin=lambda c, X, Z: emblem(c, WINGS, X(-34.6), Z(8.6), 1.42, red))


def poyraz(T):
    wine, sand = (.115, .006, .022), (.62, .40, .10)
    fin, tail = upright(T, -34.6, .6), lambda x, z: beyond((-37.4, 1.8), (-41.0, 6.2), x, z)
    slope = lambda x, z: beyond((-36.6, 5.6), (-43.8, 8.9), x, z)
    return dict(body=[(sand, lambda x, y, z: .05 - np.abs(z - 2.62)), (wine, lambda x, y, z: .95 * (2.52 - z)), (wine, lambda x, y, z: least(tail(x, z), 5.95 - z)), (wine, fin), *[(sand, (lambda k: lambda x, y, z: least(fin(x, y, z), .10 - np.abs(slope(x, z) - .55 * k)))(k)) for k in (0, 1)]],
                engine=[(wine, lambda x, y, z: x + 60)], tip=[(wine, lambda x, y, z: z - 4.75)], text=[("POYRAZ", -12.4, 4.90, .74, wine, 1.12), ("TC-PYZ", -34.6, 4.98, .30, INK)], flag=(-32.7, 5.12, .30), pod=("P220", .46, sand))


def meltem(T):
    blue, aqua = (.004, .085, .34), (.10, .42, .52)
    fin, tail = upright(T, -44.6, .8), lambda x, z: beyond((-46.6, 2.6), (-51.2, 8.4), x, z)
    slope = lambda x, z: beyond((-47.8, 8.4), (-58.6, 15.2), x, z)
    return dict(body=[(aqua, lambda x, y, z: least(tail(x, z), 8.3 - z)), (blue, lambda x, y, z: least(tail(x, z) - .55, 8.3 - z)), (blue, fin), (aqua, lambda x, y, z: least(fin(x, y, z), .48 - np.abs(slope(x, z)))), (PAPER, lambda x, y, z: least(fin(x, y, z), .16 - np.abs(slope(x, z) + .95)))],
                tip=[(blue, lambda x, y, z: z - 6.75)], text=[("Meltem", -20.6, 6.42, 1.15, blue, 1.05), ("TC-MLT", -43.4, 6.58, .40, INK)], flag=(-40.6, 6.76, .40), pod=("M330", .50, blue))


def ufuk(T):
    red = (.50, .012, .020)
    fin = upright(T, -49.9, .8)
    line = lambda x: 4.55 + 2.0 * smooth(-45, -60, x)
    return dict(body=[((.40, .41, .42), lambda x, y, z: .95 * (line(x) - .62 - z)), (red, lambda x, y, z: .24 - np.abs(z - line(x))), (red, lambda x, y, z: .05 - np.abs(z - line(x) + .42)), (red, fin)],
                tip=[(red, lambda x, y, z: z - 6.75)], text=[("UFUK", -20.4, 6.42, 1.10, red, 1.15), ("TC-UFK", -48.4, 6.58, .40, INK)], flag=(-45.7, 6.76, .40), pod=("U340", .44, red), fin=lambda c, X, Z: c.text("U", X(-59.6), Z(11.6), 3.4, PAPER, .97))


def eagle(T):
    ink = (.075, .080, .085)
    def side(c, X, Z):
        rings(c, X(-7.35), Z(3.05), RING(.50))
    def fin(c, X, Z):
        turkish_flag(c, X(-30.9), Z(9.9), .86)
        c.text("13-002", X(-30.4), Z(8.2), .46, ink, .95)
    return dict(body=[], grey=False, rough=.46, age=.50, band=(.20, .21, .22), text=[("TÜRK HAVA KUVVETLERİ", -13.2, 3.92, .44, ink, 1.05), ("002", -3.35, 2.05, .34, ink)], side=side, fin=fin, wing=lambda c, k, lower, X: rings(c, k * 12.2, X(-19.4), RING(.62)))


# --- Tablolar ---
def variant(T, livery, *cuts, **more):
    T = stretch(T, *cuts) if cuts else copy.deepcopy(T)
    T.pop("more", None)
    T.update(more, livery=livery)
    return T


NEO = [dict(at=(-11.25, 5.75, 1.86), r=.99, body=(1.32, 1.20, 1.21, 3.45, 1.02), fan=-.72, blades=18, core=[(-2.7, .72), (-3.5, .76), (-4.6, .55), (-4.62, .52), (-4.2, .50), (-4.2, .40), (-5.3, .05)],
            pylon=[(2.76, -12.3, -16.2, .10), (3.00, -12.8, -16.9, .10), (3.14, -13.9, -17.2, .10), (3.26, -14.75, -17.2, .10)])]
CIVIL = [(6.0, -6.9, -47.4, .533, ((-13.6, -15.3), (-26.4, -27.6)))]
A332 = variant(A330, meltem, paint=PAPER, windows=CIVIL)
CFM = lambda side, x, y, z: dict(side=side, at=(x, y, z), r=.925, body=(1.22, 1.18, 1.19, 5.05, .80), fan=-.75, blades=36, core=[(-3.6, .52), (-4.5, .46), (-4.52, .42), (-4.2, .40), (-4.2, .32), (-5.4, .05)])
A343 = variant(A330, ufuk, (-12.4, 3.20), (-36.2, 2.13), paint=PAPER, windows=[(6.0, -6.9, -52.7, .533, ((-13.6, -15.4), (-29.6, -30.8), (-37.2, -39.2)))])
A343["gates"].insert(2, (-38.2, 4.95, 1.07, 1.93))
A343["exits"] = []
A343["engines"] = [{**CFM("1", -22.2, 9.37, 2.72), "pylon": [(3.80, -23.6, -28.0, .10), (4.05, -24.0, -29.4, .10), (4.28, -25.0, -30.4, .10), (4.66, -26.65, -30.2, .09)]},
                   {**CFM("2", -28.6, 19.2, 3.62), "pylon": [(4.70, -30.0, -34.0, .10), (4.94, -30.4, -35.4, .10), (5.16, -31.4, -36.2, .10), (5.52, -32.95, -36.0, .09)]}]


def centre_leg(T, X, Z, body, wing):
    """A340'ın karnın ortasındaki üçüncü ana bacağı; öne katlanır."""
    leg = Leg("Centre", (X(-32.4), 0, Z(3.3)), (X(-32.55), 0, Z(.60)), .60, .42, tyres=(-.46, .46), fold=((SIDE, -88),), thick=.15, share=.58, brace=((X(-31.0), 0, Z(3.2)), (X(-32.45), 0, Z(1.9))), way=-1, travel=.30, mirror=False, rim=.55)
    leg_door(leg, .30, .26, 1.3, top=.12)


A343["more"] = centre_leg
A321 = variant(A320, poyraz, (-10.2, 4.27), (-22.2, 2.67))
A321["gates"] = [(-5.075, 3.42, .92, 1.93), (-13.55, 3.42, .80, 1.75), (-26.35, 3.42, .80, 1.75), (-36.54, 3.42, .92, 1.93)]
A321["exits"], A321["windows"] = [], [(4.53, -6.25, -35.6, .533, ())]

E7 = variant(B737, eagle, (-9.3, -3.05), (-21.9, -2.79), paint=(.335, .360, .375), windows=[(3.42, -6.15, -6.7, .508, ()), (3.42, -24.6, -25.2, .508, ())])
E7["belly"] = (-9.6, -13.15, -17.75, -21.3, *B737["belly"][4:])
E7["exits"] = [(-14.3, 2.90, .50, .92)]
E7["tip"] = [(16.5, 3.35, -20.17, -21.57, .105), (16.85, 3.385, -20.42, -21.66, .10), (17.08, 3.40, -20.75, -21.72, .085), (17.18, 3.405, -21.15, -21.74, .05)]
E7["tips"], E7["flag"] = (-20.4, 17.02, 3.42), None


def top_hat(T, X, Z, body, wing):
    """Barış Kartalı'nın sırtındaki radar, karın kanatçıkları ve kanat ucu almaçları."""
    ends = lambda w: ((0, .04), (.05, .34), (.16, .60), (.42, .86), (.85, 1), (9.55, 1), (10.05, .84), (10.45, .52), (10.62, .22), (10.68, .04))
    fin = [(-12.65 - a - .10, 4.55, 7.30, .37 * k) for a, k in ends(0)]
    add(Big(tube(X, Z, [(*r, None, 5, 2) for r in fin]), 72, .3).mesh(), "M_BoyaParca")
    cap = [(-12.5 - a * 1.025, 7.16 + .16 * (1 - k), 7.62 - .13 * (1 - k), .92 * k ** .8) for a, k in ends(0)]
    add(Big(tube(X, Z, [(*r, None, 3.2, 3.2) for r in cap]), 72, .3).mesh(), "M_BoyaParca")
    add(Big(tube(X, Z, [(-11.9, 4.80, 4.96, .05), (-12.3, 4.70, 5.08, .40), (-12.9, 4.60, 5.20, .62), (-14, 4.55, 5.24, .70), (-21.6, 4.55, 5.24, .70), (-22.8, 4.60, 5.18, .60), (-23.6, 4.70, 5.02, .34), (-23.9, 4.80, 4.93, .05)]), 48, .3).mesh(), "M_BoyaParca")
    for z in (5.55, 6.55):  # anten yüzünün ekleri
        for s in (1, -1):
            box(X(-22.2), X(-13.6), s * .368 - .006, s * .368 + .006, Z(z) - .012, Z(z) + .012, "M_BoyaKoyu")
    for x in np.arange(-14.2, -22.0, -1.3):
        for s in (1, -1):
            box(X(x) - .010, X(x) + .010, s * .368 - .006, s * .368 + .006, Z(5.3), Z(7.0), "M_BoyaKoyu")
    slab([((X(-27.0), .62, Z(1.98)), (X(-28.95), .52, Z(2.38)), .05, V(0, .55, .83), 0, 1, 0), ((X(-27.9), 1.10, Z(1.12)), (X(-29.0), 1.06, Z(1.32)), .05, V(0, .55, .83), 0, 1, 0)], "M_BoyaParca", kind="kalin", points=10, mirror=True)
    lathe([(0, .62), (.05, .60), (.10, .48), (.125, .25), (.125, -.55), (.08, -.85), (0, -.92)], (X(-20.9), 17.12, Z(3.42)), "M_BoyaParca", axis=(1, 0, 0), sides=26, mirror=True)
    lathe([(.16, .25), (.24, .05), (.26, -.10), (.20, -.30), (0, -.36)], (X(-1.9), 0, Z(1.42)), "M_BoyaParca", axis=(0, 0, 1), sides=30)
    for x, h in ((-9.0, .42), (-10.9, .30), (-17.2, .42), (-25.0, .34)):
        low = float(np.interp(X(x), body.table[:, 0], body.table[:, 1])) if x < -22 or x > -9.6 else Z(.90)
        sheet([(X(x), low + .05), (X(x - .14), low - h), (X(x - .36), low - h), (X(x - .48), low + .05)], -.016, .016, "y", "M_BoyaKoyu", bevel=.004)


E7["more"] = top_hat

PLANES = {"HavaYolu_THY": variant(B777, thy, paint=PAPER), "HavaYolu_UAE": variant(A380, emirates), "HavaYolu_QTR": variant(A330, qatar, paint=(.50, .51, .52), windows=CIVIL), "HavaYolu_DLH": variant(B747, lufthansa), "HavaYolu_KLM": variant(B737, klm),
          "HavaYolu_PGS": variant(A320, pegasus, engines=NEO), "A321_01": A321, "A332_01": A332, "A343_01": A343, "E7T_01": E7}
MODELS = {name: (lambda t: lambda store: yolcu.airliner(t, store))(t) for name, t in PLANES.items()}
