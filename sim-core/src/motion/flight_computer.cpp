#include "flight_computer.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace simcore {
namespace {

constexpr double kLookAheadTime = 7;      // s; yol izlemede bakılan nokta
constexpr double kPatternHeight = 300;    // m; yaklaşmaya bu yükseklikte girilir
constexpr double kDecisionHeight = 30;    // m; altında hizalı değilse pas geçer
constexpr double kAimDistance = 100;      // m; süzülüşün yere değdiği yer, eşiğin ilerisinde
constexpr double kBankRate = 0.14;       // rad/s; istenen yatışın değişme hızı
constexpr double kFaultBank = 0.15;       // rad; yunuslama yüzeyi arızalıyken yatış sınırı
constexpr double kTaxiSpeed = 5;          // m/s
constexpr double kGearUpHeight = 20;      // m
constexpr double kClimbOutHeight = 120;   // m

double Turn(double angle) { return std::remainder(angle, 2 * kPi); }
double Unit(double v) { return std::clamp(v, -1.0, 1.0); }

}  // namespace

FlightComputer::FlightComputer(const Definition& aircraft) {
    const auto number = [&](const std::string& name) { return aircraft.Number("autopilot." + name); };
    modes_ = aircraft.At("autopilot.modes").get<std::vector<std::string>>();
    for (const std::string& mode : modes_)
        if (mode != "rota" && mode != "tutma" && mode != "el") throw std::runtime_error("autopilot.modes: '" + mode + "' yok; rota, tutma, el");
    if (std::find(modes_.begin(), modes_.end(), "tutma") == modes_.end()) throw std::runtime_error("autopilot.modes: tutma kipi zorunlu");
    bank_max_ = DegToRad(number("bank_max_deg"));
    climb_max_ = number("climb_max_mps");
    descent_max_ = number("descent_max_mps");
    speed_min_ = aircraft.At("autopilot.airspeed_mps").at(0);
    speed_max_ = aircraft.At("autopilot.airspeed_mps").at(1);
    if (speed_min_ >= speed_max_) throw std::runtime_error("autopilot.airspeed_mps artan iki sayı olmalı");
    ceiling_ = number("ceiling_m");
    max_takeoff_ = aircraft.Number("max_takeoff_kg");
    safe_height_ = number("safe_height_m");
    rotate_speed_ = number("rotate_mps");
    takeoff_pitch_ = DegToRad(number("takeoff_pitch_deg"));
    climb_speed_ = number("climb_mps");
    approach_speed_ = number("approach_mps");
    slope_ = DegToRad(number("approach_slope_deg"));
    flare_time_ = number("flare_s");
    reference_q_ = number("reference_q_pa");
    roll_gain_ = number("roll_gain");
    roll_rate_gain_ = number("roll_rate_gain");
    roll_integral_gain_ = number("roll_integral_gain");
    pitch_gain_ = number("pitch_gain");
    pitch_rate_gain_ = number("pitch_rate_gain");
    pitch_integral_gain_ = number("pitch_integral_gain");
    climb_gain_ = number("climb_gain");
    climb_integral_gain_ = number("climb_integral_gain");
    altitude_gain_ = number("altitude_gain");
    speed_gain_ = number("speed_gain");
    speed_integral_gain_ = number("speed_integral_gain");
    sideslip_gain_ = number("sideslip_gain");
    yaw_rate_gain_ = number("yaw_rate_gain");
    heading_gain_ = number("heading_gain");
}

void FlightComputer::Reset(const FlightSensors& now, double throttle) {
    Settle(now, throttle);
    mode_ = Mode::Hold;
    route_.clear();
    waypoint_ = 0;
    runway_.reset();
    has_plan_ = plan_running_ = false;
    link_ = true;
    link_lost_ = plan_time_ = circle_time_ = 0;
    go_arounds_ = 0;
    gear_.reset();
    HoldHere();
}

void FlightComputer::Settle(const FlightSensors& now, double throttle) {
    now_ = now;
    roll_integral_ = pitch_integral_ = climb_integral_ = heading_integral_ = 0;
    throttle_ = throttle_command_ = throttle;
    pitch_target_ = now.pitch;
    bank_target_ = now.bank;
    alpha_ = now.alpha;
    energy_rate_ = now.velocity.z;
    most_climb_ = climb_max_;
    least_climb_ = -descent_max_;
}

// O anki baş, irtifa ve hızdan devam eder.
void FlightComputer::HoldHere() {
    target_bank_.reset();
    target_climb_.reset();
    target_heading_ = now_.heading;
    target_altitude_ = std::min(now_.position.z, ceiling_);
    target_airspeed_ = std::clamp(now_.airspeed, MinAirspeed(), speed_max_);
    phase_ = now_.on_ground ? Phase::Standby : Phase::Hold;
}

