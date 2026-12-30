// Senaryo dosyası: okuma, hata iletileri ve gerçek Konya arazisinde örnek senaryonun çalışması.
#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <algorithm>
#include <fstream>

#include "simcore/scenario.h"
#include "support.h"

using namespace simcore;
using doctest::Approx;

namespace {

const std::filesystem::path kRoot = std::filesystem::path(SIMCORE_DATA_DIR) / "../..";

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{test::ShippedData()});
    return library;
}
const Region& Konya() {
    static const Region region = Region::Load(kRoot / "sim-host/regions/konya");
    return region;
}
Json Sample() {
    std::ifstream file(kRoot / "scenarios/konya_ornek.json", std::ios::binary);
    return Json::parse(file);
}
std::string Problem(const Json& scenario) {
    try {
        ScenarioRun run(scenario, Konya(), Library());
        return "";
    } catch (const std::exception& e) {
        return e.what();
    }
}
Json Small() {
    return Json::parse(R"({"name": "x", "routes": [{"id": "r1", "points": [{"latitude": 37.98, "longitude": 32.57}]}],
        "entities": [{"id": "a", "type": "taksi", "latitude": 37.98, "longitude": 32.56, "tasks": [{"type": "rota", "route": "r1"}]}]})");
}

}  // namespace

TEST_CASE("Bölge: pistler gerçek yerinde ve arazi pist boyunca düzgün") {
    const Region& r = Konya();
    REQUIRE(r.runways.count("LTAN/01L") == 1);
    const Runway& a = r.runways.at("LTAN/01R");
    CHECK(a.length == Approx(3350).epsilon(0.01));   // 10.990 ft
    CHECK(a.heading == Approx(17).epsilon(0.03));    // yayımlanan 197°'nin tersi
    CHECK(a.threshold.z == Approx(1021.7).epsilon(0.002));  // 3352 ft
    CHECK(r.runways.at("LTAN/19L").threshold.z == Approx(1030.8).epsilon(0.002));  // 3382 ft
}

TEST_CASE("Hatalı dosya nerede yanlış olduğunu söyler") {
    CHECK(Problem(Small()) == "");
    Json bad = Small();
    bad["entities"][0]["tasks"][0]["route"] = "r9";
    CHECK(Problem(bad) == "entities[0].tasks[0].route: 'r9' adlı rota yok");
    bad = Small();
    bad["entities"][0]["hız"] = 5;
    CHECK(Problem(bad) == "entities[0].hız: böyle bir alan yok");
    bad = Small();
    bad["entities"][0]["type"] = "ucan_hali";
    CHECK(Problem(bad).find("entities[0].type") == 0);
    bad = Small();
    bad["entities"][0]["latitude"] = 41.0;
    CHECK(Problem(bad).find("bölgesinin dışında") != std::string::npos);
    bad = Small();
    bad["time"] = "2026-02-30T10:00";
    CHECK(Problem(bad).find("time:") == 0);
    bad = Small();
    bad["entities"].push_back(bad["entities"][0]);
    CHECK(Problem(bad).find("iki kez") != std::string::npos);
    bad = Small();
    bad["entities"][0]["tasks"][0]["type"] = "isinlan";
    CHECK(Problem(bad).find("rota, bolge, bekle, kol, kacin, kalkis, inis, dur") != std::string::npos);
}

TEST_CASE("Varlıksız dosya yalnızca elle kullanım içindir") {
    Json empty = Small();
    empty["entities"] = Json::array();
    CHECK(Problem(empty) == "entities: senaryoda varlık yok");
    std::ifstream file(kRoot / "scenarios/serbest.json", std::ios::binary);
    CHECK(Problem(Json::parse(file)) == "");
}

TEST_CASE("Saat ilerler, gece yarısında gün değişir") {
    Json json = Small();
    json["time"] = "2028-02-28T23:59";
    ScenarioRun run(json, Konya(), Library());
    for (int i = 0; i < 61 * 120; ++i) run.Step();
    CHECK(run.Now().day == 29);
    CHECK(run.Now().hour == Approx(1.0 / 3600).epsilon(0.05));
}

