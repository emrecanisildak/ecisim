#include "simcore/scenario.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <set>
#include <sstream>
#include <stdexcept>

namespace simcore {
namespace {

double Flat(const Vec3& v) { return std::hypot(v.x, v.y); }

Json ReadFile(const std::filesystem::path& file) {
    std::ifstream in(file, std::ios::binary);
    if (!in) throw std::runtime_error("dosya açılamadı: " + file.string());
    return Json::parse(in);
}

// Dosyadaki bir nesne ve yeri. Okunan alanlar işaretlenir; Close okunmamış alanı hata sayar.
class Node {
public:
    Node(const Json& json, std::string path) : json_(&json), path_(std::move(path)) {
        if (!json.is_object()) Fail("nesne bekleniyordu");
    }

    [[noreturn]] void Fail(const std::string& why) const { throw std::runtime_error((path_.empty() ? "" : path_ + ": ") + why); }
    [[noreturn]] void Fail(const char* key, const std::string& why) const { throw std::runtime_error(Path(key) + ": " + why); }
    bool Has(const char* key) const { return json_->contains(key) && !json_->at(key).is_null(); }
    const Json& Raw(const char* key) {
        used_.insert(key);
        if (!Has(key)) Fail(key, "eksik");
        return json_->at(key);
    }

    std::string Text(const char* key) {
        const Json& v = Raw(key);
        if (!v.is_string()) Fail(key, "metin olmalı");
        return v.get<std::string>();
    }
    std::string Text(const char* key, const std::string& fallback) { return Has(key) ? Text(key) : (used_.insert(key), fallback); }
    double Number(const char* key, double low, double high) {
        const Json& v = Raw(key);
        if (!v.is_number()) Fail(key, "sayı olmalı");
        const double value = v.get<double>();
        if (!(value >= low && value <= high)) {
            char text[96];
            std::snprintf(text, sizeof text, "%g, %g ile %g arasında olmalı", value, low, high);
            Fail(key, text);
        }
        return value;
    }
    double Number(const char* key, double low, double high, double fallback) { return Has(key) ? Number(key, low, high) : (used_.insert(key), fallback); }
    bool Flag(const char* key, bool fallback) {
        used_.insert(key);
        if (!Has(key)) return fallback;
        if (!json_->at(key).is_boolean()) Fail(key, "true veya false olmalı");
        return json_->at(key).get<bool>();
    }
    template <class T>
    T Choice(const char* key, const std::vector<std::pair<const char*, T>>& options, const char* fallback = nullptr) {
        const std::string text = fallback ? Text(key, fallback) : Text(key);
        std::string all;
        for (const auto& [name, value] : options) {
            if (text == name) return value;
            all += (all.empty() ? "" : ", ") + std::string(name);
        }
        Fail(key, "'" + text + "' yok; " + all);
    }
    Node Child(const char* key) { return Node(Raw(key), Path(key)); }
    std::vector<Node> List(const char* key) {
        used_.insert(key);
        std::vector<Node> out;
        if (!Has(key)) return out;
        if (!json_->at(key).is_array()) Fail(key, "liste olmalı");
        for (std::size_t i = 0; i < json_->at(key).size(); ++i) out.emplace_back(json_->at(key)[i], Path(key) + "[" + std::to_string(i) + "]");
        return out;
    }
    void Ignore(const char* key) { used_.insert(key); }
    void Close() const {
        for (const auto& [key, value] : json_->items())
            if (!used_.count(key)) Fail(key.c_str(), "böyle bir alan yok");
    }

private:
    std::string Path(const std::string& key) const { return path_.empty() ? key : path_ + "." + key; }
    const Json* json_;
    std::string path_;
    std::set<std::string> used_;
};

constexpr double kDay = 86400;
constexpr std::int64_t kLightSteps = 60;  // mürettebat ışıklara yarım saniyede bir bakar

int DaysIn(int year, int month) {
    static constexpr int kDays[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    return month == 2 && (year % 4 == 0 && (year % 100 != 0 || year % 400 == 0)) ? 29 : kDays[month - 1];
}

}  // namespace

Region Region::Load(const std::filesystem::path& folder) {
    const Json json = ReadFile(folder / "region.json");
    Region out;
    out.name = json.at("name");
    out.frame = GeoFrame(json.at("origin").at("latitude"), json.at("origin").at("longitude"));
    out.half_size = json.at("half_size_m");
    out.time_zone = json.at("time_zone_h");
    out.terrain = std::make_shared<HeightMap>(HeightMap::Load(folder / "heights.bin"));
    for (const Json& airport : json.at("airports"))
        for (const Json& strip : airport.at("runways")) {
            Vec3 end[2];
            for (int i = 0; i < 2; ++i) {
                const Json& e = strip.at("ends").at(i);
                end[i] = out.frame.ToWorld({e.at("latitude"), e.at("longitude"), 0});
                end[i].z = out.Ground(end[i].x, end[i].y);
            }
            for (int i = 0; i < 2; ++i) {
                const Vec3 d = end[1 - i] - end[i];
                out.runways[airport.at("id").get<std::string>() + "/" + strip.at("ends").at(i).at("name").get<std::string>()] =
                    {end[i], std::fmod(RadToDeg(std::atan2(-d.y, d.x)) + 360, 360.0), Flat(d), strip.at("width_m")};
            }
        }
    return out;
}

// Dosyayı okurken kurulanlar: adlar numaralara, enlem ve boylam metrelere döner.
struct ScenarioRun::Reader {
    ScenarioRun& run;
    std::map<std::string, std::vector<PathPoint>> routes;
    std::map<std::string, bool> loops;
    std::map<std::string, std::vector<Vec3>> areas;
    struct Formation {
        Shape shape = Shape::Wedge;
        double spacing = 0;
        std::vector<std::string> members;  // ilki önde
        bool place = true;                 // üyeler başlangıçta kolun yerlerine konur
    };
    std::map<std::string, Formation> formations;
    std::map<std::string, EntityId> ids;

