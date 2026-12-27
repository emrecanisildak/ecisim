// Sönümlü salınımları kayıttan bulur (Prony): serbest tepki, üstel terimlerin toplamıdır.
#pragma once

#include <algorithm>
#include <cmath>
#include <complex>
#include <vector>

namespace test {

using Mode = std::complex<double>;  // gerçel kısım 1/s, sanal kısım rad/s

// samples: eşit aralıklı serbest tepki, dt saniye. order kadar kip döner.
inline std::vector<Mode> FindModes(const std::vector<double>& samples, double dt, int order) {
    // x[n] = Σ a[k]·x[n-1-k], en küçük kareler; normal denklemler Gauss yok etmeyle çözülür.
    std::vector<std::vector<long double>> m(order, std::vector<long double>(order + 1, 0));
    for (std::size_t n = order; n < samples.size(); ++n)
        for (int i = 0; i < order; ++i) {
            for (int j = 0; j < order; ++j) m[i][j] += static_cast<long double>(samples[n - 1 - i]) * samples[n - 1 - j];
            m[i][order] += static_cast<long double>(samples[n - 1 - i]) * samples[n];
        }
    for (int c = 0; c < order; ++c) {
        int pivot = c;
        for (int r = c; r < order; ++r)
            if (std::abs(m[r][c]) > std::abs(m[pivot][c])) pivot = r;
        std::swap(m[c], m[pivot]);
        for (int r = 0; r < order; ++r) {
            if (r == c) continue;
            const long double f = m[r][c] / m[c][c];
            for (int k = c; k <= order; ++k) m[r][k] -= f * m[c][k];
        }
    }
    std::vector<Mode> roots(order);
    for (int i = 0; i < order; ++i) roots[i] = std::pow(Mode(0.4, 0.9), i);
    const auto value = [&](Mode z) {
        Mode v = 1;
        for (int k = 0; k < order; ++k) v = v * z - static_cast<double>(m[k][order] / m[k][k]);
        return v;
    };
    for (int iteration = 0; iteration < 500; ++iteration)
        for (int i = 0; i < order; ++i) {
            Mode others = 1;
            for (int j = 0; j < order; ++j)
                if (j != i) others *= roots[i] - roots[j];
            roots[i] -= value(roots[i]) / others;
        }
    for (Mode& r : roots) r = std::log(r) / dt;
    std::sort(roots.begin(), roots.end(), [](Mode a, Mode b) { return a.real() < b.real(); });
    return roots;
}

}  // namespace test
