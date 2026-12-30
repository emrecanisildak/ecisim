# Su-35S'nin dışı. Gövde, kanat, kuyruk ve motorlar Commons'taki Su-30 çiziminden, tek kişilik kokpitin kanopisi Su-27 çiziminden okundu (boy 21,9 m, açıklık 14,75 m,
# yükseklik 5,9 m); hata ~5 cm. Su-35S'ye özgü olanlar (ön kanatçıksız dip uzantı, kısa kuyruk ucu, iki tekerlekli burun takımı) fotoğraf bilgisine göre göz kararıdır.
# Tablolar çizimin ekseninde yazılır (x burunda 0); X ve Z modele taşır, eski kokpit yerinde kalır.
import ucak_genel
from ucak_genel import *  # noqa: F401,F403

OLD = "02_Hava_Araclari/Savas_Ucaklari/Savas_06/Savas_06.blend"
X, Z = (lambda x: x + 10.78), (lambda z: z + .95)
TOP, LOW, RADOME, METAL = (.092, .116, .148), (.330, .415, .490), (.150, .172, .195), (.20, .185, .17)
ROOT, WZ = 2.15, 1.60
moved = lambda line: [(X(a), Z(b)) for a, b in line]
at3 = lambda t: [(X(a), b, Z(c)) for a, b, c in t]
lift = lambda r: (X(r[0]), *[(p[0], Z(p[1]), p[2]) for p in r[1:]])
lead = lambda y: lerp(-10.52, -15.18, (y - 2.02) / 5.16)
trail = lambda y: lerp(-15.84, -17.17, (y - 2.22) / 4.96)
wz = lambda y: lerp(1.62, 1.52, (y - ROOT) / 5.0)
ratio = lambda y: lerp(.056, .042, (y - ROOT) / 5.0)
ENG = (1.18, 1.14)          # motorun ekseni (y, z)
JET = (-18.86, .565, .50, .98)


