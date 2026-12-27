#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <array>
#include <chrono>
#include <cstdio>
#include <vector>

#include "motion/helicopter_model.h"
#include "simcore/helicopter_pilot.h"
#include "simcore/world.h"
#include "support.h"

using namespace simcore;
using namespace test;
using doctest::Approx;

namespace {

constexpr double kFoot = 0.3048, kKnot = 0.514444, kPound = 0.45359237, kHorsepower = 745.69987;

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData()});
    return library;
}
std::shared_ptr<const EntityLibrary> Library(const TempData& extra) {
    return std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData(), extra.Root()});
}

// Raporların verdiği yoğunluk ve sıcaklıktaki hava.
AirSample Air(double density, double celsius) {
    AirSample air = Environment{}.AirAt(0);
    air.density = density;
    air.temperature = 273.15 + celsius;
    air.pressure = density * 287.053 * air.temperature;
    air.sound_speed = std::sqrt(1.4 * 287.053 * air.temperature);
    return air;
}
double DensityAt(double feet) { return Environment{}.AirAt(feet * kFoot).density; }

// FS: raporlardaki boyuna istasyon, inç.
MassProperties At(double mass, double station) {
    MassProperties out;
    out.mass = mass;
    out.cg = {(200 - station) * 0.0254, 0, 0};
    out.inertia = Mat3::Diagonal(3661, 17354, 14643);
    return out;
}

struct Rig {
    Rig(const std::shared_ptr<const EntityLibrary>& library, const std::string& type, StartState start = {}, const std::string& fit = "",
        double crew = 90)
        : world(library), craft(world.Get(world.Spawn(type, fit, Running(start)))), pilot(craft) {
        if (crew > 0) craft.Seat("pilot", crew);
        if (crew > 0) craft.Seat("nisanci", crew);
        world.Step();
    }
    static StartState Running(StartState start) {
        start.engine_on = true;
        return start;
    }
    double Value(const char* name) const { return craft.Packet().Value(name); }
    template <typename Watch>
    void Run(double seconds, Watch watch) {
        for (int i = 0; i < static_cast<int>(std::lround(seconds / World::kStep)); ++i) {
            pilot.Update(World::kStep);
            world.Step();
            watch();
        }
    }
    void Run(double seconds) {
        Run(seconds, [] {});
    }

    World world;
    Entity& craft;
    HelicopterPilot pilot;
};

StartState InAir(double height, double speed, double fuel = 1) { return {{0, 0, height}, 0, speed, true, fuel}; }

}  // namespace

TEST_CASE("askıda ve düz uçuşta güç, ölçülen AH-1S değerlerine uyar") {
    const HelicopterModel model(*Library()->Entity("ah1p"));
    const double area = model.aero.rotor.Area(), tip = model.aero.rotor.speed * model.aero.rotor.radius;
    double sum = 0, worst = 0;
    int count = 0;
    const auto compare = [&](const char* name, const HelicopterTrim& trim, double measured, double tolerance) {
        CAPTURE(name);
        CAPTURE(measured);
        CHECK(trim.converged);
        const double error = trim.power / kHorsepower / measured - 1;
        CHECK(std::abs(error) < tolerance);
        sum += std::abs(error);
        worst = std::max(worst, std::abs(error));
        ++count;
    };

    // ADA025476: askı, CT × 10⁴ ve CP × 10⁵. Yer etkisi dışındaki eğri ve düz uçuş ayarda kullanıldı, kalanlar kullanılmadı.
    const AirSample air = Air(DensityAt(5000), 15);
    const double weight = 1e-4 * air.density * area * tip * tip / kGravity, power = 1e-5 * air.density * area * tip * tip * tip / kHorsepower;
    for (const auto& [ct, cp] : std::vector<std::pair<double, double>>{{46, 40}, {50, 44.3}, {54, 49.4}, {58, 54.8}, {62, 60.6}, {66, 66.8}, {68, 70}})
        compare("yer etkisi dışında askı", FindTrim(model, At(ct * weight, 195), air, 0, 0, 1000), cp * power, 0.10);
    for (const auto& [ct, cp] : std::vector<std::pair<double, double>>{{50, 37.7}, {54, 42.7}, {58, 48}, {62, 53.3}, {66, 58.7}, {70, 64.7}})
        compare("kızak 5 ft'te askı", FindTrim(model, At(ct * weight, 195), air, 0, 0, 1.504 + 5 * kFoot), cp * power, 0.10);

    struct Flight {
        const char* name;
        double pounds, density_altitude, celsius;
        std::vector<std::pair<double, double>> points;  // knot, shp
    };
    // Son iki noktası 1 knot arayla %8 ayrılan eğride ikisinin ortalaması alındı.
    const Flight flights[] = {
        {"8.420 lb, 5.450 ft", 8420, 5450, -6.5, {{46, 560}, {57, 520}, {69, 497}, {80, 540}, {91, 595}, {102, 640}, {113, 745}, {123, 845}, {135, 1050}, {142, 1180}}},
        {"9.020 lb, 9.780 ft", 9020, 9780, 5, {{49, 660}, {61, 608}, {73, 625}, {84, 667}, {97, 737}, {109, 840}, {129, 990}, {136.5, 1137}}},
        {"9.700 lb, 10.830 ft", 9700, 10830, -13, {{50, 895}, {62, 855}, {73, 862}, {86, 915}, {97, 990}, {104, 1085}}},
    };
    for (const Flight& f : flights)
        for (const auto& [knots, shp] : f.points)
            compare(f.name, FindTrim(model, At(f.pounds * kPound, 193), Air(DensityAt(f.density_altitude), f.celsius), knots * kKnot, 0, 1000), shp, 0.15);

    // ADA067757 (1978): ayarda kullanılmadı.
    compare("142,5 knot, 9.300 lb, 2.000 ft, 25°C", FindTrim(model, At(9300 * kPound, 193), Air(0.932 * 101325 / (287.053 * 298.15), 25), 142.5 * kKnot, 0, 600), 1134, 0.10);
    compare("askı, 9.045 lb, 4.000 ft, 35°C", FindTrim(model, At(9045 * kPound, 195), Air(0.8637 * 101325 / (287.053 * 308.15), 35), 0, 0, 1000), 1163, 0.10);

    std::printf("güç: %d nokta, ortalama sapma %%%.1f, en büyük %%%.1f\n", count, 100 * sum / count, 100 * worst);
    CHECK(sum / count < 0.06);
}

