#!/usr/bin/env python3
"""Verify Point-LIO patch-0009 fail-closed behavior on an isolated ROS domain.

Start this monitor before ros2 bag play. It waits for the Point-LIO node,
its six output publisher endpoints, its two input subscriptions, and bag
publishers. It then observes a fixed window and requires real input traffic
while every gated output remains silent.
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, HistoryPolicy
from livox_ros_driver2.msg import CustomMsg
from nav_msgs.msg import Odometry, Path
from sensor_msgs.msg import Imu, PointCloud2
from tf2_msgs.msg import TFMessage


INPUTS = {
    "/livox/lidar": ("livox_ros_driver2/msg/CustomMsg", CustomMsg),
    "/livox/imu": ("sensor_msgs/msg/Imu", Imu),
}
OUTPUTS = {
    "/Laser_map": ("sensor_msgs/msg/PointCloud2", PointCloud2),
    "/cloud_registered": ("sensor_msgs/msg/PointCloud2", PointCloud2),
    "/cloud_registered_body": ("sensor_msgs/msg/PointCloud2", PointCloud2),
    "/aft_mapped_to_init": ("nav_msgs/msg/Odometry", Odometry),
    "/tf": ("tf2_msgs/msg/TFMessage", TFMessage),
    "/path": ("nav_msgs/msg/Path", Path),
}


class FailClosedGraphMonitor(Node):
    def __init__(self) -> None:
        super().__init__("pointlio_fail_closed_graph_monitor")
        self.counts: Counter[str] = Counter()
        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )
        self.subscriptions = []
        for topic, (_, msg_type) in {**INPUTS, **OUTPUTS}.items():
            self.subscriptions.append(
                self.create_subscription(
                    msg_type, topic,
                    lambda _msg, name=topic: self.counts.update([name]),
                    qos,
                )
            )

    def graph_snapshot(self):
        node_pairs = set(zip(
            self.get_node_names(),
            self.get_node_names_and_namespaces()[1],
        ))
        # Use the full node-name/namespace tuples from the graph API.
        node_pairs = set(self.get_node_names_and_namespaces())
        pointlio_present = ("pointlio_mapping", "/") in node_pairs

        input_subs = {}
        input_pubs = {}
        for topic, (type_name, _) in INPUTS.items():
            subs = self.get_subscriptions_info_by_topic(topic)
            pubs = self.get_publishers_info_by_topic(topic)
            input_subs[topic] = any(
                ep.node_name == "pointlio_mapping" and ep.node_namespace == "/"
                and ep.topic_type == type_name for ep in subs
            )
            input_pubs[topic] = any(ep.topic_type == type_name for ep in pubs)

        output_pubs = {}
        output_owners = {}
        for topic, (type_name, _) in OUTPUTS.items():
            pubs = self.get_publishers_info_by_topic(topic)
            matching = [ep for ep in pubs if ep.topic_type == type_name]
            output_pubs[topic] = any(
                ep.node_name == "pointlio_mapping" and ep.node_namespace == "/"
                for ep in matching
            )
            output_owners[topic] = [
                f"{ep.node_namespace}{ep.node_name}" for ep in matching
            ]
        return pointlio_present, input_subs, input_pubs, output_pubs, output_owners


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--startup-timeout-sec", type=float, default=180.0)
    parser.add_argument("--observation-sec", type=float, default=105.0)
    parser.add_argument("--min-lidar-messages", type=int, default=10)
    parser.add_argument("--min-imu-messages", type=int, default=40)
    parser.add_argument("--poll-period-sec", type=float, default=0.1)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.startup_timeout_sec <= 0 or args.observation_sec <= 0:
        print("FAIL: timeouts must be positive", flush=True)
        return 2
    if args.min_lidar_messages < 1 or args.min_imu_messages < 1:
        print("FAIL: minimum input counts must be positive", flush=True)
        return 2

    rclpy.init()
    node = FailClosedGraphMonitor()
    try:
        print("Waiting for Point-LIO graph and rosbag input publishers...", flush=True)
        startup_deadline = time.monotonic() + args.startup_timeout_sec
        ready = None
        while time.monotonic() < startup_deadline:
            rclpy.spin_once(node, timeout_sec=args.poll_period_sec)
            snapshot = node.graph_snapshot()
            pointlio, input_subs, input_pubs, output_pubs, owners = snapshot
            if (
                pointlio
                and all(input_subs.values())
                and all(input_pubs.values())
                and all(output_pubs.values())
            ):
                ready = snapshot
                break

        if ready is None:
            print("FAIL: graph readiness timeout", flush=True)
            print(f"pointlio_present={pointlio}", flush=True)
            print(f"input_subscriptions={input_subs}", flush=True)
            print(f"input_publishers={input_pubs}", flush=True)
            print(f"output_publishers={output_pubs}", flush=True)
            print(f"output_owners={owners}", flush=True)
            return 1

        # Reject unexpected publishers on gated outputs: this test requires an
        # isolated domain where Point-LIO is the sole owner of each endpoint.
        unexpected = {
            topic: names for topic, names in owners.items()
            if names != ["/pointlio_mapping"]
        }
        print(f"GRAPH_READY pointlio=/pointlio_mapping", flush=True)
        print(f"INPUT_SUBSCRIPTIONS={input_subs}", flush=True)
        print(f"INPUT_PUBLISHERS={input_pubs}", flush=True)
        print(f"OUTPUT_PUBLISHERS={output_pubs}", flush=True)
        print(f"OUTPUT_OWNERS={owners}", flush=True)
        if unexpected:
            print(f"FAIL: unexpected output publisher owners: {unexpected}", flush=True)
            return 1

        start = time.monotonic()
        deadline = start + args.observation_sec
        while time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=min(args.poll_period_sec, deadline - time.monotonic()))

        input_counts = {topic: node.counts[topic] for topic in INPUTS}
        output_counts = {topic: node.counts[topic] for topic in OUTPUTS}
        print(f"OBSERVATION_SEC={time.monotonic() - start:.3f}", flush=True)
        print(f"INPUT_MESSAGE_COUNTS={input_counts}", flush=True)
        print(f"OUTPUT_MESSAGE_COUNTS={output_counts}", flush=True)

        failures = []
        if input_counts["/livox/lidar"] < args.min_lidar_messages:
            failures.append(
                f"/livox/lidar observed {input_counts['/livox/lidar']} "
                f"< required {args.min_lidar_messages}"
            )
        if input_counts["/livox/imu"] < args.min_imu_messages:
            failures.append(
                f"/livox/imu observed {input_counts['/livox/imu']} "
                f"< required {args.min_imu_messages}"
            )
        nonzero = {topic: count for topic, count in output_counts.items() if count != 0}
        if nonzero:
            failures.append(f"gated outputs emitted messages: {nonzero}")

        if failures:
            for failure in failures:
                print(f"FAIL: {failure}", flush=True)
            return 1
        print(
            "PASS: Point-LIO graph endpoints exist; both inputs were observed; "
            "all six gated output topics remained silent.",
            flush=True,
        )
        return 0
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    sys.exit(main())
