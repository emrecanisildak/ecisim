#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <chrono>
#include <cstdio>
#include <vector>

#include "aircraft_maneuvers.h"
#include "motion/jet_engine.h"
#include "motion/jsbsim_aircraft.h"
#include "simcore/grid.h"
#include "support.h"

using namespace test;
using doctest::Approx;

namespace {

constexpr double kSlug = 14.593902937206;           // kg
constexpr double kSlugFoot2 = 1.3558179483314;      // kg·m²
constexpr double kNasaFuel = 2128.588 / 3160;       // NASA TP-1538 kütlesini veren doluluk

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData()});
    return library;
}

// Gerçek verinin üstüne testin kendi türleri.
std::shared_ptr<const EntityLibrary> Library(const TempData& extra) {
    return std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData(), extra.Root()});
}

StartState InAir(double speed, double altitude, double fuel = kNasaFuel) { return {{0, 0, altitude}, 0, speed, true, fuel}; }

struct Peak {
    double load_factor = -1e9, lowest_load_factor = 1e9, alpha = -1e9, beta = 0, roll_rate = 0;
};

Peak Hold(FlightRig& rig, double pitch, double roll, double yaw, double seconds) {
    Peak peak;
    rig.pilot.SetStick(pitch, roll, yaw);
    for (int i = 0; i < static_cast<int>(seconds * 120); ++i) {
        rig.world.Step();
        const StatePacket now = rig.aircraft.Packet();
        peak.load_factor = std::max(peak.load_factor, now.Value("load_factor"));
        peak.lowest_load_factor = std::min(peak.lowest_load_factor, now.Value("load_factor"));
        peak.alpha = std::max(peak.alpha, now.Value("alpha"));
        peak.beta = std::max(peak.beta, std::abs(now.Value("beta")));
        peak.roll_rate = std::max(peak.roll_rate, std::abs(now.Value("roll_rate")));
    }
    return peak;
}

}  // namespace

TEST_CASE("standart atmosfer yayımlanmış değerleri verir") {
    // ISO 2533 / US Standard Atmosphere 1976, geometrik yükseklik
    CHECK(StandardAir(0).density == 1.225);
    CHECK(StandardAir(5000).temperature == Approx(255.676).epsilon(1e-5));
    CHECK(StandardAir(5000).density == Approx(0.73643).epsilon(1e-4));
    CHECK(StandardAir(15000).pressure == Approx(12111.8).epsilon(1e-4));
    CHECK(StandardAir(15000).density == Approx(0.19476).epsilon(1e-4));
    Environment hot;
    hot.air_density = 1.1;
    CHECK(hot.AirAt(0).density == Approx(1.1));
}

TEST_CASE("ızgara tablo köşede tam değeri, arada doğrusal değeri, dışarıda ucu verir") {
    const Grid grid(Json::parse(R"({"inputs": ["a", "b"], "points": [[0, 1, 3], [10, 20]], "values": [[0, 1], [2, 3], [6, 9]]})"));
    CHECK(grid.At(1, 20) == 3);
    CHECK(grid.At(2, 15) == Approx(5));  // (2+3)/2 = 2,5 ile (6+9)/2 = 7,5'in ortası
    CHECK(grid.At(-5, 10) == 0);
    CHECK(grid.At(99, 99) == 9);
}

TEST_CASE("F-16 kütlesi, ağırlık merkezi ve ataleti NASA TP-1538 ile aynıdır") {
    FlightRig rig(Library(), "f16", {{0, 0, 0}, 0, 0, false, kNasaFuel});
    CHECK(rig.Value("mass") == Approx(9298.59).epsilon(0.001));
    CHECK(std::abs(rig.Value("cg_x")) < 0.001 * 3.45);  // rapordaki yer: veterin %35'i
    CHECK(std::abs(rig.Value("cg_y")) < 1e-9);
    CHECK(rig.Value("inertia_x") == Approx(12875).epsilon(0.001));
    CHECK(rig.Value("inertia_y") == Approx(75674).epsilon(0.001));
    CHECK(rig.Value("inertia_z") == Approx(85552).epsilon(0.001));
    // Rapordaki Ixz z aşağı eksendedir; z yukarı eksende işareti döner.
    CHECK(rig.Value("inertia_xz") == Approx(-1331).epsilon(0.001));
}

