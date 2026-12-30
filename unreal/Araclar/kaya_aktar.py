# Taranmış kaya modellerini (Brushify) Konya'nın yamaçlarına hazırlar (ecisim.ps1 bitki): Nanite kopyaları /Game/Bitki altına alınır, hepsi
# tek malzemeyi kullanır; üst yüzlerinin yükseklik ızgarası çarpışma için Data/kaya.json'a yazılır. Dokunun kendi
# rengi atılır, yalnızca lekesi kalır: ortalaması kireç taşı tonuna çekilir. Örnek verisi 0-2 renk çarpanı.
import json
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from malzemeler import Graph, P, edit, library

KLASOR, HAVA = "/Game/Bitki", "/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters"
TAS = "/Game/Brushify/Materials/Landscape/ProceduralMeshes/Rocks/"
MODELLER = {  # ad: kaynak model
    "blok_a": TAS + "Rock_05/S_Rock_05", "blok_c": TAS + "Rock_06/S_Rock_06",
    "blok_d": TAS + "Rock_02/S_Rock_02", "blok_e": TAS + "Rock_03/S_Rock_03", "blok_f": TAS + "Rock_04/S_Rock_04",
    "kayalik_a": "/Game/Brushify/Meshes/Ground/Forest/Rocks/ForestRock_03/S_ForestRock_03", "kayalik_b": TAS + "Slab_03/S_Cliff_Slab_03",
}
IZGARA = 28  # düğüm; çarpışma için üst yüz bu sıklıkta örneklenir
DOKU_BOYU = 1024  # ekran kartı belleği dar; taş yakından da bu boyda net