// Kumandalar ------------------------------------------------------------------------------------------------------------

ControlList FlightComputer::Controls() const {
    ControlList list = {{"flight_mode", ControlType::Switch, 0, 0, modes_},
                        {"heading_target", ControlType::Switch, 0, 360, {}},                              // derece
                        {"bank_target", ControlType::Switch, -RadToDeg(bank_max_), RadToDeg(bank_max_), {}},
                        {"altitude_target", ControlType::Switch, 0, ceiling_, {}},                        // m
                        {"climb_target", ControlType::Switch, -descent_max_, climb_max_, {}},             // m/s
                        {"airspeed_target", ControlType::Switch, speed_min_, speed_max_, {}},             // m/s
                        {"taxi_to", ControlType::Switch, 0, 0, {}},                                       // metin: [x, y]
                        {"link", ControlType::Switch, 0, 1, {}},                                          // alıcının bağlantı durumu
                        {"lost_link_plan", ControlType::Switch, 0, 0, {}}};
    if (std::find(modes_.begin(), modes_.end(), "rota") != modes_.end())
        for (const char* name : {"route", "waypoint", "loiter", "auto_takeoff", "auto_land", "go_around"})
            list.push_back({name, ControlType::Switch, 0, 0, {}});
    return list;
}

bool FlightComputer::Knows(const std::string& control) const {
    const ControlList list = Controls();
    return std::any_of(list.begin(), list.end(), [&](const ControlInfo& c) { return c.name == control; });
}

CommandResult FlightComputer::Handle(const ControlCommand& command) {
    try {
        return Command(command);
    } catch (const Json::exception&) {
        return CommandResult::Reject(command.name + ": metin beklenen biçimde değil");
    }
}

CommandResult FlightComputer::CheckAltitude(double altitude) const {
    const double ground = now_.position.z - now_.height;
    if (altitude > ceiling_) return CommandResult::Reject("irtifa servis tavanının üstünde");
    if (altitude < ground + safe_height_) return CommandResult::Reject("irtifa güvenlik yüksekliğinin altında");
    return CommandResult::Accept();
}
CommandResult FlightComputer::CheckAirspeed(double airspeed) const {
    if (airspeed < MinAirspeed() || airspeed > speed_max_) return CommandResult::Reject("hız uçuş sınırlarının dışında");
    return CommandResult::Accept();
}

CommandResult FlightComputer::SetMode(const std::string& name) {
    if (std::find(modes_.begin(), modes_.end(), name) == modes_.end()) return CommandResult::Reject("bu uçakta '" + name + "' kipi yok");
    if (name == "rota") {
        if (route_.empty()) return CommandResult::Reject("yüklü rota yok");
        if (now_.on_ground) return CommandResult::Reject("rota uçuşta başlatılır, önce kalkış gerekir");
        StartRoute(std::min(waypoint_, route_.size() - 1));
        return CommandResult::Accept();
    }
    mode_ = name == "el" ? Mode::Manual : Mode::Hold;
    HoldHere();
    if (mode_ == Mode::Manual) phase_ = Phase::Manual;
    return CommandResult::Accept();
}

FlightComputer::Runway FlightComputer::ReadRunway(const Json& json) {
    return {At(json.at("threshold")), DegToRad(json.at("heading").get<double>()), json.at("length"), json.at("width"), json.value("elevation", 0.0)};
}
FlightComputer::Circle FlightComputer::ReadCircle(const Json& json, double radius) {
    return {At(json.at("center")), std::max(json.value("radius", radius), radius), json.value("seconds", 0.0), json.value("clockwise", true)};
}

