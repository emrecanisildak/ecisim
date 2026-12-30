# Konya dünyasını proje dizinine alır: Cesium döşemeleri, bitki örtüsü maskeleri, trafik ve yaya hatları.
# Kullanım: python dunya.py <bölge> <MapServer klasörü>; kaynak klasöre hiçbir şey yazılmaz.
# Çıktı: sim-host/regions/<bölge>/dunya/tr/<katman>/... (git'e girmez; yeniden çalıştırınca yalnızca eksikler kopyalanır)
import json, math, os, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bolge import BOLGELER

PAY = 20000.0  # m; bölge kenarında uçarken görülen çevre
UZAK = 2.4     # derece; ufuktaki dağlar için arazinin kaba hâli bu genişlikte tutulur
UZAK_HATA = 900.0  # m; kaba sayılan arazi döşemesinin en küçük geometrik hatası (yaklaşık onuncu kademe)
DISARIDA = {'facades_eski', 'roadmarks'}  # dünyanın kullanmadığı ara ürünler


def sinirlar(bolge):
    enlem, boylam = bolge['origin']
    r = bolge['half_size_m'] + PAY
    de, db = r / 111000, r / (111320 * math.cos(math.radians(enlem)))
    return boylam - db, enlem - de, boylam + db, enlem + de


def genislet(k, derece):
    return k[0] - derece, k[1] - derece, k[2] + derece, k[3] + derece


def kesisir(hacim, k):
    r = hacim.get('region')
    if r is None: return True
    b, g, d, u = (math.degrees(x) for x in r[:4])
    return b <= k[2] and d >= k[0] and g <= k[3] and u >= k[1]


class Budama:
    """Bir 3D Tiles ağacını bölgeye indirir. REPLACE dallarında kardeşler birlikte kalır, yoksa arazide delik açılır."""

    def __init__(self, yakin, uzak):
        self.yakin, self.uzak, self.dosyalar, self.agaclar = yakin, uzak, [], []

    def kalir(self, d):
        return kesisir(d['boundingVolume'], self.yakin) or (
            self.uzak and d.get('geometricError', 0) >= UZAK_HATA and kesisir(d['boundingVolume'], self.uzak))

    def dal(self, d, kip, klasor):
        kip = d.get('refine', kip).upper()
        for icerik in ([d['content']] if 'content' in d else []) + d.get('contents', []):
            yol = (klasor / (icerik.get('uri') or icerik['url']).split('?')[0])
            (self.agaclar if yol.suffix == '.json' else self.dosyalar).append(yol)
        cocuklar = d.get('children', [])
        kalan = [c for c in cocuklar if self.kalir(c)]
        if kip == 'REPLACE' and kalan: kalan = cocuklar
        if kalan: d['children'] = [self.dal(c, kip, klasor) for c in kalan]
        else: d.pop('children', None)
        return d


def karolar(sinir, z):
    n = 1 << z
    x = lambda b: int((b + 180) / 360 * n)
    y = lambda e: int((1 - math.asinh(math.tan(math.radians(e))) / math.pi) / 2 * n)
    return {(i, j) for i in range(x(sinir[0]), x(sinir[2]) + 1) for j in range(y(sinir[3]), y(sinir[1]) + 1)}


def karo_dosyalari(katman, sinir):
    """<z>/<x>-<y>.png|bin düzenindeki katmanlar; z klasörü bir alt klasörün içinde de olabilir (pts/13)."""
    for kok in [katman, *(p for p in katman.iterdir() if p.is_dir() and not p.name.isdigit())]:
        yield from (p for p in kok.iterdir() if p.is_file())
        for zk in (p for p in kok.iterdir() if p.is_dir() and p.name.isdigit()):
            istenen = karolar(sinir, int(zk.name))
            for girdi in os.scandir(zk):
                parca = girdi.name.split('.')[0].split('-')
                if len(parca) >= 2 and parca[0].isdigit() and parca[1].isdigit() and (int(parca[0]), int(parca[1])) in istenen:
                    yield Path(girdi.path)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in BOLGELER: sys.exit('Kullanım: python dunya.py <bölge> <MapServer klasörü>')
    ad, kaynak = sys.argv[1], Path(sys.argv[2]) / 'data' / 'tr'
    if not kaynak.is_dir(): sys.exit(f'Dünya verisi yok: {kaynak}')
    hedef = Path(__file__).resolve().parents[1] / 'regions' / ad / 'dunya' / 'tr'
    sinir, t0, toplam = sinirlar(BOLGELER[ad]), time.time(), 0

    def al(yol):
        yeni = hedef / yol.relative_to(kaynak)
        boyut = yol.stat().st_size
        if not yeni.exists() or yeni.stat().st_size != boyut:
            yeni.parent.mkdir(parents=True, exist_ok=True)
            gecici = yeni.with_name(yeni.name + '.yeni')
            shutil.copyfile(yol, gecici)
            os.replace(gecici, yeni)
        return boyut

    for katman in sorted(p for p in kaynak.iterdir() if p.is_dir()):
        if katman.name in DISARIDA or (kaynak / f'{katman.name}_opt' / 'tileset.json').exists(): continue
        kok, eksik = katman / 'tileset.json', 0
        if kok.exists():
            budama = Budama(sinir, genislet(sinir, UZAK) if katman.name.startswith('base') else None)
            budama.agaclar.append(kok)
            yazilacak = []
            while budama.agaclar:
                yol = budama.agaclar.pop()
                agac = json.loads(yol.read_text(encoding='utf-8'))
                agac['root'] = budama.dal(agac['root'], agac['root'].get('refine', 'REPLACE'), yol.parent)
                yazilacak.append((yol, agac))
            dosyalar = [p for p in budama.dosyalar if p.exists()]
            eksik = len(budama.dosyalar) - len(dosyalar)
            dosyalar += [p for p in katman.glob('*.json') if not p.name.startswith('tileset')]
        else:
            yazilacak, dosyalar = [], list(karo_dosyalari(katman, sinir))
        with ThreadPoolExecutor(8) as havuz: bayt = sum(havuz.map(al, dosyalar))
        for yol, agac in yazilacak:  # ağaç en son yazılır: yarım kalan kopya dünyayı eksik göstermesin
            yeni = hedef / yol.relative_to(kaynak)
            yeni.parent.mkdir(parents=True, exist_ok=True)
            yeni.write_text(json.dumps(agac, separators=(',', ':')), encoding='utf-8')
        toplam += bayt
        print(f'{katman.name:18} {len(dosyalar):6} dosya {bayt / 1e6:8.1f} MB' + (f'  ({eksik} dosya kaynakta da yok)' if eksik else ''), flush=True)
    print(f'{hedef}: {toplam / 1e9:.2f} GB, {time.time() - t0:.0f} s')


if __name__ == '__main__': main()
