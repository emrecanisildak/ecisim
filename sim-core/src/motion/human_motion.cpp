// Kişi: yönü ve duruşu olan tek gövde (Design.md 14). Bacaklar animasyondadır; konumu yalnızca bu model yazar.
// state.position ayakların yere bastığı noktadır, otururken koltuktaki ağırlık merkezi.
#include <algorithm>
#include <array>
#include <cmath>
#include <memory>
#include <optional>

#include "human_model.h"
#include "simcore/motion_model.h"

namespace simcore {
namespace {

enum Command { kForward, kRight, kTurn, kLookYaw, kLookPitch, kCommandCount };

constexpr double kStanding = 0.1;          // m/s, altında yerinde dönülür
constexpr double kRunning = 2.0;           // m/s, yürüyüşten koşuya geçiş
constexpr double kMuscleEfficiency = 0.25; // kaldırma işinin harcanan enerjiye oranı
constexpr double kNeckRate = 240;          // °/s
constexpr double kThin = 0.05;             // m, engel ararken kullanılan ince silindir
constexpr double kSkin = 0.01;             // m, engele bırakılan boşluk
constexpr double kPredictStep = 0.1;       // s
constexpr double kStairMemory = 0.6;       // m, son basamaktan sonra merdivende sayılan yol

// Eğimde tercih edilen tempo, düz yola göre (Tobler).
double SlopeTempo(double grade) { return std::exp(-3.5 * std::abs(grade + 0.05)) / std::exp(-0.175); }

// Yolu önceden belli hareket: engel aşma, merdivene tutunma. Noktalar arası yumuşak geçilir.
struct Glide {
    std::vector<Vec3> points;
    std::vector<double> until;  // her parçanın bittiği an, s
    double time = 0;
    double exit_speed = 0;      // bitince ileri hız, m/s
    double end_heading = 0;     // rad
    bool to_ladder = false;
    bool vault = false;

    Vec3 At(double t) const {
        double begin = 0;
        for (std::size_t i = 0; i < until.size(); ++i) {
            if (t < until[i]) {
                const double u = (t - begin) / (until[i] - begin), s = u * u * (3 - 2 * u);
                return points[i] + (points[i + 1] - points[i]) * s;
            }
            begin = until[i];
        }
        return points.back();
    }
};

class HumanMotion : public MotionModel {
public:
    void Configure(const Definition& definition) override {
        model_ = std::make_unique<const HumanModel>(definition);
        profile_ = {model_->comfort, model_->march, model_->critical, model_->max_speed};
        UpdateLoad(0);
    }

    void Reset(const StartState& start, const Environment& environment) override {
        environment_ = &environment;
        position_ = start.position;
        heading_ = DegToRad(start.heading_deg);
        const Vec3 forward = Forward();
        velocity_ = {forward.x * start.speed, forward.y * start.speed, 0};
        energy_ = 1;
        posture_ = target_ = Posture::Standing;
        progress_ = 1;
        gait_ = Gait::Walk;
        look_yaw_ = look_pitch_ = distance_ = turn_rate_ = landing_ = stairs_left_ = 0;
        glide_.reset();
        ladder_.reset();
        gesture_ = -1;
        carried_ = half_ = false;
        const double floor = Floor(position_, posture_, heading_, StepOf(posture_));
        grounded_ = position_.z - floor < StepOf(posture_);
        if (grounded_) position_.z = floor;
        commands_.fill(0);
        Publish(position_, 0);
    }

    // 60 Hz çalışır: dünya adımı 120 Hz ise iki adımda bir hesaplar, arada yolun yarısını yayınlar.
    void Step(const Contributions& contributions, const std::vector<double>& commands, const Environment& environment, double dt) override {
        environment_ = &environment;
        std::copy_n(commands.begin(), kCommandCount, commands_.begin());
        if (half_) {
            half_ = false;
            if (!carried_) state_.position = position_;
            return;
        }
        ReadEquipment(contributions);
        const bool slow = dt < 1.0 / 90;
        const double step = slow ? 2 * dt : dt;
        const Vec3 before = position_;
        UpdateTimers(step);
        if (carried_) {
            Spend(0, step);
            half_ = slow;
            return;
        }
        const Vec3 old = velocity_;
        if (glide_) Follow(step);
        else if (ladder_) Climb(step);
        else Walk(step);
        const Vec3 change = (velocity_ - old) * (1 / step);
        Publish(slow ? (before + position_) * 0.5 : position_, step);
        const Vec3 forward = Forward();
        state_.acceleration = {change.x * forward.x + change.y * forward.y, change.x * forward.y - change.y * forward.x, grounded_ || ladder_ ? kGravity : 0};
        half_ = slow;
    }

    const State& GetState() const override { return state_; }