CommandResult FlightComputer::Command(const ControlCommand& command) {
    const std::string& name = command.name;
    const auto text = [&] { return Json::parse(command.text); };
    if (name == "flight_mode") return SetMode(command.text);
    if (name == "link") {
        link_ = command.value != 0;
        if (link_ && plan_running_) {  // bağlantı geri geldi: uçak kontrolü operatöre bırakır, iniş yarıda kesilmez
            plan_running_ = false;
            if (phase_ != Phase::Flare && phase_ != Phase::Rollout && phase_ != Phase::Standby) {
                mode_ = Mode::Hold;
                HoldHere();
            }
        }
        if (link_) link_lost_ = 0;
        return CommandResult::Accept();
    }
    if (name == "lost_link_plan") {
        const Json json = text();
        LostLinkPlan plan;
        plan.wait = json.at("wait_s");
        plan.altitude = json.at("altitude");
        plan.hold = json.value("hold_s", 0.0);
        plan.circle = ReadCircle(json.at("loiter"), 1.3 * TurnRadius());
        if (json.contains("runway")) plan.runway = ReadRunway(json.at("runway"));
        if (const CommandResult check = CheckAltitude(plan.altitude); !check) return check;
        plan_ = plan;
        has_plan_ = true;
        return CommandResult::Accept();
    }
    if (name == "route") {
        std::vector<Waypoint> route;
        for (const Json& item : text()) {
            const Waypoint point{At(item.at("at")), item.at("altitude"), item.at("airspeed")};
            if (const CommandResult check = CheckAltitude(point.altitude); !check) return check;
            if (const CommandResult check = CheckAirspeed(point.airspeed); !check) return check;
            route.push_back(point);
        }
        if (route.empty()) return CommandResult::Reject("rota boş");
        route_ = std::move(route);
        waypoint_ = 0;
        if (mode_ == Mode::Route && phase_ == Phase::Route) StartRoute(0);
        return CommandResult::Accept();
    }
    if (name == "taxi_to") {
        if (!now_.on_ground) return CommandResult::Reject("taksi yalnızca yerde yapılır");
        if (!now_.engine_running) return CommandResult::Reject("motor çalışmıyor");
        taxi_target_ = At(text());
        mode_ = Mode::Hold;
        phase_ = Phase::Taxi;
        return CommandResult::Accept();
    }
    if (name == "auto_takeoff") {
        const Runway runway = ReadRunway(text());
        if (!now_.on_ground || GroundSpeed() > 1) return CommandResult::Reject("kalkış yerde ve dururken başlar");
        if (!now_.engine_running) return CommandResult::Reject("motor çalışmıyor");
        double along, across;
        RunwayPosition(runway, along, across);
        if (along < -10 || along > 0.5 * runway.length || std::abs(across) > runway.width / 2 || std::abs(Turn(now_.heading - runway.heading)) > DegToRad(15))
            return CommandResult::Reject("uçak pistin başında ve pist yönünde değil");
        runway_ = runway;
        mode_ = Mode::Route;
        phase_ = Phase::TakeoffRoll;
        gear_ = true;
        roll_integral_ = pitch_integral_ = climb_integral_ = 0;
        pitch_target_ = now_.pitch;
        return CommandResult::Accept();
    }

    // Buradan sonrası uçuş komutudur.
    if (now_.on_ground) return CommandResult::Reject("uçak yerde");
    if (name == "waypoint") {
        const double index = command.value;
        if (index < 0 || index >= static_cast<double>(route_.size())) return CommandResult::Reject("rotada bu numarada nokta yok");
        StartRoute(static_cast<std::size_t>(index));
        return CommandResult::Accept();
    }
    if (name == "loiter") {
        circle_ = ReadCircle(text(), 1.3 * TurnRadius());
        circle_time_ = 0;
        if (phase_ != Phase::Route && phase_ != Phase::Hold && phase_ != Phase::Loiter) HoldHere();
        else if (phase_ == Phase::Hold && target_climb_) target_altitude_ = std::clamp(now_.position.z, 0.0, ceiling_);
        target_climb_.reset();
        mode_ = Mode::Route;
        phase_ = Phase::Loiter;
        return CommandResult::Accept();
    }
    if (name == "auto_land") {
        StartLanding(ReadRunway(text()));
        return CommandResult::Accept();
    }
    if (name == "go_around") {
        if (phase_ != Phase::Join && phase_ != Phase::Final && phase_ != Phase::Flare) return CommandResult::Reject("uçak yaklaşmada değil");
        GoAround();
        return CommandResult::Accept();
    }

    // Tutma kipinin hedefleri. Başka kipteyken verilen hedef uçağı tutma kipine alır.
    const auto hold = [&] {
        if (phase_ != Phase::Hold) {
            mode_ = Mode::Hold;
            HoldHere();
        }
    };
    if (name == "heading_target") {
        hold();
        target_heading_ = DegToRad(command.value);
        target_bank_.reset();
        return CommandResult::Accept();
    }
    if (name == "bank_target") {
        if (std::abs(command.value) > RadToDeg(bank_max_) + 1e-9) return CommandResult::Reject("yatış sınırın dışında");
        hold();
        target_bank_ = DegToRad(command.value);
        return CommandResult::Accept();
    }
    if (name == "altitude_target") {
        if (const CommandResult check = CheckAltitude(command.value); !check) return check;
        hold();
        target_altitude_ = command.value;
        target_climb_.reset();
        return CommandResult::Accept();
    }
    if (name == "climb_target") {
        if (command.value > climb_max_ || command.value < -descent_max_) return CommandResult::Reject("dikey hız sınırın dışında");
        hold();
        target_climb_ = command.value;
        return CommandResult::Accept();
    }
    if (name == "airspeed_target") {
        if (const CommandResult check = CheckAirspeed(command.value); !check) return check;
        if (phase_ != Phase::Loiter) hold();
        target_airspeed_ = command.value;
        return CommandResult::Accept();
    }
    return CommandResult::Reject("'" + name + "' kumandası yok");
}

