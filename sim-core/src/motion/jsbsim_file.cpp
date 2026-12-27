// Tür dosyasından JSBSim uçak tanımı üretir. Tek kaynak JSON'dur (Design.md 4.3).
// Aerodinamik parçası olmayan türde (rotorlu araç) JSBSim yalnızca gövdeyi ve yer temasını hesaplar.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <fstream>
#include <map>
#include <sstream>
#include <stdexcept>

#include "jsbsim_aircraft.h"
#include "simcore/grid.h"

namespace simcore {
namespace {

// JSBSim'de yazılan özelliklerin yolu. Yüzeyler "simcore/<yüzey>_deg" altındadır.
const char* const kRoot = "simcore/";

std::string Number(double value) {
    std::ostringstream stream;
    stream.precision(12);
    stream << value;
    return stream.str();
}

class Writer {
public:
    explicit Writer(const Definition& aircraft)
        : aircraft_(aircraft), aero_(aircraft.Has("aero") ? &aircraft.Part("aero", aircraft.At("aero")) : nullptr) {
        if (!aero_) return;
        for (const Json& surface : aircraft.At("surfaces")) {
            const std::string name = surface.at("name");
            variables_[name + "_deg"] = kRoot + name + "_deg";
            variables_[name + "_rest"] = kRoot + name + "_rest";
        }
        for (const auto& [name, property] : std::map<std::string, std::string>{
                 {"alpha_deg", "aero/alpha-deg"}, {"beta_deg", "aero/beta-deg"}, {"mach", "velocities/mach"},
                 {"p_hat", "simcore/p_hat"}, {"q_hat", "simcore/q_hat"}, {"r_hat", "simcore/r_hat"},
                 {"cz", "simcore/coefficient/z"}, {"gear", "gear/gear-pos-norm"}, {"height_span", "aero/h_b-mac-ft"}})
            variables_[name] = property;
        if (Uses("alpha_dot_hat")) variables_["alpha_dot_hat"] = "simcore/alpha_dot_hat";
        if (aircraft.Has("icing")) variables_["ice"] = "simcore/ice";
    }

    std::string Write() {
        out_ << "<?xml version=\"1.0\"?>\n<fdm_config name=\"simcore\" version=\"2.0\" release=\"PRODUCTION\">\n";
        Planet();
        Metrics();
        GroundReactions();
        out_ << "<external_reactions>\n"
                "<force name=\"load\" frame=\"BODY\"><location unit=\"IN\"><x>0</x><y>0</y><z>0</z></location>"
                "<direction><x>1</x><y>0</y><z>0</z></direction></force>\n"
                "<moment name=\"load_moment\" frame=\"BODY\"><direction><x>1</x><y>0</y><z>0</z></direction></moment>\n"
                "</external_reactions>\n";
        if (aero_) Aerodynamics();
        else out_ << "<aerodynamics/>\n";  // boş bölüm olmazsa JSBSim eksenleri seçemez
        out_ << "</fdm_config>\n";
        return out_.str();
    }

private:
    static constexpr double kInch = 0.0254, kFoot = 0.3048;

    // Yapısal eksen x geriye, y sağa, z yukarı; başlangıcı gövde başlangıcıyla aynıdır.
    static std::string Location(const std::string& attributes, const Json& at) {
        return "<location " + attributes + " unit=\"IN\"><x>" + Number(-at.at(0).get<double>() / kInch) + "</x><y>" +
               Number(-at.at(1).get<double>() / kInch) + "</y><z>" + Number(at.at(2).get<double>() / kInch) + "</z></location>";
    }

    // Dünya düzdür: dönmeyen ve gerçeğinin 100 katı büyük bir küre. 100 km ötede yatay eksen 0,01° döner.
    void Planet() {
        const double radius = kPlanetRadius / kFoot;
        const double gravity = kGravity / kFoot;
        out_ << "<planet name=\"flat\"><semimajor_axis unit=\"FT\">" << Number(radius) << "</semimajor_axis><semiminor_axis unit=\"FT\">"
             << Number(radius) << "</semiminor_axis><rotation_rate unit=\"RAD/SEC\">0</rotation_rate><GM unit=\"FT3/SEC2\">"
             << Number(gravity * radius * radius) << "</GM><J2>0</J2></planet>\n";
    }

