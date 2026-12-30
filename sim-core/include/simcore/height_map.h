// Gerçek arazi: dünya düzleminde eşit aralıklı yükseklik ızgarası. Dosyayı sim-host/tools/bolge.py üretir.
#pragma once

#include <filesystem>
#include <vector>

#include "simcore/environment.h"

namespace simcore {

class HeightMap : public ITerrain {
public:
    // rows: x (kuzey) yönündeki düğüm sayısı; heights satır satır, her satırda y (batı) artar.
    HeightMap(double x0, double y0, double step, std::size_t rows, std::size_t columns, std::vector<float> heights);
    static HeightMap Load(const std::filesystem::path& file);  // okunamazsa std::runtime_error

    // Izgaranın dışında kenardaki yükseklik sürer.
    GroundSample Sample(double x, double y) const override;
    bool Covers(double x, double y) const;

private:
    double x0_, y0_, step_;
    std::size_t rows_, columns_;
    std::vector<float> heights_;
};

}  // namespace simcore
