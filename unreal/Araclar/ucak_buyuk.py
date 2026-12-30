# Büyük uçakların (yolcu, nakliye, tanker) ortak parçaları: seyrek istasyonlu gövde, burun camları ve kokpit, yuvalar, kanat, kanat ucu, motor askısı, ray kaportası, boya.
# Ölçüler ucak_yolcu.py gibi dosyaların tablosundadır; tablolar burun ucunda x = 0, yerde z = 0 olan eksende yazılır.
from govde_ortak import bicim_box, cutter, opening
from ucak_ek import *  # noqa: F401,F403
from concurrent.futures import ThreadPoolExecutor

MODELS = {}
DONOR = "02_Hava_Araclari/Yolcu_Ucaklari/Yolcu_01/Yolcu_01.blend"  # koltukların ve panelin alındığı eski kokpit
DONOR_BOX, DONOR_EYE = ((15.0, -1.2, 3.6), (17.28, 1.2, 5.05)), (15.702, 0, 4.93)
DEGREES = {"Flap": ("Flap_Ac", 36), "Slat": ("Flap_Ac", 22), "Spoiler": ("Spoyler_Ac", 42), "Aileron": ("Kumanda_Yatis", 40), "Elevator": ("Kumanda_Yunuslama", 44), "Rudder": ("Kumanda_Sapma", 56)}
GREY = (.330, .345, .355)


class Far:
    """Işını gövdenin çok dışından başlatır: kabuk.drape'in başlangıç noktaları küçük gövdelere göredir."""

    def __init__(self, tree):
        self.tree = tree

    def ray_cast(self, at, way, *more):
        way = V(way)
        return self.tree.ray_cast(V(at) - way * 60, way, *more)


class Big(Shell):
    """Uzun gövde: istasyonlar seyrektir, fine aralıklarında sıklaşır. fine: (baş, son, adım)."""

    def __init__(self, rows, count=96, step=.6, fine=()):
        super().__init__(rows, count, step)
        x = np.unique(np.round(np.r_[self.x, np.concatenate([np.arange(a, b, s) for a, b, s in fine])] if fine else self.x, 4))
        self.x = x[np.r_[True, np.diff(x) > .0008]]
        self.wide = np.array([self.at(v)[2] for v in self.x])

    def skin(self, inset=0.0):
        return Far(super().skin(inset))

    def half(self, x):
        return np.interp(x, self.x, self.wide, left=0, right=0)

    def top(self, x):
        return np.interp(x, self.table[:, 0], self.table[:, 2])


class Hump(Big):
    """İki loblu gövde: alt lobun üstüne daha dar bir üst güverte oturur. lobes: (x, alt lobun tepesi, üst lobun yarıçapı)."""

    def __init__(self, rows, lobes, **how):
        super().__init__(rows, **how)
        self.lobes = np.array(sorted(lobes), float)

    def section(self, x, inset=0.0, count=None):
        a, b = self.lobes[0][0], self.lobes[-1][0]
        if not a < x < b:
            return super().section(x, inset, count)
        low, high, half, middle, up, down, *_ = self.at(x)
        crest, r = (float(np.interp(x, self.lobes[:, 0], self.lobes[:, k])) for k in (1, 2))
        low, high, half, crest, r = low + inset, high - inset, half - inset, crest - inset, r - inset
        t = np.linspace(-math.pi / 2, math.pi / 2, 721)
        z = (low + high) / 2 + (high - low) / 2 * np.sin(t)
        below = half * np.maximum(0, 1 - (np.maximum(middle - z, 0) / (middle - low)) ** down) ** (1 / down)
        above = half * np.maximum(0, 1 - (np.maximum(z - middle, 0) / (crest - middle)) ** 2) ** .5
        deck = np.sqrt(np.maximum(0, r * r - (z - (high - r)) ** 2))
        y = np.where(z < middle, below, (above ** 14 + np.where(z > high - 2 * r, deck, 0) ** 14) ** (1 / 14))
        y, z = np.r_[y, -y[::-1][1:]], np.r_[z, z[::-1][1:]]
        run = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(z)))]
        n = count or self.count
        u = np.linspace(0, run[-1], n + 1)[:-1]
        return np.c_[np.interp(u, run, y), np.interp(u, run, z)]


