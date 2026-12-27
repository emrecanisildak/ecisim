// Sürücünün elindeki kumandalar. Entity'nin komut yolunu saran ince bir yüzdür (Design.md 13.6).
#pragma once

#include <string>

#include "simcore/entity.h"

namespace simcore {

class DriverApi {
public:
    explicit DriverApi(Entity& vehicle);  // direksiyon yoksa std::invalid_argument

    void SetDrive(double steer, double throttle, double brake);  // direksiyon -1…+1, sağa artı
    CommandResult StartEngine() { return Send({"engine", 1, ""}); }
    CommandResult StopEngine() { return Send({"engine", 0, ""}); }
    CommandResult SetGear(const std::string& gear) { return Send({"gear", 0, gear}); }  // P, R, N, D
    CommandResult SetParkingBrake(bool on) { return Send({"parking_brake", on ? 1.0 : 0.0, ""}); }
    CommandResult Send(const ControlCommand& command) { return vehicle_.Send(command); }
    ControlList AvailableControls() const { return vehicle_.Controls(); }

private:
    Entity& vehicle_;
};

}  // namespace simcore
