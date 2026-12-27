// Uçak pilotunun elindeki kumandalar. Entity'nin komut yolunu saran ince bir yüzdür (Design.md 6.4).
#pragma once

#include <string>

#include "simcore/cockpit_api.h"

namespace simcore {

class PilotApi : public CockpitApi {
public:
    explicit PilotApi(Entity& aircraft);  // lövye yoksa std::invalid_argument

    void SetStick(double pitch, double roll, double yaw);  // -1…+1: burun yukarı, sağa yatış, sağ pedal artı
    void SetThrottle(double value);                        // bütün motorlar, 0…1
    CommandResult SetThrottle(int engine, double value);   // 1'den başlar
    void SetBrakes(double left, double right);
    CommandResult StartEngine(int engine = 1) { return Send({EngineControl("engine", engine), 1, ""}); }
    CommandResult CutoffEngine(int engine = 1) { return Send({EngineControl("engine", engine), 0, ""}); }
    CommandResult SetGear(bool down) { return Switch("gear", down); }
    CommandResult SetSpeedbrake(bool open) { return Switch("speedbrake", open); }
    CommandResult SetFlaps(double value) { return Send({"flaps", value, ""}); }  // 0…1
    CommandResult SetParkingBrake(bool on) { return Switch("parking_brake", on); }
    CommandResult SetNoseWheelSteering(bool on) { return Switch("nose_wheel_steering", on); }
};

}  // namespace simcore