class Raw:
    """inside() için kaydırmasız ışın ağacı."""

    def __init__(self, shell):
        self.tree = Shell.skin(shell)

    def skin(self):
        return self.tree


def blunt(rows):
    """Burun ucu: ilk kesit düz bir kapak olmasın diye uç, ikinci kesite karekök eğrisiyle yuvarlanır."""
    (_, a, b, _), (x, l, h, w), m = rows[0][:4], rows[1][:4], (rows[0][1] + rows[0][2]) / 2
    out = []
    for f in (.0004, .01, .04, .10, .20, .36, .60):
        k = f ** .5
        n = lerp(m, (l + h) / 2, k)
        out.append((x * f, n - (h - l) / 2 * k, n + (h - l) / 2 * k, w * k))
    return out + list(rows[1:])


def pinch(rows, p, x):
    """Burnun ön camların olduğu yerde üstten daralması: üst köşelilik x çevresinde p'ye iner, uca ve kabine doğru 2'ye döner."""
    s = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(min(max((v - a) / (b - a), 0), 1))
    return [(*r[:4], None, 2 - (2 - p) * s(.25 * x, .85 * x, r[0]) * (1 - s(1.3 * x, 3.2 * x, r[0])), 2) for r in rows]


def bulge(X, Z, body, x0, x1, x2, x3, low, high, wide, middle, down=3.2):
    """Karın kaportası: gövdenin içinden yumuşakça çıkar, x1..x2 arasında tam kesittir, yine gövdeye girer."""
    at = lambda x: [float(np.interp(x, *zip(*sorted((r[0], r[k]) for r in body)))) for k in (1, 2, 3)]
    rows = []
    for a, b in ((x0, x1), (x3, x2)):
        for f in np.linspace(0, 1, 9):
            x, k = a + (b - a) * f, f * f * (3 - 2 * f)
            l, _, w = at(x)
            l = max(l + .14, low + .02)
            rows.append((x, lerp(l, low, k), lerp(l + .42 * (high - low), high, k), lerp(.50 * w, wide, k), lerp(l + .2 * (high - low), middle, k), 2, lerp(2, down, k)))
    return tube(X, Z, rows)


def tube(X, Z, rows):
    """(x, alt, üst, yarı en[, en geniş yer, üst köşelilik, alt köşelilik]) -> Shell satırı."""
    return [(X(r[0]), Z(r[1]), Z(r[2]), r[3], Z(r[4]) if len(r) > 4 and r[4] is not None else Z((r[1] + r[2]) / 2), *(r[5:7] if len(r) > 5 else (2, 2)), 0) for r in rows]


def seats(store, eye, size, body):
    """Eski kokpiti pilotun gözü eye'a gelecek biçimde alır. Dosyayı açtığı için ilk çağrılan işlevdir."""
    low, high = DONOR_BOX
    middle = [(a + b) / 2 for a, b in zip(low, high)]
    move = [e - m - (d - m) * size for e, m, d in zip(eye, middle, DONOR_EYE)]
    interior(os.path.join(store, DONOR), [(low, high, (move[0], 0, move[2]), size)], body)
    old = parts[0]
    parts.clear()
    return old


def bite(o, tool, how="DIFFERENCE", least_=.5):
    """boolean; çözücü sonucu boş ya da yarım bırakırsa kesiciyi bir milimetre kaydırıp yeniden dener."""
    whole, size = o.data.copy(), len(o.data.vertices)
    for k in range(6):
        tool.location = (.0011 * k, .0007 * k * (-1) ** k, .0009 * k)
        bpy.context.view_layer.update()
        boolean(o, tool, how)
        if len(o.data.vertices) > least_ * size:
            return o
        o.data = whole.copy()
    raise RuntimeError("oyma tutmadı")


