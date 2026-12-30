#pragma once

#include <map>
#include <memory>
#include <string>
#include <vector>

#include "simcore/entity.h"
#include "simcore/weather.h"

namespace simcore {

class Workers;

// Kişi ile koltuk arasındaki bağ (Design.md 14.5). Araç kişiyi, kişi aracı tanımaz.
enum class SeatPhase { None, Reserved, Entering, Seated, Leaving };
const char* ToString(SeatPhase phase);

struct SeatStatus {
    SeatPhase phase = SeatPhase::None;
    EntityId vehicle = 0;
    std::string seat;
    double progress = 0;   // binerken ve inerken 0-1
    bool belt = false;
    std::string cancelled;  // son biniş yarıda kaldıysa nedeni
};

// Havada bırakılmış, düşmekte olan yük.
struct FallingStore {
    std::uint32_t number = 0;
    ReleasedStore store;
};

// Patlama veya sert çarpma. Yalnızca olayı bildirir: hasar hesaplanmaz, hiçbir varlık bundan etkilenmez.
struct Burst {
    enum class Kind { Blast, Fuel, Impact };  // patlayıcı, yanan yakıt, yalnızca toz kaldıran çarpma
    std::uint32_t number = 0;  // olay sırası, 1'den
    double time = 0;           // s
    Vec3 position;             // dünya
    double size = 0;           // m, ateş topunun yarıçapı; çarpmada toz bulutununki
    Kind kind = Kind::Blast;
    bool on_ground = true;
};

// Bir yerde süren etki. Yalnızca bildirilir: hiçbir varlık bundan etkilenmez, görüş hesabına da girmez.
struct Effect {
    enum class Kind { Fire, Signal, Screen, Illumination, Whirl, Field };  // yangın, işaret dumanı, sis perdesi, aydınlatma fişeği, toz hortumu, anız yangını
    Kind kind = Kind::Fire;
    Vec3 position;             // dünya; fişek alçalır, hortum gezer
    double duration = 60;      // s; dumanı bundan sonra da bir süre dağılır
    double size = 3;           // m; yanan yerin veya hortumun yarıçapı, perdenin uzaklığı, anızda alevin rüzgâr yönünde gidebildiği yol
    double width = 0;          // m; anızda ateşin verildiği çizginin boyu, rüzgâra dik
    double speed = 0;          // m/s; anızda alev hattının rüzgâr yönündeki hızı; 0: rüzgârdan bulunur
    double heading = 0;        // derece; perdenin baktığı yön
    Vec3 color{1, 1, 1};       // 0-1; işaret dumanının
    double start = 0;          // s; Begin yazar
    std::uint32_t number = 0;  // sırası, 1'den; Begin yazar
};

class World {
public:
    static constexpr double kEffectFade = 120;    // s; biten etki dumanı dağılana kadar listede kalır
    static constexpr double kStep = 1.0 / 120.0;  // s

    explicit World(std::shared_ptr<const EntityLibrary> library);
    ~World();
    World(const World&) = delete;  // entity'ler ortamın adresini tutar
    World& operator=(const World&) = delete;

    EntityId Spawn(const std::string& definition, const std::string& fit = "", const StartState& start = {});
    void Remove(EntityId id);  // araçtakiler bulundukları yerde ayakta kalır
    Entity& Get(EntityId id);  // yoksa std::out_of_range
    bool Has(EntityId id) const { return entities_.count(id) != 0; }
    std::vector<EntityId> Ids() const;

    void Step();
    // Entity'leri bu kadar iş parçacığında adımlar; 1 ise çağıranınkinde. Sonuç sayıya bağlı değildir:
    // entity'ler adım içinde birbirine bakmaz. Zemin ve engel sınıfları eşzamanlı okunmaya dayanmalıdır.
    void SetThreads(int count);
    std::int64_t StepCount() const { return step_; }
    double Time() const { return static_cast<double>(step_) * kStep; }

