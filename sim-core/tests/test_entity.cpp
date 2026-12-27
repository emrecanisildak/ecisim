#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include "simcore/driver_api.h"
#include "simcore/world.h"
#include "support.h"

using namespace simcore;
using doctest::Approx;

namespace {

REGISTER_MOTION("test_motion", test::TestMotion);

// Sonradan eklenen, davranışı olan tür: saniyede 10 kg boşalan depo. Çekirdekte hiçbir dosya değişmez.
class DrainingTank : public Subsystem {
public:
    void Configure(DefinitionPtr definition) override {
        Subsystem::Configure(std::move(definition));
        left_ = BaseMass();
    }
    void Update(const SubsystemContext& context) override {
        if (open_) left_ = std::max(0.0, left_ - 10 * context.dt);
    }
    Contribution Contribute(const SubsystemContext& context) const override {
        Contribution out = Subsystem::Contribute(context);
        out.mass = left_;
        return out;
    }
    ControlList Controls() const override { return {{"valve", ControlType::Switch, 0, 1, {}}}; }
    CommandResult Handle(const ControlCommand& command) override {
        if (command.name != "valve") return Subsystem::Handle(command);
        open_ = command.value != 0;
        return CommandResult::Accept();
    }
    ReadoutList Readouts() const override { return {{"left", left_, "kg", ReadoutGroup::Operator, ""}}; }

private:
    double left_ = 0;
    bool open_ = false;
};
REGISTER_SUBSYSTEM("draining_tank", DrainingTank);
REGISTER_SUBSYSTEM("gimbal", Subsystem);
REGISTER_SUBSYSTEM("camera", Subsystem);

struct Fixture {
    test::TempData data;
    std::unique_ptr<World> world;

    Fixture() {
        data.Write("entities/arac.json", R"({
          "id": "arac", "motion": "test_motion", "display_name": "Araç", "mass_includes_crew": false, "mass_kg": 100,
          "resources": [{"name": "electrical", "supply": 100}, {"name": "data_rate", "supply": 50, "policy": "paylastir"}],
          "seats": [{"name": "surucu", "at_m": [1, 0, 1], "crew": true, "max_mass_kg": 150}, {"name": "yolcu", "at_m": [0, 0, 1]}],
          "mounts": [
            {"name": "tavan", "at_m": [0, 0, 2], "max_mass_kg": 30, "accepts": ["sign", "cargo", "gimbal"]},
            {"name": "sol", "at_m": [0, 1, 0], "max_mass_kg": 500, "accepts": ["cargo", "sign", "draining_tank", "camera"]},
            {"name": "sag", "at_m": [0, -1, 0], "max_mass_kg": 500, "accepts": ["cargo", "sign"]}],
          "fit": [{"mount": "tavan", "equipment": "lamba"}]})");
        data.Write("entities/ucak.json", R"({
          "id": "ucak", "extends": "arac", "mass_includes_crew": true, "mass_kg": 500})");
        data.Write("equipment/lamba.json", R"({"id": "lamba", "type": "sign", "display_name": "Lamba", "mass_kg": 2,
          "requests": [{"name": "electrical", "amount": 60}], "priority": 10, "limits": [{"name": "speed", "max": 40}]})");
        data.Write("equipment/telsiz.json", R"({"id": "telsiz", "type": "sign", "display_name": "Telsiz", "mass_kg": 3,
          "requests": [{"name": "electrical", "amount": 60}], "priority": 90, "limits": [{"name": "speed", "max": 30}]})");
        data.Write("equipment/yuk.json", R"({"id": "yuk", "type": "cargo", "display_name": "Yük", "mass_kg": 20, "cda_m2": 0.5})");
        data.Write("equipment/depo.json", R"({"id": "depo", "type": "draining_tank", "display_name": "Depo", "mass_kg": 50})");
        data.Write("equipment/gimbal.json", R"({"id": "gimbal", "type": "gimbal", "display_name": "Gimbal", "mass_kg": 20,
          "mounts": [{"name": "kamera", "at_m": [0.5, 0, 0.1], "max_mass_kg": 15, "accepts": ["camera"]}]})");
        data.Write("equipment/kamera.json", R"({"id": "kamera", "type": "camera", "display_name": "Kamera", "mass_kg": 8,
          "requests": [{"name": "data_rate", "amount": 100}]})");
        data.Write("equipment/agir_kamera.json", R"({"id": "agir_kamera", "extends": "kamera", "mass_kg": 12})");
        world = std::make_unique<World>(data.Library());
    }
    Entity& Spawn(const std::string& type = "arac", const std::string& fit = "", const StartState& start = {}) {
        return world->Get(world->Spawn(type, fit, start));
    }
};

std::vector<std::string> Names(const ControlList& list) {
    std::vector<std::string> names;
    for (const ControlInfo& c : list) names.push_back(c.name);
    return names;
}

