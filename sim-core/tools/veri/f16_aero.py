"""NASA TP-1538'in F-16 aerodinamik tablolarını data/aero/f16.json dosyasına çevirir.

Kullanım: python f16_aero.py <F16AeroData.h5> <çıktı.json>      (gereken paketler: h5py, numpy)

F16AeroData.h5: https://github.com/isrlab/F16Model.jl (MIT). Raporun taranmış tablolarının sayısal kopyasıdır.
Kopya rapordan üç yerde ayrılır. Hepsinde rapor esas alındı (https://ntrs.nasa.gov/citations/19800005879):
  1. Kopyada ölçüm asimetrisi durur. Rapor yanal tablolardan β = 0 değerini çıkarmıştır.
  2. Cmq, Cnr, Cnp ve Clp sütunları yüksek hücum açısında farklıdır; raporun sütunları aşağıda elle yazıldı.
  3. Hava freni ve ΔCm,ds tabloları kopyada yoktur; onlar da rapordan okundu.
"""
import json
import sys

import h5py
import numpy as np

source, target = sys.argv[1:3]
file = h5py.File(source, "r")
raw = lambda name: np.array(file[name]).ravel()

A = raw("alpha1")      # 20 değer, -20 … 90
A_LEF = raw("alpha2")  # 14 değer, -20 … 45
B = raw("beta1")       # 19 değer, -30 … 30
DH5, DH3 = raw("dh1"), raw("dh2")
B0 = list(B).index(0)


def table(name, alphas=A, deflections=None):
    """[alpha][beta] veya [alpha][beta][stabilator]"""
    if deflections is None:
        return raw(name).reshape(len(B), len(alphas)).T
    return raw(name).reshape(len(deflections), len(B), len(alphas)).transpose(2, 1, 0)


# Rapordan okunan sütunlar (alpha sırası A ile aynı), basılı sayfa 51, 58, 65-67, 81, 82, 91.
CX_SB = [-.0101, -.0101, -.0101, -.0101, -.0101, -.0358, -.0790, -.1227, -.1827, -.1892, -.1988, -.2000, -.1874, -.1673,
         -.1476, -.1310, -.1279, -.1325, -.1250, -.1250]
CZ_SB = [-.3858, -.3858, -.3858, -.3858, -.3858, -.2685, -.3021, -.4248, -.2094, -.0969, .0438, .0947, .0014, -.0097,
         -.0153, -.0520, -.0010, -.0202, -.0369, -.0369]
CM_SB = [-.0034, -.0034, -.0034, -.0034, -.0034, .0289, .0215, .0122, .0241, .0263, -.0163, -.0428, -.0704, -.0844,
         -.0789, -.0603, -.0450, -.0578, -.0107, -.0107]
CMQ = [-6.84, -6.84, -6.84, -3.42, -5.48, -5.45, -6.02, -6.70, -5.69, -6.00, -6.20, -6.40, -6.60, -6.00, -5.50, -5.00,
       -4.50, -3.50, -5.60, -4.04]
CNR = [-.517, -.517, -.517, -.461, -.414, -.397, -.373, -.455, -.550, -.582, -.595, -.637, -1.02, -.840, -.541, -.350,
       -.350, -.070, -.150, -.150]
CNP = [-.0006, -.0006, -.0006, .0424, -.0075, -.0214, -.0320, -.0320, .0500, .1500, .1300, .1580, .2400, .1500, 0,
       -.2000, -.3000, .1500, 0, 0]
CLP = [-.366, -.366, -.366, -.377, -.345, -.434, -.408, -.388, -.329, -.294, -.230, -.210, -.120, -.100, -.100, -.120,
       -.140, -.100, -.150, -.200]
DH7 = [-25, -10, 0, 10, 15, 20, 25]
CM_DS = [[0] * 7] * 11 + [
    [0, 0, 0, 0, -.0113, -.0132, 0], [0, .01, .01, .02, .0041, .0297, .0254], [.048, .057, .064, .07, .0706, .0506, .0407],
    [.039, .054, .105, .075, .0792, .0747, .0822], [0, .025, .075, .04, .0416, .05, .0583],
    [.084, .08, .106, .1, .0886, .0776, .0785], [.099, .075, .132, .02, .02875, .0361, .0468],
    [.02, .01, .05, 0, .0218, -.0251, -.021], [0, .01, .04, 0, -.03445, -.0378, -.0378]]

terms = []


def add(name, axis, inputs, points, values, factors=(), scale=None):
    term = {"name": name, "axis": axis}
    if scale is not None:
        term["scale"] = scale
    if factors:
        term["factors"] = list(factors)
    term["table"] = {"inputs": inputs, "points": [np.asarray(p, float).tolist() for p in points],
                     "values": np.round(np.asarray(values, float), 5).tolist()}
    terms.append(term)