// Aynı NASA verisini kullanan bağımsız benzetim: R. S. Russell, "Non-linear F-16 Simulation using Simulink and
// Matlab", Minnesota Üniversitesi, 2003, yüksek ayrıntılı model, 15.000 ft ve 500 ft/s, ağırlık merkezi 0,30c.
// Denge değerleri Şekil 5'in vektör çizgilerinden, türevler basılı sayfa 22'deki A matrisinden okundu.
TEST_CASE("düz uçuş dengesi ve boyuna türevler yayımlanmış F-16 benzetimiyle uyuşur") {
    const auto definition = Library()->Entity("f16");
    const std::vector<std::string> surfaces = {"stabilator", "aileron", "rudder", "leading_edge_flap", "speedbrake"};
    const JsbsimFile file(*definition);
    JsbsimAircraft body(file, surfaces, 3);

    const double cg = 0.05 * 11.32 * kFoot, speed = 500 * kFoot, altitude = 15000 * kFoot;
    MassProperties mass{636.94 * kSlug, {cg, 0, 0}, Mat3::Diagonal(9496 * kSlugFoot2, 55814 * kSlugFoot2, 63100 * kSlugFoot2)};
    mass.inertia.m[0][2] = mass.inertia.m[2][0] = 982 * kSlugFoot2;
    const Environment environment;
    const AirSample air = environment.AirAt(altitude);
    const double q = 0.5 * air.density * speed * speed;
    body.SetEnvironment(environment, altitude);
    body.SetMass(mass);
    body.SetGear(0);

    struct Rates {
        double forward, up, pitch;
    };
    const auto at = [&](double alpha, double flap, double stabilator, double thrust, double pitch_rate) {
        body.SetSurface(0, stabilator);
        body.SetSurface(3, flap);
        body.SetLoads({thrust, 0, 0}, {0, 0, 0});
        Mat3 attitude;
        attitude.m = {{{std::cos(alpha), 0, -std::sin(alpha)}, {0, 1, 0}, {std::sin(alpha), 0, std::cos(alpha)}}};
        const Vec3 rate{0, -pitch_rate, 0};
        body.Place({0, 0, altitude}, Quat::FromMatrix(attitude), Vec3{speed, 0, 0} - attitude * Cross(rate, mass.cg), rate);
        const Vec3 felt = attitude * body.FeltAcceleration();
        return Rates{felt.x, felt.z - kGravity, -body.AngularAcceleration().y};
    };
    const auto flap_for = [&](double alpha) { return 1.38 * RadToDeg(alpha) - 9.05 * q / air.pressure + 1.45; };

    double x[3] = {DegToRad(4), -2, 9000};
    for (int iteration = 0; iteration < 10; ++iteration) {
        const Rates f = at(x[0], flap_for(x[0]), x[1], x[2], 0);
        const double step[3] = {1e-4, 1e-2, 10};
        Mat3 slope;
        for (int j = 0; j < 3; ++j) {
            double y[3] = {x[0], x[1], x[2]};
            y[j] += step[j];
            const Rates g = at(y[0], flap_for(y[0]), y[1], y[2], 0);
            slope.m[0][j] = (g.forward - f.forward) / step[j];
            slope.m[1][j] = (g.up - f.up) / step[j];
            slope.m[2][j] = (g.pitch - f.pitch) / step[j];
        }
        const Vec3 d = slope.Inverted() * Vec3{f.forward, f.up, f.pitch};
        x[0] -= d.x;
        x[1] -= d.y;
        x[2] -= d.z;
    }
    const double flap = flap_for(x[0]);
    const auto change = [&](double da, double de, double dq) {
        const Rates a = at(x[0] + da, flap, x[1] + de, x[2], dq), b = at(x[0] - da, flap, x[1] - de, x[2], -dq);
        const double size = 2 * (da + de + dq);
        return Rates{(a.forward - b.forward) / size, (a.up - b.up) / size, (a.pitch - b.pitch) / size};
    };
    const Rates by_alpha = change(0.002, 0, 0), by_stabilator = change(0, 0.1, 0), by_rate = change(0, 0, 0.01);

    const auto compare = [](const char* name, double model, double reference) {
        std::printf("  %-28s model %10.4f   Russell %10.4f  %+5.1f%%\n", name, model, reference, 100 * (model / reference - 1));
    };
    compare("denge itkisi (lb)", x[2] / kPoundForce, 2109.41);
    compare("denge kuyruk açısı (°)", x[1], -2.242);
    compare("yunuslama / hücum açısı", by_alpha.pitch, -0.5757);
    compare("yunuslama / yunuslama hızı", by_rate.pitch, -0.8741);
    compare("yunuslama / kuyruk (1/°)", by_stabilator.pitch, -0.1188);
    compare("hücum açısı sönümü", -by_alpha.up / speed, -0.6761);
    CHECK(x[2] / kPoundForce == Approx(2109.41).epsilon(0.05));
    CHECK(x[1] == Approx(-2.242).epsilon(0.05));
    CHECK(by_alpha.pitch == Approx(-0.5757).epsilon(0.05));
    CHECK(by_rate.pitch == Approx(-0.8741).epsilon(0.05));
    CHECK(by_stabilator.pitch == Approx(-0.1188).epsilon(0.05));
    CHECK(-by_alpha.up / speed == Approx(-0.6761).epsilon(0.05));
}

