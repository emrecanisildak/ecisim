#include "simcore/entity.h"

#include <algorithm>
#include <cmath>
#include <map>
#include <stdexcept>
#include <utility>

#include "decoys.h"
#include "fit.h"
#include "lights.h"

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
    extra_bodies_ = motion_->ExtraBodies();
    for (const MountPoint& mount : hull_mounts_)
        if (!mount.body.empty() && std::find(extra_bodies_.begin(), extra_bodies_.end(), mount.body) == extra_bodies_.end())
            throw std::invalid_argument(definition_->Id() + ": mounts." + mount.name + ".body: '" + mount.body + "' adlı gövde yok");
    const bool includes_crew = definition_->Has("mass_includes_crew") && definition_->At("mass_includes_crew").get<bool>();
    if (definition_->Has("seats"))
        for (const Json& item : definition_->At("seats"))
        {
            SeatSlot slot;
            slot.info.name = item.at("name");
            slot.info.position = Definition::ToVec3(item.at("at_m"));
            slot.info.max_mass = item.at("max_mass_kg");
            slot.info.crew = item.at("crew");
            slot.info.controls = item.at("controls").get<std::vector<std::string>>();
            if (item.contains("entry_m")) slot.info.entry = Vec3{item.at("entry_m").at(0), item.at("entry_m").at(1), 0};
            slot.info.entry_time = item.at("entry_s");
            slot.info.door = item.value("door", "");
            slot.info.needs = item.value("needs", "");
            slot.mass_in_hull = includes_crew && slot.info.crew;
            seats_.push_back(std::move(slot));
        }
    if (definition_->Has("resources"))
        for (const Json& item : definition_->At("resources"))
            resources_.push_back({item.at("name"), item.at("supply"), item.at("policy") == "paylastir", item.value("reserved", 0.0)});

    motion_->Reset(start, environment);
    if (definition_->Has("lights") || definition_->Has("light_switches")) {
        lights_ = std::make_unique<Lights>();
        lights_->Configure(*definition_, 0.37 * id_);  // yan yana duran araçların çakarları birlikte yanıp sönmesin
        ReadoutList known;
        motion_->WriteReadouts(known);
        for (const std::size_t i : continuous_) known.push_back({"control." + motion_controls_[i].name});
        lights_->CheckValues(known, definition_->Id());
    }
    if (definition_->Has("decoys")) {
        decoys_ = std::make_unique<Decoys>();
        decoys_->Configure(*definition_);
    }
    // Başlangıç donanımı uçak havada başlasa da takılıdır; yer koşulu yalnızca sonradan takmada aranır.
    for (const FitItem& item : fit) {
        const CommandResult result = Mount(item.mount, item.equipment);
        if (!result) throw std::invalid_argument(definition_->Id() + ": " + result.reason);
    }
    events_.clear();  // başlangıç donanımı olay sayılmaz
}

Entity::~Entity() = default;

ControlList Entity::Controls() const {
    ControlList list = motion_controls_;
    if (lights_) lights_->AddControls(list);
    if (decoys_) decoys_->AddControls(list);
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
        const double value = std::clamp(command.value, control.min, control.max);
        if (const CommandResult result = motion_->OnCommand(i, value); !result) return result;
        commands_[i] = value;
        return CommandResult::Accept();
    }
    if (lights_)
        if (const std::optional<CommandResult> result = lights_->Handle(command)) return *result;
    if (decoys_)
        if (const std::optional<CommandResult> result = decoys_->Handle(command, GetState().on_ground)) return *result;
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
    if (std::string why = simcore::WhyNotFit(Mounts(), fitted, mount, equipment); !why.empty()) return why;
    fitted.push_back({mount, equipment.Number("mass_kg")});
    return PayloadProblem(*definition_, fitted);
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
    const auto body = std::find(extra_bodies_.begin(), extra_bodies_.end(), subsystem->Mount().body);
    const std::size_t index = body == extra_bodies_.end() ? 0 : static_cast<std::size_t>(body - extra_bodies_.begin()) + 1;
    attached_.push_back({mount, std::move(subsystem), 1, index});
    EquipmentChanged();
    Log("attached", mount, equipment);
    return CommandResult::Accept();
}

