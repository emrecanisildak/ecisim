# AssetStore'da bulunmayan yapılar: kömürlük, garaj, tek göz ev, kerpiç ev, ahır, ambar, dar cepheli bitişik apartman. bina_uret.py çağırır; malzemeler depodaki
# konutlarınkidir (malzeme.json), ölçüler Konya'daki ayak izlerinin en sık görülen boylarıdır.
# Eksenler: giriş -y'de, z = 0 zemin, metre.
import math

import bpy
import numpy as np

# Dokunun metredeki tekrarı; depodaki modellerden ölçüldü.
DOSEME = {"hbrick": 0.575, "bred": 0.526, "conc": 0.294, "concd": 0.333, "concl": 0.313, "cgalv": 0.5, "crust": 0.5, "cred": 0.455, "cgreen": 0.455, "otile": 0.417, "rtile": 0.455,
          "kerp": 0.385, "kerpr": 0.385, "kerpg": 0.278, "kerpw": 0.294, "logw": 0.625, "oldw": 0.556, "chw": 0.556, "rub": 0.385, "membr": 0.278, "pl_white": 0.333, "cream": 0.333, "cu_w": 0.5, "cu_o": 0.5, "goods": 0.33}
Z = np.array((0.0, 0.0, 1.0))


class Cizim:
    def __init__(self): self.kose, self.yuz, self.uv, self.malz = [], [], [], []

    def yuzey(self, noktalar, malz, yon=None, yukari=Z):
        """Düz çokgen; doku yüzeyin kendi düzleminde serilir. yon: dışarı bakan taraf."""
        q = np.array(noktalar, float)
        n = np.cross(q[1] - q[0], q[2] - q[0])
        n /= np.linalg.norm(n)
        if yon is not None and n @ np.asarray(yon, float) < 0: q, n = q[::-1], -n
        v = np.asarray(yukari, float) - (np.asarray(yukari, float) @ n) * n
        if np.linalg.norm(v) < 0.1: v = np.array((0, 1, 0.0)) - n[1] * n
        v /= np.linalg.norm(v)
        u, o, t = np.cross(v, n), len(self.kose), DOSEME.get(malz, 0.4)
        self.kose += q.tolist()
        self.yuz.append(list(range(o, o + len(q))))
        self.uv += [(float(p @ u) * t, float(p @ v) * t) for p in q]
        self.malz.append(malz)

    def kutu(self, a, b, malz, atla=""):
        """atla: çizilmeyen yüzler; x X y Y z Z (küçük harf alçak uç)."""
        (x0, y0, z0), (x1, y1, z1) = a, b
        for ad, q, yon in (("x", ((x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)), (-1, 0, 0)), ("X", ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), (1, 0, 0)),
                           ("y", ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), (0, -1, 0)), ("Y", ((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)), (0, 1, 0)),
                           ("z", ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)), (0, 0, -1)), ("Z", ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), (0, 0, 1))):
            if ad not in atla: self.yuzey(q, malz, yon)

    def silindir(self, a, b, r, malz, n=10, kapak=True):
        a, b = np.array(a, float), np.array(b, float)
        e = (b - a) / np.linalg.norm(b - a)
        s = np.cross(e, Z if abs(e[2]) < 0.9 else (1, 0, 0))
        s /= np.linalg.norm(s)
        t = np.cross(e, s)
        halka = [s * math.cos(2 * math.pi * i / n) * r + t * math.sin(2 * math.pi * i / n) * r for i in range(n)]
        for i in range(n): self.yuzey((a + halka[i], a + halka[(i + 1) % n], b + halka[(i + 1) % n], b + halka[i]), malz, halka[i] + halka[(i + 1) % n], e)
        if kapak: self.yuzey([a + h for h in halka], malz, -e); self.yuzey([b + h for h in halka], malz, e)

    def duvar(self, p0, p1, z1, malz, bosluk=(), z0=0.0, derin=0.16):
        """p0'dan p1'e duvar; dış yüzü sağda. bosluk: (baş, son, alt, üst, tür)."""
        p0, p1 = np.array((*p0, 0.0)), np.array((*p1, 0.0))
        boy = np.linalg.norm(p1 - p0)
        e = (p1 - p0) / boy
        n = np.cross(e, Z)
        nokta = lambda s, z, d=0.0: p0 + e * s + Z * z - n * d
        ss, zz = sorted({0.0, boy, *(k for b in bosluk for k in b[:2])}), sorted({z0, z1, *(k for b in bosluk for k in b[2:4])})
        for a, b in zip(ss, ss[1:]):
            for c, d in zip(zz, zz[1:]):
                if not any(k[0] <= (a + b) / 2 <= k[1] and k[2] <= (c + d) / 2 <= k[3] for k in bosluk): self.yuzey((nokta(a, c), nokta(b, c), nokta(b, d), nokta(a, d)), malz, n)
        for a, b, c, d, tur in bosluk:
            for q, yon in (((nokta(a, c), nokta(a, d), nokta(a, d, derin), nokta(a, c, derin)), e), ((nokta(b, c), nokta(b, d), nokta(b, d, derin), nokta(b, c, derin)), -e),
                           ((nokta(a, d), nokta(b, d), nokta(b, d, derin), nokta(a, d, derin)), -Z), ((nokta(a, c), nokta(b, c), nokta(b, c, derin), nokta(a, c, derin)), Z)): self.yuzey(q, malz, yon)
            self.dogra(nokta, n, a, b, c, d, derin, tur)

    def cubuk(self, nokta, n, a, b, c, d, on, arka, malz):
        """Duvar düzleminde dikdörtgen çıta: on ve arka duvar yüzünden içeri uzaklık."""
        k = [nokta(s, z, on) for s, z in ((a, c), (b, c), (b, d), (a, d))]
        g = [nokta(s, z, arka) for s, z in ((a, c), (b, c), (b, d), (a, d))]
        self.yuzey(k, malz, n)
        o = sum(k) / 4
        for i in range(4):
            j = (i + 1) % 4
            self.yuzey((k[i], k[j], g[j], g[i]), malz, (k[i] + k[j]) / 2 - o)

    def dogra(self, nokta, n, a, b, c, d, y, tur):
        if tur in ("pencere", "ahsap", "perde"):
            m, k = "fb" if tur == "ahsap" else "pvc", 0.07
            for s in ((a, b, c, c + k), (a, b, d - k, d), (a, a + k, c + k, d - k), (b - k, b, c + k, d - k)): self.cubuk(nokta, n, *s, y - 0.06, y, m)
            orta = (a + b) / 2
            if b - a > 0.8: self.cubuk(nokta, n, orta - 0.045, orta + 0.045, c + k, d - k, y - 0.07, y, m)
            if tur == "ahsap": self.cubuk(nokta, n, a + k, b - k, c + (d - c) * 0.66, c + (d - c) * 0.66 + 0.05, y - 0.05, y, m)
            for s, t in ((a + k, orta - 0.045), (orta + 0.045, b - k)) if b - a > 0.8 else ((a + k, b - k),): self.yuzey((nokta(s, c + k, y - 0.02), nokta(t, c + k, y - 0.02), nokta(t, d - k, y - 0.02), nokta(s, d - k, y - 0.02)), "cu_w" if tur == "perde" else "gls", n)
            self.cubuk(nokta, n, a - 0.06, b + 0.06, c - 0.06, c, -0.05, y, "conc")
        elif tur == "vitrin":  # dükkân camı: alüminyum doğrama, arkasında mal
            for s in ((a, b, c, c + 0.3), (a, b, d - 0.08, d), (a, a + 0.06, c + 0.3, d - 0.08), (b - 0.06, b, c + 0.3, d - 0.08)): self.cubuk(nokta, n, *s, y - 0.06, y, "mdark")
            self.yuzey((nokta(a, c + 0.3, y), nokta(b, c + 0.3, y), nokta(b, d - 0.08, y), nokta(a, d - 0.08, y)), "goods", n)
            for i in range(1, max(2, round((b - a) / 1.3))): s = a + (b - a) * i / max(2, round((b - a) / 1.3)); self.cubuk(nokta, n, s - 0.03, s + 0.03, c + 0.3, d - 0.08, y - 0.06, y, "mdark")
        elif tur == "giris":  # apartman kapısı: çift kanat, camlı
            orta = (a + b) / 2
            for s in ((a, b, d - 0.08, d), (a, b, d - 0.5, d - 0.43), (a, a + 0.07, c, d - 0.08), (b - 0.07, b, c, d - 0.08), (orta - 0.05, orta + 0.05, c, d - 0.5), (a + 0.07, b - 0.07, c + 0.02, c + 0.35)): self.cubuk(nokta, n, *s, y - 0.06, y, "mdark")
            for u, v, t, w in ((a + 0.07, orta - 0.05, c + 0.35, d - 0.5), (orta + 0.05, b - 0.07, c + 0.35, d - 0.5), (a + 0.07, b - 0.07, d - 0.43, d - 0.08)): self.yuzey((nokta(u, t, y - 0.02), nokta(v, t, y - 0.02), nokta(v, w, y - 0.02), nokta(u, w, y - 0.02)), "gls", n)
            self.cubuk(nokta, n, orta - 0.14, orta - 0.1, c + 0.9, c + 1.4, y - 0.12, y - 0.06, "alul")
        elif tur == "demir":  # camsız, demir parmaklıklı küçük pencere
            self.yuzey((nokta(a, c, y), nokta(b, c, y), nokta(b, d, y), nokta(a, d, y)), "dark", n)
            for i in range(1, max(2, int((b - a) / 0.13))): s = a + (b - a) * i / max(2, int((b - a) / 0.13)); self.cubuk(nokta, n, s - 0.008, s + 0.008, c, d, 0.05, 0.07, "iron")
        elif tur == "tahta":  # çakma tahta kapı
            adet = max(3, round((b - a) / 0.16))
            for i in range(adet):
                s = a + (b - a) * i / adet
                self.cubuk(nokta, n, s + 0.006, s + (b - a) / adet - 0.006, c + 0.03, d - 0.02, y - 0.09 - 0.008 * (i % 2), y, "oldw")
            for z in (c + (d - c) * 0.2, c + (d - c) * 0.8): self.cubuk(nokta, n, a + 0.04, b - 0.04, z - 0.06, z + 0.06, y - 0.13, y - 0.09, "logw")
            self.yuzey((nokta(a, c, y), nokta(b, c, y), nokta(b, d, y), nokta(a, d, y)), "dark", n)
        elif tur == "kapi":  # ev kapısı: kasa, kanat, iki göbek, kol
            for s in ((a, a + 0.07, c, d), (b - 0.07, b, c, d), (a + 0.07, b - 0.07, d - 0.07, d)): self.cubuk(nokta, n, *s, y - 0.1, y, "fb")
            self.cubuk(nokta, n, a + 0.07, b - 0.07, c + 0.02, d - 0.07, y - 0.05, y, "chw")
            for z0, z1 in ((0.12, 0.45), (0.52, 0.92)): self.cubuk(nokta, n, a + 0.2, b - 0.2, c + (d - c) * z0, c + (d - c) * z1, y - 0.075, y - 0.05, "chw")
            self.cubuk(nokta, n, b - 0.17, b - 0.13, c + 1.0, c + 1.14, y - 0.11, y - 0.05, "alul")
        elif tur == "sac":  # boyalı sac kapı, çift kanat
            orta = (a + b) / 2
            for s, t in (((a, orta - 0.01), (orta + 0.01, b)) if b - a > 1.4 else ((a, b),)):
                self.cubuk(nokta, n, s, t, c + 0.03, d, y - 0.06, y, "cgreen")
                for u in ((s, t, c + 0.03, c + 0.11), (s, t, d - 0.08, d), (s, s + 0.06, c + 0.11, d - 0.08), (t - 0.06, t, c + 0.11, d - 0.08), (s + 0.06, t - 0.06, (c + d) / 2 - 0.04, (c + d) / 2 + 0.04)): self.cubuk(nokta, n, *u, y - 0.1, y - 0.06, "mdark")
        elif tur == "kepenk":  # sarma kepenk: yatay dilimler
            adet = round((d - c) / 0.11)
            for i in range(adet): z = c + (d - c) * i / adet; self.cubuk(nokta, n, a, b, z + 0.006, z + (d - c) / adet - 0.006, y - 0.05, y, "alul")
            self.yuzey((nokta(a, c, y), nokta(b, c, y), nokta(b, d, y), nokta(a, d, y)), "dark", n)
            self.cubuk(nokta, n, a - 0.05, b + 0.05, d - 0.02, d + 0.32, -0.18, y, "mdark")

    def dortduvar(self, L, D, z1, malz, on=(), sag=(), arka=(), sol=(), z0=0.0):
        x, y = L / 2, D / 2
        self.olcu = L, D, z1
        self.duvar((-x, -y), (x, -y), z1, malz, on, z0)
        self.duvar((x, -y), (x, y), z1, malz, sag, z0)
        self.duvar((x, y), (-x, y), z1, malz, arka, z0)
        self.duvar((-x, y), (-x, -y), z1, malz, sol, z0)

    def besik(self, L, D, z, egim, malz, alinlik, sacak=0.35, kalin=0.07, alt="oldw"):
        """Beşik çatı: mahya x boyunca. Döner: mahya yüksekliği."""
        x, y, h = L / 2, D / 2, D / 2 * egim
        for s in (-1, 1): self.yuzey(((s * x, -y, z), (s * x, y, z), (s * x, 0, z + h)), alinlik, (s, 0, 0))
        X, Y, dus = x + sacak, y + sacak, sacak * egim
        for s in (-1, 1):
            n = np.array((0, s * egim, 1.0))
            ust = ((-X, s * Y, z - dus + kalin), (X, s * Y, z - dus + kalin), (X, 0, z + h + kalin), (-X, 0, z + h + kalin))
            self.yuzey(ust, malz, n)
            self.yuzey([(a, b, c - kalin) for a, b, c in ust], alt, -n)
            self.kutu((-X, min(s * Y, s * (Y + 0.02)), z - dus - 0.05), (X, max(s * Y, s * (Y + 0.02)), z - dus + kalin), "fb")
            for u in (-1, 1): self.yuzey((ust[0 if u < 0 else 1], ust[3 if u < 0 else 2], tuple(np.array(ust[3 if u < 0 else 2]) - (0, 0, kalin + 0.08)), tuple(np.array(ust[0 if u < 0 else 1]) - (0, 0, kalin + 0.08))), "fb", (u, 0, 0))
        self.silindir((-X, 0, z + h + kalin - 0.03), (X, 0, z + h + kalin - 0.03), 0.09, malz, 8)
        return z + h + kalin

    def sundurma(self, L, D, z_on, z_arka, malz, sacak=0.3, kalin=0.05):
        """Tek yana eğimli sac çatı; önü yüksek. Altında ahşap kirişler, üstünde sacı tutan taşlar."""
        X, Y = L / 2 + sacak, D / 2 + sacak
        e = (z_arka - z_on) / D
        zy = lambda y: z_on + (y + D / 2) * e
        ust = ((-X, -Y, zy(-Y) + kalin), (X, -Y, zy(-Y) + kalin), (X, Y, zy(Y) + kalin), (-X, Y, zy(Y) + kalin))
        self.yuzey(ust, malz, (0, -e, 1))
        self.yuzey([(a, b, c - 0.02) for a, b, c in ust], malz, (0, e, -1))
        for i in range(max(3, round(L / 0.9)) + 1):
            x = -L / 2 + 0.05 + (L - 0.1) * i / max(3, round(L / 0.9))
            for q, yon in (((-0.04, "x"), (-1, 0, 0)), ((0.04, "X"), (1, 0, 0))): self.yuzey(((x + q[0], -Y + 0.08, zy(-Y + 0.08) + kalin - 0.02), (x + q[0], Y - 0.08, zy(Y - 0.08) + kalin - 0.02), (x + q[0], Y - 0.08, zy(Y - 0.08) - 0.08), (x + q[0], -Y + 0.08, zy(-Y + 0.08) - 0.08)), "oldw", yon)
            self.yuzey(((x - 0.04, -Y + 0.08, zy(-Y + 0.08) + kalin - 0.02), (x + 0.04, -Y + 0.08, zy(-Y + 0.08) + kalin - 0.02), (x + 0.04, -Y + 0.08, zy(-Y + 0.08) - 0.08), (x - 0.04, -Y + 0.08, zy(-Y + 0.08) - 0.08)), "oldw", (0, -1, 0))
        return zy

    def yanlar(self, L, D, z_on, z_arka, malz):
        """Sundurma çatının altındaki üçgen yan duvarlar; arka duvar z_arka'da biter."""
        for s in (-1, 1): self.yuzey(((s * L / 2, -D / 2, z_arka), (s * L / 2, D / 2, z_arka), (s * L / 2, -D / 2, z_on)), malz, (s, 0, 0))
        self.duvar((-L / 2, -D / 2), (L / 2, -D / 2), z_on, malz, (), z_arka)

    def baca(self, x, y, z0, z1, malz="bred"):
        self.kutu((x - 0.22, y - 0.22, z0), (x + 0.22, y + 0.22, z1), malz, "zZ")
        self.kutu((x - 0.28, y - 0.28, z1), (x + 0.28, y + 0.28, z1 + 0.07), "conc")
        for s in (-1, 1): self.kutu((x + s * 0.2 - 0.04, y - 0.2, z1 + 0.07), (x + s * 0.2 + 0.04, y + 0.2, z1 + 0.27), malz)
        self.kutu((x - 0.3, y - 0.26, z1 + 0.27), (x + 0.3, y + 0.26, z1 + 0.32), "conc")

    def canak(self, x, y, z, yon=(0.5, -0.8, 0.4), r=0.4):
        o, e = np.array((x, y, z), float), np.array(yon, float) / np.linalg.norm(yon)
        s = np.cross(e, Z)
        s /= np.linalg.norm(s)
        t = np.cross(s, e)
        halka = lambda k, d: [o + e * d + (s * math.cos(a) + t * math.sin(a)) * r * k for a in np.linspace(0, 2 * math.pi, 14, endpoint=False)]
        h = [halka(k, 0.16 * k * k) for k in (0.02, 0.4, 0.75, 1.0)]
        for a, b in zip(h, h[1:]):
            for i in range(14):
                j = (i + 1) % 14
                for yy in (e, -e): self.yuzey((a[i] - (0 if yy is e else 1) * e * 0.012, a[j] - (0 if yy is e else 1) * e * 0.012, b[j] - (0 if yy is e else 1) * e * 0.012, b[i] - (0 if yy is e else 1) * e * 0.012), "dishw", yy)
        self.silindir(o - e * 0.02, o - e * 0.3 - Z * 0.15, 0.02, "iron", 6)
        self.silindir(o - t * r * 0.9 + e * 0.12, o + e * 0.42, 0.012, "iron", 5)
        self.kutu(tuple(o + e * 0.42 - 0.04), tuple(o + e * 0.42 + 0.04), "pvc")

    def odun(self, x0, x1, y, h, r):
        """Duvar dibine istiflenmiş odun."""
        n, kat = max(1, int((x1 - x0) / 0.17)), max(1, int(h / 0.15))
        for k in range(kat):
            for i in range(n - k % 2):
                c, z = x0 + (i + 0.5 + 0.5 * (k % 2)) * 0.17, 0.08 + k * 0.145
                b = 0.055 + 0.03 * r.random()
                self.silindir((c, y - 0.42 - 0.08 * r.random(), z), (c, y - 0.02, z), b, "logw", 7)

    def kur(self, ad):
        d = bpy.data.meshes.new("SM_" + ad)
        d.from_pydata(self.kose, [], self.yuz)
        d.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array([self.uv[k] for l in d.loops for k in (l.vertex_index,)], np.float32).ravel())
        adlar = sorted(set(self.malz))
        for a in adlar: d.materials.append(bpy.data.materials.new(a))
        d.polygons.foreach_set("material_index", [adlar.index(a) for a in self.malz])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("SM_" + ad, d))


