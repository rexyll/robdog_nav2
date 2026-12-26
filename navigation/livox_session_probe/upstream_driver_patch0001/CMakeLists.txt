cmake_minimum_required(VERSION 3.16)
project(livox_pinned_driver_primitives_tests LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT DEFINED LIVOX_DRIVER_OVERLAY_ROOT OR NOT DEFINED LIVOX_DRIVER_SOURCE_ROOT)
  message(FATAL_ERROR "Set LIVOX_DRIVER_OVERLAY_ROOT and LIVOX_DRIVER_SOURCE_ROOT")
endif()
find_package(Threads REQUIRED)
add_executable(livox_pinned_driver_primitives_tests
  tests_test_pinned_driver_primitives.cpp
  ${LIVOX_DRIVER_OVERLAY_ROOT}/src/comm/ldq.cpp
  ${LIVOX_DRIVER_OVERLAY_ROOT}/src/comm/semaphore.cpp)
target_include_directories(livox_pinned_driver_primitives_tests PRIVATE
  ${LIVOX_DRIVER_OVERLAY_ROOT}/src
  ${LIVOX_DRIVER_SOURCE_ROOT}/src
  ${LIVOX_DRIVER_SOURCE_ROOT}/src/comm)
target_link_libraries(livox_pinned_driver_primitives_tests PRIVATE Threads::Threads)
enable_testing()
add_test(NAME livox_pinned_driver_primitives_tests COMMAND livox_pinned_driver_primitives_tests)
