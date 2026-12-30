#include "detour.h"
#include "simcore/mission.h"

#include <algorithm>
#include <cmath>
#include <deque>
#include <stdexcept>

namespace simcore {
namespace {

constexpr int kEvery = 2;  // görev her iki dünya adımında bir hesaplanır (60 Hz)

double Flat(const Vec3& v) { return std::hypot(v.x, v.y); }
double Turn(double deg) { return std::remainder(deg, 360.0); }
double CourseTo(const Vec3& from, const Vec3& to) { return RadToDeg(std::atan2(from.y - to.y, to.x - from.x)); }
Vec3 Along(double course) { return {std::cos(DegToRad(course)), -std::sin(DegToRad(course)), 0}; }
Vec3 Right(double course) { return {-std::sin(DegToRad(course)), -std::cos(DegToRad(course)), 0}; }

}  // namespace

struct Mission::Runner {
    Runner(World& world, EntityId id, Mover& mover) : world(world), id(id), mover(mover), began(world.Time()) {}
    virtual ~Runner() = default;
    virtual bool Run(double dt) = 0;  // bitince true

    const State& Self() const { return world.Get(id).GetState(); }
    double Elapsed() const { return world.Time() - began; }
    double SpeedOr(double wanted) const {
        const Reach& can = mover.Can();
        return wanted > 0 ? std::clamp(wanted, can.slowest, std::max(can.fastest, can.slowest)) : can.cruise;
    }
    double low = 0;  // m, araziden en az uzaklık; 0: türün güvenli yüksekliği
    // Önündeki arazinin üstünde kalacağı en düşük yükseklik.
    double Floor() const {
        const Reach& can = mover.Can();
        if (!can.flies) return -1e9;
        const State& s = Self();
        const ITerrain& ground = *world.Around(id).terrain;
        double top = -1e9;
        // Alçaktan geçmesi istenen, araziyi daha yakından izler.
        const double sooner = low > 0 ? 0.35 : 1;
        for (const double t : {0.0, 4.0, 8.0, 14.0, 22.0}) {
            const Vec3 at = s.position + s.velocity * (t * sooner);
            top = std::max(top, ground.Sample(at.x, at.y).height);
        }
        return top + (low > 0 ? low : can.clearance);
    }
    // Yerde gidenin yolunda bu kadar ilerideki nokta.
    virtual Vec3 Onward(double distance, const Wish& wish) const {
        return Self().position + Along(wish.course) * (wish.within > 0 ? std::min(distance, wish.within) : distance);
    }
    // Yerde giden, yolundaki kayaların çevresinden dolaşır: önü kapanınca veya kayaya takılınca kısa bir yol arar, bitirene kadar ona uyar.
    void PassSolids(Wish& wish) {
        const Reach& can = mover.Can();
        const Environment& around = world.Around(id);
        if (can.flies || !around.obstacles) return;
        const State& s = Self();
        const Vec3 from = s.position;
        const double speed = Flat(s.velocity), now = world.Time();
        // Değmeden geçtiği yarıçap, yol ararken istenen, geçit darsa vazgeçilen.
        const double unit = can.roads ? 1.0 : 0.4, wide = can.half_width + 0.1, tight = wide + 0.6 * unit, easy = tight + unit + 0.15 * can.tail;
        const double look = can.roads ? std::clamp(3 * speed, 15.0, 60.0) + can.tail : 6.0;
        const auto shut = [&](Vec3 at, double radius) {
            at.z = around.terrain->Sample(at.x, at.y).height + (can.roads ? 0.3 : 0.45);  // üstünden geçilen taş
            return around.obstacles->Overlaps(at, radius, 1.2);
        };
        // Bu parçada kayaya kadar kaç metre var; boşsa parçanın boyundan büyük.
        const auto room = [&](const Vec3& a, const Vec3& b, double radius) {
            const double length = Flat(b - a);
            for (double d = wide; d < length + wide; d += wide)
                if (shut(a + (b - a) * (std::min(d, length) / std::max(length, 0.01)), radius)) return std::min(d, length);
            return length + 1;
        };
        const auto free = [&](const Vec3& a, const Vec3& b, double radius) { return room(a, b, radius) > Flat(b - a); };

        if (Flat(from - moved_from) > unit || wish.speed < 1) moved = now, moved_from = from;
        const bool stuck = can.roads && now - moved > 4 && shut(from, can.nose + can.tail + 2);
        if (stuck) {
            traps.push_back(from + Along(s.HeadingDeg()) * (!detour.empty() && detour.front().back ? -can.tail - 2 : can.nose + 1));
            if (traps.size() > 12) traps.erase(traps.begin());
            moved = now;
        }
        // Geçilen adımlar düşer.
        bool strayed = false;
        while (!detour.empty()) {
            const Vec3 leg = detour.front().at - detour_from;
            if (Flat(detour.front().at - from) > 0.7 * unit && Dot(from - detour.front().at, leg) < 0) break;
            strayed = Flat(detour.front().at - from) > 2 * unit;
            detour_from = detour.front().at;
            detour.erase(detour.begin());
        }
        const Vec3 way = Along(wish.course);
        if (!detour.empty() && !detour.front().back && std::abs(Turn(wish.course - s.HeadingDeg())) < 40 && free(from, from + way * look, easy)) detour.clear();  // yolu açıldı
        const bool lost = stuck || (!detour.empty() && now >= next_search && (strayed || Flat(detour.front().at - from) > 3 * unit));
        if (detour.empty() || lost) {
            const double ahead = room(from, from + way * look, wide);
            if (ahead > look && !stuck) {
                detour.clear();
                barred = -1;
                return;
            }
            if (now >= next_search || stuck) {
                double far = std::min(ahead, look) + 5 * unit;  // yolunun yeniden açıldığı yer
                while (far < 46 * unit && !free(Onward(far, wish), Onward(far + 10 * unit, wish), easy)) far += 2 * unit;
                detour = FindDetour(from, s.HeadingDeg(), Onward(far + 12 * unit, wish), {unit, can.turn, can.nose, can.tail, speed}, [&](const Vec3& at) {
                    if (shut(at, tight)) return shut(at, wide) ? 3 : 2;
                    return shut(at, easy) || std::any_of(traps.begin(), traps.end(), [&](const Vec3& p) { return Flat(p - at) < 2.5 * unit; }) ? 1 : 0;
                });
                detour_from = from;
                next_search = now + (detour.empty() ? 2 : 0.5);
                if (!detour.empty()) barred = -1;
                else if (barred < 0) barred = now;
            }
            if (detour.empty()) {  // geçit yok: yavaşça yaklaşır
                wish.speed = std::min(wish.speed, 2.0);
                return;
            }
        }
        // Aynı yönde giden adımların biraz ilerisini kovalar; geri manevradan önce yavaşlar.
        const bool back = detour.front().back;
        const double reach = std::max(2.5 * unit, can.roads ? 0.8 * speed : 0.0);
        std::size_t aim = 0;
        while (aim + 1 < detour.size() && detour[aim + 1].back == back && Flat(detour[aim].at - from) < reach) ++aim;
        const Vec3 to = detour[aim].at;
        wish.course = CourseTo(from, to);
        wish.within = std::max(Flat(to - from), can.roads ? 2.0 : 0.5);
        wish.reverse = back;
        if (!can.roads) return;
        // Hız, önündeki kıvrıma göre; paletli aracın dönüş hızı düşüktür.
        double limit = back ? 2.0 : 7.0, left = Flat(detour.front().at - from);
        for (std::size_t i = 0; i + 1 < detour.size() && left < 30; ++i) {
            double slow = 0.8;  // yön değiştirirken
            if (detour[i + 1].back == back) {
                const std::size_t j = std::min(i + 3, detour.size() - 1);
                const Vec3 a = detour[i + 1].at - detour[i].at, b = detour[j].at - detour[j - 1].at;
                const double bend = DegToRad(std::abs(Turn(CourseTo({}, b) - CourseTo({}, a)))) / std::max(Flat(detour[j].at - detour[i].at), 0.5);
                slow = std::max(std::min(std::sqrt(2 / std::max(bend, 0.01)), can.turn_rate / std::max(bend, 0.01)), 1.0);
            }
            limit = std::min(limit, std::sqrt(slow * slow + 2 * left));
            if (detour[i + 1].back != back) break;
            left += Flat(detour[i + 1].at - detour[i].at);
        }
        wish.speed = std::min(wish.speed, limit);
    }
    void Go(double course, double speed, double altitude, double within = 0, double load = 0, double dt = 0) {
        Wish wish;
        wish.course = course;
        wish.speed = speed;
        wish.altitude = std::max(altitude, Floor());
        wish.within = within;
        PassSolids(wish);
        wish.load = load;
        mover.Move(wish, dt);
    }

