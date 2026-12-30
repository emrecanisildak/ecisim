"""Çizilen uçak ve helikopterleri AssetStore'a hazır model olarak koyar: oyundaki gibi kokpiti takılı tek gövde, FBX, klipler ve dokular bir arada.

blender -b --factory-startup --python Araclar/depoya_koy.py -- <Saved/Uretilen> <AssetStore> [ad ...]     modelleri yazar
blender -b --factory-startup --python Araclar/depoya_koy.py -- <Saved/Uretilen> <AssetStore> --katalog    _Katalog/veri.js kartlarını yeniler
Katalogdan sonra: node _Katalog/araclar/indeks.js ve pafta.js. Modeller dağıtım kopyasıdır; oyun Saved/Uretilen'i kullanır.
"""
import glob
import json
import os
import shutil
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(bpy.utils.system_resource("SCRIPTS"), "addons_core"))
from io_scene_fbx import parse_fbx  # noqa: E402

AIR = "02_Hava_Araclari"
MODELS = {  # ad: (kategori, görünen ad, açıklama)
    "A320_01": ("Yolcu_Ucaklari", "Airbus A320", "Çift motorlu, dar gövde"),
    "B737_01": ("Yolcu_Ucaklari", "Boeing 737-800", "Çift motorlu, dar gövde, kıvrık kanat ucu"),
    "B777_01": ("Yolcu_Ucaklari", "Boeing 777-300ER", "Büyük çift motorlu geniş gövde"),
    "B747_01": ("Yolcu_Ucaklari", "Boeing 747-400", "Üst güverteli, dört motorlu"),
    "A380_01": ("Yolcu_Ucaklari", "Airbus A380", "Çift katlı, dört motorlu"),
    "A321_01": ("Yolcu_Ucaklari", "Airbus A321", "Uzun dar gövde"),
    "A332_01": ("Yolcu_Ucaklari", "Airbus A330-200", "Çift motorlu geniş gövde"),
    "A343_01": ("Yolcu_Ucaklari", "Airbus A340-300", "Dört motorlu uzun menzil"),
    "CRJ900_01": ("Yolcu_Ucaklari", "Bombardier CRJ-900", "Bölgesel jet, motorlar kuyrukta"),
    "L1011_01": ("Yolcu_Ucaklari", "Lockheed L-1011 TriStar", "Üç motorlu geniş gövde"),
    "HavaYolu_THY": ("Hava_Yolu_Ucaklari", "Türk Hava Yolları", "Boeing 777-300ER"),
    "HavaYolu_PGS": ("Hava_Yolu_Ucaklari", "Pegasus", "Airbus A320, kıvrık kanat ucu"),
    "HavaYolu_DLH": ("Hava_Yolu_Ucaklari", "Lufthansa", "Boeing 747-400"),
    "HavaYolu_KLM": ("Hava_Yolu_Ucaklari", "KLM", "Boeing 737-800"),
    "HavaYolu_UAE": ("Hava_Yolu_Ucaklari", "Emirates", "Airbus A380"),
    "HavaYolu_QTR": ("Hava_Yolu_Ucaklari", "Qatar Airways", "Airbus A330-200"),
    "ATR72_01": ("Pervaneli_Yolcu_Ucaklari", "ATR 72-600", "Üstten kanatlı bölgesel, çift pervaneli"),
    "PC12_01": ("Pervaneli_Yolcu_Ucaklari", "Pilatus PC-12 (U-28A)", "Tek motorlu, pervaneli"),
    "DHC6_01": ("Pervaneli_Yolcu_Ucaklari", "DHC-6 Twin Otter", "Sabit iniş takımlı ada uçağı"),
    "B1900_01": ("Pervaneli_Yolcu_Ucaklari", "Beechcraft 1900D", "19 kişilik, çift pervaneli"),
    "LEAR35_01": ("Is_Jetleri", "Learjet 35A", "Hafif iş jeti"),
    "G500_01": ("Is_Jetleri", "Gulfstream G500", "Orta boy iş jeti"),
    "GL7500_01": ("Is_Jetleri", "Bombardier Global 7500", "Uzun menzilli iş jeti"),
    "F7X_01": ("Is_Jetleri", "Dassault Falcon 7X", "Üç motorlu iş jeti"),
    "C172_01": ("Hafif_Ucaklar", "Cessna 172", "Üstten kanatlı, dört kişilik"),
    "Z242_01": ("Hafif_Ucaklar", "Zlin Z 242 L", "Alttan kanatlı eğitim uçağı"),
    "BARON_01": ("Hafif_Ucaklar", "Beechcraft Baron D55", "Çift motorlu"),
    "SU26_01": ("Hafif_Ucaklar", "Suhoy Su-26", "Akrobasi uçağı, kuyruk tekerlekli"),
    "ASK21_01": ("Hafif_Ucaklar", "Schleicher ASK 21", "İki kişilik planör"),
    "PT17_01": ("Hafif_Ucaklar", "Stearman PT-17", "Çift kanatlı klasik, kuyruk tekerlekli"),
    "T6_01": ("Egitim_Ucaklari", "T-6 Texan II", "Pervaneli, iki kişilik"),
    "L39_01": ("Egitim_Ucaklari", "L-39 Albatros", "Jet, iki kişilik"),
    "HURJET_01": ("Egitim_Ucaklari", "TUSAŞ Hürjet", "Jet eğitim ve hafif taarruz"),
    "KAAN_01": ("Savas_Ucaklari", "KAAN", "Milli muharip uçak"),
    "F16_01": ("Savas_Ucaklari", "F-16C", "Tek motorlu, alttan hava alıklı"),
    "GRIPEN_01": ("Savas_Ucaklari", "JAS 39 Gripen", "Tek motorlu, öndeki kanatçıklı delta"),
    "TYPHOON_01": ("Savas_Ucaklari", "Eurofighter Typhoon", "Çift motorlu, öndeki kanatçıklı delta"),
    "F22_01": ("Savas_Ucaklari", "F-22 Raptor", "Çift motorlu düşük izli"),
    "F35_01": ("Savas_Ucaklari", "F-35A", "Tek motorlu düşük izli"),
    "SU35_01": ("Savas_Ucaklari", "Su-35", "Çift motorlu ağır av"),
    "MIRAGE_01": ("Savas_Ucaklari", "Mirage 2000", "Kuyruksuz delta"),
    "FA18_01": ("Savas_Ucaklari", "F/A-18F", "Çift kuyruklu, iki kişilik"),
    "A10_01": ("Savas_Ucaklari", "A-10C", "Yakın destek, sırtta iki motor"),
    "MIG21_01": ("Savas_Ucaklari", "MiG-21", "Burundan hava alıklı klasik"),
    "C130_01": ("Askeri_Nakliye", "C-130J", "Dört pervaneli, arka rampalı"),
    "C17_01": ("Askeri_Nakliye", "C-17A", "Dört jet motorlu ağır nakliye"),
    "C295_01": ("Askeri_Nakliye", "C-295", "Çift pervaneli taktik nakliye"),
    "A330_01": ("Ozel_Gorev_ve_Yangin", "A330 MRTT", "Havada yakıt ikmal"),
    "CL415_01": ("Ozel_Gorev_ve_Yangin", "CL-415", "Amfibi yangın uçağı"),
    "E7T_01": ("Ozel_Gorev_ve_Yangin", "E-7T Barış Kartalı", "Havadan erken uyarı, sırtında sabit radar"),
    "AS550_01": ("Helikopterler", "AS550 Fennec", "Hafif, tek motorlu"),
    "UH60M_01": ("Helikopterler", "UH-60M Black Hawk", "Genel maksat"),
    "AH1P_01": ("Helikopterler", "AH-1P Cobra", "Taarruz, art arda iki kişilik"),
    "AH64D_01": ("Helikopterler", "AH-64D Apache", "Taarruz, art arda iki kişilik"),
    "EC135_01": ("Helikopterler", "EC135", "Kuyruk rotoru kapalı, ambulans ve genel maksat"),
    "CH47F_01": ("Helikopterler", "CH-47F Chinook", "Çift rotorlu ağır nakliye"),
    "KA27_01": ("Helikopterler", "Ka-27", "Üst üste iki rotorlu deniz helikopteri"),
    "AW139_01": ("Helikopterler", "AW139", "Sahil güvenlik kurtarma"),
    "T129_01": ("Helikopterler", "T129 ATAK", "Taarruz, art arda iki kişilik"),
    "T625_01": ("Helikopterler", "T625 Gökbey", "Genel maksat"),
    "B47_01": ("Helikopterler", "Bell 47G", "Cam küre kabinli eğitim"),
    "S64_01": ("Helikopterler", "Sikorsky S-64", "Vinç ve yangın, su tanklı"),
    "X3_01": ("Helikopterler", "Eurocopter X3", "Yanlarda iki pervaneli, yüksek hızlı"),
    "TB2_01": ("IHA_SIHA", "Bayraktar TB2", "Taktik SİHA"),
    "ANKA_01": ("IHA_SIHA", "ANKA", "Keşif ve taarruz İHA'sı"),
    "ODTU_01": ("IHA_SIHA", "ODTÜ İHA", "Çift kuyruk kirişli taktik İHA"),
    "AKINCI_01": ("IHA_SIHA", "Bayraktar Akıncı", "Çift pervaneli taarruzi İHA"),
    "AKSUNGUR_01": ("IHA_SIHA", "TUSAŞ Aksungur", "Çift motorlu SİHA"),
    "TB3_01": ("IHA_SIHA", "Bayraktar TB3", "Katlanır kanatlı, kısa pistli gemiden kalkan SİHA"),
    "KIZILELMA_01": ("IHA_SIHA", "Bayraktar Kızılelma", "Jet motorlu insansız savaş uçağı"),
    "ANKA3_01": ("IHA_SIHA", "TUSAŞ Anka-3", "Uçan kanat"),
    "X47B_01": ("IHA_SIHA", "Northrop Grumman X-47B", "Uçan kanat"),
    "PHANTOM3_01": ("Dronelar", "Phantom 3 Advanced", "Sabit kollu kamera drone"),
    "MAVIC3_01": ("Dronelar", "Mavic 3 Pro", "Katlanır kollu kamera drone"),
}
TURKISH = {"KAAN_01", "TB2_01", "ANKA_01", "ODTU_01", "HURJET_01", "T129_01", "T625_01", "AKINCI_01", "AKSUNGUR_01", "TB3_01", "KIZILELMA_01", "ANKA3_01"}
NOTE = "Gerçek bir ürüne benzetilmiştir; üretici adı ve logosu tescillidir. Ticari yayımlamadan önce izin alın."
AIRLINE = "Hava yolu adı ve logosu tescilli markadır. Ticari yayımlamadan önce hak sahibinden izin alın."


