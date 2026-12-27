// Helikopter pilotunun elindeki kumandalar (Design.md 11.4). Kumandaların birbirine etkisini gizlemez:
// kolektif çekilince burun döner, bunu pilot pedalla karşılar.
#pragma once

#include "simcore/cockpit_api.h"

namespace simcore {

enum class EnginePosition { Off = 0, Idle = 1, Flight = 2 };

class HelicopterApi : public CockpitApi {
public:
    explicit HelicopterApi(Entity& helicopter);  // kolektif yoksa std::invalid_argument

    void SetCollective(double value) { Send({"collective", value, ""}); }  // 0 aşağıda, 1 yukarıda
    void SetCyclic(double pitch, double roll);  // -1…+1, trim konumundan: çekmek ve sağa yatırmak artı
    void SetPedal(double value) { Send({"pedal", value, ""}); }  // -1…+1, sağ pedal artı
    void HoldTrim();  // kuvvet trimi: şimdiki çubuk ve pedal konumu yeni sıfır olur
    void SetEngineLever(EnginePosition position);  // bütün motorlar
    CommandResult SetEngineLever(int engine, EnginePosition position);  // 1'den başlar
    CommandResult SetSas(bool on) { return Switch("sas", on); }
    CommandResult SetRotorBrake(bool on) { return Switch("rotor_brake", on); }
};

}  // namespace simcore
