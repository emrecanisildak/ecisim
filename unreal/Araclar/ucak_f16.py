# F-16C'nin dışı. Boy (15,1 m), açıklık (9,45 m; füzelerle 9,96), yükseklik (5,1 m), dingil (4,0 m) ve iz (2,37 m) yayımlanan değerlerdir.
# Gövde hatları ve panel çizgileri (ucak_f16.json) Commons'taki CC0 üç görünüş çiziminden okundu; hata ~4 cm. Yuvaların içi, takımın
# küçük parçaları, yazılar ve kuyruk numarası göz kararıdır. Kokpitin yeri (kapağın arka çerçevesi x=2,03) gerçekle aynıdır.
import json

import ucak_ortak
from ucak_ortak import *  # noqa: F401,F403

HERE = os.path.dirname(os.path.abspath(__file__))
MID, DARK, LIGHT = (0.232, 0.247, 0.252), (0.092, 0.104, 0.115), (0.335, 0.355, 0.362)  # FS 36270, 36118, 36375
OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_01/Savas_01.blend"
WING_Z, ROOT, TIP = 1.80, (0.08, -3.71, 1.35), (-2.55, -3.71, 4.62)   # ön kenar, arka kenar, y
SLAT, FLAP = ((-0.52, 1.35), (-2.81, 4.62)), ((-2.80, 1.05), (-3.25, 3.62))
JET, HINGE_R, EXIT_R, PETAL = (-6.62, 0, 1.78), 0.53, 0.425, 0.78
FAN = (-0.45, 0, 1.52)


def lead(y):
    return lerp(ROOT[0], TIP[0], (y - ROOT[2]) / (TIP[2] - ROOT[2]))


def on(line, y):
    (x0, y0), (x1, y1) = line
    return lerp(x0, x1, (y - y0) / (y1 - y0))


def wing_ratio(y):
    return lerp(0.040, 0.041, (y - ROOT[2]) / (TIP[2] - ROOT[2]))


def wing_half(x, y=1.35):
    chord = lead(y) + 3.71
    return float(thickness((lead(y) - x) / chord)) * wing_ratio(y) * chord


# --- Gövde kesitleri: (y, z, köşe yarıçapı), alttan üste 11 nokta. 6. ve 7. noktalar yanaktaki keskin kenar, geride kanadın dibidir ---
def oval(x, low, high, w, middle):
    out = [(0, low, 0.3)]
    for deg in (-64, -40, -20, -7, -1, 1, 14, 36, 62):
        a = math.radians(deg)
        c, s = math.cos(a) ** 0.93, math.sin(a)
        out.append((1.02 * w * c, middle + 1.03 * s * (high - middle if s > 0 else middle - low), 0.3))
    return (x, *out, (0, high, 0.3))


def row(x, belly, p1, p2, p3, p4, edge, p7, p8, p9, top, e=0.003):
    y, low, high = edge
    return (x, (0, belly, 0.3), (*p1, 0.22), (*p2, 0.20), (*p3, 0.05), (*p4, 0.20), (y, low, e), (y, high, e), (*p7, 0.16), (*p8, 0.16), (*p9, 0.20), (0, top, 0.3))


def body_rows():
    rows = [oval(*r) for r in ((6.74, 1.480, 1.550, .030, 1.515), (6.60, 1.455, 1.610, .075, 1.53), (6.38, 1.42, 1.70, .165, 1.56), (6.13, 1.39, 1.80, .262, 1.60), (5.85, 1.362, 1.90, .345, 1.63), (5.47, 1.35, 2.02, .432, 1.68),
                               (5.01, 1.36, 2.15, .490, 1.75), (4.76, 1.37, 2.20, .515, 1.76), (4.48, 1.385, 2.255, .550, 1.765))]
    rows += [
        row(4.22, 1.400, (.30, 1.42), (.49, 1.53), (.565, 1.655), (.59, 1.70), (.622, 1.730, 1.736), (.590, 1.81), (.535, 1.97), (.36, 2.13), 2.250),
        row(3.68, 1.450, (.33, 1.46), (.52, 1.55), (.605, 1.66), (.64, 1.70), (.700, 1.730, 1.736), (.640, 1.81), (.580, 1.99), (.435, 2.175), 2.215),
        row(3.30, 1.470, (.35, 1.475), (.53, 1.56), (.625, 1.66), (.67, 1.70), (.740, 1.730, 1.736), (.675, 1.81), (.605, 2.02), (.470, 2.200), 2.235),
        row(2.60, 1.505, (.36, 1.51), (.55, 1.58), (.66, 1.665), (.72, 1.70), (.800, 1.730, 1.736), (.705, 1.82), (.615, 2.05), (.470, 2.245), 2.285),
        row(2.06, 1.545, (.36, 1.55), (.55, 1.59), (.70, 1.665), (.79, 1.70), (.895, 1.731, 1.737), (.765, 1.83), (.630, 2.08), (.415, 2.350), 2.400),
        row(1.80, 1.565, (.36, 1.57), (.56, 1.60), (.72, 1.665), (.84, 1.70), (.960, 1.731, 1.738), (.820, 1.84), (.645, 2.09), (.375, 2.425), 2.525),
        row(1.55, 1.585, (.36, 1.59), (.565, 1.61), (.74, 1.663), (.885, 1.70), (1.030, 1.731, 1.738), (.870, 1.845), (.652, 2.09), (.352, 2.445), 2.575),
        row(1.30, 1.600, (.36, 1.605), (.57, 1.62), (.76, 1.66), (.93, 1.70), (1.105, 1.731, 1.739), (.920, 1.85), (.660, 2.09), (.340, 2.450), 2.605),
        row(0.862, 1.600, (.36, 1.605), (.57, 1.62), (.76, 1.66), (.98, 1.70), (1.235, 1.732, 1.741), (1.00, 1.855), (.680, 2.08), (.345, 2.450), 2.650),
        row(0.845, 0.815, (.42, .835), (.715, 1.09), (.748, 1.47), (1.02, 1.685), (1.237, 1.732, 1.741), (1.00, 1.855), (.680, 2.08), (.345, 2.450), 2.650),
        row(0.42, 0.830, (.43, .85), (.722, 1.10), (.750, 1.47), (1.05, 1.69), (1.330, 1.752, 1.766), (1.06, 1.87), (.700, 2.08), (.360, 2.435), 2.625),
        row(0.085, 0.838, (.43, .86), (.727, 1.105), (.750, 1.475), (1.07, 1.69), (1.350, 1.796, 1.804), (1.09, 1.885), (.740, 2.07), (.400, 2.405), 2.580)]
    keys = {  # kanadın dibi: kenar kalınlığı kanat kesitinden gelir
        -0.5: (0.860, (.44, .885), (.730, 1.115), (.752, 1.47), (1.05, 1.67), (1.12, 1.905), (.800, 2.04), (.46, 2.365), 2.535), -1.2: (0.890, (.44, .91), (.730, 1.135), (.755, 1.465), (1.05, 1.66), (1.14, 1.925), (.860, 2.03), (.50, 2.375), 2.52),
        -2.1: (0.910, (.43, .93), (.720, 1.15), (.755, 1.465), (1.02, 1.66), (1.14, 1.93), (.860, 2.03), (.51, 2.385), 2.52), -2.785: (0.925, (.42, .945), (.710, 1.17), (.750, 1.47), (.96, 1.715), (1.03, 1.882), (.845, 2.01), (.51, 2.385), 2.52)}
    xs = sorted(keys)
    for x in (-0.02, -0.18, -0.5, -0.85, -1.2, -1.65, -2.1, -2.45, -2.785):
        if x > xs[-1]:
            t = (0.085 - x) / (0.085 + 0.5)
            a = (0.838, (.43, .86), (.727, 1.105), (.750, 1.475), (1.07, 1.69), (1.09, 1.885), (.740, 2.07), (.400, 2.405), 2.580)
            b = keys[xs[-1]]
        else:
            i = max(k for k in range(len(xs)) if xs[k] <= x)
            a, b = keys[xs[i]], keys[xs[min(i + 1, len(xs) - 1)]]
            t = 0 if a is b else (x - xs[i]) / (xs[min(i + 1, len(xs) - 1)] - xs[i])
        v = [lerp(p, q, t) if not hasattr(p, "__len__") else tuple(lerp(c, d, t) for c, d in zip(p, q)) for p, q in zip(a, b)]
        h = wing_half(x)
        rows.append(row(x, v[0], v[1], v[2], v[3], v[4], (1.35, WING_Z - h, WING_Z + h), v[5], v[6], v[7], v[8]))
    h = wing_half(-2.8)
    rows += [
        row(-2.80, 0.925, (.42, .945), (.710, 1.17), (.750, 1.47), (.93, 1.70), (1.05, WING_Z - h, WING_Z + h), (1.00, 1.89), (.845, 2.01), (.51, 2.385), 2.52, 0.012),
        row(-3.70, 0.955, (.40, .98), (.680, 1.21), (.740, 1.50), (.90, 1.665), (1.05, 1.715, 1.895), (.955, 1.955), (.820, 2.04), (.50, 2.39), 2.52, 0.03),
        row(-4.90, 1.000, (.38, 1.04), (.630, 1.30), (.690, 1.55), (.88, 1.665), (1.05, 1.710, 1.870), (.930, 1.92), (.710, 2.05), (.44, 2.37), 2.515, 0.03),
        row(-5.45, 1.055, (.37, 1.10), (.605, 1.37), (.665, 1.59), (.76, 1.675), (1.05, 1.710, 1.850), (.80, 1.885), (.665, 2.02), (.415, 2.355), 2.485, 0.03),
        row(-5.89, 1.112, (.355, 1.16), (.575, 1.42), (.618, 1.62), (.665, 1.690), (1.05, 1.712, 1.835), (.665, 1.852), (.602, 1.99), (.385, 2.33), 2.447, 0.03),
        row(-5.90, 1.130, (.345, 1.18), (.560, 1.43), (.600, 1.62), (.660, 1.690), (1.04, 1.730, 1.815), (.660, 1.850), (.590, 1.98), (.375, 2.31), 2.430, 0.02),
        row(-6.60, 1.260, (.30, 1.31), (.48, 1.49), (.525, 1.66), (.555, 1.735), (.95, 1.762, 1.782), (.555, 1.808), (.515, 1.93), (.32, 2.20), 2.300, 0.008)]
    return rows


