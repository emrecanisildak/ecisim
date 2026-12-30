// Mürettebatın ışık alışkanlığı: hava kararınca farlar ve kokpit ışığı açılır, inişte ve kalkışta iniş farı yanar,
// motor durunca çakar ışık söner. Yalnızca durum değişince komut verir; arada elle yapılan seçime karışmaz.
#pragma once

#include <map>
#include <string>

#include "simcore/geo.h"
#include "simcore/world.h"

namespace simcore {

struct Clock {
    int year = 2026, month = 6, day = 21;
    double hour = 12;  // yerel, 0-24
};

// Güneşin ufuktan yüksekliği, derece. Zaman denklemi atlanır; hata birkaç dakikalık yoldur.
double SunHeight(const Geodetic& at, const Clock& local, double time_zone);

class CrewLights {
public:
    // flying: uçağın iniş ve taksi farlarını da mürettebat yönetir; elle uçulan araçta yalnızca karanlığa uyulur.
    void Tend(World& world, EntityId id, double sun_height, bool flying);
    void Forget(EntityId id) { asked_.erase(id); }

private:
    std::map<EntityId, std::map<std::string, std::string>> asked_;  // anahtar -> son istenen konum
};

}  // namespace simcore
