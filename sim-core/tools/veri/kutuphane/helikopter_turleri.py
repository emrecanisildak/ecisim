"""Helikopterlerin değerleri. Kaynağı olmayanlar türün dosyasında 'estimated' yazılır."""
from ortak import FT, HP, KT, LB, guess, maker, wiki

US_GALLON, JET_FUEL = 3.785411784, 0.80


def heli(id, title, page, radius, blades, chord, twist, rpm, hinge, empty, maximum, fuel, engines, engine, limit, limit_note, speed, z, cg_z, length, width, seat, drag, **extra):
    power, engine_id, engine_title, power_text = engine
    t = {"id": id, "title": title, "page": page, "radius": radius, "blades": blades, "chord": chord, "twist": twist, "rpm": rpm, "hinge": hinge, "empty": empty, "max": maximum, "fuel": fuel, "engines": engines,
         "engine": {"id": engine_id, "title": engine_title, "power": power, "source": wiki(page, power_text)}, "limit": limit, "limit_note": limit_note, "z": z, "cg_z": cg_z, "length": length, "width": width, "seat": seat,
         "drag": drag, "mass": extra.pop("mass", 0.8 * maximum), "vne": extra.pop("vne", speed * 1.12), "check": {"speed": speed, "altitude": 300, "tune": "drag"},
         "mass_source": wiki(page, "boş ve azami kalkış kütlesi"), "rotor_source": wiki(page, f"rotor çapı {2 * radius:.4g} m"), "fuel_source": wiki(page, "yakıt kapasitesi"),
         "speed_source": guess("Yayımlanan azami hızın 1,12 katı")}
    t.update(extra)
    return t


CLASS_FUEL = guess("Kaynakta kapasite yok; kaynakla doğrulanmadı")

