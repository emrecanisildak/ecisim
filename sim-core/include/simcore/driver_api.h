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
    // Aşağıdakiler yalnızca donanımı olan araçta vardır; olmayanda komut reddedilir.
    CommandResult SetRetarder(int stage) { return Send({"retarder", static_cast<double>(stage), ""}); }
    CommandResult SetTrailerBrake(double amount) { return Send({"trailer_brake", amount, ""}); }
    CommandResult CoupleTrailer() { return Send({"trailer_coupled", 1, ""}); }
    CommandResult UncoupleTrailer() { return Send({"trailer_coupled", 0, ""}); }
    CommandResult SetTrailerLegs(bool down) { return Send({"trailer_legs", down ? 1.0 : 0.0, ""}); }
    CommandResult SetDoor(const std::string& door, bool open) { return Send({"door_" + door, open ? 1.0 : 0.0, ""}); }
    CommandResult Send(const ControlCommand& command) { return vehicle_.Send(command); }
    ControlList AvailableControls() const { return vehicle_.Controls(); }

private:
    Entity& vehicle_;
};

}  // namespace simcore
