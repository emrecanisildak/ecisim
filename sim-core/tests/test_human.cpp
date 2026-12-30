// Kişiler: hız, yük, yorgunluk, duruş, engel, koltuk (Design.md 14.9).
#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <chrono>
#include <cstdio>
#include <random>
#include <thread>

#include "simcore/driver_api.h"
#include "simcore/person_tasks.h"
#include "simcore/pilot_api.h"
#include "support.h"

using namespace simcore;
using namespace test;
using doctest::Approx;

namespace {

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{ShippedData()});
    return library;
}

using Box = BoxObstacles::Box;

struct Walker {
    World world;
    EntityId id;
    PersonApi person;

    explicit Walker(const std::string& type = "sivil", const std::string& fit = "", const StartState& start = {}, std::vector<Box> boxes = {})
        : world(Library()), id((world.SetObstacles(boxes.empty() ? nullptr : std::make_shared<BoxObstacles>(std::move(boxes))), world.Spawn(type, fit, start))),
          person(world, id) {}

    void Run(double seconds) {
        for (int i = 0; i < static_cast<int>(std::lround(seconds / World::kStep)); ++i) world.Step();
    }
    const State& Now() { return world.Get(id).GetState(); }
    double Speed() { return std::hypot(Now().velocity.x, Now().velocity.y); }
    double Value(const std::string& name) { return world.Get(id).Packet().Value(name); }
    std::string Text(const std::string& name) { return world.Get(id).Packet().Find(name)->text; }
    double SteadySpeed(const std::string& gait) {
        REQUIRE(person.SetGait(gait));
        person.Move(1);
        Run(8);
        return Speed();
    }
    double TimeTo(double distance) {
        const Vec3 from = Now().position;
        for (int i = 1; i < 60 * 120; ++i) {
            world.Step();
            if (std::hypot(Now().position.x - from.x, Now().position.y - from.y) >= distance) return i * World::kStep;
        }
        return 1e9;
    }
};

// Kişinin o anda kapladığı yer bir engele 1 cm'den çok giriyor mu? Duruş değişirken iki duruş da sayılır.
// Model yatık gövdeyi aralıklı dairelerle denetler; daireler arasında 8 mm'ye kadar fark kalır.
bool InsideWall(const StatePacket& packet, const Definition& type, const IObstacles& obstacles) {
    const double heading = DegToRad(packet.state.HeadingDeg());
    for (const char* which : {"posture_from", "posture_to"})
        for (const Json& p : type.At("postures")) {
            if (p.at("name") != packet.Find(which)->text) continue;
            const double radius = p.at("radius_m"), half = std::max(0.0, p.at("length_m").get<double>() / 2 - radius);
            for (double s = -half; s <= half + 1e-9; s += half > 0 ? half / 4 : 1)
                if (obstacles.Overlaps(packet.state.position + Vec3{std::cos(heading) * s, -std::sin(heading) * s, 0.002}, radius - 0.01, p.at("height_m").get<double>() - 0.004))
                    return true;
        }
    return false;
}

}  // namespace

TEST_CASE("Yüksüz kişi: 30 m koşu formüle uyar") {
    Walker w;
    w.person.SetGait("surat");
    w.person.Move(1);
    // x(t) = v·(t - τ(1 - e^(-t/τ))) = 30
    double low = 0, high = 20;
    for (int i = 0; i < 60; ++i) {
        const double t = (low + high) / 2;
        (8.0 * (t - 1.24 * (1 - std::exp(-t / 1.24))) < 30 ? low : high) = t;
    }
    const double time = w.TimeTo(30);
    MESSAGE("30 m: " << time << " s, formül " << low);
    CHECK(time == Approx(low).epsilon(0.02));
    CHECK(time == Approx(4.97).epsilon(0.02));
}

TEST_CASE("Yük, tempoyu ve hızı Design.md 14.2 tablosundaki gibi düşürür") {
    struct Row {
        const char *type, *fit;
        double load, walk, march, run, top, dash;
    };
    for (const Row& row : {Row{"sivil", "", 0, 1.34, 1.72, 3.69, 8.00, 4.97}, Row{"polis", "", 9.7, 1.24, 1.63, 3.29, 7.51, 5.28},
                           Row{"asker", "", 22, 1.06, 1.48, 2.90, 6.90, 5.68}, Row{"itfaiyeci", "", 23, 1.04, 1.47, 2.87, 6.85, 5.73},
                           Row{"asker", "asker_yuruyus", 33, 0.88, 1.33, 2.62, 6.35, 6.10}}) {
        CAPTURE(row.type);
        CAPTURE(row.load);
        Walker w(row.type, row.fit);
        w.Run(0.1);
        CHECK(w.Value("load_kg") == Approx(row.load).epsilon(0.001));
        CHECK(w.SteadySpeed("yuruyus") == Approx(row.walk).epsilon(0.01));
        CHECK(w.SteadySpeed("kol") == Approx(row.march).epsilon(0.01));
        CHECK(w.SteadySpeed("kosu") == Approx(row.run).epsilon(0.01));
        CHECK(w.Value("top_speed") == Approx(row.top).epsilon(0.01));
        Walker dash(row.type, row.fit);
        dash.person.SetGait("surat");
        dash.person.Move(1);
        CHECK(dash.TimeTo(30) == Approx(row.dash).epsilon(0.02));
    }
}