    ControlList Controls() const override {
        ControlList list = {{"move_forward", ControlType::Continuous, -1, 1, {}}, {"move_right", ControlType::Continuous, -1, 1, {}},
                            {"turn", ControlType::Continuous, -1, 1, {}},         {"look_yaw", ControlType::Continuous, -1, 1, {}},
                            {"look_pitch", ControlType::Continuous, -1, 1, {}},
                            {"gait", ControlType::Switch, 0, 3, {std::begin(kGaitNames), std::end(kGaitNames)}},
                            {"posture", ControlType::Switch, 0, 4, {std::begin(kPostureNames), std::end(kPostureNames)}},
                            {"jump", ControlType::Switch, 0, 1, {}},
                            {"vault", ControlType::Switch, 0, 1, {}},
                            {"ladder", ControlType::Switch, 0, 1, {}}};
        if (model_ && !model_->gestures.empty()) {
            ControlInfo gesture{"gesture", ControlType::Switch, 0, 1, {}};
            for (const GestureModel& item : model_->gestures) gesture.options.push_back(item.name);
            list.push_back(std::move(gesture));
        }
        if (model_ && !model_->walk_by_age.empty()) list.push_back({"profile", ControlType::Switch, 0, 120, {"erkek", "kadin"}});
        return list;
    }

    CommandResult OnCommand(std::size_t index, double value) override {
        if (carried_ && value != 0 && index != kLookYaw && index != kLookPitch) return CommandResult::Reject("koltukta oturuyor");
        return CommandResult::Accept();
    }

    CommandResult Handle(const ControlCommand& command) override {
        if (command.name == "profile") return SetProfile(command.value, command.text);
        if (command.name == "gesture") return StartGesture(command.text);
        if (command.name != "gait" && command.name != "posture" && command.name != "jump" && command.name != "vault" && command.name != "ladder")
            return MotionModel::Handle(command);
        if (carried_) return CommandResult::Reject("koltukta oturuyor");
        if (command.name == "gait") return SetGait(command.text);
        if (command.name == "ladder" && command.value < 0.5) {
            if (!ladder_) return CommandResult::Reject("merdivende değil");
            ladder_.reset();
            return CommandResult::Accept();
        }
        if (glide_) return CommandResult::Reject("başlayan hareket bitmedi");
        if (ladder_) return CommandResult::Reject("merdivende");
        if (!grounded_) return CommandResult::Reject("ayakları yerde değil");
        if (command.name == "posture") return SetPosture(command.text);
        if (command.value < 0.5) return CommandResult::Accept();
        if (target_ != Posture::Standing || progress_ < 1) return CommandResult::Reject("ayakta değil");
        if (fitting_) return CommandResult::Reject("ekipman takıyor");
        if (command.name == "jump") return Jump();
        return command.name == "vault" ? Vault() : GrabLadder(command.text);
    }

    void OnEquipment(const std::vector<std::string>& mounts) override {
        full_hands_ = 0;
        for (const std::string& hand : model_->hands) full_hands_ += static_cast<int>(std::count(mounts.begin(), mounts.end(), hand));
    }

    bool CanBeCarried() const override { return true; }

    bool Carry(const State* seat) override {
        if (seat) {
            state_ = *seat;
            position_ = seat->position;
            heading_ = DegToRad(seat->HeadingDeg());
            if (!carried_) {
                glide_.reset();
                ladder_.reset();
                posture_ = target_ = Posture::Standing;
                progress_ = 1;
            }
            carried_ = true;
        } else if (carried_) {
            carried_ = half_ = false;
            velocity_ = {};
            grounded_ = false;  // ilk adımda yere basar
            Publish(position_, 0);
        }
        return true;
    }

    bool CanStandAt(const Vec3& position, double heading_deg, const Environment& environment) const override {
        const double heading = DegToRad(heading_deg);
        Vec3 foot = position;
        foot.z = std::max(foot.z, FloorIn(environment, foot, Posture::Standing, heading, StepOf(Posture::Standing)));
        return FitsIn(environment, foot, heading, Posture::Standing);
    }

    void PredictPath(std::vector<Vec3>& out) const override {
        if (carried_) return;
        Vec3 position = position_, velocity = velocity_;
        double heading = heading_;
        for (int i = 1; i <= 10; ++i) {
            if (glide_) {
                position = glide_->At(glide_->time + i * kPredictStep);
            } else if (!ladder_) {
                if (grounded_) Accelerate(velocity, heading, kPredictStep);
                position += Vec3{velocity.x, velocity.y, grounded_ ? 0 : velocity_.z} * kPredictStep;
            }
            out.push_back(position);
        }
    }