CANOPY = [  # x, alt, üst, yarı en, en geniş yer, üst, alt köşelilik
    (4.44, 2.10, 2.262, .012, 2.18, 2, 2), (4.36, 2.05, 2.325, .155, 2.22, 2.0, 2.4), (4.24, 2.0, 2.405, .245, 2.27, 2.0, 2.8), (4.07, 1.95, 2.53, .325, 2.33, 2.0, 3), (3.83, 1.9, 2.665, .388, 2.39, 2.0, 3.4), (3.57, 1.9, 2.79, .428, 2.44, 2.0, 3.6), (3.26, 1.9, 2.895, .442, 2.48, 2.0, 3.8),
    (2.97, 1.9, 2.945, .432, 2.52, 2.0, 4), (2.76, 1.9, 2.960, .412, 2.55, 2.0, 4), (2.35, 1.9, 2.940, .352, 2.58, 2.0, 4), (2.03, 1.95, 2.900, .298, 2.60, 2.0, 4), (1.56, 2.1, 2.810, .200, 2.60, 2.0, 4), (1.25, 2.2, 2.745, .128, 2.60, 2.1, 4), (0.92, 2.3, 2.655, .035, 2.58, 2.2, 3)]
RAIL = [(4.44, 2.14), (4.26, 2.143), (3.68, 2.185), (3.30, 2.212), (2.60, 2.263), (2.06, 2.302), (1.84, 2.32)]                              # kapağın gövdeye oturduğu çizgi
GLASS = [(4.31, 2.350), (4.27, 2.32), (4.19, 2.292), (3.99, 2.272), (3.81, 2.272), (3.53, 2.283), (3.21, 2.322), (2.67, 2.400), (2.19, 2.502)]  # camın alt kenarı


def canopy(body):
    shell = Shell(CANOPY, 72, 0.05)
    outer = lambda q: shell.mesh(q)
    edge = [(p.x, p.y) for p in kabuk.curve([(x, z, 0) for x, z in GLASS], 4)]
    glass = edge + [(2.065, 2.80), (2.04, 3.2), (4.9, 3.2), (4.9, 2.36)]
    aft = rounded([(2.105, 2.545), (1.12, 2.668), (1.06, 2.80), (1.95, 3.2), (1.965, 2.90)], [.02, .03, .02, .01, .01])
    for o in (glass, aft):
        dress(kabuk.pane(outer(0.004), outer(0.014), [prism("yan", o, -1, 1)]), "M_KanopiCam", "Canopy" if o is glass else "Root")
    # Çerçeve: camın çevresindeki boyalı etek ve arka kasnak
    skirt = [(x, z) for x, z in RAIL[:6]] + [(2.035, 2.31), (2.035, 3.2), (4.9, 3.2), (4.9, 2.14)]
    frame = add(outer(0.0), None)
    boolean(frame, add(outer(0.032), None))
    boolean(frame, add(prism("yan", skirt, -1, 1), None), "INTERSECT")
    boolean(frame, add(prism("yan", [(GLASS[0][0] + .6, GLASS[0][1] + .02)] + edge[:-1] + [(2.205, 2.507), (2.09, 2.80), (2.075, 3.3), (4.9, 3.3)], -1, 1), None))
    dress(frame, "M_Boya", "Canopy")
    back = add(outer(0.0), None)   # sabit arka kaporta
    boolean(back, add(prism("yan", [(2.028, 2.30), (2.028, 3.3), (0.80, 3.3), (0.80, 2.45), (1.80, 2.44)], -1, 1), None), "INTERSECT")
    boolean(back, add(outer(0.03), None))
    boolean(back, add(prism("yan", aft, -1, 1), None))
    dress(back, "M_Boya")
    tree = shell.skin()
    for o in (edge[1:-1] + [(2.20, 2.507)],):  # camın fitili
        for s in (1, -1):
            line = drape(tree, "yan", o, s, 0.0015, closed=False)
            if len(line) > 5:
                bead(line, 0.006, "M_Fitil", sides=5, bone="Canopy")
    rings = [(2.055, 2.90, 2.31), (2.00, 2.90, 2.55)]
    for x, top, low in rings:  # kasnağın iç pervazı
        section = [Vector((x, y, z)) for y, z in shell.section(x, 0.034) if z > low]
        section.sort(key=lambda p: math.atan2(p.y, p.z - 2.4))
        if len(section) > 5:
            bead(section, 0.016, "M_CamKenar", bone="Canopy" if x > 2.03 else "Root")
    for s in (1, -1):  # kapağın iç rayı ve kilit kancaları
        line = [Vector((x, s * (np.interp(x, [r[0] for r in CANOPY][::-1], [r[3] for r in CANOPY][::-1]) - 0.035), z + 0.035)) for x, z in RAIL[1:6]]
        bead(kabuk.curve(line, 4), 0.017, "M_CamKenar", bone="Canopy")
    return shell


INTAKE = [  # hava alığının dış kesiti: 7 nokta, alttan üste; arkadaki satır gövdenin 0,845'teki kesitiyle aynı köşelerdedir
    (2.60, (0, .845, .3), (.40, .865, .26), (.672, 1.085, .24), (.738, 1.35, .10), (.690, 1.478, .07), (.42, 1.455, .2), (0, 1.375, .3)),
    (2.30, (0, .815, .3), (.41, .835, .25), (.700, 1.070, .23), (.749, 1.38, .10), (.700, 1.517, .07), (.42, 1.490, .2), (0, 1.420, .3)),
    (1.85, (0, .808, .3), (.42, .826, .24), (.712, 1.075, .22), (.750, 1.42, .08), (.712, 1.560, .07), (.42, 1.540, .2), (0, 1.480, .3)),
    (1.40, (0, .806, .3), (.42, .826, .23), (.714, 1.082, .21), (.750, 1.45, .06), (.735, 1.625, .06), (.42, 1.62, .2), (0, 1.56, .3)),
    (1.05, (0, .810, .3), (.42, .830, .22), (.715, 1.088, .20), (.748, 1.47, .05), (.748, 1.69, .04), (.42, 1.68, .2), (0, 1.62, .3)),
    (0.845, (0, .815, .3), (.42, .835, .22), (.715, 1.09, .20), (.748, 1.47, .05), (.748, 1.70, .04), (.42, 1.69, .2), (0, 1.63, .3)),
    (0.80, (0, .830, .3), (.41, .850, .22), (.700, 1.10, .20), (.733, 1.47, .05), (.733, 1.69, .04), (.42, 1.68, .2), (0, 1.62, .3))]


def duct_rows():
    def circle_row(x, r, z):
        return (x, *[(r * math.sin(a) * 1.035, z - r * math.cos(a) * 1.035, 0.3) for a in (math.pi * k / 6 for k in range(7))])
    return [
        (2.60, (0, .900, .3), (.36, .918, .26), (.612, 1.11, .22), (.680, 1.33, .09), (.640, 1.428, .06), (.38, 1.405, .2), (0, 1.325, .3)),
        (2.32, (0, .995, .3), (.34, 1.00, .26), (.575, 1.15, .22), (.650, 1.34, .10), (.605, 1.445, .08), (.36, 1.435, .2), (0, 1.375, .3)),
        (2.05, (0, 1.055, .3), (.32, 1.06, .26), (.545, 1.19, .22), (.615, 1.36, .12), (.57, 1.475, .10), (.34, 1.48, .22), (0, 1.445, .3)),
        (1.70, (0, 1.085, .3), (.30, 1.09, .28), (.505, 1.225, .22), (.560, 1.385, .16), (.51, 1.525, .16), (.31, 1.575, .25), (0, 1.565, .3)),
        (0.90, (0, 1.105, .3), (.24, 1.14, .3), (.415, 1.29, .3), (.478, 1.48, .3), (.415, 1.69, .3), (.24, 1.83, .3), (0, 1.88, .3)),
        circle_row(0.20, 0.445, FAN[2]), circle_row(FAN[0] - 0.02, 0.450, FAN[2])]


WELL = [(.085, .5), (.085, 1.26), (.33, 1.52), (.60, 1.50), (.70, 1.415), (.86, 1.375), (1.3, 1.30), (1.3, .5)]   # ana yuvanın kesiti (y, z)
WELL_X, NOSE_X = (-0.42, -2.10), (2.09, 0.62)


