// Sabit kanatlı uçak: JSBSim'in hareket denklemleri, burada kumanda kanunu, eyleyiciler, motor, yakıt ve kütle
// (Design.md 6). Uçak adı içermez; bütün farklar veridedir.
#include <algorithm>
#include <cmath>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "control_law.h"
#include "fixed_wing_model.h"
#include "flight_computer.h"
#include "simcore/motion_model.h"

namespace simcore {
namespace {

constexpr double kStopped = 0.5;         // m/s; el freni bunun altında kabul edilir
constexpr double kGroundClearance = 0.5; // m; başlangıç bundan yakınsa uçak tekerleklerinin üstüne konur
constexpr double kGearWarningHeight = 300;  // m
constexpr double kTrimThrottle = 2;      // denge ararken izin verilen gaz; 1 üstü dengesiz sayılır

enum Command { kPitch, kRoll, kYaw, kBrakeLeft, kBrakeRight, kFirstThrottle };

double Clamp01(double v) { return std::clamp(v, 0.0, 1.0); }

class FixedWingMotion : public MotionModel {
public:
    void Configure(const Definition& definition) override {
        model_ = definition.Compiled<FixedWingModel>();
        law_ = MakeControlLaw(definition);
        if (definition.Has("autopilot")) computer_.emplace(definition);
        jsbsim_ = std::make_unique<JsbsimAircraft>(model_->file, model_->surface_names, model_->wheels.size());
        for (const EngineInstall& install : model_->engines) engines_.emplace_back(install.engine);
        for (const PropellerInstall& install : model_->propellers) propellers_.emplace_back(install.engine, install.propeller);
        stuck_.assign(model_->surfaces.size(), false);
        surfaces_.resize(model_->surfaces.size());
        lagged_alpha_.resize(model_->surfaces.size());
    }

    void Reset(const StartState& start, const Environment& environment) override {
        start_ = start;
        fuel_ = model_->hull.fuel_capacity * Clamp01(start.fuel_fraction);
        parking_brake_ = speedbrake_ = false;
        flaps_ = 0;
        steering_on_ = true;
        ice_ = 0;
        std::fill(stuck_.begin(), stuck_.end(), false);
        for (JetEngine& engine : engines_) engine.SetFault(false);
        for (PropellerEngine& engine : propellers_) engine.SetFault(false);
        trim_[0] = trim_[1] = trim_[2] = 0;
        starting_ = false;
        Begin({}, environment);
        // Ekipman ve pilot bundan sonra yerleşir; denge ilk adımda onların kütlesiyle yeniden kurulur.
        starting_ = true;
    }

    void Step(const Contributions& extra, const std::vector<double>& pilot, const Environment& environment, double dt) override {
        if (starting_) Begin(extra, environment);
        starting_ = false;

        jsbsim_->SetEnvironment(environment, state_.position.z);
        const AirSample outside = environment.AirAt(state_.position.z);
        const bool wheels_down = AnyWheelOnGround();
        const std::vector<double>& commands = computer_ ? Computed(pilot, dt) : pilot;
        MoveGear(dt);
        if (model_->icing) CollectIce(extra, environment, outside, dt);

        const AxisCommands axes = law_->Step(Condition(extra, commands, wheels_down), dt);
        MoveSurfaces(axes, outside, dt);

        for (std::size_t i = 0; i < engines_.size(); ++i) {
            throttle_[i] = commands[kFirstThrottle + i];
            engines_[i].Step(throttle_[i], fuel_ > 0, dt);
            fuel_ = std::max(0.0, fuel_ - engines_[i].FuelFlow(state_.position.z, air_.mach) * dt);
        }
        for (std::size_t i = 0; i < propellers_.size(); ++i) {
            double& throttle = throttle_[engines_.size() + i];
            throttle = commands[kFirstThrottle + engines_.size() + i];
            propellers_[i].Step(throttle, fuel_ > 0, Inflow(), outside.density, state_.position.z, extra.electrical / static_cast<double>(propellers_.size()), dt);
            fuel_ = std::max(0.0, fuel_ - propellers_[i].FuelFlow() * dt);
        }
        const double left = parking_brake_ ? 1 : commands[kBrakeLeft], right = parking_brake_ ? 1 : commands[kBrakeRight];
        jsbsim_->SetBrakes(left, right);
        steering_ = steering_on_ && wheels_down ? Clamped(commands[kYaw] + trim_[2]) * SteeringShare() : 0;
        jsbsim_->SetSteering(steering_);

        Load(extra);
        jsbsim_->Step(dt);
        ReadState(environment);
        for (std::size_t i = 0; i < model_->wheels.size(); ++i)
            if (jsbsim_->WheelOnGround(i)) rolled_ += ForwardSpeed() * dt / static_cast<double>(model_->wheels.size());
    }