TEST_CASE("denge kumandaları ve gövde açısı NASA CR-3144'teki AH-1G ile uyuşur") {
    HelicopterModel model(*Library()->Entity("ah1p"));
    model.aero.body.drag = 0.511;  // AH-1G gövdesi
    // knot, yatış, yunuslama, kolektif, B1s, A1s, kuyruk rotoru (°). 3.629 kg, deniz seviyesi.
    const double reference[][7] = {{0, -1.15, -.73, 14.83, -.76, -1.80, 8.40}, {20, -.91, -1.59, 13.81, -.73, -2.12, 6.11},
                                   {40, -.71, -1.81, 12.77, -.10, -1.93, 3.49}, {60, -.69, -2.25, 12.42, .70, -1.54, 2.39},
                                   {80, -.78, -2.71, 12.55, 1.77, -1.31, 2.02}, {100, -.99, -3.34, 13.06, 3.06, -1.29, 2.03},
                                   {120, -1.32, -4.24, 14.03, 4.67, -1.52, 2.49}, {140, -1.79, -5.54, 15.57, 6.59, -2.02, 3.49}};
    for (const auto& r : reference) {
        const HelicopterTrim trim = FindTrim(model, At(3629, 196), Environment{}.AirAt(0), r[0] * kKnot, 0, 1000);
        CAPTURE(r[0]);
        CHECK(trim.converged);
        CHECK(std::abs(RadToDeg(trim.roll) - r[1]) < 0.8);
        CHECK(std::abs(RadToDeg(trim.command.rotor.collective) - r[3]) < 1.0);
        CHECK(std::abs(RadToDeg(trim.command.rotor.right) - r[5]) < 0.6);
        CHECK(std::abs(RadToDeg(trim.command.tail) - r[6]) < 0.8);
        // Raporun ağırlık merkezi yeri belirsizdir: askıdaki 2,5° fark merkezin 9 cm geride olmasıyla kapanır.
        CHECK(std::abs(RadToDeg(trim.pitch) - r[2]) < 2.6);
        CHECK(std::abs(RadToDeg(trim.command.rotor.forward) - r[4]) < 2.6);
    }
}

TEST_CASE("kararlılık türevleri NASA CR-3144'teki AH-1G ile uyuşur") {
    HelicopterModel model(*Library()->Entity("ah1p"));
    model.aero.body.drag = 0.511;
    const double mass = 3629, ix = 3661, iy = 17354, iz = 14643, ixz = 1288;
    const AirSample air = Environment{}.AirAt(0);
    // Gövdenin ileri-sağ-aşağı eksenleri; L' ve N' çarpım ataletinden arındırılmıştır.
    enum { X, Z, M, Y, L, N };
    using Row = std::array<double, 6>;
    const auto derivatives = [&](double knots) {
        const MassProperties body = At(mass, 199);
        const HelicopterTrim trim = FindTrim(model, body, air, knots * kKnot, 0, 1000);
        const double st = std::sin(trim.pitch), ct = std::cos(trim.pitch), sr = std::sin(trim.roll), cr = std::cos(trim.roll);
        const Vec3 cruise = Vec3{ct, -st * sr, -st * cr} * (knots * kKnot);
        // u, v, w, p, q, r ve kolektif, saykılik geri, saykılik sağ, sağ pedal
        const auto at = [&](const std::array<double, 10>& d) {
            HelicopterFlow flow;
            flow.velocity = cruise + Vec3{d[0], -d[1], -d[2]};
            flow.rates = {d[3], -d[4], -d[5]};
            flow.velocity -= Cross(flow.rates, body.cg);
            flow.air = air;
            HelicopterCommand command = trim.command;
            command.rotor.collective += d[6];
            command.rotor.forward -= d[7];
            command.cyclic_travel -= d[7] / model.rig.forward.high;
            command.rotor.right += d[8];
            command.tail -= d[9];
            RotorStates rotor = trim.rotor;
            HelicopterLoads loads;
            for (int i = 0; i < 1500; ++i) {  // çırpma ve aşağı akım otursun
                loads = model.aero.Evaluate(flow, command, rotor, model.aero.rotor.speed);
                rotor.main.aft += loads.rotor.rate.aft * 0.004;
                rotor.main.right += loads.rotor.rate.right * 0.004;
                rotor.main.inflow += loads.rotor.rate.inflow * 0.004;
            }
            Vec3 moment = loads.moment - Cross(body.cg, loads.force);
            moment.z -= loads.rotor.torque;
            const double roll = moment.x, yaw = -moment.z, det = ix * iz - ixz * ixz;
            return Row{loads.force.x / mass, -loads.force.z / mass, -moment.y / iy, -loads.force.y / mass, (iz * roll + ixz * yaw) / det, (ix * yaw + ixz * roll) / det};
        };
        std::array<Row, 10> out;
        const double steps[] = {0.5, 0.5, 0.5, 0.03, 0.03, 0.03, 0.005, 0.005, 0.005, 0.005};
        for (int k = 0; k < 10; ++k) {
            std::array<double, 10> d{};
            d[k] = steps[k];
            const Row up = at(d);
            d[k] = -steps[k];
            const Row down = at(d);
            for (int i = 0; i < 6; ++i) out[k][i] = (up[i] - down[i]) / (2 * steps[k]);
        }
        return out;
    };
    enum { u, v, w, p, q, r, collective, aft, right, pedal };
    const auto matches = [](const char* name, double value, double reference, double tolerance) {
        CAPTURE(name);
        CAPTURE(value);
        CAPTURE(reference);
        CHECK(std::abs(value - reference) <= tolerance * std::abs(reference));
    };
    constexpr double kCollectivePerCm = 21.0 / 25.4 * kPi / 180;

    const auto hover = derivatives(0);
    matches("Zw", hover[w][Z], -0.3726, 0.30);
    matches("Z kolektif", hover[collective][Z] * kCollectivePerCm, -1.5313, 0.10);
    matches("Nr", hover[r][N], -0.5366, 0.20);
    matches("N kolektif", hover[collective][N] * kCollectivePerCm, 0.2282, 0.15);
    // Çubuk yolunun boyu belirsiz olduğu için kumanda türevi, aynı kumandanın verdiği yatay ivmeye oranlanır.
    matches("M/X geri saykılik", hover[aft][M] / hover[aft][X], -0.0575 / 0.1491, 0.15);
    matches("L/Y sağ saykılik", hover[right][L] / hover[right][Y], 0.1854 / 0.0971, 0.15);

    const auto slow = derivatives(60);
    matches("Zw", slow[w][Z], -0.8377, 0.10);
    matches("Mq", slow[q][M], -0.3294, 0.10);
    matches("Mw", slow[w][M], -0.0097, 0.25);
    matches("Yv", slow[v][Y], -0.1019, 0.20);
    matches("Lp", slow[p][L], -1.2781, 0.20);
    matches("Nr", slow[r][N], -0.8970, 0.10);
    matches("Z kolektif", slow[collective][Z] * kCollectivePerCm, -1.8011, 0.10);

    const auto fast = derivatives(100);
    matches("Zw", fast[w][Z], -0.9907, 0.10);
    matches("Mq", fast[q][M], -0.3849, 0.10);
    matches("Mw", fast[w][M], -0.0191, 0.20);
    matches("Yv", fast[v][Y], -0.1451, 0.20);
    matches("Lp", fast[p][L], -1.1043, 0.20);
    matches("Nr", fast[r][N], -1.1848, 0.10);
    CHECK(fast[u][M] > 0);   // hızlanınca burun kalkar
    CHECK(fast[v][N] > 0);   // burun rüzgâra döner
}