    const Region& Where() const { return run.region_; }

    Vec3 Place(Node& node) const {
        const double lat = node.Number("latitude", -90, 90), lon = node.Number("longitude", -180, 180);
        Vec3 p = run.region_.frame.ToWorld({lat, lon, 0});
        if (std::max(std::abs(p.x), std::abs(p.y)) > Where().half_size) node.Fail("nokta '" + Where().name + "' bölgesinin dışında");
        const double ground = Where().Ground(p.x, p.y);
        if (node.Has("height_m") && node.Has("altitude_m")) node.Fail("height_m (yerden) ile altitude_m (denizden) birlikte yazılmaz");
        p.z = node.Has("altitude_m") ? node.Number("altitude_m", -500, 20000) : ground + node.Number("height_m", 0, 20000, 0);
        if (p.z < ground - 1) node.Fail("nokta arazinin altında");
        return p;
    }
    // Dosyada yön gerçek kuzeye göredir.
    double Heading(Node& node, const char* key, double fallback, const Vec3& at) const {
        return node.Number(key, -360, 360, fallback) - run.region_.frame.Convergence(at);
    }

    std::vector<Vec3> Corners(Node& node) const {
        std::vector<Vec3> out;
        for (Node& p : node.List("points")) {
            out.push_back(Place(p));
            p.Close();
        }
        if (out.size() < 3) node.Fail("points", "bölgenin en az üç köşesi olmalı");
        return out;
    }
    const std::vector<Vec3>& Area(Node& node, const char* key) const {
        const std::string name = node.Text(key);
        const auto it = areas.find(name);
        if (it == areas.end()) node.Fail(key, "'" + name + "' adlı bölge yok");
        return it->second;
    }
    EntityId Other(Node& node, const char* key) const {
        const std::string name = node.Text(key);
        const auto it = ids.find(name);
        if (it == ids.end()) node.Fail(key, "'" + name + "' adlı varlık yok");
        return it->second;
    }
    std::optional<Runway> Strip(Node& node) const {
        if (!node.Has("runway")) return std::nullopt;
        const std::string name = node.Text("runway");
        const auto it = Where().runways.find(name);
        if (it == Where().runways.end()) node.Fail("runway", "'" + name + "' adlı pist yok");
        return it->second;
    }

