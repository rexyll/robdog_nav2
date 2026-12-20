#!/usr/bin/env python3
"""Test-only publisher for valid, fresh robot footprints."""

import threading
import time

from geometry_msgs.msg import Point32, PolygonStamped, TransformStamped
from tf2_ros import StaticTransformBroadcaster

from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)


class FootprintTestPublisher:
    """Continuously publish a valid six-vertex footprint."""

    def __init__(
        self,
        node,
        topic="/local_costmap/published_footprint",
        period_sec=0.1,
    ):
        self.node = node
        self.period_sec = period_sec
        self.publisher = node.create_publisher(
            PolygonStamped,
            topic,
            QoSProfile(
                history=HistoryPolicy.KEEP_LAST,
                depth=10,
                reliability=ReliabilityPolicy.RELIABLE,
                durability=DurabilityPolicy.TRANSIENT_LOCAL,
            ),
        )

        # Existing authority integration tests now exercise the Arbiter's
        # exact-stamp TF admission check as well as Footprint message checks.
        self.tf_broadcaster = StaticTransformBroadcaster(node)
        transform = TransformStamped()
        transform.header.stamp = node.get_clock().now().to_msg()
        transform.header.frame_id = "odom"
        transform.child_frame_id = "base_link"
        transform.transform.rotation.w = 1.0
        self.tf_broadcaster.sendTransform(transform)
        deadline = time.monotonic() + 2.0
        while (
            self.tf_broadcaster.pub_tf.get_subscription_count() < 1
            and time.monotonic() < deadline
        ):
            time.sleep(0.01)
        if self.tf_broadcaster.pub_tf.get_subscription_count() < 1:
            raise RuntimeError(
                "Arbiter did not discover the test StaticTransformBroadcaster"
            )
        # Re-send after endpoint matching, then allow the static TF callback
        # to populate the Arbiter buffer before starting Footprint messages.
        self.tf_broadcaster.sendTransform(transform)
        time.sleep(0.05)

        self._stop = threading.Event()
        self._thread = None
        self._last_stamp_ns = 0
        self.publish_count = 0
        self.last_publish_monotonic = None
        self.thread_exception = ""

        # A simple, non-self-intersecting regular hexagon.
        self._vertices = (
            (0.30, 0.0),
            (0.15, 0.26),
            (-0.15, 0.26),
            (-0.30, 0.0),
            (-0.15, -0.26),
            (0.15, -0.26),
        )

    def _make_message(self):
        msg = PolygonStamped()
        msg.header.frame_id = "odom"

        stamp_ns = self.node.get_clock().now().nanoseconds
        stamp_ns = max(stamp_ns, self._last_stamp_ns + 1)
        self._last_stamp_ns = stamp_ns

        msg.header.stamp.sec = stamp_ns // 1_000_000_000
        msg.header.stamp.nanosec = stamp_ns % 1_000_000_000

        for x, y in self._vertices:
            point = Point32()
            point.x = float(x)
            point.y = float(y)
            point.z = 0.0
            msg.polygon.points.append(point)

        return msg

    def _run(self):
        try:
            while not self._stop.is_set():
                self.publisher.publish(self._make_message())
                self.publish_count += 1
                self.last_publish_monotonic = time.monotonic()
                self._stop.wait(self.period_sec)
        except Exception as exc:
            self.thread_exception = repr(exc)
            raise

    def start(self):
        if self._thread is not None:
            return

        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="footprint-test-publisher",
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        self._stop.set()

        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def destroy(self):
        self.stop()
        self.node.destroy_publisher(self.publisher)
        self.node.destroy_publisher(self.tf_broadcaster.pub_tf)
