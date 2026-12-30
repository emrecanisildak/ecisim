# arac_uret.py'nin araçlarını Unreal'a alır, ortak malzemelerini kurar (ecisim.ps1 trafik). Çıktı: /Game/Trafik
# Köşe verisi ve sınıflar arac_uret.py'dekilerle aynıdır. Örnek verisi: 0 plaka ili + renk tohumu (TRPlates.h), 1 ışık (0 kapalı,
# 1 açık, 2 fren), 2 sürücü var, 3 tekerleğin dönme açısı (rad).
import glob
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from aktarim import GECE, HAVA, bitir, dokular, malzeme, modeller, olcu, uv, uzakta
from aktarim import ornek as malzeme_ornegi
from malzemeler import P, library

KLASOR = "/Game/Trafik"
PLAKA = "/Game/AISim/Assets/civil/T_CivilPlates"
kaynak = os.path.join(malzemeler.project, "Saved", "Uretilen", "Arac").replace("\\", "/")
YAKIN_CAM = (4500, 6000)  # cm; bu aralıkta saydam cam yerini koyu, örtülü cama bırakır (TRTraffic.cpp kCamUzaklik)

# Aracın üstündeki toz, 0-1. Çatı ve kaputta öbek öbek film, etekte ve arkada yoğun, yanlarda ince akıntı; araçtan araca değişir.
# Oranlar görsel seçimdir.
TOZ = """
struct F
{
    float h(float3 p) { p = frac(p * 0.1031); p += dot(p, p.zyx + 31.32); return frac((p.x + p.y) * p.z); }
    float n(float3 x)
    {
        float3 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
        return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), f.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y),
                    lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y), f.z);
    }
} f;
float S = frac(V), pis = lerp(0.22, 1.0, pow(frac(S * 17.0), 1.4));
float3 q = L * 0.01 + 20.0 + S * 37.0;
float ust = saturate((NZ - 0.35) / 0.5), iri = f.n(q * 1.3) * 0.6 + f.n(q * 3.9) * 0.4;
float cati = ust * (0.10 + 0.36 * smoothstep(0.30, 0.75, iri));
float etek = pow(saturate((78.0 - L.z) / 62.0), 1.3) * (0.45 + 0.6 * iri);
float arka = saturate((-L.x - 130.0) / 90.0) * (1.0 - ust) * 0.30 * iri;
float iz = (1.0 - ust) * 0.13 * smoothstep(0.50, 0.85, f.n(float3(q.x * 7.0 + q.y * 7.0, q.z * 0.7, 3.0)));
return saturate((cati + 0.85 * etek + arka + iz) * pis * 1.3 * Kir * (1.0 - 0.6 * saturate(Islak)));
"""
# Boyanın metal pulu, 0-1; RENK'teki tabloyla aynı sıra.
PUL = """
static const float A[24] = { 0, 0.3, 1, 1, 1, 1, 0, 1, 0, 1, 0, 1, 0, 1, 1, 0.6, 0.6, 1, 0, 1, 1, 1, 0, 1 };
static const float T[24] = { 0.180, 0.225, 0.320, 0.395, 0.470, 0.525, 0.585, 0.615, 0.675, 0.710, 0.725, 0.735,
    0.745, 0.795, 0.845, 0.870, 0.880, 0.900, 0.910, 0.935, 0.955, 0.970, 0.990, 1.01 };
if ((int)floor(U1.x) != 0) return 0.0;
float S = frac(V);
int i = 0;
[loop] for (int k = 0; k < 23; k++) { if (S > T[k]) i = k + 1; }
return A[i];
"""
RENK = """
int c = (int)floor(U1.x);
float rm = 1.0 - U1.y;
float r = frac(rm), S = frac(V);
float3 o = pow(max(C, 0.0), 2.2);
if (c == 0)
{
    // rgb = boya, a = metalik pul. Yarısından çoğu beyaz, gri ve siyah
    static const float4 K[24] = { float4(0.68,0.68,0.665,0), float4(0.62,0.61,0.57,0.3), float4(0.42,0.43,0.44,1), float4(0.25,0.26,0.27,1),
        float4(0.115,0.12,0.125,1), float4(0.045,0.048,0.052,1), float4(0.010,0.010,0.011,0), float4(0.012,0.013,0.018,1),
        float4(0.42,0.010,0.012,0), float4(0.20,0.008,0.012,1), float4(0.40,0.045,0.010,0), float4(0.50,0.13,0.012,1),
        float4(0.56,0.33,0.030,0), float4(0.014,0.027,0.075,1), float4(0.026,0.080,0.235,1), float4(0.10,0.24,0.42,0.6),
        float4(0.030,0.20,0.24,0.6), float4(0.012,0.055,0.032,1), float4(0.11,0.16,0.085,0), float4(0.36,0.29,0.19,1),
        float4(0.17,0.105,0.060,1), float4(0.070,0.038,0.024,1), float4(0.46,0.42,0.33,0), float4(0.10,0.030,0.080,1) };
    static const float T[24] = { 0.180, 0.225, 0.320, 0.395, 0.470, 0.525, 0.585, 0.615, 0.675, 0.710, 0.725, 0.735,
        0.745, 0.795, 0.845, 0.870, 0.880, 0.900, 0.910, 0.935, 0.955, 0.970, 0.990, 1.01 };
    int i = 0;
    [loop] for (int k = 0; k < 23; k++) { if (S > T[k]) i = k + 1; }
    float solma = saturate(frac(S * 71.0) * 2.4 - 1.7);
    o = lerp(K[i].rgb, dot(K[i].rgb, float3(0.3, 0.59, 0.11)).xxx * 1.15 + 0.02, solma * 0.3) * (0.92 + 0.16 * frac(S * 37.0));
    o *= lerp(1.0, lerp(0.9, 1.45, NoV * NoV), K[i].a * (1.0 - 0.5 * solma));  // metal pul karşıdan parlak; parlamanın kendisini cila katmanının altındaki metal verir
    r = lerp(0.55, 0.40, K[i].a) + 0.12 * solma;
}
else if (c == 2) { o = Lastik * 0.55; r = 0.82; }
else if (c == 3) { o = Plaka; r = 0.42; }
if (c != 10)
{
    float toz = Toz * (c == 3 ? 0.4 : c == 9 ? 0.45 : 1.0);
    // Uzaktan camın ardındaki koltuk ve döşeme koyu gri seçilir; düz siyah cam oyuncak gösterir.
    if (c == 9) o += float3(0.020, 0.021, 0.022) * (0.5 + frac(S * 29.0));
    o = lerp(o, float3(0.27, 0.235, 0.19), toz * 0.72);
    r = lerp(r, 0.80, toz);
}
float yatay = saturate((NZ - 0.55) / 0.3), kar = saturate(Kar) * lerp(0.05, 1.0, yatay) * (c == 9 ? 0.4 : 1.0);
r = lerp(r, lerp(r * 0.7, 0.07, yatay), saturate(Islak) * 0.8);
o = lerp(o * lerp(1.0, 0.82, saturate(Islak)), float3(0.84, 0.86, 0.90), kar);
return float4(o, lerp(r, 0.85, kar));
"""
PLAKA_KODU = """
// 2048'lik plaka atlası: solda 3 sütun x 16 harf-rakam (352x128), sağda 6 sütun x 16 il kodu (160x128)
float S = frac(V);
float il = V >= 1.0 ? clamp(floor(V), 1.0, 81.0) - 1.0 : 41.0;
float k = floor(frac(S * 91.7) * 48.0);
float2 u = clamp(UV, 0.004, 0.996);
bool sol = u.x < 0.3125;
float2 o = sol ? float2(1056.0 + fmod(il, 6.0) * 160.0, floor(il / 6.0) * 128.0) : float2(fmod(k, 3.0) * 352.0, floor(k / 3.0) * 128.0);
float2 q = sol ? float2(u.x * 512.0, u.y * 128.0) : float2(u.x * 512.0 - 160.0, u.y * 128.0);
float2 g = float2(512.0, 128.0) / 2048.0;
return Texture2DSampleGrad(PT, PTSampler, (o + clamp(q, 0.5, float2(sol ? 159.5 : 351.5, 127.5))) / 2048.0, ddx(UV) * g, ddy(UV) * g).rgb;
"""
ISIK = """
int c = (int)floor(U1.x);
float n = saturate(Gece), acik = step(0.5, I), fren = step(1.5, I);
if (c == 4) return lerp(float3(0.92, 0.96, 1.0) * Var * 2600.0, float3(1.0, 0.95, 0.86) * max(acik, Var) * 90.0, n);  // gece asıl far
if (c == 9 && C.g > 0.2) return float3(1.0, 0.95, 0.86) * acik * n * 24.0;  // uzaktan çizilen far camı
if (c == 5) return float3(1.0, 0.95, 0.86) * max(acik, Var * n) * n * 140.0;
if (c == 6) return float3(1.0, 0.03, 0.02) * (max(acik, Var * n) * n * 6.0 + fren * lerp(3000.0, 18.0, n));
if (c == 7) return float3(1.0, 0.03, 0.02) * fren * lerp(3500.0, 20.0, n);
return R.rgb * float3(1.0, 0.84, 0.62) * n * Uzak * 0.5 * (0.3 + 0.7 * saturate(NZ));  // sokak lambasının gövdeye düşen ışığı
"""


