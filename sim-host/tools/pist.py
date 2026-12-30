# Pist üçgenlerine pist koordinatı yazar: boyuna ve eksenden uzaklık (UV0), pistin boyu ve eni (UV1.y = boy + en / 1000).
# Zemin işaretlerini, lastik izini ve beton derzini bu koordinatla malzeme çizer (unreal/Araclar/pist_malzemesi.py); böylece
# işaretler uzakta da görünür. Aynı yerdeki işaret üçgenleri kapatılır, pist numaraları kalır. Pist içindeki ışıklar yere gömülür,
# kenardakiler inceltilir: hepsi 35 cm'lik kutuydu.
# Kullanım: python pist.py <bölge>   (tekrar çalıştırılabilir; numpy ister)
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

from bina_ayikla import kumeler

A, F = 6378137.0, 1 / 298.257223563
ASFALT, BETON, BEYAZ = 0, 1, 5
ISIKLAR = (20, 21, 22, 23, 24)


def yerel(boylam, enlem, b0, e0):
    """Havalimanı merkezine göre doğu ve kuzey, metre."""
    s = math.sin(math.radians(e0))
    w = 1 - F * (2 - F) * s * s
    return math.radians(boylam - b0) * A / math.sqrt(w) * math.cos(math.radians(e0)), math.radians(enlem - e0) * A * (1 - F * (2 - F)) / w**1.5


def isle(yol, pistler):
    veri = bytearray(yol.read_bytes())
    boy = struct.unpack_from('<I', veri, 12)[0]
    j = json.loads(veri[20:20 + boy])
    p = j['meshes'][0]['primitives'][0]

    def dizi(sira, en, tur=np.float32):
        a = j['accessors'][sira]
        g = j['bufferViews'][a['bufferView']]
        return np.frombuffer(veri, tur, a['count'] * en, 28 + boy + g.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, en)
    yer, uv0, uv1, sira = dizi(p['attributes']['POSITION'], 3), dizi(p['attributes']['TEXCOORD_0'], 2), dizi(p['attributes']['TEXCOORD_1'], 2), dizi(p['indices'], 1, np.uint32)
    ucgen = sira.reshape(-1, 3)
    if len(np.unique(ucgen)) != ucgen.size: raise SystemExit(f'{yol.name}: köşeler paylaşılıyor')
    dogu, kuzey, sinif = yer[:, 0].astype(float), -yer[:, 2].astype(float), np.round(uv1[ucgen[:, 0], 0]).astype(int)
    en_iyi = np.full(len(ucgen), 1e9)
    for (x0, y0), (x1, y1), en in pistler:
        L = math.hypot(x1 - x0, y1 - y0)
        ix, iy = (x1 - x0) / L, (y1 - y0) / L
        boyuna = (dogu - x0) * ix + (kuzey - y0) * iy
        enine = (dogu - x0) * iy - (kuzey - y0) * ix
        u, v = boyuna[ucgen], enine[ucgen]
        ic = (u.mean(1) > -5) & (u.mean(1) < L + 5) & (np.abs(v.mean(1)) < en / 2 + 1)
        kaplama = np.where(ic & np.isin(sinif, (ASFALT, BETON)) & (np.abs(v.mean(1)) < en_iyi))[0]
        en_iyi[kaplama] = np.abs(v.mean(1))[kaplama]
        k = ucgen[kaplama].ravel()
        uv0[k, 0], uv0[k, 1], uv1[k, 1] = boyuna[k], enine[k], round(L) + en / 1000
        uc = np.minimum(u, L - u)
        rakam = (uc.min(1) > 47) & (uc.max(1) < 84) & (np.abs(v).max(1) < 9)
        kapat = np.where(ic & (sinif == BEYAZ) & ~rakam)[0]
        yer[ucgen[kapat, 1]] = yer[ucgen[kapat, 0]]
        yer[ucgen[kapat, 2]] = yer[ucgen[kapat, 0]]
    isik = ucgen[np.isin(sinif, ISIKLAR)]
    if len(isik):
        kume = np.unique(kumeler(yer.astype(float), isik), return_inverse=True)[1].reshape(-1)
        kose, sahip = isik.ravel(), np.repeat(kume, 3)
        az, cok = np.full((kume.max() + 1, 3), np.inf), np.full((kume.max() + 1, 3), -np.inf)
        np.minimum.at(az, sahip, yer[kose])
        np.maximum.at(cok, sahip, yer[kose])
        orta, boyut = (az + cok) / 2, cok - az
        gomulu = np.zeros(len(az), bool)
        for (x0, y0), (x1, y1), en in pistler:
            L = math.hypot(x1 - x0, y1 - y0)
            ix, iy = (x1 - x0) / L, (y1 - y0) / L
            u, v = (orta[:, 0] - x0) * ix + (-orta[:, 2] - y0) * iy, (orta[:, 0] - x0) * iy - (-orta[:, 2] - y0) * ix
            gomulu |= (u > -2) & (u < L + 2) & (np.abs(v) < en / 2 - 1.5)
        oran = np.ones_like(az)
        kutu = (boyut.max(1) < 0.6) & (boyut.min(1) > 0.3)       # yalnız ilk hâlindeki kutular: ikinci çalıştırma küçültmesin
        oran[kutu & gomulu] = 0.7, 0.03 / 0.35, 0.7
        oran[kutu & ~gomulu] = 0.55, 1.0, 0.55
        taban = np.stack([orta[:, 0], az[:, 1], orta[:, 2]], 1)
        yer[kose] = taban[sahip] + (yer[kose] - taban[sahip]) * oran[sahip]
        print(yol.stem, f'{(kutu & gomulu).sum()} ışık gömüldü, {(kutu & ~gomulu).sum()} inceltildi')
    yol.write_bytes(veri)
    return int((en_iyi < 1e9).sum())


def main():
    if len(sys.argv) != 2: sys.exit('Kullanım: python pist.py <bölge>')
    klasor = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr' / 'airports'
    liste = json.loads((klasor / 'airports.json').read_text(encoding='utf-8'))
    for a in liste if isinstance(liste, list) else liste['airports']:
        ad = next((n for n in (a.get('icao'), Path((a.get('model') or {}).get('glb') or 'yok').stem) if n and (klasor / f'{n}.glb').is_file()), None)
        if not ad: continue
        pistler = [(*(yerel(r[u]['lon'], r[u]['lat'], a['lon'], a['lat']) for u in ('le', 'he')), r['width_m']) for r in a['runways']]
        print(ad, [isle(klasor / f'{ad}{ek}.glb', pistler) for ek in ('', '-far')], 'pist üçgeni')


if __name__ == '__main__': main()