    void WriteReadouts(ReadoutList& out) const override {
        const auto add = [&](const char* name, double value, const char* unit, ReadoutGroup group, const char* text = "") {
            out.push_back({name, value, unit, group, text});
        };
        using enum ReadoutGroup;
        const Posture shown = progress_ >= 0.5 ? target_ : posture_;
        const Gait gait = AllowedGait();
        add("speed", std::hypot(velocity_.x, velocity_.y), "m/s", Operator);
        add("energy", energy_, "", Operator);
        add("load_kg", load_ * model_->mass, "kg", Operator);
        add("top_speed", TiredTop(Top()), "m/s", Operator);
        add("gait", static_cast<double>(gait), "", Operator, kGaitNames[static_cast<int>(gait)]);
        add("posture", static_cast<double>(shown), "", Operator, kPostureNames[static_cast<int>(shown)]);
        add("free_hands", FreeHands(), "", Operator);
        add("seated", carried_, "", Operator);
        add("airborne", !carried_ && !grounded_ && !ladder_ && !glide_, "", Visual);
        add("posture_from", static_cast<double>(posture_), "", Visual, kPostureNames[static_cast<int>(posture_)]);
        add("posture_to", static_cast<double>(target_), "", Visual, kPostureNames[static_cast<int>(target_)]);
        add("posture_progress", progress_, "", Visual);
        add("height", Height(), "m", Visual);
        add("look_yaw", look_yaw_, "°", Visual);
        add("look_pitch", look_pitch_, "°", Visual);
        add("turn_rate", RadToDeg(turn_rate_), "°/s", Visual);
        add("distance", distance_, "m", Visual);  // adım döngüsü bununla ilerlerse ayak kaymaz
        add("vault", glide_ && glide_->vault ? glide_->time / glide_->until.back() : 0, "", Visual);
        add("ladder", ladder_ ? ladder_->along : -1, "m", Visual);
        const bool gesturing = gesture_ >= 0;
        add("gesture", gesturing ? gesture_time_ / model_->gestures[static_cast<std::size_t>(gesture_)].seconds : 0, "", Visual,
            gesturing ? model_->gestures[static_cast<std::size_t>(gesture_)].name.c_str() : "");
        add("landing_speed", landing_, "m/s", Instructor);
    }

private:
    struct OnLadder {
        Vec3 foot, axis;  // tırmananın ayak noktası, birim yön
        double length = 0, along = 0;
    };
    struct Profile {
        double comfort = 0, march = 0, critical = 0, max_speed = 0;
    };

    Vec3 Forward() const { return Direction(heading_); }
    static Vec3 Direction(double heading) { return {std::cos(heading), -std::sin(heading), 0}; }
    const PostureModel& Shape(Posture p) const { return model_->postures[static_cast<int>(p)]; }
    double StepOf(Posture p) const { return std::min(model_->step, Shape(p).height / 3); }
    double Height() const { return Shape(posture_).height + (Shape(target_).height - Shape(posture_).height) * progress_; }
    int FreeHands() const { return std::clamp(std::min(static_cast<int>(model_->hands.size()) - full_hands_, hands_limit_), 0, 2); }

    // Yatık gövde yön doğrultusunda dizilmiş dairelerle denetlenir.
    template <class Visit>
    bool EachCircle(const Vec3& foot, double heading, Posture p, Visit visit) const {
        const PostureModel& shape = Shape(p);
        const double half = shape.length / 2 - shape.radius;
        if (half <= 0) return visit(foot, shape);
        const int count = static_cast<int>(std::ceil(4 * half / shape.radius)) + 1;
        const Vec3 along = Direction(heading);
        for (int i = 0; i < count; ++i)
            if (!visit(foot + along * (-half + 2 * half * i / (count - 1)), shape)) return false;
        return true;
    }
    bool FitsIn(const Environment& world, const Vec3& foot, double heading, Posture p) const {
        if (!world.obstacles) return true;
        return EachCircle(foot, heading, p, [&](const Vec3& c, const PostureModel& s) { return !world.obstacles->Overlaps(c, s.radius, s.height); });
    }
    bool Fits(const Vec3& foot, double heading, Posture p) const { return FitsIn(*environment_, foot, heading, p); }
    bool FitsNow(const Vec3& foot, double heading) const {
        return Fits(foot, heading, target_) && (progress_ >= 1 || Fits(foot, heading, posture_));
    }
    double FloorIn(const Environment& world, const Vec3& foot, Posture p, double heading, double reach) const {
        double floor = world.terrain ? world.terrain->Sample(foot.x, foot.y).height : 0;
        if (world.obstacles)
            EachCircle(foot, heading, p, [&](const Vec3& c, const PostureModel& s) {
                floor = std::max(floor, world.obstacles->Support(c, s.radius, reach));
                return true;
            });
        return floor;
    }
    double Floor(const Vec3& foot, Posture p, double heading, double reach) const { return FloorIn(*environment_, foot, p, heading, reach); }
    double FloorNow(const Vec3& foot, double heading, double reach) const {
        const double floor = Floor(foot, target_, heading, reach);
        return progress_ >= 1 ? floor : std::max(floor, Floor(foot, posture_, heading, reach));
    }
    double StepNow() const { return progress_ >= 1 ? StepOf(target_) : std::min(StepOf(target_), StepOf(posture_)); }