def fuselage():
    body = Loft(body_rows(), 0.07, fill=2, arc=4)
    sill = Shell(CANOPY, 40, 0.1)
    half = lambda x: float(np.interp(x, [r[0] for r in CANOPY][::-1], [r[3] for r in CANOPY][::-1])) - 0.045
    xs = (4.24, 4.07, 3.83, 3.57, 3.26, 2.97, 2.6, 2.3, 2.09)
    hole = [(x, half(x)) for x in xs] + [(x, -half(x)) for x in xs[::-1]]
    cabin = Loft([(r[0], *r[1:5], (r[8][0] - .015, 1.70, .1), (r[8][0] - .008, 1.76, .1), *r[8:]) for r in body_rows() if 1.2 < r[0] < 5.2], 0.07, fill=2, arc=4)
    shell, skin = cockpit_shell(body, cabin, hole, 1.96, 4.56)
    # Ana iniş takımı yuvaları ve kapakları
    tools = both("on", WELL, WELL_X[1], WELL_X[0])
    cut_wells(shell, tools)
    doors, belly = [], Loft(body_rows(), 0.05, fill=4, arc=4)
    for s, side in ((1, "L"), (-1, "R")):
        door = Door("MainDoor_" + side, (-1.26, s * .748, 1.40), (1, 0, 0), s * math.radians(86))
        outline = [(s * y, z) for y, z in ((.092, .5), (.092, 1.0), (.55, 1.25), (.70, 1.398), (.9, 1.398), (1.3, .9), (1.3, .5))]
        tool = prism("on", outline[::s], WELL_X[1] + .007, WELL_X[0] - .007)
        door.cut(belly.mesh(0.0, WELL_X[1] - .03, WELL_X[0] + .03), belly.mesh(0.022, WELL_X[1] - .06, WELL_X[0] + .06), tool)
        first = len(parts)
        for x in (-0.62, -1.05, -1.48, -1.90):  # kapağın iç kirişleri
            rib = [Vector((x, s * y, z)) for y, z in belly.section(x, 0.034) if .13 < y < .72 and z < 1.37]
            if len(rib) > 3:
                bead(rib, 0.013, "M_YuvaBeyaz", bone=door.bone)
        for x in (-0.55, -1.26, -1.97):  # menteşe kolları
            pipe([(x, s * .725, 1.36), (x, s * .70, 1.43), (x, s * .62, 1.46)], 0.016, "M_InisTakimi", bone=door.bone)
        door.own(first)
        doors.append(door)
    # Yuvanın içi: kirişler, borular, tesisat
    for s in (1, -1):
        for x in (-0.70, -1.15, -1.60):
            pipe([(x, s * .10, .95), (x, s * .10, 1.24), (x, s * .33, 1.50), (x, s * .60, 1.485)], 0.020, "M_YuvaBeyaz", sides=5)
        for k, (y, z, r) in enumerate(((.135, 1.20, .011), (.165, 1.24, .008), (.20, 1.285, .013), (.40, 1.485, .010), (.47, 1.482, .007), (.52, 1.478, .012))):
            pipe([(-0.45, s * y, z), (-1.0, s * (y + .01), z + .004), (-1.35, s * (y - .008), z), (-2.07, s * y, z)], r, ("M_Celik", "M_Hortum", "M_InisTakimi")[k % 3], sides=6)
        box(-1.40, -1.18, s * .52 - .05, s * .52 + .05, 1.39, 1.47, "M_BoyaKoyu", bevel=.008)
        lathe([(.05, -.13), (.05, .13), (.03, .16), (0, .16)], (-1.80, s * .24, 1.36), "M_Celik", axis=(1, 0, 0), sides=18)
    # Hava alığı: kaporta, kanal, fan; burun takımının yuvası kanalın altındadır
    def lean(y, z):
        return 0.27 * float(smooth(1.24, 1.44, z))
    cowl = intake(Loft(INTAKE, 0.07, fill=3), Loft(duct_rows(), 0.07, fill=3), lean)
    slot = rounded([(NOSE_X[1], -.155), (NOSE_X[0], -.155), (NOSE_X[0], .155), (NOSE_X[1], .155)], .03)
    cut_wells(cowl, [prism("ust", slot, .5, 1.030)])
    parts.append((cowl, "Root"))
    fan(FAN, 0.445)
    trunk = Loft(INTAKE, 0.05, fill=6)
    door = Door("NoseDoor_R", (1.37, -.172, .845), (1, 0, 0), -math.radians(88))
    door.cut(trunk.mesh(0.0, NOSE_X[1] - .1, NOSE_X[0] + .1), trunk.mesh(0.020, NOSE_X[1] - .15, NOSE_X[0] + .15), prism("ust", rounded([(NOSE_X[1] + .006, -.149), (NOSE_X[0] - .006, -.149), (NOSE_X[0] - .006, .149), (NOSE_X[1] + .006, .149)], .028), .5, 1.0))
    first = len(parts)
    for y in (-.06, .06):
        rod((NOSE_X[1] + .10, y, .842), (NOSE_X[0] - .12, y, .842), .011, "M_YuvaBeyaz", bone=door.bone)
    for x in (.85, 1.37, 1.90):
        pipe([(x, -.12, .845), (x, -.172, .862), (x, -.172, .90)], .012, "M_InisTakimi", bone=door.bone)
    for y in (-.045, .055):  # iniş ve taksi farları kapağın önündedir
        lathe([(.052, -.055), (.054, .0), (.048, .006), (.046, -.004), (0, -.004)], (1.98, y, .905), "M_InisTakimi", axis=(1, 0, 0), sides=26, bone=door.bone)
        lathe([(.045, .0), (.03, .007), (0, .010)], (1.98, y, .905), "M_InisFari", axis=(1, 0, 0), sides=24, bone=door.bone)
        box(1.90, 1.97, y - .012, y + .012, .842, .87, "M_InisTakimi", bone=door.bone)
    door.own(first)
    doors.append(door)
    bones["NoseDoor_L"] = ("Root", (1.37, .172, .845))   # gerçekte tek kapak vardır; kemik ortak iskeletin parçasıdır
    for y, z, r in ((-.12, 1.000, .012), (-.08, 1.008, .008), (.10, 1.000, .014), (.13, .975, .008)):
        pipe([(NOSE_X[1] + .02, y, z), (1.3, y * .95, z + .004), (NOSE_X[0] - .02, y, z)], r, "M_Celik" if y < 0 else "M_Hortum", sides=6)
    for x in (.95, 1.35, 1.75):
        box(x - .012, x + .012, -.155, .155, .985, 1.030, "M_YuvaBeyaz")
    # Alığın üstündeki ayırıcı destek ve alt antenler
    hull([(2.55, .02, 1.40), (2.35, .05, 1.44), (1.2, .06, 1.58), (2.45, .02, 1.53), (2.2, .06, 1.54), (1.2, .06, 1.63)], "M_Boya", bevel=.006)
    # Motor kaportası: gövdenin sonundan lülenin köküne
    Shell([(-5.87, 1.115, 2.445, .615, 1.775, 2.1, 2.1), (-6.24, 1.165, 2.385, .585, 1.78, 2.0, 2.0), (-6.61, 1.236, 2.324, .544, 1.78, 2, 2)], 72, 0.12).solid("M_Boya")
    kabuk.hoop([(.545, .06), (.548, .0), (.538, -.03), (.50, -.03), (.50, .06)], JET, "M_NozulDikis", axis=(1, 0, 0), sides=64)
    for s, side in ((1, "L"), (-1, "R")):  # kuyruğun iki yanındaki hız frenleri: üst ve alt kanatçık
        for up in (1, -1):
            z = lambda t: 1.772 + up * lerp(.066, .016, t)
            hull([(-5.90, s * y, 1.772 + up * .004) for y in (.675, 1.045)] + [(-7.08, s * y, 1.772 + up * .003) for y in (.72, 1.03)] + [(-5.90, s * y, z(0)) for y in (.675, 1.045)] + [(-7.08, s * y, z(1)) for y in (.72, 1.03)], "M_Boya", sym=False, bevel=.004)
    return body, skin, doors


def wings():
    up = (0, 0, 1)
    def rows(ys, front, back):
        out = []
        for y in ys:
            a, b = lead(y), -3.71
            out.append(((a, y, WING_Z), (b, y, WING_Z), wing_ratio(y), up, (a - front(y)) / (a - b), (a - back(y)) / (a - b)))
        return out
    bones["Slat_L"], bones["Slat_R"] = ("Root", (*SLAT[0], WING_Z)), ("Root", (SLAT[0][0], -SLAT[0][1], WING_Z))
    bones["Flap_L"], bones["Flap_R"] = ("Root", (*FLAP[0], WING_Z)), ("Root", (FLAP[0][0], -FLAP[0][1], WING_Z))
    slat, flap = lambda y: on(SLAT, y), lambda y: on(FLAP, y)
    span = list(np.linspace(1.35, 4.62, 9))
    plank(rows([1.362] + span[1:], lead, lambda y: slat(y) + .004), "M_Boya", "Slat_L", mirror=True, points=12)
    inner = [1.349] + [y for y in span[1:] if y < 3.6] + [3.627]
    plank(rows(inner, lambda y: slat(y) - .003, lambda y: flap(y) + .012), "M_Boya", mirror=True, points=14, cove=.8)
    plank(rows([3.627, 3.95, 4.3, 4.62], lambda y: slat(y) - .003, lambda y: -3.708), "M_Boya", mirror=True, points=14)
    # Kanatçık gövdenin yanından (y=1,05) başlar; kanadın kesiti orada da sürer
    ys = [1.056, 1.35, 2.0, 2.6, 3.2, 3.617]
    plank([((lead(max(y, 1.35)), y, WING_Z), (-3.71, y, WING_Z), wing_ratio(max(y, 1.35)), up, (lead(max(y, 1.35)) - flap(y)) / (lead(max(y, 1.35)) + 3.71), 1.0) for y in ys], "M_Boya", "Flap_L", nose=.9, mirror=True, points=12)
    # Kanat ucundaki füze rayı
    rail = [(-3.92, 1.755, 1.845, .045, 1.80, 5, 5, 0, 4.688), (-3.86, 1.745, 1.855, .062, 1.80, 5, 5, 0, 4.688), (-2.6, 1.745, 1.855, .066, 1.80, 5, 5, 0, 4.688), (-2.05, 1.745, 1.855, .064, 1.80, 5, 5, 0, 4.688), (-1.80, 1.755, 1.845, .046, 1.80, 4, 4, 0, 4.705), (-1.40, 1.765, 1.835, .036, 1.80, 4, 4, 0, 4.712), (-1.27, 1.785, 1.815, .012, 1.80, 2, 2, 0, 4.712)]
    first = len(parts)
    Shell(rail, 24, 0.2).solid("M_Boya", mirror=True)
    for o, _ in parts[first:]:
        tag(o, 2)
    for y in (4.05, 4.25, 4.45, 3.75):  # arka kenarda statik fitiller
        rod((-3.70, y, WING_Z), (-3.90, y, WING_Z - .012), .0035, "M_MatSiyah", end=.0015, sides=5, mirror=True)
    for y in (1.75, 2.45, 3.15):  # kanatçık eyleyicilerinin alttaki kaplamaları
        hull([(flap(y) + .30, y, WING_Z - .055), (flap(y) - .16, y, WING_Z - .035), (flap(y) + .16, y + .028, WING_Z - .10), (flap(y) + .16, y - .028, WING_Z - .10), (flap(y) - .02, y + .022, WING_Z - .085), (flap(y) - .02, y - .022, WING_Z - .085), (flap(y) + .2, y, WING_Z - .03)], "M_BoyaParca", sym=False, mirror=True, bevel=.006)


