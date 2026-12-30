# Araç ve yaya aktarımının ortak işleri (arac_aktar.py, yaya_aktar.py): malzeme, doku ve FBX boru hattı.
import os

import unreal

import malzemeler
from malzemeler import Graph, edit, library, tools

HAVA = "/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters"
GECE = "/Game/Materials/MPC_AISimNight"


def malzeme(yol, **ozellik):
    """Var olan silinmez, içi yenilenir: modellerin bağı kopmasın."""
    klasor, ad = yol.rsplit("/", 1)
    m = unreal.load_asset(yol) if library.does_asset_exist(yol) else malzemeler.make(ad, klasor, unreal.Material, unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(m)
    for k, v in ozellik.items(): m.set_editor_property(k, v)
    return m, Graph(m)


def bitir(m, g):
    g.finish()
    edit.recompile_material(m)
    library.save_asset(m.get_path_name().split(".")[0], only_if_is_dirty=False)
    return m


def ornek(yol, ana, dokular=None, sayilar=None):
    """Malzeme örneği."""
    klasor, ad = yol.rsplit("/", 1)
    mi = unreal.load_asset(yol) if library.does_asset_exist(yol) else tools.create_asset(ad, klasor, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    edit.set_material_instance_parent(mi, ana)
    for k, v in (dokular or {}).items(): edit.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in (sayilar or {}).items(): edit.set_material_instance_scalar_parameter_value(mi, k, v)
    edit.update_material_instance(mi)
    library.save_asset(yol, only_if_is_dirty=False)
    return mi


def dokular(isler, yenile=False):
    """[(dosya, varlık yolu, tür)]: tür renk, ortme (saydamlığı kesme eşiği), normal (OpenGL), veri (yarım duyarlıklı sayılar)."""
    yeni = []
    for dosya, yol, _ in isler:
        if library.does_asset_exist(yol) and not yenile: continue
        t = unreal.AssetImportTask()
        t.destination_path, t.destination_name = yol.rsplit("/", 1)
        t.filename, t.automated, t.save, t.replace_existing = dosya, True, False, True
        yeni.append(t)
    if yeni: tools.import_asset_tasks(yeni)
    sonuc = []
    for dosya, yol, tur in isler:
        d = unreal.load_asset(yol)
        if d is None: raise RuntimeError(f"{dosya} alınamadı")
        ayar = {"renk": {}, "ortme": {"do_scale_mips_for_alpha_coverage": True, "alpha_coverage_thresholds": unreal.Vector4(0, 0, 0, 0.4)},
                "normal": {"srgb": False, "compression_settings": unreal.TextureCompressionSettings.TC_NORMALMAP, "flip_green_channel": True, "max_texture_size": 1024},
                "veri": {"srgb": False, "compression_settings": unreal.TextureCompressionSettings.TC_HDR, "mip_gen_settings": unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                         "filter": unreal.TextureFilter.TF_NEAREST, "never_stream": True, "address_x": unreal.TextureAddress.TA_CLAMP, "address_y": unreal.TextureAddress.TA_CLAMP}}[tur]
        for k, v in ayar.items(): d.set_editor_property(k, v)
        library.save_asset(yol, only_if_is_dirty=False)
        sonuc.append(d)
    return sonuc


def modeller(isler, klasor, nanite):
    """[(dosya, ad)] -> yüklenmiş modeller. Çarpışma yok, normaller dosyadan, UV'ler tam duyarlıkta."""
    gecici = f"{klasor}/Gecici_Aktarim"
    if library.does_asset_exist(gecici): library.delete_asset(gecici)
    p = tools.duplicate_asset("Gecici_Aktarim", klasor, unreal.load_asset("/Interchange/Pipelines/DefaultFBXOBJAssetsPipeline"))
    p.material_pipeline.set_editor_property("import_materials", False)
    p.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
    p.mesh_pipeline.set_editor_property("build_nanite", nanite)
    p.mesh_pipeline.set_editor_property("generate_lightmap_u_vs", False)
    p.mesh_pipeline.set_editor_property("collision", False)
    p.common_meshes_properties.set_editor_property("recompute_normals", False)
    p.common_meshes_properties.set_editor_property("use_full_precision_u_vs", True)
    y = unreal.InterchangePipelineStackOverride()
    y.add_pipeline(p)
    gorev = []
    for dosya, ad in isler:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = dosya, klasor, ad
        t.automated, t.save, t.replace_existing, t.options = True, False, True, y
        gorev.append(t)
    for i in range(0, len(gorev), 10):  # hepsi birden belleği doldurur
        tools.import_asset_tasks(gorev[i:i + 10])
        for t in gorev[i:i + 10]: library.save_asset(f"{klasor}/{t.destination_name}", only_if_is_dirty=False)
        unreal.SystemLibrary.collect_garbage()
    sonuc = []
    for dosya, ad in isler:
        m = unreal.load_asset(f"{klasor}/{ad}")
        if not isinstance(m, unreal.StaticMesh): raise RuntimeError(f"{dosya} alınamadı")
        sonuc.append(m)
    library.delete_asset(gecici)
    return sonuc


def dizi(yol, dosyalar, tur):
    """PNG'lerden doku dizisi; katların kendi varlıkları diziyle birlikte durur."""
    klasor = yol.rsplit("/", 1)[0] + "/Kat"
    ayar = {"renk": (True, unreal.TextureCompressionSettings.TC_DEFAULT), "normal": (False, unreal.TextureCompressionSettings.TC_NORMALMAP), "orm": (False, unreal.TextureCompressionSettings.TC_MASKS),
            "renk_alfa": (True, unreal.TextureCompressionSettings.TC_BC7), "veri": (False, unreal.TextureCompressionSettings.TC_BC7)}[tur]
    gorev = []
    for d in dosyalar:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name, t.automated, t.save, t.replace_existing = d, klasor, "T_" + os.path.basename(d)[:-4], True, False, True
        gorev.append(t)
    tools.import_asset_tasks(gorev)
    katlar = [unreal.load_asset(f"{klasor}/{t.destination_name}") for t in gorev]
    for k in katlar:
        k.set_editor_property("srgb", ayar[0])
        k.set_editor_property("compression_settings", ayar[1])
        library.save_asset(k.get_path_name().split(".")[0], only_if_is_dirty=False)
    a = unreal.load_asset(yol) if library.does_asset_exist(yol) else tools.create_asset(yol.rsplit("/", 1)[1], yol.rsplit("/", 1)[0], unreal.Texture2DArray, unreal.Texture2DArrayFactory())
    a.set_editor_property("source_textures", [])  # aynı nesneler yeniden atanırsa dizi yenilenmez
    a.set_editor_property("source_textures", katlar)
    for k, v in (("srgb", ayar[0]), ("compression_settings", ayar[1]), ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE), ("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD),
                 ("address_x", unreal.TextureAddress.TA_WRAP), ("address_y", unreal.TextureAddress.TA_WRAP)): a.set_editor_property(k, v)
    if tur in ("renk_alfa", "veri"): a.set_editor_property("never_stream", True)  # yakınlığı akış hesaplayamaz (dünya uzayı UV): en bulanık kat kalırdı
    library.save_asset(yol, only_if_is_dirty=False)
    return a


def uv(g, sira): return g.node("TextureCoordinate", coordinate_index=sira)
def uzakta(g):
    """Kameranın yakınında 0: orada sokak lambası gerçek ışıktır (TRLamps), malzemenin kendi ışıması yalnızca uzakta kalır."""
    return g.code("float d = distance(Yer, Goz); return R < 1.0 ? 1.0 : smoothstep(0.7 * R, R, d);  // UZAKTA", 1,
                  Yer=g.node("WorldPosition"), Goz=g.node("CameraPositionWS"), R=olcu(g, GECE, "LampNear"))


def olcu(g, yer, ad): return g.node("CollectionParameter", collection=unreal.load_asset(yer), parameter_name=ad)
