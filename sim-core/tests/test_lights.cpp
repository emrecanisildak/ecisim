#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <algorithm>

#include "simcore/crew_lights.h"
#include "simcore/world.h"
#include "support.h"

using namespace simcore;

namespace {

REGISTER_MOTION("test_motion", test::TestMotion);

std::shared_ptr<EntityLibrary> Shipped() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{test::ShippedData()});
    return library;
}

const Readout* Find(const StatePacket& packet, const std::string& name) {
    const auto it = std::find_if(packet.readouts.begin(), packet.readouts.end(), [&](const Readout& r) { return r.name == name; });
    return it == packet.readouts.end() ? nullptr : &*it;
}
bool Lit(World& world, EntityId id, const std::string& light) {
    const StatePacket packet = world.Get(id).Packet();
    const Readout* const r = Find(packet, "light." + light);
    REQUIRE_MESSAGE(r, light);
    return r->value > 0.5;
}
void Run(World& world, double seconds) {
    for (int i = 0; i < std::lround(seconds * 120); ++i) world.Step();
}
std::string Refusal(const std::string& lights) {
    test::TempData data;
    data.Write("entities/arac.json", R"({"id": "arac", "motion": "test_motion", "display_name": "Araç", "mass_includes_crew": true, "mass_kg": 100, )" + lights + "}");
    try {
        World world(data.Library());
        world.Spawn("arac");
    } catch (const std::exception& e) {
        return e.what();
    }
    return "";
}

}  // namespace

TEST_CASE("far anahtarı: park, kısa, uzun ve gündüz farı") {
    World world(Shipped());
    const EntityId id = world.Spawn("otomobil", "", {{0, 0, 0}, 0, 0, true});
    Entity& car = world.Get(id);
    world.Step();
    CHECK(Lit(world, id, "gunduz_fari"));
    CHECK_FALSE(Lit(world, id, "park"));
    CHECK(car.Send({"headlights", 0, "kisa"}));
    CHECK_FALSE(Lit(world, id, "gunduz_fari"));
    CHECK(Lit(world, id, "park"));
    CHECK(Lit(world, id, "kisa_far"));
    CHECK_FALSE(Lit(world, id, "uzun_far"));
    CHECK(car.Send({"headlights", 3, ""}));
    CHECK(Lit(world, id, "uzun_far"));
    CHECK(Find(car.Packet(), "headlights")->text == "uzun");
    CHECK_FALSE(car.Send({"headlights", 0, "sis"}));
    CHECK_FALSE(car.Send({"headlights", 4, ""}));
    CHECK(Lit(world, id, "uzun_far"));
}

TEST_CASE("stop ve geri vites lambası kumandayı izler") {
    World world(Shipped());
    const EntityId id = world.Spawn("otomobil", "", {{0, 0, 0}, 0, 0, true});
    Entity& car = world.Get(id);
    world.Step();
    CHECK_FALSE(Lit(world, id, "fren"));
    car.Send({"brake", 0.5, ""});
    world.Step();
    CHECK(Lit(world, id, "fren"));
    CHECK_FALSE(Lit(world, id, "geri"));
    CHECK(car.Send({"gear", 0, "R"}));
    world.Step();
    CHECK(Lit(world, id, "geri"));
    car.Send({"brake", 0, ""});
    world.Step();
    CHECK_FALSE(Lit(world, id, "fren"));
}

TEST_CASE("sinyal açıldığı anda yanar ve dakikada 60-120 kez yanıp söner") {
    World world(Shipped());
    const EntityId id = world.Spawn("otomobil");
    world.Step();
    world.Get(id).Send({"indicator", 0, "sol"});
    CHECK(Lit(world, id, "sinyal_sol"));
    int changes = 0;
    bool last = true;
    for (int i = 0; i < 60 * 120; ++i) {
        world.Step();
        const bool lit = Lit(world, id, "sinyal_sol");
        changes += lit && !last;
        last = lit;
        REQUIRE_FALSE(Lit(world, id, "sinyal_sag"));
    }
    CHECK(changes >= 60);
    CHECK(changes <= 120);
    world.Get(id).Send({"indicator", 0, "dortlu"});
    CHECK(Lit(world, id, "sinyal_sol"));
    CHECK(Lit(world, id, "sinyal_sag"));
    world.Get(id).Send({"indicator", 0, "kapali"});
    CHECK_FALSE(Lit(world, id, "sinyal_sol"));
}

