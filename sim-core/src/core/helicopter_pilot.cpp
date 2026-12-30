#include "simcore/helicopter_pilot.h"

#include <algorithm>
#include <cmath>

namespace simcore {
namespace {

constexpr double kStopDeceleration = 1.2, kGuideAcceleration = 1.5;  // m/s²
constexpr double kPitchSlew = 8, kRollSlew = 15;  // °/s
constexpr double kSpeedLead = 5;          // s; seyir hızına yaklaşırken öne bakılan süre
constexpr double kGlideSpeed = 36;         // m/s; motorsuz alçalmada en az alçalma hızına yakın

double Clamp(double v, double limit) { return std::clamp(v, -limit, limit); }

}  // namespace

void HelicopterPilot::Begin(Manoeuvre manoeuvre) {
    const StatePacket now = helicopter_.Packet();
    if (manoeuvre_ == Manoeuvre::Idle) {
        // Kumandaları bulunduğu yerden devralır: tutulan bölüm trimin üstüne eklenir.
        collective_ = now.Value("collective_position");
        api_.HoldTrim();
        pitch_stick_ = roll_stick_ = pedal_ = 0;
        pitch_trim_ = now.Value("pitch");
        roll_trim_ = now.Value("roll");
        if (now.state.on_ground) pitch_trim_ = roll_trim_ = 0;
        pitch_goal_ = now.Value("pitch");
        roll_goal_ = now.Value("roll");
    }
    heading_ = now.Value("heading");
    const double psi = DegToRad(heading_);
    ramp_ = now.state.velocity.x * std::cos(psi) - now.state.velocity.y * std::sin(psi);
    last_airspeed_ = now.Value("indicated_airspeed");
    closing_ = 0;
    holding_point_ = false;
    flare_ = 0;
    manoeuvre_ = manoeuvre;
}

void HelicopterPilot::Hover(double height) {
    Begin(Manoeuvre::Hover);
    height_ = height;
}

void HelicopterPilot::HoverAt(const Vec3& position, double height, double heading_deg) {
    Begin(Manoeuvre::Hover);
    height_ = height;
    heading_ = heading_deg;
    point_ = position;
    holding_point_ = true;
}

void HelicopterPilot::Cruise(double speed, double altitude, double heading_deg) {
    Begin(Manoeuvre::Cruise);
    speed_ = speed;
    altitude_ = altitude;
    heading_ = heading_deg;
}

void HelicopterPilot::Guide(double forward, double right, double climb, double turn) {
    if (manoeuvre_ != Manoeuvre::Guide) {
        Begin(Manoeuvre::Guide);
        altitude_ = helicopter_.Packet().Value("altitude");
    }
    speed_ = forward;
    right_ = Clamp(right, 1);
    climb_ = climb;
    turn_ = Clamp(turn, 1);
}

void HelicopterPilot::Land() { Begin(Manoeuvre::Land); }
void HelicopterPilot::Autorotate() { Begin(Manoeuvre::Autorotate); }

void HelicopterPilot::HoldAttitude(const StatePacket& now, double pitch, double roll, double dt) {
    pitch_goal_ += Clamp(pitch - pitch_goal_, kPitchSlew * dt);
    roll_goal_ += Clamp(roll - roll_goal_, kRollSlew * dt);
    const double pitch_error = Clamp(pitch_goal_ - now.Value("pitch"), 15), roll_error = Clamp(roll_goal_ - now.Value("roll"), 30);
    if (!now.state.on_ground) {
        pitch_stick_ = Clamp(pitch_stick_ + 0.02 * pitch_error * dt, 1);
        roll_stick_ = Clamp(roll_stick_ + 0.01 * Clamp(roll_error, 4) * dt, 1);
    }
    const double pitch_rate = -RadToDeg(now.state.angular_velocity.y), roll_rate = RadToDeg(now.state.angular_velocity.x);
    api_.SetCyclic(pitch_stick_ + 0.03 * pitch_error - 0.015 * pitch_rate, roll_stick_ + 0.015 * roll_error - 0.006 * roll_rate);
}

void HelicopterPilot::HoldHeading(const StatePacket& now, double heading_deg, double dt) {
    const double error = Clamp(std::remainder(heading_deg - now.Value("heading"), 360), 20);
    if (!now.state.on_ground) pedal_ = Clamp(pedal_ + 0.01 * error * dt, 1);
    api_.SetPedal(pedal_ + 0.02 * error + 0.015 * RadToDeg(now.state.angular_velocity.z));
}

void HelicopterPilot::HoldClimb(const StatePacket& now, double climb, double dt) {
    if (now.state.on_ground && climb > 0) collective_ += 0.08 * dt;  // kızaklar yerdeyken alçalma hızı bilgi vermez
    // Tork sınırına yaklaşınca veya rotor yavaşlayınca kolektif daha fazla çekilmez.
    const double margin = std::min((98 - now.Value("torque")) / 4, (now.Value("rotor_speed") - 96) / 2);
    // İstenenden hızlı çöküyorsa kolektif daha çabuk çekilir: yavaşlarken batan helikopter kendi akımına girip yere kadar inmesin.
    const double error = std::min(std::clamp(climb - now.Value("vertical_speed"), -4.0, 14.0), 4 * margin);
    collective_ = std::clamp(collective_ + 0.01 * error * dt, 0.0, 1.0);
    api_.SetCollective(std::clamp(collective_ + 0.03 * error, 0.0, 1.0));
}

// Yere göre hız: gövde, istenen ivme kadar yatırılır. acceleration: ileri hız isteğinin değişimi, m/s².
void HelicopterPilot::FlyVelocity(const StatePacket& now, double forward, double right, double dt, double acceleration) {
    const double psi = DegToRad(now.Value("heading"));
    const Vec3 v = now.state.velocity;
    const double forward_error = Clamp(forward - (v.x * std::cos(psi) - v.y * std::sin(psi)), 6);
    const double right_error = Clamp(right - (-v.x * std::sin(psi) - v.y * std::cos(psi)), 6);
    if (!now.state.on_ground) {
        pitch_trim_ = Clamp(pitch_trim_ - 0.2 * forward_error * dt, 15);
        roll_trim_ = Clamp(roll_trim_ + 0.2 * right_error * dt, 15);
    }
    HoldAttitude(now, Clamp(pitch_trim_ - 2.0 * forward_error - RadToDeg(acceleration / kGravity), 14), Clamp(roll_trim_ + 2.0 * right_error, 12), dt);
}

// Gösterge hızını burunla, dönüşü yatışla tutar.
void HelicopterPilot::FlyForward(const StatePacket& now, double speed, double bank, double dt, double acceleration) {
    const double airspeed = now.Value("indicated_airspeed");
    const double error = Clamp(speed - airspeed, 5);
    // Hedefe varacağı birkaç saniye önceden bellidir: burun trimi hızlanırken birikip hedefi aşırmaz.
    pitch_trim_ = Clamp(pitch_trim_ - 0.12 * Clamp(speed - airspeed - kSpeedLead * (closing_ - acceleration), 5) * dt, 12);
    HoldAttitude(now, Clamp(pitch_trim_ - 1.2 * error - RadToDeg(acceleration / kGravity), 15), bank, dt);
    if (airspeed < 15) {
        HoldHeading(now, heading_, dt);
        return;
    }
    // Yana kayma bilyesini ortada tutar, dönüşün gerektirdiği sapma hızını verir.
    const double wanted = RadToDeg(kGravity * std::tan(DegToRad(roll_goal_)) / airspeed);
    const double slip = Clamp(now.state.acceleration.y, 2);  // sola artı; bilye sağa kayar, sağ pedal gerekir
    pedal_ = Clamp(pedal_ + 0.03 * slip * dt, 1);
    api_.SetPedal(pedal_ + 0.03 * slip + 0.015 * (wanted + RadToDeg(now.state.angular_velocity.z)));
}

// Yere değince kolektifi indirir, ağırlığı kızaklara verir.
void HelicopterPilot::Settle(const StatePacket& now, double dt) {
    HoldAttitude(now, now.Value("pitch"), now.Value("roll"), dt);
    HoldHeading(now, now.Value("heading"), dt);
    collective_ = std::max(0.0, collective_ - 0.25 * dt);
    api_.SetCollective(collective_);
}

void HelicopterPilot::FlyGuided(const StatePacket& now, double dt) {
    const double heading = now.Value("heading");
    if (now.state.on_ground && climb_ <= 0) {
        heading_ = heading;
        altitude_ = now.Value("altitude");
        return Settle(now, dt);
    }
    const double change = Clamp(speed_ - ramp_, kGuideAcceleration * dt);
    ramp_ += change;
    const bool fast = now.Value("indicated_airspeed") > 15 && ramp_ > 12;
    if (fast) {
        const double side = Clamp(right_ + turn_, 1);
        // Bırakınca, yatış düzelene kadar döneceği yönü tutar.
        if (side != 0) heading_ = heading + 1.5 * RadToDeg(kGravity * std::tan(DegToRad(now.Value("roll"))) / now.Value("indicated_airspeed"));
        FlyForward(now, ramp_, side != 0 ? 30 * side : Clamp(1.2 * std::remainder(heading_ - heading, 360), 30), dt, change / dt);
    } else {
        // Yön isteği burnun en çok 20° önüne geçer; tuş bırakılınca dönüş sürmez.
        if (turn_ != 0) heading_ = heading + Clamp(std::remainder(heading_ + 30 * turn_ * dt - heading, 360), 20);
        FlyVelocity(now, ramp_, 6 * right_, dt, change / dt);
        HoldHeading(now, heading_, dt);
    }
    const double altitude = now.Value("altitude");
    // Yere yaklaşırken alçalma isteği yumuşatılır.
    const double climb = std::max(climb_, -std::max(0.5, 0.35 * now.Value("radar_altitude")));
    if (climb != 0) altitude_ = altitude + 0.8 * climb;
    HoldClimb(now, climb != 0 ? climb : Clamp(0.4 * (altitude_ - altitude), 6), dt);
}

// Yavaşlar; durunca bulunduğu noktayı tutar.
void HelicopterPilot::Stop(const StatePacket& now, double dt) {
    const Vec3 v = now.state.velocity;
    if (!holding_point_) {
        const double before = ramp_;
        ramp_ = ramp_ > 0 ? std::max(0.0, ramp_ - kStopDeceleration * dt) : std::min(0.0, ramp_ + kStopDeceleration * dt);
        if (ramp_ == 0 && std::hypot(v.x, v.y) < 1) {
            holding_point_ = true;
            point_ = now.state.position;
        }
        FlyVelocity(now, ramp_, 0, dt, (ramp_ - before) / dt);
    } else {
        const double psi = DegToRad(now.Value("heading"));
        const Vec3 off = point_ - now.state.position;
        const double distance = std::hypot(off.x, off.y), speed = std::min(0.25 * distance, 5.0) / std::max(distance, 1e-6);
        FlyVelocity(now, speed * (off.x * std::cos(psi) - off.y * std::sin(psi)), speed * (-off.x * std::sin(psi) - off.y * std::cos(psi)), dt);
    }
    HoldHeading(now, heading_, dt);
}

void HelicopterPilot::Update(double dt) {
    if (manoeuvre_ == Manoeuvre::Idle) return;
    const StatePacket now = helicopter_.Packet();
    const double height = now.Value("radar_altitude"), airspeed = now.Value("indicated_airspeed");
    closing_ += ((airspeed - last_airspeed_) / dt - closing_) * std::min(dt / 0.5, 1.0);
    last_airspeed_ = airspeed;
    switch (manoeuvre_) {
        case Manoeuvre::Idle: break;
        case Manoeuvre::Hover:
            Stop(now, dt);
            HoldClimb(now, Clamp(0.5 * (height_ - height), 3), dt);
            break;
        case Manoeuvre::Cruise: {
            const double turn = Clamp(1.2 * std::remainder(heading_ - now.Value("heading"), 360), 30);
            FlyForward(now, speed_, turn * std::clamp(now.Value("indicated_airspeed") / 25, 0.2, 1.0), dt);
            HoldClimb(now, Clamp(0.3 * (altitude_ - now.Value("altitude")), 6), dt);
            break;
        }
        case Manoeuvre::Guide: FlyGuided(now, dt); break;
        case Manoeuvre::Land:
            if (now.state.on_ground) {
                Settle(now, dt);
                break;
            }
            Stop(now, dt);
            HoldClimb(now, holding_point_ ? -std::clamp(0.35 * height, 0.35, 3.0) : 0, dt);
            break;
        case Manoeuvre::Autorotate: FlyAutorotation(now, dt); break;
    }
}

void HelicopterPilot::FlyAutorotation(const StatePacket& now, double dt) {
    const double height = now.Value("radar_altitude"), airspeed = now.Value("indicated_airspeed"), sink = -now.Value("vertical_speed");
    if (now.state.on_ground) {
        HoldAttitude(now, 0, 0, dt);
        HoldHeading(now, now.Value("heading"), dt);
        collective_ = std::max(0.0, collective_ - 0.3 * dt);
        api_.SetCollective(collective_);
        return;
    }
    if (flare_ == 0 && height < 2.6 * sink + 4) flare_ = 1;
    if (flare_ == 1 && (height < 5 || airspeed < 9)) flare_ = 2;
    double pitch = 0;
    if (flare_ == 0) {
        const double error = Clamp(kGlideSpeed - airspeed, 8);
        pitch_trim_ = Clamp(pitch_trim_ - 0.15 * error * dt, 12);
        pitch = Clamp(pitch_trim_ - 1.2 * error, 15);
        // Önce kolu indir, sonra rotor devrini kolektifle anma devrinde tut.
        const double excess = now.Value("rotor_speed") - 100;
        collective_ = std::clamp(collective_ + (excess < -4 ? -0.6 : 0.01 * excess) * dt, 0.0, 1.0);
        api_.SetCollective(std::clamp(collective_ + 0.01 * excess, 0.0, 1.0));
    } else if (flare_ == 1) {
        pitch = 18;  // burnu kaldırmak hızı ve alçalmayı azaltır, rotoru hızlandırır
        const double excess = now.Value("rotor_speed") - 103;
        api_.SetCollective(std::clamp(collective_ + 0.02 * std::max(excess, 0.0), 0.0, 1.0));
    } else {
        pitch = 4;
        // Rotorda biriken enerjiyle yumuşat: yere yaklaştıkça izin verilen alçalma azalır.
        const double allowed = 0.6 + 0.5 * std::max(height, 0.0);
        collective_ = std::clamp(collective_ + 0.25 * (sink - allowed) * dt, 0.0, 1.0);
        api_.SetCollective(std::clamp(collective_ + 0.05 * (sink - allowed), 0.0, 1.0));
    }
    HoldAttitude(now, pitch, 0, dt);
    HoldHeading(now, heading_, dt);
}

}  // namespace simcore
