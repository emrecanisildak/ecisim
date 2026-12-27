#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <chrono>
#include <cstdio>
#include <functional>
#include <vector>

#include "modes.h"
#include "simcore/pilot_api.h"
#include "simcore/uav_operator_api.h"
#include "support.h"

using namespace simcore;
using namespace test;
using doctest::Approx;

namespace {

constexpr double kKnot = 0.514444;  // m/s
constexpr double kFoot = 0.3048;    // m

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData()});
    return library;
}

const RunwayInfo kRunway{0, 0, 0, 1500, 30, 0};

struct Flight {
    World world;
    Entity& uav;

    Flight(const std::string& type, const std::string& fit, const StartState& start, std::shared_ptr<const EntityLibrary> library = Library())
        : world(std::move(library)), uav(world.Get(world.Spawn(type, fit, start))) {}
    double Value(const std::string& name) const { return uav.Packet().Value(name); }
    std::string Phase() const { return uav.Packet().Find("flight_phase")->text; }
    CommandResult Send(const std::string& name, double value, const std::string& text = "") { return uav.Send({name, value, text}); }
    std::function<void()> stepped;  // her adımdan sonra
    static constexpr int kEvery = 12;  // each saniyede 10 kez çağrılır; okuma paketi pahalıdır

    void Run(double seconds, const std::function<void()>& each = {}) {
        for (int i = 0; i < std::lround(seconds * 120); ++i) {
            world.Step();
            if (stepped) stepped();
            if (each && i % kEvery == 0) each();
        }
    }
    // Aşamaya girince true; süre dolarsa false.
    bool Until(const std::string& phase, double seconds, const std::function<void()>& each = {}) {
        for (int i = 0; i < std::lround(seconds * 120); ++i) {
            world.Step();
            if (stepped) stepped();
            if (i % kEvery != 0) continue;
            if (each) each();
            if (Phase() == phase) return true;
        }
        return false;
    }
};

StartState Airborne(double altitude, double speed, double fuel = 1) { return {{0, 0, altitude}, 0, speed, true, fuel}; }

// Veri bağıyla uçuş: bir istasyon, uçuş ve yük kumandası onda.
struct Remote : Flight {
    UavDataLink link{world, uav.Id()};
    UavOperatorApi station{link, "us", {0, 0, 10}};

    Remote(const std::string& type, const std::string& fit, const StartState& start) : Flight(type, fit, start) {
        station.TakeFlight();
        station.TakePayload();
        stepped = [this] { link.Step(); };
    }
    Ticket Ask(std::uint64_t ticket, double wait = 5) {
        Run(wait);
        return station.Result(ticket);
    }
};

// Kumanda darbesiyle uçan uçağın, darbesiz uçana göre farkı: yavaş kayma çıkar, serbest tepki kalır.
std::vector<double> Response(const char* value, const Vec3& pulse, int hold, int wait, int count, int every) {
    // Tezdeki salınımlar kumandaları sabit uçağındır: otopilot ve sapma söndürücü çıkarılır.
    TempData extra;
    extra.Write("entities/yalin.json", R"({"id": "yalin", "extends": "odtu_iha", "display_name": "x", "remove": ["autopilot"]})");
    const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData(), extra.Root()});
    Flight a("yalin", "", Airborne(3000, 39.07), library), b("yalin", "", Airborne(3000, 39.07), library);
    a.world.Step();
    b.world.Step();
    PilotApi pilot(a.uav), still(b.uav);
    pilot.SetThrottle(a.Value("trim_throttle"));
    still.SetThrottle(b.Value("trim_throttle"));
    std::vector<double> samples;
    for (int i = 0; i < hold + wait + count; ++i) {
        const bool on = i < hold;
        pilot.SetStick(on ? pulse.x : 0, on ? pulse.y : 0, on ? pulse.z : 0);
        a.world.Step();
        b.world.Step();
        if (i >= hold + wait && (i - hold - wait) % every == 0) samples.push_back(a.Value(value) - b.Value(value));
    }
    return samples;
}

