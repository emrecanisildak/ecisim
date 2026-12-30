// Aldatıcı atıcıları, bırakılan yükün düşüşü ve patlama olayı.
#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <fstream>

#include "simcore/cockpit_api.h"
#include "simcore/scenario.h"
#include "support.h"

using namespace simcore;
using doctest::Approx;

namespace {

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{test::ShippedData()});
    return library;
}
void Run(World& world, double seconds) {
    for (int i = 0; i < std::lround(seconds / World::kStep); ++i) world.Step();
}
double Value(World& world, EntityId id, const char* name) { return world.Get(id).Packet().Value(name); }

}  // namespace

TEST_CASE("Atıcı: diziyi aralıkla atar, bitince ve yerde reddeder, başa dönünce dolar") {
    World world(Library());
    const StartState start{{0, 0, 3000}, 0, 220, true};
    const EntityId id = world.Spawn("f16", "", start);
    Entity& jet = world.Get(id);
    CHECK(Value(world, id, "flare_left") == 60);
    REQUIRE(jet.Send({"flare", 1, ""}));
    world.Step();
    CHECK(Value(world, id, "flare_fired") == 2);  // iki yandan birer tane
    Run(world, 0.2);
    CHECK(Value(world, id, "flare_fired") == 2);
    Run(world, 0.3);
    CHECK(Value(world, id, "flare_fired") == 4);
    Run(world, 2);
    CHECK(Value(world, id, "flare_fired") == 4);
    CHECK(Value(world, id, "chaff_fired") == 0);

    REQUIRE(jet.Send({"flare", 10, ""}));
    REQUIRE(jet.Send({"flare", 0, ""}));  // diziyi keser
    Run(world, 1);
    CHECK(Value(world, id, "flare_fired") == 4);

    for (int i = 0; i < 2; ++i) jet.Send({"flare", 10, ""});
    Run(world, 12);
    CHECK(Value(world, id, "flare_left") == 0);
    CHECK(Value(world, id, "flare_fired") == 60);
    CHECK(jet.Send({"flare", 1, ""}).reason == "fişek bitti");
    CHECK(jet.Send({"chaff", 1, ""}).accepted);

    jet.Reset(start, world.GetEnvironment());
    CHECK(Value(world, id, "flare_left") == 60);
    CHECK(Value(world, id, "flare_fired") == 60);  // geri sarılmaz: aynı anda yeniden atılsa da çizen taraf artışı görür
    REQUIRE(jet.Send({"flare", 1, ""}));
    Run(world, 0.1);
    CHECK(Value(world, id, "flare_fired") == 62);

    const EntityId parked = world.Spawn("f16", "", {{0, 100, 0}, 0, 0, false});
    Run(world, 1);
    CHECK(world.Get(parked).Send({"flare", 1, ""}).reason == "fişek yerde atılmaz");
    const EntityId airliner = world.Spawn("b737_800", "", {{0, 300, 3000}, 0, 200, true});
    CHECK_FALSE(world.Get(airliner).Send({"flare", 1, ""}));
    CHECK(world.Get(airliner).Packet().Find("flare_left") == nullptr);
}

TEST_CASE("Bırakılan yük balistik düşer; mühimmat patlar, tank yalnızca çarpar") {
    World world(Library());
    const EntityId drone = world.Spawn("tb2", "", {{0, 0, 0}, 0, 0, false});
    const EntityId jet = world.Spawn("f16", "f16_iki_tank", {{0, 0, 1000}, 0, 150, true});
    (void)drone;
    const double mass = world.Get(jet).ExtraMass();
    REQUIRE(ReleaseStore(world.Get(jet), "kanat_ic_sol"));
    CHECK(world.Get(jet).ExtraMass() < mass);
    world.Step();
    REQUIRE(world.Falling().size() == 1);
    CHECK(world.Falling()[0].store.equipment == "tank_yer_tutucu");
    CHECK(world.Falling()[0].store.position.y > 1);  // sol: +y
    CHECK(world.Falling()[0].store.velocity.x == Approx(150).epsilon(0.05));
    double seconds = 0;
    while (!world.Falling().empty() && seconds < 40) Run(world, 0.1), seconds += 0.1;
    // Direnç düşüşü geciktirir, boşluktaki süre alt sınırdır.
    CHECK(seconds > std::sqrt(2 * 995 / kGravity) - 0.2);
    CHECK(seconds < 20);
    REQUIRE(world.Bursts().size() == 1);
    const Burst& hit = world.Bursts()[0];
    CHECK(hit.kind == Burst::Kind::Impact);
    CHECK(hit.on_ground);
    CHECK(hit.position.z == Approx(0));
    CHECK(hit.position.x > 500);
    CHECK(hit.position.x < 150 * seconds + 5);
}

