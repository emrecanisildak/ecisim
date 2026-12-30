// Görev katmanı: aynı görevler her aileden varlığa verilir, yerine getirilip getirilmediği dünyadaki konumdan ölçülür.
#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <functional>
#include <memory>
#include <vector>

#include "simcore/mission.h"
#include "support.h"

using namespace simcore;
using doctest::Approx;

namespace {

std::shared_ptr<const EntityLibrary> Library() {
    static const auto library = std::make_shared<EntityLibrary>(std::vector<std::filesystem::path>{test::ShippedData()});
    return library;
}

double Flat(const Vec3& v) { return std::hypot(v.x, v.y); }

struct Stage {
    World world{Library()};
    std::vector<std::unique_ptr<Mission>> missions;

    EntityId Add(const std::string& type, const StartState& start) {
        const EntityId id = world.Spawn(type, "", start);
        for (const SeatInfo& seat : world.Get(id).Seats())
            if (seat.crew || seat.name == "pilot") world.Get(id).Seat(seat.name, 80);
        return id;
    }
    Mission& Give(EntityId id, std::vector<Task> tasks, std::vector<Reaction> reactions = {}) {
        missions.push_back(std::make_unique<Mission>(world, id, std::move(tasks), std::move(reactions)));
        return *missions.back();
    }
    // until doğru olunca veya süre dolunca durur; geçen süreyi verir.
    double Run(double seconds, const std::function<bool()>& until = {}) {
        for (int i = 0; i < std::lround(seconds * 120); ++i) {
            for (const auto& m : missions) m->Update();
            world.Step();
            if (i % 6 == 0 && until && until()) return i / 120.0;
        }
        return seconds;
    }
    const State& At(EntityId id) { return world.Get(id).GetState(); }
};

StartState Air(double altitude, double speed) { return {{0, 0, altitude}, 0, speed, true, 0.6}; }

struct Case {
    const char* type;
    StartState start;
    double leg;        // m, rota kenarı
    double tolerance;  // m
    double seconds;
};

}  // namespace

TEST_CASE("Rota: her aile köşelerin yakınından geçer ve bitirir") {
    const Case cases[] = {
        {"f16", Air(3000, 180), 30000, 3500, 700},   {"cessna172", Air(1500, 50), 6000, 400, 700}, {"b737_800", Air(3000, 170), 40000, 6000, 1100},
        {"tb2", Air(2000, 42), 6000, 600, 900},      {"uh60m", Air(300, 0), 3000, 200, 500},       {"mavic3pro", Air(50, 0), 300, 15, 200},
        {"pikap", {{0, 0, 0}, 0, 0, true}, 300, 8, 200}, {"m60t", {{0, 0, 0}, 0, 0, true}, 200, 8, 200}, {"tir", {{0, 0, 0}, 0, 0, true}, 300, 10, 240},
        {"asker", {}, 40, 2, 200},
    };
    for (const Case& c : cases) {
        CAPTURE(c.type);
        Stage stage;
        const EntityId id = stage.Add(c.type, c.start);
        const double z = c.start.position.z, l = c.leg;
        const std::vector<Vec3> corners = {{l, 0, z}, {l, -l, z + (z > 100 ? 200 : 0)}, {2 * l, -l, z}};
        RouteTask route;
        for (const Vec3& p : corners) route.points.push_back({p, 0});
        Mission& mission = stage.Give(id, {route});
        std::vector<double> nearest(corners.size(), 1e9);
        double lowest = 1e9;
        const double took = stage.Run(c.seconds, [&] {
            const State& s = stage.At(id);
            for (std::size_t i = 0; i < corners.size(); ++i) nearest[i] = std::min(nearest[i], Flat(s.position - corners[i]));
            lowest = std::min(lowest, s.position.z);
            return mission.Done();
        });
        MESSAGE(c.type, ": ", took, " s, köşelere uzaklık ", nearest[0], " ", nearest[1], " ", nearest[2], " m, en alçak ", lowest);
        CHECK(mission.Problem().empty());
        CHECK(mission.Done());
        for (const double d : nearest) CHECK(d < c.tolerance);
        if (z > 0) CHECK(lowest > 0.8 * z);
    }
}