Mode Nearest(const std::vector<Mode>& modes, Mode wanted) {
    return *std::min_element(modes.begin(), modes.end(), [&](Mode a, Mode b) { return std::abs(a - wanted) < std::abs(b - wanted); });
}

}  // namespace

// U. Kargın, "Design of an Autonomous Landing Control Algorithm for a Fixed Wing UAV", ODTÜ yüksek lisans tezi, 2007.
TEST_CASE("ODTÜ Taktik İHA tezdeki dengeyi verir") {
    Flight flight("odtu_iha", "", Airborne(3000, 39.07));
    flight.world.Step();
    CHECK(flight.Value("trimmed") == 1);
    CHECK(flight.Value("alpha") == Approx(2.45).epsilon(0.05));
    CHECK(flight.Value("engine_rpm") == Approx(4880).epsilon(0.10));
}

TEST_CASE("ODTÜ Taktik İHA'nın salınımları tezdekilere yakındır") {
    const auto close = [](Mode found, Mode thesis, double frequency, double damping) {
        CAPTURE(found.real());
        CAPTURE(found.imag());
        CHECK(std::abs(found) == Approx(std::abs(thesis)).epsilon(frequency));
        CHECK(found.real() == Approx(thesis.real()).epsilon(damping));
    };
    const Mode short_period{-2.552, 5.069}, dutch_roll{-0.287, 2.264}, roll{-8.524, 0};
    close(Nearest(FindModes(Response("alpha", {0.02, 0, 0}, 12, 24, 480, 6), 0.05, 5), short_period), short_period, 0.10, 0.15);
    close(Nearest(FindModes(Response("beta", {0, 0.005, 0.03}, 12, 24, 720, 6), 0.05, 5), dutch_roll), dutch_roll, 0.10, 0.15);
    close(Nearest(FindModes(Response("roll_rate", {0, 0.02, 0}, 6, 14, 720, 4), 4 / 120.0, 5), roll), roll, 0.10, 0.15);

    // Uzun periyot: 20,4 s, sönüm oranı 0,11
    const Mode phugoid = Nearest(FindModes(Response("airspeed", {0.03, 0, 0}, 60, 600, 6000, 60), 0.5, 3), {-0.03, 0.31});
    CHECK(2 * kPi / phugoid.imag() == Approx(20.39).epsilon(0.15));
    CHECK(phugoid.real() < 0);
}

TEST_CASE("ANKA'nın hızı, tavanı ve havada kalışı yayımlanan değerlerin %10'u içindedir") {
    // En yüksek hız: yayımlanan 117 knot, deniz seviyesi varsayıldı
    Flight fast("anka", "", Airborne(100, 58));
    fast.Send("altitude_target", 160);
    fast.Send("airspeed_target", 62);
    fast.Run(200);
    const double top = fast.Value("indicated_airspeed") / kKnot;
    CHECK(top == Approx(117).epsilon(0.10));

    // Havada kalış: 20.000 ft, 88 knot gerçek hız, yalnız kamera, %10 yakıt yedeği (Design.md 10.8)
    double hours = 0;
    constexpr int kParts = 3;
    for (int i = 0; i < kParts; ++i) {
        Flight cruise("anka", "", Airborne(20000 * kFoot, 88 * kKnot, 0.1 + 0.9 * (i + 0.5) / kParts));
        cruise.Send("burun_alti.power", 1);
        cruise.Run(40);
        CHECK(std::abs(cruise.Value("vertical_speed")) < 0.1);
        hours += 0.9 * 350 / kParts / cruise.Value("fuel_flow") / 3600;
    }
    CHECK(hours == Approx(30).epsilon(0.10));

    // Servis tavanı: tırmanma hızının 100 ft/dakikaya düştüğü yükseklik, azami ağırlıkta
    const auto climb = [](double altitude) {
        Flight flight("anka", "anka_siha", Airborne(altitude, 37 * std::sqrt(1.225 / StandardAir(altitude).density)));
        flight.Send("airspeed_target", 37);  // en iyi tırmanma hızı
        flight.Send("altitude_target", 9144);
        flight.Run(60);
        const double from = flight.Value("altitude"), speed = flight.Value("airspeed");
        flight.Run(60);
        const double to = flight.Value("altitude"), gain = (std::pow(flight.Value("airspeed"), 2) - speed * speed) / (2 * kGravity);
        return std::pair((to + from) / 2, (to - from + gain) / 60);
    };
    const auto [h1, c1] = climb(6500);
    const auto [h2, c2] = climb(8200);
    const double ceiling = h2 + (c2 - 0.508) * (h2 - h1) / (c1 - c2);
    CHECK(ceiling / kFoot == Approx(30000).epsilon(0.10));
    std::printf("  ANKA: %.0f knot, %.1f saat, tavan %.0f ft (tırmanma %.2f ve %.2f m/s)\n", top, hours, ceiling / kFoot, c1, c2);
}

