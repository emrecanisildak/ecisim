# Ölçü tablosundan uçak çizen parçalar: kanat ve kuyruk (oynar yüzeyleriyle), iniş takımı, kapaklar, kanopi, yolcu motoru, pervane, boya.
# ucak_<tür>.py yalnız ölçüyü yazar. Kemik ve klip adları AssetStore modellerininkiyle aynıdır; gorsel_uret.py bağlantıları onlardan kurar.
# Eksenler: x ileri, y sol, z yukarı; metre. q: kanatta y, dik kuyrukta z gibi açıklık boyunca ölçü.
import json
from concurrent.futures import ThreadPoolExecutor

from mathutils.bvhtree import BVHTree

from govde_ortak import seen_surface
from ucak_ortak import *  # noqa: F401,F403

HERE = os.path.dirname(os.path.abspath(__file__))
UP, SIDE = (0, 0, 1), (0, 1, 0)
TAGS = {0: None, 1: "stab", 2: "kanat", 3: "dik", 4: "motor"}


def V(*p):
    return Vector(p[0] if len(p) == 1 else p)


def flip(m):
    k = Matrix.Diagonal((1, -1, 1, 1))
    return k @ m @ k


def other(p):
    return Vector((p[0], -p[1], p[2]))


# --- Kanat, kuyruk ---
def half(s, kind):
    """Kesitin yarı kalınlığı (oran 1 iken en çok 0,5). ince: savaş uçağı; kalin: yuvarlak ön kenarlı."""
    if kind == "ince":
        return thickness(s)
    s = np.clip(np.asarray(s, float), 0, 1)
    return 5 * (0.2969 * np.sqrt(s) - 0.1260 * s - 0.3516 * s ** 2 + 0.2843 * s ** 3 - 0.1036 * s ** 4) + 0.008 * s


