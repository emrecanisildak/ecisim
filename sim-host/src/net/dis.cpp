#include "simnet/dis.h"

#include <algorithm>
#include <cmath>

namespace simnet {
namespace {

using simcore::Mat3;
using simcore::Quat;
using simcore::Vec3;

constexpr int kVersion = 7;
constexpr std::size_t kHeaderSize = 12;
enum PduType { kEntityState = 1, kStartResume = 13, kStopFreeze = 14 };
enum Family { kEntityFamily = 1, kManagementFamily = 5 };

void Write(Writer& w, const DisEntityId& id) {
    w.U16(id.site);
    w.U16(id.application);
    w.U16(id.entity);
}
DisEntityId ReadId(Reader& r) {
    DisEntityId id;
    id.site = static_cast<std::uint16_t>(r.U16());
    id.application = static_cast<std::uint16_t>(r.U16());
    id.entity = static_cast<std::uint16_t>(r.U16());
    return id;
}
void Write(Writer& w, const DisType& type) {
    w.U8(type[0]);
    w.U8(type[1]);
    w.U16(type[2]);
    for (int i = 3; i < 7; ++i) w.U8(type[i]);
}
void WriteF32(Writer& w, const Vec3& v) {
    w.F32(v.x);
    w.F32(v.y);
    w.F32(v.z);
}
Vec3 ReadF32(Reader& r) {
    const double x = r.F32(), y = r.F32(), z = r.F32();
    return {x, y, z};
}

int TypeOf(const DisPacket& packet) {
    static constexpr int kTypes[] = {kEntityState, kStartResume, kStopFreeze};
    return kTypes[packet.body.index()];
}

void Body(Writer& w, const DisEntityState& s) {
    Write(w, s.id);
    w.U8(static_cast<unsigned>(s.force));
    w.U8(0);  // değişken parça sayısı
    Write(w, s.type);
    Write(w, s.type);  // karşı tarafa görünen tür
    WriteF32(w, s.velocity);
    w.F64(s.location.x);
    w.F64(s.location.y);
    w.F64(s.location.z);
    w.F32(s.psi);
    w.F32(s.theta);
    w.F32(s.phi);
    w.U32(s.appearance);
    w.U8(s.dead_reckoning);
    w.Zeros(15);
    WriteF32(w, s.acceleration);
    WriteF32(w, s.angular_velocity);
    w.U8(1);  // ASCII
    w.Text(s.marking, 11);
    w.U32(0);  // yetenekler
}
void Body(Writer& w, const DisStart& s) {
    Write(w, s.from);
    Write(w, s.to);
    w.Zeros(16);  // gerçek ve simülasyon zamanı: hemen
    w.U32(s.request);
}
void Body(Writer& w, const DisStop& s) {
    Write(w, s.from);
    Write(w, s.to);
    w.Zeros(8);
    w.U8(s.reason);
    w.U8(0);
    w.U16(0);
    w.U32(s.request);
}

DisEntityState ReadState(Reader& r) {
    DisEntityState s;
    s.id = ReadId(r);
    s.force = static_cast<DisForce>(std::min(r.U8(), 3u));
    r.U8();
    for (int i = 0; i < 7; ++i) s.type[i] = static_cast<int>(i == 2 ? r.U16() : r.U8());
    r.Skip(8);
    s.velocity = ReadF32(r);
    s.location.x = r.F64();
    s.location.y = r.F64();
    s.location.z = r.F64();
    s.psi = r.F32();
    s.theta = r.F32();
    s.phi = r.F32();
    s.appearance = r.U32();
    s.dead_reckoning = static_cast<int>(r.U8());
    r.Skip(15);
    s.acceleration = ReadF32(r);
    s.angular_velocity = ReadF32(r);
    r.U8();
    for (int i = 0; i < 11; ++i)
        if (const unsigned c = r.U8(); c != 0 && s.marking.size() == static_cast<std::size_t>(i)) s.marking.push_back(static_cast<char>(c));
    r.Skip(4);
    return s;
}

// DIS gövde ekseni ileri, sağ, aşağıdır; çekirdeğinki ileri, sol, yukarı.
Mat3 FlipBody(Mat3 r) {
    for (auto& row : r.m) {
        row[1] = -row[1];
        row[2] = -row[2];
    }
    return r;
}

bool Finite(const DisEntityState& s) {
    for (const double v : {s.velocity.x, s.velocity.y, s.velocity.z, s.location.x, s.location.y, s.location.z, s.psi, s.theta, s.phi, s.acceleration.x,
                           s.acceleration.y, s.acceleration.z, s.angular_velocity.x, s.angular_velocity.y, s.angular_velocity.z})
        if (!std::isfinite(v)) return false;
    return simcore::Norm(s.location) > 6.0e6 && simcore::Norm(s.location) < 5.0e7;  // yeryüzü ile yörünge arası
}

}  // namespace

std::uint32_t DisTimestamp(double seconds_past_hour, bool absolute) {
    const double share = std::fmod(std::max(seconds_past_hour, 0.0), 3600.0) / 3600.0;
    return static_cast<std::uint32_t>(share * 2147483648.0) << 1 | (absolute ? 1u : 0u);
}

Bytes Encode(const DisPacket& packet) {
    Bytes out;
    Writer w(out);
    const int type = TypeOf(packet);
    w.U8(kVersion);
    w.U8(packet.exercise);
    w.U8(type);
    w.U8(type == kEntityState ? kEntityFamily : kManagementFamily);
    w.U32(packet.timestamp);
    w.U16(0);  // uzunluk sonda yazılır
    w.U16(0);
    std::visit([&](const auto& body) { Body(w, body); }, packet.body);
    w.PatchU16(8, static_cast<unsigned>(out.size()));
    return out;
}

std::optional<DisPacket> DecodeDis(std::span<const std::uint8_t> data) {
    Reader head(data);
    const unsigned version = head.U8();
    DisPacket packet;
    packet.exercise = static_cast<int>(head.U8());
    const unsigned type = head.U8();
    head.U8();
    packet.timestamp = head.U32();
    const std::size_t length = head.U16();
    // Eski sürümlerde (5, 6) bu paketlerin düzeni aynıdır.
    if (version < 5 || version > 7 || length < kHeaderSize || length > data.size()) return std::nullopt;
    Reader r(data.subspan(kHeaderSize, length - kHeaderSize));
    if (type == kEntityState) {
        const DisEntityState state = ReadState(r);
        if (!r.Ok() || !Finite(state)) return std::nullopt;
        packet.body = state;
    } else if (type == kStartResume) {
        DisStart start{ReadId(r), ReadId(r), 0};
        r.Skip(16);
        start.request = r.U32();
        packet.body = start;
    } else if (type == kStopFreeze) {
        DisStop stop{ReadId(r), ReadId(r), 0, 0};
        r.Skip(8);
        stop.reason = static_cast<int>(r.U8());
        r.Skip(3);
        stop.request = r.U32();
        packet.body = stop;
    } else {
        return std::nullopt;
    }
    return r.Ok() ? std::optional(packet) : std::nullopt;
}

void ToDisAngles(const Quat& orientation, const Mat3& to_ecef, double& psi, double& theta, double& phi) {
    const Mat3 r = FlipBody(to_ecef * orientation.ToMatrix());  // sütunlar: ileri, sağ, aşağı
    theta = -std::asin(std::clamp(r.m[2][0], -1.0, 1.0));
    psi = std::atan2(r.m[1][0], r.m[0][0]);
    phi = std::atan2(r.m[2][1], r.m[2][2]);
}

Quat FromDisAngles(double psi, double theta, double phi, const Mat3& to_ecef) {
    const double cs = std::cos(psi), ss = std::sin(psi), ct = std::cos(theta), st = std::sin(theta), cp = std::cos(phi), sp = std::sin(phi);
    Mat3 r;
    r.m[0] = {ct * cs, sp * st * cs - cp * ss, cp * st * cs + sp * ss};
    r.m[1] = {ct * ss, sp * st * ss + cp * cs, cp * st * ss - sp * cs};
    r.m[2] = {-st, sp * ct, cp * ct};
    return Quat::FromMatrix(to_ecef.Transposed() * FlipBody(r));
}

}  // namespace simnet
