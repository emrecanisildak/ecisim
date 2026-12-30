# Yolları düzeltilmiş araziye göre baştan kurar. Dünya projesinin yol üreticisi yolu arazi üçgenlerinin düzleminde böler ve bir tasarım
# yüzeyi verir (enine eğim sınırı, boyuna yumuşatma, köprü yaklaşımı); burada arazi olarak bölgenin kendi yüzeyi okutulur, yol karo
# kenarında da zemine oturur. Lamba, direk ve korkuluk aynı üreticilerden gelir; şerit, kaldırım, park etmiş araç ve sokak eşyası
# noktaları eski yol yüzeyiyle yenisinin farkı kadar kayar. Arazi değişince (pist.py, kenar.py) yeniden çalıştırılır.
# Bordür derzi, rögar, ızgara, ok gibi sokak ayrıntısını sokak.py ekler.
# Kullanım: <dünya projesi>/.venv/Scripts/python -B yol.py <bölge> <dünya projesi kökü> <gltfpack.exe> <yedek klasörü> [hazır çıktı klasörü]
import json
import math
import multiprocessing
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
import shapely
from PIL import Image

from bina_ayikla import YUKARI, dizi, glb_oku, karolar, matris
from bolge import BOLGELER
from dunya import Budama, sinirlar
from kenar import HER_YER, capraz, karo_yeri, noktalar, yukseklik
import sokak

KATMANLAR = ('roads', 'street_furniture', 'lamplight', 'barriers')
NOKTALAR = ('traffic', 'walks', 'parkedcars', 'streetprops')
ISCI = 5
METRE = 2 * math.pi * 6378137.0 / 2 ** 12 * 0.79         # z12 karo birimi -> m (39° enlem)
YAKIN = 0.6         # m; yolun dışına bu kadar taşan nokta yine yola bağlıdır


def hazirla(dunya, yuzey, cikti):
    """Her işçide: üreticilerin 12. düzey arazisi bölgenin yüzey karolarından okunur; bölge dışında kendi verisi kalır."""
    sys.dont_write_bytecode = True
    os.environ['TR_ROADS_OUT'] = str(cikti)
    sys.path.insert(0, str(Path(dunya) / 'Tools'))
    import build_national_base as taban
    asil, ornek = taban.dem_tile, taban.sample_own
    taban._init()
    taban._W['flat'] = None          # havalimanı düzlüğü yüzeyde zaten var

    def dem_tile(z, x, y):
        f = Path(yuzey) / '12' / f'{x}-{y}.png'
        if z != 12 or not f.is_file(): return asil(z, x, y)
        r = np.asarray(Image.open(f).convert('RGB'), float)
        return 'yuzey', r[..., 0] * 256 + r[..., 1] + r[..., 2] / 256 - 32768

    taban.dem_tile = dem_tile
    taban.sample_own = lambda t, u: t[1] if isinstance(t, tuple) else ornek(t, u)
    import build_national_roads
    sokak.tak(build_national_roads, Path(yuzey).parent / 'parkedcars')
    import build_barriers as korkuluk
    korkuluk.OUT = Path(cikti) / 'barriers'
    calistir = subprocess.run        # korkuluğun köşeleri 0,3 m adıma yuvarlanmasın
    subprocess.run = lambda a, **k: calistir([*a, '-vpf', '-vp', '16', '-vtf', '-vt', '16'] if '-cc' in a and 'barriers' in str(a[4]) else a, **k)


def uret(dunya, yuzey, cikti, karolar_):
    hazirla(dunya, yuzey, cikti)
    import build_barriers as korkuluk
    import build_national_roads as yol
    havuz = multiprocessing.Pool
    yol.Pool = korkuluk.Pool = lambda n, **k: havuz(n, initializer=hazirla, initargs=(dunya, yuzey, cikti), **k)
    for u, k in (yol, 'roads'), (korkuluk, 'barriers'):
        if (Path(cikti) / k / 'tileset.json').is_file(): continue
        sys.argv = [u.__name__, '--workers', str(ISCI), '--only', karolar_]
        u.main()


class Yuzey:
    """Yolun yukarı bakan üçgenleri: bir z11 karosunda noktanın altındaki yükseklik."""
    def __init__(self, paket, gecici, dosyalar):
        def oku(t):
            yol, m = t
            ham = gecici / f'{abs(hash(str(yol)))}.glb'
            subprocess.run([paket, '-i', str(yol), '-o', str(ham), '-noq', '-kv', '-km', '-kn'], check=True, capture_output=True)
            j, b = glb_oku(ham)
            ham.unlink()
            for n in j['nodes']:
                if 'mesh' not in n: continue
                d = m @ YUKARI @ matris(n)
                for p in j['meshes'][n['mesh']]['primitives']:
                    q = dizi(j, b, p['attributes']['POSITION']).astype(float) @ d[:3, :3].T + d[:3, 3]
                    u = dizi(j, b, p['indices']).reshape(-1, 3).astype(int)
                    u = u[(dizi(j, b, p['attributes']['NORMAL'])[:, 1] > 0.7)[u].all(1)]
                    yield np.stack(karo_yeri(q, 12), 1)[u] * METRE, yukseklik(q)[u]
        with ThreadPoolExecutor(8) as is_: parca = [p for l in is_.map(lambda t: list(oku(t)), dosyalar) for p in l]
        self.yer, self.h = (np.concatenate([p[i] for p in parca]) for i in (0, 1))
        self.agac = shapely.STRtree(shapely.polygons(self.yer))

    def __call__(self, q, h):
        """q noktalarında h'ye en yakın yol yüzeyi; yol yoksa NaN."""
        i, j = self.agac.query(shapely.points(q), predicate='dwithin', distance=YAKIN)
        n, (a, b, c) = q[i], self.yer[j].transpose(1, 0, 2)
        alan = capraz(b - a, c - a)
        w = np.stack([capraz(b - n, c - n), capraz(c - n, a - n), capraz(a - n, b - n)], 1) / np.where(np.abs(alan) < 1e-6, np.inf, alan)[:, None]
        ic = w.min(1)
        w = np.clip(w, 0, 1) + 1e-9
        z = (self.h[j] * w).sum(1) / w.sum(1)
        sonuc = np.full(len(q), np.nan)
        s = np.lexsort((np.abs(z - h[i]) + 10 * (ic < -1e-6), i))      # önce noktayı içeren üçgen, sonra yüksekliği en yakın olan
        i, ilk = np.unique(i[s], return_index=True)
        sonuc[i] = z[s][ilk]
        return sonuc


