#include "simcore/subsystem.h"

#include <cmath>
#include <stdexcept>

namespace simcore {
namespace {

ResourceList ReadResources(const Definition& definition, const char* field) {
    ResourceList list;
    if (definition.Has(field))
        for (const Json& item : definition.At(field)) list.push_back({item.at("name"), item.at("amount")});
    return list;
}

}  // namespace

const char* ToString(SubsystemState state) {
    switch (state) {
        case SubsystemState::Running: return "çalışıyor";
        case SubsystemState::Faulted: return "arızalı";
        case SubsystemState::Off: break;
    }
    return "kapalı";
}

void Subsystem::Configure(DefinitionPtr definition) {
    definition_ = std::move(definition);
    mass_ = definition_->Number("mass_kg");
    cda_ = definition_->Number("cda_m2");
    plan_area_ = definition_->Number("plan_area_m2");
    inertia_ = definition_->Vector("inertia_kgm2");
    releasable_ = definition_->At("releasable");
    priority_ = definition_->At("priority");
    requests_ = ReadResources(*definition_, "requests");
    supplies_ = ReadResources(*definition_, "supplies");
    if (definition_->Has("limits"))
        for (const Json& item : definition_->At("limits")) {
            Limit limit{item.at("name")};
            if (item.contains("min")) limit.min = item.at("min");
            if (item.contains("max")) limit.max = item.at("max");
            if (limit.min > limit.max) throw std::runtime_error(definition_->Id() + ": '" + limit.name + "' sınırında min, max'tan büyük");
            limits_.push_back(limit);
        }
    state_ = definition_->At("starts_on") ? SubsystemState::Running : SubsystemState::Off;
}

ResourceList Subsystem::Requests() const { return requests_; }
ResourceList Subsystem::Supplies() const { return supplies_; }

Contribution Subsystem::Contribute(const SubsystemContext& context) const {
    Contribution out;
    out.mass = mass_;
    out.position = mount_.position;
    out.inertia = inertia_;
    // Dinamik basınç × CdA, havanın geldiği yönde. Tek taraflı yükün sapma momenti takma noktasından doğar.
    out.force = context.air_velocity * (0.5 * context.air_density * cda_ * Norm(context.air_velocity));
    // Üstten veya alttan gelen hava, örneğin rotorun aşağı akımı. Uzun gövdelerde sürükleme katsayısı yaklaşık 1,1'dir.
    out.force.z += 0.5 * context.air_density * 1.1 * plan_area_ * context.air_velocity.z * std::abs(context.air_velocity.z);
    return out;
}

ControlList Subsystem::Controls() const {
    if (requests_.empty()) return {};  // kaynak kullanmayan ekipmanın açma-kapama kumandası yoktur
    return {{"power", ControlType::Switch, 0, 1, {}}};
}

CommandResult Subsystem::Handle(const ControlCommand& command) {
    if (command.name != "power" || requests_.empty())
        return CommandResult::Reject("'" + mount_.name + "' noktasında '" + command.name + "' kumandası yok");
    if (state_ == SubsystemState::Faulted) return CommandResult::Reject("'" + mount_.name + "' arızalı");
    state_ = command.value != 0 ? SubsystemState::Running : SubsystemState::Off;
    return CommandResult::Accept();
}

void Subsystem::SetFault(bool faulted) {
    if (faulted) state_ = SubsystemState::Faulted;
    else if (state_ == SubsystemState::Faulted) state_ = requests_.empty() ? SubsystemState::Running : SubsystemState::Off;
}

void Subsystem::ShutDown() {
    if (state_ == SubsystemState::Running) state_ = SubsystemState::Off;
}

}  // namespace simcore