def rows():
    out = [keel(x, zb, zt, w, zc, low=[(.38 * w, zc - .925 * (zc - zb)), (.71 * w, zc - .705 * (zc - zb)), (.92 * w, zc - .39 * (zc - zb)), (.985 * w, zc - .17 * (zc - zb))], p7=(.93 * w, zc + .37 * (zt - zc)), p8=(.71 * w, zc + .705 * (zt - zc)), p9=(.38 * w, zc + .925 * (zt - zc)))
           for x, zb, zt, w, zc in ((-.012, .945, .975, .015, .96), (-.12, .895, 1.055, .082, .975), (-.35, .825, 1.215, .195, 1.02), (-.73, .755, 1.415, .330, 1.085), (-1.24, .690, 1.615, .445, 1.150), (-1.76, .655, 1.765, .530, 1.205), (-2.28, .655, 1.885, .592, 1.255), (-2.8, .705, 2.000, .632, 1.295), (-3.3, .755, 2.085, .650, 1.315))]
    low = lambda *p: list(p)
    out += [keel(-3.87, .805, 2.125, .672, 1.330, (.612, 1.68), (.470, 1.95), (.25, 2.095), low=low((.26, .85), (.48, .985), (.61, 1.17), (.655, 1.28))), keel(-4.4, .853, 1.985, .745, 1.340, (.640, 1.66), (.530, 1.925), (.30, 1.980), low=low((.28, .90), (.50, 1.04), (.63, 1.23), (.71, 1.31))),
            keel(-5.4, .940, 2.050, .885, 1.362, (.668, 1.66), (.548, 1.985), (.30, 2.045), low=low((.30, .985), (.52, 1.12), (.65, 1.28), (.82, 1.345))), keel(-6.4, 1.015, 2.115, 1.065, 1.388, (.715, 1.69), (.558, 2.060), (.30, 2.110), low=low((.33, 1.055), (.56, 1.175), (.73, 1.315), (.99, 1.375))),
            keel(-7.0, 1.060, 2.165, 1.170, 1.402, (.750, 1.72), (.565, 2.105), (.30, 2.158), low=low((.35, 1.095), (.60, 1.200), (.82, 1.335), (1.09, 1.392))), keel(-7.5, 1.098, 2.725, 1.262, 1.413, (.800, 1.74), (.585, 2.200), (.37, 2.560), low=low((.37, 1.130), (.64, 1.225), (.90, 1.350), (1.18, 1.403)))]
    out += [slice_(-8.5, 1.170, (.44, 1.195), (.76, 1.265), (1.08, 1.360), (1.43, 1.420), (1.512, 1.428, 1.434), (.92, 1.775), (.61, 2.130), (.36, 2.420), 2.555), slice_(-9.5, 1.215, (.52, 1.230), (.92, 1.275), (1.38, 1.375), (1.78, 1.450), (1.862, 1.460, 1.466), (1.08, 1.805), (.63, 2.070), (.36, 2.310), 2.435),
            slice_(-10.12, 1.225, (.54, 1.240), (.98, 1.285), (1.45, 1.385), (1.93, 1.470), (2.010, 1.480, 1.490), (1.18, 1.815), (.65, 2.040), (.36, 2.250), 2.365), slice_(-10.5, 1.230, (.55, 1.245), (1.0, 1.290), (1.48, 1.390), (1.94, 1.480), (2.025, 1.500, 1.512), (1.24, 1.820), (.66, 2.020), (.36, 2.215), 2.325)]
    h = lambda x: max(float(half((lead(ROOT) - x) / (lead(ROOT) - trail(ROOT)), "ince")) * ratio(ROOT) * (lead(ROOT) - trail(ROOT)), .008)
    for x in (-10.70, -11.0, -11.5, -12.1, -12.8, -13.5, -14.2, -14.8, -15.3, -15.75):
        k = [-15.8, -14.0, -12.5, -11.0]
        at = lambda *v: float(np.interp(x, k, v))
        out.append(slice_(x, at(1.18, 1.21, 1.22, 1.23), (.55, at(1.19, 1.22, 1.235, 1.245)), (1.0, at(1.20, 1.25, 1.27, 1.29)), (1.5, at(1.25, 1.31, 1.35, 1.385)), (at(1.95, 1.96, 1.97, 1.97), at(1.40, 1.39, 1.42, 1.47)), (ROOT, wz(ROOT) - h(x), wz(ROOT) + h(x)),
                          (at(1.40, 1.40, 1.35, 1.28), at(1.665, 1.765, 1.805, 1.820)), (at(.80, .74, .70, .67), at(1.655, 1.795, 1.920, 2.000)), (at(.40, .37, .36, .36), at(1.665, 1.825, 2.010, 2.170)), at(1.675, 1.850, 2.095, 2.270)))
    # Kanadın arkası: motorların arasındaki güverte ve kuyruk kirişleri
    out += [slice_(-15.90, 1.18, (.55, 1.185), (1.0, 1.19), (1.6, 1.13), (2.12, 1.03), (2.36, 1.12, 1.52), (1.95, 1.585), (.80, 1.645), (.40, 1.660), 1.672, .03), slice_(-16.8, 1.18, (.55, 1.185), (1.0, 1.19), (1.6, 1.10), (2.12, 1.00), (2.37, 1.09, 1.50), (1.95, 1.560), (.80, 1.620), (.40, 1.680), 1.700, .03),
            slice_(-17.6, 1.18, (.55, 1.185), (1.0, 1.19), (1.6, 1.10), (2.12, 1.00), (2.36, 1.08, 1.47), (1.95, 1.540), (.80, 1.600), (.40, 1.700), 1.730, .03), slice_(-18.15, 1.19, (.55, 1.195), (1.0, 1.20), (1.6, 1.14), (2.08, 1.05), (2.30, 1.12, 1.42), (1.95, 1.490), (.80, 1.560), (.40, 1.710), 1.745, .03),
            slice_(-18.5, 1.20, (.55, 1.205), (1.0, 1.21), (1.6, 1.20), (1.95, 1.14), (2.12, 1.20, 1.34), (1.85, 1.40), (.80, 1.50), (.40, 1.700), 1.745, .03)]
    return [lift(r) for r in out]


CANOPY = [(-3.86, 1.90, 2.105, .06, 1.99, 2, 2), (-4.05, 1.88, 2.215, .200, 1.98, 2, 2.4), (-4.40, 1.87, 2.460, .335, 1.99, 2, 3), (-4.80, 1.88, 2.690, .425, 2.03, 2, 3.4), (-5.20, 1.90, 2.850, .468, 2.09, 2, 4), (-5.65, 1.92, 2.950, .486, 2.14, 2, 4), (-6.10, 1.95, 2.975, .487, 2.18, 2, 4),
          (-6.55, 1.98, 2.945, .474, 2.22, 2, 4), (-7.00, 2.02, 2.865, .446, 2.26, 2, 4), (-7.35, 2.08, 2.785, .415, 2.30, 2, 4), (-7.80, 2.2, 2.675, .34, 2.38, 2, 3)]
