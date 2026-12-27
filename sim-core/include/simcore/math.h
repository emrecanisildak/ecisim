// Vektör, matris ve dördey. Eksenler (Design.md 3.6):
//   dünya: x kuzey, y batı, z yukarı    gövde: x ileri, y sol, z yukarı
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <numbers>
#include <vector>

namespace simcore {

inline constexpr double kPi = std::numbers::pi;
inline constexpr double kGravity = 9.80665;

inline double DegToRad(double degrees) { return degrees * kPi / 180.0; }
inline double RadToDeg(double radians) { return radians * 180.0 / kPi; }

struct Vec3 {
    double x = 0, y = 0, z = 0;

    Vec3& operator+=(const Vec3& o) { x += o.x; y += o.y; z += o.z; return *this; }
    Vec3& operator-=(const Vec3& o) { x -= o.x; y -= o.y; z -= o.z; return *this; }
};

inline Vec3 operator+(Vec3 a, const Vec3& b) { return a += b; }
inline Vec3 operator-(Vec3 a, const Vec3& b) { return a -= b; }
inline Vec3 operator-(const Vec3& a) { return {-a.x, -a.y, -a.z}; }
inline Vec3 operator*(const Vec3& a, double s) { return {a.x * s, a.y * s, a.z * s}; }
inline Vec3 operator*(double s, const Vec3& a) { return a * s; }
inline double Dot(const Vec3& a, const Vec3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline Vec3 Cross(const Vec3& a, const Vec3& b) {
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
inline double Norm(const Vec3& a) { return std::sqrt(Dot(a, a)); }
inline Vec3 Normalized(const Vec3& a) {
    const double n = Norm(a);
    return n > 0 ? a * (1.0 / n) : Vec3{};
}

struct Mat3 {
    std::array<std::array<double, 3>, 3> m{};

    static Mat3 Diagonal(double a, double b, double c) {
        Mat3 r;
        r.m[0][0] = a; r.m[1][1] = b; r.m[2][2] = c;
        return r;
    }
    Mat3& operator+=(const Mat3& o) {
        for (int i = 0; i < 3; ++i)
            for (int j = 0; j < 3; ++j) m[i][j] += o.m[i][j];
        return *this;
    }
    Mat3 Transposed() const {
        Mat3 r;
        for (int i = 0; i < 3; ++i)
            for (int j = 0; j < 3; ++j) r.m[i][j] = m[j][i];
        return r;
    }
    Mat3 Inverted() const;
};

inline Mat3 operator+(Mat3 a, const Mat3& b) { return a += b; }
inline Mat3 operator*(const Mat3& a, double s) {
    Mat3 r = a;
    for (auto& row : r.m)
        for (double& v : row) v *= s;
    return r;
}
inline Vec3 operator*(const Mat3& a, const Vec3& v) {
    return {a.m[0][0] * v.x + a.m[0][1] * v.y + a.m[0][2] * v.z,
            a.m[1][0] * v.x + a.m[1][1] * v.y + a.m[1][2] * v.z,
            a.m[2][0] * v.x + a.m[2][1] * v.y + a.m[2][2] * v.z};
}

inline Mat3 operator*(const Mat3& a, const Mat3& b) {
    Mat3 r;
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j) r.m[i][j] = a.m[i][0] * b.m[0][j] + a.m[i][1] * b.m[1][j] + a.m[i][2] * b.m[2][j];
    return r;
}

inline Mat3 Mat3::Inverted() const {
    const auto& a = m;
    const double c00 = a[1][1] * a[2][2] - a[1][2] * a[2][1];
    const double c01 = a[1][2] * a[2][0] - a[1][0] * a[2][2];
    const double c02 = a[1][0] * a[2][1] - a[1][1] * a[2][0];
    const double inv = 1.0 / (a[0][0] * c00 + a[0][1] * c01 + a[0][2] * c02);
    Mat3 r;
    r.m[0] = {c00 * inv, (a[0][2] * a[2][1] - a[0][1] * a[2][2]) * inv, (a[0][1] * a[1][2] - a[0][2] * a[1][1]) * inv};
    r.m[1] = {c01 * inv, (a[0][0] * a[2][2] - a[0][2] * a[2][0]) * inv, (a[0][2] * a[1][0] - a[0][0] * a[1][2]) * inv};
    r.m[2] = {c02 * inv, (a[0][1] * a[2][0] - a[0][0] * a[2][1]) * inv, (a[0][0] * a[1][1] - a[0][1] * a[1][0]) * inv};
    return r;
}

// m kütleli noktanın başlangıç noktasına göre atalet tensörü.
inline Mat3 PointInertia(double mass, const Vec3& r) {
    Mat3 i;
    i.m[0] = {mass * (r.y * r.y + r.z * r.z), -mass * r.x * r.y, -mass * r.x * r.z};
    i.m[1] = {-mass * r.x * r.y, mass * (r.x * r.x + r.z * r.z), -mass * r.y * r.z};
    i.m[2] = {-mass * r.x * r.z, -mass * r.y * r.z, mass * (r.x * r.x + r.y * r.y)};
    return i;
}

// Gövdeden dünyaya dönüş.
struct Quat {
    double w = 1, x = 0, y = 0, z = 0;

    static Quat FromMatrix(const Mat3& r);
    Mat3 ToMatrix() const {
        Mat3 r;
        r.m[0] = {1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)};
        r.m[1] = {2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)};
        r.m[2] = {2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)};
        return r;
    }
    // Gövde eksenindeki açısal hızla dt kadar döndürür.
    void Integrate(const Vec3& body_rate, double dt) {
        const double angle = Norm(body_rate) * dt;
        const double half = 0.5 * angle;
        const double s = angle > 1e-12 ? std::sin(half) / angle * dt : 0.5 * dt;
        const Quat d{std::cos(half), body_rate.x * s, body_rate.y * s, body_rate.z * s};
        const Quat q = *this;
        w = q.w * d.w - q.x * d.x - q.y * d.y - q.z * d.z;
        x = q.w * d.x + q.x * d.w + q.y * d.z - q.z * d.y;
        y = q.w * d.y - q.x * d.z + q.y * d.w + q.z * d.x;
        z = q.w * d.z + q.x * d.y - q.y * d.x + q.z * d.w;
        const double n = 1.0 / std::sqrt(w * w + x * x + y * y + z * z);
        w *= n; x *= n; y *= n; z *= n;
    }
};

