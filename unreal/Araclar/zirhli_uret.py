# Zırhlı ve askerî kara araçlarının modellerini üretir: AssetStore'da tank ve zırhlı araç yok.
# Boy, en, yükseklik, dingil ve palet ölçüleri fizik verisinin tablosundan (sim-core/tools/veri/kutuphane/kara_turleri.py) gelir;
# gövde ayrıntıları gerçek araçlara benzetilmiş özgün biçimlerdir, ölçülü birer kopya değildir. Arma ve marka yoktur.
# `ecisim.ps1 aktar` çalıştırır:
#   blender -b --factory-startup --python zirhli_uret.py -- <Saved/Uretilen> <tür> ...
import hashlib
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.normpath(os.path.join(HERE, "..", "..", "sim-core", "tools", "veri", "kutuphane"))
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, TABLE]
import bicim
from bicim import *
import kara_turleri

DATA = {t["id"]: t for t in kara_turleri.TYPES}
OLIVE, SAND, RUSSIAN, FOREST = (0.052, 0.062, 0.030), (0.330, 0.245, 0.145), (0.050, 0.068, 0.034), (0.040, 0.058, 0.032)


def paint(color):
    dark = tuple(c * 0.55 for c in color)
    material("M_Boya", color, 0.62, grain=(420, 0.00025))
    material("M_BoyaKoyu", dark, 0.6, grain=(420, 0.0002))
    material("M_Celik", (0.10, 0.095, 0.09), 0.5, 0.85)
    material("M_Palet", (0.075, 0.066, 0.058), 0.62, 0.7, grain=(300, 0.0006))
    material("M_Lastik", (0.018, 0.018, 0.018), 0.85, grain=(500, 0.0003))
    material("M_MatSiyah", (0.012, 0.012, 0.012), 0.7)
    material("M_Silah", (0.022, 0.022, 0.024), 0.42, 0.6)
    material("M_Periskop", (0.012, 0.03, 0.035), 0.06, 0.2)
    material("M_Cam", (0.05, 0.06, 0.055), 0.04, 0.0, 0.25)
    material("M_Mercek", (0.8, 0.8, 0.76), 0.08)
    material("M_GunduzFari", (0.7, 0.7, 0.66), 0.2)
    material("M_StopIsik", (0.25, 0.006, 0.004), 0.25)
    material("M_GeriVites", (0.6, 0.6, 0.56), 0.25)
    material("M_Sinyal", (0.6, 0.17, 0.005), 0.25)
    material("M_Branda", tuple(c * 0.85 for c in color), 0.92, grain=(900, 0.0005))
    material("M_Kumas", (0.05, 0.055, 0.045), 0.95, grain=(900, 0.0004))
    material("M_Torpido", (0.03, 0.03, 0.032), 0.7, grain=(600, 0.0002))
    material("M_Ayna", (0.6, 0.6, 0.6), 0.03, 1.0)


# --- Ortak bölümler ---
def running(t, drive, idler, rollers=(), pitch=0.17, pad="cift", holes=0, sag=0.03, teeth=11, dual=True, dish=0.06, horn=0.09):
    """Yol tekerlekleri, tahrik ve gergi tekerleği, destek makaraları ve palet. drive ve idler (x, z, yarıçap)."""
    y, width, r = t["half"], t["track"], t["radius"] - 0.056
    arms = []
    for i, x in enumerate(t["axles"], 1):
        bones[f"Arm{i}_L"], bones[f"Arm{i}_R"] = ("Root", (x, y, t["radius"])), ("Root", (x, -y, t["radius"]))
        bones[f"Wheel{i}_L"], bones[f"Wheel{i}_R"] = (f"Arm{i}_L", (x, y, t["radius"])), (f"Arm{i}_R", (x, -y, t["radius"]))
        road_wheel(x, y, t["radius"], r, width * 0.86, f"Wheel{i}_L", dual, holes, dish)
        hull([(x + a, y - width * 0.43 - b, t["radius"] + c) for a, b, c in ((0.07, 0.02, 0.07), (0.07, 0.02, -0.07), (-0.07, 0.02, -0.07), (0.42, 0.02, 0.1), (0.42, 0.02, 0.22), (0.07, 0.09, 0.07), (0.07, 0.09, -0.07), (-0.07, 0.09, -0.07), (0.42, 0.09, 0.1), (0.42, 0.09, 0.22))],
             "M_BoyaKoyu", sym=False, bone=f"Arm{i}_L", mirror=True, bevel=0.015)
        arms.append((f"Arm{i}_L", x))
    for name, (x, z, radius) in (("Sprocket", drive), ("Idler", idler)):
        bones[name + "_L"], bones[name + "_R"] = ("Root", (x, y, z)), ("Root", (x, -y, z))
    sprocket(drive[0], y, drive[1], drive[2] + 0.02, width * 0.86, "Sprocket_L", teeth)
    road_wheel(idler[0], y, idler[1], idler[2], width * 0.8, "Idler_L", dual, 0, dish)
    for x, z, radius in rollers:
        lathe([(0, width * 0.3), (radius * 0.5, width * 0.3), (radius * 0.6, width * 0.34), (radius, width * 0.34), (radius, width * 0.1), (radius * 0.6, width * 0.08), (radius * 0.6, -width * 0.08), (radius, -width * 0.1),
               (radius, -width * 0.34), (0, -width * 0.34)], (x, y, z), "M_Lastik", axis=(0, 1, 0), sides=20, mirror=True)
        rod((x, y - width * 0.34, z), (x, y - width * 0.34 - 0.16, z), 0.05, "M_BoyaKoyu", mirror=True)
    first, last = t["axles"][0], t["axles"][-1]
    circles = [(first, t["radius"], r), (last, t["radius"], r), (drive[0], drive[1], drive[2]), (idler[0], idler[1], idler[2])]
    front = max(drive[0], idler[0])
    return track(circles, y, width, pitch, arms, sag, pad, horn=horn, reach=max(front - first, 0.35) * 0.8)


def turret(x, z, gun=None, y=0.0):
    bones["Turret"] = ("Root", (x, y, z))
    if gun:
        bones["Gun"] = ("Turret", gun)


def skirts(x0, x1, y, low, high, count, thick=0.03, gap=0.012, look="M_Boya", cut_front=0.0, cut_rear=0.0, bolted=True):
    """Yan etek levhaları, önden arkaya."""
    each = (x0 - x1) / count
    for i in range(count):
        a, b = x0 - i * each - gap / 2, x0 - (i + 1) * each + gap / 2
        shape = [(a, high), (b, high), (b, low), (a, low)]
        if i == 0 and cut_front:
            shape = [(a, high), (b, high), (b, low), (a - cut_front, low), (a, low + cut_front * 0.8)]
        if i == count - 1 and cut_rear:
            shape = [(a, high), (b, high), (b, low + cut_rear * 0.8), (b + cut_rear, low), (a, low)]
        sheet(shape, y, y + thick, "y", look, bevel=0.006, mirror=True)
        if bolted:
            bolts([(a - 0.06, y + thick, high - 0.05), (b + 0.06, y + thick, high - 0.05), ((a + b) / 2, y + thick, high - 0.05)], mirror=True)


def bins(x0, x1, y0, y1, z0, z1, count, look="M_Boya", mirror=True, latch=True, **how):
    """Yan yana malzeme kutuları."""
    each = (x0 - x1) / count
    for i in range(count):
        a, b = x0 - i * each - 0.012, x0 - (i + 1) * each + 0.012
        box(b, a, y0, y1, z0, z1, look, bevel=0.018, mirror=mirror, **how)
        box(b + 0.01, a - 0.01, y0 + 0.01, y1 + 0.008, z1 - 0.035, z1 + 0.008, look, bevel=0.008, mirror=mirror, **how)
        if latch:
            for u in (0.25, 0.75):
                box(b + u * (a - b) - 0.02, b + u * (a - b) + 0.02, y1, y1 + 0.016, z1 - 0.1, z1 - 0.03, "M_BoyaKoyu", bevel=0.004, mirror=mirror, **how)


def cable(points, r=0.013):
    pipe(points, r, "M_Celik")
    for p, q in ((points[0], points[1]), (points[-1], points[-2])):
        d = (Vector(p) - Vector(q)).normalized() * 0.09
        rod(p, Vector(p) + d, r * 1.7, "M_Celik", sides=8)


def mudguards(x0, x1, y0, y1, z, drop=0.0, thick=0.02, **how):
    box(x1, x0, y0, y1, z, z + thick, "M_Boya", bevel=0.005, mirror=True, **how)
    if drop:
        box(x0 - 0.012, x0 + 0.012, y0 + 0.02, y1 - 0.02, z - drop, z + 0.01, "M_Lastik", mirror=True)


def basket(x0, x1, y, z0, z1, bone="Turret", rows=3, net=True):
    """Kule arkasındaki eşya sepeti: x0 kuleye, x1 arkaya bakar."""
    for k in range(rows):
        z = z0 + (z1 - z0) * k / (rows - 1)
        rail([(x0, y, z), (x1, y * 0.97, z), (x1, -y * 0.97, z), (x0, -y, z)], 0.013, bone=bone)
    for s in range(7):
        w = y * 0.97 * (1 - s / 3)
        rod((x1, w, z0), (x1, w, z1), 0.01, "M_Boya", sides=8, bone=bone)
    for w in (y, -y):
        rod(((x0 + x1) / 2, w, z0), ((x0 + x1) / 2, w, z1), 0.01, "M_Boya", sides=8, bone=bone)
    box(x1 + 0.01, x0, -y * 0.95, y * 0.95, z0 - 0.01, z0, "M_BoyaKoyu", bone=bone)
    if net:  # içindeki rulo branda ve çantalar
        rod(((x0 + x1) / 2, -y * 0.75, z0 + 0.13), ((x0 + x1) / 2, y * 0.15, z0 + 0.13), 0.12, "M_Branda", sides=14, bone=bone, bevel=0.03)
        box(x1 + 0.06, x0 - 0.06, y * 0.25, y * 0.8, z0, z0 + 0.24, "M_Branda", bevel=0.05, segments=3, bone=bone)


def jerrycan(x, y, z, **how):
    box(x - 0.09, x + 0.09, y - 0.17, y + 0.17, z, z + 0.42, "M_BoyaKoyu", bevel=0.03, segments=3, **how)
    box(x - 0.03, x + 0.03, y - 0.1, y + 0.1, z + 0.44, z + 0.46, "M_BoyaKoyu", bevel=0.008, **how)
    rod((x, y - 0.1, z + 0.4), (x, y - 0.1, z + 0.46), 0.02, "M_BoyaKoyu", sides=8, **how)
    rod((x, y + 0.1, z + 0.4), (x, y + 0.1, z + 0.46), 0.02, "M_BoyaKoyu", sides=8, **how)


def mirror_arm(x, y, z, reach=0.22, h=0.36, w=0.18):
    pipe([(x, y, z - 0.1), (x + 0.06, y + reach, z - 0.1), (x + 0.06, y + reach, z + h)], 0.012, "M_MatSiyah", mirror=True)
    box(x + 0.03, x + 0.075, y + reach - w / 2, y + reach + w / 2, z, z + h, "M_MatSiyah", bevel=0.015, mirror=True)
    box(x + 0.026, x + 0.031, y + reach - w / 2 + 0.015, y + reach + w / 2 - 0.015, z + 0.015, z + h - 0.015, "M_Ayna", mirror=True)


def driver_place(t, others=1):
    """Direksiyon ve koltuklar tablodaki yerlerde; görseldeki sürücü de aynı yere oturur."""
    for i, (_, x, y, z) in enumerate(t["crew"]):
        seat(x, y, z - 0.27)
    _, x, y, z = t["crew"][0]
    steering(x + 0.47, y, z - 0.08)


def wheels(t, width, steer_look="M_Boya", rim=0.55, lugs=18, drop=0.5):
    """Tekerlekler ve dingiller; kemikler: Arm yaylanır ve döner, Wheel döner."""
    y, r = t["half"], t["radius"]
    for i, x in enumerate(t["axles"], 1):
        for side, s in (("L", 1), ("R", -1)):
            bones[f"Arm{i}_{side}"] = ("Root", (x, s * y, r))
            bones[f"Wheel{i}_{side}"] = (f"Arm{i}_{side}", (x, s * y, r))
        tyre(x, y, r, r, width, f"Wheel{i}_L", rim, lugs, look=steer_look)
        rod((x, 0.12, r + 0.02), (x, y - width * 0.4, r), 0.055, "M_BoyaKoyu", mirror=True)
        lathe([(0, -0.16), (0.15, -0.12), (0.2, 0), (0.15, 0.12), (0, 0.16)], (x, 0, r + 0.02), "M_BoyaKoyu", axis=(1, 0, 0), sides=18)
        rod((x + 0.12, y - width * 0.75, r + 0.05), (x + 0.2, y - width * 0.95, r + drop), 0.035, "M_Celik", mirror=True)
        lathe([(0.06, 0), (0.06, 0.28), (0.045, 0.3), (0, 0.3)], (x - 0.1, y - width * 0.8, r + 0.02), "M_BoyaKoyu", sides=14, mirror=True)


