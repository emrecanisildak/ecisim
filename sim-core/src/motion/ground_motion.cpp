// Kara aracı: 6-DOF gövde, fırça lastik, süspansiyon, otomatik şanzıman, ABS ve çekiş kontrolü;
// ağır araçta havalı süspansiyon ve fren, retarder, beşinci tekere bağlı ikinci gövde; palet (Design.md 13).
// Araç adı içermez; bütün farklar veridedir.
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
constexpr double kLevelTime = 3.0;       // s; havalı süspansiyonun körükleri doldurma süresi
constexpr double kFullPressure = 600.0;  // kPa; depo basıncı bunun altına inince tam fren alınamaz
constexpr double kJointCorrection = 0.2; // beşinci tekerdeki konum hatasının bir alt adımda giderilen payı
constexpr double kJointSpeed = 0.5;      // m/s; römork takılırken yerine çekilme hızı
constexpr double kSwingReturn = 0.2;     // rad/s; kabine dayanan römorkun geri itilme hızı
constexpr double kCoupleReach = 0.3;     // m; king pim bundan yakınsa kilitlenir
constexpr double kClutchSlip = 5.0;     // rad/s; kavramanın tam tork ilettiği kayma
constexpr double kSolidLook = 0.4;       // m; engelin yüzeyi bu uzaklıkta aranır
constexpr double kCrushShare = 0.3;      // engele giriş hızının bir alt adımda ezilmeye giden payı
constexpr double kPushOutRate = 8.0;     // 1/s; engele girmiş gövdenin geri çıkışı
constexpr double kPushOutSpeed = 0.5;    // m/s
constexpr double kSolidFriction = 0.5;   // sac ile kaya
constexpr double kLegLift = 0.35;        // m; toplanmış ayağın yerden yüksekliği

enum Command { kSteer, kThrottle, kBrake, kTrailerBrake };

double Lerp(double a, double b, double t) { return a + (b - a) * t; }
double Clamp01(double v) { return std::clamp(v, 0.0, 1.0); }

struct Wheel {
    double spin_rate = 0, spin_angle = 0;  // rad/s, rad
    double bristle_x = 0, bristle_y = 0;   // lastik ucu esnemesi, m
    double brake_release = 1;              // ABS: 1 tam basınç
    double load = 0, force_x = 0, force_y = 0, slip = 0, slide = 0;
    double travel = 0;                     // boş araçtaki duruşa göre çökme, m
    double steer = 0;                      // rad, sola artı (gövde z ekseni)
    double support = 0;                    // yayın duruştaki kuvveti, N; havalı süspansiyonda yükle değişir
    double spring = 0, damper = 0, bump_spring = 0;
};