def hollow(body, openings, x0, x1, inset, floor, lining="M_KokpitGri", look="M_Boya", coarse=2, gap=.012):
    """govde_ortak.cabin_shell'in büyük gövdeye uyanı: her pencere ayrı kesilir, çözücünün boş bıraktığı kesim yinelenir."""
    shell, inner = add(body.mesh(), None), body.mesh(inset, x0=x0, x1=x1, count=body.count // coarse, skip=coarse)
    bmesh.ops.recalc_face_normals(inner, faces=inner.faces)
    looks_ = [look, lining, "M_CamKenar"]
    def paint(o, name):
        o.data.materials.clear()
        o.data.materials.append(bpy.data.materials[name])
        return o
    paint(shell, look)
    bite(shell, paint(add(inner, None), lining))
    skin = body.skin()
    for o in openings:
        bite(shell, paint(merged(cutter(o)), "M_CamKenar"))
        glass = add(body.mesh(gap, x0=o["reach"][0], x1=o["reach"][1]), None)  # yalnız camın çevresi: çözücü kısa sürer
        dress(pane_of(glass, body.mesh(gap + .007, x0=o["reach"][0] - .3, x1=o["reach"][1] + .3), cutter(o)), o["glass"])
        for s in (1, -1):
            line = drape(skin, o["kind"], o["outline"], s, .002)
            if len(line) > 5 and o["bead"]:
                bead(line, o["bead"], "M_CamKenar", sides=6)
    kind = [looks_.index(shell.data.materials[p.material_index].name) for p in shell.data.polygons]
    dress(shell, (looks_, lambda p: kind[p.index]))
    slab_ = add(body.mesh(inset + .004, x0=x0 + .01, x1=x1 - .01), None)
    boolean(slab_, add(bicim_box(x0 - 1, x1 + 1, -4, 4, -3, floor), None), "INTERSECT")
    if len(slab_.data.polygons):
        dress(slab_, lining)
    return shell, skin


def pane_of(glass, inner, tools):
    """kabuk.pane'in hazır parçalarla çalışanı: iki yüzey arasındaki tabakanın pencereye düşen yeri; camın kesit yüzleri atılır."""
    marks = [bpy.data.materials.new(n) for n in ("cam", "kesit")]
    tool = merged(tools)
    for o, m in ((glass, marks[0]), (tool, marks[1])):
        o.data.materials.clear()
        o.data.materials.append(m)
    boolean(glass, add(inner, None))
    boolean(glass, tool, "INTERSECT")
    side = [m is marks[1] for m in glass.data.materials]
    bm = bmesh.new()
    bm.from_mesh(glass.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if side[f.material_index]], context="FACES")
    bm.to_mesh(glass.data)
    bm.free()
    for m in marks:
        bpy.data.materials.remove(m)
    return glass


def meet(body, X, Z, front, side, gap=.075):
    """Ön camın dış kenarını yan camın ön kenarına yanaştırır: dış iki köşe, gövdenin o x'teki kesitinden bulunur."""
    line, other = [(y, Z(z)) for y, z in front], [(X(x), Z(z)) for x, z in side]
    mid = sum(z for _, z in line) / len(line)
    out = sorted(range(len(line)), key=lambda i: -line[i][0])[:2]
    for i in out:
        upper = line[i][1] > mid
        x, z = max((p for p in other if (p[1] > sum(q[1] for q in other) / len(other)) == upper), key=lambda p: p[0])
        z = lerp(z, line[i][1], .25)
        ring = body.section(x + gap)
        ring = ring[ring[:, 0] > 0]
        ring = ring[np.argsort(ring[:, 1])]
        line[i] = (float(np.interp(z, ring[:, 1], ring[:, 0])), z)
    return line


