"""Kütüphane türlerinin (sim-core/tools/veri/kutuphane) görsel tanımlarını yazar: Data/visuals_kutuphane.json.

    python gorsel_uret.py

Kemik eksenleri, lamba, koltuk ve ekran yerleri gorsel_olc.py'nin modellerden okuduğu ölçülerdir (gorsel_olcu.json);
hangi değerin hangi yöne ne kadar oynadığı türün çekirdek dosyasından alınır. Işık gücü, duman ve oturuş görsel tahmindir.
Çıktı elle değiştirilmez.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(HERE, "..", "..", "sim-core")
sys.path.insert(0, os.path.join(CORE, "tools", "veri", "kutuphane"))
import helikopter_turleri  # noqa: E402
import insansiz  # noqa: E402
import kara_turleri  # noqa: E402
import ucak_turleri  # noqa: E402
from ucak import Layout  # noqa: E402


def load(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return json.load(f)


SIZES = load(HERE, "gorsel_olcu.json")
HAND = load(HERE, "..", "Data", "visuals.json")  # elle kurulmuş ilk türler
PLANES = {
    "gripen": "Savas_02", "typhoon": "Savas_03", "f22": "Savas_04", "f35a": "Savas_05", "su35": "Savas_06", "mirage2000": "Savas_07", "fa18f": "Savas_08", "a10": "Savas_09", "mig21": "Savas_10",
    "t6": "Egitim_01", "l39": "Egitim_02", "c130j": "Kargo_01", "c17": "Kargo_02", "c295": "Kargo_03", "a330_mrtt": "OzelGorev_02", "cl415": "Yangin_01", "u28a": "Turboprop_04",
    "a320": "Yolcu_01", "b737_800": "Yolcu_02", "b777_300er": "Yolcu_05", "b747_400": "Yolcu_08", "a380": "Yolcu_07", "atr72_600": "Turboprop_01", "cessna172": "Hafif_01"}
HELICOPTERS = {"ah64d": "Helikopter_03", "uh60m": "Helikopter_02", "ch47f": "Helikopter_05", "ec135": "Helikopter_04", "as550": "Helikopter_01", "aw139": "Helikopter_07", "ka27": "Helikopter_06"}
MADE = {"m1a2": "M1A2_01", "leopard2a4": "Leopard2A4_01", "m60t": "M60T_01", "t72": "T72_01", "t90m": "T90M_01", "m113": "M113_01", "m2a2": "M2A2_01", "bmp2": "BMP2_01", "t155": "T155_01",
        "btr80": "BTR80_01", "m1126": "M1126_01", "m1025": "M1025_01", "cougar": "Cougar_01", "m1083": "M1083_01", "m142": "M142_01"}  # zirhli_uret.py
TRUCKS = {"pikap": "Pikap_daghan_05_Haki", "kutu_kamyon": "Kamyon_Tirpan_KapaliKasa_01_Beyaz"}
# Yük altında buharın başladığı hücum kenarları (modelden ölçüldü, sağ yan): kök, uç, kökteki ve uçtaki boy, şiddet.
# İlki kök uzantısının veya kanardın, ikincisi kanadın buharıdır. Kalınlık ve şiddet görsel tahmindir.
VAPORS = {
    "gripen": (([2.2, 0.75, 2.32], [1.1, 1.9, 2.24], 6.5, 3.5, 0.7), ([0.5, 1.2, 1.93], [-3.2, 4.0, 1.86], 5.5, 1.3, 0.8)),
    "typhoon": (([0.7, 1.15, 2.32], [-0.3, 2.0, 2.29], 6.5, 4.5, 0.9), ([-0.3, 2.0, 2.28], [-3.3, 4.6, 2.22], 5.2, 1.5, 0.8)),
    "f22": (([3.7, 1.15, 2.92], [1.1, 2.2, 2.62], 9.0, 5.8, 1.0), ([0.8, 2.5, 2.56], [-2.5, 6.0, 2.44], 6.0, 1.9, 0.75)),
    "f35a": (([3.8, 1.3, 2.68], [0.7, 1.8, 2.5], 8.0, 4.6, 1.0), ([0.4, 2.0, 2.42], [-1.8, 5.0, 2.34], 4.5, 1.7, 0.75)),
    "su35": (([3.9, 1.15, 3.2], [1.3, 2.4, 3.17], 9.5, 6.2, 1.0), ([0.8, 2.8, 3.16], [-3.0, 7.0, 3.09], 6.0, 1.9, 0.75)),
    "mirage2000": (([2.1, 0.7, 2.42], [0.9, 1.1, 2.05], 7.2, 5.8, 0.6), ([0.8, 1.2, 1.91], [-3.3, 4.1, 1.83], 6.2, 1.7, 0.85)),
    "fa18f": (([3.9, 1.0, 2.72], [1.2, 2.0, 2.68], 8.5, 5.0, 1.1), ([0.6, 2.5, 2.66], [-1.0, 5.6, 2.61], 4.2, 2.1, 0.75)),
    "a10": (([1.7, 2.2, 2.42], [1.2, 7.5, 2.76], 3.2, 2.1, 0.5),),
    "mig21": (([0.9, 0.95, 2.0], [-2.6, 3.4, 1.91], 4.6, 1.0, 0.8),)}
# Göstergesi kaskta, paneli tek geniş ekran olan uçaklar (kokpit_uret.py, MODELS): ekranın ortası (x, z), ölçek ve göz.
WIDE = {"f35a": {"panel": (3.62, 2.62), "scale": 0.8, "eye": [2.94, 0, 2.87]}}
DEG = 0.017453
PILOT = "/Game/AssetStore/SavasPilotu_01/SK_SavasPilotu_01"
CIVIL = ("/Game/AssetStore/SivilPilot_01/SK_SivilPilot_01", "/Game/AssetStore/SivilPilot_02/SK_SivilPilot_02")
SOLDIER = "/Game/AssetStore/Asker_01/SK_Asker_01"
DRIVER = "/Game/AssetStore/Sivil_09/SK_Sivil_09"
SHOP = "/Game/AssetStore/Ana/"
RED, GREEN, AMBER, WHITE = [1, 0.03, 0.02], [0.03, 1, 0.3], [1, 0.35, 0.03], [1, 0.94, 0.84]


def r(values, digits=3):
    return [round(v, digits) + 0 for v in values]


# Ölçüler Blender ekseninde (y sol); yazılanlar Unreal ekseninde (y sağ).
def point(p):
    return r([p[0], -p[1], p[2]])


def hinge(axis, positive):
    """Menteşe eksenini Unreal'a çevirir; positive ekseni ("x", "y", "z") artı yöne bakacak biçimde yönlendirir."""
    a = [-axis[0], axis[1], -axis[2]]
    s = 1 if a["xyz".index(positive)] >= 0 else -1
    return [s * v for v in a]


def turn(bone, readout, axis, amount, **more):
    """amount: okunan birim başına derece; eksinin yönü eksene yazılır."""
    s = -1 if amount < 0 else 1
    return {"bone": bone, "readout": readout, "rotate": r([s * v for v in axis]), "scale": round(abs(amount) * DEG, 6), **more}


def model_entry(model, folder=None):
    m = SIZES[model]
    source = m["fbx"] if "fbx" in m else f"Uretilen/{model}/FBX/SK_{model}.fbx"
    return m, {"source": source, "mesh": f"/Game/AssetStore/{model}/SK_{model}"}


def clip(m, model, name):
    folder = os.path.dirname(m["fbx"])
    return {"source": f"{folder}/A_{model}_{name}.fbx", "anim": f"/Game/AssetStore/{model}/A_{model}_{name}"}


