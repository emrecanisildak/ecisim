"""AssetStore uçaklarının ve helikopterlerinin boş kokpitini donatır: siperlik, ekran çerçeveleri, düğmeli modüller, kollar, tavan paneli.

blender -b --factory-startup --python Araclar/kokpit_donat.py -- <Saved/Uretilen> <AssetStore> [ad ...]

Panellerin, ekranların ve konsolların yeri modelden ölçülür; boş kalan yüzeylere modüller sığdığı kadar dizilir. Modelin kaba kolları
sökülür (kokpit_uret.py'nin yolu), yerlerine oynayan ayrı modeller konur (SM_Kokpit_Lovye ...). Konan her şeyin yeri kokpit_yer.json'a yazılır;
gorsel_uret.py oradan okur. Düzen ve yazılar geneldir: gerçek uçakların yayımlanmış yerleşimi değil, görsel tahmindir.
"""
import hashlib
import json
import math
import os
import sys
from math import radians

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bicim  # noqa: E402
import kokpit_uret as eski  # noqa: E402
from bicim import add, box, lathe, material, pipe, rod, sheet  # noqa: E402
from kokpit_uret import digest, plate, ring, rounded, screw, smooth, strip  # noqa: E402

PLACES = os.path.join(HERE, "kokpit_yer.json")
GREY, BLACK, TEAL, STEEL = (0.165, 0.175, 0.185), (0.020, 0.020, 0.0215), (0.065, 0.200, 0.195), (0.105, 0.125, 0.140)
AIRBUS, BOEING, DARK = (0.165, 0.200, 0.225), (0.200, 0.178, 0.150), (0.060, 0.063, 0.068)
# Boyalar doğrusal renktir. kind: savas (ortada lövye, yanda konsol), tandem (art arda oturulan helikopter), yolcu (yan yana, ortada kolon), helikopter, hafif.
MODELS = {
    "F16_01": dict(kind="savas", paint=GREY, side=True), "GRIPEN_01": dict(kind="savas", paint=STEEL), "TYPHOON_01": dict(kind="savas", paint=STEEL), "F22_01": dict(kind="savas", paint=DARK, side=True),
    "SU35_01": dict(kind="savas", paint=STEEL), "MIRAGE_01": dict(kind="savas", paint=DARK), "FA18_01": dict(kind="savas", paint=GREY), "A10_01": dict(kind="savas", paint=GREY), "MIG21_01": dict(kind="savas", paint=TEAL),
    "T6_01": dict(kind="savas", paint=GREY), "L39_01": dict(kind="savas", paint=DARK), "HURJET_01": dict(kind="savas", paint=DARK),
    "C130_01": dict(kind="yolcu", paint=DARK), "C17_01": dict(kind="yolcu", paint=GREY), "C295_01": dict(kind="yolcu", paint=DARK), "A330_01": dict(kind="yolcu", paint=AIRBUS, side=True),
    "CL415_01": dict(kind="yolcu", paint=GREY), "PC12_01": dict(kind="yolcu", paint=DARK), **{name: dict(kind="yolcu", paint=AIRBUS, side=True) for name in ("A320_01", "HavaYolu_PGS", "A321_01", "A380_01", "HavaYolu_UAE")},
    **{name: dict(kind="yolcu", paint=BOEING) for name in ("B737_01", "HavaYolu_KLM", "E7T_01", "B777_01", "HavaYolu_THY", "B747_01", "HavaYolu_DLH")}, "ATR72_01": dict(kind="yolcu", paint=AIRBUS),
    "C172_01": dict(kind="hafif", paint=DARK),
    **{name: dict(kind="helikopter", paint=paint) for name, paint in (("UH60M_01", BLACK), ("CH47F_01", BLACK), ("AS550_01", BLACK), ("EC135_01", DARK), ("AW139_01", DARK), ("T625_01", DARK), ("KA27_01", TEAL))},
    "AH1P_01": dict(kind="tandem", paint=BLACK, gap=True), "AH64D_01": dict(kind="tandem", paint=BLACK), "T129_01": dict(kind="tandem", paint=BLACK)}

# --- Modül içerikleri: D pencere, K düğme, T anahtar, G kapaklı anahtar, B tuş, L ikaz ---
def items(text):
    return [tuple(part.split(":", 1)) for part in text.split(",")]


LEFT = [("TELSİZ 1", "D:251.300,K:KANAL,K:SES,T:SUST,B:YAZ"), ("YAKIT", "K:DEPO,T:ANA,T:BASMA,T:HAVA"), ("MOTOR", "G:YOL VER,T:AKIŞ,T:KUM.,L:HAZIR"), ("DENGE", "K:YAN,K:BOY,K:YÖN,B:SIFIR"), ("IFF", "D:3 1200,K:KİP,T:M1,T:M3,B:TANIT"),
        ("SES", "K:TLS1,K:TLS2,K:İKAZ,K:İÇ,T:SICAK"), ("ELEKTRİK", "T:ANA,T:AKÜ,L:JEN,B:SINA"), ("TEST", "K:SEÇ,B:LAMBA,B:YANGIN,T:OKS."), ("ANTEN", "T:ÜST,T:ALT,K:SEÇ"), ("KAYIT", "T:KAYIT,B:İŞARET,L:DOLU")]
RIGHT = [("AYDINLATMA", "K:PANEL,K:EKRAN,K:SEL,T:HARİTA"), ("SENSÖR", "T:RADAR,T:FLIR,T:LAZER,K:KAZANÇ"), ("SEYRÜSEFER", "K:INS,D:1 GPS,B:YÜKLE,B:SİL"), ("İKLİM", "K:ISI,T:AKIŞ,T:BUĞU"), ("OKSİJEN", "T:VER,T:%100,L:AKIŞ,K:DEBİ"), ("DIŞ IŞIK", "K:SEYİR,T:ÇAKAR,K:KOL,T:TAKSİ"),
         ("KENDİNİ KORUMA", "G:HAZIR,K:DÜZEN,B:AT,L:DOLU"), ("VERİ", "B:YÜKLE,L:HAZIR,T:LINK,K:SEÇ"), ("GÜÇ", "T:MMC,T:EKRAN,T:GPS,T:LINK"), ("BUZ", "T:PİTOT,T:MOTOR,L:BUZ")]
FRONT = [("YEDEK", "K:SES,T:SEÇ,B:SIFIR"), ("SAAT", "D:12 45,B:KUR,B:SAY"), ("MOTOR", "L:YAĞ,L:HİD,L:YAKIT,L:SICAK"), ("YAKIT", "D:3250,K:DEPO,B:SINA"), ("FREN", "T:KAYMA,K:PARK,L:SICAK"), ("KANCA", "G:KANCA,L:AŞAĞI"), ("HAVA", "T:BUĞU,K:ISI")]
PEDESTAL = [("TELSİZ 1", "D:118.100,D:121.500,K:AYAR,B:VHF1,B:VHF2,B:HF"), ("TELSİZ 2", "D:119.750,D:122.800,K:AYAR,B:VHF1,B:VHF2,B:HF"), ("SES", "B:VHF1,B:VHF2,B:HF,B:İÇ,K:SES,K:VOR,K:İKAZ,K:HOP."), ("CEVAPLAYICI", "D:2000,K:KİP,B:TANIT,T:ALT"),
            ("HAVA RADARI", "K:KİP,K:EĞİM,K:KAZANÇ,T:1-2"), ("DÜMEN DENGESİ", "D:0.0,K:YÖN,B:SIFIR"), ("KAPI", "T:KİLİT,L:AÇIK,B:SINA"), ("AYDINLATMA", "K:SEL,K:PANEL,K:EKRAN"), ("YAZICI", "B:KES,B:SÜR,L:KAĞIT")]
ROOF = [("HİDROLİK", "B:POMPA 1,B:POMPA 2,B:ELEK.,L:BASINÇ,G:RAT"), ("YAKIT", "B:SOL 1,B:SOL 2,B:ORTA,B:SAĞ 1,B:SAĞ 2,B:X"), ("ELEKTRİK", "D:28.0,B:AKÜ 1,B:AKÜ 2,B:JEN 1,B:JEN 2,B:DIŞ"), ("HAVA", "K:KOKPİT,K:ÖN,K:ARKA,B:PAKET 1,B:PAKET 2,B:KANAT"), ("BUZ ÖNLEME", "B:KANAT,B:MTR 1,B:MTR 2,K:SİLECEK"), ("YANGIN", "G:MTR 1,L:ŞİŞE 1,G:APU,L:ŞİŞE 2,G:MTR 2"),
        ("DIŞ IŞIK", "T:ÇAKAR,T:SEYİR,T:İNİŞ SOL,T:İNİŞ SAĞ,T:TAKSİ,T:PİST"), ("İÇ IŞIK", "K:PANEL,K:SEL,T:KEMER,T:SİGARA"), ("APU", "B:ANA,B:YOL VER,L:HAZIR"), ("BASINÇ", "D:0240,K:İNİŞ,B:KİP,G:SUYA İNİŞ"), ("OKSİJEN", "G:MASKE,B:MÜRET.,L:AKIŞ"), ("UÇUŞ BİLG.", "B:1,B:2,B:3,L:ARIZA"), ("SEYİR", "K:1,K:2,K:3,L:HİZA"), ("ÇAĞRI", "B:ÖN,B:ARKA,G:ACİL"), ("SİLECEK", "K:SOL,K:SAĞ,B:YAĞMUR")]
