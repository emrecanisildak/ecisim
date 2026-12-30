"""Karolardaki ağaç kartlarının ve minarelerin doku koordinatı (ecisim.ps1 zemin).

Karo paketleyicisi koordinatı 16 bite sıkıştırır, gerçek değerin ölçeğini ve kaymasını karonun malzemesine yazar; Cesium bunu
baseColorScaleOffset değişkeniyle verir. Hazır malzemeler ham koordinatı okuyordu: ağaç kartı atlasın başka köşesini, minare
külahı kurşun yerine taşı gösteriyordu. İkinci çalıştırma bir şey değiştirmez.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from malzemeler import Graph, P, edit, library

AD = "baseColorScaleOffset"
CIKISLAR = (P.MP_BASE_COLOR, P.MP_NORMAL, P.MP_ROUGHNESS, P.MP_METALLIC, P.MP_SPECULAR, P.MP_OPACITY_MASK, P.MP_SUBSURFACE_COLOR, P.MP_EMISSIVE_COLOR,
            P.MP_AMBIENT_OCCLUSION, P.MP_WORLD_POSITION_OFFSET)

for yol in ("/Game/Materials/M_Foliage", "/Game/Materials/M_ForestFar", "/Game/Materials/M_Minaret"):
    m = unreal.load_asset(yol)
    bakilan, sira = {}, [edit.get_material_property_input_node(m, c) for c in CIKISLAR]
    while sira:
        n = sira.pop()
        if n is None or n.get_path_name() in bakilan: continue
        bakilan[n.get_path_name()] = n
        sira += edit.get_inputs_for_material_expression(m, n)
    dugumler = list(bakilan.values())
    if any(isinstance(n, unreal.MaterialExpressionVectorParameter) and str(n.get_editor_property("parameter_name")) == AD for n in dugumler):
        unreal.log(f"ZEMIN {m.get_name()}: koordinat zaten düzeltilmiş")
        continue
    ham = [n for n in dugumler if isinstance(n, unreal.MaterialExpressionTextureCoordinate) and n.get_editor_property("coordinate_index") == 0]
    g, bag = Graph(m), 0
    olcek = g.vector(AD, (1, 1, 0, 0))
    gercek = g.code("return Ham * Olcek.xy + float2(Olcek.z, Kayma);", 2, Ham=g.node("TextureCoordinate", coordinate_index=0), Olcek=olcek, Kayma=(olcek, "A"))
    for n in dugumler:
        for ad, girdi in zip(edit.get_material_expression_input_names(n), edit.get_inputs_for_material_expression(m, n)):
            if girdi in ham:
                if not edit.connect_material_expressions(gercek, "", n, str(ad)): raise RuntimeError(f"{m.get_name()}: {n.get_name()}.{ad} bağlanamadı")
                bag += 1
    if bag == 0: raise RuntimeError(f"{m.get_name()}: koordinatı okuyan düğüm bulunamadı")
    edit.recompile_material(m)
    library.save_asset(yol, only_if_is_dirty=False)
    unreal.log(f"ZEMIN {m.get_name()}: {bag} bağlantı gerçek koordinatı okuyor")
