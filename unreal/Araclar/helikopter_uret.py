# Helikopterlerin dışını gerçek ölçülerle çizer; pilot koltukları, panel ve göstergeler ../Kaynak'tan, eski depo modellerinden ayrılan parçalardan gelir.
# `ecisim.ps1 aktar` çalıştırır:
#   blender -b --factory-startup --python helikopter_uret.py -- <Saved/Uretilen> <Kaynak> [ad ...] [--taslak]
# Çıktı: Uretilen/Govde/<ad>/ (blend, FBX, doku). Kokpit donanımını sonra kokpit_donat.py takar.
#
# UH-60M ölçüleri: rotor göbeği, iniş takımı, yatay kuyruk ve kuyruk rotorunun yeri NASA CR-166309'daki (SER 70452) veri tablolarından,
# gövde boyu ve yüksekliği üreticinin UH-60M broşüründendir. Gövde hatları broşürdeki yandan görünüşten ölçüldü (kamerası bilinen
# noktalardan çözüldü, hata ~4 cm). Küçük parçaların yeri ve boyu, yazılar ve kuyruk numarası göz kararıdır; birlik arması yoktur.
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import bicim  # noqa: E402
import govde_ortak  # noqa: E402
import kabuk  # noqa: E402
from govde_ortak import *  # noqa: E402, F403


# --- UH-60M ---
WL = lambda w: (w - 176.0) * 0.0254   # su hattı (inç) -> yerden yükseklik; 176: takım yük altında 10 cm çökmüşken yer
FS = lambda s: (341.2 - s) * 0.0254   # gövde istasyonu (inç) -> rotor ekseninin önü
HUB = WL(315)
TAIL = Vector((FS(732), -14 * 0.0254, WL(324.7)))
CANT = math.radians(20)
MAIN, REAR = Vector((FS(297.43), 53.2 * 0.0254, 0.31)), Vector((FS(644.62), 0, 0.185))
STAB = (-8.86, -9.83, WL(244), 2.193)  # ön, arka kenar, yükseklik, yarı açıklık

BODY = [  # x, alt, üst, yarı en, en geniş z, üst köşe, alt köşe, yatma
    (4.84, 0.78, 0.92, 0.10, 0.85, 2.0, 2.0, 0), (4.815, 0.70, 1.02, 0.27, 0.86, 2.1, 2.1, 0), (4.74, 0.615, 1.145, 0.45, 0.88, 2.2, 2.2, 0), (4.60, 0.545, 1.285, 0.61, 0.90, 2.3, 2.3, 0), (4.45, 0.51, 1.385, 0.715, 0.93, 2.4, 2.4, 0),
    (4.25, 0.48, 1.495, 0.82, 0.96, 2.5, 2.6, 0), (3.98, 0.46, 1.605, 0.91, 1.00, 2.5, 2.9, 0.02), (3.86, 0.455, 1.67, 0.94, 1.02, 2.6, 3.0, 0.03), (3.60, 0.45, 1.90, 0.995, 1.05, 2.9, 3.2, 0.06), (3.30, 0.445, 2.13, 1.045, 1.08, 3.4, 3.6, 0.09),
    (3.10, 0.445, 2.235, 1.075, 1.10, 3.8, 3.8, 0.10), (2.90, 0.445, 2.28, 1.10, 1.10, 4.2, 4.0, 0.11), (2.40, 0.45, 2.31, 1.145, 1.10, 4.6, 4.4, 0.11), (1.70, 0.46, 2.32, 1.175, 1.10, 5.0, 4.6, 0.11), (0.0, 0.475, 2.32, 1.18, 1.10, 5.0, 4.6, 0.11),
    (-1.60, 0.48, 2.32, 1.18, 1.10, 5.0, 4.6, 0.11), (-2.55, 0.485, 2.32, 1.165, 1.10, 4.8, 4.4, 0.11), (-3.05, 0.53, 2.30, 1.09, 1.14, 4.2, 3.6, 0.10), (-3.60, 0.59, 2.23, 0.97, 1.18, 3.4, 3.0, 0.08), (-4.50, 0.645, 2.06, 0.79, 1.20, 2.8, 2.7, 0.05),
    (-5.50, 0.675, 1.94, 0.65, 1.20, 2.6, 2.6, 0.03), (-6.60, 0.70, 1.80, 0.53, 1.18, 2.6, 2.6, 0.02), (-7.50, 0.735, 1.69, 0.44, 1.18, 2.6, 2.6, 0), (-8.10, 0.79, 1.66, 0.38, 1.20, 2.6, 2.5, 0), (-8.80, 0.95, 1.66, 0.30, 1.30, 2.6, 2.4, 0),
    (-9.35, 1.10, 1.62, 0.20, 1.38, 2.6, 2.3, 0), (-9.62, 1.24, 1.56, 0.10, 1.42, 2.4, 2.2, 0), (-9.68, 1.36, 1.46, 0.03, 1.41, 2.0, 2.0, 0)]
DECK = [  # rotor milinin ve şanzımanın üstündeki kaporta
    (2.86, 2.20, 2.315, 0.16, 2.24, 2.4, 3, 0.1), (2.74, 2.15, 2.42, 0.36, 2.25, 2.5, 3, 0.15), (2.50, 2.12, 2.54, 0.50, 2.26, 2.7, 3, 0.22), (2.10, 2.1, 2.68, 0.60, 2.28, 3.0, 3, 0.28), (1.60, 2.1, 2.83, 0.67, 2.30, 3.3, 3, 0.30), (1.10, 2.1, 2.94, 0.70, 2.30, 3.6, 3, 0.30),
    (0.60, 2.1, 2.99, 0.70, 2.30, 3.8, 3, 0.26), (0.0, 2.1, 2.98, 0.66, 2.30, 3.8, 3, 0.20), (-0.60, 2.1, 2.93, 0.60, 2.30, 3.8, 3, 0.14), (-1.30, 2.1, 2.85, 0.57, 2.30, 3.8, 3, 0.12), (-2.10, 2.05, 2.71, 0.55, 2.28, 3.6, 3, 0.12), (-2.90, 2.0, 2.52, 0.52, 2.22, 3.2, 3, 0.14),
    (-3.60, 1.9, 2.36, 0.44, 2.12, 2.8, 3, 0.16), (-4.20, 1.8, 2.22, 0.33, 2.02, 2.5, 3, 0.16), (-4.70, 1.75, 2.09, 0.22, 1.94, 2.3, 3, 0.1), (-5.05, 1.7, 1.99, 0.13, 1.86, 2.2, 3, 0.1)]
NACELLE = [(0.20, 2.20, 2.86, 0.335, 2.53, 2.1, 2.1, 0, 0.845), (0.10, 2.175, 2.89, 0.36, 2.53, 2.1, 2.1, 0, 0.845), (-0.10, 2.16, 2.905, 0.375, 2.53, 2.2, 2.2, 0, 0.845), (-0.60, 2.16, 2.905, 0.378, 2.53, 2.4, 2.4, 0, 0.845), (-1.20, 2.17, 2.90, 0.372, 2.54, 2.7, 2.6, 0, 0.845),
           (-1.70, 2.19, 2.90, 0.366, 2.56, 3.2, 2.8, 0, 0.845), (-2.20, 2.25, 2.90, 0.36, 2.60, 3.8, 2.8, 0, 0.845), (-2.60, 2.35, 2.885, 0.345, 2.65, 4.0, 2.7, 0, 0.84), (-2.95, 2.475, 2.835, 0.32, 2.69, 4.0, 2.5, 0, 0.835), (-3.22, 2.60, 2.785, 0.28, 2.71, 3.6, 2.3, 0, 0.83),
           (-3.36, 2.68, 2.75, 0.21, 2.72, 3.0, 2.2, 0, 0.82)]
WINDOWS = {  # yan bakış (x, z)
    "kapi": rounded([(3.17, 1.36), (2.795, 2.02), (2.42, 2.03), (2.39, 1.36)], [0.05, 0.10, 0.08, 0.06]),
    "cene": rounded([(4.13, 1.00), (3.42, 1.03), (3.40, 0.68), (3.58, 0.575), (3.86, 0.66), (4.08, 0.84)], [0.05, 0.05, 0.06, 0.10, 0.2, 0.12]),
    "nisanci1": rounded([(2.05, 1.23), (2.05, 1.95), (1.82, 1.95), (1.82, 1.23)], 0.09), "nisanci2": rounded([(1.73, 1.23), (1.73, 1.95), (1.31, 1.95), (1.31, 1.23)], 0.06),
    "kabin1": rounded([(0.56, 1.20), (0.56, 1.97), (-0.02, 1.97), (-0.02, 1.20)], 0.07), "kabin2": rounded([(-0.26, 1.20), (-0.26, 1.97), (-0.84, 1.97), (-0.84, 1.20)], 0.07)}