    WeatherSample Weather(Node& node) const {
        WeatherSample out;
        const double from = DegToRad(node.Number("wind_from_deg", -360, 360, 0) - run.region_.frame.Convergence({})), wind = node.Number("wind_mps", 0, 80, 0);
        out.wind = {-wind * std::cos(from), wind * std::sin(from), 0};
        // Sıcaklık bölgenin ortasındaki yerde ölçülmüş gibidir; çekirdek standart güne göre farkı ister.
        if (node.Has("temperature_c")) out.temperature_offset = node.Number("temperature_c", -60, 60) - (15 - 0.0065 * Where().Ground(0, 0));
        out.pressure_ratio = node.Number("pressure_hpa", 900, 1080, 1013.25) / 1013.25;
        out.cloud_cover = node.Number("cloud_cover", 0, 1, 0);
        out.cloud_base = node.Number("cloud_base_m", 0, 15000, 1500);
        out.dust = node.Number("dust", 0, 1, 0);
        out.visibility = node.Number("visibility_m", 10, 100000, 40000 * std::pow(0.0075, out.dust));  // verilmemişse toz belirler: fırtınada 300 m
        out.rain = node.Number("rain", 0, 1, 0);
        out.snowfall = node.Number("snowfall", 0, 1, 0);
        out.icing = node.Number("icing", 0, 1, 0);
        out.thunder = node.Flag("thunder", false);
        out.wetness = std::min(1.0, 3 * out.rain);
        out.snow = node.Number("snow_cover", 0, 1, std::min(1.0, 2 * out.snowfall));
        return out;
    }

    Task ReadTask(Node& node) const {
        enum Kind { Route, AreaKind, Hold, Form, Evade, Takeoff, Land, Wait };
        const Kind kind = node.Choice<Kind>("type", {{"rota", Route}, {"bolge", AreaKind}, {"bekle", Hold}, {"kol", Form}, {"kacin", Evade},
                                                     {"kalkis", Takeoff}, {"inis", Land}, {"dur", Wait}});
        const auto speed = [&] { return node.Number("speed_mps", 0, 1000, 0); };
        Task out;
        switch (kind) {
            case Route: {
                RouteTask t;
                const std::string name = node.Text("route");
                const auto it = routes.find(name);
                if (it == routes.end()) node.Fail("route", "'" + name + "' adlı rota yok");
                t.points = it->second;
                t.loop = node.Flag("loop", loops.at(name));
                t.clearance = node.Number("clearance_m", 0, 5000, 0);
                t.speed = speed();
                out = t;
                break;
            }
            case AreaKind: {
                AreaTask t;
                t.area = Area(node, "area");
                t.pattern = node.Choice<AreaTask::Pattern>("pattern", {{"tarama", AreaTask::Pattern::Sweep}, {"cevre", AreaTask::Pattern::Edge}}, "tarama");
                double ground = -1e9;
                for (const Vec3& p : t.area) ground = std::max(ground, Where().Ground(p.x, p.y));
                t.altitude = ground + node.Number("height_m", 0, 20000, 300);
                t.spacing = node.Number("spacing_m", 0, 50000, 0);
                t.seconds = node.Number("seconds", 0, 1e6, 0);
                t.speed = speed();
                out = t;
                break;
            }
            case Hold: {
                HoldTask t;
                if (node.Has("latitude")) t.point = Place(node);
                t.radius = node.Number("radius_m", 0, 50000, 0);
                t.seconds = node.Number("seconds", 0, 1e6, 0);
                t.speed = speed();
                out = t;
                break;
            }
            case Form: {
                FormationTask t;
                t.leader = Other(node, "leader");
                const Shape shape = ReadShape(node);
                const double spacing = node.Number("spacing_m", 1, 5000, 50);
                t.offset = FormationOffset(shape, static_cast<int>(node.Number("slot", 1, 200, 1)), spacing);
                t.offset.z = node.Number("above_m", -1000, 1000, 0);
                t.seconds = node.Number("seconds", 0, 1e6, 0);
                out = t;
                break;
            }
            case Evade: {
                EvadeTask t;
                using K = EvadeTask::Kind;
                t.kind = node.Choice<K>("manoeuvre", {{"sert_donus", K::Break}, {"zikzak", K::Weave}, {"dalis", K::Dive}, {"uzaklas", K::Extend}}, "sert_donus");
                if (node.Has("from")) t.from = Other(node, "from");
                t.seconds = node.Number("seconds", 1, 600, 12);
                t.decoys = node.Flag("decoys", true);
                out = t;
                break;
            }
            case Takeoff: {
                TakeoffTask t;
                t.runway = Strip(node);
                t.height = node.Number("height_m", 3, 5000, 300);
                out = t;
                break;
            }
            case Land: {
                LandTask t;
                t.runway = Strip(node);
                if (node.Has("latitude")) t.point = Place(node);
                out = t;
                break;
            }
            case Wait: out = WaitTask{node.Number("seconds", 0, 1e6)}; break;
        }
        node.Close();
        return out;
    }