TEST_CASE("Rota: istenirse araziye yakın geçer, istenmezse güvenli yükseklikte kalır") {
    for (const double clearance : {0.0, 9.0}) {
        CAPTURE(clearance);
        Stage stage;
        const EntityId id = stage.Add("f16", Air(12, 180));
        RouteTask route;
        route.points = {{{9000, 0, 12}, 0}};
        route.speed = 180;
        route.clearance = clearance;
        const Mission& mission = stage.Give(id, {route});
        double lowest = 1e9, highest = 0;
        stage.Run(60, [&] {
            lowest = std::min(lowest, stage.At(id).position.z);
            highest = std::max(highest, stage.At(id).position.z);
            return mission.Done();
        });
        MESSAGE("yükseklik ", lowest, " - ", highest, " m");
        CHECK(mission.Done());
        CHECK(lowest > 5);
        if (clearance > 0) CHECK(highest < 25);
        else CHECK(highest > 120);
    }
}

TEST_CASE("Rota: keskin köşede takılıp kalmaz") {
    // Köşe açısı ve bacak boyu; geri dönüş (180) dahil.
    for (const char* type : {"asker", "mavic3pro", "pikap"})
        for (const double corner : {100.0, 135.0, 160.0, 180.0}) {
            CAPTURE(type);
            CAPTURE(corner);
            Stage stage;
            const bool person = std::string(type) == "asker", drone = std::string(type) == "mavic3pro";
            const double leg = person ? 15 : 80, z = drone ? 40 : 0, a = DegToRad(corner);
            const EntityId id = stage.Add(type, drone ? Air(40, 0) : StartState{{0, 0, 0}, 0, 0, true});
            RouteTask route;
            route.points = {{{leg, 0, z}, 0}, {{leg + leg * std::cos(a), -leg * std::sin(a), z}, 0}};
            Mission& mission = stage.Give(id, {route});
            stage.Run(150, [&] { return mission.Done(); });
            CHECK(mission.Done());
        }
}

TEST_CASE("Rota: hızına göre kısa kalan döngü simülasyonu kilitlemez") {
    // İki noktalı kısa döngüde her parçanın sonu uçağa yakın sayılır; noktalar arasında durmadan ileri geri sayılmamalı.
    for (const double leg : {200.0, 1500.0, 5000.0, 7400.0}) {
        CAPTURE(leg);
        Stage stage;
        const EntityId id = stage.Add("f16", Air(1000, 200));
        RouteTask route;
        route.points = {{{leg, 0, 1000}, 0}, {{0, 0, 1000}, 0}};
        route.loop = true;
        const Mission& mission = stage.Give(id, {route});
        stage.Run(90);
        CHECK(mission.Problem().empty());
        CHECK(!mission.Done());
        CHECK(stage.At(id).position.z > 700);
    }
}

TEST_CASE("Bekleme: duramayan uçak daire çizer, helikopter noktada asılı kalır") {
    Stage stage;
    const EntityId plane = stage.Add("cessna172", Air(1500, 50)), heli = stage.Add("ec135", {{2000, 2000, 200}, 0, 0, true, 0.6});
    HoldTask circle, point;
    circle.point = Vec3{3000, 0, 1500};
    circle.radius = 800;
    point.point = Vec3{2500, 2000, 220};
    stage.Give(plane, {circle});
    stage.Give(heli, {point});
    stage.Run(150);
    double low = 1e9, high = 0, off = 0;
    stage.Run(120, [&] {
        const double d = Flat(stage.At(plane).position - *circle.point);
        low = std::min(low, d);
        high = std::max(high, d);
        off = std::max(off, Norm(stage.At(heli).position - *point.point));
        return false;
    });
    MESSAGE("daire yarıçapı ", low, " - ", high, " m; askı sapması ", off, " m");
    CHECK(low > 600);
    CHECK(high < 1000);
    CHECK(off < 6);
}

