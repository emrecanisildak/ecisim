// Pal kesitinin kaldırma ve sürükleme tablosu. Kaynak tablo yüklemede düzgün aralıklı hâle getirilir, sorgu hızlıdır.
#pragma once

#include <algorithm>
#include <array>
#include <vector>

#include "simcore/definition.h"

namespace simcore {

class Airfoil {
public:
    explicit Airfoil(const Definition& part);

    struct Coefficients {
        double lift = 0, drag = 0;
        bool stalled = false;  // en yüksek kaldırma açısı aşıldı
    };
    Coefficients At(double alpha, double mach) const;  // rad, -π…π

    // Dönen palde hücum açısı hızla değişir ve tutunma kaybı gecikir (Gormont, USAAMRDL TR-72-67, 1973).
    // rate: hücum açısının değişim hızı × veter / (2 × hız).
    Coefficients At(double alpha, double mach, double rate) const;

private:
    static constexpr int kAlphas = 361;    // 0-180°, 0,5° aralık
    static constexpr int kMachs = 21;      // 0-1, 0,05 aralık
    std::vector<float> lift_, drag_;       // [mach][alpha]
    std::array<float, kMachs> stall_{};    // rad
    struct Delay {
        double largest, from, to;  // rad; Mach from'a kadar tam, to'da sıfır
        double At(double mach) const { return largest * std::clamp((to - mach) / (to - from), 0.0, 1.0); }
    };
    Delay lift_delay_, drag_delay_;
};

}  // namespace simcore
