# Yol karolarına sokak ayrıntısı ekler. Dünya projesinin yol üreticisi yalnız dünya metresi (UV0) ve yüzey sınıfı (UV1) yazar; burada
# üretici karoyu yazmadan hemen önce her üçgene yolunun kendi ölçüsü eklenir (UV2: asfaltta sağ kenardan şerit sayısı, ötekilerde asfalt kenarından metre; yol boyunca metre). Yol malzemesi
# (unreal/Araclar/yol_malzemesi.py) bordür derzini, yol yönünde döşenmiş parkeyi, tekerlek izini ve yağmur oluğunu bununla çizer.
# Rögar kapağı, ızgara, şerit oku, geçit önü sarı plakası ve otopark çizgisi ayrı üçgenlerdir. yol.py çağırır.
#
# UV1.x = sınıf + 0,4 * kavşaktan uzaklık payı (yalnız asfalt), UV1.y = üreticinin çeşidi + 2 * bayrak:
#   asfalt: şerit sayısı + 16 sağda bordür + 32 solda bordür | kaldırım: 1 = kılavuz çizgili ana kaldırım | omuz: genişlik (dm)
#   bordür: çeşit yerine en yakın kavşağa uzaklık / 20 m (0..1), bayrak 1 = ana yol
import json
import struct
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString

ASFALT, BETON, PARKE, KALDIRIM, BORDUR, BOYA, OTOPARK, OMUZ = 0, 1, 2, 3, 6, 9, 13, 20
KAPAK, IZGARA, KILAVUZ, OLUK = 21, 22, 23, 24
TEKRAR = 64.0           # m; yol boyunca ölçü bu adımla başa sarılır, malzemedeki bütün boylar bunu böler
UZATMA = 60.0           # m; yol çizgisi uçlarından bu kadar uzatılıp ölçülür, bölünmüş yolda ölçü kopmaz
USTTE = 0.018           # m; ayrıntı yüzeyin bu kadar üstünde durur (karonun köşeleri ~1 cm adıma yuvarlanıyor)
OK_USTTE = 0.025
IZGARA_USTTE = 0.032    # m; oluğun da üstünde
OLUK_ENI = 0.30          # m


def uzat(cizgi):
    c = shapely.get_coordinates(cizgi)
    bas, son = c[0] - c[1], c[-1] - c[-2]
    return LineString(np.vstack([c[0] + bas / max(np.hypot(*bas), 1e-9) * UZATMA, c, c[-1] + son / max(np.hypot(*son), 1e-9) * UZATMA]))


class Yollar:
    """Karonun taşıt yolları: noktanın yolu, yolun soluna doğru uzaklığı ve yol boyunca yeri."""
    def __init__(self, motor):
        self.cizgi = np.array([m[0] for m in motor], object)
        self.uzun = np.array([uzat(m[0]) for m in motor], object)
        self.en = np.array([m[1]['width'] for m in motor])
        self.sira = np.array([m[1]['rank'] for m in motor])
        self.serit = np.array([m[1]['lanes'] or (2 if m[1]['width'] >= 5.2 and not m[1]['oneway'] else 1) for m in motor])
        self.agac = shapely.STRtree(self.cizgi)

    def bul(self, q, uzak, puan):
        """Her noktaya puanı en küçük yol; yoksa -1. puan(uzaklık, yarı en)"""
        i, j = self.agac.query(shapely.points(q), predicate='dwithin', distance=uzak)
        p = puan(shapely.distance(shapely.points(q[i]), self.cizgi[j]), self.en[j] / 2)
        s = np.lexsort((p, i))
        i, ilk = np.unique(i[s], return_index=True)
        yol, deger = np.full(len(q), -1), np.full(len(q), np.inf)
        yol[i], deger[i] = j[s][ilk], p[s][ilk]
        return yol, deger

    def olc(self, q, yol):
        """(sola doğru uzaklık, yol boyunca yer)"""
        c, n = self.uzun[yol], shapely.points(q)
        s = shapely.line_locate_point(c, n)
        ayak = shapely.get_coordinates(shapely.line_interpolate_point(c, s))
        d = self.yon(yol, s)
        v = q - ayak
        return np.copysign(np.hypot(v[:, 0], v[:, 1]), d[:, 0] * v[:, 1] - d[:, 1] * v[:, 0]), s

    def yon(self, yol, s):
        c = self.uzun[yol]
        a, b = (shapely.get_coordinates(shapely.line_interpolate_point(c, np.maximum(s + k, 0))) for k in (-0.5, 0.5))
        return (b - a) / np.maximum(np.linalg.norm(b - a, axis=1, keepdims=True), 1e-9)

    def yer(self, yol, s, sola):
        """Yolun s metresinde, sola doğru kaydırılmış nokta ve yolun yönü (s uzatılmamış çizgide)."""
        yol, s = np.broadcast_arrays(yol, s)
        s = s + UZATMA
        d = self.yon(yol, s)
        return shapely.get_coordinates(shapely.line_interpolate_point(self.uzun[yol], s)) + np.stack([-d[:, 1], d[:, 0]], 1) * np.reshape(sola, (-1, 1)), d


