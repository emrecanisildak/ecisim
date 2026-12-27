#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <chrono>
#include <cstdio>
#include <functional>
#include <vector>

#include "motion/multirotor_forces.h"
#include "nasa_phantom3.h"
#include "simcore/drone_operator_api.h"
#include "support.h"

using namespace simcore;
using namespace test;
using doctest::Approx;

namespace {

const std::string kType = "phantom3_adv";

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData()});
    return library;
}
std::shared_ptr<const EntityLibrary> With(const TempData& extra) {
    return std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData(), extra.Root()});
}

StartState Airborne(double height, double charge = 1) { return {{0, 0, height}, 0, 0, true, charge}; }
const StartState kParked{};

struct Flight {
    World world;
    Entity& drone;
    std::function<void()> stepped;

    explicit Flight(const StartState& start, const std::string& type = kType, std::shared_ptr<const EntityLibrary> library = Library())
        : world(std::move(library)), drone(world.Get(world.Spawn(type, "", start))) {
        world.SetTerrain(std::make_shared<PlaneTerrain>());
        world.Step();
    }
    const State& Now() const { return drone.GetState(); }
    double Value(const std::string& name) const { return drone.Packet().Value(name); }
    std::string Text(const std::string& name) const { return drone.Packet().Find(name)->text; }
    std::string Phase() const { return Text("flight_phase"); }
    CommandResult Send(const std::string& name, double value, const std::string& text = "") { return drone.Send({name, value, text}); }
    double GroundSpeed() const { return std::hypot(Now().velocity.x, Now().velocity.y); }

    void Run(double seconds, const std::function<void()>& each = {}) {
        for (int i = 0; i < std::lround(seconds * 120); ++i) {
            world.Step();
            if (stepped) stepped();
            if (each) each();
        }
    }
    bool Until(const std::string& phase, double seconds) {
        for (int i = 0; i < std::lround(seconds * 120); ++i) {
            world.Step();
            if (stepped) stepped();
            if (i % 12 == 0 && Phase() == phase) return true;
        }
        return false;
    }
};

// Kumanda bağıyla uçuş.
struct Remote : Flight {
    UavDataLink link{world, drone.Id()};
    DroneOperatorApi remote{link, "kumanda", {0, 0, 1.5}};

    explicit Remote(const StartState& start, const std::string& type = kType, std::shared_ptr<const EntityLibrary> library = Library())
        : Flight(start, type, std::move(library)) {
        remote.TakeFlight();
        remote.TakePayload();
        stepped = [this] { link.Step(); };
    }
    Ticket Ask(std::uint64_t ticket) {
        Run(0.5);
        return remote.Result(ticket);
    }
};

struct TunnelError {
    double lift = 0, power = 0, moment = 0;
};

TunnelError CompareWithTunnel(const std::vector<TunnelPoint>& points) {
    const MultirotorAero aero(*Library()->Entity(kType));
    const char* const order[] = {"on_sag", "on_sol", "arka_sag", "arka_sol"};
    double lift = 0, power = 0, moment = 0, lift_mean = 0, power_mean = 0;
    for (const TunnelPoint& p : points) {
        std::vector<DroneRotorState> rotors(4);
        std::vector<DroneRotorLoad> loads(4);
        const std::vector<double> heights(4, 1000);
        for (int k = 0; k < 4; ++k)
            for (std::size_t i = 0; i < 4; ++i)
                if (aero.rotors[i].name == order[k]) rotors[i].speed = p.rpm[k] * 2 * kPi / 60;
        const double pitch = DegToRad(p.pitch);
        const MultirotorFlow flow{{p.speed * std::cos(pitch), 0, -p.speed * std::sin(pitch)}, {}, p.density};
        MultirotorLoads air;
        for (int i = 0; i < 20; ++i) air = DroneRotorLoads(aero, flow, rotors, loads, heights, nullptr, nullptr, 0.001);  // aşağı akım otursun
        const MultirotorLoads body = DroneBodyLoads(aero, flow);
        const Vec3 force = air.force + body.force, at_plane = air.moment + body.moment - Cross(aero.body_at, force);
        double electric = 0;
        for (std::size_t i = 0; i < 4; ++i) {
            const DroneMotorModel& m = aero.rotors[i].motor;
            if (rotors[i].speed < 1) continue;
            const double current = m.idle_current + m.current_per_speed * rotors[i].speed + loads[i].torque / m.torque_constant;
            electric += current * (current * m.resistance + m.torque_constant * rotors[i].speed) / m.driver_efficiency;
        }
        lift += std::pow(force.z - p.lift, 2);
        power += std::pow(electric - p.power, 2);
        moment += std::pow(-at_plane.y - p.pitch_moment, 2);
        lift_mean += p.lift;
        power_mean += p.power;
    }
    const double n = static_cast<double>(points.size());
    return {std::sqrt(lift / n) / (lift_mean / n), std::sqrt(power / n) / (power_mean / n), std::sqrt(moment / n)};
}

