// Kütüphane türleri: hepsi yalnızca veriyle gelir, hepsi kullanılır ve yayımlanan azami hızını verir.
// Türler ve beklentiler tests/kutuphane.json'dadır (tools/veri/kutuphane/uret.py yazar); burada tür adı geçmez.
#define _CRT_SECURE_NO_WARNINGS  // getenv
#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <functional>
#include <future>
#include <thread>
#include <vector>

#include "simcore/driver_api.h"
#include "simcore/helicopter_pilot.h"
#include "simcore/json.h"
#include "simcore/pilot_api.h"
#include "simcore/uav_operator_api.h"
#include "simcore/world.h"
#include "support.h"

using namespace simcore;
using namespace test;
using doctest::Approx;

namespace {

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData()});
    return library;
}

struct Expected {
    std::string id, kind;
    double altitude = 0, speed = 0, stall = 0, stall_flaps = 0, cruise = 0, corner = 200;
    bool flaps = false;
};

std::vector<Expected> Types(const std::string& kind) {
    std::ifstream file(ShippedData().parent_path() / "tests/kutuphane.json");
    const char* only = std::getenv("SIMCORE_TUR");  // elle denemede tek tür
    std::vector<Expected> out;
    for (const Json& row : Json::parse(file))
        if (row.at("kind") == kind && (!only || row.at("id") == only))
            out.push_back({row.at("id"), kind, row.at("altitude_m"), row.at("speed_mps"), row.value("stall_mps", 0.0), row.value("stall_flaps_mps", 0.0), row.value("cruise_mps", 0.65 * row.at("speed_mps").get<double>()), row.value("corner_m", 200.0), row.value("flaps", false)});
    return out;
}

// Her tür kendi dünyasında, ayrı iş parçacığında; ölçümler sonra tek yerde denetlenir.
template <class Result>
std::vector<std::pair<Expected, Result>> ForAll(const std::string& kind, const std::function<Result(const Expected&)>& run) {
    const std::vector<Expected> types = Types(kind);
    std::vector<std::pair<Expected, Result>> out(types.size());
    std::atomic<std::size_t> next{0};
    std::vector<std::future<void>> workers;
    Library();
    for (unsigned w = 0; w < std::max(2u, std::thread::hardware_concurrency() / 2); ++w)
        workers.push_back(std::async(std::launch::async, [&] {
            for (std::size_t i; (i = next++) < types.size();) out[i] = {types[i], run(types[i])};
        }));
    for (auto& worker : workers) worker.get();
    return out;
}

// SIMCORE_IZ yazılıysa uçuş iki saniyede bir ekrana dökülür.
bool Tracing() {
    static const bool on = std::getenv("SIMCORE_IZ") != nullptr;
    return on;
}
void Trace(const StatePacket& now) {
    std::printf("%6.1f x %7.0f y %6.0f z %6.1f", static_cast<double>(now.step) * World::kStep, now.state.position.x, now.state.position.y, now.state.position.z);
    for (const char* name : {"airspeed", "speed", "pitch", "roll", "heading", "alpha", "beta", "vertical_speed", "engine_rpm", "surface.elevator", "surface.aileron", "surface.rudder", "flaps", "structure_contact", "torque", "rotor_speed", "indicated_airspeed", "collective_position"})
        if (now.Find(name)) std::printf(" %s %.2f", name, now.Value(name));
    std::printf("\n");
}

struct Trip {
    World world{Library()};
    Entity& entity;

    Trip(const std::string& type, const StartState& start) : entity(world.Get(world.Spawn(type, "", start))) { world.Step(); }
    double Value(const char* name) const { return entity.Packet().Value(name); }
    // Saniyede 20 kez kumanda verir; done true dönünce veya süre dolunca biter.
    bool Until(double seconds, const std::function<bool(const StatePacket&, double)>& done) {
        constexpr int kEvery = 6;
        for (int i = 0; i * kEvery < std::lround(seconds * 120); ++i) {
            const StatePacket now = entity.Packet();
            if (Tracing() && i % 40 == 0) Trace(now);
            if (done(now, kEvery * World::kStep)) return true;
            for (int k = 0; k < kEvery; ++k) world.Step();
        }
        return false;
    }
};