class Yuzey:
    """Yukarı bakan üçgenlerin üstündeki yükseklik; üçgen yoksa NaN."""
    def __init__(self, ucgen):
        self.u = ucgen
        self.agac = shapely.STRtree(shapely.polygons(ucgen[:, :, :2])) if len(ucgen) else None

    def __call__(self, q):
        z = np.full(len(q), np.nan)
        if self.agac is None or not len(q): return z
        i, j = self.agac.query(shapely.points(q), predicate='intersects')
        a, b, c = self.u[j].transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        iyi = np.abs(n[:, 2]) > np.maximum(0.7 * np.linalg.norm(n, axis=1), 1e-9)     # kıymık üçgen yüksekliği saptırır
        i, a, n = i[iyi], a[iyi], n[iyi]
        z[i] = a[:, 2] - (n[:, 0] * (q[i, 0] - a[:, 0]) + n[:, 1] * (q[i, 1] - a[:, 1])) / n[:, 2]
        return z


class Parca:
    """Eklenen üçgenler."""
    def __init__(self): self.p, self.uv, self.uv1 = [], [], []

    def dortgen(self, yuzey, orta, yon, boy, en, sinif, cesit, olcu=False, ust=USTTE):
        """Yüzeye oturan dikdörtgenler; köşelerinden biri yüzeyin dışında kalan atılır. UV0 = parça içi -1..1 ya da metre."""
        if not len(orta): return 0
        kose = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
        sol = np.stack([-yon[:, 1], yon[:, 0]], 1)
        boy, en = (np.broadcast_to(np.asarray(v, float), len(orta)) for v in (boy, en))
        q = orta[:, None] + yon[:, None] * (kose[:, 0] * boy[:, None] / 2)[..., None] + sol[:, None] * (kose[:, 1] * en[:, None] / 2)[..., None]
        z = yuzey(q.reshape(-1, 2)).reshape(-1, 4)
        var = np.isfinite(z).all(1) & (np.ptp(z, axis=1) < 0.5)
        q, z = q[var], z[var] + ust
        uv = np.broadcast_to(kose, (len(q), 4, 2)) * (np.stack([boy, en], 1)[var][:, None] / 2 if olcu else 1.0)
        self.ekle(q, z, uv, sinif, np.broadcast_to(np.asarray(cesit, float), len(orta))[var])
        return len(q)

    def ekle(self, q, z, uv, sinif, cesit):
        """Dörtgenler: köşeler (n, 4, 2), yükseklik (n, 4), uv (n, 4, 2 ya da 4)."""
        sira = [0, 1, 2, 0, 2, 3]
        self.p.append(np.concatenate([q, z[..., None]], 2)[:, sira].reshape(-1, 3))
        self.uv.append(uv[:, sira].reshape(-1, uv.shape[2]))
        self.uv1.append(np.repeat(np.stack([np.full(len(q), float(sinif)), cesit], 1), 6, axis=0))

    def ucgen(self, yuzey, q, uv, sinif, cesit, ust):
        """Hazır üçgenler (n, 3, 2), uv dünya metresi."""
        z = yuzey(q.reshape(-1, 2)).reshape(-1, 3)
        var = np.isfinite(z).all(1)
        self.p.append(np.concatenate([q[var], z[var][..., None] + ust], 2).reshape(-1, 3))
        self.uv.append(uv[var].reshape(-1, 2))
        self.uv1.append(np.tile([float(sinif), float(cesit)], (int(var.sum()) * 3, 1)))


