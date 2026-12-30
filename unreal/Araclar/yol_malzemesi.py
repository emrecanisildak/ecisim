"""Şehir ve ülke yollarının malzemesi (ecisim.ps1 zemin): /Game/Materials/M_NationalRoad. lamba_malzemesi.py bundan sonra koşar.

Köşe verisi (sim-host/tools/sokak.py): UV0 dünya metresi, dik yüzde (boyuna, yükseklik); UV1 = (sınıf + kavşaktan uzaklık payı, çeşit + 2 * bayrak);
UV2 = (yola göre enine ölçü, yol boyunca metre). Enine ölçü asfaltta şerit sayısıdır (0 sağ kenar), kaldırım, bordür ve omuzda asfalt kenarından metre.
Sınıflar: 0 asfalt, 1 beton, 2 parke taşı, 3 kaldırım, 4 çakıl, 5 toprak, 6 bordür, 7 meydan, 8 bisiklet yolu, 9 beyaz boya, 10 sarı boya, 11 köprü,
12 ray, 13 otopark, 14 direk, 15 lamba başı, 16 trafik ışığı, 20 omuz, 21 rögar ve vana kapağı, 22 yağmur ızgarası, 23 sarı kılavuz plaka,
24 bordür dibindeki beton yağmur oluğu.
Renkler doğrusaldır. İnce desenlerin hepsi pikselin boyuna göre süzülür, uzakta titremez.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aktarim import GECE, HAVA, bitir, malzeme
from malzemeler import P

YUZEY = "/Game/Surfaces"
# ad: (doku, metre); UV0 420 m'de bir başa sarılır, ölçü onu böler. Pv ve Pl yol yönünde (UV2) döşenir.
DOKU = {"As": ("yol_asfalt/asphalt_track/T_asphalt_track", 2.0), "Se": ("yol_parke/PavingStones049/T_PavingStones049", 1.5),
        "Pv": ("kaldirim/PavingStones146/T_PavingStones146", 2.0), "Pl": ("kaldirim/PavingStones128/T_PavingStones128", 3.5),
        "Gr": ("cakil/Gravel023/T_Gravel023", 2.1), "Co": ("beton/Concrete046/T_Concrete046", 3.5)}

ORTAK = """
struct Gurultu {
    float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
    float n(float2 p) {
        float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y);
    }
    // eni 2 * y olan çizginin b enindeki pikselde kapladığı pay
    float kap(float x, float y, float b) { return saturate((min(x + b * 0.5, y) - max(x - b * 0.5, -y)) / max(b, 1e-4)); }
    float derz(float x, float ara, float y, float b) { return kap((frac(x / ara + 0.5) - 0.5) * ara, y, b); }
} g;
float c = floor(K.x + 0.5), bay = floor(K.y * 0.5 + 0.002), S = max(K.y - 2.0 * bay, 0.0);
"""

YUZEY_KODU = ORTAK + """
float acik = saturate((K.x - c) / 0.4);                                        // asfaltta: 0 kavşakta, 1 kavşaktan 9 m uzakta
float mac = g.n(UV / 21.0), mic = g.n(UV / 5.25 + 9.0), ince = g.n(UV / 0.7 + 3.0);
float yakin = 1.0 - smoothstep(1200.0, 5500.0, D), uzakT = saturate((D - 20000.0) / 180000.0);
float2 ax = ddx(UV), ay = ddy(UV), lx = ddx(L), ly = ddy(L);
float det = ax.x * ay.y - ax.y * ay.x; det = abs(det) > 1e-12 ? det : 1e-12;
float2 gx = float2(lx.x * ay.y - ly.x * ax.y, ly.x * ax.x - lx.x * ay.x) / det;   // enine ve boyuna ölçünün UV0 içindeki yönü
float2 gy = float2(lx.y * ay.y - ly.y * ax.y, ly.y * ax.x - lx.y * ay.x) / det;
float2 bl = max(abs(lx) + abs(ly), 1e-4), b0 = max(abs(ax) + abs(ay), 1e-4);
float3 n = float3(0, 0, 1);
float pr = 0.85, metal = 0.0, su = 0.0;                                        // pürüz, metallik, su tutma yatkınlığı
float ana = 1.0 - smoothstep(0.30, 0.62, S), acilan = 0.0, izde = 0.0;         // ana yol payı; karın kalktığı pay; tekerlek izi

