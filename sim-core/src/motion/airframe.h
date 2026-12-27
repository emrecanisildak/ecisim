// Bütün hava araçlarının ortak gövde hesabı: boş kütle, yakıt, ağırlık merkezi, atalet ve yerdeki duruş.
#pragma once

#include <string>
#include <vector>

#include "jsbsim_aircraft.h"
#include "simcore/definition.h"
#include "simcore/motion_model.h"

namespace simcore {

struct TankModel {
    std::string name;
    Vec3 position, size;
    double capacity = 0;  // kg
};

struct HullModel {
    explicit HullModel(const Definition& definition);  // tutarsız atalette std::runtime_error

    // Boş gövde + tanklara oranla dağılmış yakıt + ekipman ve oturanlar.
    MassProperties With(const Contributions& extra, double fuel) const;

    double mass = 0;
    Vec3 cg;
    Mat3 inertia_origin;
    std::vector<TankModel> tanks;
    double fuel_capacity = 0;
};

// Yere değen yaylı nokta: tekerlek veya kızak.
struct ContactModel {
    std::string name;
    Vec3 contact;  // yüksüz noktanın altı
    double stiffness = 0;
    double steer_max = 0;  // rad
};

struct GroundRest {
    double height = 0;  // gövde başlangıcının yerden yüksekliği, m
    double pitch = 0;   // rad
};
GroundRest RestOn(const std::vector<ContactModel>& contacts, const MassProperties& mass);

// Gövdeyi kendi yan ekseninde burun yukarı döndürür.
Quat Pitched(const Mat3& level, double angle);

}  // namespace simcore
