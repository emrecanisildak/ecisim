#include "multirotor_controller.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace simcore {
namespace {

constexpr double kDead = 0.03;            // kolun ölü bölgesi
constexpr double kArrive = 1.0;           // m; hedefe varmış sayılan uzaklık
constexpr double kPassWaypoint = 2.0;     // m
constexpr double kSlowSink = 0.5;         // m/s; yere değiş hızı
constexpr double kStopTime = 0.4;         // s; yerde bu kadar durunca iniş bitmiştir

double Turn(double angle) { return std::remainder(angle, 2 * kPi); }
double Stick(double v) { return std::abs(v) < kDead ? 0 : std::clamp(v, -1.0, 1.0); }

}  // namespace

MultirotorController::MultirotorController(const Definition& drone) {
    const auto number = [&](const char* path) { return drone.Number(path); };
    tilt_ = DegToRad(number("limits.tilt_deg"));
    yaw_rate_ = DegToRad(number("limits.yaw_deg_s"));
    climb_ = number("limits.climb_mps");
    descent_ = number("limits.descent_mps");
    speed_ = number("limits.speed_mps");
    brake_ = number("limits.brake_mps2");
    climb_change_ = number("limits.climb_change_mps2");
    speed_change_ = number("limits.speed_change_mps2");
    highest_ = max_altitude_ = number("limits.altitude_m");
    max_radius_ = number("limits.radius_m");
    modes_ = drone.At("modes").get<std::vector<std::string>>();
    for (const std::string& mode : modes_)
        if (mode != "P" && mode != "A" && mode != "F") throw std::runtime_error("modes: '" + mode + "' yok; P, A, F");
    mode_ = modes_.at(0);
    functions_ = drone.At("functions").get<std::vector<std::string>>();
    for (const std::string& f : functions_)
        if (f != "route" && f != "orbit" && f != "follow" && f != "go_to" && f != "heading_reference")
            throw std::runtime_error("functions: '" + f + "' yok; route, orbit, follow, go_to, heading_reference");
    link_wait_ = number("failsafe.link_loss_s");
    return_altitude_default_ = return_altitude_ = number("failsafe.return_altitude_m");
    near_home_ = number("failsafe.land_radius_m");
    return_speed_ = number("failsafe.return_speed_mps");
    low_ = number("failsafe.low_battery");
    critical_ = number("failsafe.critical_battery");
    confirm_ = number("failsafe.confirm_s");
    takeoff_height_ = number("failsafe.takeoff_height_m");
    idle_time_ = number("failsafe.stop_s");
    if (critical_ >= low_) throw std::runtime_error("failsafe: kritik pil eşiği düşük pil eşiğinden küçük olmalı");
    position_gain_ = number("controller.position");
    velocity_gain_ = number("controller.velocity");
    velocity_integral_gain_ = number("controller.velocity_integral");
    climb_gain_ = number("controller.climb");
    climb_integral_gain_ = number("controller.climb_integral");
    tilt_gain_ = number("controller.tilt");
    heading_gain_ = number("controller.heading");
    rate_gain_ = number("controller.rate");
    yaw_rate_gain_ = number("controller.yaw_rate");
    rate_integral_gain_ = number("controller.rate_integral");
    yaw_integral_gain_ = number("controller.yaw_integral");
    rate_max_ = number("controller.rate_max");
}

void MultirotorController::Reset(const DroneSensors& now, bool motors, bool flying) {
    now_ = now;
    phase_ = !motors ? Phase::Off : flying ? Phase::Sticks : Phase::Idle;
    mode_ = modes_.front();
    heading_reference_ = "burun";
    reason_.clear();
    heading_ = held_heading_ = fixed_heading_ = std::atan2(-now.attitude.m[1][0], now.attitude.m[0][0]);
    hold_.reset();
    held_altitude_.reset();
    has_home_ = false;
    max_altitude_ = highest_;
    return_altitude_ = return_altitude_default_;
    route_.clear();
    waypoint_ = 0;
    paused_ = low_seen_ = low_cancelled_ = critical_seen_ = false;
    link_ = true;
    link_lost_ = low_time_ = grounded_ = lowered_ = tipped_ = 0;
    velocity_integral_ = rate_integral_ = {};
    climb_integral_ = climb_wish_ = 0;
    velocity_wish_ = {now.velocity.x, now.velocity.y, 0};
}

