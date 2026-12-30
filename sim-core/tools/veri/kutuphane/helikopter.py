"""Helikopterler: yayımlanan rotor, kütle ve güç değerleri; gövde ve kumanda değerleri boyuttan tahmin."""
import math

from ortak import FT, G, HP, KT, LB, guess, save, wiki
from ucak import MODEL_NOTE, MODELS

RHO, SLOPE = 1.225, 5.7


def rotor(t):
    omega, r, c, b = t["rpm"] * math.pi / 30, t["radius"], t["chord"], t["blades"]
    rotors = 2 if t.get("second") else 1
    flap = RHO * SLOPE * c * r ** 4 / t.get("lock", 8)
    cone = math.degrees((t["mass"] * G / rotors / b * 0.75 * r) / (flap * omega ** 2))
    return {"blades": b, "radius_m": r, "chord_m": c, "cutout": 0.15, "twist_deg": t["twist"], "cone_deg": round(max(cone, 1), 2), "flap_inertia_kgm2": flap,
            "flap_stop_deg": 12, "hub_stiffness_nm_per_rad": 0.75 * b * t["hinge"] * flap * omega ** 2, "speed_rpm": t["rpm"], **({"clockwise": True} if t.get("clockwise") else {}),
            "airfoil": "bell_540", "tip_loss": 0.97, "induced_factor": 1.15, "induced_growth": 0.6, "drag_factor": 1.0, "ground_effect": 0.0379}


def sas(t, moment, hub):
    """Hız geri beslemesi ve yavaşça bırakılan açı tutma. Kazanç, eksenin birim pal açısındaki ivmesinden."""
    omega, weight, rotors = t["rpm"] * math.pi / 30, t["mass"] * G, 2 if t.get("second") else 1
    height = hub[2] - t["cg_z"]
    pitch_power = (weight * height + rotors * t["_hub"]) / moment[1]
    roll_power = (weight * height + rotors * t["_hub"]) / moment[0]
    if t.get("tandem"):  # yunuslama iki rotorun itki farkından gelir
        arm = abs(t["second"]["at"][0] - hub[0]) / 2
        thrust = RHO * math.pi * t["radius"] ** 2 * (omega * t["radius"]) ** 2 * t["blades"] * t["chord"] / (math.pi * t["radius"]) * SLOPE / 6 * 0.6
        pitch_power += 2 * thrust * arm * t["second"]["pitch_collective"] / moment[1]
        yaw_power = weight * arm * t["second"]["pedal_cyclic"] / moment[2]
    elif t.get("second"):
        yaw_power = 2 * RHO * math.pi * t["radius"] ** 5 * omega ** 2 * t["blades"] * t["chord"] / (math.pi * t["radius"]) * SLOPE / 6 * 0.06 * t["second"]["pedal_collective"] / moment[2]
    else:
        k = t["tail"]
        speed = k["rpm"] * math.pi / 30 * k["radius"]
        yaw_power = RHO * speed ** 2 * k["blades"] * k["chord"] * k["radius"] * SLOPE / 6 * 0.6 * abs(k["at"][0]) / moment[2]

    def axis(power, frequency, damping, sign, hold=4.0):
        attitude, rate = frequency ** 2 / power, 2 * damping * frequency / power
        gain = [sign * attitude * hold, sign * rate * hold, 0]
        return {"feedforward": [0, abs(gain[1]) * t.get("feed", 0.3), 0], "feedback": gain, "lags_s": [hold, 0.05]}
    return {"authority": 0.2, "pitch": axis(pitch_power, 1.2, 0.9, -1), "roll": axis(roll_power, 1.4, 0.8, 1), "yaw": axis(yaw_power, 1.0, 0.9, -1)}


