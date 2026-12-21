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
    scripts/command_coordinator.py
    scripts/navigation_input_monitor.py
  DESTINATION lib/${PROJECT_NAME}
)

install(
  FILES
    scripts/cmd_vel_arbiter_core.py
    scripts/safe_multi_threaded_executor.py
    scripts/cmd_vel_lease_core.py
    scripts/cmd_vel_authority_core.py
    scripts/docking_coordinator_core.py
    scripts/command_coordinator_core.py
    scripts/action_gateway_core.py
    scripts/coordinator_protocol_core.py
    scripts/cmd_vel_protocol_authority_core.py
    scripts/footprint_freshness_core.py
    scripts/footprint_message_validator.py
    scripts/footprint_stream_core.py
    scripts/footprint_motion_gate_core.py
    scripts/navigation_input_contract_core.py
  DESTINATION lib/${PROJECT_NAME}
)


if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(
    test_cmd_vel_arbiter_core
    tests/test_cmd_vel_arbiter_core.py
  )

  ament_add_pytest_test(
    test_safe_multi_threaded_executor
    tests/test_safe_multi_threaded_executor.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
    ENV
      "ROS_DOMAIN_ID=90"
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
  test_footprint_freshness_core
  tests/test_footprint_freshness_core.py
  APPEND_ENV
    "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  ament_add_pytest_test(
    test_footprint_message_validator
    tests/test_footprint_message_validator.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  ament_add_pytest_test(
    test_footprint_stream_core
    tests/test_footprint_stream_core.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  ament_add_pytest_test(
    test_footprint_motion_gate_core
    tests/test_footprint_motion_gate_core.py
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
    test_cmd_vel_protocol_authority_core
    tests/test_cmd_vel_protocol_authority_core.py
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
    test_command_coordinator_core
    tests/test_command_coordinator_core.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  # Keep fake docking Action servers isolated from any Nav2 graph.
  ament_add_pytest_test(
    test_docking_action_proxy
    tests/test_docking_action_proxy.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
    ENV
      "ROS_DOMAIN_ID=87"
  )

  ament_add_pytest_test(
    test_action_gateway_core
    tests/test_action_gateway_core.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )

  ament_add_pytest_test(
    test_navigation_authority_integration
    tests/test_navigation_authority_integration.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts:${CMAKE_CURRENT_SOURCE_DIR}/tests"
    ENV
      "ROS_DOMAIN_ID=93"
  )

  ament_add_pytest_test(
    test_docking_authority_integration
    tests/test_docking_authority_integration.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts:${CMAKE_CURRENT_SOURCE_DIR}/tests"
    ENV
      "ROS_DOMAIN_ID=94"
  )

  ament_add_pytest_test(
    test_undocking_authority_integration
    tests/test_undocking_authority_integration.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts:${CMAKE_CURRENT_SOURCE_DIR}/tests"
    ENV
      "ROS_DOMAIN_ID=95"
  )

  # Isolate Footprint publisher fault injection from every running ROS graph.
  ament_add_pytest_test(
    test_footprint_fault_injection_integration
    tests/test_footprint_fault_injection_integration.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts:${CMAKE_CURRENT_SOURCE_DIR}/tests"
    ENV
      "ROS_DOMAIN_ID=96"
  )

  # Exercise the real Arbiter -> Velocity Smoother -> Collision Monitor chain.
  # The test launches its nodes in an isolated ROS Domain and has no base consumer.
  ament_add_pytest_test(
    test_velocity_safety_pipeline_integration
    tests/test_velocity_safety_pipeline_integration.py
    ENV
      "ROS_DOMAIN_ID=98"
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

  ament_add_pytest_test(
    test_gateway_heartbeat_loss_integration
    tests/test_gateway_heartbeat_loss_integration.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts:${CMAKE_CURRENT_SOURCE_DIR}/tests"
    ENV
      "ROS_DOMAIN_ID=89"
  )

  ament_add_pytest_test(
    test_navigation_input_contract_core
    tests/test_navigation_input_contract_core.py
    APPEND_ENV
      "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts"
  )
endif()

ament_package()