def slab(rows, look, bone="Root", kind="ince", nose=0.0, points=16, mirror=False, ada=2, cove=0.0):
    """Kesit dilimi. rows: (ön, arka, kalınlık oranı, kalınlığın yönü, s0, s1, bombe)."""
    bm, rings = bmesh.new(), []
    start = max(r[4] for r in rows) < 1e-6
    for lead, trail, thick, up, a, b, bow in rows:
        lead, trail, up = V(lead), V(trail), V(up).normalized()
        chord = trail - lead
        size = chord.length
        t = np.linspace(0, 1, points)
        s = a + (b - a) * ((1 - np.cos(math.pi * t / 2)) if start else t)
        h = half(s, kind) * thick
        mid = 4 * bow * s * (1 - s)
        top, low = [(float(q), float(m + w)) for q, m, w in zip(s, mid, h)], [(float(q), float(m - w)) for q, m, w in zip(s, mid, h)]
        front, tail = [], []
        if nose and not start:
            c, w = float(mid[0]), float(h[0])
            front = [(a - nose * w * math.cos(k), c + w * math.sin(k)) for k in np.linspace(-math.pi / 2, math.pi / 2, 7)[1:-1]]
        if cove:
            c, w = float(mid[-1]), float(h[-1])
            tail = [(b - cove * w * math.cos(k), c + w * math.sin(k)) for k in np.linspace(math.pi / 2, -math.pi / 2, 7)[1:-1]]
        line = top + tail + low[:0:-1] if start else front + top + tail + low[::-1]
        rings.append([bm.verts.new(lead + chord * q + up * (w * size)) for q, w in line])
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], b[i], b[j], a[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    first = len(parts)
    o = add(bm, look, bone=bone, mirror=mirror)
    for made, _ in parts[first:]:
        tag(made, ada)
    return o


def move(bone, q0, q1, x0, x1, where="arka", clip=None, deg=20.0, **more):
    """Oynar yüzey: açıklığın q0..q1 arası; menteşe çizgisi q0'da x0, q1'de x1. where: arka, on (ön kenar) ya da ust (yalnız üst yüzdeki levha; more["x2"], ["x3"] arka çizgisi)."""
    return {"bone": bone, "q": (q0, q1), "x": (x0, x1), "where": where, "clips": clip if isinstance(clip, dict) else {clip: deg} if clip else {}, **more}


class Surface:
    """Kesit tablosundan kanat. stations: (q, ön (x, y, z), arka (x, y, z), kalınlık oranı); aralar düz çizgidir."""

    def __init__(self, stations, kind="ince", bow=0.0, up=UP, ada=2, mirror=True, look="M_Boya"):
        self.rows, self.kind, self.bow, self.up, self.ada, self.mirror, self.look = sorted(stations, key=lambda r: r[0]), kind, bow, up, ada, mirror, look
        self.q = [r[0] for r in self.rows]
        self.moving, self.span = [], (self.q[0], self.q[-1])

    def at(self, q):
        """(ön, arka, oran)"""
        f = lambda k: V([np.interp(q, self.q, [r[k][i] for r in self.rows]) for i in range(3)])
        return f(1), f(2), float(np.interp(q, self.q, [r[3] for r in self.rows]))

    def share(self, q, x):
        a, b, _ = self.at(q)
        return (a.x - x) / (a.x - b.x)

    def point(self, q, x, top=0):
        """Yüzeyde x'teki nokta; top 1 üst yüz, -1 alt yüz, 0 orta."""
        a, b, t = self.at(q)
        s = self.share(q, x)
        lift = 4 * self.bow * s * (1 - s) + top * float(half(s, self.kind)) * t
        return a + (b - a) * s + V(self.up).normalized() * (lift * (b - a).length)

    @staticmethod
    def on(m, q, k="x"):
        return float(np.interp(q, m["q"], m[k]))

    def build(self, moving=(), points=16, step=0.6, gap=0.004, fixed=True, nose=0.9):
        self.moving = list(moving)
        up = self.up
        def rows(qs, front, back):
            return [(*self.at(q), up, 0.0 if front is None else self.share(q, front(q)), 1.0 if back is None else self.share(q, back(q)), self.bow) for q in qs]
        def grid(a, b):
            n = max(1, int(round((b - a) / step)))
            return sorted({round(float(q), 5) for q in np.linspace(a, b, n + 1)} | {q for q in self.q if a + 0.02 < q < b - 0.02} | {a, b})
        edge = [m for m in self.moving if m["where"] in ("arka", "on")]
        if fixed:
            cuts = sorted({self.q[0], self.q[-1], *(q for m in edge for q in m["q"])})
            groups = []
            for a, b in zip(cuts, cuts[1:]):
                if b - a < 1e-4:
                    continue
                pick = lambda w: next((m for m in edge if m["where"] == w and m["q"][0] <= (a + b) / 2 <= m["q"][1]), None)
                key = (pick("on"), pick("arka"))
                if groups and groups[-1][2] == key:
                    groups[-1][1] = b
                else:
                    groups.append([a, b, key])
            for a, b, (f, r) in groups:
                line = grid(a, b)
                slab(rows(line, f and (lambda q: self.on(f, q) - gap), r and (lambda q: self.on(r, q) + 0.012)), self.look, kind=self.kind, points=points, mirror=self.mirror, ada=self.ada, cove=0.8 if r else 0.0)
        for m in self.moving:
            a, b = m["q"]
            name = m["bone"] + ("_L" if self.mirror else "")
            for s, side in ((1, "_L"), (-1, "_R")) if self.mirror else ((1, ""),):
                p, e = self.point(a, m["x"][0]), self.point(b, m["x"][1])
                if s < 0:
                    p, e = other(p), other(e)
                bones[m["bone"] + side] = (m.get("parent", "Root"), tuple(p))
                for clip, deg in m["clips"].items():
                    book(clip, m["bone"] + side, e - p, deg, s, m["where"])
            line = grid(a + 0.008, b - 0.008)
            if m["where"] == "ust":
                self.lid(m, line, name)
                continue
            back = m["where"] == "arka"
            slab(rows(line, (lambda q: self.on(m, q)) if back else None, None if back else (lambda q: self.on(m, q) + gap)), self.look, name, self.kind, nose if back else 0.0, max(8, points * 2 // 3), self.mirror, self.ada)
        return self

    def lid(self, m, line, name):
        """Üst yüzde duran ince levha (spoyler)."""
        bm, rings = bmesh.new(), []
        for q in line:
            xs = np.linspace(self.on(m, q), float(np.interp(q, m["q"], m["back"])), 5)
            n = V(self.up).normalized()
            top = [self.point(q, x, 1) + n * 0.006 for x in xs]
            rings.append([bm.verts.new(p) for p in top + [p - n * 0.022 for p in top[::-1]]])
        for a, b in zip(rings, rings[1:]):
            for i in range(len(a)):
                j = (i + 1) % len(a)
                bm.faces.new((a[i], b[i], b[j], a[j]))
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        first = len(parts)
        add(bm, self.look, bone=name, mirror=self.mirror)
        for o, _ in parts[first:]:
            tag(o, self.ada)

    def whole(self, bone, at, axis=None, clips=None, points=18, step=0.5):
        """Bütün parça dönen yüzey: at menteşenin yeri, axis yönü."""
        axis = V(axis) if axis else (self.at(self.q[-1])[0] - self.at(self.q[0])[0]) * V(0, 1, 1)
        axis.normalize()
        for s, side in ((1, "_L"), (-1, "_R")) if self.mirror else ((1, ""),):
            bones[bone + side] = ("Root", (at[0], s * at[1], at[2]))
            for clip, deg in (clips or {}).items():
                book(clip, bone + side, axis if s > 0 else other(axis), deg, s)
        n = max(1, int(round((self.q[-1] - self.q[0]) / step)))
        line = sorted({round(float(q), 5) for q in np.linspace(self.q[0], self.q[-1], n + 1)} | set(self.q))
        slab([(*self.at(q), self.up, 0.0, 1.0, self.bow) for q in line], self.look, bone + ("_L" if self.mirror else ""), self.kind, points=points, mirror=self.mirror, ada=self.ada)
        self.moving, self.pivot = [], at
        return self


MOVES = {}  # klip adı -> kemik -> [eksen, derece, kayma]: gorsel_olc.py klipten okuyacağına buradan alır


def book(clip, bone, axis, deg, side, where="arka"):
    """Hareketi AssetStore kliplerinin yönüyle yazar. axis kökten uca; deg baştan sona bütün yol. Kanatçık iki yanda ters, ötekiler aynı yöne döner."""
    down = where != "on" and clip in ("Flap_Ac", "Kumanda_Yatis")
    same = clip in ("Flap_Ac", "Slat_Ac", "Spoyler_Ac", "Kumanda_Yunuslama")
    MOVES.setdefault(clip, {})[bone] = [[round(v, 3) for v in V(axis).normalized()], deg * (-1 if down else 1) * (side if same else 1), [0, 0, 0]]


def start():
    MOVES.clear()
    LEGS.clear()
    HATCHES.clear()


# --- İniş takımı ---
LEGS, HATCHES = [], []


class Leg:
    """Bir bacak (iki yanda eşi olabilir). hinge gövdedeki mil, knee dikmenin altı, axles dingillerin knee'den kayması (dx, dz), tyres dingildeki tekerlek y'leri.
    fold: [(eksen, derece)] toplanma dönüşü (sol yan); twist dikmenin kendi ekseninde dönüşü; tip araba (boji) dönüşü; span: katlanmanın klipteki başı, sonu."""

    def __init__(self, name, hinge, knee, r, width, axles=((0, 0),), tyres=(0.0,), fold=((SIDE, 90),), twist=0.0, tip=0.0, thick=0.08, share=0.6, brace=None, link=None, way=-1, travel=0.10, mirror=True, style="yarim",
                 span=(0.10, 0.80), steer=0.0, rim=0.56, brace2=None, group=None):
        self.name, self.H, self.K = name, V(hinge), V(knee)
        self.__dict__.update(r=r, width=width, axles=axles, tyres=tyres, fold=fold, twist=twist, tip=tip, thick=thick, share=share, brace=brace, way=way, travel=travel, mirror=mirror, style=style, span=span, steer=steer, rim=rim,
                             brace2=brace2)
        self.low = self.H.lerp(self.K, share)
        self.dir = (self.K - self.H).normalized()
        n = (self.K - self.low).length
        self.link = link or 0.62 * n + 0.5 * thick
        self.tails = ("_L", "_R") if mirror else ("",)
        self.bogie = len(axles) > 1
        self.tuck = None  # settle() doldurur: katlanınca dışarıda kalan bacağın içeri çekilmesi (sol yan)
        LEGS.append(self)
        self.draw()

    def hooks(self, go=V(0, 0, 0)):
        out = V(self.way, 0, 0)
        out = (out - self.dir * out.dot(self.dir)).normalized()
        up, down = self.low + out * (1.25 * self.thick), self.K + out * (1.25 * self.thick) - self.dir * (0.2 * self.thick)
        return up, elbow(up, down + go, self.link, self.link, out), down + go

    def wheel_bones(self):
        many = [(i, a) for i, a in enumerate(self.axles)]
        return [(f"{self.name}Wheel{i + 1 if self.bogie else ''}", self.K + V(a[0], 0, a[1])) for i, a in many]

    def draw(self):
        H, K, low, d, t, how = self.H, self.K, self.low, self.dir, self.thick, dict(mirror=self.mirror)
        L = "_L" if self.mirror else ""
        up, e, down = self.hooks()
        for s, tail in zip((1, -1), self.tails):
            f = (lambda p: tuple(p)) if s > 0 else (lambda p: tuple(other(p)))
            n = self.name
            bones[n + "Leg" + tail], bones[n + "Strut" + tail], bones[n + "Oleo" + tail] = ("Root", f(H)), (n + "Leg" + tail, f(H)), (n + "Strut" + tail, f(low))
            if self.bogie:
                bones[n + "Bogie" + tail] = (n + "Oleo" + tail, f(K))
            for b, at in self.wheel_bones():
                bones[b + tail] = (n + ("Bogie" if self.bogie else "Oleo") + tail, f(at))
            bones[n + "TorqU" + tail], bones[n + "TorqD" + tail] = (n + "Strut" + tail, f(up)), (n + "TorqU" + tail, f(e))
            if self.brace:
                bones[n + "JackA" + tail], bones[n + "JackB" + tail] = ("Root", f(self.brace[0])), ("Root", f(self.brace[1]))
        b = lambda part: self.name + part + L
        n = (low - H).length
        across = d.cross(V(1, 0, 0)).normalized()
        rod(H - V(1.9 * t, 0, 0), H + V(1.9 * t, 0, 0), 0.62 * t, "M_InisTakimi", sides=18, bone=b("Leg"), **how) if abs(self.fold[0][0][0]) > 0.5 else rod(H - V(0, 1.9 * t, 0), H + V(0, 1.9 * t, 0), 0.55 * t, "M_InisTakimi", sides=18, bone=b("Leg"), **how)
        lathe([(1.08 * t, -0.5 * t), (1.18 * t, 0), (1.18 * t, 1.6 * t), (t, 2.4 * t), (t, n - 0.7 * t), (1.16 * t, n - 0.6 * t), (1.16 * t, n), (0.8 * t, n + 0.12 * t), (0, n + 0.12 * t)], H, "M_InisTakimi", axis=d, sides=26, bone=b("Strut"), **how)
        for k in (0.35, 0.62):  # kovandaki bilezikler
            kabuk.hoop([(1.10 * t, 0.10 * t), (1.10 * t, -0.10 * t), (0.97 * t, -0.10 * t), (0.97 * t, 0.10 * t)], H + d * (n * k), "M_InisTakimi", axis=d, sides=24, bone=b("Strut"), **how)
        wide = V(1, 0, 0) if abs(self.fold[0][0][0]) > 0.5 else across
        foot = H.lerp(low, 0.45)
        hull([H + wide * (q * 1.6 * t) - d * (0.2 * t) for q in (-1, 1)] + [H + wide * (q * 1.5 * t) + d * (0.5 * t) for q in (-1, 1)] + [foot + wide * (q * 0.5 * t) for q in (-1, 1)] + [H + wide.cross(d) * (0.4 * t * q) for q in (-1, 1)] + [foot + wide.cross(d) * (0.4 * t * q) for q in (-1, 1)],
             "M_InisTakimi", sym=False, bevel=0.12 * t, bone=b("Strut"), **how)
        rod(low - d * (1.4 * t), K, 0.70 * t, "M_Krom", sides=22, bone=b("Oleo"), **how)
        lathe([(0.86 * t, -0.7 * t), (1.02 * t, -0.5 * t), (1.02 * t, 0.4 * t), (0.7 * t, 0.75 * t), (0, 0.75 * t)], K, "M_InisTakimi", axis=d, sides=22, bone=b("Oleo"), **how)
        for p, q, bone, big in ((up, e, b("TorqU"), 1), (e, down, b("TorqD"), 0)):
            for s in (-1, 1):
                rod(p + across * (s * (0.75 if big else 0.28) * t), q + across * (s * (0.28 if big else 0.75) * t), 0.18 * t, "M_InisTakimi", sides=8, bone=bone, **how)
            rod(p - across * (0.85 * t), p + across * (0.85 * t), 0.2 * t, "M_Celik", sides=10, bone=bone, **how)
        self.hoses(b, how, across)
        self.feet(b, how)
        if self.brace:
            a, c = map(V, self.brace)
            g, m, r = (c - a).normalized(), (c - a).length, 0.45 * t
            lathe([(0.9 * r, -r), (r, 0), (0.95 * r, 0.52 * m), (1.15 * r, 0.53 * m), (1.15 * r, 0.56 * m), (0.6 * r, 0.57 * m), (0, 0.57 * m)], a, "M_InisTakimi", axis=g, sides=18, bone=b("JackA"), **how)
            rod(c, c - g * (0.54 * m), 0.55 * r, "M_Krom", sides=14, bone=b("JackB"), **how)
            lathe([(0.85 * r, -r), (0.85 * r, r)], c, "M_InisTakimi", axis=(0, 1, 0) if abs(g.y) < 0.7 else (1, 0, 0), sides=14, bone=b("JackB"), **how)

    def hoses(self, b, how, across):
        t, H, K, low, d = self.thick, self.H, self.K, self.low, self.dir
        out = -V(self.way, 0, 0)
        for k, r in ((0.35, 0.10), (-0.35, 0.075)):
            side = across * (k * t)
            pipe(kabuk.curve([H + out * (0.9 * t) + side + d * (0.4 * t), H.lerp(low, 0.4) + out * (1.12 * t) + side, low + out * (1.25 * t) + side, low.lerp(K, 0.5) + out * (1.8 * t) + side, K + out * (0.95 * t) + side * 1.6]), r * t, "M_Hortum", sides=6, bone=b("Strut"), **how)

    def feet(self, b, how):
        """Dingiller, frenler, tekerlekler."""
        t, K, r, w = self.thick, self.K, self.r, self.width
        inside, outside = min(self.tyres), max(self.tyres)
        if self.bogie:
            xs = [a[0] for a in self.axles]
            hull([K + V(x + e, y, z) for x in (min(xs), max(xs)) for e in (-0.8 * t, 0.8 * t) for y in (-0.6 * t, 0.6 * t) for z in (-0.55 * t, 0.4 * t)] + [K + V(e, y, 0.75 * t) for e in (-t, t) for y in (-0.6 * t, 0.6 * t)], "M_InisTakimi", sym=False, bevel=0.18 * t, bone=b("Bogie"), **how)
        for (wb, at) in self.wheel_bones():
            wb += "_L" if self.mirror else ""
            axle = b("Bogie") if self.bogie else b("Oleo")
            if self.style == "catal":  # iki kollu çatal
                for q in (1, -1):
                    y = q * (0.5 * w + 0.35 * t)
                    pipe(kabuk.curve([K, K + V(0, 0.7 * y, -0.25 * t), K + V(0, y, -1.0 * t), at + V(0, y, 0.35 * r), at + V(0, y, 0)], 4), 0.42 * t, "M_InisTakimi", sides=10, bone=axle, **how)
                rod(at - V(0, 0.5 * w + 0.7 * t, 0), at + V(0, 0.5 * w + 0.7 * t, 0), 0.36 * t, "M_Celik", sides=14, bone=axle, **how)
            else:
                y0, y1 = inside - (0.2 * w if len(self.tyres) > 1 else 0), outside + (0.2 * w if len(self.tyres) > 1 else 0)
                rod(at + V(0, min(y0, 0), 0), at + V(0, max(y1, 0), 0), 0.50 * t, "M_InisTakimi", sides=16, bone=axle, **how)
                if self.style == "kol":  # tek yanlı çatal
                    s = -1 if self.tyres[0] >= 0 else 1
                    pipe(kabuk.curve([K, K + V(0, s * 0.6 * w, -0.2 * t), at + V(0, s * (0.5 * w + 0.6 * t), 0.55 * r), at + V(0, s * (0.5 * w + 0.6 * t), 0)], 4), 0.5 * t, "M_InisTakimi", sides=12, bone=axle, **how)
                    rod(at + V(0, s * (0.5 * w + 0.9 * t), 0), at, 0.42 * t, "M_Celik", sides=14, bone=axle, **how)
            for y in self.tyres:
                out = 1 if y >= 0 else -1
                c = at + V(0, y, 0)
                aircraft_tyre(*c, r, w, self.rim, wb, mirror=self.mirror, out=out)
                if self.name != "Nose":  # fren paketi
                    lathe([(0.42 * r, -0.05 * w), (0.45 * r, 0), (0.45 * r, 0.20 * w), (0.28 * r, 0.24 * w), (0.15 * r, 0.24 * w)], c - V(0, out * 0.62 * w, 0), "M_Fren", axis=(0, out, 0), sides=30, bone=axle, **how)

    def folded(self, t):
        """Toplanmanın t anında (0 açık, 1 kapalı) bacağın ve dikmenin dönüşümü (sol yan)."""
        turn = Matrix()
        for axis, deg in self.fold:
            turn = about(self.H, axis, math.radians(deg) * t) @ turn
        return turn, turn @ about(self.H, self.dir, math.radians(self.twist) * t)

    def fold_clip(self, clip, f, t):
        a, b = self.span
        k = ease((t - a) / (b - a))
        turn, strut = self.folded(k)
        if self.tuck:
            go = Matrix.Translation(self.tuck * ease((k - 0.45) / 0.55))
            strut = go @ strut
            if not self.mirror:  # ön bacak miliyle birlikte gider: yönlendirme dikmenin kendi kemiğindedir
                turn = go @ turn
        for tail in self.tails:
            m = flip if tail == "_R" else (lambda x: x)
            clip.put(self.name + "Leg" + tail, f, m(turn))
            if self.twist or (self.tuck and self.mirror):
                clip.put(self.name + "Strut" + tail, f, m(strut))
            if self.tip and self.bogie:
                clip.put(self.name + "Bogie" + tail, f, m(strut @ about(self.K, SIDE, math.radians(self.tip) * k)))
            if self.brace:
                p, q = map(V, self.brace)
                end = strut @ q if self.tuck else turn @ q
                clip.put(self.name + "JackA" + tail, f, m(aim(p, q, p, end)))
                clip.put(self.name + "JackB" + tail, f, m(aim(q, p, end, p)))

    def stroke(self, clip, f, t):
        """t: -1 en sıkışık ... burada klibin başı aşağı kaymış değil, yukarıda; 1 serbest."""
        go = self.dir * (t * self.travel / abs(self.dir.z))
        up, e, down = self.hooks()
        _, g, _ = self.hooks(go)
        for tail in self.tails:
            m = flip if tail == "_R" else (lambda x: x)
            clip.put(self.name + "Oleo" + tail, f, m(Matrix.Translation(go)))
            clip.put(self.name + "TorqU" + tail, f, m(aim(up, e, up, g)))
            clip.put(self.name + "TorqD" + tail, f, m(aim(e, down, g, down + go)))


class Hatch:
    """İniş takımı kapağı. when: acik (takım açıkken açık, en son kapanır), gecis (yalnız geçişte açılır), bacak (bacakla birlikte gider: kemiği yoktur)."""

    def __init__(self, bone, body, tool, hinge, axis, deg, when="acik", thick=0.022, x=None, ribs=(), span=(0.80, 1.0)):
        self.when, self.deg, self.at, self.axis, self.bone, self.span = when, deg, V(hinge), V(axis).normalized(), bone, span
        self.door = Door(bone, hinge, axis, math.radians(deg) if when == "acik" else 0.0)
        x0, x1 = x
        o = coloured(body.mesh(0.0, x0 - 0.05, x1 + 0.05), "M_Boya")
        boolean(o, coloured(tool, "M_YuvaBeyaz"), "INTERSECT")
        looks_ = [m.name for m in o.data.materials]
        n = sum((p.normal * p.area for p in o.data.polygons if looks_[p.material_index] == "M_Boya"), V(0, 0, 0)).normalized()
        shifted = coloured(body.mesh(0.0, x0 - 0.09, x1 + 0.09), "M_YuvaBeyaz")      # iç yüz: gövdenin içeri kaydırılmış kopyası (kendini kesemez)
        shifted.data.transform(Matrix.Translation(-n * thick))
        boolean(o, shifted)
        if not len(o.data.polygons):
            raise ValueError("boş kapak: " + bone)
        parts.append((o, bone))
        self.door.parts.append(o)
        first = len(parts)
        lows = [v.co for v in o.data.vertices]
        if ribs and lows:  # içteki kirişler
            for q in ribs:
                line = sorted({(round(v.y, 3), round(v.z, 3)) for v in lows if abs(v.x - (x0 + (x1 - x0) * q)) < 0.12})
                if len(line) > 3:
                    keep = [line[0], line[len(line) // 3], line[2 * len(line) // 3], line[-1]]
                    ins = [V(x0 + (x1 - x0) * q, y, z + thick + 0.012) for y, z in keep]
                    bead(ins, 0.014, "M_YuvaBeyaz", bone=bone)
        self.door.own(first)
        HATCHES.append(self)

    def put(self, clip, f, t):
        a, b = self.span
        if self.when == "acik":
            clip.put(self.bone, f, about(self.at, self.axis, -math.radians(self.deg) * ease((t - a) / (b - a))))
        else:
            clip.put(self.bone, f, about(self.at, self.axis, math.radians(self.deg) * ease(t / 0.14) * (1 - ease((t - 0.84) / 0.16))))


def fold_clip(frames=121):
    clip = Clip(frames)
    for f in range(frames):
        t = f / (frames - 1)
        for g in (*LEGS, *HATCHES):
            g.fold_clip(clip, f, t) if isinstance(g, Leg) else g.put(clip, f, t)
    return clip


def winding(points, tris):
    """Noktanın kapalı yüzeyin içinde olma ölçüsü: içeride 1, dışarıda 0; küçük delikler sonucu bozmaz."""
    out = np.empty(len(points))
    for i, p in enumerate(points):
        a, b, c = (tris[:, k] - p for k in range(3))
        la, lb, lc = (np.sqrt((v * v).sum(1)) for v in (a, b, c))
        top = (a * np.cross(b, c)).sum(1)
        low = la * lb * lc + (a * b).sum(1) * lc + (b * c).sum(1) * la + (c * a).sum(1) * lb
        out[i] = np.arctan2(top, low).sum() / (2 * math.pi)
    return out


def settle(bare=False, margin=0.03):
    """Toplanınca gövdenin dışında kalan lastik ve dikme için her bacağa en kısa çekme payını bulur. bare: ana tekerleği gerçekte de açıkta duran uçak, yalnız ön bacağa bakılır."""
    if not LEGS:
        return
    clip = fold_clip(2)
    own = tuple(g.name + k for g in LEGS for k in ("Leg", "Strut", "Oleo", "Bogie", "Wheel", "Torq", "Jack"))

    def placed(o, bone):
        world = np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices]).reshape(-1, 3)
        while bone in bones and bone not in clip.pose:
            bone = bones[bone][0]
        if bone in clip.pose:
            m = np.array(clip.pose[bone][1])
            world = world @ m[:3, :3].T + m[:3, 3]
        return world

    tris = []
    for o, bone in parts:
        names = [m.name.split(".")[0] if m else "" for m in o.data.materials]
        if bone.startswith(own) or not any(n in ("M_Boya", "M_BoyaParca") for n in names):
            continue
        world = placed(o, bone)
        o.data.calc_loop_triangles()
        tris += [world[list(t.vertices)] for t in o.data.loop_triangles if names[t.material_index] in ("M_Boya", "M_BoyaParca")]
    tris = np.array(tris, np.float32)
    skin = BVHTree.FromPolygons([V(*map(float, p)) for p in tris.reshape(-1, 3)], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(tris))])
    dice = np.random.default_rng(3)
    for g in LEGS:
        if bare and g.mirror:
            continue
        tail = g.tails[0]
        tyre, metal = [], []
        for o, bone in parts:
            if not bone.startswith(tuple(g.name + k for k in ("Strut", "Oleo", "Bogie", "Wheel"))) or not bone.endswith(tail):
                continue
            rubber = any(m and m.name.startswith("M_Lastik") for m in o.data.materials)
            (tyre if rubber else metal).append(placed(o, bone))
        if not tyre:
            continue
        pick = lambda sets, n: (lambda q: q[dice.choice(len(q), min(n, len(q)), False)])(np.concatenate(sets))
        points = np.concatenate([pick(tyre, 70)] + ([pick(metal, 24)] if metal else [])).astype(np.float32)
        shift, best = np.zeros(3), None
        for _ in range(16):
            now = points + shift
            out = np.flatnonzero(winding(now, tris) < 0.5)
            share = len(out) / len(points)
            if best is None or share < best[0] - 1e-6:
                best = (share, shift.copy())
            if not len(out) or np.linalg.norm(shift) > 1.6:
                break
            push = [np.array(skin.find_nearest(V(*map(float, now[i])))[0]) - now[i] for i in out]
            far = max(push, key=lambda v: v @ v)
            far = far * (1 + margin / max(np.linalg.norm(far), 1e-4))
            if g.mirror is False:
                far[1] = 0
            shift = shift + far
        if best[0] > 0.05:  # itme iki yüz arasında kaldı: çevredeki boşluklar taranır, sığan en yakın yer alınır
            few = points[dice.choice(len(points), 26, False)]
            grid = sorted(((x, y, z) for x in (0.0, -0.45, 0.45) for y in np.arange(-1.5, 0.31, 0.2) * (1 if g.mirror else 0) for z in np.arange(-0.3, 1.11, 0.2)), key=lambda q: q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
            for q in dict.fromkeys(tuple(round(float(v), 3) for v in q) for q in grid):
                if (winding(few + np.array(q, np.float32), tris) < 0.5).mean() < min(best[0], 0.05):
                    best = (float((winding(points + np.array(q, np.float32), tris) < 0.5).mean()), np.array(q))
                    if best[0] < 0.03:
                        break
        first = float((winding(points, tris) < 0.5).mean())
        if first > 0.02 and best[0] < 0.6 * first and np.linalg.norm(best[1]) > 0.005:
            g.tuck = V(*map(float, best[1]))
        print(f"TAKIM {g.name}: dışarıda %{100 * first:.0f} -> %{100 * (best[0] if g.tuck else first):.0f}, çekme {[round(float(v), 2) for v in (g.tuck or (0, 0, 0))]} m")


def oleo_clip(frames=61):
    """Klibin başı en sıkışık, sonu serbest; ortası yerde duruştur."""
    clip = Clip(frames)
    for f in range(frames):
        for g in LEGS:
            g.stroke(clip, f, 2 * f / (frames - 1) - 1)
    return clip


def measured(clip):
    """Klibin başından sonuna her kemiğin üst kemiğe göre hareketi (gorsel_olc.moves ile aynı sayı)."""
    out = {}
    for b, frames in clip.pose.items():
        up = bones[b][0]
        base, last = Matrix.Translation(V(bones[b][1])), max(frames)
        rel = []
        for k in (0, last):
            p = clip.pose.get(up, {}).get(k)
            p = p if p is not None else Matrix()
            rel.append(p.inverted() @ frames[k] @ base)
        q = rel[1].to_quaternion() @ rel[0].to_quaternion().inverted()
        angle = q.angle if q.angle <= math.pi else q.angle - 2 * math.pi
        slide = rel[1].to_translation() - rel[0].to_translation()
        if abs(angle) > 0.004 or slide.length > 0.002:
            out[b] = [[round(v, 3) for v in q.axis], round(math.degrees(angle), 1), [round(v, 3) for v in slide]]
    return out


def write_moves(folder, clips):
    """Kumanda yüzeylerinin ve kliplerin hareket tablosu: gorsel_olc.py okur."""
    table = {**MOVES, **{k: measured(make()) for k, make in clips.items()}}
    steer = {g.name + "Oleo": [[round(v, 3) for v in -g.dir], g.steer, [0, 0, 0]] for g in LEGS if g.steer}
    if steer:
        table["BurunTeker_Yon"] = steer
    with open(os.path.join(folder, "hareket.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(table, f, separators=(",", ":"), sort_keys=True)


# --- Kanopi ---
class Bubble(Shell):
    """Yanağı düze yakın, tepesi yuvarlak kesit: (y / yarı en)^2 + (yükseklik)^diklik = 1."""

    def section(self, x, inset=0.0, count=None):
        low, high, half_, middle, up, down, *_ = self.at(x)
        low, high, half_ = low + inset, high - inset, max(half_ - inset, 0.004)
        if high - low < 0.008:
            low, high = middle - 0.004, middle + 0.004
        middle = min(max(middle, low + 0.002), high - 0.002)
        t = np.linspace(-math.pi / 2, 1.5 * math.pi, 1441)
        c, s = np.cos(t), np.sin(t)
        y = half_ * np.sign(c) * np.abs(c) ** np.where(s > 0, 1, 2 / down)
        z = middle + np.where(s > 0, (high - middle) * np.abs(s) ** (2 / up), -(middle - low) * np.abs(s) ** (2 / down))
        run = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(z)))]
        n = count or self.count
        u = np.linspace(0, run[-1], n + 1)[:-1]
        return np.c_[np.interp(u, run, y), np.interp(u, run, z)]


def coloured(bm, look):
    o = add(bm, None)
    o.data.materials.clear()
    o.data.materials.append(bpy.data.materials[look])
    return o


def canopy(shell, panes, sill, wall=0.034, glass=0.012, frame="M_Boya", rails=(), back=None, front=None):
    """Kanopi: shell dış yüzü; panes: [(yandan görünüş çizgisi, kemik)] camlar; sill: çerçevenin yandan kapalı çizgisi (altı gövdeye oturur). Camlar dışında kalan yer çerçevedir.
    rails: [(x, z)] iç ray; back: sabit ön camın arka sınırı (x); önü gövdede kalır, arkası Canopy kemiğiyle açılır.
    front: ön camın üstten görünüş çizgisi (düz ön cam)."""
    outer = shell.mesh
    for line, bone in panes:
        dress(kabuk.pane(outer(0.003), outer(0.003 + glass), [prism("yan", line, -2, 2)]), "M_KanopiCam", bone)
    if front:
        dress(kabuk.pane(outer(0.003), outer(0.003 + glass), [prism("ust", front, sill_low(sill), 30)]), "M_KanopiCam")
    whole = coloured(outer(0.0), frame)
    boolean(whole, coloured(outer(wall), "M_CamKenar"))
    boolean(whole, coloured(prism("yan", sill, -2, 2), "M_CamKenar"), "INTERSECT")
    for line, _ in panes:
        boolean(whole, coloured(prism("yan", line, -2, 2), "M_CamKenar"))
    if front:
        boolean(whole, coloured(prism("ust", front, sill_low(sill), 30), "M_CamKenar"))
    pieces = [(whole, "Canopy")]
    if back is not None:  # sabit ön cam çerçevesi ayrılır
        fixed = bpy.data.objects.new("on_cam", whole.data.copy())
        bpy.context.scene.collection.objects.link(fixed)
        big = lambda a, b: coloured(bicim_box(a, b, -3, 3, -5, 40), "M_CamKenar")
        boolean(whole, big(back - 40, back - 0.003), "INTERSECT")
        boolean(fixed, big(back + 0.003, back + 40), "INTERSECT")
        pieces.append((fixed, "Root"))
    looks_ = [frame, "M_CamKenar"]
    for o, bone in pieces:
        kind = [looks_.index(o.data.materials[p.material_index].name) for p in o.data.polygons]
        dress(o, (looks_, lambda p, kind=kind: kind[p.index]), bone)
    tree = shell.skin()
    for line, bone in panes:
        for s in (1, -1):
            for run in split_line(line, shell):
                p = drape(tree, "yan", run, s, 0.0015, closed=False)
                if len(p) > 5:
                    bead(p, 0.006, "M_Fitil", sides=5, bone=bone)
    for s in (1, -1):
        if len(rails) > 1:
            bead(kabuk.curve([V(x, s * (shell.at(x)[2] - 0.045), z) for x, z in rails], 4), 0.018, "M_CamKenar", bone="Canopy")
    return shell


def skin_of(o, both=False):
    """Parçanın yüzünün ışın ağacı. both: sağ yandaki eşiyle birlikte."""
    points, faces = [v.co.copy() for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]
    if both:
        n = len(points)
        points += [other(p) for p in points]
        faces += [tuple(n + i for i in f[::-1]) for f in faces]
    return BVHTree.FromPolygons(points, faces)


def drop(o, *looks_):
    """Parçadan adı verilen malzemelerin yüzlerini atar."""
    slots = {i for i, m in enumerate(o.data.materials) if m and m.name.startswith(looks_)}
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in slots], context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def sheet_quad(p, look, bone="Root"):
    """İki yüzü de görünen dört köşeli yaprak."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(q) for q in p]), bm.faces.new([bm.verts.new(q) for q in p][::-1])
    return add(bm, look, bone=bone)


def inside(o, body, dome, hud=True):
    """Eski kokpitten yalnız yeni gövdenin ve camın içinde kalanı bırakır: burun yuvasının parçaları ve dışarı taşan düğmeler atılır."""
    drop(o, "M_YuvaBeyaz", "M_YuvaKutu", *(() if hud else ("M_HUD",)))
    trees = [body.skin(), dome.skin()]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seen, gone = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        stack, own = [v], []
        seen.add(v)
        while stack:
            a = stack.pop()
            own.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b)
                    stack.append(b)
        low, high = [min(p.co[k] for p in own) for k in range(3)], [max(p.co[k] for p in own) for k in range(3)]
        if max(high[k] - low[k] for k in range(3)) > 0.30:
            continue
        s = 1 if low[1] + high[1] > 0 else -1
        c = V((low[0] + high[0]) / 2, high[1] if s > 0 else low[1], high[2])
        if all(t.ray_cast(c, V(0, s, 0))[0] is None for t in trees) or all(t.ray_cast(c, V(0, 0, 1))[0] is None for t in trees):
            gone += own
    bmesh.ops.delete(bm, geom=gone, context="VERTS")
    bm.to_mesh(o.data)
    bm.free()


def room(rows):
    """Eski panelin sığması gereken yer: kanopinin içi ve onun altındaki boşluk (interior'un front'u)."""
    return Shell([(x, low - 1.2, high, half, middle, a, 8) for x, low, high, half, middle, a, _ in rows], 48, .1)


def sill_low(sill):
    return min(z for _, z in sill) - 0.05


def split_line(line, shell):
    """Çizginin kanopinin içinde kalan parçaları."""
    out, run = [], []
    for x, z in line:
        inside = shell.x[0] < x < shell.x[-1] and shell.at(x)[0] < z < shell.at(x)[1] - 0.02
        if inside:
            run.append((x, z))
        elif run:
            out.append(run)
            run = []
    if run:
        out.append(run)
    return [r for r in out if len(r) > 1]


# --- Gövde kesitleri ---
def keel(x, zb, zt, w, zc, p7=None, p8=None, p9=None, e=0.004, low=None):
    """Burnun yanında keskin kenar olan kesit (11 nokta): alt orta, altta dört, kenar (iki), üstte üç, tepe. w, zc kenarın yeri."""
    h, d = zt - zc, zc - zb
    low = low or [(0.62 * w, zb + 0.02 * d), (0.80 * w, zb + 0.46 * d), (0.925 * w, zb + 0.82 * d), (0.968 * w, zb + 0.93 * d)]
    p7, p8, p9 = p7 or (0.90 * w, zc + 0.34 * h), p8 or (0.68 * w, zc + 0.72 * h), p9 or (0.37 * w, zc + 0.955 * h)
    return (x, (0, zb, 0.3), (*low[0], 0.16 * min(1, w / 0.5) + 0.01), (*low[1], 0.2), (*low[2], 0.1), (*low[3], 0.04), (w, zc - e, 0.003), (w, zc + e, 0.003), (*p7, 0.2), (*p8, 0.2), (*p9, 0.2), (0, zt, 0.3))


def slice_(x, belly, p1, p2, p3, p4, edge, p7, p8, p9, top, e=0.003, r=(0.14, 0.14, 0.3, 0.10, 0.3, 0.3, 0.25)):
    """Kanada bağlanan gövde kesiti. edge: (y, alt z, üst z) kanat dibi."""
    y, low, high = edge
    return (x, (0, belly, 0.3), (*p1, r[0]), (*p2, r[1]), (*p3, r[2]), (*p4, r[3]), (y, low, e), (y, high, e), (*p7, r[4]), (*p8, r[5]), (*p9, r[6]), (0, top, 0.3))


def tub(rows, floor, x0, x1, step=0.08):
    """Kokpit oyuğunun kalıbı: gövde kesitlerinin floor'un altında kalan köşeleri tabana dizilir. rows modelin ekseninde."""
    rows = sorted(rows, key=lambda r: r[0])
    k0 = max([i for i, r in enumerate(rows) if r[0] <= x0], default=0)
    k1 = min([i for i, r in enumerate(rows) if r[0] >= x1], default=len(rows) - 1)
    own = rows[k0:k1 + 1]
    k = max(max((i + 1 for i, p in enumerate(r[1:]) if p[1] < floor + 0.03), default=1) for r in own)
    made = []
    for r in own:
        wall = r[1 + k]
        made.append((r[0], *[((wall[0] - 0.03) * i / max(k - 1, 1), floor, 0.05) for i in range(max(k, 2))], *r[1 + k:]))
    return Loft(made, step, fill=2, arc=4)