TEST_CASE("Dönüş: yürürken 90° 1,2-1,7 s, koşarken geniş kavis, dururken yerinde") {
    Walker w;
    w.person.Move(1);
    w.Run(3);
    w.person.Turn(1);
    double time = 0;
    const auto course = [&] { return RadToDeg(std::atan2(-w.Now().velocity.y, w.Now().velocity.x)); };
    while (course() < 90 && time < 5) {
        w.world.Step();
        time += World::kStep;
    }
    MESSAGE("yürürken 90°: " << time << " s");
    CHECK(time > 1.2);
    CHECK(time < 1.7);
    CHECK(w.Speed() == Approx(1.34).epsilon(0.03));
    CHECK(w.Now().HeadingDeg() == Approx(90).epsilon(0.08));

    Walker runner;
    runner.SteadySpeed("kosu");
    runner.person.Turn(1);
    runner.Run(1);
    double low = 1e9, high = -1e9;
    for (int i = 0; i < 6 * 120; ++i) {
        runner.world.Step();
        low = std::min(low, runner.Now().position.x);
        high = std::max(high, runner.Now().position.x);
    }
    MESSAGE("koşu yarıçapı: " << (high - low) / 2 << " m");
    CHECK((high - low) / 2 == Approx(3.69 * 3.69 / 5.2).epsilon(0.06));

    Walker still;
    still.person.Turn(-1);
    still.Run(0.5);
    CHECK(Norm(still.Now().position) < 0.001);
    CHECK(still.Now().HeadingDeg() == Approx(270).epsilon(0.02));
}

TEST_CASE("Yan ve geri hız ileriden düşük, duruş anında değil frenle olur") {
    Walker w;
    w.person.Move(-1, 0);
    w.Run(3);
    CHECK(w.Now().velocity.x == Approx(-1.34 * 0.6).epsilon(0.02));
    w.person.Move(0, 1);
    w.Run(3);
    CHECK(w.Now().velocity.y == Approx(-1.34 * 0.5).epsilon(0.02));  // sağ = batının tersi

    Walker runner;
    runner.person.SetGait("surat");
    runner.person.Move(1);
    runner.Run(6);
    const double speed = runner.Speed(), from = runner.Now().position.x;
    runner.person.Move(0);
    runner.Run(4);
    CHECK(runner.Speed() < 0.01);
    CHECK(runner.Now().position.x - from == Approx(speed * speed / (2 * 5)).epsilon(0.05));
}

TEST_CASE("Yokuş: %10'da 0,94 m/s, hafif inişte daha hızlı, dik yamaca çıkılmaz") {
    const auto speed_on = [](double slope) {
        Walker w;
        w.world.SetTerrain(std::make_shared<PlaneTerrain>(slope));
        return w.SteadySpeed("yuruyus");
    };
    CHECK(speed_on(0.10) == Approx(0.94).epsilon(0.02));
    CHECK(speed_on(-0.05) > 1.5);
    CHECK(speed_on(-0.30) < 0.8);
    CHECK(speed_on(1.0) == 0);  // 45°

    Walker runner;
    runner.world.SetTerrain(std::make_shared<PlaneTerrain>(0.1));
    CHECK(runner.SteadySpeed("kosu") < 2.6);
    CHECK(runner.Now().position.z == Approx(0.1 * runner.Now().position.x));
    CHECK(runner.Now().velocity.z == Approx(0.1 * runner.Now().velocity.x));
}

TEST_CASE("Yorgunluk: 5 m/s ile depo 104 s'de biter, dururken yarısı 62 s'de dolar") {
    Walker w;
    w.person.SetGait("surat");
    w.person.Move(5.0 / 8.0);
    double time = 0;
    while (w.Value("energy") > 0.31 && time < 200) {
        w.Run(0.5);
        time += 0.5;
    }
    CHECK(w.Speed() == Approx(5.0).epsilon(0.01));
    MESSAGE("deponun %69'u: " << time << " s");
    CHECK(time == Approx(0.69 * 104).epsilon(0.04));
    w.person.Move(1);
    w.Run(60);
    CHECK(w.Value("energy") < 0.08);
    CHECK(w.Speed() < 4.7);  // sürdürülebilir koşuya iner
    CHECK(w.Speed() > 3.6);
    w.person.Move(0);
    w.Run(1);
    const double empty = w.Value("energy");
    w.Run(62);
    CHECK(w.Value("energy") == Approx(1 - (1 - empty) * 0.5).epsilon(0.03));
}

