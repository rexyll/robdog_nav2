cmake_minimum_required(VERSION 3.16)
project(robodog_localization_core LANGUAGES CXX)

option(ROBODOG_LOCALIZATION_BUILD_TESTS "Build standalone reset coordinator tests" ON)
option(ROBODOG_LOCALIZATION_ENABLE_SANITIZERS "Enable AddressSanitizer and UndefinedBehaviorSanitizer" OFF)

add_library(robodog_localization_core src/reset_coordinator.cpp)
target_include_directories(robodog_localization_core PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>)
target_compile_features(robodog_localization_core PUBLIC cxx_std_17)
target_compile_options(robodog_localization_core PRIVATE -Wall -Wextra -Wpedantic -Wconversion)

if(ROBODOG_LOCALIZATION_ENABLE_SANITIZERS AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(robodog_localization_core PUBLIC -fsanitize=address,undefined -fno-omit-frame-pointer)
  target_link_options(robodog_localization_core PUBLIC -fsanitize=address,undefined)
endif()

if(ROBODOG_LOCALIZATION_BUILD_TESTS)
  find_package(Threads REQUIRED)
  enable_testing()
  add_executable(test_reset_coordinator test/test_reset_coordinator.cpp)
  target_link_libraries(test_reset_coordinator PRIVATE robodog_localization_core Threads::Threads)
  target_compile_options(test_reset_coordinator PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
  add_test(NAME reset_coordinator_tests COMMAND test_reset_coordinator)

  add_executable(test_covariance_psd test/test_covariance_psd.cpp)
  target_link_libraries(test_covariance_psd PRIVATE robodog_localization_core)
  target_compile_options(test_covariance_psd PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
  add_test(NAME covariance_psd_oracle_tests COMMAND test_covariance_psd)
endif()