HELI = [("TELSİZ 1", "D:251.300,K:KANAL,K:SES,B:YAZ"), ("TELSİZ 2", "D:118.100,K:KANAL,K:SES,B:YAZ"), ("SEYRÜSEFER", "D:KONYA,B:GİT,B:SİL,K:SEÇ"), ("OTOPİLOT", "B:DENGE,B:YÖN,B:İRTİFA,B:ASKI"), ("CEVAPLAYICI", "D:2000,K:KİP,B:TANIT"), ("SES", "K:TLS1,K:TLS2,K:İÇ,T:SICAK"), ("KANCA", "G:BIRAK,T:HAZIR,L:YÜK"), ("KORUMA", "G:HAZIR,K:DÜZEN,B:AT"), ("AYDINLATMA", "K:PANEL,K:SEL,K:EKRAN")]
HELI_ROOF = [("MOTOR 1", "G:YAKIT,T:YOL VER,L:YANGIN"), ("MOTOR 2", "G:YAKIT,T:YOL VER,L:YANGIN"), ("ELEKTRİK", "T:AKÜ,T:JEN 1,T:JEN 2,T:DIŞ"), ("YAKIT", "T:POMPA 1,T:POMPA 2,K:GEÇİŞ"), ("DIŞ IŞIK", "T:SEYİR,T:ÇAKAR,K:KOL,T:NVG"), ("BUZ", "T:PAL,T:CAM,T:MOTOR"), ("HİDROLİK", "T:1,T:2,L:BASINÇ"), ("İKLİM", "K:ISI,T:FAN,T:CAM")]


# --- Ölçme ---
class Room:
    """Modelin kokpiti: panel yüzleri, ekranlar, konsollar ve dış kabuğa ışın atma. Eksen Blender'ınkidir (y sol)."""

    def __init__(self, source, seat_x, tandem=False):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=source)
        flat, shell, points, self.bays = {}, [], [], []
        for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
            me, mw = o.data, o.matrix_world
            turn, size = mw.to_3x3(), mw.to_3x3().col[0].length
            names = [m.name for m in me.materials]
            where = [mw @ v.co for v in me.vertices]
            for p in me.polygons:
                name, c = names[p.material_index], mw @ p.center
                if not seat_x[0] < c.x < seat_x[1]:
                    continue
                if any(w in name for w in ("Boya", "KanopiCam", "CamKenar", "KokpitGri", "MatSiyah")):
                    base = len(points)
                    points += [where[i] for i in p.vertices]
                    shell.append(list(range(base, len(points))))
                if not any(w in name for w in ("Kokpit", "Konsol", "Koltuk", "Ekran", "Gosterge", "Dugme", "Kemer", "Cam", "Fitil")):
                    self.bays.append((name, [where[i] for i in p.vertices]))
                if name in ("M_KokpitSiyah", "M_Konsol", "M_EkranCerceve"):
                    n = (turn @ p.normal).normalized()
                    key = (name, round(n.x * 12), round(n.y * 12), round(n.z * 12), round(n.dot(c) * 60))
                    g = flat.setdefault(key, [0, [9e9] * 3, [-9e9] * 3, n, []])
                    g[0] += p.area * size * size
                    g[4].append([where[i] for i in p.vertices])
                    for q in g[4][-1]:
                        for a in range(3):
                            g[1][a], g[2][a] = min(g[1][a], q[a]), max(g[2][a], q[a])
        self.tree = BVHTree.FromPolygons(points, shell)
        faces = [(k[0], *g) for k, g in flat.items()]
        self.uppers = sorted((f for f in faces if f[0] == "M_KokpitSiyah" and f[1] > (0.05 if tandem else 0.12) and f[4].x < (-0.8 if tandem else -0.9) and (-0.5 < f[4].z < -0.3 if tandem else -0.35 < f[4].z < -0.15)), key=lambda f: -f[2][0])
        self.lowers = [f for f in faces if f[0] == "M_KokpitSiyah" and f[1] > (0.08 if tandem else 0.10) and f[4].x < (-0.96 if tandem else -0.99)]
        self.tops = [f for f in faces if f[0] == "M_Konsol" and f[4].z > 0.9]
        self.screens = [s for f in faces if f[0] == "M_EkranCerceve" and f[4].x < (-0.8 if tandem else -0.9) and f[1] > 0.02 for s in self.islands(f)]

    @staticmethod
    def islands(face, gap=0.03):
        """Aynı düzlemdeki ayrı çerçeveler (y aralıkları birbirine değmeyenler)."""
        out = []
        for ys, zs, xs in sorted(([min(q.y for q in p), max(q.y for q in p)], [min(q.z for q in p), max(q.z for q in p)], [min(q.x for q in p), max(q.x for q in p)]) for p in face[5]):
            if out and ys[0] < out[-1][0][1] + gap * 0.1:
                for a, b in zip(out[-1], (ys, zs, xs)):
                    a[0], a[1] = min(a[0], b[0]), max(a[1], b[1])
            else:
                out.append([ys, zs, xs])
        return [s for s in out if s[0][1] - s[0][0] > 0.08]

    @staticmethod
    def part(face, x0, x1):
        """Yüzün, ortası verilen x aralığında kalan çokgenleri."""
        kept = [p for p in face[5] if x0 < sum(q.x for q in p) / len(p) < x1]
        if not kept:
            return None
        points = [q for p in kept for q in p]
        return (*face[:2], [min(q[a] for q in points) for a in range(3)], [max(q[a] for q in points) for a in range(3)], face[4], kept)

    def reach(self, at, way, most=3.0):
        """Noktadan verilen yönde kabuğa uzaklık."""
        hit = self.tree.ray_cast(Vector(at), Vector(way), most)
        return hit[3] if hit[3] is not None else most


class Face:
    """Eğik bir yüz: yerel x yüzün içine, y sola, z yukarı."""

    def __init__(self, normal, at, size):
        into = -Vector(normal).normalized()
        side = Vector((0, 1, 0))
        up = into.cross(side).normalized()
        self.move = Matrix.Translation(at) @ Matrix((into, side, up)).transposed().to_4x4()
        self.back = self.move.inverted()
        self.y, self.z = (-size[0] / 2, size[0] / 2), (-size[1] / 2, size[1] / 2)

    @staticmethod
    def of(face):
        low, high, n = Vector(face[2]), Vector(face[3]), face[4]
        at = (low + high) / 2
        d = n.dot(Vector(face[5][0][0]))
        at.x = (d - n.y * at.y - n.z * at.z) / n.x if abs(n.x) > 0.5 else at.x
        if abs(n.z) > 0.5:
            at.z = d / n.z
        out = Face(n, at, (high.y - low.y, 0))
        z = [(out.back @ Vector(p)).z for f in face[5] for p in f]
        out.z = (min(z), max(z))
        return out

    def raised(self, by):
        return self.move @ Matrix.Translation((-by, 0, 0))

    def rect(self, ys, zs, x):
        """Dünya ölçüsündeki dikdörtgenin bu yüzdeki yeri."""
        z = sorted((self.back @ Vector((x, 0, v))).z for v in zs)
        return (ys[0], ys[1], z[0], z[1])


def free(y, z, taken, small=(0.05, 0.034), big=(0.15, 0.125), most=60):
    """Yüzün boş yerlerini, en büyüğünden başlayarak, modül boyunda dikdörtgenlere böler."""
    taken, out = list(taken), []
    while len(out) < most:
        ys = sorted({y[0], y[1], *(v for t in taken for v in t[:2] if y[0] < v < y[1])})
        zs = sorted({z[0], z[1], *(v for t in taken for v in t[2:] if z[0] < v < z[1])})
        best, area = None, 0
        for i, a in enumerate(ys):
            for b in ys[i + 1:]:
                for k, c in enumerate(zs):
                    for d in zs[k + 1:]:
                        w, h = b - a, d - c
                        size = min(w, big[0] * 1.6) * min(h, big[1] * 1.6)
                        if w >= small[0] - 1e-6 and h >= small[1] - 1e-6 and size > area + 1e-7 and not any(t[0] < b - 1e-6 and a < t[1] - 1e-6 and t[2] < d - 1e-6 and c < t[3] - 1e-6 for t in taken):
                            best, area = (a, b, c, d), size
        if best is None:
            break
        a, b, c, d = best
        cols, rows = max(1, round((b - a) / big[0])), max(1, round((d - c) / big[1]))
        for i in range(cols):
            for k in range(rows):
                out.append((a + (b - a) * i / cols, a + (b - a) * (i + 1) / cols, c + (d - c) * k / rows, c + (d - c) * (k + 1) / rows))
        taken.append(best)
    return out


# --- Parçalar ---
FONTS = {}


def label(text, y, z, size, move, x=-0.0045, look="M_Yazi"):
    """kokpit_uret.label'ın hızlısı: aynı yazı bir kez üçgenlenir."""
    if text not in FONTS or FONTS[text].name not in bpy.data.meshes:
        curve = bpy.data.curves.new("yazi", "FONT")
        curve.body, curve.size, curve.align_x, curve.align_y, curve.resolution_u = text, 1, "CENTER", "CENTER", 1
        o = bpy.data.objects.new("yazi", curve)
        bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        FONTS[text] = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        FONTS[text].name = "harf_" + text
        FONTS[text].materials.clear()
        bpy.data.objects.remove(o)
    copy = FONTS[text].copy()
    copy.transform(move @ Matrix.Translation((x, y, z)) @ Matrix(((0, 0, -1, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))) @ Matrix.Scale(size, 4))
    made = bpy.data.objects.new("yazi", copy)
    bpy.context.scene.collection.objects.link(made)
    copy.materials.append(bpy.data.materials[look])
    bicim.parts.append((made, "Root"))


eski.label = label  # button() da bunu kullanır


def fit(text, size, width):
    return min(size, width / max(len(text), 1) / 0.62)


def window(y, z, w, h, text, move, look="M_Rakam", x=-0.004):
    """Yanan rakamlı küçük pencere."""
    ring([(y + a, z + b) for a, b in rounded(w + 0.004, h + 0.004, 0.002, 2)], [(y + a, z + b) for a, b in rounded(w, h, 0.001, 2)], x, x - 0.0025, "M_Cerceve", move=move)
    plate(w, h, 0.001, (y, z), x, x - 0.0008, "M_Izgara", move=move)
    label(text, y, z, min(h * 0.86, fit(text, 1, w * 0.92)), move, x=x - 0.0012, look=look)


