# Arazi karolarının birleştiği kenardaki sahte basamağı giderir. Karolar yüksekliği komşu pikseli görmeden örneklemişti: eğimli
# yerde iki karonun kenarı 20 m'ye kadar ayrılıyordu. Kenar köşeleri komşularıyla ortalanır (iki pikselin arası tam orada),
# tabanın üçgenlerine oturtulmuş bina, ağaç ve direkler de aynı kadar kayar. Yol, alçak tarafta basamağın üstüne kadar kaldırılmıştı:
# o ve ona bağlı her şeyden (korkuluk, lamba, şerit, park etmiş araç) bu kalkma da çıkarılır. Karo kenarına bir de pay eklenir (kenar_payi).
# Kullanım: python kenar.py <bölge> <gltfpack.exe> <yedek klasörü>   (numpy, pillow, shapely ister; ikinci çalıştırma bir şey değiştirmez)
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')       # karolar zaten koşut işlenir; matris kitaplığının kendi iş parçacıkları çakışıp çöküyor
import numpy as np
import shapely
from PIL import Image

from bolge import yukseklik_yaz
from bina_ayikla import YUKARI, dizi, glb_oku, glb_yaz, karolar, kumeler, matris

KATMANLAR = ('roads', 'street_furniture', 'lamplight', 'buildings_opt', 'facades', 'prefabs_opt', 'landmarks', 'hero_opt', 'barriers', 'forest',
             'streettrees', 'orchards', 'power', 'powerwires', 'minarets', 'airports')
NOKTALAR = ('traffic', 'walks', 'parkedcars', 'streetprops', 'streettrees')
YOLA_BAGLI = {'roads', 'street_furniture', 'lamplight', 'barriers', 'traffic', 'walks', 'parkedcars', 'streetprops'}
DUZEY = 12          # nesnelerin oturduğu taban düzeyi
PAY, DUSUS = 1.0, 0.15    # m; kenar payının eni ve ucundaki alçalma (DUZEY'de; kaba düzeylerde karoyla büyür)
EN_AZ = 0.05        # m; bundan küçük kayma yazılmaz
A, E2 = 6378137.0, 6.69437999014e-3
HER_YER = (-math.pi, -math.pi / 2, math.pi, math.pi / 2)


def capraz(a, b): return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def enlem_boylam(p):
    """ECEF -> (boylam, enlem) derece."""
    x, y, z = p.T
    r = np.hypot(x, y)
    b = np.arctan2(z, r * (1 - E2))
    for _ in range(3):
        n = A / np.sqrt(1 - E2 * np.sin(b) ** 2)
        b = np.arctan2(z + E2 * n * np.sin(b), r)
    return np.degrees(np.arctan2(y, x)), np.degrees(b)


def yukseklik(p):
    e = np.radians(enlem_boylam(p)[1])
    return np.hypot(p[:, 0], p[:, 1]) / np.cos(e) - A / np.sqrt(1 - E2 * np.sin(e) ** 2)


def ecef(gx, gy, z, h):
    b, e = np.radians(gx / 2 ** z * 360 - 180), np.arctan(np.sinh(math.pi * (1 - 2 * gy / 2 ** z)))
    n = A / np.sqrt(1 - E2 * np.sin(e) ** 2)
    return np.stack([(n + h) * np.cos(e) * np.cos(b), (n + h) * np.cos(e) * np.sin(b), (n * (1 - E2) + h) * np.sin(e)], 1)


def karo_yeri(p, z):
    """ECEF -> web karosu koordinatı (doğu, güney)."""
    b, e = enlem_boylam(p)
    return (b + 180) / 360 * 2 ** z, (1 - np.arcsinh(np.tan(np.radians(e))) / math.pi) / 2 * 2 ** z


