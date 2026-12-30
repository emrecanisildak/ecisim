# bitki_uret.py'nin modellerini Unreal'a alır, ortak malzemesini kurar (ecisim.ps1 bitki). Çıktı: /Game/Bitki
import glob
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from malzemeler import Graph, P, edit, library, tools

KLASOR = "/Game/Bitki"
HAVA = "/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters"
kaynak = os.path.join(malzemeler.project, "Saved", "Uretilen", "Bitki").replace("\\", "/")


def bitki_malzemesi(ad, yaprak):
    """Renk köşelerde; örnek verisi 0-2 renk çarpanı. Rüzgâr yalnızca yakında çizilir (bileşendeki WPO uzaklığı)."""
    yol = f"{KLASOR}/{ad}"  # var olan silinmez, içi yenilenir: modellerin bağı kopmasın
    m = unreal.load_asset(yol) if library.does_asset_exist(yol) else malzemeler.make(ad, KLASOR, unreal.Material, unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(m)
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("used_with_voxels", True)  # uzaktaki bitki vokselle çizilir; bayrak yoksa siyah kalır
    m.set_editor_property("used_with_instanced_static_meshes", True)
    g = Graph(m)
    hava = unreal.load_asset(HAVA)
    olcu = lambda isim: g.node("CollectionParameter", collection=hava, parameter_name=isim)
    kose, golge = g.node("VertexColor"), g.node("TextureCoordinate", coordinate_index=1)
    ornek = g.node("PerInstanceCustomData3Vector", data_index=0, const_default_value=unreal.LinearColor(1, 1, 1, 1))
    renk = g.code("""float3 c = pow(max(C, 0.0), 2.2) * T;
c = lerp(dot(c, float3(0.3, 0.59, 0.11)).xxx, c, Doygun) * lerp(Dip, 1.0, A);
c *= lerp(1.0, 0.78, saturate(Islak));
return lerp(c, float3(0.84, 0.86, 0.90), saturate(Kar) * smoothstep(0.35, 0.95, A) * 0.85);""", 3,
                  C=(kose, ""), A=g.code("return U.x;", 1, U=golge), T=ornek, Doygun=g.scalar("Doygunluk", 0.72), Dip=g.scalar("DipKoyulugu", 0.62), Islak=olcu("Wet"), Kar=olcu("Snowy"))
    g.out(renk, P.MP_BASE_COLOR)
    g.out(g.code("return lerp(0.6, 1.0, U.x);", 1, U=golge), P.MP_AMBIENT_OCCLUSION)
    g.out(g.scalar("Puruz", 0.82), P.MP_ROUGHNESS)
    g.out(g.scalar("Yansitma", 0.18), P.MP_SPECULAR)
    if yaprak:
        m.set_editor_property("two_sided", True)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        g.out(g.code("return C * K;", 3, C=renk, K=g.scalar("IsikGecirme", 0.45)), P.MP_SUBSURFACE_COLOR)
        # Örtü tek tek yaprak gibi değil bütün gibi aydınlansın: normal çoğunlukla yukarı bakar. Dünya uzayında verilir; böylece
        # arka yüzde çevrilmez. Uzakta çizilen vokselin normali her karede rastgele seçildiğinden orada tam yukarıdır.
        m.set_editor_property("tangent_space_normal", False)
        g.out(g.code("return normalize(lerp(N, float3(0, 0, 1), lerp(Yukari, 1.0, saturate(D / 2500.0 - 0.6))));", 3,
                     D=g.node("PixelDepth"), N=g.node("VertexNormalWS"), Yukari=g.scalar("NormalYukari", 0.72)), P.MP_NORMAL)
        uv = g.node("TextureCoordinate")
        yer = g.node("WorldPosition")
        g.out(g.code("""float2 p = W.xy / 100.0;
float ara = 0.35 + 0.65 * sin(dot(p, float2(0.09, 0.05)) - Z * 1.7) * sin(dot(p, float2(-0.04, 0.11)) - Z * 1.1);
float ince = sin(dot(p, float2(1.9, 2.3)) + U.y * 6.28 - Z * (5.0 + U.y * 3.0));
float g = saturate(0.18 + Guc * 1.4) * (0.55 + 0.45 * ara);
float3 yon = normalize(float3(0.8, 0.6, 0.0));
return (yon * (ara * 0.7 + 0.5) + float3(ince * 0.35, -ince * 0.3, 0.0)) * U.x * g * Boy * float3(1, 1, 1) - float3(0, 0, abs(ara) * U.x * g * Boy * 0.18);""", 3,
                     W=yer, U=uv, Z=g.node("Time"), Guc=olcu("Wind Intensity"), Boy=g.scalar("Salinim", 14)), P.MP_WORLD_POSITION_OFFSET)
    g.finish()
    edit.recompile_material(m)
    library.save_asset(m.get_path_name().split(".")[0])
    return m


def aktarma():
    temel = unreal.load_asset("/Interchange/Pipelines/DefaultFBXOBJAssetsPipeline")
    if library.does_asset_exist(KLASOR + "/Gecici_Aktarim"): library.delete_asset(KLASOR + "/Gecici_Aktarim")
    p = tools.duplicate_asset("Gecici_Aktarim", KLASOR, temel)
    p.material_pipeline.set_editor_property("import_materials", False)
    p.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
    p.mesh_pipeline.set_editor_property("build_nanite", True)
    p.mesh_pipeline.set_editor_property("generate_lightmap_u_vs", False)
    p.mesh_pipeline.set_editor_property("collision", False)
    p.common_meshes_properties.set_editor_property("recompute_normals", False)  # yumuşak ışık için eğilen normaller korunur
    yigin = unreal.InterchangePipelineStackOverride()
    yigin.add_pipeline(p)
    return yigin


def main():
    secilen = os.environ.get("ECISIM_BITKI", "").split()  # yalnızca bu modeller; "malzeme" ise hiçbiri
    ot, tas = bitki_malzemesi("M_Bitki", True), bitki_malzemesi("M_Tas", False)
    dosyalar = [d for d in sorted(glob.glob(kaynak + "/SM_*.fbx")) if not secilen or os.path.basename(d)[3:-4] in secilen]
    secenek, isler = aktarma(), []
    for dosya in dosyalar:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = dosya, KLASOR, os.path.basename(dosya)[:-4]
        t.automated, t.save, t.replace_existing, t.options = True, False, True, secenek
        isler.append(t)
    tools.import_asset_tasks(isler)
    for t in isler:
        yol = f"{KLASOR}/{t.destination_name}"
        mesh = unreal.load_asset(yol)
        if not isinstance(mesh, unreal.StaticMesh): raise RuntimeError(f"{yol} alınamadı")
        ad = t.destination_name[3:]
        sert = ad.startswith(("cakil", "tas"))
        mesh.set_material(0, tas if sert else ot)
        n = mesh.get_editor_property("nanite_settings")
        n.enabled = True
        n.set_editor_property("explicit_tangents", False)
        n.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.NONE if sert else unreal.NaniteShapePreservation.VOXELIZE)
        n.set_editor_property("fallback_percent_triangles", 0.1)
        mesh.set_editor_property("nanite_settings", n)
        library.save_asset(yol, only_if_is_dirty=False)
        k = mesh.get_bounding_box()
        unreal.log(f"AKTARILDI {ad}: {k.max.x - k.min.x:.0f} x {k.max.y - k.min.y:.0f} x {k.max.z:.0f} cm, renkli {unreal.EditorStaticMeshLibrary.has_vertex_colors(mesh)}")
    library.delete_asset(KLASOR + "/Gecici_Aktarim")


main()
