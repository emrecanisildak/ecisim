#include "simcore/mover.h"

#include <algorithm>
#include <cmath>
#include <map>
#include <mutex>
#include <optional>
#include <stdexcept>

#include "simcore/driver_api.h"
#include "simcore/helicopter_pilot.h"
#include "simcore/person_api.h"
#include "simcore/pilot_api.h"

namespace simcore {
namespace {

double Turn(double deg) { return std::remainder(deg, 360.0); }
double Clamp(double v, double limit) { return std::clamp(v, -limit, limit); }
double Flat(const Vec3& v) { return std::hypot(v.x, v.y); }
double CourseTo(const Vec3& from, const Vec3& to) { return RadToDeg(std::atan2(from.y - to.y, to.x - from.x)); }

// --- Sabit kanat ---

struct WingData {
    double slowest = 0;  // m/s; bunun altında uçak yüksekliğini koruyamaz
};

// Uçağın düz uçabildiği en düşük hız veride yazmaz: uçak artan hızlarda havaya konur, dengede ve burun açısı payı
// kalan ilk hız alınır. Tür başına bir kez ölçülür.
WingData Measure(const std::shared_ptr<const EntityLibrary>& library, const Definition& type) {
    static std::mutex mutex;
    static std::map<std::pair<const EntityLibrary*, std::string>, WingData> known;
    std::lock_guard lock(mutex);
    const auto key = std::pair(library.get(), type.Id());
    if (const auto it = known.find(key); it != known.end()) return it->second;
    World world(library);
    WingData out;
    for (double speed = 14; speed < 200 && out.slowest == 0; speed *= 1.06) {
        const EntityId id = world.Spawn(type.Id(), "", {{0, 0, 1000}, 0, speed, true});
        const StatePacket packet = world.Get(id).Packet();
        const double alpha = packet.Value("alpha");
        if (packet.Value("trimmed") != 0 && alpha < 10 && alpha > -10) out.slowest = speed;
        world.Remove(id);
    }
    if (out.slowest == 0) throw std::runtime_error("'" + type.Id() + "' 200 m/s'nin altında düz uçuşta dengelenemiyor");
    return known[key] = out;
}

// Yalnızca lövye, gaz ve pedalla uçan pilot. Kazançlar uçak adı içermez.
class PilotedWing : public WingMover {
public:
    PilotedWing(World& world, EntityId id) : WingMover(world, id), pilot_(world.Get(id)) {
        const double slowest = Measure(world.Library(), Self().GetDefinition()).slowest;
        const bool fighter = Self().GetDefinition().Has("control_law.g_command");
        reach_.slowest = slowest;
        reach_.cruise = 1.6 * slowest;
        reach_.fastest = 2.3 * slowest;
        reach_.climb = 0.08 * reach_.cruise;
        reach_.clearance = 150;
        reach_.look = 9;
        reach_.load = fighter ? 5 : 1.8;
        if (fighter) landing_alpha_ = 10;
        reach_.flies = true;
        final_ = 110 * slowest;
        const State& s = Self().GetState();
        if (!s.on_ground) throttle_ = Self().Packet().Value("trim_throttle");
    }

    void Move(const Wish& wish, double dt) override {
        const State& s = Self().GetState();
        const double speed = Norm(s.velocity - world_.Around(id_).wind);
        // Dönüş, yön hatasını birkaç saniyede kapatacak yatışla yapılır.
        const double error = Turn(wish.course - Course());
        const double usual = 30, hard = RadToDeg(std::acos(1 / std::max(wish.load, 1.01)));
        const double seconds = wish.load > 0 ? 2 : 5;
        const double bank = Clamp(RadToDeg(std::atan(speed * DegToRad(error) / seconds / kGravity)), wish.load > 0 ? std::max(hard, usual) : usual);
        const double rate = std::max(0.0, std::min(reach_.climb, 1.2 * (speed - reach_.slowest)));
        const double down = wish.load > 0 ? 3 * reach_.climb : 1.3 * reach_.climb;
        Fly(bank, std::clamp(0.2 * (wish.altitude - s.position.z), -down, rate), std::max(wish.speed, 1.08 * reach_.slowest), dt);
    }
    void Hold(const Vec3&, double, double) override {}

    bool TakeOff(double height, double dt) override {
        const State& s = Self().GetState();
        return TakeOffFrom({s.position, s.HeadingDeg(), 0, 0}, height, dt);
    }

