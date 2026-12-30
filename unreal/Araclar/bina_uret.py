# AssetStore binalarını şehirde binlerce kez çizilebilecek biçime çevirir: her bina tek ağ, tek malzeme; dokular ortak dizilerde.
# `ecisim.ps1 bina` çalıştırır; adımlar sırayla:
#   blender -b --factory-startup --python bina_uret.py -- tara <AssetStore> <Data/binalar.json> <çıktı>            (malzeme.json: bütün malzemeler, dizi sıraları)
#   blender -b … -- doku <AssetStore> <Data/binalar.json> <çıktı> renk|normal|orm                                (dizi_<tür>_<sıra>.png)
#   blender -b … -- uret <AssetStore> <Data/binalar.json> <çıktı> <ad> [ad …]                                    (<ad>.fbx, <ad>.json)
# Eksenler: x uzun kenar, y derinlik, z yukarı; giriş -y'de, dönen modelde -x'te (json: on); merkez ayak izinin ortası, z = 0 zemin. Bodrum duvarı eğimli arsa için aşağı uzar.
#
# Köşe verisi: renk = boya (sRGB); UV0 doku; UV1 = (renk dizisi sırası + 1, normal dizisi sırası + 1), 0 yok;
# UV2.x = orm dizisi sırası + 1, yoksa -(1 + taban(metal · 15) + pürüz); UV2.y = sınıf + 0.9 · pencerenin sayısı.
import json
import os
import re
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bina_ciz

SIRADAN, CAM, CAM_ARKASI, LAMBA, KORKULUK_CAMI, BOYALI = range(6)
adim, depo, liste, cikti = sys.argv[sys.argv.index("--") + 1:][:4]
ek = sys.argv[sys.argv.index("--") + 5:]
BOY = {"renk": 1024, "normal": 512, "orm": 512}
TABELA = 6      # bir dizi katına alt alta sığan tabela
BODRUM = 4.5    # m
EN_COK = 900    # üçgen; klima, saksı, sandalye gibi yinelenen eşyanın sınırı
ATLA = re.compile(r"_Decals|grass_|_dirt|_pebbles|weed|bush|tree", re.I)
SIVA = re.compile(r"white_plaster|plastered_wall|painted_plaster|concrete_wall_00[78]", re.I)
ICERI = re.compile(r"^(room|inwall|goods|cu_)")

with open(liste, encoding="utf-8") as f: gruplar = json.load(f)["gruplar"]
yollar = {ad: (os.path.join(depo, "03_Binalar", g["klasor"], ad + ".blend") if g.get("klasor") else None, g) for g in gruplar for ad in g["modeller"]}  # klasörü olmayanları bina_ciz.py çizer


def srgb(c): c = np.asarray(c, float); return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def cozumle(m):
    """Malzemenin resimleri ve sabitleri."""
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None: return None

    def resim(giris):
        q, gorulen = [k.from_node for k in b.inputs[giris].links], set()
        while q:
            n = q.pop()
            if n.type == "TEX_IMAGE" and n.image: return n.image
            if n.name in gorulen: continue
            gorulen.add(n.name)
            q += [k.from_node for i in n.inputs for k in i.links]

    def duz(giris):
        """Bağlı değilse kendi değeri; boya düğümüyse çarpanın sabit yanı."""
        i = b.inputs[giris]
        while i.is_linked and i.links[0].from_node.type == "MIX":
            n = i.links[0].from_node
            i = next(x for x in n.inputs if x.type == "RGBA" and not (x.is_linked and x.links[0].from_node.type == "VERTEX_COLOR"))
        if i.is_linked and i.links[0].from_node.type == "VALTORGB":  # yaprak: renk geçişinin ortası
            return np.mean([e.color[:] for e in i.links[0].from_node.color_ramp.elements], 0)
        return i.default_value
    r, n, o = resim("Base Color"), resim("Normal"), resim("Roughness")
    yol = lambda x: x and [x.name, bpy.path.abspath(x.filepath) if not x.packed_file else bpy.data.filepath]
    renk = [round(float(v), 4) for v in duz("Base Color")[:3]]
    return {"renk": yol(r), "normal": yol(n), "orm": yol(o), "duz": renk, "puruz": 0.6 if b.inputs["Roughness"].is_linked else round(b.inputs["Roughness"].default_value, 3),
            "metal": 0.0 if b.inputs["Metallic"].is_linked else round(b.inputs["Metallic"].default_value, 3), "isik": float(b.inputs["Emission Strength"].default_value),
            "isikrenk": [round(float(v), 4) for v in b.inputs["Emission Color"].default_value[:3]],
            "ortme": 1.0 if b.inputs["Alpha"].is_linked else round(b.inputs["Alpha"].default_value, 3), "arm": bool(o and re.search(r"arm|orm|metal", o.name, re.I))}


