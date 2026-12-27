#pragma once

#include <functional>
#include <set>
#include <string>
#include <vector>

#include "field_spec.h"
#include "simcore/definition.h"

namespace simcore {

struct SourceFile {
    std::string id;
    std::string name;  // iletide görünen yol
    Json data;
};

// Zinciri en üst atadan başlayarak birleştirir.
class DefinitionBuilder {
public:
    using PartLoader = std::function<DefinitionPtr(const std::string& kind, const std::string& id)>;  // yoksa nullptr
    using Names = std::function<std::vector<std::string>(const std::string& kind)>;

    DefinitionBuilder(const FieldSpec& spec, std::string family_key) : spec_(spec), family_key_(std::move(family_key)) {}

    // Tek bir dosyanın kendi içindeki hataları.
    std::vector<std::string> Check(const SourceFile& file, bool is_root) const;

    // chain: en üst ata önce. Sorunlar problems'e yazılır; sorun varsa sonuç kullanılmaz.
    std::shared_ptr<Definition> Build(const std::string& kind, const std::vector<SourceFile>& chain,
                                      const PartLoader& load_part, const Names& names,
                                      std::vector<std::string>& problems);

private:
    void Apply(const SourceFile& file, bool is_root, std::vector<std::string>& problems);
    void Remove(const std::string& path, std::vector<std::string>& problems);
    void Merge(const FieldSpec& spec, Json& base, const Json& over, const std::string& path);
    void ForgetSourcesUnder(const std::string& path);
    void MarkStale(const FieldSpec& spec, const Json& before, const Json& now, const std::string& path,
                   const std::string& file_id);
    void Complete(const FieldSpec& spec, Json& data, const std::string& path, std::vector<std::string>& problems);
    void ResolveParts(const FieldSpec& spec, const Json& data, const std::string& path, const PartLoader& load_part,
                      const Names& names, std::vector<std::string>& problems);

    const FieldSpec& spec_;
    std::string family_key_;
    std::shared_ptr<Definition> result_;
    std::set<std::string> written_, changed_;       // işlenen dosyanın yazdığı ve değiştirdiği yollar
    std::map<std::string, std::string> stale_;      // yol -> uyarı
};

}  // namespace simcore