# --- Tanklar ---
def m1a2(t):
    paint(SAND)
    step = running(t, (-5.42, 0.66, 0.30), (0.93, 0.63, 0.29), [(-1.6, 1.02, 0.09), (-3.6, 1.02, 0.09)], pitch=0.19, holes=0)
    sheet([(1.52, 1.0), (0.85, 0.47), (-5.75, 0.47), (-6.22, 0.88), (-6.22, 1.32), (1.2, 1.32)], -1.06, 1.06, "y", "M_Boya", bevel=0.02)
    hull([(1.62, 1.07, 1.03), (1.52, 1.07, 1.17), (0.95, 1.73, 1.20), (0.95, 1.73, 1.12), (-0.1, 1.73, 1.42), (-0.1, 1.07, 1.44), (-6.27, 1.73, 1.12), (-6.31, 1.73, 1.46), (-4.2, 1.73, 1.50)], "M_Boya", bevel=0.022)
    hull([(-4.35, 1.45, 1.46), (-4.55, 1.4, 1.60), (-6.25, 1.4, 1.58), (-6.29, 1.42, 1.4)], "M_Boya", bevel=0.015)
    mudguards(1.40, 0.9, 1.09, 1.74, 1.12, 0.22)
    skirts(1.30, -5.60, 1.77, 0.60, 1.27, 7, 0.045, cut_front=0.2, cut_rear=0.3)
    for y in (-0.95, -0.32, 0.32, 0.95):
        grille(-6.1, -4.75, y - 0.27, y + 0.27, 1.60, 9, height=0.03)
    box(-6.32, -6.28, -1.5, 1.5, 0.98, 1.42, "M_MatSiyah")
    for i in range(9):
        box(-6.36, -6.3, -1.5, 1.5, 1.0 + i * 0.047, 1.012 + i * 0.047, "M_Boya", turn=(25, "Y"))
    for y in (-0.75, 0, 0.75):
        box(-6.36, -6.29, y - 0.02, y + 0.02, 0.96, 1.44, "M_Boya")
    hatch(0.32, 0, 1.335, 0.33, tilt=9)
    for y, a in ((-0.28, -28), (0, 0), (0.28, 28)):
        periscope(0.80 - abs(y) * 0.35, y, 1.27, a)
    lights((1.42, 0.86, 1.33), (-6.33, 1.58, 1.24), r=0.06)
    for y in (0.7, -0.7):
        hook(1.56, y, 1.0)
        hook(-6.3, y, 0.8, move=None)
    cable([(1.0, 1.0, 1.28), (-0.2, 1.62, 1.47), (-1.6, 1.68, 1.49), (-3.6, 1.68, 1.53)])

    turret(-2.55, 1.48, (-1.05, 0, 1.87))
    lathe([(1.18, -0.04), (1.18, 0.06), (0, 0.06)], (-2.55, 0, 1.48), "M_BoyaKoyu", sides=48, bone="Turret")
    hull([(-0.58, 0.52, 1.56), (-1.30, 1.70, 1.54), (-4.55, 1.66, 1.54), (-5.28, 1.34, 1.60), (-0.62, 0.5, 1.92), (-1.75, 0.5, 2.27), (-1.95, 1.42, 2.25), (-4.6, 1.42, 2.27), (-5.22, 1.22, 2.24)], "M_Boya", bone="Turret", bevel=0.025)
    hull([(-0.30, 0.36, 1.66), (-0.30, 0.36, 2.02), (-0.95, 0.46, 1.60), (-1.25, 0.46, 2.16)], "M_Boya", bone="Gun", bevel=0.03)
    rod((-0.35, -0.24, 1.93), (0.02, -0.24, 1.93), 0.022, "M_Silah", bone="Gun")
    barrel(-0.32, 3.46, 1.87, 0.115, extractor=(1.35, 0.75, 0.165), sleeves=4)
    lathe([(0.17, 0), (0.17, 0.16), (0.13, 0.2), (0, 0.2)], (-0.42, 0, 1.87), "M_Boya", axis=(1, 0, 0), bone="Gun")
    box(3.32, 3.40, -0.03, 0.03, 1.96, 2.03, "M_BoyaKoyu", bone="Gun", bevel=0.01)
    hull([(-1.30, -0.35, 2.20), (-1.30, -0.95, 2.18), (-1.35, -0.38, 2.50), (-1.35, -0.92, 2.50), (-2.0, -0.35, 2.52), (-2.0, -0.95, 2.52), (-2.05, -0.35, 2.25), (-2.05, -0.95, 2.25)], "M_Boya", sym=False, bone="Turret", bevel=0.02)
    box(-1.32, -1.30, -0.86, -0.44, 2.28, 2.45, "M_Periskop", bone="Turret")
    hatch(-2.75, -0.75, 2.27, 0.33, bone="Turret")
    for a in range(0, 360, 45):
        periscope(-2.75 + 0.42 * math.cos(math.radians(a)), -0.75 + 0.42 * math.sin(math.radians(a)), 2.29, a, 0.07, "Turret", 0.07)
    hatch(-2.7, 0.7, 2.27, 0.31, bone="Turret")
    lathe([(0.17, 0), (0.17, 0.2), (0.15, 0.22), (0.15, 0.42), (0.12, 0.46), (0, 0.47)], (-1.75, 0.72, 2.25), "M_Boya", bone="Turret")
    box(-1.61, -1.59, 0.63, 0.81, 2.50, 2.64, "M_Periskop", bone="Turret")
    box(-2.45, -2.05, -1.02, -0.72, 2.52, 2.60, "M_BoyaKoyu", bone="Turret", bevel=0.02)
    machine_gun(-2.15, -0.87, 2.86)
    machine_gun(-2.25, 0.74, 2.62, heavy=False, shield=True)
    smoke(-1.55, 1.62, 1.92, 48, 3, 2, mirror=True)
    for y in (0.52, -0.52):
        box(-5.1, -3.75, y - 0.46, y + 0.46, 2.26, 2.292, "M_Boya", bone="Turret", bevel=0.01)
        for k in range(4):
            box(-4.95 + k * 0.33, -4.88 + k * 0.33, y - 0.4, y + 0.4, 2.29, 2.302, "M_BoyaKoyu", bone="Turret")
    bins(-1.75, -4.4, 1.60, 1.76, 1.62, 2.08, 3, bone="Turret")
    basket(-5.25, -5.82, 1.3, 1.62, 2.18)
    rod((-4.9, 0, 2.27), (-4.9, 0, 2.95), 0.02, "M_Boya", bone="Turret")
    rod((-4.9, 0, 2.95), (-4.9, 0, 3.02), 0.045, "M_MatSiyah", bone="Turret")
    antenna(-4.75, 1.15, 2.26, 2.3)
    antenna(-4.75, -1.15, 2.26, 2.3)
    return step


def leopard2a4(t):
    paint(OLIVE)
    step = running(t, (-5.66, 0.68, 0.31), (0.93, 0.70, 0.30), [(-0.9, 1.10, 0.10), (-2.1, 1.12, 0.10), (-3.4, 1.12, 0.10), (-4.7, 1.10, 0.10)], pitch=0.184, holes=6)
    sheet([(1.25, 1.1), (0.72, 0.50), (-6.0, 0.50), (-6.33, 0.95), (-6.33, 1.45), (1.0, 1.4)], -1.04, 1.04, "y", "M_Boya", bevel=0.02)
    hull([(1.35, 1.05, 1.12), (1.28, 1.05, 1.26), (0.72, 1.72, 1.38), (0.72, 1.72, 1.24), (-0.45, 1.72, 1.68), (-0.45, 1.05, 1.70), (-6.37, 1.72, 1.24), (-6.28, 1.72, 1.70)], "M_Boya", bevel=0.022)
    mudguards(1.33, 0.7, 1.07, 1.74, 1.22, 0.25)
    for i in range(3):  # öndeki ağır etekler
        a = 1.22 - i * 0.76
        box(a - 0.74, a, 1.74, 1.86, 0.74, 1.30, "M_Boya", bevel=0.025, mirror=True)
        bolts([(a - 0.12, 1.86, 1.2), (a - 0.62, 1.86, 1.2), (a - 0.12, 1.86, 0.84), (a - 0.62, 1.86, 0.84)], r=0.022, mirror=True)
    skirts(-1.08, -6.15, 1.745, 0.72, 1.30, 5, 0.022, cut_rear=0.35)
    hatch(0.12, -0.62, 1.535, 0.32, tilt=14)
    for y, a in ((-0.9, -25), (-0.62, 0), (-0.34, 25)):
        periscope(0.55, y, 1.47, a)
    box(-1.0, -0.75, -1.66, -1.2, 1.7, 1.78, "M_Boya", bevel=0.02)
    for y in (0.78, -0.78):  # yuvarlak soğutma ızgaraları
        lathe([(0.5, 0), (0.5, 0.05), (0.46, 0.05), (0.46, 0.01), (0, 0.01)], (-5.5, y, 1.70), "M_Boya", sides=40)
        lathe([(0.45, 0.012), (0.45, 0.016), (0, 0.016)], (-5.5, y, 1.70), "M_MatSiyah", sides=40)
        for k in range(12):
            a = 2 * math.pi * k / 12
            box(-0.46, 0.46, -0.008, 0.008, 0.02, 0.045, "M_Boya", move=Matrix.Translation((-5.5, y, 1.70)) @ Matrix.Rotation(a / 2, 4, "Z"))
        lathe([(0.13, 0.02), (0.13, 0.06), (0, 0.06)], (-5.5, y, 1.70), "M_Boya", sides=24)
    grille(-4.8, -4.25, 0.25, 1.35, 1.70, 5, height=0.035, mirror=True)
    for y in (0.95, -0.95):  # arkadaki egzoz ızgarası
        box(-6.40, -6.34, y - 0.55, y + 0.55, 1.05, 1.42, "M_MatSiyah")
        for i in range(6):
            box(-6.43, -6.38, y - 0.56, y + 0.56, 1.07 + i * 0.062, 1.085 + i * 0.062, "M_Boya", turn=(25, "Y"))
    lights((1.12, 0.92, 1.40), (-6.38, 1.58, 1.42))
    for y in (0.72, -0.72):
        hook(1.27, y, 1.02)
    cable([(0.9, 0.3, 1.40), (0.2, 1.3, 1.60), (-0.6, 1.62, 1.71), (-3.8, 1.64, 1.73)])

    turret(-2.35, 1.72, (-0.95, 0, 2.03))
    lathe([(1.12, -0.04), (1.12, 0.05), (0, 0.05)], (-2.35, 0, 1.71), "M_BoyaKoyu", sides=48, bone="Turret")
    hull([(-0.50, 0.98, 1.78), (-0.85, 1.33, 1.76), (-3.7, 1.33, 1.76), (-4.4, 1.28, 1.80), (-5.55, 1.02, 1.86), (-0.55, 0.96, 2.38), (-0.90, 1.28, 2.42), (-1.9, 1.22, 2.48), (-3.7, 1.24, 2.48), (-5.5, 0.96, 2.42)], "M_Boya", bone="Turret", bevel=0.022)
    box(-0.62, -0.22, -0.46, 0.46, 1.76, 2.32, "M_Boya", bone="Gun", bevel=0.03, segments=3)
    lathe([(0.21, 0), (0.21, 0.14), (0.16, 0.2), (0, 0.2)], (-0.22, 0, 2.03), "M_Boya", axis=(1, 0, 0), bone="Gun")
    rod((-0.25, 0.3, 2.06), (0.02, 0.3, 2.06), 0.022, "M_Silah", bone="Gun")
    barrel(-0.05, 3.30, 2.03, 0.112, extractor=(1.25, 0.78, 0.155), sleeves=3)
    hull([(-0.75, -0.42, 2.40), (-0.75, -0.98, 2.36), (-0.8, -0.44, 2.66), (-0.8, -0.96, 2.66), (-1.5, -0.42, 2.68), (-1.5, -0.98, 2.68), (-1.6, -0.42, 2.45), (-1.6, -0.98, 2.45)], "M_Boya", sym=False, bone="Turret", bevel=0.02)
    box(-0.785, -0.765, -0.9, -0.5, 2.44, 2.62, "M_Periskop", bone="Turret", turn=(-10, "Y"))
    lathe([(0.17, 0), (0.17, 0.12), (0.13, 0.15), (0.13, 0.34), (0.1, 0.37), (0, 0.38)], (-1.85, -0.25, 2.47), "M_Boya", bone="Turret")
    box(-1.73, -1.715, -0.33, -0.17, 2.66, 2.80, "M_Periskop", bone="Turret")
    hatch(-2.55, -0.68, 2.49, 0.33, bone="Turret")
    hatch(-2.45, 0.66, 2.49, 0.31, bone="Turret")
    for a in range(-90, 91, 45):
        periscope(-2.55 + 0.42 * math.cos(math.radians(a)), -0.68 + 0.42 * math.sin(math.radians(a)), 2.50, a, 0.07, "Turret", 0.07)
    machine_gun(-2.0, 0.68, 2.78, heavy=False)
    smoke(-3.05, 1.36, 2.05, 75, 4, 1, r=0.038, mirror=True)
    smoke(-3.05, 1.36, 2.25, 75, 4, 1, r=0.038, mirror=True)
    bins(-4.45, -5.45, 1.02, 1.28, 1.92, 2.34, 1, bone="Turret")
    basket(-5.5, -5.98, 1.0, 1.95, 2.36)
    box(-3.9, -3.3, 0.35, 0.95, 2.47, 2.52, "M_Boya", bone="Turret", bevel=0.015)
    antenna(-5.2, 0.8, 2.42, 2.4)
    antenna(-5.2, -0.8, 2.42, 2.4)
    return step


