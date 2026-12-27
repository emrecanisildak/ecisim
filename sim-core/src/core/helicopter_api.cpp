#include "simcore/helicopter_api.h"

namespace simcore {

HelicopterApi::HelicopterApi(Entity& helicopter) : CockpitApi(helicopter, "collective", "engine_lever") {}

void HelicopterApi::SetCyclic(double pitch, double roll) {
    Send({"cyclic_pitch", pitch, ""});
    Send({"cyclic_roll", roll, ""});
}

void HelicopterApi::HoldTrim() {
    const StatePacket now = aircraft_.Packet();
    for (const char* name : {"cyclic_pitch", "cyclic_roll", "pedal"}) {
        Send({std::string(name) + "_trim", now.Value(std::string(name) + "_position"), ""});
        Send({name, 0, ""});
    }
}

void HelicopterApi::SetEngineLever(EnginePosition position) {
    for (int i = 1; i <= engine_count_; ++i) SetEngineLever(i, position);
}

CommandResult HelicopterApi::SetEngineLever(int engine, EnginePosition position) {
    return Send({EngineControl("engine_lever", engine), static_cast<double>(position), ""});
}

}  // namespace simcore
