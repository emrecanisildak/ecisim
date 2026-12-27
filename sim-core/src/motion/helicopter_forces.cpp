#include "helicopter_forces.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace simcore {
namespace {

double Square(double v) { return v * v; }

// NASA TM-84281, Ek E: tutunma kaybından sonrası da tanımlı küçük kanat. alpha -π…π.
void SurfaceCoefficients(const TailSurface& s, double slope, double alpha, double& lift, double& drag) {
    const double size = std::abs(alpha), folded = size > kPi / 2 ? kPi - size : size;
    const double stall = std::min(s.max_lift / slope, kPi / 4), peak = slope * stall, after = 1.2 * stall;
    if (folded < stall) lift = slope * folded;
    else if (folded < after) lift = peak - slope * (folded - stall);
    else lift = 0.8 * peak * (1 - Square((folded - after) / (kPi / 2 - after)));
    drag = folded <= 0.35 ? 0.009 + 0.11 * folded * folded : -0.1254 + 0.09415 * folded + 0.977525 * Square(std::sin(folded));
    drag = std::max(drag, 0.009) + lift * lift / (0.8 * kPi * s.aspect_ratio);
    if (size > kPi / 2) lift *= -0.8;  // hava arkadan geliyor
    if (alpha < 0) lift = -lift;
}

}  // namespace

TailRotorModel::TailRotorModel(const Definition& d) {
    if (!d.Has("tail_rotor")) return;
    position = d.Vector("tail_rotor.at_m");
    blades = d.At("tail_rotor.blades");
    radius = d.Number("tail_rotor.radius_m");
    chord = d.Number("tail_rotor.chord_m");
    gear_ratio = d.Number("tail_rotor.gear_ratio");
    lift_slope = d.Number("tail_rotor.lift_slope_per_rad");
    drag = d.Number("tail_rotor.drag");
    max_loading = d.Number("tail_rotor.max_loading");
    induced_factor = d.Number("tail_rotor.induced_factor");
}

SecondRotor::SecondRotor(const Definition& d, const RotorModel& main)
    : rotor(d),
      wash_from_main(d.Number("second_rotor.wash_from_main")),
      wash_to_main(d.Number("second_rotor.wash_to_main")),
      pitch_collective(d.Number("second_rotor.pitch_collective")),
      pitch_cyclic(d.Number("second_rotor.pitch_cyclic")),
      pedal_collective(d.Number("second_rotor.pedal_collective")),
      pedal_cyclic(d.Number("second_rotor.pedal_cyclic")) {
    rotor.position = d.Vector("second_rotor.at_m");
    if (d.Has("second_rotor.speed_trim_table")) speed_trim = d.At("second_rotor.speed_trim_table").get<std::vector<std::vector<double>>>();
    rotor.turn = -main.turn;
}

TailRotorModel::Loads TailRotorModel::Evaluate(double pitch, double omega, double axial, double in_plane, const AirSample& air) const {
    Loads out;
    const double tip = omega * radius;
    if (tip < 1) return out;
    const double area = kPi * radius * radius, solidity = blades * chord / (kPi * radius), mu = in_plane / tip;
    const double scale = air.density * area * tip * tip, largest = max_loading * solidity;
    const auto thrust = [&](double inflow) {
        const double ct = 0.5 * solidity * lift_slope * (pitch / 3 * (1 + 1.5 * mu * mu) - 0.5 * (axial + inflow) / tip);
        return largest * std::tanh(ct / largest) * scale;
    };
    // İtki ile aşağı akım birbirini belirler; f artandır, ikiye bölme güvenlidir.
    double low = -0.2 * tip, high = 0.2 * tip;
    for (int i = 0; i < 18; ++i) {
        const double middle = 0.5 * (low + high);
        const double momentum = 2 * air.density * area * std::max(std::hypot(in_plane, axial + middle), 0.7 * std::abs(middle)) * middle;
        (momentum > thrust(middle) ? high : low) = middle;
    }
    out.inflow = 0.5 * (low + high);
    out.thrust = thrust(out.inflow);
    const double section = drag + 0.3 * Square(6 * out.thrust / (scale * solidity * lift_slope));
    out.drag = 0.25 * solidity * section * mu * scale;
    out.power = out.thrust * (axial + induced_factor * out.inflow) + solidity * section / 8 * (1 + 4.65 * mu * mu) * scale * tip;
    return out;
}

