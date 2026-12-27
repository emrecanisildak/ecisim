// Kişinin yapabildikleri (Design.md 14.4). Kullanıcı ile yapay zekâ aynı komutları verir.
// Aracın kumandaları burada yoktur: oturan kişi SeatControls ile sunulanları görür, Operate ile kullanır.
#pragma once

#include <string>

#include "simcore/world.h"

namespace simcore {

class PersonApi {
public:
    PersonApi(World& world, EntityId person);  // yürüyen bir tür değilse std::invalid_argument

    // Sürekli kumandalar, -1…+1: ileri, sağa; sağa dönüş; başı sağa, yukarı. Koltukta yalnızca baş döner.
    CommandResult Move(double forward, double right = 0);
    CommandResult Turn(double rate) { return Send({"turn", rate, ""}); }
    void Look(double yaw, double pitch);

    CommandResult SetGait(const std::string& gait) { return Send({"gait", 0, gait}); }             // yuruyus, kol, kosu, surat
    CommandResult SetPosture(const std::string& posture) { return Send({"posture", 0, posture}); }  // ayakta, egik, comelme, dort_ayak, yuzustu
    CommandResult Jump() { return Send({"jump", 1, ""}); }
    CommandResult Vault() { return Send({"vault", 1, ""}); }  // önündeki engel
    CommandResult GrabLadder(const std::string& ladder = "") { return Send({"ladder", 1, ladder}); }  // boşsa en yakındaki
    CommandResult ReleaseLadder() { return Send({"ladder", 0, ""}); }
    CommandResult Gesture(const std::string& gesture) { return Send({"gesture", 0, gesture}); }
    CommandResult SetProfile(double age, const std::string& sex) { return Send({"profile", age, sex}); }  // yaşa göre yürüyüş

    // Ekipman giyme ve çıkarma; ele alınan nesne de el noktasına takılır. Süre ekipmanın verisindedir.
    CommandResult Don(const std::string& mount, const std::string& equipment);
    CommandResult Doff(const std::string& mount);

    CommandResult ReserveSeat(EntityId vehicle, const std::string& seat) { return Note("reserve_seat", world_.ReserveSeat(id_, vehicle, seat)); }
    void CancelSeat() { world_.CancelSeat(id_); }
    CommandResult EnterSeat() { return Note("enter_seat", world_.EnterSeat(id_)); }
    CommandResult LeaveSeat() { return Note("leave_seat", world_.LeaveSeat(id_)); }
    CommandResult SetBelt(bool on) { return Note("belt", world_.SetBelt(id_, on)); }
    SeatStatus Seat() const { return world_.SeatOf(id_); }
    ControlList SeatControls() { return world_.SeatControls(id_); }
    CommandResult Operate(const ControlCommand& command) { return Note(command.name, world_.SendFromSeat(id_, command)); }

    CommandResult Send(const ControlCommand& command);
    const Entity& Body() const { return world_.Get(id_); }
    EntityId Id() const { return id_; }

    // Reddedilen son komut: "posture: bu duruş için yer yok". Kabul edilen komut silmez.
    const std::string& LastRejection() const { return rejection_; }

private:
    CommandResult Note(const std::string& name, CommandResult result);

    World& world_;
    EntityId id_;
    std::string rejection_;
};

}  // namespace simcore