    void ReadEquipment(const Contributions& c) {
        UpdateLoad(c.mass / model_->mass);
        fitting_ = c.fitting;
        max_gait_ = 3;
        posture_min_ = 0;
        posture_max_ = 4;
        hands_limit_ = 2;
        for (const Limit& limit : c.limits) {
            if (limit.name == "max_gait") max_gait_ = static_cast<int>(std::clamp(limit.max, 0.0, 3.0));
            else if (limit.name == "posture") {
                posture_min_ = static_cast<int>(std::clamp(limit.min, 0.0, 4.0));
                posture_max_ = static_cast<int>(std::clamp(limit.max, 0.0, 4.0));
            } else if (limit.name == "hands") hands_limit_ = static_cast<int>(std::clamp(limit.max, 0.0, 2.0));
        }
        if (fitting_) max_gait_ = 0;
    }

    void UpdateLoad(double load) {
        if (load == load_ && walk_speed_ > 0) return;
        load_ = load;
        walk_speed_ = SpeedFor(profile_.comfort, 0, load_, 0.05, 2.5, WalkCost);
        march_speed_ = SpeedFor(profile_.march, 0, load_, 0.05, 2.5, WalkCost);
    }

    Gait AllowedGait() const { return static_cast<Gait>(std::min(static_cast<int>(gait_), max_gait_)); }
    double Top() const { return profile_.max_speed * model_->LoadFactor(load_); }

    // Depo azaldıkça en yüksek hız sürdürülebilir koşuya iner.
    double TiredTop(double top, double grade = 0) const {
        if (energy_ >= 0.3) return top;
        const double lasting = std::min(top, SustainedRun(grade));
        return lasting + (top - lasting) * (energy_ / 0.3);
    }
    double SustainedRun(double grade) const { return profile_.critical / RunCost(1, grade, load_); }

    double GaitSpeed(double grade) const {
        const double top = TiredTop(Top(), grade);
        double speed = top;
        switch (AllowedGait()) {
            case Gait::Walk: speed = walk_speed_ * SlopeTempo(grade); break;
            case Gait::March: speed = march_speed_ * SlopeTempo(grade); break;
            case Gait::Run: speed = SustainedRun(grade); break;
            case Gait::Sprint: break;
        }
        const double posture = progress_ >= 1 ? Shape(target_).speed : std::min(Shape(target_).speed, Shape(posture_).speed);
        return std::min({speed, top, posture * model_->LoadFactor(load_)}) * (stairs_left_ > 0 ? model_->stairs_factor / std::hypot(1, stairs_grade_) : 1);
    }

    double GradeAlong(const Vec3& position, const Vec3& direction) const {
        if (!on_terrain_ || !environment_->terrain) return 0;
        const Vec3 n = environment_->terrain->Sample(position.x, position.y).normal;
        return n.z > 0.05 ? -(n.x * direction.x + n.y * direction.y) / n.z : 0;
    }

    double TurnRate(double speed) const {
        if (speed >= kRunning) return model_->lateral / (1 + load_) / speed;
        const double blend = std::clamp((speed - kStanding) / 0.4, 0.0, 1.0);
        return model_->standing_turn + (model_->walk_turn - model_->standing_turn) * blend;
    }

