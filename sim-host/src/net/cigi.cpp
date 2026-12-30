#include "simnet/cigi.h"

#include <algorithm>
#include <cmath>

namespace simnet::cigi {
namespace {

constexpr unsigned kMajor = 3, kMinor = 3, kOrderMark = 0x8000;
constexpr double kTick = 1e-5;  // s

enum Opcode {
    kIgControl = 1, kEntityControl = 2, kComponentControl = 4, kRateControl = 8, kCelestial = 9, kAtmosphere = 10,
    kRegion = 11, kWeather = 12, kViewControl = 16, kViewDefinition = 18, kStartOfFrame = 101,
};

// Karşı uç küçük uçluysa çok baytlı alanlar tersinden okunur.
class Fields {
public:
    Fields(std::span<const std::uint8_t> data, bool little) : data_(data), little_(little) {}
    unsigned U8(std::size_t at) const { return data_[at]; }
    unsigned U16(std::size_t at) const { return static_cast<unsigned>(Get(at, 2)); }
    std::uint32_t U32(std::size_t at) const { return static_cast<std::uint32_t>(Get(at, 4)); }
    double F32(std::size_t at) const { return Real(std::bit_cast<float>(U32(at))); }
    double F64(std::size_t at) const { return Real(std::bit_cast<double>(Get(at, 8))); }

private:
    static double Real(double value) { return std::isfinite(value) ? value : 0; }
    std::uint64_t Get(std::size_t at, std::size_t size) const {
        std::uint64_t value = 0;
        for (std::size_t i = 0; i < size; ++i) value = value << 8 | data_[at + (little_ ? size - 1 - i : i)];
        return value;
    }
    std::span<const std::uint8_t> data_;
    bool little_;
};

std::uint32_t Ticks(double seconds) { return static_cast<std::uint32_t>(static_cast<std::uint64_t>(std::llround(std::max(seconds, 0.0) / kTick))); }
unsigned Bit(bool on, int at) { return on ? 1u << at : 0u; }

struct Encoder {
    Writer& w;

    void Head(Opcode code, unsigned size) const {
        w.U8(code);
        w.U8(size);
    }
    void F32s(std::initializer_list<double> values) const {
        for (const double v : values) w.F32(v);
    }

