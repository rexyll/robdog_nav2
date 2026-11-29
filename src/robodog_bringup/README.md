# robodog_bringup

This package currently provides one explicitly software-only integration launch:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch robodog_bringup mock_bringup.launch.py
```

Set `start_mock_state:=false` to start only the non-physical robot description:

```bash
ros2 launch robodog_bringup mock_bringup.launch.py start_mock_state:=false
```

## What this launch starts

- `robodog_description/description.launch.py`: a one-link Xacro fixture containing only `base_link`.
- Optionally, `robodog_lite3_bridge/mock_state.launch.py`: synthetic Odometry, IMU and empty JointState messages under `/mock/lite3/*`, plus a read-only freshness monitor publishing `/diagnostics/robodog_lite3`.

## Explicit non-goals and safety boundary

- Does not start Nav2, localization, SLAM, perception, Gazebo, a gait controller, a vendor SDK, or any robot command publisher.
- Does not publish `map -> odom` or `odom -> base_link`.
- Synthetic odometry uses `mock_odom -> mock_base_link` message frame identifiers and deliberately huge covariance. It is not a navigation pose estimate.
- The mock IMU frame and empty joint state are topic-contract fixtures, not measured sensor/actuator state.
- No real robot motion command is emitted by this launch.
- Do not use this launch as a real robot bringup or infer physical geometry, TF extrinsics, dynamics, or safety from it.

The next integration stage must add an explicitly named mock localization/TF fixture with deterministic test assumptions, then verify TF ownership and freshness before adding Nav2. Real hardware adapters remain blocked on verified hardware SKU, vendor interface documentation, and measured sensor extrinsics.
