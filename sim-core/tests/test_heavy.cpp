// Otobüs ve TIR: havalı fren, retarder, kapılar, beşinci teker (Design.md 13).
#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <chrono>
#include <cstdio>

#include "car_maneuvers.h"
#include "support.h"

using namespace test;
using doctest::Approx;

namespace {

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData()});
    return library;
}

Vec3 PointOn(const State& s, const Vec3& local) { return s.position + s.orientation.ToMatrix() * local; }
const State& Trailer(const StatePacket& packet) { return packet.bodies.at(0).state; }

// Aracın o anda çevresinde döndüğü nokta.
Vec3 TurnCenter(const State& s) {
    const double rate = (s.orientation.ToMatrix() * s.angular_velocity).z;
    return {s.position.x - s.velocity.y / rate, s.position.y + s.velocity.x / rate, 0};
}
double FlatDistance(const Vec3& a, const Vec3& b) { return std::hypot(a.x - b.x, a.y - b.y); }

// Sabit hızda, dış ön köşesi istenen yarıçapta kalacak biçimde sağa döner; köşenin yarıçapını döndürür.
double Circle(Rig& rig, double speed, const Vec3& corner, double radius, double seconds) {
    double steer = 0.8, reached = 0;
    for (int i = 0; i < seconds * 120; ++i) {
        rig.driver.SetDrive(steer, std::clamp(0.1 + 0.4 * (speed - rig.Speed()), 0.0, 1.0), rig.Speed() > speed + 0.3 ? 0.1 : 0);
        rig.world.Step();
        if (i < 5 * 120) continue;
        const State& s = rig.car.GetState();
        reached = FlatDistance(PointOn(s, corner), TurnCenter(s));
        steer = std::clamp(steer + 0.0004 * (reached - radius), 0.0, 1.0);
    }
    return reached;
}

double HoldSpeed(const Rig& rig, double speed) { return std::clamp(0.15 + 0.5 * (speed - rig.Speed()), 0.0, 1.0); }

// Kaygan virajda tam fren: çekici ile römork arasındaki en büyük açı, derece.
double Jackknife(std::shared_ptr<const EntityLibrary> library, const std::string& type) {
    Rig rig(std::move(library), type, {{0, 0, 0}, 0, 18, true}, "tir_yuklu");
    rig.world.SetTerrain(std::make_shared<PlaneTerrain>(0, 0, 0.4));
    for (int i = 0; i < 6 * 120; ++i) {
        rig.driver.SetDrive(0.028, HoldSpeed(rig, 18), 0);
        rig.world.Step();
    }
    double largest = 0;
    for (int i = 0; i < 12 * 120 && rig.Speed() > 1; ++i) {
        rig.driver.SetDrive(0.028, 0, 1);
        rig.world.Step();
        largest = std::max(largest, std::abs(rig.car.Packet().Value("trailer_angle")));
    }
    return largest;
}

}  // namespace

TEST_CASE("TIR 40 tondur, yük römorktadır ve tekerlekler ağırlığı taşır") {
    Rig rig(Library(), "tir", {{0, 0, 0}, 0, 0, false}, "tir_yuklu", 0);
    rig.Run(4);
    const StatePacket packet = rig.car.Packet();
    double load = 0, lead = 0;
    for (const char* axle : {"on", "arka", "romork_1", "romork_2", "romork_3"})
        for (const char* side : {"_sol", "_sag"}) {
            const double wheel = packet.Value(std::string("wheel.") + axle + side + ".load");
            load += wheel;
            if (std::string(axle) == "on" || std::string(axle) == "arka") lead += wheel;
        }
    CHECK(load == Approx(40000 * kGravity).epsilon(0.002));
    CHECK(lead - packet.Value("hitch_load") == Approx(7800 * kGravity).epsilon(0.005));
    CHECK(packet.Value("hitch_load") == Approx(32200 * kGravity * (1 - 6.1 / 7.71)).epsilon(0.02));  // king pim çevresinde moment
    CHECK(packet.Value("wheel.romork_1_sol.load") == Approx(packet.Value("wheel.romork_3_sol.load")).epsilon(0.05));
    CHECK(std::abs(Trailer(packet).PitchDeg()) < 0.3);
    CHECK(packet.bodies.at(0).name == "romork");
    // Beşinci teker ayrılmaz.
    CHECK(Norm(PointOn(packet.state, {-3.1, 0, 1.15}) - PointOn(Trailer(packet), {0, 0, 1.15})) < 0.002);
}