    const State& GetState() const override { return state_; }

    ControlList Controls() const override {
        ControlList list = {{"pitch", ControlType::Continuous, -1, 1, {}},  // burun yukarı artı
                            {"roll", ControlType::Continuous, -1, 1, {}},   // sağa artı
                            {"yaw", ControlType::Continuous, -1, 1, {}},    // sağ pedal artı
                            {"brake_left", ControlType::Continuous, 0, 1, {}},
                            {"brake_right", ControlType::Continuous, 0, 1, {}}};
        for (std::size_t i = 0; i < EngineCount(); ++i) list.push_back({EngineControl("throttle", i), ControlType::Continuous, 0, 1, {}});
        for (std::size_t i = 0; i < EngineCount(); ++i) list.push_back({EngineControl("engine", i), ControlType::Switch, 0, 1, {}});
        if (model_->gear_retractable) list.push_back({"gear", ControlType::Switch, 0, 1, {}});
        if (HasSpeedbrake()) list.push_back({"speedbrake", ControlType::Switch, 0, 1, {}});
        if (HasFlaps()) list.push_back({"flaps", ControlType::Switch, 0, 1, {}});
        for (const char* name : {"parking_brake", "nose_wheel_steering"}) list.push_back({name, ControlType::Switch, 0, 1, {}});
        for (const char* name : kTrimNames) list.push_back({name, ControlType::Switch, -1, 1, {}});
        if (computer_)
            for (ControlInfo& control : computer_->Controls()) list.push_back(std::move(control));
        return list;
    }

    CommandResult Handle(const ControlCommand& command) override {
        const bool on = command.value != 0;
        if (computer_ && computer_->Knows(command.name)) {
            if (command.name == "auto_takeoff" && mass_.mass > model_->max_takeoff) return CommandResult::Reject("azami kalkış ağırlığı aşılıyor");
            const CommandResult result = computer_->Handle(command);
            if (result && (command.name == "auto_takeoff" || command.name == "taxi_to")) parking_brake_ = false;
            return result;
        }
        for (std::size_t i = 0; i < EngineCount(); ++i) {
            if (command.name != EngineControl("engine", i)) continue;
            if (on && fuel_ <= 0) return CommandResult::Reject("yakıt yok");
            if (!on && computer_ && !state_.on_ground && command.text != "onay")
                return CommandResult::Reject("motoru havada kapatmak için 'onay' metni gerekir");
            const auto turn = [&](auto& engine) { on ? engine.Start() : engine.Cutoff(); };
            if (i < engines_.size()) turn(engines_[i]);
            else turn(propellers_[i - engines_.size()]);
            return CommandResult::Accept();
        }
        if (command.name == "gear" && model_->gear_retractable) {
            if (!on && state_.on_ground) return CommandResult::Reject("iniş takımı uçak yerdeyken toplanmaz");
            gear_down_ = on;
            return CommandResult::Accept();
        }
        if (command.name == "speedbrake" && HasSpeedbrake()) {
            speedbrake_ = on;
            return CommandResult::Accept();
        }
        if (command.name == "flaps" && HasFlaps()) {
            flaps_ = Clamp01(command.value);
            return CommandResult::Accept();
        }
        if (command.name == "parking_brake") {
            if (on && (!state_.on_ground || Norm(state_.velocity) > kStopped))
                return CommandResult::Reject("park freni yalnızca yerde ve dururken çekilir");
            parking_brake_ = on;
            return CommandResult::Accept();
        }
        if (command.name == "nose_wheel_steering") {
            steering_on_ = on;
            return CommandResult::Accept();
        }
        for (int i = 0; i < 3; ++i)
            if (command.name == kTrimNames[i]) {
                trim_[i] = Clamped(command.value);
                return CommandResult::Accept();
            }
        return MotionModel::Handle(command);
    }