def ok_bicimi(tur):
    """Şerit okunun üçgenleri, (ileri, sola) metre. tur: 0 düz, 1 sola, 2 düz ve sağa"""
    def kutu(x0, x1, y0, y1): return [[(x0, y0), (x1, y0), (x1, y1)], [(x0, y0), (x1, y1), (x0, y1)]]
    if tur == 1:
        return kutu(-2.5, 1.2, -0.08, 0.08) + kutu(1.04, 1.2, 0.08, 0.55) + [[(0.72, 0.55), (1.52, 0.55), (1.12, 1.15)]]
    u = kutu(-2.5, 1.3, -0.08, 0.08) + [[(1.3, -0.3), (2.5, 0.0), (1.3, 0.3)]]
    if tur == 2: u += kutu(-0.4, -0.24, -0.55, -0.08) + [[(-0.72, -0.55), (-0.32, -1.15), (0.08, -0.55)]]
    return u


def kavsak_girisleri(yollar, kavsak, k):
    """k yolunda, kavşak dairesine girilen yerler: (s, +1 artan yönde gelen | -1 azalan yönde gelen)"""
    boy = yollar.cizgi[k].length
    s = np.arange(0.0, boy, 1.0)
    if len(s) < 3: return []
    i, _ = kavsak.query(shapely.line_interpolate_point(yollar.cizgi[k], s), predicate='intersects')
    ic = np.zeros(len(s) + 2, bool)
    ic[i + 1] = True
    d = np.diff(ic.astype(int))
    return [(s[min(a, len(s) - 1)], 1) for a in np.where(d[1:-1] == 1)[0] + 1] + [(s[a], -1) for a in np.where(d[1:-1] == -1)[0]]


