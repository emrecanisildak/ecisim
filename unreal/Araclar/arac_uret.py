# AssetStore araçlarını trafiğin çizebileceği biçime çevirir: her araç tek model, rengi ve yüzeyi köşelerinde, birkaç malzeme.
# Aynı modelden yüzlerce araç çizilebilsin diye elliye yakın malzeme tek malzemede toplanır. `ecisim.ps1 trafik` çalıştırır:
#   blender -b --factory-startup --python arac_uret.py -- <Data/filo.json> <AssetStore> <Saved/Uretilen> <çıktı> [ad ad …]
# Çıktı: <ad>.fbx (gövde, teker, sürücü, uzaktan görünen cam), <ad>_cam.fbx (yakındaki saydam cam), <ad>.json (ölçüler).
# Eksenler: x ileri, y sol, z yukarı, metre; başlangıç noktası iki dingilin ortasındaki yer.
#
# Köşe verisi: renk = taban rengi; UV0 = plaka, tabela, lastik dokusu; UV1 = (sınıf + 0,5; tamsayı metallik·15 + kesir pürüz; camda metallik yerine örtme);
# UV2 = tekerleğin ortası (x, z). Sınıflar unreal\Araclar\arac_malzemesi.py ile aynıdır.
import glob
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

liste, depo, uretilen, cikti = sys.argv[sys.argv.index("--") + 1:][:4]
secilen = sys.argv[sys.argv.index("--") + 5:]
BOYA, SABIT, LASTIK, PLAKA, GUNDUZ, FAR, STOP, FREN, SINYAL, CAM, SURUCU = range(11)
SINIF = {"M_Boya": BOYA, "M_Lastik": LASTIK, "M_Plaka": PLAKA, "M_GunduzFari": GUNDUZ, "M_BeyazLamba": FAR, "M_StopIsik": STOP,
         "M_UcuncuStop": FREN, "M_Sinyal": SINYAL}
CAMLAR = {"M_Cam", "M_CamKoyu", "M_FarCami", "M_Mercek", "M_StopCami", "M_SinyalCami"}
SURUCU_UCGEN = 5000
BOLME = 10  # gövde, teker, sürücü, cam ve en çok altı tabela
OLCEK, BOY = 0.95, 0.80  # oturan kişinin ölçeği; kalçadan tepeye boyu (m)
KARAKTER_EL = (("L", 1), ("R", -1))


