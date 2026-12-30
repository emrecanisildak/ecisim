# Çevre parçalarını (sokak eşyası, levha, havalimanı donanımı, balya) oyuna alır: tek ana malzeme, parça başına örnek, Nanite. `ecisim.ps1 cevre` çalıştırır.
# Girdi: Saved/Uretilen/Cevre (cevre_uret.py); çıktı: /Game/Cevre/SM_<ad>. Yerlerini oyunda Data/cevre.json ve nokta karoları belirler.
# ECISIM_CEVRE: yalnızca bu parçalar.
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from aktarim import GECE, HAVA, bitir, dokular, malzeme, modeller, olcu, ornek
from malzemeler import P, library

KLASOR = "/Game/Cevre"
KAYNAK = os.path.join(malzemeler.project, "Saved", "Uretilen", "Cevre")
BEYAZ, DUZ_NORMAL = "/Engine/EngineResources/WhiteSquareTexture", "/Engine/EngineMaterials/DefaultNormal"


def beyaz_veri():
    """ORM'si olmayan yuvanın dokusu. Motorun beyazı renk türündedir; veri örnekleyicisine verilirse malzeme derlenmez ve bütün parçalar gri kalır."""
    yol = KLASOR + "/Doku/T_BeyazVeri"
    if not library.does_asset_exist(yol):
        d = library.duplicate_asset(BEYAZ, yol)
        d.set_editor_property("srgb", False)
        d.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        library.save_asset(yol, only_if_is_dirty=False)
    return yol


def ana_malzeme():
    m, g = malzeme(KLASOR + "/M_Cevre", used_with_nanite=True, used_with_instanced_static_meshes=True)
    S, uv = unreal.MaterialSamplerType, g.node("TextureCoordinate")
    doku = lambda ad, tur, yol: g.node("TextureSampleParameter2D", {"UVs": uv}, parameter_name=ad, sampler_type=tur, texture=unreal.load_asset(yol))
    renk = doku("Renk", S.SAMPLERTYPE_COLOR, BEYAZ)
    orm = doku("ORM", S.SAMPLERTYPE_MASKS, beyaz_veri())
    normal = doku("Normal", S.SAMPLERTYPE_NORMAL, DUZ_NORMAL)
    duz = g.node("VectorParameter", parameter_name="Duz", default_value=unreal.LinearColor(1, 1, 1, 1))
    islak, kar, gece = olcu(g, HAVA, "Wet"), olcu(g, HAVA, "Snowy"), olcu(g, GECE, "Night")
    taban = g.code("return C * D;", 3, C=(renk, "RGB"), D=(duz, "RGB"))
    g.out(g.code("""float3 c = C * lerp(1.0, 0.72, saturate(Islak) * (1.0 - M));
return lerp(c, float3(0.84, 0.86, 0.90), saturate(Kar) * smoothstep(0.45, 0.80, N.z));""", 3, C=taban, M=(orm, "B"), N=g.node("VertexNormalWS"), Islak=islak, Kar=kar), P.MP_BASE_COLOR)
    g.out(normal, P.MP_NORMAL, "RGB")
    g.out(g.code("return lerp(saturate(R * K), 0.22, saturate(Islak) * 0.6);", 1, R=(orm, "G"), K=g.scalar("Puruz", 1), Islak=islak), P.MP_ROUGHNESS)
    g.out(g.code("return saturate(M * K);", 1, M=(orm, "B"), K=g.scalar("Metal", 1)), P.MP_METALLIC)
    g.out(orm, P.MP_AMBIENT_OCCLUSION, "R")
    # Isik: gece kendi ışıyan yüzler (taksi yolu tabelası, uyarı lambası); Isima: gündüz de yanan lambalar
    g.out(g.code("return C * (Gunduz + saturate(Gece) * Isik);", 3, C=taban, Gece=gece, Isik=g.scalar("Isik", 0), Gunduz=g.scalar("Isima", 0)), P.MP_EMISSIVE_COLOR)
    return bitir(m, g)