bool Has(const ControlList& list, const std::string& name) {
    const auto names = Names(list);
    return std::find(names.begin(), names.end(), name) != names.end();
}

}  // namespace

TEST_CASE_FIXTURE(Fixture, "takma ve sökme: kütle, kumanda ve olaylar") {
    Entity& e = Spawn();
    CHECK(e.TakeEvents().empty());
    CHECK(Has(e.Controls(), "tavan.power"));
    CHECK(e.ExtraMass() == 2);

    CHECK(e.Detach("tavan"));
    CHECK_FALSE(Has(e.Controls(), "tavan.power"));  // olmayan parçanın kumandası da yoktur
    CHECK_FALSE(e.Send({"tavan.power", 1, ""}));
    CHECK(e.ExtraMass() == 0);

    CHECK(e.Attach("sol", "yuk"));
    world->Step();
    CHECK(e.Packet().Value("mass") == Approx(120));
    const auto events = e.TakeEvents();
    REQUIRE(events.size() == 2);
    CHECK(events[0].type == "detached");
    CHECK(events[1].type == "attached");
}

TEST_CASE_FIXTURE(Fixture, "uymayan parça nedeniyle reddedilir") {
    Entity& e = Spawn();
    CHECK(e.Attach("tavan", "yuk").reason.find("dolu") != std::string::npos);
    CHECK(e.Attach("tavn", "yuk").reason.find("'tavan' mi?") != std::string::npos);
    CHECK(e.Attach("sag", "depo").reason.find("'draining_tank' türü takılamaz") != std::string::npos);
    CHECK_THROWS_AS(e.Attach("sag", "yok"), LoadError);

    data.Write("fits/hatali.json", R"({"id": "hatali", "fit": [{"mount": "tavan", "equipment": "depo"}]})");
    CHECK_THROWS_AS(world->Spawn("arac", "hatali"), LoadError);
    CHECK(world->Ids().size() == 1);
}

TEST_CASE_FIXTURE(Fixture, "iç içe takma ve zincirin taşıma sınırı") {
    data.Write("fits/kamerali.json", R"({"id": "kamerali", "empty_mounts": ["tavan"], "fit": [
        {"mount": "tavan/kamera", "equipment": "kamera"}, {"mount": "tavan", "equipment": "gimbal"}]})");
    Entity& e = Spawn("arac", "kamerali");  // dosyadaki sıra önemsiz
    world->Step();
    CHECK(e.ExtraMass() == 28);
    CHECK(e.Packet().Value("cg_x") == Approx(8 * 0.5 / 128));  // kamera gimbalın 0,5 m önünde

    CHECK(e.Detach("tavan/kamera"));
    // Kameranın kendisi gimbala uyar (12 < 15) ama tavandaki toplam 32 kg olur.
    CHECK(e.Attach("tavan/kamera", "agir_kamera").reason.find("'tavan' en çok 30.0 kg") != std::string::npos);
    CHECK(e.Attach("tavan/kamera", "kamera"));
    CHECK(e.Detach("tavan"));  // gimbal sökülünce kamera da ayrılır
    CHECK(e.ExtraMass() == 0);
    CHECK(e.Packet().equipment.empty());
}

TEST_CASE_FIXTURE(Fixture, "kaynak yetmeyince en düşük öncelikli kapanır, kendiliğinden açılmaz") {
    Entity& e = Spawn();
    CHECK(e.Attach("sag", "telsiz"));
    e.TakeEvents();
    world->Step();
    CHECK(e.Find("tavan")->GetState() == SubsystemState::Off);
    CHECK(e.Find("sag")->GetState() == SubsystemState::Running);
    CHECK(e.TakeEvents().at(0).type == "shut_down");
    CHECK(e.ExtraMass() == 5);  // kapalı ekipmanın kütlesi sürer

    CHECK(e.Send({"sag.power", 0, ""}));
    world->Step();
    CHECK(e.Find("tavan")->GetState() == SubsystemState::Off);
    CHECK(e.Send({"tavan.power", 1, ""}));
    world->Step();
    CHECK(e.Find("tavan")->GetState() == SubsystemState::Running);
}

TEST_CASE_FIXTURE(Fixture, "paylaştır: herkes daha az alır, kimse kapanmaz") {
    Entity& e = Spawn();
    CHECK(e.Attach("sol", "kamera"));
    world->Step();
    CHECK(e.Find("sol")->GetState() == SubsystemState::Running);
}

TEST_CASE_FIXTURE(Fixture, "arıza: kumanda reddedilir, kütle kalır") {
    Entity& e = Spawn();
    e.SetFault("tavan", true);
    const auto result = e.Send({"tavan.power", 1, ""});
    CHECK_FALSE(result);
    CHECK(result.reason == "'tavan' arızalı");
    CHECK(e.ExtraMass() == 2);
    e.SetFault("tavan", false);
    CHECK(e.Send({"tavan.power", 1, ""}));
}