// Phantom 3 parçalarından kurulu, çevreye eşit dizilmiş n rotorlu drone.
std::string RingDrone(int count, double arm) {
    std::string rotors;
    for (int i = 0; i < count; ++i) {
        const double angle = 2 * kPi * (i + 0.5) / count;
        rotors += std::string(i ? "," : "") + R"({"name": "r)" + std::to_string(i) + R"(", "at_m": [)" + std::to_string(arm * std::cos(angle)) + "," +
                  std::to_string(arm * std::sin(angle)) + R"(, 0.04], "spin": ")" + (i % 2 ? "ccw" : "cw") + R"(", "rotor": "p3_9in4", "motor": "p3_motor"})";
    }
    return R"({"id": "halka", "extends": "phantom3_adv", "display_name": "x", "mass_kg": 1.5, "inertia_kgm2": [0.03, 0.03, 0.05],
        "remove": ["rotors.on_sag", "rotors.on_sol", "rotors.arka_sag", "rotors.arka_sol"], "rotors": [)" + rotors + "]}";
}

}  // namespace

// Rotor, motor, gövde ----------------------------------------------------------------------------------------------------------

TEST_CASE("itki, güç ve yunuslama momenti NASA ölçümlerine uyar") {
    for (const auto& [name, points] : {std::pair{"askıda", &kHover}, std::pair{"6 m/s", &kForward6}, std::pair{"13 m/s", &kForward13}}) {
        CAPTURE(name);
        const TunnelError error = CompareWithTunnel(*points);
        CHECK(error.lift < 0.10);
        CHECK(error.power < 0.10);
        CHECK(error.moment < 0.12);
        std::printf("  NASA %s, %zu nokta: itki %%%.1f, güç %%%.1f, yunuslama %.2f N·m\n", name, points->size(), 100 * error.lift, 100 * error.power, error.moment);
    }
}

TEST_CASE("güç ve süre: askıda, yavaş ve hızlı uçuşta") {
    struct Row { double speed, power, minutes; };  // Design.md 12.3
    for (const Row row : {Row{0, 198, 20}, Row{9, 155, 26}, Row{16, 217, 0}}) {
        CAPTURE(row.speed);
        Flight flight(Airborne(50));
        flight.Send("stick_forward", row.speed / 16);
        flight.Run(15);
        double power = 0;
        flight.Run(5, [&] { power += flight.Value("power") / 600; });
        CHECK(flight.GroundSpeed() == Approx(row.speed).epsilon(0.03).scale(5));
        CHECK(power == Approx(row.power).epsilon(0.05));
        if (row.minutes > 0) CHECK(flight.Value("remaining_time") / 60 == Approx(row.minutes).epsilon(0.05));
    }
}

TEST_CASE("yavaş uçuşta pil 23 dakikaya yakın dayanır") {
    Flight flight(Airborne(50));
    flight.Send("flight_mode", 0, "F");
    REQUIRE(flight.Send("orbit", 0, R"({"center": [0, 40], "radius": 40, "speed": 4})"));
    double minutes = 0;
    while (flight.Value("battery") > 0.5 && minutes < 40) {
        if (flight.Value("return_countdown") > 0) flight.Send("return_home", 0);
        if (flight.Phase() == "inis") flight.Send("stick_throttle", 1);  // kritik pilde gaz yukarıda yükseklik korunur
        flight.Run(1);
        minutes += 1.0 / 60;
    }
    CHECK(minutes == Approx(23).epsilon(0.15));
    std::printf("  Pil bitene kadar yavaş uçuş: %.1f dakika\n", minutes);
}

TEST_CASE("300 g ek yük askı süresini yaklaşık dörtte bir kısaltır") {
    TempData extra;
    extra.Write("equipment/yuk_300g.json", R"({"id": "yuk_300g", "type": "cargo", "display_name": "x", "mass_kg": 0.3})");
    extra.Write("entities/yuklu.json", R"({"id": "yuklu", "extends": "phantom3_adv", "display_name": "x",
        "mounts": [{"name": "yuk", "at_m": [0, 0, -0.03], "max_mass_kg": 0.5, "accepts": ["cargo"]}]})");
    Flight empty(kParked), loaded(kParked, "yuklu", With(extra));
    REQUIRE(loaded.drone.Attach("yuk", "yuk_300g"));
    for (Flight* flight : {&empty, &loaded}) {
        flight->Send("auto_takeoff", 1);
        REQUIRE(flight->Until("kollar", 10));
        flight->Run(25);
    }
    CHECK(loaded.Value("mass") == Approx(1.58));
    CHECK(loaded.Value("remaining_time") / empty.Value("remaining_time") == Approx(0.75).epsilon(0.08));
    CHECK(loaded.Value("true_height") == Approx(1.2).epsilon(0.25));
}

