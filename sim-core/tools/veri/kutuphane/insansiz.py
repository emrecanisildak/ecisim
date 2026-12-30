"""Kanatlı insansızlar ve Mavic 3 Pro. Uçaklar ucak.py'nin geometri türevlerini kullanır; Mavic, Phantom 3'ün ölçülmüş pervanesini."""
import copy
import math

from ortak import G, HP, KN, KT, guess, jet_engine, maker, propeller, save, shaft_engine, wiki
from ucak import MODEL_NOTE, MODELS, RAD, Layout, derivative_aero, gear, inertia

TB2_PAGE = "Baykar Bayraktar TB2"
TB2 = {"id": "tb2", "title": "Bayraktar TB2", "page": TB2_PAGE, "empty": 430, "takeoff": 700, "fuel": 170, "area": 9.8, "span": 12.0, "length": 6.5, "chord": 0.83, "z": 0.95, "cl_max": 1.55, "cd0": 0.03, "cl_zero": 0.45,
       "cl_trim": 0.75, "margin": 0.12, "v_tail": 0.55, "v_fin": 0.035, "helix": 0.07, "aileron_max": 20, "taper": 0.6, "oswald": 0.85, "dihedral": -0.06, "body_yaw": 0.02, "nose_share": 0.10, "sink": 0.05, "steer": 25,
       "spoiler": False, "gear_s": 8, "tail_z": 1.1, "wing_source": guess("Açıklık 12 m: Wikipedia, Baykar Bayraktar TB2; alan kaynakla doğrulanmadı"), "check": {"speed": 120 * KT, "altitude": 1500, "tune": "cd0"}}