def komurluk_01(c, r):  # örülüp bırakılmış delikli tuğla, paslı sac çatı
    L, D, on, arka = 6.2, 4.6, 2.75, 2.3
    c.dortduvar(L, D, arka, "hbrick", on=((0.7, 1.65, 0.0, 2.0, "tahta"), (3.2, 4.0, 1.25, 1.8, "demir")), sag=((1.8, 2.5, 1.3, 1.8, "demir"),))
    c.yanlar(L, D, on, arka, "hbrick")
    for x in (-L / 2, L / 2 - 0.25):
        for y in (-D / 2 - 0.012, D / 2 - 0.25 + 0.012): c.kutu((x - 0.012, y, 0), (x + 0.262, y + 0.25, arka), "concd", "zZ")
    c.kutu((-L / 2 - 0.015, -D / 2 - 0.015, 2.02), (L / 2 + 0.015, D / 2 + 0.015, 2.22), "concd")
    zy = c.sundurma(L, D, on, arka, "crust")
    for x, y in ((-2.4, -1.6), (-0.6, 1.2), (1.3, -0.9), (2.5, 1.5)): c.kutu((x, y, zy(y) - 0.02), (x + 0.24, y + 0.19, zy(y) + 0.2), "rub", "z")
    c.odun(-0.9, 0.0, -D / 2, 0.9, r)
    c.odun(1.4, 3.0, -D / 2, 1.2, r)