# --- Yandaki hava alığı ---
def corner_ring(corners, radii, arc=5, side=12):
    """Köşeleri yuvarlatılmış dörtgen halka (uzayda): iç üst, dış üst, dış alt, iç alt. Her halka aynı sayıda noktadır."""
    c, out = [V(p) for p in corners], []
    n = len(c)
    def ends(i):
        p, q, s = c[i - 1], c[i], c[(i + 1) % n]
        a, b = p - q, s - q
        w = min(radii[i], 0.48 * a.length, 0.48 * b.length)
        return q + a.normalized() * w, q, q + b.normalized() * w
    for i in range(n):
        a, q, b = ends(i)
        out += [a * (1 - t) ** 2 + q * (2 * t * (1 - t)) + b * (t * t) for t in (k / arc for k in range(arc + 1))]
        nxt = ends((i + 1) % n)[0]
        out += [b.lerp(nxt, k / side) for k in range(1, side)]
    return out


def round_ring(at, r, arc=5, side=12):
    """Dörtgen halkayla aynı sırada, çember üstünde noktalar."""
    x, y, z = at
    out = []
    for i in range(4):
        mid = math.radians(135 - 90 * i)
        a0, a1 = mid + math.radians(14), mid - math.radians(14)
        out += [V(x, y + r * math.cos(t), z + r * math.sin(t)) for t in (lerp(a0, a1, k / arc) for k in range(arc + 1))]
        out += [V(x, y + r * math.cos(t), z + r * math.sin(t)) for t in (lerp(a1, a1 - math.radians(62), k / side) for k in range(1, side))]
    return out


