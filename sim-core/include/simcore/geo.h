// Coğrafi konum (WGS84) ile simülasyon dünyası arasındaki çevrim. Dünya düzlemi enlemesine Merkatör izdüşümüdür:
// açıları korur, bölge ölçeğinde uzunluk hatası milyonda birkaçtır. z her yerde elipsoitten yüksekliktir, bu yüzden
// yerçekimi aşağıya bakar ve irtifa yeryüzünün eğriliğinden etkilenmez.
#pragma once

#include <array>

#include "simcore/math.h"

namespace simcore {

struct Geodetic {
    double latitude = 0, longitude = 0;  // derece
    double height = 0;                   // m, elipsoitten
};

Vec3 ToEcef(const Geodetic& at);  // yer merkezli, yere bağlı eksen, m
Geodetic FromEcef(const Vec3& ecef);

class GeoFrame {
public:
    // Başlangıç noktası dünyanın (0, 0) noktasıdır.
    explicit GeoFrame(double latitude = 0, double longitude = 0);

    Vec3 ToWorld(const Geodetic& at) const;
    Geodetic ToGeodetic(const Vec3& world) const;

    // Dünyanın x ekseninin gerçek kuzeyden sapması, derece; saat yönünde artı. Gerçek yön = dünya yönü + sapma.
    double Convergence(const Vec3& world) const;
    // Bu noktadaki dünya eksenlerinden (kuzey, batı, yukarı) ECEF eksenlerine dönüş.
    Mat3 WorldToEcef(const Vec3& world) const;

    double Latitude() const { return latitude_; }
    double Longitude() const { return longitude_; }

private:
    double latitude_, longitude_;  // derece
    double northing_ = 0;          // başlangıcın ekvatordan yay uzaklığı, m
};

}  // namespace simcore