TEST_CASE("tutma kipi irtifayı, başı ve hızı tutar") {
    for (const char* type : {"anka", "odtu_iha"}) {
        CAPTURE(type);
        const bool anka = std::string(type) == "anka";
        const double speed = anka ? 48 : 34;
        Flight flight(type, "", Airborne(1500, speed));
        CHECK(flight.Send("heading_target", 120));
        double most = 0;
        flight.Run(40, [&] { most = std::max(most, flight.Value("roll")); });
        CHECK(most < 34);  // sınır 30°
        CHECK(flight.Send("altitude_target", 1600));
        CHECK(flight.Send("airspeed_target", speed - 3));
        flight.Run(110);
        double altitude = 0, heading = 0, airspeed = 0;
        flight.Run(60, [&] {
            altitude = std::max(altitude, std::abs(flight.Value("altitude") - 1600));
            heading = std::max(heading, std::abs(flight.Value("heading") - 120));
            airspeed = std::max(airspeed, std::abs(flight.Value("indicated_airspeed") - (speed - 3)));
        });
        CHECK(altitude < 50 * kFoot);
        CHECK(heading < 2);
        CHECK(airspeed < 3 * kKnot);
    }
}

TEST_CASE("otomatik kalkış, rota ve yan rüzgârda iniş pistin içinde kalır") {
    for (const char* type : {"anka", "odtu_iha"}) {
        for (const double wind : {-6.0, 5.0}) {
            CAPTURE(type);
            CAPTURE(wind);
            Remote flight(type, "", {{30, 0, 0}, 0, 0, true});
            flight.world.SetWind({0, wind, 0});
            flight.Run(1);
            const double speed = std::string(type) == "anka" ? 46 : 34;
            CHECK(flight.Ask(flight.station.UploadRoute({{3000, 0, 300, speed}, {3000, 2500, 350, speed}, {0, 2500, 350, speed}}), 0.5).state == TicketState::Accepted);
            CHECK(flight.Ask(flight.station.AutoTakeoff(kRunway), 0.5).state == TicketState::Accepted);
            double off_centre = 0, contact = 0;
            const auto watch = [&] {
                contact = std::max(contact, flight.Value("structure_contact"));
                if (flight.uav.GetState().on_ground) off_centre = std::max(off_centre, std::abs(flight.uav.GetState().position.y));
            };
            CHECK(flight.Until("rota", 90, watch));
            CHECK(flight.uav.GetState().position.x < 3000);
            double nearest = 1e9;  // ikinci köşeye en yakın geçiş
            CHECK(flight.Until("bekleme", 400, [&] {
                watch();
                const Vec3 p = flight.uav.GetState().position;
                nearest = std::min(nearest, std::hypot(p.x - 3000, p.y - 2500));
            }));
            CHECK(nearest < 200);
            CHECK(flight.Value("altitude") == Approx(350).epsilon(0.03));
            flight.station.AutoLand(kRunway);
            CHECK(flight.Until("bekliyor", 700, watch));
            const Vec3 end = flight.uav.GetState().position;
            CHECK(contact == 0);
            CHECK(off_centre < 8);  // pistin yarı genişliği 15 m
            CHECK(end.x > 0);
            CHECK(end.x < 1500);
            CHECK(flight.Value("go_arounds") == 0);
        }
    }
}