TEST_CASE("yer etkisi: yere yakın askı daha az güç ister") {
    const auto power = [](double height) {
        Flight flight(Airborne(height));
        flight.Run(6);
        double sum = 0;
        flight.Run(3, [&] { sum += flight.Value("power") / 360; });
        return sum;
    };
    const double near_ground = power(0.46), away = power(10);  // ayaklar yerden 30 cm yukarıda
    CHECK(near_ground < away - 0.5);
    CHECK(near_ground > 0.9 * away);
}

// Kontrolcü ve kollar ------------------------------------------------------------------------------------------------------------

TEST_CASE("sakin havada yerinde asılı kalır: ±1,5 m yatay, ±0,5 m dikey") {
    Flight flight(Airborne(20));
    flight.Run(3);
    const Vec3 start = flight.Now().position;
    double side = 0, height = 0;
    flight.Run(180, [&] {
        const Vec3 off = flight.Now().position - start;
        side = std::max(side, std::hypot(off.x, off.y));
        height = std::max(height, std::abs(off.z));
    });
    CHECK(side < 1.5);
    CHECK(height < 0.5);
    std::printf("  3 dakika askıda: en çok %.2f m yatay, %.2f m dikey kaydı\n", side, height);
}

TEST_CASE("tam kol yayımlanan hızları verir, bırakınca durur") {
    Flight flight(Airborne(60));
    flight.Send("stick_forward", 1);
    flight.Run(12);
    CHECK(flight.Now().velocity.x == Approx(16).epsilon(0.03));
    double tilt = 0;
    const double from = flight.Now().position.x;
    flight.Send("stick_forward", 0);
    flight.Run(8, [&] { tilt = std::max(tilt, std::abs(flight.Now().PitchDeg())); });
    CHECK(flight.GroundSpeed() < 0.3);
    CHECK(tilt < 40);
    std::printf("  16 m/s'den durma: %.0f m, en çok %.0f derece eğim\n", flight.Now().position.x - from, tilt);

    flight.Send("stick_right", 1);
    flight.Run(10);
    CHECK(flight.Now().velocity.y == Approx(-16).epsilon(0.03));  // sağ, dünyada y'nin eksi yönü
    flight.Send("stick_right", 0);
    flight.Run(5);

    double fastest = 0;
    flight.Send("stick_throttle", 1);
    flight.Run(4, [&] { fastest = std::max(fastest, flight.Now().velocity.z); });
    CHECK(flight.Now().velocity.z == Approx(5).epsilon(0.03));
    CHECK(fastest < 5.3);
    flight.Send("stick_throttle", -1);
    fastest = 0;
    flight.Run(6, [&] { fastest = std::min(fastest, flight.Now().velocity.z); });
    CHECK(flight.Now().velocity.z == Approx(-3).epsilon(0.05));
    CHECK(fastest > -3.5);

    flight.Send("stick_throttle", 0);
    flight.Send("stick_yaw", 1);
    flight.Run(3);
    CHECK(-RadToDeg(flight.Now().angular_velocity.z) == Approx(150).epsilon(0.05));  // sağa
    const double height = flight.Now().position.z;
    flight.Send("stick_yaw", 0);
    flight.Run(3);
    CHECK(std::abs(flight.Now().angular_velocity.z) < 0.02);
    CHECK(std::abs(flight.Now().position.z - height) < 1);
}

TEST_CASE("P kipi 8 m/s ani rüzgârda yerini tutar, A kipi sürüklenir") {
    for (const bool hold : {true, false}) {
        CAPTURE(hold);
        Flight flight(Airborne(30));
        REQUIRE(flight.Send("flight_mode", 0, hold ? "P" : "A"));
        flight.Run(4);
        const Vec3 start = flight.Now().position;
        double reached = 0, tilt = 0;
        flight.world.SetWind({8, 0, 0});
        flight.Run(10, [&] {
            reached = std::max(reached, flight.Now().position.x - start.x);
            tilt = std::max(tilt, std::abs(flight.Now().PitchDeg()));
        });
        CHECK(std::abs(flight.Now().position.z - start.z) < 1);
        if (hold) {
            CHECK(reached < 2.5);
            CHECK(std::abs(flight.Now().position.x - start.x) < 0.5);
            CHECK(flight.Now().PitchDeg() == Approx(10).epsilon(0.1));  // güneyden esen rüzgâra karşı geriye eğik
        } else {
            CHECK(reached > 40);
        }
        std::printf("  %s kipi, 8 m/s rüzgâr: 10 saniyede en çok %.1f m, %.0f derece\n", hold ? "P" : "A", reached, tilt);
    }
}

