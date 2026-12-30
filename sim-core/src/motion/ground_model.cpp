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

AxleModel::AxleModel(const Json& axle, const Definition& owner, std::size_t body)
    : name(axle.at("name")),
      body(body),
      x(axle.at("x_m")),
      half_track(axle.at("half_track_m")),
      steer_max(body == 0 ? DegToRad(axle.at("steer_max_deg")) : 0),
      driven(body == 0 && axle.at("driven").get<bool>()),
      air_suspension(axle.at("suspension") == "air"),
      tire(owner.Part("tire", axle.at("tire"))),
      wheel_inertia(axle.at("wheel_inertia_kgm2")),
      brake_torque(axle.at("brake_torque_nm")),
      parking_torque(axle.at("parking_brake_torque_nm")),
      static_load(0),
      omega(2 * kPi * axle.at("ride_frequency_hz").get<double>()),
      damping_ratio(axle.at("damping_ratio")),
      bump_ratio(axle.at("bump_stiffness_ratio")),
      spring(0), damper(0),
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
      cuts_torque(gearbox.At("cuts_torque")),
      lockup_min_gear(gearbox.At("lockup.min_gear").get<int>()),
      lockup_speed_ratio(gearbox.Number("lockup.speed_ratio")),
      lockup_time(gearbox.Number("lockup.time_s")),
      lockup_min_rpm(gearbox.Number("lockup.min_rpm")) {
    if (forward.empty()) throw std::runtime_error("gearbox: en az bir ileri vites gerekir");
    for (std::size_t i = 1; i < forward.size(); ++i)
        if (forward[i] >= forward[i - 1]) throw std::runtime_error("gearbox: ileri vites oranları 1. vitesten sonra küçülmeli");
    if (downshift_light >= upshift_light || downshift_full >= upshift_full)
        throw std::runtime_error("gearbox: vites küçültme devri büyütme devrinden düşük olmalı");
    if (gearbox.Has("clutch"))
        clutch = {gearbox.At("clutch.engage_rpm").at(0), gearbox.At("clutch.engage_rpm").at(1), gearbox.Number("clutch.max_torque_nm")};
    if (gearbox.Has("converter_table") == clutch.has_value())
        throw std::runtime_error("gearbox: converter_table ile clutch'tan tam olarak biri yazılmalı");
    if (clutch) return;
    converter = Table(gearbox, "converter_table");
    if (converter.back()[2] != 0) throw std::runtime_error("gearbox: konvertör kapasitesi son satırda 0 olmalı");
}

ChassisModel::ChassisModel(const std::string& name, const Definition& owner)
    : name(name),
      mass(owner.Number("mass_kg")),
      cg(owner.Vector("cg_m")),
      drag_area(owner.Number("aero.cda_m2")),
      drag_point{cg.x, 0, owner.Number("aero.height_m")} {
    const Vec3 i = owner.Vector("inertia_kgm2");
    if (i.x + i.y < i.z || i.y + i.z < i.x || i.z + i.x < i.y)
        throw std::runtime_error("inertia_kgm2: bir eksen diğer ikisinin toplamını aşamaz, böyle bir cisim yoktur");
    inertia_origin = Mat3::Diagonal(i.x, i.y, i.z) + PointInertia(mass, cg);
}

