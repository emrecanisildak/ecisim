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
PLACED = load(HERE, "kokpit_yer.json") if os.path.isfile(os.path.join(HERE, "kokpit_yer.json")) else {}  # kokpit_donat.py'nin koydukları
HAND = load(HERE, "..", "Data", "visuals.json")  # elle kurulmuş ilk türler
PLANES = {
    "gripen": "GRIPEN_01", "typhoon": "TYPHOON_01", "f22": "F22_01", "f35a": "F35_01", "su35": "SU35_01", "mirage2000": "MIRAGE_01", "fa18f": "FA18_01", "a10": "A10_01", "mig21": "MIG21_01",
    "t6": "T6_01", "l39": "L39_01", "c130j": "C130_01", "c17": "C17_01", "c295": "C295_01", "a330_mrtt": "A330_01", "cl415": "CL415_01", "u28a": "PC12_01",
    "a320": "HavaYolu_PGS", "a321": "A321_01", "b737_800": "HavaYolu_KLM", "b777_300er": "HavaYolu_THY", "b747_400": "HavaYolu_DLH", "a380": "HavaYolu_UAE", "atr72_600": "ATR72_01", "cessna172": "C172_01", "e7t": "E7T_01", "hurjet": "HURJET_01"}
HELICOPTERS = {"ah1p": "AH1P_01", "ah64d": "AH64D_01", "uh60m": "UH60M_01", "ch47f": "CH47F_01", "ec135": "EC135_01", "as550": "AS550_01", "aw139": "AW139_01", "ka27": "KA27_01", "t129": "T129_01", "gokbey": "T625_01"}  # govde_*.py, helikopter_uret.py
MADE = {"m1a2": "M1A2_01", "m60t": "M60T_01", "t72": "T72_01", "t90m": "T90M_01", "m113": "M113_01", "m2a2": "M2A2_01", "bmp2": "BMP2_01",
        "btr80": "BTR80_01", "m1126": "M1126_01", "m1025": "M1025_01", "cougar": "Cougar_01", "m1083": "M1083_01", "m142": "M142_01"}  # zirhli_uret.py
TSK = {"altay": "TSK_Altay", "leopard2a4": "TSK_Leopard2A4", "m60a3": "TSK_M60A3", "t155": "TSK_Firtina", "zma15": "TSK_ZMA15", "hisar_a": "TSK_HisarA", "kaplan_sta": "TSK_KaplanSTA",
       "kirpi2": "TSK_Kirpi2", "vuran": "TSK_Vuran", "cobra2": "TSK_Cobra2", "pars_alpha": "TSK_ParsAlpha", "t122": "TSK_T122"}  # AssetStore modeli, tsk_uret.py çevirir
TRUCKS = {"pikap": "Pikap_daghan_05_Haki", "kutu_kamyon": "Kamyon_Tirpan_KapaliKasa_01_Beyaz"}
OUTLETS = {  # egzozun ağzı (sağ yan; ortadaysa tektir) ve üflediği yön
    "ah1p": ([-3.1, 0, 2.02], [-13, 0, 0.8]), "ah64d": ([-3.05, 1.2, 2.35], [-7, 4, 1.2]), "uh60m": ([-2.75, 0.84, 2.95], [-9, 0.8, 4]), "ch47f": ([-6.3, 1.12, 3.1], [-13, 0.6, 0.4]), "ec135": ([-1.98, 0.5, 2.17], [-11, 2.5, 1]),
    "as550": ([-1.75, 0, 2.35], [-12, 0, 1.5]), "aw139": ([-3.25, 0.86, 2.75], [-9, 5.5, 0.6]), "ka27": ([0.24, 1.06, 2.94], [-3, 9, 0.5]),
    "t129": ([-2.6, 0.72, 2.2], [-9, 5, 1.6]), "gokbey": ([-3.25, 0.72, 3.15], [-9, 3.5, 2.2])}
TAIL_ROTORS = {"uh60m": (-1, 20), "ec135": (-1, 0), "as550": (-1, 0), "gokbey": (-1, 0)}  # üstteki palın yönü (1 ileri, -1 geri) ve diskin yukarı bakışı (derece)
SEAT_Y = {"ch47f": 0.47, "ec135": 0.353, "as550": 0.301, "aw139": 0.456, "ka27": 0.394, "gokbey": 0.466}  # yan yana koltukların ortası modelde ölçüldü
# Yük altında buharın başladığı ön kenarlar (modelden ölçüldü, sağ yan): kök, uç, kökteki ve uçtaki boy, şiddet.
# İlki kök uzantısının veya kanardın, ikincisi kanadın buharıdır. Kalınlık ve şiddet görsel tahmindir.
UNMANNED = {"tb2": "TB2_01", "anka": "ANKA_01", "odtu_iha": "ODTU_01", "phantom3_adv": "PHANTOM3_01", "mavic3pro": "MAVIC3_01",
            "akinci": "AKINCI_01", "aksungur": "AKSUNGUR_01", "tb3": "TB3_01", "anka3": "ANKA3_01", "kizilelma": "KIZILELMA_01"}  # kokpiti olmayanlar
VAPORS = {
    "gripen": (([2.0, 0.95, 2.0], [0.4, 2.1, 2.08], 6.5, 3.5, 0.7), ([0.05, 1.12, 1.76], [-3.25, 3.85, 1.76], 4.7, 1.3, 0.8)),
    "typhoon": (([5.1, 0.55, 2.16], [3.8, 1.85, 1.83], 5.8, 3.6, 0.85), ([1.6, 1.12, 1.72], [-3.6, 5.05, 1.68], 6.0, 1.4, 0.85)),
    "f22": (([3.4, 0.95, 2.1], [-0.2, 2.5, 2.07], 9.0, 6.0, 1.0), ([-0.4, 2.6, 2.06], [-4.0, 6.5, 1.9], 6.7, 1.7, 0.75)),
    "f35a": (([2.1, 1.47, 1.98], [-1.5, 2.25, 2.03], 7.5, 4.5, 1.0), ([-1.65, 2.33, 2.03], [-3.6, 5.2, 2.0], 4.4, 1.65, 0.75)),
    "su35": (([5.4, 0.9, 2.31], [0.3, 2.0, 2.45], 10.5, 5.9, 1.0), ([0.26, 2.0, 2.52], [-4.4, 7.1, 2.47], 5.35, 2.0, 0.75)),
    "mirage2000": (([1.9, 0.98, 2.1], [0.9, 1.2, 1.75], 7.0, 5.8, 0.6), ([1.2, 1.22, 1.56], [-3.7, 4.2, 1.42], 6.2, 1.5, 0.85)),
    "fa18f": (([4.3, 0.75, 2.48], [0.3, 1.98, 2.27], 9.0, 5.0, 1.1), ([0.1, 2.1, 2.22], [-2.1, 6.4, 2.06], 4.4, 1.5, 0.75)),
    "a10": (([0.7, 3.0, 1.85], [0.12, 8.4, 2.44], 3.0, 2.05, 0.5),),
    "mig21": (([1.6, 0.6, 1.58], [-2.75, 3.45, 1.50], 5.0, 0.8, 0.8),),
    "hurjet": (([2.7, 0.58, 2.28], [0.7, 1.25, 2.27], 6.0, 3.6, 0.85), ([0.55, 1.32, 2.27], [-1.74, 4.62, 2.19], 3.5, 1.2, 0.75))}