def tara():
    malzeme = {}
    for yol, _ in yollar.values():
        if not yol: continue
        bpy.ops.wm.open_mainfile(filepath=yol)
        for o in bpy.context.scene.objects:
            if o.type != "MESH" or ATLA.search(o.name): continue
            for m in o.data.materials:
                if m and m.name not in malzeme:
                    c = cozumle(m)
                    if c: malzeme[m.name] = c
    diziler, tabela = {k: [] for k in BOY}, []
    for ad, m in malzeme.items():
        for k in BOY:
            if not m[k]: m[k] = 0; continue
            if ad.startswith("sg_") and k == "renk":
                tabela.append(m[k])
                m["tabela"] = len(tabela) - 1
                continue
            if m[k] not in diziler[k]: diziler[k].append(m[k])
            m[k] = diziler[k].index(m[k]) + 1
    for m in malzeme.values():
        if "tabela" in m: m["renk"] = len(diziler["renk"]) + 1 + m["tabela"] // TABELA
    with open(os.path.join(cikti, "malzeme.json"), "w", encoding="utf-8") as f: json.dump({"malzeme": malzeme, "diziler": diziler, "tabela": tabela}, f, ensure_ascii=False, indent=1)
    print("URETILDI malzeme", len(malzeme), {k: len(v) for k, v in diziler.items()}, "tabela", len(tabela), flush=True)


def resim_oku(ad, yol, en, boy):
    if yol.endswith(".blend"):
        with bpy.data.libraries.load(yol) as (kaynak, hedef): hedef.images = [ad]
        r = hedef.images[0]
    else: r = bpy.data.images.load(yol)
    r.scale(en, boy)
    p = np.empty(en * boy * r.channels, np.float32)
    r.pixels.foreach_get(p)
    p = p.reshape(boy, en, r.channels)
    bpy.data.images.remove(r)
    return p[..., :3] if p.shape[2] >= 3 else np.repeat(p[..., :1], 3, 2)


def doku(tur):
    with open(os.path.join(cikti, "malzeme.json"), encoding="utf-8") as f: b = json.load(f)
    n = BOY[tur]
    katlar = [("tek", x) for x in b["diziler"][tur]]
    if tur == "renk": katlar += [("tabela", b["tabela"][i:i + TABELA]) for i in range(0, len(b["tabela"]), TABELA)]
    arm = {tuple(b["diziler"]["orm"][m["orm"] - 1]): m["arm"] for m in b["malzeme"].values() if m["orm"]}
    for i, (cins, x) in enumerate(katlar):
        p = np.ones((n, n, 4), np.float32)
        if cins == "tek":
            p[..., :3] = resim_oku(*x, n, n)
            if tur == "orm" and not arm[tuple(x)]: p[..., 0], p[..., 2] = 1, 0  # yalnızca pürüz haritası: kapanma yok, metal değil
        else:
            for s, t in enumerate(x): h = n // TABELA; p[s * h:(s + 1) * h, :, :3] = resim_oku(*t, n, h)
        r = bpy.data.images.new("dizi", n, n, alpha=False)
        if tur != "renk": r.colorspace_settings.name = "Non-Color"
        r.pixels.foreach_set(p.ravel())
        r.filepath_raw, r.file_format = os.path.join(cikti, f"dizi_{tur}_{i:03d}.png"), "PNG"
        r.save()
        bpy.data.images.remove(r)
    print("URETILDI dizi", tur, len(katlar), flush=True)


def dizi(koleksiyon, alan, en, tur=np.float32):
    v = np.empty(len(koleksiyon) * en, tur)
    koleksiyon.foreach_get(alan, v)
    return v.reshape(-1, en) if en > 1 else v


