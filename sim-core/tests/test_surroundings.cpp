// Varlığın çevresi: coğrafi çevrim, gerçek arazi, bölgesel hava.
#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <cmath>
#include <filesystem>
#include <memory>

#include "simcore/driver_api.h"
#include "simcore/geo.h"
#include "simcore/height_map.h"
#include "simcore/world.h"
#include "support.h"

using namespace simcore;
using doctest::Approx;

namespace {

constexpr double kKonyaLat = 37.979, kKonyaLon = 32.5619;

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{test::ShippedData()});
    return library;
}

}  // namespace

TEST_CASE("coğrafi çevrim gidip gelince aynı noktayı verir") {
    const GeoFrame frame(kKonyaLat, kKonyaLon);
    CHECK(Norm(frame.ToWorld({kKonyaLat, kKonyaLon, 0})) < 1e-6);
    for (const double x : {-80000.0, -500.0, 0.0, 60000.0})
        for (const double y : {-90000.0, 0.0, 30.0, 70000.0}) {
            const Vec3 at{x, y, 1200};
            CHECK(Norm(frame.ToWorld(frame.ToGeodetic(at)) - at) < 1e-5);
            const Geodetic g = frame.ToGeodetic(at), back = FromEcef(ToEcef(g));
            CHECK(back.latitude == Approx(g.latitude).epsilon(1e-12));
            CHECK(back.longitude == Approx(g.longitude).epsilon(1e-12));
            CHECK(std::abs(back.height - 1200) < 1e-5);
        }
}

TEST_CASE("ECEF bilinen noktalarda doğrudur") {
    CHECK(Norm(ToEcef({0, 0, 0}) - Vec3{6378137, 0, 0}) < 1e-6);
    CHECK(Norm(ToEcef({90, 0, 0}) - Vec3{0, 0, 6356752.314245}) < 1e-5);
    CHECK(Norm(ToEcef({0, 90, 100}) - Vec3{0, 6378237, 0}) < 1e-6);
}

TEST_CASE("dünya düzleminde uzunluk ve yön korunur") {
    const GeoFrame frame(kKonyaLat, kKonyaLon);
    // Konya pisti 01R/19L: OurAirports eşikleri; yayımlanan uzunluk 10990 ft.
    const Vec3 south = frame.ToWorld({37.9646, 32.556301, 0}), north = frame.ToWorld({37.993401, 32.567402, 0});
    CHECK(Norm(north - south) == Approx(10990 * 0.3048).epsilon(0.005));
    // Kısa bir adım, düzlemde ve ECEF'te aynı uzunluktadır ve aynı yöne gider.
    for (const Vec3 at : {Vec3{0, 0, 0}, Vec3{40000, -70000, 0}, Vec3{-60000, 50000, 0}}) {
        const Mat3 r = frame.WorldToEcef(at);
        for (const Vec3 step : {Vec3{10, 0, 0}, Vec3{0, 10, 0}, Vec3{0, 0, 10}}) {
            const Vec3 moved = ToEcef(frame.ToGeodetic(at + step)) - ToEcef(frame.ToGeodetic(at));
            CHECK(Norm(moved - r * step) < 0.002);
        }
    }
    CHECK(std::abs(frame.Convergence({0, 0, 0})) < 1e-6);
    CHECK(frame.Convergence({0, -70000, 0}) == Approx(0.49).epsilon(0.03));  // doğuda gerçek kuzey düzleminkinin solunda kalır
}

TEST_CASE("yükseklik ızgarası düğümler arasında doğrusaldır") {
    const HeightMap map(-100, -100, 100, 3, 3, {0, 10, 20, 10, 20, 30, 20, 30, 40});  // 0,1 eğimli düzlem
    CHECK(map.Sample(0, 0).height == Approx(20));
    CHECK(map.Sample(-50, 25).height == Approx(17.5));
    CHECK(map.Sample(1e6, 1e6).height == Approx(40));
    CHECK(map.Covers(100, 100));
    CHECK_FALSE(map.Covers(101, 0));
    const Vec3 expected = Normalized({-0.1, -0.1, 1});
    CHECK(Norm(map.Sample(-50, 25).normal - expected) < 1e-9);
    CHECK_THROWS(HeightMap(0, 0, 100, 3, 3, {0, 1}));
    CHECK_THROWS(HeightMap::Load(test::ShippedData() / "yok.bin"));
}

