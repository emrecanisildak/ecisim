// Pervane ve onu çeviren mil motoru (pistonlu, turbo dizel, turboprop). Pervane bir kez pal elemanı ve momentum
// kuramıyla çözülür, sonuç tablodan okunur (Design.md 10.5).
#pragma once

#include <vector>

#include "simcore/definition.h"

namespace simcore {

struct PropellerModel {
    explicit PropellerModel(const Definition& part);

    struct Load {
        double thrust, torque;  // N; N·m, dönmeye karşı artı
    };
    // spin: rad/s, inflow: pervane ekseni boyunca hava hızı m/s, pitch: 0,75R'deki hatve, derece
    Load At(double pitch, double spin, double inflow, double density) const;
    // Verilen torku çeken hatve; sınırların dışındaysa uç değer.
    double PitchFor(double torque, double spin, double inflow, double density) const;

    double radius, inertia;
    double direction;             // arkadan bakınca saat yönü 1, tersi -1
    double pitch_min, pitch_max;  // derece; eşitse hatve sabittir
    double spin_min, spin_max;    // rad/s, hatve ayarlayıcının aralığı
    double spin_limit;            // rad/s
    bool Governed() const { return pitch_max > pitch_min; }

private:
    Load Solve(double pitch, double angle) const;

    struct Section {
        double radius, width, chord, twist, zero_lift;  // m, m, m, rad (0,75R'ye göre), rad
    };
    std::vector<Section> sections_;
    int blades_;
    double lift_slope_, stall_, drag_min_, drag_rise_;
    std::vector<std::vector<Load>> table_;  // [hatve][ilerleme açısı], boyutsuz
};

struct ShaftEngineModel {
    explicit ShaftEngineModel(const Definition& part);
    double MaxPower(double altitude) const { return Interpolate(power, altitude); }  // W

    std::vector<std::vector<double>> power;  // [basınç irtifası m, W]
    double rated_spin;                       // rad/s; altında tork sabittir
    double fuel_per_joule, idle_fuel;        // kg/J, kg/s
    double lag, start_time;                  // s
    double friction_torque, idle_spin;       // N·m, rad/s
    double generator_efficiency;
};

class PropellerEngine {
public:
    PropellerEngine(const ShaftEngineModel& engine, const PropellerModel& propeller) : engine_(&engine), propeller_(&propeller) {}

    // Çalışan motor verilen gazda dengelenmiş, kapalı motor rüzgârla dönmeyen durumda başlar.
    void Reset(bool running, double throttle, double inflow, double density, double altitude);
    void Start() { if (!running_ && !failed_) start_left_ = engine_->start_time; }
    void Cutoff() { running_ = false; start_left_ = 0; }
    void SetFault(bool failed) { failed_ = failed; if (failed) Cutoff(); }
    void Step(double throttle, bool has_fuel, double inflow, double density, double altitude, double electrical, double dt);

    double ThrottleFor(double thrust, double inflow, double density, double altitude, double most) const;

    bool Running() const { return running_; }
    bool Starting() const { return start_left_ > 0; }
    double Thrust() const { return load_.thrust; }
    double PropellerTorque() const { return load_.torque; }
    double Spin() const { return spin_; }               // rad/s
    double Power() const { return power_; }             // W, mildeki
    double PowerShare() const { return share_; }        // en yüksek gücün oranı
    double Pitch() const { return pitch_; }             // derece
    double FuelFlow() const { return fuel_flow_; }      // kg/s
    const PropellerModel& Propeller() const { return *propeller_; }

private:
    double WantedSpin(double throttle) const;
    PropellerModel::Load Steady(double throttle, double inflow, double density, double altitude, double& spin, double& pitch) const;

    const ShaftEngineModel* engine_;
    const PropellerModel* propeller_;
    PropellerModel::Load load_{0, 0};
    double spin_ = 0, pitch_ = 0, throttle_ = 0, power_ = 0, share_ = 0, fuel_flow_ = 0;
    double start_left_ = 0;
    bool running_ = false, failed_ = false;
};

}  // namespace simcore