def nose_cabin(body, X, Z, panes, room, floor, bead=.013):
    """Kokpit oyulmuş gövde kabuğu. panes: ("on", (y, z) çizgisi, x sınırları) ya da ("yan", (x, z) çizgisi, y sınırları), köşe yarıçapı. Kabuğu ve ışın ağacını döndürür."""
    openings = []
    for kind, line, (a, b), r in panes:
        if kind == "on":
            o = opening("on", rounded(meet(body, X, Z, line, panes[1][1]), r), X(min(a, b)), X(max(a, b)), bead=bead)
            o["reach"] = (X(min(a, b)) - .4, min(X(max(a, b)) + .5, X(-.15)))
        else:
            o = opening("yan", rounded([(X(x), Z(z)) for x, z in line], r), a, b, bead=bead)
            o["reach"] = (X(min(p[0] for p in line)) - .3, X(max(p[0] for p in line)) + .3)
        openings.append(o)
    return hollow(body, openings, X(room[1]), X(room[0]), .055, Z(floor))


def well(shells, a, b, y0, y1, top, floor, r=.08, look="M_YuvaBeyaz"):
    """Kabuklarda dikdörtgen yuva açar (iki yanda ya da ortada). y0 < 0 ortadaki tek yuvadır."""
    for shell in shells:
        o = rounded([(a, y0), (b, y0), (b, y1), (a, y1)], r)
        tool = merged([prism("ust", o, floor, top)] if y0 < 0 else both("ust", o, floor, top))
        tool.data.materials.clear()
        tool.data.materials.append(bpy.data.materials[look])
        bite(shell, tool)


def doors(belly, bone, a, b, y0, y1, hinge, z, deg, floor, top, when="acik", ribs=(.08, .3, .5, .7, .92), thick=.035):
    """Yuvanın iki yandaki kapağı. hinge: "dis" ya da "ic" kenar; z menteşenin yüksekliği."""
    e = .004
    for s, tail in ((1, "_L"), (-1, "_R")):
        flat = [(a - e, s * (y0 + e)), (a - e, s * (y1 - e)), (b + e, s * (y1 - e)), (b + e, s * (y0 + e))]
        y = y1 - e if hinge == "dis" else y0 + e
        Hatch(bone + tail, belly, prism("ust", flat[::s], floor, top), ((a + b) / 2, s * y, z), AHEAD, s * deg * (1 if hinge == "dis" else -1), when, thick, (b, a), ribs)


def planform(X, Z, t, kind="kalin", ada=2):
    """Kanat ya da yatay kuyruk. t: le, te, z, thick, twist kırık çizgileri (y artan), qs kesitler."""
    line = lambda k, y, other=0.0: float(np.interp(y, *zip(*t[k]))) if k in t else other
    def far(k, y):  # dipte gövdenin içine uzar
        (a, xa), (b, xb) = t[k][:2]
        return line(k, y) if y >= a else xa + (xb - xa) * (y - a) / (b - a)
    rows = []
    for y in sorted(set(t["qs"]) | {p[0] for k in ("le", "te") for p in t[k]}):
        a, b, z, w = far("le", y), far("te", y), far("z", y), math.radians(line("twist", y))
        rows.append((y, (X(a), y, Z(z + .35 * (a - b) * math.tan(w))), (X(b), y, Z(z - .65 * (a - b) * math.tan(w))), line("thick", y)))
    return Surface(rows, kind, bow=t.get("bow", 0.0), ada=ada)


def edges(X, s, table, up=False):
    """moves tablosu: (kemik, q0, q1, x0, x1[, yer, arka0, arka1]); artı sayılar kiriş payı, eksiler çizimin x'idir."""
    out = []
    def at(q, v):
        a, b, _ = s.at(q)
        return a.x + (b.x - a.x) * v if v > 0 else X(v)
    for bone, q0, q1, v0, v1, *more in table:
        clip, deg = next(v for k, v in DEGREES.items() if bone.startswith(k))
        where = more[0] if more else ("on" if bone.startswith("Slat") else "arka")
        extra = {"back": (at(q0, more[1]), at(q1, more[2]))} if where == "ust" else {}
        out.append(move(bone, q0, q1, at(q0, v0), at(q1, v1), where, clip={clip: deg}, **extra))
    return out