    void WriteReadouts(ReadoutList& out) const override {
        const auto add = [&](std::string name, double value, const char* unit, ReadoutGroup group) {
            out.push_back({std::move(name), value, unit, group, {}});
        };
        using enum ReadoutGroup;
        add("indicated_airspeed", air_.calibrated_airspeed, "m/s", Operator);
        add("mach", air_.mach, "", Operator);
        add("altitude", state_.position.z, "m", Operator);
        add("radar_altitude", height_, "m", Operator);  // tekerlek hizasından
        add("vertical_speed", state_.velocity.z, "m/s", Operator);
        add("heading", state_.HeadingDeg(), "deg", Operator);
        add("pitch", state_.PitchDeg(), "deg", Operator);
        add("roll", state_.RollDeg(), "deg", Operator);
        add("load_factor", state_.acceleration.z / kGravity, "g", Operator);
        add("alpha", RadToDeg(air_.alpha), "deg", Operator);
        add("fuel", fuel_, "kg", Operator);
        double flow = 0;
        for (std::size_t i = 0; i < engines_.size(); ++i) {
            const JetEngine& engine = engines_[i];
            add(EngineControl("engine_power", i), engine.Power(), "%", Operator);
            add(EngineControl("engine_running", i), engine.Running(), "", Operator);
            add(EngineControl("engine_starting", i), engine.Starting(), "", Operator);
            add(EngineControl("afterburner", i), engine.Afterburning(), "", Operator);
            add(EngineControl("throttle_position", i), throttle_[i], "", Operator);
            add(EngineControl("thrust", i), engine.Thrust(state_.position.z, air_.mach), "N", Instructor);
            flow += engine.FuelFlow(state_.position.z, air_.mach);
        }
        for (std::size_t k = 0; k < propellers_.size(); ++k) {
            const PropellerEngine& engine = propellers_[k];
            const std::size_t i = engines_.size() + k;
            add(EngineControl("engine_power", i), 100 * engine.PowerShare(), "%", Operator);
            add(EngineControl("engine_running", i), engine.Running(), "", Operator);
            add(EngineControl("engine_starting", i), engine.Starting(), "", Operator);
            add(EngineControl("engine_rpm", i), engine.Spin() * 60 / (2 * kPi), "rpm", Operator);
            add(EngineControl("throttle_position", i), throttle_[i], "", Operator);
            add(EngineControl("thrust", i), engine.Thrust(), "N", Instructor);
            add(EngineControl("shaft_power", i), engine.Power(), "W", Instructor);
            add(EngineControl("propeller_pitch", i), engine.Pitch(), "deg", Instructor);
            add("propeller." + model_->propellers[k].name + ".spin", engine.Spin() * engine.Propeller().direction, "rad/s", Visual);
            flow += engine.FuelFlow();
        }
        add("fuel_flow", flow, "kg/s", Operator);
        if (!propellers_.empty()) add("endurance", flow > 0 ? fuel_ / flow : 0, "s", Operator);  // bu tüketimle kalan süre
        if (model_->icing) add("ice", ice_, "", Instructor);
        if (computer_) computer_->WriteReadouts(out);
        add("gear_position", gear_, "", Operator);
        add("gear_down", gear_down_, "", Operator);
        add("speedbrake", speedbrake_, "", Operator);
        if (HasFlaps()) add("flaps", flaps_, "", Operator);
        add("parking_brake", parking_brake_, "", Operator);
        add("nose_wheel_steering", steering_on_, "", Operator);
        add("warning_alpha", !state_.on_ground && air_.alpha > model_->alpha_max * 0.95, "", Operator);
        add("warning_gear", !state_.on_ground && !gear_down_ && height_ < kGearWarningHeight && state_.velocity.z < 0 && Idling(), "", Operator);

        add("airspeed", air_.airspeed, "m/s", Instructor);
        add("beta", RadToDeg(air_.beta), "deg", Instructor);
        add("dynamic_pressure", air_.dynamic_pressure, "Pa", Instructor);
        add("roll_rate", RadToDeg(state_.angular_velocity.x), "deg/s", Instructor);
        add("pitch_rate", -RadToDeg(state_.angular_velocity.y), "deg/s", Instructor);
        add("yaw_rate", -RadToDeg(state_.angular_velocity.z), "deg/s", Instructor);
        add("mass", mass_.mass, "kg", Instructor);
        add("cg_x", mass_.cg.x, "m", Instructor);
        add("cg_y", mass_.cg.y, "m", Instructor);
        add("cg_z", mass_.cg.z, "m", Instructor);
        add("inertia_x", mass_.inertia.m[0][0], "kg·m²", Instructor);
        add("inertia_y", mass_.inertia.m[1][1], "kg·m²", Instructor);
        add("inertia_z", mass_.inertia.m[2][2], "kg·m²", Instructor);
        add("inertia_xz", -mass_.inertia.m[0][2], "kg·m²", Instructor);  // Σ m·x·z
        add("trimmed", trimmed_, "", Instructor);            // başlangıç koşulunda denge bulundu mu
        add("trim_throttle", trim_throttle_, "", Instructor);  // başlangıç dengesini koruyan gaz kolu
        add("structure_contact", jsbsim_->StructureOnGround(), "", Instructor);
        add("data_valid", DataValid(), "", Instructor);

        for (std::size_t i = 0; i < surfaces_.size(); ++i) add("surface." + model_->surfaces[i].name, surfaces_[i], "deg", Visual);
        add("wheel_distance", rolled_, "m", Visual);
        for (std::size_t i = 0; i < model_->wheels.size(); ++i) {
            const ContactModel& wheel = model_->wheels[i];
            add("wheel." + wheel.name + ".travel", jsbsim_->WheelCompression(i), "m", Visual);  // yüksüz duruştan yukarı
            if (wheel.steer_max > 0) add("wheel." + wheel.name + ".steer", steering_ * wheel.steer_max, "rad", Visual);  // sağa artı
        }
    }

