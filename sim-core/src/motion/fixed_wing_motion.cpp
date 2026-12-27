// Sabit kanatlı uçak: JSBSim'in hareket denklemleri, burada kumanda kanunu, eyleyiciler, motor, yakıt ve kütle
// (Design.md 6). Uçak adı içermez; bütün farklar veridedir.
#include <algorithm>
#include <cmath>
#include <memory>
#include <string>
#include <vector>

#include "control_law.h"
#include "fixed_wing_model.h"
#include "simcore/motion_model.h"

namespace simcore {
namespace {

constexpr double kStopped = 0.5;         // m/s; el freni bunun altında kabul edilir
constexpr double kGroundClearance = 0.5; // m; başlangıç bundan yakınsa uçak tekerleklerinin üstüne konur
constexpr double kGearWarningHeight = 300;  // m

enum Command { kPitch, kRoll, kYaw, kBrakeLeft, kBrakeRight, kFirstThrottle };

double Clamp01(double v) { return std::clamp(v, 0.0, 1.0); }

class FixedWingMotion : public MotionModel {
public:
    void Configure(const Definition& definition) override {
        model_ = definition.Compiled<FixedWingModel>();
        law_ = MakeControlLaw(definition);
        jsbsim_ = std::make_unique<JsbsimAircraft>(model_->file, model_->surface_names, model_->wheels.size());
        for (const EngineInstall& install : model_->engines) engines_.emplace_back(install.engine);
        surfaces_.resize(model_->surfaces.size());
        lagged_alpha_.resize(model_->surfaces.size());
    }

    void Reset(const StartState& start, const Environment& environment) override {
        start_ = start;
        fuel_ = model_->fuel_capacity * Clamp01(start.fuel_fraction);
        parking_brake_ = speedbrake_ = false;
        steering_on_ = true;
        trim_[0] = trim_[1] = trim_[2] = 0;
        Begin({}, environment);
        // Ekipman ve pilot bundan sonra yerleşir; denge ilk adımda onların kütlesiyle yeniden kurulur.
        starting_ = true;
    }

