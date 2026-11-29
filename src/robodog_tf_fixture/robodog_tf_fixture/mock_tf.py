"""Synthetic identity TF publishers for software integration tests only.

These nodes do not consume sensors, estimate motion, or represent physical state.
They publish a stationary identity transform so TF consumers can test frame
connectivity. Keep the two edges in separate nodes to make TF authority explicit.
"""

import rclpy
from geometry_msgs.msg import TransformStamped
from rclpy.node import Node
from tf2_ros import TransformBroadcaster


class IdentityTransformPublisher(Node):
    """Publish one explicitly synthetic identity transform at a fixed rate."""

    def __init__(self, node_name: str, parent_default: str, child_default: str):
        super().__init__(node_name)
        self.declare_parameter("parent_frame", parent_default)
        self.declare_parameter("child_frame", child_default)
        self.declare_parameter("publish_rate_hz", 10.0)

        self._parent = str(self.get_parameter("parent_frame").value)
        self._child = str(self.get_parameter("child_frame").value)
        rate = float(self.get_parameter("publish_rate_hz").value)
        if not self._parent or not self._child or self._parent == self._child:
            raise ValueError("parent_frame and child_frame must be distinct non-empty names")
        if rate <= 0.0:
            raise ValueError("publish_rate_hz must be greater than zero")

        self._broadcaster = TransformBroadcaster(self)
        self._timer = self.create_timer(1.0 / rate, self._publish)
        self.get_logger().warning(
            f"TEST FIXTURE ONLY: publishing stationary identity TF "
            f"{self._parent} -> {self._child}; not a localization/odometry estimate."
        )

    def _publish(self):
        transform = TransformStamped()
        transform.header.stamp = self.get_clock().now().to_msg()
        transform.header.frame_id = self._parent
        transform.child_frame_id = self._child
        transform.transform.rotation.w = 1.0
        self._broadcaster.sendTransform(transform)


def _run(node_name: str, parent: str, child: str, args=None):
    rclpy.init(args=args)
    node = IdentityTransformPublisher(node_name, parent, child)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


def main_map_odom(args=None):
    _run("mock_map_odom_tf_publisher", "map", "odom", args)


def main_odom_base(args=None):
    _run("mock_odom_base_tf_publisher", "odom", "base_link", args)
