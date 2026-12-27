// Çok rotorlu araç: JSBSim'in hareket denklemleri; burada rotorlar, motorlar, pilin yükü ve uçuş kontrolcüsü
// (Design.md 12). Tür adı ve rotor sayısı içermez; bütün farklar veridedir.
#include <algorithm>
#include <array>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include "airframe.h"
#include "multirotor_controller.h"
#include "multirotor_forces.h"
#include "simcore/motion_model.h"

namespace simcore {
namespace {

constexpr int kBodySteps = 2;    // dünya adımı başına: 240 Hz
constexpr int kMotorSteps = 4;   // gövde adımı başına: 960 Hz
constexpr double kGroundClearance = 0.3;  // m; başlangıç bundan yakınsa drone ayaklarının üstüne konur
constexpr double kPowerFilter = 5;        // s; kalan süre hesabındaki güç ortalaması
constexpr double kTurnStep = 0.06;        // rad
constexpr double kCrashHeight = 0.6, kCrashSpeed = 4;  // m, m/s
constexpr double kNoticeTime = 0.1;       // s; duran motorun anlaşılması
constexpr double kMostBraking = 8;        // A; yavaşlayan motorun sürücüye verdiği en büyük akım

using Matrix4 = std::array<std::array<double, 4>, 4>;

// Simetrik ve pozitif belirli 4x4; tekilse false.
bool Invert(Matrix4 a, Matrix4& out) {
    out = {};
    for (int i = 0; i < 4; ++i) out[i][i] = 1;
    for (int col = 0; col < 4; ++col) {
        int pivot = col;
        for (int row = col + 1; row < 4; ++row)
            if (std::abs(a[row][col]) > std::abs(a[pivot][col])) pivot = row;
        if (std::abs(a[pivot][col]) < 1e-12) return false;
        std::swap(a[pivot], a[col]);
        std::swap(out[pivot], out[col]);
        const double scale = 1 / a[col][col];
        for (int k = 0; k < 4; ++k) { a[col][k] *= scale; out[col][k] *= scale; }
        for (int row = 0; row < 4; ++row) {
            if (row == col) continue;
            const double f = a[row][col];
            for (int k = 0; k < 4; ++k) { a[row][k] -= f * a[col][k]; out[row][k] -= f * out[col][k]; }
        }
    }
    return true;
}

struct MultirotorModel {
    explicit MultirotorModel(const Definition& d)
        : hull(d), aero(d), electronics(d.Number("electronics_w")), idle(d.Number("idle_rpm") * 2 * kPi / 60), driver_gain(d.Number("controller.motor")), file(d) {
        const Definition& gear = d.Part("gear", d.At("gear"));
        for (const char* kind : {"wheels", "skids"})
            for (const Json& c : gear.At(kind)) contacts.push_back({c.at("name"), Definition::ToVec3(c.at("at_m")), c.at("spring_n_per_m"), 0});
        if (contacts.size() < 3) throw std::runtime_error("gear: dronun en az üç ayağı olmalı");
    }
    HullModel hull;
    MultirotorAero aero;
    std::vector<ContactModel> contacts;
    double electronics = 0;   // W, dronun kendi elektroniği
    double idle = 0;          // rad/s
    double driver_gain = 0;   // devir hatasının sürücü gerilimine etkisi
    JsbsimFile file;
};

// İstenen toplam itki ve momenti rotorlara dağıtır. Yalnızca rotor listesinden kurulur.
class Mixer {
public:
    // lost: çalışmayan rotorlar. Kalanlar dört ekseni birden veremiyorsa false döner ve dağıtım değişmez.
    bool Build(const MultirotorAero& aero, const Vec3& cg, const std::vector<bool>& lost) {
        cg_ = cg;
        std::vector<std::array<double, 4>> rows;
        for (std::size_t i = 0; i < aero.rotors.size(); ++i) {
            const RotorInstall& r = aero.rotors[i];
            if (lost[i]) rows.push_back({});
            else rows.push_back({1, r.at.y - cg.y, -(r.at.x - cg.x), -r.spin * r.torque_arm});
        }
        // Satırlar farklı birimde; ölçekleme tekillik denetimini anlamlı kılar.
        double scale[4] = {};
        for (const auto& row : rows)
            for (int k = 0; k < 4; ++k) scale[k] += row[k] * row[k];
        for (double& s : scale) s = s > 0 ? 1 / std::sqrt(s) : 0;
        Matrix4 gram{}, inverse{};
        for (const auto& row : rows)
            for (int i = 0; i < 4; ++i)
                for (int j = 0; j < 4; ++j) gram[i][j] += row[i] * row[j] * scale[i] * scale[j];
        if (!Invert(gram, inverse)) return false;
        used_.assign(rows.size(), true);
        for (std::size_t r = 0; r < rows.size(); ++r) used_[r] = !lost[r];
        shares_.assign(rows.size(), {});
        for (std::size_t r = 0; r < rows.size(); ++r)
            for (int j = 0; j < 4; ++j)
                for (int i = 0; i < 4; ++i) shares_[r][j] += rows[r][i] * scale[i] * inverse[i][j] * scale[j];
        return true;
    }
    const Vec3& Cg() const { return cg_; }