def kenar_payi(j, b, i, h, n, konum):
    """Yüzeyi komşu karonun altına uzatan hafif eğimli şerit; etek onun ucundan iner. Unreal karonun dönüşünü ve ölçeğini 16 bite yuvarlar:
    veride bitişik kenarlar ekranda 15 cm'ye kadar ayrılabilir. Pay olmadan aralıktan eteğin gölgeli duvarı, koyu bir çizgi olarak görünür."""
    p = j['meshes'][0]['primitives'][0]
    o = p['attributes']
    u = dizi(j, b, p['indices']).reshape(-1, 3).astype(np.int64)
    yuzey = np.full((n + 1) ** 2, -1)
    sira = i[:, 1] * (n + 1) + i[:, 0]
    s = np.argsort(h, kind='stable')
    yuzey[sira[s]] = s                                      # aynı yerdeki iki köşeden yüksek olanı
    alt = np.where(yuzey[sira] != np.arange(len(i)))[0]     # eteğin alt köşeleri
    ucu = np.full((n + 1) ** 2, -1)
    ucu[sira[alt]] = len(i) + np.arange(len(alt))
    etek = np.isin(u, alt).any(1)
    e, altta = u[etek], np.isin(u[etek], alt)
    u = np.concatenate([u[~etek], np.where(altta, ucu[sira[e]], e), np.where(altta, e, ucu[sira[e]])])

    son = bytearray(b) + bytes(-len(b) % 4)                 # açık görünümü olan tampon büyütülemez
    def yaz(sira_, d, hedef):
        j['bufferViews'].append({'buffer': 0, 'byteOffset': len(son), 'byteLength': d.nbytes, 'target': hedef})
        j['accessors'][sira_].update(bufferView=len(j['bufferViews']) - 1, byteOffset=0, count=len(d) if hedef == 34962 else d.size)
        son.extend(d.tobytes())
    eski = {k: np.array(dizi(j, b, a)) for k, a in o.items()}
    ust = yuzey[sira[alt]]
    yeni = {k: np.concatenate([d, d[ust]]) for k, d in eski.items()}
    yeni['POSITION'][len(i):], yeni['TEXCOORD_1'][len(i):, 0], yeni['POSITION'][alt] = konum(i[alt], h[ust], h[alt])
    for k, a in o.items(): yaz(a, np.ascontiguousarray(yeni[k]), 34962)
    j['accessors'][o['POSITION']].update(min=yeni['POSITION'].min(0).tolist(), max=yeni['POSITION'].max(0).tolist())
    j['accessors'][p['indices']]['componentType'] = 5125
    yaz(p['indices'], u.astype(np.uint32).reshape(-1), 34963)
    return son