void FlightComputer::StartRoute(std::size_t index) {
    mode_ = Mode::Route;
    phase_ = Phase::Route;
    waypoint_ = index;
    leg_start_ = Position();
    target_climb_.reset();
    target_altitude_ = route_[index].altitude;
    target_airspeed_ = route_[index].airspeed;
}

void FlightComputer::StartLanding(const Runway& runway) {
    runway_ = runway;
    mode_ = Mode::Route;
    phase_ = Phase::Join;
    target_climb_.reset();
    target_altitude_ = runway.elevation + kPatternHeight;
    target_airspeed_ = std::max(climb_speed_, approach_speed_);
}

void FlightComputer::GoAround() {
    ++go_arounds_;
    phase_ = Phase::ClimbOut;
    mode_ = Mode::Route;
    climb_integral_ = 0;
}

// Yol izleme --------------------------------------------------------------------------------------------------------------

// En düşük hız azami kalkış ağırlığı içindir; hafif uçak daha yavaş uçabilir.
double FlightComputer::MinAirspeed() const { return speed_min_ * std::sqrt(std::min(now_.mass / max_takeoff_, 1.0)); }

double FlightComputer::GroundSpeed() const { return std::hypot(now_.velocity.x, now_.velocity.y); }
double FlightComputer::LookAhead() const { return std::max(kLookAheadTime * GroundSpeed(), 30.0); }
double FlightComputer::TurnRadius() const {
    const double speed = std::max(now_.true_airspeed, MinAirspeed());
    return speed * speed / (kGravity * std::tan(0.8 * bank_max_));
}

// Yer hızını bakılan noktaya çeviren merkezcil ivme; rüzgârı kendiliğinden karşılar.
double FlightComputer::BankToward(const Point& aim) const {
    const Point here = Position();
    const double n = aim.north - here.north, e = aim.east - here.east, distance = std::max(std::hypot(n, e), 1.0);
    const double vn = now_.velocity.x, ve = -now_.velocity.y, speed = std::max(std::hypot(vn, ve), 1.0);
    double sine = (vn * e - ve * n) / (speed * distance);  // sağa artı
    if (vn * n + ve * e < 0) sine = sine < 0 ? -1 : 1;
    // Uzak noktada da bakış uzaklığı kullanılır; yoksa uçak hedefe dev bir yay çizerek gider.
    return std::clamp(std::atan(2 * speed * speed * sine / std::min(distance, LookAhead()) / kGravity), -bank_max_, bank_max_);
}

double FlightComputer::BankAlong(const Point& from, double course) const {
    const Point here = Position();
    const double n = std::cos(course), e = std::sin(course);
    const double along = (here.north - from.north) * n + (here.east - from.east) * e;
    const double across = -(here.north - from.north) * e + (here.east - from.east) * n;
    const double reach = LookAhead();
    const double ahead = along + std::sqrt(std::max(reach * reach - across * across, 0.1 * reach * reach));
    return BankToward({from.north + ahead * n, from.east + ahead * e});
}

double FlightComputer::BankAround(const Circle& circle) const {
    const Point here = Position();
    const double n = here.north - circle.center.north, e = here.east - circle.center.east;
    const double distance = std::hypot(n, e), side = circle.clockwise ? 1 : -1;
    const double reach = std::min(LookAhead(), 0.8 * circle.radius);
    double bearing = std::atan2(e, n);
    // Uzaktayken dairenin teğet noktasına, yakınken daire üstünde biraz ileriye bakar.
    bearing += side * (distance > circle.radius + reach ? std::acos(circle.radius / distance) : reach / circle.radius);
    return BankToward({circle.center.north + circle.radius * std::cos(bearing), circle.center.east + circle.radius * std::sin(bearing)});
}

void FlightComputer::RunwayPosition(const Runway& runway, double& along, double& across) const {
    const Point here = Position();
    const double n = here.north - runway.threshold.north, e = here.east - runway.threshold.east;
    along = n * std::cos(runway.heading) + e * std::sin(runway.heading);
    across = -n * std::sin(runway.heading) + e * std::cos(runway.heading);  // sağa artı
}

// Yerde merkez çizgisini tutan direksiyon.
double FlightComputer::SteerRunway(const Runway& runway) const {
    double along, across;
    RunwayPosition(runway, along, across);
    const double wanted = runway.heading - std::clamp(across / 40, -0.2, 0.2);
    return Unit(3 * Turn(wanted - now_.heading) - 1.5 * now_.r);
}

// Otopilotun iç döngüleri ---------------------------------------------------------------------------------------------------