def donat(diziler, k, sinir, ozel):
    """Üreticinin üçgen dizilerine (P, N, UV, UV1) yol ölçüsünü ve ayrıntı üçgenlerini ekler; UV dört sütunlu döner."""
    P, N, UV, UV1 = diziler
    x, y, clon, clat, mx, my = k
    motor, rnodes, node_ways, kavsak, kent = (ozel[a] for a in ('motor', 'rnodes', 'node_ways', 'jtree', 'urban'))
    uc, sinif = P.reshape(-1, 3, 3), np.rint(UV1[::3, 0]).astype(int)
    orta, yukari = uc[:, :, :2].mean(1), N[::3, 2] > 0.5
    ek, uv1 = np.zeros((len(P), 2)), UV1.astype(float).copy()
    if not motor: return P, N, np.hstack([UV, ek]), uv1
    yollar = Yollar(motor)
    rng = np.random.default_rng([x, y])

    def yaz(sec, yol, enine):
        """Seçili üçgenlerin köşelerine (enine(uzaklık, yol), yol boyunca) yazar."""
        kose = (np.where(sec)[0][:, None] * 3 + np.arange(3)).ravel()
        yv = np.repeat(yol[sec], 3)
        sola, s = yollar.olc(P[kose, :2], yv)
        s -= np.repeat(np.floor(s.reshape(-1, 3).min(1) / TEKRAR) * TEKRAR, 3)
        ek[kose] = np.stack([enine(sola, yv), s], 1)
        return kose, sola

    # Bordürün yeri: yolun hangi yanında bordür var, ızgara nereye konur.
    dik = np.where((sinif == BORDUR) & ~yukari)[0]
    kenar = shapely.STRtree(shapely.linestrings(uc[dik][:, :2, :2])) if len(dik) else None

    def bordurlu(q, uzak):
        var = np.zeros(len(q), bool)
        if kenar is not None: var[kenar.query(shapely.points(q), predicate='dwithin', distance=uzak)[0]] = True
        return var

    # Asfalt
    yol, puan = yollar.bul(orta, 22.0, lambda d, w: d - w)
    a = np.isin(sinif, (ASFALT, BETON)) & yukari & (puan < 0.3)
    kose, _ = yaz(a, yol, lambda sola, j: (sola / yollar.en[j] + 0.5) * yollar.serit[j])
    ya = yol[a]
    sola, s = yollar.olc(orta[a], ya)
    yon = yollar.yon(ya, s)
    ayak = orta[a] - np.stack([-yon[:, 1], yon[:, 0]], 1) * sola[:, None]
    # Üçgenin üç köşesinin de karşısında bordür varsa: yan yolun ağzında yoktur.
    ks, kj = yollar.olc(P[kose, :2], np.repeat(ya, 3))[1], np.repeat(ya, 3)
    ky = yollar.yon(kj, ks)
    kq = P[kose, :2] - np.stack([-ky[:, 1], ky[:, 0]], 1) * yollar.olc(P[kose, :2], kj)[0][:, None]
    yan = [bordurlu(ayak + np.stack([-yon[:, 1], yon[:, 0]], 1) * (i * (yollar.en[ya] / 2 + 0.1))[:, None], 1.0)
           & bordurlu(kq + np.stack([-ky[:, 1], ky[:, 0]], 1) * (i * (yollar.en[kj] / 2 + 0.1))[:, None], 1.0).reshape(-1, 3).all(1) for i in (-1, 1)]
    uv1[kose, 1] += 2 * np.repeat(yollar.serit[ya] + 16 * yan[0] + 32 * yan[1], 3)
    if kavsak is not None:
        n = shapely.points(P[kose, :2])
        _, u = kavsak.query_nearest(n, return_distance=True, all_matches=False)
        pay = np.clip(u / 9.0, 0, 1)
    else: pay = 1.0
    uv1[kose, 0] += 0.4 * pay * (np.repeat(sinif[a], 3) == ASFALT)

    # Kaldırım: yola yakınsa yol yönünde, değilse dünya yönünde döşenir.
    a = (sinif == KALDIRIM) & yukari
    ek[np.repeat(a, 3)] = UV[np.repeat(a, 3)]
    yol, puan = yollar.bul(orta, 26.0, lambda d, w: np.abs(d - w))
    a &= puan < 5.0
    kose, _ = yaz(a, yol, lambda sola, j: np.abs(sola) - yollar.en[j] / 2)
    genis = np.array([max(m[1].get('sides', (0, 0))) for m in motor])
    uv1[kose, 1] += 2 * np.repeat((yollar.sira[yol[a]] >= 6) & (genis[yol[a]] >= 2.4), 3)

    # Bordür: dik yüzünde de üstünde de yol boyunca ölçü aynıdır, derz köşeden dönerken kırılmaz.
    a = (sinif == BORDUR) & (puan < 4.0)
    kose, _ = yaz(a, yol, lambda sola, j: np.abs(sola) - yollar.en[j] / 2)
    if kavsak is not None:
        _, u = kavsak.query_nearest(shapely.points(P[kose, :2]), return_distance=True, all_matches=False)
        uv1[kose, 1] = np.clip(u / 20.0, 0, 1) + 2 * np.repeat(yollar.sira[yol[a]] >= 6, 3)

    ana_bordur = np.zeros(len(uc), bool)
    ana_bordur[a] = yollar.sira[yol[a]] >= 5

    # Omuz
    a = (sinif == OMUZ) & yukari & (puan < 4.0)
    kose, _ = yaz(a, yol, lambda sola, j: np.abs(sola) - yollar.en[j] / 2)
    omuz = np.array([ozel['omuz'].get(m[1]['hw'], 0.8) for m in motor])
    uv1[kose, 1] += 2 * np.repeat(np.rint(omuz[yol[a]] * 10), 3)

    # ---- eklenen parçalar
    asfalt, ust_kal = Yuzey(uc[np.isin(sinif, (ASFALT, BETON)) & yukari]), Yuzey(uc[(sinif == KALDIRIM) & yukari])
    parca, sayi = Parca(), {}
    w0, s0, e0, n0 = sinir

    def icinde(q): return (q[:, 0] > (w0 - clon) * mx) & (q[:, 0] < (e0 - clon) * mx) & (q[:, 1] > (s0 - clat) * my) & (q[:, 1] < (n0 - clat) * my)

    # Ana yolda bordürün dibindeki beton yağmur oluğu: bordür nereye dönerse oluk da oraya döner, bordürün bittiği yerde biter.
    o = dik[ana_bordur[dik]]
    if len(o) and asfalt.agac is not None:
        t, e = uc[o][:, :, :2], ek.reshape(-1, 3, 2)[o]
        cift = np.array([[0, 1], [1, 2], [2, 0]])
        uz = np.linalg.norm(t[:, cift[:, 0]] - t[:, cift[:, 1]], axis=2)
        sec, r = cift[uz.argmax(1)], np.arange(len(o))
        A, B, sa, sb = t[r, sec[:, 0]], t[r, sec[:, 1]], e[r, sec[:, 0], 1], e[r, sec[:, 1], 1]
        ters_ = (A[:, 0] > B[:, 0]) | ((A[:, 0] == B[:, 0]) & (A[:, 1] > B[:, 1]))
        A[ters_], B[ters_] = B[ters_].copy(), A[ters_].copy()
        sa[ters_], sb[ters_] = sb[ters_].copy(), sa[ters_].copy()
        _, ilk = np.unique(np.round(np.hstack([A, B]) / 0.03).astype(int), axis=0, return_index=True)
        ilk = ilk[(uz.max(1)[ilk] > 0.08) & icinde((A[ilk] + B[ilk]) / 2)]
        A, B, sa, sb = A[ilk], B[ilk], sa[ilk], sb[ilk]
        d = (B - A) / np.linalg.norm(B - A, axis=1, keepdims=True)
        dis = np.stack([-d[:, 1], d[:, 0]], 1)
        for i in (1, -1):                              # asfalt bordürün hangi yanındaysa
            m = np.isfinite(asfalt((A + B) / 2 + i * dis * 0.12))
            a_, b_, y_ = A[m] - d[m] * 0.01, B[m] + d[m] * 0.01, i * dis[m] * OLUK_ENI
            q = np.stack([a_, b_, b_ + y_, a_ + y_], 1)
            # Bordürün tam dibi asfaltın kenarıdır, yükseklik 5 cm içeriden ve uçlardan biraz içeriden okunur.
            ic_ = np.stack([a_ + d[m] * 0.03 + y_ / 6, b_ - d[m] * 0.03 + y_ / 6, b_ - d[m] * 0.03 + y_, a_ + d[m] * 0.03 + y_], 1)
            z = asfalt(ic_.reshape(-1, 2)).reshape(-1, 4)
            z = np.where(np.isfinite(z), z, z[:, [3, 2, 1, 0]])              # bir kenarı yoksa karşısındaki
            z[:, :2] = np.clip(z[:, :2], z[:, [3, 2]] - 0.03, z[:, [3, 2]] + 0.03)
            var = np.isfinite(z).all(1) & (np.abs(z[:, 3] - z[:, 2]) < 0.04 + 0.12 * np.linalg.norm(b_ - a_, axis=1))
            q, z = q[var], z[var]
            x_, s_ = np.broadcast_to([0.0, 0.0, OLUK_ENI, OLUK_ENI], (len(q), 4)), np.stack([sa[m], sb[m], sb[m], sa[m]], 1)[var]
            u_ = q - np.floor(q.min(1, keepdims=True) / 420.0) * 420.0
            parca.ekle(q, z + 0.016, np.concatenate([u_, x_[..., None], s_[..., None]], 2), OLUK, np.zeros(len(q)))
            sayi['oluk'] = sayi.get('oluk', 0) + len(q)

    kapak, izgara = [], []
    for j, (cizgi, bilgi, ll) in enumerate(motor):
        o = ll[len(ll) // 2]
        if bilgi['rank'] < 3 or bilgi['cls'] not in (ASFALT, BETON) or not kent(o[0], o[1]): continue
        boy, en, serit = cizgi.length, yollar.en[j], yollar.serit[j]
        s = np.arange(rng.uniform(4, 30), boy - 1, 38.0)
        if len(s):
            s = s + rng.uniform(-7, 7, len(s))
            se = (rng.integers(0, serit, len(s)) + 0.5) / serit * en - en / 2 + rng.uniform(-0.45, 0.45, len(s))
            tur = (rng.random(len(s)) < 0.32).astype(float)
            kapak.append(np.stack([np.full(len(s), j), np.clip(s, 0, boy), se, tur], 1))
        for i in (-1, 1):
            s = np.arange(rng.uniform(5, 25), boy - 1, 27.0)
            izgara.append(np.stack([np.full(len(s), j), s, np.full(len(s), i * (en / 2 - 0.27))], 1))
    if kapak:
        v = np.concatenate(kapak)
        q, d = yollar.yer(v[:, 0].astype(int), v[:, 1], v[:, 2])
        d = d + rng.normal(0, 0.06, d.shape)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        m = icinde(q)
        olcu = np.where(v[:, 3] > 0, 0.42, 1.05)[m]
        sayi['kapak'] = parca.dortgen(asfalt, q[m], d[m], olcu, olcu, KAPAK, (v[:, 3] + rng.random(len(v)) * 0.9)[m])
    if izgara:
        v = np.concatenate(izgara)
        q, d = yollar.yer(v[:, 0].astype(int), v[:, 1], v[:, 2])
        m = icinde(q)
        m[m] = bordurlu(q[m], 0.42)
        sayi['ızgara'] = parca.dortgen(asfalt, q[m], d[m], 0.68, 0.46, IZGARA, rng.random(int(m.sum())), ust=IZGARA_USTTE)

    # Geçit önündeki sarı kabartmalı plaka
    gecit = [(xy, node_ways[tuple(ll)][0]) for xy, t, ll in rnodes if (t.get('highway') == 'crossing' or 'crossing' in t) and t.get('crossing') != 'no' and node_ways.get(tuple(ll))]
    if gecit:
        q, j = np.array([g[0] for g in gecit]), np.array([g[1] for g in gecit])
        _, s = yollar.olc(q, j)
        sayi['plaka'] = 0
        for i in (-1, 1):
            o, d = yollar.yer(j, s - UZATMA, i * (yollar.en[j] / 2 + 0.22 + 0.33))
            m = icinde(o)
            sayi['plaka'] += parca.dortgen(ust_kal, o[m], d[m], 2.4, 0.6, KILAVUZ, 0.0, olcu=True)

    # Kavşağa yaklaşan çok şeritli yolda oklar
    if kavsak is not None:
        gx = shapely.STRtree(shapely.points([g[0] for g in gecit])) if gecit else None
        bicim = {t: np.array(ok_bicimi(t)) for t in (0, 1, 2)}
        sayi['ok'] = 0
        for j, (cizgi, bilgi, ll) in enumerate(motor):
            n, tek = bilgi['lanes'] or 0, bilgi['oneway']
            serit = n if tek else n // 2
            if bilgi['rank'] < 5 or serit < 2 or bilgi['hw'].endswith('_link') or bilgi['cls'] not in (ASFALT, BETON) or cizgi.length < 30: continue
            for s, isaret in kavsak_girisleri(yollar, kavsak, j):
                if tek and isaret < 0: continue
                for geri in (6.0, 13.0, 20.0):
                    yer = s - isaret * geri
                    if gx is None or not len(gx.query(cizgi.interpolate(yer), predicate='dwithin', distance=6.5)): break
                if not 3 < yer < cizgi.length - 3: continue
                for m in range(serit):                      # 0 = en soldaki şerit
                    sola = isaret * ((n / 2 - m - 0.5) if tek else -(m + 0.5)) * bilgi['lw']
                    q, d = yollar.yer(np.array([j]), np.array([yer]), np.array([sola]))
                    if not icinde(q)[0]: continue
                    d = d[0] * isaret
                    b = bicim[1 if m == 0 else 2 if m == serit - 1 else 0]
                    u = q[0] + b[..., :1] * d + b[..., 1:] * np.array([-d[1], d[0]])
                    parca.ucgen(asfalt, u, u % 420.0, BOYA, 0.0, OK_USTTE)
                    sayi['ok'] += 1

    # Otoparkta araçların durduğu yerin iki yan çizgisi
    oto = Yuzey(uc[(sinif == OTOPARK) & yukari])
    if oto.agac is not None and ozel.get('park'):
        c, d = araclar(ozel['park'], x, y, clon, clat, mx, my)
        m = np.isfinite(oto(c))
        c, d = c[m], d[m]
        if len(c):
            sol = np.stack([-d[:, 1], d[:, 0]], 1)
            q, d = np.concatenate([c + sol * 1.25, c - sol * 1.25]), np.concatenate([d, d])
            _, ilk = np.unique(np.round(q / 0.8).astype(int), axis=0, return_index=True)
            sayi['park çizgisi'] = parca.dortgen(oto, q[ilk], d[ilk], 4.8, 0.10, BOYA, 0.0, olcu=True, ust=OK_USTTE)

    p = np.concatenate(parca.p) if parca.p else np.zeros((0, 3))
    u = p.reshape(-1, 3, 3)
    ters = (u[:, 1, 0] - u[:, 0, 0]) * (u[:, 2, 1] - u[:, 0, 1]) - (u[:, 1, 1] - u[:, 0, 1]) * (u[:, 2, 0] - u[:, 0, 0]) < 0
    sira = (np.arange(len(u))[:, None] * 3 + np.where(ters[:, None], [0, 2, 1], [0, 1, 2])).ravel()
    print(f'  {x}-{y}: ' + ', '.join(f'{v} {a}' for a, v in sayi.items()), flush=True)
    if not len(p): return P, N, np.hstack([UV, ek]), uv1
    n = np.cross(u[:, 1] - u[:, 0], u[:, 2] - u[:, 0])
    n *= (np.sign(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-9))[:, None]
    puv = np.concatenate([v if v.shape[1] == 4 else np.hstack([v, np.zeros_like(v)]) for v in parca.uv])[sira]
    return (np.concatenate([P, p[sira]]), np.concatenate([N, np.repeat(n, 3, axis=0)]),
            np.concatenate([np.hstack([UV, ek]), puv]), np.concatenate([uv1, np.concatenate(parca.uv1)[sira]]))


def araclar(klasor, x, y, clon, clat, mx, my):
    """z11 karosundaki park etmiş araçların yeri ve yönü."""
    yer, yon = [np.zeros((0, 2))], [np.zeros((0, 2))]
    for i in range(16):
        kx, ky = x * 4 + i % 4, y * 4 + i // 4
        f = Path(klasor) / 'pts' / '13' / f'{kx}-{ky}.bin'
        if not f.is_file(): continue
        v = f.read_bytes()
        k = np.frombuffer(v, np.dtype([('x', '<u2'), ('y', '<u2'), ('h', '<f4'), ('tur', 'u1'), ('yon', 'u1'), ('egim', '<i2')]), struct.unpack_from('<I', v, 4)[0], 8)
        lon = (kx + k['x'] / 65535) / 8192 * 360 - 180
        lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (ky + k['y'] / 65535) / 8192))))
        b = np.radians(k['yon'] / 256 * 360)
        yer.append(np.stack([(lon - clon) * mx, (lat - clat) * my], 1))
        yon.append(np.stack([np.sin(b), np.cos(b)], 1))
    return np.concatenate(yer), np.concatenate(yon)


