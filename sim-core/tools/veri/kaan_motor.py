"""KAAN motorunun itki tablosunu üretir: data/jet_engine/kaan_motor.json

KAAN'ın F110-GE-129 motorunun irtifa-Mach tablosu yayımlanmamıştır. NASA TP-1538'deki F-16 motorunun tablosu,
iki motorun yayımlanan tezgâh itkileri oranında büyütülür. Kullanım: python tools/veri/kaan_motor.py (sim-core içinden)
"""
import json

DRY = 76.3 / 65.3    # kN: F110-GE-129 / F100-PW-200, kuru
MAX = 131.0 / 106.0  # kN: art yakıcılı

with open("data/jet_engine/f16_motor.json", encoding="utf8") as f:
    f16 = json.load(f)


def scaled(name, factor):
    table = f16[name]
    rows = ",\n".join("      " + json.dumps([round(v * factor) for v in row]) for row in table["values"])
    return (f'  "{name}": {{\n    "inputs": {json.dumps(table["inputs"])},\n    "points": {json.dumps(table["points"])},\n'
            f'    "values": [\n{rows}\n    ]\n  }}')


SOURCE = "NASA TP-1538'deki F-16 motoru tablosu, yayımlanan tezgâh itkileri oranında büyütüldü ({}); KAAN ölçümü değildir"
sources = {
    "thrust_idle_n": SOURCE.format("76,3 / 65,3 kN"),
    "thrust_dry_n": SOURCE.format("76,3 / 65,3 kN"),
    "thrust_max_n": SOURCE.format("131 / 106 kN"),
}
lines = [
    '  "id": "kaan_motor"',
    '  "extends": "f16_motor"',
    '  "display_name": "F110-GE-129 boyutunda art yakıcılı turbofan"',
    '  "note": "tools/veri/kaan_motor.py üretir, elle değiştirilmez. Tek motorun değerleridir."',
    scaled("thrust_idle_n", DRY), scaled("thrust_dry_n", DRY), scaled("thrust_max_n", MAX),
    '  "sources": {\n' + ",\n".join(f'    "{k}": {json.dumps({"status": "estimated", "source": v}, ensure_ascii=False)}' for k, v in sources.items()) + "\n  }",
]
with open("data/jet_engine/kaan_motor.json", "w", encoding="utf8", newline="\n") as out:
    out.write("{\n" + ",\n".join(lines) + "\n}\n")