    void Metrics() {
        const Json origin = Json::array({0, 0, 0});
        const auto size = [&](const char* name) { return Number(aero_ ? aero_->Number(name) : 1); };
        out_ << "<metrics><wingarea unit=\"M2\">" << size("area_m2") << "</wingarea><wingspan unit=\"M\">" << size("span_m")
             << "</wingspan><chord unit=\"M\">" << size("chord_m") << "</chord>"
             << Location("name=\"AERORP\"", origin) << Location("name=\"EYEPOINT\"", origin) << Location("name=\"VRP\"", origin)
             << "</metrics>\n";
        // Kütle her adımda dışarıdan yazılır; buradaki değerler yalnızca dosyanın okunması içindir.
        out_ << "<mass_balance><ixx unit=\"KG*M2\">1</ixx><iyy unit=\"KG*M2\">1</iyy><izz unit=\"KG*M2\">1</izz><emptywt unit=\"KG\">"
             << Number(aircraft_.Number("mass_kg")) << "</emptywt>" << Location("name=\"CG\"", aircraft_.At("cg_m")) << "</mass_balance>\n";
    }

    void GroundReactions() {
        const Definition& gear = aircraft_.Part("gear", aircraft_.At("gear"));
        const bool retractable = gear.At("retractable");
        out_ << "<ground_reactions>\n";
        for (const Json& wheel : gear.At("wheels")) {
            const std::string brake = wheel.at("brake");
            const char* group = brake == "left" ? "LEFT" : brake == "right" ? "RIGHT" : brake == "both" ? "CENTER" : "NONE";
            out_ << "<contact type=\"BOGEY\" name=\"" << wheel.at("name").get<std::string>() << "\">" << Location("", wheel.at("at_m"))
                 << "<static_friction>" << Number(wheel.at("static_friction")) << "</static_friction><dynamic_friction>"
                 << Number(wheel.at("static_friction")) << "</dynamic_friction><rolling_friction>" << Number(wheel.at("rolling_friction"))
                 << "</rolling_friction><spring_coeff unit=\"N/M\">" << Number(wheel.at("spring_n_per_m"))
                 << "</spring_coeff><damping_coeff unit=\"N/M/SEC\">" << Number(wheel.at("damping_ns_per_m"))
                 << "</damping_coeff><max_steer unit=\"DEG\">" << Number(wheel.at("steer_max_deg")) << "</max_steer><brake_group>" << group
                 << "</brake_group><retractable>" << (retractable ? 1 : 0) << "</retractable></contact>\n";
        }
        for (const Json& skid : gear.At("skids")) Skid(skid);
        // Gövde noktaları serttir: uçağın bütün ağırlığı tek noktada yaklaşık 5 cm çöktürür.
        const double stiffness = gear.Has("structure_spring_n_per_m") ? gear.Number("structure_spring_n_per_m") : aircraft_.Number("mass_kg") * kGravity / 0.05;
        const double damping = gear.Has("structure_damping_ns_per_m") ? gear.Number("structure_damping_ns_per_m") : stiffness * 0.05;
        if (gear.Has("structure"))
            for (const Json& point : gear.At("structure")) FixedPoint(point, stiffness, damping);
        out_ << "</ground_reactions>\n";
    }