    bool TakeOffFrom(const Runway& runway, double height, double dt) override {
        const StatePacket now = Self().Packet();
        const State& s = now.state;
        if (!rolling_ && !lifted_) {
            rolling_ = true;
            pilot_.SetParkingBrake(false);
            pilot_.SetBrakes(0, 0);
            pilot_.SetFlaps(0.33);
        }
        if (!s.on_ground && now.Value("radar_altitude") > 15) lifted_ = true;
        if (!lifted_) {
            pilot_.SetThrottle(1);
            const bool rotate = now.Value("airspeed") > 1.02 * reach_.slowest;
            const double low = 10 - now.Value("pitch");
            // Yerde lövye kuyruğa bağlıdır, burnu kaldırmak için çok çekilir; havada az çekilir.
            const double pitch = !rotate ? 0 : s.on_ground ? std::clamp(low * 0.08, -0.2, 0.9) : std::clamp(low * 0.01, -0.05, 0.05);
            pilot_.SetStick(pitch, Clamp(-now.Value("roll") * 0.02, 0.3), s.on_ground ? Steer(now, runway, false) : 0);
            throttle_ = 0.8;
            return false;
        }
        pilot_.SetGear(false);
        if (now.Value("radar_altitude") > 120) pilot_.SetFlaps(0);
        Wish wish;
        wish.course = runway.heading;
        wish.speed = 1.35 * reach_.slowest;
        wish.altitude = runway.threshold.z + height;
        Move(wish, dt);
        return s.position.z > runway.threshold.z + height - 15;
    }

    bool LandOn(const Runway& runway, double dt) override {
        const StatePacket now = Self().Packet();
        const State& s = now.state;
        if (!landing_) {
            landing_ = true;
            approach_ = 1.15 * reach_.slowest;
            pilot_.SetGear(true);
            pilot_.SetFlaps(1);
        }
        const auto [along, across] = Offsets(runway, s.position);
        const double height = now.Value("radar_altitude");
        // Yaklaşma hızı flaba ve ağırlığa göre değişir: burun açısı iniş değerine gelene kadar yavaşlar. Hedef, uçağın o anki hızının
        // çok altına inmez; yoksa hızlı gelen uçak durma sınırına kadar yavaşlayıp bir daha alçalamaz.
        if (height > 40) {
            const double next = approach_ + 0.3 * std::clamp(now.Value("alpha") - landing_alpha_, -4.0, 4.0) * dt;
            approach_ = std::clamp(std::max(next, now.Value("airspeed") - 20), 0.6 * reach_.slowest, 1.25 * reach_.slowest);
        }
        const double approach = approach_;
        if (!s.on_ground) {
            // Doğrultuya yakınsar: sapma ne kadarsa o kadar keser, en çok 30°.
            if (std::abs(across) < 40) drift_ = Clamp(drift_ + 0.01 * across * dt, 5);  // yan rüzgâr ve pervane torku
            const double course = runway.heading - Clamp(RadToDeg(std::atan(across / (7 * approach))), 30) - drift_;
            const double wanted = runway.threshold.z + std::max(0.0, -(along - 250)) * std::tan(DegToRad(3));
            const double slope = -approach * std::sin(DegToRad(3));
            const double climb = height < 40 ? std::max(slope, -0.6 - 0.22 * height)
                                             : std::clamp(slope + 0.15 * (wanted - s.position.z), 2 * slope, 1.0);
            const double error = Turn(course - Course());
            Fly(Clamp(RadToDeg(std::atan(approach * DegToRad(error) / 4.5 / kGravity)), height < 60 ? 10 : 25), climb, height < 8 ? 0.93 * approach : approach, dt);
            if (touched_) pilot_.SetThrottle(0);  // sekerse yeniden oturtur
            return false;
        }
        touched_ = true;
        pilot_.SetFlaps(0);  // ağırlık tekerleklere geçer
        pilot_.SetThrottle(0);
        pilot_.SetSpeedbrake(true);
        const double brake = now.Value("pitch") < 1.5 ? 0.6 : 0;
        pilot_.SetBrakes(brake, brake);
        pilot_.SetStick(std::clamp(-0.06 * now.Value("pitch"), -0.4, 0.1), Clamp(-now.Value("roll") * 0.02, 0.3), Steer(now, runway, true));
        return Norm(s.velocity) < 0.5;
    }

private:
    // (pist boyunca, sağa) m
    static std::pair<double, double> Offsets(const Runway& runway, const Vec3& at) {
        const double h = DegToRad(runway.heading), dx = at.x - runway.threshold.x, dy = at.y - runway.threshold.y;
        return {dx * std::cos(h) - dy * std::sin(h), -dx * std::sin(h) - dy * std::cos(h)};
    }
    double Steer(const StatePacket& now, const Runway& runway, bool gentle) const {
        const double across = Offsets(runway, now.state.position).second;
        const double off = Turn(runway.heading - Clamp(1.0 * across, 5) - now.Value("heading"));
        return Clamp(off * (gentle ? 0.15 : 0.2), 1);
    }

