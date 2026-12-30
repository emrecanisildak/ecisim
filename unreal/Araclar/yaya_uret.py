# AssetStore karakterlerini kaldırımda yürüyen yayalara çevirir: her kişi üç ayrıntı modeli, tek doku; hareketi kemik dönüşümlerinin
# yazıldığı dokudan ekran kartında oynar. `ecisim.ps1 trafik` çalıştırır:
#   blender -b --factory-startup --python yaya_uret.py -- <Data/yayalar.json> <AssetStore> <çıktı> [ad ad …]
#   blender -b --factory-startup --python yaya_uret.py -- <Data/yayalar.json> <AssetStore> <çıktı> tablo <TRPeopleFleet.inl>   (hepsi bitince)
# Çıktı: <ad>_0..2.fbx, <ad>_renk.png (örtme saydamlıkta), <ad>_normal.png, <ad>_hareket.exr, <ad>.json
#
# Köşe verisi: UV0 doku; UV1 = (kemik 0, kemik 1); UV2 = (kemik 2, ağırlık 0); UV3 = (ağırlık 1, parça); üçüncü ağırlık 1'e tamamlar.
# Parça: 0 giysi, 1 baş, 2 saç, 3 göz, 4 öteki, 5 telefon (yalnızca telefonla konuşurken görünür).
# Hareket dokusu: satır = kare (KLIPLER arka arkaya), sütun = kemik · 3 (3x4 matris, metre, Blender eksenleri).
import json
import os
import struct
import sys

import bpy
import numpy as np

