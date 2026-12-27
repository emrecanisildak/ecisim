#include "simcore/pilot_api.h"

namespace simcore {

PilotApi::PilotApi(Entity& aircraft) : CockpitApi(aircraft, "pitch", "throttle") {}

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

}  // namespace simcore