TEST_CASE("Ekipman takılınca yavaşlar, sökülünce tam eski hâline döner") {
    Walker bare, dressed("sivil");
    REQUIRE(dressed.world.Get(dressed.id).Attach("sirt", "yuruyus_cantasi"));
    REQUIRE(dressed.world.Get(dressed.id).Detach("sirt"));
    for (Walker* w : {&bare, &dressed}) {
        w->person.SetGait("surat");
        w->person.Move(1, 0.2);
        w->person.Turn(0.1);
        w->Run(5);
    }
    CHECK(bare.Now().position.x == dressed.Now().position.x);
    CHECK(bare.Now().position.y == dressed.Now().position.y);

    Walker loaded;
    REQUIRE(loaded.world.Get(loaded.id).Attach("sirt", "yuruyus_cantasi"));
    loaded.person.SetGait("surat");
    loaded.person.Move(1);
    Walker light;
    light.person.SetGait("surat");
    light.person.Move(1);
    CHECK(loaded.TimeTo(30) > light.TimeTo(30) + 0.3);
}

TEST_CASE("Giyme ve çıkarma ekipmanın süresi kadar sürer") {
    Walker w("asker");
    w.person.SetGait("surat");
    REQUIRE(w.person.Doff("gogus"));
    CHECK_FALSE(w.person.Don("sag_el", "ucus_cantasi"));
    CHECK(w.person.LastRejection() == "don: önceki takma bitmedi");
    w.Run(0.1);
    CHECK_FALSE(w.person.Jump());
    CHECK_FALSE(w.person.SetGait("kosu"));
    w.person.Move(1);
    w.Run(20);
    CHECK(w.Value("load_kg") == Approx(22));
    CHECK(w.Speed() < 1.2);  // bu sırada yalnızca yürür
    w.Run(6);
    CHECK(w.Value("load_kg") == Approx(9.5));
    CHECK(w.Speed() > 3);
    w.person.Move(0);
    REQUIRE(w.person.Don("sag_el", "ucus_cantasi"));
    w.Run(1.1);
    CHECK(w.Value("load_kg") == Approx(13));
    CHECK(w.Value("free_hands") == 1);
    CHECK_FALSE(w.person.Don("bas", "ucus_cantasi"));  // kaska çanta takılmaz
}

TEST_CASE("Ekipmanın sınırları: hortumla koşulmaz ve tırmanılmaz, tüple yüzüstü yatılmaz") {
    Walker w("itfaiyeci", "itfaiyeci_hortumlu");
    w.world.SetLadders({{"cati", {0.5, 0, 0}, {0.5, 0, 4}, 0}});
    w.Run(0.1);
    CHECK_FALSE(w.person.SetGait("kosu"));
    CHECK(w.person.SetGait("kol"));
    CHECK_FALSE(w.person.GrabLadder());
    CHECK(w.person.LastRejection() == "ladder: boş eli yok");
    CHECK_FALSE(w.person.Gesture("dur"));
    CHECK_FALSE(w.person.SetPosture("yuzustu"));
    CHECK(w.person.SetPosture("dort_ayak"));
    w.Run(3);
    CHECK(w.person.SetPosture("ayakta"));
    w.Run(3);
    REQUIRE(w.person.Doff("sag_el"));
    w.Run(3.1);
    CHECK(w.person.SetGait("kosu"));
    CHECK(w.person.GrabLadder());
}

TEST_CASE("Duruşların hızı ölçümlere, geçiş süresi veriye uyar") {
    Walker w;
    w.person.SetGait("kol");
    w.person.Move(1);
    REQUIRE(w.person.SetPosture("dort_ayak"));
    w.Run(1.4);
    CHECK(w.Value("posture_progress") < 1);
    CHECK_FALSE(w.person.SetPosture("yuzustu"));  // geçiş bitmedi
    w.Run(3);
    CHECK(w.Text("posture") == "dort_ayak");
    CHECK(w.Speed() == Approx(0.84).epsilon(0.02));
    CHECK_FALSE(w.person.SetGait("kosu"));
    CHECK_FALSE(w.person.Jump());
    REQUIRE(w.person.SetPosture("yuzustu"));
    w.Run(3);
    CHECK(w.Speed() == Approx(0.77).epsilon(0.02));
    CHECK(w.Value("height") == Approx(0.4));
    REQUIRE(w.person.SetPosture("egik"));
    w.Run(3);
    w.person.SetGait("surat");
    w.Run(3);
    CHECK(w.Speed() == Approx(1.84).epsilon(0.02));
}

TEST_CASE("Masanın altında kalkılmaz, duvarın dibinde yatılmaz") {
    Walker table("sivil", "", {}, {{{1.5, -1, 0.9}, {3.5, 1, 1.0}}});
    REQUIRE(table.person.SetPosture("dort_ayak"));
    table.Run(2);
    table.person.Move(1);
    table.Run(3.0);
    table.person.Move(0);
    table.Run(1);
    REQUIRE(table.Now().position.x > 1.6);
    CHECK_FALSE(table.person.SetPosture("ayakta"));
    CHECK(table.person.LastRejection() == "posture: bu duruş için yer yok");
    table.person.Move(1);
    table.Run(4);
    CHECK(table.person.SetPosture("ayakta"));

    Walker wall("sivil", "", {}, {{{0.4, -5, 0}, {0.6, 5, 3}}});
    CHECK_FALSE(wall.person.SetPosture("yuzustu"));
    CHECK(wall.person.SetPosture("comelme"));
}