def komurluk_02(c, r):  # uzun, alçak; sıvalı, bölmeli
    L, D, on, arka = 8.4, 3.9, 2.6, 2.2
    c.dortduvar(L, D, arka, "concl", on=((0.6, 1.5, 0.0, 1.95, "tahta"), (3.0, 3.9, 0.0, 1.95, "sac"), (6.1, 7.6, 0.0, 2.0, "sac")), sol=((1.4, 2.1, 1.3, 1.75, "demir"),))
    c.yanlar(L, D, on, arka, "concl")
    zy = c.sundurma(L, D, on, arka, "cgalv")
    for x, y in ((-3.1, 0.8), (0.2, -1.1), (3.0, 1.1)): c.kutu((x, y, zy(y) - 0.02), (x + 0.22, y + 0.2, zy(y) + 0.19), "conc", "z")
    c.silindir((-1.9, 0.6, zy(0.6)), (-1.9, 0.6, zy(0.6) + 0.9), 0.07, "mzinc", 10)
    c.kutu((1.95 - 0.2, -D / 2 - 0.12, 2.1), (1.95 + 0.2, -D / 2, 2.2), "lamp")
    c.odun(-0.2, 1.6, -D / 2, 0.75, r)


def garaj(c, r):  # beton tabliyeli; kepengi kısa kenarda
    L, D = 4.4, 6.2
    c.dortduvar(L, D, 2.65, "kerpw", on=((0.65, 3.75, 0.0, 2.2, "kepenk"),), sag=((3.6, 4.5, 1.5, 2.1, "demir"),), arka=((1.5, 2.6, 1.4, 2.1, "ahsap"),))
    c.kutu((-L / 2 - 0.25, -D / 2 - 0.45, 2.65), (L / 2 + 0.25, D / 2 + 0.25, 2.83), "conc")
    c.kutu((-L / 2 - 0.12, -D / 2 - 0.3, 2.83), (L / 2 + 0.12, D / 2 + 0.12, 2.86), "membr", "z")
    for x in (-L / 2 - 0.25, L / 2 + 0.15): c.kutu((x, -D / 2 - 0.45, 2.83), (x + 0.1, D / 2 + 0.25, 2.96), "conc", "z")
    c.kutu((-L / 2 - 0.02, -D / 2 - 0.02, 0), (L / 2 + 0.02, D / 2 + 0.02, 0.35), "conc", "yzZ")
    c.silindir((L / 2 + 0.06, D / 2 - 0.3, 0.1), (L / 2 + 0.06, D / 2 - 0.3, 2.65), 0.045, "pvc", 8)
    c.kutu((-0.2, -D / 2 - 0.2, 2.56), (0.2, -D / 2 - 0.08, 2.64), "lamp")