def srgb(c): return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def yuzey(m):
    """Malzemenin taban rengi, pürüzü, metalliği; dokuluysa dokusu."""
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None: return (0.02, 0.02, 0.02), 0.6, 0.0, None
    renk = b.inputs["Base Color"]
    doku = next((n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None) if renk.is_linked or m.name.startswith(("M_Tabela", "M_Yazi")) else None
    sayi = lambda k: 0.5 if b.inputs[k].is_linked else float(b.inputs[k].default_value)
    return tuple(renk.default_value)[:3] if not renk.is_linked else (0.5, 0.5, 0.5), sayi("Roughness"), sayi("Metallic"), doku


def isle(o, orta, tekerler, boya_sabit, tabelalar):
    """Nesnenin yüzlerini sınıfa ve malzeme bölmesine ayırır; köşe verisini yazar."""
    d = o.data
    d.transform(o.matrix_world)
    o.parent = None
    o.matrix_world = Matrix()
    d.transform(Matrix.Translation(-orta))
    uv0 = d.uv_layers[0]
    uv0.name = "UV"
    n = len(d.loops)
    dongu_yuz = np.repeat(np.arange(len(d.polygons)), np.fromiter((p.loop_total for p in d.polygons), int, len(d.polygons)))
    m = np.empty(len(d.polygons), int)
    d.polygons.foreach_get("material_index", m)
    teker = next((v for k, v in tekerler.items() if o.name.startswith(k)), None)
    renk, u1, bolme = np.zeros((n, 4), np.float32), np.zeros((n, 2), np.float32), np.zeros(len(m), int)
    renk[:, 3] = 1
    for i, mat in enumerate(d.materials):
        yuz = m == i
        kose = yuz[dongu_yuz]
        if not kose.any() or mat is None: continue
        ad = mat.name.split(".")[0]
        c, r, metal, doku = yuzey(mat)
        sinif = SINIF.get(ad, CAM if ad in CAMLAR else SABIT)
        if sinif == BOYA and boya_sabit: sinif = SABIT; r = 0.12
        if ad == "M_FarCami": c = (0.30, 0.32, 0.33)
        elif ad == "M_StopCami": c = (0.26, 0.006, 0.006)
        elif sinif == CAM: c = (0.012, 0.014, 0.015)
        if sinif == CAM: metal = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"].default_value; r = 0.03  # camda metallik yerine örtme
        renk[kose, :3] = srgb(np.array(c, np.float32))
        u1[kose] = sinif + 0.5, round(min(metal, 1) * 15) + min(max(r, 0.02), 0.98)
        if doku is not None and ad.startswith(("M_Tabela", "M_Yazi")):
            if ad not in tabelalar: tabelalar[ad] = (4 + len(tabelalar), bpy.path.abspath(doku.filepath), doku)
            bolme[yuz] = tabelalar[ad][0]
        elif doku is not None and sinif == SABIT: renk[kose, :3] = (0.05, 0.05, 0.06)        # gösterge ekranı
        else: bolme[yuz] = 3 if sinif == CAM else 1 if teker else 0
    d.color_attributes.new("Col", "BYTE_COLOR", "CORNER").data.foreach_set("color_srgb", renk.ravel())
    d.uv_layers.new(name="Yuzey").data.foreach_set("uv", u1.ravel())
    u2 = np.zeros((n, 2), np.float32)
    if teker: u2[:] = teker[0] - orta.x, teker[1] - orta.z
    d.uv_layers.new(name="Teker").data.foreach_set("uv", u2.ravel())
    for a in [a for a in d.color_attributes if a.name != "Col"]: d.color_attributes.remove(a)
    bolmeler(d, bolme)
    return o


def bolmeler(d, bolme):
    """Bütün parçalar aynı malzeme listesini taşır; yoksa birleştirme bölme numaralarını değiştirir."""
    d.materials.clear()
    for i in range(BOLME): d.materials.append(bpy.data.materials.get(f"bolme{i}") or bpy.data.materials.new(f"bolme{i}"))
    d.polygons.foreach_set("material_index", bolme)


def oturma_yeri(parca, direksiyon):
    """Sürücü koltuğunun ölçüsünden kalçanın yeri ve arkaya yaslanma açısı."""
    def kose(adlar):
        q = []
        for o in parca:
            secili = {i for i, m in enumerate(o.data.materials) if m and m.name.split(".")[0] in adlar}
            v = {i for p in o.data.polygons if p.material_index in secili for i in p.vertices}
            q += [o.matrix_world @ o.data.vertices[i].co for i in v]
        return np.array(q or [(0, 9, 0)])
    k = kose({"M_KoltukKumas", "M_KoltukOrta"})
    k = k[(np.abs(k[:, 1] - direksiyon.y) < 0.2) & (k[:, 0] < direksiyon.x - 0.05) & (k[:, 0] > direksiyon.x - 0.85)]
    dilim = np.floor((k[:, 0] - direksiyon.x) / 0.1)
    ustler = [k[dilim == i, 2].max() for i in np.unique(dilim[dilim >= -5])]  # minder: sırtlığın önünde en alçak kalan üst yüz
    if not ustler or min(ustler) > direksiyon.z: return direksiyon + Vector((-0.47, 0, -0.27)), 8
    ust = float(min(ustler))
    sirt = k[(k[:, 2] > ust + 0.25) & (k[:, 2] < ust + 0.42)]
    arka = float(np.percentile(sirt[:, 0], 90)) if len(sirt) else direksiyon.x - 0.62
    t = kose({"M_TavanKumas"})
    t = t[(np.abs(t[:, 1] - direksiyon.y) < 0.25) & (t[:, 0] > arka - 0.35) & (t[:, 0] < arka + 0.15) & (t[:, 2] > ust + 0.6)]
    tavan = float(t[:, 2].min()) - 0.04 if len(t) else ust + 2
    acik = lambda aci: BOY * math.cos(math.radians(aci))
    yaslan = next((a for a in range(6, 20) if ust + 0.05 + acik(a) <= tavan), 20)
    return Vector((arka + 0.17, direksiyon.y, min(ust + 0.05, tavan - acik(yaslan)))), yaslan  # basık arabada minder biraz çöker


def surucu(dosya, direksiyon, taban, orta, yer, yaslan):
    """Oturan kişi: elleri direksiyonda, rengi dokusundan köşelerine alınır, görünmeyen ayakları atılır."""
    once = set(bpy.data.objects)
    with bpy.data.libraries.load(dosya) as (k, h):
        h.objects = [o for o in k.objects if o not in ("SK_Telefon",)]
        h.actions = ["Oturma_Bekleme"] if "Oturma_Bekleme" in k.actions else []
    yeni = [o for o in bpy.data.objects if o not in once]
    for o in yeni: bpy.context.scene.collection.objects.link(o)
    iskelet = next(o for o in yeni if o.type == "ARMATURE")
    govde = [o for o in yeni if o.type == "MESH" and o.name.split(".")[0] in ("SK_Govde", "SK_Sac", "SK_Kiyafet", "SK_Sapka")]
    iskelet.animation_data_create()
    iskelet.animation_data.action = h.actions[0]
    if iskelet.animation_data.action_slot is None and h.actions[0].slots: iskelet.animation_data.action_slot = h.actions[0].slots[0]
    bpy.context.scene.frame_set(20)
    kemik = iskelet.pose.bones
    bpy.context.view_layer.update()
    kalca = iskelet.matrix_world @ kemik["Bip01 Pelvis"].head
    yer = Matrix.Translation(yer) @ Matrix.Rotation(math.radians(-yaslan), 4, "Y") @ Matrix.Rotation(math.radians(90), 4, "Z") @ Matrix.Scale(OLCEK, 4) @ Matrix.Translation(-kalca)
    iskelet.matrix_world = yer @ iskelet.matrix_world
    for taraf, yon in KARAKTER_EL:
        hedef = bpy.data.objects.new("hedef" + taraf, None)
        hedef.location = direksiyon + Vector((-0.12, 0.17 * yon, -0.02))
        bpy.context.scene.collection.objects.link(hedef)
        k = kemik[f"Bip01 {taraf} Hand"].constraints.new("IK")
        k.target, k.chain_count, k.use_tail = hedef, 3, False
    bpy.context.view_layer.update()
    cizge = bpy.context.evaluated_depsgraph_get()
    parca = []
    for o in govde:
        d = bpy.data.meshes.new_from_object(o.evaluated_get(cizge), preserve_all_data_layers=True, depsgraph=cizge)
        d.transform(o.matrix_world)
        n = len(d.loops)
        uv = np.empty(n * 2, np.float32)
        d.uv_layers[0].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2) % 1.0
        yuz = np.repeat(np.fromiter((p.material_index for p in d.polygons), int, len(d.polygons)), np.fromiter((p.loop_total for p in d.polygons), int, len(d.polygons)))
        renk = np.ones((n, 4), np.float32)
        for i, mat in enumerate(d.materials):
            s = yuz == i
            if not s.any(): continue
            c, _, _, doku = yuzey(mat)
            if doku is None: renk[s, :3] = srgb(np.array(c)); continue
            doku.scale(256, 256)
            p = np.array(doku.pixels[:], np.float32).reshape(256, 256, -1)
            renk[s, :3] = p[(uv[s, 1] * 255).astype(int), (uv[s, 0] * 255).astype(int), :3]
        while d.uv_layers: d.uv_layers.remove(d.uv_layers[0])
        for a in list(d.color_attributes): d.color_attributes.remove(a)
        d.color_attributes.new("Col", "BYTE_COLOR", "CORNER").data.foreach_set("color_srgb", renk.ravel())
        d.materials.clear()
        d.polygons.foreach_set("material_index", np.zeros(len(d.polygons), int))
        p = bpy.data.objects.new("parca", d)
        bpy.context.scene.collection.objects.link(p)
        parca.append(p)
    for o in yeni: bpy.data.objects.remove(o)
    kisi = birlestir(parca, "surucu")
    ucgen = sum(len(p.vertices) - 2 for p in kisi.data.polygons)
    k = kisi.modifiers.new("azalt", "DECIMATE")
    k.ratio = min(1, SURUCU_UCGEN / ucgen)
    bpy.context.view_layer.objects.active = kisi
    bpy.ops.object.modifier_apply(modifier="azalt")
    import bmesh
    b = bmesh.new()
    b.from_mesh(kisi.data)
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.calc_center_median().z < taban], context="FACES")
    b.to_mesh(kisi.data)
    b.free()
    d = kisi.data
    d.transform(Matrix.Translation(-orta))
    n = len(d.loops)
    d.uv_layers.new(name="UV")
    d.uv_layers.new(name="Yuzey").data.foreach_set("uv", np.tile(np.array([SURUCU + 0.5, 0.8], np.float32), n))
    d.uv_layers.new(name="Teker")
    bolmeler(d, np.full(len(d.polygons), 2))
    d.shade_smooth()
    return kisi