TEST_CASE("A kipinde kol eğimdir, en çok 35 derece") {
    Flight flight(Airborne(50));
    flight.Send("flight_mode", 0, "A");
    flight.Send("stick_forward", 1);
    flight.Run(10);
    CHECK(flight.Now().PitchDeg() == Approx(-34).epsilon(0.04));  // istek 35; hava momentinin payı kalır
    CHECK(flight.GroundSpeed() == Approx(18).epsilon(0.05));  // Design.md 12.3
    CHECK(flight.Now().position.z == Approx(50).epsilon(0.03));
}

TEST_CASE("kalkış, iniş ve motorlar") {
    Flight flight(kParked);
    CHECK(flight.Phase() == "kapali");
    CHECK_FALSE(flight.Send("return_home", 1));
    CHECK_FALSE(flight.Send("auto_land", 1));
    flight.Send("stick_throttle", 1);
    flight.Run(1);
    CHECK(flight.Value("true_height") < 0.01);  // motor çalışmadan gaz işlemez
    flight.Send("stick_throttle", 0);

    REQUIRE(flight.Send("auto_takeoff", 1));
    REQUIRE(flight.Until("kollar", 10));
    flight.Run(3);
    CHECK(flight.Value("true_height") == Approx(1.2).epsilon(0.25));
    CHECK_FALSE(flight.Send("motors", 0));  // havada onaysız durmaz

    REQUIRE(flight.Send("auto_land", 1));
    REQUIRE(flight.Until("kapali", 15));
    CHECK(flight.Now().on_ground);
    CHECK(flight.Value("impact_speed") < 0.8);
    CHECK(flight.Value("structure_contact") == 0);

    // Elle: motor, gaz yukarı, sonra gaz aşağı; yerde aşağıda tutunca motorlar durur.
    REQUIRE(flight.Send("motors", 1));
    flight.Run(1);
    CHECK(flight.Phase() == "rolanti");
    CHECK(flight.Now().on_ground);
    flight.Send("stick_throttle", 0.5);
    flight.Run(3);
    CHECK(flight.Value("true_height") > 3);
    flight.Send("stick_throttle", -0.4);
    CHECK(flight.Until("rolanti", 20));
    flight.Send("stick_throttle", -1);
    CHECK(flight.Until("kapali", 5));
}

TEST_CASE("eğimli yere iner ve durur") {
    Flight flight(Airborne(5));
    flight.world.SetTerrain(std::make_shared<PlaneTerrain>(0.15, 0));
    flight.Run(1);
    flight.Send("auto_land", 1);
    REQUIRE(flight.Until("kapali", 30));
    flight.Run(2);
    CHECK(Norm(flight.Now().velocity) < 0.02);
    CHECK(flight.Now().PitchDeg() == Approx(RadToDeg(std::atan(0.15))).epsilon(0.1));
}

TEST_CASE("yükseklik ve uzaklık sınırı") {
    Flight flight(Airborne(10));
    REQUIRE(flight.Send("max_altitude", 15));
    REQUIRE(flight.Send("max_radius", 40));
    CHECK_FALSE(flight.Send("max_altitude", 900));
    CHECK_FALSE(flight.Send("return_altitude", 10));  // en az 20 m
    flight.Send("stick_throttle", 1);
    flight.Send("stick_forward", 1);
    double top = 0, reached = 0;
    flight.Run(25, [&] {
        top = std::max(top, flight.Now().position.z);
        reached = std::max(reached, flight.GroundSpeed() > 0 ? std::hypot(flight.Now().position.x, flight.Now().position.y) : 0);
    });
    CHECK(top < 26);  // ev noktası 10 m'deydi
    CHECK(top > 24);
    CHECK(reached < 43);
    CHECK(reached > 36);
}

// Sensörler -----------------------------------------------------------------------------------------------------------------------

TEST_CASE("uydu alıcısı bozulunca A davranışına geçer") {
    Flight flight(Airborne(30));
    flight.Run(3);
    CHECK(flight.Text("flight_mode") == "P");
    CHECK(flight.Value("satellites") > 10);
    flight.world.SetWind({5, 0, 0});
    flight.Run(3);
    const double before = flight.Now().position.x;
    flight.drone.SetFault("ust", true);
    flight.Run(10);
    CHECK(flight.Text("flight_mode") == "A");
    CHECK(flight.Text("selected_mode") == "P");
    CHECK(flight.Value("warning_position") == 1);
    CHECK(flight.Value("satellites") == 0);
    CHECK(flight.Now().position.x - before > 15);  // rüzgârla sürüklenir
    CHECK(flight.Now().position.z == Approx(30).epsilon(0.03));
    CHECK_FALSE(flight.Send("return_home", 1));

    flight.drone.SetFault("ust", false);
    flight.Send("ust.power", 1);
    flight.Run(6);
    CHECK(flight.Text("flight_mode") == "P");
    CHECK(flight.GroundSpeed() < 0.5);
}