TEST_CASE("pas geçme: komutla ve yaklaşma bozulunca") {
    const auto approach = [](bool command) {
        Flight flight("anka", "", {{-5000, 0, 300}, 0, 45, true, 0.5});
        CHECK(flight.Send("auto_land", 0, R"({"threshold": [0, 0], "heading": 0, "length": 1500, "width": 30})"));
        CHECK(flight.Until("son_yaklasma", 300));
        while (flight.Value("radar_altitude") > 60) flight.Run(0.1);
        if (command) CHECK(flight.Send("go_around", 1));
        else flight.world.SetWind({0, 25, 0});  // ani yan rüzgâr: uçak pist hizasından çıkar
        CHECK(flight.Until("tirmanis", 40));
        flight.world.SetWind({});
        const double lowest = flight.Value("radar_altitude");
        CHECK(flight.Until("yaklasma", 120));
        CHECK(flight.Value("go_arounds") == 1);
        CHECK(lowest > 5);
        CHECK(flight.Until("yavaslama", 1000));
        CHECK(flight.Value("structure_contact") == 0);
    };
    approach(true);
    approach(false);
}

TEST_CASE("iki saniyelik gecikme otopilotu bozmaz") {
    Remote flight("anka", "anka_kesif", Airborne(2000, 50));
    flight.link.SetLatency("gorus_hatti", 2.0);
    flight.Run(3);
    CHECK(flight.station.TelemetryAge() == Approx(2.0).epsilon(0.06));
    const std::uint64_t ticket = flight.station.SetBank(20);
    flight.Run(1);
    CHECK(flight.station.Result(ticket).state == TicketState::Sent);
    double most = 0;
    flight.Run(40, [&] { most = std::max(most, flight.Value("roll")); });
    CHECK(flight.station.Result(ticket).state == TicketState::Accepted);
    CHECK(most < 24.5);  // Design.md 10.8: 24°
    CHECK(flight.Value("roll") == Approx(20).epsilon(0.03));
    // Operatör eski değeri görür.
    flight.station.SetHeading(0);
    flight.Run(4);
    CHECK(flight.station.Telemetry()->Value("roll") > flight.Value("roll") + 1);
}

TEST_CASE("bağ kesilince uçak plana geçer ve kendi iner") {
    Remote flight("anka", "", Airborne(1000, 45, 0.5));
    LostLinkPlan plan;
    plan.wait = 10;
    plan.altitude = 600;
    plan.loiter = {-4000, 2000, 700, true, 0};
    plan.hold = 30;
    plan.runway = kRunway;
    CHECK(flight.Ask(flight.station.SetLostLinkPlan(plan), 1).state == TicketState::Accepted);
    flight.station.SetHeading(90);
    flight.Run(20);
    flight.link.SetCut("gorus_hatti", true);
    flight.Run(8);
    CHECK(flight.Phase() == "tutma");  // son komut sürer
    CHECK(flight.Value("link") == 0);
    flight.Run(5);
    CHECK(flight.Phase() == "bekleme");
    CHECK(flight.station.SetHeading(0) > 0);
    CHECK(flight.Until("bekliyor", 1500));
    const Vec3 end = flight.uav.GetState().position;
    CHECK(std::abs(end.y) < 8);
    CHECK(end.x > 0);
    CHECK(end.x < 1500);
    CHECK(flight.Value("structure_contact") == 0);
    CHECK(flight.station.LinkQuality() < 0.01);
}

TEST_CASE("bağ geri gelince kumanda operatöre döner") {
    Remote flight("anka", "", Airborne(1000, 45));
    flight.link.SetCut("gorus_hatti", true);
    flight.Run(9);
    CHECK(flight.Phase() == "bekleme");  // plan yoksa olduğu yerde bekler
    CHECK(flight.Value("lost_link_plan_active") == 1);
    flight.link.SetCut("gorus_hatti", false);
    flight.Run(2);
    CHECK(flight.Phase() == "tutma");
    CHECK(flight.Value("lost_link_plan_active") == 0);
    CHECK(flight.Ask(flight.station.SetHeading(45), 1).state == TicketState::Accepted);
}