def side_intake(shell, lip, aft, duct, rounds, radii, lip_radii=None, wall=0.045, fan_r=None, bones_=("Fan_L", "Fan_R"), look="M_Boya", cut=None, outer=(0.0, 0.25, 0.5, 0.75, 0.90), deep=1, mirror=True, tail=()):
    """Dudağı uzayda dörtgen olan alık (sol, y+); sağı aynalanır. Dış kaporta ile iç kanal tek kapalı kabuktur.
    lip, aft: dudağın ve kaportanın gövdeye karıştığı yerin köşeleri (iç üst, dış üst, dış alt, iç alt); duct: [(köşeler, yarıçaplar)]; rounds: [(x, y, z, r)] son halkada fan durur.
    shell: kanalın geçtiği gövde (kanal cut'tan geride ondan da kesilir). tail: kaportanın aft'tan geriye uzayan halkaları, arkadan öne (motor gövdesi)."""
    mix = lambda a, b, t: [V(p).lerp(V(q), t) for p, q in zip(a, b)]
    lip_radii = lip_radii or radii
    rad = lambda t: [lerp(a, b, t) for a, b in zip(radii, lip_radii)]
    def shrink(pts, d):  # köşeler kenarlara koşut kayar
        c, out = [V(p) for p in pts], []
        for i in range(4):
            a, b = (c[i - 1] - c[i]).normalized(), (c[(i + 1) % 4] - c[i]).normalized()
            s = max(0.35, a.cross(b).length)
            out.append(c[i] + (a + b) * (d / s))
        return out
    shell_rings = (list(tail) or [corner_ring([p - V(0.05, 0, 0) for p in shrink(aft, 0.016)], rad(0))]) + [corner_ring(mix(aft, lip, t), rad(t)) for t in outer]
    front, mouth = corner_ring(lip, rad(1)), corner_ring(shrink(lip, wall), rad(1))
    middle = [(p + q) / 2 for p, q in zip(front, mouth)]
    back = lambda d: V(-d, 0, 0)
    k_ = wall / 0.048
    edge = [[m + (p - m) * k + back(d * k_) for m, p in zip(middle, front)] for k, d in ((1.0, 0.030), (0.92, 0.012), (0.62, 0.003))] + [[m.copy() for m in middle]] + [[m + (p - m) * k + back(d * k_) for m, p in zip(middle, mouth)] for k, d in ((0.62, 0.003), (0.92, 0.012), (1.0, 0.030))]
    b, (s1, r1) = shrink(lip, wall * 1.08), duct[0]
    inner = [corner_ring(mix(b, s1, t), [lerp(p, q, t) for p, q in zip(rad(1), r1)]) for t in (0.33, 0.66)] + [corner_ring(s1, r1)]
    for (p, rp), (q, rq) in zip(duct, duct[1:]):
        inner += [corner_ring(mix(p, q, 0.5), [(a + c) / 2 for a, c in zip(rp, rq)]), corner_ring(q, rq)]
    inner += [round_ring(c[:3], c[3]) for c in rounds]
    rows = shell_rings + edge + inner
    def skin(rows, close, looks_, first=0):
        bm = bmesh.new()
        made = [[bm.verts.new(p) for p in r] for r in rows]
        slots = []
        for k, (p, q) in enumerate(zip(made, made[1:])):
            for i in range(len(p)):
                j = (i + 1) % len(p)
                slots.append((bm.faces.new((p[i], q[i], q[j], p[j])), 1 if k > first else 0))
        if close:
            for i in range(len(made[0])):
                j = (i + 1) % len(made[0])
                slots.append((bm.faces.new((made[-1][i], made[0][i], made[0][j], made[-1][j])), 1))
        else:
            bm.faces.new(made[0]), bm.faces.new(made[-1][::-1])
        bm.faces.index_update()
        for f, s in slots:
            f.material_index = s
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new("alik")
        bm.to_mesh(mesh)
        bm.free()
        for name in looks_:
            mesh.materials.append(bpy.data.materials[name])
        o = bpy.data.objects.new("alik", mesh)
        bpy.context.scene.collection.objects.link(o)
        return o
    o = skin(rows, True, (look, "M_HavaKanali"), len(shell_rings) + len(edge) + deep)
    parts.append((o, "Root"))
    if mirror:
        twin(o)
    if shell is not None:
        for s in (1, -1) if mirror else (1,):
            grown = []
            for ring_ in inner[1 if cut is None else cut:]:
                c = sum(ring_, V(0, 0, 0)) / len(ring_)
                grown.append([V(p.x, s * (c.y + (p.y - c.y) * 1.012), c.z + (p.z - c.z) * 1.012) for p in ring_])
            boolean(shell, skin(grown, False, ("M_HavaKanali", "M_HavaKanali")))
    x, y, z, r = rounds[-1]
    for s, bone in ((1, bones_[0]), (-1, bones_[-1])) if mirror else ((1, bones_[0]),):
        fan((x + 0.02, s * y, z), fan_r or r * 0.995, bone)
    return o