    void Fly(double bank, double climb, double speed, double dt) {
        const StatePacket now = Self().Packet();
        const double tilt = bank - now.Value("roll");
        // Lövyenin verdiği yatış hızı hava hızıyla azalır; yavaş uçarken daha çok basılır.
        const double grip = std::clamp(reach_.cruise / std::max(now.Value("airspeed"), 1.0), 1.0, 2.5);
        const double roll = Clamp((tilt - 1.0 * now.Value("roll_rate")) * 0.02 * grip, 0.6);  // 1 s sonraki yatışa bakar
        const double miss = climb - now.Value("vertical_speed");
        // Yük, yatışın gerektirdiğinin çevresinde tutulur; dik yatışta tırmanış hatası yatışla küçülür.
        const double wanted = 1 / std::max(0.17, std::cos(DegToRad(std::min(std::abs(now.Value("roll")), 82.0))));
        if (std::abs(miss) < 6 || miss * lift_ < 0) lift_ = std::clamp(lift_ + 0.006 * miss * dt, -0.25, 0.35);
        const double pitch = std::clamp(lift_ + miss * 0.03 - (now.Value("load_factor") - wanted) * 0.02 + 0.035 * (wanted - 1), -0.3, 0.75);
        const double error = speed - now.Value("airspeed");
        if (std::abs(error) < 10) throttle_ = std::clamp(throttle_ + error * 0.004 * dt, 0.0, 1.0);
        pilot_.SetThrottle(std::clamp(throttle_ + 0.05 * error, 0.0, 1.0));
        pilot_.SetStick(pitch, roll, 0);
    }

    PilotApi pilot_;
    double throttle_ = 0.1, lift_ = 0, drift_ = 0, approach_ = 0;  // approach_: m/s, drift_: °
    double landing_alpha_ = 4;  // °
    bool rolling_ = false, lifted_ = false, landing_ = false, touched_ = false;
};

// Uçuş bilgisayarı olan insansız uçak: istekleri onun hedeflerine yazılır.
class ComputedWing : public WingMover {
public:
    ComputedWing(World& world, EntityId id) : WingMover(world, id) {
        const Definition& d = Self().GetDefinition();
        reach_.slowest = d.At("autopilot.airspeed_mps").at(0);
        reach_.fastest = d.At("autopilot.airspeed_mps").at(1);
        reach_.cruise = 0.5 * (reach_.slowest + reach_.fastest);
        reach_.climb = d.Number("autopilot.climb_max_mps");
        reach_.clearance = d.Number("autopilot.safe_height_m") + 20;
        reach_.look = 9;
        reach_.flies = true;
        final_ = 4000;
    }

    void Move(const Wish& wish, double) override {
        const State& s = Self().GetState();
        // Rüzgâr düzeltmesi: hedef burun yönüdür, istenen gidiş yönü.
        const double nose = s.HeadingDeg() + Turn(wish.course - Course());
        const double ground = s.position.z - Above();
        Target("heading_target", std::fmod(nose + 720, 360.0), 0.5);
        Target("altitude_target", std::max(wish.altitude, ground + reach_.clearance), 2);
        Target("airspeed_target", std::clamp(wish.speed, reach_.slowest, reach_.fastest), 0.3);
    }
    void Hold(const Vec3&, double, double) override {}

