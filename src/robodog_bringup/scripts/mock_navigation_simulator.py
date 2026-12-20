#!/usr/bin/env python3
import gc
import math
import threading
import time

import rclpy
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from geometry_msgs.msg import Twist, TransformStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from tf2_ros import TransformBroadcaster


def ray_box(ox, oy, dx, dy, box):
    xmin, xmax, ymin, ymax = box
    tmin = -float("inf")
    tmax = float("inf")

    for origin, direction, low, high in (
        (ox, dx, xmin, xmax),
        (oy, dy, ymin, ymax),
    ):
        if abs(direction) < 1e-12:
            if origin < low or origin > high:
                return None
            continue

        a = (low - origin) / direction
        b = (high - origin) / direction
        tmin = max(tmin, min(a, b))
        tmax = min(tmax, max(a, b))

    if tmax < max(tmin, 0.0):
        return None

    return tmin if tmin >= 0.0 else tmax


class MockNavigationSimulator(Node):
    def __init__(self):
        super().__init__("mock_navigation_simulator")

        self.declare_parameter("update_rate", 50.0)
        self.declare_parameter("scan_rate", 10.0)
        self.declare_parameter("command_timeout", 0.5)

        # Test-scene controls. Defaults preserve the original scenario.
        self.declare_parameter("enable_motion", True)
        self.declare_parameter("initial_x", -1.5)
        self.declare_parameter("initial_y", 0.0)
        self.declare_parameter("initial_yaw", 0.0)

        self.declare_parameter("obstacle_enabled", True)
        self.declare_parameter("obstacle_xmin", -0.35)
        self.declare_parameter("obstacle_xmax", -0.10)
        self.declare_parameter("obstacle_ymin", -0.75)
        self.declare_parameter("obstacle_ymax", 0.75)

        self.enable_motion = bool(
            self.get_parameter("enable_motion").value
        )

        self.rate = float(self.get_parameter("update_rate").value)
        self.scan_rate = float(self.get_parameter("scan_rate").value)
        self.command_timeout = float(
            self.get_parameter("command_timeout").value
        )

        if self.rate <= 0.0 or self.scan_rate <= 0.0:
            raise ValueError("update_rate and scan_rate must be positive")

        self._state_lock = threading.Lock()

        self.x = float(self.get_parameter("initial_x").value)
        self.y = float(self.get_parameter("initial_y").value)
        self.yaw = float(self.get_parameter("initial_yaw").value)

        self.v = 0.0
        self.w = 0.0
        self.last_command = 0.0
        self.last_update = time.monotonic()
        self.last_scan_callback = 0.0

        self.max_v = 0.25
        self.min_v = -0.10
        self.max_w = 0.8

        self.odom_pub = self.create_publisher(Odometry, "/odom", 10)
        self.scan_pub = self.create_publisher(LaserScan, "/scan", 10)

        self._update_group = MutuallyExclusiveCallbackGroup()
        self._scan_group = MutuallyExclusiveCallbackGroup()
        self._command_group = MutuallyExclusiveCallbackGroup()

        self.cmd_sub = self.create_subscription(
            Twist,
            "/cmd_vel",
            self.command_callback,
            10,
            callback_group=self._command_group,
        )
        self.tf_broadcaster = TransformBroadcaster(self)

        self.timer = self.create_timer(
            1.0 / self.rate,
            self.update,
            callback_group=self._update_group,
        )
        self.scan_timer = self.create_timer(
            1.0 / self.scan_rate,
            self.scan_callback,
            callback_group=self._scan_group,
        )

        # Synthetic static map geometry, matching mock_map.pgm.
        if bool(self.get_parameter("obstacle_enabled").value):
            xmin = float(self.get_parameter("obstacle_xmin").value)
            xmax = float(self.get_parameter("obstacle_xmax").value)
            ymin = float(self.get_parameter("obstacle_ymin").value)
            ymax = float(self.get_parameter("obstacle_ymax").value)

            if xmin >= xmax or ymin >= ymax:
                raise ValueError("Invalid obstacle bounds")

            self.obstacles = [(xmin, xmax, ymin, ymax)]
        else:
            self.obstacles = []

        self.map_bounds = (-2.45, 2.45, -2.45, 2.45)

        self.get_logger().info(
            f"Mock simulator ready: start=({self.x}, {self.y}), "
            f"enable_motion={self.enable_motion}, "
            f"obstacles={self.obstacles}, "
            "frames=odom->base_link, scan=/scan"
        )

        # Record GC start/stop timing per native thread. The callback does not
        # log or publish; update() drains recent events and correlates TF overlap.
        self._gc_active_by_tid = {}
        self._gc_events = []
        self._gc_report_cursor_ns = time.monotonic_ns()
        self._gc_callback = self._record_gc_event
        self._gc_callback_registered = False
        gc.callbacks.append(self._gc_callback)
        self._gc_callback_registered = True

        # Keep low-overhead rolling samples and emit one summary per 10 seconds.
        self._update_stats_period_ns = 10_000_000_000
        self._update_stats_window_start_ns = time.monotonic_ns()
        self._update_stats_samples = {
            "interval_ms": [],
            "callback_ms": [],
            "tf_build_wall_ms": [],
            "tf_build_cpu_ms": [],
        }
        self._update_stats_gc_count = 0
        self._update_stats_gc_wall_ms = 0.0
        self._update_stats_gc_cpu_ms = 0.0
        self._update_stats_gc_max_ms = 0.0
        self._update_stats_gc_collected = 0
        self._update_stats_gc_uncollectable = 0
        self._update_stats_gc_tf_overlap_count = 0
        self._update_stats_gc_tf_overlap_wall_ms = 0.0
        self._update_stats_gc_tf_overlap_event_cpu_ms = 0.0

    def _record_gc_event(self, phase, info):
        tid = threading.get_native_id()

        if phase == "start":
            self._gc_active_by_tid[tid] = (
                time.monotonic_ns(),
                time.thread_time_ns(),
                int(info.get("generation", -1)),
            )
            return

        if phase != "stop":
            return

        started = self._gc_active_by_tid.pop(tid, None)
        if started is None:
            return

        end_wall_ns = time.monotonic_ns()
        end_cpu_ns = time.thread_time_ns()
        event = (
            tid,
            started[0],
            end_wall_ns,
            (end_wall_ns - started[0]) / 1e6,
            (end_cpu_ns - started[1]) / 1e6,
            started[2],
            int(info.get("collected", 0)),
            int(info.get("uncollectable", 0)),
        )

        self._gc_events.append(event)
        if len(self._gc_events) > 128:
            del self._gc_events[:-128]

    def stop_gc_diagnostics(self):
        if not self._gc_callback_registered:
            return

        try:
            gc.callbacks.remove(self._gc_callback)
        except ValueError:
            pass

        self._gc_callback_registered = False

    @staticmethod
    def _percentile_ms(samples, percentile):
        if not samples:
            return 0.0

        ordered = sorted(samples)
        index = max(
            0,
            min(len(ordered) - 1, math.ceil(percentile * len(ordered)) - 1),
        )
        return ordered[index]

    def _record_update_stats(
        self,
        now_ns,
        interval_ms,
        callback_ms,
        tf_build_wall_ms,
        tf_build_cpu_ms,
        recent_gc_events,
        tf_build_gc_events,
        tf_build_start_ns,
        tf_build_end_ns,
    ):
        samples = self._update_stats_samples
        samples["interval_ms"].append(interval_ms * 1000.0)
        samples["callback_ms"].append(callback_ms * 1000.0)
        samples["tf_build_wall_ms"].append(tf_build_wall_ms)
        samples["tf_build_cpu_ms"].append(tf_build_cpu_ms)

        for event in recent_gc_events:
            self._update_stats_gc_count += 1
            self._update_stats_gc_wall_ms += event[3]
            self._update_stats_gc_cpu_ms += event[4]
            self._update_stats_gc_max_ms = max(
                self._update_stats_gc_max_ms, event[3]
            )
            self._update_stats_gc_collected += event[6]
            self._update_stats_gc_uncollectable += event[7]

        for event in tf_build_gc_events:
            overlap_start_ns = max(event[1], tf_build_start_ns)
            overlap_end_ns = min(event[2], tf_build_end_ns)
            overlap_ns = max(0, overlap_end_ns - overlap_start_ns)
            if overlap_ns > 0:
                self._update_stats_gc_tf_overlap_count += 1
                self._update_stats_gc_tf_overlap_wall_ms += overlap_ns / 1e6
                # This is the full GC thread CPU time for each overlapping
                # event, not an estimate restricted to the overlap interval.
                self._update_stats_gc_tf_overlap_event_cpu_ms += event[4]

        window_ns = now_ns - self._update_stats_window_start_ns
        if window_ns < self._update_stats_period_ns:
            return

        window_s = window_ns / 1e9
        sample_count = len(samples["interval_ms"])

        def stats_line(name, values):
            return (
                f"{name}_p50={self._percentile_ms(values, 0.50):.4f} "
                f"{name}_p95={self._percentile_ms(values, 0.95):.4f} "
                f"{name}_max={max(values) if values else 0.0:.4f} "
            )

        self.get_logger().info(
            "UPDATE_STATS "
            f"window_s={window_s:.2f} "
            f"samples={sample_count} "
            + stats_line("interval_ms", samples["interval_ms"])
            + stats_line("callback_ms", samples["callback_ms"])
            + stats_line("tf_build_wall_ms", samples["tf_build_wall_ms"])
            + stats_line("tf_build_cpu_ms", samples["tf_build_cpu_ms"])
            + f"gc_events={self._update_stats_gc_count} "
            + f"gc_wall_ms_total={self._update_stats_gc_wall_ms:.4f} "
            + f"gc_wall_ms_max={self._update_stats_gc_max_ms:.4f} "
            + f"gc_thread_cpu_ms_total={self._update_stats_gc_cpu_ms:.4f} "
            + f"gc_collected={self._update_stats_gc_collected} "
            + f"gc_uncollectable={self._update_stats_gc_uncollectable} "
            + f"gc_tf_overlap_events={self._update_stats_gc_tf_overlap_count} "
            + f"gc_tf_overlap_wall_ms={self._update_stats_gc_tf_overlap_wall_ms:.4f} "
            + "gc_tf_overlap_event_thread_cpu_ms="
            + f"{self._update_stats_gc_tf_overlap_event_cpu_ms:.4f}"
        )

        self._update_stats_window_start_ns = now_ns
        for values in samples.values():
            values.clear()
        self._update_stats_gc_count = 0
        self._update_stats_gc_wall_ms = 0.0
        self._update_stats_gc_cpu_ms = 0.0
        self._update_stats_gc_max_ms = 0.0
        self._update_stats_gc_collected = 0
        self._update_stats_gc_uncollectable = 0
        self._update_stats_gc_tf_overlap_count = 0
        self._update_stats_gc_tf_overlap_wall_ms = 0.0
        self._update_stats_gc_tf_overlap_event_cpu_ms = 0.0

    def command_callback(self, msg):
        values = (
            msg.linear.x,
            msg.linear.y,
            msg.angular.z,
        )
        with self._state_lock:
            if not all(math.isfinite(v) for v in values):
                self.v = 0.0
                self.w = 0.0
                return

            self.last_command = time.monotonic()

            if not self.enable_motion:
                self.v = 0.0
                self.w = 0.0
                return

            self.v = max(self.min_v, min(self.max_v, msg.linear.x))
            self.w = max(-self.max_w, min(self.max_w, msg.angular.z))

    def update(self):
        callback_start_ns = time.monotonic_ns()
        callback_start = callback_start_ns / 1e9
        callback_cpu_start = time.thread_time_ns()
        native_tid = threading.get_native_id()
        with self._state_lock:
            interval = callback_start - self.last_update
            now = callback_start
            dt = max(0.0, min(interval, 0.1))
            self.last_update = now

            if now - self.last_command > self.command_timeout:
                self.v = 0.0
                self.w = 0.0

            if self.enable_motion:
                self.x += self.v * math.cos(self.yaw) * dt
                self.y += self.v * math.sin(self.yaw) * dt
                self.yaw = math.atan2(
                    math.sin(self.yaw + self.w * dt),
                    math.cos(self.yaw + self.w * dt),
                )
            else:
                self.v = 0.0
                self.w = 0.0

            x = self.x
            y = self.y
            yaw = self.yaw
            v = self.v
            w = self.w

        clock_start = time.monotonic()
        stamp = self.get_clock().now().to_msg()
        clock_ms = (time.monotonic() - clock_start) * 1000.0

        odom_build_start = time.monotonic()
        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = "odom"
        odom.child_frame_id = "base_link"
        odom.pose.pose.position.x = x
        odom.pose.pose.position.y = y
        odom.pose.pose.orientation.z = math.sin(yaw / 2.0)
        odom.pose.pose.orientation.w = math.cos(yaw / 2.0)
        odom.twist.twist.linear.x = v
        odom.twist.twist.angular.z = w

        # Synthetic covariance for software testing only.
        odom.pose.covariance[0] = 0.01
        odom.pose.covariance[7] = 0.01
        odom.pose.covariance[35] = 0.02
        odom.twist.covariance[0] = 0.02
        odom.twist.covariance[35] = 0.03
        odom_build_ms = (time.monotonic() - odom_build_start) * 1000.0

        odom_publish_start = time.monotonic()
        odom_publish_cpu_start = time.thread_time_ns()
        self.odom_pub.publish(odom)
        odom_publish_ms = (time.monotonic() - odom_publish_start) * 1000.0
        odom_publish_thread_cpu_ms = (
            time.thread_time_ns() - odom_publish_cpu_start
        ) / 1e6

        tf_build_start_ns = time.monotonic_ns()
        tf_build_cpu_start_ns = time.thread_time_ns()
        tf = TransformStamped()
        tf.header.stamp = stamp
        tf.header.frame_id = "odom"
        tf.child_frame_id = "base_link"
        tf.transform.translation.x = x
        tf.transform.translation.y = y
        tf.transform.rotation.z = math.sin(yaw / 2.0)
        tf.transform.rotation.w = math.cos(yaw / 2.0)
        tf_build_cpu_end_ns = time.thread_time_ns()
        tf_build_end_ns = time.monotonic_ns()
        tf_build_ms = (tf_build_end_ns - tf_build_start_ns) / 1e6
        tf_build_thread_cpu_ms = (
            tf_build_cpu_end_ns - tf_build_cpu_start_ns
        ) / 1e6

        tf_publish_start = time.monotonic()
        tf_publish_cpu_start = time.thread_time_ns()
        self.tf_broadcaster.sendTransform(tf)
        tf_publish_ms = (time.monotonic() - tf_publish_start) * 1000.0
        tf_publish_thread_cpu_ms = (
            time.thread_time_ns() - tf_publish_cpu_start
        ) / 1e6

        callback_duration = time.monotonic() - callback_start
        callback_end_ns = time.monotonic_ns()
        callback_thread_cpu_ms = (
            time.thread_time_ns() - callback_cpu_start
        ) / 1e6

        # GC may run on any Executor worker and hold the GIL while update()
        # waits. Correlate all GC events since the previous update report, and
        # separately identify events whose wall-time overlaps TF construction.
        recent_gc_events = [
            event for event in self._gc_events
            if event[2] > self._gc_report_cursor_ns
            and event[2] <= callback_end_ns
        ]
        tf_build_gc_events = [
            event for event in recent_gc_events
            if event[1] < tf_build_end_ns and event[2] > tf_build_start_ns
        ]
        self._gc_report_cursor_ns = callback_end_ns
        self._gc_events = [
            event for event in self._gc_events
            if event[2] > callback_end_ns
        ]

        gc_events_since_update_wall_ms = sum(
            event[3] for event in recent_gc_events
        )
        gc_events_since_update_cpu_ms = sum(
            event[4] for event in recent_gc_events
        )
        gc_events_since_update_collected = sum(
            event[6] for event in recent_gc_events
        )
        gc_events_since_update_tids = ",".join(
            str(tid) for tid in sorted({event[0] for event in recent_gc_events})
        ) or "none"
        tf_build_gc_wall_ms = sum(
            max(
                0,
                min(event[2], tf_build_end_ns) - max(event[1], tf_build_start_ns),
            ) / 1e6
            for event in tf_build_gc_events
        )
        tf_build_gc_cpu_ms = sum(event[4] for event in tf_build_gc_events)
        tf_build_gc_generations = ",".join(
            str(event[5]) for event in tf_build_gc_events
        ) or "none"
        tf_build_gc_tids = ",".join(
            str(tid) for tid in sorted({event[0] for event in tf_build_gc_events})
        ) or "none"
        slow_gc_event = any(
            event[3] >= 1.0 for event in recent_gc_events
        )

        self._record_update_stats(
            callback_end_ns,
            interval,
            callback_duration,
            tf_build_ms,
            tf_build_thread_cpu_ms,
            recent_gc_events,
            tf_build_gc_events,
            tf_build_start_ns,
            tf_build_end_ns,
        )

        slow_stage = max(
            clock_ms,
            odom_build_ms,
            odom_publish_ms,
            tf_build_ms,
            tf_publish_ms,
        )
        if (
            interval > 0.1
            or callback_duration > 0.05
            or slow_stage > 10.0
            or slow_gc_event
        ):
            ros_time = self.get_clock().now().nanoseconds / 1e9
            self.get_logger().warning(
                "UPDATE_TIMING "
                f"ros_time={ros_time:.6f} "
                f"native_tid={native_tid} "
                f"interval_ms={interval * 1000.0:.2f} "
                f"total_ms={callback_duration * 1000.0:.2f} "
                f"clock_ms={clock_ms:.2f} "
                f"odom_build_ms={odom_build_ms:.2f} "
                f"odom_publish_ms={odom_publish_ms:.2f} "
                f"odom_publish_thread_cpu_ms={odom_publish_thread_cpu_ms:.2f} "
                f"tf_build_ms={tf_build_ms:.2f} "
                f"tf_build_thread_cpu_ms={tf_build_thread_cpu_ms:.2f} "
                f"gc_events_since_update_count={len(recent_gc_events)} "
                f"gc_events_since_update_wall_ms={gc_events_since_update_wall_ms:.2f} "
                f"gc_events_since_update_thread_cpu_ms={gc_events_since_update_cpu_ms:.2f} "
                f"gc_events_since_update_collected={gc_events_since_update_collected} "
                f"gc_events_since_update_tids={gc_events_since_update_tids} "
                f"tf_build_gc_count={len(tf_build_gc_events)} "
                f"tf_build_gc_wall_ms={tf_build_gc_wall_ms:.2f} "
                f"tf_build_gc_thread_cpu_ms={tf_build_gc_cpu_ms:.2f} "
                f"tf_build_gc_generations={tf_build_gc_generations} "
                f"tf_build_gc_tids={tf_build_gc_tids} "
                f"tf_publish_ms={tf_publish_ms:.2f} "
                f"tf_publish_thread_cpu_ms={tf_publish_thread_cpu_ms:.2f} "
                f"callback_thread_cpu_ms={callback_thread_cpu_ms:.2f}"
            )

    def scan_callback(self):
        callback_start = time.monotonic()
        interval = (
            callback_start - self.last_scan_callback
            if self.last_scan_callback > 0.0
            else 0.0
        )
        self.last_scan_callback = callback_start

        with self._state_lock:
            x = self.x
            y = self.y
            yaw = self.yaw

        stamp = self.get_clock().now().to_msg()
        scan_build_ms, scan_publish_ms = self.publish_scan(
            stamp, x, y, yaw
        )
        callback_duration_ms = (time.monotonic() - callback_start) * 1000.0

        if interval > 0.15 or callback_duration_ms > 50.0:
            self.get_logger().warning(
                "SCAN_TIMING "
                f"interval_ms={interval * 1000.0:.2f} "
                f"total_ms={callback_duration_ms:.2f} "
                f"build_ms={scan_build_ms:.2f} "
                f"publish_ms={scan_publish_ms:.2f}"
            )

    def publish_scan(self, stamp, x, y, yaw):
        scan_build_start = time.monotonic()
        scan = LaserScan()
        scan.header.stamp = stamp
        scan.header.frame_id = "base_link"
        scan.angle_min = -2.35619449
        scan.angle_max = 2.35619449
        scan.angle_increment = math.pi / 180.0
        scan.time_increment = 0.0
        scan.scan_time = 1.0 / self.scan_rate
        scan.range_min = 0.12
        scan.range_max = 8.0

        angle = scan.angle_min
        while angle <= scan.angle_max + 1e-8:
            world_angle = yaw + angle
            dx = math.cos(world_angle)
            dy = math.sin(world_angle)

            distance = ray_box(
                x, y, dx, dy, self.map_bounds
            )

            for box in self.obstacles:
                hit = ray_box(x, y, dx, dy, box)
                if hit is not None and hit > 0.0:
                    distance = min(distance, hit)

            if distance is None or distance > scan.range_max:
                scan.ranges.append(float("inf"))
            else:
                scan.ranges.append(max(scan.range_min, distance))

            angle += scan.angle_increment

        scan.intensities = [0.0] * len(scan.ranges)

        scan_build_ms = (time.monotonic() - scan_build_start) * 1000.0
        scan_publish_start = time.monotonic()
        self.scan_pub.publish(scan)
        scan_publish_ms = (time.monotonic() - scan_publish_start) * 1000.0
        return scan_build_ms, scan_publish_ms


def main(args=None):
    rclpy.init(args=args)
    node = MockNavigationSimulator()
    executor = MultiThreadedExecutor(num_threads=3)
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.stop_gc_diagnostics()
        with node._state_lock:
            node.v = 0.0
            node.w = 0.0
        executor.remove_node(node)
        executor.shutdown()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
