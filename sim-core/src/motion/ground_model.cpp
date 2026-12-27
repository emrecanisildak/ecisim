#include "ground_model.h"

#include <stdexcept>

namespace simcore {
namespace {

std::vector<std::vector<double>> Table(const Definition& d, const char* path) {
    return d.At(path).get<std::vector<std::vector<double>>>();
}

std::optional<SlipControl> ReadSlipControl(const Definition& vehicle, const std::string& name) {
    if (!vehicle.Has(name)) return std::nullopt;
    return SlipControl{vehicle.Number(name + ".slip_target"), vehicle.Number(name + ".rate_per_s"),
                       vehicle.Number(name + ".min_speed_mps")};
}

}  // namespace

TireModel::TireModel(const Definition& tire)
    : radius(tire.Number("radius_m")),
      stiffness_x(tire.Number("longitudinal_stiffness")),
      stiffness_y(tire.Number("cornering_stiffness")),
      friction_x(tire.Number("friction_longitudinal")),
      friction_y(tire.Number("friction_lateral")),
      load_sensitivity(tire.Number("load_sensitivity")),
      rated_load(tire.Number("rated_load_n")),
      slide_ratio(tire.Number("slide_ratio")),
      slide_speed(tire.Number("slide_speed_mps")),
      relaxation(tire.Number("relaxation_m")),
      rolling_resistance(tire.Number("rolling_resistance")) {}

AxleModel::AxleModel(const Json& axle, const Definition& vehicle)
    : name(axle.at("name")),
      x(axle.at("x_m")),
      half_track(axle.at("half_track_m")),
      steer_max(DegToRad(axle.at("steer_max_deg"))),
      driven(axle.at("driven")),
      tire(vehicle.Part("tire", axle.at("tire"))),
      wheel_inertia(axle.at("wheel_inertia_kgm2")),
      brake_torque(axle.at("brake_torque_nm")),
      parking_torque(axle.at("parking_brake_torque_nm")),
      static_load(0), spring(0), damper(0),
      anti_roll(axle.at("anti_roll_n_per_m")),
      bump_travel(axle.at("bump_travel_m")),
      bump_spring(0) {}

EngineModel::EngineModel(const Definition& engine)
    : torque(Table(engine, "torque_table")),
      friction(Table(engine, "friction_table")),
      inertia(engine.Number("inertia_kgm2")),
      idle_rpm(engine.Number("idle_rpm")),
      max_rpm(engine.Number("max_rpm")),
      response(engine.Number("response_s")) {
    if (idle_rpm >= max_rpm) throw std::runtime_error("engine: rölanti devri en yüksek devirden küçük olmalı");
}

GearboxModel::GearboxModel(const Definition& gearbox)
    : forward(gearbox.At("forward_ratios").get<std::vector<double>>()),
      reverse(gearbox.Number("reverse_ratio")),
      shift_time(gearbox.Number("shift_time_s")),
      shift_hold(gearbox.Number("shift_hold_s")),
      inertia(gearbox.Number("inertia_kgm2")),
      park_torque(gearbox.Number("park_torque_nm")),
      efficiency(gearbox.Number("efficiency")),
      upshift_light(gearbox.At("upshift_rpm").at(0)),
      upshift_full(gearbox.At("upshift_rpm").at(1)),
      downshift_light(gearbox.At("downshift_rpm").at(0)),
      downshift_full(gearbox.At("downshift_rpm").at(1)),
      converter(Table(gearbox, "converter_table")),
      lockup_min_gear(gearbox.At("lockup.min_gear").get<int>()),
      lockup_speed_ratio(gearbox.Number("lockup.speed_ratio")),
      lockup_time(gearbox.Number("lockup.time_s")),
      lockup_min_rpm(gearbox.Number("lockup.min_rpm")) {
    if (forward.empty()) throw std::runtime_error("gearbox: en az bir ileri vites gerekir");
    for (std::size_t i = 1; i < forward.size(); ++i)
        if (forward[i] >= forward[i - 1]) throw std::runtime_error("gearbox: ileri vites oranları 1. vitesten sonra küçülmeli");
    if (downshift_light >= upshift_light || downshift_full >= upshift_full)
        throw std::runtime_error("gearbox: vites küçültme devri büyütme devrinden düşük olmalı");
    if (converter.back()[2] != 0) throw std::runtime_error("gearbox: konvertör kapasitesi son satırda 0 olmalı");
}

GroundModel::GroundModel(const Definition& vehicle)
    : mass(vehicle.Number("mass_kg")),
      cg(vehicle.Vector("cg_m")),
      drag_area(vehicle.Number("aero.cda_m2")),
      drag_point{cg.x, 0, vehicle.Number("aero.height_m")},
      steer_rate(DegToRad(vehicle.Number("steering.rate_deg_s"))),
      turn_center_x(0),
      final_drive(vehicle.Number("driveline.final_drive")),
      engine(vehicle.Part("engine", vehicle.At("engine"))),
      gearbox(vehicle.Part("gearbox", vehicle.At("gearbox"))),
      abs(ReadSlipControl(vehicle, "abs")),
      traction(ReadSlipControl(vehicle, "traction_control")) {
    const Vec3 i = vehicle.Vector("inertia_kgm2");
    if (i.x + i.y < i.z || i.y + i.z < i.x || i.z + i.x < i.y)
        throw std::runtime_error("inertia_kgm2: bir eksen diğer ikisinin toplamını aşamaz, böyle bir cisim yoktur");
    inertia_origin = Mat3::Diagonal(i.x, i.y, i.z) + PointInertia(mass, cg);

    for (const Json& axle : vehicle.At("axles")) axles.emplace_back(axle, vehicle);
    if (axles.size() < 2) throw std::runtime_error("axles: en az iki aks gerekir");

    int fixed_axles = 0;
    for (const AxleModel& axle : axles) {
        driven_wheels += axle.driven ? 2 : 0;
        if (axle.steer_max == 0) {
            turn_center_x += axle.x;
            ++fixed_axles;
        }
    }
    if (fixed_axles) turn_center_x /= fixed_axles;
    if (driven_wheels == 0) throw std::runtime_error("axles: çeken aks yok");

    // Boş aracın aks yükleri: rijit gövde, eşit esneyen akslar. İki aksta moment dengesiyle aynıdır.
    const double n = static_cast<double>(axles.size());
    double sum_x = 0, sum_xx = 0;
    for (const AxleModel& axle : axles) { sum_x += axle.x; sum_xx += axle.x * axle.x; }
    const double determinant = n * sum_xx - sum_x * sum_x;
    if (determinant <= 1e-9) throw std::runtime_error("axles: aksların x_m değerleri aynı olamaz");
    const double weight = mass * kGravity;
    const double a = (weight * sum_xx - weight * cg.x * sum_x) / determinant;
    const double b = (n * weight * cg.x - weight * sum_x) / determinant;

    std::size_t index = 0;
    for (const Json& item : vehicle.At("axles")) {
        AxleModel& axle = axles[index++];
        axle.static_load = 0.5 * (a + b * axle.x);
        if (axle.static_load <= 0) throw std::runtime_error("cg_m: ağırlık merkezi aksların dışında, '" + axle.name + "' aksı yük taşımıyor");
        const double corner_mass = axle.static_load / kGravity;
        const double omega = 2 * kPi * item.at("ride_frequency_hz").get<double>();
        axle.spring = corner_mass * omega * omega;
        axle.damper = 2 * item.at("damping_ratio").get<double>() * corner_mass * omega;
        axle.bump_spring = item.at("bump_stiffness_ratio").get<double>() * axle.spring;
    }
}

}  // namespace simcore
