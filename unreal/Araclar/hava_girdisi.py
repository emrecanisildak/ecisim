"""Zemin malzemesinin hava ve gece girdileri.

Hava: Ultra Dynamic Weather parametreleri (Wet, Snowy, Dusty 0..1). Islak zemin koyulaşır ve parlar, kar yatay yüzeyde
birikir, toz rengi kuma çeker. Gece: MPC_AISimNight "Night" (0 gündüz, 1 gece); C++ tarafı güneşin yüksekliğinden yazar.
"""
import unreal

MPC = "/Game/UltraDynamicSky/Materials/Weather/UltraDynamicWeather_Parameters"
NIGHT = "/Game/Materials/MPC_AISimNight"
OT = unreal.CustomMaterialOutputType

# kind -> (islak koyulasma, islak puruzluluk yatay, islak puruzluluk dikey, kar dikey payi, toz gucu)
KINDS = {
    "ground": (0.62, 0.30, 0.55, 0.15, 0.55),
    "road": (0.55, 0.06, 0.30, 0.10, 0.45),
    "building": (0.72, 0.12, 0.45, 0.05, 0.35),
    "foliage": (0.80, 0.45, 0.55, 0.40, 0.30),
}

CODE = """
float wet = saturate(Wet), sn = saturate(Snowy), du = saturate(Dusty);
float up = saturate((NZ - 0.55) / 0.3);
float3 c = C;
c = lerp(c, c * 0.55 + float3(0.66, 0.54, 0.38) * 0.45, du * DK);
float w = wet * (1.0 - sn);
c *= lerp(1.0, WD, w);
float r = lerp(R, lerp(WRV, WRH, up), w);
float s = sn * lerp(SV, 1.0, up) * SN;
c = lerp(c, float3(0.86, 0.88, 0.92), s);
r = lerp(r, 0.65, s);
return float4(c, r);
"""


def _mpc():
    return unreal.EditorAssetLibrary.load_asset(MPC) if unreal.EditorAssetLibrary.does_asset_exist(MPC) else None


def weather_param(k, name):
    """MPC skaleri (yoksa None)."""
    mpc = _mpc()
    if mpc is None:
        return None
    cp = k.node(unreal.MaterialExpressionCollectionParameter, -2400)
    cp.set_editor_property("collection", mpc)
    cp.set_editor_property("parameter_name", name)
    return cp


def weather_apply(k, color, rough, nz, kind, snow=True, color_pin="", rough_pin="", nz_pin=""):
    """(color, rough) -> (color2, rough2, ok). nz: dunya normali z dugumu (VertexNormalWS maskesi)."""
    wet, snowy, dusty = (weather_param(k, n) for n in ("Wet", "Snowy", "Dusty"))
    if wet is None:
        return color, rough, False
    wd, wrh, wrv, sv, dk = KINDS[kind]
    e = k.custom(CODE, ["C", "R", "NZ", "Wet", "Snowy", "Dusty", "WD", "WRH", "WRV", "SV", "DK", "SN"], OT.CMOT_FLOAT4)
    k.link(color, color_pin, e, "C")
    k.link(rough, rough_pin, e, "R")
    k.link(nz, nz_pin, e, "NZ")
    k.link(wet, "", e, "Wet")
    k.link(snowy, "", e, "Snowy")
    k.link(dusty, "", e, "Dusty")
    for pin, (pname, val) in zip(("WD", "WRH", "WRV", "SV", "DK", "SN"),
                                 (("WeatherWetDarken", wd), ("WeatherWetRoughFlat", wrh), ("WeatherWetRoughWall", wrv),
                                  ("WeatherSnowWall", sv), ("WeatherDust", dk), ("WeatherSnow", 1.0 if snow else 0.0))):
        k.link(k.scalar(pname, val), "", e, pin)
    c2 = _mask(k, e, "rgb")
    r2 = _mask(k, e, "a")
    return c2, r2, True


def _mask(k, src, channels):
    e = k.node(unreal.MaterialExpressionComponentMask, -400)
    for ch in "rgba":
        e.set_editor_property(ch, ch in channels)
    k.link(src, "", e, "")
    return e


def snowy_input(k):
    """Zemin materyalindeki irtifa kari ile birlesim icin yalniz Snowy skaleri (yoksa 0 sabiti)."""
    p = weather_param(k, "Snowy")
    if p is None:
        p = k.node(unreal.MaterialExpressionConstant, -2400)
        p.set_editor_property("r", 0.0)
    return p


def night_input(k, prefix, day, night):
    """<prefix>Day ile <prefix>Night arasında, gece oranına göre."""
    cp = k.node(unreal.MaterialExpressionCollectionParameter, -2400)
    cp.set_editor_property("collection", unreal.EditorAssetLibrary.load_asset(NIGHT))
    cp.set_editor_property("parameter_name", "Night")
    mix = k.custom("return D + saturate(N) * (M - D);", ["N", "D", "M"], OT.CMOT_FLOAT1)
    k.link(cp, "", mix, "N")
    k.link(k.scalar(prefix + "Day", day), "", mix, "D")
    k.link(k.scalar(prefix + "Night", night), "", mix, "M")
    return mix
