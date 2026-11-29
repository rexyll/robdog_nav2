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
endif()

ament_package()