def tb2(data, t):
    m = MODELS["tb2"]
    m["parts"]["Elevator_L"] = m["parts"]["Ruddervator_L"]
    m["parts"]["Rudder"] = m["parts"]["Ruddervator_L"]
    g = Layout(t)
    aero = derivative_aero(t, g)
    halves(aero)
    save(data, "aero", aero)
    save(data, "gear", gear(t, g, 600))
    save(data, "shaft_engine", shaft_engine("tm100", "100 hp turbo benzinli motor", 100 * HP, 2300, 900, 5500, 0.29, "Wikipedia, Baykar Bayraktar TB2: 100 hp", lag=0.6, start=6))
    save(data, "propeller", propeller("tb2", "Bayraktar TB2 itici pervanesi", 1.64, 2, 2300, 50, 2.2, wiki(TB2_PAGE, "2 palli, değişken hatveli; çap kaynakla doğrulanmadı"), chord=0.085, pitch=(10, 45)))
    moment = inertia("single_prop", t["empty"], t["span"], t["length"])
    moment[0] *= 0.7
    moment[2] = 0.95 * (moment[0] + moment[1])
    v = lambda name, sign: {"name": f"ruddervator_{name}", "limit_deg": [-25, 25], "rate_deg_s": 80, "lag_s": 0.05, "pitch_deg": -25, "yaw_deg": -25 * sign}
    turret = m["heads"]["Turret"]
    body = {"id": "tb2", "extends": "iha", "display_name": t["title"], "note": "Yayımlanan ölçü, kütle ve güçle kurulmuş bir uçak; uçuş testiyle doğrulanmış bir TB2 değildir. tools/veri/kutuphane üretir, elle değiştirilmez.",
            "mass_kg": t["empty"], "cg_m": [0, 0, 0], "inertia_kgm2": moment, "aero": "tb2", "gear": "tb2", "propeller_engines": [{"name": "motor", "engine": "tm100", "propeller": "tb2", "at_m": g.head("Prop")}],
            "tanks": [{"name": "govde", "at_m": [0, 0, 0], "size_m": [1.2, 0.7, 0.4], "capacity_kg": t["fuel"]}],
            "surfaces": [{"name": "aileron", "limit_deg": [-20, 20], "rate_deg_s": 80, "lag_s": 0.05, "roll_deg": 20}, v("left", 1), v("right", -1)],
            "max_payload_kg": 150, "max_takeoff_kg": 700,
            "autopilot": {"modes": ["rota", "tutma", "el"], "bank_max_deg": 30, "climb_max_mps": 5, "descent_max_mps": 5, "airspeed_mps": [32, 60], "ceiling_m": 7620, "safe_height_m": 150, "rotate_mps": 31, "takeoff_pitch_deg": 7,
                          "climb_mps": 38, "approach_mps": 36, "approach_slope_deg": 3, "flare_s": 3, "reference_q_pa": 800, "roll_gain": 1.0, "roll_rate_gain": 1.2, "roll_integral_gain": 1.0, "pitch_gain": 1.2, "pitch_rate_gain": 0.8,
                          "pitch_integral_gain": 1.0, "climb_gain": 0.6, "climb_integral_gain": 0.05, "altitude_gain": 0.1, "speed_gain": 0.12, "speed_integral_gain": 0.02, "sideslip_gain": 1.5, "yaw_rate_gain": 1.0, "heading_gain": 0.12},
            "resources": [{"name": "electrical", "supply": 4000, "reserved": 1200, "policy": "kapat"}, {"name": "data_rate", "supply": 10000000, "policy": "paylastir"}],
            "mounts": [{"name": "burun_alti", "at_m": g.at([turret[0], 0, turret[2]]), "max_mass_kg": 60, "accepts": ["camera"]}, {"name": "govde_ici", "at_m": [0.6, 0, 0], "max_mass_kg": 30, "accepts": ["avionics"]}]
            + [{"name": f"kanat_{n}_{side}", "at_m": [0, sign * y, -0.15], "max_mass_kg": 38, "accepts": ["store"]} for n, y in (("ic", 1.70), ("dis", 2.15)) for side, sign in (("sol", 1), ("sag", -1))],
            "fit": [{"mount": "burun_alti", "equipment": "iha_kamera_kulesi_yer_tutucu"}], "data_links": [{"name": "gorus_hatti", "latency_s": 0.1, "range_m": 150000, "line_of_sight": True}],
            "sources": {"mass_kg": guess("Azami kalkış 700 kg ve faydalı yük 150 kg yayımlandı; boş kütle bunlardan"), "max_takeoff_kg": wiki(TB2_PAGE, "700 kg"), "max_payload_kg": wiki(TB2_PAGE, "150 kg"),
                        "inertia_kgm2": guess("Raymer'ın sınıf ortalaması atalet yarıçaplarından"), "cg_m": guess("Ana takıma göre"), "tanks": guess("300 L yayımlandı; görev yüküyle azami kalkışa sığacak kadarı alındı"),
                        "surfaces": guess("Sınıfına göre"), "autopilot": guess("Gerçek uçağın kanunu değildir; tavan yayımlanan 25.000 ft"), "mounts": guess(MODEL_NOTE), "data_links": wiki(TB2_PAGE, "150 km sınıfı; kaynakla doğrulanmadı"),
                        "propeller_engines": wiki(TB2_PAGE, "tek motor; yeri 3B modelden")}}
    save(data, "entities", body)


# Öteki kanatlı insansızlar -----------------------------------------------------------------------------------------------
def craft(id, title, page, empty, takeoff, fuel, payload, area, span, length, chord, z, engine, check, limits, tail="duz", **extra):
    """limits: tavan (m), azami yatış (derece), tırmanma ve alçalma (m/s). tail: duz, v (ters V) veya kanat (kuyruksuz)."""
    t = {"id": id, "title": title, "page": page, "empty": empty, "takeoff": takeoff, "fuel": fuel, "payload": payload, "area": area, "span": span, "length": length, "chord": chord, "z": z, "engine": engine, "check": check,
         "limits": limits, "tail": tail, "cl_max": 1.5, "cd0": 0.03, "cl_zero": 0.35, "cl_trim": 0.65, "margin": 0.12, "v_tail": 0.55, "v_fin": 0.04, "helix": 0.07, "aileron_max": 20, "taper": 0.55, "oswald": 0.85, "dihedral": -0.06,
         "body_yaw": 0.02, "nose_share": 0.10, "sink": 0.06, "steer": 25, "spoiler": False, "gear_s": 8, "gyration": "single_prop", "electrical": 9000,
         "wing_source": guess("Açıklık yayımlandı; kanat alanı çizilen 3B modelden ölçüldü, yayımlanmış değer değildir")}
    t.update(extra)
    return t