    static Shape ReadShape(Node& node) {
        return node.Choice<Shape>("shape", {{"kol", Shape::Column}, {"hat", Shape::Line}, {"kama", Shape::Wedge}, {"kademe_sag", Shape::EchelonRight},
                                            {"kademe_sol", Shape::EchelonLeft}}, "kama");
    }

    void ReadClock(Node& root) {
        const std::string text = root.Text("time", "2026-06-21T12:00");
        int hour = 0, minute = 0;
        Clock& c = run.start_;
        std::istringstream in(text);
        char s1 = 0, s2 = 0, s3 = 0, s4 = 0;
        in >> c.year >> s1 >> c.month >> s2 >> c.day >> s3 >> hour >> s4 >> minute;
        if (!in || s1 != '-' || s2 != '-' || s3 != 'T' || s4 != ':' || c.year < 1900 || c.year > 2200 || c.month < 1 ||
            c.month > 12 || c.day < 1 || c.day > DaysIn(c.year, c.month) || hour < 0 || hour > 23 || minute < 0 || minute > 59)
            root.Fail("time", "'" + text + "' okunamadı; örnek: 2026-06-21T14:30");
        c.hour = hour + minute / 60.0;
    }

    void ReadShapes(Node& root) {
        for (Node& node : root.List("routes")) {
            const std::string id = node.Text("id");
            node.Ignore("name");
            std::vector<PathPoint> points;
            for (Node& p : node.List("points")) {
                PathPoint point{Place(p), p.Number("speed_mps", 0, 1000, 0)};
                p.Close();
                points.push_back(point);
            }
            if (points.empty()) node.Fail("points", "rotada nokta yok");
            loops[id] = node.Flag("loop", false);
            node.Close();
            if (!routes.emplace(id, std::move(points)).second) node.Fail("id", "'" + id + "' iki kez yazılmış");
        }
        for (Node& node : root.List("areas")) {
            const std::string id = node.Text("id");
            node.Ignore("name");
            std::vector<Vec3> corners = Corners(node);
            node.Close();
            if (!areas.emplace(id, std::move(corners)).second) node.Fail("id", "'" + id + "' iki kez yazılmış");
        }
        for (Node& node : root.List("formations")) {
            const std::string id = node.Text("id");
            node.Ignore("name");
            Formation f;
            f.shape = ReadShape(node);
            f.spacing = node.Number("spacing_m", 1, 5000);
            f.place = node.Flag("place", true);
            const Json& members = node.Raw("members");
            if (!members.is_array() || members.size() < 2) node.Fail("members", "en az iki varlık gerekli");
            for (const Json& m : members) {
                if (!m.is_string()) node.Fail("members", "varlık adları metin olmalı");
                f.members.push_back(m.get<std::string>());
            }
            node.Close();
            if (!formations.emplace(id, std::move(f)).second) node.Fail("id", "'" + id + "' iki kez yazılmış");
        }
    }

