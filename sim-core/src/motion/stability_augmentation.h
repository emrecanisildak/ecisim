// Kararlılık desteği (SAS): pilotun kumandasını öne besler, açısal hızı geri besler, yetkisi sınırlıdır.
//   çıkış = sınır( ileri(s)·kumanda - geri(s)·hız ),  ikisi de (n0 + n1·s + n2·s²) / ((t1·s + 1)(t2·s + 1))
#pragma once

#include "simcore/json.h"

namespace simcore {

class SecondOrderFilter {
public:
    SecondOrderFilter() = default;
    SecondOrderFilter(const Json& numerator, const Json& lags) : n0_(numerator.at(0)), n1_(numerator.at(1)), n2_(numerator.at(2)), t1_(lags.at(0)), t2_(lags.at(1)) {}

    void Reset(double input);  // sabit girdideki dengesi
    double Step(double input, double dt);

private:
    double n0_ = 0, n1_ = 0, n2_ = 0, t1_ = 1, t2_ = 1;
    double x1_ = 0, x2_ = 0, y1_ = 0, y2_ = 0;
};

struct SasAxisModel {
    explicit SasAxisModel(const Json& axis);
    SecondOrderFilter feedforward, feedback;
};

// Birimler: kumanda tam yolun yüzdesi, hız °/s, çıkış °.
class SasAxis {
public:
    explicit SasAxis(const SasAxisModel& model) : feedforward_(model.feedforward), feedback_(model.feedback) {}

    void Reset(double stick_percent, double rate) {
        feedforward_.Reset(stick_percent);
        feedback_.Reset(rate);
    }
    double Step(double stick_percent, double rate, double limit, double dt);

private:
    SecondOrderFilter feedforward_, feedback_;
};

}  // namespace simcore
