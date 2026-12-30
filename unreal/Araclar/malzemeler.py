# Unreal malzemeleri. Modelin her malzemesi, birkaç ana malzemeden birinin kopyasıdır; değerleri Blender dosyasından
# okunur (malzeme_oku.py), Data/materials.json düzeltir. Unreal içinde çalışır, `modelleri_aktar.py` kullanır.
import fnmatch
import hashlib
import inspect
import json
import os

import unreal

edit = unreal.MaterialEditingLibrary
library = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
ROOT = "/Game/AssetStore"
MASTERS = ROOT + "/Ana"
P = unreal.MaterialProperty

project = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
with open(os.path.join(project, "Data", "materials.json"), encoding="utf-8") as f:
    RULES = json.load(f)


def signature(*parts):
    return hashlib.md5(repr(parts).encode()).hexdigest()


def unchanged(path, digest):
    """Aynı girdiyle kurulmuş varlık yeniden kurulmaz; gölgelendirici derlemesi en yavaş adımdır."""
    return library.does_asset_exist(path) and library.get_metadata_tag(unreal.load_asset(path), "Ozet") == digest


def stamp(asset, digest):
    library.set_metadata_tag(asset, "Ozet", digest)
    library.save_asset(asset.get_path_name().split(".")[0])


def make(asset, folder, kind, factory):
    path = f"{folder}/{asset}"
    if library.does_asset_exist(path):
        library.delete_asset(path)
    return tools.create_asset(asset, folder, kind, factory)


# --- Dokular ---

def texture_name(path, purpose):
    with open(path, "rb") as f:
        digest = hashlib.md5(f.read()).hexdigest()[:6]
    return f"{os.path.splitext(os.path.basename(path))[0]}_{digest}" + ("" if purpose == "renk" else "_" + purpose)


def import_textures(wanted):
    """wanted: {(dosya, amaç)}; amaç renk, normal veya veri. Aynı dosya bir kez alınır. Dönen: {(dosya, amaç): doku}"""
    folder, tasks, names = ROOT + "/Doku", [], {}
    for path, purpose in sorted(wanted):
        source = path
        if purpose == "normal" and "_DX" not in path:
            stem, extension = os.path.splitext(path)
            source = stem + "_DX" + extension if os.path.isfile(stem + "_DX" + extension) else path
        name = texture_name(source, purpose)
        names[path, purpose] = (f"{folder}/{name}", source)
        if library.does_asset_exist(f"{folder}/{name}"):
            continue
        task = unreal.AssetImportTask()
        task.filename, task.destination_path, task.destination_name = source, folder, name
        task.automated, task.save, task.replace_existing = True, False, True
        tasks.append(task)
    tools.import_asset_tasks(tasks)
    new = {t.destination_name for t in tasks}
    found = {}
    for (path, purpose), (asset, source) in names.items():
        texture = unreal.load_asset(asset)
        if texture is None:
            raise RuntimeError(f"doku alınamadı: {path}")
        if asset.rsplit("/", 1)[1] in new:
            texture.set_editor_property("srgb", purpose == "renk")
            if purpose == "normal":
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                # Blender'ın haritalarında yeşil yukarı, Unreal'ınkilerde aşağıdır.
                texture.set_editor_property("flip_green_channel", "_DX" not in source and not os.path.basename(source) in ("T_Tane.png", "T_Kumas.png"))
            elif purpose == "veri":
                texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            library.save_asset(asset)
        found[path, purpose] = texture
    return found


# --- Ana malzemeler ---

SURFACE = """
// P: boyanmamış iskelet konumu, cm. Üç eksenden örneklenir; modelin doku koordinatı gerekmez.
float3 p = P * 0.01, w = pow(abs(N), 4.0);
w /= max(dot(w, 1.0), 1e-4);
float3 q = p * Sik;
float2 g = w.x * UnpackNormalMap(Texture2DSample(Tane, TaneSampler, q.yz)).xy
         + w.y * UnpackNormalMap(Texture2DSample(Tane, TaneSampler, q.xz)).xy
         + w.z * UnpackNormalMap(Texture2DSample(Tane, TaneSampler, q.xy)).xy;
return float3(g * Guc, 1);
"""
STAIN = """
float3 p = P * 0.01, w = pow(abs(N), 4.0);
w /= max(dot(w, 1.0), 1e-4);
float a = w.x * Texture2DSample(Leke, LekeSampler, p.yz * 0.7).r + w.y * Texture2DSample(Leke, LekeSampler, p.xz * 0.7).r + w.z * Texture2DSample(Leke, LekeSampler, p.xy * 0.7).r;
float b = w.x * Texture2DSample(Leke, LekeSampler, p.zy * 4.3).r + w.y * Texture2DSample(Leke, LekeSampler, p.zx * 4.3).r + w.z * Texture2DSample(Leke, LekeSampler, p.yx * 4.3).r;
return float2(a, b);
"""
# Kir: pürüzü ve rengi hafifçe dalgalandırır. Toz: gövdenin altından yukarı doğru azalır.
DIRT = """
float stain = L.x * 0.65 + L.y * 0.35;
float low = saturate(1 - P.z * 0.01 / max(Yukseklik, 0.01));
float dust = saturate(Toz * (0.25 + low * low * 1.5) * smoothstep(0.25, 0.75, stain));
{body}
"""


# Cilanın girişleri Python'a yalnızca MakeMaterialAttributes düğümünde açıktır; o düğümde özellikler bu adlarla geçer.
ATTRIBUTES = {P.MP_BASE_COLOR: "BaseColor", P.MP_METALLIC: "Metallic", P.MP_SPECULAR: "Specular", P.MP_ROUGHNESS: "Roughness",
              P.MP_EMISSIVE_COLOR: "EmissiveColor", P.MP_NORMAL: "Normal", P.MP_OPACITY: "Opacity", P.MP_OPACITY_MASK: "OpacityMask"}