TEST_CASE("TIR 12,5 / 5,3 m halkasında döner") {
    Rig rig(Library(), "tir", {{0, 0, 0}, 0, 1.5, true}, "tir_yuklu");
    const double outer = Circle(rig, 1.5, {1.4, 1.275, 0}, 12.47, 100);
    const StatePacket packet = rig.car.Packet();
    const Vec3 center = TurnCenter(packet.state);
    double inner = 1e9;
    for (double x = 1.6; x > -12; x -= 0.05) inner = std::min(inner, FlatDistance(PointOn(Trailer(packet), {x, -1.275, 0}), center));
    const double bogie = FlatDistance(PointOn(Trailer(packet), {-7.71, 0, 0}), center);
    std::printf("  TIR halkası: dış köşe %.2f m, iç kenar %.2f m (en az 5,3), römork dingili %.2f m\n", outer, inner, bogie);
    CHECK(outer == Approx(12.47).epsilon(0.005));
    CHECK(inner > 5.2);
    CHECK(bogie == Approx(6.70).epsilon(0.05));  // Design.md 13.10, dönüş geometrisi
}

TEST_CASE("yüklü TIR 0,5 g altında devrilir, boş TIR kayar") {
    // Eşik: römorkun iç tekerleklerinin üçü de yerden kesildiği andaki yanal ivme.
    const auto ramp = [](const char* fit) {
        Rig rig(Library(), "tir", {{0, 0, 0}, 0, 18, true}, fit);
        double lift = 0, largest = 0;
        for (int i = 0; i < 30 * 120; ++i) {
            rig.driver.SetDrive(i / 120.0 * 0.006, HoldSpeed(rig, 18), 0);
            rig.world.Step();
            const StatePacket packet = rig.car.Packet();
            largest = std::max(largest, packet.Value("lateral_g"));
            const double inner = packet.Value("wheel.romork_1_sag.load") + packet.Value("wheel.romork_2_sag.load") + packet.Value("wheel.romork_3_sag.load");
            if (lift == 0 && inner == 0) lift = packet.Value("lateral_g");
            if (std::abs(packet.Value("trailer_roll")) > 20) return std::tuple{lift, largest, true};
        }
        return std::tuple{lift, largest, false};
    };
    const auto [loaded, unused, tipped] = ramp("tir_yuklu");
    const auto [empty_lift, empty, empty_tipped] = ramp("");
    std::printf("  devrilme eşiği: yüklü %.2f g (Design.md 0,46); boş %.2f g'de kayar\n", loaded, empty);
    CHECK(tipped);
    CHECK(loaded == Approx(0.46).epsilon(0.12));  // Design.md 13.10; UMTRI: yüklü ağır kamyon 0,5 g altı
    CHECK_FALSE(empty_tipped);
    CHECK(empty > 0.55);
}

TEST_CASE("havalı fren gecikir ve UN R13 süresini aşmaz") {
    Rig rig(Library(), "tir", {{0, 0, 0}, 0, 20, true}, "tir_yuklu");
    rig.Run(1);
    rig.driver.SetDrive(0, 0, 1);
    double lead = 0, trailer = 0;
    for (double t = World::kStep; t < 2; t += World::kStep) {
        rig.world.Step();
        const StatePacket packet = rig.car.Packet();
        if (lead == 0 && packet.Value("brake_pressure") >= 0.75) lead = t;
        if (trailer == 0 && packet.Value("brake_pressure_trailer") >= 0.75) trailer = t;
    }
    std::printf("  %%75 basınç: çekici %.2f s, römork %.2f s (sınır 0,6)\n", lead, trailer);
    CHECK(lead > 0.3);
    CHECK(trailer > lead);
    CHECK(trailer <= 0.6);
}

