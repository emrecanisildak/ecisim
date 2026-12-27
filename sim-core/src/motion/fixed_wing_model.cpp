#include "fixed_wing_model.h"

#include <algorithm>
#include <stdexcept>

namespace simcore {
namespace {

std::vector<double> Range(const Definition& part, const char* name) {
    std::vector<double> range = part.At(name).get<std::vector<double>>();
    if (range[0] >= range[1]) throw std::runtime_error("aero/" + part.Id() + ": " + name + " artan iki sayı olmalı");
    return range;
}

SurfaceModel ReadSurface(const Json& item) {
    SurfaceModel surface;
    surface.name = item.at("name");
    surface.min = item.at("limit_deg").at(0);
    surface.max = item.at("limit_deg").at(1);
    if (surface.min >= surface.max) throw std::runtime_error("surfaces." + surface.name + ".limit_deg artan iki sayı olmalı");
    surface.rate = item.at("rate_deg_s");
    surface.lag = item.at("lag_s");
    surface.pitch = item.at("pitch_deg");
    surface.roll = item.at("roll_deg");
    surface.yaw = item.at("yaw_deg");
    surface.speedbrake = item.at("speedbrake_deg");
    surface.speedbrake_gear = item.contains("speedbrake_gear_deg") ? item.at("speedbrake_gear_deg").get<double>() : surface.speedbrake;
    surface.flap = item.at("flap_deg");
    if (item.contains("schedule")) {
        const Json& s = item.at("schedule");
        surface.schedule = {s.at("alpha_gain"), s.at("lead"), s.at("pole_per_s"), s.at("pressure_gain_deg"), s.at("bias_deg")};
    }
    return surface;
}

}  // namespace

FixedWingModel::FixedWingModel(const Definition& definition)
    : hull(definition), file(definition) {
    double pitch_power = 0;
    for (const Json& item : definition.At("surfaces")) {
        surfaces.push_back(ReadSurface(item));
        surface_names.push_back(surfaces.back().name);
        pitch_power += std::abs(surfaces.back().pitch);
    }
    if (pitch_power == 0) throw std::runtime_error("surfaces: hiçbir yüzeyde pitch_deg yok, uçak yunuslayamaz");

    for (const Json& item : definition.At("engines")) {
        const Definition& part = definition.Part("jet_engine", item.at("engine"));
        engines.push_back({item.at("name"), JetEngineModel(part), Definition::ToVec3(item.at("at_m"))});
    }

    for (const Json& item : definition.At("propeller_engines")) {
        const std::string name = item.at("name");
        propellers.push_back({name, ShaftEngineModel(definition.Part("shaft_engine", item.at("engine"))),
                              PropellerModel(definition.Part("propeller", item.at("propeller"))), Definition::ToVec3(item.at("at_m"))});
    }
    if (definition.Has("max_takeoff_kg")) max_takeoff = definition.Number("max_takeoff_kg");
    if (definition.Has("icing")) icing = {definition.Number("icing.mass_kg"), definition.Number("icing.build_s"), definition.Number("icing.shed_s")};

    const Definition& gear = definition.Part("gear", definition.At("gear"));
    gear_retractable = gear.At("retractable");
    gear_time = gear.Number("extend_s");
    steer_acceleration = gear.Number("steer_max_lateral_g") * kGravity;
    if (gear.At("wheels").empty()) throw std::runtime_error("gear/" + gear.Id() + ": sabit kanatlı uçakta tekerlek gerekir");
    double front = -1e9, rear = 1e9;
    for (const Json& item : gear.At("wheels")) {
        wheels.push_back({item.at("name"), Definition::ToVec3(item.at("at_m")), item.at("spring_n_per_m"), DegToRad(item.at("steer_max_deg"))});
        front = std::max(front, wheels.back().contact.x);
        rear = std::min(rear, wheels.back().contact.x);
    }
    wheelbase = front - rear;

    const Definition& aero = definition.Part("aero", definition.At("aero"));
    valid_mach = Range(aero, "valid_mach");
    valid_alpha = Range(aero, "valid_alpha_deg");
    valid_beta = Range(aero, "valid_beta_deg");
    alpha_max = DegToRad(definition.Has("control_law.g_command") ? definition.At("control_law.g_command.alpha_deg").at(1).get<double>() : valid_alpha[1]);
}

}  // namespace simcore