CommandResult Entity::Detach(const std::string& mount) {
    if (!Find(mount)) return CommandResult::Reject("'" + mount + "' noktasında takılı ekipman yok");
    // Üstteki parça da ayrılır; sondan başa: önce taşınan, sonra taşıyan.
    for (std::size_t i = attached_.size(); i-- > 0;) {
        if (!IsOnMount(attached_[i].mount, mount)) continue;
        const Subsystem& store = *attached_[i].subsystem;
        if (const State& s = motion_->BodyState(attached_[i].body); store.Releasable() && !s.on_ground) {
            const Mat3 r = s.orientation.ToMatrix();
            released_.push_back({store.GetDefinition().Id(), s.position + r * store.Mount().position, s.velocity + r * Cross(s.angular_velocity, store.Mount().position),
                                 store.BaseMass(), store.GetDefinition().Number("cda_m2"), store.GetDefinition().Number("burst_m")});
        }
        attached_[i].subsystem->OnDetach();
        Log("detached", attached_[i].mount, attached_[i].subsystem->GetDefinition().Id());
        attached_.erase(attached_.begin() + static_cast<std::ptrdiff_t>(i));
    }
    EquipmentChanged();
    return CommandResult::Accept();
}

void Entity::EquipmentChanged() {
    std::vector<std::string> mounts;
    for (const Attached& item : attached_) mounts.push_back(item.mount);
    motion_->OnEquipment(mounts);
}

Subsystem* Entity::Find(const std::string& mount) {
    for (Attached& item : attached_)
        if (item.mount == mount) return item.subsystem.get();
    return nullptr;
}

double Entity::Supply(const std::string& name) const {
    double sum = 0;
    for (const Attached& item : attached_) {
        if (item.subsystem->GetState() != SubsystemState::Running) continue;
        for (const ResourceAmount& r : item.subsystem->Supplies())
            if (r.name == name) sum += r.amount;
    }
    return sum;
}

CommandResult Entity::Seat(const std::string& seat, double mass) {
    for (SeatSlot& slot : seats_) {
        if (slot.info.name != seat) continue;
        if (slot.info.occupied) return CommandResult::Reject("'" + seat + "' koltuğu dolu");
        if (!(mass > 0) || mass > slot.info.max_mass) return CommandResult::Reject("'" + seat + "' koltuğu bu kütleyi taşımaz");
        slot.info.occupied = true;
        slot.occupant_mass = mass;
        return CommandResult::Accept();
    }
    return CommandResult::Reject("'" + seat + "' adlı koltuk yok");
}

void Entity::Unseat(const std::string& seat) {
    for (SeatSlot& slot : seats_)
        if (slot.info.name == seat) {
            slot.info.occupied = false;
            slot.occupant_mass = 0;
        }
}

void Entity::SetOccupantMass(const std::string& seat, double mass) {
    for (SeatSlot& slot : seats_)
        if (slot.info.name == seat && slot.info.occupied) slot.occupant_mass = mass;
}

std::vector<SeatInfo> Entity::Seats() const {
    std::vector<SeatInfo> seats;
    for (const SeatSlot& slot : seats_) seats.push_back(slot.info);
    return seats;
}

const SeatInfo* Entity::FindSeat(const std::string& seat) const {
    for (const SeatSlot& slot : seats_)
        if (slot.info.name == seat) return &slot.info;
    return nullptr;
}

bool SeatInfo::Offers(const std::string& control) const {
    const std::string base = control.substr(0, control.find('.'));
    return std::any_of(controls.begin(), controls.end(), [&](const std::string& c) { return c == "*" || c == control || c == base; });
}

CommandResult Entity::StartAttach(const std::string& mount, const std::string& equipment) {
    if (fitting_) return CommandResult::Reject("önceki takma bitmedi");
    if (!GetState().on_ground) return CommandResult::Reject("ekipman yalnızca yerde takılır");
    const DefinitionPtr definition = library_->Equipment(equipment);
    if (definition->IsAbstract()) return CommandResult::Reject("'" + equipment + "' bir şablondur");
    if (const std::string why = WhyNotFit(mount, *definition); !why.empty()) return CommandResult::Reject(why);
    const double time = definition->Number("fit_s");
    if (time <= 0) return Mount(mount, equipment);
    fitting_ = Fitting{mount, equipment, time, time};
    return CommandResult::Accept();
}

CommandResult Entity::StartDetach(const std::string& mount) {
    if (fitting_) return CommandResult::Reject("önceki takma bitmedi");
    const Subsystem* const subsystem = Find(mount);
    if (!subsystem) return CommandResult::Reject("'" + mount + "' noktasında takılı ekipman yok");
    const double time = subsystem->GetDefinition().Number("fit_s");
    if (time <= 0) return Detach(mount);
    fitting_ = Fitting{mount, "", time, time};
    return CommandResult::Accept();
}

void Entity::SetFault(const std::string& part, bool faulted) {
    const char* const type = faulted ? "fault" : "fault_cleared";
    if (Subsystem* subsystem = Find(part)) {
        subsystem->SetFault(faulted);
        Log(type, part, subsystem->GetDefinition().Id());
        return;
    }
    const std::vector<std::string> points = motion_->FaultPoints();
    if (std::find(points.begin(), points.end(), part) == points.end())
        throw std::invalid_argument("'" + part + "' noktasında takılı ekipman yok, bu adda bir parça da yok");
    motion_->SetFault(part, faulted);
    Log(type, part, definition_->Id());
}

