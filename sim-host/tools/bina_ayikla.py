# Pist, taksi yolu ve apron üstüne düşen binaları karolardan siler. Uydudan çıkarılmış bina verisi parlak betonu bina sanabiliyor.
# Kullanım: python bina_ayikla.py <bölge> <gltfpack.exe>   (numpy, shapely ister; tekrar çalıştırılabilir)
import json
import subprocess
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np
import shapely
from shapely import STRtree, points
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

BAHCE = 18.0        # m; binanın çevresindeki duvar ve çim en çok bu kadar uzaktadır
PAY = ((0.03, (0, 1, 2, 7)), (0.25, (3,)))  # ayak izinin bu kadarı pistte, taksi yolunda, omuzda ya da apronda ise bina yoktur
YUKARI = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)  # glTF y yukarı, karo z yukarı


def glb_oku(yol):
    v = Path(yol).read_bytes()
    n = struct.unpack_from('<I', v, 12)[0]
    return json.loads(v[20:20 + n]), bytearray(v[28 + n:])


def glb_yaz(yol, j, ikili):
    ikili = bytes(ikili) + b'\0' * (-len(ikili) % 4)
    j['buffers'][0]['byteLength'] = len(ikili)
    m = json.dumps(j, separators=(',', ':')).encode()
    m += b' ' * (-len(m) % 4)
    Path(yol).write_bytes(struct.pack('<III', 0x46546C67, 2, 28 + len(m) + len(ikili)) + struct.pack('<II', len(m), 0x4E4F534A) + m + struct.pack('<II', len(ikili), 0x4E4942) + ikili)


def dizi(j, ikili, sira):
    a = j['accessors'][sira]
    g = j['bufferViews'][a['bufferView']]
    tur = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a['componentType']]
    en = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
    adim = g.get('byteStride', en * tur().itemsize)
    return np.lib.stride_tricks.as_strided(np.frombuffer(ikili, tur, offset=g.get('byteOffset', 0) + a.get('byteOffset', 0)), (a['count'], en), (adim, tur().itemsize))


def matris(n):
    if 'matrix' in n: return np.array(n['matrix'], float).reshape(4, 4).T
    m = np.eye(4)
    x, y, z, w = n.get('rotation', (0, 0, 0, 1))
    m[:3, :3] = np.array([[1 - 2 * (y*y + z*z), 2 * (x*y - z*w), 2 * (x*z + y*w)], [2 * (x*y + z*w), 1 - 2 * (x*x + z*z), 2 * (y*z - x*w)],
                          [2 * (x*z - y*w), 2 * (y*z + x*w), 1 - 2 * (x*x + y*y)]]) * np.array(n.get('scale', (1, 1, 1)))
    m[:3, 3] = n.get('translation', (0, 0, 0))
    return m


def karolar(json_yolu, kutu, m=np.eye(4)):
    """Kutuyla kesişen içerik karoları, dünya dönüşümleri ve sınırları."""
    j = json.loads(Path(json_yolu).read_text(encoding='utf-8'))

    def gez(t, m):
        r = t.get('boundingVolume', {}).get('region')
        if r and (r[0] > kutu[2] or r[2] < kutu[0] or r[1] > kutu[3] or r[3] < kutu[1]): return
        if 'transform' in t: m = m @ np.array(t['transform'], float).reshape(4, 4).T
        uri = t.get('content', {}).get('uri')
        if uri:
            yol = Path(json_yolu).parent / uri
            if uri.endswith('.json'): yield from karolar(yol, kutu, m)
            elif yol.is_file(): yield yol, m, r
        for c in t.get('children', []): yield from gez(c, m)
    yield from gez(j['root'], m)


class Duzlem:
    """Havalimanının yerel doğu-kuzey düzlemi; karonun kendi dönüşümünden."""
    def __init__(self, m): self.ters = np.linalg.inv(m)

    def __call__(self, m, p): return (np.c_[p, np.ones(len(p))] @ (self.ters @ m @ YUKARI).T)[:, :2]


def ucgenler(j, ikili):
    for n in j['nodes']:
        if 'mesh' not in n: continue
        for p in j['meshes'][n['mesh']]['primitives']:
            yield p, matris(n), dizi(j, ikili, p['attributes']['POSITION'])[:, :3].astype(float), dizi(j, ikili, p['indices'])


