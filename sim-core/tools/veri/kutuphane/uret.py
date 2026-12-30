"""Kütüphane türlerinin veri dosyalarını yazar.

python tools/veri/kutuphane/uret.py             bütün türler
python tools/veri/kutuphane/uret.py --ayarla    önce yayımlanan azami hızı veren sürüklemeyi arar (build/Release/denge.exe ister)

ayar.json aramanın sonucudur; elle değiştirilmez.
"""
import copy
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import helikopter  # noqa: E402
import helikopter_turleri  # noqa: E402
import insansiz  # noqa: E402
import kara  # noqa: E402
import kara_turleri  # noqa: E402
import ortak  # noqa: E402
import ucak  # noqa: E402
import ucak_turleri  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DATA = os.path.join(ROOT, "data")
TUNING = os.path.join(HERE, "ayar.json")
RANGE = {"wave": (0.02, 4.0), "tr": (0.95, 1.6), "cd0": (0.008, 0.09), "critical_mach": (0.55, 0.93), "drag": (0.2, 12.0)}
UNMANNED = {t["id"] for t in [insansiz.TB2] + insansiz.TYPES}
TUNED = ucak_turleri.TYPES + [insansiz.TB2] + insansiz.TYPES + helikopter_turleri.TYPES


def write_aircraft(tuning):
    for t in TUNED:
        t = copy.deepcopy(t)
        key = t["check"]["tune"]
        place = t["engine"]["extra"] if key == "tr" else t
        place[key] = tuning.get(t["id"], place.get(key, 1.0))
        if t["id"] == "tb2":
            insansiz.tb2(DATA, t)
        elif t["id"] in UNMANNED:
            insansiz.write(DATA, t)
        else:
            (helikopter if key == "drag" else ucak).write(DATA, t)


def target(check):
    speed = check.get("speed") or check["mach"] * 340.294 * ortak.atmosphere(check["altitude"])[0] ** 0.5
    return [str(check["altitude"]), f"{speed:.3f}"]


def tune():
    """Bütün uçaklarda aynı anda ikiye bölme: tam gaz, yayımlanan hızda düz uçuşa ancak yetmelidir."""
    types = {t["id"]: t["check"] for t in TUNED}
    span = {name: list(RANGE[c["tune"]]) for name, c in types.items()}
    middle = {}
    for _ in range(13):
        middle = {name: (low + high) / 2 for name, (low, high) in span.items()}
        write_aircraft(middle)
        ask = [x for name, c in types.items() for x in [name, *target(c)]]
        out = subprocess.run([os.path.join(ROOT, "build", "Release", "denge.exe"), DATA, *ask], capture_output=True, text=True, encoding="utf8")
        if out.returncode:
            sys.exit(out.stderr)
        for line in out.stdout.splitlines():
            name, trimmed, throttle, alpha = line.split()
            enough = float(throttle) < 1 and trimmed == "1"  # gaz artıyorsa daha çok sürükleme kaldırır
            more_is_draggier = types[name]["tune"] not in ("critical_mach", "tr")
            span[name][0 if enough == more_is_draggier else 1] = middle[name]
    middle = {name: s[1 if types[name]["tune"] in ("critical_mach", "tr") else 0] for name, s in span.items()}  # yeten taraf
    for name, value in middle.items():
        low, high = RANGE[types[name]["tune"]]
        if value < low * 1.01 or value > high * 0.99:
            print(f"UYARI {name}: {types[name]['tune']} aralığın ucunda ({value:.4f})")
    print(out.stdout)
    # Yuvarlama ve rotorun tutunma sınırı dengeyi bozmasın diye yeten tarafa küçük bir pay bırakılır.
    share = {"critical_mach": 1.0002, "tr": 1.0002, "drag": 0.995}
    return {name: round(value * share.get(types[name]["tune"], 0.9998), 6) for name, value in middle.items()}


def write_expectations():
    """tests/test_library.cpp'nin okuduğu beklentiler: her tür ve yayımlanan azami hızı."""
    rows = []
    for t in TUNED:
        altitude, speed = target(t["check"])
        row = {"id": t["id"], "kind": "uav" if t["id"] in UNMANNED else "helicopter" if t["check"]["tune"] == "drag" else "plane", "altitude_m": float(altitude), "speed_mps": float(speed)}
        if row["kind"] == "plane":
            mass, lift = t["empty"] + t["fuel"] + 100, 0.85 if t["kind"] == "fighter" else 0.88 * t["cl_max"]
            stall = (2 * mass * ortak.G / (1.225 * t["area"] * lift)) ** 0.5
            flap = t["flap"]["cl"] if t.get("flap") else 0
            row.update(stall_mps=round(stall, 1), stall_flaps_mps=round(stall * (lift / (lift + 0.85 * flap)) ** 0.5, 1), flaps=bool(flap))
        if row["kind"] == "uav" and "takeoff" in t:
            slowest = (2 * t["takeoff"] * ortak.G / (1.225 * t["area"] * t["cl_max"])) ** 0.5
            row["cruise_mps"] = round(min(0.65 * float(speed), 1.7 * slowest), 1)  # rota denemesi dar bir karedir, hızlı uçak yavaş uçurulur
            radius = row["cruise_mps"] ** 2 / (ortak.G * math.tan(0.8 * math.radians(t["limits"][1]))) if "limits" in t else 0
            row["corner_m"] = round(max(200, 0.45 * radius))  # uçak köşeyi dönüş yarıçapıyla keser: kestiği pay yarıçapın 0,41'i
        rows.append(row)
    rows.append({"id": "mavic3pro", "kind": "drone", "altitude_m": 0, "speed_mps": 21})
    rows += [{"id": t["id"], "kind": "tracked" if t["tracked"] else "wheeled", "altitude_m": 0, "speed_mps": round(t["speed"], 3)} for t in kara_turleri.TYPES]
    with open(os.path.join(ROOT, "tests", "kutuphane.json"), "w", encoding="utf8", newline="\n") as f:
        f.write("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n")
    return len(rows)


if __name__ == "__main__":
    if "--ayarla" in sys.argv:
        result = tune()
        with open(TUNING, "w", encoding="utf8", newline="\n") as f:
            json.dump(result, f, indent=1)
            f.write("\n")
        ortak.WRITTEN.clear()
    tuning = json.load(open(TUNING, encoding="utf8")) if os.path.exists(TUNING) else {}
    write_aircraft(tuning)
    insansiz.mavic(DATA)
    for t in kara_turleri.TYPES:
        kara.write(DATA, t)
    print(f"{write_expectations()} tür, {len(ortak.WRITTEN)} dosya yazıldı")
