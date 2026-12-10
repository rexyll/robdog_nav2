cmake_minimum_required(VERSION 3.8)
project(robodog_bringup)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY launch
  DESTINATION share/${PROJECT_NAME}
)

install(
  DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/../../config/nav2/
  DESTINATION share/${PROJECT_NAME}/config/nav2
)

install(
  PROGRAMS
    scripts/mock_navigation_simulator.py
    scripts/cmd_vel_arbiter.py
    scripts/docking_action_proxy.py
    scripts/action_gateway.py
  DESTINATION lib/${PROJECT_NAME}
)

install(
  FILES
    scripts/cmd_vel_arbiter_core.py
    scripts/cmd_vel_lease_core.py
    scripts/cmd_vel_authority_core.py
    scripts/docking_coordinator_core.py
    scripts/action_gateway_core.py
    scripts/coordinator_protocol_core.py
  DESTINATION lib/${PROJECT_NAME}
)


if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(
    test_cmd_vel_arbiter_core
    tests/test_cmd_vel_arbiter_core.py
  )

  ament_add_pytest_test(
    test_cmd_vel_lease_core
    tests/test_cmd_vel_lease_core.py
  )

  ament_add_pytest_test(
    test_coordinator_protocol_core
    tests/test_coordinator_protocol_core.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  ament_add_pytest_test(
    test_cmd_vel_authority_core
    tests/test_cmd_vel_authority_core.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  ament_add_pytest_test(
    test_docking_coordinator_core
    tests/test_docking_coordinator_core.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  ament_add_pytest_test(
    test_docking_action_proxy
    tests/test_docking_action_proxy.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  ament_add_pytest_test(
    test_action_gateway_core
    tests/test_action_gateway_core.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  # Isolate ROS graph integration tests from a concurrently running Nav2 stack.
  ament_add_pytest_test(
    test_action_gateway
    tests/test_action_gateway.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
    ENV
      "ROS_DOMAIN_ID=91"
  )
endif()

ament_package()
