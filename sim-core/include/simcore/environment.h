#pragma once

#include <algorithm>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "simcore/atmosphere.h"
#include "simcore/math.h"

namespace simcore {

struct GroundSample {
    double height = 0;       // m, dünya z
    Vec3 normal{0, 0, 1};    // birim vektör
    double friction = 1;     // kuru asfaltın katı: ıslak yaklaşık 0,7, kar 0,3; kara araçları kullanır
};

class ITerrain {
public:
    virtual ~ITerrain() = default;
    virtual GroundSample Sample(double x, double y) const = 0;
};

// Eğimli düzlem. slope_x ve slope_y, x ve y yönünde metre başına yükselmedir; ikisi de 0 ise düz zemin.
class PlaneTerrain : public ITerrain {
public:
    explicit PlaneTerrain(double slope_x = 0, double slope_y = 0, double friction = 1)
        : slope_x_(slope_x), slope_y_(slope_y), friction_(friction), normal_(Normalized({-slope_x, -slope_y, 1})) {}
    GroundSample Sample(double x, double y) const override { return {slope_x_ * x + slope_y_ * y, normal_, friction_}; }

private:
    double slope_x_, slope_y_, friction_;
    Vec3 normal_;
};

// Duvar, tavan, masa gibi zemin dışındaki engeller. Kişiler ve kara araçları çarpar.
class IObstacles {
public:
    virtual ~IObstacles() = default;
    // Tabanı foot'ta duran dik silindir bir engelle kesişiyor mu?
    virtual bool Overlaps(const Vec3& foot, double radius, double height) const = 0;
    // Aynı dairenin üstüne bastığı en yüksek yüzey, dünya z; foot.z + reach'ten yüksektekiler sayılmaz. Yoksa -sonsuz.
    virtual double Support(const Vec3& foot, double radius, double reach) const = 0;
};

// Eksenlere paralel kutular; testler ve basit sahneler için.
class BoxObstacles : public IObstacles {
public:
    struct Box {
        Vec3 low, high;
    };
    explicit BoxObstacles(std::vector<Box> boxes) : boxes_(std::move(boxes)) {}
    bool Overlaps(const Vec3& foot, double radius, double height) const override {
        for (const Box& b : boxes_)
            if (foot.z < b.high.z && foot.z + height > b.low.z && Under(b, foot, radius)) return true;
        return false;
    }
    double Support(const Vec3& foot, double radius, double reach) const override {
        double best = -std::numeric_limits<double>::infinity();
        for (const Box& b : boxes_)
            if (b.high.z > best && b.high.z <= foot.z + reach && Under(b, foot, radius)) best = b.high.z;
        return best;
    }

private:
    static bool Under(const Box& b, const Vec3& p, double radius) {
        const double dx = p.x - std::clamp(p.x, b.low.x, b.high.x), dy = p.y - std::clamp(p.y, b.low.y, b.high.y);
        return dx * dx + dy * dy < radius * radius;
    }
    std::vector<Box> boxes_;
};

// Tırmanılan dik merdiven. heading_deg: tırmananın baktığı yön.
struct Ladder {
    std::string name;
    Vec3 foot, top;  // m, dünya
    double heading_deg = 0;
};

struct Environment {
    const ITerrain* terrain = nullptr;
    const IObstacles* obstacles = nullptr;  // yoksa engel yok
    const std::vector<Ladder>* ladders = nullptr;
    Vec3 wind;                    // havanın dünya eksenindeki hızı, m/s
    double air_density = kSeaLevelDensity;   // z = 0 düzeyinde, kg/m³

    double ground_friction = 1;              // havanın yüzeye etkisi: ıslak yaklaşık 0,7, kar 0,3; zeminin kendi friction'ı ile çarpılır
    double icing = 0;                        // buzlanma koşulu: 0 yok, 1 şiddetli; hava 0 °C altındaysa etkili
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
