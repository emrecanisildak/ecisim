#include "simcore/geo.h"

#include <cmath>

namespace simcore {
namespace {

constexpr double kA = 6378137.0;                 // m, büyük yarı eksen
constexpr double kF = 1 / 298.257223563;         // basıklık
constexpr double kE2 = kF * (2 - kF);            // birinci dışmerkezliğin karesi
constexpr double kN = kF / (2 - kF);             // üçüncü basıklık

// Krüger dizisi, n'nin dördüncü kuvvetine kadar (Karney 2011, denklem 35 ve 36); bölge içinde hata nanometredir.
constexpr double kN2 = kN * kN, kN3 = kN2 * kN, kN4 = kN2 * kN2;
constexpr double kRadius = kA / (1 + kN) * (1 + kN2 / 4 + kN4 / 64);
constexpr std::array<double, 4> kAlpha = {
    kN / 2 - 2 * kN2 / 3 + 5 * kN3 / 16 + 41 * kN4 / 180, 13 * kN2 / 48 - 3 * kN3 / 5 + 557 * kN4 / 1440,
    61 * kN3 / 240 - 103 * kN4 / 140, 49561 * kN4 / 161280};
constexpr std::array<double, 4> kBeta = {
    kN / 2 - 2 * kN2 / 3 + 37 * kN3 / 96 - kN4 / 360, kN2 / 48 + kN3 / 15 - 437 * kN4 / 1440,
    17 * kN3 / 480 - 37 * kN4 / 840, 4397 * kN4 / 161280};

struct Plane {
    double north = 0, east = 0;
};

// Merkez boylamına göre düzlem konumu; lambda: boylam farkı, rad.
Plane Project(double latitude, double lambda) {
    const double e = std::sqrt(kE2), s = std::sin(latitude);
    const double t = std::sinh(std::atanh(s) - e * std::atanh(e * s));  // konform enlemin tanjantı
    const double xi = std::atan2(t, std::cos(lambda)), eta = std::asinh(std::sin(lambda) / std::hypot(t, std::cos(lambda)));
    Plane out{xi, eta};
    for (int j = 0; j < 4; ++j) {
        const double k = 2.0 * (j + 1);
        out.north += kAlpha[j] * std::sin(k * xi) * std::cosh(k * eta);
        out.east += kAlpha[j] * std::cos(k * xi) * std::sinh(k * eta);
    }
    return {out.north * kRadius, out.east * kRadius};
}

}  // namespace

Vec3 ToEcef(const Geodetic& at) {
    const double lat = DegToRad(at.latitude), lon = DegToRad(at.longitude);
    const double normal = kA / std::sqrt(1 - kE2 * std::sin(lat) * std::sin(lat));
    return {(normal + at.height) * std::cos(lat) * std::cos(lon), (normal + at.height) * std::cos(lat) * std::sin(lon),
            (normal * (1 - kE2) + at.height) * std::sin(lat)};
}

Geodetic FromEcef(const Vec3& p) {
    const double flat = std::hypot(p.x, p.y);
    double lat = std::atan2(p.z, flat * (1 - kE2)), height = 0;
    for (int i = 0; i < 6; ++i) {  // yeryüzüne yakın noktada üç adım yeter
        const double s = std::sin(lat), normal = kA / std::sqrt(1 - kE2 * s * s);
        height = flat * std::cos(lat) + p.z * s - kA * kA / normal;
        lat = std::atan2(p.z, flat * (1 - kE2 * normal / (normal + height)));
    }
    return {RadToDeg(lat), RadToDeg(std::atan2(p.y, p.x)), height};
}

GeoFrame::GeoFrame(double latitude, double longitude) : latitude_(latitude), longitude_(longitude) {
    northing_ = Project(DegToRad(latitude), 0).north;
}

Vec3 GeoFrame::ToWorld(const Geodetic& at) const {
    const Plane p = Project(DegToRad(at.latitude), DegToRad(std::remainder(at.longitude - longitude_, 360.0)));
    return {p.north - northing_, -p.east, at.height};
}

Geodetic GeoFrame::ToGeodetic(const Vec3& world) const {
    const double xi = (world.x + northing_) / kRadius, eta = -world.y / kRadius;
    double x = xi, y = eta;
    for (int j = 0; j < 4; ++j) {
        const double k = 2.0 * (j + 1);
        x -= kBeta[j] * std::sin(k * xi) * std::cosh(k * eta);
        y -= kBeta[j] * std::cos(k * xi) * std::sinh(k * eta);
    }
    const double t = std::sin(x) / std::hypot(std::sinh(y), std::cos(x));  // konform enlemin tanjantı
    const double e = std::sqrt(kE2);
    double tau = t;
    for (int i = 0; i < 5; ++i) {  // Newton; üç adımda makine duyarlığına iner
        const double sigma = std::sinh(e * std::atanh(e * tau / std::hypot(1.0, tau)));
        const double now = tau * std::hypot(1.0, sigma) - sigma * std::hypot(1.0, tau);
        tau += (t - now) / std::hypot(1.0, now) * (1 + (1 - kE2) * tau * tau) / ((1 - kE2) * std::hypot(1.0, tau));
    }
    return {RadToDeg(std::atan(tau)), longitude_ + RadToDeg(std::atan2(std::sinh(y), std::cos(x))), world.z};
}

double GeoFrame::Convergence(const Vec3& world) const {
    // Konform izdüşümde gerçek kuzeye atılan küçük adımın düzlemdeki yönünden bulunur.
    Geodetic at = ToGeodetic(world);
    constexpr double kStep = 1e-4;  // derece, yaklaşık 11 m
    at.latitude += kStep;
    const Vec3 north = ToWorld(at);
    at.latitude -= 2 * kStep;
    const Vec3 south = ToWorld(at);
    return RadToDeg(std::atan2(north.y - south.y, north.x - south.x));
}

Mat3 GeoFrame::WorldToEcef(const Vec3& world) const {
    const Geodetic at = ToGeodetic(world);
    const double lat = DegToRad(at.latitude), lon = DegToRad(at.longitude), turn = DegToRad(Convergence(world));
    const Vec3 north{-std::sin(lat) * std::cos(lon), -std::sin(lat) * std::sin(lon), std::cos(lat)};
    const Vec3 west{std::sin(lon), -std::cos(lon), 0};
    const Vec3 up{std::cos(lat) * std::cos(lon), std::cos(lat) * std::sin(lon), std::sin(lat)};
    const Vec3 x = north * std::cos(turn) - west * std::sin(turn), y = north * std::sin(turn) + west * std::cos(turn);
    Mat3 r;
    r.m[0] = {x.x, y.x, up.x};
    r.m[1] = {x.y, y.y, up.y};
    r.m[2] = {x.z, y.z, up.z};
    return r;
}

}  // namespace simcore
