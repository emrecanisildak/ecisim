// Model düzenleyicinin çekirdeğe açılan kapısı; çıktısı JSON'dur.
//   model <kökler> katalog      bütün somut türler
//   model <kökler> tanim <tür>  birleşmiş tanım ve parçaları
//   model <kökler> olc <tür>    türün uçarak veya sürülerek ölçülen başarımı
// Kökler ';' ile ayrılır; önce yazılan kazanır.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <exception>
#include <iostream>
#include <string>
#include <vector>

#include "simcore/mover.h"

using namespace simcore;

namespace {

using LibraryPtr = std::shared_ptr<const EntityLibrary>;

struct Bench {
    explicit Bench(const LibraryPtr& library, const std::string& type, const StartState& start) : world(library), id(world.Spawn(type, "", start)) {
        for (const SeatInfo& seat : Self().Seats())
            if ((seat.crew || seat.name == "pilot" || seat.name == "surucu") && !seat.occupied) Self().Seat(seat.name, 85);
    }
    Entity& Self() { return world.Get(id); }
    double Speed() { return Norm(Self().GetState().velocity); }
    World world;
    EntityId id;
};

void Add(Json& out, const char* name, double value, const char* unit) { out.push_back({{"name", name}, {"value", std::round(value * 100) / 100}, {"unit", unit}}); }

Json MeasureWing(const LibraryPtr& library, const std::string& type) {
    constexpr double kHeight = 3000, kDt = World::kStep;
    Json out = Json::array();
    Reach reach;
    {
        Bench probe(library, type, {{0, 0, kHeight}, 0, 100, true, 0.5});
        reach = Mover::For(probe.world, probe.id)->Can();
    }
    Add(out, "En düşük hız (3000 m)", reach.slowest * 3.6, "km/sa");

    Bench level(library, type, {{0, 0, kHeight}, 0, reach.cruise, true, 0.5});
    const auto pilot = Mover::For(level.world, level.id);
    double top = 0, power = 0, before = level.Speed(), steady = 0;
    for (int i = 0; i < 400 * 120 && steady < 12; ++i) {
        pilot->Move({0, 2000, kHeight}, kDt);
        level.world.Step();
        if (i % 120 != 119) continue;
        const State& s = level.Self().GetState();
        const double now = Norm(s.velocity), gain = now - before;
        // Düz uçuşta artan güç: tırmanışa verilse kazandıracağı düşey hız.
        if (i > 8 * 120) power = std::max(power, now * gain / kGravity + s.velocity.z);
        steady = i > 20 * 120 && std::abs(gain) < 0.05 ? steady + 1 : 0;
        before = now;
        top = std::max(top, now);
    }
    Add(out, "Azami düz uçuş hızı (3000 m)", top * 3.6, "km/sa");
    Add(out, "Tırmanma gücü (3000 m)", power, "m/s");

    if (reach.load > 1.5) {
        Bench turn(library, type, {{0, 0, kHeight}, 0, std::max(reach.cruise, 200.0), true, 0.5});
        const auto puller = Mover::For(turn.world, turn.id);
        double load = 0, course = 0, last = 0;
        for (int i = 0; i < 8 * 120; ++i) {
            const State& s = turn.Self().GetState();
            const double heading = std::atan2(-s.velocity.y, s.velocity.x);
            if (i > 0) course += std::remainder(heading - last, 2 * kPi);
            last = heading;
            puller->Move({RadToDeg(heading) + 90, reach.fastest, kHeight, 0, 9}, kDt);
            turn.world.Step();
            load = std::max(load, turn.Self().Packet().Value("load_factor"));
        }
        Add(out, "Sert dönüşte ulaşılan g", load, "g");
        Add(out, "Sert dönüş hızı (8 s ortalaması)", std::abs(RadToDeg(course)) / 8, "°/s");
    }

    Bench roll(library, type, {{0, 0, 0}, 0, 0, true, 0.5});
    const auto mover = Mover::For(roll.world, roll.id);
    if (auto* wing = dynamic_cast<WingMover*>(mover.get())) {
        for (int i = 0; i < 240 * 120; ++i) {
            const bool done = wing->TakeOffFrom({{0, 0, 0}, 0, 6000, 60}, 100, kDt);
            roll.world.Step();
            const State& s = roll.Self().GetState();
            if (done || s.position.z > 15) {
                Add(out, "Kalkış yolu (15 m yüksekliğe)", s.position.x, "m");
                break;
            }
        }
    }
    return out;
}

Json MeasureGround(const LibraryPtr& library, const std::string& type) {
    Json out = Json::array();
    Bench car(library, type, {{0, 0, 0}, 0, 0, true, 0.7});
    Entity& e = car.Self();
    for (int i = 0; i < 240; ++i) car.world.Step();
    e.Send({"engine", 1, ""});
    e.Send({"gear", 0, "D"});
    e.Send({"parking_brake", 0, ""});
    e.Send({"throttle", 1, ""});
    double fifty = 0, hundred = 0, top = 0, steady = 0, before = 0;
    for (int i = 0; i < 180 * 120 && steady < 6; ++i) {
        car.world.Step();
        const double v = car.Speed(), t = (i + 1) * World::kStep;
        if (fifty == 0 && v > 50 / 3.6) fifty = t;
        if (hundred == 0 && v > 100 / 3.6) hundred = t;
        top = std::max(top, v);
        if (i % 120 != 119) continue;
        steady = i > 10 * 120 && v - before < 0.03 ? steady + 1 : 0;
        before = v;
    }
    Add(out, "Azami hız", top * 3.6, "km/sa");
    if (fifty > 0) Add(out, "0-50 km/sa", fifty, "s");
    if (hundred > 0) Add(out, "0-100 km/sa", hundred, "s");
    e.Send({"throttle", 0, ""});
    e.Send({"brake", 1, ""});
    const Vec3 from = e.GetState().position;
    const double speed = car.Speed();
    for (int i = 0; i < 60 * 120 && car.Speed() > 0.2; ++i) car.world.Step();
    Add(out, "Azami hızdan durma yolu", Norm(e.GetState().position - from), "m");
    Add(out, "Ortalama yavaşlama", speed * speed / (2 * std::max(1.0, Norm(e.GetState().position - from))) / kGravity, "g");
    return out;
}

Json MeasureHelicopter(const LibraryPtr& library, const std::string& type) {
    constexpr double kDt = World::kStep;
    Json out = Json::array();
    Bench hover(library, type, {{0, 0, 60}, 0, 0, true, 0.7});
    const auto pilot = Mover::For(hover.world, hover.id);
    double torque = 0;
    for (int i = 0; i < 30 * 120; ++i) {
        pilot->Hold({0, 0, 60}, 0, kDt);
        hover.world.Step();
        if (i >= 20 * 120) torque += hover.Self().Packet().Value("torque") / (10 * 120);
    }
    Add(out, "Askıda tork (60 m)", torque, "%");
    double top = 0;
    for (int i = 0; i < 90 * 120; ++i) {
        pilot->Move({0, pilot->Can().fastest, 60}, kDt);
        hover.world.Step();
        if (i > 60 * 120) top = std::max(top, hover.Speed());
    }
    Add(out, "Seyirde ulaşılan hız", top * 3.6, "km/sa");
    Add(out, "O hızda tork", hover.Self().Packet().Value("torque"), "%");
    return out;
}

Json MeasureDrone(const LibraryPtr& library, const std::string& type) {
    Json out = Json::array();
    Bench drone(library, type, {{0, 0, 50}, 0, 0, true, 1});
    const auto pilot = Mover::For(drone.world, drone.id);
    double top = 0, climb = 0;
    for (int i = 0; i < 20 * 120; ++i) {
        pilot->Move({0, 100, 50}, World::kStep);
        drone.world.Step();
        top = std::max(top, drone.Speed());
    }
    for (int i = 0; i < 12 * 120; ++i) {
        pilot->Move({0, 0, 400}, World::kStep);
        drone.world.Step();
        climb = std::max(climb, drone.Self().GetState().velocity.z);
    }
    Add(out, "Azami hız", top * 3.6, "km/sa");
    Add(out, "Tırmanma hızı", climb, "m/s");
    return out;
}

}  // namespace