BodyAero::BodyAero(const Definition& d)
    : position(d.Vector("body.at_m")),
      drag(d.Number("body.drag_m2")),
      drag_alpha(d.Number("body.drag_alpha_m2")),
      drag_alpha2(d.Number("body.drag_alpha2_m2")),
      drag_beta2(d.Number("body.drag_beta2_m2")),
      drag_top(d.Number("body.drag_top_m2")),
      drag_side(d.Number("body.drag_side_m2")),
      lift(d.Number("body.lift_m2")),
      lift_alpha(d.Number("body.lift_alpha_m2")),
      side_beta(d.Number("body.side_beta_m2")),
      roll_beta(d.Number("body.roll_beta_m3")),
      pitch(d.Number("body.pitch_m3")),
      pitch_alpha(d.Number("body.pitch_alpha_m3")),
      pitch_top(d.Number("body.pitch_top_m3")),
      yaw_beta(d.Number("body.yaw_beta_m3")),
      yaw_side(d.Number("body.yaw_side_m3")) {}

HelicopterAero::HelicopterAero(const Definition& definition) : rotor(definition), tail(definition), body(definition) {
    if (definition.Has("second_rotor")) second.emplace(definition, rotor);
    if (definition.Has("tail_rotor") == second.has_value())
        throw std::runtime_error("tail_rotor ile second_rotor'dan tam olarak biri yazılmalı: ana rotorun torkunu biri karşılar");
    for (const Json& item : definition.At("tail_surfaces")) {
        TailSurface s;
        s.name = item.at("name");
        s.vertical = item.at("axis") == "vertical";
        s.position = Definition::ToVec3(item.at("at_m"));
        s.area = item.at("area_m2");
        s.aspect_ratio = item.at("aspect_ratio");
        s.sweep = DegToRad(item.at("sweep_deg"));
        s.incidence = DegToRad(item.at("incidence_deg"));
        s.max_lift = item.at("max_lift");
        s.pressure_ratio = item.at("pressure_ratio");
        s.tail_rotor_wash = item.at("tail_rotor_wash");
        if (item.contains("wash_table")) s.wash = item.at("wash_table").get<std::vector<std::vector<double>>>();
        if (item.contains("cyclic_table")) s.incidence_by_cyclic = item.at("cyclic_table").get<std::vector<std::vector<double>>>();
        surfaces.push_back(std::move(s));
    }
}

double HelicopterAero::TorqueReaction(const HelicopterLoads& loads, double inertia_torque) const {
    double reaction = rotor.turn * (loads.rotor.torque + inertia_torque);
    if (second) reaction += second->rotor.turn * (loads.second.torque + inertia_torque);
    return -reaction;
}

double HelicopterAero::Incidence(const TailSurface& s, double cyclic_travel) const {
    return s.incidence + (s.incidence_by_cyclic.empty() ? 0 : DegToRad(Interpolate(s.incidence_by_cyclic, cyclic_travel)));
}

