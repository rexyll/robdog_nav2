cmake_minimum_required(VERSION 3.16)
project(robodog_localization_core VERSION 0.1.0 LANGUAGES CXX)

option(ROBODOG_LOCALIZATION_BUILD_TESTS "Build standalone reset coordinator tests" ON)
option(ROBODOG_LOCALIZATION_ENABLE_SANITIZERS "Enable AddressSanitizer and UndefinedBehaviorSanitizer" OFF)

add_library(robodog_localization_core src/reset_coordinator.cpp)
target_include_directories(robodog_localization_core PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)

install(TARGETS robodog_localization_core
  EXPORT robodog_localization_coreTargets
  ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
  LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
  RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(DIRECTORY include/
  DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
install(EXPORT robodog_localization_coreTargets
  FILE robodog_localization_coreTargets.cmake
  NAMESPACE robodog_localization_core::
  DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/robodog_localization_core)

configure_package_config_file(
  cmake/robodog_localization_coreConfig.cmake.in
  ${CMAKE_CURRENT_BINARY_DIR}/robodog_localization_coreConfig.cmake
  INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/robodog_localization_core)
write_basic_package_version_file(
  ${CMAKE_CURRENT_BINARY_DIR}/robodog_localization_coreConfigVersion.cmake
  VERSION ${PROJECT_VERSION}
  COMPATIBILITY SameMajorVersion)
install(FILES
  ${CMAKE_CURRENT_BINARY_DIR}/robodog_localization_coreConfig.cmake
  ${CMAKE_CURRENT_BINARY_DIR}/robodog_localization_coreConfigVersion.cmake
  DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/robodog_localization_core)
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

  add_executable(test_owner_thread_backend test/test_owner_thread_backend.cpp)
  target_link_libraries(test_owner_thread_backend PRIVATE robodog_localization_core Threads::Threads)
  target_compile_options(test_owner_thread_backend PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
  add_test(NAME owner_thread_backend_tests COMMAND test_owner_thread_backend)
endif()
