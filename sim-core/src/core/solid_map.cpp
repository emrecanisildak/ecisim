#include "simcore/solid_map.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace simcore {
namespace {

constexpr float kEmpty = -std::numeric_limits<float>::infinity();

int CellOf(double v) { return static_cast<int>(std::floor(v / SolidMap::kCell)); }
int Floor(int a, int b) { return a >= 0 ? a / b : -((b - 1 - a) / b); }

}  // namespace

void SolidMap::Add(const Shape& shape, const Vec3& at, const Mat3& axes) {
    if (shape.rows < 2 || shape.columns < 2 || shape.top.size() != shape.rows * shape.columns) return;
    const auto top = [&](std::size_t i, std::size_t j) { return double(shape.top[i * shape.columns + j]); };
    // Hücre atlanmasın diye her kare, dünyada yarım hücreden sık örneklenir.
    const double reach_x = shape.step_x * Norm(axes * Vec3{1, 0, 0}), reach_y = shape.step_y * Norm(axes * Vec3{0, 1, 0});
    const int nx = std::max(1, static_cast<int>(std::ceil(reach_x / (0.5 * kCell)))), ny = std::max(1, static_cast<int>(std::ceil(reach_y / (0.5 * kCell))));
    Tile* tile = nullptr;
    std::uint64_t last = 0;
    for (std::size_t i = 0; i + 1 < shape.rows; ++i)
        for (std::size_t j = 0; j + 1 < shape.columns; ++j) {
            const double a = top(i, j), b = top(i + 1, j), c = top(i, j + 1), d = top(i + 1, j + 1);
            if (!std::isfinite(a + b + c + d)) continue;
            for (int u = 0; u <= nx; ++u)
                for (int v = 0; v <= ny; ++v) {
                    const double s = double(u) / nx, t = double(v) / ny;
                    const Vec3 local{shape.x0 + (i + s) * shape.step_x, shape.y0 + (j + t) * shape.step_y, (a * (1 - s) + b * s) * (1 - t) + (c * (1 - s) + d * s) * t};
                    const Vec3 p = at + axes * local;
                    const int x = CellOf(p.x), y = CellOf(p.y), tx = Floor(x, kSide), ty = Floor(y, kSide);
                    if (const std::uint64_t key = Key(tx, ty); !tile || key != last) {
                        tile = &tiles_[last = key];
                        if (tile->empty()) tile->assign(std::size_t(kSide) * kSide, kEmpty);
                    }
                    float& cell = (*tile)[std::size_t(x - tx * kSide) * kSide + std::size_t(y - ty * kSide)];
                    cell = std::max(cell, static_cast<float>(p.z));
                }
        }
}

void SolidMap::Merge(const SolidMap& other) {
    for (const auto& [key, theirs] : other.tiles_) {
        Tile& mine = tiles_[key];
        if (mine.empty()) mine = theirs;
        else std::transform(mine.begin(), mine.end(), theirs.begin(), mine.begin(), [](float a, float b) { return std::max(a, b); });
    }
}

template <class Visit>
void SolidMap::Under(const Vec3& centre, double radius, Visit visit) const {
    if (tiles_.empty()) return;
    const int x0 = CellOf(centre.x - radius), x1 = CellOf(centre.x + radius), y0 = CellOf(centre.y - radius), y1 = CellOf(centre.y + radius);
    for (int tx = Floor(x0, kSide); tx <= Floor(x1, kSide); ++tx)
        for (int ty = Floor(y0, kSide); ty <= Floor(y1, kSide); ++ty) {
            const auto found = tiles_.find(Key(tx, ty));
            if (found == tiles_.end()) continue;
            for (int x = std::max(x0, tx * kSide); x <= std::min(x1, tx * kSide + kSide - 1); ++x)
                for (int y = std::max(y0, ty * kSide); y <= std::min(y1, ty * kSide + kSide - 1); ++y) {
                    const float top = found->second[std::size_t(x - tx * kSide) * kSide + std::size_t(y - ty * kSide)];
                    if (top == kEmpty) continue;
                    const double dx = centre.x - std::clamp(centre.x, x * kCell, (x + 1) * kCell), dy = centre.y - std::clamp(centre.y, y * kCell, (y + 1) * kCell);
                    if (dx * dx + dy * dy < radius * radius && !visit(double(top))) return;
                }
        }
}

bool SolidMap::Overlaps(const Vec3& foot, double radius, double) const {
    bool hit = false;
    Under(foot, radius, [&](double top) {
        hit = top > foot.z;
        return !hit;
    });
    return hit;
}

double SolidMap::Support(const Vec3& foot, double radius, double reach) const {
    double best = -std::numeric_limits<double>::infinity();
    Under(foot, radius, [&](double top) {
        if (top <= foot.z + reach) best = std::max(best, top);
        return true;
    });
    return best;
}

}  // namespace simcore