TEST_CASE("fren mesafesi: TIR ve otobüs 5 m/s² üstünde yavaşlar") {
    for (const auto& [type, fit] : {std::pair{"tir", "tir_yuklu"}, {"tir", ""}, {"otobus", "otobus_dolu"}, {"otobus", ""}}) {
        Rig rig(Library(), type, {{0, 0, 0}, 0, 18, true}, fit);
        const double distance = MeasureBraking(rig, 60 / 3.6);
        const double mean = (60 / 3.6) * (60 / 3.6) / 2 / distance;
        std::printf("  %-7s %-12s 60 km/sa'ten %.1f m, ortalama %.2f m/s²\n", type, fit, distance, mean);
        CHECK(distance > 0);
        // UN R13: 0,15·v + v²/130 (otobüs) ve 0,15·v + v²/103,5 (TIR), v km/sa.
        CHECK(distance < 0.15 * 60 + 60.0 * 60 / (std::string(type) == "otobus" ? 130 : 103.5));
    }
}

TEST_CASE("katlanan dorse kabinin içinden geçmez") {
    Rig rig(Library(), "tir", {{0, 0, 0}, 0, 8, true}, "");
    double largest = 0;
    for (int i = 0; i < 15 * 120; ++i) {
        rig.driver.SetDrive(0.6, 0.3, 0);
        rig.world.Step();
        largest = std::max(largest, std::abs(rig.car.Packet().Value("trailer_angle")));
    }
    const StatePacket packet = rig.car.Packet();
    const double gap = Norm(PointOn(packet.state, {-3.1, 0, 1.15}) - PointOn(Trailer(packet), {0, 0, 1.15}));
    std::printf("  katlanan dorse: en çok %.1f°, beşinci tekerde açıklık %.1f mm, hız %.1f m/s\n", largest, 1000 * gap, rig.Speed());
    CHECK(largest > 110);
    CHECK(largest < 122);
    CHECK(gap < 0.02);
    CHECK(rig.Speed() < 15);
}

TEST_CASE("kaygan virajda ABS'siz TIR makaslar, ABS'li düz kalır") {
    TempData data;
    data.Write("entities/tir_absiz.json", R"({"id": "tir_absiz", "extends": "tir", "remove": ["abs"]})");
    const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData(), data.Root()});
    const double with = Jackknife(library, "tir"), without = Jackknife(library, "tir_absiz");
    std::printf("  makaslama açısı: ABS ile %.1f°, ABS'siz %.1f°\n", with, without);
    CHECK(with < 10);
    CHECK(without > 2 * with);
}

TEST_CASE("römork bırakılır, ayakları üstünde durur ve yeniden takılır") {
    Rig rig(Library(), "tir", {{0, 0, 0}, 0, 0, true}, "tir_yuklu");
    CHECK_FALSE(rig.driver.UncoupleTrailer().accepted);  // ayaklar toplanmış
    rig.driver.SetDrive(0, 0, 1);
    CHECK(rig.driver.SetTrailerLegs(true).accepted);
    rig.Run(21);
    CHECK(rig.car.Packet().Value("trailer_legs") == 1);
    CHECK(rig.driver.UncoupleTrailer().accepted);
    rig.Run(5);
    const Vec3 left = Trailer(rig.car.Packet()).position;
    CHECK(std::abs(Trailer(rig.car.Packet()).PitchDeg()) < 0.5);
    CHECK_FALSE(rig.driver.SetTrailerLegs(false).accepted);

    rig.driver.SetDrive(0, 0.3, 0);
    CHECK_FALSE(rig.driver.UncoupleTrailer().accepted == false);  // zaten ayrık: yapılacak iş yok
    rig.Run(6);
    CHECK(rig.Traveled({0, 0, 0}) > 3);
    CHECK(Norm(Trailer(rig.car.Packet()).position - left) < 0.02);  // yaylı frenle yerinde kalır
    CHECK_FALSE(rig.driver.CoupleTrailer().accepted);

    // Geri yanaşma: king pime kadar.
    rig.driver.SetDrive(0, 0, 1);
    rig.Run(4);
    REQUIRE(rig.driver.SetGear("R").accepted);
    for (int i = 0; i < 90 * 120; ++i) {
        const State& lead = rig.car.GetState();
        const double gap = PointOn(lead, {-3.1, 0, 0}).x - left.x;
        const double wanted = std::clamp(0.3 * (gap - 0.05), 0.0, 0.7);
        rig.driver.SetDrive(0, gap > 0.1 ? std::clamp(0.12 + 0.5 * (wanted - rig.Speed()), 0.0, 0.5) : 0, gap > 0.1 ? 0 : 1);
        rig.world.Step();
        if (gap < 0.12 && rig.Speed() < 0.01) break;
    }
    rig.driver.SetDrive(0, 0, 1);
    rig.Run(1);
    CHECK(rig.driver.CoupleTrailer().accepted);
    rig.Run(2);
    CHECK(rig.driver.SetTrailerLegs(false).accepted);
    rig.Run(21);
    CHECK(Norm(PointOn(rig.car.GetState(), {-3.1, 0, 1.15}) - PointOn(Trailer(rig.car.Packet()), {0, 0, 1.15})) < 0.002);
    REQUIRE(rig.driver.SetGear("D").accepted);
    rig.driver.SetDrive(0, 0.5, 0);
    rig.Run(10);
    CHECK(Norm(Trailer(rig.car.Packet()).velocity) == Approx(rig.Speed()).epsilon(0.02));
    CHECK(rig.Speed() > 3);
}

