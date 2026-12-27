#include "propeller_engine.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace simcore {
namespace {

constexpr double kRpm = 60 / (2 * kPi);
double Lerp(double a, double b, double t) { return a + t * (b - a); }

constexpr double kPitchStep = 3;     // derece, tablonun hatve aralığı
constexpr double kAngleStep = 2;     // derece, tablonun ilerleme açısı aralığı
constexpr double kGovernorTime = 0.8;  // s
constexpr double kStarterShare = 0.12; // marşın milde verdiği güç, en yükseğin oranı

}  // namespace

PropellerModel::PropellerModel(const Definition& part)
    : radius(part.Number("diameter_m") / 2),
      inertia(part.Number("inertia_kgm2")),
      direction(part.At("clockwise").get<bool>() ? 1 : -1),
      pitch_min(part.At("pitch_deg").at(0)),
      pitch_max(part.At("pitch_deg").at(1)),
      spin_min(part.At("governor_rpm").at(0).get<double>() / kRpm),
      spin_max(part.At("governor_rpm").at(1).get<double>() / kRpm),
      spin_limit(part.Number("max_rpm") / kRpm),
      blades_(part.At("blades").get<int>()),
      lift_slope_(part.Number("lift_slope_per_rad")),
      stall_(DegToRad(part.Number("stall_deg"))),
      drag_min_(part.Number("drag_min")),
      drag_rise_(part.Number("drag_rise")) {
    const auto table = part.At("sections_table").get<std::vector<std::vector<double>>>();
    const std::string where = "propeller/" + part.Id();
    if (pitch_min > pitch_max) throw std::runtime_error(where + ": pitch_deg artan iki sayı olmalı");
    if (table.size() < 2 || table.back()[0] > radius + 1e-6) throw std::runtime_error(where + ": sections_table kökten uca, yarıçap içinde en az iki satır ister");
    const double reference = Interpolate(table, 0.75 * radius, 2);
    constexpr int kCount = 14;
    const double root = table.front()[0], width = (radius - root) / kCount;
    for (int i = 0; i < kCount; ++i) {
        const double r = root + (i + 0.5) * width;
        sections_.push_back({r, width, Interpolate(table, r, 1), DegToRad(Interpolate(table, r, 2) - reference), DegToRad(Interpolate(table, r, 3))});
    }
    const int pitches = Governed() ? static_cast<int>(std::ceil((pitch_max - pitch_min) / kPitchStep)) + 1 : 1;
    table_.resize(pitches);
    for (int i = 0; i < pitches; ++i)
        for (double angle = 0; angle <= 90; angle += kAngleStep)
            table_[i].push_back(Solve(pitches > 1 ? pitch_min + (pitch_max - pitch_min) * i / (pitches - 1) : pitch_min, DegToRad(angle)));
}

