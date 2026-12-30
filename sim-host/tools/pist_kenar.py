# Kaplamanın kenarına ot ve toprak şeridi ekler: beton ve asfalt, toprağa cetvelle kesilmiş gibi değil girintili çıkıntılı biter.
# Şerit kaplamanın hemen üstünde durur, sınıfı 8'dir; UV1.y = alttaki sınıf + 0,01 + 0,98 * kenardan içeri pay (0 kenar, 1 iç).
# Deseni malzeme çizer (unreal/Araclar/pist_malzemesi.py). Uzak kademeye eklenmez: orada bir pikselden incedir.
# Apronun üstündeki boya çizgilerinin UV1.y'si 1 yapılır: gece projektör ışığını beton gibi alırlar.
# Kullanım: python pist_kenar.py <bölge>   (pist.py'den sonra; tekrar çalıştırılabilir; numpy ve shapely ister)
import json
import struct
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry.polygon import orient

SERIT, KAPLAMA, BOYA = 8, (1, 2, 3, 7), (5, 6)  # kendi sınıfımız; kenarı aranan sınıflar (beton pist, taksi yolu, apron, omuz); beyaz ve sarı boya
EN, ADIM, YUKSEK = 2.4, 2.0, 0.015  # m; şerit içeri doğru kaplamaya iner, iç kenarı çizgi bırakmaz


