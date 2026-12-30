"""Yük denemesi: aynı görev dağılımını artan varlık sayılarında kurar, sayı başına bir senaryo dosyası yazar.

Kullanım: python sim-host/tools/yuk_senaryosu.py <çıktı klasörü> [sayılar, örneğin 5 10 25 50 75 100]
Varlıklar tek bir listeden baştan alınır: küçük deneme büyüğün alt kümesidir, aynı kamerayla karşılaştırılabilir.
"""
import heapq
import json
import math
import random
import sys
from pathlib import Path

BOLGE = Path(__file__).resolve().parent.parent / 'regions/konya'
MERKEZ = (37.871838, 32.499635)      # şehirdeki cadde
APRON = (37.98216, 32.55788)         # Konya Havalimanı
GUNEY = (37.965115, 32.554142)       # 01L eşiği
PIST_YONU = 16.7
KY = 111320.0


def mesafe(a, b):
    return math.hypot((b[0] - a[0]) * KY, (b[1] - a[1]) * KY * math.cos(math.radians(a[0])))


def otele(p, yon, uzak):
    r = math.radians(yon)
    return p[0] + uzak * math.cos(r) / KY, p[1] + uzak * math.sin(r) / (KY * math.cos(math.radians(p[0])))


def yon(a, b):
    return math.degrees(math.atan2((b[1] - a[1]) * math.cos(math.radians(a[0])), b[0] - a[0])) % 360


class Yollar:
    """Şehrin araç yolları; en kısa yol, sınıfa göre hızla ağırlıklı."""
    HIZ = (25, 22, 17, 14, 12, 8, 6)

    def __init__(self, en_uzak=9000):
        self.komsu = {}
        for y in json.loads((BOLGE / 'roads.json').read_text('utf-8'))['roads']:
            p = [tuple(q) for q in y['p']]
            if y['c'] > 4 or mesafe(MERKEZ, p[0]) > en_uzak:
                continue
            for a, b in zip(p, p[1:]):
                sure = mesafe(a, b) / self.HIZ[y['c']]
                self.komsu.setdefault(a, []).append((b, sure))
                self.komsu.setdefault(b, []).append((a, sure))

    def en_yakin(self, p):
        return min(self.komsu, key=lambda q: mesafe(p, q))

    def rota(self, bas, son):
        bas, son = self.en_yakin(bas), self.en_yakin(son)
        kisa, once, sira = {bas: 0}, {}, [(0, bas)]
        while sira:
            s, a = heapq.heappop(sira)
            if a == son:
                break
            if s > kisa[a]:
                continue
            for b, ek in self.komsu[a]:
                if s + ek < kisa.get(b, 1e18):
                    kisa[b], once[b] = s + ek, a
                    heapq.heappush(sira, (s + ek, b))
        if son not in kisa:
            return []
        yol = [son]
        while yol[-1] != bas:
            yol.append(once[yol[-1]])
        yol.reverse()
        seyrek = [yol[0]]
        for p in yol[1:]:
            if mesafe(seyrek[-1], p) > 6 or p == son:
                seyrek.append(p)
        return seyrek


