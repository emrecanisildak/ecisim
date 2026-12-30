# bina_uret.py'nin binalarını Unreal'a alır, ortak malzemelerini kurar (ecisim.ps1 bina). Çıktı: /Game/Bina
# Köşe verisi ve sınıflar bina_uret.py'dekilerle aynıdır. Örnek verisi (TRBuildings.cpp): 0 bina tohumu.
import glob
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from aktarim import GECE, HAVA, bitir, dizi, malzeme, modeller, olcu, uv
from malzemeler import P, library

KLASOR = "/Game/Bina"
kaynak = os.path.join(malzemeler.project, "Saved", "Uretilen", "Bina").replace("\\", "/")

RENK = """
int s = (int)floor(1.0 - U2.y + 0.001);
float3 c = pow(max(C, 0.0), 2.2) * (U1.x > 0.5 ? T : 1.0);
if (s == 5)
{
    // Aynı model yan yana gelince ayrı bina gibi dursun: sıva boyası binadan binaya değişir
    static const float3 K[12] = { float3(1,1,1), float3(1,1,1), float3(1.02,0.93,0.76), float3(0.96,0.80,0.66), float3(0.86,0.90,0.94), float3(1.0,0.88,0.62),
        float3(0.80,0.87,0.78), float3(0.93,0.78,0.72), float3(0.78,0.78,0.76), float3(1.04,1.0,0.90), float3(0.88,0.80,0.70), float3(0.74,0.82,0.86) };
    c *= K[(int)(frac(S * 5.77) * 11.99)] * (0.88 + 0.2 * frac(S * 31.3));
}
if (s == 1) c = float3(0.012, 0.015, 0.017);
else if (s == 2) c *= 0.5;
else if (s == 4) c = float3(0.20, 0.25, 0.26);
else
{
    // yağmur izi ve toz: yukarıdan süzülen çizgiler, yere yakın kir
    float iz = frac(sin(floor(dot(L.xy, float2(0.043, 0.037))) * 12.9898 + S * 7.0) * 43758.5453);
    float kir = saturate(1.0 - L.z / 120.0) * 0.35 + saturate(iz - 0.72) * 0.35 * (1.0 - abs(N.z));
    c = lerp(c, c * float3(0.62, 0.57, 0.50), saturate(kir) * step(0.0, L.z + 5.0));
}
if (s != 1) c = lerp(dot(c, float3(0.3, 0.59, 0.11)).xxx, c, 0.72) * 1.12;  // güneşte solmuş boya ve kiremit
float yatay = saturate((N.z - 0.55) / 0.3);
return lerp(c * lerp(1.0, 0.75, saturate(Islak) * (s == 1 ? 0.0 : 1.0)), float3(0.84, 0.86, 0.90), saturate(Kar) * yatay);
"""
PURUZ = """
int s = (int)floor(1.0 - U2.y + 0.001);
float r = U2.x > 0.5 ? O.g : frac(-U2.x);
r = s == 1 || s == 2 ? 0.05 : (s == 4 ? 0.12 : max(r, 0.2));
float yatay = saturate((N.z - 0.55) / 0.3);
return lerp(lerp(r, lerp(r * 0.75, 0.08, yatay), saturate(Islak) * 0.8), 0.85, saturate(Kar) * yatay);
"""
ISIK = """
float y = 1.0 - U2.y + 0.001;
int s = (int)floor(y);
float n = saturate(Gece);
if (s == 3) return C * 25.0 * n;
if (s != 1 && s != 2) return 0;
// her pencerenin kendi sayısı var; akşam üçte biri yanar, tonu ve parlaklığı ayrıdır
float r = frac(frac(y) * 1.11 * 17.3 + S * 41.7);
float yanan = step(r, 0.34) * smoothstep(0.35, 0.8, n);
if (yanan <= 0.0) return 0;
float3 ton = lerp(float3(1.0, 0.60, 0.28), float3(0.85, 0.92, 1.0), step(0.86, frac(r * 57.0)));
ton = lerp(ton, float3(1.0, 0.78, 0.52), step(0.45, frac(r * 57.0)) * step(frac(r * 57.0), 0.86));
// perde: kiminde kapalı tül, kiminde yana çekilmiş kalın kumaş, kiminde çıplak oda (tavanı aydınlık)
float3 dn = normalize(cross(ddx(L), ddy(L)) + 1e-6);
float t = L.x * dn.y - L.y * dn.x, fw = fwidth(t), tur = frac(r * 91.3);
float kat = 0.5 + 0.5 * sin(t * 0.42 + 1.6 * sin(t * 0.093 + r * 40.0)) * saturate(1.0 - fw * 0.15);
float oda = 0.62 + 0.38 * sin(L.z * 0.0209 + r * 30.0);
float acik = smoothstep(-0.25, 0.25, sin(t * 0.031 + r * 60.0));
float perde = tur < 0.45 ? 0.62 + 0.38 * kat : (tur < 0.75 ? lerp(0.30 + 0.25 * kat, oda, acik) : oda);
return ton * yanan * perde * (0.25 + 0.65 * frac(r * 23.0)) * (s == 1 ? 1.1 : 4.0 * (0.12 + T));
"""


