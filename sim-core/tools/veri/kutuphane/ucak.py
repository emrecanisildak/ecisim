"""Sabit kanatlı türler: savaş uçakları F-16 katsayılarıyla, ötekiler kanat ve kuyruk geometrisinden tahmin edilen türevlerle."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ortak import FT, G, HP, KN, KT, LB, LBF, atmosphere, guess, jet_engine, propeller, save, shaft_engine, wiki  # noqa: E402

RAD = math.pi / 180
ALPHAS = [-20, -14, -10, -6, -4, -2, 0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 30]
MODELS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_olcu.json"), encoding="utf8"))["types"]
MODEL_NOTE = "3B modelden ölçüldü (tools/veri/kutuphane/model_olcu.json)"
F16 = {"area": 27.87, "span": 9.144, "chord": 3.45, "inertia": (12375.7, 69465.2, 79147.1), "mass": 9300.0}


def lerp(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for (a, u), (b, v) in zip(table, table[1:]):
        if x <= b:
            return u + (v - u) * (x - a) / (b - a)
    return table[-1][1]


# Geometri ---------------------------------------------------------------------------------------------------------------
class Layout:
    """Modeldeki tekerlek, motor ve kuyruk yerleri; başlangıç noktası ağırlık merkezidir."""

    def __init__(self, t):
        m = MODELS[t["id"]]
        self.model, self.heads, self.parts, self.box = m["model"], m.get("heads", {}), m.get("parts", {}), m["box"]
        w = m["wheels"]
        nose = w["NoseWheel"]
        legs = {}
        for name, (x, y, r) in w.items():
            if name.startswith(("Main", "Body")) and name.endswith("_L"):
                legs.setdefault(name[:4], []).append((x, y, r))
        self.legs = {k: (sum(p[0] for p in v) / len(v), v[0][1], v[0][2]) for k, v in legs.items()}
        main = sum(v[0] for v in self.legs.values()) / len(self.legs)
        self.x0 = main + t.get("nose_share", 0.10) * (nose[0] - main)
        self.z0 = t["z"]
        self.nose = (nose[0] - self.x0, nose[2])
        # Modelde tekerlekler gövdeye gerçeğinden yakınsa fizikteki iz açıklığı ayrıca verilir ("half_track").
        self.main = {k: (v[0] - self.x0, t.get("half_track", v[1]), v[2]) for k, v in self.legs.items()}

    def at(self, point):
        return [round(point[0] - self.x0, 3), round(point[1], 3), round(point[2] - self.z0, 3)]

    def head(self, name):
        x, y, z = self.heads[name]
        if name.endswith(("_L", "_R")):  # C-130J modelinde soldaki pervanelerin kemiği de sağdadır
            y = abs(y) if name.endswith("_L") else -abs(y)
        return self.at([x, y, z])


def gear(t, g, mass):
    sink = t.get("sink", 0.10)
    share = -g.main["Main"][0] if len(g.main) == 1 else -sum(v[0] for v in g.main.values()) / len(g.main)
    nose_load = mass * G * share / (g.nose[0] + share)
    main_load = (mass * G - nose_load) / (2 * len(g.main))
    spring = lambda load: (load / sink, 2 * 0.45 * math.sqrt(load / G * load / sink))
    k, c = spring(nose_load)
    wheels = [{"name": "burun", "at_m": [round(g.nose[0], 3), 0, round(-g.z0 - sink, 3)], "spring_n_per_m": k, "damping_ns_per_m": c,
               "static_friction": 0.75, "rolling_friction": 0.018, "steer_max_deg": t.get("steer", 60 if mass > 20000 else 32)}]
    k, c = spring(main_load)
    for leg, prefix in (("Main", "ana"), ("Body", "govde")):
        if leg not in g.main:
            continue
        x, y, _ = g.main[leg]
        for side, sign, brake in (("sol", 1, "left"), ("sag", -1, "right")):
            wheels.append({"name": f"{prefix}_{side}", "at_m": [round(x, 3), round(sign * y, 3), round(-g.z0 - sink, 3)], "spring_n_per_m": k, "damping_ns_per_m": c,
                           "static_friction": 0.75, "rolling_friction": 0.018, "brake": brake})
    low, high = g.box
    tip = g.parts.get("Aileron_L", g.parts.get("Elevon2_L", [[0, high[1], g.z0], [0, high[1], g.z0]]))
    tail = g.parts.get("Elevator_L", g.parts.get("Stab_L", [[low[0], 0, g.z0], [low[0], 1, g.z0]]))
    structure = [{"name": "burun_ucu", "at_m": g.at([high[0], 0, g.z0])}, {"name": "karin", "at_m": g.at([g.x0 - 0.1 * (high[0] - low[0]), 0, t.get("belly", 0.45 * g.z0)])},
                 {"name": "kuyruk", "at_m": g.at([low[0] + 0.12 * (high[0] - low[0]), 0, t.get("tail_z", min(tail[0][2], g.z0 * 1.1))])},
                 {"name": "kanat_ucu_sol", "at_m": g.at([(tip[0][0] + tip[1][0]) / 2, high[1], tip[0][2]])},
                 {"name": "kanat_ucu_sag", "at_m": g.at([(tip[0][0] + tip[1][0]) / 2, -high[1], tip[0][2]])}]
    body = {"id": t["id"], "display_name": t["title"] + " iniş takımı", "note": "tools/veri/kutuphane üretir, elle değiştirilmez.",
            "extend_s": t.get("gear_s", 6 if mass < 40000 else 10), "steer_max_lateral_g": 0.25 if mass < 40000 else 0.12, "wheels": wheels, "structure": structure}
    if t.get("fixed_gear"):
        body["retractable"] = False
        del body["extend_s"]
    body["sources"] = {"wheels": guess("Yerleri " + MODEL_NOTE + f"; yay, duran uçakta {sink * 100:.0f} cm çökecek biçimde; sönüm ve sürtünme kaynaksız"
                                 + (f"; iz açıklığı modelden değil: gerçek uçağınki daha geniştir, {2 * t['half_track']:.1f} m tahmindir" if "half_track" in t else "")),
                       "structure": guess(MODEL_NOTE)}
    return body


# Raymer, "Aircraft Design", boyutsuz atalet yarıçapları (sınıf ortalamaları).
GYRATION = {"fighter": (0.23, 0.38, 0.52), "trainer": (0.22, 0.35, 0.42), "single_prop": (0.25, 0.38, 0.39), "twin_turboprop": (0.22, 0.34, 0.38),
            "jet2": (0.23, 0.33, 0.45), "jet4": (0.31, 0.33, 0.45), "prop4": (0.30, 0.32, 0.44)}


def inertia(kind, mass, span, length):
    rx, ry, rz = GYRATION[kind]
    x, y = mass * (rx * span / 2) ** 2, mass * (ry * length / 2) ** 2
    return [x, y, min(mass * (rz * (span + length) / 4) ** 2, 0.98 * (x + y))]


# Türevlerden aerodinamik -----------------------------------------------------------------------------------------------
class Aero:
    def __init__(self, lift, drag_zero, drag_lift):
        self.lift, self.drag_zero, self.drag_lift, self.terms = lift, drag_zero, drag_lift, []

    def cl(self, degrees):
        return lerp(self.lift, degrees)

    def add(self, name, axis, scale=1, factors=(), inputs=None, points=None, values=None):
        term = {"name": name, "axis": axis}
        if scale != 1:
            term["scale"] = scale
        if factors:
            term["factors"] = list(factors)
        if inputs:
            term["table"] = {"inputs": inputs, "points": points, "values": values}
        self.terms.append(term)

    def by_alpha(self, name, axis, value, factors=(), scale=1):
        self.add(name, axis, scale, factors, ["alpha_deg"], [ALPHAS], [value(a) for a in ALPHAS])

    # Rüzgâr eksenindeki kaldırma ve sürükleme gövde eksenine çevrilir (x ileri, z aşağı).
    def polar(self, stall):
        drag = lambda a: self.drag_zero + self.drag_lift * self.cl(a) ** 2 + 1.2 * max(0, abs(a) - stall) * RAD * abs(math.sin(a * RAD))
        self.by_alpha("cx", "x", lambda a: self.cl(a) * math.sin(a * RAD) - drag(a) * math.cos(a * RAD))
        self.by_alpha("cz", "z", lambda a: -self.cl(a) * math.cos(a * RAD) - drag(a) * math.sin(a * RAD))

    def lift_term(self, name, per_unit, factors):
        self.by_alpha(name + "_x", "x", lambda a: per_unit * math.sin(a * RAD), factors)
        self.by_alpha(name + "_z", "z", lambda a: -per_unit * math.cos(a * RAD), factors)

    def drag_term(self, name, amount, factors):
        self.by_alpha(name + "_x", "x", lambda a: -amount * math.cos(a * RAD), factors)
        self.by_alpha(name + "_z", "z", lambda a: -amount * math.sin(a * RAD), factors)

    def ground_effect(self):
        heights = [0, 0.03, 0.06, 0.1, 0.15, 0.25, 0.5, 1]
        saved = lambda h: 1 / (1 + (16 * h) ** 2) if h < 1 else 0
        self.add("cx_ground", "x", inputs=["alpha_deg", "height_span"], points=[ALPHAS, heights], values=[[self.drag_lift * self.cl(a) ** 2 * saved(h) for h in heights] for a in ALPHAS])

    def linear(self, axis, prefix, **scales):
        for variable, value in scales.items():
            factor = "beta_deg" if variable == "beta" else variable
            self.add(prefix + "_" + variable, axis, value * (RAD if factor.endswith("_deg") else 1), [factor])


def slope(aspect, sweep):
    return 2 * math.pi * aspect / (2 + math.sqrt(4 + aspect ** 2 / math.cos(sweep * RAD) ** 2))


def wave_table(critical, peak, end):
    """Lock bağıntısı: 20·(M - Mkr)^4; ses hızında tepe, sonra azalır."""
    machs = [0, critical, critical + 0.04, critical + 0.08, critical + 0.11, critical + 0.14, critical + 0.18, 1.05, 1.2, 1.5, 2.0, 2.4]
    machs = sorted({round(m, 3) for m in machs if m <= end + 1e-9} | {end})
    values = []
    for m in machs:
        rise = min(20 * max(m - critical, 0) ** 4 * (1 + 6 * max(m - critical - 0.08, 0)), peak) if m < 1.05 else peak * (1.05 / m) ** 0.8
        values.append(rise)
    return machs, values


def derivative_aero(t, g):
    """Kanat, kuyruk ve gövde geometrisinden küçük açı türevleri (ders kitabı bağıntıları)."""
    s, b, c, sweep = t["area"], t["span"], t["chord"], t.get("sweep", 0)
    aspect = b * b / s
    wing = slope(aspect, sweep)
    down = 2 * wing / (math.pi * aspect)
    v_tail, v_fin = t.get("v_tail", 0.8), t.get("v_fin", 0.07)
    surface = g.parts.get("Elevator_L", g.parts.get("Stab_L"))
    arm = g.x0 - (0.35 * surface[0][0] + 0.65 * surface[1][0]) if surface else 0.45 * t["length"]
    fin = g.parts.get("Rudder", g.parts.get("Rudder_L"))
    fin_arm, fin_height = g.x0 - fin[1][0], (fin[0][2] + fin[1][2]) / 2 - g.z0
    tail_slope, fin_slope = 0.9 * slope(4.5, sweep), 0.9 * slope(2.6, sweep)
    lift_slope = wing * 1.03 + tail_slope * v_tail * c / arm * (1 - down)
    zero = t.get("cl_zero", 0.25)
    peak = t["cl_max"]
    stall = (peak - zero) / lift_slope / RAD + 1.5
    low = -0.75 * peak
    lift = [(-30, 0.7 * low), ((low - zero) / lift_slope / RAD - 3, low), ((low - zero) / lift_slope / RAD, 0.95 * low), ((0.93 * peak - zero) / lift_slope / RAD, 0.93 * peak),
            (stall, peak), (stall + 4, 0.82 * peak), (stall + 16, 0.78 * peak)]
    a = Aero(lift, t["cd0"], 1 / (math.pi * aspect * t.get("oswald", 0.8)))
    a.polar(stall)
    machs, wave = wave_table(t.get("critical_mach", 0.9), t.get("wave_peak", 0.05), t.get("mach_end", 1.0))
    a.add("cx_wave", "x", inputs=["mach"], points=[machs], values=[-v for v in wave])
    a.ground_effect()
    a.drag_term("gear", t.get("gear_drag", 0.018), ["gear"])
    all_moving = t.get("all_moving", False)
    power = 1.0 if all_moving else 0.55
    pitch = tail_slope * power * v_tail
    a.lift_term("clq", 2 * tail_slope * v_tail, ["q_hat"])
    a.lift_term("cl_elevator", pitch * c / arm * RAD, ["elevator_deg"])
    margin = t.get("margin", 0.15)
    a.by_alpha("cm", "m", lambda d: margin * (t.get("cl_trim", 0.4) - a.cl(d)) - 0.02 * max(d - stall, 0) * RAD * 30)
    damping = -2.2 * tail_slope * v_tail * arm / c
    a.linear("m", "cm", q_hat=damping, alpha_dot_hat=damping * down, elevator_deg=-pitch)
    if t.get("flap"):
        a.lift_term("cl_flap", t["flap"]["cl"] / t["flap"]["deg"], ["flap_deg"])
        a.drag_term("cd_flap", t["flap"]["cd"] / t["flap"]["deg"], ["flap_deg"])
    if t.get("spoiler", True):
        a.drag_term("cd_spoiler", t.get("spoiler_cd", 0.05) / 50, ["spoiler_deg"])
        a.lift_term("cl_spoiler", -t.get("spoiler_cl", 0.25) / 50, ["spoiler_deg"])
    side = -fin_slope * v_fin * b / fin_arm
    a.linear("y", "cy", beta=side - 0.25, r_hat=2 * fin_slope * v_fin * 0.9, rudder_deg=fin_slope * 0.5 * v_fin * b / fin_arm)
    roll_damping = -wing / 12 * (1 + 3 * t.get("taper", 0.35)) / (1 + t.get("taper", 0.35)) * 0.95
    # Tam kanatçıkta ulaşılan pb/2V; yatış hızı buradan gelir.
    aileron = t.get("helix", 0.08) * -roll_damping / (t.get("aileron_max", 25) * RAD)
    a.linear("l", "cl", beta=t.get("dihedral", -0.09), p_hat=roll_damping, r_hat=0.12, aileron_deg=aileron, rudder_deg=fin_slope * 0.5 * v_fin * fin_height / fin_arm * 0.6)
    a.linear("n", "cn", beta=fin_slope * v_fin * 0.95 - t.get("body_yaw", 0.05), p_hat=-0.05, r_hat=-2 * fin_slope * v_fin * fin_arm / b * 0.95 - 0.02,
             aileron_deg=-0.02 * aileron, rudder_deg=-fin_slope * 0.5 * v_fin)
    t["_pitch_power"], t["_roll_power"], t["_yaw_power"] = pitch, aileron, fin_slope * 0.5 * v_fin
    t["_stall"] = stall
    return {"id": t["id"], "display_name": t["title"] + ", geometriden tahmin edilen türevler", "note": "tools/veri/kutuphane üretir, elle değiştirilmez. Rüzgâr tüneli verisi değildir: kanat, kuyruk ve "
            "dikey kuyruğun ölçülerinden ders kitabı bağıntılarıyla hesaplandı. Sıfır kaldırma sürüklemesi yayımlanan azami veya seyir hızına ayarlandı.",
            "area_m2": s, "span_m": b, "chord_m": c, "valid_mach": [0, t.get("mach_valid", t.get("mach_end", 1.0))], "valid_alpha_deg": [-10, round(stall)], "valid_beta_deg": [-15, 15],
            "terms": a.terms,
            "sources": {"terms": guess("Geometriden ders kitabı bağıntıları; kuyruk hacimleri ve sürükleme uçak sınıfına göre"), "area_m2": t["wing_source"], "span_m": t["wing_source"],
                        "chord_m": guess("Alan ve açıklıktan, sivrilme payıyla")}}


# Kumanda kanunu kazançları ---------------------------------------------------------------------------------------------
def fighter_gains(t, moment, wing_loading, base):
    """F-16 kazançları, yüzeyin birim komuttaki açısal ivmesine göre ters ölçeklenir."""
    pitch = (moment[1] / (t["area"] * t["chord"])) / (75674 / (F16["area"] * F16["chord"]))
    roll = (moment[0] / (t["area"] * t["span"])) / (12875 / (F16["area"] * F16["span"]))
    yaw = (moment[2] / (t["area"] * t["span"])) / (85552 / (F16["area"] * F16["span"]))
    limit = lambda v, top: round(min(v, top), 3)
    return {"g": base["g"], "alpha_deg": [-15, t.get("alpha_max", 25)], "g_lag_s": 0.2, "roll_rate_max_deg_s": t.get("roll_rate", 270), "roll_helix_max": 0.11,
            "roll_alpha_table": [[10, 1], [25, 0.35]], "roll_pull_table": [[60, 1], [180, 0.5], [308, 0.35]], "sideslip_max_deg": 10, "yaw_alpha_table": [[20, 1], [30, 0]],
            "reference_q_pa": 16758, "min_q_pa": 1436, "g_gain": round(0.10 * min(wing_loading / 334, 1.4), 3), "alpha_limit_gain": 2.0,
            "pitch_rate_gain": limit(1.3 * pitch, 3), "pitch_integral_gain": limit(2.0 * pitch, 5), "roll_gain": limit(0.5 * roll, 2), "roll_integral_gain": limit(1.0 * roll, 4),
            "sideslip_gain": limit(5.0 * yaw, 12), "sideslip_integral_gain": limit(3.0 * yaw, 8), "yaw_rate_gain": limit(3.0 * yaw, 8), "roll_to_yaw_per_deg": 0.05}


def transport_gains(t, moment, reference_q):
    """Yüzeyin birim komuttaki açısal ivmesinden: yunuslama döngüsü 2 rad/s, yatış 1,6 rad/s, sapma 0,8 rad/s."""
    s, b, c = t["area"], t["span"], t["chord"]
    pitch = reference_q * s * c * t["_pitch_power"] * 25 * RAD / moment[1]
    roll = reference_q * s * b * t["_roll_power"] * 25 * RAD / moment[0]
    yaw = reference_q * s * b * t["_yaw_power"] * 25 * RAD / moment[2]
    return {"g": [-1, 2.5], "alpha_deg": [-8, round(t["_stall"] - 1, 1)], "g_lag_s": 0.6, "roll_rate_max_deg_s": t.get("roll_rate", 15), "roll_helix_max": 0.07,
            "roll_alpha_table": [[10, 1], [20, 0.6]], "roll_pull_table": [[30, 1], [60, 0.8]], "sideslip_max_deg": 6, "yaw_alpha_table": [[14, 1], [20, 0.5]],
            "reference_q_pa": reference_q, "min_q_pa": 1200, "g_gain": 0.10, "alpha_limit_gain": 1.0, "pitch_rate_gain": 2.0 / pitch, "pitch_integral_gain": 1.6 / pitch,
            "roll_gain": 1.6 / roll, "roll_integral_gain": 0.8 / roll, "sideslip_gain": 0.5 / yaw, "sideslip_integral_gain": 0.15 / yaw, "yaw_rate_gain": 1.0 / yaw, "roll_to_yaw_per_deg": 0.0}


# Türü yazan işlev --------------------------------------------------------------------------------------------------------
def avionics(g, length):
    return [{"name": "burun", "at_m": g.at([g.box[1][0] - 0.06 * length, 0, g.z0]), "max_mass_kg": 300, "accepts": ["radar"]},
            {"name": "govde_ici_1", "at_m": g.at([g.x0 + 0.18 * length, 0, g.z0 + 0.1]), "max_mass_kg": 80, "accepts": ["avionics"]},
            {"name": "govde_ici_2", "at_m": g.at([g.x0 + 0.15 * length, 0, g.z0 + 0.1]), "max_mass_kg": 80, "accepts": ["avionics"]}]


def stations(g, t, count, heavy):
    """Kanat altı askı noktaları: açıklığa eşit dağılmış yer tutucular."""
    out, z = [], g.z0 - 0.45
    for i in range(count):
        y = t["span"] / 2 * (0.32 + 0.5 * i / max(count - 1, 1))
        for side, sign in (("sol", 1), ("sag", -1)):
            out.append({"name": f"kanat_{i + 1}_{side}", "at_m": g.at([g.x0 - 0.02 * t["length"] * (i + 1), sign * y, z]), "max_mass_kg": max(150, round(heavy / (i + 1))),
                        "accepts": ["store", "tank"] if i == 0 else ["store"]})
    return out


def seats(t, g):
    out, canopy = [], g.parts.get("Canopy")
    if t["seats"][0] == "tandem" or t["seats"][0] == "single":
        middle = (canopy[0][0] + canopy[1][0]) / 2
        length = canopy[1][0] - canopy[0][0]
        front = middle + (0.16 * length if t["seats"][0] == "tandem" else 0.05 * length)
        out.append({"name": "pilot", "at_m": g.at([front, 0, canopy[0][2] - 0.35]), "entry_m": [round(front - g.x0, 2), 1.7], "entry_s": 25})
        if t["seats"][0] == "tandem":
            back = middle - 0.22 * length
            out.append({"name": "arka", "at_m": g.at([back, 0, canopy[0][2] - 0.2]), "entry_m": [round(back - g.x0, 2), 1.7], "entry_s": 25, "crew": True, "controls": []})
    else:
        _, x, y, z = t["seats"]
        for name, sign in (("pilot", 1), ("yardimci", -1)):
            seat = {"name": name, "at_m": g.at([x, sign * y, z]), "entry_m": [round(x - g.x0 - 1.0, 2), 2.2], "entry_s": 30}
            if name == "yardimci":
                seat.update(crew=True, controls=[])
            out.append(seat)
    return out


def write(data, t):
    g = Layout(t)
    moment = inertia(t["gyration"], t["empty"], t["span"], t["length"])
    fighter = t["kind"] == "fighter"
    sources = {"mass_kg": t["mass_source"], "inertia_kgm2": guess("Raymer'ın sınıf ortalaması atalet yarıçaplarından; kütle, açıklık ve uzunlukla"),
               "cg_m": guess("Ana takıma göre: burun tekerleği yükün yaklaşık %10'unu taşır"), "tanks": t["fuel_source"],
               "seats": guess(MODEL_NOTE + "; biniş süresi tahmin"), "mounts": guess("Yer tutucu: sayısı ve kapasitesi gerçek uçağınki değildir")}
    body = {"id": t["id"], "extends": "savas_ucagi" if fighter else "sabit_kanat", "display_name": t["title"], "note": t["note"] + " tools/veri/kutuphane üretir, elle değiştirilmez.",
            "mass_kg": t["empty"], "cg_m": [round(-0.0164 * t["chord"], 3), 0, 0] if fighter else [0, 0, 0], "inertia_kgm2": moment, "aero": t["id"], "gear": t["id"]}
    if "takeoff" in t:
        body["max_takeoff_kg"] = t["takeoff"]
        sources["max_takeoff_kg"] = t["mass_source"]

    engine = t["engine"]
    if engine["type"] == "jet":
        part = jet_engine(engine["id"], engine["title"], engine["class"], engine["dry"], engine.get("wet"), source=engine["source"], **engine.get("extra", {}))
        save(data, "jet_engine", part)
        body["engines"] = [{"name": n, "engine": engine["id"], "at_m": g.head(h) if isinstance(h, str) else g.at(h)} for n, h in engine["at"]]
        if t.get("thrust_line"):  # itki ekseni ağırlık merkezinden bu kadar uzak alınır
            for item in body["engines"]:
                item["at_m"][2] = t["thrust_line"]
        sources["engines"] = wiki(t["page"], "motor sayısı ve adı; yerleri 3B modelden")
    else:
        save(data, "shaft_engine", shaft_engine(engine["id"], engine["title"], engine["power"], engine["rpm"], engine["idle_rpm"], engine.get("flat_to", 1500), engine.get("sfc", 0.31),
                                                engine["source"], piston=engine.get("piston", False)))
        save(data, "propeller", propeller(t["id"], t["title"] + " pervanesi", engine["diameter"], engine["blades"], engine["rpm"], engine["cruise"], engine["blade_mass"],
                                          engine["prop_source"], fixed=engine.get("fixed"), chord=engine.get("chord", 0.075)))
        body["propeller_engines"] = [{"name": n, "engine": engine["id"], "propeller": t["id"], "at_m": g.head(h)} for n, h in engine["at"]]
        sources["propeller_engines"] = wiki(t["page"], "motor sayısı ve adı; yerleri 3B modelden")
    body["tanks"] = [{"name": "govde" if fighter else "kanat", "at_m": [0, 0, 0.0 if fighter else round(t.get("tank_z", 0), 2)],
                      "size_m": [round(0.34 * t["length"], 2), 1.6, 0.7] if fighter else [round(0.8 * t["chord"], 2), round(0.6 * t["span"], 2), 0.6], "capacity_kg": t["fuel"]}]

    if fighter:
        body["surfaces"] = [
            {"name": "stabilator", "limit_deg": [-25, 25], "rate_deg_s": 60, "lag_s": 0.0495, "pitch_deg": -25}, {"name": "aileron", "limit_deg": [-21.5, 21.5], "rate_deg_s": 80, "lag_s": 0.0495, "roll_deg": -21.5},
            {"name": "rudder", "limit_deg": [-30, 30], "rate_deg_s": 120, "lag_s": 0.0495, "yaw_deg": -30},
            {"name": "leading_edge_flap", "limit_deg": [0, 25], "rate_deg_s": 25, "lag_s": 0.136, "schedule": {"alpha_gain": 1.38, "lead": 2, "pole_per_s": 7.25, "pressure_gain_deg": -9.05, "bias_deg": 1.45}},
            {"name": "speedbrake", "limit_deg": [0, 60], "rate_deg_s": 30, "speedbrake_deg": 60, "speedbrake_gear_deg": 43}]
        sources["surfaces"] = guess("F-16'nın NASA TP-1538 eyleyicileri; kanardlı ve kuyruksuz türlerde stabilator, yunuslama yüzeylerinin tümünü temsil eder")
        machs = [0, 0.8, 0.9, 1.0, 1.1, 1.2, 1.4, 1.6, 1.8, 2.0, 2.3]
        k = t["wave"]
        rise = [0, 0, 0.006, 0.018, 0.026, 0.027, 0.0255, 0.0235, 0.0215, 0.0195, 0.0175]
        base = {"id": t["id"], "extends": "f16", "display_name": t["title"] + " boyutunda uçak, F-16 katsayılarıyla",
                "note": f"{t['title']} aerodinamik verisi yayımlanmamıştır. F-16'nın boyutsuz katsayıları bu uçağın kanat alanı, açıklığı ve veteriyle kullanılır; bir ölçüm değildir. "
                        "Dalga sürüklemesi yayımlanan azami Mach sayısına ayarlandı. tools/veri/kutuphane üretir.",
                "area_m2": t["area"], "span_m": t["span"], "chord_m": t["chord"],
                "terms": [{"name": "cx_wave", "axis": "x", "table": {"inputs": ["mach"], "points": [machs], "values": [-v * k for v in rise]}}],
                "sources": {"area_m2": t["wing_source"], "span_m": t["wing_source"], "chord_m": guess("F-16'daki ortalama veter oranıyla alan ve açıklıktan"),
                            "terms.cx_wave": guess("Biçimi genel transonik eğri; büyüklüğü yayımlanan azami Mach sayısından")}}
        save(data, "aero", base)
        body["control_law"] = {"g_command": fighter_gains(t, moment, t["empty"] * 1.3 / t["area"], t)}
        sources["control_law"] = guess("F-16 kazançları, bu uçağın atalet ve kanat ölçüsüne göre ölçeklendi")
        sources["control_law.g_command.g"] = t["g_source"]
        body["resources"] = [{"name": "electrical", "supply": 60000, "policy": "kapat"}]
    else:
        aero = derivative_aero(t, g)
        save(data, "aero", aero)
        top = t.get("aileron_max", 25)
        body["surfaces"] = [{"name": "elevator", "limit_deg": [-25, 25], "rate_deg_s": t.get("rate", 40), "lag_s": 0.05, "pitch_deg": -25},
                            {"name": "aileron", "limit_deg": [-top, top], "rate_deg_s": t.get("rate", 40) * 1.2, "lag_s": 0.05, "roll_deg": top},
                            {"name": "rudder", "limit_deg": [-25, 25], "rate_deg_s": t.get("rate", 40), "lag_s": 0.05, "yaw_deg": -25}]
        if t.get("flap"):
            body["surfaces"].append({"name": "flap", "limit_deg": [0, t["flap"]["deg"]], "rate_deg_s": round(t["flap"]["deg"] / t["flap"]["s"], 2), "flap_deg": t["flap"]["deg"]})
        if t.get("spoiler", True):
            body["surfaces"].append({"name": "spoiler", "limit_deg": [0, 50], "rate_deg_s": 40, "speedbrake_deg": 50})
        sources["surfaces"] = guess("Uçak sınıfının alışılmış açı ve hızları")
        if t.get("fbw"):
            body["control_law"] = {"type": "g_command", "g_command": transport_gains(t, moment, t.get("reference_q", 9000))}
            sources["control_law"] = guess("Uçuş bilgisayarlı uçak; kazançlar yüzeylerin bu modeldeki etkisinden hesaplandı")
        else:
            body["control_law"] = {"type": "direct", "feel_q_pa": t.get("feel_q", 3000)}
            sources["control_law"] = guess("Kumandalar yüzeylere bağlıdır; hızla ağırlaşması tahmin")
        body["resources"] = [{"name": "electrical", "supply": t.get("electrical", 40000), "policy": "kapat"}]
    body["seats"] = seats(t, g)
    body["mounts"] = avionics(g, t["length"]) + (stations(g, t, t["stations"][0], t["stations"][1]) if t.get("stations") else [])
    if t.get("cargo"):
        body["mounts"].append({"name": "kabin", "at_m": g.at([g.x0 + 0.01 * t["length"], 0, g.z0 - 0.3]), "max_mass_kg": t["cargo"], "accepts": ["cargo"]})
    body["sources"] = sources
    save(data, "entities", body)
    save(data, "gear", gear(t, g, t["empty"] + 0.6 * t["fuel"]))