TEST_CASE("römork freni tek başına çalışır, retarder hızı frensiz düşürür") {
    Rig rig(Library(), "tir", {{0, 0, 0}, 0, 20, true}, "tir_yuklu"), braked(Library(), "tir", {{0, 0, 0}, 0, 20, true}, "tir_yuklu"),
        slowed(Library(), "tir", {{0, 0, 0}, 0, 20, true}, "tir_yuklu");
    CHECK(braked.driver.SetTrailerBrake(0.5).accepted);
    CHECK(slowed.driver.SetRetarder(5).accepted);
    CHECK_FALSE(slowed.driver.SetRetarder(6).accepted);
    for (Rig* r : {&rig, &braked, &slowed}) r->Run(4);
    CHECK(braked.Speed() < rig.Speed() - 4);
    CHECK(slowed.Speed() < rig.Speed() - 1);
    CHECK(slowed.car.Packet().Value("brake_pressure") == 0);
    CHECK(braked.car.Packet().Value("hitch_pull") > 15000);  // römork geride kalır, çekiciyi geri çeker
}

TEST_CASE("hız sınırlayıcı 90 km/sa'te gazı keser; TIR hızlanır ve vites büyütür") {
    Rig rig(Library(), "tir", {{0, 0, 0}, 0, 0, true}, "tir_yuklu");
    rig.driver.SetDrive(0, 1, 0);
    double to_80 = 0;
    for (double t = World::kStep; t < 150; t += World::kStep) {
        rig.world.Step();
        if (to_80 == 0 && rig.Speed() >= 80 / 3.6) to_80 = t;
    }
    std::printf("  yüklü TIR 0-80 km/sa %.0f s, son hız %.1f km/sa, vites %.0f, %.0f devir/dk\n", to_80, rig.Speed() * 3.6,
                rig.car.Packet().Value("engaged_gear"), rig.car.Packet().Value("engine_rpm"));
    CHECK(to_80 > 35);
    CHECK(to_80 < 90);
    CHECK(rig.Speed() <= 25.05);
    CHECK(rig.Speed() > 23.5);
    CHECK(rig.car.Packet().Value("engaged_gear") >= 11);
}

TEST_CASE("havası biten araç kendini frenler") {
    TempData data;
    data.Write("entities/kacak.json", R"({"id": "kacak", "extends": "otobus",
        "air_brake": {"charge_kpa_s": 0.1, "full_use_kpa": 300}})");
    const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData(), data.Root()});
    Rig rig(library, "kacak", {{0, 0, 0}, 0, 20, true});
    for (int i = 0; i < 3; ++i) {
        rig.driver.SetDrive(0, 0, 1);
        rig.Run(0.8);
        rig.driver.SetDrive(0, 0, 0);
        rig.Run(1);
    }
    CHECK(rig.car.Packet().Value("warning_air_pressure") == 1);
    rig.driver.SetDrive(0, 1, 0);
    rig.Run(12);
    CHECK(rig.Speed() < 0.5);
}