    World& world;
    EntityId id;
    Mover& mover;
    double began;
    std::vector<DetourStep> detour;  // kayaların çevresinden geçen yolun kalanı
    Vec3 detour_from;                // ilk adıma nereden gidiliyor
    std::vector<Vec3> traps;         // takıldığı yerler
    double next_search = 0;          // s; yol bundan önce yeniden aranmaz
    double barred = -1;              // s; geçit bulunamadığı an
    double moved = 0;                // s; son ilerlediği an
    Vec3 moved_from;
};

namespace {

// Kırık çizgi boyunca, biraz ilerideki bir noktayı kovalar. Dönüşü geniş olan uçak köşeden önce döner.
class PathRunner {
public:
    PathRunner(std::vector<PathPoint> points, bool loop) : points_(std::move(points)), loop_(loop) {
        if (loop_ && points_.size() > 1) points_.push_back(points_.front());
    }

    struct Step {
        Vec3 aim;
        double speed = 0, altitude = 0;
        double limit = 1e9;  // m/s, köşe ve bitiş için
        bool finished = false;
    };

    Step Follow(const State& s, const Reach& can, double speed, double look) {
        if (!started_) {  // ilk parça bulunduğu yerden başlar
            started_ = true;
            points_.insert(points_.begin(), {s.position, points_.front().speed});
            if (Flat(points_[1].position - points_[0].position) < 1 && points_.size() > 2) points_.erase(points_.begin());
        }
        Step out;
        double left = 0, along = 0;
        for (std::size_t passed = 0;; ++passed) {
            const Vec3 a = points_[at_].position, b = points_[at_ + 1].position;
            const double length = std::max(Flat(b - a), 0.01);
            const Vec3 way{(b.x - a.x) / length, (b.y - a.y) / length, 0};
            along = Dot({s.position.x - a.x, s.position.y - a.y, 0}, way);
            left = length - along;
            const double early = Early(can, Flat(s.velocity));
            // Noktayı ıskalayan geri dönüp aramaz: hizasını geçince sıradakine gider.
            // Keskin köşede kovalanan nokta sonraki parçadadır; ona varan, köşenin hizasını geçmese de köşeyi dönmüştür.
            const bool turned = can.stops && left < look && Flat(Ahead(std::clamp(along, 0.0, length) + look) - s.position) < 0.6 * look;
            const bool near_end = turned || left < early + 0.3 * look;
            // Hızına göre kısa kalan döngüde her parçanın sonu yakın sayılır: bir turdan çok ilerlenmez.
            if (!near_end || passed >= points_.size()) break;
            if (!Advance()) {
                out.finished = true;
                break;
            }
        }
        const PathPoint& to = points_[at_ + 1];
        const Vec3 a = points_[at_].position;
        const double length = std::max(Flat(to.position - a), 0.01);
        out.speed = to.speed > 0 ? to.speed : speed;
        out.altitude = a.z + (to.position.z - a.z) * std::clamp((along + 3 * look) / length, 0.0, 1.0);
        along_ = std::clamp(along, 0.0, length);
        out.aim = Ahead(along_ + look);
        if (can.stops) out.limit = Limit(can, left, speed);
        return out;
    }
    std::size_t At() const { return at_; }
    Vec3 Onward(double distance) const { return Ahead(along_ + distance); }  // son izlenen yerden bu kadar ileride
    bool Loops() const { return loop_; }

private:
    std::size_t Next(std::size_t i) const { return i + 2 < points_.size() ? i + 1 : loop_ ? (lead_in_ ? 1 : 0) : i; }
    bool Advance() {
        const std::size_t next = Next(at_);
        if (next == at_) return false;
        at_ = next;
        return true;
    }
    double Corner(std::size_t i) const {  // i parçasının sonundaki dönüş, °
        const std::size_t n = Next(i);
        if (n == i) return 0;
        return std::abs(Turn(CourseTo(points_[n].position, points_[n + 1].position) - CourseTo(points_[i].position, points_[i + 1].position)));
    }
    double Early(const Reach& can, double speed) const {
        const double radius = can.TurnRadius(speed);
        if (radius <= 0) return 0;
        const double length = Flat(points_[at_ + 1].position - points_[at_].position);
        return std::min(radius * std::tan(DegToRad(std::min(Corner(at_), 130.0)) / 2), 0.45 * length);
    }
    Vec3 Ahead(double distance) const {
        std::size_t i = at_;
        for (int guard = 0; guard < 64; ++guard) {
            const Vec3 a = points_[i].position, b = points_[i + 1].position;
            const double length = std::max(Flat(b - a), 0.01);
            const std::size_t next = Next(i);
            if (distance <= length || next == i) return a + (b - a) * (distance / length);
            distance -= length;
            i = next;
        }
        return points_[i].position;
    }
    // Önündeki köşelerden ve son noktadan geçebileceği hız.
    double Limit(const Reach& can, double left, double speed) const {
        const double brake = can.roads ? 1.6 : 1.0, grip = can.roads ? 2.2 : 1.5;
        double limit = 1e9, distance = left;
        std::size_t i = at_;
        while (distance < speed * speed / (2 * brake) + 20) {
            const std::size_t next = Next(i);
            if (next == i) return std::min(limit, std::sqrt(2 * brake * std::max(distance - 0.5, 0.0)) + 0.4);
            const double corner = DegToRad(std::min(Corner(i), 150.0));
            const double l1 = Flat(points_[i + 1].position - points_[i].position), l2 = Flat(points_[next + 1].position - points_[next].position);
            const double cut = std::clamp(0.5 * std::min(l1, l2), 4.0, 60.0);
            const double slow = std::max(std::sqrt(grip * cut / std::max(std::tan(corner / 2), 1e-3)), 1.0);
            limit = std::min(limit, std::sqrt(slow * slow + 2 * brake * std::max(distance - cut, 0.0)));
            distance += l2;
            i = next;
            if (distance > 1500) break;
        }
        return limit;
    }

