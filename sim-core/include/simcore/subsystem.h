// Takılıp sökülen her şeyin tabanı. Platforma bağlı değildir (Design.md 3.4).
// Kütle, sürükleme, güç ve açma-kapama burada veriden hesaplanır; davranışsız ekipman için sınıf yazılmaz.
#pragma once

#include <string>
#include <vector>

#include "simcore/control.h"
#include "simcore/definition.h"
#include "simcore/environment.h"
#include "simcore/motion_model.h"
#include "simcore/registry.h"

namespace simcore {

struct MountPoint {
    std::string name;  // iç içe noktada "alt_nokta/ust_nokta"
    Vec3 position;     // gövde ekseni, m
    double max_mass = 0;
    std::vector<std::string> accepts;  // takılabilen ekipman türleri
    std::string body;                  // bulunduğu gövde; boşsa ilk gövde
};

struct ResourceAmount {
    std::string name;   // "electrical", "fuel" ...
    double amount = 0;  // birimi kaynağa göre (Design.md 3.4)
};
using ResourceList = std::vector<ResourceAmount>;

struct Contribution {
    double mass = 0;
    Vec3 position;  // kütlenin ve kuvvetin noktası, gövde ekseni
    Vec3 force;     // gövde ekseni, N
    Vec3 moment;    // gövde ekseni, N·m
    Vec3 inertia;   // kendi ağırlık merkezine göre asal atalet, kg·m²
};

struct SubsystemContext {
    double dt = 0;
    const State* state = nullptr;
    const Environment* environment = nullptr;
    Vec3 air_velocity;        // takma noktasında havanın gövdeye göre hızı, gövde ekseni, m/s
    double air_density = kSeaLevelDensity;  // platformun yüksekliğinde, kg/m³
    double resource_share = 1;  // istenen kaynağın karşılanan oranı, 0-1
};

enum class SubsystemState { Off, Running, Faulted };
const char* ToString(SubsystemState state);

class Subsystem {
public:
    virtual ~Subsystem() = default;

    virtual void Configure(DefinitionPtr definition);  // türeyen sınıf önce tabanınkini çağırır
    virtual void OnAttach(const MountPoint& mount) { mount_ = mount; }
    virtual void OnDetach() {}
    virtual ResourceList Requests() const;  // yalnızca çalışırken istenir
    virtual ResourceList Supplies() const;
    virtual void Update(const SubsystemContext&) {}
    virtual Contribution Contribute(const SubsystemContext& context) const;
    virtual std::vector<Limit> Limits() const { return limits_; }
    virtual ControlList Controls() const;
    virtual CommandResult Handle(const ControlCommand& command);
    virtual ReadoutList Readouts() const { return {}; }
    virtual PowerSource* Power() { return nullptr; }  // pil; yalnızca çalışırken sorulur
    virtual const NavigationFix* Fix() const { return nullptr; }  // konum sensörü; yalnızca çalışırken sorulur
    virtual void SetFault(bool faulted);

    // Kaynak yetersizliğinde Entity çağırır; güç gelince kendiliğinden açılmaz.
    void ShutDown();

    SubsystemState GetState() const { return state_; }
    const Definition& GetDefinition() const { return *definition_; }
    const MountPoint& Mount() const { return mount_; }
    int Priority() const { return priority_; }
    double BaseMass() const { return mass_; }
    bool Releasable() const { return releasable_; }  // havada bırakılabilen yük

protected:
    DefinitionPtr definition_;
    MountPoint mount_;
    SubsystemState state_ = SubsystemState::Off;

private:
    double mass_ = 0, cda_ = 0, plan_area_ = 0;
    Vec3 inertia_;
    bool releasable_ = false;
    int priority_ = 0;
    ResourceList requests_, supplies_;
    std::vector<Limit> limits_;
};

}  // namespace simcore