def tail(body):
    base = Shell([(-2.11, 2.42, 2.527, .012, 2.47, 3, 3), (-2.6, 2.40, 2.628, .058, 2.47, 3.4, 3), (-3.4, 2.40, 2.785, .112, 2.48, 4, 3), (-4.24, 2.38, 2.946, .137, 2.50, 5, 3), (-5.4, 2.36, 2.950, .137, 2.50, 5, 3), (-6.3, 2.40, 2.950, .115, 2.55, 5, 4), (-6.80, 2.50, 2.950, .070, 2.62, 5, 5), (-6.82, 2.52, 2.945, .062, 2.65, 5, 5)], 40, 0.1)
    first = len(parts)
    base.solid("M_Boya")
    z0, z1, up = 2.94, 4.915, (0, 1, 0)
    front, back, hinge = (lambda z: lerp(-4.24, -6.46, (z - z0) / (z1 - z0))), (lambda z: lerp(-6.81, -7.79, (z - z0) / (z1 - z0))), (lambda z: lerp(-5.95, -7.30, (z - z0) / (z1 - z0)))
    ratio = lambda z: lerp(.046, .060, (z - z0) / (z1 - z0))
    cuts = lambda z, a, b: (((front(z) - a(z)) / (front(z) - back(z))), ((front(z) - b(z)) / (front(z) - back(z))))
    fixed = [((front(z), 0, z), (back(z), 0, z), ratio(z), up, *cuts(z, front, lambda q: hinge(q) + .012)) for z in np.linspace(z0 - .03, z1, 8)]
    plank(fixed, "M_Boya", points=18, ada=3, cove=.8)
    bones["Rudder"] = ("Root", (hinge(z0), 0, z0))
    moving = [((front(z), 0, z), (back(z), 0, z), ratio(z), up, *cuts(z, hinge, back)) for z in np.linspace(z0 + .018, z1 - .008, 7)]
    plank(moving, "M_Boya", "Rudder", nose=.9, points=12, ada=3)
    cap = Shell([(-6.44, 4.90, 4.935, .014, 4.915, 3, 3), (-6.66, 4.90, 5.075, .040, 4.97, 4, 3), (-7.2, 4.90, 5.090, .052, 4.98, 4, 3), (-7.80, 4.90, 5.090, .048, 4.99, 4, 3), (-7.89, 4.93, 5.070, .030, 5.0, 3, 3)], 24, 0.15)
    cap.solid("M_Boya")
    for o, _ in parts[first:]:
        if not o.data.attributes.get("ada"):
            tag(o, 3)
    lathe([(.030, -.02), (.030, .03), (.022, .045), (0, .05)], (-7.89, 0, 5.0), "M_MatSiyah", axis=(-1, 0, 0), sides=16)   # ikaz alıcısı
    tail_light((-6.82, 0, 2.84), .020)
    for z in (3.4, 3.9, 4.4, 4.75):
        rod((back(z) + .01, 0, z), (back(z) - .19, 0, z - .01), .0035, "M_MatSiyah", end=.0015, sides=5, bone="Rudder")
    # Bütün parça dönen yatay kuyruk; uçlara doğru 10 derece aşağı eğik
    slope, tilt = math.tan(math.radians(10)), (0, math.sin(math.radians(10)), math.cos(math.radians(10)))
    z = lambda y: 1.795 - (y - 1.05) * slope
    fore, aft = (lambda y: lerp(-4.95, -6.53, (y - 1.05) / 1.77)), (lambda y: -7.39 if y < 2.53 else lerp(-7.39, -7.17, (y - 2.53) / .29))
    bones["Stab_L"], bones["Stab_R"] = ("Root", (-6.10, 1.05, z(1.05))), ("Root", (-6.10, -1.05, z(1.05)))
    plank([((fore(y), y, z(y)), (aft(y), y, z(y)), lerp(.052, .032, (y - 1.05) / 1.77), tilt) for y in (1.066, 1.5, 2.0, 2.4, 2.53, 2.68, 2.80, 2.82)], "M_Boya", "Stab_L", mirror=True, points=18, ada=1)
    lathe([(.075, -.04), (.082, .0), (.082, .05)], (-6.10, 1.03, z(1.05)), "M_Celik", axis=(0, 1, -slope), sides=24, mirror=True, bone="Stab_L")
    # Karın yüzgeçleri: 15 derece dışa açık
    first = len(parts)
    lean = math.tan(math.radians(15))
    fin = lambda q: (.485 + (1.10 - q) * lean, q)
    plank([((a, *fin(q)), (b, *fin(q)), t, (0, math.cos(math.radians(15)), math.sin(math.radians(15)))) for q, a, b, t in ((1.12, -3.29, -4.72, .034), (.90, -3.40, -4.72, .033), (.65, -3.545, -4.72, .032), (.50, -3.635, -4.05, .05), (.435, -3.68, -3.78, .06))], "M_Boya", mirror=True, points=12, ada=3)


TANK, INNER, TIPS = (-1.55, 1.80, 1.02), (-1.75, 3.05, 1.42), (-2.30, 4.865, 1.80)


def missile(at, long, r, bone, look="M_FuzeGri", nose=.35, seeker=False, front=(.0, .0), back=(.0, .0)):
    """Füze: gövde, kanatlar, kuşaklar. front, back: kanatçıkların (öne pay, boy, açıklık)."""
    x, y, z = at
    h = long / 2
    line = [(0, h)] + [(r * math.sin(math.pi / 2 * t) ** .8, h - nose * (1 - math.cos(math.pi / 2 * t)) ** .9) for t in np.linspace(.15, 1, 7)]
    if seeker:
        lathe([(0, h), (.55 * r, h - .012), (.82 * r, h - .05), (.84 * r, h - .09)], at, "M_AraciCam", axis=(1, 0, 0), sides=22, bone=bone, mirror=True)
        line = [(.84 * r, h - .09), (.95 * r, h - .16), (r, h - .30)]
    lathe(line + [(r, -h + .02), (.93 * r, -h), (.6 * r, -h), (.55 * r, -h + .05), (0, -h + .05)], at, look, axis=(1, 0, 0), sides=28, bone=bone, mirror=True)
    for f, w, look_ in ((.40, .035, "M_BantSari"), (-.12, .04, "M_BantKahve")):
        kabuk.hoop([(r * 1.004, f * h + w), (r * 1.004, f * h), (r * .97, f * h), (r * .97, f * h + w)], at, look_, axis=(1, 0, 0), sides=28, bone=bone, mirror=True)
    for (c, w, b), sweep in ((front, .5), (back, .35)):
        for k in range(4):
            m = Matrix.Translation(at) @ Matrix.Rotation(math.pi / 4 + k * math.pi / 2, 4, "X")
            sheet([(c + w / 2, r * .9), (c + w / 2 - sweep * w, r + b), (c - w / 2, r + b), (c - w / 2, r * .9)], -.0035, .0035, "y", look, move=m, bone=bone, mirror=True)


def stores():
    for s, side in ((1, "L"), (-1, "R")):
        bones["StoreTip_" + side], bones["StoreIn_" + side], bones["StoreTank_" + side] = ("Root", (TIPS[0], s * TIPS[1], TIPS[2])), ("Root", (INNER[0], s * INNER[1], INNER[2])), ("Root", (TANK[0], s * TANK[1], TANK[2]))
    missile((-2.45, 4.865, 1.80), 2.90, .0635, "StoreTip_L", "M_FuzeGri", seeker=True, front=(.98, .17, .15), back=(-1.22, .42, .19))
    x, y, z = INNER
    missile((-1.95, y, z), 3.66, .089, "StoreIn_L", "M_FuzeBeyaz", .52, front=(-.05, .42, .19), back=(-1.52, .34, .15))
    pylon = lambda y, z, x0, x1, low, w, bone: hull([(x0, y + w * k, WING_Z - .05) for k in (-1, 1)] + [(x1, y + w * k, WING_Z - .05) for k in (-1, 1)] + [(x0 - .42, y + w * k, low) for k in (-1, 1)] + [(x1 + .10, y + w * k, low) for k in (-1, 1)] + [(x0 + .05, y, WING_Z - .05), (x0 - .36, y, low)], "M_BoyaParca", sym=False, mirror=True, bevel=.012, bone=bone)
    pylon(y, z, -.98, -3.15, z + .15, .045, "StoreIn_L")
    hull([(-.90, y + .035 * k, z + .15) for k in (-1, 1)] + [(-3.0, y + .035 * k, z + .15) for k in (-1, 1)] + [(-.80, y + .03 * k, z + .095) for k in (-1, 1)] + [(-3.1, y + .03 * k, z + .095) for k in (-1, 1)], "M_FuzeBeyaz", sym=False, mirror=True, bevel=.006, bone="StoreIn_L")
    # 370 galonluk tank
    x, y, z = TANK
    line = [(0, 2.62)] + [(.335 * math.sin(math.pi / 2 * t) ** .82, 2.62 - 1.55 * t ** 1.35) for t in np.linspace(.06, 1, 10)]
    line += [(.335, -.35)] + [(.335 * math.cos(math.pi / 2 * t) ** .9, -.35 - 2.25 * t) for t in np.linspace(.12, .96, 9)] + [(0, -2.60)]
    lathe(line, TANK, "M_YakitTanki", axis=(1, 0, 0), sides=44, bone="StoreTank_L", mirror=True)
    for f in (.95, -.45):
        kabuk.hoop([(.3375, f + .012), (.3375, f - .012), (.325, f - .012), (.325, f + .012)], TANK, "M_BoyaKoyu", axis=(1, 0, 0), sides=44, bone="StoreTank_L", mirror=True)
    for k in (-1, 0, 1):
        m = Matrix.Translation(TANK) @ Matrix.Rotation(math.radians(180 + 62 * k) if k else math.radians(180), 4, "X")
        if k:
            sheet([(-1.80, .22), (-2.28, .52), (-2.55, .52), (-2.50, .06)], -.006, .006, "y", "M_YakitTanki", move=m, bone="StoreTank_L", mirror=True)
    pylon(y, z, -.42, -2.75, z + .325, .058, "StoreTank_L")


