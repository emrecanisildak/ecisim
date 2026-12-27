#include "simcore/pilot_api.h"

#include <stdexcept>

namespace simcore {

PilotApi::PilotApi(Entity& aircraft) : aircraft_(aircraft) {
    bool has_pitch = false;
    for (const ControlInfo& control : aircraft.Controls()) {
        if (control.name == "pitch") has_pitch = true;
        if (control.name.starts_with("throttle")) ++engine_count_;
    }
    if (!has_pitch) throw std::invalid_argument("'" + aircraft.GetDefinition().Id() + "' türünde lövye yok");
}

void PilotApi::SetStick(double pitch, double roll, double yaw) {
    Send({"pitch", pitch, ""});
    Send({"roll", roll, ""});
    Send({"yaw", yaw, ""});
}

void PilotApi::SetThrottle(double value) {
    for (int i = 1; i <= engine_count_; ++i) SetThrottle(i, value);
}

CommandResult PilotApi::SetThrottle(int engine, double value) { return Send({EngineControl("throttle", engine), value, ""}); }

void PilotApi::SetBrakes(double left, double right) {
    Send({"brake_left", left, ""});
    Send({"brake_right", right, ""});
}

CommandResult PilotApi::ReleaseStore(const std::string& mount) {
    if (aircraft_.GetState().on_ground) return CommandResult::Reject("yük yalnızca havada bırakılır");
    const Subsystem* store = aircraft_.Find(mount);
    if (!store) return CommandResult::Reject("'" + mount + "' noktasında takılı ekipman yok");
    if (!store->Releasable()) return CommandResult::Reject("'" + mount + "' noktasındaki ekipman bırakılamaz");
    return aircraft_.Detach(mount);
}

int PilotApi::EmergencyJettison() {
    int released = 0;
    for (const MountPoint& mount : aircraft_.Mounts())
        if (ReleaseStore(mount.name)) ++released;
    return released;
}

}  // namespace simcore