int main(int argc, char** argv) {
    const std::string what = argc > 2 ? argv[2] : "";
    if (argc < 3 || (what != "katalog" && argc < 4)) {
        std::fprintf(stderr, "kullanım: model <kökler> katalog | tanim <tür> | olc <tür>\n");
        return 2;
    }
    try {
        std::vector<std::filesystem::path> roots;
        for (std::string rest = argv[1]; !rest.empty();) {
            const std::size_t cut = rest.find(';');
            roots.emplace_back(rest.substr(0, cut));
            rest = cut == std::string::npos ? "" : rest.substr(cut + 1);
        }
        const auto library = std::make_shared<const EntityLibrary>(roots);
        if (what == "katalog") {
            Json all = Json::array();
            for (const std::string& id : library->List("entities")) {
                try {
                    const DefinitionPtr type = library->Entity(id);
                    if (type->IsAbstract()) continue;
                    all.push_back({{"id", id}, {"name", type->At("display_name")}, {"family", type->Family()}, {"unmanned", type->Has("autopilot")}, {"lineage", type->Lineage()}});
                } catch (const std::exception& e) {
                    all.push_back({{"id", id}, {"error", e.what()}});
                }
            }
            std::cout << all.dump() << "\n";
            return 0;
        }
        const DefinitionPtr type = library->Entity(argv[3]);
        if (what == "tanim") {
            Json parts = Json::object();
            for (const auto& [key, part] : type->Parts()) parts[key.first + "/" + key.second] = part->Data();
            std::cout << Json{{"id", type->Id()}, {"family", type->Family()}, {"lineage", type->Lineage()}, {"data", type->Data()}, {"parts", parts}}.dump() << "\n";
            return 0;
        }
        const std::string family = type->Family();
        const Json measured = family == "fixed_wing"   ? MeasureWing(library, type->Id())
                              : family == "ground"     ? MeasureGround(library, type->Id())
                              : family == "helicopter" ? MeasureHelicopter(library, type->Id())
                              : family == "multirotor" ? MeasureDrone(library, type->Id())
                                                       : Json::array();
        std::cout << measured.dump() << "\n";
        return 0;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "%s\n", e.what());
        return 1;
    }
}
