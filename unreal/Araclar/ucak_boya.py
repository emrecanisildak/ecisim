"""AssetStore uçaklarının boyasını yaşlandırır: ince panel çizgisi, perçin, panel tonları, güneşte solma, geriye uzayan kir, is, sıyrık.

blender -b --factory-startup --python Araclar/ucak_boya.py -- <Saved/Uretilen> <AssetStore> <model> ...

Depodaki boya dokusunun üstüne çizilmiş kalın çizgiler silinir (yalnız yüzey dokusunda kabartısı olan yerlerde; yazılara dokunulmaz) ve
aynı yerlere ince oluk olarak yeniden işlenir. Kirin yeri modelin yüzeyinden hesaplanır. Sonuç Uretilen/Boya/<model>/ altına yazılır;
malzeme_oku.py aynı adlı dokuyu depodakinin yerine oradan alır. Miktarlar görsel seçimdir, gerçek uçaklardan ölçülmemiştir.
"""
import glob
import hashlib
import os
import sys

import bpy
import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from kabuk import SRGB, blur, grow, noise3, smooth, write_png  # noqa: E402

K = 4  # yüzey haritaları dokunun dörtte biri boyundadır
LINEAR = np.where(np.arange(256) / 255 < 0.04045, np.arange(256) / 255 / 12.92, ((np.arange(256) / 255 + 0.055) / 1.055) ** 2.4).astype(np.float32)
# age: solma, kir ve sıyrık payı; rough: temiz boyanın pürüzü (None: depodaki)
KINDS = {"Savas_Ucaklari": dict(age=1.0, rough=0.52), "Askeri_Nakliye": dict(age=0.5, rough=0.50), "Egitim_Ucaklari": dict(age=0.55, rough=0.38), "IHA_SIHA": dict(age=0.6, rough=0.48),
         "Ozel_Gorev_ve_Yangin": dict(age=0.6, rough=0.36), "Hafif_Ucaklar": dict(age=0.35, rough=0.26), "Pervaneli_Yolcu_Ucaklari": dict(age=0.35, rough=0.27)}
OTHER = dict(age=0.32, rough=0.25)