    // Size sıfırdan büyük olmalıdır; yerin altındaki nokta zemine çekilir.
    void Explode(const Vec3& position, double size, Burst::Kind kind);
    const std::vector<Burst>& Bursts() const { return bursts_; }        // son 64'ü, eskiden yeniye
    const std::vector<FallingStore>& Falling() const { return falling_; }
    // Süresi ve boyu sıfırdan büyük olmalıdır. Aydınlatma fişeği dışındakiler zemine oturur. Sırasını döndürür.
    std::uint32_t Begin(Effect effect);
    const std::vector<Effect>& Effects() const { return effects_; }     // eskiden yeniye
    void ClearEffects() { effects_.clear(); }

    // Koltuk: ayır, biniş noktasına yürü, bin. Araç kalkarsa veya biri silinirse biniş yarıda kalır ve koltuk boşalır.
    CommandResult ReserveSeat(EntityId person, EntityId vehicle, const std::string& seat);
    void CancelSeat(EntityId person);  // yalnızca oturmadan önce
    CommandResult EnterSeat(EntityId person);
    CommandResult LeaveSeat(EntityId person);
    CommandResult SetBelt(EntityId person, bool on);
    SeatStatus SeatOf(EntityId person) const;
    Vec3 EntryPoint(EntityId vehicle, const std::string& seat);  // dünya, zeminde; koltuk veya biniş noktası yoksa std::invalid_argument
    // Oturanın araca verdiği komut; koltuğun sunmadığı kumanda reddedilir.
    CommandResult SendFromSeat(EntityId person, const ControlCommand& command);
    ControlList SeatControls(EntityId person);

    void SetTerrain(std::shared_ptr<const ITerrain> terrain);
    void SetObstacles(std::shared_ptr<const IObstacles> obstacles);  // nullptr: engel yok
    void SetLadders(std::vector<Ladder> ladders);
    void SetWind(const Vec3& wind) { environment_.wind = wind; RefreshAround(); }
    void SetAirDensity(double density) { environment_.air_density = density; RefreshAround(); }
    void SetTemperatureOffset(double kelvin) { environment_.temperature_offset = kelvin; RefreshAround(); }  // standart güne göre
    void SetIcing(double severity) { environment_.icing = severity; RefreshAround(); }  // 0-1
    const Environment& GetEnvironment() const { return environment_; }
    const Environment& Around(EntityId id) const { return around_.at(id); }  // varlığın bulunduğu yerin ortamı
    const std::shared_ptr<const EntityLibrary>& Library() const { return library_; }
    // Bölgesel hava: verilince her varlık kendi bulunduğu yerin rüzgârını, sıcaklığını ve yüzeyini görür; yukarıdaki
    // tek değerlerin yerini alır. nullptr ile onlara döner.
    void SetWeather(std::shared_ptr<const IWeather> weather) { weather_ = std::move(weather); RefreshAround(); }
    const IWeather* Weather() const { return weather_.get(); }

private:
    struct Slot {
        Entity* entity;
        Environment* around;
    };
    void SetAround(Environment& around, const Vec3& position) const;
    void RefreshAround();  // ortam değişince: kişinin komutu bir sonraki adımı beklemeden merdiveni ve engeli görür
    void UpdateSeats();
    void UpdateFalling();
    void UpdateEffects();
    State SeatState(const Entity& vehicle, const SeatInfo& seat) const;
    void PutOut(EntityId person, const std::string& why);  // koltuğu boşaltır, kişiyi biniş noktasına bırakır

    std::shared_ptr<const EntityLibrary> library_;
    std::shared_ptr<const ITerrain> terrain_;
    std::shared_ptr<const IObstacles> obstacles_;
    std::vector<Ladder> ladders_;
    std::shared_ptr<const IWeather> weather_;
    Environment environment_;
    std::map<EntityId, std::unique_ptr<Entity>> entities_;  // sıralı: sonuç ekleme geçmişine bağlı kalmaz
    std::map<EntityId, Environment> around_;                // varlığın gördüğü ortam; adresi varlık boyunca sabittir
    std::vector<Slot> order_;                               // entities_ sırası
    std::unique_ptr<Workers> workers_;
    std::map<EntityId, SeatStatus> seats_;                  // kişi -> koltuk
    std::vector<FallingStore> falling_;
    std::vector<Burst> bursts_;
    std::vector<Effect> effects_;
    std::uint32_t falling_count_ = 0, burst_count_ = 0, effect_count_ = 0;
    EntityId next_id_ = 1;
    std::int64_t step_ = 0;
};

}  // namespace simcore
