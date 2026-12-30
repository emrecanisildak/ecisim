// Fizik bilmez: parçalarını dosyadan kurar, her adımda sırayla çalıştırır, sonucu yayınlar.
#pragma once

#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "simcore/entity_library.h"
#include "simcore/motion_model.h"
#include "simcore/subsystem.h"

namespace simcore {

class Decoys;
class Lights;
using EntityId = std::uint32_t;

// Birden çok gövdeli araçta ilk gövde dışındakiler, örneğin yarı römork.
struct BodyPose {
    std::string name;
    State state;
};

struct Event {
    std::int64_t step = 0;
    std::string type;    // "attached", "detached", "fault", "fault_cleared", "shut_down"
    std::string source;  // takma noktası
    std::string detail;
};

struct SeatInfo {
    std::string name;
    Vec3 position;  // oturanın ağırlık merkezi, gövde ekseni
    double max_mass = 0;
    bool crew = false;
    std::vector<std::string> controls;  // bu koltuktan kullanılanlar; "*" hepsi, takma noktası adı o ekipmanınkiler
    std::optional<Vec3> entry;          // biniş noktası, gövde ekseni; yoksa binilemez
    double entry_time = 0;              // s
    std::string door;                   // binmek ve inmek için açık olması gereken kapı
    std::string needs;                  // istenen nitelik
    bool occupied = false;

    bool Offers(const std::string& control) const;
};

// Süreli takma veya sökme: kişinin yelek giymesi, yer ekibinin yük takması.
struct Fitting {
    std::string mount, equipment;  // sökmede equipment boş
    double left = 0, total = 0;    // s
};

// Uçarken ayrılan yük; bundan sonrasını World yürütür.
struct ReleasedStore {
    std::string equipment;
    Vec3 position, velocity;  // dünya
    double mass = 0;          // kg
    double drag_area = 0;     // m²
    double burst = 0;         // m, yere çarpınca çıkan ateş topunun yarıçapı; 0: patlamaz
};

// Bir adımın salt okunur sonucu. Unreal ve görüntüleyici yalnızca bunu okur.
struct StatePacket {
    EntityId id = 0;
    std::string definition;
    std::int64_t step = 0;
    State state;
    std::vector<BodyPose> bodies;  // ilk gövde dışındakiler
    std::vector<Vec3> path;  // önümüzdeki 1 s, 0,1 s aralıkla; yalnızca kişilerde
    // Hareket modelininkiler, "control.ad" (kumandanın yeri), ışıklar ("light.ad"), sonra "takma_noktasi.ad" biçiminde ekipmanınkiler.
    ReadoutList readouts;

    struct Equipment {
        std::string mount, equipment;
        SubsystemState state;
    };
    std::vector<Equipment> equipment;

    const Readout* Find(const std::string& name) const;
    double Value(const std::string& name) const;  // yoksa std::out_of_range
};

class Entity {
public:
    Entity(EntityId id, DefinitionPtr definition, std::shared_ptr<const EntityLibrary> library, const Fit& fit,
           const StartState& start, const Environment& environment);
    ~Entity();

    EntityId Id() const { return id_; }
    const Definition& GetDefinition() const { return *definition_; }
    const DefinitionPtr& SharedDefinition() const { return definition_; }
    const State& GetState() const { return motion_->GetState(); }

    CommandResult Send(const ControlCommand& command);
    ControlList Controls() const;

    // Ekipman yalnızca yerde takılır. Söküm her zaman olur; üstüne takılı ekipman birlikte ayrılır.
    CommandResult Attach(const std::string& mount, const std::string& equipment);
    CommandResult Detach(const std::string& mount);
    std::string WhyNotFit(const std::string& mount, const Definition& equipment) const;  // uygunsa boş
    std::vector<MountPoint> Mounts() const;  // takılı ekipmanın sunduğu noktalar dahil
    Subsystem* Find(const std::string& mount);
    const Subsystem* Find(const std::string& mount) const { return const_cast<Entity*>(this)->Find(mount); }
    double Supply(const std::string& name) const;  // çalışan ekipmanın sağladığı kaynak, örneğin satcom

