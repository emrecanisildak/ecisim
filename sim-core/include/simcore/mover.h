// Görev katmanının eli: her tür varlığı aynı istekle (yön, hız, yükseklik) sürer. Yalnızca kullanıcının da elinde olan
// kumandaları kullanır, konuma dokunmaz; bu yüzden varlık istenen yola kendi fiziğinin izin verdiği kadar uyar.
#pragma once

#include <memory>
#include <string>

#include "simcore/world.h"

namespace simcore {

struct Wish {
    double course = 0;    // °, dünya; gidiş yönü
    double speed = 0;     // m/s; sabit kanatta hava hızı, öbürlerinde yere göre
    double altitude = 0;  // m, dünya z; yerde gidenlerde okunmaz
    double within = 0;    // m; yere değenler bu yöne bu kadar yolda döner
    double load = 0;      // g; 0 olağan dönüş, artarsa sert dönüş (yalnızca sabit kanat)
    bool reverse = false;  // course yönüne geri geri gider; yalnızca kara aracında
};

// Türün yapabildikleri. Veride yazılı olmayanlar türün fiziğinden ölçülür.
struct Reach {
    double slowest = 0, cruise = 0, fastest = 0;  // m/s
    double climb = 0;       // m/s, olağan tırmanış
    double clearance = 0;   // m, araziden kaçınma payı
    double look = 0;        // s, yol izlerken öne bakılan süre
    double load = 1;        // g, sert dönüşte
    double half_width = 0.4;  // m, kayanın yanından geçerken; römorklu araçta köşeyi kesme payıyla
    double nose = 0, tail = 0;  // m, konumundan ön ve arka aksa
    double turn = 0;          // m, yerde en dar dönüş
    double turn_rate = 1;     // rad/s, yerde
    bool flies = false;     // yüksekliği vardır
    bool stops = false;     // havada veya yerde durabilir
    bool roads = false;     // tekerlek veya palet: dönemeçte yavaşlar

    double TurnRadius(double speed) const;  // m, olağan dönüş
};

class Mover {
public:
    virtual ~Mover() = default;
    static std::unique_ptr<Mover> For(World& world, EntityId id);  // aileye göre

    const Reach& Can() const { return reach_; }
    virtual void Move(const Wish& wish, double dt) = 0;
    // Bu noktada, bu yükseklikte bekler. Duramayan türde çağrılmaz.
    virtual void Hold(const Vec3& point, double course, double dt) = 0;
    // Yerden kesilir; bitince true. Uçmayanlarda hemen biter.
    virtual bool TakeOff(double height, double dt);
    // Bulunduğu yere iner; bitince true. Sabit kanat bunu yapamaz, ona pist gerekir.
    virtual bool Land(double dt);

protected:
    Mover(World& world, EntityId id) : world_(world), id_(id) {}
    Entity& Self() const { return world_.Get(id_); }
    double Above() const;   // m, zeminden
    double Course() const;  // °, gidiş yönü; duruyorsa burun yönü
    bool Has(const std::string& control) const;

    World& world_;
    EntityId id_;
    Reach reach_;
};

// Sabit kanadın piste inişi. Uçuş bilgisayarı olan insansız araç kendi inişini, öbürleri aşağıdaki kanunları kullanır.
struct Runway {
    Vec3 threshold;             // eşik, zeminde
    double heading = 0;         // °, dünya
    double length = 0, width = 0;  // m
};

class WingMover : public Mover {
public:
    // Pistin eşiğine en çok bu kadar uzakta süzülüşe girer. m
    double FinalLength() const { return final_; }
    virtual bool TakeOffFrom(const Runway& runway, double height, double dt) = 0;
    // Pist doğrultusuna girmiş uçağı indirir; bitince true.
    virtual bool LandOn(const Runway& runway, double dt) = 0;

protected:
    using Mover::Mover;
    double final_ = 0;
};

}  // namespace simcore
