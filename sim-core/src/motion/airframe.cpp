#include "airframe.h"

#include <stdexcept>

namespace simcore {

HullModel::HullModel(const Definition& definition) : mass(definition.Number("mass_kg")), cg(definition.Vector("cg_m")) {
    const Vec3 inertia = definition.Vector("inertia_kgm2");
    const double xz = definition.Number("inertia_xz_kgm2");
    if (inertia.x + inertia.y < inertia.z || inertia.y + inertia.z < inertia.x || inertia.x + inertia.z < inertia.y)
        throw std::runtime_error("inertia_kgm2: bir eksenin ataleti diğer ikisinin toplamını aşamaz");
    if (xz * xz >= inertia.x * inertia.z) throw std::runtime_error("inertia_xz_kgm2: yatış ve sapma ataletine göre çok büyük");
    inertia_origin = Mat3::Diagonal(inertia.x, inertia.y, inertia.z);
    inertia_origin.m[0][2] = inertia_origin.m[2][0] = -xz;
    inertia_origin += PointInertia(mass, cg);

    if (!definition.Has("tanks")) return;
    for (const Json& item : definition.At("tanks")) {
        tanks.push_back({item.at("name"), Definition::ToVec3(item.at("at_m")), Definition::ToVec3(item.at("size_m")), item.at("capacity_kg")});
        fuel_capacity += tanks.back().capacity;
    }
}

MassProperties HullModel::With(const Contributions& extra, double fuel) const {
    double total = extra.mass + mass;
    Vec3 moment = extra.mass_moment + cg * mass;
    Mat3 inertia = extra.inertia + inertia_origin;
    for (const TankModel& tank : tanks) {
        const double part = fuel * tank.capacity / fuel_capacity;
        total += part;
        moment += tank.position * part;
        const Vec3 s{tank.size.x * tank.size.x, tank.size.y * tank.size.y, tank.size.z * tank.size.z};
        inertia += PointInertia(part, tank.position) + Mat3::Diagonal(s.y + s.z, s.x + s.z, s.x + s.y) * (part / 12);
    }
    MassProperties out;
    out.mass = total;
    out.cg = moment * (1 / total);
    out.inertia = inertia + PointInertia(total, out.cg) * -1.0;
    return out;
}

// Yaylar ağırlığı ağırlık merkezinde dengeler: kuvvet ve moment için iki doğrusal denklem.
GroundRest RestOn(const std::vector<ContactModel>& contacts, const MassProperties& mass) {
    double k = 0, kx = 0, kxx = 0, kz = 0, kxz = 0;
    for (const ContactModel& c : contacts) {
        k += c.stiffness;
        kx += c.stiffness * c.contact.x;
        kxx += c.stiffness * c.contact.x * c.contact.x;
        kz += c.stiffness * c.contact.z;
        kxz += c.stiffness * c.contact.x * c.contact.z;
    }
    // Çökme = -(h + z + θ·x). Σk·çökme = W, Σk·x·çökme = W·x_cg.
    const double weight = mass.mass * kGravity;
    const double a = -weight - kz, b = -weight * mass.cg.x - kxz, det = k * kxx - kx * kx;
    if (det <= 1e-6 * k * kxx) return {a / k, 0};
    return {(a * kxx - b * kx) / det, (k * b - kx * a) / det};
}

Quat Pitched(const Mat3& level, double angle) {
    const double c = std::cos(angle), s = std::sin(angle);
    Mat3 r;
    for (int i = 0; i < 3; ++i) {
        r.m[i][0] = c * level.m[i][0] + s * level.m[i][2];
        r.m[i][1] = level.m[i][1];
        r.m[i][2] = c * level.m[i][2] - s * level.m[i][0];
    }
    return Quat::FromMatrix(r);
}

}  // namespace simcore