TEST_CASE("Kişi hiçbir hareketinde duvara girmez") {
    std::vector<Box> boxes = {{{-6, -6, 0}, {-5.8, 6, 3}}, {{5.8, -6, 0}, {6, 6, 3}}, {{-6, -6, 0}, {6, -5.8, 3}}, {{-6, 5.8, 0}, {6, 6, 3}},
                              {{1, 1, 0}, {3, 3, 0.75}},   {{-3, 1, 0.9}, {-1, 3, 1}}, {{1, -3, 0}, {1.4, -1, 1}}, {{-3, -3, 0}, {-2, -2, 2.5}},
                              {{-2, -1, 0}, {-1, -0.5, 0.2}}, {{-1.2, -1, 0}, {-1, -0.5, 0.4}}, {{3.5, -4, 1.9}, {5, 4, 2.1}}, {{0, 3.8, 0}, {0.3, 5.8, 3}}};
    const char* const postures[] = {"ayakta", "egik", "comelme", "dort_ayak", "yuzustu"};
    const char* const gaits[] = {"yuruyus", "kosu", "surat", "surat"};
    int accepted = 0, vaults = 0, moved = 0;
    for (unsigned seed = 1; seed <= 12; ++seed) {
        Walker w("sivil", "", {{0, 0, 0}, seed * 30.0}, boxes);
        const auto obstacles = std::make_shared<BoxObstacles>(boxes);
        const Definition& type = w.world.Get(w.id).GetDefinition();
        std::mt19937 random(seed);
        const auto pick = [&](double low, double high) { return std::uniform_real_distribution<double>(low, high)(random); };
        Vec3 last;
        for (int i = 0; i < 90 * 120; ++i) {
            if (i % 40 == 0) {
                w.person.Move(pick(-0.3, 1.5), pick(-0.6, 0.6));
                w.person.Turn(pick(-1, 1));
                w.person.SetGait(gaits[static_cast<int>(pick(0, 4))]);
                const double choice = pick(0, 1);
                if (choice < 0.3) accepted += w.person.SetPosture(postures[static_cast<int>(pick(0, 9)) % 5 * (pick(0, 1) < 0.5)]).accepted;
                else if (choice < 0.4) w.person.Jump();
                else if (choice < 0.7) vaults += w.person.Vault().accepted;
            }
            w.world.Step();
            const StatePacket packet = w.world.Get(w.id).Packet();
            if (packet.Value("vault") > 0) continue;  // aşarken bacaklar toplanır; indiği yer sonraki adımda denetlenir
            if (InsideWall(packet, type, *obstacles)) {
                CAPTURE(seed);
                CAPTURE(i);
                CAPTURE(packet.state.position.x);
                CAPTURE(packet.state.position.y);
                CAPTURE(packet.state.position.z);
                CAPTURE(packet.Find("posture_from")->text);
                CAPTURE(packet.Find("posture_to")->text);
                REQUIRE(false);
            }
            if (i % 120 == 0) {
                moved += Norm(packet.state.position - last) > 0.3;
                last = packet.state.position;
            }
        }
        CHECK(std::abs(w.Now().position.x) < 6);
        CHECK(std::abs(w.Now().position.y) < 6);
    }
    MESSAGE("kabul edilen duruş " << accepted << ", aşılan engel " << vaults << ", hareketli saniye " << moved);
    CHECK(accepted > 30);
    CHECK(vaults > 5);
    CHECK(moved > 300);
}

TEST_CASE("Duvara çarpan kişi durur, eğik çarpan duvar boyunca kayar") {
    Walker w("sivil", "", {}, {{{3, -20, 0}, {3.5, 20, 3}}});
    w.person.SetGait("surat");
    w.person.Move(1);
    w.Run(3);
    CHECK(w.Now().position.x == Approx(2.75).epsilon(0.05));
    CHECK(w.Now().position.x < 2.7501);
    CHECK(w.Speed() < 0.5);

    Walker slide("sivil", "", {{0, 0, 0}, 45}, {{{3, -30, 0}, {3.5, 20, 3}}});
    slide.person.Move(1);
    slide.Run(10);
    CHECK(slide.Now().position.x < 2.7501);
    CHECK(slide.Now().position.y < -6);
}

TEST_CASE("Basamaklı merdiven: yol boyunca 0,67-0,75 m/s, en üstte durur") {
    std::vector<Box> stairs;
    for (int i = 0; i < 20; ++i) stairs.push_back({{2 + 0.28 * i, -1, 0}, {2 + 0.28 * 20 + 3, 1, 0.17 * (i + 1)}});
    Walker w("sivil", "", {}, stairs);
    w.person.Move(1);
    while (w.Now().position.x < 2.8) w.world.Step();
    const Vec3 from = w.Now().position;
    double time = 0;
    while (w.Now().position.x < 6.8 && time < 30) {
        w.world.Step();
        time += World::kStep;
    }
    const double speed = Norm(w.Now().position - from) / time;
    MESSAGE("merdiven: " << speed << " m/s");
    CHECK(speed > 0.67);
    CHECK(speed < 0.75);
    w.Run(3);
    CHECK(w.Now().position.z == Approx(3.4));
    CHECK(w.Value("energy") > 0.9);
}

