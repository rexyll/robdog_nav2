#!/usr/bin/env python3

import math
import time

import rclpy
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.duration import Duration
from safe_multi_threaded_executor import SafeMultiThreadedExecutor
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from rclpy.qos import (
    QoSProfile,
    ReliabilityPolicy,
    DurabilityPolicy,
    HistoryPolicy,
)

from geometry_msgs.msg import Twist, PolygonStamped
from rclpy.time import Time
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from cmd_vel_protocol_authority_core import CmdVelProtocolAuthorityCore
from footprint_message_validator import FootprintMessageValidator
from footprint_stream_core import FootprintStreamCore
from footprint_motion_gate_core import FootprintMotionGateCore


class CmdVelArbiter(Node):

    def __init__(self, *, parameter_overrides=None):
        super().__init__(
            "cmd_vel_arbiter",
            parameter_overrides=parameter_overrides,
        )

        self.declare_parameter("input_timeout_sec", 0.25)
        self.declare_parameter("coordinator_lease_timeout_sec", 0.5)
        self.declare_parameter("publish_rate_hz", 50.0)
        self.declare_parameter(
            "coordinator_protocol_topic",
            "/command_coordinator/protocol",
        )

        self.declare_parameter(
            "footprint_topic",
            "/local_costmap/published_footprint",
        )
        self.declare_parameter("footprint_timeout_sec", 0.5)
        self.declare_parameter("footprint_expected_frame_id", "odom")
        self.declare_parameter("footprint_base_frame_id", "base_link")
        self.declare_parameter("footprint_tf_lookup_timeout_sec", 0.05)
        self.declare_parameter("footprint_max_future_skew_sec", 0.05)
        self.declare_parameter("footprint_required_messages", 2)

        input_timeout = float(
            self.get_parameter("input_timeout_sec").value
        )
        lease_timeout = float(
            self.get_parameter("coordinator_lease_timeout_sec").value
        )
        rate = float(self.get_parameter("publish_rate_hz").value)
        protocol_topic = str(
            self.get_parameter("coordinator_protocol_topic").value
        )

        footprint_topic = str(
            self.get_parameter("footprint_topic").value
        )
        footprint_timeout = float(
            self.get_parameter("footprint_timeout_sec").value
        )
        footprint_frame = str(
            self.get_parameter("footprint_expected_frame_id").value
        )
        footprint_base_frame = str(
            self.get_parameter("footprint_base_frame_id").value
        )
        tf_lookup_timeout = float(
            self.get_parameter("footprint_tf_lookup_timeout_sec").value
        )
        future_skew = float(
            self.get_parameter("footprint_max_future_skew_sec").value
        )
        required_messages = int(
            self.get_parameter("footprint_required_messages").value
        )

        if not protocol_topic:
            raise ValueError("coordinator_protocol_topic must not be empty")

        if not footprint_topic:
            raise ValueError("footprint_topic must not be empty")

        if not footprint_frame:
            raise ValueError("footprint_expected_frame_id must not be empty")

        if not footprint_base_frame:
            raise ValueError("footprint_base_frame_id must not be empty")

        if (
            not math.isfinite(tf_lookup_timeout)
            or tf_lookup_timeout <= 0.0
            or tf_lookup_timeout > footprint_timeout
        ):
            raise ValueError(
                "footprint_tf_lookup_timeout_sec must be finite, positive, "
                "and no greater than footprint_timeout_sec"
            )

        if not math.isfinite(rate) or rate <= 0.0:
            raise ValueError(
                "publish_rate_hz must be finite and positive"
            )

        if not math.isfinite(footprint_timeout) or footprint_timeout <= 0.0:
            raise ValueError(
                "footprint_timeout_sec must be finite and positive"
            )

        if not math.isfinite(future_skew) or future_skew < 0.0:
            raise ValueError(
                "footprint_max_future_skew_sec must be finite and nonnegative"
            )

        if required_messages < 2:
            raise ValueError(
                "footprint_required_messages must be >= 2"
            )

        # Keep the protocol state separate from the Footprint motion gate.
        # A Footprint failure must not reset Coordinator replay protection.
        self.protocol_authority = CmdVelProtocolAuthorityCore(
            input_timeout_sec=input_timeout,
            lease_timeout_sec=lease_timeout,
        )
        self.core = FootprintMotionGateCore(self.protocol_authority)

        self.footprint_validator = FootprintMessageValidator(
            expected_frame_id=footprint_frame,
            max_stamp_age_sec=footprint_timeout,
            max_future_skew_sec=future_skew,
            min_points=6,
            min_area=1.0e-4,
        )
        self.footprint_stream = FootprintStreamCore(
            timeout_sec=footprint_timeout,
            required_messages=required_messages,
        )

        # Validate the transform at the Footprint message timestamp before
        # admitting that geometry into the motion gate. The lookup below uses
        # a bounded timeout. The node runs with multiple executor workers so
        # the Reentrant TF listener callback can still process /tf while the
        # Footprint subscription callback waits for a short propagation delay.
        self.footprint_base_frame_id = footprint_base_frame
        self.footprint_tf_lookup_timeout = Duration(
            seconds=tf_lookup_timeout
        )
        self.tf_buffer = Buffer(node=self)
        self.tf_listener = TransformListener(self.tf_buffer, self)

        self._gate_ready = False
        self._last_ros_now_sec = None
        self._last_footprint_valid = False
        self._last_footprint_reason = "no_footprint_received"
        self._last_footprint_frame_id = ""
        self._last_footprint_tf_error = ""
        self._last_valid_receive_monotonic = None
        self._last_footprint_receive_monotonic = None
        self._last_logged_footprint_reason = None

        self.nav_sub = self.create_subscription(
            Twist,
            "cmd_vel_nav",
            lambda msg: self._on_command("nav", msg),
            10,
        )

        self.docking_sub = self.create_subscription(
            Twist,
            "cmd_vel_docking",
            lambda msg: self._on_command("docking", msg),
            10,
        )

        self.authority_sub = self.create_subscription(
            String,
            protocol_topic,
            self._on_authority,
            10,
        )

        # Keep potentially blocking exact-stamp TF lookups out of the
        # default callback group. A lookup may wait up to 50ms; isolating this
        # subscription lets Coordinator, velocity, and timer callbacks remain
        # serviceable while Footprint admission is waiting for TF. The
        # mutually-exclusive group preserves ordered Footprint stream updates.
        self.footprint_callback_group = MutuallyExclusiveCallbackGroup()

        # Match the local costmap's RELIABLE + TRANSIENT_LOCAL publisher.
        # A latched sample counts as only one observation. StreamCore
        # requires another advancing valid sample before opening the gate.
        footprint_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        self.footprint_sub = self.create_subscription(
            PolygonStamped,
            footprint_topic,
            self._on_footprint,
            footprint_qos,
            callback_group=self.footprint_callback_group,
        )

        self.output_pub = self.create_publisher(
            Twist,
            "cmd_vel_selected",
            10,
        )

        self.status_pub = self.create_publisher(
            String,
            "cmd_vel_arbiter/status",
            10,
        )

        self.timer = self.create_timer(
            1.0 / rate,
            self._on_timer,
        )

        self.get_logger().info(
            "cmd_vel_arbiter ready: "
            f"input_timeout={input_timeout:.3f}s, "
            f"lease_timeout={lease_timeout:.3f}s, "
            f"rate={rate:.1f}Hz; "
            f"protocol_topic={protocol_topic}; "
            f"footprint_topic={footprint_topic}; "
            f"footprint_timeout={footprint_timeout:.3f}s; "
            f"footprint_frame={footprint_frame}; "
            f"footprint_required_messages={required_messages}; "
            "initial motion gate=CLOSED"
        )

    @staticmethod
    def _twist_values(msg):
        return (
            msg.linear.x,
            msg.linear.y,
            msg.linear.z,
            msg.angular.x,
            msg.angular.y,
            msg.angular.z,
        )

    @staticmethod
    def _make_twist(values):
        msg = Twist()
        (
            msg.linear.x,
            msg.linear.y,
            msg.linear.z,
            msg.angular.x,
            msg.angular.y,
            msg.angular.z,
        ) = values
        return msg

    def _publish_zero(self):
        self.output_pub.publish(Twist())

    def _set_gate_readiness(self, ready, reason):
        if ready == self._gate_ready:
            return

        previous = self._gate_ready
        self._gate_ready = ready
        self.core.set_footprint_ready(ready)

        if previous and not ready:
            # A readiness loss must immediately stop both NAV and DOCKING.
            self._publish_zero()
            self.get_logger().error(
                f"Footprint motion gate CLOSED: {reason}"
            )
        elif ready:
            self.get_logger().info(
                "Footprint motion gate READY; "
                "waiting for fresh Coordinator authorization "
                "and a new velocity command"
            )

    def _validate_footprint_transform(self, msg):
        """Require the source-to-base transform at this exact ROS timestamp."""
        stamp = Time.from_msg(
            msg.header.stamp,
            clock_type=self.get_clock().clock_type,
        )
        self.tf_buffer.lookup_transform(
            self.footprint_base_frame_id,
            msg.header.frame_id,
            stamp,
            timeout=self.footprint_tf_lookup_timeout,
        )

    def _on_footprint(self, msg):
        monotonic_now = time.monotonic()

        previous_receive = self._last_footprint_receive_monotonic
        self._last_footprint_receive_monotonic = monotonic_now

        receive_interval_ms = (
            None
            if previous_receive is None
            else (monotonic_now - previous_receive) * 1000.0
        )

        ros_now_sec = (
            self.get_clock().now().nanoseconds / 1.0e9
        )

        self._last_footprint_frame_id = msg.header.frame_id

        # ROS clock rollback starts a new timestamp validation epoch.
        # Do not count the message that exposed the rollback.
        if (
            self._last_ros_now_sec is not None
            and ros_now_sec < self._last_ros_now_sec - 1.0e-6
        ):
            self.footprint_validator.reset()
            self.footprint_stream.reset()
            self._last_valid_receive_monotonic = None
            self._last_footprint_valid = False
            self._last_footprint_reason = "ros_clock_moved_backwards"
            self._last_ros_now_sec = ros_now_sec

            self._set_gate_readiness(
                False,
                "ros_clock_moved_backwards",
            )
            self._publish_zero()
            self.get_logger().error(
                "ROS clock moved backwards; Footprint validation "
                "stream reset and motion gate closed"
            )
            return

        self._last_ros_now_sec = ros_now_sec

        valid, reason = self.footprint_validator.validate(
            msg,
            ros_now_sec,
        )

        if valid:
            try:
                self._validate_footprint_transform(msg)
                self._last_footprint_tf_error = ""
            except TransformException as exc:
                valid = False
                reason = "footprint_transform_unavailable"
                self._last_footprint_tf_error = str(exc)

        self._last_footprint_valid = valid

        if valid:
            self._last_valid_receive_monotonic = monotonic_now
            self._last_footprint_reason = "awaiting_stream_readiness"

            ready = self.footprint_stream.update(
                True,
                monotonic_now,
            )

            if ready:
                self._last_footprint_reason = "ok"
                self._set_gate_readiness(True, "ok")
            else:
                self._last_footprint_reason = (
                    "awaiting_additional_valid_footprint"
                )

        else:
            self._last_footprint_reason = reason
            self._last_valid_receive_monotonic = None

            # An invalid observation breaks the consecutive-valid streak.
            self.footprint_stream.update(False, monotonic_now)
            self._set_gate_readiness(False, reason)

            if reason != self._last_logged_footprint_reason:
                if reason in (
                    "non_increasing_stamp",
                    "stale_stamp",
                    "future_stamp",
                ):
                    current_stamp = (
                        self.footprint_validator._stamp_to_sec(
                            msg.header.stamp
                        )
                    )
                    last_stamp = (
                        self.footprint_validator.last_accepted_stamp
                    )

                    stamp_delta_ms = (
                        None
                        if current_stamp is None or last_stamp is None
                        else (current_stamp - last_stamp) * 1000.0
                    )
                    stamp_age_ms = (
                        None
                        if current_stamp is None
                        else (ros_now_sec - current_stamp) * 1000.0
                    )

                    self.get_logger().error(
                        "FOOTPRINT_STAMP_DIAGNOSTIC "
                        f"reason={reason} "
                        f"frame={msg.header.frame_id!r} "
                        f"current_sec={msg.header.stamp.sec} "
                        f"current_nanosec={msg.header.stamp.nanosec} "
                        f"current_stamp={current_stamp!r} "
                        f"last_accepted_stamp={last_stamp!r} "
                        f"stamp_delta_ms={stamp_delta_ms!r} "
                        f"ros_now={ros_now_sec:.9f} "
                        f"stamp_age_ms={stamp_age_ms!r} "
                        f"receive_interval_ms={receive_interval_ms!r}"
                    )
                elif reason == "footprint_transform_unavailable":
                    self.get_logger().error(
                        "Footprint message rejected: "
                        f"{reason}; source={msg.header.frame_id!r}; "
                        f"target={self.footprint_base_frame_id!r}; "
                        f"stamp={msg.header.stamp.sec}."
                        f"{msg.header.stamp.nanosec:09d}; "
                        f"error={self._last_footprint_tf_error}"
                    )
                else:
                    self.get_logger().error(
                        f"Footprint message rejected: {reason}"
                    )

        self._last_logged_footprint_reason = (
            None if valid else reason
        )

    def _on_command(self, source, msg):
        accepted = self.core.update_command(
            source,
            self._twist_values(msg),
            time.monotonic(),
        )

        if not accepted:
            self.get_logger().warning(
                f"Rejected Twist from {source}: "
                "Footprint gate or authority is not ready"
            )

    def _on_authority(self, msg):
        now = time.monotonic()
        previous_source = self.protocol_authority.active_source

        accepted, requested_source, reason = self.core.accept_protocol(
            msg.data,
            now,
        )

        current_source = self.protocol_authority.active_source

        if not accepted or previous_source != current_source:
            self._publish_zero()

        if not accepted:
            self.get_logger().warning(
                f"Coordinator protocol rejected: {reason}; "
                "command authority revoked"
            )
            return

        if previous_source != current_source:
            self.get_logger().info(
                f"Authority changed: {previous_source} -> "
                f"{current_source}; protocol={reason}"
            )

    def _on_timer(self):
        monotonic_now = time.monotonic()

        # Detect publisher interruption even when no invalid callback arrives.
        stream_ready = self.footprint_stream.is_ready(monotonic_now)

        if not stream_ready:
            last_valid = self.footprint_stream.freshness.last_valid_at

            if last_valid is None:
                if self._last_footprint_reason == "ok":
                    self._last_footprint_reason = "footprint_not_fresh"
            else:
                age = monotonic_now - last_valid
                if age > self.footprint_stream.freshness.timeout_sec:
                    self._last_footprint_reason = "footprint_timeout"

        self._set_gate_readiness(
            stream_ready,
            self._last_footprint_reason,
        )

        status_data = self.core.status(monotonic_now)
        values = self.core.output(monotonic_now)

        self.output_pub.publish(self._make_twist(values))

        last_valid = self.footprint_stream.freshness.last_valid_at
        if last_valid is None:
            footprint_age = -1.0
            footprint_fresh = False
        else:
            footprint_age = max(0.0, monotonic_now - last_valid)
            footprint_fresh = (
                footprint_age <= self.footprint_stream.freshness.timeout_sec
            )

        status = String()
        status.data = (
            f"active_source={status_data['active_source']};"
            f"input_fresh={str(status_data['input_fresh']).lower()};"
            f"lease_fresh={str(status_data['lease_fresh']).lower()};"
            f"output_enabled={str(status_data['output_enabled']).lower()};"
            f"footprint_valid={str(self._last_footprint_valid).lower()};"
            f"footprint_fresh={str(footprint_fresh).lower()};"
            f"footprint_ready={str(status_data['footprint_ready']).lower()};"
            f"authorized_after_footprint_ready="
            f"{str(status_data['authorized_after_footprint_ready']).lower()};"
            f"footprint_age_sec={footprint_age:.3f};"
            f"footprint_frame_id={self._last_footprint_frame_id};"
            f"footprint_base_frame_id={self.footprint_base_frame_id};"
            f"footprint_rejection_reason={self._last_footprint_reason}"
        )
        self.status_pub.publish(status)

    def stop(self):
        """Revoke authority and close Footprint gate before final zero."""
        self.protocol_authority.revoke()
        self._set_gate_readiness(False, "node_stopping")
        self._publish_zero()


def main(args=None):
    rclpy.init(
        args=args,
        signal_handler_options=SignalHandlerOptions.NO,
    )
    node = None
    executor = None

    try:
        node = CmdVelArbiter()
        # Three callback groups may need to make progress concurrently:
        # (1) Footprint admission can wait up to 50ms for exact-stamp TF,
        # (2) the Reentrant TF listener must populate the buffer, and
        # (3) the default group must keep Coordinator, velocity, and timer
        # callbacks responsive. Two workers can leave the third group starved.
        executor = SafeMultiThreadedExecutor(num_threads=3)
        executor.add_node(node)
        executor.spin()

    except KeyboardInterrupt:
        pass

    finally:
        # Stop accepting callbacks and wait for in-flight TF/Footprint and
        # authority callbacks before revoking state or destroying entities.
        if executor is not None:
            shutdown_complete = executor.shutdown(timeout_sec=5.0)
            if not shutdown_complete:
                if node is not None:
                    node.get_logger().warning(
                        "Executor shutdown exceeded 5s; waiting for the "
                        "spin thread and all worker callbacks before "
                        "destroying ROS entities"
                    )
                executor.shutdown(timeout_sec=None, wait_for_threads=True)

        if node is not None:
            node.stop()
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