    std::vector<PathPoint> points_;
    bool loop_, started_ = false, lead_in_ = true;
    std::size_t at_ = 0;
    double along_ = 0;  // m, etkin parçada
};

struct RouteRunner : Mission::Runner {
    RouteRunner(World& w, EntityId i, Mover& m, std::vector<PathPoint> points, bool loop, double speed, double seconds = 0)
        : Runner(w, i, m), path(std::move(points), loop), speed(SpeedOr(speed)), seconds(seconds) {}
    bool Run(double dt) override {
        const State& s = Self();
        const Reach& can = mover.Can();
        const double look = std::max(can.look * Flat(s.velocity), can.flies ? 8.0 : can.roads ? 5.0 : 1.2);
        const PathRunner::Step step = path.Follow(s, can, speed, look);
        if (step.finished || (seconds > 0 && Elapsed() > seconds)) return true;
        if (barred >= 0 && !path.Loops() && world.Time() - barred > 5 && Flat(path.Onward(1e6) - s.position) < 12) return true;  // son nokta kayanın içinde: en yakınına varmıştır
        Go(CourseTo(s.position, step.aim), std::min(SpeedOr(step.speed) * Patience(), step.limit), step.altitude, Flat(step.aim - s.position), 0, dt);
        return false;
    }
    Vec3 Onward(double distance, const Wish&) const override { return path.Onward(distance); }
    // Kol uzayınca yavaşlar, geride kalan yetişir. Çok geride kalan beklenmez.
    double Patience() const {
        double share = 1;
        for (const ColumnMate& m : column) {
            if (!world.Has(m.id)) continue;
            const double space = column.front().back, late = Flat(world.Get(m.id).GetState().position - Self().position) - m.back - 0.4 * space;
            if (late > 0 && late < 6 * space) share = std::min(share, std::max(1 - 0.5 * late / space, 0.4));
        }
        return share;
    }
    PathRunner path;
    double speed, seconds;
    std::vector<ColumnMate> column;
};

struct HoldRunner : Mission::Runner {
    HoldRunner(World& w, EntityId i, Mover& m, const HoldTask& task) : Runner(w, i, m), task(task) {
        point = task.point.value_or(Self().position);
        course = Self().HeadingDeg();
        const double least = 1.25 * m.Can().TurnRadius(SpeedOr(task.speed));
        radius = least > 0 ? std::max(task.radius, least) : task.radius;
    }
    bool Run(double dt) override {
        const State& s = Self();
        const Reach& can = mover.Can();
        const double distance = Flat(point - s.position);
        if (task.seconds > 0 && arrived >= 0 && world.Time() - arrived > task.seconds) return true;
        if (radius > 0) {
            if (arrived < 0 && distance < 1.3 * radius) arrived = world.Time();
            // Daireye teğet gider; uzaklaştıkça içeri, yaklaştıkça dışarı kırar. Saat yönünde.
            const double inward = std::clamp((distance - radius) / (0.5 * radius), -1.0, 1.0) * 75;
            const double ahead = RadToDeg(std::max(can.look * Flat(s.velocity), 4.0) / std::max(radius, 1.0)) * 0.5;
            Go(CourseTo(s.position, point) - 90 + inward + ahead, SpeedOr(task.speed), point.z, 0.4 * radius, 0, dt);
            return false;
        }
        const double close = can.flies ? 60 : can.roads ? 4 : 1;
        if (!there && distance > close) {
            const double stop = std::sqrt(2 * 1.2 * std::max(distance - 0.5 * close, 0.0)) + 0.5;
            Go(CourseTo(s.position, point), std::min(SpeedOr(task.speed), stop), point.z, distance, 0, dt);
            return false;
        }
        there = true;
        if (arrived < 0) arrived = world.Time();
        mover.Hold({point.x, point.y, can.flies ? std::max(point.z, Floor()) : point.z}, course, dt);
        return false;
    }
    HoldTask task;
    Vec3 point;
    double course = 0, radius = 0, arrived = -1;
    bool there = false;
};

// Öndekinin yere bıraktığı iz: arkadakiler köşeyi kesmeden aynı yoldan geçer.
class Trail {
public:
    Trail(const Vec3& from, const Vec3& to) {
        Push(from);
        if (Flat(to - from) > 0.5) Push(to);
    }
    void Extend(const State& lead) {
        const Vec3 at = lead.position;
        // Geri manevra yapan önder izini de geri sarar.
        if (Dot(lead.velocity, Along(lead.HeadingDeg())) < -0.1)
            while (marks_.size() > 2 && Dot(at - marks_.back().at, marks_.back().at - marks_[marks_.size() - 2].at) < 0) marks_.pop_back();
        end_ = at;
        if (Flat(at - marks_.back().at) >= kStep) Push(at);
    }
    double Length() const { return marks_.back().along + Flat(end_ - marks_.back().at); }