void MultirotorController::Settle(const DroneSensors& now) {
    now_ = now;
    heading_ = held_heading_ = fixed_heading_ = std::atan2(-now.attitude.m[1][0], now.attitude.m[0][0]);
    velocity_wish_ = {now.velocity.x, now.velocity.y, 0};
}

// Kumandalar ------------------------------------------------------------------------------------------------------------

bool MultirotorController::HasFunction(const std::string& name) const {
    return std::find(functions_.begin(), functions_.end(), name) != functions_.end();
}

ControlList MultirotorController::Controls() const {
    ControlList list = {{"motors", ControlType::Switch, 0, 1, {}},
                        {"flight_mode", ControlType::Switch, 0, 0, modes_},
                        {"auto_takeoff", ControlType::Switch, 1, 1, {}},
                        {"auto_land", ControlType::Switch, 0, 1, {}},        // 0: iptal
                        {"return_home", ControlType::Switch, 0, 1, {}},      // 0: iptal
                        {"home_point", ControlType::Switch, 0, 0, {}},       // metin [x, y]; boşsa bulunduğu yer
                        {"max_altitude", ControlType::Switch, 0, highest_, {}},   // m, evden yukarı
                        {"max_radius", ControlType::Switch, 0, 0, {}},            // m, 0: sınırsız
                        {"return_altitude", ControlType::Switch, return_altitude_default_, highest_, {}},
                        {"link", ControlType::Switch, 0, 1, {}}};
    if (HasFunction("route")) {
        list.push_back({"route", ControlType::Switch, 0, 0, {}});            // metin
        list.push_back({"route_start", ControlType::Switch, 0, 1, {}});
        list.push_back({"route_pause", ControlType::Switch, 0, 1, {}});
    }
    if (HasFunction("orbit")) list.push_back({"orbit", ControlType::Switch, 0, 0, {}});
    if (HasFunction("follow")) list.push_back({"follow", ControlType::Switch, 0, 0, {}});  // metin [x, y]: izlenen kişinin yeri
    if (HasFunction("go_to")) list.push_back({"go_to", ControlType::Switch, 0, 0, {}});
    if (HasFunction("heading_reference")) list.push_back({"heading_reference", ControlType::Switch, 0, 0, {"burun", "sabit", "ev"}});
    return list;
}

bool MultirotorController::Knows(const std::string& control) const {
    const ControlList list = Controls();
    return std::any_of(list.begin(), list.end(), [&](const ControlInfo& c) { return c.name == control; });
}

CommandResult MultirotorController::Handle(const ControlCommand& command) {
    try {
        return Command(command);
    } catch (const Json::exception&) {
        return CommandResult::Reject(command.name + ": metin beklenen biçimde değil");
    }
}

CommandResult MultirotorController::NeedAir() const {
    if (phase_ == Phase::Off || phase_ == Phase::Idle) return CommandResult::Reject("drone havada değil");
    if (mode_ != "F") return CommandResult::Reject("akıllı uçuş için F kipi gerekir");
    if (!now_.has_position) return CommandResult::Reject("konum sensörü yok");
    return CommandResult::Accept();
}

CommandResult MultirotorController::CheckTarget(double x, double y, double altitude) const {
    if (altitude - home_.z > max_altitude_) return CommandResult::Reject("yükseklik sınırın üstünde");
    if (home_on_ground_ && altitude - home_.z < 0.5) return CommandResult::Reject("yükseklik çok az");
    if (max_radius_ > 0 && std::hypot(x - home_.x, y - home_.y) > max_radius_) return CommandResult::Reject("nokta uzaklık sınırının dışında");
    return CommandResult::Accept();
}

void MultirotorController::ToSticks() {
    phase_ = Phase::Sticks;
    reason_.clear();
    hold_.reset();
    held_altitude_.reset();
    held_heading_ = heading_;
}