    // Sınır aşılırsa önce dönüş momentinden, sonra toplam itkiden vazgeçilir; yatış ve yunuslama korunur.
    void Distribute(double thrust, const Vec3& moment, double lowest, double highest, std::vector<double>& out) const {
        const std::size_t n = shares_.size();
        out.resize(n);
        double low = 1e9, high = -1e9;
        for (std::size_t r = 0; r < n; ++r) {
            out[r] = shares_[r][0] * thrust + shares_[r][1] * moment.x + shares_[r][2] * moment.y;
            if (!used_[r]) continue;
            low = std::min(low, out[r]);
            high = std::max(high, out[r]);
        }
        double shift = 0;
        if (high - low > highest - lowest) shift = 0.5 * (highest + lowest - high - low);
        else if (high > highest) shift = highest - high;
        else if (low < lowest) shift = lowest - low;
        double keep = 1;
        for (std::size_t r = 0; r < n; ++r) {
            out[r] = std::clamp(out[r] + shift, lowest, highest);
            if (!used_[r]) continue;
            const double yaw = shares_[r][3] * moment.z, room = yaw > 0 ? highest - out[r] : out[r] - lowest;
            if (std::abs(yaw) > 1e-12) keep = std::min(keep, std::max(room, 0.1 * (highest - lowest)) / std::abs(yaw));
        }
        for (std::size_t r = 0; r < n; ++r) out[r] = std::clamp(out[r] + keep * shares_[r][3] * moment.z, lowest, highest);
    }

private:
    Vec3 cg_;
    std::vector<std::array<double, 4>> shares_;
    std::vector<bool> used_;
};

class MultirotorMotion : public MotionModel {
public:
    void Configure(const Definition& definition) override {
        model_ = definition.Compiled<MultirotorModel>();
        controller_ = std::make_unique<MultirotorController>(definition);
        jsbsim_ = std::make_unique<JsbsimAircraft>(model_->file, std::vector<std::string>{}, model_->contacts.size());
        const std::size_t count = model_->aero.rotors.size();
        rotors_.resize(count);
        loads_.resize(count);
        angles_.resize(count);
        failed_.resize(count);
        lost_.resize(count);
        lost_time_.resize(count);
        if (!mixer_.Build(model_->aero, model_->hull.cg, lost_)) throw std::runtime_error("rotors: bu yerleşim itki, yatış, yunuslama ve dönüşü ayrı ayrı veremez");
    }

    void Reset(const StartState& start, const Environment& environment) override {
        start_ = start;
        starting_ = false;
        std::fill(failed_.begin(), failed_.end(), false);
        Begin({}, environment);
        starting_ = true;  // ekipman ilk adımda belli olur
    }

