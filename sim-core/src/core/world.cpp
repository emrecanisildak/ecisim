#include "simcore/world.h"

#include <stdexcept>

namespace simcore {

World::World(std::shared_ptr<const EntityLibrary> library) : library_(std::move(library)) {
    SetTerrain(std::make_shared<PlaneTerrain>());
}

void World::SetTerrain(std::shared_ptr<const ITerrain> terrain) {
    if (!terrain) throw std::invalid_argument("Zemin boş olamaz");
    terrain_ = std::move(terrain);
    environment_.terrain = terrain_.get();
}

EntityId World::Spawn(const std::string& definition, const std::string& fit, const StartState& start) {
    const DefinitionPtr type = library_->Entity(definition);
    const EntityId id = next_id_++;
    entities_[id] = std::make_unique<Entity>(id, type, library_, library_->ResolveFit(*type, fit), start, environment_);
    return id;
}

void World::Remove(EntityId id) {
    if (entities_.erase(id) == 0) throw std::out_of_range("Entity yok: " + std::to_string(id));
}

Entity& World::Get(EntityId id) {
    const auto it = entities_.find(id);
    if (it == entities_.end()) throw std::out_of_range("Entity yok: " + std::to_string(id));
    return *it->second;
}

std::vector<EntityId> World::Ids() const {
    std::vector<EntityId> ids;
    for (const auto& [id, entity] : entities_) ids.push_back(id);
    return ids;
}

void World::Step() {
    for (auto& [id, entity] : entities_) entity->Step(environment_, kStep);
    ++step_;
}

}  // namespace simcore
