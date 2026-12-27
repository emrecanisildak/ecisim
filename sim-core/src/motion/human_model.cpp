#include "human_model.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace simcore {

double WalkCost(double v, double g, double load) {
    if (v <= 0) return 0;
    const double grade = g == 0 ? 0 : 34 * v * g * (1 - std::pow(1.05, 1 - std::pow(1.1, 100 * g + 32)));
    const double v4 = v * v * v * v;
    return std::max(0.0, 0.19 + 1.78 * std::pow(v, 0.58) + 0.27 * v4 + grade) * (1 + (load > 0 ? 1.96 * std::pow(load, 1.36) : 0));
}

double RunCost(double v, double g, double load) {
    const double c = ((((155.4 * g - 30.4) * g - 43.3) * g + 46.3) * g + 19.5) * g + 3.6;
    return std::max(c, 0.5) * v * (1 + load);
}

double MoveCost(double v, double g, double load) { return v <= 0.01 ? 0 : v < 2.0 ? WalkCost(v, g, load) : RunCost(v, g, load); }

double SpeedFor(double budget, double g, double load, double low, double high, double (*cost)(double, double, double)) {
    if (cost(low, g, load) > budget) return low;
    if (cost(high, g, load) <= budget) return high;
    for (int i = 0; i < 24; ++i) {
        const double middle = (low + high) / 2;
        (cost(middle, g, load) > budget ? high : low) = middle;
    }
    return low;
}

HumanModel::HumanModel(const Definition& d) {
    const auto number = [&](const char* path) { return d.Number(path); };
    mass = number("mass_kg");
    height = number("height_m");
    max_speed = number("speed.max_mps");
    tau = number("speed.tau_s");
    brake = number("speed.brake_mps2");
    load_factor = number("speed.load_factor");
    backward = number("speed.backward");
    sideways = number("speed.sideways");
    comfort = number("energy.comfort_wpkg");
    march = number("energy.march_wpkg");
    critical = number("energy.critical_wpkg");
    store = number("energy.store_jpkg");
    recovery = number("energy.recovery");
    if (comfort > march || march > critical) throw std::runtime_error("energy: rahat yürüyüş, kol temposu ve sürdürülebilir güç artan sırada olmalı");
    standing_turn = DegToRad(number("turn.standing_deg_s"));
    walk_turn = DegToRad(number("turn.walk_deg_s"));
    lateral = number("turn.lateral_mps2");
    int found = 0;
    for (const Json& item : d.At("postures"))
        for (int i = 0; i < 5; ++i)
            if (item.at("name") == kPostureNames[i]) {
                postures[i] = {item.at("height_m"), item.at("radius_m"), item.at("length_m"), item.at("speed_mps"), item.at("from_standing_s"), item.at("effort")};
                ++found;
            }
    if (found != 5) throw std::runtime_error("postures: beş duruşun hepsi yazılmalı");
    const Json& look = d.At("look_deg");
    look_yaw = look.at(0);
    look_down = look.at(1);
    look_up = look.at(2);
    jump = number("jump_m");
    step = number("step_m");
    vault = number("vault_m");
    vault_time = number("vault_s");
    ladder = number("ladder_mps");
    reach = number("reach_m");
    stairs_factor = std::min(1.0, number("stairs_mps") / SpeedFor(comfort, 0, 0, 0.05, 2.5, WalkCost));
    max_slope = std::tan(DegToRad(number("max_slope_deg")));
    hands = d.At("hands").get<std::vector<std::string>>();
    for (const Json& item : d.At("gestures")) gestures.push_back({item.at("name"), item.at("seconds"), static_cast<int>(item.at("hands").get<double>())});
    if (d.Has("walk_by_age")) walk_by_age = d.At("walk_by_age").get<std::vector<std::vector<double>>>();
}

double HumanModel::LoadFactor(double load) const { return std::max(0.1, 1 - load_factor * load); }
double HumanModel::Acceleration(double load) const { return tau * (1 + load) * LoadFactor(load); }

}  // namespace simcore
