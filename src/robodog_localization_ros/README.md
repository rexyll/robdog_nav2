# robodog_localization_ros

ROS 2 lifecycle boundary for `robodog_localization_core`.

## Current implementation stage

This package is deliberately a **diagnostics-only integration shell**. It links the
ROS-independent reset coordinator library and provides a lifecycle-managed node.
It does not yet instantiate a production `ResetBackend`.

After configure + activate, the node publishes
`diagnostic_msgs/DiagnosticArray` on
`/diagnostics/robodog_localization` at 1 Hz. The status explicitly reports:

- backend and reset backend unavailable;
- estimator output disabled;
- no Odometry or TF publication;
- no robot motion command publication.

The warning status is expected. It is not a runtime localization failure and
must not be interpreted as a functioning estimator. The launch test exercises
configure/activate/deactivate/cleanup, checks the fail-closed diagnostic fields,
and verifies that diagnostics is the node's only publisher.

## Build

From a ROS 2 Jazzy environment with the workspace dependencies available:

```bash
colcon build --packages-up-to robodog_localization_ros
source install/setup.bash
colcon test --packages-select robodog_localization_ros
colcon test-result --verbose
```

The core remains a standalone CMake package with no ROS headers or ROS runtime
dependencies. Its exported CMake target is consumed by this ROS package.

## Run and inspect lifecycle

```bash
ros2 launch robodog_localization_ros localization_adapter.launch.py
```

In another sourced terminal:

```bash
ros2 lifecycle get /robodog_localization_adapter
ros2 lifecycle set /robodog_localization_adapter configure
ros2 lifecycle set /robodog_localization_adapter activate
ros2 topic echo /diagnostics/robodog_localization
```

Stop publication without stopping the process:

```bash
ros2 lifecycle set /robodog_localization_adapter deactivate
```

## Safety and integration boundaries

- No Odometry, Pose, Twist, TF, Nav2 input, or robot command topic is created.
- No synthetic state, fake covariance, or fabricated sensor measurement is published.
- Lifecycle activation only enables diagnostics; it does not enable estimator output.
- The real Point-LIO/backend integration is not implemented.
- The next integration must provide a concrete backend with a serialized reset
  barrier, complete epoch-scoped context clearing, state/covariance readback,
  and fail-closed output gating. A successful C++ interface call alone is not
  evidence that the upstream estimator state was reset.
- No vendor SDK, Point-LIO checkout, sensor, Gazebo, or robot is started here.