// Ölçüler: Mercedes-Benz Citaro veri sayfası, dönüş dairesi 22.970 mm.
TEST_CASE("otobüsün dönüş dairesi veri sayfasına uyar") {
    Rig rig(Library(), "otobus", {{0, 0, 0}, 0, 1.5, true});
    for (int i = 0; i < 40 * 120; ++i) {
        rig.driver.SetDrive(1, std::clamp(0.1 + 0.4 * (1.5 - rig.Speed()), 0.0, 1.0), rig.Speed() > 1.8 ? 0.1 : 0);
        rig.world.Step();
    }
    const State& s = rig.car.GetState();
    const double diameter = 2 * FlatDistance(PointOn(s, {2.805, 1.275, 0}), TurnCenter(s));
    std::printf("  otobüs dönüş dairesi %.2f m (veri sayfası 22,97)\n", diameter);
    CHECK(diameter == Approx(22.97).epsilon(0.02));
}

TEST_CASE("otobüs yalnızca dururken kapı açar, kapı açıkken yürümez") {
    Rig rig(Library(), "otobus", {{0, 0, 0}, 0, 5, true});
    CHECK_FALSE(rig.driver.SetDoor("orta", true).accepted);
    rig.driver.SetDrive(0, 0, 1);
    rig.Run(4);
    CHECK(rig.driver.SetDoor("orta", true).accepted);
    rig.Run(1);
    CHECK(rig.car.Packet().Value("door.orta") == Approx(0.5).epsilon(0.05));
    rig.Run(2);
    CHECK(rig.car.Packet().Value("door_open") == 1);
    const Vec3 stop = rig.car.GetState().position;
    rig.driver.SetDrive(0, 1, 0.15);
    rig.Run(3);
    CHECK(rig.Traveled(stop) < 0.05);
    CHECK(rig.driver.SetDoor("orta", false).accepted);
    rig.Run(2.1);
    rig.driver.SetDrive(0, 1, 0);
    rig.Run(5);
    CHECK(rig.Traveled(stop) > 5);
}

TEST_CASE("otobüsün yolcu yükü hızlanmayı yavaşlatır, havalı süspansiyon çökmeyi geri alır") {
    const auto to_50 = [](const char* fit) {
        Rig rig(Library(), "otobus", {}, fit);
        rig.driver.StartEngine();
        rig.driver.SetDrive(0, 0, 1);
        rig.Run(1);
        rig.driver.SetParkingBrake(false);
        rig.driver.SetGear("D");
        rig.driver.SetDrive(0, 1, 0);
        for (double t = World::kStep; t < 60; t += World::kStep) {
            rig.world.Step();
            if (rig.Speed() >= 50 / 3.6) return t;
        }
        return 1e9;
    };
    const double empty = to_50(""), full = to_50("otobus_dolu");
    std::printf("  otobüs 0-50 km/sa: boş %.1f s, dolu %.1f s\n", empty, full);
    CHECK(empty > 6);
    CHECK(full < 25);
    CHECK(full > 1.2 * empty);

    Rig rig(Library(), "otobus", {{0, 0, 0}, 0, 0, false});
    rig.Run(2);
    const double height = rig.car.GetState().position.z;
    REQUIRE(rig.car.Attach("ayakta", "ayakta_yolcu_75").accepted);
    rig.Run(1.5);
    const double sunk = rig.car.GetState().position.z;
    rig.Run(25);
    CHECK(sunk < height - 0.03);
    CHECK(rig.car.GetState().position.z == Approx(height).epsilon(0.01).scale(1));
}

TEST_CASE("ağır araçlar yokuşta park eder ve kaymaz") {
    for (const auto& [type, fit] : {std::pair{"tir", "tir_yuklu"}, {"otobus", "otobus_dolu"}}) {
        Rig rig(Library(), type, {}, fit);
        rig.world.SetTerrain(std::make_shared<PlaneTerrain>(0.12, 0));
        rig.car.Reset({}, rig.world.GetEnvironment());
        rig.Run(20);
        const Vec3 start = rig.car.GetState().position;
        rig.Run(60);
        CHECK(rig.Traveled(start) < 0.002);
    }
}

TEST_CASE("500 TIR gerçek zamandan hızlı çalışır") {
    World world(Library());
    for (int i = 0; i < 500; ++i) DriverApi(world.Get(world.Spawn("tir", "tir_yuklu", {{0, 5.0 * i, 0}, 0, 20, true}))).SetDrive(0.02, 0.6, 0);
    const auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < 120; ++i) world.Step();
    const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    std::printf("  500 TIR'ın 1 saniyesi: %.3f s (tek iş parçacığı)\n", seconds);
    CHECK(seconds < 1);
}
