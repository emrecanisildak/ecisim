# Havalimanı modelindeki 15 m'lik düz hangar kutularını yapıya çevirir: küçükleri kemerli beton uçak sığınağı, büyükleri
# tonoz çatılı, sürme kapılı sac hangar olur. Sığınağın ağzı en yakın taksi yoluna bakar.
# Kullanım: python hangar.py <bölge>   (tekrar çalıştırılabilir; numpy, shapely ister)
import math
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import MultiPoint

from bina_ayikla import dizi, glb_oku, glb_yaz, kumeler

TAKSI, CAM, SAC, BETON = 2, 10, 11, 12
KUTU = 15.0  # kaynaktaki kutuların yüksekliği


class Yapi:
    """Yerel eksen: x boyuna (ağız +x), y enine, z yukarı. Üçgen köşeleri paylaşılmaz."""
    def __init__(self, orta, yon, taban):
        self.orta, self.b, self.taban = orta, np.array([math.cos(yon), math.sin(yon)]), taban
        self.yer, self.nor, self.uv, self.sinif = [], [], [], []

    def cevir(self, v, yer):
        e = self.b * v[0] + np.array([-self.b[1], self.b[0]]) * v[1] + (self.orta if yer else 0)
        return e[0], v[2] + (self.taban if yer else 0), -e[1]  # doğu, yukarı, güney

    def ucgen(self, p, n, uv, sinif):
        p = np.asarray(p, float)
        if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), np.sum(n, 0)) < 0: p, n, uv = p[[0, 2, 1]], [n[0], n[2], n[1]], [uv[0], uv[2], uv[1]]
        for i in range(3):
            self.yer.append(self.cevir(p[i], True)), self.nor.append(self.cevir(n[i], False)), self.uv.append(uv[i]), self.sinif.append(sinif)

    def dortgen(self, p, n, sinif, uv=None):
        n = [n] * 4 if np.ndim(n) == 1 else n
        uv = uv or [(np.linalg.norm(np.subtract(q, p[0])[:2]), q[2]) for q in p]
        for i in ((0, 1, 2), (0, 2, 3)): self.ucgen([p[k] for k in i], [n[k] for k in i], [uv[k] for k in i], sinif)

    def kemer(self, x0, x1, en, dip, tepe, sinif, dilim=14, ic=False):
        """x0-x1 arasında tonoz; dip yüksekliğinden başlar, yan duvarı ayrı çizilir."""
        a = np.linspace(0, math.pi, dilim + 1)
        y, z = -np.cos(a) * en / 2, dip + np.sin(a) * (tepe - dip)
        n = np.stack([0 * a, -np.cos(a) / (en / 2), np.sin(a) / (tepe - dip)], 1) * (-1 if ic else 1)
        n /= np.linalg.norm(n, axis=1)[:, None]
        yol = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(z)))]
        for i in range(dilim):
            self.dortgen([(x0, y[i], z[i]), (x1, y[i], z[i]), (x1, y[i + 1], z[i + 1]), (x0, y[i + 1], z[i + 1])], [n[i], n[i], n[i + 1], n[i + 1]], sinif,
                         [(x0, yol[i]), (x1, yol[i]), (x1, yol[i + 1]), (x0, yol[i + 1])])
        return y, z

    def alin(self, x, y, z, yon, sinif, alt=0.0):
        """Kemerin altını kapatan düz yüz."""
        for i in range(len(y) - 1): self.dortgen([(x, y[i], alt), (x, y[i + 1], alt), (x, y[i + 1], z[i + 1]), (x, y[i], z[i])], (yon, 0, 0), sinif, [(y[i], alt), (y[i + 1], alt), (y[i + 1], z[i + 1]), (y[i], z[i])])

    def kutu(self, a, b, sinif):
        (x0, y0, z0), (x1, y1, z1) = a, b
        self.dortgen([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0), sinif)
        self.dortgen([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], (-1, 0, 0), sinif)
        self.dortgen([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0), sinif)
        self.dortgen([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0), sinif)
        self.dortgen([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1), sinif, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def siginak(m, boy, en):
    """Beton uçak sığınağı: kalın kemer, içeri çekilmiş çelik kapı, arkada egzoz bacası."""
    h, x = 0.45 * en, boy / 2
    y, z = m.kemer(-x, x, en, 0, h, BETON)
    yi, zi = m.kemer(x - 1.6, x, en - 2.0, 0, h - 1.0, BETON, ic=True)
    for i in range(len(y) - 1): m.dortgen([(x, y[i], z[i]), (x, y[i + 1], z[i + 1]), (x, yi[i + 1], zi[i + 1]), (x, yi[i], zi[i])], (1, 0, 0), BETON)
    m.alin(x - 1.6, yi, zi, 1, SAC)
    m.alin(-x, y, z, -1, BETON)
    m.kutu((-x - 3.2, -2.6, 0), (-x, 2.6, 4.2), BETON)
    for k in range(1, 5): m.kemer(-x + k * boy / 5 - 0.25, -x + k * boy / 5 + 0.25, en + 0.3, 0, h + 0.15, BETON, 10)  # dış nervürler
    for s in (-1, 1): m.kutu((x, s * (en / 2 - 0.5) - 0.4, 0), (x + 4.5, s * (en / 2 - 0.5) + 0.4, 3.2), BETON)  # kanat duvarı


def hangar(m, boy, en):
    """Sac hangar: yan duvar, tonoz çatı, camlı alınlık, sürme kapı kanatları ve yan ek bina."""
    duvar, tepe, x, y = 9.0, 13.5, boy / 2, en / 2
    for s in (-1, 1):
        m.dortgen([(-x, s * y, 0), (x, s * y, 0), (x, s * y, duvar), (-x, s * y, duvar)], (0, s, 0), SAC)
        m.dortgen([(-x, s * (y + 0.05), 6.6), (x, s * (y + 0.05), 6.6), (x, s * (y + 0.05), 7.9), (-x, s * (y + 0.05), 7.9)], (0, s, 0), CAM)
    ky, kz = m.kemer(-x - 0.6, x + 0.6, en + 0.8, duvar, tepe, SAC, 16)
    for s in (-1, 1): m.alin(s * x, ky, kz, s, SAC)
    kanat = max(4, round(en * 0.84 / 7))
    for i in range(kanat):
        a = -en * 0.42 + i * en * 0.84 / kanat
        m.kutu((x, a, 0), (x + 0.35 + 0.3 * (i % 2), a + en * 0.84 / kanat, 8.2), SAC)
    m.dortgen([(x + 0.05, -en * 0.42, 8.5), (x + 0.05, en * 0.42, 8.5), (x + 0.05, en * 0.42, 9.7), (x + 0.05, -en * 0.42, 9.7)], (1, 0, 0), CAM)
    m.kutu((-x + 2, y, 0), (x - 4, y + 5, 3.6), BETON)


def isle(yol):
    j, ikili = glb_oku(yol)
    p = j['meshes'][0]['primitives'][0]
    sira = {k: p['attributes'][k] for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'TEXCOORD_1', 'TANGENT')}
    veri = {k: dizi(j, ikili, i).copy() for k, i in sira.items()}
    ucgen = dizi(j, ikili, p['indices']).reshape(-1, 3).astype(np.int64)
    yer, sinif = veri['POSITION'], np.round(veri['TEXCOORD_1'][:, 0]).astype(int)
    aday = np.where(np.isin(sinif[ucgen[:, 0]], (SAC, BETON)))[0]
    if not len(aday): return 'hangar yok'
    kume, taksi = kumeler(yer, ucgen[aday]), yer[sinif == TAKSI][:, [0, 2]] * (1, -1)
    kalan, yeni, adet = np.ones(len(ucgen), bool), [], [0, 0]
    for n in np.unique(kume):
        t = aday[kume == n]
        q = yer[ucgen[t].ravel()]
        if abs(np.ptp(q[:, 1]) - KUTU) > 0.1: continue
        iz = MultiPoint(q[:, [0, 2]] * (1, -1)).minimum_rotated_rectangle
        if iz.area < 150: continue
        k = np.array(iz.exterior.coords)
        a, b = k[1] - k[0], k[2] - k[1]
        kucuk = min(np.linalg.norm(a), np.linalg.norm(b)) < 26 and max(np.linalg.norm(a), np.linalg.norm(b)) < 45
        orta, yonler = k[:4].mean(0), [a, -a, b, -b]
        if kucuk: yonler = yonler[:2] if np.linalg.norm(a) > np.linalg.norm(b) else yonler[2:]  # sığınağın ağzı kısa kenardadır
        yon = min(yonler, key=lambda v: np.hypot(*(taksi - orta - v / 2 * 1.3).T).min()) if len(taksi) else yonler[0]
        boy = np.linalg.norm(yon)
        en = np.linalg.norm(b if np.allclose(yon, a) or np.allclose(yon, -a) else a)
        m = Yapi(orta, math.atan2(yon[1], yon[0]), q[:, 1].min())
        (siginak if kucuk else hangar)(m, boy, en)
        kalan[t] = False
        yeni.append(m)
        adet[0 if kucuk else 1] += 1
    if not yeni: return 'değişmedi'
    koru = ucgen[kalan].ravel()
    ek = {'POSITION': np.concatenate([m.yer for m in yeni]), 'NORMAL': np.concatenate([m.nor for m in yeni]), 'TEXCOORD_0': np.concatenate([m.uv for m in yeni])}
    ek['TEXCOORD_1'] = np.stack([np.concatenate([m.sinif for m in yeni]), np.zeros(len(ek['POSITION']))], 1)
    kenar = np.cross(ek['NORMAL'], (0, 1, 0))
    kenar[np.linalg.norm(kenar, axis=1) < 1e-3] = (1, 0, 0)
    ek['TANGENT'] = np.c_[kenar / np.linalg.norm(kenar, axis=1)[:, None], np.ones(len(kenar))]
    kullanilan, tampon = {j['accessors'][i]['bufferView'] for i in (*sira.values(), p['indices'])}, bytearray()
    son = {k: np.concatenate([veri[k][koru], ek[k]]).astype(np.float32) for k in sira}
    son['indices'] = np.arange(len(son['POSITION']), dtype=np.uint32)
    if len(kullanilan) != 6: raise SystemExit(f'{yol.name}: tampon düzeni beklenenden farklı')
    for i, g in enumerate(j['bufferViews']):
        k = next((k for k, s in (*sira.items(), ('indices', p['indices'])) if j['accessors'][s]['bufferView'] == i), None)
        parca = son[k].tobytes() if k else bytes(ikili[g.get('byteOffset', 0):g.get('byteOffset', 0) + g['byteLength']])
        g['byteOffset'], g['byteLength'] = len(tampon), len(parca)
        tampon += parca + b'\0' * (-len(parca) % 4)
    for k, s in (*sira.items(), ('indices', p['indices'])):
        a = j['accessors'][s]
        a['count'], a['byteOffset'] = len(son[k]), 0
        if 'min' in a: a['min'], a['max'] = np.atleast_1d(son[k].min(0)).tolist(), np.atleast_1d(son[k].max(0)).tolist()
    glb_yaz(yol, j, tampon)
    return f'{adet[0]} sığınak, {adet[1]} hangar'


def main():
    if len(sys.argv) != 2: sys.exit('Kullanım: python hangar.py <bölge>')
    klasor = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr' / 'airports'
    for yol in sorted(klasor.glob('*.glb')): print(yol.name, isle(yol))


if __name__ == '__main__': main()
