# .blend dosyasındaki malzemeleri JSON'a yazar. FBX cilayı, cam geçirgenliğini, ışımayı ve yüzey dokusunu taşımaz;
# Unreal malzemeleri bu yüzden buradan kurulur. `modelleri_aktar.py` için `ecisim.ps1 aktar` çalıştırır:
#   blender -b --factory-startup --python malzeme_oku.py -- <cikti klasörü> <model.blend> ...
import json
import os
import sys

import bpy


AGED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Saved", "Uretilen", "Boya")


def socket(shader, name, default):
    item = shader.inputs.get(name)
    if item is None:
        return default
    value = item.default_value
    return [round(x, 5) for x in value][:3] if hasattr(value, "__len__") else round(value, 5)


def upstream(item, kinds):
    """Girişe bağlı ilk uygun düğüm; aradaki karıştırma ve renk düğümleri atlanır."""
    seen, queue = set(), [link.from_node for link in item.links]
    while queue:
        node = queue.pop(0)
        if node in seen:
            continue
        seen.add(node)
        if node.type in kinds:
            return node
        queue += [link.from_node for i in node.inputs for link in i.links]
    return None


def image_path(node):
    if not node or not node.image:
        return None
    path = os.path.normpath(bpy.path.abspath(node.image.filepath))
    model = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
    aged = os.path.join(AGED, model, os.path.splitext(os.path.basename(path))[0] + ".png")  # ucak_boya.py yaşlandırdıysa o doku
    return (aged if os.path.isfile(aged) else path).replace("\\", "/")


def duct(material):
    """Hava kanalının ağzı ve boyu (cm, model ekseni); Unreal içerisini derinliğe göre karartır."""
    x = [(o.matrix_world @ o.data.vertices[v].co).x for o in bpy.data.objects if o.type == "MESH" and o.visible_get() for i, s in enumerate(o.material_slots) if s.material == material
         for p in o.data.polygons if p.material_index == i for v in p.vertices]
    return [round(100 * max(x), 1), round(100 * (max(x) - min(x)), 1)] if x else None


def texture(shader, name):
    item = shader.inputs.get(name)
    return image_path(upstream(item, ("TEX_IMAGE",))) if item and item.is_linked else None


def read(material):
    shader = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if material.node_tree else None
    if shader is None:
        return None
    out = {
        "color": socket(shader, "Base Color", [0.5, 0.5, 0.5]), "color_texture": texture(shader, "Base Color"),
        "metallic": socket(shader, "Metallic", 0), "roughness": socket(shader, "Roughness", 0.5),
        "roughness_texture": texture(shader, "Roughness"), "specular": socket(shader, "Specular IOR Level", 0.5),
        "coat": socket(shader, "Coat Weight", 0), "coat_roughness": socket(shader, "Coat Roughness", 0.03),
        "alpha": socket(shader, "Alpha", 1), "alpha_texture": texture(shader, "Alpha"),
        "sheen": socket(shader, "Sheen Weight", 0),
        "emission": socket(shader, "Emission Color", [0, 0, 0]), "emission_strength": socket(shader, "Emission Strength", 0),
        "emission_texture": texture(shader, "Emission Color"),
        "skin": bool(shader.inputs["Subsurface Weight"].is_linked or socket(shader, "Subsurface Weight", 0) > 0),
    }
    normal = shader.inputs["Normal"]
    bump, mapped = upstream(normal, ("BUMP",)), upstream(normal, ("NORMAL_MAP",))
    if mapped:
        out["normal_texture"] = image_path(upstream(mapped.inputs["Color"], ("TEX_IMAGE",)))
        out["normal_strength"] = round(mapped.inputs["Strength"].default_value, 4)
    if bump:
        noise = upstream(bump.inputs["Height"], ("TEX_NOISE",))
        if noise:  # doku sıklığı: metre başına nokta
            out["grain_per_m"] = round(noise.inputs["Scale"].default_value, 3)
            out["grain_strength"] = round(bump.inputs["Strength"].default_value * bump.inputs["Distance"].default_value / 0.001, 4)
    if material.name == "M_HavaKanali":
        out["duct"] = duct(material)
    out["flakes"] = bool(normal.is_linked and not bump and not mapped)  # metalik boya pulları
    return out


args = sys.argv[sys.argv.index("--") + 1:]
folder = args[0]
os.makedirs(folder, exist_ok=True)
for path in args[1:]:
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    table = {m.name: data for m in bpy.data.materials if (data := read(m))}
    name = os.path.splitext(os.path.basename(path))[0]
    with open(os.path.join(folder, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(table, f, ensure_ascii=False, indent=1)
    print(f"MALZEME {name}: {len(table)}")
