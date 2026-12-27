#include "simcore/driver_api.h"

#include <algorithm>
#include <stdexcept>

namespace simcore {

DriverApi::DriverApi(Entity& vehicle) : vehicle_(vehicle) {
    const ControlList controls = vehicle.Controls();
    if (std::none_of(controls.begin(), controls.end(), [](const ControlInfo& c) { return c.name == "steer"; }))
        throw std::invalid_argument("'" + vehicle.GetDefinition().Id() + "' türünde direksiyon yok");
}

void DriverApi::SetDrive(double steer, double throttle, double brake) {
    Send({"steer", steer, ""});
    Send({"throttle", throttle, ""});
    Send({"brake", brake, ""});
}

}  // namespace simcore