def tekgoz_01(c, r):  # kiremit çatılı, badanalı küçük ev
    L, D, H = 9.0, 6.2, 2.9
    c.dortduvar(L, D, H, "kerpw", on=((1.0, 2.3, 0.95, 2.2, "pencere"), (3.6, 4.55, 0.12, 2.2, "kapi"), (6.0, 7.5, 0.95, 2.2, "pencere")), sag=((2.4, 3.6, 0.95, 2.15, "pencere"),),
                arka=((1.8, 2.5, 1.5, 2.1, "pencere"), (5.6, 6.8, 0.95, 2.15, "pencere")), sol=((2.6, 3.6, 0.95, 2.15, "pencere"),))
    for q in (((-L / 2 - 0.03, -D / 2 - 0.03, 0), (-L / 2 + 3.6, -D / 2, 0.45)), ((-L / 2 + 4.55, -D / 2 - 0.03, 0), (L / 2 + 0.03, -D / 2, 0.45)), ((-L / 2 - 0.03, D / 2, 0), (L / 2 + 0.03, D / 2 + 0.03, 0.45)),
              ((-L / 2 - 0.03, -D / 2, 0), (-L / 2, D / 2, 0.45)), ((L / 2, -D / 2, 0), (L / 2 + 0.03, D / 2, 0.45))): c.kutu(*q, "conc", "z")
    ust = c.besik(L, D, H, 0.42, "otile", "kerpw", 0.45)
    c.baca(2.1, 1.1, H, ust + 0.55)
    c.kutu((-1.25, -D / 2 - 0.75, 0), (0.4, -D / 2 - 0.03, 0.12), "conc", "z")
    c.kutu((-1.35, -D / 2 - 0.95, 2.38), (0.5, -D / 2, 2.45), "cred")
    for x in (-1.2, 0.35): c.silindir((x, -D / 2 - 0.88, 2.38), (x, -D / 2 - 0.02, 1.85), 0.02, "iron", 6)
    c.kutu((-0.5, -D / 2 - 0.1, 2.24), (-0.34, -D / 2, 2.34), "lamp")
    c.canak(L / 2 - 0.6, -D / 2 - 0.35, 2.55)
    for s in (-1, 1): c.silindir((-L / 2 - 0.45, s * (D / 2 + 0.52), H - 0.2), (L / 2 + 0.45, s * (D / 2 + 0.52), H - 0.2), 0.06, "mzinc", 8)
    c.silindir((L / 2 - 0.1, -D / 2 - 0.09, 0.1), (L / 2 - 0.1, -D / 2 - 0.09, H - 0.2), 0.045, "mzinc", 8)