AxisCommands FlightComputer::FlyBank(double bank, double dt, double yaw_extra) {
    const double scale = std::clamp(reference_q_ / std::max(now_.dynamic_pressure, 1.0), 0.2, 4.0);
    // İstenen yatış yavaşça değişir: ters sapma ve hedefi aşma küçük kalır.
    const double step = kBankRate * dt;
    const double change = std::clamp(bank - bank_target_, -step, step);
    bank_target_ += change;
    const double wanted = std::clamp(roll_gain_ * (bank_target_ - now_.bank) + change / dt, -0.6, 0.6);
    const double error = wanted - now_.p;
    const double roll = scale * (roll_rate_gain_ * error) + roll_integral_;
    if (std::abs(roll) < 1) roll_integral_ += scale * roll_integral_gain_ * error * dt;
    // Sapma söndürücü (Design.md A.2): yana kaymayı sıfıra, dönüş hızını yatışın istediğine götürür.
    const double turn = kGravity * std::sin(now_.bank) * std::cos(now_.pitch) / std::max(now_.true_airspeed, 10.0);
    const double yaw = sideslip_gain_ * now_.beta - yaw_rate_gain_ * (now_.r - turn) + yaw_extra;
    return {0, Unit(roll), Unit(yaw)};
}

double FlightComputer::FlyPitch(double pitch, double dt) {
    const double scale = std::clamp(reference_q_ / std::max(now_.dynamic_pressure, 1.0), 0.2, 4.0);
    // Yatışta burnu yerinde tutmak için gereken yunuslama hızı.
    const double turn = kGravity * std::sin(now_.bank) * std::tan(now_.bank) * std::cos(now_.pitch) / std::max(now_.true_airspeed, 10.0);
    // Kuyruk yüzeyi arızalıyken kalan yüzey iki ekseni birden sürer: yumuşak yunuslama iki isteğin çatışmasını önler.
    const double gain = pitch_gain_ * (now_.pitch_authority < 1 ? 0.4 : 1);
    const double error = gain * (pitch - now_.pitch) + turn - now_.q;
    const double command = (scale * pitch_rate_gain_ * error + pitch_integral_) / std::max(now_.pitch_authority, 0.3);
    if (std::abs(command) < 1) pitch_integral_ += scale * pitch_integral_gain_ * error * dt;
    pitch_integral_ = Unit(pitch_integral_);
    return Unit(command);
}

double FlightComputer::FlyClimb(double climb, double dt) {
    const double speed = std::max(now_.true_airspeed, 10.0), error = (climb - now_.velocity.z) / speed;
    alpha_ += (now_.alpha - alpha_) * (1 - std::exp(-dt / 2));
    climb_integral_ = std::clamp(climb_integral_ + climb_integral_gain_ * error * dt, -0.2, 0.2);
    const double wanted = std::asin(std::clamp(climb / speed, -0.5, 0.5)) + alpha_ * std::cos(now_.bank) + climb_gain_ * error + climb_integral_;
    const double step = DegToRad(4) * dt;
    pitch_target_ += std::clamp(std::clamp(wanted, DegToRad(-15), DegToRad(20)) - pitch_target_, -step, step);
    return FlyPitch(pitch_target_, dt);
}

double FlightComputer::FlySpeed(double airspeed, double dt) {
    const double error = airspeed - now_.airspeed;
    const double command = throttle_ + speed_gain_ * error;
    if ((command < 1 || error < 0) && (command > 0 || error > 0)) throttle_ = std::clamp(throttle_ + speed_integral_gain_ * error * dt, 0.0, 1.0);
    return std::clamp(command, 0.0, 1.0);
}

double FlightComputer::ClimbFor(double altitude) const {
    return std::clamp(altitude_gain_ * (altitude - now_.position.z), -descent_max_, climb_max_);
}

// Güç yetmezse hız tırmanıştan önce gelir: gaz sınırdayken dikey hız, uçağın o anki enerji artışına uyar.
// Motor durunca bu artış eksiye düşer ve uçak hızını koruyarak süzülür.
double FlightComputer::AffordableClimb(double climb, double airspeed, double dt) {
    const double margin = 0.3 * (now_.airspeed - airspeed);
    if (throttle_command_ >= 0.98 || !now_.engine_running) {
        // İstenen hıza ulaşılamıyorsa irtifa verilmez; irtifa yalnızca en düşük hızı korumak için bırakılır.
        const double keep = energy_rate_ + 0.3 * (now_.airspeed - (MinAirspeed() + 3));
        most_climb_ = std::min({most_climb_, std::max(energy_rate_ + margin, 0.0), keep});
    }
    most_climb_ = std::min(most_climb_ + 0.5 * dt, climb_max_);
    if (throttle_command_ <= 0.02 && now_.engine_running) least_climb_ = std::max(least_climb_, energy_rate_ + margin - 0.6);
    least_climb_ = std::max(least_climb_ - 0.5 * dt, -descent_max_);
    return std::max(std::min(climb, most_climb_), std::min(least_climb_, 0.0));
}