// Pedaldan fren silindirine: ölü zaman, sonra birinci mertebe gecikme.
class BrakeLine {
public:
    void Configure(double delay, double rise) {
        rise_ = rise;
        history_.assign(static_cast<std::size_t>(std::lround(delay * kInnerRate)) + 1, 0.0);
        Reset();
    }
    void Reset() {
        std::fill(history_.begin(), history_.end(), 0.0);
        next_ = 0;
        pressure_ = 0;
    }
    double Step(double command, double dt) {
        history_[next_] = command;
        next_ = (next_ + 1) % history_.size();
        pressure_ += (history_[next_] - pressure_) * (1 - std::exp(-dt / rise_));
        return pressure_;
    }

private:
    std::vector<double> history_{0.0};
    std::size_t next_ = 0;
    double rise_ = 0.1, pressure_ = 0;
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
        states_.resize(model_->bodies.size());
        loads_.resize(states_.size());
        frames_.resize(states_.size());
        brake_.assign(states_.size(), 0.0);
        doors_.assign(model_->doors.size(), 0.0);
        door_open_.assign(model_->doors.size(), false);
        if (model_->air_brake) {
            lines_.resize(states_.size());
            lines_[0].Configure(model_->air_brake->delay, model_->air_brake->rise);
            if (model_->trailer) lines_[1].Configure(model_->trailer->brake_delay, model_->trailer->brake_rise);
        }
    }

    void Reset(const StartState& start, const Environment& environment) override {
        const GroundSample ground = environment.terrain->Sample(start.position.x, start.position.y);
        State& lead = states_[0];
        lead = {};
        lead.position = {start.position.x, start.position.y, ground.height};
        lead.orientation = OrientationFrom(start.heading_deg, ground.normal);
        lead.velocity = lead.orientation.ToMatrix() * Vec3{start.speed, 0, 0};
        lead.on_ground = true;
        if (model_->trailer) {  // römork aracın arkasında, düz
            State& trailer = states_[1];
            trailer = lead;
            trailer.position = lead.position + lead.orientation.ToMatrix() * (model_->trailer->hitch - model_->trailer->king_pin);
        }
        coupled_ = model_->trailer.has_value();
        legs_ = 0;
        legs_down_ = false;
        feet_[0] = feet_[1] = {};
        roll_moment_ = 0;
        travel_[0] = travel_[1] = 0;
        steer_load_ = 0;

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
        retarder_stage_ = 0;
        air_pressure_ = model_->air_brake ? model_->air_brake->max_pressure : 0;
        for (BrakeLine& line : lines_) line.Reset();
        std::fill(brake_.begin(), brake_.end(), 0.0);
        std::fill(doors_.begin(), doors_.end(), 0.0);
        std::fill(door_open_.begin(), door_open_.end(), false);

        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const AxleModel& axle = AxleOf(i);
            wheels_[i] = {};
            wheels_[i].spin_rate = start.speed / axle.tire.radius;
            wheels_[i].load = axle.static_load;
            wheels_[i].support = axle.static_load;
            wheels_[i].spring = axle.spring;
            wheels_[i].damper = axle.damper;
            wheels_[i].bump_spring = axle.bump_spring;
        }
        gear_ = StartingGear();
        from_ratio_ = GearRatio(gear_);
        const double turbine = std::abs(DriveRatio()) * MeanDrivenSpeed();
        engine_speed_ = engine_on_ ? std::max(model_->engine.idle_rpm / kRpm, turbine) : 0;
        starting_ = true;  // yük ilk adımda bilinir; havalı süspansiyon ona göre dolu başlar
    }

    void Step(const Contributions& extra, const std::vector<double>& commands, const Environment& environment,
              double dt) override {
        // Yük dağılımı adım içinde sabittir.
        for (std::size_t b = 0; b < states_.size(); ++b) {
            const ChassisModel& hull = model_->bodies[b];
            const Contributions& part = b == 0 ? extra : extra.bodies[b - 1];
            const double mass = hull.mass + part.mass;
            const Vec3 cg = (hull.cg * hull.mass + part.mass_moment) * (1 / mass);
            const Mat3 inertia = hull.inertia_origin + part.inertia + PointInertia(mass, cg) * -1.0;
            loads_[b] = {mass, cg, inertia, inertia.Inverted(), part.force, part.moment - Cross(cg, part.force)};
        }
        if (starting_) FillAirSprings();
        starting_ = false;

        for (std::size_t i = 0; i < doors_.size(); ++i) {
            const double step = dt / model_->doors[i].open_time;
            doors_[i] = std::clamp(doors_[i] + (door_open_[i] ? step : -step), 0.0, 1.0);
        }
        if (model_->trailer) {
            const double step = dt / model_->trailer->leg_time;
            legs_ = std::clamp(legs_ + (legs_down_ ? step : -step), 0.0, 1.0);
        }

        const int count = std::max(1, static_cast<int>(std::lround(dt * kInnerRate)));
        for (int i = 0; i < count; ++i) SubStep(commands, environment, dt / count);
    }

    const State& GetState() const override { return states_[0]; }
    std::vector<std::string> ExtraBodies() const override {
        std::vector<std::string> names;
        for (std::size_t b = 1; b < model_->bodies.size(); ++b) names.push_back(model_->bodies[b].name);
        return names;
    }
    const State& BodyState(std::size_t body) const override { return states_[body]; }

    ControlList Controls() const override {
        ControlList list = {{"steer", ControlType::Continuous, -1, 1, {}},
                            {"throttle", ControlType::Continuous, 0, 1, {}},
                            {"brake", ControlType::Continuous, 0, 1, {}}};
        if (model_->trailer) list.push_back({"trailer_brake", ControlType::Continuous, 0, 1, {}});
        list.push_back({"engine", ControlType::Switch, 0, 1, {}});
        list.push_back({"gear", ControlType::Switch, 0, 0, {"P", "R", "N", "D"}});
        list.push_back({"parking_brake", ControlType::Switch, 0, 1, {}});
        if (model_->retarder) list.push_back({"retarder", ControlType::Switch, 0, static_cast<double>(model_->retarder->stages), {}});
        if (model_->trailer) {
            list.push_back({"trailer_coupled", ControlType::Switch, 0, 1, {}});
            list.push_back({"trailer_legs", ControlType::Switch, 0, 1, {}});  // 1 aşağı
        }
        for (const DoorModel& door : model_->doors) list.push_back({"door_" + door.name, ControlType::Switch, 0, 1, {}});
        return list;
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
            if ((wanted == 'P' || wanted == 'R') && Norm(states_[0].velocity) > kStopped)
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
        if (command.name == "retarder" && model_->retarder) {
            const int stage = static_cast<int>(std::lround(command.value));
            if (stage < 0 || stage > model_->retarder->stages)
                return CommandResult::Reject("retarder kademesi 0 ile " + std::to_string(model_->retarder->stages) + " arasında olmalı");
            if (stage > 0 && !engine_on_) return CommandResult::Reject("retarder yalnızca motor çalışırken devreye girer");
            retarder_stage_ = stage;
            return CommandResult::Accept();
        }
        if (command.name == "trailer_legs" && model_->trailer) return MoveLegs(command.value != 0);
        if (command.name == "trailer_coupled" && model_->trailer) return command.value != 0 ? Couple() : Uncouple();
        for (std::size_t i = 0; i < doors_.size(); ++i) {
            if (command.name != "door_" + model_->doors[i].name) continue;
            const bool open = command.value != 0;
            if (open && Norm(states_[0].velocity) > kStopped) return CommandResult::Reject("kapı yalnızca araç dururken açılır");
            door_open_[i] = open;
            return CommandResult::Accept();
        }
        return MotionModel::Handle(command);
    }

    void WriteReadouts(ReadoutList& out) const override {
        const auto add = [&](std::string name, double value, const char* unit, ReadoutGroup group, std::string text = {}) {
            out.push_back({std::move(name), value, unit, group, std::move(text)});
        };
        using enum ReadoutGroup;
        const State& state_ = states_[0];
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

        if (model_->air_brake) {
            add("air_pressure", air_pressure_, "kPa", Operator);
            add("warning_air_pressure", air_pressure_ < model_->air_brake->spring_pressure, "", Operator);
        }
        if (model_->retarder) add("retarder", retarder_stage_, "", Operator);
        if (!doors_.empty()) add("door_open", AnyDoorOpen(), "", Operator);
        if (model_->trailer) {
            const Vec3 ahead = state_.orientation.ToMatrix().Transposed() * (states_[1].orientation.ToMatrix() * Vec3{1, 0, 0});
            add("trailer_coupled", coupled_, "", Operator);
            add("trailer_angle", -RadToDeg(std::atan2(ahead.y, ahead.x)), "deg", Operator);  // römorkun burnu sağa artı
            add("trailer_legs", legs_, "", Operator);  // 0 toplanmış, 1 inik
            add("trailer_roll", states_[1].RollDeg(), "deg", Instructor);
            add("hitch_load", hitch_force_.z, "N", Instructor);  // çekiciye binen, aşağı artı
            add("hitch_pull", hitch_force_.x, "N", Instructor);  // römorkun geriye çekişi, artı
            add("brake_pressure_trailer", brake_[1], "", Instructor);
        }
        if (model_->air_brake) add("brake_pressure", brake_[0], "", Instructor);

        add("pitch", state_.PitchDeg(), "deg", Instructor);
        add("roll", state_.RollDeg(), "deg", Instructor);
        add("yaw_rate", -RadToDeg(state_.angular_velocity.z), "deg/s", Instructor);
        add("converter_locked", locked_, "", Instructor);

        add("steering", -steer_, "", Visual);  // -1…+1, sağa artı; direksiyon hız sınırından geçmiş
        for (std::size_t i = 0; i < doors_.size(); ++i) add("door." + model_->doors[i].name, doors_[i], "", Visual);
        if (model_->tracks)
            for (int side = 0; side < 2; ++side) {
                const std::string prefix = side == 0 ? "track.sol." : "track.sag.";
                add(prefix + "speed", wheels_[side].spin_rate * AxleOf(0).tire.radius, "m/s", Visual);
                add(prefix + "travel", travel_[side], "m", Visual);  // ileri artı
            }
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const Wheel& wheel = wheels_[i];
            const std::string prefix = "wheel." + AxleOf(i).name + (i % 2 == 0 ? "_sol." : "_sag.");
            add(prefix + "load", wheel.load, "N", Instructor);
            add(prefix + "slip", wheel.slip, "", Instructor);
            add(prefix + "slide", wheel.slide, "m/s", Visual);  // lastiğin yere göre kayma hızı
            add(prefix + "spin", wheel.spin_angle, "rad", Visual);
            add(prefix + "steer", -wheel.steer, "rad", Visual);  // sağa artı
            add(prefix + "travel", wheel.travel, "m", Visual);   // yukarı artı
        }
    }