TEST_CASE("alt görüş sensörü 0,3-3 m arasında uydusuz da yer tutar") {
    for (const double height : {2.0, 6.0}) {
        CAPTURE(height);
        Flight flight(Airborne(height));
        flight.drone.Detach("ust");
        flight.Run(3);
        const Vec3 start = flight.Now().position;
        flight.world.SetWind({3, 0, 0});
        flight.Run(12);
        const double moved = std::hypot(flight.Now().position.x - start.x, flight.Now().position.y - start.y);
        if (height < 3) CHECK(moved < 0.5);
        else CHECK(moved > 8);
        CHECK((flight.Text("flight_mode") == "P") == (height < 3));
    }
}

TEST_CASE("pusulasız uydu konumu kullanılmaz") {
    Flight flight(Airborne(30));
    flight.Run(1);
    REQUIRE(flight.drone.Detach("ayak"));
    flight.Run(1);
    CHECK(flight.Text("flight_mode") == "A");
}

TEST_CASE("barometresiz gaz kolu itkidir, drone yine uçar") {
    Flight flight(Airborne(30));
    flight.drone.Detach("govde_ici");
    flight.Run(3);
    CHECK(std::abs(flight.Now().velocity.z) < 1.5);
    flight.Send("stick_throttle", 0.5);
    flight.Run(3);
    CHECK(flight.Now().velocity.z > 2);
}

// Bağlantı, dönüş, pil ------------------------------------------------------------------------------------------------------------

TEST_CASE("bağlantı kesilince eve döner ve iner") {
    Remote flight(kParked);
    flight.remote.AutoTakeoff();
    REQUIRE(flight.Until("kollar", 10));
    flight.remote.SetSticks(0, 1, 0, 0);
    flight.Run(8);
    flight.remote.SetSticks(0, 0, 0, 0);
    flight.Run(4);
    CHECK(flight.Now().position.x > 60);
    REQUIRE(flight.Now().position.z < 5);

    flight.link.SetCut("kumanda", true);
    flight.Run(2.5);
    CHECK(flight.Phase() == "kollar");  // 3 saniye dolmadı
    double top = 0;
    flight.Run(1);
    CHECK(flight.Phase() == "donus_tirmanis");
    CHECK(flight.Text("automatic_reason") == "bağlantı");
    flight.Run(60, [&] { top = std::max(top, flight.Now().position.z); });
    CHECK(top == Approx(20).epsilon(0.08));
    CHECK(flight.Phase() == "kapali");
    CHECK(std::hypot(flight.Now().position.x, flight.Now().position.y) < 2.5);
    CHECK(flight.Value("impact_speed") < 0.8);
}

TEST_CASE("eve yakınken bağlantı kesilirse olduğu yerde iner") {
    Remote flight(kParked);
    flight.remote.AutoTakeoff();
    REQUIRE(flight.Until("kollar", 10));
    flight.remote.SetSticks(0, 0.4, 0, 0);
    flight.Run(2);
    flight.remote.SetSticks(0, 0, 0, 0);
    flight.Run(4);
    const double x = flight.Now().position.x;
    REQUIRE(x > 5);
    REQUIRE(x < 20);
    flight.link.SetCut("kumanda", true);
    CHECK(flight.Until("kapali", 20));
    CHECK(flight.Now().position.x == Approx(x).epsilon(0.1));
}

TEST_CASE("menzil dışına çıkınca kendiliğinden döner") {
    TempData extra;
    extra.Write("entities/kisa.json", R"({"id": "kisa", "extends": "phantom3_adv", "display_name": "x",
        "data_links": [{"name": "kumanda", "latency_s": 0.05, "range_m": 100}]})");
    Remote flight(Airborne(30), "kisa", With(extra));
    flight.remote.SetSticks(0, 1, 0, 0);
    double reached = 0;
    flight.Run(18, [&] { reached = std::max(reached, flight.Now().position.x); });
    CHECK(reached > 100);
    CHECK(reached < 190);
    CHECK(flight.Now().velocity.x < 0);  // bağ geri gelse de dönüş sürer
    flight.remote.CancelReturnHome();
    flight.Run(3);
    CHECK((flight.Now().position.x > 98 || flight.Phase() == "kollar"));
}

TEST_CASE("pil düşükken 10 saniye içinde iptal edilmezse eve döner") {
    for (const bool cancel : {false, true}) {
        CAPTURE(cancel);
        Flight flight(Airborne(30, 0.31));
        flight.Send("stick_forward", 1);
        flight.Run(6);
        flight.Send("stick_forward", 0);
        while (flight.Value("warning_battery_low") == 0) flight.Run(0.5);
        flight.Run(5);
        CHECK(flight.Phase() == "kollar");
        CHECK(flight.Value("return_countdown") > 3);
        if (cancel) REQUIRE(flight.Send("return_home", 0));
        flight.Run(7);
        CHECK((flight.Phase() == "kollar") == cancel);
        if (!cancel) CHECK(flight.Text("automatic_reason") == "pil düşük");
    }
}

