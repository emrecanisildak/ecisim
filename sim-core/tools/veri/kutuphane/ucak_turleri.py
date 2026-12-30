"""Sabit kanatlı türlerin değerleri. Yayımlanan sayı sayfasıyla yazılır; kaynağı olmayan her şey tahmindir.

check: ayar.json'daki değer, bu irtifada bu hızda tam gazla düz uçuş dengede olacak biçimde bulunmuştur.
"""
from ortak import FT, HP, KN, KT, LB, LBF, guess, maker, wiki

US_GALLON = 3.785411784
JET_FUEL = 0.80  # kg/L


def fighter(id, title, page, model_note, empty, area, span, length, fuel, fuel_text, engine, z, mach, g, **extra):
    t = {"id": id, "title": title, "page": page, "kind": "fighter", "gyration": "fighter", "empty": empty, "area": area, "span": span, "length": length, "fuel": fuel,
         "chord": 1.132 * area / span, "z": z, "engine": engine, "g": g, "nose_share": 0.10, "seats": ("single",), "stations": (3, 1800), "sink": 0.10,
         "note": f"Yayımlanan ölçü, kütle ve itkiyle kurulmuş, F-16 katsayılı bir uçak; {title} uçuş özellikleri değildir. {model_note}",
         "mass_source": wiki(page, f"boş {empty:g} kg"), "fuel_source": fuel_text, "wing_source": wiki(page, f"kanat {area:g} m², açıklık {span:g} m"),
         "g_source": extra.pop("g_source", wiki(page, "+9 / -3")), "check": {"mach": mach, "altitude": 11000, "tune": "tr"}, "wave": extra.pop("wave", 1.0)}
    t.update(extra)
    return t


def jet(id, title, class_, dry, wet, at, source, **extra):
    return {"type": "jet", "id": id, "title": title, "class": class_, "dry": dry, "wet": wet, "at": at, "source": source, "extra": extra}


ONE = [("motor", "Turbine")]
TWO = [("motor_sol", "Turbine_L"), ("motor_sag", "Turbine_R")]
FANS = [("motor_sol", "Fan_L"), ("motor_sag", "Fan_R")]
FANS4 = [("motor_1", "Fan2_L"), ("motor_2", "Fan1_L"), ("motor_3", "Fan1_R"), ("motor_4", "Fan2_R")]
SIDE_G = guess("+9 yayımlandı; eksi sınır benzer uçaklardan")