def module(area, move, title, parts, look="M_Modul", seed=0):
    """Vidalı bir levha, üstünde adı ve altında düğmeleri."""
    y0, y1, z0, z1 = area
    g = 0.0012
    w, h, cy, cz = y1 - y0 - 2 * g, z1 - z0 - 2 * g, (y0 + y1) / 2, (z0 + z1) / 2
    plate(w, h, 0.003, (cy, cz), 0.0, -0.004, look, bevel=0.0009, move=move)
    on = move
    head = 0.0115 if h > 0.045 else 0.0
    if w > 0.06 and h > 0.045:
        for a in (-1, 1):
            for b in (-1, 1):
                screw(cy + a * (w / 2 - 0.0055), cz + b * (h / 2 - 0.0055), on @ Matrix.Translation((-0.004, 0, 0)), r=0.0026)
    if head:
        label(title, cy, z1 - g - 0.0068, fit(title, 0.0068, w - 0.026), on)
    parts = items(parts)
    windows, rest = [p for p in parts if p[0] == "D"], [p for p in parts if p[0] != "D"]
    top, bottom = z1 - g - head - 0.002, z0 + g + 0.003
    if windows and top - bottom > 0.05:
        n = len(windows)
        for i, (_, text) in enumerate(windows):
            window(cy + ((n - 1) / 2 - i) * (w - 0.012) / n, top - 0.0095, (w - 0.02) / n - 0.005, 0.0145, text, on)
        top -= 0.0225
    span, high = w - 0.010, top - bottom
    cols = max(1, min(len(rest), int(span / 0.0265)))
    rows = max(1, min(math.ceil(len(rest) / cols), int(high / 0.029)))
    if rows * cols < len(rest) and high / rows > 0.05:
        rows += 1
    if rows > 1 and rows * cols >= len(rest):  # satırlar boş kalmasın
        cols = math.ceil(len(rest) / rows)
    if high < 0.022:
        return
    cw, ch = span / cols, high / rows
    for i, (kind, words) in enumerate(rest[:rows * cols]):
        row, col = divmod(i, cols)
        many = min(cols, len(rest) - row * cols)
        y, z = cy + ((many - 1) / 2 - col) * cw, top - (row + 0.5) * ch
        size = fit(words, 0.0056, cw - 0.003)
        if kind in "BL":
            bw, bh = min(0.024, cw - 0.007), min(0.0145, ch - 0.008)
            face = {"L": ("M_IkazSari", "M_IkazYesil", "M_IkazSari")[(seed + i) % 3], "B": "M_Tus"}[kind]
            eski.button(y, z, bw, bh, face, on)
            label(words, y, z, fit(words, 0.0052, bw - 0.002), on, x=-0.0135)
            continue
        z += 0.0045
        if kind == "K":
            eski.knob(y, z, min(0.0095, cw * 0.27, ch * 0.27), on, ribs=14)
        else:
            eski.toggle(y, z, on, up=(seed + i) % 3 != 1, guard=kind == "G")
        label(words, y, z - min(0.0165, ch * 0.5 - 0.002), size, on)


def fill(face, taken, kits, look="M_Modul", start=0, up=0.0025, **how):
    """Yüzün boş yerlerini modüllerle doldurur."""
    areas = sorted(free(face.y, face.z, taken, **how), key=lambda a: (-round(a[3], 2), -a[1]))
    for i, a in enumerate(areas):
        module(a, face.raised(up), *kits[(start + i) % len(kits)], look=look, seed=start + i)
    return len(areas)


def bezel(area, move, k=1.0):
    """Ekran çerçevesinin çevresine kasa, köşelerine devirmeli düğme ve vida."""
    y0, y1, z0, z1 = area
    w, h, cy, cz = y1 - y0, z1 - z0, (y0 + y1) / 2, (z0 + z1) / 2
    ring([(cy + a, cz + b) for a, b in rounded(w + 0.022, h + 0.022, 0.009)], [(cy + a, cz + b) for a, b in rounded(w + 0.001, h + 0.001, 0.003)], 0.0, -0.013, "M_Cerceve", bevel=0.0018, move=move)
    for a in (-1, 1):
        for b in (-1, 1):
            screw(cy + a * (w / 2 + 0.0055), cz + b * (h / 2 + 0.0055), move @ Matrix.Translation((-0.013, 0, 0)), r=0.0024)


def looks(paint, black=False):
    material("M_Siperlik", (0.0075, 0.0075, 0.0080), 0.95, grain=(420, 0.0009), shine=0.15)
    material("M_PanelBoya", paint, 0.66, grain=(1400, 0.00012), shine=0.3)
    material("M_Modul", tuple(c * 0.8 for c in paint) if paint == TEAL else (0.026, 0.0265, 0.028) if sum(paint) > 0.1 else (0.034, 0.035, 0.037), 0.62, grain=(1400, 0.0001), shine=0.3)
    material("M_ModulBoya", tuple(c * 0.86 for c in paint), 0.6, grain=(1400, 0.0001), shine=0.3)
    material("M_Cerceve", (0.0065, 0.0065, 0.0070), 0.46, shine=0.4)
    material("M_Tus", (0.020, 0.020, 0.021), 0.5, shine=0.4)
    material("M_TusGri", (0.13, 0.135, 0.14), 0.55, shine=0.35)
    material("M_Vida", (0.16, 0.16, 0.17), 0.42, 1.0)
    material("M_Yazi", (0.70, 0.71, 0.69), 0.8, shine=0.2)
    material("M_Rakam", (0.30, 0.17, 0.04), 0.5, shine=0.2)
    material("M_IkazSari", (0.20, 0.075, 0.008), 0.35)
    material("M_IkazYesil", (0.020, 0.085, 0.030), 0.35)
    material("M_IkazKirmizi", (0.18, 0.011, 0.007), 0.35)
    material("M_KirmiziKapak", (0.24, 0.010, 0.007), 0.4)
    material("M_SariKol", (0.45, 0.25, 0.012), 0.45)
    material("M_Izgara", (0.002, 0.002, 0.002), 0.9, shine=0.1)
    material("M_Kaucuk", (0.0085, 0.0085, 0.0090), 0.78, grain=(900, 0.00025), shine=0.3)
    material("M_KolMetal", (0.30, 0.31, 0.32), 0.34, 1.0)
    material("M_Hortum2", (0.030, 0.034, 0.028), 0.7, grain=(500, 0.0008), shine=0.3)


def hood(x, top, half, depth, lip=0.0, drop=None, shell=None, thick=0.036, sink=0.10, taper=0.12, inside=False):
    """Kumaş kaplı siperlik: x dudağın önü, top(y) üst yüzün yüksekliği. shell varsa camın içinde tutulur."""
    shape = [(0.055, -thick - 0.004), (0.016, -thick - 0.003), (0.003, -thick + 0.004), (-0.004, -thick * 0.5), (-0.001, -0.008), (0.010, 0.0), (0.05, 0.003)]
    shape += [(t * depth, -sink * max(0, t - 0.35) ** 1.6) for t in (0.35, 0.55, 0.75, 1.0)]
    bm, rows, n = bmesh.new(), [], 56
    for i in range(n + 1):
        y = -half + 2 * half * i / n
        row = []
        for dx, dz in shape:
            p = Vector((x + lip * smooth(0.55 * half, half, abs(y)) + dx, y * (1 - taper * smooth(0.3 * depth, depth, dx)), top(y) + dz))
            if shell and dx >= 0.0 and dz > -0.03:  # camın altında kal
                over = shell.reach((p.x, p.y * 0.985, p.z - 0.05), (0, 0, 1), 0.4)
                p.z = min(p.z, p.z - 0.05 + over - 0.010)
            if inside and dx > 0.02:  # burnu dar gövdede köşeler ön camdan dışarı çıkmaz
                p.x = min(p.x, x + 0.02 + shell.reach((x + 0.02, p.y, p.z), (1, 0, 0), 1.5) - 0.012)
            row.append(bm.verts.new(p))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(len(shape) - 1):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    add(bm, "M_Siperlik")
    pipe([(x + lip * smooth(0.55 * half, half, abs(y)) - 0.0025, y, top(y) - thick * 0.72) for y in (-half + 2 * half * i / 48 for i in range(49))], 0.0015, "M_Tus", sides=6)


def backing(x, half, bottom, top):
    """Siperliğin altındaki boşluğu kapatan koyu levha: oradan dışarısı görünmez."""
    line = [(-half + 2 * half * i / 24, 0) for i in range(25)]
    sheet([(y, top(y) - 0.012) for y, _ in line] + [(half, bottom), (-half, bottom)], x, x + 0.004, "x", "M_Izgara")


def gear_lever(y, z, move, k=1.0):
    """İniş takımı kolu: ucunda küçük teker."""
    ring([(y + a, z + b) for a, b in rounded(0.028, 0.115, 0.008)], [(y + a, z + b) for a, b in rounded(0.011, 0.100, 0.004)], 0.0, -0.007, "M_Cerceve", move=move)
    plate(0.012, 0.102, 0.004, (y, z), -0.001, -0.002, "M_Izgara", move=move)
    rod((0, y, z - 0.020), (-0.050, y, z - 0.030), 0.004, "M_Vida", move=move)
    lathe([(0.013, -0.007), (0.017, -0.003), (0.017, 0.003), (0.013, 0.007)], (-0.056, y, z - 0.031), "M_Tus", axis=(0, 1, 0), sides=24, move=move)
    for i in range(3):
        lathe([(0.0055, 0), (0.0055, -0.003), (0.003, -0.0045), (0, -0.0045)], (0, y + (i - 1) * 0.0135, z + 0.068 + (0.008 if i == 1 else 0)), "M_IkazYesil", axis=(1, 0, 0), sides=14, move=move)
    label("TAKIM", y, z - 0.066, 0.006, move, x=-0.0006)


