"""Arazinin zemin malzemesi (ecisim.ps1 zemin): /Game/Materials/M_Ground, tarla penceresinin dokuları ve parametreleri.

Karoların verisi: baseColorTexture uydu rengi, emissiveTexture ağırlık (R çim, G kuru bozkır, B toprak, A sert zemin),
normalTexture kabartma, metallicRoughnessTexture kapanma/sırt/orman. Yakın çevrede parseller tarla penceresinden çizilir
(Plugins/Turkiye TRFields): özgün uydu rengi, düz parsel sınırı, sürüm izi ve ekin sırası. Ayrıntı dokuları dünya uzayında
döşenir ve pikselin yerdeki boyu desene yaklaşınca söner; havadan tekrar görünmez. Değerleri MI_NationalGround'da
zemin_rengi.py ayarlar.
"""
import os
import struct
import sys
import tempfile
import zlib

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aktarim
from hava_girdisi import night_input, snowy_input, weather_apply

PACKAGE = "/Game/Materials"
NAME = "M_Ground"
SURF = "/Game/Surfaces"
BR = "/Game/Brushify/Materials/Landscape/Textures"


def _acg(path):
    return {c: path % c for c in ("Color", "Normal", "Roughness")}


# Kaplama ve kayanin detay setleri. Ot ve topraginkiler kir_dokusu.py'nin dizilerindedir.
NOISE = SURF + "/sinif1_kuru_toprak/Ground109/T_Ground109_Roughness"
SETS = {
    "Paved": _acg(SURF + "/beton/Concrete048/T_Concrete048_%s"),
    "Rock": dict(_acg(SURF + "/kaya/Rock058/T_Rock058_%s"),
                 Color=BR + "/Cliffs/T_CliffSurface_D", Normal=BR + "/Cliffs/T_CliffSurface_N"),
}
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
report = {"failed": [], "warnings": []}
ST = unreal.MaterialSamplerType

WEIGHTS = """
float4 w = max(W, 0.0);
float s = dot(w, float4(1, 1, 1, 1));
if (s < 0.02) { w = float4(0, 1, 0, 0); s = 1.0; }
w /= s;
float n = Noise;
float4 bias = float4(n, 1.0 - n, frac(n * 3.7 + 0.2), 1.0 - frac(n * 2.3 + 0.6));
w = w * (1.0 + (bias - 0.5) * 2.0 * Contrast);
w = pow(max(w, 0.0001), Sharp);
return w / dot(w, float4(1, 1, 1, 1));
"""

MIX = """
float3 v = A * W.x + B * W.y + C * W.z + D * W.w;
return lerp(v, E, R);
"""

# kent ici sert zemin: tek beton dokusu yerine parsel parsel kaplama (Tools/build_ground_array.py SLICES).
# ~140 m'lik bolge ana kaplamayi ve yonu verir; icinde dik koseli 16 x 18-34 m parseller (%84'u ana kaplama). Ilk surum 19 m
# Voronoi idi: 45 m yukaridan kaplumbaga kabugu gibi gorunuyordu (g11_k2 ust). PaveMix 0 = eski tek beton (A/B: tr.matparam PaveMix 0).
PAVE_ARRAY = SURF + "/zemin_dizi/TA_Zemin%s"
PCELL = """
float2 m = P.xy / 100.0;
float pt = 0.0, pang = 0.0, pedge = 9.0, ptone = 1.0;
float3 ch = float3(0.5, 0.5, 0.5);
float rh = 0.5;
float2 pin = 0.0;                                                          // parselin icindeki yer, m
[branch] if (PM > 0.5 && W.w > 0.02) {
    float2 g = m / 140.0;                                                  // bolge: ana kaplama + parsel yonu
    float2 gi = floor(g);
    float f1 = 99.0, f2 = 99.0;
    float2 rid = gi;
    for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i) {
        float2 id = gi + float2(i, j);
        float2 hh = frac(sin(float2(dot(id, float2(127.1, 311.7)), dot(id, float2(269.5, 183.3)))) * 43758.5453);
        float d = length(g - (id + 0.1 + 0.8 * hh));
        if (d < f1) { f2 = f1; f1 = d; rid = id; } else f2 = min(f2, d);
    }
    float3 rr = frac(sin(float3(dot(rid, float2(91.7, 47.3)), dot(rid, float2(33.1, 78.9)), dot(rid, float2(57.9, 21.7)))) * 13758.5453);
    rh = rr.x; pang = rr.y * 1.5708;
    float2 rc = float2(cos(pang), sin(pang));
    float2 rp = float2(dot(m, rc), dot(m, float2(-rc.y, rc.x)));           // dik koseli parsel: 16 m sira, 18-34 m genislik
    float ry = rp.y / 16.0 + rr.z, row = floor(ry); ry -= row;
    float2 hr = frac(sin(float2(row * 17.13 + rid.x * 3.7, row * 41.77 + rid.y * 5.3)) * 24634.6345);
    float pw0 = lerp(18.0, 34.0, hr.x), rx = rp.x / pw0 + hr.y * 7.0, cl = floor(rx); rx -= cl;
    pedge = min(min(min(rx, 1.0 - rx) * pw0, min(ry, 1.0 - ry) * 16.0), (f2 - f1) * 70.0);
    pin = float2(rx * pw0, ry * 16.0);
    float2 cid = float2(cl, row) + rid * 13.7;
    ch = frac(sin(float3(dot(cid, float2(12.99, 78.23)), dot(cid, float2(39.35, 11.14)), dot(cid, float2(73.16, 52.24)))) * 24634.6345);
    float tsel = ch.x > 0.84 ? ch.y : rh;
    pt = tsel < 0.22 ? 1.0 : (tsel < 0.58 ? 4.0 : (tsel < 0.78 ? 5.0 : (tsel < 0.89 ? 2.0 : 3.0)));   // asfalt beste bir, kilit parke ucte bir
    ptone = lerp(0.92, 1.08, frac(ch.y * 5.3));
}
float PSZ[6] = {3.2, 6.0, 2.6, 2.4, 3.2, 6.0};
float pk = 1.0 / PSZ[(int)pt];
float2 pcs = float2(cos(pang), sin(pang));
"""
PAVEUV = PCELL + "return float4(float2(dot(m, pcs), dot(m, float2(-pcs.y, pcs.x))) * pk, pt, pk);"
PAVEDER = PCELL + "float2 dm = %s(P.xy) / 100.0; return float3(float2(dot(dm, pcs), dot(dm, float2(-pcs.y, pcs.x))) * pk, 0);"
PAVENRM = PCELL + "float3 pn = NA; pn.xy = float2(pn.x * pcs.x - pn.y * pcs.y, pn.x * pcs.y + pn.y * pcs.x); pn = lerp(pn, float3(0, 0, 1), 0.85 * step(ch.z, 0.06) * smoothstep(1.0, 3.5, pedge)); return lerp(NO, pn, PM > 0.5 ? 1.0 : 0.0);"
PAVECOL = PCELL + """
if (PM < 0.5) return float4(OLD, ORG);
float3 PC[6] = {float3(0.29,0.28,0.26), float3(0.125,0.125,0.128), float3(0.31,0.275,0.24), float3(0.25,0.235,0.22), float3(0.255,0.25,0.24), float3(0.30,0.29,0.27)};
float3 col = PC[(int)pt] * (A.rgb / 0.36) * ptone;
if (pt == 4.0 && frac(rh * 13.3) > 0.70) col *= float3(1.06, 0.84, 0.75);    // kirmizi kilit parke (bolge boyunca)
// 2.3 m ve 0.7 m deger gurultusu: kir, islak kuruma izi
float pn = 0.0, pa = 0.62; float2 pp = m / 2.3;
for (int o = 0; o < 2; ++o) {
    float2 i2 = floor(pp), q2 = frac(pp); q2 = q2 * q2 * (3.0 - 2.0 * q2);
    float4 hv = frac(sin(float4(dot(i2, float2(127.1, 311.7)), dot(i2 + float2(1, 0), float2(127.1, 311.7)), dot(i2 + float2(0, 1), float2(127.1, 311.7)), dot(i2 + float2(1, 1), float2(127.1, 311.7)))) * 43758.5453);
    pn += pa * lerp(lerp(hv.x, hv.y, q2.x), lerp(hv.z, hv.w, q2.x), q2.y);
    pp = pp * 3.3 + 7.1; pa = 0.38;
}
col *= lerp(0.76, 1.10, saturate(pn * 0.75 + Noise * 0.35));
float rgh = A.a;
float pb = max(length(ddx(P.xy)), length(ddy(P.xy))) / 100.0;                 // pikselin boyu, m
// parsellerin arasinda beton bordur seridi
col = lerp(col, float3(0.265, 0.258, 0.245) * lerp(0.8, 1.05, pn), step(pt, 5.5) * step(0.5, pt) * saturate(0.5 + (0.09 - pedge) / max(pb, 0.01)) * saturate(0.18 / max(pb, 0.18)));
if (pt == 1.0 || pt == 4.0) {                                                // yag damlasi lekeleri (park yeri)
    float2 os = m / 2.7; float2 oi = floor(os);
    float2 oh = frac(sin(float2(dot(oi, float2(41.3, 289.1)), dot(oi, float2(157.7, 93.1)))) * 43758.5453);
    float od = length(frac(os) - 0.25 - 0.5 * oh) * 2.7 + (pn - 0.5) * 0.25;
    float oil = (1.0 - smoothstep(0.10, 0.18 + 0.32 * oh.x, od)) * step(0.86, frac(oh.x * 17.3 + oh.y)) * lerp(0.35, 1.0, oh.y);
    col *= 1.0 - 0.45 * oil; rgh = lerp(rgh, 0.42, oil * 0.6);
}
if (pt == 1.0) {                                                              // asfalt yama (kazi izi): ~13 m'de bir, kenari koyu
    float2 ps = m / 13.0; float2 pi2 = floor(ps);
    float4 ph = frac(sin(float4(dot(pi2, float2(17.3, 91.1)), dot(pi2, float2(63.7, 27.9)), dot(pi2, float2(45.1, 71.3)), dot(pi2, float2(88.3, 13.7)))) * 35791.3);
    float2 pl = (frac(ps) - 0.3 - 0.4 * ph.xy) * 13.0;
    pl = float2(dot(pl, pcs), dot(pl, float2(-pcs.y, pcs.x)));
    float2 pw = float2(0.5 + 0.7 * ph.z, 1.2 + 2.6 * ph.w);
    float pd = max(abs(pl.x) - pw.x, abs(pl.y) - pw.y);
    if (ph.w > 0.45) col *= pd < 0.0 ? (pd > -0.05 ? 0.55 : 0.80) : 1.0;
    // yipranmis park cizgileri: parselin iki uzun kenarinda 2.5 x 5 m yerler
    float ky = min(pin.y, 16.0 - pin.y) - 0.6;
    float cz = max(saturate(0.5 + (0.055 - abs(frac(pin.x / 2.5) - 0.5) * 2.5) / max(pb, 0.01)) * step(0.0, ky) * step(ky, 5.0), 0.0) * step(0.4, ch.y) * step(0.8, pedge);
    col = lerp(col, float3(0.42, 0.42, 0.41), cz * saturate(0.10 / max(pb, 0.10)) * saturate(pn * 1.7 - 0.35));
}
// parca siniri: ince, kesik kesik kirli derz (toprak birikintisi); bazi parcalar kaplamasiz sikismis toprak
float seam = (1.0 - smoothstep(0.02, 0.05 + 0.30 * saturate(pn - 0.35), pedge)) * smoothstep(0.30, 0.55, pn + 0.25 * (ch.z - 0.5));
float bareg = 0.0;
[branch] if (ch.z < 0.06) {                                                   // toprak lekesi: parsel kutusu gurultuyle kemirilir (duz kenar yapay duruyordu)
    float2 bs = m / 5.5; float2 b2 = floor(bs), bq = frac(bs); bq = bq * bq * (3.0 - 2.0 * bq);
    float4 bh = frac(sin(float4(dot(b2, float2(127.1, 311.7)), dot(b2 + float2(1, 0), float2(127.1, 311.7)), dot(b2 + float2(0, 1), float2(127.1, 311.7)), dot(b2 + float2(1, 1), float2(127.1, 311.7)))) * 43758.5453);
    float bn = lerp(lerp(bh.x, bh.y, bq.x), lerp(bh.z, bh.w, bq.x), bq.y);
    float be = pedge - 6.5 * saturate(bn * 0.75 + pn * 0.5 - 0.22) - 0.8 * (SoilL - 0.5);
    bareg = smoothstep(-0.25, 0.9, be);
}
float3 ec = lerp(float3(0.120, 0.100, 0.076), float3(0.082, 0.088, 0.048), saturate((pn - 0.50) * 3.0) * 0.8) * (0.6 + 0.8 * SoilL);
col = lerp(col, ec * 0.8, seam * 0.55); rgh = lerp(rgh, 0.95, seam);
col = lerp(col, ec * lerp(0.85, 1.15, pn), bareg); rgh = lerp(rgh, 0.95, bareg);
return float4(col / 0.58, rgh);                                              // DetailBrightness (0.58) sonra carpilir
"""