def m60t(t):
    paint(OLIVE)
    step = running(t, (-5.05, 0.74, 0.32), (0.80, 0.70, 0.31), [(-0.7, 1.10, 0.10), (-2.1, 1.12, 0.10), (-3.6, 1.12, 0.10)], pitch=0.16, holes=5)
    hull([(1.25, 0.45, 1.14), (1.18, 0.85, 1.16), (1.05, 0.98, 1.0), (0.92, 0.9, 0.74), (0.55, 0.85, 0.50), (0.2, 1.0, 0.48), (0.35, 1.07, 1.42), (-0.35, 1.07, 1.62), (-5.4, 1.07, 1.62), (-5.62, 1.05, 1.2), (-5.35, 1.0, 0.55), (-5.0, 1.0, 0.48)], "M_Boya", bevel=0.05, segments=4)
    hull([(-3.35, 1.05, 1.6), (-3.5, 1.02, 1.80), (-5.55, 1.02, 1.76), (-5.70, 1.03, 1.3)], "M_Boya", bevel=0.03, segments=3)
    mudguards(1.12, -5.55, 1.08, 1.80, 1.36, 0.0)
    for x, z, a in ((1.22, 1.30, 32), (-5.66, 1.29, -32)):
        box(x - 0.15, x + 0.15, 1.09, 1.80, z - 0.01, z + 0.01, "M_Boya", turn=(a, "Y"), mirror=True)
    skirts(0.95, -4.65, 1.79, 0.72, 1.36, 6, 0.03, cut_front=0.25, cut_rear=0.2)
    bins(-0.35, -4.9, 1.25, 1.77, 1.38, 1.72, 5)
    hatch(0.02, 0, 1.545, 0.31, tilt=16)
    for y, a in ((-0.3, -28), (0, 0), (0.3, 28)):
        periscope(0.48, y, 1.43, a)
    for y in (0.52, -0.52):
        grille(-5.35, -3.75, y - 0.42, y + 0.42, 1.80, 11, height=0.03)
    for y in (0.5, -0.5):  # arkadaki ızgaralı kapaklar
        box(-5.73, -5.67, y - 0.46, y + 0.46, 0.92, 1.62, "M_MatSiyah")
        for i in range(11):
            box(-5.77, -5.71, y - 0.47, y + 0.47, 0.94 + i * 0.062, 0.955 + i * 0.062, "M_Boya", turn=(28, "Y"))
    lights((1.10, 0.62, 1.38), (-5.72, 1.3, 1.24), r=0.07, signal=0.14)
    for y in (0.62, -0.62):
        pipe([(0.98, y - 0.2, 1.24), (1.15, y - 0.2, 1.52), (1.15, y + 0.26, 1.52), (0.98, y + 0.26, 1.24)], 0.014, "M_Boya")
        hook(1.16, y, 0.98)

    turret(-2.0, 1.64, (-0.55, 0, 2.10))
    lathe([(1.15, -0.04), (1.15, 0.1), (0, 0.1)], (-2.0, 0, 1.62), "M_BoyaKoyu", sides=48, bone="Turret")
    hull([(-0.75, 0.55, 1.78), (-1.2, 1.12, 1.74), (-2.3, 1.35, 1.72), (-3.4, 1.12, 1.78), (-4.05, 0.7, 1.95), (-1.0, 0.45, 2.45), (-1.5, 0.95, 2.52), (-2.4, 1.08, 2.58), (-3.5, 0.88, 2.55), (-4.0, 0.55, 2.45)], "M_Boya", bone="Turret", bevel=0.06, segments=4)
    hull([(0.12, 0.42, 1.88), (0.05, 0.42, 2.2), (-0.35, 0.95, 1.78), (-1.25, 1.52, 1.76), (-2.0, 1.55, 1.76), (-0.5, 0.42, 1.76), (-1.0, 0.42, 2.48), (-1.2, 0.85, 2.48), (-2.0, 1.2, 2.50), (-2.1, 1.2, 1.9)], "M_Boya", sym=False, bone="Turret", bevel=0.02, mirror=True)
    bins(-2.15, -3.75, 1.18, 1.48, 1.85, 2.35, 2, bone="Turret")
    hull([(0.30, 0.30, 1.90), (0.30, 0.30, 2.28), (-0.5, 0.40, 1.80), (-0.5, 0.40, 2.42)], "M_Boya", bone="Gun", bevel=0.04, segments=3)
    barrel(0.28, 3.70, 2.10, 0.112, extractor=(1.55, 0.72, 0.158), sleeves=3)
    rod((0.25, -0.22, 2.2), (0.55, -0.22, 2.2), 0.02, "M_Silah", bone="Gun")
    lathe([(0.52, 0), (0.52, 0.12), (0.46, 0.16), (0.44, 0.34), (0.38, 0.40), (0, 0.42)], (-2.45, -0.55, 2.55), "M_Boya", sides=32, bone="Turret")
    for a in range(0, 360, 45):
        periscope(-2.45 + 0.42 * math.cos(math.radians(a)), -0.55 + 0.42 * math.sin(math.radians(a)), 2.77, a, 0.08, "Turret", 0.08)
    machine_gun(-2.15, -0.55, 3.18)
    hatch(-2.35, 0.6, 2.59, 0.31, bone="Turret")
    machine_gun(-1.95, 0.6, 2.88, heavy=False)
    hull([(-1.05, -0.35, 2.42), (-1.05, -0.8, 2.42), (-1.1, -0.35, 2.78), (-1.1, -0.8, 2.78), (-1.65, -0.35, 2.80), (-1.65, -0.8, 2.80), (-1.75, -0.35, 2.5), (-1.75, -0.8, 2.5)], "M_Boya", sym=False, bone="Turret", bevel=0.02)
    box(-1.08, -1.055, -0.72, -0.43, 2.55, 2.72, "M_Periskop", bone="Turret", turn=(-8, "Y"))
    smoke(-0.95, 1.36, 2.15, 50, 4, 1, mirror=True)
    basket(-4.0, -4.55, 0.95, 1.92, 2.45)
    antenna(-3.6, 0.7, 2.54, 2.4)
    antenna(-3.6, -0.7, 2.54, 2.4)
    return step


def soviet_hull(t, era=False):
    step = running(t, (-5.13, 0.70, 0.31), (0.70, 0.68, 0.27), [(-0.9, 1.0, 0.085), (-2.2, 1.0, 0.085), (-3.6, 1.0, 0.085)], pitch=0.137, pad="celik", holes=6, dual=True, dish=0.08, horn=0.07, teeth=14)
    sheet([(1.12, 0.96), (0.52, 0.44), (-5.15, 0.46), (-5.65, 0.82), (-5.68, 1.2), (0.9, 1.05)], -1.07, 1.07, "y", "M_Boya", bevel=0.018)
    hull([(1.15, 1.07, 0.98), (1.10, 1.07, 0.90), (-0.12, 1.07, 1.37), (-5.62, 1.07, 1.37), (-5.71, 1.07, 0.95)], "M_Boya", bevel=0.02)
    mudguards(1.02, -5.55, 1.07, 1.74, 1.09)
    box(1.0, 1.2, 1.09, 1.73, 0.98, 1.0, "M_Boya", turn=(38, "Y"), mirror=True)
    box(1.21, 1.23, 1.12, 1.70, 0.62, 0.95, "M_Lastik", mirror=True)
    bins(0.35, -4.75, 1.14, 1.72, 1.11, 1.36, 6)
    skirts(0.95, -5.0, 1.75, 0.70, 1.12, 7, 0.018 if not era else 0.03, cut_front=0.15, cut_rear=0.25)
    for s in (1, -1):  # dalga kıran
        box(-0.36, 0.36, -0.012, 0.012, 0.0, 0.13, "M_Boya", move=Matrix.Translation((0.55, s * 0.36, 1.15)) @ Matrix.Rotation(math.radians(s * 32), 4, "Z") @ Matrix.Rotation(math.radians(17), 4, "Y"))
    hatch(0.0, 0, 1.385, 0.28, tilt=4)
    periscope(0.32, 0, 1.31, 0, 0.12)
    grille(-4.95, -4.45, -0.95, 0.95, 1.38, 6, height=0.03)
    box(-4.35, -2.95, -0.9, 0.9, 1.37, 1.40, "M_Boya", bevel=0.012)
    box(-5.55, -5.08, -0.98, 0.98, 1.37, 1.41, "M_BoyaKoyu", bevel=0.012)
    box(-4.1, -3.2, 1.60, 1.79, 1.12, 1.34, "M_Celik", bevel=0.02)  # soldaki egzoz
    grille(-4.05, -3.25, 1.45, 1.72, 1.36, 6, height=0.02)
    lights((0.78, 0.86, 1.17), (-5.66, 1.42, 1.20), r=0.07)
    for y in (0.66, -0.66):
        pipe([(0.72, y - 0.05, 1.05), (0.95, y - 0.05, 1.33), (0.95, y + 0.42, 1.33), (0.72, y + 0.42, 1.05)], 0.012, "M_Boya")
        hook(1.05, y, 0.92)
        for k, at in enumerate((-0.5, 0.5)):
            box(-5.86, -5.66, y + at * 0.4 - 0.03, y + at * 0.4 + 0.03, 1.02, 1.08, "M_Celik")
    for s in (1, -1):  # arkadaki yakıt varilleri
        rod((-5.92, s * 0.12, 1.32), (-5.92, s * 1.0, 1.32), 0.27, "M_Boya", sides=28, bevel=0.025)
        for k in (0.32, 0.8):
            lathe([(0.285, -0.02), (0.285, 0.02)], (-5.92, s * k, 1.32), "M_BoyaKoyu", axis=(0, 1, 0), sides=28)
    rod((-5.86, -1.35, 0.93), (-5.86, 1.35, 0.93), 0.1, "M_Tahta", sides=14, bevel=0.01)
    return step


def t72(t):
    paint(RUSSIAN)
    material("M_Tahta", (0.12, 0.075, 0.04), 0.9)
    step = soviet_hull(t)
    turret(-1.95, 1.37, (-0.85, 0, 1.70))
    shape = Matrix.Translation((-1.95, 0, 1.38)) @ Matrix.Diagonal((1.0, 1.08, 1, 1))
    lathe([(1.14, 0), (1.20, 0.10), (1.22, 0.24), (1.12, 0.46), (0.90, 0.66), (0.62, 0.78), (0.3, 0.83), (0, 0.84)], (0, 0, 0), "M_Boya", sides=48, bone="Turret", move=shape)
    lathe([(0.78, 0.02), (0.82, 0.14), (0.80, 0.30), (0.66, 0.50), (0.44, 0.63), (0, 0.67)], (0, 0, 0), "M_Boya", sides=36, bone="Turret", move=Matrix.Translation((-1.28, 0.60, 1.38)), mirror=True)
    hull([(-0.42, 0.26, 1.58), (-0.42, 0.26, 1.84), (-1.05, 0.34, 1.50), (-1.05, 0.34, 1.98)], "M_BoyaKoyu", bone="Gun", bevel=0.03, segments=3)
    barrel(-0.45, 3.82, 1.70, 0.105, extractor=(1.75, 0.62, 0.15), sleeves=4)
    rod((-0.5, -0.2, 1.76), (-0.22, -0.2, 1.76), 0.018, "M_Silah", bone="Gun")
    lathe([(0, -0.16), (0.12, -0.14), (0.19, -0.02), (0.19, 0.06), (0.17, 0.06)], (-0.58, -0.62, 1.95), "M_BoyaKoyu", axis=(1, 0, 0), bone="Turret")
    lathe([(0.17, 0), (0, 0.02)], (-0.52, -0.62, 1.95), "M_Periskop", axis=(1, 0, 0), bone="Turret")
    box(-1.62, -1.2, 0.42, 0.74, 2.02, 2.28, "M_Boya", bone="Turret", bevel=0.025)
    box(-1.2, -1.19, 0.48, 0.68, 2.1, 2.24, "M_Periskop", bone="Turret")
    lathe([(0.42, 0), (0.42, 0.14), (0.36, 0.18), (0, 0.2)], (-2.0, -0.58, 2.06), "M_Boya", sides=32, bone="Turret")
    hatch(-2.05, -0.58, 2.24, 0.26, bone="Turret")
    for a in (-40, 0, 40):
        periscope(-2.0 + 0.36 * math.cos(math.radians(a)), -0.58 + 0.36 * math.sin(math.radians(a)), 2.20, a, 0.07, "Turret", 0.08)
    machine_gun(-1.85, -0.58, 2.62)
    hatch(-1.95, 0.56, 2.12, 0.27, bone="Turret", tilt=0)
    smoke(-0.72, 0.95, 1.72, 28, 4, 1, r=0.045, mirror=True)
    rod((-3.28, -0.9, 1.72), (-3.28, 0.95, 1.72), 0.12, "M_Boya", sides=18, bone="Turret", bevel=0.01)  # şnorkel
    bins(-2.45, -3.15, 0.92, 1.22, 1.52, 1.86, 1, bone="Turret")
    box(-3.15, -2.85, -0.75, 0.75, 1.48, 1.82, "M_Boya", bone="Turret", bevel=0.02)
    antenna(-2.95, 0.55, 1.9, 2.3)
    return step


