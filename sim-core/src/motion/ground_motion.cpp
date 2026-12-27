// Tekerlekli kara aracı: tek gövdeli 6-DOF, fırça lastik, süspansiyon, tork konvertörlü otomatik
// şanzıman, ABS ve çekiş kontrolü (Design.md 13). Araç adı içermez; bütün farklar veridedir.
#include <array>
#include <cmath>
#include <memory>
#include <string>
#include <vector>

#include "ground_model.h"
#include "simcore/motion_model.h"

namespace simcore {
namespace {

constexpr double kInnerRate = 240.0;     // Hz (Design.md 13.1)
constexpr double kRpm = 30.0 / kPi;      // rad/s -> devir/dk
constexpr double kStopped = 0.5;         // m/s; R ve P bunun altında kabul edilir
constexpr double kBristleDamping = 0.04; // s; duran araçta lastik uçlarının sönümü
constexpr double kDampingFade = 1.0;     // m/s; sönüm bu hızda biter
constexpr double kSlipSpeedFloor = 3.0;  // m/s; kalkışta kayma oranının paydası
constexpr int kBrakeIterations = 8;

enum Command { kSteer, kThrottle, kBrake, kCommandCount };

double Lerp(double a, double b, double t) { return a + (b - a) * t; }
double Clamp01(double v) { return std::clamp(v, 0.0, 1.0); }

struct Wheel {
    double spin_rate = 0, spin_angle = 0;  // rad/s, rad
    double bristle_x = 0, bristle_y = 0;   // lastik ucu esnemesi, m
    double brake_release = 1;              // ABS: 1 tam basınç
    double load = 0, force_x = 0, force_y = 0, slip = 0;
    double travel = 0;                     // boş araçtaki duruşa göre çökme, m
    double steer = 0;                      // rad, sola artı (gövde z ekseni)
};

struct TireForce {
    double x, y;
    double stiffness_x;  // ucun esnemesine göre boyuna kuvvetin eğimi, N/m
};

// Üç davranış aynı hesaptan çıkar: dururken yay, sürerken kaymayla artan kuvvet, sınırda ortak sürtünme.
struct Friction {
    double x, y;
};

Friction FrictionAt(const TireModel& tire, double load, double slip_speed) {
    const double by_load = std::max(0.3, 1 - tire.load_sensitivity * (load / tire.rated_load - 1));
    const double by_slip = 1 - (1 - tire.slide_ratio) * std::min(1.0, slip_speed / tire.slide_speed);
    return {tire.friction_x * by_load * by_slip, tire.friction_y * by_load * by_slip};
}

// Esnemenin tam kaymaya oranı, iki eksende. Büyüklüğü 1 olunca temas yüzeyinin tamamı kayar.
Vec3 Saturation(const TireModel& tire, const Friction& mu, double ex, double ey) {
    return {tire.stiffness_x * ex / (3 * mu.x * tire.relaxation), tire.stiffness_y * ey / (3 * mu.y * tire.relaxation), 0};
}

TireForce BrushForce(const TireModel& tire, const Friction& mu, double load, double ex, double ey) {
    const Vec3 s = Saturation(tire, mu, ex, ey);
    const double r = std::hypot(s.x, s.y);
    const double gain = r < 1 ? 3 - 3 * r + r * r : 1 / r;
    return {-mu.x * load * s.x * gain, -mu.y * load * s.y * gain,
            r < 1 ? tire.stiffness_x * load / tire.relaxation * (1 - r) * (1 - r) : 0.0};
}

class GroundMotion : public MotionModel {
public:
    void Configure(const Definition& definition) override {
        model_ = definition.Compiled<GroundModel>();
        wheels_.assign(model_->axles.size() * 2, {});
        contacts_.resize(wheels_.size());
    }

