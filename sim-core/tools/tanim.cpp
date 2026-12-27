// Denetim aracı: bir türün birleşmiş tanımını, değerlerin durumunu ve kaynağını yazar.
//   tanim <veri klasörü>              bütün dosyaları denetler
//   tanim <veri klasörü> <ad>         bir türü yazar
//   tanim <veri klasörü> <klasör> <ad>  ekipman veya parça yazar
#include <cstdio>
#include <exception>
#include <string>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

#include "simcore/entity_library.h"

using namespace simcore;

namespace {

// Izgara tablonun sayıları ekrana sığmaz; girdileri ve aralıkları yazılır.
std::string Summary(const Json& value) {
    if (!value.is_object()) return value.dump();
    std::string text = "tablo";
    for (std::size_t i = 0; i < value.at("inputs").size(); ++i) {
        const Json& points = value.at("points")[i];
        text += (i ? " x " : " ") + value.at("inputs")[i].get<std::string>() + "[" + std::to_string(points.size()) + ": " +
                points.front().dump() + " … " + points.back().dump() + "]";
    }
    return text;
}

void PrintValues(const Definition& definition, const Json& value, const std::string& path) {
    const bool is_grid = value.is_object() && value.contains("inputs") && value.contains("points") && value.contains("values");
    const bool is_list = value.is_array() && !value.empty() && value.front().is_object();
    if (value.is_object() && !is_grid) {
        for (const auto& [name, child] : value.items()) PrintValues(definition, child, path.empty() ? name : path + "." + name);
    } else if (is_list) {
        for (const Json& item : value) {
            const std::string key = item.contains("name") ? item.at("name") : item.at("mount");
            for (const auto& [name, child] : item.items())
                if (name != "name" && name != "mount") PrintValues(definition, child, path + "." + key + "." + name);
        }
    } else {
        const ValueSource source = definition.SourceOf(path);
        // Durum yalnızca sayılarda anlamlıdır; ad, seçenek ve parça adı ölçülmez.
        const bool numeric = is_grid || value.is_number() || (value.is_array() && !value.empty() && !value.front().is_string());
        std::printf("  %-38s %-10s %s%s%s\n", path.c_str(), numeric ? ToString(source.status) : "", Summary(value).c_str(),
                    source.source.empty() ? "" : "   <- ", source.source.c_str());
    }
}

void Print(const Definition& definition) {
    std::string lineage;
    for (const std::string& id : definition.Lineage()) lineage += (lineage.empty() ? "" : " > ") + id;
    std::printf("%s/%s  (%s)%s\n", definition.Kind().c_str(), definition.Id().c_str(), lineage.c_str(),
                definition.IsAbstract() ? "  [şablon]" : "");
    PrintValues(definition, definition.Data(), "");
    for (const std::string& warning : definition.Warnings()) std::printf("  UYARI %s\n", warning.c_str());
    for (const auto& [key, part] : definition.Parts()) {
        std::printf("\n");
        Print(*part);
    }
}

int CheckAll(const EntityLibrary& library, const std::filesystem::path& root) {
    int checked = 0, failed = 0, warnings = 0;
    for (const auto& entry : std::filesystem::directory_iterator(root)) {
        const std::string kind = entry.path().filename().string();
        if (!entry.is_directory() || kind == "fields") continue;
        for (const std::string& id : library.List(kind)) {
            ++checked;
            try {
                for (const std::string& warning : library.Load(kind, id)->Warnings()) {
                    std::printf("UYARI %s/%s: %s\n", kind.c_str(), id.c_str(), warning.c_str());
                    ++warnings;
                }
            } catch (const std::exception& e) {
                std::printf("HATA  %s\n", e.what());
                ++failed;
            }
        }
    }
    std::printf("%d dosya denetlendi, %d hatalı, %d uyarı\n", checked, failed, warnings);
    return failed ? 1 : 0;
}

}  // namespace

int main(int argc, char** argv) {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
#endif
    if (argc < 2 || argc > 4) {
        std::printf("Kullanım: tanim <veri klasörü> [[klasör] ad]\n");
        return 2;
    }
    try {
        const EntityLibrary library({argv[1]});
        if (argc == 2) return CheckAll(library, argv[1]);
        Print(argc == 3 ? *library.Entity(argv[2]) : *library.Load(argv[2], argv[3]));
        return 0;
    } catch (const std::exception& e) {
        std::printf("HATA  %s\n", e.what());
        return 1;
    }
}
