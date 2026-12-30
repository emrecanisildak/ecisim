# Kokpitteki kayan haritanın arka resmi: uydu döşemelerinden kuzeyi yukarıda, bölgeyi tam kaplayan kare.
# Kullanım: python harita.py <bölge> [boy=2048]; önce bolge.py çalışmış olmalıdır. Pillow ve numpy ister.
# Çıktı: sim-host/regions/<bölge>/harita.jpg. Pikselin yeri GeoFrame ile aynı düzlemdedir (enlemesine Merkatör).
import json, math, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

KOK = Path(__file__).resolve().parents[1] / 'regions'
A, E2 = 6378137.0, 0.00669437999014


class Duzlem:
    def __init__(self, enlem, boylam):
        self.enlem, self.boylam = enlem, boylam
        s = math.sin(math.radians(enlem))
        self.n = A / math.sqrt(1 - E2 * s * s)
        self.m = A * (1 - E2) / (1 - E2 * s * s) ** 1.5
        self.t = math.tan(math.radians(enlem))

    def enlem_boylam(self, kuzey, dogu):  # m -> derece; bölge ölçeğinde birkaç metre hata
        e = self.enlem + np.degrees((kuzey - dogu * dogu * self.t / (2 * self.n)) / self.m)
        return e, self.boylam + np.degrees(dogu / (self.n * np.cos(np.radians(self.enlem)))) * (np.cos(np.radians(self.enlem)) / np.cos(np.radians(e)))

    def duzlem(self, enlem, boylam):
        d = np.radians(np.asarray(boylam) - self.boylam)
        c, s = np.cos(np.radians(enlem)), np.sin(np.radians(enlem))
        return np.radians(np.asarray(enlem) - self.enlem) * self.m + d * d * self.n * s * c / 2, d * self.n * c


def main():
    klasor, boy = KOK / sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2048
    b = json.loads((klasor / 'region.json').read_text(encoding='utf-8'))
    yari, z = b['half_size_m'], b['tiles']['max_zoom']
    d = Duzlem(b['origin']['latitude'], b['origin']['longitude'])
    eksen = (np.arange(boy) + 0.5) / boy * 2 * yari - yari
    dogu, kuzey = np.meshgrid(eksen, -eksen)
    enlem, boylam = d.enlem_boylam(kuzey, dogu)
    x = (boylam + 180) / 360 * 2 ** z
    y = (1 - np.arcsinh(np.tan(np.radians(enlem))) / math.pi) / 2 * 2 ** z
    x0, y0, x1, y1 = int(x.min()), int(y.min()), int(x.max()), int(y.max())
    tuval = np.zeros(((y1 - y0 + 1) * 256 + 1, (x1 - x0 + 1) * 256 + 1, 3), np.float32)
    for i in range(x0, x1 + 1):
        for j in range(y0, y1 + 1):
            yol = klasor / 'tiles' / str(z) / str(i) / f'{j}.jpg'
            if yol.exists():
                tuval[(j - y0) * 256:(j - y0 + 1) * 256, (i - x0) * 256:(i - x0 + 1) * 256] = np.asarray(Image.open(yol).convert('RGB'))
    px, py = np.clip((x - x0) * 256 - 0.5, 0, tuval.shape[1] - 2), np.clip((y - y0) * 256 - 0.5, 0, tuval.shape[0] - 2)
    ix, iy = px.astype(int), py.astype(int)
    fx, fy = (px - ix)[..., None], (py - iy)[..., None]
    renk = (tuval[iy, ix] * (1 - fx) + tuval[iy, ix + 1] * fx) * (1 - fy) + (tuval[iy + 1, ix] * (1 - fx) + tuval[iy + 1, ix + 1] * fx) * fy
    # Göstergede yazılar okunsun: soluk ve koyu.
    gri = renk @ np.array([0.3, 0.59, 0.11], np.float32)
    renk = (gri[..., None] * 0.45 + renk * 0.55) * 0.62
    resim = Image.fromarray(np.clip(renk, 0, 255).astype(np.uint8))

    ciz = ImageDraw.Draw(resim)
    def cizgi(noktalar, renk, en):
        n, e = d.duzlem(np.array([p[0] for p in noktalar]), np.array([p[1] for p in noktalar]))
        ciz.line([((float(q) + yari) / (2 * yari) * boy, (yari - float(p)) / (2 * yari) * boy) for p, q in zip(n, e)], fill=renk, width=en)
    yollar = json.loads((klasor / 'roads.json').read_text(encoding='utf-8'))
    for sinif, renk, en in (('secondary', (120, 116, 104), 1), ('primary', (168, 158, 128), 1), ('trunk', (196, 176, 120), 2), ('motorway', (214, 176, 96), 2)):
        for yol in yollar['roads']:
            if yollar['classes'][yol['c']] == sinif:
                cizgi(yol['p'], renk, en)
    for alan in b['airports']:
        for pist in alan['runways']:
            cizgi([(u['latitude'], u['longitude']) for u in pist['ends']], (235, 238, 242), 3)
    resim.save(klasor / 'harita.jpg', quality=90)
    print(f'HARITA {klasor / "harita.jpg"} {boy}x{boy}, piksel {2 * yari / boy:.0f} m')


main()
