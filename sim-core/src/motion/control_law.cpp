#include "control_law.h"

#include <algorithm>
#include <cmath>
#include <optional>
#include <stdexcept>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

namespace simcore {
namespace {

using Table = std::vector<std::vector<double>>;

double Unit(double value) { return std::clamp(value, -1.0, 1.0); }

// Lövye yüzeye doğrudan bağlıdır. Hızlanınca kumanda ağırlaşır: aynı kuvvet yüzeyi daha az oynatır (feel_q_pa).
class DirectLaw : public ControlLaw {
public:
    explicit DirectLaw(const Definition& aircraft) {
        if (aircraft.Has("control_law.feel_q_pa")) feel_q_ = aircraft.Number("control_law.feel_q_pa");
    }
    void Reset(const AxisCommands& trim) override { trim_ = trim; }
    AxisCommands Step(const FlightCondition& now, double) override {
        const double share = feel_q_ > 0 && now.dynamic_pressure > feel_q_ ? feel_q_ / now.dynamic_pressure : 1;
        return {Unit(trim_.pitch + now.pitch_stick * share), Unit(now.roll_stick * share), Unit(now.pedal * share)};
    }

private:
    double feel_q_ = 0;  // Pa; 0: kapalı
    AxisCommands trim_;
};

// Lövye G, yatış hızı ve yana kayma ister.
//   yunuslama: G hatası -> istenen hücum açısı hızı (sınırlara yaklaştıkça kısılır) -> yunuslama hızı döngüsü
//   yatış:     yatış hızı döngüsü, lövye bırakılınca yatışı tutar
//   sapma:     yana kayma geri beslemesi, hız vektörü çevresinde yatış, yatış komutundan dümene karışım
// Kazançlar reference_q_pa dinamik basıncında ayarlıdır; yüzeyin etkisi basınçla arttığı için onunla ters ölçeklenir.
class GCommandLaw : public ControlLaw {
public:
    explicit GCommandLaw(const Definition& aircraft) {
        const std::string root = "control_law.g_command";
        if (!aircraft.Has(root)) throw std::runtime_error("control_law: type 'g_command' ise g_command alanı da yazılmalı");
        const auto number = [&](const char* name) { return aircraft.Number(root + "." + name); };
        const auto range = [&](const char* name, double inside) {
            const Json& pair = aircraft.At(root + "." + name);
            const double low = pair.at(0), high = pair.at(1);
            if (low >= inside || high <= inside)
                throw std::runtime_error(root + "." + name + ": aralık " + std::to_string(static_cast<int>(inside)) + " değerini içermeli");
            return std::pair{low, high};
        };
        std::tie(g_min_, g_max_) = range("g", 1);
        const auto alpha = range("alpha_deg", 0);
        alpha_min_ = DegToRad(alpha.first);
        alpha_max_ = DegToRad(alpha.second);
        g_lag_ = number("g_lag_s");
        roll_rate_max_ = DegToRad(number("roll_rate_max_deg_s"));
        roll_helix_max_ = number("roll_helix_max");
        half_span_ = aircraft.Part("aero", aircraft.At("aero")).Number("span_m") / 2;
        roll_alpha_table_ = aircraft.At(root + ".roll_alpha_table").get<Table>();
        sideslip_max_ = DegToRad(number("sideslip_max_deg"));
        yaw_alpha_table_ = aircraft.At(root + ".yaw_alpha_table").get<Table>();
        roll_pull_table_ = aircraft.At(root + ".roll_pull_table").get<Table>();
        reference_q_ = number("reference_q_pa");
        min_q_ = number("min_q_pa");
        g_gain_ = number("g_gain");
        alpha_limit_gain_ = number("alpha_limit_gain");
        pitch_rate_gain_ = number("pitch_rate_gain");
        pitch_integral_gain_ = number("pitch_integral_gain");
        roll_gain_ = number("roll_gain");
        roll_integral_gain_ = number("roll_integral_gain");
        sideslip_gain_ = number("sideslip_gain");
        sideslip_integral_gain_ = number("sideslip_integral_gain");
        yaw_rate_gain_ = number("yaw_rate_gain");
        roll_to_yaw_ = RadToDeg(number("roll_to_yaw_per_deg"));
    }