inline Quat Quat::FromMatrix(const Mat3& r) {
    const auto& m = r.m;
    Quat q;
    const double trace = m[0][0] + m[1][1] + m[2][2];
    if (trace > 0) {
        const double s = 2 * std::sqrt(1 + trace);
        q = {0.25 * s, (m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s};
    } else if (m[0][0] > m[1][1] && m[0][0] > m[2][2]) {
        const double s = 2 * std::sqrt(1 + m[0][0] - m[1][1] - m[2][2]);
        q = {(m[2][1] - m[1][2]) / s, 0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s};
    } else if (m[1][1] > m[2][2]) {
        const double s = 2 * std::sqrt(1 + m[1][1] - m[0][0] - m[2][2]);
        q = {(m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s};
    } else {
        const double s = 2 * std::sqrt(1 + m[2][2] - m[0][0] - m[1][1]);
        q = {(m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s};
    }
    return q;
}

// Yön kuzeyden saat yönünde derecedir, dünya y ekseni batıya bakar. up: gövdenin z ekseni.
inline Quat OrientationFrom(double heading_deg, const Vec3& up) {
    const double h = DegToRad(heading_deg);
    const Vec3 flat{std::cos(h), -std::sin(h), 0};
    const Vec3 forward = Normalized(flat - up * Dot(flat, up));
    const Vec3 left = Cross(up, forward);
    Mat3 r;
    r.m[0] = {forward.x, left.x, up.x};
    r.m[1] = {forward.y, left.y, up.y};
    r.m[2] = {forward.z, left.z, up.z};
    return Quat::FromMatrix(r);
}

// İlk sütuna göre doğrusal ara değer; aralık dışında uç değer.
inline double Interpolate(const std::vector<std::vector<double>>& table, double x, std::size_t column = 1) {
    if (x <= table.front()[0]) return table.front()[column];
    if (x >= table.back()[0]) return table.back()[column];
    const auto upper = std::upper_bound(table.begin(), table.end(), x,
                                        [](double value, const std::vector<double>& row) { return value < row[0]; });
    const auto& b = *upper;
    const auto& a = *(upper - 1);
    return a[column] + (b[column] - a[column]) * (x - a[0]) / (b[0] - a[0]);
}

}  // namespace simcore
