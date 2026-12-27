#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include "simcore/grid.h"
#include "simcore/subsystem.h"
#include "support.h"

using namespace simcore;

namespace {

REGISTER_MOTION("test_motion", test::TestMotion);

const char* kBase = R"({
  "id": "taban", "motion": "test_motion", "display_name": "Taban", "mass_includes_crew": false,
  "mass_kg": 100, "inertia": [1, 2, 3], "curve": [[0, 1], [1, 2]], "body": {"length_m": 4, "width_m": 1.5},
  "axles": [{"name": "on", "x_m": 0, "steer": 30}, {"name": "arka", "x_m": -2}],
  "mounts": [{"name": "bagaj", "at_m": [0, 0, 0], "max_mass_kg": 50, "accepts": ["cargo"]}],
  "sources": {"mass_kg": {"status": "measured", "source": "tartı"}, "inertia": {"status": "published", "source": "rapor"},
              "axles": {"status": "published", "source": "çizim"}, "axles.on.steer": {"status": "measured", "source": "açıölçer"}}
})";

// Beklenen hatanın iletisini döndürür.
std::vector<std::string> Problems(const test::TempData& data, const std::string& id, const std::string& kind = "entities") {
    try {
        data.Library()->Load(kind, id);
    } catch (const LoadError& e) {
        return e.Problems();
    }
    return {};
}

bool Mentions(const std::vector<std::string>& problems, const std::string& text) {
    for (const std::string& p : problems)
        if (p.find(text) != std::string::npos) return true;
    return false;
}

struct Fixture {
    test::TempData data;
    Fixture() { data.Write("entities/taban.json", kBase); }
    void Child(const std::string& body) const {
        data.Write("entities/cocuk.json", R"({"id": "cocuk", "extends": "taban")" + (body.empty() ? "" : ", " + body) + "}");
    }
    DefinitionPtr LoadChild(const std::string& body) const {
        Child(body);
        return data.Library()->Entity("cocuk");
    }
};

}  // namespace

TEST_CASE_FIXTURE(Fixture, "birleştirme kuralları") {
    const auto d = LoadChild(R"("mass_kg": 120, "body": {"length_m": 5}, "inertia": [4, 5, 6],
        "axles": [{"name": "arka", "x_m": -3}, {"name": "uc", "x_m": -5}])");
    CHECK(d->Number("mass_kg") == 120);                 // tek değer yerine geçer
    CHECK(d->Number("body.length_m") == 5);             // nesne alan alan birleşir
    CHECK(d->Number("body.width_m") == 1.5);
    CHECK(d->At("axles").size() == 3);                  // adlı listede aynı ad birleşir, yeni ad eklenir
    CHECK(d->Number("axles.arka.x_m") == -3);
    CHECK(d->Number("axles.on.steer") == 30);
    CHECK(d->At("inertia") == Json({4, 5, 6}));         // sayı dizisi bütün olarak değişir
    CHECK(d->Lineage() == std::vector<std::string>{"taban", "cocuk"});
}

TEST_CASE_FIXTURE(Fixture, "remove önce çıkarır, sonra ekleme yapılır") {
    auto d = LoadChild(R"("remove": ["mounts.bagaj", "body"])");
    CHECK(d->At("mounts").empty());
    CHECK_FALSE(d->Has("body"));

    d = LoadChild(R"("remove": ["axles.on"], "axles": [{"name": "on", "x_m": 1}])");
    CHECK(d->Number("axles.on.x_m") == 1);
    CHECK(d->Number("axles.on.steer") == 0);  // eski 30 gitti, varsayılan geldi

    Child(R"("remove": ["mounts.tavan"])");
    CHECK(Mentions(Problems(data, "cocuk"), "atada 'mounts.tavan' yok"));
}

TEST_CASE_FIXTURE(Fixture, "bir dosyanın bütün hataları birlikte bildirilir") {
    Child(R"("mas_kg": 5, "mass_kg": 5000, "inertia": [1, 2], "curve": [[1, 0], [0, 0]], "axles": [{"x_m": 1}])");
    const auto problems = Problems(data, "cocuk");
    CHECK(problems.size() == 5);
    CHECK(Mentions(problems, "mas_kg: bilinmeyen alan, 'mass_kg' mi"));
    CHECK(Mentions(problems, "5000 kg çok büyük, en çok 1000 kg"));
    CHECK(Mentions(problems, "inertia: 3 sayı olmalı"));
    CHECK(Mentions(problems, "ilk sütun artan"));
    CHECK(Mentions(problems, "axles[0]: 'name' alanı zorunlu"));
}

