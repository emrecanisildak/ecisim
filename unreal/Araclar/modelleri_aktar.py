# Data/visuals.json ve visuals_kutuphane.json içindeki modelleri, klipleri ve ek parçaları AssetStore'dan Unreal'a alır, malzemelerini kurar.
# `ecisim.ps1 aktar` çalıştırır. Önce Blender, Saved/Malzeme klasörüne malzeme değerlerini ve ortak dokuları yazmış olmalıdır.
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ates_malzemesi
import isik_profili
import lod
import malzemeler

library, tools, project = malzemeler.library, malzemeler.tools, malzemeler.project
store = os.path.normpath(os.path.join(project, "..", "AssetStore"))
scratch = os.path.join(project, "Saved", "Malzeme").replace("\\", "/")
types = {}
for name in ("visuals.json", "visuals_kutuphane.json"):  # elle kurulan ve üretilen türler
    with open(os.path.join(project, "Data", name), encoding="utf-8") as f:
        visuals = json.load(f)
    types.update({**visuals["types"], **visuals["people"]})  # people: yalnızca araçların içinde görünen kişiler


def model_file(visual):
    return visual.get("trimmed", visual["source"])  # trimmed: betiğin eski panelini söktüğü kopya (kokpit_uret.py)


def source_file(name, source):
    # Uretilen/: kütüphanede olmayan, bu projenin betiklerinin ürettiği modeller
    file = os.path.join(project, "Saved", source) if source.startswith("Uretilen/") else os.path.join(store, source)
    if not os.path.isfile(file):
        raise RuntimeError(f"{name}: {file} yok")
    return file.replace("\\", "/")


def import_task(file, path, options=None):
    folder, asset = path.rsplit("/", 1)
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = file, folder, asset
    task.automated, task.save, task.replace_existing = True, True, True
    task.options = options
    return task


def drawn_here(visual):
    return visual["source"].startswith("Uretilen/")  # bu projede çizilen araç; ötekiler AssetStore'dan


def mesh_options(animations, own_normals=False):
    """Unreal'ın kendi FBX yolu; yalnızca malzeme ve doku almaz, onları malzemeler.py kurar.
    own_normals: yüzey yönleri dosyadan alınır. Unreal kendi hesaplarsa pencere kesiminin ince yüzleri koyu dişler bırakıyor."""
    base = unreal.load_asset("/Interchange/Pipelines/DefaultFBXOBJAssetsPipeline")
    pipeline = tools.duplicate_asset("Gecici_Aktarim", malzemeler.MASTERS, base)
    pipeline.material_pipeline.set_editor_property("import_materials", False)
    pipeline.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
    pipeline.animation_pipeline.set_editor_property("import_animations", animations)
    pipeline.mesh_pipeline.set_editor_property("create_physics_asset", False)
    if own_normals:
        pipeline.common_meshes_properties.set_editor_property("recompute_normals", False)
    pipeline.mesh_pipeline.set_editor_property("build_nanite", False)  # küçük düğmeleri sadeleştirip bozuyor
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipeline)
    return stack


def animation_options(mesh):
    options = unreal.FbxImportUI()
    options.import_mesh = False
    options.import_animations = True
    options.import_materials = False
    options.import_textures = False
    options.automated_import_should_detect_type = False
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
    options.skeleton = unreal.load_asset(mesh).skeleton
    return options