    // Ekipmanın fit_s süresi kadar sürer; bitince Attach veya Detach olur. Süre 0 ise hemen.
    CommandResult StartAttach(const std::string& mount, const std::string& equipment);
    CommandResult StartDetach(const std::string& mount);
    const std::optional<Fitting>& CurrentFitting() const { return fitting_; }

    CommandResult Seat(const std::string& seat, double mass);
    void Unseat(const std::string& seat);
    void SetOccupantMass(const std::string& seat, double mass);
    std::vector<SeatInfo> Seats() const;
    const SeatInfo* FindSeat(const std::string& seat) const;

    // Eğitmen komutu. part: takma noktası veya hareket modelinin parçası (motor, yüzey, rotor).
    void SetFault(const std::string& part, bool faulted);
    std::vector<std::string> FaultPoints() const;
    std::vector<Limit> Limits() const;  // takılı ekipmanın getirdiği sınırlar, her adda en dar aralık

    double ExtraMass() const;  // takılı ekipman ve oturanlar, kg
    double TotalMass() const;  // boş kütle, ekipman ve oturanlar; yakıt hariç

    // Koltuktaki kişi: konumu seat'ten gelir, kendi hareketi durur. nullptr ile kalkar. Oturamayan türde false.
    // Kişiyi koltuğa World oturtur.
    bool Carry(const State* seat) { return motion_->Carry(seat); }
    bool CanBeCarried() const { return motion_->CanBeCarried(); }
    bool CanStandAt(const Vec3& position, double heading_deg, const Environment& environment) const {
        return motion_->CanStandAt(position, heading_deg, environment);
    }

    void Reset(const StartState& start, const Environment& environment);
    void Step(const Environment& environment, double dt);
    StatePacket Packet() const;
    std::vector<Event> TakeEvents();
    std::vector<ReleasedStore> TakeReleased() { return std::exchange(released_, {}); }

private:
    struct Attached {
        std::string mount;
        std::unique_ptr<Subsystem> subsystem;
        double resource_share = 1;
        std::size_t body = 0;  // 0 ilk gövde
    };
    struct SeatSlot {
        SeatInfo info;
        bool mass_in_hull = false;  // boş kütle bu koltuktakini zaten içeriyor
        double occupant_mass = 0;
    };
    struct Resource {
        std::string name;
        double supply = 0;
        bool share = false;  // politika: paylaştır; değilse kapat
        double reserved = 0;  // platformun kendi tüketimi
    };

    CommandResult Mount(const std::string& mount, const std::string& equipment);
    void DistributeResources();
    void EquipmentChanged();
    SubsystemContext ContextFor(const Attached& item, const Environment& environment, double dt) const;
    void WriteHull(ReadoutList& out) const;  // ekipman dışındaki okunan değerler
    void Log(std::string type, std::string source, std::string detail);

    EntityId id_;
    DefinitionPtr definition_;
    std::shared_ptr<const EntityLibrary> library_;
    std::unique_ptr<MotionModel> motion_;
    std::unique_ptr<Lights> lights_;  // ışığı olmayan türde nullptr
    std::unique_ptr<Decoys> decoys_;  // aldatıcısı olmayan türde nullptr
    ControlList motion_controls_;
    std::vector<std::size_t> continuous_;  // commands_ sırası -> motion_controls_ sırası
    std::vector<double> commands_;
    std::vector<MountPoint> hull_mounts_;
    std::vector<std::string> extra_bodies_;
    std::vector<Attached> attached_;
    std::vector<SeatSlot> seats_;
    std::vector<Resource> resources_;
    std::vector<Event> events_;
    std::vector<ReleasedStore> released_;
    std::optional<Fitting> fitting_;
    std::int64_t step_ = 0;
};

}  // namespace simcore