def pushed(id, title, power, rpm, diameter, blades, cruise, mass, source, at, chord, flat=6000, lag=0.8):
    return {"type": "prop", "id": id, "title": title, "power": power, "rpm": rpm, "diameter": diameter, "blades": blades, "cruise": cruise, "mass": mass, "source": source, "at": at, "chord": chord, "flat": flat, "lag": lag}


PAIR = [("motor_sol", "Prop_L"), ("motor_sag", "Prop_R")]
TYPES = [
    craft("akinci", "Bayraktar Akıncı", "Baykar Bayraktar Akıncı", 2850, 5500, 1300, 1350, 27.5, 20.0, 12.2, 1.45, 1.62,
          pushed("ai450t", "AI-450T, 450 hp", 450 * HP, 2000, 2.2, 5, 95, 5, "450 hp sınıfı; kaynakla doğrulanmadı", PAIR, 0.073, 5000), {"speed": 195 * KT, "altitude": 5000, "tune": "cd0"}, (12190, 35, 8, 7),
          gyration="twin_turboprop", mass_source=maker("globalmilitary.net, Bayraktar Akıncı: azami kalkış 5500 kg"), speed_note="azami 195 kt (361 km/h) yayımlandı"),
    craft("aksungur", "Aksungur", "TAI Aksungur", 1800, 3300, 750, 750, 26.5, 24.2, 12.5, 1.12, 1.72,
          pushed("pd170_ikiz", "TEI-PD170, 170 hp", 170 * HP, 1650, 2.44, 3, 60, 6, "TUSAŞ Aksungur broşürü: 2 × PD170, 170 hp", PAIR, 0.066, lag=0.6), {"speed": 250 / 3.6, "altitude": 3000, "tune": "cd0"}, (12190, 30, 5, 5),
          gyration="twin_turboprop", mass_source=maker("TUSAŞ Aksungur broşürü (2020): azami kalkış 3300 kg, faydalı yük 750 kg"), speed_note="azami 250 km/h yayımlandı (globalmilitary.net)"),
    craft("tb3", "Bayraktar TB3", "Baykar Bayraktar TB3", 960, 1600, 360, 280, 12.6, 14.0, 8.35, 0.93, 1.22,
          pushed("pd170_tb3", "TEI-PD170, 172 hp", 172 * HP, 2100, 1.9, 3, 75, 4, "TEI-PD170 ürün sayfası: 172 hp", [("motor", "Prop")], 0.082, lag=0.6), {"speed": 160 * KT, "altitude": 3000, "tune": "cd0"}, (9140, 35, 6, 6),
          tail="v", v_fin=0.035, tail_z=1.45, mass_source=maker("Baykar, Bayraktar TB3 sayfası: azami kalkış 1600 kg (eski sayı 1450 kg), faydalı yük 280 kg"), speed_note="azami 160 kt yayımlandı"),
    craft("anka3", "ANKA-3", "TAI Anka-3", 3300, 7250, 2300, 1600, 45, 13.1, 8.9, 4.2, 1.55,
          {"type": "jet", "id": "ai322", "title": "AI-322 boyutunda turbofan", "class": "small_fan", "dry": 24.5 * KN, "source": "AI-322, 24,5 kN sınıfı; kaynakla doğrulanmadı", "at": [("motor", "Turbine")]},
          {"mach": 0.7, "altitude": 9144, "tune": "cd0"}, (12190, 40, 15, 12), tail="kanat", gyration="trainer", cl_max=1.1, cl_zero=0.10, cl_trim=0.28, margin=0.06, v_tail=0.16, v_fin=0.012, body_yaw=0.0, dihedral=-0.05, oswald=0.8,
          sweep=40, taper=0.3, sink=0.08, steer=40, belly=0.95, electrical=30000, critical_mach=0.82, mass_source=maker("armyrecognition.com, ANKA-III: azami kalkış 7250 kg, faydalı yük 1600 kg (2023'te 6500 / 1200 kg)"),
          speed_note="30.000 ft'te azami 0,7 Mach (425 kt) yayımlandı"),
    craft("kizilelma", "Bayraktar Kızılelma", "Bayraktar Kızılelma", 3300, 6000, 1300, 1500, 36, 10.0, 14.5, 4.1, 1.75,
          {"type": "jet", "id": "ai25tlt", "title": "AI-25TLT boyutunda turbofan", "class": "small_fan", "dry": 16.9 * KN, "source": "Wikipedia, Bayraktar Kızılelma: AI-25TLT, 16,9 kN", "at": [("motor", "Turbine")]},
          {"mach": 0.72, "altitude": 9000, "tune": "cd0"}, (12190, 45, 25, 15), tail="kanat", gyration="trainer", cl_max=1.25, cl_zero=0.05, cl_trim=0.22, margin=0.05, v_tail=0.22, v_fin=0.055, body_yaw=0.02, dihedral=-0.06, oswald=0.78,
          sweep=42, taper=0.25, sink=0.09, steer=40, belly=1.0, electrical=30000, critical_mach=0.96, mach_end=1.0, mass_source=wiki("Bayraktar Kızılelma", "AI-25TLT motorlu ilk sürüm: azami kalkış 6000 kg, faydalı yük 1500 kg (sonraki sürüm 8500 kg)"),
          speed_note="azami yaklaşık 0,9 Mach yayımlandı; AI-25TLT'nin itkisi bu modelde buna yetmediği için 9000 m\'de 0,72 Mach alındı"),
]


