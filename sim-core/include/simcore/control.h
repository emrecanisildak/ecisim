// Komutlar ve okunan değerler. Kullanıcı ile yapay zekâ aynı yolu kullanır (Design.md 3.5).
#pragma once

#include <string>
#include <utility>
#include <vector>

namespace simcore {

enum class ControlType {
    Continuous,  // her adımda okunur, yeni değer gelmezse son değer geçerlidir
    Switch,      // istenen durumu söyler, kabul veya nedeniyle ret döner
};

struct ControlInfo {
    std::string name;  // snake_case; takılı ekipmanda "takma_noktasi.kumanda"
    ControlType type = ControlType::Continuous;
    double min = 0, max = 1;
    std::vector<std::string> options;  // metinle seçilen kumandada geçerli değerler
};
using ControlList = std::vector<ControlInfo>;

struct ControlCommand {
    std::string name;
    double value = 0;
    std::string text;
};

struct CommandResult {
    bool accepted = true;
    std::string reason;

    explicit operator bool() const { return accepted; }
    static CommandResult Accept() { return {}; }
    static CommandResult Reject(std::string why) { return {false, std::move(why)}; }
};

enum class ReadoutGroup {
    Operator,    // gerçek göstergede görülebilen
    Instructor,  // eğitmen ve kayıt
    Visual,      // 3B modeli oynatan
};

struct Readout {
    std::string name;
    double value = 0;
    std::string unit;
    ReadoutGroup group = ReadoutGroup::Operator;
    std::string text;  // sayı olmayan değer, örneğin vites konumu
};
using ReadoutList = std::vector<Readout>;

}  // namespace simcore