def birlestir(nesneler, ad):
    bpy.ops.object.select_all(action="DESELECT")
    for o in nesneler: o.select_set(True)
    bpy.context.view_layer.objects.active = nesneler[0]
    if len(nesneler) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = ad
    return o


def bolmele(o, adlar):
    """Birleşen parçaların malzeme listesi tek listeye iner; sıra korunur."""
    i = np.empty(len(o.data.polygons), int)
    o.data.polygons.foreach_get("material_index", i)
    o.data.materials.clear()
    for ad in adlar: o.data.materials.append(bpy.data.materials.get(ad) or bpy.data.materials.new(ad))
    o.data.polygons.foreach_set("material_index", i)


def kaydet(o, yol):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=yol, use_selection=True, object_types={"MESH"}, mesh_smooth_type="OFF", colors_type="SRGB",
                             axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", bake_anim=False)


def kemiklere_ayir(o):
    """Tek parça iskeletli modelden dönen parçaları çıkarır: tekerlekler ve direksiyon kendi adlarıyla ayrı nesne olur."""
    import bmesh
    iskelet = next(a for a in bpy.data.objects if a.type == "ARMATURE")
    adlar = {g.index: g.name for g in o.vertex_groups if g.name.startswith("Wheel") or g.name == "SteeringWheel"}
    for i, ad in adlar.items():
        ait = {v.index for v in o.data.vertices if any(g.group == i and g.weight > 0.5 for g in v.groups)}
        p = o.copy()
        p.data = o.data.copy()
        bpy.context.scene.collection.objects.link(p)
        for hedef, icinde in ((p, False), (o, True)):
            b = bmesh.new()
            b.from_mesh(hedef.data)
            sil = [v for v in b.verts if (v.index in ait) == icinde]
            bmesh.ops.delete(b, geom=sil, context="VERTS")
            b.to_mesh(hedef.data)
            b.free()
        p.name = ad.replace("Wheel", "Teker") if ad.startswith("Wheel") else "Direksiyon"
        if p.name.startswith("Direksiyon"):
            yer = iskelet.matrix_world @ iskelet.data.bones[ad].head_local
            p.data.transform(Matrix.Translation(-(o.matrix_world.inverted() @ yer)))
            p.matrix_world = Matrix.Translation(yer)