// Bağlantı ---------------------------------------------------------------------------------------------------------------------

// Uçak önce son komutunu sürdürür; süre dolunca plana geçer: irtifa, bekleme noktası, sonra iniş.
void FlightComputer::WatchLink(double dt) {
    if (link_ || now_.on_ground || phase_ == Phase::TakeoffRoll) return;
    link_lost_ += dt;
    if (mode_ == Mode::Manual) {  // lövyenin son konumu sürdürülmez: uçak hemen düzelir
        mode_ = Mode::Hold;
        HoldHere();
    }
    if (!plan_running_) {
        if (link_lost_ < (has_plan_ ? plan_.wait : 5)) return;
        plan_running_ = true;
        plan_time_ = 0;
        if (phase_ == Phase::Join || phase_ == Phase::Final || phase_ == Phase::Flare || phase_ == Phase::Rollout) return;  // iniş sürer
        if (!has_plan_) {  // plan yoksa olduğu yerde bekler
            if (mode_ == Mode::Manual || phase_ == Phase::Hold) HoldHere();
            plan_.circle = {Position(), 1.5 * TurnRadius(), 0, true};
            plan_.altitude = std::clamp(now_.position.z, 0.0, ceiling_);
            plan_.hold = 0;
            plan_.runway.reset();
        }
        target_climb_.reset();
        target_altitude_ = plan_.altitude;
        target_airspeed_ = climb_speed_;
        circle_ = plan_.circle;
        circle_.seconds = 0;
        mode_ = Mode::Route;
        phase_ = Phase::Loiter;
        return;
    }
    if (phase_ != Phase::Loiter || !plan_.runway) return;
    const Point here = Position();
    const double distance = std::hypot(here.north - circle_.center.north, here.east - circle_.center.east);
    if (distance < 1.3 * circle_.radius) plan_time_ += dt;
    if (plan_time_ >= plan_.hold) StartLanding(*plan_.runway);
}

// Adım -------------------------------------------------------------------------------------------------------------------------

