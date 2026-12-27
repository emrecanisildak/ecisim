// Konum ve hızı yazan tek parça. Yeni bir hareket biçimi bu arayüzü yazar ve adıyla kaydedilir.
#pragma once

#include <limits>
#include <optional>
#include <string>
#include <utility>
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
struct PowerSource;

// Konum ölçen ekipmanın çıktısı. Hata, ölçülen eksi gerçektir; hareket modeli en doğru olanı seçer.
struct NavigationFix {
    bool position = false, altitude = false, heading = false;  // hangileri şu an ölçülüyor
    bool needs_heading = false;       // konumu ancak yön bilinirse kullanılabilir (uydu)
    Vec3 error, error_rate;           // m, m/s
    double accuracy = 0;              // m, küçük olan seçilir
    std::optional<double> ground_distance;  // m, yeri gören sensörde
    double satellites = 0;
};

struct Contributions {
    double mass = 0;       // kg
    Vec3 mass_moment;      // Σ m·r, kg·m
    Mat3 inertia;          // başlangıç noktasına göre, kg·m²
    Vec3 force;            // N
    Vec3 moment;           // N·m
    std::vector<Limit> limits;  // her adda bir kez, en dar aralık
    double electrical = 0;      // çalışan ekipmanın çektiği güç, W
    bool fitting = false;       // süreli bir takma veya sökme sürüyor
    std::vector<std::pair<std::string, double>> supplies;  // çalışan ekipmanın sağladıkları: "position_fix" gibi
    PowerSource* power = nullptr;       // takılı pil; yoksa nullptr
    std::vector<const NavigationFix*> fixes;  // çalışan konum sensörleri
    std::vector<Contributions> bodies;  // ExtraBodies() sırasıyla, her biri kendi gövdesinin ekseninde

    double Supply(const std::string& name) const {
        double sum = 0;
        for (const auto& [key, amount] : supplies)
            if (key == name) sum += amount;
        return sum;
    }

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

// Enerjisi biten kaynak. Gerilimi çekilen akıma bağlıdır; hareket modeli kendi alt adımında akım çeker.
struct PowerSource {
    virtual ~PowerSource() = default;
    virtual double Voltage() const = 0;                      // V, son çekilen akımla
    virtual void Draw(double current, double dt) = 0;        // A
    virtual double Charge() const = 0;                       // 0-1
    virtual double Energy() const = 0;                       // Wh, kalan
    virtual double MaxCurrent() const { return std::numeric_limits<double>::infinity(); }  // A
    virtual void SetCharge(double fraction) = 0;             // başlangıçta
};

class MotionModel {
public:
    virtual ~MotionModel() = default;
    virtual void Configure(const Definition& definition) = 0;  // tutarsız veride std::runtime_error
    // Model ortamın adresini saklayabilir (Handle içinde engellere bakmak için); ortam modelden uzun yaşamalıdır.
    virtual void Reset(const StartState& start, const Environment& environment) = 0;
    // commands: Controls() içindeki sürekli kumandaların aynı sıradaki değerleri.
    virtual void Step(const Contributions& contributions, const std::vector<double>& commands,
                      const Environment& environment, double dt) = 0;
    virtual const State& GetState() const = 0;
    virtual ControlList Controls() const = 0;
    virtual CommandResult Handle(const ControlCommand& command);  // sürekli olmayan kumandalar
    // Sürekli bir kumandaya ilk değer verildiğinde; başlangıç konumunu tutan model bunu kullanır. index: commands sırası.
    // Kabul etmezse değer değişmez.
    virtual CommandResult OnCommand(std::size_t, double) { return CommandResult::Accept(); }
    virtual void WriteReadouts(ReadoutList& out) const = 0;
    // İlk gövde dışındakiler, örneğin yarı römork. Ekipman, takma noktasının body alanıyla bunlara bağlanır.
    virtual std::vector<std::string> ExtraBodies() const { return {}; }
    virtual const State& BodyState(std::size_t) const { return GetState(); }  // 0 ilk gövde, sonra ExtraBodies sırası
    // Eğitmenin bozabildiği parçalar (motor, yüzey) ve bozma. Adlar türün verisinden gelir.
    virtual std::vector<std::string> FaultPoints() const { return {}; }
    virtual void SetFault(const std::string&, bool) {}
    // Takma noktalarının doluluğu değişince; adlar takılı olanlardır.
    virtual void OnEquipment(const std::vector<std::string>&) {}
    // Koltukta taşınma: seat doluysa konum ondan gelir, nullptr ile kendi hareketine döner. Oturamayan model false verir.
    virtual bool Carry(const State*) { return false; }
    virtual bool CanBeCarried() const { return false; }
    // Koltuktan inen burada ayakta durabilir mi? position ayak noktasıdır.
    virtual bool CanStandAt(const Vec3&, double /*heading_deg*/, const Environment&) const { return true; }
    // Kumandalar değişmezse önümüzdeki 1 saniyenin yolu, 0,1 s aralıkla; animasyon kullanır. Boş kalabilir.
    virtual void PredictPath(std::vector<Vec3>&) const {}
    // Aracın kendisinin havaya verdiği hız (rotorun aşağı akımı), gövde ekseni, m/s. Oraya takılı ekipmana etki eder.
    virtual Vec3 AirflowAt(const Vec3&) const { return {}; }
};

}  // namespace simcore
