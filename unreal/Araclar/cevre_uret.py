# AssetStore'un çevre parçalarını (09_Cevre) oyuna hazırlar: parçalar tek modelde birleşir, ön yüz +X'e (ya da yon ile verilen yöne) çevrilir. `ecisim.ps1 cevre` çalıştırır:
#   blender -b --factory-startup --python cevre_uret.py -- <Data/cevre.json> <AssetStore> <çıktı> [ad ...]
# Çıktı: <ad>.fbx ve <ad>.json (malzeme yuvaları: doku dosyaları ya da düz renk). Eksen: x ileri, y sol, z yukarı; başlangıç noktası yerde.
import glob
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

liste, depo, cikti = sys.argv[sys.argv.index("--") + 1:][:3]
secilen = sys.argv[sys.argv.index("--") + 4:]


def dugum(soket, tur):
    """Sokete bağlanan zincirde bu türden ilk düğüm."""
    sira = [l.from_node for l in soket.links]
    while sira:
        n = sira.pop(0)
        if n.type == tur: return n
        sira += [l.from_node for s in n.inputs for l in s.links]


def yuva(m):
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    dosya = lambda k: next((os.path.normpath(bpy.path.abspath(n.image.filepath)) for n in [dugum(b.inputs[k], "TEX_IMAGE")] if n and n.image), None)
    sayi = lambda k: None if b.inputs[k].is_linked else round(float(b.inputs[k].default_value), 3)
    isima = b.inputs["Emission Strength"].default_value if not b.inputs["Emission Strength"].is_linked else 0
    return {"ad": m.name, "renk": dosya("Base Color"), "normal": dosya("Normal"), "orm": dosya("Roughness"), "duz": [round(v, 4) for v in b.inputs["Base Color"].default_value[:3]],
            "puruz": sayi("Roughness"), "metal": sayi("Metallic"), "ortme": sayi("Alpha"), "isima": round(float(isima), 2)}


def ayikla(d, kutu):
    """Takımdan parça: bağlı köşe kümelerinden ortası kutuya düşenler kalır, kalanların ortası başlangıç noktasına gelir."""
    b = bmesh.new()
    b.from_mesh(d)
    bakilan, atilan = set(), []
    for ilk in b.verts:
        if ilk in bakilan: continue
        kume, sira = [], [ilk]
        bakilan.add(ilk)
        while sira:
            v = sira.pop()
            kume.append(v)
            for e in v.link_edges:
                u = e.other_vert(v)
                if u not in bakilan: bakilan.add(u), sira.append(u)
        x, y = ((min(v.co[i] for v in kume) + max(v.co[i] for v in kume)) / 2 for i in (0, 1))
        if not (kutu[0] < x < kutu[1] and kutu[2] < y < kutu[3]): atilan += kume
    bmesh.ops.delete(b, geom=atilan, context="VERTS")
    b.to_mesh(d)
    b.free()
    v = np.array([v.co[:] for v in d.vertices])
    d.transform(Matrix.Translation((-(v[:, 0].min() + v[:, 0].max()) / 2, -(v[:, 1].min() + v[:, 1].max()) / 2, 0)))


def camsiz(o):
    """Afişin önündeki koruma camı uzaktan görünmez, saydam yüz pahalıdır: atılır."""
    at = {i for i, m in enumerate(o.data.materials) for b in [next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")]
          if m.name.startswith("grass") or (not b.inputs["Alpha"].is_linked and b.inputs["Alpha"].default_value < 0.3)}
    if not at: return
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index in at], context="FACES")
    b.to_mesh(o.data)
    b.free()


def cevir(a):
    bpy.ops.wm.open_mainfile(filepath=glob.glob(os.path.join(depo, "09_Cevre", a["model"] + ".blend"))[0])
    bpy.context.view_layer.update()
    parca = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.polygons)]
    govde = bpy.context.evaluated_depsgraph_get()
    yeni = []
    for o in parca:
        d = bpy.data.meshes.new_from_object(o.evaluated_get(govde), preserve_all_data_layers=True, depsgraph=govde)
        d.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0: d.flip_normals()
        n = bpy.data.objects.new("parca", d)
        bpy.context.scene.collection.objects.link(n)
        ilk = d.uv_layers.active or d.uv_layers[0]
        for k in [k.name for k in d.uv_layers if k.name != ilk.name]: d.uv_layers.remove(d.uv_layers[k])
        d.uv_layers[0].name = "UV"
        yeni.append(n)
    bpy.ops.object.select_all(action="DESELECT")
    for n in yeni: n.select_set(True)
    bpy.context.view_layer.objects.active = o = yeni[0]
    if len(yeni) > 1: bpy.ops.object.join()
    camsiz(o)
    if "kutu" in a: ayikla(o.data, a["kutu"])
    on = a["on"]
    o.data.transform(Matrix.Rotation(math.radians(a.get("yon", 0) - on), 4, "Z") @ Matrix.Scale(a.get("olcek", 1), 4))
    bpy.ops.object.material_slot_remove_unused()
    o.name = o.data.name = "SM_" + a["ad"]
    v = np.array([v.co[:] for v in o.data.vertices])
    yol = os.path.join(cikti, a["ad"])
    bpy.ops.export_scene.fbx(filepath=yol + ".fbx", use_selection=True, object_types={"MESH"}, mesh_smooth_type="OFF", axis_forward="-Y", axis_up="Z", apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_UNITS", bake_anim=False)
    o.data.calc_loop_triangles()
    bilgi = {"yuvalar": [yuva(m) for m in o.data.materials], "ucgen": len(o.data.loop_triangles), "enaz": [round(float(x), 3) for x in v.min(0)], "encok": [round(float(x), 3) for x in v.max(0)], "on": on}
    with open(yol + ".json", "w", encoding="utf-8") as f: json.dump(bilgi, f, ensure_ascii=False)
    print("URETILDI", a["ad"], bilgi["ucgen"], "üçgen", bilgi["enaz"], bilgi["encok"], "ön", on, "yuva", [(y["ad"], "doku" if y["renk"] else y["duz"], y["ortme"], y["isima"]) for y in bilgi["yuvalar"]], flush=True)


with open(liste, encoding="utf-8") as f: hepsi = json.load(f)["modeller"]
os.makedirs(cikti, exist_ok=True)
for a in hepsi:
    if not secilen or a["ad"] in secilen: cevir(a)
