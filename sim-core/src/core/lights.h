// Araçtaki ışıklar: hangi lambanın yandığını söyler. Yeri, rengi ve parlaklığı 3B tarafındadır.
// Lamba bir anahtara, okunan değerlere (fren, vites, takım) veya ikisine birden bağlanır; hepsi veridedir.
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "simcore/control.h"
#include "simcore/definition.h"

namespace simcore {

class Lights {
public:
    void Configure(const Definition& definition, double phase);  // tutarsız veride std::runtime_error
    // Koşullarda geçen değerler known içinde yoksa std::runtime_error.
    void CheckValues(const ReadoutList& known, const std::string& type) const;
    void AddControls(ControlList& out) const;
    std::optional<CommandResult> Handle(const ControlCommand& command);  // bu adda anahtar yoksa boş
    void Reset();
    void Advance(double dt) { time_ += dt; }
    void Write(ReadoutList& out) const;  // out içinde koşulların baktığı değerler hazır olmalıdır

private:
    struct Switch {
        ControlInfo info;
        std::size_t initial = 0, position = 0;
        double changed = 0;  // s, yanıp sönme buradan sayılır
    };
    struct Condition {
        std::string value;
        std::optional<double> above, below;
        std::vector<std::string> is;  // metin değeri bunlardan biriyse

        bool Holds(const ReadoutList& values) const;
    };
    struct Light {
        std::string name;
        int control = -1;             // switches_ sırası
        std::vector<bool> on;         // anahtarın konumlarında yanar mı
        std::vector<Condition> when;  // yazılmışsa biri yeter
        std::vector<Condition> needs; // hepsi gerekir
        std::vector<double> blink;    // yanık, sönük, yanık... süreleri, s
    };

    std::vector<Switch> switches_;
    std::vector<Light> lights_;
    double time_ = 0, phase_ = 0;
};

}  // namespace simcore