GroundModel::GroundModel(const Definition& vehicle)
    : steer_rate(DegToRad(vehicle.Number("steering.rate_deg_s"))),
      turn_center_x(0),
      final_drive(vehicle.Number("driveline.final_drive")),
      speed_limit(vehicle.Has("speed_limiter_mps") ? vehicle.Number("speed_limiter_mps") : 1e9),
      engine(vehicle.Part("engine", vehicle.At("engine"))),
      gearbox(vehicle.Part("gearbox", vehicle.At("gearbox"))),
      abs(ReadSlipControl(vehicle, "abs")),
      traction(ReadSlipControl(vehicle, "traction_control")) {
    bodies.emplace_back("", vehicle);
    for (const Json& axle : vehicle.At("axles")) axles.emplace_back(axle, vehicle, 0);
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

    if (vehicle.Has("air_brake"))
        air_brake = {vehicle.Number("air_brake.delay_s"), vehicle.Number("air_brake.rise_s"), vehicle.Number("air_brake.max_kpa"),
                     vehicle.Number("air_brake.spring_brake_kpa"), vehicle.Number("air_brake.charge_kpa_s"), vehicle.Number("air_brake.full_use_kpa")};
    if (vehicle.Has("retarder")) retarder = {vehicle.Number("retarder.torque_nm"), vehicle.At("retarder.stages").get<int>()};
    if (vehicle.Has("tracks")) {
        tracks = {DegToRad(vehicle.Number("tracks.turn_rate_deg_s")), vehicle.Number("tracks.max_lateral_g") * kGravity,
                  vehicle.Number("tracks.steer_torque_nm"), axles[0].half_track};
        for (const AxleModel& axle : axles)
            if (!axle.driven || axle.steer_max != 0 || axle.half_track != tracks->half_width || axle.tire.radius != axles[0].tire.radius)
                throw std::runtime_error("tracks: paletin bütün tekerlekleri çeken, dönmeyen, aynı izde ve aynı yarıçapta olmalı ('" + axle.name + "')");
    }
    if (vehicle.Has("doors"))
        for (const Json& door : vehicle.At("doors")) doors.push_back({door.at("name"), door.at("open_s")});
    door_interlock = vehicle.At("door_interlock");

    double pin_load = 0;
    if (vehicle.Has("trailer")) {
        if (!vehicle.Has("fifth_wheel")) throw std::runtime_error("fifth_wheel: römorklu araçta beşinci tekerin yeri yazılmalı");
        const Definition& part = vehicle.Part("trailer", vehicle.At("trailer"));
        bodies.emplace_back(vehicle.At("trailer_name"), part);
        const std::size_t first = axles.size();
        for (const Json& axle : part.At("axles")) axles.emplace_back(axle, part, 1);
        if (axles.size() == first) throw std::runtime_error("trailer/" + part.Id() + ": axles boş");
        const double height = part.Number("king_pin_height_m");
        const Vec3 hitch = vehicle.Vector("fifth_wheel.at_m");
        if (std::abs(hitch.z - height) > 0.05)
            throw std::runtime_error("fifth_wheel.at_m: yüksekliği römorkun king pim yüksekliğiyle (king_pin_height_m) aynı olmalı");
        trailer = {hitch, {0, 0, height}, vehicle.Number("fifth_wheel.roll_stiffness_nm_per_rad"),
                   vehicle.Number("fifth_wheel.roll_damping_nms_per_rad"), DegToRad(vehicle.Number("fifth_wheel.swing_max_deg")), part.Number("legs.x_m"), part.Number("legs.half_track_m"),
                   part.Number("legs.move_s"), part.Number("legs.spring_n_per_m"), part.Number("legs.damping_ns_per_m"),
                   part.Number("legs.friction"), part.Number("brake_delay_s"), part.Number("brake_rise_s")};
        pin_load = PinLoad(bodies[1].mass, bodies[1].cg.x);
        if (pin_load < 0) throw std::runtime_error("trailer/" + part.Id() + ": cg_m aksların arkasında, römork beşinci tekeri kaldırır");
        if (TrailerLoad(bodies[1].mass, bodies[1].cg.x) <= 0) throw std::runtime_error("trailer/" + part.Id() + ": cg_m king pimin önünde, akslar yük taşımıyor");
    }

    for (AxleModel& axle : axles) {
        axle.static_load = axle.body == 0 ? LeadLoad(axle, bodies[0].mass, bodies[0].cg.x, pin_load) : TrailerLoad(bodies[1].mass, bodies[1].cg.x);
        if (axle.static_load <= 0) throw std::runtime_error("cg_m: ağırlık merkezi aksların dışında, '" + axle.name + "' aksı yük taşımıyor");
        const double corner_mass = axle.static_load / kGravity;
        axle.spring = corner_mass * axle.omega * axle.omega;
        axle.damper = 2 * axle.damping_ratio * corner_mass * axle.omega;
        axle.bump_spring = axle.bump_ratio * axle.spring;
    }
    for (std::size_t b = 0; b < bodies.size(); ++b) hulls.push_back(HullOf(b));
}

