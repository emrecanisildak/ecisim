// İnsansız aracın veri bağı ve operatör istasyonları (Design.md 10.4, 10.6). Uçuş modeline dokunmaz:
// komutu ve telemetriyi geciktirir, eksiltir veya keser. Bağlar türün `data_links` listesinden gelir.
#pragma once

#include <cstdint>
#include <deque>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "simcore/world.h"

namespace simcore {

enum class TicketState { Sent, Accepted, Rejected };  // iletildi, kabul edildi, reddedildi
const char* ToString(TicketState state);

// Yolda kaybolan komut "iletildi" durumunda kalır.
struct Ticket {
    TicketState state = TicketState::Sent;
    std::string reason;
};

class UavDataLink {
public:
    // Aracın data_links listesi yoksa std::invalid_argument. Aynı seed aynı kayıpları verir.
    UavDataLink(World& world, EntityId vehicle, std::uint64_t seed = 1);

    void Step();  // World::Step'ten sonra, her adımda bir kez

    // Eğitmen: bağı keser, gecikmesini veya kaybını değiştirir. Bağ yoksa std::out_of_range.
    void SetCut(const std::string& link, bool cut);
    void SetLatency(const std::string& link, double seconds);
    void SetLoss(const std::string& link, double fraction);

    std::vector<std::string> Links() const;
    const std::string& FlightOwner() const { return flight_owner_; }    // uçuş kumandasındaki istasyon, yoksa boş
    const std::string& PayloadOwner() const { return payload_owner_; }

private:
    friend class OperatorStation;
    struct Link {
        std::string name, needs;  // needs: araçta çalışması gereken kaynak, örneğin satcom
        double latency = 0, loss = 0, range = 0, max_bank = 0;
        bool line_of_sight = false, cut = false;
    };
    struct Station {
        std::string name;
        Vec3 position;
        std::size_t link = 0;
        bool up = false;
        double quality = 1;  // son birkaç saniyede ulaşan telemetrinin oranı
        std::shared_ptr<const StatePacket> telemetry;
    };
    struct Upward {
        std::int64_t due = 0;
        std::string station;
        std::uint64_t ticket = 0;  // 0: kalp atışı
        ControlCommand command;
        bool release = false;
    };
    struct Downward {
        std::int64_t due = 0;
        std::string station;
        std::uint64_t ticket = 0;  // 0: telemetri
        Ticket result;
        std::shared_ptr<const StatePacket> packet;
    };

    Station& Find(const std::string& name);
    Link& FindLink(const std::string& name);
    bool IsUp(const Station& station) const;
    bool Lost(const Link& link);
    std::int64_t Delay(const Link& link) const;
    std::uint64_t Send(const std::string& station, ControlCommand command, bool release);
    void Deliver(const Upward& message);

    World& world_;
    EntityId vehicle_;
    std::vector<Link> links_;
    std::vector<Station> stations_;
    std::deque<Upward> up_;
    std::deque<Downward> down_;
    std::vector<Ticket> tickets_;
    std::string flight_owner_, payload_owner_;
    std::uint64_t random_;
    std::int64_t last_heard_ = 0;
    bool aircraft_linked_ = true;
};

struct RoutePoint {
    double x = 0, y = 0;           // m, dünya
    double altitude = 0;           // m, deniz seviyesinden
    double airspeed = 0;           // m/s, gösterge
};

struct RunwayInfo {
    double x = 0, y = 0;           // eşik, m
    double heading = 0;            // derece
    double length = 0, width = 0;  // m
    double elevation = 0;          // m
};

struct LoiterInfo {
    double x = 0, y = 0, radius = 0;  // m
    bool clockwise = true;
    double seconds = 0;               // 0: süresiz
};

struct LostLinkPlan {
    double wait = 10;      // s; bu kadar kopuk kalınca plana geçilir
    double altitude = 0;   // m
    LoiterInfo loiter;
    double hold = 0;       // s; bekleme noktasında bağın beklenmesi
    std::optional<RunwayInfo> runway;  // yoksa bekleme sürer
};

// Bir yer istasyonu veya kumanda. Komutlar bilet numarası döndürür; sonucu Result ile sorulur.
class OperatorStation {
public:
    OperatorStation(UavDataLink& link, const std::string& station, const Vec3& position);