class Graph:
    def __init__(self, material):
        self.material, self.y = material, 0
        self.attributes = None  # sözlükse çıkışlar burada toplanır, finish() bağlar

    def node(self, kind, inputs=None, **properties):
        self.y += 120
        node = edit.create_material_expression(self.material, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for name, value in properties.items():
            node.set_editor_property(name, value)
        for name, source in (inputs or {}).items():
            source, output = source if isinstance(source, tuple) else (source, "")
            if not edit.connect_material_expressions(source, output, node, name):
                raise RuntimeError(f"{self.material.get_name()}: {kind}.{name} bağlanamadı")
        return node

    def scalar(self, name, value):
        return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector(self, name, value):
        return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value))

    def texture(self, name, default, kind):
        sampler = {"renk": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
                   "veri": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[kind]
        return self.node("TextureSampleParameter2D", parameter_name=name, texture=default, sampler_type=sampler)

    def texture_object(self, name, default, kind):
        sampler = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if kind == "normal" else unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
        return self.node("TextureObjectParameter", parameter_name=name, texture=default, sampler_type=sampler)

    def code(self, text, outputs, **inputs):
        node = self.node("Custom")
        node.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{outputs}"))
        node.set_editor_property("code", text)
        pins = []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        node.set_editor_property("inputs", pins)
        for name, source in inputs.items():
            source, output = source if isinstance(source, tuple) else (source, "")
            if not edit.connect_material_expressions(source, output, node, name):
                raise RuntimeError(f"{self.material.get_name()}: {name} girişi bağlanamadı")
        return node

    def out(self, node, prop, output=""):
        if self.attributes is not None:
            self.attributes[ATTRIBUTES.get(prop, prop)] = (node, output)
        elif not edit.connect_material_property(node, output, prop):
            raise RuntimeError(f"{self.material.get_name()}: {prop} bağlanamadı")

    def finish(self):
        if self.attributes is not None:
            inputs, self.attributes = self.attributes, None
            self.material.set_editor_property("use_material_attributes", True)
            self.out(self.node("MakeMaterialAttributes", inputs), P.MP_MATERIAL_ATTRIBUTES)


class Masters:
    """Gereken ana malzemeyi ilk istendiğinde kurar. features: malzemenin kullandığı ekler, adı da bunlardan oluşur."""

    def __init__(self, shared):
        self.shared, self.made = shared, {}
        self.morphs = False  # giydirilen modelin biçimi değişiyor (palet)

    def get(self, kind, features=()):
        morphs = self.morphs and kind in ("Yuzey", "Saha", "SahaDoku")
        name = "M_" + ("ArtYakici" if kind == "Alev" else kind) + "".join("_" + f for f in sorted(features)) + ("_Bicim" if morphs else "")
        if name not in self.made:
            how = self.build_effect if kind in ("Duman", "Pervane", "Hale", "SuIzi") else self.build_scene if kind in ("Buhar", "Zemin", "Vizor") else self.build_field if kind in ("Saha", "SahaDoku", "Kanal") else None
            made = self.made[name] = how(name, kind) if how else self.build(name, kind, set(features))
            # Biçimi değişen bölümün malzemesi bunu ister, yoksa dama desenli görünür.
            if morphs and not edit.has_material_usage(made, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS):
                edit.set_base_material_usage(made, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS, True)
                edit.recompile_material(made)
                library.save_asset(f"{MASTERS}/{name}", False)
        return self.made[name]

    def build(self, name, kind, features):
        builder = {"Cam": self.glass, "Ekran": self.screen, "Alev": self.flame, "Ayna": self.mirror, "Hud": self.head_up}.get(kind, self.solid)
        digest = signature(SURFACE, STAIN, DIRT, [inspect.getsource(part) for part in (Graph, Masters.build, Masters.position, Masters.glow, builder)])
        if unchanged(f"{MASTERS}/{name}", digest):
            return unreal.load_asset(f"{MASTERS}/{name}")
        material = make(name, MASTERS, unreal.Material, unreal.MaterialFactoryNew())
        g = Graph(material)
        # Aynı ana malzeme iskeletli gövdede de sabit parçada da kullanılır.
        edit.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
        builder(material, g, kind, features)
        for error in edit.recompile_material(material) or []:
            raise RuntimeError(f"{name}: {error}")
        stamp(material, digest)
        unreal.log(f"AKTARILDI ana malzeme: {name}")
        return material

    def build_scene(self, name, kind):
        """Hacimsel buhar, yeryüzü ve kaskın camı: kendi başına duran, modelin yüzeyiyle ilgisi olmayan malzemeler."""
        builder = {"Buhar": self.vapor, "Zemin": self.terrain, "Vizor": self.visor}[kind]
        digest = signature([inspect.getsource(part) for part in (Graph, Masters.build_scene, builder)])
        if unchanged(f"{MASTERS}/{name}", digest):
            return unreal.load_asset(f"{MASTERS}/{name}")
        material = make(name, MASTERS, unreal.Material, unreal.MaterialFactoryNew())
        builder(material, Graph(material))
        for error in edit.recompile_material(material) or []:
            raise RuntimeError(f"{name}: {error}")
        stamp(material, digest)
        unreal.log(f"AKTARILDI ana malzeme: {name}")
        return material

    def vapor(self, material, g):
        """Kanadın üstünde yoğuşan su buharı. Alev gibi bir kutunun içinde adım adım toplanır; ama ışımaz, güneşi ve göğü saçar.
        Kok ve Uc ön kenarın iki ucu (x, y, z), cm, kutunun ortasına göre; akış -x yönündedir. Biçimi görsel tahmindir."""
        material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ALPHA_COMPOSITE)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        material.set_editor_property("two_sided", True)
        material.set_editor_property("disable_depth_test", True)

        def local(position):
            node = g.node("TransformPosition", {"": position})
            node.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
            node.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
            return node

        camera = g.node("CameraPositionWS")
        toward = g.node("Add", {"A": camera, "B": g.node("Multiply", {"A": g.node("SkyAtmosphereLightDirection"), "B": g.node("Constant", r=1000)})})
        noise = g.node("TextureObjectParameter", parameter_name="Gurultu", texture=unreal.load_asset("/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseShape128"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        packed = g.code("""
if (Taraf > 0 || Yogunluk <= 0.001) return 0;
float3 a = C * Olcek.xyz, b = P * Olcek.xyz, h = 50 * Olcek.xyz, d = b - a, sun = normalize((S - C) * Olcek.xyz);
float whole = length(d);
d /= whole;
float3 t1 = (-h - a) / d, t2 = (h - a) / d, lo = min(t1, t2);
float from = max(0, max(lo.x, max(lo.y, lo.z))), to = min(whole, whole * SD / max(PD, 1));
if (to <= from) return 0;
struct F
{
    float3 root, tip, shape, wake, half_; float slip, amount;
    Texture3D tex; SamplerState smp;
    float look(float3 q) { return saturate((tex.SampleLevel(smp, q, 0).r - 0.80) / 0.15); }  // dokunun değerleri 0.76-0.97 arasındadır
    float at(float3 p, bool fine)
    {
        float across = (p.y - root.y) / (tip.y - root.y);
        float edge = saturate(across), s = lerp(root.x, tip.x, edge) - p.x;           // ön kenardan geriye uzaklık
        float up = p.z - lerp(root.z, tip.z, edge) + s * wake.z;
        if (s < -30 || across < -0.5 || across > 1.12) return 0;
        // Akışla kayan, akış boyunca uzamış lifler: iri öbekler, ince teller.
        float big = look(float3((p.x + slip) / 700, p.y / 260, p.z / 260));
        float small = fine ? look(float3((p.x + slip * 1.15) / 520, p.y / 88, p.z / 100) + 0.37) : big;
        float thread = fine ? look(float3((p.x + slip * 1.3) / 760, p.y / 36, p.z / 48) + 0.71) : big;
        float grain = saturate((big * 0.58 + small * 0.27 + thread * 0.15 - 0.24) * 1.7);
        float length_ = lerp(shape.x, shape.y, saturate(edge * 1.3));                  // kökte uzun, uçta kısa
        float thick = lerp(shape.z, shape.z * 0.3, sqrt(edge)) * (0.3 + 0.9 * saturate(s / 300)) * (0.5 + big);
        float gone = saturate(s / length_);
        float sheet = exp(-pow((up - thick * 0.3) / thick, 2)) * smoothstep(-20, 70, s) * smoothstep(1.12, 0.6, across) * smoothstep(-0.5, 0, across) * pow(1 - gone, 0.8);
        // Kökteki girdabın çekirdeği: yoğun, dışa ve geriye doğru genişleyen, kıvrılan boru.
        float along = max(s, 0), wide = wake.x * (0.35 + along / 420), swirl = along / 170 - slip / 900;
        float2 off = float2(p.y - root.y - sign(tip.y - root.y) * (wake.x * 0.5 + along * wake.y), up - wide * 0.8) + float2(cos(swirl), sin(swirl)) * wide * 0.3;
        float core = exp(-dot(off, off) / (wide * wide)) * smoothstep(-20, 90, s) * pow(1 - saturate(s / (shape.x * 1.3)), 0.7) * 1.2;
        float body = saturate((sheet + core) * amount);
        // Yoğunluğun azaldığı yerde liflerin arası açılır; kenarlar ve arka uç parça parça kopar.
        float torn = lerp(0.9, -0.1, sqrt(body));
        float3 rim = smoothstep(0, 60, half_ - abs(p));                                // kutunun kenarı görünmesin
        return body * smoothstep(torn - 0.05, torn + 0.45, grain) * rim.x * rim.y * rim.z;
    }
} f;
f.root = Kok.xyz; f.tip = Uc.xyz; f.shape = Bicim.xyz; f.wake = Iz.xyz; f.half_ = h; f.slip = Kayma; f.amount = Yogunluk;
f.tex = Gurultu; f.smp = GurultuSampler;
const int N = 44;
float dt = (to - from) / N, shake = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + 5.588238 * View.StateFrameIndexMod8, float2(0.06711056, 0.00583715))));
float through = 1, lit = 0, dim = 0;
for (int i = 0; i < N && through > 0.02; ++i)
{
    float3 p = a + d * (from + (i + shake) * dt);
    float n = f.at(p, true);
    if (n <= 0.001) continue;
    float shade = f.at(p + sun * 28, false) * 0.9 + f.at(p + sun * 75, false) * 1.3;
    float hold = 1 - exp(-n * dt * Koyuluk);
    lit += through * hold * (exp(-shade * 1.1) * 0.8 + exp(-shade * 0.25) * 0.2);
    dim += through * hold * lerp(1, 0.55, saturate(shade * 0.5));
    through *= 1 - hold;
}
// Kameranın önünden geçen buhar görüntüyü birden örtmesin.
float near = saturate((to - 60) / 300);
return float4(lit, dim, (1 - through) * near, dot(d, sun)) * float4(near, near, 1, 1);""", 4, P=g.node("LocalPosition"), C=local(camera), S=local(toward), Olcek=g.vector("Olcek", (8, 4, 1.5, 0)), Taraf=g.node("TwoSidedSign"),
                        SD=g.node("SceneDepth"), PD=g.node("PixelDepth"), Kok=g.vector("Kok", (300, 0, -40, 0)), Uc=g.vector("Uc", (-200, 500, -40, 0)), Bicim=g.vector("Bicim", (900, 300, 45, 0)),
                        Iz=g.vector("Iz", (28, 0.10, 0, 0)), Kayma=g.scalar("Kayma", 0), Yogunluk=g.scalar("Yogunluk", 1), Koyuluk=g.scalar("Koyuluk", 0.075), Gurultu=noise)
        light = g.node("SkyAtmosphereLightIlluminance", {"": g.node("WorldPosition")})
        sky = g.node("SkyAtmosphereDistantLightScatteredLuminance")
        g.out(g.code("""
float c = V.w, forward = 0.5 * (1 - 0.36) / pow(1.36 - 1.2 * c, 1.5) / 12.566;  // güneşe doğru bakınca kenarları parlar
return V.x * E * (0.17 + forward) + V.y * G * 0.9;""", 3, V=packed, E=light, G=sky), P.MP_EMISSIVE_COLOR)
        g.out(g.code("return V.z;", 1, V=packed), P.MP_OPACITY)

    def visor(self, material, g):
        """Kaska yansıyan gösterge: gözün önünde duran, her şeyin üstüne çizilen saydam resim."""
        material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ALPHA_COMPOSITE)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        material.set_editor_property("two_sided", True)
        material.set_editor_property("disable_depth_test", True)
        # Kenar yumuşatmadan sonra çizilir: önce çizilirse arkasındaki manzarayla birlikte kayar ve rakamlar çift görünür.
        material.set_editor_property("translucency_pass", unreal.MaterialTranslucencyPass.MTP_AFTER_MOTION_BLUR)
        sample = g.texture("Resim", self.shared["T_Leke_renk"], "renk")
        # Işık arkadakine eklenir; parlak gökte de okunsun diye çizginin arkası biraz koyulur.
        g.out(g.code("return T * 1.7 * Y / max(Uyum, 1e-6);", 3, T=(sample, "RGB"), Y=g.scalar("Yanma", 1), Uyum=g.node("EyeAdaptation")), P.MP_EMISSIVE_COLOR)
        g.out(g.code("return saturate(max(T.r, max(T.g, T.b)) * 1.1) * 0.8 * Y;", 1, T=(sample, "RGB"), Y=g.scalar("Yanma", 1)), P.MP_OPACITY)

    def terrain(self, material, g):
        """Deneme sahasının yeryüzü: kıyı, deniz, tarlalar ve pistin çevresindeki çimen. Tek düzlemde hesaplanır; ölçüler metre."""
        shared = """
float2 w = W.xy / 100;
struct F
{
    float h(float2 p) { p = frac(p * float2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return frac((p.x + p.y) * p.x * 57.31); }
    float n(float2 p) { float2 i = floor(p), f = p - i; f = f * f * (3 - 2 * f); return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + 1), f.x), f.y); }
    float3 grad(float2 p) { float2 i = floor(p), f = p - i, u = f * f * (3 - 2 * f), du = 6 * f * (1 - f);
        float a = h(i), b = h(i + float2(1, 0)), c = h(i + float2(0, 1)), d = h(i + 1);
        return float3(du * (float2(b - a, c - a) + (a - b - c + d) * u.yx), a + (b - a) * u.x + (c - a) * u.y + (a - b - c + d) * u.x * u.y); }
    float fbm(float2 p, int o) { float v = 0, k = 0.5; for (int i = 0; i < o; ++i) { v += k * n(p); p = float2(0.8 * p.x - 0.6 * p.y, 0.6 * p.x + 0.8 * p.y) * 2.03 + 17.1; k *= 0.5; } return v; }
} f;
float foot = max(length(ddx(w)), length(ddy(w)));                          // bir pikselin yerdeki boyu
// Kıyıya uzaklık: artısı kara. Meydan güneydedir; kuzeyi, doğusu ve batısı denizdir.
float bays = (f.fbm(w / 3100 + 3.7, 5) - 0.5) * 5200;
float coast = min(5600 + bays - w.x, 8200 + bays * 1.3 - abs(w.y - 400));
"""
        where = g.node("WorldPosition")
        look = g.code(shared + """
if (coast < 0)
{
    float depth = saturate(-coast / 420), patch_ = f.fbm(w / 1700, 3);
    float3 sea = lerp(float3(0.030, 0.105, 0.115), float3(0.0035, 0.018, 0.034), sqrt(depth)) * (0.75 + 0.5 * patch_);
    // Kıyıda köpük, açıkta seyrek beyaz dalga başı.
    float swash = smoothstep(26, 3, abs(-coast - 14 - 9 * sin(Zaman * 0.35 + f.n(w / 90) * 9))) * smoothstep(0.42, 0.62, f.fbm(w / 14 + Zaman * 0.05, 3));
    float caps = smoothstep(0.70, 0.80, f.fbm(float2(w.x * 0.8 + w.y * 0.3, w.y - w.x * 0.2) / 13 + float2(Zaman * 0.12, 0), 3) * (0.8 + 0.5 * patch_)) * saturate(1.5 - foot / 5) * 0.6;
    float white = saturate(swash * 0.85 + caps);
    // Uzaktaki dalgaların eğimi pürüzlülüğe katılır; yoksa ufuk ayna gibi parlar.
    return float4(lerp(sea, 0.62, white), lerp(lerp(0.10, 0.30, saturate(foot / 3)), 0.8, white));
}
// Tarla deseni: döndürülmüş şeritler, her şerit kendi boyunda parçalara bölünür.
float2 r = float2(0.94 * w.x + 0.34 * w.y, -0.34 * w.x + 0.94 * w.y) + (float2(f.n(w / 900), f.n(w / 900 + 40)) - 0.5) * 160;
float row = floor(r.y / 260), wide = 240 + 380 * f.h(float2(row, 7)), slide = f.h(float2(row, 3)) * 900, col = floor((r.x + slide) / wide);
float2 cell = float2(col, row);
float pick = f.h(cell + 0.5), tone = f.h(cell + 9.3);
float3 crop = pick < 0.30 ? float3(0.060, 0.080, 0.026) : pick < 0.52 ? float3(0.040, 0.066, 0.020) : pick < 0.70 ? float3(0.150, 0.118, 0.058) : pick < 0.84 ? float3(0.105, 0.074, 0.044) : float3(0.024, 0.040, 0.014);
crop *= 0.8 + 0.4 * tone;
float furrow = sin((tone > 0.5 ? r.x : r.y) * 1.4) * saturate(1 - foot / 0.9) * 0.10;
crop *= 1 + furrow + (f.fbm(w / 60, 3) - 0.45) * 0.7;
// Tarla sınırındaki çalı ve patika
float edge = min(min(frac((r.x + slide) / wide), 1 - frac((r.x + slide) / wide)) * wide, min(frac(r.y / 260), 1 - frac(r.y / 260)) * 260);
float hedge = smoothstep(5 + foot, 2, edge) * smoothstep(0.35, 0.55, f.n(w / 21));
crop = lerp(crop, float3(0.016, 0.028, 0.010), hedge * 0.9);
crop = lerp(crop, float3(0.13, 0.11, 0.085), smoothstep(2.2 + foot, 1.0, edge) * (1 - hedge) * 0.6);
float wood = smoothstep(0.56, 0.60, f.fbm(w / 1300 + 21, 4));
crop = lerp(crop, float3(0.014, 0.026, 0.009) * (0.7 + 0.9 * f.fbm(w / 9, 2)), wood);
// Meydanın çimeni: pistin ve yolların çevresi
float field = length(max(abs(w - float2(1250, 230)) - float2(1900, 420), 0));
float3 grass = float3(0.088, 0.116, 0.042) * (0.62 + 0.8 * f.fbm(w / 34, 4)) * (1 + 1.1 * (f.fbm(w * 4.3 + f.fbm(w * 1.1, 2) * 2.6, 4) - 0.47) * saturate(1 - foot * 4)) * (1 + 0.5 * (f.fbm(w * 31, 2) - 0.37) * saturate(1 - foot * 26)) * (1 + 0.05 * sign(sin(w.y / 4.2)) * saturate(1.5 - foot));
crop = lerp(grass, crop, smoothstep(60, 220, field + (f.n(w / 70) - 0.5) * 120));
float3 sand = float3(0.32, 0.27, 0.19) * (0.8 + 0.4 * f.fbm(w / 12, 3));
crop = lerp(sand, crop, smoothstep(12, 60, coast + (f.n(w / 45) - 0.5) * 50));
return float4(crop, lerp(0.92, 0.55, smoothstep(14, 0, coast)));""", 4, W=where, Zaman=g.node("Time"))
        g.out(g.code("return V.rgb;", 3, V=look), P.MP_BASE_COLOR)
        g.out(g.code("return V.a;", 1, V=look), P.MP_ROUGHNESS)
        g.out(g.code("return 0.25;", 1), P.MP_SPECULAR)
        g.out(g.code(shared + """
if (coast > 0)
{
    float2x2 turn = float2x2(0.8, -0.6, 0.6, 0.8);
    float2 s = f.grad(w * 27).xy * saturate(1 - foot * 24) * 0.14 + mul(f.grad(mul(turn, w) * 7.3).xy, turn) * saturate(1 - foot * 8) * 0.09 + f.grad(w / 1.7).xy * saturate(1 - foot) * 0.04;
    return normalize(float3(-s, 1));
}
// Dalga: farklı yönlere giden beş boyda gürültü; pikselden küçük olan söner.
float2 slope = 0;
float size = 38, high = 0.075, turn = 0.4;
for (int i = 0; i < 7; ++i)
{
    float2 dir = float2(cos(turn), sin(turn)), side = float2(-dir.y, dir.x);
    float speed = 1.25 * sqrt(size);
    float2 q = float2(dot(w, dir) - Zaman * speed, dot(w, side) * 0.45) / size;
    float2 s = f.grad(q).xy * high * saturate(1.4 - foot * 3 / size);
    slope += dir * s.x + side * s.y * 0.45;
    size *= 0.52; turn += i % 2 ? 0.9 : -1.3; high *= 1.06;
}
return normalize(float3(-slope * 1.5, 1));""", 3, W=where, Zaman=g.node("Time")), P.MP_NORMAL)

    def build_effect(self, name, kind):
        """Saydam, ışık alan ve modelin yüzeyiyle ilgisi olmayan efekt malzemeleri."""
        builder = {"Duman": self.smoke, "Pervane": self.propeller, "Hale": self.halo, "SuIzi": self.water_mark}[kind]
        digest = signature([inspect.getsource(part) for part in (Graph, Masters.build_effect, builder)])
        if unchanged(f"{MASTERS}/{name}", digest):
            return unreal.load_asset(f"{MASTERS}/{name}")
        material = make(name, MASTERS, unreal.Material, unreal.MaterialFactoryNew())
        material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        material.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
        material.set_editor_property("two_sided", True)
        g = Graph(material)
        g.out(g.scalar("Purluluk", 1), P.MP_ROUGHNESS)
        g.out(g.scalar("Yansima", 0), P.MP_SPECULAR)
        builder(material, g)
        for error in edit.recompile_material(material) or []:
            raise RuntimeError(f"{name}: {error}")
        stamp(material, digest)
        unreal.log(f"AKTARILDI ana malzeme: {name}")
        return material

    def smoke(self, material, g):
        """Duman ve toz tanesi. Rengi, yoğunluğu ve karesi parça başına gelir (SimEffects.cpp); kare eksiyse iz şerididir."""
        edit.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
        r, green, b, opacity, frame, soft = (g.node("VertexInterpolator", {"": g.node("PerInstanceCustomData", data_index=i)}) for i in range(6))
        g.out(g.code("return float3(R, G, B);", 3, R=r, G=green, B=b), P.MP_BASE_COLOR)
        shape = g.code("""
float a;
if (K < -0.5) { float v = UV.y * 2 - 1; a = saturate(1 - v * v); a *= a; if (K < -1.5) a *= 1 - UV.x; }
else { float k = floor(K + 0.5); a = Texture2DSample(Duman, DumanSampler, (float2(fmod(k, 4), floor(k / 4)) + UV) * 0.25).r; }
// Kameranın içinden geçen duman görüntüyü birden örtmesin.
return a * O * saturate((D - 15) / 120);""", 1, UV=g.node("TextureCoordinate"), K=frame, O=opacity, D=g.node("PixelDepth"),
                       Duman=g.texture_object("Duman", self.shared["T_Duman"], "veri"))
        # Yere ve gövdeye değdiği yerde keskin çizgi kalmasın.
        g.out(g.node("DepthFade", {"Opacity": shape, "FadeDistance": soft}), P.MP_OPACITY)

    def water_mark(self, material, g):
        """Suyun yüzeyinde havanın bıraktığı iz: rotorun altında dışa koşan kırışıklık ve köpük, alçak geçen kanadın arkasında köpüklü şerit.
        Parça başına gelen sayılar (SimWash.cpp): 0 şerit 1 rotor; şeritte iki ucun gücü ve yaşı, rotorda gücü ve havanın hızı; ölçüsü (m)."""
        edit.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
        kind, a, b, c, d, size = (g.node("VertexInterpolator", {"": g.node("PerInstanceCustomData", data_index=i)}) for i in range(6))
        noise = g.node("TextureObjectParameter", parameter_name="Gurultu", texture=unreal.load_asset("/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseShape128"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        g.out(g.code("return float3(0.78, 0.84, 0.86);", 3), P.MP_BASE_COLOR)
        g.out(g.code("""
struct F
{
    Texture3D tex; SamplerState smp;
    float n(float3 q) { return saturate((tex.Sample(smp, q).r - 0.80) / 0.15); }  // dokunun değerleri 0.76-0.97 arasındadır
} f;
f.tex = Gurultu; f.smp = GurultuSampler;
float2 w = W.xy / 100, p = UV * 2 - 1;
if (K < 0.5)
{
    float power = lerp(A, B, UV.x), age = lerp(C, D, UV.x), v = abs(p.y);
    float coarse = f.n(float3(w / 23, age * 0.4)), fine = f.n(float3(w / 6.1, 0.3 + age * 0.7)), grain = f.n(float3(w / 1.7, 0.6));
    // İki kanat ucunun girdabı suda iki koyu kenar bırakır; ortası daha seyrektir.
    float edges = exp(-pow((v - 0.60) / 0.17, 2)), middle = 0.38 * saturate(1 - v * 1.4);
    float torn = smoothstep(0.40 + age * 0.35 + 0.1 * (1 - edges), 0.95 + age * 0.15, coarse * 0.45 + fine * 0.35 + grain * 0.35);
    return saturate(power * (edges + middle) * torn * pow(saturate(1 - age), 1.4) * smoothstep(0, 0.04, age) * saturate((1 - v) * 6) * 0.8);
}
float r = length(p) * 3.5, turn = atan2(p.y, p.x), away = Zaman * B * 0.35 / Boy;    // r: rotorun yarıçapına oran
float2 way = p / max(length(p), 1e-3);
// Dışa koşan dalgacıklar ve akışın çizdiği ışınsal köpük telleri.
float ripple = pow(0.5 + 0.5 * sin((r - away) * 30 + 9 * f.n(float3(w / 7, Zaman * 0.1))), 3), patch_ = f.n(float3(w / 9 - way * Zaman * 0.25, 0.4));
float streak = smoothstep(0.35, 1.05, f.n(float3(way * 2.3, (r - away) * 0.45)) * 0.45 + f.n(float3(way * 6.1, (r - away * 1.3) * 1.1)) * 0.35 + f.n(float3(w / 2.3, (r - away) * 0.9)) * 0.45);
float band = smoothstep(0.25, 1.1, r) * pow(saturate((3.4 - r) / 2.3), 2.2);
return saturate(A * band * (0.20 * ripple + 0.50 * streak) * (0.30 + 0.85 * patch_));""", 1, UV=g.node("TextureCoordinate"), K=kind, A=a, B=b, C=c, D=d, Boy=size, W=g.node("WorldPosition"), Zaman=g.node("Time"), Gurultu=noise), P.MP_OPACITY)

    def halo(self, material, g):
        """Lambaya bakan gözdeki parıltı: parlak bir nokta ve çevresinde hızla sönen ışık. Rengi, noktanın parlaklığı (cd/m²) ve kareye oranı parça başına gelir (SimLamps.cpp)."""
        edit.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
        material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        r, green, b, core, share = (g.node("VertexInterpolator", {"": g.node("PerInstanceCustomData", data_index=i)}) for i in range(5))
        g.out(g.code("""
float q = length(UV * 2 - 1);
if (q >= 1) return 0;
float s = q / K, white = 1 / max(Uyum, 1e-6), much = log10(1 + L * Uyum);
// Göz parlaklığı üssüyle görür: bin kat güçlü ışığın çevresindeki sis bin kat parlak değil, biraz daha parlak ve geniştir.
float core = min(L * Uyum, 9) * exp(-s * s * 0.5), veil = min(0.22 * much, 0.9) * (1 - q) * (1 - q) / (1 + 45 * q * q);
// Ortası beyaza kaçar: göz çok parlak noktanın rengini seçemez.
float3 c = float3(R, G, B);
return white * (lerp(c, dot(c, 0.4).xxx, saturate(much / 9)) * core + c * veil);""", 3, UV=g.node("TextureCoordinate"), R=r, G=green, B=b, L=core, K=share, Uyum=g.node("EyeAdaptation")), P.MP_EMISSIVE_COLOR)

    def propeller(self, material, g):
        """Dönen pallerin bir karede bıraktığı iz. Yay: karede süpürülen açının iki pal arasına oranı; Veter, Gobek ve Uc yarıçapa oran."""
        shared = {"UV": g.node("TextureCoordinate"), "Uc": g.scalar("Uc", 0.95)}
        g.out(g.code("return length(UV * 2 - 1) > Uc ? U.rgb : C.rgb;", 3, C=g.vector("Renk", (0.02, 0.02, 0.02, 1)), U=g.vector("UcRengi", (0.6, 0.4, 0.02, 1)), **shared), P.MP_BASE_COLOR)
        g.out(g.code("""
float2 p = UV * 2 - 1;
float r = length(p), pixel = fwidth(r);
if (r > 1 || r < Gobek) return 0;
float chord = min(Veter * Pal / (6.2832 * r), 1), turn = atan2(p.y, p.x) / 6.2832 * Pal, d = abs(frac(turn + 0.5) - 0.5);
// Palin izi: ortasında palin kapladığı süre kadar koyu, iki ucunda azalan bir yamuk. Komşu palin izi de üst üste biner.
float outer = (chord + Yay) / 2, inner = abs(Yay - chord) / 2, top = min(1, chord / max(Yay, 1e-3)), a = 0;
for (int i = -2; i <= 2; ++i) a += top * saturate((outer - abs(d + i)) / max(outer - inner, 1e-3));
if (Yay > 2) a = chord;
return saturate(a * Koyuluk) * saturate((1 - r) / max(pixel, 0.01)) * saturate((r - Gobek) / 0.05);""", 1, Pal=g.scalar("Pal", 2), Veter=g.scalar("Veter", 0.1), Gobek=g.scalar("Gobek", 0.1),
                     Yay=g.scalar("Yay", 1), Koyuluk=g.scalar("Koyuluk", 1), **shared), P.MP_OPACITY)

    def position(self, g):
        place = g.node("VertexInterpolator", {"": g.node("PreSkinnedPosition")})
        facing = g.node("VertexInterpolator", {"": g.node("PreSkinnedNormal")})
        return place, facing

    def glow(self, g, place):
        """Yanma: lambanın o anki parlaklığı, 0-1; r sol, g orta, b sağ taraftaki lambalar. Oyun sırasında ışık sistemi yazar.
        Modelde sağ ve sol sinyal aynı malzemedir, bu yüzden taraf konumdan bulunur."""
        # Uyum: pozlamanın çarpanı. Gece göz karanlığa alışınca lamba kareyi bembeyaz yapmasın diye beyazın en çok IsikTavani katıyla sınırlanır.
        code = "return C.rgb * min(G * (abs(P.y) < 15 ? Y.g : P.y < 0 ? Y.r : Y.b), Tavan / max(Uyum, 1e-6));"
        g.out(g.code(code, 3, Tavan=g.scalar("IsikTavani", 25), C=g.vector("IsikRengi", (1, 1, 1, 1)), G=g.scalar("IsikGucu", 1), Y=g.vector("Yanma", (1, 1, 1, 1)), P=place,
                     Uyum=g.node("EyeAdaptation")), P.MP_EMISSIVE_COLOR)

    def solid(self, material, g, kind, features):
        shading = {"Cila": "MSM_CLEAR_COAT", "Ten": "MSM_SUBSURFACE_PROFILE", "Kumas": "MSM_CLOTH"}.get(kind, "MSM_DEFAULT_LIT")
        material.set_editor_property("shading_model", getattr(unreal.MaterialShadingModel, shading))
        if "Maske" in features:
            material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
            material.set_editor_property("two_sided", True)
        if kind == "Cila":
            g.attributes = {}
        place, facing = self.position(g)
        stain = g.code(STAIN, 2, P=place, N=facing, Leke=g.texture_object("Leke", self.shared["T_Leke"], "veri"))
        dust, height, dirt = g.scalar("Toz", 0), g.scalar("TozYuksekligi", 0.6), g.scalar("Kir", 0.3)

        color = g.vector("Renk", (0.5, 0.5, 0.5, 1))
        if "R" in features:
            sample = g.texture("RenkDoku", self.shared["T_Leke_renk"], "renk")
            color = g.code("return T * C.rgb;", 3, T=(sample, "RGB"), C=color)
            if "Maske" in features:
                g.out(sample, P.MP_OPACITY_MASK, "A")
        body = "float3 c = C.rgb * lerp(1, 0.72 + 0.4 * stain, Kir);\nreturn lerp(c, TozRengi.rgb * (0.7 + 0.5 * L.y), dust);"
        g.out(g.code(DIRT.format(body=body), 3, C=color, L=stain, P=place, Toz=dust, Yukseklik=height, Kir=dirt,
                     TozRengi=g.vector("TozRengi", (0.16, 0.13, 0.095, 1))), P.MP_BASE_COLOR)

        rough = g.scalar("Puruz", 0.5)
        if "P" in features:
            rough = (g.texture("PuruzDoku", self.shared["T_Leke"], "veri"), "R")
        body = "return saturate(lerp(R + Kir * (stain - 0.5) * 0.45, 0.9, dust * 0.85));"
        g.out(g.code(DIRT.format(body=body), 1, R=rough, L=stain, P=place, Toz=dust, Yukseklik=height, Kir=dirt), P.MP_ROUGHNESS)
        g.out(g.code(DIRT.format(body="return M * (1 - dust);"), 1, M=g.scalar("Metal", 0), L=stain, P=place, Toz=dust, Yukseklik=height), P.MP_METALLIC)
        g.out(g.scalar("Yansima", 0.5), P.MP_SPECULAR)

        normal = None
        if "N" in features:
            normal = g.code("return normalize(float3(T.xy * G, T.z));", 3, T=(g.texture("NormalDoku", self.shared["T_Tane"], "normal"), "RGB"), G=g.scalar("NormalGuc", 1))
        elif "T" in features:
            normal = g.code(SURFACE, 3, P=place, N=facing, Tane=g.texture_object("Tane", self.shared["T_Tane"], "normal"), Sik=g.scalar("TaneSiklik", 10), Guc=g.scalar("TaneGuc", 0.3))
        if kind == "Cila":
            g.out(g.code(DIRT.format(body="return K * (1 - dust);"), 1, K=g.scalar("Cila", 1), L=stain, P=place, Toz=dust, Yukseklik=height), "ClearCoat")
            g.out(g.code(DIRT.format(body="return saturate(K + Kir * stain * 0.06 + dust * 0.5);"), 1, K=g.scalar("CilaPuruz", 0.03), L=stain, P=place, Toz=dust, Yukseklik=height, Kir=dirt), "ClearCoatRoughness")
            if normal is not None:  # doku cilanın altındadır, üstü düz kalır
                g.node("ClearCoatNormalCustomOutput", {"": normal})
                normal = None
        if kind == "Ten":
            material.set_editor_property("subsurface_profile", self.shared["ten"])
            g.out(g.scalar("Yumusaklik", 0.8), P.MP_OPACITY)
        if normal is not None:
            g.out(normal, P.MP_NORMAL)

        if "I" in features:
            self.glow(g, place)
        g.finish()

    def build_field(self, name, kind):
        builder = {"Saha": self.field, "SahaDoku": self.field_textured, "Kanal": self.duct}[kind]
        digest = signature(SURFACE, STAIN, [inspect.getsource(part) for part in (Graph, Masters.build_field, Masters.position, builder)], inspect.getsource(Masters.field) if kind == "SahaDoku" else "")
        if unchanged(f"{MASTERS}/{name}", digest):
            return unreal.load_asset(f"{MASTERS}/{name}")
        material = make(name, MASTERS, unreal.Material, unreal.MaterialFactoryNew())
        edit.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
        builder(material, Graph(material))
        for error in edit.recompile_material(material) or []:
            raise RuntimeError(f"{name}: {error}")
        stamp(material, digest)
        unreal.log(f"AKTARILDI ana malzeme: {name}")
        return material

    def duct(self, material, g):
        """Hava kanalı: hareketli modelin içine dolaylı ışığın gölgesi düşmez, bu yüzden kanal düz beyaz bir levha gibi görünür. İçerisi ağızdan uzaklaştıkça kararır.
        Kararmanın hızı görsel seçimdir."""
        place, facing = self.position(g)
        stain = g.code(STAIN, 2, P=place, N=facing, Leke=g.texture_object("Leke", self.shared["T_Leke"], "veri"))
        deep = g.code("return saturate((Agiz - P.x) / max(Boy, 1));", 1, P=place, Agiz=g.scalar("Agiz", 300), Boy=g.scalar("Boy", 300))
        g.out(g.code("return C.rgb * (0.86 + 0.2 * L.x) * max(0.62 * exp(-6.5 * D), 0.012);", 3, C=g.vector("Renk", (0.6, 0.6, 0.6, 1)), L=stain, D=deep), P.MP_BASE_COLOR)
        g.out(g.scalar("Puruz", 0.5), P.MP_ROUGHNESS)
        g.out(g.code("return 0.4 * exp(-5 * D);", 1, D=deep), P.MP_SPECULAR)
        g.out(g.code("return exp(-4 * D);", 1, D=deep), P.MP_AMBIENT_OCCLUSION)

    def field_textured(self, material, g):
        """Rengi, pürüzü ve kabartması dokudan gelen askerî boya; yıpranması field ile aynıdır."""
        self.field(material, g, True)

    def field(self, material, g, textured=False):
        """Arazide kullanılmış askerî boya: fırçayla atılmış üç renk, güneşte solma, üstte toz, etekte çamur, düşey akıntı, kenarlarda aşınma.
        Lekeler iki boydadır: santimetrelik olanlar yakında, yarım metreden büyük olanlar uzaktan seçilir; yalnız küçükler olunca araç uzaktan tek renk, oyuncak gibi görünür.
        Hepsi gövdenin kendi konumundan hesaplanır, modelin doku koordinatı gerekmez. Oranlar görsel seçimdir."""
        place, facing = self.position(g)
        stain = g.code(STAIN, 2, P=place, N=facing, Leke=g.texture_object("Leke", self.shared["T_Leke"], "veri"))
        # Girinti gölgesi (arac_donat.py köşe rengine yazar): r geniş, g yakın çevre, b yazılırken 0,5 olan ölçek. Rengi olmayan modelde hepsi 1'dir.
        tint = g.node("VertexColor")
        shut = g.code("return pow(saturate(float2(R, G)), log(0.5) / log(clamp(B, 0.05, 0.95)));", 2, R=(tint, "R"), G=(tint, "G"), B=(tint, "B"))
        noise = """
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
float3 p = P * 0.01 + 40;  // m; karma işlevi artı bölgede kalsın
"""
        egzoz = g.vector("Egzoz", (0, 0, -10000, 1))
        # x: toz, y: çamur, z: çıplak metal, w: akıntı
        marks = g.code(noise + """
float z = P.z * 0.01, up = saturate(N.z), side = saturate(1 - abs(N.z) * 1.3), mix = L.x * 0.6 + L.y * 0.4;
float low = saturate(1 - z / max(Yukseklik, 0.01));
float nook = 1 - A.y;  // köşelerde toz ve çamur birikir
float big = f.n(p * 0.9 + 5) * 0.6 + f.n(p * 2.4 + 9) * 0.4;                                    // uzaktan seçilen öbek
float dust = saturate(Toz * (up * up * smoothstep(0.28, 0.68, mix * 0.5 + big * 0.5) * 1.5 + low * 0.9 + 0.30 * big + nook * (0.25 + 0.9 * up) * (0.5 + mix)));
float mud = Camur * smoothstep(0.02, 0.22, mix * 0.55 + big * 0.35 + f.n(p * 6) * 0.2 - 0.20 - 0.40 * saturate(z / max(Yukseklik, 0.01)));
// Kenar: normalin birim uzunlukta ne kadar döndüğü (1/cm). Kırılmış kenarda yüksek, namlu gibi iri silindirde düşüktür.
float bend = length(fwidth(V)) / max(length(fwidth(W)), 1e-4);
float edge = smoothstep(0.16, 0.6, bend) * smoothstep(0.35, 0.02, length(fwidth(W)) * 0.12);
float chip = edge * smoothstep(0.50, 0.66, L.y * 0.5 + f.n(p * 38) * 0.5) * Asinma + smoothstep(0.83, 0.9, f.n(p * 23) * 0.6 + L.y * 0.4) * Asinma * 0.6;
float along = abs(N.x) > abs(N.y) ? p.y : p.x;
float run = f.n(float3(along * 13, z * 1.1, 3)) * 0.6 + f.n(float3(along * 47, z * 2.3, 9)) * 0.4;
float wide = f.n(float3(along * 3.3, z * 0.55, 17)) * 0.7 + f.n(float3(along * 8.1, z * 0.8, 23)) * 0.3;
float streak = Akinti * side * max(smoothstep(0.5, 0.82, run) * smoothstep(0.2, 0.6, f.n(p * float3(2, 2, 0.8))), 0.75 * smoothstep(0.50, 0.80, wide));
return float4(dust, saturate(mud), saturate(chip * (1 - mud)), saturate(streak));""", 4, P=place, N=facing, L=stain, A=shut, V=g.node("VertexNormalWS"), W=g.node("WorldPosition"), Yukseklik=g.scalar("TozYuksekligi", 0.8),
                       Toz=g.scalar("Toz", 0.4), Camur=g.scalar("Camur", 0.7), Asinma=g.scalar("Asinma", 0.6), Akinti=g.scalar("Akinti", 0.5))
        if textured:
            base = g.code("return T * C.rgb;", 3, T=(g.texture("RenkDoku", self.shared["T_Leke_renk"], "renk"), "RGB"), C=g.vector("Renk", (1, 1, 1, 1)))
            paint, inputs = "float3 c = A.rgb;", {"A": base}
        else:
            second, third = g.vector("Renk2", (0.084, 0.058, 0.037, 1)), g.vector("Renk3", (0.020, 0.022, 0.022, 1))
            paint, inputs = """
float3 q = p * Desen, w = float3(f.n(q * 2.1 + 7), f.n(q * 2.1 + 19), f.n(q * 2.1 + 43)) - 0.5;
q += w * 0.55;
float a = f.n(q) * 0.72 + f.n(q * 2.2 + 5) * 0.28, b = f.n(q + 61.7) * 0.72 + f.n(q * 2.3 + 27) * 0.28;
float3 c = lerp(A.rgb, B.rgb, smoothstep(0.525, 0.555, a) * BA);
c = lerp(c, K.rgb, smoothstep(0.600, 0.630, b) * KA);""", {"A": g.vector("Renk", (0.067, 0.080, 0.047, 1)), "B": second, "BA": (second, "A"), "KA": (third, "A"), "K": third, "Desen": g.scalar("Desen", 0.62)}
        g.out(g.code(noise + paint + """
// Güneş ve yıkama boyayı yer yer soldurur.
float fade = f.n(p * 0.8) * 0.45 + f.n(p * 3.1) * 0.3 + L.y * 0.25, grey = dot(c, float3(0.3, 0.59, 0.11));
c = lerp(c, lerp(c, grey.xxx, 0.35) * 1.45 + 0.006, smoothstep(0.35, 0.8, fade) * (0.35 + 0.35 * saturate(N.z)));
c *= lerp(0.80, 1.10, L.x) * lerp(0.70, 1.18, f.n(p * 0.55 + 31));
// Yağ, is ve ayak izi: üst yüzeylerde yarım metrelik koyu öbekler.
c *= 1 - 0.55 * saturate(N.z * 1.6 - 0.5) * smoothstep(0.52, 0.76, f.n(p * 1.6 + 11) * 0.6 + f.n(p * 4.7 + 3) * 0.25 + L.x * 0.15);
c = lerp(c, c * 0.45 + Pas.rgb * 0.10, M.w * 0.85);
c = lerp(c, float3(0.085, 0.072, 0.062), M.z);
c = lerp(c, T.rgb * (0.80 + 0.45 * L.y), M.x * 0.8);
c = lerp(c, T.rgb * lerp(0.34, 0.66, L.y), M.y * 0.92);
// Egzozun çevresindeki is: yeri xyz, yayılması w (cm).
c = lerp(c, 0.018, 0.85 * exp(-dot(P - E.xyz, P - E.xyz) / (E.w * E.w)) * (0.55 + 0.45 * L.x));
return c * lerp(0.42, 1, S.x) * lerp(0.55, 1, S.y);""", 3, P=place, N=facing, L=stain, M=marks, S=shut, T=g.vector("TozRengi", (0.24, 0.19, 0.13, 1)), E=(egzoz, "RGBA"), Pas=g.vector("Pas", (0.20, 0.085, 0.035, 1)), **inputs), P.MP_BASE_COLOR)
        rough = (g.texture("PuruzDoku", self.shared["T_Leke"], "veri"), "R") if textured else g.scalar("Puruz", 0.62)
        g.out(g.code("return saturate(lerp(lerp(R + (L.x - 0.5) * 0.22 - M.w * 0.08, 0.40, M.z), 0.93, max(M.x * 0.85, M.y)));", 1, R=rough, L=stain, M=marks), P.MP_ROUGHNESS)
        g.out(g.code("return M.z * 0.75 * (1 - M.x);", 1, M=marks), P.MP_METALLIC)
        g.out(g.code("return R * S.x;", 1, R=g.scalar("Yansima", 0.4), S=shut), P.MP_SPECULAR)
        g.out(g.code("return S.x * S.y;", 1, S=shut), P.MP_AMBIENT_OCCLUSION)
        # Kuru çamur kabarıktır: tanenin gücü çamurla artar. Üstte basılan yüzey kaymaz kaplamadır.
        grain, own = SURFACE.replace("g * Guc", "g * Guc * (1 + 5 * M.y + M.x + 1.6 * smoothstep(0.8, 0.95, N.z))"), {}
        if textured:
            grain = grain.replace("return float3(", "return normalize(float3(D.xy * DG * (1 - 0.6 * M.y) + ").replace(", 1);", ", D.z));")
            own = {"D": (g.texture("NormalDoku", self.shared["T_Tane"], "normal"), "RGB"), "DG": g.scalar("NormalGuc", 1)}
        g.out(g.code(grain, 3, P=place, N=facing, M=marks, **own, Tane=g.texture_object("Tane", self.shared["T_Tane"], "normal"),
                     Sik=g.scalar("TaneSiklik", 10), Guc=g.scalar("TaneGuc", 0.3)), P.MP_NORMAL)

    def glass(self, material, g, kind, features):
        material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_THIN_TRANSLUCENT)
        material.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        material.set_editor_property("two_sided", "Cift" in features)
        place, facing = self.position(g)
        stain = g.code(STAIN, 2, P=place, N=facing, Leke=g.texture_object("Leke", self.shared["T_Leke"], "veri"))
        dirt = g.scalar("Kir", 0.3)
        g.out(g.vector("Renk", (0.02, 0.02, 0.02, 1)), P.MP_BASE_COLOR)
        g.out(g.code("return saturate(R + Kir * L.y * 0.08);", 1, R=g.scalar("Puruz", 0.03), L=stain, Kir=dirt), P.MP_ROUGHNESS)
        g.out(g.scalar("Yansima", 0.5), P.MP_SPECULAR)
        # Camın üstündeki toz: ince, düzensiz bir örtü.
        g.out(g.code("return saturate(O + Kir * 0.10 * smoothstep(0.35, 0.9, L.x) * (0.4 + L.y));", 1, O=g.scalar("Ortme", 0), L=stain, Kir=dirt), P.MP_OPACITY)
        g.node("ThinTranslucentMaterialOutput", {"TransmittanceColor": g.code("return C.rgb;", 3, C=g.vector("Gecirgenlik", (0.8, 0.8, 0.8, 1)))})
        if "I" in features:
            self.glow(g, place)

    def screen(self, material, g, kind, features):
        """Gösterge camı: resim ışır, camın kendi yansıması vardır. Resmi oyun sırasında gösterge çizici değiştirir."""
        sample = g.texture("Resim", self.shared["T_Leke_renk"], "renk")
        g.out(g.code("return float3(0.004, 0.004, 0.005);", 3), P.MP_BASE_COLOR)
        g.out(g.scalar("Puruz", 0.14), P.MP_ROUGHNESS)
        # Uyum: pozlamanın çarpanı. Göz ekrana bakınca ona uyar; bu yüzden ekran gündüz büsbütün kararmaz, gece kamaştırmaz.
        g.out(g.code("return T * Y * clamp(G, 0.45 / Uyum, 1.3 / Uyum);", 3, T=(sample, "RGB"), G=g.scalar("IsikGucu", 600), Y=g.scalar("Yanma", 1), Uyum=g.node("EyeAdaptation")), P.MP_EMISSIVE_COLOR)

    def mirror(self, material, g, kind, features):
        """Geriyi gösteren ayna. Camın yönü, gözden gelen ışını geriye yollayacak biçimde hesaplanır; yan aynalar hafif dışbükeydir."""
        material.set_editor_property("tangent_space_normal", False)
        place, facing = self.position(g)
        # Olcek sıfır değilse cam ayrı bir parçadır: P kendi içindeki yerdir, gövdedeki yeri ortasından bulunur.
        code = """
float3 side = P.y < -20 ? Sol.xyz : P.y > 20 ? Sag.xyz : Orta.xyz;
float outer = abs(side.y) > 20 ? 1 : 0;
float3 bend = Olcek.y > 0 ? P * Olcek.xyz : P - side;
float3 back = normalize(float3(-1, 0.10 * outer * sign(side.y), -0.02));
float3 n = normalize(normalize(Goz.xyz - side) + back);
n = normalize(n + (bend - n * dot(bend, n)) / lerp(700, 140, outer));
return normalize(n.x * X.xyz + n.y * Y.xyz + n.z * Z.xyz);"""
        zero = (0, 0, 0, 0)
        g.out(g.code(code, 3, P=place, Sol=g.vector("Sol", (100, -90, 100, 0)), Orta=g.vector("Orta", (50, 0, 120, 0)), Sag=g.vector("Sag", (100, 90, 100, 0)), Goz=g.vector("Goz", (0, 0, 120, 0)),
                     Olcek=g.vector("Olcek", zero), X=g.vector("Ileri", (1, 0, 0, 0)), Y=g.vector("Yana", (0, 1, 0, 0)), Z=g.vector("Yukari", (0, 0, 1, 0))), P.MP_NORMAL)
        g.out(g.vector("Renk", (0.86, 0.87, 0.88, 1)), P.MP_BASE_COLOR)
        g.out(g.scalar("Metal", 1), P.MP_METALLIC)
        g.out(g.scalar("Puruz", 0), P.MP_ROUGHNESS)

    def head_up(self, material, g, kind, features):
        """Baş üstü gösterge camı. Resim camın üstünde değil sonsuzdadır: yeri, bakış yönünün gövdeye göre açısından bulunur."""
        material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        material.set_editor_property("two_sided", True)
        view = g.node("Transform", {"": g.node("CameraVectorWS")})
        view.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
        view.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
        where = g.code("float3 d = -(V.x * X.xyz + V.y * Y.xyz + V.z * Z.xyz);\nreturn float2(0.5 + degrees(atan2(d.y, d.x)) / Aci, 0.5 - degrees(atan2(d.z, length(d.xy))) / Aci);", 2, V=view, Aci=g.scalar("Aci", 20),
                       X=g.vector("Ileri", (1, 0, 0, 0)), Y=g.vector("Yana", (0, 1, 0, 0)), Z=g.vector("Yukari", (0, 0, 1, 0)))  # camın kendi eksenlerinin gövdedeki yönü
        sample = g.texture("Resim", self.shared["T_Leke_renk"], "renk")
        if not edit.connect_material_expressions(where, "", sample, "UVs"):
            raise RuntimeError("bas ustu gosterge: doku yeri baglanamadi")
        g.out(g.code("return (T * 1.6 + float3(0.004, 0.010, 0.006)) * Y / max(Uyum, 1e-6);", 3, T=(sample, "RGB"), Y=g.scalar("Yanma", 1), Uyum=g.node("EyeAdaptation")), P.MP_EMISSIVE_COLOR)

    def flame(self, material, g, kind, features):
        """Art yakıcı alevi ve arkasındaki sıcak hava. Bir kutunun içinde hacim olarak hesaplanır: bakış ışını kutunun içinden adım adım
        geçer, her adımda alevin oradaki parlaklığı toplanır. Kutunun arka yüzleri çizilir; böylece kamera kutunun içindeyken de görünür.
        Uzunluklar cm. Alevin biçimi görsel tahmindir, ölçüm değildir."""
        material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        material.set_editor_property("two_sided", True)
        material.set_editor_property("disable_depth_test", True)  # derinlik aşağıda, ışının üstünde karşılaştırılır
        material.set_editor_property("refraction_method", unreal.RefractionMode.RM_2D_OFFSET)
        eye = g.node("TransformPosition", {"": g.node("CameraPositionWS")})
        eye.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
        eye.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        shared = {"P": g.node("LocalPosition"), "C": eye, "Olcek": g.vector("Olcek", (10, 2, 2, 0)), "Taraf": g.node("TwoSidedSign"), "SD": g.node("SceneDepth"), "PD": g.node("PixelDepth"),
                  "Icerisi": g.scalar("Icerisi", 100), "Yari": g.scalar("Yari", 45), "Boy": g.scalar("Boy", 600), "Zaman": g.node("Time")}
        # Işının kutuya girdiği ve çıktığı (veya bir cisme çarptığı) yer.
        ray = """
if (Taraf > 0) return 0;
float3 a = C * Olcek.xyz, b = P * Olcek.xyz, h = 50 * Olcek.xyz, d = b - a;
float whole = length(d);
d /= whole;
float3 t1 = (-h - a) / d, t2 = (h - a) / d, lo = min(t1, t2);
float from = max(0, max(lo.x, max(lo.y, lo.z))), to = min(whole, whole * SD / max(PD, 1));
if (to <= from) return 0;
float mouth = h.x - Icerisi;
"""
        fire = """
// Alevin bittiği yerden sonrası boş yere hesaplanmaz.
float end = (mouth - Boy - a.x) / d.x;
if (d.x < 0) to = min(to, max(end, from)); else from = max(from, min(end, to));
if (Ac <= 0 || to <= from) return 0;
const int N = 40;
float dt = (to - from) / N, shake = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + 5.588238 * View.StateFrameIndexMod8, float2(0.06711056, 0.00583715))));
float3 sum = 0;
for (int i = 0; i < N; ++i)
{
    float3 p = a + d * (from + (i + shake) * dt);
    float s = mouth - p.x, r = length(p.yz), u = saturate(s / Boy), x = max(s, 0) / Yari;
    // Çalkantı: akışla geriye kayan, uzaklaştıkça büyüyen dalgalar.
    float turn = atan2(p.z, p.y);
    float churn = sin(x * 2.3 - Zaman * 63 + 2 * turn) * 0.45 + sin(x * 4.1 - Zaman * 97 - 3 * turn + 1.7) * 0.3 + sin(x * 7.9 - Zaman * 151 + 5 * turn) * 0.25;
    float cell = x * Yari / Aralik, bulge = 1 - 0.13 * cos(cell * 6.2832) * exp(-x * 0.18);
    float q = r / (Yari * (s < 0 ? 1.05 : bulge * (1 - 0.45 * u * u)) * (1 + (0.03 + 0.30 * u) * churn));
    float fade = pow(1 - u, 1.6) * smoothstep(-Icerisi, -Icerisi * 0.6, s);
    float core = exp(-q * q * 2.6), skin = exp(-pow((q - 0.86) / 0.24, 2));
    // Şok halkaları: her gözün ortasında ince parlak disk, önünde ve arkasında sivrilen koni.
    float c = abs(frac(cell) - 0.5) * 2;
    float shock = s < 0 ? 0 : (exp(-pow(c / 0.16, 2)) * exp(-pow(q / 0.42, 2)) * 2.4 + saturate(1 - c - q * 1.5) * 0.9) * exp(-cell * 0.42) * saturate(cell * 4);
    float hot = s < 0 ? 1 : exp(-x * 0.55);
    float3 glow = core * lerp(float3(0.30, 0.16, 0.42), float3(1.0, 0.60, 0.30), hot) * (0.35 + 1.3 * hot)
                + skin * lerp(float3(1.0, 0.24, 0.04), float3(1.0, 0.40, 0.14), hot) * 0.75
                + shock * float3(1.0, 0.72, 0.52) * 1.6;
    sum += glow * fade * (0.9 + 0.2 * churn);
}
return sum * dt / (2 * Yari) * Ac * min(Guc, 7 / max(Uyum, 1e-6));"""
        g.out(g.code(ray + fire, 3, **shared, Aralik=g.scalar("Aralik", 115), Ac=g.scalar("Ac", 1), Guc=g.scalar("Guc", 20000), Uyum=g.node("EyeAdaptation")), P.MP_EMISSIVE_COLOR)
        # Sıcak hava: ışının eksene en yakın geçtiği yerdeki akış, arkasındaki görüntüyü titretir.
        haze = """
float2 flat = d.yz;
float t = clamp(-dot(a.yz, flat) / max(dot(flat, flat), 1e-4), from, to);
float3 p = a + d * t;
float s = mouth - p.x, u = saturate(s / (2 * h.x - Icerisi)), wide = Yari * (1.1 + 1.0 * u), q = length(p.yz) / wide;
float mask = exp(-q * q * 1.6) * saturate(s / Yari) * pow(1 - u, 1.2) * saturate((to - from) / Yari - 0.3) * Sicaklik;
float2 w = float2(s / Yari, dot(p.yz, float2(0.7, 0.7)) / Yari);
float2 wave = float2(sin(w.x * 5.1 - Zaman * 57 + w.y * 6.3) + 0.6 * sin(w.x * 11.7 - Zaman * 83 - w.y * 9.1), sin(w.x * 6.7 - Zaman * 49 - w.y * 7.7 + 2) + 0.6 * sin(w.x * 13.3 - Zaman * 91 + w.y * 5.9));
return wave * mask * 0.0055;  // kırılma açısı uzaklıkla değişmez"""
        g.out(g.code(ray + haze, 2, **shared, Sicaklik=g.scalar("Sicaklik", 0)), P.MP_REFRACTION)
        g.out(g.scalar("Saydamlik", 1), P.MP_OPACITY)


# --- Modelin malzemeleri ---

def rules_for(slot):
    """materials.json'daki desenlerden uyanların birleşimi; aşağıdaki yukarıdakini ezer."""
    merged = {}
    for pattern, values in RULES["rules"].items():
        if any(fnmatch.fnmatchcase(slot, part) for part in pattern.split("|")):
            merged.update(values)
    return merged


def wanted_textures(table):
    wanted = set()
    for data in table.values():
        for key, purpose in (("color_texture", "renk"), ("roughness_texture", "veri"), ("normal_texture", "normal"), ("emission_texture", "renk")):
            if data.get(key):
                wanted.add((data[key], purpose))
    return wanted


def transmittance(color, alpha):
    peak, low = max(color), min(color)
    saturation = (peak - low) / peak if peak > 0 else 0
    return [(1 - alpha) * (1 - saturation + saturation * c / peak if peak > 0 else 1) for c in color]


def build_instance(folder, slot, data, textures, masters, dirt):
    data = {**data, **rules_for(slot)}
    scalars, vectors, images = {"Kir": dirt * data.get("dirt", 1)}, {}, {}
    glows = data["emission_strength"] > 0 or data.get("lamp", False)
    if data.get("mirror"):
        kind, features, scalars = "Ayna", (), {}
    elif data["emission_texture"]:
        kind, features = "Ekran", ()
        images["Resim"] = textures[data["emission_texture"], "renk"]
        scalars |= {"IsikGucu": data.get("glow", 600), "Puruz": data["roughness"]}
        scalars.pop("Kir")
    elif data["alpha"] < 1 and not data["alpha_texture"]:
        kind, features = "Cam", [f for f, on in (("I", glows), ("Cift", data.get("two_sided", True))) if on]
        vectors |= {"Gecirgenlik": transmittance(data["color"], data["alpha"]), "Renk": [c * 0.3 for c in data["color"]]}
        scalars |= {"Puruz": data["roughness"], "Yansima": data["specular"], "Ortme": data.get("cover", 0)}
    elif data.get("duct"):
        kind, features, vectors["Renk"] = "Kanal", (), data["color"]
        scalars = {"Agiz": data["duct"][0], "Boy": data["duct"][1], "Puruz": data["roughness"]}
    elif data.get("field"):
        # field: sahada kullanılmış askerî boya; camo: ikinci ve üçüncü renk, pattern_per_m: desenin sıklığı.
        kind, features, per_m = "SahaDoku" if data["color_texture"] else "Saha", (), data.get("grain_per_m") or 420
        camo = data.get("camo", [])
        vectors |= {"Renk": data["color"], "TozRengi": data.get("dust_color", [0.24, 0.19, 0.13]), "Egzoz": data.get("soot", [0, 0, -10000, 1])}
        for slot_name, index in (("Renk2", 0), ("Renk3", 1)):
            vectors[slot_name] = [*camo[index], 1] if len(camo) > index else [0, 0, 0, 0]
        scalars = {"Puruz": data["roughness"], "Toz": data.get("dust", 0.4), "TozYuksekligi": data.get("dust_height_m", 0.8), "Camur": data.get("mud", 0.7), "Asinma": data.get("wear", 0.6),
                   "Akinti": data.get("streaks", 0.5), "Desen": data.get("pattern_per_m", 0.62), "TaneSiklik": per_m / 50, "TaneGuc": min(1.2, data.get("grain_strength", 0.12) * 1.1)}
        if data["color_texture"]:
            vectors = {"Renk": data.get("tint", [1, 1, 1]), "TozRengi": vectors["TozRengi"], "Egzoz": vectors["Egzoz"]}
            images["RenkDoku"] = textures[data["color_texture"], "renk"]
            if data["roughness_texture"]:
                images["PuruzDoku"] = textures[data["roughness_texture"], "veri"]
            if data.get("normal_texture"):
                images["NormalDoku"] = textures[data["normal_texture"], "normal"]
                scalars["NormalGuc"] = data.get("normal_strength", 1)
            for unused in ("Puruz", "Desen"):
                scalars.pop(unused)
    else:
        kind = "Ten" if data["skin"] else "Cila" if data["coat"] >= 0.2 else "Yuzey"
        grain = data.get("grain_per_m") and not data.get("normal_texture")
        features = [f for f, on in (("R", data["color_texture"]), ("P", data["roughness_texture"]), ("N", data.get("normal_texture")),
                                    ("T", grain or data["flakes"]), ("I", glows), ("Maske", data["alpha_texture"])) if on]
        vectors["Renk"] = [1, 1, 1] if data["color_texture"] else data["color"]
        if "tint" in data:
            vectors["Renk"] = data["tint"]
        scalars |= {"Metal": data["metallic"], "Yansima": data["specular"], "Toz": data.get("dust", 0), "TozYuksekligi": data.get("dust_height_m", 0.6)}
        if data["roughness_texture"]:
            images["PuruzDoku"] = textures[data["roughness_texture"], "veri"]
        else:
            scalars["Puruz"] = data["roughness"]
        if data["color_texture"]:
            images["RenkDoku"] = textures[data["color_texture"], "renk"]
        if data.get("normal_texture"):
            images["NormalDoku"] = textures[data["normal_texture"], "normal"]
            scalars["NormalGuc"] = data.get("normal_strength", 1)
        elif "T" in features:
            woven = data["sheen"] > 0 or data.get("woven", False)
            images["Tane"] = masters.shared["T_Kumas" if woven else "T_Tane"]
            # Bir doku karesinde 32 iplik ya da yaklaşık 50 pütür vardır.
            per_m = data.get("grain_per_m", 900)
            scalars |= {"TaneSiklik": per_m / (32 if woven else 50), "TaneGuc": min(1.2, data.get("grain_strength", 0.12) * 1.1)}
        if kind == "Cila":
            scalars |= {"Cila": data["coat"], "CilaPuruz": data["coat_roughness"]}
    if glows and kind not in ("Ekran", "Ayna"):
        vectors["IsikRengi"] = data.get("glow_color", data["emission"])
        vectors["Yanma"] = [0, 0, 0] if data.get("lamp") else [1, 1, 1]
        scalars["IsikGucu"] = data.get("glow", data["emission_strength"])
        if "glow_cap" in data:
            scalars["IsikTavani"] = data["glow_cap"]

    name = "MI_" + slot[2:] if slot.startswith("M_") else "MI_" + slot
    parent = masters.get(kind, features)
    digest = signature(library.get_metadata_tag(parent, "Ozet"), parent.get_name(), sorted(scalars.items()), sorted((k, tuple(v)) for k, v in vectors.items()), sorted((k, v.get_name()) for k, v in images.items()))
    if unchanged(f"{folder}/{name}", digest):
        return unreal.load_asset(f"{folder}/{name}")
    instance = make(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    edit.set_material_instance_parent(instance, parent)
    for name, value in scalars.items():
        edit.set_material_instance_scalar_parameter_value(instance, name, float(value))
    for name, value in vectors.items():
        edit.set_material_instance_vector_parameter_value(instance, name, unreal.LinearColor(*value[:3], value[3] if len(value) > 3 else 1))
    for name, value in images.items():
        edit.set_material_instance_texture_parameter_value(instance, name, value)
    stamp(instance, digest)
    return instance


def panel(masters):
    """Modelde yeri olmayan ekranların çerçevesi."""
    data = {"color": [0.012, 0.012, 0.013], "metallic": 0, "roughness": 0.3, "specular": 0.5, "coat": 0, "alpha": 1, "skin": False, "flakes": False, "sheen": 0,
            "emission_strength": 0, "color_texture": "", "roughness_texture": "", "emission_texture": "", "alpha_texture": ""}
    return build_instance(MASTERS, "M_Pano", data, {}, masters, 0.1)


def dress(mesh, table, masters, textures, dirt):
    """İskeletli modelin malzeme yuvalarını doldurur, bir yuva değiştiyse True döner."""
    before = [slot.material_interface for slot in mesh.materials]
    folder = mesh.get_path_name().rsplit("/", 1)[0]
    slots, missing = [], []
    masters.morphs = bool(mesh.get_all_morph_target_names())
    for slot in mesh.materials:
        name = str(slot.material_slot_name)
        if name in table:
            slot.set_editor_property("material_interface", build_instance(folder, name, table[name], textures, masters, dirt))
        else:
            missing.append(name)
        slots.append(slot)
    masters.morphs = False
    if missing:
        raise RuntimeError(f"{mesh.get_name()}: Blender dosyasında bulunmayan malzemeler: {', '.join(missing)}")
    if [slot.material_interface for slot in slots] == before:
        return False
    mesh.set_editor_property("materials", slots)
    return True


def dress_static(mesh, table, masters, textures):
    """Sabit parçanın malzeme yuvalarını doldurur, bir yuva değiştiyse True döner."""
    folder, changed = mesh.get_path_name().rsplit("/", 1)[0], False
    for index, slot in enumerate(mesh.static_materials):
        look = build_instance(folder, str(slot.material_slot_name), table[str(slot.material_slot_name)], textures, masters, 0)
        if slot.material_interface != look:
            mesh.set_material(index, look)
            changed = True
    return changed


def fixed_texture(file):
    """Kodun adıyla açtığı doku: adı değişmez, içeriği değişince yeniden alınır."""
    name = os.path.splitext(os.path.basename(file))[0]
    with open(file, "rb") as f:
        digest = hashlib.md5(f.read()).hexdigest()
    if unchanged(f"{MASTERS}/{name}", digest):
        return
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = file, MASTERS, name
    task.automated, task.save, task.replace_existing = True, True, True
    tools.import_asset_tasks([task])
    texture = unreal.load_asset(f"{MASTERS}/{name}")
    texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    stamp(texture, digest)


def shared_assets(folder):
    """Ana malzemelerin varsayılan dokuları ve ten profili."""
    files = {name: f"{folder}/{name}.png" for name in ("T_Tane", "T_Kumas", "T_Leke", "T_Duman")}
    found = import_textures({(files["T_Tane"], "normal"), (files["T_Kumas"], "normal"), (files["T_Leke"], "veri"), (files["T_Leke"], "renk"), (files["T_Duman"], "veri")})
    shared = {os.path.splitext(os.path.basename(path))[0] + ("_renk" if purpose == "renk" else ""): asset for (path, purpose), asset in found.items()}
    fixed_texture(f"{folder}/T_Harita.png")
    path = MASTERS + "/SSP_Ten"
    shared["ten"] = unreal.load_asset(path) if library.does_asset_exist(path) else tools.create_asset("SSP_Ten", MASTERS, unreal.SubsurfaceProfile, unreal.SubsurfaceProfileFactory())
    # Hazır profil güneşte burnu ve boynu kıpkırmızı gösterir; ışığın ten içinde aldığı yol kısaltılır.
    settings = shared["ten"].get_editor_property("settings")
    if abs(settings.get_editor_property("mean_free_path_distance") - 0.8) > 0.001:
        settings.set_editor_property("mean_free_path_distance", 0.8)
        settings.set_editor_property("mean_free_path_color", unreal.LinearColor(1.0, 0.32, 0.16, 1))
        shared["ten"].set_editor_property("settings", settings)
    library.save_asset(path)  # değişmediyse yazılmaz
    return shared
