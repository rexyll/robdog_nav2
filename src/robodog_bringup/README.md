# robodog_bringup

This package provides an explicitly software-only integration launch:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch robodog_bringup mock_bringup.launch.py
```

Optional fixtures:

- `start_mock_state:=false` disables synthetic Lite3 topic/diagnostic streams.
- `start_mock_tf:=true` starts the isolated synthetic TF connectivity fixture:

```bash
ros2 launch robodog_bringup mock_bringup.launch.py start_mock_tf:=true
```

## What this launch starts

- `robodog_description/description.launch.py`: a one-link Xacro fixture containing only `base_link`.
- Optionally, `robodog_lite3_bridge/mock_state.launch.py`: synthetic Odometry, IMU and empty JointState messages under `/mock/lite3/*`, plus a read-only freshness monitor publishing `/diagnostics/robodog_lite3`.
- Optionally, `robodog_tf_fixture/mock_tf.launch.py`: two separate nodes publishing stationary identity transforms `map -> odom` and `odom -> base_link` at 10 Hz.

## Explicit non-goals and safety boundary

- Does not start Nav2, production localization, SLAM, perception, Gazebo, a gait controller, a vendor SDK, or any robot command publisher.
- `start_mock_tf` defaults to false. Enable it only for TF connectivity tests.
- The TF fixture is not a localization or odometry estimator. Its identity transforms do not consume sensors and do not represent measured robot pose or motion.
- Never run the synthetic TF fixture alongside real localization/odometry publishers for the same child frames.
- Synthetic Lite3 odometry uses `mock_odom -> mock_base_link` message frame identifiers and deliberately huge covariance. It is not a navigation pose estimate.
- The mock IMU frame and empty joint state are topic-contract fixtures, not measured sensor/actuator state.
- No real robot motion command is emitted by this launch.
- Do not use this launch as a real robot bringup or infer physical geometry, dynamics, navigation performance, or safety from it.

Real hardware adapters remain blocked on verified hardware SKU, vendor interface documentation, and measured sensor extrinsics.


## Navigation input diagnostics (explicit opt-in)

The navigation input monitor has a separate launch file. It is not included by
`mock_bringup.launch.py` or `nav2_mock_bringup.launch.py`, and its
`enabled` argument defaults to `false`.

Start it explicitly alongside the real or test navigation input publishers:

```bash
ros2 launch robodog_bringup navigation_input_diagnostics.launch.py enabled:=true
```

The launch accepts topic and frame overrides (for example
`odom_topic`, `scan_topic`, `map_frame`, `odom_frame`, `base_frame`,
and `scan_frame`), freshness limits, and `use_sim_time`. Defaults match the
monitor's current contract: `/odom`, `/scan`, `map -> odom -> base_link`,
and `/diagnostics/navigation_input`.

This launch starts only the read-only monitor. It does not start mock sensors,
publish TF, send velocity commands, start Nav2, or connect diagnostics to the
Arbiter/motion gate. When the observed topics or TF are absent, NOT_RECEIVED,
STALE, or transform-unavailable diagnostics are expected; this launch does not
manufacture substitute inputs.
