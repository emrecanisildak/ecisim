# Şehirdeki basit konutların yerine AssetStore binalarını koyar: ölçüleri uyan model ayak izine ölçeklenir, girişi en yakın yola (yamaçta yukarı)
# döner. L ve U biçimli ayak izleri dikdörtgen kanatlara, uzun olanlar yan yana bloklara ayrılır; her parçaya bir model konur. Eski bina bütün
# ayrıntı düzeylerinden silinir. Bahçe duvarı, kaldırım ve çim yerinde kalır.
# Kullanım: <dünya projesi>/.venv/Scripts/python -B bina_yerlestir.py <bölge> <dünya projesi kökü> <gltfpack.exe> <modellerin klasörü> [sec]
#   modellerin klasörü: unreal/Saved/Uretilen/Bina (bina_uret.py'nin ölçüleri). sec: yalnızca yerleri yazar, karolara dokunmaz.
# Çıktı: dunya/tr/binalar/yerler.bin (TRBuildings.cpp okur): model adları, sonra kayıtlar <I model, f tohum, d boylam, d enlem, f kot, f açı, 3f ölçek>. Karoların ilk hâli regions/<bölge>/yedek/bina altında kalır, her çalıştırma
# oradan başlar; kenar.py yeniden çalıştıysa o klasör eskimiştir.
import json
import math
import multiprocessing
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
import shapely
from PIL import Image

from bina_ayikla import YUKARI, dizi, glb_oku, glb_yaz, karolar, matris
from bolge import BOLGELER
from dunya import sinirlar
from kenar import enlem_boylam, yukseklik

KATMANLAR = ('buildings_opt', 'facades', 'prefabs_opt')
ISCI = 6
APARTMAN = 9.0              # m; bundan alçağı ev, yükseği apartman
# tür: (cephe oranının sınırı, derinlik oranının sınırı, yükseklik oranının sınırı, yükseklik ölçeğinin aralığı, 180 m içinde en çok tekrar)
TUR = {'apartman': (1.28, 1.6, 1.45, (0.93, 1.08), 4), 'ev': (1.35, 1.6, 1.8, (0.88, 1.12), 6), 'kucuk': (1.35, 1.45, 99, (0.95, 1.1), 30), 'ambar': (1.45, 1.5, 99, (0.85, 1.15), 8)}
EGIM = 4.6                  # m; arsadaki kot farkı bundan çoksa bodrum duvarı (bina_uret.py: 4,5 m) yetmez
KOMSU = 0.08                # çıkmaların komşu binaya girebileceği pay
KANAT = 4                   # bir ayak izi en çok bu kadar dikdörtgene ayrılır
CIKMA = 2.2                 # m; eski binanın balkonu, saçağı ve tabelası duvardan en çok bu kadar taşar


def duzlem(bolge):
    b, e = (BOLGELER[bolge]['origin'][i] for i in (1, 0))
    return b, e, 111320.0 * math.cos(math.radians(e)), 110574.0 + 1100.0 * math.sin(math.radians(e)) ** 2


def modeller(klasor):
    liste = json.loads((Path(__file__).resolve().parents[2] / 'unreal' / 'Data' / 'binalar.json').read_text(encoding='utf-8'))
    m = []
    for g in liste['gruplar']:
        for ad in g['modeller']:
            f = Path(klasor) / f'{ad}.json'
            if f.is_file(): m.append({'ad': ad, 'tur': g['tur'], **json.loads(f.read_text(encoding='utf-8'))})
    return m