class Fark:
    """noktalar() önce bütün noktaları toplar, sonra hazır kaymaları geri verir."""
    kotlu = True

    def __init__(self): self.q, self.kay, self.ad = {}, None, None

    def kayma(self, x, y, h):
        if self.kay is None:
            self.q[self.ad] = np.stack([x, y], 1), h.astype(float)
            return np.zeros(len(x))
        return self.kay[self.ad]

    def hesapla(self, yeni, eski):
        adlar = list(self.q)
        q, h = (np.concatenate([self.q[a][i] for a in adlar]) for i in (0, 1))
        kay, bagli = np.zeros(len(q)), np.zeros(len(q), bool)
        z11 = (q // 2).astype(int)
        for k in np.unique(z11, axis=0):
            ad, s = '%d-%d' % tuple(k), np.where((z11 == k).all(1))[0]
            if ad not in yeni or ad not in eski: continue
            e = eski[ad]()(q[s] * METRE, h[s])
            y = yeni[ad]()(q[s] * METRE, np.where(np.isnan(e), h[s], e))
            var = ~np.isnan(e) & ~np.isnan(y) & (np.abs(h[s] - e) < 1.5)
            kay[s[var]], bagli[s[var]] = (y - e)[var], True
        self.kay = dict(zip(adlar, np.split(kay, np.cumsum([len(self.q[a][0]) for a in adlar])[:-1])))
        return kay, bagli


def main():
    if len(sys.argv) not in (5, 6) or sys.argv[1] not in BOLGELER:
        sys.exit('Kullanım: <dünya projesi>/.venv/Scripts/python -B yol.py <bölge> <dünya projesi kökü> <gltfpack.exe> <yedek klasörü> [hazır çıktı klasörü]')
    bolge, dunya, paket, yedek = sys.argv[1], Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
    kok = Path(__file__).resolve().parents[1] / 'regions' / bolge / 'dunya' / 'tr'
    gecici = Path(tempfile.mkdtemp())
    hazir = Path(sys.argv[5]) if len(sys.argv) == 6 else gecici / 'uretilen'
    if not all((hazir / k / 'tileset.json').is_file() for k in KATMANLAR):
        uret(dunya, kok / 'surface', hazir, ','.join(sorted(p.name for p in (kok / 'roads' / '11').iterdir())))

    def bol(klasor):
        d = {}
        for yol, m, _ in karolar(klasor / 'roads' / 'tileset.json', HER_YER): d.setdefault(yol.parent.name if yol.parent.name != '11' else yol.stem, []).append((yol, m))
        return {k: (lambda v=v: Yuzey(paket, gecici, v)) for k, v in d.items()}

    fark, yazilacak = Fark(), []
    dosyalar = [(k, yol) for k in NOKTALAR for yol in (kok / k).rglob('13/*.bin')]
    for _, fark.ad in dosyalar: noktalar(fark.ad, fark)
    kay, bagli = fark.hesapla(bol(hazir), bol(kok))
    print(f'{len(kay)} nokta, {bagli.sum()} yola bağlı; kayma ortanca {np.median(np.abs(kay[bagli])):.2f} m, %99 {np.percentile(np.abs(kay[bagli]), 99):.2f} m', flush=True)
    for k, fark.ad in dosyalar:
        yeni = noktalar(fark.ad, fark) if fark.ad in fark.q else None
        if yeni is not None: yazilacak.append((fark.ad, bytes(yeni)))

    kopya = []
    for k in KATMANLAR:
        agac = json.loads((hazir / k / 'tileset.json').read_text(encoding='utf-8'))
        budama = Budama(sinirlar(BOLGELER[bolge]), None)
        agac['root'] = budama.dal(agac['root'], agac['root'].get('refine', 'ADD'), hazir / k)
        kopya += [(p, kok / k / p.relative_to(hazir / k)) for p in budama.dosyalar]
        yazilacak.append((kok / k / 'tileset.json', json.dumps(agac, separators=(',', ':')).encode()))
        eski = {p for p in (kok / k).rglob('*.glb')}
        print(f'{k}: {len(budama.dosyalar)} karo (eskiden {len(eski)})', flush=True)
    for y in {*(y for y, _ in yazilacak), *(p for k in KATMANLAR for p in (kok / k).rglob('*.glb'))}:
        s = yedek / y.relative_to(kok)
        s.parent.mkdir(parents=True, exist_ok=True)
        if not s.exists(): shutil.copy2(y, s)
    for k in KATMANLAR:
        for y in (kok / k).rglob('*.glb'): y.unlink()         # yedeklendi; yenisinde bulunmayan karo kalmasın
    for p, y in kopya:
        y.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, y)
    for y, v in yazilacak: y.write_bytes(v)
    shutil.rmtree(gecici)
    print(f'{len(kopya)} karo ve {len(yazilacak) - len(KATMANLAR)} nokta dosyası yazıldı')


if __name__ == '__main__': main()
