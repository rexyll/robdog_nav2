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

  # These standalone concurrency tests do not link the parser library, so
  # propagate sanitizer instrumentation to them explicitly.
  if(ROBODOG_ENABLE_SANITIZERS AND CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    foreach(test_target test_shutdown_semaphore test_mutex_ring_queue)
      target_compile_options(${test_target} PRIVATE
        -fsanitize=address,undefined -fno-omit-frame-pointer)
      target_link_options(${test_target} PRIVATE -fsanitize=address,undefined)
    endforeach()
  endif()
endif()