TEST_CASE("Mühimmat: ateş topunun boyu ekipman dosyasından gelir") {
    World world(Library());
    const EntityId id = world.Spawn("anka", "anka_siha", {{0, 0, 600}, 90, 50, true});
    Entity& drone = world.Get(id);
    std::string store;
    for (const MountPoint& m : drone.Mounts())
        if (const Subsystem* s = drone.Find(m.name); s && s->Releasable()) store = m.name;
    REQUIRE_FALSE(store.empty());
    REQUIRE(ReleaseStore(drone, store));
    Run(world, 20);
    CHECK(world.Falling().empty());
    REQUIRE(world.Bursts().size() == 1);
    CHECK(world.Bursts()[0].kind == Burst::Kind::Blast);
    CHECK(world.Bursts()[0].size == 6);
    CHECK_THROWS(world.Explode({0, 0, 0}, 0, Burst::Kind::Blast));
    world.Explode({0, 0, 500}, 5, Burst::Kind::Fuel);
    CHECK_FALSE(world.Bursts().back().on_ground);
    CHECK(world.Bursts().back().number == 2);
}

TEST_CASE("Senaryo: zamanlı patlama ve kaçınırken aldatıcı") {
    const Region region = Region::Load(std::filesystem::path(SIMCORE_DATA_DIR) / "../../sim-host/regions/konya");
    Json json = Json::parse(R"({"name": "x",
        "events": [{"type": "patlama", "at_s": 1, "every_s": 2, "latitude": 37.98, "longitude": 32.57, "size_m": 10, "kind": "yakit"}],
        "entities": [
          {"id": "a", "type": "f16", "latitude": 37.98, "longitude": 32.56, "height_m": 2000, "tasks": [{"type": "kacin", "manoeuvre": "zikzak", "seconds": 8}]},
          {"id": "b", "type": "f16", "latitude": 37.90, "longitude": 32.56, "height_m": 2000, "tasks": [{"type": "kacin", "manoeuvre": "zikzak", "seconds": 8, "decoys": false}]}]})");
    ScenarioRun run(json, region, Library());
    for (int i = 0; i < 120 * 6; ++i) run.Step();
    REQUIRE(run.GetWorld().Bursts().size() == 3);  // 1, 3, 5
    CHECK(run.GetWorld().Bursts()[0].time == Approx(1).epsilon(0.02));
    CHECK(run.GetWorld().Bursts()[2].kind == Burst::Kind::Fuel);
    CHECK(run.GetWorld().Bursts()[0].on_ground);
    CHECK(Value(run.GetWorld(), run.Actors()[0].entity, "flare_fired") == 8);  // 0. ve 3. saniyede birer dizi
    CHECK(Value(run.GetWorld(), run.Actors()[0].entity, "chaff_fired") == 8);
    CHECK(Value(run.GetWorld(), run.Actors()[1].entity, "flare_fired") == 0);

    json["events"][0]["kind"] = "nükleer";
    CHECK_THROWS_WITH(ScenarioRun(json, region, Library()), "events[0].kind: 'nükleer' yok; patlayici, yakit, carpma");
}

TEST_CASE("Sis havanı: araç yerde dururken de atar") {
    World world(Library());
    const EntityId id = world.Spawn("altay", "", {{0, 0, 0}, 0, 0, true});
    REQUIRE(world.Get(id).Send({"smoke", 1}));
    Run(world, 1);
    CHECK(Value(world, id, "smoke_fired") == 8);
    CHECK(Value(world, id, "smoke_left") == 8);
    REQUIRE(world.Get(id).Send({"smoke", 1}));
    Run(world, 1);
    CHECK(world.Get(id).Send({"smoke", 1}).reason == "sis bombası bitti");
}

