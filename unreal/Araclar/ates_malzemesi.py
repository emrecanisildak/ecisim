"""Fişek dumanı, folyo bulutu, patlama ve süren duman (ecisim.ps1 aktar): /Game/AssetStore/Ana altında M_Fisek, M_Folyo, M_Patlama, M_Yanik, M_Sok, M_Kesek, M_Sutun, M_Aniz, M_AnizAlevi.

İlk üçü ile M_Sutun güneşin yerdeki aydınlığını ve gökyüzünün parlaklığını kendisi hesaba katar; sayılarını her karede SimPyro.cpp ve SimSmoke.cpp yazar.
Biçimler, renkler ve süreler görsel tahmindir, ölçüm değildir.
"""
import inspect
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aktarim import bitir, malzeme
from malzemeler import MASTERS, P, edit, signature, unchanged

GURULTU = """
struct F
{
    Texture3D tex; SamplerState smp;
    float g(float3 q) { return saturate((tex.SampleLevel(smp, q, 0).r - 0.80) / 0.15); }  // dokunun değerleri 0,76-0,97 arasındadır
} f;
f.tex = Gurultu; f.smp = GurultuSampler;
"""

FISEK = GURULTU + """
// Üç parça: izin bir dilimi (Tohum >= 0), göze dönük yumak (Tohum < 0), alevin gövdesi (Ton < 0). Bas, Son: izin boyunca yeri, m; Gen: eni, m;
// Ek: komşusuyla örtüşen pay; Yas 0-1; Ton: dumanın aklığı, 2 ve üstü yerden kalkan tozdur.
struct K
{
    float3 h(float i, float s) { return frac(sin(float3(i * 127.1 + s * 311.7, i * 269.5 + s * 183.3, i * 419.2 + s * 371.9)) * 43758.5453); }
    // Boğumlar: iz boyunca dizilmiş, birbirinin içine geçen yumrular. xy: yüzeyin eğimi, z: doluluk. c: aralık, e: izin yarı eni, m; v: yarı en cinsinden yanal yer.
    float3 at(float x, float v, float c, float e, float s)
    {
        float3 o = 0; float i0 = floor(x / c), top = 0;
        for (int k = -1; k <= 1; k++)
        {
            float3 r = h(i0 + k, s);
            float2 d = float2((x - (i0 + k + 0.5 + (r.x - 0.5) * 0.7) * c) / max(e, c * 0.80), v - (r.y - 0.5) * 0.55) / (0.62 + 0.50 * r.z);
            float q = exp(-2.2 * dot(d, d));
            o.xy += d * q; top += q;
        }
        return float3(o.xy / max(top, 1e-3), saturate(top * 1.05));
    }
} kk;
float2 p = UV * 2 - 1;
float3 n; float a;
float yas = saturate(Yas), es = abs(Tohum);
if (Ton < 0)
{
    // Alev: başı yuvarlak ve bembeyaz, arkaya doğru incelip turuncuya döner, ucu dalgalanır.
    float x = UV.x, g1 = f.g(float3(x * 0.55 + Bas, p.y * 0.16 + es, es * 3)), g2 = f.g(float3(x * 1.5 + Bas * 1.9, p.y * 0.4 + es, 0.3));
    float en = sqrt(saturate((1 - x) / 0.10)) * pow(saturate(x * 1.12), 0.75) * (0.52 + (g1 - 0.5) * 0.7 * (1 - x) + (g2 - 0.5) * 0.5 * (1 - x));
    float d = (en - abs(p.y + (g1 - 0.5) * 0.7 * (1 - x) * (1 - x))) / max(en, 0.02), sicak = saturate(d * 1.5) * lerp(0.25, 1, smoothstep(0.1, 0.75, x));
    a = smoothstep(0, 0.45, d) * smoothstep(0.0, 0.22, x) * saturate((PD - 20) / 100) * step(PD, SD);
    float3 r = lerp(lerp(float3(1, 0.30, 0.05), float3(1, 0.55, 0.17), saturate(sicak * 2)), float3(1, 0.90, 0.70), saturate(sicak * 2 - 1));
    return float4(r * (0.9 + A * sicak * sicak) * a / max(Uyum, 1e-6), a * 0.85);
}
bool toz = Ton >= 2;
if (Tohum >= 0)
{
    float x = lerp(Bas, Son, UV.x), e = max(Gen * 0.5, 0.05);
    float egri = (f.g(float3(x / 23, es, 0.2)) - 0.5) * 1.1 * sqrt(yas) + 0.30 * sin(x * 1.7 + es * 60 + 2 * sin(x * 0.31 + es * 9)) * smoothstep(0.004, 0.05, yas) * (1 - 0.6 * yas), v = p.y * 1.25 + egri;
    float3 q = float3(x / 7.0, p.y * 0.30 + es, es * 3.1 - yas * 0.10);
    float iri = f.g(q), orta = f.g(q * 2.6 + 0.37), ince = f.g(q * 6.7 + 0.71);
    // Küçük boğumlar izle birlikte irileşir.
    float bx = x + (orta - 0.5) * 1.3 * e, bv = v + (ince - 0.5) * 0.55;  // yumruların kenarı düzgün elips kalmasın
    float3 b = kk.at(bx, bv, 0.80, e, es), b2 = kk.at(bx, bv, 2.7, e, es + 0.31);
    b = lerp(b, b2, smoothstep(1.1, 2.6, Gen));
    float dolu = max(b.z, 0.55 * saturate(1 - 2.4 * v * v)), doku = iri * 0.5 + orta * 0.32 + ince * 0.18;
    // Taze duman dolu bir şerittir; yaşlandıkça seyrek yerlerinden kopar.
    a = smoothstep(0.03 + 0.42 * yas, 0.42 + 0.60 * yas, dolu * (0.42 + 1.10 * doku));
    a *= lerp(A, B, UV.x) * smoothstep(1.0, 0.8, abs(p.y)) * saturate(UV.x / Ek) * saturate((1 - UV.x) / Ek);  // komşu dilimler birbirinin içine söner
    float2 y = clamp(b.xy + (float2(ince, orta) - 0.5) * 0.5, -1, 1);
    n = normalize(Boyuna * y.x * 0.8 + Yan * y.y + Bak * sqrt(max(1 - dot(y, y), 0.05)));
    a *= 0.62 + 0.38 * iri;
}
else
{
    float r2 = dot(p, p);
    if (r2 >= 1) return 0;
    float z = sqrt(1 - r2);
    float3 q = float3(p * (toz ? 0.10 : 0.095), z * 0.05 - yas * 0.03) + es * float3(1.7, 2.3, 3.1);
    float iri = f.g(q), orta = f.g(q * 2.7 + 0.37), ince = f.g(q * 6.9 + 0.71), doku = iri * 0.5 + orta * 0.32 + ince * 0.18;
    // Toz tabakası kenarına doğru incelir, duman yumağı daha doludur.
    a = toz ? A * smoothstep(0.10, 0.95, z * z * (0.25 + 1.35 * doku)) : A * smoothstep(0.30 + 0.28 * yas, 1.0 + 0.25 * yas, z * (0.10 + 1.55 * doku));
    float2 e = clamp(p + (float2(orta, ince) - 0.5) * (toz ? 1.1 : 0.7), -1, 1);
    n = normalize(Boyuna * e.x + Yan * e.y + Bak * sqrt(max(1 - dot(e, e), 0.05)));
}
a *= saturate((SD - PD) / max(60, toz ? Gen * 30 : 0)) * saturate((PD - 20) / (toz ? 150 + Gen * 60 : 150));
if (a < 0.002) return 0;
float3 gun = normalize(Gunes), bakis = normalize(-Bak);
float dolay = saturate((dot(n, gun) + 0.45) / 1.45), faz = 0.75 + 1.5 * pow(saturate(dot(bakis, gun)), 5);
float3 isik = Aydin / 3.14159 * faz * lerp(toz ? 0.4 : 0.22, 1, dolay) + Ay / 3.14159 * lerp(0.3, 1, saturate((dot(n, normalize(AyYonu)) + 0.45) / 1.45)) + Gok * (0.62 + 0.38 * n.z);
float3 renk = toz ? lerp(float3(0.43, 0.370, 0.290), float3(0.80, 0.85, 0.87), step(3, Ton)) * frac(Ton) * 1.0001 : lerp(float3(1.0, 0.93, 0.85), 1, saturate(Ton * 1.3)) * Ton;
// Yanan fişek kendi dumanını aydınlatır.
return float4((renk * isik + (0.25 + 0.75 * saturate(Ton)) * float3(1.0, 0.60, 0.27) * Parla / max(Uyum, 1e-6)) * a, a);
"""