    void Reset(const StartState& start, const Environment& environment) override {
        const GroundSample ground = environment.terrain->Sample(start.position.x, start.position.y);
        state_ = {};
        state_.position = {start.position.x, start.position.y, ground.height};
        state_.orientation = OrientationFrom(start.heading_deg, ground.normal);
        state_.velocity = state_.orientation.ToMatrix() * Vec3{start.speed, 0, 0};
        state_.on_ground = true;

        steer_ = 0;
        throttle_ = 0;
        traction_cut_ = 1;
        locked_ = false;
        shift_left_ = 0;
        hold_left_ = 0;
        engine_on_ = start.engine_on;
        // Motoru çalışan araç sürülmeye hazırdır; duran ve kapalı araç park hâlindedir.
        selector_ = start.engine_on ? 'D' : (start.speed == 0 ? 'P' : 'N');
        parking_brake_ = selector_ == 'P';

        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            wheels_[i] = {};
            wheels_[i].spin_rate = start.speed / AxleOf(i).tire.radius;
            wheels_[i].load = AxleOf(i).static_load;
        }
        gear_ = StartingGear();
        from_ratio_ = GearRatio(gear_);
        const double turbine = std::abs(DriveRatio()) * MeanDrivenSpeed();
        engine_speed_ = engine_on_ ? std::max(model_->engine.idle_rpm / kRpm, turbine) : 0;
    }

    void Step(const Contributions& extra, const std::vector<double>& commands, const Environment& environment,
              double dt) override {
        // Yük dağılımı adım içinde sabittir.
        const double mass = model_->mass + extra.mass;
        const Vec3 cg = (model_->cg * model_->mass + extra.mass_moment) * (1 / mass);
        const Mat3 inertia = model_->inertia_origin + extra.inertia + PointInertia(mass, cg) * -1.0;
        const Body body{mass, cg, inertia, inertia.Inverted(), extra.force, extra.moment - Cross(cg, extra.force)};

        const int count = std::max(1, static_cast<int>(std::lround(dt * kInnerRate)));
        for (int i = 0; i < count; ++i) SubStep(body, commands, environment, dt / count);
    }

    const State& GetState() const override { return state_; }

    ControlList Controls() const override {
        return {{"steer", ControlType::Continuous, -1, 1, {}},
                {"throttle", ControlType::Continuous, 0, 1, {}},
                {"brake", ControlType::Continuous, 0, 1, {}},
                {"engine", ControlType::Switch, 0, 1, {}},
                {"gear", ControlType::Switch, 0, 0, {"P", "R", "N", "D"}},
                {"parking_brake", ControlType::Switch, 0, 1, {}}};
    }

    CommandResult Handle(const ControlCommand& command) override {
        if (command.name == "engine") {
            const bool on = command.value != 0;
            if (on && !engine_on_ && selector_ != 'P' && selector_ != 'N')
                return CommandResult::Reject("motor yalnızca P veya N konumunda çalıştırılır");
            engine_on_ = on;
            return CommandResult::Accept();
        }
        if (command.name == "gear") {
            if (command.text != "P" && command.text != "R" && command.text != "N" && command.text != "D")
                return CommandResult::Reject("vites P, R, N veya D olmalı");
            const char wanted = command.text[0];
            if (wanted == selector_) return CommandResult::Accept();
            if ((wanted == 'P' || wanted == 'R') && Norm(state_.velocity) > kStopped)
                return CommandResult::Reject(command.text + " yalnızca araç dururken seçilir");
            selector_ = wanted;
            gear_ = wanted == 'D' ? StartingGear() : 1;
            locked_ = false;
            shift_left_ = 0;
            from_ratio_ = GearRatio(gear_);
            return CommandResult::Accept();
        }
        if (command.name == "parking_brake") {
            parking_brake_ = command.value != 0;
            return CommandResult::Accept();
        }
        return MotionModel::Handle(command);
    }