    void Step(const Contributions& extra, const std::vector<double>& commands, const Environment& environment, double dt) override {
        if (starting_) {
            Begin(extra, environment);
            starting_ = false;
        }
        jsbsim_->SetEnvironment(environment, state_.position.z);
        SetMass(extra);
        const double density = environment.AirAt(state_.position.z).density;
        const GroundSample ground = environment.terrain->Sample(state_.position.x, state_.position.y);
        const double sticks[4] = {commands[0], commands[1], commands[2], commands[3]};
        const double h = dt / kBodySteps, motor_dt = h / kMotorSteps;
        for (int b = 0; b < kBodySteps; ++b) {
            const DroneSensors seen = Measure(extra);
            const DroneDemand demand = controller_->Step(seen, sticks, h);
            const Mat3 attitude = state_.orientation.ToMatrix();
            MultirotorFlow flow{attitude.Transposed() * (state_.velocity - environment.wind), state_.angular_velocity, density};
            Aim(demand, extra.power, density);

            heights_.clear();
            for (const RotorInstall& r : model_->aero.rotors)
                heights_.push_back(Dot(state_.position + attitude * r.at - Vec3{state_.position.x, state_.position.y, ground.height}, ground.normal));
            Strike(attitude, ground);
            WatchMotors(demand, h);

            const MultirotorLoads body = DroneBodyLoads(model_->aero, flow);
            Vec3 force, moment;
            for (int m = 0; m < kMotorSteps; ++m) {
                const MultirotorLoads air = DroneRotorLoads(model_->aero, flow, rotors_, loads_, heights_, [](void* self) { return static_cast<MultirotorMotion*>(self)->Noise(); }, this, motor_dt);
                vortex_ = air.vortex;
                force += air.force;
                moment += air.moment;
                moment.z += TurnMotors(demand, extra, motor_dt);
            }
            force = force * (1.0 / kMotorSteps) + body.force + extra.force;
            moment = moment * (1.0 / kMotorSteps) + body.moment + extra.moment;
            jsbsim_->SetLoads(force, moment);
            const Vec3 before = state_.velocity;
            const bool grounded = state_.on_ground;
            // Hızlı çarpmada yaylar bir adımda aşırı çöker ve gövdeyi geri fırlatır; hızlı taklada dönüş kabaca çözülür.
            // İkisinde de adım küçülür.
            const double turning = Norm(state_.angular_velocity);
            const bool crash = state_.position.z - ground.height < kCrashHeight && Norm(state_.velocity) + kCrashHeight * turning > kCrashSpeed;
            const int parts = crash ? 6 : std::clamp(static_cast<int>(turning * h / kTurnStep) + 1, 1, 6);
            for (int p = 0; p < parts; ++p) jsbsim_->Step(h / parts);
            ReadState();
            air_time_ = state_.on_ground ? 0 : air_time_ + h;
            if (state_.on_ground && !grounded) {  // sekmeler ilk çarpmayı silmez
                const double hit = std::max(-Dot(before, ground.normal), 0.0);
                impact_ = flew_ ? hit : std::max(impact_, hit);
                flew_ = false;
            }
            if (air_time_ > 2) flew_ = true;
        }
        mean_power_ += (power_ - mean_power_) * std::min(dt / kPowerFilter, 1.0);
        height_ = state_.position.z + LowestContact() - ground.height;
    }

    const State& GetState() const override { return state_; }

    // Rotorların aşağı akımı: altlarında kalan ekipmana etki eder.
    Vec3 AirflowAt(const Vec3& point) const override {
        if (!model_) return {};
        for (std::size_t i = 0; i < rotors_.size(); ++i) {
            const RotorInstall& r = model_->aero.rotors[i];
            const Vec3 arm = point - r.at;
            if (arm.z > 0 || std::hypot(arm.x, arm.y) > r.table.radius) continue;
            return {0, 0, -std::sqrt(std::max(rotors_[i].thrust, 0.0) / (2 * kSeaLevelDensity * kPi * r.table.radius * r.table.radius))};
        }
        return {};
    }

    ControlList Controls() const override {
        ControlList list = {{"stick_right", ControlType::Continuous, -1, 1, {}},
                            {"stick_forward", ControlType::Continuous, -1, 1, {}},
                            {"stick_yaw", ControlType::Continuous, -1, 1, {}},        // sağa artı
                            {"stick_throttle", ControlType::Continuous, -1, 1, {}}};  // ortada yüksekliği tutar
        for (ControlInfo& c : controller_->Controls()) list.push_back(std::move(c));
        return list;
    }
    CommandResult Handle(const ControlCommand& command) override {
        return controller_->Knows(command.name) ? controller_->Handle(command) : MotionModel::Handle(command);
    }