TEST_CASE("Kol: arkadakiler dönüşten sonra yerlerini bulur") {
    struct Group {
        const char* type;
        StartState start;
        double leg, spacing, seconds, tolerance;
    };
    const Group groups[] = {{"f16", Air(3000, 180), 45000, 150, 420, 60}, {"uh60m", Air(300, 0), 5000, 60, 270, 20}, {"m1083", {{0, 0, 0}, 0, 0, true}, 500, 30, 75, 8}};
    for (const Group& g : groups) {
        CAPTURE(g.type);
        Stage stage;
        const EntityId lead = stage.Add(g.type, g.start);
        const double z = g.start.position.z;
        RouteTask route;
        route.points = {{{g.leg, 0, z}, 0}, {{g.leg, -g.leg, z}, 0}, {{g.leg, -3 * g.leg, z}, 0}};
        const Shape shape = z > 0 ? Shape::Wedge : Shape::Column;
        stage.Give(lead, {route});
        std::vector<EntityId> wing;
        for (int slot = 1; slot <= 2; ++slot) {
            StartState start = g.start;
            const Vec3 offset = FormationOffset(shape, slot, g.spacing);
            start.position = start.position + Vec3{offset.x, -offset.y, 0};
            wing.push_back(stage.Add(g.type, start));
            stage.Give(wing.back(), {FormationTask{lead, offset, 0}});
        }
        double closest = 1e9;
        stage.Run(g.seconds, [&] {
            closest = std::min(closest, Norm(stage.At(wing[0]).position - stage.At(wing[1]).position));
            return false;
        });
        const State& l = stage.At(lead);
        const double course = std::atan2(-l.velocity.y, l.velocity.x);
        for (int slot = 1; slot <= 2; ++slot) {
            const Vec3 o = FormationOffset(shape, slot, g.spacing);
            const Vec3 place = l.position + Vec3{std::cos(course) * o.x - std::sin(course) * o.y, -std::sin(course) * o.x - std::cos(course) * o.y, 0};
            const double miss = Flat(stage.At(wing[slot - 1]).position - place);
            MESSAGE(g.type, " ", slot, ". üye yerinden ", miss, " m, yön ", RadToDeg(course));
            CHECK(miss < g.tolerance);
        }
        CHECK(std::abs(std::remainder(RadToDeg(course) - 90, 360)) < 10);
        MESSAGE(g.type, " kanattakiler birbirine en çok ", closest, " m yaklaştı");
        CHECK(closest > 0.2 * g.spacing);
    }
}

namespace {

// Yerde arka arkaya giden kol: kol başının izinden en çok sapma ve üyelerin birbirine en yakın hâli.
struct ColumnRun {
    Stage stage;
    std::vector<EntityId> ids;
    std::vector<Vec3> track;
    double stray = 0, closest = 1e9, took = 0;
    std::string strayed;
    bool hit = false;  // bir üye kayanın içine girdi

    ColumnRun(const std::vector<const char*>& types, double spacing, const RouteTask& route, double seconds, std::shared_ptr<const IObstacles> solids = {}, int startled = -1) {
        if (solids) stage.world.SetObstacles(solids);
        for (std::size_t i = 0; i < types.size(); ++i) ids.push_back(stage.Add(types[i], {{-spacing * i, 0, 0}, 0, 0, true}));
        FormationTask task;
        task.leader = ids[0];
        for (std::size_t i = 1; i < ids.size(); ++i) task.column.push_back({ids[i], spacing * i});
        RouteTask led = route;
        led.column = task.column;
        Mission& lead = stage.Give(ids[0], {led});
        for (std::size_t i = 1; i < ids.size(); ++i) {
            std::vector<Reaction> reactions;
            if (static_cast<int>(i) == startled) {  // bir üye kısa süre koldan ayrılır
                Reaction r;
                r.after = 25;
                EvadeTask evade;
                evade.kind = EvadeTask::Kind::Break;
                evade.seconds = 8;
                r.task = evade;
                reactions.push_back(r);
            }
            task.offset = FormationOffset(Shape::Column, static_cast<int>(i), spacing);
            stage.Give(ids[i], {task}, reactions);
        }
        track.push_back(stage.At(ids.back()).position);
        double ended = -1;
        took = stage.Run(seconds, [&] {
            const Vec3 head = stage.At(ids[0]).position;
            if (Flat(head - track.back()) > 0.5) track.push_back(head);
            for (std::size_t i = 1; i < ids.size(); ++i) {
                const Vec3 at = stage.At(ids[i]).position;
                hit |= solids && solids->Overlaps(at + Vec3{0, 0, 0.4}, 0.2, 1);
                double off = 1e9;
                for (std::size_t k = 0; k + 1 < track.size(); ++k) {
                    const Vec3 a = track[k], way = track[k + 1] - a;
                    off = std::min(off, Flat(at - (a + way * std::clamp((way.x * (at.x - a.x) + way.y * (at.y - a.y)) / (way.x * way.x + way.y * way.y), 0.0, 1.0))));
                }
                if (off > stray) stray = off, strayed = "; en çok sapan " + std::to_string(i) + ". üye, " + std::to_string(int(at.x)) + " " + std::to_string(int(at.y));
                for (std::size_t j = 0; j < i; ++j) closest = std::min(closest, Flat(at - stage.At(ids[j]).position));
            }
            if (lead.Done() && ended < 0) ended = stage.world.Time();
            return ended >= 0 && stage.world.Time() > ended + 25;
        });
    }
    // Kol durunca üyeler sırayla arka arkadadır ve kıpırdamaz.
    void CheckHalted(double spacing) {
        for (std::size_t i = 1; i < ids.size(); ++i) {
            CAPTURE(i);
            CHECK(Flat(stage.At(ids[i]).velocity) < 0.2);
            CHECK(Flat(stage.At(ids[i]).position - stage.At(ids[i - 1]).position) < 1.6 * spacing);
        }
    }
};

}  // namespace

