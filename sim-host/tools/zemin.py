# Arazinin zemin ağırlıklarını (çim, bozkır, toprak, sert zemin) gerçeğe uydurur. OSM'de "sanayi" ya da "askerî alan" diye çizilen boş bozkır
# beton parsellerle kaplanıyordu: sert zemin yalnızca yapılaşmış yerin çevresinde kalır. Doğal yerde toprağın payı uydu görüntüsünün
# parlaklığından gelir: açık düzlükler, izler ve kuru yataklar toprak, koyu yerler ot alır.
# Kullanım: python zemin.py <bölge> <MapServer klasörü> <gltfpack.exe> [x-y ...]   (numpy, pillow, scipy ister; kaynağa yazmaz)
# Çıktı: dunya/tr/base_opt/12/*.glb içindeki ağırlık dokusu. İlk hâli regions/<bölge>/yedek/zemin altında kalır, her çalıştırma oradan başlar;
# kenar.py yeniden çalıştıysa o klasör eskimiştir.
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from bina_ayikla import glb_oku, glb_yaz
from bolge import BOLGELER

N, PAY = 1024, 64   # karo pikseli (~7,5 m) ve komşulardan alınan kenar; süzgeçler karo sınırında kesilmesin
KIR = 512           # yerleşimsiz karoda ağırlık dokusu bu boyda yeter
TARLA, KENT = 40, 50
# WorldCover sınıfı -> çim, bozkır, toprak, sert
SINIF = {10: (.35, .25, .40, 0), 20: (0, .60, .40, 0), 30: (0, .75, .25, 0), TARLA: (0, .50, .50, 0), KENT: (.10, .30, .45, .15), 60: (0, .15, .85, 0),
         70: (0, 0, 1, 0), 80: (0, 0, 1, 0), 90: (.5, .5, 0, 0), 95: (.5, .5, 0, 0), 100: (0, .8, .2, 0)}
UYDUDAN = (20, 30, 60, 100)    # payı uydudan okunan sınıflar


def genis(klasor, x, y, uzanti, bos):
    """Karo, komşularından PAY piksel kenarla."""
    o = None
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            yol = klasor / f'{x + i}-{y + j}.{uzanti}'
            if not yol.exists(): continue
            a = np.asarray(Image.open(yol))
            if o is None: o = np.full((3 * N, 3 * N) + a.shape[2:], bos, a.dtype)
            o[(j + 1) * N:(j + 2) * N, (i + 1) * N:(i + 2) * N] = a[:N]
    return o if o is None else o[N - PAY:2 * N + PAY, N - PAY:2 * N + PAY]


