"""Sokak lambasının ışığı (ecisim.ps1 zemin): kameranın yakınında gerçek ışık (TRLamps), uzakta malzemelerin kendi ışıması.

Işıma yüzeyin kendi rengiyle çarpılır; eskiden asfalt, kaldırım ve şerit çizgisi aynı krem rengine dönüyordu. Gerçek ışığın
olduğu yerde lamba havuzu bütünüyle, yolun, zeminin ve cephelerin kaynağı belli olmayan dolgusu da büyük ölçüde söner.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aktarim import GECE, uzakta
from malzemeler import Graph, P, edit, library


def olcu_ekle(ad):
    mpc = unreal.load_asset(GECE)
    sayi = list(mpc.get_editor_property("scalar_parameters"))
    if ad in [str(p.get_editor_property("parameter_name")) for p in sayi]: return
    p = unreal.CollectionScalarParameter()
    p.set_editor_property("parameter_name", ad)
    mpc.set_editor_property("scalar_parameters", sayi + [p])
    library.save_asset(GECE, only_if_is_dirty=False)


def kod(e): return e.get_editor_property("code") if isinstance(e, unreal.MaterialExpressionCustom) else ""


def kaynak(m, e, giris):
    """Kod düğümünün adı verilen girişine bağlı düğüm."""
    adlar = [str(i.get_editor_property("input_name")) for i in e.get_editor_property("inputs")]
    return edit.get_inputs_for_material_expression(m, e)[adlar.index(giris)]


def isima(m):
    """Malzemenin ilk ışıması; önceki çalıştırmanın çarpanı atılır."""
    e = edit.get_material_property_input_node(m, P.MP_EMISSIVE_COLOR)
    while "YUZEY" in kod(e):
        eski, e = e, edit.get_inputs_for_material_expression(m, e)[0]
        edit.delete_material_expression(m, eski)
    return e


def yakinda(m, g, e, giris, kalan, uzak=1.0):
    """Işımanın gücü kameranın yakınında `kalan`, uzağında `uzak` payına iner."""
    guc = kaynak(m, e, giris)
    if "YAKINDA" in kod(guc): guc = edit.get_inputs_for_material_expression(m, guc)[0]
    yeni = g.code(f"return Guc * lerp({kalan}, {uzak}, Uzak);  // YAKINDA", 1, Guc=guc, Uzak=uzakta(g))
    if not edit.connect_material_expressions(yeni, "", e, giris): raise RuntimeError(f"{m.get_name()}: {giris} bağlanamadı")


def bitir(m, ad):
    edit.recompile_material(m)
    library.save_asset(f"/Game/Materials/{ad}", only_if_is_dirty=False)
    unreal.log(f"ZEMIN {ad} ışığı bağlandı")


def havuz():
    m = unreal.load_asset("/Game/Materials/M_LampPool")
    e, g = isima(m), Graph(m)
    renk = (g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_BASE_COLOR), "Color")
    g.out(g.code("return Isik * (Renk.rgb + 0.012) * 3.0 * Uzak;  // YUZEY", 3, Isik=e, Renk=renk, Uzak=uzakta(g)), P.MP_EMISSIVE_COLOR)
    bitir(m, "M_LampPool")


def yol():
    m = unreal.load_asset("/Game/Materials/M_NationalRoad")
    e, g = isima(m), Graph(m)
    yakinda(m, g, e, "F", 0.12)
    renk = edit.get_material_property_input_node(m, P.MP_BASE_COLOR)
    # Lamba başı ve trafik ışığı kendi ışığıdır, yüzey rengiyle çarpılmaz.
    g.out(g.code("float s = max(Isik.r, max(Isik.g, Isik.b)); return s > 3.0 ? Isik : Isik * (Renk.rgb + 0.012) * 5.0;  // YUZEY", 3, Isik=e, Renk=renk), P.MP_EMISSIVE_COLOR)
    bitir(m, "M_NationalRoad")


def dolgu(ad, giris, kalan, uzak=1.0):
    m = unreal.load_asset(f"/Game/Materials/{ad}")
    e = edit.get_material_property_input_node(m, P.MP_EMISSIVE_COLOR)
    if not isinstance(e, unreal.MaterialExpressionCustom) or giris not in [str(i.get_editor_property("input_name")) for i in e.get_editor_property("inputs")]:
        unreal.log(f"ZEMIN {ad}: {giris} girişi yok, atlandı")
        return
    yakinda(m, Graph(m), e, giris, kalan, uzak)
    bitir(m, ad)


olcu_ekle("LampNear")
havuz()
yol()
dolgu("M_Ground", "G", 0.12, 0.4)       # bina aralarının kaynağı görünmeyen dolgusu
dolgu("M_NationalBuilding", "FG", 0.1)
dolgu("M_NationalBuildingFacade", "FG", 0.1)
