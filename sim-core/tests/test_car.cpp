#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <chrono>
#include <cstdio>
#include <random>

#include "car_maneuvers.h"
#include "support.h"

using namespace test;
using doctest::Approx;

namespace {

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData()});
    return library;
}

void Compare(const char* name, double model, double measured, const char* unit) {
    std::printf("  %-22s model %7.2f   ölçüm %7.2f %-4s %+5.1f%%\n", name, model, measured, unit, 100 * (model / measured - 1));
}

}  // namespace

// Ölçümler: Edmunds, 2006 BMW 330i (Design.md 2.3). Tolerans Design.md 13.11: ±%10.
TEST_CASE("BMW 330i yol denemesi") {
    Rig straight(Library(), "otomobil");
    const Acceleration a = MeasureAcceleration(straight);
    Rig braking(Library(), "otomobil", {{0, 0, 0}, 0, 30, true});
    const double stop = MeasureBraking(braking, 60 * kMph);
    const Skidpad pad = MeasureSkidpad(Library(), "otomobil", 100 * kFoot);

    Compare("0-60 mph", a.to_60mph, 6.7, "s");
    Compare("çeyrek mil", a.quarter_mile, 14.7, "s");
    Compare("çeyrek mil hızı", a.quarter_mile_speed / kMph, 96, "mph");
    Compare("60-0 mph fren", stop, 34.1, "m");
    Compare("daire denemesi", pad.lateral_g, 0.92, "g");
    Compare("0,6 g'de yatış", pad.roll_at_06, 2.0, "°");

    CHECK(a.to_60mph == Approx(6.7).epsilon(0.10));
    CHECK(a.quarter_mile == Approx(14.7).epsilon(0.10));
    CHECK(a.quarter_mile_speed / kMph == Approx(96).epsilon(0.10));
    CHECK(stop == Approx(34.1).epsilon(0.10));
    CHECK(pad.lateral_g == Approx(0.92).epsilon(0.10));
    CHECK(pad.roll_at_06 == Approx(2.0).epsilon(0.15));
}

TEST_CASE("72 km/sa'te küçük direksiyonda dönüş hızı tek izli araç kuramına uyar") {
    Rig rig(Library(), "otomobil", {{0, 0, 0}, 0, 20, true});
    const double angle = DegToRad(0.5);
    for (int i = 0; i < 6 * 120; ++i) {
        rig.driver.SetDrive(angle / DegToRad(35), 0.1 + 0.5 * (20 - rig.Speed()), 0);
        rig.world.Step();
    }
    // Yanal sertlik yükle orantılı ve iki aksta aynı lastik var: araç nötrdür, r = V·δ/L.
    const double expected = RadToDeg(rig.Speed() * angle / 2.76);
    CHECK(rig.car.Packet().Value("yaw_rate") == Approx(expected).epsilon(0.03));
}

TEST_CASE("%18 yokuşta park eden araç 60 saniyede kaymaz") {
    Rig rig(Library(), "otomobil", {});
    rig.world.SetTerrain(std::make_shared<PlaneTerrain>(0.18, 0));
    rig.car.Reset({}, rig.world.GetEnvironment());
    rig.Run(5);  // süspansiyon otursun
    const Vec3 start = rig.car.GetState().position;
    rig.Run(60);
    CHECK(rig.Traveled(start) < 0.001);
}

TEST_CASE("duran araç titremez, D'de fren bırakılınca yürür") {
    Rig rig(Library(), "otomobil");
    rig.driver.SetDrive(0, 0, 1);
    rig.Run(3);
    const Vec3 start = rig.car.GetState().position;
    rig.Run(10);
    CHECK(rig.Traveled(start) < 0.001);
    CHECK(rig.car.Packet().Value("engine_rpm") == Approx(700).epsilon(0.15));

    rig.driver.SetDrive(0, 0, 0);
    rig.Run(8);
    CHECK(rig.Speed() > 0.5);
    CHECK(rig.Speed() < 5);
}

