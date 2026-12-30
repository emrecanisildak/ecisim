# Uydu görüntüsünden tarla parsellerini çıkarır: hangi tarlada ne ekili, sıralar hangi yönde, bozkırda bitki ne kadar sık.
# Kullanım: python ekin.py <bölge> <MapServer klasörü> [x-y ...]   (numpy, pillow, scikit-image ister; kaynağa yazmaz)
# Çıktı: sim-host/regions/<bölge>/dunya/tr/ekin/12/<x>-<y>.png, 1024 x 2048 gri; üst yarı tür, alt yarı yön ya da sıklık.
#   tür: 0 tarla değil, 1 tahıl, 2 pancar, 3 mısır, 4 ayçiçeği, 5 yonca, 6 nadas, 7 havaalanı
# Görüntünün kendisi de dunya/tr/renk/12/ altına kopyalanır; zemin yakındaki parselleri bu özgün renkle çizer.
#   alt yarı: tarlada sıra yönü (0..255 = 0..180 derece, doğudan kuzeye), başka yerde bitki sıklığı (0 çıplak, 255 sık)
import json
import math
import shutil
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from skimage.filters.rank import majority
from skimage.measure import label
from skimage.morphology import disk, h_minima
from skimage.segmentation import watershed

from bolge import BOLGELER

N = 1024
TARLA, CAYIR = 40, 30
SULU = ((2, 0.36), (3, 0.70), (4, 0.86), (5, 1.0))  # sulu tarlada tür payı, birikimli: Konya pancar ve mısır ovasıdır


