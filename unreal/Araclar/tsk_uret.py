# AssetStore'daki TSK kara araçlarını oyunun kemik, palet ve lamba düzenine çevirir; modelin kendisine dokunmaz.
# Çıktısı zirhli_uret.py ile aynıdır (<ad>.blend, FBX/SK_<ad>.fbx, palet.txt, ozet.txt), sonraki adımlar ikisini ayırt etmez.
#   - Ön dingil x = 0'a taşınır. Teker_Sol_1 -> Arm1_L + Wheel1_L, Cer -> Sprocket, Avara -> Idler, Makara -> Roller, Kule -> Turret, Namlu -> Gun.
#   - Paletin her baklası ayrı kemikti: bir bakla sadeleştirilip bütün baklalara dizilir, dönüşü biçim hedefi çizer (bicim.track gibi).
# `ecisim.ps1 aktar` çalıştırır:
#   blender -b --factory-startup --python tsk_uret.py -- <Saved/Uretilen> <AssetStore> <tür> ...
import hashlib
import json
import math
import os
import re
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

NAMES = {"altay": "TSK_Altay", "leopard2a4": "TSK_Leopard2A4", "m60a3": "TSK_M60A3", "t155": "TSK_Firtina", "zma15": "TSK_ZMA15", "hisar_a": "TSK_HisarA", "kaplan_sta": "TSK_KaplanSTA",
         "kirpi2": "TSK_Kirpi2", "vuran": "TSK_Vuran", "cobra2": "TSK_Cobra2", "pars_alpha": "TSK_ParsAlpha", "t122": "TSK_T122"}
PLACE = "01_Kara_Araclari/Askeri"
SIDES = {"Sol": "L", "Sag": "R"}
PARTS = {"Teker": "Wheel", "Yon": "Arm", "Cer": "Sprocket", "Avara": "Idler", "Makara": "Roller", "Kule": "Turret", "Namlu": "Gun", "Namlu_Geri": "Recoil"}
LOOKS = {"M_FarCam": "M_FarCami", "M_Ampul": "M_Mercek", "M_Stop": "M_StopIsik", "M_LedFar": "M_GunduzFari", "M_mirror_": "M_AynaKapak"}
LINK, WHEEL = 0.36, 0.5  # sadeleştirme payları: bakla ve tekerlek


def bone_name(old):
    m = re.fullmatch(r"(\w+?)_(Sol|Sag)(?:_(\d+))?", old)
    if m and m[1] in PARTS:
        return f"{PARTS[m[1]]}{m[3] or ''}_{SIDES[m[2]]}"
    return PARTS.get(old, old)


def reduce(o, ratio):
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("azalt", "DECIMATE")
    m.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=m.name)
    if o.data.has_custom_normals:
        o.data.normals_split_custom_set([(0, 0, 0)] * len(o.data.loops))  # azaltılan parçada eski yönler geçersiz
    o.data.set_sharp_from_angle(angle=math.radians(35))