TEST_CASE("Kol: ağır araç geride kalınca arkasındaki içine girmez") {
    RouteTask route;
    route.speed = 20;  // tankın gidebileceğinden hızlı
    route.points = {{{1500, 0, 0}, 0}};
    ColumnRun run({"kirpi2", "altay", "kirpi2", "m1083"}, 30, route, 200);
    MESSAGE("en yakın ", run.closest, " m, izden sapma ", run.stray, " m, ", run.took, " s");
    CHECK(run.closest > 11);  // tankın ve arkasındakinin gövdeleri arasında en az birkaç metre
    CHECK(run.stray < 1);
}

TEST_CASE("Kol: köşeyi kesmez, önderin izinden geçer ve arkasında durur") {
    struct Group {
        std::vector<const char*> types;
        double spacing, leg, speed, stray, closest;
    };
    const Group groups[] = {{{"m1083", "m1a2", "altay", "kirpi2", "m1083"}, 32, 130, 11, 3, 14}, {{"asker", "asker", "asker", "asker"}, 4, 25, 1.5, 0.8, 2}};
    for (const Group& g : groups) {
        CAPTURE(g.types[0]);
        RouteTask route;
        route.speed = g.speed;
        route.points = {{{g.leg, 0, 0}, 0}, {{g.leg, -g.leg, 0}, 0}, {{2 * g.leg, -g.leg, 0}, 0}, {{2 * g.leg, 0, 0}, 0}};
        ColumnRun run(g.types, g.spacing, route, 200);
        MESSAGE(std::string(g.types[0]), " en yakın ", run.closest, " m, izden sapma ", run.stray, " m, ", run.took, " s", run.strayed);
        CHECK(run.closest > g.closest);
        CHECK(run.stray < g.stray);
        run.CheckHalted(g.spacing);
    }
}

TEST_CASE("Kol: kayaların arasından kimse kayaya girmeden geçer") {
    const auto solids = test::Boulders(2, {{70, 0.3, -0.3}, {120, -0.8, -0.3}, {120, 9, -0.3}, {165, 1, -0.3}, {165, -7, -0.3}});
    RouteTask route;
    route.speed = 9;
    route.points = {{{230, 0, 0}, 0}};
    ColumnRun run({"m1083", "altay", "kirpi2"}, 25, route, 200, solids);
    MESSAGE("en yakın ", run.closest, " m, izden sapma ", run.stray, " m, ", run.took, " s", run.strayed);
    CHECK(!run.hit);
    CHECK(run.closest > 10);
    CHECK(run.stray < 10);  // önderden geniş olan, onun geçtiği aralığa sığmayınca kendi yolunu bulur
    run.CheckHalted(25);
}