FRONT = {"on_orta": rounded([(-0.235, 1.665), (0.235, 1.665), (0.20, 2.175), (-0.20, 2.175)], 0.035), "on_yan": rounded([(0.315, 1.665), (0.885, 1.63), (0.80, 2.02), (0.66, 2.165), (0.275, 2.18)], [0.035, 0.05, 0.09, 0.07, 0.035])}
ROOF = {"tavan": rounded([(2.93, 0.40), (2.88, 0.80), (2.44, 0.86), (2.44, 0.42)], [0.06, 0.10, 0.06, 0.06])}


def fuselage():
    body = Shell(BODY, 104, 0.07)
    shell = add(body.mesh(), None)
    room = Shell([(r[0], max(r[1] + 0.05, 0.80 if r[0] < 3.32 else 0.0), r[2] - 0.05, r[3] - 0.05, *r[4:6], 7.0 if r[0] < 3.32 else r[6], r[7]) for r in BODY if r[0] > -3.4], 72, 0.12)
    inner = add(room.mesh(x0=-1.62, x1=4.42), None)
    cutters = []
    for o in WINDOWS.values():
        cutters += both("yan", o, 0.3, 2)
    cutters += [prism("on", FRONT["on_orta"], 3.15, 5)] + both("on", FRONT["on_yan"], 3.0, 5) + both("ust", ROOF["tavan"], 1.9, 3)
    tools = merged(cutters)
    skin = body.skin()
    carve(shell, inner, tools, ["M_Boya", "M_KokpitGri", "M_CamKenar"])
    dress(pane(body.mesh(0.012), body.mesh(0.019), tools), (["M_KanopiCam", "M_Cam"], lambda p: 1 if p.center.x < 2.2 else 0))
    # Pencerelerin fitili ve çerçevesi
    for name, o in WINDOWS.items():
        for s in (1, -1):
            bead(drape(skin, "yan", o, s, 0.002), 0.011 if "kabin" in name else 0.008, "M_CamKenar", sides=6)
    for s in (1, -1):
        bead(drape(skin, "on", FRONT["on_yan"], s, 0.002), 0.008, "M_CamKenar")
        bead(drape(skin, "ust", ROOF["tavan"], s, 0.002), 0.008, "M_CamKenar")
    bead(drape(skin, "on", FRONT["on_orta"], 1, 0.002), 0.008, "M_CamKenar")
    return body, skin