TEST_CASE("motorsuz alçalma AH-1G'de ölçülen hıza yakındır") {
    // AD0874210: 8.500 lb, 5.000 ft, 77,5 knot, en az 1.815 ft/dk.
    HelicopterModel model(*Library()->Entity("ah1p"));
    const AirSample air = Environment{}.AirAt(5000 * kFoot);
    double low = -25, high = 0;
    for (int i = 0; i < 30; ++i) {
        const double climb = 0.5 * (low + high);
        const HelicopterTrim trim = FindTrim(model, At(8500 * kPound, 193), air, 77.5 * kKnot, climb, 1000);
        (trim.power > 0 ? high : low) = climb;
    }
    const double feet_per_minute = -low / kFoot * 60;
    std::printf("motorsuz alçalma %.0f ft/dk (ölçülen 1815)\n", feet_per_minute);
    CHECK(feet_per_minute == Approx(1815).epsilon(0.15));
}

TEST_CASE("havada başlayan helikopter dengededir") {
    for (const double speed : {0.0, 15.0, 30.0, 50.0, 65.0})
        for (const double height : {50.0, 2000.0}) {
            Rig rig(Library(), "ah1p", InAir(height, speed));
            CAPTURE(speed);
            CAPTURE(height);
            const double pitch = rig.Value("pitch"), roll = rig.Value("roll");
            rig.Run(3);
            CHECK(rig.Value("trimmed") == 1);
            CHECK(std::abs(rig.Value("pitch") - pitch) < 1);
            CHECK(std::abs(rig.Value("roll") - roll) < 1);
            CHECK(std::abs(rig.craft.GetState().position.z - height) < 1);
            CHECK(rig.Value("rotor_speed") == Approx(100).epsilon(0.005));
        }
}

TEST_CASE("kumandaların yönü ve etkisi YAH-1S ölçümlerine uyar") {
    // ADA025476: askı, 9.600 ft, yaklaşık 8.760 lb, SAS açık; 1 inçlik kumanda.
    const StartState high = InAir(9600 * kFoot, 0, 0.75);
    struct Peak {
        double rate = 0, acceleration = 0;
    };
    const auto push = [&](const char* control, double amount, const char* readout, double seconds) {
        Rig rig(Library(), "ah1p", high);
        rig.craft.Send({control, amount, ""});
        Peak peak;
        double before = rig.Value(readout);
        rig.Run(seconds, [&] {
            const double rate = rig.Value(readout);
            if (std::abs(rate) > std::abs(peak.rate)) peak.rate = rate;
            if (std::abs(rate - before) * 120 > std::abs(peak.acceleration)) peak.acceleration = (rate - before) * 120;
            before = rate;
        });
        return peak;
    };
    const Peak pitch = push("cyclic_pitch", 2 / 9.70, "pitch_rate", 3);
    const Peak roll = push("cyclic_roll", 2 / 10.55, "roll_rate", 3);
    const Peak yaw = push("pedal", 2 / 6.79, "yaw_rate", 1);
    std::printf("1 inç: yunuslama %.1f°/s %.0f°/s², yatış %.1f°/s %.0f°/s², sapma %.1f°/s %.0f°/s²\n", pitch.rate, pitch.acceleration, roll.rate,
                roll.acceleration, yaw.rate, yaw.acceleration);
    CHECK(pitch.rate == Approx(6.5).epsilon(0.35));
    CHECK(pitch.acceleration == Approx(13.5).epsilon(0.35));
    CHECK(roll.rate == Approx(15).epsilon(0.35));
    CHECK(roll.acceleration == Approx(43).epsilon(0.35));
    // Sapma ölçülenden yaklaşık %50 serttir. SAS'ın pedalı öne besleyen bölümü AH-1G'nindir, YAH-1S'inki bulunamadı.
    CHECK(yaw.rate == Approx(25).epsilon(0.6));
    CHECK(yaw.acceleration == Approx(35).epsilon(0.6));

    // Kolektif çekilince helikopter yükselir ve tork burnu sağa döndürür.
    Rig rig(Library(), "ah1p", InAir(300, 0));
    rig.craft.Send({"sas", 0, ""});
    rig.pilot.Api().SetCollective(rig.Value("collective_position") + 0.05);
    rig.Run(1.5);
    CHECK(rig.Value("vertical_speed") > 1);
    CHECK(rig.Value("yaw_rate") > 1);
}