FOLYO = GURULTU + """
// Havada dönen ince şeritler: güneşi bir an yakalayan parlar, öbürleri görünmez; uzaktan yalnızca soluk bir leke kalır.
float2 p = UV * 2 - 1;
float r2 = dot(p, p);
if (r2 >= 1) return 0;
float z = sqrt(1 - r2);
float3 q = float3(p * float2(Uzun, 1) * 0.17, z * 0.05 - Yas * 0.012) + Tohum * float3(1.7, 2.3, 3.1);
float iri = f.g(q), orta = f.g(q * 2.6 + 0.37), ince = f.g(q * 6.3 + 0.71), doku = iri * 0.55 + orta * 0.30 + ince * 0.15;
float dolu = smoothstep(0.22, 1.05, z * (0.05 + 1.75 * doku)) * (0.45 + 0.8 * orta);  // kenarı yuvarlak değil, saçaklıdır
float2 yer = p * float2(Uzun, 1) * Boy * 0.5;                                      // m
float iz = max(length(ddx(yer)), length(ddy(yer)));              // bir pikselin buluttaki boyu
float parla = 0;
for (int k = 0; k < 3; k++)
{
    float goz = 0.17 * (1 + 0.6 * k);
    float2 c = yer / goz + k * 17.3 + Tohum * 53, i = floor(c), u = frac(c) - 0.5;
    float3 h = frac(sin(float3(dot(i, float2(127.1, 311.7)), dot(i, float2(269.5, 183.3)), dot(i, float2(419.2, 371.9))) + k * 7.7) * 43758.5453);
    float yar = max(0.009, 0.55 * iz), don = pow(saturate(sin(Zaman * (5 + 16 * h.z) + h.x * 6.2832)), 26);
    float2 d = (u - (h.xy - 0.5) * 0.6) * goz;
    float tek = don * step(0.45, h.y) * exp(-dot(d, d) / (yar * yar)) * min(1, 0.0010 / (yar * yar));
    parla += lerp(tek, 0.008, smoothstep(0.25, 0.7, iz / goz));  // gözden küçük olunca ortalaması
}
float a = saturate(Koyu * dolu * 0.08) * saturate((SD - PD) / 60) * saturate((PD - 20) / 150);
float3 taban = (Aydin + Ay) / 3.14159 * 0.55 + Gok * 0.75;
return float4(taban * a + min(((Aydin + Ay) * 1.6 + Gok * 3) * parla * dolu * Koyu, 7 / max(Uyum, 1e-6)), a);
"""

