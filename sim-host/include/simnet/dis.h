// DIS (IEEE 1278.1-2012, sürüm 7) paketleri: Entity State ve simülasyon yönetimi (Start/Resume, Stop/Freeze).
// Burada yalnızca baytlar vardır; neyin ne zaman yollanacağına DisGateway (gateway.h) karar verir.
#pragma once

#include <array>
#include <cstdint>
#include <optional>
#include <span>
#include <string>
#include <variant>

#include "simcore/geo.h"
#include "simnet/bytes.h"

namespace simnet {

struct DisEntityId {
    std::uint16_t site = 0, application = 0, entity = 0;
    auto operator<=>(const DisEntityId&) const = default;
};

// SISO-REF-010 sırası: tür, alan, ülke, kategori, alt kategori, özgül, ek.
using DisType = std::array<int, 7>;

enum class DisForce { Other = 0, Friendly = 1, Opposing = 2, Neutral = 3 };

struct DisEntityState {
    DisEntityId id;
    DisForce force = DisForce::Other;
    DisType type{};
    simcore::Vec3 velocity;           // ECEF, m/s
    simcore::Vec3 location;           // ECEF, m
    double psi = 0, theta = 0, phi = 0;  // rad, ECEF'e göre
    simcore::Vec3 acceleration;       // ölü kestirim için: ECEF, m/s²
    simcore::Vec3 angular_velocity;   // gövde ekseni (ileri, sağ, aşağı), rad/s
    int dead_reckoning = 4;           // 1 sabit, 2 DRM(F,P,W), 4 DRM(R,V,W)
    std::uint32_t appearance = 0;
    std::string marking;              // en çok 11 harf
};

struct DisStart {
    DisEntityId from, to;
    std::uint32_t request = 0;
};
struct DisStop {
    DisEntityId from, to;
    int reason = 0;  // 1 ara, 2 bitti
    std::uint32_t request = 0;
};

struct DisPacket {
    int exercise = 1;
    std::uint32_t timestamp = 0;
    std::variant<DisEntityState, DisStart, DisStop> body;
};

std::uint32_t DisTimestamp(double seconds_past_hour, bool absolute);  // birim: saat / 2^31
Bytes Encode(const DisPacket& packet);
std::optional<DisPacket> DecodeDis(std::span<const std::uint8_t> data);  // tanınmayan veya bozuk pakette boş

// Gövdeden (ileri, sol, yukarı) dünyaya dönüşün DIS Euler açıları ve tersi. to_ecef: GeoFrame::WorldToEcef.
void ToDisAngles(const simcore::Quat& orientation, const simcore::Mat3& to_ecef, double& psi, double& theta, double& phi);
simcore::Quat FromDisAngles(double psi, double theta, double phi, const simcore::Mat3& to_ecef);

}  // namespace simnet