TEST_CASE_FIXTURE(Fixture, "zincir hataları") {
    Child(R"("motion": "test_motion")");
    CHECK(Mentions(Problems(data, "cocuk"), "türeyen dosya değiştiremez"));

    data.Write("entities/a.json", R"({"id": "a", "extends": "b"})");
    data.Write("entities/b.json", R"({"id": "b", "extends": "a"})");
    CHECK(Mentions(Problems(data, "a"), "döngü"));

    data.Write("entities/yetim.json", R"({"id": "yetim", "extends": "tabam"})");
    CHECK(Mentions(Problems(data, "yetim"), "'taban' mi?"));
    CHECK(Mentions(Problems(data, "tabn"), "dosya yok, 'taban' mi?"));

    data.Write("entities/ucan.json", R"({"id": "ucan", "motion": "tets_motion"})");
    CHECK(Mentions(Problems(data, "ucan"), "kodda kayıtlı değil, 'test_motion' mi?"));

    data.Write("entities/baska.json", R"({"id": "farkli", "extends": "taban"})");
    CHECK(Mentions(Problems(data, "baska"), "dosya adıyla aynı olmalı"));

    data.Write("entities/cift.json", R"({"id": "cift", "extends": "taban", "mass_kg": 1, "mass_kg": 2})");
    CHECK(Mentions(Problems(data, "cift"), "mass_kg: aynı alan iki kez"));

    data.Write("entities/bozuk.json", R"({"id": )");
    CHECK(Mentions(Problems(data, "bozuk"), "JSON okunamadı"));
}

TEST_CASE("şablon eksik olabilir, türeyen tür tam olmalıdır; abstract miras alınmaz") {
    test::TempData data;
    data.Write("entities/sablon.json", R"({"id": "sablon", "abstract": true, "motion": "test_motion", "mass_includes_crew": false})");
    data.Write("entities/tam.json", R"({"id": "tam", "extends": "sablon", "display_name": "Tam", "mass_kg": 5})");
    data.Write("entities/eksik.json", R"({"id": "eksik", "extends": "sablon"})");
    const auto library = data.Library();
    CHECK(library->Entity("sablon")->IsAbstract());
    CHECK_FALSE(library->Entity("tam")->IsAbstract());
    const auto problems = Problems(data, "eksik");
    CHECK(problems.size() == 2);
    CHECK(Mentions(problems, "mass_kg: zorunlu alan eksik"));
}

TEST_CASE_FIXTURE(Fixture, "değerlerin durumu ve kaynağı") {
    const auto base = data.Library()->Entity("taban");
    CHECK(base->SourceOf("mass_kg").status == ValueStatus::Measured);
    CHECK(base->SourceOf("curve").status == ValueStatus::Estimated);          // yazılmayan tahmindir
    CHECK(base->SourceOf("axles.arka.x_m").status == ValueStatus::Published); // üst alandan gelir
    CHECK(base->SourceOf("axles.on.steer").status == ValueStatus::Measured);  // dar yol ezer
    CHECK(base->SourceOf("axles.arka.steer").status == ValueStatus::Estimated);  // varsayılan değer

    // Değeri değiştiren dosya atanın kaynağını devralmaz.
    auto d = LoadChild(R"("curve": [[0, 5], [1, 6]], "mass_kg": 110, "inertia": [2, 2, 2])");
    CHECK(d->SourceOf("mass_kg").status == ValueStatus::Estimated);

    Child(R"("mass_kg": 110, "sources": {"mass_kg": {"status": "measured"}})");
    CHECK(Mentions(Problems(data, "cocuk"), "kaynağı yazılmayan değer 'measured' olamaz"));
    Child(R"("sources": {"mass_kg": {"status": "measured", "source": "x"}})");
    CHECK(Mentions(Problems(data, "cocuk"), "böyle bir değer yazmıyor"));
}