TYPES = [
    fighter("gripen", "JAS 39 Gripen", "Saab JAS 39 Gripen", "JAS 39C sayıları.", 6800, 30, 8.4, 14.9, 2340, wiki("Saab JAS 39 Gripen", "iç yakıt 2340 kg"),
            jet("rm12", "RM12 boyutunda art yakıcılı turbofan", "fighter", 54 * KN, 80.5 * KN, ONE, "Wikipedia, Saab JAS 39 Gripen: 54 / 80,5 kN"), 1.87, 2.0, [-3, 9], wave=0.8),
    fighter("typhoon", "Eurofighter Typhoon", "Eurofighter Typhoon", "", 11000, 51.2, 10.95, 15.96, 4500, wiki("Eurofighter Typhoon", "iç yakıt 4500 kg"),
            jet("ej200", "EJ200 boyutunda art yakıcılı turbofan", "fighter", 13500 * LBF, 20200 * LBF, TWO, "Wikipedia, Eurofighter Typhoon: 13.500 / 20.200 lbf"), 1.85, 2.35, [-3, 9], wave=0.8),
    fighter("f22", "F-22 Raptor", "Lockheed Martin F-22 Raptor", "", 19700, 78.04, 13.56, 18.92, 18000 * LB, wiki("Lockheed Martin F-22 Raptor", "iç yakıt 18.000 lb"),
            jet("f119", "F119-PW-100 boyutunda art yakıcılı turbofan", "fighter", 116 * KN, 156 * KN, TWO, "Wikipedia, Lockheed Martin F-22 Raptor: 116 / 156 kN"), 1.97, 2.25, [-3, 9],
            g_source=guess("Benzer uçakların +9 / -3 sınırı"), wave=0.95),
    fighter("f35a", "F-35A Lightning II", "Lockheed Martin F-35 Lightning II", "", 29300 * LB, 460 * FT ** 2, 35 * FT, 51.4 * FT, 18250 * LB, wiki("Lockheed Martin F-35 Lightning II", "iç yakıt 18.250 lb"),
            jet("f135", "F135-PW-100 boyutunda art yakıcılı turbofan", "fighter", 125 * KN, 191 * KN, ONE, "Wikipedia, Lockheed Martin F-35 Lightning II: 125 / 191 kN"), 1.91, 1.6, [-3, 9],
            g_source=SIDE_G, wave=1.4),
    fighter("su35", "Su-35", "Sukhoi Su-35", "", 19000, 62, 15.3, 21.9, 11500, wiki("Sukhoi Su-35", "iç yakıt 11.500 kg"),
            jet("al41f1s", "AL-41F1S boyutunda art yakıcılı turbofan", "fighter", 86.3 * KN, 137.3 * KN, TWO, "Wikipedia, Sukhoi Su-35: 86,3 / 137,3 kN"), 2.09, 2.25, [-3, 9], g_source=SIDE_G,
            stations=(4, 1500), wave=1.0),
    fighter("mirage2000", "Mirage 2000", "Dassault Mirage 2000", "3B model iki kişiliktir; sayılar tek kişilik 2000C'nindir.", 7500, 41, 9.13, 14.36, 3950 * JET_FUEL,
            wiki("Dassault Mirage 2000", "iç yakıt 3950 L; 0,80 kg/L ile"),
            jet("m53_p2", "M53-P2 boyutunda art yakıcılı turbofan", "fighter", 64.3 * KN, 95.1 * KN, ONE, "Wikipedia, Dassault Mirage 2000: 64,3 / 95,1 kN"), 2.09, 2.2, [-3, 9],
            g_source=guess("Benzer uçakların +9 / -3 sınırı"), seats=("tandem",), wave=0.8),
    fighter("fa18f", "F/A-18F Super Hornet", "Boeing F/A-18E/F Super Hornet", "Kütle tek kişilik F/A-18E'nindir.", 14552, 46.5, 13.62, 18.31, 13760 * LB,
            wiki("Boeing F/A-18E/F Super Hornet", "F/A-18F iç yakıt 13.760 lb"),
            jet("f414", "F414-GE-400 boyutunda art yakıcılı turbofan", "fighter", 13000 * LBF, 97.9 * KN, TWO, "Wikipedia, Boeing F/A-18E/F Super Hornet: 13.000 lbf / 97,9 kN"), 2.08, 1.8, [-3, 7.5],
            g_source=guess("+7,5 g sınırı; kaynakla doğrulanmadı"), seats=("tandem",), wave=1.15),
    fighter("hurjet", "TUSAŞ Hürjet", "TAI Hürjet", "Boş kütle ve iç yakıt yayımlanmadı, tahmindir.", 5900, 25, 9.5, 13.6, 2300, guess("İç yakıt yayımlanmadı; benzer uçakların yakıtı"),
            jet("f404_102", "F404-GE-102 boyutunda art yakıcılı turbofan", "fighter", 11000 * LBF, 17700 * LBF, ONE, "F404-GE-102: 11.000 / 17.700 lbf; kaynakla doğrulanmadı"), 1.95, 1.4, [-3, 8],
            g_source=maker("Hürjet tanıtım sayfaları: +8 / -3 g"), mass_source=guess("Boş kütle yayımlanmadı; T-50 sınıfı bir uçağınkinden"), wing_source=maker("TUSAŞ Hürjet sayfası: açıklık 9,5 m, kanat 25 m²"),
            seats=("tandem",), stations=(2, 900), wave=1.6),
]