    void WriteReadouts(ReadoutList& out) const override {
        const auto add = [&](std::string name, double value, const char* unit, ReadoutGroup group, std::string text = {}) {
            out.push_back({std::move(name), value, unit, group, std::move(text)});
        };
        using enum ReadoutGroup;
        const Vec3 velocity = state_.orientation.ToMatrix().Transposed() * state_.velocity;
        add("speed", velocity.x, "m/s", Operator);
        add("heading", state_.HeadingDeg(), "deg", Operator);
        add("engine_rpm", engine_speed_ * kRpm, "rpm", Operator);
        add("engine_running", engine_on_, "", Operator);
        add("gear", 0, "", Operator, std::string(1, selector_));
        add("engaged_gear", selector_ == 'D' ? gear_ : selector_ == 'R' ? -1 : 0, "", Operator);
        add("parking_brake", parking_brake_, "", Operator);
        add("abs_active", abs_active_, "", Operator);
        add("traction_active", traction_cut_ < 0.99, "", Operator);
        add("longitudinal_g", state_.acceleration.x / kGravity, "g", Operator);
        add("lateral_g", -state_.acceleration.y / kGravity, "g", Operator);  // sağa artı

        add("pitch", state_.PitchDeg(), "deg", Instructor);
        add("roll", state_.RollDeg(), "deg", Instructor);
        add("yaw_rate", -RadToDeg(state_.angular_velocity.z), "deg/s", Instructor);
        add("converter_locked", locked_, "", Instructor);

        add("steering", -steer_, "", Visual);  // -1…+1, sağa artı; direksiyon hız sınırından geçmiş
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const Wheel& wheel = wheels_[i];
            const std::string prefix = "wheel." + AxleOf(i).name + (i % 2 == 0 ? "_sol." : "_sag.");
            add(prefix + "load", wheel.load, "N", Instructor);
            add(prefix + "slip", wheel.slip, "", Instructor);
            add(prefix + "spin", wheel.spin_angle, "rad", Visual);
            add(prefix + "steer", -wheel.steer, "rad", Visual);  // sağa artı
            add(prefix + "travel", wheel.travel, "m", Visual);   // yukarı artı
        }
    }

private:
    struct Body {
        double mass;
        Vec3 cg;
        Mat3 inertia, inverse_inertia;
        Vec3 force, moment;  // ekipmandan, gövde ekseni, ağırlık merkezine göre
    };
    struct Contact {
        bool touching = false;
        Vec3 point, normal, forward, left;  // dünya
        double vx = 0, vy = 0;              // temas noktasının yerdeki hızı
        Friction friction{1, 1};
    };

    const AxleModel& AxleOf(std::size_t wheel) const { return model_->axles[wheel / 2]; }
    double GearRatio(int gear) const { return model_->gearbox.forward[static_cast<std::size_t>(gear) - 1]; }

    // Motordan tekerleğe toplam oran, geri viteste eksi, P ve N'de 0.
    double DriveRatio() const {
        const GearboxModel& box = model_->gearbox;
        if (selector_ == 'R') return -box.reverse * model_->final_drive;
        if (selector_ != 'D') return 0;
        const double progress = box.shift_time > 0 ? 1 - shift_left_ / box.shift_time : 1;
        return Lerp(from_ratio_, GearRatio(gear_), Clamp01(progress)) * model_->final_drive;
    }

    double MeanDrivenSpeed() const {
        double sum = 0;
        for (std::size_t i = 0; i < wheels_.size(); ++i)
            if (AxleOf(i).driven) sum += wheels_[i].spin_rate;
        return sum / model_->driven_wheels;
    }

    int StartingGear() const {
        const GearboxModel& box = model_->gearbox;
        const double output = MeanDrivenSpeed() * model_->final_drive * kRpm;
        const double wanted = 0.5 * (box.downshift_light + box.upshift_light);
        int gear = 1;
        while (gear < static_cast<int>(box.forward.size()) && output * GearRatio(gear + 1) > wanted) ++gear;
        return gear;
    }

    void SubStep(const Body& body, const std::vector<double>& commands, const Environment& environment, double dt) {
        const Mat3 rotation = state_.orientation.ToMatrix();
        const Vec3 cg_offset = rotation * body.cg;
        const Vec3 cg_position = state_.position + cg_offset;
        const Vec3 spin = rotation * state_.angular_velocity;

        Steer(commands[kSteer], dt);
        FindContacts(rotation, spin, environment);
        const double brake = Clamp01(commands[kBrake]);
        UpdateSlipControls(brake, dt);
        SpinWheels(Clamp01(commands[kThrottle]), brake, dt);

        Vec3 force = rotation * body.force;
        Vec3 moment = rotation * body.moment;  // ağırlık merkezine göre, dünya ekseni
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const Contact& contact = contacts_[i];
            if (!contact.touching) continue;
            const Vec3 f = contact.normal * wheels_[i].load + contact.forward * wheels_[i].force_x + contact.left * wheels_[i].force_y;
            force += f;
            moment += Cross(contact.point - cg_position, f);
        }
        const Vec3 drag_arm = rotation * model_->drag_point;
        const Vec3 air = environment.wind - (state_.velocity + Cross(spin, drag_arm));
        const Vec3 drag = air * (0.5 * environment.AirAt(state_.position.z).density * model_->drag_area * Norm(air));
        force += drag;
        moment += Cross(drag_arm - cg_offset, drag);