# --- Yolcu motoru ---
def twin(o, bone="Root"):
    """Parçanın sağ yandaki eşi."""
    copy = o.data.copy()
    copy.transform(Matrix.Diagonal((1, -1, 1, 1)))
    copy.flip_normals()
    e = bpy.data.objects.new(o.name + "_R", copy)
    bpy.context.scene.collection.objects.link(e)
    parts.append((e, bone))
    return e


def turbofan(at, r, outer, inner, fan_x, side="", blades=24, core=None, look="M_Boya", lip="M_MotorDudak", spin=True):
    """at: motorun ekseni (x dudakta); outer, inner: (x, alt, üst, yarı en) kesitleri, x dudaktan geriye eksi. r pervanenin yarıçapı; core: çekirdek kaportasının ve koninin (x, yarıçap) çizgisi."""
    x, y, z = at
    rows = lambda table: Shell([(x + a, z + low, z + high, w, z + (low + high) / 2, 2, 2, 0, y) for a, low, high, w in table], 72, 0.25)
    first = len(parts)
    o = intake(rows(outer), rows(inner), lambda *_: 0.0, look, "M_HavaKanali", lip=0.05 * r, fade=0.3, seen=0.06 * r)
    me = o.data
    me.materials.append(bpy.data.materials[lip])
    front = x + outer[0][0]
    for p in me.polygons:  # dudak parlak metaldir
        if p.center.x > front - 0.16 * r and p.material_index == 0:
            p.material_index = 2
    parts.append((o, "Root"))
    tag(o, 4)
    c, n = (x + fan_x, y, z), side + "_L"
    big_fan(c, r, "Fan" + n, blades)
    if core:
        lathe([(0, core[0][0])] + [(b, a) for a, b in core] + [(0, core[-1][0])], at, "M_EgzozMetal", axis=(1, 0, 0), sides=48)
        kabuk.hoop([(core[0][1] * 1.0, core[0][0]), (r, core[0][0]), (r, core[0][0] - 0.06), (core[0][1], core[0][0] - 0.06)], at, "M_MotorIc", axis=(1, 0, 0), sides=48)
    for o, b in list(parts[first:]):
        twin(o, b.replace("_L", "_R"))
    bones["Fan" + side + "_R"] = ("Root", (c[0], -c[1], c[2]))