TEST_CASE("Zıplama ve düşme") {
    Walker w;
    REQUIRE(w.person.Jump());
    CHECK_FALSE(w.person.Jump());
    double top = 0, time = 0;
    do {
        w.world.Step();
        top = std::max(top, w.Now().position.z);
        time += World::kStep;
    } while (!w.Now().on_ground && time < 3);
    CHECK(top == Approx(0.4).epsilon(0.06));
    CHECK(time == Approx(2 * std::sqrt(2 * 0.4 / kGravity)).epsilon(0.05));

    Walker drop("sivil", "", {{0, 0, 3}, 0}, {{{-1, -1, 0}, {1, 1, 3}}});
    drop.Run(0.1);
    CHECK(drop.Now().on_ground);
    drop.person.Move(1);
    drop.Run(4);
    CHECK(drop.Now().position.z == 0);
    CHECK(drop.Value("landing_speed") == Approx(std::sqrt(2 * kGravity * 3)).epsilon(0.05));
}

TEST_CASE("Engel aşma: yükseklik sınırı ve arkası boş olma koşulu") {
    const auto try_vault = [](std::vector<Box> boxes) {
        Walker w("sivil", "", {}, std::move(boxes));
        w.person.Vault();
        const std::string reason = w.person.LastRejection();
        w.Run(3);
        return std::make_pair(reason, w.Now().position.x);
    };
    const auto low = try_vault({{{0.6, -2, 0}, {0.9, 2, 0.9}}});
    CHECK(low.first.empty());
    CHECK(low.second > 1.14);
    CHECK(try_vault({{{0.6, -2, 0}, {0.9, 2, 1.5}}}).first == "vault: engel aşabileceğinden yüksek");
    CHECK(try_vault({{{0.6, -2, 0}, {0.9, 2, 0.9}}, {{1.0, -2, 0}, {3, 2, 3}}}).first == "vault: engelin arkası boş değil");
    CHECK(try_vault({{{0.6, -2, 0}, {0.9, 2, 0.9}}, {{0.5, -2, 1.5}, {1.5, 2, 1.6}}}).first == "vault: engelin üstünde yer yok");
    CHECK(try_vault({}).first == "vault: önünde aşılacak engel yok");
}

TEST_CASE("El merdiveni: tırmanır, çatıya geçer, bırakınca düşer") {
    const std::vector<Box> house = {{{1, -3, 0}, {6, 3, 4}}};
    Walker w("asker", "", {}, house);
    w.world.SetLadders({{"cati", {0.9, 0, 0}, {0.9, 0, 4}, 0}});
    REQUIRE(w.person.GrabLadder());
    w.Run(1.5);
    CHECK_FALSE(w.person.Jump());
    w.person.Move(1);
    double time = 0;
    while (w.Now().position.z < 3 && time < 30) {
        w.world.Step();
        time += World::kStep;
    }
    CHECK(3 / time == Approx(0.4 * (1 - 0.5 * 22 / 80.0)).epsilon(0.03));
    w.Run(6);
    CHECK(w.Now().on_ground);
    CHECK(w.Now().position.z == 4);
    CHECK(w.Now().position.x > 1.25);

    Walker fall("sivil", "", {}, house);
    fall.world.SetLadders({{"cati", {0.9, 0, 0}, {0.9, 0, 4}, 0}});
    REQUIRE(fall.person.GrabLadder("cati"));
    fall.person.Move(1);
    fall.Run(6);
    REQUIRE(fall.Now().position.z > 1);
    REQUIRE(fall.person.ReleaseLadder());
    fall.person.Move(0);
    fall.Run(2);
    CHECK(fall.Now().position.z == 0);
    CHECK_FALSE(fall.person.ReleaseLadder());
    CHECK_FALSE(fall.person.GrabLadder("yok"));
}

TEST_CASE("Aynı kişi savaş uçağına ve otomobile biner, araç kütlesi kişininki kadar artar") {
    Walker w("savas_pilotu", "", {{4, 3, 0}, 0});
    const EntityId jet = w.world.Spawn("f16", "", {{0, 0, 2}, 0});
    const EntityId car = w.world.Spawn("otomobil", "", {{0, 20, 0}});
    w.Run(1);
    const double empty_jet = w.world.Get(jet).TotalMass(), empty_car = w.world.Get(car).TotalMass();
    const double self = w.world.Get(w.id).TotalMass();
    CHECK(self == Approx(90));

    CHECK_FALSE(w.person.EnterSeat());
    PersonTasks tasks(w.person);
    const auto finish = [&](double limit) {
        for (double t = 0; t < limit && tasks.State() == TaskState::Running; t += World::kStep) {
            tasks.Update(w.world);
            w.world.Step();
        }
        CAPTURE(tasks.Reason());
        REQUIRE(tasks.State() == TaskState::Done);
    };
    tasks.Board(jet, "pilot");
    finish(60);
    CHECK(w.world.Get(jet).TotalMass() == Approx(empty_jet + self));
    CHECK_FALSE(w.person.Move(1));
    CHECK_FALSE(w.person.SetPosture("comelme"));
    CHECK_FALSE(w.person.LeaveSeat());  // kemer takılı
    CHECK(w.person.LastRejection() == "leave_seat: kemer takılı");
    CHECK(w.person.Operate({"throttle", 0.5, ""}));
    CHECK(w.person.Operate({"engine", 1, ""}));
    CHECK_FALSE(w.person.Operate({"steer", 0.5, ""}));
    const Vec3 seat = w.world.Get(jet).GetState().position + w.world.Get(jet).GetState().orientation.ToMatrix() * Vec3{4.0, 0, 0.8};
    CHECK(Norm(w.Now().position - seat) < 0.01);
    w.person.Operate({"throttle", 0, ""});
    w.person.Operate({"engine", 0, ""});
    w.person.Operate({"parking_brake", 1, ""});
    w.Run(2);

    tasks.Leave();
    finish(40);
    CHECK(w.world.Get(jet).TotalMass() == Approx(empty_jet));
    CHECK(w.Now().on_ground);

    tasks.Board(car, "surucu", "kosu");
    finish(60);
    CHECK(w.world.Get(car).TotalMass() == Approx(empty_car + self));
    REQUIRE(w.person.Operate({"engine", 1, ""}));
    w.Run(2);
    REQUIRE(w.person.Operate({"gear", 0, "D"}));
    w.person.Operate({"parking_brake", 0, ""});
    REQUIRE(w.person.Operate({"throttle", 0.5, ""}));
    w.Run(5);
    CHECK(w.Speed() > 5);  // kişi araçla gider
    w.person.SetBelt(false);
    CHECK_FALSE(w.person.LeaveSeat());
    CHECK(w.person.LastRejection() == "leave_seat: araç durmuyor");
}