# --- Oynayan kollar: başlangıç noktası dönme yeridir ---
def grip(at, k=1.0, lean=8):
    """Savaş uçağı kabzası: parmak yuvalı gövde, tetik, düğmeler. at: kabzanın dibi."""
    move = Matrix.Translation(at) @ Matrix.Rotation(radians(lean), 4, "Y") @ Matrix.Scale(k, 4)
    line = [(0, 0.0), (0.004, 0.02), (0.001, 0.04), (0.005, 0.058), (0.002, 0.076), (0.006, 0.094), (0.004, 0.112), (0.010, 0.128)]
    bm, rows = bmesh.new(), []
    for (dx, z), (a, b) in zip(line, ((0.021, 0.018), (0.020, 0.016), (0.022, 0.0175), (0.0195, 0.0155), (0.0215, 0.017), (0.0195, 0.016), (0.022, 0.019), (0.026, 0.024))):
        rows.append([bm.verts.new((dx + a * math.cos(t), b * math.sin(t), z)) for t in (2 * math.pi * i / 20 for i in range(20))])
    for a, b in zip(rows, rows[1:]):
        for i in range(20):
            bm.faces.new((a[i], a[(i + 1) % 20], b[(i + 1) % 20], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    add(bm, "M_Kaucuk", move=move)
    box(-0.020, 0.038, -0.025, 0.025, 0.124, 0.152, "M_Kaucuk", bevel=0.007, segments=3, move=move)
    sheet([(0.026, 0.080), (0.040, 0.086), (0.036, 0.112), (0.027, 0.118)], -0.0055, 0.0055, "y", "M_KirmiziKapak", bevel=0.002, move=move)
    lathe([(0.0085, 0), (0.0085, 0.004), (0.006, 0.010), (0, 0.011)], (-0.004, 0.011, 0.152), "M_TusGri", sides=14, move=move)
    lathe([(0.0065, 0), (0.0065, 0.007), (0, 0.008)], (0.012, -0.012, 0.152), "M_KirmiziKapak", sides=14, move=move)
    lathe([(0.0055, 0), (0.0055, 0.006), (0, 0.007)], (-0.021, 0.0, 0.139), "M_TusGri", axis=(-1, 0, 0), sides=12, move=move)
    box(-0.028, 0.0, -0.030, 0.030, -0.010, 0.004, "M_Kaucuk", bevel=0.005, move=move)


def boot(r, h, look="M_Hortum2", at=(0, 0, 0), folds=6):
    """Körük: kolun dibindeki lastik."""
    line = [(r, 0)]
    for i in range(folds):
        a = r * (1 - 0.72 * i / folds)
        line += [(a, h * (i + 0.35) / folds), (a - r * 0.11, h * (i + 0.8) / folds)]
    lathe(line + [(r * 0.2, h), (0, h)], at, look, sides=22)


def levye():
    """Ortadaki lövye: körük, eğri kol, kabza. Yüksekliği 0,48 m; kabzanın ortası 0,42 m'dedir."""
    boot(0.055, 0.10)
    eski.sweep([Vector(p) for p in ((0, 0, 0.05), (0.012, 0, 0.16), (0.004, 0, 0.26), (-0.028, 0, 0.345))], [0.014, 0.013, 0.0125, 0.013], "M_Cerceve", sides=14)
    grip((-0.030, 0, 0.340), 1.0, 6)


def side_stick():
    """Yan kol: konsolun üstünde kısa kabza."""
    boot(0.036, 0.035, folds=3)
    grip((0, 0, 0.034), 0.86, 8)


def throttle():
    """Gaz kolu: yandaki konsolda, eli saran geniş kabza. Dönme yeri konsolun 6 cm altındadır."""
    sheet([(-0.010, 0.05), (0.010, 0.05), (0.008, 0.135), (-0.008, 0.135)], -0.004, 0.004, "y", "M_KolMetal", bevel=0.001)
    box(-0.030, 0.040, -0.048, 0.026, 0.120, 0.165, "M_Kaucuk", bevel=0.012, segments=3)
    box(-0.022, 0.030, -0.052, -0.044, 0.130, 0.157, "M_Cerceve", bevel=0.002)
    for i in range(3):
        lathe([(0.0055, 0), (0.0055, 0.006), (0, 0.007)], (-0.030, -0.030 + i * 0.020, 0.146), ("M_TusGri", "M_Tus", "M_TusGri")[i], axis=(-1, 0, 0), sides=12)
    lathe([(0.008, 0), (0.008, 0.007), (0.005, 0.010), (0, 0.010)], (0.006, -0.018, 0.165), "M_TusGri", sides=14)


def yoke():
    """Lövye simidi: iki boynuz, ortada göbek. Dönme yeri göbektir, kolu aşağı iner."""
    arm = [Vector(p) for p in ((0, 0.135, 0.095), (-0.012, 0.150, 0.045), (-0.004, 0.142, -0.010), (0, 0.105, -0.034), (0, 0.050, -0.036), (0, 0, -0.030))]
    for s in (1, -1):
        path = [Vector((p.x, s * p.y, p.z)) for p in arm]
        eski.sweep(path, [0.0145, 0.0165, 0.016, 0.0145, 0.014, 0.016], "M_Kaucuk", sides=14)
        box(-0.010, 0.014, s * 0.135 - 0.014, s * 0.135 + 0.014, 0.088, 0.112, "M_Kaucuk", bevel=0.005)
        lathe([(0.0055, 0), (0.0055, 0.006), (0, 0.007)], (-0.010, s * 0.135, 0.101), "M_KirmiziKapak" if s > 0 else "M_TusGri", axis=(-1, 0, 0), sides=12)
    box(-0.028, 0.030, -0.050, 0.050, -0.056, -0.002, "M_Kaucuk", bevel=0.010, segments=3)
    plate(0.060, 0.032, 0.003, (0, -0.029), -0.028, -0.030, "M_Cerceve")
    label("LODOS", 0, -0.029, 0.009, Matrix.Identity(4), x=-0.0305)


def quadrant_lever(pair=False):
    """Orta kolondaki güç kolu; dönme yeri kolonun içindedir."""
    for y in ((-0.026, 0.026) if pair else (0,)):
        sheet([(-0.007, 0.0), (0.007, 0.0), (0.006, 0.150), (-0.006, 0.150)], y - 0.003, y + 0.003, "y", "M_KolMetal", bevel=0.001)
        box(-0.016, 0.018, y - 0.021, y + 0.021, 0.146, 0.176, "M_TusGri", bevel=0.007, segments=3)
        lathe([(0.004, 0), (0.004, 0.004), (0, 0.0045)], (-0.016, y, 0.162), "M_KirmiziKapak", axis=(-1, 0, 0), sides=10)


def cyclic():
    """Helikopterin orta kolu: dipten eğri yükselir."""
    boot(0.055, 0.09)
    eski.sweep([Vector(p) for p in ((0, 0, 0.04), (0.055, 0, 0.16), (0.060, 0, 0.30), (0.012, 0, 0.415), (-0.012, 0, 0.45))], [0.014, 0.0135, 0.013, 0.013, 0.013], "M_Cerceve", sides=14)
    grip((-0.014, 0, 0.445), 1.0, 4)


def collective():
    """Toplu kol: koltuğun solunda, öne doğru uzanır; dönme yeri arkadadır."""
    rod((0, 0, 0), (0.36, 0, 0.10), 0.013, "M_Cerceve", end=0.012, sides=14)
    rod((0.31, 0, 0.086), (0.44, 0, 0.122), 0.020, "M_Kaucuk", sides=18)
    move = Matrix.Translation((0.47, 0, 0.135)) @ Matrix.Rotation(radians(-16), 4, "Y")
    box(-0.030, 0.045, -0.034, 0.034, -0.018, 0.022, "M_Kaucuk", bevel=0.008, segments=3, move=move)
    for i in range(3):
        for k in range(2):
            lathe([(0.0055, 0), (0.0055, 0.005), (0, 0.006)], (-0.012 + i * 0.020, -0.016 + k * 0.032, 0.022), ("M_TusGri", "M_Tus", "M_KirmiziKapak")[(i + k) % 3], sides=12, move=move)


MOVING = {"Lovye": levye, "YanKol": side_stick, "GazKolu": throttle, "Simit": yoke, "GucKolu": quadrant_lever, "GucKoluCift": lambda: quadrant_lever(True), "Siklik": cyclic, "Kolektif": collective}


# --- Kokpitler ---
class Dressing:
    def __init__(self, name, spec, room):
        self.name, self.spec, self.room, self.moving, self.gone, self.extra = name, spec, room, [], [], {}

    def put(self, mesh, at, role, row=0, turn=None):
        self.moving.append({"mesh": mesh, "at_m": [round(at[0], 3), round(-at[1], 3), round(at[2], 3)], "role": role, "row": row, **({"turn_deg": turn} if turn else {})})

    def screens(self, face, x, taken, reach=0.12):
        """Bu yüzün ekranlarına kasa takar, yerlerini dolu yazar."""
        found = [s for s in self.room.screens if abs(s[2][0] - x) < reach]
        for ys, zs, xs in found:
            a = face.rect(ys, zs, sum(xs) / 2)
            bezel(a, face.raised(0.0025))
            taken.append((a[0] - 0.012, a[1] + 0.012, a[2] - 0.012, a[3] + 0.012))
        return found


def skin(face, y=None, z=None, look="M_PanelBoya", r=0.008):
    y, z = y or face.y, z or face.z
    plate(y[1] - y[0], z[1] - z[0], r, ((y[0] + y[1]) / 2, (z[0] + z[1]) / 2), 0.004, -0.0025, look, bevel=0.0008, move=face.move)


def fighter(d, upper, row):
    room, U = d.room, Face.of(upper)
    x0, zt = upper[2][0], upper[3][2]           # panelin üst kenarı
    half = upper[3][1]
    lower = min((f for f in room.lowers if 0 < f[2][0] - x0 < 0.12), key=lambda f: f[2][0] - x0)
    L = Face.of(lower)
    behind = max((f[2][0] for f in room.uppers if f[2][0] < x0 - 0.5), default=-9e9)  # arkadaki koltuğun paneli
    decks = [part for f in room.tops for part in [Room.part(f, behind + 0.05, x0 + 0.10)] if part]
    deck = decks[0][3][2] if decks else zt - 0.40
    # Kanopi eşiği: panelin iki yanında camın iç yüzüne kadar olan boşluk kapanır.
    def wall(x, z):
        return room.reach((x, 0, z), (0, 1, 0), 1.2)
    sill = next((z for z in (zt - 0.24 + 0.02 * i for i in range(12)) if wall(x0 + 0.03, z) < half + 0.30), zt - 0.16)
    W = max(half + 0.012, min(wall(x0 + 0.02, zt - 0.10), wall(x0 + 0.02, zt - 0.04), wall(x0 - 0.05, zt - 0.10)) - 0.014)
    zc = zt + 0.050
    fall = min(0.13, zc - (zt - 0.085))

    def top(y):
        a = abs(y)
        return zc + 0.012 * smooth(0.10, 0.17, a) - fall * smooth(min(half - 0.02, 0.86 * W), W, a)

    d.gone.append(((x0 - 0.06, -0.36, zt - 0.03), (x0 + 0.42, 0.36, zt + 0.42)))   # eski siperlik, gösterge camı ve dikmeleri
    hood(x0 - 0.036, top, W, min(0.62, room.reach((x0 + 0.05, 0, zc + 0.03), (1, 0, 0), 1.2) - 0.02), shell=room, sink=0.16)
    backing(x0 + 0.050, W - 0.004, sill - 0.06, top)
    # Üst panel
    taken = []
    skin(U)
    d.screens(U, x0, taken)
    # Yan kanatlar: panelden eşiğe
    side = []
    for s in (1, -1):
        if W - half > 0.03:
            y0, y1 = sorted((s * (half + 0.001), s * (W - 0.003)))
            low = max(U.z[0], (U.back @ Vector((x0, 0, sill - 0.05))).z)
            sheet([(y0, low), (y1, low), (y1, U.z[1] - (0.075 if s > 0 else 0.0) - 0.02), (y0, U.z[1] - (0.0 if s > 0 else 0.075) - 0.02)], 0.003, -0.0025, "x", "M_PanelBoya", bevel=0.0008, move=U.move)
            side.append((s, y0, y1, low, U.z[1] - 0.085))
    # Üstteki tuş takımı (ön cam göstergesinin altı)
    face = Face((-0.985, 0, 0.17), (x0 - 0.052, 0, zt - 0.004), (0.176, 0.088))
    m = face.move
    box(0.0, 0.075, -0.088, 0.088, -0.046, 0.046, "M_Cerceve", bevel=0.005, move=m)
    window(0.047, 0.031, 0.070, 0.017, "UHF 251.300", m, x=0.0, look="M_RakamYesil")
    window(-0.047, 0.031, 0.070, 0.017, "STPT 4", m, x=0.0, look="M_RakamYesil")
    keys = ("1", "2", "3", "4", "5", "6", "7", "8", "9", "SİL", "0", "GİR")
    for i, words in enumerate(keys):
        eski.button((1 - i % 3) * 0.0245, 0.0135 - (i // 3) * 0.0165, 0.019, 0.0115, "M_TusGri", m @ Matrix.Translation((0.004, 0, 0)), None, depth=0.007)
        label(words, (1 - i % 3) * 0.0245, 0.0135 - (i // 3) * 0.0165, 0.0075 if len(words) == 1 else 0.0056, m, x=-0.0076, look="M_YaziKoyu")
    for i, words in enumerate(("TLS1", "TLS2", "IFF", "LİSTE")):
        eski.button(0.062, 0.0135 - i * 0.0165, 0.026, 0.0115, "M_TusGri", m @ Matrix.Translation((0.004, 0, 0)), None, depth=0.007)
        label(words, 0.062, 0.0135 - i * 0.0165, 0.0056, m, x=-0.0076, look="M_YaziKoyu")
    for i in range(2):
        eski.knob(-0.063, 0.004 - i * 0.032, 0.0085, m @ Matrix.Translation((0.004, 0, 0)))
        label(("PRL", "SEL")[i], -0.063, -0.012 - i * 0.0285, 0.0052, m, x=-0.0006)
    taken.append((-0.094, 0.094, U.z[1] - 0.062, U.z[1]))
    taken += [(-0.19, -0.09, U.z[1] - 0.024, U.z[1]), (0.09, 0.19, U.z[1] - 0.024, U.z[1])]
    fill(U, taken, FRONT, start=row, small=(0.03, 0.028), big=(0.09, 0.05))
    # Ön cam göstergesi: gövde, mercek, ince çerçeve. Camını oyun çizer.
    if d.hud:
        hx, hz = x0 + 0.055, zc + 0.004
        box(hx - 0.035, hx + 0.20, -0.098, 0.098, zc - 0.045, hz + 0.018, "M_Cerceve", bevel=0.010, segments=3)
        lathe([(0.062, 0), (0.062, 0.004), (0.055, 0.006), (0.050, 0.003), (0, 0.005)], (hx + 0.085, 0, hz + 0.017), "M_Mercek2", sides=36)
        tilt, wide, high = 24, 0.215, 0.165
        gz = hz + 0.026 + high / 2 * math.cos(radians(tilt))
        gx = hx + 0.030
        for s in (1, -1):
            y = s * (wide / 2 + 0.004)
            sheet([(gx + 0.040, hz), (gx + 0.105, hz), (gx + 0.062, hz + 0.055), (gx + 0.010, hz + 0.105), (gx - 0.032, hz + 0.182), (gx - 0.040, hz + 0.180), (gx - 0.006, hz + 0.090)], y - 0.0028, y + 0.0028, "y", "M_Cerceve", bevel=0.0012)
        rod((gx - 0.036, -wide / 2 - 0.004, hz + 0.180), (gx - 0.036, wide / 2 + 0.004, hz + 0.180), 0.0024, "M_Cerceve")
        d.extra.setdefault("hud", []).append({"at_m": [round(gx, 3), 0, round(gz, 3)], "pitch_deg": tilt, "width_m": wide, "height_m": high})
    # Yan kanatlardaki kollar ve ikazlar
    for s, y0, y1, low, high_ in side:
        cy, w = (y0 + y1) / 2, y1 - y0
        on = U.raised(0.0025)
        if s > 0 and w > 0.034 and high_ - low > 0.15:
            gear_lever(cy, (low + high_) / 2, on)
        elif w > 0.03:
            n = int((high_ - low) / 0.021)
            for i in range(n):
                eski.button(cy, high_ - (i + 0.5) * 0.021, min(0.030, w - 0.012), 0.0125, ("M_IkazSari", "M_Tus", "M_IkazYesil", "M_Tus")[i % 4], on @ Matrix.Translation((0.004, 0, 0)))
    # Siperliğin altında ana ikazlar
    for s in (1, -1):
        for i, (look, words) in enumerate((("M_IkazKirmizi", "YANGIN"), ("M_IkazSari", "ANA İKAZ"))):
            y = s * (0.125 + 0.038 * i)
            eski.button(y, U.z[1] - 0.012, 0.030, 0.0135, look, U.raised(0.0), None)
            label(words, y, U.z[1] - 0.012, 0.0052, U.raised(0.0), x=-0.0135)
    # Alt panel: yedek göstergeler (oyun çizer) dışında kalan yerler
    skin(L)
    scale = min(1, d.scales[row])
    fx, fz = d.frames[row]
    gauges = []
    for y, z, w, h in ((0.165 * scale, fz - 0.234, 0.26, 0.0884), (-0.185 * scale, fz - 0.249, 0.22, 0.1188)):
        a = L.rect((y - w / 2 - 0.006, y + w / 2 + 0.006), (z - h / 2 - 0.006, z + h / 2 + 0.006), lower[2][0])
        ring([((a[0] + a[1]) / 2 + p, (a[2] + a[3]) / 2 + q) for p, q in rounded(a[1] - a[0] + 0.016, a[3] - a[2] + 0.016, 0.006)], [((a[0] + a[1]) / 2 + p, (a[2] + a[3]) / 2 + q) for p, q in rounded(a[1] - a[0], a[3] - a[2], 0.003)], 0, -0.018, "M_Cerceve", bevel=0.0018, move=L.move)
        gauges.append((a[0] - 0.009, a[1] + 0.009, a[2] - 0.009, a[3] + 0.009))
    fill(L, gauges, FRONT + LEFT, start=3 + row, small=(0.032, 0.03), big=(0.13, 0.07))
    # Yan konsollar
    lever = d.lever[row]
    for f in decks:
        for s, kits in ((1, LEFT), (-1, RIGHT)):
            face = Face.of(f)
            inner = 0.225 + (f[3][1] - 0.392)
            face.y = tuple(sorted((s * (f[3][1] - 0.004), s * inner)))
            skin(face, r=0.004)
            blocked = []
            if s > 0:  # gaz kolunun yuvası
                c = face.back @ Vector((lever[0], lever[1], f[3][2]))
                blocked.append((face.y[0], face.y[1], c.z - 0.085, c.z + 0.085))
                plate(0.10, 0.166, 0.012, (sum(face.y) / 2, c.z), 0, -0.012, "M_Cerceve", bevel=0.004, move=face.raised(0.0025))
                plate(0.012, 0.140, 0.005, (c.y, c.z), -0.0118, -0.0128, "M_Izgara", move=face.raised(0.0025))
                label("GAZ", c.y - 0.026, c.z + 0.058, 0.007, face.raised(0.0025), x=-0.0126)
                d.put("GazKolu", (lever[0] - 0.012, lever[1], f[3][2] - 0.045), "gaz", row)
            elif d.spec.get("side"):
                c = face.back @ Vector((d.stick[row][0] + 0.02, d.stick[row][1], f[3][2]))
                blocked.append((face.y[0], face.y[1], c.z - 0.065, c.z + 0.065))
                plate(0.11, 0.124, 0.02, (sum(face.y) / 2, c.z), 0, -0.010, "M_Cerceve", bevel=0.004, move=face.raised(0.0025))
                d.put("YanKol", (d.stick[row][0] + 0.02, sum(face.y) / 2, f[3][2] + 0.012), "lovye", row)
            fill(face, blocked, kits, start=row, small=(0.10, 0.05), big=(0.2, 0.082))
            # Duvarda hortum, harita lambası ve tutamak
            y = s * (f[3][1] + 0.012)
            pipe([(f[2][0] + 0.10, y, deck + 0.05), (f[2][0] + 0.45, y, deck + 0.075), (f[3][0] - 0.15, y, deck + 0.06), (f[3][0] - 0.02, y, deck + 0.02)], 0.008, "M_Hortum2", sides=10)
    zones = [(lever[0] - 0.16, 0.20, deck + 0.002), (lever[0] + 0.16, 0.47, deck + 0.28)]
    d.gone.append(tuple(zones))                                                       # eski gaz kolu
    d.gone.append(((x0 - 0.45, -0.07, lower[2][2] - 0.03), (x0 - 0.16, 0.07, deck + 0.32)))   # eski lövye
    if not d.spec.get("side"):  # kabza ekranların altında kalır
        hand = min(d.stick[row][2], upper[2][2] - 0.045)
        d.put("Lovye", (d.stick[row][0] + 0.05, 0, hand - 0.42), "lovye", row)
        d.extra.setdefault("lovye", []).append([round(d.stick[row][0], 3), 0.03, round(hand, 3)])
    # Döşemeden kokpite taşan beyaz iniş takımı yuvası, yüzlerinin 4 mm iki yanına konan koyu kopyalarla örtülür.
    floor = lower[2][2]
    rise = [p for name, p in room.bays if min(q.x for q in p) < x0 + 0.02 and max(q.x for q in p) > x0 - 1.7 and max(q.z for q in p) > floor - 0.004 and ("Yuva" in name or max(q.z for q in p) < floor + 0.12 and max(abs(q.y) for q in p) < 0.3)]
    if rise:
        bm = bmesh.new()
        for p in rise:
            n = (p[1] - p[0]).cross(p[2] - p[0])
            if n.length > 1e-9:
                for s in (0.004, -0.004):
                    bm.faces.new([bm.verts.new(q + n.normalized() * s) for q in p])
        add(bm, "M_Cerceve")
    # Pedallar
    for s in (1, -1):
        for y in (s * 0.105,):
            sheet([(x0 - 0.045, lower[2][2] + 0.008), (x0 - 0.035, lower[2][2] + 0.003), (x0 + 0.010, lower[2][2] + 0.103), (x0, lower[2][2] + 0.108)], y - 0.045, y + 0.045, "y", "M_KolMetal", bevel=0.003)


def quadrant(d, face, x, engines, kits):
    """Orta kolonun üstü: güç kolları, kanatçık ve hava freni kolu, arkasında modüller."""
    w = face.y[1] - face.y[0]
    c = face.back @ Vector((x, 0, 0))
    a = (face.y[0], face.y[1], c.z - 0.13, c.z + 0.12)
    m = face.raised(0.0025) @ Matrix.Translation((0, 0, c.z))
    # Kavisli gövde
    line = [(0.0, -0.125)] + [(-0.052 * math.sin(math.pi * i / 12) ** 0.8, -0.125 + 0.24 * i / 12) for i in range(1, 12)] + [(0.0, 0.115)]
    sheet(line, -w * 0.40, w * 0.40, "y", "M_ModulBoya", bevel=0.002, move=m)
    spread = [0.030 * (i - (engines - 1) / 2) for i in range(engines)] if engines > 2 else ([-0.026, 0.026] if engines == 2 else [0])
    for y in spread:
        for k in range(1, 12):
            p, q = line[k], line[k + 1] if k < 11 else line[12]
            box(min(p[0], q[0]) - 0.0012, max(p[0], q[0]) - 0.0002, y - 0.0035, y + 0.0035, p[1], q[1], "M_Izgara", move=m)
    for s, words in ((1, "HAVA FRENİ"), (-1, "FLAP")):
        y = s * w * 0.31
        rod((-0.030, y, -0.02), (-0.105, y, -0.045 if s > 0 else 0.0), 0.0045, "M_KolMetal", move=m)
        box(-0.118, -0.098, y - 0.013, y + 0.013, -0.058 if s > 0 else -0.012, -0.034 if s > 0 else 0.012, "M_TusGri", bevel=0.004, move=m)
        label(words, y, -0.095, 0.0055, m, x=-0.030)
        lathe([(0.098, -0.012), (0.105, -0.010), (0.105, 0.010), (0.098, 0.012), (0.02, 0.012), (0.02, -0.012)], (0.022, s * (w * 0.40 + 0.014), 0.0), "M_Tus", axis=(0, 1, 0), sides=40, move=m)   # denge tekeri
    base = face.move @ Vector((0.055, 0, c.z - 0.005))
    if engines == 2:
        d.put("GucKoluCift", base, "guc")
    else:
        for i, y in enumerate(spread):
            d.put("GucKolu", (base.x, y, base.z), "guc")
    return a


def unit(area, move, seed=0):
    """Uçuş bilgisayarı: ekranı ve harf tuşları olan kutu."""
    y0, y1, z0, z1 = area
    w, h, cy = y1 - y0 - 0.004, z1 - z0 - 0.004, (y0 + y1) / 2
    plate(w, h, 0.004, (cy, (z0 + z1) / 2), 0, -0.010, "M_Modul", bevel=0.0015, move=move)
    sh = h * 0.40
    sz = z1 - 0.008 - sh / 2
    plate(w * 0.74, sh, 0.002, (cy, sz), -0.0095, -0.0105, "M_Izgara", move=move)
    for i, words in enumerate(("INIT 1/2", "KYA / ESB", "FL240", "GİDİŞ 01", "YAKIT 8.4", "<SAYFA")):
        label(words, cy + w * (0.18 if i % 2 == 0 else -0.10), sz + sh * (0.38 - 0.15 * i), sh * 0.105, move, x=-0.0109, look="M_RakamYesil" if i % 2 else "M_Rakam")
    for s in (1, -1):
        for i in range(6):
            plate(0.010, 0.0055, 0.001, (cy + s * (w / 2 - 0.0085), sz + sh * (0.40 - 0.16 * i)), -0.010, -0.0135, "M_TusGri", move=move)
    rows, cols = 6, 8
    area_h = h - sh - 0.024
    for i in range(rows * cols):
        r_, c_ = divmod(i, cols)
        plate(w / cols * 0.74, area_h / rows * 0.70, 0.001, (cy + ((cols - 1) / 2 - c_) * (w * 0.92) / cols, z0 + 0.008 + (rows - r_ - 0.5) * area_h / rows), -0.010, -0.0138, "M_TusGri" if (i + seed) % 7 else "M_Tus", move=move)


def glare_panel(d, x, z, half, ys, wide=0.60, high=0.062, boeing=False):
    """Siperliğin önündeki uçuş kılavuzu paneli ve iki pilotun ekran seçme kutuları."""
    face = Face((-0.97, 0, 0.24), (x, 0, z), (wide, high))
    m = face.move
    box(0.0, 0.09, -wide / 2, wide / 2, -high / 2, high / 2, "M_ModulBoya", bevel=0.004, move=m)
    names, values = ("HIZ", "YÖN", "İRTİFA", "DÜŞEY"), ("- - -", "- - -", "10000", "- - - -")
    for i, (n, v) in enumerate(zip(names, values)):
        y = (1.5 - i) * wide * 0.235
        window(y, 0.014, 0.058, 0.017, v, m, x=0.0)
        label(n, y + 0.0, 0.0268, 0.0058, m, x=-0.0006)
        eski.knob(y, -0.013, 0.0105, m @ Matrix.Translation((0.004, 0, 0)))
        for s in (1, -1):
            eski.button(y + s * 0.030, -0.014, 0.016, 0.0125, "M_Tus", m @ Matrix.Translation((0.004, 0, 0)), None, depth=0.006)
            label((("LOC", "A/THR"), ("OP1", "OP2"), ("GEÇİŞ", "ALT"), ("APPR", "SEV"))[i][s > 0], y + s * 0.030, -0.014, 0.0044, m, x=-0.0068)
    for s in (1, -1):
        cy = s * (abs(ys) + 0.0)
        w = min(0.22, 2 * (half - abs(ys)) - 0.02)
        box(0.0, 0.08, cy - w / 2, cy + w / 2, -high * 0.42, high * 0.42, "M_ModulBoya", bevel=0.004, move=m)
        window(cy + w * 0.30, 0.008, w * 0.26, 0.016, "1013", m, x=0.0)
        for i in range(3):
            eski.knob(cy + w * (0.02 - 0.19 * i), 0.004, 0.0095, m @ Matrix.Translation((0.004, 0, 0)))
            label(("KİP", "MENZİL", "QNH")[i], cy + w * (0.02 - 0.19 * i), -0.0145, 0.0048, m, x=-0.0006)
        gap = cy - s * (w / 2 + 0.024)
        for i, (look, words) in enumerate((("M_IkazKirmizi", "ANA UYARI"), ("M_IkazSari", "ANA İKAZ"))):
            eski.button(gap, 0.013 - 0.026 * i, 0.030, 0.019, look, m @ Matrix.Translation((0.004, 0, 0)), None)
            label(words, gap, 0.013 - 0.026 * i, 0.0048, m, x=-0.0098)


def overhead(d, x, width, length, z, kits, tilt=12, levers=0):
    """Tavan paneli: gözün üstünde, öne doğru alçalmaz; modüller iki yarıya dizilir."""
    n = Vector((-math.sin(radians(tilt)), 0, -math.cos(radians(tilt))))
    face = Face(n, (x, 0, z), (width, length))
    skin(face, r=0.012)
    box(0.004, 0.05, face.y[0], face.y[1], face.z[0], face.z[1], "M_PanelBoya", bevel=0.01, move=face.move)
    blocked = []
    if levers:
        blocked.append((-width / 2, width / 2, face.z[1] - 0.09, face.z[1]))
        for i in range(levers):
            y = 0.05 * (i - (levers - 1) / 2)
            rod((0, y, face.z[1] - 0.03), (-0.11, y, face.z[1] - 0.055), 0.006, "M_KolMetal", move=face.move)
            box(-0.135, -0.105, y - 0.014, y + 0.014, face.z[1] - 0.070, face.z[1] - 0.045, "M_SariKol" if i % 2 else "M_KirmiziKapak", bevel=0.005, move=face.move)
    fill(face, blocked, kits, look="M_ModulBoya", small=(0.08, 0.05), big=(0.155, 0.10))


def airliner(d, upper, light=False):
    room, U = d.room, Face.of(upper)
    x0, zt, half = upper[2][0], upper[3][2], upper[3][1]
    rim = max((abs(y) for s in room.screens if abs(s[2][0] - x0) < 0.12 for y in s[0]), default=0)
    if rim + 0.02 > half:  # burnu dar uçakta eski panelin camdan taşan köşeleri atılmıştır; yenisi dış ekranları da taşır
        half = rim + 0.035
        U.y = (-half, half)
    lower = min((f for f in room.lowers if 0 < f[2][0] - x0 < 0.15), key=lambda f: f[2][0] - x0)
    L = Face.of(lower)
    seat = d.seats[0]                       # pilotun koltuğu (x, |y|, z)
    ys = seat[1]
    zc = zt + 0.052
    W = min(half + 0.02, min(room.reach((x0 + 0.02, 0, zt - 0.05), (0, s, 0), 3) for s in (1, -1)) - 0.015)
    reach = min(room.reach((x0 + 0.05, y, zc + 0.02), (1, 0, 0), 1.5) for y in (-0.5 * W, 0, 0.5 * W))
    hood(x0 - 0.050, lambda y: zc + 0.012 - 0.030 * smooth(0.90 * W, W, abs(y)), W, min(0.60, reach + 0.03), shell=room, thick=0.030, sink=0.05, taper=0.20)
    d.gone.append(((x0 - 0.06, -half - 0.1, zt - 0.004), (x0 + 0.50, half + 0.1, zt + 0.12)))
    backing(x0 + 0.060, W - 0.004, zt - 0.10, lambda y: zc + 0.012 - 0.030 * smooth(0.90 * W, W, abs(y)))
    taken = []
    skin(U)
    found = d.screens(U, x0, taken)
    if not light:
        glare_panel(d, x0 - 0.078, zt + 0.014, half, ys, wide=min(0.60, 2 * (ys - 0.22)) if ys > 0.4 else 0.40)
    # Ortadaki ekranın solunda yedek gösterge (oyun çizer), sağında iniş takımı kolu
    middle = [s for s in found if abs(s[0][0] + s[0][1]) < 0.06]
    if middle and not light:
        edge = middle[0][0][1]
        inner = min((s[0][0] for s in found if s[0][0] > edge), default=half)
        cy, w = (edge + inner) / 2, inner - edge - 0.05
        on = U.raised(0.0025)
        if w > 0.05:
            gear_lever(-cy, -0.005, on)
            taken.append((-cy - w / 2 - 0.004, -cy + w / 2 + 0.004, -0.085, 0.090))
            w = min(w, 0.15)
            h = w * 0.34
            p = U.raised(0.010) @ Vector((0, cy, 0.045))
            d.extra["yedek"] = {"at_m": [round(p.x, 4), round(-p.y, 4), round(p.z, 4)], "pitch_deg": 14, "width_m": round(w, 3), "height_m": round(h, 4)}
            ring([(cy + a, 0.045 + b) for a, b in rounded(w + 0.028, h + 0.024, 0.006)], [(cy + a, 0.045 + b) for a, b in rounded(w + 0.012, h + 0.012, 0.003)], 0, -0.016, "M_Cerceve", bevel=0.0018, move=on)
            taken.append((cy - w / 2 - 0.018, cy + w / 2 + 0.018, 0.045 - h / 2 - 0.016, 0.045 + h / 2 + 0.016))
    fill(U, taken, FRONT, look="M_ModulBoya", small=(0.045, 0.032), big=(0.13, 0.09))
    # Alt panelin üst sırası
    skin(L)
    L.z = (L.z[1] - 0.11, L.z[1] - 0.004)
    deck = next((f for f in room.tops if f[2][0] < x0), None)
    hub = deck[3][1] + 0.02 if deck else 0.16
    fill(L, [(-hub, hub, L.z[0], L.z[1])], FRONT + LEFT, look="M_ModulBoya", start=2, small=(0.10, 0.08), big=(0.16, 0.11))
    # Orta kolon
    if deck:
        face = Face.of(deck)
        x_front = deck[3][0]
        skin(face, r=0.006)
        blocked = []
        wide = face.y[1] - face.y[0]
        near = 0.0
        if wide > 0.36:  # iki uçuş bilgisayarı
            for s in (1, -1):
                a = tuple(sorted((s * 0.006, s * (wide / 2 - 0.006)))) + (face.z[1] - 0.225, face.z[1] - 0.005)
                unit(a, face.raised(0.0025), seed=s)
            blocked.append((face.y[0], face.y[1], face.z[1] - 0.228, face.z[1]))
            near = 0.235
        blocked.append(quadrant(d, face, x_front - near - 0.135, d.engines, PEDESTAL))
        fill(face, blocked, PEDESTAL, look="M_ModulBoya", small=(0.12, 0.05), big=(0.19, 0.095))
        d.gone.append(((deck[2][0] - 0.05, -hub, deck[3][2] - 0.12), (x_front + 0.05, hub, deck[3][2] + 0.30)))     # eski güç kolları
    # Lövye ya da yan kol
    for s in (1, -1):
        d.gone.append(((x0 - 0.52, s * ys - 0.26, lower[2][2] - 0.02), (x0 - 0.02, s * ys + 0.26, zt - 0.05)))
        if d.spec.get("side"):
            wall_ = min(room.reach((seat[0] + 0.35, s * ys, seat[2] + dz), (0, s, 0), 2) for dz in (-0.1, 0.0)) + ys
            y1 = min(wall_ - 0.01, half + 0.18)
            y0, zs = y1 - 0.22, seat[2] - 0.17
            line = tuple(sorted((s * y0, s * y1)))
            box(x0 - 0.98, x0 - 0.03, *line, zs - 0.40, zs, "M_PanelBoya", bevel=0.01)
            deck_ = Face((0, 0, 1), (x0 - 0.50, s * (y0 + y1) / 2, zs), (0, 0))
            deck_.y, deck_.z = (-0.10, 0.10), (-0.44, 0.44)
            at = seat[0] + 0.40
            c = (deck_.back @ Vector((at, 0, zs))).z
            plate(0.12, 0.13, 0.02, (0, c), 0, -0.010, "M_Cerceve", bevel=0.004, move=deck_.raised(0.0))
            fill(deck_, [(-0.10, 0.10, c - 0.07, c + 0.07)], LEFT if s > 0 else RIGHT, look="M_ModulBoya", small=(0.1, 0.06), big=(0.2, 0.10), up=0.0)
            d.put("YanKol", (at, s * (y0 + y1) / 2, zs + 0.010), "lovye")
            d.extra["yan_kol"] = [round(at, 3), round((y0 + y1) / 2, 3), round(zs + 0.09, 3)]
        else:
            hx, hz = d.yoke[0], d.yoke[1]
            d.put("Simit", (hx, s * ys, hz), "simit")
            if light:
                rod((hx, s * ys, hz - 0.03), (x0 + 0.01, s * ys, hz - 0.03), 0.013, "M_KolMetal", sides=16)
                lathe([(0.034, 0), (0.034, -0.006), (0.016, -0.012), (0, -0.012)], (x0 + 0.01, s * ys, hz - 0.03), "M_Kaucuk", axis=(1, 0, 0), sides=24)
            else:
                eski.sweep([Vector((hx + 0.02, s * ys, hz - 0.03)), Vector((hx + 0.045, s * ys, hz - 0.12)), Vector((hx + 0.05, s * ys, hz - 0.30)), Vector((hx + 0.05, s * ys, lower[2][2] + 0.02))], [0.020, 0.024, 0.026, 0.030], "M_Cerceve", sides=16)
        for k in (-1, 1):  # pedallar
            y, z = s * ys + k * 0.10, lower[2][2] + 0.10
            sheet([(x0 - 0.075, z), (x0 - 0.060, z - 0.006), (x0 - 0.015, z + 0.135), (x0 - 0.028, z + 0.14)], y - 0.05, y + 0.05, "y", "M_KolMetal", bevel=0.003)
    # Tavan paneli ve ortada pusula
    up = room.reach((seat[0] + 0.05, 0, seat[2] + 0.35), (0, 0, 1), 1.6)
    if light:
        for i, (y, look, words) in enumerate(((0.045, "M_Kaucuk", "GAZ"), (0.0, "M_KirmiziKapak", "KARIŞIM"), (-0.045, "M_TusGri", "KARB. ISI"))):
            p = L.raised(0.0025)
            rod((0, y, L.z[1] - 0.05), (-0.055, y, L.z[1] - 0.05), 0.0045, "M_KolMetal", move=p)
            lathe([(0.013, 0), (0.016, -0.006), (0.014, -0.016), (0, -0.018)], (-0.052, y, L.z[1] - 0.05), look, axis=(1, 0, 0), sides=20, move=p)
            label(words, y, L.z[1] - 0.076, 0.0062, p, x=-0.0006)
    elif up < 1.4:
        overhead(d, seat[0] + 0.16, min(0.66, 1.3 * ys), 0.56, seat[2] + 0.35 + up - 0.075, ROOF)
    if up < 1.4:
        lathe([(0, -0.03), (0.026, -0.024), (0.030, 0.0), (0.026, 0.020), (0, 0.024)], (x0 + 0.18, 0, zc + 0.045), "M_Cerceve", axis=(-1, 0, 0), sides=26)
        plate(0.036, 0.018, 0.003, (0, zc + 0.045), x0 + 0.156, x0 + 0.1545, "M_Izgara")
        label("33  N  3", 0, zc + 0.045, 0.008, Matrix.Translation((x0 + 0.154, 0, 0)), x=0)
        rod((x0 + 0.18, 0, zc), (x0 + 0.18, 0, zc + 0.03), 0.008, "M_Cerceve")


def helicopter(d, upper):
    room, U = d.room, Face.of(upper)
    x0, zt, half = upper[2][0], upper[3][2], upper[3][1]
    lower = min((f for f in room.lowers if 0 < f[2][0] - x0 < 0.15), key=lambda f: f[2][0] - x0)
    L = Face.of(lower)
    seat = d.seats[0]
    ys = d.pilot
    zc = zt + 0.060
    W = min(half + 0.03, min(room.reach((x0 + 0.02, 0, zt - 0.03), (0, s, 0), 3) for s in (1, -1)) - 0.012)
    hood(x0 - 0.042, lambda y: zc + 0.012 - 0.07 * smooth(0.90 * W, W, abs(y)), W, 0.42, lip=0.03, shell=room, thick=0.034, sink=0.08, inside=True)
    d.gone.append(((x0 - 0.08, -half - 0.1, zt - 0.004), (x0 + 0.50, half + 0.1, zt + 0.10)))
    backing(x0 + 0.060, W - 0.004, zt - 0.10, lambda y: zc + 0.012 - 0.07 * smooth(0.90 * W, W, abs(y)))
    taken = []
    skin(U)
    d.screens(U, x0, taken)
    # Üstte ikaz şeridi
    on = U.raised(0.0025)
    for s in (1, -1):
        for i, (look, words) in enumerate((("M_IkazKirmizi", "YANGIN"), ("M_IkazSari", "ANA İKAZ"), ("M_IkazKirmizi", "ROTOR"), ("M_IkazSari", "YAKIT"))):
            y = s * ys + (1.5 - i) * 0.036
            eski.button(y, U.z[1] - 0.014, 0.030, 0.015, look, on @ Matrix.Translation((0.004, 0, 0)), None)
            label(words, y, U.z[1] - 0.014, 0.005, on, x=-0.0098)
        taken.append((s * ys - 0.074, s * ys + 0.074, U.z[1] - 0.026, U.z[1]))
    fill(U, taken, FRONT + HELI, small=(0.045, 0.032), big=(0.12, 0.085))
    skin(L)
    L.z = (L.z[1] - 0.10, L.z[1] - 0.004)
    hub = min(0.155, ys - 0.14)
    fill(L, [(-hub, hub, L.z[0], L.z[1])], FRONT + RIGHT, start=2, small=(0.09, 0.06), big=(0.15, 0.10))
    # Koltukların arasındaki konsol: öne doğru yükselen iki düzlem
    floor = lower[2][2]
    back = seat[0] + 0.18
    zf, zb = lower[3][2] - 0.035, max(floor + 0.16, seat[2] - 0.32)
    if hub > 0.07:
        xm = x0 - 0.16
        sheet([(back, floor), (x0 + 0.05, floor), (x0 + 0.05, zf), (xm, zf - 0.075), (back, zb)], -hub, hub, "y", "M_PanelBoya", bevel=0.006)
        for a, b in (((xm, zf - 0.075), (x0 + 0.03, zf)), ((back, zb), (xm, zf - 0.075))):
            run = Vector((b[0] - a[0], 0, b[1] - a[1]))
            n = Vector((-run.z, 0, run.x)).normalized()
            face = Face(n, ((a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2), (2 * hub - 0.012, run.length - 0.008))
            fill(face, [], HELI if a[0] == back else HELI[4:], start=0, small=(0.10, 0.05), big=(min(0.19, 2 * hub), 0.09), up=0.0)
    # Kollar
    for s in (1, -1):
        d.put("Siklik", (d.cyclic[0] + 0.03, s * ys - 0.03, d.cyclic[1] - 0.52), "siklik")
        d.put("Kolektif", (d.collective[0] - 0.40, s * ys + 0.27, d.collective[1] - 0.115), "kolektif")
        d.gone.append(((d.cyclic[0] - 0.22, s * ys - 0.15, floor - 0.02), (d.cyclic[0] + 0.22, s * ys + 0.15, d.cyclic[1] + 0.25)))
        for k in (-1, 1):
            y, z = s * ys + k * 0.10, floor + 0.05
            sheet([(x0 - 0.13, z), (x0 - 0.115, z - 0.006), (x0 - 0.065, z + 0.15), (x0 - 0.08, z + 0.155)], y - 0.045, y + 0.045, "y", "M_KolMetal", bevel=0.003)
    up = room.reach((seat[0] + 0.12, 0, seat[2] + 0.35), (0, 0, 1), 1.6)
    if up < 1.4:
        x, z, wide, long = seat[0] + 0.22, seat[2] + 0.35, min(0.42, 1.4 * ys), 0.48
        # Tavan öne ve yanlara alçalır: panelin arkası (5 cm) hiçbir köşede tavanı delmesin.
        roof = [room.reach((x + dx, y, z), (0, 0, 1), 1.6) + math.tan(radians(12)) * dx - 0.058 for dx in (-long / 2, 0, long / 2) for y in (-wide / 2, 0, wide / 2)]
        overhead(d, x, wide, long, z + min(up - 0.075, *roof), HELI_ROOF, levers=2)


def tandem(d, upper, row):
    """Art arda oturulan helikopterin paneli: ekranların çevresi modül, ikaz ve saat dolar; kumanda kolları arkadaki pilottadır."""
    U, taken = Face.of(upper), []
    skin(U)
    d.screens(U, upper[2][0], taken)
    if d.spec.get("gap") and row == 1:  # ortadaki ikaz penceresi (gorsel_uret.py)
        taken.append((-0.056, 0.056, (U.z[0] + U.z[1]) / 2 - 0.075, (U.z[0] + U.z[1]) / 2 + 0.02))
    on = U.raised(0.0025)
    for i, (look, words) in enumerate((("M_IkazKirmizi", "YANGIN"), ("M_IkazSari", "ANA İKAZ"), ("M_IkazKirmizi", "ROTOR"), ("M_IkazSari", "YAKIT"))):
        y = (1.5 - i) * 0.036
        eski.button(y, U.z[1] - 0.014, 0.030, 0.015, look, on @ Matrix.Translation((0.004, 0, 0)), None)
        label(words, y, U.z[1] - 0.014, 0.005, on, x=-0.0098)
    taken.append((-0.074, 0.074, U.z[1] - 0.026, U.z[1]))
    fill(U, taken, HELI + FRONT if row else RIGHT[1:2] + HELI + FRONT, start=3 * row, small=(0.040, 0.030), big=(0.11, 0.075))
    L = Face.of(min(d.room.lowers, key=lambda f: abs(f[2][0] - upper[3][0])))  # ekranların altındaki dik yüz
    skin(L)
    fill(L, [], FRONT + RIGHT + HELI, start=5 * row, small=(0.075, 0.050), big=(0.125, 0.085))
    if row == 1:
        (x, y, z), (cx, cy, cz) = d.cyclic, d.collective
        d.put("Siklik", (x + 0.03, y, z - 0.52), "siklik")
        d.put("Kolektif", (cx - 0.40, cy, cz - 0.115), "kolektif")


def export(name, out):
    spec = {"panel": (0, 0)}
    return eski.export(name, os.path.join(out, name), spec)


def build(name, spec, source, out, data):
    seats = data["seats"]
    front = max(s[0] for s in seats)
    room = Room(source, (min(s[0] for s in seats) - 1.0, front + 3.0), spec["kind"] == "tandem")
    d = Dressing(name, spec, room)
    d.seats = seats
    for key in ("frames", "scales", "lever", "stick", "yoke", "cyclic", "collective", "pilot", "engines", "hud"):
        setattr(d, key, data.get(key))
    uppers = room.uppers
    # Ölçü bitti: sahne boşalır, donanım kurulur.
    bicim.start()
    FONTS.clear()
    looks(spec["paint"])
    material("M_RakamYesil", (0.05, 0.22, 0.08), 0.5, shine=0.2)
    material("M_YaziKoyu", (0.008, 0.008, 0.008), 0.7, shine=0.2)
    material("M_Mercek2", (0.010, 0.030, 0.022), 0.06, shine=0.8)
    if spec["kind"] == "savas":
        for row, f in enumerate(uppers[:len(d.frames)]):
            fighter(d, f, row)
    elif spec["kind"] == "tandem":
        for row, f in enumerate(uppers[:len(d.frames)]):
            tandem(d, f, row)
    elif spec["kind"] == "helikopter":
        helicopter(d, uppers[0])
    else:
        airliner(d, uppers[0], light=spec["kind"] == "hafif")
    count = {}
    for o, _ in bicim.parts:
        o.data.calc_loop_triangles()
        count[o.data.materials[0].name] = count.get(o.data.materials[0].name, 0) + len(o.data.loop_triangles)
    print("URETILDI sayım", sorted(count.items(), key=lambda t: -t[1])[:6])
    faces = export("Kokpit_" + name, out)
    gone = strip(source, os.path.join(out, name, "FBX", f"SK_{name}.fbx"), d.gone)
    print(f"URETILDI {name}: {gone} eski parça söküldü, donanım {faces} üçgen")
    return {"moving": d.moving, **d.extra}, hashlib.md5((digest(source) + repr([[[round(v, 4) for v in p] for p in b] for b in d.gone])).encode()).hexdigest()


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out, store = args[0], args[1]
    chosen = [a for a in args[2:] if a in MODELS] if args[2:] else list(MODELS)
    with open(os.path.join(HERE, "kokpit_olcu.json"), encoding="utf-8") as f:
        sizes = json.load(f)
    places = {}
    if os.path.isfile(PLACES):
        with open(PLACES, encoding="utf-8") as f:
            places = json.load(f)
    tools = (__file__, os.path.join(HERE, "bicim.py"), os.path.join(HERE, "kokpit_uret.py"))

    def fresh(folder, now):
        mark = os.path.join(folder, "ozet.txt")
        return os.path.isfile(mark) and open(mark, encoding="ascii").read() == now

    def stamp(folder, now):
        with open(os.path.join(folder, "ozet.txt"), "w", encoding="ascii") as f:
            f.write(now)

    now = digest(*tools)
    for name, make in MOVING.items():
        folder = os.path.join(out, "Kokpit_" + name)
        if chosen and not fresh(folder, now):
            bicim.start()
            FONTS.clear()
            looks(GREY)
            make()
            print(f"URETILDI Kokpit_{name}: {export('Kokpit_' + name, out)} üçgen")
            stamp(folder, now)
    for name in chosen:
        source = sizes[name]["source"]  # Uretilen/: dışını helikopter_uret.py'nin çizdiği model
        source = os.path.join(os.path.dirname(os.path.abspath(out)), source) if source.startswith("Uretilen/") else os.path.join(store, source)
        now = digest(source, *tools)
        folders = os.path.join(out, name), os.path.join(out, "Kokpit_" + name)
        if name in places and fresh(folders[1], now):
            continue
        places[name], cut = build(name, MODELS[name], source, out, sizes[name])
        stamp(folders[0], cut)  # sökülen parçalar değişmediyse iskeletli model yeniden alınmaz
        stamp(folders[1], now)
        with open(PLACES, "w", encoding="utf-8", newline="\n") as f:
            json.dump(places, f, ensure_ascii=False, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