    // Ek A.7: istenen hıza yaklaşma; hızlanma üstel, frenleme ve yana dönüş sınırlı. Gövdenin dönüş hızını verir, rad/s.
    double Accelerate(Vec3& velocity, double& heading, double dt) const {
        const double speed = std::hypot(velocity.x, velocity.y);
        double turn_rate = commands_[kTurn] * TurnRate(speed);
        if (turn_rate != 0 && !FitsNow(position_, heading + turn_rate * dt)) turn_rate = 0;
        heading += turn_rate * dt;

        double ahead = commands_[kForward], right = commands_[kRight];
        const double amount = std::hypot(ahead, right);
        Vec3 wish;
        double want = 0;
        if (amount > 1e-3) {
            ahead /= amount;
            right /= amount;
            // Yana ve geriye hız sınırı daha düşüktür; ara yönlerde elips.
            const double limit = 1 / std::hypot(ahead / (ahead < 0 ? model_->backward : 1), right / model_->sideways);
            const Vec3 forward = Direction(heading);
            wish = forward * ahead + Vec3{forward.y, -forward.x, 0} * right;
            want = GaitSpeed(GradeAlong(position_, wish)) * limit * std::min(amount, 1.0);
        }
        const Vec3 axis = speed > kStanding ? velocity * (1 / speed) : want > 0 ? wish : Forward();
        const Vec3 gap = wish * want - Vec3{velocity.x, velocity.y, 0};
        double along = gap.x * axis.x + gap.y * axis.y, across = -gap.x * axis.y + gap.y * axis.x;
        const double top = Top();
        const double tau = model_->Acceleration(load_);
        along = along > 0 ? std::min(along, (top - std::min(speed, top)) * (1 - std::exp(-dt / tau)))
                          : std::max(along, -model_->brake * dt / (1 + load_));
        double lateral = model_->lateral / (1 + load_);
        if (speed < kRunning) lateral = std::min(lateral, model_->walk_turn * std::max(speed, 0.5));
        across = std::clamp(across, -lateral * dt, lateral * dt);
        velocity.x += along * axis.x - across * axis.y;
        velocity.y += along * axis.y + across * axis.x;
        return turn_rate;
    }

    void Walk(double dt) {
        turn_rate_ = grounded_ ? Accelerate(velocity_, heading_, dt) : 0;
        const double before_z = position_.z;
        MoveFlat(dt);
        const double step = StepNow();
        const double floor = FloorNow(position_, heading_, step);
        const double speed = std::hypot(velocity_.x, velocity_.y);
        if (grounded_ && position_.z - floor <= step) {
            const double ground = environment_->terrain ? environment_->terrain->Sample(position_.x, position_.y).height : 0;
            on_terrain_ = floor <= ground + 1e-6;
            const double grade = speed > kStanding ? GradeAlong(position_, velocity_ * (1 / speed)) : 0;
            // Yamacın açıklamadığı yükseklik farkı basamaktır.
            const double rise = floor - before_z - grade * speed * dt;
            since_step_ += speed * dt;
            if (std::abs(rise) > 0.05 && speed > 0) {
                stairs_grade_ = stairs_left_ > 0 && since_step_ > 0.1 ? std::clamp(rise / since_step_, -1.5, 1.5) : std::copysign(0.6, rise);
                stairs_left_ = kStairMemory;
                since_step_ = 0;
            } else {
                stairs_left_ = std::max(0.0, stairs_left_ - speed * dt);
            }
            position_.z = floor;
            velocity_.z = grade * speed;
            const double posture = progress_ >= 1 ? Shape(target_).effort : std::max(Shape(target_).effort, Shape(posture_).effort);
            const double climb = stairs_left_ > 0 ? std::max(0.0, stairs_grade_) * speed : 0;
            Spend(MoveCost(speed, grade, load_) * posture + LiftPower(climb), dt);
        } else {
            Fall(floor, dt);
        }
        distance_ += speed * dt;
    }

    void Fall(double floor, double dt) {
        if (grounded_) velocity_.z = 0;
        grounded_ = on_terrain_ = false;
        velocity_.z -= kGravity * dt;
        Vec3 next = position_;
        next.z += velocity_.z * dt;
        if (velocity_.z > 0 && !FitsNow(next, heading_)) {
            velocity_.z = 0;
            next.z = position_.z;
        }
        if (velocity_.z <= 0 && next.z <= floor) {
            next.z = floor;
            landing_ = -velocity_.z;
            velocity_.z = 0;
            grounded_ = on_terrain_ = true;
        }
        position_ = next;
        Spend(0, dt);
    }

    bool Passable(const Vec3& next, const Vec3& direction) const {
        const double step = StepNow();
        const double floor = FloorNow(next, heading_, step);
        if (floor - position_.z > step) return false;
        if (grounded_ && GradeAlong(next, direction) > model_->max_slope) return false;
        return FitsNow({next.x, next.y, std::max(floor, grounded_ && position_.z - floor <= step ? floor : position_.z)}, heading_);
    }

    // Engele çarpınca boyunca kayar.
    void MoveFlat(double dt) {
        const double speed = std::hypot(velocity_.x, velocity_.y);
        if (speed < 1e-6) return;
        const Vec3 direction{velocity_.x / speed, velocity_.y / speed, 0};
        if (grounded_ && GradeAlong(position_, direction) > model_->max_slope) {
            velocity_.x = velocity_.y = 0;
            return;
        }
        // Bir cismin içinde kalan (üstüne kaya gelen) kişi dışarı yürüyebilir.
        const bool stuck = environment_->obstacles && !FitsNow(position_, heading_);
        for (const double degrees : {0.0, 10.0, -10.0, 20.0, -20.0, 35.0, -35.0, 50.0, -50.0, 65.0, -65.0, 80.0, -80.0}) {
            const double angle = DegToRad(degrees), c = std::cos(angle), s = std::sin(angle);
            const Vec3 turned{direction.x * c - direction.y * s, direction.x * s + direction.y * c, 0};
            const Vec3 next = position_ + turned * (speed * c * dt);
            if (!stuck && !Passable(next, turned)) continue;
            position_.x = next.x;
            position_.y = next.y;
            velocity_.x = turned.x * speed * c;
            velocity_.y = turned.y * speed * c;
            return;
        }
        velocity_.x = velocity_.y = 0;
    }

