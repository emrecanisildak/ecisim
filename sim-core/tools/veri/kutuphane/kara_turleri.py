"""Kara araçlarının değerleri. Bu tabloyu iki yer okur: kara.py (fizik verisi) ve unreal/Araclar/zirhli_uret.py (3B model).

Uzunluklar metre, x ön tekerlek ekseninden ileri artı. nose ve tail gövdenin uçlarıdır.
"""


def tracked(id, title, page, mass, width, height, wheels, contact, radius, track, half, nose, tail, engine, speed, gears, spread, crew, **extra):
    axles = [-contact * i / (wheels - 1) for i in range(wheels)]
    return dict(id=id, title=title, page=page, tracked=True, mass=mass, width=width, height=height, axles=axles, radius=radius, track=track, half=half, nose=nose, tail=tail, engine=engine, speed=speed / 3.6,
                gears=gears, spread=spread, crew=crew, steer=[0] * wheels, cg_x=axles[-1] / 2, **extra)


def wheeled(id, title, page, mass, width, height, axles, radius, half, nose, tail, engine, speed, gears, spread, crew, steer, cg_x, **extra):
    return dict(id=id, title=title, page=page, tracked=False, mass=mass, width=width, height=height, axles=axles, radius=radius, half=half, nose=nose, tail=tail, engine=engine, speed=speed / 3.6, gears=gears, spread=spread,
                crew=crew, steer=steer, cg_x=cg_x, **extra)


def diesel(id, title, power_kw, rpm, idle=700):
    return dict(id=id, title=title, power=power_kw * 1000, rpm=rpm, idle=idle)


