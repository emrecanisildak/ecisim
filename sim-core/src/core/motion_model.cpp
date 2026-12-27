#include "simcore/motion_model.h"

namespace simcore {

double State::HeadingDeg() const {
    const Mat3 r = orientation.ToMatrix();
    const double heading = RadToDeg(std::atan2(-r.m[1][0], r.m[0][0]));
    return heading < 0 ? heading + 360 : heading;
}

double State::PitchDeg() const {
    return RadToDeg(std::asin(std::clamp(orientation.ToMatrix().m[2][0], -1.0, 1.0)));
}

double State::RollDeg() const {
    // Sağa yatınca gövdenin sol ekseni yukarı bakar.
    const Mat3 r = orientation.ToMatrix();
    return RadToDeg(std::atan2(r.m[2][1], r.m[2][2]));
}

CommandResult MotionModel::Handle(const ControlCommand& command) {
    return CommandResult::Reject("'" + command.name + "' adlı kumanda yok");
}

}  // namespace simcore