def ucuncu_uv(yol, uv2):
    """Hazır GLB'ye üçüncü UV takımını ekler; doku göstermeyen takımı Unreal eklentisi okumadığı için ışıma dokusu ona bağlanır."""
    v = Path(yol).read_bytes()
    n = struct.unpack_from('<I', v, 12)[0]
    j, b = json.loads(v[20:20 + n]), bytearray(v[28 + n:])
    b.extend(b'\0' * (-len(b) % 4))
    veri = np.ascontiguousarray(uv2, '<f4').tobytes()
    j['bufferViews'].append({'buffer': 0, 'byteOffset': len(b), 'byteLength': len(veri), 'target': 34962})
    j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': 5126, 'count': len(uv2), 'type': 'VEC2'})
    j['meshes'][0]['primitives'][0]['attributes']['TEXCOORD_2'] = len(j['accessors']) - 1
    j['materials'][0]['emissiveTexture'] = {'index': 0, 'texCoord': 2}
    b += veri
    j['buffers'] = [{'byteLength': len(b)}]
    m = json.dumps(j, separators=(',', ':')).encode()
    m += b' ' * (-len(m) % 4)
    Path(yol).write_bytes(struct.pack('<III', 0x46546C67, 2, 28 + len(m) + len(b)) + struct.pack('<II', len(m), 0x4E4F534A) + m + struct.pack('<II', len(b), 0x004E4942) + bytes(b))