    // Kızak, yuvarlanmayan tekerlek olarak yazılır: JSBSim'in STRUCTURE noktası duran araçta tam tutmaz, yavaşça kayar.
    void Skid(const Json& skid) {
        const std::string friction = Number(skid.at("friction"));
        out_ << "<contact type=\"BOGEY\" name=\"" << skid.at("name").get<std::string>() << "\">" << Location("", skid.at("at_m"))
             << "<static_friction>" << friction << "</static_friction><dynamic_friction>" << friction << "</dynamic_friction><rolling_friction>"
             << friction << "</rolling_friction><spring_coeff unit=\"N/M\">" << Number(skid.at("spring_n_per_m"))
             << "</spring_coeff><damping_coeff unit=\"N/M/SEC\">" << Number(skid.at("damping_ns_per_m"))
             << "</damping_coeff><max_steer unit=\"DEG\">0</max_steer><brake_group>NONE</brake_group><retractable>0</retractable>"
             << "<table name=\"CORNERING_COEFF\" type=\"internal\"><tableData>-90 " << friction << "\n90 " << friction << "</tableData></table></contact>\n";
    }
    // Gövdenin yere değen noktası: sürtünmesi her yönde aynıdır.
    void FixedPoint(const Json& point, double spring, double damping) {
        out_ << "<contact type=\"STRUCTURE\" name=\"" << point.at("name").get<std::string>() << "\">" << Location("", point.at("at_m"))
             << "<static_friction>" << Number(point.at("friction")) << "</static_friction><dynamic_friction>" << Number(point.at("friction"))
             << "</dynamic_friction><spring_coeff unit=\"N/M\">" << Number(spring) << "</spring_coeff><damping_coeff unit=\"N/M/SEC\">"
             << Number(damping) << "</damping_coeff></contact>\n";
    }

    bool Uses(const std::string& variable) const {
        for (const Json& term : aero_->At("terms")) {
            for (const Json& factor : term.at("factors"))
                if (factor == variable) return true;
            if (term.contains("table"))
                for (const Json& input : term.at("table").at("inputs"))
                    if (input == variable) return true;
        }
        return false;
    }

    const std::string& Property(const std::string& variable, const std::string& where) const {
        const auto it = variables_.find(variable);
        if (it != variables_.end()) return it->second;
        std::string known;
        for (const auto& [name, property] : variables_) known += (known.empty() ? "" : ", ") + name;
        throw std::runtime_error("aero/" + aero_->Id() + ": " + where + ": '" + variable + "' bu uçakta yok (" + known + ")");
    }

    void Table(const Json& json, const std::string& where) {
        const Grid grid(json);
        const auto& points = grid.Points();
        const char* const lookups[] = {"row", "column", "table"};
        out_ << "<table>";
        for (std::size_t i = 0; i < points.size(); ++i)
            out_ << "<independentVar lookup=\"" << lookups[i] << "\">" << Property(grid.Inputs()[i], where) << "</independentVar>";
        const std::size_t rows = points[0].size(), columns = points.size() > 1 ? points[1].size() : 1;
        const std::size_t layers = points.size() > 2 ? points[2].size() : 1;
        for (std::size_t layer = 0; layer < layers; ++layer) {
            out_ << (points.size() > 2 ? "\n<tableData breakPoint=\"" + Number(points[2][layer]) + "\">\n" : "\n<tableData>\n");
            if (points.size() > 1) {
                for (const double column : points[1]) out_ << '\t' << Number(column);
                out_ << '\n';
            }
            for (std::size_t row = 0; row < rows; ++row) {
                out_ << Number(points[0][row]);
                for (std::size_t column = 0; column < columns; ++column)
                    out_ << '\t' << Number(grid.Values()[(row * columns + column) * layers + layer]);
                out_ << '\n';
            }
            out_ << "</tableData>";
        }
        out_ << "</table>";
    }

    void Term(const Json& term) {
        const std::string where = "terms." + term.at("name").get<std::string>();
        out_ << "<product><value>" << Number(term.at("scale")) << "</value>";
        for (const Json& factor : term.at("factors")) out_ << "<property>" << Property(factor, where) << "</property>";
        if (term.contains("table")) Table(term.at("table"), where);
        out_ << "</product>\n";
    }

    // Boyutsuz hız: ω × uzunluk / 2V
    void Rate(const char* name, const char* rate, const char* length) {
        out_ << "<function name=\"simcore/" << name << "\"><quotient><product><property>velocities/" << rate
             << "-aero-rad_sec</property><property>metrics/" << length << "</property></product><product><value>2</value><max><property>"
                "velocities/vt-fps</property><value>1</value></max></product></quotient></function>\n";
    }

