// data/fields/ altındaki alan listelerinin bellekteki hâli.
#pragma once

#include <cstddef>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "simcore/json.h"

namespace simcore {

struct FieldSpec {
    enum class Type { Number, Bool, Text, Names, Numbers, Table, Object, List, Part, Grid };

    Type type = Type::Object;
    std::string doc, unit;
    std::optional<double> min, max;
    bool required = false;
    std::size_t size = 0;               // numbers: eleman sayısı, 0 ise serbest
    std::size_t columns = 0;            // table: sütun sayısı
    std::string key = "name";           // list: öğeleri ayıran alan
    std::string part;                   // part: klasör adı
    std::vector<std::string> options;   // text: geçerli değerler, boşsa serbest; grid: girdilerin adları, sırasıyla
    std::vector<std::string> depends_on;  // bunlardan biri değişince değer eskir; `*` her liste öğesi
    Json default_value;                 // null: varsayılan yok
    std::vector<std::pair<std::string, FieldSpec>> fields;  // object ve list öğesi

    const FieldSpec* Field(const std::string& name) const;
};

// {"fields": {...}} biçimindeki listeyi okur. Hatalı listede std::runtime_error.
FieldSpec ParseFieldList(const Json& json, const std::string& file);

// Takma noktası gibi alanlarda '/' de geçerlidir.
bool IsValidName(const std::string& name, bool allow_slash = false);

// Yazım hatasına en yakın ad; yeterince yakını yoksa boş.
std::string ClosestName(const std::string& name, const std::vector<std::string>& candidates);

}  // namespace simcore