    void operator()(const IgControl& p) const {
        Head(kIgControl, 24);
        w.U8(kMajor);
        w.U8(p.database);
        w.U8(static_cast<unsigned>(p.mode) | Bit(true, 2) | Bit(p.smoothing, 3) | kMinor << 4);
        w.U8(0);
        w.U16(kOrderMark);
        w.U32(p.frame);
        w.U32(Ticks(p.time));
        w.U32(p.last_ig_frame);
        w.U32(0);
    }
    void operator()(const StartOfFrame& p) const {
        Head(kStartOfFrame, 24);
        w.U8(kMajor);
        w.U8(p.database);
        w.U8(p.status);
        w.U8(static_cast<unsigned>(p.mode) | Bit(true, 2) | kMinor << 4);
        w.U16(kOrderMark);
        w.U32(p.frame);
        w.U32(Ticks(p.time));
        w.U32(p.last_host_frame);
        w.U32(0);
    }
    void operator()(const EntityControl& p) const {
        Head(kEntityControl, 48);
        w.U16(p.entity);
        w.U8(static_cast<unsigned>(p.state) | Bit(p.attached, 2) | static_cast<unsigned>(p.clamp) << 5);
        w.U8(0);
        w.U8(255);  // saydamsız
        w.U8(0);
        w.U16(p.type);
        w.U16(p.parent);
        F32s({p.roll, p.pitch, p.yaw});
        w.F64(p.latitude);
        w.F64(p.longitude);
        w.F64(p.altitude);
    }
    void operator()(const RateControl& p) const {
        Head(kRateControl, 32);
        w.U16(p.entity);
        w.U8(0);
        w.U8(0);  // varlığın kendisi, dünya ekseni
        w.U16(0);
        w.U16(0);
        F32s({p.north, p.east, p.down, p.roll, p.pitch, p.yaw});
    }
    void operator()(const ComponentControl& p) const {
        Head(kComponentControl, 32);
        w.U16(p.component);
        w.U16(p.instance);
        w.U8(static_cast<unsigned>(p.kind));
        w.U8(p.state);
        for (const float v : p.data) w.F32(v);
    }
    void operator()(const CelestialControl& p) const {
        Head(kCelestial, 16);
        w.U8(p.hour);
        w.U8(p.minute);
        w.U8(Bit(p.ephemeris, 0) | Bit(p.sun, 1) | Bit(p.moon, 2) | Bit(p.stars, 3) | Bit(true, 4));
        w.Zeros(3);
        w.U32(static_cast<std::uint32_t>(p.month * 1000000 + p.day * 10000 + p.year));
        w.F32(p.stars ? 100 : 0);
    }
    void operator()(const AtmosphereControl& p) const {
        Head(kAtmosphere, 32);
        w.U8(1);
        w.U8(static_cast<unsigned>(std::clamp(p.humidity, 0.0, 100.0)));
        F32s({p.temperature, p.visibility, p.wind_speed, p.wind_vertical, p.wind_from, p.pressure});
        w.U32(0);
    }
    void operator()(const WeatherControl& p) const {
        Head(kWeather, 56);
        w.U16(p.region);
        w.U8(p.layer);
        w.U8(30);
        w.U8(Bit(p.enabled, 0) | Bit(p.lightning, 3) | static_cast<unsigned>(p.cloud_type & 15) << 4);
        w.U8(static_cast<unsigned>(p.scope) | static_cast<unsigned>(std::clamp(p.severity, 0, 5)) << 2);
        F32s({p.temperature, p.visibility, 0, p.coverage, p.base, p.thickness, p.transition, p.wind_speed, p.wind_vertical, p.wind_from, p.pressure, 0});
    }
    void operator()(const EnvironmentalRegion& p) const {
        Head(kRegion, 48);
        w.U16(p.region);
        w.U8(p.active ? 1 : 0);
        w.Zeros(3);
        w.F64(p.latitude);
        w.F64(p.longitude);
        F32s({p.size_x, p.size_y, p.corner_radius, p.rotation, p.transition});
        w.U32(0);
    }
    void operator()(const ViewControl& p) const {
        Head(kViewControl, 32);
        w.U16(p.view);
        w.U8(0);
        w.U8(0x3f);  // altı serbestlik de geçerli
        w.U16(p.entity);
        F32s({p.x, p.y, p.z, p.roll, p.pitch, p.yaw});
    }
    void operator()(const ViewDefinition& p) const {
        Head(kViewDefinition, 32);
        w.U16(p.view);
        w.U8(0);
        w.U8(0x3f);
        w.U8(0);
        w.U8(0);
        F32s({p.near_plane, p.far_plane, p.left, p.right, p.top, p.bottom});
    }
};

// Paketin beklenen boyu; tanınmayanda 0.
std::size_t SizeOf(unsigned opcode) {
    switch (opcode) {
        case kIgControl: case kStartOfFrame: return 24;
        case kEntityControl: case kRegion: return 48;
        case kComponentControl: case kRateControl: case kAtmosphere: case kViewControl: case kViewDefinition: return 32;
        case kCelestial: return 16;
        case kWeather: return 56;
        default: return 0;
    }
}

Packet Read(unsigned opcode, const Fields& f) {
    const auto id = [&](std::size_t at) { return static_cast<std::uint16_t>(f.U16(at)); };
    const auto mode = [&](std::size_t at) { return static_cast<IgMode>(std::min(f.U8(at) & 3u, 2u)); };
    switch (opcode) {
        case kIgControl: return IgControl{static_cast<std::int8_t>(f.U8(3)), mode(4), (f.U8(4) & 8) != 0, f.U32(8), f.U32(12) * kTick, f.U32(16)};
        case kStartOfFrame: return StartOfFrame{static_cast<std::int8_t>(f.U8(3)), static_cast<int>(f.U8(4)), mode(5), f.U32(8), f.U32(12) * kTick, f.U32(16)};
        case kEntityControl: {
            EntityControl p;
            p.entity = id(2);
            p.state = static_cast<EntityState>(std::min(f.U8(4) & 3u, 2u));
            p.attached = (f.U8(4) & 4) != 0;
            p.clamp = static_cast<Clamp>(std::min(f.U8(4) >> 5 & 3u, 2u));
            p.type = id(8);
            p.parent = id(10);
            p.roll = f.F32(12), p.pitch = f.F32(16), p.yaw = f.F32(20);
            p.latitude = f.F64(24), p.longitude = f.F64(32), p.altitude = f.F64(40);
            return p;
        }
        case kRateControl: return RateControl{id(2), f.F32(8), f.F32(12), f.F32(16), f.F32(20), f.F32(24), f.F32(28)};
        case kComponentControl: {
            ComponentControl p{id(2), id(4), static_cast<ComponentClass>(f.U8(6) & 63), static_cast<std::uint8_t>(f.U8(7)), {}};
            for (std::size_t i = 0; i < 6; ++i) p.data[i] = static_cast<float>(f.F32(8 + 4 * i));
            return p;
        }
        case kCelestial: {
            const std::uint32_t date = f.U32(8);
            const unsigned on = f.U8(4);
            return CelestialControl{static_cast<int>(f.U8(2)), static_cast<int>(f.U8(3)), static_cast<int>(date % 10000), static_cast<int>(date / 1000000),
                                    static_cast<int>(date / 10000 % 100), (on & 1) != 0, (on & 2) != 0, (on & 4) != 0, (on & 8) != 0};
        }
        case kAtmosphere: return AtmosphereControl{static_cast<double>(f.U8(3)), f.F32(4), f.F32(8), f.F32(12), f.F32(16), f.F32(20), f.F32(24)};
        case kWeather: {
            WeatherControl p;
            p.region = id(2);
            p.layer = static_cast<int>(f.U8(4));
            p.enabled = (f.U8(6) & 1) != 0, p.lightning = (f.U8(6) & 8) != 0;
            p.cloud_type = static_cast<int>(f.U8(6) >> 4);
            p.scope = static_cast<WeatherScope>(std::min(f.U8(7) & 3u, 2u));
            p.severity = static_cast<int>(f.U8(7) >> 2 & 7);
            p.temperature = f.F32(8), p.visibility = f.F32(12), p.coverage = f.F32(20);
            p.base = f.F32(24), p.thickness = f.F32(28), p.transition = f.F32(32);
            p.wind_speed = f.F32(36), p.wind_vertical = f.F32(40), p.wind_from = f.F32(44), p.pressure = f.F32(48);
            return p;
        }
        case kRegion: return EnvironmentalRegion{id(2), (f.U8(4) & 3) == 1, f.F64(8), f.F64(16), f.F32(24), f.F32(28), f.F32(32), f.F32(36), f.F32(40)};
        case kViewControl: return ViewControl{id(2), id(6), f.F32(8), f.F32(12), f.F32(16), f.F32(20), f.F32(24), f.F32(28)};
        default: return ViewDefinition{id(2), f.F32(8), f.F32(12), f.F32(16), f.F32(20), f.F32(24), f.F32(28)};
    }
}

}  // namespace

void Append(Bytes& message, const Packet& packet) {
    Writer w(message);
    std::visit(Encoder{w}, packet);
}

std::vector<Packet> Decode(std::span<const std::uint8_t> message) {
    std::vector<Packet> out;
    if (message.size() < 24 || (message[0] != kIgControl && message[0] != kStartOfFrame) || message[1] != 24 || message[2] != kMajor) return out;
    const bool little = message[6] == 0 && message[7] == 0x80;
    for (std::size_t at = 0; at + 2 <= message.size();) {
        const unsigned opcode = message[at];
        const std::size_t size = message[at + 1];
        if (size < 8 || size % 8 != 0 || at + size > message.size()) break;
        if (SizeOf(opcode) == size) out.push_back(Read(opcode, Fields(message.subspan(at, size), little)));
        at += size;
    }
    return out;
}

}  // namespace simnet::cigi
