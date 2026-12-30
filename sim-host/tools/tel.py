# Elektrik teli ve yol korkuluğu karolarını kaynağından yuvarlamadan yeniden üretir: hazır karolarda köşeler 0,3-0,5 m adıma
# oturduğu için 10 cm'lik tel kırık ve kalın görünüyordu. kenar.py'den önce çalıştırılır; dünya projesi yalnız okunur.
# Kullanım: python -B tel.py <bölge> <dünya projesi kökü> <gltfpack.exe>   (numpy, shapely, pillow ister)
import multiprocessing
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from bina_ayikla import dizi, glb_oku, glb_yaz


class Sirali:
    """Üreticinin süreç havuzu yerine: yolları değiştirilmiş modül alt sürece geçmez."""
    def __init__(self, *_, **__): pass
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def imap_unordered(self, f, isler, chunksize=1): return map(f, isler)


def kose_normali(yol):
    """Borunun her köşesine eksenden dışarı bakan normal yazar; malzeme teli onunla kalınlaştırır (Araclar/tel_malzemesi.py)."""
    j, b = glb_oku(yol)
    o = j['meshes'][0]['primitives'][0]
    p, n = dizi(j, b, o['attributes']['POSITION']), dizi(j, b, o['attributes']['NORMAL'])
    u = dizi(j, b, o['indices']).reshape(-1, 3).astype(int)
    boy = np.stack([np.linalg.norm(p[u[:, i]] - p[u[:, (i + 1) % 3]], axis=1) for i in range(3)], 1)
    k = boy.argmin(1)                                   # üçgenin kısa kenarı borunun kesitindedir
    s = np.arange(len(u))
    i1, i2, kisa = u[s, k], u[s, (k + 1) % 3], boy[s, k][:, None]
    yuz = n[i1].astype(float)
    yuz /= np.linalg.norm(yuz, axis=1, keepdims=True)
    eksen = (p[i1] + p[i2]) / 2 - yuz * kisa / 2
    for i in (i1, i2): n[i] = (p[i] - eksen) / np.maximum(np.linalg.norm(p[i] - eksen, axis=1, keepdims=True), 1e-6)
    glb_yaz(yol, j, b)


def main():
    if len(sys.argv) != 4: sys.exit('Kullanım: python -B tel.py <bölge> <dünya projesi kökü> <gltfpack.exe>')
    kok = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr'
    dunya, paket, gecici = Path(sys.argv[2]), sys.argv[3], Path(tempfile.mkdtemp())
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(dunya / 'Tools'))
    multiprocessing.Pool = Sirali
    import build_barriers as korkuluk
    import build_power as hat
    asil = subprocess.run
    subprocess.run = lambda a, **k: asil([*a, '-noq'] if '-cc' in a and '/power/' not in Path(a[4]).as_posix() else a, **k)
    karolar = lambda k: [p for p in (kok / k).glob('*/*.glb')]
    # tel: yalnız bölgenin ve komşu z11 karolarının çizgileri okunur
    ad = {p.stem for k in ('power', 'powerwires') for p in karolar(k)}
    z11 = {(int(a) // 2 + i, int(b) // 2 + j) for a, b in (s.split('-') for s in ad) for i in (-1, 0, 1) for j in (-1, 0, 1)}
    (gecici / 'cizgi').mkdir()
    for x, y in z11:
        f = hat.SRC / f'{x}-{y}.ndjson'
        if f.is_file(): shutil.copy2(f, gecici / 'cizgi' / f.name)
    hat.SRC, hat.OUT_T, hat.OUT_W = gecici / 'cizgi', gecici / 'power', gecici / 'powerwires'
    sys.argv = ['build_power', '--only', ','.join(sorted(ad))]
    hat.main()
    korkuluk.OUT = gecici / 'barriers'
    sys.argv = ['build_barriers', '--only', ','.join(sorted({'%d-%d' % tuple(int(v) // 4 for v in p.stem.split('-')) for p in karolar('barriers')}))]
    korkuluk.main()
    subprocess.run = asil
    adet = 0
    for k in ('powerwires', 'barriers'):
        for yol in karolar(k):
            yeni = gecici / yol.relative_to(kok)
            if not yeni.is_file(): continue             # kaynağı değişmiş karo eskisiyle kalır
            ham = gecici / 'ham.glb'
            asil([paket, '-i', str(yeni), '-o', str(ham), '-noq', '-kv', '-km', '-kn'], check=True, capture_output=True)
            if k == 'powerwires': kose_normali(ham)
            bicim = ['-noq'] if k == 'powerwires' else ['-vpf', '-vp', '16', '-vtf', '-vt', '16']
            asil([paket, '-i', str(ham), '-o', str(yol), '-cc', '-kv', '-km', '-kn', *bicim], check=True, capture_output=True)
            adet += 1
    shutil.rmtree(gecici)
    print(f'{adet} karo yazıldı')


if __name__ == '__main__': main()
