"""Kütüphane üreticisinin ortak parçaları: dosya yazımı, standart atmosfer, motor ve pervane tabloları.

İtki ve güç eğrileri Mattingly, Heiser ve Pratt'ın "Aircraft Engine Design" kitabındaki genel motor sınıfı bağıntılarıdır:
yayımlanan tezgâh değeri çarpan olarak girer. Belirli bir motorun ölçümü değildir, bu yüzden hep "estimated" yazılır.
"""
import json
import math
import os

KN, LBF, LB, HP, FT, KT = 1000.0, 4.4482216, 0.45359237, 745.69987, 0.3048, 0.514444
G = 9.80665
WRITTEN = []


def launchers(flares, chaff, salvo, together, interval):
    return [{"name": n, "count": c, "salvo": salvo, "together": together, "interval_s": interval} for n, c in (("flare", flares), ("chaff", chaff)) if c]


# Aldatıcı atıcısı taşıyan türler; savaş uçaklarınınki savas_ucagi.json şablonundadır. Sayılar yer tutucudur, gerçek donanım değildir.
DECOYS = {**{id: launchers(120, 120, 12, 2, 0.16) for id in ("c130j", "c17", "c295", "a330_mrtt", "e7t")},
          **{id: launchers(60, 30, 4, 2, 0.4) for id in ("ah64d", "t129", "uh60m", "ch47f", "ka27", "gokbey", "as550", "u28a")},
          "a10": launchers(120, 120, 6, 2, 0.3), "kizilelma": launchers(40, 40, 4, 2, 0.35), "anka3": launchers(40, 40, 4, 2, 0.35),
          **{id: [{"name": "smoke", "count": 16, "salvo": 8, "together": 8, "interval_s": 0.5}] for id in
             ("altay", "leopard2a4", "m1a2", "m60t", "m60a3", "t72", "t90m", "bmp2", "btr80", "m2a2", "zma15", "kaplan_sta", "pars_alpha", "m1126")}}


def wiki(page, what=""):
    return {"status": "published", "source": f"Wikipedia, {page}" + (f": {what}" if what else "") + " (ikincil kaynak)"}


def maker(text):
    return {"status": "published", "source": text}


def guess(text):
    return {"status": "estimated", "source": text}


def compact(value, indent=2):
    """Kısa listeler tek satırda kalır, dosya okunur olur."""
    line = json.dumps(value, ensure_ascii=False)
    if len(line) + indent <= 170 or not isinstance(value, (dict, list)) or not value:
        return line
    pad = " " * indent
    if isinstance(value, dict):
        return "{\n" + ",\n".join(pad + json.dumps(k, ensure_ascii=False) + ": " + compact(v, indent + 2) for k, v in value.items()) + "\n" + pad[2:] + "}"
    return "[\n" + ",\n".join(pad + compact(v, indent + 2) for v in value) + "\n" + pad[2:] + "]"


def rounded(value, digits=6):
    if isinstance(value, float):
        value = float(f"{value:.{digits}g}")
        return int(value) if value == int(value) and abs(value) < 1e12 else value
    if isinstance(value, dict):
        return {k: rounded(v, digits) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(v, digits) for v in value]
    return value


def save(data, kind, body):
    if kind == "entities" and body["id"] in DECOYS:
        body["decoys"] = DECOYS[body["id"]]
        body["sources"]["decoys"] = guess("Yer tutucu: sayısı ve dizisi hiçbir " + ("aracın" if DECOYS[body["id"]][0]["name"] == "smoke" else "uçağın") + " gerçek değeri değildir")
    path = os.path.join(data, kind, body["id"] + ".json")
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(compact(rounded(body)) + "\n")
    WRITTEN.append(path)


def atmosphere(h):
    """Sıcaklık, basınç ve yoğunluğun deniz seviyesine oranı."""
    if h < 11000:
        theta = 1 - 0.0065 * h / 288.15
        delta = theta ** 5.25588
    else:
        theta = 216.65 / 288.15
        delta = 0.223361 * math.exp(-(h - 11000) / 6341.62)
    return theta, delta, delta / theta