def tak(yol, park):
    """Üreticinin donatı, yazım ve GLB adımlarını sarar. yol: build_national_roads modülü, park: park etmiş araçların klasörü"""
    if hasattr(yol, 'SOKAK'): return
    yol.SOKAK = ozel = {'park': park, 'omuz': yol.SHOULDER_W}
    donati, yazim, glb = yol.build_furniture, yol.emit, yol.write_glb

    def build_furniture(motor, rnodes, node_ways, T, acc, jtree, ctree, urban, *a):
        ozel.update(motor=motor, rnodes=rnodes, node_ways=node_ways, jtree=jtree, urban=urban)
        return donati(motor, rnodes, node_ways, T, acc, jtree, ctree, urban, *a)

    def emit(arrays, root_dir, x, y, bounds, clon, clat, mx, my):
        if root_dir.name == 'roads': arrays = donat(arrays, (x, y, clon, clat, mx, my), bounds, ozel)
        return yazim(arrays, root_dir, x, y, bounds, clon, clat, mx, my)

    def write_glb(path, P, N, UV, UV1, translation=None):
        glb(path, P, N, UV[:, :2], UV1, translation)
        if UV.shape[1] == 4: ucuncu_uv(path, UV[:, 2:])

    yol.build_furniture, yol.emit, yol.write_glb = build_furniture, emit, write_glb
