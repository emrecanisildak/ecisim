#include "simcore/person_tasks.h"

#include <algorithm>
#include <cmath>

namespace simcore {
namespace {

constexpr double kGiveUp = 5;  // s, bu süre hedefe yaklaşamayan durur

}  // namespace

void PersonTasks::Begin(Task task, const std::string& gait) {
    Stop();
    task_ = task;
    state_ = TaskState::Running;
    reason_.clear();
    best_ = 1e9;
    stuck_ = 0;
    if (!gait.empty()) person_.SetGait(gait);
}

void PersonTasks::GoAlong(std::vector<Vec3> points, const std::string& gait) {
    Begin(Task::Go, gait);
    points_ = std::move(points);
    next_ = 0;
}

void PersonTasks::Follow(EntityId leader, double distance) {
    Begin(Task::Follow, "");
    other_ = leader;
    distance_ = distance;
}

void PersonTasks::Board(EntityId vehicle, const std::string& seat, const std::string& gait) {
    Begin(Task::Board, gait);
    other_ = vehicle;
    seat_ = seat;
    if (const CommandResult result = person_.ReserveSeat(vehicle, seat); !result) Fail(result.reason);
}

void PersonTasks::Leave() {
    Begin(Task::Leave, "");
    person_.SetBelt(false);
    if (const CommandResult result = person_.LeaveSeat(); !result) Fail(result.reason);
}

void PersonTasks::Stop() {
    const SeatPhase phase = person_.Seat().phase;
    if (phase != SeatPhase::Seated && phase != SeatPhase::Leaving) {
        person_.Move(0, 0);
        person_.Turn(0);
    }
    task_ = Task::None;
    state_ = TaskState::Idle;
}

TaskState PersonTasks::Fail(const std::string& reason) {
    Stop();
    person_.CancelSeat();
    reason_ = reason;
    return state_ = TaskState::Failed;
}

TaskState PersonTasks::Finish() {
    Stop();
    return state_ = TaskState::Done;
}

bool PersonTasks::Walk(const Vec3& target, double tolerance) {
    const simcore::State& s = person_.Body().GetState();
    const double dx = target.x - s.position.x, dy = target.y - s.position.y;
    const double distance = std::hypot(dx, dy), speed = std::hypot(s.velocity.x, s.velocity.y);
    if (distance < tolerance) return true;
    const double error = std::remainder(std::atan2(-dy, dx) - DegToRad(s.HeadingDeg()), 2 * kPi);
    person_.Turn(std::clamp(error * 3, -1.0, 1.0));
    // Büyük açıda önce döner; dar kavis alamayacağı kadar yakınsa yavaşlar.
    double forward = std::abs(error) > 1.2 ? 0 : std::cos(error);
    const double stop = speed * speed / 6 + 0.1;
    if (distance < stop + tolerance) forward = std::min(forward, std::max(0.25, distance / (stop + tolerance)));
    person_.Move(forward, 0);
    if (distance < best_ - 0.1) {
        best_ = distance;
        stuck_ = 0;
    } else {
        stuck_ += World::kStep;
    }
    return false;
}

TaskState PersonTasks::Update(World& world) {
    if (state_ != TaskState::Running) return state_;
    switch (task_) {
        case Task::Go: {
            if (next_ >= points_.size()) return Finish();
            const bool last = next_ + 1 == points_.size();
            if (Walk(points_[next_], last ? 0.15 : 0.6)) {
                ++next_;
                best_ = 1e9;
                stuck_ = 0;
                if (next_ >= points_.size()) return Finish();
            }
            break;
        }
        case Task::Follow: {
            if (!world.Has(other_)) return Fail("izlenen kişi yok");
            const simcore::State& leader = world.Get(other_).GetState();
            const simcore::State& self = person_.Body().GetState();
            // Tek sıra yürüyüşte kişi başına yol: 0,36 + 1,06 × hız (Seyfried ve ark.).
            const double gap = std::max(distance_, 0.36 + 1.06 * std::hypot(self.velocity.x, self.velocity.y));
            const double distance = std::hypot(leader.position.x - self.position.x, leader.position.y - self.position.y);
            const double leader_speed = std::hypot(leader.velocity.x, leader.velocity.y);
            Walk(leader.position, 0);
            stuck_ = 0;
            const double wanted = leader_speed + 0.8 * (distance - gap);
            person_.SetGait(wanted > 2.0 ? "kosu" : wanted > 1.0 ? "kol" : "yuruyus");
            const double pace = std::max(0.1, person_.Body().Packet().Value("top_speed"));
            const double full = wanted > 2.0 ? std::min(pace, 3.5) : wanted > 1.0 ? 1.6 : 1.2;
            person_.Move(std::clamp(wanted / full, 0.0, 1.0), 0);
            break;
        }
        case Task::Board: {
            const SeatStatus seat = person_.Seat();
            if (seat.phase == SeatPhase::None) return Fail(seat.cancelled.empty() ? "koltuk ayrılamadı" : seat.cancelled);
            if (seat.phase == SeatPhase::Seated) {
                person_.SetBelt(true);
                return Finish();
            }
            if (seat.phase == SeatPhase::Entering) break;
            if (Walk(world.EntryPoint(other_, seat_), 0.5)) {
                person_.Move(0, 0);
                person_.Turn(0);
                if (const CommandResult result = person_.EnterSeat(); !result && (stuck_ += World::kStep) > kGiveUp) return Fail(result.reason);
                return state_;
            }
            break;
        }
        case Task::Leave:
            if (person_.Seat().phase == SeatPhase::None) return Finish();
            if (person_.Seat().phase == SeatPhase::Seated) return Fail(person_.Seat().cancelled);
            break;
        case Task::None: return state_;
    }
    if (stuck_ > kGiveUp) return Fail("hedefe yaklaşamıyor");
    return state_;
}

}  // namespace simcore