def main():
    only = os.environ.get("ECISIM_TUR", "").split()  # yalnızca bu türlerin malzemesi yenilenir; boşsa hepsi
    chosen = {name: v for name, v in types.items() if not only or name in only}
    if library.does_asset_exist(malzemeler.MASTERS + "/Gecici_Aktarim"):
        library.delete_asset(malzemeler.MASTERS + "/Gecici_Aktarim")

    # Betiğin ürettiği model değiştiyse eskisi iskeletiyle birlikte silinir, yeniden alınır.
    made = {}
    for name, visual in chosen.items():
        for file, path, up in [(model_file(visual), visual["mesh"], "..")] + [(e["source"], e["mesh"], ".") for e in visual.get("extras", [])]:
            if file.startswith("Uretilen/"):
                with open(os.path.join(os.path.dirname(source_file(name, file)), up, "ozet.txt"), encoding="ascii") as f:
                    made[path] = f.read() + (" yon" if path == visual["mesh"] and drawn_here(visual) else "")
                if library.does_asset_exist(path) and not malzemeler.unchanged(path, made[path]):
                    library.delete_directory(path.rsplit("/", 1)[0])

    for animated, own in ((False, True), (False, False), (True, False)):  # kişilerin klipleri modelin dosyasındadır
        tasks = {}
        for name, visual in chosen.items():
            if visual.get("animated", False) == animated and drawn_here(visual) == own and not library.does_asset_exist(visual["mesh"]):
                tasks[visual["mesh"]] = import_task(source_file(name, model_file(visual)), visual["mesh"])
            for extra in visual.get("extras", []):  # modele takılan sabit parçalar
                if not animated and not own and not library.does_asset_exist(extra["mesh"]):
                    tasks[extra["mesh"]] = import_task(source_file(name, extra["source"]), extra["mesh"])
        if tasks:
            options = mesh_options(animated, own)
            for task in tasks.values():
                task.options = options
            tools.import_asset_tasks(list(tasks.values()))
            library.delete_asset(malzemeler.MASTERS + "/Gecici_Aktarim")
            for path in tasks.keys() & made.keys():
                malzemeler.stamp(unreal.load_asset(path), made[path])

    clips = {}
    for name, visual in chosen.items():
        for clip in visual.get("clips", {}).values():
            if not library.does_asset_exist(clip["anim"]):
                clips[clip["anim"]] = import_task(source_file(name, clip["source"]), clip["anim"], animation_options(visual["mesh"]))
    tools.import_asset_tasks(list(clips.values()))

    tables = {}
    for name, visual in chosen.items():
        for key, path in [(name, visual["mesh"])] + [(e["mesh"], e["mesh"]) for e in visual.get("extras", [])]:
            with open(f"{scratch}/{path.rsplit('/', 1)[1][3:]}.json", encoding="utf-8") as f:
                tables[key] = json.load(f)
        for slot, values in visual.get("looks", {}).items():  # bu modele özgü renk
            tables[name][slot].update(values)
    shared = malzemeler.shared_assets(scratch)
    masters = malzemeler.Masters(shared)
    wanted = set().union(*(malzemeler.wanted_textures(t) for t in tables.values()))
    textures = malzemeler.import_textures(wanted)

    dressed = set()
    for name, visual in chosen.items():
        mesh = unreal.load_asset(visual["mesh"])
        if not isinstance(mesh, unreal.SkeletalMesh):
            raise RuntimeError(f"{name}: {visual['mesh']} iskeletli model olarak alınamadı ({mesh})")
        if visual["mesh"] not in dressed:
            dressed_now = malzemeler.dress(mesh, tables[name], masters, textures, visual.get("dirt", 0.35))
            if lod.kur(mesh, lod.INCE if visual["source"].startswith("Uretilen/Govde/") else lod.KADEMELER) or dressed_now:
                library.save_loaded_asset(mesh, False)
            dressed.add(visual["mesh"])
        for extra in visual.get("extras", []):
            part = unreal.load_asset(extra["mesh"])
            if not isinstance(part, unreal.StaticMesh):
                raise RuntimeError(f"{name}: {extra['mesh']} sabit model olarak alınamadı ({part})")
            if malzemeler.dress_static(part, tables[extra["mesh"]], masters, textures):
                library.save_loaded_asset(part, False)
        unreal.log(f"AKTARILDI {name}: {len(mesh.materials)} malzeme")
        for clip in visual.get("clips", {}).values():
            anim = unreal.load_asset(clip["anim"])
            if not isinstance(anim, unreal.AnimSequence):
                raise RuntimeError(f"{name}: {clip['anim']} klip olarak alınamadı ({anim})")
    for kind in ("Alev", "Hud", "Ekran", "Ayna", "Duman", "Pervane", "Hale", "SuIzi", "Buhar", "Zemin", "Vizor"):
        masters.get(kind)
    ates_malzemesi.kur()
    malzemeler.panel(masters)
    isik_profili.build(scratch)
    unreal.log("AKTARILDI hepsi")


main()