TEST_CASE("Koltuk: ayırma, nitelik, uzaklık, kapı ve yarıda kalma") {
    Walker w("sivil", "", {{-1.45, 1.45, 0}, 0});
    World& world = w.world;
    const EntityId car = world.Spawn("otomobil", "", {{0, 0, 0}});
    const EntityId jet = world.Spawn("f16", "", {{100, 0, 2}, 0});
    const EntityId bus = world.Spawn("otobus", "", {{0, 50, 0}});
    PersonApi other(world, world.Spawn("polis", "", {{-1.45, 2.5, 0}, 0}));
    w.Run(1);

    CHECK_FALSE(w.person.ReserveSeat(jet, "pilot"));
    CHECK(w.person.LastRejection() == "reserve_seat: 'pilot' koltuğu 'savas_ucagi_pilotu' niteliği istiyor");
    CHECK_FALSE(w.person.ReserveSeat(car, "tavan"));
    REQUIRE(w.person.ReserveSeat(car, "surucu"));
    CHECK_FALSE(other.ReserveSeat(car, "surucu"));
    CHECK(other.ReserveSeat(car, "on_yolcu"));
    CHECK_FALSE(other.EnterSeat());  // araç öbür yanda
    REQUIRE(w.person.ReserveSeat(car, "arka_sol"));  // fikir değiştirince öncekini bırakır
    REQUIRE(other.ReserveSeat(car, "surucu"));

    // Araç kalkarsa biniş yarıda kalır.
    REQUIRE(w.person.EnterSeat());
    w.Run(1);
    CHECK(w.person.Seat().phase == SeatPhase::Entering);
    DriverApi driver(world.Get(car));
    driver.StartEngine();
    w.Run(1.5);
    REQUIRE(w.person.Seat().phase == SeatPhase::Entering);
    driver.SetGear("D");
    driver.SetParkingBrake(false);
    driver.SetDrive(0, 0.6, 0);
    w.Run(1);
    CHECK(w.person.Seat().phase == SeatPhase::None);
    CHECK(w.person.Seat().cancelled == "araç hareket etti");
    CHECK(w.Now().on_ground);
    CHECK(world.Get(car).FindSeat("arka_sol")->occupied == false);

    // Otobüsün ön kapısı kapalıyken binilmez.
    Walker rider("sivil", "", {{1.9, -1.8, 0}, 0});
    const EntityId coach = rider.world.Spawn("otobus", "", {{0, 0, 0}});
    rider.Run(1);
    REQUIRE(rider.person.ReserveSeat(coach, "yolcu_05"));
    CHECK_FALSE(rider.person.EnterSeat());
    CHECK(rider.person.LastRejection() == "enter_seat: 'on' kapısı kapalı");
    DriverApi(rider.world.Get(coach)).SetDoor("on", true);
    rider.Run(2.5);
    REQUIRE(rider.person.EnterSeat());
    rider.Run(6.5);
    REQUIRE(rider.person.Seat().phase == SeatPhase::Seated);
    CHECK(rider.person.SeatControls().empty());
    CHECK_FALSE(rider.person.Operate({"steer", 1, ""}));

    // Araç silinirse kişi ayakta kalır.
    rider.world.Remove(coach);
    rider.Run(2);
    CHECK(rider.person.Seat().phase == SeatPhase::None);
    CHECK(rider.Now().on_ground);
    CHECK(rider.Now().position.z == 0);
    CHECK(rider.person.Move(1));
    static_cast<void>(bus);
}