def isle(yol):
    veri = yol.read_bytes()
    boy = struct.unpack_from('<I', veri, 12)[0]
    j = json.loads(veri[20:20 + boy])
    p, govde = j['meshes'][0]['primitives'][0], veri[28 + boy:]
    alanlar = {**p['attributes'], 'sira': p['indices']}
    en = {'POSITION': 3, 'NORMAL': 3, 'TEXCOORD_0': 2, 'TEXCOORD_1': 2, 'TANGENT': 4, 'sira': 1}

    def dizi(ad):
        a = j['accessors'][alanlar[ad]]
        g = j['bufferViews'][a['bufferView']]
        return np.frombuffer(govde, np.uint32 if ad == 'sira' else np.float32, a['count'] * en[ad], g.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, en[ad])
    d = {ad: dizi(ad) for ad in alanlar}
    ucgen = d['sira'].reshape(-1, 3)
    ucgen = ucgen[np.round(d['TEXCOORD_1'][ucgen[:, 0], 0]) != SERIT]  # önceki çalıştırmanın şeridi atılır
    if not np.array_equal(ucgen.ravel(), np.arange(ucgen.size)): raise SystemExit(f'{yol.name}: köşe sırası beklenenden farklı')
    d = {ad: a[:ucgen.size] for ad, a in d.items()}
    sinif = np.round(d['TEXCOORD_1'][ucgen[:, 0], 0]).astype(int)
    yer = d['POSITION'][ucgen].astype(float)
    sec = np.where(np.isin(sinif, KAPLAMA))[0]
    duz = np.stack([yer[sec][:, :, 0], -yer[sec][:, :, 2]], 2)  # doğu, kuzey
    apron = shapely.unary_union(shapely.buffer(shapely.polygons(duz[sinif[sec] == 3]), 0.05))
    boya = np.where(np.isin(sinif, BOYA))[0]
    ortasi = yer[boya].mean(1)
    aydinlik = shapely.contains_xy(apron, ortasi[:, 0], -ortasi[:, 2])
    d['TEXCOORD_1'] = d['TEXCOORD_1'].copy()
    d['TEXCOORD_1'][ucgen[boya].ravel(), 1] = np.repeat(aydinlik, 3)
    alan = np.abs(np.cross(duz[:, 1] - duz[:, 0], duz[:, 2] - duz[:, 0]))
    sec, duz = sec[alan > 1e-3], duz[alan > 1e-3]
    parca = shapely.polygons(np.concatenate([duz, duz[:, :1]], 1))
    agac = shapely.STRtree(parca)
    butun = shapely.unary_union(shapely.buffer(parca, 0.06, join_style='mitre')).buffer(-0.36, join_style='mitre').buffer(0.30, join_style='mitre').simplify(0.03)  # aralıklar kapanır, kıymıklar silinir

    def yuzey(q):
        """Noktanın altındaki en üst kaplama: sınıf ve yükseklik."""
        nokta, bulunan = agac.query(shapely.points(q), predicate='dwithin', distance=0.08)
        a, b, c = (duz[bulunan, k] for k in range(3))
        e0, e1, e2 = b - a, c - a, q[nokta] - a
        payda = np.cross(e0, e1)
        s, t = np.cross(e2, e1) / payda, np.cross(e0, e2) / payda
        y = yer[sec[bulunan]][:, :, 1]
        h = np.clip(y[:, 0] + s * (y[:, 1] - y[:, 0]) + t * (y[:, 2] - y[:, 0]), y.min(1), y.max(1))  # incecik üçgen dışarıya savrulmasın
        cins, yukseklik = np.full(len(q), -1), np.full(len(q), -np.inf)
        for i in np.argsort(h): cins[nokta[i]], yukseklik[nokta[i]] = sinif[sec[bulunan[i]]], h[i]
        return cins, yukseklik

    dis, ic = [], []  # her dörtgenin dış ve iç kenarının iki ucu
    for cokgen in getattr(butun, 'geoms', [butun]):
        if cokgen.area < 60: continue
        cokgen = orient(cokgen)
        for halka in (cokgen.exterior, *cokgen.interiors):
            if halka.length < 12: continue
            u = np.asarray(halka.coords)[:-1]
            yon = np.roll(u, -1, 0) - u
            uzun = np.linalg.norm(yon, axis=1)
            yon /= uzun[:, None]
            normal = np.stack([-yon[:, 1], yon[:, 0]], 1)  # sola: dış halka saat yönünün tersi, iç delik tersi; ikisinde de içeri bakar
            once = np.roll(normal, 1, 0)
            kose = normal + once
            kose /= np.maximum((kose * normal).sum(1), 0.45)[:, None]  # sivri köşede iç nokta uzağa kaçmasın
            for i in range(len(u)):
                k = (i + 1) % len(u)
                t = np.linspace(0, 1, max(1, int(np.ceil(uzun[i] / ADIM))) + 1)[:, None]
                d0 = u[i] + (u[k] - u[i]) * t
                i0 = d0 + normal[i] * EN  # aradaki noktalar kenarın kendi dikine bakar; köşe yalnız uçları etkiler
                i0[0], i0[-1] = u[i] + kose[i] * EN, u[k] + kose[k] * EN
                dis.append(np.stack([d0[:-1], d0[1:]], 1))
                ic.append(np.stack([i0[:-1], i0[1:]], 1))
    dis, ic = np.concatenate(dis), np.concatenate(ic)
    orta = (dis.mean(1) * 0.6 + ic.mean(1) * 0.4)
    cins = yuzey(orta)[0]
    kose = np.concatenate([dis, ic], 1)  # dış0 dış1 iç0 iç1
    yuk = np.stack([yuzey(kose[:, k])[1] for k in range(4)], 1)
    tamam = np.isin(cins, KAPLAMA[1:]) & np.isfinite(yuk).all(1) & (np.ptp(yuk, axis=1) < 0.5)
    atlanan = {int(s): int((cins[~tamam] == s).sum()) for s in np.unique(cins[~tamam])}
    kose, yuk, cins = kose[tamam], yuk[tamam], cins[tamam]
    pay = np.array([0.0, 0.0, 1.0, 1.0])
    dortgen = np.array([0, 1, 3, 0, 3, 2])  # yukarı bakan yüz
    n = len(kose)
    yeni = {'POSITION': np.stack([kose[:, dortgen, 0], yuk[:, dortgen] + YUKSEK * (1.05 - pay[dortgen]), -kose[:, dortgen, 1]], 2).reshape(-1, 3),
            'NORMAL': np.tile([0.0, 1.0, 0.0], (n * 6, 1)), 'TEXCOORD_0': kose[:, dortgen].reshape(-1, 2),
            'TEXCOORD_1': np.stack([np.full((n, 6), float(SERIT)), cins[:, None] + 0.01 + 0.98 * pay[dortgen][None]], 2).reshape(-1, 2),
            'TANGENT': np.tile([1.0, 0.0, 0.0, 1.0], (n * 6, 1)), 'sira': (ucgen.size + np.arange(n * 6))[:, None]}
    yon = np.cross(yeni['POSITION'][1::3] - yeni['POSITION'][::3], yeni['POSITION'][2::3] - yeni['POSITION'][::3])[:, 1]
    # Görüntüler önde durur, köşe dizileri sırayla sona yazılır
    bas = min(j['bufferViews'][j['accessors'][s]['bufferView']].get('byteOffset', 0) for s in alanlar.values())
    cikti = bytearray(govde[:bas])
    for ad, s in alanlar.items():
        tum = np.concatenate([d[ad], yeni[ad].astype(d[ad].dtype)])
        a = j['accessors'][s]
        g = j['bufferViews'][a['bufferView']]
        a.pop('byteOffset', None)
        a['count'] = len(tum)
        if 'min' in a: a['min'], a['max'] = tum.min(0).tolist(), tum.max(0).tolist()
        g['byteOffset'], g['byteLength'] = len(cikti), tum.nbytes
        cikti += tum.tobytes()
    j['buffers'][0]['byteLength'] = len(cikti)
    ust = json.dumps(j, separators=(',', ':')).encode()
    ust += b' ' * (-len(ust) % 4)
    cikti += b'\0' * (-len(cikti) % 4)
    yol.write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(ust) + len(cikti)) + struct.pack('<I4s', len(ust), b'JSON') + ust + struct.pack('<I4s', len(cikti), b'BIN\0') + cikti)
    print(yol.stem, f'kenar {butun.length / 1000:.1f} km, {n} dörtgen, sınıflar', {int(s): int((cins == s).sum()) for s in np.unique(cins)}, f'ters yüz {(yon < 0).sum()}, atlanan', atlanan, f'apronda boya {aydinlik.sum()}/{len(boya)}')


def main():
    if len(sys.argv) != 2: sys.exit('Kullanım: python pist_kenar.py <bölge>')
    klasor = Path(sys.argv[1]) if Path(sys.argv[1]).is_dir() else Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr' / 'airports'
    for yol in sorted(klasor.glob('*.glb')):
        if not yol.stem.endswith('-far'): isle(yol)


if __name__ == '__main__': main()