REST = "leading_edge_flap_rest"  # raporda (1 - δlef/25): flap toplandıkça 1'e gider
ab, ab_dh = ["alpha_deg", "beta_deg"], ["alpha_deg", "beta_deg", "stabilator_deg"]

# Boyuna katsayılar
eta = raw("_eta_el")
for axis, name in (("x", "Cx"), ("z", "Cz"), ("m", "Cm")):
    base = table("_" + name, A, DH5)
    if name == "Cm":
        base = base * eta  # kuyruk verimi düğümlerde çarpıldı
    lef = table(f"_{name}_lef", A_LEF) - table("_" + name, A, DH5)[:len(A_LEF), :, list(DH5).index(0)]
    add(name.lower(), axis, ab_dh, [A, B, DH5], base)
    add(name.lower() + "_lef", axis, ab, [A_LEF, B], lef, [REST])
add("cx_speedbrake", "x", ["alpha_deg"], [A], CX_SB, ["speedbrake_deg"], 1 / 60)
add("cz_speedbrake", "z", ["alpha_deg"], [A], CZ_SB, ["speedbrake_deg"], 1 / 60)
add("cm_speedbrake", "m", ["alpha_deg"], [A], CM_SB, ["speedbrake_deg"], 1 / 60)
add("cxq", "x", ["alpha_deg"], [A], raw("_Cxq"), ["q_hat"])
add("czq", "z", ["alpha_deg"], [A], raw("_Czq"), ["q_hat"])
add("cmq", "m", ["alpha_deg"], [A], CMQ, ["q_hat"])
for name in ("Cxq", "Czq", "Cmq"):
    add(name.lower() + "_lef", name[1], ["alpha_deg"], [A_LEF], raw(f"_delta{name}_lef"), ["q_hat", REST])
add("cm_offset", "m", ["alpha_deg"], [A], raw("_deltaCm"))
add("cm_deep_stall", "m", ["alpha_deg", "stabilator_deg"], [A, DH7], CM_DS)

# Yanal katsayılar
for axis, name in (("y", "Cy"), ("n", "Cn"), ("l", "Cl")):
    if name == "Cy":
        base = table("_Cy")
        neutral = base
        printed = base - base[:, [B0]]
        add("cy", axis, ab, [A, B], printed)
    else:
        base = table("_" + name, A, DH3)
        neutral = base[:, :, list(DH3).index(0)]
        printed = base - base[:, [B0], :]
        add(name.lower(), axis, ab_dh, [A, B, DH3], printed)
        printed = printed[:, :, list(DH3).index(0)]
    lef = table(f"_{name}_lef", A_LEF)
    n = len(A_LEF)
    add(name.lower() + "_lef", axis, ab, [A_LEF, B], (lef - lef[:, [B0]]) - printed[:n], [REST])
    aileron = table(f"_{name}_a20") - neutral
    add(name.lower() + "_aileron", axis, ab, [A, B], aileron, ["aileron_deg"], 1 / 20)
    add(name.lower() + "_aileron_lef", axis, ab, [A_LEF, B], table(f"_{name}_a20_lef", A_LEF) - lef - aileron[:n],
        ["aileron_deg", REST], 1 / 20)
    add(name.lower() + "_rudder", axis, ab, [A, B], table(f"_{name}_r30") - neutral, ["rudder_deg"], 1 / 30)
for name, printed in (("Cyr", None), ("Cyp", None), ("Cnr", CNR), ("Cnp", CNP), ("Clr", None), ("Clp", CLP)):
    rate = name[2] + "_hat"
    add(name.lower(), name[1], ["alpha_deg"], [A], raw("_" + name) if printed is None else printed, [rate])
    add(name.lower() + "_lef", name[1], ["alpha_deg"], [A_LEF], raw(f"_delta{name}_lef"), [rate, REST])
add("cn_beta_offset", "n", ["alpha_deg"], [A], raw("_deltaCnbeta"), ["beta_deg"])
add("cl_beta_offset", "l", ["alpha_deg"], [A], raw("_deltaClbeta"), ["beta_deg"])

# Basılı sayfalardan gözle okunan hücreler; dönüşüm bunları vermezse dosya yazılmaz.
by_name = {t["name"]: t["table"] for t in terms}


def cell(name, alpha, beta, dh=None):
    t = by_name[name]
    value = t["values"][t["points"][0].index(alpha)][t["points"][1].index(beta)]
    return value if dh is None else value[t["points"][2].index(dh)]