PATLAMA = """
// Yari: kutunun yarısı, Yer: patlamanın kutunun ortasına göre yeri, m. Tepe: bulutun kayması (xy), yüksekliği, yarıçapı.
FSimBlast f;  // Plugins/SimSensor/Shaders/SimBlast.ush
f.tex = Gurultu; f.smp = GurultuSampler;
f.kur(Tepe, Durum, Alt, Sap, Etek, Fis);
Isima = 0;
float3 ro = C * 0.01 - Yer.xyz, rd = normalize(Px - C);
float t0, t1;
if (!f.aralik(ro, rd, SD * 0.01 / max(dot(rd, ResolvedView.ViewForward), 1e-3), -Yer.xyz, Yari.xyz, t0, t1)) return 0;
const int N = 58;
float sa = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + 5.588238 * float(View.StateFrameIndexMod8), float2(0.06711056, 0.00583715))));
float kaba = (t1 - t0) / 34, T = 1, t = t0 + sa * kaba * 1.2;
bool gece = dot(Ay, 1) > dot(Aydin, 1);
float3 gun = normalize(gece ? AyYonu : Gunes), Ig = (gece ? Ay : Aydin) / 3.14159, top_ = 0;
float faz = 0.72 + 1.51 * pow(saturate(dot(rd, gun)), 5), boy = f.a * 0.30, tavan = 11 / max(Uyum, 1e-6);
float kor = min(Ates.y, tavan), golge = 0, acik = 1; int isikli = -9;
for (int i = 0; i < N && T > 0.03 && t < t1; i++)
{
    float3 p = ro + rd * t;
    float4 d = f.at(p, 1);
    // Boşta iri, dumanın yüzeyinde ince, içinde yine iri adım.
    float dt = kaba * (d.w < -0.35 ? 1.5 : d.w < 0.35 ? 0.42 : 0.9);
    t += dt;
    if (p.z < -2) continue;
    float ex = d.x * Yog.x + d.y * Yog.y;
    if (ex < 1e-4) continue;
    float tut = 1 - exp(-ex * dt);
    // Güneşin ve göğün önündeki duman üç adımda bir ölçülür: komşu adımlarda neredeyse aynıdır. Görünmeyecek kadar seyrekse ölçülmez.
    [branch] if (i - isikli > 2 && T * tut > 0.012)
    {
        isikli = i; golge = 0;
        [loop] for (int k = 0; k < 2; k++)
        {
            float4 g = f.at(p + gun * boy * (0.35 + 1.15 * k), 0);
            golge += (g.x * Yog.x + g.y * Yog.y) * boy * (0.7 + 0.9 * k);
        }
        float4 ust = f.at(p + float3(0, 0, boy * 0.9), 0);
        acik = exp(-0.5 * (ust.x * Yog.x + ust.y * Yog.y) * boy);
    }
    float3 alb = (d.x * Yog.x * Is.rgb + d.y * Yog.y * Toz.rgb) / ex;
    float3 L = alb * (Ig * faz * (0.80 * exp(-golge) + 0.20 * exp(-golge * 0.22)) + Gok * lerp(0.30, 1.0, acik));
    // Ateş: sıcak yer açık sarıdır, soğudukça turuncuya ve koyu kırmızıya döner, isle örtülür.
    float h = f.ates(d, Ates.x, Ates.z);
    float3 renk = lerp(lerp(float3(1.0, 0.13, 0.012), float3(1.0, 0.36, 0.065), saturate(h * 2.2)), float3(1.0, 0.68, 0.30), saturate(h * 2.2 - 1.1));
    L += renk * pow(h, 1.7) * kor;
    L += alb * float3(1.0, 0.45, 0.14) * kor * 0.10 * Ates.w * exp(-dot(p - f.tepe, p - f.tepe) / (1.6 * f.a * f.a));  // ateşin isi içeriden aydınlatması
    top_ += T * tut * L;
    T *= 1 - tut;
}
float yakin = saturate((t1 - 0.6) / 3);
Isima = top_ * yakin;
return (1 - T) * yakin;
"""