def t90m(t):
    paint((0.062, 0.078, 0.040))
    material("M_Tahta", (0.12, 0.075, 0.04), 0.9)
    step = soviet_hull(t, era=True)
    for i in range(4):  # yanda yumuşak zırh torbaları, önde patlayıcı zırh kutuları
        a = 0.85 - i * 0.62
        box(a - 0.6, a, 1.78, 1.87, 0.66, 1.18, "M_Boya", bevel=0.02, mirror=True)
        bolts([(a - 0.1, 1.87, 1.1), (a - 0.5, 1.87, 1.1), (a - 0.1, 1.87, 0.74), (a - 0.5, 1.87, 0.74)], mirror=True)
    for r in range(2):
        for c in range(4):
            box(-0.17, 0.17, -0.2, 0.2, 0, 0.055, "M_Boya", bevel=0.01, move=Matrix.Translation((0.86 - r * 0.37, -0.66 + c * 0.44, 1.075 + r * 0.115)) @ Matrix.Rotation(math.radians(17.5), 4, "Y"))
    for i in range(9):  # kafes zırh
        z = 0.74 + i * 0.055
        rail([(-3.7, 1.86, z), (-5.55, 1.86, z)], 0.008, mirror=True)
    for x in (-3.7, -4.6, -5.55):
        box(x - 0.015, x + 0.015, 1.78, 1.87, 0.72, 1.2, "M_Boya", mirror=True)

    turret(-1.95, 1.37, (-0.95, 0, 1.70))
    lathe([(1.12, -0.03), (1.12, 0.08), (0, 0.08)], (-1.95, 0, 1.37), "M_BoyaKoyu", sides=48, bone="Turret")
    hull([(-0.62, 0.42, 1.46), (-1.0, 1.18, 1.44), (-2.7, 1.28, 1.44), (-3.3, 0.95, 1.46), (-0.95, 0.42, 2.02), (-1.45, 1.0, 2.05), (-2.7, 1.08, 2.14), (-3.25, 0.85, 2.12)], "M_Boya", bone="Turret", bevel=0.02)
    for s in (0,):
        hull([(-0.02, 0.36, 1.60), (-0.42, 1.12, 1.52), (-1.05, 1.62, 1.50), (-0.55, 0.36, 1.45), (-0.62, 0.36, 2.02), (-0.95, 1.05, 2.02), (-1.42, 1.42, 1.98), (-1.6, 1.62, 1.55), (-1.9, 1.4, 1.95)], "M_Boya", sym=False, bone="Turret", bevel=0.015, mirror=True)
        for k in range(3):
            a = Vector((-0.10 - k * 0.36, 0.50 + k * 0.36, 1.78))
            box(-0.012, 0.012, -0.24, 0.24, -0.2, 0.2, "M_BoyaKoyu", bone="Turret", bevel=0.006, mirror=True, move=Matrix.Translation(a + Vector((-0.10, 0.03, 0.02))) @ Matrix.Rotation(math.radians(46), 4, "Z") @ Matrix.Rotation(math.radians(-32), 4, "Y"))
    bins(-1.95, -3.25, 1.18, 1.50, 1.55, 2.0, 2, bone="Turret")
    hull([(-3.2, 1.0, 1.52), (-4.45, 0.95, 1.60), (-3.2, 0.98, 2.12), (-4.45, 0.92, 2.10)], "M_Boya", bone="Turret", bevel=0.025)
    hull([(-0.28, 0.24, 1.58), (-0.28, 0.24, 1.86), (-1.1, 0.34, 1.50), (-1.1, 0.34, 1.98)], "M_BoyaKoyu", bone="Gun", bevel=0.03, segments=3)
    barrel(-0.32, 3.92, 1.70, 0.105, extractor=(1.80, 0.62, 0.148), sleeves=5)
    box(3.78, 3.86, -0.03, 0.03, 1.79, 1.85, "M_BoyaKoyu", bone="Gun", bevel=0.01)
    box(-1.55, -1.0, 0.45, 0.85, 2.03, 2.32, "M_Boya", bone="Turret", bevel=0.025)
    box(-1.0, -0.985, 0.5, 0.8, 2.09, 2.28, "M_Periskop", bone="Turret")
    lathe([(0.4, 0), (0.4, 0.12), (0.34, 0.16), (0, 0.17)], (-2.15, -0.6, 2.10), "M_Boya", sides=32, bone="Turret")
    hatch(-2.15, -0.6, 2.25, 0.26, bone="Turret")
    lathe([(0.15, 0), (0.15, 0.22), (0.13, 0.24), (0.13, 0.42), (0.1, 0.46), (0, 0.46)], (-1.55, -0.55, 2.07), "M_Boya", bone="Turret")
    box(-1.43, -1.415, -0.63, -0.47, 2.34, 2.48, "M_Periskop", bone="Turret")
    machine_gun(-2.5, -0.35, 2.56)
    box(-2.68, -2.32, -0.52, -0.2, 2.14, 2.30, "M_BoyaKoyu", bone="Turret", bevel=0.02)
    hatch(-2.1, 0.58, 2.13, 0.27, bone="Turret")
    smoke(-1.75, 1.30, 2.08, 62, 3, 2, r=0.042, rise=30, mirror=True)
    rod((-3.4, 0.55, 2.10), (-3.4, 0.55, 2.62), 0.022, "M_Boya", bone="Turret")
    antenna(-4.2, 0.7, 2.1, 2.3)
    antenna(-4.2, -0.7, 2.1, 2.3)
    return step


# --- Paletli taşıyıcılar ve obüs ---
def m113(t):
    paint(OLIVE)
    step = running(t, (0.60, 0.62, 0.23), (-3.26, 0.52, 0.22), pitch=0.152, dual=True, dish=0.04, horn=0.07, teeth=10)
    sheet([(0.95, 1.02), (0.88, 0.80), (0.45, 0.43), (-3.45, 0.41), (-3.88, 0.72), (-3.90, 1.1)], -0.87, 0.87, "y", "M_Boya", bevel=0.015)
    hull([(0.95, 1.30, 1.00), (0.17, 1.30, 1.83), (-3.86, 1.30, 1.83), (-3.91, 1.30, 1.00)], "M_Boya", bevel=0.018)
    box(-3.2, 0.62, 1.30, 1.32, 0.72, 1.04, "M_Lastik", mirror=True)
    bolts([(0.4 - k * 0.3, 1.302, 1.09) for k in range(14)], r=0.012, mirror=True)
    vane = Matrix.Translation((0.60, 0, 1.44)) @ Matrix.Rotation(math.radians(47), 4, "Y")
    box(-0.36, 0.30, -1.12, 1.12, 0.0, 0.03, "M_Boya", bevel=0.01, move=vane)
    for y in (-0.8, 0.8):
        box(-0.34, 0.28, y - 0.03, y + 0.03, 0.03, 0.055, "M_Boya", bevel=0.006, move=vane)
    hatch(-0.12, 0.62, 1.84, 0.27)
    for k, a in enumerate((-60, -20, 20, 60)):
        periscope(-0.12 + 0.36 * math.cos(math.radians(a)), 0.62 + 0.36 * math.sin(math.radians(a)), 1.85, a, 0.07, h=0.08)
    grille(-0.95, -0.05, -1.05, -0.25, 1.835, 8, height=0.03)
    box(-1.0, -0.75, 0.15, 0.32, 1.83, 1.90, "M_Celik", bevel=0.02)
    lathe([(0.075, 0), (0.075, 0.12), (0.06, 0.12), (0.06, 0.02), (0, 0.02)], (-1.02, -0.75, 1.83), "M_Celik")
    box(-3.35, -1.85, -0.72, 0.72, 1.83, 1.862, "M_Boya", bevel=0.01)  # yük bölmesinin kapağı
    for y in (-0.55, 0.55):
        rod((-1.84, y - 0.12, 1.86), (-1.84, y + 0.12, 1.86), 0.025, "M_Boya")
    turret(-1.33, 1.83)
    lathe([(0.45, 0), (0.45, 0.07), (0.40, 0.09), (0.38, 0.19), (0.30, 0.22), (0, 0.23)], (-1.33, 0, 1.83), "M_Boya", sides=32, bone="Turret")
    hatch(-1.33, 0, 2.04, 0.25, bone="Turret")
    for a in range(30, 360, 60):
        periscope(-1.33 + 0.40 * math.cos(math.radians(a)), 0.40 * math.sin(math.radians(a)), 1.93, a, 0.07, "Turret", 0.07)
    machine_gun(-0.93, 0, 2.38, shield=True)
    sheet([(-1.0, 0.62), (1.0, 0.62), (1.0, 1.72), (-1.0, 1.72)], -3.96, -3.90, "x", "M_Boya", bevel=0.012)  # rampa ve kapısı
    sheet([(0.08, 0.78), (0.72, 0.78), (0.72, 1.55), (0.08, 1.55)], -3.985, -3.955, "x", "M_Boya", bevel=0.012)
    pipe([(-3.985, 0.16, 1.05), (-4.03, 0.16, 1.05), (-4.03, 0.16, 1.2), (-3.985, 0.16, 1.2)], 0.012, "M_Boya")
    for y in (-0.6, 0.6):
        rod((-3.94, y - 0.15, 0.62), (-3.94, y + 0.15, 0.62), 0.04, "M_Boya")
    lights((0.80, 0.88, 1.32), (-3.93, 1.16, 1.40), r=0.06)
    for y in (0.72, -0.72):
        hook(0.86, y, 0.78)
    jerrycan(-4.0, 1.13, 0.92)
    jerrycan(-4.0, -1.13, 0.92)
    pipe([(-0.6, 1.31, 1.62), (-0.6, 1.36, 1.62), (-3.4, 1.36, 1.62), (-3.4, 1.31, 1.62)], 0.012, "M_Boya", mirror=True)
    rod((-1.5, 1.33, 1.45), (-2.9, 1.33, 1.45), 0.02, "M_Celik", mirror=True)
    antenna(-3.6, 1.1, 1.83, 2.2, "Root")
    return step