# Göstergesi kaskta, paneli tek geniş ekran olan uçaklar (kokpit_uret.py, MODELS): ekranın ortası (x, z), ölçek ve göz.
WIDE = {"f35a": {"panel": (3.605, 2.476), "scale": 0.744, "eye": [2.972, 0, 2.708]}}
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
        seats = [(point(c), s) for c, s in look["M_KoltukKumas" if self.fighter else "M_KoltukGri"] if s[2] > 0.55]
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
    x0, z0, k0 = 5.86, 3.2, 0.8  # KAAN'ın paneli (kokpit_uret.py)
    k = k / k0

    def there(p):
        return r([x + (p[0] - x0) * k, p[1] * k, z + (p[2] - z0) * k], 4)

    assert abs(screen[0] - x0) < 0.02 and abs(screen[2] - z0) < 0.02
    visual["trimmed"] = f"Uretilen/{model}/FBX/SK_{model}.fbx"
    visual["extras"] = [{"source": f"Uretilen/Kokpit_{model}/SM_Kokpit_{model}.fbx", "mesh": f"/Game/AssetStore/Kokpit_{model}/SM_Kokpit_{model}"}]
    visual["looks"] = {k_: v for k_, v in base["looks"].items() if k_ in SIZES[model]["materials"]}
    visual.setdefault("parts", []).insert(0, {"shapes": [{"shape": visual["extras"][0]["mesh"]}]})
    visual["mirrors"] = [{**m, "at_m": there([m["at_m"][0], 0.52 * k0, m["at_m"][2]]), "width_m": round(m["width_m"] * k, 4), "height_m": round(m["height_m"] * k, 4), "eye_m": spec["eye"]} for m in base["mirrors"]]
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


def fighter_crew(cockpit, seat, row, lever, side=False, sticks=()):
    c, k, f = cockpit.places[row]
    hand = sticks[row] if row < len(sticks) else cockpit.at(row, 0, [0.164, 0.33, -0.133] if side else [0.55, 0.03, -0.1])
    foot = 0.864 - max(0, 0.98 - (f[0] - c[0]) / k)
    return {"seat": seat, "mesh": PILOT, "at_m": cockpit.at(row, 0, [0.004, 0, -0.233]), "scale": round(0.8 * k, 3), "recline_deg": 14, "clip": "Kokpit_Ucus",
            "look": {"readout": "control.roll", "scale": 0.5}, "head_gear": ["M_kaucuk"],
            "reach": [reach("sag_el", hand, [1, -0.1, 0.05], [0, -1, 0],
                            [{"readout": "control.pitch", "move": [-1, 0, 0], "scale": 0.025}, {"readout": "control.roll", "move": [0, 1, 0], "scale": 0.025}]),
                      reach("sol_el", cockpit.at(row, 0, [0.134, -0.32, -0.053]), [1, 0.1, -0.25], [0.2, 0.2, -1], [{"readout": lever, "move": [1, 0, 0.2], "scale": 0.06}]),
                      reach("sag_ayak", cockpit.at(row, 0, [foot, 0.13, -0.453])), reach("sol_ayak", cockpit.at(row, 0, [foot, -0.13, -0.453]))]}


def airline_crew(cockpit, seat, y, mesh, flying, throttle, wheel=0.13, stick=None):
    """Lövyeli kokpit: uçuran pilotun içteki eli gaz kolunda, ötekinin iki eli lövyede."""
    k = cockpit.places[0][1]
    inner, outer = (1, -1) if y < 0 else (-1, 1)
    side = {1: ("sag_el", "sag_ayak"), -1: ("sol_el", "sol_ayak")}
    grip = lambda s: reach(side[s][0], cockpit.at(0, y, [0.46, s * wheel, -0.15]), [1, -s * 0.25, 0.1], [0.2, -s, -0.2],
                           [{"readout": "control.pitch", "move": [-1, 0, 0], "scale": 0.05}, {"readout": "control.roll", "move": [0, 0, -s], "scale": 0.05}])
    lever = reach(side[inner][0], [cockpit.at(0, y, [0.49, 0, 0])[0], round(-inner * 0.06, 3), cockpit.at(0, y, [0, 0, -0.13])[2]], [1, 0, -0.35], [0.2, 0, -1],
                  [{"readout": throttle, "move": [1, 0, 0.1], "scale": 0.08}])
    if stick:  # yan kol: dıştaki el konsoldaki kısa kabzada
        grip_ = grip
        grip = lambda s: grip_(s) if s != outer else reach(side[s][0], [stick[0], s * stick[1], stick[2]], [1, -s * 0.1, 0.05], [0, -s, 0], [{"readout": "control.pitch", "move": [-1, 0, 0], "scale": 0.012}, {"readout": "control.roll", "move": [0, 1, 0], "scale": 0.012}])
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


# Dar gövdeli iki helikopterde art arda oturan mürettebat: duruş ve ellerin yeri, koltuğun ortasına göre (koltuğun boyuyla büyür).
TANDEM = {"pilot": ([0.03, 0, -0.245], [0.385, 0.02, -0.235], [0.071, -0.304, -0.276], [0.699, 0.14, -0.762]),
          "nisanci": ([0.03, 0, -0.252], [0.375, 0.02, -0.232], [0.091, -0.284, -0.252], [0.72, 0.14, -0.658])}


def tandem_crew(cockpit, seat, row):
    crew = helicopter_crew(cockpit, seat, 0, PILOT, row)
    hip, right, left, foot = TANDEM[seat]
    crew.update(at_m=cockpit.at(row, 0, hip), scale=round(0.851 * cockpit.places[row][1], 3))
    for limb, at in zip(crew["reach"], (right, left, foot, [foot[0], -foot[1], foot[2]])):
        limb["at_m"] = cockpit.at(row, 0, at)
    if seat != "pilot":  # nişancının kumandası yoktur
        del crew["look"]
        for limb in crew["reach"]:
            limb.pop("moves", None)
    return crew


def drive(readout, axis, scale):
    return {"readout": readout, "rotate": axis, "scale": scale}


def furnish(visual, model, throttles, displays, lamps):
    """kokpit_donat.py'nin kurduğu donanımı takar: sabit kit, oynayan kollar, ön cam göstergesi, yedek gösterge, yazıların gece ışığı."""
    if model not in PLACED:
        return
    placed = PLACED[model]
    path = lambda name: f"/Game/AssetStore/Kokpit_{name}/SM_Kokpit_{name}"
    drives = {"lovye": [drive("control.pitch", [0, -1, 0], 0.06), drive("control.roll", [-1, 0, 0], 0.06)], "simit": [drive("control.pitch", [0, -1, 0], 0.05), drive("control.roll", [-1, 0, 0], 0.38)],
              "siklik": [drive("control.cyclic_pitch", [0, -1, 0], 0.06), drive("control.cyclic_roll", [-1, 0, 0], 0.06)], "kolektif": [drive("control.collective", [0, -1, 0], 0.3)]}
    visual["trimmed"] = f"Uretilen/{model}/FBX/SK_{model}.fbx"
    names = [model] + sorted({p["mesh"] for p in placed["moving"]})
    visual["extras"] = [{"source": f"Uretilen/Kokpit_{n}/SM_Kokpit_{n}.fbx", "mesh": path(n)} for n in names]
    parts, power = [{"shapes": [{"shape": path(model), "far_m": 45}]}], 0
    for p in placed["moving"]:
        if p["role"] in ("gaz", "guc"):
            how = [drive(throttles[min(power, len(throttles) - 1)], [0, 1, 0], 0.32 if p["role"] == "gaz" else 0.5)]
            power += p["role"] == "guc"
        else:
            how = drives[p["role"]]
        parts.append({"pivot_m": p["at_m"], "drives": how, "shapes": [{"shape": path(p["mesh"]), "at_m": p["at_m"], "far_m": 45}]})
    visual["parts"] = parts
    if "hud" in placed:
        old = next(d for d in displays if d["pages"] == ["bas_ustu"])
        displays.remove(old)
        displays += [{**{k: v for k, v in old.items() if k != "material"}, **h} for h in placed["hud"][:1]]
        visual.pop("hidden_materials", None)
    if "yedek" in placed:
        displays.append({"pages": ["yedek"], **placed["yedek"], "width_px": 1024, "height_px": 348})
    lamps.append({"light": "kokpit", "part_materials": ["M_Yazi"]})
    lamps.append({"readout": next(d["readout"] for d in displays if "readout" in d), "part_materials": ["M_Rakam", "M_RakamYesil"]})


