// Serbest türbinli mil motoru: güç sınırı, gecikme, yakıt ve pilotun motor kolu.
#pragma once

#include "simcore/atmosphere.h"
#include "simcore/definition.h"

namespace simcore {

enum class EngineLever { Off, Idle, Flight };

struct TurboshaftModel {
    explicit TurboshaftModel(const Definition& engine);

    double Available(const AirSample& air) const;             // W
    double FuelFlow(double power, const AirSample& air) const;  // kg/s

    double max_power = 0;  // W, deniz seviyesi
    double pressure_exponent = 0, temperature_exponent = 0;
    double idle_fuel = 0, fuel_per_joule = 0;
    double lag = 0, start_time = 0;       // s
    double idle_speed = 0;                // rölantide regülatörün tuttuğu devir oranı
};

class Turboshaft {
public:
    explicit Turboshaft(const TurboshaftModel& model) : model_(&model) {}

    void Reset(bool running, double power);
    void SetLever(EngineLever lever) { lever_ = lever; }
    // demand: regülatörün istediği güç, W
    void Step(double demand, bool has_fuel, const AirSample& air, double dt);

    EngineLever Lever() const { return lever_; }
    bool Running() const { return spool_ >= 1; }
    bool Starting() const { return lever_ != EngineLever::Off && spool_ > 0 && spool_ < 1; }
    double Spool() const { return spool_; }  // gaz üreteci, 0 durur, 1 rölanti ve üstü
    double Power() const { return power_; }
    double FuelFlow(const AirSample& air) const { return Running() ? model_->FuelFlow(power_, air) : Starting() ? model_->idle_fuel * spool_ : 0; }
    const TurboshaftModel& Model() const { return *model_; }

private:
    const TurboshaftModel* model_;
    EngineLever lever_ = EngineLever::Off;
    double spool_ = 0, power_ = 0;
};

}  // namespace simcore
