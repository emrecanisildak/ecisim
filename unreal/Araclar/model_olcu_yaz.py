# Yeni gövdelerin tekerlek, motor ve kuyruk yerlerini çekirdeğin okuduğu ölçü dosyasına geçirir (sim-core/tools/veri/kutuphane/model_olcu.json).
#   python model_olcu_yaz.py <tür> ...
# Ölçüler gorsel_olcu.json'dan (gorsel_olc.py) gelir; hangi kemik ve parçaların yazılacağı türün eski satırıdır, yeni türde adına göre seçilir.
import json
import os
import re
import sys

sys.dont_write_bytecode = True
from gorsel_uret import CORE, HELICOPTERS, PLANES, SIZES, UNMANNED

HEADS, PARTS = r"(Fan|Turbine|Prop|Turret|Camera|Rotor|TailRotor|Store(In|Mid|Out))\d?(_L|_R)?", r"(Petal01|Elevon2_L|Aileron_L|Flap_L|Rudder(_L)?|Ruddervator_L|Elevator_L|Stab_L|Canard_L|Canopy)"

path = os.path.join(CORE, "tools", "veri", "kutuphane", "model_olcu.json")
with open(path, encoding="utf-8") as f:
    raw = f.read()
data = json.loads(raw)
for id in sys.argv[1:]:
    model = {**PLANES, **UNMANNED, **HELICOPTERS}[id]
    m = SIZES[model]
    old = data["types"].get(id) or {"heads": [b for b in m["bones"] if re.fullmatch(HEADS, b)], "parts": [b for b in m["parts"] if re.fullmatch(PARTS, b)], "wheels": {}}
    new = {"model": model, "box": m["box"], "wheels": {}}
    for b, at in m["bones"].items():
        if "Wheel" in b:
            low, high = m["parts"][b]
            new["wheels"][b] = [at[0], at[1], round((high[2] - low[2]) / 2, 3)]
    for part, source in (("heads", m["bones"]), ("parts", m["parts"])):
        if part in old:
            want = ["Elevator_L" if b == "Stab_L" and b not in source else b for b in old[part]]  # eskiden bütünü dönen kuyruk gerçekte iki parçaysa
            lost = [b for b in want if b not in source]
            assert not lost, (id, "yeni gövdede yok", lost)
            new[part] = {b: source[b] for b in want}
    for b, (x, y, r) in new["wheels"].items():
        x0, y0, r0 = old["wheels"].get(b, (0, 0, 0))
        if not b.endswith("_R"):
            print(id, b, "x %+.2f -> %+.2f  y %.2f -> %.2f  r %.2f -> %.2f" % (x0, x, y0, y, r0, r))
    data["types"][id] = new
with open(path, "w", encoding="utf-8", newline="\n") as f:
    f.write("{\n" + f'"note": {json.dumps(data["note"], ensure_ascii=False)},\n"types": {{\n' + ",\n".join(json.dumps(k) + ": " + json.dumps(v) for k, v in data["types"].items()) + "\n}\n}\n")