    std::vector<std::string> FaultPoints() const override {
        std::vector<std::string> names;
        for (const EngineInstall& install : model_->engines) names.push_back(install.name);
        for (const PropellerInstall& install : model_->propellers) names.push_back(install.name);
        for (const SurfaceModel& surface : model_->surfaces) names.push_back(surface.name);
        return names;
    }
    // Arızalı motor durur ve çalışmaz; arızalı yüzey olduğu yerde kalır.
    void SetFault(const std::string& part, bool faulted) override {
        for (std::size_t i = 0; i < engines_.size(); ++i)
            if (model_->engines[i].name == part) engines_[i].SetFault(faulted);
        for (std::size_t i = 0; i < propellers_.size(); ++i)
            if (model_->propellers[i].name == part) propellers_[i].SetFault(faulted);
        for (std::size_t i = 0; i < stuck_.size(); ++i)
            if (model_->surfaces[i].name == part) stuck_[i] = faulted;
    }

private:
    static constexpr const char* kTrimNames[] = {"pitch_trim", "roll_trim", "yaw_trim"};
    static double Clamped(double v) { return std::clamp(v, -1.0, 1.0); }

    std::size_t EngineCount() const { return engines_.size() + propellers_.size(); }
    double Inflow() const { return air_.airspeed * std::cos(air_.alpha) * std::cos(air_.beta); }
    std::string EngineControl(const char* name, std::size_t index) const {
        return EngineCount() == 1 ? name : std::string(name) + "_" + std::to_string(index + 1);
    }
    bool HasSpeedbrake() const {
        return std::any_of(model_->surfaces.begin(), model_->surfaces.end(), [](const SurfaceModel& s) { return s.speedbrake != 0; });
    }
    bool HasFlaps() const {
        return std::any_of(model_->surfaces.begin(), model_->surfaces.end(), [](const SurfaceModel& s) { return s.flap != 0; });
    }
    bool Idling() const {
        return std::all_of(engines_.begin(), engines_.end(), [](const JetEngine& e) { return e.Power() < 20; }) &&
               std::all_of(propellers_.begin(), propellers_.end(), [](const PropellerEngine& e) { return e.PowerShare() < 0.2; });
    }
    bool DataValid() const {
        const auto inside = [](const std::vector<double>& range, double v) { return v >= range[0] && v <= range[1]; };
        return inside(model_->valid_mach, air_.mach) && inside(model_->valid_alpha, RadToDeg(air_.alpha)) &&
               inside(model_->valid_beta, RadToDeg(air_.beta));
    }
    double ForwardSpeed() const { return (state_.orientation.ToMatrix().Transposed() * state_.velocity).x; }
    bool AnyWheelOnGround() const {
        for (std::size_t i = 0; i < model_->wheels.size(); ++i)
            if (jsbsim_->WheelOnGround(i)) return true;
        return false;
    }

    // Hız arttıkça burun tekerleğinin açısı küçülür: istenen yanal ivme sınırı geçmez.
    double SteeringShare() const {
        double largest = 0;
        for (const ContactModel& wheel : model_->wheels) largest = std::max(largest, wheel.steer_max);
        if (largest <= 0) return 0;
        const double speed = std::max(std::abs(ForwardSpeed()), 1.0);
        return std::min(1.0, std::atan(model_->steer_acceleration * model_->wheelbase / (speed * speed)) / largest);
    }

