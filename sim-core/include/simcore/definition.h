// Bir türün, ekipmanın veya parçanın birleşmiş, salt okunur tanımı. Bütün örnekler aynı tanımı paylaşır.
#pragma once

#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <string_view>
#include <typeindex>
#include <utility>
#include <vector>

#include "simcore/json.h"
#include "simcore/math.h"

namespace simcore {

enum class ValueStatus { Estimated, Published, Measured };
const char* ToString(ValueStatus status);

struct ValueSource {
    ValueStatus status = ValueStatus::Estimated;
    std::string source;
};

class Definition;
using DefinitionPtr = std::shared_ptr<const Definition>;

class Definition {
public:
    const std::string& Id() const { return id_; }
    const std::string& Kind() const { return kind_; }          // klasör adı: "entities", "engine" ...
    const std::string& Family() const { return family_; }      // türde `motion`, ekipmanda `type`, parçada boş
    bool IsAbstract() const { return abstract_; }
    const std::vector<std::string>& Lineage() const { return lineage_; }  // en üst atadan kendisine
    const std::vector<std::string>& Warnings() const { return warnings_; }

    const Json& Data() const { return data_; }

    // Yol noktayla ayrılır; listede öğe anahtarıyla seçilir: "axles.on.tire". Yoksa nullptr.
    const Json* Find(std::string_view path) const;
    bool Has(std::string_view path) const { return Find(path) != nullptr; }
    // Olmayan alan std::runtime_error verir. İsteğe bağlı alanın varsayılanı alan listesindedir, kodda değil.
    const Json& At(std::string_view path) const;
    double Number(std::string_view path) const { return At(path).get<double>(); }
    Vec3 Vector(std::string_view path) const { return ToVec3(At(path)); }
    static Vec3 ToVec3(const Json& value) { return {value.at(0), value.at(1), value.at(2)}; }

    const Definition& Part(const std::string& kind, const std::string& id) const;
    const std::map<std::pair<std::string, std::string>, DefinitionPtr>& Parts() const { return parts_; }

    // Durum tek tek değerlerde tutulur. Kaynağı yazılmamış değer Estimated'dır.
    ValueSource SourceOf(std::string_view path) const;

    // Veriden hesaplanan değerler. T(const Definition&) bir kez çağrılır, sonuç örneklerce paylaşılır.
    template <class T>
    std::shared_ptr<const T> Compiled() const {
        std::lock_guard lock(compiled_mutex_);
        auto& slot = compiled_[std::type_index(typeid(T))];
        if (!slot) slot = std::make_shared<const T>(*this);
        return std::static_pointer_cast<const T>(slot);
    }

private:
    friend class DefinitionBuilder;

    std::string id_, kind_, family_;
    bool abstract_ = false;
    std::vector<std::string> lineage_, warnings_;
    Json data_;
    std::map<std::string, std::string> list_keys_;  // liste yolu (öğeler `*`) -> anahtar alanı
    std::map<std::string, ValueSource> sources_;    // değerin yolu -> kaynağı
    std::map<std::pair<std::string, std::string>, DefinitionPtr> parts_;

    mutable std::mutex compiled_mutex_;
    mutable std::map<std::type_index, std::shared_ptr<const void>> compiled_;
};

}  // namespace simcore
