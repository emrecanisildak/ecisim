# yaya_uret.py'nin kişilerini Unreal'a alır, malzemelerini kurar (ecisim.ps1 trafik). Çıktı: /Game/Trafik/Yaya
# Bileşen verisi (TRPeople.cpp): 0 klip (0 yürü, 1 bekle, 2 konuş, 3 telefon), 1 faz, 2 çevrim / sn, 3 kişi tohumu.
import glob
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from aktarim import GECE, HAVA, bitir, dokular, malzeme, modeller, olcu, ornek, uv, uzakta
from malzemeler import P, library

KLASOR = "/Game/Trafik/Yaya"
kaynak = os.path.join(malzemeler.project, "Saved", "Uretilen", "Yaya").replace("\\", "/")

# Köşenin üç kemiği iki kare arasında karıştırılır (yaya_uret.py KLIPLER). FBX aktarımı V'yi ve Y'yi çevirir.
KEMIK = """
static const int ILK[4] = {0, 32, 96, 192}, SAY[4] = {32, 64, 96, 64};
int c = clamp((int)(Klip + 0.5), 0, 3);
float f = frac(Zaman * Hiz + Faz) * SAY[c];
int a = min((int)f, SAY[c] - 1), b = (a + 1) % SAY[c];
float w0 = 1.0 - U2.y, w1 = U3.x;
int3 k = (int3)(float3(U1.x, 1.0 - U1.y, U2.x) + 0.5) * 3;
float3 w = float3(w0, w1, saturate(1.0 - w0 - w1));
float4 M[3];
for (int s = 0; s < 3; s++)
{
    M[s] = 0;
    for (int i = 0; i < 3; i++) M[s] += w[i] * lerp(Tex.Load(int3(k[i] + s, ILK[c] + a, 0)), Tex.Load(int3(k[i] + s, ILK[c] + b, 0)), frac(f));
}
"""
KONUM = KEMIK + """
float4 p = float4(L.x, -L.y, L.z, 100.0) * 0.01;
float3 q = float3(dot(M[0], p), dot(M[1], p), dot(M[2], p)) * 100.0;
q.y = -q.y;
if (1.0 - U3.y > 4.5 && c != 3) q = float3(0.0, 0.0, 100.0);  // telefon cepte
return q - L;
"""
YON = KEMIK + """
float3 p = float3(L.x, -L.y, L.z);
float3 q = float3(dot(M[0].xyz, p), dot(M[1].xyz, p), dot(M[2].xyz, p));
return normalize(float3(q.x, -q.y, q.z));
"""
RENK = """
int p = (int)(1.0 - U3.y + 0.5);
float3 c = T.rgb;
float y = dot(c, float3(0.3, 0.59, 0.11)), doy = 1.0 - min(c.r, min(c.g, c.b)) / max(max(c.r, max(c.g, c.b)), 1e-3);
if (p == 0)
{
    // Pardösü rengi: dokunun kırışığı kalır, rengi tohumla seçilir. Ten kırmızıya, kumaş yeşile yakındır
    static const float3 K[8] = { float3(0.018,0.018,0.020), float3(0.020,0.026,0.055), float3(0.20,0.16,0.055), float3(0.085,0.085,0.090),
        float3(0.085,0.050,0.032), float3(0.075,0.016,0.022), float3(0.028,0.045,0.032), float3(0.30,0.24,0.17) };
    float kumas = saturate((c.g / max(c.r, 1e-3) - 0.62) * 8.0) * step(0.02, y);
    c = lerp(c, K[(int)(frac(S * 7.31) * 7.99)] * clamp(y / 0.13, 0.2, 2.5), kumas * Boya);
    c *= lerp(1.0, 0.82 + 0.36 * frac(S * 13.7), kumas);
}
else if (Boya > 0.5 && (p == 2 || (p == 1 && doy < 0.32 && y > 0.18)))
{
    static const float3 O[8] = { float3(0.62,0.60,0.56), float3(0.030,0.030,0.034), float3(0.34,0.24,0.17), float3(0.045,0.065,0.14),
        float3(0.42,0.20,0.20), float3(0.16,0.20,0.17), float3(0.50,0.42,0.30), float3(0.22,0.055,0.075) };
    c = O[(int)(frac(S * 23.7) * 7.99)] * clamp(y / 0.62, 0.2, 1.3);
}
return lerp(c * lerp(1.0, p == 0 ? 0.7 : 0.9, saturate(Islak)), float3(0.82, 0.84, 0.88), saturate(Kar) * saturate((N.z - 0.55) / 0.3) * 0.7);
"""


