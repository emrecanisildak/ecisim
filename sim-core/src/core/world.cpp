#include "simcore/world.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <stdexcept>

#include "workers.h"

namespace simcore {
namespace {

constexpr std::size_t kChunk = 8;     // bir parçada adımlanan entity
constexpr double kEntryReach = 1.0;   // m, biniş noktasına bundan yakın olan biner
constexpr double kStopped = 0.2;      // m/s
constexpr std::size_t kMaxBursts = 64, kMaxEffects = 64;
constexpr double kLanternFall = 4.5;  // m/s, paraşütlü aydınlatma fişeğinin inişi
constexpr double kStoppedTurn = 0.05; // rad/s

bool IsStopped(const State& s) { return s.on_ground && Norm(s.velocity) < kStopped && Norm(s.angular_velocity) < kStoppedTurn; }

std::string Metres(double value) {
    char text[32];
    std::snprintf(text, sizeof text, "%.1f m", value);
    return text;
}

}  // namespace

const char* ToString(SeatPhase phase) {
    switch (phase) {
        case SeatPhase::Reserved: return "ayrildi";
        case SeatPhase::Entering: return "biniyor";
        case SeatPhase::Seated: return "oturuyor";
        case SeatPhase::Leaving: return "iniyor";
        case SeatPhase::None: break;
    }
    return "yok";
}

World::World(std::shared_ptr<const EntityLibrary> library) : library_(std::move(library)) {
    SetTerrain(std::make_shared<PlaneTerrain>());
}

World::~World() = default;

void World::SetThreads(int count) { workers_ = count > 1 ? std::make_unique<Workers>(count - 1) : nullptr; }

void World::SetTerrain(std::shared_ptr<const ITerrain> terrain) {
    if (!terrain) throw std::invalid_argument("Zemin boş olamaz");
    terrain_ = std::move(terrain);
    environment_.terrain = terrain_.get();
    RefreshAround();
}

void World::SetObstacles(std::shared_ptr<const IObstacles> obstacles) {
    obstacles_ = std::move(obstacles);
    environment_.obstacles = obstacles_.get();
    RefreshAround();
}

void World::SetLadders(std::vector<Ladder> ladders) {
    ladders_ = std::move(ladders);
    environment_.ladders = &ladders_;
    RefreshAround();
}

EntityId World::Spawn(const std::string& definition, const std::string& fit, const StartState& start) {
    const DefinitionPtr type = library_->Entity(definition);
    const Fit resolved = library_->ResolveFit(*type, fit);
    const EntityId id = next_id_++;
    Environment& around = around_[id];  // modeller adresini saklayabilir: varlıktan önce yerleşir
    SetAround(around, start.position);
    std::unique_ptr<Entity> entity;
    try {
        entity = std::make_unique<Entity>(id, type, library_, resolved, start, around);
    } catch (...) {
        around_.erase(id);
        throw;
    }
    order_.push_back({entity.get(), &around});
    entities_[id] = std::move(entity);
    return id;
}

void World::Remove(EntityId id) {
    if (!Has(id)) throw std::out_of_range("Entity yok: " + std::to_string(id));
    for (auto& [person, status] : seats_)
        if (status.vehicle == id && status.phase != SeatPhase::None) PutOut(person, "araç yok oldu");
    if (const auto it = seats_.find(id); it != seats_.end()) {
        PutOut(id, "");
        seats_.erase(it);
    }
    std::erase_if(order_, [entity = &Get(id)](const Slot& slot) { return slot.entity == entity; });
    entities_.erase(id);
    around_.erase(id);
}

Entity& World::Get(EntityId id) {
    const auto it = entities_.find(id);
    if (it == entities_.end()) throw std::out_of_range("Entity yok: " + std::to_string(id));
    return *it->second;
}

std::vector<EntityId> World::Ids() const {
    std::vector<EntityId> ids;
    for (const auto& [id, entity] : entities_) ids.push_back(id);
    return ids;
}

void World::SetAround(Environment& around, const Vec3& position) const {
    around = environment_;
    if (!weather_) return;
    const WeatherSample here = weather_->At(position, Time());
    around.wind = here.wind;
    around.air_density = kSeaLevelDensity * here.pressure_ratio;
    around.temperature_offset = here.temperature_offset;
    around.icing = here.icing;
    around.ground_friction = here.GroundFriction();
}

void World::RefreshAround() {
    for (const Slot& slot : order_) SetAround(*slot.around, slot.entity->GetState().position);
}

void World::Step() {
    const auto step = [this](const Slot& slot) {
        SetAround(*slot.around, slot.entity->GetState().position);
        slot.entity->Step(*slot.around, kStep);
    };
    if (workers_ && order_.size() > kChunk)
        workers_->Run((order_.size() + kChunk - 1) / kChunk, [&](std::size_t part) {
            const std::size_t end = std::min(order_.size(), (part + 1) * kChunk);
            for (std::size_t i = part * kChunk; i < end; ++i) step(order_[i]);
        });
    else
        for (const Slot& slot : order_) step(slot);
    UpdateSeats();
    UpdateFalling();
    UpdateEffects();
    ++step_;
}

void World::Explode(const Vec3& position, double size, Burst::Kind kind) {
    if (!(size > 0)) throw std::invalid_argument("Patlamanın büyüklüğü artı olmalı");
    Burst burst{++burst_count_, Time(), position, size, kind, false};
    const double ground = terrain_->Sample(position.x, position.y).height;
    burst.on_ground = position.z < ground + 0.5 * size;
    burst.position.z = std::max(position.z, ground);
    if (bursts_.size() >= kMaxBursts) bursts_.erase(bursts_.begin());
    bursts_.push_back(burst);
}

std::uint32_t World::Begin(Effect effect) {
    if (!(effect.size > 0) || !(effect.duration > 0)) throw std::invalid_argument("Etkinin boyu ve süresi artı olmalı");
    const double ground = terrain_->Sample(effect.position.x, effect.position.y).height;
    effect.position.z = effect.kind == Effect::Kind::Illumination ? std::max(effect.position.z, ground) : ground;
    effect.start = Time();
    effect.number = ++effect_count_;
    if (effects_.size() >= kMaxEffects) effects_.erase(effects_.begin());
    effects_.push_back(effect);
    return effect.number;
}

void World::UpdateEffects() {
    const double now = Time();
    std::erase_if(effects_, [now](const Effect& e) { return now > e.start + e.duration + kEffectFade; });
    for (Effect& e : effects_) {
        const double age = now - e.start;
        if (age >= e.duration || (e.kind != Effect::Kind::Illumination && e.kind != Effect::Kind::Whirl)) continue;
        Environment around;
        SetAround(around, e.position);
        Vec3 moves = around.wind;
        if (e.kind == Effect::Kind::Whirl) {
            // Hortum rüzgârla yol alır, iki yana salınarak gezer.
            const double way = 2.4 * std::sin(0.071 * age + 1.7 * e.number) + 1.9 * std::sin(0.023 * age + 0.9 * e.number);
            moves = {0.7 * moves.x + 1.6 * std::cos(way), 0.7 * moves.y + 1.6 * std::sin(way), 0};
        } else moves.z -= kLanternFall;
        e.position += moves * kStep;
        const double ground = terrain_->Sample(e.position.x, e.position.y).height;
        if (e.kind == Effect::Kind::Whirl) e.position.z = ground;
        else if (e.position.z <= ground) {  // yere değen fişek söner
            e.position.z = ground;
            e.duration = std::max(age, kStep);
        }
    }
}

// Bırakılan yük dönmez: yerçekimi ve havanın direnci altındaki bir noktadır.
void World::UpdateFalling() {
    for (const Slot& slot : order_)
        for (ReleasedStore& store : slot.entity->TakeReleased()) falling_.push_back({++falling_count_, std::move(store)});
    std::erase_if(falling_, [this](FallingStore& item) {
        ReleasedStore& s = item.store;
        Environment around;
        SetAround(around, s.position);
        const Vec3 air = around.wind - s.velocity;
        const Vec3 pull = air * (0.5 * around.AirAt(s.position.z).density * s.drag_area * Norm(air) / std::max(s.mass, 0.1));
        s.velocity += (pull + Vec3{0, 0, -kGravity}) * kStep;
        const Vec3 next = s.position + s.velocity * kStep;
        const double ground = terrain_->Sample(next.x, next.y).height;
        if (next.z > ground) {
            s.position = next;
            return false;
        }
        const double drop = s.position.z - next.z, share = drop > 1e-6 ? std::clamp((s.position.z - ground) / drop, 0.0, 1.0) : 1;
        Vec3 hit = s.position + (next - s.position) * share;
        hit.z = ground;
        if (s.burst > 0) Explode(hit, s.burst, Burst::Kind::Blast);
        else Explode(hit, std::clamp(0.5 * std::cbrt(s.mass), 0.5, 6.0), Burst::Kind::Impact);
        return true;
    });
}

SeatStatus World::SeatOf(EntityId person) const {
    const auto it = seats_.find(person);
    return it == seats_.end() ? SeatStatus{} : it->second;
}

Vec3 World::EntryPoint(EntityId vehicle, const std::string& seat) {
    const Entity& entity = Get(vehicle);
    const SeatInfo* const info = entity.FindSeat(seat);
    if (!info || !info->entry) throw std::invalid_argument("'" + seat + "' koltuğunun biniş noktası yok");
    const State& s = entity.GetState();
    Vec3 point = s.position + s.orientation.ToMatrix() * *info->entry;
    point.z = terrain_->Sample(point.x, point.y).height;
    return point;
}

CommandResult World::ReserveSeat(EntityId person, EntityId vehicle, const std::string& seat) {
    Entity& rider = Get(person);
    if (!rider.CanBeCarried()) return CommandResult::Reject("bu tür koltuğa oturamaz");
    if (person == vehicle || !Has(vehicle)) return CommandResult::Reject("böyle bir araç yok");
    const SeatInfo* const info = Get(vehicle).FindSeat(seat);
    if (!info) return CommandResult::Reject("'" + seat + "' adlı koltuk yok");
    if (!info->entry) return CommandResult::Reject("'" + seat + "' koltuğunun biniş noktası yok");
    const SeatStatus current = SeatOf(person);
    if (current.phase != SeatPhase::None && current.phase != SeatPhase::Reserved) return CommandResult::Reject("zaten koltukta");
    if (info->occupied) return CommandResult::Reject("'" + seat + "' koltuğu dolu");
    for (const auto& [other, status] : seats_)
        if (other != person && status.phase != SeatPhase::None && status.vehicle == vehicle && status.seat == seat)
            return CommandResult::Reject("'" + seat + "' koltuğunu başkası ayırdı");
    if (rider.TotalMass() > info->max_mass) return CommandResult::Reject("'" + seat + "' koltuğu bu kütleyi taşımaz");
    if (!info->needs.empty()) {
        const Definition& type = rider.GetDefinition();
        const auto known = type.Has("qualifications") ? type.At("qualifications").get<std::vector<std::string>>() : std::vector<std::string>{};
        if (std::find(known.begin(), known.end(), info->needs) == known.end())
            return CommandResult::Reject("'" + seat + "' koltuğu '" + info->needs + "' niteliği istiyor");
    }
    seats_[person] = {SeatPhase::Reserved, vehicle, seat, 0, false, ""};
    return CommandResult::Accept();
}

void World::CancelSeat(EntityId person) {
    const SeatPhase phase = SeatOf(person).phase;
    if (phase == SeatPhase::Reserved || phase == SeatPhase::Entering) PutOut(person, "vazgeçildi");
}

CommandResult World::EnterSeat(EntityId person) {
    const auto it = seats_.find(person);
    if (it == seats_.end() || it->second.phase != SeatPhase::Reserved) return CommandResult::Reject("ayrılmış koltuk yok");
    SeatStatus& status = it->second;
    const Entity& vehicle = Get(status.vehicle);
    const State& rider = Get(person).GetState();
    if (!IsStopped(vehicle.GetState())) return CommandResult::Reject("araç durmuyor");
    if (!rider.on_ground) return CommandResult::Reject("ayakları yerde değil");
    const Vec3 gap = EntryPoint(status.vehicle, status.seat) - rider.position;
    if (const double distance = std::hypot(gap.x, gap.y); distance > kEntryReach)
        return CommandResult::Reject("biniş noktası " + Metres(distance) + " uzakta");
    if (const std::string& door = vehicle.FindSeat(status.seat)->door; !door.empty() && vehicle.Packet().Value("door." + door) < 0.99)
        return CommandResult::Reject("'" + door + "' kapısı kapalı");
    status.phase = SeatPhase::Entering;
    status.progress = 0;
    return CommandResult::Accept();
}

CommandResult World::LeaveSeat(EntityId person) {
    const auto it = seats_.find(person);
    if (it == seats_.end() || it->second.phase != SeatPhase::Seated) return CommandResult::Reject("koltukta değil");
    SeatStatus& status = it->second;
    const Entity& vehicle = Get(status.vehicle);
    if (!IsStopped(vehicle.GetState())) return CommandResult::Reject("araç durmuyor");
    if (status.belt) return CommandResult::Reject("kemer takılı");
    if (const std::string& door = vehicle.FindSeat(status.seat)->door; !door.empty() && vehicle.Packet().Value("door." + door) < 0.99)
        return CommandResult::Reject("'" + door + "' kapısı kapalı");
    if (!Get(person).CanStandAt(EntryPoint(status.vehicle, status.seat), vehicle.GetState().HeadingDeg(), environment_))
        return CommandResult::Reject("çıkış dolu");
    status.phase = SeatPhase::Leaving;
    status.progress = 0;
    return CommandResult::Accept();
}

CommandResult World::SetBelt(EntityId person, bool on) {
    const auto it = seats_.find(person);
    if (it == seats_.end() || it->second.phase != SeatPhase::Seated) return CommandResult::Reject("koltukta değil");
    it->second.belt = on;
    return CommandResult::Accept();
}

CommandResult World::SendFromSeat(EntityId person, const ControlCommand& command) {
    const SeatStatus status = SeatOf(person);
    if (status.phase != SeatPhase::Seated) return CommandResult::Reject("koltukta değil");
    Entity& vehicle = Get(status.vehicle);
    if (!vehicle.FindSeat(status.seat)->Offers(command.name))
        return CommandResult::Reject("'" + command.name + "' kumandası '" + status.seat + "' koltuğunda yok");
    return vehicle.Send(command);
}

ControlList World::SeatControls(EntityId person) {
    const SeatStatus status = SeatOf(person);
    if (status.phase != SeatPhase::Seated) return {};
    const Entity& vehicle = Get(status.vehicle);
    const SeatInfo& seat = *vehicle.FindSeat(status.seat);
    ControlList list = vehicle.Controls();
    std::erase_if(list, [&](const ControlInfo& c) { return !seat.Offers(c.name); });
    return list;
}

State World::SeatState(const Entity& vehicle, const SeatInfo& seat) const {
    State s = vehicle.GetState();
    const Mat3 r = s.orientation.ToMatrix();
    s.velocity += r * Cross(s.angular_velocity, seat.position);
    s.position += r * seat.position;
    s.on_ground = false;
    return s;
}

void World::PutOut(EntityId person, const std::string& why) {
    SeatStatus& status = seats_.at(person);
    Entity& rider = Get(person);
    Entity& vehicle = Get(status.vehicle);
    if (status.phase == SeatPhase::Entering || status.phase == SeatPhase::Leaving || status.phase == SeatPhase::Seated) {
        State outside = SeatState(vehicle, *vehicle.FindSeat(status.seat));
        const Vec3 entry = EntryPoint(status.vehicle, status.seat);
        const double heading = outside.HeadingDeg();
        // Uçan veya giden araçtan düşen kişi olduğu yerde kalır.
        if (IsStopped(vehicle.GetState()) && rider.CanStandAt(entry, heading, environment_)) outside.position = entry;
        outside.orientation = OrientationFrom(heading, {0, 0, 1});
        rider.Carry(&outside);
        rider.Carry(nullptr);
        vehicle.Unseat(status.seat);
    }
    status = {};
    status.cancelled = why;
}

void World::UpdateSeats() {
    for (auto& [person, status] : seats_) {
        if (status.phase == SeatPhase::None || status.phase == SeatPhase::Reserved) continue;
        Entity& rider = Get(person);
        Entity& vehicle = Get(status.vehicle);
        const SeatInfo& seat = *vehicle.FindSeat(status.seat);
        State place = SeatState(vehicle, seat);
        if (status.phase == SeatPhase::Seated) {
            vehicle.SetOccupantMass(status.seat, rider.TotalMass());
            rider.Carry(&place);
            continue;
        }
        if (!IsStopped(vehicle.GetState())) {
            if (status.phase == SeatPhase::Leaving) {  // araç kalktı: yerine oturur
                status.phase = SeatPhase::Seated;
                rider.Carry(&place);
            } else {
                PutOut(person, "araç hareket etti");
            }
            continue;
        }
        status.progress = seat.entry_time > 0 ? std::min(1.0, status.progress + kStep / seat.entry_time) : 1;
        const bool entering = status.phase == SeatPhase::Entering;
        const double u = entering ? status.progress : 1 - status.progress;
        const Vec3 entry = EntryPoint(status.vehicle, status.seat);
        if (status.progress < 1) {
            place.position = entry + (place.position - entry) * (u * u * (3 - 2 * u));
            rider.Carry(&place);
        } else if (entering) {
            if (const CommandResult result = vehicle.Seat(status.seat, rider.TotalMass()); !result) {
                PutOut(person, result.reason);
                continue;
            }
            status.phase = SeatPhase::Seated;
            rider.Carry(&place);
        } else if (rider.CanStandAt(entry, vehicle.GetState().HeadingDeg(), environment_)) {
            PutOut(person, "");
        } else {
            status.phase = SeatPhase::Seated;
            status.cancelled = "çıkış doldu";
            rider.Carry(&place);
        }
    }
}

}  // namespace simcore