// Uçak -------------------------------------------------------------------------------------------------------------------
struct PlaneTrip {
    bool trimmed = false, structure = false, took_off = false, levelled = false, turned = false, landed = false;
    double throttle = 0, creep = 0, liftoff = 0, run = 0, height_error = 0, largest_bank = 0, sink = 0, stop = 0, rest_pitch = 0;
};

class PlanePilot {
public:
    explicit PlanePilot(Entity& plane) : pilot(plane) {
        const Definition& d = plane.GetDefinition();
        if (d.At("control_law.type") == "g_command") g_ = d.At("control_law.g_command.g")[1].get<double>() - 1;
    }
    PilotApi pilot;
    double pedal = 0;

    void Attitude(const StatePacket& now, double pitch, double bank, double dt) { Elevator(now, pitch - now.Value("pitch"), bank, dt); }
    // Burun, istenen yol eğimi artı hücum açısıdır; hücum açısı süzülür ki yol hatası burnu sallamasın.
    void Path(const StatePacket& now, double climb, double bank, double dt) {
        const double airspeed = std::max(now.Value("airspeed"), 20.0);
        const double slope = RadToDeg(std::asin(std::clamp(climb / airspeed, -0.3, 0.3)));
        const double actual = RadToDeg(std::asin(std::clamp(now.Value("vertical_speed") / airspeed, -0.9, 0.9)));
        const double lift = now.Value("pitch") - actual;
        incidence_ = pathing_ ? incidence_ + (lift - incidence_) * dt / 2 : lift;
        pathing_ = true;
        Elevator(now, std::clamp(slope + incidence_ + 0.5 * (slope - actual) - now.Value("pitch"), -6.0, 6.0), bank, dt);
    }
    void Speed(const StatePacket& now, double speed, double dt) {
        const double error = speed - now.Value("airspeed");
        if (std::abs(error) < 12) power_ = std::clamp(power_ + 0.01 * error * dt, 0.0, 1.0);
        pilot.SetThrottle(std::clamp(power_ + 0.06 * error, 0.0, 1.0));
    }

private:
    // g komutlu uçakta lövye doğrudan yol eğiminin değişme hızıdır; ötekilerde yüzeydir, tutulan bölüm trimdir.
    void Elevator(const StatePacket& now, double error, double bank, double dt) {
        const double roll = std::clamp(0.02 * (bank - now.Value("roll")) - 0.012 * now.Value("roll_rate"), -0.6, 0.6);
        double pitch = 0;
        if (g_ > 0 && !now.state.on_ground) {
            pitch = 0.6 * DegToRad(error) * now.Value("airspeed") / (kGravity * g_) + (1 / std::cos(DegToRad(now.Value("roll"))) - 1) / g_;
        } else {
            hold_ = std::clamp(hold_ + 0.025 * error * dt, -0.8, 0.8);
            pitch = hold_ + 0.04 * error - 0.035 * now.Value("pitch_rate");
        }
        pilot.SetStick(std::clamp(pitch, -1.0, 1.0), roll, pedal);
    }
    double power_ = 0.4, hold_ = 0, g_ = 0, incidence_ = 0;
    bool pathing_ = false;
};