def ag(d):
    """Üçgenlenmiş ağ: köşe konumu, üçgenin köşeleri; köşe başına normal, UV, boya; üçgenin malzemesi."""
    d.calc_loop_triangles()
    l = dizi(d.loop_triangles, "loops", 3, np.int32)
    n = dizi(d.corner_normals, "vector", 3)[l]
    uv = dizi(d.uv_layers[0].data, "uv", 2)[l] if d.uv_layers else np.zeros((*l.shape, 2), np.float32)
    boya = np.ones((*l.shape, 3), np.float32)
    c = d.color_attributes.get("Tint")
    if c is not None:
        v = dizi(c.data, "color", 4)[:, :3]
        boya = v[l] if c.domain == "CORNER" else v[dizi(d.loops, "vertex_index", 1, np.int32)[l]]
    return dizi(d.vertices, "co", 3), dizi(d.loops, "vertex_index", 1, np.int32)[l], n, uv, boya, dizi(d.loop_triangles, "material_index", 1, np.int32)


def parcala(u, n):
    """Ortak köşeli üçgen kümeleri."""
    ata = np.arange(n)
    while True:
        en = ata[u].min(1)
        yeni = ata.copy()
        for i in range(3): np.minimum.at(yeni, ata[u[:, i]], en)
        yeni = yeni[yeni]
        if (yeni == ata).all(): return np.unique(ata[u[:, 0]], return_inverse=True)[1].reshape(-1)
        ata = yeni