SUTUN = """
// Yangın, işaret dumanı, sis perdesi, toz hortumu ve anızın dumanı. Biçim: Plugins/SimSensor/Shaders/SimPlume.ush. Yari, Yer: M_Patlama'daki gibi.
FSimPlume f;
f.tex = Gurultu; f.smp = GurultuSampler; f.genis = Genis; f.varis = Varis; f.hsmp = GenisSampler;
f.kur(K0, K1, K2, K3);
Isima = 0;
float3 ro = C * 0.01 - Yer.xyz, rd = normalize(Px - C);
float t0, t1;
if (!f.kutu(ro, rd, SD * 0.01 / max(dot(rd, ResolvedView.ViewForward), 1e-3), -Yer.xyz, Yari.xyz, t0, t1)) return 0;
float sa = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + 5.588238 * float(View.StateFrameIndexMod8), float2(0.06711056, 0.00583715))));
bool gece = dot(Ay, 1) > dot(Aydin, 1), ici = false, anizda = f.tur == 3;
float3 gun = normalize(gece ? AyYonu : Gunes), Ig = (gece ? Ay : Aydin) / 3.14159, top_ = 0;
float bg = dot(rd, gun), faz = 0.74 + 1.3 * pow(saturate(bg), 5) + 0.9 * pow(saturate(bg), 24), tavan = 11 / max(Uyum, 1e-6), kor = min(Parla.x, tavan);
float T = 1, t = t0, golge = 0, parlak = dot(Renk.rgb, 0.3333); int isikli = -9;
for (int i = 0; i < (anizda ? 116 : 84) && T > 0.02 && t < t1; i++)
{
    float3 p = ro + rd * t;
    f.ayrinti = t > 110 ? 3 : 4;
    FSimPlumePoint y = f.yer(p);
    // Dumanın dışında yüzeye kadar atlanır; içinde adım, dumanın o yerdeki kalınlığına göredir.
    float seyrek = 1 + 0.0012 * t, ad = anizda ? max(y.r * 0.22, 0.009 * t) : y.r * 0.17 * seyrek;
    if (y.uz > 0.05 * y.r) { t += max(y.uz * 0.82, anizda ? max(0.15 * y.r, 0.006 * t) : 0.10 * y.r); ici = false; continue; }
    if (!ici) { t += sa * ad; ici = true; continue; }
    float d, ex = 0; float2 al = f.ates(p, y.t);
    if (f.tur == 0) ad = f.adim(p.z, ad, 0.13 * f.r0 * seyrek);
    ex = y.pay > 0.002 ? f.duman(y, 0, 1, d) : 0;
    if (al.x > 0) ex *= lerp(0.35, 1, smoothstep(0.35, 1.25, p.z / f.alev)) * (1 - 0.75 * al.x);
    if (ex > 0 && d > 0.45) ad *= 1.7;
    if (anizda && y.pay <= 0.002) ad *= 2.5;
    t += ad;
    float ek = 2.6 / max(f.r0, 0.5) * al.x;       // alevin kendi örtmesi
    if (ex + ek < 1e-4) continue;
    float tut = 1 - exp(-(ex + ek) * ad);
    float3 L = 0;
    if (ex > 1e-4)
    {
        // Güneşin geçtiği kalınlık: dumanın kesitinde çember kirişi, üstüne iri kabarcıkların payı.
        [branch] if (i - isikli > 1 && T * tut > 0.008)
        {
            isikli = i;
            float3 sd = anizda ? y.n * dot(gun, y.n) + 0.3 * gun : gun - y.e * dot(gun, y.e) * (f.tur == 0 ? 0.92 : 0.4);
            float a2 = max(dot(sd, sd), 0.02), b2 = dot(y.o, sd), kir = (-b2 + sqrt(max(b2 * b2 + a2 * max(1.05 - dot(y.o, y.o), 0), 0))) / a2, dk;
            FSimPlumePoint u = y; float ot = min(0.45, kir * 0.6); u.o += gun * ot;
            float yk = f.duman(u, float3(dot(gun, y.e) * ot * y.r, dot(gun.xy, float2(-f.ek.y, f.ek.x)) * ot * y.r, gun.z * ot * y.r), 0, dk);
            golge = kir * y.r * lerp(f.yog * y.pay * 0.55, yk, 0.6);
        }
        float acik = exp(-0.45 * f.yog * y.pay * y.r * saturate(0.9 - y.o.z));
        // Açık renkli dumanda ışık çok kez saçılır ve içine işler; kara iste hemen tutulur.
        float gecen = 0.50 * exp(-golge) + parlak * (0.27 * exp(-0.28 * golge) + 0.17 * exp(-0.07 * golge)) + 0.22 * exp(-golge) * (1 - parlak);
        L = Renk.rgb * (Ig * faz * gecen + Gok * lerp(0.28, 0.92, acik));
        // Ateş kendi dumanını alttan aydınlatır.
        float3 fu = p - float3(0, 0, f.alev * 0.7);
        L += (Renk.rgb + 0.03) * float3(1.0, 0.42, 0.12) * kor * Parla.y * exp(-0.18 * ex * y.r) * (anizda ? 0.9 * exp(-0.75 * y.t - 0.6 * dot(y.o, y.o)) : 1 / (1 + dot(fu, fu) / (f.r0 * f.r0 * 2.2)));
        L *= ex;
    }
    if (ek > 0)
    {
        float h = al.y;
        float3 renk = lerp(lerp(float3(1.0, 0.10, 0.008), float3(1.0, 0.33, 0.050), saturate(h * 2.4)), float3(1.0, 0.66, 0.27), saturate(h * 2.4 - 1.0));
        L += ek * renk * kor * (0.10 + 1.6 * pow(h, 1.6));
    }
    top_ += T * tut * L / (ex + ek);
    T *= 1 - tut;
}
float yakin = saturate((t1 - 0.6) / 3);
Isima = top_ * yakin;
return (1 - T) * yakin;
"""

YANIK = GURULTU + """
// Hal: koyuluk, tohum, isin payı (0: yalnızca savrulmuş toprak), çukurun yarıçapı (lekenin yarısı cinsinden). Cikis: Renk ve örtme; Egim: yüzeyin yönü.
struct Y
{
    F f; float s, c;
    // Yükseklik, çukurun yarıçapı cinsinden: çanak, kabarık kenar, savrulan topaklar.
    float h(float2 p, out float r, out float n1, out float n2)
    {
        n1 = f.g(float3(p * 0.9 + s * 3, 0.7)); n2 = f.g(float3(p * 4.1 + s, s));
        r = length(p) / c * (1 + (n1 - 0.5) * 0.35);
        float ic = min(r, 1), kenar = (r - 1.12) / 0.26;
        float n3 = f.g(float3(p * 9.7 + s, 0.2));
        return -0.85 * (1 - ic * ic) + 0.34 * exp(-kenar * kenar) * (0.45 + 1.1 * n2) + ((n2 - 0.5) * 0.26 + (n3 - 0.5) * 0.10) * smoothstep(4.2, 0.9, r);
    }
} y;
y.f = f; y.s = Hal.y; y.c = Hal.w;
float2 p = UV * 2 - 1;
float l = length(p); float2 yon = p / max(l, 1e-3);
float r, n1, n2, u0, u1, u2;
float h = y.h(p, r, n1, n2);
float adim = max(0.006, max(length(ddx(p)), length(ddy(p))));
float2 egim = float2(y.h(p + float2(adim, 0), u0, u1, u2) - h, y.h(p + float2(0, adim), u0, u1, u2) - h) * Hal.w / adim;
// Işınsal izler: savrulan toprak her yöne aynı uzağa düşmez.
float isin = f.g(float3(yon * 1.31 + Hal.y * 7, 0.3)) * 0.55 + f.g(float3(yon * 3.7 + Hal.y * 5, 0.8)) * 0.45, ince = f.g(float3(p * 2.3, Hal.y));
float uzak = r / (2.5 + 11.0 * isin * isin);
float serpme = smoothstep(1.15, 0.35, uzak + (n2 - 0.5) * 0.7), cukur = smoothstep(1.35, 1.0, r);
float toz = 0.72 * smoothstep(1.0, 0.30, l + (n1 - 0.5) * 0.5) * (0.45 + 0.55 * ince);
float is = smoothstep(0.80, 0.22, l * (1.30 - 0.65 * isin) + (n1 - 0.5) * 0.45 + (ince - 0.5) * 0.25 + (1 - Hal.z) * 0.42) * Hal.z;
float3 taze = lerp(float3(0.095, 0.068, 0.045), float3(0.225, 0.168, 0.112), saturate(0.15 + 0.55 * smoothstep(0.55, 1.25, r) + (n2 - 0.5) * 0.9));
float3 renk = lerp(float3(0.235, 0.182, 0.122), taze, saturate(max(serpme, cukur) * 1.2));
renk *= lerp(0.45, 1, smoothstep(0.0, 1.05, r));      // çanağın dibi gölgede ve nemli
renk = lerp(renk, float3(0.013, 0.012, 0.011), saturate(is * 1.25) * lerp(1, 0.55, cukur));
float ort = saturate(max(max(cukur, serpme * 0.92), max(toz, is * 0.95))) * Hal.x * smoothstep(1.0, 0.86, l);
Egim = normalize(float3(-egim * lerp(0.95, 0.55, smoothstep(1.2, 2.6, r)), 1));
return float4(renk, ort);
"""