def upper(skin):
    deck, pod = Shell(DECK, 64, 0.08), Shell(NACELLE, 56, 0.07)
    deck.solid("M_Boya")
    # Motor: ağzı oyuk nasel, dudak, ortada göbek; içe doğru şanzıman girişi
    for s in (1, -1):
        shell = add(pod.mesh(), None)
        if s < 0:
            shell.data.transform(Matrix.Diagonal((1, -1, 1, 1)))
            shell.data.flip_normals()
        hole = bmesh.new()
        bmesh.ops.create_cone(hole, cap_ends=True, segments=40, radius1=0.285, radius2=0.285, depth=1.0, matrix=Matrix.Translation((0.12, s * 0.845, 2.53)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
        out = prism("ust", rounded([(-1.86, s * 0.70), (-2.90, s * 0.72), (-2.90, s * 0.99), (-1.86, s * 1.03)][::s], 0.12, 6), 2.70, 3.2)
        tools = merged([hole, out])
        rim = pod.skin()
        lip = lambda p, s=s: 1 if (p.center.x > -0.45 and math.hypot(p.center.y - s * 0.845, p.center.z - 2.53) < 0.292) or (p.center.z < 2.86 and -2.92 < p.center.x < -1.84 and s * p.center.y > 0.69 and s * p.center.y < 1.04 and abs(p.normal.z) > 0.98) or (p.center.z > 2.69 and -2.92 < p.center.x < -1.84 and abs(p.normal.z) < 0.3 and rim.find_nearest(Vector((p.center.x, s * p.center.y, p.center.z)))[3] > 0.006) else 0
        boolean(shell, tools)
        dress(shell, (["M_Boya", "M_MotorIc"], lip))
    c = (0.0, 0.845, 2.53)
    hoop([(0.283, 0.10), (0.290, 0.20), (0.305, 0.222), (0.325, 0.224), (0.340, 0.205), (0.350, 0.17), (0.32, 0.10)], c, "M_BoyaParca", axis=(1, 0, 0), sides=44, mirror=True)
    lathe([(0.0, 0.10), (0.05, 0.09), (0.10, 0.05), (0.13, -0.02), (0.14, -0.30), (0.0, -0.30)], c, "M_BoyaKoyu", axis=(1, 0, 0), sides=28, mirror=True)
    for k in range(5):  # ön çerçevenin kolları
        a = 2 * math.pi * k / 5 + 0.4
        box(-0.16, -0.05, 0.845 + 0.205 * math.cos(a) - 0.085, 0.845 + 0.205 * math.cos(a) + 0.085, 2.53 + 0.205 * math.sin(a) - 0.012, 2.53 + 0.205 * math.sin(a) + 0.012, "M_BoyaKoyu", turn=(math.degrees(a), "X"), mirror=True)
    lathe([(0.0, 0.44), (0.07, 0.425), (0.13, 0.375), (0.17, 0.29), (0.185, 0.17), (0.185, -0.15), (0, -0.15)], (0.22, 0.60, 2.50), "M_BoyaParca", axis=(1, 0, 0), sides=28, mirror=True)
    # Yukarı açılan egzoz: ağzın kenarı ve içindeki kanatlar
    rim = pod.skin()
    outline = rounded([(-1.86, 0.70), (-2.90, 0.72), (-2.90, 0.99), (-1.86, 1.03)], 0.12, 6)
    for s in (1, -1):
        ring = [Vector((p.x, s * p.y, p.z)) for p in drape(rim, "ust", outline, 1, 0.006)]
        bead(ring, 0.017, "M_EgzozMetal", sides=8)
    for k in range(6):
        x = -2.02 - 0.15 * k
        sheet([(x, 2.70), (x - 0.012, 2.70), (x - 0.075, 2.865), (x - 0.063, 2.865)], 0.71, 1.0, "y", "M_EgzozMetal", mirror=True)
    top = deck.skin()
    # Motor kapaklarının mandalları, menteşeleri; kaportanın havalandırması
    for x in (-0.35, -0.95, -1.45):
        for z in (2.36, 2.72):
            for s in (1, -1):
                at = [Vector((p.x, s * p.y, p.z)) for p in drape(rim, "yan", [(x, z)], 1, 0.002, closed=False)]
                if at:
                    box(at[0].x - 0.03, at[0].x + 0.03, at[0].y - 0.006, at[0].y + 0.006, at[0].z - 0.011, at[0].z + 0.011, "M_Celik", bevel=0.003)
    for s in (1, -1):
        for k in range(7):  # kaportanın burnundaki hava alığı ızgarası
            p = drape(top, "yan", [(2.42 - 0.035 * k, 2.42), (2.40 - 0.035 * k, 2.50)], s, 0.003, closed=False, step=1)
            if len(p) == 2:
                bead(p, 0.006, "M_MatSiyah", sides=4)
    return top, rim


def tail(skin):
    # Dik kuyruk: oklu, geriye yatık
    lead, chord = (lambda z: -8.52 - (z - 2.16) * 0.832), (lambda z: 1.78 - (z - 1.55) * 0.385)
    wing([((lead(z) + (0.10 if z < 1.7 else 0), 0, z), (max(lead(z) - chord(z), end), 0, z), t, (0, 1, 0)) for z, t, end in ((1.46, 0.19, -9.42), (1.62, 0.185, -9.72), (1.90, 0.18, -99), (2.20, 0.175, -99), (2.80, 0.17, -99), (3.35, 0.175, -99), (3.62, 0.18, -99))], "M_Boya", points=16, close=0.02)
    # Mil kapağı: kuyruk bomu boyunca, sonra dik kuyruğun önünde
    ridge = Shell([(x, z - 0.16, z + 0.075, 0.115, z - 0.03, 2.6, 2, 0.1) for x, z in ((-4.55, 2.035), (-5.5, 1.94), (-6.6, 1.80), (-7.5, 1.69), (-8.05, 1.665), (-8.35, 1.70))], 24, 0.2)
    ridge.solid("M_Boya")
    # Dişli kutusunun kaportası
    lathe([(0, 0.50), (0.10, 0.485), (0.19, 0.42), (0.255, 0.30), (0.285, 0.12), (0.275, -0.10), (0.22, -0.32), (0.12, -0.50), (0, -0.56)], (-9.90, 0.06, 3.70), "M_Boya", axis=(1, 0, 0.10), sides=32)
    lathe([(0.20, 0), (0.17, 0.12), (0.12, 0.22), (0.10, 0.30)], TAIL + Vector((0, 0.34 * math.cos(CANT), -0.34 * math.sin(CANT))), "M_BoyaKoyu", axis=(0, -math.cos(CANT), math.sin(CANT)), sides=24)
    # Yatay kuyruk
    x0, x1, z, half = STAB
    for bone, s in (("Stab_L", 1), ("Stab_R", -1)):
        bones[bone] = ("Root", (-9.10, 0.1 * s, z))
        o = wing([((x0, s * y, z), (x1 + (0.02 if y > 2.1 else 0), s * y, z), t, (0, 0, 1)) for y, t in ((0.02, 0.145), (1.1, 0.14), (2.10, 0.135), (2.16, 0.12), (half, 0.05))], "M_Boya", bone=bone, points=16, close=0.015)
        mark = o.data.attributes.new("ada", "INT", "FACE")
        for a in mark.data:
            a.value = 1
        for y in (0.75, 1.5):  # arka kenarın altındaki statik püskülleri
            rod((x1, s * y, z), (x1 - 0.16, s * y, z - 0.01), 0.003, "M_MatSiyah", sides=4, bone=bone)
        box(-9.75, -9.62, s * 1.90 - 0.10, s * 1.90 + 0.10, z + 0.028, z + 0.034, "M_FormasyonIsik", bone=bone)
    hull([(-8.78, 0.0, 1.60), (-8.78, 0, 1.86), (-9.55, 0.13, 1.60), (-9.55, 0.13, 1.84), (-9.9, 0.05, 1.66), (-9.9, 0.05, 1.80), (-8.95, 0.17, 1.62), (-8.95, 0.17, 1.84)], "M_BoyaParca", bevel=0.03)
    # Kuyruk tekerleği
    bones["Oleo_Tail"], bones["TailWheel"] = ("Root", (-7.05, 0, 0.72)), ("Oleo_Tail", tuple(REAR))
    fork = REAR + Vector((0.10, 0, 0.20))
    pipe([(-6.98, 0, 0.74), (-7.25, 0, 0.60), fork + Vector((0.12, 0, 0.02)), fork], 0.047, "M_InisTakimi", sides=14, bone="Oleo_Tail")
    hull([(-6.85, 0.09, 0.80), (-6.85, 0.09, 0.66), (-7.12, 0.06, 0.62), (-7.12, 0.06, 0.78)], "M_InisTakimi", bevel=0.02)
    oleo((-7.62, 0, 0.86), fork + Vector((0.03, 0, 0.02)), 0.55, 0.043, 0.026, bone="Oleo_Tail")
    lathe([(0.062, -0.05), (0.062, 0.05), (0.04, 0.065), (0, 0.065)], fork, "M_InisTakimi", sides=18, bone="Oleo_Tail")
    for s in (1, -1):
        sheet([(fork.x + 0.04, fork.z - 0.02), (fork.x - 0.05, fork.z - 0.02), (REAR.x - 0.03, REAR.z), (REAR.x, REAR.z - 0.035), (REAR.x + 0.03, REAR.z)], s * 0.085 - 0.012, s * 0.085 + 0.012, "y", "M_InisTakimi", bone="Oleo_Tail", bevel=0.006)
    rod(REAR + Vector((0, -0.105, 0)), REAR + Vector((0, 0.105, 0)), 0.018, "M_Celik", bone="Oleo_Tail")
    aircraft_tyre(*REAR, 0.19, 0.135, 0.52, "TailWheel")


def gear(skin):
    x, y, z = MAIN
    for s, side in ((1, "L"), (-1, "R")):
        bones["MainWheel_" + side] = ("Root", (x, s * y, z))
    # Basamaklı yan kutu: öndeki far ve seyir ışığı, arkasında sürükleme kolu
    hull([(2.74, 0.95, 0.80), (2.74, 0.95, 0.50), (2.70, 1.40, 0.50), (2.70, 1.40, 0.76), (2.62, 1.47, 0.52), (2.62, 1.47, 0.74), (1.98, 1.47, 0.50), (1.98, 1.47, 0.74), (1.80, 1.36, 0.50), (1.80, 1.36, 0.72), (1.72, 0.95, 0.46), (1.72, 0.95, 0.84), (2.5, 0.95, 0.88), (2.4, 0.95, 0.42), (1.95, 1.05, 0.86)],
         "M_Boya", sym=False, mirror=True, bevel=0.025, segments=3)
    box(2.18, 2.62, 1.12, 1.44, 0.735, 0.765, "M_MatSiyah", mirror=True, bevel=0.006)  # kaydırmaz basamak
    pipe([(2.70, 1.30, 0.52), (2.86, 1.30, 0.50), (2.86, 1.46, 0.50), (2.64, 1.46, 0.52)], 0.013, "M_BoyaParca", mirror=True)
    hull([(1.84, 1.38, 0.66), (1.84, 1.38, 0.52), (1.84, 1.20, 0.66), (1.84, 1.20, 0.52), (1.55, 1.34, 0.57), (1.55, 1.34, 0.45), (1.55, 1.21, 0.57), (1.55, 1.21, 0.45)], "M_InisTakimi", sym=False, mirror=True, bevel=0.02)
    rod((1.58, 1.275, 0.51), (x + 0.06, 1.235, z + 0.02), 0.058, "M_InisTakimi", end=0.05, sides=18, mirror=True)
    lathe([(0.07, -0.05), (0.075, 0.0), (0.07, 0.05)], (1.38, 1.255, 0.42), "M_InisTakimi", axis=(-1, -0.08, -0.4), sides=18, mirror=True)
    rod((x, 1.17, z), (x, y + 0.05, z), 0.042, "M_Celik", sides=16, mirror=True)
    lathe([(0.115, -0.03), (0.115, 0.03), (0.07, 0.035)], (x, y - 0.115, z), "M_Celik", axis=(0, 1, 0), sides=28, mirror=True)  # fren
    oleo((x + 0.03, 1.165, 1.30), (x, 1.19, z + 0.05), 0.52, 0.056, 0.036, mirror=True)
    pipe([(x + 0.05, 1.22, z + 0.08), (x + 0.13, 1.25, 0.58), (x + 0.10, 1.22, 0.86)], 0.007, "M_Kablo", sides=5, mirror=True)
    aircraft_tyre(x, y, z, 0.321, 0.245, 0.45, "MainWheel_L", mirror=True)
    # Dikmenin yuvaları: altta şiş kapak, üstte tavana giren kaporta
    hull([(1.46, 1.08, 1.00), (1.46, 1.08, 0.78), (1.38, 1.24, 0.96), (1.38, 1.24, 0.80), (0.92, 1.26, 0.97), (0.92, 1.26, 0.79), (0.80, 1.08, 1.00), (0.80, 1.08, 0.78), (1.15, 1.29, 0.88)], "M_Boya", sym=False, mirror=True, bevel=0.05, segments=4)
    hull([(1.27, 1.08, 0.93), (1.25, 1.08, 2.08), (0.95, 1.08, 0.93), (0.97, 1.08, 2.08), (1.22, 1.222, 0.93), (1.00, 1.222, 0.93), (1.21, 1.232, 1.35), (1.01, 1.232, 1.35), (1.20, 1.165, 2.08), (1.02, 1.165, 2.08)], "M_Boya", sym=False, mirror=True, bevel=0.03, segments=3)
    roof = Shell([(1.80, 2.16, 2.24, 0.03, 2.21, 2, 2, 0, 0.98), (1.72, 2.10, 2.29, 0.12, 2.19, 2.3, 2.2, 0, 0.99), (1.56, 2.04, 2.33, 0.18, 2.17, 2.6, 2.3, 0, 1.00), (1.32, 1.96, 2.345, 0.205, 2.15, 2.8, 2.3, 0, 1.005), (1.10, 1.91, 2.35, 0.21, 2.15, 2.8, 2.3, 0, 1.005),
                  (0.88, 1.96, 2.345, 0.205, 2.15, 2.8, 2.3, 0, 1.005), (0.68, 2.04, 2.33, 0.18, 2.17, 2.6, 2.3, 0, 1.00), (0.52, 2.10, 2.29, 0.12, 2.20, 2.3, 2.2, 0, 0.99), (0.44, 2.16, 2.24, 0.03, 2.21, 2, 2, 0, 0.98)], 36, 0.06)
    roof.solid("M_Boya", mirror=True)


def main_rotor():
    at = (0, 0, HUB)
    bones["RotorPitch"], bones["RotorRoll"], bones["Rotor"] = ("Root", at), ("RotorPitch", at), ("RotorRoll", at)
    spin = dict(bone="Rotor")
    # Duran bölüm: mil kovanı ve dönmeyen eğik tabla, üç hidrolik kol
    lathe([(0.30, 2.90), (0.27, 3.00), (0.20, 3.03), (0.17, 3.10)], (0, 0, 0), "M_BoyaKoyu", sides=32)
    lathe([(0.20, 3.10), (0.33, 3.105), (0.34, 3.13), (0.34, 3.155), (0.20, 3.16)], (0, 0, 0), "M_RotorGobek", sides=36)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        rod((0.42 * math.cos(a), 0.42 * math.sin(a), 2.92), (0.33 * math.cos(a), 0.33 * math.sin(a), 3.13), 0.02, "M_Celik", sides=8)
    # Dönen bölüm
    lathe([(0.135, 3.0), (0.135, 3.36), (0.155, 3.38), (0.155, 3.43), (0.20, 3.45)], (0, 0, 0), "M_RotorGobek", sides=28, **spin)
    lathe([(0.21, 3.165), (0.35, 3.17), (0.36, 3.19), (0.36, 3.215), (0.21, 3.225)], (0, 0, 0), "M_RotorGobek", sides=36, **spin)
    lathe([(0.0, HUB - 0.09), (0.25, HUB - 0.09), (0.29, HUB - 0.06), (0.29, HUB + 0.055), (0.24, HUB + 0.085), (0.16, HUB + 0.09), (0.15, HUB + 0.14), (0.0, HUB + 0.14)], (0, 0, 0), "M_RotorGobek", sides=32, **spin)
    bolts([(0.20 * math.cos(a), 0.20 * math.sin(a), HUB + 0.087) for a in (2 * math.pi * k / 16 for k in range(16))], r=0.014, axis=(0, 0, 1), look="M_Civata", **spin)
    # Titreşim sönümleyici: dört kollu levha, uçlarında ağırlık
    star = []
    for k in range(4):
        a = math.pi / 2 * k
        for r, d in ((0.17, -0.55), (0.46, -0.17), (0.50, -0.12), (0.50, 0.12), (0.46, 0.17), (0.17, 0.55)):
            star.append((r * math.cos(a + d), r * math.sin(a + d)))
    sheet(star, HUB + 0.16, HUB + 0.195, "z", "M_RotorGobek", bevel=0.006, **spin)
    lathe([(0.12, HUB + 0.13), (0.12, HUB + 0.21), (0.09, HUB + 0.235), (0, HUB + 0.24)], (0, 0, 0), "M_RotorGobek", sides=24, **spin)
    for k in range(4):
        turn = Matrix.Rotation(math.pi / 2 * k, 4, "Z") @ Matrix.Translation((0, 0, 0))
        own, pal = dict(move=turn, **spin), dict(move=turn, bone=f"Pal_{k + 1}")
        # Palın kendi menteşesi: dururken sarkar, rotor hızlanınca oyun yukarı kaldırır
        bones[f"Pal_{k + 1}"] = ("Rotor", tuple(turn @ Vector((0.56, 0, HUB))))
        lathe([(0.055, -0.045), (0.065, -0.03), (0.065, 0.03), (0.055, 0.045), (0, 0.045)], (0.445, 0, HUB + 0.178), "M_BoyaKoyu", axis=(0, 0, 1), sides=20, **own)
        # Göbek kolu, esnek yatak, mil, pal bağı
        hull([(0.20, 0.14, HUB - 0.07), (0.20, 0.14, HUB + 0.06), (0.20, -0.14, HUB - 0.07), (0.20, -0.14, HUB + 0.06), (0.52, 0.115, HUB - 0.075), (0.52, 0.115, HUB + 0.075), (0.52, -0.115, HUB - 0.075), (0.52, -0.115, HUB + 0.075)], "M_RotorGobek", sym=False, bevel=0.02, **own)
        lathe([(0.10, 0.0), (0.115, 0.015), (0.115, 0.05), (0.085, 0.06), (0.10, 0.075), (0.10, 0.10), (0.075, 0.115)], (0.51, 0, HUB), "M_KaucukSiyah", axis=(1, 0, 0), sides=24, **own)
        rod((0.60, 0, HUB), (0.98, 0, HUB + 0.012), 0.062, "M_RotorGobek", end=0.055, sides=18, **pal)
        box(0.90, 1.16, -0.085, 0.085, HUB - 0.04, HUB + 0.06, "M_RotorGobek", bevel=0.015, **pal)
        for d in (-0.05, 0.05):
            lathe([(0.026, -0.065), (0.026, 0.075), (0.018, 0.085), (0, 0.085)], (1.08, d, HUB + 0.01), "M_Civata", axis=(0, 0, 1), sides=10, **pal)
        # Hatve kolu ve çubuğu: ön kenar tarafında
        hull([(0.66, 0.05, HUB - 0.03), (0.66, 0.05, HUB + 0.03), (0.80, 0.05, HUB - 0.03), (0.80, 0.05, HUB + 0.03), (0.60, 0.30, HUB - 0.05), (0.66, 0.30, HUB - 0.05), (0.60, 0.30, HUB - 0.01), (0.66, 0.30, HUB - 0.01)], "M_RotorGobek", sym=False, bevel=0.01, **pal)
        rod((0.63, 0.29, HUB - 0.03), (0.30, 0.17, 3.20), 0.017, "M_Celik", sides=10, **own)
        for t in (0.04, 0.96):
            q = Vector((0.63, 0.29, HUB - 0.03)).lerp(Vector((0.30, 0.17, 3.20)), t)
            lathe([(0.0, -0.03), (0.028, -0.02), (0.028, 0.02), (0, 0.03)], q, "M_Civata", axis=(0, 1, 0.3), sides=10, **own)
        # Gecikme sönümleyicisi
        rod((0.24, -0.23, HUB + 0.01), (0.52, -0.20, HUB + 0.01), 0.036, "M_RotorGobek", sides=16, **own)
        rod((0.52, -0.20, HUB + 0.01), (0.78, -0.12, HUB + 0.01), 0.018, "M_Krom", sides=10, **own)
        box(0.74, 0.84, -0.14, -0.04, HUB - 0.03, HUB + 0.04, "M_RotorGobek", bevel=0.01, **own)
        # Buz çözücü kablolar
        pipe(curve([(0.10, 0.05, HUB + 0.22), (0.30, 0.11, HUB + 0.27), (0.60, 0.12, HUB + 0.20), (0.92, 0.10, HUB + 0.09), (1.12, 0.09, HUB + 0.06)]), 0.011, "M_Kablo", sides=6, **own)
        pipe(curve([(0.55, -0.10, HUB + 0.09), (0.70, -0.12, HUB + 0.15), (0.88, -0.09, HUB + 0.10)]), 0.009, "M_Kablo", sides=5, **own)
        # Pal: geniş veterli, ucu geriye ve aşağı kırık; dururken kendi ağırlığıyla sarkar
        R, chord = 8.179, 0.527
        rows = [(1.02, 0.13, 0.13, 0.34), (1.20, 0.13, 0.16, 0.28), (1.45, 0.132, 0.30, 0.15), (1.70, 0.132, 0.395, 0.105)] + [(r, 0.132, 0.395, 0.095) for r in (2.6, 3.6, 4.6, 5.6, 6.6, 7.4, 7.72)] + [(7.90, 0.105, 0.405, 0.092), (8.05, 0.045, 0.43, 0.085), (8.13, -0.01, 0.445, 0.07), (R, -0.08, 0.44, 0.04)]
        spot = []
        for r, fore, aft, thick in rows:
            a = math.radians(5.0 - 11.0 * (r - 1) / (R - 1)) if r > 1.4 else math.radians(4.0)
            drop = 0.028 * r - 0.0105 * r * r - (0.055 * ((r - 7.72) / 0.46) ** 1.5 if r > 7.72 else 0)
            c, s_ = math.cos(a), math.sin(a)
            spot.append((Vector((r, fore * c, HUB + drop + fore * s_)), Vector((r, -aft * c, HUB + drop - aft * s_)), thick, (0, -s_, c)))
        for look, some in (("M_RotorPali", spot[:-3]), ("M_PervaneUc", spot[-4:-2]), ("M_RotorPali", spot[-3:])):
            o = wing(some, look, bone=f"Pal_{k + 1}", points=12, close=0.004)
            o.data.transform(turn)


def tail_rotor():
    bones["TailRotor"] = ("Root", tuple(TAIL))
    out, up, fore = Vector((0, -math.cos(CANT), math.sin(CANT))), Vector((0, math.sin(CANT), math.cos(CANT))), Vector((1, 0, 0))
    own = dict(bone="TailRotor")
    lathe([(0.10, -0.12), (0.12, -0.08), (0.12, 0.02), (0.09, 0.05), (0.09, 0.12), (0.06, 0.15), (0, 0.155)], TAIL, "M_RotorGobek", axis=out, sides=24, **own)
    for k in range(4):
        a = math.pi / 2 * k + math.radians(20)
        e, t = fore * math.cos(a) + up * math.sin(a), up * math.cos(a) - fore * math.sin(a)
        base = TAIL + out * (0.035 if k % 2 else -0.045)  # iki kiriş üst üste geçer
        m = Matrix((*(tuple(v) + (w,) for v, w in zip(zip(e, t, out), base)), (0, 0, 0, 1)))
        box(0.02, 0.34, -0.06, 0.06, -0.022, 0.022, "M_RotorGobek", move=m, bevel=0.008, **own)
        for d in (0.16, 0.28):
            lathe([(0.018, -0.035), (0.018, 0.035), (0, 0.04)], (d, 0, 0), "M_Civata", sides=8, move=m, **own)
        rod(TAIL + out * 0.13 + e * 0.05 + t * 0.03, base + e * 0.30 + t * 0.09, 0.012, "M_Celik", sides=8, **own)
        rows = [(0.30, 0.05, 0.05, 0.40), (0.42, 0.06, 0.10, 0.22), (0.58, 0.062, 0.185, 0.12), (1.0, 0.062, 0.185, 0.10), (1.45, 0.062, 0.185, 0.095), (1.60, 0.062, 0.185, 0.095), (1.66, 0.045, 0.18, 0.09), (1.676, 0.02, 0.16, 0.05)]
        spot = []
        for r, ahead, aft, thick in rows:
            w = math.radians(14 - 11 * r / 1.676)
            d = t * math.cos(w) + out * math.sin(w)
            spot.append((base + e * r + d * ahead, base + e * r - d * aft, thick, out * math.cos(w) - t * math.sin(w)))
        wing(spot[:5], "M_RotorPali", bone="TailRotor", points=10, close=0.004)
        wing(spot[4:6], "M_PervaneUc", bone="TailRotor", points=10, close=0.004)
        wing(spot[5:], "M_RotorPali", bone="TailRotor", points=10, close=0.004)


def fittings(skin, deck, pod):
    """Antenler, ışıklar, tutamaklar, silecekler, algılayıcılar."""
    # Ön cam silecekleri
    for s in (1, -1):
        arm = drape(skin, "on", [(0.10, 1.63), (0.20, 1.78), (0.44, 1.98)], s, 0.030, closed=False, step=0.08)
        bead(arm, 0.008, "M_MatSiyah", sides=5)
        bead(drape(skin, "on", [(0.33, 1.76), (0.52, 2.14)], s, 0.013, closed=False, step=0.06), 0.009, "M_KaucukSiyah", sides=5)
        root = drape(skin, "on", [(0.10, 1.62)], s, 0.012, closed=False)
        lathe([(0.026, -0.03), (0.026, 0.02), (0.014, 0.03), (0, 0.03)], root[0], "M_MatSiyah", axis=(0.55, 0, 0.83), sides=12)
    # Pitot boruları ve tel kesiciler
    for s in (1, -1):
        p = drape(skin, "ust", [(2.72, 0.30)], s, 0.0, closed=False)[0]
        pipe([p, p + Vector((0.03, s * 0.05, 0.10)), p + Vector((0.10, s * 0.06, 0.125))], 0.013, "M_BoyaParca", sides=8)
        rod(p + Vector((0.08, s * 0.06, 0.124)), p + Vector((0.32, s * 0.06, 0.128)), 0.011, "M_Celik", end=0.007, sides=10)
    wing([((3.07, 0, 2.20), (2.80, 0, 2.26), 0.10, (0, 1, 0)), ((3.10, 0, 2.52), (2.98, 0, 2.50), 0.08, (0, 1, 0))], "M_BoyaParca", points=6)
    wing([((3.22, 0, 0.47), (2.86, 0, 0.47), 0.10, (0, 1, 0)), ((2.98, 0, 0.25), (2.84, 0, 0.27), 0.08, (0, 1, 0))], "M_BoyaParca", points=6)
    # Burundaki füze ikaz algılayıcıları, iniş ve arama farları, küçük küre
    for s in (1, -1):
        p = drape(skin, "on", [(0.36, 1.12)], s, 0.0, closed=False)[0]
        way = Vector((0.86, s * 0.42, 0.28))
        lathe([(0.075, -0.05), (0.075, 0.03), (0.055, 0.045), (0.05, 0.035), (0, 0.035)], p, "M_BoyaParca", axis=way, sides=24)
        lathe([(0.048, 0.036), (0.035, 0.05), (0, 0.056)], p, "M_KameraCam", axis=way, sides=20)
        q = drape(skin, "alt", [(3.62, 0.42)], s, 0.0, closed=False)[0]
        lathe([(0.105, -0.03), (0.105, 0.012), (0.09, 0.018), (0.088, 0.006), (0, 0.006)], q, "M_BoyaParca", axis=(0.35, 0, -0.94), sides=28)
        lathe([(0.086, 0.008), (0.06, 0.018), (0, 0.022)], q, "M_InisFari", axis=(0.35, 0, -0.94), sides=24)
        r = drape(skin, "yan", [(-3.45, 1.55)], s, 0.0, closed=False)[0]  # yan arka algılayıcı
        lathe([(0.075, -0.05), (0.075, 0.035), (0.05, 0.05), (0, 0.05)], r, "M_BoyaParca", axis=(-0.5, s * 0.8, 0.2), sides=20)
        lathe([(0.045, 0.045), (0.03, 0.062), (0, 0.066)], r, "M_KameraCam", axis=(-0.5, s * 0.8, 0.2), sides=16)
    bones["Turret"], bones["TurretEl"] = ("Root", (4.34, 0, 0.47)), ("Turret", (4.34, 0, 0.34))
    lathe([(0.10, 0.10), (0.125, 0.06), (0.125, -0.02), (0.10, -0.045)], (4.34, 0, 0.47), "M_BoyaKoyu", sides=28, bone="Turret")
    for s in (1, -1):
        box(4.29, 4.39, s * 0.128 - 0.014, s * 0.128 + 0.014, 0.30, 0.46, "M_BoyaKoyu", bevel=0.01, bone="Turret")
    lathe([(0.0, -0.115), (0.05, -0.105), (0.09, -0.072), (0.112, -0.02), (0.112, 0.03), (0.09, 0.075), (0.05, 0.105), (0, 0.115)], (4.34, 0, 0.34), "M_BoyaKoyu", axis=(0, 1, 0), sides=28, bone="TurretEl")
    lathe([(0.046, 0.0), (0.046, 0.018), (0, 0.02)], (4.445, 0.035, 0.345), "M_KameraCam", axis=(1, 0, 0), sides=20, bone="TurretEl")
    lathe([(0.026, 0.0), (0.026, 0.016), (0, 0.018)], (4.443, -0.05, 0.345), "M_KameraCam", axis=(1, 0, 0), sides=16, bone="TurretEl")
    # Seyir ışıkları yan kutuda, çakarlar kuyruğun tepesinde ve karında
    for look, s in (("M_KirmiziIsik", 1), ("M_YesilIsik", -1)):
        lathe([(0.0, 0.05), (0.03, 0.045), (0.045, 0.02), (0.048, 0.0), (0, 0.0)], (2.34, s * 1.472, 0.62), look, axis=(0, s, 0), sides=16)
        lathe([(0.062, -0.01), (0.062, 0.008), (0.05, 0.012)], (2.34, s * 1.472, 0.62), "M_BoyaKoyu", axis=(0, s, 0), sides=20)
    lathe([(0.05, 0.0), (0.05, 0.05), (0.035, 0.06)], (-10.02, 0.03, 3.955), "M_BoyaKoyu", sides=16)
    lathe([(0.036, 0.0), (0.036, 0.06), (0.024, 0.085), (0, 0.092)], (-10.02, 0.03, 4.01), "M_KirmiziIsik", sides=16)
    tail_light((-10.675, 0, 3.55))
    p = drape(skin, "alt", [(-5.15, 0.0)], 1, 0.0, closed=False)[0]
    lathe([(0.055, -0.02), (0.05, 0.03), (0.036, 0.035)], p, "M_BoyaKoyu", axis=(0, 0, -1), sides=16)
    lathe([(0.036, 0.03), (0.034, 0.08), (0.02, 0.105), (0, 0.11)], p, "M_KirmiziIsik", axis=(0, 0, -1), sides=16)
    # Antenler
    for x, y, h, c in ((1.35, 0.0, 0.20, 0.17), (-2.55, 0.0, 0.15, 0.15)):
        blade_antenna(deck, "ust", x, y, 1, h, c)
    for x, y in ((1.9, 0.0), (-0.6, 0.35), (-2.2, 0.0), (-4.2, 0.0)):
        blade_antenna(skin, "alt", x, y, 1, 0.20, 0.17)
    for x in (-5.6, -6.3):
        lathe([(0.055, -0.03), (0.055, 0.02), (0.035, 0.034), (0, 0.036)], (x, 0, float(kabuk.pchip([-7.5, -6.6, -5.5, -4.5], [1.765, 1.875, 2.015, 2.11], x))), "M_BoyaParca", sides=20)
    lathe([(0.02, 0), (0.014, 0.06), (0.005, 0.10), (0.003, 1.05), (0, 1.05)], (-10.18, 0.02, 3.80), "M_MatSiyah", axis=(-0.45, 0, 0.9), sides=6)
    rail = drape(skin, "yan", [(-4.55, 1.72), (-7.35, 1.46)], 1, 0.16, closed=False, step=0.7)  # uzun menzil telsizinin borusu
    pipe(rail, 0.017, "M_BoyaParca", sides=8)
    for q in rail[::2]:
        rod(q, q - Vector((0, 0.17, 0)), 0.012, "M_BoyaParca", sides=6)
    for s in (1, -1):  # seyrüsefer anteni
        handle(skin, "yan", (-6.95, 1.24), (-7.45, 1.20), s, 0.010, 0.10)
    # Aldatıcı fişek kutusu ve arkadaki soğutma ızgaraları
    p = drape(skin, "yan", [(-5.05, 1.32)], 1, 0.0, closed=False)[0]
    box(p.x - 0.16, p.x + 0.16, p.y - 0.04, p.y + 0.115, p.z - 0.11, p.z + 0.11, "M_BoyaParca", bevel=0.01)
    for i in range(6):
        for j in range(5):
            box(p.x - 0.148 + i * 0.050, p.x - 0.106 + i * 0.050, p.y + 0.112, p.y + 0.119, p.z - 0.10 + j * 0.041, p.z - 0.066 + j * 0.041, "M_MatSiyah")
    for s in (1, -1):
        for x0, x1, z0, z1, n in ((-1.62, -1.86, 1.78, 1.94, 5), (-1.62, -1.86, 1.42, 1.58, 5), (-3.95, -4.35, 1.62, 1.80, 6)):
            for k in range(n):
                z = z0 + (z1 - z0) * (k + 0.5) / n
                bead(drape(skin, "yan", [(x0, z), (x1, z)], s, 0.004, closed=False, step=0.12), 0.0085, "M_MatSiyah", sides=4)
    # Yardımcı gücün egzozu (solda)
    hoop([(0.115, -0.10), (0.115, 0.03), (0.105, 0.035), (0.098, 0.02), (0.095, -0.10)], (-3.08, 0.90, 2.18), "M_EgzozMetal", axis=(-0.15, 1, 0.12), sides=28)
    lathe([(0.097, 0), (0, 0.001)], (-3.08, 0.86, 2.175), "M_MotorIc", axis=(-0.15, 1, 0.12), sides=20)
    # Kapı rayları, kollar, tutamaklar, basamaklar
    for s in (1, -1):
        bead(drape(skin, "yan", [(0.95, 2.115), (-2.92, 2.115)], s, 0.012, closed=False, step=0.2), 0.016, "M_BoyaParca", sides=4)
        bead(drape(skin, "yan", [(0.92, 0.72), (-2.80, 0.72)], s, 0.008, closed=False, step=0.2), 0.013, "M_BoyaParca", sides=4)
        for x, z in ((2.52, 1.20), (0.74, 1.12), (-0.93, 1.12)):
            handle(skin, "yan", (x, z), (x - 0.15, z), s, 0.009, 0.028, "M_BoyaKoyu")
        handle(skin, "yan", (2.31, 1.55), (2.31, 1.95), s)
        handle(skin, "yan", (0.93, 1.45), (0.93, 1.85), s)
        for x, z in ((2.20, 1.05), (2.20, 1.42), (-1.35, 1.0), (-1.35, 1.35), (-1.35, 1.70)):  # gömme basamaklar
            o = rounded([(x - 0.075, z - 0.045), (x + 0.075, z - 0.045), (x + 0.075, z + 0.045), (x - 0.075, z + 0.045)], 0.02)
            patch(skin, "yan", o, "M_MatSiyah", s, 0.006)
        for x, z in ((3.26, 1.86), (3.30, 1.02), (2.34, 1.90), (2.32, 0.92)):  # kapı menteşeleri
            q = drape(skin, "yan", [(x, z)], s, 0.006, closed=False)
            if q:
                box(q[0].x - 0.035, q[0].x + 0.035, q[0].y - 0.014, q[0].y + 0.014, q[0].z - 0.03, q[0].z + 0.03, "M_BoyaParca", bevel=0.005)
    # Karın: yük kancası, boşaltma ağızları
    pipe([(0.03, -0.07, 0.50), (0.03, -0.07, 0.40), (0.03, 0.0, 0.34), (0.03, 0.07, 0.40), (0.03, 0.07, 0.50)], 0.022, "M_Celik", sides=10)
    for x, y in ((-1.0, 0.45), (-1.0, -0.45), (0.9, 0.3), (-2.9, 0.2)):
        q = drape(skin, "alt", [(x, y)], 1, 0.0, closed=False)[0]
        rod(q, q + Vector((-0.04, 0, -0.06)), 0.012, "M_Celik", sides=8)


def cabin(skin):
    """Camlardan görünen kabin: yalıtımlı arka duvar, bez koltuklar, tavan boruları."""
    floor = 0.80
    box(-1.60, -1.57, -0.97, 0.97, floor, 2.08, "M_Kumas")
    for y in (-0.55, 0.0, 0.55):
        box(-1.57, -1.555, y - 0.24, y + 0.24, floor + 0.12, 2.05, "M_Kumas", bevel=0.03)
    for x, face in ((1.62, 1), (0.36, -1), (-0.62, 1), (-1.25, 1)):
        for y in ((-0.84, 0.84) if x > 1.5 else (-0.78, -0.26, 0.26, 0.78)):
            troop_seat(x, y, floor, face)
    for y in (-0.62, 0.62):
        rod((2.2, y, 2.17), (-1.55, y, 2.17), 0.022, "M_KokpitGri", sides=8)
    box(1.98, 2.06, -0.30, 0.30, floor, 1.95, "M_KokpitGri", bevel=0.02)  # orta dolap
    box(3.02, 3.72, -0.20, 0.20, floor - 0.25, floor + 0.02, "M_MatSiyah")


def uh60m(store):
    source = os.path.join(store, "02_Hava_Araclari", "Helikopterler", "Helikopter_02", "Helikopter_02.blend")
    interior(source, [((2.85, -1.02, 1.05), (4.75, 1.02, 2.6), (-0.85, 0, -0.30), 1)], Shell(BODY, 104, 0.07))
    looks(GREEN)
    body, skin = fuselage()
    deck, pod = upper(skin)
    tail(skin)
    gear(skin)
    main_rotor()
    tail_rotor()
    fittings(skin, deck, pod)
    cabin(skin)
    return {"body": body, "paint": paint_uh60m}


def paint_uh60m(shape, folder, name):
    """Boya dokusu: panel çizgileri, kapılar, kapaklar, işaretler ve kir. 8192 piksel, metrede 500 piksel (2 mm)."""
    atlas = Atlas(8192, 500, [
        Island("sol", "sol", (0, 2), (-10.62, 4.98), (0.30, 4.10), (0, 0), True), Island("sag", "sag", (0, 2), (-10.62, 4.98), (0.30, 4.10), (0, 1904)),
        Island("ust", "ust", (0, 1), (-10.62, 4.98), (-1.30, 1.30), (0, 3808)), Island("alt", "alt", (0, 1), (-10.62, 4.98), (-1.30, 1.30), (0, 5112)),
        Island("on", "on", (1, 2), (-1.15, 1.15), (0.40, 2.40), (0, 6416)),
        Island("stab_ust", "ust", (1, 0), (-2.24, 2.24), (-9.90, -8.80), (1160, 6416), True), Island("stab_alt", "alt", (1, 0), (-2.24, 2.24), (-9.90, -8.80), (1160, 6976))])
    tree = seen_surface()
    body, black, white, red = shape["body"], (0.010, 0.010, 0.010), (0.55, 0.55, 0.53), (0.42, 0.012, 0.014)
    level = lambda x, v: (lambda p: p[0] + (p[1] - p[0]) * v)(body.at(x))
    line = lambda x0, x1, v, n=14: [(x0 + (x1 - x0) * k / n, level(x0 + (x1 - x0) * k / n, v)) for k in range(n + 1)]
    rect = lambda x0, x1, z0, z1, r=0.03: rounded([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], r)
    lead, chord = (lambda z: -8.52 - (z - 2.16) * 0.832), (lambda z: 1.78 - (z - 1.55) * 0.385)
    fin = lambda f, z0, z1, n=6: [(lead(z) - f * chord(z), z) for z in (z0 + (z1 - z0) * k / n for k in range(n + 1))]
    rng = np.random.default_rng(60)
    both_sides = {"color": GREEN, "faded": (0.092, 0.095, 0.064), "waves": 0.9,
                  "plumes": [((-2.40, s * 0.82, 2.80), (-7.0, s * 0.25, 1.75), 0.34, 0.62, 1.0) for s in (1, -1)] + [((-7.8, 0, 1.95), (-9.6, 0, 3.3), 0.35, 0.5, 0.5)] + [((-3.05, 0.97, 2.19), (-4.9, 0.78, 1.95), 0.13, 0.30, 0.8)] + [((-9.9, -0.3, 3.7), (-9.6, -0.1, 2.4), 0.12, 0.25, 0.35)],
                  "wear": [((2.75, s * 1.12, 0.95), 0.35, 0.8) for s in (1, -1)] + [((0.75, s * 1.2, 0.78), 0.5, 0.75) for s in (1, -1)] + [((2.3, s * 1.35, 0.75), 0.4, 0.85) for s in (1, -1)] + [((2.2, s * 1.18, 1.3), 0.3, 0.5) for s in (1, -1)]
                  + [((-0.9, s * 1.2, 1.1), 0.25, 0.6) for s in (1, -1)] + [((-1.35, s * 1.18, 1.4), 0.3, 0.6) for s in (1, -1)] + [((0.18, s * 0.845, 2.53), 0.42, 0.6) for s in (1, -1)]}

    def sides(c, s):
        # Kapılar: çevresinde aralık, kenarında perçin
        for o in (rounded([(3.30, 1.00), (3.335, 1.34), (2.815, 2.115), (2.33, 2.125), (2.285, 0.86), (3.22, 0.84)], [0.05, 0.05, 0.10, 0.06, 0.06, 0.06]), rect(-1.02, 0.86, 0.745, 2.10, 0.06), rect(1.25, 2.12, 1.14, 2.02, 0.05)):
            c.plate(o, 1.3)
            c.groove(o, 0.007, 2.6, True)
        for o in (WINDOWS["kapi"], WINDOWS["kabin1"], WINDOWS["kabin2"], WINDOWS["nisanci1"], WINDOWS["nisanci2"], WINDOWS["cene"]):
            m = [sum(p[k] for p in o) / len(o) for k in (0, 1)]
            c.rivets([(m[0] + (p[0] - m[0]) * 1.11, m[1] + (p[1] - m[1]) * 1.085) for p in o], 0.045, 0.0042, 0.45, True)
        c.groove(rect(0.80, -0.96, 0.80, 1.10, 0.05), 0.004, 1.0, True, 0.5)
        # Gövde çerçeveleri ve boy kirişleri
        for x in (2.22, 1.22, 0.92, -1.10, -1.52, -1.95, -2.40, -2.80):
            z0, z1 = level(x, 0.03), level(x, 0.96)
            c.rivets([(x, z0), (x, z1)], 0.030, off=0.012)
            c.rivets([(x, z0), (x, z1)], 0.030, off=-0.012)
        for x in (-1.10, -1.95):
            c.groove([(x, level(x, 0.02)), (x, level(x, 0.97))], 0.0035, 1.4)
        c.groove([(-2.98, level(-2.98, 0)), (-2.98, level(-2.98, 1))], 0.007, 2.4)
        for k, x in enumerate(np.arange(-3.42, -8.6, -0.44)):
            z = [(x, level(x, v)) for v in (0.02, 0.5, 0.97)]
            c.rivets(z, 0.026, off=0.011)
            if k % 3 == 1:
                c.rivets(z, 0.026, off=-0.011)
                c.groove(z, 0.0035, 1.5)
        for v in (0.20, 0.36, 0.52, 0.68, 0.84):
            c.rivets(line(-3.02, -8.7, v), 0.026)
            c.rivets(line(-1.12, -2.95, v), 0.030)
        for v in (0.52, 0.84):
            c.groove(line(-3.0, -8.9, v), 0.0032, 1.3)
        for v in (0.12, 0.30):
            c.rivets(line(3.0, 0.95, v), 0.032)
        c.groove(line(3.35, -2.97, 0.075), 0.0035, 1.3)
        c.groove(line(3.20, -2.97, 0.955), 0.004, 1.5)
        # Burun kapağı ve kokpit çevresi
        c.groove([(3.99, 1.60), (3.955, 1.36), (3.975, 1.15), (4.30, 1.12), (4.83, 1.05)], 0.008, 2.6)
        c.groove([(3.35, 0.47), (3.36, 1.02), (3.40, 1.33)], 0.004, 1.5)
        c.rivets([(3.95, 1.18), (3.38, 1.18)], 0.035)
        # Motor kaportası, güverte
        for x in (0.02, -0.62, -1.50, -2.45):
            c.groove([(x, 2.18), (x, 2.90)], 0.005, 2.0)
            c.rivets([(x - 0.022, 2.18), (x - 0.022, 2.90)], 0.032)
        c.groove([(0.02, 2.53), (-1.50, 2.53)], 0.005, 2.0)
        c.rivets([(0.02, 2.505), (-1.50, 2.505)], 0.035)
        c.groove([(0.78, 2.30), (0.80, 3.0)], 0.007, 2.4)
        c.groove([(2.80, 2.32), (0.79, 2.345)], 0.006, 2.2)
        c.rivets([(2.70, 2.37), (0.82, 2.385)], 0.040)
        for x in (2.15, 1.45):
            c.rivets([(x, 2.36), (x, 2.90)], 0.034)
        c.groove([(0.78, 2.72), (0.22, 2.72)], 0.005, 1.8)
        for x in (-3.55, -3.98):
            c.groove([(x, 2.12), (x, 2.42)], 0.005, 1.8)
        # Dik kuyruk: ön kenar kapağı, dilmeler, arka bölüm
        c.groove(fin(0.17, 1.72, 3.55), 0.006, 2.0)
        c.rivets(fin(0.19, 1.72, 3.55), 0.028)
        c.groove(fin(0.70, 1.92, 3.55), 0.005, 1.8)
        c.rivets(fin(0.68, 1.92, 3.55), 0.028)
        c.rivets(fin(0.44, 1.72, 3.55), 0.028)
        for z in np.arange(1.92, 3.6, 0.27):
            c.rivets([(lead(z) - 0.17 * chord(z), z), (lead(z) - 0.99 * chord(z), z)], 0.028)
        c.groove([(lead(1.70) + 0.05, 1.70), (lead(1.70) - 1.6, 1.70)], 0.006, 2.0)
        # Kapaklar ve takviyeler
        for x, z, w, h in ((-2.32, 1.90, 0.30, 0.20), (-2.60, 1.02, 0.26, 0.26), (-1.72, 1.20, 0.22, 0.16), (-3.72, 1.12, 0.34, 0.24), (-4.75, 0.98, 0.26, 0.20), (-6.10, 1.62, 0.24, 0.12), (1.82, 0.86, 0.30, 0.18), (3.70, 1.32, 0.20, 0.16), (-3.40, 1.86, 0.30, 0.18), (-9.18, 2.05, 0.26, 0.18), (-0.30, 2.33, 0.22, 0.14), (-1.05, 2.70, 0.26, 0.16)):
            o = rect(x - w / 2, x + w / 2, z - h / 2, z + h / 2, 0.025)
            c.plate(o, 0.9)
            c.groove(o, 0.004, 1.6, True)
            c.rivets([(x + (p[0] - x) * 0.86, z + (p[1] - z) * 0.80) for p in o], 0.04, 0.004, 0.35, True)
        for x, z, r in ((-2.68, 1.50, 0.075), (-1.55, 0.98, 0.05), (-4.2, 1.36, 0.045)):  # yuvarlak ağızlar: yakıt, basınçlı ikmal
            o = [(x + r * math.cos(a), z + r * math.sin(a)) for a in (2 * math.pi * k / 28 for k in range(28))]
            c.plate(o, 1.2)
            c.groove(o, 0.005, 2.0, True)
            c.rivets([(x + (p[0] - x) * 1.35, z + (p[1] - z) * 1.35) for p in o], 0.03, 0.0035, 0.4, True)
        # İşaretler
        c.text("KARA KUVVETLERİ", -6.02, 0.985, 0.150, black, 0.80, 1.05)
        c.text("10660", lead(2.52) - 0.60, 2.49, 0.115, black, 0.82)
        z = 2.92
        x = lead(z) - 0.52 * chord(z)
        flag(c, x, z, 0.36, red, white)
        roundel(c, -2.27, 1.50, 0.185, red, white)
        for words, x, z, size, ink in (("KURTARMA", 2.55, 1.10, 0.036, (0.45, 0.30, 0.03)), ("ÇEK - ÇEVİR", 2.55, 1.05, 0.022, (0.45, 0.30, 0.03)), ("KAPIYI KAYDIR", 0.60, 1.05, 0.024, black), ("YAKIT JP-8", -2.68, 1.36, 0.024, white), ("TOPRAKLAMA", -2.68, 1.61, 0.016, white),
                                        ("DİKKAT: KUYRUK ROTORU", -7.52, 1.62, 0.028, (0.40, 0.03, 0.02)), ("BASMAYIN", -0.35, 2.80, 0.026, black), ("KALDIRMA NOKTASI", -4.75, 0.83, 0.018, black), ("BATARYA", 3.70, 1.22, 0.018, black), ("BASMAYIN", 1.6, 2.44, 0.028, black),
                                        ("STATİK GİRİŞ - KAPATMAYIN", -4.2, 1.26, 0.014, black), ("AKSESUAR", -3.72, 0.98, 0.016, black)):
            c.text(words, x, z, size, ink, 0.75)
        c.fill([(-7.93, 0.80), (-7.99, 0.80), (-7.99, 1.60), (-7.93, 1.60)], (0.40, 0.03, 0.02), 0.55)
        for x, z in ((-3.25, 1.72), (-8.35, 1.32)):  # gece kolu şeritleri
            c.fill(rect(x - 0.03, x + 0.03, z - 0.17, z + 0.17, 0.008), (0.30, 0.36, 0.17), 0.85)

    def top(c, s):
        for x in np.arange(2.2, -2.9, -0.5):
            for k in (1, -1):
                c.rivets([(x, k * 0.72), (x, k * 1.02)], 0.030)
        for k in (1, -1):
            c.fill([(-0.35, k * 0.42), (-2.6, k * 0.40), (-2.6, k * 0.20), (-0.35, k * 0.20)], (0.017, 0.017, 0.017), 0.62, 0.004)
            c.text("BASMAYIN", -2.30, k * 0.86, 0.04, black, 0.7)
            c.groove([(0.30, k * 0.46), (-3.3, k * 0.42)], 0.006, 2.2)
            c.rivets([(0.30, k * 0.49), (-3.3, k * 0.45)], 0.034)
            c.groove([(-4.5, k * 0.105), (-8.4, k * 0.105)], 0.005, 1.8)
            c.rivets([(-3.3, k * 0.30), (-8.4, k * 0.17)], 0.028)
            c.groove([(0.02, k * 0.845), (-1.50, k * 0.845)], 0.005, 1.8)
        for x in (0.79, 0.02, -0.62, -1.50, -2.45, -3.30):
            c.groove([(x, -1.22), (x, 1.22)], 0.006, 2.0)
            c.rivets([(x - 0.02, -1.22), (x - 0.02, 1.22)], 0.032)
        for x in np.arange(-4.9, -8.4, -0.6):
            c.groove([(x, -0.105), (x, 0.105)], 0.005, 1.8)
        c.groove(rect(-1.25, -0.75, -0.17, 0.17), 0.005, 1.8, True)
        c.groove(rect(1.05, 1.95, -0.25, 0.25), 0.005, 1.8, True)

    def bottom(c, s):
        for x in np.arange(3.3, -9.0, -0.45):
            w = 0.85 * body.at(x)[2]
            c.rivets([(x, -w), (x, w)], 0.030)
        for y in (-0.72, -0.36, 0.0, 0.36, 0.72):
            c.rivets([(3.4, y), (-3.0, y)], 0.030)
        for y in (-0.54, 0.54):
            c.groove([(3.3, y), (-2.9, y)], 0.004, 1.5)
        for x0, x1, y0, y1 in ((2.6, 2.1, -0.25, 0.25), (1.6, 1.1, -0.5, -0.1), (1.6, 1.1, 0.1, 0.5), (0.35, -0.30, -0.25, 0.25), (-0.8, -1.4, -0.5, -0.05), (-0.8, -1.4, 0.05, 0.5), (-1.9, -2.5, -0.3, 0.3), (-3.6, -4.1, -0.2, 0.2), (-5.6, -6.0, -0.15, 0.15)):
            o = rect(x0, x1, y0, y1)
            c.plate(o, 0.9)
            c.groove(o, 0.005, 1.8, True)

    def nose(c, s):
        c.groove([(-0.92, 1.05), (-0.60, 1.085), (0.0, 1.10), (0.60, 1.085), (0.92, 1.05)], 0.008, 2.6)
        c.groove([(-0.92, 1.61), (0.92, 1.61)], 0.005, 1.8)
        for k in (1, -1):
            c.groove([(k * 0.30, 1.10), (k * 0.33, 1.58)], 0.003, 1.0)
            o = rect(k * 0.58, k * 0.70, 1.20, 1.32, 0.02)
            c.groove(o, 0.004, 1.5, True)

    def stab(c, s):
        for y in np.arange(-1.95, 2.0, 0.39):
            c.rivets([(y, -8.92), (y, -9.80)], 0.028)
        for x in (-9.02, -9.30, -9.58):
            c.rivets([(-2.1, x), (2.1, x)], 0.028)
        c.groove([(-2.15, -9.0), (2.15, -9.0)], 0.0035, 1.4)
        c.groove([(-2.15, -9.62), (2.15, -9.62)], 0.0035, 1.4)
        c.text("BASMAYIN", 0.0 if s else 1.2, -9.45, 0.05, black, 0.7)
        c.text("BASMAYIN", -1.2, -9.45, 0.05, black, 0.7)

    jobs = {}
    for key, draw in (("sol", sides), ("sag", sides), ("ust", top), ("alt", bottom), ("on", nose), ("stab_ust", stab), ("stab_alt", stab)):
        c = Canvas(atlas.islands[key], atlas.scale)
        draw(c, 1 if key == "sol" else 0)
        tints = []
        if draw is sides:  # komşu saclar aynı günün boyası değildir
            xs = [-2.98] + [x for k, x in enumerate(np.arange(-3.42, -8.6, -0.44)) if k % 3 == 1] + [-8.9]
            for a, b in zip(xs, xs[1:]):
                for v0, v1 in ((0, 0.52), (0.52, 0.84), (0.84, 1)):
                    tints.append(([(a, level(a, v0)), (b, level(b, v0)), (b, level(b, v1)), (a, level(a, v1))], 1 + 0.12 * rng.uniform(-1, 1)))
            tints += [(rect(-1.02, 0.86, 0.745, 2.10), 1.05), (rect(-1.95, -1.10, 0.55, 2.2, 0.01), 0.96), (rect(-2.97, -1.96, 0.55, 2.2, 0.01), 1.03), (rect(-1.50, 0.02, 2.53, 2.92, 0.01), 0.95), (rect(-2.45, -1.51, 2.2, 2.92, 0.01), 1.05)]
        jobs[key] = (c, tints)
    with ThreadPoolExecutor(3) as pool:  # bpy yalnız yukarıda, iş parçacıkları yalnız sayı işler
        waits = {key: pool.submit(atlas.finish, c, tree, {**both_sides, "tints": tints}, 60) for key, (c, tints) in jobs.items()}
        out = {key: w.result() for key, w in waits.items()}
    paths = atlas.save(os.path.join(folder, "textures"), name, out)
    bpy.data.materials["M_Boya"].name = "eski_boya"
    fresh = kabuk.textured("M_Boya", paths)
    for o, _ in parts:
        for k, m in enumerate(o.data.materials):
            if m and m.name == "eski_boya":
                o.data.materials[k] = fresh
    bpy.data.materials.remove(bpy.data.materials["eski_boya"])
    return atlas


def models():
    """Ad -> (çizen işlev, dosyası). Her tür kendi dosyasındadır; biri değişince ötekiler yeniden üretilmez."""
    found = {"UH60M_01": (uh60m, __file__)}
    for file in sorted(f[:-3] for f in os.listdir(HERE) if f.startswith("govde_") and f.endswith(".py") and f != "govde_ortak.py"):
        module = importlib.import_module(file)
        found.update({name: (make, module.__file__) for name, make in module.MODELS.items()})
    return found


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    draft = "--taslak" in args
    args = [a for a in args if a != "--taslak"]
    out, store = os.path.abspath(args[0]), os.path.abspath(args[1])
    known = models()
    for name in args[2:] or known:
        if name not in known:
            continue
        make, file = known[name]
        folder = os.path.join(out, "Govde", name)
        h = hashlib.md5()
        for used in (file, govde_ortak.__file__, kabuk.__file__, bicim.__file__):
            with open(used, "rb") as f:
                h.update(f.read())
        mark = os.path.join(folder, "ozet.txt")
        if not draft and os.path.isfile(mark) and open(mark, encoding="ascii").read() == h.hexdigest():
            continue
        shape = make(store)
        painted = None if draft else shape["paint"](shape, folder, name)
        count = save(name, folder, draft, painted, shape.get("tilt"))
        if not draft:
            with open(mark, "w", encoding="ascii") as f:
                f.write(h.hexdigest())
        print(f"URETILDI {name}: {sum(count.values())} üçgen, {len(bones) + 1} kemik; en çok {sorted(count.items(), key=lambda t: -t[1])[:8]}")


if __name__ == "__main__":
    main()
