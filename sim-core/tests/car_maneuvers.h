// Yol denemeleri. Hepsi yalnızca Sürücü API'sini kullanır ve durum paketini okur.
#pragma once

#include <algorithm>
#include <cmath>
#include <deque>
#include <memory>
#include <string>
#include <vector>

#include "simcore/driver_api.h"
#include "simcore/world.h"

namespace test {

using namespace simcore;

inline constexpr double kMph = 0.44704;       // m/s
inline constexpr double kFoot = 0.3048;       // m
inline constexpr double kTestCrewMass = 100;  // sürücü ve donanım (Design.md 2.3)

struct Rig {
    World world;
    Entity& car;
    DriverApi driver;

    Rig(std::shared_ptr<const EntityLibrary> library, const std::string& type, const StartState& start = {{0, 0, 0}, 0, 0, true},
        const std::string& fit = "", double crew = kTestCrewMass)
        : world(std::move(library)), car(world.Get(world.Spawn(type, fit, start))), driver(car) {
        if (crew > 0) car.Seat("surucu", crew);
    }
    void Run(double seconds) {
        for (int i = 0; i < static_cast<int>(std::lround(seconds / World::kStep)); ++i) world.Step();
    }
    double Speed() const { return Norm(car.GetState().velocity); }
    double Traveled(const Vec3& from) const { return Norm(car.GetState().position - from); }
};

struct Acceleration {
    double to_60mph = 0, quarter_mile = 0, quarter_mile_speed = 0;
};

inline Acceleration MeasureAcceleration(Rig& rig) {
    rig.driver.SetDrive(0, 0, 1);
    rig.Run(1.5);
    const Vec3 start = rig.car.GetState().position;
    rig.driver.SetDrive(0, 1, 0);
    Acceleration out;
    for (double t = World::kStep; t < 40; t += World::kStep) {
        rig.world.Step();
        if (out.to_60mph == 0 && rig.Speed() >= 60 * kMph) out.to_60mph = t;
        if (rig.Traveled(start) >= 1320 * kFoot) {
            out.quarter_mile = t;
            out.quarter_mile_speed = rig.Speed();
            break;
        }
    }
    return out;
}

// from hızından duruşa kadar yol.
inline double MeasureBraking(Rig& rig, double from) {
    rig.Run(1);
    rig.driver.SetDrive(0, 0, 1);
    Vec3 start;
    bool started = false;
    for (int i = 0; i < 20 * 120; ++i) {
        const State before = rig.car.GetState();
        rig.world.Step();
        if (!started && Norm(before.velocity) >= from && rig.Speed() < from) {
            start = before.position;
            started = true;
        }
        if (started && rig.Speed() < 0.05) return rig.Traveled(start);
    }
    return -1;
}

struct Skidpad {
    double lateral_g = 0;   // yarıçapı koruyarak ulaşılan en yüksek değer, 1 s ortalaması
    double roll_at_06 = 0;  // 0,6 g'de yatış, derece
};

// Sağa sabit daire; hız yavaşça artar, sürücü yarıçapı direksiyonla tutar.
inline Skidpad MeasureSkidpad(std::shared_ptr<const EntityLibrary> library, const std::string& type, double radius) {
    Rig rig(std::move(library), type, {{0, 0, 0}, 0, 11, true});
    const Vec3 center{0, -radius, 0};
    Skidpad out;
    double integral = 0, target = 11;
    std::deque<double> window;
    for (int i = 0; i < 60 * 120; ++i) {
        const State& s = rig.car.GetState();
        const Mat3 r = s.orientation.ToMatrix();
        const Vec3 forward{r.m[0][0], r.m[1][0], 0};
        const Vec3 cg = s.position + forward * -1.37 - center;
        const double error = std::hypot(cg.x, cg.y) - radius;  // dışarıda artı
        const Vec3 outward = Normalized({cg.x, cg.y, 0});
        const double outward_speed = Dot(s.velocity, outward);
        integral = std::clamp(integral + error * World::kStep, -3.0, 3.0);
        const double speed = rig.Speed();
        const double steer = 2.76 / radius + 0.12 * error + 0.12 * outward_speed + 0.08 * integral;
        if (i > 5 * 120) target += 0.12 * World::kStep;
        rig.driver.SetDrive(steer / DegToRad(35), std::clamp(0.12 + 0.6 * (target - speed), 0.0, 1.0), 0);
        rig.world.Step();

        const double g = speed * speed / (radius + error) / kGravity;
        window.push_back(g);
        if (window.size() > 120) window.pop_front();
        double mean = 0;
        for (double v : window) mean += v;
        mean /= static_cast<double>(window.size());
        if (std::abs(error) > 1.0) {
            if (i > 5 * 120) break;
            continue;
        }
        if (window.size() == 120) out.lateral_g = std::max(out.lateral_g, mean);
        if (out.roll_at_06 == 0 && mean >= 0.6) out.roll_at_06 = std::abs(rig.car.GetState().RollDeg());
    }
    return out;
}

}  // namespace test
