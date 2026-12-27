#include "jet_engine.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace simcore {
namespace {

constexpr double kDryPower = 50;     // güç ölçeğinde art yakıcının başladığı yer
constexpr double kRunDownRate = 0.2; // 1/s, kapatılan motorun yavaşlaması

}  // namespace

JetEngineModel::JetEngineModel(const Definition& engine)
    : thrust_idle(engine.At("thrust_idle_n")),
      thrust_dry(engine.At("thrust_dry_n")),
      response(engine.At("response_table").get<std::vector<std::vector<double>>>()),
      angular_momentum(engine.Number("angular_momentum_kgm2_s")),
      start_time(engine.Number("start_s")),
      idle_fuel(engine.Number("idle_fuel_kg_s")),
      dry_fuel(engine.Number("dry_fuel_kg_per_ns")) {
    if (!engine.Has("thrust_max_n")) return;
    if (!engine.Has("afterburner") || !engine.Has("max_fuel_kg_per_ns"))
        throw std::runtime_error("jet_engine/" + engine.Id() + ": thrust_max_n varsa afterburner ve max_fuel_kg_per_ns de yazılmalı");
    thrust_max.emplace(engine.At("thrust_max_n"));
    afterburner_rate = engine.Number("afterburner.rate_per_s");
    entry_power = engine.Number("afterburner.entry_power");
    exit_power = engine.Number("afterburner.exit_power");
    max_fuel = engine.Number("max_fuel_kg_per_ns");
}

double JetEngineModel::Thrust(double power, double altitude, double mach) const {
    const double dry = thrust_dry.At(altitude, mach);
    if (power <= kDryPower || !thrust_max) {
        const double idle = thrust_idle.At(altitude, mach);
        return idle + (dry - idle) * std::min(power / kDryPower, 1.0);
    }
    return dry + (thrust_max->At(altitude, mach) - dry) * (power - kDryPower) / (100 - kDryPower);
}

double JetEngineModel::FuelFlow(double power, double altitude, double mach) const {
    const double dry_flow = std::max(idle_fuel, dry_fuel * thrust_dry.At(altitude, mach));
    if (power <= kDryPower || !thrust_max) return idle_fuel + (dry_flow - idle_fuel) * std::min(power / kDryPower, 1.0);
    const double full_flow = max_fuel * thrust_max->At(altitude, mach);
    return dry_flow + (full_flow - dry_flow) * (power - kDryPower) / (100 - kDryPower);
}

double JetEngineModel::PowerFor(double thrust, double altitude, double mach) const {
    double low = 0, high = thrust_max ? 100 : kDryPower;
    for (int i = 0; i < 40; ++i) {
        const double middle = (low + high) / 2;
        (Thrust(middle, altitude, mach) < thrust ? low : high) = middle;
    }
    return (low + high) / 2;
}

void JetEngine::Reset(bool running, double power) {
    running_ = running;
    starting_ = false;
    speed_ = running ? 1 : 0;
    power_ = running ? power : 0;
}

void JetEngine::Step(double throttle, bool has_fuel, double dt) {
    if (!has_fuel) Cutoff();
    if (starting_) {
        speed_ = std::min(1.0, speed_ + dt / model_->start_time);
        if (speed_ >= 1) {
            running_ = true;
            starting_ = false;
        }
        return;
    }
    if (!running_) {
        speed_ *= std::exp(-kRunDownRate * dt);
        power_ *= std::exp(-dt);
        return;
    }
    const double command = model_->PowerFromThrottle(throttle);
    double target = command, rate = 0;
    if (model_->thrust_max && command >= kDryPower && power_ >= kDryPower) rate = model_->afterburner_rate;
    else if (model_->thrust_max && command < kDryPower && power_ >= kDryPower) {
        rate = model_->afterburner_rate;
        target = model_->exit_power;
    } else {
        if (model_->thrust_max && command > kDryPower) target = model_->entry_power;
        rate = Interpolate(model_->response, target - power_);
    }
    power_ += (target - power_) * std::min(1.0, rate * dt);
}

}  // namespace simcore
