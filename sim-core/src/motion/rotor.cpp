#include "rotor.h"

#include <algorithm>
#include <array>
#include <cmath>

namespace simcore {
namespace {

constexpr int kAzimuths = 12;
constexpr int kElements = 12;  // sonuncusu kaldırma taşımayan uçtur

struct Azimuth {
    double cos, sin;
};
const std::array<Azimuth, kAzimuths> kCircle = [] {
    std::array<Azimuth, kAzimuths> circle;
    for (int i = 0; i < kAzimuths; ++i) circle[i] = {std::cos(2 * kPi * (i + 0.5) / kAzimuths), std::sin(2 * kPi * (i + 0.5) / kAzimuths)};
    return circle;
}();

// Dikey alçalmada ölçülen aşağı akım, v/vh = f(Vc/vh). Leishman, Principles of Helicopter Aerodynamics, denklem 2.96.
double DescentInflow(double x) {
    if (x < -2) return -x / 2 - std::sqrt(x * x / 4 - 1);
    return 1 - 1.125 * x - 1.372 * x * x - 1.718 * x * x * x - 0.655 * x * x * x * x;
}

}  // namespace

RotorModel::RotorModel(const Definition& d)
    : position(d.Vector("main_rotor.at_m")),
      blades(d.At("main_rotor.blades")),
      radius(d.Number("main_rotor.radius_m")),
      chord(d.Number("main_rotor.chord_m")),
      cutout(d.Number("main_rotor.cutout") * radius),
      twist(DegToRad(d.Number("main_rotor.twist_deg"))),
      cone(DegToRad(d.Number("main_rotor.cone_deg"))),
      flap_inertia(d.Number("main_rotor.flap_inertia_kgm2")),
      flap_stop(DegToRad(d.Number("main_rotor.flap_stop_deg"))),
      hub_stiffness(d.Number("main_rotor.hub_stiffness_nm_per_rad")),
      speed(d.Number("main_rotor.speed_rpm") * kPi / 30),
      turn(d.At("main_rotor.clockwise") ? -1 : 1),
      tip_loss(d.Number("main_rotor.tip_loss")),
      induced_factor(d.Number("main_rotor.induced_factor")),
      induced_growth(d.Number("main_rotor.induced_growth")),
      drag_factor(d.Number("main_rotor.drag_factor")),
      ground_effect(d.Number("main_rotor.ground_effect")),
      airfoil(std::make_unique<Airfoil>(d.Part("airfoil", d.At("main_rotor.airfoil")))) {}

RotorLoads RotorModel::Evaluate(const RotorFlow& flow, const RotorCommand& command, const RotorState& state, double omega) const {
    // Saat yönünde dönen rotor, y ekseni aynalanmış saat yönünün tersi rotordur.
    const double u = flow.velocity.x, v = turn * flow.velocity.y, w = flow.velocity.z;
    const double p = turn * flow.rates.x, q = flow.rates.y, r = turn * flow.rates.z;
    const double cyclic_right = turn * command.right, tilt_right = turn * state.right;

    const double in_plane = std::hypot(u, v);
    const double climb = w - state.aft * u - tilt_right * v;  // disk düzlemine dik hız
    RotorLoads out;
    out.wake_angle = std::atan2(in_plane, std::max(climb + state.inflow, 1e-3));

    // Yer etkisi: Hayden biçimi. İleri hızla kaybolur.
    const double hover_flow = std::max(std::abs(state.inflow), 1.0);
    const double closeness = 2 * radius / std::max(flow.height, 0.5 * radius);
    const double ground = 1 / (1 + ground_effect * closeness * closeness / (1 + in_plane * in_plane / (hover_flow * hover_flow)));
    // Hızlandıkça iz düzgünlüğünü yitirir, aynı itki daha çok güç ister.
    const double advance = in_plane / std::max(omega * radius, 1.0);
    const double inflow = state.inflow * (induced_factor + induced_growth * advance) * ground;
    // Aşağı akım diskin arkasında daha güçlüdür (Pitt-Peters).
    const double skew = 15 * kPi / 32 * std::tan(0.5 * out.wake_angle);
    const double skew_cos = in_plane > 0.1 ? skew * u / in_plane / radius : 0, skew_sin = in_plane > 0.1 ? skew * v / in_plane / radius : 0;

    const double tip = tip_loss * radius;
    const double span = (tip - cutout) / (kElements - 1);
    std::array<double, kElements> radials, widths;
    for (int i = 0; i < kElements; ++i) {
        const bool is_tip = i == kElements - 1;
        widths[i] = is_tip ? radius - tip : span;
        radials[i] = is_tip ? 0.5 * (radius + tip) : cutout + (i + 0.5) * span;
    }

    struct Section {
        double tangent, normal, alpha;
    };
    std::array<std::array<Section, kElements>, kAzimuths> disk_flow;
    for (int j = 0; j < kAzimuths; ++j) {
        const Azimuth& at = kCircle[j];
        const double flap = cone - state.aft * at.cos - tilt_right * at.sin;
        const double flap_rate = omega * (state.aft * at.sin - tilt_right * at.cos);
        const double pitch_root = command.collective - cyclic_right * at.cos - command.forward * at.sin;
        // Gövdenin dönüşü palin hızına yarıçapla orantılı eklenir; hızlar yarıçapta doğrusaldır.
        const double tangent_0 = u * at.sin - v * at.cos, tangent_r = omega + r + flap * (q * at.sin + p * at.cos);
        const double radial_0 = -u * at.cos - v * at.sin;
        const double normal_0 = w - flap * radial_0 + inflow;
        const double normal_r = flap_rate + q * at.cos - p * at.sin + inflow * (skew_cos * at.cos + skew_sin * at.sin);
        for (int i = 0; i < kElements; ++i) {
            const double ut = tangent_0 + tangent_r * radials[i], un = normal_0 + normal_r * radials[i];
            double alpha = pitch_root + twist * radials[i] / radius - std::atan2(un, ut);
            if (alpha > kPi) alpha -= 2 * kPi;
            else if (alpha < -kPi) alpha += 2 * kPi;
            disk_flow[j][i] = {ut, un, alpha};
        }
    }

    const double turn_rate = omega * kAzimuths / (4 * kPi);  // komşu iki açının farkından türev
    double fx = 0, fy = 0, fz = 0, torque = 0, flap_cos = 0, flap_sin = 0, stalled = 0;
    for (int j = 0; j < kAzimuths; ++j) {
        const Azimuth& at = kCircle[j];
        const auto &before = disk_flow[(j + kAzimuths - 1) % kAzimuths], &after = disk_flow[(j + 1) % kAzimuths];
        const double flap = cone - state.aft * at.cos - tilt_right * at.sin;
        const double radial_0 = -u * at.cos - v * at.sin;
        double lift_sum = 0, drag_sum = 0, radial_sum = 0, moment = 0;
        for (int i = 0; i < kElements; ++i) {
            const auto [ut, un, alpha] = disk_flow[j][i];
            const double radial = radials[i], width = widths[i];
            const double speed2 = ut * ut + un * un, total = std::sqrt(speed2);
            if (total < 1e-3) continue;
            const double pitching = (after[i].alpha - before[i].alpha) * turn_rate * chord / (2 * total);
            Airfoil::Coefficients c = airfoil->At(alpha, total / flow.air.sound_speed, pitching);
            if (i == kElements - 1) c.lift = 0;
            c.drag *= drag_factor;
            const double k = 0.5 * flow.air.density * chord * width;
            // Sürükleme, pal boyunca akan havayı da içeren hızın yönündedir.
            const double lift = k * c.lift * total, drag = k * c.drag * std::sqrt(speed2 + radial_0 * radial_0);
            const double normal = lift * ut - drag * un, tangent = -(lift * un + drag * ut);
            lift_sum += normal;
            drag_sum += tangent;
            radial_sum += drag * radial_0;
            moment += normal * radial;
            torque -= tangent * radial;
            if (c.stalled && ut > 0) stalled += width * radial;
        }
        const double outward = -radial_sum - lift_sum * flap;  // palin ucuna doğru artı
        fx += drag_sum * at.sin - outward * at.cos;
        fy += -drag_sum * at.cos - outward * at.sin;
        fz += lift_sum;
        flap_cos += moment * at.cos;
        flap_sin += moment * at.sin;
    }
    const double share = static_cast<double>(blades) / kAzimuths;
    out.force = {fx * share, turn * fy * share, fz * share};
    out.moment = {hub_stiffness * state.right, -hub_stiffness * state.aft, 0};
    out.torque = torque * share;
    out.stalled = stalled / kAzimuths / (0.5 * radius * radius);

    // Çırpma: β'' + Ω²β = M/I + 2Ω(p·cosψ + q·sinψ), ilk harmonikte. Hızlı salınım (2Ω) atılır.
    const double gain = 1 / (kAzimuths * flap_inertia * std::max(omega, 1.0));
    out.rate.aft = flap_sin * gain + q;
    out.rate.right = turn * (-flap_cos * gain - p);

    // Aşağı akım: görünür kütle ρ·R·A·8/(3π) ile momentum dengesine yaklaşır.
    const double thrust = out.force.z, disk = 2 * flow.air.density * Area();
    const double hover = std::sqrt(std::abs(thrust) / disk);
    const double through = std::hypot(in_plane, climb + state.inflow);
    const double mixing = std::max(through, 0.5 * hover);
    double target = thrust / (disk * std::max(mixing, 0.1));
    if (thrust > 0 && climb < 0 && hover > 0.1) {
        const double x = climb / hover;
        const double weight = std::clamp(1.5 - in_plane / hover, 0.0, 1.0) * std::min(1.0, -4 * x);
        target += weight * (DescentInflow(x) * hover - target);
        out.vortex = weight * std::clamp(1 - std::abs(x + 1.0) / 0.75, 0.0, 1.0);
    }
    out.rate.inflow = (target - state.inflow) * 2 * mixing * 3 * kPi / (8 * radius);
    return out;
}

}  // namespace simcore
