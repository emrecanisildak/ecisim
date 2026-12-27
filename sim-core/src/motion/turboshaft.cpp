#include "turboshaft.h"

#include <algorithm>
#include <cmath>

namespace simcore {
namespace {

constexpr double kSpoolDown = 0.4;  // s; yakıtı kesilen motorun gücü bu sürede söner

}  // namespace

TurboshaftModel::TurboshaftModel(const Definition& engine)
    : max_power(engine.Number("max_power_w")),
      pressure_exponent(engine.Number("pressure_exponent")),
      temperature_exponent(engine.Number("temperature_exponent")),
      idle_fuel(engine.Number("idle_fuel_kg_s")),
      fuel_per_joule(engine.Number("fuel_kg_per_j")),
      lag(engine.Number("lag_s")),
      start_time(engine.Number("start_s")),
      idle_speed(engine.Number("idle_speed")) {}

double TurboshaftModel::Available(const AirSample& air) const {
    return max_power * std::pow(air.pressure / kSeaLevelPressure, pressure_exponent) * std::pow(air.temperature / 288.15, temperature_exponent);
}

double TurboshaftModel::FuelFlow(double power, const AirSample& air) const {
    return idle_fuel * air.pressure / kSeaLevelPressure * std::sqrt(air.temperature / 288.15) + fuel_per_joule * power;
}

void Turboshaft::Reset(bool running, double power) {
    lever_ = running ? EngineLever::Flight : EngineLever::Off;
    spool_ = running ? 1 : 0;
    power_ = running ? power : 0;
}

void Turboshaft::Step(double demand, bool has_fuel, const AirSample& air, double dt) {
    if (lever_ == EngineLever::Off || !has_fuel) {
        spool_ = std::max(0.0, spool_ - dt / model_->start_time);
        if (spool_ >= 1) spool_ = 0.999;
        power_ -= power_ * (1 - std::exp(-dt / kSpoolDown));
        return;
    }
    spool_ = std::min(1.0, spool_ + dt / model_->start_time);
    const double limit = model_->Available(air) * (spool_ < 1 ? 0.15 * spool_ : 1);
    power_ += (std::clamp(demand, 0.0, limit) - power_) * (1 - std::exp(-dt / model_->lag));
}

}  // namespace simcore