def doku(ad, tur): return dokular([(f"{kaynak}/{ad}.png", f"{KLASOR}/T_{ad}", tur)])[0]
def ornek(g, sira, yoksa): return g.node("PerInstanceCustomData", data_index=sira, const_default_value=yoksa)


def toz(g, tohum, yerel, normal): return g.code(TOZ, 1, V=tohum, L=yerel, NZ=g.code("return N.z;", 1, N=normal), Kir=g.scalar("Kir", 0.8), Islak=olcu(g, HAVA, "Wet"))


def yuzey(ad, tur):
    """tur: govde, teker (döner), surucu (yalnızca trafikte), cam (uzaktan görünen)."""
    m, g = malzeme(f"{KLASOR}/{ad}", used_with_instanced_static_meshes=True, used_with_nanite=True,
                   shading_model=unreal.MaterialShadingModel.MSM_CLEAR_COAT if tur == "govde" else unreal.MaterialShadingModel.MSM_DEFAULT_LIT, use_material_attributes=False)
    if tur == "govde": g.attributes = {}  # cilanın girişleri yalnızca özellik düğümünde açıktır (malzemeler.py ATTRIBUTES)
    kose, u1, yerel, normal = g.node("VertexColor"), uv(g, 1), g.node("LocalPosition"), g.node("VertexNormalWS")
    tohum = ornek(g, 0, 0.6)
    bos = g.code("return float3(0.03, 0.03, 0.03);", 3)
    lastik = (g.texture("Lastik", doku("tex_tyre_c", "renk"), "renk"), "RGB") if tur == "teker" else bos
    plaka = g.code(PLAKA_KODU, 3, UV=uv(g, 0), V=tohum, PT=g.node("TextureObjectParameter", parameter_name="Plaka", texture=unreal.load_asset(PLAKA))) if tur == "govde" else bos
    bakis = g.code("return saturate(dot(N, C));", 1, N=normal, C=g.node("CameraVectorWS"))
    kir = toz(g, tohum, yerel, normal)
    renk = g.code(RENK, 4, C=(kose, ""), U1=u1, V=tohum, L=yerel, NoV=bakis, Lastik=lastik, Plaka=plaka, Toz=kir,
                  NZ=g.code("return N.z;", 1, N=normal), Islak=olcu(g, HAVA, "Wet"), Kar=olcu(g, HAVA, "Snowy"))
    g.out(g.code("return R.rgb;", 3, R=renk), P.MP_BASE_COLOR)
    g.out(g.code("return R.a;", 1, R=renk), P.MP_ROUGHNESS)
    pul = g.code(PUL, 1, U1=u1, V=tohum) if tur == "govde" else g.scalar("Pul", 0)
    g.out(g.code("int c = (int)floor(U1.x); return (c >= 9 ? 0.0 : c == 0 ? 0.62 * Pul : saturate(floor(1.0 - U1.y) / 15.0)) * (1.0 - Toz);", 1, U1=u1, Pul=pul, Toz=kir), P.MP_METALLIC)
    # Cam iki yüzünden de yansıtır: dik bakışta %8.
    g.out(g.code("int c = (int)floor(U1.x); return c == 9 ? 1.0 : (c == 2 ? 0.3 : 0.5);", 1, U1=u1), P.MP_SPECULAR)
    if tur == "govde":
        g.out(g.code("return (int)floor(U1.x) == 0 ? (1.0 - Toz) * (1.0 - saturate(Kar)) : 0.0;", 1, U1=u1, Toz=kir, Kar=olcu(g, HAVA, "Snowy")), "ClearCoat")
        g.out(g.code("float S = frac(V); return saturate(0.03 + 0.05 * frac(S * 53.0) + 0.16 * saturate(frac(S * 71.0) * 2.4 - 1.7) + 0.45 * Toz);", 1, V=tohum, Toz=kir), "ClearCoatRoughness")
    if tur in ("govde", "cam"):
        g.out(g.code(ISIK, 3, C=(kose, ""), U1=u1, I=ornek(g, 1, 0), Var=ornek(g, 2, 0), Gece=olcu(g, GECE, "Night"), Uzak=uzakta(g), R=renk, NZ=g.code("return N.z;", 1, N=normal)), P.MP_EMISSIVE_COLOR)
    if tur == "teker":
        # Teker kendi ekseninde (aracın yanı) döner; ışık da dönsün diye normal aynı açıyla çevrilir.
        aci, orta = ornek(g, 3, 0), uv(g, 2)
        kay = g.code("""float2 m = float2(U.x, 1.0 - U.y) * 100.0, d = L.xz - m;
float s = sin(A), c = cos(A);
return float3(d.x * c + d.y * s - d.x, 0.0, d.y * c - d.x * s - d.y);""", 3, U=orta, L=yerel, A=aci)
        dunya = g.node("Transform", {"": kay}, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                       transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.out(dunya, P.MP_WORLD_POSITION_OFFSET)
        g.out((g.texture("LastikNormal", doku("tex_tyre_n", "normal"), "normal")), P.MP_NORMAL, "RGB")
    if tur in ("surucu", "cam"):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        if tur == "surucu": maske = g.code("return V;", 1, V=ornek(g, 2, 0))
        else:
            maske = g.code("""float d = length(W - K);
float2 p = floor(SP.xy);
float n = frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));
return saturate((d - %d.0) / %d.0) > n * 0.98 + 0.01 ? 1.0 : 0.0;""" % (YAKIN_CAM[0], YAKIN_CAM[1] - YAKIN_CAM[0]), 1,
                           W=g.node("WorldPosition"), K=g.node("CameraPositionWS"), SP=g.node("ScreenPosition"))
            maske = g.code("return Yok > 0.5 ? 1.0 : M;", 1, M=maske, Yok=g.scalar("YakinCamYok", 0))
        g.out(maske, P.MP_OPACITY_MASK)
    return bitir(m, g)


def saydam_cam():
    m, g = malzeme(KLASOR + "/M_AracCam", used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT,
                   shading_model=unreal.MaterialShadingModel.MSM_THIN_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    kose, u1 = g.node("VertexColor"), uv(g, 1)
    kir = toz(g, ornek(g, 0, 0.6), g.node("LocalPosition"), g.node("VertexNormalWS"))
    g.out(g.code("return lerp(float3(0.02, 0.02, 0.02), float3(0.27, 0.235, 0.19), saturate(Toz * 4.0));", 3, Toz=kir), P.MP_BASE_COLOR)
    g.out(g.code("return R + 0.2 * Toz;", 1, R=g.scalar("Puruz", 0.04), Toz=kir), P.MP_ROUGHNESS)
    g.out(g.scalar("Yansima", 1.0), P.MP_SPECULAR)
    solma = g.code("return 1.0 - saturate((length(W - K) - %d.0) / %d.0);" % (YAKIN_CAM[0], YAKIN_CAM[1] - YAKIN_CAM[0]), 1, W=g.node("WorldPosition"), K=g.node("CameraPositionWS"))
    g.out(g.code("return (0.04 + 0.22 * Toz) * F;", 1, F=solma, Toz=kir), P.MP_OPACITY)
    g.node("ThinTranslucentMaterialOutput", {"TransmittanceColor": g.code("""float ortme = floor(1.0 - U1.y) / 15.0;
float3 c = pow(max(C, 0.0), 2.2), t = c / max(max(c.r, c.g), max(c.b, 1e-4));
return lerp(1.0, t * (1.0 - ortme * 0.85), F);""", 3, C=(kose, ""), U1=u1, F=solma)})
    return bitir(m, g)


def tabela():
    m, g = malzeme(KLASOR + "/M_AracTabela", used_with_instanced_static_meshes=True, used_with_nanite=True)
    t = g.texture("Resim", doku("taksi_M_Tabela_TAKSI", "renk"), "renk")
    g.out(t, P.MP_BASE_COLOR, "RGB")
    g.out(g.scalar("Puruz", 0.5), P.MP_ROUGHNESS)
    g.out(g.code("return T * Gece * Isik;", 3, T=(t, "RGB"), Gece=olcu(g, GECE, "Night"), Isik=g.scalar("Isik", 0)), P.MP_EMISSIVE_COLOR)
    return bitir(m, g)


def main():
    secilen = os.environ.get("ECISIM_ARAC", "").split()  # yalnızca bu araçlar; "malzeme": yalnızca malzemeler
    ana = [yuzey("M_Arac", "govde"), yuzey("M_AracTeker", "teker"), yuzey("M_AracSurucu", "surucu"), yuzey("M_AracCamUzak", "cam")]
    saydam, levha = saydam_cam(), tabela()
    adlar = [os.path.basename(f)[:-5] for f in sorted(glob.glob(kaynak + "/*.json"))]
    adlar = [a for a in adlar if not secilen or a in secilen]
    for nanite, ek in ((True, ""), (False, "_cam")): modeller([(f"{kaynak}/{a}{ek}.fbx", f"SM_{a}{ek}") for a in adlar], KLASOR, nanite)
    for a in adlar:
        with open(f"{kaynak}/{a}.json", encoding="utf-8") as f: bilgi = json.load(f)
        mesh, cam = (unreal.load_asset(f"{KLASOR}/SM_{a}{ek}") for ek in ("", "_cam"))
        yuva = {"govde": ana[0], "teker": ana[1], "surucu": ana[2], "cam_uzak": ana[3]}
        for i, s in enumerate(mesh.static_materials):
            ad = str(s.material_slot_name)
            mesh.set_material(i, yuva[ad] if ad in yuva else malzeme_ornegi(f"{KLASOR}/MI_{a}_{ad}", levha, {"Resim": doku(f"{a}_{ad}", "renk")}, {"Isik": 8.0 if ad.startswith("M_Tabela") else 0.0}))
        n = mesh.get_editor_property("nanite_settings")
        n.enabled = True
        n.set_editor_property("fallback_percent_triangles", 0.02)
        mesh.set_editor_property("nanite_settings", n)
        for i in range(len(cam.static_materials)): cam.set_material(i, saydam)
        for x in (mesh, cam): library.save_asset(x.get_path_name().split(".")[0], only_if_is_dirty=False)
        k = mesh.get_bounding_box()
        unreal.log(f"AKTARILDI {a}: {k.max.x - k.min.x:.0f} x {k.max.y - k.min.y:.0f} x {k.max.z - k.min.z:.0f} cm, taban {k.min.z:.1f}, malzeme {[str(s.material_slot_name) for s in mesh.static_materials]}")
        if abs(k.max.x - k.min.x - bilgi["boy"] * 100) > 5: raise RuntimeError(f"{a}: boy tutmuyor")


main()