def tekgoz_02(c, r):  # kerpiç, düz toprak damlı bozkır evi
    L, D, H = 11.0, 5.6, 2.85
    c.dortduvar(L, D, H, "kerp", on=((0.9, 1.75, 1.0, 2.0, "ahsap"), (2.9, 3.85, 0.0, 2.05, "tahta"), (5.0, 5.85, 1.0, 2.0, "ahsap"), (8.2, 9.05, 1.0, 2.0, "ahsap")), sag=((2.2, 2.9, 1.2, 1.9, "ahsap"),),
                arka=((2.0, 2.6, 1.5, 2.0, "demir"), (7.8, 8.4, 1.5, 2.0, "demir")))
    x, y = L / 2, D / 2
    for q in (((-x - 0.07, -y - 0.07, 0), (-x + 2.9, -y, 0.5)), ((-x + 3.85, -y - 0.07, 0), (x + 0.07, -y, 0.5)), ((-x - 0.07, y, 0), (x + 0.07, y + 0.07, 0.5)), ((-x - 0.07, -y, 0), (-x, y, 0.5)), ((x, -y, 0), (x + 0.07, y, 0.5))): c.kutu(*q, "rub", "z")
    for i in range(14):  # damı taşıyan hezenler duvardan taşar
        k = -x + 0.4 + (L - 0.8) * i / 13
        for s in (-1, 1): c.silindir((k, s * (y - 0.1), H + 0.04), (k + 0.03 * r.random(), s * (y + 0.3 + 0.1 * r.random()), H + 0.02), 0.06 + 0.015 * r.random(), "logw", 8)
    c.kutu((-x - 0.2, -y - 0.22, H + 0.1), (x + 0.2, y + 0.22, H + 0.38), "kerpg")
    c.silindir((-x + 1.6, 0.6, H + 0.38), (-x + 1.6, 0.6, H + 1.25), 0.07, "mzinc", 10)
    c.kutu((-x + 2.75, -y - 0.55, 0), (-x + 4.0, -y - 0.07, 0.12), "rub", "z")
    c.odun(0.6, 2.4, -y - 0.07, 0.6, r)


