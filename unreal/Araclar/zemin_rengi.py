"""Konya zemininin rengini ayarlar (ecisim.ps1 zemin).

Uydu görüntüsü parlak bozkırda kırpıktır: olduğu gibi kullanılınca ova kar gibi beyaz görünür. Parlak tonlar burada
kısılır ve samana çekilir. Değerler malzeme örneğine yazılır; ana malzeme yeniden derlenmez.
"""
import unreal

ORNEK = '/Game/Materials/MI_NationalGround'
SAYILAR = {'DetailFadeStartCm': 1500, 'DetailFadeEndCm': 30000, 'MacroKnee': 0.20, 'MacroKneeSlope': 0.32, 'MacroWarmDesat': 0.35}
RENKLER = {'MacroHighlightTint': (1.0, 0.90, 0.75), 'MacroWarmTint': (0.95, 0.97, 0.88)}

ornek = unreal.load_asset(ORNEK)
if not ornek:
    raise RuntimeError(f'{ORNEK} yok: önce Konya dünyası kurulmalı')
arac = unreal.MaterialEditingLibrary
for ad, deger in SAYILAR.items():
    arac.set_material_instance_scalar_parameter_value(ornek, ad, deger)
for ad, renk in RENKLER.items():
    arac.set_material_instance_vector_parameter_value(ornek, ad, unreal.LinearColor(*renk, 1.0))
arac.update_material_instance(ornek)
for ad, deger in SAYILAR.items():
    okunan = arac.get_material_instance_scalar_parameter_value(ornek, ad)
    if abs(okunan - deger) > 1e-4:
        raise RuntimeError(f'{ad} yazılamadı: {okunan}')
if not unreal.EditorAssetLibrary.save_asset(ORNEK, only_if_is_dirty=False):
    raise RuntimeError(f'{ORNEK} kaydedilemedi')
unreal.log('ZEMIN ayarlandı')