# Koltuk: (ad, x, y, z). İlki sürücüdür.
C7 = diesel("cat_c7", "Caterpillar C7, 330 hp", 246, 2400)
FMTV_AXLES = [0, -3.9, -5.3]
TYPES = [
    tracked("m1a2", "M1A2 Abrams", "M1 Abrams", 64600, 3.66, 2.44, 7, 4.65, 0.33, 0.635, 1.42, 1.62, -6.31, dict(id="agt1500", title="AGT1500 gaz türbini, 1500 hp", power=1119000, rpm=3000, idle=900, turbine=True), 67, 4, 4.6,
            [("surucu", 0.75, 0, 1.0), ("komutan", -3.0, -0.75, 1.7), ("nisanci", -2.3, -0.75, 1.3), ("doldurucu", -2.8, 0.75, 1.6)], mass_note="M1A2 SEPv2, 71,2 kısa ton"),
    tracked("leopard2a4", "Leopard 2A4", "Leopard 2", 55200, 3.75, 2.80, 7, 4.77, 0.42, 0.635, 1.462, 1.47, -6.40, diesel("mb873", "MB 873 Ka-501, 1100 kW", 1100, 2600), 70, 4, 4.6,
            [("surucu", -0.65, -0.98, 1.0), ("komutan", -2.9, -0.6, 1.9), ("nisanci", -2.2, -0.6, 1.4), ("doldurucu", -2.87, 0.56, 1.7)], mass_note="55,2 t"),
    tracked("m60t", "M60T Sabra", "Sabra (tank)", 59000, 3.63, 3.27, 6, 4.24, 0.33, 0.711, 1.46, 1.25, -5.70, diesel("mt881_1000", "MT 881 Ka-501, 1000 hp", 746, 3000), 55, 4, 4.6,
            [("surucu", 0.35, 0, 1.2), ("komutan", -2.2, -0.75, 2.2), ("nisanci", -1.7, -0.75, 1.7), ("doldurucu", -2.1, 0.75, 1.9)], mass_note="Mk II, 59 t"),
    tracked("t72", "T-72A", "T-72", 41500, 3.59, 2.23, 6, 4.28, 0.375, 0.58, 1.395, 1.15, -5.71, diesel("v46", "V-46, 780 hp", 582, 2000, 600), 60, 7, 7.0,
            [("surucu", 0.2, 0, 0.9), ("komutan", -2.0, -0.6, 1.5), ("nisanci", -1.9, 0.6, 1.4)], mass_note="T-72A, 41,5 t"),
    tracked("t90m", "T-90M", "T-90M", 48000, 3.78, 2.22, 6, 4.28, 0.375, 0.58, 1.395, 1.15, -5.71, diesel("v92s2", "V-92S2, 1000 hp", 736, 2000, 600), 60, 7, 7.0,
            [("surucu", 0.2, 0, 0.9), ("komutan", -2.0, -0.6, 1.5), ("nisanci", -1.9, 0.6, 1.4)], mass_note="T-90 ailesi, 48 t"),
    tracked("m113", "M113", "M113 armored personnel carrier", 12300, 2.686, 2.50, 5, 2.667, 0.305, 0.381, 1.08, 0.95, -3.913, diesel("dd_6v53t", "6V53T, 275 hp", 205, 2800), 67.6, 4, 4.3,
            [("surucu", 0.05, 0.6, 1.0), ("komutan", -1.2, 0, 1.5)], mass_note="12,3 t", wheel_inertia=20, inertia=(6500, 24000, 27000), inertia_note="Design.md Ek A.6, deneme değeri"),
    tracked("m2a2", "M2A2 Bradley", "Bradley Fighting Vehicle", 25040, 3.60, 2.98, 6, 3.91, 0.305, 0.533, 1.30, 1.25, -5.30, diesel("vta903t", "VTA-903T, 600 hp", 447, 2600), 64, 4, 4.6,
            [("surucu", 0.2, 0.75, 1.0), ("komutan", -1.9, -0.45, 1.9), ("nisanci", -1.9, 0.25, 1.9)], mass_note="27,6 kısa ton"),
    tracked("bmp2", "BMP-2", "BMP-2", 14300, 3.15, 2.45, 6, 3.53, 0.32, 0.30, 1.27, 1.45, -5.285, diesel("utd20", "UTD-20/3, 300 hp", 225, 2600), 65, 5, 5.0,
            [("surucu", -0.1, 0.75, 0.9), ("komutan", -1.9, -0.35, 1.6), ("nisanci", -1.9, 0.35, 1.6)], mass_note="14,3 t"),
    tracked("t155", "T-155 Fırtına", "T-155 Fırtına", 47000, 3.40, 3.43, 6, 4.65, 0.425, 0.50, 1.43, 1.59, -5.98, diesel("mt881_735", "MT 881 Ka-500, 735 kW", 735, 2700), 65, 4, 4.6,
            [("surucu", -0.7, 1.28, 1.1), ("komutan", -3.52, -0.52, 2.2), ("nisanci", -2.9, -0.7, 1.8), ("doldurucu", -3.5, 0.55, 2.0)], mass_note="47 t"),
    # Aşağıdakilerin ölçüleri AssetStore'daki TSK modellerinden (tsk_uret.py); kütle, güç ve hız yayımlanan değerlerdir, kaynağı olmayan mass_note ve power_note içinde yazar.
    tracked("altay", "Altay", "Altay (main battle tank)", 65000, 3.90, 2.60, 7, 4.41, 0.42, 0.635, 1.50, 1.48, -6.00, diesel("dizel_1500", "V12 dizel, 1500 hp", 1119, 2700), 65, 5, 5.0,
            [("surucu", -0.3, -0.36, 0.95), ("komutan", -2.96, 0.6, 1.9), ("nisanci", -2.3, 0.6, 1.4), ("doldurucu", -2.92, -0.52, 1.7)], mass_note="65 t"),
    tracked("m60a3", "M60A3 TTS", "M60 tank", 52600, 3.63, 3.27, 6, 4.225, 0.40, 0.711, 1.46, 1.78, -5.53, diesel("avds1790", "AVDS-1790-2, 750 hp", 559, 2400), 48, 4, 4.6,
            [("surucu", 0.15, -0.36, 1.1), ("komutan", -2.17, -0.42, 2.1), ("nisanci", -1.7, -0.42, 1.7), ("doldurucu", -2.39, 0.42, 1.9)], mass_note="52,6 t"),
    tracked("zma15", "ZMA-15", "ACV-15", 14000, 2.82, 2.70, 5, 2.70, 0.355, 0.381, 1.09, 1.36, -4.15, diesel("dd_6v53t_300", "6V53T, 300 hp", 224, 2800), 65, 4, 4.3,
            [("surucu", -0.6, 0.62, 1.1), ("komutan", -1.43, 0.66, 1.6), ("nisanci", -2.51, 0.12, 1.8)], mass_note="14 t"),
    tracked("hisar_a", "HİSAR-A", "FNSS ACV-30", 29500, 2.90, 3.00, 6, 3.375, 0.355, 0.381, 1.09, 1.40, -4.93, diesel("dizel_600", "Dizel, 600 hp", 447, 2300), 65, 5, 5.0,
            [("surucu", -0.65, 0.72, 1.1), ("komutan", -2.2, 0.6, 1.6), ("nisanci", -3.0, 0.6, 1.6)], mass_note="ACV-30 gövdesi, 29,5 t; ölçüler modelden"),
    tracked("kaplan_sta", "KAPLAN STA", "FNSS Kaplan", 15000, 2.99, 3.10, 6, 3.375, 0.355, 0.381, 1.09, 1.16, -5.10, diesel("dizel_370", "Dizel, 370 hp", 276, 2600), 65, 5, 5.0,
            [("surucu", -0.75, 0.72, 1.1), ("komutan", -4.06, 0.55, 1.5), ("nisanci", -3.0, 0.4, 1.5)], mass_note="azami hız ve yükseklik yayımlandı; 15 t tahmin", power_note="kaynağı yok, sınıfına göre"),
    wheeled("btr80", "BTR-80", "BTR-80", 13600, 2.90, 2.41, [0, -1.35, -2.90, -4.40], 0.56, 1.205, 1.50, -6.15, diesel("kamaz7403", "KamAZ-7403, 260 hp", 190, 2600), 85, 5, 6.5,
            [("surucu", 0.55, 0.55, 1.1), ("komutan", 0.55, -0.55, 1.1), ("nisanci", -1.1, 0, 1.5)], [28, 20, 0, 0], -2.15, mass_note="13,6 t", tire_width=0.33),
    wheeled("m1126", "M1126 Stryker", "M1126 infantry carrier vehicle", 16470, 2.72, 2.64, [0, -1.22, -2.68, -3.90], 0.55, 1.14, 1.35, -5.60, diesel("cat_3126", "Caterpillar 3126, 260 kW", 260, 2400), 100, 6, 6.5,
            [("surucu", 0.15, 0.6, 1.1), ("komutan", -1.1, 0.35, 1.6)], [28, 19, 0, 0], -1.95, mass_note="16,47 t", tire_width=0.32),
    wheeled("m1025", "HMMWV M1025", "Humvee", 2720, 2.13, 1.83, [0, -3.30], 0.46, 0.91, 0.50, -4.07, diesel("gm_65l", "GM 6,5 L dizel", 142, 3400, 700), 113, 4, 3.3,
            [("surucu", -1.68, 0.65, 0.92), ("on_yolcu", -1.68, -0.65, 0.92), ("arka_sol", -2.45, 0.65, 0.92), ("arka_sag", -2.45, -0.65, 0.92)], [30, 0], -1.75, mass_note="boş 5200-, dolu 7700 lb; 2720 kg donanımlı araç tahmini", tire_width=0.32,
            light=True, power_note="kaynakla doğrulanmadı"),
    wheeled("cougar", "Cougar 6x6 MRAP", "Cougar (MRAP)", 17200, 2.74, 2.64, [0, -3.35, -4.75], 0.58, 1.08, 1.05, -6.03, dict(C7, id="cat_c7_cougar", title="Caterpillar C7, 243 kW", power=243000), 105, 6, 6.5,
            [("surucu", -1.10, 0.6, 1.70), ("komutan", -1.10, -0.6, 1.70)], [32, 0, 0], -2.55, mass_note="boş 17,2 t", tire_width=0.34),
    wheeled("m1083", "M1083 MTV kamyon", "Family of Medium Tactical Vehicles", 11280, 2.438, 2.83, FMTV_AXLES, 0.58, 1.02, 1.25, -6.022, C7, 94, 7, 7.5,
            [("surucu", 0.15, 0.6, 1.75), ("yolcu", 0.15, -0.6, 1.75)], [32, 0, 0], -2.25, mass_note="boş 11.280 kg", tire_width=0.36, cargo=("kasa", -4.1, 1.6, 4535)),
    wheeled("m142", "M142 HIMARS", "M142 HIMARS", 13500, 2.44, 3.18, FMTV_AXLES, 0.58, 1.02, 1.25, -5.69, dict(C7, id="cat_3116", title="Caterpillar 3116, 330 hp"), 94, 7, 7.5,
            [("surucu", 0.15, 0.6, 1.75), ("nisanci", 0.15, 0, 1.75), ("komutan", 0.15, -0.6, 1.75)], [32, 0, 0], -2.70, mass_note="13,5 t", tire_width=0.36),
    wheeled("kirpi2", "Kirpi II", "BMC Kirpi", 20825, 2.60, 3.20, [0, -4.00], 0.625, 1.13, 1.53, -5.71, diesel("isl9e_375", "Cummins ISL9e, 375 hp", 280, 2100), 105, 6, 6.5,
            [("surucu", -1.35, 0.6, 1.70), ("komutan", -1.35, -0.6, 1.70)], [32, 0], -2.15, mass_note="savaş kütlesi 20.825 kg; azami hız tahmin", tire_width=0.38),
    wheeled("vuran", "Vuran", "BMC Vuran", 19100, 2.62, 2.76, [0, -3.38], 0.60, 1.08, 1.32, -5.01, diesel("isl9e_375v", "Cummins ISL, 375 hp", 280, 2100), 110, 6, 6.5,
            [("surucu", -1.25, 0.55, 1.55), ("komutan", -1.25, -0.55, 1.55)], [32, 0], -1.80, mass_note="savaş kütlesi 19.100 kg", tire_width=0.38),
    wheeled("cobra2", "Cobra II", "Otokar Cobra II", 13500, 2.50, 2.40, [0, -3.32], 0.59, 1.02, 1.29, -4.75, diesel("dizel_360", "Dizel, 360 hp", 268, 2500), 110, 6, 6.5,
            [("surucu", -1.35, 0.5, 1.40), ("komutan", -1.35, -0.5, 1.40)], [32, 0], -1.75, mass_note="azami yüklü 13,5 t", tire_width=0.40, power_note="360 hp kaynakla doğrulanmadı"),
    wheeled("pars_alpha", "PARS ALPHA 8x8", "PARS ALPHA", 30000, 3.10, 2.57, [0, -1.48, -2.96, -4.40], 0.645, 1.255, 2.11, -5.92, diesel("dizel_710", "Dizel, 710 hp", 529, 2100), 115, 7, 7.5,
            [("surucu", -0.86, 0.62, 1.50), ("komutan", -0.96, -0.62, 1.50), ("nisanci", -3.0, 0.4, 1.7)], [28, 20, 0, 0], -2.15, mass_note="azami hız 115 km/sa yayımlandı; 30 t tahmin", tire_width=0.41, power_note="kaynağı yok, sınıfına göre"),
    wheeled("t122", "T-122 Sakarya", "T-122 Sakarya", 22200, 2.50, 3.10, [0, -4.50, -5.95], 0.62, 1.05, 1.62, -7.67, diesel("man_370", "Dizel, 370 hp", 272, 2000), 75, 7, 7.5,
            [("surucu", 0.35, 0.65, 1.85), ("komutan", 0.35, -0.65, 1.85)], [32, 0, 0], -3.10, mass_note="22,2 t", tire_width=0.39, power_note="MAN 26.372 adından"),
    wheeled("pikap", "Pikap, çift kabinli 4x4", None, 1932, 1.86, 1.96, [0, -3.10], 0.385, 0.801, 0.936, -4.315, diesel("dizel_3l_150kw", "3 L dizel, 150 kW", 150, 3600, 750), 180, 6, 5.5,
            [("surucu", -1.35, 0.38, 0.75), ("on_yolcu", -1.35, -0.38, 0.75), ("arka_sol", -2.15, 0.38, 0.8), ("arka_sag", -2.15, -0.38, 0.8)], [35, 0], -1.40, light=True, cda=1.15, inertia=(762, 4382, 4705), cg_z=0.665, drive=[True, True],
            mass_note="Design.md Ek A.6, deneme değeri", inertia_note="Design.md Ek A.6, deneme değeri", cargo=("kasa", -3.5, 0.9, 1000)),
    wheeled("kutu_kamyon", "Kapalı kasa kamyon", None, 7200, 2.33, 3.448, [0, -5.324], 0.44, 1.02, 1.254, -7.381, diesel("dizel_7l_185kw", "7 L dizel, 185 kW", 185, 2300, 650), 90, 6, 6.5,
            [("surucu", 0.05, 0.58, 1.4), ("yolcu", 0.05, -0.58, 1.4)], [40, 0], -2.35, cda=5.0, drive=[False, True], mass_note="Sınıfına göre tahmin", cargo=("kasa", -4.4, 1.7, 5500), tire_width=0.29),
]
