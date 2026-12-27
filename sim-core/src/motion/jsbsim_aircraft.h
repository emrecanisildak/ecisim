// JSBSim ile tek temas noktası. Eksen ve birim çevrimi yalnızca burada yapılır (Design.md 3.6, 6.3).
// Dışarıya sim-core eksenleri (dünya: kuzey, batı, yukarı; gövde: ileri, sol, yukarı) ve SI birimleri görünür.
#pragma once

#include <filesystem>
#include <memory>
#include <string>
#include <vector>

#include "simcore/definition.h"
#include "simcore/environment.h"
#include "simcore/math.h"

namespace simcore {

inline constexpr double kPlanetRadius = 637813700;  // m, düz dünya yerine geçen kürenin yarıçapı

// Birleşmiş tanımdan üretilen JSBSim uçak dosyası. Bütün örnekler aynı dosyayı okur; tür bellekten çıkınca silinir.
class JsbsimFile {
public:
    explicit JsbsimFile(const Definition& aircraft);  // tutarsız veride std::runtime_error
    ~JsbsimFile();
    JsbsimFile(const JsbsimFile&) = delete;
    JsbsimFile& operator=(const JsbsimFile&) = delete;

    const std::filesystem::path& Folder() const { return folder_; }
    const std::string& Text() const { return text_; }
    static constexpr const char* kName = "aircraft";

private:
    std::filesystem::path folder_;
    std::string text_;
};

struct MassProperties {
    double mass = 0;  // kg
    Vec3 cg;          // gövde başlangıcından, m
    Mat3 inertia;     // ağırlık merkezine göre, kg·m²
};

struct AirData {
    double airspeed = 0;          // m/s
    double mach = 0;
    double alpha = 0, beta = 0;   // rad; beta artı: hava sağdan gelir
    double dynamic_pressure = 0;  // Pa
    double calibrated_airspeed = 0;  // m/s
};

class JsbsimAircraft {
public:
    // wheel_count: tekerlek ve kızak noktalarının sayısı
    JsbsimAircraft(const JsbsimFile& file, const std::vector<std::string>& surfaces, std::size_t wheel_count);
    ~JsbsimAircraft();

    // Adımdan önce yazılanlar
    void SetEnvironment(const Environment& environment, double altitude);
    void SetMass(const MassProperties& mass);
    void SetLoads(const Vec3& force, const Vec3& moment);  // gövde ekseni, gövde başlangıcına göre; N, N·m
    void SetIce(double amount);  // 0-1
    void SetSurface(std::size_t index, double degrees);
    void SetGear(double position);          // 0 kapalı, 1 açık
    void SetSteering(double command);       // -1 … +1, sağa artı
    void SetBrakes(double left, double right);

    // Konum ve hız gövde başlangıcınındır. Kuvvetler bu durumda yeniden hesaplanır, zaman ilerlemez.
    void Place(const Vec3& position, const Quat& orientation, const Vec3& velocity, const Vec3& body_rates);
    void Step(double dt);

    Vec3 Position() const;         // gövde başlangıcı
    Quat Orientation() const;
    Vec3 Velocity() const;         // gövde başlangıcı, dünya ekseni
    Vec3 BodyRates() const;
    Vec3 FeltAcceleration() const;     // ağırlık merkezi, yerçekimi hariç, gövde ekseni
    Vec3 AngularAcceleration() const;  // gövde ekseni, rad/s²
    AirData Air() const;
    bool OnGround() const;             // herhangi bir nokta yere değiyor
    bool WheelOnGround(std::size_t index) const;
    double WheelCompression(std::size_t index) const;  // m
    bool StructureOnGround() const;    // tekerlek dışında bir nokta değiyor

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}  // namespace simcore