def karma(a, b):
    """Parsel kimliğinden [0, 1) sayı; karo sınırındaki parsel iki karoda da benzer çıksın diye konum kaba alınır."""
    h = (a.astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)) ^ (b.astype(np.uint64) * np.uint64(0xC2B2AE3D27D4EB4F))
    h ^= h >> np.uint64(29)
    h *= np.uint64(0xBF58476D1CE4E5B9)
    h ^= h >> np.uint64(32)
    return (h >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def parseller(renk):
    """Komşu tarlaların farkı az, tırtıksız sınırı renk değişiminin sırtındadır: değişim çevreye göre dengelenir, havzaları parseldir."""
    c = ndimage.median_filter(renk, size=(3, 3, 1))
    fark = c - np.stack([ndimage.gaussian_filter(c[..., i], 30) for i in range(3)], -1)
    fark /= np.sqrt(ndimage.gaussian_filter((fark**2).sum(-1), 30))[..., None] + 0.012
    egim = np.sqrt(sum(ndimage.gaussian_gradient_magnitude(fark[..., i], 1.0) ** 2 for i in range(3)))
    p = watershed(egim, label(h_minima(egim, 0.10))) - 1
    for esik in (30, 70, 110):  # kırıntılar en benzer komşuya katılır
        n = p.max() + 1
        adet = np.bincount(p.ravel(), minlength=n)
        ort = np.stack([np.bincount(p.ravel(), fark[..., i].ravel(), n) / adet for i in range(3)], -1)
        cift = np.unique(np.vstack([np.stack([p[:, :-1].ravel(), p[:, 1:].ravel()], -1), np.stack([p[:-1].ravel(), p[1:].ravel()], -1)]), axis=0)
        cift = cift[cift[:, 0] != cift[:, 1]]
        cift = np.vstack([cift, cift[:, ::-1]])
        cift = cift[adet[cift[:, 0]] < esik]
        sira = np.lexsort((((ort[cift[:, 0]] - ort[cift[:, 1]]) ** 2).sum(-1), cift[:, 0]))
        kim, ilk = np.unique(cift[sira, 0], return_index=True)
        hedef = np.arange(n)
        hedef[kim] = cift[sira][ilk, 1]
        for _ in range(6): hedef = np.minimum(hedef, hedef[hedef])  # karşılıklı seçenler tek parça olur
        p = np.unique(hedef[p], return_inverse=True)[1].reshape(p.shape)
    kod = (p * 37 % 251).astype(np.uint8)
    return label(majority(kod, disk(2)), connectivity=1, background=255) - 1


def karo(is_):
    renk_yolu, ortu_yolu, cikti, alanlar = is_
    renk = np.asarray(Image.open(renk_yolu).convert('RGB'), np.float32) / 255
    ortu = np.asarray(Image.open(ortu_yolu).convert('L'))
    if renk.shape != (N, N, 3) or ortu.shape != (N, N): return f'{cikti.stem}: boyut {renk.shape} {ortu.shape}'
    parlak = renk @ np.array([0.3, 0.59, 0.11], np.float32)
    yesil = renk[..., 1] - (renk[..., 0] + renk[..., 2]) / 2

    # Tarla yolları: iki yanından parlak, ince ve uzun çizgiler. Tarla sayılmaz, uydudaki rengiyle kalır.
    ince = parlak - np.minimum(*(ndimage.grey_opening(parlak, size=b) for b in ((1, 5), (5, 1))))
    iz, adet_iz = ndimage.label(ince > 0.035, np.ones((3, 3)))
    kutu = ndimage.find_objects(iz)
    uzun = np.array([False] + [max(k[0].stop - k[0].start, k[1].stop - k[1].start) > 28 for k in kutu])
    yol = uzun[iz]

    parca = parseller(renk)
    sayi = parca.max() + 1
    adet = np.bincount(parca.ravel(), minlength=sayi)
    ort = lambda v: np.bincount(parca.ravel(), v.ravel(), sayi) / adet
    ekili = ort((ortu == TARLA).astype(np.float32))
    y_ort, p_ort = ort(yesil), ort(parlak)

    # Sıralar tarlanın uzun kenarına koşuttur: parseldeki ve kenarındaki renk değişiminin baskın yönüne dik.
    gx, gy = ndimage.gaussian_filter(parlak, 1.0, order=(0, 1)), ndimage.gaussian_filter(parlak, 1.0, order=(1, 0))
    xx, yy, xy = ort(gx * gx), ort(gy * gy), ort(gx * gy)
    yon = 0.5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2
    yon = np.mod(-yon, np.pi)  # resimde y güneye artar

    sy, sx = np.mgrid[0:N, 0:N]
    x0, y0 = (int(s) for s in cikti.stem.split('-'))
    kx, ky = np.round(ort(sx.astype(np.float32)) / 6) + x0 * 171, np.round(ort(sy.astype(np.float32)) / 6) + y0 * 171
    r1, r2 = karma(kx, ky), karma(kx + 7919, ky)

    tur = np.where(r2 < np.clip(0.35 + (p_ort - 0.40) * 1.6, 0.35, 0.92), 1, 6)  # soluk tarla biçilmiş tahıldır, koyu olan sürülmüştür
    sulu = np.select([r1 < pay for _, pay in SULU], [t for t, _ in SULU])
    tur = np.where(y_ort > 0.018, sulu, tur)
    tur[(ekili < 0.5) & (y_ort < 0.05)] = 0
    tur[(ekili < 0.15)] = 0
    ust = tur[parca].astype(np.uint8)
    ust[((ortu != TARLA) & (ortu != CAYIR)) | yol] = 0

    # Havaalanı uydu sınıfında yapılı alandır; pist ve apron ayrı modeldir, gerisi biçilmiş ottur.
    alan = Image.new('L', (N, N))
    for halka in alanlar:
        ImageDraw.Draw(alan).polygon([((b + 180) / 360 * 4096 * N - x0 * N, (1 - math.asinh(math.tan(math.radians(e))) / math.pi) / 2 * 4096 * N - y0 * N) for b, e in halka], fill=1)
    ust[np.asarray(alan) > 0] = 7

    # Bozkırda koyu yer çalılık ve sık ottur, parlak yer çıplak kireçli toprak. Karonun genel tonu yanıltmasın diye çevreye göre de bakılır.
    cevre = ndimage.gaussian_filter(parlak, 24)
    siklik = np.clip(0.55 + (0.56 - parlak) * 1.1 + (cevre - parlak) * 2.2 + np.clip(yesil, -0.03, 0.08) * 4, 0, 1)
    alt = np.where((ust > 0) & (ust < 7), np.round(yon[parca] / np.pi * 256) % 256, np.round(siklik * 255)).astype(np.uint8)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    kopya = cikti.parents[2] / 'renk' / '12' / renk_yolu.name
    kopya.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(renk_yolu, kopya)
    Image.fromarray(np.vstack([ust, alt])).save(cikti, optimize=True)
    return np.bincount(ust.ravel(), minlength=8)


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in BOLGELER: sys.exit('Kullanım: python ekin.py <bölge> <MapServer klasörü> [x-y ...]')
    dunya = Path(__file__).resolve().parents[1] / 'regions' / sys.argv[1] / 'dunya' / 'tr'
    renkler = Path(sys.argv[2]) / 'sources' / 'tr' / 's2color' / '12'
    alanlar = [h for a in json.loads((dunya / 'airports' / 'flatten.json').read_text(encoding='utf-8')) for h in a['polygons']]
    isler = [(renkler / f'{p.stem}.jpg', p, dunya / 'ekin' / '12' / p.name, alanlar) for p in sorted((dunya / 'cover10' / '12').glob('*.png'))
             if (renkler / f'{p.stem}.jpg').is_file() and (len(sys.argv) == 3 or p.stem in sys.argv[3:])]
    if not isler: sys.exit(f'Görüntü yok: {renkler}')
    t, toplam = time.time(), np.zeros(8)
    with Pool(8) as havuz:
        for sonuc in havuz.imap_unordered(karo, isler):
            if isinstance(sonuc, str): print(sonuc)
            else: toplam += sonuc
    adlar = ('tarla değil', 'tahıl', 'pancar', 'mısır', 'ayçiçeği', 'yonca', 'nadas', 'havaalanı')
    print(f'{len(isler)} karo, {time.time() - t:.0f} s:', ', '.join(f'{a} %{v / toplam.sum() * 100:.1f}' for a, v in zip(adlar, toplam)))


if __name__ == '__main__': main()