    std::vector<std::string> FaultPoints() const override {
        std::vector<std::string> out;
        for (const char* part : {"motor_", "pervane_"})
            for (const RotorInstall& r : model_->aero.rotors) out.push_back(part + r.name);
        return out;
    }
    void SetFault(const std::string& name, bool faulted) override {
        for (std::size_t i = 0; i < rotors_.size(); ++i) {
            if (name == "motor_" + model_->aero.rotors[i].name) failed_[i] = faulted;
            if (name == "pervane_" + model_->aero.rotors[i].name) rotors_[i].broken = faulted;
        }
    }

    void WriteReadouts(ReadoutList& out) const override {
        const auto add = [&](std::string name, double value, const char* unit, ReadoutGroup group) { out.push_back({std::move(name), value, unit, group, {}}); };
        using enum ReadoutGroup;
        // Operatörün gördüğü değerler sensörlerden gelir.
        add("altitude", seen_.has_altitude ? seen_.position.z : 0, "m", Operator);
        add("height", seen_.has_altitude ? seen_.position.z - start_height_ : 0, "m", Operator);  // kalktığı yerden
        add("speed", seen_.has_position ? std::hypot(seen_.velocity.x, seen_.velocity.y) : 0, "m/s", Operator);
        add("vertical_speed", seen_.has_altitude ? seen_.velocity.z : 0, "m/s", Operator);
        add("position_x", seen_.has_position ? seen_.position.x : 0, "m", Operator);
        add("position_y", seen_.has_position ? seen_.position.y : 0, "m", Operator);
        add("heading", state_.HeadingDeg(), "deg", Operator);
        add("pitch", state_.PitchDeg(), "deg", Operator);
        add("roll", state_.RollDeg(), "deg", Operator);
        add("satellites", satellites_, "", Operator);
        add("ground_distance", seen_.ground_distance.value_or(-1), "m", Operator);  // -1: sensör yeri görmüyor
        add("battery", 100 * seen_.charge, "%", Operator);
        add("battery_voltage", voltage_, "V", Operator);
        add("remaining_time", mean_power_ > 1 ? energy_ * 3600 / mean_power_ : 0, "s", Operator);
        add("return_battery", 100 * seen_.return_charge, "%", Operator);
        controller_->WriteReadouts(out);

        add("power", power_, "W", Instructor);
        add("current", voltage_ > 0 ? power_ / voltage_ : 0, "A", Instructor);
        add("mass", mass_.mass, "kg", Instructor);
        add("true_height", height_, "m", Instructor);  // ayaklardan zemine
        add("vortex_ring", vortex_, "", Instructor);
        add("impact_speed", impact_, "m/s", Instructor);  // son yere değişin dikey hızı
        add("structure_contact", jsbsim_->StructureOnGround(), "", Instructor);
        for (std::size_t i = 0; i < rotors_.size(); ++i) {
            const std::string name = "rotor." + model_->aero.rotors[i].name;
            add(name + ".rpm", rotors_[i].speed * 60 / (2 * kPi), "devir/dk", Instructor);
            add(name + ".thrust", rotors_[i].thrust, "N", Instructor);
            add(name + ".angle", angles_[i], "deg", Visual);  // üstten bakınca saat yönünün tersi artı
            add(name + ".speed", model_->aero.rotors[i].spin * RadToDeg(rotors_[i].speed), "deg/s", Visual);
            add(name + ".broken", rotors_[i].broken, "", Visual);
        }
    }

private:
    double LowestContact() const {
        double lowest = 0;
        for (const ContactModel& c : model_->contacts) lowest = std::min(lowest, c.contact.z);
        return lowest;
    }

    // Birim gürültü; aynı başlangıç aynı diziyi verir.
    double Noise() {
        double sum = 0;
        for (int i = 0; i < 4; ++i) {
            random_ ^= random_ << 13;
            random_ ^= random_ >> 7;
            random_ ^= random_ << 17;
            sum += static_cast<double>(random_ >> 11) * 0x1.0p-53 - 0.5;
        }
        return sum * std::sqrt(3.0);
    }