def yumusak(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def benek(x, y, boy):
    """Karo sınırında sürekli değer gürültüsü, 0..1."""
    e = np.arange(-PAY, N + PAY)
    gx, gy = np.meshgrid((x * N + e) / boy, (y * N + e) / boy)
    ix, iy = np.floor(gx).astype(np.int64), np.floor(gy).astype(np.int64)
    fx, fy = gx - ix, gy - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    def h(a, b): return np.modf(np.abs(np.sin((a % 9973) * 127.1 + (b % 9973) * 311.7) * 43758.5453))[0]
    return (h(ix, iy) * (1 - fx) + h(ix + 1, iy) * fx) * (1 - fy) + (h(ix, iy + 1) * (1 - fx) + h(ix + 1, iy + 1) * fx) * fy


def agirlik(tr, kaynak, x, y):
    if not (tr / f'cover10/12/{x}-{y}.png').exists(): return None
    ortu = genis(tr / 'cover10/12', x, y, 'png', 0)
    w = np.zeros(ortu.shape + (4,), np.float32)
    w[..., 1] = 1
    for kod, v in SINIF.items(): w[ortu == kod] = v
    renk = genis(tr / 'renk/12', x, y, 'jpg', 0)
    if renk is not None:
        l = (renk.astype(np.float32) / 255) @ np.array([.3, .59, .11], np.float32)
        cevre = ndimage.gaussian_filter(l, 40)
        # hem mutlak parlaklık (tuzlu, kireçli düzlük) hem çevresine göre parlaklık (iz, kuru yatak)
        toprak = np.clip(.12 + .55 * yumusak(.62, .90, l) + 2.4 * (l - cevre), .04, .95)
        ekili = genis(tr / 'ekin/12', x, y, 'png', 1)
        dogal = (np.isin(ortu, UYDUDAN) | (ortu == TARLA) & (ekili == 0 if ekili is not None else False)) & (l > 0)   # sürülmeyen "tarla" bozkırdır
        w[dogal] = np.stack([np.zeros_like(toprak), 1 - toprak, toprak, np.zeros_like(toprak)], -1)[dogal]
    sehir = kaynak / f'sources/tr/urbanw/12/{x}-{y}.png'
    kent = sehir.exists()
    if kent:
        u = np.asarray(Image.open(sehir), np.float32) / 255
        u[..., :3] = np.where(u[..., :3] <= .04045, u[..., :3] / 12.92, ((u[..., :3] + .055) / 1.055) ** 2.4)
        u = np.pad(u, ((PAY, PAY), (PAY, PAY), (0, 0)), 'edge')
        yapi = ndimage.uniform_filter((ortu == KENT).astype(np.float32), 5)        # tek tük piksel yerleşim sayılmaz
        yakin = ndimage.gaussian_filter((yapi > .2).astype(np.float32), 2.0)
        # sınır düz çizgi olmasın: ~60 m ve ~20 m'lik gürültüyle girinti çıkıntı
        m = yumusak(.25, .60, yakin + .30 * (benek(x, y, 8) - .5) + .20 * (benek(x, y, 2.7) - .5))
        park = u[..., 0] > .7            # park, mezarlık, spor sahası
        m = np.where(park, 1, m)[..., None]
        etek = np.clip(4 * m * (1 - m), 0, 1)                                      # yerleşimin eteği çiğnenmiş topraktır
        w = w * (1 - m) + u * m
        w = w * (1 - .5 * etek) + np.array([.02, .13, .80, .05], np.float32) * .5 * etek
    w /= np.maximum(w.sum(-1, keepdims=True), 1e-6)
    w = w[PAY:-PAY, PAY:-PAY]
    if not kent: w = w.reshape(KIR, N // KIR, KIR, N // KIR, 4).mean((1, 3))
    w[..., :3] = np.where(w[..., :3] <= .0031308, w[..., :3] * 12.92, 1.055 * np.maximum(w[..., :3], 1e-9) ** (1 / 2.4) - .055)
    return Image.fromarray(np.clip(w * 255 + .5, 0, 255).astype(np.uint8))


def ktx2(resim, gltfpack):
    """Kanalları koruyan UASTC; gltfpack dokuyu tek üçgenlik bir modelin üstünde sıkıştırır."""
    with tempfile.TemporaryDirectory() as g:
        g = Path(g)
        resim.save(g / 'w.png')
        (g / 'w.bin').write_bytes(struct.pack('<15f', 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1))
        (g / 'w.gltf').write_text(json.dumps({
            'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
            'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'TEXCOORD_0': 1}, 'material': 0}]}], 'buffers': [{'uri': 'w.bin', 'byteLength': 60}],
            'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': 36}, {'buffer': 0, 'byteOffset': 36, 'byteLength': 24}],
            'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': 3, 'type': 'VEC3', 'min': [0, 0, 0], 'max': [1, 1, 0]},
                          {'bufferView': 1, 'componentType': 5126, 'count': 3, 'type': 'VEC2'}],
            'images': [{'uri': 'w.png'}], 'textures': [{'source': 0}], 'materials': [{'pbrMetallicRoughness': {'metallicRoughnessTexture': {'index': 0}}}]}))
        s = subprocess.run([gltfpack, '-i', str(g / 'w.gltf'), '-o', str(g / 'w.glb'), '-km', '-noq', '-tj', '1', '-tu'], capture_output=True, text=True)
        if s.returncode: raise RuntimeError(s.stderr or s.stdout)
        j, b = glb_oku(g / 'w.glb')
        v = j['bufferViews'][j['images'][0]['bufferView']]
        d = bytes(b[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])
        if d[:12] != b'\xabKTX 20\xbb\r\n\x1a\n': raise RuntimeError('KTX2 üretilmedi')
        return d


def degistir(yol, veri):
    j, b = glb_oku(yol)
    doku = j['textures'][j['materials'][0]['emissiveTexture']['index']]
    hedef = j['images'][doku['extensions']['KHR_texture_basisu']['source']]['bufferView']
    yeni = bytearray()
    sinir = sorted(range(len(j['bufferViews'])), key=lambda i: j['bufferViews'][i].get('byteOffset', 0))
    for i in sinir:                                                                # meshopt görünümleri asıl baytlarını uzantıda gösterir
        g = j['bufferViews'][i]
        a = g.get('extensions', {}).get('EXT_meshopt_compression', g)
        p = veri if i == hedef else bytes(b[a.get('byteOffset', 0):a.get('byteOffset', 0) + a['byteLength']])
        yeni += b'\0' * (-len(yeni) % 16)
        a['byteOffset'], a['byteLength'] = len(yeni), len(p)
        yeni += p
    glb_yaz(yol, j, yeni)


def main():
    if len(sys.argv) < 4 or sys.argv[1] not in BOLGELER: sys.exit('Kullanım: python zemin.py <bölge> <MapServer klasörü> <gltfpack.exe> [x-y ...]')
    bolge = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1]
    tr, kaynak, yedek = bolge / 'dunya/tr', Path(sys.argv[2]), bolge / 'yedek/zemin'
    yedek.mkdir(parents=True, exist_ok=True)

    def isle(yol):
        x, y = map(int, yol.stem.split('-'))
        resim = agirlik(tr, kaynak, x, y)
        if resim is None: return 0
        if not (yedek / yol.name).exists(): shutil.copy2(yol, yedek / yol.name)
        gecici = yol.with_suffix('.yeni')
        shutil.copy2(yedek / yol.name, gecici)
        degistir(gecici, ktx2(resim, sys.argv[3]))
        gecici.replace(yol)
        return 1

    karolar = [k for k in sorted((tr / 'base_opt/12').glob('*.glb')) if not sys.argv[4:] or k.stem in sys.argv[4:]]
    with ThreadPoolExecutor(6) as havuz: n = sum(havuz.map(isle, karolar))
    print(f'{n} karonun zemin ağırlığı yenilendi, {len(karolar) - n} karoda arazi sınıfı yok')


if __name__ == '__main__': main()
