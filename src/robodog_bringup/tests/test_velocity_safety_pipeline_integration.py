#!/usr/bin/env python3
"""Isolated ROS integration test for the complete velocity safety pipeline.

The test launches the real CmdVel Arbiter, Nav2 Velocity Smoother,
Collision Monitor, and Lifecycle Manager. Only the Coordinator protocol,
Footprint, navigation Twist, and LaserScan are synthetic. No robot base is
connected; the final /cmd_vel topic is observed but has no hardware consumer.
"""

import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import Point32, PolygonStamped, TransformStamped, Twist
from nav2_msgs.msg import CollisionMonitorState
from lifecycle_msgs.srv import GetState
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from tf2_ros import TransformBroadcaster


NAMESPACE = "/robodog_velocity_pipeline"
ROS_DOMAIN = "98"
COORDINATOR_EPOCH = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
GOAL_UUID = "11111111-1111-4111-8111-111111111111"
TEST_COMMAND = (0.25, 0.0, 0.0, 0.0, 0.0, 0.0)
ZERO_EPSILON = 1.0e-5

PARAMETERS_YAML = """/robodog_velocity_pipeline/cmd_vel_arbiter:
  ros__parameters:
    input_timeout_sec: 0.25
    coordinator_lease_timeout_sec: 0.5
    publish_rate_hz: 50.0
    coordinator_protocol_topic: /robodog_velocity_pipeline/protocol
    footprint_topic: /robodog_velocity_pipeline/published_footprint
    footprint_timeout_sec: 0.5
    footprint_expected_frame_id: odom
    footprint_base_frame_id: base_link
    footprint_tf_lookup_timeout_sec: 0.05
    footprint_max_future_skew_sec: 0.05
    footprint_required_messages: 2
/robodog_velocity_pipeline/velocity_smoother:
  ros__parameters:
    smoothing_frequency: 20.0
    stamp_smoothed_velocity_with_smoothing_time: false
    scale_velocities: false
    feedback: OPEN_LOOP
    max_velocity: [0.25, 0.0, 0.8]
    min_velocity: [-0.1, 0.0, -0.8]
    max_accel: [0.5, 0.0, 1.5]
    max_decel: [-0.5, 0.0, -1.5]
    deadband_velocity: [0.0, 0.0, 0.0]
    velocity_timeout: 1.0
    enable_stamped_cmd_vel: false
/robodog_velocity_pipeline/collision_monitor:
  ros__parameters:
    base_frame_id: base_link
    odom_frame_id: odom
    cmd_vel_in_topic: /robodog_velocity_pipeline/cmd_vel_smoothed
    cmd_vel_out_topic: /robodog_velocity_pipeline/cmd_vel
    state_topic: /robodog_velocity_pipeline/collision_monitor_state
    transform_tolerance: 0.2
    source_timeout: 1.0
    base_shift_correction: true
    stop_pub_timeout: 2.0
    enable_stamped_cmd_vel: false
    polygons: [PipelineStopZone, FootprintApproach]
    PipelineStopZone:
      type: polygon
      points: "[[0.0, 0.30], [0.0, -0.30], [0.30, -0.30], [0.30, 0.30]]"
      action_type: stop
      min_points: 4
      enabled: true
    FootprintApproach:
      type: polygon
      action_type: approach
      footprint_topic: /robodog_velocity_pipeline/published_footprint
      time_before_collision: 1.2
      simulation_time_step: 0.1
      min_points: 6
      visualize: false
      enabled: true
    observation_sources: [scan]
    scan:
      type: scan
      topic: /robodog_velocity_pipeline/scan
      min_height: 0.0
      max_height: 2.0
      enabled: true
/robodog_velocity_pipeline/lifecycle_manager_pipeline:
  ros__parameters:
    autostart: true
    node_names: [velocity_smoother, collision_monitor]
    bond_timeout: 4.0
    bond_respawn_max_duration: 3.0
    attempt_respawn_reconnection: false
"""


def wait_until(predicate, timeout, period=0.02):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(period)
    return bool(predicate())


def twist_values(message):
    return (
        message.linear.x,
        message.linear.y,
        message.linear.z,
        message.angular.x,
        message.angular.y,
        message.angular.z,
    )


def is_zero(values):
    return all(abs(value) <= ZERO_EPSILON for value in values)


def is_motion(values):
    return abs(values[0]) >= 0.05


def make_protocol(sequence, authorized):
    if authorized:
        payload = {
            "version": 1,
            "coordinator_epoch": COORDINATOR_EPOCH,
            "sequence": sequence,
            "source": "nav",
            "action_type": "navigate_to_pose",
            "goal_uuid": GOAL_UUID,
            "phase": "executing",
            "authorized": True,
        }
    else:
        payload = {
            "version": 1,
            "coordinator_epoch": COORDINATOR_EPOCH,
            "sequence": sequence,
            "source": "none",
            "action_type": "none",
            "goal_uuid": "",
            "phase": "idle",
            "authorized": False,
        }
    return String(data=json.dumps(payload, separators=(",", ":")))