ROCK = """
return smoothstep(Start, End, 1.0 - saturate(N.z));
"""

# DEM 30 m -> dag yamaclari havadan kum tepesi gibi puruzsuzdu. Yamac asagi akan yarik/sirt deseni: egim
# yonune dik kosinus dalgalari hucre hucre karistirilir (5 olcek 420-16 m, her olcek oncekinin egimiyle dallanir). Cikti: xy = dunya
# uzayi egim eklentisi (dh/dx, dh/dy), z = yarik(-1)..sirt(+1), w = acikta kaya. Doku ornegi yok; duz arazi, orman ve kentte
# erken cikar. Ekran pikseli dalga boyuna yaklasinca olcek soner (titreme olmasin).
GULLY = """
float3 wn = normalize(TransformTangentVectorToWorld(Parameters.TangentToWorld, float3(RN.xy * RS, max(RN.z, 0.2))));
float2 sl = wn.xy / max(wn.z, 0.25);
float s = length(sl);
float mask = smoothstep(S0, S1, s) * (1.0 - O.b * FS) * (1.0 - saturate(W.a * 2.0)) * saturate((Far - D) / (0.3 * Far)) * K;
float4 res = float4(0, 0, 0, 0);
[branch] if (mask > 0.01) {
    float2 m = P.xy / 100.0;
    float foot = D * 0.0000125;                                   // piksel genisligi (m)
    float L = Cell, amp = 1.0, tot = 0.0, h = 0.0; float2 g = 0;
    for (int o = 0; o < 5; ++o) {
        float vis = saturate(2.0 - foot * 7.0 / L);
        float2 q = sl + g * BR;
        float2 dir = float2(q.y, -q.x) / max(length(q), 1e-3);
        float2 pp = m / L + o * 17.31; float2 ip = floor(pp), fp = pp - ip;
        float3 va = 0; float wt = 0.0;
        for (int i = -1; i <= 2; ++i) for (int j = -1; j <= 2; ++j) {
            float2 c = float2(i, j), ic = ip + c;
            float2 rnd = frac(sin(float2(dot(ic, float2(127.1, 311.7)), dot(ic, float2(269.5, 183.3)))) * 43758.5453);
            float2 e = fp - c - (rnd - 0.5) * 0.9;
            float we = exp(-2.2 * dot(e, e)), an = dot(e, dir) * 6.2832;
            va += float3(cos(an), -sin(an) * dir) * we; wt += we;
        }
        va /= wt;
        g += va.yz * 0.377 * amp * vis * mask * saturate(0.35 + s * 1.6);      // az egimde tek tek siyah cukur olmasin
        h += va.x * amp * vis; tot += amp;
        amp *= 0.85; L *= 0.44;
    }
    res = float4(g, h / tot * mask, smoothstep(R0, R1, length(sl + g)) * saturate(mask * 2.0));
}
return res;
"""

# uzak agaclar seyrek, aralari duz parlak yesildi (Karadeniz 900 m). Orman maskesinde zemin de agac tepesi gibi: hucre
# basina bir kubbe (7.5 m tac + 19 m kume). xy = egim eklentisi, z = kubbe yuksekligi 0..1 (aralar koyu), w = agac basina rastgele
CROWN = """
float f = O.b * saturate((D - Start) / (End - Start)) * K;
float4 res = float4(0, 0, 0.6, 0.5);
[branch] if (f > 0.01) {
    float2 m = P.xy / 100.0; float foot = D * 0.0000125;
    float2 g = 0; float h = 0.0, tot = 0.0, rr = 0.0;
    for (int o = 0; o < 2; ++o) {
        float size = o == 0 ? 7.5 : 19.0, amp = o == 0 ? 1.0 : 0.6;
        float vis = saturate(2.4 - foot * 3.0 / size);
        // izgara izi (Bolu 500 m: sira sira dokuma deseni) -> once eksen dondurulur, sonra 60-90 m dalgayla bukulur
        float2 mr = o == 0 ? float2(m.x * 0.819 - m.y * 0.574, m.x * 0.574 + m.y * 0.819) : float2(m.x * 0.940 + m.y * 0.342, m.y * 0.940 - m.x * 0.342);
        mr += size * 0.9 * float2(sin(mr.y / (size * 2.9) + 1.3 * sin(mr.x / (size * 6.1))), sin(mr.x / (size * 3.7) + 1.7 * sin(mr.y / (size * 5.3))));
        float2 pp = mr / size + o * 11.7; float2 ip = floor(pp), fp = pp - ip;
        float best = 0.0, br = 0.5; float2 bg = 0;
        for (int i = -1; i <= 1; ++i) for (int j = -1; j <= 1; ++j) {
            float2 c = float2(i, j), ic = ip + c;
            float3 rnd = frac(sin(float3(dot(ic, float2(127.1, 311.7)), dot(ic, float2(269.5, 183.3)), dot(ic, float2(419.2, 371.9)))) * 43758.5453);
            float2 e = fp - c - 0.05 - 0.9 * rnd.xy; float r = 0.50 + 0.42 * rnd.z;
            float hh = (1.0 - dot(e, e) / (r * r)) * (0.7 + 0.3 * rnd.z);
            if (hh > best) { best = hh; bg = -e / (r * r); br = rnd.x; }
        }
        bg = o == 0 ? float2(bg.x * 0.819 + bg.y * 0.574, bg.y * 0.819 - bg.x * 0.574) : float2(bg.x * 0.940 - bg.y * 0.342, bg.y * 0.940 + bg.x * 0.342);
        g += bg * amp * vis; h += lerp(0.6, best, vis) * amp; rr += lerp(0.5, br, vis) * amp; tot += amp;
    }
    res = float4(g * 0.75 * f, h / tot, rr / tot);
}
return res;
"""

# Yarik koyulugu + kaya katmani: tabakalar kot boyunca (hafif egik, dalgali), yalniz acik kayada
GULLYCOL = """
float v = X.z;
float3 c = C * (1.0 + max(v, 0.0) * RG - max(-v, 0.0) * VD);
c = lerp(c, c * float3(0.86, 0.95, 0.72), saturate(-v * 1.6) * (1.0 - X.w) * 0.7);      // yarik dibi: ince toprak, cali
[branch] if (X.w * ST > 0.01) {
    float2 m = P.xy / 100.0; float foot = D * 0.0000125;
    float z = P.z / 100.0 + dot(m, float2(0.05, 0.034)) + 11.0 * sin(m.x / 530.0 + 1.7 * sin(m.y / 410.0)) + (Noise - 0.5) * 5.0;
    float2 zz = float2(z / 19.0, z / 5.3); float2 zi = floor(zz), zf = zz - zi; zf = zf * zf * (3.0 - 2.0 * zf);
    float2 a = frac(sin(zi * 91.17 + float2(3.1, 7.7)) * 4375.85), b = frac(sin((zi + 1.0) * 91.17 + float2(3.1, 7.7)) * 4375.85);
    float2 bn = lerp(a, b, zf);
    float fine = saturate(1.6 - foot * 0.8);
    float band = (bn.x - 0.5) * 1.2 + (bn.y - 0.5) * 0.9 * fine;
    float st = X.w * ST * saturate(2.0 - foot * 0.16);
    c *= 1.0 + band * st;
    c = lerp(c, c * float3(1.10, 0.97, 0.86), saturate(bn.x * 2.0 - 1.0) * st);          // demirli sicak tabaka
}
return c;
"""

