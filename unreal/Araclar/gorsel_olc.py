# Kütüphane türlerinin AssetStore modellerini ölçer: kemik, parça, lamba ve koltuk yerleri, kliplerdeki menteşe eksenleri.
# gorsel_uret.py bu ölçülerden visuals_kutuphane.json yazar. Yalnızca model değişirse yeniden çalıştırılır:
#   blender -b --factory-startup --python gorsel_olc.py -- <AssetStore> <çıktı.json> <model> ...
# Eksen Blender'ındır: x ileri, y sol, z yukarı; metre, derece.
import bpy, glob, json, math, os, re, sys
import numpy as np

store, out, *models = sys.argv[sys.argv.index("--") + 1:]
WORDS = ("Isik", "InisFari", "KoltukKumas", "KoltukGri", "EkranCerceve", "Gosterge", "HUD", "EgzozMetal", "Egzoz", "Ayna", "Ekran", "Mercek", "Sinyal", "GunduzFari", "StopIsik", "Pervane", "RotorPali", "KanopiCam")


def r3(v):
    return [round(float(x), 3) for x in v]


def clusters(p, gap):
    """Birbirinden en az gap kadar uzak nokta öbekleri: [merkez, boyut]."""
    cells = {}
    for i, c in enumerate(map(tuple, np.floor(p / gap).astype(int))):
        cells.setdefault(c, []).append(i)
    seen, found = set(), []
    for start in cells:
        if start in seen:
            continue
        stack, idx = [start], []
        seen.add(start)
        while stack:
            a = stack.pop()
            idx += cells[a]
            for d in np.ndindex(3, 3, 3):
                b = tuple(a[k] + d[k] - 1 for k in range(3))
                if b in cells and b not in seen:
                    seen.add(b)
                    stack.append(b)
        low, high = p[idx].min(0), p[idx].max(0)
        found.append((len(idx), [r3((low + high) / 2), r3(high - low)]))
    return [f for _, f in sorted(found, key=lambda f: -f[0])[:12]]


def blade(co, name):
    """Dönen parçanın pal sayısı, yarıçapı ve veteri; göbek bütün parçanın ortasıdır."""
    if name == "TailRotor":  # yana değil eğik bakan diski doğrult
        off = co - co.mean(0)
        normal = np.linalg.svd(off[::7], full_matrices=False)[2][2]
        if abs(normal[1]) < 0.995:
            a = math.atan2(normal[2], normal[1])
            c, s = math.cos(a), math.sin(a)
            co = np.c_[off[:, 0], off[:, 1] * c + off[:, 2] * s, off[:, 2] * c - off[:, 1] * s] + co.mean(0)
    tall = np.ptp(co[:, 1:], axis=0).max() if name == "Prop" else np.ptp(co[:, 2])  # iki palli burun pervanesi yatay da durabilir
    spin = 1 if name == "TailRotor" else 0 if np.ptp(co[:, 0]) < 0.45 * tall else 2
    flat = np.delete(co, spin, 1)
    c = flat.mean(0)
    for _ in range(20):  # pal uçlarından geçen çemberin ortası
        d = flat - c
        r = np.hypot(*d.T)
        tip = flat[r > 0.93 * r.max()]
        a = np.c_[2 * tip, np.ones(len(tip))]
        c = np.linalg.lstsq(a, (tip ** 2).sum(1), rcond=None)[0][:2]
    d = flat - c
    r, angle = np.hypot(*d.T), np.arctan2(d[:, 1], d[:, 0])
    at = np.sort(angle[r > 0.9 * r.max()])
    jumps = np.diff(np.r_[at, at[0] + 2 * math.pi]) > 0.35
    middle = (r > 0.6 * r.max()) & (r < 0.8 * r.max())
    turn = np.angle(np.exp(1j * (angle[middle] - at[np.argmax(jumps)])))  # bir pal: uca en yakın olan
    near = np.abs(turn) < 0.5
    width = np.ptp(r[middle][near] * np.sin(turn[near])) if near.any() else 0
    return {"count": int(jumps.sum()), "radius": round(float(r.max()), 3), "chord": round(float(width), 3), "axis": spin, "centre": r3(np.insert(c, spin, (co[:, spin].min() + co[:, spin].max()) / 2))}


