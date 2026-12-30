"""Model tarifleri: hazır bir türden, birkaç ayarla yeni tür üretir.

Tarif kullanıcının gördüğü şeydir (models/tarif/<ad>.json); çekirdeğin okuduğu tanım ve parça dosyaları ondan üretilir.
Ayarlar temel türün değerine göre orandır. Kütle değişince eylemsizlik de aynı oranda değişir, böylece uçuş özelliği
kütleye uygun kalır.
"""
import copy
import math
import re

AD = re.compile(r'^[a-z][a-z0-9_]{1,40}$')

# ad, etiket, birim, en az, en çok (oran), açıklama
KUTLE = ('mass', 'Boş kütle', 'kg', 0.6, 1.6, 'Eylemsizlik aynı oranda değişir')
YAKIT = ('fuel', 'Yakıt kapasitesi', 'kg', 0.3, 2.5, 'Bütün tankların toplamı')
AYARLAR = {
    'fixed_wing': [KUTLE, ('power', 'Motor gücü', '', 0.5, 2.0, 'Bütün yükseklik ve hızlarda aynı oran'),
                   ('slowing', 'Hız kaybı', '', 0.5, 2.0, 'Azaldıkça aynı güçle daha hızlı gider'), YAKIT,
                   ('load', 'Azami g', 'g', 0.5, 1.4, 'Uçuş bilgisayarının izin verdiği yük')],
    'helicopter': [KUTLE, ('power', 'Motor gücü', '', 0.6, 1.8, 'Türbinlerin ve dişli kutusunun sınırı'),
                   ('slowing', 'Hız kaybı', '', 0.5, 2.0, 'Azaldıkça aynı güçle daha hızlı gider'), YAKIT],
    'ground': [KUTLE, ('power', 'Motor gücü', '', 0.5, 2.0, 'Bütün devirlerde aynı oran'),
               ('speed', 'Hız sınırlayıcı', 'km/sa', 0.5, 1.5, 'Motorun yetmediği hıza çıkarmaz'),
               ('brake', 'Fren kuvveti', '', 0.5, 1.6, 'Lastiğin tutunmasını aşan fren kaymaya gider')],
    'multirotor': [KUTLE, ('speed', 'Azami hız', 'km/sa', 0.4, 1.4, 'Uçuş bilgisayarının sınırı'),
                   ('climb', 'Tırmanma hızı', 'm/s', 0.4, 1.4, 'Uçuş bilgisayarının sınırı')],
    'human': [],
}


class Hata(Exception):
    pass


def carp(deger, k):
    """Tablo veya sayı: bütün değerler çarpılır, girdiler (points) kalır."""
    if isinstance(deger, bool) or deger is None:
        return deger
    if isinstance(deger, (int, float)):
        return round(deger * k, 6)
    return [carp(d, k) for d in deger]


def tablo_carp(tablo, k):
    if isinstance(tablo, dict):
        return {**tablo, 'values': carp(tablo['values'], k)}
    return [[satir[0], carp(satir[1], k)] for satir in tablo]  # [[girdi, değer], …]