TEST_CASE("kalkış, askı, ileri uçuş, dönüş ve iniş yalnızca pilot kumandalarıyla yapılır") {
    Rig rig(Library(), "ah1p");
    CHECK(rig.craft.GetState().on_ground);
    CHECK(rig.Value("rotor_speed") == Approx(100).epsilon(0.02));
    CHECK(rig.Value("vertical_speed") == Approx(0).scale(1).epsilon(0.02));

    bool struck = false;
    const auto watch = [&] { struck |= rig.Value("structure_contact") != 0; };
    rig.pilot.Hover(5);
    rig.Run(30, watch);
    CHECK(rig.Value("radar_altitude") == Approx(5).epsilon(0.05));
    CHECK(Norm(rig.craft.GetState().velocity) < 0.3);

    rig.pilot.Cruise(50, 150, 90);
    rig.Run(75, watch);
    CHECK(rig.Value("indicated_airspeed") == Approx(50).epsilon(0.03));
    CHECK(rig.Value("altitude") == Approx(150).epsilon(0.04));
    CHECK(rig.Value("heading") == Approx(90).epsilon(0.03));
    CHECK(std::abs(rig.Value("roll")) < 3);

    rig.pilot.Cruise(50, 150, 270);
    rig.Run(40, watch);
    CHECK(rig.Value("heading") == Approx(270).epsilon(0.03));

    rig.pilot.Hover(10);
    rig.Run(100, watch);
    CHECK(rig.Value("radar_altitude") == Approx(10).epsilon(0.05));
    const Vec3 above = rig.craft.GetState().position;
    rig.pilot.Land();
    double sink = 0;
    rig.Run(45, [&] {
        watch();
        if (!rig.craft.GetState().on_ground) sink = -rig.Value("vertical_speed");
    });
    CHECK(rig.craft.GetState().on_ground);
    CHECK(sink < 0.8);
    CHECK(rig.Value("collective_position") == 0);
    CHECK(std::hypot(rig.craft.GetState().position.x - above.x, rig.craft.GetState().position.y - above.y) < 2);
    CHECK_FALSE(struck);
}

TEST_CASE("kaba girişle yönlendirme: kalkar, yana kayar, döner, hızlanır, yatarak döner ve durur") {
    Rig rig(Library(), "ah1p");
    rig.pilot.Guide(0, 0, 0, 0);
    rig.Run(3);
    CHECK(rig.craft.GetState().on_ground);  // istek yokken yerde kalır
    rig.pilot.Guide(0, 0, 2, 0);
    rig.Run(12);
    CHECK(rig.Value("radar_altitude") > 8);
    rig.pilot.Guide(0, 0, 0, 0);
    rig.Run(6);
    const double height = rig.Value("altitude");
    CHECK(Norm(rig.craft.GetState().velocity) < 0.8);

    rig.pilot.Guide(0, 1, 0, 0);
    rig.Run(6);
    CHECK(rig.craft.GetState().velocity.y == Approx(-6).epsilon(0.15));  // sağa
    rig.pilot.Guide(0, 0, 0, 1);
    rig.Run(5);
    CHECK(rig.Value("heading") > 60);
    CHECK(rig.Value("heading") < 180);
    rig.pilot.Guide(0, 0, 0, 0);
    rig.Run(5);
    const double heading = rig.Value("heading");
    rig.pilot.Guide(40, 0, 0, 0);
    rig.Run(40);
    CHECK(rig.Value("indicated_airspeed") == Approx(40).epsilon(0.04));
    CHECK(rig.Value("heading") == Approx(heading).epsilon(0.05));
    CHECK(rig.Value("altitude") == Approx(height).scale(1).epsilon(3));
    rig.pilot.Guide(40, 1, 0, 0);
    rig.Run(4);
    CHECK(rig.Value("roll") == Approx(30).epsilon(0.15));
    rig.Run(2);
    rig.pilot.Guide(0, 0, 0, 0);
    rig.Run(40);
    CHECK(Norm(rig.craft.GetState().velocity) < 1);
    CHECK(rig.Value("altitude") == Approx(height).scale(1).epsilon(3));
    rig.pilot.Guide(0, 0, -3, 0);
    double sink = 0;
    rig.Run(40, [&] {
        if (!rig.craft.GetState().on_ground) sink = -rig.Value("vertical_speed");
    });
    CHECK(rig.craft.GetState().on_ground);
    CHECK(rig.Value("collective_position") == 0);
    CHECK(sink < 0.9);
}