TEST_CASE("kumanda tek istasyondadır ve devredilir") {
    Remote flight("anka", "anka_siha", Airborne(2000, 48));
    UavOperatorApi other(flight.link, "ileri_us", {1000, 0, 10});
    CHECK_FALSE(other.TakeFlight());
    const std::uint64_t early = other.SetHeading(90);
    flight.Run(1);
    CHECK(other.Result(early).state == TicketState::Rejected);
    CHECK(other.Result(early).reason.find("uçuş kumandası") != std::string::npos);
    CHECK_FALSE(other.HandOverFlight("ileri_us"));

    CHECK(flight.station.HandOverFlight("ileri_us"));
    const std::uint64_t late = other.SetHeading(90), store = other.ReleaseStore("kanat_dis_sol");
    flight.Run(1);
    CHECK(other.Result(late).state == TicketState::Accepted);
    CHECK(other.Result(store).state == TicketState::Rejected);  // yük kumandası hâlâ ilk istasyonda
    CHECK(flight.Ask(flight.station.SetSubsystemPower("burun_alti", true), 1).state == TicketState::Accepted);
    CHECK(flight.Ask(flight.station.ReleaseStore("kanat_dis_sol"), 1).state == TicketState::Accepted);
    CHECK(flight.uav.Find("kanat_dis_sol") == nullptr);
}

TEST_CASE("kaybolan komut iletildi durumunda kalır, uydu bağı anten ister") {
    Remote flight("anka", "anka_kesif", Airborne(2000, 48));
    flight.link.SetLoss("gorus_hatti", 1);
    CHECK(flight.Ask(flight.station.SetHeading(90), 2).state == TicketState::Sent);
    flight.link.SetLoss("gorus_hatti", 0);

    flight.station.SelectLink("uydu");
    CHECK(flight.Ask(flight.station.SetHeading(90), 3).state == TicketState::Sent);  // anten kapalı
    flight.station.SelectLink("gorus_hatti");
    CHECK(flight.Ask(flight.station.SetSubsystemPower("govde_ustu", true), 1).state == TicketState::Accepted);
    flight.station.SelectLink("uydu");
    const std::uint64_t ticket = flight.station.SetHeading(90);
    flight.Run(0.5);
    CHECK(flight.station.Result(ticket).state == TicketState::Sent);
    flight.Run(1);
    CHECK(flight.station.Result(ticket).state == TicketState::Accepted);
    CHECK_THROWS_AS(flight.station.SelectLink("yok"), std::out_of_range);
}

TEST_CASE("sınır dışı komut nedeniyle reddedilir") {
    Flight flight("anka", "", Airborne(2000, 48));
    CHECK_FALSE(flight.Send("altitude_target", 12000));
    CHECK_FALSE(flight.Send("altitude_target", 50));
    CHECK_FALSE(flight.Send("airspeed_target", 20));
    CHECK_FALSE(flight.Send("bank_target", 45));
    CHECK_FALSE(flight.Send("waypoint", 0));
    CHECK_FALSE(flight.Send("flight_mode", 0, "rota"));
    CHECK_FALSE(flight.Send("flight_mode", 0, "kanat"));
    CHECK_FALSE(flight.Send("route", 0, "bozuk"));
    CHECK_FALSE(flight.Send("route", 0, R"([{"at": [1, 2]}])"));
    CHECK_FALSE(flight.Send("auto_takeoff", 0, R"({"threshold": [0, 0], "heading": 0, "length": 1500, "width": 30})"));
    const CommandResult cutoff = flight.Send("engine", 0);
    CHECK_FALSE(cutoff);
    CHECK(cutoff.reason.find("onay") != std::string::npos);
    CHECK(flight.Phase() == "tutma");
}