def degerler(tanim):
    """Temel türün ayarlardaki değerleri; türde karşılığı olmayan ayar yoktur."""
    d, aile = tanim['data'], tanim['family']
    var = {'mass': d.get('mass_kg')}
    if d.get('tanks'):
        var['fuel'] = sum(t.get('capacity_kg', 0) for t in d['tanks'])
    if aile == 'fixed_wing':
        var['power'] = 1 if d.get('engines') or d.get('propeller_engines') else None
        var['slowing'] = 1
        var['load'] = d.get('control_law', {}).get('g_command', {}).get('g', [None, None])[1]
    elif aile == 'helicopter':
        var['power'] = 1
        var['slowing'] = 1
    elif aile == 'ground':
        var['power'] = 1
        var['speed'] = d['speed_limiter_mps'] * 3.6 if 'speed_limiter_mps' in d else None
        var['brake'] = 1
    elif aile == 'multirotor':
        var['speed'] = d['limits']['speed_mps'] * 3.6
        var['climb'] = d['limits']['climb_mps']
    tavan = {}
    if d.get('tanks'):
        tavan['fuel'] = 300000 / max(t.get('capacity_kg', 1) for t in d['tanks'])
    if aile == 'ground' and var['speed']:
        tavan['speed'] = 60 * 3.6 / var['speed']
    cikti = []
    for ad, etiket, birim, az, cok, aciklama in AYARLAR.get(aile, []):
        if ad in tavan and var.get(ad):  # çekirdeğin kabul ettiği en büyük değer aşılmasın
            cok = min(cok, math.floor(tavan[ad] * 100) / 100)
        if var.get(ad):
            cikti.append({'key': ad, 'label': etiket, 'unit': birim, 'min': az, 'max': cok, 'base': var[ad], 'doc': aciklama})
    return cikti