    struct Spot {
        double along = 0;  // m, izin başından
        double off = 1e9;  // m, ize uzaklık
    };
    // Bu noktanın izdeki yeri. İz kendini kesebilir: en son bulunduğu yerin çevresinde aranır.
    Spot Find(const Vec3& at, double last) const {
        Spot best;
        for (std::size_t i = last < 0 ? 0 : Index(last - 10); i < marks_.size(); ++i) {
            if (last >= 0 && marks_[i].along > last + 40) break;
            const Vec3 a = marks_[i].at, b = i + 1 < marks_.size() ? marks_[i + 1].at : end_;
            const double length = Flat(b - a), t = length < 0.01 ? 0 : std::clamp(Dot({at.x - a.x, at.y - a.y, 0}, {b.x - a.x, b.y - a.y, 0}) / (length * length), 0.0, 1.0);
            const double off = Flat(at - (a + (b - a) * t));
            if (off < best.off) best = {marks_[i].along + t * length, off};
        }
        return best;
    }
    Vec3 At(double along) const {
        const std::size_t i = Index(along);
        const Vec3 a = marks_[i].at, b = i + 1 < marks_.size() ? marks_[i + 1].at : end_;
        const double length = Flat(b - a);
        return length < 0.01 ? a : a + (b - a) * std::clamp((along - marks_[i].along) / length, 0.0, 1.0);
    }
    double Course(double along) const { return CourseTo(At(along - 1.5), At(along + 1.5)); }
    void Forget(double before) {  // geçilen yer bir daha gerekmez
        while (marks_.size() > 2 && marks_[1].along < before) marks_.pop_front();
    }

private:
    static constexpr double kStep = 1;  // m
    struct Mark {
        Vec3 at;
        double along = 0;
    };
    void Push(const Vec3& at) {
        marks_.push_back({at, marks_.empty() ? 0 : marks_.back().along + Flat(at - marks_.back().at)});
        end_ = at;
    }
    std::size_t Index(double along) const {
        const auto next = std::upper_bound(marks_.begin(), marks_.end(), along, [](double v, const Mark& m) { return v < m.along; });
        return next == marks_.begin() ? 0 : static_cast<std::size_t>(next - marks_.begin()) - 1;
    }
    std::deque<Mark> marks_;
    Vec3 end_;  // önderin şimdiki yeri
};

struct FormationRunner : Mission::Runner {
    FormationRunner(World& w, EntityId i, Mover& m, const FormationTask& task) : Runner(w, i, m), task(task) {
        const Reach lead = Mover::For(w, task.leader)->Can();
        if (m.Can().flies || lead.flies || task.offset.x >= 0 || std::abs(task.offset.y) > 0.5) return;
        trail.emplace(Self().position, w.Get(task.leader).GetState().position);
        for (const ColumnMate& mate : task.column)
            if (mate.id != i && mate.id != task.leader && w.Has(mate.id)) others.push_back({mate, Mover::For(w, mate.id)->Can()});
        others.push_back({{task.leader, 0}, lead});
    }
    Vec3 Onward(double distance, const Wish& wish) const override { return trail ? trail->At(reached + distance) : Runner::Onward(distance, wish); }

