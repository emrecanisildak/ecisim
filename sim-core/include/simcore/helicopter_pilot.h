// Manevra katmanı: helikopteri yalnızca HelicopterApi ve pilotun gördüğü değerlerle uçurur (Design.md 11.4, katman 2).
// Fizik bilmez. Kazançlar helikopter sınıfının hafif-orta boyu içindir; tür adı içermez.
#pragma once

#include "simcore/helicopter_api.h"

namespace simcore {

class HelicopterPilot {
public:
    enum class Manoeuvre { Idle, Hover, Cruise, Guide, Land, Autorotate };

    explicit HelicopterPilot(Entity& helicopter) : helicopter_(helicopter), api_(helicopter) {}

    // Yavaşlar, durduğu yerde askıda kalır. height: kızağın yerden yüksekliği, m.
    void Hover(double height);
    void HoverAt(const Vec3& position, double height, double heading_deg);
    void Cruise(double speed, double altitude, double heading_deg);  // m/s gösterge hızı, m, °
    // Klavye veya kol gibi kaba bir girişle uçmak içindir; sürekli çağrılabilir. forward: ileri hız, m/s. climb: m/s.
    // right ve turn -1…+1: yavaşken yana kayma (6 m/s) ve sapma (30°/s), hızlıyken yatış (30°).
    void Guide(double forward, double right, double climb, double turn);
    void Land();                                    // yavaşlar, olduğu yere iner, kolektifi indirir
    void Autorotate();                              // motorsuz: rotoru havayla döndürür, burnu kaldırıp yumuşak iner
    void Release() { manoeuvre_ = Manoeuvre::Idle; }  // kumandaya dokunmaz

    void Update(double dt);  // her dünya adımından önce

    Manoeuvre Current() const { return manoeuvre_; }
    HelicopterApi& Api() { return api_; }

private:
    void Begin(Manoeuvre manoeuvre);
    void HoldAttitude(const StatePacket& now, double pitch, double roll, double dt);
    void HoldHeading(const StatePacket& now, double heading_deg, double dt);
    void HoldClimb(const StatePacket& now, double climb, double dt);
    void FlyVelocity(const StatePacket& now, double forward, double right, double dt, double acceleration = 0);
    void FlyForward(const StatePacket& now, double speed, double bank, double dt, double acceleration = 0);
    void FlyGuided(const StatePacket& now, double dt);
    void Stop(const StatePacket& now, double dt);
    void Settle(const StatePacket& now, double dt);
    void FlyAutorotation(const StatePacket& now, double dt);

    Entity& helicopter_;
    HelicopterApi api_;
    Manoeuvre manoeuvre_ = Manoeuvre::Idle;
    double height_ = 0, altitude_ = 0, heading_ = 0, speed_ = 0;
    double right_ = 0, climb_ = 0, turn_ = 0;  // Guide
    double ramp_ = 0;             // m/s, durana kadar azalan ileri hız
    bool holding_point_ = false;  // point_ tutuluyor
    Vec3 point_;
    double collective_ = 0, pitch_stick_ = 0, roll_stick_ = 0, pedal_ = 0;  // kumandaların tutulan bölümü
    double pitch_trim_ = 0, roll_trim_ = 0;    // °, istenen hızı veren gövde açısı
    double pitch_goal_ = 0, roll_goal_ = 0;    // °, istenen açıya yumuşak geçiş
    double last_airspeed_ = 0, closing_ = 0;   // m/s ve m/s²: gösterge hızı ve süzülmüş değişimi
    int flare_ = 0;  // motorsuz iniş: 0 süzülme, 1 burun yukarı, 2 yumuşatma
};

}  // namespace simcore