def kur():
    """En çok 100 varlık; her 20'lik öbek bütün görev türlerini içerir."""
    rasgele = random.Random(42)
    yollar = Yollar()
    rotalar, alanlar, kollar, varliklar = [], [], [], []

    def nokta(p, yukseklik=None):
        return {'latitude': round(p[0], 6), 'longitude': round(p[1], 6), **({} if yukseklik is None else {'height_m': yukseklik})}

    def rota(ad, noktalar, yukseklik=None, dongu=False):
        rotalar.append({'id': ad, 'name': ad, 'points': [nokta(p, yukseklik) for p in noktalar], **({'loop': True} if dongu else {})})
        return ad

    def cember(orta, yaricap, n=6, bas=0):
        return [otele(orta, bas + i * 360 / n, yaricap) for i in range(n)]

    def kol(ad, bicim, aralik, uyeler):
        kollar.append({'id': ad, 'name': ad, 'shape': bicim, 'spacing_m': aralik, 'members': uyeler})

    def ekle(ad, tur, taraf, yer=None, yukseklik=None, bas=0, hiz=None, gorev=None, tepki=None):
        v = {'id': ad, 'name': ad.replace('_', ' ').capitalize(), 'type': tur, 'side': taraf}
        if yer:
            v |= nokta(yer, yukseklik) | {'heading_deg': round(bas % 360, 1)}
        if hiz:
            v['speed_mps'] = hiz
        if gorev:
            v['tasks'] = gorev
        if tepki:
            v['reactions'] = tepki
        varliklar.append(v)

    def yolda(k, sira, uzunluk=5500):
        """Caddenin çevresinden başlayıp şehrin dışına giden yol; her araca ayrı yön."""
        for deneme in range(12):
            aci = 72 * k + 47 * sira + 31 * deneme
            r = yollar.rota(otele(MERKEZ, aci, 60 + 45 * ((sira * 3 + k * 5) % 13)), otele(MERKEZ, aci + 25, uzunluk))
            if len(r) > 10:
                return r
        raise RuntimeError('yol bulunamadı')

    def arac(ad, tur, taraf, k, sira, hiz):
        r = yolda(k, sira)
        ekle(ad, tur, taraf, r[0], bas=yon(r[0], r[1]), gorev=[{'type': 'rota', 'route': rota(f'yol_{ad}', r), 'speed_mps': hiz}])

    for k in range(5):
        hava = 2200 + 350 * k
        # 1-5: her türün ilki
        r = yolda(k, 0)
        ekle(f'konvoy{k}_1', 'm1083', 'mavi', r[0], bas=yon(r[0], r[1]), gorev=[{'type': 'rota', 'route': rota(f'yol_konvoy{k}', r), 'speed_mps': 12}])
        orta = otele(MERKEZ, 72 * k, 3500)
        ekle(f'kol{k}_1', 'f16', 'mavi', otele(orta, 180, 5000), hava, 270, 190, [{'type': 'rota', 'route': rota(f'devriye{k}', cember(orta, 7000, 6, 210), hava, True)}],
             [{'when': {'near': f'davetsiz{k}', 'within_m': 6000}, 'do': {'type': 'kacin', 'manoeuvre': 'sert_donus', 'from': f'davetsiz{k}', 'seconds': 12}}])
        yer = otele(APRON, PIST_YONU, 60 * k)
        ekle(f'heli{k}', ['uh60m', 'ch47f', 'as550', 'aw139', 'ec135'][k], 'mavi', yer, bas=PIST_YONU, gorev=[
            {'type': 'dur', 'seconds': 8 + 4 * k}, {'type': 'kalkis', 'height_m': 80 + 25 * k}, {'type': 'rota', 'route': rota(f'heli_turu{k}', cember(otele(APRON, 280, 1500), 1200, 5, 100), 120 + 25 * k)},
            {'type': 'inis', **nokta(yer)}])
        ekle(f'tim{k}_1', 'asker', 'mavi', otele(MERKEZ, 200 + 9 * k, 25 + 14 * k), bas=20, gorev=[{'type': 'rota', 'route': rota(f'yuruyus{k}', cember(MERKEZ, 60 + 14 * k, 8, 200), dongu=True), 'speed_mps': 1.5}])
        alanlar.append({'id': f'tarama{k}', 'name': f'Tarama {k}', 'points': [nokta(p) for p in cember(otele(MERKEZ, 72 * k + 30, 4000), 2500, 4, 45)]})
        ekle(f'goz{k}', ['tb2', 'anka', 'tb2', 'odtu_iha', 'anka'][k], 'mavi', otele(MERKEZ, 72 * k, 1500), 900 + 150 * k, 72 * k, None, [{'type': 'bolge', 'area': f'tarama{k}', 'height_m': 900 + 150 * k, 'spacing_m': 900}])
        # 6-10
        ekle(f'polis{k}', 'polis', 'tarafsiz', otele(MERKEZ, 60 + 11 * k, 20 + 12 * k), bas=90, gorev=[{'type': 'rota', 'route': rota(f'polis_turu{k}', cember(MERKEZ, 45 + 12 * k, 7, 60), dongu=True), 'speed_mps': 1.4}])
        kol(f'kol{k}', 'kama', 90, [f'kol{k}_1', f'kol{k}_2'])
        ekle(f'kol{k}_2', 'f16', 'mavi')
        kol(f'konvoy{k}', 'kol', 28, [f'konvoy{k}_1', f'konvoy{k}_2'])
        ekle(f'konvoy{k}_2', 'm1083', 'mavi')
        kol(f'tim{k}', 'kama', 4, [f'tim{k}_1', f'tim{k}_2'])
        ekle(f'tim{k}_2', 'asker', 'mavi')
        giris = otele(orta, 72 * k + 90, 13000)
        ekle(f'davetsiz{k}', ['mig21', 'su35'][k % 2], 'kirmizi', giris, hava + 100, yon(giris, orta), 210, [{'type': 'rota', 'route': rota(f'gecis{k}', [orta, otele(orta, 72 * k + 270, 14000)], hava + 100)}],
             [{'when': {'near': f'kol{k}_1', 'within_m': 4000}, 'do': {'type': 'kacin', 'manoeuvre': 'zikzak', 'from': f'kol{k}_1', 'seconds': 15}}])
        # 11-15
        arac(f'tank{k}', ['m1a2', 'leopard2a4', 't72', 'm60t', 't155'][k], 'mavi' if k != 2 else 'kirmizi', k, 2, 9)
        ekle(f'dron{k}', ['mavic3pro', 'phantom3_adv'][k % 2], 'mavi', otele(MERKEZ, 60 * k, 40), 35 + 6 * k, 60 * k, gorev=[{'type': 'bekle', **nokta(otele(MERKEZ, 60 * k + 30, 70), 35 + 6 * k), 'seconds': 30}, {'type': 'rota', 'route': rota(f'dron_turu{k}', cember(MERKEZ, 110 + 15 * k, 5, 60 * k), 40 + 6 * k, True)}])
        ekle(f'yolcu{k}', ['b737_800', 'a320', 'c130j', 'atr72_600', 'c295'][k], 'tarafsiz' if k < 2 or k == 3 else 'mavi', otele(GUNEY, PIST_YONU + 180, 9000 + 4500 * k), 520 + 150 * k, PIST_YONU, 85 if k < 2 else 70, [{'type': 'inis', 'runway': 'LTAN/01L'}])
        arac(f'taksi{k}', 'taksi', 'tarafsiz', k, 3, 13)
        ekle(f'taarruz{k}', ['ah64d', 'ah1p', 'ka27', 'ah64d', 'ah1p'][k], 'mavi', otele(MERKEZ, 72 * k + 10, 900), 150, 72 * k + 190, 25, [{'type': 'bekle', **nokta(otele(MERKEZ, 72 * k + 10, 500), 120 + 20 * k), 'seconds': 40}, {'type': 'rota', 'route': rota(f'taarruz_turu{k}', cember(MERKEZ, 1400, 6, 72 * k), 140 + 20 * k, True)}],
             [{'when': {'after_s': 90}, 'do': {'type': 'kacin', 'manoeuvre': 'zikzak', 'seconds': 15}}])
        # 16-20
        ekle(f'sivil{k}', ['sivil', 'itfaiyeci', 'sivil', 'sivil', 'itfaiyeci'][k], 'tarafsiz', otele(MERKEZ, 340 + 7 * k, 18 + 9 * k), bas=160, gorev=[{'type': 'bekle', 'seconds': 10}, {'type': 'rota', 'route': rota(f'gezi{k}', cember(otele(MERKEZ, 0, 20), 35 + 8 * k, 7, 340), dongu=True)}])
        arac(f'kesif{k}', ['m1025', 'cougar', 'm1025', 'm1126', 'cougar'][k], 'mavi', k, 4, 14)
        arac(f'zirhli{k}', ['m113', 'btr80', 'm2a2', 'bmp2', 'm113'][k], ['mavi', 'kirmizi'][k % 2], k, 5, 11)
        ekle(f'jet{k}', ['f35a', 'kaan', 'gripen', 'typhoon', 'fa18f'][k], 'mavi', otele((37.9646, 32.556301), PIST_YONU, 40 + 180 * (4 - k)), bas=PIST_YONU, gorev=[{'type': 'dur', 'seconds': 5 + 35 * k}, {'type': 'kalkis', 'runway': 'LTAN/01R', 'height_m': 500}, {'type': 'rota', 'route': rota(f'jet_turu{k}', cember(otele(APRON, 300, 6000), 9000, 6, 20), 1500 + 300 * k, True)}])
        arac(f'otobus{k}', ['otobus', 'pikap', 'kutu_kamyon', 'otomobil', 'tir'][k], 'tarafsiz', k, 6, 11)
    return rotalar, alanlar, kollar, varliklar


