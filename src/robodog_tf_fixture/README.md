# robodog_tf_fixture

This package provides an opt-in, software-only TF connectivity fixture.

## Start

```bash
ros2 launch robodog_tf_fixture mock_tf.launch.py
```

It starts two distinct ROS nodes and TF authorities:

- `mock_map_odom_tf_publisher`: synthetic identity `map -> odom`.
- `mock_odom_base_tf_publisher`: synthetic identity `odom -> base_link`.

Both publish at 10 Hz by default on `/tf`. The transform values are stationary identity placeholders. They do not consume GNSS, LiDAR, IMU, leg odometry, visual odometry, or any other sensor; they do not estimate robot motion and must never be interpreted as localization or odometry output.

This fixture exists only to test TF frame connectivity and consumer wiring. Do not enable it alongside real localization/odometry publishers for the same child frames. Do not use it for navigation performance, obstacle clearance, physical robot operation, or safety validation. Real robot bringup must replace each synthetic authority with its verified production component.
