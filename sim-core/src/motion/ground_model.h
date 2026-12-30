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
    std::size_t body;  // 0 araç, 1 römork
    double x, half_track, steer_max;
    bool driven, air_suspension;
    TireModel tire;
    double wheel_inertia, brake_torque, parking_torque;
    double static_load;  // boş araçta tekerlek başına yük, N
    double omega, damping_ratio, bump_ratio;
    double spring, damper, anti_roll, bump_travel, bump_spring;  // boş araçta
    AxleModel(const Json& axle, const Definition& owner, std::size_t body);
};

struct EngineModel {
    std::vector<std::vector<double>> torque, friction;  // [devir/dk, N·m]
    double inertia, idle_rpm, max_rpm, response;
    explicit EngineModel(const Definition& engine);
};

struct ClutchModel {
    double engage_low, engage_full, max_torque;  // devir/dk, devir/dk, N·m
};

struct GearboxModel {
    std::vector<double> forward;
    double reverse, shift_time, shift_hold, inertia, park_torque, efficiency;
    double upshift_light, upshift_full, downshift_light, downshift_full;  // devir/dk
    std::vector<std::vector<double>> converter;  // [hız oranı, tork oranı, kapasite N·m/(rad/s)²]
    std::optional<ClutchModel> clutch;           // konvertör yerine kendi kendine kavrayan kavrama
    bool cuts_torque;                            // vites geçerken motor torku kesilir
    int lockup_min_gear;
    double lockup_speed_ratio, lockup_time, lockup_min_rpm;
    explicit GearboxModel(const Definition& gearbox);
};

struct SlipControl {
    double target, rate, min_speed;
};

// Havalı fren: pedaldan fren silindirine gecikme ve depodaki hava.
struct AirBrakeModel {
    double delay, rise;            // s; ölü zaman ve zaman sabiti
    double max_pressure, spring_pressure, charge_rate, use;  // kPa, kPa, kPa/s, tam frenlemede kPa
};

struct RetarderModel {
    double torque;  // en üst kademede, çeken tekerleklerin toplamı, N·m
    int stages;
};

struct ChassisModel {
    std::string name;
    double mass;
    Vec3 cg;
    Mat3 inertia_origin;  // gövde başlangıç noktasına göre
    double drag_area;
    Vec3 drag_point;
    ChassisModel(const std::string& name, const Definition& owner);
};

// Yarı römork: ikinci gövde, beşinci teker ve ayaklar.
struct TrailerModel {
    Vec3 hitch;                // çekicide beşinci tekerin yeri
    Vec3 king_pin;             // römorkta
    double roll_stiffness, roll_damping;  // N·m/rad, N·m·s/rad
    double swing_max;                     // rad; bu açıda römorkun yan duvarı kabinin köşesine dayanır
    double leg_x, leg_half_track, leg_time;
    double leg_spring, leg_damper, leg_friction;
    double brake_delay, brake_rise;       // s; römork hattı daha uzundur
};

// Palet: aynı taraftaki tekerlekler tek hız paylaşır. Direksiyon iki paletin hız farkını ister (Design.md Ek A.6).
struct TrackModel {
    double turn_rate;     // rad/s; tam direksiyonda, kaymasız
    double lateral;       // m/s²; hızlanınca istenen dönüş bu yanal ivmeyi aşmaz
    double steer_torque;  // N·m; direksiyon dişlisinin bir palete verebildiği en büyük tork
    double half_width;    // m; palet ortasından gövde ortasına
};

// Gövdenin katı engele değen kenarı. Veride gövde boyu yazmaz: aks yerleri, iz genişliği ve teker boyundan bulunur.
struct HullModel {
    static constexpr double kProbe = 0.25;  // m; kenar bu yarıçapta dik silindirlerle sınanır
    Vec3 centre;                // gövde ekseni
    double reach, height;       // m; hepsini saran dairenin yarıçapı, sınanan yükseklik
    std::vector<Vec3> outline;  // silindirlerin tabanı; bundan alçak taşın üstünden geçilir
};

struct DoorModel {
    std::string name;
    double open_time;
};

struct GroundModel {
    std::vector<ChassisModel> bodies;  // 0 araç, 1 römork
    std::vector<HullModel> hulls;      // aynı sırada
    double steer_rate;      // rad/s, tekerlekte
    double turn_center_x;   // aracın dönmeyen akslarının ortası
    double final_drive;
    double speed_limit;     // m/s; sınırlayıcı yoksa çok büyük
    std::vector<AxleModel> axles;
    int driven_wheels = 0;
    EngineModel engine;
    GearboxModel gearbox;
    std::optional<SlipControl> abs, traction;
    std::optional<AirBrakeModel> air_brake;
    std::optional<RetarderModel> retarder;
    std::optional<TrailerModel> trailer;
    std::optional<TrackModel> tracks;
    std::vector<DoorModel> doors;
    bool door_interlock = false;  // kapı açıkken gaz kesilir

    explicit GroundModel(const Definition& vehicle);  // tutarsız veride std::runtime_error

    // Verilen kütlede tekerlek başına duruş yükü. pin_load: beşinci tekere binen yük, N.
    double LeadLoad(const AxleModel& axle, double mass, double cg_x, double pin_load) const;
    double TrailerLoad(double mass, double cg_x) const;  // aksları eşit yüklenir
    double PinLoad(double mass, double cg_x) const;

private:
    HullModel HullOf(std::size_t body) const;
};

}  // namespace simcore