HullModel GroundModel::HullOf(std::size_t body) const {
    double front = -1e9, rear = 1e9, half = 0, radius = 0;
    for (const AxleModel& axle : axles) {
        if (axle.body != body) continue;
        front = std::max(front, axle.x + 1.8 * axle.tire.radius);
        rear = std::min(rear, axle.x - 1.8 * axle.tire.radius);
        half = std::max(half, axle.half_track + 0.15);
        radius = std::max(radius, axle.tire.radius);
    }
    if (body == 1) front = std::max(front, 1.0);  // römorkun burnu king pimin önündedir
    front -= HullModel::kProbe, rear += HullModel::kProbe, half -= HullModel::kProbe;
    HullModel out;
    const double low = std::clamp(0.8 * radius, 0.2, 0.5);
    out.centre = {0.5 * (front + rear), 0, low};
    out.reach = std::hypot(0.5 * (front - rear), half) + HullModel::kProbe;
    out.height = 1.2;
    const int along = std::max(1, static_cast<int>(std::ceil((front - rear) / (1.6 * HullModel::kProbe))));
    const int across = std::max(1, static_cast<int>(std::ceil(2 * half / (1.6 * HullModel::kProbe))));
    for (int i = 0; i <= along; ++i)
        for (const double side : {-half, half}) out.outline.push_back({rear + (front - rear) * i / along, side, low});
    for (int i = 1; i < across; ++i)
        for (const double end : {rear, front}) out.outline.push_back({end, -half + 2 * half * i / across, low});
    return out;
}

// Rijit gövde, eşit esneyen akslar. İki aksta moment dengesiyle aynıdır.
double GroundModel::LeadLoad(const AxleModel& axle, double mass, double cg_x, double pin_load) const {
    double n = 0, sum_x = 0, sum_xx = 0;
    for (const AxleModel& a : axles) {
        if (a.body != 0) continue;
        n += 1;
        sum_x += a.x;
        sum_xx += a.x * a.x;
    }
    const double determinant = n * sum_xx - sum_x * sum_x;
    if (determinant <= 1e-9) throw std::runtime_error("axles: aksların x_m değerleri aynı olamaz");
    const double weight = mass * kGravity;
    double a = (weight * sum_xx - weight * cg_x * sum_x) / determinant;
    double b = (n * weight * cg_x - weight * sum_x) / determinant;
    if (pin_load != 0) {
        a += pin_load * (sum_xx - trailer->hitch.x * sum_x) / determinant;
        b += pin_load * (n * trailer->hitch.x - sum_x) / determinant;
    }
    return 0.5 * (a + b * axle.x);
}

// Römork aksları birbirine havayla bağlıdır, yükü eşit paylaşır; denge king pim çevresindedir.
double GroundModel::TrailerLoad(double mass, double cg_x) const {
    double sum_x = 0;
    for (const AxleModel& a : axles)
        if (a.body == 1) sum_x += 2 * a.x;
    return mass * kGravity * cg_x / sum_x;
}

double GroundModel::PinLoad(double mass, double cg_x) const {
    double wheels = 0;
    for (const AxleModel& a : axles) wheels += a.body == 1 ? 2 : 0;
    return mass * kGravity - wheels * TrailerLoad(mass, cg_x);
}

}  // namespace simcore
