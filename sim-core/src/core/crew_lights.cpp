#include "simcore/crew_lights.h"

#include <algorithm>
#include <cmath>

namespace simcore {
namespace {

constexpr double kDusk = -1;      // derece; güneş bunun altına inince far yakılır
constexpr double kDawn = 1;       // üstüne çıkınca söndürülür: arada kalan güneş titretmez
constexpr double kLow = 450;      // m, yerden; bunun altında takımı açık uçak inişte veya kalkıştadır
constexpr double kHover = 120;    // m; helikopterde
constexpr double kRolling = 1.5;  // m/s

const Readout* Find(const StatePacket& packet, const std::string& name) {
    const auto at = std::find_if(packet.readouts.begin(), packet.readouts.end(), [&](const Readout& r) { return r.name == name; });
    return at == packet.readouts.end() ? nullptr : &*at;
}

}  // namespace

double SunHeight(const Geodetic& at, const Clock& local, double time_zone) {
    static constexpr int kBefore[] = {0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334};
    const int day = kBefore[std::clamp(local.month, 1, 12) - 1] + local.day;
    const double tilt = DegToRad(-23.44 * std::cos(2 * kPi * (day + 10) / 365.0)), latitude = DegToRad(at.latitude);
    const double angle = DegToRad(15 * (local.hour - time_zone + at.longitude / 15 - 12));
    const double height = std::sin(latitude) * std::sin(tilt) + std::cos(latitude) * std::cos(tilt) * std::cos(angle);
    return RadToDeg(std::asin(std::clamp(height, -1.0, 1.0)));
}

void CrewLights::Tend(World& world, EntityId id, double sun_height, bool flying) {
    if (!world.Has(id)) return Forget(id);
    Entity& entity = world.Get(id);
    const std::string family = entity.GetDefinition().Family();
    const bool ground = family == "ground", wing = family == "fixed_wing", rotor = family == "helicopter";
    if (!ground && !wing && !rotor) return;

    const StatePacket packet = entity.Packet();
    std::map<std::string, std::string>& asked = asked_[id];
    const auto ask = [&](const std::string& name, const std::string& position) {
        std::string& last = asked[name];
        if (last == position) return;
        if (const Readout* now = Find(packet, name); now && now->text != position) entity.Send({name, 0, position});
        last = position;
    };

    const bool was_dark = asked["karanlik"] == "evet", dark = sun_height < (was_dark ? kDawn : kDusk);
    asked["karanlik"] = dark ? "evet" : "hayir";
    bool running = false;
    for (const char* name : {"engine_running", "engine_running_1", "engine_running_2", "engine_running_3", "engine_running_4"})
        if (const Readout* r = Find(packet, name)) running |= r->value > 0.5;
    const State& state = entity.GetState();
    const double speed = Norm(state.velocity);

    if (ground) return ask("headlights", dark && running ? "kisa" : "kapali");

    if (dark || asked.count("cockpit_light")) ask("cockpit_light", dark && running ? "acik" : "kapali");
    if (!flying) return;
    ask("strobe", running ? "acik" : "kapali");
    const Readout *const above = Find(packet, "radar_altitude"), *const gear = Find(packet, "gear_position");
    const bool low = !state.on_ground && above && above->value < (rotor ? kHover : kLow) && (!gear || gear->value > 0.95);
    const bool roll = wing && state.on_ground && speed > 20;  // kalkış veya iniş koşusu
    ask("landing_light", running && (roll || (low && (wing || dark))) ? "inis" : running && dark && state.on_ground && speed > kRolling ? "taksi" : "kapali");
}

}  // namespace simcore