TEST_CASE("JSBSim'e verilen konum, duruş ve hız aynı okunur") {
    const JsbsimFile file(*Library()->Entity("f16"));
    JsbsimAircraft body(file, {"stabilator", "aileron", "rudder", "leading_edge_flap", "speedbrake"}, 3);
    const Environment environment;
    body.SetEnvironment(environment, 1000);
    body.SetMass({9000, {0.1, 0.02, -0.05}, Mat3::Diagonal(13000, 75000, 85000)});
    body.SetGear(0);
    body.SetLoads({}, {});
    // Yön 60°, sağa 20° yatık ve burnu yukarıda.
    Quat orientation = OrientationFrom(60, {0, 0, 1});
    orientation.Integrate({0, -DegToRad(10), 0}, 1);
    orientation.Integrate({DegToRad(20), 0, 0}, 1);
    body.Place({500, -300, 1000}, orientation, {40, -90, 3}, {0.1, -0.05, 0.02});
    State state;
    state.orientation = body.Orientation();
    CHECK(state.HeadingDeg() == Approx(60));
    CHECK(state.PitchDeg() == Approx(10));
    CHECK(state.RollDeg() == Approx(20));
    CHECK(Norm(body.Position() - Vec3{500, -300, 1000}) < 0.01);
    CHECK(Norm(body.Velocity() - Vec3{40, -90, 3}) < 0.01);
    CHECK(Norm(body.BodyRates() - Vec3{0.1, -0.05, 0.02}) < 1e-4);
}

TEST_CASE("motor tepkisi NASA TP-1538 kuralına uyar") {
    const JetEngineModel model(Library()->Entity("f16")->Part("jet_engine", "f16_motor"));
    CHECK(model.Thrust(50, 0, 0.2) == Approx(12680 * kPoundForce).epsilon(1e-4));
    CHECK(model.Thrust(100, 3048, 0.6) == Approx(18910 * kPoundForce).epsilon(1e-4));
    CHECK(model.Thrust(25, 0, 0.2) == Approx((635 + 12680) / 2.0 * kPoundForce).epsilon(1e-4));

    const auto run = [](JetEngine& engine, double throttle, double seconds) {
        for (int i = 0; i < static_cast<int>(seconds * 120); ++i) engine.Step(throttle, true, 1.0 / 120);
    };
    JetEngine engine(model);
    engine.Reset(true, 30);
    run(engine, 0.2, 1);  // fark 25'ten küçük: zaman sabiti 1 s
    CHECK(engine.Power() == Approx(20 + 10 * std::exp(-1.0)).epsilon(0.01));
    engine.Reset(true, 60);
    run(engine, 1, 0.2);  // art yakıcıda zaman sabiti 0,2 s
    CHECK(engine.Power() == Approx(100 - 40 * std::exp(-1.0)).epsilon(0.02));
    run(engine, 0, 20);
    CHECK(engine.Power() == Approx(0).epsilon(0.5));
    CHECK_FALSE(engine.Afterburning());

    engine.Reset(false, 0);
    CHECK(engine.Thrust(0, 0) == 0);
    engine.Start();
    run(engine, 0, 29);
    CHECK_FALSE(engine.Running());
    run(engine, 0, 2);
    CHECK(engine.Running());
    engine.Step(0, false, 1.0 / 120);
    CHECK_FALSE(engine.Running());
}

TEST_CASE("havada başlayan uçak dengededir ve lövye bırakılınca düz uçar") {
    for (const double speed : {90.0, 120.0, 150.0, 190.0}) {
        CAPTURE(speed);
        FlightRig rig(Library(), "f16", InAir(speed, 3000));
        CHECK(rig.Value("trimmed") == 1);
        CHECK(rig.Value("data_valid") == 1);
        rig.Run(30);
        CHECK(rig.Value("altitude") == Approx(3000).epsilon(0.002));
        CHECK(rig.Value("airspeed") == Approx(speed).epsilon(0.01));
        CHECK(std::abs(rig.Value("roll")) < 0.1);
    }
}