def folder(store, name):
    return os.path.join(store, AIR, MODELS[name][0], name)


def looks(material):
    """Aynı adlı iki malzemenin görünüşü aynı mı diye karşılaştırılan değerler."""
    shader = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if material.node_tree else None
    if shader is None:
        return None
    images = sorted(n.image.name for n in material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
    return images, [(i.name, [round(x, 4) for x in i.default_value] if hasattr(i.default_value, "__len__") else round(i.default_value, 4)) for i in shader.inputs if hasattr(i, "default_value") and i.type != "STRING"]


def points(path):
    root, _ = parse_fbx.parse(path)
    return [np.array(e.props[0]).reshape(-1, 3) for objects in root.elems if objects.id == b"Objects" for g in objects.elems if g.id == b"Geometry" for e in g.elems if e.id == b"Vertices"]


def undress(body, full, trimmed):
    """Oyunun söktüğü eski kokpit parçalarını siler: iki FBX'te yeri değişen köşelerin bağlı olduğu parçalar."""
    a, b = points(full), points(trimmed)
    if len(a) != 1 or a[0].shape != b[0].shape or len(a[0]) != len(body.data.vertices):
        raise RuntimeError(f"{body.name}: köşe sayıları tutmuyor")
    moved = np.flatnonzero(np.abs(a[0] - b[0]).max(1) > 1e-6)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    gone, stack = set(), [bm.verts[i] for i in moved]
    while stack:
        v = stack.pop()
        if v not in gone:
            gone.add(v)
            stack += [e.other_vert(v) for e in v.link_edges]
    count = len(gone)
    bmesh.ops.delete(bm, geom=list(gone), context="VERTS")
    bm.to_mesh(body.data)
    bm.free()
    return count


def cockpit(body, out, visual):
    """Donanımı ve kumanda kollarını yerine takar. Oyundaki yerlerin y'si sağa, burada sola bakar."""
    added = []
    for shape in (s for p in visual.get("parts", ()) for s in p["shapes"] if "/SM_Kokpit_" in s["shape"]):
        name = shape["shape"].rsplit("/SM_", 1)[1]
        with bpy.data.libraries.load(os.path.join(out, name, name + ".blend")) as (source, target):
            target.objects = [o for o in source.objects if o.startswith("SM_Kokpit_")]
        for o in target.objects:
            bpy.context.scene.collection.objects.link(o)
            x, y, z = shape.get("at_m", (0, 0, 0))
            o.data.transform(Matrix.Translation((x, -y, z)) @ o.matrix_world)
            o.matrix_world = Matrix()
            o.vertex_groups.clear()
            o.vertex_groups.new(name="Root").add(range(len(o.data.vertices)), 1.0, "REPLACE")
            for slot in o.material_slots:
                base = slot.material.name.split(".")[0]
                if slot.material.name != base:
                    same = [m for m in bpy.data.materials if m.name in (base, base + "_Kokpit") and looks(m) == looks(slot.material)]
                    if same:
                        slot.material = same[0]
                    else:
                        slot.material.name = base + "_Kokpit"
            added.append(o)
    if added:
        bpy.ops.object.select_all(action="DESELECT")
        for o in (*added, body):
            o.select_set(True)
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.join()
        bpy.ops.object.material_slot_remove_unused()
    return len(added)


def flip_green(source, target):
    """Unreal'ın normal haritasında yeşil aşağı bakar."""
    image = bpy.data.images.load(source)
    image.colorspace_settings.name = "Non-Color"
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    pixels[1::4] = 1 - pixels[1::4]
    image.pixels.foreach_set(pixels)
    image.filepath_raw, image.file_format = target, "PNG"
    image.save()
    bpy.data.images.remove(image)


def put(name, out, store, visual):
    source, target = os.path.join(out, "Govde", name), folder(store, name)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(source, name + ".blend"), load_ui=False)
    bpy.context.preferences.filepaths.save_version = 0
    body, rig = bpy.data.objects[name], bpy.data.objects["Armature"]
    gone = undress(body, os.path.join(source, "FBX", f"SK_{name}.fbx"), os.path.join(out, name, "FBX", f"SK_{name}.fbx")) if visual.get("trimmed") else 0
    added = cockpit(body, out, visual)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    shutil.rmtree(target, ignore_errors=True)  # yalnız bu betiğin yazdığı klasör
    os.makedirs(os.path.join(target, "textures"))
    used = {i: bpy.path.abspath(i.filepath) for i in bpy.data.images if i.source == "FILE" and i.users}
    for image, path in used.items():
        file = os.path.basename(path)
        shutil.copy2(path, os.path.join(target, "textures", file))
        image.filepath = os.path.join(target, "textures", file)
        if file == f"T_{name}_N.png":
            flip_green(path, os.path.join(target, "textures", f"T_{name}_N_DX.png"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(target, name + ".blend"), compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)
    size = np.array([v.co[:] for v in body.data.vertices])
    body.data.calc_loop_triangles()
    card = {"dim": [round(float(x), 2) for x in size.max(0) - size.min(0)], "tri": len(body.data.loop_triangles), "mat": len(bpy.data.materials), "tx": sorted(os.path.basename(p) for p in used.values())}
    # FBX: govde_ortak.save ile aynı ayar, santimetre
    bpy.context.scene.unit_settings.scale_length = 0.01
    for data in (rig.data, body.data):
        data.transform(Matrix.Scale(100, 4))
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(target, f"SK_{name}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE", use_mesh_modifiers=False)
    for clip in glob.glob(os.path.join(source, "FBX", f"A_{name}_*.fbx")):
        shutil.copy2(clip, target)
    os.makedirs(os.path.join(out, "Depo"), exist_ok=True)
    with open(os.path.join(out, "Depo", name + ".json"), "w", encoding="utf-8") as f:
        json.dump(card, f)
    print(f"DEPO {name}: {card['tri']} üçgen, {card['dim']} m, {gone} köşe söküldü, {added} kokpit parçası, doku {card['tx']}")


def catalog(out, store):
    path = os.path.join(store, "_Katalog", "veri.js")
    with open(path, encoding="utf-8") as f:
        data = json.loads(f.read().removeprefix("window.VERI=").rstrip().rstrip(";"))
    cards = data["kart"]
    for name, (kind, title, about) in MODELS.items():
        with open(os.path.join(out, "Depo", name + ".json"), encoding="utf-8") as f:
            made = json.load(f)
        data["doku"] += [t for t in made["tx"] if t not in data["doku"]]
        where = f"{AIR}/{kind}/{name}"
        files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(folder(store, name), "*.fbx")))
        entry = {"id": name, "blend": f"{where}/{name}.blend", "mb": round(os.path.getsize(os.path.join(folder(store, name), name + ".blend")) / 1e6, 1), "dim": made["dim"], "tri": made["tri"],
                 "fbx": [f"{where}/{f}" for f in sorted(files, key=lambda f: not f.startswith("SK_"))], "tx": [data["doku"].index(t) for t in made["tx"]], "ctl": [], "mat": made["mat"]}
        card = {"ad": title, "ac": about, "g": AIR, "k": kind, "v": [entry], "uy": AIRLINE if name.startswith("HavaYolu_") else NOTE, **({"tr": 1} if name in TURKISH else {})}
        old = next((i for i, c in enumerate(cards) if c["v"][0]["id"] == name), None)
        if old is None:
            cards.insert(max(i for i, c in enumerate(cards) if c["g"] == AIR and c["k"] == kind) + 1, card)
        else:
            cards[old] = card
    gone = [c for c in cards if c["g"] == AIR and not any(os.path.exists(os.path.join(store, v["blend"])) for v in c["v"])]  # yerine yenisi konan eski çizimler
    data["kart"] = cards = [c for c in cards if c not in gone]
    print("DEPO düşen kart:", [c["v"][0]["id"] for c in gone])
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("window.VERI=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"DEPO katalog: {sum(len(c['v']) for c in cards)} model")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out, store = os.path.abspath(args[0]), os.path.abspath(args[1])
    if "--katalog" in args:
        return catalog(out, store)
    visuals = {}
    for file in ("visuals.json", "visuals_kutuphane.json"):
        with open(os.path.join(HERE, "..", "Data", file), encoding="utf-8") as f:
            visuals.update({v["source"].split("/")[2]: v for v in json.load(f)["types"].values() if v.get("source", "").startswith("Uretilen/Govde/")})
    for name in args[2:] or MODELS:
        put(name, out, store, visuals.get(name, {}))  # oyunda olmayanlar çizildiği kokpitle kalır


if __name__ == "__main__":
    main()
