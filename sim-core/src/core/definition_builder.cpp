#include "definition_builder.h"

#include <algorithm>
#include <cmath>
#include <sstream>

namespace simcore {
namespace {

using Type = FieldSpec::Type;

std::string Join(const std::string& path, const std::string& name) { return path.empty() ? name : path + "." + name; }

std::vector<std::string> Split(const std::string& path) {
    std::vector<std::string> parts;
    std::istringstream stream(path);
    for (std::string part; std::getline(stream, part, '.');) parts.push_back(part);
    return parts;
}

// prefix, path'in kendisi veya üst alanı mı?
bool Covers(const std::string& prefix, const std::string& path) {
    return path == prefix || (path.size() > prefix.size() && path[prefix.size()] == '.' &&
                              path.compare(0, prefix.size(), prefix) == 0);
}

// Desen ile yoldan biri diğerinin başlangıcıysa eşleşir; desende `*` herhangi bir öğedir.
bool Touches(const std::string& pattern, const std::string& path) {
    const auto a = Split(pattern), b = Split(path);
    for (std::size_t i = 0; i < std::min(a.size(), b.size()); ++i)
        if (a[i] != "*" && a[i] != b[i]) return false;
    return true;
}

std::string Text(double value) {
    std::ostringstream stream;
    stream << value;
    return stream.str();
}

Json* FindItem(Json& list, const std::string& key, const std::string& name) {
    for (Json& item : list)
        if (item.at(key) == name) return &item;
    return nullptr;
}

const std::vector<std::string> kStatusNames{"measured", "published", "estimated"};

class Checker {
public:
    explicit Checker(std::vector<std::string>& problems) : problems_(problems) {}

    void Object(const FieldSpec& spec, const Json& value, const std::string& path,
                const std::vector<std::string>& reserved = {}) {
        if (!value.is_object()) return Fail(path, "nesne olmalı");
        for (const auto& [name, child] : value.items()) {
            if (std::find(reserved.begin(), reserved.end(), name) != reserved.end()) continue;
            if (const FieldSpec* field = spec.Field(name)) {
                Value(*field, child, Join(path, name));
                continue;
            }
            std::vector<std::string> known = reserved;
            for (const auto& field : spec.fields) known.push_back(field.first);
            const std::string near = ClosestName(name, known);
            Fail(Join(path, name), "bilinmeyen alan" + (near.empty() ? "" : ", '" + near + "' mi demek istediniz?"));
        }
    }

    void Value(const FieldSpec& spec, const Json& value, const std::string& path) {
        switch (spec.type) {
            case Type::Number: return Number(spec, value, path);
            case Type::Bool:
                if (!value.is_boolean()) Fail(path, "true veya false olmalı");
                return;
            case Type::Text: return TextValue(spec, value, path);
            case Type::Names:
                if (!value.is_array() || !std::all_of(value.begin(), value.end(), [](const Json& v) { return v.is_string(); }))
                    Fail(path, "metin listesi olmalı");
                return;
            case Type::Numbers:
                if (!value.is_array()) return Fail(path, "sayı dizisi olmalı");
                if (spec.size && value.size() != spec.size) Fail(path, std::to_string(spec.size) + " sayı olmalı");
                for (const Json& number : value) Number(spec, number, path);
                return;
            case Type::Table: return Table(spec, value, path);
            case Type::Object: return Object(spec, value, path);
            case Type::List: return List(spec, value, path);
            case Type::Grid: return Grid(spec, value, path);
            case Type::Part:
                if (!value.is_string() || !IsValidName(value.get<std::string>()))
                    Fail(path, "'" + spec.part + "' klasöründeki bir dosyanın adı olmalı");
                return;
        }
    }

private:
    void Fail(const std::string& path, const std::string& why) { problems_.push_back((path.empty() ? "dosya" : path) + ": " + why); }

    void Number(const FieldSpec& spec, const Json& value, const std::string& path) {
        if (!value.is_number()) return Fail(path, "sayı olmalı");
        const double number = value.get<double>();
        const std::string unit = spec.unit.empty() ? "" : " " + spec.unit;
        if (!std::isfinite(number)) Fail(path, "sonlu bir sayı olmalı");
        if (spec.min && number < *spec.min) Fail(path, Text(number) + unit + " çok küçük, en az " + Text(*spec.min) + unit);
        if (spec.max && number > *spec.max) Fail(path, Text(number) + unit + " çok büyük, en çok " + Text(*spec.max) + unit);
    }