        // Yarı örtük Euler: önce hız, sonra konum.
        const Vec3 specific_force = force * (1 / body.mass);
        const Vec3 cg_velocity = state_.velocity + Cross(spin, cg_offset) + (specific_force - Vec3{0, 0, kGravity}) * dt;
        const Mat3 to_body = rotation.Transposed();
        Vec3& rate = state_.angular_velocity;
        rate += body.inverse_inertia * (to_body * moment - Cross(rate, body.inertia * rate)) * dt;
        state_.orientation.Integrate(rate, dt);

        const Mat3 new_rotation = state_.orientation.ToMatrix();
        const Vec3 new_offset = new_rotation * body.cg;
        state_.position = cg_position + cg_velocity * dt - new_offset;
        state_.velocity = cg_velocity - Cross(new_rotation * rate, new_offset);
        state_.acceleration = to_body * specific_force;
    }

    void Steer(double command, double dt) {
        // steer_ sola artıdır (gövde ekseni), kumanda sağa artı.
        double largest = 0;
        for (const AxleModel& axle : model_->axles) largest = std::max(largest, axle.steer_max);
        const double step = largest > 0 ? model_->steer_rate / largest * dt : 0;
        steer_ += std::clamp(-std::clamp(command, -1.0, 1.0) - steer_, -step, step);

        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const AxleModel& axle = AxleOf(i);
            const double center = steer_ * axle.steer_max;
            if (std::abs(center) < 1e-6) {
                wheels_[i].steer = 0;
                continue;
            }
            // Ackermann: bütün tekerlekler aynı dönüş merkezine diktir, içteki daha çok döner.
            const double length = axle.x - model_->turn_center_x;
            const double radius = length / std::tan(center);  // dönüş merkezi, sola artı
            const double y = i % 2 == 0 ? axle.half_track : -axle.half_track;
            wheels_[i].steer = std::atan(length / (radius - y));
        }
    }

    void FindContacts(const Mat3& rotation, const Vec3& spin, const Environment& environment) {
        std::vector<double>& compression_rate = compression_rate_;
        compression_rate.resize(wheels_.size());
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const AxleModel& axle = AxleOf(i);
            const double y = i % 2 == 0 ? axle.half_track : -axle.half_track;
            const Vec3 hub_arm = rotation * Vec3{axle.x, y, axle.tire.radius};
            const Vec3 hub = state_.position + hub_arm;
            const GroundSample ground = environment.terrain->Sample(hub.x, hub.y);
            const double distance = (hub.z - ground.height) * ground.normal.z;
            Contact& contact = contacts_[i];
            contact.normal = ground.normal;
            contact.point = hub - ground.normal * distance;
            wheels_[i].travel = axle.tire.radius - distance;

            const Vec3 velocity = state_.velocity + Cross(spin, contact.point - state_.position);
            compression_rate[i] = -Dot(velocity, ground.normal);
            const double cs = std::cos(wheels_[i].steer), sn = std::sin(wheels_[i].steer);
            const Vec3 heading = rotation * Vec3{cs, sn, 0};
            contact.forward = Normalized(heading - ground.normal * Dot(heading, ground.normal));
            contact.left = Cross(ground.normal, contact.forward);
            contact.vx = Dot(velocity, contact.forward);
            contact.vy = Dot(velocity, contact.left);
        }
        state_.on_ground = false;
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const AxleModel& axle = AxleOf(i);
            Wheel& wheel = wheels_[i];
            const Wheel& other = wheels_[i ^ 1];
            // Yay tamamen açılınca tekerlek yerden kesilir.
            const double droop = -axle.static_load / axle.spring;
            Contact& contact = contacts_[i];
            contact.touching = wheel.travel > droop;
            wheel.travel = std::max(wheel.travel, droop);
            wheel.load = 0;
            if (contact.touching) {
                const double bump = std::max(0.0, wheel.travel - axle.bump_travel);
                wheel.load = std::max(0.0, axle.static_load + axle.spring * wheel.travel + axle.bump_spring * bump +
                                               axle.damper * compression_rate[i] +
                                               axle.anti_roll * (wheel.travel - std::max(other.travel, droop)));
                state_.on_ground = true;
            }
            if (wheel.load <= 0) {
                contact.touching = false;
                wheel.bristle_x = wheel.bristle_y = wheel.force_x = wheel.force_y = wheel.slip = 0;
                continue;
            }
            const double slip_x = contact.vx - wheel.spin_rate * axle.tire.radius;
            contact.friction = FrictionAt(axle.tire, wheel.load, std::hypot(slip_x, contact.vy));
            wheel.slip = -slip_x / std::max(std::abs(contact.vx), kSlipSpeedFloor);
        }
    }

    void UpdateSlipControls(double brake, double dt) {
        abs_active_ = false;
        const double speed = std::abs(Dot(state_.velocity, state_.orientation.ToMatrix() * Vec3{1, 0, 0}));
        if (model_->abs) {
            const SlipControl& control = *model_->abs;
            for (std::size_t i = 0; i < wheels_.size(); ++i) {
                Wheel& wheel = wheels_[i];
                if (brake <= 0 || speed < control.min_speed || !contacts_[i].touching) {
                    wheel.brake_release = 1;
                    continue;
                }
                const double slip = -wheel.slip * (contacts_[i].vx < 0 ? -1 : 1);
                const double error = std::clamp((control.target - slip) / control.target, -3.0, 1.0);
                wheel.brake_release = Clamp01(wheel.brake_release + error * control.rate * dt);
                abs_active_ |= wheel.brake_release < 0.99;
            }
        }
        if (model_->traction) {
            const SlipControl& control = *model_->traction;
            const double direction = selector_ == 'R' ? -1 : 1;
            double slip = 0;
            for (std::size_t i = 0; i < wheels_.size(); ++i)
                if (AxleOf(i).driven) slip = std::max(slip, wheels_[i].slip * direction);
            const double error = std::clamp((control.target - slip) / control.target, -3.0, 1.0);
            traction_cut_ = Clamp01(traction_cut_ + error * control.rate * dt);
        }
    }

    void SelectGear(double throttle, double dt) {
        const GearboxModel& box = model_->gearbox;
        shift_left_ = std::max(0.0, shift_left_ - dt);
        hold_left_ = std::max(0.0, hold_left_ - dt);
        if (selector_ != 'D' || shift_left_ > 0 || hold_left_ > 0) return;
        const double output = MeanDrivenSpeed() * model_->final_drive * kRpm;
        const double up = Lerp(box.upshift_light, box.upshift_full, throttle);
        const double down = Lerp(box.downshift_light, box.downshift_full, throttle);
        int wanted = gear_;
        // Büyütme motorun devrine bakar: konvertör kayarken türbin geride kalır.
        if (gear_ < static_cast<int>(box.forward.size()) && engine_speed_ * kRpm > up && output * GearRatio(gear_) > 0.8 * up)
            wanted = gear_ + 1;
        else if (gear_ > 1 && output * GearRatio(gear_) < down && output * GearRatio(gear_ - 1) < 0.95 * up)
            wanted = gear_ - 1;
        if (wanted == gear_) return;
        from_ratio_ = GearRatio(gear_);
        gear_ = wanted;
        shift_left_ = box.shift_time;
        hold_left_ = box.shift_time + box.shift_hold;
        locked_ = false;
    }

    double EngineTorque(double throttle) const {
        const EngineModel& engine = model_->engine;
        const double rpm = engine_speed_ * kRpm;
        const double friction = Interpolate(engine.friction, rpm);
        if (!engine_on_) return engine_speed_ > 0 ? -friction : 0;
        const double full = Interpolate(engine.torque, rpm);
        // Rölanti: sürtünmeyi karşılayan gaz, devir düştükçe artar.
        const double idle = friction / (full + friction) + (engine.idle_rpm - rpm) / 300;
        double opening = std::max(throttle, Clamp01(idle));
        opening *= Clamp01((engine.max_rpm + 50 - rpm) / 50);  // devir kesici
        return opening * (full + friction) - friction;
    }

    // Pompanın motordan aldığı ve türbine verilen tork.
    struct ConverterTorque {
        double pump, turbine;
    };
    ConverterTorque Converter(double engine, double turbine) const {
        const auto& table = model_->gearbox.converter;
        if (turbine <= engine) {
            const double ratio = engine > 0 ? std::max(0.0, turbine / engine) : 0;
            const double pump = Interpolate(table, ratio, 2) * engine * engine;
            return {pump, pump * Interpolate(table, ratio, 1)};
        }
        // Araç motoru sürüklüyor: tork çoğalmaz, yön terstir.
        const double drag = Interpolate(table, engine / turbine, 2) * turbine * turbine;
        return {-drag, -drag};
    }

    // Motoru ve konvertörü ilerletir; türbine etkiyen torku ve onunla dönen ataleti döndürür.
    void DriveTurbine(double throttle, double turbine, double dt, double& torque, double& inertia) {
        const EngineModel& engine = model_->engine;
        const GearboxModel& box = model_->gearbox;
        throttle_ += (throttle * traction_cut_ - throttle_) * std::min(1.0, dt / engine.response);
        const double engine_torque = EngineTorque(throttle_);
        torque = 0;
        inertia = box.inertia;

        if (selector_ == 'P' || selector_ == 'N') {
            locked_ = false;
            engine_speed_ = std::max(0.0, engine_speed_ + dt * engine_torque / engine.inertia);
            return;
        }
        const bool may_lock = selector_ == 'D' && engine_on_ && gear_ >= box.lockup_min_gear && shift_left_ <= 0 &&
                              turbine * kRpm > box.lockup_min_rpm;
        if (locked_ && may_lock) {
            engine_speed_ = turbine;
            torque = engine_torque;
            inertia += engine.inertia;
            return;
        }
        locked_ = false;
        if (may_lock && turbine > box.lockup_speed_ratio * engine_speed_) {
            // Kavrama, motoru türbin devrine sabit bir sürede çeker, sonra kilitlenir.
            const double pull = (engine_speed_ - turbine) / box.lockup_time;
            torque = engine_torque + engine.inertia * pull;
            engine_speed_ -= pull * dt;
            locked_ = std::abs(engine_speed_ - turbine) < 0.01 * turbine;
            return;
        }
        const ConverterTorque now = Converter(engine_speed_, turbine);
        const double slope = std::max(0.0, Converter(engine_speed_ + 1, turbine).pump - now.pump);
        engine_speed_ = std::max(0.0, engine_speed_ + dt * (engine_torque - now.pump) / (engine.inertia + dt * slope));
        torque = now.turbine;
    }

    // Tekerlek dönüşü örtük çözülür: lastik uçları serttir, açık çözüm düşük hızda bozulur.
    void SpinWheels(double throttle, double brake, double dt) {
        SelectGear(throttle, dt);
        const double share = DriveRatio() / model_->driven_wheels;  // türbin torkunun tek tekerleğe düşen katı
        double drive_torque = 0, drive_inertia = 0;
        DriveTurbine(throttle, DriveRatio() * MeanDrivenSpeed(), dt, drive_torque, drive_inertia);
        if (drive_torque * share * MeanDrivenSpeed() > 0) drive_torque *= model_->gearbox.efficiency;

        const std::size_t n = wheels_.size();
        effective_.resize(n);
        speed_.resize(n);
        limit_.resize(n);
        double coupling = 0;  // Σ 1/J: diferansiyel, çeken tekerlekleri aynı türbine bağlar
        for (std::size_t i = 0; i < n; ++i) {
            const AxleModel& axle = AxleOf(i);
            const TireModel& tire = axle.tire;
            const Wheel& wheel = wheels_[i];
            const Contact& contact = contacts_[i];
            double force = 0, slope = 0;
            if (contact.touching) {
                const double roll = std::abs(wheel.spin_rate * tire.radius);
                const double slip_x = contact.vx - wheel.spin_rate * tire.radius;
                const double fade = DampingTime(contact.vx, roll);
                const double carry = 1 + dt * roll / tire.relaxation;
                const double ux = (wheel.bristle_x + dt * slip_x) / carry;
                const double uy = (wheel.bristle_y + dt * contact.vy) / carry;
                const TireForce f = BrushForce(tire, contact.friction, wheel.load, ux + fade * slip_x, uy + fade * contact.vy);
                force = f.x;
                slope = f.stiffness_x * (dt / carry + fade);
            }
            effective_[i] = axle.wheel_inertia + dt * tire.radius * tire.radius * slope;
            double torque = -tire.radius * force;
            if (axle.driven) {
                torque += share * drive_torque;
                coupling += share * share / effective_[i];
            }
            speed_[i] = dt * torque;
            limit_[i] = dt * (axle.brake_torque * brake * wheel.brake_release +
                              tire.rolling_resistance * wheel.load * tire.radius +
                              (parking_brake_ ? axle.parking_torque : 0) +
                              (selector_ == 'P' && axle.driven ? model_->gearbox.park_torque : 0));
        }

        // (diag(J) + Jt·s²·11ᵀ)·Δω = b: tek mertebeli düzeltmeyle kapalı çözüm.
        const double gain = drive_inertia / (1 + drive_inertia * coupling);
        const auto apply = [&](std::size_t i, double impulse) {
            speed_[i] += impulse / effective_[i];
            if (!AxleOf(i).driven) return;
            const double shared = gain * share * share * impulse / effective_[i];
            for (std::size_t j = 0; j < n; ++j)
                if (AxleOf(j).driven) speed_[j] -= shared / effective_[j];
        };
        impulses_ = speed_;
        for (std::size_t i = 0; i < n; ++i) speed_[i] = wheels_[i].spin_rate;
        for (std::size_t i = 0; i < n; ++i) apply(i, impulses_[i]);

        // Fren kuru sürtünmedir: tekerleği en çok durdurur, ters döndürmez.
        std::fill(impulses_.begin(), impulses_.end(), 0.0);
        for (int iteration = 0; iteration < kBrakeIterations; ++iteration)
            for (std::size_t i = 0; i < n; ++i) {
                double response = 1 / effective_[i];
                if (AxleOf(i).driven) response -= gain * share * share * response * response;
                const double wanted = std::clamp(impulses_[i] - speed_[i] / response, -limit_[i], limit_[i]);
                apply(i, wanted - impulses_[i]);
                impulses_[i] = wanted;
            }

        for (std::size_t i = 0; i < n; ++i) UpdateWheel(i, dt);
    }

    static double DampingTime(double vx, double roll) {
        return kBristleDamping * std::max(0.0, 1 - std::max(std::abs(vx), roll) / kDampingFade);
    }

    // Yeni dönüş hızıyla lastik uçlarını ve gövdeye giden kuvveti bulur.
    void UpdateWheel(std::size_t i, double dt) {
        Wheel& wheel = wheels_[i];
        const Contact& contact = contacts_[i];
        const TireModel& tire = AxleOf(i).tire;
        wheel.spin_rate = speed_[i];
        wheel.spin_angle = std::remainder(wheel.spin_angle + wheel.spin_rate * dt, 2 * kPi);
        if (!contact.touching) return;

        const double roll = std::abs(wheel.spin_rate * tire.radius);
        const double slip_x = contact.vx - wheel.spin_rate * tire.radius;
        const double carry = 1 + dt * roll / tire.relaxation;
        wheel.bristle_x = (wheel.bristle_x + dt * slip_x) / carry;
        wheel.bristle_y = (wheel.bristle_y + dt * contact.vy) / carry;
        const Vec3 s = Saturation(tire, contact.friction, wheel.bristle_x, wheel.bristle_y);
        const double r = std::hypot(s.x, s.y);
        if (r > 1) {  // uçların tamamı kayıyor: daha fazla esnemezler
            wheel.bristle_x /= r;
            wheel.bristle_y /= r;
        }
        const double fade = DampingTime(contact.vx, roll);
        const TireForce f = BrushForce(tire, contact.friction, wheel.load, wheel.bristle_x + fade * slip_x,
                                       wheel.bristle_y + fade * contact.vy);
        wheel.force_x = f.x;
        wheel.force_y = f.y;
    }

    std::shared_ptr<const GroundModel> model_;
    State state_;
    std::vector<Wheel> wheels_;
    std::vector<Contact> contacts_;
    std::vector<double> compression_rate_, effective_, speed_, limit_, impulses_;  // adımda yeniden kullanılır

    double steer_ = 0;          // -1…+1, sola artı
    double throttle_ = 0;       // gecikmeden geçmiş gaz
    double engine_speed_ = 0;   // rad/s
    double traction_cut_ = 1;   // çekiş kontrolü: 1 tam gaz
    bool engine_on_ = false, parking_brake_ = false, abs_active_ = false;
    char selector_ = 'P';
    int gear_ = 1;
    double from_ratio_ = 1;     // geçişte bırakılan vitesin oranı
    double shift_left_ = 0, hold_left_ = 0;  // s
    bool locked_ = false;       // konvertör kilidi
};

REGISTER_MOTION("ground", GroundMotion);

}  // namespace

void LinkGroundMotion() {}

}  // namespace simcore