CANOPY = [(X(a), Z(b), Z(c), d, Z(e), f, g) for a, b, c, d, e, f, g in CANOPY]
SILL = moved([(-3.80, 1.97), (-4.25, 1.945), (-7.38, 2.170), (-7.45, 2.80), (-7.45, 3.6), (-3.80, 3.6)])
FRONT = moved([(-4.12, 2.12), (-4.32, 2.045), (-5.09, 2.125), (-4.72, 2.70), (-4.60, 3.4), (-4.0, 3.4)])
SIDE_ = moved([(-5.30, 2.140), (-6.42, 2.215), (-6.42, 3.4), (-4.72, 3.4), (-4.86, 2.80)])
BACK = moved([(-6.55, 2.225), (-7.12, 2.265), (-7.24, 2.85), (-7.24, 3.4), (-6.55, 3.4)])
NOSE_WELL, MAIN_WELL = (-5.35, -8.02, .285), (-11.02, -13.86, 1.70, 2.10)


def fuselage():
    table = rows()
    body, belly = Loft(table, .07, fill=2, arc=4), Loft(table, .05, fill=3, arc=4)
    dome = Bubble(CANOPY, 88, .05)
    side = lambda x: dome.at(x)[2] - .05
    xs = [X(x) for x in (-4.25, -4.6, -5.0, -5.4, -5.8, -6.2, -6.6, -7.0, -7.22)]
    hole = [(x, side(x)) for x in xs] + [(x, -side(x)) for x in xs[::-1]]
    shell, skin = cockpit_shell(body, tub(table, Z(1.70), X(-7.42), X(-3.95)), hole, X(-7.28), X(-4.12), floor=Z(1.76), deep=Z(1.85))
    a, b, w = NOSE_WELL
    c, d, y0, y1 = MAIN_WELL
    cut_wells(shell, [prism("ust", rounded([(X(a), -w), (X(a), w), (X(b), w), (X(b), -w)], .03), Z(.3), Z(1.62))] + both("ust", rounded([(X(c), y0), (X(d), y0), (X(d), y1), (X(c), y1)], .04), Z(.6), Z(1.655)))
    for s, tail in ((1, "_L"), (-1, "_R")):
        flat = [(X(a) - .003, s * .002), (X(a) - .003, s * (w - .003)), (X(b) + .003, s * (w - .003)), (X(b) + .003, s * .002)]
        Hatch("NoseDoor" + tail, belly, prism("ust", flat[::s], Z(.3), Z(1.35)), (X(-6.7), s * (w - .003), Z(1.06)), (1, 0, 0), s * 84, x=(X(b), X(a)), ribs=(.12, .37, .63, .88))
        flat = [(X(c) - .003, s * (y0 + .003)), (X(c) - .003, s * (y1 - .003)), (X(d) + .003, s * (y1 - .003)), (X(d) + .003, s * (y0 + .003))]
        Hatch("MainDoor" + tail, belly, prism("ust", flat[::s], Z(.6), Z(1.53)), (X(-12.4), s * (y0 + .003), Z(1.37)), (1, 0, 0), -s * 82, x=(X(d), X(c)), ribs=(.12, .38, .62, .88))
        for q, (y, z) in enumerate(((1.73, 1.45), (1.735, 1.55), (2.07, 1.60))):
            pipe([(X(c - .04), s * y, Z(z)), (X(-12.4), s * (y + .006), Z(z - .004)), (X(d + .04), s * y, Z(z))], (.012, .009, .014)[q], ("M_Celik", "M_Hortum", "M_InisTakimi")[q], sides=6)
        for y, z in ((.265, 1.30), (.267, 1.48)):
            pipe([(X(a - .04), s * y, Z(z)), (X(-6.7), s * y, Z(z + .004)), (X(b + .04), s * y, Z(z))], .010, "M_Celik" if s > 0 else "M_Hortum", sides=6)
    # Motorlar: kanadın altında asılı köşeli alık, arkaya doğru yuvarlanan gövde
    lip = at3([(-8.80, .60, 1.185), (-8.80, 1.40, 1.265), (-10.22, 1.62, .275), (-10.22, .72, .165)])
    box_ = lambda x, iy, oy, top, low, tilt: at3([(x, iy, top), (x, oy, top + .05), (x, oy + tilt, low + .05), (x, iy + tilt * .5, low)])
    aft = box_(-11.2, .60, 1.44, 1.32, .185, .20)
    ey, ez = ENG
    tail = [round_ring((X(-18.80), ey, Z(ez)), .600), round_ring((X(-18.0), ey, Z(ez + .005)), .620), round_ring((X(-17.0), ey, Z(ez + .01)), .632), round_ring((X(-15.8), ey, Z(1.115)), .640),
            corner_ring(box_(-14.6, .57, 1.68, 1.66, .375, .06), [.34, .34, .40, .40]), corner_ring(box_(-13.4, .58, 1.56, 1.45, .275, .13), [.14, .14, .26, .26]), corner_ring(box_(-12.2, .60, 1.48, 1.36, .205, .17), [.08, .08, .16, .16])]
    side_intake(None, lip, aft, [(box_(-11.6, .72, 1.40, 1.16, .33, .14), [.12] * 4), (box_(-13.0, .72, 1.50, 1.38, .50, .06), [.30] * 4)], [(X(-14.0), 1.14, Z(1.03), .47)], [.04, .04, .09, .09], [.03, .03, .06, .06], wall=.038, tail=tail, outer=(0, .3, .6, .85))
    for s in (1, -1):  # alığın içindeki ayarlı rampa ve yandaki ızgaralar
        hull([(X(a_), s * y, Z(z)) for a_, z in ((-8.98, 1.17), (-10.6, 1.00), (-10.6, 1.16)) for y in (.66, 1.37)], "M_HavaKanali", sym=False)
    # Kuyruktaki sivri uzantı ve motorların üstündeki kamburlar
    Shell([(X(a), Z(b), Z(c), w_, Z(m), 2.4, 2.4) for a, b, c, w_, m in ((-15.2, 1.15, 1.66, .30, 1.42), (-16.5, 1.13, 1.70, .385, 1.42), (-18.0, 1.115, 1.745, .400, 1.42), (-19.0, 1.108, 1.750, .398, 1.42), (-20.0, 1.115, 1.715, .372, 1.41), (-20.8, 1.150, 1.630, .315, 1.39), (-21.3, 1.205, 1.555, .235, 1.38), (-21.7, 1.285, 1.465, .120, 1.375), (-21.9, 1.36, 1.39, .015, 1.375))], 56, .1).solid("M_Boya")
    return body, dome, skin