def tip_plate(rows, look="M_Boya", kind="kalin", bow=0.0):
    """Kıvrılıp yükselen kanat ucu. rows: (y, z, ön x, arka x, kalınlık oranı) model ekseninde. Yatık bölümü kanadın, dik bölümü dik levhanın boya adasındadır."""
    out = []
    flat = sum(1 for p, q in zip(rows, rows[1:]) if q[1] - p[1] < q[0] - p[0])
    for i, (y, z, a, b, t) in enumerate(rows):
        p, q = rows[max(i - 1, 0)], rows[min(i + 1, len(rows) - 1)]
        dy, dz = q[0] - p[0], q[1] - p[1]
        out.append(((a, y, z), (b, y, z), t, (0, -dz, dy), 0.0, 1.0, bow))
    if flat:
        slab(out[:flat + 1], look, kind=kind, points=14, mirror=True, ada=2)
    if flat < len(rows) - 1:
        slab(out[flat:], look, kind=kind, points=14, mirror=True, ada=3)


def canoe(s, y, x0, x1, w, h, look="M_Boya", drop=.0):
    """Kapak rayının kanat altındaki kaportası."""
    end = s.at(y)[1].x
    rows = []
    for f, k in ((0, .03), (.03, .30), (.10, .58), (.24, .88), (.42, 1), (.62, .93), (.80, .66), (.93, .32), (1, .03)):
        x = x0 + (x1 - x0) * f
        z = s.point(y, max(x, end + .02), -1).z - drop * f
        rows.append((x, z - h * k, z + .28 * h * k + .02, .5 * w * k, z - .30 * h * k, 2.2, 2.3, 0, y))
    shell, first = Big(rows, 28, .35), len(parts)
    add(shell.mesh(), look, mirror=True)
    for o, _ in parts[first:]:
        tag(o, 2)


def pylon_plate(y, rows, look="M_Boya"):
    """Motoru kanada bağlayan askı. rows: (z, ön x, arka x, kalınlık oranı)."""
    slab([((a, y, z), (b, y, z), t, SIDE, 0.0, 1.0, 0.0) for z, a, b, t in rows], look, kind="kalin", points=16, mirror=True, ada=4)


