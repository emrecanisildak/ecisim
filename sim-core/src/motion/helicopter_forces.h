// Helikoptere etkiyen hava kuvvetleri: ana rotor, kuyruk rotoru, gövde ve kuyruk yüzeyleri.
// Zaman ilerletmez; hareket modeli, başlangıç dengesi ve testler aynı hesabı kullanır.
// Gövde ve kuyruk denklemleri NASA TM-84281'dir (Talbot ve diğ., 1982).
#pragma once

#include <string>
#include <vector>

#include "rotor.h"

namespace simcore {

struct TailRotorModel {
    explicit TailRotorModel(const Definition& definition);

    struct Loads {
        double thrust = 0;  // N, ana rotorun torkunu karşılayan yönde artı
        double drag = 0;    // N, dönme düzlemindeki harekete karşı
        double power = 0;   // W
        double inflow = 0;  // m/s
    };
    // axial: itki yönündeki hız; in_plane: dönme düzlemindeki hız.
    Loads Evaluate(double pitch, double omega, double axial, double in_plane, const AirSample& air) const;

    Vec3 position;
    int blades = 2;
    double radius = 0, chord = 0, gear_ratio = 0;
    double lift_slope = 0, drag = 0, max_loading = 0, induced_factor = 1;
};

// Gövdenin rüzgâr eksenindeki katsayıları: kuvvet/q (m²) ve moment/q (m³).
struct BodyAero {
    explicit BodyAero(const Definition& definition);

    Vec3 position;
    double drag = 0, drag_alpha = 0, drag_alpha2 = 0, drag_beta2 = 0, drag_top = 0, drag_side = 0;
    double lift = 0, lift_alpha = 0, side_beta = 0;
    double roll_beta = 0, pitch = 0, pitch_alpha = 0, pitch_top = 0, yaw_beta = 0, yaw_side = 0;
};

struct TailSurface {
    std::string name;
    bool vertical = false;
    Vec3 position;
    double area = 0, aspect_ratio = 1, sweep = 0, incidence = 0, max_lift = 1, pressure_ratio = 1, tail_rotor_wash = 0;
    std::vector<std::vector<double>> wash;       // [iz açısı °, ana rotor aşağı akımının oranı]
    std::vector<std::vector<double>> incidence_by_cyclic;  // [ileri saykılik konumu -1…1, ek açı °]
};

struct HelicopterCommand {
    RotorCommand rotor;
    double tail = 0;           // rad, kuyruk rotoru palinin açısı
    double cyclic_travel = 0;  // -1…1, ileri artı; kuyruk yüzeyinin bağlı olduğu konum
};

struct HelicopterFlow {
    Vec3 velocity;  // gövde başlangıcının havaya göre hızı, gövde ekseni
    Vec3 rates;
    double hub_height = 1e9;  // m
    AirSample air;
};

struct HelicopterLoads {
    Vec3 force, moment;  // gövde başlangıcına göre, motorun rotora verdiği torkun tepkisi hariç
    RotorLoads rotor;
    TailRotorModel::Loads tail;
};

struct HelicopterAero {
    explicit HelicopterAero(const Definition& definition);

    HelicopterLoads Evaluate(const HelicopterFlow& flow, const HelicopterCommand& command, const RotorState& state, double omega) const;
    double Incidence(const TailSurface& surface, double cyclic_travel) const;

    RotorModel rotor;
    TailRotorModel tail;
    BodyAero body;
    std::vector<TailSurface> surfaces;
};

}  // namespace simcore
