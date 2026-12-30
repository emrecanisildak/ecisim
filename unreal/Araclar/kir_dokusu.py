# Kır zemininin dokuları (ecisim.ps1 zemin): Kaynak/zemin taramalarından (Poly Haven, CC0) iki dizi ve bir desen dokusu üretir.
#   blender -b --factory-startup --python kir_dokusu.py -- <Kaynak/zemin> <Saved/Uretilen/Zemin>
# kir_renk_<kat>.png   renk = taramanın kendi ortalamasına oranı / 4 (sRGB), alfa = yükseklik. Ortalaması 1 olduğundan yerin tonu uydudan kalır.
# kir_yuzey_<kat>.png  R, G = eğim (DirectX), B = pürüz, A = kapanma
# kir_desen.png        R öbek (eşit dağılımlı), G patika, B çalı beneği, A yumuşak dalga. Dört kenarı da birleşir.
# Kat sırası ve döşenen boylar zemin_malzemesi.py'deki KIR ile aynıdır.
import os
import sys

import bpy
import numpy as np

kaynak, cikti = (os.path.abspath(y) for y in sys.argv[sys.argv.index("--") + 1:][:2])
# (tarama, iri lekenin payı): lekesi bırakılan tarama yakında kendini belli eder, havadan çekilende ise aranan odur
KATLAR = [("withered_grass", 0.45), ("grass_path_2", 0.6), ("dry_ground_rocks", 0.5), ("farm_soil", 0.55), ("sparse_grass", 0.5), ("forrest_ground_01", 0.45),
          ("aerial_ground_rock", 0.85), ("coast_land_rocks_01", 0.8)]
N = 2048


def oku(ad):
    r = bpy.data.images.load(os.path.join(kaynak, ad), check_existing=False)
    r.colorspace_settings.name = "Non-Color"
    if tuple(r.size) != (N, N): r.scale(N, N)
    p = np.empty(N * N * 4, np.float32)
    r.pixels.foreach_get(p)
    bpy.data.images.remove(r)
    return p.reshape(N, N, 4)[..., :3]


def yaz(ad, p):
    r = bpy.data.images.new("c", p.shape[1], p.shape[0], alpha=True)
    r.colorspace_settings.name = "Non-Color"
    r.alpha_mode = "CHANNEL_PACKED"  # alfa saydamlık değil, veri: renk onunla çarpılmasın
    r.pixels.foreach_set(np.clip(p, 0, 1).astype(np.float32).ravel())
    r.filepath_raw, r.file_format = os.path.join(cikti, ad), "PNG"
    r.save()
    bpy.data.images.remove(r)
    print("URETILDI", ad, flush=True)


dogrusal = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def bulanik(a, sigma):
    """Kenarları birleşen Gauss süzgeci."""
    f = np.fft.fftfreq(a.shape[0]).astype(np.float32)
    k = np.exp(-2 * (np.pi * sigma) ** 2 * (f[:, None] ** 2 + np.fft.rfftfreq(a.shape[1]).astype(np.float32)[None] ** 2))
    return np.fft.irfft2(np.fft.rfft2(a) * k, a.shape).astype(np.float32)


def kat(i, ad, leke):
    c = dogrusal(oku(f"{ad}_Color.jpg"))
    parlak = c @ np.array([0.3, 0.59, 0.11], np.float32)
    iri = bulanik(parlak, N / 9)
    c = c * ((iri / iri.mean()) ** (leke - 1))[..., None]
    c = c / c.reshape(-1, 3).mean(0)
    h = oku(f"{ad}_Height.jpg")[..., 0]
    h = h - bulanik(h, N / 12)
    h = 0.5 + h / (np.percentile(np.abs(h), 98) * 2 + 1e-6)
    yaz(f"kir_renk_{i}.png", np.dstack([srgb(np.clip(c / 4, 0, 1)), h]))
    n = oku(f"{ad}_Normal.jpg")
    yaz(f"kir_yuzey_{i}.png", np.dstack([n[..., 0], n[..., 1], oku(f"{ad}_Roughness.jpg")[..., 0], oku(f"{ad}_AO.jpg")[..., 0]]))


