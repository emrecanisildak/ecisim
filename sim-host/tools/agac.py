# Sokak ağaçlarına uzak kademe ekler: hazır karolarda şehirdeki her ağaç, kaç km ötede olursa olsun 200 üçgenle çiziliyordu.
# z14 karosu 8 üçgenlik kartlarla (üç çapraz, bir üst) başlar, 800 m'den yakında z16'ya bölünür, 300 m'den yakında bugünkü modele geçer.
# kenar.py'den sonra çalıştırılır (yer değiştiren ağaçları okur); dünya projesi yalnız okunur. İkinci çalıştırma bir şey değiştirmez.
# Kullanım: python -B agac.py <bölge> <dünya projesi kökü> <gltfpack.exe> <yedek klasörü>   (numpy, pillow ister)
import json
import math
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from bina_ayikla import YUKARI, dizi, glb_oku, karolar, matris
from kenar import HER_YER, ecef, karo_yeri, yukseklik

TURLER = {180: 'akasya', 184: 'karacam', 200: 'ihlamur', 216: 'cinar', 156: 'kavak', 212: 'sedir'}     # yakın modelin üçgen sayısı
UZAK, INCE = 14, 16
HATA = {UZAK: 14.0, INCE: 5.0}      # m; ekranda 16 piksel eşiğinde uzaklık bunun 60 katı


def carp(a, b):
    """Dörtlü çarpımı (x, y, z, w)."""
    ax, ay, az, aw = np.moveaxis(a, -1, 0)
    bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


def eksenler(x, y, z):
    """Karonun ortası (ECEF) ve orada doğu-kuzey-yukarı eksenleri."""
    b, e = math.radians((x + 0.5) / 2 ** z * 360 - 180), math.atan(math.sinh(math.pi * (1 - 2 * (y + 0.5) / 2 ** z)))
    m = np.eye(4)
    m[:3, :3] = np.array([[-math.sin(b), -math.sin(e) * math.cos(b), math.cos(e) * math.cos(b)], [math.cos(b), -math.sin(e) * math.sin(b), math.cos(e) * math.sin(b)], [0, math.cos(e), math.sin(e)]])
    m[:3, 3] = ecef(np.array([x + 0.5]), np.array([y + 0.5]), z, 0.0)[0]
    return m


def sinir(x, y, z, alt, ust):
    def enlem(v): return math.atan(math.sinh(math.pi * (1 - 2 * v / 2 ** z)))
    def boylam(v): return v / 2 ** z * 2 * math.pi - math.pi
    return [boylam(x), enlem(y + 1), boylam(x + 1), enlem(y), alt, ust]


