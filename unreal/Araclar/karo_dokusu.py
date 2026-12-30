"""Karolardaki hazır malzemelerin eksikleri (ecisim.ps1 zemin): ağaç kartının ve minarenin doku koordinatı, ağacın ve simge yapının karı.

Karo paketleyicisi koordinatı 16 bite sıkıştırır, gerçek değerin ölçeğini ve kaymasını karonun malzemesine yazar; Cesium bunu
baseColorScaleOffset değişkeniyle verir. Hazır malzemeler ham koordinatı okuyordu: ağaç kartı atlasın başka köşesini, minare
külahı kurşun yerine taşı gösteriyordu. Kar bilmeyen malzemenin rengi karla karışır: ağaçta dala tutunduğu kadar, kubbede üst yüzde.
İkinci çalıştırma bir şey değiştirmez.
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

HAVA = "/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters"
KAR = {
    # kışın yaprağı dökülen ağacın dalları görünür: yeşil boz kahveye döner, kar üst dallara öbek öbek tutunur
    "/Game/Materials/M_Foliage": """float k = saturate(Kar), l = dot(C, float3(0.3, 0.59, 0.11));
float3 q = Yer / 45.0; float n = 0.5 + 0.5 * sin(q.x + 1.7 * sin(q.y * 0.7)) * sin(q.y * 1.1 + 1.3 * sin(q.z)) * sin(q.z * 0.9 + q.x * 0.6);
C = lerp(C, l * float3(1.25, 0.98, 0.74), 0.75 * k);
return lerp(C, float3(0.80, 0.82, 0.86), k * Pay * smoothstep(0.35, 0.80, n));""",
    "/Game/Materials/M_NationalLandmark": "return lerp(C, float3(0.84, 0.865, 0.905), saturate(Kar) * Pay * smoothstep(0.42, 0.78, N.z));"}
for (yol, kod), pay in zip(KAR.items(), (0.60, 0.92)):
    m = unreal.load_asset(yol)
    if "KarPayi" in [str(ad) for ad in edit.get_scalar_parameter_names(m)]:
        unreal.log(f"ZEMIN {m.get_name()}: karı zaten var")
        continue
    renk, cikis = edit.get_material_property_input_node(m, P.MP_BASE_COLOR), edit.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
    g = Graph(m)
    girdi = {"C": (renk, cikis), "Kar": g.node("CollectionParameter", collection=unreal.load_asset(HAVA), parameter_name="Snowy"), "Pay": g.scalar("KarPayi", pay)}
    if "Yer" in kod: girdi["Yer"] = g.node("WorldPosition")
    else: girdi["N"] = g.node("VertexNormalWS")
    g.out(g.code(kod, 3, **girdi), P.MP_BASE_COLOR)
    edit.recompile_material(m)
    library.save_asset(yol, only_if_is_dirty=False)
    unreal.log(f"ZEMIN {m.get_name()}: kar eklendi")
m = unreal.load_asset("/Game/Materials/M_ForestFar")
if edit.get_material_default_scalar_parameter_value(m, "WeatherSnow") > 0.5:  # uzak orman hamur gibi bembeyaz oluyordu: dalların arası görünsün
    for n in edit.get_material_expressions(m) if hasattr(edit, "get_material_expressions") else unreal.ObjectIterator(unreal.MaterialExpressionScalarParameter):
        if isinstance(n, unreal.MaterialExpressionScalarParameter) and n.get_outer() == m and str(n.get_editor_property("parameter_name")) == "WeatherSnow":
            n.set_editor_property("default_value", 0.42)
    edit.recompile_material(m)
    library.save_asset(m.get_path_name().split(".")[0], only_if_is_dirty=False)
    unreal.log("ZEMIN M_ForestFar: karı seyreltildi")