class Duzey:
    """Bir düzeyin bütün karoları tek ızgarada: köşe yükseklikleri ve kenarlardaki düzeltme."""
    def __init__(self, z, karolar_):
        self.z, self.karolar = z, karolar_
        self.g = {}
        for (x, y), (_, u, *_) in karolar_.items(): self.g[x, y] = len(np.unique(np.round(u[:, 0], 5)))
        self.n = max(self.g.values()) - 1
        x, y = np.array(list(karolar_)).T
        self.x0, self.y0 = x.min(), y.min()
        boy = ((y.max() - self.y0 + 1) * self.n + 1, (x.max() - self.x0 + 1) * self.n + 1)
        toplam, adet = np.zeros(boy), np.zeros(boy)
        self.yerel = {}
        for (x, y), (h, u, _, _, ici) in karolar_.items():
            i = np.round(u * self.n).astype(int)
            k = np.full((self.n + 1,) * 2, -np.inf)
            np.maximum.at(k, (i[ici, 1], i[ici, 0]), h[ici])        # etek köşesi aynı yerdedir ama alçaktır: yüksek olan yüzeydir
            self.yerel[x, y] = k
            d = self.dilim(x, y)
            toplam[d] += k
            adet[d] += 1
        with np.errstate(invalid='ignore', divide='ignore'): self.ortak = toplam / adet
        self.farklar = {k: self.ortak[self.dilim(*k)] - v for k, v in self.yerel.items()}
        self.basamak = {}                                   # köşenin çevresindeki en büyük basamak (kaymanın iki katı)
        for k, f in self.farklar.items():
            f = np.pad(np.abs(f), 1)
            self.basamak[k] = 2 * np.max([f[i:i + self.n + 1, j:j + self.n + 1] for i in range(3) for j in range(3)], 0)

    def dilim(self, x, y):
        a, b = (y - self.y0) * self.n, (x - self.x0) * self.n
        return slice(a, a + self.n + 1), slice(b, b + self.n + 1)

    def fark(self, x, y): return self.farklar[x, y]

    def degisir(self, r):
        """Sınırın (radyan: batı, güney, doğu, kuzey) içinde kayan köşe var mı? Yoksa karo hiç açılmaz."""
        b, g, d, k = r[:4]
        x0, x1 = ((v + math.pi) / (2 * math.pi) * 2 ** self.z for v in (b, d))
        y0, y1 = ((1 - math.asinh(math.tan(v)) / math.pi) / 2 * 2 ** self.z for v in (k, g))
        for x in range(math.floor(x0), math.floor(x1) + 1):
            for y in range(math.floor(y0), math.floor(y1) + 1):
                if (x, y) not in self.yerel: continue
                i0, i1, j0, j1 = ((v - o) * self.n for v, o in ((x0, x), (x1, x), (y0, y), (y1, y)))
                f = self.fark(x, y)[max(math.floor(j0) - 1, 0):math.ceil(j1) + 2, max(math.floor(i0) - 1, 0):math.ceil(i1) + 2]
                if np.abs(f).max(initial=0) >= EN_AZ: return True
        return False

    def kayma(self, gx, gy): return self.ucgende(self.farklar, gx, gy)

    def ucgende(self, alan, gx, gy):
        """Köşe değerlerinin, noktanın bağlı olduğu taban üçgenindeki ara değeri (üçgenler: a,c,b ve b,c,d)."""
        cikti = np.zeros(len(gx))
        if not len(gx): return cikti
        kx, ky = np.floor(gx).astype(int), np.floor(gy).astype(int)
        for x, y in ((x, y) for x in range(kx.min(), kx.max() + 1) for y in range(ky.min(), ky.max() + 1) if (x, y) in self.yerel):
            m = (kx == x) & (ky == y)
            if not m.any(): continue
            f = alan[x, y]
            if np.abs(f).max() < EN_AZ: continue
            s, t = (gx[m] - x) * self.n, (gy[m] - y) * self.n
            i, j = np.minimum(s.astype(int), self.n - 1), np.minimum(t.astype(int), self.n - 1)
            s, t = s - i, t - j
            a, b, c, d = f[j, i], f[j, i + 1], f[j + 1, i], f[j + 1, i + 1]
            cikti[m] = np.where(s + t <= 1, a + s * (b - a) + t * (c - a), d + (1 - s) * (c - d) + (1 - t) * (b - d))
        return cikti


