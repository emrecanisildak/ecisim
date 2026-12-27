// Dosyadaki adı koddaki sınıfa bağlar.
#pragma once

#include <functional>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace simcore {

class MotionModel;
class Subsystem;

template <class Base>
class Registry {
public:
    using Factory = std::function<std::unique_ptr<Base>()>;

    static Registry& Instance() {
        static Registry registry;
        return registry;
    }
    void Add(const std::string& name, Factory factory) {
        if (!factories_.emplace(name, std::move(factory)).second)
            throw std::logic_error("Aynı ad iki kez kaydedildi: " + name);
    }
    bool Has(const std::string& name) const { return factories_.count(name) != 0; }
    std::unique_ptr<Base> Create(const std::string& name) const {
        const auto it = factories_.find(name);
        if (it == factories_.end()) throw std::runtime_error("Kayıtlı olmayan ad: " + name);
        return it->second();
    }
    std::vector<std::string> Names() const {
        std::vector<std::string> names;
        for (const auto& [name, factory] : factories_) names.push_back(name);
        return names;
    }

private:
    std::map<std::string, Factory> factories_;
};

template <class Base>
struct Registration {
    Registration(const char* name, typename Registry<Base>::Factory factory) {
        Registry<Base>::Instance().Add(name, std::move(factory));
    }
};

#define SIMCORE_CONCAT2(a, b) a##b
#define SIMCORE_CONCAT(a, b) SIMCORE_CONCAT2(a, b)
#define REGISTER_MOTION(name, Class)                                                     \
    static const ::simcore::Registration<::simcore::MotionModel> SIMCORE_CONCAT(         \
        motion_registration_, __COUNTER__)(name, [] { return std::make_unique<Class>(); })
#define REGISTER_SUBSYSTEM(name, Class)                                                  \
    static const ::simcore::Registration<::simcore::Subsystem> SIMCORE_CONCAT(           \
        subsystem_registration_, __COUNTER__)(name, [] { return std::make_unique<Class>(); })

}  // namespace simcore