def camera(length, height, eye, pitch=-13, fov=70, focus=None):
    return {"distance_m": round(1.38 * length, 1), "height_m": round(0.29 * length, 1), "side_m": round(1.24 * length, 1), "focus_m": focus or [0, 0, round(0.12 * height, 2)],
            "eye_m": r(eye, 2), "eye_pitch_deg": pitch, "eye_fov_deg": fov}


def add(a, b):
    return [x + y for x, y in zip(a, b)]


# Kokpit: AssetStore uçaklarının koltuğu, ekranları ve kumandaları aynı takımdan, yalnızca boyları farklıdır ---------------
class Cockpit:
    """Bir koltuğun ortası (Unreal ekseni) ve takımın büyüklüğü; ofsetler F-16 modelinin koltuğuna göredir."""

    def __init__(self, m, x_near=None):
        look = m["look"]
        self.fighter = "M_KoltukKumas" in look
        seats = [(point(c), s) for c, s in look["M_KoltukKumas" if self.fighter else "M_KoltukGri"] if s[2] > 0.6]
        frames = sorted({round(c[0], 1): c for c, _ in look["M_EkranCerceve"]}.values(), key=lambda c: -c[0])
        self.places = []
        for f in frames:  # her ekran takımının arkasındaki koltuk
            behind = [s for s in seats if 0.3 < f[0] - s[0][0] < 1.6]
            if behind:
                c, size = min(behind, key=lambda s: f[0] - s[0][0])
                self.places.append((c, size[2] / 0.756, f))

    def at(self, row, y, offset):
        c, k, _ = self.places[row]
        return r([c[0] + offset[0] * k, y + offset[1] * k, c[2] + offset[2] * k])


def wide_panel(visual, model, spec, running):
    """visuals.json'daki geniş ekranlı kokpiti bu uçağın paneline taşır: aynı ekranlar, aynalar ve koyu iç boya."""
    base, (x, z), k = HAND["types"]["kaan"], spec["panel"], spec["scale"]
    screen = next(d for d in base["displays"] if d["pages"] == ["panorama"])["at_m"]

    def there(p):
        return r([x + (p[0] - 6.0) * k, p[1] * k, z + (p[2] - 3.262) * k], 4)

    assert abs(screen[0] - 6.0) < 0.02 and abs(screen[2] - 3.262) < 0.02  # kokpit_uret.py'deki panel yeri
    visual["trimmed"] = f"Uretilen/{model}/FBX/SK_{model}.fbx"
    visual["extras"] = [{"source": f"Uretilen/Kokpit_{model}/SM_Kokpit_{model}.fbx", "mesh": f"/Game/AssetStore/Kokpit_{model}/SM_Kokpit_{model}"}]
    visual["looks"] = {k_: v for k_, v in base["looks"].items() if k_ in SIZES[model]["materials"]}
    visual.setdefault("parts", []).insert(0, {"shapes": [{"shape": visual["extras"][0]["mesh"]}]})
    visual["mirrors"] = [{**m, "at_m": there(m["at_m"]), "width_m": round(m["width_m"] * k, 4), "height_m": round(m["height_m"] * k, 4), "eye_m": spec["eye"]} for m in base["mirrors"]]
    out = []
    for d in base["displays"]:
        d = dict(d)
        if "visor" in d:
            d["visor"] = {**d["visor"], "eye_m": spec["eye"]}
        else:
            d.update(at_m=there(d["at_m"]), width_m=round(d["width_m"] * k, 4), height_m=round(d["height_m"] * k, 4))
        if "readout" in d:
            d["readout"] = running
        out.append(d)
    return out


def reach(limb, at, fingers=None, palm=None, moves=None, **more):
    out = {"limb": limb, "at_m": at}
    if fingers:
        out.update(fingers=fingers, palm=palm)
    out.update(more)
    if moves:
        out["moves"] = moves
    return out


def fighter_crew(cockpit, seat, row, lever):
    c, k, f = cockpit.places[row]
    foot = 0.864 - max(0, 0.98 - (f[0] - c[0]) / k)
    return {"seat": seat, "mesh": PILOT, "at_m": cockpit.at(row, 0, [0.004, 0, -0.233]), "scale": round(0.8 * k, 3), "recline_deg": 14, "clip": "Kokpit_Ucus",
            "look": {"readout": "control.roll", "scale": 0.5}, "head_gear": ["M_kaucuk"],
            "reach": [reach("sag_el", cockpit.at(row, 0, [0.55, 0.03, -0.1]), [1, -0.1, 0.05], [0, -1, 0],
                            [{"readout": "control.pitch", "move": [-1, 0, 0], "scale": 0.025}, {"readout": "control.roll", "move": [0, 1, 0], "scale": 0.025}]),
                      reach("sol_el", cockpit.at(row, 0, [0.134, -0.32, -0.053]), [1, 0.1, -0.25], [0.2, 0.2, -1], [{"readout": lever, "move": [1, 0, 0.2], "scale": 0.06}]),
                      reach("sag_ayak", cockpit.at(row, 0, [foot, 0.13, -0.453])), reach("sol_ayak", cockpit.at(row, 0, [foot, -0.13, -0.453]))]}


def airline_crew(cockpit, seat, y, mesh, flying, throttle, wheel=0.13):
    """Lövyeli kokpit: uçuran pilotun içteki eli gaz kolunda, ötekinin iki eli lövyede."""
    k = cockpit.places[0][1]
    inner, outer = (1, -1) if y < 0 else (-1, 1)
    side = {1: ("sag_el", "sag_ayak"), -1: ("sol_el", "sol_ayak")}
    grip = lambda s: reach(side[s][0], cockpit.at(0, y, [0.46, s * wheel, -0.15]), [1, -s * 0.25, 0.1], [0.2, -s, -0.2],
                           [{"readout": "control.pitch", "move": [-1, 0, 0], "scale": 0.05}, {"readout": "control.roll", "move": [0, 0, -s], "scale": 0.05}])
    lever = reach(side[inner][0], [cockpit.at(0, y, [0.49, 0, 0])[0], round(-inner * 0.06, 3), cockpit.at(0, y, [0, 0, -0.13])[2]], [1, 0, -0.35], [0.2, 0, -1],
                  [{"readout": throttle, "move": [1, 0, 0.1], "scale": 0.08}])
    return {"seat": seat, "mesh": mesh, "at_m": cockpit.at(0, y, [0.004, 0, -0.27]), "scale": round(min(1.0, 0.82 * k), 3), "recline_deg": 6, "clip": "Oturma_Bekleme",
            "grip_clip": PILOT + "Armature_Kokpit_Ucus", "look": {"readout": "control.roll", "scale": 0.4},
            "reach": [grip(outer), lever if flying else grip(inner), reach("sag_ayak", cockpit.at(0, y, [0.8, 0.1, -0.6])), reach("sol_ayak", cockpit.at(0, y, [0.8, -0.1, -0.6]))]}


def helicopter_crew(cockpit, seat, y, mesh, row=0, military=True):
    k = cockpit.places[row][1]
    more = {"clip": "Kokpit_Ucus", "head_gear": ["M_kaucuk"]} if military else {"clip": "Oturma_Bekleme", "grip_clip": PILOT + "Armature_Kokpit_Ucus"}
    return {"seat": seat, "mesh": mesh, "at_m": cockpit.at(row, y, [0.01, 0, -0.27]), "scale": round(min(1.0, 0.82 * k), 3), "recline_deg": 6 if military else 2, "look": {"readout": "control.cyclic_roll", "scale": 0.5}, **more,
            "reach": [reach("sag_el", cockpit.at(row, y, [0.4, 0.03, -0.34]), [1, -0.1, 0.05], [0, -1, 0],
                            [{"readout": "control.cyclic_pitch", "move": [-1, 0, 0], "scale": 0.03}, {"readout": "control.cyclic_roll", "move": [0, 1, 0], "scale": 0.03}]),
                      reach("sol_el", cockpit.at(row, y, [0.2, -0.27, -0.33]), [1, 0.1, -0.25], [0.2, 0.2, -1], [{"readout": "control.collective", "move": [0.3, 0, 1], "scale": 0.12}]),
                      reach("sag_ayak", cockpit.at(row, y, [0.8, 0.12, -0.62])), reach("sol_ayak", cockpit.at(row, y, [0.8, -0.12, -0.62]))]}