    // Yerde arka arkaya: önderin izini sürer, önündekiyle arasını korur.
    bool Trace(const State& lead, double dt) {
        const State& s = Self();
        const Reach& can = mover.Can();
        const double now = Flat(s.velocity), pace = Flat(lead.velocity), top = can.fastest;
        trail->Extend(lead);
        reached = trail->Find(s.position, reached).along;
        trail->Forget(reached - 15);

        // Arayı yavaş kapatır: önderin küçük hız değişimi arkaya doğru büyümesin.
        const double brake = 1.5;  // m/s²
        const double behind = trail->Length() - reached + task.offset.x;
        double speed = std::min(std::max(pace + std::min(0.15 * behind, 2 + 0.3 * pace), std::min(0.3 * behind, can.cruise)), top);
        const double frame = can.roads ? 1.5 : 0.3;  // m, aksın önüne ve arkasına taşan gövde
        for (Other& o : others) {
            if (!world.Has(o.mate.id)) continue;
            const State& them = world.Get(o.mate.id).GetState();
            const Trail::Spot spot = trail->Find(them.position, o.place);
            if (spot.off > 60) {  // kolda değil; dönerse izde yeniden aranır
                o.place = -1;
                continue;
            }
            o.place = spot.along;
            const double gap = spot.along - reached;
            if (gap <= 0 || spot.off > can.half_width + o.can.half_width + 1.5) continue;
            const double theirs = Flat(them.velocity), least = o.can.tail + can.nose + 2 * frame + (can.roads ? 3 : 0.4);
            // Yerini önderden bilir; önündeki geride kalınca ona uyar.
            const double wanted = std::max(0.75 * std::abs(-task.offset.x - o.mate.back), least);
            speed = std::min({speed, theirs + 0.3 * (gap - wanted), std::sqrt(theirs * theirs + 2 * brake * std::max(gap - least, 0.0))});
            if (gap < least) speed = std::min(speed, 0.5 * theirs);
        }
        // Viraja öndekiyle aynı anda değil, kendisi varınca yavaşlar.
        if (can.roads)
            for (double d = 0; d < now * now / (2 * brake) + 12; d += 1.5) {
                const double bend = DegToRad(std::abs(Turn(trail->Course(reached + d + 3) - trail->Course(reached + d)))) / 3;
                if (bend < 0.004 || reached + d + 4.5 > trail->Length()) continue;
                const double slow = std::max(std::min(std::sqrt(2.2 / bend), can.turn_rate / bend), 2.5);  // paletli, bundan yavaşken dönemez
                speed = std::min(speed, std::sqrt(slow * slow + 2 * brake * d));
            }

        halted = halted ? speed < 0.8 : speed < 0.3;
        if (halted) {
            mover.Hold(s.position, s.HeadingDeg(), dt);
            return false;
        }
        const double look = std::max(can.look * now, can.roads ? 5.0 : 1.2);
        const Vec3 aim = trail->At(reached + look);
        Go(Flat(aim - s.position) > 0.5 ? CourseTo(s.position, aim) : s.HeadingDeg(), std::max(speed, 0.5), 0, Flat(aim - s.position), 0, dt);
        return false;
    }