    void TextValue(const FieldSpec& spec, const Json& value, const std::string& path) {
        if (!value.is_string()) return Fail(path, "metin olmalı");
        const std::string text = value;
        if (spec.options.empty() || std::find(spec.options.begin(), spec.options.end(), text) != spec.options.end()) return;
        const std::string near = ClosestName(text, spec.options);
        std::string all;
        for (const std::string& option : spec.options) all += (all.empty() ? "" : ", ") + option;
        Fail(path, "'" + text + "' geçerli değil (" + all + ")" + (near.empty() ? "" : ", '" + near + "' mi?"));
    }

    void Table(const FieldSpec& spec, const Json& value, const std::string& path) {
        if (!value.is_array() || value.size() < 2) return Fail(path, "en az iki satırlı tablo olmalı");
        double previous = -std::numeric_limits<double>::infinity();
        for (const Json& row : value) {
            if (!row.is_array() || row.size() != spec.columns ||
                !std::all_of(row.begin(), row.end(), [](const Json& v) { return v.is_number(); }))
                return Fail(path, "her satır " + std::to_string(spec.columns) + " sayı olmalı");
            if (row[0].get<double>() <= previous) return Fail(path, "ilk sütun artan sırada olmalı");
            previous = row[0].get<double>();
        }
    }

    // {"inputs": [adlar], "points": [her girdinin noktaları], "values": iç içe dizi, dıştan içe girdi sırasıyla}
    void Grid(const FieldSpec& spec, const Json& value, const std::string& path) {
        if (!value.is_object() || value.size() != 3 || !value.contains("inputs") || !value.contains("points") || !value.contains("values"))
            return Fail(path, "yalnızca 'inputs', 'points' ve 'values' alanları olmalı");
        const Json& inputs = value.at("inputs");
        const Json& points = value.at("points");
        if (!inputs.is_array() || inputs.empty() || inputs.size() > 3 ||
            !std::all_of(inputs.begin(), inputs.end(), [](const Json& v) { return v.is_string(); }))
            return Fail(path + ".inputs", "1-3 girdi adı olmalı");
        if (!spec.options.empty() && inputs.get<std::vector<std::string>>() != spec.options) {
            std::string expected;
            for (const std::string& name : spec.options) expected += (expected.empty() ? "" : ", ") + name;
            return Fail(path + ".inputs", "girdiler sırasıyla şunlar olmalı: " + expected);
        }
        if (!points.is_array() || points.size() != inputs.size()) return Fail(path + ".points", "her girdi için bir sayı dizisi olmalı");
        for (const Json& axis : points) {
            if (!axis.is_array() || axis.size() < 2 || !std::all_of(axis.begin(), axis.end(), [](const Json& v) { return v.is_number(); }))
                return Fail(path + ".points", "her girdide en az iki sayı olmalı");
            for (std::size_t i = 1; i < axis.size(); ++i)
                if (axis[i].get<double>() <= axis[i - 1].get<double>()) return Fail(path + ".points", "noktalar artan sırada olmalı");
        }
        const std::function<bool(const Json&, std::size_t)> fits = [&](const Json& node, std::size_t depth) {
            if (depth == points.size()) return node.is_number() && std::isfinite(node.get<double>());
            return node.is_array() && node.size() == points[depth].size() &&
                   std::all_of(node.begin(), node.end(), [&](const Json& child) { return fits(child, depth + 1); });
        };
        if (!fits(value.at("values"), 0)) Fail(path + ".values", "boyutları 'points' ile aynı olan sayılar olmalı");
    }

