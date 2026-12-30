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
        float4(0.60,0.36,0.020,0), float4(0.012,0.028,0.095,1), float4(0.020,0.085,0.33,1), float4(0.10,0.24,0.42,0.6),
        float4(0.030,0.20,0.24,0.6), float4(0.012,0.055,0.032,1), float4(0.11,0.16,0.085,0), float4(0.36,0.29,0.19,1),
        float4(0.17,0.105,0.060,1), float4(0.070,0.038,0.024,1), float4(0.46,0.42,0.33,0), float4(0.10,0.030,0.080,1) };
    static const float T[24] = { 0.180, 0.225, 0.320, 0.395, 0.470, 0.525, 0.585, 0.615, 0.675, 0.710, 0.725, 0.735,
        0.745, 0.795, 0.845, 0.870, 0.880, 0.900, 0.910, 0.935, 0.955, 0.970, 0.990, 1.01 };
    int i = 0;
    [loop] for (int k = 0; k < 23; k++) { if (S > T[k]) i = k + 1; }
    float solma = saturate(frac(S * 71.0) * 2.4 - 1.7);
    o = lerp(K[i].rgb, dot(K[i].rgb, float3(0.3, 0.59, 0.11)).xxx * 1.15 + 0.02, solma * 0.3) * (0.92 + 0.16 * frac(S * 37.0));
    o *= lerp(1.0, lerp(0.6, 1.35, NoV * NoV), K[i].a * (1.0 - 0.5 * solma));  // metalik boya karşıdan parlak, sıyırarak koyu
    r = 0.09 + 0.05 * frac(S * 53.0) + 0.14 * solma;
}
else if (c == 2) { o = Lastik * 0.55; r = 0.82; }
else if (c == 3) { o = Plaka; r = 0.42; }
if (c != 9 && c != 10)
{
    // yol tozu: eteklerde çok, yukarıda az; araçtan araca değişir
    float n = 0.5 + 0.5 * sin(L.x * 0.09 + S * 40.0) * sin(L.x * 0.23 + L.z * 0.17 + L.y * 0.05);
    float toz = saturate((0.10 + 0.8 * saturate((62.0 - L.z) / 45.0) * (0.55 + 0.45 * n)) * lerp(0.2, 1.0, frac(S * 17.0)) * Kir);
    if (c == 3) toz *= 0.4;
    o = lerp(o, float3(0.20, 0.175, 0.145), toz * 0.5);
    r = lerp(r, 0.78, toz);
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


def yuzey(ad, tur):
    """tur: govde, teker (döner), surucu (yalnızca trafikte), cam (uzaktan görünen)."""
    m, g = malzeme(f"{KLASOR}/{ad}", used_with_instanced_static_meshes=True, used_with_nanite=True)
    kose, u1, yerel, normal = g.node("VertexColor"), uv(g, 1), g.node("LocalPosition"), g.node("VertexNormalWS")
    tohum = ornek(g, 0, 0.6)
    bos = g.code("return float3(0.03, 0.03, 0.03);", 3)
    lastik = (g.texture("Lastik", doku("tex_tyre_c", "renk"), "renk"), "RGB") if tur == "teker" else bos
    plaka = g.code(PLAKA_KODU, 3, UV=uv(g, 0), V=tohum, PT=g.node("TextureObjectParameter", parameter_name="Plaka", texture=unreal.load_asset(PLAKA))) if tur == "govde" else bos
    bakis = g.code("return saturate(dot(N, C));", 1, N=normal, C=g.node("CameraVectorWS"))
    renk = g.code(RENK, 4, C=(kose, ""), U1=u1, V=tohum, L=yerel, NoV=bakis, Lastik=lastik, Plaka=plaka, Kir=g.scalar("Kir", 0.8),
                  NZ=g.code("return N.z;", 1, N=normal), Islak=olcu(g, HAVA, "Wet"), Kar=olcu(g, HAVA, "Snowy"))
    g.out(g.code("return R.rgb;", 3, R=renk), P.MP_BASE_COLOR)
    g.out(g.code("return R.a;", 1, R=renk), P.MP_ROUGHNESS)
    g.out(g.code("int c = (int)floor(U1.x); return c >= 9 || c == 0 ? 0.0 : saturate(floor(1.0 - U1.y) / 15.0);", 1, U1=u1), P.MP_METALLIC)
    g.out(g.code("int c = (int)floor(U1.x); return c == 0 || c == 9 ? 0.6 : (c == 2 ? 0.3 : 0.5);", 1, U1=u1), P.MP_SPECULAR)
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
    g.out(g.code("return float3(0.02, 0.02, 0.02);", 3), P.MP_BASE_COLOR)
    g.out(g.scalar("Puruz", 0.04), P.MP_ROUGHNESS)
    g.out(g.scalar("Yansima", 0.5), P.MP_SPECULAR)
    solma = g.code("return 1.0 - saturate((length(W - K) - %d.0) / %d.0);" % (YAKIN_CAM[0], YAKIN_CAM[1] - YAKIN_CAM[0]), 1, W=g.node("WorldPosition"), K=g.node("CameraPositionWS"))
    g.out(g.code("return 0.04 * F;", 1, F=solma), P.MP_OPACITY)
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