def loose(source, world, name):
    """Nesnenin dünya konumunda, iskeletsiz bir kopyası."""
    mesh = source.data.copy()
    mesh.transform(world)
    if world.determinant() < 0:
        mesh.flip_normals()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def track(source, world, rig, move, side, arms):
    """Bir baklayı sadeleştirip bütün baklalara dizer; adım, noktanın bir sonraki baklaya yoludur. Baklanın boyunu döndürür."""
    names = sorted(g.name for g in source.vertex_groups if g.name.startswith("Palet_"))
    frames = [move @ rig.matrix_world @ rig.data.bones[n].matrix_local for n in names]
    group = source.vertex_groups[names[0]].index
    o = loose(source, frames[0].inverted() @ world, "palet_" + side)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    layer = bm.verts.layers.deform.verify()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v[layer].get(group, 0) < 0.5], context="VERTS")
    bm.to_mesh(o.data)
    bm.free()
    o.vertex_groups.clear()
    reduce(o, LINK)
    count = len(frames)
    low = min(range(count), key=lambda i: frames[i].translation.z + abs(frames[i].translation.x + 2))
    ahead = 1 if frames[(low + 1) % count].translation.x < frames[low].translation.x else -1  # altta geriye
    order, first, last = sorted(arms, key=lambda a: a[1]), max(x for _, x in arms), min(x for _, x in arms)
    link, whole = bmesh.new(), bmesh.new()
    link.from_mesh(o.data)
    step = whole.verts.layers.float_vector.new("adim_" + side)
    deform = whole.verts.layers.deform.verify()
    uv_from, uv_to = link.loops.layers.uv.active, whole.loops.layers.uv.new(o.data.uv_layers.active.name)
    link.verts.index_update()
    groups = {n: o.vertex_groups.new(name=n).index for n in ["Root"] + [a for a, _ in arms]}
    for i, frame in enumerate(frames):
        later, x, z = frames[(i + ahead) % count], frame.translation.x, frame.translation.z
        share = {}
        if z < 0.12 and last - 0.5 < x < first + 0.5:
            if x >= first or x <= last:
                name, at = order[-1] if x >= first else order[0]
                share = {name: 1 - abs(x - at) / 0.5}
            else:
                k = next(k for k in range(len(order) - 1) if order[k + 1][1] >= x)
                u = (x - order[k][1]) / (order[k + 1][1] - order[k][1])
                share = {order[k][0]: 1 - u, order[k + 1][0]: u}
        share["Root"] = max(0.0, 1 - sum(share.values()))
        made = []
        for v in link.verts:
            n = whole.verts.new(frame @ v.co)
            n[step] = later @ v.co - frame @ v.co
            for name, w in share.items():
                if w > 0.001:
                    n[deform][groups[name]] = w
            made.append(n)
        for f in link.faces:
            new = whole.faces.new([made[v.index] for v in f.verts])
            new.material_index, new.smooth = f.material_index, True
            for a, b in zip(new.loops, f.loops):
                a[uv_to].uv = b[uv_from].uv
    whole.to_mesh(o.data)
    link.free(), whole.free()
    o.data.set_sharp_from_angle(angle=math.radians(35))
    return o, sum((frames[(i + 1) % count].translation - frames[i].translation).length for i in range(count)) / count