HelicopterLoads HelicopterAero::Evaluate(const HelicopterFlow& flow, const HelicopterCommand& command, const RotorStates& state, double omega) const {
    HelicopterLoads out;
    const auto velocity_at = [&](const Vec3& r) { return flow.velocity + Cross(flow.rates, r); };
    const auto apply = [&](const Vec3& force, const Vec3& r) {
        out.force += force;
        out.moment += Cross(r, force);
    };

    RotorCommand first = command.rotor;
    Vec3 main_velocity = velocity_at(rotor.position);
    if (second) {
        const SecondRotor& s = *second;
        const double collective = s.pedal_collective * command.tail - s.pitch_collective * command.rotor.forward, right = s.pedal_cyclic * command.tail;
        const double forward = s.pitch_cyclic * command.rotor.forward + (s.speed_trim.empty() ? 0 : DegToRad(Interpolate(s.speed_trim, flow.velocity.x)));
        first = {command.rotor.collective + collective, forward, command.rotor.right + right};
        const RotorCommand other{command.rotor.collective - collective, first.forward, command.rotor.right - right};
        Vec3 velocity = velocity_at(s.rotor.position);
        velocity.z += s.wash_from_main * state.main.inflow;  // akan hava aşağı gider: rotor yükseliyormuş gibi
        main_velocity.z += s.wash_to_main * state.second.inflow;
        const double height = flow.hub_height + s.rotor.position.z - rotor.position.z;
        out.second = s.rotor.Evaluate({velocity, flow.rates, height, flow.air}, other, state.second, omega);
        apply(out.second.force, s.rotor.position);
        out.moment += out.second.moment;
    }
    out.rotor = rotor.Evaluate({main_velocity, flow.rates, flow.hub_height, flow.air}, first, state.main, omega);
    apply(out.rotor.force, rotor.position);
    out.moment += out.rotor.moment;
    const double wake = out.rotor.wake_angle;

    // Kuyruk rotoru, ana rotorun gövdeye verdiği ters torku karşılar: saat yönünün tersi rotorda sağa iter.
    const Vec3 push{0, -rotor.turn, 0};
    const Vec3 tail_velocity = velocity_at(tail.position);
    const double axial = Dot(tail_velocity, push), in_plane = std::hypot(tail_velocity.x, tail_velocity.z);
    out.tail = tail.Evaluate(command.tail, omega * tail.gear_ratio, axial, in_plane, flow.air);
    Vec3 tail_force = push * out.tail.thrust;
    if (in_plane > 0.1) tail_force -= Vec3{tail_velocity.x, 0, tail_velocity.z} * (out.tail.drag / in_plane);
    apply(tail_force, tail.position);

    {  // gövde: küçük açılarda doğrusal katsayılar, 30°'den sonra yassı gövde sürüklemesi
        const double wash = (1.299 + wake * (0.671 + wake * (-1.172 + 0.351 * wake))) * state.main.inflow;
        const Vec3 v = flow.velocity;
        const double ahead = v.x, right = -v.y, down = -v.z - wash;
        const double speed = std::sqrt(ahead * ahead + right * right + down * down);
        if (speed > 0.01) {
            const double q = 0.5 * flow.air.density * speed * speed;
            const double alpha = std::atan2(down, ahead), beta = std::asin(std::clamp(right / speed, -1.0, 1.0));
            const double sa = std::sin(alpha), ca = std::cos(alpha), sb = std::sin(beta), cb = std::cos(beta);
            const double large = std::clamp((RadToDeg(std::acos(std::clamp(ahead / speed, -1.0, 1.0))) - 15) / 15, 0.0, 1.0), small = 1 - large;
            const double lift = small * (body.lift + body.lift_alpha * alpha) + large * body.drag_top * std::abs(sa) * sa * ca;
            const double drag = small * (body.drag + body.drag_alpha * alpha + body.drag_alpha2 * alpha * alpha + body.drag_beta2 * beta * beta) +
                                large * (body.drag_top * std::abs(sa) * sa * sa + body.drag_side * std::abs(sb) * sb * sb);
            const double side = small * body.side_beta * beta - large * body.drag_side * std::abs(sb) * sb * cb;
            const double roll = small * body.roll_beta * beta;
            const double pitch = small * (body.pitch + body.pitch_alpha * alpha) + large * body.pitch_top * std::abs(sa) * sa;
            const double yaw = small * body.yaw_beta * beta + large * body.yaw_side * std::abs(sb) * sb;
            // Rüzgâr ekseninden ileri-sağ-aşağıya, oradan ileri-sol-yukarıya.
            const Vec3 force{q * (-drag * cb * ca - side * sb * ca + lift * sa), -q * (side * cb - drag * sb), -q * (-lift * ca - drag * cb * sa - side * sb * sa)};
            apply(force, body.position);
            out.moment += Vec3{q * (roll * cb * ca - pitch * sb * ca - yaw * sa), -q * (pitch * cb + roll * sb), -q * (yaw * ca + roll * cb * sa - pitch * sb * sa)};
        }
    }

    for (const TailSurface& s : surfaces) {
        Vec3 v = velocity_at(s.position);
        if (!s.wash.empty()) v.z += Interpolate(s.wash, RadToDeg(wake)) * state.main.inflow;
        v += push * (s.tail_rotor_wash * out.tail.inflow);
        const double normal = s.vertical ? v.y : v.z, sideways = s.vertical ? v.z : v.y;
        const double speed = std::sqrt(v.x * v.x + normal * normal + sideways * sideways);
        if (speed < 0.1) continue;
        const double skew = std::asin(std::clamp(sideways / speed, -1.0, 1.0));
        const double slope = std::max(2 * kPi / (1 + 2 / s.aspect_ratio) * Square(std::cos(skew + s.sweep)), 0.1);
        const double flow_angle = std::atan2(-normal, v.x);
        double lift, drag;
        SurfaceCoefficients(s, slope, std::remainder(flow_angle + Incidence(s, command.cyclic_travel), 2 * kPi), lift, drag);
        const double q = 0.5 * flow.air.density * speed * speed * s.area * s.pressure_ratio;
        const double sf = std::sin(flow_angle), cf = std::cos(flow_angle);
        const double ahead = q * (lift * sf - drag * cf), up = q * (lift * cf + drag * sf);
        apply(s.vertical ? Vec3{ahead, up, 0} : Vec3{ahead, 0, up}, s.position);
    }
    return out;
}

}  // namespace simcore
