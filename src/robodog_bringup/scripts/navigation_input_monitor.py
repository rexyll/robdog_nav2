#!/usr/bin/env python3
"""Read-only monitor for Nav2 odometry, LaserScan, and TF input contracts."""

import math
import time
from typing import Dict, Optional, Tuple

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformException, TransformListener

from navigation_input_contract_core import (
    FRESH,
    INVALID,
    NOT_RECEIVED,
    STALE,
    classify_receive_age,
    validate_laser_scan,
    validate_odometry,
)


class NavigationInputMonitor(Node):
    """Observe input health only; never publishes transforms or commands."""

    def __init__(self) -> None:
        super().__init__("navigation_input_monitor")

        self.declare_parameter("odom_topic", "/odom")
        self.declare_parameter("scan_topic", "/scan")
        self.declare_parameter("diagnostics_topic", "/diagnostics/navigation_input")
        self.declare_parameter("map_frame", "map")
        self.declare_parameter("odom_frame", "odom")
        self.declare_parameter("base_frame", "base_link")
        self.declare_parameter("scan_frame", "base_link")
        self.declare_parameter("odom_timeout_sec", 0.5)
        self.declare_parameter("scan_timeout_sec", 0.5)
        self.declare_parameter("odom_stamp_max_age_sec", 1.0)
        self.declare_parameter("scan_stamp_max_age_sec", 1.0)
        self.declare_parameter("tf_timeout_sec", 0.5)
        self.declare_parameter("map_to_odom_max_age_sec", 0.0)
        self.declare_parameter("future_tolerance_sec", 0.05)
        self.declare_parameter("publish_rate_hz", 5.0)

        self._odom_topic = str(self.get_parameter("odom_topic").value)
        self._scan_topic = str(self.get_parameter("scan_topic").value)
        self._map_frame = str(self.get_parameter("map_frame").value)
        self._odom_frame = str(self.get_parameter("odom_frame").value)
        self._base_frame = str(self.get_parameter("base_frame").value)
        self._scan_frame = str(self.get_parameter("scan_frame").value)
        self._odom_timeout = float(self.get_parameter("odom_timeout_sec").value)
        self._scan_timeout = float(self.get_parameter("scan_timeout_sec").value)
        self._odom_stamp_max_age = float(
            self.get_parameter("odom_stamp_max_age_sec").value
        )
        self._scan_stamp_max_age = float(
            self.get_parameter("scan_stamp_max_age_sec").value
        )
        self._tf_timeout = float(self.get_parameter("tf_timeout_sec").value)
        self._map_odom_max_age = float(
            self.get_parameter("map_to_odom_max_age_sec").value
        )
        self._future_tolerance = float(
            self.get_parameter("future_tolerance_sec").value
        )
        publish_rate = float(self.get_parameter("publish_rate_hz").value)

        positive_values = (
            self._odom_timeout,
            self._scan_timeout,
            self._tf_timeout,
            publish_rate,
        )
        if any(not math.isfinite(value) or value <= 0.0 for value in positive_values):
            raise ValueError("timeouts and publish_rate_hz must be finite and positive")
        stamp_values = (
            self._odom_stamp_max_age,
            self._scan_stamp_max_age,
            self._map_odom_max_age,
            self._future_tolerance,
        )
        if any(not math.isfinite(value) for value in stamp_values):
            raise ValueError("stamp ages and tolerances must be finite")
        if any(not value.strip() for value in (
            self._map_frame,
            self._odom_frame,
            self._base_frame,
            self._scan_frame,
            self._odom_topic,
            self._scan_topic,
        )):
            raise ValueError("topic and frame parameters must be non-empty")
        if min(
            self._odom_stamp_max_age,
            self._scan_stamp_max_age,
            self._map_odom_max_age,
            self._future_tolerance,
        ) < 0.0:
            raise ValueError("stamp ages and tolerances must be non-negative")

        self._streams: Dict[str, Dict[str, Optional[object]]] = {
            "odometry": {"last_rx": None, "result": None},
            "laser_scan": {"last_rx": None, "result": None},
        }

        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self)
        self._diagnostics_pub = self.create_publisher(
            DiagnosticArray,
            str(self.get_parameter("diagnostics_topic").value),
            10,
        )
        self._odom_sub = self.create_subscription(
            Odometry,
            self._odom_topic,
            self._on_odometry,
            qos_profile_sensor_data,
        )
        self._scan_sub = self.create_subscription(
            LaserScan,
            self._scan_topic,
            self._on_scan,
            qos_profile_sensor_data,
        )
        self._timer = self.create_timer(1.0 / publish_rate, self._publish_diagnostics)

        self.get_logger().info(
            "Read-only navigation input monitor ready: "
            f"odom={self._odom_topic} scan={self._scan_topic} "
            f"frames={self._map_frame}->{self._odom_frame}->{self._base_frame}; "
            "no TF or cmd_vel publisher is created"
        )

    def _now_ros_ns(self) -> Optional[int]:
        value = self.get_clock().now().nanoseconds
        return value if value > 0 else None

    def _on_odometry(self, message: Odometry) -> None:
        result = validate_odometry(
            message,
            expected_odom_frame=self._odom_frame,
            expected_base_frame=self._base_frame,
            now_ros_ns=self._now_ros_ns(),
            max_stamp_age_sec=self._odom_stamp_max_age,
            future_tolerance_sec=self._future_tolerance,
        )
        self._streams["odometry"]["last_rx"] = time.monotonic()
        self._streams["odometry"]["result"] = result

    def _on_scan(self, message: LaserScan) -> None:
        result = validate_laser_scan(
            message,
            expected_frame=self._scan_frame,
            now_ros_ns=self._now_ros_ns(),
            max_stamp_age_sec=self._scan_stamp_max_age,
            future_tolerance_sec=self._future_tolerance,
        )
        self._streams["laser_scan"]["last_rx"] = time.monotonic()
        self._streams["laser_scan"]["result"] = result

    @staticmethod
    def _level(state: str) -> int:
        if state == FRESH:
            return DiagnosticStatus.OK
        if state == NOT_RECEIVED:
            return DiagnosticStatus.WARN
        return DiagnosticStatus.ERROR

    def _stream_status(
        self,
        name: str,
        stream: Dict[str, Optional[object]],
        timeout: float,
    ) -> DiagnosticStatus:
        state, age = classify_receive_age(stream["last_rx"], time.monotonic(), timeout)
        result = stream["result"]
        reason = "no_message_received"
        metrics: Tuple[Tuple[str, str], ...] = ()
        if state == FRESH and result is not None:
            state = result.state
            reason = result.reason
            metrics = result.metrics
        elif state == STALE:
            reason = "receive_timeout"
        elif state == INVALID:
            reason = "receive_clock_invalid"

        status = DiagnosticStatus()
        status.name = f"robodog_navigation_input/{name}"
        status.hardware_id = "ROS 2 navigation input contract"
        status.level = self._level(state)
        status.message = reason
        status.values = [
            KeyValue(key="state", value=state),
            KeyValue(key="reason", value=reason),
            KeyValue(key="timeout_sec", value=f"{timeout:.3f}"),
        ]
        if age is not None:
            status.values.append(KeyValue(key="receive_age_sec", value=f"{age:.6f}"))
        status.values.extend(KeyValue(key=key, value=value) for key, value in metrics)
        return status

    def _transform_status(
        self,
        name: str,
        target_frame: str,
        source_frame: str,
        max_age_sec: float,
        allow_zero_stamp: bool = False,
    ) -> DiagnosticStatus:
        status = DiagnosticStatus()
        status.name = f"robodog_navigation_input/tf_{name}"
        status.hardware_id = "tf2"
        status.values = [
            KeyValue(key="target_frame", value=target_frame),
            KeyValue(key="source_frame", value=source_frame),
            KeyValue(key="max_age_sec", value=f"{max_age_sec:.3f}"),
        ]
        try:
            transform = self._tf_buffer.lookup_transform(
                target_frame, source_frame, Time()
            )
        except TransformException as exc:
            status.level = DiagnosticStatus.ERROR
            status.message = "transform_unavailable"
            status.values.append(KeyValue(key="exception", value=str(exc)[:240]))
            status.values.append(KeyValue(key="state", value=INVALID))
            return status

        translation = transform.transform.translation
        rotation = transform.transform.rotation
        numbers = (
            translation.x, translation.y, translation.z,
            rotation.x, rotation.y, rotation.z, rotation.w,
        )
        if any(not (value == value and abs(value) != float("inf")) for value in numbers):
            status.level = DiagnosticStatus.ERROR
            status.message = "transform_contains_non_finite_values"
            status.values.append(KeyValue(key="state", value=INVALID))
            return status
        quaternion_norm = sum(value * value for value in (
            rotation.x, rotation.y, rotation.z, rotation.w
        )) ** 0.5
        if quaternion_norm < 1e-6:
            status.level = DiagnosticStatus.ERROR
            status.message = "transform_rotation_degenerate"
            status.values.append(KeyValue(key="state", value=INVALID))
            return status

        stamp_ns = (
            int(transform.header.stamp.sec) * 1_000_000_000
            + int(transform.header.stamp.nanosec)
        )
        now_ns = self._now_ros_ns()
        if stamp_ns == 0 and not allow_zero_stamp:
            status.level = DiagnosticStatus.ERROR
            status.message = "transform_stamp_zero"
            status.values.append(KeyValue(key="state", value=INVALID))
            return status
        if now_ns is not None and stamp_ns > 0:
            age_sec = (now_ns - stamp_ns) / 1e9
            status.values.append(
                KeyValue(key="stamp_age_sec", value=f"{age_sec:.6f}")
            )
            if age_sec < -self._future_tolerance:
                status.level = DiagnosticStatus.ERROR
                status.message = "transform_stamp_in_future"
                status.values.append(KeyValue(key="state", value=INVALID))
                return status
            if max_age_sec > 0.0 and age_sec > max_age_sec:
                status.level = DiagnosticStatus.ERROR
                status.message = "transform_stale"
                status.values.append(KeyValue(key="state", value=STALE))
                return status

        status.level = DiagnosticStatus.OK
        status.message = "transform_available"
        status.values.append(KeyValue(key="state", value=FRESH))
        return status

    def _publish_diagnostics(self) -> None:
        message = DiagnosticArray()
        message.header.stamp = self.get_clock().now().to_msg()

        statuses = [
            self._stream_status(
                "odometry", self._streams["odometry"], self._odom_timeout
            ),
            self._stream_status(
                "laser_scan", self._streams["laser_scan"], self._scan_timeout
            ),
            self._transform_status(
                "map_to_odom",
                self._map_frame,
                self._odom_frame,
                self._map_odom_max_age,
                allow_zero_stamp=True,
            ),
            self._transform_status(
                "odom_to_base",
                self._odom_frame,
                self._base_frame,
                self._tf_timeout,
            ),
        ]

        summary = DiagnosticStatus()
        summary.name = "robodog_navigation_input/summary"
        summary.hardware_id = "ROS 2 navigation input contract"
        states = []
        for status in statuses:
            state_value = next(
                (entry.value for entry in status.values if entry.key == "state"),
                INVALID,
            )
            states.append(state_value)
        if all(state == FRESH for state in states):
            summary.level = DiagnosticStatus.OK
            summary.message = "all_navigation_inputs_fresh"
            summary_state = FRESH
        elif any(state == INVALID for state in states):
            summary.level = DiagnosticStatus.ERROR
            summary.message = "one_or_more_navigation_inputs_invalid"
            summary_state = INVALID
        elif any(state == STALE for state in states):
            summary.level = DiagnosticStatus.ERROR
            summary.message = "one_or_more_navigation_inputs_stale"
            summary_state = STALE
        else:
            summary.level = DiagnosticStatus.WARN
            summary.message = "navigation_inputs_not_received_or_not_ready"
            summary_state = NOT_RECEIVED
        summary.values = [KeyValue(key="state", value=summary_state)]

        message.status = statuses + [summary]
        self._diagnostics_pub.publish(message)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = NavigationInputMonitor()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
