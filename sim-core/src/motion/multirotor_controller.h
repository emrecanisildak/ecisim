// Çok rotorlu aracın uçuş kontrolcüsü (Design.md 12.4). Aracın içindedir: bağlantı kesilse de çalışır.
// Sensörlerin ölçtüğünü görür, toplam itki ve moment ister; kuvvet ve motor bilmez.
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "simcore/control.h"
#include "simcore/definition.h"
#include "simcore/math.h"
#include "simcore/motion_model.h"

namespace simcore {

struct DroneSensors {
    Vec3 position, velocity;    // dünya; yatayı yalnızca has_position iken, düşeyi yalnızca has_altitude iken geçerli
    bool has_position = false, has_altitude = false;
    std::optional<double> ground_distance;  // m; alt görüş sensörü yeri görüyorsa
    Mat3 attitude;              // gövdeden dünyaya
    Vec3 rates;                 // rad/s
    bool on_ground = false;
    double charge = 1;          // pil doluluğu
    double return_charge = 0;   // eve dönüş için gereken doluluk
    double mass = 0;            // kg
    Mat3 inertia;
};

struct DroneDemand {
    bool motors = false;    // sürücüler açık
    bool flying = false;    // değilse rölanti
    double thrust = 0;      // N, gövdenin yukarı ekseninde
    Vec3 moment;            // N·m
};

class MultirotorController {
public:
    explicit MultirotorController(const Definition& drone);

    void Reset(const DroneSensors& now, bool motors, bool flying);
    void Settle(const DroneSensors& now);  // ekipman takılınca; önceden verilen komutlar kalır
    // sticks: sağa-sola, ileri-geri, dönüş (sağa artı), gaz; -1…1
    DroneDemand Step(const DroneSensors& now, const double (&sticks)[4], double dt);

    ControlList Controls() const;
    bool Knows(const std::string& control) const;
    CommandResult Handle(const ControlCommand& command);
    void WriteReadouts(ReadoutList& out) const;
    double ReturnTime(const DroneSensors& now) const;  // s; eve dönüp inmek

private:
    enum class Phase { Off, Idle, Sticks, Takeoff, Landing, ReturnClimb, ReturnFly, ReturnLand, Route, Orbit, Follow, GoTo };
    struct Target {
        double x = 0, y = 0, altitude = 0, speed = 0;
        std::optional<double> heading;  // rad
    };
    CommandResult Command(const ControlCommand& command);
    CommandResult NeedAir() const;
    CommandResult CheckTarget(double x, double y, double altitude) const;
    bool HasFunction(const std::string& name) const;
    bool Returning() const { return phase_ == Phase::ReturnClimb || phase_ == Phase::ReturnFly || phase_ == Phase::ReturnLand; }
    bool Automatic() const { return phase_ != Phase::Off && phase_ != Phase::Idle && phase_ != Phase::Sticks; }
    void ToSticks();
    void StartReturn(const std::string& reason);
    void StartLanding(const std::string& reason);
    void WatchLink(double dt);
    void WatchBattery(double dt);
    double HomeDistance() const;

    // Yatay hız isteği: noktaya yavaşlayarak yanaşır.
    Vec3 Toward(double x, double y, double speed) const;
    double ClimbTo(double altitude) const;
    double SinkRate(double fastest) const;  // yere yaklaştıkça yavaşlayan alçalma, m/s

    // Türün verisi
    double tilt_, yaw_rate_, climb_, descent_, speed_, brake_, climb_change_, speed_change_, takeoff_height_, return_speed_, idle_time_;
    double link_wait_, return_altitude_default_, near_home_, low_, critical_, confirm_;
    double position_gain_, velocity_gain_, velocity_integral_gain_, climb_gain_, climb_integral_gain_;
    double tilt_gain_, heading_gain_, rate_gain_, yaw_rate_gain_, rate_integral_gain_, yaw_integral_gain_, rate_max_;
    double highest_;
    std::vector<std::string> modes_, functions_;

    DroneSensors now_;
    Phase phase_ = Phase::Off;
    std::string mode_ = "P", heading_reference_ = "burun", reason_;
    double heading_ = 0;             // rad, ölçülen
    double held_heading_ = 0, fixed_heading_ = 0;
    std::optional<Vec3> hold_;       // P kipinde bırakılınca tutulan nokta
    std::optional<double> held_altitude_;
    Vec3 home_;
    bool has_home_ = false, home_on_ground_ = false;
    double max_altitude_, max_radius_, return_altitude_;
    Target target_;
    std::vector<Target> route_;
    std::size_t waypoint_ = 0;
    bool paused_ = false;
    double orbit_radius_ = 0, orbit_speed_ = 0;
    Vec3 follow_offset_;
    bool link_ = true;
    double link_lost_ = 0;
    bool low_seen_ = false, low_cancelled_ = false, critical_seen_ = false;
    double low_time_ = 0;
    double grounded_ = 0, lowered_ = 0, tipped_ = 0;  // s
    Vec3 velocity_integral_, rate_integral_, velocity_wish_;
    double climb_integral_ = 0, climb_wish_ = 0;
};

}  // namespace simcore
