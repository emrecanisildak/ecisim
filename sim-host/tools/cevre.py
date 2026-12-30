# Yol levhalarının, havalimanı donanımının ve köy eşyasının yerlerini seçer; oyun modelleri bu noktalara koyar (unreal/Data/cevre.json, AISimGroundCover).
# Levha: şerit ağından (traffic) ve kaldırımlardan (walks). Yol ver yalnız önceliği olmayan kola, viraj yalnız dönen yola konur; levha karşıdan gelene bakar.
# Havalimanı: pist uçlarına göre ICAO Ek 14 aralıkları; süzülüş ve yaklaşma ışıkları modeldeki ışıkların yerine. Yollar ya da havalimanı yeniden
# kurulunca (yol.py, pist.py) yeniden çalıştırılır.
# Kullanım: python cevre.py <bölge>   (numpy, shapely, pillow ister; seçim tohumludur, her çalışmada aynıdır)
# Çıktı: dunya/tr/cevre/pts/13/<x>-<y>.bin: "TRP1", uint32 sayı; nokta: uint16 x, uint16 y (karo içinde), float32 elipsoit kotu, uint8 tür, uint8 yön
# (0..255 = 0..360, modelin ön yüzü, kuzeyden saat yönü), int16 eğim (0,01 derece).
import collections
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw

from bina_ayikla import YUKARI, dizi, glb_oku, karolar, matris
from bolge import yukseklikler
from kenar import HER_YER
from lamba import boylam_enlem

KOK = Path(__file__).resolve().parents[2]
NOKTA = np.dtype([('x', '<i4'), ('y', '<i4'), ('z', '<f4')])
KENAR = {3: 2.6, 4: 2.9, 5: 3.4, 6: 3.7, 7: 4.2, 8: 5.4}  # kaldırımsız yolda şerit ortasından levhaya (m), yol sınıfına göre
KIR = 60 / 3.6  # bu hızın üstündeki yol yerleşim dışıdır
GOMME = 0.03     # m; çimdeki temelin toprağa gömülen payı


class Duzlem:
    """Bölge merkezine göre doğu ve kuzey (m). Kısa uzaklık ve yön içindir; dönüşü tamdır."""
    def __init__(self, b0, e0):
        self.b0, self.e0 = b0, e0
        w = 1 - 0.00669437999014 * math.sin(math.radians(e0)) ** 2
        self.kx, self.ky = math.radians(1) * 6378137 / math.sqrt(w) * math.cos(math.radians(e0)), math.radians(1) * 6378137 * (1 - 0.00669437999014) / w ** 1.5

    def yer(self, b, e): return np.stack([(np.asarray(b, float) - self.b0) * self.kx, (np.asarray(e, float) - self.e0) * self.ky], -1)
    def derece(self, p): return p[..., 0] / self.kx + self.b0, p[..., 1] / self.ky + self.e0


def seritler(klasor, d):
    cikan = []
    for yol in sorted(klasor.glob('*.bin')):
        b = yol.read_bytes()
        o = 8
        for _ in range(struct.unpack_from('<I', b, 4)[0]):
            _, dugum, sinif, hiz, bayrak, _, n, s, _ = struct.unpack_from('<QQBBBBHBB', b, o)
            bag = [struct.unpack_from('<QB', b, o + 24 + 9 * i)[0] for i in range(s)]
            a = np.frombuffer(b, NOKTA, n, o + 24 + 9 * s)
            o += 24 + 9 * s + 12 * n
            cikan.append((d.yer(a['x'] * 1e-7, a['y'] * 1e-7), a['z'].astype(float), dugum, sinif, hiz * 0.25, bayrak, bag))
    return cikan


def kaldirimlar(klasor, d):
    hat, kot, yari = [], [], []
    for yol in sorted(klasor.glob('*.bin')):
        b = yol.read_bytes()
        o = 8
        for _ in range(struct.unpack_from('<I', b, 4)[0]):
            bayrak, _, h, _, n = struct.unpack_from('<BBBBH', b, o)
            a = np.frombuffer(b, NOKTA, n, o + 6)
            o += 6 + 12 * n
            if bayrak & 2 or n < 2: continue
            hat.append(d.yer(a['x'] * 1e-7, a['y'] * 1e-7)), kot.append(a['z'].astype(float)), yari.append(h * 0.05)
    return hat, kot, yari