TEST_CASE("pil kritikken iner; gaz yukarıdayken yüksekliği korur") {
    Flight flight(Airborne(15, 0.105));
    REQUIRE(flight.Until("inis", 30));
    CHECK(flight.Text("automatic_reason") == "pil kritik");
    CHECK_FALSE(flight.Send("auto_land", 0));
    flight.Send("stick_throttle", 1);
    flight.Run(3);
    const double height = flight.Now().position.z;
    flight.Send("stick_right", 0.5);  // inilecek yer seçilir
    flight.Run(4);
    CHECK(flight.Now().position.z == Approx(height).epsilon(0.1));
    CHECK(flight.Now().position.y < -3);
    flight.Send("stick_right", 0);
    flight.Send("stick_throttle", 0);
    CHECK(flight.Until("kapali", 40));
    CHECK(flight.Value("structure_contact") == 0);
}

TEST_CASE("pil: gerilim boşaldıkça düşer, soğukta kapasite azalır, söküldüğünde güç kesilir") {
    Flight full(Airborne(20)), low(Airborne(20, 0.3)), cold(Airborne(20));
    cold.world.SetTemperatureOffset(-25);  // yaklaşık -10 °C
    for (Flight* f : {&full, &low, &cold}) f->Run(20);
    CHECK(full.Value("battery_voltage") == Approx(16.6).epsilon(0.02));
    CHECK(low.Value("battery_voltage") < full.Value("battery_voltage") - 1.5);
    CHECK(cold.Value("remaining_time") < 0.8 * full.Value("remaining_time"));

    REQUIRE(full.drone.Detach("pil_yuvasi"));
    full.Run(1);
    CHECK(full.Value("power") == 0);
    CHECK(full.Now().velocity.z < -5);
    CHECK(full.drone.Find("karin")->GetState() == SubsystemState::Off);  // gimbal elektriksiz kaldı
}

// Arızalar ------------------------------------------------------------------------------------------------------------------------

TEST_CASE("bir motor durunca dört rotorlu drone takla atıp düşer") {
    for (const char* part : {"motor_on_sag", "pervane_arka_sol"}) {
        CAPTURE(part);
        Flight flight(Airborne(30));
        flight.Run(2);
        const auto points = flight.drone.FaultPoints();
        REQUIRE(std::find(points.begin(), points.end(), part) != points.end());
        flight.drone.SetFault(part, true);
        double least = 1;
        flight.Run(1, [&] { least = std::min(least, flight.Now().orientation.ToMatrix().m[2][2]); });
        CHECK(least < 0.3);
        flight.Run(6);
        CHECK(flight.Value("true_height") < 1);
        CHECK(std::isfinite(flight.Now().position.z));
        CHECK(flight.Value("impact_speed") > 5);
        // Yerde durur; dönen pervaneler yere çarpıp kırılmıştır.
        flight.Run(5);
        CHECK(Norm(flight.Now().velocity) < 0.3);
    }
}

TEST_CASE("hızlı alçalmada girdap halkası: itki kaybı ve sarsıntı") {
    TempData extra;
    extra.Write("entities/hizli.json", R"({"id": "hizli", "extends": "phantom3_adv", "display_name": "x", "limits": {"descent_mps": 7}})");
    const auto shake = [&](const std::string& type) {
        Flight flight(Airborne(120), type, With(extra));
        flight.Send("stick_throttle", -1);
        flight.Run(5);
        double most = 0, vortex = 0;
        flight.Run(6, [&] {
            most = std::max(most, std::hypot(flight.Now().PitchDeg(), flight.Now().RollDeg()));
            vortex = std::max(vortex, flight.Value("vortex_ring"));
        });
        return std::pair{most, vortex};
    };
    const auto [calm, little] = shake(kType);
    const auto [rough, much] = shake("hizli");
    CHECK(calm < 1.5);
    CHECK(rough > 2 * calm);
    CHECK(much > 0.8);
    CHECK(little < 0.5);
    std::printf("  Alçalmada en çok eğim: 3 m/s'de %.1f, 7 m/s'de %.1f derece\n", calm, rough);
}

TEST_CASE("ters dönüp yere düşen drone motorlarını durdurur") {
    Flight flight(Airborne(3));
    flight.drone.SetFault("motor_on_sag", true);
    CHECK(flight.Until("kapali", 10));
    double turning = 0;
    flight.Run(6);
    for (const char* rotor : {"on_sag", "on_sol", "arka_sag", "arka_sol"}) turning += flight.Value(std::string("rotor.") + rotor + ".rpm");
    CHECK(turning < 300);
}

// Gimbal ve kamera -----------------------------------------------------------------------------------------------------------------

