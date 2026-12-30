# Sokak lambalarının ve apron projektörlerinin yerini çıkarır: oyun, kameranın yakınındakilere gerçek ışık koyar (TRLamps).
# Lambalar ışık havuzu karolarından, projektörler apron yüzeyinden okunur. Yollar ya da havalimanı yeniden kurulunca
# (yol.py, kenar.py, pist.py, pist_kenar.py) yeniden çalıştırılır.
# Kullanım: python lamba.py <bölge> <gltfpack.exe>
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from bina_ayikla import YUKARI, dizi, glb_oku, karolar, matris
from kenar import HER_YER


GOZ = np.array([64.0, 52.0])         # projektör aralığı, m


def boylam_enlem(p):
    """ECEF -> boylam, enlem (derece), elipsoit yüksekliği."""
    a, f = 6378137.0, 1 / 298.257223563
    e2, b = f * (2 - f), a * (1 - f)
    r = np.hypot(p[:, 0], p[:, 1])
    t = np.arctan2(p[:, 2] * a, r * b)
    enlem = np.arctan2(p[:, 2] + e2 / (1 - e2) * b * np.sin(t) ** 3, r - e2 * a * np.cos(t) ** 3)
    return np.degrees(np.arctan2(p[:, 1], p[:, 0])), np.degrees(enlem), r / np.cos(enlem) - a / np.sqrt(1 - e2 * np.sin(enlem) ** 2)


def oku(is_kaydi):
    yol, m, gecici, arac = is_kaydi
    acik = gecici / ('_'.join(yol.parts[-3:]))
    s = subprocess.run([arac, '-i', str(yol), '-o', str(acik), '-kv', '-km', '-kn', '-ke', '-noq'], capture_output=True, text=True)
    if s.returncode: raise SystemExit(f'{yol}: {s.stderr or s.stdout}')
    j, b = glb_oku(acik)
    acik.unlink()
    cikan = []
    for n in j['nodes']:
        if 'mesh' not in n: continue
        for p in j['meshes'][n['mesh']]['primitives']:
            u = p['attributes']
            uv, boy = dizi(j, b, u['TEXCOORD_0']), dizi(j, b, u['TEXCOORD_1'])[:, 1] * 20
            yer = np.c_[dizi(j, b, u['POSITION']), np.ones(len(uv))] @ (m @ YUKARI @ matris(n)).T
            # Havuzun ortası (0,0) ile yolun karşı yanına bakan kenar ortası (0,1) aynı üçgende geçer.
            for ucgen in dizi(j, b, p['indices']).reshape(-1, 3):
                c = uv[ucgen]
                o, k = np.flatnonzero(np.abs(c).sum(1) < 0.01), np.flatnonzero(np.abs(c - (0, 1)).sum(1) < 0.01)
                if len(o) and len(k): cikan.append((*yer[ucgen[o[0]], :3], *yer[ucgen[k[0]], :3], boy[ucgen[o[0]]]))
    return cikan


def projektorler(yol, m):
    """Apron ışıkları: yerleri, gücü ve tonu M_Airport'un gece ışığıyla (pist_malzemesi.py) aynı sayılardan çıkar."""
    j, b = glb_oku(yol)
    n = next(n for n in j['nodes'] if 'mesh' in n)
    p = j['meshes'][n['mesh']]['primitives'][0]
    u = p['attributes']
    uv = dizi(j, b, u['TEXCOORD_0']).astype(float)
    yer = np.c_[dizi(j, b, u['POSITION']), np.ones(len(uv))] @ (m @ YUKARI @ matris(n)).T
    sinif = np.round(dizi(j, b, u['TEXCOORD_1'])[:, 0])
    cikan = {}
    for ucgen in dizi(j, b, p['indices']).reshape(-1, 3):
        if sinif[ucgen[0]] != 3: continue
        q = uv[ucgen]
        t = np.linalg.det(np.c_[q, np.ones(3)])
        if abs(t) < 1e-6: continue
        alt, ust = np.floor(q.min(0) / GOZ).astype(int) - 1, np.floor(q.max(0) / GOZ).astype(int) + 1
        for x in range(alt[0], ust[0] + 1):
            for y in range(alt[1], ust[1] + 1):
                h = ((x + 4096) * 73856093 & 0xffffffff) ^ ((y + 4096) * 19349663 & 0xffffffff)
                h ^= h >> 13
                h = h * 0x5bd1e995 & 0xffffffff
                h ^= h >> 15
                k1, k2, k3 = (h & 1023) / 1024, (h >> 10 & 1023) / 1024, (h >> 20 & 1023) / 1024
                if k1 < 0.10: continue            # sönük projektör
                s = (np.array([x, y]) + 0.5 + (np.array([k2, k3]) - 0.5) * 0.45) * GOZ
                pay = np.linalg.solve(np.vstack([q.T, np.ones(3)]), [*s, 1])
                if pay.min() >= -1e-6: cikan[x, y] = (*(pay @ yer[ucgen, :3]), 24.0, 0.22 * (0.55 + 0.65 * k2), 2 if k3 >= 0.35 else 1)
    return list(cikan.values())


def main():
    if len(sys.argv) != 3: sys.exit('Kullanım: python lamba.py <bölge> <gltfpack.exe>')
    kok = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr'
    gecici = Path(tempfile.mkdtemp())
    with ThreadPoolExecutor(6) as is_:
        bulunan = [k for t in is_.map(oku, [(y, m, gecici, sys.argv[2]) for y, m, _ in karolar(kok / 'lamplight' / 'tileset.json', HER_YER)]) for k in t]
    d = np.array(bulunan)
    orta, kenar, boy = d[:, :3], d[:, 3:6], d[:, 6]
    yon = kenar - orta
    yon /= np.linalg.norm(yon, axis=1)[:, None]
    bas = orta - yon * (0.25 * boy)[:, None]            # armatür havuzun ortasından direğe doğru çeyrek boy geride
    _, tek = np.unique(np.round(bas).astype(np.int64), axis=0, return_index=True)
    bas, boy = bas[tek], boy[tek]
    b, e, h = boylam_enlem(bas)
    apron = np.array([k for y, m, _ in karolar(kok / 'airports' / 'tileset.json', HER_YER) if not y.stem.endswith('-far') for k in projektorler(y, m)])
    ab, ae, ah = boylam_enlem(apron[:, :3])
    kayit = np.zeros(len(b) + len(ab), [('boylam', '<f8'), ('enlem', '<f8'), ('yer', '<f4'), ('boy', '<f4'), ('guc', '<f4'), ('ton', '<f4')])
    for ad, lamba, projektor in (('boylam', b, ab), ('enlem', e, ae), ('yer', h - 0.34, ah), ('boy', boy, apron[:, 3]), ('guc', 1.0, apron[:, 4]), ('ton', 0, apron[:, 5])):
        kayit[ad][:len(b)], kayit[ad][len(b):] = lamba, projektor
    (kok / 'lambalar.bin').write_bytes(struct.pack('<4sI', b'LAMB', len(kayit)) + kayit.tobytes())
    print(f'{len(b)} lamba, {len(ab)} apron projektörü, boy {boy.min():.1f}-{boy.max():.1f} m, yer {h.min():.0f}-{h.max():.0f} m')


if __name__ == "__main__": main()