    void ReadWeather(Node& root) {
        if (!root.Has("weather")) {
            root.Ignore("weather");
            return;
        }
        Node node = root.Child("weather");
        std::vector<ZonedWeather::Zone> zones;
        for (Node& z : node.List("zones")) {
            ZonedWeather::Zone zone;
            zone.name = z.Text("name", "");
            if (z.Has("area")) zone.polygon = Area(z, "area");
            else {
                zone.center = Place(z);
                zone.radius = z.Number("radius_m", 100, 100000);
            }
            zone.edge = z.Number("edge_m", 1, 50000, 2000);
            zone.base = z.Number("base_m", -500, 20000, -500);
            zone.top = z.Number("top_m", -500, 30000, 30000);
            zone.weather = Weather(z);
            const double to = DegToRad(z.Number("moves_to_deg", -360, 360, 0) - run.region_.frame.Convergence({})), moves = z.Number("moves_mps", 0, 60, 0);
            zone.drift = {moves * std::cos(to), -moves * std::sin(to), 0};
            z.Close();
            zones.push_back(std::move(zone));
        }
        const WeatherSample general = Weather(node);
        node.Close();
        run.world_.SetWeather(std::make_shared<ZonedWeather>(general, std::move(zones)));
    }

    void ReadEvents(Node& root) {
        constexpr int kBlast = -1;
        for (Node& node : root.List("events")) {
            Happening h;
            using Kind = Effect::Kind;
            const int type = node.Choice<int>("type", {{"patlama", kBlast}, {"yangin", int(Kind::Fire)}, {"isaret_dumani", int(Kind::Signal)}, {"sis_perdesi", int(Kind::Screen)},
                                                       {"aydinlatma", int(Kind::Illumination)}, {"toz_hortumu", int(Kind::Whirl)}, {"aniz_yangini", int(Kind::Field)}});
            node.Ignore("name");
            node.Ignore("id");
            h.at = node.Number("at_s", 0, 1e6);
            h.every = node.Number("every_s", 0, 1e6, 0);
            if (type != kBlast) {
                h.effect = ReadEffect(node, static_cast<Kind>(type));
                node.Close();
                run.happenings_.push_back(h);
                continue;
            }
            h.position = Place(node);
            h.size = node.Number("size_m", 0.5, 60, 8);
            h.kind = node.Choice<Burst::Kind>("kind", {{"patlayici", Burst::Kind::Blast}, {"yakit", Burst::Kind::Fuel}, {"carpma", Burst::Kind::Impact}}, "patlayici");
            node.Close();
            run.happenings_.push_back(h);
        }
    }