def pages(meshes):
    """M_Gosterge camlarının yeri, eni, boyu ve dokudan gösterdiği pay (u0, u1)."""
    found = []
    for me, co, slot, index in meshes:
        uv = me.uv_layers.active.data
        for p in np.flatnonzero(slot == index):
            face = me.polygons[int(p)]
            at = co[list(face.vertices)]
            u = [uv[i].uv[0] for i in face.loop_indices]
            found.append([r3(at.mean(0)), r3(np.ptp(at, 0)), round(min(u), 3), round(max(u), 3)])
    return found


def rotor_of(bone):
    """Menteşeli palın kemiği (Pal_1, PalRotorF_1) yerine bağlı olduğu rotorun adı."""
    m = re.match(r"Pal(\w*)_\d+$", bone)
    return (m[1] or "Rotor") if m else bone


def measure(path):
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    bones = {b.name: r3(arm.matrix_world @ b.head_local) for b in arm.data.bones}
    parts, looks, whole, worn, screens = {}, {}, [], {}, []
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.data.vertices or not o.visible_get():
            continue
        rigged = any(m.type == "ARMATURE" for m in o.modifiers) or o.parent == arm
        if not rigged and o.parent_type != "BONE":
            continue
        me, n = o.data, len(o.data.vertices)
        co = np.empty(n * 3)
        me.vertices.foreach_get("co", co)
        m = np.array(o.matrix_world)
        co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        whole.append(co)
        if o.parent_type == "BONE":
            parts.setdefault(o.parent_bone, []).append(co)
            own, names = np.zeros(n, int), {0: o.parent_bone}
        else:
            names = {g.index: g.name for g in o.vertex_groups}
            own = np.array([max(v.groups, key=lambda g: g.weight).group if v.groups else -1 for v in me.vertices])
            for g in np.unique(own):
                parts.setdefault(names.get(int(g), "-"), []).append(co[own == g])
        loops, first, slot = np.empty(len(me.loops), int), np.empty(len(me.polygons), int), np.empty(len(me.polygons), int)
        me.loops.foreach_get("vertex_index", loops)
        me.polygons.foreach_get("loop_start", first)
        me.polygons.foreach_get("material_index", slot)
        for bone in [b for b in parts if b.startswith("Pal")]:  # menteşeli pal rotorun parçasıdır
            parts.setdefault(rotor_of(bone), []).extend(parts.pop(bone))
        for i, s in enumerate(o.material_slots):
            if s.material and (slot == i).any():
                used = np.unique(loops[first[slot == i]])
                looks.setdefault(s.material.name, []).append(co[used])
                if s.material.name == "M_Gosterge":
                    screens.append((me, co, slot, i))
                for g in np.unique(own[used]):
                    if (bone := rotor_of(names.get(int(g), "-"))).startswith(("Prop", "Rotor", "TailRotor")):
                        worn.setdefault(bone, set()).add(s.material.name)
    box = np.concatenate(whole)
    ground = next((b for b in bones if b.startswith(("Arm1", "Steer_FL"))), None)
    top = {}
    if ground:  # kara aracının üst yüzü: yarım metrelik karelerde en yüksek nokta
        body = np.concatenate(parts.get("Root", whole))
        for x, y, z in np.c_[np.round(body[:, :2] * 2) / 2, body[:, 2]]:
            key = f"{x + 0:g},{y + 0:g}"
            top[key] = max(top.get(key, 0), round(float(z), 2))
    return {
        "box": [r3(box.min(0)), r3(box.max(0))], "bones": bones,
        "parts": {k: [r3(np.concatenate(v).min(0)), r3(np.concatenate(v).max(0))] for k, v in parts.items() if k in bones and k != "Root"},
        "materials": sorted(looks), "blades": {k: {"materials": sorted(v), **blade(np.concatenate(parts[k]), k)} for k, v in worn.items()},
        "screens": pages(screens), **({"top": top} if top else {}),
        "look": {k: clusters(np.concatenate(v), 0.25 if "Koltuk" in k or "Pal" in k or "Egzoz" in k or "Cam" in k else 0.12) for k, v in sorted(looks.items()) if any(w in k for w in WORDS)},
    }


