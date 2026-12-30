# Tabloyla çizilen uçakların sık tekrarlanan parçaları: yuva ve kapaklar, farlar, dış depo, seyir ışıkları, ortak boya düzeni. ucak_genel.py'nin üstüne kurulur.
from ucak_genel import *  # noqa: F401,F403

MODELS = {}
AHEAD = V(1, 0, 0)
INK, RED, WHITE, BLUE, YELLOW = (.028, .030, .034), (.40, .020, .015), (.62, .62, .60), (.012, .045, .200), (.560, .380, .030)


def frame(ox, oz):
    """Çizimin ekseninden modele geçiş: X, Z, (x, z) çizgisi, (x, y, z) noktaları, gövde kesiti."""
    X, Z = (lambda x: x + ox), (lambda z: z + oz)
    return X, Z, (lambda line: [(X(a), Z(b)) for a, b in line]), (lambda t: [(X(a), b, Z(c)) for a, b, c in t]), (lambda r: (X(r[0]), *[(p[0], Z(p[1]), p[2]) for p in r[1:]]))


def round_slice(x, r, zc, k=1.0, e=.012):
    """Yuvarlak gövde kesiti (11 nokta); k yarı enin yarıçapa oranı."""
    p = [(k * r * math.cos(math.radians(a)), zc + r * math.sin(math.radians(a))) for a in (-72, -54, -36, -18, 0, 22, 45, 67)]
    return slice_(x, zc - r, *p[:4], (k * r, zc - e, zc + e), *p[5:], zc + r, .1)


def egg(x, zb, zt, w, zc, low=2.0, high=2.0, e=.010):
    """Altı ve üstü ayrı köşelilikte kesit (11 nokta). 2 elips, büyüdükçe kutu."""
    def at(a, power, h):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        return w * c ** (2 / power), zc + math.copysign(h * abs(s) ** (2 / power), s)
    p = [at(a, low, zc - zb) for a in (-72, -54, -36, -18)] + [at(a, high, zt - zc) for a in (22, 45, 67)]
    return slice_(x, zb, *p[:4], (w, zc - e, zc + e), *p[4:], zt, .1)


def open_wells(shell, belly, nose, main, floor=-.3):
    """İniş takımı yuvaları ve kapakları, model ekseninde. nose: (ön x, arka x, yarı en, tavan z, menteşe z, derece); main: (ön x, arka x, iç y, dış y, tavan z, menteşe z, derece, menteşe "ic"/"dis").
    Kapağı belly'den, yuvayı shell'den keser."""
    tools = []
    if nose:
        a, b, w, top, *_ = nose
        tools.append(prism("ust", rounded([(a, -w), (a, w), (b, w), (b, -w)], .03), floor, top))
    if main:
        c, d, y0, y1, high, *_ = main
        tools += both("ust", rounded([(c, y0), (d, y0), (d, y1), (c, y1)], .04), floor, high)
    cut_wells(shell, tools)
    for s, tail in ((1, "_L"), (-1, "_R")):
        if nose:
            a, b, w, top, hinge, deg = nose
            flat = [(a - .003, s * .002), (a - .003, s * (w - .003)), (b + .003, s * (w - .003)), (b + .003, s * .002)]
            Hatch("NoseDoor" + tail, belly, prism("ust", flat[::s], floor, top - .10), ((a + b) / 2, s * (w - .003), hinge), AHEAD, s * deg, x=(b, a), ribs=(.15, .4, .65, .9))
            for k, look in ((.45, "M_Celik"), (.72, "M_Hortum")):
                z = hinge + .05 + (top - hinge - .05) * k
                pipe([(a - .04, s * (w - .020), z), ((a + b) / 2, s * (w - .020), z + .004), (b + .04, s * (w - .020), z)], .010, look, sides=6)
        if main:
            c, d, y0, y1, high, hinge, deg, where = main
            flat = [(c - .003, s * (y0 + .003)), (c - .003, s * (y1 - .003)), (d + .003, s * (y1 - .003)), (d + .003, s * (y0 + .003))]
            y = y0 + .003 if where == "ic" else y1 - .003
            Hatch("MainDoor" + tail, belly, prism("ust", flat[::s], floor, high - .04), ((c + d) / 2, s * y, hinge), AHEAD, s * deg * (-1 if where == "ic" else 1), x=(d, c), ribs=(.12, .38, .62, .88))
            for q, (v, z) in enumerate(((y0 + .03, high - .15), (y0 + .035, high - .06), ((y0 + y1) / 2, high - .015))):
                pipe([(c - .04, s * v, z), ((c + d) / 2, s * (v + .006), z - .004), (d + .04, s * v, z)], (.012, .009, .012)[q], ("M_Celik", "M_Hortum", "M_InisTakimi")[q], sides=6)


