// Pilotun elindeki kumandalar. Entity'nin komut yolunu saran ince bir yüzdür (Design.md 6.4).
#pragma once

#include <string>

#include "simcore/entity.h"

namespace simcore {

class PilotApi {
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
    CommandResult SetParkingBrake(bool on) { return Switch("parking_brake", on); }
    CommandResult SetNoseWheelSteering(bool on) { return Switch("nose_wheel_steering", on); }
    CommandResult ReleaseStore(const std::string& mount);  // yalnızca havada, yalnızca bırakılabilen yük
    int EmergencyJettison();                               // bırakılabilen her şey; bırakılan sayısı
    CommandResult Send(const ControlCommand& command) { return aircraft_.Send(command); }
    ControlList AvailableControls() const { return aircraft_.Controls(); }
    int EngineCount() const { return engine_count_; }

private:
    CommandResult Switch(const char* name, bool on) { return Send({name, on ? 1.0 : 0.0, ""}); }
    std::string EngineControl(const std::string& name, int engine) const {
        return engine_count_ == 1 && engine == 1 ? name : name + "_" + std::to_string(engine);
    }

    Entity& aircraft_;
    int engine_count_ = 0;
};

}  // namespace simcore