CommandResult MultirotorController::Command(const ControlCommand& command) {
    const std::string& name = command.name;
    const bool airborne = phase_ != Phase::Off && phase_ != Phase::Idle;
    const auto text = [&] { return Json::parse(command.text); };
    if (name == "link") {
        link_ = command.value != 0;
        link_lost_ = 0;
        return CommandResult::Accept();
    }
    if (name == "motors") {
        if (command.value != 0) {
            if (phase_ != Phase::Off) return CommandResult::Accept();
            if (!now_.on_ground) return CommandResult::Reject("motorlar yalnızca yerde çalıştırılır");
            if (now_.charge <= critical_) return CommandResult::Reject("pil bitmek üzere");
            phase_ = Phase::Idle;
            return CommandResult::Accept();
        }
        if (airborne && !now_.on_ground && command.text != "onay") return CommandResult::Reject("motorları havada durdurmak için 'onay' metni gerekir");
        phase_ = Phase::Off;
        return CommandResult::Accept();
    }
    if (name == "flight_mode") {
        if (std::find(modes_.begin(), modes_.end(), command.text) == modes_.end()) return CommandResult::Reject("bu dronda '" + command.text + "' kipi yok");
        mode_ = command.text;
        if (Automatic() && !Returning() && phase_ != Phase::Landing) ToSticks();
        return CommandResult::Accept();
    }
    if (name == "auto_takeoff") {
        if (airborne) return CommandResult::Reject("drone zaten havada");
        if (!now_.on_ground) return CommandResult::Reject("kalkış yerden yapılır");
        if (!now_.has_position || !now_.has_altitude) return CommandResult::Reject("otomatik kalkış konum ve yükseklik sensörü ister");
        if (now_.charge <= critical_) return CommandResult::Reject("pil bitmek üzere");
        target_ = {now_.position.x, now_.position.y, now_.position.z + takeoff_height_, 1, heading_};
        phase_ = Phase::Takeoff;
        return CommandResult::Accept();
    }
    if (name == "auto_land") {
        if (command.value == 0) {
            if (phase_ != Phase::Landing) return CommandResult::Reject("otomatik iniş yapılmıyor");
            if (critical_seen_) return CommandResult::Reject("pil kritik: iniş iptal edilemez");
            ToSticks();
            return CommandResult::Accept();
        }
        if (!airborne) return CommandResult::Reject("drone havada değil");
        StartLanding("komut");
        return CommandResult::Accept();
    }
    if (name == "return_home") {
        if (command.value == 0) {
            if (low_seen_ && !low_cancelled_ && !Returning()) low_cancelled_ = true;  // geri sayım iptali
            else if (!Returning()) return CommandResult::Reject("eve dönüş yapılmıyor");
            if (critical_seen_) return CommandResult::Reject("pil kritik: iptal edilemez");
            if (Returning()) {
                low_cancelled_ = low_seen_;
                ToSticks();
            }
            return CommandResult::Accept();
        }
        if (!airborne) return CommandResult::Reject("drone havada değil");
        if (!has_home_) return CommandResult::Reject("ev noktası kayıtlı değil");
        if (!now_.has_position) return CommandResult::Reject("konum sensörü yok");
        StartReturn("komut");
        return CommandResult::Accept();
    }
    if (name == "home_point") {
        if (command.text.empty() && !now_.has_position) return CommandResult::Reject("konum sensörü yok");
        const Json at = command.text.empty() ? Json{now_.position.x, now_.position.y} : text();
        home_ = {at.at(0), at.at(1), has_home_ ? home_.z : now_.position.z};
        has_home_ = true;
        return CommandResult::Accept();
    }
    if (name == "max_altitude" || name == "return_altitude") {
        const bool top = name == "max_altitude";
        if (command.value > (top ? highest_ : max_altitude_) || command.value < (top ? 1 : return_altitude_default_))
            return CommandResult::Reject(name + " sınırın dışında");
        (top ? max_altitude_ : return_altitude_) = command.value;
        return CommandResult::Accept();
    }
    if (name == "max_radius") {
        if (command.value < 0) return CommandResult::Reject("uzaklık eksi olamaz");
        max_radius_ = command.value;
        return CommandResult::Accept();
    }

    // Akıllı uçuş işlevleri: yalnızca F kipinde
    if (name == "heading_reference") {
        if (command.text != "burun" && command.text != "sabit" && command.text != "ev") return CommandResult::Reject("burun, sabit veya ev olmalı");
        if (command.text != "burun")
            if (const CommandResult check = NeedAir(); !check) return check;
        heading_reference_ = command.text;
        fixed_heading_ = heading_;
        return CommandResult::Accept();
    }
    if (name == "route") {
        std::vector<Target> route;
        for (const Json& item : text()) {
            Target t{item.at("at").at(0), item.at("at").at(1), item.at("altitude"), std::min(item.value("speed", speed_), speed_), {}};
            if (item.contains("heading")) t.heading = DegToRad(item.at("heading").get<double>());
            if (t.speed <= 0) return CommandResult::Reject("rota hızı artı olmalı");
            if (const CommandResult check = CheckTarget(t.x, t.y, t.altitude); !check) return check;
            route.push_back(t);
        }
        if (route.empty()) return CommandResult::Reject("rota boş");
        route_ = std::move(route);
        waypoint_ = 0;
        return CommandResult::Accept();
    }
    if (name == "route_pause") {
        if (phase_ != Phase::Route) return CommandResult::Reject("rota uçulmuyor");
        paused_ = command.value != 0;
        hold_.reset();
        return CommandResult::Accept();
    }
    if (const CommandResult check = NeedAir(); !check) return check;
    if (name == "route_start") {
        if (route_.empty()) return CommandResult::Reject("yüklü rota yok");
        waypoint_ = 0;
        paused_ = false;
        phase_ = Phase::Route;
        return CommandResult::Accept();
    }
    if (name == "orbit") {
        const Json json = text();
        const double radius = json.at("radius"), speed = json.at("speed");
        if (radius < 3) return CommandResult::Reject("yarıçap en az 3 m olmalı");
        // Merkezcil ivme eğim sınırının yarısını aşmasın.
        if (speed * speed / radius > 0.5 * kGravity * std::tan(tilt_) || std::abs(speed) > speed_) return CommandResult::Reject("bu yarıçap için hız çok yüksek");
        target_ = {json.at("center").at(0), json.at("center").at(1), json.value("altitude", now_.position.z), std::abs(speed), {}};
        if (const CommandResult check = CheckTarget(target_.x, target_.y, target_.altitude); !check) return check;
        orbit_radius_ = radius;
        orbit_speed_ = speed;  // artı: üstten bakınca saat yönünde
        phase_ = Phase::Orbit;
        return CommandResult::Accept();
    }
    if (name == "follow") {
        const Json at = text();
        const Vec3 person{at.at(0), at.at(1), 0};
        if (phase_ != Phase::Follow) {
            follow_offset_ = Vec3{now_.position.x, now_.position.y, 0} - person;
            target_.altitude = now_.position.z;
            phase_ = Phase::Follow;
        }
        target_.x = person.x + follow_offset_.x;
        target_.y = person.y + follow_offset_.y;
        return CommandResult::Accept();
    }
    if (name == "go_to") {
        const Json json = text();
        const Json at = json.value("at", Json{now_.position.x, now_.position.y});
        Target t{at.at(0), at.at(1), json.value("altitude", now_.position.z), std::min(json.value("speed", speed_), speed_), {}};
        if (json.contains("heading")) t.heading = DegToRad(json.at("heading").get<double>());
        if (const CommandResult check = CheckTarget(t.x, t.y, t.altitude); !check) return check;
        target_ = t;
        phase_ = Phase::GoTo;
        return CommandResult::Accept();
    }
    return CommandResult::Reject("'" + name + "' kumandası yok");
}

