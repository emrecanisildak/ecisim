#include "simcore/cockpit_api.h"

#include <stdexcept>

namespace simcore {

CockpitApi::CockpitApi(Entity& aircraft, const std::string& needed, const std::string& engine_control) : aircraft_(aircraft) {
    bool found = false;
    for (const ControlInfo& control : aircraft.Controls()) {
        found |= control.name == needed;
        if (control.name.starts_with(engine_control)) ++engine_count_;
    }
    if (!found) throw std::invalid_argument("'" + aircraft.GetDefinition().Id() + "' türünde '" + needed + "' kumandası yok");
}

CommandResult ReleaseStore(Entity& aircraft, const std::string& mount) {
    if (aircraft.GetState().on_ground) return CommandResult::Reject("yük yalnızca havada bırakılır");
    const Subsystem* store = aircraft.Find(mount);
    if (!store) return CommandResult::Reject("'" + mount + "' noktasında takılı ekipman yok");
    if (!store->Releasable()) return CommandResult::Reject("'" + mount + "' noktasındaki ekipman bırakılamaz");
    return aircraft.Detach(mount);
}
CommandResult CockpitApi::ReleaseStore(const std::string& mount) { return simcore::ReleaseStore(aircraft_, mount); }

int CockpitApi::EmergencyJettison() {
    int released = 0;
    for (const MountPoint& mount : aircraft_.Mounts())
        if (ReleaseStore(mount.name)) ++released;
    return released;
}

}  // namespace simcore