TEST_CASE("sürücü kumandalarının kabul koşulları") {
    Rig rig(Library(), "otomobil", {});  // P'de, motor kapalı
    CHECK(rig.driver.SetGear("D"));
    CHECK_FALSE(rig.driver.StartEngine());
    CHECK(rig.driver.SetGear("N"));
    CHECK(rig.driver.StartEngine());
    CHECK(rig.driver.StartEngine());  // aynı komut zararsızdır
    CHECK(rig.driver.SetParkingBrake(false));
    CHECK(rig.driver.SetGear("D"));
    rig.driver.SetDrive(0, 0.5, 0);
    rig.Run(3);
    CHECK(rig.Speed() > 3);
    CHECK(rig.driver.SetGear("R").reason == "R yalnızca araç dururken seçilir");
    CHECK_FALSE(rig.driver.SetGear("P"));
    CHECK_FALSE(rig.driver.SetGear("5"));

    rig.driver.SetDrive(0, 0, 1);
    rig.Run(4);
    CHECK(rig.driver.SetGear("R"));
    rig.driver.SetDrive(0, 0.3, 0);
    rig.Run(3);
    CHECK(rig.car.Packet().Value("speed") < -1);
}

TEST_CASE("direksiyon sağa artıdır") {
    Rig rig(Library(), "otomobil", {{0, 0, 0}, 0, 10, true});
    rig.driver.SetDrive(0.3, 0.1, 0);
    rig.Run(2);
    const StatePacket packet = rig.car.Packet();
    CHECK(rig.car.GetState().position.y < -0.5);  // kuzeye giden araç doğuya (−y) kayar
    CHECK(packet.Value("heading") > 5);
    CHECK(packet.Value("heading") < 180);
    CHECK(packet.Value("lateral_g") > 0);
    CHECK(packet.Value("roll") < 0);  // gövde virajın dışına, sola yatar
    CHECK(packet.Value("wheel.on_sag.steer") > packet.Value("wheel.on_sol.steer"));  // içteki daha çok döner
}

TEST_CASE("fren ve viraj aynı tutunmayı paylaşır") {
    const auto turned = [](double brake) {
        Rig rig(Library(), "otomobil", {{0, 0, 0}, 0, 25, true});
        rig.driver.SetDrive(0.2, 0, brake);
        double impulse = 0;  // hıza dik ivmenin toplamı
        for (int i = 0; i < 120; ++i) {
            rig.world.Step();
            impulse += std::abs(rig.car.GetState().acceleration.y) * World::kStep;
        }
        return impulse;
    };
    CHECK(turned(1.0) < 0.9 * turned(0.0));
}

TEST_CASE("ABS'siz araç tekerleği kilitler ve daha uzun durur") {
    TempData data;
    data.Write("entities/abs_yok.json", R"({"id": "abs_yok", "extends": "otomobil", "remove": ["abs"]})");
    const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData(), data.Root()});
    Rig with(library, "otomobil", {{0, 0, 0}, 0, 30, true}), without(library, "abs_yok", {{0, 0, 0}, 0, 30, true});
    CHECK(MeasureBraking(without, 60 * kMph) > 1.05 * MeasureBraking(with, 60 * kMph));

    Rig locked(library, "abs_yok", {{0, 0, 0}, 0, 30, true});
    locked.driver.SetDrive(0, 0, 1);
    locked.Run(1);
    CHECK(locked.car.Packet().Value("wheel.on_sol.slip") == Approx(-1).epsilon(0.02));
    // Kilitli tekerlek yere göre aracın hızıyla kayar, yuvarlanan tekerlek kaymaz.
    CHECK(locked.car.Packet().Value("wheel.on_sol.slide") == Approx(locked.car.Packet().Value("speed")).epsilon(0.02));
    CHECK(locked.car.Packet().Value("speed") > 10);
    Rig rolling(library, "otomobil", {{0, 0, 0}, 0, 30, true});
    rolling.Run(1);
    CHECK(rolling.car.Packet().Value("wheel.on_sol.slide") < 0.3);
}