def ana_malzeme():
    yol = KLASOR + "/M_Kaya"
    m = unreal.load_asset(yol) if library.does_asset_exist(yol) else malzemeler.make("M_Kaya", KLASOR, unreal.Material, unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(m)
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    g = Graph(m)
    hava, S = unreal.load_asset(HAVA), unreal.MaterialSamplerType
    olcu = lambda isim: g.node("CollectionParameter", collection=hava, parameter_name=isim)
    uv = g.node("TextureCoordinate")
    renk = g.node("TextureSampleParameter2D", {"UVs": uv}, parameter_name="Renk", sampler_type=S.SAMPLERTYPE_COLOR, texture=unreal.load_asset(TAS + "Rock_05/Textures/T_Rock_05_D"))
    ort = g.node("TextureSampleParameter2D", {"UVs": uv, "Level": g.node("Constant", r=12.0)}, parameter_name="Renk", sampler_type=S.SAMPLERTYPE_COLOR,
                 texture=unreal.load_asset(TAS + "Rock_05/Textures/T_Rock_05_D"), mip_value_mode=unreal.TextureMipValueMode.TMVM_MIP_LEVEL)
    normal = g.node("TextureSampleParameter2D", {"UVs": uv}, parameter_name="Normal", sampler_type=S.SAMPLERTYPE_NORMAL, texture=unreal.load_asset(TAS + "Rock_05/Textures/T_Rock_05_N"))
    ornek = g.node("PerInstanceCustomData3Vector", data_index=0, const_default_value=unreal.LinearColor(1, 1, 1, 1))
    islak, kar = olcu("Wet"), olcu("Snowy")
    g.out(g.code("""const float3 K = float3(0.3, 0.59, 0.11);
float leke = clamp(dot(C, K) / max(dot(O, K), 0.02), 0.25, 1.9);
float3 oran = lerp(1.0, C / max(dot(C, K), 0.01) / max(O / max(dot(O, K), 0.01), 0.2), 0.5);    // taşın kendi renk oynaması
float3 c = float3(0.315, 0.268, 0.208) * leke * clamp(oran, 0.6, 1.5) * T;
float z = L.z + 14.0 * sin(L.x * 0.045 + 1.3 * sin(L.y * 0.031));
c = lerp(c, float3(0.225, 0.172, 0.118), (1.0 - smoothstep(-5.0, 32.0, z)) * 0.75);              // toprağa gömülen dip
c = lerp(c, float3(0.270, 0.222, 0.160), saturate(N.z * 1.6 - 0.75) * 0.35);                     // üstte toz ve kuru yosun
c *= lerp(1.0, 0.66, saturate(Islak));
return lerp(c, float3(0.84, 0.86, 0.90), saturate(Kar) * smoothstep(0.35, 0.75, N.z));""", 3, C=(renk, "RGB"), O=(ort, "RGB"), T=ornek, L=g.node("LocalPosition"),
                 N=g.node("VertexNormalWS"), Islak=islak, Kar=kar), P.MP_BASE_COLOR)
    g.out(normal, P.MP_NORMAL, "RGB")
    g.out(g.code("return lerp(0.92, 0.45, saturate(Islak));", 1, Islak=islak), P.MP_ROUGHNESS)
    g.out(g.scalar("Yansitma", 0.3), P.MP_SPECULAR)
    g.finish()
    edit.recompile_material(m)
    library.save_asset(yol, only_if_is_dirty=False)
    return m


def ornek_malzeme(kaynak, ana):
    """Kaynak malzemenin renk ve normal dokusunu taşıyan örnek."""
    ad = "MI_Kaya_" + kaynak.get_name().replace("MI_", "")
    yol = f"{KLASOR}/{ad}"
    mi = unreal.load_asset(yol) if library.does_asset_exist(yol) else malzemeler.make(ad, KLASOR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    edit.set_material_instance_parent(mi, ana)
    dokular = [edit.get_material_instance_texture_parameter_value(kaynak, n) for n in edit.get_texture_parameter_names(kaynak)]
    kok = kaynak.get_name().replace("MI_", "T_").replace("_Summer", "").replace("Cliff_Slab", "Slab")
    for ad, ek in (("Renk", "_D"), ("Normal", "_N")):
        t = next((d for d in dokular if d and d.get_name() == kok + ek), None)
        if not t: raise RuntimeError(f"{kaynak.get_name()}: {kok + ek} yok; bulunan {[d.get_name() for d in dokular if d]}")
        if t.get_editor_property("max_texture_size") != DOKU_BOYU:
            t.set_editor_property("max_texture_size", DOKU_BOYU)
            library.save_loaded_asset(t, False)
        edit.set_material_instance_texture_parameter_value(mi, ad, t)
    edit.update_material_instance(mi)
    library.save_loaded_asset(mi, False)
    return mi


def bicim(mesh):
    """Modelin üst yüzü: eşit aralıklı düğümlerde yükseklik (m), boş düğüm null. Çarpışma bundan hesaplanır (Data/kaya.json)."""
    k = mesh.get_bounding_box()
    x0, y0, ax, ay = k.min.x, k.min.y, (k.max.x - k.min.x) / (IZGARA - 1), (k.max.y - k.min.y) / (IZGARA - 1)
    ust = [[None] * IZGARA for _ in range(IZGARA)]
    for bolum in range(mesh.get_num_sections(0)):
        kose, sira = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, bolum)[:2]
        yer = [((v.x - x0) / ax, (v.y - y0) / ay, v.z / 100) for v in kose]
        for t in range(0, len(sira), 3):
            a, b, c = (yer[i] for i in sira[t:t + 3])
            n = 1 + math.ceil(2 * max(abs(a[i] - b[i]) + abs(b[i] - c[i]) + abs(c[i] - a[i]) for i in (0, 1)))
            for p in range(n + 1):
                for q in range(n + 1 - p):
                    u, v = p / n, q / n
                    x, y, z = (a[i] + (b[i] - a[i]) * u + (c[i] - a[i]) * v for i in range(3))
                    i, j = round(x), round(y)
                    if ust[i][j] is None or z > ust[i][j]: ust[i][j] = z
    return {"x0": round(x0 / 100, 4), "y0": round(y0 / 100, 4), "step_x": round(ax / 100, 5), "step_y": round(ay / 100, 5), "rows": IZGARA, "columns": IZGARA,
            "top": [None if z is None else round(z, 3) for satir in ust for z in satir]}


def main():
    ana, bicimler = ana_malzeme(), {}
    for ad, kaynak in MODELLER.items():
        yol = f"{KLASOR}/SM_{ad}"
        ilk = unreal.load_asset(kaynak)
        if not ilk: raise RuntimeError(kaynak + " yok: önce Konya dünyası kurulmalı")
        mesh = unreal.load_asset(yol) if library.does_asset_exist(yol) else library.duplicate_asset(kaynak, yol)
        for i, yuva in enumerate(ilk.static_materials): mesh.set_material(i, ornek_malzeme(yuva.material_interface, ana))
        n = mesh.get_editor_property("nanite_settings")
        n.enabled = True
        n.set_editor_property("fallback_percent_triangles", 0.1)
        mesh.set_editor_property("nanite_settings", n)
        # Kopyanın sınırı kaba kademeden hesaplanır, o çizilenden küçük olabilir: kaya ekranın kenarında erken kaybolmasın.
        for yon in ("positive", "negative"): mesh.set_editor_property(yon + "_bounds_extension", unreal.Vector(0, 0, 0))
        k, tam = mesh.get_bounding_box(), ilk.get_bounding_box()
        artan = lambda a, b: unreal.Vector(max(a.x - b.x, 0), max(a.y - b.y, 0), max(a.z - b.z, 0))
        mesh.set_editor_property("positive_bounds_extension", artan(tam.max, k.max))
        mesh.set_editor_property("negative_bounds_extension", artan(k.min, tam.min))
        library.save_asset(yol, only_if_is_dirty=False)
        k = mesh.get_bounding_box()
        bicimler[ad] = bicim(ilk)
        dolu = sum(z is not None for z in bicimler[ad]["top"])
        unreal.log(f"AKTARILDI {ad}: {k.max.x - k.min.x:.0f} x {k.max.y - k.min.y:.0f} x {k.max.z - k.min.z:.0f} cm, taban {k.min.z:.0f}, dolu düğüm {dolu}/{IZGARA * IZGARA}")
    with open(os.path.join(malzemeler.project, "Data", "kaya.json"), "w", encoding="utf-8") as f: json.dump(bicimler, f, separators=(",", ":"))


main()