def ahir(c, r):  # taş temelli, tuğla, sac çatılı
    L, D, H = 13.0, 5.6, 2.9
    acik = lambda *b: tuple((a, a + 0.8, 1.9, 2.4, "demir") for a in b)
    c.dortduvar(L, D, H, "hbrick", on=(*acik(0.9, 3.4), (5.6, 7.6, 0.0, 2.35, "tahta"), *acik(8.7), (10.8, 11.8, 0.0, 2.0, "tahta")), sag=acik(2.4), arka=acik(1.5, 4.5, 7.5, 10.5), sol=acik(2.4))
    x, y = L / 2, D / 2
    for q in (((-x - 0.08, -y - 0.08, 0), (-x + 5.6, -y, 1.15)), ((-x + 7.6, -y - 0.08, 0), (-x + 10.8, -y, 1.15)), ((-x + 11.8, -y - 0.08, 0), (x + 0.08, -y, 1.15)), ((-x - 0.08, y, 0), (x + 0.08, y + 0.08, 1.15)),
              ((-x - 0.08, -y, 0), (-x, y, 1.15)), ((x, -y, 0), (x + 0.08, y, 1.15))): c.kutu(*q, "rub", "z")
    c.besik(L, D, H, 0.36, "cgalv", "oldw", 0.4, 0.04)
    c.kutu((-0.95, -y - 0.14, 2.45), (-0.75, -y, 2.55), "lamp")
    c.odun(2.4, 4.0, -y - 0.08, 0.9, r)


def ambar(L, D, H, sac, cati, egim, tas, kapilar):
    def ciz(c, r):
        x, y, a = L / 2, D / 2, 1.2 if tas == "conc" else H
        kap = [(k * L - 2.1, k * L + 2.1, 0.0, min(H - 0.5, 4.0), "sac") for k in kapilar]
        aks = L / round(L / 4.4)
        dolu = lambda s, e: any(k[0] - 0.4 < e and k[1] + 0.4 > s for k in kap)
        pen = lambda yer: tuple((s, s + aks - 1.4, H - 1.25, H - 0.5, "ahsap") for s in yer)
        orta = [i * aks + 0.7 for i in range(round(L / 4.4))]
        yan = tuple((s, s + 1.6, H - 1.25, H - 0.5, "ahsap") for s in (D * 0.25 - 0.8, D * 0.75 - 0.8))
        c.dortduvar(L, D, H, sac if tas == "conc" else tas, on=(*kap, *pen(s for s in orta if not dolu(s, s + aks - 1.4))), arka=pen(orta), sag=yan, sol=yan)
        if tas == "conc":  # sac duvarın dibinde beton etek
            u = [-x - 0.06, *(k - x for b in sorted(kap) for k in b[:2]), x + 0.06]
            for s, e in zip(u[::2], u[1::2]): c.kutu((s, -y - 0.06, 0), (e, -y, a), "conc", "z")
            c.kutu((-x - 0.06, y, 0), (x + 0.06, y + 0.06, a), "conc", "z")
            for s in (-1, 1): c.kutu((min(s * x, s * (x + 0.06)), -y, 0), (max(s * x, s * (x + 0.06)), y, a), "conc", "z")
        for i in range(round(L / 4.4) + 1):  # taşıyıcı kolonlar
            k = min(max(-x + i * aks - 0.2, -x - 0.05), x - 0.35)
            for s in (-1, 1):
                if s > 0 or not dolu(k + x, k + x + 0.4): c.kutu((k, min(s * y, s * (y + 0.12)), 0), (k + 0.4, max(s * y, s * (y + 0.12)), H), "conc" if tas != "conc" else "mdark", "z")
        ust = c.besik(L, D, H, egim, cati, sac if tas == "conc" else tas, 0.45, 0.06, "mdark")
        for i in range(max(2, round(L / 9))):  # mahyada havalandırma, çatıda ışıklık
            k = -x + L * (i + 0.5) / max(2, round(L / 9))
            c.silindir((k, 0, ust - 0.05), (k, 0, ust + 0.45), 0.24, "mzinc", 12, False)
            c.silindir((k, 0, ust + 0.45), (k, 0, ust + 0.7), 0.36, "mzinc", 12)
            for s in (-1, 1):
                n, z = np.array((0, s * egim, 1.0)), lambda q: H + (y - q) * egim + 0.085
                c.yuzey(((k + 1.6, s * y * 0.25, z(y * 0.25)), (k + 2.6, s * y * 0.25, z(y * 0.25)), (k + 2.6, s * y * 0.8, z(y * 0.8)), (k + 1.6, s * y * 0.8, z(y * 0.8))), "railg", n)
        for s in (-1, 1): c.silindir((-x - 0.45, s * (y + 0.52), H - 0.25), (x + 0.45, s * (y + 0.52), H - 0.25), 0.08, "mzinc", 8)
        for k in (-x + 0.15, x - 0.15): c.silindir((k, -y - 0.2, 0.1), (k, -y - 0.2, H - 0.25), 0.06, "mzinc", 8)
        for k in kap: c.kutu(((k[0] + k[1]) / 2 - x - 0.25, -y - 0.3, k[3] + 0.12), ((k[0] + k[1]) / 2 - x + 0.25, -y - 0.05, k[3] + 0.24), "lamp")
    return ciz


def kirma(c, L, D, z, egim, malz, sacak=0.5, kalin=0.08):
    """Dört yana eğimli kiremit çatı."""
    X, Y = L / 2 + sacak, D / 2 + sacak
    z0, h = z - sacak * egim * 0.4 + kalin, Y * egim
    m = max(X - Y, 0.3)
    for s in (-1, 1):
        c.yuzey(((-X, s * Y, z0), (X, s * Y, z0), (m, 0, z0 + h), (-m, 0, z0 + h)), malz, (0, s * egim, 1))
        c.yuzey(((s * X, -Y, z0), (s * X, Y, z0), (s * m, 0, z0 + h)), malz, (s * egim, 0, 1))
        for t in (-1, 1): c.silindir((s * X, t * Y, z0), (s * m, 0, z0 + h), 0.09, malz, 7)
        c.silindir((-X, s * (Y + 0.06), z0 - 0.05), (X, s * (Y + 0.06), z0 - 0.05), 0.07, "mzinc", 8)
    c.kutu((-X, -Y, z0 - 0.16), (X, Y, z0 - 0.01), "pvc")
    c.silindir((-m, 0, z0 + h), (m, 0, z0 + h), 0.1, malz, 8)
    return z0 + h


