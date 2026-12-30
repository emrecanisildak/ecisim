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
  src/core/decoys.cpp
  src/core/definition.cpp
  src/core/definition_builder.cpp
  src/core/driver_api.cpp
  src/core/drone_operator_api.cpp
  src/core/crew_lights.cpp
  src/core/entity.cpp
  src/core/entity_library.cpp
  src/core/field_spec.cpp
  src/core/fit.cpp
  src/core/geo.cpp
  src/core/height_map.cpp
  src/core/helicopter_api.cpp
  src/core/helicopter_pilot.cpp
  src/core/lights.cpp
  src/core/mission.cpp
  src/core/motion_model.cpp
  src/core/mover.cpp
  src/core/person_api.cpp
  src/core/person_tasks.cpp
  src/core/pilot_api.cpp
  src/core/scenario.cpp
  src/core/detour.cpp
  src/core/solid_map.cpp
  src/core/subsystem.cpp
  src/core/uav_operator_api.cpp
  src/core/weather.cpp
  src/core/world.cpp
  src/motion/airfoil.cpp
  src/motion/airframe.cpp
  src/motion/control_law.cpp
  src/motion/fixed_wing_model.cpp
  src/motion/fixed_wing_motion.cpp
  src/motion/flight_computer.cpp
  src/motion/ground_model.cpp
  src/motion/ground_motion.cpp
  src/motion/helicopter_forces.cpp
  src/motion/helicopter_model.cpp
  src/motion/helicopter_motion.cpp
  src/motion/human_model.cpp
  src/motion/human_motion.cpp
  src/motion/jet_engine.cpp
  src/motion/jsbsim_aircraft.cpp
  src/motion/jsbsim_file.cpp
  src/motion/multirotor_controller.cpp
  src/motion/multirotor_forces.cpp
  src/motion/multirotor_motion.cpp
  src/motion/propeller_engine.cpp
  src/motion/rotor.cpp
  src/motion/stability_augmentation.cpp
  src/motion/turboshaft.cpp
  src/subsystems/drone_subsystems.cpp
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
find_package(Threads REQUIRED)
target_link_libraries(simcore PUBLIC Threads::Threads PRIVATE $<BUILD_INTERFACE:simcore_warnings> libJSBSim)

add_executable(tanim tools/tanim.cpp)
target_link_libraries(tanim PRIVATE simcore simcore_warnings)
add_executable(denge tools/denge.cpp)
target_link_libraries(denge PRIVATE simcore simcore_warnings)
add_executable(senaryo tools/senaryo.cpp)
target_link_libraries(senaryo PRIVATE simcore simcore_warnings)
add_executable(model tools/model.cpp)
target_link_libraries(model PRIVATE simcore simcore_warnings)

if(SIMCORE_BUILD_TESTS)
  enable_testing()
  foreach(name loader entity lights car heavy aircraft helicopter uav drone human library surroundings scenario decoys)
    add_executable(test_${name} tests/test_${name}.cpp)
    target_link_libraries(test_${name} PRIVATE simcore simcore_warnings)
    target_compile_definitions(test_${name} PRIVATE SIMCORE_DATA_DIR="${CMAKE_CURRENT_SOURCE_DIR}/data")
    add_test(NAME ${name} COMMAND test_${name} "--test-case-exclude=500*,1000*")
  endforeach()
  # Uzun uçuşlar: aynı anda koşabilsinler diye her durum ayrı girdidir.
  add_executable(test_mission tests/test_mission.cpp)
  target_link_libraries(test_mission PRIVATE simcore simcore_warnings)
  target_compile_definitions(test_mission PRIVATE SIMCORE_DATA_DIR="${CMAKE_CURRENT_SOURCE_DIR}/data")
  set(mission_cases Rota:* Bekleme:* Kol:* *keser* *tarama* Kalk*)
  set(mission_names route hold formation evade area runway)
  foreach(name pattern IN ZIP_LISTS mission_names mission_cases)
    add_test(NAME mission_${name} COMMAND test_mission "--test-case=${pattern}")
  endforeach()

  # Kalabalık uçak ölçümü öbür uçak testleriyle aynı anda çalışabilsin diye ayrıdır.
  add_test(NAME aircraft_crowd COMMAND test_aircraft "--test-case=500*")
  add_test(NAME helicopter_crowd COMMAND test_helicopter "--test-case=500*")
  add_test(NAME uav_crowd COMMAND test_uav "--test-case=500*")
  add_test(NAME drone_crowd COMMAND test_drone "--test-case=500*")
  add_test(NAME human_crowd COMMAND test_human "--test-case=1000*")
  # Süre sınırı olan ölçüm; yanında başka test çalışırsa yanıltır.
  set_tests_properties(human_crowd PROPERTIES RUN_SERIAL ON)
  # Uçak, helikopter ve drone testleri JSBSim bağdaştırıcısını, motor ve rotor modelini tek başına da sınar.
  target_include_directories(test_aircraft PRIVATE src)
  target_include_directories(test_helicopter PRIVATE src)
  target_include_directories(test_drone PRIVATE src)
endif()