TEST_CASE("taksi yalnızca veriyle gelir; yük hızlanmayı yavaşlatır") {
    Rig empty(Library(), "taksi"), full(Library(), "taksi", {{0, 0, 0}, 0, 0, true}, "taksi_bagajli");
    for (const char* seat : {"on_yolcu", "arka_sol", "arka_sag"}) CHECK(full.car.Seat(seat, 80));
    CHECK(empty.car.ExtraMass() == Approx(103));
    CHECK(full.car.ExtraMass() == Approx(103 + 240 + 60));
    const Acceleration a = MeasureAcceleration(empty), b = MeasureAcceleration(full);
    CHECK(b.to_60mph > 1.08 * a.to_60mph);

    // Yüklü taksi yerinde çöker: arka daha çok.
    Rig parked(Library(), "taksi", {}, "taksi_bagajli");
    for (const char* seat : {"on_yolcu", "arka_sol", "arka_sag"}) CHECK(parked.car.Seat(seat, 80));
    parked.Run(3);
    const StatePacket packet = parked.car.Packet();
    CHECK(packet.Value("wheel.arka_sol.travel") > packet.Value("wheel.on_sol.travel"));
    double load = 0;
    for (const char* w : {"on_sol", "on_sag", "arka_sol", "arka_sag"}) load += packet.Value(std::string("wheel.") + w + ".load");
    CHECK(load == Approx((1565 + 403) * kGravity).epsilon(0.001));
}

TEST_CASE("giderken tabela sökülünce hareket sıçramaz") {
    Rig rig(Library(), "taksi", {{0, 0, 0}, 0, 30, true});
    rig.Run(2);
    const State before = rig.car.GetState();
    CHECK(rig.car.Detach("tavan"));
    CHECK(Norm(rig.car.GetState().position - before.position) == 0);
    rig.world.Step();
    const State after = rig.car.GetState();
    CHECK(Norm(after.position - before.position) == Approx(30 * World::kStep).epsilon(0.05));
    CHECK(Norm(after.velocity - before.velocity) < 0.05);
    rig.Run(2);
    CHECK(rig.car.GetState().on_ground);
}

TEST_CASE("aynı komutlar aynı sonucu verir") {
    const auto run = [] {
        Rig rig(Library(), "taksi");
        std::mt19937 random(7);
        std::uniform_real_distribution<double> unit(0, 1);
        for (int i = 0; i < 40; ++i) {
            rig.driver.SetDrive(2 * unit(random) - 1, unit(random), unit(random) > 0.7 ? unit(random) : 0);
            rig.Run(0.5);
        }
        return rig.car.GetState();
    };
    const State a = run(), b = run();
    CHECK(a.position.x == b.position.x);
    CHECK(a.position.y == b.position.y);
    CHECK(a.angular_velocity.z == b.angular_velocity.z);
}

TEST_CASE("rastgele sert kumandada araç kararlı ve yerde kalır") {
    std::mt19937 random(11);
    std::uniform_real_distribution<double> unit(-1, 1);
    for (int trial = 0; trial < 20; ++trial) {
        Rig rig(Library(), "taksi", {{0, 0, 0}, 0, 20, true}, "taksi_bagajli");
        for (int i = 0; i < 60; ++i) {
            rig.driver.SetDrive(unit(random), unit(random), std::max(0.0, unit(random)));
            rig.Run(0.5);
            const State& s = rig.car.GetState();
            REQUIRE(std::isfinite(s.position.x));
            REQUIRE(Norm(s.velocity) < 75);
            REQUIRE(std::abs(s.RollDeg()) < 15);
            REQUIRE(std::abs(s.position.z) < 0.5);
        }
    }
}