class Yol:
    """Yolun köşe kaymaları. Alçak tarafta basamağın üstüne kaldırılmış, yüksek tarafta yamaca
    gömülmüştü: köşe, dikişteki basamağı aşmayan bu fark kadar da kayar ve yeni zemine oturur."""
    YAKIN = 12.0        # m; yol kenarındaki eşya bu uzaklıktaki yol yüzeyine bağlıdır

    def __init__(self, ince):
        self.ince, self.metre, self.dosya = ince, 2 * math.pi * A / 2 ** ince.z * 0.79, {}

    def oku(self, yol, m, j, b):
        for n in j['nodes']:
            if 'mesh' not in n: continue
            t = m @ YUKARI @ matris(n)
            for p in j['meshes'][n['mesh']]['primitives']:
                o = p['attributes']
                q = dizi(j, b, o['POSITION']).astype(float) @ t[:3, :3].T + t[:3, 3]
                x, y = karo_yeri(q, self.ince.z)
                basamak = self.ince.ucgende(self.ince.basamak, x, y)
                self.dosya[yol, o['POSITION']] = [np.stack([x, y], 1) * self.metre, self.ince.kayma(x, y), yukseklik(q) - self.ince.ucgende(self.ince.yerel, x, y),
                    np.round(dizi(j, b, o['TEXCOORD_1'])[:, 0]).astype(int), dizi(j, b, o['NORMAL'])[:, 1] > 0.7, dizi(j, b, p['indices']).reshape(-1, 3).astype(int), basamak]

    def kur(self):
        sinif, r = (np.concatenate([d[i][d[4] & (d[6] < EN_AZ)] for d in self.dosya.values()]) for i in (3, 2))
        olagan = {c: float(np.median(r[sinif == c])) for c in np.unique(sinif)}        # dikişten uzakta her sınıfın araziden yüksekliği
        yer, kay = [], []
        for k, (q, d, r, c, ust, u, basamak) in self.dosya.items():
            s = d.copy()
            s[ust] -= np.clip(r[ust] - np.array([olagan.get(v, 0.27) for v in c[ust].tolist()]), -basamak[ust], basamak[ust])
            if ust.any() and not ust.all():             # şevin ve bordürün dik yüzü, üstündeki yüzeyle
                alt = np.where(~ust & ((np.abs(d) >= EN_AZ) | (basamak >= EN_AZ)))[0]
                i, j = shapely.STRtree(shapely.points(q[ust])).query_nearest(shapely.points(q[alt]), max_distance=self.YAKIN, all_matches=False)
                s[alt[i]] = s[np.where(ust)[0][j]]
            u = u[ust[u].all(1) & ((np.abs(d[u]) >= EN_AZ) | (basamak[u] >= EN_AZ)).any(1)]
            yer.append(q[u])
            kay.append(s[u])
            self.dosya[k] = s
        self.yer, self.kay = np.concatenate(yer), np.concatenate(kay)
        self.agac = shapely.STRtree(shapely.polygons(self.yer))
        return olagan

    def kayma(self, gx, gy):
        d = self.ince.kayma(gx, gy)
        q = np.stack([gx, gy], 1) * self.metre
        s = np.where((np.abs(d) >= EN_AZ) | (self.ince.ucgende(self.ince.basamak, gx, gy) >= EN_AZ))[0]
        i, j = self.agac.query_nearest(shapely.points(q[s]), max_distance=self.YAKIN, all_matches=False)
        n, (a, b, c) = q[s[i]], self.yer[j].transpose(1, 0, 2)
        alan = capraz(b - a, c - a)
        w = np.stack([capraz(b - n, c - n), capraz(c - n, a - n), capraz(a - n, b - n)], 1) / np.where(np.abs(alan) < 1e-6, np.inf, alan)[:, None]
        w = np.clip(w, 0, 1) + 1e-9
        d[s[i]] = (self.kay[j] * w).sum(1) / w.sum(1)
        return d


class Binalar:
    """Bina eğilmesin diye bütünüyle, köşelerinin ortalama kayması kadar kayar; penceresi, balkonu ve çatısı da onunla."""
    CEPHE = 2.0         # m; binaya ait parçanın duvardan en çok uzaklığı

    def __init__(self, ince):
        self.ince, self.metre = ince, 2 * math.pi * A / 2 ** ince.z * 0.79     # iz karşılaştırmasına yeter
        self.iz, self.kay = [], []

    def parcalar(self, u, p, gx, gy):
        k = np.unique(kumeler(p, u.reshape(-1, 3)), return_inverse=True)[1].reshape(-1)
        kume = np.full(len(p), -1)
        kume[u.reshape(-1, 3)] = k[:, None]
        return kume, np.stack([gx, gy], 1) * self.metre

    def ortalama(self, kume, d):
        s = kume >= 0
        n = kume.max() + 1
        return np.bincount(kume[s], d[s], n) / np.maximum(np.bincount(kume[s], minlength=n), 1)

    def ekle(self, u, p, gx, gy, birlesik):
        kume, q = self.parcalar(u, p, gx, gy)
        o = self.ortalama(kume, self.ince.kayma(gx, gy))
        s = np.where(kume >= 0)[0][np.argsort(kume[kume >= 0], kind='stable')]
        iz = [shapely.convex_hull(shapely.multipoints(q[i])) for i in np.split(s, np.cumsum(np.bincount(kume[s]))[:-1])]
        if birlesik:                                    # hazır evin duvarı, çatısı ayrı parçalardır
            butun = shapely.get_parts(shapely.union_all(shapely.buffer(iz, 0.3)))
            i, j = shapely.STRtree(butun).query(shapely.centroid(iz), predicate='within')
            iz, o = list(butun), np.bincount(j, o[i], len(butun)) / np.maximum(np.bincount(j, minlength=len(butun)), 1)
        self.iz += iz
        self.kay += o.tolist()

    def kur(self): self.agac, self.kay = shapely.STRtree(self.iz), np.array(self.kay)

    def kayma(self, u, p, gx, gy, kendi):
        d = self.ince.kayma(gx, gy)
        if np.abs(d).max(initial=0) < EN_AZ: return d
        kume, q = self.parcalar(u, p, gx, gy)
        s = kume >= 0
        if kendi: o = self.ortalama(kume, d); d[s] = o[kume[s]]; return d
        orta = shapely.points(self.ortalama(kume, q[:, 0]), self.ortalama(kume, q[:, 1]))
        i, j = self.agac.query_nearest(orta, max_distance=self.CEPHE, all_matches=False)
        bina = np.full(len(orta), -1)
        bina[i] = j
        s &= bina[kume] >= 0
        uzak = np.zeros(len(orta))                      # evin çevresindeki bahçe de aynı merkezdedir: o araziyle kayar
        np.maximum.at(uzak, kume[s], shapely.distance(shapely.points(q[s]), self.agac.geometries[bina[kume[s]]]))
        s &= uzak[kume] <= self.CEPHE
        d[s] = self.kay[bina[kume[s]]]
        return d