TEST_CASE("20 derece ani eğimde ufuk 1 dereceden az kayar") {
    Flight flight(Airborne(30));
    flight.Send("flight_mode", 0, "A");
    flight.Run(2);
    double horizon = 0, pitch = 0, tilt = 0;
    const auto watch = [&] {
        horizon = std::max(horizon, std::abs(flight.Value("karin.horizon")));
        pitch = std::max(pitch, std::abs(flight.Value("karin.pitch")));
        tilt = std::max(tilt, std::hypot(flight.Now().PitchDeg(), flight.Now().RollDeg()));
    };
    flight.Send("stick_right", 20.0 / 35);
    flight.Run(2, watch);
    flight.Send("stick_right", 0);
    flight.Send("stick_forward", 20.0 / 35);
    flight.Run(2, watch);
    CHECK(tilt > 19);
    CHECK(horizon < 1);
    CHECK(pitch < 1);
    std::printf("  Gimbal: 20 derece eğimde ufuk en çok %.2f derece kaydı\n", horizon);
}

TEST_CASE("gimbal ve kamera kumandaları") {
    Remote flight(Airborne(20));
    CHECK(flight.Ask(flight.remote.SetGimbalPitch(-90)).state == TicketState::Accepted);
    CHECK(flight.Value("karin.pitch") > -60);  // en çok 90°/s
    flight.Run(1);
    CHECK(flight.Value("karin.pitch") == Approx(-90).epsilon(0.01));
    flight.remote.SetGimbalRate(30);
    flight.Run(2);
    flight.remote.SetGimbalRate(0);
    flight.Run(1);
    CHECK(flight.Value("karin.pitch") == Approx(-30).epsilon(0.05));
    CHECK(flight.Ask(flight.remote.SetGimbalPitch(60)).state == TicketState::Rejected);

    flight.remote.TakePhoto();
    flight.remote.StartVideo();
    flight.Run(3);
    CHECK(flight.Ask(flight.remote.StopVideo()).state == TicketState::Accepted);
    CHECK(flight.Value("karin/kamera.photos") == 1);
    CHECK(flight.Value("karin/kamera.recorded_time") == Approx(3.4).epsilon(0.1));
    CHECK(flight.Value("karin/kamera.fov") == Approx(94));
    CHECK(flight.Ask(flight.remote.SetZoom(2)).state == TicketState::Rejected);  // bu kamerada yok

    // Gimbal sökülünce kamera da gider, kumandaları kalkar, drone uçmaya devam eder.
    REQUIRE(flight.drone.Detach("karin"));
    CHECK(flight.drone.Find("karin/kamera") == nullptr);
    CHECK(flight.Ask(flight.remote.TakePhoto()).state == TicketState::Rejected);
    flight.Run(5);
    CHECK(flight.Now().position.z == Approx(20).epsilon(0.03));
    CHECK(flight.Value("mass") == Approx(1.17));
}

// Akıllı uçuş ve genellik -----------------------------------------------------------------------------------------------------------

TEST_CASE("işlev kipi: rota, daire, izleme, burun yönü") {
    Remote flight(Airborne(20));
    CHECK(flight.Ask(flight.remote.OrbitPoint(20, 0, 20, 4)).state == TicketState::Rejected);  // önce F kipi
    CHECK(flight.Ask(flight.remote.SetFlightMode("F")).state == TicketState::Accepted);

    REQUIRE(flight.Ask(flight.remote.UploadRoute({{60, 0, 25, 8, {}}, {60, 40, 30, 8, 90.0}})).state == TicketState::Accepted);
    CHECK(flight.Ask(flight.remote.UploadRoute({{0, 0, 900, 8, {}}})).state == TicketState::Rejected);
    REQUIRE(flight.Ask(flight.remote.StartRoute()).state == TicketState::Accepted);
    flight.Run(3);
    flight.remote.PauseRoute();
    flight.Run(5);
    CHECK(flight.GroundSpeed() < 0.3);
    flight.remote.PauseRoute(false);
    flight.Run(22);
    CHECK(std::hypot(flight.Now().position.x - 60, flight.Now().position.y - 40) < 2);
    CHECK(flight.Now().position.z == Approx(30).epsilon(0.03));
    CHECK(flight.Now().HeadingDeg() == Approx(90).epsilon(0.03));

    REQUIRE(flight.Ask(flight.remote.OrbitPoint(60, 60, 20, 5)).state == TicketState::Accepted);
    flight.Run(10);
    double nearest = 1e9, farthest = 0;
    flight.Run(25, [&] {
        const double r = std::hypot(flight.Now().position.x - 60, flight.Now().position.y - 60);
        nearest = std::min(nearest, r);
        farthest = std::max(farthest, r);
    });
    CHECK(nearest > 18.5);
    CHECK(farthest < 21.5);
    CHECK(flight.GroundSpeed() == Approx(5).epsilon(0.08));
    CHECK(flight.Ask(flight.remote.OrbitPoint(60, 60, 5, 15)).state == TicketState::Rejected);

    // Operatör yürür, drone aynı mesafeden izler.
    const Vec3 offset = flight.Now().position - flight.remote.Position();
    for (int i = 0; i < 40; ++i) {
        flight.remote.MoveTo({0.35 * i, 0, 1.5});
        flight.remote.FollowOperator();
        flight.Run(0.25);
    }
    flight.Run(3);
    const Vec3 after = flight.Now().position - flight.remote.Position();
    CHECK(std::hypot(after.x - offset.x, after.y - offset.y) < 2.5);

    // Burun yönünden bağımsız kumanda.
    flight.remote.SetFlightMode("F");
    flight.Run(2);
    REQUIRE(flight.Ask(flight.remote.SetHeadingReference("sabit")).state == TicketState::Accepted);
    const double heading = DegToRad(flight.Now().HeadingDeg());
    flight.remote.SetSticks(0, 0, 0.5, 0);
    flight.Run(1.2);
    flight.remote.SetSticks(0, 0.5, 0, 0);
    flight.Run(5);
    const Vec3 v = flight.Now().velocity;
    CHECK(v.x * std::cos(heading) - v.y * std::sin(heading) == Approx(8).epsilon(0.08));
}