# Işıklar -----------------------------------------------------------------------------------------------------------------
def aviation_lights(m, offset, nose_bone=None, landing=None):
    look = m["look"]
    lamps, beams = [], []
    red, green, white = ([point(c) for c, _ in look.get(k, [])] for k in ("M_KirmiziIsik", "M_YesilIsik", "M_InisFari"))
    left, middle = [p for p in red if p[1] < -0.2], [p for p in red if abs(p[1]) <= 0.2]
    if left:
        lamps.append({"light": "seyir", "materials": ["M_KirmiziIsik"], "side": "sol"})
    if green:
        lamps.append({"light": "seyir", "materials": ["M_YesilIsik"]})
    if middle:
        lamps.append({"light": "carpisma", "materials": ["M_KirmiziIsik"], "side": "orta", "level": 4, "fade_s": 0})
    if white:
        lamps += [{"light": "taksi_fari", "materials": ["M_InisFari"], "level": 0.3}, {"light": "inis_fari", "materials": ["M_InisFari"]}]
        x = max(p[0] for p in white)
        front = [round(x + 0.08, 3), 0, round(sum(p[2] for p in white) / len(white), 3)]
    else:
        front = landing
    big = m["box"][1][0] > 12
    where = {"bone": nose_bone} if white and nose_bone else {}
    beams.append({"light": "taksi_fari", **where, "at_m": front, "pitch_deg": -3, "candela": 90000 if big else 60000, "inner_deg": 45, "outer_deg": 55, "range_m": 120, "color": WHITE, "shadow": True, "profile": SHOP + "P_TaksiFari"})
    beams.append({"light": "inis_fari", **where, "at_m": front, "pitch_deg": -3, "candela": 600000 if big else 300000, "inner_deg": 30, "outer_deg": 40, "range_m": 500, "color": WHITE, "profile": SHOP + "P_InisFari"})
    for places, color in ((left, RED), (green, GREEN)):
        beams += [{"light": "seyir", "at_m": r([p[0] + 0.05, p[1] + math.copysign(0.06, p[1]), p[2]]), "candela": 25, "range_m": 6, "color": color} for p in places]
    height = (m["box"][0][2] + m["box"][1][2]) / 2
    beams += [{"light": "carpisma", "at_m": r([p[0], 0, p[2] + (0.14 if p[2] > 0.4 * height else -0.14)]), "candela": 800, "range_m": 40, "color": [1, 0.04, 0.02], "fade_s": 0} for p in middle]
    return lamps, beams


def cockpit_light(cockpit, row, civil):
    c, k, _ = cockpit.places[row]
    return {"light": "kokpit", "at_m": r([c[0] + 0.42 * k, 0, c[2] + (0.42 if civil else 0.287) * k]), "candela": 2.0 if civil else 0.7, "range_m": 3 if civil else 2, "radius_m": 0.03, "specular": 0, "color": [0.55, 0.9, 0.75]}


# Uçaklar ------------------------------------------------------------------------------------------------------------------
SMOKE = {"color": [0.72, 0.72, 0.75]}


def touchdown(readout, at, size=1.0):
    return {"when": [{"readout": "airspeed", "from": 12, "to": 45}], "burst": {"readout": f"wheel.{readout}.travel", "above": 0.015, "count": 16}, "at_m": at, "velocity_mps": [0, 0, 0.9], "spread_mps": 1.6,
            "carry": 0.22, "drag_per_s": 1.8, "life_s": [0.8, 2.0], "size_m": r([0.35 * size, 2.4 * size]), "opacity": 0.34, **SMOKE}


def exhaust(at, velocity, load, size, dark=0.3, rate=14):
    """Boşta ince, yükte koyulaşan egzoz."""
    base = {"at_m": at, "velocity_mps": velocity, "spread_mps": 0.25, "carry": 0.6, "drag_per_s": 2.2, "life_s": [0.4, 0.9], "size_m": size, "color": [dark, dark, dark]}
    return [{"when": [{"readout": load[0]}], "rate_per_s": rate, "opacity": 0.03, **base}, {"when": [{"readout": load[0]}, {"readout": load[1], "from": 0.25, "to": 1}], "rate_per_s": 2 * rate, "opacity": 0.075, **base}]


def spinner(m, bone, readout, axis, scale=None, clockwise=False, **more):
    b = m["blades"][bone]
    blades = [x for x in b["materials"] if x in ("M_PervaneSiyah", "M_PervaneUc", "M_RotorPali")]
    out = {"bone": bone, "readout": readout, "axis": axis, "radius_m": b["radius"], "hub_m": round(0.12 * b["radius"], 2), "blades": b["count"], "chord_m": b["chord"], "tip_m": round(0.05 * b["radius"], 3),
           "color": [0.02, 0.021, 0.02], "tip_color": [0.55, 0.4, 0.03]}
    if scale:
        out["scale"] = scale
    if "M_PervaneSiyah" in blades:
        out["hide"] = blades
    return {**out, **more}