    Effect ReadEffect(Node& node, Effect::Kind kind) {
        static const std::map<std::string, Vec3> kColors = {{"beyaz", {0.92, 0.92, 0.92}}, {"kirmizi", {0.90, 0.07, 0.06}}, {"yesil", {0.07, 0.60, 0.16}}, {"sari", {0.95, 0.72, 0.05}},
                                                            {"mor", {0.42, 0.10, 0.62}}, {"turuncu", {0.98, 0.33, 0.03}}};
        Effect e;
        e.kind = kind;
        if (kind == Effect::Kind::Illumination && !node.Has("altitude_m") && !node.Has("height_m")) {
            e.position = Place(node);
            e.position.z += 450;
        } else e.position = Place(node);
        const double usual[] = {600, 75, 60, 55, 180, 600};  // s
        e.duration = node.Number("duration_s", 1, 1e6, usual[static_cast<int>(kind)]);
        switch (kind) {
            case Effect::Kind::Fire: e.size = node.Number("size_m", 0.5, 20, 3); break;
            case Effect::Kind::Whirl: e.size = node.Number("size_m", 1, 15, 4); break;
            case Effect::Kind::Field:
                e.size = node.Number("size_m", 30, 400, 150);
                e.width = node.Number("width_m", 0, 200, 40);
                e.speed = node.Number("speed_mps", 0, 5, 0);
                break;
            case Effect::Kind::Screen:
                e.size = node.Number("size_m", 15, 80, 32);
                e.heading = Heading(node, "heading_deg", 0, e.position);
                break;
            case Effect::Kind::Signal: {
                const std::string color = node.Text("color", "turuncu");
                const auto it = kColors.find(color);
                if (it == kColors.end()) node.Fail("color", "'" + color + "' yok; beyaz, kirmizi, yesil, sari, mor, turuncu");
                e.color = it->second;
                e.size = 0.35;
                break;
            }
            case Effect::Kind::Illumination: break;
        }
        return e;
    }

    // Yerde arka arkaya gidenler birbirini tanır; önleri kol başının izini sürer. Kol, en yavaş üyesinin yetişebileceği hızda gider.
    template <class Orders>
    static void LinkColumns(World& world, std::vector<Orders>& orders) {
        const auto grounded = [&](EntityId id) {
            const std::string& family = world.Get(id).GetDefinition().Family();
            return family == "ground" || family == "human";
        };
        std::map<EntityId, std::vector<ColumnMate>> columns;
        const auto each = [&](const auto& visit) {
            for (Orders& o : orders)
                for (Task& t : o.tasks)
                    if (auto* f = std::get_if<FormationTask>(&t); f && f->offset.x < 0 && std::abs(f->offset.y) < 0.5 && grounded(o.actor->entity) && grounded(f->leader)) visit(o.actor->entity, *f);
        };
        each([&](EntityId id, const FormationTask& f) { columns[f.leader].push_back({id, -f.offset.x}); });
        for (auto& [leader, column] : columns) std::sort(column.begin(), column.end(), [](const ColumnMate& a, const ColumnMate& b) { return a.back < b.back; });
        each([&](EntityId, FormationTask& f) { f.column = columns[f.leader]; });
        for (Orders& o : orders) {
            const auto column = columns.find(o.actor->entity);
            if (column == columns.end()) continue;
            const double usual = Mover::For(world, o.actor->entity)->Can().cruise;
            double slowest = 1e9;
            for (const ColumnMate& m : column->second) slowest = std::min(slowest, 0.9 * Mover::For(world, m.id)->Can().fastest);
            const auto limit = [&](double& speed) { speed = std::min(speed > 0 ? speed : usual, slowest); };
            for (Task& t : o.tasks)
                if (auto* route = std::get_if<RouteTask>(&t)) {
                    limit(route->speed);
                    route->column = column->second;
                    for (PathPoint& p : route->points) p.speed = std::min(p.speed, slowest);  // 0: görevin hızı
                } else if (auto* area = std::get_if<AreaTask>(&t)) {
                    limit(area->speed);
                    area->column = column->second;
                }
        }
    }