    // power: W/kg; sürdürülebilir gücün üstü depoyu boşaltır, altı doldurur.
    void Spend(double power, double dt) {
        const double over = power - profile_.critical;
        energy_ = std::clamp(energy_ - (over > 0 ? over : model_->recovery * over * (1 - energy_)) * dt / model_->store, 0.0, 1.0);
    }
    double LiftPower(double climb) const { return kGravity * climb * (1 + load_) / kMuscleEfficiency; }  // climb: m/s
    void Lift(double metres) { energy_ = std::max(0.0, energy_ - LiftPower(metres) / model_->store); }

    void UpdateTimers(double dt) {
        if (progress_ < 1) {
            const double time = std::abs(Shape(target_).from_standing - Shape(posture_).from_standing) * (1 + load_);
            progress_ = time > 0 ? std::min(1.0, progress_ + dt / time) : 1;
            if (progress_ >= 1) posture_ = target_;
        }
        if (gesture_ >= 0 && (gesture_time_ += dt) >= model_->gestures[static_cast<std::size_t>(gesture_)].seconds) gesture_ = -1;
        const auto turn = [&](double& angle, double target) { angle += std::clamp(target - angle, -kNeckRate * dt, kNeckRate * dt); };
        turn(look_yaw_, commands_[kLookYaw] * model_->look_yaw);
        turn(look_pitch_, commands_[kLookPitch] * (commands_[kLookPitch] < 0 ? model_->look_down : model_->look_up));
    }

    void Publish(const Vec3& position, double dt) {
        state_.position = position;
        state_.orientation = OrientationFrom(RadToDeg(heading_), {0, 0, 1});
        state_.velocity = velocity_;
        state_.angular_velocity = {0, 0, dt > 0 ? -turn_rate_ : 0};
        state_.on_ground = grounded_ && !glide_ && !ladder_;
    }

    // --- Komutlar ---

    template <class Names>
    static int Index(const Names& names, const std::string& name) {
        const auto it = std::find(std::begin(names), std::end(names), name);
        return it == std::end(names) ? -1 : static_cast<int>(it - std::begin(names));
    }

    CommandResult SetGait(const std::string& name) {
        const int gait = Index(kGaitNames, name);
        if (gait < 0) return CommandResult::Reject("'" + name + "' adlı tempo yok");
        if (gait > max_gait_) return CommandResult::Reject("takılı ekipman bu tempoya izin vermiyor");
        if (gait >= static_cast<int>(Gait::Run) && target_ > Posture::Stooped) return CommandResult::Reject("bu duruşta koşulmaz");
        gait_ = static_cast<Gait>(gait);
        return CommandResult::Accept();
    }

    CommandResult SetPosture(const std::string& name) {
        const int index = Index(kPostureNames, name);
        if (index < 0) return CommandResult::Reject("'" + name + "' adlı duruş yok");
        const Posture wanted = static_cast<Posture>(index);
        if (wanted == target_) return CommandResult::Accept();
        if (index < posture_min_ || index > posture_max_) return CommandResult::Reject("takılı ekipman bu duruşa izin vermiyor");
        if (progress_ < 1 && wanted != posture_) return CommandResult::Reject("önceki duruş değişimi bitmedi");
        Vec3 foot = position_;
        foot.z = Floor(foot, wanted, heading_, StepOf(wanted));
        if (foot.z < position_.z) foot.z = position_.z;
        if (!Fits(foot, heading_, wanted)) return CommandResult::Reject("bu duruş için yer yok");
        if (progress_ < 1) {
            std::swap(posture_, target_);
            progress_ = 1 - progress_;
        } else {
            target_ = wanted;
            progress_ = 0;
        }
        if (target_ > Posture::Stooped && gait_ > Gait::March) gait_ = Gait::March;
        position_.z = foot.z;
        return CommandResult::Accept();
    }

    CommandResult Jump() {
        velocity_.z = std::sqrt(2 * kGravity * model_->jump / (1 + load_));
        grounded_ = false;
        Lift(model_->jump / (1 + load_));
        return CommandResult::Accept();
    }

