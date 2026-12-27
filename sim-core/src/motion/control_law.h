// Kumanda kanunları: pilot isteğini yüzey komutuna çevirir (Design.md 6.2 ve Ek A.1).
// İşaretler: burun yukarı, sağa yatış ve burun sağa artı.
#pragma once

#include <memory>
#include <string>

#include "simcore/definition.h"

namespace simcore {

struct FlightCondition {
    double pitch_stick = 0, roll_stick = 0, pedal = 0;  // -1 … +1
    double bank = 0, pitch = 0;                         // rad
    double p = 0, q = 0, r = 0;                         // rad/s
    double alpha = 0, beta = 0;                         // rad; beta artı: hava sağdan gelir
    double load_factor = 1;                             // ağırlık merkezinde, G
    double airspeed = 0;                                // m/s
    double dynamic_pressure = 0;                        // Pa
    bool on_ground = false;
    double g_min = 0, g_max = 0, roll_rate_max = 0;     // takılı ekipmanın sınırları (G, rad/s)
};

struct AxisCommands {
    double pitch = 0, roll = 0, yaw = 0;  // -1 … +1
};

class ControlLaw {
public:
    virtual ~ControlLaw() = default;
    virtual void Reset(const AxisCommands& trim) = 0;  // trim: başlangıçta dengeyi veren komut
    virtual AxisCommands Step(const FlightCondition& now, double dt) = 0;
};

// control_law.type adıyla kurar. Yeni bir kanun yalnızca buraya bir satır ekler.
std::unique_ptr<ControlLaw> MakeControlLaw(const Definition& aircraft);

}  // namespace simcore