def main():
    with open(os.path.join(malzemeler.project, "Data", "cevre.json"), encoding="utf-8") as f: liste = json.load(f)["modeller"]
    secim = os.environ.get("ECISIM_CEVRE", "").split()
    liste = [a for a in liste if not secim or a["ad"] in secim]
    bilgi = {}
    for a in liste:
        with open(os.path.join(KAYNAK, a["ad"] + ".json"), encoding="utf-8") as f: bilgi[a["ad"]] = json.load(f)
        for y in bilgi[a["ad"]]["yuvalar"]:
            yeni = a.get("doku", {}).get(os.path.basename(y["renk"] or ""))
            if yeni: y["renk"] = os.path.join(malzemeler.project, "Kaynak", "cevre", yeni)
    ana = ana_malzeme()
    hata = [str(h) for h in unreal.MaterialEditingLibrary.get_material_errors(ana)] if hasattr(unreal.MaterialEditingLibrary, "get_material_errors") else []
    if hata: raise RuntimeError(f"M_Cevre derlenmedi: {hata}")
    # dokular: aynı adlı dosya birkaç klasörde ortaktır, bir kez alınır
    ad_ver = lambda yol: "T_" + "".join(c if c.isalnum() else "_" for c in os.path.splitext(os.path.basename(yol))[0]).removeprefix("T_")
    isler = {}
    for b in bilgi.values():
        for y in b["yuvalar"]:
            for k, tur in (("renk", "renk"), ("normal", "normal"), ("orm", "orm")):
                if y[k]: isler.setdefault(f"{KLASOR}/Doku/{ad_ver(y[k])}", (y[k], tur))
    dokular([(d, yol, "renk" if t == "orm" else t) for yol, (d, t) in isler.items()])
    for yol, (_, tur) in isler.items():
        d = unreal.load_asset(yol)
        d.set_editor_property("max_texture_size", 1024)
        if tur == "orm":
            d.set_editor_property("srgb", False)
            d.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        library.save_asset(yol, only_if_is_dirty=False)
    yapilan = {}

    def yuzey(ad, y, a):
        """Yuvanın örneği; aynı doku ve değer bir kez."""
        anahtar = (y["renk"], y["normal"], y["orm"], tuple(y["duz"]) if not y["renk"] else None, y["puruz"], y["metal"], y["isima"], tuple(a.get("carpan", ())), a.get("metal"), a.get("isik", 0) if y["ad"].startswith("M_Yazi") else 0)
        if anahtar not in yapilan:
            t = {k: unreal.load_asset(f"{KLASOR}/Doku/{ad_ver(y[f])}") for k, f in (("Renk", "renk"), ("Normal", "normal"), ("ORM", "orm")) if y[f]}
            mi = ornek(f"{KLASOR}/Malzeme/MI_{ad}", ana, t, {"Puruz": 1 if y["orm"] else y["puruz"] or 0.6, "Metal": a.get("metal", 1) if y["orm"] else y["metal"] or 0, "Isima": 0 if a.get("isik") else y["isima"], "Isik": anahtar[-1]})
            malzemeler.edit.set_material_instance_vector_parameter_value(mi, "Duz", unreal.LinearColor(*a.get("carpan", (1, 1, 1)), 1) if y["renk"] else unreal.LinearColor(*y["duz"], 1))
            malzemeler.edit.update_material_instance(mi)
            library.save_asset(f"{KLASOR}/Malzeme/MI_{ad}", only_if_is_dirty=False)
            yapilan[anahtar] = mi
        return yapilan[anahtar]

    for a, m in zip(liste, modeller([(os.path.join(KAYNAK, a["ad"] + ".fbx"), "SM_" + a["ad"]) for a in liste], KLASOR, True)):
        yuvalar = {y["ad"]: y for y in bilgi[a["ad"]]["yuvalar"]}
        temiz = {"".join(c if c.isalnum() else "_" for c in k): k for k in yuvalar}
        for i, s in enumerate(m.static_materials):
            k = str(s.material_slot_name)
            k = k if k in yuvalar else temiz.get("".join(c if c.isalnum() else "_" for c in k)) or list(yuvalar)[i]
            m.set_material(i, yuzey(f"{a['ad']}_{i}", yuvalar[k], a))
        library.save_asset(f"{KLASOR}/SM_{a['ad']}", only_if_is_dirty=False)
        kutu = m.get_bounding_box()
        unreal.log(f"AKTARILDI {a['ad']}: {len(m.static_materials)} yuva, {kutu.max.x - kutu.min.x:.0f} x {kutu.max.y - kutu.min.y:.0f} x {kutu.max.z - kutu.min.z:.0f} cm")
    unreal.log(f"AKTARILDI {len(liste)} çevre parçası, {len(yapilan)} malzeme, {len(isler)} doku")


main()
