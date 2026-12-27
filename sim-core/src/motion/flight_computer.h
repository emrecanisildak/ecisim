// İnsansız uçağın görev bilgisayarı ve otopilotu (Design.md 10.3-10.6). Uçağın içindedir: bağlantı kesilse de çalışır.
// Lövye, gaz, fren ve takım komutu üretir; konum yazmaz, ekipmana dokunmaz (yük bırakamaz).
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "control_law.h"
#include "simcore/control.h"
#include "simcore/definition.h"
#include "simcore/motion_model.h"

namespace simcore {

struct FlightSensors {
    Vec3 position, velocity;               // dünya
    double heading = 0, pitch = 0, bank = 0;  // rad; pusula, burun yukarı, sağa yatış
    double p = 0, q = 0, r = 0;            // rad/s
    double alpha = 0, beta = 0;            // rad
    double airspeed = 0;                   // m/s, gösterge (kalibre)
    double true_airspeed = 0;              // m/s
    double dynamic_pressure = 0;           // Pa
    double mass = 0;                       // kg
    double height = 0;                     // m, tekerleklerin yerden yüksekliği
    double wheel_altitude = 0;             // m, tekerlek hizasının deniz seviyesinden yüksekliği
    double pitch_authority = 1;            // sağlam yüzeylerin yunuslamadaki payı
    bool on_ground = false, engine_running = false;
};

struct FlightOrders {
    AxisCommands stick;          // yaw yerde burun tekerleğini de döndürür
    double throttle = 0, brake = 0;
    std::optional<bool> gear;    // istenen konum; değişmeyecekse boş
};

class FlightComputer {
public:
    explicit FlightComputer(const Definition& aircraft);

    void Reset(const FlightSensors& now, double throttle);
    void Settle(const FlightSensors& now, double throttle);  // denge yeniden kuruldu; hedefler değişmez
    // manual: operatörün lövye, gaz ve fren değerleri; yalnızca el kipinde kullanılır.
    FlightOrders Step(const FlightSensors& now, const FlightOrders& manual, double dt);

    ControlList Controls() const;
    bool Knows(const std::string& control) const;
    CommandResult Handle(const ControlCommand& command);
    void WriteReadouts(ReadoutList& out) const;

private:
    enum class Mode { Route, Hold, Manual };
    enum class Phase { Standby, Taxi, TakeoffRoll, ClimbOut, Route, Loiter, Hold, Join, Final, Flare, Rollout, Manual };
    struct Point {
        double north = 0, east = 0;
    };
    struct Waypoint {
        Point at;
        double altitude = 0, airspeed = 0;
    };
    struct Runway {
        Point threshold;
        double heading = 0;  // rad
        double length = 0, width = 0, elevation = 0;
    };
    struct Circle {
        Point center;
        double radius = 0, seconds = 0;  // seconds 0: süresiz
        bool clockwise = true;
    };
    struct LostLinkPlan {
        double wait = 0, altitude = 0, hold = 0;  // s, m, s
        Circle circle;
        std::optional<Runway> runway;
    };

    static Point At(const Json& pair) { return {pair.at(0), -pair.at(1).get<double>()}; }
    static Runway ReadRunway(const Json& json);
    static Circle ReadCircle(const Json& json, double radius);
    CommandResult SetMode(const std::string& name);
    CommandResult Command(const ControlCommand& command);
    CommandResult CheckAltitude(double altitude) const;
    CommandResult CheckAirspeed(double airspeed) const;

    void HoldHere();
    void StartRoute(std::size_t index);
    void StartLanding(const Runway& runway);
    void GoAround();
    void WatchLink(double dt);

    Point Position() const { return {now_.position.x, -now_.position.y}; }
    double GroundSpeed() const;
    double LookAhead() const;
    double TurnRadius() const;
    double MinAirspeed() const;
    double BankToward(const Point& aim) const;                      // rad
    double BankAlong(const Point& from, double course) const;       // doğru üstünde
    double BankAround(const Circle& circle) const;                  // daire üstünde
    void RunwayPosition(const Runway& runway, double& along, double& across) const;

    AxisCommands FlyBank(double bank, double dt, double yaw_extra = 0);
    double FlyPitch(double pitch, double dt);
    double FlyClimb(double climb, double dt);
    double FlySpeed(double airspeed, double dt);
    double ClimbFor(double altitude) const;
    double AffordableClimb(double climb, double airspeed, double dt);
    double SteerRunway(const Runway& runway) const;

    // Türün verisi
    std::vector<std::string> modes_;
    double bank_max_, climb_max_, descent_max_, speed_min_, speed_max_, ceiling_, safe_height_, max_takeoff_;
    double rotate_speed_, takeoff_pitch_, climb_speed_, approach_speed_, slope_, flare_time_;
    double reference_q_, roll_gain_, roll_rate_gain_, roll_integral_gain_, pitch_gain_, pitch_rate_gain_, pitch_integral_gain_;
    double climb_gain_, climb_integral_gain_, altitude_gain_, speed_gain_, speed_integral_gain_, sideslip_gain_, yaw_rate_gain_, heading_gain_;

    FlightSensors now_;
    Mode mode_ = Mode::Hold;
    Phase phase_ = Phase::Standby;
    // Tutma kipinin hedefleri: baş veya yatış, irtifa veya dikey hız
    std::optional<double> target_bank_, target_climb_;
    double target_heading_ = 0, target_altitude_ = 0, target_airspeed_ = 0;
    std::vector<Waypoint> route_;
    std::size_t waypoint_ = 0;
    Point leg_start_;
    Circle circle_;
    double circle_time_ = 0;
    std::optional<Runway> runway_;
    Point taxi_target_;
    LostLinkPlan plan_;
    bool has_plan_ = false, link_ = true, plan_running_ = false;
    double link_lost_ = 0, plan_time_ = 0;

    double roll_integral_ = 0, pitch_integral_ = 0, climb_integral_ = 0, heading_integral_ = 0, throttle_ = 0, pitch_target_ = 0, bank_target_ = 0, alpha_ = 0;
    double energy_rate_ = 0, throttle_command_ = 0, most_climb_ = 0, least_climb_ = 0;  // m/s
    int go_arounds_ = 0;
    std::optional<bool> gear_;
};

}  // namespace simcore
