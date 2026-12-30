// Arazideki büyük kayalar gibi katı cisimler. Dünya düzlemi 25 cm'lik hücrelere bölünür, dolu hücrede cismin üst kotu durur;
// altı dolu sayılır. Yalnızca cisim bulunan 16 m'lik parçalar yer tutar.
#pragma once

#include <cstdint>
#include <unordered_map>
#include <vector>

#include "simcore/environment.h"
#include "simcore/math.h"

namespace simcore {

class SolidMap : public IObstacles {
public:
    static constexpr double kCell = 0.25;  // m

    // Cismin kendi ekseninde üst yüzü: eşit aralıklı düğümlerde yükseklik, m. Boş düğüm sonlu değildir.
    struct Shape {
        double x0 = 0, y0 = 0, step_x = 0, step_y = 0;  // m; satırlar x, sütunlar y yönünde
        std::size_t rows = 0, columns = 0;
        std::vector<float> top;
    };

    // axes: şeklin ekseninden dünyaya dönüş ve ölçek.
    void Add(const Shape& shape, const Vec3& at, const Mat3& axes);
    void Merge(const SolidMap& other);
    std::size_t Tiles() const { return tiles_.size(); }

    bool Overlaps(const Vec3& foot, double radius, double height) const override;
    double Support(const Vec3& foot, double radius, double reach) const override;

private:
    static constexpr int kSide = 64;  // hücre
    using Tile = std::vector<float>;
    static std::uint64_t Key(int x, int y) { return std::uint64_t(std::uint32_t(x)) << 32 | std::uint32_t(y); }
    template <class Visit>
    void Under(const Vec3& centre, double radius, Visit visit) const;  // dairenin değdiği dolu hücrelerin üst kotu; visit false derse durur

    std::unordered_map<std::uint64_t, Tile> tiles_;
};

}  // namespace simcore