// Kendiliğinden başlayan davranışlar ---------------------------------------------------------------------------------------

double MultirotorController::HomeDistance() const { return has_home_ ? std::hypot(now_.position.x - home_.x, now_.position.y - home_.y) : 0; }

double MultirotorController::ReturnTime(const DroneSensors& now) const {
    if (!has_home_ || phase_ == Phase::Off || phase_ == Phase::Idle) return 0;
    const double height = std::max(now.position.z - home_.z, 0.0), distance = std::hypot(now.position.x - home_.x, now.position.y - home_.y);
    const double cruise = distance < near_home_ ? height : std::max(height, return_altitude_);
    return (cruise - height) / climb_ + distance / return_speed_ + cruise / (0.7 * descent_);
}

void MultirotorController::StartReturn(const std::string& reason) {
    reason_ = reason;
    if (HomeDistance() < near_home_) {
        StartLanding(reason);
        return;
    }
    phase_ = Phase::ReturnClimb;
    target_ = {now_.position.x, now_.position.y, std::max(now_.position.z, home_.z + std::min(return_altitude_, max_altitude_)), return_speed_,
               std::atan2(-(home_.y - now_.position.y), home_.x - now_.position.x)};
}

void MultirotorController::StartLanding(const std::string& reason) {
    reason_ = reason;
    phase_ = Phase::Landing;
    target_ = {now_.position.x, now_.position.y, 0, 1, heading_};
}