TEST_CASE("G, hücum açısı ve yatış hızı sınırları her kumandada tutulur") {
    double fastest_roll = 0, highest_g = 0;
    for (const double speed : {90.0, 120.0, 150.0, 200.0, 250.0}) {
        for (const auto& [altitude, roll] : std::vector<std::pair<double, double>>{{3000, 0}, {3000, 1}, {6000, 0}, {6000, 1}, {6000, -1}}) {
            CAPTURE(speed);
            CAPTURE(altitude);
            CAPTURE(roll);
            FlightRig rig(Library(), "f16", InAir(speed, altitude));
            rig.pilot.SetThrottle(1);
            const Peak peak = Hold(rig, 1, roll, 0, 8);
            CHECK(peak.load_factor < 9.3);
            CHECK(peak.alpha < 28.5);  // sınır 25°, aşma payı 3,5°
            CHECK(peak.beta < 12);
            highest_g = std::max(highest_g, peak.load_factor);
        }
        FlightRig rig(Library(), "f16", InAir(speed, 3000));
        const Peak peak = Hold(rig, 0, 1, 0, 3);
        CHECK(peak.roll_rate < 308 * 1.1);
        fastest_roll = std::max(fastest_roll, peak.roll_rate);
        FlightRig push(Library(), "f16", InAir(speed, 6000));
        CHECK(Hold(push, -1, 0, 0, 3).lowest_load_factor > -4.4);
    }
    std::printf("  en yüksek G %.1f, en hızlı yatış %.0f °/s\n", highest_g, fastest_roll);
    CHECK(highest_g > 8.5);
    CHECK(fastest_roll > 280);
}

TEST_CASE("lövye işaretleri: çek burun yukarı, sağ sağa, sağ pedal burnu sağa") {
    FlightRig pull(Library(), "f16", InAir(150, 3000));
    Hold(pull, 0.3, 0, 0, 1);
    CHECK(pull.Value("pitch") > 5);
    CHECK(pull.Value("surface.stabilator") < 3);
    FlightRig right(Library(), "f16", InAir(150, 3000));
    Hold(right, 0, 0.3, 0, 1);
    CHECK(right.Value("roll") > 10);
    right.pilot.SetStick(0, 0, 0);
    right.Run(2);
    const double held = right.Value("roll");
    right.Run(5);
    CHECK(right.Value("roll") == Approx(held).epsilon(0.02));  // bırakılan yatış tutulur
    CHECK(right.Value("heading") > 5);
    CHECK(right.Value("heading") < 180);
    FlightRig pedal(Library(), "f16", InAir(150, 3000));
    Hold(pedal, 0, 0, 1, 0.5);
    CHECK(pedal.Value("yaw_rate") > 1);
    CHECK(pedal.Value("beta") < -1);
}

TEST_CASE("ekipmanın getirdiği G ve yatış sınırı uçağa geçer") {
    TempData extra;
    extra.Write("equipment/kisitli_yuk.json", R"({"id": "kisitli_yuk", "display_name": "x", "type": "store", "mass_kg": 100, "releasable": true,
        "limits": [{"name": "load_factor", "min": -2, "max": 5}, {"name": "roll_rate_deg_s", "max": 100}]})");
    FlightRig rig(Library(extra), "f16", InAir(230, 3000));
    CHECK(Hold(rig, 1, 0, 0, 2).load_factor > 8);

    extra.Write("fits/kisitli.json", R"({"id": "kisitli", "fit": [{"mount": "govde_alti", "equipment": "kisitli_yuk"}]})");
    FlightRig loaded(Library(extra), "f16", InAir(230, 3000), "kisitli");
    CHECK(Hold(loaded, 1, 0, 0, 2).load_factor < 5.3);
    FlightRig rolling(Library(extra), "f16", InAir(230, 3000), "kisitli");
    CHECK(Hold(rolling, 0, 1, 0, 2).roll_rate < 115);
}

