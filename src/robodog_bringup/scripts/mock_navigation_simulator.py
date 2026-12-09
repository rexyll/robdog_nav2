#!/usr/bin/env python3
import math
import time

import rclpy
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

        self.x = float(self.get_parameter("initial_x").value)
        self.y = float(self.get_parameter("initial_y").value)
        self.yaw = float(self.get_parameter("initial_yaw").value)

        self.v = 0.0
        self.w = 0.0
        self.last_command = 0.0
        self.last_update = time.monotonic()
        self.last_scan = 0.0

        self.max_v = 0.25
        self.min_v = -0.10
        self.max_w = 0.8

        self.odom_pub = self.create_publisher(Odometry, "/odom", 10)
        self.scan_pub = self.create_publisher(LaserScan, "/scan", 10)
        self.cmd_sub = self.create_subscription(
            Twist, "/cmd_vel", self.command_callback, 10
        )
        self.tf_broadcaster = TransformBroadcaster(self)

        self.timer = self.create_timer(1.0 / self.rate, self.update)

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

    def command_callback(self, msg):
        values = (
            msg.linear.x,
            msg.linear.y,
            msg.angular.z,
        )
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
        now = time.monotonic()
        dt = max(0.0, min(now - self.last_update, 0.1))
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

        stamp = self.get_clock().now().to_msg()

        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = "odom"
        odom.child_frame_id = "base_link"
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.orientation.z = math.sin(self.yaw / 2.0)
        odom.pose.pose.orientation.w = math.cos(self.yaw / 2.0)
        odom.twist.twist.linear.x = self.v
        odom.twist.twist.angular.z = self.w

        # Synthetic covariance for software testing only.
        odom.pose.covariance[0] = 0.01
        odom.pose.covariance[7] = 0.01
        odom.pose.covariance[35] = 0.02
        odom.twist.covariance[0] = 0.02
        odom.twist.covariance[35] = 0.03
        self.odom_pub.publish(odom)

        tf = TransformStamped()
        tf.header.stamp = stamp
        tf.header.frame_id = "odom"
        tf.child_frame_id = "base_link"
        tf.transform.translation.x = self.x
        tf.transform.translation.y = self.y
        tf.transform.rotation.z = math.sin(self.yaw / 2.0)
        tf.transform.rotation.w = math.cos(self.yaw / 2.0)
        self.tf_broadcaster.sendTransform(tf)

        if now - self.last_scan >= 1.0 / self.scan_rate:
            self.publish_scan(stamp)
            self.last_scan = now

    def publish_scan(self, stamp):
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
            world_angle = self.yaw + angle
            dx = math.cos(world_angle)
            dy = math.sin(world_angle)

            distance = ray_box(
                self.x, self.y, dx, dy, self.map_bounds
            )

            for box in self.obstacles:
                hit = ray_box(self.x, self.y, dx, dy, box)
                if hit is not None and hit > 0.0:
                    distance = min(distance, hit)

            if distance is None or distance > scan.range_max:
                scan.ranges.append(float("inf"))
            else:
                scan.ranges.append(max(scan.range_min, distance))

            angle += scan.angle_increment

        scan.intensities = [0.0] * len(scan.ranges)
        self.scan_pub.publish(scan)


def main(args=None):
    rclpy.init(args=args)
    node = MockNavigationSimulator()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.v = 0.0
        node.w = 0.0
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