    DroneSensors Measure(const Contributions& extra) {
        DroneSensors out;
        bool heading = false;
        satellites_ = 0;
        for (const NavigationFix* fix : extra.fixes) heading = heading || fix->heading;
        const NavigationFix *horizontal = nullptr, *vertical = nullptr;
        for (const NavigationFix* fix : extra.fixes) {
            if (fix->position && (heading || !fix->needs_heading) && (!horizontal || fix->accuracy < horizontal->accuracy)) horizontal = fix;
            if (fix->altitude && (!vertical || fix->accuracy < vertical->accuracy)) vertical = fix;
            if (fix->ground_distance) out.ground_distance = fix->ground_distance;
            satellites_ += fix->satellites;
        }
        out.position = state_.position;
        out.velocity = state_.velocity;
        if (horizontal) {
            out.has_position = true;
            // Sensör değişince ölçülen konum bir anda atlamasın diye fark süzülerek kapanır.
            const Vec3 error{horizontal->error.x, horizontal->error.y, 0};
            if (horizontal != last_fix_ && last_fix_) blend_ = position_error_ - error;
            blend_ = blend_ * 0.998;
            position_error_ = error + blend_;
            out.position += position_error_;
            out.velocity += {horizontal->error_rate.x, horizontal->error_rate.y, 0};
        }
        last_fix_ = horizontal;
        if (vertical) {
            out.has_altitude = true;
            out.position.z += vertical->error.z;
            out.velocity.z += vertical->error_rate.z;
        }
        out.attitude = state_.orientation.ToMatrix();
        out.rates = state_.angular_velocity;
        out.on_ground = state_.on_ground;
        out.mass = mass_.mass;
        out.inertia = mass_.inertia;
        const PowerSource* battery = extra.power;
        out.charge = battery ? battery->Charge() : 0;
        energy_ = battery ? battery->Energy() : 0;
        if (energy_ > 0) {
            // Eve dönüş ve iniş için gereken pil; şu anki ortalama güçle.
            const double seconds = controller_->ReturnTime(out);
            out.return_charge = std::min(1.0, seconds * std::max(mean_power_, 1.0) / 3600 / energy_ * out.charge);
        }
        seen_ = out;
        return out;
    }

    // İstenen itki ve moment -> her motorun hedef devri.
    void Aim(const DroneDemand& demand, const PowerSource* battery, double density) {
        targets_.assign(rotors_.size(), 0);
        if (!demand.motors) return;
        if (!demand.flying) {
            std::fill(targets_.begin(), targets_.end(), model_->idle);
            return;
        }
        // Pilin şu anki geriliminin döndürebildiği en yüksek devir.
        const RotorInstall& first = model_->aero.rotors.front();
        const DroneMotorModel& motor = first.motor;
        const double a = motor.resistance * first.torque_arm * density * first.thrust_factor / motor.torque_constant;
        const double b = motor.resistance * motor.current_per_speed + motor.torque_constant;
        const double c = motor.resistance * motor.idle_current - (battery ? battery->Voltage() : 0) * duty_limit_;
        const double top = c < 0 ? (-b + std::sqrt(b * b - 4 * a * c)) / (2 * a) : 0;
        const double factor = density * first.thrust_factor;
        const double highest = std::max(top * top, 1.1 * model_->idle * model_->idle) * factor, lowest = model_->idle * model_->idle * factor;
        mixer_.Distribute(demand.thrust, demand.moment, lowest, highest, wanted_);
        for (std::size_t i = 0; i < rotors_.size(); ++i) targets_[i] = std::sqrt(wanted_[i] / (density * model_->aero.rotors[i].thrust_factor));
    }