TEST_CASE("motor kaybında kolektif zamanında indirilirse rotor döner ve yumuşak inilir") {
    struct Failure {
        double speed, delay;  // m/s, pilotun tepki süresi s
        const char* fit;
        double fuel;
    };
    // Son satır Design.md 11.7'de kurtarılamayan durumdur: 120 knot, ağır yük, 2 saniye gecikme.
    for (const auto& [speed, delay, fit, fuel] : {Failure{30, 1, "", 1}, Failure{45, 1, "ah1p_iki_lancer", 0.45}, Failure{61.7, 2, "ah1p_iki_lancer", 0.45}}) {
        Rig rig(Library(), "ah1p", InAir(300, speed, fuel), fit);
        CAPTURE(speed);
        rig.Run(1);
        rig.pilot.Api().SetEngineLever(EnginePosition::Off);
        rig.Run(delay);
        rig.pilot.Autorotate();
        double lowest = 200, highest = 0, sink = 0, forward = 0;
        bool struck = false;
        for (int i = 0; i < 90 * 120 && !rig.craft.GetState().on_ground; ++i) {
            sink = -rig.Value("vertical_speed");
            forward = rig.Value("airspeed");
            struck |= rig.Value("structure_contact") != 0;
            lowest = std::min(lowest, rig.Value("rotor_speed"));
            highest = std::max(highest, rig.Value("rotor_speed"));
            rig.pilot.Update(World::kStep);
            rig.world.Step();
        }
        std::printf("motor kaybı %.0f m/s, %.0f kg: rotor devri %%%.0f-%.0f, yere değme %.1f m/s alçalma, %.0f m/s ileri\n", speed, rig.Value("mass"), lowest, highest, sink, forward);
        REQUIRE(rig.craft.GetState().on_ground);
        CHECK(lowest > (delay > 1 ? 78 : 88));
        CHECK(highest < 110);
        CHECK(sink < 2.5);
        CHECK(forward < 25);
        CHECK_FALSE(struck);
        rig.Run(10);
        CHECK(std::abs(rig.Value("roll")) < 5);
        CHECK(Norm(rig.craft.GetState().velocity) < 0.2);
        CHECK(rig.Value("engine_running") == 0);
    }
}

TEST_CASE("motor kaybında kolektif indirilmezse rotor devri düşer ve helikopter çöker") {
    Rig rig(Library(), "ah1p", InAir(1000, 40));
    rig.pilot.Api().SetEngineLever(EnginePosition::Off);
    rig.Run(6);
    const double speed = rig.Value("rotor_speed");
    CHECK(speed < 80);
    CHECK(rig.Value("warning_rotor_low") == 1);
    CHECK(rig.Value("vertical_speed") < -4);
}

TEST_CASE("yere yakın askı daha az güç ister, yer etkisi hızla kaybolur") {
    const HelicopterModel model(*Library()->Entity("ah1p"));
    const AirSample air = Environment{}.AirAt(0);
    const auto power = [&](double height, double speed) { return FindTrim(model, At(3900, 196), air, speed, 0, height).power; };
    const double high_up = power(200, 0);
    double before = 0;
    for (const double height : {1.6, 3.0, 5.0, 10.0, 20.0}) {
        CHECK(power(height, 0) > before);
        before = power(height, 0);
    }
    CHECK(power(1.6, 0) < 0.85 * high_up);
    CHECK(before == Approx(high_up).epsilon(0.03));
    CHECK(power(1.6, 20) > 0.95 * power(200, 20));
}

TEST_CASE("hızlı dikey alçalmada kendi aşağı akımına çöker, ileri hızla çıkar") {
    // Aynı kolektifte itki, vortex halkasında düz askıdakinden düşüktür.
    const HelicopterModel model(*Library()->Entity("ah1p"));
    const AirSample air = Environment{}.AirAt(0);
    const HelicopterTrim hover = FindTrim(model, At(3900, 196), air, 0, 0, 1000);
    const auto settled = [&](const Vec3& velocity) {
        HelicopterFlow flow;
        flow.velocity = velocity;
        flow.air = air;
        RotorStates rotor = hover.rotor;
        HelicopterLoads loads;
        for (int i = 0; i < 3000; ++i) {
            loads = model.aero.Evaluate(flow, hover.command, rotor, model.aero.rotor.speed);
            rotor.main.aft += loads.rotor.rate.aft * 0.004;
            rotor.main.right += loads.rotor.rate.right * 0.004;
            rotor.main.inflow += loads.rotor.rate.inflow * 0.004;
        }
        return loads.rotor;
    };
    const RotorLoads still = settled({0, 0, 0}), sinking = settled({0, 0, -10}), moving = settled({28, 0, -10});
    CHECK(still.vortex == 0);
    CHECK(sinking.vortex > 0.5);
    CHECK(moving.vortex == 0);
    // Alçalma normalde itkiyi artırır; vortex halkasında bu kazanç kaybolur.
    CHECK(moving.force.z > 1.3 * still.force.z);
    CHECK(sinking.force.z < 1.15 * still.force.z);

    // Uçuşta: alçalırken kolektifi biraz çekmek düşüşü durdurmaz; burnu indirip hızlanmak durdurur.
    Rig rig(Library(), "ah1p", InAir(1500, 0));
    rig.pilot.Hover(1500);
    rig.Run(2);
    rig.pilot.Release();
    const double level = rig.Value("collective_position");
    rig.pilot.Api().SetCollective(level - 0.10);
    double deepest = 0;
    rig.Run(12, [&] { deepest = std::max(deepest, rig.Value("vortex_ring")); });
    CHECK(deepest > 0.5);
    const double sink = -rig.Value("vertical_speed");
    CHECK(sink > 6);
    rig.pilot.Api().SetCollective(level);
    rig.pilot.Cruise(30, rig.Value("altitude") - 100, rig.Value("heading"));
    rig.Run(40);
    CHECK(rig.Value("vortex_ring") == 0);
    CHECK(rig.Value("vertical_speed") > -4);
    CHECK(rig.Value("indicated_airspeed") > 25);
}

