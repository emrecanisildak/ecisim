#include "detour.h"

#include <algorithm>
#include <cmath>
#include <queue>

namespace simcore {
namespace {

constexpr int kHalf = 60, kSide = 2 * kHalf + 1, kTurns = 24;
constexpr float kFar = 1e9f;
constexpr float kPrice[] = {1, 3, 8, 40};  // bir aralık yolun bedeli

using Open = std::pair<float, int>;
using Queue = std::priority_queue<Open, std::vector<Open>, std::greater<Open>>;

struct Grid {
    Vec3 middle;
    double unit;
    const std::function<int(const Vec3&)>& ask;
    std::vector<signed char> kinds = std::vector<signed char>(std::size_t(kSide) * kSide, -1);

    int Cell(const Vec3& p) const {  // pencerenin dışındaysa -1
        const int i = static_cast<int>(std::lround((p.x - middle.x) / unit)) + kHalf, j = static_cast<int>(std::lround((p.y - middle.y) / unit)) + kHalf;
        return i < 0 || j < 0 || i >= kSide || j >= kSide ? -1 : i * kSide + j;
    }
    Vec3 Place(int cell) const { return middle + Vec3{(cell / kSide - kHalf) * unit, (cell % kSide - kHalf) * unit, 0}; }
    int Kind(int cell) {
        if (cell < 0) return 0;
        if (kinds[cell] < 0) kinds[cell] = static_cast<signed char>(ask(Place(cell)));
        return kinds[cell];
    }
};

// Her hücreden hedefe kalan yolun bedeli (aralık cinsinden). Kapalı hücre çok pahalıdır: hedef kayanın içindeyse de alan kurulur.
std::vector<float> Remaining(Grid& grid, int goal, int start) {
    std::vector<float> left(std::size_t(kSide) * kSide, kFar);
    Queue open;
    left[goal] = 0;
    open.push({0.f, goal});
    float stop = kFar;
    while (!open.empty()) {
        const auto [cost, at] = open.top();
        open.pop();
        if (cost > left[at]) continue;
        if (cost > stop) break;
        if (at == start) stop = cost + 30;  // çevresi de bilinsin: araç geniş dönebilir
        const float here = kPrice[grid.Kind(at)];
        for (int di = -1; di <= 1; ++di)
            for (int dj = -1; dj <= 1; ++dj) {
                const int i = at / kSide + di, j = at % kSide + dj;
                if ((!di && !dj) || i < 0 || j < 0 || i >= kSide || j >= kSide) continue;
                const float next = cost + here * (di && dj ? 1.414f : 1.f);
                float& old = left[std::size_t(i) * kSide + j];
                if (next < old) open.push({old = next, i * kSide + j});
            }
    }
    return left;
}

std::vector<DetourStep> Walk(Grid& grid, const std::vector<float>& left, int start) {
    std::vector<DetourStep> path;
    for (int at = start; path.size() < 400;) {
        int best = at;
        float cost = kFar;
        for (int di = -1; di <= 1; ++di)
            for (int dj = -1; dj <= 1; ++dj) {
                const int i = at / kSide + di, j = at % kSide + dj, next = i * kSide + j;
                if ((!di && !dj) || i < 0 || j < 0 || i >= kSide || j >= kSide || left[next] >= left[at]) continue;
                if (grid.Kind(next) == 3 && path.size() > 2) continue;
                const float all = left[next] + (di && dj ? 1.414f : 1.f) * kPrice[grid.Kind(next)];
                if (all < cost) cost = all, best = next;
            }
        if (best == at) break;
        path.push_back({grid.Place(best)});
        at = best;
    }
    if (path.size() < 3) path.clear();
    return path;
}

}  // namespace

std::vector<DetourStep> FindDetour(const Vec3& from, double heading_deg, const Vec3& to, const DetourBody& body, const std::function<int(const Vec3&)>& kind) {
    Grid grid{from, body.unit, kind};
    const int goal = grid.Cell(to), start = grid.Cell(from);
    if (goal < 0 || goal == start) return {};
    const std::vector<float> left = Remaining(grid, goal, start);
    if (body.turn <= 0) return Walk(grid, left, start);

    struct Node {
        Vec3 at;
        double heading;  // °, pusula
        float cost;
        int came;
        bool back;
    };
    std::vector<Node> nodes{{from, heading_deg, 0, -1, false}};
    std::vector<float> seen(std::size_t(kSide) * kSide * kTurns * 2, kFar);
    const double step = 1.5 * body.unit;
    Queue open;
    open.push({left[start], 0});
    int best = 0;
    float best_left = left[start];
    for (int tries = 0; !open.empty() && tries < 40000 && best_left > 2.5f; ++tries) {
        const int at = open.top().second;
        open.pop();
        const Node node = nodes[at];
        for (const bool back : {false, true})
            for (const double bend : {0.0, -0.5, 0.5, -1.0, 1.0}) {
                // Sağa dönüşte (artı) ileri giden saat yönünde, geri giden ters yönde döner.
                const double turn = RadToDeg(step / body.turn) * bend * (back ? -1 : 1), heading = node.heading + turn, mid = DegToRad(node.heading + turn / 2);
                const Vec3 at_next = node.at + Vec3{std::cos(mid), -std::sin(mid), 0} * (back ? -step : step);
                const int cell = grid.Cell(at_next);
                if (cell < 0 || left[cell] >= kFar) continue;
                const Vec3 ahead{std::cos(DegToRad(heading)), -std::sin(DegToRad(heading)), 0};
                int worst = 0;
                for (const double along : {body.nose, 0.5 * body.nose, 0.0, -body.tail}) worst = std::max(worst, grid.Kind(grid.Cell(at_next + ahead * along)));
                // Kayaya değer durumda başlayan önce ondan ayrılır.
                if (worst == 3 && Norm(at_next - from) > 2.5 * body.unit) continue;
                const float cost = node.cost + 1.5f * std::min(kPrice[worst], 12.f) * (back ? 2.f : 1.f) + (at == 0 ? (back ? static_cast<float>(body.speed * body.speed) : 0.f) : back != node.back ? 6.f : 0.f) + static_cast<float>(0.8 * bend * bend);
                const int slice = static_cast<int>(std::lround(heading / (360.0 / kTurns))) % kTurns;
                float& old = seen[(std::size_t(cell) * kTurns + (slice + kTurns) % kTurns) * 2 + back];
                if (cost >= old - 0.01f) continue;
                old = cost;
                nodes.push_back({at_next, heading, cost, at, back});
                const int id = static_cast<int>(nodes.size()) - 1;
                if (worst < 3 && left[cell] < best_left) best = id, best_left = left[cell];
                open.push({cost + 1.1f * left[cell], id});
            }
    }
    std::vector<DetourStep> path;
    if (left[start] - best_left < 3) return path;
    for (int k = best; k > 0; k = nodes[k].came) path.push_back({nodes[k].at, nodes[k].back});
    std::reverse(path.begin(), path.end());
    return path;
}

}  // namespace simcore