# Tarla penceresi: konumdan karo pikseline geçiş ve 3 x 3 yumuşak oylama. Kazanan parsel sınırın hangi yanında olunduğunu
# söyler; renk yalnızca o parselin piksellerinden alınır, böylece sınır uydu pikseli kadar yumuşak değil keskin olur.
# Yerleştirici de aynı kuralla ekin diker (TRFlora.cpp, FReader::Crop).
TARLA = """
float2 q = P.xy / 100.0 - HY.xy;
float2 t = float2(HU.x + HU.y * q.x + HU.z * q.y + HU.w * q.x * q.y + HE.x * q.x * q.x + HE.y * q.y * q.y,
                  HV.x + HV.y * q.x + HV.z * q.y + HV.w * q.x * q.y + HE.z * q.x * q.x + HE.w * q.y * q.y);
float2 uz = abs(t - HY.zw);
float ic = saturate(HG * (860.0 - max(uz.x, uz.y)) / 80.0);
float2 tdx = ddx(t), tdy = ddy(t);
float ayak = max(length(tdx), length(tdy));                          // ekran pikselinin boyu, doku pikseli
int tur = 0; float yon = 0.0, pay = 1.0; float3 renk = 0.0;
[branch] if (ic > 0.0 && ayak < 1.6) {
    // sınır ~4 m ve ~1,3 m'lik gürültüyle en çok 2,5 m oynar: uydu pikselinin yuvarlak köşesi yerine otlu, girintili kenar
    float2 k1 = q / 4.1, k2 = q / 1.3 + 3.7, j1 = floor(k1), j2 = floor(k2), e1 = frac(k1), e2 = frac(k2);
    e1 = e1 * e1 * (3 - 2 * e1); e2 = e2 * e2 * (3 - 2 * e2);
#define H3(c) (frac(sin(float2(dot(c, float2(127.1, 311.7)), dot(c, float2(269.5, 183.3)))) * 43758.5453) - 0.5)
    float2 oyna = lerp(lerp(H3(j1), H3(j1 + float2(1, 0)), e1.x), lerp(H3(j1 + float2(0, 1)), H3(j1 + float2(1, 1)), e1.x), e1.y)
                + 0.6 * lerp(lerp(H3(j2), H3(j2 + float2(1, 0)), e2.x), lerp(H3(j2 + float2(0, 1)), H3(j2 + float2(1, 1)), e2.x), e2.y);
    float2 ts = t + oyna * 0.42;
    int2 i0 = int2(floor(ts)); float2 f = ts - i0;
    float3 wx = float3(0.5 * (1 - f.x) * (1 - f.x), 0.75 - (f.x - 0.5) * (f.x - 0.5), 0.5 * f.x * f.x);
    float3 wy = float3(0.5 * (1 - f.y) * (1 - f.y), 0.75 - (f.y - 0.5) * (f.y - 0.5), 0.5 * f.y * f.y);
    int id[9]; float wg[9]; float3 rk[9];
    for (int k = 0; k < 9; ++k) {
        int2 o = int2(k % 3, k / 3);
        int3 at = int3((i0 + o - 1) & 2047, 0);
        int2 v = int2(Veri.Load(at).rg * 255.0 + 0.5);
        id[k] = v.x < 32 ? 0 : (v.x >> 5) * 256 + v.y;
        wg[k] = wx[o.x] * wy[o.y];
        rk[k] = Renk.Load(at).rgb;
    }
    float ilk = -1.0, ikinci = 0.0; int kim = 0;
    for (int a = 0; a < 9; ++a) {
        float s = 0.0; bool once = false;
        for (int b = 0; b < 9; ++b) if (id[b] == id[a]) { s += wg[b]; if (b < a) once = true; }
        if (once) continue;
        if (s > ilk) { ikinci = max(ilk, 0.0); ilk = s; kim = id[a]; } else ikinci = max(ikinci, s);
    }
    float top = 0.0;
    for (int c = 0; c < 9; ++c) if (id[c] == kim) { renk += rk[c] * wg[c]; top += wg[c]; }
    renk /= max(top, 1e-4);
    tur = kim >> 8; yon = (kim & 255) * 0.01227185; pay = ilk - ikinci;
} else if (ic > 0.0) {
    int2 v = int2(Veri.Load(int3(int2(floor(t)) & 2047, 0)).rg * 255.0 + 0.5);
    tur = v.x >> 5; yon = v.y * 0.01227185;
}
// Uzakta parsel pikselden küçülür: orada ara boyları hazır dokudan süzülmüş renk okunur.
[branch] if (ic > 0.0 && ayak > 0.375) renk = lerp(renk, Renk.SampleGrad(RenkSampler, t / 2048.0, tdx / 2048.0, tdy / 2048.0).rgb, saturate(ayak * 1.6 - 0.6));
// Yerel karşıtlık: iz, kuru yatak ve tuzlu düzlüğün çevresine göre parlaklığı. Parlak tonlar kısılırken bunlar siliniyordu.
float yerel = 1.0;
[branch] if (ic > 0.0) {
    const float3 K = float3(0.3, 0.59, 0.11);
    // uydu pikseli yakında bulanık leke olmasın: okunan yer ~25 m ve ~9 m'lik gürültüyle bükülür, sınırlar girintili çıkar
    float2 b1 = t / 3.3, b2 = t / 1.2 + 5.3, i1 = floor(b1), i2 = floor(b2), f1 = frac(b1), f2 = frac(b2);
    f1 = f1 * f1 * (3 - 2 * f1); f2 = f2 * f2 * (3 - 2 * f2);
#define H2(c) frac(sin(float2(dot(c, float2(127.1, 311.7)), dot(c, float2(269.5, 183.3)))) * 43758.5453)
    float2 buk = lerp(lerp(H2(i1), H2(i1 + float2(1, 0)), f1.x), lerp(H2(i1 + float2(0, 1)), H2(i1 + float2(1, 1)), f1.x), f1.y) - 0.5;
    buk += 0.5 * (lerp(lerp(H2(i2), H2(i2 + float2(1, 0)), f2.x), lerp(H2(i2 + float2(0, 1)), H2(i2 + float2(1, 1)), f2.x), f2.y) - 0.5);
    float ince = dot(Renk.SampleLevel(RenkSampler, (t + 1.7 * buk) / 2048.0, clamp(log2(max(ayak, 1e-4)), 0.6, 4.0)).rgb, K);
    float genis = 0.5 * dot(Renk.SampleLevel(RenkSampler, t / 2048.0, 4.0).rgb + Renk.SampleLevel(RenkSampler, t / 2048.0, 6.0).rgb, K);
    yerel = lerp(1.0, clamp(ince / max(genis, 0.01), 0.4, 2.2), ic * saturate((840.0 - max(uz.x, uz.y)) / 500.0));
}
Bilgi = float4(tur, yon, pay, yerel);
return float4(renk, ic);
"""
# Kırın yüzeyi (kir_dokusu.py'nin dizileri ve deseni). Uydunun bulanık lekesi örtünün payına çevrilir ve öbek deseniyle eşiklenir: her
# yükseklikte ot ile çıplak toprağın sınırı keskin ve girintilidir. Uzaklaştıkça iş yakındaki taramadan havadan çekilen taramaya, oradan
# çalı beneklerine ve uydunun kendisine geçer; hepsi pikselin yerdeki boyuna bakar. Çıkan renk uydunun tonunu ve ortalamasını korur.
# Çıktı: renk; Kabart = xy eğim (dünya), z pürüz, w kapanma. Dizi katlarının sırası ve adı kir_dokusu.py KATLAR ile aynıdır.
KIR = """
struct FKir {
    float2 Yer(float i) { return frac(sin(i * float2(12.9898, 78.233) + 0.7) * 43758.5453); }
    float4 Al(Texture2DArray T, SamplerState S, float2 m, float boyut, float kat, float i, float2 dx, float2 dy) {
        return T.SampleGrad(S, float3(m / boyut + Yer(i), kat), dx / boyut, dy / boyut);
    }
    // Tarama yinelenmesin: iki komşu dilim ayrı yerden (gerekirse ayrı taramadan) okunur, yüksekliğe göre birbirine geçer.
    void Cift(Texture2DArray TR, Texture2DArray TY, SamplerState S, float2 m, float2 boyut, float2 kat, float n, float2 dx, float2 dy, out float4 r, out float4 y) {
        float c = 2.0 * floor(n * 0.5 + 0.5), t = 2.0 * floor(n * 0.5) + 1.0, f = smoothstep(0.32, 0.68, abs(n - c));
        r = 0; y = 0;
        [branch] if (f < 0.999) { r = Al(TR, S, m, boyut.x, kat.x, c, dx, dy); y = Al(TY, S, m, boyut.x, kat.x, c, dx, dy); }
        [branch] if (f > 0.001) {
            float4 r2 = Al(TR, S, m, boyut.y, kat.y, t, dx, dy), y2 = Al(TY, S, m, boyut.y, kat.y, t, dx, dy);
            f = saturate(f + (r2.a - r.a) * 4.0 * f * (1.0 - f));
            r = lerp(r, r2, f); y = lerp(y, y2, f);
        }
    }
};
FKir K;
SamplerState S = Material.Wrap_WorldGroupSettings;
#define DESEN(q, b, a, c) Desen.SampleGrad(S, (q) / (b), (a) / (b), (c) / (b))
const float3 L = float3(0.3, 0.59, 0.11);
float2 m = P.xy / 100.0, dx = ddx(m), dy = ddy(m);
float2 q = float2(m.x * 0.8 - m.y * 0.6, m.x * 0.6 + m.y * 0.8), qx = ddx(q), qy = ddy(q);
float boy = max(length(dx), length(dy));                              // ekran pikselinin yerdeki boyu, m
int tur = int(B.x + 0.5);
float ekili = tur > 0 && tur < 7 ? 1.0 : 0.0;
float lg = log2(clamp(B.w, 0.35, 2.8));
float4 g1 = DESEN(m, 613.0, dx, dy), g2 = DESEN(q, 97.0, qx, qy), g3 = DESEN(m, 17.0, dx, dy);
float n = saturate(0.5 + (0.36 * g1.r + 0.34 * g2.r + 0.30 * g3.r - 0.5) * 1.55);
float yesil = saturate(W.x * 1.4 + (C.g * 1.03 - C.r) / max(C.g, 1e-3) * 7.0);
// örtünün payı: uydunun koyu yerinde ot sıklaşır, açık yerinde ve izde toprak çıkar
float pay = tur == 6 ? 0.04 : tur == 1 ? 0.80 : tur == 7 ? 0.88 : ekili > 0.5 ? 0.12 : saturate(Ortu + 0.35 * W.x - 0.25 * W.z + 0.12 * yesil - 0.95 * lg);
float yari = 0.075 + 0.5 * saturate(boy / 5.0);
float ham = (pay * 1.12 - 0.06 - n) / yari;                           // > 0 ot, < 0 toprak
float yakin = saturate(1.35 - boy * 1.8);
float4 ot = float4(0.25, 0.25, 0.25, 0.5), top = ot, oty = float4(0.5, 0.5, 0.95, 1.0), topy = oty;
[branch] if (yakin > 0.0) {
    float sira = g2.a * 6.0 + (g3.r - 0.5) * 3.6;                     // sınırı öbekler çizer: düzgün dalga iç içe halkalar bırakıyordu
    bool canli = yesil > 0.25 + 0.5 * g3.r;
    [branch] if (ham > -1.7) K.Cift(Renk, Yuzey, S, m, canli ? float2(2.0, 2.4) : float2(2.2, 2.7), canli ? float2(4, 5) : float2(0, 0), sira, dx, dy, ot, oty);
    [branch] if (ham < 1.7) K.Cift(Renk, Yuzey, S, m, ekili > 0.5 ? float2(2.6, 3.1) : float2(3.6, 2.3), ekili > 0.5 ? float2(3, 3) : float2(2, 1), sira + 40.0, dx, dy, top, topy);
}
float o = smoothstep(-1.0, 1.0, ham + (ot.a - top.a) * 1.6 * yakin);
float4 yz = lerp(topy, oty, o);
float3 doku = pow(max(lerp(top.rgb, ot.rgb, o) * 4.0, 0.02), Taneli * yakin);
// ot ve toprak tonu; ortalaması 1'dir, uydunun tonu bozulmaz
float3 tt = ekili > 0.5 ? float3(1.06, 1.03, 0.98) : float3(1.20, 1.17, 1.02), ott = ekili > 0.5 ? float3(1, 1, 1) : float3(0.77, 0.81, 0.64);
float3 ton = lerp(tt, ott, o) / lerp(tt, ott, saturate(pay));
// uydunun kendi lekesi yakında geri çekilir (yerini öbekler aldı), uzakta belirginleşir
float duz = pow(max(B.w, 0.1), ekili > 0.5 ? 0.3 : lerp(0.65, -0.45, saturate(1.0 - boy / 3.0)));
// havadan taramalar: 24-27 m ve 88 m
float4 a1, bos; K.Cift(Renk, Yuzey, S, q, float2(24.0, 29.0), float2(6, 7), g1.a * 9.0 + (g2.r - 0.5) * 3.2, qx, qy, a1, bos);
float4 a2; K.Cift(Renk, Yuzey, S, m, float2(83.0, 97.0), float2(6, 6), 20.0 - g1.a * 6.0 + (g2.r - 0.5) * 2.0, dx, dy, a2, bos);
float3 hv = pow(max(a1.rgb * 4.0, 0.02), 0.85) * pow(max(a2.rgb * 4.0, 0.02), 0.7);
hv = lerp(dot(hv, L).xxx, hv, 0.40) * float3(0.99, 1.005, 0.985);
// uzakta desenin yinelenmesi ufka doğru çizgi olur: orada yalnızca uydu kalır
float uzak = saturate(1.35 - boy / 9.0);
hv = pow(hv, Havadan * lerp(0.35, 1.0, saturate(boy * 6.0)) * uzak * (ekili > 0.5 ? 0.55 : 1.0));
ton = lerp(float3(1, 1, 1), ton, uzak);
float3 c = C * duz * ton * doku * hv;
float2 egim = float2(yz.x, yz.y) * 2.0 - 1.0;
egim *= Kabartma * yakin * (1.0 - 0.6 * ekili * (tur == 6 ? 0.0 : 1.0));
c *= lerp(1.0, yz.w, 0.75 * yakin);
[branch] if (D > 4500.0 && boy < 3.0 && ekili < 0.5 && tur != 7) {    // çalılar ve patikalar: modeller seyrelince yerlerini alır
    float gor = saturate((D - 4500.0) / 9000.0) * saturate(1.6 - boy * 0.6) * (1.0 - saturate(W.w * 2.5));
    float2 gun = View.AtmosphereLightDirection[0].xy; gun /= max(length(gun), 0.2);
    float s1 = DESEN(m, 41.0, dx, dy).b, k1 = DESEN(m + gun * 0.75, 41.0, dx, dy).b;
    float s2 = DESEN(q, 87.0, qx, qy).b, k2 = DESEN(q + float2(gun.x * 0.8 - gun.y * 0.6, gun.x * 0.6 + gun.y * 0.8) * 1.5, 87.0, qx, qy).b;
    float sik = saturate(0.75 * o + 0.9 * g1.r - 0.35 - 0.7 * saturate(lg * 2.0));
    float cal = smoothstep(0.12, 0.45, s1) * smoothstep(0.35, 0.6, sik) + smoothstep(0.12, 0.45, s2) * smoothstep(0.55, 0.85, sik);
    float gol = saturate(k1 * 1.6 - s1 * 1.2) * smoothstep(0.35, 0.6, sik) + saturate(k2 * 1.6 - s2 * 1.2) * smoothstep(0.55, 0.85, sik);
    c *= 1.0 - 0.5 * saturate(gol) * gor * Cali;
    c = lerp(c, C * duz * float3(0.36, 0.44, 0.27) * (0.65 + 0.9 * max(s1, s2)), saturate(cal) * gor * Cali);
    float iz = g2.g * saturate(1.3 - 1.6 * o) + DESEN(q, 311.0, qx, qy).g * 0.8;
    c *= 1.0 + 0.30 * saturate(iz) * gor * saturate(1.5 - boy);
}
Kabart = float4(egim, lerp(0.95, yz.z, yakin), lerp(1.0, yz.w, yakin));
return c;
"""
# Oylama piksel başına bir kez yapılır; aşağıdakiler onun sonucunu okur.
OY = """
float3 renk = R.rgb; float ic = R.a, yon = B.y, pay = B.z; int tur = int(B.x + 0.5);
"""
TARLA_RENK = OY + """
float3 o = C; float bahar = Mevsim * saturate(W.g + 0.7 * W.b + 0.5 * W.r) * (1.0 - W.a);
o = lerp(C, renk, ic);
if (tur > 0 && tur < 7) bahar *= 1.0 - ic;                           // ekinin rengi takvimden zaten gelir
return lerp(o, dot(o, float3(0.3, 0.59, 0.11)) * float3(0.66, 0.86, 0.36), bahar * 0.72);
"""
# Tarlanın yüzeyi, parselin kendi yönünde. xy eğim eklentisi (dünya), z parlaklık çarpanı, w ekili alan (0..1), havaalanında -1.
TARLA_YUZEY = OY + """
if (tur == 0) return float4(0, 0, 1, 0);
if (tur == 7) return float4(0, 0, 1, -ic);                            // havaalanı: biçilmiş ot, kent kaplaması değil
float2 m = P.xy / 100.0;
float sn = sin(yon), cs = cos(yon);
float2 dik = float2(sn, cs);                                         // sıraya dik yön; dünyada y güneye artar
float v = dot(m, dik), u = dot(m, float2(cs, -sn));
float boy = max(length(ddx(m)), length(ddy(m)));                     // ekran pikselinin yerdeki boyu, m
float2 h = frac(sin(floor(float2(v / 0.9, u / 1.7))) * 43758.5453);
float isik = 1.0, egim = 0.0;
#define CIZGI(aralik) saturate(1.6 - 3.2 * boy / (aralik))
#define TEKER(aralik, en) (1.0 - smoothstep(en, en + 0.12 + boy * 0.7, min(abs(abs(frac(v / (aralik)) - 0.5) * (aralik) - 0.9), 9.0)))
if (tur == 1) {                                                      // anız: 16 cm sıra, biçerdöver geçişleri, teker izi
    float a = v * 39.27; isik += 0.10 * cos(a) * CIZGI(0.16); egim = 0.10 * sin(a) * CIZGI(0.16);
    isik += (frac(v / 11.2) < 0.5 ? 0.075 : -0.075) * CIZGI(5.6);
    isik += 0.10 * (1.0 - smoothstep(0.35, 0.6, abs(frac(v / 5.6 + 0.02 * sin(u * 0.21)) - 0.5) * 5.6)) * CIZGI(2.8);      // hasattan kalan saman sırası
    isik *= 1.0 - 0.16 * TEKER(22.4, 0.22) * CIZGI(1.4);
} else if (tur == 6) {                                               // sürülmüş: 35 cm karık, pulluk geçişi, kesek
    float a = v * 17.95 + 0.5 * sin(u * 0.6 + h.x);
    isik += 0.20 * cos(a) * CIZGI(0.35); egim = 0.42 * sin(a) * CIZGI(0.35);
    isik += (frac(v / 5.6) < 0.5 ? 0.06 : -0.06) * CIZGI(2.8);
} else if (tur == 5) {                                               // yonca: biçme şeridi
    isik += 0.10 * cos(v * 1.745 + 0.25 * sin(u * 0.13)) * CIZGI(3.6) + (frac(v / 43.0) < 0.42 ? 0.07 : -0.05) * CIZGI(20.0);
} else {                                                             // pancar, mısır, ayçiçeği: sıra arası gölge, teker izi
    float ara = tur == 2 ? 0.45 : 0.70;
    float a = v * 6.2832 / ara; isik += 0.22 * cos(a) * CIZGI(ara); egim = 0.18 * sin(a) * CIZGI(ara);
    isik *= 1.0 - 0.22 * TEKER(27.0, 0.25) * CIZGI(1.4);
}
isik *= 1.0 - 0.10 * (1.0 - smoothstep(0.03, 0.16, pay)) * saturate(1.6 - boy);     // sürülmeyen sınır şeridi
return float4(dik * egim * ic, lerp(1.0, isik, ic), ic);
"""
# Ekinin içinden bakınca yer topraktır; ekinin rengi yerleştirilen bitkiler seyrelirken zemine geçer (TRFlora.cpp, TierAt).
TARLA_TOPRAK = OY + """
if (tur < 2 || tur > 5) return C;
float son = tur == 2 ? 12000.0 : tur == 5 ? 7200.0 : 14000.0;
float l = dot(C, float3(0.3, 0.59, 0.11));
return lerp(C, Toprak * lerp(0.85, 1.15, saturate(l * 4.0)), ic * (tur == 5 ? 0.3 : 0.8) * (1.0 - smoothstep(son * 0.40, son * 0.78, D)));
"""