TEST_CASE("ekipman kütleyi ve ağırlık merkezini elle hesaptaki gibi değiştirir, askıda güç ister") {
    Rig bare(Library(), "ah1p", {}, "", 0);
    const double mass = bare.Value("mass"), x = bare.Value("cg_x"), y = bare.Value("cg_y"), z = bare.Value("cg_z");
    struct Item {
        const char *mount, *equipment;
        double mass;
        Vec3 at;
    };
    const Item items[] = {{"rotor_diregi", "direk_radari_yer_tutucu", 100, {0, 0, 2.6}},
                          {"burun", "kamera_kulesi_yer_tutucu", 60, {3.9, 0, -0.35}},
                          {"kanat_dis_sol", "lancer_yer_tutucu", 250, {0.2, 1.52, -0.65}}};
    double total = mass;
    Vec3 moment = Vec3{x, y, z} * mass;
    for (const Item& item : items) {
        CAPTURE(item.equipment);
        REQUIRE(bare.craft.Attach(item.mount, item.equipment));
        bare.world.Step();
        total += item.mass;
        moment += item.at * item.mass;
        // Yakıt bu adımlarda gram düzeyinde azalır.
        CHECK(bare.Value("mass") == Approx(total).epsilon(0.001));
        CHECK(bare.Value("cg_x") == Approx(moment.x / total).scale(1).epsilon(0.001));
        CHECK(bare.Value("cg_y") == Approx(moment.y / total).scale(1).epsilon(0.001));
        CHECK(bare.Value("cg_z") == Approx(moment.z / total).scale(1).epsilon(0.001));
    }

    // Aşağı akım lançerin üstüne biner: aynı kütleden fazla güç gerekir.
    const auto hover_power = [](double plan_area) {
        TempData extra;
        extra.Write("equipment/yuk.json", R"({"id": "yuk", "type": "store", "display_name": "Yük", "mass_kg": 250, "plan_area_m2": )" + std::to_string(plan_area) + "}");
        extra.Write("fits/iki_yuk.json", R"({"id": "iki_yuk", "fit": [{"mount": "kanat_dis_sol", "equipment": "yuk"}, {"mount": "kanat_dis_sag", "equipment": "yuk"}]})");
        Rig rig(Library(extra), "ah1p", InAir(200, 0), "iki_yuk");
        rig.pilot.Hover(200);
        double power = 0;
        rig.Run(20);
        rig.Run(5, [&] { power += rig.Value("shaft_power") / (5 * 120); });
        return power;
    };
    const double thin = hover_power(0), wide = hover_power(1.5);
    CHECK(wide > 1.005 * thin);
    CHECK(wide < 1.10 * thin);
}

TEST_CASE("yükleme denetimi: ağırlık, merkez, kalan güç ve kalan saykılik") {
    Rig light(Library(), "ah1p");
    CHECK(light.Value("warning_load") == 0);
    CHECK(light.Value("hover_power_margin") > 10);
    CHECK(light.Value("hover_cyclic_margin") > 50);

    Rig loaded(Library(), "ah1p", {}, "ah1p_iki_lancer");
    CHECK(loaded.Value("hover_power_margin") < light.Value("hover_power_margin"));

    TempData extra;
    extra.Write("equipment/agir.json", R"({"id": "agir", "type": "store", "display_name": "Ağır", "mass_kg": 300})");
    Rig side(Library(extra), "ah1p");
    REQUIRE(side.craft.Attach("kanat_dis_sol", "agir"));
    REQUIRE(side.craft.Attach("kanat_ic_sol", "agir"));
    side.world.Step();
    CHECK(side.Value("warning_load") == 1);
    CHECK(side.Value("hover_cyclic_margin") < light.Value("hover_cyclic_margin"));

    // Yüksek ve sıcak yerde aynı helikopter askıda kalamaz.
    Environment hot;
    hot.temperature_offset = 25;
    CHECK(hot.AirAt(3000).temperature == Approx(Environment{}.AirAt(3000).temperature + 25));
    CHECK(hot.AirAt(3000).density < 0.93 * Environment{}.AirAt(3000).density);
    const HelicopterModel model(*Library()->Entity("ah1p"));
    CHECK(CheckLoad(model, At(4400, 196), hot.AirAt(3000)).power_margin < 0);
    CHECK(CheckLoad(model, At(4400, 196), Environment{}.AirAt(0)).power_margin > 0);
}

TEST_CASE("tek taraflı yük bırakılınca pilot yatışı 5 derece içinde tutar") {
    for (const double speed : {0.0, 45.0}) {
        Rig rig(Library(), "ah1p", InAir(300, speed), "ah1p_iki_lancer");
        CAPTURE(speed);
        rig.Run(1);
        const double roll = rig.Value("roll");
        const Vec3 before = rig.craft.GetState().position;
        REQUIRE(rig.pilot.Api().ReleaseStore("kanat_dis_sol"));
        double change = 0;
        rig.world.Step();
        CHECK(Norm(rig.craft.GetState().position - before) < speed / 100 + 0.02);  // gövde yerinden sıçramaz
        double sas_off = 0;
        rig.Run(1, [&] { change = std::max(change, std::abs(rig.Value("roll") - roll)); });
        rig.Run(2);
        const double later = std::abs(rig.Value("roll") - roll);
        CHECK(rig.craft.GetState().position.z > 300);  // hafifledi, yükselir

        // SAS yalnızca açısal hızı söndürür, yatışı tutmaz: kumanda sabitken yatış yavaşça sürer, SAS kapalıyken hızla.
        Rig loose(Library(), "ah1p", InAir(300, speed), "ah1p_iki_lancer");
        loose.craft.Send({"sas", 0, ""});
        loose.Run(1);
        REQUIRE(loose.pilot.Api().ReleaseStore("kanat_dis_sol"));
        loose.Run(3);
        sas_off = std::abs(loose.Value("roll") - roll);

        Rig held(Library(), "ah1p", InAir(300, speed), "ah1p_iki_lancer");
        if (speed > 0) held.pilot.Cruise(held.Value("indicated_airspeed"), 300, 0);
        else held.pilot.Hover(300);
        held.Run(10);
        const double steady = held.Value("roll");
        REQUIRE(held.pilot.Api().ReleaseStore("kanat_dis_sol"));
        double kept = 0;
        held.Run(10, [&] { kept = std::max(kept, std::abs(held.Value("roll") - steady)); });
        std::printf("tek taraflı bırakma %.0f m/s: kumanda sabit 1 s'de %.1f°, 3 s'de %.1f° (SAS kapalı %.1f°); pilot tutarken en çok %.1f°\n", speed, change,
                    later, sas_off, kept);
        CHECK(later < 0.7 * sas_off);
        CHECK(kept < 5);
    }
}