# --- İniş takımı ---
MAIN = dict(hinge=Vector((-1.99, .38, 1.14)), knee=Vector((-2.045, .985, .455)), axle=Vector((-2.05, 1.185, .33)), stow=Vector((-1.02, .275, 1.30)), face=Vector((0, -.67, .742)), brace=(Vector((-1.18, .34, 1.02)), Vector((-1.99, .70, .775))))
NOSE = dict(hinge=Vector((2.00, 0, .985)), axle=Vector((1.95, 0, .228)), brace=(Vector((1.34, 0, 1.0)), Vector((1.975, 0, .60))))
FRAMES = 121


def wheel(at, r, width, bone, mirror, out=1):
    aircraft_tyre(*at, r, width, .56, bone, mirror=mirror, out=out)


def gear():
    H, K, A = MAIN["hinge"], MAIN["knee"], MAIN["axle"]
    for s, side in ((1, "L"), (-1, "R")):
        f = lambda v: (v.x, s * v.y, v.z)
        way = (K - H).normalized()
        low = H.lerp(K, .62)
        bones["MainLeg_" + side], bones["MainStrut_" + side] = ("Root", f(H)), ("MainLeg_" + side, f(H))
        bones["MainOleo_" + side], bones["MainWheel_" + side] = ("MainStrut_" + side, f(low)), ("MainOleo_" + side, f(A))
        up, down = low + Vector((.075, 0, 0)), K + Vector((.075, 0, 0))
        e = elbow(up, down, .24, .24, (1, 0, 0))
        bones["MainTorqU_" + side], bones["MainTorqD_" + side] = ("MainStrut_" + side, f(up)), ("MainTorqU_" + side, f(e))
        a, b = MAIN["brace"]
        bones["MainJackA_" + side], bones["MainJackB_" + side] = ("Root", f(a)), ("Root", f(b))
    how = dict(mirror=True)
    # Üst kol: gövdedeki mil, kovan, dikme
    rod(H + Vector((-.13, 0, 0)), H + Vector((.13, 0, 0)), .050, "M_InisTakimi", sides=20, bone="MainLeg_L", **how)
    lathe([(.062, -.03), (.066, 0), (.066, .20), (.060, .24), (.058, (low - H).length - .03), (.066, (low - H).length - .02), (.066, (low - H).length + .02), (.050, (low - H).length + .03), (0, (low - H).length + .03)], H, "M_InisTakimi", axis=way, sides=26, bone="MainStrut_L", **how)
    hull([H + Vector((q, 0, .02)) for q in (-.12, .12)] + [H.lerp(K, .33) + Vector((q, 0, .05)) for q in (-.05, .05)] + [H + Vector((q, .05, -.07)) for q in (-.11, .11)] + [H.lerp(K, .33) + Vector((q, 0, -.02)) for q in (-.05, .05)], "M_InisTakimi", sym=False, bevel=.012, bone="MainStrut_L", **how)
    # Piston, dirsek, dingil
    rod(low - way * .10, K, .037, "M_Krom", sides=20, bone="MainOleo_L", **how)
    lathe([(.050, -.05), (.056, -.03), (.056, .035), (.040, .06), (0, .06)], K, "M_InisTakimi", axis=way, sides=22, bone="MainOleo_L", **how)
    rod(K, A + Vector((0, -.07, 0)), .046, "M_InisTakimi", end=.042, sides=18, bone="MainOleo_L", **how)
    rod(A + Vector((0, -.14, 0)), A + Vector((0, .085, 0)), .030, "M_Celik", sides=18, bone="MainOleo_L", **how)
    lathe([(.150, -.022), (.156, -.012), (.156, .030), (.10, .036), (.06, .036)], A + Vector((0, -.095, 0)), "M_Fren", axis=(0, 1, 0), sides=30, bone="MainOleo_L", **how)
    for k in range(6):
        t = 2 * math.pi * k / 6
        lathe([(.020, -.018), (.020, .018), (.012, .024), (0, .024)], A + Vector((.112 * math.cos(t), -.125, .112 * math.sin(t))), "M_Celik", axis=(0, -1, 0), sides=12, bone="MainOleo_L", **how)
    wheel(A, .33, .205, "MainWheel_L", True)
    # Makas
    up, down = low + Vector((.075, 0, 0)), K + Vector((.075, 0, 0))
    e = elbow(up, down, .24, .24, (1, 0, 0))
    for a, b, bone in ((up, e, "MainTorqU_L"), (e, down, "MainTorqD_L")):
        side = way.cross(Vector((1, 0, 0))).normalized()
        for q in (-1, 1):
            rod(a + side * .045 * (q if bone.endswith("U_L") else .35 * q), b + side * .045 * (.35 * q if bone.endswith("U_L") else q), .013, "M_InisTakimi", sides=8, bone=bone, **how)
        rod(a - side * .05, a + side * .05, .015, "M_Celik", sides=10, bone=bone, **how)
    # Öne inen çapraz: kovan gövdede, mil bacakta
    a, b = MAIN["brace"]
    d = (b - a).normalized()
    lathe([(.034, -.03), (.038, 0), (.036, .50), (.041, .51), (.041, .54), (.024, .55), (0, .55)], a, "M_InisTakimi", axis=d, sides=18, bone="MainJackA_L", **how)
    rod(b, b - d * .46, .021, "M_Krom", sides=14, bone="MainJackB_L", **how)
    lathe([(.030, -.035), (.030, .035)], b, "M_InisTakimi", axis=(1, 0, 0), sides=14, bone="MainJackB_L", **how)
    # Fren hortumları
    pipe(kabuk.curve([H + Vector((-.06, .03, .03)), H.lerp(K, .3) + Vector((-.072, .01, .01)), low + Vector((-.074, .01, 0))]), .008, "M_Hortum", sides=6, bone="MainStrut_L", **how)
    pipe(kabuk.curve([low + Vector((-.07, .02, -.02)), K + Vector((-.11, -.02, .08)), K + Vector((-.075, .05, -.03)), A + Vector((-.05, -.14, .06))]), .008, "M_Hortum", sides=6, bone="MainOleo_L", **how)

    H, A = NOSE["hinge"], NOSE["axle"]
    low, fork = H.lerp(A, .46), A + Vector((.004, 0, .27))
    way = (A - H).normalized()
    bones["NoseLeg"], bones["NoseStrut"], bones["NoseOleo"], bones["NoseWheel"] = ("Root", tuple(H)), ("NoseLeg", tuple(H)), ("NoseStrut", tuple(low)), ("NoseOleo", tuple(A))
    up, down = low + Vector((.05, 0, .06)), fork + Vector((.045, 0, -.01))
    e = elbow(up, down, .155, .155, (1, 0, 0))
    bones["NoseTorqU"], bones["NoseTorqD"] = ("NoseStrut", tuple(up)), ("NoseTorqU", tuple(e))
    a, b = NOSE["brace"]
    bones["NoseJackA"], bones["NoseJackB"] = ("Root", tuple(a)), ("Root", tuple(b))
    rod(H + Vector((0, -.135, 0)), H + Vector((0, .135, 0)), .032, "M_InisTakimi", sides=18, bone="NoseLeg")
    n = (low - H).length
    lathe([(.044, -.03), (.048, 0), (.046, .06), (.043, n - .05), (.050, n - .04), (.050, n), (.036, n + .01), (0, n + .01)], H, "M_InisTakimi", axis=way, sides=24, bone="NoseStrut")
    hull([H + Vector((0, q, .01)) for q in (-.12, .12)] + [H.lerp(A, .22) + Vector((0, q, 0)) for q in (-.035, .035)] + [H + Vector((.03, q, -.02)) for q in (-.11, .11)] + [H.lerp(A, .22) + Vector((.03, q, 0)) for q in (-.03, .03)], "M_InisTakimi", sym=False, bevel=.008, bone="NoseStrut")
    lathe([(.058, -.025), (.060, 0), (.058, .03)], low - way * .10, "M_InisTakimi", axis=way, sides=24, bone="NoseStrut")   # dönüş motorunun bileziği
    rod(low - way * .10, fork, .027, "M_Krom", sides=18, bone="NoseOleo")
    lathe([(.036, -.03), (.040, 0), (.040, .035), (0, .04)], fork, "M_InisTakimi", axis=way, sides=20, bone="NoseOleo")
    for q in (1, -1):  # çatal
        pipe(kabuk.curve([fork + Vector((0, 0, .0)), fork + Vector((.002, q * .072, -.025)), fork + Vector((.002, q * .098, -.09)), A + Vector((0, q * .098, .06)), A + Vector((0, q * .096, 0))], 4), .021, "M_InisTakimi", sides=10, bone="NoseOleo")
    rod(A + Vector((0, -.118, 0)), A + Vector((0, .118, 0)), .017, "M_Celik", sides=14, bone="NoseOleo")
    wheel(A, .228, .145, "NoseWheel", False)
    for a_, b_, bone in ((up, e, "NoseTorqU"), (e, down, "NoseTorqD")):
        for q in (-1, 1):
            rod(a_ + Vector((0, .034 * (q if bone.endswith("U") else .4 * q), 0)), b_ + Vector((0, .034 * (.4 * q if bone.endswith("U") else q), 0)), .009, "M_InisTakimi", sides=8, bone=bone)
        rod(a_ - Vector((0, .04, 0)), a_ + Vector((0, .04, 0)), .010, "M_Celik", sides=10, bone=bone)
    d = (b - a).normalized()
    lathe([(.026, -.03), (.029, 0), (.027, .36), (.032, .37), (.032, .39), (.018, .40), (0, .40)], a, "M_InisTakimi", axis=d, sides=16, bone="NoseJackA")
    rod(b, b - d * .36, .015, "M_Krom", sides=12, bone="NoseJackB")
    pipe(kabuk.curve([H + Vector((-.04, .04, -.04)), H.lerp(A, .3) + Vector((-.055, .02, 0)), low + Vector((-.06, .01, -.03)), fork + Vector((-.05, .03, .02))]), .006, "M_Hortum", sides=6, bone="NoseStrut")