    FlightCondition Condition(const Contributions& extra, const std::vector<double>& commands, bool wheels_down) const {
        FlightCondition now;
        now.pitch_stick = Clamped(commands[kPitch] + trim_[0]);
        now.roll_stick = Clamped(commands[kRoll] + trim_[1]);
        now.pedal = Clamped(commands[kYaw] + trim_[2]);
        now.bank = DegToRad(state_.RollDeg());
        now.pitch = DegToRad(state_.PitchDeg());
        now.p = state_.angular_velocity.x;
        now.q = -state_.angular_velocity.y;
        now.r = -state_.angular_velocity.z;
        now.alpha = air_.alpha;
        now.beta = air_.beta;
        now.load_factor = state_.acceleration.z / kGravity;
        now.airspeed = air_.airspeed;
        now.dynamic_pressure = air_.dynamic_pressure;
        now.on_ground = wheels_down;
        now.g_min = -1e9;
        now.g_max = now.roll_rate_max = 1e9;
        for (const Limit& limit : extra.limits) {
            if (limit.name == "load_factor") {
                now.g_min = limit.min;
                now.g_max = limit.max;
            } else if (limit.name == "roll_rate_deg_s") {
                now.roll_rate_max = DegToRad(limit.max);
            }
        }
        return now;
    }

    FlightSensors Sense() const {
        FlightSensors now;
        now.position = state_.position;
        now.velocity = state_.velocity;
        now.heading = DegToRad(state_.HeadingDeg());
        now.pitch = DegToRad(state_.PitchDeg());
        now.bank = DegToRad(state_.RollDeg());
        now.p = state_.angular_velocity.x;
        now.q = -state_.angular_velocity.y;
        now.r = -state_.angular_velocity.z;
        now.alpha = air_.alpha;
        now.beta = air_.beta;
        now.airspeed = air_.calibrated_airspeed;
        now.true_airspeed = air_.airspeed;
        now.dynamic_pressure = air_.dynamic_pressure;
        now.mass = mass_.mass;
        now.height = height_;
        now.wheel_altitude = state_.position.z + WheelLevel();
        double pitch = 0, healthy = 0;
        for (std::size_t i = 0; i < model_->surfaces.size(); ++i) {
            const double part = std::abs(model_->surfaces[i].pitch);
            pitch += part;
            if (!stuck_[i]) healthy += part;
        }
        if (pitch > 0) now.pitch_authority = healthy / pitch;
        now.on_ground = state_.on_ground;
        now.engine_running = std::any_of(engines_.begin(), engines_.end(), [](const JetEngine& e) { return e.Running(); }) ||
                             std::any_of(propellers_.begin(), propellers_.end(), [](const PropellerEngine& e) { return e.Running(); });
        return now;
    }

    // Görev bilgisayarı kumandaları operatörün yerine üretir; el kipinde operatörünkini geçirir.
    const std::vector<double>& Computed(const std::vector<double>& pilot, double dt) {
        FlightOrders manual;
        manual.stick = {pilot[kPitch], pilot[kRoll], pilot[kYaw]};
        manual.throttle = pilot[kFirstThrottle];
        manual.brake = std::max(pilot[kBrakeLeft], pilot[kBrakeRight]);
        const FlightOrders orders = computer_->Step(Sense(), manual, dt);
        if (orders.gear && model_->gear_retractable && (*orders.gear || !state_.on_ground)) gear_down_ = *orders.gear;
        computed_ = pilot;
        computed_[kPitch] = orders.stick.pitch;
        computed_[kRoll] = orders.stick.roll;
        computed_[kYaw] = orders.stick.yaw;
        computed_[kBrakeLeft] = computed_[kBrakeRight] = orders.brake;
        for (std::size_t i = 0; i < EngineCount(); ++i) computed_[kFirstThrottle + i] = orders.throttle;
        return computed_;
    }

    double WheelLevel() const {
        double lowest = 0;
        for (const ContactModel& wheel : model_->wheels) lowest = std::min(lowest, wheel.contact.z);
        return lowest;
    }

    void MoveGear(double dt) {
        if (!model_->gear_retractable) return;
        const double step = dt / model_->gear_time;
        gear_ = std::clamp(gear_ + (gear_down_ ? step : -step), 0.0, 1.0);
        jsbsim_->SetGear(gear_);
    }

    void CollectIce(const Contributions& extra, const Environment& environment, const AirSample& outside, double dt) {
        const bool cold = outside.temperature < 273.15;
        const bool protected_now = extra.Supply("ice_protection") > 0;
        if (cold && environment.icing > 0 && !protected_now) ice_ += dt * environment.icing / model_->icing->build_time;
        else if (!cold || protected_now) ice_ -= dt / model_->icing->shed_time;
        ice_ = std::clamp(ice_, 0.0, 1.0);
        jsbsim_->SetIce(ice_);
    }

