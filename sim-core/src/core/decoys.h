// Aracın aldatıcı atıcıları: ışıldak fişeği, folyo ve sis havanı. Kaç tane kaldığını ve kaçının atıldığını söyler.
// Atılanın uçuşu, parlaklığı ve dumanı 3B tarafındadır; atıcıların gövdedeki yeri de oradadır.
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "simcore/control.h"
#include "simcore/definition.h"

namespace simcore {

class Decoys {
public:
    void Configure(const Definition& definition);  // tutarsız veride std::runtime_error
    void AddControls(ControlList& out) const;
    // Değer kaç dizi atılacağıdır; 0 süren diziyi keser. Bu adda atıcı yoksa boş döner.
    std::optional<CommandResult> Handle(const ControlCommand& command, bool on_ground);
    void Reset();
    void Advance(double dt, bool on_ground);
    void Write(ReadoutList& out) const;

private:
    struct Launcher {
        std::string name, title;
        int count = 0, salvo = 0, together = 1;
        bool airborne = true;  // yalnızca uçarken atılır; sis havanı yerde de atılır
        double interval = 0;  // s
        int left = 0, fired = 0, owed = 0;
        double wait = 0;      // s, sıradaki atışa
    };
    std::vector<Launcher> launchers_;
};

}  // namespace simcore
