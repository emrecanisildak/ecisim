// Rotorlu bir türün dosyadan hesaplanmış, salt okunur değerleri. Aynı türden bütün helikopterler paylaşır.
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "airframe.h"
#include "helicopter_forces.h"
#include "jsbsim_aircraft.h"
#include "stability_augmentation.h"
#include "turboshaft.h"

namespace simcore {

// Kumandanın iki ucundaki pal açısı, rad.
struct Travel {
    double low = 0, high = 0;

    double At(double position) const { return 0.5 * (low + high) + 0.5 * (high - low) * position; }        // -1…1
    double PositionOf(double angle) const { return (2 * angle - low - high) / (high - low); }
    double Clamp(double angle) const { return std::clamp(angle, std::min(low, high), std::max(low, high)); }
};

struct ControlRig {
    Travel collective;  // kol aşağıda, yukarıda
    Travel forward;     // çubuk geride, ileride
    Travel right;       // çubuk solda, sağda
    Travel tail;        // sol pedal, sağ pedal
    double cyclic_lag = 0, collective_lag = 0, tail_lag = 0;  // s
};

struct TurboshaftInstall {
    std::string name;
    TurboshaftModel engine;
};

struct DriveModel {
    double inertia = 0;     // kg·m², paller hariç, ana rotor devrine indirgenmiş
    double loss = 0;        // gücün aktarmada kaybolan oranı
    double accessory = 0;   // W
    double limit = 0;       // W; tork göstergesinin %100'ü
    double continuous = 0;  // W
    double governor_gain = 0;  // W/(rad/s)
    double brake = 0;          // N·m, 0 ise fren yok
};

struct SasModel {
    double authority = 0;  // tam kumanda yolunun oranı, tek yönde
    SasAxisModel pitch, roll, yaw;
};

struct HelicopterModel {
    explicit HelicopterModel(const Definition& definition);

    HullModel hull;
    HelicopterAero aero;
    ControlRig rig;
    DriveModel drive;
    std::vector<TurboshaftInstall> engines;
    std::optional<SasModel> sas;
    std::vector<ContactModel> contacts;  // tekerlekler, sonra kızak noktaları
    std::size_t wheel_count = 0;
    double max_speed = 0;               // m/s
    double rotor_low = 0, rotor_high = 0;  // devir ikazlarının oranı
    double max_mass = 0;
    double cg_aft = 0, cg_forward = 0, cg_side = 0;  // m
    JsbsimFile file;
};

// Düz uçuş dengesi: hız başın yönünde, dönme yok.
struct HelicopterTrim {
    HelicopterCommand command;
    RotorStates rotor;
    double pitch = 0, roll = 0;  // rad
    double power = 0;            // W, motorlardan istenen toplam
    bool converged = false;
};
HelicopterTrim FindTrim(const HelicopterModel& model, const MassProperties& mass, const AirSample& air, double speed, double climb,
                        double height_above_ground, const Vec3& extra_force = {}, const Vec3& extra_moment = {});

// Yükleme denetimi (Design.md 11.5): bu yükle, bu havada, yer etkisi dışında askıda kalabilir mi?
struct LoadCheck {
    double power_margin = 0;   // kullanılabilir gücün kalan oranı; eksi ise askıda kalamaz
    double cyclic_margin = 0;  // saykılik yolunun kalan oranı
    bool within_limits = false;  // kütle ve ağırlık merkezi
};
LoadCheck CheckLoad(const HelicopterModel& model, const MassProperties& mass, const AirSample& air);

// Rotorların ve kuyruk rotorunun istediği güç, kayıplar dahil, W.
double PowerRequired(const HelicopterModel& model, const HelicopterLoads& loads, double omega);

}  // namespace simcore