    // Motor adımı: gerilim, akım, devir ve pilden çekilen güç. Gövdeye geçen tepki torkunu döndürür.
    double TurnMotors(const DroneDemand& demand, const Contributions& extra, double dt) {
        PowerSource* battery = extra.power;
        voltage_ = battery && battery->Charge() > 0 ? battery->Voltage() : 0;
        double reaction = 0, drawn = 0;
        for (std::size_t i = 0; i < rotors_.size(); ++i) {
            const RotorInstall& rotor = model_->aero.rotors[i];
            const DroneMotorModel& motor = rotor.motor;
            DroneRotorState& state = rotors_[i];
            const bool driven = demand.motors && voltage_ > 0 && !failed_[i];
            double torque = 0;
            if (driven) {
                const double target = targets_[i];
                const double wanted = motor.VoltageFor(target, rotor.torque_arm * rotor.thrust_factor * kSeaLevelDensity * target * target) +
                                      model_->driver_gain * motor.torque_constant * (target - state.speed);
                const double applied = std::clamp(wanted, 0.0, voltage_ * duty_limit_);
                const double current = std::clamp((applied - state.speed * motor.torque_constant) / motor.resistance, -kMostBraking, motor.max_current);
                torque = motor.torque_constant * (current - motor.idle_current - motor.current_per_speed * state.speed);
                drawn += std::max(0.0, current * (current * motor.resistance + motor.torque_constant * state.speed) / motor.driver_efficiency);
            } else {
                torque = -motor.torque_constant * (motor.idle_current + motor.current_per_speed * state.speed);  // sürtünme
            }
            const double before = state.speed;
            state.speed = std::max(0.0, state.speed + (torque - loads_[i].torque) / rotor.table.inertia * dt);
            reaction -= rotor.spin * rotor.table.inertia * (state.speed - before) / dt;
            angles_[i] = std::fmod(angles_[i] + rotor.spin * RadToDeg(state.speed * dt), 360.0);
        }
        power_ = voltage_ > 0 ? drawn + model_->electronics + extra.electrical : 0;
        if (battery) {
            const double current = voltage_ > 0 ? power_ / voltage_ : 0;
            battery->Draw(current, dt);
            // Pil korunur: sınırın üstündeki akımda sürücülerin gerilimi kısılır.
            duty_limit_ = std::clamp(duty_limit_ + (current > battery->MaxCurrent() ? -4 : 2) * dt, 0.3, 1.0);
        }
        return reaction;
    }

    // Sürücüler duran motoru ve boşa dönen pervaneyi akımdan anlar; yük kalan rotorlara dağıtılır. Dört rotorluda kalan üçü yetmez.
    void WatchMotors(const DroneDemand& demand, double dt) {
        bool changed = false;
        for (std::size_t i = 0; i < rotors_.size(); ++i) {
            const bool idle = failed_[i] || rotors_[i].broken;
            lost_time_[i] = demand.motors && idle ? lost_time_[i] + dt : 0;
            const bool lost = idle && (lost_[i] || lost_time_[i] > kNoticeTime);
            changed = changed || lost != lost_[i];
            lost_[i] = lost;
        }
        if (changed) mixer_.Build(model_->aero, mass_.cg, lost_);
    }

    // Dönen pervanenin ucu yere değerse kırılır.
    void Strike(const Mat3& attitude, const GroundSample& ground) {
        const Vec3 axis{attitude.m[0][2], attitude.m[1][2], attitude.m[2][2]};
        const double cosine = Dot(axis, ground.normal), sine = std::sqrt(std::max(0.0, 1 - cosine * cosine));
        for (std::size_t i = 0; i < rotors_.size(); ++i)
            if (rotors_[i].speed > 30 && heights_[i] - model_->aero.rotors[i].table.radius * sine < 0) rotors_[i].broken = true;
    }

    void SetMass(const Contributions& extra) {
        mass_ = model_->hull.With(extra, 0);
        jsbsim_->SetMass(mass_);
        if (Norm(mass_.cg - mixer_.Cg()) > 1e-4) mixer_.Build(model_->aero, mass_.cg, lost_);
    }

    void ReadState() {
        state_.position = jsbsim_->Position();
        state_.orientation = jsbsim_->Orientation();
        state_.velocity = jsbsim_->Velocity();
        state_.angular_velocity = jsbsim_->BodyRates();
        state_.acceleration = jsbsim_->FeltAcceleration();
        state_.on_ground = jsbsim_->OnGround();
    }