def big_fan(at, r, bone, blades=24, hub=0.30):
    """Geniş palli fan: kıvrık bıçaklar, sarmal işaretli koni, arkada kılavuz kanatlar."""
    x, y, z = at
    bones[bone] = ("Root", tuple(at))
    lathe([(0, 0.62 * r), (0.05 * r, 0.60 * r), (0.16 * r, 0.42 * r), (0.26 * r, 0.16 * r), (hub * r, 0), (hub * r, -0.22 * r), (0, -0.22 * r)], at, "M_FanGobek", axis=(1, 0, 0), sides=36, bone=bone)
    spiral = [V(x + (0.60 - 0.60 * t) * r + 0.004, y + (0.035 + 0.27 * t ** 0.8) * r * math.cos(5 * t), z + (0.035 + 0.27 * t ** 0.8) * r * math.sin(5 * t)) for t in np.linspace(0.03, 0.75, 14)]
    bead(spiral, 0.018 * r, "M_Beyaz", bone=bone, sides=5, flat=0.4)
    for k in range(blades):
        turn = Matrix.Translation(at) @ Matrix.Rotation(2 * math.pi * k / blades, 4, "X")
        bm, rows = bmesh.new(), []
        for q, w, deg, sweep in ((hub, 0.13, 35, 0), (0.5, 0.17, 45, 0.02), (0.72, 0.20, 55, 0.0), (0.90, 0.19, 62, -0.03), (0.99, 0.17, 65, -0.05)):
            c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            rows.append([bm.verts.new((sweep * r + (dx * c - dt * s) * r, q * r, (dx * s + dt * c) * r)) for dx, dt in ((w / 2, 0), (0, 0.010), (-w / 2, 0), (0, -0.010))])
        for a, b in zip(rows, rows[1:]):
            for i in range(4):
                bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
        bm.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        add(bm, "M_FanBicak", bone=bone, move=turn)
    for k in range(28):
        turn = Matrix.Translation((x - 0.42 * r, y, z)) @ Matrix.Rotation(2 * math.pi * k / 28, 4, "X") @ Matrix.Rotation(0.25, 4, "Y")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, 0.66 * r, 0)) @ Matrix.Diagonal((0.22 * r, 0.70 * r, 0.016 * r, 1)))
        add(bm, "M_FanStator", move=turn)


# --- Pervane ---
def propeller(at, r, n, rows, spinner, bone="Prop", twist=(58, 22), tip=0.0, look="M_PervaneSiyah", way=1):
    """rows: (yarıçap payı, veter m, geriye süpürme m); spinner: (x, yarıçap) burun konisi. twist: dipteki ve uçtaki açı (derece). tip: ucundaki renkli bandın boyu."""
    bones[bone] = ("Root", tuple(at))
    lathe([(0, spinner[0][0])] + [(b, a) for a, b in spinner[1:]] + [(0, spinner[-1][0])], at, "M_PervaneGobek", axis=(1, 0, 0), sides=40, bone=bone)
    for k in range(n):
        turn = Matrix.Translation(at) @ Matrix.Rotation(2 * math.pi * k / n, 4, "X")
        for look_, a, b in ((look, 0, 1 - tip / r), ("M_PervaneUc", 1 - tip / r, 1)) if tip else ((look, 0, 1),):
            first, table = len(parts), []
            qs = sorted({q for q, *_ in rows if a <= q <= b} | {max(a, rows[0][0]), b} | {float(q) for q in np.linspace(max(a, rows[0][0]), b, 10)})
            for q in qs:
                c = float(np.interp(q, [v[0] for v in rows], [v[1] for v in rows]))
                sweep = float(np.interp(q, [v[0] for v in rows], [v[2] for v in rows]))
                deg = math.radians(lerp(*twist, ((q - rows[0][0]) / (1 - rows[0][0])) ** 0.75))
                d = V(math.sin(deg), 0, -way * math.cos(deg))  # ön kenar ileri ve dönüş yönüne bakar
                m = V(-sweep, q * r, 0)
                table.append((m + d * (0.45 * c), m - d * (0.55 * c), lerp(0.20, 0.06, min(1, (q - rows[0][0]) * 1.6)), V(math.cos(deg), 0, way * math.sin(deg)), 0.0, 1.0, 0.0))
            bm_first = len(parts)
            o = slab(table, look_, bone, "kalin", points=9)
            for made, _ in parts[bm_first:]:
                made.data.transform(turn)
                made.data.attributes.remove(made.data.attributes["ada"])
    return bones[bone]