SIDE_BY_SIDE = {"u28a": 0.36, "b737_800": 0.45, "e7t": 0.45}  # yan yana iki koltuğu tek parça ölçülenlerde koltuğun ortası
SIDE_STICKS = ("f16", "f22", "a330_mrtt", "a320", "a321", "a380")  # lövyesi ortada değil, yandaki konsolda olanlar
DRESSED = {"f16": "F16_01", **{k: v for k, v in PLANES.items() if k not in WIDE}, **HELICOPTERS}  # kokpit_donat.py'nin donattıkları


def cockpit_sizes():
    """kokpit_donat.py'nin ihtiyacı olan yerler: koltuk, ekran takımı ve pilotun elinin durduğu noktalar. Blender ekseni (y sol)."""
    out = {}
    for id, model in DRESSED.items():
        m = SIZES[model]
        c, e = Cockpit(m), load(CORE, "data", "entities", id + ".json")
        rows = range(len(c.places))
        left = lambda p: r([p[0], -p[1], p[2]])
        row = {"source": m["fbx"], "seats": [r([s[0], abs(s[1]), s[2]]) for s, _, _ in c.places], "frames": [r([f[0], f[2]]) for _, _, f in c.places], "scales": [round(k, 3) for _, k, _ in c.places],
               "engines": len(e.get("engines", [])) + len(e.get("propeller_engines", []))}
        if c.fighter:
            side, row["hud"] = id in SIDE_STICKS, "M_HUD" in m["look"]
            row.update(lever=[left(c.at(i, 0, [0.134, -0.32, -0.053])) for i in rows], stick=[left(c.at(i, 0, [0.164, 0.33, -0.133] if side else [0.55, 0.03, -0.1])) for i in rows])
        elif id in ("ah1p", "ah64d", "t129"):  # pilot arkada oturur
            hip, right, left_hand, foot = TANDEM["pilot"]
            row.update(pilot=0, cyclic=left(c.at(1, 0, right)), collective=left(c.at(1, 0, left_hand)))
        elif id in HELICOPTERS:
            row.update(pilot=helicopter_seat(c, id), cyclic=c.at(0, 0, [0.4, 0, -0.34])[::2], collective=c.at(0, 0, [0.2, 0, -0.33])[::2])
        else:
            y = {**SIDE_BY_SIDE, "cessna172": next(abs(s["at_m"][1]) for s in e["seats"] if s["name"] == "pilot")}.get(id)
            if y:
                row["seats"][0][1] = y
            p = c.at(0, 0, [0.46, 0, -0.15])
            row["yoke"] = r([p[0] + 0.012, p[2] - 0.045])
        out[model] = row
    return out


def helicopter_seat(cockpit, id):
    return SEAT_Y.get(id) or round(0.415 * cockpit.places[0][1], 2)


# Işıklar -----------------------------------------------------------------------------------------------------------------
def tail_height(m):
    """Kuyruk ucundaki beyaz ışığın yüksekliği: gövdenin en arkasındaki parçaların ortası."""
    low, high = m["box"]
    back = [(p[0][2] + p[1][2]) / 2 for p in m["parts"].values() if p[0][0] < low[0] + 0.06 * (high[0] - low[0])]
    return sum(back) / len(back) if back else 0.45 * high[2]


def aviation_lights(m, offset, nose_bone=None, landing=None, flash=False):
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
    beams.append({"light": "taksi_fari", **where, "at_m": front, "pitch_deg": -3, "candela": 90000 if big else 60000, "night": 0.5, "inner_deg": 45, "outer_deg": 55, "range_m": 120, "color": WHITE, "shadow": True, "profile": SHOP + "P_TaksiFari"})
    beams.append({"light": "inis_fari", **where, "at_m": front, "pitch_deg": -3, "candela": 600000 if big else 300000, "night": 0.4, "inner_deg": 30, "outer_deg": 40, "range_m": 500, "color": WHITE, "profile": SHOP + "P_InisFari"})
    for places, color in ((left, RED), (green, GREEN)):
        # Kural: her yan ışığı önden kendi yanına 110 derecelik kesimi, kuyruktaki beyaz ise arkadaki 140 dereceyi aydınlatır.
        beams += [{"light": "seyir", "at_m": r([p[0] + 0.05, p[1] + math.copysign(0.06, p[1]), p[2]]), "yaw_deg": math.copysign(55, p[1]), "arc_deg": 55, "candela": 4, "glow_cd": 45, "range_m": 5, "color": color} for p in places]
    if left and green:
        low, high = m["box"]
        rear = next((point(c) for c, _ in look.get("M_BeyazIsik", [])), None)  # modelde kuyruk lambası varsa ışık ondan çıkar
        if rear:
            lamps.append({"light": "seyir", "materials": ["M_BeyazIsik"]})
        beams.append({"light": "seyir", "at_m": r([rear[0] - 0.05, 0, rear[2]] if rear else [low[0] - 0.05, 0, tail_height(m)]), "yaw_deg": 180, "arc_deg": 70, "candela": 3, "glow_cd": 25, "range_m": 4, "color": WHITE})
        if flash:
            wide = max(abs(p[1]) for p in left + green)
            for p in left + green:
                if abs(p[1]) > 0.8 * wide:
                    beams.append({"light": "flas", "at_m": r([p[0] - 0.12, p[1] + math.copysign(0.1, p[1]), p[2]]), "candela": 500, "night": 0.3, "glow_cd": 2500, "range_m": 25, "color": [0.92, 0.95, 1], "fade_s": 0})
    height = (m["box"][0][2] + m["box"][1][2]) / 2
    beams += [{"light": "carpisma", "at_m": r([p[0], 0, p[2] + (0.14 if p[2] > 0.4 * height else -0.14)]), "candela": 800, "night": 0.15, "range_m": 40, "color": [1, 0.04, 0.02], "fade_s": 0} for p in middle]
    return lamps, beams


def cockpit_light(cockpit, row, civil):
    c, k, _ = cockpit.places[row]
    return {"light": "kokpit", "at_m": r([c[0] + 0.42 * k, 0, c[2] + (0.42 if civil else 0.287) * k]), "candela": 2.0 if civil else 0.7, "night": 0.012, "inside": True, "range_m": 3 if civil else 2, "radius_m": 0.03, "specular": 0, "color": [0.55, 0.9, 0.75]}


# Uçaklar ------------------------------------------------------------------------------------------------------------------
SMOKE = {"color": [0.72, 0.72, 0.75]}


def touchdown(readout, at, size=1.0):
    return {"when": [{"readout": "airspeed", "from": 12, "to": 45}], "burst": {"readout": f"wheel.{readout}.travel", "above": 0.015, "count": 16}, "at_m": at, "velocity_mps": [0, 0, 0.9], "spread_mps": 1.6,
            "carry": 0.22, "drag_per_s": 1.8, "life_s": [0.8, 2.0], "size_m": r([0.35 * size, 2.4 * size]), "opacity": 0.34, **SMOKE}


