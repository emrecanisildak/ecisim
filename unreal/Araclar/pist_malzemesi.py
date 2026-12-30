"""Havalimanı malzemesi (ecisim.ps1 zemin): /Game/Materials/M_Airport.

Köşe verisi: UV1.x sınıf: 0 asfalt pist, 1 beton pist, 2 taksi yolu, 3 apron, 4 çim, 5 beyaz boya, 6 sarı boya, 7 omuz (boyada UV1.y 1: aprondadır),
8 kenar şeridi (UV1.y: alttaki sınıf + kenardan içeri pay, sim-host/tools/pist_kenar.py),
10 cam cephe, 11 hangar sacı, 12 beton, 13 kule camı, 20-24 ışık (beyaz, sarı, yeşil, kırmızı, mavi), 25 PAPI (UV1.y birim no).
UV0 metredir. Pistte UV0 boyuna ve eksenden uzaklık, UV1.y boy + en / 1000'dir (sim-host/tools/pist.py): zemin işaretleri,
lastik izi ve derzler buradan, pikselin boyuna göre süzülerek çizilir; uzakta da titremeden görünür.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from aktarim import uzakta
from malzemeler import Graph, P, edit, library

YUZEY = "/Game/Surfaces"
OT = "/Game/Brushify/Materials/Landscape/Textures/Grass"
GECE = "/Game/Materials/MPC_AISimNight"
HAVA = "/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters"

# KAP: yarı eni y olan çizginin, eni b olan pikselde kapladığı pay
SINIF = """
float c = floor(C + 0.5), pay = 1.0;
if (c == 8.0) { c = floor(K); pay = saturate((K - c - 0.01) / 0.98); }
"""

ORTAK = SINIF + """
#define KAP(x, y, b) saturate((min((x) + (b) * 0.5, y) - max((x) - (b) * 0.5, -(y))) / max(b, 1e-3))
#define DERZ(x, ara, yari, b) KAP((frac((x) / (ara) + 0.5) - 0.5) * (ara), yari, b)
float2 m = UV, b = max(fwidth(m), 0.002);
float2 ki = floor(m / 0.9), kf = frac(m / 0.9); kf = kf * kf * (3.0 - 2.0 * kf);
#define KARMA(p) frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453)
float boya = 0.0, lastik = 0.0;
[branch] if (c < 1.5) {
    float L = floor(K + 0.0005), W = frac(K + 0.0005) * 1000.0, d = min(m.x, L - m.x), y = abs(m.y);
    // eşik şeritleri, eksen, kenar, konma bölgesi ve hedef noktası
    float n = W >= 58.0 ? 8.0 : W >= 43.0 ? 6.0 : W >= 28.0 ? 4.0 : W >= 21.0 ? 3.0 : 2.0, sw = min(1.8, (W - 6.0) / (4.0 * n));
    float sira = clamp(floor((y - 3.0) / (2.0 * sw)), 0.0, n - 1.0);
    boya = KAP(d - 21.0, 15.0, b.x) * KAP(y - 3.0 - sw * 0.5 - sira * 2.0 * sw, sw * 0.5, b.y);
    float eksen = KAP((frac((d - 84.0) / 50.0) - 0.3) * 50.0, 15.0, b.x) * step(84.0, d) * KAP(m.y, W >= 30.0 ? 0.45 : 0.22, b.y);
    float kenar = W >= 30.0 ? KAP(y - W * 0.5 + 0.95, 0.45, b.y) * step(1.0, d) : 0.0;
    boya = max(boya, max(eksen, kenar));
    if (L >= 1200.0 && W >= 28.0) {
        float hedef = L >= 2400.0 ? 400.0 : 300.0, hb = L >= 2400.0 ? 22.5 : 15.0;
        boya = max(boya, KAP(d - hedef - 22.5, hb, b.x) * KAP(y - W * 0.25, min(4.5, W * 0.09), b.y));
        float g = clamp(floor(d / 150.0), 1.0, 6.0), adet = g < 2.5 ? 3.0 : g < 4.5 ? 2.0 : 1.0;
        if (abs(g * 150.0 - hedef) >= 60.0 && g * 150.0 < L * 0.5 - 150.0) {
            float s = clamp(floor((y - W * 0.14 + 0.6) / 3.0), 0.0, adet - 1.0);
            boya = max(boya, KAP(d - g * 150.0 - 11.25, 11.25, b.x) * KAP(y - W * 0.14 - s * 3.0 - 0.9, 0.9, b.y));
        }
    }
    // Lastik izi: konma bölgesinde, ana iniş takımlarının geçtiği iki kolda boyuna çizgiler
    float2 t = float2(m.x / 38.0, m.y / 0.28); float2 ti = floor(t), tf = frac(t); tf = tf * tf * (3.0 - 2.0 * tf);
    float cz = lerp(lerp(KARMA(ti), KARMA(ti + float2(1, 0)), tf.x), lerp(KARMA(ti + float2(0, 1)), KARMA(ti + float2(1, 1)), tf.x), tf.y);
    cz = lerp(0.5, cz, saturate(1.5 - b.y / 0.4));
    float boyuna = exp(-pow((d - 430.0) / 210.0, 2.0)) + 0.22 * exp(-pow((d - 900.0) / 500.0, 2.0));
    float enine = exp(-pow((y - 3.6) / 2.2, 2.0)) + 0.35 * exp(-pow(y / 6.5, 2.0));
    lastik = saturate(boyuna * enine * lerp(0.35, 1.25, cz)) * 0.78;
}
// eskime: geniş lekeler
float2 li = floor(m / 14.0), lf = frac(m / 14.0); lf = lf * lf * (3.0 - 2.0 * lf);
float leke = lerp(lerp(KARMA(li), KARMA(li + float2(1, 0)), lf.x), lerp(KARMA(li + float2(0, 1)), KARMA(li + float2(1, 1)), lf.x), lf.y);
#define GURULTU(o, p) { float2 q_ = (p), i_ = floor(q_), f_ = q_ - i_; f_ = f_ * f_ * (3.0 - 2.0 * f_); \\
    o = lerp(lerp(KARMA(i_), KARMA(i_ + float2(1, 0)), f_.x), lerp(KARMA(i_ + float2(0, 1)), KARMA(i_ + float2(1, 1)), f_.x), f_.y); }