# Kar ve alpin kaya (taban karolari TEXCOORD_1 = (kot km, kuzeye bakis); Ankara pilot karolarinda 0 -> etkisiz).
SNOW = """
float e = E * 1000.0 + Nth * NorthBonus + (Noise - 0.5) * NoiseM;
float steep = 1.0 - saturate(N.z);
float s = smoothstep(Line - Fade, Line + Fade, e);
s *= 1.0 - smoothstep(0.35, 0.6, steep);            // cok dik yuzde kar tutmaz
Ek = float4(0, 0, 1, 0);
// Hava durumunun karı düz bir boya değil, dolan bir örtüdür: çukur ve rüzgâr altı önce ağarır; kesek, anız ve ot ucu en son kapanır.
[branch] if (WS > 0.001) {
    struct FYigin {
        float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
        float n(float2 p) {
            float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
            return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y);
        }
    } y;
    const float3 L = float3(0.3, 0.59, 0.11);
    float2 m = P.xy / 100.0, r = float2(m.x * 0.82 + m.y * 0.57, m.y * 0.82 - m.x * 0.57);   // rüzgâr kuzeybatıdan: yığıntılar o yöne uzar
    float boy = max(length(ddx(m)), length(ddy(m))), l = dot(C, L);
    float gor = saturate(1.6 - boy / 5.0), ufak = saturate(1.5 - boy / 0.45);
    float2 q = float2(r.x / 31.0, r.y / 8.5) + float2(y.n(m / 23.0), y.n(m / 17.0 + 9.0)) * 2.1, u = float2(r.x / 2.6, r.y / 0.62) + y.n(m / 3.1) * 0.9;
    float yigin = lerp(0.5, y.n(q), gor), dalga = lerp(0.5, y.n(u), ufak);
    float ince = clamp(dot(F, L) / max(l, 0.01) - 1.0, -0.6, 0.9);                            // toprağın ve otun kendi dokusu
    float genis = y.n(m / 190.0), yuk = 0.5 + 0.34 * (yigin - 0.5) + 0.42 * (genis - 0.5) + 0.42 * ince + 0.14 * (dalga - 0.5) + 0.24 * (Noise - 0.5);
    float dolu = lerp(-0.25, 0.93, WS) - 0.20 * (1.0 - saturate(l * 3.4)) - 0.22 * W.a        // koyu sürülmüş toprakta erir, kentte çiğnenir
        + 0.10 * Nth + 0.40 * saturate(E - 1.12) - 1.5 * smoothstep(0.22, 0.55, steep);
    float yari = 0.10 + 0.16 * saturate(boy / 4.0), agac = O.b * saturate((D - 15000.0) / 35000.0);
    float ort = smoothstep(yuk - yari, yuk + yari, dolu);
    ort = lerp(ort, 0.62 * WS * smoothstep(0.35, 0.95, H.z), agac);                             // uzak ormanda yalnızca tepe dalları ağarır
    s = max(s, ort);
    // Rüzgârın oyduğu dalgalar: eğimi ışığa, kalınlığı renge yansır
    float2 e = float2(y.n(q + float2(0.05, 0)) - y.n(q - float2(0.05, 0)), y.n(q + float2(0, 0.05)) - y.n(q - float2(0, 0.05))) * float2(1.0 / 31.0, 1.0 / 8.5) * 10.0 * 0.34 * gor;
    e += float2(y.n(u + float2(0.05, 0)) - y.n(u - float2(0.05, 0)), y.n(u + float2(0, 0.05)) - y.n(u - float2(0, 0.05))) * float2(1.0 / 2.6, 1.0 / 0.62) * 10.0 * 0.055 * ufak;
    e *= ort * (1.0 - agac);
    Ek = float4(e.x * 0.82 - e.y * 0.57, e.x * 0.57 + e.y * 0.82, lerp(1.0, lerp(0.86, 1.02, saturate(0.5 * genis + 0.5 * yigin + 0.12 * dalga)), WS), agac);
}
return saturate(s);
"""

ALPINE = """
float e = E * 1000.0 + (Noise - 0.5) * NoiseM;
return max(R, smoothstep(Start, End, e) * Amount);
"""

STEPPE = """
float l = dot(C, float3(0.3, 0.59, 0.11));
return lerp(float3(l, l, l), C, Sat) * T;
"""


class Mat:
    def __init__(self, name):
        self.path = "%s/%s" % (PACKAGE, name)
        if unreal.EditorAssetLibrary.does_asset_exist(self.path):
            self.m = unreal.EditorAssetLibrary.load_asset(self.path)
            mel.delete_all_material_expressions(self.m)
        else:
            self.m = tools.create_asset(name, PACKAGE, unreal.Material, unreal.MaterialFactoryNew())
        self.y = 0

    def node(self, klass, x=-1200):
        self.y += 110
        return mel.create_material_expression(self.m, klass, x, self.y)

    def link(self, a, a_pin, b, b_pin):
        if not mel.connect_material_expressions(a, a_pin, b, b_pin):
            report["failed"].append("baglanti %s.%s -> %s" % (type(a).__name__, a_pin, b_pin))

    def out(self, node, pin, prop):
        if not mel.connect_material_property(node, pin, getattr(unreal.MaterialProperty, prop)):
            report["failed"].append("cikis " + prop)

    def scalar(self, name, value):
        e = self.node(unreal.MaterialExpressionScalarParameter, -2200)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", float(value))
        return e

    def vector(self, name, rgb):
        e = self.node(unreal.MaterialExpressionVectorParameter, -2200)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return e

    def const3(self, rgb):
        e = self.node(unreal.MaterialExpressionConstant3Vector, -1600)
        e.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return e

    def texture(self, name, asset, sampler, uv=None, shared=True):
        e = self.node(unreal.MaterialExpressionTextureSampleParameter2D, -1600)
        e.set_editor_property("parameter_name", name)
        tex = unreal.EditorAssetLibrary.load_asset(asset) if asset else None
        if asset and tex is None:
            report["failed"].append("doku yok: " + asset)
        if tex is not None:
            e.set_editor_property("texture", tex)
        e.set_editor_property("sampler_type", sampler)
        if shared:
            try:
                e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
            except Exception as exc:
                report["warnings"].append("sampler_source: %s" % exc)
        if uv is not None:
            self.link(uv, "", e, "UVs")
        return e

    def array(self, name, asset, sampler, uvw, dx, dy):
        """Texture2DArray ornegi, turev disaridan (parca sinirinda mip sicramasi olmasin); build_national_building_material ile ayni."""
        e = self.node(unreal.MaterialExpressionTextureSampleParameter2DArray, -1600)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("mip_value_mode", unreal.TextureMipValueMode.TMVM_DERIVATIVE)
        tex = unreal.EditorAssetLibrary.load_asset(asset)
        if tex is None:
            report["failed"].append("dizi yok: " + asset)
        else:
            e.set_editor_property("texture", tex)
        e.set_editor_property("sampler_type", sampler)
        e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        pins = [str(q) for q in mel.get_material_expression_input_names(e)]
        self.link(uvw, "", e, pins[0])
        self.link(dx, "", e, next((q for q in pins if "DDX" in q.upper()), "DDX(UVs)"))
        self.link(dy, "", e, next((q for q in pins if "DDY" in q.upper()), "DDY(UVs)"))
        return e

    def op(self, klass, a, b, a_pin="", b_pin=""):
        e = self.node(klass, -900)
        self.link(a, a_pin, e, "A")
        self.link(b, b_pin, e, "B")
        return e

    def lerp(self, a, b, alpha, a_pin="", b_pin="", alpha_pin=""):
        e = self.node(unreal.MaterialExpressionLinearInterpolate, -500)
        self.link(a, a_pin, e, "A")
        self.link(b, b_pin, e, "B")
        self.link(alpha, alpha_pin, e, "Alpha")
        return e

    def mask(self, src, pin, channels):
        e = self.node(unreal.MaterialExpressionComponentMask, -1400)
        for c in "rgba":
            e.set_editor_property(c, c in channels)
        self.link(src, pin, e, "")
        return e

    def custom(self, code, inputs, out_type):
        e = self.node(unreal.MaterialExpressionCustom, -700)
        e.set_editor_property("code", code)
        e.set_editor_property("output_type", out_type)
        ins = []
        for name in inputs:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", name)
            ins.append(ci)
        e.set_editor_property("inputs", ins)
        return e