def spray(when, places, size=1.0, back=-2.0):
    """Islak zeminde tekerleğin savurduğu su: arkada alçak, çabuk dağılan bir sis."""
    return {"ground": "islak", "when": when, "places_m": places, "rate_per_s": 46, "velocity_mps": [back, 0, 1.3], "spread_mps": 0.9, "carry": 0.35, "drag_per_s": 1.7, "life_s": [0.4, 1.2],
            "size_m": r([0.3 * size, 2.1 * size]), "opacity": 0.16, "color": [0.80, 0.83, 0.86]}


def exhaust(at, velocity, load, size, dark=0.3, rate=14):
    """Boşta ince, yükte koyulaşan egzoz."""
    base = {"at_m": at, "velocity_mps": velocity, "spread_mps": 0.25, "carry": 0.6, "drag_per_s": 2.2, "life_s": [0.4, 0.9], "size_m": size, "color": [dark, dark, dark]}
    return [{"when": [{"readout": load[0]}], "rate_per_s": rate, "opacity": 0.03, **base}, {"when": [{"readout": load[0]}, {"readout": load[1], "from": 0.25, "to": 1}], "rate_per_s": 2 * rate, "opacity": 0.075, **base}]


def diesel(at, velocity):
    """Büyük dizel: çalışırken ve gaza basınca kara bir tutam, yükte koyu duman, boşta ince mavimsi egzoz."""
    base = {"at_m": at, "velocity_mps": velocity, "spread_mps": 0.5, "carry": 0.55, "drag_per_s": 1.7}
    running, gas = {"readout": "engine_running"}, lambda a, b: {"readout": "control.throttle", "from": a, "to": b}
    return [{"when": [running], "rate_per_s": 18, "opacity": 0.11, "life_s": [0.8, 1.8], "size_m": [0.16, 1.5], "color": [0.36, 0.37, 0.40], **base},
            {"when": [running, gas(0.2, 1)], "rate_per_s": 80, "opacity": 0.55, "life_s": [1.0, 3.2], "size_m": [0.22, 3.1], "color": [0.085, 0.08, 0.075], **base},
            {"when": [running], "burst": {"readout": "control.throttle", "above": 0.45, "count": 40}, "opacity": 0.5, "life_s": [1.2, 3.4], "size_m": [0.25, 3.4], "color": [0.03, 0.028, 0.026], **{**base, "spread_mps": 1.1}},
            {"when": [running], "burst": {"readout": "engine_running", "above": 0.5, "count": 40}, "opacity": 0.6, "life_s": [1.4, 3.8], "size_m": [0.25, 3.6], "color": [0.05, 0.048, 0.047], **{**base, "spread_mps": 1.3}}]


def wheels(axles, half, width, shift=0, tracked=False):
    """Arazide tozu çoğunlukla ön ve son dingil (palette iki uç) kaldırır."""
    ends = {axles[0]: 0.45, axles[-1]: 1.0}
    return [{"wheels_m": [r([x - shift - (0.4 if tracked else 0.15), s * half]) for s in (-1, 1)], "width_m": round(max(width, 0.2), 2), "share": round(share * (1.25 if tracked else 1.0), 2)} for x, share in ends.items()]


def spinner(m, bone, readout, axis, scale=None, clockwise=False, **more):
    b = m["blades"][bone]
    blades = [x for x in b["materials"] if x in ("M_PervaneSiyah", "M_PervaneUc", "M_RotorPali")]
    out = {"bone": bone, "readout": readout, "axis": axis, "radius_m": b["radius"], "hub_m": round(0.12 * b["radius"], 2), "blades": b["count"], "chord_m": b["chord"], "tip_m": round(0.05 * b["radius"], 3),
           "color": [0.02, 0.021, 0.02], "tip_color": [0.30, 0.23, 0.05]}
    if scale:
        out["scale"] = scale
    if "M_PervaneSiyah" in blades:
        out["hide"] = blades
    return {**out, **more}


def running_gear(m, model, visual, bones, sink):
    """Yönlenen burun, dönen tekerlekler, katlanma ve amortisör. sink: duran aracın tekerlek yayının çökmesi."""
    move, clips = m["clips"], []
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
    return clips


def plane(id, t, model):
    m, visual = model_entry(model)
    e = load(CORE, "data", "entities", id + ".json")
    g = Layout(t)
    offset = r([-g.x0, 0, -g.z0])
    visual.update(rig=id, offset_m=offset)
    bones = []
    surfaces = {s["name"]: s for s in e["surfaces"]}
    move = m["clips"]
    fighter = "stabilator" in surfaces
    left = lambda b: b.endswith("_L")
    biggest = lambda c, skip=(): max((abs(v[1]) for b, v in c.items() if not b.startswith(skip)), default=1)

    # Kumanda yüzeyleri: çekirdeğin tam kumandada verdiği işaret, arka kenarın gideceği yöne çevrilir.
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

    clips = running_gear(m, model, visual, bones, t.get("sink", 0.10))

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
        if b.endswith("_L") and m["bones"][b][1] < 0:  # soldaki pervaneler sağdakilerin üstünde duran model
            rest[b] = r([0, 2 * m["bones"][b][1], 0])
        blurs.append(spinner(m, b, f"propeller.{item['name']}.spin", axis, density=2.0))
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
        else:  # alevsiz motor: yalnızca arkasındaki sıcak hava
            burners.append({"heat": [{"readout": "engine_power" + number(i), "from": 5, "to": 55}], "at_m": r([centre[0] + 0.02, centre[1], centre[2]]), "inside_m": 0.2, "radius_m": round(0.8 * half, 3), "length_m": round(9 * half + 3, 1)})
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
            effects.append(spray([{"readout": "airspeed", "from": 12, "to": 55}, {"readout": f"wheel.{('ana_' if leg == 'Main' else 'govde_') + name}.travel", "from": 0, "to": 0.02}], [r([x - 0.5, s * y, 0.1])], 1.5 * big, -5))
    span = m["box"][1][1]
    # Alçak geçişte kanadın yere bastırdığı hava; etki gövdenin biraz arkasında görünür.
    visual["wash"] = [{"span_m": round(2 * span, 2), "readout": "mass", "at_m": r([m["box"][0][0] - 0.25 * span, 0, 0], 2)}]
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
            near = [p for p in pipes if abs(abs(p[1]) - abs(y)) < 1.2 and (len(props) == 1 or p[1] * y > 0)]
            if near:
                p = min(near, key=lambda q: abs(q[1] - y))
                p = [p[0] - 0.15, math.copysign(p[1], y) if len(props) > 1 else p[1], p[2]]
                effects += exhaust(r(p), [-9, 0, 0.3], ("engine_running" + number(i), "control.throttle" + number(i)), [0.15, 0.8])
    # Işıklar ve kokpit.
    lamps, beams = aviation_lights(m, offset, "NoseStrut" if "NoseStrut" in m["bones"] else None, landing=r([m["box"][1][0] - 0.45, 0, 0.45 * g.z0]), flash=id not in ("mig21", "mirage2000"))
    length = m["box"][1][0] - m["box"][0][0]
    if id in UNMANNED:  # kokpiti yok: göz kameranın merceğinde, küresi olmayanda burnun ucunda
        lens = m["bones"].get("TurretEl")
        eye = add([lens[0] + 0.3, 0, lens[2]] if lens else [m["box"][1][0] - 0.4, 0, g.z0 + 0.1], offset)
        for b in beams:
            if b["light"] in ("taksi_fari", "inis_fari"):
                b.update(candela=b["candela"] / 3, range_m=b["range_m"] / 2)
        visual["camera"] = {**camera(length, m["box"][1][2], eye, -8, 70), "focus_m": [round(offset[0] * 0.3, 1), 0, 0.2]}
        return finish(m, e, visual, bones, clips, lamps, blurs=blurs, burners=burners, effects=effects, beams=beams)
    cockpit = Cockpit(m)
    running, lever = "engine_running" + number(0), "control.throttle" + number(0)
    seats = {s["name"]: s["at_m"] for s in e["seats"]}
    hidden, crew, displays, row_y = [], [], [], 0
    if cockpit.fighter:
        crew.append(fighter_crew(cockpit, "pilot", 0, lever, id in SIDE_STICKS, PLACED.get(model, {}).get("lovye", ())))
        if "arka" in seats and len(cockpit.places) > 1:
            crew.append(fighter_crew(cockpit, "arka", 1, lever, sticks=PLACED.get(model, {}).get("lovye", ())))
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
        y = SIDE_BY_SIDE.get(id) or abs(seats["pilot"][1] if id == "cessna172" else cockpit.places[0][0][1])
        stick = PLACED.get(model, {}).get("yan_kol")
        crew = [airline_crew(cockpit, "pilot", -y, CIVIL[0], True, lever, stick=stick), airline_crew(cockpit, "yardimci", y, CIVIL[1], False, lever, stick=stick)]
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
    if hidden and id not in WIDE:
        visual["hidden_materials"], hidden = hidden, []
    furnish(visual, model, ["control.throttle" + number(i) for i in range(max(1, len(e.get("engines", [])) + len(e.get("propeller_engines", []))))], displays, lamps)
    visual["camera"] = camera(length, m["box"][1][2], eye, *view, focus=[round(offset[0] * 0.3, 1), 0, round(0.1 * m["box"][1][2], 1)])
    return finish(m, e, visual, bones, clips, lamps, blurs=blurs, burners=burners, effects=effects, displays=displays, crew=crew, beams=beams, hidden_materials=hidden)