def m2a2(t):
    paint(SAND)
    step = running(t, (0.76, 0.74, 0.28), (-4.60, 0.66, 0.26), [(-0.7, 1.02, 0.08), (-2.0, 1.02, 0.08), (-3.3, 1.02, 0.08)], pitch=0.152, dish=0.05)
    sheet([(1.15, 1.04), (0.62, 0.48), (-4.9, 0.46), (-5.28, 0.8), (-5.28, 1.2), (0.9, 1.2)], -1.0, 1.0, "y", "M_Boya", bevel=0.015)
    hull([(1.25, 1.02, 1.02), (1.15, 1.02, 1.12), (0.85, 1.60, 1.18), (0.85, 1.60, 1.05), (-0.75, 1.32, 1.92), (-5.18, 1.32, 1.92), (-5.30, 1.60, 1.40), (-5.30, 1.60, 1.08), (-0.55, 1.60, 1.50)], "M_Boya", bevel=0.02)
    skirts(0.95, -4.95, 1.62, 0.66, 1.42, 6, 0.09, cut_front=0.25, cut_rear=0.25)
    for i in range(5):  # yan yüzeydeki ek zırh levhaları
        a = -0.95 - i * 0.84
        box(-0.40, 0.40, -0.02, 0.02, -0.20, 0.20, "M_Boya", bevel=0.01, mirror=True, move=Matrix.Translation((a - 0.4, 1.475, 1.68)) @ Matrix.Rotation(math.radians(33), 4, "X"))
    mudguards(1.12, 0.85, 1.03, 1.68, 1.06, 0.25)
    vane = Matrix.Translation((0.42, 0, 1.40)) @ Matrix.Rotation(math.radians(24), 4, "Y")
    box(-0.62, 0.55, -0.95, 0.95, 0.0, 0.035, "M_Boya", bevel=0.012, move=vane)
    hatch(-0.42, 0.72, 1.80, 0.27, tilt=22)
    for a in (-40, 0, 40):
        periscope(-0.10 + 0.05 * math.cos(math.radians(a)), 0.72 + 0.25 * math.sin(math.radians(a)), 1.68, a, 0.08)
    grille(-0.75, -0.05, -1.0, -0.15, 1.80, 6, height=0.03, move=Matrix.Translation((0, 0, 0)))
    turret(-2.0, 1.92, (-1.15, -0.1, 2.26), y=-0.1)
    lathe([(0.95, -0.02), (0.95, 0.07), (0, 0.07)], (-2.0, -0.1, 1.92), "M_BoyaKoyu", sides=40, bone="Turret")
    hull([(-0.95, 0.42, 2.02), (-1.25, 0.88, 1.98), (-2.65, 0.92, 1.98), (-3.0, 0.62, 2.0), (-1.18, 0.40, 2.46), (-1.45, 0.72, 2.52), (-2.6, 0.76, 2.55), (-2.9, 0.52, 2.52)], "M_Boya", bone="Turret", bevel=0.02, move=Matrix.Translation((0, -0.1, 0)))
    box(-1.2, -0.72, -0.27, 0.07, 2.10, 2.42, "M_Boya", bone="Gun", bevel=0.03)
    barrel(-0.75, 1.10, 2.26, 0.036, look="M_Silah", y=-0.1)
    lathe([(0.055, 0), (0.055, 0.16), (0.03, 0.16)], (1.0, -0.1, 2.26), "M_Silah", axis=(1, 0, 0), bone="Gun", sides=14)
    rod((-0.75, -0.1, 2.26), (-0.25, -0.1, 2.26), 0.06, "M_BoyaKoyu", bone="Gun", end=0.05)
    rod((-0.8, -0.28, 2.24), (-0.4, -0.28, 2.24), 0.018, "M_Silah", bone="Gun")
    box(-2.45, -1.15, 0.86, 1.22, 2.06, 2.42, "M_Boya", bone="Turret", bevel=0.03)  # tanksavar füze kutusu
    for z in (2.15, 2.33):
        lathe([(0.075, 0), (0.075, 0.02), (0, 0.02)], (-1.16, 1.04, z), "M_BoyaKoyu", axis=(1, 0, 0), bone="Turret")
    hull([(-1.35, -0.42, 2.48), (-1.35, -0.86, 2.46), (-1.4, -0.42, 2.84), (-1.4, -0.82, 2.84), (-1.95, -0.42, 2.86), (-1.95, -0.82, 2.86), (-2.0, -0.42, 2.5), (-2.0, -0.86, 2.5)], "M_Boya", sym=False, bone="Turret", bevel=0.02)
    box(-1.385, -1.365, -0.78, -0.48, 2.58, 2.80, "M_Periskop", bone="Turret", turn=(-6, "Y"))
    hatch(-2.25, 0.32, 2.56, 0.27, bone="Turret")
    hatch(-2.35, -0.48, 2.56, 0.27, bone="Turret")
    lathe([(0.14, 0), (0.14, 0.2), (0.12, 0.36), (0, 0.38)], (-2.75, 0.25, 2.52), "M_Boya", bone="Turret")
    smoke(-1.12, 0.66, 2.3, 28, 4, 1, bone="Turret", r=0.038, mirror=False)
    smoke(-1.12, -0.86, 2.3, -28, 4, 1, bone="Turret", r=0.038, mirror=False)
    basket(-2.95, -3.38, 0.72, 2.08, 2.42, rows=2)
    box(-4.9, -3.65, -0.8, 0.8, 1.92, 1.955, "M_Boya", bevel=0.012)
    sheet([(-1.0, 0.72), (1.0, 0.72), (0.95, 1.82), (-0.95, 1.82)], -5.40, -5.28, "x", "M_Boya", bevel=0.02)
    sheet([(0.15, 0.9), (0.75, 0.9), (0.75, 1.65), (0.15, 1.65)], -5.42, -5.39, "x", "M_Boya", bevel=0.012)
    bins(-5.30, -5.62, 1.08, 1.56, 1.0, 1.75, 1)
    lights((1.0, 0.86, 1.28), (-5.64, 1.32, 0.90), r=0.06)
    for y in (0.7, -0.7):
        hook(1.1, y, 0.95)
    antenna(-2.8, -0.75, 2.5, 2.3)
    antenna(-4.6, 1.1, 1.92, 2.3, "Root")
    return step


def bmp2(t):
    paint(RUSSIAN)
    step = running(t, (0.85, 0.70, 0.25), (-4.22, 0.64, 0.23), [(-0.6, 0.98, 0.075), (-1.8, 0.98, 0.075), (-3.0, 0.98, 0.075)], pitch=0.139, pad="celik", dual=False, dish=0.05, horn=0.06, teeth=12)
    hull([(1.40, 1.06, 1.08), (0.72, 1.06, 0.42), (-4.7, 1.06, 0.42), (-5.10, 1.06, 0.62), (-5.2, 1.06, 1.2), (1.0, 1.06, 1.2)], "M_Boya", bevel=0.015)
    hull([(1.45, 1.10, 1.10), (1.38, 1.10, 1.20), (1.2, 1.52, 1.18), (1.2, 1.52, 1.08), (-0.45, 1.30, 1.62), (-4.9, 1.30, 1.62), (-5.28, 1.24, 1.42), (-5.26, 1.52, 1.08), (-0.4, 1.52, 1.30)], "M_Boya", bevel=0.015)
    slope = Matrix.Translation((0.55, 0, 1.385)) @ Matrix.Rotation(math.radians(13), 4, "Y")
    for i in range(7):  # ön kaputun kaburgaları
        box(-0.72 + i * 0.2, -0.68 + i * 0.2, -0.95, 0.75, 0, 0.03, "M_Boya", bevel=0.006, move=slope)
    box(0.55, 0.60, -1.05, 1.05, 0.0, 0.16, "M_Boya", bevel=0.01, move=slope)
    skirts(0.95, -4.75, 1.525, 0.88, 1.12, 6, 0.018, cut_front=0.1)
    for x in (-0.55, -1.3, -3.2, -3.9):  # yan nişan delikleri
        lathe([(0.075, 0), (0.075, 0.02), (0.05, 0.035), (0, 0.035)], (x, 1.40, 1.47), "M_BoyaKoyu", axis=(0, 1, 0.55), sides=16, mirror=True)
        periscope(x, 1.20, 1.64, 90, 0.06, h=0.06, mirror=True)
    hatch(-0.35, 0.72, 1.63, 0.27)
    for a in (-35, 0, 35):
        periscope(-0.02, 0.72 + a * 0.008, 1.58, a, 0.08)
    hatch(-0.95, 0.72, 1.64, 0.25)
    grille(-0.95, -0.15, -1.05, -0.2, 1.63, 7, height=0.03)
    turret(-1.95, 1.62, (-1.10, 0, 1.90))
    lathe([(1.12, 0), (1.12, 0.06), (1.05, 0.10), (0.78, 0.44), (0.72, 0.47), (0, 0.49)], (-1.95, 0, 1.62), "M_Boya", sides=48, bone="Turret")
    hull([(-0.78, 0.16, 1.80), (-0.78, 0.16, 2.02), (-1.35, 0.24, 1.72), (-1.35, 0.24, 2.08)], "M_BoyaKoyu", bone="Gun", bevel=0.02)
    rod((-0.82, 0, 1.90), (0.1, 0, 1.90), 0.05, "M_Silah", bone="Gun", end=0.034)
    rod((0.1, 0, 1.90), (1.35, 0, 1.90), 0.03, "M_Silah", bone="Gun")
    lathe([(0.03, 0), (0.05, 0.02), (0.05, 0.2), (0.022, 0.2)], (1.32, 0, 1.90), "M_Silah", axis=(1, 0, 0), sides=14, bone="Gun")
    rod((-0.85, -0.14, 1.94), (-0.45, -0.14, 1.94), 0.018, "M_Silah", bone="Gun")
    hatch(-2.05, -0.38, 2.11, 0.24, bone="Turret")
    hatch(-2.05, 0.38, 2.11, 0.24, bone="Turret")
    for y in (0.38, -0.38):
        periscope(-1.62, y, 2.10, 0, 0.09, "Turret")
        periscope(-1.72, y + math.copysign(0.24, y), 2.08, math.copysign(50, y), 0.07, "Turret", 0.07)
    rod((-2.45, 0, 2.30), (-1.35, 0, 2.30), 0.075, "M_BoyaKoyu", bone="Turret", sides=18, bevel=0.01)  # füze tüpü
    rod((-1.95, 0, 2.08), (-1.95, 0, 2.26), 0.04, "M_Boya", bone="Turret")
    lathe([(0, -0.14), (0.09, -0.12), (0.13, 0), (0.12, 0.02), (0, 0.03)], (-1.35, 0.55, 2.02), "M_BoyaKoyu", axis=(1, 0, 0), bone="Turret")
    smoke(-1.75, 0.98, 1.86, 55, 3, 1, r=0.042, mirror=True)
    for y in (0.55, -0.55):  # içi yakıt dolu arka kapılar
        hull([(-5.2, y - 0.46, 0.72), (-5.2, y + 0.46, 0.72), (-5.2, y - 0.46, 1.50), (-5.2, y + 0.46, 1.50), (-5.42, y - 0.36, 0.85), (-5.42, y + 0.36, 0.85), (-5.40, y - 0.36, 1.40), (-5.40, y + 0.36, 1.40)], "M_Boya", sym=False, bevel=0.03, segments=3)
        box(-4.6, -3.35, y - 0.42, y + 0.42, 1.62, 1.655, "M_Boya", bevel=0.012)
    lights((0.98, 0.95, 1.36), (-5.28, 1.28, 1.24), r=0.065)
    for y in (0.7, -0.7):
        hook(1.28, y, 0.95)
    antenna(-2.75, 0.45, 2.0, 2.3)
    return step


