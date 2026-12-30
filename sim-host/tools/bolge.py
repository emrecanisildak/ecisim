# Bölge verisini üretir: arazi yükseklikleri, planlama haritasının döşemeleri, yollar ve havalimanları.
# Kullanım: python bolge.py <bölge> <MapServer klasörü>; bölgeler aşağıdaki BOLGELER sözlüğündedir.
# Çıktı: sim-host/regions/<bölge>/ içinde region.json, heights.bin (sim-core HeightMap), roads.json, tiles/<z>/<x>/<y>.jpg
import csv, json, math, shutil, struct, sys, zlib
from collections import Counter
from pathlib import Path

import numpy as np

# Başlangıç noktası dünyanın (0, 0) noktasıdır. Yarı boy: merkezden her yöne, metre.
BOLGELER = {
    'konya': {'name': 'Konya', 'origin': (37.979, 32.5619), 'half_size_m': 32000, 'time_zone_h': 3},
}
ADIM = 50.0  # m; kaynak yaklaşık 60 m aralıklıdır
YOL_SINIFLARI = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential']

# --- İzdüşüm: sim-core/src/core/geo.cpp içindeki GeoFrame ile aynı (enlemesine Merkatör, Krüger serisi) ---
A, F = 6378137.0, 1 / 298.257223563
N = F / (2 - F)
R1 = A / (1 + N) * (1 + N**2 / 4 + N**4 / 64)
E = math.sqrt(F * (2 - F))
ALFA = [N / 2 - 2 * N**2 / 3 + 5 * N**3 / 16 + 41 * N**4 / 180, 13 * N**2 / 48 - 3 * N**3 / 5 + 557 * N**4 / 1440,
        61 * N**3 / 240 - 103 * N**4 / 140, 49561 * N**4 / 161280]
BETA = [N / 2 - 2 * N**2 / 3 + 37 * N**3 / 96 - N**4 / 360, N**2 / 48 + N**3 / 15 - 437 * N**4 / 1440,
        17 * N**3 / 480 - 37 * N**4 / 840, 4397 * N**4 / 161280]


def _uygun(enlem):  # tan(uygun enlem)
    s = np.sin(enlem)
    return np.sinh(np.arctanh(s) - E * np.arctanh(E * s))


def _ileri(enlem, dboylam):
    t = _uygun(enlem)
    xi, eta = np.arctan2(t, np.cos(dboylam)), np.arcsinh(np.sin(dboylam) / np.hypot(t, np.cos(dboylam)))
    x = xi + sum(a * np.sin(2 * j * xi) * np.cosh(2 * j * eta) for j, a in enumerate(ALFA, 1))
    y = eta + sum(a * np.cos(2 * j * xi) * np.sinh(2 * j * eta) for j, a in enumerate(ALFA, 1))
    return R1 * x, R1 * y  # kuzey, doğu


class Cerceve:
    def __init__(self, enlem, boylam):
        self.boylam = math.radians(boylam)
        self.kuzey0 = float(_ileri(math.radians(enlem), 0.0)[0])

    def dunyaya(self, enlem, boylam):  # x kuzey, y batı
        k, d = _ileri(np.radians(enlem), np.radians(boylam) - self.boylam)
        return k - self.kuzey0, -d

    def cografi(self, x, y):
        xi, eta = (x + self.kuzey0) / R1, -y / R1
        x1 = xi - sum(b * np.sin(2 * j * xi) * np.cosh(2 * j * eta) for j, b in enumerate(BETA, 1))
        e1 = eta - sum(b * np.cos(2 * j * xi) * np.sinh(2 * j * eta) for j, b in enumerate(BETA, 1))
        hedef = np.sin(x1) / np.hypot(np.sinh(e1), np.cos(x1))
        t = hedef
        for _ in range(4):  # uygun enlemden coğrafi enleme (Karney 2011, denklem 19-21)
            f = _uygun(np.arctan(t))
            t = t + (hedef - f) / np.sqrt(1 + f**2) * (1 + (1 - E**2) * t**2) / ((1 - E**2) * np.sqrt(1 + t**2))
        return np.degrees(np.arctan(t)), np.degrees(self.boylam + np.arctan2(np.sinh(e1), np.cos(x1)))