TEST_CASE("Süren etkiler: fişek alçalır, hortum gezer, biten etki dağılınca kalkar") {
    World world(Library());
    world.SetWind({3, 0, 0});
    CHECK_THROWS(world.Begin({Effect::Kind::Fire, {0, 0, 0}, 10, 0}));
    CHECK_THROWS(world.Begin({Effect::Kind::Fire, {0, 0, 0}, 0, 3}));
    CHECK(world.Begin({Effect::Kind::Fire, {50, 0, 80}, 5, 3}) == 1);
    CHECK(world.Begin({Effect::Kind::Illumination, {0, 0, 90}, 60, 1}) == 2);
    CHECK(world.Begin({Effect::Kind::Whirl, {0, 0, 0}, 60, 4}) == 3);
    CHECK(world.Effects()[0].position.z == 0);  // yangın yerdedir
    Run(world, 10);
    REQUIRE(world.Effects().size() == 3);
    CHECK(world.Effects()[0].position.x == 50);
    CHECK(world.Effects()[1].position.z == Approx(45).epsilon(0.02));
    CHECK(world.Effects()[1].position.x == Approx(30).epsilon(0.02));
    CHECK(world.Effects()[2].position.x > 3);
    CHECK(world.Effects()[2].position.x < 38);
    CHECK(world.Effects()[2].position.z == 0);
    Run(world, 15);
    CHECK(world.Effects()[1].duration == Approx(20).epsilon(0.02));  // yere değince söndü
    Run(world, 5 + World::kEffectFade - 24);
    REQUIRE(world.Effects().size() == 2);                            // yangının dumanı dağıldı
    CHECK(world.Effects()[0].number == 2);
}

TEST_CASE("Senaryo: süren etkiler") {
    const Region region = Region::Load(std::filesystem::path(SIMCORE_DATA_DIR) / "../../sim-host/regions/konya");
    Json json = Json::parse(R"({"name": "x",
        "events": [{"type": "yangin", "at_s": 1, "latitude": 37.98, "longitude": 32.57, "size_m": 6},
                   {"type": "isaret_dumani", "at_s": 1, "latitude": 37.98, "longitude": 32.58, "color": "mor"},
                   {"type": "aydinlatma", "at_s": 1, "every_s": 3, "latitude": 37.98, "longitude": 32.59},
                   {"type": "sis_perdesi", "at_s": 1, "latitude": 37.98, "longitude": 32.60, "heading_deg": 90},
                   {"type": "toz_hortumu", "at_s": 1, "latitude": 37.98, "longitude": 32.61},
                   {"type": "aniz_yangini", "at_s": 1, "latitude": 37.98, "longitude": 32.62, "size_m": 200, "speed_mps": 0.5}],
        "entities": [{"id": "a", "type": "otomobil", "latitude": 37.98, "longitude": 32.56}]})");
    ScenarioRun run(json, region, Library());
    for (int i = 0; i < 120 * 5; ++i) run.Step();
    const std::vector<Effect>& all = run.GetWorld().Effects();
    REQUIRE(all.size() == 7);  // aydınlatma 1. ve 4. saniyede
    CHECK(all[0].size == 6);
    CHECK(all[0].duration == 600);
    CHECK(all[1].color.z > all[1].color.y);
    const double ground = region.Ground(all[2].position.x, all[2].position.y);
    CHECK(all[2].position.z - ground == Approx(450 - 4.5 * 4).epsilon(0.05));
    CHECK(all[3].heading == Approx(90).epsilon(0.03));
    CHECK(all[5].kind == Effect::Kind::Field);
    CHECK(all[5].size == 200);
    CHECK(all[5].width == 40);
    CHECK(all[5].speed == 0.5);
    CHECK(all[5].duration == 600);
    CHECK(all[5].position.z == Approx(region.Ground(all[5].position.x, all[5].position.y)));
    CHECK(run.GetWorld().Bursts().empty());

    json["events"][1]["color"] = "pembe";
    CHECK_THROWS_WITH(ScenarioRun(json, region, Library()), "events[1].color: 'pembe' yok; beyaz, kirmizi, yesil, sari, mor, turuncu");
    json["events"][1] = {{"type", "yangın"}, {"at_s", 1}};
    CHECK_THROWS_WITH(ScenarioRun(json, region, Library()), "events[1].type: 'yangın' yok; patlama, yangin, isaret_dumani, sis_perdesi, aydinlatma, toz_hortumu, aniz_yangini");
}