def build(kind, store, out):
    name = NAMES[kind]
    bpy.ops.wm.open_mainfile(filepath=os.path.join(store, PLACE, name, name + ".blend"), load_ui=False)
    bpy.ops.file.make_paths_absolute()
    old = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    old.data.pose_position = "REST"
    bpy.context.view_layer.update()
    heads = {b.name: (old.matrix_world @ b.head_local, b.parent.name if b.parent else None) for b in old.data.bones}
    move = Matrix.Translation((-max(p.x for n, (p, _) in heads.items() if n.startswith("Teker_")), 0, 0))
    bones = {}
    for n, (at, parent) in heads.items():
        if n == "Root" or n.startswith(("Palet_Sol", "Palet_Sag")):
            continue
        new, up = bone_name(n), bone_name(parent or "Root")
        if new.startswith("Wheel") and not up.startswith("Arm"):
            up = new.replace("Wheel", "Arm")
            bones[up] = ("Root", move @ at)
        bones[new] = (up, move @ at)
    for m in bpy.data.materials:
        m.name = LOOKS.get(m.name, m.name)
    if not bpy.data.materials.get("M_Mercek"):
        bpy.data.materials["M_GunduzFari"].name = "M_Mercek"  # yalnız LED farı olan araç

    sources = [o for o in bpy.data.objects if o.type == "MESH" and o.visible_get() and o.data.vertices]
    parts, pitch, sizes = [], 0, {}
    for o in sources:
        side = next((s for k, s in SIDES.items() if o.name == "Palet_" + k), None)
        if side:
            arms = [(n, at.x) for n, (_, at) in bones.items() if n.startswith("Arm") and n.endswith(side)]
            part, pitch = track(o, move @ o.matrix_world, old, move, side, arms)
        else:
            used = {g.name for g in o.vertex_groups if g.name in heads}
            bone = o.parent_bone or (next(iter(used)) if len(used) == 1 else "Root" if not used else None)
            part = loose(o, move @ o.matrix_world, o.name + "_")
            if bone is None:  # birden çok kemikli parça: ağırlıklar aynen kalır
                for g in o.vertex_groups:
                    part.vertex_groups.new(name=bone_name(g.name))
            else:
                bone = bone_name(bone)
                part.vertex_groups.clear()
                if bone.startswith(("Wheel", "Idler", "Sprocket")):
                    reduce(part, WHEEL)
                part.vertex_groups.new(name=bone).add(range(len(part.data.vertices)), 1.0, "REPLACE")
        parts.append(part)
        part.data.calc_loop_triangles()
        sizes[o.name] = len(part.data.loop_triangles)
    for o in list(bpy.data.objects):
        if o not in parts:
            bpy.data.objects.remove(o)

    scene = bpy.context.scene
    rig = bpy.data.objects.new("Armature", bpy.data.armatures.new(name + "_Rig"))  # Unreal bu adı kök kemik saymaz
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    root = rig.data.edit_bones.new("Root")
    root.head, root.tail = (0, 0, 0), (0, 0.4, 0)
    for n, (_, at) in bones.items():
        bone = rig.data.edit_bones.new(n)
        bone.head, bone.tail = at, at + Vector((0, 0.15, 0))
    for n, (parent, _) in bones.items():
        rig.data.edit_bones[n].parent = rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    body = next(p for p in parts if p.name.startswith("Govde"))
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = body.data.name = name
    bpy.ops.object.material_slot_remove_unused()
    body.parent = rig
    body.modifiers.new("Armature", "ARMATURE").object = rig
    folder = os.path.join(out, name)
    os.makedirs(os.path.join(folder, "FBX"), exist_ok=True)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, name + ".blend"), copy=True, relative_remap=False, compress=True)

    scene.unit_settings.scale_length = 0.01  # FBX santimetredir (bicim.save ile aynı)
    for data in (rig.data, body.data):
        data.transform(Matrix.Scale(100, 4))
    for side in ("L", "R"):
        steps = body.data.attributes.get("adim_" + side)
        if steps:
            if not body.data.shape_keys:
                body.shape_key_add(name="Basis", from_mix=False)
            key = body.shape_key_add(name="Palet_" + side, from_mix=False)
            for v, item in zip(key.data, steps.data):
                v.co = v.co + Vector(item.vector) * 100
    rig.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(folder, "FBX", f"SK_{name}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE", use_mesh_modifiers=False)
    if pitch:
        with open(os.path.join(folder, "palet.txt"), "w") as f:
            f.write(f"{pitch:.6f}")
    body.data.calc_loop_triangles()
    print(f"URETILDI {name}: {len(body.data.loop_triangles)} üçgen, {len(body.data.materials)} malzeme, {len(bones) + 1} kemik" + (f", bakla {pitch * 1000:.1f} mm" if pitch else "") + f", {sorted(sizes.items(), key=lambda s: -s[1])[:4]}")


if __name__ == "__main__":
    out, store, *chosen = sys.argv[sys.argv.index("--") + 1:]
    for kind in [k for k in chosen if k in NAMES] or ([] if chosen else NAMES):
        blend = os.stat(os.path.join(store, PLACE, NAMES[kind], NAMES[kind] + ".blend"))
        digest = hashlib.md5(open(os.path.abspath(__file__), "rb").read() + json.dumps([blend.st_size, int(blend.st_mtime)]).encode()).hexdigest()
        stamp = os.path.join(out, NAMES[kind], "ozet.txt")
        if os.path.isfile(stamp) and open(stamp).read() == digest:
            print(f"URETILDI {NAMES[kind]}: değişmedi")
            continue
        build(kind, store, out)
        with open(stamp, "w") as f:
            f.write(digest)