TEST_CASE("kalkış, düz uçuş, dönüş ve iniş yalnızca pilot kumandalarıyla yapılır") {
    FlightRig rig(Library(), "f16", {{0, 0, 0}, 40, 0, false, 0.5});
    rig.pilot.StartEngine();
    rig.pilot.SetBrakes(1, 1);
    rig.Run(35);
    REQUIRE(rig.Value("engine_running") == 1);
    CHECK(Norm(rig.aircraft.GetState().velocity) < 0.01);
    CHECK_FALSE(rig.pilot.SetGear(false));  // yerde toplanmaz

    const Takeoff takeoff = FlyTakeoff(rig, 65, 0.5);
    std::printf("  kalkış (kuru güç): %.0f m/s'de, %.0f m\n", takeoff.liftoff_speed, takeoff.distance);
    CHECK_FALSE(takeoff.structure_contact);
    CHECK(rig.Value("heading") == Approx(40).epsilon(0.05));

    // Düz uçuş
    for (int i = 0; i < 60 * 120; ++i) rig.Fly(0, std::clamp((1000 - rig.Value("altitude")) * 0.2, -15.0, 15.0), 150);
    CHECK(rig.Value("gear_position") == 0);
    CHECK(rig.Value("altitude") == Approx(1000).epsilon(0.005));
    CHECK(rig.Value("airspeed") == Approx(150).epsilon(0.01));

    // 45° yatışla dönüş: dönüş hızı g·tanφ/V
    for (int i = 0; i < 10 * 120; ++i) rig.Fly(45, std::clamp((1000 - rig.Value("altitude")) * 0.2, -15.0, 15.0), 150);
    double turned = 0, last = rig.Value("heading"), speed = 0, tangent = 0;
    const int steps = 30 * 120;
    for (int i = 0; i < steps; ++i) {
        rig.Fly(45, std::clamp((1000 - rig.Value("altitude")) * 0.2, -15.0, 15.0), 150);
        const double heading = rig.Value("heading");
        turned += std::remainder(heading - last, 360);
        last = heading;
        speed += rig.Value("airspeed") / steps;
        tangent += std::tan(DegToRad(rig.Value("roll"))) / steps;
    }
    std::printf("  dönüş: %.2f °/s, kuram %.2f °/s\n", turned / 30, RadToDeg(kGravity * tangent / speed));
    CHECK(turned / 30 == Approx(RadToDeg(kGravity * tangent / speed)).epsilon(0.05));
    CHECK(rig.Value("altitude") == Approx(1000).epsilon(0.01));

    // Yavaşla, alçal, in, dur
    for (int i = 0; i < 60 * 120; ++i) rig.Fly(0, std::clamp((300 - rig.Value("altitude")) * 0.2, -15.0, 15.0), 80);
    const Landing landing = FlyLanding(rig, 75);
    std::printf("  iniş: %.0f m/s, alçalma %.2f m/s, durma %.0f m, en çok %.1f G\n", landing.touchdown_speed, landing.sink,
                landing.roll_distance, landing.largest_g);
    CHECK(landing.sink < 2);
    CHECK(landing.sideways < 15);
    CHECK_FALSE(landing.structure_contact);
    CHECK(rig.pilot.SetParkingBrake(true));
}

TEST_CASE("yerde duran uçak kaymaz, pedalla döner") {
    FlightRig rig(Library(), "f16");
    rig.Run(5);
    CHECK(rig.pilot.SetParkingBrake(true));
    const Vec3 start = rig.aircraft.GetState().position;
    rig.Run(60);
    CHECK(Norm(rig.aircraft.GetState().position - start) < 0.01);

    FlightRig taxi(Library(), "f16", {{0, 0, 0}, 0, 5, true, 0.5});
    taxi.pilot.SetStick(0, 0, 1);
    taxi.Run(5);
    CHECK(taxi.Value("heading") > 20);  // sağ pedal sağa
    CHECK(taxi.Value("heading") < 180);
    CHECK(std::abs(taxi.Value("roll")) < 3);
    CHECK_FALSE(taxi.pilot.SetParkingBrake(true));  // hareket ederken çekilmez
}

TEST_CASE("boş takma noktası uçuşu değiştirmez, takılan yük kütleyi ve sürüklemeyi doğru değiştirir") {
    TempData extra;
    extra.Write("entities/noktali.json", R"({"id": "noktali", "extends": "f16", "display_name": "Noktalı",
        "mounts": [{"name": "yeni", "at_m": [0, 2, -1], "max_mass_kg": 500, "accepts": ["store"]}]})");
    const auto library = Library(extra);
    FlightRig a(library, "f16", InAir(150, 3000)), b(library, "noktali", InAir(150, 3000));
    Hold(a, 0.2, 0.3, 0, 5);
    Hold(b, 0.2, 0.3, 0, 5);
    CHECK(Norm(a.aircraft.GetState().position - b.aircraft.GetState().position) == 0);

    // Sürükleme: aynı durumda iki tankın eklediği kuvvet q × CdA (Design.md 7.5: ±%1)
    FlightRig clean(library, "f16", InAir(180, 3000)), tanks(library, "f16", InAir(180, 3000), "f16_iki_tank");
    CHECK(tanks.Value("mass") - clean.Value("mass") == Approx(2 * 1270).epsilon(0.001));
    SubsystemContext context;
    const Environment environment;
    const State& state = tanks.aircraft.GetState();
    context.state = &state;
    context.environment = &environment;
    context.air_density = environment.AirAt(state.position.z).density;
    context.air_velocity = {-180, 0, 0};
    const double q = 0.5 * context.air_density * 180 * 180;
    CHECK(-tanks.aircraft.Find("kanat_ic_sol")->Contribute(context).force.x == Approx(q * 0.139).epsilon(0.01));
}