TEST_CASE("yerde duran helikopter kaymaz; eğimde de durur; yük yerde bırakılmaz") {
    Rig rig(Library(), "ah1p");
    const Vec3 start = rig.craft.GetState().position;
    rig.Run(20);
    CHECK(Norm(rig.craft.GetState().position - start) < 0.02);
    CHECK(rig.Value("heading") == Approx(0).scale(1).epsilon(0.1));
    CHECK_FALSE(rig.pilot.Api().ReleaseStore("kanat_dis_sol"));

    World world(Library());
    world.SetTerrain(std::make_shared<PlaneTerrain>(0, 0.1));
    Entity& craft = world.Get(world.Spawn("ah1p", "", {{0, 20, 2}, 0, 0, false}));
    for (int i = 0; i < 2 * 120; ++i) world.Step();
    const Vec3 settled = craft.GetState().position;
    for (int i = 0; i < 20 * 120; ++i) world.Step();
    CHECK(craft.GetState().on_ground);
    CHECK(Norm(craft.GetState().position - settled) < 0.02);
    CHECK(craft.Packet().Value("roll") == Approx(RadToDeg(std::atan(0.1))).epsilon(0.1));
    CHECK(craft.Packet().Value("structure_contact") == 0);
}

TEST_CASE("motor kolu: çalıştırma, rölanti, uçuş ve kapatma") {
    World world(Library());
    Entity& craft = world.Get(world.Spawn("ah1p"));
    HelicopterApi api(craft);
    const auto run = [&](double seconds) {
        for (int i = 0; i < seconds * 120; ++i) world.Step();
    };
    run(1);
    CHECK(craft.Packet().Value("rotor_speed") == Approx(0).scale(1).epsilon(1e-6));
    CHECK_FALSE(craft.Send({"engine_lever", 1.5, ""}));
    REQUIRE(api.SetEngineLever(1, EnginePosition::Idle));
    run(10);
    CHECK(craft.Packet().Value("engine_starting") == 1);
    run(60);
    CHECK(craft.Packet().Value("engine_running") == 1);
    CHECK(craft.Packet().Value("rotor_speed") == Approx(70).epsilon(0.03));
    api.SetEngineLever(EnginePosition::Flight);
    run(20);
    CHECK(craft.Packet().Value("rotor_speed") == Approx(100).epsilon(0.02));
    const double fuel = craft.Packet().Value("fuel");
    run(10);
    CHECK(craft.Packet().Value("fuel") < fuel);
    api.SetEngineLever(EnginePosition::Off);
    run(5);
    const double coasting = craft.Packet().Value("rotor_speed");
    CHECK(coasting < 100);
    CHECK(coasting > 60);  // kavrama: motor durunca rotor döner
    CHECK_FALSE(craft.Send({"rotor_brake", 1, ""}));  // bu türde yok
}

TEST_CASE("kuvvet trimi bırakılınca kumandalar yerinde kalır") {
    Rig rig(Library(), "ah1p", InAir(300, 40));
    rig.pilot.Api().SetCyclic(0.05, -0.03);
    rig.pilot.Api().SetPedal(0.04);
    rig.world.Step();
    const double pitch = rig.Value("cyclic_pitch_position"), roll = rig.Value("cyclic_roll_position"), pedal = rig.Value("pedal_position");
    rig.pilot.Api().HoldTrim();
    rig.world.Step();
    CHECK(rig.Value("cyclic_pitch_position") == Approx(pitch));
    CHECK(rig.Value("cyclic_roll_position") == Approx(roll));
    CHECK(rig.Value("pedal_position") == Approx(pedal));
}