def finish(m, e, visual, bones, clips, lamps, **lists):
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
    visual.update({key: value for key, value in lists.items() if value})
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
    visual["dirt"] = 0  # kiri boya dokusundadır
    main, tail = {"radius_m": round(t["radius"], 3), "hub_m": round(0.12 * t["radius"], 2), "chord_m": t["chord"], "tip_m": round(0.05 * t["radius"], 3)}, t.get("tail")
    way = 1 if t.get("clockwise") else -1  # üstten bakınca saat yönü Unreal'da artı z çevresindeki dönmedir
    bones, blurs, effects = [], [], []
    for bone, name, s in ((pair[0], "main", way), (pair[1], "second", -way)):
        if bone:
            bones += [turn(bone + "Pitch", f"rotor.{name}.aft", [0, -1, 0], 1), turn(bone + "Roll", f"rotor.{name}.right", [-1, 0, 0], 1), turn(bone, f"rotor.{name}.angle", [0, 0, s], 1)]
            blurs.append(spinner(m, bone, f"rotor.{name}.speed", [0, 0, 1], DEG, offset_m=-0.05, **main))
    for bone, at in m["bones"].items():
        if bone.startswith("Pal"):  # dururken sarkan pal, rotor hızlanınca yukarı kalkar
            hub = bone[3:bone.rindex("_")] or "Rotor"
            x, y, _ = [a - b for a, b in zip(point(at), point(m["bones"][hub]))]
            bones.append({"bone": bone, "readout": f"rotor.{'main' if hub == pair[0] else 'second'}.speed", "from": 0, "to": round(6.0 * t["rpm"], 1), "rotate": r([y / math.hypot(x, y), -x / math.hypot(x, y), 0], 5), "scale": 0.075})
    if tail:
        s, cant = TAIL_ROTORS.get(id, (1, 0))
        cant = math.radians(cant)
        axis = r([0, s * math.cos(cant), s * math.sin(cant)], 5)
        bones.append(turn("TailRotor", "rotor.tail.angle", axis, 1))
        blurs.append(spinner(m, "TailRotor", "rotor.tail.speed", axis, DEG, hide_bone=True, density=1.5, radius_m=tail["radius"], hub_m=round(0.12 * tail["radius"], 2), chord_m=tail["chord"], tip_m=round(0.05 * tail["radius"], 3), tip_color=[0.12, 0.092, 0.02]))
    if id == "ah1p":  # yatay kuyruk kumandayla oynar
        bones += [turn("Stab_" + s, "surface.elevator", [0, -1, 0], 1) for s in "LR"]
    # Rotorun yere bastırdığı hava: tozu, serpintiyi ve suyun üstündeki izi SimWash.cpp itkiden hesaplar.
    centres = [m["bones"][b][0] for b in pair if b] if t.get("tandem") else [x0]
    visual["wash"] = [{"radius_m": round(t["radius"], 2), "readout": "rotor_thrust", "at_m": r([x, 0, 0]), **({"share": 0.5} if len(centres) > 1 else {})} for x in centres]
    count = t["engines"]
    (x, y, z), (ahead, out, up) = OUTLETS[id]
    for i, s in enumerate((-1, 1) if y else (0,)):
        effects += exhaust(r([x, s * y, z]), [ahead, s * out, up], ("engine_running" + (f"_{i + 1}" if count > 1 else ""), "control.collective"), [0.3, 1.4])
    cockpit = Cockpit(m)
    lamps, beams = aviation_lights(m, offset)
    for b in beams[:2]:
        b["pitch_deg"] = -12 if b["light"] == "taksi_fari" else -10
    military = id not in ("ec135", "aw139", "gokbey")
    seats = {s["name"]: -s["at_m"][1] for s in e["seats"]}
    if "nisanci" in seats:  # önde nişancı, arkada pilot
        crew = [tandem_crew(cockpit, "pilot", 1), tandem_crew(cockpit, "nisanci", 0)]
        row, y = 1, 0
    else:
        y = helicopter_seat(cockpit, id)
        crew = [helicopter_crew(cockpit, "pilot", y, PILOT if military else CIVIL[0], military=military), helicopter_crew(cockpit, "yardimci", -y, PILOT if military else CIVIL[1], military=military)]
        row = 0
    running = "engine_running" + ("_1" if count > 1 else "")
    two = max(s[3] for s in m["screens"]) < 0.6
    displays = [{"pages": ["ucus", "motor", "", ""] if two else ["ucus", "yon", "motor", ""], "material": "M_Gosterge", "width_px": 2560, "height_px": 640, "readout": running}]
    if id == "ah1p":  # pilot panelinin ortasındaki ikaz penceresi
        c, k = cockpit.places[row][2], cockpit.places[row][1]
        displays.insert(0, {"pages": ["uyari"], "at_m": r([c[0] + 0.018 * k, 0, c[2] - 0.032 * k]), "width_m": round(0.1034 * k, 4), "height_m": round(0.0558 * k, 4), "width_px": 768, "height_px": 415})
    eye = cockpit.at(row, y, [0.15, 0, 0.36])
    panel = cockpit.places[row][2]
    down = math.degrees(math.atan2(eye[2] - panel[2], panel[0] - eye[0]))  # ekranlar gözden bu kadar aşağıda
    eye = add(eye, offset)
    beams += [cockpit_light(cockpit, i, True) for i in range(len(cockpit.places) if "nisanci" in seats else 1)]
    furnish(visual, model, [], displays, lamps)
    length = m["box"][1][0] - m["box"][0][0]
    visual["camera"] = camera(length, m["box"][1][2], eye, -round(min(20, max(13, down - 19))), 74 if down < 39 else 82, [round(-0.08 * length, 1), 0, 0.5])
    names = {p["name"] for p in e.get("mounts", [])}
    if any(b.startswith("Store") for b in m["bones"]):
        mounts = {"burun": ["Camera"], "burun_alti": ["Turret"]}
        for side, name in (("L", "sol"), ("R", "sag")):
            mounts.update({"kanat_dis_" + name: [f"StoreAT{k}_{side}" for k in (11, 12, 21, 22)], "kanat_ic_" + name: ["StoreIn_" + side]})
        mounts = visual["mount_bones"] = {k: v for k, v in mounts.items() if k in names}
        visual["hidden_bones"] = [b for b in m["bones"] if b.startswith("Store") and not any(b in v for v in mounts.values())]
        if not visual["hidden_bones"]:
            del visual["hidden_bones"]
    for key, value in (("blurs", blurs), ("effects", effects), ("displays", displays), ("crew", crew), ("beams", beams)):
        visual[key] = value
    return visual, {"bones": bones, "lamps": lamps}


