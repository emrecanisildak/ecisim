#include "simcore/entity.h"

#include <algorithm>
#include <cmath>
#include <map>
#include <stdexcept>
#include <utility>

#include "fit.h"

namespace simcore {
namespace {

constexpr std::size_t kMaxPendingEvents = 1024;  // kimse okumuyorsa en eskiler atılır

}  // namespace

const Readout* StatePacket::Find(const std::string& name) const {
    const auto it = std::find_if(readouts.begin(), readouts.end(), [&](const Readout& r) { return r.name == name; });
    return it == readouts.end() ? nullptr : &*it;
}

double StatePacket::Value(const std::string& name) const {
    if (const Readout* readout = Find(name)) return readout->value;
    throw std::out_of_range("Okunan değer yok: " + name);
}

Entity::Entity(EntityId id, DefinitionPtr definition, std::shared_ptr<const EntityLibrary> library, const Fit& fit,
               const StartState& start, const Environment& environment)
    : id_(id), definition_(std::move(definition)), library_(std::move(library)) {
    if (definition_->IsAbstract()) throw std::invalid_argument("'" + definition_->Id() + "' bir şablondur, sahneye konamaz");

    motion_ = Registry<MotionModel>::Instance().Create(definition_->Family());
    motion_->Configure(*definition_);
    motion_controls_ = motion_->Controls();
    for (std::size_t i = 0; i < motion_controls_.size(); ++i)
        if (motion_controls_[i].type == ControlType::Continuous) continuous_.push_back(i);
    commands_.assign(continuous_.size(), 0.0);

    hull_mounts_ = MountsOf(*definition_);
    const bool includes_crew = definition_->At("mass_includes_crew");
    if (definition_->Has("seats"))
        for (const Json& item : definition_->At("seats"))
            seats_.push_back({item.at("name"), Definition::ToVec3(item.at("at_m")), item.at("max_mass_kg"),
                              includes_crew && item.at("crew").get<bool>()});
    if (definition_->Has("resources"))
        for (const Json& item : definition_->At("resources"))
            resources_.push_back({item.at("name"), item.at("supply"), item.at("policy") == "paylastir"});

    motion_->Reset(start, environment);
    // Başlangıç donanımı uçak havada başlasa da takılıdır; yer koşulu yalnızca sonradan takmada aranır.
    for (const FitItem& item : fit) {
        const CommandResult result = Mount(item.mount, item.equipment);
        if (!result) throw std::invalid_argument(definition_->Id() + ": " + result.reason);
    }
    events_.clear();  // başlangıç donanımı olay sayılmaz
}

ControlList Entity::Controls() const {
    ControlList list = motion_controls_;
    for (const Attached& item : attached_)
        for (ControlInfo control : item.subsystem->Controls()) {
            control.name = item.mount + "." + control.name;
            list.push_back(std::move(control));
        }
    return list;
}

CommandResult Entity::Send(const ControlCommand& command) {
    if (!std::isfinite(command.value)) return CommandResult::Reject("'" + command.name + "' değeri sayı değil");

    if (const std::size_t dot = command.name.find('.'); dot != std::string::npos) {
        const std::string mount = command.name.substr(0, dot);
        Subsystem* subsystem = Find(mount);
        if (!subsystem) return CommandResult::Reject("'" + mount + "' noktasında takılı ekipman yok");
        return subsystem->Handle({command.name.substr(dot + 1), command.value, command.text});
    }
    for (std::size_t i = 0; i < continuous_.size(); ++i) {
        const ControlInfo& control = motion_controls_[continuous_[i]];
        if (control.name != command.name) continue;
        commands_[i] = std::clamp(command.value, control.min, control.max);
        motion_->OnCommand(i);
        return CommandResult::Accept();
    }
    return motion_->Handle(command);
}

std::vector<MountPoint> Entity::Mounts() const {
    std::vector<MountPoint> mounts = hull_mounts_;
    for (const Attached& item : attached_)
        for (MountPoint& child : MountsOf(item.subsystem->GetDefinition(), &item.subsystem->Mount()))
            mounts.push_back(std::move(child));
    return mounts;
}

std::string Entity::WhyNotFit(const std::string& mount, const Definition& equipment) const {
    std::vector<FittedItem> fitted;
    for (const Attached& item : attached_) fitted.push_back({item.mount, item.subsystem->BaseMass()});
    return simcore::WhyNotFit(Mounts(), fitted, mount, equipment);
}

CommandResult Entity::Attach(const std::string& mount, const std::string& equipment) {
    if (!GetState().on_ground) return CommandResult::Reject("ekipman yalnızca yerde takılır");
    return Mount(mount, equipment);
}

CommandResult Entity::Mount(const std::string& mount, const std::string& equipment) {
    const DefinitionPtr definition = library_->Equipment(equipment);
    if (definition->IsAbstract()) return CommandResult::Reject("'" + equipment + "' bir şablondur");
    if (const std::string why = WhyNotFit(mount, *definition); !why.empty()) return CommandResult::Reject(why);

    auto subsystem = Registry<Subsystem>::Instance().Create(definition->Family());
    subsystem->Configure(definition);
    for (const MountPoint& point : Mounts())
        if (point.name == mount) subsystem->OnAttach(point);
    attached_.push_back({mount, std::move(subsystem)});
    Log("attached", mount, equipment);
    return CommandResult::Accept();
}

CommandResult Entity::Detach(const std::string& mount) {
    if (!Find(mount)) return CommandResult::Reject("'" + mount + "' noktasında takılı ekipman yok");
    // Üstteki parça da ayrılır; sondan başa: önce taşınan, sonra taşıyan.
    for (std::size_t i = attached_.size(); i-- > 0;) {
        if (!IsOnMount(attached_[i].mount, mount)) continue;
        attached_[i].subsystem->OnDetach();
        Log("detached", attached_[i].mount, attached_[i].subsystem->GetDefinition().Id());
        attached_.erase(attached_.begin() + static_cast<std::ptrdiff_t>(i));
    }
    return CommandResult::Accept();
}

Subsystem* Entity::Find(const std::string& mount) {
    for (Attached& item : attached_)
        if (item.mount == mount) return item.subsystem.get();
    return nullptr;
}

CommandResult Entity::Seat(const std::string& seat, double mass) {
    for (SeatSlot& slot : seats_) {
        if (slot.name != seat) continue;
        if (slot.occupied) return CommandResult::Reject("'" + seat + "' koltuğu dolu");
        if (!(mass > 0) || mass > slot.max_mass) return CommandResult::Reject("'" + seat + "' koltuğu bu kütleyi taşımaz");
        slot.occupied = true;
        slot.occupant_mass = mass;
        return CommandResult::Accept();
    }
    return CommandResult::Reject("'" + seat + "' adlı koltuk yok");
}

void Entity::Unseat(const std::string& seat) {
    for (SeatSlot& slot : seats_)
        if (slot.name == seat) {
            slot.occupied = false;
            slot.occupant_mass = 0;
        }
}

void Entity::SetFault(const std::string& mount, bool faulted) {
    Subsystem* subsystem = Find(mount);
    if (!subsystem) throw std::invalid_argument("'" + mount + "' noktasında takılı ekipman yok");
    subsystem->SetFault(faulted);
    Log(faulted ? "fault" : "fault_cleared", mount, subsystem->GetDefinition().Id());
}

std::vector<Limit> Entity::Limits() const {
    std::vector<Limit> narrowest;
    for (const Attached& item : attached_)
        for (const Limit& limit : item.subsystem->Limits()) {
            const auto known = std::find_if(narrowest.begin(), narrowest.end(), [&](const Limit& l) { return l.name == limit.name; });
            if (known == narrowest.end()) {
                narrowest.push_back(limit);
                continue;
            }
            known->min = std::max(known->min, limit.min);
            known->max = std::min(known->max, limit.max);
        }
    return narrowest;
}

double Entity::ExtraMass() const {
    double mass = 0;
    SubsystemContext context;
    const Environment calm;
    context.state = &GetState();
    context.environment = &calm;
    for (const Attached& item : attached_) mass += item.subsystem->Contribute(context).mass;
    for (const SeatSlot& seat : seats_)
        if (!seat.mass_in_hull) mass += seat.occupant_mass;
    return mass;
}

void Entity::DistributeResources() {
    struct Demand {
        Attached* item;
        double amount;
    };
    std::map<std::string, double> supply;
    std::map<std::string, std::vector<Demand>> demand;
    for (const Resource& resource : resources_) supply[resource.name] += resource.supply;
    for (Attached& item : attached_) {
        item.resource_share = 1;
        if (item.subsystem->GetState() != SubsystemState::Running) continue;
        for (const ResourceAmount& r : item.subsystem->Supplies()) supply[r.name] += r.amount;
        for (const ResourceAmount& r : item.subsystem->Requests()) demand[r.name].push_back({&item, r.amount});
    }
    for (auto& [name, demands] : demand) {
        // Başka bir kaynağın yetmemesi yüzünden az önce kapananlar artık istemez.
        std::erase_if(demands, [](const Demand& d) { return d.item->subsystem->GetState() != SubsystemState::Running; });
        double total = 0;
        for (const Demand& d : demands) total += d.amount;
        const double available = supply[name];
        if (total <= available) continue;

        const auto policy = std::find_if(resources_.begin(), resources_.end(), [&, n = name](const Resource& r) { return r.name == n; });
        if (policy != resources_.end() && policy->share) {
            for (const Demand& d : demands) d.item->resource_share = std::min(d.item->resource_share, available / total);
            continue;
        }
        // En düşük öncelikli kapanır; eşitlikte en son takılan.
        std::stable_sort(demands.begin(), demands.end(), [](const Demand& a, const Demand& b) {
            return a.item->subsystem->Priority() > b.item->subsystem->Priority();
        });
        while (total > available && !demands.empty()) {
            const Demand last = demands.back();
            demands.pop_back();
            last.item->subsystem->ShutDown();
            total -= last.amount;
            Log("shut_down", last.item->mount, name + " yetmedi");
        }
    }
}

SubsystemContext Entity::ContextFor(const Attached& item, const Environment& environment, double dt) const {
    const State& state = GetState();
    SubsystemContext context;
    context.dt = dt;
    context.state = &state;
    context.environment = &environment;
    context.air_density = environment.AirAt(state.position.z).density;
    context.air_velocity = state.orientation.ToMatrix().Transposed() * (environment.wind - state.velocity) -
                           Cross(state.angular_velocity, item.subsystem->Mount().position) + motion_->AirflowAt(item.subsystem->Mount().position);
    context.resource_share = item.resource_share;
    return context;
}

void Entity::Reset(const StartState& start, const Environment& environment) {
    std::fill(commands_.begin(), commands_.end(), 0.0);
    motion_->Reset(start, environment);
}

void Entity::Step(const Environment& environment, double dt) {
    DistributeResources();

    Contributions total;
    for (Attached& item : attached_) {
        const SubsystemContext context = ContextFor(item, environment, dt);
        item.subsystem->Update(context);
        const Contribution part = item.subsystem->Contribute(context);
        total.AddMass(part.mass, part.position);
        total.AddForce(part.force, part.position);
        total.moment += part.moment;
        total.inertia += Mat3::Diagonal(part.inertia.x, part.inertia.y, part.inertia.z);
    }
    for (const SeatSlot& seat : seats_)
        if (!seat.mass_in_hull) total.AddMass(seat.occupant_mass, seat.position);

    total.limits = Limits();

    motion_->Step(total, commands_, environment, dt);
    ++step_;
}

StatePacket Entity::Packet() const {
    StatePacket packet;
    packet.id = id_;
    packet.definition = definition_->Id();
    packet.step = step_;
    packet.state = GetState();
    motion_->WriteReadouts(packet.readouts);
    for (const Attached& item : attached_) {
        packet.equipment.push_back({item.mount, item.subsystem->GetDefinition().Id(), item.subsystem->GetState()});
        for (Readout readout : item.subsystem->Readouts()) {
            readout.name = item.mount + "." + readout.name;
            packet.readouts.push_back(std::move(readout));
        }
    }
    return packet;
}

std::vector<Event> Entity::TakeEvents() { return std::exchange(events_, {}); }

void Entity::Log(std::string type, std::string source, std::string detail) {
    if (events_.size() >= kMaxPendingEvents) events_.erase(events_.begin());
    events_.push_back({step_, std::move(type), std::move(source), std::move(detail)});
}

}  // namespace simcore