PlaneTrip FlyPlane(const Expected& type) {
    PlaneTrip out;
    {  // yayımlanan hızda düz uçuş ancak tam gazla sürer
        Trip fast(type.id, {{0, 0, type.altitude}, 0, type.speed, true});
        out.trimmed = fast.Value("trimmed") != 0;
        out.throttle = fast.Value("trim_throttle");
    }
    Trip trip(type.id, {{0, 0, 0}, 0, 0, true});
    PlanePilot hand(trip.entity);
    PilotApi& pilot = hand.pilot;
    trip.entity.Seat("pilot", 100);
    pilot.SetBrakes(1, 1);
    trip.Until(4, [](const StatePacket&, double) { return false; });
    const Vec3 rest = trip.entity.GetState().position;
    trip.Until(3, [](const StatePacket&, double) { return false; });
    out.creep = Norm(trip.entity.GetState().position - rest);

    const auto watch = [&](const StatePacket& now) { out.structure |= now.Value("structure_contact") != 0; };
    pilot.SetBrakes(0, 0);
    pilot.SetThrottle(1);
    if (type.flaps) pilot.SetFlaps(0.5);
    const double rotate = 1.1 * type.stall;
    out.took_off = trip.Until(240, [&](const StatePacket& now, double dt) {
        watch(now);
        const bool on_ground = now.state.on_ground;
        const double speed = now.Value("airspeed"), height = now.Value("radar_altitude");
        hand.pedal = on_ground ? std::clamp(-0.1 * std::remainder(now.Value("heading"), 360) - 0.05 * now.Value("yaw_rate"), -1.0, 1.0) : 0;
        if (speed > rotate) hand.Attitude(now, 8, 0, dt);
        else pilot.SetStick(0, 0, hand.pedal);
        if (!on_ground && out.liftoff == 0) out.liftoff = speed, out.run = now.state.position.x;
        if (height > 20) pilot.SetGear(false);
        if (height > 60 && speed > 1.25 * type.stall) pilot.SetFlaps(0);
        return height > 300;
    });
    if (!out.took_off) return out;
    const double cruise = 1.7 * type.stall;
    trip.Until(60, [&](const StatePacket& now, double dt) {
        hand.Path(now, std::clamp(0.1 * (400 - now.Value("altitude")), -8.0, 8.0), 0, dt);
        hand.Speed(now, cruise, dt);
        return false;
    });
    out.height_error = std::abs(trip.Value("altitude") - 400);
    out.levelled = out.height_error < 20 && trip.Value("airspeed") > 1.4 * type.stall;
    const double heading = trip.Value("heading");
    out.turned = trip.Until(90, [&](const StatePacket& now, double dt) {
        hand.Path(now, std::clamp(0.1 * (400 - now.Value("altitude")), -8.0, 8.0), 25, dt);
        hand.Speed(now, cruise, dt);
        out.largest_bank = std::max(out.largest_bank, std::abs(now.Value("roll")));
        return std::abs(std::remainder(now.Value("heading") - heading, 360)) > 60;
    });
    const double course = trip.Value("heading"), approach = 1.3 * type.stall_flaps;
    double slowing = 0;
    out.landed = trip.Until(420, [&](const StatePacket& now, double dt) {
        watch(now);
        const double height = now.Value("radar_altitude"), speed = now.Value("airspeed");
        const double off = std::remainder(course - now.Value("heading"), 360);
        if (!now.state.on_ground) {
            slowing += dt;
            if (speed < 1.45 * type.stall) pilot.SetFlaps(1), pilot.SetGear(true);
            const double glide = speed > 1.15 * approach && slowing < 60 ? 0 : -approach * 0.052;
            hand.Path(now, std::max(glide, -0.7 - 0.14 * height), std::clamp(1.0 * off, -15.0, 15.0), dt);
            if (height > 6) hand.Speed(now, approach, dt);
            else pilot.SetThrottle(0);
            out.sink = -now.Value("vertical_speed");
            return false;
        }
        pilot.SetThrottle(0);
        pilot.SetSpeedbrake(true);
        pilot.SetStick(0, std::clamp(-0.02 * now.Value("roll"), -0.3, 0.3), std::clamp(0.1 * off - 0.05 * now.Value("yaw_rate"), -1.0, 1.0));
        pilot.SetBrakes(0.6, 0.6);
        return speed < 1;
    });
    trip.Until(5, [&](const StatePacket&, double) { pilot.SetBrakes(1, 1); return false; });
    out.stop = Norm(trip.entity.GetState().velocity);
    out.rest_pitch = trip.Value("pitch");
    return out;
}

// Helikopter ----------------------------------------------------------------------------------------------------------------
struct RotorTrip {
    bool trimmed = false, structure = false, landed = false;
    double torque = 0, creep = 0, drift = 0, height = 0, speed = 0, altitude = 0, tilt = 0, sink = 0, margin = 0;
};

