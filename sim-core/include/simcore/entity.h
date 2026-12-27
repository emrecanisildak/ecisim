// Fizik bilmez: parçalarını dosyadan kurar, her adımda sırayla çalıştırır, sonucu yayınlar.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "simcore/entity_library.h"
#include "simcore/motion_model.h"
#include "simcore/subsystem.h"

namespace simcore {

using EntityId = std::uint32_t;

struct Event {
    std::int64_t step = 0;
    std::string type;    // "attached", "detached", "fault", "fault_cleared", "shut_down"
    std::string source;  // takma noktası
    std::string detail;
};

// Bir adımın salt okunur sonucu. Unreal ve görüntüleyici yalnızca bunu okur.
struct StatePacket {
    EntityId id = 0;
    std::string definition;
    std::int64_t step = 0;
    State state;
    ReadoutList readouts;  // hareket modelininkiler, sonra "takma_noktasi.ad" biçiminde ekipmanınkiler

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

    CommandResult Seat(const std::string& seat, double mass);
    void Unseat(const std::string& seat);

    void SetFault(const std::string& mount, bool faulted);  // eğitmen komutu
    std::vector<Limit> Limits() const;  // takılı ekipmanın getirdiği sınırlar, her adda en dar aralık

    double ExtraMass() const;  // takılı ekipman ve oturanlar, kg

    void Reset(const StartState& start, const Environment& environment);
    void Step(const Environment& environment, double dt);
    StatePacket Packet() const;
    std::vector<Event> TakeEvents();

private:
    struct Attached {
        std::string mount;
        std::unique_ptr<Subsystem> subsystem;
        double resource_share = 1;
    };
    struct SeatSlot {
        std::string name;
        Vec3 position;
        double max_mass = 0;
        bool mass_in_hull = false;  // boş kütle bu koltuktakini zaten içeriyor
        double occupant_mass = 0;
        bool occupied = false;
    };
    struct Resource {
        std::string name;
        double supply = 0;
        bool share = false;  // politika: paylaştır; değilse kapat
    };

    CommandResult Mount(const std::string& mount, const std::string& equipment);
    void DistributeResources();
    SubsystemContext ContextFor(const Attached& item, const Environment& environment, double dt) const;
    void Log(std::string type, std::string source, std::string detail);

    EntityId id_;
    DefinitionPtr definition_;
    std::shared_ptr<const EntityLibrary> library_;
    std::unique_ptr<MotionModel> motion_;
    ControlList motion_controls_;
    std::vector<std::size_t> continuous_;  // commands_ sırası -> motion_controls_ sırası
    std::vector<double> commands_;
    std::vector<MountPoint> hull_mounts_;
    std::vector<Attached> attached_;
    std::vector<SeatSlot> seats_;
    std::vector<Resource> resources_;
    std::vector<Event> events_;
    std::int64_t step_ = 0;
};

}  // namespace simcore
