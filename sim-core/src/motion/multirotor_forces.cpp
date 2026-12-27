#include "multirotor_forces.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

#include "simcore/grid.h"

namespace simcore {
namespace {

constexpr std::size_t kMostRotors = 16;
constexpr double kStub = 0.2;            // kırık pervanenin sürtünme torku / sağlamınki
constexpr double kLowestSpeed = 1;       // rad/s; duran rotorda oranlar tanımsız kalmasın
constexpr double kTurbulenceTime = 0.08; // s
constexpr double kTurbulence = 0.1;      // itkinin oranı, standart sapma

double StepOf(const std::vector<double>& points, const std::string& what) {
    const double step = points.at(1) - points.at(0);
    for (std::size_t i = 1; i < points.size(); ++i)
        if (std::abs(points[i] - points[i - 1] - step) > 1e-6) throw std::runtime_error(what + ": noktalar eşit aralıklı olmalı");
    return step;
}

}  // namespace

RotorTable::RotorTable(const Definition& rotor) : radius(rotor.Number("radius_m")), inertia(rotor.Number("inertia_kgm2")) {
    const char* const names[] = {"thrust", "torque", "side_force", "roll_moment", "pitch_moment"};
    double RotorCoefficients::*const fields[] = {&RotorCoefficients::thrust, &RotorCoefficients::torque, &RotorCoefficients::side_force,
                                                 &RotorCoefficients::roll_moment, &RotorCoefficients::pitch_moment};
    const Grid first(rotor.At("thrust"));
    const std::vector<double>&advance = first.Points().at(0), &climb = first.Points().at(1);
    if (advance.front() != 0) throw std::runtime_error(rotor.Id() + ".thrust: ilerleme oranı 0'dan başlamalı");
    advance_step_ = StepOf(advance, rotor.Id() + ".thrust");
    climb_step_ = StepOf(climb, rotor.Id() + ".thrust");
    climb_start_ = climb.front();
    advances_ = static_cast<int>(advance.size());
    climbs_ = static_cast<int>(climb.size());
    values_.resize(advance.size() * climb.size());
    for (int k = 0; k < 5; ++k) {
        const Grid grid(rotor.At(names[k]));
        if (grid.Points() != first.Points()) throw std::runtime_error(rotor.Id() + "." + names[k] + ": noktalar thrust tablosununkilerle aynı olmalı");
        for (std::size_t i = 0; i < values_.size(); ++i) values_[i].*fields[k] = grid.Values()[i];
    }
}

RotorCoefficients RotorTable::At(double advance, double climb) const {
    if (!std::isfinite(advance) || !std::isfinite(climb)) return {};  // bozuk durum tablonun dışını okutmasın
    const double a = std::clamp(advance / advance_step_, 0.0, advances_ - 1.0), c = std::clamp((climb - climb_start_) / climb_step_, 0.0, climbs_ - 1.0);
    const int i = std::min(static_cast<int>(a), advances_ - 2), j = std::min(static_cast<int>(c), climbs_ - 2);
    const double u = a - i, v = c - j;
    const RotorCoefficients* p = &values_[static_cast<std::size_t>(i * climbs_ + j)];
    const RotorCoefficients* q = p + climbs_;
    const double w[] = {(1 - u) * (1 - v), (1 - u) * v, u * (1 - v), u * v};
    const auto blend = [&](double RotorCoefficients::*f) { return w[0] * p[0].*f + w[1] * p[1].*f + w[2] * q[0].*f + w[3] * q[1].*f; };
    return {blend(&RotorCoefficients::thrust), blend(&RotorCoefficients::torque), blend(&RotorCoefficients::side_force),
            blend(&RotorCoefficients::roll_moment), blend(&RotorCoefficients::pitch_moment)};
}

DroneMotorModel::DroneMotorModel(const Definition& motor)
    : torque_constant(60 / (2 * kPi * motor.Number("kv_rpm_per_v"))),
      resistance(motor.Number("resistance_ohm")),
      idle_current(motor.Number("idle_current_a")),
      current_per_speed(motor.Number("current_per_speed_as")),
      driver_efficiency(motor.Number("driver_efficiency")),
      max_current(motor.Number("max_current_a")) {}

MultirotorAero::MultirotorAero(const Definition& definition) {
    for (const Json& item : definition.At("rotors")) {
        RotorInstall rotor{item.at("name"), Definition::ToVec3(item.at("at_m")), item.at("spin") == "ccw" ? 1.0 : -1.0,
                           RotorTable(definition.Part("drone_rotor", item.at("rotor"))), DroneMotorModel(definition.Part("drone_motor", item.at("motor")))};
        const RotorCoefficients hover = rotor.table.At(0, 0);
        const double r = rotor.table.radius;
        rotor.thrust_factor = hover.thrust * kPi * r * r * r * r;
        rotor.torque_arm = hover.torque / hover.thrust * r;
        rotors.push_back(std::move(rotor));
    }
    if (rotors.size() < 4 || rotors.size() > kMostRotors) throw std::runtime_error("rotors: 4 ile 16 arasında rotor gerekir");
    body_at = Definition::ToVec3(definition.At("body.at_m"));
    body_table = definition.At("body.table").get<std::vector<std::vector<double>>>();
    for (auto& row : body_table) row[0] = DegToRad(row[0]);
    vertical_area = definition.Number("body.vertical_area_m2");
    rotation_drag = definition.Number("body.rotation_drag_m5");
    thrust_loss = definition.Number("interference.thrust_loss");
    thrust_loss_speed = definition.Number("interference.thrust_loss_speed_mps");
    wake = definition.Number("interference.wake");
    side_force_factor = definition.Number("interference.side_force_factor");
    moment_factor = definition.Number("interference.moment_factor");
    blade_drag = definition.Number("interference.blade_drag");
    induced_factor = definition.Number("interference.induced_factor");
    vortex_loss = definition.Number("interference.vortex_loss");
    ground_effect = definition.Number("interference.ground_effect");
    // Gövdenin kestiği itki askıda hep vardır; dağıtım onu da hesaba katar.
    for (RotorInstall& rotor : rotors) {
        rotor.thrust_factor *= 1 - thrust_loss;
        rotor.torque_arm /= 1 - thrust_loss;
    }
}

MultirotorLoads DroneRotorLoads(const MultirotorAero& aero, const MultirotorFlow& flow, std::vector<DroneRotorState>& rotors, std::vector<DroneRotorLoad>& loads,
                           const std::vector<double>& heights, double (*noise)(void*), void* noise_state, double dt) {
    MultirotorLoads out;
    const std::size_t count = aero.rotors.size();
    const double forward = std::hypot(flow.velocity.x, flow.velocity.y);
    const double ex = forward > 1e-3 ? flow.velocity.x / forward : 0, ey = forward > 1e-3 ? flow.velocity.y / forward : 0;
    const double kept = 1 - aero.thrust_loss / (1 + forward * forward / (aero.thrust_loss_speed * aero.thrust_loss_speed));

    // Her rotorun aşağı akımı, önceki adımın itkisinden: arkadaki rotor bunun içinde kalır.
    double inflow[kMostRotors];
    for (std::size_t i = 0; i < count; ++i) {
        const double r = aero.rotors[i].table.radius;
        const double x = std::max(rotors[i].thrust, 0.05) / (2 * flow.density * kPi * r * r);
        inflow[i] = aero.induced_factor * x / std::hypot(forward, 1.1 * std::sqrt(x) + std::max(flow.velocity.z, 0.0));
    }

    for (std::size_t i = 0; i < count; ++i) {
        const RotorInstall& rotor = aero.rotors[i];
        DroneRotorState& state = rotors[i];
        loads[i].torque = 0;
        const double radius = rotor.table.radius;
        if (state.broken) {  // kalan pal parçaları kaldırmaz ama havayı döver
            state.thrust = 0;
            loads[i].torque = kStub * rotor.torque_arm * rotor.thrust_factor * flow.density * state.speed * state.speed;
            continue;
        }
        double upwash = 0;
        if (forward > 0.1)
            for (std::size_t j = 0; j < count; ++j) {
                if (j == i) continue;
                const Vec3 to = aero.rotors[j].at - rotor.at;
                const double ahead = to.x * ex + to.y * ey, beside = to.y * ex - to.x * ey;
                if (ahead > 0)
                    upwash += aero.wake * inflow[j] * forward / (forward + inflow[j] + 1e-9) * std::exp(-beside * beside / (radius * radius));
            }
        const Vec3 v = flow.velocity + Cross(flow.rates, rotor.at);
        const double speed = std::max(state.speed, kLowestSpeed), tip = speed * radius, side = std::hypot(v.x, v.y);
        const RotorCoefficients c = rotor.table.At(side / tip, (v.z + upwash) / tip);
        const double q = flow.density * kPi * radius * radius * tip * tip;
        double thrust = c.thrust * q * kept;

        // Hızlı alçalmada rotor kendi akımına girer: en çok vortex_loss kadar itki kaybı ve sarsıntı.
        if (noise && v.z < -0.5) {
            const double vh = std::sqrt(std::max(thrust, 0.1) / (2 * flow.density * kPi * radius * radius)), sink = v.z / vh;
            const double depth = std::exp(-std::pow((sink + 1.2) / 0.35, 2)) * std::max(0.0, 1 - 0.3 * std::max(0.0, side / vh - 1));
            if (depth > 1e-3) {
                const double a = dt / kTurbulenceTime;
                state.turbulence += -a * state.turbulence + std::sqrt(2 * a) * noise(noise_state) * kTurbulence;
                thrust *= 1 - aero.vortex_loss * depth + state.turbulence * depth;
                out.vortex = std::max(out.vortex, depth);
            }
        }
        if (aero.ground_effect > 0 && heights[i] < 4 * radius) {
            const double h = std::max(heights[i], 0.6 * radius), vh = std::max(inflow[i], 0.1);
            const double gain = radius / (4 * h);
            thrust *= 1 + aero.ground_effect * (1 / (1 - gain * gain / (1 + side * side / (vh * vh))) - 1);
        }

        const double torque = c.torque * q * radius;
        const double drag = aero.side_force_factor * c.side_force * q + aero.blade_drag * c.thrust * q * side / tip;
        const double dx = side > 1e-3 ? v.x / side : 0, dy = side > 1e-3 ? v.y / side : 0;
        const Vec3 force{-drag * dx, -drag * dy, thrust};
        out.force += force;
        out.moment += Cross(rotor.at, force);
        // Hava torku gövdeyi rotorun tersine döndürür; ilerleyen palin fazla kaldırması yana, arka tarafınki öne arkaya devirir.
        const double advancing = -rotor.spin * c.roll_moment * q * radius, rear = aero.moment_factor * c.pitch_moment * q * radius;
        out.moment += {advancing * dx - rear * dy, advancing * dy + rear * dx, -rotor.spin * torque};
        const double momentum = rotor.spin * rotor.table.inertia * speed;  // jiroskop
        out.moment += {-flow.rates.y * momentum, flow.rates.x * momentum, 0};
        loads[i].torque = torque;
        state.thrust = thrust;
    }
    return out;
}

MultirotorLoads DroneBodyLoads(const MultirotorAero& aero, const MultirotorFlow& flow) {
    MultirotorLoads out;
    out.moment = flow.rates * (-0.5 * flow.density * aero.rotation_drag * Norm(flow.rates));
    const Vec3& v = flow.velocity;
    const double forward = std::hypot(v.x, v.y), pressure = 0.5 * flow.density * Dot(v, v);
    if (pressure < 1e-6) return out;
    const double ex = forward > 1e-3 ? v.x / forward : 0, ey = forward > 1e-3 ? v.y / forward : 0;
    const double angle = std::atan2(-v.z, forward);  // hava alttan gelince artı
    double along = Interpolate(aero.body_table, angle, 1), up = Interpolate(aero.body_table, angle, 2), moment = Interpolate(aero.body_table, angle, 3);
    const double edge = angle > 0 ? aero.body_table.back()[0] : -aero.body_table.front()[0];
    if (std::abs(angle) > edge) {  // ölçümün dışında dik akışa doğru geçiş
        const double g = (std::abs(angle) - edge) / (kPi / 2 - edge);
        along *= 1 - g;
        moment *= 1 - g;
        up = (1 - g) * up + g * std::copysign(aero.vertical_area, angle);
    }
    out.force = {-pressure * along * ex, -pressure * along * ey, pressure * up};
    out.moment += Cross(aero.body_at, out.force) + Vec3{pressure * moment * ey, -pressure * moment * ex, 0};
    return out;
}

}  // namespace simcore
