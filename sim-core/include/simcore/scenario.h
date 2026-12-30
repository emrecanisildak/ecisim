// Senaryo dosyası (JSON) ve çalıştırıcısı. Dosyada konumlar enlem ve boylamdır; burada bölgenin dünya düzlemine çevrilir.
// Biçimi planlama ekranı yazar; elle de yazılabilir. Tanınmayan alan hatadır: yanlış yazılan bir ad sessizce geçmez.
#pragma once

#include <filesystem>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "simcore/crew_lights.h"
#include "simcore/geo.h"
#include "simcore/height_map.h"
#include "simcore/mission.h"

namespace simcore {

// sim-host/tools/bolge.py çıktısı.
struct Region {
    std::string name;
    GeoFrame frame;
    std::shared_ptr<const HeightMap> terrain;
    double half_size = 0;                    // m
    double time_zone = 0;                    // sa
    std::map<std::string, Runway> runways;   // "LTAN/01L" -> eşik ve yön

    static Region Load(const std::filesystem::path& folder);  // okunamazsa std::runtime_error
    double Ground(double x, double y) const { return terrain->Sample(x, y).height; }
};

class ScenarioRun {
public:
    // Dosya hatalıysa std::runtime_error: "entities[2].tasks[0].route: 'r9' adlı rota yok".
    ScenarioRun(const Json& scenario, const Region& region, std::shared_ptr<const EntityLibrary> library);

    struct Actor {
        std::string id, name, side;  // side: mavi, kirmizi, tarafsiz
        EntityId entity = 0;
        std::unique_ptr<Mission> mission;
    };

    void Step();
    World& GetWorld() { return world_; }
    const std::vector<Actor>& Actors() const { return actors_; }
    const std::string& Name() const { return name_; }
    const Region& Where() const { return region_; }
    Clock Now() const;                  // senaryonun yerel saati; gece yarısını geçerse gün ilerler
    double Duration() const { return duration_; }  // s; 0: süresiz
    // Gökyüzü saatten bağımsız tutuluyorsa mürettebat da ona bakar; boşsa saatin güneşine.
    void HoldSun(std::optional<double> height_deg) { held_sun_ = height_deg; }
    void ForgetLights(EntityId id) { lights_.Forget(id); }  // başa dönen varlığın ışıkları yeniden kurulur
    double SunNow() const;  // güneşin bölge ortasındaki yüksekliği, derece

private:
    struct Reader;
    struct Happening {      // dosyadaki "events": zamanı gelince olan
        double at = 0;      // s; eksi: bitti
        double every = 0;   // s, yinelenme; 0: bir kez
        Vec3 position;
        double size = 0;    // m
        Burst::Kind kind = Burst::Kind::Blast;
        std::optional<Effect> effect;  // patlama değil, süren bir etki
    };
    std::string name_;
    Region region_;
    World world_;
    Clock start_;
    double duration_ = 0;
    std::vector<Actor> actors_;
    std::vector<Happening> happenings_;
    CrewLights lights_;
    std::optional<double> held_sun_;
};

}  // namespace simcore