def make_footprint(stamp_ns, front_x=0.22, frame_id="odom"):
    message = PolygonStamped()
    message.header.frame_id = frame_id
    message.header.stamp.sec = stamp_ns // 1_000_000_000
    message.header.stamp.nanosec = stamp_ns % 1_000_000_000

    vertices = (
        (front_x, 0.0),
        (0.12, 0.20),
        (-0.18, 0.20),
        (-0.22, 0.0),
        (-0.18, -0.20),
        (0.12, -0.20),
    )
    for x, y in vertices:
        point = Point32()
        point.x = float(x)
        point.y = float(y)
        point.z = 0.0
        message.polygon.points.append(point)

    return message


def make_scan(node, obstacle, obstacle_distance=0.42):
    message = LaserScan()
    message.header.stamp = node.get_clock().now().to_msg()
    message.header.frame_id = "base_link"
    message.angle_min = -0.10
    message.angle_max = 0.10
    message.angle_increment = 0.02
    message.time_increment = 0.0
    message.scan_time = 0.05
    message.range_min = 0.05
    message.range_max = 10.0
    distance = obstacle_distance if obstacle else 5.0
    message.ranges = [distance] * 11
    message.intensities = []
    return message


def start_ros_process(
    ros2,
    package,
    executable,
    node_name,
    parameter_file,
    log_path,
    log_handles,
    processes,
    remappings=(),
):
    command = [
        ros2,
        "run",
        package,
        executable,
        "--ros-args",
        "-r",
        f"__ns:={NAMESPACE}",
        "-r",
        f"__node:={node_name}",
    ]
    for source, destination in remappings:
        command.extend(["-r", f"{source}:={destination}"])
    command.extend(["--params-file", str(parameter_file)])

    handle = open(log_path, "w", encoding="utf-8")
    log_handles.append(handle)
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=handle,
        stderr=subprocess.STDOUT,
        env=os.environ.copy(),
        start_new_session=True,
    )
    processes[node_name] = process
    return process


def stop_ros_processes(processes):
    for process in reversed(list(processes.values())):
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGINT)
            except ProcessLookupError:
                pass

    for process in reversed(list(processes.values())):
        try:
            process.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=2.0)


def process_diagnostics(processes, log_paths):
    sections = []
    for name, process in processes.items():
        path = log_paths[name]
        try:
            output = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            output = "<log unavailable>"
        sections.append(
            f"===== {name}: exit={process.poll()} =====\n{output[-12000:]}"
        )
    return "\n".join(sections)