// Betonun kullanım izleri: yağ damlası, dönen tekerin yayı, çatlak, derzden çıkan ot
float yag = 0.0, iz = 0.0, catlak = 0.0, ot = 0.0, genis = 0.022, dolgu = 1.0;
float2 plak = c == 1.0 ? float2(5.0, 4.5) : float2(6.0, 6.0), pl = floor(m / plak), pi = m - pl * plak;
[branch] if (c == 1.0 || c == 3.0) {
    float n1, n2, n3, px = max(b.x, b.y);
    GURULTU(n1, m / 0.55) GURULTU(n2, m / 2.3) GURULTU(n3, m / 19.0)
    n1 = lerp(0.5, n1, saturate(1.6 - px / 0.4)); n2 = lerp(0.5, n2, saturate(1.6 - px / 1.6));
    dolgu = lerp(0.25, 1.0, smoothstep(0.25, 0.6, n2)); genis = lerp(0.014, 0.045, n1 * n2 * 1.6);
    float derzde = min(min(pi.x, plak.x - pi.x), min(pi.y, plak.y - pi.y));
    ot = (1.0 - smoothstep(0.02, 0.05 + 0.16 * n1, derzde)) * smoothstep(0.62, 0.82, n3 * 0.75 + n1 * 0.35) * smoothstep(0.42, 0.62, n1 * 0.6 + n2 * 0.4) * saturate(1.5 - px / 0.25);
    float kp = KARMA(pl + 31.7);
    if (c == 1.0) ot *= 0.8 * smoothstep(0.26, 0.42, abs(m.y) / max(frac(K + 0.0005) * 1000.0, 1.0));   // pistin ortası temiz tutulur
    if (kp > 0.86) {                                                              // plakayı kesen kılcal çatlak
        float a = 6.283 * KARMA(pl + 12.3);
        float u = dot(pi - plak * (0.35 + 0.3 * KARMA(pl + 5.9)), float2(cos(a), sin(a))) + (n1 - 0.5) * 0.22 + (n2 - 0.5) * 0.9;
        catlak = KAP(u, 0.008, px) * saturate(1.5 - px / 0.12);
    }
    if (c == 3.0) {
        float2 s = m / 11.0, si = floor(s), sp = (s - si - 0.3 - 0.4 * float2(KARMA(si + 3.1), KARMA(si + 9.7))) * 11.0;
        float r = 0.35 + 1.5 * pow(KARMA(si + 5.5), 2.0);
        yag = (1.0 - smoothstep(r * 0.25, r, length(sp) + (n1 - 0.5) * 0.7 + (n2 - 0.5) * 0.8)) * step(0.62, KARMA(si + 1.7)) * (0.3 + 0.7 * KARMA(si + 4.4));
        s = m / 1.7; si = floor(s); sp = (s - si - 0.2 - 0.6 * float2(KARMA(si + 2.1), KARMA(si + 7.7))) * 1.7;
        yag = max(yag, (1.0 - smoothstep(0.02, 0.05 + 0.10 * KARMA(si + 8.3), length(sp))) * step(0.80, KARMA(si + 6.1)) * saturate(1.5 - px / 0.12) * 0.6);
        for (int k = 0; k < 2; ++k) {                                              // park yerine dönen uçağın teker izi
            s = m / 83.0 + k * 0.5; si = floor(s); sp = (s - si - 0.35 - 0.3 * float2(KARMA(si + 1.3 + k), KARMA(si + 8.9 + k))) * 83.0;
            float R = 16.0 + 20.0 * KARMA(si + 2.7 + k), d = length(sp), yay = smoothstep(-0.2, 0.6, sin(atan2(sp.y, sp.x) + 6.283 * KARMA(si + 4.1 + k)));
            iz = max(iz, (KAP(d - R, 0.17, px) + KAP(d - R - 0.55, 0.17, px) + 0.7 * KAP(d - R - 5.2, 0.15, px)) * yay * smoothstep(0.25, 0.7, n2) * 0.5);
        }
    }
}
// Kaplamanın kenarı: toprak ve ot içeri yürür, sınır girintili çıkıntılıdır
float kenar = 0.0, kuru = 0.5;
[branch] if (pay < 1.0) {
    float k1, k2, k3, px = max(b.x, b.y), ice = pay * 2.4;
    GURULTU(k1, m / 0.21) GURULTU(k2, m / 0.9) GURULTU(k3, m / 6.5)
    k1 = lerp(0.5, k1, saturate(1.6 - px / 0.15)); k2 = lerp(0.5, k2, saturate(1.6 - px / 0.7));
    float sinir = 0.22 + 1.9 * k3 * (0.35 + 1.1 * k2) * k3 * 1.5 + 0.55 * (k1 - 0.5);
    kenar = smoothstep(-0.10, 0.10 + px * 0.5, sinir - ice); kuru = 0.55 * k1 + 0.45 * k2;
    kenar = max(kenar, 0.45 * smoothstep(1.0, 0.0, ice / 1.6) * k2);                // önünde ince toz
}
"""

# Kar: pist ve taksi yolu küreklenmiştir, rüzgâr üstünden ince şeritler geçirir; omuz yarı, çim ve çatı tam örtülüdür.
KAR = """
float acilan = c <= 2.0 ? 0.97 : c == 3.0 ? 0.82 : c == 5.0 || c == 6.0 ? 0.92 : c == 7.0 ? 0.50 : c == 4.0 || c == 11.0 || c == 12.0 ? 0.0 : 0.6, ortu = 0.0;
[branch] if (Kar > 0.001) {
    float y1, y2;
    GURULTU(y1, m / 1.9) GURULTU(y2, float2(m.x * 0.8 + m.y * 0.6, m.y * 0.8 - m.x * 0.6) / float2(24.0, 4.5))
    acilan *= saturate(0.25 + pay * 1.6);
    float yuk = 0.45 * y1 + 0.55 * y2, yari = 0.12 + 0.3 * saturate(max(b.x, b.y) / 3.0);
    ortu = smoothstep(yuk - yari, yuk + yari, 1.12 * Kar - 1.05 * acilan) * lerp(0.05, 1.0, saturate((NZ - 0.55) / 0.3));
}
float islak = max(saturate(Islak) * (1.0 - Kar), 0.45 * Kar * acilan * step(c, 7.5));
"""

RENK = ORTAK + KAR + """
float ince = lerp(lerp(KARMA(ki), KARMA(ki + float2(1, 0)), kf.x), lerp(KARMA(ki + float2(0, 1)), KARMA(ki + float2(1, 1)), kf.x), kf.y);
ince = lerp(0.5, ince, saturate(1.5 - max(b.x, b.y)));
float3 L3 = float3(0.3, 0.59, 0.11);
float bt = lerp(1.0, dot(Con, L3) / 0.608, 0.8), as = lerp(1.0, dot(Asp, L3) / 0.083, 0.8);
float3 asfalt = float3(0.098, 0.096, 0.092) * as * lerp(0.82, 1.20, leke) * lerp(0.94, 1.06, ince);
// plakalar şerit şerit dökülür: aynı günün şeridi aynı tondadır, sonradan yenilenen plaka ayrı durur
float yeni = KARMA(pl + 7.7), serit = KARMA(float2(floor(pl.x / 5.0), pl.y));
float ton = lerp(1.0, 0.86 + 0.13 * KARMA(pl) + 0.15 * serit + (yeni > 0.975 ? 0.24 : yeni < 0.03 ? -0.17 : 0.0), saturate(1.4 - max(b.x, b.y) / 5.0));
float3 beton = float3(0.292, 0.280, 0.252) * bt * ton * lerp(0.84, 1.12, leke) * lerp(0.94, 1.06, ince);
float derz = max(DERZ(m.x, plak.x, genis, b.x), DERZ(m.y, plak.y, genis, b.y)) * dolgu;
float kir = max(DERZ(m.x, plak.x, 0.16, b.x + 0.2), DERZ(m.y, plak.y, 0.16, b.y + 0.2));
beton *= (1.0 - 0.72 * derz) * (1.0 - 0.20 * kir) * (1.0 - 0.6 * catlak);
beton = lerp(beton, float3(0.050, 0.047, 0.043), saturate(0.72 * yag + 0.55 * iz));
beton = lerp(beton, lerp(float3(0.230, 0.190, 0.110), float3(0.120, 0.125, 0.055), ince), ot);
float3 col = asfalt;
if (c == 1.0 || c == 12.0) col = beton;
else if (c == 2.0) col = asfalt * 1.12;
else if (c == 3.0) col = beton * 0.92;
else if (c == 4.0) { float l = dot(Grs, L3); col = lerp(l.xxx, Grs, 0.85) * float3(0.9, 0.88, 0.72); }
else if (c == 5.0) col = lerp(float3(0.70, 0.70, 0.67), asfalt, 0.12 + 0.35 * saturate(ince * 2.0 - 1.1));
else if (c == 6.0) col = lerp(float3(0.66, 0.44, 0.045), asfalt, 0.12 + 0.35 * saturate(ince * 2.0 - 1.1));
else if (c == 7.0) col = asfalt * 0.86;
else if (c == 10.0) {
    float2 g = frac(UV / float2(1.6, 3.9));
    col = lerp(float3(0.06, 0.09, 0.12), float3(0.55, 0.57, 0.60), (g.x < 0.05 || g.y < 0.07) ? 1.0 : 0.0);
}
else if (c == 11.0) col = float3(0.46, 0.48, 0.49) * (0.88 + 0.12 * sin(UV.x * 31.4)) * lerp(0.85, 1.08, leke);
else if (c == 13.0) col = float3(0.03, 0.06, 0.08);
else if (c >= 20.0) col = float3(0.24, 0.17, 0.05);                // lamba gövdesi sarı boyalıdır
if (c < 1.5) {
    float asinma = 0.10 + 0.40 * saturate(ince * 2.0 - 1.0) + 0.55 * lastik;
    col = lerp(col, lerp(float3(0.72, 0.72, 0.69), col, saturate(asinma)), boya);
    col = lerp(col, float3(0.030, 0.029, 0.028), lastik * (1.0 - 0.35 * boya));
}
col = lerp(col, lerp(float3(0.255, 0.210, 0.148), float3(0.415, 0.360, 0.260), smoothstep(0.25, 0.75, kuru)) * lerp(1.0, dot(Grs, L3) / 0.194, 0.8), kenar);
return lerp(col * lerp(1.0, c < 9.0 || c == 12.0 ? 0.55 : 0.8, islak), lerp(float3(0.86, 0.885, 0.925), float3(0.62, 0.615, 0.61), acilan * 0.6), ortu);
"""

PURUZ = ORTAK + KAR + """
float r = 0.3;
if (c <= 3.0 || c == 7.0 || c == 12.0) r = lerp(0.78, 0.96, saturate(R)) - 0.22 * lastik - 0.12 * boya - 0.34 * yag - 0.15 * iz;
else if (c == 4.0) r = 0.95;
else if (c == 5.0 || c == 6.0) r = 0.6;
else if (c == 10.0 || c == 13.0) r = 0.06;
else if (c == 11.0) r = 0.42;
r = lerp(r, 0.95, kenar);
return lerp(lerp(r, c < 9.0 ? 0.08 + 0.35 * leke : r * 0.6, islak), 0.7, ortu);
"""

NORMAL = SINIF + """
float3 n = float3(0, 0, 1);
if (c == 0 || c == 2 || c == 5 || c == 6 || c == 7) n = NA;
else if (c == 1 || c == 3 || c == 12) n = NC;
else if (c == 4) n = NG;
return lerp(float3(0, 0, 1), n, (c == 5 || c == 6 ? 0.4 : 0.8) * (1.0 - 0.8 * saturate(Islak)));
"""

ISIK = SINIF + """
float3 e = 0;
if (c == 20) e = float3(1.0, 0.93, 0.80);
else if (c == 21) e = float3(1.0, 0.70, 0.20);
else if (c == 22) e = float3(0.15, 1.0, 0.30);
else if (c == 23) e = float3(1.0, 0.08, 0.04);
else if (c == 24) e = float3(0.10, 0.25, 1.0);
else if (c == 25) {                                        // süzülüş açısına göre beyaz ya da kırmızı: 3,5 / 3,17 / 2,83 / 2,5 derece
    float3 v = normalize(-Rel), up = normalize(Cam + float3(0, 0, 637100000.0));
    e = degrees(asin(clamp(dot(v, up), -1.0, 1.0))) > 3.5 - K * 0.3333 ? float3(1.0, 0.95, 0.9) : float3(1.0, 0.05, 0.02);
}
e *= lerp(GunduzIsik, GeceIsik, saturate(Gece));
if (Gece > 0.001) {                                        // apron projektörleri, terminal camı, kule kabini
    float3 wp = Rel + Cam;
    [branch] if (c == 3 || ((c == 5 || c == 6) && K > 0.5)) {
        // 24 m'lik direkler: ışık yüzeyin kendi rengiyle döner; her direğin yeri, gücü ve tonu ayrı, birkaçı sönük
        float2 s = UV / float2(64.0, 52.0), si = floor(s);
        float3 isik = 0;                                      // kameranın yakınında gerçek ışık (TRLamps)
        for (int a = -1; a <= 1; ++a) for (int o = -1; o <= 1; ++o) {
            float2 d = si + float2(a, o);
            uint h = ((uint)((int)d.x + 4096) * 73856093u) ^ ((uint)((int)d.y + 4096) * 19349663u);      // lamba.py aynı sayıları üretir
            h ^= h >> 13; h *= 0x5bd1e995u; h ^= h >> 15;
            float k1 = (h & 1023u) / 1024.0, k2 = ((h >> 10) & 1023u) / 1024.0, k3 = ((h >> 20) & 1023u) / 1024.0;
            float3 yon = float3((d + 0.5 + (float2(k2, k3) - 0.5) * 0.45 - s) * float2(64.0, 52.0), 24.0);
            float u = length(yon), guc = k1 < 0.10 ? 0.06 : 0.55 + 0.65 * k2;
            isik += lerp(float3(1.0, 0.76, 0.46), float3(0.93, 0.97, 1.0), step(0.35, k3)) * guc * pow(24.0 / u, 2.3) * saturate(dot(Nrm, yon / u) * 1.15);
        }
        e += Renk * (isik * Uzak + float3(0.035, 0.037, 0.042)) * 0.60 * lerp(0.45, 1.0, pay) * Gece;
    }
    if (c == 2) e += Renk * float3(1.0, 0.85, 0.6) * 0.09 * Gece;
    if (c == 10) {                                         // camlar 1,5 m'lik kayıtlı; bölümlerin bir kısmı karanlık
        float px = fwidth(UV.x) / 1.5, goz = UV.x / 1.5, k = frac(sin(dot(float2(floor(goz), floor(wp.z / 400.0)), float2(12.9898, 78.233))) * 43758.5453);
        float bol = frac(sin(floor(UV.x / 7.5) * 37.719 + floor(wp.x / 4000.0) * 3.1) * 9631.7);
        float cam = lerp(smoothstep(0.03, 0.06 + px, min(frac(goz), 1.0 - frac(goz))), 0.9, saturate(px * 2.0));
        e += lerp(float3(1.0, 0.80, 0.56), float3(0.90, 0.96, 1.0), step(0.6, bol)) * cam * lerp(0.05, 0.45 + 0.75 * k, step(0.35, bol)) * Gece;
    }
    if (c == 13) e += float3(0.8, 0.95, 1.0) * 3.0 * Gece;
}
return e;
"""


def main():
    yol = "/Game/Materials/M_Airport"
    m = unreal.load_asset(yol)  # bölümdeki karo katmanı bu varlığa bağlıdır: silinmez, içi yenilenir
    edit.delete_all_material_expressions(m)
    g = Graph(m)

    def olcu(kume, ad):
        return g.node("CollectionParameter", collection=unreal.load_asset(kume), parameter_name=ad)

    uv, veri = g.node("TextureCoordinate"), g.node("TextureCoordinate", coordinate_index=1)
    sinif, ek = g.node("ComponentMask", {"": veri}, r=True, g=False, b=False, a=False), g.node("ComponentMask", {"": veri}, r=False, g=True, b=False, a=False)
    olcek = g.code("return UV / 4.0;", 2, UV=uv)
    doku = {}
    for ad, ornek in (("Asp", YUZEY + "/yol_asfalt/Asphalt033/T_Asphalt033_%s"), ("Con", YUZEY + "/beton/Concrete046/T_Concrete046_%s"), ("Grs", None)):
        for tur, tip in (("Color", "COLOR"), ("Normal", "NORMAL")):
            varlik = ornek % tur if ornek else OT + ("/T_GrassDry_Detail_D" if tur == "Color" else "/T_Grass_Detail_N")
            doku[ad + tur] = g.node("TextureSampleParameter2D", {"UVs": olcek}, parameter_name="D" + ad + tur, texture=unreal.load_asset(varlik),
                                    sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + tip), sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    puruz = g.node("TextureSampleParameter2D", {"UVs": olcek}, parameter_name="DAspRough", texture=unreal.load_asset(YUZEY + "/yol_asfalt/Asphalt033/T_Asphalt033_Roughness"),
                   sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    islak, gece = olcu(HAVA, "Wet"), olcu(GECE, "Night")
    kar = {"Kar": olcu(HAVA, "Snowy"), "NZ": g.node("ComponentMask", {"": g.node("VertexNormalWS")}, r=False, g=False, b=True, a=False)}
    renk = g.code(RENK, 3, C=sinif, K=ek, UV=uv, Asp=(doku["AspColor"], "RGB"), Con=(doku["ConColor"], "RGB"), Grs=(doku["GrsColor"], "RGB"), Islak=islak, **kar)
    g.out(renk, P.MP_BASE_COLOR)
    g.out(g.code(PURUZ, 1, C=sinif, K=ek, UV=uv, R=(puruz, "R"), Islak=islak, **kar), P.MP_ROUGHNESS)
    g.out(g.code("return floor(C + 0.5) == 11.0 ? 0.6 : 0.0;", 1, C=sinif), P.MP_METALLIC)
    normal = g.code(NORMAL, 3, C=sinif, K=ek, NA=(doku["AspNormal"], "RGB"), NC=(doku["ConNormal"], "RGB"), NG=(doku["GrsNormal"], "RGB"), Islak=islak)
    g.out(normal, P.MP_NORMAL)
    goreli = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)
    g.out(g.code(ISIK, 3, C=sinif, K=ek, UV=uv, Renk=renk, Nrm=normal, Rel=goreli, Cam=g.node("CameraPositionWS"), Gece=gece, Uzak=uzakta(g), GunduzIsik=g.scalar("LightIntensityDay", 40), GeceIsik=g.scalar("LightIntensityNight", 60)),
          P.MP_EMISSIVE_COLOR)
    # 35 cm'lik ışık kutusu uzakta pikselden küçülür: yüzleri uzaklıkla büyür
    g.out(g.code("return floor(C + 0.5) < 19.5 ? float3(0, 0, 0) : N * max(0.0, length(Rel) * 0.00072 * Boy - 17.5);", 3,
                 C=sinif, Rel=goreli, N=g.node("VertexNormalWS"), Boy=g.scalar("LightPx", 2.5)), P.MP_WORLD_POSITION_OFFSET)
    edit.recompile_material(m)
    if not library.save_asset(yol, only_if_is_dirty=False): raise RuntimeError(yol + " kaydedilemedi")
    unreal.log("ZEMIN havalimanı malzemesi kuruldu")


main()
