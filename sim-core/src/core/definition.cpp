#include "simcore/definition.h"

#include <stdexcept>

namespace simcore {

const char* ToString(ValueStatus status) {
    switch (status) {
        case ValueStatus::Measured: return "measured";
        case ValueStatus::Published: return "published";
        case ValueStatus::Estimated: break;
    }
    return "estimated";
}

const Json* Definition::Find(std::string_view path) const {
    const Json* node = &data_;
    std::string pattern;  // list_keys_ için: liste öğeleri `*` ile yazılır
    while (!path.empty()) {
        const std::size_t dot = path.find('.');
        const std::string segment(path.substr(0, dot));
        path = dot == std::string_view::npos ? std::string_view{} : path.substr(dot + 1);
        const Json* next = nullptr;
        if (node->is_object()) {
            const auto it = node->find(segment);
            if (it != node->end()) next = &*it;
            pattern += (pattern.empty() ? "" : ".") + segment;
        } else if (node->is_array()) {
            const auto key = list_keys_.find(pattern);
            if (key != list_keys_.end())
                for (const Json& item : *node)
                    if (item.at(key->second) == segment) next = &item;
            pattern += ".*";
        }
        if (!next) return nullptr;
        node = next;
    }
    return node;
}

const Json& Definition::At(std::string_view path) const {
    if (const Json* value = Find(path)) return *value;
    throw std::runtime_error(kind_ + "/" + id_ + ": '" + std::string(path) + "' alanı yok");
}

const Definition& Definition::Part(const std::string& kind, const std::string& id) const {
    const auto it = parts_.find({kind, id});
    if (it == parts_.end()) throw std::runtime_error(kind_ + "/" + id_ + ": '" + kind + "/" + id + "' parçası yok");
    return *it->second;
}

ValueSource Definition::SourceOf(std::string_view path) const {
    const auto it = sources_.find(std::string(path));
    return it == sources_.end() ? ValueSource{} : it->second;
}

}  // namespace simcore
