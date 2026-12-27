#include "stability_augmentation.h"

#include <algorithm>

namespace simcore {

void SecondOrderFilter::Reset(double input) {
    x1_ = x2_ = input;
    y1_ = y2_ = n0_ * input;
}

double SecondOrderFilter::Step(double input, double dt) {
    // Tustin dönüşümü: s = k·(1 - z⁻¹)/(1 + z⁻¹)
    const double k = 2 / dt, a2 = t1_ * t2_ * k * k, a1 = (t1_ + t2_) * k, b2 = n2_ * k * k, b1 = n1_ * k;
    const double y = ((b2 + b1 + n0_) * input + 2 * (n0_ - b2) * x1_ + (b2 - b1 + n0_) * x2_ - 2 * (1 - a2) * y1_ - (a2 - a1 + 1) * y2_) / (a2 + a1 + 1);
    x2_ = x1_;
    x1_ = input;
    y2_ = y1_;
    y1_ = y;
    return y;
}

SasAxisModel::SasAxisModel(const Json& axis)
    : feedforward(axis.at("feedforward"), axis.at("lags_s")), feedback(axis.at("feedback"), axis.at("lags_s")) {}

double SasAxis::Step(double stick_percent, double rate, double limit, double dt) {
    return std::clamp(feedforward_.Step(stick_percent, dt) - feedback_.Step(rate, dt), -limit, limit);
}

}  // namespace simcore