TEST_CASE("ağır araçta retarder da stop lambasını yakar, otobüsün kapı lambası kapıyı izler") {
    World world(Shipped());
    const EntityId bus = world.Spawn("otobus", "", {{0, 0, 0}, 0, 0, true});
    world.Step();
    CHECK_FALSE(Lit(world, bus, "kapi"));
    world.Get(bus).Send({"brake", 1, ""});
    Run(world, 1);
    CHECK(world.Get(bus).Send({"door_on", 1, ""}));
    Run(world, 1);
    CHECK(Lit(world, bus, "kapi"));

    const EntityId truck = world.Spawn("tir", "", {{0, 50, 0}, 0, 20, true});
    world.Step();
    CHECK_FALSE(Lit(world, truck, "fren"));
    CHECK(world.Get(truck).Send({"retarder", 3, ""}));
    world.Step();
    CHECK(Lit(world, truck, "fren"));
}

TEST_CASE("iniş farı yalnızca iniş takımı açıkken yanar, seyir ışığı baştan açıktır") {
    World world(Shipped());
    const EntityId jet = world.Spawn("f16", "", {{0, 0, 2000}, 0, 180, true});
    world.Step();
    CHECK(Lit(world, jet, "seyir"));
    CHECK(world.Get(jet).Send({"landing_light", 0, "inis"}));
    world.Get(jet).Send({"gear", 0, ""});
    Run(world, 10);
    REQUIRE(Find(world.Get(jet).Packet(), "gear_position")->value < 0.5);
    CHECK_FALSE(Lit(world, jet, "inis_fari"));
    world.Get(jet).Send({"gear", 1, ""});
    Run(world, 10);
    CHECK(Lit(world, jet, "inis_fari"));
    CHECK(Lit(world, jet, "taksi_fari"));

    // Başlatmanın hemen ardından, ilk adımdan önce verilen takım komutu da geçerlidir.
    const EntityId landing = world.Spawn("f16", "", {{0, 300, 2000}, 0, 180, true});
    CHECK(world.Get(landing).Send({"gear", 1, ""}));
    Run(world, 10);
    CHECK(Find(world.Get(landing).Packet(), "gear_position")->value > 0.99);

    const EntityId ground = world.Spawn("anka");  // insansızda kokpit ışığı yoktur
    CHECK_FALSE(world.Get(ground).Send({"cockpit_light", 1, ""}));
    CHECK_FALSE(Find(world.Get(ground).Packet(), "light.kokpit"));
}

TEST_CASE("drone'un durum ışığı kipi ve bağlantıyı gösterir") {
    World world(Shipped());
    const EntityId id = world.Spawn("phantom3_adv", "", {{0, 0, 0}, 0, 0, true});
    const auto seen = [&](const std::string& light) {
        bool any = false;
        for (int i = 0; i < 3 * 120; ++i) {
            world.Step();
            any |= Lit(world, id, light);
        }
        return any;
    };
    CHECK(seen("durum_yesil"));
    CHECK_FALSE(seen("durum_sari"));
    CHECK(world.Get(id).Send({"flight_mode", 0, "A"}));
    CHECK(seen("durum_sari"));
    CHECK_FALSE(seen("durum_yesil"));
    world.Get(id).Send({"link", 0, ""});
    Run(world, 3);
    CHECK(seen("durum_sari_hizli"));
    CHECK_FALSE(seen("durum_sari"));
}

TEST_CASE("yeniden başlatma anahtarları ilk konumuna alır, ışıklar hareketi değiştirmez") {
    World world(Shipped());
    const StartState start{{0, 0, 0}, 0, 15, true};
    const EntityId plain = world.Spawn("otomobil", "", start);
    World other(Shipped());
    const EntityId lit = other.Spawn("otomobil", "", start);
    other.Get(lit).Send({"headlights", 0, "uzun"});
    other.Get(lit).Send({"indicator", 0, "dortlu"});
    Run(world, 3);
    Run(other, 3);
    CHECK(world.Get(plain).GetState().position.x == other.Get(lit).GetState().position.x);
    CHECK(world.Get(plain).GetState().velocity.x == other.Get(lit).GetState().velocity.x);
    other.Get(lit).Reset(start, other.GetEnvironment());
    CHECK_FALSE(Lit(other, lit, "uzun_far"));
    CHECK_FALSE(Lit(other, lit, "sinyal_sol"));
}