TEST_CASE("adım küçülünce sonuç değişmez") {
    const auto time_to_60 = [](int divide) {
        Rig rig(Library(), "otomobil");
        double t = 0;
        rig.driver.SetDrive(0, 1, 0);
        while (rig.Speed() < 60 * kMph && t < 20) {
            rig.car.Step(rig.world.GetEnvironment(), World::kStep / divide);
            t += World::kStep / divide;
        }
        return t;
    };
    CHECK(time_to_60(1) == Approx(time_to_60(16)).epsilon(0.01));  // 240 Hz ve 1920 Hz
}

TEST_CASE("500 otomobil tek tanımı paylaşır ve gerçek zamandan hızlı çalışır") {
    World world(Library());
    std::vector<EntityId> ids;
    for (int i = 0; i < 500; ++i) ids.push_back(world.Spawn("otomobil", "", {{0, 5.0 * i, 0}, 0, 20, true}));
    for (EntityId id : ids) {
        CHECK_MESSAGE(&world.Get(id).GetDefinition() == &world.Get(ids[0]).GetDefinition(), "tanım kopyalanmış");
        DriverApi(world.Get(id)).SetDrive(0.05, 0.4, 0);
    }
    const auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < 120; ++i) world.Step();
    const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    std::printf("  500 otomobilin 1 saniyesi: %.3f s (tek iş parçacığı)\n", seconds);
    CHECK(seconds < 1);
}

TEST_CASE("Kaya aracı durdurur: içinden geçilmez, araç devrilmez ve savrulmaz") {
    for (const char* type : {"otomobil", "pikap", "otobus", "m1025", "m60t", "btr80", "tir"})
        for (const double side : {0.0, 0.7}) {
            CAPTURE(type);
            CAPTURE(side);
            Rig rig(Library(), type, {{0, 0, 0}, 0, 12, true});
            const Vec3 rock{40, side, -0.4};
            const auto solids = Boulders(2, {rock});
            rig.world.SetObstacles(solids);
            double fastest = 0, tilt = 0, nearest = 1e9;
            for (int i = 0; i < 12 * 120; ++i) {
                rig.driver.SetDrive(0, 0.4, 0);
                rig.world.Step();
                const State& s = rig.car.GetState();
                fastest = std::max(fastest, Norm(s.velocity));
                tilt = std::max(tilt, 1 - (s.orientation.ToMatrix() * Vec3{0, 0, 1}).z);
                nearest = std::min(nearest, std::hypot(s.position.x - rock.x, s.position.y - rock.y));
            }
            MESSAGE(std::string(type), " yandan ", side, ": en yakın ", nearest, " m, son hız ", rig.Speed(), " m/s, yer ", rig.car.GetState().position.x, " ", rig.car.GetState().position.y, ", yatma ", tilt);
            CHECK(nearest > 1.7);  // ön aksın ortası kayanın içine girmez
            CHECK(fastest < 25);
            CHECK(tilt < 0.15);
            CHECK(std::isfinite(rig.car.GetState().position.z));
        }
}

TEST_CASE("Kayanın köşesine sürten araç yoluna devam eder, alçak taş aracı durdurmaz") {
    Rig grazing(Library(), "pikap", {{0, 0, 0}, 0, 10, true});
    grazing.world.SetObstacles(Boulders(1.5, {{30, 2.2, -0.2}}));
    Rig over(Library(), "pikap", {{0, 0, 0}, 0, 10, true});
    over.world.SetObstacles(Boulders(0.22, {{20, 0.4, 0}, {25, -0.9, 0}}));
    for (int i = 0; i < 8 * 120; ++i)
        for (Rig* rig : {&grazing, &over}) {
            rig->driver.SetDrive(0, 0.3, 0);
            rig->world.Step();
        }
    MESSAGE("sürtünen ", grazing.car.GetState().position.x, " ", grazing.car.GetState().position.y, "; taştan geçen ", over.car.GetState().position.x);
    CHECK(grazing.car.GetState().position.x > 45);
    CHECK(std::abs(grazing.car.GetState().position.y) > 0.05);
    CHECK(over.car.GetState().position.x > 60);
}
