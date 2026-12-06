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
  PROGRAMS scripts/mock_navigation_simulator.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
