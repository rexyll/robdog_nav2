# robodog_localization_ros

ROS 2 lifecycle boundary for `robodog_localization_core`, using the wire
contracts from `robodog_localization_interfaces`.

## Current implementation stage

This package is a **reset-control shell without an estimator backend**. It
links the ROS-independent reset coordinator library, publishes lifecycle
diagnostics/status, and exposes a reset service that deliberately rejects
well-formed requests with `BACKEND_UNAVAILABLE`.

After configure + activate, the node publishes:

- `diagnostic_msgs/DiagnosticArray` on
  `/diagnostics/robodog_localization` at 1 Hz;
- `robodog_localization_interfaces/LocalizationStatus` on
  `/localization/status` at 1 Hz and immediately after reset requests. The
  status publisher uses transient-local QoS so a late-joining observer can
  obtain the latest state while the lifecycle node is active;
- `robodog_localization_interfaces/ResetEstimator` service at
  `/robodog_localization_adapter/reset_estimator`, created during configure.

The status currently reports epoch 0, mode UNSPECIFIED, phase UNINITIALIZED,
output disabled, and no backend. Reset requests are checked for a non-empty
request id of at most 128 bytes, a supported mode, and an exact expected epoch.
A valid request is rejected with `BACKEND_UNAVAILABLE`; no filter state,
covariance, epoch, phase, queue, or output gate is changed.

Request results are cached by request id (up to 256 most recently inserted distinct IDs
for the lifetime of the process). Repeating the same ID and payload returns
the cached response. Reusing an ID with different payload returns
`IDEMPOTENCY_CONFLICT`. Empty or oversized IDs are rejected before caching.

The warning diagnostic is expected. It is not a runtime localization failure
and must not be interpreted as a functioning estimator. The launch test
exercises configure/activate/deactivate/cleanup, diagnostics/status publication,
request validation, idempotency, and fail-closed service behavior. It also
checks that this node creates only diagnostics and localization-status
publishers (not Odometry, TF, or motion-command publishers).

## Build

From the repository root in a ROS 2 Jazzy environment with dependencies
available:

```bash
colcon build --packages-up-to robodog_localization_ros
source install/setup.bash
colcon test --packages-select robodog_localization_ros
colcon test-result --verbose
```

The package dependency graph builds `robodog_localization_interfaces` before
the adapter. The core remains a standalone CMake package with no ROS headers
or ROS runtime dependencies. Its exported CMake target is consumed by the
ROS package.

## Run and inspect

```bash
ros2 launch robodog_localization_ros localization_adapter.launch.py
```

In another sourced terminal:

```bash
ros2 lifecycle get /robodog_localization_adapter
ros2 lifecycle set /robodog_localization_adapter configure
ros2 lifecycle set /robodog_localization_adapter activate
ros2 topic echo /diagnostics/robodog_localization
ros2 topic echo /localization/status
ros2 service type /robodog_localization_adapter/reset_estimator
```

Example request (expected to be rejected until a backend is implemented):

```bash
ros2 service call /robodog_localization_adapter/reset_estimator \
  robodog_localization_interfaces/srv/ResetEstimator \
  "{request_id: 'manual-check-001', expected_epoch: 0, target_mode: 1, calibration_profile_id: 'not-approved', initialization_policy_id: 'not-approved'}"
```

Stop publication without stopping the process:

```bash
ros2 lifecycle set /robodog_localization_adapter deactivate
```

## Safety and integration boundaries

- No Odometry, Pose, Twist, TF, Nav2 input, or robot command topic is created.
- No synthetic state, fake covariance, or fabricated sensor measurement is published.
- Lifecycle activation only enables diagnostics/status; it does not enable estimator output.
- The reset service cannot accept caller-supplied state/covariance or caller-asserted calibration/initialization validity.
- There is no real Point-LIO/backend implementation. Valid reset requests are fail-closed with `BACKEND_UNAVAILABLE`.
- When a backend is injected, the adapter wraps it in `OwnerThreadResetBackend`. The guard captures the thread that constructs the adapter and rejects backend operations from any other thread; it does not dispatch work. For production same-process integration, construct the adapter/backend on the estimator owner thread and service ROS callbacks synchronously from that same thread (for example, `spin_some()` inside the estimator loop). The standalone node currently spins a `SingleThreadedExecutor` on its construction thread, which is compatible with this guard but is not evidence of Point-LIO integration.
- The `ResetBackend` contract requires an explicit synchronous publication gate: close every estimator output before reset mutation, and reopen only after accepted initialization evidence. Gate failure is terminal and fail-closed.
- The next integration must provide a concrete backend with a serialized reset
  barrier, complete epoch-scoped context clearing, state/covariance readback,
  and a physical output gate wired to every publisher. A successful C++ interface call alone is not
  evidence that the upstream estimator state was reset.
- No vendor SDK, Point-LIO checkout, sensor, Gazebo, or robot is started here.