def kir_dokulari(k):
    """kir_dokusu.py'nin çıktıları: PNG yeniyse yeniden alınır. KIR düğümünün doku girdilerini döndürür."""
    klasor, hedef = os.path.join(aktarim.malzemeler.project, "Saved", "Uretilen", "Zemin").replace("\\", "/"), SURF + "/kir"
    icerik = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
    def eski(ad, dosyalar):
        varlik = icerik + hedef[len("/Game/"):] + f"/{ad}.uasset"
        return not os.path.exists(varlik) or any(os.path.getmtime(d) > os.path.getmtime(varlik) for d in dosyalar)
    girdi = []
    for pin, ad, on, tur in (("Renk", "TA_KirRenk", "kir_renk", "renk_alfa"), ("Yuzey", "TA_KirYuzey", "kir_yuzey", "veri")):
        dosyalar = [f"{klasor}/{on}_{i}.png" for i in range(8)]
        if eski(ad, dosyalar): aktarim.dizi(f"{hedef}/{ad}", dosyalar, tur)
        girdi.append((pin, f"{hedef}/{ad}", ST.SAMPLERTYPE_COLOR if pin == "Renk" else ST.SAMPLERTYPE_LINEAR_COLOR))
    if eski("T_KirDesen", [f"{klasor}/kir_desen.png"]):
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name, t.automated, t.save, t.replace_existing = f"{klasor}/kir_desen.png", hedef, "T_KirDesen", True, False, True
        tools.import_asset_tasks([t])
        desen = unreal.load_asset(f"{hedef}/T_KirDesen")
        for ozellik, deger in (("srgb", False), ("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP), ("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD), ("never_stream", True)):
            desen.set_editor_property(ozellik, deger)
        unreal.EditorAssetLibrary.save_asset(f"{hedef}/T_KirDesen", only_if_is_dirty=False)
    girdi.append(("Desen", f"{hedef}/T_KirDesen", ST.SAMPLERTYPE_LINEAR_COLOR))
    sonuc = []
    for pin, yol, ornek in girdi:
        o = k.node(unreal.MaterialExpressionTextureObject, -2400)
        o.set_editor_property("texture", unreal.load_asset(yol))
        o.set_editor_property("sampler_type", ornek)
        sonuc.append((pin, o, ""))
    return sonuc


def ready(name):
    path = "%s/%s" % (PACKAGE, name)
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        raise RuntimeError(path + " yok: once Konya dunyasi kurulmali")
    return path


TARLA_MPC = PACKAGE + "/MPC_AISimNight"
TARLA_BOY = 2048