TEST_CASE("bölgesel havanın kenarı yumuşaktır, sonraki bölge baskındır") {
    WeatherSample windy;
    windy.wind = {10, 0, 0};
    windy.visibility = 400;
    WeatherSample snowy;
    snowy.snow = 1;
    ZonedWeather::Zone circle{"daire", {}, {0, 0, 0}, 5000, 1000, -1e9, 3000, windy};
    ZonedWeather::Zone square{"kare", {{-1000, -1000, 0}, {1000, -1000, 0}, {1000, 1000, 0}, {-1000, 1000, 0}}, {}, 0, 200, -1e9, 1e9, snowy};
    const ZonedWeather weather({}, {circle, square});
    CHECK(weather.At({3000, 0, 100}).wind.x == Approx(10));
    CHECK(weather.At({4500, 0, 100}).wind.x == Approx(5));
    CHECK(weather.At({4500, 0, 100}).visibility == Approx(4000));
    CHECK(weather.At({6000, 0, 100}).wind.x == 0);
    CHECK(weather.At({3000, 0, 3500}).wind.x == 0);  // katmanın üstünde
    CHECK(weather.At({0, 0, 100}).wind.x == 0);      // kare daha sonra gelir
    CHECK(weather.At({0, 0, 100}).GroundFriction() == Approx(0.3));
    CHECK(SignedDistance(square.polygon, {900, 0, 0}) == Approx(100));
    // İlerleyen toz cephesi: 100 saniye sonra 1500 m doğudadır.
    WeatherSample dusty;
    dusty.dust = 1;
    ZonedWeather::Zone front{"toz", {}, {0, 0, 0}, 1000, 500, -1e9, 1e9, dusty};
    front.drift = {0, -15, 0};
    const ZonedWeather moving({}, {front});
    CHECK(moving.At({0, 0, 0}).dust == 1);
    CHECK(moving.At({0, 0, 0}, 100).dust == 0);
    CHECK(moving.At({0, -1500, 0}, 100).dust == 1);
    CHECK(moving.At({0, -2250, 0}, 100).dust == Approx(0.5));
    CHECK(SignedDistance(square.polygon, {1300, 1400, 0}) == Approx(-500));
}

TEST_CASE("iki araç aynı anda farklı havadadır: ıslak ve karlı bölgede fren yolu uzar") {
    WeatherSample snowy;
    snowy.snow = 1;
    World world(Library());
    world.SetWeather(std::make_shared<ZonedWeather>(WeatherSample{}, std::vector<ZonedWeather::Zone>{{"kar", {}, {0, 5000, 0}, 2000, 100, -1e9, 1e9, snowy}}));
    double distance[2] = {};
    EntityId cars[2] = {world.Spawn("taksi", "", {{0, 0, 0}, 0, 20, true}), world.Spawn("taksi", "", {{0, 5000, 0}, 0, 20, true})};
    for (const EntityId id : cars) DriverApi(world.Get(id)).SetDrive(0, 0, 1);
    for (int i = 0; i < 25 * 120; ++i) world.Step();
    for (int i = 0; i < 2; ++i) {
        distance[i] = world.Get(cars[i]).GetState().position.x;
        CHECK(Norm(world.Get(cars[i]).GetState().velocity) < 0.2);
    }
    CHECK(distance[1] > 2.2 * distance[0]);
    CHECK(distance[1] < 5 * distance[0]);
}

TEST_CASE("uçak yalnızca rüzgârlı bölgede hava hızı ile yer hızı arasında fark görür") {
    WeatherSample windy;
    windy.wind = {-20, 0, 0};  // kuzeyden: karşı rüzgâr
    World world(Library());
    world.SetWeather(std::make_shared<ZonedWeather>(WeatherSample{}, std::vector<ZonedWeather::Zone>{{"ruzgar", {}, {0, 0, 0}, 5000, 500, -1e9, 1e9, windy}}));
    const EntityId inside = world.Spawn("cessna172", "", {{0, 0, 1500}, 0, 40, true}), outside = world.Spawn("cessna172", "", {{20000, 0, 1500}, 0, 55, true});
    for (int i = 0; i < 5 * 120; ++i) world.Step();
    const auto headwind = [&](EntityId id) { return world.Get(id).Packet().Value("airspeed") - Norm(world.Get(id).GetState().velocity); };
    CHECK(headwind(inside) == Approx(20).epsilon(0.03));
    CHECK(std::abs(headwind(outside)) < 0.05);
}

TEST_CASE("katı cisim haritası: üst kot, dönüş, ölçek ve birleştirme") {
    SolidMap map;
    map.Add(test::Boulder(2), {-103, 57, 10}, Mat3::Diagonal(1, 1, 1));
    CHECK(map.Overlaps({-103, 57, 10.5}, 0.3, 1));
    CHECK_FALSE(map.Overlaps({-103, 57, 12.1}, 0.3, 1));  // üstünde
    CHECK_FALSE(map.Overlaps({-103, 59.6, 10.2}, 0.3, 1));  // yanında
    CHECK(map.Support({-103, 57, 11.8}, 0.2, 0.4) == Approx(12).epsilon(0.01));
    CHECK(map.Support({-103, 57, 10}, 0.2, 0.4) < 0);  // erişilmeyecek kadar yüksek

    // Bir ekseni iki kat uzun, 90 derece dönmüş: uzun yanı y yönündedir.
    Mat3 turned;
    turned.m[0] = {0, -1, 0}, turned.m[1] = {2, 0, 0}, turned.m[2] = {0, 0, 1};
    SolidMap longer;
    longer.Add(test::Boulder(2), {0, 0, 0}, turned);
    CHECK(longer.Overlaps({0, 3, 0.1}, 0.2, 1));
    CHECK_FALSE(longer.Overlaps({3, 0, 0.1}, 0.2, 1));
    // Büyütülünce delik kalmaz.
    for (double x = -1.5; x <= 1.5; x += 0.25)
        for (double y = -3; y <= 3; y += 0.25)
            if (x * x + y * y / 4 < 3.2) CHECK(longer.Overlaps({x, y, 0.1}, 0.05, 1));

    map.Merge(longer);
    CHECK(map.Overlaps({0, 3, 0.1}, 0.2, 1));
    CHECK(map.Overlaps({-103, 57, 10.5}, 0.3, 1));
}