    void List(const FieldSpec& spec, const Json& value, const std::string& path) {
        if (!value.is_array()) return Fail(path, "liste olmalı");
        std::set<std::string> seen;
        for (std::size_t i = 0; i < value.size(); ++i) {
            const Json& item = value[i];
            const std::string where = path + "[" + std::to_string(i) + "]";
            if (!item.is_object() || !item.contains(spec.key) || !item.at(spec.key).is_string()) {
                Fail(where, "'" + spec.key + "' alanı zorunlu");
                continue;
            }
            const std::string name = item.at(spec.key);
            // Noktalı ad, yol ve kumanda adındaki ayraçla karışır.
            if (!IsValidName(name, spec.key == "mount")) Fail(where, "'" + name + "' geçerli bir ad değil");
            if (!seen.insert(name).second) Fail(Join(path, name), "aynı ad iki kez yazılmış");
            Object(spec, item, Join(path, name));
        }
    }

    std::vector<std::string>& problems_;
};

}  // namespace

std::vector<std::string> DefinitionBuilder::Check(const SourceFile& file, bool is_root) const {
    std::vector<std::string> problems;
    if (!file.data.is_object()) return {"dosya bir JSON nesnesi olmalı"};
    const Json& data = file.data;

    if (!IsValidName(file.id)) problems.push_back("dosya adında yalnızca harf, rakam, '_' ve '-' olabilir");
    if (!data.contains("id")) problems.push_back("id: zorunlu alan eksik");
    else if (data.at("id") != file.id) problems.push_back("id: dosya adıyla aynı olmalı ('" + file.id + "')");
    if (data.contains("abstract") && !data.at("abstract").is_boolean()) problems.push_back("abstract: true veya false olmalı");
    if (!family_key_.empty() && !is_root && data.contains(family_key_))
        problems.push_back(family_key_ + ": yalnızca zincirin en üstündeki dosyada yazılır, türeyen dosya değiştiremez");

    if (data.contains("remove")) {
        const Json& remove = data.at("remove");
        if (!remove.is_array() || !std::all_of(remove.begin(), remove.end(), [](const Json& v) { return v.is_string(); }))
            problems.push_back("remove: yol listesi olmalı, örneğin [\"mounts.bagaj\"]");
        else if (is_root) problems.push_back("remove: atası olmayan dosyada çıkarılacak öğe yoktur");
    }

    if (data.contains("sources")) {
        const Json& sources = data.at("sources");
        if (!sources.is_object()) problems.push_back("sources: nesne olmalı");
        else for (const auto& [path, entry] : sources.items()) {
            const std::string where = "sources." + path;
            if (!entry.is_object() || !entry.contains("status") || !entry.at("status").is_string()) {
                problems.push_back(where + ": 'status' zorunlu");
                continue;
            }
            const std::string status = entry.at("status");
            if (std::find(kStatusNames.begin(), kStatusNames.end(), status) == kStatusNames.end())
                problems.push_back(where + ": '" + status + "' geçerli değil (measured, published, estimated)");
            const bool has_source = entry.contains("source") && entry.at("source").is_string() &&
                                    !entry.at("source").get<std::string>().empty();
            if (status != "estimated" && !has_source)
                problems.push_back(where + ": kaynağı yazılmayan değer '" + status + "' olamaz, 'source' ekleyin veya 'estimated' yazın");
            for (const auto& [name, ignored] : entry.items())
                if (name != "status" && name != "source") problems.push_back(where + "." + name + ": bilinmeyen alan");
        }
    }

    std::vector<std::string> reserved{"id", "extends", "abstract", "remove", "sources", "note"};
    if (!family_key_.empty()) reserved.push_back(family_key_);
    Checker(problems).Object(spec_, data, "", reserved);
    return problems;
}

std::shared_ptr<Definition> DefinitionBuilder::Build(const std::string& kind, const std::vector<SourceFile>& chain,
                                                     const PartLoader& load_part, const Names& names,
                                                     std::vector<std::string>& problems) {
    result_ = std::make_shared<Definition>();
    result_->kind_ = kind;
    result_->id_ = chain.back().id;
    result_->data_ = Json::object();
    result_->abstract_ = chain.back().data.value("abstract", false);
    if (!family_key_.empty()) result_->family_ = chain.front().data.at(family_key_);

    const std::function<void(const FieldSpec&, const std::string&)> collect = [&](const FieldSpec& spec, const std::string& path) {
        for (const auto& [name, field] : spec.fields) {
            const std::string child = Join(path, name);
            if (field.type == Type::List) {
                result_->list_keys_[child] = field.key;
                collect(field, child + ".*");
            } else if (field.type == Type::Object) {
                collect(field, child);
            }
        }
    };
    collect(spec_, "");

    for (const SourceFile& file : chain) {
        result_->lineage_.push_back(file.id);
        Apply(file, &file == &chain.front(), problems);
    }
    if (!problems.empty()) return nullptr;

    // Şablonda alan eksik olabilir; tamlık yalnızca sahneye konabilen türde aranır.
    if (!result_->abstract_) Complete(spec_, result_->data_, "", problems);
    ResolveParts(spec_, result_->data_, "", load_part, names, problems);
    for (const auto& [path, warning] : stale_) result_->warnings_.push_back(warning);
    return problems.empty() ? result_ : nullptr;
}

void DefinitionBuilder::Apply(const SourceFile& file, bool is_root, std::vector<std::string>& problems) {
    const Json before = result_->data_;
    written_.clear();
    changed_.clear();

    if (file.data.contains("remove"))
        for (const Json& path : file.data.at("remove")) Remove(path, problems);

    for (const auto& [name, field] : spec_.fields)
        if (file.data.contains(name)) Merge(field, result_->data_[name], file.data.at(name), name);

    // Yeni yazılan değer atanın kaynağını devralmaz: kaynağı bu dosyada yoksa tahmindir.
    for (const std::string& path : written_) {
        ForgetSourcesUnder(path);
        result_->sources_[path] = {};
        stale_.erase(path);
    }
    if (file.data.contains("sources")) {
        std::vector<std::pair<std::string, Json>> entries;
        for (const auto& [path, entry] : file.data.at("sources").items()) entries.emplace_back(path, entry);
        // Üst alana yazılan kaynak alttakilerin hepsini kapsar; daha dar yol sonra işlenir ve onu ezer.
        std::stable_sort(entries.begin(), entries.end(),
                         [](const auto& a, const auto& b) { return Split(a.first).size() < Split(b.first).size(); });
        for (const auto& [path, entry] : entries) {
            const std::string status = entry.at("status");
            const ValueSource source{status == "measured"    ? ValueStatus::Measured
                                     : status == "published" ? ValueStatus::Published
                                                             : ValueStatus::Estimated,
                                     entry.value("source", "")};
            bool used = false;
            for (const std::string& leaf : written_)
                if (Covers(path, leaf)) {
                    result_->sources_[leaf] = source;
                    used = true;
                }
            if (!used) problems.push_back(file.name + ": sources." + path + ": bu dosya böyle bir değer yazmıyor");
        }
    }
    if (!is_root) MarkStale(spec_, before, result_->data_, "", file.id);
}

void DefinitionBuilder::Remove(const std::string& path, std::vector<std::string>& problems) {
    const auto segments = Split(path);
    Json* parent = &result_->data_;
    const FieldSpec* spec = &spec_;
    for (std::size_t i = 0; i < segments.size(); ++i) {
        const bool last = i + 1 == segments.size();
        if (parent->is_array()) {
            const auto it = std::find_if(parent->begin(), parent->end(), [&](const Json& v) { return v.at(spec->key) == segments[i]; });
            if (it == parent->end()) break;
            if (!last) { parent = &*it; continue; }
            parent->erase(it);
        } else {
            const FieldSpec* field = spec->Field(segments[i]);
            if (!field || !parent->contains(segments[i])) break;
            if (!last) { parent = &(*parent)[segments[i]]; spec = field; continue; }
            parent->erase(segments[i]);
        }
        ForgetSourcesUnder(path);
        changed_.insert(path);
        return;
    }
    problems.push_back("remove: atada '" + path + "' yok");
}

void DefinitionBuilder::Merge(const FieldSpec& spec, Json& base, const Json& over, const std::string& path) {
    if (spec.type == Type::Object) {
        if (!base.is_object()) base = Json::object();
        for (const auto& [name, field] : spec.fields)
            if (over.contains(name)) Merge(field, base[name], over.at(name), Join(path, name));
        return;
    }
    if (spec.type == Type::List) {
        if (!base.is_array()) base = Json::array();
        for (const Json& item : over) {
            const std::string name = item.at(spec.key);
            const std::string item_path = Join(path, name);
            Json* existing = FindItem(base, spec.key, name);
            if (!existing) {
                base.push_back(Json{{spec.key, name}});
                existing = &base.back();
                changed_.insert(item_path);
            }
            for (const auto& [field_name, field] : spec.fields)
                if (field_name != spec.key && item.contains(field_name))
                    Merge(field, (*existing)[field_name], item.at(field_name), Join(item_path, field_name));
        }
        return;
    }
    if (base != over) changed_.insert(path);
    written_.insert(path);
    base = over;
}

void DefinitionBuilder::ForgetSourcesUnder(const std::string& path) {
    std::erase_if(result_->sources_, [&](const auto& entry) { return Covers(path, entry.first); });
    std::erase_if(stale_, [&](const auto& entry) { return Covers(path, entry.first); });
}

void DefinitionBuilder::MarkStale(const FieldSpec& spec, const Json& before, const Json& now, const std::string& path,
                                  const std::string& file_id) {
    for (const auto& [name, field] : spec.fields) {
        if (!before.contains(name) || !now.contains(name)) continue;
        const std::string child = Join(path, name);
        if (!written_.count(child)) {
            for (const std::string& dependency : field.depends_on) {
                const auto cause = std::find_if(changed_.begin(), changed_.end(), [&](const auto& c) { return Touches(dependency, c); });
                if (cause == changed_.end()) continue;
                ForgetSourcesUnder(child);
                result_->sources_[child] = {ValueStatus::Estimated, "eskidi: '" + *cause + "' '" + file_id + "' dosyasında değişti"};
                stale_[child] = child + ": '" + file_id + "' dosyası '" + *cause +
                                "' değerini değiştirdi ama buna bağlı bu değer eski kaldı, tahmini sayılıyor";
                break;
            }
        }
        if (field.type == Type::Object) MarkStale(field, before.at(name), now.at(name), child, file_id);
        if (field.type == Type::List)
            for (const Json& item : now.at(name)) {
                const std::string key = item.at(field.key);
                for (const Json& old : before.at(name))
                    if (old.at(field.key) == key) MarkStale(field, old, item, Join(child, key), file_id);
            }
    }
}

void DefinitionBuilder::Complete(const FieldSpec& spec, Json& data, const std::string& path, std::vector<std::string>& problems) {
    for (const auto& [name, field] : spec.fields) {
        const std::string child = Join(path, name);
        if (!data.contains(name)) {
            if (!field.default_value.is_null()) {
                data[name] = field.default_value;
                result_->sources_[child] = {ValueStatus::Estimated, "alan listesindeki varsayılan"};
            } else if (field.required) {
                problems.push_back(child + ": zorunlu alan eksik" + (field.doc.empty() ? "" : " (" + field.doc + ")"));
            }
            continue;
        }
        if (field.type == Type::Object) Complete(field, data[name], child, problems);
        if (field.type == Type::List)
            for (Json& item : data[name]) Complete(field, item, Join(child, item.at(field.key).get<std::string>()), problems);
    }
}

void DefinitionBuilder::ResolveParts(const FieldSpec& spec, const Json& data, const std::string& path,
                                     const PartLoader& load_part, const Names& names, std::vector<std::string>& problems) {
    for (const auto& [name, field] : spec.fields) {
        if (!data.contains(name)) continue;
        const Json& value = data.at(name);
        const std::string child = Join(path, name);
        if (field.type == Type::Object) ResolveParts(field, value, child, load_part, names, problems);
        if (field.type == Type::List)
            for (const Json& item : value)
                ResolveParts(field, item, Join(child, item.at(field.key).get<std::string>()), load_part, names, problems);
        if (field.type != Type::Part) continue;
        const std::string id = value;
        if (DefinitionPtr part = load_part(field.part, id)) {
            if (part->IsAbstract()) problems.push_back(child + ": '" + id + "' bir şablondur, doğrudan kullanılamaz");
            result_->parts_[{field.part, id}] = std::move(part);
        } else {
            const std::string near = ClosestName(id, names(field.part));
            problems.push_back(child + ": '" + field.part + "' klasöründe '" + id + "' yok" + (near.empty() ? "" : ", '" + near + "' mi?"));
        }
    }
}

}  // namespace simcore