TEST_CASE("ekipmanın sürüklemesi düz uçuşta q × CdA kadar fazla itki ister") {
    // Ağırlıksız sayılacak kadar hafif ve moment üretmeyen deneme yükü: tek fark sürüklemedir.
    TempData extra;
    extra.Write("equipment/kanca.json", R"({"id": "kanca", "display_name": "x", "type": "store", "mass_kg": 0.001, "cda_m2": 0.2})");
    extra.Write("entities/kancali.json", R"({"id": "kancali", "extends": "f16", "display_name": "x",
        "mounts": [{"name": "orta", "at_m": [0, 0, 0], "max_mass_kg": 1, "accepts": ["store"]}],
        "fit": [{"mount": "orta", "equipment": "kanca"}]})");
    FlightRig clean(Library(), "f16", InAir(180, 3000)), dragged(Library(extra), "kancali", InAir(180, 3000));
    clean.Run(20);
    dragged.Run(20);
    const double q = clean.Value("dynamic_pressure");
    CHECK((dragged.Value("thrust") - clean.Value("thrust")) * std::cos(DegToRad(clean.Value("alpha"))) == Approx(q * 0.2).epsilon(0.01));
}

TEST_CASE("tek taraflı yük bırakılınca yatış 5 dereceyi geçmez ve gövde yerinden sıçramaz") {
    for (const double speed : {110.0, 150.0, 200.0}) {
        CAPTURE(speed);
        FlightRig rig(Library(), "f16", InAir(speed, 3000), "f16_iki_tank");
        rig.Run(5);
        const Vec3 before = rig.aircraft.GetState().position;
        REQUIRE(rig.pilot.ReleaseStore("kanat_ic_sol"));
        rig.world.Step();
        const Vec3 moved = rig.aircraft.GetState().position - before;
        CHECK(Norm(moved - rig.aircraft.GetState().velocity * World::kStep) < 0.005);
        CHECK(std::abs(rig.Value("cg_y")) > 0.1);
        double largest = 0;
        for (int i = 0; i < 20 * 120; ++i) {
            rig.world.Step();
            largest = std::max(largest, std::abs(rig.Value("roll")));
        }
        std::printf("  %.0f m/s: en çok %.1f° yatış\n", speed, largest);
        CHECK(largest < 5);
        CHECK(rig.pilot.EmergencyJettison() == 1);
        CHECK_FALSE(rig.pilot.ReleaseStore("kanat_ic_sag"));
    }
    FlightRig parked(Library(), "f16", {}, "f16_iki_tank");
    CHECK_FALSE(parked.pilot.ReleaseStore("kanat_ic_sol"));  // yerde bırakılmaz
}

TEST_CASE("yerden havaya, havadan yere yeniden başlatma yeni doğmuş uçakla aynıdır") {
    const StartState air = InAir(180, 3000);
    StartState ground;
    ground.engine_on = true;
    const auto fly = [](FlightRig& rig) {
        rig.pilot.SetThrottle(0.5);
        rig.pilot.SetStick(0.2, 0.1, 0);
        rig.Run(5);
        return rig.aircraft.GetState();
    };
    const auto roll = [](FlightRig& rig) {
        rig.pilot.SetStick(0, 0, 0);
        rig.pilot.SetBrakes(0, 0);
        rig.pilot.SetThrottle(0.6);
        rig.Run(5);
        return rig.aircraft.GetState();
    };
    FlightRig fresh_air(Library(), "f16", air), fresh_ground(Library(), "f16", ground), reused(Library(), "f16", ground);
    reused.Run(3);
    REQUIRE(reused.aircraft.GetState().on_ground);

    reused.aircraft.Reset(air, reused.world.GetEnvironment());
    reused.world.Step();
    CHECK_FALSE(reused.aircraft.GetState().on_ground);
    CHECK(reused.Value("wheel.ana_sol.travel") == 0);
    const State a = fly(fresh_air), b = fly(reused);
    CHECK(Norm(a.position - b.position) < 0.01);
    CHECK(Norm(a.velocity - b.velocity) < 0.01);

    reused.aircraft.Reset(ground, reused.world.GetEnvironment());
    reused.world.Step();
    CHECK(reused.aircraft.GetState().on_ground);
    const State c = roll(fresh_ground), d = roll(reused);
    CHECK(Norm(c.position - d.position) < 0.01);
    CHECK(Norm(c.velocity - d.velocity) < 0.01);
}

TEST_CASE("radar, RWR ve LWR yer tutucuları her birleşimde takılır, açılır ve uçar") {
    for (int mask = 0; mask < 8; ++mask) {
        CAPTURE(mask);
        World world(Library());
        Entity& aircraft = world.Get(world.Spawn("f16", "", {{0, 0, 0}, 0, 0, false, kNasaFuel}));
        const char* const mounts[] = {"burun", "govde_ici_1", "govde_ici_2"};
        const char* const items[] = {"radar_yer_tutucu", "rwr_yer_tutucu", "lwr_yer_tutucu"};
        const double masses[] = {150, 20, 10};
        world.Step();
        const double before = aircraft.Packet().Value("mass");
        double added = 0;
        for (int i = 0; i < 3; ++i)
            if (mask & (1 << i)) {
                REQUIRE(aircraft.Attach(mounts[i], items[i]));
                REQUIRE(aircraft.Send({std::string(mounts[i]) + ".power", 1, ""}));
                added += masses[i];
            }
        for (int i = 0; i < 240; ++i) world.Step();
        CHECK(aircraft.Packet().Value("mass") - before == Approx(added).epsilon(1e-6));
        for (int i = 0; i < 3; ++i)
            if (mask & (1 << i)) CHECK(aircraft.Find(mounts[i])->GetState() == SubsystemState::Running);
        aircraft.Reset(InAir(150, 3000), world.GetEnvironment());
        for (int i = 0; i < 120; ++i) world.Step();
        CHECK(aircraft.Packet().Value("trimmed") == 1);
        CHECK(aircraft.Packet().Value("altitude") == Approx(3000).epsilon(0.002));
    }
}

