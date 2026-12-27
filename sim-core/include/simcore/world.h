#pragma once

#include <map>
#include <memory>
#include <string>
#include <vector>

#include "simcore/entity.h"

namespace simcore {

class World {
public:
    static constexpr double kStep = 1.0 / 120.0;  // s

    explicit World(std::shared_ptr<const EntityLibrary> library);

    EntityId Spawn(const std::string& definition, const std::string& fit = "", const StartState& start = {});
    void Remove(EntityId id);
    Entity& Get(EntityId id);  // yoksa std::out_of_range
    std::vector<EntityId> Ids() const;

    void Step();
    std::int64_t StepCount() const { return step_; }
    double Time() const { return static_cast<double>(step_) * kStep; }

    void SetTerrain(std::shared_ptr<const ITerrain> terrain);
    void SetWind(const Vec3& wind) { environment_.wind = wind; }
    void SetAirDensity(double density) { environment_.air_density = density; }
    void SetTemperatureOffset(double kelvin) { environment_.temperature_offset = kelvin; }  // standart güne göre
    const Environment& GetEnvironment() const { return environment_; }

private:
    std::shared_ptr<const EntityLibrary> library_;
    std::shared_ptr<const ITerrain> terrain_;
    Environment environment_;
    std::map<EntityId, std::unique_ptr<Entity>> entities_;  // sıralı: sonuç ekleme geçmişine bağlı kalmaz
    EntityId next_id_ = 1;
    std::int64_t step_ = 0;
};

}  // namespace simcore