def t155(t):
    paint(OLIVE)
    step = running(t, (0.84, 0.72, 0.31), (-5.33, 0.64, 0.28), [(-1.0, 1.04, 0.09), (-2.5, 1.04, 0.09), (-4.0, 1.04, 0.09)], pitch=0.165)
    sheet([(1.2, 1.05), (0.65, 0.46), (-5.7, 0.46), (-6.15, 0.85), (-6.15, 1.3), (0.9, 1.3)], -1.12, 1.12, "y", "M_Boya", bevel=0.015)
    hull([(1.25, 1.14, 1.04), (1.15, 1.14, 1.16), (0.8, 1.68, 1.22), (0.8, 1.68, 1.10), (-0.55, 1.68, 1.62), (-0.55, 1.14, 1.66), (-6.19, 1.68, 1.10), (-6.12, 1.68, 1.66)], "M_Boya", bevel=0.02)
    mudguards(1.18, 0.75, 1.16, 1.69, 1.10, 0.25)
    skirts(0.75, -5.75, 1.68, 0.86, 1.14, 6, 0.02)
    hatch(0.05, 0.82, 1.50, 0.29, tilt=19)
    for a in (-35, 0, 35):
        periscope(0.45, 0.82 + a * 0.008, 1.38, a, 0.08)
    grille(-0.95, 0.0, -1.35, -0.15, 1.60, 8, height=0.04, move=Matrix.Translation((0, 0, 0.03)))
    box(-1.05, -0.35, -1.71, -1.60, 1.2, 1.5, "M_Celik", bevel=0.02)
    for s in (1, -1):  # yol kilidi
        rod((0.75, s * 0.34, 1.26), (0.95, 0, 2.14), 0.03, "M_Boya")
    lathe([(0.17, -0.05), (0.17, 0.05), (0.135, 0.05), (0.135, -0.05)], (0.96, 0, 2.30), "M_Boya", axis=(1, 0, 0))

    turret(-3.6, 1.68, (-1.85, 0, 2.32))
    lathe([(1.35, -0.04), (1.35, 0.06), (0, 0.06)], (-3.6, 0, 1.68), "M_BoyaKoyu", sides=48, bone="Turret")
    hull([(-1.50, 1.05, 1.78), (-1.85, 1.55, 1.76), (-5.7, 1.60, 1.76), (-6.10, 1.45, 1.80), (-1.95, 0.95, 2.95), (-2.35, 1.30, 3.02), (-5.6, 1.38, 3.05), (-6.0, 1.28, 3.0)], "M_Boya", bone="Turret", bevel=0.03)
    box(-1.95, -1.25, -0.42, 0.42, 1.98, 2.66, "M_Boya", bone="Gun", bevel=0.05, segments=3)
    lathe([(0.25, 0), (0.25, 0.35), (0.19, 0.45), (0.19, 0.95), (0.15, 1.0)], (-1.3, 0, 2.32), "M_Boya", axis=(1, 0, 0), sides=28, bone="Gun")
    barrel(-0.4, 5.81, 2.32, 0.135, extractor=(1.9, 0.95, 0.205), brake=0.75, tip=0.105)
    for s in (1, -1):
        rod((-1.25, s * 0.24, 2.58), (-0.45, s * 0.2, 2.52), 0.06, "M_BoyaKoyu", bone="Gun")
    hatch(-3.6, -0.75, 3.05, 0.32, bone="Turret")
    lathe([(0.45, 0), (0.45, 0.05), (0.40, 0.07)], (-3.6, -0.75, 3.02), "M_Boya", sides=32, bone="Turret")
    machine_gun(-3.1, -0.75, 3.36, shield=False)
    hatch(-3.7, 0.75, 3.04, 0.30, bone="Turret")
    box(-2.75, -2.35, 0.45, 0.85, 3.0, 3.22, "M_Boya", bone="Turret", bevel=0.025)
    box(-2.35, -2.335, 0.52, 0.78, 3.06, 3.18, "M_Periskop", bone="Turret")
    box(-4.35, -3.55, 1.50, 1.58, 1.98, 2.62, "M_Boya", bone="Turret", bevel=0.02, mirror=True, turn=(9.5, "X"))  # yan kapılar
    bins(-4.6, -5.8, 1.50, 1.74, 1.95, 2.55, 2, bone="Turret")
    bins(-2.2, -3.3, 1.50, 1.70, 1.95, 2.35, 2, bone="Turret")
    sheet([(-0.55, 1.9), (0.55, 1.9), (0.55, 2.75), (-0.55, 2.75)], -6.14, -6.02, "x", "M_Boya", bevel=0.02, bone="Turret")
    basket(-6.05, -6.40, 1.25, 2.82, 3.05, rows=2, net=False)
    smoke(-1.95, 1.22, 2.55, 30, 3, 2, bone="Turret", r=0.042, mirror=True)
    for z in (1.95, 2.15, 2.35):
        rail([(-2.1, 1.62, z), (-2.1, 1.70, z), (-2.05, 1.70, z), (-2.05, 1.62, z)], 0.01, bone="Turret", mirror=True)
    sheet([(-0.7, 0.75), (0.7, 0.75), (0.7, 1.55), (-0.7, 1.55)], -6.24, -6.14, "x", "M_Boya", bevel=0.02)
    lights((1.02, 0.95, 1.33), (-6.20, 1.40, 1.36), r=0.07)
    for y in (0.75, -0.75):
        hook(1.12, y, 0.92)
        hook(-6.2, y, 0.8, move=None)
    antenna(-5.6, 1.1, 3.03, 2.4)
    antenna(-5.6, -1.1, 3.03, 2.4)
    return step


# --- Tekerlekli zırhlılar ---
def arches(t, y0, y1, z, r=0.68, thick=0.02):
    """Çamurluklar: her tekerleğin üstünde yarım halka."""
    for x in t["axles"]:
        line = [(x + r * math.cos(a), t["radius"] + r * math.sin(a)) for a in (math.radians(20 + 14 * k) for k in range(11))]
        line = [(px, min(pz, z)) for px, pz in line]
        sheet(line + [(px + (x - px) * 0.035, pz - thick) for px, pz in reversed(line)], y0, y1, "y", "M_BoyaKoyu", mirror=True)


def btr80(t):
    paint(RUSSIAN)
    wheels(t, t["tire_width"], lugs=20, rim=0.5)
    hull([(1.25, 0.55, 1.12), (0.75, 0.86, 0.62), (-5.6, 0.88, 0.60), (-6.05, 0.7, 1.0), (0.9, 0.88, 1.22), (-6.0, 0.88, 1.25)], "M_Boya", bevel=0.03)
    hull([(1.50, 0.80, 1.18), (1.40, 0.95, 1.10), (0.75, 1.42, 1.22), (0.70, 1.40, 1.16), (-5.8, 1.42, 1.22), (-5.8, 1.40, 1.16), (-6.15, 1.12, 1.30), (0.15, 0.95, 1.80), (-0.45, 1.0, 1.95), (-5.35, 1.0, 1.95), (-6.02, 0.95, 1.62), (1.42, 0.8, 1.30)], "M_Boya", bevel=0.018)
    arches(t, 1.02, 1.43, 1.20)
    vane = Matrix.Translation((0.98, 0, 1.46)) @ Matrix.Rotation(math.radians(22), 4, "Y")
    box(-0.36, 0.40, -0.72, 0.72, 0.02, 0.045, "M_Boya", bevel=0.01, move=vane)
    for y in (0.46, -0.46):  # ön camlar ve kalkık kapakları
        wind = Matrix.Translation((-0.02, y, 1.845)) @ Matrix.Rotation(math.radians(-62), 4, "Y")
        box(-0.17, 0.17, -0.30, 0.30, -0.01, 0.012, "M_Boya", bevel=0.01, move=wind)
        box(-0.12, 0.12, -0.24, 0.24, 0.012, 0.02, "M_Periskop", move=wind)
        box(-0.12, 0.26, y - 0.30, y + 0.30, 2.02, 2.045, "M_Boya", bevel=0.008, turn=(-8, "Y"))
        hatch(-0.62, y, 1.955, 0.26)
        for a in (-40, 40):
            periscope(-0.32, y + a * 0.006, 1.95, a, 0.07)
    turret(-1.45, 1.95, (-1.0, 0, 2.14))
    lathe([(0.74, 0), (0.74, 0.05), (0.68, 0.08), (0.46, 0.34), (0.40, 0.37), (0, 0.38)], (-1.45, 0, 1.95), "M_Boya", sides=40, bone="Turret")
    box(-0.98, -0.72, -0.20, 0.16, 2.04, 2.26, "M_BoyaKoyu", bone="Gun", bevel=0.03)
    rod((-0.75, 0.02, 2.14), (0.35, 0.02, 2.14), 0.042, "M_Silah", bone="Gun", end=0.034)
    rod((0.35, 0.02, 2.14), (0.72, 0.02, 2.14), 0.022, "M_Silah", bone="Gun")
    lathe([(0.022, 0), (0.045, 0.1), (0.045, 0.12), (0.02, 0.12)], (0.68, 0.02, 2.14), "M_Silah", axis=(1, 0, 0), sides=14, bone="Gun")
    rod((-0.75, -0.13, 2.16), (-0.35, -0.13, 2.16), 0.018, "M_Silah", bone="Gun")
    periscope(-1.15, 0.28, 2.28, 0, 0.08, "Turret")
    lathe([(0, -0.12), (0.08, -0.1), (0.11, 0.0), (0, 0.02)], (-0.95, 0.42, 2.32), "M_BoyaKoyu", axis=(1, 0, 0), bone="Turret")
    smoke(-2.02, 0, 2.18, 180, 6, 1, bone="Turret", r=0.04, step=0.095)
    door = Matrix.Translation((-2.13, 1.215, 1.575)) @ Matrix.Rotation(math.radians(30), 4, "X")  # yan kapı
    box(-0.42, 0.42, -0.01, 0.022, -0.36, 0.36, "M_Boya", bevel=0.012, move=door, mirror=True)
    box(-0.34, 0.36, 1.02, 1.30, 0.70, 1.15, "M_Boya", bevel=0.015, move=Matrix.Translation((-2.13, 0, 0)), mirror=True)
    for x in (-1.0, -3.0, -3.55, -4.1):
        lathe([(0.08, 0), (0.08, 0.02), (0.05, 0.04), (0, 0.04)], (x, 1.215, 1.58), "M_BoyaKoyu", axis=(0, 1, 0.58), sides=16, mirror=True)
    for x in (-2.75, -3.75):
        box(x - 0.4, x + 0.4, 0.12, 0.82, 1.95, 1.985, "M_Boya", bevel=0.012, mirror=True)
    grille(-5.2, -4.45, -0.75, 0.75, 1.955, 7, height=0.03)
    for s in (1, -1):  # yandaki susturucular
        rod((-4.6, s * 1.30, 1.62), (-5.55, s * 1.30, 1.62), 0.105, "M_Celik", sides=18, bevel=0.01)
        rod((-5.55, s * 1.30, 1.62), (-5.8, s * 1.34, 1.74), 0.045, "M_Celik")
    pipe([(0.45, 1.30, 1.45), (0.3, 1.34, 1.52), (-0.6, 1.34, 1.52), (-0.75, 1.27, 1.52)], 0.012, "M_Boya", mirror=True)
    lathe([(0.24, -0.12), (0.24, 0.06), (0.21, 0.06), (0.21, -0.1), (0, -0.1)], (-6.10, 0, 0.98), "M_Boya", axis=(-1, 0, 0), sides=28)
    lights((0.92, 1.12, 1.38), (-6.02, 1.02, 1.42), r=0.075, signal=0.15)
    for y in (0.6, -0.6):
        hook(1.40, y, 1.05)
    antenna(-0.95, 0.85, 1.95, 2.4, "Root")


def m1126(t):
    paint(FOREST)
    wheels(t, t["tire_width"], lugs=22, rim=0.55)
    hull([(1.15, 0.72, 0.98), (0.62, 0.80, 0.56), (-5.3, 0.80, 0.52), (-5.58, 0.80, 0.80), (-5.58, 0.80, 1.25), (0.95, 0.80, 1.22)], "M_Boya", bevel=0.03)
    hull([(1.35, 1.02, 1.05), (1.22, 1.22, 1.14), (0.95, 1.30, 1.20), (0.95, 1.28, 1.12), (-5.6, 1.33, 1.20), (-5.6, 1.28, 1.12), (-0.55, 1.06, 1.88), (-0.75, 1.06, 1.94), (-5.55, 1.06, 1.94)], "M_Boya", bevel=0.018)
    arches(t, 0.98, 1.32, 1.17, 0.66)
    for row, (y, z) in enumerate(((1.235, 1.45), (1.115, 1.74))):  # vidalı seramik zırh karoları
        for i in range(9):
            x = -0.55 - row * 0.12 - i * 0.55
            if x < -5.25:
                continue
            box(-0.262, 0.262, -0.012, 0.022, -0.148, 0.148, "M_Boya", bevel=0.008, mirror=True, move=Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(20.5), 4, "X"))
            bolts([(x + a, y + 0.022 + b * 0.36, z - b) for a in (-0.2, 0.2) for b in (0.1, -0.1)], r=0.016, mirror=True)
    slope = Matrix.Translation((0.45, 0, 1.475)) @ Matrix.Rotation(math.radians(25.5), 4, "Y")
    box(-0.55, 0.52, -0.78, 0.78, 0.01, 0.04, "M_Boya", bevel=0.012, move=slope)
    grille(-0.55, 0.1, -0.70, 0.05, 0.05, 6, height=0.03, move=slope)
    hatch(-0.42, 0.62, 1.865, 0.28, tilt=12)
    for a in (-35, 0, 35):
        periscope(-0.05, 0.62 + a * 0.008, 1.72, a, 0.08)
    turret(-1.55, 1.95, (-1.40, 0, 2.42))
    lathe([(0.42, 0), (0.42, 0.06), (0.30, 0.09), (0.22, 0.24), (0, 0.24)], (-1.55, 0, 1.94), "M_BoyaKoyu", sides=32, bone="Turret")
    sheet([(-1.75, 2.18), (-1.3, 2.18), (-1.25, 2.52), (-1.5, 2.56), (-1.75, 2.4)], -0.20, -0.16, "y", "M_BoyaKoyu", bone="Turret", bevel=0.01)
    sheet([(-1.75, 2.18), (-1.3, 2.18), (-1.25, 2.52), (-1.5, 2.56), (-1.75, 2.4)], 0.16, 0.20, "y", "M_BoyaKoyu", bone="Turret", bevel=0.01)
    machine_gun(-1.32, 0, 2.42, bone="Gun")
    box(-1.55, -1.18, -0.50, -0.24, 2.28, 2.56, "M_BoyaKoyu", bone="Gun", bevel=0.02)
    box(-1.18, -1.165, -0.46, -0.28, 2.34, 2.50, "M_Periskop", bone="Gun")
    smoke(-1.55, 0.52, 2.12, 40, 4, 1, bone="Turret", r=0.036, step=0.085, mirror=True)
    hatch(-2.35, 0.58, 1.95, 0.29)
    for y in (0.5, -0.5):
        box(-4.75, -3.45, y - 0.42, y + 0.42, 1.94, 1.975, "M_Boya", bevel=0.012)
    box(-5.2, -4.95, -0.3, 0.3, 1.94, 2.1, "M_Boya", bevel=0.02)
    sheet([(-0.92, 0.72), (0.92, 0.72), (0.86, 1.86), (-0.86, 1.86)], -5.70, -5.58, "x", "M_Boya", bevel=0.02)  # rampa
    sheet([(0.1, 0.85), (0.72, 0.85), (0.72, 1.7), (0.1, 1.7)], -5.73, -5.69, "x", "M_Boya", bevel=0.012)
    jerrycan(-5.72, 1.10, 1.0)
    jerrycan(-5.72, -1.10, 1.0)
    rail([(-3.0, 1.24, 2.10), (-5.3, 1.24, 2.10)], 0.014, posts=0.18, mirror=True)
    box(-5.2, -3.1, 1.02, 1.22, 1.96, 2.12, "M_Branda", bevel=0.05, segments=3, mirror=True)
    box(-0.35, 0.35, -1.36, -1.26, 1.28, 1.5, "M_Celik", bevel=0.015, move=Matrix.Translation((0.3, 0, 0)))
    lights((1.10, 0.92, 1.28), (-5.62, 1.12, 1.62), r=0.07)
    for y in (0.55, -0.55):
        hook(1.22, y, 0.95)
    antenna(-5.2, 0.9, 1.94, 2.4, "Root")
    antenna(-5.2, -0.9, 1.94, 2.4, "Root")