TEST_CASE("çift motorlu, klasik kumandalı ve motorsuz uçaklar yalnızca veriyle kurulur") {
    TempData extra;
    extra.Write("entities/cift_motorlu.json", R"({"id": "cift_motorlu", "extends": "f16", "display_name": "Çift motorlu deneme",
        "engines": [{"name": "ana_motor", "at_m": [-4.5, 0.6, 0]}, {"name": "sag_motor", "engine": "f16_motor", "at_m": [-4.5, -0.6, 0]}]})");
    extra.Write("entities/kararli.json", R"({"id": "kararli", "extends": "f16", "display_name": "Klasik kumandalı deneme",
        "cg_m": [0.35, 0, 0], "control_law": {"type": "direct"}})");
    extra.Write("entities/motorsuz.json", R"({"id": "motorsuz", "extends": "kararli", "display_name": "Motorsuz deneme"})");
    const auto library = Library(extra);

    FlightRig twin(library, "cift_motorlu", InAir(150, 3000));
    CHECK(twin.pilot.EngineCount() == 2);
    twin.Run(10);
    CHECK(twin.Value("altitude") == Approx(3000).epsilon(0.002));
    CHECK(twin.pilot.SetThrottle(1, 0.5));
    CHECK(twin.pilot.CutoffEngine(2));
    twin.Run(10);
    CHECK(twin.Value("engine_running_1") == 1);
    CHECK(twin.Value("engine_running_2") == 0);
    CHECK(std::abs(twin.Value("roll")) < 5);  // uçuş bilgisayarı tek motoru karşılar
    CHECK(std::abs(twin.Value("beta")) < 1);

    FlightRig classic(library, "kararli", InAir(150, 3000));
    CHECK(classic.Value("trimmed") == 1);
    classic.Run(10);
    CHECK(classic.Value("altitude") == Approx(3000).epsilon(0.01));
    Hold(classic, 0.1, 0, 0, 1);
    CHECK(classic.Value("pitch_rate") > 0.5);

    FlightRig glider(library, "motorsuz", {{0, 0, 3000}, 0, 120, false, 0.5});
    CHECK(glider.Value("trimmed") == 1);
    glider.Run(10);
    CHECK(glider.Value("vertical_speed") < -5);
    CHECK(glider.Value("airspeed") == Approx(120).epsilon(0.03));
}

TEST_CASE("bozuk uçak verisi nedenini söyleyerek reddedilir") {
    const auto message = [](const std::string& text) {
        TempData extra;
        extra.Write("entities/bozuk.json", text);
        World world(Library(extra));
        try {
            world.Spawn("bozuk", "", {});
        } catch (const std::exception& e) {
            return std::string(e.what());
        }
        return std::string();
    };
    CHECK(message(R"({"id": "bozuk", "extends": "f16", "display_name": "x", "inertia_kgm2": [1, 1, 100]})").find("inertia_kgm2") != std::string::npos);
    CHECK(message(R"({"id": "bozuk", "extends": "f16", "display_name": "x", "control_law": {"g_command": {"g": [2, 9]}}})").find("g_command.g") !=
          std::string::npos);
    CHECK(message(R"({"id": "bozuk", "extends": "f16", "display_name": "x", "surfaces": [{"name": "stabilator", "limit_deg": [25, -25]}]})")
              .find("stabilator") != std::string::npos);
}

