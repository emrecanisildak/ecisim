"""Havası çevresinden ayrı olan bölgenin dışarıdan görünüşü (ecisim.ps1 zemin): /Game/Materials/M_HavaBolgesi.

Kutunun arka yüzleri çizilir; her pikselde göz ışını bölgenin içinden geçirilir: toz duvarı, yağmur ve kar perdesi, sis örtüsü, fırtına bulutu.
Ölçüler metredir ve kutunun ortasına göredir. Sayıları her karede SimFronts.cpp yazar. Koyuluk görüş uzaklığından gelir (3,912 / görüş);
ışık güneşin yerdeki aydınlığından ve gökyüzünün parlaklığından hesaplanır. Kabarıklıkların boyu ve renkler görsel tahmindir.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aktarim import bitir, malzeme
from malzemeler import P

KOD = """
struct FBolge
{
    float4 k[4]; int n; float R, zaman, toz, tozTavan; float2 ruz;
    Texture3D tex; SamplerState smp;
    float2 kose(int i) { float4 v = k[i >> 1]; return (i & 1) ? v.zw : v.xy; }
    // Sınırdan içeriye uzaklık; dışarıda eksi.
    float ic(float2 p)
    {
        if (n < 3) return R - length(p);
        float d = 1e12, s = -1;
        for (int i = 0, j = n - 1; i < n; j = i++)
        {
            float2 a = kose(j), b = kose(i), e = b - a, w = p - a, q = w - e * saturate(dot(w, e) / max(dot(e, e), 1e-3));
            d = min(d, dot(q, q));
            bool x = p.y >= a.y, y = p.y < b.y, z = e.x * w.y > e.y * w.x;
            if ((x && y && z) || (!x && !y && !z)) s = -s;
        }
        return s * sqrt(d);
    }
    // Dokunun değerleri 0,76-0,97 arasındadır. adim: ışının adımı; ondan ince kabarıklık okunmaz.
    float g(float3 p, float boy, float adim) { return saturate((tex.SampleLevel(smp, p / boy, clamp(log2(max(adim, 1.0) * 128.0 / boy) - 1.5, 0, 5)).r - 0.80) / 0.15); }
    float tozu(float3 p, float h, float d, float adim)
    {
        float3 q = float3(p.xy - ruz * zaman * 0.35, h);
        float iri = g(q - float3(0, 0, zaman * 3.0), 3600, adim) - 0.5, orta = g(q - float3(0, 0, zaman * 5.0) + 310, 1150, adim) - 0.5, ince = g(q - float3(0, 0, zaman * 6.0) + 170, 380, adim) - 0.5;
        float kabar = iri * 620 + orta * 330 + ince * 130, burun = 190 * exp(-pow((h - 170) / 230, 2));
        float on = smoothstep(-40, 90, d + kabar * 0.8 + burun - 170), tepe = tozTavan * (0.60 + 0.40 * smoothstep(0, 2600, d));
        return on * (1 - smoothstep(-150, 150, h - tepe + kabar * 0.75)) * (0.5 + 0.5 * exp(-max(h, 0) / 380));
    }
} b;
b.k[0] = K0; b.k[1] = K1; b.k[2] = K2; b.k[3] = K3; b.n = int(Bicim.x + 0.5); b.R = Bicim.y; b.zaman = Zaman;
b.toz = Toz.x; b.tozTavan = Toz.y; b.ruz = Ruzgar.xy; b.tex = Gurultu; b.smp = GurultuSampler;
Renk = 0;
float kenar = Bicim.z, pay = Bicim.w;
float3 ro = C * 0.01, rd = normalize(Px - C), ir = 1.0 / (rd + 2e-6 * (step(0, rd) * 2 - 1)), l0 = (-Yari.xyz - ro) * ir, l1 = (Yari.xyz - ro) * ir, lo = min(l0, l1), hi = max(l0, l1);
float t0 = max(max(lo.x, lo.y), max(lo.z, 0)), t1 = min(min(hi.x, hi.y), min(hi.z, SD * 0.01 / max(dot(rd, ResolvedView.ViewForward), 1e-3)));
if (t1 <= t0) return 0;
const int N = 46;
float sa = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + 5.588238 * float(View.StateFrameIndexMod8), float2(0.06711056, 0.00583715))));
float T = 1, t = t0 + sa * min(60.0, (t1 - t0) / N), yer = 0, top_ = 0;
float3 renk = 0; float parla = 0;
float3 Gun = normalize(Gunes), Ig = Aydin / 3.14159;                          // güneşi gören beyaz yüzeyin parlaklığı
float onden = saturate(dot(rd, Gun)), faz = 0.8 + 1.6 * pow(onden, 6);         // güneşe bakarken tanecikler parlar
[loop] for (int i = 0; i < N; i++)
{
    if (t >= t1 || T < 0.015) break;
    float ara = (t1 - t) / float(N - i);
    float3 p = ro + rd * (t + sa * min(max(ara, 45.0), t1 - t));              // adımın içinde rastgele yer: katman izi kalmaz
    float h = p.z - Yari.w, d = b.ic(p.xy);
    if (d < -pay) { t += max(-d - pay, 60.0); continue; }
    float adim0 = max(ara, 45.0), ext = 0; float3 r = 0; float isik = 0;
    if (Toz.x > 0 && h < Toz.y * 1.3)
    {
        float y = b.tozu(p, h, d, 60);
        if (y > 0.01)
        {
            float3 s = p + Gun * 170.0;
            float golge = exp(-1.9 * b.tozu(s, s.z - Yari.w, b.ic(s.xy), 90)), e = Toz.x * y;
            r += e * TozRenk.rgb * (Ig * faz * golge * 0.85 + Gok * lerp(0.45, 1.0, saturate(h / Toz.y))); ext += e;
        }
    }
    if (Yagis.x > 0 && h < Bulut.x + 150)
    {
        // Damla düşerken rüzgârla sürüklenir: perde eğik iner.
        float2 kay = clamp(b.ruz * (Bulut.x - h) / Yagis.z, -900, 900), s = p.xy - kay - b.ruz * b.zaman;
        float tel = b.g(float3(s, 700), 4200, adim0) * 0.55 + b.g(float3(s, 90 + h * 0.05), 1300, adim0) * 0.6;
        float e = Yagis.x * (0.05 + 2.1 * pow(smoothstep(0.22, 0.95, tel), 1.6)) * smoothstep(-0.1 * kenar, 0.7 * kenar + 200, d) * smoothstep(-0.05, 0.12, (Bulut.x + 150 - h) / max(Bulut.x, 1));
        r += e * lerp(0.42, 0.88, Yagis.y) * (Ig * 0.05 + Gok * lerp(0.85, 0.45, saturate(h / max(Bulut.x, 1)))); ext += e;
    }
    if (Sis.x > 0 && h < Sis.y * 1.6)
    {
        float e = Sis.x * (1 - smoothstep(-0.35, 0.35, h / Sis.y - 1 + (b.g(float3(p.xy - b.ruz * b.zaman, h), 2600, adim0) - 0.5) * 1.1)) * smoothstep(-0.1 * kenar, 0.6 * kenar + 150, d);
        r += e * 0.92 * (Ig * faz * 0.34 * exp(-Sis.x * max(Sis.y - h, 0) * 0.6) + Gok * 0.9); ext += e;
    }
    float c = h - Bulut.x;
    if (Bulut.z > 0 && c > -260 && c < Bulut.y * 1.25)
    {
        float3 q = float3(p.xy - b.ruz * b.zaman, c - b.zaman * 0.8);
        float n1 = b.g(q, 9000, adim0), n2 = b.g(q + 900, 2900, adim0), n3 = b.g(q + 400, 950, adim0), oran = c / Bulut.y;
        float govde = smoothstep(-0.45 * kenar - 200, 0.5 * kenar + 500, d + (n2 - 0.5) * 900) * smoothstep(-170, 130, c + (n3 - 0.5) * 260) * (1 - smoothstep(0.45, 1.05, oran + (n1 - 0.5) * 0.7));
        float y = saturate((govde * lerp(0.8, 1.0, Bulut.z) - (1 - 0.46 * n1 - 0.34 * n2 - 0.20 * n3) * 0.78) / 0.22), e = 0.011 * y;
        if (e > 0)
        {
            float ay = saturate(oran);
            float acik = pow(ay, 1.3) * saturate(0.45 + 1.1 * (n3 - 0.3) + 0.5 * (n2 - 0.5));
            r += e * 0.95 * (Ig * faz * 0.9 * acik + Gok * lerp(lerp(0.55, 0.22, Bulut.w), 1.0, ay)); ext += e;
            isik = e * exp(-length(p - Simsek.xyz) / 900.0) * Simsek.w;
        }
    }
    ext *= Guc; r *= Guc; isik *= Guc;
    float adim = ext > 1e-6 ? clamp(0.5 / ext, 45.0, max(ara * 1.4, 45.0)) : max(ara, 60.0);
    adim = min(adim, t1 - t + 1.0);
    if (ext > 1e-7)
    {
        float s = T * (1 - exp(-ext * adim));
        renk += s * r / ext; parla += s * isik / ext; yer += s * t; top_ += s;
        T *= exp(-ext * adim);
    }
    t += adim;
}
if (top_ < 1e-3) return 0;
// Aradaki pus bölgenin rengini ufkun rengine çeker.
Renk = lerp(Ufuk, renk / top_, exp(-Pus * yer / top_)) + parla / top_ * float3(0.72, 0.80, 1.0) * Goz;
return top_;
"""


def kur():
    m, g = malzeme("/Game/Materials/M_HavaBolgesi", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True, disable_depth_test=True, apply_cloud_fogging=False, use_translucency_vertex_fog=False,
                   shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    orta = g.node("ObjectPositionWS")
    girdi = {"Px": g.node("Subtract", {"A": g.node("WorldPosition"), "B": orta}), "C": g.node("Subtract", {"A": g.node("CameraPositionWS"), "B": orta}), "SD": g.node("SceneDepth"), "Zaman": g.node("Time"),
             "Gunes": g.node("SkyAtmosphereLightDirection"), "Aydin": g.node("SkyAtmosphereLightIlluminance"), "Goz": g.node("EyeAdaptationInverse"),
             "Gok": g.node("SkyLightEnvMapSample", {"Direction": g.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0)), "Roughness": g.node("Constant", r=1.0)}),
             "Ufuk": g.node("SkyLightEnvMapSample", {"Direction": g.code("float3 d = P - C; return normalize(float3(d.xy, max(d.z, 0.0) + 0.06 * length(d.xy)));", 3, P=g.node("WorldPosition"), C=g.node("CameraPositionWS")), "Roughness": g.node("Constant", r=0.35)}),
             "Gurultu": g.node("TextureObjectParameter", parameter_name="Gurultu", texture=unreal.load_asset("/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseShape128"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)}
    for ad, deger in {"K0": (0, 0, 0, 0), "K1": (0, 0, 0, 0), "K2": (0, 0, 0, 0), "K3": (0, 0, 0, 0),
                      "Bicim": (0, 5000, 1500, 800),       # köşe sayısı (0 daire), yarıçap, geçiş, dışa taşma
                      "Yari": (6000, 6000, 1500, -1200),   # kutunun yarısı; yerin yüksekliği
                      "Toz": (0, 1100, 0, 0),              # 1/m; tavan
                      "TozRenk": (0.56, 0.42, 0.27, 1),
                      "Yagis": (0, 0, 7, 0),               # 1/m; kar payı; düşme hızı m/s
                      "Sis": (0, 200, 0, 0),               # 1/m; tavan
                      "Bulut": (1500, 2500, 0, 0),         # taban, kalınlık, örtü, koyuluk
                      "Ruzgar": (0, 0, 0, 0), "Simsek": (0, 0, 0, 0)}.items():
        girdi[ad] = (g.vector(ad, deger), "RGBA")
    girdi["Guc"], girdi["Pus"] = g.scalar("Guc", 1), g.scalar("Pus", 0.0001)
    ana = g.code(KOD, 1, **girdi)
    cikis = []
    for ad in ("Renk",):
        c = unreal.CustomOutput()
        c.set_editor_property("output_name", ad)
        c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        cikis.append(c)
    ana.set_editor_property("additional_outputs", cikis)
    # Yalnızca arka yüz: kamera kutunun içindeyken de dışındayken de her pikselde bir kez.
    g.out(g.code("return S < 0 ? A : 0;", 1, S=g.node("TwoSidedSign"), A=ana), P.MP_OPACITY)
    g.out(ana, P.MP_EMISSIVE_COLOR, "Renk")
    bitir(m, g)
    unreal.log("ZEMIN hava bölgesi malzemesi kuruldu")


kur()