def esit(a):
    """Değerleri 0..1 arasına eşit dağıtır: eşik doğrudan örtünün payı olur."""
    s = np.empty(a.size, np.float32)
    s[np.argsort(a, axis=None, kind="stable")] = np.linspace(0, 1, a.size, dtype=np.float32)
    return s.reshape(a.shape)


def dalga(rng, n, taban, kat_sayisi, kisma=0.55, us=None):
    """Kenarları birleşen dalga: her katta frekans iki katına çıkar."""
    top = np.zeros((n, n), np.float32)
    f = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(n)[None]) * n
    for o in range(kat_sayisi):
        m = taban * 2 ** o
        z = np.fft.rfft2(rng.standard_normal((n, n))) * np.exp(-((f - m) / (0.45 * m)) ** 2)
        k = np.fft.irfft2(z, (n, n))
        top += (kisma ** o * k / k.std()).astype(np.float32)
    return top


def kaydir(a, x, y):
    """a dokusunu piksel kaydırmasıyla okur (doğrusal, sarmalı)."""
    n = a.shape[0]
    v, u = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = u + x, v + y
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - iu, v - iv
    al = lambda j, i: a[j % n, i % n]
    return (al(iv, iu) * (1 - fu) + al(iv, iu + 1) * fu) * (1 - fv) + (al(iv + 1, iu) * (1 - fu) + al(iv + 1, iu + 1) * fu) * fv


def benek(rng, n, adet):
    """Çalı kubbeleri: kümeli dağılım, büyüğü az küçüğü çok; değer yükseklik."""
    kume = esit(dalga(rng, n, 5, 3))
    a = np.zeros((n, n), np.float32)
    konan = 0
    while konan < adet:
        x, y = rng.integers(0, n, 2)
        if rng.random() > 0.12 + 0.88 * kume[y, x] ** 2: continue
        r = 4.5 + 13 * rng.random() ** 3
        k = int(r * 1.5) + 1
        v, u = np.mgrid[-k:k + 1, -k:k + 1].astype(np.float32)
        aci = np.arctan2(v, u)
        kenar = r * (1 + sum(rng.uniform(0.03, 0.15) * np.sin(aci * h + rng.random() * 6.28) for h in (1, 2, 3, 5, 8)))
        kubbe = np.sqrt(np.clip(1 - (u * u + v * v) / kenar ** 2, 0, 1)) * (0.45 + 0.55 * r / 17.5)
        ix = np.ix_(np.arange(y - k, y + k + 1) % n, np.arange(x - k, x + k + 1) % n)
        a[ix] = np.maximum(a[ix], kubbe)
        konan += 1
    return a * (0.82 + 0.18 * esit(dalga(rng, n, 160, 1)))


def desen():
    rng, n = np.random.default_rng(42), 1024
    bx, by = dalga(rng, n, 5, 4), dalga(rng, n, 5, 4)
    obek = esit(kaydir(dalga(rng, n, 4, 7, 0.72), 3 * bx, 3 * by))
    # patika: iki dalganın sıfır çizgileri; ince, kesik, kıvrımlı
    s1, s2 = kaydir(dalga(rng, n, 3, 2, 0.4), 6 * by, 6 * bx), kaydir(dalga(rng, n, 4, 2, 0.4), 6 * bx, -6 * by)
    ince = lambda s, w: np.exp(-(s / np.maximum(np.hypot(*np.gradient(s)), 1e-3) / w) ** 2)
    kesik = esit(dalga(rng, n, 4, 3))
    patika = np.maximum(ince(s1, 1.7) * np.clip(kesik * 2.2 - 0.6, 0, 1), ince(s2, 1.3) * np.clip(1.5 - kesik * 2.4, 0, 1) * 0.8)
    yaz("kir_desen.png", np.dstack([obek, patika, benek(rng, n, 1500), esit(dalga(rng, n, 4, 2, 0.35))]))


os.makedirs(cikti, exist_ok=True)
secilen = sys.argv[sys.argv.index("--") + 3:]
if not secilen or "desen" in secilen: desen()
for i, (ad, leke) in enumerate(KATLAR):
    if not secilen or str(i) in secilen: kat(i, ad, leke)