def uret(ad):
    yol, grup = yollar[ad]
    with open(os.path.join(cikti, "malzeme.json"), encoding="utf-8") as f: malzeme = json.load(f)["malzeme"]
    if yol: bpy.ops.wm.open_mainfile(filepath=yol)
    else: cizilen = bina_ciz.kur(ad)
    s = bpy.context.scene
    onbellek, P, U, N, T, B, M, G, taban = {}, [], [], [], [], [], [], [], 0
    adlar = {}
    for o in list(s.objects):
        if o.type != "MESH" or ATLA.search(o.name) or not o.data.polygons: continue
        if o.data.name not in onbellek:
            d, ucgen = o.data, sum(len(p.vertices) - 2 for p in o.data.polygons)
            if not o.name.startswith("SM_") and ucgen > EN_COK:
                c = o.copy()
                c.data = d.copy()
                s.collection.objects.link(c)
                c.modifiers.clear()
                a = c.modifiers.new("azalt", "DECIMATE")
                a.ratio = EN_COK / ucgen
                d = bpy.data.meshes.new_from_object(c.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            onbellek[o.data.name] = (*ag(d), [m.name if m else "" for m in d.materials] or [""])
        p, u, n, uv, boya, mi, adl = onbellek[o.data.name]
        w = np.array(o.matrix_world)
        n = n @ np.linalg.inv(w[:3, :3])
        P.append(p @ w[:3, :3].T + w[:3, 3])
        U.append((u if np.linalg.det(w[:3, :3]) > 0 else u[:, ::-1]) + taban)
        ters = slice(None) if np.linalg.det(w[:3, :3]) > 0 else slice(None, None, -1)
        N.append(n[:, ters] / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)); T.append(uv[:, ters]); B.append(boya[:, ters])
        M.append(np.array([adlar.setdefault(a, len(adlar)) for a in adl])[np.minimum(mi, len(adl) - 1)])
        G.append(np.full(len(u), o.name.startswith("SM_") and "Glass" not in o.name))
        taban += len(p)
    P, U, N, T, B, M, G = (np.concatenate(x) for x in (P, U, N, T, B, M, G))
    malz = [malzeme.get(a) for a in adlar]
    if not yol and None in malz: raise RuntimeError(f"{ad}: malzeme.json içinde yok: {[a for a in adlar if a not in malzeme]}")
    adl = list(adlar)
    tut = np.array([m is not None for m in malz])[M]
    orta, a = P[U].mean(1), P[U]
    c = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    alan = np.linalg.norm(c, axis=1) / 2
    yon = c / np.maximum(alan[:, None] * 2, 1e-12)
    # --- ölçü: duvarların bittiği yükseklik, orta katların kapladığı dikdörtgen
    duvar = G & (np.abs(yon[:, 2]) < 0.3)
    h = np.bincount(np.clip((orta[duvar, 2] * 2).astype(int), 0, 400), alan[duvar], 401)
    dolu = h[h > 0]
    H = (np.where(h > 0.35 * np.median(dolu[: max(4, len(dolu) * 3 // 4)]))[0].max() + 1) / 2
    k = duvar & (orta[:, 2] > H * 0.4) & (orta[:, 2] < H * 0.8)
    q = P[U[k]].reshape(-1, 3)[:, :2]
    lo, hi = np.percentile(q, 0.5, 0), np.percentile(q, 99.5, 0)
    if not yol: hi, H = np.array(cizilen[:2]) / 2, cizilen[2]; lo = -hi
    if grup.get("bahce"):  # köy evi: bahçesi arsaya uymaz, yalnızca ev kalır
        pay = 1.4
        icinde = ((a[..., :2] > lo - pay) & (a[..., :2] < hi + pay)).all((1, 2))
        zemin = (yon[:, 2] > 0.8) & (orta[:, 2] < 0.3) & ~((orta[:, :2] > lo - 0.3) & (orta[:, :2] < hi + 0.3)).all(1)
        tut &= icinde & ~zemin & (orta[:, 2] > -0.2)
    # --- pencereler: arkasında perde, mal ya da oda duran cam kalkar, camın yansımasını arkasındaki yüzey taşır
    cam = np.array([a in ("gls", "glsv") for a in adl])[M] & tut
    icerik = np.array([bool(ICERI.match(a)) for a in adl])[M] & tut
    sinif = np.zeros(len(U), int)
    sayi, kutular = np.zeros(len(U)), []
    sinif[icerik] = CAM_ARKASI
    if cam.any():
        ci = np.where(cam)[0]
        kume = parcala(np.unique(np.round(P[U[ci]].reshape(-1, 3), 3), axis=0, return_inverse=True)[1].reshape(-1, 3), len(ci) * 3)
        adet = kume.max() + 1
        kmin, kmax = np.full((adet, 3), 1e9), np.full((adet, 3), -1e9)
        for i in range(3): np.minimum.at(kmin, kume, P[U[ci, i]]); np.maximum.at(kmax, kume, P[U[ci, i]])
        merkez = (kmin + kmax) / 2
        rast = np.random.default_rng(sum(map(ord, ad))).random(adet)
        sayi[ci] = rast[kume]
        perde = np.where(np.array([bool(re.match(r"cu_|goods", a)) for a in adl])[M] & tut)[0]
        oda = np.where(np.array([a == "room" for a in adl])[M] & tut)[0]
        korkuluk = np.array([a == "glsv" for a in adl])[M[ci]]
        for i in range(adet):
            e = kmax[i] - kmin[i]
            genis = np.where(e < 0.12, 0.7, -0.05)
            genis[2] = -0.05
            var = ((orta[perde] > kmin[i] - genis) & (orta[perde] < kmax[i] + genis)).all(1).any()
            if var:  # odanın yalnızca arka duvarı var; yanları da örülür, yoksa çaprazdan evin içi boş görünür
                duz = int(e.argmin())
                genis = np.full(3, 0.3)
                genis[duz] = 6
                q = P[U[oda]].reshape(-1, 3)
                q = q[((q > kmin[i] - genis) & (q < kmax[i] + genis)).all(1)][:, duz] - merkez[i, duz]
                var = duz < 2 and e[duz] < 0.12 and len(q) > 0
                if var: kutular.append((kmin[i], kmax[i], duz, q[np.abs(q).argmin()], rast[i]))
            x = ci[kume == i]
            if korkuluk[kume == i].all() and e[2] < 1.4: sinif[x] = KORKULUK_CAMI
            elif var: tut[x] = False
            else: sinif[x] = CAM
        if icerik.any():
            from mathutils.kdtree import KDTree
            agac = KDTree(adet)
            for i, m in enumerate(merkez): agac.insert(m, i)
            agac.balance()
            y = np.where(icerik)[0]
            kes, geri = np.unique(np.round(orta[y] * 2), axis=0, return_inverse=True)
            sayi[y] = rast[np.array([agac.find(m / 2)[1] for m in kes])][geri.reshape(-1)]
    lamba = np.array([bool(m and m["isik"] > 0) for m in malz])[M]
    sinif[lamba] = LAMBA
    sinif[(sinif == 0) & np.array([bool(m and 0 < m["renk"] <= len(DIZI) and SIVA.search(DIZI[m["renk"] - 1][0])) for m in malz])[M]] = BOYALI
    U, N, T, B, M, sinif, sayi = (x[tut] for x in (U, N, T, B, M, sinif, sayi))
    # --- bodrum
    z = P[U].reshape(-1, 3)
    z = z[(z[:, 2] > 0.2) & (z[:, 2] < 2.5)]
    alo, ahi = (np.percentile(z[:, :2], 1, 0), np.percentile(z[:, :2], 99, 0)) if len(z) > 50 else (lo, hi)
    alo, ahi = np.maximum(alo, lo - 1.5) + 0.04, np.minimum(ahi, hi + 1.5) - 0.04
    beton = next((i for i, a in enumerate(adl) if a == "conc"), next(i for i, a in enumerate(adl) if malz[i]))
    kb = np.array([(x, y, zz) for zz in (-BODRUM, 0.02) for x, y in ((alo[0], alo[1]), (ahi[0], alo[1]), (ahi[0], ahi[1]), (alo[0], ahi[1]))])
    ekle = []  # (dört köşe, içi gösteren yön, malzeme, boya, sınıf, sayı)
    for f in [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]: ekle.append((kb[list(f)], None, beton, 0.7, SIRADAN, 0))
    adl.append("oda_yani")
    malz.append({"renk": 0, "normal": 0, "orm": 0, "duz": (0.42, 0.38, 0.32), "puruz": 0.8, "metal": 0, "isik": 0})
    for a0, a1, duz, derin, x in kutular:
        yan, d0 = 1 - duz, (a0[duz] + a1[duz]) / 2
        d1 = d0 + derin + 0.06 * np.sign(derin)

        def nokta(y, z, d): v = np.empty(3); v[duz], v[yan], v[2] = d, y, z; return v
        y0, y1, z0, z1 = a0[yan] - 0.04, a1[yan] + 0.04, a0[2] - 0.04, a1[2] + 0.04
        ic = nokta((y0 + y1) / 2, (z0 + z1) / 2, (d0 + d1) / 2)
        for k in (((y0, z0, d0), (y0, z1, d0), (y0, z1, d1), (y0, z0, d1)), ((y1, z0, d0), (y1, z1, d0), (y1, z1, d1), (y1, z0, d1)), ((y0, z0, d0), (y1, z0, d0), (y1, z0, d1), (y0, z0, d1)),
                  ((y0, z1, d0), (y1, z1, d0), (y1, z1, d1), (y0, z1, d1)), ((y0, z0, d1), (y1, z0, d1), (y1, z1, d1), (y0, z1, d1))):
            ekle.append((np.array([nokta(*v) for v in k]), ic, len(malz) - 1, 1.0, CAM_ARKASI, x))
    yeniP, yeniU, yeniN, yeniT, yeniB = [], [], [], [], []
    for q, ic, *_ in ekle:
        nn = np.cross(q[1] - q[0], q[2] - q[0])
        nn = nn / np.linalg.norm(nn)
        sira = (0, 1, 2, 3)
        if ic is not None and nn @ (ic - q[0]) < 0: nn, sira = -nn, (3, 2, 1, 0)
        e, d = np.linalg.norm(q[1] - q[0]) / 2, np.linalg.norm(q[2] - q[1]) / 2
        uvq, n0 = np.array([(0, 0), (e, 0), (e, d), (0, d)]), len(P) + 4 * len(yeniP)
        for t in ((0, 1, 2), (0, 2, 3)):
            t = [sira[j] for j in t]
            yeniU.append([n0 + j for j in t]); yeniN.append([nn] * 3); yeniT.append(uvq[t])
        yeniP.append(q)
    iki = lambda j: np.repeat([k[j] for k in ekle], 2)
    U, N, T, P = np.vstack([U, yeniU]), np.concatenate([N, yeniN]), np.concatenate([T, yeniT]), np.vstack([P, *yeniP])
    B = np.concatenate([B, np.broadcast_to(iki(3)[:, None, None], (2 * len(ekle), 3, 3))])
    M, sinif, sayi = np.append(M, iki(2)), np.append(sinif, iki(4)), np.append(sayi, iki(5))
    # --- eksen: uzun kenar x; merkez ayak izinin ortası
    merkez, don = (lo + hi) / 2, 0
    P[:, :2] -= merkez
    olcu = hi - lo
    if olcu[1] > olcu[0] * 1.02:
        P[:, :2], N[..., :2] = np.stack([P[:, 1], -P[:, 0]], 1), np.stack([N[..., 1], -N[..., 0]], -1)
        olcu, don = olcu[::-1], 1
    # --- köşe verisi
    al = lambda k, yoksa=0: np.array([m[k] if m else yoksa for m in malz], float)[M]
    boya = B * np.where(al("renk")[:, None, None] > 0, 1.0, np.array([m["isikrenk"] if m and m["isik"] > 0 else m["duz"] if m else (0, 0, 0) for m in malz])[M][:, None])
    tab = np.array([m.get("tabela", -1) if m else -1 for m in malz])[M]
    x = tab >= 0
    T = T.astype(np.float64)
    T[x] = np.clip(T[x], 0.004, 0.996)
    T[x, :, 1] = ((tab[x] % TABELA)[:, None] + T[x, :, 1] * 0.98 + 0.01) * (1024 // TABELA) / 1024
    T -= np.floor(T.min(1, keepdims=True))  # döşeme: büyük sayılar duyarlık yitirir
    x2 = np.where(al("orm") > 0, al("orm"), -(1 + np.floor(np.clip(al("metal"), 0, 1) * 15) + np.clip(al("puruz"), 0, 0.98)))
    # --- yaz
    kul, geri = np.unique(U, return_inverse=True)
    U, P = geri.reshape(-1, 3), P[kul]
    gecerli = np.array([len(set(map(int, t))) == 3 for t in U]) if len(U) < 2000 else (U[:, 0] != U[:, 1]) & (U[:, 1] != U[:, 2]) & (U[:, 0] != U[:, 2])
    U, N, T, boya, M, sinif, sayi, x2 = (v[gecerli] for v in (U, N, T, boya, M, sinif, sayi, x2))
    r1, r2 = np.array([m["renk"] if m else 0 for m in malz], float)[M], np.array([m["normal"] if m else 0 for m in malz], float)[M]
    d = bpy.data.meshes.new("SM_" + ad)
    d.from_pydata(P.tolist(), [], U.tolist())
    kat = lambda v: np.repeat(v[:, None], 3, 1)
    for isim, v in (("UV", T), ("RN", np.stack([kat(r1), kat(r2)], -1)), ("OS", np.stack([kat(x2), kat(sinif + 0.9 * sayi)], -1))):
        d.uv_layers.new(name=isim).data.foreach_set("uv", v.astype(np.float32).ravel())
    ca = d.color_attributes.new("Renk", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color_srgb", np.concatenate([srgb(np.clip(boya, 0, 1)), np.ones((*U.shape, 1))], -1).astype(np.float32).ravel())
    d.polygons.foreach_set("use_smooth", np.ones(len(U), bool))
    d.normals_split_custom_set(N.reshape(-1, 3).tolist())
    d.materials.append(bpy.data.materials.new("bina"))
    o = bpy.data.objects.new("SM_" + ad, d)
    s.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(cikti, ad + ".fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="OFF", colors_type="SRGB",
                             axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", bake_anim=False)
    bilgi = {"en": round(float(olcu[0]), 2), "derin": round(float(olcu[1]), 2), "boy": round(float(H), 2), "tepe": round(float(P[:, 2].max()), 2), "ucgen": len(U),
             "on": 180 if don else -90, "cam": int((sinif == CAM).sum()), "arka": int((sinif == CAM_ARKASI).sum()),
             "kutu": [round(float(v), 2) for v in (*P[:, :2].min(0), *P[:, :2].max(0))]}
    with open(os.path.join(cikti, ad + ".json"), "w", encoding="utf-8") as f: json.dump(bilgi, f)
    print("URETILDI", ad, bilgi, flush=True)


os.makedirs(cikti, exist_ok=True)
if adim == "tara": tara()
elif adim == "doku": doku(ek[0])
else:
    with open(os.path.join(cikti, "malzeme.json"), encoding="utf-8") as f: DIZI = json.load(f)["diziler"]["renk"]
    for ad in ek: uret(ad)
