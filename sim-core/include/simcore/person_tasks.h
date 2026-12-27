// Eylem katmanı (Design.md 14.4): kişi API'sine komut yazar, konuma dokunmaz. Yol bulma yoktur; hedefe düz gidilir,
// engelli sahnede ara noktaları çağıran verir. Her dünya adımından önce Update çağrılır.
#pragma once

#include <string>
#include <vector>

#include "simcore/person_api.h"

namespace simcore {

enum class TaskState { Idle, Running, Done, Failed };

class PersonTasks {
public:
    explicit PersonTasks(PersonApi& person) : person_(person) {}

    void GoTo(double x, double y, const std::string& gait = "yuruyus") { GoAlong({{x, y, 0}}, gait); }
    void GoAlong(std::vector<Vec3> points, const std::string& gait = "yuruyus");  // yükseklik okunmaz
    // Önündekini izler; hıza göre açılan aralık distance'tan az olmaz. Kendiliğinden bitmez.
    void Follow(EntityId leader, double distance = 1.5);
    void Board(EntityId vehicle, const std::string& seat, const std::string& gait = "yuruyus");  // ayırır, yürür, oturur, kemeri takar
    void Leave();  // kemeri çözer, iner
    void Stop();

    TaskState Update(World& world);
    TaskState State() const { return state_; }
    const std::string& Reason() const { return reason_; }  // Failed iken

private:
    enum class Task { None, Go, Follow, Board, Leave };

    void Begin(Task task, const std::string& gait);
    TaskState Fail(const std::string& reason);
    TaskState Finish();
    bool Walk(const Vec3& target, double tolerance);  // vardıysa true

    PersonApi& person_;
    Task task_ = Task::None;
    TaskState state_ = TaskState::Idle;
    std::string reason_, seat_;
    std::vector<Vec3> points_;
    std::size_t next_ = 0;
    EntityId other_ = 0;
    double distance_ = 0;
    double best_ = 0, stuck_ = 0;  // m, s: hedefe yaklaşamayan vazgeçer
};

}  // namespace simcore