def looks_more(paint, light=(0.62, 0.63, 0.61)):
    """Yolcu ve pervaneli uçaklara özgü malzemeler."""
    looks(paint, light)
    for name, *values in (("M_MotorDudak", (0.70, 0.70, 0.71), 0.16, 1.0), ("M_PervaneSiyah", (0.018, 0.018, 0.019), 0.42), ("M_PervaneUc", (0.62, 0.62, 0.60), 0.4), ("M_PervaneGobek", paint, 0.32), ("M_KabinCam", (0.02, 0.024, 0.03), 0.06, 0.2),
                          ("M_KabinCerceve", (0.50, 0.51, 0.52), 0.35, 0.4), ("M_Zeytin", (0.085, 0.095, 0.045), 0.6)):
        relook(name, *values)


def windows(tree, xs, z, w=0.23, h=0.33, sides=(1, -1)):
    """Kabin pencereleri: çerçeve ve cam, gövdenin yüzüne serilir."""
    for s in sides:
        for x in xs:
            for grow_, look, lift in ((0.035, "M_KabinCerceve", 0.003), (0.0, "M_KabinCam", 0.006)):
                patch(tree, "yan", rounded_box(x, z, w / 2 + grow_, h / 2 + grow_), look, s, lift)


def rounded_box(x, z, a, b, k=0.62):
    """Az köşeli yuvarlak dikdörtgen (sekiz köşe)."""
    return [(x + a, z - k * b), (x + a, z + k * b), (x + k * a, z + b), (x - k * a, z + b), (x - a, z + k * b), (x - a, z - k * b), (x - k * a, z - b), (x + k * a, z - b)]


# --- Boya ---
class Tags:
    """save() boya adalarını dört türle bilir; motor kaportası da eklenir."""

    def __init__(self, atlas):
        self.atlas = atlas

    def __getattr__(self, name):
        return getattr(self.atlas, name)

    def unwrap(self, o, slot, tags):
        self.atlas.unwrap(o, slot, TAGS)


