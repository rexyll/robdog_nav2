#!/usr/bin/env python3

import math
import time

import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions

from geometry_msgs.msg import Twist
from std_msgs.msg import String

from cmd_vel_authority_core import CmdVelAuthorityCore


class CmdVelArbiter(Node):

    def __init__(self):
        super().__init__("cmd_vel_arbiter")

        self.declare_parameter("input_timeout_sec", 0.25)
        self.declare_parameter("coordinator_lease_timeout_sec", 0.5)
        self.declare_parameter("publish_rate_hz", 50.0)

        input_timeout = float(
            self.get_parameter("input_timeout_sec").value
        )
        lease_timeout = float(
            self.get_parameter("coordinator_lease_timeout_sec").value
        )
        rate = float(self.get_parameter("publish_rate_hz").value)

        if not math.isfinite(rate) or rate <= 0.0:
            raise ValueError(
                "publish_rate_hz must be finite and positive"
            )

        self.core = CmdVelAuthorityCore(
            input_timeout_sec=input_timeout,
            lease_timeout_sec=lease_timeout,
        )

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

        # One message carries both source selection and lease renewal.
        self.authority_sub = self.create_subscription(
            String,
            "cmd_vel_arbiter/coordinator_heartbeat",
            self._on_authority,
            10,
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
            "authority=none; output locked to zero"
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

    def _on_command(self, source, msg):
        accepted = self.core.update_command(
            source,
            self._twist_values(msg),
            time.monotonic(),
        )

        if not accepted:
            self.get_logger().warning(
                f"Rejected invalid Twist from {source}"
            )

    def _on_authority(self, msg):
        now = time.monotonic()
        previous_source = self.core.active_source
        requested_source = msg.data

        accepted = self.core.accept_authority(
            requested_source,
            now,
        )

        current_source = self.core.active_source

        # Publish zero immediately on revocation, invalid input,
        # or source transition. A new source must provide a new Twist.
        if (
            not accepted
            or requested_source == "none"
            or previous_source != current_source
        ):
            self._publish_zero()

        if not accepted:
            self.get_logger().warning(
                f"Invalid authority {requested_source!r}; "
                "all command authority revoked"
            )
            return

        if previous_source != current_source:
            self.get_logger().info(
                f"Authority changed: {previous_source} -> "
                f"{current_source}; command caches cleared"
            )

        elif current_source == "none":
            self.get_logger().info(
                "Coordinator revoked command authority"
            )

    def _on_timer(self):
        now = time.monotonic()

        # status() checks the lease and automatically revokes an
        # expired authorization before the output is calculated.
        status_data = self.core.status(now)
        values = self.core.output(now)

        self.output_pub.publish(self._make_twist(values))

        status = String()
        status.data = (
            f"active_source={status_data['active_source']};"
            f"input_fresh={str(status_data['input_fresh']).lower()};"
            f"lease_fresh={str(status_data['lease_fresh']).lower()};"
            f"output_enabled={str(status_data['output_enabled']).lower()}"
        )
        self.status_pub.publish(status)

    def stop(self):
        """Revoke all authority and publish a final zero command."""
        self.core.revoke()
        self._publish_zero()


def main(args=None):
    rclpy.init(
        args=args,
        signal_handler_options=SignalHandlerOptions.NO,
    )
    node = None

    try:
        node = CmdVelArbiter()
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        if node is not None:
            try:
                node.stop()
            finally:
                node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
