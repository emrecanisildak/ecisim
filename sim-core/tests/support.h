// Testlerin ortak parçaları: geçici veri klasörü ve fizik içermeyen deneme hareket modeli.
#pragma once

#include <atomic>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <memory>
#include <random>
#include <string>

#include "simcore/entity_library.h"
#include "simcore/motion_model.h"

namespace test {

inline std::filesystem::path ShippedData() { return SIMCORE_DATA_DIR; }

// Ortak alan listelerini gerçek veri klasöründen alır; türleri test kendisi yazar.
class TempData {
public:
    TempData() {
        static std::atomic<int> counter{0};
        root_ = std::filesystem::temp_directory_path() /
                ("simcore_" + std::to_string(std::random_device{}()) + "_" + std::to_string(counter++));
        std::filesystem::create_directories(root_ / "fields/motion");
        for (const char* name : {"entities.json", "equipment.json", "fits.json"})
            std::filesystem::copy_file(ShippedData() / "fields" / name, root_ / "fields" / name);
        std::filesystem::copy(ShippedData() / "fields/equipment", root_ / "fields/equipment", std::filesystem::copy_options::recursive);
        Write("fields/motion/test_motion.json", R"({"fields": {
            "mass_includes_crew": {"type": "bool", "required": true},
            "mass_kg": {"type": "number", "unit": "kg", "min": 1, "max": 1000, "required": true},
            "inertia": {"type": "numbers", "size": 3, "depends_on": ["mass_kg", "axles.*.x_m"]},
            "curve": {"type": "table", "columns": 2},
            "map": {"type": "grid"},
            "body": {"type": "object", "fields": {
                "length_m": {"type": "number"}, "width_m": {"type": "number", "default": 2}}},
            "engine": {"type": "part", "part": "engine"},
            "axles": {"type": "list", "fields": {
                "name": {"type": "text", "required": true},
                "x_m": {"type": "number", "required": true},
                "steer": {"type": "number", "default": 0}}}
        }})");
        Write("fields/parts/engine.json", R"({"fields": {"power_w": {"type": "number", "required": true}}})");
    }
    ~TempData() {
        std::error_code ignored;
        std::filesystem::remove_all(root_, ignored);
    }
    TempData(const TempData&) = delete;
    TempData& operator=(const TempData&) = delete;

    void Write(const std::string& relative, const std::string& text) const {
        std::filesystem::create_directories((root_ / relative).parent_path());
        std::ofstream(root_ / relative, std::ios::binary) << text;
    }
    const std::filesystem::path& Root() const { return root_; }
    std::shared_ptr<simcore::EntityLibrary> Library() const {
        return std::make_shared<simcore::EntityLibrary>(std::vector<std::filesystem::path>{root_});
    }

private:
    std::filesystem::path root_;
};

// Verilen kuvvetle ağırlık merkezini ilerletir; toplam kütleyi ve kuvveti dışarı verir.
class TestMotion : public simcore::MotionModel {
public:
    void Configure(const simcore::Definition& definition) override { hull_mass_ = definition.Number("mass_kg"); }
    void Reset(const simcore::StartState& start, const simcore::Environment&) override {
        state_ = {};
        state_.position = start.position;
        state_.orientation = simcore::OrientationFrom(start.heading_deg, {0, 0, 1});
        state_.velocity = state_.orientation.ToMatrix() * simcore::Vec3{start.speed, 0, 0};
        state_.on_ground = start.position.z <= 0;
    }
    void Step(const simcore::Contributions& c, const std::vector<double>& commands, const simcore::Environment&, double dt) override {
        total_ = c;
        push_ = commands.at(0);
        state_.velocity += state_.orientation.ToMatrix() * c.force * (dt / (hull_mass_ + c.mass));
        state_.position += state_.velocity * dt;
    }
    const simcore::State& GetState() const override { return state_; }
    simcore::ControlList Controls() const override { return {{"push", simcore::ControlType::Continuous, -1, 1, {}}}; }
    void WriteReadouts(simcore::ReadoutList& out) const override {
        const auto add = [&](const char* name, double value) { out.push_back({name, value, "", simcore::ReadoutGroup::Instructor, ""}); };
        add("mass", hull_mass_ + total_.mass);
        add("push", push_);
        add("moment_z", total_.moment.z);
        add("inertia_x", total_.inertia.m[0][0]);
        add("cg_x", total_.mass_moment.x / (hull_mass_ + total_.mass));
    }

private:
    double hull_mass_ = 0, push_ = 0;
    simcore::State state_;
    simcore::Contributions total_;
};

}  // namespace test