# Kara araçları ------------------------------------------------------------------------------------------------------------
# Egzozun çıktığı yer ve üflediği yön (Unreal ekseni).
PIPES = {"m1a2": ([-6.35, 0, 1.25], [-3, 0, 0.4]), "leopard2a4": ([-6.35, 0.85, 1.2], [-3, 0, 0.3]), "altay": ([-6.1, 0.9, 1.2], [-3, 0, 0.3]), "m60a3": ([-5.6, 0, 1.35], [-3, 0, 0.4]), "zma15": ([-0.9, 1.05, 2.15], [0, 1, 1.5]), "hisar_a": ([-0.9, 1.05, 2.3], [0, 1, 1.5]),
         "kaplan_sta": ([-1.0, 1.1, 2.2], [0, 1, 1.5]), "kirpi2": ([-0.9, 1.35, 0.75], [0, 2, 0.1]), "vuran": ([-0.9, 1.3, 0.7], [0, 2, 0.1]), "cobra2": ([-1.0, 1.25, 0.6], [0, 2, 0.1]), "pars_alpha": ([-0.6, 1.5, 2.1], [0, 2, 0.8]), "t122": ([-1.2, 1.15, 2.6], [-0.5, 0.3, 1.6]),
          "m60t": ([-5.72, 0, 1.3], [-3, 0, 0.4]), "t72": ([-3.65, -1.85, 1.25], [0, -3, 0.2]), "t90m": ([-3.65, -1.85, 1.25], [0, -3, 0.2]),
         "m113": ([-0.3, 0.8, 1.95], [0, 1, 1.5]), "m2a2": ([-0.6, 1.0, 1.95], [0, 1.5, 1.2]), "bmp2": ([-0.5, 1.0, 1.65], [0, 1, 1.5]), "t155": ([-0.3, 1.65, 1.55], [0, 2, 0.8]), "btr80": ([-5.9, 1.3, 1.6], [-2, 0.5, 0.3]),
         "m1126": ([-0.2, 1.2, 1.9], [0, 1.5, 1]), "m1025": ([-3.9, 0.6, 0.45], [-1.5, 0.5, 0]), "cougar": ([-1.6, 1.25, 0.8], [0, 2, 0.1]), "m1083": ([-1.05, 1.0, 2.7], [-0.5, 0, 1.6]), "m142": ([-1.05, 1.0, 2.7], [-0.5, 0, 1.6]),
         "pikap": ([-2.62, -0.45, 0.27], [-2.2, 0, 0.1]), "kutu_kamyon": ([-2.6, 1.05, 0.55], [-1, 1.5, 0])}
FRONT = {"kisa_far": dict(yaw_deg=1.5, candela=22000, inner_deg=50, outer_deg=60, range_m=120, color=[1, 0.93, 0.82], shadow=True, profile=SHOP + "P_KisaFar", pitch_deg=0),
         "uzun_far": dict(candela=50000, inner_deg=35, outer_deg=45, range_m=220, color=[1, 0.95, 0.88], profile=SHOP + "P_UzunFar", pitch_deg=0.3)}


# Askerî boya (malzemeler.py "Saha"). Renkler doğrusal: NATO yeşili, kahverengisi, siyahı; çöl; Rus yeşili ve kumu.
PAINT_GREEN, PAINT_BROWN, PAINT_BLACK = [0.067, 0.080, 0.047], [0.086, 0.058, 0.037], [0.021, 0.022, 0.022]
PAINT_DESERT, PAINT_RUSSIAN, PAINT_SAND = [0.275, 0.212, 0.138], [0.056, 0.066, 0.036], [0.19, 0.15, 0.085]


def field(color, camo=(), **more):
    look = {"field": True, "color": color, "camo": list(camo), **more}
    return {"M_Boya": look, "M_BoyaKoyu": {**look, "color": [round(c * 0.6, 4) for c in color], "camo": []}}


NATO = (PAINT_BROWN, PAINT_BLACK)
# Çöl boyasıyla aynı renkte toz seçilmez: Konya'nın açık, boz tozu. Paletlinin çamuru yan eteğe kadar çıkar.
DUST = [0.32, 0.28, 0.222]
TRACKED, WHEELED = dict(dust=0.55, dust_height_m=1.25, mud=0.85, wear=0.65, streaks=0.65), dict(dust=0.5, dust_height_m=1.0, mud=0.75, wear=0.55, streaks=0.6)
FIELD = {"m60t": field(PAINT_GREEN, NATO), "m113": field(PAINT_GREEN, NATO, pattern_per_m=0.75), "m142": field(PAINT_GREEN, NATO), "m1126": field(PAINT_GREEN, mud=0.8),
         "m1083": {**field(PAINT_GREEN, NATO, pattern_per_m=0.75), "M_Branda": {"field": True, "color": PAINT_GREEN, "camo": list(NATO), "pattern_per_m": 0.75, "roughness": 0.92, "wear": 0, "mud": 0.2, "streaks": 0.6, "dust": 0.45}},
         "m1a2": field(PAINT_DESERT, dust_color=DUST, **TRACKED), "m2a2": field(PAINT_DESERT, dust_color=DUST, **TRACKED), "m1025": field(PAINT_DESERT, dust_color=DUST, dust=0.5, dust_height_m=0.8), "cougar": field(PAINT_DESERT, dust_color=DUST, **WHEELED),
         # Rengi dokusunda olan yerli modeller: yıpranma dokunun üstüne gelir.
         **{id: {"M_Boya": {"field": True, **TRACKED}} for id in ("altay", "leopard2a4", "m60a3", "t155", "zma15", "hisar_a", "kaplan_sta")},
         **{id: {"M_Boya": {"field": True, **WHEELED}} for id in ("kirpi2", "vuran", "cobra2", "pars_alpha", "t122")},
         "t72": field(PAINT_RUSSIAN, (PAINT_SAND, PAINT_BLACK)), "t90m": field(PAINT_RUSSIAN, (PAINT_SAND,), pattern_per_m=0.7), "bmp2": field(PAINT_RUSSIAN), "btr80": field(PAINT_RUSSIAN, mud=0.85)}
FEET = {"m1025": ([-1.18, -0.57, 0.44], [-1.2, -0.78, 0.44])}  # tabanı tünelin yanında alçak olan araç: sağ ve sol ayak


