# Data/visuals.json içindeki modelleri, klipleri ve ek parçaları AssetStore'dan Unreal'a alır. `ecisim.ps1 aktar` çalıştırır.
import json
import os

import unreal

project = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
store = os.path.normpath(os.path.join(project, "..", "AssetStore"))
with open(os.path.join(project, "Data", "visuals.json"), encoding="utf-8") as f:
    types = json.load(f)["types"]


def task_for(name, source, path, options=None):
    file = os.path.join(store, source)
    if not os.path.isfile(file):
        raise RuntimeError(f"{name}: {file} yok")
    folder, asset = path.rsplit("/", 1)
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.log(f"{asset}: zaten var, atlandı")
        return []
    task = unreal.AssetImportTask()
    task.filename = file
    task.destination_path = folder
    task.destination_name = asset
    task.automated = True
    task.save = True
    task.replace_existing = True
    task.options = options
    return [task]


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


def make_flame_material(path):
    """Blender'daki ışıyan alev malzemesi FBX'e geçmez; yerine toplamalı, ışıksız bir malzeme kurulur."""
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return
    folder, asset = path.rsplit("/", 1)
    edit = unreal.MaterialEditingLibrary
    material = tools.create_asset(asset, folder, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    color = edit.create_material_expression(material, unreal.MaterialExpressionCustom, -300, 0)
    color.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    color.set_editor_property("code", "float t = saturate(-P.x / 586); float facing = saturate(abs(dot(N, V)));\n"
                              "float3 tint = lerp(float3(1.0, 0.62, 0.30), float3(1.0, 0.22, 0.05), saturate(t * 1.6));\n"
                              "return tint * 5 * pow(1 - t, 1.6) * facing * (0.8 + 0.2 * cos(t * 38));")
    inputs = []
    for name, node in (("P", unreal.MaterialExpressionLocalPosition), ("N", unreal.MaterialExpressionPixelNormalWS), ("V", unreal.MaterialExpressionCameraVectorWS)):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append((name, pin, edit.create_material_expression(material, node, -600, 150 * len(inputs))))
    color.set_editor_property("inputs", [pin for _, pin, _ in inputs])
    for name, _, node in inputs:
        if not edit.connect_material_expressions(node, "", color, name):
            raise RuntimeError(f"alev malzemesi: {name} girişi bağlanamadı")
    edit.connect_material_property(color, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    edit.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
    unreal.log(f"AKTARILDI malzeme: {path}")


tools = unreal.AssetToolsHelpers.get_asset_tools()
meshes, others = [], []
for name, visual in types.items():
    meshes += task_for(name, visual["source"], visual["mesh"])
    for item in visual.get("attachments", []):
        meshes += task_for(name, item["source"], item["mesh"])
        make_flame_material(item["material"])
tools.import_asset_tasks(meshes)
for name, visual in types.items():
    for clip in visual.get("clips", {}).values():
        others += task_for(name, clip["source"], clip["anim"], animation_options(visual["mesh"]))
tools.import_asset_tasks(others)

for name, visual in types.items():
    mesh = unreal.load_asset(visual["mesh"])
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise RuntimeError(f"{name}: {visual['mesh']} iskeletli model olarak alınamadı ({mesh})")
    slots = [str(m.material_slot_name) for m in mesh.materials]
    unreal.log(f"AKTARILDI {name}: {len(slots)} malzeme: {', '.join(slots)}")
    for clip in visual.get("clips", {}).values():
        anim = unreal.load_asset(clip["anim"])
        if not isinstance(anim, unreal.AnimSequence):
            raise RuntimeError(f"{name}: {clip['anim']} klip olarak alınamadı ({anim})")
        unreal.log(f"AKTARILDI {name}: {clip['anim']} {anim.get_play_length():.2f} s")
    for item in visual.get("attachments", []):
        if not isinstance(unreal.load_asset(item["mesh"]), unreal.StaticMesh):
            raise RuntimeError(f"{name}: {item['mesh']} parça olarak alınamadı")