def halves(aero):
    """Ters V kuyruk: iki yüzeyin toplamı yunuslama, farkı sapma verir."""
    terms = []
    for term in aero["terms"]:
        kind = next((f for f in ("elevator_deg", "rudder_deg") if f in term.get("factors", [])), None)
        if not kind:
            terms.append(term)
            continue
        for side, sign in (("left", 1), ("right", 1 if kind == "elevator_deg" else -1)):
            half = copy.deepcopy(term)
            half["name"] += "_" + side
            half["factors"] = [f if f != kind else f"ruddervator_{side}_deg" for f in term["factors"]]
            half["scale"] = term.get("scale", 1) * 0.5 * sign
            terms.append(half)
    aero["terms"] = terms


def write(data, t):
    """craft() ile yazılmış bir insansız uçak."""
    id, page, engine = t["id"], t["page"], t["engine"]
    m = MODELS[id]
    parts = m["parts"]
    if t["tail"] == "v":
        parts["Elevator_L"] = parts["Rudder"] = parts["Ruddervator_L"]
    elif t["tail"] == "kanat":  # yunuslamayı arka kenardaki kapaklar verir; dikey yüzeyi olmayanda yönü uçuş bilgisayarının tuttuğu küçük bir yüzey temsil eder
        parts["Elevator_L"] = parts["Flap_L"]
        if not any(n in parts for n in ("Rudder", "Rudder_L")):
            low, high = parts["Aileron_L"]
            parts["Rudder"] = [[low[0], 0, t["z"] - 0.1], [low[0] + 0.3, 0, t["z"] + 0.3]]
    g = Layout(t)
    aero = derivative_aero(t, g)
    if t["tail"] == "v":
        halves(aero)
    save(data, "aero", aero)
    save(data, "gear", gear(t, g, t["empty"] + 0.6 * t["fuel"]))
    moment = inertia(t["gyration"], t["empty"], t["span"], t["length"])
    if t["tail"] == "kanat":
        moment[0] *= 1.3  # motor ve yakıt gövdede, kanat geniş: eğitim uçağından fazla
        moment[2] = 0.95 * (moment[0] + moment[1])

    # Uçuş bilgisayarı: hızlar azami kalkış ağırlığındaki en düşük hıza, kazançlar yüzeylerin bu modeldeki etkisine göre.
    slowest = math.sqrt(2 * t["takeoff"] * G / (1.225 * t["area"] * t["cl_max"]))
    approach = 1.32 * slowest
    q = 0.5 * 1.225 * approach ** 2
    pitch = q * t["area"] * t["chord"] * t["_pitch_power"] * 25 * RAD / moment[1]
    roll = t["helix"] * 2 * approach / t["span"]  # tam kumandada ulaşılan yatış hızı, rad/s
    yaw = q * t["area"] * t["span"] * t["_yaw_power"] * 25 * RAD / moment[2]
    limit = lambda v, low, high: round(min(max(v, low), high), 3)
    check = t["check"]
    fastest = check.get("speed") or 0.62 * check["mach"] * 340.294  # deniz seviyesindeki eşdeğeri
    ceiling, bank, climb, descent = t["limits"]
    e = {"id": id, "extends": "iha", "display_name": t["title"], "note": f"Yayımlanan ölçü, kütle ve güçle kurulmuş bir uçak; {t['title']} uçuş testiyle doğrulanmamıştır. tools/veri/kutuphane üretir, elle değiştirilmez.",
         "mass_kg": t["empty"], "cg_m": [0, 0, 0], "inertia_kgm2": moment, "aero": id, "gear": id}
    if engine["type"] == "prop":
        save(data, "shaft_engine", shaft_engine(engine["id"], engine["title"], engine["power"], engine["rpm"], round(0.5 * engine["rpm"]), engine["flat"], 0.23 if "PD170" in engine["title"] else 0.33, engine["source"], lag=engine["lag"], start=6))
        save(data, "propeller", propeller(id, t["title"] + " pervanesi", engine["diameter"], engine["blades"], engine["rpm"], engine["cruise"], engine["mass"], guess("Pal sayısı fotoğraflardan, çapı çizilen 3B modelden"), chord=engine["chord"],
                                          pitch=(8, 50)))
        e["propeller_engines"] = [{"name": n, "engine": engine["id"], "propeller": id, "at_m": g.head(h)} for n, h in engine["at"]]
    else:
        save(data, "jet_engine", jet_engine(engine["id"], engine["title"], engine["class"], engine["dry"], source=engine["source"]))
        e["engines"] = [{"name": n, "engine": engine["id"], "at_m": g.head(h)} for n, h in engine["at"]]
        for item in e["engines"]:
            item["at_m"][2] = round(0.3 * item["at_m"][2], 3)  # itki ekseni ağırlık merkezinin yakınından geçer
    e["tanks"] = [{"name": "govde", "at_m": [0, 0, 0], "size_m": [round(0.22 * t["length"], 2), round(0.1 * t["span"], 2), 0.5], "capacity_kg": t["fuel"]}]
    top = t["aileron_max"]
    e["surfaces"] = [{"name": "aileron", "limit_deg": [-top, top], "rate_deg_s": 80, "lag_s": 0.05, "roll_deg": top}]
    if t["tail"] == "v":
        e["surfaces"] += [{"name": f"ruddervator_{n}", "limit_deg": [-25, 25], "rate_deg_s": 80, "lag_s": 0.05, "pitch_deg": -25, "yaw_deg": -25 * s} for n, s in (("left", 1), ("right", -1))]
    else:
        e["surfaces"] += [{"name": "elevator", "limit_deg": [-25, 25], "rate_deg_s": 80, "lag_s": 0.05, "pitch_deg": -25}, {"name": "rudder", "limit_deg": [-25, 25], "rate_deg_s": 80, "lag_s": 0.05, "yaw_deg": -25}]
    e.update(max_payload_kg=t["payload"], max_takeoff_kg=t["takeoff"])
    e["autopilot"] = {"modes": ["rota", "tutma", "el"], "bank_max_deg": bank, "climb_max_mps": climb, "descent_max_mps": descent, "airspeed_mps": [round(1.18 * slowest, 1), round(0.95 * fastest, 1)], "ceiling_m": ceiling, "safe_height_m": 150,
                      "rotate_mps": round(1.14 * slowest, 1), "takeoff_pitch_deg": t.get("takeoff_pitch", 7), "climb_mps": round(1.4 * slowest, 1), "approach_mps": round(approach, 1), "approach_slope_deg": 3, "flare_s": 3,
                      "reference_q_pa": round(q), "roll_gain": 0.9, "roll_rate_gain": limit(1.6 / roll, 0.3, 5), "roll_integral_gain": limit(2.0 / roll, 0.3, 6), "pitch_gain": limit(3.6 / pitch, 0.5, 3),
                      "pitch_rate_gain": limit(2.6 / pitch, 0.4, 3), "pitch_integral_gain": limit(3.0 / pitch, 0.4, 3), "climb_gain": 0.6, "climb_integral_gain": 0.05, "altitude_gain": 0.1, "speed_gain": 0.12, "speed_integral_gain": 0.02,
                      "sideslip_gain": limit(1.6 / yaw, 0.5, 4), "yaw_rate_gain": limit(1.2 / yaw, 0.4, 3), "heading_gain": 0.12, **t.get("autopilot", {})}
    e["resources"] = [{"name": "electrical", "supply": t["electrical"], "reserved": 2600, "policy": "kapat"}, {"name": "data_rate", "supply": 10000000, "policy": "paylastir"}]
    turret, nose = m["heads"].get("Turret"), m["box"][1][0]
    e["mounts"] = [{"name": "burun_alti", "at_m": g.at([turret[0], 0, turret[2]] if turret else [nose - 0.12 * t["length"], 0, t["z"] - 0.35]), "max_mass_kg": 100, "accepts": ["camera"]},
                   {"name": "burun", "at_m": g.at([nose - 0.07 * t["length"], 0, t["z"]]), "max_mass_kg": 120, "accepts": ["radar"]},
                   {"name": "govde_ici_1", "at_m": g.at([g.x0 + 0.12 * t["length"], 0, t["z"]]), "max_mass_kg": 50, "accepts": ["avionics"]}, {"name": "govde_ici_2", "at_m": g.at([g.x0 + 0.09 * t["length"], 0, t["z"]]), "max_mass_kg": 50, "accepts": ["avionics"]}]
    stores = [(n, b) for n, b in (("ic", "StoreIn_L"), ("orta", "StoreMid_L"), ("dis", "StoreOut_L")) if b in m["heads"]]
    for n, b in stores:
        x, y, z = m["heads"][b]
        e["mounts"] += [{"name": f"kanat_{n}_{side}", "at_m": g.at([x, s * y, z]), "max_mass_kg": round(t["payload"] / len(stores) / 2), "accepts": ["store"]} for side, s in (("sol", 1), ("sag", -1))]
    e["fit"] = [{"mount": "burun_alti", "equipment": "iha_kamera_kulesi_yer_tutucu"}]
    e["data_links"] = [{"name": "gorus_hatti", "latency_s": 0.1, "range_m": 200000, "line_of_sight": True}, {"name": "uydu", "latency_s": 0.6, "max_bank_deg": 60, "needs": "satcom"}]
    e["sources"] = {"mass_kg": guess("Boş kütle yayımlanmadı: azami kalkıştan yakıt ve faydalı yük payı çıkarıldı"), "max_takeoff_kg": t["mass_source"], "max_payload_kg": t["mass_source"],
                    "inertia_kgm2": guess("Raymer'ın sınıf ortalaması atalet yarıçaplarından"), "cg_m": guess("Ana takıma göre"), "tanks": guess("Yakıt kapasitesi yayımlanmadı; sınıfına göre"), "surfaces": guess("Sınıfına göre"),
                    "autopilot": guess("Gerçek uçağın kanunu değildir; hızlar kanat yükünden, kazançlar yüzeylerin bu modeldeki etkisinden. " + t["speed_note"]), "mounts": guess(MODEL_NOTE), "data_links": guess("Menzil ve gecikme kaynaksız"),
                    ("propeller_engines" if engine["type"] == "prop" else "engines"): guess(engine["source"] + "; yeri 3B modelden")}
    save(data, "entities", e)