def m1025(t):
    paint((0.17, 0.15, 0.095))
    wheels(t, t["tire_width"], rim=0.5, lugs=18, drop=0.35)
    for y in (0.36, -0.36):
        box(-3.95, 0.35, y - 0.05, y + 0.05, 0.56, 0.68, "M_MatSiyah", bevel=0.01)
    hull([(0.40, 0.62, 0.74), (0.42, 0.62, 1.00), (-0.98, 0.80, 1.13), (-0.98, 0.80, 0.70), (-0.25, 0.70, 0.62)], "M_Boya", bevel=0.03, segments=3)  # kaput
    for x0, x1, low in ((0.46, -0.52, 1.00), (-2.75, -4.0, 1.02)):  # çamurluklar
        a = t["axles"][0] if x0 > 0 else t["axles"][1]
        r = 0.56
        arc = [(a + r * math.cos(q), t["radius"] + r * math.sin(q)) for q in (math.radians(12 + 12 * k) for k in range(14))]
        top = 1.06 if x0 > 0 else 1.10
        shape = [(x0, top - 0.03), (x0, 0.72)] + [p for p in arc if x1 < p[0] < x0 and p[1] < top - 0.04] + [(x1, 0.72), (x1, top)]
        sheet(shape, 0.66, 1.05, "y", "M_Boya", bevel=0.012, mirror=True)
    points = [(-0.95, 1.02, 0.70), (-0.97, 1.02, 1.12), (-1.26, 0.86, 1.80), (-2.70, 0.86, 1.80), (-3.98, 0.96, 1.18), (-4.02, 1.0, 0.95), (-2.70, 1.02, 0.70)]
    cabin(points, [("yan", [(-1.30, 1.18), (-1.38, 1.64), (-1.90, 1.66), (-1.90, 1.18)]), ("yan", [(-2.06, 1.18), (-2.06, 1.66), (-2.66, 1.66), (-2.72, 1.18)]),
                   ("on", [(0.05, 1.19), (0.76, 1.19), (0.72, 1.68), (0.05, 1.68)], -1.45, -0.8)], wall=0.05, bevel=0.02)
    for x in (-1.24, -1.98, -2.78):  # kapı aralıkları ve kolları
        box(x - 0.006, x + 0.006, 0.99, 1.032, 0.74, 1.14, "M_MatSiyah", mirror=True)
    for x in (-1.82, -2.62):
        box(x - 0.06, x + 0.06, 1.02, 1.05, 1.02, 1.05, "M_MatSiyah", bevel=0.008, mirror=True)
    for y in (-0.42, 0.42):
        box(0.415, 0.43, y - 0.19, y + 0.19, 0.78, 0.96, "M_MatSiyah")
    for k in range(9):
        y = -0.36 + k * 0.09
        box(0.41, 0.44, y - 0.018, y + 0.018, 0.77, 0.97, "M_Boya", bevel=0.004)
    lights((0.45, 0.82, 0.88), (-4.02, 0.86, 0.92), r=0.07, signal=0.12)
    for x0, x1, z in ((0.40, 0.52, 0.62), (-4.12, -4.0, 0.62)):
        box(x0, x1, -0.92, 0.92, z - 0.08, z + 0.08, "M_Boya", bevel=0.015)
    for y in (0.55, -0.55):
        hook(0.50, y, 0.62)
    grille(-0.85, -0.25, -0.42, 0.42, 1.085, 6, height=0.02, move=Matrix.Translation((0, 0, 0.045)) @ Matrix.Rotation(math.radians(0), 4, "Y"))
    turret(-2.0, 1.81)
    lathe([(0.50, 0), (0.50, 0.05), (0.44, 0.06), (0.44, 0.02), (0, 0.02)], (-2.0, 0, 1.80), "M_BoyaKoyu", sides=36, bone="Turret")
    lathe([(0.40, 0.02), (0.40, 0.05), (0, 0.06)], (-2.0, 0, 1.80), "M_Boya", sides=32, bone="Turret")
    machine_gun(-1.45, 0, 2.14, shield=True)
    mirror_arm(-1.12, 0.94, 1.24, 0.22, 0.28, 0.17)
    box(-3.4, -1.0, -0.36, 0.36, 0.74, 1.02, "M_Boya", bevel=0.03)  # orta tünel
    sheet([(-1.02, 0.86), (-1.02, 1.12), (-1.26, 1.14), (-1.34, 1.02), (-1.24, 0.86)], -0.92, 0.92, "y", "M_Torpido", bevel=0.02)
    driver_place(t)
    rod((-3.9, 0.8, 1.2), (-3.9, 0.8, 1.42), 0.03, "M_Celik")
    jerrycan(-4.14, -0.55, 0.72)
    antenna(-3.5, 0.92, 1.35, 2.2, "Root")


def cougar(t):
    paint(SAND)
    wheels(t, t["tire_width"], rim=0.52, lugs=20)
    for y in (0.44, -0.44):
        box(-5.9, 0.95, y - 0.05, y + 0.05, 0.86, 1.02, "M_MatSiyah", bevel=0.01)
    hull([(-0.4, 0.02, 0.66), (-5.8, 0.02, 0.66), (-0.4, 0.72, 0.98), (-5.8, 0.72, 0.98), (-0.3, 1.14, 1.30), (-5.95, 1.14, 1.30)], "M_Boya", bevel=0.02)  # V taban
    hull([(1.0, 0.66, 1.02), (0.98, 0.66, 1.58), (0.88, 0.62, 1.68), (-0.35, 0.86, 1.84), (-0.35, 0.90, 1.05)], "M_Boya", bevel=0.035, segments=3)
    for i in range(8):
        box(0.985, 1.02, -0.5, 0.5, 1.12 + i * 0.062, 1.145 + i * 0.062, "M_MatSiyah", bevel=0.004)
    sheet([(0.82, 1.42), (0.55, 1.48), (-0.62, 1.48), (-0.72, 1.18), (-0.62, 1.18), (-0.46, 1.36), (0.46, 1.36), (0.72, 1.12), (0.82, 1.12)], 0.66, 1.30, "y", "M_Boya", bevel=0.012, mirror=True)
    points = [(-0.22, 1.18, 1.22), (-0.26, 1.18, 1.74), (-0.62, 1.04, 2.58), (-6.0, 1.04, 2.60), (-6.03, 1.20, 1.70), (-6.03, 1.20, 1.22)]
    sides = [[(-0.62, 1.78), (-0.82, 2.32), (-1.42, 2.32), (-1.42, 1.78)]] + [[(a, 1.88), (a, 2.26), (a - 0.44, 2.26), (a - 0.44, 1.88)] for a in (-1.95, -2.85, -3.75, -4.65)]
    cabin(points, [("yan", s) for s in sides] + [("on", [(0.07, 1.82), (0.94, 1.82), (0.88, 2.42), (0.07, 2.42)], -0.95, 0.2), ("on", [(0.0, 1.80), (0.30, 1.80), (0.30, 2.25), (0.0, 2.25)], -6.3, -5.8)], wall=0.08, glass=0.03, bevel=0.025)
    for s in sides:  # cam çerçevelerinin vidaları
        x0, x1 = max(p[0] for p in s), min(p[0] for p in s)
        z0, z1 = min(p[1] for p in s), max(p[1] for p in s)
        bolts([(x, 1.18 - (z - 1.72) * 0.165, z) for x in (x0 + 0.05, x1 - 0.05) for z in (z0 - 0.05, z1 + 0.05)], r=0.018, mirror=True)
    for x in (-0.55, -1.52):
        box(x - 0.008, x + 0.008, 1.10, 1.21, 1.3, 1.76, "M_MatSiyah", mirror=True)
    box(-1.40, -1.26, 1.19, 1.225, 1.60, 1.64, "M_MatSiyah", bevel=0.008, mirror=True)
    for z in (0.62, 0.92):  # basamaklar
        box(-1.35, -0.72, 1.0, 1.24, z, z + 0.03, "M_BoyaKoyu", bevel=0.008, mirror=True)
    for x in (-0.76, -1.31):
        box(x - 0.012, x + 0.012, 1.02, 1.05, 0.62, 1.25, "M_BoyaKoyu", mirror=True)
    bins(-1.65, -2.75, 0.95, 1.30, 0.86, 1.36, 2)
    sheet([(-0.55, 1.28), (0.55, 1.28), (0.55, 2.45), (-0.55, 2.45)], -6.06, -6.02, "x", "M_BoyaKoyu", bevel=0.015) if False else None
    for y in (0.58, -0.58):
        box(-6.06, -6.03, y - 0.02, y + 0.02, 1.26, 2.50, "M_BoyaKoyu", bevel=0.006)
    for i in range(3):
        box(-6.32 - i * 0.02, -6.05, -0.4, 0.4, 0.62 + i * 0.22, 0.65 + i * 0.22, "M_BoyaKoyu", bevel=0.008)
    turret(-2.1, 2.60)
    lathe([(0.55, 0), (0.55, 0.06), (0.48, 0.08), (0.48, 0.03), (0, 0.03)], (-2.1, 0, 2.59), "M_BoyaKoyu", sides=36, bone="Turret")
    for a in range(-60, 61, 40):  # nişancı kalkanı
        box(-0.012, 0.012, -0.2, 0.2, 0.0, 0.42, "M_Boya", bevel=0.006, bone="Turret", move=Matrix.Translation((-2.1 + 0.56 * math.cos(math.radians(a)), 0.56 * math.sin(math.radians(a)), 2.64)) @ Matrix.Rotation(math.radians(a), 4, "Z"))
    machine_gun(-1.5, 0, 2.96)
    for x in (-3.4, -4.6):
        for y in (0.48, -0.48):
            box(x - 0.36, x + 0.36, y - 0.33, y + 0.33, 2.595, 2.63, "M_Boya", bevel=0.012)
    box(-5.7, -5.15, -0.6, 0.6, 2.60, 2.86, "M_Boya", bevel=0.04)  # klima
    lathe([(0.07, 0), (0.07, 1.25), (0.055, 1.25), (0.055, 1.1), (0, 1.1)], (-0.48, -1.27, 1.5), "M_Celik")
    box(0.96, 1.12, -1.18, 1.18, 0.78, 1.02, "M_Boya", bevel=0.02)
    lights((1.02, 0.86, 1.28), (-6.05, 1.02, 1.42), r=0.08, signal=0.14)
    box(0.84, 0.96, 0.70, 1.12, 1.12, 1.44, "M_Boya", bevel=0.02, mirror=True)
    for y in (0.6, -0.6):
        hook(1.10, y, 0.88)
    mirror_arm(-0.20, 1.12, 1.85, 0.26, 0.42, 0.22)
    sheet([(-0.34, 1.32), (-0.34, 1.76), (-0.56, 1.80), (-0.66, 1.62), (-0.56, 1.32)], -1.02, 1.02, "y", "M_Torpido", bevel=0.02)
    driver_place(t)
    for a in (-2.2, -3.1, -4.0, -4.9):
        for s in (1, -1):
            seat(a, s * 0.82, 1.68)
    antenna(-5.7, 0.9, 2.6, 2.3, "Root")
    antenna(-5.7, -0.9, 2.6, 2.3, "Root")


