#include "lights.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace simcore {
namespace {

// Bu adda okunan değer yoksa aynı adlı kumandanın yeri.
const Readout* Find(const ReadoutList& values, const std::string& name) {
    const auto named = [&](const std::string& n) { return std::find_if(values.begin(), values.end(), [&](const Readout& r) { return r.name == n; }); };
    auto it = named(name);
    if (it == values.end()) it = named("control." + name);
    return it == values.end() ? nullptr : &*it;
}

}  // namespace

bool Lights::Condition::Holds(const ReadoutList& values) const {
    const Readout* const found = Find(values, value);
    return found && (!above || found->value > *above) && (!below || found->value < *below) && 
           (is.empty() || std::find(is.begin(), is.end(), found->text) != is.end());
}

void Lights::Configure(const Definition& definition, double phase) {
    switches_.clear();
    lights_.clear();
    phase_ = phase;
    const auto fail = [&](const std::string& why) { throw std::runtime_error(definition.Id() + ": " + why); };
    if (definition.Has("light_switches"))
        for (const Json& item : definition.At("light_switches")) {
            Switch s;
            s.info = {item.at("name"), ControlType::Switch, 0, 0, item.at("options").get<std::vector<std::string>>()};
            if (s.info.options.empty()) fail("light_switches." + s.info.name + ".options boş");
            s.info.max = static_cast<double>(s.info.options.size() - 1);
            if (const std::string start = item.value("initial", ""); !start.empty()) {
                const auto at = std::find(s.info.options.begin(), s.info.options.end(), start);
                if (at == s.info.options.end()) fail("light_switches." + s.info.name + ".initial: '" + start + "' konumu yok");
                s.initial = static_cast<std::size_t>(at - s.info.options.begin());
            }
            switches_.push_back(std::move(s));
        }
    if (definition.Has("lights"))
        for (const Json& item : definition.At("lights")) {
            Light light;
            light.name = item.at("name");
            const std::string where = "lights." + light.name;
            if (const std::string control = item.value("switch", ""); !control.empty()) {
                const auto at = std::find_if(switches_.begin(), switches_.end(), [&](const Switch& s) { return s.info.name == control; });
                if (at == switches_.end()) fail(where + ".switch: '" + control + "' anahtarı yok");
                light.control = static_cast<int>(at - switches_.begin());
                light.on.assign(at->info.options.size(), false);
                for (const std::string& option : item.value("on", std::vector<std::string>{})) {
                    const auto position = std::find(at->info.options.begin(), at->info.options.end(), option);
                    if (position == at->info.options.end()) fail(where + ".on: '" + control + "' anahtarının '" + option + "' konumu yok");
                    light.on[static_cast<std::size_t>(position - at->info.options.begin())] = true;
                }
            }
            for (auto [key, list] : {std::pair{"when", &light.when}, std::pair{"needs", &light.needs}})
                if (item.contains(key))
                    for (const Json& c : item.at(key)) {
                        Condition condition{c.at("value"), {}, {}, c.value("is", std::vector<std::string>{})};
                        if (c.contains("above")) condition.above = c.at("above").get<double>();
                        if (c.contains("below")) condition.below = c.at("below").get<double>();
                        list->push_back(std::move(condition));
                    }
            if (light.control < 0 && light.when.empty()) fail(where + ": 'switch' veya 'when' gerekli");
            light.blink = item.value("blink_s", std::vector<double>{});
            if (light.blink.size() % 2 != 0 || std::any_of(light.blink.begin(), light.blink.end(), [](double s) { return s <= 0; }))
                fail(where + ".blink_s: yanık ve sönük süreler çift sayıda ve artı olmalı");
            lights_.push_back(std::move(light));
        }
    Reset();
}

void Lights::CheckValues(const ReadoutList& known, const std::string& type) const {
    for (const Light& light : lights_)
        for (const std::vector<Condition>* list : {&light.when, &light.needs})
            for (const Condition& condition : *list)
                if (!Find(known, condition.value))
                    throw std::runtime_error(type + ": lights." + light.name + ": '" + condition.value + "' adlı okunan değer yok");
}

void Lights::AddControls(ControlList& out) const {
    for (const Switch& s : switches_) out.push_back(s.info);
}

std::optional<CommandResult> Lights::Handle(const ControlCommand& command) {
    const auto at = std::find_if(switches_.begin(), switches_.end(), [&](const Switch& s) { return s.info.name == command.name; });
    if (at == switches_.end()) return std::nullopt;
    const std::vector<std::string>& options = at->info.options;
    std::size_t position = 0;
    if (!command.text.empty()) {
        const auto option = std::find(options.begin(), options.end(), command.text);
        if (option == options.end()) return CommandResult::Reject("'" + command.name + "' anahtarının '" + command.text + "' konumu yok");
        position = static_cast<std::size_t>(option - options.begin());
    } else {
        if (command.value < 0 || command.value > at->info.max) return CommandResult::Reject("'" + command.name + "' anahtarının bu sırada konumu yok");
        position = static_cast<std::size_t>(std::lround(command.value));
    }
    if (position != at->position) {
        at->position = position;
        at->changed = time_;
    }
    return CommandResult::Accept();
}

void Lights::Reset() {
    for (Switch& s : switches_) {
        s.position = s.initial;
        s.changed = -phase_;
    }
}

void Lights::Write(ReadoutList& out) const {
    const std::size_t known = out.size();
    std::vector<Readout> added;
    added.reserve(switches_.size() + lights_.size());
    for (const Switch& s : switches_)
        added.push_back({s.info.name, static_cast<double>(s.position), "", ReadoutGroup::Operator, s.info.options[s.position]});
    for (const Light& light : lights_) {
        const Switch* const control = light.control < 0 ? nullptr : &switches_[static_cast<std::size_t>(light.control)];
        const auto holds = [&](const Condition& c) { return c.Holds(out); };
        bool lit = (!control || light.on[control->position]) && (light.when.empty() || std::any_of(light.when.begin(), light.when.end(), holds)) &&
                   std::all_of(light.needs.begin(), light.needs.end(), holds);
        if (lit && !light.blink.empty()) {
            double period = 0;
            for (const double s : light.blink) period += s;
            double left = std::fmod(time_ - (control ? control->changed : -phase_), period);
            std::size_t part = 0;
            while (part + 1 < light.blink.size() && left >= light.blink[part]) left -= light.blink[part++];
            lit = part % 2 == 0;
        }
        added.push_back({"light." + light.name, lit ? 1.0 : 0.0, "", ReadoutGroup::Visual, ""});
    }
    out.reserve(known + added.size());
    std::move(added.begin(), added.end(), std::back_inserter(out));
}

}  // namespace simcore