TEST_CASE("noktaya gitme yalnızca destekleyen tipte") {
    TempData extra;
    extra.Write("entities/yeni.json", R"({"id": "yeni", "extends": "phantom3_adv", "display_name": "x", "functions": ["go_to"]})");
    Remote old(Airborne(20)), recent(Airborne(20), "yeni", With(extra));
    for (Remote* flight : {&old, &recent}) flight->Ask(flight->remote.SetFlightMode("F"));
    CHECK(old.Ask(old.remote.GoToPoint(30, 10, 25, 6)).state == TicketState::Rejected);
    CHECK(recent.Ask(recent.remote.GoToPoint(30, 10, 25, 6)).state == TicketState::Accepted);
    recent.Run(14);
    CHECK(std::hypot(recent.Now().position.x - 30, recent.Now().position.y - 10) < 2);
    CHECK(recent.Ask(recent.remote.GoToAltitude(40)).state == TicketState::Accepted);
    recent.Run(10);
    CHECK(recent.Now().position.z == Approx(40).epsilon(0.03));
    CHECK(std::hypot(recent.Now().position.x - 30, recent.Now().position.y - 10) < 2);
    CHECK(recent.Ask(recent.remote.UploadRoute({{1, 1, 30, 5, {}}})).state == TicketState::Rejected);
}

TEST_CASE("6 ve 8 rotor yalnızca farklı veriyle uçar") {
    for (const int count : {6, 8}) {
        CAPTURE(count);
        TempData extra;
        extra.Write("entities/halka.json", RingDrone(count, 0.33));
        Flight flight(Airborne(30), "halka", With(extra));
        flight.Send("stick_forward", 0.5);
        flight.Send("stick_yaw", 0.2);
        flight.Run(3);
        flight.Send("stick_forward", 0);
        flight.Send("stick_yaw", 0);
        flight.Run(5);
        CHECK(flight.GroundSpeed() < 0.3);
        CHECK(flight.Now().position.z == Approx(30).epsilon(0.03));
        CHECK(std::hypot(flight.Now().PitchDeg(), flight.Now().RollDeg()) < 2);

        // Dört rotorlunun tersine bir motoru durunca havada kalır.
        flight.drone.SetFault("motor_r1", true);
        flight.Run(10);
        CHECK(flight.Now().position.z > 25);
        CHECK(flight.Now().orientation.ToMatrix().m[2][2] > 0.95);
    }
}

TEST_CASE("aynı başlangıç aynı sonucu verir") {
    const auto fly = [] {
        Flight flight(Airborne(60));
        flight.world.SetWind({4, 2, 0});
        flight.Send("stick_throttle", -1);
        flight.Send("stick_right", 0.7);
        flight.Run(12);
        return flight.Now().position;
    };
    CHECK(Norm(fly() - fly()) == 0);
}

TEST_CASE("500 drone'un bir saniyesi") {
    World world(Library());
    world.SetTerrain(std::make_shared<PlaneTerrain>());
    for (int i = 0; i < 500; ++i) world.Spawn(kType, "", {{5.0 * (i % 25), 5.0 * (i / 25), 20}, 0, 0, true, 1});
    world.Step();
    const auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < 120; ++i) world.Step();
    const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    std::printf("  500 Phantom 3, 1 saniyelik uçuş: %.2f s (tek iş parçacığı, kontrolcü ve pil dahil)\n", seconds);
    CHECK(seconds < 15);
}