def gunes(c, x, y, z):
    """Çatıdaki güneşle su ısıtıcı: iki toplayıcı, yatık depo."""
    for s in (-0.55, 0.55):
        q = [(x + s + a, y + b, z + h) for a, b, h in ((-0.48, -0.8, 0.25), (0.48, -0.8, 0.25), (0.48, 0.75, 1.15), (-0.48, 0.75, 1.15))]
        c.yuzey(q, "solar", (0, -0.6, 1))
        c.yuzey([(a, b, h - 0.07) for a, b, h in q], "alul", (0, 0.6, -1))
        for i in range(4): c.yuzey((q[i], q[(i + 1) % 4], tuple(np.array(q[(i + 1) % 4]) - (0, 0, 0.07)), tuple(np.array(q[i]) - (0, 0, 0.07))), "alul", (np.array(q[i]) + q[(i + 1) % 4]) / 2 - np.mean(q, 0))
        for b, h in ((-0.75, 0.25), (0.7, 1.1)): c.silindir((x + s, y + b, z), (x + s, y + b, z + h), 0.025, "iron", 5, False)
    c.silindir((x - 0.85, y + 0.95, z + 1.4), (x + 0.85, y + 0.95, z + 1.4), 0.3, "tankw", 14)
    for s in (-0.6, 0.6): c.kutu((x + s - 0.03, y + 0.75, z), (x + s + 0.03, y + 1.15, z + 1.15), "iron", "zZ")


def apartman(L, D, kat, bolum, cati, dukkan=False, korkuluk="iron", sutun="s_d9c7a3", siva="pl_white"):
    """bolum: cephenin düşey dilimleri (oran, tür). p pencere, b balkon, g giriş ve merdiven. Yan duvarlar bitişik düzene göre sağır."""
    KAT, ALT = 2.9, 3.2 if dukkan else 3.0

    def ciz(c, r):
        x, y, H = L / 2, D / 2, ALT + KAT * (kat - 1) + 0.25
        c.olcu = L, D, H
        cam = lambda: "perde" if r.random() < 0.55 else "pencere"
        toplam, k = sum(b[0] for b in bolum), -x
        for on in (True, False):
            k = -x
            for pay, tur in bolum if on else bolum[::-1]:
                g, bosluk, o = L * pay / toplam, [], L * pay / toplam / 2
                for i in range(kat):
                    z = 0 if i == 0 else ALT + KAT * (i - 1)
                    if i == 0 and on and tur == "g": bosluk.append((o - 0.75, o + 0.75, 0.0, 2.35, "giris")); continue
                    if i == 0 and on and dukkan: bosluk.append((0.25, g - 0.25, 0.0, 2.6, "kepenk" if r.random() < 0.3 else "vitrin")); continue
                    if tur == "g": bosluk.append((o - 0.4, o + 0.4, z + 1.3, z + 2.2, "pencere")); continue
                    if tur == "b" and i and on:
                        bosluk += [(o - 1.15, o - 0.3, z + 0.05, z + 2.2, cam()), (o - 0.1, o + 1.15, z + 0.9, z + 2.2, cam())]
                        a0, a1, yy = k + o - 1.5, k + o + 1.5, -y - 1.15
                        c.kutu((a0, yy, z - 0.14), (a1, -y, z + 0.02), "conc", "Y")
                        if korkuluk == "iron":
                            for q in (((a0, yy, z + 0.95), (a1, yy + 0.05, z + 1.0)), ((a0, yy, z + 0.95), (a0 + 0.05, -y, z + 1.0)), ((a1 - 0.05, yy, z + 0.95), (a1, -y, z + 1.0))): c.kutu(*q, "iron")
                            for s in np.arange(a0 + 0.02, a1, 0.125): c.kutu((s, yy + 0.015, z + 0.02), (s + 0.016, yy + 0.031, z + 0.95), "iron", "zZ")
                            for s in np.arange(yy + 0.12, -y, 0.125):
                                for w in (a0 + 0.015, a1 - 0.031): c.kutu((w, s, z + 0.02), (w + 0.016, s + 0.016, z + 0.95), "iron", "zZ")
                        else:
                            for q in (((a0, yy, z), (a1, yy + 0.12, z + 0.9)), ((a0, yy + 0.12, z), (a0 + 0.12, -y, z + 0.9)), ((a1 - 0.12, yy + 0.12, z), (a1, -y, z + 0.9))): c.kutu(*q, siva)
                            c.kutu((a0 - 0.03, yy - 0.03, z + 0.9), (a1 + 0.03, yy + 0.15, z + 0.96), "conc")
                        if r.random() < 0.45:  # klima dış ünitesi
                            c.kutu((a1 - 0.95, -y - 0.34, z + 0.05), (a1 - 0.2, -y - 0.04, z + 0.6), "pvc")
                            c.kutu((a1 - 0.85, -y - 0.35, z + 0.12), (a1 - 0.45, -y - 0.34, z + 0.53), "dark")
                        continue
                    w = min(1.5, g - 0.7) / 2
                    bosluk.append((o - w, o + w, z + 0.95, z + 2.25, cam()))
                malz = sutun if tur == "b" else siva
                p = ((k, -y), (k + g, -y)) if on else ((-k, y), (-k - g, y))
                c.duvar(*p, H, malz, bosluk)
                k += g
        for s in (-1, 1):
            b = tuple((D * 0.5 - 0.3, D * 0.5 + 0.3, ALT + KAT * i + 1.3, ALT + KAT * i + 1.9, "pencere") for i in range(kat - 1)) if s > 0 else ()
            c.duvar((s * x, -s * y), (s * x, s * y), H, siva, b)
        for i in range(kat - 1): c.kutu((-x - 0.025, -y - 0.025, ALT + KAT * i - 0.22), (x + 0.025, -y, ALT + KAT * i - 0.02), "conc", "Y")
        c.kutu((-x - 0.03, -y - 0.03, 0), (-x + 0.02, y + 0.03, 0.5), "conc", "z")
        c.kutu((x - 0.02, -y - 0.03, 0), (x + 0.03, y + 0.03, 0.5), "conc", "z")
        gx = -x + L * (sum(b[0] for b in bolum[:[b[1] for b in bolum].index("g")]) + bolum[[b[1] for b in bolum].index("g")][0] / 2) / toplam
        c.kutu((gx - 1.0, -y - 0.9, 2.5), (gx + 1.0, -y, 2.62), "conc", "Y")
        c.kutu((gx - 0.15, -y - 0.5, 2.44), (gx + 0.15, -y - 0.3, 2.5), "lamp")
        c.kutu((gx - 1.0, -y - 0.7, 0), (gx + 1.0, -y - 0.03, 0.14), "conc", "z")
        if dukkan:
            k = -x
            for pay, tur in bolum:
                g = L * pay / toplam
                if tur != "g":
                    renk = ("cred", "cgreen", "mdark", "s_e2b661")[int(r.integers(4))]
                    c.kutu((k + 0.15, -y - 0.12, 2.65), (k + g - 0.15, -y, 3.1), renk, "Y")
                    c.yuzey(((k + 0.2, -y - 0.02, 2.62), (k + g - 0.2, -y - 0.02, 2.62), (k + g - 0.2, -y - 1.1, 2.25), (k + 0.2, -y - 1.1, 2.25)), renk, (0, -0.3, 1))
                    c.yuzey(((k + 0.2, -y - 0.02, 2.61), (k + g - 0.2, -y - 0.02, 2.61), (k + g - 0.2, -y - 1.1, 2.24), (k + 0.2, -y - 1.1, 2.24)), renk, (0, 0.3, -1))
                k += g
        for s in (-1, 1): c.silindir((s * (x - 0.12), -y - 0.08, 0.2), (s * (x - 0.12), -y - 0.08, H), 0.05, "pvc", 8)
        if cati == "kiremit":
            ust = kirma(c, L, D, H, 0.4, "rtile")
            c.baca(L * 0.18, 0.5, H, ust + 0.4)
            c.baca(-L * 0.2, -0.4, H, ust + 0.3)
        else:
            c.kutu((-x - 0.15, -y - 0.35, H - 0.02), (x + 0.15, y + 0.15, H + 0.14), "conc")
            c.yuzey(((-x, -y, H + 0.15), (x, -y, H + 0.15), (x, y, H + 0.15), (-x, y, H + 0.15)), "membr", Z)
            for q in (((-x, -y, H + 0.14), (x, -y + 0.14, H + 0.8)), ((-x, y - 0.14, H + 0.14), (x, y, H + 0.8)), ((-x, -y + 0.14, H + 0.14), (-x + 0.14, y - 0.14, H + 0.8)), ((x - 0.14, -y + 0.14, H + 0.14), (x, y - 0.14, H + 0.8))): c.kutu(*q, siva, "z")
            c.kutu((gx - 1.3, y - 3.0, H + 0.14), (gx + 1.3, y - 0.2, H + 2.4), siva, "z")
            c.kutu((gx - 1.45, y - 3.15, H + 2.4), (gx + 1.45, y - 0.05, H + 2.52), "conc")
            yer = [q for q in np.arange(-x + 1.5, x - 1.2, 2.7) if abs(q - gx) > 2.6]
            for q in yer[:4]: gunes(c, q, r.uniform(-0.3, 0.4), H + 0.15)
        c.canak(x - 0.8, -y + 0.3, H + 1.3) if cati != "kiremit" else c.canak(x - 0.7, -y - 0.35, H - 0.9)
    return ciz


