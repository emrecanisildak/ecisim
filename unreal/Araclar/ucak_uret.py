# Savaş uçaklarının dışını gerçek ölçüleriyle baştan çizer: gövde, hava alığı, kanat, kuyruk, lüle, iniş takımı ve onların klipleri.
# Kokpitin içi (koltuk, panel, konsol) ../Kaynak'tan, eski depo modellerinden ayrılan parçalardan alınır, donanımını kokpit_donat.py takar.
#   blender -b --factory-startup --python ucak_uret.py -- <Saved/Uretilen> <Kaynak> [ad ...] [--taslak | --klip]
# Çıktı: Uretilen/Govde/<ad>/ (blend, FBX, doku, klipler). --taslak boyasız ve FBX'siz hızlı çizim; --klip çizili modelin yalnız kliplerini yeniler.
import hashlib
import importlib
import os
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bicim  # noqa: E402
import govde_ortak  # noqa: E402
import kabuk  # noqa: E402
import ucak_ortak  # noqa: E402


BARE = {"A10_01", "ANKA_01", "AKSUNGUR_01", "B737_01", "C295_01", "CL415_01", "CRJ900_01", "E7T_01", "HavaYolu_KLM", "PC12_01", "TB2_01", "TB3_01"}  # ana tekerleği uçuşta da açıkta


def models():
    found = {}
    for file in sorted(f[:-3] for f in os.listdir(HERE) if f.startswith("ucak_") and f.endswith(".py") and f not in ("ucak_ortak.py", "ucak_genel.py", "ucak_uret.py", "ucak_boya.py")):
        module = importlib.import_module(file)
        data = os.path.join(HERE, file + ".json")
        shared = [os.path.join(HERE, "ucak_genel.py")] if hasattr(module, "Surface") else []  # tabloyla çizilenler
        shared += [os.path.join(HERE, "ucak_ek.py")] if hasattr(module, "open_wells") else []
        shared += [os.path.join(HERE, "ucak_buyuk.py")] if hasattr(module, "Big") else []
        shared += [os.path.join(HERE, "ucak_yolcu.py")] if hasattr(module, "marks") and file != "ucak_yolcu" else []
        shared += [os.path.join(HERE, "ucak_yolcu.py"), os.path.join(HERE, "ucak_nakliye.py")] if hasattr(module, "transport") and file != "ucak_nakliye" else []
        found.update({name: (make, [module.__file__] + shared + ([data] if os.path.isfile(data) else [])) for name, make in module.MODELS.items()})
    return found


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    draft, only_clips = "--taslak" in args, "--klip" in args
    args = [a for a in args if a not in ("--taslak", "--klip")]
    out, store = os.path.abspath(args[0]), os.path.abspath(args[1])
    known = models()
    for name in args[2:] or known:
        if name not in known:
            continue
        make, files = known[name]
        folder = os.path.join(out, "Govde", name)
        h = hashlib.md5()
        for used in (*files, ucak_ortak.__file__, govde_ortak.__file__, kabuk.__file__, bicim.__file__):
            with open(used, "rb") as f:
                h.update(f.read())
        mark = os.path.join(folder, "ozet.txt")
        if not draft and not only_clips and os.path.isfile(mark) and open(mark, encoding="ascii").read() == h.hexdigest():
            continue
        shape = make(store)
        painted = None if draft or only_clips else shape["paint"](shape, folder, name)
        for door in shape.get("doors", ()):
            door.open(painted)
        os.makedirs(folder, exist_ok=True)
        if not shape.get("tilt"):
            sys.modules["ucak_genel"].settle(name in BARE)
        if shape.get("moves"):
            shape["moves"](folder)
        if only_clips:
            # Aynı kemik ağacı kurulur, model dosyasına dokunulmaz.
            rig = govde_ortak.skeleton(name, shape.get("tilt"))
            bpy.context.scene.unit_settings.scale_length = 0.01
            rig.data.transform(Matrix.Scale(100, 4))
        count = {} if only_clips else govde_ortak.save(name, folder, draft, painted, shape.get("tilt"))
        if not draft:
            for clip, make_clip in shape.get("clips", {}).items():
                ucak_ortak.export_clip(make_clip(), os.path.join(folder, "FBX", f"A_{name}_{clip}.fbx"))
            with open(mark, "w", encoding="ascii") as f:
                f.write(h.hexdigest())
        print(f"URETILDI {name}: {sum(count.values())} üçgen, {len(govde_ortak.bones) + 1} kemik; en çok {sorted(count.items(), key=lambda t: -t[1])[:8]}")


if __name__ == "__main__":
    main()