TEST_CASE("Çıkış doluyken inilmez, kişi silinince koltuk boşalır") {
    Walker w("sivil", "", {{-1.45, 1.45, 0}, 0});
    const EntityId car = w.world.Spawn("otomobil", "", {{0, 0, 0}});
    w.Run(0.5);
    REQUIRE(w.person.ReserveSeat(car, "surucu"));
    REQUIRE(w.person.EnterSeat());
    w.Run(4.2);
    REQUIRE(w.person.Seat().phase == SeatPhase::Seated);
    w.world.SetObstacles(std::make_shared<BoxObstacles>(std::vector<Box>{{{-5, 1.2, 0}, {5, 1.6, 3}}}));
    CHECK_FALSE(w.person.LeaveSeat());
    CHECK(w.person.LastRejection() == "leave_seat: çıkış dolu");
    w.world.SetObstacles(nullptr);
    CHECK(w.person.LeaveSeat());
    w.world.Remove(w.id);
    CHECK(w.world.Get(car).ExtraMass() == 0);
    CHECK_FALSE(w.world.Get(car).FindSeat("surucu")->occupied);
}

TEST_CASE("Altı meslek yalnızca veridir") {
    for (const auto& [type, load] : std::vector<std::pair<std::string, double>>{
             {"asker", 22}, {"polis", 9.7}, {"itfaiyeci", 23}, {"savas_pilotu", 10}, {"sivil_pilot", 5}, {"sivil", 0}}) {
        CAPTURE(type);
        Walker w(type);
        w.person.Move(1);
        w.Run(2);
        CHECK(w.Value("load_kg") == Approx(load));
        CHECK(w.Speed() > 0.9);
        CHECK(w.world.Get(w.id).GetDefinition().Family() == "human");
        for (const auto& item : w.world.Get(w.id).Packet().equipment) CHECK(item.state != SubsystemState::Faulted);
    }
    Walker police("polis");
    CHECK(police.person.Gesture("dur"));
    police.Run(1);
    CHECK(police.Text("gesture") == "dur");
    police.Run(2.5);
    CHECK(police.Text("gesture").empty());
    CHECK(police.person.Send({"omuz.power", 0, ""}));  // telsizin kendi kumandası
}

TEST_CASE("Sivilin yürüyüşü yaşa ve cinsiyete göre değişir") {
    const auto walk = [](double age, const char* sex, const char* gait) {
        Walker w;
        REQUIRE(w.person.SetProfile(age, sex));
        return w.SteadySpeed(gait);
    };
    CHECK(walk(23.5, "erkek", "yuruyus") == Approx(1.18).epsilon(0.01));
    CHECK(walk(64.5, "kadin", "yuruyus") == Approx(1.05).epsilon(0.01));
    CHECK(walk(82.5, "kadin", "kol") == Approx(1.28).epsilon(0.01));
    CHECK(walk(44.5, "erkek", "kol") == Approx(1.75).epsilon(0.01));
    CHECK(walk(75, "erkek", "surat") < walk(25, "erkek", "surat"));
    Walker child;
    CHECK_FALSE(child.person.SetProfile(9, "kadin"));
    CHECK_FALSE(Walker("asker").person.SetProfile(30, "erkek"));
}

TEST_CASE("Eylemler: noktalardan geçer, önündekini izler, engelde vazgeçer") {
    Walker w;
    PersonTasks tasks(w.person);
    tasks.GoAlong({{10, 0, 0}, {10, 8, 0}, {0, 8, 0}}, "kosu");
    double time = 0;
    while (tasks.Update(w.world) == TaskState::Running && time < 60) {
        w.world.Step();
        time += World::kStep;
    }
    CHECK(tasks.State() == TaskState::Done);
    w.Run(1);
    CHECK(std::hypot(w.Now().position.x, w.Now().position.y - 8) < 0.4);
    CHECK(w.Speed() < 0.05);
    CHECK(time < 20);

    PersonApi leader(w.world, w.world.Spawn("asker", "", {{3, 8, 0}, 0}));
    leader.SetGait("kol");
    leader.Move(1);
    tasks.Follow(leader.Id(), 1.5);
    double closest = 1e9;
    for (int i = 0; i < 30 * 120; ++i) {
        tasks.Update(w.world);
        w.world.Step();
        closest = std::min(closest, Norm(leader.Body().GetState().position - w.Now().position));
    }
    const double gap = Norm(leader.Body().GetState().position - w.Now().position);
    MESSAGE("izleme aralığı: " << gap << " m, en az " << closest);
    CHECK(gap == Approx(0.36 + 1.06 * 1.48).epsilon(0.15));
    CHECK(closest > 1.2);

    Walker blocked("sivil", "", {}, {{{3, -50, 0}, {3.5, 50, 3}}});
    PersonTasks stuck(blocked.person);
    stuck.GoTo(10, 0);
    for (int i = 0; i < 20 * 120 && stuck.Update(blocked.world) == TaskState::Running; ++i) blocked.world.Step();
    CHECK(stuck.State() == TaskState::Failed);
    CHECK(stuck.Reason() == "hedefe yaklaşamıyor");
}

TEST_CASE("Durum paketindeki gelecek yol 1 saniye sonra bulunulan yere çıkar") {
    Walker w;
    w.person.SetGait("kosu");
    w.person.Move(1);
    w.person.Turn(0.5);
    w.Run(4);
    const StatePacket packet = w.world.Get(w.id).Packet();
    REQUIRE(packet.path.size() == 10);
    w.Run(0.5);
    CHECK(Norm(packet.path[4] - w.Now().position) < 0.08);
    w.Run(0.5);
    CHECK(Norm(packet.path[9] - w.Now().position) < 0.2);
}