def gear_clip():
    """Toplanma: ana takım öne, tekerleği yatarak karnın yanına; burun takımı arkaya, tekerleği çeyrek dönerek kanalın altına. Kapaklar en son kapanır."""
    clip = Clip(FRAMES)
    H, K, A, S, n = (MAIN[k] for k in ("hinge", "knee", "axle", "stow", "face"))
    aimed = S.copy()
    for _ in range(60):  # dirsek de dönünce tekerlek kayar: bacağın yönü, tekerlek yuvadaki yerine gelene dek düzeltilir
        swing = (A - H).normalized().rotation_difference((aimed - H).normalized())
        turned, low = swing @ Vector((0, 1, 0)), H.lerp(K, .62)
        twist = turned.rotation_difference(n if turned.dot(n) > 0 else -n)
        miss = S - (H + swing @ (low - H) + twist @ (swing @ (A - low)))
        aimed += Vector((0, .5 * miss.y, .5 * miss.z))
    nh, na = NOSE["hinge"], NOSE["axle"]
    down = (na - nh).normalized()
    for f in range(FRAMES):
        t = f / (FRAMES - 1)
        leg, door = ease(t / .72), ease((t - .62) / .38)
        for s, side in ((1, "L"), (-1, "R")):
            mirror = Matrix.Diagonal((1, s, 1, 1))
            place = lambda m: mirror @ m @ mirror
            turn = Matrix.Translation(H) @ swing.copy().slerp(Quaternion(), 1 - leg).to_matrix().to_4x4() @ Matrix.Translation(-H)
            low = H.lerp(K, .62)
            foot = Matrix.Translation(turn @ low) @ (twist.copy().slerp(Quaternion(), 1 - leg) @ turn.to_quaternion()).to_matrix().to_4x4() @ Matrix.Translation(-low)
            clip.put("MainLeg_" + side, f, place(turn))
            clip.put("MainOleo_" + side, f, place(foot))
            a, b = MAIN["brace"]
            clip.put("MainJackA_" + side, f, place(aim(a, b, a, turn @ b)))
            clip.put("MainJackB_" + side, f, place(aim(b, a, turn @ b, a)))
            clip.put("MainDoor_" + side, f, about((-1.26, s * .748, 1.40), (1, 0, 0), -s * math.radians(86) * door))
        turn = about(nh, (0, 1, 0), math.radians(85) * leg)
        strut = turn @ about(nh, down, math.radians(90) * ease((leg - .15) / .8))
        clip.put("NoseLeg", f, turn)
        clip.put("NoseStrut", f, strut)
        a, b = NOSE["brace"]
        clip.put("NoseJackA", f, aim(a, b, a, turn @ b))
        clip.put("NoseJackB", f, aim(b, a, turn @ b, a))
        clip.put("NoseDoor_R", f, about((1.37, -.172, .845), (1, 0, 0), math.radians(88) * door))
        clip.put("NoseDoor_L", f, about((1.37, .172, .845), (1, 0, 0), -math.radians(88) * door))
    return clip


def oleo_clip(frames=61):
    """Amortisör: klibin başı en sıkışık, sonu serbest; ortası yerde duruştur. Ana takım düşeyde ±10 cm, burun ±8,5 cm çalışır (fizikteki yol)."""
    clip = Clip(frames)
    H, K = MAIN["hinge"], MAIN["knee"]
    way, low = (K - H).normalized(), H.lerp(K, .62)
    nh, na = NOSE["hinge"], NOSE["axle"]
    nway, nlow, fork = (na - nh).normalized(), nh.lerp(na, .46), na + Vector((.004, 0, .27))
    for f in range(frames):
        t = 2 * f / (frames - 1) - 1
        go = way * (t * .10 / abs(way.z))
        up, down = low + Vector((.075, 0, 0)), K + Vector((.075, 0, 0))
        e, g = elbow(up, down, .24, .24, (1, 0, 0)), elbow(up, down + go, .24, .24, (1, 0, 0))
        for s, side in ((1, "L"), (-1, "R")):
            mirror = Matrix.Diagonal((1, s, 1, 1))
            clip.put("MainOleo_" + side, f, mirror @ Matrix.Translation(go) @ mirror)
            clip.put("MainTorqU_" + side, f, mirror @ aim(up, e, up, g) @ mirror)
            clip.put("MainTorqD_" + side, f, mirror @ aim(e, down, g, down + go) @ mirror)
        go = nway * (t * .085 / abs(nway.z))
        up, down = nlow + Vector((.05, 0, .06)), fork + Vector((.045, 0, -.01))
        e, g = elbow(up, down, .155, .155, (1, 0, 0)), elbow(up, down + go, .155, .155, (1, 0, 0))
        clip.put("NoseOleo", f, Matrix.Translation(go))
        clip.put("NoseTorqU", f, aim(up, e, up, g))
        clip.put("NoseTorqD", f, aim(e, down, g, down + go))
    return clip


def fittings(skin):
    # Burundaki hız borusu ve yan ölçüm uçları
    lathe([(.034, -.10), (.030, 0), (.021, .06), (.017, .22), (.012, .36), (.007, .47), (0, .48)], (6.74, 0, 1.515), "M_BoyaKoyu", axis=(1, 0, 0), sides=18)
    for s in (1, -1):
        lathe([(.030, -.01), (.026, .012), (.012, .10), (0, .13)], (5.02, s * .478, 1.70), "M_Celik", axis=(.12, s, 0), sides=14)
    pipe([(4.55, -.50, 1.93), (4.57, -.60, 1.96), (4.70, -.625, 1.965)], .010, "M_BoyaKoyu", sides=8)
    # Tanıma antenleri: kanopinin önünde dört ince bıçak
    for y in (-.12, -.04, .04, .12):
        at = drape(skin, "ust", [(4.72, abs(y))], 1 if y > 0 else -1, 0, closed=False)
        if at:
            p = at[0]
            sheet([(p.x + .07, p.z - .02), (p.x + .02, p.z + .085), (p.x - .03, p.z + .085), (p.x - .05, p.z - .02)], y - .0035, y + .0035, "y", "M_BoyaKoyu")
    blade_antenna(skin, "ust", -.15, 0, 1, .19, .24, "M_BoyaKoyu")
    # Alığın altındaki bıçak antenler
    for x, h, c in ((2.22, .16, .20), (.35, .13, .18)):
        z = .81 if x > 1 else .835
        sheet([(x + c / 2, z + .01), (x + .1 * c, z - h), (x - .45 * c, z - h), (x - c / 2, z + .01)], -.007, .007, "y", "M_BoyaKoyu", bevel=.002)
    # Seyir ışıkları: alığın iki yanı ve kanat uçları
    for look, s in (("M_KirmiziIsik", 1), ("M_YesilIsik", -1)):
        lathe([(0, .035), (.030, .028), (.044, .010), (.046, -.01), (0, -.01)], (1.75, s * .742, 1.33), look, axis=(0, s, 0), sides=18)
        lathe([(.058, -.012), (.058, .004), (.047, .010)], (1.75, s * .742, 1.33), "M_BoyaKoyu", axis=(0, s, 0), sides=20)
        lathe([(0, .045), (.022, .035), (.030, .0), (.030, -.12), (0, -.12)], (-1.62, s * 4.715, 1.862), look, axis=(1, 0, 0), sides=14)
    beacon((-7.10, 0, 5.08), 1, .020)
    lathe([(.040, -.02), (.038, .012), (.022, .030), (0, .034)], (-.95, 0, 2.525), "M_KirmiziIsik", sides=18)
    # Topun ağzı ve gaz tahliye ızgarası (sol yanak)
    mouth = [(2.10 + .105 * math.cos(t), 1.955 + .034 * math.sin(t)) for t in (2 * math.pi * k / 20 for k in range(20))]
    patch(skin, "yan", mouth, "M_MotorIc", 1, .003)
    bead(drape(skin, "yan", mouth, 1, .002), .009, "M_BoyaParca", sides=6)
    louvres(skin, "yan", 1.62, 1.92, 1.90, 2.02, 6, 1, .006)
    for s in (1, -1):
        louvres(skin, "yan", -3.05, -2.72, 1.24, 1.38, 6, s, .006, "M_BoyaKoyu")
    # Işıldak şeritleri (kol uçuşu)
    for s in (1, -1):
        patch(skin, "yan", rect(4.55, 4.95, 1.86, 1.91, .012), "M_FormasyonIsik", s, .004)
    # Yakalama kancası
    pipe([(-3.25, 0, .945), (-4.4, 0, .952), (-5.55, 0, .975)], .030, "M_BoyaKoyu", sides=12)
    hull([(-5.50, .05, .985), (-5.50, .05, .945), (-5.74, .04, .97), (-5.70, .045, .925), (-5.62, .05, .925)], "M_Celik", bevel=.006)
    hull([(-3.0, .06, .955), (-3.0, .06, .92), (-3.35, .06, .95), (-3.35, .06, .915)], "M_BoyaKoyu", bevel=.01)
    # Karşı tedbir atıcıları
    for s in (1, -1):
        for x in (-4.95, -5.22):
            o = rect(x - .10, x + .10, 1.17, 1.33, .012)
            patch(skin, "yan", o, "M_BoyaKoyu", s, .004)