    // Kumanda her an tek istasyondadır; boşsa alınır, doluysa sahibi devreder.
    bool TakeFlight();
    bool TakePayload();
    bool HandOverFlight(const std::string& station);
    bool HandOverPayload(const std::string& station);

    std::uint64_t Send(const ControlCommand& command) { return link_.Send(station_, command, false); }
    Ticket Result(std::uint64_t ticket) const { return link_.tickets_.at(ticket - 1); }

    void MoveTo(const Vec3& position) { link_.Find(station_).position = position; }  // elde taşınan kumanda
    const Vec3& Position() const { return link_.Find(station_).position; }
    void SelectLink(const std::string& link);  // istasyonun kullandığı bağ
    std::uint64_t SetSubsystemPower(const std::string& mount, bool on) { return Send({mount + ".power", on ? 1.0 : 0.0, ""}); }
    std::uint64_t ReleaseStore(const std::string& mount) { return link_.Send(station_, {mount + ".release", 1, ""}, true); }

    // Operatörün gördüğü son paket; hiç gelmediyse nullptr. Paket üretildiği adımın numarasını taşır.
    std::shared_ptr<const StatePacket> Telemetry() const { return link_.Find(station_).telemetry; }
    double TelemetryAge() const;  // s; hiç gelmediyse sonsuz
    double LinkQuality() const { return link_.Find(station_).quality; }

protected:
    const Entity& Vehicle() const { return link_.world_.Get(link_.vehicle_); }

private:
    UavDataLink& link_;
    std::string station_;
};

// Sabit kanatlı insansız aracın operatörü.
class UavOperatorApi : public OperatorStation {
public:
    using OperatorStation::OperatorStation;

    std::uint64_t SetFlightMode(const std::string& mode) { return Send({"flight_mode", 0, mode}); }  // rota, tutma, el
    std::uint64_t SetHeading(double deg) { return Send({"heading_target", deg, ""}); }
    std::uint64_t SetBank(double deg) { return Send({"bank_target", deg, ""}); }
    std::uint64_t SetAltitude(double m) { return Send({"altitude_target", m, ""}); }
    std::uint64_t SetClimbRate(double mps) { return Send({"climb_target", mps, ""}); }
    std::uint64_t SetAirspeed(double mps) { return Send({"airspeed_target", mps, ""}); }
    std::uint64_t UploadRoute(const std::vector<RoutePoint>& route);
    std::uint64_t GoToWaypoint(int index) { return Send({"waypoint", static_cast<double>(index), ""}); }  // 0'dan başlar
    std::uint64_t Loiter(const LoiterInfo& loiter);
    std::uint64_t AutoTakeoff(const RunwayInfo& runway);
    std::uint64_t AutoLand(const RunwayInfo& runway);
    std::uint64_t GoAround() { return Send({"go_around", 1, ""}); }
    void SetStick(double pitch, double roll, double yaw);  // yalnızca el kipinde etkili
    std::uint64_t SetThrottle(double value) { return Send({"throttle", value, ""}); }
    std::uint64_t StartEngine() { return Send({"engine", 1, ""}); }
    std::uint64_t CutoffEngine(bool confirmed = false) { return Send({"engine", 0, confirmed ? "onay" : ""}); }
    void SetBrake(double value);
    std::uint64_t TaxiTo(double x, double y);
    std::uint64_t SetGear(bool down) { return Send({"gear", down ? 1.0 : 0.0, ""}); }
    std::uint64_t SetLostLinkPlan(const LostLinkPlan& plan);
    void EmergencyJettison();
};

}  // namespace simcore