def test_real_arbiter_smoother_collision_monitor_chain():
    assert os.environ.get("ROS_DOMAIN_ID") == ROS_DOMAIN, (
        "Run this test through its CTest registration with ROS_DOMAIN_ID=98"
    )

    ros2 = shutil.which("ros2")
    assert ros2 is not None, "ros2 executable not found in test environment"

    rclpy.init()
    driver = Node(
        "velocity_safety_pipeline_test_driver",
        namespace=NAMESPACE,
    )
    tf_broadcaster = TransformBroadcaster(driver)

    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(driver)
    spin_thread = threading.Thread(target=executor.spin, daemon=True)
    spin_thread.start()

    command_pub = driver.create_publisher(
        Twist,
        f"{NAMESPACE}/cmd_vel_nav",
        10,
    )
    protocol_pub = driver.create_publisher(
        String,
        f"{NAMESPACE}/protocol",
        10,
    )
    footprint_pub = driver.create_publisher(
        PolygonStamped,
        f"{NAMESPACE}/published_footprint",
        QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        ),
    )
    scan_pub = driver.create_publisher(
        LaserScan,
        f"{NAMESPACE}/scan",
        qos_profile_sensor_data,
    )

    samples_lock = threading.Lock()
    samples = {
        "selected": [],
        "smoothed": [],
        "final": [],
        "status": [],
        "collision_state": [],
    }

    def append_sample(key, value):
        with samples_lock:
            samples[key].append(value)
            if len(samples[key]) > 2000:
                del samples[key][:1000]

    driver.create_subscription(
        Twist,
        f"{NAMESPACE}/cmd_vel_selected",
        lambda message: append_sample("selected", twist_values(message)),
        20,
    )
    driver.create_subscription(
        Twist,
        f"{NAMESPACE}/cmd_vel_smoothed",
        lambda message: append_sample("smoothed", twist_values(message)),
        20,
    )
    driver.create_subscription(
        Twist,
        f"{NAMESPACE}/cmd_vel",
        lambda message: append_sample("final", twist_values(message)),
        20,
    )
    driver.create_subscription(
        String,
        f"{NAMESPACE}/cmd_vel_arbiter/status",
        lambda message: append_sample("status", message.data),
        20,
    )
    driver.create_subscription(
        CollisionMonitorState,
        f"{NAMESPACE}/collision_monitor_state",
        lambda message: append_sample(
            "collision_state",
            (message.polygon_name, int(message.action_type)),
        ),
        20,
    )

    smoother_state_client = driver.create_client(
        GetState,
        f"{NAMESPACE}/velocity_smoother/get_state",
    )
    monitor_state_client = driver.create_client(
        GetState,
        f"{NAMESPACE}/collision_monitor/get_state",
    )

    controls_lock = threading.Lock()
    controls = {
        "protocol_enabled": True,
        "authorized": True,
        "footprint_enabled": True,
        "footprint_front_x": 0.22,
        "footprint_frame_id": "odom",
        "tf_enabled": True,
        "latest_tf_stamp_ns": 0,
        "tf_broadcast_count": 0,
        "command_enabled": True,
        "scan_enabled": True,
        "obstacle": False,
        "obstacle_distance": 0.42,
    }
    publisher_stats_lock = threading.Lock()
    publisher_stats = {
        "protocol": 0,
        "footprint": 0,
        "command": 0,
        "scan": 0,
        "obstacle_scan": 0,
        "last_obstacle_scan_ranges": [],
        "last_obstacle_scan_stamp_ns": 0,
        "exception": "",
        "last_loop_monotonic": 0.0,
        "footprint_last_stamp_ns": 0,
        "footprint_last_publish_monotonic": 0.0,
        "footprint_max_publish_gap_ms": 0.0,
        "footprint_last_stamp_age_ms": None,
        "footprint_no_advance_cycles": 0,
    }
    tf_publisher_stats_lock = threading.Lock()
    tf_publisher_stats = {
        "publish_count": 0,
        "last_loop_monotonic": 0.0,
        "last_publish_monotonic": 0.0,
        "last_stamp_ns": 0,
        "subscription_count": 0,
        "window_reset_count": 0,
        "window_update_count": 0,
        "last_window_update_monotonic": 0.0,
        "exception": "",
    }
    stop_publishers = threading.Event()
    stop_tf_publisher = threading.Event()
    publisher_thread = None
    tf_thread = None
    processes = {}
    log_handles = []
    log_paths = {}
    temp_dir = tempfile.TemporaryDirectory(prefix="robodog_velocity_pipeline_")

    def set_controls(**updates):
        with controls_lock:
            controls.update(updates)

    def snapshot_samples():
        with samples_lock:
            return {key: list(value) for key, value in samples.items()}

    def publisher_diagnostics():
        with controls_lock:
            control_state = dict(controls)
        with publisher_stats_lock:
            publisher_state = dict(publisher_stats)
        with tf_publisher_stats_lock:
            tf_state = dict(tf_publisher_stats)
        now_ns = driver.get_clock().now().nanoseconds
        latest_tf_stamp_ns = control_state["latest_tf_stamp_ns"]
        latest_tf_age_ms = (
            None
            if latest_tf_stamp_ns <= 0
            else (now_ns - latest_tf_stamp_ns) / 1.0e6
        )
        return (
            f"controls={control_state!r}; "
            f"publisher_stats={publisher_state!r}; "
            f"tf_publisher_stats={tf_state!r}; "
            f"latest_tf_age_ms={latest_tf_age_ms!r}; "
            f"publisher_thread_alive="
            f"{publisher_thread.is_alive() if publisher_thread else None}; "
            f"tf_thread_alive={tf_thread.is_alive() if tf_thread else None}"
        )

    def pipeline_diagnostics():
        current = snapshot_samples()
        sample_tail = {
            key: values[-8:]
            for key, values in current.items()
        }
        return (
            f"latest_arbiter_status={latest_status()!r}; "
            f"scan_subscription_count={scan_pub.get_subscription_count()}; "
            f"sample_tail={sample_tail!r}; "
            f"{publisher_diagnostics()}\\n"
            + process_diagnostics(processes, log_paths)
        )

    def latest_status():
        status = snapshot_samples()["status"]
        return status[-1] if status else ""

    def start_tf_publisher():
        nonlocal tf_thread

        def publish_loop():
            recent_tf_stamps_ns = []
            subscribers_were_ready = False
            try:
                while not stop_tf_publisher.is_set():
                    loop_monotonic = time.monotonic()
                    with controls_lock:
                        enabled = controls["tf_enabled"]

                    if enabled:
                        stamp_ns = driver.get_clock().now().nanoseconds
                        transform = TransformStamped()
                        transform.header.stamp.sec = (
                            stamp_ns // 1_000_000_000
                        )
                        transform.header.stamp.nanosec = (
                            stamp_ns % 1_000_000_000
                        )
                        transform.header.frame_id = "odom"
                        transform.child_frame_id = "base_link"
                        transform.transform.rotation.w = 1.0
                        tf_broadcaster.sendTransform(transform)

                        subscription_count = (
                            tf_broadcaster.pub_tf.get_subscription_count()
                        )
                        subscription_ready = subscription_count >= 2
                        with controls_lock:
                            controls["tf_broadcast_count"] += 1

                        with tf_publisher_stats_lock:
                            tf_publisher_stats["publish_count"] += 1
                            tf_publisher_stats["last_publish_monotonic"] = (
                                loop_monotonic
                            )
                            tf_publisher_stats["last_stamp_ns"] = stamp_ns
                            tf_publisher_stats["subscription_count"] = (
                                subscription_count
                            )

                        if subscription_ready:
                            if not subscribers_were_ready:
                                # Never use a transform published before both
                                # listeners matched the broadcaster.
                                recent_tf_stamps_ns.clear()
                                subscribers_were_ready = True
                                with tf_publisher_stats_lock:
                                    tf_publisher_stats["window_reset_count"] += 1

                            recent_tf_stamps_ns.append(stamp_ns)
                            if len(recent_tf_stamps_ns) > 5:
                                del recent_tf_stamps_ns[0]
                            if len(recent_tf_stamps_ns) == 5:
                                safe_stamp_ns = recent_tf_stamps_ns[0]
                                with controls_lock:
                                    controls["latest_tf_stamp_ns"] = safe_stamp_ns
                                with tf_publisher_stats_lock:
                                    tf_publisher_stats["window_update_count"] += 1
                                    tf_publisher_stats[
                                        "last_window_update_monotonic"
                                    ] = loop_monotonic
                        else:
                            if subscribers_were_ready:
                                with tf_publisher_stats_lock:
                                    tf_publisher_stats["window_reset_count"] += 1
                            recent_tf_stamps_ns.clear()
                            subscribers_were_ready = False
                            with controls_lock:
                                controls["latest_tf_stamp_ns"] = 0

                    with tf_publisher_stats_lock:
                        tf_publisher_stats["last_loop_monotonic"] = (
                            loop_monotonic
                        )
                    # 25Hz keeps synthetic TF listener load bounded while
                    # retaining enough exact-stamp samples for Footprint tests.
                    stop_tf_publisher.wait(0.04)
            except Exception as exc:
                with tf_publisher_stats_lock:
                    tf_publisher_stats["exception"] = repr(exc)
                raise

        tf_thread = threading.Thread(
            target=publish_loop,
            name="velocity-safety-test-tf-publisher",
            daemon=True,
        )
        tf_thread.start()

    def start_test_publishers(initial_footprint_stamp_ns):
        nonlocal publisher_thread

        protocol_sequence = 0
        last_footprint_stamp_ns = initial_footprint_stamp_ns
        last_footprint_publish_monotonic = 0.0

        def publish_loop():
            nonlocal protocol_sequence
            nonlocal last_footprint_stamp_ns
            nonlocal last_footprint_publish_monotonic
            try:
                while not stop_publishers.is_set():
                    with controls_lock:
                        state = dict(controls)

                    if state["protocol_enabled"]:
                        protocol_sequence += 1
                        protocol_pub.publish(
                            make_protocol(
                                protocol_sequence,
                                state["authorized"],
                            )
                        )
                        with publisher_stats_lock:
                            publisher_stats["protocol"] += 1

                    publish_monotonic = time.monotonic()
                    if (
                        state["footprint_enabled"]
                        and publish_monotonic
                        - last_footprint_publish_monotonic >= 0.10
                    ):
                        now_ns = driver.get_clock().now().nanoseconds
                        if state["tf_enabled"]:
                            # Use a transform timestamp already sent on /tf.
                            stamp_ns = state["latest_tf_stamp_ns"]
                        else:
                            # Keep Footprint fresh while moving its stamp
                            # beyond every retained transform sample.
                            stamp_ns = max(
                                now_ns,
                                last_footprint_stamp_ns + 1,
                            )

                        if stamp_ns > last_footprint_stamp_ns:
                            previous_publish_monotonic = (
                                last_footprint_publish_monotonic
                            )
                            last_footprint_stamp_ns = stamp_ns
                            last_footprint_publish_monotonic = (
                                publish_monotonic
                            )
                            footprint_pub.publish(
                                make_footprint(
                                    stamp_ns,
                                    state["footprint_front_x"],
                                    state["footprint_frame_id"],
                                )
                            )
                            with publisher_stats_lock:
                                publisher_stats["footprint"] += 1
                                publisher_stats["footprint_last_stamp_ns"] = (
                                    stamp_ns
                                )
                                publisher_stats[
                                    "footprint_last_publish_monotonic"
                                ] = publish_monotonic
                                publisher_stats[
                                    "footprint_last_stamp_age_ms"
                                ] = (now_ns - stamp_ns) / 1.0e6
                                if previous_publish_monotonic > 0.0:
                                    gap_ms = (
                                        publish_monotonic
                                        - previous_publish_monotonic
                                    ) * 1000.0
                                    publisher_stats[
                                        "footprint_max_publish_gap_ms"
                                    ] = max(
                                        publisher_stats[
                                            "footprint_max_publish_gap_ms"
                                        ],
                                        gap_ms,
                                    )
                        elif state["footprint_enabled"] and state["tf_enabled"]:
                            with publisher_stats_lock:
                                publisher_stats[
                                    "footprint_no_advance_cycles"
                                ] += 1

                    if state["command_enabled"]:
                        command = Twist()
                        (
                            command.linear.x,
                            command.linear.y,
                            command.linear.z,
                            command.angular.x,
                            command.angular.y,
                            command.angular.z,
                        ) = TEST_COMMAND
                        command_pub.publish(command)
                        with publisher_stats_lock:
                            publisher_stats["command"] += 1

                    if state["scan_enabled"]:
                        scan_message = make_scan(
                            driver,
                            state["obstacle"],
                            state["obstacle_distance"],
                        )
                        scan_pub.publish(scan_message)
                        with publisher_stats_lock:
                            publisher_stats["scan"] += 1
                            if state["obstacle"]:
                                publisher_stats["obstacle_scan"] += 1
                                publisher_stats["last_obstacle_scan_ranges"] = list(
                                    scan_message.ranges
                                )
                                publisher_stats["last_obstacle_scan_stamp_ns"] = (
                                    scan_message.header.stamp.sec * 1_000_000_000
                                    + scan_message.header.stamp.nanosec
                                )

                    with publisher_stats_lock:
                        publisher_stats["last_loop_monotonic"] = (
                            time.monotonic()
                        )
                    stop_publishers.wait(0.05)
            except Exception as exc:
                with publisher_stats_lock:
                    publisher_stats["exception"] = repr(exc)
                raise

        publisher_thread = threading.Thread(
            target=publish_loop,
            name="velocity-safety-test-publishers",
            daemon=True,
        )
        publisher_thread.start()

    def wait_for_active_lifecycle_nodes():
        clients = (
            ("velocity_smoother", smoother_state_client),
            ("collision_monitor", monitor_state_client),
        )
        assert wait_until(
            lambda: all(client.service_is_ready() for _, client in clients),
            timeout=12.0,
        ), (
            "Lifecycle GetState services did not become ready\\n"
            + process_diagnostics(processes, log_paths)
        )

        for name, client in clients:
            def is_active():
                future = client.call_async(GetState.Request())
                if not wait_until(future.done, timeout=2.0):
                    return False
                response = future.result()
                return response.current_state.id == 3

            assert wait_until(is_active, timeout=12.0, period=0.2), (
                f"{name} did not reach ACTIVE state\\n"
                + process_diagnostics(processes, log_paths)
            )

    def wait_for_status_fragments(fragments, timeout=4.0):
        return wait_until(
            lambda: all(item in latest_status() for item in fragments),
            timeout=timeout,
        )

    def recent_forward_speed(messages):
        if len(messages) < 5:
            return None
        return sum(item[0] for item in messages[-5:]) / 5.0

    def wait_for_approach(
        after_final,
        timeout=5.0,
        slower_than=None,
        faster_than=None,
    ):
        def approach_active():
            current = snapshot_samples()
            final_samples = current["final"][after_final:]
            final_speed = recent_forward_speed(final_samples)
            smoothed_speed = recent_forward_speed(current["smoothed"])
            if final_speed is None or smoothed_speed is None:
                return False
            if final_speed <= ZERO_EPSILON:
                return False
            if final_speed >= smoothed_speed - 0.005:
                return False
            if (
                slower_than is not None
                and final_speed >= slower_than - 0.005
            ):
                return False
            if (
                faster_than is not None
                and final_speed <= faster_than + 0.005
            ):
                return False
            return True

        return wait_until(approach_active, timeout=timeout)

    def wait_for_motion(after_final, timeout=5.0):
        def ready():
            current = snapshot_samples()
            if len(current["final"]) <= after_final:
                return False
            if not current["selected"] or not current["smoothed"]:
                return False
            return (
                is_motion(current["selected"][-1])
                and is_motion(current["smoothed"][-1])
                and is_motion(current["final"][-1])
                and "output_enabled=true" in latest_status()
            )

        return wait_until(ready, timeout=timeout)

    def wait_for_final_zero(after_final, timeout=3.0, upstream_motion=False):
        def stopped():
            current = snapshot_samples()
            new_final = current["final"][after_final:]
            if len(new_final) < 3:
                return False
            if not all(is_zero(item) for item in new_final[-3:]):
                return False
            if upstream_motion:
                return (
                    bool(current["selected"])
                    and bool(current["smoothed"])
                    and is_motion(current["selected"][-1])
                    and is_motion(current["smoothed"][-1])
                )
            return True

        return wait_until(stopped, timeout=timeout)

    try:
        start_tf_publisher()
        assert wait_until(
            lambda: controls["tf_broadcast_count"] > 0,
            timeout=2.0,
        ), "Dynamic odom->base_link TF broadcaster did not start"

        parameter_file = Path(temp_dir.name) / "pipeline_params.yaml"
        parameter_file.write_text(PARAMETERS_YAML, encoding="utf-8")

        for node_name in (
            "cmd_vel_arbiter",
            "velocity_smoother",
            "collision_monitor",
            "lifecycle_manager_pipeline",
        ):
            log_paths[node_name] = Path(temp_dir.name) / f"{node_name}.log"

        start_ros_process(
            ros2,
            "robodog_bringup",
            "cmd_vel_arbiter.py",
            "cmd_vel_arbiter",
            parameter_file,
            log_paths["cmd_vel_arbiter"],
            log_handles,
            processes,
        )
        start_ros_process(
            ros2,
            "nav2_velocity_smoother",
            "velocity_smoother",
            "velocity_smoother",
            parameter_file,
            log_paths["velocity_smoother"],
            log_handles,
            processes,
            remappings=(
                ("cmd_vel", f"{NAMESPACE}/cmd_vel_selected"),
            ),
        )
        start_ros_process(
            ros2,
            "nav2_collision_monitor",
            "collision_monitor",
            "collision_monitor",
            parameter_file,
            log_paths["collision_monitor"],
            log_handles,
            processes,
        )
        start_ros_process(
            ros2,
            "nav2_lifecycle_manager",
            "lifecycle_manager",
            "lifecycle_manager_pipeline",
            parameter_file,
            log_paths["lifecycle_manager_pipeline"],
            log_handles,
            processes,
        )

        wait_for_active_lifecycle_nodes()

        assert wait_until(
            lambda: protocol_pub.get_subscription_count() > 0,
            timeout=10.0,
        ), (
            "CmdVel Arbiter did not discover the protocol subscription; "
            f"subscription_count={protocol_pub.get_subscription_count()}; "
            "process_exit_codes="
            f"{ {name: process.poll() for name, process in processes.items()} }\n"
            + process_diagnostics(processes, log_paths)
        )

        assert wait_until(
            lambda: footprint_pub.get_subscription_count() >= 2,
            timeout=10.0,
        ), (
            "Footprint publisher did not discover both Arbiter and "
            "Collision Monitor subscriptions; "
            f"subscription_count={footprint_pub.get_subscription_count()}; "
            "process_exit_codes="
            f"{ {name: process.poll() for name, process in processes.items()} }\n"
            + process_diagnostics(processes, log_paths)
        )

        assert wait_until(
            lambda: scan_pub.get_subscription_count() > 0,
            timeout=10.0,
        ), (
            "LaserScan publisher did not discover the Collision Monitor source; "
            f"subscription_count={scan_pub.get_subscription_count()}\\n"
            + process_diagnostics(processes, log_paths)
        )

        assert wait_until(
            lambda: tf_broadcaster.pub_tf.get_subscription_count() >= 2,
            timeout=10.0,
        ), (
            "Dynamic /tf publisher did not discover both Arbiter and "
            "Collision Monitor listeners; "
            f"subscription_count={tf_broadcaster.pub_tf.get_subscription_count()}; "
            "process_exit_codes="
            f"{ {name: process.poll() for name, process in processes.items()} }\n"
            + process_diagnostics(processes, log_paths)
        )

        assert wait_until(
            lambda: controls["latest_tf_stamp_ns"] > 0,
            timeout=3.0,
        ), (
            "No post-discovery TF samples reached the broadcaster window; "
            f"tf_broadcast_count={controls['tf_broadcast_count']}"
        )

        # Keep retrying with newer, already-broadcast TF stamps until the
        # Arbiter confirms admission. A one-shot Footprint can age beyond the
        # 0.5s production freshness bound while DDS/executor startup settles.
        initial_footprint_deadline = time.monotonic() + 3.0
        initial_footprint_stamp_ns = 0
        last_initial_footprint_stamp_ns = 0
        initial_footprint_publish_count = 0
        initial_footprint_accepted = False

        while time.monotonic() < initial_footprint_deadline:
            with controls_lock:
                candidate_stamp_ns = controls["latest_tf_stamp_ns"]

            if candidate_stamp_ns > last_initial_footprint_stamp_ns:
                footprint_pub.publish(
                    make_footprint(candidate_stamp_ns, 0.22, "odom")
                )
                last_initial_footprint_stamp_ns = candidate_stamp_ns
                initial_footprint_publish_count += 1

            current_status = latest_status()
            if (
                "footprint_valid=true" in current_status
                and "footprint_frame_id=odom" in current_status
            ):
                initial_footprint_stamp_ns = last_initial_footprint_stamp_ns
                initial_footprint_accepted = True
                break

            time.sleep(0.05)

        assert initial_footprint_accepted, (
            "Arbiter did not admit a fresh initial Footprint within 3s; "
            f"status={latest_status()!r}; "
            f"initial_footprint_publish_count={initial_footprint_publish_count}; "
            f"last_initial_footprint_stamp_ns={last_initial_footprint_stamp_ns}; "
            f"last_initial_footprint_age_ms="
            f"{(driver.get_clock().now().nanoseconds - last_initial_footprint_stamp_ns) / 1.0e6 if last_initial_footprint_stamp_ns > 0 else None}; "
            f"footprint_subscriptions={footprint_pub.get_subscription_count()}; "
            f"tf_subscriptions={tf_broadcaster.pub_tf.get_subscription_count()}\\n"
            + publisher_diagnostics() + "\\n"
            + process_diagnostics(processes, log_paths)
        )

        # Bootstrap the protocol epoch before sending the first NAV grant.
        protocol_pub.publish(make_protocol(0, False))
        time.sleep(0.15)
        start_test_publishers(initial_footprint_stamp_ns)

        assert wait_until(
            lambda: (
                "footprint_ready=true" in latest_status()
                and "authorized_after_footprint_ready=true" in latest_status()
                and "output_enabled=true" in latest_status()
            ),
            timeout=6.0,
        ), (
            "Arbiter did not reach Footprint-ready authorized state; "
            f"status={latest_status()!r}; "
            f"footprint_subscriptions={footprint_pub.get_subscription_count()}; "
            f"tf_subscriptions={tf_broadcaster.pub_tf.get_subscription_count()}; "
            f"{publisher_diagnostics()}\n"
            + process_diagnostics(processes, log_paths)
        )

        current = snapshot_samples()
        baseline_final = len(current["final"])
        assert wait_for_motion(baseline_final), (
            "Authorized NAV velocity did not traverse the complete pipeline\n"
            + process_diagnostics(processes, log_paths)
        )

        # PolygonStop: upstream velocities remain nonzero while the final
        # command is stopped by the Collision Monitor.
        after = len(snapshot_samples()["final"])
        with publisher_stats_lock:
            obstacle_scan_baseline = publisher_stats["obstacle_scan"]
        set_controls(obstacle=True, obstacle_distance=0.20)
        assert wait_until(
            lambda: publisher_stats["obstacle_scan"] >= obstacle_scan_baseline + 3,
            timeout=1.0,
        ), (
            "Synthetic obstacle LaserScan was not published; "
            + pipeline_diagnostics()
        )
        assert wait_until(
            lambda: any(
                polygon_name == "PipelineStopZone"
                and action_type == CollisionMonitorState.STOP
                for polygon_name, action_type in snapshot_samples()["collision_state"]
            ),
            timeout=3.0,
        ), (
            "Collision Monitor did not report PipelineStopZone STOP; "
            + pipeline_diagnostics()
        )
        assert wait_for_final_zero(after, timeout=3.0, upstream_motion=True), (
            "PolygonStop did not zero final /cmd_vel while upstream remained moving; "
            + pipeline_diagnostics()
        )

        after = len(snapshot_samples()["final"])
        set_controls(obstacle=False)
        assert wait_for_motion(after), (
            "Final /cmd_vel did not recover after the PolygonStop obstacle cleared"
        )

        # Production FootprintApproach: a forward obstacle slows the final
        # command, and enlarging the live Footprint must reduce it further.
        after = len(snapshot_samples()["final"])
        set_controls(
            obstacle=True,
            obstacle_distance=0.42,
            footprint_front_x=0.22,
        )
        assert wait_for_approach(after), (
            "FootprintApproach did not reduce final /cmd_vel below smoothed velocity"
        )
        normal_approach_speed = recent_forward_speed(
            snapshot_samples()["final"][after:]
        )

        after = len(snapshot_samples()["final"])
        set_controls(footprint_front_x=0.34)
        assert wait_for_approach(
            after,
            slower_than=normal_approach_speed,
        ), (
            "Expanded dynamic Footprint did not further reduce final /cmd_vel"
        )
        expanded_approach_speed = recent_forward_speed(
            snapshot_samples()["final"][after:]
        )

        after = len(snapshot_samples()["final"])
        set_controls(footprint_front_x=0.22)
        assert wait_for_approach(
            after,
            faster_than=expanded_approach_speed,
        ), (
            "Restoring the smaller Footprint did not increase approach velocity"
        )

        after = len(snapshot_samples()["final"])
        set_controls(obstacle=False)
        assert wait_for_motion(after), (
            "Final /cmd_vel did not recover after the FootprintApproach obstacle cleared"
        )

        # An unconnected Footprint frame is rejected by the Arbiter before
        # the invalid geometry can authorize motion through the TF-dependent
        # Collision Monitor path. The downstream command must become zero.
        after = len(snapshot_samples()["final"])
        set_controls(footprint_frame_id="unmapped_footprint_frame")
        assert wait_for_status_fragments(
            (
                "footprint_valid=false",
                "footprint_ready=false",
                "footprint_rejection_reason=unexpected_frame_id",
            ),
            timeout=2.0,
        ), (
            "Unmapped Footprint frame did not close the Arbiter gate: "
            f"{latest_status()!r}"
        )
        assert wait_for_final_zero(after, timeout=2.0), (
            "Unmapped Footprint frame rejection did not reach final /cmd_vel"
        )

        after = len(snapshot_samples()["final"])
        set_controls(footprint_frame_id="odom")
        assert wait_for_motion(after), (
            "Velocity chain did not recover after valid Footprint TF frame returned"
        )

        # A real TF dropout: Footprint remains fresh, geometrically valid,
        # and in the expected "odom" frame while only odom->base_link
        # transform publication stops. The advancing Footprint stamp is now
        # newer than every transform retained in the Arbiter TF buffer.
        #
        # Closing the Footprint gate intentionally clears the cached velocity
        # command. Therefore status.input_fresh becomes false even while the
        # external NAV publisher continues publishing and the Coordinator
        # lease remains fresh. Assert those separate conditions explicitly;
        # do not mistake the expected cache clear for an upstream publisher
        # outage.
        after = len(snapshot_samples()["final"])
        selected_before_dropout = len(snapshot_samples()["selected"])
        with publisher_stats_lock:
            protocol_before_dropout = publisher_stats["protocol"]
            command_before_dropout = publisher_stats["command"]

        set_controls(
            tf_enabled=False,
            obstacle=True,
            obstacle_distance=0.42,
        )
        assert wait_for_status_fragments(
            (
                "active_source=nav",
                "input_fresh=false",
                "lease_fresh=true",
                "footprint_valid=false",
                "footprint_ready=false",
                "output_enabled=false",
                "footprint_rejection_reason=footprint_transform_unavailable",
            ),
            timeout=2.0,
        ), (
            "TF dropout did not close the Footprint gate while retaining "
            "Coordinator authority and lease: "
            f"{latest_status()!r}; {publisher_diagnostics()}\\n"
            + process_diagnostics(processes, log_paths)
        )

        def driver_inputs_continue_during_tf_dropout():
            with publisher_stats_lock:
                return (
                    publisher_stats["protocol"] >= protocol_before_dropout + 3
                    and publisher_stats["command"] >= command_before_dropout + 3
                    and publisher_stats["exception"] == ""
                )

        assert wait_until(
            driver_inputs_continue_during_tf_dropout,
            timeout=1.0,
        ), (
            "External protocol/NAV publishers stopped during TF dropout; "
            + publisher_diagnostics()
        )

        assert wait_until(
            lambda: (
                len(snapshot_samples()["selected"]) > selected_before_dropout
                and is_zero(snapshot_samples()["selected"][-1])
            ),
            timeout=2.0,
        ), "TF dropout did not publish a new zero Arbiter-selected velocity"
        assert wait_for_final_zero(after, timeout=2.0), (
            "TF dropout did not stop final /cmd_vel"
        )

        # Resume dynamic TF and clear the synthetic obstacle. Recovery must
        # pass the existing two-message stream gate, post-readiness
        # Coordinator authorization, and fresh velocity admission before
        # the final command becomes nonzero.
        after = len(snapshot_samples()["final"])
        set_controls(tf_enabled=True, obstacle=False)
        assert wait_for_status_fragments(
            (
                "footprint_valid=true",
                "footprint_ready=true",
                "authorized_after_footprint_ready=true",
                "output_enabled=true",
            ),
            timeout=5.0,
        ), (
            "Arbiter did not recover Footprint readiness and authorization "
            "after TF returned"
        )
        assert wait_for_motion(after), (
            "Final /cmd_vel did not recover after dynamic TF returned"
        )

        # Footprint outage closes the real Arbiter gate. Its zero command
        # must propagate through the smoother and Collision Monitor.
        after = len(snapshot_samples()["final"])
        set_controls(footprint_enabled=False)
        assert wait_for_status_fragments(
            ("footprint_fresh=false", "footprint_ready=false"),
            timeout=2.0,
        ), f"Footprint outage did not close Arbiter gate: {latest_status()!r}"
        assert wait_for_final_zero(after, timeout=2.0), (
            "Footprint gate zero did not reach final /cmd_vel"
        )

        time.sleep(0.25)
        assert is_zero(snapshot_samples()["final"][-1]), (
            "Final /cmd_vel became nonzero again while Footprint remained stale"
        )

        after = len(snapshot_samples()["final"])
        set_controls(footprint_enabled=True)
        assert wait_for_status_fragments(
            (
                "footprint_ready=true",
                "authorized_after_footprint_ready=true",
                "output_enabled=true",
            ),
            timeout=5.0,
        ), "Footprint recovery did not re-establish fresh authorization"
        assert wait_for_motion(after), (
            "Fresh command did not restore /cmd_vel after Footprint recovery"
        )

        # Arbiter's velocity input timeout must stop the downstream chain.
        after = len(snapshot_samples()["final"])
        set_controls(command_enabled=False)
        assert wait_for_status_fragments(
            ("input_fresh=false", "output_enabled=false"),
            timeout=1.5,
        ), f"Arbiter input timeout was not reported: {latest_status()!r}"
        assert wait_for_final_zero(after, timeout=2.0), (
            "Arbiter input timeout did not stop final /cmd_vel"
        )

        after = len(snapshot_samples()["final"])
        set_controls(command_enabled=True)
        assert wait_for_motion(after), (
            "Velocity chain did not recover after fresh NAV input resumed"
        )

        # LaserScan source timeout must stop the final output even though
        # Arbiter and Velocity Smoother continue to produce nonzero commands.
        after = len(snapshot_samples()["final"])
        set_controls(scan_enabled=False)
        assert wait_for_final_zero(
            after,
            timeout=2.0,
            upstream_motion=True,
        ), "Collision Monitor scan timeout did not stop final /cmd_vel"

        after = len(snapshot_samples()["final"])
        set_controls(scan_enabled=True)
        assert wait_for_motion(after), (
            "Final /cmd_vel did not recover after LaserScan resumed"
        )

        # Explicit Coordinator revocation must propagate to the final output.
        after = len(snapshot_samples()["final"])
        set_controls(authorized=False)
        assert wait_for_status_fragments(
            ("active_source=none", "output_enabled=false"),
            timeout=2.0,
        ), f"Coordinator revocation was not reflected by Arbiter: {latest_status()!r}"
        assert wait_for_final_zero(after, timeout=2.0), (
            "Coordinator revocation did not stop final /cmd_vel"
        )

        # Re-authorize with a newer protocol sequence, then stop heartbeats
        # entirely to exercise the Coordinator lease timeout.
        after = len(snapshot_samples()["final"])
        set_controls(authorized=True)
        assert wait_for_motion(after), (
            "New Coordinator authorization did not restore final /cmd_vel"
        )

        after = len(snapshot_samples()["final"])
        set_controls(protocol_enabled=False)
        assert wait_for_status_fragments(
            ("lease_fresh=false", "output_enabled=false"),
            timeout=2.0,
        ), f"Coordinator lease expiry was not reported: {latest_status()!r}"
        assert wait_for_final_zero(after, timeout=2.0), (
            "Coordinator lease expiry did not stop final /cmd_vel"
        )

        final = snapshot_samples()["final"]
        assert final and is_zero(final[-1]), (
            "Final /cmd_vel was not zero at the end of the safety test"
        )

    finally:
        stop_publishers.set()
        stop_tf_publisher.set()
        if publisher_thread is not None:
            publisher_thread.join(timeout=2.0)
        if tf_thread is not None:
            tf_thread.join(timeout=2.0)

        stop_ros_processes(processes)
        executor.shutdown(timeout_sec=5.0)
        spin_thread.join(timeout=5.0)

        driver.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

        for handle in log_handles:
            handle.close()
        temp_dir.cleanup()