void MultirotorController::WatchLink(double dt) {
    if (link_ || phase_ == Phase::Off) return;
    link_lost_ += dt;
    if (link_lost_ < link_wait_ || Returning() || phase_ == Phase::Landing) return;
    if (phase_ == Phase::Idle) phase_ = Phase::Off;
    else if (has_home_ && now_.has_position) StartReturn("bağlantı");
    else StartLanding("bağlantı");
}

void MultirotorController::WatchBattery(double dt) {
    if (phase_ == Phase::Off || phase_ == Phase::Idle) return;
    if (now_.charge < critical_ && !critical_seen_) {
        critical_seen_ = true;
        if (phase_ != Phase::Landing) StartLanding("pil kritik");
    }
    if (now_.charge < std::max(low_, now_.return_charge) && !low_seen_) low_seen_ = true;
    if (!low_seen_ || low_cancelled_ || critical_seen_ || Returning() || phase_ == Phase::Landing) return;
    low_time_ += dt;
    if (low_time_ < confirm_ || !has_home_ || !now_.has_position) return;
    low_cancelled_ = true;  // bir kez kendiliğinden döner
    StartReturn("pil düşük");
}

// Döngüler -------------------------------------------------------------------------------------------------------------------

Vec3 MultirotorController::Toward(double x, double y, double speed) const {
    const Vec3 d{x - now_.position.x, y - now_.position.y, 0};
    const double distance = Norm(d);
    if (distance < 1e-6) return {};
    return d * (std::min({speed, position_gain_ * distance, std::sqrt(2 * brake_ * distance)}) / distance);
}

double MultirotorController::ClimbTo(double altitude) const {
    return std::clamp(1.2 * position_gain_ * (altitude - now_.position.z), -descent_, climb_);
}

double MultirotorController::SinkRate(double fastest) const {
    const double left = now_.ground_distance.value_or(std::max(now_.position.z - home_.z - 1, 0.0));
    return -std::clamp(0.5 * left, kSlowSink, fastest);
}

