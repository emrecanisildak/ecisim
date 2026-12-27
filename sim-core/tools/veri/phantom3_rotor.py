"""Phantom 3 pervanesinin katsayı tablosunu pal geometrisinden üretir: data/drone_rotor/p3_9in4.json

Yöntem ve sayılar Design.md Ek A.5'tendir: pal elemanı ve momentum kuramı, NASA/TM-2018-219758 ölçümlerine uydurulmuş
dört katsayıyla. Kullanım: python tools/veri/phantom3_rotor.py (sim-core içinden; numpy gerekir)
"""
import json

import numpy as np

R = 9.4 * 0.0254 / 2
# yarıçap oranı, pal açısı (derece), veter (inç): NASA/TM-2018-219758
GEOMETRY = np.array([
    [.159, 15.576, .868], [.208, 18.060, 1.058], [.257, 20.130, 1.192], [.281, 20.485, 1.219], [.306, 19.822, 1.199],
    [.355, 18.234, 1.119], [.404, 17.238, 1.038], [.453, 16.053, .965], [.502, 14.972, .902], [.551, 14.420, .844],
    [.600, 13.787, .790], [.649, 13.184, .743], [.698, 12.563, .695], [.747, 12.037, .648], [.796, 11.535, .600],
    [.845, 11.060, .553], [.894, 10.616, .511], [.943, 10.017, .473], [.992, 9.613, .410]])
A0, CD0, K, SLOPE, STALL = -0.1540, 0.01226, 1.1209, 5.0215, 0.3418  # ölçüme uyduruldu
KAPPA, BLADES = 1.15, 2

x = np.linspace(.16, .97, 24)
dx = x[1] - x[0]
theta = np.radians(np.interp(x, GEOMETRY[:, 0], GEOMETRY[:, 1]))
chord = np.interp(x, GEOMETRY[:, 0], GEOMETRY[:, 2]) * .0254 / R
psi = np.arange(24) * 2 * np.pi / 24


def induced(s, m):
    """Askı değerine oranla aşağı akım. s: dikey hız, m: ileri hız; ikisi de askıdaki aşağı akıma oranlı."""
    v = 1.
    for _ in range(60):
        v = .5 * v + .5 / np.sqrt(m * m + (s + v) ** 2 + 1e-6)
    if s >= 0:
        return v
    if s < -2:
        ax = -s / 2 - np.sqrt(max(s * s / 4 - 1, 0))
        return ax if m < .5 else v
    w = max(0, 1 - m)  # girdap halkası eğrisi (Leishman) ile ileri uçuş (Glauert) arasında geçiş
    return w * (1 - 1.125 * s - 1.372 * s ** 2 - 1.718 * s ** 3 - .655 * s ** 4) + (1 - w) * min(v, 2.0)


def coefficients(mu, climb):
    ct = .012
    for _ in range(200):
        vh = np.sqrt(max(ct, 1e-5) / 2)
        inflow = KAPPA * vh * induced(climb / vh, mu / vh)
        chi = np.arctan2(mu, abs(climb + inflow) + 1e-9)
        kx = 1.33 * ((1 - np.cos(chi) - 1.8 * mu * mu) / max(np.sin(chi), 1e-3)) if mu > 1e-4 else 0
        X, P = np.meshgrid(x, psi)
        ut = X + mu * np.sin(P)
        up = climb + inflow * (1 + np.clip(kx, -1, 1) * X * np.cos(P))
        phi = np.arctan2(up, np.abs(ut) + 1e-6)
        alpha = np.where(ut < 0, 0, theta - phi - A0)
        cl = np.where(alpha > STALL, SLOPE * STALL * np.exp(-(alpha - STALL) * 1.5), SLOPE * np.clip(alpha, -.25, STALL))
        cd = CD0 + K * np.maximum(alpha - .05, 0) ** 2
        u2 = ut ** 2 + up ** 2
        lift = .5 * BLADES * chord / np.pi * u2 * (cl * np.cos(phi) - cd * np.sin(phi))
        drag = .5 * BLADES * chord / np.pi * u2 * (cl * np.sin(phi) + cd * np.cos(phi)) * np.sign(ut)
        n = lift.mean(0).sum() * dx
        if abs(n - ct) < 1e-8:
            break
        ct = .7 * ct + .3 * n
    total = lambda f: float(f.mean(0).sum() * dx)
    return total(lift), total(drag * X), total(drag * np.sin(P)), total(lift * X * np.sin(P)), total(lift * X * np.cos(P))


MU = [round(0.025 * i, 4) for i in range(15)]
CLIMB = [round(-0.2 + 0.01 * i, 4) for i in range(41)]
values = [[coefficients(m, c) for c in CLIMB] for m in MU]


def grid(k):
    rows = ",\n".join("      " + json.dumps([float(f"{values[i][j][k]:.4g}") for j in range(len(CLIMB))]) for i in range(len(MU)))
    return (f'{{\n    "inputs": ["advance", "climb"],\n    "points": [{json.dumps(MU)}, {json.dumps(CLIMB)}],\n    "values": [\n{rows}\n    ]\n  }}')


SOURCE = "Design.md Ek A.5: NASA/TM-2018-219758 pal geometrisinden hesaplandı, aynı rapordaki kuvvet ve güç ölçümlerine uyduruldu"
names = ["thrust", "torque", "side_force", "roll_moment", "pitch_moment"]
sources = {"radius_m": {"status": "published", "source": "NASA/TM-2018-219758: 9,4 inç çap"},
           "inertia_kgm2": {"status": "estimated", "source": "Design.md Ek A.5: pervane ve motor rotoru birlikte"},
           **{n: {"status": "estimated", "source": SOURCE} for n in names}}
with open("data/drone_rotor/p3_9in4.json", "w", encoding="utf8", newline="\n") as out:
    out.write('{\n  "id": "p3_9in4",\n  "display_name": "Phantom 3 pervanesi, 9,4 inç",\n'
              '  "note": "tools/veri/phantom3_rotor.py üretir, elle değiştirilmez.",\n'
              f'  "radius_m": {round(R, 5)},\n  "inertia_kgm2": 5e-05,\n'
              + ",\n".join(f'  "{n}": {grid(k)}' for k, n in enumerate(names))
              + ',\n  "sources": {\n' + ",\n".join(f'    "{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in sources.items()) + "\n  }\n}\n")