RotorTrip FlyRotor(const Expected& type) {
    RotorTrip out;
    {
        Trip fast(type.id, {{0, 0, type.altitude}, 0, type.speed, true});
        out.trimmed = fast.Value("trimmed") != 0;
        out.torque = fast.Value("torque");
    }
    Trip trip(type.id, {{0, 0, 0}, 0, 0, true});
    trip.entity.Seat("pilot", 100);
    HelicopterPilot pilot(trip.entity);
    const auto run = [&](double seconds, const std::function<bool()>& done) {
        for (int i = 0; i < std::lround(seconds * 120); ++i) {
            pilot.Update(World::kStep);
            trip.world.Step();
            if (i % 12) continue;
            const StatePacket now = trip.entity.Packet();
            if (Tracing() && i % 240 == 0) Trace(now);
            out.structure |= now.Value("structure_contact") != 0;
            out.tilt = std::max({out.tilt, std::abs(now.Value("roll")), std::abs(now.Value("pitch"))});
            if (!now.state.on_ground) out.sink = -now.Value("vertical_speed");
            if (done()) return true;
        }
        return false;
    };
    run(3, [] { return false; });
    const Vec3 rest = trip.entity.GetState().position;
    run(3, [] { return false; });
    out.creep = Norm(trip.entity.GetState().position - rest);
    pilot.Hover(15);
    run(30, [] { return false; });
    const Vec3 hover = trip.entity.GetState().position;
    out.height = trip.Value("radar_altitude");
    out.margin = trip.Value("hover_power_margin");
    run(10, [] { return false; });
    const Vec3 later = trip.entity.GetState().position;
    out.drift = std::hypot(later.x - hover.x, later.y - hover.y);
    pilot.Cruise(0.7 * type.speed, 150, 60);
    run(80, [] { return false; });
    out.speed = trip.Value("indicated_airspeed") / (0.7 * type.speed);
    out.altitude = trip.Value("altitude");
    pilot.Land();
    out.landed = run(150, [&] { return trip.entity.GetState().on_ground && Norm(trip.entity.GetState().velocity) < 0.05; });
    return out;
}

// Kara araçları ---------------------------------------------------------------------------------------------------------------
struct RoadTrip {
    double creep = 0, fastest = 0, half_time = 0, stop = 0, sideways = 0, largest_roll = 0, turn = 0, slide = 0;
    double grip_ratio = 0, theory_ratio = 0;  // paletli: dönüşün kaymasız dönüşe oranı, ölçülen ve kuramdaki
};

// Tam kayan palet kuramı: her tekerleğin altındaki sürtünme kaymaya karşıdır; toplam moment sıfırken dönüş oturur (Design.md 13.10).
double PivotRatio(const Definition& d, double centre) {
    double low = 0, high = 1;
    for (int i = 0; i < 40; ++i) {
        const double ratio = (low + high) / 2;
        double moment = 0;
        for (const Json& axle : d.At("axles")) {
            const double b = axle.at("half_track_m"), x = axle.at("x_m").get<double>() - centre;
            const double along = b * (1 - ratio), across = x * ratio;  // palet hızı b, dönüş hızı ratio
            moment += (b * along - x * across) / std::hypot(along, across);
        }
        (moment > 0 ? low : high) = ratio;
    }
    return low;
}

RoadTrip Drive(const Expected& type) {
    RoadTrip out;
    Trip trip(type.id, {{0, 0, 0}, 0, 0, true});
    DriverApi driver(trip.entity);
    trip.entity.Seat("surucu", 100);
    const auto speed = [&] { return Norm(trip.entity.GetState().velocity); };
    const auto idle = [](const StatePacket&, double) { return false; };
    driver.SetDrive(0, 0, 0);
    driver.SetParkingBrake(true);
    trip.Until(3, idle);
    const Vec3 rest = trip.entity.GetState().position;
    trip.Until(3, idle);
    out.creep = Norm(trip.entity.GetState().position - rest);

    driver.SetDrive(0, 0, 1);
    driver.SetParkingBrake(false);
    driver.SetGear("D");
    trip.Until(1, idle);
    driver.SetDrive(0, 1, 0);
    double time = 0;
    trip.Until(110, [&](const StatePacket& now, double dt) {
        time += dt;
        driver.SetDrive(std::clamp(-0.02 * std::remainder(now.state.HeadingDeg(), 360), -0.1, 0.1), 1, 0);  // yan yana oturmayan yük arabayı çeker
        out.fastest = std::max(out.fastest, speed());
        if (out.half_time == 0 && speed() > 0.5 * type.speed) out.half_time = time;
        return speed() > 0.995 * type.speed;
    });
    out.sideways = std::abs(trip.entity.GetState().position.y) / trip.entity.GetState().position.x;
    // Hızda hafif direksiyon, sonra tam fren.
    driver.SetDrive(0.08, 0.5, 0);
    trip.Until(4, [&](const StatePacket& now, double) { out.largest_roll = std::max(out.largest_roll, std::abs(now.state.RollDeg())); return false; });
    driver.SetDrive(0, 0, 0);
    trip.Until(2, idle);
    const Vec3 from = trip.entity.GetState().position;
    const double before = speed();
    driver.SetDrive(0, 0, 1);
    trip.Until(40, [&](const StatePacket&, double) { return speed() < 0.05; });
    out.stop = before * before / (2 * Norm(trip.entity.GetState().position - from));  // ortalama yavaşlama

    if (type.kind == "tracked") {  // yerinde dönüş
        driver.SetGear("N");
        trip.Until(1, idle);
        driver.SetDrive(1, 1, 0);  // dönüşün gücü de motordan gelir
        trip.Until(4, idle);
        const double to_centre = trip.entity.GetDefinition().At("cg_m")[0];
        const auto middle = [&] { return trip.entity.GetState().position + trip.entity.GetState().orientation.ToMatrix() * Vec3{to_centre, 0, 0}; };
        const Vec3 centre = middle();
        const double heading = trip.entity.GetState().HeadingDeg();
        trip.Until(2, idle);
        out.turn = std::remainder(trip.entity.GetState().HeadingDeg() - heading, 360) / 2;
        out.slide = Norm(middle() - centre);
        const double half_track = trip.entity.GetDefinition().At("axles")[0].at("half_track_m"), track = 0.5 * (trip.Value("track.sol.speed") - trip.Value("track.sag.speed"));
        out.grip_ratio = DegToRad(out.turn) * half_track / track;
        out.theory_ratio = PivotRatio(trip.entity.GetDefinition(), to_centre);
    }
    return out;
}