ANIZ = GURULTU + """
// Yanmış tarla ve üstünde yürüyen kor hattı. Konum: haritanın ortasına göre, cm. Merkez.w: haritanın yarısı, m. Hal: yaşı, alevin yanma süresi, tohum, korun sönmesi.
// Kul: koyuluk, açık külün payı, yanmadan kalan öbeklerin payı.
float3 p = Konum * 0.01; float yari = Merkez.w, goze = PD * 0.01;
float2 d = float2(0.83 * p.x - 0.56 * p.y, 0.56 * p.x + 0.83 * p.y);
float n0 = f.g(float3(p.xy / 67, Hal.z * 2)), n1 = f.g(float3(d / 8.7, Hal.z * 5)), n2 = f.g(float3(p.xy / 2.4, Hal.z * 9)), n3 = f.g(float3(d / 0.61, Hal.z * 3));
float2 q = p.xy + (float2(n1, n2) - 0.5) * 1.1 * yari / 64 + (float2(n3, n1) - 0.5) * 0.5;
float4 m = Varis.SampleLevel(VarisSampler, q / (2 * yari) + 0.5, 0);
float s = Hal.x - m.x + (n2 - 0.5) * 2.4 + (n3 - 0.5) * 1.2;   // alev geçeli geçen süre
float yanar = smoothstep(0.40, 0.60, m.y + (n2 - 0.5) * 0.35) * (1 - smoothstep(0.97, 1.0, max(abs(p.x), abs(p.y)) / yari));
yanar *= 1 - smoothstep(0.40 + 0.004 * goze, 0.9 + 0.012 * goze, abs(p.z - m.z));  // duvarı ve ağacı değil yalnızca yeri boyar
float n4 = f.g(float3(d / 0.13 + n2, Hal.z * 11)), kalan = smoothstep(0.80, 0.92, n1 * 0.44 + n0 * 0.26 + n2 * 0.14 + n3 * 0.10 + n4 * 0.06 + Kul.z * 0.9) * 0.8;  // kenarı saçaklı, içi yarı yanık
float gecti = smoothstep(0.0, 1.4, s) * yanar * (1 - kalan);
float acik = Kul.y * smoothstep(0.44, 0.76, n1 * 0.36 + n0 * 0.24 + n3 * 0.22 + n4 * 0.18) * smoothstep(3, 45, s);
float3 renk = lerp(lerp(float3(0.0085, 0.0080, 0.0078), float3(0.036, 0.031, 0.027), n2 * n2), float3(0.300, 0.288, 0.270), acik * 0.36);
float hat = smoothstep(-0.2, 0.7, s) * (1 - smoothstep(0.45 * Hal.y, 1.1 * Hal.y, s)), kor = smoothstep(0.72, 0.90, n4 * 0.62 + n3 * 0.38) * smoothstep(0.48, 0.80, n1 * 0.6 + n2 * 0.4) * exp(-max(s, 0) / Hal.w) * step(0, s);
float tavan = 11 / max(Uyum, 1e-6);
Isima = float3(1, 0.24, 0.035) * yanar * (1 - kalan) * (hat * (0.12 + 1.1 * n3 * n3) * min(26000, tavan * 0.55) + kor * min(900, tavan * 0.07));
return float4(renk, saturate(gecti * Kul.x * (0.84 + 0.22 * n3)));
"""

ALEV = GURULTU + """
// Yerden kalkan alev dili. Gen, Boy: eni ve boyu, m; kart ondan büyüktür. Diller yükselir, tepesinden koparak söner.
float2 u = float2((UV.x - 0.5) * Gen * 1.5, (Dik > 0 ? UV.y : 1 - UV.y) * Boy * 1.55 - 0.12 * Boy);
float v = 0.7 + 1.9 * sqrt(max(Boy, 0.2)), z = u.y / Boy, e = 0.5 * Gen, kenar = abs(u.x) / e;
float n1 = f.g(float3(u.x / (2.3 * e), (u.y - v * Yas) / (4.6 * e), Tohum * 7 + Yas * 0.06));
u.x += (n1 - 0.5) * 1.1 * e * saturate(z * 1.4);
float n2 = f.g(float3(u.x / (1.05 * e), (u.y - 1.3 * v * Yas) / (3.4 * e), Tohum * 13 + Yas * 0.09));
u.x += (n2 - 0.5) * 0.35 * e;
float n3 = f.g(float3(u.x / (0.48 * e), (u.y - 1.6 * v * Yas) / (1.9 * e), Tohum * 23));
float r = abs(u.x) / e, d = 0.80 - r * r * (0.70 + 0.8 * max(z, 0)) - max(z, 0) * 1.02 + (n1 - 0.5) * 1.35 + (n2 - 0.5) * 0.95 + (n3 - 0.5) * 0.40 * saturate(1.3 - PD / 9000) - 1.3 * (1 - Guc);
d = min(d, 1) - smoothstep(0.85, 1.48, kenar) * 1.4 - smoothstep(1.10, 1.43, z) * 1.4;
float a = smoothstep(0.02, 0.26, d) * smoothstep(-0.12, 0.03, z) * saturate((SD - PD) / 45), h = saturate(d * 0.85 + 0.28 * (1 - z));
float kor = min(Isik, 5.5 / max(Uyum, 1e-6));
float3 renk = lerp(lerp(float3(1.0, 0.085, 0.004), float3(1.0, 0.26, 0.026), saturate(h * 1.9)), float3(1.0, 0.52, 0.15), saturate(h * 1.9 - 0.9));
return float4(renk * kor * (0.14 + 1.25 * pow(h, 1.4)) * a, a * (0.25 + 0.55 * h));
"""