DroneDemand MultirotorController::Step(const DroneSensors& now, const double (&sticks)[4], double dt) {
    now_ = now;
    heading_ = std::atan2(-now.attitude.m[1][0], now.attitude.m[0][0]);
    double right = Stick(sticks[0]), forward = Stick(sticks[1]), turn = Stick(sticks[2]), lift = Stick(sticks[3]);
    if (!link_) right = forward = turn = lift = 0;  // alıcı son kolu sürdürmez

    if (!has_home_ && now.has_position && phase_ != Phase::Off) {
        home_ = now.position;
        home_on_ground_ = now.on_ground;
        has_home_ = true;
    }
    WatchLink(dt);
    WatchBattery(dt);

    // Devrilmiş ve yerdeyse uçamaz: motorlar durur.
    tipped_ = now.on_ground && now.attitude.m[2][2] < 0.5 ? tipped_ + dt : 0;
    if (tipped_ > kStopTime) phase_ = Phase::Off;

    DroneDemand out;
    if (phase_ == Phase::Off) return out;
    out.motors = true;
    if (phase_ == Phase::Idle) {
        held_altitude_.reset();
        hold_.reset();
        held_heading_ = heading_;
        velocity_integral_ = rate_integral_ = velocity_wish_ = {};
        climb_integral_ = climb_wish_ = 0;
        lowered_ = lift < -0.9 ? lowered_ + dt : 0;
        if (lowered_ > idle_time_) phase_ = Phase::Off;
        if (lift <= 0.1) return out;
        phase_ = Phase::Sticks;
    }
    out.flying = true;

    // Konum gerektiren işlev, konum kaybolunca kollara döner; iniş düz inişe dönüşür.
    if (!now.has_position && Automatic() && phase_ != Phase::Landing) {
        if (link_ && !low_seen_) ToSticks();
        else StartLanding("konum yok");
    }
    const bool position = now.has_position && (mode_ != "A" || Automatic());

    // İstenen hız veya eğim
    Vec3 velocity, feed;  // dünya; feed: bilinen ivme
    double climb = 0;
    std::optional<double> face;
    bool level_only = false;
    switch (phase_) {
        case Phase::Sticks: {
            double frame = heading_;
            if (heading_reference_ == "sabit") frame = fixed_heading_;
            if (heading_reference_ == "ev" && HomeDistance() > 2) frame = std::atan2(-(now.position.y - home_.y), now.position.x - home_.x);
            const Vec3 ahead{std::cos(frame), -std::sin(frame), 0}, side{-std::sin(frame), -std::cos(frame), 0};
            Vec3 wish = ahead * forward + side * right;
            if (const double size = Norm(wish); size > 1) wish = wish * (1 / size);
            velocity = wish * (position ? speed_ : tilt_);  // konum yoksa kol eğimdir
            if (position && Norm(wish) == 0) {
                if (!hold_ && Norm({now.velocity.x, now.velocity.y, 0}) < 0.6) hold_ = now.position;
                if (hold_) velocity = Toward(hold_->x, hold_->y, speed_);
            } else {
                hold_.reset();
            }
            climb = lift > 0 ? climb_ * lift : descent_ * lift;
            if (lift == 0 && now.has_altitude) {
                if (!held_altitude_) held_altitude_ = now.position.z + now.velocity.z * 0.3;
                climb = ClimbTo(*held_altitude_);
            } else {
                held_altitude_.reset();
            }
            break;
        }
        case Phase::Takeoff:
            velocity = Toward(target_.x, target_.y, target_.speed);
            climb = std::min(ClimbTo(target_.altitude), 1.0);
            if (now.position.z > target_.altitude - 0.15) ToSticks();
            break;
        case Phase::Landing:
            level_only = !now.has_position;
            if (right != 0 || forward != 0) {  // pilot inilecek yeri seçebilir
                const Vec3 ahead{std::cos(heading_), -std::sin(heading_), 0}, side{-std::sin(heading_), -std::cos(heading_), 0};
                velocity = (ahead * forward + side * right) * (0.3 * speed_);
                target_.x = now.position.x;
                target_.y = now.position.y;
            } else {
                velocity = Toward(target_.x, target_.y, target_.speed);
            }
            climb = lift > 0.1 ? 0 : SinkRate(descent_);
            break;
        case Phase::ReturnClimb:
            velocity = Toward(target_.x, target_.y, speed_);
            climb = ClimbTo(target_.altitude);
            face = target_.heading;
            if (now.position.z > target_.altitude - 1) phase_ = Phase::ReturnFly;
            break;
        case Phase::ReturnFly:
            velocity = Toward(home_.x, home_.y, target_.speed);
            climb = ClimbTo(target_.altitude);
            if (HomeDistance() > 5) face = std::atan2(-(home_.y - now.position.y), home_.x - now.position.x);
            if (HomeDistance() < kArrive) phase_ = Phase::ReturnLand;
            break;
        case Phase::ReturnLand:
            velocity = Toward(home_.x, home_.y, 2);
            climb = SinkRate(descent_);
            break;
        case Phase::Route: {
            const Target& t = route_[waypoint_];
            const bool last = waypoint_ + 1 == route_.size();
            if (paused_) {
                if (!hold_ && Norm({now.velocity.x, now.velocity.y, 0}) < 0.6) hold_ = now.position;
                if (hold_) velocity = Toward(hold_->x, hold_->y, speed_);
                climb = 0;
                break;
            }
            const double distance = std::hypot(t.x - now.position.x, t.y - now.position.y);
            velocity = Toward(t.x, t.y, t.speed);
            climb = ClimbTo(t.altitude);
            // Yatay varışla düşey varış birlikte olsun.
            if (distance > 3) climb = std::clamp((t.altitude - now.position.z) * t.speed / distance * 1.2, -descent_, climb_);
            if (t.heading) face = t.heading;
            else if (distance > 5) face = std::atan2(-(t.y - now.position.y), t.x - now.position.x);
            if (!last && distance < kPassWaypoint && std::abs(t.altitude - now.position.z) < kPassWaypoint) ++waypoint_;
            break;
        }
        case Phase::Orbit: {
            const Vec3 arm{now.position.x - target_.x, now.position.y - target_.y, 0};
            const double r = std::max(Norm(arm), 0.1);
            const Vec3 out_dir = arm * (1 / r), along{out_dir.y, -out_dir.x, 0};  // üstten saat yönü
            velocity = along * (orbit_speed_ * std::min(1.0, orbit_radius_ / r)) + out_dir * std::clamp(position_gain_ * (orbit_radius_ - r), -5.0, 5.0);
            feed = out_dir * (-orbit_speed_ * orbit_speed_ / std::max(r, orbit_radius_));
            climb = ClimbTo(target_.altitude);
            face = std::atan2(arm.y, -arm.x);  // burun merkeze
            break;
        }
        case Phase::Follow:
            velocity = Toward(target_.x, target_.y, speed_);
            climb = ClimbTo(target_.altitude);
            break;
        case Phase::GoTo:
            velocity = Toward(target_.x, target_.y, target_.speed);
            climb = ClimbTo(target_.altitude);
            if (target_.heading) face = target_.heading;
            break;
        default: break;
    }

    // Hız isteği basamak yerine rampa: sert frende eğim sınırı aşılmaz.
    if (position) {
        const Vec3 change = velocity - velocity_wish_;
        const double most = speed_change_ * dt, size = Norm(change);
        velocity_wish_ = size > most ? velocity_wish_ + change * (most / size) : velocity;
        velocity = velocity_wish_;
    } else {
        velocity_wish_ = {now.velocity.x, now.velocity.y, 0};
    }

    // Yükseklik ve uzaklık sınırı
    if (has_home_ && now.has_altitude) climb = std::min(climb, std::max(-descent_, 1.2 * position_gain_ * (home_.z + max_altitude_ - now.position.z)));
    if (position && has_home_ && max_radius_ > 0 && !Returning()) {
        const Vec3 arm{now.position.x - home_.x, now.position.y - home_.y, 0};
        const double r = Norm(arm);
        if (r > 1) {
            const Vec3 dir = arm * (1 / r);
            const double outward = Dot(velocity, dir), allowed = max_radius_ > r ? std::sqrt(2 * brake_ * (max_radius_ - r)) : position_gain_ * (max_radius_ - r);
            if (outward > allowed) velocity += dir * (allowed - outward);
        }
    }

    // Hız -> ivme -> eğim
    Vec3 acceleration;
    if (position) {
        const Vec3 error = velocity - Vec3{now.velocity.x, now.velocity.y, 0};
        acceleration = error * velocity_gain_ + velocity_integral_ + feed;
        const double most = kGravity * std::tan(tilt_), size = Norm(acceleration);
        if (size > most) acceleration = acceleration * (most / size);
        else velocity_integral_ += error * (velocity_integral_gain_ * dt);
    } else {
        velocity_integral_ = {};
        if (!level_only && phase_ == Phase::Sticks) {
            const double angle = Norm(velocity);
            if (angle > 1e-6) acceleration = velocity * (kGravity * std::tan(angle) / angle);
        }
    }
    // Dikey hız isteği basamak yerine rampa: sınır aşılmaz, rotorlar birden boşalmaz.
    climb_wish_ += std::clamp(climb - climb_wish_, -climb_change_ * dt, climb_change_ * dt);
    climb = climb_wish_;
    double lift_acceleration = 0;
    if (now.has_altitude) {
        const double error = climb - now.velocity.z;
        lift_acceleration = std::clamp(climb_gain_ * error + climb_integral_, -0.6 * kGravity, 0.9 * kGravity);
        if (!now.on_ground || error > 0) climb_integral_ = std::clamp(climb_integral_ + climb_integral_gain_ * error * dt, -4.0, 6.0);
    } else {  // barometre yok: gaz kolu doğrudan itkidir
        lift_acceleration = phase_ == Phase::Landing ? -0.03 * kGravity : 0.4 * kGravity * lift;
    }

    const Vec3 wanted{acceleration.x, acceleration.y, kGravity + lift_acceleration};
    const Vec3 up = Normalized({acceleration.x, acceleration.y, kGravity});  // dikey ivme eğimi değiştirmez
    const Mat3 to_body = now.attitude.Transposed();
    const Vec3 up_body = to_body * up;  // gövdede istenen yukarı
    Vec3 axis = Cross({0, 0, 1}, up_body);
    const double sine = Norm(axis), angle = std::atan2(sine, up_body.z);
    axis = sine > 1e-9 ? axis * (angle / sine) : Vec3{};

    // Dönüş: kol varken istenen hız, yokken başı tutar
    double spin = 0;  // rad/s, sağa artı
    if (face) {
        held_heading_ = *face;
        spin = std::clamp(heading_gain_ * Turn(*face - heading_), -0.6 * yaw_rate_, 0.6 * yaw_rate_);
    } else if (turn != 0 && (phase_ == Phase::Sticks || phase_ == Phase::Landing || phase_ == Phase::Follow || phase_ == Phase::GoTo)) {
        spin = turn * yaw_rate_;
        held_heading_ = heading_ + 0.15 * spin;
    } else {
        spin = std::clamp(heading_gain_ * Turn(held_heading_ - heading_), -yaw_rate_, yaw_rate_);
    }
    Vec3 rates{std::clamp(tilt_gain_ * axis.x, -rate_max_, rate_max_), std::clamp(tilt_gain_ * axis.y, -rate_max_, rate_max_), 0};
    // Dönüş isteği dünyanın düşey ekseni etrafındadır.
    const Vec3 vertical = to_body * Vec3{0, 0, 1};
    rates += vertical * std::clamp(-spin, -rate_max_, rate_max_);

    const Vec3 error = rates - now.rates;
    if (!now.on_ground)
        rate_integral_ += Vec3{error.x * rate_integral_gain_, error.y * rate_integral_gain_, error.z * yaw_integral_gain_} * dt;
    for (double* v : {&rate_integral_.x, &rate_integral_.y, &rate_integral_.z}) *v = std::clamp(*v, -30.0, 30.0);
    const Vec3 angular = Vec3{error.x * rate_gain_, error.y * rate_gain_, error.z * yaw_rate_gain_} + rate_integral_;
    out.moment = now.inertia * angular + Cross(now.rates, now.inertia * now.rates);
    const double tilt_cosine = std::max(now.attitude.m[2][2], 0.5);
    out.thrust = std::max(now.mass * wanted.z / tilt_cosine, 0.0);

    // Yere değiş: alçalma isteniyor ve drone yerdeyse motorlar önce rölantiye iner, otomatik inişte durur.
    grounded_ = now.on_ground && climb < 0 ? grounded_ + dt : 0;
    if (grounded_ > kStopTime) {
        grounded_ = 0;
        phase_ = phase_ == Phase::Sticks ? Phase::Idle : Phase::Off;
        lowered_ = 0;
        reason_.clear();
    }
    return out;
}

