#include "simcore/uav_operator_api.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

#include "simcore/cockpit_api.h"

namespace simcore {
namespace {

constexpr int kTelemetryEvery = 12;     // adım; saniyede 10 paket
constexpr double kLinkTimeout = 1.0;    // s; araç bu kadar ses duymayınca bağı kopuk sayar
constexpr double kQualityTime = 3.0;    // s

Json RunwayJson(const RunwayInfo& r) {
    return {{"threshold", {r.x, r.y}}, {"heading", r.heading}, {"length", r.length}, {"width", r.width}, {"elevation", r.elevation}};
}
Json LoiterJson(const LoiterInfo& l) {
    return {{"center", {l.x, l.y}}, {"radius", l.radius}, {"clockwise", l.clockwise}, {"seconds", l.seconds}};
}

}  // namespace

const char* ToString(TicketState state) {
    switch (state) {
        case TicketState::Accepted: return "kabul edildi";
        case TicketState::Rejected: return "reddedildi";
        default: return "iletildi";
    }
}

UavDataLink::UavDataLink(World& world, EntityId vehicle, std::uint64_t seed)
    : world_(world), vehicle_(vehicle), random_(seed), last_heard_(world.StepCount()) {
    const Definition& definition = world.Get(vehicle).GetDefinition();
    if (!definition.Has("data_links")) throw std::invalid_argument("'" + definition.Id() + "' türünde data_links yok");
    for (const Json& item : definition.At("data_links")) {
        Link link;
        link.name = item.at("name");
        link.needs = item.value("needs", "");
        link.latency = item.at("latency_s");
        link.loss = item.value("loss", 0.0);
        link.range = item.value("range_m", 0.0);
        link.max_bank = item.value("max_bank_deg", 0.0);
        link.line_of_sight = item.value("line_of_sight", false);
        links_.push_back(std::move(link));
    }
}

std::vector<std::string> UavDataLink::Links() const {
    std::vector<std::string> names;
    for (const Link& link : links_) names.push_back(link.name);
    return names;
}

UavDataLink::Link& UavDataLink::FindLink(const std::string& name) {
    for (Link& link : links_)
        if (link.name == name) return link;
    throw std::out_of_range("'" + name + "' adlı bağ yok");
}
UavDataLink::Station& UavDataLink::Find(const std::string& name) {
    for (Station& station : stations_)
        if (station.name == name) return station;
    throw std::out_of_range("'" + name + "' adlı istasyon yok");
}

void UavDataLink::SetCut(const std::string& link, bool cut) { FindLink(link).cut = cut; }
void UavDataLink::SetLatency(const std::string& link, double seconds) { FindLink(link).latency = std::max(seconds, 0.0); }
void UavDataLink::SetLoss(const std::string& link, double fraction) { FindLink(link).loss = std::clamp(fraction, 0.0, 1.0); }

// Aynı tohum aynı diziyi verir (splitmix64).
bool UavDataLink::Lost(const Link& link) {
    random_ += 0x9E3779B97F4A7C15ull;
    std::uint64_t z = random_;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return static_cast<double>((z ^ (z >> 31)) >> 11) * 0x1.0p-53 < link.loss;
}

std::int64_t UavDataLink::Delay(const Link& link) const { return std::llround(link.latency / World::kStep); }

bool UavDataLink::IsUp(const Station& station) const {
    const Link& link = links_[station.link];
    if (link.cut) return false;
    const Entity& vehicle = world_.Get(vehicle_);
    if (!link.needs.empty() && vehicle.Supply(link.needs) <= 0) return false;
    const State& state = vehicle.GetState();
    if (link.max_bank > 0 && std::abs(state.RollDeg()) > link.max_bank) return false;
    const Vec3 path = state.position - station.position;
    if (link.range > 0 && Norm(path) > link.range) return false;
    if (link.line_of_sight && world_.GetEnvironment().terrain) {
        for (int i = 1; i < 16; ++i) {
            const Vec3 point = station.position + path * (i / 16.0);
            if (point.z < world_.GetEnvironment().terrain->Sample(point.x, point.y).height) return false;
        }
    }
    return true;
}

std::uint64_t UavDataLink::Send(const std::string& name, ControlCommand command, bool release) {
    tickets_.push_back({});
    const std::uint64_t ticket = tickets_.size();
    const Station& station = Find(name);
    const Link& link = links_[station.link];
    if (IsUp(station) && !Lost(link)) up_.push_back({world_.StepCount() + Delay(link), name, ticket, std::move(command), release});
    return ticket;
}

void UavDataLink::Deliver(const Upward& message) {
    const Station& station = Find(message.station);
    if (!IsUp(station)) return;
    if (message.station == flight_owner_) last_heard_ = world_.StepCount();
    if (message.ticket == 0) return;

    Entity& vehicle = world_.Get(vehicle_);
    const bool payload = message.release || message.command.name.find('.') != std::string::npos;
    CommandResult result;
    if (message.station != (payload ? payload_owner_ : flight_owner_))
        result = CommandResult::Reject(payload ? "yük kumandası bu istasyonda değil" : "uçuş kumandası bu istasyonda değil");
    else if (message.command.name == "link")
        result = CommandResult::Reject("bağın durumunu araç kendisi belirler");
    else if (message.release)
        result = ReleaseStore(vehicle, message.command.name.substr(0, message.command.name.rfind('.')));
    else
        result = vehicle.Send(message.command);

    const Link& link = links_[station.link];
    if (Lost(link)) return;
    down_.push_back({world_.StepCount() + Delay(link), message.station, message.ticket,
                     {result ? TicketState::Accepted : TicketState::Rejected, result.reason}, nullptr});
}

void UavDataLink::Step() {
    const std::int64_t now = world_.StepCount();
    const bool sample = now % kTelemetryEvery == 0;
    if (sample) {
        std::shared_ptr<const StatePacket> packet;
        for (Station& station : stations_) {
            station.up = IsUp(station);
            const Link& link = links_[station.link];
            const bool arrives = station.up && !Lost(link);
            station.quality += ((arrives ? 1.0 : 0.0) - station.quality) * (kTelemetryEvery * World::kStep / kQualityTime);
            if (arrives) {
                if (!packet) {
                    auto taken = std::make_shared<StatePacket>(world_.Get(vehicle_).Packet());
                    taken->step = now;
                    packet = std::move(taken);
                }
                down_.push_back({now + Delay(link), station.name, 0, {}, packet});
            }
            if (station.up && !Lost(link)) up_.push_back({now + Delay(link), station.name, 0, {}, false});
        }
    }
    // Gecikme değişebildiği için kuyruk sıralı olmayabilir; vakti gelenler gönderiliş sırasıyla işlenir.
    for (std::size_t i = 0; i < up_.size();) {
        if (up_[i].due > now) { ++i; continue; }
        const Upward message = std::move(up_[i]);
        up_.erase(up_.begin() + static_cast<std::ptrdiff_t>(i));
        Deliver(message);
    }
    for (std::size_t i = 0; i < down_.size();) {
        if (down_[i].due > now) { ++i; continue; }
        Downward message = std::move(down_[i]);
        down_.erase(down_.begin() + static_cast<std::ptrdiff_t>(i));
        if (message.ticket != 0) {
            tickets_[message.ticket - 1] = std::move(message.result);
            continue;
        }
        Station& station = Find(message.station);
        if (!station.telemetry || station.telemetry->step < message.packet->step) station.telemetry = std::move(message.packet);
    }

    const bool linked = static_cast<double>(now - last_heard_) * World::kStep < kLinkTimeout;
    if (linked != aircraft_linked_) {
        aircraft_linked_ = linked;
        world_.Get(vehicle_).Send({"link", linked ? 1.0 : 0.0, ""});
    }
}

// İstasyon -------------------------------------------------------------------------------------------------------------------

OperatorStation::OperatorStation(UavDataLink& link, const std::string& station, const Vec3& position) : link_(link), station_(station) {
    for (const auto& other : link.stations_)
        if (other.name == station) throw std::invalid_argument("'" + station + "' istasyonu zaten var");
    UavDataLink::Station added;
    added.name = station;
    added.position = position;
    link.stations_.push_back(std::move(added));
}

bool OperatorStation::TakeFlight() {
    if (link_.flight_owner_.empty()) {
        link_.flight_owner_ = station_;
        link_.last_heard_ = link_.world_.StepCount();
    }
    return link_.flight_owner_ == station_;
}
bool OperatorStation::TakePayload() {
    if (link_.payload_owner_.empty()) link_.payload_owner_ = station_;
    return link_.payload_owner_ == station_;
}
bool OperatorStation::HandOverFlight(const std::string& station) {
    if (link_.flight_owner_ != station_) return false;
    link_.flight_owner_ = link_.Find(station).name;
    link_.last_heard_ = link_.world_.StepCount();
    return true;
}
bool OperatorStation::HandOverPayload(const std::string& station) {
    if (link_.payload_owner_ != station_) return false;
    link_.payload_owner_ = link_.Find(station).name;
    return true;
}

std::uint64_t UavOperatorApi::UploadRoute(const std::vector<RoutePoint>& route) {
    Json list = Json::array();
    for (const RoutePoint& p : route) list.push_back({{"at", {p.x, p.y}}, {"altitude", p.altitude}, {"airspeed", p.airspeed}});
    return Send({"route", 0, list.dump()});
}
std::uint64_t UavOperatorApi::Loiter(const LoiterInfo& loiter) { return Send({"loiter", 0, LoiterJson(loiter).dump()}); }
std::uint64_t UavOperatorApi::AutoTakeoff(const RunwayInfo& runway) { return Send({"auto_takeoff", 0, RunwayJson(runway).dump()}); }
std::uint64_t UavOperatorApi::AutoLand(const RunwayInfo& runway) { return Send({"auto_land", 0, RunwayJson(runway).dump()}); }
std::uint64_t UavOperatorApi::TaxiTo(double x, double y) { return Send({"taxi_to", 0, Json{x, y}.dump()}); }

std::uint64_t UavOperatorApi::SetLostLinkPlan(const LostLinkPlan& plan) {
    Json json = {{"wait_s", plan.wait}, {"altitude", plan.altitude}, {"loiter", LoiterJson(plan.loiter)}, {"hold_s", plan.hold}};
    if (plan.runway) json["runway"] = RunwayJson(*plan.runway);
    return Send({"lost_link_plan", 0, json.dump()});
}

void UavOperatorApi::SetStick(double pitch, double roll, double yaw) {
    Send({"pitch", pitch, ""});
    Send({"roll", roll, ""});
    Send({"yaw", yaw, ""});
}
void UavOperatorApi::SetBrake(double value) {
    Send({"brake_left", value, ""});
    Send({"brake_right", value, ""});
}

void OperatorStation::SelectLink(const std::string& link) {
    const auto& links = link_.links_;
    link_.FindLink(link);
    link_.Find(station_).link = static_cast<std::size_t>(std::find_if(links.begin(), links.end(), [&](const auto& l) { return l.name == link; }) - links.begin());
}

void UavOperatorApi::EmergencyJettison() {
    const Entity& vehicle = Vehicle();
    for (const MountPoint& mount : vehicle.Mounts()) {
        const Subsystem* item = vehicle.Find(mount.name);
        if (item && item->Releasable()) ReleaseStore(mount.name);
    }
}

double OperatorStation::TelemetryAge() const {
    const auto telemetry = Telemetry();
    if (!telemetry) return std::numeric_limits<double>::infinity();
    return static_cast<double>(link_.world_.StepCount() - telemetry->step) * World::kStep;
}

}  // namespace simcore