def wings():
    st = lambda y, t=None: (y, (X(lead(y)), y, Z(wz(y))), (X(trail(y)), y, Z(wz(y))), t or ratio(y))
    wing = Surface([st(ROOT - .005), st(2.4), st(3.6), st(5.2), st(6.4), st(7.17)])
    wing.build([move("Slat", 2.45, 7.05, X(-11.56), X(-15.36), "on", "Flap_Ac", 22), move("Flap", 2.38, 5.22, X(-14.88), X(-16.03), clip={"Flap_Ac": 26, "Kumanda_Yatis": 26})], points=16)
    # Kanat ucundaki ray
    hull([(X(-13.90), 7.245, Z(1.51)), (X(-14.15), 7.18, Z(1.565)), (X(-14.15), 7.31, Z(1.565)), (X(-14.15), 7.18, Z(1.46)), (X(-14.15), 7.31, Z(1.46)), (X(-17.17), 7.18, Z(1.565)), (X(-17.17), 7.31, Z(1.565)), (X(-17.17), 7.18, Z(1.46)), (X(-17.17), 7.31, Z(1.46))], "M_BoyaParca", sym=False, mirror=True, bevel=.012)
    for y in (3.0, 4.6):
        x = -14.88 - (y - 2.38) * .405
        Shell([(X(x + .5), Z(1.42), Z(1.55), .03, Z(1.50), 2, 2, 0, y), (X(x + .1), Z(1.36), Z(1.58), .055, Z(1.47), 2, 2.4, 0, y), (X(x - .3), Z(1.40), Z(1.58), .05, Z(1.49), 2, 2.4, 0, y), (X(x - .5), Z(1.50), Z(1.57), .02, Z(1.54), 2, 2, 0, y)], 24, .06).solid("M_BoyaParca", mirror=True)
    sz = lambda y: Z(1.045 - .012 * (y - 2.2))
    fore = lambda y: lerp(-16.60, -19.27, (y - 2.22) / 2.64)
    aft = lambda y: lerp(-19.94, -20.20, (y - 2.15) / 2.14) if y < 4.29 else lerp(-20.20, -19.30, ((y - 4.29) / .57) ** 1.6)
    stab = Surface([(y, (X(fore(y)), y, sz(y)), (X(aft(y)), y, sz(y)), t) for y, t in ((2.385, .046), (2.8, .044), (3.5, .040), (4.29, .036), (4.5, .036), (4.68, .034), (4.80, .030), (4.855, .015))], ada=1)
    stab.whole("Stab", (X(-18.10), 2.38, sz(2.3)), (0, 1, 0), {"Kumanda_Yunuslama": 44, "Kumanda_Yatis": 15.4}, points=18, step=.4)
    lathe([(.06, -.06), (.07, 0), (.07, .05)], (X(-18.10), 2.36, sz(2.3)), "M_Celik", axis=(0, 1, 0), sides=26, mirror=True, bone="Stab_L")
    le, te = (lambda z: lerp(-14.51, -17.44, (z - 1.78) / 3.55)), (lambda z: lerp(-18.03, -18.27, (z - 1.87) / 2.6))
    fin = Surface([(Z(z), (X(a), 2.27, Z(z)), (X(b), 2.27, Z(z)), t) for z, a, b, t in ((1.42, -14.35, -17.98, .052), (1.88, le(1.88), -18.03, .050), (2.28, le(2.28), te(2.28), .048), (4.36, le(4.36), te(4.36), .042), (4.66, le(4.66), -18.28, .038), (4.80, le(4.80), -17.92, .036), (4.90, le(4.90) - .03, -17.50, .024), (4.93, -17.19, -17.36, .02))], up=SIDE, ada=3)
    fin.build([move("Rudder", Z(2.29), Z(4.36), X(-17.05), X(-17.70), clip="Kumanda_Sapma", deg=50)], points=20)
    keel_ = Surface([(Z(z), (X(a), 2.27, Z(z)), (X(b), 2.27, Z(z)), t) for z, a, b, t in ((.02, -16.60, -16.78, .03), (.15, -16.40, -17.35, .03), (.28, -16.24, -17.79, .034), (.70, -15.70, -17.80, .034), (1.12, -15.16, -17.80, .034))], up=SIDE, ada=3)
    keel_.build(points=14)
    return wing, stab, fin