    void Coefficient(const std::string& axis) {
        out_ << "<function name=\"simcore/coefficient/" << axis << "\"><product><sum><value>0</value>\n";
        for (const Json& term : aero_->At("terms"))
            if (term.at("axis") == axis) Term(term);
        out_ << "</sum>";
        if (aero_->Has("axis_factors"))
            for (const Json& factor : aero_->At("axis_factors"))
                if (factor.at("name") == axis) Table(factor.at("table"), "axis_factors." + axis);
        out_ << "</product></function>\n";
    }

    void Aerodynamics() {
        out_ << "<aerodynamics>\n";
        for (const auto& [name, property] : variables_)
            if (name.ends_with("_deg") && property.starts_with(kRoot)) out_ << "<property value=\"0\">" << property << "</property>\n";
        for (const Json& surface : aircraft_.At("surfaces")) {
            const std::string name = surface.at("name");
            const double largest = std::max(std::abs(surface.at("limit_deg").at(0).get<double>()), std::abs(surface.at("limit_deg").at(1).get<double>()));
            if (largest <= 0) throw std::runtime_error("surfaces." + name + ".limit_deg: yüzey hiç hareket etmiyor");
            out_ << "<function name=\"" << variables_.at(name + "_rest") << "\"><difference><value>1</value><quotient><property>"
                 << variables_.at(name + "_deg") << "</property><value>" << Number(largest) << "</value></quotient></difference></function>\n";
        }
        if (variables_.count("ice")) out_ << "<property value=\"0\">simcore/ice</property>\n";
        if (variables_.count("alpha_dot_hat"))
            out_ << "<function name=\"simcore/alpha_dot_hat\"><quotient><product><property>aero/alphadot-rad_sec</property><property>"
                    "metrics/cbarw-ft</property></product><product><value>2</value><max><property>velocities/vt-fps</property>"
                    "<value>1</value></max></product></quotient></function>\n";
        Rate("p_hat", "p", "bw-ft");
        Rate("q_hat", "q", "cbarw-ft");
        Rate("r_hat", "r", "bw-ft");
        for (const Json& term : aero_->At("terms"))
            if (term.at("axis") == "z")
                for (const Json& factor : term.at("factors"))
                    if (factor == "cz") throw std::runtime_error("aero/" + aero_->Id() + ": z eksenindeki terim cz çarpanını kullanamaz");
        for (const char* axis : {"z", "x", "y", "l", "m", "n"}) Coefficient(axis);  // z önce: cz diğerlerinde çarpandır

        const auto axis = [&](const char* name, const char* coefficient, const char* arm) {
            out_ << "<axis name=\"" << name << "\"><function name=\"simcore/total/" << coefficient
                 << "\"><product><property>aero/qbar-area</property><property>simcore/coefficient/" << coefficient << "</property>";
            if (*arm) out_ << "<property>metrics/" << arm << "</property>";
            out_ << "</product></function></axis>\n";
        };
        axis("X", "x", "");
        axis("Y", "y", "");
        axis("Z", "z", "");
        axis("ROLL", "l", "bw-ft");
        axis("PITCH", "m", "cbarw-ft");
        axis("YAW", "n", "bw-ft");
        out_ << "</aerodynamics>\n";
    }

    const Definition& aircraft_;
    const Definition* aero_;
    std::map<std::string, std::string> variables_;  // veri dosyasındaki ad -> JSBSim özelliği
    std::ostringstream out_;
};

}  // namespace

JsbsimFile::JsbsimFile(const Definition& aircraft) : text_(Writer(aircraft).Write()) {
    static std::atomic<unsigned> counter{0};
    const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    folder_ = std::filesystem::temp_directory_path() / ("simcore_jsbsim_" + std::to_string(stamp) + "_" + std::to_string(counter++));
    std::filesystem::create_directories(folder_);
    std::ofstream file(folder_ / (std::string(kName) + ".xml"), std::ios::binary);
    file << text_;
    if (!file.flush()) throw std::runtime_error("JSBSim dosyası yazılamadı: " + folder_.string());
}

JsbsimFile::~JsbsimFile() {
    std::error_code ignored;
    std::filesystem::remove_all(folder_, ignored);
}

}  // namespace simcore