// İnsansızlar -----------------------------------------------------------------------------------------------------------------
struct UavTrip {
    bool trimmed = false, routed = false, waited = false, landed = false, structure = false;
    double throttle = 0, nearest = 1e9, height = 0, off_centre = 0, creep = 0;
};

// Otomatik kalkış, iki köşeli rota, bekleme ve otomatik iniş: yer istasyonundan, pilotsuz.
UavTrip FlyUav(const Expected& type) {
    UavTrip out;
    {
        Trip fast(type.id, {{0, 0, type.altitude}, 0, type.speed, true});
        out.trimmed = fast.Value("trimmed") != 0;
        out.throttle = fast.Value("trim_throttle");
    }
    const RunwayInfo runway{0, 0, 0, 1500, 30, 0};
    Trip trip(type.id, {{30, 0, 0}, 0, 0, true});
    UavDataLink link(trip.world, trip.entity.Id());
    UavOperatorApi station(link, "us", {0, 0, 10});
    station.TakeFlight();
    const auto until = [&](const std::string& phase, double seconds) {
        for (int i = 0; i < std::lround(seconds * 120); ++i) {
            trip.world.Step();
            link.Step();
            if (i % 12) continue;
            const StatePacket now = trip.entity.Packet();
            if (Tracing() && i % 240 == 0) Trace(now);
            out.structure |= now.Value("structure_contact") != 0;
            if (now.state.on_ground) out.off_centre = std::max(out.off_centre, std::abs(now.state.position.y));
            out.nearest = std::min(out.nearest, std::hypot(now.state.position.x - 3000, now.state.position.y - 2500));
            if (now.Find("flight_phase")->text == phase) return true;
        }
        return false;
    };
    until("", 4);
    const Vec3 rest = trip.entity.GetState().position;
    until("", 2);
    out.creep = Norm(trip.entity.GetState().position - rest);
    const double cruise = type.cruise;
    station.UploadRoute({{3000, 0, 300, cruise}, {3000, 2500, 350, cruise}, {0, 2500, 350, cruise}});
    station.AutoTakeoff(runway);
    out.routed = until("rota", 90);
    out.waited = until("bekleme", 400);
    out.height = trip.Value("altitude");
    station.AutoLand(runway);
    out.landed = until("bekliyor", 700);
    return out;
}

struct DroneTrip {
    bool took_off = false, landed = false, structure = false;
    double hover = 0, drift = 0, fastest = 0, stopped = 0, tilt = 0;
};