def back_end():
    for s, tail in ((1, "_L"), (-1, "_R")):
        at = (X(JET[0]), s * ENG[0], Z(ENG[1]))
        kabuk.hoop([(.598, .10), (.606, .0), (.590, -.10), (.565, -.10), (.565, .10)], at, "M_NozulDikis", axis=(1, 0, 0), sides=64)
        nozzle(at, JET[1], JET[2], JET[3], suffix=tail)
        lathe([(.604, .10), (.622, .75), (.634, .75), (.616, .10)], at, "M_EgzozMetal", axis=(1, 0, 0), sides=64)


def gear():
    Leg("Main", (X(-13.62), 1.90, Z(1.38)), (X(-13.72), 2.02, Z(-.28)), .515, .36, axles=((0, -.155),), tyres=(.27,), fold=((SIDE, -92),), twist=86, thick=.105, share=.66, brace=((X(-12.4), 1.86, Z(1.50)), (X(-13.68), 1.96, Z(.62))), way=-1, travel=.10)
    Leg("Nose", (X(-7.78), 0, Z(1.38)), (X(-7.90), 0, Z(-.60)), .31, .18, axles=((0, -.04),), tyres=(-.145, .145), fold=((SIDE, -94),), thick=.075, share=.66, brace=((X(-6.7), 0, Z(1.52)), (X(-7.84), 0, Z(.50))), way=-1, travel=.085, mirror=False, steer=120)
    at = V(X(-7.86), 0, Z(.02))
    box(at.x + .03, at.x + .08, -.22, .22, at.z - .03, at.z + .03, "M_InisTakimi", bevel=.006, bone="NoseStrut")
    for y in (-.17, .17):
        lathe([(.02, -.06), (.066, -.035), (.072, .02), (.06, .014), (0, .014)], at + V(.115, y, 0), "M_InisTakimi", axis=(1, 0, 0), sides=26, bone="NoseStrut")
        lathe([(.058, .015), (.04, .025), (0, .029)], at + V(.115, y, 0), "M_InisFari", axis=(1, 0, 0), sides=24, bone="NoseStrut")


