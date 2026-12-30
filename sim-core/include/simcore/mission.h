// Görev katmanı: bir varlığın sırayla yapacağı görevler ve bunları kesen tepkiler. Görev, Mover'a istek yazar;
// aynı görev uçağa da, kamyona da, kişiye de verilebilir.
#pragma once

#include <memory>
#include <optional>
#include <string>
#include <variant>
#include <vector>

#include "simcore/mover.h"

namespace simcore {

struct PathPoint {
    Vec3 position;     // m, dünya; z yalnızca uçanlarda okunur
    double speed = 0;  // m/s, bu noktaya giderken; 0: görevin hızı
};

// Yerde arka arkaya giden kolun bir üyesi.
struct ColumnMate {
    EntityId id = 0;
    double back = 0;  // m, kol başından ne kadar geride
};

struct RouteTask {
    std::vector<PathPoint> points;
    double speed = 0;   // m/s; 0: türün olağan hızı
    bool loop = false;
    double clearance = 0;  // m, araziden en az bu kadar yüksekte kalır; 0: türün güvenli yüksekliği
    std::vector<ColumnMate> column;  // arkasından gelenler: geride kalırlarsa yavaşlar
};

struct AreaTask {
    enum class Pattern { Sweep, Edge };  // şeritler hâlinde tarama, sınır boyunca devriye
    std::vector<Vec3> area;
    Pattern pattern = Pattern::Sweep;
    double altitude = 0;  // m, dünya z
    double spacing = 0;   // m, şerit aralığı; 0: türe göre
    double speed = 0;
    double seconds = 0;   // 0: tarama bir kez biter, devriye sürer
    std::vector<ColumnMate> column;  // rotadaki gibi
};

struct HoldTask {
    std::optional<Vec3> point;  // yoksa bulunduğu yer
    double radius = 0;          // m; duramayan uçak bu çapta daire çizer, duran 0 ise noktada bekler
    double seconds = 0;         // 0: süresiz
    double speed = 0;
};

enum class Shape { Column, Line, Wedge, EchelonRight, EchelonLeft };

struct FormationTask {
    EntityId leader = 0;
    Vec3 offset;         // m; öndekine göre ileri, sağ, yukarı
    double seconds = 0;  // 0: öndeki var oldukça
    std::vector<ColumnMate> column;  // yerde arka arkaya gidenlerin hepsi (kol başı dışında): birbirinin içine girmesinler
};

struct EvadeTask {
    enum class Kind { Break, Weave, Dive, Extend };  // sert dönüş, zikzak, dalış, uzaklaşma
    Kind kind = Kind::Break;
    EntityId from = 0;   // 0: belli bir kaynak yok
    double seconds = 12;
    bool decoys = true;  // taşıyan araç manevra boyunca aldatıcı atar
};

struct TakeoffTask {
    double height = 300;             // m, kalkış noktasından
    std::optional<Runway> runway;    // yoksa bulunduğu yerden, burnunun yönünde
};
struct LandTask {
    std::optional<Runway> runway;    // sabit kanatta zorunlu
    std::optional<Vec3> point;       // duranlarda: önce buraya gider
};
struct WaitTask {
    double seconds = 0;
};

using Task = std::variant<RouteTask, AreaTask, HoldTask, FormationTask, EvadeTask, TakeoffTask, LandTask, WaitTask>;
const char* NameOf(const Task& task);  // senaryo dosyasındaki adı: "rota", "bolge" ...

// Koşul gerçekleşince yürüyen görevi keser, bitince ona döner.
struct Reaction {
    EntityId close_to = 0;            // bu varlık within metreden yakın
    double within = 0;                // m
    std::optional<double> after;      // s, görevin başından
    std::vector<Vec3> inside;         // bu bölgeye girince
    Task task;
    double rest = 30;                 // s; bittikten sonra yeniden tetiklenmeden önce
    bool once = true;
};

class Mission {
public:
    Mission(World& world, EntityId id, std::vector<Task> tasks, std::vector<Reaction> reactions = {});
    ~Mission();
    Mission(Mission&&) noexcept;

    void Update();  // her World::Step'ten önce

    EntityId Id() const { return id_; }
    bool Done() const { return next_ >= tasks_.size() && !interrupt_; }
    int Current() const { return static_cast<int>(next_); }     // görev sırası, 0'dan; bitince görev sayısı
    bool Reacting() const { return interrupt_ != nullptr; }
    std::string Status() const;                                 // kısa, kullanıcı için
    const std::string& Problem() const { return problem_; }     // görev yürütülemediyse nedeni; varlık bekler

    struct Runner;  // yürüyen görev; mission.cpp

private:
    struct Watch {
        double ready = 0;  // s, dünya zamanı
        bool spent = false;
    };

    std::unique_ptr<Runner> Begin(const Task& task);
    void Watchful();
    void Idle(double dt);

    World* world_;
    EntityId id_;
    std::vector<Task> tasks_;
    std::vector<Reaction> reactions_;
    std::vector<Watch> watches_;
    std::unique_ptr<Mover> mover_;
    std::unique_ptr<Runner> runner_, interrupt_, idle_;
    std::size_t next_ = 0, reaction_ = 0;
    double began_ = 0;
    std::int64_t ticks_ = 0;
    std::string problem_;
};

// Kolun slot numaralı üyesinin yeri; 0 öndekidir. İleri, sağ, yukarı, m.
Vec3 FormationOffset(Shape shape, int slot, double spacing);
// Bölgeyi şeritlerle tarayan yol; şeritler bölgenin uzun yönündedir.
std::vector<Vec3> SweepPath(const std::vector<Vec3>& area, double spacing);

}  // namespace simcore