TEST_CASE("Bakış boyun sınırında durur ve yatık araçta da çalışır") {
    Walker w;
    w.person.Look(1, -1);
    w.Run(1);
    CHECK(w.Value("look_yaw") == Approx(70));
    CHECK(w.Value("look_pitch") == Approx(-50));
    CHECK_THROWS_AS(PersonApi(w.world, w.world.Spawn("otomobil", "", {{0, 20, 0}})), std::invalid_argument);
}

TEST_CASE("1000 kişi gerçek zamandan hızlı") {
    World world(Library());
    std::vector<PersonApi> crowd;
    const char* const types[] = {"asker", "polis", "itfaiyeci", "savas_pilotu", "sivil_pilot", "sivil"};
    for (int i = 0; i < 1000; ++i) {
        crowd.emplace_back(world, world.Spawn(types[i % 6], "", {{(i % 40) * 3.0, (i / 40) * 3.0, 0}, i * 7.0}));
        crowd.back().SetGait(i % 3 ? "yuruyus" : "kosu");
        crowd.back().Move(1);
        crowd.back().Turn((i % 5 - 2) * 0.1);
    }
    double best = 1e9;
    for (int round = 0; round < 4; ++round) {
        const auto start = std::chrono::steady_clock::now();
        for (int i = 0; i < 120; ++i) world.Step();
        best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count());
    }
    MESSAGE("1000 kişi: 1 s benzetim " << best << " s");
    CHECK(best < 0.6);
}

TEST_CASE("Sonuç iş parçacığı sayısına bağlı değil") {
    const auto run = [](int threads) {
        World world(Library());
        world.SetThreads(threads);
        world.SetWind({3, -2, 0});
        const char* const types[] = {"f16", "ah1p", "anka", "phantom3_adv", "otomobil", "tir", "asker", "sivil"};
        for (int i = 0; i < 64; ++i) {
            const std::string type = types[i % 8];
            const bool flies = i % 8 < 4;
            const EntityId id = world.Spawn(type, "", {{i * 40.0, 0, flies ? 800.0 : 0.0}, i * 5.0, i % 8 == 0 ? 180.0 : i % 8 == 2 ? 50.0 : 0.0, true});
            Entity& entity = world.Get(id);
            for (const char* control : {"throttle", "steer", "roll", "move_forward", "turn"}) entity.Send({control, 0.3, ""});
        }
        for (int i = 0; i < 240; ++i) world.Step();
        std::vector<Vec3> places;
        for (const EntityId id : world.Ids()) places.push_back(world.Get(id).GetState().position);
        return places;
    };
    const auto one = run(1), many = run(6);
    REQUIRE(one.size() == many.size());
    for (std::size_t i = 0; i < one.size(); ++i) {
        CAPTURE(i);
        CHECK(one[i].x == many[i].x);
        CHECK(one[i].y == many[i].y);
        CHECK(one[i].z == many[i].z);
    }
}

TEST_CASE("1000 kişi ve 500 uçak birlikte gerçek zamandan hızlı") {
    World world(Library());
    world.SetThreads(std::clamp(static_cast<int>(std::thread::hardware_concurrency()) - 2, 1, 8));
    for (int i = 0; i < 500; ++i) world.Spawn("f16", "", {{50.0 * i, 0, 3000}, 0, 150, true, 0.7});
    for (int i = 0; i < 1000; ++i) {
        Entity& person = world.Get(world.Spawn(i % 2 ? "asker" : "sivil", "", {{(i % 40) * 3.0, (i / 40) * 3.0, 0}, i * 7.0}));
        person.Send({"move_forward", 1, ""});
    }
    double best = 1e9;
    for (int round = 0; round < 3; ++round) {
        const auto start = std::chrono::steady_clock::now();
        for (int i = 0; i < 120; ++i) world.Step();
        best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count());
    }
    MESSAGE("1000 kişi + 500 F-16: 1 s benzetim " << best << " s");
    CHECK(best < 1.0);
}

TEST_CASE("Kişi kayanın içinden geçmez; üstüne kaya gelen dışarı yürür") {
    Walker w("asker");
    const auto solids = Boulders(1.5, {{8, 0.3, -0.2}});
    w.world.SetObstacles(solids);
    w.person.SetGait("kosu");
    w.person.Move(1);
    bool inside = false;
    for (int i = 0; i < 12 * 120; ++i) {
        w.world.Step();
        inside |= InsideWall(w.world.Get(w.id).Packet(), w.world.Get(w.id).GetDefinition(), *solids);
    }
    CHECK_FALSE(inside);
    MESSAGE("koşan kişi ", w.Now().position.x, " ", w.Now().position.y);

    Walker buried("asker");
    buried.world.SetObstacles(Boulders(1.5, {{0.2, 0.1, -0.2}}));
    buried.person.Move(1);
    buried.Run(6);
    CHECK(buried.Now().position.x > 3);
}