    bool TakeOff(double height, double dt) override {
        const State& s = Self().GetState();
        return TakeOffFrom({s.position, s.HeadingDeg(), 1500, 60}, height, dt);
    }
    bool TakeOffFrom(const Runway& runway, double height, double) override {
        const State& s = Self().GetState();
        if (!asked_) {
            Self().Send({"parking_brake", 0, ""});
            Accept({"auto_takeoff", 0, Describe(runway)}, "kalkış");
            asked_ = true;
        }
        const double top = std::max(height, reach_.clearance + 20);
        return !s.on_ground && s.position.z > runway.threshold.z + std::min(top, 100.0);
    }
    bool LandOn(const Runway& runway, double) override {
        if (!landing_) {
            Accept({"auto_land", 0, Describe(runway)}, "iniş");
            landing_ = true;
        }
        const State& s = Self().GetState();
        return s.on_ground && Norm(s.velocity) < 0.5;
    }

private:
    static std::string Describe(const Runway& r) {
        return Json{{"threshold", {r.threshold.x, r.threshold.y}}, {"heading", std::fmod(r.heading + 720, 360.0)}, {"length", r.length},
                    {"width", r.width}, {"elevation", r.threshold.z}}.dump();
    }
    void Accept(const ControlCommand& command, const char* what) {
        if (const CommandResult r = Self().Send(command); !r) throw std::runtime_error(std::string(what) + " reddedildi: " + r.reason);
    }
    void Target(const std::string& name, double value, double step) {
        const auto it = sent_.find(name);
        if (it != sent_.end() && std::abs(it->second - value) < step) return;
        if (Self().Send({name, value, ""})) sent_[name] = value;
    }

    std::map<std::string, double> sent_;
    bool asked_ = false, landing_ = false;
};

// --- Helikopter ---

class HelicopterMover : public Mover {
public:
    HelicopterMover(World& world, EntityId id) : Mover(world, id), pilot_(world.Get(id)) {
        const double limit = Self().GetDefinition().Number("limits.speed_m_s");
        reach_.cruise = 0.6 * limit;
        reach_.fastest = 0.8 * limit;
        reach_.climb = 5;
        reach_.clearance = 40;
        reach_.look = 5;
        reach_.flies = reach_.stops = true;
    }

    void Move(const Wish& wish, double dt) override {
        held_ = false;
        const State& s = Self().GetState();
        // Rüzgârda burun gidiş yönünden biraz ayrılır; geri veya yana kayıyorsa ölçü burundur.
        const double drift = Turn(Course() - s.HeadingDeg());
        const double off = Turn(wish.course - s.HeadingDeg() - (std::abs(drift) < 25 && Flat(s.velocity) > 8 ? drift : 0));
        // Yönden çok sapmışken önce yavaşlar, sonra döner.
        const double speed = wish.speed * std::clamp(1.3 - std::abs(off) / 90, 0.35, 1.0);
        pilot_.Guide(speed, 0, std::clamp(0.3 * (wish.altitude - s.position.z), -reach_.climb, reach_.climb), std::abs(off) < 1 ? 0 : Clamp(off / 25, 1));
        pilot_.Update(dt);
    }
    void Hold(const Vec3& point, double course, double dt) override {
        if (!held_ || Norm(point - point_) > 1) {
            held_ = true;
            point_ = point;
            pilot_.HoverAt(point, std::max(3.0, point.z - world_.Around(id_).terrain->Sample(point.x, point.y).height), course);
        }
        pilot_.Update(dt);
    }
    bool TakeOff(double height, double dt) override {
        held_ = false;
        pilot_.Guide(0, 0, 3, 0);
        pilot_.Update(dt);
        return Above() > height;
    }
    bool Land(double dt) override {
        if (!landing_) pilot_.Land();
        landing_ = true;
        pilot_.Update(dt);
        return Self().GetState().on_ground && Norm(Self().GetState().velocity) < 0.3;
    }

private:
    HelicopterPilot pilot_;
    bool held_ = false, landing_ = false;
    Vec3 point_;
};

// --- Çok rotorlu ---

class DroneMover : public Mover {
public:
    DroneMover(World& world, EntityId id) : Mover(world, id) {
        const Definition& d = Self().GetDefinition();
        top_ = d.Number("limits.speed_mps");
        reach_.climb = d.Number("limits.climb_mps");
        yaw_ = d.Number("limits.yaw_deg_s");
        reach_.cruise = 0.6 * top_;
        reach_.fastest = top_;
        reach_.clearance = 12;
        reach_.look = 2;
        reach_.flies = reach_.stops = true;
    }

