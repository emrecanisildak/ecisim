# Farların ışık dağılımı (IES). Gerçek bir far her yöne eşit ışık vermez: yakındaki yere az, ufka çok ışık düşer,
# kısa farın üst kenarı keskindir. Eğriler tipik biçimlerdir, belirli bir farın ölçümü değildir.
# Unreal içinde çalışır, `modelleri_aktar.py` kullanır.
import math
import os

import unreal

import malzemeler

VERTICAL = [0.5 * i for i in range(0, 41)] + [21 + i for i in range(0, 20)] + [45, 50, 55, 60, 70, 80, 90]  # ışığın ekseninden
AROUND = [5 * i for i in range(0, 73)]


def bell(x, width):
    return math.exp(-0.5 * (x / width) ** 2)


def dipped(side, up):
    """Kısa far, sağdan akan trafik: solda ufkun hemen altında biter, sağda 15 derece yükselir."""
    edge = -0.6 + min(max(side, 0) * math.tan(math.radians(15)), 1.6)
    if up > edge:
        return 0.012 * bell(side, 25) + bell(side, 9) * math.exp(-(up - edge) / 0.25)
    below = edge - up
    return bell(side, 9) * math.exp(-below / 1.8) + 0.16 * bell(side, 24) * math.exp(-below / 5)


def main_beam(side, up):
    return bell(side, 3.5) * bell(up, 2) + 0.12 * bell(side, 16) * bell(up, 4.5)


def landing(side, up):
    return bell(side, 4.5) * bell(up, 4) + 0.001 * bell(math.hypot(side, up), 25)


def taxi(side, up):
    """Yana geniş, dikeyde dar; ışığın ekseni ufka yakın tutulur."""
    return bell(side, 17) * (bell(up, 3) if up > 0 else math.exp(up / 2.4)) + 0.003 * bell(math.hypot(side, up), 30)


PROFILES = {"P_KisaFar": dipped, "P_UzunFar": main_beam, "P_InisFari": landing, "P_TaksiFari": taxi}


def text(shape):
    rows = []
    for around in AROUND:
        turn = math.radians(around)
        row = []
        for off in VERTICAL:
            tilt = math.radians(off)
            # Unreal'da yatay açının sıfırı ışığın solu, 270 derecesi üstüdür.
            right, up, ahead = -math.sin(tilt) * math.cos(turn), -math.sin(tilt) * math.sin(turn), math.cos(tilt)
            row.append(max(shape(math.degrees(math.atan2(right, ahead)), math.degrees(math.asin(up))), 0))
        rows.append(row)
    # Unreal en parlak yönü 1 sayar; açısal ızgara tepeyi kaçırmasın diye ölçek de ızgaradan alınır.
    scale = 10000 / max(max(row) for row in rows)
    lines = ["IESNA:LM-63-2002", "[TEST] ecisim", "TILT=NONE", f"1 -1 1 {len(VERTICAL)} {len(AROUND)} 1 2 0 0 0", "1 1 100",
             " ".join(f"{v:g}" for v in VERTICAL), " ".join(f"{v:g}" for v in AROUND)]
    return "\n".join(lines + [" ".join(f"{v * scale:.2f}" for v in row) for row in rows]) + "\n"


def build(folder):
    for name, shape in PROFILES.items():
        path, content = f"{malzemeler.MASTERS}/{name}", text(shape)
        digest = malzemeler.signature(content)
        if malzemeler.unchanged(path, digest):
            continue
        file = os.path.join(folder, name + ".ies")
        with open(file, "w", encoding="ascii", newline="\n") as f:
            f.write(content)
        task = unreal.AssetImportTask()
        task.filename, task.destination_path, task.destination_name = file, malzemeler.MASTERS, name
        task.automated, task.save, task.replace_existing = True, True, True
        malzemeler.tools.import_asset_tasks([task])
        profile = unreal.load_asset(path)
        if not isinstance(profile, unreal.TextureLightProfile):
            raise RuntimeError(f"{name}: ışık profili alınamadı ({profile})")
        malzemeler.stamp(profile, digest)
        unreal.log(f"AKTARILDI ışık profili: {name}")