    // Yüzeyin istenen açısı; schedule'ın gecikmesi lagged_alpha_ içindedir.
    double Wanted(std::size_t i, const AxisCommands& axes, const AirSample& outside) const {
        const SurfaceModel& surface = model_->surfaces[i];
        double angle = axes.pitch * surface.pitch + axes.roll * surface.roll + axes.yaw * surface.yaw;
        angle += flaps_ * surface.flap;
        if (speedbrake_) angle += gear_ > 0 ? surface.speedbrake_gear : surface.speedbrake;
        if (surface.schedule) {
            const SurfaceModel::Schedule& s = *surface.schedule;
            angle += s.alpha_gain * (s.lead * RadToDeg(air_.alpha) + (1 - s.lead) * lagged_alpha_[i]) +
                     s.pressure_gain * air_.dynamic_pressure / outside.pressure + s.bias;
        }
        return std::clamp(angle, surface.min, surface.max);
    }

    void MoveSurfaces(const AxisCommands& axes, const AirSample& outside, double dt) {
        for (std::size_t i = 0; i < surfaces_.size(); ++i) {
            const SurfaceModel& surface = model_->surfaces[i];
            if (surface.schedule) lagged_alpha_[i] += (RadToDeg(air_.alpha) - lagged_alpha_[i]) * (1 - std::exp(-surface.schedule->pole * dt));
            if (stuck_[i]) continue;
            const double gap = Wanted(i, axes, outside) - surfaces_[i];
            const double step = surface.lag > 0 ? gap * (1 - std::exp(-dt / surface.lag)) : gap;
            surfaces_[i] += std::clamp(step, -surface.rate * dt, surface.rate * dt);
            jsbsim_->SetSurface(i, surfaces_[i]);
        }
    }

    // Kütleyi, itkiyi ve ekipman yüklerini JSBSim'e yazar.
    void Load(const Contributions& extra) {
        Vec3 force = extra.force, moment = extra.moment;
        double spin = 0;
        for (std::size_t i = 0; i < engines_.size(); ++i) {
            const Vec3 thrust{engines_[i].Thrust(state_.position.z, air_.mach), 0, 0};
            force += thrust;
            moment += Cross(model_->engines[i].position, thrust);
            if (engines_[i].Running()) spin += model_->engines[i].engine.angular_momentum;
        }
        for (std::size_t i = 0; i < propellers_.size(); ++i) {
            const PropellerModel& propeller = propellers_[i].Propeller();
            const Vec3 thrust{propellers_[i].Thrust(), 0, 0};
            force += thrust;
            moment += Cross(model_->propellers[i].position, thrust);
            moment.x -= propeller.direction * propellers_[i].PropellerTorque();  // pervaneyi çeviren tork gövdeyi ters yöne yatırır
            spin += propeller.direction * propeller.inertia * propellers_[i].Spin();
        }
        moment -= Cross(state_.angular_velocity, Vec3{spin, 0, 0});
        jsbsim_->SetLoads(force, moment);
        SetMass(extra);
    }

    void SetMass(const Contributions& extra) {
        if (ice_ > 0) {
            Contributions iced = extra;
            iced.AddMass(ice_ * model_->icing->mass, model_->hull.cg);
            mass_ = model_->hull.With(iced, fuel_);
        } else {
            mass_ = model_->hull.With(extra, fuel_);
        }
        jsbsim_->SetMass(mass_);
    }

    void ReadState(const Environment& environment) {
        state_.position = jsbsim_->Position();
        state_.orientation = jsbsim_->Orientation();
        state_.velocity = jsbsim_->Velocity();
        state_.angular_velocity = jsbsim_->BodyRates();
        state_.acceleration = jsbsim_->FeltAcceleration();
        state_.on_ground = jsbsim_->OnGround();
        air_ = jsbsim_->Air();
        height_ = state_.position.z + WheelLevel() - environment.terrain->Sample(state_.position.x, state_.position.y).height;
    }