def noktalar(yol, alan):
    """Şerit, yaya hattı ve eşya dosyasındaki yükseklikleri kaydırır; değişen dosyanın yeni içeriğini verir."""
    v = bytearray(yol.read_bytes())
    tur, adet = bytes(v[:4]), struct.unpack_from('<I', v, 4)[0]
    if tur == b'TRP1':                                  # z13 karosu içindeki yer, zemin yüksekliği, tür
        k = np.frombuffer(v, np.dtype([('x', '<u2'), ('y', '<u2'), ('h', '<f4'), ('ek', '<u4')]), adet, 8)
        x, y = map(int, yol.stem.split('-'))
        parca = [(k, *((o + k[a] / 65535) * 2 ** (DUZEY - 13) for o, a in ((x, 'x'), (y, 'y'))))]
    elif tur in (b'TRL1', b'TRW1'):                     # başlık (şeritte bağlantılarla) ve boylam, enlem, yükseklik noktaları
        parca, i = [], 8
        for _ in range(adet):
            if tur == b'TRL1':
                n, bag = struct.unpack_from('<HB', v, i + 20)
                i += 24 + 9 * bag
            else:
                n, = struct.unpack_from('<H', v, i + 4)
                i += 6
            k = np.frombuffer(v, np.dtype([('b', '<i4'), ('e', '<i4'), ('h', '<f4')]), n, i)
            i += 12 * n
            parca.append((k, (k['b'] / 1e7 + 180) / 360 * 2 ** DUZEY, (1 - np.arcsinh(np.tan(np.radians(k['e'] / 1e7))) / math.pi) / 2 * 2 ** DUZEY))
        if i != len(v): raise SystemExit(f'{yol}: beklenmeyen biçim')
    else: return None
    if not parca: return None
    kot = [np.concatenate([p[0]['h'] for p in parca])] if getattr(alan, 'kotlu', False) else []         # yol.py köprünün üstüyle altını ayırır
    kay = alan.kayma(np.concatenate([p[1] for p in parca]), np.concatenate([p[2] for p in parca]), *kot)
    if np.abs(kay).max(initial=0) < EN_AZ: return None
    for (k, *_), d in zip(parca, np.split(kay, np.cumsum([len(p[0]) for p in parca])[:-1])): k['h'] += d.astype(np.float32)
    return v