def plane(id, t, model):
    m, visual = model_entry(model)
    e = load(CORE, "data", "entities", id + ".json")
    g = Layout(t)
    offset = r([-g.x0, 0, -g.z0])
    visual.update(rig=id, offset_m=offset)
    bones, clips = [], []
    surfaces = {s["name"]: s for s in e["surfaces"]}
    move = m["clips"]
    fighter = "stabilator" in surfaces
    left = lambda b: b.endswith("_L")
    biggest = lambda c, skip=(): max((abs(v[1]) for b, v in c.items() if not b.startswith(skip)), default=1)

    # Kumanda yüzeyleri: çekirdeğin tam kumandada verdiği işaret, firar kenarının gideceği yöne çevrilir.
    c = move.get("Kumanda_Yunuslama", {})
    pitch = "stabilator" if fighter else "elevator"
    for b, (axis, angle, _) in c.items():
        s = math.copysign(1, surfaces[pitch]["pitch_deg"]) * (-1 if b.startswith("Canard") else 1)
        bones.append(turn(b, "surface." + pitch, hinge(axis, "y"), s * abs(angle) / biggest(c, ("Canard",))))
    c = move.get("Kumanda_Yatis", {})
    for b, (axis, angle, _) in c.items():
        s = math.copysign(1, surfaces["aileron"]["roll_deg"]) * (-1 if left(b) else 1)
        bones.append(turn(b, "surface.aileron", hinge(axis, "y"), s * abs(angle) / biggest(c)))
    for b, (axis, angle, _) in move.get("Kumanda_Sapma", {}).items():
        bones.append(turn(b, "surface.rudder", hinge(axis, "z"), -math.copysign(1, surfaces["rudder"]["yaw_deg"])))
    if "leading_edge_flap" in surfaces:
        bones += [turn(b, "surface.leading_edge_flap", hinge(v[0], "y"), 1) for c in ("Flap_Ac", "Slat_Ac") for b, v in move.get(c, {}).items() if b.startswith("Slat")]
    if "flap" in surfaces:
        c = move.get("Flap_Ac", {})
        most = max((abs(v[1]) for b, v in c.items() if b.startswith("Flap")), default=1)
        bones += [turn(b, "surface.flap", hinge(v[0], "y"), abs(v[1]) / most * (1 if b.startswith("Slat") else -1)) for b, v in c.items()]
    if "spoiler" in surfaces:
        bones += [turn(b, "surface.spoiler", hinge(v[0], "y"), 1) for b, v in move.get("Spoyler_Ac", {}).items()]

    # İniş takımı.
    for b, (axis, _, _) in move.get("BurunTeker_Yon", {}).items():
        bones.append({"bone": b, "readout": "wheel.burun.steer", "rotate": r(hinge(axis, "z"))})
    for b in m["bones"]:
        if re.match(r"(Nose|Main|Body)Wheel", b):
            low, high = m["parts"][b]
            bones.append({"bone": b, "readout": "wheel_distance", "rotate": [0, 1, 0], "scale": round(2 / (high[2] - low[2]), 3)})
    visual["clips"] = {}
    if "InisTakimi_Kapa" in move:
        visual["clips"]["takim"] = clip(m, model, "InisTakimi_Kapa")
        clips.append({"clip": "takim", "readout": "gear_position", "from": 1, "to": 0})
    sink = t.get("sink", 0.10)
    if "Amortisor" in move:
        visual["clips"]["amortisor"] = clip(m, model, "Amortisor")
        for leg, wheel in (("Main", "ana"), ("Body", "govde")):
            for side, name in (("L", "sol"), ("R", "sag")):
                group = [b for b in move["Amortisor"] if b.startswith(leg) and b.endswith("_" + side)]
                if group:
                    half = abs(move["Amortisor"][f"{leg}Oleo_{side}"][2][2]) / 2
                    clips.append({"clip": "amortisor", "bones": group, "readout": f"wheel.{wheel}_{name}.travel", "from": round(sink + half, 3), "to": round(sink - half, 3), "rest_at": 0.5})
        group = [b for b in move["Amortisor"] if b.startswith("Nose")]
        half = abs(move["Amortisor"]["NoseOleo"][2][2]) / 2
        clips.append({"clip": "amortisor", "bones": group, "readout": "wheel.burun.travel", "from": round(sink + half, 3), "to": round(sink - half, 3), "rest_at": 0.5})

    # Motorlar: çekirdekteki sıra soldan sağa.
    jets, props = e.get("engines", []), e.get("propeller_engines", [])
    engines = jets or props
    number = lambda i: f"_{i + 1}" if len(engines) > 1 else ""
    sides = {1: [""], 2: ["_L", "_R"], 4: ["2_L", "1_L", "1_R", "2_R"]}[len(engines)]
    burning = False
    effects, blurs, burners = [], [], []
    if jets:
        burning = t["engine"].get("wet") is not None
        for b in m["bones"]:
            if b.startswith(("Fan", "Turbine")):
                i = 0 if len(engines) == 1 else sides.index(re.sub(r"^(Fan|Turbine)", "", b))
                bones.append({"bone": b, "readout": "engine_power" + number(i), "from": 0, "to": 50 if burning else 100, "rotate": [1, 0, 0], "integrate": True, "bias": 25, "scale": 60, "while": "engine_running" + number(i)})
    rest = {}
    for i, item in enumerate(props):
        b = "Prop" + sides[i]
        axis = [1, 0, 0]
        bones.append({"bone": b, "readout": f"propeller.{item['name']}.spin", "rotate": [-1, 0, 0], "integrate": True})
        if b.endswith("_L") and m["bones"][b][1] < 0:  # Kargo_01'de soldaki pervaneler sağdakilerin üstünde duruyor
            rest[b] = r([0, 2 * m["bones"][b][1], 0])
        blurs.append(spinner(m, b, f"propeller.{item['name']}.spin", axis, density=1.3))
    if rest:
        visual["bone_offsets_m"] = rest

    # Egzoz ağızları ve art yakıcı.
    nozzle = []
    for i, item in enumerate(jets):
        y = -item["at_m"][1]
        side = sides[i] if len(jets) > 1 else ""
        petals = [m["parts"][b] for b in m["parts"] if re.fullmatch(r"(Petal\d+|Noz[UD])" + side, b)]
        if petals:
            low, high = ([f(p[j][k] for p in petals) for k in range(3)] for j, f in ((0, min), (1, max)))
            centre, half = [low[0], -(low[1] + high[1]) / 2, (low[2] + high[2]) / 2], (high[2] - low[2]) / 2
        else:
            metal = [(point(c), s) for c, s in m["look"].get("M_EgzozMetal", []) if abs(-c[1] - y) < 0.8 * max(1, len(jets) - 1)]
            c, s = min(metal, key=lambda v: (v[0][0], -v[1][2])) if metal and len(jets) == 1 else max(metal, key=lambda v: v[1][1] * v[1][2] - 9 * (v[1][0] > 1.2))
            centre, half = [c[0] - s[0] / 2, y if len(jets) > 1 else 0, c[2]], min(s[1], s[2]) / 2
        nozzle.append((centre, half))
        if burning:
            power = "engine_power" + number(i)
            open_, dry = (0.79 * half, 0.63 * half) if "Petal01" + side in m["parts"] else (0.95 * half, 0.8 * half)
            burners.append({"readout": power, "from": 50, "to": 100, "heat": [{"readout": power, "from": 0, "to": 50}], "at_m": r([centre[0] + 0.02, centre[1], centre[2]]), "inside_m": 1.75 if "Petal01" + side in m["parts"] else 0.9,
                            "radius_m": round(open_, 3), "radius_dry_m": round(dry, 3), "length_m": 7.5, "cell_m": 1.1, "candela": 14000, "range_m": 45})
    if burning:
        if "Nozul_Ac" in move:
            visual["clips"]["egzoz"] = clip(m, model, "Nozul_Ac")
            for i in range(len(jets)):
                group = [b for b in move["Nozul_Ac"] if len(jets) == 1 or b.endswith(sides[i])]
                clips.append({"clip": "egzoz", **({"bones": group} if len(jets) > 1 else {}), "readout": "engine_power" + number(i), "from": 50, "to": 100})
        if "M_AlevTutucu" in m["materials"]:
            visual.setdefault("lamps", []).append({"readout": "engine_power" + number(0), "from": 50, "to": 60, "materials": ["M_AlevTutucu"], "fade_s": 0.1})

    # Efektler: teker dumanı, manevrada kanat buğusu, yüksekte yoğuşma izi.
    big = max(1.0, min(2.6, m["box"][1][0] / 12))
    for leg, (x, y, _) in g.legs.items():
        for name, s in (("sol", -1), ("sag", 1)):
            effects.append(touchdown(("ana_" if leg == "Main" else "govde_") + name, r([x, s * y, 0.05]), big))
    span = m["box"][1][1]
    tips = [point(c) for c, _ in m["look"]["M_KirmiziIsik"] if c[1] > 0.7 * span]
    tip = tips[0] if tips else [0.0, -span, g.z0]
    if fighter:
        visual["vapors"] = [{"when": [{"readout": "load_factor", "from": 3.4, "to": 6.8}, {"readout": "airspeed", "from": 110, "to": 180}], "root_m": root, "tip_m": edge, "length_m": long, "tip_length_m": short,
                             "thick_m": 0.32 if first else 0.3, "core_m": 0.26 if first else 0.1, "spread": 0.06 if first else 0.12, "strength": strength}
                            for (root, edge, long, short, strength), first in zip(VAPORS[id], (len(VAPORS[id]) > 1, False))]
        effects.append({"trail": True, "when": [{"readout": "load_factor", "from": 3.5, "to": 6.5}, {"readout": "airspeed", "from": 100, "to": 170}], "places_m": [r([tip[0] - 0.7, s * span * 0.995, tip[2]], 2) for s in (-1, 1)],
                        "life_s": [0, 0.7], "size_m": [0.07, 0.3], "opacity": 0.75, "color": [0.95, 0.96, 1]})
    if jets:
        size = max(1.0, 0.8 * nozzle[0][1] / 0.45)
        effects.append({"trail": True, "when": [{"readout": "altitude", "from": 8200, "to": 9600}, {"readout": "airspeed", "from": 120, "to": 170}], "places_m": [r([c[0] - 15, c[1], c[2]], 1) for c, _ in nozzle],
                        "life_s": [0, 14], "size_m": r([size, 8 * size], 1), "opacity": 0.95, "color": [0.95, 0.96, 1]})
    else:  # pervaneli: motor kaportasının yanındaki egzoz
        pipes = [point(c) for c, s in m["look"].get("M_EgzozMetal", []) if c[0] > 0 and s[2] > 0.1]
        for i, item in enumerate(props):
            y = -item["at_m"][1]
            near = [p for p in pipes if abs(abs(p[1]) - abs(y)) < 1.2 and (len(props) == 1 or p[1] * y > 0 or p[1] * y < 0 and model == "Kargo_01")]
            if near:
                p = min(near, key=lambda q: abs(q[1] - y))
                p = [p[0] - 0.15, math.copysign(p[1], y) if len(props) > 1 else p[1], p[2]]
                effects += exhaust(r(p), [-9, 0, 0.3], ("engine_running" + number(i), "control.throttle" + number(i)), [0.15, 0.8])
    # Işıklar ve kokpit.
    cockpit = Cockpit(m)
    lamps, beams = aviation_lights(m, offset, "NoseStrut" if "NoseStrut" in m["bones"] else None, landing=r([m["box"][1][0] - 0.45, 0, 0.45 * g.z0]))
    running, lever = "engine_running" + number(0), "control.throttle" + number(0)
    seats = {s["name"]: s["at_m"] for s in e["seats"]}
    hidden, crew, displays, row_y = [], [], [], 0
    if cockpit.fighter:
        crew.append(fighter_crew(cockpit, "pilot", 0, lever))
        if "arka" in seats and len(cockpit.places) > 1:
            crew.append(fighter_crew(cockpit, "arka", 1, lever))
        for row in range(len(crew)):
            x, _, z = cockpit.places[row][2]
            s = min(1, cockpit.places[row][1])
            displays.append({"pages": ["yedek"], "at_m": r([x + 0.006, -0.165 * s, z - 0.234]), "width_m": 0.26, "height_m": 0.0884, "width_px": 1024, "height_px": 348})
            displays.append({"pages": ["uyari"], "at_m": r([x + 0.006, 0.185 * s, z - 0.249]), "width_m": 0.22, "height_m": 0.1188, "width_px": 768, "height_px": 415})
        eye = cockpit.at(0, 0, [0.124, 0, 0.322])
        eye[2] = max(eye[2], round(cockpit.places[0][2][2] + 0.25, 3))  # koltuğu alçak modelde de göz panelin üstünden bakar
        eye = add(eye, offset)
        view = (-13, 70)
    else:
        single = id in ("cessna172", "u28a")
        y = abs(seats["pilot"][1]) if single else abs(cockpit.places[0][0][1])
        if id == "u28a":
            y = 0.36
        crew = [airline_crew(cockpit, "pilot", -y, CIVIL[0], True, lever), airline_crew(cockpit, "yardimci", y, CIVIL[1], False, lever)]
        row_y = -y
        eye = add(cockpit.at(0, row_y, [-0.02, 0, 0.24] if id == "cessna172" else [0.12, 0, 0.36]), offset)  # Cessna'da tavan alçaktır
        view = (-14, 78)
    if id in WIDE:
        displays = wide_panel(visual, model, WIDE[id], running)
        eye, view = add(WIDE[id]["eye"], offset), (-9, 72)
    else:
        displays.append({"pages": ["ucus", "yon", "motor", ""], "material": "M_Gosterge", "width_px": 2560, "height_px": 640, "readout": running})
    if "M_HUD" in m["look"] and id not in WIDE:
        displays.append({"pages": ["bas_ustu"], "material": "M_HUD", "look": SHOP + "M_Hud", "width_px": 1024, "height_px": 1024, "readout": running})
        if "M_HudYazi" in m["materials"]:
            hidden.append("M_HudYazi")
    beams += [cockpit_light(cockpit, i, not cockpit.fighter) for i in range(len(crew) if cockpit.fighter else 1)]
    length = m["box"][1][0] - m["box"][0][0]
    visual["camera"] = camera(length, m["box"][1][2], eye, *view, focus=[round(offset[0] * 0.3, 1), 0, round(0.1 * m["box"][1][2], 1)])

    # Yükler: modeldeki her askı kemiği en yakın takma noktasına bağlanır; boşken görünmez.
    mounts = {}
    points = [(p["name"], p["at_m"]) for p in e.get("mounts", []) if p["name"].startswith("kanat")]
    for side, name in (("_L", "sol"), ("_R", "sag")):
        stores = sorted((b for b in m["bones"] if b.startswith("Store") and b.endswith(side)), key=lambda b: abs(m["bones"][b][1]))
        own = sorted((p for p in points if p[0].endswith(name)), key=lambda p: abs(p[1][1]))
        for i, b in enumerate(stores):
            if own:
                mounts.setdefault(own[min(i, len(own) - 1)][0], []).append(b)
    if mounts:
        visual["mount_bones"] = mounts
    for key, value in (("blurs", blurs), ("burners", burners), ("effects", effects), ("displays", displays), ("crew", crew), ("beams", beams), ("hidden_materials", hidden)):
        if value:
            visual[key] = value
    if not visual["clips"]:
        del visual["clips"]
    return visual, {"bones": bones, **({"clips": clips} if clips else {}), "lamps": lamps}