class Hat:
    """Çizgi boyunca yer, yön ve kot."""
    def __init__(self, p, z):
        self.p, self.z = p, z
        self.s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        self.boy = self.s[-1]

    def yon(self, s):
        i = min(max(int(np.searchsorted(self.s, s)), 1), len(self.s) - 1)
        v = self.p[i] - self.p[i - 1]
        return v / max(np.hypot(*v), 1e-6)

    def yer(self, s): return np.array([np.interp(s, self.s, self.p[:, k]) for k in (0, 1)]), float(np.interp(s, self.s, self.z))


def donus(a, b): return math.degrees(math.atan2(a[1] * b[0] - a[0] * b[1], a @ b))  # saat yönü artı


def levhalar(serit, kaldirim, kod):
    """[(yer, kot, tür, ön yön)]"""
    zar = np.random.default_rng(42)
    aday = []  # yer, kot, yön, tür, şeritten uzaklık, kırsal mı
    gelen = collections.defaultdict(list)
    for i, l in enumerate(serit): gelen[l[2]].append(i)
    ustu = {n: max(serit[i][3] for i in k) for n, k in gelen.items() if n}
    for p, z, dugum, sinif, hiz, bayrak, bag in serit:
        h = Hat(p, z)
        if h.boy < 18 or sinif < 4: continue
        kir = hiz > KIR

        def koy(s, tur, yan=0.0, once=0.0):  # once: levha, yolun o kadar metre öncesinden gelene bakar
            if 1 < s < h.boy - 1:
                q, k = h.yer(s)
                aday.append((q, k, h.yon(s), kod[tur], KENAR[sinif] + yan, kir, h.yon(max(s - once, 0.5))))
        if dugum and not bayrak & 3 and ustu[dugum] > max(sinif, 4): koy(h.boy - 7, 'levha_yolver')
        if dugum and bayrak & 1 and sinif >= 6 and h.boy > 130: koy(h.boy - 80, 'levha_isiklikavsak')
        if bayrak & 2 and sinif >= 6 and h.boy > 200 and zar.random() < 0.5: koy(14, 'levha_anayol')
        if not kir:
            if sinif in (5, 6, 7) and h.boy > 90:
                k = zar.random()
                if k < 0.22: koy(16, 'levha_hiz50')
                elif k < 0.50: koy(22, 'levha_duraklamayasak')
                elif k < 0.70: koy(22, 'levha_parkyasak_cekilir')
                if dugum and zar.random() < 0.35: koy(h.boy - 14, 'levha_yayagecidi_cift')
            elif sinif == 4 and h.boy > 60:
                k = zar.random()
                if k < 0.05: koy(12, 'levha_parkyasak_cekilir')
                elif k < 0.09: koy(20, 'levha_kasis_hiz30')
                elif k < 0.115: koy(20, 'levha_otopark')
                if not dugum and not bag and h.boy < 260 and k > 0.6: koy(8, 'levha_cikmazyol')
            continue
        for s in np.arange(25 + 25 * zar.random(), h.boy - 10, 50): koy(s, 'kenar_dikmesi', -0.5)
        if sinif >= 7:
            for s in np.arange(2000 * zar.random(), h.boy, 2000): koy(s, 'kilometre', 0.4)
        for s in np.arange(700 * zar.random() + 60, h.boy - 60, 1300):
            koy(s, zar.choice(['levha_hiz90_sollamayasak', 'levha_yabanihayvan', 'levha_kayganyol', 'levha_hiz90_sollamayasak']))
        if dugum and sinif >= 5 and h.boy > 260 and len(gelen[dugum]) > 2 and ustu[dugum] <= sinif: koy(h.boy - 160, 'levha_hiz70_kavsak')
        son = -1e9
        for s in np.arange(0, h.boy - 70, 12):
            a = donus(h.yon(s + 0.5), h.yon(s + 70))
            if abs(a) < 24 or s - son < 250: continue
            son = s
            if a > 0: koy(s - 90, 'levha_sagaviraj')
            elif a < -34:
                for k in (46, 58, 70, 82): koy(s + k, 'levha_keskin_viraj_paneli', 0.8, 30)
    q, k, yon, tur = np.array([a[0] for a in aday]), np.array([a[1] for a in aday]), np.array([a[2] for a in aday]), np.array([a[3] for a in aday])
    pay, kir, on = np.array([a[4] for a in aday]), np.array([a[5] for a in aday]), np.array([a[6] for a in aday])
    sag = np.stack([yon[:, 1], -yon[:, 0]], 1)
    agac = shapely.STRtree([shapely.linestrings(l[0]) for l in serit])
    # yalnız en sağdaki şeridin levhası kalır
    ic = np.unique(agac.query(shapely.points(q + sag * 3.4), predicate='dwithin', distance=1.3)[0])
    kalir = np.ones(len(q), bool)
    kalir[ic] = False
    yer, kot = q + sag * pay[:, None], k - 0.05
    # yanında kaldırım varsa levha bordürün gerisine, kaldırımın kotuna konur
    hat, hkot, yari = kaldirim
    cizgi = [shapely.linestrings(p) for p in hat]
    ka = shapely.STRtree(cizgi)
    i, j = ka.query_nearest(shapely.points(q), max_distance=11.0, all_matches=False)
    bulunan = np.zeros(len(q), bool)
    for a, b in zip(i, j):
        s = shapely.line_locate_point(cizgi[b], shapely.points(q[a]))
        o = Hat(hat[b], hkot[b])
        n, z = o.yer(s)
        v = q[a] - n
        u = np.hypot(*v)
        if u < 1 or v @ sag[a] > -0.6 * u or yari[b] < 0.55: continue
        yer[a], kot[a], bulunan[a] = n + v / u * (yari[b] - 0.32), z, True
    kalir &= bulunan | kir  # şehirde kaldırımı olmayan sokağa levha konmaz: yeri bilinmiyor
    yakin = np.unique(agac.query(shapely.points(yer), predicate='dwithin', distance=1.75)[0])
    kalir[yakin] = False
    yer, kot, tur, on = yer[kalir], kot[kalir], tur[kalir], on[kalir]
    # birbirine 5 m'den yakın iki levhadan önceki kalır
    cift = shapely.STRtree(shapely.points(yer)).query(shapely.points(yer), predicate='dwithin', distance=5.0)
    at = set()
    for a, b in cift.T[np.argsort(cift[0], kind='stable')]:
        if a < b and a not in at: at.add(int(b))
    return [(yer[n], kot[n], tur[n], -on[n]) for n in range(len(yer)) if n not in at]