def stores():
    low = lambda y: Z(wz(y)) - .5 * ratio(y) * (lead(y) - trail(y))
    for y, x0, x1, name in ((3.95, -12.7, -15.0, "StoreIn"), (5.45, -14.0, -16.0, "StoreOut")):
        pylon(y, X(x0), X(x1), low(y) + .05, low(y) - .20, .05, .25)
        box(X(x1 - .2), X(x0 + .5), y - .05, y + .05, low(y) - .27, low(y) - .20, "M_BoyaKoyu", bevel=.01, mirror=True)
        for s, side_ in ((1, "_L"), (-1, "_R")):
            bones[name + side_] = ("Root", (X((x0 + x1) / 2), s * y, low(y) - .27))
        if name == "StoreIn":
            missile((X(-13.7), y, low(y) - .39), 3.60, .10, "StoreIn_L", "M_FuzeBeyaz", .50, front=(-.10, .34, .20), back=(-1.55, .24, .30))
        else:
            missile((X(-14.8), y, low(y) - .37), 2.93, .085, "StoreOut_L", "M_FuzeBeyaz", seeker=True, front=(1.02, .20, .17), back=(-1.24, .42, .17))
    for s, side_ in ((1, "_L"), (-1, "_R")):
        bones["StoreTip" + side_] = ("Root", (X(-15.4), s * 7.245, Z(1.45)))
    missile((X(-15.1), 7.245, Z(1.36)), 2.93, .085, "StoreTip_L", "M_FuzeBeyaz", seeker=True, front=(1.02, .20, .17), back=(-1.24, .42, .17))


def fittings(skin):
    # Kızılötesi arayıcının küresi ve kaidesi
    at = (X(-3.52), -.20, Z(2.16))
    lathe([(0, .165), (.06, .154), (.11, .123), (.145, .08), (.163, .02), (.160, -.05), (.12, -.10), (0, -.10)], at, "M_AraciCam", axis=(.55, 0, .83), sides=32)
    lathe([(.170, -.10), (.178, -.02), (.170, .012), (.150, .02), (.150, -.10)], at, "M_BoyaParca", axis=(.55, 0, .83), sides=32)
    for s in (1, -1):  # hız ölçüm boruları
        pipe([(X(-2.62), s * .60, Z(1.42)), (X(-2.55), s * .72, Z(1.41)), (X(-2.25), s * .74, Z(1.41))], .014, "M_Celik", sides=8)
        patch(skin, "yan", [(X(a), Z(b)) for a, b in ((-4.62, 1.62), (-4.62, 1.70), (-4.90, 1.71), (-4.90, 1.63))], "M_MotorIc", s, .004)
    patch(skin, "yan", [(X(a), Z(b)) for a, b in ((-8.35, 1.56), (-8.42, 1.64), (-9.0, 1.66), (-9.05, 1.57))], "M_MotorIc", -1, .004)   # topun ağzı sağdadır
    lathe([(.022, -.2), (.022, .12), (.034, .12), (.034, -.2)], (X(-8.40), -1.03, Z(1.60)), "M_Celik", axis=(1, 0, 0), sides=16)
    for x, z in ((-4.35, .87), (-8.9, 2.50)):
        sheet([(X(x), Z(z)), (X(x - .10), Z(z + (.20 if z > 1 else -.14))), (X(x - .24), Z(z + (.20 if z > 1 else -.14))), (X(x - .28), Z(z))], -.010, .010, "y", "M_BoyaKoyu", bevel=.003)
    for s, look in ((1, "M_KirmiziIsik"), (-1, "M_YesilIsik")):
        lathe([(0, .045), (.022, .03), (.026, 0), (0, 0)], (X(-14.02), s * 7.245, Z(1.51)), look, axis=(1, 0, 0), sides=16)
    lathe([(0, .05), (.03, .035), (.036, 0), (0, 0)], (X(-18.26), 2.27, Z(4.52)), "M_BeyazIsik", axis=(-1, 0, 0), sides=16)
    beacon((X(-11.9), 0, Z(2.17)), 1, .045)
    beacon((X(-9.7), 0, Z(1.225)), -1, .045)
    for y in (3.2, 4.6, 5.9, 6.9):
        x = trail(y)
        rod((X(x) + .01, y, Z(wz(y))), (X(x) - .20, y, Z(wz(y)) - .008), .004, "M_MatSiyah", end=.0015, sides=5, mirror=True)