def moves(path, loop=False):
    """Klibin ilk karesinden sonuncusuna (dönen parçada ikincisine) her kemiğin üst kemiğe göre hareketi, model ekseninde: [eksen, derece, kayma]."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    turn, size = arm.matrix_world.to_quaternion(), arm.matrix_world.to_scale()[0]
    first, last = (int(round(v)) for v in arm.animation_data.action.frame_range)
    pose = []
    for frame in (first, first + 1) if loop else (first, last):
        bpy.context.scene.frame_set(frame)
        pose.append({b.name: ((b.parent.matrix.inverted() @ b.matrix) if b.parent else b.matrix.copy(), b.parent.matrix.to_quaternion() if b.parent else None) for b in arm.pose.bones})
    found = {}
    for name, (start, up) in pose[0].items():
        end = pose[1][name][0]
        q = end.to_quaternion() @ start.to_quaternion().inverted()
        angle = q.angle if q.angle <= math.pi else q.angle - 2 * math.pi
        slide = end.to_translation() - start.to_translation()
        if abs(angle) < 0.004 and slide.length * size < 0.002:
            continue
        axis = turn @ (up @ q.axis if up else q.axis)
        found[name] = [r3(axis), round(math.degrees(angle), 1), r3((turn @ (up @ slide if up else slide)) * size)]
    return found


result = {}
if os.path.isfile(out):
    with open(out, encoding="utf-8") as f:
        result = json.load(f)
for name in models:
    path = glob.glob(os.path.join(store, "**", name + ".blend"), recursive=True)[0]
    if not os.path.isdir(os.path.join(store, "02_Hava_Araclari")):  # kendi ürettiğimiz model
        result[name] = measure(path)
        if os.path.basename(os.path.dirname(os.path.dirname(path))) == "Govde":  # helikopter_uret.py
            result[name]["fbx"] = f"Uretilen/Govde/{name}/FBX/SK_{name}.fbx"
            table = os.path.join(os.path.dirname(path), "hareket.json")  # ucak_genel.write_moves: kumanda yüzeyleri ve klipler
            if os.path.isfile(table):
                with open(table, encoding="utf-8") as f:
                    result[name]["clips"] = json.load(f)
        print("OLCULDU", name, flush=True)
        continue
    entry = {"folder": os.path.relpath(os.path.dirname(path), store).replace("\\", "/"), **measure(path)}
    entry["fbx"] = os.path.relpath(glob.glob(os.path.join(os.path.dirname(path), "**", f"SK_{name}.fbx"), recursive=True)[0], store).replace("\\", "/")
    entry["clips"] = {os.path.basename(f)[len(name) + 3:-4]: moves(f, f.endswith("_Dongu.fbx")) for f in sorted(glob.glob(os.path.join(os.path.dirname(path), "**", f"A_{name}_*.fbx"), recursive=True)) if not f.endswith(("Teker_Dongu.fbx", "InisTakimi_Ac.fbx"))}
    result[name] = entry
    print("OLCULDU", name, len(entry["bones"]), "kemik", len(entry["clips"]), "klip", flush=True)
with open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write("{\n" + ",\n".join(json.dumps(k) + ": " + json.dumps(v, separators=(",", ":")) for k, v in sorted(result.items())) + "\n}\n")
