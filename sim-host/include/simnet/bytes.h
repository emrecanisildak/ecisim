// Ağ paketlerinin ortak okuma ve yazması: DIS ve CIGI büyük uçlu yazılır, sınır dışına çıkılmaz.
#pragma once

#include <bit>
#include <cstdint>
#include <cstring>
#include <span>
#include <string_view>
#include <vector>

namespace simnet {

using Bytes = std::vector<std::uint8_t>;

class Writer {
public:
    explicit Writer(Bytes& out) : out_(out) {}

    void U8(unsigned value) { out_.push_back(static_cast<std::uint8_t>(value)); }
    void U16(unsigned value) { Put(static_cast<std::uint16_t>(value)); }
    void U32(std::uint32_t value) { Put(value); }
    void F32(double value) { Put(std::bit_cast<std::uint32_t>(static_cast<float>(value))); }
    void F64(double value) { Put(std::bit_cast<std::uint64_t>(value)); }
    void Zeros(std::size_t count) { out_.insert(out_.end(), count, 0); }
    void Text(std::string_view text, std::size_t size) {  // sığmayan kesilir, kalan sıfırdır
        for (std::size_t i = 0; i < size; ++i) U8(i < text.size() ? static_cast<std::uint8_t>(text[i]) : 0);
    }
    std::size_t Size() const { return out_.size(); }
    void PatchU16(std::size_t at, unsigned value) {
        out_[at] = static_cast<std::uint8_t>(value >> 8);
        out_[at + 1] = static_cast<std::uint8_t>(value);
    }

private:
    template <class T>
    void Put(T value) {
        for (int shift = static_cast<int>(sizeof(T)) * 8 - 8; shift >= 0; shift -= 8) out_.push_back(static_cast<std::uint8_t>(value >> shift));
    }
    Bytes& out_;
};

// Eksik pakette okuma sıfır döndürür ve Ok() yanlış olur; çağıran sonunda bir kez bakar.
class Reader {
public:
    explicit Reader(std::span<const std::uint8_t> data) : data_(data) {}

    unsigned U8() { return static_cast<unsigned>(Get<std::uint8_t>()); }
    unsigned U16() { return static_cast<unsigned>(Get<std::uint16_t>()); }
    std::uint32_t U32() { return Get<std::uint32_t>(); }
    double F32() { return std::bit_cast<float>(Get<std::uint32_t>()); }
    double F64() { return std::bit_cast<double>(Get<std::uint64_t>()); }
    void Skip(std::size_t count) {
        if (count > Left()) ok_ = false;
        at_ = ok_ ? at_ + count : data_.size();
    }
    std::size_t Left() const { return data_.size() - at_; }
    std::size_t At() const { return at_; }
    bool Ok() const { return ok_; }

private:
    template <class T>
    T Get() {
        if (sizeof(T) > Left()) {
            ok_ = false;
            at_ = data_.size();
            return 0;
        }
        T value = 0;
        for (std::size_t i = 0; i < sizeof(T); ++i) value = static_cast<T>((static_cast<std::uint64_t>(value) << 8) | data_[at_++]);
        return value;
    }
    std::span<const std::uint8_t> data_;
    std::size_t at_ = 0;
    bool ok_ = true;
};

// Ad yerine ağda taşınan 16 bitlik kod (FNV-1a). Yeni bir tür veya değer eklenince iki uçta tablo değişmez;
// çakışma olmadığını testler ve sunucu açılışta denetler. 0 hiçbir ada verilmez.
constexpr std::uint16_t CodeOf(std::string_view name) {
    std::uint32_t hash = 2166136261u;
    for (const char c : name) hash = (hash ^ static_cast<std::uint8_t>(c)) * 16777619u;
    const auto folded = static_cast<std::uint16_t>(hash ^ (hash >> 16));
    return folded == 0 ? 1 : folded;
}

}  // namespace simnet