TEST_CASE("Kol: ayrılan üye yerine döner, kimseye değmez") {
    RouteTask route;
    route.speed = 9;
    route.points = {{{900, 0, 0}, 0}};
    ColumnRun run({"m1083", "kirpi2", "altay", "m1083"}, 30, route, 250, {}, 1);
    MESSAGE("en yakın ", run.closest, " m, izden sapma ", run.stray, " m, ", run.took, " s");
    CHECK(run.stray > 15);  // gerçekten ayrıldı
    CHECK(run.closest > 9);
    for (std::size_t i = 1; i < run.ids.size(); ++i) {
        CHECK(std::abs(run.stage.At(run.ids[i]).position.y) < 2);
        CHECK(Flat(run.stage.At(run.ids[i]).velocity) < 0.2);
    }
}

TEST_CASE("Kol: önder sert kaçınınca kol dağılmaz, sonra toplanır") {
    Stage stage;
    const EntityId lead = stage.Add("f16", Air(4000, 180)), other = stage.Add("mig21", {{16000, 0, 4000}, 180, 200, true, 0.6});
    RouteTask route, meet;
    route.points = {{{90000, 0, 4000}, 0}};
    meet.points = {{{-60000, 0, 4000}, 0}};
    Reaction reaction;
    reaction.close_to = other;
    reaction.within = 7000;
    EvadeTask evade;
    evade.from = other;
    evade.seconds = 12;
    reaction.task = evade;
    Mission& mission = stage.Give(lead, {route}, {reaction});
    stage.Give(other, {meet});
    std::vector<EntityId> wing;
    for (int slot = 1; slot <= 2; ++slot) {
        StartState start = Air(4000, 180);
        const Vec3 offset = FormationOffset(Shape::Wedge, slot, 120);
        start.position = start.position + Vec3{offset.x, -offset.y, 0};
        wing.push_back(stage.Add("f16", start));
        stage.Give(wing.back(), {FormationTask{lead, offset, 0}});
    }
    bool reacted = false;
    double farthest = 0;
    const auto watch = [&] {
        reacted = reacted || mission.Reacting();
        for (const EntityId id : wing) farthest = std::max(farthest, Flat(stage.At(id).position - stage.At(lead).position));
    };
    stage.Run(60, [&] { watch(); return reacted && !mission.Reacting(); });
    REQUIRE(reacted);
    stage.Run(150, [&] { watch(); return false; });
    MESSAGE("önderden en çok ", farthest, " m ayrıldılar");
    CHECK(farthest < 2500);
    for (const EntityId id : wing) {
        const double off = Flat(stage.At(id).position - stage.At(lead).position);
        MESSAGE("sonunda ", off, " m (yeri 170 m)");
        CHECK(off < 260);
    }
}

TEST_CASE("Kaçınma: yaklaşan varlık görevi keser, sonra rotaya dönülür") {
    Stage stage;
    const EntityId jet = stage.Add("f16", Air(4000, 200)), other = stage.Add("mig21", {{26000, 0, 4000}, 180, 200, true, 0.6});
    RouteTask route, meet;
    route.points = {{{60000, 0, 4000}, 0}};
    meet.points = {{{-60000, 0, 4000}, 0}};
    Reaction reaction;
    reaction.close_to = other;
    reaction.within = 9000;
    EvadeTask evade;
    evade.from = other;
    evade.seconds = 10;
    reaction.task = evade;
    Mission& mission = stage.Give(jet, {route}, {reaction});
    stage.Give(other, {meet});
    double most_load = 0, turned = 0;
    bool reacted = false;
    stage.Run(60, [&] {
        if (mission.Reacting()) {
            reacted = true;
            most_load = std::max(most_load, stage.world.Get(jet).Packet().Value("load_factor"));
            turned = std::max(turned, std::abs(std::remainder(stage.At(jet).HeadingDeg(), 360)));
        }
        return reacted && !mission.Reacting();
    });
    MESSAGE("en çok ", most_load, " g, dönüş ", turned, "°");
    CHECK(reacted);
    CHECK(most_load > 3);
    CHECK(turned > 60);
    // 60 km'nin kalanı olağan hızla altı dakika sürer.
    stage.Run(480, [&] { return mission.Done(); });
    CHECK(mission.Done());
    CHECK(Flat(stage.At(jet).position - route.points[0].position) < 3000);
}

