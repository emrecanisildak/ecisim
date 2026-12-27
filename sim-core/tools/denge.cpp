// Bir uçağın veya helikopterin verilen irtifa ve hızda düz uçuş dengesini yazar: "tür dengede_mi gaz hücum_açısı", helikopterde "tork burun_açısı".
// Veri üreticileri azami hız ayarını bununla yapar (tools/veri/kutuphane/uret.py --ayarla).
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <memory>

#include "simcore/entity_library.h"
#include "simcore/world.h"

int main(int argc, char** argv) {
    if (argc < 5 || (argc - 2) % 3 != 0) {
        std::fprintf(stderr, "kullanım: denge <data klasörü> <tür> <irtifa m> <hız m/s> [<tür> <irtifa> <hız> ...]\n");
        return 2;
    }
    try {
        const auto library = std::make_shared<const simcore::EntityLibrary>(std::vector<std::filesystem::path>{argv[1]});
        for (int i = 2; i < argc; i += 3) {
            simcore::World world(library);
            simcore::StartState start;
            start.position = {0, 0, std::atof(argv[i + 1])};
            start.speed = std::atof(argv[i + 2]);
            start.engine_on = true;
            simcore::Entity& entity = world.Get(world.Spawn(argv[i], "", start));
            world.Step();
            const simcore::StatePacket now = entity.Packet();
            const bool rotor = now.Find("rotor_speed") != nullptr;
            std::printf("%s %d %.6f %.4f\n", argv[i], now.Value("trimmed") != 0, rotor ? now.Value("torque") / 100 : now.Value("trim_throttle"), now.Value(rotor ? "pitch" : "alpha"));
        }
    } catch (const std::exception& error) {
        std::fprintf(stderr, "%s\n", error.what());
        return 1;
    }
    return 0;
}
