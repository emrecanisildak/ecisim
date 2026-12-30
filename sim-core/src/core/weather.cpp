#include "simcore/weather.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace simcore {

double WeatherSample::GroundFriction() const {
    // Islak asfalt yaklaşık 0,7, kar 0,3 (GroundSample::friction ile aynı ölçek).
    const double wet = 1 - 0.3 * std::clamp(wetness, 0.0, 1.0);
    return wet + (0.3 - wet) * std::clamp(snow, 0.0, 1.0);
}

WeatherSample Blend(const WeatherSample& a, const WeatherSample& b, double t) {
    if (t <= 0) return a;
    if (t >= 1) return b;
    const auto mix = [t](double x, double y) { return x + (y - x) * t; };
    WeatherSample out;
    out.wind = a.wind + (b.wind - a.wind) * t;
    out.temperature_offset = mix(a.temperature_offset, b.temperature_offset);
    out.pressure_ratio = mix(a.pressure_ratio, b.pressure_ratio);
    out.icing = mix(a.icing, b.icing);
    out.wetness = mix(a.wetness, b.wetness);
    out.snow = mix(a.snow, b.snow);
    out.cloud_cover = mix(a.cloud_cover, b.cloud_cover);
    out.cloud_base = mix(a.cloud_base, b.cloud_base);
    // Görüş katlarla algılanır: 40 km'den 400 m'ye geçişin ortası 20 km değil 4 km'dir.
    out.visibility = std::exp(mix(std::log(std::max(a.visibility, 1.0)), std::log(std::max(b.visibility, 1.0))));
    out.rain = mix(a.rain, b.rain);
    out.snowfall = mix(a.snowfall, b.snowfall);
    out.dust = mix(a.dust, b.dust);
    out.thunder = t < 0.5 ? a.thunder : b.thunder;
    return out;
}

double SignedDistance(const std::vector<Vec3>& polygon, const Vec3& p) {
    double nearest = std::numeric_limits<double>::infinity();
    bool inside = false;
    for (std::size_t i = 0, j = polygon.size() - 1; i < polygon.size(); j = i++) {
        const Vec3 &a = polygon[j], &b = polygon[i];
        const double ex = b.x - a.x, ey = b.y - a.y, wx = p.x - a.x, wy = p.y - a.y;
        const double length = ex * ex + ey * ey, t = length > 0 ? std::clamp((wx * ex + wy * ey) / length, 0.0, 1.0) : 0;
        nearest = std::min(nearest, std::hypot(wx - ex * t, wy - ey * t));
        if ((a.y > p.y) != (b.y > p.y) && p.x < ex * (p.y - a.y) / ey + a.x) inside = !inside;
    }
    return inside ? nearest : -nearest;
}

double ZonedWeather::Weight(const Zone& zone, const Vec3& at) {
    if (at.z < zone.base || at.z > zone.top) return 0;
    const double depth = zone.polygon.size() >= 3 ? SignedDistance(zone.polygon, at)
                                                  : zone.radius - std::hypot(at.x - zone.center.x, at.y - zone.center.y);
    if (depth <= 0) return 0;
    const double u = zone.edge > 0 ? std::min(1.0, depth / zone.edge) : 1;
    return u * u * (3 - 2 * u);
}

WeatherSample ZonedWeather::At(const Vec3& position, double seconds) const {
    WeatherSample now = general_;
    for (const Zone& zone : zones_)
        if (const double weight = Weight(zone, position - zone.drift * seconds); weight > 0) now = Blend(now, zone.weather, weight);
    return now;
}

}  // namespace simcore