TEST_CASE_FIXTURE(Fixture, "eskiyen bağlı değer uyarır ve tahmine düşer") {
    auto d = LoadChild(R"("mass_kg": 120)");
    REQUIRE(d->Warnings().size() == 1);
    CHECK(d->Warnings()[0].find("inertia") == 0);
    CHECK(d->SourceOf("inertia").status == ValueStatus::Estimated);

    CHECK(LoadChild(R"("mass_kg": 120, "inertia": [2, 3, 4])")->Warnings().empty());       // ikisi birlikte değişti
    CHECK(LoadChild(R"("mass_kg": 100)")->Warnings().empty());                              // aynı değer
    CHECK(LoadChild(R"("axles": [{"name": "arka", "x_m": -3}])")->Warnings().size() == 1);  // liste içinden bağ
    CHECK(LoadChild(R"("axles": [{"name": "arka", "steer": 3}])")->Warnings().empty());     // bağı olmayan alan

    // Uyarı, değeri düzelten torunda kalkar.
    Child(R"("mass_kg": 120)");
    data.Write("entities/torun.json", R"({"id": "torun", "extends": "cocuk", "inertia": [2, 3, 4]})");
    CHECK(data.Library()->Entity("torun")->Warnings().empty());
}

TEST_CASE_FIXTURE(Fixture, "parçalar") {
    data.Write("engine/kucuk.json", R"({"id": "kucuk", "power_w": 10})");
    data.Write("engine/buyuk.json", R"({"id": "buyuk", "extends": "kucuk", "power_w": 20})");
    const auto d = LoadChild(R"("engine": "buyuk")");
    CHECK(d->Part("engine", "buyuk").Number("power_w") == 20);
    Child(R"("engine": "buyk")");
    CHECK(Mentions(Problems(data, "cocuk"), "'engine' klasöründe 'buyk' yok, 'buyuk' mi?"));
}

TEST_CASE("tanım paylaşılır, hesaplanan değer bir kez bulunur") {
    struct Mass {
        explicit Mass(const Definition& d) : value(d.Number("mass_kg")) { ++Count(); }
        static int& Count() { static int count = 0; return count; }
        double value;
    };
    test::TempData data;
    data.Write("entities/taban.json", kBase);
    const auto library = data.Library();
    const auto a = library->Entity("taban"), b = library->Entity("taban");
    CHECK(a.get() == b.get());
    CHECK(a->Compiled<Mass>().get() == b->Compiled<Mass>().get());
    CHECK(Mass::Count() == 1);
}

TEST_CASE_FIXTURE(Fixture, "çok girdili tablo: ara değer ve hatalı biçim") {
    const auto map = LoadChild(R"("map": {"inputs": ["alpha", "beta"], "points": [[0, 10], [0, 1, 2]], "values": [[0, 1, 2], [10, 11, 12]]})");
    const Grid grid(map->At("map"));
    CHECK(grid.At(5, 0.5) == doctest::Approx(5.5));
    CHECK(grid.At(10, 2) == doctest::Approx(12));
    CHECK(grid.At(99, -5) == doctest::Approx(10));  // aralık dışında uç değer

    for (const char* bad : {
             R"("map": {"inputs": ["alpha"], "points": [[0, 10]], "values": [1]})",                 // eksik değer
             R"("map": {"inputs": ["alpha"], "points": [[10, 0]], "values": [1, 2]})",              // artmayan nokta
             R"("map": {"inputs": ["alpha", "beta"], "points": [[0, 10]], "values": [1, 2]})",      // girdi ve nokta sayısı ayrı
             R"("map": {"inputs": ["alpha"], "points": [[0, 10]], "values": [1, "iki"]})",          // sayı değil
             R"("map": [1, 2])"}) {
        CAPTURE(bad);
        Child(bad);
        CHECK(Mentions(Problems(data, "cocuk"), "map"));
    }
}

TEST_CASE("depodaki bütün veri dosyaları hatasız ve uyarısız yüklenir") {
    const EntityLibrary library({test::ShippedData()});
    for (const char* kind : {"entities", "equipment", "engine", "gearbox", "tire", "fits"}) {
        CHECK_FALSE(library.List(kind).empty());
        for (const std::string& id : library.List(kind)) {
            CAPTURE(kind);
            CAPTURE(id);
            DefinitionPtr definition;
            CHECK_NOTHROW(definition = library.Load(kind, id));
            if (definition) CHECK(definition->Warnings().empty());
        }
    }
}