// ---- asfalt: güneşte ağarmış ton, tane, kılcal çatlak
Co *= float3(0.955, 0.945, 1.195);                                             // taranmış beton sarıya kaçıyor
float3 asl = lerp(As * 3.28 * AG, FT.xxx, FM * saturate((D - 3000.0) / 12000.0));
float al = dot(asl, 0.3333);
float3 asf = lerp(asl, al.xxx, 0.88) * 1.15 * lerp(0.68, 1.22, saturate(S)) * lerp(0.84, 1.12, mac) * lerp(0.93, 1.06, mic);
float kabart = dot(Scan, float3(0.30, 0.59, 0.11));
float catlak = 1.0 - smoothstep(0.026, 0.078, kabart);
asf *= 1.0 + saturate(yakin * lerp(0.65, 1.0, saturate(S))) * (clamp((kabart - 0.12) * 3.5, -0.33, 0.36) - catlak * 0.22);
float tane = 0.0, iz = max(b0.x, b0.y);
[branch] if (iz < 0.045 && yakin > 0.0) {
    [unroll] for (int o = 0; o < 2; o++) {                                     // 20 ve 10 mm agrega
        float2 t = o == 0 ? float2(40 * UV.x + 30 * UV.y, 40 * UV.y - 30 * UV.x) : float2(28 * UV.x - 96 * UV.y, 28 * UV.y + 96 * UV.x);
        float2 v = frac(t); v = v * v * (3.0 - 2.0 * v);
        int2 b = int2(floor(t));
        uint4 ix = uint4((b.x + 420 * 4096 + int4(0, 1, 0, 1)) % 420), iy = uint4((b.y + 420 * 4096 + int4(0, 0, 1, 1)) % 420);
        uint4 h = ix * 1597334677u ^ iy * 3812015801u; h = (h ^ (h >> 16u)) * 2246822519u;
        float4 r = float4(h >> 8u) / 16777216.0 - 0.5;
        float2 k = lerp(r.xz, r.yw, v.x);
        tane += lerp(k.x, k.y, v.y) * (1.0 - smoothstep(0.30, 1.2, iz * (o == 0 ? 50.0 : 100.0)));
    }
}
float kum = tane * yakin;
asf *= 1.0 + kum * 0.38;
asf *= 1.0 + saturate(0.62 - mac) * (0.6 + mic * 0.4) * float3(0.20, 0.17, 0.135) * yakin;
float asR = lerp(0.82, 0.93, mac) + yakin * clamp((StoneR - 0.75) * 0.5, -0.12, 0.06);
asR = lerp(asR, clamp(asR + (mic - 0.52) * 0.15 - 0.13 * smoothstep(0.70, 0.9, mic) * (1.0 - mac), 0.58, 0.99), yakin);
float3 o = asf, toz = float3(0.200, 0.168, 0.125);
float3 asN = lerp(float3(0, 0, 1), NAs, NK * saturate(1.0 - D / 6000.0));

