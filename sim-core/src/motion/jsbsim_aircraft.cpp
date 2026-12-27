#include "jsbsim_aircraft.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

#ifdef _WIN32
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#endif
#include <FGFDMExec.h>
#include <initialization/FGInitialCondition.h>
#include <input_output/FGGroundCallback.h>
#include <input_output/FGLog.h>
#include <input_output/FGPropertyManager.h>
#include <models/FGAccelerations.h>
#include <models/FGAuxiliary.h>
#include <models/FGFCS.h>
#include <models/FGGroundReactions.h>
#include <models/FGInertial.h>
#include <models/FGLGear.h>
#include <models/FGMassBalance.h>
#include <models/FGPropagate.h>
#include <models/atmosphere/FGWinds.h>

namespace simcore {
namespace {

using JSBSim::FGColumnVector3;
using JSBSim::FGLocation;
using JSBSim::FGMatrix33;

constexpr double kFoot = 0.3048;             // m
constexpr double kPound = 0.45359237;        // kg
constexpr double kPoundForce = 4.4482216152605;  // N
constexpr double kSlugFoot2 = 1.3558179483314;   // kg·m²
constexpr double kPsf = kPoundForce / (kFoot * kFoot);           // Pa
constexpr double kSlugFoot3 = 14.593902937206 / (kFoot * kFoot * kFoot);  // kg/m³

// Kuzey-batı-yukarı ile kuzey-doğu-aşağı (ve ileri-sol-yukarı ile ileri-sağ-aşağı) arasında: y ve z işaret değiştirir.
FGColumnVector3 Flip(const Vec3& v, double scale) { return {v.x * scale, -v.y * scale, -v.z * scale}; }
Vec3 Flip(const FGColumnVector3& v, double scale) { return {v(1) * scale, -v(2) * scale, -v(3) * scale}; }

// Yükleme hatalarının nedenini hata metnine taşır; konsola bir şey yazmaz.
class Collector : public JSBSim::FGLogger {
public:
    void Message(const std::string& message) override {
        if (log_level >= JSBSim::LogLevel::WARN && log_level != JSBSim::LogLevel::STDOUT) text_ += message;
    }
    std::string Take() { return std::exchange(text_, {}); }

private:
    std::string text_;
};

class Terrain : public JSBSim::FGGroundCallback {
public:
    double GetAGLevel(double, const FGLocation& location, FGLocation& contact, FGColumnVector3& normal, FGColumnVector3& velocity,
                      FGColumnVector3& rate) const override {
        velocity.InitMatrix();
        rate.InitMatrix();
        const double latitude = location.GetLatitude(), longitude = location.GetLongitude(), radius = location.GetRadius();
        GroundSample ground;
        if (terrain) ground = terrain->Sample(latitude * kPlanetRadius, -longitude * kPlanetRadius);
        contact = location;
        contact.SetEllipse(kPlanetRadius / kFoot, kPlanetRadius / kFoot);
        contact.SetRadius((kPlanetRadius + ground.height) / kFoot);
        // Kuzey-batı-yukarı normalin yer merkezli eksendeki karşılığı.
        const double sin_lat = std::sin(latitude), cos_lat = std::cos(latitude), sin_lon = std::sin(longitude), cos_lon = std::cos(longitude);
        const Vec3 n = ground.normal;
        normal = FGColumnVector3(-sin_lat * cos_lon * n.x + sin_lon * n.y + cos_lat * cos_lon * n.z,
                                 -sin_lat * sin_lon * n.x - cos_lon * n.y + cos_lat * sin_lon * n.z, cos_lat * n.x + sin_lat * n.z);
        return radius - (kPlanetRadius + ground.height) / kFoot;
    }

    const ITerrain* terrain = nullptr;
};

}  // namespace

struct JsbsimAircraft::Impl {
    JSBSim::FGFDMExec exec;
    Terrain* terrain = nullptr;  // sahibi JSBSim
    SGPropertyNode_ptr force_size, moment_size, force[3], moment[3], temperature, pressure, density;
    std::vector<SGPropertyNode_ptr> surfaces;
    std::size_t wheel_count = 0;
    Vec3 cg;
    Vec3 wind;
    double dt = 0;

    SGPropertyNode_ptr Node(const std::string& path) { return exec.GetPropertyManager()->GetNode(path, true); }