    // Başlangıç: yere yakınsa tekerleklerin üstünde, değilse düz uçuş dengesinde.
    void Begin(const Contributions& extra, const Environment& environment) {
        jsbsim_->SetEnvironment(environment, start_.position.z);
        std::fill(surfaces_.begin(), surfaces_.end(), 0.0);
        std::fill(lagged_alpha_.begin(), lagged_alpha_.end(), 0.0);
        throttle_.assign(EngineCount(), 0.0);
        for (JetEngine& engine : engines_) engine.Reset(start_.engine_on, 0);
        const AirSample outside = environment.AirAt(start_.position.z);
        for (PropellerEngine& engine : propellers_) engine.Reset(start_.engine_on, 0, start_.speed, outside.density, start_.position.z);
        if (model_->icing) jsbsim_->SetIce(0);
        SetMass(extra);
        air_ = {};
        air_.airspeed = start_.speed;
        rolled_ = trim_throttle_ = steering_ = 0;
        jsbsim_->SetSteering(0);
        jsbsim_->SetBrakes(0, 0);

        const GroundSample ground = environment.terrain->Sample(start_.position.x, start_.position.y);
        const GroundRest rest = RestOn(model_->wheels, mass_);
        AxisCommands trim;
        const bool on_wheels = start_.position.z - ground.height < rest.height + kGroundClearance;
        // Denge ilk adımda yeniden kurulurken arada verilen takım komutu korunur.
        if (!starting_) gear_down_ = on_wheels || !model_->gear_retractable || start_.speed <= 0;
        gear_ = gear_down_ ? 1 : 0;
        jsbsim_->SetGear(gear_);
        if (on_wheels) {
            const Mat3 slope = OrientationFrom(start_.heading_deg, ground.normal).ToMatrix();
            const Vec3 forward{slope.m[0][0], slope.m[1][0], slope.m[2][0]};
            Place(Vec3{start_.position.x, start_.position.y, ground.height} + ground.normal * rest.height,
                  Pitched(slope, rest.pitch), forward * start_.speed, trim, extra, environment);
            trimmed_ = true;
        } else {
            trim = Trim(extra, environment);
        }
        law_->Reset(trim);
        ReadState(environment);
        if (!computer_) return;
        if (!starting_) computer_->Reset(Sense(), trim_throttle_);
        else computer_->Settle(Sense(), trim_throttle_);  // arada verilen komutlar kalır
    }

    // Verilen duruşta yüzeyler denge konumundayken kuvvetleri hesaplatır.
    void Place(const Vec3& position, const Quat& orientation, const Vec3& velocity, const AxisCommands& axes, const Contributions& extra,
               const Environment& environment) {
        const AirSample outside = environment.AirAt(position.z);
        const Vec3 relative = orientation.ToMatrix().Transposed() * (velocity - environment.wind);
        const double speed = Norm(relative);
        air_.alpha = speed > 0.1 ? std::atan2(-relative.z, relative.x) : 0;
        air_.airspeed = speed;
        air_.dynamic_pressure = 0.5 * outside.density * speed * speed;
        air_.mach = speed / outside.sound_speed;
        for (std::size_t i = 0; i < surfaces_.size(); ++i) {
            lagged_alpha_[i] = RadToDeg(air_.alpha);
            surfaces_[i] = Wanted(i, axes, outside);
            jsbsim_->SetSurface(i, surfaces_[i]);
        }
        state_.position = position;
        state_.angular_velocity = {};
        // Başlangıçta ekipmanın sürüklemesi henüz bilinmez (ilk adımda extra ile gelir).
        Load(extra);
        jsbsim_->Place(position, orientation, velocity, {});
    }

