// Bölgesel hava. Çekirdek her varlığa bulunduğu yerin havasını verir; görüntü tarafı aynı örneği çizer.
#pragma once

#include <memory>
#include <string>
#include <vector>

#include "simcore/math.h"

namespace simcore {

struct WeatherSample {
    Vec3 wind;                       // havanın dünya eksenindeki hızı, m/s
    double temperature_offset = 0;   // standart güne göre, K
    double pressure_ratio = 1;       // deniz düzeyi basıncının standarda oranı
    double icing = 0;                // 0-1
    double wetness = 0;              // yüzey: 0 kuru, 1 ıslak
    double snow = 0;                 // yüzey: 0 yok, 1 kar kaplı
    // Fiziği etkilemeyen, yalnızca çizilenler.
    double cloud_cover = 0;          // 0-1
    double cloud_base = 1500;        // m, yerden
    double visibility = 40000;       // m
    double rain = 0, snowfall = 0;   // yağış şiddeti, 0-1
    double dust = 0;                 // havadaki toz ve kum: 0 yok, 1 kum fırtınası
    bool thunder = false;

    double GroundFriction() const;   // kuru asfaltın katı
};

// a'dan b'ye doğrusal geçiş; t 0-1.
WeatherSample Blend(const WeatherSample& a, const WeatherSample& b, double t);

class IWeather {
public:
    virtual ~IWeather() = default;
    // seconds: simülasyonun başından beri geçen süre; hareketli bölgelerin yerini belirler. İş parçacıklarından eşzamanlı okunur.
    virtual WeatherSample At(const Vec3& position, double seconds = 0) const = 0;
    virtual const class ZonedWeather* Zoned() const { return nullptr; }  // bölgeleri olan havaysa kendisi
};

// Genel hava ve üstüne binen bölgeler. Bölgenin kenarında geçiş yumuşaktır; örtüşen bölgelerde listede sonra gelen baskındır.
class ZonedWeather : public IWeather {
public:
    struct Zone {
        std::string name;
        std::vector<Vec3> polygon;  // en az üç köşe varsa sınır budur; yoksa daire
        Vec3 center;
        double radius = 0;          // m
        double edge = 2000;         // m, sınırdan içeriye doğru geçişin genişliği
        double base = -1e9, top = 1e9;  // m, deniz düzeyinden; bu katmanın dışında bölge yoktur
        WeatherSample weather;
        Vec3 drift;                 // m/s; bölge bu hızla kayar (ilerleyen fırtına), 0 ise yerinde durur
    };

    explicit ZonedWeather(WeatherSample general = {}, std::vector<Zone> zones = {})
        : general_(general), zones_(std::move(zones)) {}

    WeatherSample At(const Vec3& position, double seconds = 0) const override;
    const ZonedWeather* Zoned() const override { return this; }
    const WeatherSample& General() const { return general_; }
    const std::vector<Zone>& Zones() const { return zones_; }  // görüntü tarafı bölgeyi uzaktan da çizer
    static double Weight(const Zone& zone, const Vec3& position);  // 0 dışında, 1 içinde

private:
    WeatherSample general_;
    std::vector<Zone> zones_;
};

// Çokgenin sınırına uzaklık; içeride artı. Yalnızca x ve y kullanılır.
double SignedDistance(const std::vector<Vec3>& polygon, const Vec3& point);

}  // namespace simcore