def coat_su35(wing, stab, fin):
    drawn = drawn_lines("ucak_su35")
    ink, red, white, blue = (.02, .022, .025), (.42, .015, .015), (.66, .66, .64), (.02, .05, .24)
    def sides(c, s):
        panel_lines(c, drawn["yan"], lambda l: limits(l)[1] < X(-2.4) and limits(l)[3] < Z(2.0) and not (X(-7.6) < limits(l)[0] and limits(l)[3] > Z(1.98)), 1.2, .0044, .050)
        frame_lines(c, [X(x) for x in (-2.85, -7.6, -8.4, -9.2)], Z(.7), Z(2.4), seams=1)
        frame_lines(c, [X(x) for x in (-11.0, -11.8, -12.6, -13.4, -14.2, -15.0, -15.9, -16.7, -17.5, -18.3)], Z(.15), Z(1.35), [((X(-10.4), Z(.75)), (X(-18.7), Z(.95)), True)], seams=1)
        for x, z, w, h in ((-3.35, 1.25, .34, .26), (-3.4, 1.62, .30, .20), (-4.5, 1.15, .36, .22), (-5.6, 1.80, .30, .16), (-11.4, .62, .40, .26), (-12.9, .66, .46, .30), (-14.6, .72, .46, .30), (-16.3, .80, .50, .30)):
            hatch(c, X(x), Z(z), w, h)
        c.text("25", X(-5.95), Z(1.62), .32, red, .95)
        c.text("TEHLİKE", X(-10.7), Z(.95), .06, red, .85), c.text("KURTARMA", X(-6.6), Z(2.0), .045, ink, .8)
        for w, x, z in (("YAKIT", -12.3, .95), ("TOPRAKLAMA", -13.5, .40), ("HİDROLİK", -15.2, .55), ("DIŞ GÜÇ", -5.0, 1.08)):
            c.text(w, X(x), Z(z), .028, ink, .75)
    def top(c, s):
        panel_lines(c, drawn["ust"], lambda l: max(abs(limits(l)[2]), abs(limits(l)[3])) < 2.15 and limits(l)[1] < X(-2.4) and limits(l)[0] > X(-18.9) and not (limits(l)[1] > X(-7.6) and max(abs(limits(l)[2]), abs(limits(l)[3])) < .55), 1.2, .0044, .050)
        for k in (1, -1):
            frame_lines(c, [X(x) for x in (-15.0, -15.8, -16.6, -17.4, -18.2)], k * .62 if k > 0 else -1.75, k * 1.75 if k > 0 else -.62)
            c.text("BASMAYIN", X(-12.5), k * 1.8, .06, white, .6)
    def bottom(c, s):
        frame_lines(c, [X(x) for x in np.arange(-3.4, -18.6, -.80)], -1.75, 1.75, [((X(-3.0), .30), (X(-8.8), .42), True), ((X(-3.0), -.30), (X(-8.8), -.42), True)], seams=2)
        rng = np.random.default_rng(5)
        for k in (1, -1):
            panel_grid(c, (X(-18.2), X(-10.6), k * 1.18 - .38, k * 1.18 + .38), rng, (1.1, .40), (.42, .24), .75)
    def planform(under):
        def draw(c, s):
            for k in (1, -1):
                outline(c, wing, k)
                if not under:
                    panel_lines(c, drawn["ust"], lambda l: limits(l)[2] > 2.15 and limits(l)[0] > X(-17.2), .9, .004, .050, (lambda x, y, k=k: (k * y, x)))
                star5(c, k * 5.5, X(-14.9), .46)
        return draw
    def star5(c, x, z, r):
        for q, colour in ((1.28, red), (1.20, blue), (1.12, white), (1.0, red)):
            star(c, x, z, r * q, colour, .95)
    def tailplane(c, s):
        for k in (1, -1):
            c.groove([(k * 2.45, X(-18.6)), (k * 4.45, X(-19.55))], .004, 1.2)
            for q in (2.9, 3.4, 3.9):
                c.rivets([(k * q, stab.at(q)[0].x - .1), (k * q, stab.at(q)[1].x + .15)], .05, .0036, .28)
    def upright(c, s):
        outline(c, fin, swap=True)
        panel_lines(c, drawn["yan"], lambda l: limits(l)[2] > Z(1.8) and limits(l)[1] < X(-14.0) and limits(l)[3] < Z(4.7), 1.0, .004, .050)
        star5(c, X(-16.35), Z(3.05), .34)
        c.text("RF-95242", X(-17.0), Z(1.98), .13, white, .85)
    wave = lambda P, a, b, k: a * noise3(P * (.5, .5, 1.0), 1.4, k) + b * noise3(P, .4, k + 1)
    def under(P):  # alt yüz açık mavi: sınır dip uzantının kenarı ve motor gövdesinin yanı
        x, y, z = P[..., 0], np.abs(P[..., 1]), P[..., 2]
        line = np.interp(x, [X(-21.9), X(-18.5), X(-15.8), X(-10.5), X(-3.9), X(0)], [Z(1.33), Z(1.28), Z(1.36), Z(1.45), Z(1.27), Z(.96)])
        flat = y > 2.40                                  # kanat ve yatay kuyruk: sınır kalınlığın ortasıdır
        line = np.where(flat, np.where(x < X(-16.3), Z(1.045) - .012 * (y - 2.2), Z(1.62) - .02 * (y - ROOT)), line)
        return smooth(np.where(flat, .003, .012), np.where(flat, -.003, -.012), z - line)
    radome = lambda P: smooth(X(-2.86), X(-2.84), P[..., 0])
    solmus = lambda c_, k: tuple(k * v + .010 for v in c_)
    hot = lambda P: smooth(X(-17.95), X(-18.05), P[..., 0]) * smooth(.66, .63, np.hypot(np.abs(P[..., 1]) - ENG[0], P[..., 2] - Z(ENG[1])))
    spec = {"color": TOP, "faded": solmus(TOP, 1.15), "waves": .45, "age": .55, "rough": .46, "camo": [(LOW, solmus(LOW, 1.04), under), (RADOME, solmus(RADOME, 1.05), radome), (METAL, solmus(METAL, 1.1), hot)],
            "plumes": [((X(-8.4), -1.0, Z(1.60)), (X(-10.8), -1.25, Z(1.66)), .10, .30, .60)] + [((X(-18.0), s * ENG[0], Z(1.75)), (X(-18.8), s * ENG[0], Z(1.75)), .5, .7, .30) for s in (1, -1)],
            "wear": [((X(-5.6), s * .6, Z(1.8)), .7, .45) for s in (1, -1)] + [((X(-11.5), s * 1.2, Z(1.8)), 1.0, .35) for s in (1, -1)]}
    return {"spec": spec, "draw": {"sol": sides, "sag": sides, "ust": top, "alt": bottom, "kanat_ust": planform(False), "kanat_alt": planform(True), "stab_ust": tailplane, "stab_alt": tailplane, "dik_sol": upright, "dik_sag": upright}}