TEST_CASE("Bölge: tarama şeritleri bölgeyi kaplar") {
    const std::vector<Vec3> area = {{0, 0, 0}, {900, 0, 0}, {900, -400, 0}, {0, -400, 0}};
    const std::vector<Vec3> path = SweepPath(area, 100);
    REQUIRE(path.size() == 8);
    for (const Vec3& p : path) CHECK(SignedDistance(area, p) > -1e-6);
    CHECK(std::abs(path[1].x - path[0].x) == Approx(900));  // uzun kenar boyunca

    Stage stage;
    const EntityId drone = stage.Add("mavic3pro", {{0, 0, 60}, 0, 0, true});
    AreaTask task;
    task.area = {{0, 0, 0}, {240, 0, 0}, {240, -120, 0}, {0, -120, 0}};
    task.altitude = 60;
    task.spacing = 40;
    Mission& mission = stage.Give(drone, {task});
    std::vector<bool> seen(72, false);  // 20 m'lik kareler
    stage.Run(300, [&] {
        const Vec3 p = stage.At(drone).position;
        for (int r = 0; r < 12; ++r)
            for (int c = 0; c < 6; ++c)
                if (std::hypot(p.x - (20 * r + 10), p.y + (20 * c + 10)) < 25) seen[r * 6 + c] = true;
        return mission.Done();
    });
    CHECK(mission.Done());
    CHECK(std::count(seen.begin(), seen.end(), true) >= 70);
}

TEST_CASE("Kalkış, dönüş ve piste iniş") {
    for (const char* type : {"cessna172", "f16", "kaan", "tb2", "b737_800", "c130j", "t6", "a320", "u28a", "a10"}) {
        CAPTURE(type);
        Stage stage;
        const Runway runway{{0, 0, 0}, 0, 3300, 45};
        const EntityId id = stage.Add(type, {{60, 0, 0}, 0, 0, true, 0.4});
        TakeoffTask takeoff;
        takeoff.runway = runway;
        takeoff.height = 400;
        LandTask land;
        land.runway = runway;
        const double leg = std::string(type) == "cessna172" || std::string(type) == "tb2" ? 5000 : 12000;
        RouteTask route;
        route.points = {{{leg, 0, 600}, 0}, {{leg, -leg, 600}, 0}};
        Mission& mission = stage.Give(id, {takeoff, route, land});
        double sink = 0, before = 0;
        bool airborne = false, crashed = false;
        const double took = stage.Run(2400, [&] {
            const StatePacket p = stage.world.Get(id).Packet();
            if (p.state.on_ground && airborne && before < 0) sink = std::max(sink, -before);
            airborne |= !p.state.on_ground && p.state.position.z > 50;
            before = p.state.on_ground ? 0 : p.state.velocity.z;
            crashed |= p.Value("structure_contact") != 0;
            return mission.Done() || !mission.Problem().empty();
        });
        const State& s = stage.At(id);
        MESSAGE(type, ": ", took, " s, değme ", sink, " m/s, duruş ", s.position.x, " ", s.position.y, " görev ", mission.Status());
        CHECK(airborne);
        CHECK(mission.Problem().empty());
        CHECK(mission.Done());
        CHECK_FALSE(crashed);
        CHECK(sink < 3);
        CHECK(s.position.x < runway.length);
        CHECK(std::abs(s.position.y) < runway.width / 2);
    }
}

TEST_CASE("Rota: kaya kumesinde ve cikmazda takilmaz") {
    for (const char* type : {"asker", "pikap", "m60t", "tir"}) {
        CAPTURE(type);
        const bool person = std::string(type) == "asker";
        const double k = person ? 0.3 : 1;
        std::vector<Vec3> wall, heap;
        for (double y = -14; y <= 14; y += 3.5) wall.push_back({80 * k, y * k, -0.3});  // gidiş yönüne açık çukur
        for (double x = 62; x < 80; x += 3.5) wall.push_back({x * k, 14 * k, -0.3}), wall.push_back({x * k, -14 * k, -0.3});
        for (int i = 0; i < 60; ++i) heap.push_back({(45 + std::fmod(i * 37.7, 45.0)) * k, (std::fmod(i * 23.3, 50.0) - 25) * k, -0.3});
        for (const auto& places : {wall, heap}) {
            Stage stage;
            const auto solids = test::Boulders(2 * k, places);
            stage.world.SetObstacles(solids);
            const EntityId id = stage.Add(type, {{0, 0, 0}, 0, 0, true});
            RouteTask route;
            route.points = {{{140 * k, 0, 0}, 0}};
            Mission& mission = stage.Give(id, {route});
            bool inside = false;
            const double took = stage.Run(200, [&] {
                inside |= solids->Overlaps(stage.At(id).position + Vec3{0, 0, 0.4}, 0.2, 1);
                return mission.Done();
            });
            MESSAGE(std::string(type), std::string(places.size() == wall.size() ? " cikmaz " : " kume "), took, " s");
            CHECK(mission.Done());
            CHECK(!inside);
        }
    }
}

