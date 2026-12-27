"""AH-1G ana rotor profilinin (Bell 540) ölçülmüş tablosunu data/airfoil/bell_540.json dosyasına çevirir.

Kullanım: python ah1_profil.py <çıktı.json>

Ölçüm: NASA TM-89435 (https://ntrs.nasa.gov/citations/19890004845), iki boyutlu rüzgâr tüneli. Sayılar taranmış
sayfanın görüntüsünden okundu. Ölçülen kesit %9,71 kalınlıktadır; pal %9,33 (OLS palinin sensör kaplaması yüzünden).
Tüneldeki son açıdan sonrası TAHMİNDİR: 20°'ye kadar doğrusal geçiş, sonra yassı levha
(cl = 1,1·sin2α, cd = 0,02 + 1,8·sin²α).
"""
import json
import math
import sys

# Mach: [(α°, cl, cd)]
MEASURED = {
    .338: [(0, 0, .007), (1.87, .2397, .0074), (3.61, .4674, .0080), (5.36, .6962, .0089), (7.13, .9172, .0097), (8.06, 1.0403, .0105),
           (8.95, 1.1433, .0132), (9.92, 1.2053, .0193), (10.90, 1.2177, .0457), (11.97, 1.1594, .1006)],
    .391: [(0, .0049, .0070), (1.69, .2212, .0066), (3.43, .4490, .0080), (5.24, .6842, .0097), (7.05, .9166, .0108), (7.94, 1.0090, .0145),
           (8.84, 1.0642, .0225), (9.99, 1.0865, .0454)],
    .438: [(0, .0073, .0067), (1.70, .2309, .0064), (3.53, .4625, .0073), (5.31, .6939, .0074), (7.19, .9252, .0120), (8.07, .9788, .0254),
           (8.94, 1.0072, .0373), (9.95, 1.0207, .0723), (11.01, 1.0343, .1066)],
    .49: [(0, .0096, .0060), (1.81, .2526, .0070), (3.42, .4642, .0074), (5.19, .7114, .0085), (7.09, .8991, .0184), (8.00, .9461, .0442),
          (8.95, .9720, .0714), (10.00, .9741, .0994)],
    .54: [(0, 0, .0065), (1.78, .2505, .0066), (3.61, .5084, .0070), (5.34, .7269, .0111), (7.17, .8917, .0374), (8.17, .9252, .0620)],
    .588: [(0, .005, .0065), (1.77, .2615, .0065), (3.45, .5158, .0075), (5.28, .7406, .0162), (7.17, .8763, .0459)],
    .64: [(0, .008, .0066), (1.77, .2786, .0065), (3.51, .5192, .0106), (5.27, .7482, .0349), (7.24, .8656, .0759)],
    .688: [(0, .008, .0063), (1.78, .2919, .0066), (3.49, .5523, .0220), (5.29, .7299, .0567)],
    .735: [(0, .0005, .0065), (1.71, .3068, .0121), (3.45, .5723, .0427), (4.34, .6662, .0590)],
    .785: [(-.07, .0059, .0088), (1.66, .3147, .0241), (2.54, .4884, .0377), (3.39, .6001, .0529)],
    .827: [(-.05, .0209, .0200), (1.64, .3636, .0351), (2.47, .5294, .0469), (3.44, .6248, .0694)],
    .88: [(0, 0, .0480), (1.64, .3734, .0525), (2.54, .5196, .0701)],  # α = 0 ile eksi ve artı 1,65° ortalaması
}
ALPHAS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 20, 25, 30, 40, 45, 50, 60, 70, 80, 90, 100, 110, 120, 130, 135, 140, 150, 160, 170, 180]


def plate(alpha):
    a = math.radians(alpha)
    return 1.1 * math.sin(2 * a), .02 + 1.8 * math.sin(a) ** 2


def at(points, alpha):
    if alpha == 0:
        return 0.0, points[0][2]
    if alpha >= 20:
        return plate(alpha)
    points = [(0, 0, points[0][2])] + points[1:] + [(20, *plate(20))]
    for (a0, l0, d0), (a1, l1, d1) in zip(points, points[1:]):
        if alpha <= a1:
            t = (alpha - a0) / (a1 - a0)
            return l0 + t * (l1 - l0), d0 + t * (d1 - d0)


def grid(column):
    rows = ["          [" + ", ".join(f"{at(points, a)[column]:.4g}" for a in ALPHAS) + "]" for points in MEASURED.values()]
    return ('{\n      "inputs": ["mach", "alpha_deg"],\n      "points": [\n        ' + json.dumps(list(MEASURED)) + ",\n        " +
            json.dumps(ALPHAS) + '\n      ],\n      "values": [\n' + ",\n".join(rows) + "\n      ]\n    }")


SOURCE = "NASA TM-89435, OLS/TAAT kesidi; ölçülen son açıdan (Mach'a göre 2,5-12°) sonrası yassı levha tahmini"
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as out:
    out.write(f'''{{
  "id": "bell_540",
  "display_name": "Bell 540 pal profili",
  "note": "tools/veri/ah1_profil.py üretir, elle değiştirilmez.",
  "thickness": 0.0933,
  "lift": {grid(0)},
  "drag": {grid(1)},
  "sources": {{
    "thickness": {{ "status": "published", "source": "NASA CR-3144, Table IV-1" }},
    "lift": {{ "status": "published", "source": "{SOURCE}" }},
    "drag": {{ "status": "published", "source": "{SOURCE}" }}
  }}
}}
''')
print(sys.argv[1])
