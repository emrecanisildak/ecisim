// Turbojet ve turbofan: itki tablosu ve güç gecikmesi. Model NASA TP-1538, Figure 66'dır.
#pragma once

#include <optional>
#include <vector>

#include "simcore/definition.h"
#include "simcore/grid.h"

namespace simcore {

struct JetEngineModel {
    explicit JetEngineModel(const Definition& engine);

    // power 0-100: 0 rölanti, 50 tam kuru güç, 100 tam art yakıcı. Art yakıcısı olmayan motorda en çok 50.
    double Thrust(double power, double altitude, double mach) const;      // N
    double FuelFlow(double power, double altitude, double mach) const;    // kg/s
    double PowerFor(double thrust, double altitude, double mach) const;   // itkiyi veren güç
    double PowerFromThrottle(double throttle) const { return throttle * (thrust_max ? 100 : 50); }

    Grid thrust_idle, thrust_dry;
    std::optional<Grid> thrust_max;
    std::vector<std::vector<double>> response;
    double afterburner_rate = 0, entry_power = 0, exit_power = 0;
    double angular_momentum = 0;  // kg·m²/s, ileri artı
    double start_time = 0;        // s
    double idle_fuel = 0, dry_fuel = 0, max_fuel = 0;
};

class JetEngine {
public:
    explicit JetEngine(const JetEngineModel& model) : model_(&model) {}

    void Reset(bool running, double power);
    void Start() { if (!running_ && !failed_) starting_ = true; }
    void Cutoff() { running_ = starting_ = false; }
    void SetFault(bool failed) { failed_ = failed; if (failed) Cutoff(); }
    void Step(double throttle, bool has_fuel, double dt);

    bool Running() const { return running_; }
    bool Starting() const { return starting_; }
    double Power() const { return power_; }
    double Speed() const { return speed_; }  // durağan 0, rölanti ve üstü 1
    bool Afterburning() const { return running_ && power_ > 50; }
    double Thrust(double altitude, double mach) const { return model_->Thrust(power_, altitude, mach) * speed_; }
    double FuelFlow(double altitude, double mach) const {
        return running_ ? model_->FuelFlow(power_, altitude, mach) : starting_ ? model_->idle_fuel * speed_ : 0;
    }
    const JetEngineModel& Model() const { return *model_; }

private:
    const JetEngineModel* model_;
    bool running_ = false, starting_ = false, failed_ = false;
    double power_ = 0, speed_ = 0;
};

}  // namespace simcore
