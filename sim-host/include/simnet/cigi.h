// CIGI 3.3: simülasyon sunucusu (host) ile görüntü üretici (IG) arasındaki paketler. Büyük uçlu yazılır, okurken
// bayt sırası IG Control ve Start of Frame içindeki işaretten anlaşılır. Kodlayıcıyı iki uç da kullanır.
//
// Standart paketler her IG'ye yeter: konum, hava, zaman, bakış. Kendi IG'miz ek olarak varlığın durum paketindeki
// değerleri (iniş takımı, kumanda yüzeyi, ışık...) Component Control ile alır; bileşen numarası değerin adının kodudur.
#pragma once

#include <cstdint>
#include <span>
#include <string_view>
#include <variant>
#include <vector>

#include "simnet/bytes.h"

namespace simnet::cigi {

enum class IgMode { Standby = 0, Operate = 1, Debug = 2 };

struct IgControl {
    int database = 0;
    IgMode mode = IgMode::Operate;
    bool smoothing = true;             // IG ara değer hesaplayabilir
    std::uint32_t frame = 0;
    double time = 0;                   // s; ağda 10 µs
    std::uint32_t last_ig_frame = 0;
};

struct StartOfFrame {
    int database = 0, status = 0;
    IgMode mode = IgMode::Operate;
    std::uint32_t frame = 0;
    double time = 0;
    std::uint32_t last_host_frame = 0;
};

enum class EntityState { Standby = 0, Active = 1, Destroyed = 2 };
enum class Clamp { None = 0, NonConformal = 1, Conformal = 2 };

struct EntityControl {
    std::uint16_t entity = 0;          // 0 kendi aracımız
    EntityState state = EntityState::Active;
    bool attached = false;
    Clamp clamp = Clamp::None;
    std::uint16_t type = 0;            // CodeOf(tür adı)
    std::uint16_t parent = 0;
    double roll = 0, pitch = 0, yaw = 0;             // °, gerçek kuzeye göre
    double latitude = 0, longitude = 0, altitude = 0;  // °, m; bağlıysa üst varlığa göre x, y, z (m)
};

struct RateControl {
    std::uint16_t entity = 0;
    double north = 0, east = 0, down = 0;  // m/s
    double roll = 0, pitch = 0, yaw = 0;   // °/s
};

enum class ComponentClass { Entity = 0, View = 1, ViewGroup = 2, Sensor = 3, Terrain = 7, System = 13 };

struct ComponentControl {
    std::uint16_t component = 0, instance = 0;  // instance: varlık numarası
    ComponentClass kind = ComponentClass::Entity;
    std::uint8_t state = 0;
    float data[6] = {};                         // ilk kelime değerin kendisidir
};

struct CelestialControl {
    int hour = 12, minute = 0, year = 2026, month = 6, day = 21;  // UTC
    bool ephemeris = true, sun = true, moon = true, stars = true;
};

struct AtmosphereControl {
    double humidity = 30, temperature = 15;             // %, °C
    double visibility = 40000;                          // m
    double wind_speed = 0, wind_vertical = 0, wind_from = 0;  // m/s, °
    double pressure = 1013.25;                          // hPa
};

enum class WeatherScope { Global = 0, Regional = 1, Entity = 2 };
enum WeatherLayer { kGroundFog = 0, kCloudLayer1 = 1, kCloudLayer2 = 2, kCloudLayer3 = 3, kRain = 4, kSnow = 5 };

struct WeatherControl {
    std::uint16_t region = 0;
    int layer = kCloudLayer1;
    bool enabled = false, lightning = false;
    int cloud_type = 6;                                 // 6 kümülüs, 8 nimbostratüs, 9 stratüs
    WeatherScope scope = WeatherScope::Global;
    int severity = 0;                                   // 0-5
    double temperature = 15, visibility = 40000, coverage = 0;  // °C, m, %
    double base = 1500, thickness = 1000, transition = 100;     // m
    double wind_speed = 0, wind_vertical = 0, wind_from = 0, pressure = 1013.25;
};

struct EnvironmentalRegion {
    std::uint16_t region = 0;
    bool active = true;
    double latitude = 0, longitude = 0;
    double size_x = 0, size_y = 0, corner_radius = 0, rotation = 0, transition = 0;  // m, °
};

struct ViewControl {
    std::uint16_t view = 0, entity = 0;
    double x = 0, y = 0, z = 0;             // m, varlığın ekseninde: ileri, sağ, aşağı
    double roll = 0, pitch = 0, yaw = 0;    // °
};

struct ViewDefinition {
    std::uint16_t view = 0;
    double near_plane = 0.1, far_plane = 200000;
    double left = -30, right = 30, top = 17.5, bottom = -17.5;  // °
};

using Packet = std::variant<IgControl, StartOfFrame, EntityControl, RateControl, ComponentControl, CelestialControl, AtmosphereControl,
                            WeatherControl, EnvironmentalRegion, ViewControl, ViewDefinition>;

// Bir UDP iletisi. İlk paket host'ta IG Control, IG'de Start of Frame olmalıdır.
void Append(Bytes& message, const Packet& packet);
// Tanınmayan paketler atlanır. İletinin başı bozuksa boş döner; ortasında bozulursa o noktaya kadar okunanlar gelir.
std::vector<Packet> Decode(std::span<const std::uint8_t> message);

}  // namespace simnet::cigi
