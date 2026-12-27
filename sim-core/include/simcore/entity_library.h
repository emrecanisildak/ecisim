// JSON yükleyici: `extends` zincirini birleştirir, alan listelerine göre denetler, sonucu saklar.
#pragma once

#include <filesystem>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "simcore/definition.h"

namespace simcore {

// Bir dosyanın bütün hataları birlikte bildirilir.
class LoadError : public std::runtime_error {
public:
    LoadError(std::string file, std::vector<std::string> problems);
    const std::string& File() const { return file_; }
    const std::vector<std::string>& Problems() const { return problems_; }

private:
    std::string file_;
    std::vector<std::string> problems_;
};

struct FitItem {
    std::string mount;      // iç içe noktada "alt_nokta/ust_nokta"
    std::string equipment;  // data/equipment/<ad>.json
};
using Fit = std::vector<FitItem>;

struct FieldSpec;

class EntityLibrary {
public:
    // Aynı dosya birden çok kökte varsa listede önce gelen kök kazanır.
    explicit EntityLibrary(std::vector<std::filesystem::path> roots);
    ~EntityLibrary();

    DefinitionPtr Entity(const std::string& id) const { return Load("entities", id); }
    DefinitionPtr Equipment(const std::string& id) const { return Load("equipment", id); }
    DefinitionPtr Load(const std::string& kind, const std::string& id) const;

    // Türün varsayılan donanımı; fit_name verilirse data/fits/<ad>.json ile birleşmiş hâli.
    simcore::Fit ResolveFit(const Definition& entity, const std::string& fit_name = "") const;

    // Bir klasördeki bütün dosya adları, alfabetik.
    std::vector<std::string> List(const std::string& kind) const;

private:
    std::filesystem::path FindFile(const std::filesystem::path& relative) const;  // yoksa boş
    std::shared_ptr<const FieldSpec> Fields(const std::string& kind, const std::string& family) const;

    std::vector<std::filesystem::path> roots_;
    mutable std::map<std::pair<std::string, std::string>, DefinitionPtr> cache_;
    mutable std::map<std::string, std::shared_ptr<const FieldSpec>> fields_;
};

}  // namespace simcore