class Uretici:
    """tanim: temel türün çekirdekten gelen birleşmiş tanımı ve parçaları (model.exe tanim)."""

    def __init__(self, tanim):
        self.tanim = tanim

    def parca(self, tur, ad):
        if f'{tur}/{ad}' not in self.tanim['parts']:
            raise Hata(f'{tur}/{ad} okunamadı')
        return copy.deepcopy(self.tanim['parts'][f'{tur}/{ad}'])

    def motor(self, tur, ad, k, yeni):
        p = self.parca(tur, ad)
        oynayan = [a for a in p if a.startswith('thrust_') and a.endswith('_n')] if tur == 'jet_engine' else \
                  ['power_table'] if tur == 'shaft_engine' else ['torque_table'] if tur == 'engine' else ['max_power_w']
        bulunan = [a for a in oynayan if a in p]
        if not bulunan:
            raise Hata(f'{ad} motorunun gücü bu düzenleyiciyle değiştirilemiyor')
        for a in bulunan:
            p[a] = carp(p[a], k) if a == 'max_power_w' else tablo_carp(p[a], k)
        for a in ('idle_fuel_kg_s', 'fuel_idle_kg_s'):
            if isinstance(p.get(a), (int, float)):
                p[a] = round(p[a] * k, 7)
        return self.damga(p, yeni, f'{ad} × {k:g}')

    @staticmethod
    def damga(p, yeni, ne):
        p = {'id': yeni, **{a: v for a, v in p.items() if a not in ('id', 'extends', 'abstract')}}
        p['note'] = f'Model düzenleyici üretti ({ne}); elle değiştirilmez.'
        p.pop('sources', None)
        return p

    def govde(self, ad, k, yeni):
        """İleri eksendeki tablo, düz gidişteki değerinin oranı kadar kaydırılır; öbür tablolar değişmez."""
        p = self.parca('aero', ad)
        terim = next((t for t in p['terms'] if t['axis'] == 'x' and not t.get('factors') and 'table' in t
                      and t['table']['inputs'][0] == 'alpha_deg'), None)
        if not terim:
            raise Hata(f'{ad}: hız kaybı tablosu bulunamadı')
        noktalar = terim['table']['points']
        sifir = terim['table']['values']
        for i, n in enumerate(noktalar):
            sifir = sifir[min(range(len(n)), key=lambda j: abs(n[j]))]
        if sifir >= 0:
            raise Hata(f'{ad}: düz gidişteki hız kaybı okunamadı')

        def kaydir(v):
            return [kaydir(x) for x in v] if isinstance(v, list) else round(v + sifir * (k - 1), 7)
        terim['table']['values'] = kaydir(terim['table']['values'])
        return self.damga(p, yeni, f'{ad}, hız kaybı × {k:g}')

    def uret(self, tarif):
        """Tariften dosyalar: {göreli yol: içerik}."""
        tanim = self.tanim
        ad, temel = tarif['id'], tarif['base']
        if not AD.match(ad):
            raise Hata('Kısa ad küçük harfle başlamalı; yalnızca a-z, 0-9 ve _ içerebilir')
        if not str(tarif.get('name', '')).strip():
            raise Hata('Ad boş olamaz')
        secenek = {a['key']: a for a in degerler(tanim)}
        oran = {}
        for anahtar, k in tarif.get('scale', {}).items():
            if anahtar not in secenek:
                raise Hata(f"bu türde '{anahtar}' ayarı yok")
            if not isinstance(k, (int, float)) or isinstance(k, bool) or not secenek[anahtar]['min'] - 1e-6 <= k <= secenek[anahtar]['max'] + 1e-6:
                raise Hata(f"{secenek[anahtar]['label']}: {secenek[anahtar]['min']:g} ile {secenek[anahtar]['max']:g} kat arasında olmalı")
            if abs(k - 1) > 1e-4:
                oran[anahtar] = k

        d, aile, dosya = tanim['data'], tanim['family'], {}
        yeni = {'id': ad, 'extends': temel, 'display_name': tarif['name'].strip(), 'note': 'Model düzenleyici üretti; elle değiştirilmez.'}
        if k := oran.get('mass'):
            yeni['mass_kg'] = carp(d['mass_kg'], k)
            yeni['inertia_kgm2'] = carp(d['inertia_kgm2'], k)
            if 'inertia_xz_kgm2' in d:
                yeni['inertia_xz_kgm2'] = carp(d['inertia_xz_kgm2'], k)
        if k := oran.get('fuel'):
            yeni['tanks'] = [{'name': t['name'], 'capacity_kg': carp(t['capacity_kg'], k)} for t in d['tanks']]
        if k := oran.get('power'):
            if aile == 'ground':
                yeni['engine'] = f'{ad}_motor'
                dosya[f'engine/{ad}_motor.json'] = self.motor('engine', d['engine'], k, f'{ad}_motor')
            else:
                alan = 'propeller_engines' if d.get('propeller_engines') else 'engines'
                tur = 'turboshaft' if aile == 'helicopter' else 'shaft_engine' if alan == 'propeller_engines' else 'jet_engine'
                adlar = {}
                for m in d[alan]:
                    adlar.setdefault(m['engine'], f'{ad}_motor' if not adlar else f'{ad}_motor_{len(adlar) + 1}')
                for eski, isim in adlar.items():
                    dosya[f'{tur}/{isim}.json'] = self.motor(tur, eski, k, isim)
                yeni[alan] = [{'name': m['name'], 'engine': adlar[m['engine']]} for m in d[alan]]
                if aile == 'helicopter':  # dişli kutusu eskisi gibi kalırsa artan güç rotora ulaşmaz
                    yeni['transmission'] = {a: carp(d['transmission'][a], k) for a in ('limit_w', 'continuous_w')}
        if k := oran.get('slowing'):
            if aile == 'helicopter':
                yeni['body'] = {'drag_m2': carp(d['body']['drag_m2'], k)}
            else:
                yeni['aero'] = ad
                dosya[f'aero/{ad}.json'] = self.govde(d['aero'], k, ad)
        if k := oran.get('load'):
            alt, ust = d['control_law']['g_command']['g']
            yeni['control_law'] = {'g_command': {'g': [alt, carp(ust, k)]}}
        if k := oran.get('speed'):
            if aile == 'ground':
                yeni['speed_limiter_mps'] = carp(d['speed_limiter_mps'], k)
            else:
                yeni['limits'] = {'speed_mps': carp(d['limits']['speed_mps'], k)}
        if k := oran.get('climb'):
            yeni.setdefault('limits', {})['climb_mps'] = carp(d['limits']['climb_mps'], k)
        if k := oran.get('brake'):
            yeni['axles'] = [{'name': a['name'], 'brake_torque_nm': carp(a['brake_torque_nm'], k)} for a in d['axles'] if 'brake_torque_nm' in a]
        dosya[f'entities/{ad}.json'] = yeni
        return dosya