def f16(store):
    seat = [((1.55, -.60, 1.45), (4.40, .60, 3.20), (0, 0, 0), 1.0)]
    interior(os.path.join(store, OLD), seat, Shell([(4.6, 1.4, 2.27, .42, 2.0, 2.2, 3), *CANOPY[1:]], 48, .1))
    old = parts[0]
    looks(MID, (0.55, 0.56, 0.54))
    bones["Canopy"] = ("Root", (2.03, 0, 2.315))
    parts.clear()
    body, skin, doors = fuselage()
    parts.append(old)
    canopy(body)
    wings()
    tail(body)
    nozzle(JET, HINGE_R, EXIT_R, PETAL)
    gear()
    stores()
    fittings(skin)
    return {"paint": lambda shape, folder, name: coat(body, folder, name), "doors": doors,
            "clips": {"InisTakimi_Kapa": gear_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip(JET, HINGE_R)}}


# --- Boya: üstte koyu, burunda ve kuyrukta orta, altta açık gri ---
def coat(body, folder, name):
    with open(os.path.join(HERE, "ucak_f16.json"), encoding="utf-8") as f:
        drawn = json.load(f)
    side_lines, top_lines = drawn["yan"], drawn["ust"]
    box_of = lambda l: (min(p[0] for p in l), max(p[0] for p in l), min(p[1] for p in l), max(p[1] for p in l))
    black, low_ink = (0.018, 0.019, 0.020), (0.085, 0.092, 0.098)

    def sides(c, s):
        def keep(l):
            x0, x1, z0, z1 = box_of(l)
            wing = x1 < 0.55 and x0 > -2.7 and z1 - z0 > .05 and x1 - x0 > 2
            return z1 < 2.62 and x0 > -5.95 and not wing and not (x1 - x0 > .8 and z1 - z0 > .3)
        panel_lines(c, side_lines, keep, 1.1, .0034, .042)
        for x in (5.01, 4.76):  # burun konisi ve arkasındaki ek
            c.groove([(x, 1.3), (x, 2.3)], .005 if x > 5 else .0034, 1.8 if x > 5 else 1.1)
        c.rivets([(4.985, 1.35), (4.985, 2.2)], .05, .0036, .3)
        for x in (2.25, .84, -.40, -2.12, -3.45, -4.35, -5.2, -5.89, -6.24):
            c.groove([(x, .78), (x, 1.62)], .0034, 1.1)
            c.rivets([(x + .013, .8), (x + .013, 1.6)], .042, .0034, .28)
        for x, z, w, h in ((1.95, 1.18, .30, .20), (.55, 1.30, .34, .26), (.10, 1.10, .28, .20), (-2.45, 1.32, .36, .26), (-3.0, 1.16, .30, .22), (-3.80, 1.36, .40, .28), (-4.45, 1.30, .34, .24), (-5.45, 1.52, .30, .22), (1.35, 1.34, .24, .18)):
            hatch(c, x, z, w, h)
        for o in (rect(WELL_X[1], WELL_X[0], .80, 1.40, .02),):
            c.groove(o, .006, 2.2, True)
        c.groove([(4.44, 2.16), (4.26, 2.143), (3.68, 2.185), (3.30, 2.212), (2.60, 2.263), (2.06, 2.302), (2.03, 2.52), (1.10, 2.66)], .006, 2.2)
        c.rivets([(4.2, 2.225), (3.3, 2.262), (2.1, 2.40)], .06, .0036, .3)
        if s:  # yakıt ikmal ve top kapağı yalnız soldadır
            port(c, .62, 2.20, .055)
            c.fill([(2.10, 1.86), (1.0, 1.84), (.75, 1.90), (1.0, 2.04), (2.10, 2.03)], (.03, .03, .03), .30, .05)
        # İşaretler
        roundel(c, -.95 if s else -.95, 2.13, .150, RED, WHITE)
        c.text("TÜRK HAVA KUVVETLERİ", -3.55, 2.16, .085, low_ink, .9, 1.05)
        c.text("90-0160", 1.42, 1.02, .070, low_ink, .9)
        tri = [(3.18, 2.13), (3.30, 1.93), (3.06, 1.93)]
        c.fill(tri, (.42, .03, .02), .9)
        c.fill([(3.18, 2.105), (3.275, 1.943), (3.085, 1.943)], WHITE, .9)
        c.text("TEHLİKE", 3.18, 1.950, .020, (.42, .03, .02), .95)
        for words, x, z, size, ink in (("KURTARMA", 2.72, 1.99, .026, AMBER), ("KANOPİ AÇMA", 2.40, 1.93, .018, black), ("HAVA ALIĞI", 1.98, 1.42, .030, (.42, .03, .02)), ("BASMAYIN", .20, 1.60, .022, black), ("YAKIT JP-8", .62, 2.115, .015, black), ("TOPRAKLAMA", -.05, .93, .014, black), ("KALDIRMA NOKTASI", -3.45, 1.03, .015, black),
                                       ("DİKKAT: KANCA", -5.2, 1.12, .018, (.42, .03, .02)), ("OKSİJEN", 4.62, 1.62, .014, black), ("DIŞ GÜÇ", .15, 1.02, .015, black)):
            c.text(words, x, z, size, ink, .75)
        c.fill([(2.47, .8), (2.44, .8), (2.44, 1.5), (2.47, 1.5)], (.42, .03, .02), .65)
        return [(rect(4.76, 5.01, 1.3, 2.3, .01), 1.04), (rect(.10, .84, .8, 1.6, .01), 1.05), (rect(-3.45, -2.12, .85, 1.6, .01), .95), (rect(-5.2, -4.35, .9, 1.6, .01), 1.05), (rect(-1.6, -.45, 2.0, 2.42, .01), .95), (rect(-4.4, -2.9, 2.0, 2.5, .01), 1.05)]

    def top(c, s):
        inside = lambda l: box_of(l)[1] > -6.0 and max(abs(p[1]) for p in l) < 1.40 and box_of(l)[1] < 6.7
        panel_lines(c, top_lines, inside, 1.0, .0034, .042)
        for x in (5.01, 4.76):
            c.groove([(x, -.55), (x, .55)], .005, 1.6)
        for k in (1, -1):
            c.groove([(-2.8, k * 1.02), (-5.89, k * 1.02)], .0034, 1.1)
            c.groove([(-5.9, k * .64), (-7.1, k * .69)], .005, 1.8)
            c.groove([(-6.02, k * .66), (-6.02, k * 1.05)], .005, 1.6)
            for x in np.arange(-6.2, -7.0, -.2):
                c.rivets([(x, k * .72), (x, k * 1.02)], .05, .0036, .3)
            c.text("BASMAYIN", -6.55, k * .86, .035, black, .6)
            for a, b in (((.95, 1.02), (-2.70, 1.17)), ((.95, .86), (-2.70, .86))):  # yürüme yolu
                c.groove([(a[0], k * a[1]), (b[0], k * b[1])], .012, .05, False, .55)
            c.text("BASMAYIN", -.1, k * 1.24, .035, black, .6)
        # Havada yakıt ikmal ağzı: kayma yatağı ve beyaz kılavuz çizgileri
        o = [(-1.20, .16), (-1.20, -.16), (-1.72, -.075), (-1.72, .075)]
        c.plate(o, -1.2)
        c.groove(o, .006, 2.0, True)
        for k in (1, -1):
            c.fill([(-.72, k * .185), (-1.20, k * .165), (-1.20, k * .185), (-.72, k * .205)], (.45, .45, .44), .75)
        return [(rect(-1.05, .55, .30, 1.0, .01), .95), (rect(-2.80, -1.10, -1.0, -.30, .01), 1.05), (rect(-4.70, -3.80, .15, .90, .01), 1.05), (rect(-3.80, -2.80, -.9, -.15, .01), .95)]

    def bottom(c, s):
        half = lambda x: .92 * body.at(x)[2]
        for x in (5.01, 4.76, 4.2, 3.6, 3.0, 2.25, .55, .30, -.40, -2.12, -2.8, -3.45, -4.1, -4.9, -5.55, -5.89, -6.24):
            w = min(half(x), 1.3) if x > -5.89 else .6
            c.groove([(x, -w), (x, w)], .0034 if x < 5 else .005, 1.1)
            c.rivets([(x + .013, -w), (x + .013, w)], .042, .0034, .28)
        for k in (1, -1):
            for a, b, y0, y1 in ((4.7, 2.7, .28, .34), (.8, -.40, .40, .42), (-2.12, -5.8, .36, .30), (.8, -5.8, .78, .72)):
                c.groove([(a, k * y0), (b, k * y1)], .0034, 1.1)
                c.rivets([(a, k * (y0 - .012)), (b, k * (y1 - .012))], .042, .0034, .28)
            c.groove(rect(WELL_X[1], WELL_X[0], min(k * .09, k * .80), max(k * .09, k * .80), .015), .006, 2.2, True)
            for x, y, w, h in ((-2.45, .22, .36, .22), (-3.10, .20, .30, .20), (-3.80, .52, .40, .20), (-4.50, .22, .36, .22), (-5.2, .20, .30, .18), (.10, .24, .34, .24)):
                hatch(c, x, k * y, w, h)
        c.groove(rect(NOSE_X[1], NOSE_X[0], -.155, .155, .03), .006, 2.2, True)
        for x, y in ((.45, 0), (-2.35, 0)):
            c.fill(circle(x, y, .035), (.42, .03, .02), .7)
        return [(rect(-3.45, -2.12, -.75, 0, .01), .95), (rect(-4.9, -4.1, 0, .7, .01), 1.05), (rect(3.0, 4.2, -.5, .5, .01), 1.04)]

    def nose(c, s):
        pass

    def planform(under):
        def draw(c, s):
            turn = lambda x, y: (y, x)
            def keep(l):
                x0, x1, y0, y1 = box_of(l)
                return max(abs(y0), abs(y1)) > 1.40 and x0 > -3.9
            panel_lines(c, top_lines, keep, 1.0, .0032, .040, turn)
            for k in (1, -1):
                c.groove([(k * 1.35, SLAT[0][0]), (k * 4.62, SLAT[1][0])], .006, 2.2)
                c.groove([(k * FLAP[0][1], FLAP[0][0]), (k * FLAP[1][1], FLAP[1][0]), (k * FLAP[1][1], -3.72)], .006, 2.2)
                for y in np.arange(1.7, 4.6, .42):  # ön kanatçığın ekleri
                    c.groove([(k * y, lead(y)), (k * y, on(SLAT, y))], .003, .9)
                for y in np.arange(1.5, 3.5, .5):
                    c.rivets([(k * y, on(FLAP, y) - .05), (k * y, -3.66)], .045, .0034, .28)
                c.text("BASMAYIN", k * 2.35, -3.42, .040, black, .55)
                c.text("BASMAYIN", k * 2.6, lerp(lead(2.6), on(SLAT, 2.6), .7), .030, black, .55)
                if under:
                    for y, a, b in ((1.80, -.55, -2.72), (3.05, -1.45, -3.0), (3.99, -2.2, -3.2)):
                        c.groove(rect(min(k * y - .05, k * y + .05), max(k * y - .05, k * y + .05), b, a, .02), .005, 1.8, True)
                    hatch(c, k * 2.45, -1.95, .22, .30)
                    hatch(c, k * 3.5, -2.7, .20, .24)
            for k in ((1, -1) if not under else (1, -1)):
                roundel(c, k * 3.35, -2.62 if not under else -2.35, .27, RED, WHITE)
            rng = np.random.default_rng(7 + under)
            tints = []
            for k in (1, -1):
                for y0, y1 in ((1.35, 2.2), (2.2, 3.0), (3.0, 3.8), (3.8, 4.62)):
                    tints.append((sorted_box(k * y0, k * y1, -2.8, 0), 1 + .05 * rng.uniform(-1, 1)))
                tints.append(([(k * 1.05, FLAP[0][0]), (k * 3.62, FLAP[1][0]), (k * 3.62, -3.75), (k * 1.05, -3.75)], .94))
                tints.append(([(k * 1.35, .1), (k * 4.62, -2.55), (k * 4.62, -2.81), (k * 1.35, -.52)], 1.06))
            return tints
        return draw

    def sorted_box(a, b, x0, x1):
        return [(min(a, b), x0), (max(a, b), x0), (max(a, b), x1), (min(a, b), x1)]

    def tailplane(c, s):
        for k in (1, -1):
            c.groove([(k * 1.06, -5.80), (k * 2.82, -6.95)], .0034, 1.1)
            c.rivets([(k * 1.06, -5.83), (k * 2.82, -6.98)], .04, .0034, .28)
            c.groove([(k * 1.06, -7.20), (k * 2.70, -7.20)], .0034, 1.1)
            for y in (1.4, 1.75, 2.1, 2.45):
                c.rivets([(k * y, lerp(-4.95, -6.53, (y - 1.05) / 1.77) - .08), (k * y, -7.3)], .04, .0034, .28)
            c.text("BASMAYIN", k * 1.75, -7.12, .040, black, .55)

    def upright(c, s):
        z0, z1 = 2.94, 4.915
        f, h, b = (lambda z: lerp(-4.24, -6.46, (z - z0) / (z1 - z0))), (lambda z: lerp(-5.95, -7.30, (z - z0) / (z1 - z0))), (lambda z: lerp(-6.81, -7.79, (z - z0) / (z1 - z0)))
        panel_lines(c, side_lines, lambda l: box_of(l)[2] > 2.45 and box_of(l)[1] < -2.4 and box_of(l)[3] < 3.02, 1.1, .0034, .042)
        c.groove([(h(z0), z0), (h(z1), z1)], .007, 2.4)
        c.groove([(-4.1, 2.945), (-6.8, 2.945)], .005, 1.8)
        c.groove([(-6.4, 4.915), (-7.85, 4.915)], .005, 1.8)
        for t in (.10, .46):
            line = [(lerp(f(z), h(z), t), z) for z in (z0, z1)]
            c.groove(line, .0034, 1.1)
            c.rivets(line, .042, .0034, .28, False, .012)
        for z in (3.30, 3.70, 4.10, 4.50):
            c.rivets([(f(z) - .05, z), (h(z) + .05, z)], .042, .0034, .28)
            c.rivets([(h(z) - .05, z), (b(z) + .05, z)], .042, .0034, .28)
        c.groove([(f(4.12), 4.12), (h(4.12), 4.12)], .0034, 1.1)
        c.groove([(-3.3, 1.05), (-4.72, 1.08)], .005, 1.8)
        x = lerp(f(4.32), h(4.32), .52)
        flag(c, x, 4.32, .30, RED, WHITE)
        c.text("90-0160", lerp(f(3.46), h(3.46), .55), 3.42, .125, low_ink, .92, 1.05)
        c.fill(rect(-5.05, -4.65, 2.72, 2.775, .012), (.30, .36, .17), .85)
        return [([(h(z0), z0), (h(z1), z1), (b(z1), z1), (b(z0), z0)], .95), ([(f(z0), z0), (f(z1), z1), (lerp(f(z1), h(z1), .1), z1), (lerp(f(z0), h(z0), .1), z0)], 1.05), (rect(-7.9, -6.3, 4.92, 5.2, .01), .80)]

    wave = lambda P, a, b, k: a * noise3(P * (.55, .55, 1.0), 1.1, k) + b * noise3(P, .35, k + 1)
    def upper(P):
        x, y, z = P[..., 0], np.abs(P[..., 1]), P[..., 2]
        edge = 1.90 + .10 * smooth(1.0, 2.6, x) + .035 * np.sin(3.1 * x) + wave(P, .05, .02, 21)
        edge = np.where(y > 1.0, WING_Z, edge)
        fore, aft = 3.55 + .12 * np.sin(7 * y) + wave(P, .10, .03, 23), -5.35 + wave(P, .10, .04, 25)
        fin = (y < .15) & (z > 2.43) & (x < -2.3)
        return smooth(-.02, .02, z - edge) * smooth(-.03, .03, fore - x) * smooth(-.03, .03, x - aft) * np.where(fin, 0, 1) * np.where((y > 1.04) & (x < -4.85), 0, 1)
    def lower(P):
        x, y, z = P[..., 0], np.abs(P[..., 1]), P[..., 2]
        edge = 1.655 - .03 * smooth(3.5, 6, x) + .025 * np.sin(2.3 * x + 1) + wave(P, .035, .015, 27)
        edge = np.where((y > .80) & (x > -4.9), 1.775, edge)
        edge = np.where((x < -4.9) & (y > 1.04), lerp(1.795, 1.483, np.clip((y - 1.05) / 1.77, 0, 1)), edge)
        return smooth(-.015, .015, edge - z)

    solmus = lambda c, k: tuple(k * v + .014 for v in c)
    spec = {"color": MID, "faded": solmus(MID, 1.10), "waves": .22, "age": .55, "rough": .47,
            "camo": [(DARK, solmus(DARK, 1.20), upper), (LIGHT, solmus(LIGHT, 1.05), lower)],
            "plumes": [((2.05, .62, 1.96), (-.2, 1.0, 1.95), .07, .20, .75), ((-6.0, 0, 1.2), (-7.0, 0, 1.3), .5, .5, .30), ((-2.0, 0, .92), (-5.6, 0, 1.0), .16, .36, .38), ((-5.0, 0, 2.5), (-6.8, 0, 2.3), .25, .5, .28)] + [((-2.05, s * .7, 1.2), (-4.4, s * .68, 1.35), .10, .22, .30) for s in (1, -1)],
            "wear": [((3.2, s * .6, 2.0), .5, .55) for s in (1, -1)] + [((-.8, s * .9, 2.0), .8, .35) for s in (1, -1)] + [((-1.2, s * .5, 1.0), .6, .40) for s in (1, -1)] + [((2.6, 0, 1.0), .5, .45)]}
    whole, span = (-6.95, 6.80), (.72, 3.02)
    # Radom ve uçtaki antenler boyadan ayrı tondadır
    spec["stripes"] = [((0.205, 0.215, 0.220), lambda x, y, z: np.minimum(x - 5.012, 9)), ((0.10, 0.105, 0.11), lambda x, y, z: np.minimum(np.minimum(z - 4.925, -6.30 - x), 9))]
    return paint(folder, name, [
        ("sol", "sol", (0, 2), whole, span, True, sides), ("sag", "sag", (0, 2), whole, span, False, sides),
        ("ust", "ust", (0, 1), (-7.15, 6.80), (-1.40, 1.40), False, top), ("alt", "alt", (0, 1), (-7.15, 6.80), (-1.40, 1.40), False, bottom),
        ("kanat_ust", "ust", (1, 0), (-4.80, 4.80), (-3.98, .15), True, planform(False)), ("kanat_alt", "alt", (1, 0), (-4.80, 4.80), (-3.98, .15), False, planform(True)),
        ("stab_ust", "ust", (1, 0), (-2.86, 2.86), (-7.42, -4.90), True, tailplane), ("stab_alt", "alt", (1, 0), (-2.86, 2.86), (-7.42, -4.90), False, tailplane),
        ("dik_sol", "sol", (0, 2), (-7.93, -2.05), (.40, 5.12), True, upright), ("dik_sag", "sag", (0, 2), (-7.93, -2.05), (.40, 5.12), False, upright)], spec, 16)


MODELS = {"F16_01": f16}
