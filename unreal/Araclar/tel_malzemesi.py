"""Elektrik telinin malzemesi (ecisim.ps1 zemin): /Game/Materials/M_Tel, MI_PowerWire'ın ana malzemesi olur.

Tel 10 cm kalınlığında borudur; birkaç yüz metrede pikselden incelir. Orada bir piksele kalınlaştırılır, fazlası kadar da
seyreltilir: kesik kara çizgi değil, uzaklaştıkça sönen kesintisiz gri hat görünür.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import malzemeler
from malzemeler import Graph, P, edit, library

yol = "/Game/Materials/M_Tel"
m = unreal.load_asset(yol) if library.does_asset_exist(yol) else malzemeler.make("M_Tel", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
edit.delete_all_material_expressions(m)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
m.set_editor_property("two_sided", True)
m.set_editor_property("tangent_space_normal", False)
g = Graph(m)
g.out(g.vector("Renk", (0.17, 0.175, 0.18, 1)), P.MP_BASE_COLOR)
g.out(g.scalar("Puruz", 0.55), P.MP_ROUGHNESS)
g.out(g.code("return float3(0, 0, 1);", 3), P.MP_NORMAL)
PIKSEL = "float px = max(D, 1.0) * 2.0 * View.ViewSizeAndInvSize.w / View.ViewToClip[1][1];       // pikselin yerdeki boyu, cm\n"
yer = g.node("WorldPosition")
kamera = g.node("CameraPositionWS")
g.out(g.code(PIKSEL.replace("max(D, 1.0)", "max(distance(Yer, Kamera), 1.0)") + "return Yon * max(px * 0.55 - 5.0, 0.0);", 3,
             Yer=yer, Kamera=kamera, Yon=g.node("VertexNormalWS")), P.MP_WORLD_POSITION_OFFSET)
g.out(g.code(PIKSEL + """float pay = saturate(10.0 / max(px * 1.1, 10.0) * Pay);
float2 p = Parameters.SvPosition.xy + 5.588238 * View.StateFrameIndexMod8;
return pay - frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715)))) + 0.333;""", 1, D=g.node("PixelDepth"), Pay=g.scalar("Kaplama", 1.7)), P.MP_OPACITY_MASK)
g.finish()
edit.recompile_material(m)
library.save_asset(yol)
mi = unreal.load_asset("/Game/Materials/MI_PowerWire")
edit.set_material_instance_parent(mi, m)
edit.update_material_instance(mi)
library.save_asset("/Game/Materials/MI_PowerWire", only_if_is_dirty=False)
unreal.log("ZEMIN tel malzemesi kuruldu")
