// 1-3 girdili tablo: girdiler arasında doğrusal ara değer, aralık dışında uç değer.
#pragma once

#include <algorithm>
#include <cstddef>
#include <functional>
#include <string>
#include <vector>

#include "simcore/json.h"

namespace simcore {

class Grid {
public:
    // Alan listesindeki `grid` türü; biçimini yükleyici denetlemiştir.
    explicit Grid(const Json& json)
        : inputs_(json.at("inputs").get<std::vector<std::string>>()),
          points_(json.at("points").get<std::vector<std::vector<double>>>()) {
        const std::function<void(const Json&)> flatten = [&](const Json& node) {
            if (node.is_number()) values_.push_back(node.get<double>());
            else for (const Json& child : node) flatten(child);
        };
        flatten(json.at("values"));
    }

    const std::vector<std::string>& Inputs() const { return inputs_; }
    const std::vector<std::vector<double>>& Points() const { return points_; }
    const std::vector<double>& Values() const { return values_; }  // ilk girdi en dışta

    template <class... Args>
    double At(Args... args) const {
        const double x[] = {static_cast<double>(args)...};
        return Blend(x, 0, 0);
    }

private:
    double Blend(const double* x, std::size_t axis, std::size_t offset) const {
        if (axis == points_.size()) return values_[offset];
        const std::vector<double>& p = points_[axis];
        const double value = std::clamp(x[axis], p.front(), p.back());
        const std::size_t upper = std::clamp<std::size_t>(std::upper_bound(p.begin(), p.end(), value) - p.begin(), 1, p.size() - 1);
        const double t = (value - p[upper - 1]) / (p[upper] - p[upper - 1]);
        const std::size_t base = offset * p.size();
        const double low = Blend(x, axis + 1, base + upper - 1);
        return t == 0 ? low : low + t * (Blend(x, axis + 1, base + upper) - low);
    }

    std::vector<std::string> inputs_;
    std::vector<std::vector<double>> points_;
    std::vector<double> values_;
};

}  // namespace simcore