    CommandResult Vault() {
        if (FreeHands() < 1) return CommandResult::Reject("boş eli yok");
        const IObstacles* const obstacles = environment_->obstacles;
        const Vec3 forward = Forward();
        const double radius = Shape(Posture::Standing).radius;
        const auto at = [&](double ahead, double up) { return position_ + forward * ahead + Vec3{0, 0, up}; };
        const double low = model_->step + kSkin;
        double near_edge = -1;
        for (double d = radius; obstacles && d <= radius + model_->reach; d += kThin)
            if (obstacles->Overlaps(at(d, low), kThin, model_->vault - low)) {
                near_edge = d;
                break;
            }
        if (near_edge < 0) return CommandResult::Reject("önünde aşılacak engel yok");
        double top = model_->vault + kSkin;
        const auto blocked = [&](double z) { return obstacles->Overlaps(at(near_edge + kThin, z), kThin, kThin); };
        if (blocked(top)) return CommandResult::Reject("engel aşabileceğinden yüksek");
        while (top - 0.02 > low && !blocked(top - 0.02)) top -= 0.02;
        for (double d = near_edge + radius; d <= near_edge + model_->reach + 2 * radius; d += kThin) {
            Vec3 landing = at(d, model_->step);
            landing.z = Floor({landing.x, landing.y, position_.z}, Posture::Standing, heading_, model_->step);
            if (position_.z - landing.z > model_->vault) break;
            if (!Fits(landing, heading_, Posture::Standing)) continue;
            for (double over = 0; over <= d; over += radius)
                if (!Fits(at(over, top), heading_, Posture::Crouched)) return CommandResult::Reject("engelin üstünde yer yok");
            Glide glide;
            glide.points = {position_, at(0, top), at(d, top), landing};
            const double time = model_->vault_time * (1 + load_);
            glide.until = {0.35 * time, 0.75 * time, time};
            glide.exit_speed = std::min(walk_speed_, std::hypot(velocity_.x, velocity_.y));
            glide.end_heading = heading_;
            glide.vault = true;
            Lift(top);
            glide_ = std::move(glide);
            return CommandResult::Accept();
        }
        return CommandResult::Reject("engelin arkası boş değil");
    }

    CommandResult GrabLadder(const std::string& name) {
        if (FreeHands() < 1) return CommandResult::Reject("boş eli yok");
        const double radius = Shape(Posture::Standing).radius;
        std::optional<OnLadder> best;
        double best_gap = model_->reach + radius, best_heading = 0;
        if (environment_->ladders)
            for (const Ladder& ladder : *environment_->ladders) {
                if (!name.empty() && ladder.name != name) continue;
                OnLadder grip;
                const double heading = DegToRad(ladder.heading_deg);
                grip.axis = Normalized(ladder.top - ladder.foot);
                grip.length = Norm(ladder.top - ladder.foot);
                grip.foot = ladder.foot - Direction(heading) * (radius + kThin);
                for (const double along : {0.0, grip.length}) {
                    const Vec3 gap = grip.foot + grip.axis * along - position_;
                    const double flat = std::hypot(gap.x, gap.y);
                    if (std::abs(gap.z) > model_->step || flat > best_gap) continue;
                    grip.along = along;
                    best = grip;
                    best_gap = flat;
                    best_heading = heading;
                }
            }
        if (!best) return CommandResult::Reject("uzanma mesafesinde merdiven yok");
        Glide glide;
        glide.points = {position_, best->foot + best->axis * best->along};
        glide.until = {0.6 + best_gap};
        glide.end_heading = best_heading;
        glide.to_ladder = true;
        ladder_ = best;
        glide_ = std::move(glide);
        return CommandResult::Accept();
    }

    CommandResult StartGesture(const std::string& name) {
        for (std::size_t i = 0; i < model_->gestures.size(); ++i) {
            if (model_->gestures[i].name != name) continue;
            if (FreeHands() < model_->gestures[i].hands) return CommandResult::Reject("gereken el boş değil");
            if (glide_ || ladder_) return CommandResult::Reject("elleri dolu");
            gesture_ = static_cast<int>(i);
            gesture_time_ = 0;
            return CommandResult::Accept();
        }
        return CommandResult::Reject("'" + name + "' adlı el işareti yok");
    }