    void Reset(const AxisCommands& trim) override {
        pitch_ = pitch_integral_ = trim.pitch;
        roll_integral_ = trim.roll;
        yaw_integral_ = 0;
        held_bank_.reset();
        wanted_g_.reset();
        was_on_ground_ = false;
    }

    AxisCommands Step(const FlightCondition& now, double dt) override {
        const double scale = reference_q_ / std::max(now.dynamic_pressure, min_q_);
        AxisCommands out;
        out.pitch = pitch_ = Pitch(now, scale, dt);
        out.roll = Roll(now, scale, dt);
        out.yaw = Yaw(now, scale, out.roll, dt);
        was_on_ground_ = now.on_ground;
        return out;
    }

private:
    // Lövye ortadayken istenen G. 60° yatışa kadar düz uçuşu korur, 90° ve ötesinde yalnızca burnun açısını karşılar.
    static double LevelG(const FlightCondition& now) {
        const double c = std::cos(now.bank);
        return std::cos(now.pitch) * (c > 0.5 ? 1 / c : 1 + 2 * std::max(c, 0.0));
    }

    double Pitch(const FlightCondition& now, double scale, double dt) {
        if (now.on_ground) {
            // Tekerlekler yerdeyken G ve hücum açısı lövyeyle değişmez; lövye kuyruğa bağlanır.
            wanted_g_.reset();
            return Unit(now.pitch_stick - pitch_rate_gain_ * scale * now.q);
        }
        // Hızlı yatan uçağın gövdesi ataletle hız yönünden uzaklaşır (burun kalkar). Yatarken izin verilen G ve
        // hücum açısı bu yüzden kısılır; kuyruk bu momenti ancak böyle yener.
        const double share = Interpolate(roll_pull_table_, RadToDeg(std::abs(now.p)));
        const double g_max = 1 + (std::min(g_max_, now.g_max) - 1) * share, g_min = 1 + (std::max(g_min_, now.g_min) - 1) * share;
        const double level = std::clamp(LevelG(now), g_min, g_max), stick = now.pitch_stick;
        const double wanted = stick >= 0 ? level + stick * (g_max - level) : level - stick * (g_min - level);
        if (!wanted_g_) wanted_g_ = wanted;
        *wanted_g_ += (wanted - *wanted_g_) * (1 - std::exp(-dt / g_lag_));

        // Hücum açısını sabit tutan yunuslama hızı: yolun eğrilmesi ve yatışın yana kaymayla karışması.
        const double speed = std::max(now.airspeed, 30.0);
        const double steady = kGravity / speed * (now.load_factor - std::cos(now.pitch) * std::cos(now.bank)) +
                              std::tan(std::clamp(now.beta, -0.5, 0.5)) * (now.p * std::cos(now.alpha) + now.r * std::sin(now.alpha));
        const double toward_g = g_gain_ * scale * (*wanted_g_ - now.load_factor);
        const double alpha_rate = std::clamp(toward_g, std::min(alpha_limit_gain_ * (alpha_min_ * share - now.alpha), 0.0),
                                             alpha_limit_gain_ * (alpha_max_ * share - now.alpha));
        const double error = steady + alpha_rate - now.q;
        const double fast = pitch_rate_gain_ * scale * error;
        if (was_on_ground_) pitch_integral_ = pitch_ - fast;  // havalanınca kuyruk sıçramaz
        const double step = pitch_integral_gain_ * scale * error * dt;
        // Yüzey sınırdayken birikim sınırın dışına doğru büyümez.
        const double total = fast + pitch_integral_;
        if ((total < 1 || step < 0) && (total > -1 || step > 0)) pitch_integral_ += step;
        pitch_integral_ = Unit(pitch_integral_);
        return Unit(fast + pitch_integral_);
    }

