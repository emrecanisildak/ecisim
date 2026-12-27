// Sabit kanatlı bir türün dosyadan hesaplanmış, salt okunur değerleri. Aynı türden bütün uçaklar paylaşır.
#pragma once

#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "airframe.h"
#include "jet_engine.h"
#include "jsbsim_aircraft.h"
#include "propeller_engine.h"

namespace simcore {

struct SurfaceModel {
    std::string name;
    double min = 0, max = 0;           // derece
    double rate = 0;                   // °/s
    double lag = 0;                    // s
    double pitch = 0, roll = 0, yaw = 0;                // tam komutta derece
    double speedbrake = 0, speedbrake_gear = 0;         // hava freni açıkken derece
    double flap = 0;                   // flap kolu tam açıkken derece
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

struct PropellerInstall {
    std::string name;
    ShaftEngineModel engine;
    PropellerModel propeller;
    Vec3 position;
};

struct IcingModel {
    double mass, build_time, shed_time;  // kg, s, s
};

struct FixedWingModel {
    explicit FixedWingModel(const Definition& definition);

    HullModel hull;
    std::vector<SurfaceModel> surfaces;
    std::vector<std::string> surface_names;
    std::vector<EngineInstall> engines;
    std::vector<PropellerInstall> propellers;
    std::optional<IcingModel> icing;
    double max_takeoff = 1e9;        // kg
    std::vector<ContactModel> wheels;
    double gear_time = 0;            // s
    bool gear_retractable = false;
    double steer_acceleration = 0;   // m/s², burun tekerleğinin isteyebileceği en büyük yanal ivme
    double wheelbase = 0;            // m
    std::vector<double> valid_mach, valid_alpha, valid_beta;
    double alpha_max = 0;            // rad; ikaz ve başlangıç dengesi bunu aşmaz
    JsbsimFile file;
};

}  // namespace simcore