FlightOrders FlightComputer::Step(const FlightSensors& now, const FlightOrders& manual, double dt) {
    const double acceleration = (now.true_airspeed - now_.true_airspeed) / dt;
    now_ = now;
    const double energy = now_.velocity.z + now_.true_airspeed * acceleration / kGravity;
    energy_rate_ += (std::clamp(energy, -30.0, 30.0) - energy_rate_) * (1 - std::exp(-dt / 1.5));
    WatchLink(dt);
    FlightOrders out;

    if (phase_ == Phase::Manual) {
        out = manual;
        if (!now_.on_ground) out.stick.yaw = Unit(out.stick.yaw + FlyBank(now_.bank, dt).yaw);
        roll_integral_ = pitch_integral_ = 0;
        throttle_ = manual.throttle;
        pitch_target_ = now_.pitch;
        bank_target_ = now_.bank;
        alpha_ = now_.alpha;
        return out;
    }
    if (phase_ == Phase::Hold && now_.on_ground && now_.height < 0.5 && GroundSpeed() < 2) phase_ = Phase::Standby;

    if (phase_ == Phase::Standby) {
        out.brake = 1;
        throttle_ = 0;
        return out;
    }
    if (phase_ == Phase::Taxi) {
        const Point here = Position();
        const double n = taxi_target_.north - here.north, e = taxi_target_.east - here.east, distance = std::hypot(n, e);
        const double wanted = std::min(kTaxiSpeed, 0.4 * distance), speed = GroundSpeed();
        out.stick.yaw = Unit(2 * Turn(std::atan2(e, n) - now_.heading) - now_.r);
        if (std::abs(out.stick.yaw) > 0.5 && speed > 2.5) out.brake = 0.2;
        else out.throttle = std::clamp(0.05 + 0.1 * (wanted - speed), 0.0, 0.4);
        if (speed > wanted + 1) out.brake = 0.3;
        if (distance < 2) phase_ = Phase::Standby;
        return out;
    }

    double bank = 0, climb = 0, airspeed = target_airspeed_;
    const double ground = now_.position.z - now_.height;
    double along = 0, across = 0;
    if (runway_) RunwayPosition(*runway_, along, across);

    switch (phase_) {
        case Phase::TakeoffRoll: {
            out.throttle = throttle_ = 1;
            const bool rotate = now_.airspeed > rotate_speed_;
            const double step = DegToRad(3) * dt;
            if (rotate) pitch_target_ = std::min(pitch_target_ + step, takeoff_pitch_);
            out.stick = FlyBank(0, dt);
            if (now_.on_ground) {
                roll_integral_ = 0;
                out.stick.yaw = SteerRunway(*runway_);
            }
            if (rotate) out.stick.pitch = FlyPitch(pitch_target_, dt);
            if (!now_.on_ground && now_.height > 5) phase_ = Phase::ClimbOut;
            return out;
        }
        case Phase::ClimbOut:
            bank = BankAlong(runway_->threshold, runway_->heading);
            if (now_.height < 15) bank = std::clamp(bank, -0.1, 0.1);
            airspeed = climb_speed_;
            climb = go_arounds_ > 0 ? ClimbFor(runway_->elevation + kPatternHeight) : climb_max_;
            if (now_.height > kGearUpHeight) gear_ = false;
            if (now_.height > kClimbOutHeight) {
                if (go_arounds_ > 0) {  // pistin başını geçince yeniden yaklaşmaya döner
                    if (along > 0) StartLanding(*runway_);
                }
                else if (!route_.empty()) StartRoute(waypoint_);
                else {
                    HoldHere();
                    mode_ = Mode::Hold;
                    target_heading_ = runway_->heading;
                    target_altitude_ = std::min(runway_->elevation + kPatternHeight, ceiling_);
                    target_airspeed_ = climb_speed_;
                }
            }
            break;
        case Phase::Hold:
            if (target_bank_) bank = *target_bank_;
            else {
                const double error = Turn(target_heading_ - now_.heading);
                // Dengesiz yükte uçak hafif yan yatıkken düz gider; kalan baş hatasını bu yavaş terim siler.
                if (std::abs(error) < DegToRad(10)) heading_integral_ = std::clamp(heading_integral_ + 0.05 * error * dt, -0.15, 0.15);
                else heading_integral_ = 0;
                const double rate = heading_gain_ * (error + heading_integral_);
                bank = std::clamp(std::atan(rate * now_.true_airspeed / kGravity), -bank_max_, bank_max_);
            }
            climb = target_climb_ ? *target_climb_ : ClimbFor(target_altitude_);
            if (target_climb_) {  // sınırlarda düzleşir
                climb = std::min(climb, altitude_gain_ * (ceiling_ - now_.position.z));
                climb = std::max(climb, altitude_gain_ * (ground + safe_height_ - now_.position.z));
            }
            break;
        case Phase::Route: {
            const Waypoint& to = route_[waypoint_];
            const double n = to.at.north - leg_start_.north, e = to.at.east - leg_start_.east;
            const double course = std::atan2(e, n);
            const Point here = Position();
            const double left = (to.at.north - here.north) * std::cos(course) + (to.at.east - here.east) * std::sin(course);
            double lead = 20;  // dönüşe başlama uzaklığı
            if (waypoint_ + 1 < route_.size()) {
                const Waypoint& next = route_[waypoint_ + 1];
                const double turn = std::abs(Turn(std::atan2(next.at.east - to.at.east, next.at.north - to.at.north) - course));
                lead = std::max(lead, TurnRadius() * std::tan(std::min(turn, DegToRad(120)) / 2));
            }
            if (left < lead) {
                if (waypoint_ + 1 < route_.size()) {
                    const Point corner = to.at;
                    StartRoute(waypoint_ + 1);
                    leg_start_ = corner;
                } else {  // rota bitti: son noktada bekler
                    circle_ = {to.at, 1.5 * TurnRadius(), 0, true};
                    circle_time_ = 0;
                    phase_ = Phase::Loiter;
                }
            }
            bank = phase_ == Phase::Route ? BankAlong(leg_start_, course) : BankAround(circle_);
            climb = ClimbFor(target_altitude_);
            break;
        }
        case Phase::Loiter:
            bank = BankAround(circle_);
            climb = ClimbFor(target_altitude_);
            circle_time_ += dt;
            if (circle_.seconds > 0 && circle_time_ > circle_.seconds) {
                if (waypoint_ < route_.size()) StartRoute(waypoint_);
                else circle_.seconds = 0;
            }
            break;
        case Phase::Join: {
            // Merkez çizgisinin uzantısında, süzülüşün başladığı yerden geride bir noktaya gider.
            const double start = kPatternHeight / std::tan(slope_) + 4 * TurnRadius();
            const Point gate{runway_->threshold.north - start * std::cos(runway_->heading), runway_->threshold.east - start * std::sin(runway_->heading)};
            const Point here = Position();
            const double distance = std::hypot(gate.north - here.north, gate.east - here.east);
            const bool lined_up = along < -start + 3 * TurnRadius() && along > -start - 5 * TurnRadius() && std::abs(across) < TurnRadius() &&
                                  std::abs(Turn(now_.heading - runway_->heading)) < DegToRad(60);
            bank = BankToward(gate);
            climb = ClimbFor(target_altitude_);
            if (distance < 1.2 * TurnRadius() || lined_up) phase_ = Phase::Final;
            break;
        }
        case Phase::Final: {
            bank = BankAlong(runway_->threshold, runway_->heading);
            const double path = runway_->elevation + (kAimDistance - along) * std::tan(slope_);
            const double sink = -GroundSpeed() * std::tan(slope_);
            const bool gliding = path < target_altitude_;
            climb = gliding ? std::clamp(sink + 0.4 * (path - now_.wheel_altitude), -descent_max_, 1.0) : ClimbFor(target_altitude_);
            if (gliding || -along < 1.5 * kPatternHeight / std::tan(slope_)) {
                airspeed = approach_speed_;
                gear_ = true;
            }
            const double above = now_.wheel_altitude - runway_->elevation;
            const bool aligned = std::abs(across) < 0.25 * runway_->width && std::abs(now_.airspeed - approach_speed_) < 6 &&
                                 std::abs(now_.bank) < DegToRad(12) && std::abs(now_.wheel_altitude - path) < 12;
            if (above < kDecisionHeight + 5 && above > flare_time_ * 3 && !aligned && now_.engine_running) GoAround();
            else if (now_.height < flare_time_ * std::max(-now_.velocity.z, 0.5)) phase_ = Phase::Flare;
            break;
        }
        case Phase::Flare: {
            bank = std::clamp(BankAlong(runway_->threshold, runway_->heading), -0.12, 0.12);
            climb = -(now_.height / flare_time_ + 0.35);
            throttle_ = std::max(0.0, throttle_ - 0.4 * dt);
            // Teker koymadan önce burun pist yönüne çevrilir (yan rüzgârda yengeç açısı alınır).
            const double drift = Turn(runway_->heading - now_.heading);
            const double yaw = now_.height < 3 ? 6 * drift - sideslip_gain_ * now_.beta : 0;
            out.stick = FlyBank(bank, dt, yaw);
            out.stick.pitch = FlyClimb(climb, dt);
            out.throttle = throttle_;
            if (now_.on_ground) phase_ = Phase::Rollout;
            return out;
        }
        case Phase::Rollout:
            throttle_ = 0;
            out.stick = FlyBank(0, dt);
            roll_integral_ = 0;
            out.stick.yaw = SteerRunway(*runway_);
            pitch_target_ = std::max(pitch_target_ - DegToRad(3) * dt, 0.0);
            out.stick.pitch = now_.airspeed > 0.6 * rotate_speed_ ? FlyPitch(pitch_target_, dt) : 0;
            out.brake = now_.airspeed < 0.95 * rotate_speed_ ? 0.5 : 0;
            if (GroundSpeed() < 0.3) {
                phase_ = Phase::Standby;
                mode_ = Mode::Hold;
                plan_running_ = false;
                go_arounds_ = 0;
            }
            return out;
        default: break;
    }

    out.throttle = FlySpeed(airspeed, dt);
    if (phase_ == Phase::ClimbOut) out.throttle = throttle_ = 1;
    if (now_.pitch_authority < 1) bank = std::clamp(bank, -kFaultBank, kFaultBank);
    throttle_command_ = out.throttle;
    climb = AffordableClimb(climb, airspeed, dt);
    out.stick = FlyBank(bank, dt);
    out.stick.pitch = FlyClimb(climb, dt);
    out.gear = std::exchange(gear_, std::nullopt);
    return out;
}

void FlightComputer::WriteReadouts(ReadoutList& out) const {
    const auto add = [&](const char* name, double value, const char* unit, std::string text = {}) {
        out.push_back({name, value, unit, ReadoutGroup::Operator, std::move(text)});
    };
    const char* const phases[] = {"bekliyor", "taksi", "kalkis", "tirmanis", "rota", "bekleme", "tutma", "yaklasma", "son_yaklasma", "palye", "yavaslama", "el"};
    add("flight_mode", 0, "", mode_ == Mode::Route ? "rota" : mode_ == Mode::Hold ? "tutma" : "el");
    add("flight_phase", 0, "", phases[static_cast<int>(phase_)]);
    add("target_heading", std::fmod(RadToDeg(target_heading_) + 360, 360), "deg");
    add("target_altitude", target_altitude_, "m");
    add("target_airspeed", target_airspeed_, "m/s");
    add("waypoint", static_cast<double>(waypoint_), "");
    add("waypoint_count", static_cast<double>(route_.size()), "");
    add("link", link_, "");
    add("lost_link_plan_active", plan_running_, "");
    add("go_arounds", go_arounds_, "");
}

}  // namespace simcore
