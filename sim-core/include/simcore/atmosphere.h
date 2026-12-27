// ISA standart atmosferi. Uçağın, aracın ve ekipmanın gördüğü hava tek yerden gelir.
#pragma once

#include <cmath>

namespace simcore {

inline constexpr double kSeaLevelDensity = 1.225;    // kg/m³
inline constexpr double kSeaLevelPressure = 101325;  // Pa
inline constexpr double kAirGasConstant = 287.05287; // J/(kg·K)
inline constexpr double kAirHeatRatio = 1.4;

struct AirSample {
    double density = kSeaLevelDensity;
    double pressure = kSeaLevelPressure;
    double temperature = 288.15;   // K
    double sound_speed = 340.294;  // m/s
};

// altitude: deniz düzeyinden metre. 32 km üstünde son katmanın eğilimi sürer.
inline AirSample StandardAir(double altitude, double density_ratio = 1) {
    struct Layer {
        double base, temperature, lapse, pressure;  // m, K, K/m, Pa
    };
    static constexpr Layer kLayers[] = {{0, 288.15, -0.0065, 101325}, {11000, 216.65, 0, 22632.06}, {20000, 216.65, 0.001, 5474.889}};
    constexpr double kStandardGravity = 9.80665, kEarthRadius = 6356766;
    const double h = kEarthRadius * altitude / (kEarthRadius + altitude);  // jeopotansiyel yükseklik
    const Layer& layer = h < kLayers[1].base ? kLayers[0] : h < kLayers[2].base ? kLayers[1] : kLayers[2];

    AirSample air;
    air.temperature = layer.temperature + layer.lapse * (h - layer.base);
    const double ratio = layer.lapse == 0
        ? std::exp(-kStandardGravity * (h - layer.base) / (kAirGasConstant * layer.temperature))
        : std::pow(air.temperature / layer.temperature, -kStandardGravity / (kAirGasConstant * layer.lapse));
    air.pressure = layer.pressure * ratio * density_ratio;
    // z = 0'da kSeaLevelDensity ile bit düzeyinde aynı çıkar.
    air.density = kSeaLevelDensity * density_ratio * (layer.pressure * ratio / kSeaLevelPressure) * (288.15 / air.temperature);
    air.sound_speed = std::sqrt(kAirHeatRatio * kAirGasConstant * air.temperature);
    return air;
}

}  // namespace simcore