def izler(is_):
    """Bir z11 karosunun ayak izleri: çokgen (bölge düzleminde), yükseklik, zemin kotları, tohum, konut mu; yakın yollar."""
    dunya, yuzey, kutu, (b0, e0, mx, my), x, y = is_
    sys.dont_write_bytecode = True
    sys.argv = sys.argv[:1]
    sys.path.insert(0, str(Path(dunya) / 'Tools'))
    import build_national_buildings as b
    asil = b.Dem._grid

    def yukle(self, k):
        f = Path(yuzey) / '12' / ('%d-%d.png' % k)
        if not f.is_file(): return asil(self, k)
        r = np.asarray(Image.open(f).convert('RGB'), float)
        return r[..., 0] * 256 + r[..., 1] + r[..., 2] / 256 - 32768
    b.Dem._grid = yukle
    dem = b.Dem()
    w, s, d, n = b.tile_bounds(x, y, 11)
    clon, clat = (w + d) / 2, (s + n) / 2
    kx, ky = 111320.0 * math.cos(math.radians(clat)), 110574.0 + 1100.0 * math.sin(math.radians(clat)) ** 2
    kat = b.GloBFP(x, y, clon, clat, kx, ky)
    sonuc = []
    for satir in b.read_lines(b.sources_of((x, y))):
        o = json.loads(satir)
        if o['k'] not in ('building', 'notable') or (o['k'] == 'notable' and o['t'].get('building') in (None, 'no')): continue
        g = o['g']
        if not g or not isinstance(g[0], list) or not isinstance(g[0][0], list) or len(g[0][0]) < 4: continue
        halka = np.array(g[0][0][:-1], float)
        yerel = shapely.Polygon((halka - (clon, clat)) * (kx, ky))
        if not yerel.is_valid: yerel = yerel.buffer(0)
        if yerel.geom_type != 'Polygon' or yerel.area < 12: continue
        c = yerel.centroid
        bo, en = clon + c.x / kx, clat + c.y / ky
        if not (kutu[0] < bo < kutu[2] and kutu[1] < en < kutu[3]): continue
        tohum = b.seed_of(g[0][0])
        cins, _ = b.structure_of(o['t'])
        uygun = cins == 'ground' and b.class_of(o['t']) in (b.RESIDENTIAL, b.COMMERCIAL) and not b.is_mosque(o['t']) and not b._landmark_hit(g[0][0], yerel.area) and not dem.airport_at(bo, en)
        h = b.height_globfp(o['t'], yerel.area, kat.at(yerel), b.ghsl_at(bo, en), tohum)[0] if uygun else 0
        kot = dem(halka[:, 0], halka[:, 1])
        q = (halka - halka.mean(0)) * (mx, my)
        yokus = np.linalg.lstsq(q, kot - kot.mean(), rcond=1e-3)[0]
        sonuc.append((shapely.to_wkb(shapely.Polygon((halka - (b0, e0)) * (mx, my))), h, kot.min(), kot.max(), tohum, uygun, *yokus))
    yollar = [shapely.to_wkb(shapely.transform(l, lambda q: (q / (kx, ky) + (clon, clat) - (b0, e0)) * (mx, my))) for l in b.major_road_lines(x, y, clon, clat, kx, ky)]
    return (x, y), sonuc, yollar


def kanatlar(p, dolu):
    """Ayak izini örten dikdörtgenler: (orta, uzun kenar, kısa kenar, uzun kenarın açısı); örtülemiyorsa boş."""
    k = shapely.minimum_rotated_rectangle(p)
    if p.geom_type != 'Polygon' or k.geom_type != 'Polygon': return []
    q = shapely.get_coordinates(k)[:3]
    a, b = q[1] - q[0], q[2] - q[1]
    if np.hypot(*a) < np.hypot(*b): a, b = b, a
    L, D, aci, orta = np.hypot(*a), np.hypot(*b), math.atan2(a[1], a[0]), (q[0] + q[2]) / 2
    if D < 2: return []
    if dolu >= 0.8 * L * D: return [(orta, L, D, aci)]
    c, s = math.cos(aci), math.sin(aci)
    don = np.array(((c, -s), (s, c)))           # yerelden düzleme
    t = shapely.transform(p, lambda v: (v - orta) @ don)
    if not t.is_valid: t = t.buffer(0)
    kose = shapely.get_coordinates(t)
    eksen = []
    for i in (0, 1):
        v = np.sort(kose[:, i])
        eksen.append(np.array([g.mean() for g in np.split(v, np.where(np.diff(v) > 1.2)[0] + 1)]))
        if len(eksen[-1]) > 14: return []
    x, y = eksen
    h = shapely.box(*(v.ravel() for v in np.meshgrid(x[:-1], y[:-1], indexing='ij')), *(v.ravel() for v in np.meshgrid(x[1:], y[1:], indexing='ij')))
    ici = (shapely.area(shapely.intersection(h, t)) > 0.5 * shapely.area(h)).reshape(len(x) - 1, len(y) - 1)
    parca, kalan = [], ici.copy()
    while kalan.any() and len(parca) < KANAT:
        en = max(((x[i1] - x[i0]) * (y[j1] - y[j0]), i0, i1, j0, j1) for i0 in range(len(x) - 1) for i1 in range(i0 + 1, len(x)) for j0 in range(len(y) - 1) for j1 in range(j0 + 1, len(y)) if kalan[i0:i1, j0:j1].all())
        _, i0, i1, j0, j1 = en
        kalan[i0:i1, j0:j1] = False
        if min(x[i1] - x[i0], y[j1] - y[j0]) >= 3: parca.append((x[i0], y[j0], x[i1], y[j1]))
    if not parca: return []
    b = shapely.union_all(shapely.box(*np.array(parca).T))
    if shapely.area(shapely.intersection(b, t)) < 0.82 * shapely.area(shapely.union(b, t)): return []
    sonuc = []
    for x0, y0, x1, y1 in parca:
        m, u, v = orta + don @ ((x0 + x1) / 2, (y0 + y1) / 2), x1 - x0, y1 - y0
        sonuc.append((m, u, v, aci) if u >= v else (m, v, u, aci + math.pi / 2))
    return sonuc