def table(values, name):
    altitudes, machs, thrust = values
    return {"inputs": ["altitude_m", "mach"], "points": [altitudes, machs], "values": [[round(thrust(h, m)) for m in machs] for h in altitudes]}


THRUST_NOTE = "Yayımlanan tezgâh itkisi × Mattingly ve diğ. genel {} eğrisi; bu motorun ölçümü değildir"


def jet_engine(name, title, kind, dry, wet=None, tr=1.05, note="", source=None, tsfc=None, tsfc_wet=5.5e-5, response=None, start=35):
    """kind: fighter (düşük baypas, art yakıcılı), turbojet, fan (yüksek baypas). dry, wet: N, deniz seviyesinde durağan."""
    altitudes = [0, 3000, 6000, 9000, 11000, 13000, 15000, 18000]
    machs = {"fighter": [0, 0.3, 0.6, 0.9, 1.1, 1.3, 1.5, 1.75, 2.0, 2.3], "turbojet": [0, 0.3, 0.6, 0.9, 1.1, 1.3, 1.5, 1.75, 2.0, 2.2],
             "fan": [0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.85, 0.95], "small_fan": [0, 0.2, 0.4, 0.6, 0.75, 0.9]}[kind]

    def total(h, m):
        theta, delta, _ = atmosphere(h)
        return theta * (1 + 0.2 * m * m), delta * (1 + 0.2 * m * m) ** 3.5

    def dry_thrust(h, m):
        t, p = total(h, m)
        over = max(t - tr, 0)
        if kind == "fighter":
            lapse = 1 - 3.8 * over / t
        elif kind == "turbojet":
            lapse = 1 - 0.16 * math.sqrt(m) - 24 * over / ((9 + m) * t)
        elif kind == "small_fan":
            lapse = 1 - 0.35 * math.sqrt(m) - 3 * over / (1.5 + m)
        else:
            lapse = 1 - 0.49 * math.sqrt(m) - 3 * over / (1.5 + m)
        return max(dry * p * lapse, 0.02 * dry * p)

    def wet_thrust(h, m):
        t, p = total(h, m)
        over = max(t - tr, 0)
        lapse = 1 - 3.5 * over / t if kind == "fighter" else 1 - 0.3 * (t - 1) - 0.1 * math.sqrt(m) - 1.5 * over / t
        return max(wet * p * lapse, dry_thrust(h, m) * 1.05)

    def idle_thrust(h, m):
        delta = atmosphere(h)[1]
        return dry * delta * (0.06 - 0.14 * min(m, 1.0))

    label = {"fighter": "düşük baypaslı turbofan", "turbojet": "turbojet", "fan": "yüksek baypaslı turbofan", "small_fan": "orta baypaslı turbofan"}[kind]
    body = {"id": name, "display_name": title,
            "note": "tools/veri/kutuphane üretir, elle değiştirilmez. " + (note or "Tek motorun değerleridir."),
            "thrust_idle_n": table((altitudes, machs, idle_thrust), name), "thrust_dry_n": table((altitudes, machs, dry_thrust), name)}
    if wet:
        body["thrust_max_n"] = table((altitudes, machs, wet_thrust), name)
        body["afterburner"] = {"rate_per_s": 5, "entry_power": 60, "exit_power": 40}
    body["response_table"] = response or ([[25, 1.0], [50, 0.1]] if kind in ("fighter", "turbojet") else [[25, 0.6], [50, 0.15]])
    body["angular_momentum_kgm2_s"] = min(217 * (dry / 65300) ** 1.25, 9000)
    tsfc = tsfc or {"fighter": 2.2e-5, "turbojet": 2.7e-5, "small_fan": 1.7e-5, "fan": 1.45e-5}[kind]
    body["start_s"] = start
    body["idle_fuel_kg_s"] = 0.05 * dry * tsfc * 1.6
    body["dry_fuel_kg_per_ns"] = tsfc
    if wet:
        body["max_fuel_kg_per_ns"] = tsfc_wet
    shape = guess(THRUST_NOTE.format(label))
    body["sources"] = {"thrust_dry_n": {"status": "estimated", "source": shape["source"] + (". Tezgâh itkisi: " + source if source else "")},
                       "thrust_idle_n": guess("Rölanti payı kaynaksız"), "response_table": guess("Motor sınıfına göre; F-16 tablosundan uyarlandı"),
                       "angular_momentum_kgm2_s": guess("F-16 motorundan itkiyle büyütüldü"), "dry_fuel_kg_per_ns": guess("Motor sınıfının alışılmış özgül tüketimi"),
                       "idle_fuel_kg_s": guess("Kaynaksız"), "start_s": guess("Kaynaksız")}
    if wet:
        body["sources"]["thrust_max_n"] = {"status": "estimated", "source": shape["source"] + (". Tezgâh itkisi: " + source if source else "")}
        body["sources"]["max_fuel_kg_per_ns"] = guess("Art yakıcının alışılmış özgül tüketimi")
        body["sources"]["afterburner"] = guess("F-16 motorununki")
    return body


