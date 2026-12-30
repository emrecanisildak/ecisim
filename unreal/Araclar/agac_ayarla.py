"""Hazır ağaç, çalı ve çim modellerini Konya dünyasına uyarlar (ecisim.ps1 bitki).

Modeller Nanite'a alınır, uzakta vokselle çizilir: orman kendi kendini kırpar ve hız haritası geçişinde ayrıca çizilmez.
Paketin rüzgâr düğümü Nanite'ta köşeleri savurduğundan sade bir salınımla değiştirilir. Paketin renk çarpanları ağacı gölgede siyaha düşürüyordu; yaprak ve kabuk ölçülmüş yansıtma düzeyine çıkarılır.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from malzemeler import Graph, P

KOK = "/Game/Brushify/Meshes/Foliage"
YER = "/Game/Brushify/Materials/Landscape/ProceduralMeshes/Foliage"
MODELLER = ([f"{KOK}/Trees/Cedar/S_Cedar_{b}" for b in ("Small", "Medium", "Large")] + [f"{KOK}/Trees/Maple/S_Maple_{b}" for b in ("Medium", "Large")]
            + [f"{KOK}/Bushes/GenericBush/S_GenericBush_{b}" for b in ("Small", "Medium", "Large")]
            + [f"{YER}/Grass/S_LongGrass", f"{YER}/Grass/S_ShortGrass", f"{YER}/Clovers/S_Clovers_01", f"{YER}/Clovers/S_Clovers_02", f"{YER}/Branches/S_Branches"])
RENK = {  # malzeme örneği: (Tint, SSS Multiplier)
    f"{KOK}/Trees/Cedar/Materials/Green/MI_CedarLeaves": ((0.88, 0.90, 0.76), 1.5),
    f"{KOK}/Trees/Cedar/Materials/Green/MI_CedarBark": ((1.5, 1.4, 1.3), None),
    f"{KOK}/Trees/Maple/Materials/Green/MI_MapleLeaves": ((0.76, 0.84, 0.52), 2.6),
    f"{KOK}/Trees/Maple/Materials/Green/MI_MapleBark": ((0.85, 0.83, 0.75), None),
    f"{KOK}/Trees/Maple/Materials/Green/MI_MapleTrunk": ((0.85, 0.83, 0.75), None),
    f"{KOK}/Bushes/GenericBush/Materials/Green/MI_GenericBushLeaves": ((0.80, 0.80, 0.68), 1.6),
}
HAVA = "/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters"
# Gövde boyla orantılı eğilir, yaprak titrer. Yaprak: 1, kabukta 0 (paketin kendi parametresi).
RUZGAR = """
float2 m = W.xy / 100.0;
float boy = max(L.z, 0.0) / 100.0, guc = saturate(0.15 + Guc * 1.3);
float esinti = 0.45 + 0.55 * sin(dot(m, float2(0.045, 0.03)) - Z * 0.9) * sin(dot(m, float2(-0.02, 0.05)) - Z * 0.63);
float3 yon = float3(0.8, 0.6, 0.0);
float3 egil = yon * Egil * pow(boy, 1.6) * (esinti + 0.18 * sin(Z * 1.7 + dot(m, float2(0.11, 0.07))));
float3 p = W / 100.0;
float3 titre = float3(sin(p.x * 2.1 + p.z * 1.3 + Z * 4.1), sin(p.y * 2.3 - p.z * 1.1 + Z * 3.7), sin(p.x * 1.7 + p.y * 1.9 + Z * 4.6)) * Titre * saturate(Yaprak) * saturate(boy);
return (egil + titre * (0.5 + 0.5 * esinti)) * guc;
"""
library, edit = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary

ana = {}
for yol in MODELLER:
    mesh = unreal.load_asset(yol)
    if mesh is None:
        unreal.log_warning(f"BITKI yok: {yol}")
        continue
    for yuva in mesh.static_materials:
        if yuva.material_interface: ana[yuva.material_interface.get_base_material().get_path_name()] = yuva.material_interface.get_base_material()
    n = mesh.get_editor_property("nanite_settings")
    n.enabled = True
    n.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.VOXELIZE)
    n.set_editor_property("fallback_percent_triangles", 0.1)
    mesh.set_editor_property("nanite_settings", n)
    library.save_asset(yol, only_if_is_dirty=False)
for m in ana.values():
    m.set_editor_property("used_with_nanite", True)
    g, ot = Graph(m), "Grass" in m.get_name()
    eski = edit.get_material_property_input_node(m, P.MP_WORLD_POSITION_OFFSET)
    if not (isinstance(eski, unreal.MaterialExpressionCustom) and eski.get_editor_property("description") == "Ruzgar"):
        yeni = g.code(RUZGAR, 3, W=g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS), L=g.node("LocalPosition"),
                      Z=g.node("Time"), Guc=g.node("CollectionParameter", collection=unreal.load_asset(HAVA), parameter_name="Wind Intensity"),
                      Yaprak=g.node("Constant", r=1.0) if ot else g.scalar("GlobalWindLeafSwayAmount", 1.0),
                      Egil=g.scalar("Egilme", 14.0 if ot else 0.30), Titre=g.scalar("Titreme", 0.6 if ot else 2.2))
        yeni.set_editor_property("description", "Ruzgar")
        g.out(yeni, P.MP_WORLD_POSITION_OFFSET)
    m.set_editor_property("used_with_voxels", True)
    edit.recompile_material(m)
    library.save_asset(m.get_path_name().split(".")[0], only_if_is_dirty=False)
for yol, (renk, gecirgen) in RENK.items():
    mi = unreal.load_asset(yol)
    edit.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*renk, 1))
    if gecirgen is not None: edit.set_material_instance_scalar_parameter_value(mi, "SSS Multiplier", gecirgen)
    edit.update_material_instance(mi)
    library.save_asset(yol, only_if_is_dirty=False)
unreal.log(f"BITKI {len(MODELLER)} model Nanite, {len(ana)} ana malzeme, {len(RENK)} renk")