[branch] if (c == 0.0 || c == 13.0) {
    n = asN; pr = asR;
    if (c == 13.0) { o *= 1.12; su = 0.35; }
    [branch] if (c == 0.0 && bay > 0.5) {
        float serit = fmod(bay, 16.0), sagB = fmod(floor(bay / 16.0), 2.0), solB = floor(bay / 32.0);
        float en = clamp(1.0 / max(length(gx), 0.05), 2.0, 6.0), be = bl.x * en;   // şerit eni ve piksel boyu, m
        float q = clamp(L.x, 0.0, serit), si = min(floor(q), serit - 1.0), xm = (q - si - 0.5) * en, sm = L.y;
        float guc = acik * LW * lerp(1.15, 0.60, saturate(S * 1.3)) * (1.0 - 0.75 * saturate((D - 15000.0) / 90000.0));
        // tekerleklerin parlattığı iki iz ve ortadaki yağ
        float teker = exp(-pow((abs(xm) - 0.86) / 0.27, 2.0)), yag = exp(-pow(xm / 0.36, 2.0)) * (0.55 + 0.9 * mic * mac);
        o *= 1.0 - guc * (teker * (0.17 + 0.10 * mic) + yag * 0.17);
        o *= 1.0 + guc * 0.10 * (1.0 - teker) * (1.0 - yag);
        pr -= guc * (0.13 * teker + 0.08 * yag);
        // serim derzi: şerit sınırının yanında, bazı kesimlerde zift çekilmiş
        float dz = (q - clamp(round(q), 1.0, serit - 1.0)) * en - 0.21 + (ince - 0.5) * 0.05, zift = smoothstep(0.56, 0.62, g.n(UV / 14.0 + 31.0));
        float derz = serit > 1.5 ? g.kap(dz, lerp(0.008, 0.045, zift), be) : 0.0;
        // enine çatlaklar (8 m'de bir aday), çoğu ziftle kapatılmış
        float ci = floor(sm / 8.0), cy = fmod(ci, 8.0);
        float4 r = float4(g.h(float2(cy, 1.7)), g.h(float2(cy, 5.1)), g.h(float2(cy, 8.3)), g.h(float2(cy, 12.9)));
        float cs = sm - (ci + 0.2 + 0.6 * r.x) * 8.0 + (g.n(float2(q * en / 0.9, cy * 7.0)) - 0.5) * 0.55 + (g.n(float2(q * en / 0.21, cy * 3.0)) - 0.5) * 0.10;
        float acan = smoothstep(0.50, 0.56, g.n(UV / 21.0 + 57.0)) * step(q * en, serit * en * (0.35 + r.y));
        derz = max(derz, acan * g.kap(cs, r.z > 0.45 ? 0.035 + 0.02 * ince : 0.007, bl.y));
        // kazı yaması: yol yönünde dikdörtgen, kenarı ziftli
        float2 yp = float2(sm - (ci + 0.5) * 8.0 - (r.w - 0.5) * 3.0, (q - 0.3 - r.y * (serit - 0.6)) * en), yb = float2(0.7 + 2.0 * r.z, 0.45 + 0.75 * r.x);
        float ys = max(abs(yp.x) - yb.x, abs(yp.y) - yb.y), yv = smoothstep(0.57, 0.60, g.n(floor(UV / 10.5) + 0.5)) * step(0.5, r.w) * step(iz, 0.4);
        float yama = yv * saturate(0.5 - ys / max(be, 0.01));
        o = lerp(o, asf * float3(0.60, 0.61, 0.63) * (1.0 + 0.35 * tane), yama * acik);
        derz = max(derz, yv * g.kap(ys, 0.022, be));
        derz *= acik * (1.0 - saturate((D - 4000.0) / 12000.0));
        o = lerp(o, float3(0.018, 0.018, 0.019), derz * 0.85); pr = lerp(pr, 0.48, derz);
        n = normalize(lerp(n, float3(0, 0, 1), derz * 0.7));
        // kenar: bordür dibinde birikinti, bordürsüz kenarda toz
        float es = q * en, el = (serit - q) * en, kb = min(sagB > 0.5 ? es : 99.0, solB > 0.5 ? el : 99.0), kt = min(es, el);
        float kir = max(exp(-kb / 0.22) * (0.35 + 0.85 * mic), exp(-kt / 0.30) * (0.25 + 0.6 * mic) * (1.0 - step(kb, 50.0))) * step(0.02, acik);
        o = lerp(o, toz * lerp(0.6, 1.1, ince), saturate(kir) * 0.62); pr = lerp(pr, 0.95, saturate(kir) * 0.6);
        su = 0.30 + 0.30 * teker * acik + 0.65 * exp(-kb / 0.45);
        // Karda ana yol tuzlanır, iz ve orta açılır; küre kenara yığar. Ara sokakta yalnızca tekerleğin geçtiği iki iz açıktır.
        float gen = exp(-pow((abs(xm) - 0.86) / 0.46, 2.0)), kiyi = exp(-kt / lerp(0.35, 0.55, ana));
        acilan = lerp(lerp(0.18, 0.78, gen), lerp(0.80, 1.05, gen), ana);
        acilan = lerp(lerp(0.55, 0.92, ana), acilan, acik) * (1.0 - 0.9 * kiyi);
        izde = teker * acik * lerp(0.35, 1.0, ana) * saturate(1.0 - be * 0.8);
    } else if (c == 0.0) { su = 0.32; acilan = lerp(0.50, 0.90, ana); }
    if (c == 13.0) acilan = 0.35;
}
else if (c == 1.0 || c == 11.0) { o = Co * (c == 1.0 ? 0.82 : 0.9) * lerp(0.9, 1.05, mac); n = NCo; su = 0.25; }
else if (c == 2.0) { o = Se * lerp(0.80, 1.05, mac) * lerp(0.9, 1.06, mic); n = NSe; pr = 0.72; su = 0.15; }
else if (c == 3.0) {
    // yol yönünde döşenmiş kilit parke; ana yolda ortasında sarı kılavuz çizgi
    float pl = dot(Pv, float3(0.3, 0.59, 0.11));
    float3 gri = lerp(Pv, pl.xxx, 0.85) * 1.05, kirmizi = lerp(Pv, pl.xxx * float3(1.05, 0.82, 0.74), 0.5);
    o = (frac(S * 7.3) < 0.5 ? gri : kirmizi) * lerp(0.44, 0.57, mac) * lerp(1.0, 0.8, uzakT);
    float2 to = floor(L / 0.4);
    o *= lerp(1.0, 0.90 + 0.20 * g.h(fmod(to + 256.0, 160.0)), yakin);         // sonradan değiştirilmiş taşların ton farkı
    float2 nl = NPv.xy;
    n = float3(nl.x * gx / max(length(gx), 1e-3) + nl.y * gy / max(length(gy), 1e-3), NPv.z);
    float girinti = 1.0 - smoothstep(0.055, 0.29, dot(Pv, float3(0.3, 0.59, 0.11)));
    float kir = saturate(girinti * 0.65 + 0.42 * (1.0 - mic) + 0.25 * smoothstep(0.62, 0.8, ince));
    o *= lerp(1.0, float3(0.62, 0.56, 0.48), kir * lerp(0.35, 1.0, yakin));
    o *= 1.0 - 0.16 * smoothstep(0.80, 0.88, g.n(UV / 0.31 + 5.0)) * yakin;      // leke
    o = lerp(o, o * float3(0.55, 0.55, 0.45), saturate(1.0 - abs(L.x - 0.22) / 0.03) * 0.8 * yakin * step(0.05, L.x));
    pr = lerp(0.8, 0.70 + 0.21 * mic, yakin);
    [branch] if (bay > 0.5) {
        float e = L.x - 1.30, bant = saturate(0.5 - (abs(e) - 0.2) / bl.x);
        float cubuk = 0.5 + 0.5 * cos((e + 0.2) / 0.1 * 6.2831853), sus = saturate(1.0 - bl.x / 0.04);
        float3 sari = float3(0.60, 0.40, 0.055) * lerp(1.0, lerp(0.72, 1.08, cubuk), sus) * (1.0 - 0.6 * g.derz(L.y, 0.4, 0.004, bl.y) * sus);
        sari = lerp(sari, toz, saturate(0.20 + 0.55 * kir) * 0.6) * lerp(0.85, 1.05, mic);
        o = lerp(o, sari, bant); n = normalize(lerp(n, float3(sin((e + 0.2) / 0.1 * 6.2831853) * 0.35 * sus * gx / max(length(gx), 1e-3), 1), bant));
    }
    su = 0.12;
}
else if (c == 4.0 || c == 5.0) {
    o = Gr * (c == 4.0 ? float3(0.42, 0.39, 0.34) : float3(0.26, 0.20, 0.14)) * lerp(0.80, 1.06, mac) * lerp(1.0, c == 4.0 ? 0.5 : 0.45, uzakT);
    o *= (1.0 + kum * 0.7) * lerp(1.0, clamp(0.55 + kabart * 3.6, 0.55, 1.6), yakin);
    n = NGr; pr = 0.95; su = 0.35;
}
else if (c == 6.0) {
    // bordür: 1 m'lik beton bloklar; kavşak yakınında ana yolda bir blok sarı bir blok boyasız
    float bi = fmod(floor(L.y), 64.0), ton = g.h(float2(bi, 3.3)), dik = step(NZ, 0.5);
    float sus = saturate(1.0 - bl.y / 0.10);
    o = Co * 0.57 * lerp(1.0, 0.8, uzakT) * lerp(1.0, 0.84 + 0.30 * ton, sus);
    n = NCo;
    float boya = (bay > 0.5 && S < 0.62 ? 1.0 : 0.0) * step(fmod(bi, 2.0), 0.5);
    float soyuk = saturate((mic - 0.30) * 1.1 + (ince - 0.45) * 1.2 + (0.45 - dot(Co, 0.333)) * 1.3 + dik * (0.10 - UV.y) * 4.0);
    o = lerp(o, float3(0.66, 0.44, 0.045) * lerp(0.75, 1.0, mic), boya * (1.0 - soyuk * 0.85));
    float kir = saturate(0.45 * (1.0 - mic) + 0.35 * ince + 0.19 * catlak + dik * saturate(1.0 - UV.y / 0.09) * 0.75);
    o *= lerp(1.0, float3(0.58, 0.52, 0.44), kir * lerp(0.5, 1.0, yakin));
    float dz = g.derz(L.y, 1.0, 0.0055, bl.y);
    o *= 1.0 - 0.80 * dz;
    float pah = dik > 0.5 ? 0.0 : saturate(1.0 - L.x / 0.028) * saturate(1.0 - bl.x / 0.05);   // yola bakan köşenin pahı
    n = normalize(n + float3(-pah * 1.1 * gx / max(length(gx), 1e-3), 0));
    o *= 1.0 + 0.22 * pah;
    pr = lerp(0.8, 0.70 + 0.21 * mic, yakin);
}
else if (c == 7.0) { o = Pl * lerp(0.68, 0.84, mac) * lerp(0.92, 1.05, mic); n = NPl; pr = 0.68; su = 0.20; }
else if (c == 8.0) { o = lerp(asf, float3(0.42, 0.14, 0.11), 0.75); n = asN; su = 0.25; }
else if (c == 9.0 || c == 10.0) {
    float3 boya = (c == 9.0 ? float3(0.80, 0.80, 0.77) : float3(0.85, 0.65, 0.12)) * lerp(1.0, 0.70 + 0.18 * mic, yakin);
    float asin = saturate((mic - 0.35) * 1.6) * 0.45 + saturate(1.0 - al / AG * 6.0) * 0.1 + yakin * smoothstep(0.15, 0.45, abs(kum)) * 0.45;
    float pul = catlak * 0.78 + (1.0 - smoothstep(0.006, 0.032, al / AG)) * 0.32;
    o = lerp(boya, asf, saturate(asin + pul * yakin * (0.35 + mic) + max(0.0, kum) * 0.7));
    n = lerp(float3(0, 0, 1), NAs, 0.35); pr = 0.62; su = 0.15;
}
else if (c == 12.0) { o = float3(0.34, 0.32, 0.30); pr = 0.35; metal = 0.8; }
else if (c == 14.0) { o = float3(0.38, 0.40, 0.42) * lerp(0.9, 1.05, mic); pr = 0.35; metal = 0.8; }
else if (c == 15.0) { o = S > 0.5 ? float3(0.85, 0.85, 0.8) : float3(0.30, 0.32, 0.34); pr = 0.4; }
else if (c == 16.0) {
    o = float3(0.05, 0.05, 0.055); pr = 0.4;
    if (S > 0.5) {
        float3 lc[3] = {float3(0.08, 0.02, 0.02), float3(0.08, 0.06, 0.01), float3(0.02, 0.07, 0.03)};
        for (int k = 0; k < 3; k++) if (length(UV - float2(0.16, 0.78 - k * 0.3)) < 0.1) o = lc[k];
    }
}
else if (c == 20.0) {
    // omuz: asfalt kenarı girintili, dışa doğru çakıl ve toprağa döner
    float en = max(bay * 0.1, 0.3), t = L.x / en, girinti = (ince - 0.35) * 0.16 + (g.n(UV / 0.17) - 0.5) * 0.05 + (mic - 0.4) * 0.12;
    float kaplama = saturate(0.5 - (L.x - max(girinti, 0.0)) / max(bl.x, 0.01));
    float k = saturate(SM * lerp(0.55, 1.25, mic) + 0.45 * t + yakin * (0.18 + 0.48 * (Gr.g - 0.55) - 0.36 * catlak));
    o = lerp(asf * 1.15, Gr * lerp(float3(0.36, 0.32, 0.27), float3(0.31, 0.26, 0.19), saturate(t)) * SB, k);
    o = lerp(o, asf * float3(0.90, 0.88, 0.84), kaplama * step(0.001, L.x)) * lerp(0.9, 1.05, mac) * lerp(1.0, 0.6, uzakT) * (1.0 + kum * 0.6);
    n = lerp(lerp(float3(0, 0, 1), NGr, lerp(0.95, 0.6, saturate(D / 4000.0))), asN, kaplama); pr = 0.95; su = 0.40;
}
else if (c == 21.0) {
    // kapak: K.y 1'in altında yuvarlak rögar, üstünde küçük vana kapağı; kenarında yama
    float r = frac(S) * 1.1, vana = step(1.0, S), ol = vana > 0.5 ? 0.21 : 0.525;
    float2 m = UV * ol; float bm = max(b0.x, b0.y) * ol;
    float d = vana > 0.5 ? max(abs(m.x), abs(m.y)) - 0.12 : length(m) - 0.30;
    float kapak = saturate(0.5 - d / bm), cerceve = saturate(0.5 - (d - 0.045) / bm) - kapak;
    float2 kd = frac(m / 0.045) - 0.5; float kare = saturate((0.30 - max(abs(kd.x), abs(kd.y))) / max(bm / 0.045, 0.06) + 0.5);
    float sus = saturate(1.0 - bm / 0.03);
    float3 demir = lerp(float3(0.060, 0.054, 0.048), float3(0.150, 0.142, 0.132), lerp(0.55, kare, sus)) * lerp(0.75, 1.15, mic) * lerp(1.0, float3(1.15, 0.92, 0.74), r * 0.6);
    float3 yama = r > 0.55 ? Co * 0.42 : asf * 0.66;
    o = lerp(lerp(yama, float3(0.085, 0.080, 0.074), cerceve), demir, kapak);
    o *= 1.0 - 0.75 * g.kap(d, 0.006, bm) - 0.45 * g.kap(d - 0.046, 0.005, bm);
    float kenar = max(abs(UV.x), abs(UV.y));
    o *= 1.0 - 0.45 * saturate(1.0 - (1.0 - kenar) * ol / 0.018);
    metal = 0.65 * saturate(kapak + cerceve) * (1.0 - 0.5 * r); pr = lerp(0.88, lerp(0.62, 0.40, kare * sus), saturate(kapak + cerceve));
}
else if (c == 22.0) {
    float2 m = UV * float2(0.34, 0.23), bm = b0 * float2(0.34, 0.23);
    float ic = saturate(0.5 - (abs(m.x) - 0.295) / bm.x) * saturate(0.5 - (abs(m.y) - 0.185) / bm.y);
    float delik = ic * g.kap((frac(m.x / 0.059 + 0.5) - 0.5) * 0.059, 0.0175, bm.x) * saturate(0.5 - (abs(abs(m.y) - 0.092) - 0.078) / bm.y);
    o = lerp(float3(0.105, 0.098, 0.090) * lerp(0.7, 1.1, mic), float3(0.004, 0.004, 0.004), delik);
    o = lerp(o, Co * 0.26, saturate((max(abs(m.x) - 0.318, abs(m.y) - 0.208)) / 0.004));
    metal = 0.35 * (1.0 - delik); pr = lerp(0.68, 1.0, delik); su = 0.0;
}
else if (c == 23.0) {
    float2 kd = (frac(UV / 0.0667) - 0.5) * 0.0667; float bm = max(b0.x, b0.y), sus = saturate(1.0 - bm / 0.03), r = length(kd) / 0.022;
    o = float3(0.62, 0.41, 0.055) * lerp(0.82, 1.05, mic) * lerp(1.0, lerp(1.08, 0.80, saturate(r - 0.3)), sus);
    o *= 1.0 - 0.6 * max(g.derz(UV.x, 0.4, 0.004, b0.x), g.derz(UV.y + 0.3, 0.3, 0.004, b0.y)) * sus;
    o = lerp(o, toz * 0.8, saturate(0.5 * ince + 0.3 * (1.0 - mic)) * 0.5);
    n = normalize(float3(r < 1.0 ? kd / 0.022 * 0.7 * sus : 0.0, 1.0)); pr = 0.75;
}
else if (c == 24.0) {
    float cik = exp(-L.x / 0.07) * (0.45 + 0.75 * mic);                         // bordür dibinde kum ve yaprak
    o = Co * 0.44 * lerp(0.80, 1.05, mic) * lerp(0.9, 1.05, mac) * (1.0 - 0.55 * max(g.derz(L.y, 2.0, 0.006, bl.y), g.kap(L.x - 0.292, 0.008, bl.x)));
    o = lerp(o, toz * lerp(0.55, 1.0, ince), saturate(cik)); n = NCo; pr = 0.82; su = 0.85;
}
n = normalize(n);