def shaft_engine(name, title, power_w, prop_rpm, idle_rpm, flat_to, sfc, source, piston=False, lag=0.8, start=25, friction=None):
    """flat_to: gücün deniz seviyesindeki değerde kaldığı irtifa, m."""
    flat = atmosphere(flat_to)[2]

    def power(h):
        sigma = atmosphere(h)[2]
        if piston:
            return power_w * (1.132 * sigma - 0.132)
        return power_w * min(1, (sigma / flat) ** 0.85)
    heights = [0, 1500, 3000, 4500, 6000, 7500, 9000, 10500, 12000]
    return {"id": name, "display_name": title, "note": "tools/veri/kutuphane üretir, elle değiştirilmez.",
            "power_table": [[h, round(power(h))] for h in heights], "rated_rpm": prop_rpm, "idle_rpm": idle_rpm, "fuel_kg_per_kwh": sfc,
            "idle_fuel_kg_s": 0.08 * power_w / 3.6e6 * sfc, "lag_s": lag, "start_s": start, "friction_torque_nm": friction or min(0.02 * power_w / (prop_rpm * math.pi / 30), 4000),
            "sources": {"power_table": {"status": "estimated", "source": "Deniz seviyesi gücü: " + source + ". İrtifayla azalması " +
                                        ("Gagg-Farrar bağıntısı" if piston else f"{flat_to} m'ye kadar sabit, sonra yoğunluk^0,85")},
                        "rated_rpm": guess("Pervane milinde; motor ailesinin alışılmış pervane devri"), "fuel_kg_per_kwh": guess("Motor sınıfının alışılmış özgül tüketimi"),
                        "idle_fuel_kg_s": guess("Kaynaksız"), "friction_torque_nm": guess("Kaynaksız")}}


def propeller(name, title, diameter, blades, rpm, cruise, mass, source, clockwise=True, chord=0.075, fixed=None, pitch=(8, 60), idle_rpm=None):
    """Palin burulması seyir hızındaki akış açısını izler. chord: en geniş veter / çap. fixed: sabit hatve, 0,75R'de derece."""
    radius, omega = diameter / 2, rpm * math.pi / 30
    shape = [(0.2, 0.75), (0.35, 0.95), (0.55, 1.0), (0.75, 0.92), (0.9, 0.72), (1.0, 0.4)]
    sections = [[round(radius * r, 4), round(diameter * chord * c, 4), round(math.degrees(math.atan2(cruise, omega * radius * r)) + 3, 2), -3] for r, c in shape]
    return {"id": name, "display_name": title, "note": "tools/veri/kutuphane üretir, elle değiştirilmez.", "diameter_m": diameter, "blades": blades, "clockwise": clockwise,
            "inertia_kgm2": min(blades * mass * radius ** 2 / 3 * 1.25, 480), "sections_table": sections, "pitch_deg": [fixed, fixed] if fixed else list(pitch),
            "governor_rpm": [round(rpm * 0.8), rpm], "max_rpm": round(rpm * 1.1),
            "sources": {"diameter_m": source, "blades": source, "sections_table": guess("Bu sınıfta tipik veter; burulma seyir hızındaki akış açısından"),
                        "governor_rpm": guess("Motor ailesinin alışılmış pervane devri"), "inertia_kgm2": guess("Pal kütlesinden tahmin"), "pitch_deg": guess("Kaynaksız")}}
