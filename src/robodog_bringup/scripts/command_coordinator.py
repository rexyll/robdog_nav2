#!/usr/bin/env python3
"""ROS 2 adapter for the fail-closed command coordinator."""

import math
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from command_coordinator_core import CommandCoordinatorCore


class CommandCoordinator(Node):

    def __init__(self):
        super().__init__("command_coordinator")

        self.declare_parameter(
            "gateway_topic",
            "/action_gateway/active_operation",
        )
        self.declare_parameter(
            "protocol_topic",
            "/command_coordinator/protocol",
        )
        self.declare_parameter(
            "gateway_timeout_sec",
            0.35,
        )
        self.declare_parameter(
            "publish_rate_hz",
            20.0,
        )

        gateway_topic = str(
            self.get_parameter("gateway_topic").value
        )
        protocol_topic = str(
            self.get_parameter("protocol_topic").value
        )
        gateway_timeout = float(
            self.get_parameter("gateway_timeout_sec").value
        )
        publish_rate = float(
            self.get_parameter("publish_rate_hz").value
        )

        if not math.isfinite(gateway_timeout) or gateway_timeout <= 0.0:
            raise ValueError(
                "gateway_timeout_sec must be finite and positive"
            )

        if not math.isfinite(publish_rate) or publish_rate <= 0.0:
            raise ValueError(
                "publish_rate_hz must be finite and positive"
            )

        self._core = CommandCoordinatorCore(
            gateway_timeout_sec=gateway_timeout,
        )

        self._protocol_pub = self.create_publisher(
            String,
            protocol_topic,
            10,
        )

        self._gateway_sub = self.create_subscription(
            String,
            gateway_topic,
            self._on_gateway_snapshot,
            10,
        )

        self._timer = self.create_timer(
            1.0 / publish_rate,
            self._publish_protocol,
        )

        self.get_logger().info(
            f"Gateway input: {gateway_topic}"
        )
        self.get_logger().info(
            f"Protocol output: {protocol_topic}"
        )
        self.get_logger().info(
            f"Gateway timeout: {gateway_timeout:.3f}s; "
            f"protocol rate: {publish_rate:.1f}Hz"
        )

        # Publish a canonical idle bootstrap immediately.
        # The periodic timer keeps publishing even before Gateway discovery.
        self._publish_protocol()

    def _on_gateway_snapshot(self, msg):
        accepted = self._core.update_gateway_snapshot(
            msg.data,
            time.monotonic(),
        )

        if not accepted:
            self.get_logger().warning(
                "Gateway snapshot rejected; authority revoked: "
                f"{self._core.last_error}"
            )

    def _publish_protocol(self):
        payload = self._core.protocol_message(
            time.monotonic(),
        )

        msg = String()
        # Core already returns a serialized JSON string.
        msg.data = payload
        self._protocol_pub.publish(msg)

    def destroy_node(self):
        if hasattr(self, "_timer"):
            self._timer.cancel()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None

    try:
        node = CommandCoordinator()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
