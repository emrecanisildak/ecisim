cmake_minimum_required(VERSION 3.25)
project(sim_core LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(SIMCORE_BUILD_TESTS "Testleri derle" ON)

# JSBSim: sabit kanatlı uçuşun hareket denklemleri. LGPL olduğu için DLL olarak bağlanır, kaynağı değiştirilmez.
include(FetchContent)
FetchContent_Declare(jsbsim
  URL https://github.com/JSBSim-Team/jsbsim/archive/refs/tags/v1.3.3.tar.gz
  URL_HASH SHA256=e102dadba6f7f2b4d2f1d056d0e25ae87fa350ef440d573e0151e6221de73a62
  DOWNLOAD_EXTRACT_TIMESTAMP OFF
)
FetchContent_GetProperties(jsbsim)
if(NOT jsbsim_POPULATED)
  FetchContent_Populate(jsbsim)
  set(BUILD_SHARED_LIBS ON)
  set(BUILD_DOCS OFF)
  set(BUILD_PYTHON_MODULE OFF)
  set(CMAKE_DISABLE_FIND_PACKAGE_PkgConfig ON)
  set(CMAKE_DISABLE_FIND_PACKAGE_CxxTest ON)
  add_subdirectory(${jsbsim_SOURCE_DIR} ${jsbsim_BINARY_DIR} EXCLUDE_FROM_ALL SYSTEM)
  # DLL, onu yükleyen programların yanında durur.
  set_target_properties(libJSBSim PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}
    ARCHIVE_OUTPUT_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR})
endif()

# Unreal'den bağımsız kitaplık. Unreal eklentisi (unreal/Plugins/SimCore) bunu bağlar.
add_library(simcore STATIC
  src/builtins.cpp
  src/core/cockpit_api.cpp
  src/core/definition.cpp
  src/core/definition_builder.cpp
  src/core/driver_api.cpp
  src/core/entity.cpp
  src/core/entity_library.cpp
  src/core/field_spec.cpp
  src/core/fit.cpp
  src/core/helicopter_api.cpp
  src/core/helicopter_pilot.cpp
  src/core/motion_model.cpp
  src/core/pilot_api.cpp
  src/core/subsystem.cpp
  src/core/world.cpp
  src/motion/airfoil.cpp
  src/motion/airframe.cpp
  src/motion/control_law.cpp
  src/motion/fixed_wing_model.cpp
  src/motion/fixed_wing_motion.cpp
  src/motion/ground_model.cpp
  src/motion/ground_motion.cpp
  src/motion/helicopter_forces.cpp
  src/motion/helicopter_model.cpp
  src/motion/helicopter_motion.cpp
  src/motion/jet_engine.cpp
  src/motion/jsbsim_aircraft.cpp
  src/motion/jsbsim_file.cpp
  src/motion/rotor.cpp
  src/motion/stability_augmentation.cpp
  src/motion/turboshaft.cpp
  src/subsystems/passive.cpp
)
target_include_directories(simcore PUBLIC include)
target_include_directories(simcore SYSTEM PUBLIC third_party)
target_precompile_headers(simcore PRIVATE <nlohmann/json.hpp> <map> <memory> <string> <vector>)

add_library(simcore_warnings INTERFACE)
if(MSVC)
  target_compile_options(simcore PUBLIC /utf-8)
  target_compile_options(simcore_warnings INTERFACE /W4 /permissive-)
else()
  target_compile_options(simcore_warnings INTERFACE -Wall -Wextra)
endif()
target_link_libraries(simcore PRIVATE $<BUILD_INTERFACE:simcore_warnings> libJSBSim)

add_executable(tanim tools/tanim.cpp)
target_link_libraries(tanim PRIVATE simcore simcore_warnings)

if(SIMCORE_BUILD_TESTS)
  enable_testing()
  foreach(name loader entity car aircraft helicopter)
    add_executable(test_${name} tests/test_${name}.cpp)
    target_link_libraries(test_${name} PRIVATE simcore simcore_warnings)
    target_compile_definitions(test_${name} PRIVATE SIMCORE_DATA_DIR="${CMAKE_CURRENT_SOURCE_DIR}/data")
    add_test(NAME ${name} COMMAND test_${name} "--test-case-exclude=500*")
  endforeach()
  # Kalabalık uçak ölçümü öbür uçak testleriyle aynı anda çalışabilsin diye ayrıdır.
  add_test(NAME aircraft_crowd COMMAND test_aircraft "--test-case=500*")
  add_test(NAME helicopter_crowd COMMAND test_helicopter "--test-case=500*")
  # Uçak ve helikopter testleri JSBSim bağdaştırıcısını, motor ve rotor modelini tek başına da sınar.
  target_include_directories(test_aircraft PRIVATE src)
  target_include_directories(test_helicopter PRIVATE src)
endif()
