#include "decoys.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace simcore {

void Decoys::Configure(const Definition& definition) {
    launchers_.clear();
    for (const Json& item : definition.At("decoys")) {
        Launcher l;
        l.name = item.at("name");
        l.title = l.name == "chaff" ? "folyo" : l.name == "smoke" ? "sis bombası" : "fişek";
        l.airborne = l.name != "smoke";
        l.count = item.at("count");
        l.salvo = item.at("salvo");
        l.together = item.at("together");
        l.interval = item.at("interval_s");
        if (std::any_of(launchers_.begin(), launchers_.end(), [&](const Launcher& other) { return other.name == l.name; }))
            throw std::runtime_error(definition.Id() + ": decoys." + l.name + " iki kez yazılmış");
        launchers_.push_back(std::move(l));
    }
    Reset();
}

void Decoys::AddControls(ControlList& out) const {
    for (const Launcher& l : launchers_) out.push_back({l.name, ControlType::Switch, 0, 10, {}});
}

std::optional<CommandResult> Decoys::Handle(const ControlCommand& command, bool on_ground) {
    for (Launcher& l : launchers_) {
        if (l.name != command.name) continue;
        const int times = static_cast<int>(std::lround(std::clamp(command.value, 0.0, 10.0)));
        if (times == 0) {
            l.owed = 0;
            return CommandResult::Accept();
        }
        if (on_ground && l.airborne) return CommandResult::Reject(l.title + " yerde atılmaz");
        if (l.left == 0) return CommandResult::Reject(l.title + " bitti");
        l.owed = std::min(l.owed + times * l.salvo, l.left);
        return CommandResult::Accept();
    }
    return std::nullopt;
}

void Decoys::Reset() {
    for (Launcher& l : launchers_) {
        l.left = l.count;
        l.owed = 0;  // atılanların sayısı geri sarılmaz: çizen taraf yeniyi bu sayının artışından anlar
        l.wait = 0;
    }
}

void Decoys::Advance(double dt, bool on_ground) {
    for (Launcher& l : launchers_) {
        l.wait = std::max(0.0, l.wait - dt);
        if (on_ground && l.airborne) l.owed = 0;
        if (l.owed == 0 || l.wait > 0) continue;
        const int out = std::min({l.together, l.owed, l.left});
        l.owed -= out;
        l.left -= out;
        l.fired += out;
        l.wait = l.interval;
        if (l.left == 0) l.owed = 0;
    }
}

void Decoys::Write(ReadoutList& out) const {
    for (const Launcher& l : launchers_) {
        out.push_back({l.name + "_left", static_cast<double>(l.left), "", ReadoutGroup::Operator, ""});
        out.push_back({l.name + "_fired", static_cast<double>(l.fired), "", ReadoutGroup::Visual, ""});
    }
}

}  // namespace simcore