# Helikopterler ------------------------------------------------------------------------------------------------------------
def helicopter(id, t, model):
    m, visual = model_entry(model)
    e = load(CORE, "data", "entities", id + ".json")
    pair = ("RotorF", "RotorB") if t.get("tandem") else ("RotorB", "RotorA") if t.get("second") else ("Rotor", None)
    x0 = t["origin"] if "origin" in t else m["bones"]["Rotor"][0]
    offset = r([-x0, 0, -t["z"]])
    visual.update(rig=id, offset_m=offset)
    way = 1 if t.get("clockwise") else -1  # üstten bakınca saat yönü Unreal'da artı z çevresindeki dönmedir
    bones, blurs, effects = [], [], []
    for bone, name, s in ((pair[0], "main", way), (pair[1], "second", -way)):
        if bone:
            bones += [turn(bone + "Pitch", f"rotor.{name}.aft", [0, -1, 0], 1), turn(bone + "Roll", f"rotor.{name}.right", [-1, 0, 0], 1), turn(bone, f"rotor.{name}.angle", [0, 0, s], 1)]
            blurs.append(spinner(m, bone, f"rotor.{name}.speed", [0, 0, 1], DEG, offset_m=-0.05))
    if "TailRotor" in m["blades"]:
        bones.append(turn("TailRotor", "rotor.tail.angle", [0, 1, 0], 1))
        blurs.append(spinner(m, "TailRotor", "rotor.tail.speed", [0, 1, 0], DEG, hide_bone=True, density=1.5))
    # Yerdeki toz halkası çekilen ağırlıkla büyür.
    lift = t["mass"] * 9.81
    big = t["radius"] / 6.7
    centres = [m["bones"][b][0] for b in pair if b] if t.get("tandem") else [x0]
    for x in centres:
        effects.append({"when": [{"readout": "radar_altitude", "from": round(13 * big, 1), "to": 3}, {"readout": "rotor_thrust", "from": round(0.35 * lift), "to": round(1.1 * lift)}], "drop": {"readout": "radar_altitude"},
                        "at_m": r([x, 0, 0.25]), "ring_m": round(5.5 * big, 1), "outward_mps": 11, "rate_per_s": round(95 / len(centres)), "velocity_mps": [0, 0, 0.7], "spread_mps": 1.2, "drag_per_s": 0.9, "life_s": [1.0, 2.4],
                        "size_m": r([0.8 * big, 4.2 * big], 1), "opacity": 0.22, "color": [0.5, 0.44, 0.34]})
    count = t["engines"]
    pipes = [(point(c), s) for c, s in m["look"].get("M_EgzozMetal", []) if c[2] > 0.45 * m["box"][1][2] and c[0] > m["box"][0][0] + 0.25 * (m["box"][1][0] - m["box"][0][0])]
    if not pipes:  # görünür egzozu olmayan modelde rotorun arkası
        pipes = [([x0 - 1.6, 0, 0.8 * m["bones"][pair[0]][2]], [0, 0.4, 0.4])]
    if len(pipes) == 1 and count == 2:
        c, s = pipes[0]
        pipes = [([c[0], c[1] + k * s[1] * 0.35, c[2]], s) for k in (-1, 1)]
    for i, (c, s) in enumerate(sorted(pipes, key=lambda p: p[0][1])[:count]):
        side = 0 if c[1] == 0 else math.copysign(1.4, c[1])
        effects += exhaust(r([c[0] - 0.25, c[1] + 0.05 * side, c[2] + 0.03]), [-13, side, 0.5], ("engine_running" + (f"_{i + 1}" if count > 1 else ""), "control.collective"), [0.3, 1.4])
    cockpit = Cockpit(m)
    lamps, beams = aviation_lights(m, offset, landing=r([0.55 * m["box"][1][0] if m["box"][1][0] < 6 else 0.62 * min(m["box"][1][0], 7.5), 0, 0.42 * t["z"]]))
    for b in beams[:2]:
        b["pitch_deg"] = -12 if b["light"] == "taksi_fari" else -10
    military = id in ("ah64d", "uh60m", "ch47f", "as550", "ka27")
    seats = {s["name"]: -s["at_m"][1] for s in e["seats"]}
    if "nisanci" in seats:  # önde nişancı, arkada pilot
        crew = [helicopter_crew(cockpit, "nisanci", 0, PILOT, 0), helicopter_crew(cockpit, "pilot", 0, PILOT, 1)]
        crew = HAND["types"]["ah1p"]["crew"]  # aynı model, elle yerleştirilmiş
        row, y = 1, 0
    else:
        frame = max(c[1] for c, _ in ((point(c), s) for c, s in m["look"]["M_EkranCerceve"]))
        separate = [abs(c[1]) for c, s in m["look"]["M_KoltukGri"] if abs(c[0] - cockpit.places[0][0][0]) < 0.2 and abs(c[1]) > 0.2]
        y = separate[0] if separate else round(0.415 * cockpit.places[0][1], 2) if id != "as550" else 0.3
        crew = [helicopter_crew(cockpit, "pilot", y, PILOT if military else CIVIL[0], military=military), helicopter_crew(cockpit, "yardimci", -y, PILOT if military else CIVIL[1], military=military)]
        row = 0
    running = "engine_running" + ("_1" if count > 1 else "")
    two = max(s[3] for s in m["screens"]) < 0.6
    displays = [{"pages": ["ucus", "motor", "", ""] if two else ["ucus", "yon", "motor", ""], "material": "M_Gosterge", "width_px": 2560, "height_px": 640, "readout": running}]
    eye = cockpit.at(row, y, [0.15, 0, 0.36])
    panel = cockpit.places[row][2]
    down = math.degrees(math.atan2(eye[2] - panel[2], panel[0] - eye[0]))  # ekranlar gözden bu kadar aşağıda
    eye = add(eye, offset)
    beams += [cockpit_light(cockpit, i, True) for i in range(len(cockpit.places) if "nisanci" in seats else 1)]
    length = m["box"][1][0] - m["box"][0][0]
    visual["camera"] = camera(length, m["box"][1][2], eye, -round(min(20, max(13, down - 19))), 74 if down < 39 else 82, [round(-0.08 * length, 1), 0, 0.5])
    names = {p["name"] for p in e.get("mounts", [])}
    if id == "ah64d":
        mounts = {k: v for k, v in HAND["types"]["ah1p"]["mount_bones"].items() if k in names}
        visual["mount_bones"] = mounts
        visual["hidden_bones"] = [b for b in m["bones"] if b.startswith("Store") and not any(b in v for v in mounts.values())]
        if not visual["hidden_bones"]:
            del visual["hidden_bones"]
    elif any(b.startswith("Store") for b in m["bones"]):
        visual["hidden_bones"] = [b for b in m["bones"] if b.startswith("Store")]
    for key, value in (("blurs", blurs), ("effects", effects), ("displays", displays), ("crew", crew), ("beams", beams)):
        visual[key] = value
    return visual, {"bones": bones, "lamps": lamps}