private:
    struct Body {
        double mass = 0;
        Vec3 cg;
        Mat3 inertia, inverse_inertia;
        Vec3 force, moment;  // ekipmandan, gövde ekseni, ağırlık merkezine göre
    };
    struct Frame {  // alt adımın başındaki duruş ve yeni hızlar, dünya ekseni
        Mat3 rotation;
        Vec3 cg_offset, cg_position, spin;
        Vec3 specific_force, cg_velocity;
    };
    struct Foot {  // römork ayağının yere bastığı nokta
        bool touching = false;
        Vec3 anchor;
    };
    struct Contact {
        bool touching = false;
        Vec3 point, normal, forward, left;  // dünya
        double vx = 0, vy = 0;              // temas noktasının yerdeki hızı
        Friction friction{1, 1};
        double grip = 1;  // zeminin kuru asfalta oranı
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

    bool AnyDoorOpen() const {
        return std::any_of(doors_.begin(), doors_.end(), [](double d) { return d > 0; });
    }
    // Havalı frende basınç düşünce veya römorkun havası kesilince yaylı fren kapanır.
    bool SpringBrake(std::size_t body) const {
        if (body == 1 && !coupled_) return true;
        return model_->air_brake && air_pressure_ < model_->air_brake->spring_pressure;
    }

    CommandResult MoveLegs(bool down) {
        if (Norm(states_[0].velocity) > kStopped && coupled_) return CommandResult::Reject("römork ayakları yalnızca dururken oynatılır");
        if (!down && !coupled_) return CommandResult::Reject("römork çekiciye bağlı değilken ayakları toplanmaz");
        legs_down_ = down;
        return CommandResult::Accept();
    }
    CommandResult Uncouple() {
        if (!coupled_) return CommandResult::Accept();
        if (Norm(states_[0].velocity) > kStopped) return CommandResult::Reject("römork yalnızca dururken bırakılır");
        if (legs_ < 1) return CommandResult::Reject("römork ayakları inik değil");
        coupled_ = false;
        hitch_force_ = {};
        return CommandResult::Accept();
    }
    CommandResult Couple() {
        if (coupled_) return CommandResult::Accept();
        if (Norm(states_[0].velocity) > kStopped) return CommandResult::Reject("römork yalnızca dururken takılır");
        const Vec3 gap = states_[0].orientation.ToMatrix().Transposed() * (PinPosition(1) - PinPosition(0));
        if (std::hypot(gap.x, gap.y) > kCoupleReach || std::abs(gap.z) > kCoupleReach)
            return CommandResult::Reject("king pim beşinci tekerin ağzında değil");
        coupled_ = true;
        return CommandResult::Accept();
    }
    Vec3 PinPosition(std::size_t body) const {
        const State& s = states_[body];
        return s.position + s.orientation.ToMatrix() * (body == 0 ? model_->trailer->hitch : model_->trailer->king_pin);
    }

    // Havalı süspansiyonun körükleri o anki yükü taşıyacak kadar dolu başlar.
    void FillAirSprings() {
        double pin_load = 0, trailer_load = 0;
        if (model_->trailer) {
            pin_load = model_->PinLoad(loads_[1].mass, loads_[1].cg.x);
            trailer_load = model_->TrailerLoad(loads_[1].mass, loads_[1].cg.x);
        }
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const AxleModel& axle = AxleOf(i);
            if (!axle.air_suspension) continue;
            SetSupport(wheels_[i], axle, axle.body == 0 ? model_->LeadLoad(axle, loads_[0].mass, loads_[0].cg.x, pin_load) : trailer_load);
        }
    }
    // Körükte yay sertliği taşıdığı yükle orantılıdır, doğal frekans değişmez.
    static void SetSupport(Wheel& wheel, const AxleModel& axle, double load) {
        wheel.support = std::max(load, 0.2 * axle.static_load);
        const double corner_mass = wheel.support / kGravity;
        wheel.spring = corner_mass * axle.omega * axle.omega;
        wheel.damper = 2 * axle.damping_ratio * corner_mass * axle.omega;
        wheel.bump_spring = axle.bump_ratio * wheel.spring;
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

    void SubStep(const std::vector<double>& commands, const Environment& environment, double dt) {
        for (std::size_t b = 0; b < states_.size(); ++b) {
            Frame& frame = frames_[b];
            frame.rotation = states_[b].orientation.ToMatrix();
            frame.cg_offset = frame.rotation * loads_[b].cg;
            frame.cg_position = states_[b].position + frame.cg_offset;
            frame.spin = frame.rotation * states_[b].angular_velocity;
        }

        Steer(commands[kSteer], dt);
        FindContacts(environment);
        LevelAirSprings(dt);
        UpdateBrakes(commands, dt);
        UpdateSlipControls(dt);
        SpinWheels(DriverThrottle(commands), dt);

        for (std::size_t b = 0; b < states_.size(); ++b) {
            Frame& frame = frames_[b];
            const Body& body = loads_[b];
            Vec3 force = frame.rotation * body.force;
            Vec3 moment = frame.rotation * body.moment;  // ağırlık merkezine göre, dünya ekseni
            for (std::size_t i = 0; i < wheels_.size(); ++i) {
                const Contact& contact = contacts_[i];
                if (!contact.touching || AxleOf(i).body != b) continue;
                const Vec3 f = contact.normal * wheels_[i].load + contact.forward * wheels_[i].force_x + contact.left * wheels_[i].force_y;
                force += f;
                moment += Cross(contact.point - frame.cg_position, f);
            }
            if (b == 1) StandOnLegs(environment, force, moment);
            const ChassisModel& hull = model_->bodies[b];
            const Vec3 drag_arm = frame.rotation * hull.drag_point;
            const Vec3 air = environment.wind - (states_[b].velocity + Cross(frame.spin, drag_arm));
            const Vec3 drag = air * (0.5 * environment.AirAt(states_[b].position.z).density * hull.drag_area * Norm(air));
            force += drag;
            moment += Cross(drag_arm - frame.cg_offset, drag);

            // Yarı örtük Euler: önce hız, sonra konum.
            frame.specific_force = force * (1 / body.mass);
            frame.cg_velocity = states_[b].velocity + Cross(frame.spin, frame.cg_offset) + (frame.specific_force - Vec3{0, 0, kGravity}) * dt;
            Vec3& rate = states_[b].angular_velocity;
            rate += body.inverse_inertia * (frame.rotation.Transposed() * moment - Cross(rate, body.inertia * rate)) * dt;
        }
        if (environment.obstacles)
            for (std::size_t b = 0; b < states_.size(); ++b) HitSolids(b, *environment.obstacles, dt);
        if (coupled_) HoldTrailer(dt);

        for (std::size_t b = 0; b < states_.size(); ++b) {
            const Frame& frame = frames_[b];
            State& state = states_[b];
            state.orientation.Integrate(state.angular_velocity, dt);
            const Mat3 new_rotation = state.orientation.ToMatrix();
            const Vec3 new_offset = new_rotation * loads_[b].cg;
            state.position = frame.cg_position + frame.cg_velocity * dt - new_offset;
            state.velocity = frame.cg_velocity - Cross(new_rotation * state.angular_velocity, new_offset);
            state.acceleration = frame.rotation.Transposed() * frame.specific_force;
        }
    }

    double DriverThrottle(const std::vector<double>& commands) const {
        double throttle = Clamp01(commands[kThrottle]);
        if (model_->speed_limit < 1e8) {
            const double speed = std::abs(Dot(states_[0].velocity, frames_[0].rotation * Vec3{1, 0, 0}));
            throttle *= Clamp01((model_->speed_limit - speed) / 0.5);
        }
        if (model_->door_interlock && AnyDoorOpen()) throttle = 0;
        return throttle;
    }

    // Fren pedalı hidrolikte gecikmesizdir; havalı frende hattın gecikmesinden ve depodaki basınçtan geçer.
    void UpdateBrakes(const std::vector<double>& commands, double dt) {
        const double pedal = Clamp01(commands[kBrake]);
        const double trailer = model_->trailer ? std::max(pedal, Clamp01(commands[kTrailerBrake])) : 0;
        if (!model_->air_brake) {
            brake_[0] = pedal;
            if (model_->trailer) brake_[1] = coupled_ ? trailer : 0;
            return;
        }
        const AirBrakeModel& air = *model_->air_brake;
        const double available = Clamp01(air_pressure_ / kFullPressure);
        double used = 0;
        for (std::size_t b = 0; b < brake_.size(); ++b) {
            const double before = brake_[b];
            brake_[b] = lines_[b].Step(b == 0 ? pedal : coupled_ ? trailer : 0, dt) * available;
            used += std::max(0.0, brake_[b] - before);
        }
        air_pressure_ -= air.use * used / static_cast<double>(brake_.size());
        if (engine_on_) air_pressure_ += air.charge_rate * dt;
        air_pressure_ = std::clamp(air_pressure_, 0.0, air.max_pressure);
    }

    // Katı engel (kaya): gövdenin kenarında engele giren her nokta, giriş hızını ezilerek söndürür ve yüzey boyunca sürtünür.
    void HitSolids(std::size_t b, const IObstacles& solids, double dt) {
        const HullModel& hull = model_->hulls[b];
        Frame& frame = frames_[b];
        const Vec3 centre = states_[b].position + frame.rotation * hull.centre;
        const double lean = hull.reach * std::hypot(frame.rotation.m[2][0], frame.rotation.m[2][1]);
        if (!solids.Overlaps(centre - Vec3{0, 0, lean}, hull.reach, hull.height + 2 * lean)) return;

        struct Touch {
            Vec3 arm, normal;
            double depth;
        };
        std::vector<Touch> touches;
        for (const Vec3& local : hull.outline) {
            const Vec3 at = states_[b].position + frame.rotation * local;
            const auto inside = [&](const Vec3& shift) { return solids.Overlaps(at + shift, HullModel::kProbe, hull.height); };
            if (!inside({})) continue;
            // Yüzeyin baktığı yön: çevredeki boş yönlerin ortalaması. Hepsi doluysa gövdenin ortasına.
            Vec3 normal;
            for (int k = 0; k < 8; ++k)
                if (const Vec3 way{std::cos(k * kPi / 4), std::sin(k * kPi / 4), 0}; !inside(way * kSolidLook)) normal += way;
            if (Norm(normal) < 0.5) normal = {centre.x - at.x, centre.y - at.y, 0};
            normal = Normalized(normal);
            double depth = 0.05;
            while (depth < kSolidLook && inside(normal * depth)) depth += 0.05;
            Vec3 arm = at - frame.cg_position;
            arm.z *= 0.5;  // temas, tabanla ağırlık merkezi arasındadır
            touches.push_back({arm, normal, depth});
        }
        if (touches.empty()) return;

        const Mat3 inverse = frame.rotation * loads_[b].inverse_inertia * frame.rotation.Transposed();
        const double share = 1 - std::pow(1 - kCrushShare, 1.0 / static_cast<double>(touches.size())), before_mass = 1 / loads_[b].mass;
        const Vec3 before = frame.cg_velocity;
        Vec3 spin = frame.rotation * states_[b].angular_velocity;
        const auto looseness = [&](const Vec3& arm, const Vec3& way) { return before_mass + Dot(way, Cross(inverse * Cross(arm, way), arm)); };
        const auto push = [&](const Vec3& arm, const Vec3& impulse) {
            frame.cg_velocity += impulse * before_mass;
            spin += inverse * Cross(arm, impulse);
        };
        for (const Touch& t : touches) {
            const double approach = -Dot(frame.cg_velocity + Cross(spin, t.arm), t.normal);
            const double change = share * (approach + std::min(kPushOutRate * t.depth, kPushOutSpeed));
            if (change <= 0) continue;
            const double impulse = change / looseness(t.arm, t.normal);
            push(t.arm, t.normal * impulse);
            const Vec3 velocity = frame.cg_velocity + Cross(spin, t.arm), slide = velocity - t.normal * Dot(velocity, t.normal);
            if (const double speed = Norm(slide); speed > 1e-6) {
                const Vec3 way = slide * (1 / speed);
                push(t.arm, way * -std::min(kSolidFriction * impulse, speed / looseness(t.arm, way)));
            }
        }
        states_[b].angular_velocity = frame.rotation.Transposed() * spin;
        frame.specific_force += (frame.cg_velocity - before) * (1 / dt);
    }

    // Beşinci teker: king pim yerinden ayrılmaz (noktasal kısıt). Römork sapmada ve yunuslamada serbesttir;
    // yatmada tablanın sertliğiyle çekiciye bağlıdır. İkisi de örtük çözülür, boş ve hafif römorkta da kararlıdır.
    void HoldTrailer(double dt) {
        const TrailerModel& hitch = *model_->trailer;
        Mat3 inverse[2];
        Vec3 spin[2], arm[2];
        for (int b = 0; b < 2; ++b) {
            const Mat3& rotation = frames_[b].rotation;
            inverse[b] = rotation * loads_[b].inverse_inertia * rotation.Transposed();
            spin[b] = rotation * states_[b].angular_velocity;
            arm[b] = rotation * ((b == 0 ? hitch.hitch : hitch.king_pin) - loads_[b].cg);
        }
        // Yatma: römorkun yukarı ekseni, tablanın mili olan çekicinin yan eksenine dik kalmalıdır.
        const Vec3 side = frames_[0].rotation * Vec3{0, 1, 0}, up = frames_[1].rotation * Vec3{0, 0, 1};
        const Vec3 axis = Cross(up, side);
        const double tilt = Dot(up, side), rate = Dot(spin[1] - spin[0], axis);
        const double looseness = Dot(axis, (inverse[0] + inverse[1]) * axis);
        const double grip = hitch.roll_stiffness * dt + hitch.roll_damping;
        roll_moment_ = -(hitch.roll_stiffness * tilt + grip * rate) / (1 + dt * grip * looseness);
        spin[1] += inverse[1] * axis * (roll_moment_ * dt);
        spin[0] -= inverse[0] * axis * (roll_moment_ * dt);
        StopSwing(inverse, spin, dt);

        const Vec3 gap = (frames_[1].cg_position + arm[1]) - (frames_[0].cg_position + arm[0]);
        Vec3 pull = gap * (kJointCorrection / dt);
        if (const double speed = Norm(pull); speed > kJointSpeed) pull = pull * (kJointSpeed / speed);
        const Vec3 slip = frames_[1].cg_velocity + Cross(spin[1], arm[1]) - frames_[0].cg_velocity - Cross(spin[0], arm[0]);
        Mat3 response = Mat3::Diagonal(1, 1, 1) * (1 / loads_[0].mass + 1 / loads_[1].mass);
        for (int b = 0; b < 2; ++b) {
            const Mat3 cross = CrossMatrix(arm[b]);
            response += cross * inverse[b] * cross * -1.0;
        }
        const Vec3 impulse = response.Inverted() * ((slip + pull) * -1.0);
        const double sign[2] = {-1, 1};
        for (int b = 0; b < 2; ++b) {
            const Vec3 push = impulse * sign[b];
            frames_[b].cg_velocity += push * (1 / loads_[b].mass);
            frames_[b].specific_force += push * (1 / (loads_[b].mass * dt));
            spin[b] += inverse[b] * Cross(arm[b], push);
            states_[b].angular_velocity = frames_[b].rotation.Transposed() * spin[b];
        }
        hitch_force_ = frames_[0].rotation.Transposed() * impulse * (1 / dt);  // römorka etkiyen
    }
    // Fazla dönen römorkun yan duvarı kabinin köşesine dayanır: açı sınırı geçerse geri itilir, geri dönüş serbesttir.
    void StopSwing(const Mat3 (&inverse)[2], Vec3 (&spin)[2], double dt) const {
        const Vec3 ahead = frames_[0].rotation.Transposed() * (frames_[1].rotation * Vec3{1, 0, 0});
        const double angle = std::atan2(ahead.y, ahead.x), over = std::abs(angle) - model_->trailer->swing_max;
        if (over <= 0) return;
        const Vec3 axis = frames_[0].rotation * Vec3{0, 0, angle > 0 ? 1.0 : -1.0};
        const double push = Dot(spin[1] - spin[0], axis) + std::min(over * kJointCorrection / dt, kSwingReturn);
        if (push <= 0) return;
        const double impulse = push / Dot(axis, (inverse[0] + inverse[1]) * axis);
        spin[1] -= inverse[1] * axis * impulse;
        spin[0] += inverse[0] * axis * impulse;
    }
    static Mat3 CrossMatrix(const Vec3& v) {
        Mat3 m;
        m.m[0][0] = m.m[1][1] = m.m[2][2] = 0;
        m.m[0][1] = -v.z; m.m[0][2] = v.y;
        m.m[1][0] = v.z;  m.m[1][2] = -v.x;
        m.m[2][0] = -v.y; m.m[2][1] = v.x;
        return m;
    }

    // Ayaklar yaylı destektir; tabanı yere bastığı yerde tutunur, sürtünme sınırını aşınca kayar.
    void StandOnLegs(const Environment& environment, Vec3& force, Vec3& moment) {
        const TrailerModel& model = *model_->trailer;
        const Frame& frame = frames_[1];
        for (int side = 0; side < 2; ++side) {
            Foot& foot = feet_[side];
            const Vec3 local{model.leg_x, side == 0 ? model.leg_half_track : -model.leg_half_track, kLegLift * (1 - legs_)};
            const Vec3 point = states_[1].position + frame.rotation * local;
            const GroundSample ground = environment.terrain->Sample(point.x, point.y);
            const double depth = (ground.height - point.z) * ground.normal.z;
            if (depth <= 0) {
                foot.touching = false;
                continue;
            }
            const Vec3 velocity = states_[1].velocity + Cross(frame.spin, point - states_[1].position);
            const double load = std::max(0.0, model.leg_spring * depth - model.leg_damper * Dot(velocity, ground.normal));
            if (!foot.touching) foot = {true, point};
            const Vec3 stretch = point - foot.anchor;
            const Vec3 slide = stretch - ground.normal * Dot(stretch, ground.normal);
            const Vec3 along = velocity - ground.normal * Dot(velocity, ground.normal);
            Vec3 grip = slide * -model.leg_spring - along * model.leg_damper;
            if (const double size = Norm(grip), limit = model.leg_friction * load; size > limit) {
                grip = grip * (size > 0 ? limit / size : 0);
                foot.anchor = point;
            }
            const Vec3 f = ground.normal * load + grip;
            force += f;
            moment += Cross(point - frame.cg_position, f);
        }
    }

    void Steer(double command, double dt) {
        // steer_ sola artıdır (gövde ekseni), kumanda sağa artı.
        double largest = 0;
        for (const AxleModel& axle : model_->axles) largest = std::max(largest, axle.steer_max);
        if (model_->tracks) largest = model_->tracks->turn_rate;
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

    void FindContacts(const Environment& environment) {
        std::vector<double>& compression_rate = compression_rate_;
        compression_rate.resize(wheels_.size());
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const AxleModel& axle = AxleOf(i);
            const Mat3& rotation = frames_[axle.body].rotation;
            const State& state_ = states_[axle.body];
            const double y = i % 2 == 0 ? axle.half_track : -axle.half_track;
            const Vec3 hub_arm = rotation * Vec3{axle.x, y, axle.tire.radius};
            const Vec3 hub = state_.position + hub_arm;
            const GroundSample ground = environment.terrain->Sample(hub.x, hub.y);
            const double distance = (hub.z - ground.height) * ground.normal.z;
            Contact& contact = contacts_[i];
            contact.normal = ground.normal;
            contact.grip = ground.friction * environment.ground_friction;
            contact.point = hub - ground.normal * distance;
            wheels_[i].travel = axle.tire.radius - distance;

            const Vec3 velocity = state_.velocity + Cross(frames_[axle.body].spin, contact.point - state_.position);
            compression_rate[i] = -Dot(velocity, ground.normal);
            const double cs = std::cos(wheels_[i].steer), sn = std::sin(wheels_[i].steer);
            const Vec3 heading = rotation * Vec3{cs, sn, 0};
            contact.forward = Normalized(heading - ground.normal * Dot(heading, ground.normal));
            contact.left = Cross(ground.normal, contact.forward);
            contact.vx = Dot(velocity, contact.forward);
            contact.vy = Dot(velocity, contact.left);
        }
        for (State& state : states_) state.on_ground = false;
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            const AxleModel& axle = AxleOf(i);
            Wheel& wheel = wheels_[i];
            const Wheel& other = wheels_[i ^ 1];
            // Yay tamamen açılınca tekerlek yerden kesilir.
            const double droop = -wheel.support / wheel.spring;
            Contact& contact = contacts_[i];
            contact.touching = wheel.travel > droop;
            wheel.travel = std::max(wheel.travel, droop);
            wheel.load = 0;
            if (contact.touching) {
                const double bump = std::max(0.0, wheel.travel - axle.bump_travel);
                wheel.load = std::max(0.0, wheel.support + wheel.spring * wheel.travel + wheel.bump_spring * bump +
                                               wheel.damper * compression_rate[i] +
                                               axle.anti_roll * (wheel.travel - std::max(other.travel, droop)));
                states_[axle.body].on_ground = true;
            }
            if (wheel.load <= 0) {
                contact.touching = false;
                wheel.bristle_x = wheel.bristle_y = wheel.force_x = wheel.force_y = wheel.slip = wheel.slide = 0;
                continue;
            }
            const double slip_x = contact.vx - wheel.spin_rate * axle.tire.radius;
            wheel.slide = std::hypot(slip_x, contact.vy);
            contact.friction = FrictionAt(axle.tire, wheel.load, wheel.slide);
            contact.friction.x *= contact.grip;
            contact.friction.y *= contact.grip;
            wheel.slip = -slip_x / std::max(std::abs(contact.vx), kSlipSpeedFloor);
        }
    }

    // Seviye valfleri: araç çökünce körüğe hava basar. İki yan birlikte ayarlanır, virajdaki yatışı düzeltmez.
    void LevelAirSprings(double dt) {
        for (std::size_t i = 0; i + 1 < wheels_.size(); i += 2) {
            const AxleModel& axle = AxleOf(i);
            if (!axle.air_suspension) continue;
            Wheel &left = wheels_[i], &right = wheels_[i + 1];
            const double sag = 0.5 * (left.travel + right.travel);
            const double support = left.support + left.spring * sag * dt / kLevelTime;
            SetSupport(left, axle, support);
            SetSupport(right, axle, support);
        }
    }

    void UpdateSlipControls(double dt) {
        abs_active_ = false;
        const double speed = std::abs(Dot(states_[0].velocity, frames_[0].rotation * Vec3{1, 0, 0}));
        if (model_->abs) {
            const SlipControl& control = *model_->abs;
            for (std::size_t i = 0; i < wheels_.size(); ++i) {
                Wheel& wheel = wheels_[i];
                if ((brake_[AxleOf(i).body] <= 0 && (retarder_stage_ == 0 || !AxleOf(i).driven)) || speed < control.min_speed || !contacts_[i].touching) {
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
        if (const auto& clutch = model_->gearbox.clutch) {
            // Kavrama torku çoğaltmaz; motor devri yükseldikçe daha sıkı basar.
            const double press = Clamp01((engine * kRpm - clutch->engage_low) / (clutch->engage_full - clutch->engage_low));
            const double torque = clutch->max_torque * press * std::clamp((engine - turbine) / kClutchSlip, -1.0, 1.0);
            return {torque, torque};
        }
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
        if (box.cuts_torque && shift_left_ > 0) throttle = 0;
        throttle_ += (throttle * traction_cut_ - throttle_) * std::min(1.0, dt / engine.response);
        const double engine_torque = EngineTorque(throttle_) - steer_load_;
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
        if (box.clutch) inertia += dt * slope;  // sert kavrama türbin yanında da örtük çözülür
    }

    // Tekerlek dönüşü örtük çözülür: lastik uçları serttir, açık çözüm düşük hızda bozulur.
    void SpinWheels(double throttle, double dt) {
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
            limit_[i] = dt * (axle.brake_torque * brake_[axle.body] * wheel.brake_release +
                              tire.rolling_resistance * wheel.load * tire.radius +
                              (parking_brake_ || SpringBrake(axle.body) ? axle.parking_torque : 0) +
                              (selector_ == 'P' && axle.driven ? model_->gearbox.park_torque : 0));
        }

        if (retarder_stage_ > 0 && engine_on_) {
            // Retarder kardandadır: çeken tekerlekleri yavaşlatır, durma hızında biter. ABS onu da bırakır.
            const double torque = model_->retarder->torque * retarder_stage_ / model_->retarder->stages / model_->driven_wheels;
            for (std::size_t i = 0; i < n; ++i)
                if (AxleOf(i).driven)
                    limit_[i] += dt * torque * wheels_[i].brake_release * Clamp01(std::abs(wheels_[i].spin_rate) * AxleOf(i).tire.radius / 3.0);
        }

        if (model_->tracks) return SpinTracks(share * static_cast<double>(n / 2), drive_inertia, dt);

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

    // İki bilinmeyenli aynı çözüm: her paletin torku ve ataleti tekerleklerinin toplamıdır. Direksiyon dişlisi iki paletin
    // hız farkını kendi torku ve motorun gücü yettiğince tutar; direksiyon ortadayken fark sıfırdır.
    void SpinTracks(double share, double drive_inertia, double dt) {
        double inertia[2] = {}, push[2] = {}, limit[2] = {}, speed[2], held[2] = {};
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            inertia[i % 2] += effective_[i];
            push[i % 2] += speed_[i];
            limit[i % 2] += limit_[i];
        }
        const double coupled = share * share * (1 / inertia[0] + 1 / inertia[1]);
        const double gain = drive_inertia / (1 + drive_inertia * coupled) * share * share;
        double response[2][2];
        for (int a = 0; a < 2; ++a)
            for (int b = 0; b < 2; ++b) response[a][b] = (a == b ? 1 / inertia[a] : 0) - gain / (inertia[a] * inertia[b]);
        const auto apply = [&](double left, double right) {
            for (int a = 0; a < 2; ++a) speed[a] += response[a][0] * left + response[a][1] * right;
        };
        speed[0] = wheels_[0].spin_rate;
        speed[1] = wheels_[1].spin_rate;
        apply(push[0], push[1]);

        const TrackModel& track = *model_->tracks;
        const double radius = AxleOf(0).tire.radius;
        const double forward = std::abs(Dot(states_[0].velocity, frames_[0].rotation * Vec3{1, 0, 0}));
        const double turn = std::min(track.turn_rate, track.lateral / std::max(forward, 0.1));
        const double wanted = -2 * steer_ * turn * track.half_width / radius;  // sol eksi sağ; steer_ sola artı
        const bool steering = engine_on_ && selector_ != 'P';
        // Direksiyonun payı rölantinin altında sıfırdır, iki katında tamdır: motoru boğmaz, önce devirlenmesini bekler.
        const double alive = std::clamp((engine_speed_ * kRpm / model_->engine.idle_rpm - 0.85) / 1.15, 0.0, 1.0);
        const double power = steering ? alive * std::max(0.0, Interpolate(model_->engine.torque, engine_speed_ * kRpm)) * engine_speed_ : 0;
        const double before = std::abs(speed[0] - speed[1]);
        const double steer_limit = steering ? dt * std::min(track.steer_torque, power / std::max(before, 0.1)) : 0;
        const double difference = response[0][0] + response[1][1] - 2 * response[0][1];
        double steer = 0;
        for (int iteration = 0; iteration < kBrakeIterations; ++iteration) {
            const double next = std::clamp(steer + (wanted - (speed[0] - speed[1])) / difference, -steer_limit, steer_limit);
            apply(next - steer, steer - next);
            steer = next;
            for (int a = 0; a < 2; ++a) {
                const double stop = std::clamp(held[a] - speed[a] / response[a][a], -limit[a], limit[a]);
                apply(a == 0 ? stop - held[0] : 0, a == 1 ? stop - held[1] : 0);
                held[a] = stop;
            }
        }
        // Dişlinin iki palete verdiği ters torklar hız farkıyla güç çeker; motor bunu bir sonraki adımda duyar.
        steer_load_ = engine_speed_ > 1 ? std::max(0.0, steer / dt * (speed[0] - speed[1])) / engine_speed_ : 0;
        for (std::size_t i = 0; i < wheels_.size(); ++i) {
            speed_[i] = speed[i % 2];
            UpdateWheel(i, dt);
        }
        for (int a = 0; a < 2; ++a) travel_[a] += speed[a] * radius * dt;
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
    std::vector<State> states_;  // 0 araç, 1 römork
    std::vector<Body> loads_;
    std::vector<Frame> frames_;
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
    bool starting_ = false;

    std::vector<double> brake_;     // gövde başına fren silindirindeki basınç, 0-1
    std::vector<BrakeLine> lines_;  // yalnızca havalı frende
    double air_pressure_ = 0;       // kPa
    int retarder_stage_ = 0;
    std::vector<double> doors_;     // 0 kapalı, 1 açık
    std::vector<bool> door_open_;
    bool coupled_ = false, legs_down_ = false;
    double legs_ = 0;               // 0 toplanmış, 1 inik
    Foot feet_[2];
    double travel_[2] = {};         // m, paletlerin aldığı yol, sol ve sağ
    double steer_load_ = 0;         // N·m, direksiyon dişlisinin motordan çektiği
    double roll_moment_ = 0;        // N·m, tablanın römorka verdiği
    Vec3 hitch_force_;              // N, römorka etkiyen, çekicinin ekseni
};

REGISTER_MOTION("ground", GroundMotion);

}  // namespace

void LinkGroundMotion() {}

}  // namespace simcore