TYPES = [
    heli("ah64d", "AH-64D Apache", "Boeing AH-64 Apache", 7.315, 4, 0.533, -9, 289, 0.038, 11387 * LB, 23000 * LB, 1108, 2, (1690 * HP, "t700_701d", "T700-GE-701D", "2 × 1690 shp"), 2110000, "2828 shp; kaynakla doğrulanmadı",
         158 * KT, 1.75, -0.1, 15.06, 1.5, (1.69, 0, 2.0), 3.0, balance=True, gunner=[2.81, 0, 1.8], tail={"blades": 4, "radius": 1.395, "chord": 0.254, "rpm": 1403}, wing=2.4, fuel_source=CLASS_FUEL,
         surfaces=[("stabilator", "horizontal", 1.04, -0.38, 3.1, 3.5, -2), ("dikey_kuyruk", "vertical", 1.0, 0.4, 3.0, 1.6, 0)]),
    heli("uh60m", "UH-60M Black Hawk", "Sikorsky UH-60 Black Hawk", 53.67 * FT / 2, 4, 0.527, -16, 258, 0.0466, 12511 * LB, 22000 * LB, 1090, 2, (1902 * HP, "t700_701d_uh60", "T700-GE-701D, UH-60M", "2 × 1902 shp"), 2535000,
         "3400 shp; kaynakla doğrulanmadı", 159 * KT, 1.83, 0.0, 15.24, 2.36, (2.55, 0.48, 1.25), 3.0, balance=True, tail={"blades": 4, "radius": 1.676, "chord": 0.247, "rpm": 1190}, cargo=1200, fuel_source=CLASS_FUEL,
         surfaces=[("stabilator", "horizontal", 0.918, -0.1, 4.2, 4.6, -2), ("dikey_kuyruk", "vertical", 0.95, 0.9, 3.0, 1.9, 0)]),
    heli("ch47f", "CH-47F Chinook", "Boeing CH-47 Chinook", 60 * FT / 2, 3, 0.8128, -12, 225, 0.015, 24578 * LB, 54000 * LB, 1080 * US_GALLON * JET_FUEL, 2, (4733 * HP, "t55_714a", "T55-GA-714A", "2 × 4733 shp"), 5593000,
         "7500 shp; kaynakla doğrulanmadı", 170 * KT, 2.3, 0.0, 15.5, 3.3, (5.93, 0.47, 2.15), 4.2, balance=True, origin=0, nose_x=8.04, tandem=True, clockwise=False, lock=9, cargo=10800, cg_x=0.1,
         second={"wash_from_main": 0.55, "wash_to_main": 0.05, "pitch_collective": 0.35, "pitch_cyclic": 0.35, "pedal_cyclic": 1.0, "speed_trim_table": [[0, 0], [20, 2.5], [40, 6], [70, 15], [90, 21]]}, forward=[-10, 10], right=[-8, 8], pedal=(-9, 9), tail_x=-6.0,
         surfaces=[("arka_kule", "vertical", 1.0, 1.8, 5.5, 1.0, 0)]),  # arka rotorun kulesi: burnu rüzgâra çeviren tek yüzey
    heli("ec135", "EC-135", "Eurocopter EC135", 5.1, 4, 0.288, -12, 395, 0.09, 1455, 2910, 560, 2, (472000, "arrius_2b2", "Arrius 2B2", "2 × 472 kW"), 616000, "2 × 308 kW; kaynakla doğrulanmadı", 254 / 3.6, 1.35, -0.1, 10.2, 1.56,
         (1.51, 0.353, 1.02), 1.0, balance=True, vne=287 / 3.6, speed_source=wiki("Eurocopter EC135", "aşılmaz hız 287 km/h"), skid=(1.95, -0.62, 1.0), belly=0.45, cargo=400, fuel_source=CLASS_FUEL,
         tail={"blades": 10, "radius": 0.5, "chord": 0.062, "rpm": 3584, "induced": 1.0, "deg": (34, -16)}, surfaces=[("yatay_kuyruk", "horizontal", 0.75, 0.1, 1.2, 5, -2), ("dikey_kuyruk", "vertical", 1.0, 0.5, 1.7, 1.5, 0)],
         remark="Kuyruktaki kapalı pervane (fenestron), çok palli küçük bir kuyruk rotoru olarak modellendi."),
    heli("as550", "AS 550 Fennec", "Eurocopter Fennec", 10.69 / 2, 3, 0.35, -12, 394, 0.04, 1220, 2250, 540 * JET_FUEL, 1, (847 * HP, "arriel_2b", "Arriel 2B", "847 shp"), 500000, "500 kW; kaynakla doğrulanmadı", 246 / 3.6, 1.2, -0.1,
         10.93, 1.6, (1.4, 0.301, 1.05), 1.0, balance=True, clockwise=True, skid=(1.9, -0.7, 1.08), belly=0.42, cargo=400, tail={"blades": 2, "radius": 0.93, "chord": 0.185, "rpm": 2088, "deg": (-10, 22)},
         surfaces=[("yatay_kuyruk", "horizontal", 0.77, 0.4, 0.9, 5, -2), ("dikey_kuyruk", "vertical", 0.98, 0.3, 1.0, 2.2, 0)], nose=0.6),
    heli("aw139", "AW139", "AgustaWestland AW139", 6.9, 5, 0.40, -12, 296, 0.045, 4050, 6400, 1568 * JET_FUEL, 2, (1142000, "pt6c_67c", "PT6C-67C", "2 × 1142 kW"), 1640000, "2200 shp; kaynakla doğrulanmadı", 310 / 3.6, 1.75, -0.1, 13.77, 2.26,
         (2.42, 0.456, 1.3), 1.6, balance=True, cargo=1500, mass_source=guess("Azami kalkış 6400 kg: Wikipedia, AgustaWestland AW139; boş kütle kaynakla doğrulanmadı"),
         tail={"blades": 4, "radius": 1.35, "chord": 0.21, "rpm": 1390}, surfaces=[("yatay_kuyruk", "horizontal", 0.98, 0.5, 2.2, 5, -2), ("dikey_kuyruk", "vertical", 1.0, 0.8, 2.4, 1.6, 0)]),
    heli("ka27", "Ka-27", "Kamov Ka-27", 7.9, 3, 0.48, -6, 272, 0.03, 6500, 12000, 2450, 2, (1660000, "tv3_117v", "TV3-117V", "2 × 1660 kW"), 2950000, "2 × 1475 kW; kaynakla doğrulanmadı", 270 / 3.6, 1.85, 0.0, 11.3, 2.5, (2.49, 0.394, 1.38), 3.0,
         balance=True, origin=0, nose_x=4.11, clockwise=True, cargo=4000, fuel_source=CLASS_FUEL, second={"wash_from_main": 0.85, "wash_to_main": 0.25, "pitch_collective": 0.0, "pitch_cyclic": 1.0, "pedal_collective": -1.0}, pedal=(-4, 4),
         surfaces=[("yatay_kuyruk", "horizontal", 1.0, 0.4, 2.0, 4, -2), ("dikey_kuyruklar", "vertical", 1.0, 0.5, 5.0, 1.4, 0)], tail_x=-6.2),
    heli("t129", "T129 ATAK", "TAI/AgustaWestland T129 ATAK", 11.9 / 2, 5, 0.40, -10, 350, 0.06, 2900, 5065, 680, 2, (1362 * HP, "cts800_4a", "CTS800-4A", "2 × 1362 shp (helis.com)"), 1650000, "2200 shp; kaynakla doğrulanmadı",
         281 / 3.6, 1.45, -0.1, 12.4, 1.25, (1.43, 0, 1.85), 1.7, balance=True, gunner=[2.68, 0, 1.4], nose_x=5.4, tail={"blades": 2, "radius": 1.16, "chord": 0.23, "rpm": 1790}, wing=2.0, fuel_source=CLASS_FUEL,
         mass_source=maker("TUSAŞ T129 ATAK teknik föyü: azami kalkış 5065 kg; boş kütle kaynaklarda 2350-2900 kg arasında"), rotor_source=maker("TUSAŞ T129 ATAK teknik föyü: rotor çapı 11,90 m"),
         surfaces=[("yatay_kuyruk", "horizontal", 0.74, -0.1, 1.9, 4.5, -2), ("dikey_kuyruk", "vertical", 1.0, 0.5, 2.2, 1.6, 0)]),
    heli("gokbey", "T625 Gökbey", "TAI T625 Gökbey", 13.2 / 2, 5, 0.42, -12, 315, 0.05, 3600, 6050, 920, 2, (1373 * HP, "cts800_4at", "CTS800-4AT", "2 × 1024 kW (airforce-technology.com)"), 1750000, "2350 shp; kaynakla doğrulanmadı",
         306 / 3.6, 1.85, -0.1, 14.2, 2.2, (2.80, 0.466, 1.35), 1.6, balance=True, nose_x=5.9, cargo=1500, fuel_source=CLASS_FUEL, tail={"blades": 4, "radius": 1.25, "chord": 0.21, "rpm": 1500},
         mass_source=guess("Azami kalkış 6050 kg: Wikipedia, TAI T625 Gökbey; boş kütle yayımlanmadı"), rotor_source=maker("TUSAŞ Gökbey sayfası: rotor çapı 13,2 m"),
         surfaces=[("yatay_kuyruk", "horizontal", 0.88, 0.2, 2.3, 5, -2), ("dikey_kuyruk", "vertical", 1.0, 0.8, 2.4, 1.6, 0)]),
]
