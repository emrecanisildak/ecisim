#include "helicopter_model.h"

#include <array>
#include <cmath>
#include <stdexcept>

namespace simcore {
namespace {

Travel ReadTravel(const Definition& d, const char* path) {
    const Json& range = d.At(path);
    const Travel travel{DegToRad(range.at(0)), DegToRad(range.at(1))};
    if (travel.low == travel.high) throw std::runtime_error(std::string(path) + ": iki uç aynı olamaz");
    return travel;
}

constexpr int kUnknowns = 12;  // ikinci rotor yoksa ilk 9'u
using Column = std::array<double, kUnknowns>;

// Kısmi pivotlu Gauss yok etme; tekil sistemde false.
bool Solve(std::array<Column, kUnknowns>& a, Column& b, int count) {
    for (int col = 0; col < count; ++col) {
        int pivot = col;
        for (int row = col + 1; row < count; ++row)
            if (std::abs(a[row][col]) > std::abs(a[pivot][col])) pivot = row;
        if (std::abs(a[pivot][col]) < 1e-12) return false;
        std::swap(a[pivot], a[col]);
        std::swap(b[pivot], b[col]);
        for (int row = col + 1; row < count; ++row) {
            const double f = a[row][col] / a[col][col];
            for (int k = col; k < count; ++k) a[row][k] -= f * a[col][k];
            b[row] -= f * b[col];
        }
    }
    for (int row = count - 1; row >= 0; --row) {
        for (int k = row + 1; k < count; ++k) b[row] -= a[row][k] * b[k];
        b[row] /= a[row][row];
    }
    return true;
}

}  // namespace

HelicopterModel::HelicopterModel(const Definition& d) : hull(d), aero(d), file(d) {
    rig.collective = ReadTravel(d, "controls.collective_deg");
    rig.forward = ReadTravel(d, "controls.cyclic_forward_deg");
    rig.right = ReadTravel(d, "controls.cyclic_right_deg");
    rig.tail = ReadTravel(d, "controls.tail_deg");
    rig.cyclic_lag = d.Number("controls.cyclic_lag_s");
    rig.collective_lag = d.Number("controls.collective_lag_s");
    rig.tail_lag = d.Number("controls.tail_lag_s");

    drive = {d.Number("transmission.inertia_kgm2"), d.Number("transmission.loss"),         d.Number("transmission.accessory_w"),
             d.Number("transmission.limit_w"),      d.Number("transmission.continuous_w"), d.Number("transmission.governor_w_per_rad_s")};
    if (d.Has("transmission.rotor_brake_nm")) drive.brake = d.Number("transmission.rotor_brake_nm");
    for (const Json& item : d.At("engines")) engines.push_back({item.at("name"), TurboshaftModel(d.Part("turboshaft", item.at("engine")))});
    if (engines.empty()) throw std::runtime_error("engines: helikopterde en az bir motor gerekir");

    if (d.Has("sas")) sas = SasModel{d.Number("sas.authority"), SasAxisModel(d.At("sas.pitch")), SasAxisModel(d.At("sas.roll")), SasAxisModel(d.At("sas.yaw"))};

    const Definition& gear = d.Part("gear", d.At("gear"));
    if (gear.At("retractable")) throw std::runtime_error("gear/" + gear.Id() + ": helikopterde toplanan takım henüz desteklenmiyor");
    for (const Json& w : gear.At("wheels"))
        contacts.push_back({w.at("name"), Definition::ToVec3(w.at("at_m")), w.at("spring_n_per_m"), DegToRad(w.at("steer_max_deg"))});
    wheel_count = contacts.size();
    for (const Json& s : gear.At("skids")) contacts.push_back({s.at("name"), Definition::ToVec3(s.at("at_m")), s.at("spring_n_per_m"), 0});
    if (contacts.empty()) throw std::runtime_error("gear/" + gear.Id() + ": tekerlek veya kızak gerekir");

    max_speed = d.Number("limits.speed_m_s");
    rotor_low = d.At("limits.rotor_rpm").at(0).get<double>() * kPi / 30 / aero.rotor.speed;
    rotor_high = d.At("limits.rotor_rpm").at(1).get<double>() * kPi / 30 / aero.rotor.speed;
    max_mass = d.Number("limits.max_mass_kg");
    cg_aft = d.At("limits.cg_x_m").at(0);
    cg_forward = d.At("limits.cg_x_m").at(1);
    cg_side = d.Number("limits.cg_y_m");
    if (rotor_low >= 1 || rotor_high <= 1) throw std::runtime_error("limits.rotor_rpm: anma devri iki sınırın arasında olmalı");
}

double PowerRequired(const HelicopterModel& model, const HelicopterLoads& loads, double omega) {
    return (loads.Torque() * omega + loads.tail.power + model.drive.accessory) / (1 - model.drive.loss);
}

LoadCheck CheckLoad(const HelicopterModel& model, const MassProperties& mass, const AirSample& air) {
    LoadCheck out;
    out.within_limits = mass.mass <= model.max_mass && mass.cg.x >= model.cg_aft && mass.cg.x <= model.cg_forward && std::abs(mass.cg.y) <= model.cg_side;
    const HelicopterTrim hover = FindTrim(model, mass, air, 0, 0, 1000);
    double available = 0;
    for (const TurboshaftInstall& install : model.engines) available += install.engine.Available(air);
    available = std::min(available, model.drive.limit);
    if (!hover.converged) return {-1, 0, out.within_limits};
    out.power_margin = 1 - hover.power / available;
    out.cyclic_margin = 1 - std::max(std::abs(model.rig.forward.PositionOf(hover.command.rotor.forward)), std::abs(model.rig.right.PositionOf(hover.command.rotor.right)));
    return out;
}

HelicopterTrim FindTrim(const HelicopterModel& model, const MassProperties& mass, const AirSample& air, double speed, double climb,
                        double height_above_ground, const Vec3& extra_force, const Vec3& extra_moment) {
    const HelicopterAero& aero = model.aero;
    const double weight = mass.mass * kGravity, omega = aero.rotor.speed;
    const int count = aero.second ? kUnknowns : 9;
    HelicopterTrim trim;
    HelicopterLoads loads;

    const auto unpack = [&](const Column& x) {
        trim.command.rotor = {x[0], x[1], x[2]};
        trim.command.tail = x[3];
        trim.command.cyclic_travel = std::clamp(model.rig.forward.PositionOf(x[1]), -1.0, 1.0);
        trim.pitch = x[4];
        trim.roll = x[5];
        trim.rotor = {{x[6], x[7], x[8] * 10}, {x[9], x[10], x[11] * 10}};
    };
    const auto residual = [&](const Column& x) {
        unpack(x);
        const double st = std::sin(trim.pitch), ct = std::cos(trim.pitch), sr = std::sin(trim.roll), cr = std::cos(trim.roll);
        // Dünyada ileri ve yukarı yönlerinin gövde eksenindeki karşılığı (yatış sağa artı).
        const Vec3 ahead{ct, -st * sr, -st * cr}, up{st, ct * sr, ct * cr};
        HelicopterFlow flow;
        flow.velocity = ahead * speed + up * climb;
        flow.air = air;
        flow.hub_height = height_above_ground + aero.rotor.position.z;
        loads = aero.Evaluate(flow, trim.command, trim.rotor, omega);
        Vec3 moment = loads.moment + extra_moment - Cross(mass.cg, up) * weight;
        moment.z += aero.TorqueReaction(loads, 0);
        const Vec3 force = loads.force + extra_force - up * weight;
        return Column{force.x / weight, force.y / weight, force.z / weight, moment.x / weight, moment.y / weight, moment.z / weight,
                      loads.rotor.rate.aft, loads.rotor.rate.right, loads.rotor.rate.inflow * 0.05,
                      loads.second.rate.aft, loads.second.rate.right, loads.second.rate.inflow * 0.05};
    };
    const auto size = [&](const Column& f) {
        double sum = 0;
        for (int i = 0; i < count; ++i) sum += f[i] * f[i];
        return std::sqrt(sum);
    };

    const double hover = std::sqrt(weight / (2 * air.density * aero.rotor.Area() * (aero.second ? 2 : 1)));
    const double inflow = hover * hover / std::max(hover, speed) / 10;
    Column x{DegToRad(14), 0, 0, aero.second ? 0 : DegToRad(7), 0, 0, 0, 0, inflow, 0, 0, inflow};
    Column f = residual(x);
    for (int iteration = 0; iteration < 60 && size(f) > 1e-7; ++iteration) {
        std::array<Column, kUnknowns> slope;
        for (int j = 0; j < count; ++j) {
            constexpr double kProbe = 1e-5;
            Column y = x;
            y[j] += kProbe;
            const Column g = residual(y);
            for (int i = 0; i < count; ++i) slope[i][j] = (g[i] - f[i]) / kProbe;
        }
        Column step = f;
        if (!Solve(slope, step, count)) break;
        // Hatayı azaltana kadar adımı yarıla.
        const double before = size(f);
        double scale = 1;
        for (int i = 0; i < count; ++i) scale = std::min(scale, 0.3 / std::max(std::abs(step[i]), 1e-9));
        Column next = x;
        for (int attempt = 0; attempt < 8; ++attempt, scale *= 0.5) {
            for (int i = 0; i < count; ++i) next[i] = x[i] - scale * step[i];
            f = residual(next);
            if (size(f) < before) break;
        }
        x = next;
    }
    trim.converged = size(f) < 1e-4;
    residual(x);
    trim.power = PowerRequired(model, loads, omega);
    return trim;
}

}  // namespace simcore