TEST_CASE("Konvoy en yavaş üyesinin hızında gider, araçlar birbirine girmez") {
    Json scenario = Sample();
    scenario["events"] = Json::array();
    Json convoy;
    for (const Json& f : scenario["formations"])
        if (f["shape"].get<std::string>() == "kol") convoy = f;
    REQUIRE(convoy.is_object());
    const auto& members = convoy["members"];
    Json kept = Json::array();
    for (Json e : scenario["entities"]) {
        if (std::none_of(members.begin(), members.end(), [&](const Json& m) { return m.get<std::string>() == e["id"].get<std::string>(); })) continue;
        if (e["id"].get<std::string>() == members[0].get<std::string>()) e["tasks"][0]["speed_mps"] = 22;
        if (e["id"].get<std::string>() == members[1].get<std::string>()) e["type"] = "altay";
        if (e["id"].get<std::string>() == members[2].get<std::string>()) e["type"] = "kirpi2";
        kept.push_back(e);
    }
    scenario["entities"] = kept;
    scenario["formations"] = Json::array({convoy});
    ScenarioRun run(scenario, Konya(), Library());
    double fastest = 0, closest = 1e9, farthest = 0;
    for (int i = 0; i < 150 * 120; ++i) {
        run.Step();
        if (i % 12 != 0) continue;
        std::vector<State> s;
        for (const auto& m : members)
            for (const auto& a : run.Actors())
                if (a.id == m.get<std::string>()) s.push_back(run.GetWorld().Get(a.entity).GetState());
        fastest = std::max(fastest, Norm(s[0].velocity));
        for (std::size_t k = 1; k < s.size(); ++k) {
            closest = std::min(closest, Norm(s[k].position - s[k - 1].position));
            if (i > 60 * 120) farthest = std::max(farthest, Norm(s[k].position - s[k - 1].position));
        }
    }
    MESSAGE("önder en çok ", fastest, " m/s, ara ", closest, " - ", farthest, " m");
    CHECK(fastest > 9);
    CHECK(fastest < 15);  // tank en çok 14 m/s gider
    CHECK(closest > 14);
    CHECK(farthest < 50);
}

TEST_CASE("Örnek senaryo: kol birlikte kalır, tepki çalışır, kalkan kalkar, inen iner") {
    ScenarioRun run(Sample(), Konya(), Library());
    run.GetWorld().SetThreads(4);
    const auto actor = [&](const std::string& id) -> const ScenarioRun::Actor& {
        return *std::find_if(run.Actors().begin(), run.Actors().end(), [&](const auto& a) { return a.id == id; });
    };
    const auto at = [&](const std::string& id) { return run.GetWorld().Get(actor(id).entity).GetState(); };
    CHECK(Norm(at("sahin2").position - at("sahin1").position) == Approx(120 * std::sqrt(2.0)).epsilon(0.05));

    bool evaded = false;
    double highest = 0, lowest = 1e9;
    for (int i = 0; i < 720 * 120; ++i) {
        run.Step();
        if (i % 60 != 0) continue;
        evaded |= actor("sahin1").mission->Reacting();
        const Vec3 p = at("goz1").position;
        highest = std::max(highest, p.z - Konya().Ground(p.x, p.y));
        for (const char* id : {"sahin1", "sahin2", "sahin3", "davetsiz"}) {
            const Vec3 q = at(id).position;
            lowest = std::min(lowest, q.z - Konya().Ground(q.x, q.y));
        }
    }
    for (const auto& a : run.Actors()) {
        CAPTURE(a.id);
        CHECK(a.mission->Problem().empty());
        MESSAGE(a.id, ": ", a.mission->Status());
    }
    CHECK(evaded);
    CHECK(highest > 800);
    CHECK(lowest > 100);
    CHECK(Norm(at("kamyon2").position - at("kamyon1").position) < 45);
    CHECK(actor("kartal").mission->Done());
    CHECK(at("kartal").on_ground);
    // Fırtına bölgesinin rüzgârı ve ıslak zemini yalnızca orada.
    const IWeather& weather = *run.GetWorld().Weather();
    const Vec3 storm = Konya().frame.ToWorld({38.13, 32.74, 0}), calm = Konya().frame.ToWorld({37.90, 32.50, 0});
    CHECK(Norm(weather.At(storm).wind) == Approx(14).epsilon(0.02));
    CHECK(Norm(weather.At(calm).wind) == Approx(4).epsilon(0.02));
    CHECK(weather.At(storm).GroundFriction() < weather.At(calm).GroundFriction());
}