MODELLER = {"Komurluk_01": komurluk_01, "Komurluk_02": komurluk_02, "Garaj_01": garaj, "TekGoz_01": tekgoz_01, "TekGoz_02": tekgoz_02, "Ahir_01": ahir,
            "Ambar_01": ambar(26, 14, 4.8, "cgreen", "cgalv", 0.24, "conc", (0.2, 0.7)), "Ambar_02": ambar(44, 13, 4.2, "", "crust", 0.3, "hbrick", (0.15, 0.5, 0.85)),
            "ApartmanDar_01": apartman(10, 7.6, 3, ((3.2, "p"), (2.4, "g"), (4.4, "b")), "kiremit", sutun="s_ead9b8", siva="kerpw"),
            "ApartmanDar_02": apartman(13.6, 7.4, 3, ((4.4, "b"), (2.8, "p"), (2.2, "g"), (4.2, "p")), "teras", True, sutun="s_d98a4e"),
            "ApartmanDar_03": apartman(12, 7.8, 5, ((4.6, "b"), (2.4, "g"), (4.6, "b")), "teras", False, "beton", "s_8fb0c4", "kerpw"),
            "ApartmanDar_04": apartman(15, 8, 4, ((4.4, "b"), (2.6, "p"), (2.2, "g"), (4.4, "b")), "kiremit", True, "beton", "s_b9603f", "cream"),
            "ApartmanDar_05": apartman(19, 11, 3, ((4.4, "b"), (3.4, "p"), (2.6, "g"), (3.4, "p"), (4.4, "b")), "teras", False, "iron", "s_9db08a"),
            "Ambar_03": ambar(36, 20, 5.8, "cgalv", "cred", 0.2, "conc", (0.25, 0.75))}


def kur(ad):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c = Cizim()
    MODELLER[ad](c, np.random.default_rng(sum(map(ord, ad))))
    c.kur(ad)
    return c.olcu  # duvarların dıştan dışa ölçüsü: en, derinlik, yükseklik