    Mat3 BodyToWorld() const {
        const FGMatrix33& t = exec.GetPropagate()->GetTb2l();
        Mat3 r;
        for (int i = 0; i < 3; ++i)
            for (int j = 0; j < 3; ++j) r.m[i][j] = t(i + 1, j + 1) * ((i == 0) == (j == 0) ? 1 : -1);
        return r;
    }
};

JsbsimAircraft::JsbsimAircraft(const JsbsimFile& file, const std::vector<std::string>& surfaces, std::size_t wheel_count) {
    const auto log = std::make_shared<Collector>();
    const auto previous = JSBSim::GetLogger();
    JSBSim::SetLogger(log);
    std::string error;
    try {
        impl_ = std::make_unique<Impl>();
        Impl& i = *impl_;
        i.exec.SetDebugLevel(0);
        const SGPath folder(file.Folder().string());
        if (!i.exec.LoadModel(folder, folder, folder, JsbsimFile::kName, false)) error = "uçak dosyası okunamadı";
    } catch (const std::exception& e) {
        error = e.what();
    } catch (const std::string& e) {
        error = e;
    }
    JSBSim::SetLogger(previous);
    if (!error.empty()) throw std::runtime_error("JSBSim: " + error + " " + log->Take());

    Impl& i = *impl_;
    i.exec.GetInertial()->SetGravityType(JSBSim::FGInertial::gtStandard);
    i.terrain = new Terrain;
    i.exec.GetInertial()->SetGroundCallback(i.terrain);
    i.wheel_count = wheel_count;
    i.force_size = i.Node("external_reactions/load/magnitude");
    i.moment_size = i.Node("external_reactions/load_moment/magnitude-lbsft");
    const char* const force_names[] = {"x", "y", "z"};
    const char* const moment_names[] = {"l", "m", "n"};
    for (int k = 0; k < 3; ++k) {
        i.force[k] = i.Node(std::string("external_reactions/load/") + force_names[k]);
        i.moment[k] = i.Node(std::string("external_reactions/load_moment/") + moment_names[k]);
    }
    i.temperature = i.Node("atmosphere/override/temperature");
    i.pressure = i.Node("atmosphere/override/pressure");
    i.density = i.Node("atmosphere/override/density");
    for (const std::string& name : surfaces) i.surfaces.push_back(i.Node("simcore/" + name + "_deg"));
    SetEnvironment({}, 0);
}

JsbsimAircraft::~JsbsimAircraft() = default;

void JsbsimAircraft::SetEnvironment(const Environment& environment, double altitude) {
    const AirSample air = environment.AirAt(altitude);
    impl_->temperature->setDoubleValue(air.temperature * 1.8);
    impl_->pressure->setDoubleValue(air.pressure / kPsf);
    impl_->density->setDoubleValue(air.density / kSlugFoot3);
    impl_->terrain->terrain = environment.terrain;
    impl_->wind = environment.wind;
    impl_->exec.GetWinds()->SetWindNED(Flip(environment.wind, 1 / kFoot));
}

void JsbsimAircraft::SetMass(const MassProperties& mass) {
    Impl& i = *impl_;
    FGMatrix33 inertia;
    for (int a = 0; a < 3; ++a)
        for (int b = 0; b < 3; ++b) inertia(a + 1, b + 1) = mass.inertia.m[a][b] * ((a == 0) == (b == 0) ? 1 : -1) / kSlugFoot2;
    const auto balance = i.exec.GetMassBalance();
    balance->SetEmptyWeight(mass.mass / kPound);
    balance->SetBaseCG(FGColumnVector3(-mass.cg.x, -mass.cg.y, mass.cg.z) * (12 / kFoot));
    balance->SetAircraftBaseInertias(inertia);
    i.cg = mass.cg;
}

void JsbsimAircraft::SetLoads(const Vec3& force, const Vec3& moment) {
    const auto write = [](const FGColumnVector3& v, SGPropertyNode_ptr& size, SGPropertyNode_ptr* direction) {
        size->setDoubleValue(1);
        for (int k = 0; k < 3; ++k) direction[k]->setDoubleValue(v(k + 1));
    };
    write(Flip(force, 1 / kPoundForce), impl_->force_size, impl_->force);
    write(Flip(moment, 1 / (kPoundForce * kFoot)), impl_->moment_size, impl_->moment);
}

void JsbsimAircraft::SetIce(double amount) { impl_->Node("simcore/ice")->setDoubleValue(amount); }
void JsbsimAircraft::SetSurface(std::size_t index, double degrees) { impl_->surfaces[index]->setDoubleValue(degrees); }
void JsbsimAircraft::SetGear(double position) { impl_->exec.GetFCS()->SetGearPos(position); }
void JsbsimAircraft::SetSteering(double command) { impl_->exec.GetGroundReactions()->SetDsCmd(command); }

void JsbsimAircraft::SetBrakes(double left, double right) {
    const auto fcs = impl_->exec.GetFCS();
    fcs->SetLBrake(left);
    fcs->SetRBrake(right);
    fcs->SetCBrake(std::max(left, right));
}

void JsbsimAircraft::Place(const Vec3& position, const Quat& orientation, const Vec3& velocity, const Vec3& body_rates) {
    Impl& i = *impl_;
    const Mat3 to_world = orientation.ToMatrix();
    const Vec3 cg = position + to_world * i.cg;
    const Vec3 cg_velocity = velocity + to_world * Cross(body_rates, i.cg);
    const auto& m = to_world.m;  // ileri-sol-yukarı -> kuzey-batı-yukarı

    const auto ic = i.exec.GetIC();
    ic->SetLatitudeRadIC(cg.x / kPlanetRadius);
    ic->SetLongitudeRadIC(-cg.y / kPlanetRadius);
    ic->SetAltitudeASLFtIC(cg.z / kFoot);
    ic->SetPsiRadIC(std::atan2(-m[1][0], m[0][0]));
    ic->SetThetaRadIC(std::asin(std::clamp(m[2][0], -1.0, 1.0)));
    ic->SetPhiRadIC(std::atan2(m[2][1], m[2][2]));  // sağa yatışta gövdenin sol ekseni yukarı bakar
    ic->SetVNorthFpsIC(cg_velocity.x / kFoot);
    ic->SetVEastFpsIC(-cg_velocity.y / kFoot);
    ic->SetVDownFpsIC(-cg_velocity.z / kFoot);
    ic->SetPRadpsIC(body_rates.x);
    ic->SetQRadpsIC(-body_rates.y);
    ic->SetRRadpsIC(-body_rates.z);
    ic->SetWindNEDFpsIC(i.wind.x / kFoot, -i.wind.y / kFoot, -i.wind.z / kFoot);
    i.exec.GetMassBalance()->Run(false);  // ağırlık merkezi değiştiyse kaydırma eski konuma uygulanır, yenisine değil
    i.exec.GetGroundReactions()->InitModel();     // RunIC önceki konumdaki tekerlek temasını silmez
    if (!i.exec.RunIC()) throw std::runtime_error("JSBSim: başlangıç durumu hesaplanamadı");
}

void JsbsimAircraft::Step(double dt) {
    Impl& i = *impl_;
    if (dt != i.dt) i.exec.Setdt(i.dt = dt);
    const auto balance = i.exec.GetMassBalance();
    const auto propagate = i.exec.GetPropagate();
    i.exec.Run();
    // JSBSim ağırlık merkezinin yerini saklar. Yük bırakılınca merkez gövde içinde kayar; gövde yerinde kalmalıdır.
    // Tekerlekler yerdeyken bunu JSBSim kendisi yapar.
    if (!OnGround()) {
        const FGColumnVector3& delta = balance->GetDeltaXYZcg();  // yapısal eksen, inç
        if (delta(1) != 0 || delta(2) != 0 || delta(3) != 0)
            propagate->NudgeBodyLocation(FGColumnVector3(delta(1), -delta(2), delta(3)) * (1 / 12.0));
    }
}

Vec3 JsbsimAircraft::Position() const {
    const FGLocation& location = impl_->exec.GetPropagate()->GetLocation();
    const Vec3 cg{location.GetLatitude() * kPlanetRadius, -location.GetLongitude() * kPlanetRadius, location.GetRadius() * kFoot - kPlanetRadius};
    return cg - impl_->BodyToWorld() * impl_->cg;
}

Quat JsbsimAircraft::Orientation() const { return Quat::FromMatrix(impl_->BodyToWorld()); }

Vec3 JsbsimAircraft::Velocity() const {
    return Flip(impl_->exec.GetPropagate()->GetVel(), kFoot) - impl_->BodyToWorld() * Cross(BodyRates(), impl_->cg);
}

Vec3 JsbsimAircraft::BodyRates() const { return Flip(impl_->exec.GetPropagate()->GetPQR(), 1); }
Vec3 JsbsimAircraft::FeltAcceleration() const { return Flip(impl_->exec.GetAccelerations()->GetBodyAccel(), kFoot); }
Vec3 JsbsimAircraft::AngularAcceleration() const { return Flip(impl_->exec.GetAccelerations()->GetPQRdot(), 1); }

AirData JsbsimAircraft::Air() const {
    const auto a = impl_->exec.GetAuxiliary();
    return {a->GetVt() * kFoot, a->GetMach(), a->Getalpha(), a->Getbeta(), a->Getqbar() * kPsf, a->GetVcalibratedFPS() * kFoot};
}

// Takım toplanınca JSBSim tekerlek temasını güncellemez, son değeri tutar; bu yüzden takımın yerine de bakılır.
bool JsbsimAircraft::OnGround() const {
    for (std::size_t k = 0; k < impl_->wheel_count; ++k)
        if (WheelOnGround(k)) return true;
    return StructureOnGround();
}
bool JsbsimAircraft::WheelOnGround(std::size_t index) const {
    return impl_->exec.GetFCS()->GetGearPos() > 0.99 && impl_->exec.GetGroundReactions()->GetGearUnit(static_cast<int>(index))->GetWOW();
}
double JsbsimAircraft::WheelCompression(std::size_t index) const {
    return WheelOnGround(index) ? impl_->exec.GetGroundReactions()->GetGearUnit(static_cast<int>(index))->GetCompLen() * kFoot : 0;
}
bool JsbsimAircraft::StructureOnGround() const {
    const auto ground = impl_->exec.GetGroundReactions();
    for (int k = static_cast<int>(impl_->wheel_count); k < ground->GetNumGearUnits(); ++k)
        if (ground->GetGearUnit(k)->GetWOW()) return true;
    return false;
}

}  // namespace simcore