// ---- hava: toz örtüsü, ıslaklık ve su birikintisi, kar (aynı sayıları Ultra Dynamic Weather yazar)
float kar = saturate(Snowy), tz = saturate(Dusty), ust = saturate((NZ - 0.55) / 0.3);
if (c == 1.0 || c == 2.0 || c == 7.0 || c == 23.0) acilan = 0.50;
else if (c == 3.0) acilan = 0.42 + 0.35 * exp(-pow((L.x - 1.3) / 0.7, 2.0));   // kaldırımın ortası çiğnenir, bordür yanı yığıntıdır
else if (c == 9.0 || c == 10.0 || c == 11.0 || c == 12.0 || c == 21.0 || c == 22.0) acilan = 0.86;
else if (c == 4.0 || c == 5.0 || c == 8.0) acilan = 0.28;
else if (c == 6.0) acilan = 0.30;
else if (c == 14.0 || c == 15.0 || c == 16.0) acilan = 0.4;
float islak = max(saturate(Wet) * (1.0 - kar), 0.62 * kar * saturate(acilan));   // tuzun erittiği kar asfaltı ıslak bırakır
o = lerp(o, o * 0.55 + float3(0.66, 0.54, 0.38) * 0.45, tz * 0.45);
[branch] if (islak > 0.001) {
    float gol = su * 0.62 + 0.55 * g.n(UV / 4.2 + 17.0) + 0.22 * g.n(UV / 1.05 + 5.0) - 0.16 * (1.0 - catlak);
    gol = smoothstep(0.62, 0.74, gol * lerp(0.75, 1.0, islak)) * step(0.01, su) * ust * smoothstep(0.25, 0.8, islak);
    float gozenek = metal > 0.3 ? 0.9 : lerp(0.60, 0.50, saturate(pr));
    o *= lerp(1.0, gozenek, islak) * lerp(1.0, 0.72, gol);
    pr = lerp(pr, lerp(lerp(0.42, 0.30, saturate(su + 0.4 * mic)), 0.035, gol), islak * lerp(0.75, 1.0, ust));
    n = normalize(lerp(n, float3(0, 0, 1), max(gol * 0.97, islak * 0.35)));
    // Yağarken birikintide ve suyla örtülü asfaltta damla halkaları; 22 m'den sonra seçilmez.
    float damla = saturate(Raining * 1.6) * max(gol, 0.25 * islak * step(0.01, su)) * ust * saturate(1.5 - D / 1500.0);
    [branch] if (damla > 0.01) {
        float2 e = 0.0;
        for (int kat = 0; kat < 3; kat++) {
            float2 q = UV / (0.21 + 0.07 * kat) + kat * 17.3, hc = floor(q); float s0 = g.h(hc + kat), ev = Zaman * 1.35 + s0 * 7.0, a = frac(ev);
            float2 m = frac(q) - 0.5 - (float2(g.h(hc + floor(ev) + 3.1), g.h(hc - floor(ev) + 8.7)) - 0.5) * 0.45; float u = length(m), x = (u - a * 0.42) / 0.055;
            e += m / max(u, 1e-3) * x * exp(-x * x) * (1.0 - a) * (1.0 - a) * step(s0, 0.35 + 0.65 * Raining);
        }
        n = normalize(n + float3(e * damla * 0.9, 0.0));
    }
}
float ortu = 0.0;
[branch] if (kar > 0.001) {
    // Kalan kar agreganın arasında ve çatlakta tutunur: kenarı kırıntılıdır, iri lekesi yol boyunca uzar.
    float pb = max(b0.x, b0.y), yk = saturate(1.5 - pb / 0.12);
    float yuk = 0.30 * g.n(float2(L.y / 2.6, UV.x + UV.y) + 41.0) + 0.22 * g.n(UV / 0.37 + 13.0) + 0.13 * g.n(UV / 0.10 + 5.0) + 0.30 * g.n(UV / 12.0 + 27.0) + 0.025
        + yk * clamp((kabart - 0.12) * 1.1 - 0.18 * catlak, -0.22, 0.22), yari = 0.045 + 0.40 * saturate(pb / 1.5);
    ortu = smoothstep(yuk - yari, yuk + yari, 1.12 * kar - 1.05 * acilan) * lerp(0.08, 1.0, ust);
    float kirli = saturate(acilan * 1.15) * (0.55 + 0.45 * mic);                // trafiğin çiğnediği kar kum ve kurumla boz olur
    o = lerp(o, lerp(float3(0.86, 0.885, 0.925), float3(0.40, 0.385, 0.37), kirli * 0.8), ortu);
    pr = lerp(pr, 0.70, ortu); n = normalize(lerp(n, float3(0, 0, 1), ortu * 0.6));
}
Puruz = pr; Metallik = metal * (1.0 - ortu); Normal = n;
// Isı kamerası asfaltı ve tekerlek izini buradan tanır: hiçbir malzeme bu aralığı kullanmaz, gözle seçilmez.
Yansi = c == 0.0 ? 0.42 + 0.06 * saturate(izde) : 0.5;
return o;
"""

ISIMA = ORTAK + """
float3 e = 0.0;
if (c == 15.0 && S > 0.5) e = float3(1.0, 0.86, 0.62) * 40.0 * I;             // sokak lambası
if (c == 16.0 && S > 0.5) {                                                    // her kavşak ayrı evrede
    float ph = g.h(floor(WP.xy / 1500.0)); int yanan = ph < 0.45 ? 0 : (ph < 0.55 ? 1 : 2);
    float3 lc[3] = {float3(1.0, 0.08, 0.05), float3(1.0, 0.6, 0.05), float3(0.1, 1.0, 0.45)};
    for (int k = 0; k < 3; k++) if (k == yanan && length(UV - float2(0.16, 0.78 - k * 0.3)) < 0.1) e = lc[k] * 25.0;
}
// lambaların uzaktaki genel dolgusu: ana yol daha parlak, semte göre sodyum ya da LED
bool kapli = c <= 3.0 || c == 7.0 || c == 8.0 || c == 9.0 || c == 10.0 || c == 11.0 || c == 13.0 || c == 6.0 || (c >= 21.0);
float rk = c == 0.0 ? lerp(1.0 + RK, 1.0 - 0.5 * RK, saturate(S)) : 1.0;
int sinif = c == 0.0 ? (S < 0.19 ? 0 : (S < 0.44 ? 1 : 2)) : 2;
float2 h_ = WP.xy / 120000.0 - 0.5, i_ = floor(h_), t_ = smoothstep(0.45, 0.55, h_ - i_);
float led = 0.0;
for (int q = 0; q < 4; q++) {
    float2 k = float2(q & 1, q >> 1), w = lerp(1.0 - t_, t_, k);
    float hz = frac(sin(dot(i_ + k, float2(7.13, 3.91))) * 9731.7);
    led += (hz < (sinif == 0 ? LM : (sinif == 1 ? LD : LN)) ? 1.0 : 0.0) * w.x * w.y;
}
float3 fc = lerp(SC.rgb, LC.rgb, led);
fc *= 0.828 / max(dot(fc, float3(0.2126, 0.7152, 0.0722)), 1e-3);
if (kapli && I > 0.001) e += fc * F * rk * I;
return e;
"""


def ek_cikis(e, **cikislar):
    liste = []
    for ad, tur in cikislar.items():
        c = unreal.CustomOutput()
        c.set_editor_property("output_name", ad)
        c.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{tur}"))
        liste.append(c)
    e.set_editor_property("additional_outputs", liste)


def kur():
    m, g = malzeme("/Game/Materials/M_NationalRoad", two_sided=True)
    uv = [g.node("TextureCoordinate", coordinate_index=i) for i in range(3)]
    uzaklik = g.node("Distance", {"A": g.node("WorldPosition"), "B": g.node("CameraPositionWS")})

    def doku(ad, yol, tur, yer):
        e = g.texture(ad, unreal.load_asset(f"{YUZEY}/{yol}"), tur)
        e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if not unreal.MaterialEditingLibrary.connect_material_expressions(yer, "", e, "UVs"): raise RuntimeError(f"{ad} bağlanamadı")
        return e, "RGB"

    girdi = {"UV": uv[0], "K": uv[1], "L": uv[2], "D": uzaklik}
    for ad, (yol, boy) in DOKU.items():
        yer = g.code(f"return UV / {boy};", 2, UV=uv[2 if ad == "Pv" else 0])
        girdi[ad] = doku(f"D{ad}Color", yol + "_Color", "renk", yer)
        girdi["N" + ad] = doku(f"D{ad}Normal", yol + "_Normal", "normal", yer)
    # 3:4 dönüş ve dönemli bükülme: 420 m'lik sarma dokuyu tam kat kaydırır.
    tarama = g.code("""float2 p = float2(0.8 * UV.x - 0.6 * UV.y, 0.6 * UV.x + 0.8 * UV.y);