# Kara araçları ------------------------------------------------------------------------------------------------------------
# Egzozun çıktığı yer ve üflediği yön (Unreal ekseni).
PIPES = {"m1a2": ([-6.35, 0, 1.25], [-3, 0, 0.4]), "leopard2a4": ([-6.4, 0.95, 1.25], [-3, 0, 0.3]), "m60t": ([-5.72, 0, 1.3], [-3, 0, 0.4]), "t72": ([-3.65, -1.85, 1.25], [0, -3, 0.2]), "t90m": ([-3.65, -1.85, 1.25], [0, -3, 0.2]),
         "m113": ([-0.3, 0.8, 1.95], [0, 1, 1.5]), "m2a2": ([-0.6, 1.0, 1.95], [0, 1.5, 1.2]), "bmp2": ([-0.5, 1.0, 1.65], [0, 1, 1.5]), "t155": ([-1.0, 1.55, 1.6], [0, 2, 0.8]), "btr80": ([-5.9, 1.3, 1.6], [-2, 0.5, 0.3]),
         "m1126": ([-0.2, 1.2, 1.9], [0, 1.5, 1]), "m1025": ([-3.9, 0.6, 0.45], [-1.5, 0.5, 0]), "cougar": ([-1.6, 1.25, 0.8], [0, 2, 0.1]), "m1083": ([-1.05, 1.0, 2.7], [-0.5, 0, 1.6]), "m142": ([-1.05, 1.0, 2.7], [-0.5, 0, 1.6]),
         "pikap": ([-2.62, -0.45, 0.27], [-2.2, 0, 0.1]), "kutu_kamyon": ([-2.6, 1.05, 0.55], [-1, 1.5, 0])}
FRONT = {"kisa_far": dict(yaw_deg=1.5, candela=22000, inner_deg=50, outer_deg=60, range_m=120, color=[1, 0.93, 0.82], shadow=True, profile=SHOP + "P_KisaFar", pitch_deg=0),
         "uzun_far": dict(candela=50000, inner_deg=35, outer_deg=45, range_m=220, color=[1, 0.95, 0.88], profile=SHOP + "P_UzunFar", pitch_deg=0.3)}