SOK = GURULTU + """
// Şok cephesi: havanın sıkıştığı ince kabuk ışığı kırar. Kürenin arka yüzünde bir kez hesaplanır; kabuk yalnızca teğet bakılan kenarında seçilir.
// Cephe: yarıçapı ve kalınlığı (cm), gücü, buğusu. Yerde: kaldırdığı tozun payı, su mu, tohum.
Isima = 0; Ort = 0;
if (Taraf > 0) return 0;
float3 rd = normalize(Px - C), o = C;                     // sıfır noktası patlamanın yeri
float yol = -dot(o, rd);
float3 q = o + rd * yol;                                  // ışının merkeze en yakın yeri
float b = length(q), u = (Cephe.x - b) / Cephe.y, goz = length(o);
float gorunen = SD / max(dot(rd, ResolvedView.ViewForward), 1e-3);
// Cephenin yere değdiği yerde ince bir toz halkası koşar; görünen yüzeyin üstüne bindiği için araziyi izler.
float3 yer = o + rd * gorunen;
float dy = (Cephe.x - length(yer)) / Cephe.y, benek = f.g(float3(normalize(yer.xy + 1e-3) * 2.3, Yerde.z * 7)) * 0.6 + f.g(float3(yer.xy / (Cephe.y * 9), Yerde.z)) * 0.4;
float halka = Yerde.x * smoothstep(-0.12, 0.10, dy + (benek - 0.5) * 0.5) * exp(-max(dy, 0) * (0.55 + 1.2 * (1 - benek))) * saturate(1.3 - abs(yer.z) / (0.22 * Cephe.x + 200)) * saturate(0.25 + 1.3 * benek);
Ort = 0.75 * halka;
Isima = lerp(float3(0.43, 0.37, 0.29), float3(0.80, 0.85, 0.87), Yerde.y) * ((Aydin + Ay) / 3.14159 * 0.75 + Gok) * Ort;
if (yol < 0 || gorunen < yol) return 0;                   // kenarın önünde bir şey var
float2 yon = float2(dot(q, ResolvedView.ViewRight), -dot(q, ResolvedView.ViewUp)) / max(b, 1);
float on = smoothstep(-0.12, 0.065, u) * exp(-max(u, 0) * 1.15), arka = 0.35 * exp(-pow((u - 2.6) / 1.1, 2));
float guc = Cephe.z * (on - arka);
// Sıkışan havanın önü açık, arkası koyu bir çizgi bırakır; nemli havada arkasında buğu yoğunlaşır.
float bugu = Cephe.w * smoothstep(-0.05, 0.25, u) * exp(-max(u - 0.3, 0) * 0.22) * saturate(q.z / (0.05 * Cephe.x) + 0.3);
float3 gok = Gok + 0.15 * (Aydin + Ay) / 3.14159;
Isima += gok * (0.27 * Cephe.z * on + 0.9 * bugu);
Ort = saturate(Ort + 0.16 * Cephe.z * arka * 2.8 + 0.06 * Cephe.z * on + bugu);
return -yon * guc * 0.021;
"""

KESEK = GURULTU + """
float a = f.g(P * 0.011), b = f.g(P * 0.043 + 0.3);
return lerp(float3(0.085, 0.060, 0.040), float3(0.235, 0.175, 0.118), saturate(a * 0.7 + b * 0.5 - 0.11));
"""


def ortak(g, yer):
    """Güneş, gök, göz uyumu ve gürültü. yer: güneşin aydınlığının okunduğu nokta; yerin altında sıfırdır."""
    return {"Gunes": g.node("SkyAtmosphereLightDirection"), "Aydin": g.node("SkyAtmosphereLightIlluminance", {"": yer}), "Uyum": g.node("EyeAdaptation"),
            "AyYonu": g.node("SkyAtmosphereLightDirection", light_index=1), "Ay": g.node("SkyAtmosphereLightIlluminance", {"": yer}, light_index=1),
            "Gok": g.node("SkyLightEnvMapSample", {"Direction": g.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0)), "Roughness": g.node("Constant", r=1.0)}),
            "Gurultu": g.node("TextureObjectParameter", parameter_name="Gurultu", texture=unreal.load_asset("/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseShape128"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)}


def parca(g, sayi):
    """Parça başına gelen sayılar."""
    return [g.node("VertexInterpolator", {"": g.node("PerInstanceCustomData", data_index=i)}) for i in range(sayi)]


def eksen(g, x, y, z):
    """Parçanın düzlemindeki yön, dünyada."""
    n = g.node("Transform", {"": g.node("Constant3Vector", constant=unreal.LinearColor(x, y, z, 0))})
    n.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
    n.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    return n


def cikislar(kod, **adlar):
    """Kodun ek çıkışları; değer bileşen sayısıdır."""
    hepsi = []
    for ad, boy in adlar.items():
        c = unreal.CustomOutput()
        c.set_editor_property("output_name", ad)
        c.set_editor_property("output_type", {1: unreal.CustomMaterialOutputType.CMOT_FLOAT1, 3: unreal.CustomMaterialOutputType.CMOT_FLOAT3}[boy])
        hepsi.append(c)
    kod.set_editor_property("additional_outputs", hepsi)


SAYDAM = {"blend_mode": unreal.BlendMode.BLEND_ALPHA_COMPOSITE, "shading_model": unreal.MaterialShadingModel.MSM_UNLIT, "two_sided": True}