def plane(id, title, page, gyration, empty, area, span, length, fuel, engine, z, chord, cl_max, cd0, check, **extra):
    t = {"id": id, "title": title, "page": page, "kind": "derivative", "gyration": gyration, "empty": empty, "area": area, "span": span, "length": length, "fuel": fuel, "engine": engine,
         "z": z, "chord": chord, "cl_max": cl_max, "cd0": cd0, "check": check,
         "note": f"Yayımlanan ölçü, kütle ve motor değeriyle kurulmuş bir uçak; {title} uçuş testiyle doğrulanmamıştır." + (" " + extra.pop("remark") if "remark" in extra else ""),
         "mass_source": extra.pop("mass_source", wiki(page, "boş ve azami kalkış kütlesi")), "fuel_source": extra.pop("fuel_source", wiki(page, "yakıt kapasitesi")),
         "wing_source": extra.pop("wing_source", wiki(page, f"kanat {area:.4g} m², açıklık {span:.4g} m"))}
    t.update(extra)
    return t


def cruise(mach, altitude, tune="critical_mach", **extra):
    return {"mach": mach, "altitude": altitude, "tune": tune, **extra}


def level(speed, altitude, tune="cd0", **extra):
    return {"speed": speed, "altitude": altitude, "tune": tune, **extra}


AIRLINER = dict(nose_share=0.07, sink=0.25, spoiler_cd=0.055, spoiler_cl=0.35, helix=0.075, rate=30, wave_peak=0.09, mach_end=1.0, v_tail=1.0, v_fin=0.085, cl_zero=0.20, cl_trim=0.45, margin=0.18, taper=0.27,
                dihedral=-0.14, body_yaw=0.09, gear_drag=0.018)