def ground(id, t, model):
    m, visual = model_entry(model)
    made = model in MADE.values()
    visual.update(rig=id, offset_m=[-1.55, 0, 0] if id == "pikap" else [0, 0, 0])
    shift = visual["offset_m"][0]
    bones, effects, look = [], [], m["look"]
    e = load(CORE, "data", "entities", id + ".json")
    four = len(t["axles"]) == 2 and not t["tracked"]
    wheel = lambda i, side: (("on_", "arka_")[i] if four else f"aks_{i + 1}_") + side
    for i, steer in enumerate(t["steer"]):
        for side, name in (("L", "sol"), ("R", "sag")):
            if made:
                arm, spin = f"Arm{i + 1}_{side}", f"Wheel{i + 1}_{side}"
            else:
                spin = ("Wheel_F", "Wheel_R")[i] + side
                arm = "Steer_F" + side if i == 0 else spin
            bones.append({"bone": arm, "readout": f"wheel.{wheel(i, name)}.travel", "move": [0, 0, 1]})
            if steer:
                bones.append({"bone": arm, "readout": f"wheel.{wheel(i, name)}.steer", "rotate": [0, 0, 1]})
            bones.append({"bone": spin, "readout": f"wheel.{wheel(i, name)}.spin", "rotate": [0, 1, 0]})
    rig = {}
    if t["tracked"]:
        pitch = float(open(os.path.join(HERE, "..", "Saved", "Uretilen", model, "palet.txt"), encoding="ascii").read())
        rig["tracks"] = [{"morph": f"Palet_{s}", "readout": f"track.{n}.travel", "pitch_m": round(pitch, 4)} for s, n in (("L", "sol"), ("R", "sag"))]
        for part in ("Sprocket", "Idler"):
            for s, n in (("L", "sol"), ("R", "sag")):
                low, high = m["parts"][f"{part}_{s}"]
                rolling = (high[2] - low[2]) / 2 - (0.02 if part == "Sprocket" else 0)
                bones.append({"bone": f"{part}_{s}", "readout": f"track.{n}.travel", "rotate": [0, 1, 0], "scale": round(1 / rolling, 3)})

    # Lambalar.
    has = lambda name: name in m["materials"]
    lamps = [{"light": "gunduz_fari", "materials": ["M_GunduzFari"]}, {"light": "park", "materials": ["M_GunduzFari"], "level": 0.12}, {"light": "park", "materials": ["M_StopIsik"], "level": 0.1}]
    if has("M_BeyazLamba"):
        lamps.append({"light": "park", "materials": ["M_BeyazLamba"]})
    lamps += [{"light": "kisa_far", "materials": ["M_Mercek"], "level": 0.35}, {"light": "uzun_far", "materials": ["M_Mercek"], "level": 1}, {"light": "fren", "materials": ["M_StopIsik"]}, {"light": "geri", "materials": ["M_GeriVites"]},
              {"light": "sinyal_sol", "materials": ["M_Sinyal"], "side": "sol"}, {"light": "sinyal_sag", "materials": ["M_Sinyal"], "side": "sag"}]
    front = max((point(c) for c, _ in look["M_Mercek"]), key=lambda c: (round(c[0], 1), c[2]))
    rear = min((point(c) for c, _ in look["M_StopIsik"]), key=lambda c: c[0])
    tail = m["box"][0][0]
    head = [round(front[0] + 0.12, 3), round(abs(front[1]), 3), front[2]]
    back = [round(min(rear[0], tail + 0.3) - 0.08, 3), round(abs(rear[1]), 3), rear[2]]
    beams = [{"light": k, "at_m": head, "mirror": True, **v} for k, v in FRONT.items()]
    red = dict(mirror=True, yaw_deg=180, pitch_deg=-10, inner_deg=30, outer_deg=75, color=[1, 0.03, 0.015])
    beams += [{"light": "park", "at_m": back, "candela": 6, "range_m": 5, **red}, {"light": "fren", "at_m": back, "candela": 40, "range_m": 12, **red},
              {"light": "geri", "at_m": [back[0], back[1], round(back[2] - 0.1, 3)], "mirror": True, "yaw_deg": 180, "pitch_deg": -8, "candela": 220, "inner_deg": 20, "outer_deg": 65, "range_m": 15}]
    for side, s in (("sol", -1), ("sag", 1)):
        blink = dict(inner_deg=30, outer_deg=75, candela=90, range_m=8, color=AMBER)
        beams += [{"light": "sinyal_" + side, "at_m": [head[0], round(s * (head[1] + 0.12), 3), head[2]], "yaw_deg": 40 * s, **blink}, {"light": "sinyal_" + side, "at_m": [back[0], round(s * back[1], 3), round(back[2] + 0.1, 3)], "yaw_deg": 180 - 20 * s, **blink}]

    # Tekerlek kayması, palet tozu ve egzoz.
    half, width = t["half"], (t.get("track") or 0.3)
    for i, x in enumerate(t["axles"]):
        if t["tracked"] and i not in (0, len(t["axles"]) - 1):
            continue
        for s, n in ((-1, "sol"), (1, "sag")):
            effects.append({"when": [{"readout": f"wheel.{wheel(i, n)}.slide", "from": 2.5, "to": 9}], "at_m": r([x - shift, s * half, 0.04]), "rate_per_s": 70, "velocity_mps": [0, 0, 0.5], "spread_mps": 0.6, "carry": 0.3, "drag_per_s": 1.6,
                            "life_s": [0.7, 1.7], "size_m": [0.35, 2.0], "opacity": 0.45, "color": [0.78, 0.78, 0.8]})
    if t["tracked"]:
        effects.append({"when": [{"readout": "speed", "from": 3, "to": 14}], "places_m": [r([t["axles"][-1] - 0.5, s * half, 0.12]) for s in (-1, 1)], "rate_per_s": 45, "velocity_mps": [-0.8, 0, 0.8], "spread_mps": 0.7, "carry": 0.25,
                        "drag_per_s": 1.4, "life_s": [0.8, 2.2], "size_m": [0.4, 2.6], "opacity": 0.16, "color": [0.5, 0.45, 0.36]})
    at, blow = PIPES[id]
    heavy = t["engine"]["power"] > 300000
    effects += exhaust(at, blow, ("engine_running", "control.throttle"), [0.14, 1.1] if heavy else [0.08, 0.6], 0.25, 24)

    # Sürücü ve kabin.
    seat = t["crew"][0]
    x, y, z = seat[1] - shift, -seat[2], seat[3]
    if "SteeringWheel" in m["bones"]:
        pivot = point(m["bones"]["SteeringWheel"])
        low, high = m["parts"]["SteeringWheel"]
        tilt = math.atan2(0.643, 0.766) if made else math.pi / 2 - math.atan2(high[0] - low[0], high[2] - low[2])
        axis = [-math.sin(tilt), 0, math.cos(tilt)]
        rim, lock = (0.22, 16 if t["mass"] > 6000 else 11) if made else ((high[1] - low[1]) / 2, 16 if t["mass"] > 6000 else 8.4)
        bones.append({"bone": "SteeringWheel", "readout": "steering", "rotate": r(axis), "scale": lock})
        across, up = [0, 1, 0], [math.cos(tilt), 0, math.sin(tilt)]
        grip = lambda s: r([pivot[k] + rim * (0.92 * s * across[k] + 0.25 * up[k]) for k in range(3)])
        flat = tilt < 0.9  # kamyon direksiyonu: avuç aşağı bakar
        if made:
            hip = [pivot[0] - 0.47, y, pivot[2] - 0.02]
        else:
            c, size = min(((point(c), s) for c, s in look["M_KoltukKumas"]), key=lambda v: (v[0][1] > 0.05, -v[0][0]))
            hip = [0.29 - 0.0 if id == "pikap" else c[0] + 0.02, pivot[1], 0.9 if id == "pikap" else c[2] - 0.25]
            if id == "pikap":
                hip = [pivot[0] - 0.44, pivot[1], pivot[2] - 0.2]
        hands = []
        for s, limb in ((-1, "sol_el"), (1, "sag_el")):
            hands.append(reach(limb, grip(s), [1, -0.25 * s, 0.1] if flat else [1, -0.15 * s, 0.35], [0.2, -0.6 * s, -0.9] if flat else [0, -s, -0.2],
                               [{"readout": "steering", "rotate": r(axis), "scale": lock, "limit": 0.9}], pivot_m=pivot))
        floor = hip[2] - (0.42 if flat else 0.3)
        feet = [reach("sag_ayak", r([hip[0] + (0.57 if flat else 0.66), hip[1] + 0.08, floor]), moves=[{"readout": "control.throttle", "move": [1, 0, -0.3], "scale": 0.03}]), reach("sol_ayak", r([hip[0] + (0.53 if flat else 0.62), hip[1] - 0.13, floor]))]
        visual["crew"] = [{"seat": "surucu", "mesh": SOLDIER if made else DRIVER, "at_m": r(hip), "scale": 0.95, "recline_deg": -8 if flat else 4, "clip": "Oturma_Bekleme", "grip_clip": PILOT + "Armature_Kokpit_Ucus",
                           "look": {"readout": "control.steer", "scale": 0.6}, "reach": hands + feet}]
        eye = [hip[0] + (0.12 if made else 0.05) + shift, hip[1] + (0.14 if made else 0), hip[2] + (0.66 if made else 0.68)]
        view = (-17, 84) if made else (-15, 78)
        beams.append({"light": "tavan", "at_m": r([hip[0] + 0.3, 0, hip[2] + 0.95]), "candela": 1.5, "range_m": 3, "radius_m": 0.05, "specular": 0, "color": [1, 0.86, 0.68]})
        if has("M_Ekran1"):
            limits = {"max_rpm": 4500, "red_rpm": 4000, "max_kmh": 220} if id == "pikap" else {"max_rpm": 3000, "red_rpm": 2400, "max_kmh": 140}
            visual["displays"] = [{"pages": ["arac_gosterge"], "material": "M_Ekran1", "width_px": 1400, "height_px": 504, **limits, "readout": "engine_running"},
                                  {"pages": ["arac_harita"], "material": "M_Ekran2", "width_px": 1000, "height_px": 580, "readout": "engine_running"}]
        if has("M_Ayna"):
            glass = [point(c) for c, _ in look["M_Ayna"]]
            side = [sum(p[k] for p in glass if p[1] < -0.8) / max(1, sum(p[1] < -0.8 for p in glass)) for k in range(3)]
            middle = [p for p in glass if abs(p[1]) < 0.4 or not made and p[2] > side[2] + 0.2 and abs(p[1]) < 1]
            centre = [sum(p[k] for p in middle) / len(middle) for k in range(3)] if middle else [side[0], 0, side[2]]
            visual["mirrors"] = [{"material": "M_Ayna", "left_m": r(side), "center_m": r(centre), "right_m": r([side[0], -side[1], side[2]]), "eye_m": r([hip[0] + 0.05, hip[1], hip[2] + 0.68])}]
    else:  # kapalı araç: göz sürücü kapağının üstünde
        near = [h for key, h in m["top"].items() for gx, gy in [map(float, key.split(","))] if abs(gx - x) < 0.6 and abs(gy + y) < 0.6]
        eye = [x + 0.1, y, max(near) + 0.32]
        low, high = m["parts"].get("Gun", [[9, 9, 9], [9, 9, 9]])
        if low[0] < eye[0] < high[0] and low[1] - 0.15 < -eye[1] < high[1] + 0.15 and eye[2] > low[2] - 0.25:
            eye[1] = round(-high[1] - 0.25, 2)  # sürücüsü topun altında oturan tank: göz topun soluna alınır
        view = (-6, 80)
    length = m["box"][1][0] - m["box"][0][0]
    centre = (m["box"][1][0] + m["box"][0][0]) / 2 + shift
    visual["camera"] = camera(length, t["height"], eye, *view, focus=[round(centre, 1), 0, round(0.42 * t["height"], 2)])
    visual["camera"].update(distance_m=round(1.15 * length + 2, 1), side_m=round(1.0 * length + 1.5, 1), height_m=round(0.2 * length + 1.2, 1))
    visual.update(beams=beams, effects=effects)
    return visual, {"bones": bones, **rig, "lamps": lamps}


