#include "airfoil.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

#include "simcore/grid.h"

namespace simcore {

Airfoil::Airfoil(const Definition& part) {
    const Grid lift(part.At("lift")), drag(part.At("drag"));
    const double thin = 0.06 - part.Number("thickness");
    lift_delay_ = {1.4 - 6 * thin, 0.4 + 5 * thin, 0.9 + 2.5 * thin};
    drag_delay_ = {1.0 - 2.5 * thin, 0.2, 0.7 + 2.5 * thin};
    lift_.resize(kMachs * kAlphas);
    drag_.resize(kMachs * kAlphas);
    for (int m = 0; m < kMachs; ++m) {
        const double mach = m / static_cast<double>(kMachs - 1);
        for (int a = 0; a < kAlphas; ++a) {
            const double alpha = a * 180.0 / (kAlphas - 1);
            lift_[m * kAlphas + a] = static_cast<float>(lift.At(mach, alpha));
            drag_[m * kAlphas + a] = static_cast<float>(drag.At(mach, alpha));
        }
        // İlk kaldırma tepesi: 25°'nin altındaki en yüksek değer.
        const float* row = &lift_[m * kAlphas];
        stall_[m] = static_cast<float>((std::max_element(row, row + 50) - row) * kPi / (kAlphas - 1));
    }
    if (lift.At(0, 0) != 0) throw std::runtime_error("airfoil/" + part.Id() + ": tablo simetriktir, 0°'de kaldırma 0 olmalı");
}

Airfoil::Coefficients Airfoil::At(double alpha, double mach) const {
    const double size = std::abs(alpha);
    const float x = static_cast<float>(std::min(size * ((kAlphas - 1) / kPi), kAlphas - 1.001));
    const float y = static_cast<float>(std::clamp(mach * (kMachs - 1), 0.0, kMachs - 1.001));
    const int a = static_cast<int>(x), m = static_cast<int>(y);
    const float u = x - static_cast<float>(a), v = y - static_cast<float>(m);
    const int i = m * kAlphas + a;
    const auto blend = [&](const std::vector<float>& t) {
        return (1 - v) * ((1 - u) * t[i] + u * t[i + 1]) + v * ((1 - u) * t[i + kAlphas] + u * t[i + kAlphas + 1]);
    };
    const double lift = blend(lift_);
    return {alpha < 0 ? -lift : lift, blend(drag_), size > stall_[m]};
}

Airfoil::Coefficients Airfoil::At(double alpha, double mach, double rate) const {
    const double size = std::abs(alpha);
    if (size < 0.03 || size > 0.6) return At(alpha, mach);  // düşük açıda ayrılma yok, çok yüksekte tam ayrık
    const double growing = alpha > 0 ? rate : -rate;
    const double shift = std::sqrt(std::min(std::abs(growing), 0.05)) * (growing > 0 ? -1 : 0.5);
    const double for_lift = std::max(size + shift * lift_delay_.At(mach), 0.5 * size);
    const double for_drag = std::max(size + shift * drag_delay_.At(mach), 0.5 * size);
    const Coefficients c = At(for_lift, mach);
    const double lift = c.lift * size / for_lift;
    return {alpha > 0 ? lift : -lift, At(for_drag, mach).drag, c.stalled};
}

}  // namespace simcore
