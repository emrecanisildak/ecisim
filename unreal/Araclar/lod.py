# Varlık modellerinin uzak kademeleri. Kademeler ekrandaki boya göre seçilir; yakındaki araç ve içinde oturulan kokpit hep özgün modeldir.
# İçe aktarma (`ecisim.ps1 aktar`) her modelde çağırır. ECISIM_LOD verilirse tek başına çalışır, eksik modelleri tamamlar.
import os
import time

import unreal

AYAR = "/Game/AssetStore/Ana/DA_Kademe"
KADEMELER = ((1.0, 1.0), (0.45, 0.25), (0.12, 0.04))  # ekran boyu, üçgen payı
INCE = ((1.0, 1.0), (0.38, 0.5), (0.12, 0.08))  # dışı ayrıntılı çizilen helikopterler: cam fitili ve borular %25'te bozuluyor
alt = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
library = unreal.EditorAssetLibrary


def ayar(kademeler=KADEMELER):
    yol = AYAR + ("_Ince" if kademeler is INCE else "")
    if library.does_asset_exist(yol):
        varlik = unreal.load_asset(yol)
        eski = [(g.get_editor_property("screen_size").get_editor_property("default"), g.get_editor_property("reduction_settings").get_editor_property("num_of_triangles_percentage"))
                for g in varlik.get_editor_property("lod_groups")]
        if len(eski) == len(kademeler) and all(abs(a - b) < 1e-4 for x, y in zip(eski, kademeler) for a, b in zip(x, y)):
            return varlik
    else:
        uretici = unreal.DataAssetFactory()
        uretici.set_editor_property("data_asset_class", unreal.SkeletalMeshLODSettings)
        klasor, ad = yol.rsplit("/", 1)
        varlik = unreal.AssetToolsHelpers.get_asset_tools().create_asset(ad, klasor, unreal.SkeletalMeshLODSettings, uretici)
    gruplar = []
    for ekran, pay in kademeler:
        azalt = unreal.SkeletalMeshOptimizationSettings()
        azalt.set_editor_property("num_of_triangles_percentage", pay)
        azalt.set_editor_property("recalc_normals", False)
        grup = unreal.SkeletalMeshLODGroupSettings()
        grup.set_editor_property("screen_size", unreal.PerPlatformFloat(default=ekran))
        grup.set_editor_property("lod_hysteresis", 0.02)
        grup.set_editor_property("reduction_settings", azalt)
        gruplar.append(grup)
    varlik.set_editor_property("lod_groups", gruplar)
    library.save_loaded_asset(varlik, False)
    return varlik


def kur(mesh, kademeler=KADEMELER):
    """Kademeleri eksik veya fazlaysa yeniden üretir; değiştiyse True."""
    if alt.get_lod_count(mesh) == len(KADEMELER):
        return False
    mesh.set_editor_property("lod_settings", ayar(kademeler))
    if not alt.regenerate_lod(mesh, len(KADEMELER), True) or alt.get_lod_count(mesh) != len(KADEMELER):
        raise RuntimeError(f"{mesh.get_name()}: kademeler üretilemedi")
    return True


def hepsi():
    # ECISIM_LOD: "sıra/kaç", modeller süreçlere bölünür; ECISIM_LOD_SURE: s, dolunca kalanı sonraki çalıştırmaya bırakır.
    sira, kac = map(int, os.environ["ECISIM_LOD"].split("/"))
    bitis = time.time() + float(os.environ.get("ECISIM_LOD_SURE", "1e9"))
    adlar = os.environ.get("ECISIM_LOD_AD", "").split()
    varliklar = [v for v in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path("/Game/AssetStore", True) if str(v.asset_class_path.asset_name) == "SkeletalMesh"]
    varliklar = sorted((v for v in varliklar if not adlar or str(v.asset_name) in adlar), key=lambda v: str(v.asset_name))[sira::kac]
    kalan = 0
    for v in varliklar:
        if time.time() > bitis:
            kalan += 1
            continue
        mesh, basla = v.get_asset(), time.time()
        if kur(mesh):
            library.save_loaded_asset(mesh, False)
            print("KADEME", v.asset_name, [alt.get_num_verts(mesh, i) for i in range(alt.get_lod_count(mesh))], f"{time.time() - basla:.1f} s")
        mesh = None
        unreal.SystemLibrary.collect_garbage()
    print("KADEME_BITTI bakılmayan", kalan)


if os.environ.get("ECISIM_LOD"):
    hepsi()