def ground(id, t, model):
    m, visual = model_entry(model)
    made = model in MADE.values() or model in TSK.values()
    visual.update(rig=id, offset_m=[-1.55, 0, 0] if id == "pikap" else [0, 0, 0])
    if id in FIELD:
        # Egzozun çevresi islenir; paletlinin arka ızgarası geniş, tekerleklinin borusu dar iz bırakır (cm).
        soot = [round(100 * v) for v in PIPES[id][0]] + [75 if t["tracked"] else 45] if id in PIPES else None
        looks = {slot: {**look, "soot": soot} if soot else look for slot, look in FIELD[id].items()}
        visual["looks"] = {**visual.get("looks", {}), **looks}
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
        for part in sorted(p for p in m["parts"] if p.startswith("Roller")):  # üst kolu taşıyan makaralar geriye döner
            low, high = m["parts"][part]
            bones.append({"bone": part, "readout": f"track.{'sol' if part.endswith('_L') else 'sag'}.travel", "rotate": [0, 1, 0], "scale": round(-2 / (high[2] - low[2]), 3)})

    # Lambalar.
    has = lambda name: name in m["materials"]
    lamps = [{"light": "gunduz_fari", "materials": ["M_GunduzFari"]}, {"light": "park", "materials": ["M_GunduzFari"], "level": 0.12}, {"light": "park", "materials": ["M_StopIsik"], "level": 0.1}]
    if has("M_BeyazLamba"):
        lamps.append({"light": "park", "materials": ["M_BeyazLamba"]})
    lamps += [{"light": "kisa_far", "materials": ["M_Mercek"], "level": 0.35}, {"light": "uzun_far", "materials": ["M_Mercek"], "level": 1}, {"light": "fren", "materials": ["M_StopIsik"]}, {"light": "geri", "materials": ["M_GeriVites"]},
              {"light": "sinyal_sol", "materials": ["M_Sinyal"], "side": "sol"}, {"light": "sinyal_sag", "materials": ["M_Sinyal"], "side": "sag"}]
    lamps = [lamp for lamp in lamps if has(lamp["materials"][0])]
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
    visual["wash"] = wheels(t["axles"], half, width, shift, t["tracked"])
    ends = sorted({t["axles"][0], t["axles"][-1]} if t["tracked"] else set(t["axles"]))
    effects.append(spray([{"readout": "speed", "from": 7, "to": 26}], [r([x - shift - 0.35, s * half, 0.12]) for x in ends for s in (-1, 1)], 1.3 if t["mass"] > 6000 else 1.0))
    at, blow = PIPES[id]
    heavy = t["engine"]["power"] > 300000
    turbine = id == "m1a2"  # gaz türbini: duman çıkarmaz
    effects += diesel(at, blow) if heavy and not turbine else exhaust(at, blow, ("engine_running", "control.throttle"), [0.08, 0.6], 0.25, 24)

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
        for target, at in zip(feet, FEET.get(id, ())):
            target["at_m"] = at
        visual["crew"] = [{"seat": "surucu", "mesh": SOLDIER if made else DRIVER, "at_m": r(hip), "scale": 0.95, "recline_deg": -8 if flat else 4, "clip": "Oturma_Bekleme", "grip_clip": PILOT + "Armature_Kokpit_Ucus",
                           "look": {"readout": "control.steer", "scale": 0.6}, "reach": hands + feet}]
        eye = [hip[0] + (0.12 if made else 0.05) + shift, hip[1] + (0.14 if made else 0), hip[2] + (0.66 if made else 0.68)]
        view = (-17, 84) if made else (-15, 78)
        beams.append({"light": "tavan", "at_m": r([hip[0] + 0.3, 0, hip[2] + 0.95]), "candela": 1.5, "night": 0.1, "inside": True, "range_m": 3, "radius_m": 0.05, "specular": 0, "color": [1, 0.86, 0.68]})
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


# İnsansızlar ----------------------------------------------------------------------------------------------------------------
def disc(bone, readout, axis, radius, blades, chord, hub, tip, color, tip_color, hide, density, **more):
    return {"bone": bone, "readout": readout, **more, "axis": axis, "radius_m": radius, "hub_m": hub, "blades": blades, "chord_m": chord, "tip_m": tip, "color": color, "tip_color": tip_color, "density": density, "hide": hide}


def pusher(id, model, offset, prop, eye, view, dust, sink, wash=0, upright=False, small=False):
    """Pervanesi arkada olan insansız uçak. prop: (yarıçap, pal, veter, göbek). eye: ileri bakan göz, modelin ekseninde; küre burun dikmesinin arkasındaysa göz burnun ucundadır. upright: V kuyruk yukarı açılır."""
    m, visual = model_entry(model)
    e, move = load(CORE, "data", "entities", id + ".json"), m["clips"]
    visual.update(rig=id, offset_m=r(offset))
    bones = [{"bone": "Prop", "readout": "propeller.motor.spin", "rotate": [-1, 0, 0], "integrate": True}]
    split = any(q["name"] == "aileron_left" for q in e["surfaces"])
    for b, (axis, *_) in move["Kumanda_Yatis"].items():
        left = b.endswith("_L")
        bones.append(turn(b, f"surface.aileron_{'left' if left else 'right'}" if split else "surface.aileron", hinge(axis, "y"), -1 if split or left else 1))
    for b, (axis, *_) in move["Kumanda_Yunuslama"].items():
        if b.startswith("Ruddervator"):  # çekirdekteki iki yüzey ters V kuyruğa göredir; yukarı açılan V'de aynı sapmayı öteki yanın yüzeyi verir
            bones.append(turn(b, f"surface.ruddervator_{'left' if b.endswith('_L') != upright else 'right'}", hinge(axis, "y"), -1))
        else:
            bones.append(turn(b, "surface.elevator", hinge(axis, "y"), -1))
    bones += [turn(b, "surface.rudder", hinge(axis, "z"), 1) for b, (axis, *_) in move["Kumanda_Sapma"].items() if b.startswith("Rudder_")]
    clips = running_gear(m, model, visual, bones, sink)
    radius, blades, chord, hub = prop
    visual["blurs"] = [disc("Prop", "propeller.motor.spin", [1, 0, 0], radius, blades, chord, hub, round(0.06 * radius, 3), [0.02, 0.02, 0.021], [0.5, 0.5, 0.5], ["M_PervaneSiyah", "M_PervaneUc"], 1.6)]
    if wash:
        visual["wash"] = [{"span_m": wash, "readout": "mass", "at_m": [round(-0.34 * wash, 1), 0, 0]}]
    lamps, beams = aviation_lights(m, offset, "NoseStrut" if "NoseStrut" in m["bones"] else None, landing=r([m["box"][1][0] - 1.2, 0, 0.6]), flash=not small)
    if small:
        beams = [{**b, "candela": 1.5, "glow_cd": 15, "range_m": 3} for b in beams if b["light"] == "seyir"]
        beams.append({"light": "carpisma", "at_m": [-0.3, 0, 0.95], "candela": 60, "night": 0.15, "range_m": 15, "color": [1, 0.04, 0.02], "fade_s": 0})
    for b in beams:
        if b["light"] in ("taksi_fari", "inis_fari"):
            b.update(candela=b["candela"] / 5, range_m=b["range_m"] / 2)
    visual["effects"] = [touchdown("ana_" + n, r([point(m["bones"]["MainWheel_" + s])[0], point(m["bones"]["MainWheel_" + s])[1], 0.03]), dust) for n, s in (("sol", "L"), ("sag", "R"))]
    visual["camera"] = {**view, "eye_m": r(add(eye, offset), 3 if small else 2), "eye_pitch_deg": -8}
    if any(b.startswith("Store") for b in m["bones"]):
        visual["mount_bones"] = {f"kanat_{n}_{side}": [f"Store{b}_{s}"] for n, b in (("ic", "In"), ("orta", "Mid"), ("dis", "Out")) for side, s in (("sol", "L"), ("sag", "R")) if f"Store{b}_{s}" in m["bones"]}
    visual["beams"] = beams
    if not visual["clips"]:
        del visual["clips"]
    return visual, {"bones": bones, **({"clips": clips} if clips else {}), "lamps": lamps}