liste, depo, cikti = sys.argv[sys.argv.index("--") + 1:][:3]
secilen = sys.argv[sys.argv.index("--") + 4:]
KLIPLER = (("Yurume", 32), ("Bekleme", 64), ("Konusma", 96), ("Telefon_Konusma", 64))  # ad, örnek sayısı; toplam 256 satır
AYRINTI = (None, 6500, 1300)  # üçgen
BOY = 2048
YER = {"body": (0, 1024, 1024, 1024, 0), "head": (1024, 1024, 1024, 1024, 1), "opacity": (0, 0, 1024, 1024, 2), "sac": (1024, 0, 512, 1024, 2)}  # x, y (alttan), en, boy, parça
KUCUK = [(1536 + 256 * (i % 2), 256 * (i // 2), 256, 256) for i in range(8)]


def resimler(m):
    """Malzemenin renk ve normal resmi, düz rengi."""
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    hepsi = [n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    sec = lambda *k: next((r for r in hepsi if any(a in r.name.lower() for a in k)), None)
    renk = sec("_color", "color", "diff")
    return renk, sec("normal", "nrm", "_nor"), tuple(b.inputs["Base Color"].default_value)[:3] if b else (0.03,) * 3


def oku(r, en, boy):
    g, y = r.size
    p = np.empty(g * y * r.channels, np.float32)
    r.pixels.foreach_get(p)
    p = p.reshape(y, g, r.channels)
    if r.channels == 3: p = np.concatenate([p, np.ones((y, g, 1), np.float32)], 2)
    while g >= 2 * en and y >= 2 * boy:
        p = (p[::2, ::2] + p[1::2, ::2] + p[::2, 1::2] + p[1::2, 1::2]) / 4
        y, g = p.shape[:2]
    if (g, y) == (en, boy): return p
    return p[np.minimum(((np.arange(boy) + 0.5) * y / boy).astype(int), y - 1)][:, np.minimum(((np.arange(en) + 0.5) * g / en).astype(int), g - 1)]


def kaydet(p, ad, veri=False):
    r = bpy.data.images.new(ad, BOY, BOY, alpha=True)
    if veri: r.colorspace_settings.name = "Non-Color"
    r.alpha_mode = "CHANNEL_PACKED"
    r.pixels.foreach_set(p.astype(np.float32).ravel())
    r.filepath_raw, r.file_format = os.path.join(cikti, ad + ".png"), "PNG"
    r.save()


def srgb(c): c = np.asarray(c, float); return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def donustur(k):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(depo, "07_Karakterler", k["model"] + ".blend"))
    s = bpy.context.scene
    isk = next(o for o in s.objects if o.type == "ARMATURE")
    parca = [o for o in s.objects if o.type == "MESH" and o.name.split(".")[0] not in ("SK_Top", "SK_Tabanca", "SK_Tufek")]
    kemik = [b.name for b in isk.data.bones]
    # --- hareket
    isk.data.pose_position = "POSE"
    isk.animation_data_create()
    dunya, ters = np.array(isk.matrix_world), np.linalg.inv(np.array(isk.matrix_world))
    durus = np.stack([np.linalg.inv(np.array(b.matrix_local)) for b in isk.data.bones])
    kareler, adim = [], 0
    for ad, n in KLIPLER:
        e = bpy.data.actions.get(ad) or bpy.data.actions["Bekleme"]
        isk.animation_data.action = e
        if isk.animation_data.action_slot is None: isk.animation_data.action_slot = e.slots[0]
        ilk, son = e.frame_range
        ayak = []
        for i in range(n):
            f = ilk + (son - ilk) * i / n
            s.frame_set(int(f), subframe=f - int(f))
            m = np.stack([np.array(isk.pose.bones[b].matrix) for b in kemik])
            kareler.append((dunya @ m @ durus @ ters)[:, :3, :].astype(np.float32))
            ayak.append([(isk.matrix_world @ isk.pose.bones[f"Bip01 {t} Foot"].head)[:] for t in "LR"])
        if ad == "Yurume":  # yerinde yürüyor: basan ayağın geriye hızı yürüyüş hızıdır
            a = np.array(ayak)
            hiz = np.roll(a[..., 1], -1, 0) - a[..., 1]
            basan = a[..., 2].argmin(1)
            adim = float(np.median(hiz[np.arange(n), basan])) * n
    kareler = np.stack(kareler)
    exr(os.path.join(cikti, k["ad"] + "_hareket.exr"), kareler.reshape(len(kareler), -1, 4))
    # --- doku
    renk, normal = np.zeros((BOY, BOY, 4), np.float32), np.tile(np.array([0.5, 0.5, 1, 1], np.float32), (BOY, BOY, 1))
    yer, bos = {}, 0
    for o in parca:
        for m in o.data.materials:
            if m is None or m.name in yer: continue
            r, n, duz = resimler(m)
            tur = next((t for t in YER if m.name.split(".")[0].endswith("_" + t)), None)
            if tur: x, y, en, boy, p = YER[tur]
            else: (x, y, en, boy), p, bos = KUCUK[min(bos, 7)], 5 if o.name.startswith("SK_Telefon") else 3 if "Goz" in m.name else 4, bos + 1
            yer[m.name] = (x, y, en, boy, p, r is not None)
            if r is None: renk[y:y + boy, x:x + en] = (*srgb(duz), 1)
            else:
                renk[y:y + boy, x:x + en] = oku(r, en, boy)
                if p not in (2,): renk[y:y + boy, x:x + en, 3] = 1
            if n is not None: normal[y:y + boy, x:x + en] = oku(n, en, boy)
    kaydet(renk, k["ad"] + "_renk")
    normal[..., 3] = 1
    kaydet(normal, k["ad"] + "_normal", True)
    # --- modeller
    isk.data.pose_position = "REST"
    bpy.context.view_layer.update()
    say = [sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parca]
    boylar = []
    for a, hedef in enumerate(AYRINTI):
        kopya = []
        for o in parca:
            c = o.copy()
            c.data = o.data.copy()
            s.collection.objects.link(c)
            c.modifiers.clear()
            if c.data.shape_keys: c.shape_key_clear()  # yüz ifadeleri
            c.parent = None
            c.matrix_world = o.matrix_world
            if hedef:
                d = c.modifiers.new("azalt", "DECIMATE")
                d.ratio = min(1, hedef / sum(say))
                bpy.context.view_layer.objects.active = c
                bpy.ops.object.select_all(action="DESELECT")
                c.select_set(True)
                bpy.ops.object.modifier_apply(modifier="azalt")
            isle(c, kemik, yer)
            kopya.append(c)
        bpy.ops.object.select_all(action="DESELECT")
        for c in kopya: c.select_set(True)
        bpy.context.view_layer.objects.active = kopya[0]
        if len(kopya) > 1: bpy.ops.object.join()
        c = bpy.context.view_layer.objects.active
        c.name = c.data.name = f"SM_{k['ad']}_{a}"
        boylar.append((sum(len(p.vertices) - 2 for p in c.data.polygons), max(v.co.z for v in c.data.vertices)))
        bpy.ops.export_scene.fbx(filepath=os.path.join(cikti, f"{k['ad']}_{a}.fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="OFF", colors_type="NONE",
                                 axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", bake_anim=False)
        bpy.data.objects.remove(c)
    bilgi = {"boy": round(float(boylar[0][1]), 3), "adim": round(abs(adim), 3), "ucgen": [b[0] for b in boylar], "kemik": len(kemik)}
    with open(os.path.join(cikti, k["ad"] + ".json"), "w", encoding="utf-8") as f: json.dump(bilgi, f)
    print("URETILDI", k["ad"], bilgi, "malzeme", {m: v[4] for m, v in yer.items()}, flush=True)


def exr(dosya, p):
    """Sıkıştırmasız yarım duyarlıklı EXR: sayılar olduğu gibi kalır."""
    y, g = p.shape[:2]
    oz = lambda ad, tur, v: ad.encode() + b"\0" + tur.encode() + b"\0" + struct.pack("<i", len(v)) + v
    kutu = struct.pack("<4i", 0, 0, g - 1, y - 1)
    bas = struct.pack("<2i", 20000630, 2) + oz("channels", "chlist", b"".join(c + b"\0" + struct.pack("<iB3x2i", 1, 0, 1, 1) for c in (b"A", b"B", b"G", b"R")) + b"\0")
    bas += oz("compression", "compression", b"\0") + oz("dataWindow", "box2i", kutu) + oz("displayWindow", "box2i", kutu) + oz("lineOrder", "lineOrder", b"\0")
    bas += oz("pixelAspectRatio", "float", struct.pack("<f", 1)) + oz("screenWindowCenter", "v2f", struct.pack("<2f", 0, 0)) + oz("screenWindowWidth", "float", struct.pack("<f", 1)) + b"\0"
    v = p.astype("<f2")[:, :, ::-1].transpose(0, 2, 1)  # satır başına A, B, G, R
    n = g * 8
    with open(dosya, "wb") as f:
        f.write(bas + struct.pack(f"<{y}Q", *(len(bas) + 8 * y + i * (8 + n) for i in range(y))))
        for i in range(y): f.write(struct.pack("<2i", i, n) + v[i].tobytes())


def isle(o, kemik, yer):
    d = o.data
    adlar = {g.index: kemik.index(g.name) for g in o.vertex_groups if g.name in kemik}
    n = len(d.vertices)
    ag, ix = np.zeros((n, 3), np.float32), np.zeros((n, 3), np.float32)
    for v in d.vertices:
        g = sorted(((e.weight, adlar[e.group]) for e in v.groups if e.group in adlar and e.weight > 0), reverse=True)[:3]
        for i, (w, b) in enumerate(g): ag[v.index, i], ix[v.index, i] = w, b
    ag /= np.maximum(ag.sum(1, keepdims=True), 1e-6)
    L = len(d.loops)
    kose, uv = np.empty(L, int), np.empty(L * 2, np.float32)
    d.loops.foreach_get("vertex_index", kose)
    d.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    m = np.repeat(np.fromiter((p.material_index for p in d.polygons), int, len(d.polygons)), np.fromiter((p.loop_total for p in d.polygons), int, len(d.polygons)))
    par = np.zeros(L, np.float32)
    for i, mat in enumerate(d.materials):
        x, y, en, boy, p, dokulu = yer[mat.name]
        q = m == i
        ic = np.clip(np.where((uv[q] < 0) | (uv[q] > 1), uv[q] % 1.0, uv[q]), 2 / en, 1 - 2 / en) if dokulu else np.full((q.sum(), 2), 0.5)
        uv[q] = (np.array([x, y]) + ic * (en, boy)) / BOY
        par[q] = p
    while d.uv_layers: d.uv_layers.remove(d.uv_layers[0])
    for ad, v in (("UV", uv), ("K01", ix[kose][:, :2]), ("K2A0", np.stack([ix[kose, 2], ag[kose, 0]], 1)), ("A1P", np.stack([ag[kose, 1], par], 1))):
        d.uv_layers.new(name=ad).data.foreach_set("uv", v.astype(np.float32).ravel())
    for a in list(d.color_attributes): d.color_attributes.remove(a)
    d.transform(o.matrix_world)
    o.matrix_world.identity()
    d.materials.clear()
    d.materials.append(bpy.data.materials.get("kisi") or bpy.data.materials.new("kisi"))
    d.polygons.foreach_set("material_index", np.zeros(len(d.polygons), int))
    o.vertex_groups.clear()


def tablo(kisiler, dosya):
    toplam = sum(k["pay"] for k in kisiler)
    satir = ["// Araclar/yaya_uret.py üretir (elle düzenlenmez): ad, boy (m), adım (m / çevrim), pay, çocuk"]
    for k in kisiler:
        with open(os.path.join(cikti, k["ad"] + ".json"), encoding="utf-8") as f: b = json.load(f)
        satir.append(f"{{TEXT(\"{k['ad']}\"), {b['boy']:.3f}f, {b['adim']:.3f}f, {k['pay'] / toplam:.4f}f, {'true' if k.get('cocuk') else 'false'}}},")
    with open(dosya, "w", encoding="utf-8", newline="\n") as f: f.write("\n".join(satir) + "\n")
    print("URETILDI tablo", len(kisiler))


def main():
    os.makedirs(cikti, exist_ok=True)
    with open(liste, encoding="utf-8") as f: kisiler = json.load(f)["kisiler"]
    if len(secilen) == 2 and secilen[0] == "tablo": return tablo(kisiler, secilen[1])
    for k in kisiler:
        if not secilen or k["ad"] in secilen: donustur(k)


main()