def resim(doku, ad):
    yol = os.path.join(cikti, ad + ".png")
    if os.path.isfile(yol): return
    len(doku.pixels)  # Blender resmi ilk istendiğinde okur
    doku.filepath_raw, doku.file_format = yol, "PNG"
    doku.save()


def donustur(a):
    if "uretilen" in a: dosya = os.path.join(uretilen, a["uretilen"].split("/")[0], a["uretilen"].split("/")[0] + ".blend")
    else: dosya = glob.glob(os.path.join(depo, "01_Kara_Araclari", a["model"] + ".blend"))[0]
    bpy.ops.wm.open_mainfile(filepath=dosya)
    sahne = bpy.context.scene
    for o in bpy.data.objects:
        if o.type == "ARMATURE":
            o.data.pose_position = "REST"
    bpy.context.view_layer.update()
    parca = [o for o in sahne.objects if o.type == "MESH" and len(o.data.polygons)]
    if len(parca) == 1:
        parca[0].hide_set(False)
        kemiklere_ayir(parca[0])
        parca = [o for o in sahne.objects if o.type == "MESH" and len(o.data.polygons)]
    for o in parca:
        o.hide_set(False)
        if o.data.users > 1: o.data = o.data.copy()
    kose = {}
    for o in parca:  # dönük duran tekerleğin kutusu gerçek köşelerinden büyüktür
        v = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", v)
        t = np.array(o.matrix_world)
        kose[o.name] = v.reshape(-1, 3) @ t[:3, :3].T + t[:3, 3]
    teker = {k: ((v.min(0) + v.max(0)) / 2, v[:, 2].min()) for k, v in kose.items() if k.startswith("Teker")}
    on = [v[0][0] for k, v in teker.items() if k.startswith("Teker_F")]
    arka = [v[0][0] for k, v in teker.items() if k.startswith("Teker_T")] or [v[0][0] for k, v in teker.items() if not k.startswith("Teker_F")]
    on, arka = sum(on) / len(on), sum(arka) / len(arka)
    orta = Vector(((on + arka) / 2, 0, min(v[1] for v in teker.values())))
    hepsi = np.concatenate([v for v in kose.values()])
    direksiyon = next(o for o in parca if o.name == "Direksiyon").matrix_world.translation.copy()
    merkez = {k: (float(v[0][0]), float(v[0][2])) for k, v in teker.items()}
    tabela = {}
    yer, yaslan = oturma_yeri(parca, direksiyon)
    govde = [isle(o, orta, merkez, a.get("boya") == "model", tabela) for o in parca]
    adlar = ["govde", "teker", "surucu", "cam_uzak"] + [k for k, _ in sorted(tabela.items(), key=lambda t: t[1][0])]
    if "surucu" in a: govde.append(surucu(os.path.join(depo, "07_Karakterler", a["surucu"] + ".blend"), direksiyon, yer.z - 0.28, orta, yer, yaslan))
    o = birlestir(govde, "SM_" + a["ad"])
    m = o.modifiers.new("agirlik", "WEIGHTED_NORMAL")  # köşe normalini büyük yüzler belirler; yoksa camın kıvrık kenarı yansımayı üçgen üçgen kırar
    m.keep_sharp, m.weight = True, 50
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    bolmele(o, adlar)
    kaydet(o, os.path.join(cikti, a["ad"] + ".fbx"))
    # yakındaki saydam cam: yalnızca cam yüzler
    cam = o.copy()
    cam.data = o.data.copy()
    sahne.collection.objects.link(cam)
    import bmesh
    b = bmesh.new()
    b.from_mesh(cam.data)
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index != 3], context="FACES")
    b.to_mesh(cam.data)
    b.free()
    cam.name = cam.data.name = f"SM_{a['ad']}_cam"
    cam.data.polygons.foreach_set("material_index", np.zeros(len(cam.data.polygons), int))
    bolmele(cam, ["cam"])
    kaydet(cam, os.path.join(cikti, a["ad"] + "_cam.fbx"))
    for ad, (_, yol, doku) in tabela.items(): resim(doku, f"{a['ad']}_{ad}")
    lastik = bpy.data.materials.get("M_Lastik")
    for n in lastik.node_tree.nodes if lastik else ():
        if n.type == "TEX_IMAGE" and n.image: resim(n.image, n.image.name.split(".")[0])
    olcu = {"boy": round(float(np.ptp(hepsi[:, 0])), 3), "dingil": round(float(on - arka), 3), "on": round(float(hepsi[:, 0].max()) - on, 3), "yukseklik": round(float(np.ptp(hepsi[:, 2])), 3),
            "yaslanma": round(yaslan), "ucgen": sum(len(p.vertices) - 2 for p in o.data.polygons), "tabela": list(tabela), "teker_yaricap": round(float(max(v[0][2] - v[1] for v in teker.values())), 3)}
    with open(os.path.join(cikti, a["ad"] + ".json"), "w", encoding="utf-8") as f: json.dump(olcu, f, default=float)
    print("URETILDI", a["ad"], olcu, flush=True)
    return o, cam