    void Move(const Wish& wish, double) override {
        const State& s = Self().GetState();
        Sticks(wish.course - s.HeadingDeg(), wish.speed, wish.course - s.HeadingDeg(), wish.altitude);
    }
    void Hold(const Vec3& point, double course, double) override {
        const State& s = Self().GetState();
        const double distance = Flat(point - s.position);
        const double speed = distance < 0.8 ? 0 : std::min(0.5 * distance, reach_.cruise);
        Sticks(CourseTo(s.position, point) - s.HeadingDeg(), speed, course - s.HeadingDeg(), point.z);
    }
    bool TakeOff(double height, double dt) override {
        const State& s = Self().GetState();
        if (ground_ == kUnset) {
            ground_ = s.position.z;
            here_ = s.position;
            Self().Send({"motors", 1, ""});
        }
        Hold({here_.x, here_.y, ground_ + height + 0.5}, s.HeadingDeg(), dt);
        return s.position.z > ground_ + height - 0.5;
    }
    bool Land(double) override {
        if (!landing_) {
            Sticks(0, 0, 0, Self().GetState().position.z);
            Self().Send({"auto_land", 1, ""});
        }
        landing_ = true;
        return Self().GetState().on_ground;
    }

private:
    static constexpr double kUnset = -1e9;

    // toward: gidilecek yön, face: burnun döneceği yön; ikisi de buruna göre, °.
    void Sticks(double toward, double speed, double face, double altitude) {
        const double share = std::clamp(speed / top_, 0.0, 1.0), angle = DegToRad(toward);
        const double lift = altitude - Self().GetState().position.z;
        Self().Send({"stick_forward", share * std::cos(angle), ""});
        Self().Send({"stick_right", share * std::sin(angle), ""});
        Self().Send({"stick_yaw", std::abs(Turn(face)) < 2 ? 0 : Clamp(1.5 * Turn(face) / yaw_, 1), ""});
        Self().Send({"stick_throttle", std::abs(lift) < 0.3 ? 0 : Clamp(0.8 * lift / reach_.climb, 1), ""});
    }

    double top_ = 0, yaw_ = 0, ground_ = kUnset;
    Vec3 here_;
    bool landing_ = false;
};

// --- Kara aracı ---

class GroundMover : public Mover {
public:
    GroundMover(World& world, EntityId id) : Mover(world, id), driver_(world.Get(id)) {
        const Definition& d = Self().GetDefinition();
        tracked_ = d.Has("tracks");
        double steered = 0, fixed = 0, steered_count = 0, fixed_count = 0;
        for (const Json& axle : d.At("axles")) {
            const double angle = axle.at("steer_max_deg"), x = axle.at("x_m");
            (angle != 0 ? steered : fixed) += x;
            reach_.tail = std::max(reach_.tail, -x);
            reach_.nose = std::max(reach_.nose, x);
            (angle != 0 ? steered_count : fixed_count) += 1;
            most_ = std::max(most_, DegToRad(angle));
            reach_.half_width = std::max(reach_.half_width, axle.at("half_track_m").get<double>() + 0.4);
        }
        if (d.Has("trailer")) reach_.half_width += 1.0;
        if (steered_count > 0 && fixed_count > 0) base_ = std::abs(steered / steered_count - fixed / fixed_count);
        reach_.turn_rate = tracked_ ? 0.22 : 1;
        reach_.turn = tracked_ ? 6 : 1.4 * base_ / std::tan(most_);
        reach_.cruise = tracked_ ? 9 : 16;
        reach_.fastest = tracked_ ? 14 : 28;
        reach_.look = 1.1;
        reach_.stops = reach_.roads = true;
    }