def tarla_dokusu(name, srgb):
    """Çalışırken doldurulan boş doku (TRFields). Sıkıştırılmaz: parça parça yazılır."""
    path = "%s/%s" % (PACKAGE, name)
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        satir = b"\0" + b"\0" * (TARLA_BOY * 4)
        parca = lambda ad, veri: struct.pack(">I", len(veri)) + ad + veri + struct.pack(">I", zlib.crc32(ad + veri))
        png = b"\x89PNG\r\n\x1a\n" + parca(b"IHDR", struct.pack(">IIBBBBB", TARLA_BOY, TARLA_BOY, 8, 6, 0, 0, 0)) + \
            parca(b"IDAT", zlib.compress(satir * TARLA_BOY)) + parca(b"IEND", b"")
        dosya = os.path.join(tempfile.mkdtemp(), name + ".png")
        with open(dosya, "wb") as f:
            f.write(png)
        task = unreal.AssetImportTask()
        task.filename, task.destination_path, task.destination_name = dosya, PACKAGE, name
        task.automated, task.save, task.replace_existing = True, False, True
        tools.import_asset_tasks([task])
    tex = unreal.EditorAssetLibrary.load_asset(path)
    for prop, value in (("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP), ("srgb", srgb),
                        ("never_stream", True), ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE if srgb else unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                        ("address_x", unreal.TextureAddress.TA_WRAP), ("address_y", unreal.TextureAddress.TA_WRAP), ("lod_group", unreal.TextureGroup.TEXTUREGROUP_PIXELS2D),
                        ("filter", unreal.TextureFilter.TF_TRILINEAR if srgb else unreal.TextureFilter.TF_NEAREST)):  # grup süzmeden okur; geniş ortalama blok blok kesilirdi
        tex.set_editor_property(prop, value)
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    return tex


def tarla_parametreleri():
    """Bir malzeme en çok iki parametre kümesi okuyabilir (öteki hava), bu yüzden gece kümesine eklenir."""
    mpc = unreal.EditorAssetLibrary.load_asset(TARLA_MPC)
    sayi, vektor = list(mpc.get_editor_property("scalar_parameters")), list(mpc.get_editor_property("vector_parameters"))
    var = {str(p.get_editor_property("parameter_name")) for p in sayi + vektor}
    yeni = [ad for ad in ("TarlaGuc", "TarlaMevsim") if ad not in var]
    for ad in yeni:
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", ad)
        sayi.append(p)
    if yeni:
        mpc.set_editor_property("scalar_parameters", sayi)
        unreal.EditorAssetLibrary.save_asset(TARLA_MPC, only_if_is_dirty=False)
    eksik = [ad for ad in ("TarlaYer", "TarlaU", "TarlaV", "TarlaEgri") if ad not in var]
    for ad in eksik:
        p = unreal.CollectionVectorParameter()
        p.set_editor_property("parameter_name", ad)
        p.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
        vektor.append(p)
    if eksik:
        mpc.set_editor_property("vector_parameters", vektor)
        unreal.EditorAssetLibrary.save_asset(TARLA_MPC, only_if_is_dirty=False)
    return mpc


def build():
    k = Mat(NAME)
    OT = unreal.CustomMaterialOutputType
    # Cesium'un bagladigi glTF parametreleri
    base = k.texture("baseColorTexture", "/Engine/EngineResources/WhiteSquareTexture", ST.SAMPLERTYPE_COLOR, shared=False)
    base_f = k.vector("baseColorFactor", (1, 1, 1))
    # S2 10 m/px yakinda bulanik buyutuluyor, parsel sinirlari yumusak (konya_tarla 60 m). Keskinlestirme
    # (unsharp mask): ayni dokunun +-1 piksel komsulari (4 ornek) -> c + K * (c - ort). Mesafeyle soner (uzakta mip).
    tc0 = k.node(unreal.MaterialExpressionTextureCoordinate, -2400)
    texel = k.scalar("MacroSharpenTexel", 1.0 / 1024.0)
    uv_a = k.custom("return float4(UV.x + T, UV.y, UV.x - T, UV.y);", ["UV", "T"], OT.CMOT_FLOAT4)
    uv_b = k.custom("return float4(UV.x, UV.y + T, UV.x, UV.y - T);", ["UV", "T"], OT.CMOT_FLOAT4)
    for u in (uv_a, uv_b):
        k.link(tc0, "", u, "UV")
        k.link(texel, "", u, "T")
    nb = [k.texture("baseColorTexture", "/Engine/EngineResources/WhiteSquareTexture", ST.SAMPLERTYPE_COLOR,
                    k.mask(u, "", ch), shared=False) for u, ch in ((uv_a, "rg"), (uv_a, "ba"), (uv_b, "rg"), (uv_b, "ba"))]
    # yakinda (S2 pikseli ekranda >= 8 px) keskinlestirme bulanik koyu lekeleri sertlestirip "bulasik" yapiyordu
    # (pasabagi_yakin): agirlik ekran-piksel/doku-pikseli oranina gore (<= 2 tam, >= 8 kapali).
    sharp = k.custom("""float f = 1.0 - saturate(D / max(End, 1.0));
float tpp = max(length(ddx(UV)), length(ddy(UV))) / max(T, 1e-6);
float ppt = 1.0 / max(tpp, 1e-4);
f *= saturate((8.0 - ppt) / 6.0);
float3 avg = (A + B + C2 + E) * 0.25;
return max(M + (M - avg) * K * f, 0.0);""", ["M", "A", "B", "C2", "E", "K", "D", "End", "UV", "T"], OT.CMOT_FLOAT3)
    k.link(tc0, "", sharp, "UV")
    k.link(texel, "", sharp, "T")
    k.link(base, "RGB", sharp, "M")
    for t, pin in zip(nb, ("A", "B", "C2", "E")):
        k.link(t, "RGB", sharp, pin)
    k.link(k.scalar("MacroSharpen", 1.2), "", sharp, "K")
    k.link(k.node(unreal.MaterialExpressionPixelDepth, -2400), "", sharp, "D")
    k.link(k.scalar("MacroSharpenEndCm", 300000.0), "", sharp, "End")
    macro_tile = k.op(unreal.MaterialExpressionMultiply, sharp, base_f, "", "")
    wp = k.node(unreal.MaterialExpressionWorldPosition, -2400)
    mpc = tarla_parametreleri()
    oy = k.custom(TARLA, ["P", "HY", "HU", "HV", "HE", "HG", "Veri", "Renk"], OT.CMOT_FLOAT4)
    bilgi = unreal.CustomOutput()
    bilgi.set_editor_property("output_name", "Bilgi")
    bilgi.set_editor_property("output_type", OT.CMOT_FLOAT4)
    oy.set_editor_property("additional_outputs", [bilgi])
    k.link(wp, "", oy, "P")
    for pin, ad in (("HY", "TarlaYer"), ("HU", "TarlaU"), ("HV", "TarlaV"), ("HE", "TarlaEgri"), ("HG", "TarlaGuc")):
        cp = k.node(unreal.MaterialExpressionCollectionParameter, -2400)
        cp.set_editor_property("collection", mpc)
        cp.set_editor_property("parameter_name", ad)
        k.link(cp, "", oy, pin)
    for pin, tex in (("Veri", tarla_dokusu("T_TarlaVeri", False)), ("Renk", tarla_dokusu("T_TarlaRenk", True))):
        o = k.node(unreal.MaterialExpressionTextureObject, -2400)
        o.set_editor_property("texture", tex)
        o.set_editor_property("sampler_type", ST.SAMPLERTYPE_COLOR if pin == "Renk" else ST.SAMPLERTYPE_LINEAR_COLOR)
        k.link(o, "", oy, pin)

    def tarla(code, extra, out_type):
        e = k.custom(code, ["P", "R", "B"] + [n for n, _, _ in extra], out_type)
        k.link(wp, "", e, "P")
        k.link(oy, "", e, "R")
        k.link(oy, "Bilgi", e, "B")
        for n, src, pin in extra:
            k.link(src, pin, e, n)
        return e

    weights_tex = k.texture("emissiveTexture", "/Engine/EngineResources/Black", ST.SAMPLERTYPE_COLOR, shared=False)
    mevsim = k.node(unreal.MaterialExpressionCollectionParameter, -2400)
    mevsim.set_editor_property("collection", mpc)
    mevsim.set_editor_property("parameter_name", "TarlaMevsim")
    macro_raw = tarla(TARLA_RENK, [("C", macro_tile, ""), ("W", weights_tex, "RGBA"), ("Mevsim", mevsim, "")], OT.CMOT_FLOAT3)
    yuzey = tarla(TARLA_YUZEY, [], OT.CMOT_FLOAT4)
    # rengi (build_s2_color REF 3100) parlak zeminde kirpik: karolarin %5-14'u > 240 sRGB, p99 saf beyaz; oyunda
    # BaseColor p90 ~0.6, p99 ~0.8 albedo (kar duzeyi) -> Kapadokya tufu / Konya kirecli bozkiri alcaktan "kar lekesi".
    # Yumusak omuz (dogrusal parlaklik Knee ustu x Slope) + kirpik beyaza krem ton. Slope 1 = kapali. Veriyi yeniden
    # uretmeden (taban + KTX2 ~3 saat) duzeltme.
    macro0 = k.custom("""float l = dot(C, float3(0.2126, 0.7152, 0.0722));
float h = max(l - Knee, 0.0);
float l2 = min(l, Knee) + h * Slope;
float3 c = C * (l2 / max(l, 1e-4));
float3 o = lerp(c, c * Tint, saturate(h / max(1.0 - Knee, 1e-3)));
// sicak (sari-turuncu, R >= G > B) uydu tonu "col" gibi -> doygunluk WD kadar duser, WT ile gri-yesile cekilir
float lo = dot(o, float3(0.2126, 0.7152, 0.0722));
float warm = saturate((o.r - o.b) / max(o.r, 1e-3) * 2.5) * saturate((o.r - o.g) / max(o.r, 1e-3) * 8.0 + 0.5);
o = lerp(o, lerp(o, float3(lo, lo, lo), WD) * WT, warm * saturate(WD * 100.0));
// camgobegi (G >= B > R, B G'ye yakin) uydu tonu (Dogu Karadeniz) -> mavi kanal yesile dogru iner. Mavi su (B > G) haric
float cy = saturate((o.b - o.g * 0.7) / max(o.g, 1e-3) * 4.0) * saturate((o.g - o.b) / max(o.g, 1e-3) * 10.0 + 0.5)
         * saturate((o.g - o.r) / max(o.g, 1e-3) * 4.0);
o.b = lerp(o.b, o.r + (o.g - o.r) * 0.25, saturate(cy * CF));
return o;""", ["C", "Knee", "Slope", "Tint", "WD", "WT", "CF"], OT.CMOT_FLOAT3)
    k.link(k.scalar("MacroWarmDesat", 0.45), "", macro0, "WD")
    k.link(k.vector("MacroWarmTint", (0.93, 0.98, 0.90)), "", macro0, "WT")
    k.link(k.scalar("MacroCyanFix", 2.0), "", macro0, "CF")
    k.link(macro_raw, "", macro0, "C")
    k.link(k.scalar("MacroKnee", 0.35), "", macro0, "Knee")
    k.link(k.scalar("MacroKneeSlope", 0.45), "", macro0, "Slope")
    k.link(k.vector("MacroHighlightTint", (1.0, 0.94, 0.84)), "", macro0, "Tint")
    # kabartma (build_national_base.relief_maps): DEM 30 m normali (kaba aga goreli) + acik alan/sirt/vadi.
    # Ankara pilot karolarinda yok -> varsayilan duz normal / siyah (etkisiz).
    relief_n = k.texture("normalTexture", "/Game/Brushify/Materials/Landscape/Textures/T_Default_N", ST.SAMPLERTYPE_NORMAL, shared=False)
    relief_o = k.texture("metallicRoughnessTexture", ready("T_ReliefNeutral"), ST.SAMPLERTYPE_LINEAR_COLOR,
                         shared=False)
    k.scalar("metallicFactor", 0.0)
    k.scalar("roughnessFactor", 0.95)
    # dunya uzayi UV (cm)
    xy = k.mask(wp, "", "rg")
    uv = k.op(unreal.MaterialExpressionDivide, xy, k.scalar("DetailTilingCm", 320.0))
    uv_far = k.op(unreal.MaterialExpressionDivide, xy, k.scalar("NoiseTilingCm", 5200.0))
    noise_tex = k.texture("DetailNoise", NOISE, ST.SAMPLERTYPE_MASKS, uv_far)
    noise = k.mask(noise_tex, "", "r")
    # orta olcek varyasyon (~70 m ve ~330 m): uydu pikselinin (38 m) duz lekesini kirar
    mv_a = k.texture("MacroVar", BR + "/T_MacroVariation", ST.SAMPLERTYPE_COLOR,
                     k.op(unreal.MaterialExpressionDivide, xy, k.scalar("MacroVarTilingCm", 7000.0)))
    mv_b = k.texture("MacroVar2", BR + "/T_MacroVariation", ST.SAMPLERTYPE_COLOR,
                     k.op(unreal.MaterialExpressionDivide, xy, k.scalar("MacroVar2TilingCm", 33000.0)))
    mva = k.custom("""float a = dot(A, float3(0.333, 0.333, 0.334)); float b = dot(B, float3(0.333, 0.333, 0.334));
return lerp(1.0 - S, 1.0 + S, a) * lerp(1.0 - S * 0.6, 1.0 + S * 0.6, b);""", ["A", "B", "S"], OT.CMOT_FLOAT1)
    k.link(mv_a, "RGB", mva, "A")
    k.link(mv_b, "RGB", mva, "B")
    k.link(k.scalar("MacroVarStrength", 0.16), "", mva, "S")
    macro = k.op(unreal.MaterialExpressionMultiply, macro0, mva)
    samples = {}
    for name, tex in SETS.items():
        samples[name] = (k.texture("D%sColor" % name, tex["Color"], ST.SAMPLERTYPE_COLOR, uv),
                         k.texture("D%sNormal" % name, tex["Normal"], ST.SAMPLERTYPE_NORMAL, uv),
                         k.texture("D%sRough" % name, tex["Roughness"], ST.SAMPLERTYPE_MASKS, uv))
    # agirliklar
    w = k.custom(WEIGHTS.replace("return w / dot(w, float4(1, 1, 1, 1));", "w /= dot(w, float4(1, 1, 1, 1));\nw = lerp(w, float4(0, 0, 1, 0), saturate(Ekili.w) * 0.9);\nreturn lerp(w, float4(0, 1, 0, 0), saturate(-Ekili.w));"),
                 ["W", "Noise", "Contrast", "Sharp", "Ekili"], OT.CMOT_FLOAT4)
    k.link(yuzey, "", w, "Ekili")
    k.link(weights_tex, "RGBA", w, "W")
    k.link(noise, "", w, "Noise")
    k.link(k.scalar("BlendContrast", 0.45), "", w, "Contrast")
    k.link(k.scalar("BlendSharpness", 2.2), "", w, "Sharp")
    nws = k.node(unreal.MaterialExpressionVertexNormalWS, -2200)
    rock = k.custom(ROCK, ["N", "Start", "End"], OT.CMOT_FLOAT1)
    k.link(nws, "", rock, "N")
    k.link(k.scalar("RockSlopeStart", 0.09), "", rock, "Start")
    k.link(k.scalar("RockSlopeEnd", 0.22), "", rock, "End")
    # kot / bakis (TEXCOORD_1)
    uv1 = k.node(unreal.MaterialExpressionTextureCoordinate, -2600)
    uv1.set_editor_property("coordinate_index", 1)
    elev, north = k.mask(uv1, "", "r"), k.mask(uv1, "", "g")
    # orman altinda egim kayasi bastirilir: Karadeniz orman yamaclari 25-40 derece ama toprak/dokuntu kapli;
    # kaya dokusu (acik gri) dokuntu tonunu notr griye ceviriyordu (karadeniz_yer). Kot kayasi (ALPINE) etkilenmez.
    gully = k.custom(GULLY, ["P", "RN", "O", "W", "D", "RS", "S0", "S1", "FS", "Far", "K", "Cell", "BR", "R0", "R1"], OT.CMOT_FLOAT4)
    k.link(wp, "", gully, "P")
    k.link(relief_n, "RGB", gully, "RN")
    k.link(relief_o, "RGB", gully, "O")
    k.link(w, "", gully, "W")
    k.link(k.node(unreal.MaterialExpressionPixelDepth, -1800), "", gully, "D")
    for pin, name, value in (("RS", "ReliefNormalStrength", 1.0), ("S0", "GullySlopeStart", 0.04), ("S1", "GullySlopeEnd", 0.32),
                             ("FS", "GullyForest", 0.65), ("Far", "GullyFarCm", 3500000.0), ("K", "GullyStrength", 1.25),
                             ("Cell", "GullyCellM", 420.0), ("BR", "GullyBranch", 1.2), ("R0", "RockExposeStart", 0.55),
                             ("R1", "RockExposeEnd", 1.05)):
        k.link(k.scalar(name, value), "", gully, pin)
    rock_f = k.custom("return max(R, X.w) * (1.0 - O.b * S);", ["R", "O", "S", "X"], OT.CMOT_FLOAT1)
    k.link(gully, "", rock_f, "X")
    k.link(rock, "", rock_f, "R")
    k.link(relief_o, "RGB", rock_f, "O")
    k.link(k.scalar("ForestRockSuppress", 0.8), "", rock_f, "S")
    kir = tarla(KIR, [("W", weights_tex, "RGBA"), ("C", macro, ""), ("D", k.node(unreal.MaterialExpressionPixelDepth, -1800), ""), ("Ortu", k.scalar("KirOrtu", 0.52), ""),
                      ("Taneli", k.scalar("KirTaneli", 0.82), ""), ("Havadan", k.scalar("KirHavadan", 0.68), ""), ("Kabartma", k.scalar("KirKabartma", 0.9), ""),
                      ("Cali", k.scalar("KirCali", 1.0), "")] + kir_dokulari(k), OT.CMOT_FLOAT3)
    ek = unreal.CustomOutput()
    ek.set_editor_property("output_name", "Kabart")
    ek.set_editor_property("output_type", OT.CMOT_FLOAT4)
    kir.set_editor_property("additional_outputs", [ek])
    alp = k.custom(ALPINE, ["E", "Noise", "R", "Start", "End", "Amount", "NoiseM"], OT.CMOT_FLOAT1)
    k.link(elev, "", alp, "E")
    k.link(noise, "", alp, "Noise")
    k.link(rock_f, "", alp, "R")
    k.link(k.scalar("AlpineRockStartM", 2300.0), "", alp, "Start")
    k.link(k.scalar("AlpineRockEndM", 3100.0), "", alp, "End")
    k.link(k.scalar("AlpineRockAmount", 0.75), "", alp, "Amount")
    k.link(k.scalar("AlpineNoiseM", 500.0), "", alp, "NoiseM")
    snow = k.custom(SNOW, ["E", "Nth", "N", "Noise", "Line", "Fade", "NorthBonus", "NoiseM", "WS", "C", "F", "P", "W", "O", "D", "H"], OT.CMOT_FLOAT1)
    ek_kar = unreal.CustomOutput()
    ek_kar.set_editor_property("output_name", "Ek")
    ek_kar.set_editor_property("output_type", OT.CMOT_FLOAT4)
    snow.set_editor_property("additional_outputs", [ek_kar])
    k.link(relief_o, "RGB", snow, "O")
    k.link(k.node(unreal.MaterialExpressionPixelDepth, -1800), "", snow, "D")
    k.link(wp, "", snow, "P")
    k.link(w, "", snow, "W")
    k.link(macro0, "", snow, "C")
    k.link(snowy_input(k), "", snow, "WS")
    k.link(elev, "", snow, "E")
    k.link(north, "", snow, "Nth")
    k.link(nws, "", snow, "N")
    k.link(noise, "", snow, "Noise")
    k.link(k.scalar("SnowLineM", 3600.0), "", snow, "Line")
    k.link(k.scalar("SnowFadeM", 250.0), "", snow, "Fade")
    k.link(k.scalar("SnowNorthBonusM", 350.0), "", snow, "NorthBonus")
    k.link(k.scalar("SnowNoiseM", 450.0), "", snow, "NoiseM")
    snow_col = k.texture("DSnowColor", BR + "/Snow/T_Snow_D", ST.SAMPLERTYPE_COLOR, uv)
    snow_nrm = k.texture("DSnowNormal", BR + "/Snow/T_Snow_N", ST.SAMPLERTYPE_NORMAL, uv)

    # sert zemin dizisi: renk + puruzluluk + normal tek secimden (PCELL); eski beton PaveMix 0'da
    pave_mix = k.scalar("PaveMix", 1.0)

    def pave(code, extra, out_type):
        e = k.custom(code, ["P", "W", "PM"] + [n for n, _, _ in extra], out_type)
        k.link(wp, "", e, "P")
        k.link(w, "", e, "W")
        k.link(pave_mix, "", e, "PM")
        for n, src, pin in extra:
            k.link(src, pin, e, n)
        return e

    puv = pave(PAVEUV, [], OT.CMOT_FLOAT4)
    pders = [pave(PAVEDER % ax, [], OT.CMOT_FLOAT3) for ax in ("ddx", "ddy")]
    puvw = k.mask(puv, "", "rgb")
    pave_c = k.array("PaveColor", PAVE_ARRAY % "Color", ST.SAMPLERTYPE_COLOR, puvw, *pders)
    pave_n = k.array("PaveNormal", PAVE_ARRAY % "Normal", ST.SAMPLERTYPE_NORMAL, puvw, *pders)

    # sert zemin (kent avlusu/otopark): Concrete048 sicak bej -> notr gri beton-asfalt
    paved = k.custom(STEPPE, ["C", "T", "Sat"], OT.CMOT_FLOAT3)
    k.link(samples["Paved"][0], "RGB", paved, "C")
    k.link(k.vector("PavedTint", (0.80, 0.80, 0.82)), "", paved, "T")
    k.link(k.scalar("PavedSaturation", 0.25), "", paved, "Sat")
    pavec = pave(PAVECOL, [("A", pave_c, "RGBA"), ("OLD", paved, ""), ("ORG", samples["Paved"][2], "R"),
                           ("Noise", noise, ""), ("SoilL", noise, "")], OT.CMOT_FLOAT4)
    paven = pave(PAVENRM, [("NA", pave_n, "RGB"), ("NO", samples["Paved"][1], "RGB")], OT.CMOT_FLOAT3)
    detail_color = k.op(unreal.MaterialExpressionMultiply, pavec, k.scalar("DetailBrightness", 0.58), "", "")
    # mesafe sonumu
    depth = k.node(unreal.MaterialExpressionPixelDepth, -1800)
    start = k.scalar("DetailFadeStartCm", 4000.0)
    # kent ici: agirliklar 7 m/px (build_urban_weights.py) -> detay rengi (cim yesil / beton gri) uzaga kadar tasinir
    hard = k.custom("return W.a * (1.0 - saturate(-Y.w));", ["W", "Y"], OT.CMOT_FLOAT1)
    k.link(weights_tex, "RGBA", hard, "W")
    k.link(yuzey, "", hard, "Y")
    hard_x = k.op(unreal.MaterialExpressionMultiply, hard, k.scalar("UrbanHardGain", 1.6))
    hard_s = k.node(unreal.MaterialExpressionSaturate, -800)
    k.link(hard_x, "", hard_s, "")
    end = k.lerp(k.scalar("DetailFadeEndCm", 180000.0), k.scalar("UrbanDetailFadeEndCm", 250000.0), hard_s)
    ratio = k.op(unreal.MaterialExpressionDivide, k.op(unreal.MaterialExpressionSubtract, depth, start),
                 k.op(unreal.MaterialExpressionSubtract, end, start))
    sat = k.node(unreal.MaterialExpressionSaturate, -800)
    k.link(ratio, "", sat, "")
    near = k.node(unreal.MaterialExpressionOneMinus, -700)
    k.link(sat, "", near, "")
    # kent ici (sert zemin agirligi yuksek): 38 m/px uydu makrosu catilari lekeler halinde tasir -> detay rengi agir basar
    cw = k.lerp(k.scalar("DetailColorWeight", 0.7), k.scalar("UrbanDetailColorWeight", 0.88), hard_s)
    color_alpha = k.op(unreal.MaterialExpressionMultiply, cw, near)
    # kır (KIR), sert zemin ve kaya: sınırları gürültüyle keskinleşir. z: kırın, w: kayanın payı.
    payi = k.custom("""float s = smoothstep(0.30, 0.62, W.w + (N - 0.5) * 0.35 * (1.0 - W.w));
float r = saturate(R * 1.5 - 0.5 * (1.0 - R) * N);
return float4(s * (1.0 - r), 0.0, (1.0 - s) * (1.0 - r), r);""", ["W", "R", "N"], OT.CMOT_FLOAT4)
    k.link(w, "", payi, "W")
    k.link(alp, "", payi, "R")
    k.link(noise, "", payi, "N")
    color0t = k.custom("""float3 kaya = M * clamp(dot(Kaya, float3(0.3, 0.59, 0.11)) * 0.58 / max(Ref, 0.001), 0.45, 1.7);
return Kir * W.z + lerp(M, Dc, A) * W.x + lerp(M, kaya, Yakin) * W.w;""", ["Kir", "M", "Dc", "A", "W", "Kaya", "Ref", "Yakin"], OT.CMOT_FLOAT3)
    k.link(kir, "", color0t, "Kir")
    k.link(macro, "", color0t, "M")
    k.link(k.mask(detail_color, "", "rgb"), "", color0t, "Dc")
    k.link(color_alpha, "", color0t, "A")
    k.link(payi, "", color0t, "W")
    k.link(samples["Rock"][0], "RGB", color0t, "Kaya")
    k.link(k.scalar("DetailLumRef", 0.13), "", color0t, "Ref")
    k.link(near, "", color0t, "Yakin")
    color0s = tarla(TARLA_TOPRAK, [("C", color0t, ""), ("D", depth, ""), ("Toprak", k.vector("TarlaTopragi", (0.150, 0.108, 0.072)), "")], OT.CMOT_FLOAT3)
    color0 = k.custom("return C * lerp(1.0, Y.z, S);", ["C", "Y", "S"], OT.CMOT_FLOAT3)
    k.link(color0s, "", color0, "C")
    k.link(yuzey, "", color0, "Y")
    k.link(k.scalar("TarlaIzi", 1.0), "", color0, "S")
    normal0 = k.custom("return normalize(lerp(float3(0, 0, 1), lerp(P, R, W.w / max(W.x + W.w, 1e-3)), saturate(W.x + W.w) * S * A));", ["P", "R", "W", "S", "A"], OT.CMOT_FLOAT3)
    k.link(paven, "", normal0, "P")
    k.link(samples["Rock"][1], "RGB", normal0, "R")
    k.link(payi, "", normal0, "W")
    k.link(k.scalar("DetailNormalStrength", 0.9), "", normal0, "S")
    k.link(near, "", normal0, "A")
    rough0 = k.custom("return lerp(lerp(F, P.a * W.x + R * W.w + K.z * W.z, A), K.z, W.z);", ["F", "P", "R", "K", "W", "A"], OT.CMOT_FLOAT1)
    k.link(k.scalar("FarRoughness", 0.95), "", rough0, "F")
    k.link(pavec, "", rough0, "P")
    k.link(samples["Rock"][2], "R", rough0, "R")
    k.link(kir, "Kabart", rough0, "K")
    k.link(payi, "", rough0, "W")
    k.link(near, "", rough0, "A")
    # kar: uzakta duz renk, yakinda doku
    snow_near = k.op(unreal.MaterialExpressionMultiply, snow_col, k.scalar("SnowBrightness", 0.95), "RGB", "")
    # Brushify kar dokusunun koyu bolgeleri hava durumu karinda leke gibi gorunuyordu (yer seviyesi): doku agirligi 0.3
    snow_c = k.lerp(k.vector("SnowFarColor", (0.85, 0.875, 0.915)), snow_near,
                    k.op(unreal.MaterialExpressionMultiply, near, k.scalar("SnowDetailAmount", 0.3)))
    # arazi golgelemesi: vadiler ve kapali alanlar koyu, sirtlar hafif acik (Lumen Cesium karolarini gormez)
    shade = k.custom("""float o = O.r; float ridge = saturate((O.g - 0.5) * 2.0); float valley = saturate((0.5 - O.g) * 2.0);
return (1.0 - o * AO) * (1.0 + ridge * RG) * (1.0 - valley * VD);""", ["O", "AO", "RG", "VD"], OT.CMOT_FLOAT1)
    k.link(relief_o, "RGB", shade, "O")
    k.link(k.scalar("ReliefAOStrength", 0.55), "", shade, "AO")
    k.link(k.scalar("ReliefRidgeGain", 0.12), "", shade, "RG")
    k.link(k.scalar("ReliefValleyDark", 0.18), "", shade, "VD")
    color1g = k.op(unreal.MaterialExpressionMultiply, color0, shade)
    color1a = k.custom(GULLYCOL, ["C", "X", "P", "D", "Noise", "RG", "VD", "ST"], OT.CMOT_FLOAT3)
    k.link(color1g, "", color1a, "C")
    k.link(gully, "", color1a, "X")
    k.link(wp, "", color1a, "P")
    k.link(depth, "", color1a, "D")
    k.link(noise, "", color1a, "Noise")
    k.link(k.scalar("GullyRidge", 0.20), "", color1a, "RG")
    k.link(k.scalar("GullyValley", 0.45), "", color1a, "VD")
    k.link(k.scalar("StrataStrength", 0.25), "", color1a, "ST")
    # uzak orman kanopisi (agac ortusu yaricapi 1,5 km disinda): 38 m/px uydu duz koyu leke -> tac dokusu
    crown = k.texture("CrownNoise", BR + "/T_MacroVariation", ST.SAMPLERTYPE_COLOR,
                      k.op(unreal.MaterialExpressionDivide, xy, k.scalar("CrownTilingCm", 1100.0)))
    crown2 = k.texture("CrownNoise2", BR + "/T_MacroVariation", ST.SAMPLERTYPE_COLOR,
                       k.op(unreal.MaterialExpressionDivide, xy, k.scalar("CrownTiling2Cm", 3700.0)))
    crownh = k.custom(CROWN, ["P", "O", "D", "Start", "End", "K"], OT.CMOT_FLOAT4)
    k.link(wp, "", crownh, "P")
    k.link(relief_o, "RGB", crownh, "O")
    k.link(depth, "", crownh, "D")
    k.link(k.scalar("CanopyStartCm", 15000.0), "", crownh, "Start")
    k.link(k.scalar("CanopyEndCm", 50000.0), "", crownh, "End")
    k.link(k.scalar("CanopyBump", 1.0), "", crownh, "K")
    canopy = k.custom("""float f = O.b * saturate((D - Start) / (End - Start));
float a = dot(A, float3(0.333, 0.333, 0.334)); float b = dot(B, float3(0.333, 0.333, 0.334));
float crowns = saturate(H.z * 0.9 + (a - 0.5) * 0.9 + (b - 0.5) * 0.7);
float lc = dot(C, float3(0.3, 0.59, 0.11));
float3 leaf = lerp(float3(0.026, 0.044, 0.015), float3(0.041, 0.057, 0.019), H.w) * clamp(lc / 0.075, 0.6, 1.7);
float3 c = lerp(C, leaf, Leaf) * lerp(Dark, Bright, crowns) * lerp(0.86, 1.16, H.w);
float l = dot(c, float3(0.3, 0.59, 0.11));
c = lerp(l.xxx, c, Sat) * Tint;
return lerp(C, c, f * Amount);""", ["C", "O", "D", "A", "B", "Start", "End", "Dark", "Bright", "Sat", "Tint", "Amount", "H", "Leaf"],
        OT.CMOT_FLOAT3)
    k.link(crownh, "", canopy, "H")
    k.link(k.scalar("CanopyLeaf", 0.65), "", canopy, "Leaf")
    k.link(color1a, "", canopy, "C")
    k.link(relief_o, "RGB", canopy, "O")
    k.link(depth, "", canopy, "D")
    k.link(crown, "RGB", canopy, "A")
    k.link(crown2, "RGB", canopy, "B")
    k.link(k.scalar("CanopyStartCm", 15000.0), "", canopy, "Start")
    k.link(k.scalar("CanopyEndCm", 50000.0), "", canopy, "End")
    k.link(k.scalar("CanopyDark", 0.40), "", canopy, "Dark")
    k.link(k.scalar("CanopyBright", 1.35), "", canopy, "Bright")
    k.link(k.scalar("CanopySaturation", 1.0), "", canopy, "Sat")
    k.link(k.vector("CanopyTint", (0.95, 1.05, 0.92)), "", canopy, "Tint")
    k.link(k.scalar("CanopyAmount", 1.0), "", canopy, "Amount")
    # hava durumu: islaklik (koyu + parlak) ve toz; kar yukarida SNOW dugumunde (irtifa kariyla birlikte)
    nz = k.mask(nws, "", "b")
    # orman tabani (kabartma B = WorldCover orman maskesi): yakinda (uzak kanopi gecisinden once) koyu yaprak
    # dokuntusu tonu. Lumen Cesium karolarini gormedigi icin agac altinda gok isigi mavimsi-parlak kaliyordu.
    floor = k.custom("""float f = O.b * (1.0 - saturate((D - Start) / max(End - Start, 1.0))) * A;
float l = dot(C, float3(0.3, 0.59, 0.11));
float3 litter = LC * clamp(l / LM, 0.45, 1.6);
float local = (1.0-smoothstep(1200.0,6500.0,D))*saturate(K);
float cavity = saturate((1.0-AO)*2.1);
float moss = smoothstep(0.48,0.77,N + (0.5-cavity)*0.21);
float3 tint = lerp(float3(1.12,0.94,0.79),float3(0.72,1.09,0.66),moss);
litter *= lerp(float3(1,1,1), tint*(1.13-0.55*cavity),local);
return lerp(C, litter, f);""", ["C", "O", "D", "Start", "End", "A", "LM", "LC","N","AO","K"], OT.CMOT_FLOAT3)
    litter_uv = k.op(unreal.MaterialExpressionDivide, xy, k.scalar("LitterTilingCm", 175.0))
    litter_ao = k.texture("LitterCavity", SURF + "/sinif1_kuru_toprak/Ground110/T_Ground110_AO",
                          ST.SAMPLERTYPE_MASKS, litter_uv)
    k.link(litter_ao, "R", floor, "AO")
    k.link(noise, "", floor, "N")
    k.link(k.scalar("LitterDetail", 0.9), "", floor, "K")
    k.link(canopy, "", floor, "C")
    k.link(relief_o, "RGB", floor, "O")
    k.link(depth, "", floor, "D")
    k.link(k.scalar("ForestFloorStartCm", 15000.0), "", floor, "Start")
    k.link(k.scalar("ForestFloorEndCm", 50000.0), "", floor, "End")
    k.link(k.scalar("ForestFloorAmount", 0.85), "", floor, "A")
    # dokuntu parlaklik varyasyonu detay dokusundan (onceki esik 0.12 her yerde ust sinira takiliyordu -> duz renk)
    k.link(k.scalar("ForestFloorLumMean", 0.3), "", floor, "LM")
    k.link(k.vector("ForestFloorLitter", (0.12, 0.092, 0.065)), "", floor, "LC")
    # orman tabani yuzey yaniti: yer seviyesinde siyirma acisinda (Fresnel) mavi gok yansimasi koyu dokuntuyu bastirip
    # "karli gri-mavi" gosteriyordu (G-buffer: BaseColor duz kahve, puruzluluk 0.85, specular 0.5). Yaprak dokuntusu
    # mikro golgeli ve mat: puruzluluk 1, specular dusuk. Agirlik = ayni yakin orman maskesi.
    ffac = k.custom("""return O.b * (1.0 - saturate((D - Start) / max(End - Start, 1.0))) * A;""",
                    ["O", "D", "Start", "End", "A"], OT.CMOT_FLOAT1)
    k.link(relief_o, "RGB", ffac, "O")
    k.link(depth, "", ffac, "D")
    k.link(k.scalar("ForestFloorStartCm", 15000.0), "", ffac, "Start")
    k.link(k.scalar("ForestFloorEndCm", 50000.0), "", ffac, "End")
    k.link(k.scalar("ForestFloorAmount", 0.85), "", ffac, "A")
    rough0 = k.lerp(rough0, k.scalar("ForestFloorRoughness", 1.0), ffac)
    color1, rough0, _ = weather_apply(k, floor, rough0, nz, "ground", snow=False)
    k.link(color0, "", snow, "F")
    k.link(crownh, "", snow, "H")
    # kışın uzak ormanın yaprağı dökülür: yeşil çekilir, dalların boz kahvesi kalır
    color = k.custom("""float3 c = lerp(C, dot(C, float3(0.3, 0.59, 0.11)) * float3(1.30, 1.0, 0.76), 0.7 * EK.w * saturate(WS));
return lerp(c, K * EK.z, A);""", ["C", "K", "A", "EK", "WS"], OT.CMOT_FLOAT3)
    k.link(color1, "", color, "C")
    k.link(snow_c, "", color, "K")
    k.link(snow, "", color, "A")
    k.link(snow, "Ek", color, "EK")
    k.link(snowy_input(k), "", color, "WS")
    # kabartma normali + detay normali (whiteout karisimi)
    rn = k.custom("""float2 m = N.xy * S; m.y *= FlipY;
float3 d = D;
float3 gt = TransformWorldVectorToTangent(Parameters.TangentToWorld, float3(KY.xy * KW.z - X.xy - H.xy * (1.0 - 0.75 * saturate(WS)) - Y.xy, 0.0));
return normalize(float3(m + d.xy + gt.xy, max(N.z, 0.2) * d.z));""", ["N", "D", "S", "FlipY", "X", "H", "Y", "KY", "KW", "WS"], OT.CMOT_FLOAT3)  # kışın dökülen yaprakla uzak ormanın kabarığı da iner
    k.link(snowy_input(k), "", rn, "WS")
    k.link(kir, "Kabart", rn, "KY")
    k.link(payi, "", rn, "KW")
    k.link(yuzey, "", rn, "Y")
    k.link(crownh, "", rn, "H")
    k.link(gully, "", rn, "X")
    k.link(relief_n, "RGB", rn, "N")
    k.link(normal0, "", rn, "D")
    k.link(k.scalar("ReliefNormalStrength", 1.0), "", rn, "S")
    k.link(k.scalar("ReliefNormalFlipY", 1.0), "", rn, "FlipY")
    normal = k.custom("""float3 g = TransformWorldVectorToTangent(Parameters.TangentToWorld, float3(-EK.xy, 0.0));
return normalize(lerp(A, B, T) + float3(g.xy, 0.0));""", ["A", "B", "T", "EK"], OT.CMOT_FLOAT3)
    k.link(rn, "", normal, "A")
    k.link(snow_nrm, "RGB", normal, "B")
    k.link(k.op(unreal.MaterialExpressionMultiply, snow, near), "", normal, "T")
    k.link(snow, "Ek", normal, "EK")
    rough1 = k.lerp(rough0, k.scalar("SnowRoughness", 0.6), snow)
    # okyanus yuzeyi (AISimOcean) 40 km'de biter; otesinde deniz taban arazisi (build_national_base: deniz
    # koseleri -2 m) puruzluluk 0.95 ile gokyuzunu yansitmiyor -> ufukta koyu lacivert serit. Deniz (kot < -0.5 m):
    # dusuk puruzluluk + duz normal -> siyirma acisinda Fresnel gokyuzu yansimasi (gercek ufuk parlakligi).
    water = k.custom("return saturate((-E * 1000.0 - 0.5) / 1.0);", ["E"], OT.CMOT_FLOAT1)
    k.link(elev, "", water, "E")
    rough = k.lerp(rough1, k.scalar("FarSeaRoughness", 0.12), water)
    normal_out = k.lerp(normal, k.const3((0, 0, 1)), water)
    # taban deniz koseleri deniz seviyesinin yalniz 1.5 m altinda; Beaufort 6+ dalga cukurlari (-2..-4 m)
    # tabanin altina inip duz acik mavi leke olarak gorunuyordu (Smoke/d1_b7). Deniz piksellerinin derinligi bakis yonunde
    # itilir (PixelDepthOffset): okyanus yuzeyi hep onde kalir. WPO degil: VSM onbellegini gecersiz kilmasin.
    if hasattr(unreal.MaterialProperty, "MP_PIXEL_DEPTH_OFFSET"):
        k.out(k.op(unreal.MaterialExpressionMultiply, water, k.scalar("SeaDepthOffsetCm", 60000.0)), "", "MP_PIXEL_DEPTH_OFFSET")
    else:
        report["warnings"].append("MP_PIXEL_DEPTH_OFFSET yok: deniz derinlik kaydirmasi uygulanmadi")
    k.out(color, "", "MP_BASE_COLOR")
    k.out(normal_out, "", "MP_NORMAL")
    k.out(rough, "", "MP_ROUGHNESS")
    k.out(k.scalar("Metallic", 0.0), "", "MP_METALLIC")
    # orman tabani gok isigi kapanmasi: Lumen/DFAO yok, agaclar (zemin ortusu) gok isigini kesmiyor -> agac altinda
    # koyu yaprak dokuntusu mavi gokle gri-mavi gorunuyordu (karadeniz_yer). Malzeme AO yalniz dolayli isigi
    # (gok isigi) etkiler; gunes benekleri (VSM) kalir. Ayni yakin orman maskesi (ForestFloor*) ile soner.
    fao = k.custom("""float f = O.b * (1.0 - saturate((D - Start) / max(End - Start, 1.0)));
return lerp(1.0, AO, f);""", ["O", "D", "Start", "End", "AO"], OT.CMOT_FLOAT1)
    k.link(relief_o, "RGB", fao, "O")
    k.link(depth, "", fao, "D")
    k.link(k.scalar("ForestFloorAOStartCm", 50000.0), "", fao, "Start")
    k.link(k.scalar("ForestFloorAOEndCm", 120000.0), "", fao, "End")
    k.link(k.scalar("ForestFloorAO", 0.5), "", fao, "AO")
    k.out(fao, "", "MP_AMBIENT_OCCLUSION")
    k.out(k.lerp(k.scalar("GroundSpecular", 0.3), k.scalar("ForestFloorSpecular", 0.25), ffac), "", "MP_SPECULAR")
    # gece kent zemini isigi (sert zemin agirligi: cadde, meydan, otopark) -- sokak lambasi yansimasi
    glow = k.custom("""float h = pow(saturate(H), 2.5);
float v = 0.55 + 0.9 * N;
return float3(1.0, 0.72, 0.45) * h * v * G * I * (C + 0.02) * 4.0;""", ["H", "N", "G", "I", "C"], OT.CMOT_FLOAT3)
    k.link(hard_s, "", glow, "H")
    k.link(noise, "", glow, "N")
    k.link(color, "", glow, "C")                             # isik yuzeyin rengiyle carpilir: asfalt gece kum gibi gorunuyordu
    k.link(k.scalar("UrbanNightGlow", 0.11), "", glow, "G")   # 0.06 -> 0.11
    k.link(night_input(k, "NightLights", 0.0, 1.0), "", glow, "I")
    k.out(glow, "", "MP_EMISSIVE_COLOR")
    mel.recompile_material(k.m)
    st = mel.get_statistics(k.m)                  # UE_RHI=1 kosusunda gercek komut sayisi; derlemenin bitmesini bekler
    report["istatistik"] = {n: st.get_editor_property(n) for n in (
        "num_pixel_shader_instructions", "num_samplers", "num_pixel_texture_samples")}
    if report["failed"] or not unreal.EditorAssetLibrary.save_asset(k.path):
        raise RuntimeError("Ground material save failed: %s" % report["failed"])
    return k.m


build()
unreal.log("ZEMIN malzemesi: %d komut, %d doku okuma, %d orneklayici" % tuple(report["istatistik"][n] for n in (
    "num_pixel_shader_instructions", "num_pixel_texture_samples", "num_samplers")))
for line in report["warnings"]:
    unreal.log_warning("ZEMIN " + line)
