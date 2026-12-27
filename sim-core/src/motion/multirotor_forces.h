// Çok rotorlu aracın hava kuvvetleri ve motorları (Design.md 12.2, Ek A.5). Rotor sayısı ve yerleşimi veridendir.
// Eksenler gövde ekseni: ileri, sol, yukarı; momentler gövde başlangıcına göredir.
#pragma once

#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "simcore/definition.h"
#include "simcore/math.h"

namespace simcore {

struct RotorCoefficients {
    double thrust = 0, torque = 0, side_force = 0, roll_moment = 0, pitch_moment = 0;
};

// Beş katsayının ortak ızgarası: ilerleme oranı ve dikey hız oranı, ikisi de eşit aralıklı.
class RotorTable {
public:
    explicit RotorTable(const Definition& rotor);
    RotorCoefficients At(double advance, double climb) const;

    double radius = 0;   // m
    double inertia = 0;  // kg·m², pervane ve motor rotoru

private:
    double advance_step_ = 0, climb_start_ = 0, climb_step_ = 0;
    int advances_ = 0, climbs_ = 0;
    std::vector<RotorCoefficients> values_;
};

struct DroneMotorModel {
    explicit DroneMotorModel(const Definition& motor);
    double torque_constant = 0;  // N·m/A ve V·s/rad
    double resistance = 0;       // Ω
    double idle_current = 0, current_per_speed = 0;  // A, A·s/rad
    double driver_efficiency = 1;
    double max_current = 0;  // A; sürücünün motora verdiği en yüksek akım

    // Verilen hava torkunu sabit devirde yenmek için gereken gerilim.
    double VoltageFor(double speed, double torque) const {
        return resistance * (idle_current + current_per_speed * speed + torque / torque_constant) + torque_constant * speed;
    }
};

struct RotorInstall {
    std::string name;
    Vec3 at;          // göbek, m
    double spin = 1;  // üstten bakınca saat yönünün tersi +1
    RotorTable table;
    DroneMotorModel motor;
    double thrust_factor = 0;  // askıda itki / (hava yoğunluğu · ω²)
    double torque_arm = 0;     // askıda tork / itki, m
};

struct MultirotorAero {
    explicit MultirotorAero(const Definition& definition);

    std::vector<RotorInstall> rotors;

    Vec3 body_at;                                // gövde kuvvetlerinin noktası
    std::vector<std::vector<double>> body_table;  // geliş açısı (rad; hava alttan artı), yatay m², dikey m², moment m³
    double rotation_drag = 0;                    // m⁵, dönmeye karşı direnç
    double vertical_area = 0;                    // m², hava tam alttan veya üstten gelirken
    double thrust_loss = 0, thrust_loss_speed = 1;  // askıda gövdenin kestiği itki oranı; m/s
    double wake = 0;              // öndeki rotorun arkadakine etkisi
    double side_force_factor = 1, moment_factor = 1, blade_drag = 0;
    double induced_factor = 1.15;
    double vortex_loss = 0;       // hızlı alçalmada en büyük itki kaybı oranı
    double ground_effect = 0;     // yer etkisi çarpanı; 1: Cheeseman-Bennett
};

struct DroneRotorState {
    double speed = 0;       // rad/s
    double thrust = 0;      // N, son adım
    double turbulence = 0;  // girdap halkası sarsıntısı
    bool broken = false;    // pervane kırık
};

struct DroneRotorLoad {
    double torque = 0;  // N·m, havanın palleri frenleyen torku
};

struct MultirotorFlow {
    Vec3 velocity;  // gövde başlangıcının havaya göre hızı, gövde ekseni
    Vec3 rates;     // rad/s
    double density = 1.225;
};

struct MultirotorLoads {
    Vec3 force, moment;
    double vortex = 0;  // girdap halkasının şiddeti, 0-1
};

// heights: rotorların yerden yüksekliği, m. noise: rotor başına birim gürültü; boşsa sarsıntı hesaplanmaz.
MultirotorLoads DroneRotorLoads(const MultirotorAero& aero, const MultirotorFlow& flow, std::vector<DroneRotorState>& rotors, std::vector<DroneRotorLoad>& loads,
                           const std::vector<double>& heights, double (*noise)(void*), void* noise_state, double dt);
// Gövdenin hava direnci.
MultirotorLoads DroneBodyLoads(const MultirotorAero& aero, const MultirotorFlow& flow);

}  // namespace simcore