TEST_CASE("Rota: rastgele dizilmis kayaliklari gecer") {
    int failed = 0, runs = 0;
    std::string who;
    for (const char* type : {"pikap", "m1025", "m60t", "tir"})
        for (int seed = 1; seed <= 12; ++seed) {
            std::vector<Vec3> places;
            unsigned dice = seed * 7919u;
            const auto roll = [&] { return (dice = dice * 1664525u + 1013904223u) / 4294967296.0; };
            const int count = 15 + seed * 5;
            for (int i = 0; i < count; ++i) places.push_back({35 + 80 * roll(), 60 * roll() - 30, -0.3});
            Stage stage;
            stage.world.SetObstacles(test::Boulders(2, places));
            const EntityId id = stage.Add(type, {{0, 0, 0}, 0, 0, true});
            RouteTask route;
            route.points = {{{160, 0, 0}, 0}};
            Mission& mission = stage.Give(id, {route});
            const double took = stage.Run(200, [&] { return mission.Done(); });
            ++runs;
            if (!mission.Done()) ++failed, who += std::string(type) + " " + std::to_string(seed) + " (" + std::to_string(int(stage.At(id).position.x)) + "), ";
            else if (took > 90) who += std::string(type) + " " + std::to_string(seed) + " " + std::to_string(int(took)) + " s, ";
        }
    MESSAGE(failed, " / ", runs, " kaldı; ", who);
    CHECK(failed <= 3);  // en sık dizilişlerde (zeminin beşte biri kaya) tır ve tank geçit bulamayabilir
}

TEST_CASE("Rota: son noktasi kayanin icindeyse yanina varinca biter") {
    Stage stage;
    stage.world.SetObstacles(test::Boulders(3, {{60, 0, -0.3}}));
    const EntityId id = stage.Add("pikap", {{0, 0, 0}, 0, 0, true});
    RouteTask route;
    route.points = {{{60, 0, 0}, 0}};
    Mission& mission = stage.Give(id, {route});
    CHECK(stage.Run(60, [&] { return mission.Done(); }) < 59);
    CHECK(Flat(stage.At(id).position - Vec3{60, 0, 0}) < 12);
}

TEST_CASE("Rota: yolundaki kayaların çevresinden dolaşır, birine de girmez") {
    for (const char* type : {"asker", "pikap", "m1025", "m60t", "tir"}) {
        CAPTURE(type);
        Stage stage;
        const bool person = std::string(type) == "asker";
        const double leg = person ? 40 : 160, size = person ? 1.0 : 2.0;
        const auto solids = test::Boulders(size, {{0.35 * leg, 0.3, -0.3}, {0.7 * leg, -0.8, -0.3}, {leg, -0.5 * leg, -0.3}, {0.7 * leg, 0.09 * leg, -0.3}});
        stage.world.SetObstacles(solids);
        const EntityId id = stage.Add(type, {{0, 0, 0}, 0, 0, true});
        RouteTask route;
        route.points = {{{leg, 0, 0}, 0}, {{leg, -leg, 0}, 0}};
        Mission& mission = stage.Give(id, {route});
        double slowest = 1e9, deepest = 0;
        const double took = stage.Run(person ? 120 : 200, [&] {
            const State& s = stage.At(id);
            if (stage.world.Time() > 10 && !mission.Done()) slowest = std::min(slowest, Flat(s.velocity));
            if (solids->Overlaps(s.position + Vec3{0, 0, 0.4}, 0.2, 1)) deepest = 1;
            return mission.Done();
        });
        MESSAGE(std::string(type), ": ", took, " s, en yavaş ", slowest, " m/s");
        CHECK(mission.Done());
        CHECK(deepest == 0);
        if (!person) CHECK(slowest > 1);  // çarpıp durmadan
    }
}
