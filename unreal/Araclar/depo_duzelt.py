"""AssetStore modellerindeki kusurları kaynağında düzeltir. AssetStore git'te olmadığı için düzeltme burada durur.

blender -b --factory-startup --python Araclar/depo_duzelt.py -- <AssetStore>

Düzeltilen dosyanın aslı AssetStore/_Yedek altında, aynı yolda saklanır. Yeniden çalıştırmak bir şey değiştirmez.
FBX yeniden dışa aktarılmaz: yalnızca köşe listesi değişir, iskelet ve klipler aynı kalır.
"""
import array
import os
import shutil
import sys

import bpy

sys.path.insert(0, os.path.join(bpy.utils.system_resource("SCRIPTS"), "addons_core"))
from io_scene_fbx import encode_bin, parse_fbx  # noqa: E402

# Kokpitin ön bölmesi: x'te düz, 64 yüzlü tek parça. Üst kenarı gözün üstüne çıkıp ön camı kapatıyordu; panelin arkasına indirilir.
FIXES = {"02_Hava_Araclari/Yolcu_Ucaklari/Yolcu_08": {"object": "Govde", "x": 30.19, "faces": 64, "top": 7.9}}


def plates(points, faces, fix, scale):
    """Verilen x'te düz duran, istenen sayıda yüzü olan bağlantılı parçaların köşeleri."""
    parent = list(range(len(points)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    flat = [abs(p[0] - fix["x"] * scale) < 0.02 * scale for p in points]
    chosen = [f for f in faces if all(flat[i] for i in f)]
    for f in chosen:
        for i in f[1:]:
            parent[find(f[0])] = find(i)
    groups = {}
    for f in chosen:
        groups.setdefault(find(f[0]), []).append(f)
    return [{i for f in g for i in f} for g in groups.values() if len(g) == fix["faces"]]


def fix_fbx(path, fix):
    root, version = parse_fbx.parse(path)
    moved = 0
    for objects in (e for e in root.elems if e.id == b"Objects"):
        for geometry in (e for e in objects.elems if e.id == b"Geometry"):
            data = {e.id: e for e in geometry.elems}
            if b"Vertices" not in data or b"PolygonVertexIndex" not in data:
                continue
            flat = data[b"Vertices"].props[0]
            points = [flat[i:i + 3] for i in range(0, len(flat), 3)]
            faces, face = [], []
            for i in data[b"PolygonVertexIndex"].props[0]:
                face.append(i if i >= 0 else ~i)
                if i < 0:
                    faces.append(face)
                    face = []
            for scale in (100, 1):  # cm veya m
                for group in plates(points, faces, fix, scale):
                    for i in group:
                        if flat[3 * i + 2] > (fix["top"] + 1e-4) * scale:
                            flat[3 * i + 2] = fix["top"] * scale
                            moved += 1
    if moved:
        encode_bin.write(path, copy_element(root), version)
    return moved


ADD = {"Y": "add_int16", "C": "add_char", "B": "add_bool", "Z": "add_int8", "I": "add_int32", "F": "add_float32", "D": "add_float64", "L": "add_int64", "R": "add_bytes", "S": "add_string",
       "i": "add_int32_array", "l": "add_int64_array", "f": "add_float32_array", "d": "add_float64_array", "b": "add_bool_array", "c": "add_byte_array"}


def copy_element(source):
    out = encode_bin.FBXElem(source.id)
    for value, kind in zip(source.props, source.props_type):
        getattr(out, ADD[chr(kind)])(value)
    out.elems = [copy_element(e) for e in source.elems]
    return out


def fix_blend(path, fix):
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    thing = bpy.data.objects[fix["object"]]
    mesh, moved = thing.data, 0
    for group in plates([thing.matrix_world @ v.co for v in mesh.vertices], [list(p.vertices) for p in mesh.polygons], fix, 1):
        for i in group:
            at = thing.matrix_world @ mesh.vertices[i].co
            if at.z > fix["top"] + 1e-4:
                at.z = fix["top"]
                mesh.vertices[i].co = thing.matrix_world.inverted() @ at
                moved += 1
    if moved:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_mainfile(filepath=path, compress=True)
    return moved


def main():
    store = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
    for folder, fix in FIXES.items():
        name = folder.rsplit("/", 1)[1]
        for file, work in ((f"SK_{name}.fbx", fix_fbx), (f"{name}.blend", fix_blend)):
            path, kept = os.path.join(store, folder, file), os.path.join(store, "_Yedek", folder, file)
            os.makedirs(os.path.dirname(kept), exist_ok=True)
            if not os.path.isfile(kept):
                shutil.copy2(path, kept)
            print(f"DUZELTILDI {file}: {work(path, fix)} köşe")


if __name__ == "__main__":
    main()