def main():
    if len(sys.argv) != 5: sys.exit('Kullanım: python -B agac.py <bölge> <dünya projesi kökü> <gltfpack.exe> <yedek klasörü>')
    kok = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr' / 'streettrees'
    dunya, yedek, gecici = Path(sys.argv[2]), Path(sys.argv[4]), Path(tempfile.mkdtemp())
    if (kok / 'yakin').is_dir(): return print('ağaçların uzak kademesi zaten var')
    sys.path.insert(0, str(dunya / 'Tools'))
    import instancing
    kit = instancing.Kit(dunya / 'Assets/Kits/trees/trees.glb', dunya / 'Assets/Kits/trees/trees.kit.json')
    boy = {n: p['height'] for n, p in kit.meta['parts'].items()}

    def paketle(girdi, cikti, *ek):
        s = subprocess.run([sys.argv[3], '-i', str(girdi), '-o', str(cikti), *ek], capture_output=True, text=True)
        if s.returncode: raise SystemExit(f'{girdi}: {s.stderr or s.stdout}')

    def oku(t):
        """Karodaki her ağaç: tür, ECEF konum, düşey eksende dönüş, ölçek."""
        yol, m, _ = t
        acik = gecici / ('_'.join(yol.relative_to(kok).parts))
        paketle(yol, acik, '-noq', '-kn', '-km')
        j, b = glb_oku(acik)
        cikti = []
        for n in j['nodes']:
            if 'mesh' not in n: continue
            p, = j['meshes'][n['mesh']]['primitives']
            o = n['extensions']['EXT_mesh_gpu_instancing']['attributes']
            q = np.array(dizi(j, b, o['ROTATION'])).astype(float)
            q /= np.linalg.norm(q, axis=1, keepdims=True)
            d = m @ YUKARI @ matris(n)
            yer = dizi(j, b, o['TRANSLATION']).astype(float) @ d[:3, :3].T + d[:3, 3]
            cikti.append((TURLER[j['accessors'][p['indices']]['count'] // 3], yer, carp(np.broadcast_to(np.array(n.get('rotation', (0, 0, 0, 1)), float), q.shape), q), dizi(j, b, o['SCALE'])[:, 0].astype(float) * np.array(n.get('scale', (1, 1, 1)))[0]))
        return cikti

    def yaz(klasor, z, x, y, parca, satirlar):
        """Ağaçları karonun kendi eksenlerinde yazar; {ad: (konum, dönüş, ölçek)}."""
        e = eksenler(x, y, z)
        geri = np.linalg.inv(e @ YUKARI)
        ornek = {k: [tuple(v) for v in np.hstack([(p @ geri[:3, :3].T + geri[:3, 3]), q, np.repeat(s[:, None], 3, 1)])] for k, (p, q, s) in satirlar.items()}
        ham, cikti = gecici / f'{klasor}-{x}-{y}.ham.glb', gecici / 'yeni' / klasor / f'{x}-{y}.glb'
        cikti.parent.mkdir(parents=True, exist_ok=True)
        instancing.write_glb(ham, kit, {parca(k): v for k, v in ornek.items()}, double_sided=True, alpha_mask=True)
        paketle(ham, cikti, '-cc')
        ham.unlink()
        return {'transform': e.T.reshape(-1).tolist(), 'content': {'uri': f'{klasor}/{x}-{y}.glb'}}

    with ThreadPoolExecutor(6) as is_:
        ham = [a for c in is_.map(oku, list(karolar(kok / 'tileset.json', HER_YER))) for a in c]
        tur = np.concatenate([np.full(len(p), t, object) for t, p, _, _ in ham])
        yer, don, olcek = (np.concatenate([h[i] for h in ham]) for i in (1, 2, 3))
        yuk = yukseklik(yer)
        gx, gy = karo_yeri(yer, INCE)
        karo = np.stack([gx, gy], 1).astype(int)
        print(f'{len(yer)} ağaç: ' + ', '.join(f'{k} {(tur == k).sum()}' for k in np.unique(tur)), flush=True)

        def kume(sec, uzak):
            cikti = {}
            for t in np.unique(tur[sec]):
                s = sec[tur[sec] == t]
                cikti[t] = yer[s], don[s], olcek[s] * (boy[t + '_near'] / boy[t] if uzak else 1)
            return cikti
        def grupla(z):
            g = defaultdict(list)
            for i, k in enumerate(map(tuple, karo >> (INCE - z))): g[k].append(i)
            return {k: np.array(v) for k, v in g.items()}
        ust, alt = grupla(UZAK), grupla(INCE)
        def bolge(z, k, s): return {'region': sinir(*k, z, float(yuk[s].min()) - 2, float(yuk[s].max()) + 25)}

        def ince_karo(t):
            k, s = t
            yakin = {'boundingVolume': bolge(INCE, k, s), 'geometricError': 0.0, **yaz('yakin', INCE, *k, lambda a: a + '_near', kume(s, False))}
            return k, {'boundingVolume': bolge(INCE, k, s), 'geometricError': HATA[INCE], 'refine': 'REPLACE', **yaz('orta', INCE, *k, lambda a: a, kume(s, True)), 'children': [yakin]}
        ince = dict(is_.map(ince_karo, alt.items()))

        def ust_karo(t):
            k, s = t
            return k, {'boundingVolume': bolge(UZAK, k, s), 'geometricError': HATA[UZAK], 'refine': 'REPLACE', **yaz('uzak', UZAK, *k, lambda a: a, kume(s, True)),
                       'children': [v for (x, y), v in ince.items() if (x >> (INCE - UZAK), y >> (INCE - UZAK)) == k]}
        kaba = dict(is_.map(ust_karo, ust.items()))

    ts = json.loads((kok / 'tileset.json').read_text(encoding='utf-8'))
    grup = defaultdict(list)
    for (x, y), v in kaba.items(): grup[x >> 3, y >> 3].append(v)
    ts['root']['children'] = []
    for (x, y), v in grup.items():
        r = np.array([q['boundingVolume']['region'] for q in v])
        ts['root']['children'].append({'boundingVolume': {'region': [*r[:, :2].min(0), *r[:, 2:4].max(0), r[:, 4].min(), r[:, 5].max()]}, 'geometricError': 60.0, 'refine': 'ADD', 'children': v})

    # eski karolar yedeğe, yenileri yerine
    y = yedek / 'streettrees_tek'
    y.mkdir(parents=True, exist_ok=True)
    if not (y / 'tileset.json').exists(): shutil.copy2(kok / 'tileset.json', y / 'tileset.json')
    for k in ('13', '14'):
        if not (kok / k).is_dir(): continue
        shutil.copytree(kok / k, y / k, dirs_exist_ok=True)
        for f in (kok / k).glob('*.glb'): f.unlink()
    for k in ('uzak', 'orta', 'yakin'): shutil.copytree(gecici / 'yeni' / k, kok / k)
    (kok / 'tileset.json').write_text(json.dumps(ts, separators=(',', ':')), encoding='utf-8')
    print(f'{len(kaba)} uzak, {len(ince)} orta ve yakın karo yazıldı')
    shutil.rmtree(gecici, ignore_errors=True)


if __name__ == '__main__': main()