TYPES += [
    plane("a10", "A-10 Thunderbolt II", "Fairchild Republic A-10 Thunderbolt II", "fighter", 11321, 47, 17.53, 16.26, 4990,
          jet("tf34", "TF34-GE-100A boyutunda turbofan", "fan", 40.32 * KN, None, FANS, "Wikipedia, Fairchild Republic A-10 Thunderbolt II: 40,32 kN", tr=1.0), 2.0, 2.73, 1.5, 0.030, level(706 / 3.6, 300),
          takeoff=20865, sweep=0, seats=("single",), stations=(5, 1600), margin=0.12, v_tail=0.55, v_fin=0.06, helix=0.11, rate=80, feel_q=6000, flap={"deg": 20, "cl": 0.4, "cd": 0.03, "s": 4}, critical_mach=0.62, nose_share=0.09),
    fighter("mig21", "MiG-21bis", "Mikoyan-Gurevich MiG-21", "Kütle, ölçü ve motor MiG-21bis'indir. Gerçek uçağın kumandaları mekaniktir; burada uçuş bilgisayarlı F-16 kanunu kullanılır.", 5850, 23, 7.154, 14.7, 2300,
            guess("Kaynakta kapasite yok; benzer uçakların iç yakıtı"),
            jet("r25", "R-25-300 boyutunda art yakıcılı turbojet", "turbojet", 40.18 * KN, 69.58 * KN, ONE, "Wikipedia, Mikoyan-Gurevich MiG-21: 40,18 / 69,58 kN"), 1.62, 2.05, [-3, 7],
            g_source=guess("Benzer uçakların sınırı"), stations=(2, 500), alpha_max=22, wave=0.85),
    plane("t6", "T-6 Texan II", "Beechcraft T-6 Texan II", "single_prop", 4707 * LB, 177.5 * FT ** 2, 33.42 * FT, 33.33 * FT, 1200 * LB,
          {"type": "prop", "id": "pt6a_68", "title": "PT6A-68, 1100 shp", "power": 1100 * HP, "rpm": 2000, "idle_rpm": 1000, "flat_to": 4500, "diameter": 2.46, "blades": 4, "cruise": 125, "blade_mass": 6,
           "at": [("motor", "Prop")], "source": "Wikipedia, Beechcraft T-6 Texan II: 1100 shp", "prop_source": wiki("Beechcraft T-6 Texan II", "4 palli, 2,46 m")}, 1.52, 1.68, 1.5, 0.022,
          level(320 * 1.609344 / 3.6, 4500), takeoff=6500 * LB, seats=("tandem",), nose_share=0.15, margin=0.12, v_tail=0.65, v_fin=0.05, helix=0.12, rate=80, feel_q=6000, sink=0.08,
          flap={"deg": 50, "cl": 0.7, "cd": 0.06, "s": 5}, spoiler_cd=0.03, spoiler_cl=0.0, dihedral=-0.08),
    plane("l39", "L-39 Albatros", "Aero L-39 Albatros", "trainer", 3455, 18.8, 9.46, 12.13, 824,
          jet("ai25tl", "AI-25TL boyutunda turbofan", "small_fan", 16.87 * KN, None, ONE, "Wikipedia, Aero L-39 Albatros: 16,87 kN", tr=1.02), 2.00, 2.15, 1.4, 0.022, level(750 / 3.6, 5000),
          takeoff=4700, seats=("tandem",), stations=(2, 500), fuel_source=guess("Kaynakta kapasite yok; benzer eğitim uçaklarının iç yakıtı"), margin=0.10, v_tail=0.6, v_fin=0.055, helix=0.11, rate=80, feel_q=6000,
          sink=0.08, all_moving=False, flap={"deg": 44, "cl": 0.7, "cd": 0.06, "s": 5}, critical_mach=0.72),
    plane("c130j", "C-130J Super Hercules", "Lockheed Martin C-130J Super Hercules", "prop4", 75562 * LB, 1745 * FT ** 2, 132.58 * FT, 97.75 * FT, 20500,
          {"type": "prop", "id": "ae2100d3", "title": "AE 2100D3, 4637 shp", "power": 4637 * HP, "rpm": 1020, "idle_rpm": 700, "flat_to": 5000, "diameter": 4.11, "blades": 6, "cruise": 170, "blade_mass": 24,
           "at": [("motor_1", "Prop2_L"), ("motor_2", "Prop1_L"), ("motor_3", "Prop1_R"), ("motor_4", "Prop2_R")], "source": "Wikipedia, Lockheed Martin C-130J Super Hercules: 4637 shp",
           "prop_source": guess("6 pal: Wikipedia; çap 4,11 m kaynakla doğrulanmadı"), "chord": 0.085}, 3.9, 4.17, 1.6, 0.024, level(362 * KT, 6700), takeoff=164000 * LB, seats=("side", 11.0, 0.55, 3.2),
          fuel_source=guess("Kaynakta kapasite yok; sınıfına göre"), cargo=19000, nose_share=0.09, sink=0.2, v_tail=0.9, v_fin=0.06, helix=0.08, rate=35, flap={"deg": 36, "cl": 0.85, "cd": 0.09, "s": 12}, spoiler=False,
          margin=0.2, feel_q=3500, dihedral=-0.06),
    plane("c17", "C-17 Globemaster III", "Boeing C-17 Globemaster III", "jet4", 282500 * LB, 3800 * FT ** 2, 169.8 * FT, 174 * FT, 35546 * US_GALLON * JET_FUEL,
          jet("f117", "F117-PW-100 boyutunda turbofan", "fan", 40440 * LBF, None, FANS4, "Wikipedia, Boeing C-17 Globemaster III: 40.440 lbf"), 5.4, 7.7, 1.5, 0.021, cruise(0.76, 8500), takeoff=585000 * LB,
          seats=("side", 21.3, 0.65, 6.1), cargo=77000, sweep=25, fbw=True, fuel_source=wiki("Boeing C-17 Globemaster III", "35.546 galon; 0,80 kg/L ile"),
          **{**AIRLINER, "nose_share": 0.08, "dihedral": -0.08, "v_tail": 0.85}, flap={"deg": 40, "cl": 0.95, "cd": 0.10, "s": 15}),
    plane("c295", "C-295", "EADS CASA C-295", "twin_turboprop", 11000, 59, 25.81, 24.5, 7500 * JET_FUEL * 0.96,
          {"type": "prop", "id": "pw127g", "title": "PW127G, 2645 shp", "power": 2645 * HP, "rpm": 1200, "idle_rpm": 800, "flat_to": 3000, "diameter": 3.89, "blades": 6, "cruise": 125, "blade_mass": 17,
           "at": [("motor_sol", "Prop_L"), ("motor_sag", "Prop_R")], "source": "Wikipedia, EADS CASA C-295: 2645 shp", "prop_source": guess("6 palli, 3,89 m; kaynakla doğrulanmadı"), "chord": 0.08}, 2.75, 2.5, 1.7, 0.026,
          level(260 * KT, 6000), takeoff=23200, seats=("side", 9.0, 0.45, 2.3), cargo=9000, mass_source=guess("Azami kalkış 23.200 kg: Wikipedia, EADS CASA C-295; boş kütle kaynaksız"),
          wing_source=guess("Kanatçıksız açıklık 25,81 m ve alan 59 m²; kaynakla doğrulanmadı"), fuel_source=wiki("EADS CASA C-295", "7500 L"), nose_share=0.08, sink=0.15, v_tail=0.95, v_fin=0.07, helix=0.08, rate=40,
          flap={"deg": 23, "cl": 0.8, "cd": 0.07, "s": 8}, spoiler_cd=0.03, spoiler_cl=0.2, margin=0.18, feel_q=3500, dihedral=-0.06),
    plane("e7t", "E-7T Barış Kartalı", "Boeing E-7 Wedgetail", "jet2", 46606, 124.6, 34.3, 33.6, 26022 * JET_FUEL,
          jet("cfm56_7b27", "CFM56-7B27 boyutunda turbofan", "fan", 27300 * LBF, None, FANS, "CFM56-7B27: 27.300 lbf; kaynakla doğrulanmadı"), 3.0, 3.96, 1.55, 0.0215, cruise(0.82, 10700), takeoff=77564,
          seats=("side", 13.85, 0.5, 3.9), cargo=8000, sweep=25, feel_q=3500, flap={"deg": 40, "cl": 0.95, "cd": 0.10, "s": 18}, mass_source=guess("Boş 46.606 kg, azami kalkış 77.564 kg; kaynakla doğrulanmadı"),
          fuel_source=wiki("Boeing 737 Next Generation", "737-800'ün 26.022 L'si; ek depolar sayılmadı"), wing_source=guess("737-700'ün kanadı: 124,6 m², 34,3 m"), remark="Gövdesi 737-700'dür; üstündeki anten yüzgecinin etkisi tahmindir.", **{**AIRLINER, "nose_share": 0.10, "cl_trim": 0.38}),
    plane("a330_mrtt", "A330 MRTT", "Airbus A330 MRTT", "jet2", 125000, 361.6, 60.3, 58.8, 111000,
          jet("trent772b", "Trent 772B boyutunda turbofan", "fan", 316 * KN, None, FANS, "Wikipedia, Airbus A330 MRTT: 316 kN"), 4.6, 7.27, 1.55, 0.0185, cruise(0.86, 10700), takeoff=233000,
          seats=("side", 25.6, 0.55, 5.6), cargo=45000, sweep=30, fbw=True, flap={"deg": 32, "cl": 0.95, "cd": 0.09, "s": 20}, wing_source=guess("Açıklık 60,3 m: Wikipedia, Airbus A330 MRTT; alan 361,6 m² kaynakla doğrulanmadı"), **AIRLINER),
    plane("cl415", "CL-415", "Canadair CL-415", "twin_turboprop", 30000 * LB, 1080 * FT ** 2, 93.11 * FT, 20.4, 4650,
          {"type": "prop", "id": "pw123af", "title": "PW123AF, 1775 kW", "power": 1775000, "rpm": 1200, "idle_rpm": 800, "flat_to": 2000, "diameter": 3.97, "blades": 4, "cruise": 90, "blade_mass": 22,
           "at": [("motor_sol", "Prop_L"), ("motor_sag", "Prop_R")], "source": "Wikipedia, Canadair CL-415: 1775 kW", "prop_source": wiki("Canadair CL-415", "4 palli, 3,97 m"), "chord": 0.09}, 2.9, 3.6, 1.7, 0.045,
          level(359 / 3.6, 2000), takeoff=43850 * LB, seats=("side", 6.9, 0.45, 2.9), cargo=6137, nose_share=0.10, sink=0.12, v_tail=0.75, v_fin=0.07, helix=0.08, rate=40, flap={"deg": 25, "cl": 0.7, "cd": 0.07, "s": 8}, spoiler=False,
          margin=0.18, feel_q=3000, dihedral=-0.05, half_track=2.6, remark="Suya iniş ve su alma modellenmedi."),
    plane("u28a", "U-28A Draco", "Pilatus PC-12", "single_prop", 2810, 25.81, 16.28, 14.4, 1226,
          {"type": "prop", "id": "pt6a_67p", "title": "PT6A-67P, 1200 shp", "power": 1200 * HP, "rpm": 1700, "idle_rpm": 1000, "flat_to": 6000, "diameter": 2.67, "blades": 4, "cruise": 125, "blade_mass": 7,
           "at": [("motor", "Prop")], "source": "Wikipedia, Pilatus PC-12: 1200 shp", "prop_source": wiki("Pilatus PC-12", "4 palli, 2,67 m")}, 1.55, 1.72, 1.6, 0.022, level(528 / 3.6, 6000), takeoff=4740,
          seats=("side", 4.0, 0.32, 1.35), stations=None, margin=0.18, v_tail=0.9, v_fin=0.055, helix=0.09, rate=60, sink=0.08, feel_q=4000, flap={"deg": 40, "cl": 0.8, "cd": 0.07, "s": 8}, spoiler=False,
          remark="U-28A, Pilatus PC-12'nin askerî sürümüdür; sayılar PC-12 NG'nindir."),
    plane("a320", "Airbus A320", "Airbus A320 family", "jet2", 42600, 124, 35.8, 37.57, 27200 * JET_FUEL,
          jet("cfm56_5b", "CFM56-5B boyutunda turbofan", "fan", 120 * KN, None, FANS, "Wikipedia, Airbus A320 family: 98-120 kN"), 3.1, 4.19, 1.55, 0.0195, cruise(0.82, 10700), takeoff=78000, seats=("side", 16.2, 0.5, 4.0),
          cargo=16600, sweep=25, fbw=True, flap={"deg": 35, "cl": 0.95, "cd": 0.10, "s": 18}, fuel_source=wiki("Airbus A320 family", "27.200 L; 0,80 kg/L ile"), **AIRLINER),
    plane("a321", "Airbus A321", "Airbus A321", "jet2", 48100, 128, 35.8, 44.51, 30030 * JET_FUEL,
          jet("cfm56_5b3", "CFM56-5B3 boyutunda turbofan", "fan", 33000 * LBF, None, FANS, "CFM56-5B3: 33.000 lbf; kaynakla doğrulanmadı"), 3.1, 4.19, 1.55, 0.0195, cruise(0.82, 10700), takeoff=93500, seats=("side", 20.47, 0.5, 4.0),
          cargo=21000, sweep=25, fbw=True, flap={"deg": 35, "cl": 0.95, "cd": 0.10, "s": 18}, mass_source=maker("Airbus A321ceo sayfası: azami kalkış 93,5 t; boş kütle 48.100 kg ikincil kaynaktan"),
          fuel_source=maker("Airbus A321ceo sayfası: 30.030 L; 0,80 kg/L ile"), **AIRLINER),
    plane("b737_800", "Boeing 737-800", "Boeing 737 Next Generation", "jet2", 41413, 124.6, 35.79, 39.47, 26022 * JET_FUEL,
          jet("cfm56_7b26", "CFM56-7B26 boyutunda turbofan", "fan", 26300 * LBF, None, FANS, "Wikipedia, Boeing 737 Next Generation: 26.300 lbf"), 3.0, 3.96, 1.55, 0.0195, cruise(0.82, 10700), takeoff=79016,
          seats=("side", 16.9, 0.5, 3.9), cargo=17000, sweep=25, feel_q=3500, flap={"deg": 40, "cl": 0.95, "cd": 0.10, "s": 18}, fuel_source=wiki("Boeing 737 Next Generation", "26.022 L; 0,80 kg/L ile"), **AIRLINER),
    plane("b777_300er", "Boeing 777-300ER", "Boeing 777", "jet2", 167829, 436.8, 64.8, 73.86, 145538,
          jet("ge90_115b", "GE90-115B boyutunda turbofan", "fan", 115300 * LBF, None, FANS, "Wikipedia, Boeing 777: 115.300 lbf"), 4.9, 7.7, 1.55, 0.0175, cruise(0.89, 10700), takeoff=351535,
          seats=("side", 33.3, 0.55, 5.9), cargo=65000, sweep=31.6, fbw=True, flap={"deg": 30, "cl": 0.95, "cd": 0.09, "s": 22}, **AIRLINER),
    plane("b747_400", "Boeing 747-400", "Boeing 747-400", "jet4", 404600 * LB, 525, 64.44, 70.66, 216840 * JET_FUEL,
          jet("cf6_80c2", "CF6-80C2 boyutunda turbofan", "fan", 63300 * LBF, None, FANS4, "Wikipedia, Boeing 747-400: 56.500-63.300 lbf"), 5.3, 8.32, 1.5, 0.0180, cruise(0.92, 10700), takeoff=396890,
          seats=("side", 28.6, 0.55, 9.0), cargo=70000, sweep=37.5, feel_q=3500, flap={"deg": 30, "cl": 0.95, "cd": 0.10, "s": 25}, fuel_source=wiki("Boeing 747-400", "216.840 L; 0,80 kg/L ile"),
          **AIRLINER),
    plane("a380", "Airbus A380", "Airbus A380", "jet4", 285000, 845, 79.75, 72.72, 253983,
          jet("trent970", "Trent 970 boyutunda turbofan", "fan", 75152 * LBF, None, FANS4, "Wikipedia, Airbus A380: 75.152 lbf"), 6.2, 12.26, 1.55, 0.0140, cruise(0.89, 10700), takeoff=575000,
          seats=("side", 32.4, 0.55, 7.2), cargo=84000, sweep=33.5, oswald=0.88, fbw=True, flap={"deg": 33, "cl": 0.95, "cd": 0.09, "s": 28}, **AIRLINER),
    plane("atr72_600", "ATR 72-600", "ATR 72", "twin_turboprop", 13010, 61, 27.05, 27.17, 5000,
          {"type": "prop", "id": "pw127m", "title": "PW127M, 2750 shp", "power": 2750 * HP, "rpm": 1200, "idle_rpm": 800, "flat_to": 2500, "diameter": 3.93, "blades": 6, "cruise": 130, "blade_mass": 16,
           "at": [("motor_sol", "Prop_L"), ("motor_sag", "Prop_R")], "source": "Wikipedia, ATR 72: 2750 shp", "prop_source": guess("6 pal: Wikipedia, ATR 72; çap 3,93 m kaynakla doğrulanmadı"), "chord": 0.075}, 2.9, 2.35, 1.7, 0.026,
          level(510 / 3.6, 5200), takeoff=23000, seats=("side", 11.4, 0.45, 2.5), cargo=7550, nose_share=0.08, sink=0.15, v_tail=1.0, v_fin=0.075, helix=0.08, rate=40, flap={"deg": 30, "cl": 0.8, "cd": 0.07, "s": 8},
          spoiler_cd=0.02, spoiler_cl=0.2, margin=0.2, feel_q=3500, dihedral=-0.06),
    plane("cessna172", "Cessna 172", "Cessna 172", "single_prop", 1691 * LB, 174 * FT ** 2, 36.08 * FT, 27.17 * FT, 56 * US_GALLON * 0.72,
          {"type": "prop", "id": "io360_l2a", "title": "IO-360-L2A, 160 hp", "power": 160 * HP, "rpm": 2700, "idle_rpm": 700, "sfc": 0.27, "piston": True, "diameter": 1.905, "blades": 2, "cruise": 63, "blade_mass": 5,
           "fixed": 20.5, "at": [("motor", "Prop")], "source": "Wikipedia, Cessna 172: 160 hp", "prop_source": wiki("Cessna 172", "2 palli, 6 ft 3 inç, sabit hatve")}, 1.45, 1.49, 1.45, 0.030, level(124 * KT, 300),
          takeoff=2450 * LB, seats=("side", 0.55, 0.27, 1.2), nose_share=0.20, fixed_gear=True, sink=0.06, steer=12, margin=0.16, v_tail=0.7, v_fin=0.045, helix=0.08, rate=90, feel_q=1500, gear_drag=0.0, cargo=250,
          flap={"deg": 30, "cl": 0.7, "cd": 0.06, "s": 6}, spoiler=False, dihedral=-0.09, electrical=1500),
]
