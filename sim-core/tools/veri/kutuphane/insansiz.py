"""TB2 ve Mavic 3 Pro. TB2 uçak üreticisinin geometri türevlerini kullanır; Mavic, Phantom 3'ün ölçülmüş pervanesini."""
import copy

from ortak import HP, KT, guess, propeller, save, shaft_engine, wiki
from ucak import MODEL_NOTE, MODELS, Layout, derivative_aero, gear, inertia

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
    terms = []
    for term in aero["terms"]:  # ters V kuyruk: iki yüzeyin toplamı yunuslama, farkı sapma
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
            + [{"name": f"kanat_{n}_{side}", "at_m": [0, sign * y, -0.15], "max_mass_kg": 38, "accepts": ["store"]} for n, y in (("ic", 1.39), ("dis", 1.75)) for side, sign in (("sol", 1), ("sag", -1))],
            "fit": [{"mount": "burun_alti", "equipment": "iha_kamera_kulesi_yer_tutucu"}], "data_links": [{"name": "gorus_hatti", "latency_s": 0.1, "range_m": 150000, "line_of_sight": True}],
            "sources": {"mass_kg": guess("Azami kalkış 700 kg ve faydalı yük 150 kg yayımlandı; boş kütle bunlardan"), "max_takeoff_kg": wiki(TB2_PAGE, "700 kg"), "max_payload_kg": wiki(TB2_PAGE, "150 kg"),
                        "inertia_kgm2": guess("Raymer'ın sınıf ortalaması atalet yarıçaplarından"), "cg_m": guess("Ana takıma göre"), "tanks": guess("300 L yayımlandı; görev yüküyle azami kalkışa sığacak kadarı alındı"),
                        "surfaces": guess("Sınıfına göre"), "autopilot": guess("Gerçek uçağın kanunu değildir; tavan yayımlanan 25.000 ft"), "mounts": guess(MODEL_NOTE), "data_links": wiki(TB2_PAGE, "150 km sınıfı; kaynakla doğrulanmadı"),
                        "propeller_engines": wiki(TB2_PAGE, "tek motor; yeri 3B modelden")}}
    save(data, "entities", body)


def mavic(data):
    heads = MODELS["mavic3pro"]["heads"]
    z = 0.055
    rotors = []
    for name, bone, spin in (("on_sag", "Prop2", "ccw"), ("arka_sol", "Prop3", "ccw"), ("on_sol", "Prop1", "cw"), ("arka_sag", "Prop4", "cw")):
        x, y, h = heads[bone]
        rotors.append({"name": name, "at_m": [round(x, 3), round(y, 3), round(h - z, 3)]})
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
