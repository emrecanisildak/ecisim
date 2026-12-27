// Pil, konum sensörü, gimbal ve kamera (Design.md 12.7). Hiçbiri takıldığı platformu bilmez.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <stdexcept>

#include "simcore/subsystem.h"

namespace simcore {
namespace {

// Doluluğa bağlı gerilim ve iç direnç. Soğukta kapasitenin bir bölümü kullanılamaz.
class Battery : public Subsystem, public PowerSource {
public:
    void Configure(DefinitionPtr definition) override {
        Subsystem::Configure(definition);
        cells_ = definition_->Number("cells");
        capacity_ = definition_->Number("capacity_ah");
        resistance_ = definition_->Number("resistance_ohm");
        max_current_ = definition_->Number("max_current_a");
        cell_voltage_ = definition_->At("cell_voltage").get<std::vector<std::vector<double>>>();
        if (definition_->Has("cold_capacity")) cold_ = definition_->At("cold_capacity").get<std::vector<std::vector<double>>>();
        Settle();
    }
    void Update(const SubsystemContext& context) override {
        if (!cold_.empty() && context.environment && context.state)
            usable_ = Interpolate(cold_, context.environment->AirAt(context.state->position.z).temperature - 273.15);
    }
    ResourceList Supplies() const override { return charge_ > 0 ? Subsystem::Supplies() : ResourceList{}; }
    PowerSource* Power() override { return this; }

    double Voltage() const override { return voltage_; }
    double Charge() const override { return charge_; }
    double Energy() const override { return energy_ * charge_ * usable_; }
    double MaxCurrent() const override { return max_current_; }
    void SetCharge(double fraction) override {
        charge_ = std::clamp(fraction, 0.0, 1.0);
        current_ = 0;
        Settle();
    }
    void Draw(double current, double dt) override {
        current_ = current;
        charge_ = std::max(0.0, charge_ - current * dt / (3600 * capacity_ * usable_));
        Settle();
    }
    ReadoutList Readouts() const override {
        return {{"charge", 100 * charge_, "%", ReadoutGroup::Operator, {}},
                {"voltage", voltage_, "V", ReadoutGroup::Operator, {}},
                {"current", current_, "A", ReadoutGroup::Operator, {}}};
    }

private:
    void Settle() {
        if (energy_ == 0)
            for (int i = 0; i < 100; ++i) energy_ += 0.01 * capacity_ * cells_ * Interpolate(cell_voltage_, (i + 0.5) / 100);
        voltage_ = std::max(0.0, cells_ * Interpolate(cell_voltage_, charge_) - resistance_ * current_);
    }

    double cells_ = 0, capacity_ = 0, resistance_ = 0, max_current_ = 0;
    std::vector<std::vector<double>> cell_voltage_, cold_;
    double charge_ = 1, current_ = 0, voltage_ = 0, usable_ = 1;
    double energy_ = 0;  // Wh, dolu pil
};

// Konum, yükseklik veya yön ölçen sensör. Hatası yavaşça gezinir; aynı takma noktası aynı diziyi verir.
class FlightSensor : public Subsystem {
public:
    void Configure(DefinitionPtr definition) override {
        Subsystem::Configure(definition);
        for (const auto& name : definition_->At("measures")) {
            if (name == "position") position_ = true;
            else if (name == "altitude") altitude_ = true;
            else if (name == "heading") heading_ = true;
            else if (name == "ground") ground_ = true;
            else throw std::runtime_error("measures: '" + name.get<std::string>() + "' yok; position, altitude, heading, ground");
        }
        error_ = definition_->Number("error_m");
        time_ = definition_->Number("error_time_s");
        lowest_ = definition_->Number("min_height_m");
        highest_ = definition_->Number("max_height_m");
        fastest_ = definition_->Number("max_speed_mps");
        fix_.needs_heading = definition_->At("needs_heading").get<bool>();
        fix_.satellites = definition_->Number("satellites");
        fix_.accuracy = error_;
        fix_.heading = heading_;
    }
    void OnAttach(const MountPoint& mount) override {
        Subsystem::OnAttach(mount);
        random_ = std::hash<std::string>{}(mount.name) | 1;
        for (double* v : {&slow_.x, &slow_.y, &slow_.z}) *v = error_ * Noise();
        fix_.error = slow_;
        fix_.error_rate = {};
    }
    void Update(const SubsystemContext& context) override {
        bool sees = true;
        if (highest_ > 0 && context.state && context.environment && context.environment->terrain) {
            const State& state = *context.state;
            const Vec3 at = state.position + state.orientation.ToMatrix() * mount_.position;
            const double height = at.z - context.environment->terrain->Sample(at.x, at.y).height;
            // Yere çok yakınken görüntü netleşmez ama uzaklık ölçülür.
            sees = height >= lowest_ && height <= highest_ && std::hypot(state.velocity.x, state.velocity.y) <= fastest_;
            fix_.ground_distance.reset();
            if (ground_ && height <= highest_) fix_.ground_distance = height;
        }
        fix_.position = position_ && sees;
        fix_.altitude = altitude_ && sees;
        if (time_ <= 0 || error_ <= 0) return;
        // İkinci dereceden süzgeç: hata da hızı da süreklidir, ölçülen hız ölçülen konumla tutarlı kalır.
        const double a = context.dt / time_;
        const auto wander = [&](double& target, double& value, double& rate) {
            target += -a * target + std::sqrt(2 * a) * error_ * Noise();
            rate = (target - value) / (0.2 * time_);
            value += rate * context.dt;
        };
        wander(slow_.x, fix_.error.x, fix_.error_rate.x);
        wander(slow_.y, fix_.error.y, fix_.error_rate.y);
        wander(slow_.z, fix_.error.z, fix_.error_rate.z);
    }
    const NavigationFix* Fix() const override { return &fix_; }

private:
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

