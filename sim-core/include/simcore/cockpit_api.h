// Bütün hava araçlarının kokpitinde ortak olanlar: komut yolu ve bırakılabilen yük.
#pragma once

#include <string>

#include "simcore/entity.h"

namespace simcore {

// Havadaki aracın bırakılabilen yükünü ayırır.
CommandResult ReleaseStore(Entity& aircraft, const std::string& mount);

class CockpitApi {
public:
    CommandResult ReleaseStore(const std::string& mount);  // yalnızca havada, yalnızca bırakılabilen yük
    int EmergencyJettison();                               // bırakılabilen her şey; bırakılan sayısı
    CommandResult Send(const ControlCommand& command) { return aircraft_.Send(command); }
    ControlList AvailableControls() const { return aircraft_.Controls(); }
    int EngineCount() const { return engine_count_; }

protected:
    // Bu adlı kumandası olmayan araçta std::invalid_argument; motorlar engine_control ile başlayan kumandalardan sayılır.
    CockpitApi(Entity& aircraft, const std::string& needed, const std::string& engine_control);

    CommandResult Switch(const char* name, bool on) { return Send({name, on ? 1.0 : 0.0, ""}); }
    std::string EngineControl(const std::string& name, int engine) const {
        return engine_count_ == 1 && engine == 1 ? name : name + "_" + std::to_string(engine);
    }

    Entity& aircraft_;
    int engine_count_ = 0;
};

}  // namespace simcore