    void Step(const Contributions& extra, const std::vector<double>& commands, const Environment& environment, double dt) override {
        if (starting_) Begin(extra, environment);
        starting_ = false;

        jsbsim_->SetEnvironment(environment, state_.position.z);
        const AirSample outside = environment.AirAt(state_.position.z);
        const bool wheels_down = AnyWheelOnGround();
        MoveGear(dt);

        const AxisCommands axes = law_->Step(Condition(extra, commands, wheels_down), dt);
        MoveSurfaces(axes, outside, dt);

        for (std::size_t i = 0; i < engines_.size(); ++i) {
            throttle_[i] = commands[kFirstThrottle + i];
            engines_[i].Step(throttle_[i], fuel_ > 0, dt);
            fuel_ = std::max(0.0, fuel_ - engines_[i].FuelFlow(state_.position.z, air_.mach) * dt);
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
        for (std::size_t i = 0; i < engines_.size(); ++i) list.push_back({EngineControl("throttle", i), ControlType::Continuous, 0, 1, {}});
        for (std::size_t i = 0; i < engines_.size(); ++i) list.push_back({EngineControl("engine", i), ControlType::Switch, 0, 1, {}});
        if (model_->gear_retractable) list.push_back({"gear", ControlType::Switch, 0, 1, {}});
        if (HasSpeedbrake()) list.push_back({"speedbrake", ControlType::Switch, 0, 1, {}});
        for (const char* name : {"parking_brake", "nose_wheel_steering"}) list.push_back({name, ControlType::Switch, 0, 1, {}});
        for (const char* name : kTrimNames) list.push_back({name, ControlType::Switch, -1, 1, {}});
        return list;
    }

    CommandResult Handle(const ControlCommand& command) override {
        const bool on = command.value != 0;
        for (std::size_t i = 0; i < engines_.size(); ++i) {
            if (command.name != EngineControl("engine", i)) continue;
            if (!on) engines_[i].Cutoff();
            else if (fuel_ <= 0) return CommandResult::Reject("yakıt yok");
            else engines_[i].Start();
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
        add("fuel_flow", flow, "kg/s", Operator);
        add("gear_position", gear_, "", Operator);
        add("gear_down", gear_down_, "", Operator);
        add("speedbrake", speedbrake_, "", Operator);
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
            const WheelModel& wheel = model_->wheels[i];
            add("wheel." + wheel.name + ".travel", jsbsim_->WheelCompression(i), "m", Visual);  // yüksüz duruştan yukarı
            if (wheel.steer_max > 0) add("wheel." + wheel.name + ".steer", steering_ * wheel.steer_max, "rad", Visual);  // sağa artı
        }
    }

private:
    static constexpr const char* kTrimNames[] = {"pitch_trim", "roll_trim", "yaw_trim"};
    static double Clamped(double v) { return std::clamp(v, -1.0, 1.0); }

    std::string EngineControl(const char* name, std::size_t index) const {
        return engines_.size() == 1 ? name : std::string(name) + "_" + std::to_string(index + 1);
    }
    bool HasSpeedbrake() const {
        return std::any_of(model_->surfaces.begin(), model_->surfaces.end(), [](const SurfaceModel& s) { return s.speedbrake != 0; });
    }
    bool Idling() const {
        return std::all_of(engines_.begin(), engines_.end(), [](const JetEngine& e) { return e.Power() < 20; });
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
        for (const WheelModel& wheel : model_->wheels) largest = std::max(largest, wheel.steer_max);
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

    void MoveGear(double dt) {
        if (!model_->gear_retractable) return;
        const double step = dt / model_->gear_time;
        gear_ = std::clamp(gear_ + (gear_down_ ? step : -step), 0.0, 1.0);
        jsbsim_->SetGear(gear_);
    }

    // Yüzeyin istenen açısı; schedule'ın gecikmesi lagged_alpha_ içindedir.
    double Wanted(std::size_t i, const AxisCommands& axes, const AirSample& outside) const {
        const SurfaceModel& surface = model_->surfaces[i];
        double angle = axes.pitch * surface.pitch + axes.roll * surface.roll + axes.yaw * surface.yaw;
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
        moment -= Cross(state_.angular_velocity, Vec3{spin, 0, 0});
        jsbsim_->SetLoads(force, moment);
        SetMass(extra);
    }

    void SetMass(const Contributions& extra) {
        double mass = extra.mass;
        Vec3 moment = extra.mass_moment;
        Mat3 inertia = extra.inertia;
        model_->AddHull(mass, moment, inertia);
        for (const TankModel& tank : model_->tanks) {
            const double fuel = fuel_ * tank.capacity / model_->fuel_capacity;
            mass += fuel;
            moment += tank.position * fuel;
            const Vec3 s{tank.size.x * tank.size.x, tank.size.y * tank.size.y, tank.size.z * tank.size.z};
            inertia += PointInertia(fuel, tank.position) + Mat3::Diagonal(s.y + s.z, s.x + s.z, s.x + s.y) * (fuel / 12);
        }
        mass_.mass = mass;
        mass_.cg = moment * (1 / mass);
        mass_.inertia = inertia + PointInertia(mass, mass_.cg) * -1.0;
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
        double lowest = 0;
        for (const WheelModel& wheel : model_->wheels) lowest = std::min(lowest, wheel.contact.z);
        height_ = state_.position.z + lowest - environment.terrain->Sample(state_.position.x, state_.position.y).height;
    }

    // Başlangıç: yere yakınsa tekerleklerin üstünde, değilse düz uçuş dengesinde.
    void Begin(const Contributions& extra, const Environment& environment) {
        jsbsim_->SetEnvironment(environment, start_.position.z);
        std::fill(surfaces_.begin(), surfaces_.end(), 0.0);
        std::fill(lagged_alpha_.begin(), lagged_alpha_.end(), 0.0);
        throttle_.assign(engines_.size(), 0.0);
        for (JetEngine& engine : engines_) engine.Reset(start_.engine_on, 0);
        SetMass(extra);
        air_ = {};
        air_.airspeed = start_.speed;
        rolled_ = trim_throttle_ = steering_ = 0;
        jsbsim_->SetSteering(0);
        jsbsim_->SetBrakes(0, 0);

        const GroundSample ground = environment.terrain->Sample(start_.position.x, start_.position.y);
        double rest_height = 0;
        double rest_pitch = 0;
        RestOnWheels(rest_height, rest_pitch);
        AxisCommands trim;
        const bool on_wheels = start_.position.z - ground.height < rest_height + kGroundClearance;
        gear_down_ = on_wheels || !model_->gear_retractable || start_.speed <= 0;
        gear_ = gear_down_ ? 1 : 0;
        jsbsim_->SetGear(gear_);
        if (on_wheels) {
            const Mat3 slope = OrientationFrom(start_.heading_deg, ground.normal).ToMatrix();
            const Vec3 forward{slope.m[0][0], slope.m[1][0], slope.m[2][0]};
            Place(Vec3{start_.position.x, start_.position.y, ground.height} + ground.normal * rest_height,
                  Pitched(slope, rest_pitch), forward * start_.speed, trim, extra, environment);
            trimmed_ = true;
        } else {
            trim = Trim(extra, environment);
        }
        law_->Reset(trim);
        ReadState(environment);
    }

    static Quat Pitched(const Mat3& level, double angle) {
        const double c = std::cos(angle), s = std::sin(angle);
        Mat3 r;
        for (int i = 0; i < 3; ++i) {
            r.m[i][0] = c * level.m[i][0] + s * level.m[i][2];
            r.m[i][1] = level.m[i][1];
            r.m[i][2] = c * level.m[i][2] - s * level.m[i][0];
        }
        return Quat::FromMatrix(r);
    }

    // Yaylar ağırlığı ağırlık merkezinde dengeler: kuvvet ve moment için iki doğrusal denklem.
    void RestOnWheels(double& height, double& pitch) const {
        double k = 0, kx = 0, kxx = 0, kz = 0, kxz = 0;
        for (const WheelModel& w : model_->wheels) {
            k += w.stiffness;
            kx += w.stiffness * w.contact.x;
            kxx += w.stiffness * w.contact.x * w.contact.x;
            kz += w.stiffness * w.contact.z;
            kxz += w.stiffness * w.contact.x * w.contact.z;
        }
        // Çökme = -(h + z + θ·x). Σk·çökme = W, Σk·x·çökme = W·x_cg.
        const double weight = mass_.mass * kGravity;
        const double a = -weight - kz, b = -weight * mass_.cg.x - kxz, det = k * kxx - kx * kx;
        if (det <= 1e-6 * k * kxx) {
            height = a / k;
            pitch = 0;
            return;
        }
        height = (a * kxx - b * kx) / det;
        pitch = (k * b - kx * a) / det;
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
        const bool powered = start_.engine_on && !engines_.empty();
        const Vec3 ahead{level.m[0][0], level.m[1][0], 0};
        double x[3] = {DegToRad(5), 0, powered ? 0.2 : DegToRad(-5)};
        double thrust_scale = 0;
        const auto residual = [&](const double* v, double* f) {
            const double climb = powered ? 0 : v[2];
            if (powered) {
                thrust_scale = v[2] * mass_.mass * kGravity / static_cast<double>(engines_.size());
                for (JetEngine& engine : engines_)
                    engine.Reset(true, engine.Model().PowerFor(thrust_scale, start_.position.z, air_.mach));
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
        const double high[3] = {model_->alpha_max, 1, powered ? 3.0 : DegToRad(20)};
        const double probe[3] = {1e-3, 1e-3, 1e-3};
        for (int iteration = 0; iteration < 25 && Size(f) > 1e-6; ++iteration) {
            Mat3 slope;
            for (int j = 0; j < 3; ++j) {
                double y[3] = {x[0], x[1], x[2]}, g[3];
                y[j] += probe[j];
                residual(y, g);
                for (int i = 0; i < 3; ++i) slope.m[i][j] = (g[i] - f[i]) / probe[j];
            }
            const Vec3 step = slope.Inverted() * Vec3{f[0], f[1], f[2]};
            if (!std::isfinite(Norm(step))) break;
            const double steps[3] = {std::clamp(step.x, -0.1, 0.1), std::clamp(step.y, -0.5, 0.5), std::clamp(step.z, -0.3, 0.3)};
            for (int i = 0; i < 3; ++i) x[i] = std::clamp(x[i] - steps[i], low[i], high[i]);
            residual(x, f);
        }
        trimmed_ = Size(f) < 1e-3;
        if (powered) {
            const JetEngineModel& engine = engines_.front().Model();
            trim_throttle_ = engines_.front().Power() / engine.PowerFromThrottle(1);
        }
        AxisCommands axes;
        axes.pitch = x[1];
        return axes;
    }
    static double Size(const double* f) { return std::abs(f[0]) + std::abs(f[1]) + std::abs(f[2]); }

    std::shared_ptr<const FixedWingModel> model_;
    std::unique_ptr<ControlLaw> law_;
    std::unique_ptr<JsbsimAircraft> jsbsim_;
    std::vector<JetEngine> engines_;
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
    double trim_[3] = {};
    double trim_throttle_ = 0;
    bool gear_down_ = true, speedbrake_ = false, parking_brake_ = false, steering_on_ = true;
    bool trimmed_ = false, starting_ = false;
};

REGISTER_MOTION("fixed_wing", FixedWingMotion);

}  // namespace

void LinkFixedWingMotion() {}

}  // namespace simcore