# --- Kaynaklar ---
def png_oku(yol):  # 8 bit RGB; ek kitaplık istemez
    veri = yol.read_bytes()
    assert veri[:8] == b'\x89PNG\r\n\x1a\n', yol
    at, icerik, bas = 8, b'', None
    while at < len(veri):
        boy, tur = struct.unpack('>I4s', veri[at:at + 8])
        if tur == b'IHDR': bas = struct.unpack('>IIBBBBB', veri[at + 8:at + 8 + boy])
        elif tur == b'IDAT': icerik += veri[at + 8:at + 8 + boy]
        at += boy + 12
    en, boy, bit, renk = bas[:4]
    assert bit == 8 and renk in (2, 6) and bas[6] == 0, (yol, bas)
    k = 3 if renk == 2 else 4
    ham, satir = zlib.decompress(icerik), en * k
    once, cikti = bytearray(satir), []
    for i in range(boy):
        suzgec, s = ham[i * (satir + 1)], bytearray(ham[i * (satir + 1) + 1:(i + 1) * (satir + 1)])
        if suzgec == 1:
            for j in range(k, satir): s[j] = (s[j] + s[j - k]) & 255
        elif suzgec == 2:
            for j in range(satir): s[j] = (s[j] + once[j]) & 255
        elif suzgec == 3:
            for j in range(satir): s[j] = (s[j] + ((s[j - k] if j >= k else 0) + once[j] >> 1)) & 255
        elif suzgec == 4:
            for j in range(satir):
                a, b, c = (s[j - k] if j >= k else 0), once[j], (once[j - k] if j >= k else 0)
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                s[j] = (s[j] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        cikti.append(bytes(s))
        once = s
    return np.frombuffer(b''.join(cikti), np.uint8).reshape(boy, en, k)[:, :, :3]


def doseme(enlem, boylam, z):  # kesirli döşeme koordinatı
    n = 2**z
    return (np.asarray(boylam) + 180) / 360 * n, (1 - np.arcsinh(np.tan(np.radians(enlem))) / math.pi) / 2 * n


def yukseklikler(kaynak, enlem, boylam):
    z, oku = 12, {}
    tx, ty = doseme(enlem, boylam, z)
    sonuc = np.empty(enlem.shape, np.float32)
    ix, iy = np.floor(tx).astype(int), np.floor(ty).astype(int)
    for x, y in sorted(set(zip(ix.ravel().tolist(), iy.ravel().tolist()))):
        yol = next((k / f'{x}-{y}.png' for k in kaynak if (k / f'{x}-{y}.png').exists()), None)
        if not yol: raise SystemExit(f'yükseklik döşemesi yok: {x}-{y}')
        rgb = png_oku(yol).astype(np.float64)
        h = rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768
        secim = (ix == x) & (iy == y)
        n = h.shape[0] - 1  # düğümler döşeme kenarındadır; komşu döşemeler kenarı paylaşır
        u, v = (tx[secim] - x) * n, (ty[secim] - y) * n
        c, r = np.minimum(u.astype(int), n - 1), np.minimum(v.astype(int), n - 1)
        u, v = u - c, v - r
        sonuc[secim] = (h[r, c] * (1 - u) + h[r, c + 1] * u) * (1 - v) + (h[r + 1, c] * (1 - u) + h[r + 1, c + 1] * u) * v
    return sonuc


def yukseklik_yaz(ad, *kaynak):
    """heights.bin; bölgenin kendi dünyası varsa oradan, kenarları düzeltilmiş (kenar.py) hâliyle okunur."""
    tanim = BOLGELER[ad]
    hedef = Path(__file__).resolve().parent.parent / 'regions' / ad
    cerceve, yari = Cerceve(*tanim['origin']), tanim['half_size_m']
    eksen = np.arange(-yari, yari + ADIM / 2, ADIM)
    x, y = np.meshgrid(eksen, eksen, indexing='ij')
    enlem, boylam = cerceve.cografi(x, y)
    gx, gy = cerceve.dunyaya(enlem, boylam)
    assert max(np.abs(gx - x).max(), np.abs(gy - y).max()) < 0.001, 'izdüşümün tersi tutmuyor'
    yuzey = [hedef / 'dunya/tr/surface/12', *(k / 'data/tr/surface/12' for k in kaynak)]
    h = yukseklikler(yuzey, enlem, boylam)
    with (hedef / 'heights.bin').open('wb') as f:
        f.write(struct.pack('<4sIdddII', b'ECIY', 1, -yari, -yari, ADIM, *h.shape))
        f.write(h.astype('<f4').tobytes())
    return cerceve, enlem, boylam, h, yuzey


def sade(noktalar, cerceve, kavsak, hata=2.0):  # Douglas-Peucker, metre; kavşaklar atılmaz, yoksa yol ağı kopar
    x, y = cerceve.dunyaya(np.array([p[1] for p in noktalar]), np.array([p[0] for p in noktalar]))
    kal = {0, len(noktalar) - 1} | {i for i, p in enumerate(noktalar) if kavsak[tuple(p)] > 1}
    sabit = sorted(kal)
    yigin = list(zip(sabit, sabit[1:]))
    while yigin:
        a, b = yigin.pop()
        if b - a < 2: continue
        dx, dy = x[b] - x[a], y[b] - y[a]
        boy = math.hypot(dx, dy)
        px, py = x[a + 1:b] - x[a], y[a + 1:b] - y[a]
        d = np.abs(px * dy - py * dx) / boy if boy > 0.01 else np.hypot(px, py)
        i = int(np.argmax(d))
        if d[i] > hata:
            kal.add(a + 1 + i)
            yigin += [(a, a + 1 + i), (a + 1 + i, b)]
    return [noktalar[i] for i in sorted(kal)]


def yollar(kaynak, cerceve, kutu):
    guney, bati, kuzey, dogu = kutu
    x0, y0 = (int(v) for v in doseme(kuzey, bati, 11))
    x1, y1 = (int(v) for v in doseme(guney, dogu, 11))
    ham, gorulen, kavsak = [], set(), Counter()  # döşeme sınırını aşan yol iki döşemede de yazılıdır
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            yol = kaynak / 'sources/tr/roads' / f'{x}-{y}.ndjson'
            if not yol.exists(): continue
            for satir in yol.open(encoding='utf-8'):
                if '"k":"road"' not in satir[:20]: continue
                d = json.loads(satir)
                sinif = d['t'].get('highway', '').replace('_link', '')
                if sinif not in YOL_SINIFLARI or len(d['g']) < 2: continue
                if not any(guney < p[1] < kuzey and bati < p[0] < dogu for p in d['g']): continue
                iz = (len(d['g']), *d['g'][0], *d['g'][1], *d['g'][-1])
                if iz in gorulen: continue
                gorulen.add(iz)
                kavsak.update(tuple(p) for p in d['g'])
                ham.append((sinif, d))
    cikti = []
    for sinif, d in ham:
        kayit = {'c': YOL_SINIFLARI.index(sinif), 'p': [[round(p[1], 6), round(p[0], 6)] for p in sade(d['g'], cerceve, kavsak)]}
        tek = d['t'].get('oneway')
        if tek == '-1': kayit['p'].reverse()
        if tek in ('yes', '-1', '1') or d['t'].get('junction') == 'roundabout': kayit['o'] = 1
        if d['t'].get('name'): kayit['n'] = d['t']['name']
        cikti.append(kayit)
    return cikti


def havalimanlari(kaynak, kutu):
    guney, bati, kuzey, dogu = kutu
    klasor = kaynak / 'sources/tr/ourairports'
    icinde = lambda s, e, b: s[e] and s[b] and guney < float(s[e]) < kuzey and bati < float(s[b]) < dogu
    alanlar = {}
    for s in csv.DictReader((klasor / 'airports.csv').open(encoding='utf-8')):
        if icinde(s, 'latitude_deg', 'longitude_deg') and s['type'].endswith('airport'):
            alanlar[s['ident']] = {'id': s['ident'], 'name': s['name'], 'latitude': float(s['latitude_deg']), 'longitude': float(s['longitude_deg']), 'runways': []}
    for s in csv.DictReader((klasor / 'runways.csv').open(encoding='utf-8')):
        if s['airport_ident'] in alanlar and s['closed'] != '1' and icinde(s, 'le_latitude_deg', 'le_longitude_deg') and s['he_latitude_deg']:
            alanlar[s['airport_ident']]['runways'].append({
                'ends': [{'name': s[f'{u}_ident'], 'latitude': float(s[f'{u}_latitude_deg']), 'longitude': float(s[f'{u}_longitude_deg'])} for u in ('le', 'he')],
                'width_m': round(float(s['width_ft'] or 98) * 0.3048, 1)})
    return [a for a in alanlar.values() if a['runways']]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) != 3 or sys.argv[1] not in BOLGELER: raise SystemExit(f'kullanım: bolge.py <{"|".join(BOLGELER)}> <MapServer klasörü>')
    ad, kaynak = sys.argv[1], Path(sys.argv[2])
    tanim = BOLGELER[ad]
    hedef = Path(__file__).resolve().parent.parent / 'regions' / ad
    hedef.mkdir(parents=True, exist_ok=True)
    cerceve, enlem, boylam, h, yuzey = yukseklik_yaz(ad, kaynak)

    kutu = (float(enlem.min()), float(boylam.min()), float(enlem.max()), float(boylam.max()))
    dosemeler = hedef / 'tiles'
    if dosemeler.exists(): shutil.rmtree(dosemeler)
    sayi = 0
    for z in range(6, 13):
        x0, y0 = (int(v) for v in doseme(kutu[2], kutu[1], z))
        x1, y1 = (int(v) for v in doseme(kutu[0], kutu[3], z))
        for tx in range(x0, x1 + 1):
            for ty in range(y0, y1 + 1):
                resim = kaynak / 'sources/tr/base/img' / str(z) / f'{tx}-{ty}.jpg'
                if not resim.exists(): continue
                (dosemeler / str(z) / str(tx)).mkdir(parents=True, exist_ok=True)
                shutil.copyfile(resim, dosemeler / str(z) / str(tx) / f'{ty}.jpg')
                sayi += 1

    yol = yollar(kaynak, cerceve, kutu)
    (hedef / 'roads.json').write_text(json.dumps({'classes': YOL_SINIFLARI, 'roads': yol}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    alanlar = havalimanlari(kaynak, kutu)
    for alan in alanlar:
        for pist in alan['runways']:
            for uc in pist['ends']:
                uc['height'] = round(float(yukseklikler(yuzey, np.array([uc['latitude']]), np.array([uc['longitude']]))[0]), 1)
    (hedef / 'region.json').write_text(json.dumps({
        'name': tanim['name'], 'origin': {'latitude': tanim['origin'][0], 'longitude': tanim['origin'][1]}, 'half_size_m': tanim['half_size_m'],
        'time_zone_h': tanim['time_zone_h'], 'bounds': dict(zip(('south', 'west', 'north', 'east'), (round(v, 6) for v in kutu))),
        'tiles': {'min_zoom': 6, 'max_zoom': 12}, 'airports': alanlar}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'BOLGE {ad}: yükseklik {h.min():.0f}-{h.max():.0f} m, {sayi} döşeme, {len(yol)} yol, {len(alanlar)} havalimanı')


if __name__ == '__main__': main()
