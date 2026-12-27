// Konum ve hızı yazan tek parça. Yeni bir hareket biçimi bu arayüzü yazar ve adıyla kaydedilir.
#pragma once

#include <limits>
#include <string>
#include <vector>

#include "simcore/control.h"
#include "simcore/definition.h"
#include "simcore/environment.h"
#include "simcore/registry.h"

namespace simcore {

struct StartState {
    Vec3 position;            // m, dünya
    double heading_deg = 0;   // kuzeyden saat yönünde
    double speed = 0;         // m/s, ileri
    bool engine_on = false;
    double fuel_fraction = 1;  // sabit tankların doluluğu, 0-1; yakıt hesabı olmayan modelde etkisizdir
};

struct State {
    Vec3 position;            // gövde başlangıç noktasının dünya konumu, m
    Quat orientation;         // gövdeden dünyaya
    Vec3 velocity;            // başlangıç noktasının hızı, dünya ekseni, m/s
    Vec3 angular_velocity;    // gövde ekseni, rad/s
    Vec3 acceleration;        // ağırlık merkezinin ivmesi (yerçekimi hariç duyulan), gövde ekseni, m/s²
    bool on_ground = false;

    double HeadingDeg() const;
    double PitchDeg() const;  // burun yukarı artı
    double RollDeg() const;   // sağa yatış artı
};

// Takılı ekipmanın platforma getirdiği sınır, örneğin "load_factor".
struct Limit {
    std::string name;
    double min = -std::numeric_limits<double>::infinity();
    double max = std::numeric_limits<double>::infinity();
};

// Alt sistemlerin ve oturanların toplamı. Hepsi gövde ekseninde ve gövde başlangıç noktasına göredir.
struct Contributions {
    double mass = 0;       // kg
    Vec3 mass_moment;      // Σ m·r, kg·m
    Mat3 inertia;          // başlangıç noktasına göre, kg·m²
    Vec3 force;            // N
    Vec3 moment;           // N·m
    std::vector<Limit> limits;  // her adda bir kez, en dar aralık

    void AddMass(double m, const Vec3& r) {
        mass += m;
        mass_moment += r * m;
        inertia += PointInertia(m, r);
    }
    void AddForce(const Vec3& f, const Vec3& r) {
        force += f;
        moment += Cross(r, f);
    }
};

class MotionModel {
public:
    virtual ~MotionModel() = default;
    virtual void Configure(const Definition& definition) = 0;  // tutarsız veride std::runtime_error
    virtual void Reset(const StartState& start, const Environment& environment) = 0;
    // commands: Controls() içindeki sürekli kumandaların aynı sıradaki değerleri.
    virtual void Step(const Contributions& contributions, const std::vector<double>& commands,
                      const Environment& environment, double dt) = 0;
    virtual const State& GetState() const = 0;
    virtual ControlList Controls() const = 0;
    virtual CommandResult Handle(const ControlCommand& command);  // sürekli olmayan kumandalar
    // Sürekli bir kumandaya ilk değer verildiğinde; başlangıç konumunu tutan model bunu kullanır. index: commands sırası.
    virtual void OnCommand(std::size_t) {}
    virtual void WriteReadouts(ReadoutList& out) const = 0;
    // Aracın kendisinin havaya verdiği hız (rotorun aşağı akımı), gövde ekseni, m/s. Oraya takılı ekipmana etki eder.
    virtual Vec3 AirflowAt(const Vec3&) const { return {}; }
};

}  // namespace simcore