std::vector<std::string> Entity::FaultPoints() const {
    std::vector<std::string> points = motion_->FaultPoints();
    for (const Attached& item : attached_) points.push_back(item.mount);
    return points;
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

double Entity::TotalMass() const { return definition_->Number("mass_kg") + ExtraMass(); }

void Entity::DistributeResources() {
    struct Demand {
        Attached* item;
        double amount;
    };
    std::map<std::string, double> supply;
    std::map<std::string, std::vector<Demand>> demand;
    for (const Resource& resource : resources_) supply[resource.name] += resource.supply - resource.reserved;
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
            // Pay önceliğe göre dağılır; öncelikler eşitse herkes aynı oranda azalır. İsteği dolan sıradan çıkar.
            std::vector<double> share(demands.size(), 0);
            double left = available;
            for (std::size_t round = 0; round < demands.size() && left > 1e-9 * available; ++round) {
                double weight = 0;
                for (std::size_t i = 0; i < demands.size(); ++i)
                    if (share[i] < 1) weight += demands[i].amount * (demands[i].item->subsystem->Priority() + 1.0);
                if (weight <= 0) break;
                const double level = left / weight;
                left = 0;
                for (std::size_t i = 0; i < demands.size(); ++i) {
                    if (share[i] >= 1) continue;
                    share[i] += level * (demands[i].item->subsystem->Priority() + 1.0);
                    if (share[i] > 1) {
                        left += (share[i] - 1) * demands[i].amount;
                        share[i] = 1;
                    }
                }
            }
            for (std::size_t i = 0; i < demands.size(); ++i)
                demands[i].item->resource_share = std::min(demands[i].item->resource_share, share[i]);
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
    const State& state = motion_->BodyState(item.body);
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
    if (lights_) lights_->Reset();
    if (decoys_) decoys_->Reset();
    motion_->Reset(start, environment);
}

void Entity::Step(const Environment& environment, double dt) {
    if (fitting_ && (fitting_->left -= dt) <= 0) {
        const Fitting done = *std::exchange(fitting_, std::nullopt);
        const CommandResult result = done.equipment.empty() ? Detach(done.mount) : Attach(done.mount, done.equipment);
        if (!result) Log("fit_failed", done.mount, result.reason);
    }
    DistributeResources();

    Contributions total;
    total.fitting = fitting_.has_value();
    total.bodies.resize(extra_bodies_.size());
    for (const Resource& resource : resources_)
        if (resource.name == "electrical") total.electrical += resource.reserved;
    for (Attached& item : attached_) {
        const SubsystemContext context = ContextFor(item, environment, dt);
        item.subsystem->Update(context);
        const Contribution part = item.subsystem->Contribute(context);
        Contributions& body = item.body == 0 ? total : total.bodies[item.body - 1];
        body.AddMass(part.mass, part.position);
        body.AddForce(part.force, part.position);
        body.moment += part.moment;
        body.inertia += Mat3::Diagonal(part.inertia.x, part.inertia.y, part.inertia.z);
        if (item.subsystem->GetState() != SubsystemState::Running) continue;
        for (const ResourceAmount& r : item.subsystem->Requests())
            if (r.name == "electrical") total.electrical += r.amount * item.resource_share;
        for (ResourceAmount& r : item.subsystem->Supplies()) total.supplies.emplace_back(std::move(r.name), r.amount);
        if (PowerSource* power = item.subsystem->Power()) total.power = power;
        if (const NavigationFix* fix = item.subsystem->Fix()) total.fixes.push_back(fix);
    }
    for (const SeatSlot& seat : seats_)
        if (!seat.mass_in_hull) total.AddMass(seat.occupant_mass, seat.info.position);

    total.limits = Limits();

    motion_->Step(total, commands_, environment, dt);
    if (lights_) lights_->Advance(dt);
    if (decoys_) decoys_->Advance(dt, GetState().on_ground);
    ++step_;
}

void Entity::WriteHull(ReadoutList& out) const {
    motion_->WriteReadouts(out);
    for (std::size_t i = 0; i < commands_.size(); ++i)
        out.push_back({"control." + motion_controls_[continuous_[i]].name, commands_[i], "", ReadoutGroup::Visual, ""});
    if (lights_) lights_->Write(out);
    if (decoys_) decoys_->Write(out);
}

StatePacket Entity::Packet() const {
    StatePacket packet;
    packet.id = id_;
    packet.definition = definition_->Id();
    packet.step = step_;
    packet.state = GetState();
    for (std::size_t i = 0; i < extra_bodies_.size(); ++i) packet.bodies.push_back({extra_bodies_[i], motion_->BodyState(i + 1)});
    WriteHull(packet.readouts);
    motion_->PredictPath(packet.path);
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
