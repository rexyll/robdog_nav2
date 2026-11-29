cmake_minimum_required(VERSION 3.16)
project(robodog_localization_ros LANGUAGES CXX)

find_package(ament_cmake REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(robodog_localization_core REQUIRED CONFIG)
find_package(robodog_localization_interfaces REQUIRED)

add_executable(localization_adapter_node src/localization_adapter_node.cpp)
target_compile_features(localization_adapter_node PRIVATE cxx_std_17)
target_compile_options(localization_adapter_node PRIVATE
  -Wall -Wextra -Wpedantic -Wconversion)
target_link_libraries(localization_adapter_node
  robodog_localization_core::robodog_localization_core)
ament_target_dependencies(localization_adapter_node
  diagnostic_msgs
  rclcpp
  rclcpp_lifecycle
  robodog_localization_interfaces)

install(TARGETS localization_adapter_node
  DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(launch_testing_ament_cmake REQUIRED)
  add_executable(localization_adapter_fake_backend_test_node src/localization_adapter_node.cpp)
  target_compile_features(localization_adapter_fake_backend_test_node PRIVATE cxx_std_17)
  target_compile_definitions(localization_adapter_fake_backend_test_node PRIVATE
    ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND=1)
  target_compile_options(localization_adapter_fake_backend_test_node PRIVATE
    -Wall -Wextra -Wpedantic -Wconversion)
  target_link_libraries(localization_adapter_fake_backend_test_node
    robodog_localization_core::robodog_localization_core)
  ament_target_dependencies(localization_adapter_fake_backend_test_node
    diagnostic_msgs rclcpp rclcpp_lifecycle robodog_localization_interfaces)
  install(TARGETS localization_adapter_fake_backend_test_node
    DESTINATION lib/${PROJECT_NAME})
  add_executable(localization_adapter_fake_context_failure_test_node src/localization_adapter_node.cpp)
  target_compile_features(localization_adapter_fake_context_failure_test_node PRIVATE cxx_std_17)
  target_compile_definitions(localization_adapter_fake_context_failure_test_node PRIVATE
    ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND=1 ROBODOG_LOCALIZATION_TEST_FAIL_CONTEXT=1)
  target_compile_options(localization_adapter_fake_context_failure_test_node PRIVATE
    -Wall -Wextra -Wpedantic -Wconversion)
  target_link_libraries(localization_adapter_fake_context_failure_test_node
    robodog_localization_core::robodog_localization_core)
  ament_target_dependencies(localization_adapter_fake_context_failure_test_node
    diagnostic_msgs rclcpp rclcpp_lifecycle robodog_localization_interfaces)
  install(TARGETS localization_adapter_fake_context_failure_test_node
    DESTINATION lib/${PROJECT_NAME})
  add_launch_test(test/test_localization_adapter.launch.py TIMEOUT 60)
  add_launch_test(test/test_localization_adapter_fake_backend.launch.py TIMEOUT 60)
  add_launch_test(test/test_localization_adapter_fake_context_failure.launch.py TIMEOUT 60)

  function(add_localization_fake_failure_target target_name failure_definition)
    add_executable(${target_name} src/localization_adapter_node.cpp)
    target_compile_features(${target_name} PRIVATE cxx_std_17)
    target_compile_definitions(${target_name} PRIVATE
      ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND=1 ${failure_definition}=1)
    target_compile_options(${target_name} PRIVATE
      -Wall -Wextra -Wpedantic -Wconversion)
    target_link_libraries(${target_name}
      robodog_localization_core::robodog_localization_core)
    ament_target_dependencies(${target_name}
      diagnostic_msgs rclcpp rclcpp_lifecycle robodog_localization_interfaces)
    install(TARGETS ${target_name} DESTINATION lib/${PROJECT_NAME})
  endfunction()

  add_localization_fake_failure_target(
    localization_adapter_fake_state_failure_test_node
    ROBODOG_LOCALIZATION_TEST_FAIL_STATE)
  add_localization_fake_failure_target(
    localization_adapter_fake_covariance_failure_test_node
    ROBODOG_LOCALIZATION_TEST_FAIL_COVARIANCE)
  add_localization_fake_failure_target(
    localization_adapter_fake_readback_failure_test_node
    ROBODOG_LOCALIZATION_TEST_FAIL_READBACK)
  add_localization_fake_failure_target(
    localization_adapter_fake_readback_mismatch_test_node
    ROBODOG_LOCALIZATION_TEST_MISMATCH_READBACK)

  add_launch_test(test/test_localization_adapter_reset_failure_matrix.launch.py TIMEOUT 90)
endif()

ament_package()