def fisek(m, g):
    edit.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    a, b, bas, yas, parla, ton, tohum, ek, son, gen = parca(g, 10)
    v = g.code(FISEK, 4, UV=g.node("TextureCoordinate"), A=a, B=b, Bas=bas, Son=son, Gen=gen, Ek=ek, Yas=yas, Parla=parla, Ton=ton, Tohum=tohum, SD=g.node("SceneDepth"), PD=g.node("PixelDepth"),
               Boyuna=eksen(g, 1, 0, 0), Yan=eksen(g, 0, 1, 0), Bak=g.node("CameraVectorWS"), **ortak(g, g.node("WorldPosition")))
    g.out(g.code("return V.rgb;", 3, V=v), P.MP_EMISSIVE_COLOR)
    g.out(g.code("return V.a;", 1, V=v), P.MP_OPACITY)


def folyo(m, g):
    edit.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    koyu, boy, yas, tohum, uzun = parca(g, 5)
    v = g.code(FOLYO, 4, UV=g.node("TextureCoordinate"), Koyu=koyu, Boy=boy, Yas=yas, Tohum=tohum, Uzun=uzun, Zaman=g.node("Time"), SD=g.node("SceneDepth"), PD=g.node("PixelDepth"), **ortak(g, g.node("WorldPosition")))
    g.out(g.code("return V.rgb;", 3, V=v), P.MP_EMISSIVE_COLOR)
    g.out(g.code("return V.a;", 1, V=v), P.MP_OPACITY)


def patlama(m, g):
    m.set_editor_property("disable_depth_test", True)  # derinlik ışının üstünde karşılaştırılır
    orta = g.node("ObjectPositionWS")
    girdi = {"Px": g.node("Subtract", {"A": g.node("WorldPosition"), "B": orta}), "C": g.node("Subtract", {"A": g.node("CameraPositionWS"), "B": orta}), "SD": g.node("SceneDepth"), **ortak(g, orta)}
    for ad, deger in {"Yari": (10, 10, 10, 0), "Yer": (0, 0, -8, 0), "Tepe": (0, 0, 6, 6),
                      "Durum": (0, 0, 0.3, 6),      # dönme (rad), kopma, tohum, ateş topunun yarıçapı
                      "Alt": (0, 0, 6, 8),          # yerdeki kayma (xy), sütunun yüksekliği (0: havada), yarıçapı
                      "Sap": (0, 0, 0, 0),          # sütunun yarıçapı, yoğunluğu, yükselişi
                      "Etek": (0, 2, 0, 0),         # yerde yayılan tozun yarıçapı, yüksekliği, yoğunluğu
                      "Fis": (0, 0, 1, 0),          # fırlayan toprağın hızı, yoğunluğu, etkin süresi, düşüşü
                      "Yog": (1, 1, 0, 0),          # isin ve tozun ışığı kesme gücü, 1/m
                      "Is": (0.05, 0.045, 0.04, 1), "Toz": (0.40, 0.33, 0.24, 1),
                      "Ates": (0, 100000, 0.6, 0),  # yayılması, parlaklığı (cd/m²), geçişi, isi aydınlatması
                      }.items():
        girdi[ad] = (g.vector(ad, deger), "RGBA")
    ana = g.code(PATLAMA, 1, **girdi)
    ana.set_editor_property("include_file_paths", ["/SimSensor/SimBlast.ush"])
    cikislar(ana, Isima=3)
    # Yalnızca arka yüz: kamera kutunun içindeyken de dışındayken de her pikselde bir kez.
    on = g.node("TwoSidedSign")
    g.out(g.code("return S < 0 ? A : 0;", 1, S=on, A=ana), P.MP_OPACITY)
    g.out(g.code("return S < 0 ? A : 0;", 3, S=on, A=(ana, "Isima")), P.MP_EMISSIVE_COLOR)


def sutun(m, g):
    m.set_editor_property("disable_depth_test", True)  # derinlik ışının üstünde karşılaştırılır
    orta = g.node("ObjectPositionWS")
    girdi = {"Px": g.node("Subtract", {"A": g.node("WorldPosition"), "B": orta}), "C": g.node("Subtract", {"A": g.node("CameraPositionWS"), "B": orta}), "SD": g.node("SceneDepth"), **ortak(g, orta)}
    for ad, deger in {"Yari": (10, 10, 10, 0), "Yer": (0, 0, -8, 0),
                      "K0": (0, 10, 60, 0.3),      # tür, yaşı, süresi, tohum
                      "K1": (3, 0, 6, 20),         # rüzgâr, yükselme hızı ve sönme süresi
                      "K2": (2, 0.2, 1, 0),        # yarıçap, genişleme, yoğunluk, alevin boyu
                      "K3": (60, 1, 0, 8),         # dağılma süresi, perdenin yönü, sis bombası sayısı; anızda haritanın yarısı ve alevin yanma süresi
                      "Renk": (0.05, 0.045, 0.04, 1), "Parla": (0, 0, 0, 0),  # alevin parlaklığı (cd/m²), dumanı aydınlatması
                      }.items():
        girdi[ad] = (g.vector(ad, deger), "RGBA")
    girdi["Genis"], girdi["Varis"] = harita(g, "Genis"), harita(g, "Varis")
    ana = g.code(SUTUN, 1, **girdi)
    ana.set_editor_property("include_file_paths", ["/SimSensor/SimPlume.ush"])
    cikislar(ana, Isima=3)
    on = g.node("TwoSidedSign")  # yalnızca arka yüz: M_Patlama'daki gibi
    g.out(g.code("return S < 0 ? A : 0;", 1, S=on, A=ana), P.MP_OPACITY)
    g.out(g.code("return S < 0 ? A : 0;", 3, S=on, A=(ana, "Isima")), P.MP_EMISSIVE_COLOR)