DroneTrip FlyDrone(const Expected& type) {
    DroneTrip out;
    Trip trip(type.id, {{0, 0, 0}, 0, 0, false});
    const auto send = [&](const char* name, double value) { return static_cast<bool>(trip.entity.Send({name, value, ""})); };
    const auto phase = [&](const char* wanted, double seconds) {
        return trip.Until(seconds, [&](const StatePacket& now, double) { return now.Find("flight_phase")->text == wanted; });
    };
    const auto wait = [&](double seconds) {
        trip.Until(seconds, [&](const StatePacket& now, double) { out.tilt = std::max({out.tilt, std::abs(now.state.PitchDeg()), std::abs(now.state.RollDeg())}); return false; });
    };
    wait(1);
    out.took_off = send("auto_takeoff", 1) && phase("kollar", 10);
    wait(3);
    out.hover = trip.Value("true_height");
    send("stick_throttle", 1);
    wait(6);
    send("stick_throttle", 0);
    wait(6);
    const Vec3 at = trip.entity.GetState().position;
    wait(10);
    out.drift = Norm(trip.entity.GetState().position - at);
    send("stick_forward", 1);
    wait(12);
    out.fastest = trip.entity.GetState().velocity.x;
    send("stick_forward", 0);
    wait(8);
    out.stopped = Norm(trip.entity.GetState().velocity);
    send("auto_land", 1);
    out.landed = phase("kapali", 60);
    out.structure = trip.Value("structure_contact") != 0;
    return out;
}

}  // namespace

TEST_CASE("listedeki 70 tür yüklenir ve kaynağı yazılıdır") {
    std::size_t count = 0;
    for (const char* kind : {"plane", "helicopter", "uav", "drone", "tracked", "wheeled"})
        for (const Expected& type : Types(kind)) {
            CAPTURE(type.id);
            CHECK(Library()->Entity(type.id)->Warnings().empty());
            ++count;
        }
    if (!std::getenv("SIMCORE_TUR")) CHECK(count == 70);
}

TEST_CASE("uçaklar kalkar, düz uçar, döner ve iner; azami hızda tam gaz gerekir") {
    for (const auto& [type, trip] : ForAll<PlaneTrip>("plane", FlyPlane)) {
        CAPTURE(type.id);
        std::printf("  %-10s gaz %.3f kosu %5.0f m kalkis %5.1f m/s irtifa hatasi %4.1f yatis %4.1f dokunus %4.1f m/s %s%s%s%s%s\n", type.id.c_str(), trip.throttle, trip.run, trip.liftoff, trip.height_error, trip.largest_bank,
                    trip.sink, trip.took_off ? "" : "KALKAMADI ", trip.levelled ? "" : "DUZ UCAMADI ", trip.turned ? "" : "DONEMEDI ", trip.landed ? "" : "INEMEDI ", trip.structure ? "GOVDE DEGDI" : "");
        CHECK(trip.trimmed);
        CHECK(trip.throttle == Approx(1).epsilon(0.02));
        CHECK(trip.creep < 0.05);
        CHECK(trip.took_off);
        CHECK(trip.levelled);
        CHECK(trip.turned);
        CHECK(trip.largest_bank < 35);
        CHECK(trip.landed);
        CHECK(trip.sink < 3);
        CHECK(trip.stop < 0.05);
        CHECK(std::abs(trip.rest_pitch) < 4);  // frende geri yaylanıp kuyruğuna oturmaz
        CHECK_FALSE(trip.structure);
    }
}

TEST_CASE("helikopterler askıda durur, seyreder ve iner; azami hızda aktarma sınırını aşmaz") {
    for (const auto& [type, trip] : ForAll<RotorTrip>("helicopter", FlyRotor)) {
        CAPTURE(type.id);
        std::printf("  %-6s tork %%%.0f aski %.1f m kayma %.2f m guc payi %%%.0f hiz orani %.2f irtifa %.0f egim %.0f inis %.1f m/s %s%s\n", type.id.c_str(), trip.torque, trip.height, trip.drift, trip.margin, trip.speed,
                    trip.altitude, trip.tilt, trip.sink, trip.landed ? "" : "INEMEDI ", trip.structure ? "GOVDE DEGDI" : "");
        CHECK(trip.trimmed);
        CHECK(trip.torque < 101);
        CHECK(trip.creep < 0.05);
        CHECK(trip.margin > 5);
        CHECK(trip.height == Approx(15).epsilon(0.1));
        CHECK(trip.drift < 1);
        CHECK(trip.speed == Approx(1).epsilon(0.05));
        CHECK(trip.altitude == Approx(150).epsilon(0.05));
        CHECK(trip.tilt < 35);
        CHECK(trip.landed);
        CHECK(trip.sink < 1.5);
        CHECK_FALSE(trip.structure);
    }
}

