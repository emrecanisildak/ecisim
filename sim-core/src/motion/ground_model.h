// Kara aracının veriden bir kez hesaplanan, bütün örneklerce paylaşılan değerleri.
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "simcore/definition.h"
#include "simcore/math.h"

namespace simcore {

struct TireModel {
    double radius, stiffness_x, stiffness_y, friction_x, friction_y;
    double load_sensitivity, rated_load, slide_ratio, slide_speed, relaxation, rolling_resistance;
    explicit TireModel(const Definition& tire);
};

struct AxleModel {
    std::string name;
    double x, half_track, steer_max;
    bool driven;
    TireModel tire;
    double wheel_inertia, brake_torque, parking_torque;
    double static_load;  // boş araçta tekerlek başına yük, N
    double spring, damper, anti_roll, bump_travel, bump_spring;
    AxleModel(const Json& axle, const Definition& vehicle);
};

struct EngineModel {
    std::vector<std::vector<double>> torque, friction;  // [devir/dk, N·m]
    double inertia, idle_rpm, max_rpm, response;
    explicit EngineModel(const Definition& engine);
};

struct GearboxModel {
    std::vector<double> forward;
    double reverse, shift_time, shift_hold, inertia, park_torque, efficiency;
    double upshift_light, upshift_full, downshift_light, downshift_full;  // devir/dk
    std::vector<std::vector<double>> converter;  // [hız oranı, tork oranı, kapasite N·m/(rad/s)²]
    int lockup_min_gear;
    double lockup_speed_ratio, lockup_time, lockup_min_rpm;
    explicit GearboxModel(const Definition& gearbox);
};

struct SlipControl {
    double target, rate, min_speed;
};

struct GroundModel {
    double mass;
    Vec3 cg;
    Mat3 inertia_origin;  // gövde başlangıç noktasına göre
    double drag_area;
    Vec3 drag_point;
    double steer_rate;      // rad/s, tekerlekte
    double turn_center_x;   // dönmeyen aksların ortası
    double final_drive;
    std::vector<AxleModel> axles;
    int driven_wheels = 0;
    EngineModel engine;
    GearboxModel gearbox;
    std::optional<SlipControl> abs, traction;

    explicit GroundModel(const Definition& vehicle);  // tutarsız veride std::runtime_error
};

}  // namespace simcore