def surface(look, n):
    """Boyalı yüzlerin dokudaki her karesi için yüzeyin yeri ve normali (dünya ekseni: x ileri, y sol, z yukarı) ve doluluk."""
    corners, places, normals = [], [], []
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.visible_get():
            continue
        slots = [i for i, s in enumerate(o.material_slots) if s.material and s.material.name == look]
        if not slots:
            continue
        me = o.data
        me.calc_loop_triangles()
        t = len(me.loop_triangles)
        loops, slot, uv, co = np.empty(3 * t, int), np.empty(t, int), np.empty(2 * len(me.loops), np.float32), np.empty(3 * len(me.vertices), np.float32)
        me.loop_triangles.foreach_get("loops", loops)
        me.loop_triangles.foreach_get("material_index", slot)
        me.uv_layers.active.data.foreach_get("uv", uv)
        me.vertices.foreach_get("co", co)
        own, nor = np.empty(len(me.loops), int), np.empty(3 * len(me.loops), np.float32)
        me.loops.foreach_get("vertex_index", own)
        me.corner_normals.foreach_get("vector", nor)
        m = np.array(o.matrix_world, np.float32)
        co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        nor = nor.reshape(-1, 3) @ np.linalg.inv(m[:3, :3])
        pick = loops.reshape(-1, 3)[np.isin(slot, slots)]
        corners.append(uv.reshape(-1, 2)[pick] % 1.0000001)
        places.append(co[own[pick]])
        normals.append(nor[pick])
    uv, co, nor = np.concatenate(corners), np.concatenate(places), np.concatenate(normals)
    q = np.stack([uv[..., 0] * n - 0.5, (1 - uv[..., 1]) * n - 0.5], -1)
    low, high = np.floor(q.min(1)).astype(int), np.ceil(q.max(1)).astype(int)
    size = (high - low).max(1) + 1
    P, N, full = np.zeros((n * n, 3), np.float32), np.zeros((n * n, 3), np.float32), np.zeros(n * n, bool)
    for a, b in zip((0, 4, 8, 16, 32, 64, 128, 256, 512), (4, 8, 16, 32, 64, 128, 256, 512, 4096)):
        some = np.flatnonzero((size > a) & (size <= b))
        side = b if b < 4096 else int(size.max())
        step = max(1, 3_000_000 // (side * side))
        gy, gx = np.mgrid[0:side, 0:side].astype(np.float32)
        for i in range(0, len(some), step):
            s = some[i:i + step]
            p = q[s] - low[s][:, None]
            e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
            area = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
            area[np.abs(area) < 1e-9] = 1e-9
            dx, dy = gx[None] - p[:, 0, 0, None, None], gy[None] - p[:, 0, 1, None, None]
            v = (dx * e2[:, 1, None, None] - dy * e2[:, 0, None, None]) / area[:, None, None]
            w = (dy * e1[:, 0, None, None] - dx * e1[:, 1, None, None]) / area[:, None, None]
            t, y, x = np.nonzero((v > -0.02) & (w > -0.02) & (v + w < 1.02))
            v, w = v[t, y, x][:, None], w[t, y, x][:, None]
            at = np.clip(low[s][t, 1] + y, 0, n - 1) * n + np.clip(low[s][t, 0] + x, 0, n - 1)
            c, d = co[s][t], nor[s][t]
            P[at] = c[:, 0] * (1 - v - w) + c[:, 1] * v + c[:, 2] * w
            N[at] = d[:, 0] * (1 - v - w) + d[:, 1] * v + d[:, 2] * w
            full[at] = True
    P, N, full = P.reshape(n, n, 3), N.reshape(n, n, 3), full.reshape(n, n)
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-6)
    near = np.linalg.norm(np.diff(P, axis=1), axis=-1)[full[:, 1:] & full[:, :-1]]
    metre = 1 / max(float(np.median(near)), 1e-5)  # metredeki kare
    known = full.copy()
    for _ in range(6):  # adanın dışına taşan kenar
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            other = np.roll(known, step, axis) & ~known
            P[other], N[other] = np.roll(P, step, axis)[other], np.roll(N, step, axis)[other]
            known |= other
    return P, N, full, metre


def spots(names):
    """Adı verilen malzemelerin öbekleri: (orta, yarıçap, en arka x)."""
    found = []
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.visible_get():
            continue
        for i, s in enumerate(o.material_slots):
            if s.material and s.material.name in names:
                p = [o.matrix_world @ f.center for f in o.data.polygons if f.material_index == i]
                if p:
                    found += [np.array(v) for v in p]
    out = []
    while found:  # yan yana duranlar bir motorun parçasıdır
        group, rest = [found[0]], []
        for v in found[1:]:
            (group if abs(v[1] - found[0][1]) < 0.9 and abs(v[2] - found[0][2]) < 0.9 and abs(v[0] - found[0][0]) < 2.5 else rest).append(v)
        g = np.array(group)
        out.append((g.mean(0), max(0.12, float(np.ptp(g[:, 1:], axis=0).max()) / 2), float(g[:, 0].min())))
        found = rest
    return out


def panels(line, seed):
    """Çizgilerin ayırdığı alanların her birine rasgele bir ton (-1..1). line: kaba çizgi haritası."""
    h, w = line.shape
    parent, runs, before = [], np.zeros((h, w), np.int32), []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for y in range(h):
        edge = np.flatnonzero(np.diff(np.r_[True, line[y], True].astype(np.int8)))
        now, j = [], 0
        for a, b in zip(edge[0::2], edge[1::2]):
            k = len(parent)
            parent.append(k)
            while j < len(before) and before[j][1] <= a:
                j += 1
            i = j
            while i < len(before) and before[i][0] < b:
                parent[find(before[i][2])] = find(k)
                i += 1
            now.append((a, b, k))
            runs[y, a:b] = k + 1
        before = now
    root = np.array([0] + [find(i) + 1 for i in range(len(parent))])
    tone = np.random.default_rng(seed).uniform(-1, 1, len(root)).astype(np.float32)
    tone[0] = 0
    return tone[root[runs]]