    void Move(const Wish& wish, double dt) override {
        if (stopped_) {
            driver_.SetParkingBrake(false);
            driver_.SetGear("D");
            stopped_ = false;
        }
        if (wish.reverse) return Back(wish);
        const State& s = Self().GetState();
        if (backing_) {
            driver_.SetDrive(0, 0, 0.6);
            if (Norm(s.velocity) > 0.3) return;
            driver_.SetGear("D");
            backing_ = false;
        }
        const double off = Turn(wish.course - s.HeadingDeg());
        const double curve = 2 * std::sin(DegToRad(Clamp(off, 90))) / std::max(wish.within, 2.0);  // 1/m, sağa artı
        const double steer = tracked_ ? Clamp(off / 20, 1) : Clamp(std::atan(curve * base_) / most_, 1);
        const double turning = std::sqrt(2.5 / std::max(std::abs(curve), 1e-4));
        const double error = std::min(wish.speed, std::max(turning, 2.5)) - Norm(s.velocity);
        push_ = std::clamp(push_ + 0.05 * Clamp(error, 3) * dt, 0.0, 0.7);
        driver_.SetDrive(steer, std::clamp(push_ + 0.25 * error, 0.0, 1.0), error < -0.8 ? std::clamp(-0.12 * error, 0.0, 0.7) : 0);
    }
    void Hold(const Vec3&, double, double) override {
        push_ = 0;
        const bool still = Norm(Self().GetState().velocity) < 0.2;
        driver_.SetDrive(0, 0, 0.4);
        if (still && !stopped_) {
            stopped_ = true;
            driver_.SetParkingBrake(true);
        }
    }

private:
    void Back(const Wish& wish) {
        const State& s = Self().GetState();
        const double speed = Norm(s.velocity), off = Turn(wish.course + 180 - s.HeadingDeg());
        if (!backing_ && speed > 0.1) {  // R tam durmadan kabul edilmez
            driver_.SetDrive(0, 0, 0.6);
            return;
        }
        driver_.SetGear("R");
        backing_ = true;
        push_ = 0;
        const double curve = 2 * std::sin(DegToRad(Clamp(off, 90))) / std::max(wish.within, 2.0);
        driver_.SetDrive(tracked_ ? Clamp(off / 20, 1) : -Clamp(std::atan(curve * base_) / most_, 1), speed < wish.speed ? 0.35 : 0, 0);
    }

    DriverApi driver_;
    double base_ = 3, most_ = 0.6, push_ = 0;
    bool tracked_ = false, stopped_ = false, backing_ = false;
};

// --- Kişi ---

class PersonMover : public Mover {
public:
    PersonMover(World& world, EntityId id) : Mover(world, id), person_(world, id) {
        reach_.cruise = 1.4;
        reach_.fastest = 5;
        reach_.look = 1.2;
        reach_.stops = true;
    }

    void Move(const Wish& wish, double) override {
        const double off = Turn(wish.course - Self().GetState().HeadingDeg());
        const char* gait = wish.speed < 1.6 ? "yuruyus" : wish.speed < 2.3 ? "kol" : wish.speed < 4.2 ? "kosu" : "surat";
        if (gait_ != gait && person_.SetGait(gait)) gait_ = gait;
        person_.Turn(std::abs(off) < 2 ? 0 : Clamp(off / 30, 1));
        person_.Move(wish.speed > 0.2 && std::abs(off) < 60 ? 1 : 0);
    }
    void Hold(const Vec3&, double course, double) override {
        const double off = Turn(course - Self().GetState().HeadingDeg());
        person_.Move(0);
        person_.Turn(std::abs(off) < 3 ? 0 : Clamp(off / 30, 1));
    }

private:
    PersonApi person_;
    std::string gait_;
};

}  // namespace

double Reach::TurnRadius(double speed) const {
    return flies && !stops ? speed * speed / (kGravity * std::tan(DegToRad(28))) : 0;
}

bool Mover::TakeOff(double, double) { return true; }
bool Mover::Land(double) { return true; }

double Mover::Above() const {
    const Vec3& p = Self().GetState().position;
    return p.z - world_.Around(id_).terrain->Sample(p.x, p.y).height;
}

double Mover::Course() const {
    const State& s = Self().GetState();
    return Flat(s.velocity) > 1 ? RadToDeg(std::atan2(-s.velocity.y, s.velocity.x)) : s.HeadingDeg();
}

bool Mover::Has(const std::string& control) const {
    for (const ControlInfo& c : Self().Controls())
        if (c.name == control) return true;
    return false;
}

std::unique_ptr<Mover> Mover::For(World& world, EntityId id) {
    const Definition& type = world.Get(id).GetDefinition();
    const std::string& family = type.Family();
    if (family == "fixed_wing") {
        if (type.Has("autopilot")) return std::make_unique<ComputedWing>(world, id);
        return std::make_unique<PilotedWing>(world, id);
    }
    if (family == "helicopter") return std::make_unique<HelicopterMover>(world, id);
    if (family == "multirotor") return std::make_unique<DroneMover>(world, id);
    if (family == "ground") return std::make_unique<GroundMover>(world, id);
    if (family == "human") return std::make_unique<PersonMover>(world, id);
    throw std::invalid_argument("'" + type.Id() + "' türü görev alamaz: '" + family + "' ailesinin sürücüsü yok");
}

}  // namespace simcore
