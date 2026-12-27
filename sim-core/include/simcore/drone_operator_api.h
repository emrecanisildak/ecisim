// Dronu uçuranın kumandası ve uygulaması (Design.md 12.5). Yalnızca gerçek kumandada karşılığı olan komutlar vardır.
// Bağın gecikmesi, menzili ve kesilmesi UavDataLink'tedir. Konumlar dünya eksenindedir, yükseklikler deniz seviyesinden.
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "simcore/uav_operator_api.h"

namespace simcore {

struct DroneWaypoint {
    double x = 0, y = 0, altitude = 0;  // m
    double speed = 5;                   // m/s
    std::optional<double> heading;      // derece; yoksa burun gidiş yönünde
};

class DroneOperatorApi : public OperatorStation {
public:
    using OperatorStation::OperatorStation;

    std::uint64_t StartMotors() { return Send({"motors", 1, ""}); }
    std::uint64_t StopMotors(bool confirmed = false) { return Send({"motors", 0, confirmed ? "onay" : ""}); }  // havada onay ister
    // Hepsi -1…1: sağa, ileri, sağa dönüş, yukarı.
    void SetSticks(double right, double forward, double yaw, double throttle);
    std::uint64_t SetFlightMode(const std::string& mode) { return Send({"flight_mode", 0, mode}); }  // P, A, F

    std::uint64_t AutoTakeoff() { return Send({"auto_takeoff", 1, ""}); }
    std::uint64_t AutoLand() { return Send({"auto_land", 1, ""}); }
    std::uint64_t CancelAutoLand() { return Send({"auto_land", 0, ""}); }
    std::uint64_t ReturnHome() { return Send({"return_home", 1, ""}); }
    std::uint64_t CancelReturnHome() { return Send({"return_home", 0, ""}); }  // düşük pil geri sayımını da iptal eder
    std::uint64_t SetHomePoint() { return Send({"home_point", 0, ""}); }       // dronun bulunduğu yer
    std::uint64_t SetHomePoint(double x, double y);

    std::uint64_t UploadRoute(const std::vector<DroneWaypoint>& route);
    std::uint64_t StartRoute() { return Send({"route_start", 1, ""}); }
    std::uint64_t PauseRoute(bool pause = true) { return Send({"route_pause", pause ? 1.0 : 0.0, ""}); }
    std::uint64_t OrbitPoint(double x, double y, double radius, double speed);  // hız artı: üstten bakınca saat yönünde
    std::uint64_t FollowOperator();  // her çağrıda kumandanın yeni konumunu yollar
    std::uint64_t SetHeadingReference(const std::string& reference) { return Send({"heading_reference", 0, reference}); }  // burun, sabit, ev
    std::uint64_t GoToPoint(double x, double y, double altitude, double speed);  // yalnızca destekleyen tipte
    std::uint64_t GoToAltitude(double altitude);

    std::uint64_t SetMaxAltitude(double m) { return Send({"max_altitude", m, ""}); }
    std::uint64_t SetMaxRadius(double m) { return Send({"max_radius", m, ""}); }
    std::uint64_t SetReturnAltitude(double m) { return Send({"return_altitude", m, ""}); }

    // Takılı değilse bilet reddedilir.
    std::uint64_t SetGimbalPitch(double deg) { return Send({Mounted("gimbal") + ".pitch", deg, ""}); }
    std::uint64_t SetGimbalRate(double deg_s) { return Send({Mounted("gimbal") + ".rate", deg_s, ""}); }
    std::uint64_t TakePhoto() { return Send({Mounted("camera") + ".photo", 1, ""}); }
    std::uint64_t StartVideo() { return Send({Mounted("camera") + ".video", 1, ""}); }
    std::uint64_t StopVideo() { return Send({Mounted("camera") + ".video", 0, ""}); }
    std::uint64_t SetExposure(double ev) { return Send({Mounted("camera") + ".exposure", ev, ""}); }
    std::uint64_t SetZoom(double factor) { return Send({Mounted("camera") + ".zoom", factor, ""}); }

private:
    std::string Mounted(const std::string& type) const;  // o türden ilk takılı ekipmanın noktası
};

}  // namespace simcore
