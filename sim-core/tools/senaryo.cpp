// Senaryoyu görüntüsüz çalıştırır: dosyayı denetler, istenirse izini yazar. Planlama ekranının önizlemesi de bunu kullanır.
// Kullanım: senaryo <veri kökleri, ; ile> <bölge klasörü> <senaryo.json> [süre_s] [iz.json]
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <fstream>
#include <iostream>
#include <map>

#include "simcore/scenario.h"

using namespace simcore;

int main(int argc, char** argv) {
    if (argc < 4) {
        std::fprintf(stderr, "kullanım: senaryo <veri kökleri, ; ile> <bölge klasörü> <senaryo.json> [süre_s] [iz.json]\n");
        return 2;
    }
    try {
        std::ifstream file(std::filesystem::path(argv[3]), std::ios::binary);
        if (!file) throw std::runtime_error(std::string("dosya açılamadı: ") + argv[3]);
        std::vector<std::filesystem::path> roots;
        for (std::string rest = argv[1]; !rest.empty();) {
            const std::size_t cut = rest.find(';');
            roots.emplace_back(rest.substr(0, cut));
            rest = cut == std::string::npos ? "" : rest.substr(cut + 1);
        }
        const Region region = Region::Load(argv[2]);
        const auto library = std::make_shared<const EntityLibrary>(roots);
        ScenarioRun run(Json::parse(file), region, library);
        const double seconds = argc > 4 ? std::atof(argv[4]) : 0;
        run.GetWorld().SetThreads(4);

        // İz: zaman, enlem, boylam, yükseklik, yön, hız ve alttaki arazi; sabit aralıkla. Uzun senaryoda da birkaç yüz nokta.
        const double every = std::max(1.0, seconds / 600);
        Json tracks = Json::object();
        for (const auto& a : run.Actors()) tracks[a.id] = Json::array();
        std::int64_t next = 0;
        const auto record = [&] {
            for (const auto& a : run.Actors()) {
                const State& s = run.GetWorld().Get(a.entity).GetState();
                const Geodetic g = region.frame.ToGeodetic(s.position);
                char at[160];
                std::snprintf(at, sizeof at, "[%.0f,%.6f,%.6f,%.1f,%.0f,%.1f,%.1f]", run.GetWorld().Time(), g.latitude, g.longitude, s.position.z,
                              s.HeadingDeg() + region.frame.Convergence(s.position), Norm(s.velocity), region.Ground(s.position.x, s.position.y));
                tracks[a.id].push_back(Json::parse(at));
            }
        };
        // Zaman çizelgesi: görevi değişen varlığın yeni durumu ve değiştiği an. Görev -1: tepki, görev sayısı: hepsi bitti.
        Json phases = Json::object();
        std::map<std::string, int> doing;
        const auto follow = [&] {
            for (const auto& a : run.Actors()) {
                const int task = a.mission->Reacting() ? -1 : a.mission->Current();
                const auto known = doing.find(a.id);
                if (known != doing.end() && known->second == task) continue;
                doing[a.id] = task;
                phases[a.id].push_back({{"t", std::round(run.GetWorld().Time() * 10) / 10}, {"task", task}, {"status", a.mission->Status()}});
            }
        };
        follow();
        const auto fuel = [&](const auto& a) {  // kg; yakıt hesabı olmayanda 0
            const auto packet = run.GetWorld().Get(a.entity).Packet();
            const Readout* left = packet.Find("fuel");
            return left ? std::round(left->value) : 0.0;
        };
        Json fuels = Json::object();
        for (const auto& a : run.Actors()) fuels[a.id] = {fuel(a)};
        while (run.GetWorld().Time() < seconds) {
            if (run.GetWorld().StepCount() >= next) {
                record();
                next += static_cast<std::int64_t>(every / World::kStep);
            }
            run.Step();
            follow();
        }
        record();
        Json status = Json::object();
        bool trouble = false;
        for (const auto& a : run.Actors()) {
            status[a.id] = a.mission->Status();
            fuels[a.id].push_back(fuel(a));
            trouble |= !a.mission->Problem().empty();
        }
        const Json out = {{"name", run.Name()}, {"seconds", run.GetWorld().Time()}, {"status", status}, {"phases", phases}, {"fuel", fuels}, {"tracks", tracks}};
        if (argc > 5) std::ofstream(std::filesystem::path(argv[5]), std::ios::binary) << out.dump();
        std::cout << "SENARYO " << run.Name() << ": " << run.Actors().size() << " varlık, " << run.GetWorld().Time() << " s\n" << status.dump(1) << "\n";
        return trouble ? 3 : 0;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "%s\n", e.what());
        return 1;
    }
}