def lamps(at, y=.12, r=.050, bar=True):
    """Burun dikmesindeki farlar. at: dikmenin ortası."""
    at = V(at)
    if bar:
        box(at.x + .03, at.x + .06, -y - .03, y + .03, at.z - .02, at.z + .02, "M_InisTakimi", bevel=.005, bone="NoseStrut")
    for v in (-y, y) if y else (0,):
        lathe([(.4 * r, -r), (r, -.6 * r), (1.08 * r, .4 * r), (.9 * r, .28 * r), (0, .28 * r)], at + V(.09, v, 0), "M_InisTakimi", axis=(1, 0, 0), sides=26, bone="NoseStrut")
        lathe([(.88 * r, .3 * r), (.6 * r, .46 * r), (0, .52 * r)], at + V(.09, v, 0), "M_InisFari", axis=(1, 0, 0), sides=24, bone="NoseStrut")


def lights(tip=None, tail=None, top=None, belly=None, r=.022):
    """Seyir ışıkları (tip: sol kanat ucu), kuyruk ışığı, tepe ve karın çakarları."""
    if tip:
        for s, look in ((1, "M_KirmiziIsik"), (-1, "M_YesilIsik")):
            lathe([(0, 1.9 * r), (.85 * r, 1.3 * r), (r, 0), (0, 0)], (tip[0], s * tip[1], tip[2]), look, axis=(1, 0, 0), sides=16)
    if tail:
        lathe([(0, .045), (.026, .03), (.032, 0), (0, 0)], tail, "M_BeyazIsik", axis=(-1, 0, 0), sides=16)
    if top:
        beacon(top, 1, .040)
    if belly:
        beacon(belly, -1, .038)


def tank(at, long, r, bone, look="M_BoyaParca", fins=True, mirror=True):
    """Dış yakıt deposu. at: ortası."""
    h = long / 2
    line = [(0, h)] + [(r * math.sin(math.radians(a)) ** .8, h - .30 * long * (1 - math.cos(math.radians(a)))) for a in (12, 26, 42, 58, 74, 90)] + [(r, -.12 * long), (.93 * r, -.24 * long), (.74 * r, -.36 * long), (.45 * r, -.45 * long), (.12 * r, -h), (0, -h)]
    lathe(line, at, look, axis=(1, 0, 0), sides=40, mirror=mirror, bone=bone)
    for x in (.10 * long, -.10 * long):
        kabuk.hoop([(r - .004, -.012), (r + .0025, -.010), (r + .0025, .010), (r - .004, .012)], (at[0] + x, at[1], at[2]), "M_BoyaKoyu", axis=(1, 0, 0), sides=40, mirror=mirror, bone=bone)
    lathe([(.030, 0), (.030, .008), (0, .010)], (at[0] + .06 * long, at[1], at[2] + r - .003), "M_Celik", axis=(0, 0, 1), sides=18, mirror=mirror, bone=bone)
    if fins:
        for a in (0, 180):
            hull([(at[0] + x, at[1] + math.cos(math.radians(a)) * q, at[2] + z) for x, q in ((-.30 * long, .75 * r), (-.46 * long, .30 * r), (-.42 * long, 1.75 * r), (-.47 * long, 1.75 * r)) for z in (-.008, .008)], look, sym=False, mirror=mirror, bone=bone)


def blade(X, Z, line, y=0.0, t=.010, look="M_BoyaKoyu", mirror=False):
    """Gövdeye dikilen kılıç anten ya da levha: (x, z) çizgisi."""
    sheet([(X(a), Z(b)) for a, b in line], y - t, y + t, "y", look, bevel=.003, mirror=mirror)


def faded(c, k=1.10):
    return tuple(k * v + .010 for v in c)


