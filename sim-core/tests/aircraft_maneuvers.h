// Uçağı yalnızca PilotApi ve okunan değerlerle uçuran basit pilot. Uçak adı içermez.
#pragma once

#include <algorithm>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>

#include "simcore/pilot_api.h"
#include "simcore/world.h"

namespace test {

using namespace simcore;

inline constexpr double kFoot = 0.3048;
inline constexpr double kPound = 0.45359237;
inline constexpr double kPoundForce = 4.4482216152605;

struct FlightRig {
    FlightRig(const std::shared_ptr<const EntityLibrary>& library, const std::string& type, const StartState& start = {},
              const std::string& fit = "", double pilot_mass = 100)
        : world(library), aircraft(world.Get(world.Spawn(type, fit, start))), pilot(aircraft) {
        if (pilot_mass > 0) aircraft.Seat("pilot", pilot_mass);
        world.Step();
        if (!aircraft.GetState().on_ground) pilot.SetThrottle(Value("trim_throttle"));
    }

    double Value(const char* name) const { return aircraft.Packet().Value(name); }
    double Height() const { return Value("radar_altitude"); }
    void Run(double seconds) {
        for (int i = 0; i < static_cast<int>(std::lround(seconds / World::kStep)); ++i) world.Step();
    }

    // Bir adım: istenen yatış, tırmanış hızı ve hava hızı.
    void Fly(double bank_deg, double climb, double speed) {
        const StatePacket now = aircraft.Packet();
        const double roll = std::clamp((bank_deg - now.Value("roll")) * 0.02, -0.5, 0.5);
        const double pitch = std::clamp((climb - now.Value("vertical_speed")) * 0.03 - (now.Value("load_factor") - 1 / std::cos(DegToRad(bank_deg))) * 0.02, -0.3, 0.4);
        const double error = speed - now.Value("airspeed");
        if (std::abs(error) < 10) throttle_integral += error * 0.004 * World::kStep;
        throttle_integral = std::clamp(throttle_integral, 0.0, 1.0);
        pilot.SetThrottle(std::clamp(throttle_integral + 0.05 * error, 0.0, 1.0));
        pilot.SetStick(pitch, roll, 0);
        world.Step();
    }
    // Yön tutan yatış açısı.
    double BankFor(double heading_deg) const { return std::clamp(1.5 * std::remainder(heading_deg - Value("heading"), 360), -30.0, 30.0); }

    World world;
    Entity& aircraft;
    PilotApi pilot;
    double throttle_integral = 0.1;
};

struct Takeoff {
    double rotate_speed = 0, liftoff_speed = 0, distance = 0, largest_pitch = 0;
    bool structure_contact = false;
};

// Yerden kalkar, 500 m'ye tırmanır, takımı toplar.
inline Takeoff FlyTakeoff(FlightRig& rig, double rotate_speed, double throttle) {
    Takeoff result;
    result.rotate_speed = rotate_speed;
    const Vec3 start = rig.aircraft.GetState().position;
    const double heading = rig.Value("heading");
    rig.pilot.SetBrakes(0, 0);
    rig.pilot.SetThrottle(throttle);
    for (int i = 0; i < 90 * 120; ++i) {
        const StatePacket now = rig.aircraft.Packet();
        result.structure_contact |= now.Value("structure_contact") != 0;
        result.largest_pitch = std::max(result.largest_pitch, now.Value("pitch"));
        const double off = std::remainder(heading - now.Value("heading"), 360);
        const bool rotating = now.Value("airspeed") > rotate_speed;
        // Yerde lövye kuyruğa bağlıdır ve burnu kaldırmak için çok çekilir; havada G ister, az çekilir.
        const double low = 10 - now.Value("pitch");
        const double pitch = !rotating ? 0 : now.state.on_ground ? std::clamp(low * 0.08, -0.2, 0.9) : std::clamp(low * 0.01, -0.05, 0.05);
        rig.pilot.SetStick(pitch, std::clamp(-now.Value("roll") * 0.02, -0.3, 0.3), now.state.on_ground ? std::clamp(off * 0.2, -1.0, 1.0) : 0);
        rig.world.Step();
        if (result.liftoff_speed == 0 && !rig.aircraft.GetState().on_ground && rotating) {
            result.liftoff_speed = now.Value("airspeed");
            const Vec3 d = rig.aircraft.GetState().position - start;
            result.distance = std::hypot(d.x, d.y);
        }
        if (result.liftoff_speed > 0 && rig.Height() > 15) rig.pilot.SetGear(false);
        if (rig.Height() > 500) return result;
    }
    throw std::runtime_error("uçak 90 saniyede 500 m'ye çıkamadı");
}

struct Landing {
    double touchdown_speed = 0, sink = 0, roll_distance = 0, sideways = 0, largest_g = 0;
    bool structure_contact = false;
};

// Bulunduğu yerden dümdüz alçalır, palye yapar, fren yaparak durur.
inline Landing FlyLanding(FlightRig& rig, double approach_speed) {
    Landing result;
    rig.pilot.SetGear(true);
    const double heading = rig.Value("heading");
    const Vec3 side{std::sin(DegToRad(heading)), std::cos(DegToRad(heading)), 0};  // sola artı
    Vec3 touch;
    for (int i = 0; i < 400 * 120; ++i) {
        const double height = rig.Height();
        if (!rig.aircraft.GetState().on_ground) {
            const double glide = -approach_speed * std::sin(DegToRad(3));
            const double climb = std::max(glide, -0.7 - 0.28 * height);  // yere yaklaşınca alçalma üstel azalır
            result.sink = -rig.Value("vertical_speed");
            result.touchdown_speed = rig.Value("airspeed");
            rig.Fly(rig.BankFor(heading), climb, approach_speed);
            touch = rig.aircraft.GetState().position;
            continue;
        }
        const StatePacket now = rig.aircraft.Packet();
        result.structure_contact |= now.Value("structure_contact") != 0;
        result.largest_g = std::max(result.largest_g, now.Value("load_factor"));
        const double off = std::remainder(heading - now.Value("heading"), 360);
        rig.pilot.SetThrottle(0);
        rig.pilot.SetSpeedbrake(true);
        const bool nose_down = now.Value("pitch") < 1;
        rig.pilot.SetBrakes(nose_down ? 0.6 : 0, nose_down ? 0.6 : 0);
        rig.pilot.SetStick(0, std::clamp(-now.Value("roll") * 0.02, -0.3, 0.3), std::clamp(off * 0.2, -1.0, 1.0));
        rig.world.Step();
        if (Norm(rig.aircraft.GetState().velocity) < 0.3) {
            result.roll_distance = Norm(rig.aircraft.GetState().position - touch);
            result.sideways = std::abs(Dot(rig.aircraft.GetState().position - touch, side));
            return result;
        }
    }
    throw std::runtime_error("uçak 400 saniyede inip duramadı");
}

}  // namespace test