    bool Run(double dt) override {
        if (!world.Has(task.leader) || (task.seconds > 0 && Elapsed() > task.seconds)) return true;
        if (trail) return Trace(world.Get(task.leader).GetState(), dt);
        const State& s = Self();
        const State& lead = world.Get(task.leader).GetState();
        const Reach& can = mover.Can();
        const double pace = Flat(lead.velocity);
        const double course = pace > 1 ? RadToDeg(std::atan2(-lead.velocity.y, lead.velocity.x)) : lead.HeadingDeg();
        // Öndekinin dönüş hızı: dıştaki hızlanır, içteki yavaşlar.
        if (seen) spin += (Turn(course - last) / dt - spin) * std::min(1.0, dt / 0.8);
        last = course;
        seen = true;
        const Vec3 place = lead.position + Along(course) * task.offset.x + Right(course) * task.offset.y;
        const Vec3 gap{place.x - s.position.x, place.y - s.position.y, 0};
        const double ahead = Dot(gap, Along(course)), side = Dot(gap, Right(course));
        const double own = pace - DegToRad(spin) * task.offset.y;
        // Önder dönünce üyelerin yolu kesişir: yerini bulana kadar sağdakiler, yana uzaklıklarıyla orantılı yukarıdan geçer.
        const double astray = std::clamp(Flat(gap) / std::max(0.5 * Flat(task.offset), 1.0) - 0.3, 0.0, 1.0);
        const double step = can.flies ? 0.45 * std::max(task.offset.y, 0.0) * astray : 0;
        const double altitude = lead.position.z + task.offset.z + step;
        if (can.stops && pace < 0.5 && Flat(gap) < (can.flies ? 8 : can.roads ? 5 : 1.5)) {
            mover.Hold({place.x, place.y, altitude}, lead.HeadingDeg(), dt);
            return false;
        }
        const double top = std::max(can.fastest, can.slowest);
        const double close = can.flies && !can.stops ? 0.12 : 0.35;  // 1/s; ağır tepkili uçak yavaş kapatır
        if (can.flies && !can.stops) {
            const double distance = Flat(gap), now = Flat(s.velocity) > 1 ? RadToDeg(std::atan2(-s.velocity.y, s.velocity.x)) : s.HeadingDeg();
            double toward = course + RadToDeg(std::atan(side / std::max(4.5 * pace, 1.0))) + 1.5 * spin;
            double speed = own + close * ahead;
            const bool far_away = distance > 8 * pace;
            if (far_away) {  // yerin şimdi olduğu değil, varacağı noktaya gider
                toward = CourseTo(s.position, place + lead.velocity * std::min(distance / top, 40.0));
                speed = top;
            }
            // Yönü ne kadar yanlışsa o kadar sert döner. Hızlıyken dönüş genişler: yönünü bulmadan hızlanmaz.
            const double wrong = std::abs(Turn(toward - now));
            if (wrong > 40) speed = std::min(speed, std::max(can.cruise, 0.9 * pace));
            Go(toward, std::clamp(speed, can.slowest, top), altitude, 0, std::clamp(1.2 + wrong / 12, 1.2, std::max(can.load, 1.2)), dt);
            return false;
        }
        // Yere değen ve asılı kalabilen, yerinin biraz önündeki noktayı kovalar.
        const double look = std::max(can.look * std::max(pace, Flat(s.velocity)), can.roads ? 6.0 : 2.0);
        const Vec3 aim = place + Along(course) * look;
        if (can.flies && pace > 12 && Flat(gap) < 6 * pace) {
            const double toward = course + RadToDeg(std::atan(side / (4 * pace))) + spin;
            Go(toward, std::clamp(own + 0.15 * ahead, 5.0, top), altitude, 0, 0, dt);
            return false;
        }
        const bool behind = ahead > -look;
        Go(behind ? CourseTo(s.position, aim) : course, std::clamp(own + close * ahead, 0.0, top), altitude, std::max(Flat(aim - s.position), 1.0), 0, dt);
        return false;
    }
    struct Other {
        ColumnMate mate;
        Reach can;
        double place = -1;  // m, izdeki yeri
    };
    FormationTask task;
    double last = 0, spin = 0;
    bool seen = false;
    std::optional<Trail> trail;  // yalnızca yerde arka arkaya giderken
    std::vector<Other> others;
    double reached = -1;  // m, izdeki yeri
    bool halted = false;
};

struct EvadeRunner : Mission::Runner {
    EvadeRunner(World& w, EntityId i, Mover& m, const EvadeTask& task) : Runner(w, i, m), task(task) {
        const State& s = Self();
        base = Flat(s.velocity) > 1 ? RadToDeg(std::atan2(-s.velocity.y, s.velocity.x)) : s.HeadingDeg();
        altitude = s.position.z;
        if (task.from != 0 && w.Has(task.from)) {
            const double away = CourseTo(w.Get(task.from).GetState().position, s.position);
            // Sert dönüş kaynağı yana alır, öbürleri arkaya.
            const double side = Turn(base - away) >= 0 ? 1 : -1;
            goal = task.kind == EvadeTask::Kind::Break || task.kind == EvadeTask::Kind::Dive ? away + 60 * side : away;
        } else {
            goal = task.kind == EvadeTask::Kind::Weave || task.kind == EvadeTask::Kind::Extend ? base : base + 120;
        }
    }
    bool Run(double dt) override {
        if (Elapsed() > task.seconds) return true;
        const Reach& can = mover.Can();
        const double speed = std::max(can.fastest, can.slowest);
        double course = goal, height = altitude, load = can.load;
        if (task.decoys && Elapsed() >= next_decoy) {
            next_decoy += kDecoyEvery;
            for (const char* name : {"flare", "chaff"}) world.Get(id).Send({name, 1, ""});  // taşımayan araç reddeder
        }
        switch (task.kind) {
            case EvadeTask::Kind::Break: break;
            case EvadeTask::Kind::Weave: {
                const double period = can.flies && !can.stops ? 14 : 6;
                course = goal + (std::fmod(Elapsed(), period) < period / 2 ? 35 : -35);
                break;
            }
            case EvadeTask::Kind::Dive: height = -1e9; break;  // arazi payı alt sınırdır
            case EvadeTask::Kind::Extend: load = 0; break;
        }
        Go(course, speed, height, 12, load, dt);
        return false;
    }
    EvadeTask task;
    double base = 0, goal = 0, altitude = 0, next_decoy = 0;
    static constexpr double kDecoyEvery = 3;  // s
};

struct TakeoffRunner : Mission::Runner {
    TakeoffRunner(World& w, EntityId i, Mover& m, const TakeoffTask& task) : Runner(w, i, m), task(task) {
        started_high = m.Can().flies && !Self().on_ground;
    }
    bool Run(double dt) override {
        if (started_high) return true;  // zaten havada
        auto* wing = dynamic_cast<WingMover*>(&mover);
        if (!wing) return mover.TakeOff(task.height, dt);
        if (!task.runway) task.runway = Runway{Self().position, Self().HeadingDeg(), 1500, 60};
        return wing->TakeOffFrom(*task.runway, task.height, dt);
    }
    TakeoffTask task;
    bool started_high = false;
};

struct LandRunner : Mission::Runner {
    LandRunner(World& w, EntityId i, Mover& m, const LandTask& task) : Runner(w, i, m), task(task) {
        const State& s = Self();
        if (auto* wing = dynamic_cast<WingMover*>(&m)) {
            if (!task.runway) throw std::runtime_error("sabit kanatlı uçağın inişi için pist gerekli");
            const Runway& r = *task.runway;
            const double speed = 1.3 * m.Can().slowest, radius = 1.3 * m.Can().TurnRadius(speed), length = wing->FinalLength();
            const double height = r.threshold.z + length * std::tan(DegToRad(3));
            const auto at = [&](double back, double side) {
                Vec3 p = r.threshold - Along(r.heading) * back + Right(r.heading) * side;
                p.z = height;
                return PathPoint{p, speed};
            };
            // Pistin gerisinden gelmiyorsa önce yandan geriye gider, sonra doğrultuya girer.
            const Vec3 d = s.position - r.threshold;
            const double back = -Dot(d, Along(r.heading)), side = Dot(d, Right(r.heading));
            std::vector<PathPoint> points;
            const double hand = side >= 0 ? 1 : -1;
            if (back < length + 2 * radius) {
                points.push_back(at(std::max(back, 0.3 * length), hand * std::max(2.2 * radius, std::abs(side))));
                points.push_back(at(length + 2.5 * radius, hand * 2.2 * radius));
            }
            points.push_back(at(length + 2.5 * radius, 0));
            points.push_back(at(0.8 * length, 0));
            approach = std::make_unique<RouteRunner>(w, i, m, std::move(points), false, speed);
        } else if (task.point && m.Can().flies) {
            HoldTask hold;
            hold.point = *task.point;
            hold.point->z = std::max(s.position.z, task.point->z + m.Can().clearance);
            hold.seconds = 4;
            approach = std::make_unique<HoldRunner>(w, i, m, hold);
        }
    }
    bool Run(double dt) override {
        if (approach) {
            if (!approach->Run(dt)) return false;
            approach.reset();
        }
        if (auto* wing = dynamic_cast<WingMover*>(&mover)) return wing->LandOn(*task.runway, dt);
        return mover.Land(dt);
    }
    LandTask task;
    std::unique_ptr<Runner> approach;
};

struct WaitRunner : Mission::Runner {
    WaitRunner(World& w, EntityId i, Mover& m, double seconds) : Runner(w, i, m), seconds(seconds) {
        // Yerdeki uçak ve park hâlindeki araç kumandasına dokunulmadan bekler.
        if (!m.Can().flies ? Flat(Self().velocity) > 0.3 : !Self().on_ground) hold = std::make_unique<HoldRunner>(w, i, m, HoldTask{});
    }
    bool Run(double dt) override {
        if (Elapsed() >= seconds) return true;
        if (hold) hold->Run(dt);
        return false;
    }
    double seconds;
    std::unique_ptr<Runner> hold;
};

template <class... F>
struct Overloaded : F... {
    using F::operator()...;
};
template <class... F>
Overloaded(F...) -> Overloaded<F...>;

}  // namespace

const char* NameOf(const Task& task) {
    static constexpr const char* kNames[] = {"rota", "bolge", "bekle", "kol", "kacin", "kalkis", "inis", "dur"};
    return kNames[task.index()];
}

Mission::Mission(World& world, EntityId id, std::vector<Task> tasks, std::vector<Reaction> reactions)
    : world_(&world), id_(id), tasks_(std::move(tasks)), reactions_(std::move(reactions)), watches_(reactions_.size()),
      mover_(Mover::For(world, id)), began_(world.Time()) {}
Mission::~Mission() = default;
Mission::Mission(Mission&&) noexcept = default;

std::unique_ptr<Mission::Runner> Mission::Begin(const Task& task) {
    World& w = *world_;
    Mover& m = *mover_;
    return std::visit(Overloaded{
        [&](const RouteTask& t) -> std::unique_ptr<Runner> {
            if (t.points.empty()) throw std::runtime_error("rotada nokta yok");
            auto route = std::make_unique<RouteRunner>(w, id_, m, t.points, t.loop, t.speed);
            route->low = t.clearance;
            route->column = t.column;
            return route;
        },
        [&](const AreaTask& t) -> std::unique_ptr<Runner> {
            const bool edge = t.pattern == AreaTask::Pattern::Edge;
            const Reach& can = m.Can();
            const double speed = t.speed > 0 ? t.speed : can.cruise;
            const double spacing = t.spacing > 0 ? t.spacing : can.flies ? std::max(2 * can.TurnRadius(speed), 60.0) : can.roads ? 25 : 8;
            std::vector<PathPoint> points;
            for (Vec3 p : edge ? t.area : SweepPath(t.area, spacing)) {
                p.z = t.altitude;
                points.push_back({p, 0});
            }
            if (points.empty()) throw std::runtime_error("bölgenin en az üç köşesi olmalı");
            auto route = std::make_unique<RouteRunner>(w, id_, m, std::move(points), edge || t.seconds > 0, t.speed, t.seconds);
            route->column = t.column;
            return route;
        },
        [&](const HoldTask& t) -> std::unique_ptr<Runner> { return std::make_unique<HoldRunner>(w, id_, m, t); },
        [&](const FormationTask& t) -> std::unique_ptr<Runner> {
            if (t.leader == id_ || !w.Has(t.leader)) throw std::runtime_error("kolun önündeki varlık sahnede değil");
            return std::make_unique<FormationRunner>(w, id_, m, t);
        },
        [&](const EvadeTask& t) -> std::unique_ptr<Runner> { return std::make_unique<EvadeRunner>(w, id_, m, t); },
        [&](const TakeoffTask& t) -> std::unique_ptr<Runner> { return std::make_unique<TakeoffRunner>(w, id_, m, t); },
        [&](const LandTask& t) -> std::unique_ptr<Runner> { return std::make_unique<LandRunner>(w, id_, m, t); },
        [&](const WaitTask& t) -> std::unique_ptr<Runner> { return std::make_unique<WaitRunner>(w, id_, m, t.seconds); },
    }, task);
}

void Mission::Watchful() {
    const double now = world_->Time();
    const Vec3 at = world_->Get(id_).GetState().position;
    for (std::size_t i = 0; i < reactions_.size(); ++i) {
        const Reaction& r = reactions_[i];
        if (watches_[i].spent || now < watches_[i].ready) continue;
        const bool close = r.close_to != 0 && world_->Has(r.close_to) && Norm(world_->Get(r.close_to).GetState().position - at) < r.within;
        const bool late = r.after && now - began_ >= *r.after;
        const bool in = r.inside.size() > 2 && SignedDistance(r.inside, at) > 0;
        if (!close && !late && !in) continue;
        watches_[i].spent = r.once || late;
        reaction_ = i;
        interrupt_ = Begin(r.task);
        return;
    }
}

// İşi biten varlık olduğu yerde bekler; duramayan uçak daire çizer.
void Mission::Idle(double dt) {
    const State& s = world_->Get(id_).GetState();
    if (!idle_) {
        if (mover_->Can().flies && s.on_ground) return;
        idle_ = std::make_unique<HoldRunner>(*world_, id_, *mover_, HoldTask{});
    }
    idle_->Run(dt);
}

void Mission::Update() {
    if (ticks_++ % kEvery != 0 || !world_->Has(id_)) return;
    const double dt = kEvery * World::kStep;
    try {
        if (!interrupt_ && !reactions_.empty()) Watchful();
        if (interrupt_) {
            if (!interrupt_->Run(dt)) return;
            interrupt_.reset();
            watches_[reaction_].ready = world_->Time() + reactions_[reaction_].rest;
        }
        while (next_ < tasks_.size()) {
            if (!runner_) runner_ = Begin(tasks_[next_]);
            if (!runner_->Run(dt)) return;
            // Son görevi iniş olan yerde kalır: frende veya kolektifi indirilmiş bekler, yeniden havalanmaz.
            if (next_ + 1 == tasks_.size() && std::holds_alternative<LandTask>(tasks_[next_])) idle_ = std::move(runner_);
            runner_.reset();
            ++next_;
        }
    } catch (const std::exception& e) {  // yürütülemeyen görev simülasyonu durdurmaz
        problem_ = e.what();
        runner_.reset();
        interrupt_.reset();
        next_ = tasks_.size();
    }
    Idle(dt);
}

std::string Mission::Status() const {
    if (!problem_.empty()) return "sorun: " + problem_;
    if (interrupt_) return std::string("tepki: ") + NameOf(reactions_[reaction_].task);
    if (next_ >= tasks_.size()) return tasks_.empty() ? "görevsiz" : "bitti";
    return NameOf(tasks_[next_]);
}

Vec3 FormationOffset(Shape shape, int slot, double spacing) {
    if (slot <= 0) return {};
    const double rank = (slot + 1) / 2, side = slot % 2 == 1 ? 1 : -1;
    switch (shape) {
        case Shape::Column: return {-slot * spacing, 0, 0};
        case Shape::Line: return {0, side * rank * spacing, 0};
        case Shape::Wedge: return {-rank * spacing, side * rank * spacing, 0};
        case Shape::EchelonRight: return {-slot * spacing, slot * spacing, 0};
        case Shape::EchelonLeft: return {-slot * spacing, -slot * spacing, 0};
    }
    return {};
}

std::vector<Vec3> SweepPath(const std::vector<Vec3>& area, double spacing) {
    std::vector<Vec3> out;
    if (area.size() < 3 || spacing <= 0) return out;
    // En uzun kenar şeritlerin yönüdür.
    Vec3 way{1, 0, 0};
    double longest = 0;
    for (std::size_t i = 0; i < area.size(); ++i) {
        const Vec3 e = area[(i + 1) % area.size()] - area[i];
        if (Flat(e) > longest) {
            longest = Flat(e);
            way = {e.x / longest, e.y / longest, 0};
        }
    }
    const Vec3 across{-way.y, way.x, 0};
    double low = 1e18, high = -1e18;
    for (const Vec3& p : area) {
        low = std::min(low, Dot(p, across));
        high = std::max(high, Dot(p, across));
    }
    const int lanes = std::max(1, static_cast<int>(std::ceil((high - low) / spacing)));
    const double width = (high - low) / lanes;
    for (int i = 0; i < lanes; ++i) {
        const double c = low + (i + 0.5) * width;
        double first = 1e18, last = -1e18;  // içbükey bölgede şerit dışarı taşabilir
        for (std::size_t k = 0; k < area.size(); ++k) {
            const Vec3 a = area[k], b = area[(k + 1) % area.size()];
            const double ca = Dot(a, across) - c, cb = Dot(b, across) - c;
            if ((ca < 0) == (cb < 0)) continue;
            const double t = ca / (ca - cb), along = Dot(a, way) + t * (Dot(b, way) - Dot(a, way));
            first = std::min(first, along);
            last = std::max(last, along);
        }
        if (first > last) continue;
        Vec3 p = way * first + across * c, q = way * last + across * c;
        if (i % 2 == 1) std::swap(p, q);
        out.push_back(p);
        out.push_back(q);
    }
    return out;
}

}  // namespace simcore