return p / 7.0 + 0.15 * sin(UV.yx * (6.2831853 / float2(14.0, 21.0))) + 0.055 * sin(UV * (6.2831853 / float2(5.25, 6.0)));""", 2, UV=uv[0])
    girdi["Scan"] = doku("AsphaltFracture", "yol_asfalt/asphalt_02/T_asphalt_02_Color", "renk", tarama)
    girdi["StoneR"] = (doku("AsphaltRoughness", "yol_asfalt/asphalt_02/T_asphalt_02_Roughness", "veri", tarama)[0], "R")
    for giris, ad, deger in (("AG", "AsphaltGain", 2.0), ("FM", "AsphaltFarMix", 0.7), ("FT", "AsphaltFarTone", 0.105), ("SM", "ShoulderMix", 0.55),
                             ("SB", "ShoulderBright", 0.6), ("LW", "LaneWear", 1.0), ("NK", "AsNormalStrength", 0.85)):
        girdi[giris] = g.scalar(ad, deger)
    normal = g.node("VertexNormalWS")
    girdi["Zaman"] = g.node("Time")
    girdi["NZ"] = g.node("ComponentMask", {"": normal}, r=False, g=False, b=True, a=False)
    hava = unreal.load_asset(HAVA)
    for ad in ("Wet", "Snowy", "Dusty", "Raining"): girdi[ad] = g.node("CollectionParameter", collection=hava, parameter_name=ad)
    yuzey = g.code(YUZEY_KODU, 3, **girdi)
    ek_cikis(yuzey, Puruz=1, Metallik=1, Normal=3, Yansi=1)

    gece = g.node("CollectionParameter", collection=unreal.load_asset(GECE), parameter_name="Night")
    isik = {"UV": uv[0], "K": uv[1], "WP": g.node("WorldPosition"),
            "I": g.code("return D + saturate(N) * (M - D);", 1, N=gece, D=g.scalar("NightLightsDay", 0.0), M=g.scalar("NightLightsNight", 1.0))}
    for giris, ad, deger in (("F", "RoadNightFill", 0.18), ("RK", "RoadNightRank", 0.8), ("LM", "LampLedMajor", 0.1), ("LD", "LampLedMid", 0.3), ("LN", "LampLedMinor", 0.4)):
        isik[giris] = g.scalar(ad, deger)
    isik["SC"], isik["LC"] = g.vector("LampSodiumColor", (1.0, 0.62, 0.30, 1.0)), g.vector("LampLedColor", (1.0, 0.88, 0.72, 1.0))
    g.out(g.code(ISIMA, 3, **isik), P.MP_EMISSIVE_COLOR)
    g.out(yuzey, P.MP_BASE_COLOR)
    for p, ad in ((P.MP_ROUGHNESS, "Puruz"), (P.MP_METALLIC, "Metallik"), (P.MP_NORMAL, "Normal"), (P.MP_SPECULAR, "Yansi")): g.out(yuzey, p, ad)
    bitir(m, g)
    unreal.log("ZEMIN yol malzemesi kuruldu")


kur()