// angle: havanın 0,75R'de pervane düzlemine göre geliş açısı. Bileşke hız 1, yoğunluk 1 alınır.
PropellerModel::Load PropellerModel::Solve(double pitch, double angle) const {
    const double inflow = std::sin(angle), spin = std::cos(angle) / (0.75 * radius);
    double thrust = 0, torque = 0;
    for (const Section& s : sections_) {
        const double turn = spin * s.radius;
        double normal = 0, along = 0;  // bir palın birim genişliğine itki ve dönmeye karşı kuvvet
        const auto blade = [&](double induced) {
            const double through = inflow + induced, speed2 = through * through + turn * turn, phi = std::atan2(through, turn);
            const double alpha = DegToRad(pitch) + s.twist - s.zero_lift - phi;
            const double fade = std::clamp((std::abs(alpha) - stall_) / DegToRad(6), 0.0, 1.0);
            const double lift = (1 - fade) * lift_slope_ * alpha + fade * 1.1 * std::sin(2 * alpha);
            const double linear = lift_slope_ * alpha;
            const double drag = (1 - fade) * (drag_min_ + drag_rise_ * linear * linear) + fade * (0.02 + 1.8 * std::sin(alpha) * std::sin(alpha));
            const double pressure = 0.5 * speed2 * s.chord;
            normal = pressure * (lift * std::cos(phi) - drag * std::sin(phi));
            along = pressure * (lift * std::sin(phi) + drag * std::cos(phi));
            // Prandtl uç kaybı
            const double sine = std::max(std::abs(std::sin(phi)), 0.02);
            const double f = blades_ / 2.0 * (radius - s.radius) / (s.radius * sine);
            const double loss = std::max(0.05, 2 / kPi * std::acos(std::min(1.0, std::exp(-f))));
            return blades_ * normal - 4 * kPi * s.radius * loss * std::abs(through) * induced;
        };
        double low = -1.5, high = 1.5;
        for (int i = 0; i < 40; ++i) {
            const double middle = (low + high) / 2;
            (blade(middle) > 0 ? low : high) = middle;
        }
        blade((low + high) / 2);
        thrust += blades_ * normal * s.width;
        torque += blades_ * along * s.radius * s.width;
    }
    const double area = kPi * radius * radius;
    return {thrust / (0.5 * area), torque / (0.5 * area * radius)};
}

PropellerModel::Load PropellerModel::At(double pitch, double spin, double inflow, double density) const {
    const double turn = 0.75 * radius * std::max(spin, 0.0), through = std::max(inflow, 0.0);
    const double speed2 = turn * turn + through * through;
    if (speed2 < 1e-6) return {0, 0};
    const double column = RadToDeg(std::atan2(through, turn)) / kAngleStep;
    const double row = table_.size() > 1 ? std::clamp((pitch - pitch_min) / (pitch_max - pitch_min), 0.0, 1.0) * (table_.size() - 1) : 0;
    const std::size_t c = std::min(static_cast<std::size_t>(column), table_[0].size() - 2);
    const std::size_t r = std::min(static_cast<std::size_t>(row), table_.size() > 1 ? table_.size() - 2 : 0);
    const double u = column - c, v = row - r;
    const auto blend = [&](double Load::*value) {
        const auto along = [&](const std::vector<Load>& line) { return Lerp(line[c].*value, line[c + 1].*value, u); };
        return table_.size() > 1 ? Lerp(along(table_[r]), along(table_[r + 1]), v) : along(table_[0]);
    };
    const double scale = 0.5 * density * speed2 * kPi * radius * radius;
    return {blend(&Load::thrust) * scale, blend(&Load::torque) * scale * radius};
}

double PropellerModel::PitchFor(double torque, double spin, double inflow, double density) const {
    double low = pitch_min, high = pitch_max;
    for (int i = 0; i < 18; ++i) {
        const double middle = (low + high) / 2;
        (At(middle, spin, inflow, density).torque < torque ? low : high) = middle;
    }
    return (low + high) / 2;
}

ShaftEngineModel::ShaftEngineModel(const Definition& part)
    : power(part.At("power_table").get<std::vector<std::vector<double>>>()),
      rated_spin(part.Number("rated_rpm") / kRpm),
      fuel_per_joule(part.Number("fuel_kg_per_kwh") / 3.6e6),
      idle_fuel(part.Number("idle_fuel_kg_s")),
      lag(part.Number("lag_s")),
      start_time(part.Number("start_s")),
      friction_torque(part.Number("friction_torque_nm")),
      idle_spin(part.Number("idle_rpm") / kRpm),
      generator_efficiency(part.Number("generator_efficiency")) {}

// Güç devrin küpüyle artar; hatve ayarlayıcı devri isteğe göre seçer.
double PropellerEngine::WantedSpin(double throttle) const {
    return std::max(propeller_->spin_min, propeller_->spin_max * std::cbrt(std::clamp(throttle, 0.0, 1.0)));
}