def slot(s, q0, q1, x0, x1, look="M_MotorIc"):
    """Bacağın kanat altındaki karanlık yuvası: alt yüze oturan şerit."""
    bm, rows = bmesh.new(), []
    for q in np.linspace(q0, q1, 9):
        rows.append([bm.verts.new(s.point(q, x, -1) - V(0, 0, .006)) for x in np.linspace(x0, x1, 5)])
    for a, b in zip(rows, rows[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    add(bm, look, mirror=True)


def leg_door(leg, out, wide, length, look="M_BoyaParca", t=.03, top=.0):
    """Dikmeyle birlikte giden dış kapak; out dikmeden yana uzaklık."""
    a, d = leg.H, leg.dir
    p, q = a + d * top, a + d * (top + length)
    hull([V(c.x + x, c.y + out + e, c.z) for c, k in ((p, 1), (q, .72)) for x in (-wide * k, wide * k) for e in (-t / 2, t / 2)], look, sym=False, mirror=leg.mirror, bevel=.006, bone=leg.name + "Leg" + ("_L" if leg.mirror else ""))


# --- Boya ---
class Wide(kabuk.Atlas):
    """Her ada yalnız kendi parçalarına bakar: yandan bakınca gövdenin önüne giren motor, kanat ve kuyruk onun boyasını bozmaz."""

    def look(self, island, trees):
        return super().look(island, trees[{"kanat": 2, "stab": 1, "motor": 4, "dik": 3}.get(island.name.split("_")[0], 0)])

    def choose(self, tag_, n):
        if tag_ == "motor":
            return ("motor_sol" if n.y > 0 else "motor_sag") if abs(n.y) >= abs(n.z) else "motor_ust" if n.z > 0 else "motor_alt"
        return super().choose(tag_, n)


def own_surfaces():
    """Boyalı yüzeylerin ada ada ışın ağacı (gövdede camlar da)."""
    heap = {}
    for o, _ in parts:
        slots = {i for i, m in enumerate(o.data.materials) if m and m.name in ("M_Boya", "M_KanopiCam", "M_Cam")}
        if slots and not o.get("kendi_dokusu"):
            mark = o.data.attributes.get("ada")
            points, faces = heap.setdefault(mark.data[0].value if mark and len(mark.data) else 0, ([], []))
            n = len(points)
            points += [v.co.copy() for v in o.data.vertices]
            faces += [tuple(n + i for i in p.vertices) for p in o.data.polygons if p.material_index in slots]
    return {ada: Far(BVHTree.FromPolygons(points, faces)) for ada, (points, faces) in heap.items()}


def coat_big(folder, name, spec, draw, seed=11, wide=8192, tall=8192):
    """ucak_genel.coat'un büyük uçak hali."""
    islands = []
    def island(n, view, axes, box, flip_):
        islands.append((n, view, axes, box[axes[0]], box[axes[1]], flip_, draw.get(n, lambda c, s: None)))
    for ada, n in ((0, ""), (4, "motor_"), (3, "dik_")):
        box_ = extents(ada)
        if box_:
            island(n + "sol", "sol", (0, 2), box_, True)
            island(n + "sag", "sag", (0, 2), box_, False)
    for ada, n, axes in ((0, "", (0, 1)), (4, "motor_", (1, 0)), (2, "kanat_", (1, 0)), (1, "stab_", (1, 0))):
        box_ = extents(ada)
        if box_:
            island(n + "ust", "ust", axes, box_, bool(ada))
            island(n + "alt", "alt", axes, box_, False)
    scale, at = shelf(islands, wide, tall)
    atlas = Wide(wide, scale, [kabuk.Island(n, v, axes, a, b, at[n], f) for n, v, axes, a, b, f, _ in islands], tall)
    trees, jobs = own_surfaces(), {}
    for n, *_, paint_ in islands:
        c = kabuk.Canvas(atlas.islands[n], scale)
        jobs[n] = (c, paint_(c, 1 if n.endswith("sol") else 0) or [])
    with ThreadPoolExecutor(3) as pool:
        waits = {n: pool.submit(atlas.finish, c, trees, {**spec, "tints": tints}, seed) for n, (c, tints) in jobs.items()}
        out = {n: w.result() for n, w in waits.items()}
    paths = atlas.save(os.path.join(folder, "textures"), name, out)
    old = bpy.data.materials["M_Boya"]
    old.name = "eski_boya"
    fresh = kabuk.textured("M_Boya", paths)
    for o, _ in parts:
        for k, m in enumerate(o.data.materials):
            if m is old:
                o.data.materials[k] = fresh
    bpy.data.materials.remove(old)
    print(f"BOYA {name}: metrede {scale} piksel")
    return Tags(atlas)


def finish_big(surfaces, painter, clips):
    """ucak_ek.finish'in coat_big kullananı."""
    return {**finish(surfaces, painter, clips), "paint": lambda shape, folder, name: coat_big(folder, name, **painter(*surfaces))}


def wide_of(c, least=.007):
    """En ince çizgi: en az bir piksel."""
    return max(least, 1.15 / c.s)


def turkish_flag(c, x, z, h, strength=.95):
    """x, z ortası; ay ön yandadır."""
    w = 1.5 * h
    disc = lambda a, b, r: [(a + r * math.cos(t), b + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 28)[:-1]]
    c.fill([(x - w / 2, z - h / 2), (x + w / 2, z - h / 2), (x + w / 2, z + h / 2), (x - w / 2, z + h / 2)], (.52, .012, .016), strength)
    c.fill(disc(x + w / 2 - .5 * h, z, .25 * h), (.72, .72, .70), strength)
    c.fill(disc(x + w / 2 - .5625 * h, z, .20 * h), (.52, .012, .016), strength)
    a = [(x + w / 2 - .83 * h - .125 * h * (1 if k % 2 == 0 else .382) * math.cos(math.pi * k / 5 + math.pi), z + .125 * h * (1 if k % 2 == 0 else .382) * math.sin(math.pi * k / 5 + math.pi)) for k in range(10)]
    c.fill(a, (.72, .72, .70), strength)


def door_lines(c, x, z, w, h, band=(.36, .37, .38), pane=True, r=.14):
    """Yolcu kapısı: aralık, çevre çizgisi, küçük cam, kol."""
    e = wide_of(c)
    box_ = lambda g: rounded([(x - w / 2 - g, z - g), (x + w / 2 + g, z - g), (x + w / 2 + g, z + h + g), (x - w / 2 - g, z + h + g)], r)
    ring, hole = box_(.07), box_(.015)
    c.fill(ring + ring[:1] + (hole + hole[:1])[::-1], band, .85)
    c.groove(box_(0), 1.6 * e, 2.6, True, 1.0)
    if pane:
        c.fill(rounded_box(x, z + .68 * h, .09, .14), (.02, .022, .026), .95)
    c.fill([(x - .22, z + .42 * h), (x + .02, z + .42 * h), (x + .02, z + .47 * h), (x - .22, z + .47 * h)], (.10, .10, .11), .8)


def cargo_lines(c, x, z, w, h):
    e = wide_of(c)
    o = rounded([(x - w / 2, z), (x + w / 2, z), (x + w / 2, z + h), (x - w / 2, z + h)], .12)
    c.groove(o, 1.5 * e, 2.4, True, 1.0)
    for k in (-.36, -.12, .12, .36):
        c.fill([(x + k * w - .05, z + .06), (x + k * w + .05, z + .06), (x + k * w + .05, z + .14), (x + k * w - .05, z + .14)], (.12, .12, .13), .7)


def wing_lines(c, s, k=1, swap=False, ribs=True):
    """Oynar yüzeylerin aralıkları ve sac ekleri; perçin bu ölçekte görünmez."""
    P, e = (lambda q, x: (x, q)) if swap else (lambda q, x: (k * q, x)), wide_of(c)
    for m in s.moving:
        (a, b), (xa, xb) = m["q"], m["x"]
        ends = [s.at(q)[1 if m["where"] == "arka" else 0].x for q in (a, b)] if m["where"] != "ust" else list(m["back"])
        c.groove([P(a, ends[0]), P(a, xa), P(b, xb), P(b, ends[1])], 1.5 * e, 2.6, m["where"] == "ust", 1.0)
    q0, q1 = s.span
    on = lambda q, v: lerp(s.at(q)[0].x, s.at(q)[1].x, v)
    for v in (.15, .38, .60):
        c.groove([P(q, on(q, v)) for q in s.q], e, .9, dirt=.45)
    if ribs:
        for i, q in enumerate(np.arange(q0 + .05 * (q1 - q0), q1, max(1.1, .055 * (q1 - q0)))):
            c.groove([P(q, on(q, .15)), P(q, on(q, .60))], e, .7, dirt=.35)


def body_lines(c, X, frames, seams, low, high):
    """Gövdenin sac ekleri: frames çevresel, seams boyuna ((x, z), (x, z))."""
    e = wide_of(c)
    for x in frames:
        c.groove([(X(x), low), (X(x), high)], e, .8, dirt=.40)
    for a, b in seams:
        c.groove([a, b], e, .8, dirt=.40)


def beyond(p, q, x, z):
    """(x, z) noktasının p -> q çizgisinin solunda kalan uzaklığı."""
    d = math.dist(p, q)
    return ((q[0] - p[0]) * (z - p[1]) - (q[1] - p[1]) * (x - p[0])) / d


def least(*values):
    out = values[0]
    for v in values[1:]:
        out = np.minimum(out, v)
    return out
