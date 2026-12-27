"""Kara araçları: yayımlanan kütle, ölçü, güç ve hız; süspansiyon, lastik ve şanzıman ayrıntıları tahmin."""
import math

from ortak import G, guess, save, wiki


def engine(e, note):
    rated = e["power"] / (e["rpm"] * math.pi / 30)
    curve = [(e["idle"] / e["rpm"], 1.42), (0.4, 1.49), (0.5, 1.42), (0.67, 1.25), (0.83, 1.1), (1.0, 1.0), (1.05, 0.6), (1.1, 0)] if e.get("turbine") else \
        [(0.9 * e["idle"] / e["rpm"], 0.7), (0.38, 1.0), (0.5, 1.2), (0.6, 1.24), (0.7, 1.2), (0.85, 1.12), (1.0, 1.0), (1.06, 0.6), (1.12, 0)]
    return {"id": e["id"], "display_name": e["title"], "note": "tools/veri/kutuphane üretir. Azami güç dışında eğri tahmindir.",
            "torque_table": [[round(e["rpm"] * r), round(rated * t)] for r, t in curve], "friction_table": [[0, round(0.03 * rated)], [round(0.5 * e["rpm"]), round(0.05 * rated)], [round(1.1 * e["rpm"]), round(0.11 * rated)]],
            "inertia_kgm2": round(0.15 + 9e-6 * e["power"], 2), "idle_rpm": e["idle"], "max_rpm": round(1.1 * e["rpm"]), "response_s": 0.9 if e.get("turbine") else 0.4,
            "sources": {"torque_table": {"status": "estimated", "source": f"Azami güç {e['power'] / 1000:.0f} kW: {note}; devri ve eğrinin biçimi tahmin"}, "friction_table": guess("Torkun oranı"), "inertia_kgm2": guess("Güçle ölçeklendi")}}


def gearbox(t):
    n, e = t["gears"], t["engine"]
    step = t["spread"] ** (1 / (n - 1))
    ratios = [round(t["spread"] / step ** i * 0.8, 3) for i in range(n)]
    rated = e["power"] / (e["rpm"] * math.pi / 30)
    stall = 0.6 * e["rpm"] * math.pi / 30
    size = 1.22 * rated / stall ** 2  # çeviricinin duran araçta motoru tuttuğu devir
    up, down = 0.93, min(0.62, 0.93 / step * 0.85)
    return {"id": t["id"], "display_name": f"{t['title']}: {n} ileri otomatik", "note": "tools/veri/kutuphane üretir. Oranlar yayımlanan azami hızdan ve geometrik diziden.", "forward_ratios": ratios, "reverse_ratio": ratios[0] * 0.95,
            "efficiency": 0.9 if t["tracked"] else 0.92, "inertia_kgm2": 0.2 if t["mass"] > 5000 else 0.06, "shift_time_s": 0.35 if t["mass"] > 5000 else 0.2, "shift_hold_s": 0.8,
            "upshift_rpm": [round(0.62 * e["rpm"]), round(up * e["rpm"])], "downshift_rpm": [round(max(0.62 / step * 0.8 * e["rpm"], 1.15 * e["idle"])), round(max(down * e["rpm"], 1.25 * e["idle"]))],
            "converter_table": [[0, 2.0, size], [0.3, 1.65, size * 1.02], [0.6, 1.3, size * 0.98], [0.8, 1.08, size * 0.8], [0.87, 1.0, size * 0.62], [0.95, 1.0, size * 0.31], [1.0, 1.0, 0]],
            "lockup": {"min_gear": 2, "speed_ratio": 0.88, "time_s": 0.2, "min_rpm": round(1.5 * e["idle"])}, "park_torque_nm": round(0.4 * t["mass"] * G * t["radius"] / 4 + 2000),
            "sources": {"forward_ratios": guess("Kaynaksız: azami hız ve kalkış çekişinden"), "reverse_ratio": guess("Birinci vitese göre"), "converter_table": guess("Motoru azami devrin %60'ında tutacak büyüklükte")}}