def basla_yer(dosya, M):
    with np.load(dosya, allow_pickle=True) as v: D.update({k: v[k] for k in v.files})
    D.update(iz=shapely.from_wkb(D['iz']), yol=shapely.from_wkb(D['yol']), M=M)
    D['iz'] = np.where(shapely.is_valid(D['iz']), D['iz'], shapely.buffer(D['iz'], 0))
    D.update(agac=shapely.STRtree(D['iz']), yolagac=shapely.STRtree(D['yol']), alan=shapely.area(D['iz']), **{k: np.array([m[k] for m in M]) for k in ('en', 'derin', 'boy', 'on', 'tur')})
    sinir = np.log([TUR[t][:3] for t in D['tur']])
    # iki duruş: modelin x'i ayak izinin uzun ya da kısa kenarında; cephe hangi kenardaysa dar sınır ona uygulanır
    onde = D['on'] == -90
    D['duru'] = [(D['en'], D['derin'], np.where(onde, sinir[:, 0], sinir[:, 1]), np.where(onde, sinir[:, 1], sinir[:, 0])), (D['derin'], D['en'], np.where(onde, sinir[:, 1], sinir[:, 0]), np.where(onde, sinir[:, 0], sinir[:, 1]))]
    D['sh'] = sinir[:, 2]


def adaylar(L, G, h, alan):
    """Ölçüsü uyan (model, duruş) çiftleri ve bedelleri."""
    t = D['tur']
    izin = ((t == 'apartman') & (h > APARTMAN or (h > 6.5 and alan > 150))) | ((t == 'ev') & (h <= APARTMAN)) | ((t == 'kucuk') & (h <= APARTMAN) & (alan < 95)) | ((t == 'ambar') & (h < 6.5) & (alan > 170))
    fz, sonuc = np.abs(np.log(h / D['boy'])), []
    for r, (en, derin, sx, sy) in enumerate(D['duru']):
        fx, fy = np.abs(np.log(L / en)), np.abs(np.log(G / derin))
        for m in np.where(izin & (fx < sx) & (fy < sy) & (fz < D['sh']))[0]:
            onde = (D['on'][m] == -90) == (r == 0)
            sonuc.append(((fx[m] if onde else fy[m]) + 0.6 * (fy[m] if onde else fx[m]) + (0.6 * fz[m] if t[m] in ('apartman', 'ev') else 0) + (0.08 if t[m] == 'ev' and alan < 60 else 0), int(m), r))
    return sonuc


