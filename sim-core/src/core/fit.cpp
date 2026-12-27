#include "fit.h"

#include <algorithm>
#include <cstdio>

#include "field_spec.h"

namespace simcore {
namespace {

std::string Kilograms(double mass) {
    char text[32];
    std::snprintf(text, sizeof text, "%.1f kg", mass);
    return text;
}

}  // namespace

bool IsOnMount(const std::string& candidate, const std::string& mount) {
    return candidate == mount || (candidate.size() > mount.size() && candidate[mount.size()] == '/' &&
                                  candidate.compare(0, mount.size(), mount) == 0);
}

std::vector<MountPoint> MountsOf(const Definition& definition, const MountPoint* parent) {
    std::vector<MountPoint> mounts;
    if (!definition.Has("mounts")) return mounts;
    for (const Json& item : definition.At("mounts")) {
        MountPoint mount;
        mount.name = item.at("name");
        mount.position = Definition::ToVec3(item.at("at_m"));
        mount.max_mass = item.at("max_mass_kg");
        mount.accepts = item.at("accepts").get<std::vector<std::string>>();
        if (item.contains("body")) mount.body = item.at("body");
        if (parent) {
            mount.name = parent->name + "/" + mount.name;
            mount.position += parent->position;
            mount.body = parent->body;
        }
        mounts.push_back(std::move(mount));
    }
    return mounts;
}

std::string WhyNotFit(const std::vector<MountPoint>& mounts, const std::vector<FittedItem>& fitted,
                      const std::string& mount, const Definition& equipment) {
    const auto target = std::find_if(mounts.begin(), mounts.end(), [&](const auto& m) { return m.name == mount; });
    if (target == mounts.end()) {
        std::vector<std::string> names;
        for (const MountPoint& m : mounts) names.push_back(m.name);
        const std::string near = ClosestName(mount, names);
        return "'" + mount + "' adlı takma noktası yok" + (near.empty() ? "" : ", '" + near + "' mi?");
    }
    for (const FittedItem& item : fitted)
        if (item.mount == mount) return "'" + mount + "' dolu";
    const std::string& type = equipment.Family();
    if (std::find(target->accepts.begin(), target->accepts.end(), type) == target->accepts.end())
        return "'" + mount + "' noktasına '" + type + "' türü takılamaz";

    const double mass = equipment.Number("mass_kg");
    for (const MountPoint& m : mounts) {
        if (!IsOnMount(mount, m.name)) continue;  // yalnızca bu nokta ve onu taşıyanlar
        double total = mass;
        for (const FittedItem& item : fitted)
            if (IsOnMount(item.mount, m.name)) total += item.mass;
        if (total > m.max_mass)
            return "'" + m.name + "' en çok " + Kilograms(m.max_mass) + " taşır, toplam " + Kilograms(total) + " olurdu";
    }
    return {};
}

std::string PayloadProblem(const Definition& entity, const std::vector<FittedItem>& fitted) {
    if (!entity.Has("max_payload_kg")) return {};
    double total = 0;
    for (const FittedItem& item : fitted) total += item.mass;
    const double most = entity.Number("max_payload_kg");
    if (total <= most) return {};
    return "faydalı yük sınırı " + Kilograms(most) + ", toplam " + Kilograms(total) + " olurdu";
}

}  // namespace simcore