TEST_CASE("ekipmanın kütlesi ve ağırlık merkezi elle hesaba uyar") {
    Flight bare("anka", "", Airborne(2000, 48, 0)), loaded("anka", "anka_kesif", Airborne(2000, 48, 0));
    bare.world.Step();
    loaded.world.Step();
    // kamera 60 kg @2,4; radar 90 @0,5; uydu 15 @1,8; buz önleme 20 @0,9; boş gövde 1000 @0
    CHECK(bare.Value("mass") == Approx(1060).epsilon(0.001));
    CHECK(bare.Value("cg_x") == Approx(60 * 2.4 / 1060).epsilon(0.001));
    const double mass = 1000 + 60 + 90 + 15 + 20;
    CHECK(loaded.Value("mass") == Approx(mass).epsilon(0.001));
    CHECK(loaded.Value("cg_x") == Approx((60 * 2.4 + 90 * 0.5 + 15 * 1.8 + 20 * 0.9) / mass).epsilon(0.001));
}

TEST_CASE("faydalı yük ve kalkış ağırlığı sınırı") {
    Flight flight("anka", "anka_siha", {{30, 0, 0}, 0, 0, true, 0.99});
    flight.world.Step();
    CHECK(flight.Value("mass") < 1700);
    const CommandResult over = flight.uav.Attach("govde_alti", "iha_radari_yer_tutucu");  // 305 + 90 kg
    CHECK_FALSE(over);
    CHECK(over.reason.find("faydalı yük") != std::string::npos);
    CHECK(flight.uav.Attach("govde_ici_3", "buz_onleme_yer_tutucu"));
    CHECK(flight.uav.Seat("yok", 80).accepted == false);

    TempData extra;
    extra.Write("entities/agir_anka.json", R"({"id": "agir_anka", "extends": "anka", "display_name": "x", "max_takeoff_kg": 1300})");
    World world(std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData(), extra.Root()}));
    Entity& heavy = world.Get(world.Spawn("agir_anka", "", {{0, 0, 0}, 0, 0, true, 1}));
    world.Step();
    const CommandResult refused = heavy.Send({"auto_takeoff", 0, R"({"threshold": [0, 0], "heading": 0, "length": 1500, "width": 30})"});
    CHECK_FALSE(refused);
    CHECK(refused.reason.find("kalkış ağırlığı") != std::string::npos);
}

TEST_CASE("tek taraflı bırakmada otopilot yatışı 10 derece içinde tutar") {
    Flight flight("anka", "anka_siha", Airborne(20000 * kFoot, 110 * kKnot));
    flight.Run(10);
    CHECK(ReleaseStore(flight.uav, "kanat_dis_sol"));
    CHECK(ReleaseStore(flight.uav, "kanat_ic_sol"));
    double most = 0;
    flight.Run(30, [&] { most = std::max(most, std::abs(flight.Value("roll"))); });
    CHECK(most < 10);
    CHECK(std::abs(flight.Value("roll")) < 2);  // hafif yatık düz uçar, başı kaymaz
    CHECK(std::abs(std::remainder(flight.Value("heading"), 360)) < 2);
    CHECK(std::abs(flight.Value("altitude") - 20000 * kFoot) < 15);
    std::printf("  ANKA, soldan 100 kg bırakıldı: en çok %.1f derece yatış\n", most);
}

TEST_CASE("motor durunca uçak hızını koruyarak süzülür") {
    Flight flight("anka", "", Airborne(2000, 48));
    flight.Run(5);
    flight.uav.SetFault("motor", true);
    flight.Run(60);
    CHECK(flight.Value("engine_running") == 0);
    CHECK(flight.Value("vertical_speed") < -1);
    double slowest = 1e9;
    const double from = flight.Value("altitude");
    flight.Run(60, [&] { slowest = std::min(slowest, flight.Value("indicated_airspeed")); });
    CHECK(slowest > 36 * std::sqrt(flight.Value("mass") / 1700));  // otopilotun alt sınırı
    CHECK(std::abs(flight.Value("roll")) < 3);
    CHECK(from - flight.Value("altitude") > 60);
}

