// Kişinin hız, güç ve yorgunluk kuralları (Design.md 14.1, 14.2, Ek A.7). Konum bilmez.
#pragma once

#include <string>
#include <vector>

#include "simcore/definition.h"
#include "simcore/math.h"

namespace simcore {

enum class Gait { Walk, March, Run, Sprint };
enum class Posture { Standing, Stooped, Crouched, HandsKnees, Prone };
inline constexpr const char* kGaitNames[] = {"yuruyus", "kol", "kosu", "surat"};
inline constexpr const char* kPostureNames[] = {"ayakta", "egik", "comelme", "dort_ayak", "yuzustu"};

// Güçler W/kg vücut kütlesi; grade eğim oranı, load yükün vücut kütlesine oranı.
double WalkCost(double speed, double grade, double load);  // ABD ordusunun yük taşıma denklemi
double RunCost(double speed, double grade, double load);   // Minetti
double MoveCost(double speed, double grade, double load);
// Bu güçle ulaşılan hız.
double SpeedFor(double budget, double grade, double load, double low, double high, double (*cost)(double, double, double));

struct PostureModel {
    double height = 0, radius = 0, length = 0, speed = 0, from_standing = 0, effort = 1;
};

struct GestureModel {
    std::string name;
    double seconds = 0;
    int hands = 0;
};

struct HumanModel {
    explicit HumanModel(const Definition& definition);

    double LoadFactor(double load) const;    // en yüksek hızın yüksüze oranı
    double Acceleration(double load) const;  // zaman sabiti, s

    double mass = 0, height = 0;
    double max_speed = 0, tau = 0, brake = 0, load_factor = 0, backward = 0, sideways = 0;
    double comfort = 0, march = 0, critical = 0, store = 0, recovery = 0;
    double standing_turn = 0, walk_turn = 0, lateral = 0;  // rad/s, rad/s, m/s²
    PostureModel postures[5];
    double look_yaw = 0, look_down = 0, look_up = 0;  // derece
    double jump = 0, step = 0, vault = 0, vault_time = 0, ladder = 0, reach = 0;
    double stairs_factor = 1;  // basamaklı merdivende hızın düz yola oranı
    double max_slope = 1;      // yükselme / yatay yol
    std::vector<std::string> hands;
    std::vector<GestureModel> gestures;
    std::vector<std::vector<double>> walk_by_age;
};

}  // namespace simcore
