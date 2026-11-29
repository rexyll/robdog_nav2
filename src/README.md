# ROS 2 source workspace

The ROS 2 package slices currently scaffolded:

- `robodog_gnss_interfaces`: ordered GNSS transport ingress event message (`GnssIngressEvent`). It defines the wire contract.
- `robodog_gnss_transport`: libusb-backed GNSS USB ingress publisher. It owns the transport runtime, serializes queue consumption on one publisher thread, and publishes reliable ordered event messages. Real receiver/DDS stress validation remains pending.
- `robodog_lite3_bridge`: read-only state topic mock publisher and topic freshness diagnostics. It does not connect to the vendor SDK and never publishes cmd_vel.
- `robodog_localization_core`: ROS-independent C++17 estimator reset coordinator with standalone CMake exports and CTest coverage.
- `robodog_localization_interfaces`: ROSIDL contracts for estimator reset requests and localization epoch/status reporting.
- `robodog_localization_ros`: lifecycle-managed reset-control shell linked to the core and interfaces. It publishes diagnostics/status and exposes a fail-closed reset service; no estimator backend, Odometry/TF, or motion-command publisher exists yet.

Additional packages planned after hardware interface and safety contracts are confirmed:
- robodog_description
- robodog_bringup
- robodog_localization
- robodog_stereo_perception
- robodog_obstacle_perception
- robodog_nav2_bringup
- robodog_cmd_adapter
- robodog_diagnostics
- robodog_interfaces (only if standard ROS messages are insufficient)

Build and test details for the initial package are in src/robodog_lite3_bridge/README.md.

Do not place vendor SDK binaries, undocumented firmware, or model weights with unclear redistribution terms into this public source tree.