    // Yaşa ve cinsiyete göre yürüyüş; koşu ve sürat en hızlı yürüyüşle aynı oranda azalır (varsayım).
    CommandResult SetProfile(double age, const std::string& sex) {
        if (model_->walk_by_age.empty()) return CommandResult::Reject("bu türde yaşa göre hız verisi yok");
        if (sex != "erkek" && sex != "kadin") return CommandResult::Reject("'erkek' veya 'kadin' yazılmalı");
        if (age < 18) return CommandResult::Reject("çocuklar için veri yok");
        const std::size_t column = sex == "erkek" ? 1 : 2;
        const auto& table = model_->walk_by_age;
        const double normal = Interpolate(table, age, column), fastest = Interpolate(table, age, column + 2);
        const double share = fastest / table.front()[column + 2];
        profile_.comfort = WalkCost(normal, 0, 0);
        profile_.march = WalkCost(fastest, 0, 0);
        profile_.critical = std::max(profile_.march, model_->critical * std::min(1.0, share));
        profile_.max_speed = model_->max_speed * std::min(1.0, share);
        walk_speed_ = 0;
        UpdateLoad(load_);
        return CommandResult::Accept();
    }

    // --- Yolu belli hareketler ---

    void Follow(double dt) {
        Glide& glide = *glide_;
        const Vec3 before = position_;
        glide.time += dt;
        position_ = glide.At(glide.time);
        velocity_ = (position_ - before) * (1 / dt);
        turn_rate_ = 0;
        Spend(0, dt);
        const double left = glide.until.back() - glide.time;
        const double turn = std::remainder(glide.end_heading - heading_, 2 * kPi);
        heading_ += left > dt ? turn * dt / (left + dt) : turn;
        if (left > 0) return;
        velocity_ = Forward() * glide.exit_speed;
        const bool to_ladder = glide.to_ladder;
        glide_.reset();
        if (to_ladder) return;
        ladder_.reset();
        grounded_ = true;
    }

    void Climb(double dt) {
        OnLadder& ladder = *ladder_;
        const double command = commands_[kForward];
        const double speed = command * model_->ladder * model_->LoadFactor(load_);
        turn_rate_ = 0;
        velocity_ = {};
        Vec3 next = ladder.foot + ladder.axis * std::clamp(ladder.along + speed * dt, 0.0, ladder.length);
        if (command > 0 && ladder.along >= ladder.length) return StepOff();
        if (command < 0 && ladder.along <= 0) {
            ladder_.reset();
            grounded_ = true;
            return;
        }
        if (command != 0 && Fits(next, heading_, Posture::Standing)) {
            velocity_ = ladder.axis * speed;
            ladder.along = std::clamp(ladder.along + speed * dt, 0.0, ladder.length);
            position_ = next;
        }
        grounded_ = false;
        Spend(LiftPower(std::max(0.0, velocity_.z)), dt);
    }

    // Merdivenin üst ucundan öndeki zemine geçer.
    void StepOff() {
        const double radius = Shape(Posture::Standing).radius;
        const Vec3 forward = Forward();
        for (double d = 2 * radius; d <= 2 * radius + model_->reach; d += kThin) {
            Vec3 landing = position_ + forward * d;
            landing.z = Floor(landing, Posture::Standing, heading_, model_->step);
            if (position_.z - landing.z > model_->step || !Fits(landing, heading_, Posture::Standing)) continue;
            const double top = std::max(position_.z, landing.z) + kSkin;
            Glide glide;
            glide.points = {position_, {position_.x, position_.y, top}, {landing.x, landing.y, top}, landing};
            glide.until = {0.3, 1.1, 1.3};
            glide.end_heading = heading_;
            glide_ = std::move(glide);
            return;
        }
    }

    std::unique_ptr<const HumanModel> model_;
    const Environment* environment_ = nullptr;
    std::array<double, kCommandCount> commands_{};
    State state_;

    // Hareket
    Vec3 position_, velocity_;
    double heading_ = 0;            // rad, kuzeyden saat yönünde
    double turn_rate_ = 0;  // rad/s, sağa artı
    bool grounded_ = true, on_terrain_ = true;
    bool carried_ = false;
    bool half_ = false;             // çift adımın ikincisi
    double stairs_left_ = 0, stairs_grade_ = 0, since_step_ = 0;  // m, yükselme / yatay yol, m
    double distance_ = 0, landing_ = 0;
    std::optional<Glide> glide_;
    std::optional<OnLadder> ladder_;

    // Beden
    Profile profile_;
    double energy_ = 1;
    Posture posture_ = Posture::Standing, target_ = Posture::Standing;
    double progress_ = 1;
    Gait gait_ = Gait::Walk;
    double look_yaw_ = 0, look_pitch_ = 0;  // derece
    int gesture_ = -1;
    double gesture_time_ = 0;

    // Ekipman
    double load_ = 0;  // yükün vücut kütlesine oranı
    double walk_speed_ = 0, march_speed_ = 0;
    int max_gait_ = 3, posture_min_ = 0, posture_max_ = 4, hands_limit_ = 2, full_hands_ = 0;
    bool fitting_ = false;
};

REGISTER_MOTION("human", HumanMotion);

}  // namespace

void LinkHumanMotion() {}

}  // namespace simcore