// KAAN: yayımlanan ölçü ve itki, F-16'nın boyutsuz katsayılarıyla. Uçuş verisi olmadığı için yalnızca sınırlar ve tutarlılık denetlenir.
TEST_CASE("KAAN yalnızca veriyle kurulur: denge, G ve hücum açısı sınırı") {
    for (const double speed : {100.0, 150.0, 250.0}) {
        CAPTURE(speed);
        FlightRig rig(Library(), "kaan", InAir(speed, 3000, 0.5));
        CHECK(rig.Value("trimmed") == 1);
        CHECK(rig.Value("mass") == Approx(18000 + 100 + 4080).epsilon(0.001));
    }
    FlightRig pull(Library(), "kaan", InAir(250, 3000, 0.5));
    pull.pilot.SetThrottle(1);
    const Peak up = Hold(pull, 1, 0, 0, 5);
    CHECK(up.load_factor > 8);
    CHECK(up.load_factor < 9.5);
    FlightRig push(Library(), "kaan", InAir(250, 3000, 0.5));
    CHECK(Hold(push, -1, 0, 0, 5).lowest_load_factor > -4.5);  // sınır -3,5; F-16 modelinde de geçici aşım var
    FlightRig slow(Library(), "kaan", InAir(110, 3000, 0.5));
    CHECK(Hold(slow, 1, 0, 0, 5).alpha < 27);
    FlightRig roll(Library(), "kaan", InAir(250, 3000, 0.5));
    const Peak rolling = Hold(roll, 0, 1, 0, 2);
    CHECK(rolling.roll_rate > 180);
    CHECK(rolling.beta < 5);
}

TEST_CASE("KAAN'ın bir motoru durunca pilot başı, irtifayı ve hızı tutar") {
    // Design.md'deki iki motorlu uçak denemesinin koşulu: 10.000 ft, 250 knot, 90 saniye
    FlightRig rig(Library(), "kaan", InAir(150, 10000 * kFoot, 0.5));
    CHECK(rig.pilot.EngineCount() == 2);
    rig.throttle_integral = 0.2;
    for (int i = 0; i < 10 * 120; ++i) rig.Fly(0, 0, 150);
    rig.aircraft.SetFault("motor_sol", true);
    double heading = 0, altitude = 0, slowest = 1e9, beta = 0;
    for (int i = 0; i < 90 * 120; ++i) {
        rig.Fly(rig.BankFor(0), std::clamp(0.1 * (10000 * kFoot - rig.Value("altitude")), -5.0, 5.0), 150);
        heading = std::max(heading, std::abs(std::remainder(rig.Value("heading"), 360)));
        altitude = std::max(altitude, std::abs(rig.Value("altitude") - 10000 * kFoot));
        slowest = std::min(slowest, rig.Value("airspeed"));
        beta = std::max(beta, std::abs(rig.Value("beta")));
    }
    CHECK(rig.Value("engine_running_1") == 0);
    CHECK(rig.Value("engine_running_2") == 1);
    CHECK(heading < 3);
    CHECK(altitude < 30);
    CHECK(slowest > 140);
    CHECK(rig.Value("airspeed") == Approx(150).epsilon(0.03));
    std::printf("  KAAN, tek motor: baş en çok %.1f derece, irtifa %.1f m, yana kayma %.1f derece saptı\n", heading, altitude, beta);
}

TEST_CASE("KAAN kalkar ve iner") {
    FlightRig up(Library(), "kaan", {{0, 0, 0}, 0, 0, true, 0.6});
    const Takeoff takeoff = FlyTakeoff(up, 75, 0.9);
    CHECK_FALSE(takeoff.structure_contact);
    CHECK(takeoff.distance < 1200);
    FlightRig down(Library(), "kaan", InAir(80, 150, 0.2));
    const Landing landing = FlyLanding(down, 76);
    CHECK_FALSE(landing.structure_contact);
    CHECK(landing.sink < 1.5);
    CHECK(landing.sideways < 5);
    CHECK(landing.roll_distance < 2500);
}

TEST_CASE("aynı komutlar aynı uçuşu verir, komşu uçak etkilemez") {
    const auto fly = [](int neighbours) {
        World world(Library());
        Entity& a = world.Get(world.Spawn("f16", "", InAir(150, 3000)));
        for (int i = 0; i < neighbours; ++i) world.Spawn("f16", "", {{100.0 * i, 500, 2000}, 90, 200, true, 1});
        PilotApi pilot(a);
        for (int i = 0; i < 1200; ++i) {
            pilot.SetStick(0.4 * std::sin(i * 0.01), 0.6 * std::sin(i * 0.017), 0);
            world.Step();
        }
        return a.GetState().position;
    };
    const Vec3 alone = fly(0), crowded = fly(5);
    CHECK(Norm(alone - crowded) == 0);
    CHECK(Norm(alone - fly(0)) == 0);
}

TEST_CASE("500 uçağın bir saniyesi") {
    World world(Library());
    for (int i = 0; i < 500; ++i) world.Spawn("f16", "", {{50.0 * i, 0, 3000}, 0, 150, true, 0.7});
    CHECK(world.Get(1).SharedDefinition() == world.Get(500).SharedDefinition());
    world.Step();
    const auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < 120; ++i) world.Step();
    const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    std::printf("  500 F-16, 1 saniyelik uçuş: %.2f s (tek iş parçacığı)\n", seconds);
    CHECK(seconds < 15);
}