    void Begin(const Contributions& extra, const Environment& environment) {
        jsbsim_->SetEnvironment(environment, start_.position.z);
        jsbsim_->SetGear(1);
        SetMass(extra);
        const GroundSample ground = environment.terrain->Sample(start_.position.x, start_.position.y);
        const GroundRest rest = RestOn(model_->contacts, mass_);
        const bool landed = start_.position.z - ground.height < rest.height + kGroundClearance;
        Vec3 position = start_.position, velocity;
        const Mat3 level = OrientationFrom(start_.heading_deg, landed ? ground.normal : Vec3{0, 0, 1}).ToMatrix();
        Quat orientation = Quat::FromMatrix(level);
        if (landed) {
            position = Vec3{start_.position.x, start_.position.y, ground.height} + ground.normal * rest.height;
            orientation = Pitched(level, rest.pitch);
        } else {
            velocity = Vec3{level.m[0][0], level.m[1][0], 0} * start_.speed;
        }
        const double density = environment.AirAt(position.z).density;
        const bool flying = start_.engine_on && !landed;
        for (std::size_t i = 0; i < rotors_.size(); ++i) {
            const bool broken = rotors_[i].broken;
            rotors_[i] = {};
            rotors_[i].broken = starting_ && broken;  // ilk adımdan önce verilen arıza kalır
            const double share = mass_.mass * kGravity / static_cast<double>(rotors_.size());
            if (flying) rotors_[i].speed = std::sqrt(share / (density * model_->aero.rotors[i].thrust_factor));
            else if (start_.engine_on) rotors_[i].speed = model_->idle;
            rotors_[i].thrust = flying ? share : 0;
            loads_[i] = {};
            angles_[i] = 0;
        }
        if (extra.power) extra.power->SetCharge(start_.fuel_fraction);
        random_ = 0x9E3779B97F4A7C15ull ^ static_cast<std::uint64_t>(std::llround(start_.position.x * 16) * 73856093ll ^ std::llround(start_.position.y * 16) * 19349663ll);
        if (random_ == 0) random_ = 1;
        duty_limit_ = 1;
        voltage_ = extra.power ? extra.power->Voltage() : 0;
        power_ = mean_power_ = impact_ = vortex_ = 0;
        blend_ = position_error_ = {};
        air_time_ = 0;
        flew_ = true;
        std::fill(lost_time_.begin(), lost_time_.end(), 0.0);
        last_fix_ = nullptr;
        jsbsim_->SetLoads({}, {});
        jsbsim_->Place(position, orientation, velocity, {});
        ReadState();
        start_height_ = position.z;
        height_ = position.z + LowestContact() - ground.height;
        if (starting_) controller_->Settle(Measure(extra));
        else controller_->Reset(Measure(extra), start_.engine_on, flying);
    }

    std::shared_ptr<const MultirotorModel> model_;
    std::unique_ptr<MultirotorController> controller_;
    std::unique_ptr<JsbsimAircraft> jsbsim_;
    Mixer mixer_;
    State state_;
    StartState start_;
    bool starting_ = false;
    MassProperties mass_;
    DroneSensors seen_;
    std::vector<DroneRotorState> rotors_;
    std::vector<DroneRotorLoad> loads_;
    std::vector<double> angles_;   // derece
    std::vector<bool> failed_;     // durmuş motorlar
    std::vector<bool> lost_;       // kontrolcünün çalışmadığını bildiği rotorlar
    std::vector<double> lost_time_;
    std::vector<double> targets_, wanted_, heights_;
    const NavigationFix* last_fix_ = nullptr;
    Vec3 position_error_, blend_;
    double satellites_ = 0;
    double voltage_ = 0, power_ = 0, mean_power_ = 0, energy_ = 0, duty_limit_ = 1;
    double height_ = 0, start_height_ = 0, impact_ = 0, vortex_ = 0;
    double air_time_ = 0;  // s
    bool flew_ = true;     // son yere değişten sonra gerçekten uçtu mu
    std::uint64_t random_ = 1;
};

REGISTER_MOTION("multirotor", MultirotorMotion);

}  // namespace

void LinkMultirotorMotion() {}

}  // namespace simcore