    // Kanatlar yatay, sabit hız. Bilinmeyenler: hücum açısı, burun komutu ve itki; motor çalışmıyorsa itki yerine alçalma açısı.
    AxisCommands Trim(const Contributions& extra, const Environment& environment) {
        const Mat3 level = OrientationFrom(start_.heading_deg, {0, 0, 1}).ToMatrix();
        const bool powered = start_.engine_on && EngineCount() > 0;
        const AirSample outside = environment.AirAt(start_.position.z);
        const Vec3 ahead{level.m[0][0], level.m[1][0], 0};
        double x[3] = {DegToRad(5), 0, powered ? 0.2 : DegToRad(-5)};
        double thrust_scale = 0;
        const auto residual = [&](const double* v, double* f) {
            const double climb = powered ? 0 : v[2];
            if (powered) {
                thrust_scale = v[2] * mass_.mass * kGravity / static_cast<double>(EngineCount());
                for (JetEngine& engine : engines_)
                    engine.Reset(true, engine.Model().PowerFor(thrust_scale, start_.position.z, air_.mach));
                for (PropellerEngine& engine : propellers_)
                    engine.Reset(true, engine.ThrottleFor(thrust_scale, Inflow(), outside.density, start_.position.z, kTrimThrottle), Inflow(),
                                 outside.density, start_.position.z);
            }
            AxisCommands axes;
            axes.pitch = v[1];
            const Vec3 velocity = ahead * (start_.speed * std::cos(climb)) + Vec3{0, 0, start_.speed * std::sin(climb)};
            Place(start_.position, Pitched(level, v[0] + climb), velocity, axes, extra, environment);
            const Vec3 felt = jsbsim_->Orientation().ToMatrix() * jsbsim_->FeltAcceleration();
            f[0] = Dot(felt, ahead) / kGravity;
            f[1] = felt.z / kGravity - 1;
            f[2] = -jsbsim_->AngularAcceleration().y;
        };

        double f[3];
        residual(x, f);
        const double low[3] = {DegToRad(-15), -1, powered ? -0.2 : DegToRad(-80)};
        double high[3] = {model_->alpha_max, 1, powered ? 3.0 : DegToRad(20)};
        double reachable = 0;  // motorun verebildiği görülen itki
        const double probe[3] = {1e-3, 1e-3, 1e-3};
        for (int iteration = 0; iteration < 25 && Size(f) > 1e-6; ++iteration) {
            Mat3 slope;
            for (int j = 0; j < 3; ++j) {
                double y[3] = {x[0], x[1], x[2]}, g[3];
                y[j] += probe[j];
                residual(y, g);
                for (int i = 0; i < 3; ++i) slope.m[i][j] = (g[i] - f[i]) / probe[j];
            }
            if (powered && slope.m[0][2] == 0 && slope.m[1][2] == 0 && x[2] <= 1e-3) {  // adım rölantinin altına düştü: gaz yeniden açılır
                x[2] = std::min(0.1, high[2] / 2);
                residual(x, f);
                continue;
            }
            if (powered && slope.m[0][2] == 0 && slope.m[1][2] == 0 && x[2] > 1e-3) {  // tahmin motorun verebileceğinden büyük
                high[2] = x[2];
                x[2] = (x[2] + reachable) / 2;
                residual(x, f);
                continue;
            }
            reachable = x[2];
            const Vec3 step = slope.Inverted() * Vec3{f[0], f[1], f[2]};
            if (!std::isfinite(Norm(step))) break;
            const double steps[3] = {std::clamp(step.x, -0.1, 0.1), std::clamp(step.y, -0.5, 0.5), std::clamp(step.z, -0.3, 0.3)};
            for (int i = 0; i < 3; ++i) x[i] = std::clamp(x[i] - steps[i], low[i], high[i]);
            residual(x, f);
        }
        trimmed_ = Size(f) < 1e-3;
        if (powered && !engines_.empty()) {
            const JetEngineModel& engine = engines_.front().Model();
            trim_throttle_ = engines_.front().Power() / engine.PowerFromThrottle(1);
        } else if (powered) {
            trim_throttle_ = propellers_.front().PowerShare();
            if (trim_throttle_ > 1) trimmed_ = false;  // motorun gücü bu koşula yetmiyor
        }
        AxisCommands axes;
        axes.pitch = x[1];
        return axes;
    }
    static double Size(const double* f) { return std::abs(f[0]) + std::abs(f[1]) + std::abs(f[2]); }

    std::shared_ptr<const FixedWingModel> model_;
    std::unique_ptr<ControlLaw> law_;
    std::optional<FlightComputer> computer_;
    std::vector<double> computed_;
    std::unique_ptr<JsbsimAircraft> jsbsim_;
    std::vector<JetEngine> engines_;
    std::vector<PropellerEngine> propellers_;
    std::vector<bool> stuck_;           // arızalı yüzeyler
    double ice_ = 0;                    // 0-1
    std::vector<double> surfaces_;      // derece
    std::vector<double> lagged_alpha_;  // derece
    std::vector<double> throttle_;
    State state_;
    AirData air_;
    MassProperties mass_;
    StartState start_;
    double fuel_ = 0;      // kg
    double gear_ = 1;      // 0 kapalı, 1 açık
    double height_ = 0;    // m, tekerleklerin yerden yüksekliği
    double steering_ = 0;  // -1…+1, sağa artı
    double rolled_ = 0;    // m
    double flaps_ = 0;     // 0-1, kolun konumu
    double trim_[3] = {};
    double trim_throttle_ = 0;
    bool gear_down_ = true, speedbrake_ = false, parking_brake_ = false, steering_on_ = true;
    bool trimmed_ = false, starting_ = false;
};

REGISTER_MOTION("fixed_wing", FixedWingMotion);

}  // namespace

void LinkFixedWingMotion() {}

}  // namespace simcore