def sec(sayi, rotalar, alanlar, kollar, varliklar):
    secilen = varliklar[:sayi]
    adlar = {v['id'] for v in secilen}
    gorevler = [g for v in secilen for g in v.get('tasks', [])]
    cikti = []
    for v in secilen:  # listede olmayanı bekleyen tepki yazılmaz
        tepkiler = [t for t in v.get('reactions', []) if t['when'].get('near', v['id']) in adlar]
        v = {a: d for a, d in v.items() if a != 'reactions'} | ({'reactions': tepkiler} if tepkiler else {})
        cikti.append(v)
    return {'version': 1, 'name': f'Yük denemesi, {sayi} varlık', 'region': 'konya', 'time': '2026-06-21T10:00', 'duration_s': 600,
            'note': 'sim-host/tools/yuk_senaryosu.py üretir.',
            'weather': {'wind_from_deg': 330, 'wind_mps': 4, 'temperature_c': 24, 'cloud_cover': 0.25, 'cloud_base_m': 2500, 'visibility_m': 35000},
            'routes': [r for r in rotalar if r['id'] in {g.get('route') for g in gorevler}],
            'areas': [a for a in alanlar if a['id'] in {g.get('area') for g in gorevler}],
            'formations': [k for k in kollar if set(k['members']) <= adlar],
            'entities': cikti}


def main():
    hedef = Path(sys.argv[1])
    hedef.mkdir(parents=True, exist_ok=True)
    hepsi = kur()
    for sayi in map(int, sys.argv[2:] or ['5', '10', '25', '50', '75', '100']):
        (hedef / f'yuk_{sayi}.json').write_text(json.dumps(sec(sayi, *hepsi), ensure_ascii=False, indent=1), 'utf-8')
        print('YAZILDI', sayi, hedef / f'yuk_{sayi}.json')


if __name__ == '__main__':
    main()
