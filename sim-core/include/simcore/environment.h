#pragma once

#include "simcore/atmosphere.h"
#include "simcore/math.h"

namespace simcore {

struct GroundSample {
    double height = 0;       // m, dünya z
    Vec3 normal{0, 0, 1};    // birim vektör
};

class ITerrain {
public:
    virtual ~ITerrain() = default;
    virtual GroundSample Sample(double x, double y) const = 0;
};

// Eğimli düzlem. slope_x ve slope_y, x ve y yönünde metre başına yükselmedir; ikisi de 0 ise düz zemin.
class PlaneTerrain : public ITerrain {
public:
    explicit PlaneTerrain(double slope_x = 0, double slope_y = 0)
        : slope_x_(slope_x), slope_y_(slope_y), normal_(Normalized({-slope_x, -slope_y, 1})) {}
    GroundSample Sample(double x, double y) const override { return {slope_x_ * x + slope_y_ * y, normal_}; }

private:
    double slope_x_, slope_y_;
    Vec3 normal_;
};

struct Environment {
    const ITerrain* terrain = nullptr;
    Vec3 wind;                    // havanın dünya eksenindeki hızı, m/s
    double air_density = kSeaLevelDensity;   // z = 0 düzeyinde, kg/m³

    double temperature_offset = 0;           // standart güne göre sıcaklık farkı, K; sıcak günde hava seyrektir

    // Standart atmosferin z yüksekliğindeki hâli; yoğunluk ve basınç air_density ile ölçeklenir.
    AirSample AirAt(double z) const {
        AirSample air = StandardAir(z, air_density / kSeaLevelDensity);
        if (temperature_offset != 0) {
            const double warmer = 1 + temperature_offset / air.temperature;
            air.temperature *= warmer;
            air.density /= warmer;
            air.sound_speed *= std::sqrt(warmer);
        }
        return air;
    }
};

}  // namespace simcore