    double Roll(const FlightCondition& now, double scale, double dt) {
        const double by_speed = roll_helix_max_ * std::max(now.airspeed, 30.0) / half_span_;
        const double rate_max = std::min({roll_rate_max_, now.roll_rate_max, by_speed}) * Interpolate(roll_alpha_table_, RadToDeg(now.alpha));
        double wanted = 0;
        if (std::abs(now.roll_stick) > 0.02) {
            wanted = now.roll_stick * rate_max;
            held_bank_.reset();
        } else if (!now.on_ground && std::abs(now.pitch) < 1.4) {
            // Lövye bırakılınca yatış önce durur, sonra o açı tutulur.
            if (!held_bank_ && std::abs(now.p) < 0.1) held_bank_ = now.bank;
            if (held_bank_) wanted = std::clamp(1.5 * std::remainder(*held_bank_ - now.bank, 2 * kPi), -0.5, 0.5);
        } else {
            held_bank_.reset();
        }
        const double error = wanted - now.p;
        const double fast = roll_gain_ * scale * error;
        const double step = roll_integral_gain_ * scale * error * dt;
        const double total = fast + roll_integral_;
        if (now.on_ground) roll_integral_ = 0;
        else if ((total < 1 || step < 0) && (total > -1 || step > 0)) roll_integral_ = Unit(roll_integral_ + step);
        return Unit(fast + roll_integral_);
    }

    double Yaw(const FlightCondition& now, double scale, double roll, double dt) {
        const double pedal = now.pedal * Interpolate(yaw_alpha_table_, RadToDeg(now.alpha));
        if (now.on_ground) {
            yaw_integral_ = 0;
            return Unit(pedal);
        }
        const double wanted_beta = -pedal * sideslip_max_;  // sağ pedal burnu sağa çevirir, hava soldan gelir
        const double turn = kGravity / std::max(now.airspeed, 30.0) * std::sin(now.bank) * std::cos(now.pitch);
        const double stability_rate = now.r * std::cos(now.alpha) - now.p * std::sin(now.alpha);
        const double error = now.beta - wanted_beta;
        const double fast = sideslip_gain_ * scale * error - yaw_rate_gain_ * scale * (stability_rate - turn) +
                            roll_to_yaw_ * std::max(now.alpha, 0.0) * roll;
        const double step = sideslip_integral_gain_ * scale * error * dt;
        const double total = fast + yaw_integral_;
        if ((total < 1 || step < 0) && (total > -1 || step > 0)) yaw_integral_ = Unit(yaw_integral_ + step);
        return Unit(fast + yaw_integral_);
    }

    double g_min_ = 0, g_max_ = 0, alpha_min_ = 0, alpha_max_ = 0, g_lag_ = 0;
    double roll_rate_max_ = 0, roll_helix_max_ = 0, half_span_ = 0, sideslip_max_ = 0, reference_q_ = 0, min_q_ = 0;
    double g_gain_ = 0, alpha_limit_gain_ = 0, pitch_rate_gain_ = 0, pitch_integral_gain_ = 0;
    double roll_gain_ = 0, roll_integral_gain_ = 0, sideslip_gain_ = 0, sideslip_integral_gain_ = 0, yaw_rate_gain_ = 0, roll_to_yaw_ = 0;
    Table roll_alpha_table_, yaw_alpha_table_, roll_pull_table_;

    double pitch_ = 0, pitch_integral_ = 0, roll_integral_ = 0, yaw_integral_ = 0;
    std::optional<double> wanted_g_, held_bank_;
    bool was_on_ground_ = false;
};

}  // namespace

std::unique_ptr<ControlLaw> MakeControlLaw(const Definition& aircraft) {
    const std::string type = aircraft.At("control_law.type");
    if (type == "g_command") return std::make_unique<GCommandLaw>(aircraft);
    if (type == "direct") return std::make_unique<DirectLaw>(aircraft);
    throw std::runtime_error("control_law.type: '" + type + "' yok");
}

}  // namespace simcore