TEST_CASE("bozuk ışık verisi nedenini söyleyerek reddedilir") {
    const std::string sw = R"("light_switches": [{"name": "far", "options": ["kapali", "acik"]}], )";
    CHECK(Refusal(sw + R"("lights": [{"name": "a", "switch": "far", "on": ["acik"]}])") == "");
    CHECK(Refusal(sw + R"("lights": [{"name": "a", "switch": "fra", "on": ["acik"]}])").find("'fra' anahtarı yok") != std::string::npos);
    CHECK(Refusal(sw + R"("lights": [{"name": "a", "switch": "far", "on": ["uzun"]}])").find("'uzun' konumu yok") != std::string::npos);
    CHECK(Refusal(sw + R"("lights": [{"name": "a"}])").find("'switch' veya 'when' gerekli") != std::string::npos);
    CHECK(Refusal(sw + R"("lights": [{"name": "a", "when": [{"value": "vites", "is": ["R"]}]}])").find("'vites' adlı okunan değer yok") != std::string::npos);
    CHECK(Refusal(sw + R"("lights": [{"name": "a", "switch": "far", "on": ["acik"], "blink_s": [0.5]}])").find("çift sayıda") != std::string::npos);
    CHECK(Refusal(R"("light_switches": [{"name": "far", "options": ["kapali"], "initial": "acik"}])").find("'acik' konumu yok") != std::string::npos);
}

TEST_CASE("Güneşin yüksekliği mevsime ve saate uyar") {
    const Geodetic konya{37.87, 32.48, 0};
    CHECK(SunHeight(konya, {2026, 6, 21, 12.84}, 3) == doctest::Approx(75.6).epsilon(0.02));  // 90 - enlem + eğiklik
    CHECK(SunHeight(konya, {2026, 12, 21, 12.84}, 3) == doctest::Approx(28.7).epsilon(0.03));
    CHECK(SunHeight(konya, {2026, 9, 20, 18.5}, 3) > 0);
    CHECK(SunHeight(konya, {2026, 9, 20, 19.5}, 3) < -5);
    CHECK(SunHeight(konya, {2026, 9, 20, 0.84}, 3) < -45);
}

TEST_CASE("Mürettebat ışıkları karanlığa ve uçuşa göre açar, elle yapılan seçime karışmaz") {
    World world(Shipped());
    CrewLights crew;
    const EntityId car = world.Spawn("otomobil", "", {{0, 0, 0}, 0, 0, true});
    world.Step();
    crew.Tend(world, car, 40, true);
    CHECK_FALSE(Lit(world, car, "kisa_far"));
    crew.Tend(world, car, -3, true);
    CHECK(Lit(world, car, "kisa_far"));
    world.Get(car).Send({"headlights", 0, "uzun"});
    crew.Tend(world, car, -4, true);
    CHECK(Lit(world, car, "uzun_far"));
    crew.Tend(world, car, 0, true);  // tan ağarırken henüz sönmez
    CHECK(Lit(world, car, "uzun_far"));
    crew.Tend(world, car, 3, true);
    CHECK_FALSE(Lit(world, car, "kisa_far"));

    const EntityId jet = world.Spawn("f16", "", {{0, 100, 440}, 0, 110, true});
    world.Get(jet).Send({"gear", 1, ""});
    Run(world, 8);
    REQUIRE(Find(world.Get(jet).Packet(), "gear_position")->value > 0.95);
    crew.Tend(world, jet, -20, true);
    CHECK(Lit(world, jet, "inis_fari"));
    CHECK(Lit(world, jet, "kokpit"));
    world.Get(jet).Send({"gear", 0, ""});
    Run(world, 10);
    crew.Tend(world, jet, -20, true);
    CHECK(Find(world.Get(jet).Packet(), "landing_light")->text == "kapali");

    const EntityId parked = world.Spawn("f16", "", {{0, 200, 0}, 0, 0, false});
    world.Step();
    crew.Tend(world, parked, -20, true);
    CHECK(Find(world.Get(parked).Packet(), "strobe")->text == "kapali");
    CHECK_FALSE(Lit(world, parked, "kokpit"));

    const EntityId mine = world.Spawn("f16", "", {{0, 300, 200}, 0, 90, true});
    world.Step();
    crew.Tend(world, mine, -20, false);  // elle uçulan: yalnızca kokpit ışığı
    CHECK(Lit(world, mine, "kokpit"));
    CHECK_FALSE(Lit(world, mine, "inis_fari"));
}