    bool position_ = false, altitude_ = false, heading_ = false, ground_ = false;
    double error_ = 0, time_ = 0, lowest_ = 0, highest_ = 0, fastest_ = 0;
    Vec3 slow_;
    NavigationFix fix_;
    std::uint64_t random_ = 1;
};

// Kameranın ufkunu düz tutan taşıyıcı. Yatay dönmez; onun için araç döner.
class Gimbal : public Subsystem {
public:
    void Configure(DefinitionPtr definition) override {
        Subsystem::Configure(definition);
        low_ = definition_->At("pitch_range_deg").at(0);
        high_ = definition_->At("pitch_range_deg").at(1);
        roll_limit_ = definition_->Number("roll_limit_deg");
        rate_limit_ = definition_->Number("pitch_rate_deg_s");
        joint_rate_ = definition_->Number("joint_rate_deg_s");
        lag_ = definition_->Number("lag_s");
        margin_ = definition_->Number("joint_margin_deg");
        if (low_ >= high_) throw std::runtime_error("pitch_range_deg: alt sınır üst sınırdan küçük olmalı");
        target_ = view_ = std::clamp(0.0, low_, high_);
    }
    ControlList Controls() const override {
        ControlList list = Subsystem::Controls();
        list.push_back({"pitch", ControlType::Switch, low_, high_, {}});                 // ufka göre, yukarı artı
        list.push_back({"rate", ControlType::Switch, -rate_limit_, rate_limit_, {}});    // °/s; 0 durdurur
        return list;
    }
    CommandResult Handle(const ControlCommand& command) override {
        if (command.name != "pitch" && command.name != "rate") return Subsystem::Handle(command);
        if (state_ != SubsystemState::Running) return CommandResult::Reject("gimbal çalışmıyor");
        if (command.name == "pitch") {
            if (command.value < low_ || command.value > high_) return CommandResult::Reject("gimbal açısı sınırın dışında");
            target_ = command.value;
            rate_ = 0;
        } else {
            rate_ = std::clamp(command.value, -rate_limit_, rate_limit_);
        }
        return CommandResult::Accept();
    }
    void Update(const SubsystemContext& context) override {
        if (!context.state) return;
        const State& state = *context.state;
        // Gövdenin bu adımın sonundaki duruşu kendi jiroskobundan bilinir.
        const Mat3 r = state.orientation.ToMatrix();
        const Vec3 w = r * state.angular_velocity;
        const Vec3 ahead = Turned({r.m[0][0], r.m[1][0], r.m[2][0]}, w, context.dt), up = Turned({r.m[0][2], r.m[1][2], r.m[2][2]}, w, context.dt);
        const Vec3 left = Cross(up, ahead);
        const double body_pitch = RadToDeg(std::asin(std::clamp(ahead.z, -1.0, 1.0)));
        const double body_roll = RadToDeg(std::atan2(left.z, up.z));  // sağa yatış artı
        if (state_ == SubsystemState::Running) {
            if (rate_ != 0) target_ = std::clamp(target_ + rate_ * context.dt, low_, high_);
            const double step = rate_limit_ * context.dt;
            view_ += std::clamp(target_ - view_, -step, step);
            const double follow = lag_ > 0 ? 1 - std::exp(-context.dt / lag_) : 1, most = joint_rate_ * context.dt;
            joint_roll_ += std::clamp((-body_roll - joint_roll_) * follow, -most, most);
            joint_pitch_ += std::clamp((view_ - body_pitch - joint_pitch_) * follow, -most, most);
            joint_roll_ = std::clamp(joint_roll_, -roll_limit_, roll_limit_);
            joint_pitch_ = std::clamp(joint_pitch_, low_ - margin_, high_ + margin_);
        }
        roll_ = body_roll + joint_roll_;
        pitch_ = body_pitch + joint_pitch_;
    }
    ReadoutList Readouts() const override {
        return {{"pitch", pitch_, "deg", ReadoutGroup::Operator, {}},  // kameranın ufka göre açısı
                {"horizon", roll_, "deg", ReadoutGroup::Operator, {}},  // görüntüdeki ufkun eğikliği
                {"joint.pitch", joint_pitch_, "deg", ReadoutGroup::Visual, {}},
                {"joint.roll", joint_roll_, "deg", ReadoutGroup::Visual, {}}};
    }

private:
    static Vec3 Turned(const Vec3& v, const Vec3& w, double dt) { return Normalized(v + Cross(w, v) * dt); }