def scheme(X, Z, wing, stab, fin, spec, drawn=None, keep=None, frames=(), side_z=(0, 1), strings=(), hatches=(), words=(), extra=None, over=None, under=None, on_wing=None, on_fin=None, on_stab=None, width=.8, belly=(0, -1), grid=(), swap=False):
    """Boyanın ortak düzeni. drawn: ucak_<tür>.json adı ve keep: (yan, üst) süzgeçleri; frames: kaburga x'leri; hatches: (x, z, en, boy); words: (yazı, x, z, boy[, renk]).
    extra(c, s) yan yüzün, over(c) sırtın, under(c) karnın, on_wing(c, k, alt mı) kanadın, on_fin(c) dikey kuyruğun işaretlerini çizer. grid: karında (x0, x1, y ortası, yarı en)."""
    lines = drawn_lines(drawn) if drawn else {"yan": [], "ust": []}
    side_keep, top_keep = keep or ((lambda l: True), (lambda l: True))
    def sides(c, s):
        panel_lines(c, lines["yan"], side_keep, 1.2, .0042, .048)
        frame_lines(c, [X(x) for x in frames], Z(side_z[0]), Z(side_z[1]), [((X(a), Z(b)), (X(d), Z(e)), True) for a, b, d, e in strings], seams=1)
        for x, z, w, h in hatches:
            hatch(c, X(x), Z(z), w, h)
        for text, x, z, size, *ink in words:
            c.text(text, X(x), Z(z), size, ink[0] if ink else INK, .85 if ink else .72)
        if extra:
            extra(c, s)
    def top(c, s):
        panel_lines(c, lines["ust"], top_keep, 1.2, .0042, .048)
        for k in (1, -1):
            frame_lines(c, [X(x) for x in frames if x < -5.2], k * .16 if k > 0 else -width, k * width if k > 0 else -.16)
        if over:
            over(c)
    def bottom(c, s):
        frame_lines(c, [X(x) for x in np.arange(belly[0], belly[1], -.62)], -width, width, [((X(belly[0]), k * .30), (X(belly[1]), k * .30), True) for k in (1, -1)], seams=2)
        rng = np.random.default_rng(9)
        for a, b, y, half_ in grid:
            for k in (1, -1):
                panel_grid(c, (X(b), X(a), k * y - half_, k * y + half_), rng, (.9, .34), (.36, .22), .72)
        if under:
            under(c)
    def planform(low):
        def draw(c, s):
            for k in (1, -1):
                outline(c, wing, k)
                if on_wing:
                    on_wing(c, k, low)
        return draw
    def tailplane(c, s):
        for k in (1, -1):
            if stab is not None:
                if getattr(stab, "moving", None):
                    outline(c, stab, k)
                else:
                    q0, q1 = stab.q[0], stab.q[-1]
                    for q in np.linspace(q0 + .12 * (q1 - q0), q1 - .12 * (q1 - q0), 4):
                        a, b, _ = stab.at(q)
                        c.rivets([(k * q, a.x - .12 * (a.x - b.x)), (k * q, b.x + .10 * (a.x - b.x))], .045, .0034, .28)
                    a, b, _ = stab.at(q0 + .06 * (q1 - q0))
                    d, e, _ = stab.at(q1 - .10 * (q1 - q0))
                    c.groove([(k * (q0 + .06 * (q1 - q0)), a.x + .35 * (b.x - a.x)), (k * (q1 - .10 * (q1 - q0)), d.x + .35 * (e.x - d.x))], .0036, 1.1)
                if on_stab:
                    on_stab(c, k)
    def upright(c, s):
        if fin is not None:
            outline(c, fin, swap=True)
        if on_fin:
            on_fin(c)
    return {"spec": spec, "draw": {"sol": sides, "sag": sides, "ust": top, "alt": bottom, "kanat_ust": planform(False), "kanat_alt": planform(True), "stab_ust": tailplane, "stab_alt": tailplane, "dik_sol": upright, "dik_sag": upright}}


def finish(surfaces, painter, clips):
    """Tür işlevinin döndürdüğü sözlük."""
    done = lambda shape, folder, name: coat(folder, name, **painter(*surfaces))
    return {"paint": done, "doors": [h.door for h in HATCHES], "clips": clips, "moves": lambda folder: write_moves(folder, clips)}