def mavic(data):
    heads = MODELS["mavic3pro"]["heads"]
    z = 0.055  # başlangıcın yerden yüksekliği
    rotors = []
    for name, bone, spin in (("on_sag", "Prop2", "ccw"), ("arka_sol", "Prop3", "ccw"), ("on_sol", "Prop1", "cw"), ("arka_sag", "Prop4", "cw")):
        x, y, h = heads[bone]
        rotors.append({"name": name, "at_m": [round(x, 3), round(y, 3), round(h, 3)]})
    k = 0.40  # Phantom 3 gövdesine göre ön alan
    p3 = [[-39.94, 0.01484, -0.01276, -0.00067], [-19.94, 0.01965, -0.00502, -0.00108], [-9.91, 0.02112, 0.00314, -0.00102], [-0.06, 0.01972, 0.01123, -0.00069], [9.97, 0.0185, 0.01422, -0.00046], [19.94, 0.01675, 0.01474, -0.00033], [39.99, 0.0141, 0.02081, -0.00021]]
    page = "DJI Mavic"
    save(data, "equipment", {"id": "lipo_4s_5000", "extends": "lipo_4s_4480", "display_name": "Mavic 3 akıllı pili, 4 hücre 5000 mAh", "mass_kg": 0.335, "capacity_ah": 5.0, "resistance_ohm": 0.035,
                             "sources": {"capacity_ah": wiki(page, "Mavic 3 pili 5000 mAh"), "mass_kg": guess("335 g; kaynakla doğrulanmadı"), "resistance_ohm": guess("Phantom 3 pilinden")}})
    save(data, "entities", {
        "id": "mavic3pro", "extends": "phantom3_adv", "display_name": "DJI Mavic 3 Pro", "note": "Yayımlanan kütle, pil ve hızla kurulmuş bir dron. Pervanesi aynı çaptaki Phantom 3 pervanesinin rüzgâr tüneli verisini kullanır; "
        "Mavic 3 Pro ölçümü değildir. tools/veri/kutuphane üretir, elle değiştirilmez.",
        "mass_kg": 0.52, "cg_m": [0.012, 0, 0.002], "inertia_kgm2": [0.0042, 0.0048, 0.0082], "gear": "mavic3pro", "rotors": rotors, "remove": ["fit.pil_yuvasi"],
        "body": {"at_m": [0, 0, 0.0], "table": [[a, round(d * k, 5), round(l * k, 5), round(q * k * 0.8, 6)] for a, d, l, q in p3], "vertical_area_m2": 0.04, "rotation_drag_m5": 0.0003},
        "limits": {"tilt_deg": 35, "yaw_deg_s": 200, "climb_mps": 8, "descent_mps": 6, "speed_mps": 21, "speed_change_mps2": 4, "altitude_m": 500}, "interference": {"side_force_factor": 1.7},
        "fit": [{"mount": "pil_yuvasi", "equipment": "lipo_4s_5000"}],
        "sources": {"mass_kg": guess("0,958 kg uçuş kütlesi (kaynakla doğrulanmadı) eksi pil ve kamera"), "cg_m": guess("Pil ve kamera takılıyken merkez başlangıç noktasına gelir"), "inertia_kgm2": guess("Phantom 3'ten kütle ve boyutla"),
                    "rotors": guess(MODEL_NOTE), "body": guess("Phantom 3 rüzgâr tüneli tablosunun 0,40 katı"), "interference": guess("Yayımlanan 21 m/s'yi 35° eğimde verecek biçimde ayarlandı; ötekiler Phantom 3'ün"), "limits": guess("Azami hız 21 m/s: Wikipedia, DJI Mavic; ötekiler kaynakla doğrulanmadı")}})
    legs = [("on_sol", 0.10, 0.11), ("on_sag", 0.10, -0.11), ("arka_sol", -0.09, 0.05), ("arka_sag", -0.09, -0.05)]
    save(data, "gear", {"id": "mavic3pro", "display_name": "Mavic 3 Pro ayakları", "note": "tools/veri/kutuphane üretir, elle değiştirilmez.", "retractable": False,
                        "skids": [{"name": n, "at_m": [x, y, -z - 0.001], "spring_n_per_m": 2500, "damping_ns_per_m": 16, "friction": 0.6} for n, x, y in legs], "structure_spring_n_per_m": 5000, "structure_damping_ns_per_m": 70,
                        "structure": [{"name": "ust", "at_m": [0, 0, 0.05]}] + [{"name": "kol_" + r["name"], "at_m": r["at_m"]} for r in rotors],
                        "sources": {"skids": guess(MODEL_NOTE + "; yay ve sönüm Phantom 3'ünki"), "structure": guess(MODEL_NOTE)}})
