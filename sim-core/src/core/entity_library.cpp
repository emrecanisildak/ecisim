#include "simcore/entity_library.h"

#include <algorithm>
#include <fstream>
#include <set>

#include "../builtins.h"
#include "definition_builder.h"
#include "field_spec.h"
#include "fit.h"
#include "simcore/motion_model.h"
#include "simcore/registry.h"
#include "simcore/subsystem.h"

namespace simcore {
namespace {

std::string Message(const std::string& file, const std::vector<std::string>& problems) {
    std::string text = file + ":";
    for (const std::string& problem : problems) text += "\n  - " + problem;
    return text;
}

// nlohmann aynı anahtarı iki kez sessizce kabul eder; elle yazılan dosyada bu bir hatadır.
Json ParseFile(const std::filesystem::path& path) {
    std::ifstream stream(path, std::ios::binary);
    if (!stream) throw LoadError(path.generic_string(), {"dosya açılamadı"});
    std::vector<std::set<std::string>> keys;
    std::vector<std::string> duplicates;
    const auto callback = [&](int, Json::parse_event_t event, Json& parsed) {
        if (event == Json::parse_event_t::object_start) keys.emplace_back();
        if (event == Json::parse_event_t::object_end) keys.pop_back();
        if (event == Json::parse_event_t::key && !keys.back().insert(parsed.get<std::string>()).second)
            duplicates.push_back(parsed.get<std::string>() + ": aynı alan iki kez yazılmış");
        return true;
    };
    try {
        Json json = Json::parse(stream, callback);
        if (!duplicates.empty()) throw LoadError(path.generic_string(), duplicates);
        return json;
    } catch (const Json::parse_error& e) {
        throw LoadError(path.generic_string(), {std::string("JSON okunamadı: ") + e.what()});
    }
}

std::string FamilyKey(const std::string& kind) {
    if (kind == "entities") return "motion";
    if (kind == "equipment") return "type";
    return {};
}

}  // namespace

LoadError::LoadError(std::string file, std::vector<std::string> problems)
    : std::runtime_error(Message(file, problems)), file_(std::move(file)), problems_(std::move(problems)) {}

EntityLibrary::EntityLibrary(std::vector<std::filesystem::path> roots) : roots_(std::move(roots)) {
    LinkBuiltIns();
    for (const auto& root : roots_)
        if (!std::filesystem::is_directory(root)) throw std::runtime_error("Veri klasörü yok: " + root.generic_string());
}

EntityLibrary::~EntityLibrary() = default;

std::filesystem::path EntityLibrary::FindFile(const std::filesystem::path& relative) const {
    for (const auto& root : roots_)
        if (std::filesystem::is_regular_file(root / relative)) return root / relative;
    return {};
}

std::vector<std::string> EntityLibrary::List(const std::string& kind) const {
    std::set<std::string> names;
    for (const auto& root : roots_)
        if (std::filesystem::is_directory(root / kind))
            for (const auto& entry : std::filesystem::directory_iterator(root / kind))
                if (entry.path().extension() == ".json") names.insert(entry.path().stem().string());
    return {names.begin(), names.end()};
}

std::shared_ptr<const FieldSpec> EntityLibrary::Fields(const std::string& kind, const std::string& family) const {
    const std::string cache_key = kind + "/" + family;
    if (const auto it = fields_.find(cache_key); it != fields_.end()) return it->second;

    const auto read = [&](const std::string& relative, bool required) -> FieldSpec {
        const auto path = FindFile(relative);
        if (!path.empty()) return ParseFieldList(ParseFile(path), relative);
        if (required) throw LoadError(relative, {"alan listesi yok, '" + kind + "' dosyaları onsuz yüklenmez"});
        return {};
    };
    FieldSpec spec;
    if (kind == "entities" || kind == "equipment") {
        spec = read("fields/" + kind + ".json", true);
        const bool is_entity = kind == "entities";
        FieldSpec extra = read((is_entity ? "fields/motion/" : "fields/equipment/") + family + ".json", is_entity);
        for (auto& field : extra.fields) {
            if (spec.Field(field.first)) throw std::runtime_error(cache_key + ": '" + field.first + "' ortak listede de tanımlı");
            spec.fields.push_back(std::move(field));
        }
    } else {
        spec = read(kind == "fits" ? "fields/fits.json" : "fields/parts/" + kind + ".json", true);
    }
    return fields_[cache_key] = std::make_shared<const FieldSpec>(std::move(spec));
}

DefinitionPtr EntityLibrary::Load(const std::string& kind, const std::string& id) const {
    if (const auto it = cache_.find({kind, id}); it != cache_.end()) return it->second;

    // Zinciri kendisinden en üst ataya doğru oku.
    std::vector<SourceFile> chain;
    std::set<std::string> visited;
    for (std::string next = id; !next.empty();) {
        const std::string name = kind + "/" + next + ".json";
        const auto path = FindFile(name);
        if (path.empty()) {
            const std::string near = ClosestName(next, List(kind));
            const std::string hint = near.empty() ? "" : ", '" + near + "' mi?";
            if (chain.empty()) throw LoadError(name, {"dosya yok" + hint});
            throw LoadError(chain.back().name, {"extends: '" + next + "' yok" + hint});
        }
        if (!visited.insert(next).second) throw LoadError(chain.back().name, {"extends: '" + next + "' zincirde döngü oluşturuyor"});
        chain.push_back({next, name, ParseFile(path)});
        const Json& data = chain.back().data;
        next.clear();
        if (data.is_object() && data.contains("extends")) {
            if (!data.at("extends").is_string()) throw LoadError(name, {"extends: tek bir dosya adı olmalı"});
            next = data.at("extends");
        }
    }
    std::reverse(chain.begin(), chain.end());

    const std::string family_key = FamilyKey(kind);
    std::string family;
    if (!family_key.empty()) {
        const Json& root = chain.front().data;
        if (!root.is_object() || !root.contains(family_key) || !root.at(family_key).is_string())
            throw LoadError(chain.front().name, {family_key + ": zorunlu alan eksik, zincirin en üstündeki dosyada yazılmalı"});
        family = root.at(family_key);
        const bool is_entity = kind == "entities";
        const bool known = is_entity ? Registry<MotionModel>::Instance().Has(family) : Registry<Subsystem>::Instance().Has(family);
        if (!known) {
            const std::string near = ClosestName(family, is_entity ? Registry<MotionModel>::Instance().Names()
                                                                   : Registry<Subsystem>::Instance().Names());
            throw LoadError(chain.front().name, {family_key + ": '" + family + "' kodda kayıtlı değil" +
                                                 (near.empty() ? "" : ", '" + near + "' mi?")});
        }
    }

    const auto spec = Fields(kind, family);
    DefinitionBuilder builder(*spec, family_key);
    for (const SourceFile& file : chain) {
        const auto problems = builder.Check(file, &file == &chain.front());
        if (!problems.empty()) throw LoadError(file.name, problems);
    }

    std::vector<std::string> problems;
    const auto load_part = [&](const std::string& part_kind, const std::string& part_id) -> DefinitionPtr {
        if (FindFile(part_kind + "/" + part_id + ".json").empty()) return nullptr;
        return Load(part_kind, part_id);
    };
    const auto definition = builder.Build(kind, chain, load_part, [&](const std::string& k) { return List(k); }, problems);
    if (!problems.empty()) throw LoadError(chain.back().name, problems);

    if (kind == "entities" && !definition->IsAbstract()) {
        (void)ResolveFit(*definition);  // varsayılan donanım uymuyorsa tür yüklenmez
        // Hareket modeli tutarsız veriyi burada, sahneye konmadan önce bildirir.
        try {
            Registry<MotionModel>::Instance().Create(family)->Configure(*definition);
        } catch (const std::runtime_error& e) {
            throw LoadError(chain.back().name, {e.what()});
        }
    }
    return cache_[{kind, id}] = definition;
}

Fit EntityLibrary::ResolveFit(const Definition& entity, const std::string& fit_name) const {
    simcore::Fit fit;
    const auto set = [&](const Json& list) {
        for (const Json& item : list) {
            const std::string mount = item.at("mount"), equipment = item.at("equipment");
            const auto it = std::find_if(fit.begin(), fit.end(), [&](const FitItem& f) { return f.mount == mount; });
            if (it != fit.end()) it->equipment = equipment;
            else fit.push_back({mount, equipment});
        }
    };
    if (entity.Has("fit")) set(entity.At("fit"));

    std::vector<std::string> problems;
    if (!fit_name.empty()) {
        const DefinitionPtr file = Load("fits", fit_name);
        if (file->Has("empty_mounts"))
            for (const std::string mount : file->At("empty_mounts"))
                if (std::erase_if(fit, [&](const FitItem& f) { return IsOnMount(f.mount, mount); }) == 0)
                    problems.push_back("empty_mounts: '" + entity.Id() + "' türünde '" + mount + "' zaten boş");
        if (file->Has("fit")) set(file->At("fit"));
    }

    // Taşıyan nokta, üstündekinden önce takılır.
    std::stable_sort(fit.begin(), fit.end(), [](const FitItem& a, const FitItem& b) {
        return std::count(a.mount.begin(), a.mount.end(), '/') < std::count(b.mount.begin(), b.mount.end(), '/');
    });
    std::vector<MountPoint> mounts = MountsOf(entity);
    std::vector<FittedItem> fitted;
    for (const FitItem& item : fit) {
        const DefinitionPtr equipment = Equipment(item.equipment);
        const std::string why = WhyNotFit(mounts, fitted, item.mount, *equipment);
        if (!why.empty()) {
            problems.push_back("fit." + item.mount + ": '" + item.equipment + "' takılamaz: " + why);
            continue;
        }
        fitted.push_back({item.mount, equipment->Number("mass_kg")});
        const auto parent = std::find_if(mounts.begin(), mounts.end(), [&](const auto& m) { return m.name == item.mount; });
        const MountPoint parent_copy = *parent;
        for (MountPoint& child : MountsOf(*equipment, &parent_copy)) mounts.push_back(std::move(child));
    }
    if (const std::string why = PayloadProblem(entity, fitted); !why.empty()) problems.push_back("fit: " + why);
    if (!problems.empty()) {
        const std::string file = fit_name.empty() ? "entities/" + entity.Id() + ".json" : "fits/" + fit_name + ".json";
        throw LoadError(file, problems);
    }
    return fit;
}

}  // namespace simcore
