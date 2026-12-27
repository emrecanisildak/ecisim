#include "field_spec.h"

#include <algorithm>
#include <cctype>
#include <map>
#include <numeric>
#include <stdexcept>

namespace simcore {
namespace {

FieldSpec::Type ParseType(const std::string& name, const std::string& where) {
    static const std::map<std::string, FieldSpec::Type> types{
        {"number", FieldSpec::Type::Number}, {"bool", FieldSpec::Type::Bool},
        {"text", FieldSpec::Type::Text},     {"names", FieldSpec::Type::Names},
        {"numbers", FieldSpec::Type::Numbers}, {"table", FieldSpec::Type::Table},
        {"object", FieldSpec::Type::Object}, {"list", FieldSpec::Type::List},
        {"part", FieldSpec::Type::Part},     {"grid", FieldSpec::Type::Grid}};
    const auto it = types.find(name);
    if (it == types.end()) throw std::runtime_error(where + ": bilinmeyen alan türü '" + name + "'");
    return it->second;
}

void ParseFields(const Json& json, FieldSpec& out, const std::string& where);

FieldSpec ParseField(const Json& json, const std::string& where) {
    FieldSpec spec;
    spec.type = ParseType(json.at("type").get<std::string>(), where);
    for (const auto& [name, value] : json.items()) {
        if (name == "type") continue;
        if (name == "doc") spec.doc = value;
        else if (name == "unit") spec.unit = value;
        else if (name == "min") spec.min = value.get<double>();
        else if (name == "max") spec.max = value.get<double>();
        else if (name == "required") spec.required = value;
        else if (name == "size") spec.size = value;
        else if (name == "columns") spec.columns = value;
        else if (name == "key") spec.key = value;
        else if (name == "part") spec.part = value;
        else if (name == "options") spec.options = value.get<std::vector<std::string>>();
        else if (name == "depends_on") spec.depends_on = value.get<std::vector<std::string>>();
        else if (name == "default") spec.default_value = value;
        else if (name == "fields") ParseFields(value, spec, where);
        else throw std::runtime_error(where + ": alan listesinde bilinmeyen özellik '" + name + "'");
    }
    const bool nested = spec.type == FieldSpec::Type::Object || spec.type == FieldSpec::Type::List;
    if (nested && spec.fields.empty()) throw std::runtime_error(where + ": 'fields' boş");
    if (spec.type == FieldSpec::Type::List && !spec.Field(spec.key))
        throw std::runtime_error(where + ": anahtar alanı '" + spec.key + "' listede yok");
    if (spec.type == FieldSpec::Type::Part && spec.part.empty())
        throw std::runtime_error(where + ": 'part' klasörü yazılmamış");
    if (spec.type == FieldSpec::Type::Table && spec.columns < 2)
        throw std::runtime_error(where + ": tabloda 'columns' en az 2 olmalı");
    return spec;
}

void ParseFields(const Json& json, FieldSpec& out, const std::string& where) {
    for (const auto& [name, value] : json.items()) {
        if (out.Field(name)) throw std::runtime_error(where + ": '" + name + "' iki kez tanımlı");
        out.fields.emplace_back(name, ParseField(value, where + ": " + name));
    }
}

std::size_t EditDistance(const std::string& a, const std::string& b) {
    std::vector<std::size_t> row(b.size() + 1);
    std::iota(row.begin(), row.end(), std::size_t{0});
    for (std::size_t i = 1; i <= a.size(); ++i) {
        std::size_t diagonal = row[0];
        row[0] = i;
        for (std::size_t j = 1; j <= b.size(); ++j) {
            const std::size_t substitute = diagonal + (a[i - 1] != b[j - 1]);
            diagonal = row[j];
            row[j] = std::min({row[j] + 1, row[j - 1] + 1, substitute});
        }
    }
    return row.back();
}

}  // namespace

const FieldSpec* FieldSpec::Field(const std::string& name) const {
    const auto it = std::find_if(fields.begin(), fields.end(), [&](const auto& f) { return f.first == name; });
    return it == fields.end() ? nullptr : &it->second;
}

FieldSpec ParseFieldList(const Json& json, const std::string& file) {
    FieldSpec root;
    try {
        ParseFields(json.at("fields"), root, file);
    } catch (const Json::exception& e) {
        throw std::runtime_error(file + ": " + e.what());
    }
    return root;
}

bool IsValidName(const std::string& name, bool allow_slash) {
    return !name.empty() && std::all_of(name.begin(), name.end(), [&](char c) {
        return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' ||
               (allow_slash && c == '/');
    });
}

std::string ClosestName(const std::string& name, const std::vector<std::string>& candidates) {
    std::string best;
    std::size_t best_distance = std::max<std::size_t>(2, name.size() / 3) + 1;
    for (const std::string& candidate : candidates) {
        const std::size_t distance = EditDistance(name, candidate);
        if (distance < best_distance) {
            best_distance = distance;
            best = candidate;
        }
    }
    return best;
}

}  // namespace simcore