def pixels(path, kind=oiio.UINT8):
    image = oiio.ImageBuf(path)
    if image.has_error:
        raise RuntimeError(image.geterror())
    return image, image.get_pixels(kind)


def paint(name, folder, spec):
    shader = next(m for m in bpy.data.materials if m.name == "M_Boya")
    files = {}
    for node in shader.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            path = os.path.normpath(bpy.path.abspath(node.image.filepath))
            files[os.path.splitext(path)[0][-1]] = path
    if set(files) != {"C", "N", "R"}:
        print(f"BOYA {name}: beklenen üç doku yok ({sorted(files)}), atlandı")
        return None
    seed, age = sum(map(ord, name)), spec["age"]
    image, color = pixels(files["C"])
    size, wide = color.shape[1], color.shape[1] // color.shape[0]  # uzun gövdelerin dokusu 2:1'dir; kare gibi işlenir, yazarken yeniden basılır
    if wide > 1:
        color = np.repeat(color, wide, 0)
    n = size // K
    P, N, full, metre = surface("M_Boya", n)
    dense = min(1.0, metre * K / 250)  # seyrek dokulu büyük uçakta: çizgi silinmesin, sıyrık iri leke olmasın
    # Eski çizgi ve perçinler: koyu, ince ve yüzey dokusunda kabartılı
    ibuf = oiio.ImageBufAlgo
    closed = ibuf.erode(ibuf.dilate(image, 9, 9), 9, 9).get_pixels(oiio.UINT8)
    _, relief = pixels(files["N"])
    closed, relief = (np.repeat(m, m.shape[1] // m.shape[0], 0) for m in (closed, relief))
    # Kabartısı olmayan ince koyu işaret yazıdır; olduğu gibi kalır
    raised = np.maximum(np.abs(relief[..., 0].astype(np.int16) - 128), np.abs(relief[..., 1].astype(np.int16) - 128)) > 5
    del relief
    r = size // raised.shape[0]
    near = raised.copy()
    for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
        near |= np.roll(raised, step, axis)
    line = np.zeros((size, size), np.uint8)
    for y in range(0, size, 512):
        where = slice(y, y + 512)
        a, b = color[where].astype(np.int16).sum(-1), closed[where].astype(np.int16).sum(-1)
        some = np.repeat(np.repeat(near[y // r:(y + 512) // r], r, 0), r, 1)
        dark = np.clip((b - a) / np.maximum(b, 30) / 0.36, 0, 1) * some
        line[where] = (255 * dark).astype(np.uint8)
        color[where] = np.where(some[..., None], closed[where], color[where])
    del closed, near, raised
    small = line[::2, ::2]
    for a, b in ((1, 0), (0, 1), (1, 1)):
        small = np.maximum(small, line[a::2, b::2])
    rough_line = small.reshape(n, 2, n, 2).max((1, 3)) > 110
    half = rough_line.reshape(n // 2, 2, n // 2, 2).max((1, 3)) | ~full.reshape(n // 2, 2, n // 2, 2).any((1, 3))
    tone = blur(np.repeat(np.repeat(panels(half, seed), 2, 0), 2, 1), 1)
    # Yüzeyin yerinden hesaplanan kir; hepsi kaba ızgarada
    up, side = N[..., 2], np.abs(N[..., 1])
    across = np.where(np.abs(up) > 0.6, P[..., 1], P[..., 2] + 40)
    wash = np.stack([P[..., 0] / 1.5, across / 0.045, np.zeros_like(across)], -1)
    fine = np.stack([P[..., 0] / 0.7, across / 0.016, np.ones_like(across)], -1)
    streak = smooth(0.15, 0.85, 0.65 * noise3(wash, 1.0, 1, False) + 0.45 * noise3(fine, 1.0, 2, False)) * smooth(-0.35, 0.5, noise3(P, 1.3, 3))
    grime = smooth(-0.3, 0.8, noise3(P, 0.7, 4)) * smooth(0.25, -0.75, up)          # karın: yağ ve hidrolik
    fade = np.clip(0.8 * smooth(0.1, 0.95, up) + 0.22 * noise3(P, 1.1, 5), 0, 1)     # sırt: güneş
    cloud = 0.6 * noise3(P, 1.9, 6) + 0.4 * noise3(P, 0.42, 7)
    dusty = smooth(0.4, 1.0, up) * smooth(-0.1, 0.8, noise3(P, 0.5, 8))
    lead = smooth(0.75, 0.97, N[..., 0])                                              # ön kenar: sıyrık
    soot = np.zeros((n, n), np.float32)
    for at, r0, back in spots(("M_NozulPetal", "M_NozulIc", "M_YanmaOdasi")):        # jet lülesinin çevresi
        d = np.hypot(P[..., 1] - at[1], P[..., 2] - at[2])
        soot = np.maximum(soot, 0.75 * smooth(back + 2.3 + 2 * r0, back + 0.2, P[..., 0]) * smooth(2.6 * r0, 1.0 * r0, d))
    for at, r0, back in spots(("M_EgzozMetal", "M_Egzoz")):                          # yandan çıkan egzozun arkası
        if r0 < 0.45:
            t = (back + 0.2 - P[..., 0]) / 4.5
            d = np.hypot(P[..., 1] - at[1], P[..., 2] - at[2])
            soot = np.maximum(soot, 0.8 * smooth(-0.03, 0.05, t) * np.clip(1 - t, 0, 1) ** 1.3 * np.exp(-(d / (1.5 * r0 + 0.35 * np.clip(t, 0, 1))) ** 2))
    soot = np.clip(soot * (0.75 + 0.5 * noise3(P * (0.3, 1, 1), 0.2, 9)) * (0.45 + 0.55 * age), 0, 0.9)
    wave = 0.55 * noise3(P, 0.45, 10) + 0.35 * noise3(P, 0.21, 11)
    dirty = np.clip(0.55 + 0.7 * noise3(P, 0.9, 12), 0.12, 1.2)                      # çizgiler her yerde aynı koyulukta değildir
    # Renk çarpanı ve üstüne binen renk
    keep = (1 + (0.035 + 0.055 * age) * tone + 0.085 * age * cloud) * (1 - 0.40 * age * streak) * (1 - 0.40 * age * grime)
    veil = np.clip(0.18 * age * fade + 0.14 * age * dusty, 0, 1)
    base_rough = pixels(files["R"])[1]
    base_rough = float(np.median(base_rough[..., 0] if base_rough.ndim == 3 else base_rough)) / 255
    rough = np.clip(spec["rough"] + 0.4 * (base_rough - 0.45) + 0.10 * age * fade + 0.13 * age * cloud + 0.12 * age * dusty - 0.10 * age * streak - 0.12 * age * grime + 0.30 * soot + 0.05 * tone, 0.14, 0.95)
    rng = np.random.default_rng(seed)
    grain, blot = rng.random((n * 2 + 4, n * 2 + 4), np.float32), rng.random((n + 4, n + 4), np.float32)
    normal_size = size // 2  # depodaki kadar
    out_c, out_r, height = np.empty((size, size, 3), np.uint8), np.empty((size // 2, size // 2), np.uint8), np.empty((normal_size, normal_size), np.float32)
    veil_ink, bare = np.array((0.40, 0.385, 0.35), np.float32), np.array((0.30, 0.295, 0.28), np.float32)
    step = 512
    for y in range(0, size, step):
        rows, a, b = slice(y, y + step), max(0, y // K - 2), min(n, (y + step) // K + 2)

        def big(m):
            return grow(m[a:b], ((b - a) * K, size), K)[y - a * K:y - a * K + step]
        groove = line[rows].astype(np.float32) / 255
        low, high = max(0, y - 8), min(size, y + step + 8)
        around = blur(line[low:high].astype(np.float32) / 255, 5)[y - low:y - low + step]
        speck = 0.5 * grow(grain[y // 2:y // 2 + step // 2 + 2], (step + 4, size), 2)[:step] + 0.5 * grow(blot[y // K:y // K + step // K + 2], (step + 8, size), K)[:step]
        dirt, sooty = big(dirty), big(soot)
        c = LINEAR[color[rows]]
        k = big(keep) * (1 - (1 - 0.5 * dense) * groove ** 1.4 * np.clip(dirt, 1 - 0.65 * dense, 1)) * (1 - (0.10 + 0.40 * age) * np.clip(around, 0, 0.6) * dirt) * (1 + 0.07 * (0.4 + 0.6 * age) * (speck - 0.5))
        c *= k[..., None]
        v = big(veil)[..., None]
        grey = c.mean(-1, keepdims=True)
        c = c * (1 - v) + (0.55 * grey + 0.45 * veil_ink * np.clip(grey * 2.2, 0.15, 1)) * 1.12 * v
        chip = smooth(0.70, 0.80, speck) * np.clip(dense ** 2 * age * (0.55 * big(lead) + 0.9 * around * smooth(0.6, 1.1, dirt)), 0, 0.8)
        c = c * (1 - chip[..., None]) + bare * chip[..., None]
        c = c * (1 - sooty[..., None]) + np.array((0.016, 0.0155, 0.015), np.float32) * sooty[..., None]
        out_c[rows] = SRGB[(np.clip(c, 0, 1) * 8191).astype(np.uint16)]
        rr = big(rough) + 0.10 * groove + 0.05 * age * (speck - 0.5) - 0.15 * chip
        out_r[y // 2:(y + step) // 2] = np.clip(255 * rr.reshape(step // 2, 2, size // 2, 2).mean((1, 3)), 30, 250).astype(np.uint8)
        hh = -1.0 * groove - 0.10 * chip + (0.10 + 0.40 * age) * big(wave) * 1.4 + 0.03 * speck
        height[slice(y * normal_size // size, (y + step) * normal_size // size)] = hh.reshape(step // 2, 2, size // 2, 2).mean((1, 3))
    if wide > 1:
        out_c = out_c.reshape(-1, wide, size, 3).mean(1).round().astype(np.uint8)
        out_r, height = out_r.reshape(-1, wide, size // 2).mean(1).round().astype(np.uint8), height.reshape(-1, wide, normal_size).mean(1)
    slope = 0.0016 * metre * K * normal_size / size
    normal = np.empty((*height.shape, 3), np.uint8)
    for y in range(0, len(height), step):
        low, high = max(0, y - 2), min(len(height), y + step + 2)
        gy, gx = np.gradient(height[low:high])
        nx, ny = (-gx * slope)[y - low:y - low + step], (gy * slope)[y - low:y - low + step]
        q = 1 / np.sqrt(nx * nx + ny * ny + 1)
        normal[y:y + step] = np.clip(np.round(127.5 + 127.5 * np.stack([nx * q, ny * q, q], -1)), 0, 255).astype(np.uint8)
    os.makedirs(folder, exist_ok=True)
    for tag, data in (("C", out_c), ("R", out_r), ("N", normal)):
        write_png(os.path.join(folder, os.path.splitext(os.path.basename(files[tag]))[0] + ".png"), data)
    return metre * K


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out, store = os.path.abspath(args[0]), os.path.abspath(args[1])
    h = hashlib.md5()
    for used in (__file__, os.path.join(HERE, "kabuk.py")):
        with open(used, "rb") as f:
            h.update(f.read())
    for name in args[2:]:
        path = next(iter(glob.glob(os.path.join(store, "02_Hava_Araclari", "**", name + ".blend"), recursive=True)), None)
        if not path or f"{os.sep}Helikopterler{os.sep}" in path or f"{os.sep}Dronelar{os.sep}" in path:
            continue
        folder = os.path.join(out, "Boya", name)
        mark, own = os.path.join(folder, "ozet.txt"), h.copy()
        own.update(str(os.path.getsize(path)).encode())
        if os.path.isfile(mark) and open(mark, encoding="ascii").read() == own.hexdigest():
            continue
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
        if "M_Boya" not in bpy.data.materials:
            continue
        kind = os.path.relpath(path, os.path.join(store, "02_Hava_Araclari")).split(os.sep)[0]
        metre = paint(name, folder, KINDS.get(kind, OTHER))
        if metre:
            with open(mark, "w", encoding="ascii") as f:
                f.write(own.hexdigest())
            print(f"URETILDI boya {name}: metrede {metre:.0f} piksel")


if __name__ == "__main__":
    main()
