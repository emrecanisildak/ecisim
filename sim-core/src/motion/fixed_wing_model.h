// Sabit kanatlı bir türün dosyadan hesaplanmış, salt okunur değerleri. Aynı türden bütün uçaklar paylaşır.
#pragma once

#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "jet_engine.h"
#include "jsbsim_aircraft.h"

namespace simcore {

struct SurfaceModel {
    std::string name;
    double min = 0, max = 0;           // derece
    double rate = 0;                   // °/s
    double lag = 0;                    // s
    double pitch = 0, roll = 0, yaw = 0;                // tam komutta derece
    double speedbrake = 0, speedbrake_gear = 0;         // hava freni açıkken derece
    struct Schedule {
        double alpha_gain, lead, pole, pressure_gain, bias;
    };
    std::optional<Schedule> schedule;
};

struct EngineInstall {
    std::string name;
    JetEngineModel engine;
    Vec3 position;
};

struct TankModel {
    std::string name;
    Vec3 position, size;
    double capacity = 0;  // kg
};

struct WheelModel {
    std::string name;
    Vec3 contact;  // yüksüz tekerleğin alt noktası
    double stiffness = 0;
    double steer_max = 0;  // rad
};

struct FixedWingModel {
    explicit FixedWingModel(const Definition& definition);

    // Boş uçak + yakıt; başlangıç noktasına göre.
    void AddHull(double& mass, Vec3& mass_moment, Mat3& inertia) const;

    double mass = 0;
    Vec3 cg;
    Mat3 inertia_origin;
    std::vector<SurfaceModel> surfaces;
    std::vector<std::string> surface_names;
    std::vector<EngineInstall> engines;
    std::vector<TankModel> tanks;
    double fuel_capacity = 0;
    std::vector<WheelModel> wheels;
    double gear_time = 0;            // s
    bool gear_retractable = false;
    double steer_acceleration = 0;   // m/s², burun tekerleğinin isteyebileceği en büyük yanal ivme
    double wheelbase = 0;            // m
    std::vector<double> valid_mach, valid_alpha, valid_beta;
    double alpha_max = 0;            // rad; ikaz ve başlangıç dengesi bunu aşmaz
    JsbsimFile file;
};

}  // namespace simcore