def tire(t):
    r, load = t["radius"], t["mass"] * G / (2 * len(t["axles"]))
    if t["tracked"]:
        return {"id": t["id"], "display_name": t["title"] + " paleti, bir yer tekerleğinin payı", "note": "tools/veri/kutuphane üretir.", "radius_m": r, "longitudinal_stiffness": 25, "cornering_stiffness": 30, "friction_longitudinal": 0.7,
                "friction_lateral": 0.7, "rated_load_n": load, "load_sensitivity": 0, "slide_ratio": 0.9, "slide_speed_mps": 15, "relaxation_m": 0.3, "rolling_resistance": 0.04,
                "sources": {"radius_m": guess("Yer tekerleği yarıçapı, kaynakla doğrulanmadı"), "cornering_stiffness": guess("Design.md Ek A.6, M113 deneme değeri"), "rolling_resistance": guess("Design.md Ek A.6, M113 deneme değeri")}}
    light = t.get("light")
    return {"id": t["id"], "display_name": t["title"] + " lastiği", "note": "tools/veri/kutuphane üretir.", "radius_m": r, "longitudinal_stiffness": 18 if light else 14, "cornering_stiffness": 13 if light else 9,
            "friction_longitudinal": 0.85 if light else 0.75, "friction_lateral": 0.85 if light else 0.75, "rated_load_n": load, "load_sensitivity": 0.07, "slide_ratio": 0.8, "slide_speed_mps": 12, "relaxation_m": 0.45,
            "rolling_resistance": 0.013 if light else 0.011, "sources": {"radius_m": guess("3B modelden veya lastik ölçüsünden"), "cornering_stiffness": guess("Araç sınıfına göre")}}