# İnsansızlar: modelleri elle kurulmuş iki türünkiyle aynı -------------------------------------------------------------------
def copies():
    types, rigs = {}, {}
    m, visual = model_entry("Turk_TB2")
    base, rig = json.loads(json.dumps(HAND["types"]["anka"])), json.loads(json.dumps(HAND["rigs"]["itici_pervaneli_iha"]))
    g = Layout(insansiz.TB2)
    shrink = 1 / base["scale"]
    visual.update(rig="tb2", offset_m=r([-g.x0, 0, -g.z0]), clips=base["clips"], lamps=base["lamps"], mount_bones=base["mount_bones"])
    visual["beams"] = base["beams"]  # yerler modelin ekseninde
    visual["effects"] = [touchdown("ana_" + n, r([-0.12, s * 0.78, 0.03]), 0.45) for n, s in (("sol", -1), ("sag", 1))]
    visual["blurs"] = [spinner(m, "Prop", "propeller.motor.spin", [1, 0, 0], density=1.6)]
    c = base["camera"]
    visual["camera"] = {"distance_m": round(c["distance_m"] * shrink, 1), "height_m": round(c["height_m"] * shrink, 1), "side_m": round(c["side_m"] * shrink, 1), "focus_m": r([v * shrink for v in c["focus_m"]], 2),
                        "eye_m": r([1.36 - g.x0, 0, 0.38 - g.z0], 2), "eye_pitch_deg": -8}  # kamera küresinin camının önü
    for item in rig["bones"]:
        if item["bone"] == "Aileron_L" or item["bone"] == "Aileron_R":
            axis = hinge(m["clips"]["Kumanda_Yatis"][item["bone"]][0], "y")
            item.update(turn(item["bone"], "surface.aileron", axis, -1 if item["bone"].endswith("_L") else 1))
    types["tb2"], rigs["tb2"] = visual, rig

    m, visual = model_entry("Drone_01")
    base = json.loads(json.dumps(HAND["types"]["phantom3_adv"]))
    visual.update(rig="mavic3pro", offset_m=[0, 0, -0.055], blurs=base["blurs"], camera={**base["camera"], "eye_m": [0.14, 0, -0.03], "distance_m": 1.4})
    types["mavic3pro"], rigs["mavic3pro"] = visual, HAND["rigs"][base["rig"]]
    return types, rigs


def main():
    types, rigs = {}, {}
    tables = {t["id"]: t for t in ucak_turleri.TYPES}
    for id, model in PLANES.items():
        types[id], rigs[id] = plane(id, tables[id], model)
    tables = {t["id"]: t for t in helikopter_turleri.TYPES}
    for id, model in HELICOPTERS.items():
        types[id], rigs[id] = helicopter(id, tables[id], model)
    tables = {t["id"]: t for t in kara_turleri.TYPES}
    for id, model in {**MADE, **TRUCKS}.items():
        types[id], rigs[id] = ground(id, tables[id], model)
    more = copies()
    types.update(more[0])
    rigs.update(more[1])
    people = {"yardimci_pilot": {"source": "07_Karakterler/Sivil_Pilotlar/FBX/SK_SivilPilot_02.fbx", "mesh": CIVIL[1], "animated": True, "dirt": 0}}
    note = "Araclar/gorsel_uret.py üretir, elle değiştirilmez. Alanların anlamı visuals.json'dadır. bone_offsets_m: modelde yanlış yerde duran kemiğin üst kemiğe göre kaydırılması (m). tracks: paletin bir bakla boyu ilerleyişini çizen biçim hedefi."
    with open(os.path.join(HERE, "..", "Data", "visuals_kutuphane.json"), "w", encoding="utf-8", newline="\n") as f:
        section = lambda items: "{\n" + ",\n".join("  " + json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False) for k, v in items.items()) + "\n }"
        f.write("{\n \"note\": " + json.dumps(note, ensure_ascii=False) + ",\n \"people\": " + section(people) + ",\n \"types\": " + section(types) + ",\n \"rigs\": " + section(rigs) + "\n}\n")
    print(len(types), "tür")


main()