def fmtv_chassis(t, armoured=False):
    wheels(t, t["tire_width"], rim=0.52, lugs=20)
    tail = t["tail"]
    for y in (0.42, -0.42):
        box(tail + 0.05, 0.95, y - 0.045, y + 0.045, 0.86, 1.08, "M_BoyaKoyu", bevel=0.01)
    for x in (-1.2, -2.6, -4.6, tail + 0.2):
        box(x - 0.05, x + 0.05, -0.42, 0.42, 0.90, 1.04, "M_BoyaKoyu", bevel=0.01)
    box(-0.6, 0.55, -0.36, 0.36, 0.80, 1.20, "M_MatSiyah", bevel=0.04)  # motor
    rod((-0.6, 0, 0.88), (-3.8, 0, 0.66), 0.045, "M_Celik")
    rod((-1.35, 0.95, 0.86), (-2.35, 0.95, 0.86), 0.27, "M_Boya", sides=28, bevel=0.02)  # yakıt deposu
    for x in (-1.6, -2.1):
        lathe([(0.28, -0.02), (0.28, 0.02)], (x, 0.95, 0.86), "M_BoyaKoyu", axis=(1, 0, 0), sides=28)
    bins(-1.35, -2.35, -1.16, -0.68, 0.68, 1.10, 2, mirror=False)
    box(1.12, 1.27, -1.16, 1.16, 0.66, 0.92, "M_Boya", bevel=0.025)
    for y in (0.62, -0.62):
        hook(1.26, y, 0.72)
    wall, low = (0.07, 0.94)
    points = [(1.20, 1.14, low), (1.22, 1.14, 1.58), (0.82, 1.06, 2.70), (0.72, 1.06, 2.76), (-0.80, 1.06, 2.76), (-0.84, 1.14, low)]
    if armoured:
        points = [(1.18, 1.14, low), (1.24, 1.16, 1.62), (0.80, 1.02, 2.72), (0.70, 1.02, 2.76), (-0.86, 1.02, 2.76), (-0.92, 1.16, 1.62), (-0.90, 1.14, low)]
        windows = [("yan", [(0.76, 1.80), (0.50, 2.40), (-0.02, 2.40), (-0.02, 1.80)]), ("on", [(0.08, 1.84), (0.94, 1.84), (0.84, 2.46), (0.08, 2.46)], 0.3, 1.6)]
    else:
        windows = [("yan", [(0.92, 1.68), (0.62, 2.50), (-0.18, 2.50), (-0.18, 1.68)]), ("on", [(0.04, 1.74), (1.02, 1.74), (0.94, 2.56), (0.04, 2.56)], 0.3, 1.6)]
    cabin(points, windows, wall=wall, glass=0.025, bevel=0.035)
    for x in (0.98, -0.22):  # kapı aralığı
        box(x - 0.006, x + 0.006, 1.10, 1.155, 1.1, 1.66, "M_MatSiyah", mirror=True)
    box(-0.14, 0.0, 1.14, 1.18, 1.46, 1.50, "M_MatSiyah", bevel=0.008, mirror=True)
    arc = [(0.70 * math.cos(q), t["radius"] + 0.70 * math.sin(q)) for q in (math.radians(12 + 12 * k) for k in range(14))]
    sheet(arc + [(x * 0.96, z - 0.02) for x, z in reversed(arc)], 0.80, 1.20, "y", "M_MatSiyah", mirror=True)
    for i in range(6):
        box(1.21, 1.235, -0.55, 0.55, 1.06 + i * 0.065, 1.085 + i * 0.065, "M_MatSiyah", bevel=0.004)
    lights((1.25, 0.88, 1.20), (tail - 0.01, 0.95, 0.88), r=0.085, signal=0.16)
    mirror_arm(0.92, 1.10, 1.95, 0.26, 0.44, 0.22)
    for z in (0.60, 0.88):
        box(0.98, 1.18, 0.95, 1.20, z, z + 0.03, "M_BoyaKoyu", mirror=True) if False else box(-0.62, -0.28, 1.0, 1.2, z, z + 0.03, "M_BoyaKoyu", bevel=0.008, mirror=True)
    sheet([(1.10, 1.02), (1.10, 1.62), (0.86, 1.68), (0.72, 1.50), (0.80, 1.02)], -1.02, 1.02, "y", "M_Torpido", bevel=0.02)
    box(-0.55, 0.62, -0.26, 0.26, 1.02, 1.26, "M_Torpido", bevel=0.03)
    driver_place(t)
    lathe([(0.075, 0), (0.075, 1.5), (0.06, 1.5), (0.06, 1.3), (0, 1.3)], (-1.02, -0.98, 1.25), "M_Celik")
    box(-1.18, -0.92, 0.72, 1.12, 1.35, 2.35, "M_Boya", bevel=0.03)  # hava süzgeci
    for y in (0.55, 0.28, 0.0, -0.28, -0.55):
        lamp(0.70, y, 2.80, "M_BeyazLamba", (0.03, 0.05, 0.015)) if False else None


def m1083(t):
    paint(FOREST)
    fmtv_chassis(t)
    tail = t["tail"]
    tyre(-1.45, 0.28, 1.72, 0.55, 0.36, "Root", 0.52, 20, mirror=False)  # yedek lastik
    pipe([(-1.35, -0.55, 1.1), (-1.35, -0.55, 2.55), (-1.55, -0.1, 2.62), (-1.55, 0.45, 2.55)], 0.045, "M_Boya", sides=12)
    box(tail, -1.92, -1.19, 1.19, 1.20, 1.30, "M_Boya", bevel=0.012)
    for x in [-2.1 - 0.62 * k for k in range(7)]:
        box(x - 0.04, x + 0.04, -1.12, 1.12, 1.08, 1.20, "M_BoyaKoyu", bevel=0.01)
    for i in range(3):  # yan kapaklar
        a = -1.94 - i * 1.355
        box(a - 1.34, a, 1.17, 1.20, 1.30, 1.84, "M_Boya", bevel=0.008, mirror=True)
        for k in range(4):
            box(a - 0.18 - k * 0.33 - 0.03, a - 0.18 - k * 0.33 + 0.03, 1.20, 1.225, 1.32, 1.82, "M_Boya", bevel=0.008, mirror=True)
    for x in (tail, -1.95):
        box(x, x + 0.03, -1.18, 1.18, 1.30, 1.84, "M_Boya", bevel=0.008)
    line = [(1.16, 1.80), (1.16, 2.50), (1.08, 2.68), (0.90, 2.78), (0.45, 2.82), (-0.45, 2.82), (-0.90, 2.78), (-1.08, 2.68), (-1.16, 2.50), (-1.16, 1.80)]
    bm = bmesh.new()  # gergin branda: yaylar arasında hafif çöker
    count = 24
    rings = []
    for k in range(count + 1):
        x = -1.95 + (tail + 1.98) * k / count
        dip = 0.022 * (1 - math.cos(2 * math.pi * k / 4)) / 2
        rings.append([bm.verts.new((x, y * (1 - dip), z - dip * (2.0 if abs(y) < 1 else 0.4))) for y, z in line])
    for a, b in zip(rings, rings[1:]):
        for i in range(len(line) - 1):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    add(bm, "M_Branda", bevel=0.02, angle=28)
    for k in range(5):
        x = -2.1 + (tail + 2.25) * k / 4
        pipe([(x, 1.175, 1.35), (x, 1.175, 1.84)], 0.018, "M_Celik", mirror=True)
    for k in range(9):
        x = -2.05 + (tail + 2.15) * k / 8
        pipe([(x, 1.175, 1.88), (x, 1.205, 1.70)], 0.007, "M_Celik", mirror=True)
    box(tail + 0.05, tail + 0.12, -1.0, 1.0, 0.62, 0.78, "M_Boya", bevel=0.015)
    antenna(-0.6, 0.95, 2.76, 1.8, "Root")


def m142(t):
    paint(SAND)
    fmtv_chassis(t, armoured=True)
    tail = t["tail"]
    box(tail, -1.45, -1.12, 1.12, 1.10, 1.26, "M_Boya", bevel=0.02)
    bins(-1.5, -2.5, 0.78, 1.18, 1.28, 1.62, 1)
    turret(-4.35, 1.28, (-5.15, 0, 1.62))
    lathe([(0.80, 0), (0.80, 0.14), (0.72, 0.18), (0, 0.18)], (-4.35, 0, 1.26), "M_BoyaKoyu", sides=40, bone="Turret")
    hull([(-3.35, 0.62, 1.42), (-5.55, 0.62, 1.42), (-3.35, 0.62, 1.58), (-5.45, 0.62, 1.78)], "M_Boya", bone="Turret", bevel=0.03)
    x0, x1, half, low, high = -1.55, -5.62, 0.98, 1.72, 3.05  # fırlatıcı kafesi ve içindeki altılı füze kutusu
    box(x1, x0, -half, half, high - 0.10, high + 0.08, "M_Boya", bone="Gun", bevel=0.025)
    box(x1, x0, -half, half, low - 0.12, low, "M_Boya", bone="Gun", bevel=0.02)
    for s in (1, -1):
        box(x1, x0, s * half - 0.03, s * half + 0.03, low - 0.1, high, "M_Boya", bone="Gun", bevel=0.012)
        for k in range(6):
            x = x0 - 0.2 - k * 0.74
            box(x - 0.05, x + 0.05, s * half - 0.06, s * half + 0.06, low - 0.1, high + 0.04, "M_Boya", bone="Gun", bevel=0.015)
        box(-4.4, -1.9, s * half - 0.05, s * half + 0.055, 2.22, 2.40, "M_Boya", bone="Gun", bevel=0.015)
        rod((-4.95, s * 0.5, 1.55), (-3.4, s * 0.5, 1.68), 0.07, "M_Celik", bone="Turret")
    box(x1 + 0.03, x0 - 0.03, -half + 0.06, half - 0.06, low + 0.02, high - 0.12, "M_MatSiyah", bone="Gun")
    for row in range(2):
        for col in range(3):
            y, z = (col - 1) * 0.58, low + 0.36 + row * 0.58
            for x, axis in ((x0 - 0.03, (1, 0, 0)), (x1 + 0.03, (-1, 0, 0))):
                lathe([(0.245, 0), (0.245, 0.035), (0.215, 0.035), (0.215, 0.012), (0, 0.03)], (x, y, z), "M_BoyaKoyu", axis=axis, sides=28, bone="Gun")
            for sx in (x0 - 0.02, x1 + 0.02):
                box(sx - 0.012, sx + 0.012, y - 0.285, y + 0.285, z - 0.285, z + 0.285, "M_Boya", bone="Gun", bevel=0.01)
    for s in (1, -1):  # yükleme kolu
        box(-2.6, -1.75, s * 0.35 - 0.05, s * 0.35 + 0.05, high + 0.08, high + 0.14, "M_BoyaKoyu", bone="Gun", bevel=0.01)
    box(tail - 0.02, tail + 0.12, -1.1, 1.1, 0.70, 1.08, "M_Boya", bevel=0.02)
    antenna(-0.7, 0.92, 2.76, 1.8, "Root")
    antenna(-0.7, -0.92, 2.76, 1.8, "Root")


NAMES = {"m1a2": "M1A2_01", "leopard2a4": "Leopard2A4_01", "m60t": "M60T_01", "t72": "T72_01", "t90m": "T90M_01", "m113": "M113_01", "m2a2": "M2A2_01", "bmp2": "BMP2_01", "t155": "T155_01",
         "btr80": "BTR80_01", "m1126": "M1126_01", "m1025": "M1025_01", "cougar": "Cougar_01", "m1083": "M1083_01", "m142": "M142_01"}

if __name__ == "__main__":
    out, *chosen = sys.argv[sys.argv.index("--") + 1:]
    digest = hashlib.md5(b"".join(open(p, "rb").read() for p in (os.path.abspath(__file__), bicim.__file__, kara_turleri.__file__))).hexdigest()
    for key in chosen or NAMES:
        folder = os.path.join(out, NAMES[key])
        stamp = os.path.join(folder, "ozet.txt")
        if os.path.isfile(stamp) and open(stamp).read() == digest:
            print(f"URETILDI {NAMES[key]}: değişmedi")
            continue
        bicim.start()
        step = globals()[key](DATA[key])
        triangles, looks, joints = bicim.save(NAMES[key], folder)
        if step:
            with open(os.path.join(folder, "palet.txt"), "w") as f:
                f.write(f"{step:.6f}")
        with open(stamp, "w") as f:
            f.write(digest)
        print(f"URETILDI {NAMES[key]}: {triangles} üçgen, {looks} malzeme, {joints} kemik" + (f", bakla {step * 1000:.1f} mm" if step else ""))