def extents(ada, sides=None):
    """Boyalı parçaların sınırları: ((x0, x1), (y0, y1), (z0, z1))."""
    low, high = np.full(3, 9e9), np.full(3, -9e9)
    for o, _ in parts:
        if o.get("kendi_dokusu") or not any(m and m.name == "M_Boya" for m in o.data.materials):
            continue
        mark = o.data.attributes.get("ada")
        own = mark.data[0].value if mark and len(mark.data) else 0
        if not len(o.data.vertices):
            print("UYARI boş parça:", o.name, _)
            continue
        if own != ada:
            continue
        co = np.empty(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        low, high = np.minimum(low, co.min(0)), np.maximum(high, co.max(0))
    return [(low[k] - 0.04, high[k] + 0.04) for k in range(3)] if low[0] < 1e9 else None


def outline(c, surface, k=1, swap=False):
    """Oynar yüzeylerin aralıkları, kirişler, kaburgalar, perçinler (kanadın kendi adasında). k: 1 sol, -1 sağ."""
    P = (lambda q, x: (x, q)) if swap else (lambda q, x: (k * q, x))
    size = 0.0034
    q0, q1 = surface.span
    wide = q1 - q0
    for m in surface.moving:
        (a, b), (xa, xb) = m["q"], m["x"]
        ends = [surface.at(q)[1 if m["where"] == "arka" else 0].x for q in (a, b)] if m["where"] != "ust" else list(m["back"])
        c.groove([P(a, ends[0]), P(a, xa), P(b, xb), P(b, ends[1])], 0.006 if wide < 9 else 0.012, 2.2, m["where"] == "ust")
        for q in np.arange(a + 0.3, b - 0.1, max(0.4, 0.09 * wide)):
            c.rivets([P(q, surface.on(m, q) + (-0.05 if m["where"] == "arka" else 0.05)), P(q, float(np.interp(q, (a, b), ends)) * 0.92 + surface.on(m, q) * 0.08)], 0.05, size, 0.28)
    lines = lambda q, s: lerp(surface.at(q)[0].x, surface.at(q)[1].x, s)
    qs = [q for q in surface.q]
    for s in (0.16, 0.40, 0.62):  # kirişler
        line = [P(q, lines(q, s)) for q in qs]
        c.groove(line, 0.0034, 1.0)
        c.rivets(line, 0.046, size, 0.28, False, 0.013)
        c.rivets(line, 0.046, size, 0.28, False, -0.013)
    for i, q in enumerate(np.arange(q0 + 0.05 * wide, q1, max(0.45, 0.075 * wide))):  # kaburgalar
        line = [P(q, lines(q, 0.05)), P(q, lines(q, 0.70))]
        c.rivets(line, 0.05, size, 0.26)
        if i % 3 == 1:
            c.groove(line, 0.0032, 0.9)


def panel_grid(c, box, rng, pitch=(1.1, 0.42), size=(0.34, 0.24), share=0.55):
    """Gövdeye serpilmiş bakım kapakları. box: (a0, a1, b0, b1)."""
    a0, a1, b0, b1 = box
    for a in np.arange(a0 + 0.5 * pitch[0], a1, pitch[0]):
        for b in np.arange(b0 + 0.5 * pitch[1], b1, pitch[1]):
            if rng.random() < share:
                hatch(c, a + rng.uniform(-0.25, 0.25) * pitch[0], b + rng.uniform(-0.15, 0.15) * pitch[1], size[0] * rng.uniform(0.7, 1.25), size[1] * rng.uniform(0.75, 1.2))


def frame_lines(c, xs, b0, b1, strings=(), pitch=0.046, width=0.0034, seams=1):
    """Gövde kaburgaları (dikey) ve kuşakları (yatay). seams: kaç kaburgada bir sac eki."""
    lo, hi = (b0, b1) if not callable(b0) else (None, None)
    for i, x in enumerate(xs):
        a, b = (lo, hi) if lo is not None else (b0(x), b1(x))
        if i % seams == 0:
            c.groove([(x, a), (x, b)], width, 1.05)
            c.rivets([(x - 0.014, a), (x - 0.014, b)], pitch, 0.0034, 0.28)
        c.rivets([(x + 0.014, a), (x + 0.014, b)], pitch, 0.0034, 0.28)
    for (xa, za), (xb, zb), seam in strings:
        if seam:
            c.groove([(xa, za), (xb, zb)], width, 1.0)
        c.rivets([(xa, za + 0.013), (xb, zb + 0.013)], pitch, 0.0034, 0.28)


def coat(folder, name, spec, draw, views=(), seed=11, share=1.0):
    """Adaları parçaların sınırından kurar ve boyar. draw: ada adı -> çizim işlevi(tuval, yan); eksik ada boş kalır. views: ek adalar."""
    islands = []
    def island(n, view, axes, box, flip_):
        islands.append((n, view, axes, box[axes[0]], box[axes[1]], flip_, draw.get(n, lambda c, s: None)))
    body = extents(0)
    if body:
        island("sol", "sol", (0, 2), body, True)
        island("sag", "sag", (0, 2), body, False)
        island("ust", "ust", (0, 1), body, False)
        island("alt", "alt", (0, 1), body, False)
        if draw.get("on"):
            island("on", "on", (1, 2), body, True)
    for ada, n in ((2, "kanat"), (1, "stab"), (4, "motor")):
        box_ = extents(ada)
        if box_ and ada == 4:
            island("motor_sol", "sol", (0, 2), box_, True)
            island("motor_sag", "sag", (0, 2), box_, False)
        if box_:
            island(n + "_ust", "ust", (1, 0), box_, True)
            island(n + "_alt", "alt", (1, 0), box_, False)
    fin = extents(3)
    if fin:
        island("dik_sol", "sol", (0, 2), fin, True)
        island("dik_sag", "sag", (0, 2), fin, False)
    return Tags(paint_wide(folder, name, islands, spec, seed))


def drawn_lines(name):
    """Çizimden okunan panel çizgileri (Araclar/ucak_<tür>.json)."""
    path = os.path.join(HERE, name + ".json")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def limits(line):
    a, b = [p[0] for p in line], [p[1] for p in line]
    return min(a), max(a), min(b), max(b)


# --- Askıdaki yükler ---
def missile(at, long, r, bone="Root", look="M_FuzeGri", nose=.35, seeker=False, front=(0, 0, 0), back=(0, 0, 0), bands=True, mirror=True):
    """Füze: gövde, kanatlar, kuşaklar. front, back: kanatçıkların (öne pay, boy, açıklık)."""
    h = long / 2
    line = [(0, h)] + [(r * math.sin(math.pi / 2 * t) ** .8, h - nose * (1 - math.cos(math.pi / 2 * t)) ** .9) for t in np.linspace(.15, 1, 7)]
    if seeker:
        lathe([(0, h), (.55 * r, h - .2 * r), (.82 * r, h - .7 * r), (.84 * r, h - 1.3 * r)], at, "M_AraciCam", axis=(1, 0, 0), sides=22, bone=bone, mirror=mirror)
        line = [(.84 * r, h - 1.3 * r), (.95 * r, h - 2.4 * r), (r, h - 4.4 * r)]
    lathe(line + [(r, -h + .02), (.93 * r, -h), (.6 * r, -h), (.55 * r, -h + .05), (0, -h + .05)], at, look, axis=(1, 0, 0), sides=28, bone=bone, mirror=mirror)
    for f, w, ink in ((.40, .035, "M_BantSari"), (-.12, .04, "M_BantKahve")) if bands else ():
        kabuk.hoop([(r * 1.004, f * h + w), (r * 1.004, f * h), (r * .97, f * h), (r * .97, f * h + w)], at, ink, axis=(1, 0, 0), sides=28, bone=bone, mirror=mirror)
    for (c, w, b), sweep in ((front, .5), (back, .35)):
        for k in range(4) if w else ():
            m = Matrix.Translation(at) @ Matrix.Rotation(math.pi / 4 + k * math.pi / 2, 4, "X")
            sheet([(c + w / 2, r * .9), (c + w / 2 - sweep * w, r + b), (c - w / 2, r + b), (c - w / 2, r * .9)], -.0035, .0035, "y", look, move=m, bone=bone, mirror=mirror)


def bomb(at, long, r, bone, look="M_Zeytin", fins=.11, mirror=True):
    """Genel maksatlı bomba: ortası şişkin gövde, dört kuyruk levhası."""
    h = long / 2
    line = [(0, h), (.22 * r, h - .02), (.30 * r, h - .10), (.62 * r, h - .32), (.90 * r, h - .62), (r, h - .95), (r, .05), (.93 * r, -.25 * long), (.72 * r, -.36 * long), (.55 * r, -h), (0, -h)]
    lathe(line, at, look, axis=(1, 0, 0), sides=28, bone=bone, mirror=mirror)
    kabuk.hoop([(.66 * r, h - .32), (.72 * r, h - .38), (.66 * r, h - .38), (.60 * r, h - .32)], at, "M_BantSari", axis=(1, 0, 0), sides=28, bone=bone, mirror=mirror)
    for k in range(4):
        m = Matrix.Translation(at) @ Matrix.Rotation(math.pi / 4 + k * math.pi / 2, 4, "X")
        sheet([(-.30 * long, .7 * r), (-.42 * long, r + fins), (-h, r + fins), (-h, .5 * r)], -.004, .004, "y", look, move=m, bone=bone, mirror=mirror)


def pylon(y, x0, x1, top, low, w=.045, lean=.35, bone="Root", look="M_BoyaParca", rack=True):
    """Kanat altı askısı: önü arkaya yatık levha, altında tutucu."""
    hull([(x0, y + w * k, top) for k in (-1, 1)] + [(x1, y + w * k, top) for k in (-1, 1)] + [(x0 - lean, y + w * k, low) for k in (-1, 1)] + [(x1 + .12, y + w * k, low) for k in (-1, 1)] + [(x0 + .07, y, top), (x0 - lean + .07, y, low)], look, sym=False, mirror=True, bevel=.012, bone=bone)
    if rack:
        for x in (lerp(x0 - lean, x1, .30), lerp(x0 - lean, x1, .70)):
            box(x - .03, x + .03, y - w * 1.25, y + w * 1.25, low - .05, low + .02, "M_BoyaKoyu", bevel=.008, bone=bone, mirror=True)


# --- İşaretler ---
def star(c, x, z, r, ink, strength=.92):
    pts = []
    for k in range(10):
        a, q = math.pi / 2 + math.pi * k / 5, r if k % 2 == 0 else .382 * r
        pts.append((x + q * math.cos(a), z + q * math.sin(a)))
    c.fill(pts, ink, strength)


def star_bar(c, x, z, r, ink, strength=.85, turn=False):
    """Yıldızlı ve kanatlı işaret, tek tonda. turn: yatay ekseni y olan adada."""
    g = r * .22
    ring = lambda q, n=40: [(x + q * math.cos(a), z + q * math.sin(a)) for a in (2 * math.pi * k / n for k in range(n))]
    where = c.window([(x - 2.1 * r, z - 1.05 * r), (x + 2.1 * r, z + 1.05 * r)], 3)
    if where is None:
        return
    yy, xx = np.mgrid[where[0], where[1]].astype(np.float32) + 0.5
    cx, cz = c.px(x, z)
    u, v = (xx - cx) / c.s / r, (yy - cz) / c.s / r
    edge = lambda q: np.clip(q * r * c.s + .5, 0, 1)
    disc, bar = edge(1 - np.hypot(u, v)), edge(np.minimum(2 - np.abs(u), .25 - np.abs(v)))
    five = []
    for k in range(10):
        a, q = math.pi / 2 + math.pi * k / 5, 1 if k % 2 == 0 else .382
        five.append((x + q * r * .98 * math.cos(a), z + q * r * .98 * math.sin(a)))
    inside = c.inside(five, where).astype(np.float32)
    frame = edge(np.minimum(2.12 - np.abs(u), .37 - np.abs(v))) * (1 - bar)
    c.paint(np.clip(np.maximum(disc * (1 - inside), np.where(np.hypot(u, v) > 1, frame, 0)), 0, 1), where, ink, strength)


def rings(c, x, z, table, strength=.92):
    """İç içe daireler: [(yarıçap, renk)]."""
    for q, ink in table:
        c.fill([(x + q * math.cos(a), z + q * math.sin(a)) for a in (2 * math.pi * k / 56 for k in range(56))], ink, strength)


def triangle(c, x, z, h=.20):
    """Koltuk uyarı üçgeni (ucu aşağı)."""
    red, white = (.42, .03, .02), (.62, .62, .60)
    c.fill([(x - .58 * h, z + .5 * h), (x + .58 * h, z + .5 * h), (x, z - .5 * h)], red, .9)
    c.fill([(x - .42 * h, z + .40 * h), (x + .42 * h, z + .40 * h), (x, z - .32 * h)], white, .9)
    c.text("TEHLİKE", x, z + .22 * h, .10 * h, red, .95)


# --- Boya yerleşimi ---
def shelf(islands, wide, tall, gap=8, top=420, least=36):
    """govde_ortak.pack gibi; büyük uçaklar için daha küçük ölçeğe de iner."""
    order = sorted(islands, key=lambda i: -(i[4][1] - i[4][0]))
    scale = top
    while scale >= least:
        x = y = high = 0
        at = {}
        for name, _, _, a, b, *_ in order:
            w, h = int((a[1] - a[0]) * scale) + gap, int((b[1] - b[0]) * scale) + gap
            if x + w > wide:
                x, y, high = 0, y + high, 0
            if w > wide or y + h > tall:
                break
            at[name], x, high = (x // 2 * 2, y // 2 * 2), x + w, max(high, h)
        if len(at) == len(islands):
            return scale, at
        scale -= max(1, scale // 90)
    raise ValueError("adalar sığmıyor")


def paint_wide(folder, name, islands, spec, seed=1, wide=8192, tall=8192):
    """govde_ortak.paint'in, motor adalarını da bilen hâli."""
    scale, at = shelf(islands, wide, tall)
    atlas = kabuk.Atlas(wide, scale, [kabuk.Island(n, v, axes, a, b, at[n], f) for n, v, axes, a, b, f, _ in islands], tall)
    plain = atlas.choose
    def choose(tag_, n):
        if tag_ == "motor":
            if abs(n.y) >= abs(n.z):
                return "motor_sol" if n.y > 0 else "motor_sag"
            return "motor_ust" if n.z > 0 else "motor_alt"
        return plain(tag_, n)
    atlas.choose = choose
    tree, jobs = seen_surface(), {}
    for n, *_, draw in islands:
        c = kabuk.Canvas(atlas.islands[n], scale)
        jobs[n] = (c, draw(c, 1 if n.endswith("sol") else 0) or [])
    with ThreadPoolExecutor(3) as pool:
        waits = {n: pool.submit(atlas.finish, c, tree, {**spec, "tints": tints}, seed) for n, (c, tints) in jobs.items()}
        out = {n: w.result() for n, w in waits.items()}
    paths = atlas.save(os.path.join(folder, "textures"), name, out)
    bpy.data.materials["M_Boya"].name = "eski_boya"
    fresh = kabuk.textured("M_Boya", paths)
    for o, _ in parts:
        for k, m in enumerate(o.data.materials):
            if m and m.name == "eski_boya":
                o.data.materials[k] = fresh
    bpy.data.materials.remove(bpy.data.materials["eski_boya"])
    print(f"BOYA {name}: metrede {scale} piksel")
    return atlas