def havalimani(kok, d, bolge, kod):
    sinif, kose, kot = [], [], []
    for yol, m, _ in karolar(kok / 'airports' / 'tileset.json', HER_YER):
        if yol.stem.endswith('-far'): continue
        j, b = glb_oku(yol)
        for n in (n for n in j['nodes'] if 'mesh' in n):
            for p in j['meshes'][n['mesh']]['primitives']:
                u, i = p['attributes'], dizi(j, b, p['indices']).reshape(-1, 3)
                q = np.c_[dizi(j, b, u['POSITION']), np.ones(j['accessors'][u['POSITION']]['count'])] @ (m @ YUKARI @ matris(n)).T
                x, y, z = boylam_enlem(q[:, :3])
                kose.append(d.yer(x, y)[i]), kot.append(z[i]), sinif.append(np.round(dizi(j, b, u['TEXCOORD_1'])[i[:, 0], 0]).astype(int))
    sinif, kose, kot = np.concatenate(sinif), np.concatenate(kose), np.concatenate(kot)
    kaplama = np.isin(sinif, (0, 1, 2, 3))
    orta, okot = kose[kaplama].mean(1), kot[kaplama].mean(1)
    zemin = lambda p: float(okot[np.argmin(((orta - p) ** 2).sum(1))])  # en yakın kaplamanın kotu
    kenar = kose[kaplama].reshape(-1, 2).min(0) - 60
    en = (kose[kaplama].reshape(-1, 2).max(0) - kenar + 60).astype(int)
    maske = {}
    for ad, s in (('kaplama', (0, 1, 2, 3)), ('taksi', (2,)), ('apron', (3,)), ('bina', (10, 11, 12))):
        r = Image.new('1', tuple(en))
        c = ImageDraw.Draw(r)
        for q in kose[np.isin(sinif, s)]: c.polygon([tuple(v) for v in q - kenar], fill=1)
        maske[ad] = np.array(r)

    def var(ad, p, yaricap=0):
        x, y = np.round(np.asarray(p) - kenar).astype(int)
        if not (0 <= x < en[0] and 0 <= y < en[1]): return False
        return bool(maske[ad][max(y - yaricap, 0):y + yaricap + 1, max(x - yaricap, 0):x + yaricap + 1].any())
    cikan = []

    def koy(p, tur, on):
        """Kaplamada duran parça kaplamanın kotuna, çimdeki arazinin kendi yüzeyine oturur: çim kaplamadan 20-30 cm alçaktır."""
        b, e = d.derece(np.asarray(p, float))
        z = zemin(p) if var('kaplama', p) else float(yukseklikler([kok / 'surface' / '12'], np.array([e]), np.array([b]))[0]) - GOMME
        cikan.append((np.asarray(p, float), z, kod[tur], np.asarray(on, float)))
    with open(KOK / 'sim-host' / 'regions' / bolge / 'region.json', encoding='utf-8') as f: alanlar = json.load(f)['airports']
    isik = kose[sinif == 25].mean(1)
    for a in alanlar:
        pist = [[d.yer(u['longitude'], u['latitude']) for u in r['ends']] + [r['width_m']] for r in a['runways']]
        pist.sort(key=lambda r: r[0][0])
        yaklasma = kose[np.isin(sinif, (20,))].mean(1)
        for sira, (bas, son, pen) in enumerate(pist):
            for uc, (esik, u) in enumerate(((bas, (son - bas) / np.hypot(*(son - bas))), (son, (bas - son) / np.hypot(*(son - bas))))):
                sol = np.array([-u[1], u[0]])
                dis = sol if (sira == 0) == (uc == 0) else -sol  # pistlerin dışa bakan yanı
                yan = [q for q in isik if 200 < (q - esik) @ u < 420 and 0 < (q - esik) @ sol < 90]
                for k in sorted({round(float((q - esik) @ sol)) // 6 for q in yan}):
                    koy(np.mean([q for q in yan if round(float((q - esik) @ sol)) // 6 == k], 0), 'papi', -u)
                koy(esik + u * 420 + dis * 95, 'ruzgar_tulumu', u)
                s = np.array([(q - esik) @ u for q in yaklasma]), np.array([(q - esik) @ sol for q in yaklasma])
                for k in np.unique(np.round(s[0][(s[0] < -45) & (np.abs(s[1]) < 3)] / 30)):
                    if not var('kaplama', esik + u * k * 30, 3): koy(esik + u * k * 30, 'yaklasma', -u)
                if sira == len(pist) - 1 and uc == 0:  # aletli yaklaşma ana pistin güney ucuna
                    koy(son + u * 330, 'lokalizer', -u)
                    koy(esik + u * 310 + dis * 95, 'suzulus_diregi', -u)
                # bekleme yerindeki tabela: taksi yolunun piste girdiği her yer, taksi yönünden bakınca solda
                for y in (1, -1):
                    n, acik = sol * y, False
                    if uc: continue
                    for t in np.arange(10, np.hypot(*(son - bas)) - 10, 2.0):
                        dolu = var('taksi', esik + u * t + n * (pen / 2 + 38))
                        if dolu and not acik: acik, ilk = True, t
                        elif acik and not dolu:
                            acik = False
                            if t - ilk > 90: continue
                            k = ilk - 9 if y > 0 else t + 9
                            p = esik + u * k + n * (pen / 2 + 52)
                            if not var('kaplama', p, 2): koy(p, 'taksi_tabelasi', n)
        orta_nokta, u = (pist[0][0] + pist[0][1]) / 2, (pist[0][1] - pist[0][0]) / np.hypot(*(pist[0][1] - pist[0][0]))
        sol = np.array([-u[1], u[0]])
        koy(orta_nokta + u * 260 + sol * 700, 'radar', u)
        koy(orta_nokta + u * 40 + (pist[-1][0] - pist[0][0]) * 0.5, 'meteoroloji', u)
        koy(d.yer(32.56439971923828, 37.996700286865234) if a['id'] == 'LTAN' else orta_nokta + u * 2300, 'vor', u)
    # apron: en çok kaplama olan yerlerin bina tarafındaki kenarı; araçlar kenara yan yana dizilir
    zar = np.random.default_rng(7)
    r = maske['apron']
    icte = shapely.STRtree(shapely.polygons(np.concatenate([kose[sinif == 3], kose[sinif == 3][:, :1]], 1)))
    parca = shapely.union_all(shapely.buffer(icte.geometries, 0.2))
    for apron in sorted(getattr(parca, 'geoms', [parca]), key=lambda g: -g.area):
        if apron.area < 6000: continue
        serit = apron.buffer(-7)
        for c in getattr(serit, 'geoms', [serit]):
            if c.is_empty: continue
            h = Hat(np.array(c.exterior.coords), np.zeros(len(c.exterior.coords)))
            bas = zar.uniform(10, 60)
            while bas < h.boy - 40:
                s = bas
                q, _ = h.yer(s)
                v = h.yon(s)
                disari = np.array([v[1], -v[0]]) if shapely.is_ccw(c.exterior) else np.array([-v[1], v[0]])
                takim = [('gpu', 5), ('cekme_cubugu', 6), ('koniler', 4)] if zar.random() < 0.5 else [('bagaj', 4.4), ('bagaj', 4.4), ('bagaj', 5), ('bant', 10), ('gpu', 5)] if zar.random() < 0.6 else [('uld', 4), ('uld', 4), ('kargo', 11), ('koniler', 4)]
                for tur, bosluk in takim:
                    q, _ = h.yer(s)
                    # taksi yolunun ağzına ve binanın dibine konmaz
                    if s < h.boy - 5 and not var('taksi', q + disari * 14, 9) and not var('bina', q, 5) and not var('taksi', q, 4):
                        koy(q, tur, -disari if tur != 'bagaj' else v)
                    s += bosluk
                bas = s + zar.uniform(60, 190)
    return cikan


def yaz(klasor, noktalar, d):
    karo = collections.defaultdict(bytearray)
    for p, z, tur, on in noktalar:
        b, e = d.derece(p)
        x, y = (b + 180) / 360 * 8192, (1 - math.asinh(math.tan(math.radians(e))) / math.pi) / 2 * 8192
        yon = math.degrees(math.atan2(on[0], on[1])) % 360
        karo[int(x), int(y)] += struct.pack('<HHfBBh', int(round((x - int(x)) * 65535)), int(round((y - int(y)) * 65535)), z, int(tur), int(round(yon / 360 * 256)) % 256, 0)
    klasor.mkdir(parents=True, exist_ok=True)
    for eski in klasor.glob('*.bin'): eski.unlink()  # bu aracın önceki çıktısı
    for (x, y), v in karo.items(): (klasor / f'{x}-{y}.bin').write_bytes(b'TRP1' + struct.pack('<I', len(v) // 12) + v)
    return len(karo)


def main():
    if len(sys.argv) != 2: sys.exit('Kullanım: python cevre.py <bölge>')
    bolge = sys.argv[1]
    kok = KOK / 'sim-host' / 'regions' / bolge / 'dunya' / 'tr'
    with open(KOK / 'unreal' / 'Data' / 'cevre.json', encoding='utf-8') as f: modeller = json.load(f)['modeller']
    kod = {a['ad']: a['kod'] for a in modeller if a['yer'] == 'cevre'}
    with open(KOK / 'sim-host' / 'regions' / bolge / 'region.json', encoding='utf-8') as f: o = json.load(f)['origin']
    d = Duzlem(o['longitude'], o['latitude'])
    noktalar = levhalar(seritler(kok / 'traffic' / '13', d), kaldirimlar(kok / 'walks' / '13', d), kod)
    alan = havalimani(kok, d, bolge, kod)
    n = yaz(kok / 'cevre' / 'pts' / '13', noktalar + alan, d)
    ad = {v: k for k, v in kod.items()}
    print(f'{n} karo, {len(noktalar)} levha, {len(alan)} havalimanı parçası')
    print({ad[k]: v for k, v in sorted(collections.Counter(int(p[2]) for p in noktalar + alan).items())})
    return noktalar, alan, d


if __name__ == '__main__': main()
