// Helikopter: JSBSim'in hareket denklemleri; burada rotorlar, aktarma, motorlar, kararlılık desteği, yakıt ve kütle
// (Design.md 11). Tür adı içermez; bütün farklar veridedir.
#include <algorithm>
#include <cmath>
#include <memory>
#include <string>
#include <vector>

#include "helicopter_model.h"
#include "simcore/motion_model.h"

namespace simcore {
namespace {

constexpr double kGroundClearance = 0.5;  // m; başlangıç bundan yakınsa helikopter kızağının üstüne konur
constexpr double kLoadFilter = 0.3;       // s; regülatörün rotor yükünü izleme gecikmesi

enum Command { kCollective, kCyclicPitch, kCyclicRoll, kPedal };

double Clamped(double v) { return std::clamp(v, -1.0, 1.0); }
double Follow(double value, double target, double lag, double dt) {
    return lag > 0 ? value + (target - value) * (1 - std::exp(-dt / lag)) : target;
}

class HelicopterMotion : public MotionModel {
public:
    void Configure(const Definition& definition) override {
        model_ = definition.Compiled<HelicopterModel>();
        jsbsim_ = std::make_unique<JsbsimAircraft>(model_->file, std::vector<std::string>{}, model_->contacts.size());
        for (const TurboshaftInstall& install : model_->engines) engines_.emplace_back(install.engine);
        if (model_->sas)
            for (const SasAxisModel* axis : {&model_->sas->pitch, &model_->sas->roll, &model_->sas->yaw}) sas_.emplace_back(*axis);
    }

    void Reset(const StartState& start, const Environment& environment) override {
        start_ = start;
        fuel_ = model_->hull.fuel_capacity * std::clamp(start.fuel_fraction, 0.0, 1.0);
        collective_held_ = true;
        Begin({}, environment);
        // Ekipman ve mürettebat bundan sonra yerleşir; denge ilk adımda onların kütlesiyle yeniden kurulur.
        starting_ = true;
    }

    void Step(const Contributions& extra, const std::vector<double>& commands, const Environment& environment, double dt) override {
        if (starting_) {
            Begin(extra, environment);
            starting_ = false;
        }
        const AirSample air = environment.AirAt(state_.position.z);
        jsbsim_->SetEnvironment(environment, state_.position.z);
        MoveControls(commands, dt);

        HelicopterFlow flow;
        flow.velocity = state_.orientation.ToMatrix().Transposed() * (state_.velocity - environment.wind);
        flow.rates = state_.angular_velocity;
        flow.hub_height = HubHeight(environment);
        flow.air = air;
        loads_ = model_->aero.Evaluate(flow, command_, rotor_, omega_);
        mast_bumping_ = Flap(rotor_.main, loads_.rotor.rate, dt);
        if (model_->aero.second) mast_bumping_ |= Flap(rotor_.second, loads_.second.rate, dt);
        const double inertia_torque = Drive(air, dt);

        Vec3 moment = loads_.moment + extra.moment;
        moment.z += model_->aero.TorqueReaction(loads_, inertia_torque);
        jsbsim_->SetLoads(loads_.force + extra.force, moment);
        SetMass(extra);
        UpdateLoadCheck(air);
        jsbsim_->Step(dt);
        ReadState(environment);
    }

    const State& GetState() const override { return state_; }
    CommandResult OnCommand(std::size_t index, double) override {
        if (index == kCollective) collective_held_ = false;
        return CommandResult::Accept();
    }

    // Rotorun aşağı akımı, diskin altında kalan noktada.
    Vec3 AirflowAt(const Vec3& point) const override {
        if (!model_) return {};
        double down = 0;
        const auto add = [&](const RotorModel& rotor, const RotorLoads& loads, const RotorState& state) {
            const Vec3 arm = point - rotor.position;
            // İz geriye yatınca nokta izin dışında kalabilir.
            const double back = -arm.z * std::tan(std::min(loads.wake_angle, 1.4));
            if (arm.z <= 0 && std::hypot(arm.x + back, arm.y) <= rotor.radius) down = std::hypot(down, state.inflow);  // çakışan izlerin momentumu toplanır
        };
        add(model_->aero.rotor, loads_.rotor, rotor_.main);
        if (const auto& second = model_->aero.second) add(second->rotor, loads_.second, rotor_.second);
        return {0, 0, -down};
    }