void MultirotorController::WriteReadouts(ReadoutList& out) const {
    const auto add = [&](const char* name, double value, const char* unit, std::string text = {}) {
        out.push_back({name, value, unit, ReadoutGroup::Operator, std::move(text)});
    };
    const char* const phases[] = {"kapali", "rolanti", "kollar", "kalkis", "inis", "donus_tirmanis", "donus", "donus_inis", "rota", "daire", "izleme", "nokta"};
    const bool position = now_.has_position && now_.has_altitude;
    add("flight_mode", 0, "", mode_ == "A" || position ? mode_ : "A");  // etkin kip: konum yoksa A davranışı
    add("selected_mode", 0, "", mode_);
    add("flight_phase", 0, "", phases[static_cast<int>(phase_)]);
    add("automatic_reason", 0, "", reason_);
    add("home_x", home_.x, "m");
    add("home_y", home_.y, "m");
    add("home_distance", now_.has_position ? HomeDistance() : 0, "m");
    add("waypoint", static_cast<double>(waypoint_), "");
    add("waypoint_count", static_cast<double>(route_.size()), "");
    add("max_altitude", max_altitude_, "m");
    add("return_altitude", return_altitude_, "m");
    add("link", link_, "");
    add("warning_position", mode_ != "A" && !position, "");
    add("warning_battery_low", low_seen_, "");
    add("warning_battery_critical", critical_seen_, "");
    add("return_countdown", low_seen_ && !low_cancelled_ && !Returning() && !critical_seen_ ? std::max(confirm_ - low_time_, 0.0) : 0, "s");
}

}  // namespace simcore
