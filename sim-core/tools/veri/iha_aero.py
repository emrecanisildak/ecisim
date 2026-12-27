"""Pervaneli insansız uçakların kararlılık türevlerinden data/aero/*.json dosyalarını üretir.

Kullanım: python iha_aero.py <çıktı klasörü>

ANKA türevleri Design.md Ek A.2'dedir (hepsi tahmin). ODTÜ Taktik İHA'nınkiler Kargın (2007) tezinden alınır:
https://open.metu.edu.tr/bitstream/handle/11511/16994/index.pdf
"""
import json
import math
import sys

folder = sys.argv[1]
RAD = math.pi / 180


def lerp(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for (a, u), (b, v) in zip(table, table[1:]):
        if x <= b:
            return u + (v - u) * (x - a) / (b - a)
    return table[-1][1]


def numbers(values):
    return [round(v, 6) for v in values]


class Aero:
    def __init__(self, lift, drag_zero, drag_lift, alphas):
        self.lift, self.drag_zero, self.drag_lift, self.alphas, self.terms = lift, drag_zero, drag_lift, alphas, []

    def cl(self, degrees):
        return lerp(self.lift, degrees * RAD)

    def add(self, name, axis, scale=1, factors=(), inputs=None, points=None, values=None):
        term = {"name": name, "axis": axis}
        if scale != 1:
            term["scale"] = round(scale, 9)
        if factors:
            term["factors"] = list(factors)
        if inputs:
            term["table"] = {"inputs": inputs, "points": points, "values": values}
        self.terms.append(term)

    def by_alpha(self, name, axis, value, factors=(), scale=1):
        self.add(name, axis, scale, factors, ["alpha_deg"], [self.alphas], numbers(value(a) for a in self.alphas))

    # Kaldırma ve sürükleme rüzgâr eksenindedir; tablolar gövde eksenine çevrilir (x ileri, z aşağı).
    def polar(self):
        drag = lambda a: self.drag_zero + self.drag_lift * self.cl(a) ** 2 + 1.2 * max(0, abs(a) - 16) * RAD * abs(math.sin(a * RAD))
        self.by_alpha("cx", "x", lambda a: self.cl(a) * math.sin(a * RAD) - drag(a) * math.cos(a * RAD))
        self.by_alpha("cz", "z", lambda a: -self.cl(a) * math.cos(a * RAD) - drag(a) * math.sin(a * RAD))

    def lift_term(self, name, per_unit, factors, scale=1):
        self.by_alpha(name + "_x", "x", lambda a: per_unit * math.sin(a * RAD), factors, scale)
        self.by_alpha(name + "_z", "z", lambda a: -per_unit * math.cos(a * RAD), factors, scale)

    def drag_term(self, name, amount, factors):
        self.by_alpha(name + "_x", "x", lambda a: -amount * math.cos(a * RAD), factors)
        self.by_alpha(name + "_z", "z", lambda a: -amount * math.sin(a * RAD), factors)

    # Yere yakınken kanadın uyardığı sürükleme azalır: oran (16h/b)² / (1 + (16h/b)²), h kanadın yerden yüksekliği.
    def ground_effect(self):
        heights = [0, 0.03, 0.06, 0.1, 0.15, 0.25, 0.5, 1]
        saved = lambda h: 1 / (1 + (16 * h) ** 2)
        self.add("cx_ground", "x", inputs=["alpha_deg", "height_span"], points=[self.alphas, heights],
                 values=[numbers(self.drag_lift * self.cl(a) ** 2 * (saved(h) if h < 1 else 0) for h in heights) for a in self.alphas])

    def linear(self, axis, prefix, **scales):
        for variable, value in scales.items():
            factor = {"beta": "beta_deg"}.get(variable, variable)
            self.add(prefix + "_" + variable, axis, value * (RAD if factor.endswith("_deg") else 1), [factor])

    def save(self, name, head, sources):
        body = {"id": name, **head, "terms": self.terms, "sources": sources}
        text = "{\n" + ",\n".join(
            "  " + json.dumps(k) + ": " + ("[\n" + ",\n".join("    " + json.dumps(t, ensure_ascii=False) for t in v) + "\n  ]"
                                           if k == "terms" else json.dumps(v, ensure_ascii=False)) for k, v in body.items()) + "\n}\n"
        with open(f"{folder}/{name}.json", "w", encoding="utf-8", newline="") as f:
            f.write(text)


ALPHAS = [-20, -14, -10, -6, -4, -2, 0, 1, 2, 3, 4, 6, 8, 9, 10, 11, 12, 13, 14, 16, 18, 20, 23, 26, 30]
PRODUCED = "tools/veri/iha_aero.py üretir, elle değiştirilmez."

# ANKA -------------------------------------------------------------------------------------------------------------------
a = Aero([(-0.30, -0.70), (-0.20, -0.58), (0, 0.50), (0.165, 1.389), (0.21, 1.50), (0.27, 1.30), (0.45, 0.95)], 0.0415, 0.0225, ALPHAS)
a.polar()
a.add("cx_beta", "x", inputs=["beta_deg"], points=[list(range(-30, 31, 6))], values=numbers(-0.3 * (b * RAD) ** 2 for b in range(-30, 31, 6)))
a.drag_term("gear", 0.012, ["gear"])
a.ground_effect()
a.lift_term("clq", 7, ["q_hat"])
a.linear("m", "cm", q_hat=-8.1310)
a.by_alpha("cm", "m", lambda d: 0.20 - 1.0695 * d * RAD)
# V kuyruk: δe = (sol + sağ)/2, δr = (sol - sağ)/2. Bir yüzey takılınca iki eksen birden etkilenir.
for side, sign in (("left", 1), ("right", -1)):
    tail, wing = f"ruddervator_{side}", f"aileron_{side}"
    a.lift_term(f"cl_{tail}", 0.310 / 2, [tail + "_deg"], RAD)
    a.linear("m", "cm", **{tail + "_deg": -0.7769 / 2})
    a.linear("y", "cy", **{tail + "_deg": sign * 0.2241 / 2})
    a.linear("l", "cl", **{tail + "_deg": sign * 0.0368 / 2})
    a.linear("n", "cn", **{tail + "_deg": sign * -0.0363 / 2})
    a.linear("l", "cl", **{wing + "_deg": sign * 0.3310 / 2})
    a.linear("n", "cn", **{wing + "_deg": sign * -0.0307 / 2})
a.linear("y", "cy", beta=-0.4101)
a.linear("l", "cl", beta=-0.0465, p_hat=-0.6171, r_hat=0.1115)
a.linear("n", "cn", beta=0.0223, p_hat=-0.1497, r_hat=-0.0261)
# Tam buzlanma: kaldırmanın %20'si gider, sürükleme katsayısı 0,03 artar.
a.by_alpha("ice_x", "x", lambda d: -0.2 * a.cl(d) * math.sin(d * RAD) - 0.03 * math.cos(d * RAD), ["ice"])
a.by_alpha("ice_z", "z", lambda d: 0.2 * a.cl(d) * math.cos(d * RAD) - 0.03 * math.sin(d * RAD), ["ice"])
a.save("anka", {"display_name": "ANKA sınıfı, Design.md Ek A.2", "note": PRODUCED + " Bütün katsayılar tahmindir: girdap-kafes hesabı, sürükleme en yüksek hıza göre ayarlı. Yer etkisi ve buzlanma terimleri sonradan eklendi.",
                "area_m2": 17.34, "span_m": 17.5, "chord_m": 1.045, "valid_mach": [0, 0.35], "valid_alpha_deg": [-12, 15], "valid_beta_deg": [-20, 20]},
       {"terms": {"status": "estimated", "source": "Design.md Ek A.2"}, "area_m2": {"status": "estimated", "source": "Design.md 10.2, 3D modelden ölçüldü"},
        "span_m": {"status": "published", "source": "TUSAŞ ANKA ürün sayfası"}})

# ODTÜ Taktik İHA --------------------------------------------------------------------------------------------------------
# Tezde kanat alanı, veter ve CLα metin olarak okunamadı; doğrusal modelin matrislerinden geri hesaplandı
# (39,07 m/s, 3000 m): Lδa -> S·b, Mq -> veter, Zα -> CLα, Mα -> Cmα. Moment noktası veterin %30'u.
SLOPE, TRIM = 5.72, 2.45 * RAD
zero = 0.674 - SLOPE * TRIM
m = Aero([(-20 * RAD, -0.60), (-13 * RAD, -0.75), (-12 * RAD, zero - 12 * RAD * SLOPE), (8 * RAD, zero + 8 * RAD * SLOPE), (10 * RAD, 1.40), (12 * RAD, 1.50),
          (15 * RAD, 1.35), (20 * RAD, 1.10), (30 * RAD, 0.95)], 0.02381, 0.04175, ALPHAS)
m.polar()
m.ground_effect()
m.lift_term("clq", 6, ["q_hat"])
m.lift_term("cl_alpha_dot", 1.46, ["alpha_dot_hat"])
m.lift_term("cl_elevator", 0.39, ["elevator_deg"], RAD)
m.by_alpha("cm", "m", lambda d: 1.156 * TRIM - 1.156 * d * RAD)
m.linear("m", "cm", q_hat=-13.3, alpha_dot_hat=-4.38, elevator_deg=-1.17)
m.linear("y", "cy", beta=-0.284, p_hat=-0.038, r_hat=0.127, rudder_deg=0.31)
m.linear("l", "cl", beta=-0.029, p_hat=-0.87, r_hat=0.158, aileron_deg=0.787, rudder_deg=0.034)
m.linear("n", "cn", beta=0.049, p_hat=-0.065, r_hat=-0.065, aileron_deg=-0.024, rudder_deg=-0.114)
THESIS = "Kargın, ODTÜ yüksek lisans tezi, 2007"
m.save("odtu_iha", {"display_name": "ODTÜ Taktik İHA, Kargın (2007)", "note": PRODUCED + " Türevler tezdendir. Kanat alanı, veter, CLα ve Cmα tezdeki doğrusal modelin matrislerinden geri hesaplandı; Cm0, dengede irtifa dümeni 0 olacak biçimde seçildi.",
                    "area_m2": 2.197, "span_m": 4.3, "chord_m": 0.542, "valid_mach": [0, 0.2], "valid_alpha_deg": [-10, 12], "valid_beta_deg": [-15, 15]},
       {"terms": {"status": "published", "source": THESIS + ": kararlılık türevleri tablosu; CLα ve Cmα matrislerden"},
        "area_m2": {"status": "estimated", "source": THESIS + ": yanal matrisin Lδa teriminden"}, "span_m": {"status": "published", "source": THESIS + ", Tablo 2.1"},
        "chord_m": {"status": "estimated", "source": THESIS + ": boyuna matrisin Mq teriminden"}})
