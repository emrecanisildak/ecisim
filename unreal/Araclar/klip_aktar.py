# Çizilen uçakların kliplerini Unreal'da yeniler; modele ve malzemeye dokunmaz. ucak_uret.py --klip sonrası `ecisim.ps1 klip` çalıştırır (ECISIM_TUR: yalnız bu türler).
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from malzemeler import library, project, tools

types = {}
for name in ("visuals.json", "visuals_kutuphane.json"):
    with open(os.path.join(project, "Data", name), encoding="utf-8") as f:
        types.update(json.load(f)["types"])
only = os.environ.get("ECISIM_TUR", "").split()
tasks, stamps = {}, {}
for name, visual in types.items():
    if (only and name not in only) or not visual.get("source", "").startswith("Uretilen/Govde/") or not library.does_asset_exist(visual["mesh"]):
        continue
    for clip in visual.get("clips", {}).values():
        file = os.path.join(project, "Saved", clip["source"]).replace("\\", "/")
        mark = f"{os.path.getsize(file)}:{int(os.path.getmtime(file))}"
        if malzemeler.unchanged(clip["anim"], mark):
            continue
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_animations, o.import_materials, o.import_textures = False, True, False, False
        o.automated_import_should_detect_type, o.mesh_type_to_import = False, unreal.FBXImportType.FBXIT_ANIMATION
        o.skeleton = unreal.load_asset(visual["mesh"]).skeleton
        t = unreal.AssetImportTask()
        t.filename, t.options = file, o
        t.destination_path, t.destination_name = clip["anim"].rsplit("/", 1)
        t.automated, t.save, t.replace_existing = True, True, True
        tasks[clip["anim"]], stamps[clip["anim"]] = t, mark
    if "trimmed" not in visual:  # modelin damgası çizim betiğinin yeni özetine çekilir: gövde aynıdır, yeniden aktarılmasın
        with open(os.path.join(project, "Saved", os.path.dirname(visual["source"]), "..", "ozet.txt"), encoding="ascii") as f:
            malzemeler.stamp(unreal.load_asset(visual["mesh"]), f.read() + " yon")
tools.import_asset_tasks(list(tasks.values()))
for path, mark in stamps.items():
    anim = unreal.load_asset(path)
    if not isinstance(anim, unreal.AnimSequence):
        raise RuntimeError(f"{path} klip olarak alınamadı")
    malzemeler.stamp(anim, mark)
unreal.log(f"AKTARILDI {len(tasks)} klip")