TEST_CASE("tekerlekli araçlar azami hızına çıkar, kontrolde kalır ve durur") {
    for (const auto& [type, trip] : ForAll<RoadTrip>("wheeled", Drive)) {
        CAPTURE(type.id);
        std::printf("  %-12s en hizli %.1f / %.1f m/s yarisi %.1f s fren %.1f m/s2 yatis %.1f yana %%%.2f\n", type.id.c_str(), trip.fastest, type.speed, trip.half_time, trip.stop, trip.largest_roll, 100 * trip.sideways);
        CHECK(trip.creep < 0.02);
        CHECK(trip.fastest == Approx(type.speed).epsilon(0.05));
        CHECK(trip.half_time > 0);
        CHECK(trip.sideways < 0.01);
        CHECK(trip.largest_roll < 8);
        CHECK(trip.stop > 4);
    }
}

TEST_CASE("paletli araçlar azami hızına çıkar, durur ve yerinde döner") {
    for (const auto& [type, trip] : ForAll<RoadTrip>("tracked", Drive)) {
        CAPTURE(type.id);
        std::printf("  %-12s en hizli %.1f / %.1f m/s yarisi %.1f s fren %.1f m/s2 yerinde donus %.1f derece/s kayma %.2f m kaymasiza orani %.2f kuram %.2f\n", type.id.c_str(), trip.fastest, type.speed, trip.half_time, trip.stop, trip.turn, trip.slide,
                    trip.grip_ratio, trip.theory_ratio);
        CHECK(trip.creep < 0.02);
        CHECK(trip.fastest == Approx(type.speed).epsilon(0.05));
        CHECK(trip.half_time > 0);
        CHECK(trip.sideways < 0.01);
        CHECK(trip.largest_roll < 8);
        CHECK(trip.stop > 3.5);
        CHECK(trip.turn > 15);  // sağ direksiyon sağa döndürür
        CHECK(trip.turn < 40);
        CHECK(trip.slide < 0.3);
        CHECK(trip.grip_ratio == Approx(trip.theory_ratio).epsilon(0.08));
    }
}

TEST_CASE("insansız uçaklar istasyondan kalkar, rotayı uçar ve kendi iner") {
    for (const auto& [type, trip] : ForAll<UavTrip>("uav", FlyUav)) {
        CAPTURE(type.id);
        std::printf("  %-6s gaz %.3f koseye %.0f m irtifa %.0f m pist ortasindan %.1f m %s%s\n", type.id.c_str(), trip.throttle, trip.nearest, trip.height, trip.off_centre, trip.landed ? "" : "INEMEDI ", trip.structure ? "GOVDE DEGDI" : "");
        CHECK(trip.trimmed);
        CHECK(trip.throttle == Approx(1).epsilon(0.02));
        CHECK(trip.creep < 0.05);
        CHECK(trip.routed);
        CHECK(trip.waited);
        CHECK(trip.nearest < type.corner);
        CHECK(trip.height == Approx(350).epsilon(0.03));
        CHECK(trip.landed);
        CHECK(trip.off_centre < 8);
        CHECK_FALSE(trip.structure);
    }
}

TEST_CASE("drone'lar askıda durur, azami hızına çıkar ve iner") {
    for (const auto& [type, trip] : ForAll<DroneTrip>("drone", FlyDrone)) {
        CAPTURE(type.id);
        std::printf("  %-10s aski %.2f m kayma %.2f m en hizli %.1f / %.1f m/s egim %.0f\n", type.id.c_str(), trip.hover, trip.drift, trip.fastest, type.speed, trip.tilt);
        CHECK(trip.took_off);
        CHECK(trip.hover == Approx(1.2).epsilon(0.25));
        CHECK(trip.drift < 1.5);
        CHECK(trip.fastest == Approx(type.speed).epsilon(0.03));
        CHECK(trip.stopped < 0.3);
        CHECK(trip.tilt < 45);
        CHECK(trip.landed);
        CHECK_FALSE(trip.structure);
    }
}