def yerlestir(secili):
    """Bir z11 karosunun ayak izlerine model: (iz, model, x, y, kot, açı, ölçek, parça sırası)."""
    M, iz, h, alt, ust, tohum, alan, yakin, sonuc = D['M'], D['iz'], D['h'], D['alt'], D['ust'], D['tohum'], D['alan'], {}, []
    for i in secili[np.argsort(tohum[secili])]:
        parca = kanatlar(iz[i], alan[i])
        if not parca: continue
        r, fark = np.random.default_rng(int(tohum[i] * 1e9)), ust[i] - alt[i]
        hucre = tuple((parca[0][0] // 60).astype(int))
        cevre = [m for dx in (-1, 0, 1) for dy in (-1, 0, 1) for m in yakin.get((hucre[0] + dx, hucre[1] + dy), ())]
        bol = []
        for orta, L, G, aci in parca:           # tek model yetmiyorsa uzun kenar boyunca eş bloklar
            for n in range(1, 7):
                a = [k for k in adaylar(L / n, G, h[i], L * G / n if n == 1 else max(L * G / n, 96)) if n == 1 or (D['tur'][k[1]] in ('apartman', 'ambar') and k[2] == (0 if D['on'][k[1]] == -90 else 1))]
                a = [k for k in a if cevre.count(k[1]) < TUR[D['tur'][k[1]]][4]]
                if a: break
            else: break
            e = np.array((math.cos(aci), math.sin(aci)))
            bol.append([(orta + e * L * ((j + 0.5) / n - 0.5), L / n, G, aci, a) for j in range(n)])
        if len(bol) < len(parca): continue
        bol = [b for k in bol for b in k]
        kutular = shapely.polygons([[o + np.array((math.cos(a), math.sin(a))) * x * L / 2 + np.array((-math.sin(a), math.cos(a))) * y * G / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for o, L, G, a, _ in bol])
        kot = alt[i] + fark * (0.35 + 0.55 * min(max((fark - 1) / 2, 0), 1)) + 0.05
        konan, ana = [], None
        for j, (orta, L, G, aci, a) in enumerate(bol):
            digeri = np.delete(kutular, j)
            bedel = [b + 0.12 * cevre.count(m) + 0.12 * r.random() + (0 if ana is None or m == ana else 0.35 + abs(math.log(D['boy'][m] / D['boy'][ana]))) for b, m, _ in a]
            for q in np.argsort(bedel)[:8]:
                _, m, dik = a[q]
                olcek = (L / D['en'][m], G / D['derin'][m]) if not dik else (G / D['en'][m], L / D['derin'][m])
                x0, y0, x1, y1 = np.array(M[m]['kutu']) * (*olcek, *olcek)
                on, secenek = math.radians(D['on'][m]), []
                for don in (aci + dik * math.pi / 2, aci + dik * math.pi / 2 + math.pi):
                    v = np.array((math.cos(don + on), math.sin(don + on)))
                    yari = G / 2 if (D['on'][m] == -90) != bool(dik) else L / 2
                    n, onu = shapely.points(orta + v * (yari + 4)), shapely.points(orta + v * (yari + 1.2))
                    uzak = float(shapely.distance(D['yol'][D['yolagac'].nearest(n)], n)) if len(D['yol']) else 0
                    kapali = shapely.intersects(digeri, onu).any() or any(k != i for k in D['agac'].query(onu, predicate='intersects'))
                    secenek.append((uzak + 400 * kapali - (60 * float(D['yokus'][i] @ v) * yari if fark > 1 else 0), don))
                don = min(secenek)[1]
                c, z = math.cos(don), math.sin(don)
                dis = shapely.Polygon([orta + (px * c - py * z, px * z + py * c) for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
                komsu = [k for k in D['agac'].query(dis) if k != i]
                if komsu and shapely.area(shapely.intersection(iz[komsu], dis)).sum() > KOMSU * L * G: continue
                konan.append((int(i), m, *orta, kot, math.degrees(don), *olcek, float(np.clip(h[i] / D['boy'][m], *TUR[D['tur'][m]][3])), j))
                if ana is None: ana = m
                break
            if len(konan) <= j: break
        if len(konan) < len(bol): continue
        yakin.setdefault(hucre, []).extend({k[1] for k in konan})
        sonuc += konan
    return sonuc


D = {}


def basla(dosya, paket, d):
    with np.load(dosya, allow_pickle=True) as v: D.update(iz=shapely.from_wkb(v['iz']), giden=v['giden'], kot=v['kot'])
    D.update(paket=paket, duz=d, agac=shapely.STRtree(D['iz']), kutuagac=shapely.STRtree(shapely.minimum_rotated_rectangle(D['iz'][D['giden']])), kutukot=D['kot'][D['giden']])


def paketle(girdi, cikti, *ek):
    s = subprocess.run([D['paket'], '-i', str(girdi), '-o', str(cikti), '-kv', '-km', '-kn', *ek], capture_output=True, text=True)
    if s.returncode: raise RuntimeError(f'{girdi}: {s.stderr or s.stdout}')


def ayikla(is_):
    """Yerine model konan binaların üçgenlerini karodan siler."""
    kaynak, m, cikti = is_
    ham = Path(cikti).with_suffix('.ham.glb')
    paketle(kaynak, ham, '-noq')
    j, ikili = glb_oku(ham)
    silinen, (b0, e0, mx, my) = 0, D['duz']
    for n in j['nodes']:
        if 'mesh' not in n: continue
        t = m @ YUKARI @ matris(n)
        for p in j['meshes'][n['mesh']]['primitives']:
            q = dizi(j, ikili, p['attributes']['POSITION'])[:, :3].astype(float) @ t[:3, :3].T + t[:3, 3]
            u = dizi(j, ikili, p['indices']).reshape(-1)
            x, h = (np.stack(enlem_boylam(q), 1) - (b0, e0)) * (mx, my), yukseklik(q)
            uc = u.reshape(-1, 3)
            i, k = D['agac'].query_nearest(shapely.points(x[uc].mean(1)), max_distance=CIKMA, all_matches=False)
            kalan = np.zeros(len(uc), bool)
            kalan[i[~D['giden'][k]]] = True
            # çatı ayak izinin dikdörtgenine çizilmiştir, uzak karoda bitişik çatılar tek üçgendir: üç köşesi de yenilenen binalardaysa eskidir
            yakin, taban = np.zeros(len(q), bool), np.full(len(q), np.inf)
            v, b = D['kutuagac'].query_nearest(shapely.points(x), max_distance=CIKMA + 0.4, all_matches=False)
            yakin[v], taban[v] = True, D['kutukot'][b]
            ust = yakin[uc].all(1) & (h[uc].max(1) > taban[uc].max(1) + 2.5) & ~kalan
            aday = np.where(ust)[0]                                # içinden yenilenmemiş bir bina geçen üçgen kalır
            if len(aday):
                a, orta = x[uc[aday]], x[uc[aday]].mean(1, keepdims=True)
                n, b = D['agac'].query(shapely.points(np.concatenate(((a + orta) / 2, (a + a[:, [1, 2, 0]]) / 2), 1).reshape(-1, 2)), predicate='within')
                ust[aday[n[~D['giden'][b]] // 6]] = False
            i, k = i[D['giden'][k]], k[D['giden'][k]]
            uzak = shapely.distance(D['iz'][k][:, None], shapely.points(x[uc[i]]))
            yerde = (uzak.max(1) > 0.05) & (h[uc[i]].max(1) < D['kot'][k] + 0.4)     # binanın çevresindeki kaldırım, çim ve bordür
            ust[i[(uzak.max(1) < CIKMA + 0.4) & ~yerde]] = True
            sil = np.where(ust)[0]
            if not len(sil): continue
            if len(sil) == len(uc):                                # boş karo yazılmaz; göze çarpmayan en küçük üçgen kalır
                alan = np.linalg.norm(np.cross(q[uc[:, 1]] - q[uc[:, 0]], q[uc[:, 2]] - q[uc[:, 0]]), axis=1) / 2
                sil = np.delete(sil, np.where(alan > 0.002, alan, np.inf)[sil].argmin())
            for a in (1, 2): u[sil * 3 + a] = u[sil * 3]
            silinen += len(sil)
    if silinen:
        glb_yaz(ham, j, ikili)
        paketle(ham, cikti, '-ke', '-cc', '-vpf', '-vp', '16', '-vtf', '-vt', '16', '-vn', '10')
    ham.unlink()
    return kaynak, cikti if silinen else None, silinen


def main():
    if len(sys.argv) not in (5, 6) or sys.argv[1] not in BOLGELER: sys.exit('Kullanım: <dünya projesi>/.venv/Scripts/python -B bina_yerlestir.py <bölge> <dünya projesi kökü> <gltfpack.exe> <modellerin klasörü> [sec]')
    bolge, dunya, paket, klasor = sys.argv[1:5]
    ana = Path(__file__).resolve().parents[1] / 'regions' / bolge
    kok, yedek, gecici = ana / 'dunya' / 'tr', ana / 'yedek' / 'bina', Path(tempfile.mkdtemp())
    kutu, d, M = sinirlar(BOLGELER[bolge]), duzlem(bolge), modeller(klasor)
    if not M: sys.exit(f'{klasor}: bina ölçüsü yok (ecisim.ps1 bina)')
    n = 2 ** 11
    kx = [int((b + 180) / 360 * n) for b in (kutu[0], kutu[2])]
    ky = [int((1 - math.asinh(math.tan(math.radians(e))) / math.pi) / 2 * n) for e in (kutu[3], kutu[1])]
    with multiprocessing.Pool(ISCI) as h: parca = h.map(izler, [(dunya, str(kok / 'surface'), kutu, d, x, y) for x in range(kx[0], kx[1] + 1) for y in range(ky[0], ky[1] + 1)], 1)
    hepsi = [s for _, l, _ in parca for s in l]
    cokgen = shapely.from_wkb(np.array([s[0] for s in hepsi], object))
    sayilar = np.array([s[1:] for s in hepsi], float)
    h0, alt, ust, tohum, uygun = sayilar[:, :5].T
    np.savez(gecici / 'yer.npz', iz=np.array([s[0] for s in hepsi], object), yol=np.array([y for *_, l in parca for y in l], object), h=h0, alt=alt, ust=ust, tohum=tohum, yokus=sayilar[:, 5:7])
    sinir = np.cumsum([0] + [len(l) for _, l, _ in parca])
    secili = [np.arange(a, b)[(uygun[a:b] > 0) & (ust[a:b] - alt[a:b] < EGIM)] for a, b in zip(sinir, sinir[1:])]
    with multiprocessing.Pool(ISCI, basla_yer, (str(gecici / 'yer.npz'), M)) as h: yer = [y for l in h.imap_unordered(yerlestir, sorted(secili, key=len, reverse=True), 1) for y in l]
    say = np.bincount([y[1] for y in yer], minlength=len(M))
    yuksek, konan = h0 > APARTMAN, np.zeros(len(cokgen), bool)
    konan[[y[0] for y in yer]] = True
    print(f'{len(hepsi)} bina, {int(uygun.sum())} konut; {int((uygun * yuksek).sum())} apartmandan {(konan & yuksek).sum()}, {int((uygun * ~yuksek).sum())} alçak konuttan {(konan & ~yuksek).sum()} yenilendi; '
          f'{len(yer)} model yerinde ({sum(y[-1] > 0 for y in yer)} tanesi ek kanat), {(say > 0).sum()}/{len(M)} model kullanıldı, en çok {say.max()} kez', flush=True)
    cikti = kok / 'binalar'
    cikti.mkdir(exist_ok=True)
    with open(gecici / 'yerler.bin', 'wb') as f:
        f.write(b'BINA' + struct.pack('<I', len(M)) + b''.join(struct.pack('<B', len(m['ad'])) + m['ad'].encode() for m in M) + struct.pack('<I', len(yer)))
        for i, m, x, y, kot, aci, sx, sy, sz, j in yer: f.write(struct.pack('<Ifddfffff', m, tohum[i] + 0.005 * j, d[0] + x / d[2], d[1] + y / d[3], kot, aci, sx, sy, sz))
    if len(sys.argv) == 6:
        shutil.move(gecici / 'yerler.bin', cikti / 'yerler.bin')
        return
    np.savez(gecici / 'iz.npz', iz=np.array([s[0] for s in hepsi], object), giden=konan, kot=alt)
    isler, sira = [], 0
    for k in KATMANLAR:
        for yol, m, _ in karolar(kok / k / 'tileset.json', (-9, -9, 9, 9)):
            asil = yedek / yol.relative_to(kok)
            isler.append((str(asil if asil.is_file() else yol), m, str(gecici / f'{(sira := sira + 1)}.glb')))
    degisen = {}
    with multiprocessing.Pool(ISCI, basla, (str(gecici / 'iz.npz'), paket, d)) as h:
        for i, (kaynak, yeni, adet) in enumerate(h.imap_unordered(ayikla, isler, 4)):
            if yeni or yedek in Path(kaynak).parents: degisen[kaynak] = yeni, adet     # silinecek bina kalmadıysa ilk hâli geri konur
            if i % 500 == 499: print(f'{i + 1}/{len(isler)} karo', flush=True)
    for kaynak, (yeni, _) in degisen.items():  # hepsi hazırken yerine konur
        k = Path(kaynak)
        canli = kok / k.relative_to(yedek) if yedek in k.parents else k
        if canli == k:
            asil = yedek / k.relative_to(kok)
            asil.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(k, asil)
        if yeni: shutil.move(yeni, canli)
        else: shutil.copy2(k, canli)
    shutil.move(gecici / 'yerler.bin', cikti / 'yerler.bin')
    shutil.rmtree(gecici, ignore_errors=True)
    print(f'{len(degisen)}/{len(isler)} karodan {sum(a for _, a in degisen.values())} üçgen silindi')


if __name__ == '__main__': main()