TEST_CASE_FIXTURE(Fixture, "bir örneğin arızası aynı tanımı paylaşan diğerini etkilemez") {
    Entity& a = Spawn();
    Entity& b = Spawn();
    CHECK(&a.GetDefinition() == &b.GetDefinition());
    a.SetFault("tavan", true);
    CHECK(b.Find("tavan")->GetState() == SubsystemState::Running);
}

TEST_CASE_FIXTURE(Fixture, "limitlerde en kısıtlayıcısı geçerlidir") {
    Entity& e = Spawn();
    REQUIRE(e.Limits().size() == 1);
    CHECK(e.Limits()[0].name == "speed");
    CHECK(e.Limits()[0].max == 40);
    CHECK(e.Attach("sag", "telsiz"));
    REQUIRE(e.Limits().size() == 1);
    CHECK(e.Limits()[0].max == 30);
}

TEST_CASE_FIXTURE(Fixture, "sürükleme dinamik basınç × CdA, tek taraflı yük sapma momenti üretir") {
    Entity& e = Spawn("arac", "", {{0, 0, 0}, 90, 20, false});
    CHECK(e.Attach("sol", "yuk"));
    const double before = Norm(e.GetState().velocity);
    world->Step();
    const double force = 0.5 * 1.225 * 20 * 20 * 0.5;
    CHECK(before - Norm(e.GetState().velocity) == Approx(force / 122 * World::kStep).epsilon(1e-6));
    CHECK(e.Packet().Value("moment_z") == Approx(force));  // sol yanda geriye çeken kuvvet sola döndürür
}

TEST_CASE_FIXTURE(Fixture, "boşalan depo sürekli hafifler") {
    Entity& e = Spawn();
    CHECK(e.Attach("sol", "depo"));
    CHECK(e.Send({"sol.valve", 1, ""}));
    double previous = 152;
    for (int i = 0; i < 120; ++i) {
        world->Step();
        const double mass = e.Packet().Value("mass");
        CHECK(previous - mass == Approx(10 * World::kStep));
        previous = mass;
    }
    CHECK(e.Packet().Value("sol.left") == Approx(40));
}

TEST_CASE_FIXTURE(Fixture, "bırakmada konum ve hız sıçramaz, uçuşta takılmaz") {
    Entity& e = Spawn("arac", "", {{0, 0, 100}, 0, 50, false});
    CHECK(e.Attach("sol", "yuk").reason == "ekipman yalnızca yerde takılır");
    CHECK(e.Find("tavan") != nullptr);  // varsayılan donanım havada başlayanda da takılıdır
    const State before = e.GetState();
    CHECK(e.Detach("tavan"));
    CHECK(Norm(e.GetState().position - before.position) == 0);
    CHECK(Norm(e.GetState().velocity - before.velocity) == 0);
}

TEST_CASE_FIXTURE(Fixture, "koltuktaki kişinin kütlesi, mürettebat iki kez sayılmaz") {
    Entity& car = Spawn();
    CHECK(car.Seat("surucu", 80));
    CHECK_FALSE(car.Seat("surucu", 80));
    CHECK_FALSE(car.Seat("yolcu", 500));
    CHECK_FALSE(car.Seat("bagaj", 80));
    CHECK(car.ExtraMass() == 82);
    car.Unseat("surucu");
    CHECK(car.ExtraMass() == 2);

    Entity& plane = Spawn("ucak");  // boş kütlesi mürettebatı içeriyor
    CHECK(plane.Seat("surucu", 80));
    CHECK(plane.ExtraMass() == 2);
    CHECK(plane.Seat("yolcu", 70));
    CHECK(plane.ExtraMass() == 72);
}

TEST_CASE_FIXTURE(Fixture, "sürekli kumandada son değer geçerlidir ve aralığa kırpılır") {
    Entity& e = Spawn();
    CHECK(e.Send({"push", 5, ""}));
    world->Step();
    world->Step();
    CHECK(e.Packet().Value("push") == 1);
    CHECK_FALSE(e.Send({"push", std::nan(""), ""}));
    CHECK_FALSE(e.Send({"pull", 1, ""}));
}

TEST_CASE_FIXTURE(Fixture, "direksiyonu olmayan türde Sürücü API'si kurulmaz") {
    CHECK_THROWS_AS(DriverApi{Spawn()}, std::invalid_argument);
}

TEST_CASE_FIXTURE(Fixture, "şablon sahneye konamaz, olmayan entity istenemez") {
    data.Write("entities/sablon.json", R"({"id": "sablon", "abstract": true, "motion": "test_motion"})");
    CHECK_THROWS_AS(world->Spawn("sablon"), std::invalid_argument);
    CHECK_THROWS_AS(world->Get(99), std::out_of_range);
    const EntityId id = world->Spawn("arac");
    world->Remove(id);
    CHECK_THROWS_AS(world->Get(id), std::out_of_range);
}
