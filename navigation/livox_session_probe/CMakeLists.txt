cmake_minimum_required(VERSION 3.16)
project(robodog_livox_session_probe LANGUAGES CXX)

find_package(Threads REQUIRED)

option(ROBODOG_BUILD_TESTS "Build standalone CTest targets" ON)
option(ROBODOG_ENABLE_SANITIZERS "Enable AddressSanitizer and UndefinedBehaviorSanitizer" OFF)

add_library(robodog_livox_session_parser
  src/internal_info_parser.cpp
  src/device_metadata_registry.cpp
  src/sample_association.cpp)
target_include_directories(robodog_livox_session_parser PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>)
target_compile_features(robodog_livox_session_parser PUBLIC cxx_std_17)
target_compile_options(robodog_livox_session_parser PRIVATE
  -Wall -Wextra -Wpedantic -Wconversion)

if(ROBODOG_ENABLE_SANITIZERS AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(robodog_livox_session_parser PUBLIC
    -fsanitize=address,undefined -fno-omit-frame-pointer)
  target_link_options(robodog_livox_session_parser PUBLIC
    -fsanitize=address,undefined)
endif()

if(ROBODOG_BUILD_TESTS)
  enable_testing()
  add_executable(test_internal_info_parser tests/test_internal_info_parser.cpp)
  target_link_libraries(test_internal_info_parser PRIVATE robodog_livox_session_parser)
  target_compile_options(test_internal_info_parser PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME livox_internal_info_parser_tests COMMAND test_internal_info_parser)

  add_executable(test_device_metadata_registry tests/test_device_metadata_registry.cpp)
  target_link_libraries(test_device_metadata_registry PRIVATE robodog_livox_session_parser)
  target_compile_options(test_device_metadata_registry PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME livox_device_metadata_registry_tests COMMAND test_device_metadata_registry)

  add_executable(test_sample_association tests/test_sample_association.cpp)
  target_link_libraries(test_sample_association PRIVATE robodog_livox_session_parser Threads::Threads)
  target_compile_options(test_sample_association PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME livox_sample_association_tests COMMAND test_sample_association)

  add_executable(test_pointlio_associated_sample_ingress
    tests/test_pointlio_associated_sample_ingress.cpp)
  target_link_libraries(test_pointlio_associated_sample_ingress PRIVATE
    robodog_livox_session_parser Threads::Threads)
  target_compile_features(test_pointlio_associated_sample_ingress PRIVATE cxx_std_17)
  target_compile_options(test_pointlio_associated_sample_ingress PRIVATE
    -Wall -Wextra -Wpedantic)
  add_test(NAME pointlio_associated_sample_ingress_tests
    COMMAND test_pointlio_associated_sample_ingress)

  add_executable(test_shutdown_semaphore tests/test_shutdown_semaphore.cpp)
  target_include_directories(test_shutdown_semaphore PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include)
  target_link_libraries(test_shutdown_semaphore PRIVATE Threads::Threads)
  target_compile_options(test_shutdown_semaphore PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME livox_shutdown_semaphore_tests COMMAND test_shutdown_semaphore)

  add_executable(test_mutex_ring_queue tests/test_mutex_ring_queue.cpp)
  target_include_directories(test_mutex_ring_queue PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include)
  target_link_libraries(test_mutex_ring_queue PRIVATE Threads::Threads)
  target_compile_options(test_mutex_ring_queue PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME livox_mutex_ring_queue_tests COMMAND test_mutex_ring_queue)

  add_executable(test_device_discovery_queue tests/test_device_discovery_queue.cpp)
  target_include_directories(test_device_discovery_queue PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include)
  target_link_libraries(test_device_discovery_queue PRIVATE Threads::Threads)
  target_compile_features(test_device_discovery_queue PRIVATE cxx_std_17)
  target_compile_options(test_device_discovery_queue PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME livox_device_discovery_queue_tests COMMAND test_device_discovery_queue)

  # These standalone concurrency tests do not link the parser library, so
  # propagate sanitizer instrumentation to them explicitly.
  if(ROBODOG_ENABLE_SANITIZERS AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    foreach(test_target test_shutdown_semaphore test_mutex_ring_queue test_device_discovery_queue)
      target_compile_options(${test_target} PRIVATE
        -fsanitize=address,undefined -fno-omit-frame-pointer)
      target_link_options(${test_target} PRIVATE -fsanitize=address,undefined)
    endforeach()
  endif()
endif()

# Optional integration tests compile the actual queue implementations from a
# separately patched, pinned livox_ros_driver2 checkout. This avoids testing a
# reimplementation or a copied queue model.
set(ROBODOG_DRIVER_ROOT "" CACHE PATH
  "Root of the pinned and overlaid livox_ros_driver2 source checkout")
if(ROBODOG_BUILD_TESTS AND ROBODOG_DRIVER_ROOT)
  find_program(ROBODOG_GIT_EXECUTABLE git)
  if(NOT ROBODOG_GIT_EXECUTABLE)
    message(FATAL_ERROR "git is required for the pinned driver queue tests")
  endif()
  execute_process(
    COMMAND ${ROBODOG_GIT_EXECUTABLE} -C "${ROBODOG_DRIVER_ROOT}" rev-parse HEAD
    RESULT_VARIABLE driver_git_result
    OUTPUT_VARIABLE driver_git_head
    OUTPUT_STRIP_TRAILING_WHITESPACE
    ERROR_QUIET)
  if(NOT driver_git_result EQUAL 0 OR
     NOT driver_git_head STREQUAL "13eb05e4e6dd7a765b934d0c5fd6236676a57b49")
    message(FATAL_ERROR
      "ROBODOG_DRIVER_ROOT must be a git checkout at pinned Livox driver commit 13eb05e4e6dd7a765b934d0c5fd6236676a57b49")
  endif()

  foreach(required_file
      src/comm/ldq.cpp
      src/comm/lidar_imu_data_queue.cpp
      src/robodog_livox_session/sample_association.cpp
      src/robodog_livox_session/device_metadata_registry.cpp
      src/robodog_livox_session/internal_info_parser.cpp)
    if(NOT EXISTS "${ROBODOG_DRIVER_ROOT}/${required_file}")
      message(FATAL_ERROR
        "ROBODOG_DRIVER_ROOT is missing required overlaid source: ${required_file}")
    endif()
  endforeach()

  add_executable(test_driver_queue_association
    tests/test_driver_queue_association.cpp
    "${ROBODOG_DRIVER_ROOT}/src/comm/ldq.cpp"
    "${ROBODOG_DRIVER_ROOT}/src/comm/lidar_imu_data_queue.cpp"
    "${ROBODOG_DRIVER_ROOT}/src/robodog_livox_session/sample_association.cpp"
    "${ROBODOG_DRIVER_ROOT}/src/robodog_livox_session/device_metadata_registry.cpp"
    "${ROBODOG_DRIVER_ROOT}/src/robodog_livox_session/internal_info_parser.cpp")
  target_include_directories(test_driver_queue_association PRIVATE
    "${ROBODOG_DRIVER_ROOT}/src"
    "${ROBODOG_DRIVER_ROOT}/src/robodog_livox_session/include")
  target_link_libraries(test_driver_queue_association PRIVATE Threads::Threads)
  target_compile_features(test_driver_queue_association PRIVATE cxx_std_17)
  target_compile_options(test_driver_queue_association PRIVATE
    -Wall -Wextra -Wpedantic)
  if(ROBODOG_ENABLE_SANITIZERS AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(test_driver_queue_association PRIVATE
      -fsanitize=address,undefined -fno-omit-frame-pointer)
    target_link_options(test_driver_queue_association PRIVATE
      -fsanitize=address,undefined)
  endif()
  add_test(NAME livox_pinned_driver_queue_association_tests
    COMMAND test_driver_queue_association)
  # The driver shutdown test exercises the terminal-close API introduced by
  # apply_driver_shutdown_overlay.py. A base sample-association-only checkout
  # intentionally retains upstream Semaphore::Wait() -> void and has no
  # Close(); do not try to compile the shutdown-overlay test against it.
  file(READ "${ROBODOG_DRIVER_ROOT}/src/comm/semaphore.h"
    driver_semaphore_header)
  file(READ "${ROBODOG_DRIVER_ROOT}/src/comm/semaphore.cpp"
    driver_semaphore_source)
  set(driver_shutdown_api_complete FALSE)
  if(driver_semaphore_header MATCHES "bool[ \\t]+Wait\\(\\)" AND
     driver_semaphore_header MATCHES "void[ \\t]+Close\\(\\)" AND
     driver_semaphore_source MATCHES "bool[ \\t]+Semaphore::Wait\\(\\)" AND
     driver_semaphore_source MATCHES "void[ \\t]+Semaphore::Close\\(\\)")
    set(driver_shutdown_api_complete TRUE)
  endif()
  if(driver_shutdown_api_complete)
    add_executable(test_driver_shutdown_semaphore
      tests/test_driver_shutdown_semaphore.cpp
      "${ROBODOG_DRIVER_ROOT}/src/comm/semaphore.cpp")
    target_include_directories(test_driver_shutdown_semaphore PRIVATE
      "${ROBODOG_DRIVER_ROOT}/src/comm")
    target_link_libraries(test_driver_shutdown_semaphore PRIVATE Threads::Threads)
    target_compile_features(test_driver_shutdown_semaphore PRIVATE cxx_std_11)
    target_compile_options(test_driver_shutdown_semaphore PRIVATE
      -Wall -Wextra -Wpedantic)
    if(ROBODOG_ENABLE_SANITIZERS AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
      target_compile_options(test_driver_shutdown_semaphore PRIVATE
        -fsanitize=address,undefined -fno-omit-frame-pointer)
      target_link_options(test_driver_shutdown_semaphore PRIVATE -fsanitize=address,undefined)
    endif()
    add_test(NAME livox_pinned_driver_shutdown_semaphore_tests
      COMMAND test_driver_shutdown_semaphore)
  else()
    if(driver_semaphore_header MATCHES "bool[ \\t]+Wait\\(\\)" OR
       driver_semaphore_header MATCHES "void[ \\t]+Close\\(\\)" OR
       driver_semaphore_source MATCHES "Semaphore::Close")
      message(FATAL_ERROR
        "Driver Semaphore shutdown overlay is partially applied; use a fresh pinned checkout and apply the complete shutdown overlay")
    endif()
    message(STATUS
      "Skipping livox_pinned_driver_shutdown_semaphore_tests: apply_driver_shutdown_overlay.py has not been applied to ROBODOG_DRIVER_ROOT")
  endif()
endif()