    double low_ = -90, high_ = 30, roll_limit_ = 45, rate_limit_ = 90, joint_rate_ = 0, lag_ = 0, margin_ = 0;
    double target_ = 0, view_ = 0, rate_ = 0;
    double joint_pitch_ = 0, joint_roll_ = 0, pitch_ = 0, roll_ = 0;
};

// Görüş açısı yazılmamış kamera yalnızca kütle, sürükleme ve güçtür.
class Camera : public Subsystem {
public:
    void Configure(DefinitionPtr definition) override {
        Subsystem::Configure(definition);
        fov_ = definition_->Has("fov_deg") ? definition_->Number("fov_deg") : 0;
        zoom_max_ = definition_->Number("zoom_max");
        exposure_max_ = definition_->Number("exposure_ev");
    }
    ControlList Controls() const override {
        ControlList list = Subsystem::Controls();
        if (fov_ <= 0) return list;
        list.push_back({"photo", ControlType::Switch, 1, 1, {}});
        list.push_back({"video", ControlType::Switch, 0, 1, {}});
        if (exposure_max_ > 0) list.push_back({"exposure", ControlType::Switch, -exposure_max_, exposure_max_, {}});  // EV
        if (zoom_max_ > 1) list.push_back({"zoom", ControlType::Switch, 1, zoom_max_, {}});
        return list;
    }
    CommandResult Handle(const ControlCommand& command) override {
        const bool own = command.name == "photo" || command.name == "video" || (command.name == "exposure" && exposure_max_ > 0) || (command.name == "zoom" && zoom_max_ > 1);
        if (fov_ <= 0 || !own) return Subsystem::Handle(command);
        if (state_ != SubsystemState::Running) return CommandResult::Reject("kamera çalışmıyor");
        if (command.name == "photo") ++photos_;
        else if (command.name == "video") recording_ = command.value != 0;
        else if (command.name == "exposure") exposure_ = std::clamp(command.value, -exposure_max_, exposure_max_);
        else zoom_ = std::clamp(command.value, 1.0, zoom_max_);
        return CommandResult::Accept();
    }
    void Update(const SubsystemContext& context) override {
        if (state_ != SubsystemState::Running) recording_ = false;
        if (recording_) recorded_ += context.dt;
    }
    ReadoutList Readouts() const override {
        if (fov_ <= 0) return {};
        const double fov = 2 * RadToDeg(std::atan(std::tan(DegToRad(fov_) / 2) / zoom_));
        return {{"fov", fov, "deg", ReadoutGroup::Operator, {}},
                {"photos", static_cast<double>(photos_), "", ReadoutGroup::Operator, {}},
                {"recording", recording_ ? 1.0 : 0.0, "", ReadoutGroup::Operator, {}},
                {"recorded_time", recorded_, "s", ReadoutGroup::Operator, {}},
                {"exposure", exposure_, "EV", ReadoutGroup::Operator, {}}};
    }

private:
    double fov_ = 0, zoom_max_ = 1, exposure_max_ = 0;
    double zoom_ = 1, exposure_ = 0, recorded_ = 0;
    int photos_ = 0;
    bool recording_ = false;
};

REGISTER_SUBSYSTEM("battery", Battery);
REGISTER_SUBSYSTEM("flight_sensor", FlightSensor);
REGISTER_SUBSYSTEM("gimbal", Gimbal);
REGISTER_SUBSYSTEM("camera", Camera);

}  // namespace

void LinkDroneSubsystems() {}

}  // namespace simcore