def main():
    if len(sys.argv) != 4: sys.exit('Kullanım: python kenar.py <bölge> <gltfpack.exe> <yedek klasörü>')
    kok = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr'
    yedek, gecici = Path(sys.argv[3]), Path(tempfile.mkdtemp())

    def paketle(girdi, cikti, *ek):
        s = subprocess.run([sys.argv[2], '-i', str(girdi), '-o', str(cikti), '-kv', '-km', '-kn', '-ke', *ek], capture_output=True, text=True)
        if s.returncode: raise SystemExit(f'{girdi}: {s.stderr or s.stdout}')

    def acik(yol):
        cikti = gecici / ('_'.join(yol.relative_to(kok).parts))
        paketle(yol, cikti, '-noq')
        return cikti

    def topla(yol, ham, tur):
        """Değişen karoyu eski paketleme biçimiyle sıkıştırır; yerine en sonda konur."""
        j, _ = glb_oku(yol)
        o = j['meshes'][0]['primitives'][0]['attributes']
        ondalik = j['accessors'][o['POSITION']]['componentType'] == 5126
        genis = 'NORMAL' in o and j['accessors'][o['NORMAL']]['componentType'] == 5122
        cikti = ham.with_suffix('.son.glb')
        if tur == 'base_opt' or 'KHR_mesh_quantization' not in j.get('extensionsUsed', []): bicim = ['-noq']     # arazi kenarı ve ince tel yuvarlanmaz
        else: bicim = ['-vpf', '-vp', '16', '-vtf', '-vt', '16'] * ondalik + ['-vn', '10'] * genis
        paketle(ham, cikti, '-cc', *bicim)
        ham.unlink()
        return yol, cikti, tur

    biten, duzeyler = [], {}
    with ThreadPoolExecutor(6) as is_:
        taban = {}
        for yol, m, _ in karolar(kok / 'base_opt' / 'tileset.json', HER_YER):
            z = int(yol.parent.name)
            if z >= 9: taban[(z, *map(int, yol.stem.split('-')))] = yol, m
        ham = dict(zip(taban, is_.map(lambda t: acik(t[0]), taban.values())))
        for z in sorted({t[0] for t in taban}):
            kume = {}
            for (kz, x, y), (yol, m) in taban.items():
                if kz != z: continue
                j, b = glb_oku(ham[kz, x, y])
                o = j['meshes'][0]['primitives'][0]['attributes']
                t = m @ YUKARI
                p = dizi(j, b, o['POSITION']).astype(float) @ t[:3, :3].T + t[:3, 3]
                u = dizi(j, b, o['TEXCOORD_0']).astype(float)
                ici = np.abs(np.stack(karo_yeri(p, z), 1) - (x, y) - u).max(1) < PAY / 4e7 * 2 ** DUZEY / 2       # daha önce eklenmiş payın köşeleri karodan taşar
                kume[x, y] = yukseklik(p), u, (yol, m), ham[kz, x, y], ici
            d = duzeyler[z] = Duzey(z, kume)
            isler = []
            for (x, y), (h, u, (yol, m), dosya, _) in kume.items():
                f = d.fark(x, y)
                payli = len(h) > (d.n + 1) ** 2 + 4 * d.n
                if payli and np.abs(f).max() < EN_AZ: continue
                j, b = glb_oku(dosya)
                o = j['meshes'][0]['primitives'][0]['attributes']
                i = np.round(u * d.n).astype(int)
                kay = f[i[:, 1], i[:, 0]]
                # konum yeniden hesaplanır: 12 cm'ye yuvarlanmış köşeler komşu karoyla arada yarık bırakıyordu
                geri = np.linalg.inv(m @ YUKARI)
                def yerel(gx, gy, h): return (np.c_[ecef(x + gx / d.n, y + gy / d.n, z, h), np.ones(len(h))] @ geri.T)[:, :3]
                p = dizi(j, b, o['POSITION'])
                if payli: gx, gy = ((v - w) * d.n for v, w in zip(karo_yeri(p.astype(float) @ (m @ YUKARI)[:3, :3].T + (m @ YUKARI)[:3, 3], z), (x, y)))
                else: gx, gy = i.T
                p[:] = yerel(gx, gy, h + kay)
                dizi(j, b, o['TEXCOORD_1'])[:, 0] += kay / 1000
                # kenar normalleri iki karonun ortak yüzeyinden: dikişte ışık farkı kalmasın
                adim = 2 * math.pi * A / 2 ** z / d.n * math.cos(math.atan(math.sinh(math.pi * (1 - 2 * (y + 0.5) / 2 ** z))))
                a, c = d.dilim(x, y)
                a, c = np.arange(a.start - 1, a.stop + 1), np.arange(c.start - 1, c.stop + 1)
                g = d.ortak[np.clip(a, 0, d.ortak.shape[0] - 1)[:, None], np.clip(c, 0, d.ortak.shape[1] - 1)]
                g = np.where(np.isfinite(g), g, np.pad(d.ortak[d.dilim(x, y)], 1, mode='edge'))
                gn, gd = (g[2:, 1:-1] - g[:-2, 1:-1]) / (2 * adim), (g[1:-1, 2:] - g[1:-1, :-2]) / (2 * adim)
                kenar = (i == 0).any(1) | (i == d.n).any(1)
                n = np.stack([-gd[i[kenar, 1], i[kenar, 0]], np.ones(kenar.sum()), -gn[i[kenar, 1], i[kenar, 0]]], 1)
                dizi(j, b, o['NORMAL'])[kenar] = n / np.linalg.norm(n, axis=1, keepdims=True)
                if not payli:
                    en, dusus = (v * 2 ** (DUZEY - z) for v in (PAY, DUSUS))
                    def konum(i, h, dip):
                        yon = (i == d.n).astype(int) - (i == 0)
                        gx, gy = (i + yon * en / adim).T
                        uc = h + (g[i[:, 1] + 1 + yon[:, 1], i[:, 0] + 1 + yon[:, 0]] - g[i[:, 1] + 1, i[:, 0] + 1]) * en / adim - dusus
                        return yerel(gx, gy, uc), uc / 1000, yerel(gx, gy, dip)
                    b = kenar_payi(j, b, i, h + kay, d.n, konum)
                glb_yaz(dosya, j, b)
                isler.append((yol, dosya, 'base_opt'))
            biten += is_.map(lambda t: topla(*t), isler)
            print(f'z{z}: {len(kume)} karo, {len(isler)} düzeltildi', flush=True)
        ince = duzeyler[DUZEY]

        yuzeyler = []                                   # bitkilerin ve simülasyonun yükseklikleri: kenar düğümleri düzeltilen ağdan
        for yol in sorted((kok / 'surface' / str(ince.z)).glob('*.png')):
            k = tuple(map(int, yol.stem.split('-')))
            r = np.asarray(Image.open(yol)).astype(float)
            h = r[..., 0] * 256 + r[..., 1] + r[..., 2] / 256 - 32768
            if k not in ince.yerel or h.shape[0] != ince.n + 1: continue
            yeni = ince.ortak[ince.dilim(*k)]
            sec = np.abs(yeni - h) >= EN_AZ
            sec[1:-1, 1:-1] = False
            if not sec.any(): continue
            v = np.round((np.where(sec, yeni, h) + 32768) * 256).astype(int)
            cikti = gecici / f'surface_{yol.name}'
            Image.fromarray(np.stack([v >> 16, v >> 8 & 255, v & 255], -1).astype(np.uint8), 'RGB').save(cikti, optimize=True)
            yuzeyler.append((yol, cikti, 'surface'))
        biten += yuzeyler
        print(f'surface: {len(yuzeyler)} döşeme düzeltildi', flush=True)
        if not biten: return print('kenarlar zaten bitişik')

        yollar = Yol(ince)
        def yolda(t): yollar.oku(*t, *glb_oku(acik(t[0])))
        list(is_.map(yolda, [(yol, m) for yol, m, r in karolar(kok / 'roads' / 'tileset.json', HER_YER) if not r or ince.degisir(r)]))
        print('yolun araziden yüksekliği, sınıfıyla:', {int(k): round(v, 2) for k, v in yollar.kur().items()}, flush=True)

        for k in NOKTALAR:
            sayi = 0
            for yol in (kok / k).rglob('13/*.bin'):
                yeni = noktalar(yol, yollar if k in YOLA_BAGLI else ince)
                if yeni is None: continue
                cikti = gecici / f'{k}_{yol.name}'
                cikti.write_bytes(yeni)
                biten.append((yol, cikti, k))
                sayi += 1
            print(f'{k}: {sayi} nokta dosyası kaydırıldı', flush=True)

        binalar = Binalar(ince)
        for k in ('buildings_opt', 'prefabs_opt'):
            for yol, m, r in karolar(kok / k / 'tileset.json', HER_YER):
                if (r and not ince.degisir(r)) or yol.relative_to(kok).parts[1] not in ('11', 'ek'): continue     # ötekiler uzak kademelerdir
                j, b = glb_oku(acik(yol))
                for n in j['nodes']:
                    if 'mesh' not in n: continue
                    t = m @ YUKARI @ matris(n)
                    for q in j['meshes'][n['mesh']]['primitives']:
                        p = dizi(j, b, q['attributes']['POSITION']).astype(float)
                        x, y = karo_yeri(p @ t[:3, :3].T + t[:3, 3], ince.z)
                        if np.abs(ince.kayma(x, y)).max(initial=0) >= EN_AZ: binalar.ekle(dizi(j, b, q['indices']).astype(int), p, x, y, k == 'prefabs_opt')
        binalar.kur()
        print(f'{len(binalar.iz)} bina izi', flush=True)

        def kaydir(is_kaydi):
            katman, yol, m = is_kaydi
            dosya = acik(yol)
            j, b = glb_oku(dosya)
            if 'nodes' not in j: return None
            en_cok, gorulen = 0.0, set()

            def gez(i, ust):
                nonlocal en_cok
                n = j['nodes'][i]
                yerel = ust @ matris(n)
                if 'mesh' in n:
                    ornek = n.get('extensions', {}).get('EXT_mesh_gpu_instancing')
                    for sira, ucgen in ([(ornek['attributes']['TRANSLATION'], None)] if ornek else [(p['attributes']['POSITION'], p['indices']) for p in j['meshes'][n['mesh']]['primitives']]):
                        if sira in gorulen: continue
                        gorulen.add(sira)
                        p = dizi(j, b, sira)
                        t = m @ YUKARI @ yerel
                        dunya = p.astype(float) @ t[:3, :3].T + t[:3, 3]
                        x, y = karo_yeri(dunya, ince.z)
                        if katman in ('buildings_opt', 'facades', 'prefabs_opt'): kay = binalar.kayma(dizi(j, b, ucgen).astype(int), p.astype(float), x, y, katman == 'buildings_opt')
                        elif katman == 'roads': kay = yollar.dosya[yol, sira]
                        else: kay = (yollar if katman in YOLA_BAGLI else ince).kayma(x, y)
                        if np.abs(kay).max(initial=0) < EN_AZ: continue
                        en_cok = max(en_cok, float(np.abs(kay).max()))
                        yukari = dunya.mean(0) / np.array([1, 1, 1 - E2])
                        p += (np.linalg.inv(t[:3, :3]) @ (yukari / np.linalg.norm(yukari)))[None] * kay[:, None]
                for c in n.get('children', []): gez(c, yerel)
            for s in j.get('scenes', [{'nodes': range(len(j['nodes']))}])[j.get('scene', 0)]['nodes']: gez(s, np.eye(4))
            if not en_cok: dosya.unlink(); return None
            glb_yaz(dosya, j, b)
            return (*topla(yol, dosya, katman), en_cok)

        for k in KATMANLAR:
            if not (kok / k / 'tileset.json').is_file(): continue
            isler = [(k, yol, m) for yol, m, r in karolar(kok / k / 'tileset.json', HER_YER) if not r or ince.degisir(r)]
            sonuc = [s for s in is_.map(kaydir, isler) if s]
            biten += [s[:3] for s in sonuc]
            print(f'{k}: {len(isler)} karo, {len(sonuc)} kaydırıldı, en çok {max((s[3] for s in sonuc), default=0):.1f} m', flush=True)
    for yol, cikti, _ in biten:  # hepsi hazır olmadan hiçbiri değişmez: yarıda kalırsa kayma iki kez uygulanmasın
        y = yedek / yol.relative_to(kok)
        y.parent.mkdir(parents=True, exist_ok=True)
        if not y.exists(): shutil.copy2(yol, y)
    for yol, cikti, _ in biten: shutil.copyfile(cikti, yol)
    shutil.rmtree(gecici)
    if yuzeyler: yukseklik_yaz(sys.argv[1])
    print(f'{len(biten)} karo yazıldı')


if __name__ == '__main__': main()
