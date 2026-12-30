#include "simcore/height_map.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <stdexcept>

namespace simcore {
namespace {

// Dosyanın başı; sonrası rows × columns adet float32, m. Bütün alanlar küçük uçludur.
struct Header {
    char magic[4];          // "ECIY"
    std::uint32_t version;  // 1
    double x0, y0, step;    // m
    std::uint32_t rows, columns;
};
static_assert(sizeof(Header) == 40);

}  // namespace

HeightMap::HeightMap(double x0, double y0, double step, std::size_t rows, std::size_t columns, std::vector<float> heights)
    : x0_(x0), y0_(y0), step_(step), rows_(rows), columns_(columns), heights_(std::move(heights)) {
    if (!(step > 0) || rows < 2 || columns < 2 || heights_.size() != rows * columns)
        throw std::runtime_error("yükseklik ızgarasının boyutu tutarsız");
}

HeightMap HeightMap::Load(const std::filesystem::path& file) {
    std::ifstream in(file, std::ios::binary);
    Header head{};
    if (!in.read(reinterpret_cast<char*>(&head), sizeof head)) throw std::runtime_error("yükseklik dosyası okunamadı: " + file.string());
    if (std::memcmp(head.magic, "ECIY", 4) != 0 || head.version != 1 || head.rows > 20000 || head.columns > 20000)
        throw std::runtime_error("yükseklik dosyası tanınmadı: " + file.string());
    std::vector<float> heights(static_cast<std::size_t>(head.rows) * head.columns);
    if (!in.read(reinterpret_cast<char*>(heights.data()), static_cast<std::streamsize>(heights.size() * sizeof(float))))
        throw std::runtime_error("yükseklik dosyası eksik: " + file.string());
    return HeightMap(head.x0, head.y0, head.step, head.rows, head.columns, std::move(heights));
}

bool HeightMap::Covers(double x, double y) const {
    const double i = (x - x0_) / step_, j = (y - y0_) / step_;
    return i >= 0 && j >= 0 && i <= static_cast<double>(rows_ - 1) && j <= static_cast<double>(columns_ - 1);
}

GroundSample HeightMap::Sample(double x, double y) const {
    const double u = std::clamp((x - x0_) / step_, 0.0, static_cast<double>(rows_ - 1));
    const double v = std::clamp((y - y0_) / step_, 0.0, static_cast<double>(columns_ - 1));
    const std::size_t i = std::min(static_cast<std::size_t>(u), rows_ - 2), j = std::min(static_cast<std::size_t>(v), columns_ - 2);
    const double s = u - static_cast<double>(i), t = v - static_cast<double>(j);
    const double a = heights_[i * columns_ + j], b = heights_[i * columns_ + j + 1];
    const double c = heights_[(i + 1) * columns_ + j], d = heights_[(i + 1) * columns_ + j + 1];
    GroundSample out;
    out.height = (a * (1 - t) + b * t) * (1 - s) + (c * (1 - t) + d * t) * s;
    const double along_x = ((c - a) * (1 - t) + (d - b) * t) / step_, along_y = ((b - a) * (1 - s) + (d - c) * s) / step_;
    out.normal = Normalized({-along_x, -along_y, 1});
    return out;
}

}  // namespace simcore