def bina_malzemesi(r, n, o):
    m, g = malzeme(KLASOR + "/M_Bina", used_with_instanced_static_meshes=True, used_with_nanite=True)
    kose, u0, u1, u2, yerel = (g.node("VertexColor"), ""), uv(g, 0), uv(g, 1), uv(g, 2), g.node("LocalPosition")
    normal, tohum = g.node("VertexNormalWS"), g.node("PerInstanceCustomData", data_index=0, const_default_value=0.37)
    islak, kar, gece = olcu(g, HAVA, "Wet"), olcu(g, HAVA, "Snowy"), olcu(g, GECE, "Night")
    S = unreal.MaterialSamplerType

    def ornekle(ad, d, tur, sira):
        k = g.code("return float3(U, max(floor(X + 0.5) - 1.0, 0.0));", 3, U=u0, X=sira)
        return g.node("TextureSampleParameter2DArray", {"UVs": k}, parameter_name=ad, texture=d, sampler_type=tur)
    t = (ornekle("Renk", r, S.SAMPLERTYPE_COLOR, g.code("return U.x;", 1, U=u1)), "RGB")
    nt = (ornekle("Normal", n, S.SAMPLERTYPE_NORMAL, g.code("return 1.0 - U.y;", 1, U=u1)), "RGB")
    ot = (ornekle("Orm", o, S.SAMPLERTYPE_MASKS, g.code("return U.x;", 1, U=u2)), "RGB")
    g.out(g.code(RENK, 3, C=kose, T=t, U1=u1, U2=u2, S=tohum, L=yerel, N=normal, Islak=islak, Kar=kar), P.MP_BASE_COLOR)
    g.out(g.code(PURUZ, 1, O=ot, U2=u2, N=normal, Islak=islak, Kar=kar), P.MP_ROUGHNESS)
    g.out(g.code("int s = (int)floor(1.0 - U2.y + 0.001); return s == 1 || s == 2 || s == 4 ? 0.0 : (U2.x > 0.5 ? O.b : saturate((floor(-U2.x) - 1.0) / 15.0));", 1, O=ot, U2=u2), P.MP_METALLIC)
    g.out(g.code("int s = (int)floor(1.0 - U2.y + 0.001); return s == 1 || s == 2 || s == 4 ? 0.6 : 0.4;", 1, U2=u2), P.MP_SPECULAR)
    g.out(g.code("int s = (int)floor(1.0 - U2.y + 0.001); return U1.y < 0.5 && s != 2 ? N : float3(0, 0, 1);", 3, N=nt, U1=u1, U2=u2), P.MP_NORMAL)
    g.out(g.code("return U2.x > 0.5 ? O.r : 1.0;", 1, O=ot, U2=u2), P.MP_AMBIENT_OCCLUSION)
    g.out(g.code(ISIK, 3, C=g.code("return pow(max(C, 0.0), 2.2);", 3, C=kose), U2=u2, S=tohum, L=yerel, Gece=gece, T=t), P.MP_EMISSIVE_COLOR)
    return bitir(m, g)


def main():
    secilen = os.environ.get("ECISIM_BINA", "").split()  # yalnızca bu binalar; "malzeme": yalnızca malzeme
    diziler = []
    for t in ("renk", "normal", "orm"):
        yol = f"{KLASOR}/TA_Bina_{t}"
        hazir = secilen and not os.environ.get("ECISIM_BINA_DIZI") and library.does_asset_exist(yol)
        diziler.append(unreal.load_asset(yol) if hazir else dizi(yol, sorted(glob.glob(f"{kaynak}/dizi_{t}_*.png")), t))
    m = bina_malzemesi(*diziler)
    adlar = [os.path.basename(f)[:-4] for f in sorted(glob.glob(kaynak + "/*.fbx"))]
    adlar = [a for a in adlar if not secilen or a in secilen]
    for a, x in zip(adlar, modeller([(f"{kaynak}/{a}.fbx", f"SM_{a}") for a in adlar], KLASOR, True)):
        with open(f"{kaynak}/{a}.json", encoding="utf-8") as f: bilgi = json.load(f)
        for i in range(len(x.static_materials)): x.set_material(i, m)
        library.save_asset(x.get_path_name().split(".")[0], only_if_is_dirty=False)
        k = x.get_bounding_box()
        unreal.log(f"AKTARILDI {a}: {k.max.x - k.min.x:.0f} x {k.max.y - k.min.y:.0f} x {k.max.z:.0f} cm, yuva {len(x.static_materials)}")
        if abs(k.max.z - bilgi["tepe"] * 100) > 10: raise RuntimeError(f"{a}: boy tutmuyor")


main()