    ControlList Controls() const override {
        ControlList list = {{"collective", ControlType::Continuous, 0, 1, {}},      // yukarı artı
                            {"cyclic_pitch", ControlType::Continuous, -1, 1, {}},   // çekmek artı
                            {"cyclic_roll", ControlType::Continuous, -1, 1, {}},    // sağa artı
                            {"pedal", ControlType::Continuous, -1, 1, {}}};         // sağ pedal artı
        for (std::size_t i = 0; i < engines_.size(); ++i) list.push_back({EngineName("engine_lever", i), ControlType::Switch, 0, 2, {}});
        if (model_->sas) list.push_back({"sas", ControlType::Switch, 0, 1, {}});
        if (model_->drive.brake > 0) list.push_back({"rotor_brake", ControlType::Switch, 0, 1, {}});
        for (const char* name : kTrimNames) list.push_back({name, ControlType::Switch, -1, 1, {}});
        return list;
    }

    CommandResult Handle(const ControlCommand& command) override {
        for (std::size_t i = 0; i < engines_.size(); ++i) {
            if (command.name != EngineName("engine_lever", i)) continue;
            if (command.value != 0 && command.value != 1 && command.value != 2)
                return CommandResult::Reject("motor kolu 0 (kapalı), 1 (rölanti) veya 2 (uçuş) olur");
            if (command.value != 0 && fuel_ <= 0) return CommandResult::Reject("yakıt yok");
            engines_[i].SetLever(static_cast<EngineLever>(static_cast<int>(command.value)));
            return CommandResult::Accept();
        }
        if (command.name == "sas" && model_->sas) {
            const bool on = command.value != 0;
            if (on && !sas_on_) ResetSas();
            sas_on_ = on;
            return CommandResult::Accept();
        }
        if (command.name == "rotor_brake" && model_->drive.brake > 0) {
            for (const Turboshaft& engine : engines_)
                if (command.value != 0 && engine.Lever() == EngineLever::Flight) return CommandResult::Reject("motor uçuş konumundayken rotor freni çekilmez");
            rotor_brake_ = command.value != 0;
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
        const RotorModel& rotor = model_->aero.rotor;
        const double speed = omega_ / rotor.speed;
        add("indicated_airspeed", air_.calibrated_airspeed, "m/s", Operator);
        add("altitude", state_.position.z, "m", Operator);
        add("radar_altitude", height_, "m", Operator);  // kızak hizasından
        add("vertical_speed", state_.velocity.z, "m/s", Operator);
        add("heading", state_.HeadingDeg(), "deg", Operator);
        add("pitch", state_.PitchDeg(), "deg", Operator);
        add("roll", state_.RollDeg(), "deg", Operator);
        add("load_factor", state_.acceleration.z / kGravity, "g", Operator);
        add("rotor_speed", 100 * speed, "%", Operator);
        add("torque", 100 * torque_, "%", Operator);
        add("fuel", fuel_, "kg", Operator);
        double flow = 0;
        for (std::size_t i = 0; i < engines_.size(); ++i) {
            const Turboshaft& engine = engines_[i];
            add(EngineName("engine_running", i), engine.Running(), "", Operator);
            add(EngineName("engine_starting", i), engine.Starting(), "", Operator);
            add(EngineName("engine_lever", i), static_cast<double>(engine.Lever()), "", Operator);
            add(EngineName("engine_power", i), engine.Power(), "W", Instructor);
            flow += engine.FuelFlow(outside_);
        }
        add("fuel_flow", flow, "kg/s", Operator);
        add("sas", sas_on_, "", Operator);
        if (model_->drive.brake > 0) add("rotor_brake", rotor_brake_, "", Operator);
        add("collective_position", collective_, "", Operator);
        add("cyclic_pitch_position", stick_[0], "", Operator);
        add("cyclic_roll_position", stick_[1], "", Operator);
        add("pedal_position", stick_[2], "", Operator);
        const bool turning = omega_ > 0.5 * rotor.speed;
        add("warning_rotor_low", (turning || !state_.on_ground) && speed < model_->rotor_low, "", Operator);
        add("warning_rotor_high", speed > model_->rotor_high, "", Operator);
        add("warning_torque", torque_ > 1, "", Operator);
        add("warning_load", !load_check_.within_limits, "", Operator);
        add("hover_power_margin", 100 * load_check_.power_margin, "%", Operator);    // bu yükle, yer etkisi dışında askıda
        add("hover_cyclic_margin", 100 * load_check_.cyclic_margin, "%", Operator);
        add("warning_speed", air_.calibrated_airspeed > model_->max_speed, "", Operator);

        add("airspeed", air_.airspeed, "m/s", Instructor);
        add("beta", RadToDeg(air_.beta), "deg", Instructor);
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
        add("trimmed", trimmed_, "", Instructor);  // başlangıç koşulunda denge bulundu mu
        add("rotor_thrust", loads_.rotor.force.z + loads_.second.force.z, "N", Instructor);
        add("rotor_power", loads_.Torque() * omega_, "W", Instructor);
        if (!model_->aero.second) {
            add("tail_rotor_thrust", loads_.tail.thrust, "N", Instructor);
            add("tail_rotor_power", loads_.tail.power, "W", Instructor);
        }
        add("shaft_power", power_, "W", Instructor);  // motorların toplamı
        add("induced_velocity", rotor_.main.inflow, "m/s", Instructor);
        add("blade_stall", loads_.rotor.stalled, "", Instructor);
        add("vortex_ring", loads_.rotor.vortex, "", Instructor);
        add("mast_bumping", mast_bumping_, "", Instructor);
        add("structure_contact", jsbsim_->StructureOnGround(), "", Instructor);

        add("rotor.main.angle", azimuth_, "deg", Visual);   // kuyruktan, dönüş yönünde
        add("rotor.main.speed", RadToDeg(omega_), "deg/s", Visual);
        add("rotor.main.aft", RadToDeg(rotor_.main.aft), "deg", Visual);
        add("rotor.main.right", RadToDeg(rotor_.main.right), "deg", Visual);
        add("rotor.main.collective", RadToDeg(command_.rotor.collective), "deg", Visual);
        if (model_->aero.second) {
            add("rotor.second.angle", azimuth_, "deg", Visual);
            add("rotor.second.speed", RadToDeg(omega_), "deg/s", Visual);
            add("rotor.second.aft", RadToDeg(rotor_.second.aft), "deg", Visual);
            add("rotor.second.right", RadToDeg(rotor_.second.right), "deg", Visual);
        } else {
            add("rotor.tail.angle", tail_azimuth_, "deg", Visual);
            add("rotor.tail.speed", RadToDeg(omega_ * model_->aero.tail.gear_ratio), "deg/s", Visual);
            add("rotor.tail.pitch", RadToDeg(command_.tail), "deg", Visual);
        }
        for (const TailSurface& s : model_->aero.surfaces)
            if (!s.incidence_by_cyclic.empty()) add("surface." + s.name, RadToDeg(model_->aero.Incidence(s, command_.cyclic_travel)), "deg", Visual);
        for (std::size_t i = 0; i < model_->contacts.size(); ++i)
            add((i < model_->wheel_count ? "wheel." : "skid.") + model_->contacts[i].name + ".travel", jsbsim_->WheelCompression(i), "m", Visual);
    }

private:
    static constexpr const char* kTrimNames[] = {"cyclic_pitch_trim", "cyclic_roll_trim", "pedal_trim"};

    std::string EngineName(const char* name, std::size_t index) const {
        return engines_.size() == 1 ? name : std::string(name) + "_" + std::to_string(index + 1);
    }
    double HubHeight(const Environment& environment) const {
        const Vec3 hub = state_.position + state_.orientation.ToMatrix() * model_->aero.rotor.position;
        return hub.z - environment.terrain->Sample(hub.x, hub.y).height;
    }

    void ResetSas() {
        sas_[0].Reset(-50 * stick_[0], -RadToDeg(state_.angular_velocity.y));
        sas_[1].Reset(50 * stick_[1], RadToDeg(state_.angular_velocity.x));
        sas_[2].Reset(-50 * stick_[2], -RadToDeg(state_.angular_velocity.z));
    }

    void MoveControls(const std::vector<double>& commands, double dt) {
        if (!collective_held_) collective_ = commands[kCollective];
        for (int i = 0; i < 3; ++i) stick_[i] = Clamped(commands[kCyclicPitch + i] + trim_[i]);

        const ControlRig& rig = model_->rig;
        double forward = rig.forward.At(-stick_[0]), right = rig.right.At(stick_[1]), tail = rig.tail.At(stick_[2]);
        if (model_->sas) {
            const auto reach = [&](const Travel& t) { return RadToDeg(std::abs(t.high - t.low)) * model_->sas->authority; };
            const double pitch_out = sas_[0].Step(-50 * stick_[0], -RadToDeg(state_.angular_velocity.y), reach(rig.forward), dt);
            const double roll_out = sas_[1].Step(50 * stick_[1], RadToDeg(state_.angular_velocity.x), reach(rig.right), dt);
            const double yaw_out = sas_[2].Step(-50 * stick_[2], -RadToDeg(state_.angular_velocity.z), reach(rig.tail), dt);
            if (sas_on_) {
                forward += DegToRad(pitch_out);
                right += DegToRad(roll_out);
                tail += rig.tail.low > rig.tail.high ? DegToRad(yaw_out) : -DegToRad(yaw_out);  // sol pedal hangi uçtaysa
            }
        }
        command_.rotor.collective = Follow(command_.rotor.collective, rig.collective.At(2 * collective_ - 1), rig.collective_lag, dt);
        command_.rotor.forward = Follow(command_.rotor.forward, rig.forward.Clamp(forward), rig.cyclic_lag, dt);
        command_.rotor.right = Follow(command_.rotor.right, rig.right.Clamp(right), rig.cyclic_lag, dt);
        command_.tail = Follow(command_.tail, rig.tail.Clamp(tail), rig.tail_lag, dt);
        command_.cyclic_travel = rig.forward.PositionOf(command_.rotor.forward);
    }

    // Diskin eğimi ve aşağı akımı ilerler; göbek durdurucusuna dayanınca true.
    bool Flap(RotorState& rotor, const RotorState& rate, double dt) const {
        rotor.aft += rate.aft * dt;
        rotor.right += rate.right * dt;
        rotor.inflow += rate.inflow * dt;
        const double flapping = std::hypot(rotor.aft, rotor.right), stop = model_->aero.rotor.flap_stop;
        if (flapping < stop) return false;
        rotor.aft *= stop / flapping;
        rotor.right *= stop / flapping;
        return true;
    }

    // Regülatör, motorlar, kavrama ve rotor devri. Bir rotorun pallerini hızlandıran torku döndürür.
    double Drive(const AirSample& air, double dt) {
        const DriveModel& drive = model_->drive;
        const double rated = model_->aero.rotor.speed;
        load_ = Follow(load_, std::max(0.0, PowerRequired(*model_, loads_, omega_)), kLoadFilter, dt);
        std::size_t flying = 0;
        for (const Turboshaft& engine : engines_) flying += engine.Running() && engine.Lever() == EngineLever::Flight;
        power_ = 0;
        for (Turboshaft& engine : engines_) {
            // Uçuş konumundaki motorlar yükü paylaşır; rölantideki yalnızca kendi devrinin altında güç verir.
            const bool flight = engine.Running() && engine.Lever() == EngineLever::Flight;
            const double wanted = flight ? rated : engine.Model().idle_speed * rated;
            const double share = flight ? load_ / static_cast<double>(flying) : flying == 0 ? load_ : 0;
            engine.Step(share + drive.governor_gain * (wanted - omega_), fuel_ > 0, air, dt);
            power_ += engine.Power();
            fuel_ = std::max(0.0, fuel_ - engine.FuelFlow(air) * dt);
        }
        const double turning = std::max(omega_, 0.3 * rated);
        const double driving = power_ * (1 - drive.loss) / turning;
        const double tail = (loads_.tail.power + (omega_ > 1 ? drive.accessory : 0)) / turning;
        const double blades = model_->aero.BladeInertia();
        const double brake = rotor_brake_ ? drive.brake : 0;
        const double acceleration = (driving - loads_.Torque() - tail - brake) / (blades * (model_->aero.second ? 2 : 1) + drive.inertia);
        const double before = omega_;
        omega_ = std::max(0.0, omega_ + acceleration * dt);
        torque_ = power_ / turning / (drive.limit / rated);
        azimuth_ = std::fmod(azimuth_ + RadToDeg(omega_ * dt), 360.0);
        tail_azimuth_ = std::fmod(tail_azimuth_ + RadToDeg(omega_ * model_->aero.tail.gear_ratio * dt), 360.0);
        return blades * (omega_ - before) / dt;
    }

    void SetMass(const Contributions& extra) {
        mass_ = model_->hull.With(extra, fuel_);
        jsbsim_->SetMass(mass_);
    }
    // Yük değişince yeniden hesaplanır; yakıt azaldıkça da birkaç kiloda bir.
    void UpdateLoadCheck(const AirSample& air) {
        if (std::abs(mass_.mass - checked_.mass) < 5 && Norm(mass_.cg - checked_.cg) < 0.005) return;
        checked_ = mass_;
        load_check_ = CheckLoad(*model_, mass_, air);
    }

    void ReadState(const Environment& environment) {
        state_.position = jsbsim_->Position();
        state_.orientation = jsbsim_->Orientation();
        state_.velocity = jsbsim_->Velocity();
        state_.angular_velocity = jsbsim_->BodyRates();
        state_.acceleration = jsbsim_->FeltAcceleration();
        state_.on_ground = jsbsim_->OnGround();
        air_ = jsbsim_->Air();
        outside_ = environment.AirAt(state_.position.z);
        height_ = state_.position.z + LowestContact() - environment.terrain->Sample(state_.position.x, state_.position.y).height;
    }
    double LowestContact() const {
        double lowest = 0;
        for (const ContactModel& c : model_->contacts) lowest = std::min(lowest, c.contact.z);
        return lowest;
    }

    // Başlangıç: yere yakınsa kızağın üstünde ve kolektif aşağıda, değilse düz uçuş dengesinde.
    void Begin(const Contributions& extra, const Environment& environment) {
        jsbsim_->SetEnvironment(environment, start_.position.z);
        jsbsim_->SetGear(1);
        SetMass(extra);
        checked_ = {};
        const RotorModel& main = model_->aero.rotor;
        const AirSample air = environment.AirAt(start_.position.z);
        const GroundSample ground = environment.terrain->Sample(start_.position.x, start_.position.y);
        const GroundRest rest = RestOn(model_->contacts, mass_);

        loads_ = {};
        rotor_ = {};
        command_ = {};
        collective_ = trim_[0] = trim_[1] = trim_[2] = stick_[0] = stick_[1] = stick_[2] = 0;
        azimuth_ = tail_azimuth_ = torque_ = power_ = load_ = 0;
        mast_bumping_ = false;
        rotor_brake_ = false;
        sas_on_ = start_.engine_on && model_->sas.has_value();
        omega_ = start_.engine_on ? main.speed : 0;

        Vec3 position = start_.position, velocity;
        Quat orientation;
        if (start_.position.z - ground.height < rest.height + kGroundClearance) {
            const Mat3 slope = OrientationFrom(start_.heading_deg, ground.normal).ToMatrix();
            position = Vec3{start_.position.x, start_.position.y, ground.height} + ground.normal * rest.height;
            orientation = Pitched(slope, rest.pitch);
            velocity = Vec3{slope.m[0][0], slope.m[1][0], slope.m[2][0]} * start_.speed;
            trimmed_ = true;
            command_.rotor = {model_->rig.collective.At(-1), model_->rig.forward.At(0), model_->rig.right.At(0)};
            command_.tail = model_->rig.tail.At(0);
        } else {
            // Havada motor kapalı başlansa da rotor döner; pilot kolektifi indirip motorsuz alçalmaya geçer.
            omega_ = main.speed;
            const Mat3 level = OrientationFrom(start_.heading_deg, {0, 0, 1}).ToMatrix();
            // Rüzgâr denge aranırken yok sayılır; ilk saniyelerde helikopter ona uyar.
            const HelicopterTrim trim = FindTrim(*model_, mass_, air, start_.speed, 0, start_.position.z - ground.height, extra.force, extra.moment);
            trimmed_ = trim.converged;
            command_ = trim.command;
            rotor_ = trim.rotor;
            load_ = trim.power;
            collective_ = std::clamp(0.5 + 0.5 * model_->rig.collective.PositionOf(command_.rotor.collective), 0.0, 1.0);
            trim_[0] = Clamped(-model_->rig.forward.PositionOf(command_.rotor.forward));
            trim_[1] = Clamped(model_->rig.right.PositionOf(command_.rotor.right));
            trim_[2] = Clamped(model_->rig.tail.PositionOf(command_.tail));
            std::copy(trim_, trim_ + 3, stick_);
            const Mat3 pitched = Pitched(level, trim.pitch).ToMatrix();
            const double c = std::cos(trim.roll), s = std::sin(trim.roll);
            Mat3 banked;
            for (int i = 0; i < 3; ++i) {
                banked.m[i][0] = pitched.m[i][0];
                banked.m[i][1] = c * pitched.m[i][1] + s * pitched.m[i][2];
                banked.m[i][2] = c * pitched.m[i][2] - s * pitched.m[i][1];
            }
            orientation = Quat::FromMatrix(banked);
            velocity = Vec3{level.m[0][0], level.m[1][0], 0} * start_.speed;
        }
        for (Turboshaft& engine : engines_) engine.Reset(start_.engine_on, load_ / static_cast<double>(engines_.size()));
        power_ = start_.engine_on ? load_ : 0;
        jsbsim_->SetLoads({}, {});
        jsbsim_->Place(position, orientation, velocity, {});
        ReadState(environment);
        if (model_->sas) ResetSas();
    }

    std::shared_ptr<const HelicopterModel> model_;
    std::unique_ptr<JsbsimAircraft> jsbsim_;
    std::vector<Turboshaft> engines_;
    std::vector<SasAxis> sas_;  // yunuslama, yatış, sapma
    State state_;
    AirData air_;
    AirSample outside_;
    MassProperties mass_, checked_;
    LoadCheck load_check_;
    StartState start_;
    HelicopterCommand command_;
    HelicopterLoads loads_;
    RotorStates rotor_;
    double omega_ = 0;       // rad/s
    double azimuth_ = 0, tail_azimuth_ = 0;  // °
    double fuel_ = 0;        // kg
    double height_ = 0;      // m, kızağın yerden yüksekliği
    double load_ = 0;        // W, süzülmüş rotor yükü
    double power_ = 0;       // W, motorların toplamı
    double torque_ = 0;      // aktarma sınırına oranı
    double collective_ = 0;
    double stick_[3] = {}, trim_[3] = {};  // yunuslama (çekmek artı), yatış, pedal
    bool collective_held_ = false;  // pilot kolu oynatana kadar başlangıç konumunda kalır
    bool sas_on_ = false, rotor_brake_ = false, mast_bumping_ = false, trimmed_ = false, starting_ = false;
};

REGISTER_MOTION("helicopter", HelicopterMotion);

}  // namespace

void LinkHelicopterMotion() {}

}  // namespace simcore