PropellerModel::Load PropellerEngine::Steady(double throttle, double inflow, double density, double altitude, double& spin, double& pitch) const {
    const double power = throttle * engine_->MaxPower(altitude);
    pitch = propeller_->pitch_min;
    if (propeller_->Governed()) {
        spin = WantedSpin(throttle);
        pitch = propeller_->PitchFor(power / std::max(spin, engine_->rated_spin), spin, inflow, density);
        return propeller_->At(pitch, spin, inflow, density);
    }
    double low = engine_->idle_spin, high = propeller_->spin_limit;
    for (int i = 0; i < 40; ++i) {
        spin = (low + high) / 2;
        (propeller_->At(pitch, spin, inflow, density).torque < power / std::max(spin, engine_->rated_spin) ? low : high) = spin;
    }
    return propeller_->At(pitch, spin, inflow, density);
}

double PropellerEngine::ThrottleFor(double thrust, double inflow, double density, double altitude, double most) const {
    double low = 0, high = most, spin, pitch;
    for (int i = 0; i < 40; ++i) {
        const double middle = (low + high) / 2;
        (Steady(middle, inflow, density, altitude, spin, pitch).thrust < thrust ? low : high) = middle;
    }
    return (low + high) / 2;
}

void PropellerEngine::Reset(bool running, double throttle, double inflow, double density, double altitude) {
    running_ = running && !failed_;
    start_left_ = 0;
    throttle_ = running_ ? throttle : 0;
    spin_ = 0;
    pitch_ = propeller_->pitch_min;
    load_ = {0, 0};
    if (running_) load_ = Steady(throttle_, inflow, density, altitude, spin_, pitch_);
    else load_ = propeller_->At(pitch_, spin_, inflow, density);
    share_ = throttle_;
    power_ = throttle_ * engine_->MaxPower(altitude) * std::min(1.0, spin_ / engine_->rated_spin);
    fuel_flow_ = running_ ? std::max(engine_->idle_fuel, engine_->fuel_per_joule * power_) : 0;
}

void PropellerEngine::Step(double throttle, bool has_fuel, double inflow, double density, double altitude, double electrical, double dt) {
    if (!has_fuel) Cutoff();
    const double most = engine_->MaxPower(altitude);
    double torque = spin_ > 0.1 ? -engine_->friction_torque : 0;
    fuel_flow_ = power_ = share_ = 0;
    if (Starting()) {
        start_left_ -= dt;
        torque += kStarterShare * most / engine_->rated_spin;
        if (start_left_ <= 0 || spin_ > 0.9 * engine_->idle_spin) {
            start_left_ = 0;
            running_ = true;
        }
    }
    if (running_) {
        throttle_ += (std::clamp(throttle, 0.0, 1.0) - throttle_) * (1 - std::exp(-dt / engine_->lag));
        // Rölanti ayarı motoru söndürmez.
        const double idle = std::clamp((engine_->idle_spin - spin_) / (0.15 * engine_->idle_spin), 0.0, 1.0);
        share_ = std::max(throttle_, 0.5 * idle);
        if (spin_ > propeller_->spin_limit) share_ = 0;
        const double shaft = share_ * most / std::max(spin_, engine_->rated_spin);
        power_ = shaft * spin_;
        torque = shaft - (spin_ > 0.5 * engine_->idle_spin ? electrical / engine_->generator_efficiency / spin_ : 0);
        fuel_flow_ = std::max(engine_->idle_fuel, engine_->fuel_per_joule * power_);
    } else {
        throttle_ = 0;
    }
    if (propeller_->Governed()) {
        const double wanted = running_ ? WantedSpin(throttle_) : propeller_->spin_min;
        pitch_ = propeller_->PitchFor(torque - propeller_->inertia * (wanted - spin_) / kGovernorTime, spin_, inflow, density);
    }
    load_ = propeller_->At(pitch_, spin_, inflow, density);
    spin_ = std::clamp(spin_ + dt * (torque - load_.torque) / propeller_->inertia, 0.0, 1.2 * propeller_->spin_limit);
}

}  // namespace simcore