TEST_CASE("çift motorlu ve ters dönen rotorlu helikopter yalnızca veriyle kurulur") {
    TempData extra;
    extra.Write("turboshaft/yarim.json", R"({"id": "yarim", "extends": "t53_l_703", "display_name": "Deneme motoru", "max_power_w": 560000})");
    extra.Write("entities/cift.json", R"({"id": "cift", "extends": "ah1p", "display_name": "Çift motorlu",
        "remove": ["engines.motor"],
        "engines": [{"name": "sol", "engine": "yarim"}, {"name": "sag", "engine": "yarim"}], "transmission": {"rotor_brake_nm": 2000}})");
    extra.Write("entities/ters.json", R"({"id": "ters", "extends": "ah1p", "display_name": "Ters dönen",
        "main_rotor": {"clockwise": true}, "tail_rotor": {"at_m": [-8.146, 0.377, 1.15]}, "body": {"roll_beta_m3": 6.975}})");
    const auto library = Library(extra);

    Rig twin(library, "cift", InAir(300, 40));
    CHECK(twin.pilot.Api().EngineCount() == 2);
    twin.pilot.Cruise(40, 300, 0);
    twin.Run(5);
    CHECK(twin.Value("engine_power_1") == Approx(twin.Value("engine_power_2")).epsilon(0.02));
    REQUIRE(twin.pilot.Api().SetEngineLever(1, EnginePosition::Off));
    twin.Run(10);
    CHECK(twin.Value("engine_power_1") < 1000);
    CHECK(twin.Value("rotor_speed") > 98);  // düz uçuşta tek motor yeter
    CHECK(twin.Value("engine_power_2") > 280000);

    // Askıda tek motor yetmez: sınırına dayanır, rotor yavaşlar.
    Rig hover(library, "cift", InAir(1500, 0));
    hover.Run(2);
    hover.pilot.Api().SetEngineLever(1, EnginePosition::Off);
    hover.Run(4);
    CHECK(hover.Value("engine_power_2") == Approx(560000 * std::pow(Environment{}.AirAt(1500).pressure / kSeaLevelPressure, 1.39) *
                                                  std::pow(Environment{}.AirAt(1500).temperature / 288.15, -3.03)).epsilon(0.03));
    CHECK(hover.Value("rotor_speed") < 92);

    // Rotor freni yalnızca verisi olan türde vardır ve uçuş konumunda reddedilir.
    Rig ground(library, "cift");
    CHECK_FALSE(ground.pilot.Api().SetRotorBrake(true));
    ground.pilot.Api().SetEngineLever(EnginePosition::Off);
    REQUIRE(ground.pilot.Api().SetRotorBrake(true));
    ground.Run(70);
    CHECK(ground.Value("rotor_speed") == 0);

    // Ters dönen rotorun dengesi, yana ait her şeyde aynanın tersidir.
    const HelicopterModel normal(*library->Entity("ah1p")), mirrored(*library->Entity("ters"));
    const HelicopterTrim a = FindTrim(normal, At(3900, 196), Environment{}.AirAt(0), 30, 0, 1000);
    const HelicopterTrim b = FindTrim(mirrored, At(3900, 196), Environment{}.AirAt(0), 30, 0, 1000);
    CHECK(b.converged);
    CHECK(b.power == Approx(a.power).epsilon(1e-4));
    CHECK(b.pitch == Approx(a.pitch).epsilon(1e-3));
    CHECK(b.roll == Approx(-a.roll).epsilon(1e-3));
    CHECK(b.command.rotor.right == Approx(-a.command.rotor.right).epsilon(1e-3));
    CHECK(b.command.tail == Approx(a.command.tail).epsilon(1e-3));
}

TEST_CASE("bozuk helikopter verisi nedenini söyleyerek reddedilir") {
    const auto message = [](const std::string& change) {
        TempData extra;
        extra.Write("entities/bozuk.json", R"({"id": "bozuk", "extends": "ah1p", "display_name": "Bozuk", )" + change + "}");
        World world(Library(extra));
        try {
            world.Spawn("bozuk");
        } catch (const std::exception& e) {
            return std::string(e.what());
        }
        return std::string();
    };
    CHECK(message(R"("limits": {"rotor_rpm": [330, 339]})").find("rotor_rpm") != std::string::npos);
    CHECK(message(R"("controls": {"collective_deg": [10, 10]})").find("collective_deg") != std::string::npos);
    CHECK(message(R"("remove": ["engines.motor"])").find("engines") != std::string::npos);
    CHECK(message(R"("gear": "f16")").find("gear") != std::string::npos);
    CHECK(message(R"("main_rotor": {"airfoil": "olmayan"})").find("olmayan") != std::string::npos);
    CHECK(message(R"("inertia_kgm2": [100, 14900, 1000])").find("inertia") != std::string::npos);

    World world(Library());
    CHECK_THROWS(HelicopterApi(world.Get(world.Spawn("f16"))));
}

TEST_CASE("yeniden başlatma yeni doğmuş helikopterle aynıdır, aynı komutlar aynı uçuşu verir") {
    const auto fly = [](Entity& craft, World& world) {
        craft.Send({"cyclic_pitch", -0.05, ""});
        for (int i = 0; i < 240; ++i) world.Step();
        return craft.Packet();
    };
    World first(Library());
    Entity& used = first.Get(first.Spawn("ah1p", "", {{0, 0, 0}, 0, 0, true}));
    HelicopterPilot pilot(used);
    pilot.Hover(5);
    for (int i = 0; i < 1200; ++i) {
        pilot.Update(World::kStep);
        first.Step();
    }
    const StartState air{{100, 50, 400}, 45, 40, true};
    used.Reset(air, first.GetEnvironment());
    const StatePacket again = fly(used, first);

    World second(Library());
    second.Spawn("ah1p", "", {{0, 0, 300}, 0, 20, true});  // komşu etkilemez
    const StatePacket fresh = fly(second.Get(second.Spawn("ah1p", "", air)), second);
    CHECK(Norm(again.state.position - fresh.state.position) < 1e-6);
    REQUIRE(again.readouts.size() == fresh.readouts.size());
    for (std::size_t i = 0; i < fresh.readouts.size(); ++i) {
        CAPTURE(fresh.readouts[i].name);
        CHECK(again.readouts[i].value == Approx(fresh.readouts[i].value).epsilon(1e-6));
    }
}

TEST_CASE("500 helikopterin bir saniyesi") {
    World world(Library());
    for (int i = 0; i < 500; ++i) world.Spawn("ah1p", "", {{0, i * 50.0, 300}, 0, (i % 7) * 10.0, true});
    world.Step();
    const auto begin = std::chrono::steady_clock::now();
    for (int i = 0; i < 120; ++i) world.Step();
    const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - begin).count();
    std::printf("500 helikopter, 1 s: %.2f s tek iş parçacığında\n", seconds);
    CHECK(seconds < 6);
}