def harita(g, ad):
    """Oyunun yazdığı kare harita (SimField.cpp)."""
    return g.node("TextureObjectParameter", parameter_name=ad, texture=unreal.load_asset("/Engine/EngineResources/Black"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)


def aniz(m, g):
    """Yanan tarlanın yere yansıtılan karası, külü ve korları."""
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    merkez = g.vector("Merkez", (0, 0, 0, 80))
    v = g.code(ANIZ, 4, Konum=g.node("Subtract", {"A": g.node("WorldPosition"), "B": (merkez, "RGB")}), Merkez=(merkez, "RGBA"), Hal=(g.vector("Hal", (60, 6, 0.3, 40)), "RGBA"), Kul=(g.vector("Kul", (0.95, 0.5, 0.05, 0)), "RGBA"),
               PD=g.node("PixelDepth"), Uyum=g.node("EyeAdaptation"), Varis=harita(g, "Varis"), Gurultu=ortak(g, g.node("WorldPosition"))["Gurultu"])
    cikislar(v, Isima=3)
    g.out(g.code("return V.rgb;", 3, V=v), P.MP_BASE_COLOR)
    g.out(g.node("Constant", r=0.97), P.MP_ROUGHNESS)
    g.out(g.node("Constant", r=0.08), P.MP_SPECULAR)  # is ışığı yansıtmaz
    g.out(g.code("return V.a;", 1, V=v), P.MP_OPACITY)
    g.out(v, P.MP_EMISSIVE_COLOR, "Isima")


def alev(m, g):
    edit.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    tohum, yas, omur, boy, gen, guc, isik = parca(g, 7)
    v = g.code(ALEV, 4, UV=g.node("TextureCoordinate"), Tohum=tohum, Yas=yas, Omur=omur, Boy=boy, Gen=gen, Guc=guc, Isik=isik, Dik=g.node("ScalarParameter", parameter_name="Dik", default_value=1.0), SD=g.node("SceneDepth"), PD=g.node("PixelDepth"),
               Uyum=g.node("EyeAdaptation"), Gurultu=ortak(g, g.node("WorldPosition"))["Gurultu"])
    g.out(g.code("return V.rgb;", 3, V=v), P.MP_EMISSIVE_COLOR)
    g.out(g.code("return V.a;", 1, V=v), P.MP_OPACITY)


def yanik(m, g):
    """Patlayan yerde kalan is ve savrulmuş toprak: yere yansıtılan leke."""
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    v = g.code(YANIK, 4, UV=g.node("TextureCoordinate"), Hal=(g.vector("Hal", (0.8, 0.3, 0.5, 0.17)), "RGBA"), Gurultu=ortak(g, g.node("WorldPosition"))["Gurultu"])
    cikislar(v, Egim=3)
    g.out(v, P.MP_NORMAL, "Egim")
    g.out(g.code("return V.rgb;", 3, V=v), P.MP_BASE_COLOR)
    g.out(g.node("Constant", r=0.95), P.MP_ROUGHNESS)
    g.out(g.code("return V.a;", 1, V=v), P.MP_OPACITY)


def hiz(m, g):
    """Bulutla birlikte yükselen, görünmeyen küre: yalnızca hareketini yazar. Bu olmadan geçmiş kareler dumanın eski yeriyle karışır ve düşey çizgiler bırakır."""
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("output_translucent_velocity", True)
    g.out(g.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 0, 0)), P.MP_EMISSIVE_COLOR)
    g.out(g.node("Constant", r=1.0), P.MP_OPACITY)


def sok(m, g):
    m.set_editor_property("disable_depth_test", True)  # derinlik ışının üstünde karşılaştırılır
    m.set_editor_property("refraction_method", unreal.RefractionMode.RM_2D_OFFSET)
    orta = g.node("ObjectPositionWS")
    isik = {k: v for k, v in ortak(g, orta).items() if k in ("Aydin", "Ay", "Gok", "Gurultu")}
    v = g.code(SOK, 2, Px=g.node("Subtract", {"A": g.node("WorldPosition"), "B": orta}), C=g.node("Subtract", {"A": g.node("CameraPositionWS"), "B": orta}), SD=g.node("SceneDepth"),
               Taraf=g.node("TwoSidedSign"), Cephe=(g.vector("Cephe", (1000, 100, 0, 0)), "RGBA"), Yerde=(g.vector("Yerde", (0, 0, 0, 0)), "RGBA"), **isik)
    cikislar(v, Isima=3, Ort=1)
    g.out(v, P.MP_REFRACTION)
    g.out(v, P.MP_EMISSIVE_COLOR, "Isima")
    g.out(v, P.MP_OPACITY, "Ort")


def kesek(m, g):
    """Çukurdan savrulan toprak parçaları."""
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    edit.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    edit.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE, True)
    g.out(g.code(KESEK, 3, P=g.node("WorldPosition"), Gurultu=ortak(g, g.node("WorldPosition"))["Gurultu"]), P.MP_BASE_COLOR)
    g.out(g.node("Constant", r=0.95), P.MP_ROUGHNESS)


def kur():
    bicim = {}
    for ad, dosya in (("M_Patlama", "SimBlast.ush"), ("M_Sutun", "SimPlume.ush")):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Plugins", "SimSensor", "Shaders", dosya), encoding="utf-8") as d: bicim[ad] = d.read()
    for ad, yap, kod in (("M_Fisek", fisek, FISEK), ("M_Folyo", folyo, FOLYO), ("M_Patlama", patlama, PATLAMA), ("M_DumanHizi", hiz, ""), ("M_Yanik", yanik, YANIK), ("M_Sok", sok, SOK), ("M_Kesek", kesek, KESEK), ("M_Sutun", sutun, SUTUN), ("M_Aniz", aniz, ANIZ), ("M_AnizAlevi", alev, ALEV)):
        ozet = signature(kod, bicim.get(ad, ""), inspect.getsource(yap), inspect.getsource(ortak), inspect.getsource(parca), inspect.getsource(eksen), inspect.getsource(cikislar), inspect.getsource(harita), repr(sorted(SAYDAM)))
        if unchanged(f"{MASTERS}/{ad}", ozet): continue
        m, g = malzeme(f"{MASTERS}/{ad}", **SAYDAM)
        yap(m, g)
        for hata in edit.recompile_material(m) or []: raise RuntimeError(f"{ad}: {hata}")
        unreal.EditorAssetLibrary.set_metadata_tag(m, "Ozet", ozet)
        bitir(m, g)
        unreal.log(f"AKTARILDI ana malzeme: {ad}")


if __name__ == "__main__": kur()