def su35(store):
    ucak_genel.start()
    interior(os.path.join(store, OLD), [((3.6, -.62, 2.4), (6.9, .62, 4.4), (0, 0, -.10), .88)], room(CANOPY))
    looks_more((.12, .142, .17), (.30, .42, .44))
    old = parts[0]
    parts.clear()
    bones["Canopy"] = ("Root", (X(-7.44), 0, Z(2.45)))
    body, dome, skin = fuselage()
    inside(old[0], body, dome)
    parts.append(old)
    canopy(dome, [(FRONT, "Root"), (SIDE_, "Canopy"), (BACK, "Canopy")], SILL, wall=.036, back=X(-5.17), rails=moved([(-5.3, 2.03), (-6.0, 2.08), (-7.2, 2.18)]))
    surfaces = wings()
    back_end()
    gear()
    stores()
    fittings(skin)
    centres = [(X(JET[0]), s * ENG[0], Z(ENG[1])) for s in (1, -1)]
    clips = {"InisTakimi_Kapa": fold_clip, "Amortisor": oleo_clip, "Nozul_Ac": lambda: nozzle_clip(None, JET[1], suffixes=("_L", "_R"), centres=centres)}
    done = lambda shape, folder, name: coat(folder, name, **coat_su35(*surfaces))
    return {"paint": done, "doors": [h.door for h in HATCHES], "clips": clips, "moves": lambda folder: write_moves(folder, clips)}


MODELS = {"SU35_01": su35}
