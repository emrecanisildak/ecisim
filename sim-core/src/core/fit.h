// Takma noktası kuralları. Yükleyici (varsayılan donanım) ve Entity aynı denetimi kullanır.
#pragma once

#include <string>
#include <vector>

#include "simcore/definition.h"
#include "simcore/subsystem.h"

namespace simcore {

struct FittedItem {
    std::string mount;
    double mass = 0;
};

// Tanımın `mounts` listesi. Ekipmanda parent, takılı olduğu noktadır.
std::vector<MountPoint> MountsOf(const Definition& definition, const MountPoint* parent = nullptr);

// Uygunsa boş metin. Taşıma sınırı, zincirin toplam kütlesiyle her üst noktada denetlenir.
std::string WhyNotFit(const std::vector<MountPoint>& mounts, const std::vector<FittedItem>& fitted,
                      const std::string& mount, const Definition& equipment);

// Türün max_payload_kg sınırı aşılmıyorsa boş metin.
std::string PayloadProblem(const Definition& entity, const std::vector<FittedItem>& fitted);

// mount'un kendisi veya onun üstüne takılı bir nokta mı?
bool IsOnMount(const std::string& candidate, const std::string& mount);

}  // namespace simcore