    void ReadEntities(Node& root) {
        std::vector<Node> nodes = root.List("entities");
        // Elle kullanımın dünyası boştur: araçları kullanıcı koyar.
        if (nodes.empty() && !root.Flag("free_play", false)) root.Fail("entities", "senaryoda varlık yok");
        World& world = run.world_;

        std::map<std::string, std::pair<const Formation*, int>> slots;
        for (const auto& [id, f] : formations)
            for (std::size_t i = 0; i < f.members.size(); ++i)
                if (!slots.emplace(f.members[i], std::pair(&f, static_cast<int>(i))).second)
                    root.Fail("formations", "'" + f.members[i] + "' birden çok kolda");

        std::map<std::string, StartState> starts;
        std::vector<std::string> names;
        // Kolun önündeki önce konur; arkadakilerin yeri ona göre bulunur.
        for (const bool followers : {false, true})
            for (Node& node : nodes) {
                const std::string id = node.Text("id");
                const auto slot = slots.find(id);
                const bool follows = slot != slots.end() && slot->second.second > 0 && slot->second.first->place;
                if (follows != followers) continue;
                if (starts.count(id)) node.Fail("id", "'" + id + "' iki kez yazılmış");
                const std::string type = node.Text("type"), fit = node.Text("fit", "");
                StartState start;
                if (follows) {
                    const Formation& f = *slot->second.first;
                    const auto lead = starts.find(f.members[0]);
                    if (lead == starts.end()) node.Fail("kolun önündeki '" + f.members[0] + "' adlı varlık yok");
                    start = lead->second;
                    const Vec3 o = FormationOffset(f.shape, slot->second.second, f.spacing);
                    const double h = DegToRad(start.heading_deg), above = start.position.z - Where().Ground(start.position.x, start.position.y);
                    start.position.x += o.x * std::cos(h) - o.y * std::sin(h);
                    start.position.y += -o.x * std::sin(h) - o.y * std::cos(h);
                    start.position.z = Where().Ground(start.position.x, start.position.y) + (above > 1 ? above : 0);
                    for (const char* key : {"latitude", "longitude", "height_m", "altitude_m", "heading_deg", "speed_mps", "engine_on", "fuel"}) node.Ignore(key);
                } else {
                    start.position = Place(node);
                    start.heading_deg = Heading(node, "heading_deg", 0, start.position);
                    start.speed = node.Number("speed_mps", 0, 1000, 0);
                    start.engine_on = node.Flag("engine_on", true);
                    start.fuel_fraction = node.Number("fuel", 0, 1, 0.7);
                }
                Actor actor;
                actor.id = id;
                actor.name = node.Text("name", id);
                actor.side = node.Text("side", "tarafsiz");
                if (actor.side != "mavi" && actor.side != "kirmizi" && actor.side != "tarafsiz") node.Fail("side", "'" + actor.side + "' yok; mavi, kirmizi, tarafsiz");
                try {
                    const auto type_data = world.Library()->Entity(type);
                    const bool airborne = start.position.z > Where().Ground(start.position.x, start.position.y) + 1;
                    if (airborne && type_data->Family() == "fixed_wing" && start.speed == 0) {
                        // Hız yazılmamış uçak olağan hızıyla başlar: türün yapabildikleri havadaki bir örnekten okunur.
                        World probe(world.Library());
                        const EntityId p = probe.Spawn(type, fit, {{0, 0, 2000}, 0, 120, true});
                        start.speed = Mover::For(probe, p)->Can().cruise;
                    }
                    actor.entity = world.Spawn(type, fit, start);
                    Entity& entity = world.Get(actor.entity);
                    for (const SeatInfo& seat : entity.Seats())
                        if ((seat.crew || seat.name == "pilot") && !seat.occupied) entity.Seat(seat.name, 85);
                } catch (const std::exception& e) {
                    node.Fail("type", e.what());
                }
                starts[id] = start;
                ids[id] = actor.entity;
                run.actors_.push_back(std::move(actor));
            }
        for (const auto& [id, f] : formations)
            for (const std::string& m : f.members)
                if (!ids.count(m)) root.Fail("formations", "'" + m + "' adlı varlık yok");

        struct Orders {
            Actor* actor;
            std::vector<Task> tasks;
            std::vector<Reaction> reactions;
        };
        std::vector<Orders> orders;
        for (Node& node : nodes) {
            const std::string id = node.Text("id");
            Actor& actor = *std::find_if(run.actors_.begin(), run.actors_.end(), [&](const Actor& a) { return a.id == id; });
            std::vector<Task> tasks;
            for (Node& t : node.List("tasks")) tasks.push_back(ReadTask(t));
            std::vector<Reaction> reactions;
            for (Node& r : node.List("reactions")) {
                Reaction reaction;
                Node when = r.Child("when");
                if (when.Has("near")) {
                    reaction.close_to = Other(when, "near");
                    reaction.within = when.Number("within_m", 1, 200000);
                }
                if (when.Has("inside")) reaction.inside = Area(when, "inside");
                if (when.Has("after_s")) reaction.after = when.Number("after_s", 0, 1e6);
                if (reaction.close_to == 0 && reaction.inside.empty() && !reaction.after) when.Fail("near, inside veya after_s gerekli");
                when.Close();
                Node act = r.Child("do");
                reaction.task = ReadTask(act);
                reaction.once = r.Flag("once", true);
                r.Close();
                reactions.push_back(std::move(reaction));
            }
            // Görevi olmayan kol üyesi öndekini izler; yerdeki uçak önce kalkar.
            if (const auto slot = slots.find(id); tasks.empty() && slot != slots.end() && slot->second.second > 0) {
                const Formation& f = *slot->second.first;
                if (world.Get(actor.entity).GetDefinition().Family() == "fixed_wing" && world.Get(actor.entity).GetState().on_ground) tasks.push_back(TakeoffTask{});
                tasks.push_back(FormationTask{ids.at(f.members[0]), FormationOffset(f.shape, slot->second.second, f.spacing), 0});
            }
            node.Close();
            orders.push_back({&actor, std::move(tasks), std::move(reactions)});
        }
        LinkColumns(world, orders);
        for (Orders& o : orders) o.actor->mission = std::make_unique<Mission>(world, o.actor->entity, std::move(o.tasks), std::move(o.reactions));
    }
};

ScenarioRun::ScenarioRun(const Json& scenario, const Region& region, std::shared_ptr<const EntityLibrary> library)
    : region_(region), world_(std::move(library)) {
    world_.SetTerrain(region_.terrain);
    Node root(scenario, "");
    Reader reader{*this, {}, {}, {}, {}, {}};
    root.Number("version", 1, 1, 1);
    name_ = root.Text("name");
    root.Ignore("region");
    root.Ignore("note");
    duration_ = root.Number("duration_s", 0, 1e6, 0);
    reader.ReadClock(root);
    reader.ReadShapes(root);
    reader.ReadWeather(root);
    reader.ReadEvents(root);
    reader.ReadEntities(root);
    root.Close();
}

void ScenarioRun::Step() {
    for (Actor& actor : actors_)
        if (actor.mission) actor.mission->Update();
    for (Happening& h : happenings_)
        if (h.at >= 0 && world_.Time() >= h.at) {
            if (h.effect) world_.Begin(*h.effect);
            else world_.Explode(h.position, h.size, h.kind);
            h.at = h.every > 0 ? h.at + h.every : -1;
        }
    world_.Step();
    if (world_.StepCount() % kLightSteps != 1) return;
    const double sun = SunNow();
    for (const EntityId id : world_.Ids())
        lights_.Tend(world_, id, sun, std::any_of(actors_.begin(), actors_.end(), [&](const Actor& a) { return a.entity == id; }));
}

double ScenarioRun::SunNow() const {
    return held_sun_ ? *held_sun_ : SunHeight(region_.frame.ToGeodetic({}), Now(), region_.time_zone);
}

Clock ScenarioRun::Now() const {
    Clock out = start_;
    double seconds = out.hour * 3600 + world_.Time();
    while (seconds >= kDay) {
        seconds -= kDay;
        if (++out.day > DaysIn(out.year, out.month)) {
            out.day = 1;
            if (++out.month > 12) out.month = 1, ++out.year;
        }
    }
    out.hour = seconds / 3600;
    return out;
}

}  // namespace simcore