for got, printed in (
        (cell("cy", -20, -30), .3677), (cell("cy", 0, 10), -.2134), (cell("cy", 20, 15), -.2479),
        (cell("cn", -20, -30, -25), -.0633), (cell("cn", 0, 10, -25), .0393), (cell("cn", 35, 15, -25), -.0670),
        (cell("cl", -20, -30, -25), -.0060), (cell("cl", 10, 10, -25), -.0343), (cell("cl", 20, 20, -25), -.0642),
        (cell("cy_aileron", -20, 0), .0190), (cell("cy_rudder", -20, 0), .0854), (cell("cl_aileron", -20, 0), -.0226),
        (cell("cy_lef", -20, -30), .3692 - .3677), (cell("cl_aileron_lef", -20, 0), -.0233 + .0226)):
    assert abs(got - printed) < 2e-4, (got, printed)

# Raporda olmayan etkiler. Hepsi tahmindir.
estimated = [
    {"name": "cx_gear", "axis": "x", "scale": -0.02, "factors": ["gear"]},
    {"name": "cx_wave", "axis": "x", "table": {
        "inputs": ["mach"], "points": [[0.8, 0.86, 0.95, 1.05, 1.2, 1.5, 2.0]],
        "values": [0, -0.001, -0.012, -0.026, -0.025, -0.021, -0.019]}},
    {"name": "cm_neutral_point", "axis": "m", "factors": ["cz"], "table": {
        "inputs": ["mach"], "points": [[0.6, 0.8, 0.9, 1.0, 1.2, 1.6, 2.0]],
        "values": [0, 0.01, 0.03, 0.10, 0.15, 0.15, 0.13]}}]

nasa = "NASA TP-1538 (1979), Table III"
data = {
    "id": "f16",
    "display_name": "F-16, NASA TP-1538 rüzgâr tüneli verisi",
    "note": "tools/veri/f16_aero.py üretir, elle değiştirilmez. Mach 0,6 üstü ve iniş takımı sürüklemesi tahmindir. "
            "Rapordaki ΔCn,δa sütunu raporun denkleminde yer almadığı için alınmadı.",
    "area_m2": 27.87, "span_m": 9.144, "chord_m": 3.45,
    "valid_mach": [0, 0.6], "valid_alpha_deg": [-20, 90], "valid_beta_deg": [-30, 30],
    "terms": terms + estimated,
    "axis_factors": [{"name": "z", "table": {
        "inputs": ["mach"], "points": [[0.6, 0.8, 0.9, 1.05, 1.2, 1.6, 2.0]],
        "values": [1, 1.1, 1.2, 1.2, 1.1, 0.9, 0.75]}}],
    "sources": {
        **{f: {"status": "published", "source": "NASA TP-1538, Table I"} for f in ("area_m2", "span_m", "chord_m")},
        "valid_mach": {"status": "published", "source": "NASA TP-1538, basılı sayfa 32: yaklaşık Mach 0,6 altında geçerli"},
        "valid_alpha_deg": {"status": "published", "source": nasa},
        "valid_beta_deg": {"status": "published", "source": nasa},
        **{f"terms.{t['name']}": {"status": "published", "source": nasa} for t in terms},
        "terms.cx_gear": {"status": "estimated", "source": "Açık takımın sürükleme artışı; ölçüm bulunamadı"},
        "terms.cx_wave": {"status": "estimated", "source": "Ses hızı çevresindeki sürükleme artışı; ölçüm bulunamadı"},
        "terms.cm_neutral_point": {"status": "estimated", "source": "Kaldırma merkezinin sesüstünde geriye kayması, veter oranı"},
        "axis_factors.z": {"status": "estimated", "source": "Sıkıştırılabilirliğin kaldırmaya etkisi"},
    },
}


def dump(value, indent=0):
    """Sayı dizilerini tek satırda tutan JSON."""
    pad = "  " * indent
    if isinstance(value, dict):
        if not any(isinstance(v, (dict, list)) for v in value.values()):
            return json.dumps(value, ensure_ascii=False)
        return "{\n" + ",\n".join(f'{pad}  {json.dumps(k)}: {dump(v, indent + 1)}' for k, v in value.items()) + f"\n{pad}}}"
    if isinstance(value, list) and value and isinstance(value[0], (dict, list)):
        return "[\n" + ",\n".join(pad + "  " + dump(v, indent + 1) for v in value) + f"\n{pad}]"
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    if isinstance(value, list):
        return "[" + ", ".join(dump(v) for v in value) + "]"
    return json.dumps(value, ensure_ascii=False)


with open(target, "w", encoding="utf-8", newline="\n") as out:
    out.write(dump(data) + "\n")
print(f"{target}: {len(data['terms'])} terim")