def kisi_malzemesi(renk, normal, hareket):
    m, g = malzeme(KLASOR + "/M_Yaya", blend_mode=unreal.BlendMode.BLEND_MASKED, two_sided=True, tangent_space_normal=False, opacity_mask_clip_value=0.4)

    def veri(ad, sira, yoksa): return g.node("ScalarParameter", parameter_name=ad, default_value=yoksa, use_custom_primitive_data=True, primitive_data_index=sira)
    u1, u2, u3 = uv(g, 1), uv(g, 2), uv(g, 3)
    ortak = {"U1": u1, "U2": u2, "U3": u3, "Klip": veri("Klip", 0, 0), "Faz": veri("Faz", 1, 0), "Hiz": veri("Hiz", 2, 0.9), "Zaman": g.node("Time"),
             "Tex": g.node("TextureObjectParameter", parameter_name="Hareket", texture=hareket, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)}
    yerel = g.node("LocalPosition", included_offsets=unreal.PositionIncludedOffsets.EXCLUDE_OFFSETS)
    T, D = unreal.MaterialVectorCoordTransformSource, unreal.MaterialVectorCoordTransform

    def dunyaya(n): return g.node("Transform", {"": n}, transform_source_type=T.TRANSFORMSOURCE_LOCAL, transform_type=D.TRANSFORM_WORLD)
    def yon(dugum):
        ic = g.node("Transform", {"": g.node(dugum)}, transform_source_type=T.TRANSFORMSOURCE_WORLD, transform_type=D.TRANSFORM_LOCAL)
        return g.node("VertexInterpolator", {"": dunyaya(g.code(YON, 3, L=ic, **ortak))})
    g.out(dunyaya(g.code(KONUM, 3, L=yerel, **ortak)), P.MP_WORLD_POSITION_OFFSET)
    n = g.code("""float3 n = normalize(N), t = normalize(T - n * dot(T, n));
return normalize(t * D.x + cross(n, t) * -D.y + n * D.z) * Yon;""", 3, N=yon("VertexNormalWS"), T=yon("VertexTangentWS"), D=(g.texture("Normal", normal, "normal"), "RGB"), Yon=g.node("TwoSidedSign"))
    g.out(n, P.MP_NORMAL)
    t = g.texture("Renk", renk, "renk")
    renk = g.code(RENK, 3, T=(t, "RGB"), U3=u3, S=veri("Tohum", 3, 0.37), Boya=g.scalar("Boya", 0), N=n, Islak=olcu(g, HAVA, "Wet"), Kar=olcu(g, HAVA, "Snowy"))
    g.out(renk, P.MP_BASE_COLOR)
    g.out(g.code("return R * float3(1.0, 0.84, 0.62) * saturate(Gece) * Uzak * 0.5 * (0.35 + 0.65 * saturate(N.z));", 3, R=renk, N=n, Uzak=uzakta(g), Gece=olcu(g, GECE, "Night")), P.MP_EMISSIVE_COLOR)  # sokak lambası
    g.out(g.code("static const float R[6] = {0.85, 0.52, 0.55, 0.12, 0.6, 0.2}; return R[clamp((int)(1.0 - U3.y + 0.5), 0, 5)];", 1, U3=u3), P.MP_ROUGHNESS)
    g.out(g.scalar("Yansima", 0.35), P.MP_SPECULAR)
    g.out(t, P.MP_OPACITY_MASK, "A")
    return bitir(m, g)


def main():
    secilen = os.environ.get("ECISIM_YAYA", "").split()
    with open(os.path.join(malzemeler.project, "Data", "yayalar.json"), encoding="utf-8") as f: kisiler = json.load(f)["kisiler"]
    kisiler = [k for k in kisiler if not secilen or k["ad"] in secilen]
    isler = [(f"{kaynak}/{k['ad']}_{d}", f"{KLASOR}/T_{k['ad']}_{d.split('.')[0]}", tur) for k in kisiler for d, tur in (("renk.png", "ortme"), ("normal.png", "normal"), ("hareket.exr", "veri"))]
    d = dokular(isler, True)
    ana = kisi_malzemesi(*d[:3])
    m = modeller([(f"{kaynak}/{k['ad']}_{a}.fbx", f"SM_{k['ad']}_{a}") for k in kisiler for a in range(3)], KLASOR, False)
    for i, k in enumerate(kisiler):
        mi = ornek(f"{KLASOR}/MI_{k['ad']}", ana, dict(zip(("Renk", "Normal", "Hareket"), d[i * 3:i * 3 + 3])), {"Boya": k.get("boya", 0)})
        for x in m[i * 3:i * 3 + 3]:
            for s in range(len(x.static_materials)): x.set_material(s, mi)
            library.save_asset(x.get_path_name().split(".")[0], only_if_is_dirty=False)
        b = m[i * 3].get_bounding_box()
        unreal.log(f"AKTARILDI {k['ad']}: {b.max.z - b.min.z:.0f} cm, taban {b.min.z:.1f}, hareket {d[i * 3 + 2].blueprint_get_size_x()} x {d[i * 3 + 2].blueprint_get_size_y()}, yuva {len(m[i * 3].static_materials)}")


main()