def write(data, t):
    known = (lambda what: wiki(t["page"], what)) if t["page"] else (lambda what: guess(what))
    n, m, r = len(t["axles"]), t["mass"], t["radius"]
    length = t["nose"] - t["tail"]
    save(data, "engine", engine(t["engine"], (f"Wikipedia, {t['page']}" if t["page"] and "power_note" not in t else t.get("power_note", "sınıfına göre"))))
    save(data, "gearbox", gearbox(t))
    save(data, "tire", tire(t))
    light = t.get("light")
    if t["tracked"]:
        shape = (0.27 * t["width"], 0.287 * length, 0.305 * length)
    else:
        shape = (0.34 * t["width"], 0.25 * length, 0.26 * length)
    inertia = t.get("inertia") or [m * k * k for k in shape]
    spin = t.get("wheel_inertia") or (0.035 * m * r * r / n + 5 if t["tracked"] else 0.6 * (18 if light else 75) * r * r * 1.4)
    names = ["on", "arka"] if n == 2 else [f"aks_{i + 1}" for i in range(n)]
    brake = 0.62 * m * G * r / (2 * n)
    axles = []
    for i, x in enumerate(t["axles"]):
        axle = {"name": names[i], "x_m": x, "half_track_m": t["half"], "tire": t["id"], "wheel_inertia_kgm2": min(spin, 95)}
        if t["steer"][i]:
            axle["steer_max_deg"] = t["steer"][i]
        if t.get("drive", [True] * n)[i]:
            axle["driven"] = True
        axle.update(ride_frequency_hz=1.4 if t["tracked"] else 1.5 if light else 1.6, damping_ratio=0.3 if t["tracked"] else 0.35)
        if not t["tracked"]:
            axle["anti_roll_n_per_m"] = round(m * (9 if light else 22))
        front = 1.2 if n == 2 and i == 0 else 0.8 if n == 2 else 1
        axle.update(bump_travel_m=0.28 if t["tracked"] else 0.12 if light else 0.18, brake_torque_nm=brake * front * (1.3 if light else 1))
        if i or t["tracked"]:
            axle["parking_brake_torque_nm"] = 0.5 * brake * (n / max(n - 1, 1) if not t["tracked"] else 1)
        axles.append(axle)
    heavy = not light and not t["tracked"]
    final = t["engine"]["rpm"] * math.pi / 30 * r / (1.05 * t["speed"]) / (0.8 * 1.0)
    body = {"id": t["id"], "extends": "agir_arac" if heavy else "kara_araci", "display_name": t["title"],
            "note": ("Yayımlanan kütle, ölçü, güç ve azami hızla kurulmuş bir araç; yürüyen aksam ayrıntıları tahmindir. Silahları işlevsizdir." if t["page"] else "Belirli bir marka değildir; değerler sınıfına göre tahmindir.") + " tools/veri/kutuphane üretir, elle değiştirilmez.",
            **({"mass_includes_crew": True} if t["page"] and "boş" not in t["mass_note"] else {}), "mass_kg": m, "cg_m": [round(t["cg_x"], 3), 0, t.get("cg_z", round(0.42 * t["height"] if t["tracked"] else 0.36 * t["height"] + 0.12, 2))],
            "inertia_kgm2": list(inertia), "aero": {"cda_m2": t.get("cda", round((0.9 if t["tracked"] else 0.75) * t["width"] * t["height"] * 0.85, 2)), "height_m": round(0.5 * t["height"], 2)}, "axles": axles,
            "steering": {"rate_deg_s": 40 if t["tracked"] else 35 if light else 28}, "engine": t["engine"]["id"], "gearbox": t["id"], "driveline": {"final_drive": round(final, 3)}, "speed_limiter_mps": t["speed"]}
    sources = {"mass_kg": known(t["mass_note"]), "cg_m": guess("Yük dağılımı ve gövde yüksekliğinden"), "inertia_kgm2": guess(t.get("inertia_note", "Gövde ölçüsü ve M113 / zırhlı araç deneme değerlerinin (Design.md Ek A.6) atalet yarıçaplarından")),
               "axles": guess("Aks yerleri ve iz genişliği çizim ve 3B modelden; süspansiyon ve fren sınıfına göre"), "driveline.final_drive": guess("Azami hızda motor devrinden"), "aero": guess("Ön alan × 0,75-0,9"),
               "speed_limiter_mps": known(f"azami hız {t['speed'] * 3.6:.4g} km/sa"), "steering.rate_deg_s": guess("Kaynaksız")}
    if t["tracked"]:
        contact = -t["axles"][-1]
        need = 0.7 * m * G * contact / (4 * 2 * t["half"]) * r  # yerinde dönüşte palet başına direnç
        body["tracks"] = {"turn_rate_deg_s": 40 if m > 30000 else 50, "max_lateral_g": 0.35, "steer_torque_nm": round(2.2 * need, -2)}
        sources["tracks"] = guess("Yerinde dönüşü rahat yapacak büyüklükte; kaynaksız")
    elif heavy:
        body["retarder"] = {"torque_nm": round(0.09 * m * G * r, -2), "stages": 3}
        sources["retarder"] = guess("Şanzıman yavaşlatıcısı; sınıfına göre")
    else:
        body["abs"] = {"slip_target": 0.09, "rate_per_s": 10, "min_speed_mps": 1.5}
        body["traction_control"] = {"slip_target": 0.12, "rate_per_s": 6}
        sources["abs"] = sources["traction_control"] = guess("Otomobildekine göre; gerçek araçta olmayabilir")
    body["resources"] = [{"name": "electrical", "supply": 1800 if light else 8000, "policy": "kapat"}]
    body["seats"] = []
    side = t["width"] / 2 + 0.7
    for i, (name, x, y, z) in enumerate(t["crew"]):
        seat = {"name": name, "at_m": [x, y, z], "entry_m": [x, round(side if y >= 0 else -side, 2)], "entry_s": 4 if light else 12}
        if i and not light:
            seat["crew"] = True
        if i:
            seat["controls"] = []
        body["seats"].append(seat)
    sources["seats"] = guess("Yerleşim çizimlerine göre; süre tahmin")
    if t.get("cargo"):
        name, x, z, load = t["cargo"]
        body["mounts"] = [{"name": name, "at_m": [x, 0, z], "max_mass_kg": load, "accepts": ["cargo"]}]
    else:
        body["mounts"] = [{"name": "tavan", "at_m": [round(t["cg_x"], 2), 0, t["height"]], "max_mass_kg": 400, "accepts": ["turret", "avionics"]}]
    sources["mounts"] = guess("Yer tutucu" if not t.get("cargo") else "Kasanın yeri modelden; yük sınırı " + ("yayımlanan taşıma kapasitesi" if t["page"] else "tahmin"))
    body["sources"] = sources
    save(data, "entities", body)