def quad(id, model, blade, hide, eye, distance):
    """Dört pervaneli küçük araç: modelin başlangıcı aracın başlangıcıdır."""
    m, visual = model_entry(model)
    visual.update(rig=id, offset_m=[0, 0, 0])
    rotors = ("on_sol", "on_sag", "arka_sol", "arka_sag")
    visual["blurs"] = [disc(f"Prop{i}", f"rotor.{n}.speed", [0, 0, 1], 0.119, 2, 0.022, 0.014, 0.008, blade, [0.42, 0.43, 0.44], hide, 2.5, scale=DEG) for i, n in enumerate(rotors, 1)]
    visual["camera"] = {"distance_m": distance, "height_m": 0.45, "side_m": 1.1, "focus_m": [0, 0, -0.03], "eye_m": eye, "eye_pitch_deg": 0}
    status = [n for n in ("M_YesilIsik", "M_KuyrukIsik") if n in m["materials"]]  # kuyruktaki durum ışığı yalnız Mavic 3'te var
    lamps = [{"light": "on_kirmizi", "materials": ["M_KirmiziIsik"]}] + [{"light": "durum_" + n, "materials": status, "color": c, "fade_s": 0} for n, c in (
        ("yesil", [0.05, 1, 0.25]), ("sari", [1, 0.55, 0.03]), ("sari_hizli", [1, 0.55, 0.03]), ("kirmizi", [1, 0.03, 0.02]), ("kirmizi_hizli", [1, 0.03, 0.02]))]
    bones = [{"bone": f"Prop{i}", "readout": f"rotor.{n}.angle", "rotate": [0, 0, -1], "scale": DEG} for i, n in enumerate(rotors, 1)]
    bones += [{"bone": "GimbalCam", "readout": "karin.joint.pitch", "rotate": [0, -1, 0], "scale": DEG}, {"bone": "GimbalRoll", "readout": "karin.joint.roll", "rotate": [1, 0, 0], "scale": DEG}]
    return visual, {"lamps": lamps, "bones": bones}


# Karşı tedbir kovanlarının ağzı, modelin ekseninde (kovanı çizilmiş türler). Yazılmayan uçakta yeri lüleden ve gövdenin boyundan bulunur.
DECOYS = {"uh60m": [{"at_m": [-5.05, -0.72, 1.32], "way": [-0.1, -0.9, -0.35], "mirror": False}],
          "t129": [{"at_m": [-4.90, 0.52, 1.78], "way": [-0.1, 0.9, -0.35], "mirror": False}]}


def unmanned():
    """offset: çekirdekteki tekerlek noktasının, yay çökmüşken yerde duracağı yükseklik."""
    g = Layout(insansiz.TB2)
    lens = lambda model, ahead: [SIZES[model]["bones"]["TurretEl"][0] + ahead, 0, SIZES[model]["bones"]["TurretEl"][2]]
    made = {
        "tb2": pusher("tb2", UNMANNED["tb2"], [-g.x0, 0, -g.z0], (0.82, 2, 0.165, 0.15), [2.74, 0, 0.60], {"distance_m": 11.3, "height_m": 2.4, "side_m": 10, "focus_m": [-0.7, 0, 0.2]}, 0.45, insansiz.TB2["sink"], 12),
        "anka": pusher("anka", UNMANNED["anka"], [0, 0, -1.41], (1.15, 3, 0.185, 0.2), lens("ANKA_01", 0.27), {"distance_m": 17, "height_m": 3.6, "side_m": 15, "focus_m": [-0.5, 0, 0.1]}, 0.6, 0.04, 17.5, upright=True),
        "odtu_iha": pusher("odtu_iha", UNMANNED["odtu_iha"], [0, 0, -0.45], (0.33, 2, 0.066, 0.036), [1.13, 0, 0.42], {"distance_m": 6.5, "height_m": 1.5, "side_m": 5.5, "focus_m": [-0.3, 0, 0.1]}, 0.2, 0.05, small=True),
        "phantom3_adv": quad("phantom3_adv", UNMANNED["phantom3_adv"], [0.60, 0.60, 0.59], ["M_PervaneBeyaz", "M_PervaneUc"], [0.062, 0, -0.0875], 1.5),
        "mavic3pro": quad("mavic3pro", UNMANNED["mavic3pro"], [0.03, 0.031, 0.033], ["M_PervaneSiyah", "M_PervaneUc"], [0.122, 0, -0.025], 1.4)}
    tables = {t["id"]: t for t in insansiz.TYPES}
    for id in ("akinci", "aksungur", "anka3", "kizilelma"):
        made[id] = plane(id, tables[id], UNMANNED[id])
    t = tables["tb3"]
    g = Layout(t)
    made["tb3"] = pusher("tb3", UNMANNED["tb3"], [-g.x0, 0, -g.z0], (0.95, 3, 0.155, 0.16), lens("TB3_01", 0.27), {"distance_m": 13, "height_m": 2.8, "side_m": 11.5, "focus_m": [-0.6, 0, 0.2]}, 0.5, t["sink"], 14)
    return {k: v[0] for k, v in made.items()}, {k: v[1] for k, v in made.items()}


def main():
    with open(os.path.join(HERE, "kokpit_olcu.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(cockpit_sizes(), f, indent=1)
    types, rigs = {}, {}
    tables = {t["id"]: t for t in ucak_turleri.TYPES}
    for id, model in PLANES.items():
        types[id], rigs[id] = plane(id, tables[id], model)
    tables = {t["id"]: t for t in helikopter_turleri.TYPES}
    e = load(CORE, "data", "entities", "ah1p.json")  # kaynaklı değerleriyle elle yazılmış tür
    main, tail = e["main_rotor"], e["tail_rotor"]
    skids = load(CORE, "data", "gear", "ah1p.json")["skids"]
    sag = 1.3 * e["mass_kg"] * 9.81 / sum(s["spring_n_per_m"] for s in skids)  # yakıtı ve yüküyle yerde dururken yayın çökmesi: kızak yere gömülü çizilmesin
    tables["ah1p"] = {"origin": 0, "z": round(-skids[0]["at_m"][2] - sag, 3), "engines": 1, "radius": main["radius_m"], "chord": main["chord_m"], "rpm": main["speed_rpm"], "tail": {"radius": tail["radius_m"], "chord": tail["chord_m"]}}
    for id, model in HELICOPTERS.items():
        types[id], rigs[id] = helicopter(id, tables[id], model)
    tables = {t["id"]: t for t in kara_turleri.TYPES}
    for id, model in {**MADE, **TSK, **TRUCKS}.items():
        types[id], rigs[id] = ground(id, tables[id], model)
    more = unmanned()
    types.update(more[0])
    rigs.update(more[1])
    for id, ports in DECOYS.items():
        types[id]["decoys"] = ports
    people = {"yardimci_pilot": {"source": "07_Karakterler/Sivil_Pilotlar/FBX/SK_SivilPilot_02.fbx", "mesh": CIVIL[1], "animated": True, "dirt": 0}}
    note = "Araclar/gorsel_uret.py üretir, elle değiştirilmez. Alanların anlamı visuals.json'dadır. bone_offsets_m: modelde yanlış yerde duran kemiğin üst kemiğe göre kaydırılması (m). tracks: paletin bir bakla boyu ilerleyişini çizen biçim hedefi."
    with open(os.path.join(HERE, "..", "Data", "visuals_kutuphane.json"), "w", encoding="utf-8", newline="\n") as f:
        section = lambda items: "{\n" + ",\n".join("  " + json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False) for k, v in items.items()) + "\n }"
        f.write("{\n \"note\": " + json.dumps(note, ensure_ascii=False) + ",\n \"people\": " + section(people) + ",\n \"types\": " + section(types) + ",\n \"rigs\": " + section(rigs) + "\n}\n")
    print(len(types), "tür")


if __name__ == "__main__":
    main()