def kumeler(p, u):
    """Köşe konumu ortak üçgenler tek binadır."""
    kose = np.unique(np.round(p, 1), axis=0, return_inverse=True)[1].reshape(-1)[u]
    ata = np.arange(kose.max() + 1)
    while True:
        en = ata[kose].min(1)
        yeni = ata.copy()
        for i in range(3): np.minimum.at(yeni, ata[kose[:, i]], en)
        yeni = yeni[yeni]
        if (yeni == ata).all(): return ata[kose[:, 0]]
        ata = yeni


def main():
    if len(sys.argv) != 3: sys.exit('Kullanım: python bina_ayikla.py <bölge> <gltfpack.exe>')
    kok = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr'
    alanlar = json.loads((kok / 'airports' / 'flatten.json').read_text(encoding='utf-8'))
    gecici = Path(tempfile.mkdtemp())

    def paketle(girdi, cikti, *ek):
        s = subprocess.run([sys.argv[2], '-i', str(girdi), '-o', str(cikti), *ek], capture_output=True, text=True)
        if s.returncode: raise SystemExit(f'{girdi}: {s.stderr or s.stdout}')

    for a in alanlar:
        kaynak = kok / 'airports' / f"{a['icao']}.glb"
        if not kaynak.is_file(): continue
        b = np.radians(np.vstack([np.array(h) for h in a['polygons']]))
        kutu = (*b.min(0), *b.max(0))
        zemin = next(m for yol, m, _ in karolar(kok / 'airports' / 'tileset.json', kutu) if yol == kaynak)
        duz = Duzlem(zemin)
        j, ikili = glb_oku(kaynak)
        _, _, p, u = next(ucgenler(j, ikili))
        sinif = np.round(dizi(j, ikili, j['meshes'][0]['primitives'][0]['attributes']['TEXCOORD_1'])[:, 0]).astype(int)
        u, q = u.reshape(-1, 3), duz(zemin, p)
        kaplama = [(pay, unary_union([Polygon(q[t]) for t in u[np.isin(sinif[u[:, 0]], tur)]])) for pay, tur in PAY]
        isler = [(k, yol, m) for k in ('buildings_opt', 'facades', 'prefabs_opt') for yol, m, _ in karolar(kok / k / 'tileset.json', kutu)]
        acik = {}
        for i, (_, yol, _) in enumerate(isler):
            acik[yol] = gecici / f'{i}.glb'
            paketle(yol, acik[yol], '-noq', '-km', '-kn', '-kv')
        silinen, kalan = [], []
        for k, yol, m in isler:  # önce ayrıntılı bina karoları: hangi binalar kaplamada
            if k != 'buildings_opt' or '/ek/' not in yol.as_posix(): continue
            j, ikili = glb_oku(acik[yol])
            for _, d, p, u in ucgenler(j, ikili):
                u = u.reshape(-1, 3)
                q, kume = duz(m, p @ d[:3, :3].T + d[:3, 3]), kumeler(p, u)
                for n in np.unique(kume):
                    iz = MultiPoint(q[u[kume == n].ravel()]).convex_hull
                    if iz.area > 4: (silinen if any(iz.intersection(k).area > pay * iz.area for pay, k in kaplama) else kalan).append(iz.buffer(1.5))
        if not silinen: print(a['icao'], 'temiz'); continue
        agac, diger, toplam = STRtree(silinen), STRtree(kalan), 0
        for k, yol, m in isler:
            j, ikili = glb_oku(acik[yol])
            adet = 0
            for _, d, p, u in ucgenler(j, ikili):
                t = u.reshape(-1, 3)
                orta = duz(m, p @ d[:3, :3].T + d[:3, 3])[t].mean(1)
                orta = points(orta)
                vur = np.unique(agac.query(orta, predicate='within')[0])
                if k == 'facades':  # bahçe duvarı da gider: en yakın binası silinmişse
                    (i, _), uzak = agac.query_nearest(orta, max_distance=BAHCE, return_distance=True, all_matches=False)
                    yakin = diger.nearest(orta[i])
                    vur = np.union1d(vur, i[uzak < shapely.distance(orta[i], diger.geometries[yakin])])
                for v in vur: u.reshape(-1)[v * 3 + 1:v * 3 + 3] = u.reshape(-1)[v * 3]
                adet += len(vur)
            if not adet: continue
            glb_yaz(acik[yol], j, ikili)
            paketle(acik[yol], yol, '-cc', '-vpf', '-vp', '16', '-vtf', '-vt', '16', '-vn', '10', '-kv', '-ke', '-kn', '-km')
            toplam += adet
        print(f"{a['icao']}: {len(silinen)} bina, {toplam} üçgen silindi")


if __name__ == '__main__': main()