def write(data, t):
    m = MODELS[t["id"]]
    heads, box = m["heads"], m["box"]
    names = ("RotorF", "RotorB") if t.get("tandem") else ("RotorB", "RotorA") if t.get("second") else ("Rotor", None)
    x0, z0 = t["origin"] if "origin" in t else heads["Rotor"][0], t["z"]
    at = lambda p: [round(p[0] - x0, 3), round(p[1], 3), round(p[2] - z0, 3)]
    hub = at(heads[names[0]])
    length, width = t["length"], t["width"]
    if t.get("second"):
        t["second"]["at"] = at(heads[names[1]])
    else:
        t["tail"]["at"] = at(heads["TailRotor"])
    empty = t["empty"]
    kx, ky, kz = (0.43 * width, 0.27 * length, 0.26 * length) if t.get("tandem") else (0.43 * width, 0.175 * length, 0.171 * length)
    moment = [empty * kx ** 2, empty * ky ** 2, empty * kz ** 2]
    main = {"at_m": hub, **rotor(t)}
    t["_hub"] = main["hub_stiffness_nm_per_rad"]
    # AH-1P gövdesinin NASA CR-3144 katsayıları, uzunluğun ve genişliğin oranıyla büyütülür.
    k, w = length / 13.6, width / 1.1
    drag = t["drag"]
    body_z = round(0.35 * (box[1][2] - z0) - 0.6, 2)
    body = {"id": t["id"], "extends": "helikopter", "display_name": t["title"],
            "note": f"Yayımlanan rotor ölçüsü, kütle ve güçle kurulmuş bir helikopter; {t['title']} uçuş testiyle doğrulanmamıştır. {t.get('remark', '')} tools/veri/kutuphane üretir, elle değiştirilmez.".replace("  ", " "),
            "mass_kg": empty, "cg_m": [t.get("cg_x", 0.05), 0, t["cg_z"]], "inertia_kgm2": moment, "gear": t["id"], "main_rotor": main}
    if t.get("second"):
        body["second_rotor"] = {"at_m": t["second"]["at"], **{key: v for key, v in t["second"].items() if key != "at"}}
    else:
        q = t["tail"]
        body["tail_rotor"] = {"at_m": q["at"], "blades": q["blades"], "radius_m": q["radius"], "chord_m": q["chord"], "gear_ratio": q["rpm"] / t["rpm"], "lift_slope_per_rad": 5.7, "drag": 0.01,
                              "max_loading": 0.165, "induced_factor": q.get("induced", 1.2)}
    body["body"] = {"at_m": [0, 0, body_z], "drag_m2": drag, "drag_alpha2_m2": 3.9 * k * w, "drag_beta2_m2": 13.1 * k, "drag_top_m2": 7.9 * k * w ** 0.5, "drag_side_m2": 14.5 * k * k ** 0.5,
                    "lift_alpha_m2": 1.45 * k * w, "side_beta_m2": -8.7 * k * k, "pitch_alpha_m3": 7.9 * k * k * w * 0.6, "pitch_top_m3": 0,
                    "yaw_beta_m3": -25.9 * k ** 3 * t.get("nose", 0.8), "yaw_side_m3": 0}
    tail_x = t.get("tail_x", t["second"]["at"][0] if t.get("second") else t["tail"]["at"][0])
    surfaces = []
    for s in t.get("surfaces", []):
        surfaces.append({"name": s[0], "axis": s[1], "at_m": [round(s[2] * tail_x, 2) if s[2] else 0, 0, s[3]], "area_m2": s[4], "aspect_ratio": s[5], "incidence_deg": s[6], "pressure_ratio": 0.85,
                         **({"wash_table": [[0, 0.0], [60, 0.6], [80, 0.9], [90, 0.9]]} if s[1] == "horizontal" else {})})
    body["tail_surfaces"] = surfaces
    root = 0.75 * -t["twist"]
    low, high = t.get("collective", (0.5, 17))
    tail = t["tail"].get("deg", (22, -10)) if not t.get("second") else t.get("pedal", (-6, 6))
    body["controls"] = {"collective_deg": [round(low + root, 2), round(high + root, 2)], "cyclic_forward_deg": t.get("forward", [-11, 14]), "cyclic_right_deg": t.get("right", [-8, 8]), "tail_deg": list(tail)}
    body["engines"] = [{"name": n, "engine": t["engine"]["id"]} for n in (["motor"] if t["engines"] == 1 else ["motor_1", "motor_2"])]
    spin = main["flap_inertia_kgm2"] * t["blades"] * (2 if t.get("second") else 1)
    body["transmission"] = {"limit_w": t["limit"], "continuous_w": 0.88 * t["limit"], "loss": 0.03, "accessory_w": 0.008 * t["limit"], "inertia_kgm2": 0.06 * spin, "governor_w_per_rad_s": 30 * spin}
    body["tanks"] = [{"name": "govde", "at_m": [0, 0, round(t["cg_z"] - 0.2, 2)], "size_m": [0.12 * length, 0.7 * width, 0.7], "capacity_kg": t["fuel"]}]
    body["sas"] = sas(t, moment, hub)
    body["limits"] = {"speed_m_s": t["vne"], "rotor_rpm": [round(0.9 * t["rpm"]), round(1.07 * t["rpm"])], "max_mass_kg": t["max"], "cg_x_m": [-0.35, 0.45] if not t.get("tandem") else [-0.9, 0.9], "cg_y_m": 0.15}
    body["resources"] = [{"name": "electrical", "supply": 20000, "policy": "kapat"}]
    x, y, z = t["seat"]
    if y:
        body["seats"] = [{"name": "pilot", "at_m": at([x, -y, z]), "entry_m": [round(x - x0, 2), -1.7], "entry_s": 15}, {"name": "yardimci", "at_m": at([x, y, z]), "entry_m": [round(x - x0, 2), 1.7], "entry_s": 15, "crew": True, "controls": []}]
    else:
        front = t["gunner"]
        body["seats"] = [{"name": "pilot", "at_m": at([x, 0, z]), "entry_m": [round(x - x0, 2), -1.5], "entry_s": 15}, {"name": "nisanci", "at_m": at(front), "entry_m": [round(front[0] - x0, 2), 1.5], "entry_s": 15, "crew": True, "controls": []}]
    nose = t.get("nose_x", box[1][0])  # palın burnu aştığı modellerde burnun yeri ayrıca verilir
    body["mounts"] = [{"name": "burun_alti", "at_m": at(heads.get("Turret", [nose - 0.6, 0, z0 - 0.6])), "max_mass_kg": 150, "accepts": ["camera", "turret"]},
                      {"name": "govde_ici_1", "at_m": at([x0 - 0.12 * length, 0, z0]), "max_mass_kg": 60, "accepts": ["avionics"]}]
    if t.get("cargo"):
        body["mounts"].append({"name": "kabin", "at_m": at([x0, 0, z0 - 0.4]), "max_mass_kg": t["cargo"], "accepts": ["cargo"]})
    if t.get("wing"):
        for n, y in (("ic", 0.55), ("dis", 0.85)):
            for side, sign in (("sol", 1), ("sag", -1)):
                body["mounts"].append({"name": f"kanat_{n}_{side}", "at_m": at([x0 + 0.1, sign * t["wing"] * y, z0 - 0.3]), "max_mass_kg": 450, "accepts": ["store", "tank", "pod"]})
    body["sources"] = {"mass_kg": t["mass_source"], "cg_m": guess("Rotor ekseninin hemen önünde ve altında"), "inertia_kgm2": guess("UH-60 ve CH-47 için bilinen atalet yarıçaplarının gövde ölçüsüne oranıyla"),
                       "main_rotor": t["rotor_source"], "main_rotor.at_m": guess(MODEL_NOTE), "main_rotor.chord_m": guess("Kaynakla doğrulanmadı"), "main_rotor.twist_deg": guess("Kaynakla doğrulanmadı"),
                       "main_rotor.speed_rpm": guess("Kaynakla doğrulanmadı"), "main_rotor.cone_deg": guess("Uçuş kütlesindeki koniklik"), "main_rotor.flap_inertia_kgm2": guess(f"Lock sayısı {t.get('lock', 8)} kabulünden"),
                       "main_rotor.hub_stiffness_nm_per_rad": guess(f"Etkin menteşe kaçıklığı yarıçapın %{100 * t['hinge']:.1f}'i kabulünden"), "main_rotor.airfoil": guess("Bell 540 profili; gerçek profil başkadır"),
                       "main_rotor.cutout": guess("Kaynaksız"), "main_rotor.flap_stop_deg": guess("Kaynaksız"), "main_rotor.tip_loss": guess("Genel yaklaşım"), "main_rotor.induced_factor": guess("Genel yaklaşım"),
                       "main_rotor.induced_growth": guess("Genel yaklaşım"), "main_rotor.drag_factor": guess("Genel yaklaşım"), "main_rotor.ground_effect": guess("AH-1P'deki"),
                       "body": guess("AH-1G gövdesinin NASA CR-3144 katsayıları boyutla ölçeklendi"), "body.drag_m2": guess("Yayımlanan azami hızda aktarma sınırındaki güç yetecek biçimde ayarlandı"),
                       "tail_surfaces": guess("Boyuta göre"), "controls": guess("Rotorun gereken açılarına göre"), "transmission": guess("Güç sınırı: " + t["limit_note"] + "; ötekiler kaynaksız"),
                       "engines": wiki(t["page"], "motor sayısı ve adı"), "tanks": t["fuel_source"], "sas": guess("Eksenlerin bu modeldeki etkisinden hesaplandı; gerçek uçağın kanunu değildir"),
                       "limits": guess("Devir ve merkez sınırları kaynaksız"), "limits.speed_m_s": t["speed_source"], "limits.max_mass_kg": t["mass_source"], "seats": guess(MODEL_NOTE), "mounts": guess("Yer tutucu")}
    if t.get("second"):
        body["sources"]["second_rotor"] = guess("Yeri " + MODEL_NOTE + "; aşağı akım payı ve kumanda karışımı tahmin")
    else:
        body["sources"]["tail_rotor"] = guess("Ölçüleri kaynakla doğrulanmadı; yeri " + MODEL_NOTE)
    if not surfaces:
        del body["sources"]["tail_surfaces"]
    save(data, "entities", body)

    e = t["engine"]
    save(data, "turboshaft", {"id": e["id"], "extends": "t53_l_703", "display_name": e["title"], "note": "tools/veri/kutuphane üretir. İrtifa ve sıcaklık üsleri T53-L-703'ündür.", "max_power_w": e["power"],
                              "idle_fuel_kg_s": 0.0368 * e["power"] / 1342260, "fuel_kg_per_j": e.get("sfc", 7.6e-8), "start_s": 30,
                              "sources": {"max_power_w": e["source"], "idle_fuel_kg_s": guess("T53-L-703'ten güçle ölçeklendi"), "fuel_kg_per_j": guess("Motor sınıfının alışılmış özgül tüketimi"), "start_s": guess("Kaynaksız")}})
    points = []
    if m["wheels"]:
        for name, (x, y, r) in m["wheels"].items():
            points.append((name, x, y))
        note = "Tekerlekler el freni çekili sayılır: yuvarlanmaz, sürtünür."
    else:
        fore, aft, half = t["skid"]
        points = [("on_sol", fore, half), ("on_sag", fore, -half), ("arka_sol", aft, half), ("arka_sag", aft, -half)]
        note = "Kızak dört noktayla temsil edilir."
    names = {"MainWheel_L": "ana_sol", "MainWheel_R": "ana_sag", "TailWheel": "kuyruk", "NoseWheel": "burun", "AftWheel_L": "arka_sol", "AftWheel_R": "arka_sag", "NoseWheel_L": "burun_sol", "NoseWheel_R": "burun_sag"}
    load, sink = t["mass"] * G / len(points), 0.08
    loads = [load] * len(points)
    if t.get("balance"):  # ana tekerlek ağırlık merkezine yakınsa yükün çoğunu o taşır; yaylar her tekeri aynı kadar çökertir
        middle = x0 + t.get("cg_x", 0.05)
        ahead, behind = [p for p in points if p[1] > middle], [p for p in points if p[1] <= middle]
        front, back = sum(p[1] for p in ahead) / len(ahead), sum(p[1] for p in behind) / len(behind)
        share = (middle - back) / (front - back)
        loads = [t["mass"] * G * (share / len(ahead) if p in ahead else (1 - share) / len(behind)) for p in points]
    skids = [{"name": names.get(n, n), "at_m": [round(x - x0, 3), round(y, 3), round(-z0 - sink, 3)], "spring_n_per_m": w / sink, "damping_ns_per_m": 0.9 * math.sqrt(w / G * w / sink), "friction": 0.6} for (n, x, y), w in zip(points, loads)]
    structure = [{"name": "burun", "at_m": at([nose - 0.3, 0, max(z0 - 0.5, 0.55)])}, {"name": "karin", "at_m": at([x0 - 0.05 * length, 0, t.get("belly", 0.4)])},
                 {"name": "kuyruk", "at_m": [round(tail_x, 2), 0, round((t["tail"]["at"][2] - t["tail"]["radius"]) if not t.get("second") else (0.9 - z0), 2)]}]
    save(data, "gear", {"id": t["id"], "display_name": t["title"] + " iniş takımı", "note": note + " tools/veri/kutuphane üretir, elle değiştirilmez.", "retractable": False, "skids": skids, "structure": structure,
                        "sources": {"skids": guess("Yerleri " + MODEL_NOTE + "; yay 8 cm çökecek biçimde, sönüm ve sürtünme kaynaksız"), "structure": guess(MODEL_NOTE)}})
