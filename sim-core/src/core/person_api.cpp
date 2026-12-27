#include "simcore/person_api.h"

#include <algorithm>
#include <stdexcept>

namespace simcore {

PersonApi::PersonApi(World& world, EntityId person) : world_(world), id_(person) {
    const ControlList controls = world.Get(person).Controls();
    if (std::none_of(controls.begin(), controls.end(), [](const ControlInfo& c) { return c.name == "move_forward"; }))
        throw std::invalid_argument("'" + world.Get(person).GetDefinition().Id() + "' türü kişi değil");
}

CommandResult PersonApi::Move(double forward, double right) {
    if (CommandResult result = Send({"move_forward", forward, ""}); !result) return result;
    return Send({"move_right", right, ""});
}

void PersonApi::Look(double yaw, double pitch) {
    Send({"look_yaw", yaw, ""});
    Send({"look_pitch", pitch, ""});
}

CommandResult PersonApi::Don(const std::string& mount, const std::string& equipment) {
    return Note("don", world_.Get(id_).StartAttach(mount, equipment));
}

CommandResult PersonApi::Doff(const std::string& mount) { return Note("doff", world_.Get(id_).StartDetach(mount)); }

CommandResult PersonApi::Send(const ControlCommand& command) { return Note(command.name, world_.Get(id_).Send(command)); }

CommandResult PersonApi::Note(const std::string& name, CommandResult result) {
    if (!result) rejection_ = name + ": " + result.reason;
    return result;
}

}  // namespace simcore