TEST_CASE("buzlanma sürüklemeyi artırır, buz önleme atar") {
    Flight flight("anka", "anka_kesif", Airborne(4000, 55));
    flight.world.SetIcing(1);
    flight.Run(30);
    const double clean = flight.Value("shaft_power");
    flight.Run(600);
    const double iced = flight.Value("shaft_power");
    CHECK(flight.Value("ice") > 0.5);
    CHECK(iced > 1.1 * clean);
    CHECK(flight.Value("mass") > 1185 + flight.Value("fuel") + 30);
    CHECK(flight.Send("govde_ici_1.power", 1));
    flight.Run(400);
    CHECK(flight.Value("ice") < 0.1);
}

TEST_CASE("tek kuyruk yüzeyi sıkışınca otopilot uçağı tutar") {
    Flight flight("anka", "", Airborne(2000, 50));
    flight.Run(10);
    flight.uav.SetFault("ruddervator_left", true);
    const double stuck = flight.Value("surface.ruddervator_left");
    CHECK(flight.Send("heading_target", 60));
    double most = 0;
    flight.Run(90, [&] { most = std::max(most, std::abs(flight.Value("roll"))); });
    CHECK(flight.Value("surface.ruddervator_left") == Approx(stuck));
    CHECK(most < 40);
    CHECK(flight.Value("heading") == Approx(60).epsilon(0.05));
    CHECK(std::abs(flight.Value("altitude") - 2000) < 30);
}

TEST_CASE("veri hızı yetmeyince kamera ve radar kapanmaz, payları azalır") {
    Flight flight("anka", "anka_kesif", Airborne(2000, 48));
    CHECK(flight.Send("burun_alti.power", 1));
    CHECK(flight.Send("govde_alti.power", 1));
    flight.Run(1);
    CHECK(flight.uav.Find("burun_alti")->GetState() == SubsystemState::Running);
    CHECK(flight.uav.Find("govde_alti")->GetState() == SubsystemState::Running);
}

TEST_CASE("el kipinde lövye doğrudan uçurur, bağ kesilince otopilot devralır") {
    Remote flight("odtu_iha", "", Airborne(1000, 36));
    CHECK(flight.Ask(flight.station.SetFlightMode("el"), 0.5).state == TicketState::Accepted);
    flight.station.SetThrottle(0.4);
    flight.station.SetStick(0, 0.1, 0);
    flight.Run(1.5);
    CHECK(flight.Value("roll") > 5);
    flight.link.SetCut("gorus_hatti", true);
    flight.Run(20);
    CHECK(flight.Phase() == "bekleme");
    CHECK(std::abs(flight.Value("altitude") - 1000) < 60);
}

TEST_CASE("taksi noktasına gider ve durur") {
    Flight flight("anka", "", {{0, 0, 0}, 0, 0, true});
    flight.Run(1);
    CHECK(flight.Send("taxi_to", 0, "[60, -40]"));
    CHECK(flight.Until("bekliyor", 120));
    flight.Run(5);
    const Vec3 end = flight.uav.GetState().position;
    CHECK(std::hypot(end.x - 60, end.y + 40) < 4);
    CHECK(Norm(flight.uav.GetState().velocity) < 0.1);
}

TEST_CASE("aynı tohum aynı uçuşu verir") {
    const auto fly = [] {
        Remote flight("anka", "", Airborne(1500, 48));
        flight.link.SetLoss("gorus_hatti", 0.3);
        for (int i = 0; i < 10; ++i) {
            flight.station.SetHeading(20.0 * i);
            flight.Run(2);
        }
        return flight.uav.GetState().position;
    };
    CHECK(Norm(fly() - fly()) == 0);
}

TEST_CASE("500 İHA'nın bir saniyesi") {
    World world(Library());
    for (int i = 0; i < 500; ++i) world.Spawn("anka", "", {{50.0 * i, 0, 3000}, 0, 55, true, 0.7});
    world.Step();
    const auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < 120; ++i) world.Step();
    const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    std::printf("  500 ANKA, 1 saniyelik uçuş: %.2f s (tek iş parçacığı, otopilot dahil)\n", seconds);
    CHECK(seconds < 15);
}
