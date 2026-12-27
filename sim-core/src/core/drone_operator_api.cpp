#include "simcore/drone_operator_api.h"

namespace simcore {

void DroneOperatorApi::SetSticks(double right, double forward, double yaw, double throttle) {
    Send({"stick_right", right, ""});
    Send({"stick_forward", forward, ""});
    Send({"stick_yaw", yaw, ""});
    Send({"stick_throttle", throttle, ""});
}

std::uint64_t DroneOperatorApi::SetHomePoint(double x, double y) { return Send({"home_point", 0, Json{x, y}.dump()}); }

std::uint64_t DroneOperatorApi::UploadRoute(const std::vector<DroneWaypoint>& route) {
    Json list = Json::array();
    for (const DroneWaypoint& p : route) {
        Json item = {{"at", {p.x, p.y}}, {"altitude", p.altitude}, {"speed", p.speed}};
        if (p.heading) item["heading"] = *p.heading;
        list.push_back(std::move(item));
    }
    return Send({"route", 0, list.dump()});
}

std::uint64_t DroneOperatorApi::OrbitPoint(double x, double y, double radius, double speed) {
    return Send({"orbit", 0, Json{{"center", {x, y}}, {"radius", radius}, {"speed", speed}}.dump()});
}

std::uint64_t DroneOperatorApi::FollowOperator() {
    const Vec3 at = Position();
    return Send({"follow", 0, Json{at.x, at.y}.dump()});
}

std::uint64_t DroneOperatorApi::GoToPoint(double x, double y, double altitude, double speed) {
    return Send({"go_to", 0, Json{{"at", {x, y}}, {"altitude", altitude}, {"speed", speed}}.dump()});
}
std::uint64_t DroneOperatorApi::GoToAltitude(double altitude) { return Send({"go_to", 0, Json{{"altitude", altitude}}.dump()}); }

std::string DroneOperatorApi::Mounted(const std::string& type) const {
    for (const MountPoint& mount : Vehicle().Mounts()) {
        const Subsystem* item = Vehicle().Find(mount.name);
        if (item && item->GetDefinition().Family() == type) return mount.name;
    }
    return type;  // takılı değil: araç komutu tanımaz ve reddeder
}

}  // namespace simcore
