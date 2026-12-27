// Ana rotor: palin bir turu eşit aralıklı açılarda, boyu parçalar hâlinde hesaplanır.
//
// Çırpma ilk harmonikle taşınır: β(ψ) = koniklik - a1·cosψ - b1·sinψ. ψ kuyruktan başlar, dönüş yönünde artar.
// Tahterevalli göbek gövdeye moment vermez; mafsallı ve mafsalsız göbeklerin momenti hub_stiffness ile gelir.
// Böylece rotorun iki palden gelen titreşimi durum paketine girmez ve her uçuş koşulunun tek bir dengesi olur.
#pragma once

#include <memory>

#include "airfoil.h"
#include "simcore/atmosphere.h"
#include "simcore/definition.h"

namespace simcore {

struct RotorCommand {
    double collective = 0;  // rad, palin kökündeki açı
    double forward = 0;     // rad, disk öne
    double right = 0;       // rad, disk sağa
};

struct RotorState {
    double aft = 0;     // rad, diskin arkaya yatışı (a1)
    double right = 0;   // rad, diskin sağa yatışı (b1)
    double inflow = 0;  // m/s, momentum teorisinin ortalama aşağı akımı
};

struct RotorFlow {
    Vec3 velocity;   // göbeğin havaya göre hızı, gövde ekseni
    Vec3 rates;      // gövdenin açısal hızı
    double height = 1e9;  // göbeğin yerden yüksekliği, m
    AirSample air;
};

struct RotorLoads {
    Vec3 force;         // göbekte, gövde ekseni, N
    Vec3 moment;        // göbeğin eğik diskten aldığı moment, N·m
    double torque = 0;  // havanın dönüşe direnci, N·m; motorsuz alçalmada eksi olabilir
    double stalled = 0; // tutunma kaybındaki disk alanının oranı
    double vortex = 0;  // kendi aşağı akımına çökme, 0-1
    double wake_angle = 0;  // rad, 0 dikey iz, π/2 geriye yatmış iz
    RotorState rate;    // çırpma ve aşağı akımın değişim hızı
};

struct RotorModel {
    explicit RotorModel(const Definition& definition);  // main_rotor alanı

    RotorLoads Evaluate(const RotorFlow& flow, const RotorCommand& command, const RotorState& state, double speed) const;
    double Area() const { return kPi * radius * radius; }

    Vec3 position;       // göbek
    int blades = 2;
    double radius = 0, chord = 0, cutout = 0;  // m
    double twist = 0;    // rad, göbekten uca
    double cone = 0;     // rad
    double flap_inertia = 0;  // kg·m², bir pal
    double flap_stop = 0;     // rad
    double hub_stiffness = 0; // N·m/rad; disk eğimi başına gövdeye geçen moment, tahterevallide 0
    double speed = 0;    // rad/s, anma devri
    double turn = 1;     // üstten bakınca saat yönünün tersi +1
    double tip_loss = 1, induced_factor = 1, induced_growth = 0, drag_factor = 1, ground_effect = 0;
    std::unique_ptr<Airfoil> airfoil;
};

}  // namespace simcore