def onizle(o, yol):
    s = bpy.context.scene
    s.render.engine = "BLENDER_WORKBENCH"
    s.display.shading.color_type, s.display.shading.light = "VERTEX", "STUDIO"
    s.render.resolution_x, s.render.resolution_y, s.render.film_transparent = 960, 540, False
    k = bpy.data.objects.new("k", bpy.data.cameras.new("k"))
    s.collection.objects.link(k)
    s.camera = k
    r = max(o.dimensions)
    k.location = (r * 0.75, r * 0.75, r * 0.38)
    k.rotation_euler = (Vector((0, 0, o.dimensions.z * 0.4)) - k.location).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = yol
    bpy.ops.render.render(write_still=True)


def tablo(araclar, dosya):
    """TRTraffic.cpp'nin okuduğu filo tablosu; sıra park noktalarındaki tür kodudur."""
    toplam = sum(a["pay"] for a in araclar)
    satir = ["\t\t// Araclar/arac_uret.py üretir (elle düzenlenmez): ad, boy, dingil açıklığı, ön dingil -> ön tampon, pay, teker yarıçapı"]
    for a in araclar:
        with open(os.path.join(cikti, a["ad"] + ".json"), encoding="utf-8") as f: o = json.load(f)
        satir.append(f"\t\t{{TEXT(\"{a['ad']}\"), {o['boy']:.2f}f, {o['dingil']:.2f}f, {o['on']:.2f}f, {a['pay'] / toplam:.4f}f, {o['teker_yaricap']:.3f}f}},")
    with open(dosya, "w", encoding="utf-8", newline="\n") as f: f.write("\n".join(satir) + "\n")
    print("URETILDI tablo", len(araclar))


def main():
    os.makedirs(cikti, exist_ok=True)
    with open(liste, encoding="utf-8") as f: araclar = json.load(f)["araclar"]
    if len(secilen) == 2 and secilen[0] == "tablo": return tablo(araclar, secilen[1])
    for a in araclar:
        if secilen and a["ad"] not in secilen: continue
        o, cam = donustur(a)
        if os.environ.get("ONIZLE"):
            b = [f for f in o.data.polygons if f.material_index == 3]
            cam.hide_render = True
            import bmesh
            m = bmesh.new()
            m.from_mesh(o.data)
            bmesh.ops.delete(m, geom=[f for f in m.faces if f.material_index == 3], context="FACES")
            m.to_mesh(o.data)
            m.free()
            o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), int))
            onizle(o, os.path.join(os.environ["ONIZLE"], a["ad"] + ".png"))


main()
