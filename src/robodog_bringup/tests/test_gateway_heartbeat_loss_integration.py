import json
import threading
import time

import rclpy

from geometry_msgs.msg import Twist
from rclpy.node import Node
from rclpy.parameter import Parameter
from std_msgs.msg import String

from command_coordinator import CommandCoordinator
from cmd_vel_arbiter import CmdVelArbiter
from footprint_test_publisher import FootprintTestPublisher
from safe_multi_threaded_executor import SafeMultiThreadedExecutor


GOAL_UUID = "heartbeat-loss-integration-goal"


def wait_until(predicate, timeout=8.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


def make_gateway_snapshot():
    return json.dumps(
        {
            "action_type": "navigate_to_pose",
            "goal_uuid": GOAL_UUID,
            "phase": "executing",
            "cancel_requested": False,
            "docking_feedback": None,
        },
        separators=(",", ":"),
    )


def parse_status(payload):
    return dict(
        field.split("=", 1)
        for field in payload.split(";")
        if "=" in field
    )


def start_periodic_publish(publisher, message, stop_event, period_sec=0.05):
    def run():
        while not stop_event.is_set():
            publisher.publish(message)
            stop_event.wait(period_sec)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


def stop_thread(stop_event, thread):
    stop_event.set()
    if thread is not None:
        thread.join(timeout=2.0)
        assert not thread.is_alive(), "Test publisher thread did not stop"


def test_gateway_heartbeat_loss_revokes_and_requires_fresh_velocity():
    rclpy.init()

    coordinator = CommandCoordinator()
    arbiter = CmdVelArbiter(
        parameter_overrides=[
            Parameter("input_timeout_sec", value=1.0),
        ]
    )
    client_node = Node("gateway_heartbeat_loss_integration_client")

    gateway_pub = client_node.create_publisher(
        String,
        "/action_gateway/active_operation",
        10,
    )
    nav_pub = client_node.create_publisher(
        Twist,
        "/cmd_vel_nav",
        10,
    )

    protocol_messages = []
    arbiter_status_messages = []
    selected_commands = []

    client_node.create_subscription(
        String,
        "/command_coordinator/protocol",
        lambda msg: protocol_messages.append(json.loads(msg.data)),
        10,
    )
    client_node.create_subscription(
        String,
        "/cmd_vel_arbiter/status",
        lambda msg: arbiter_status_messages.append(
            parse_status(msg.data)
        ),
        10,
    )
    client_node.create_subscription(
        Twist,
        "/cmd_vel_selected",
        lambda msg: selected_commands.append(msg),
        10,
    )

    executor = SafeMultiThreadedExecutor(num_threads=6)
    for node in (coordinator, arbiter, client_node):
        executor.add_node(node)

    spin_thread = threading.Thread(target=executor.spin, daemon=True)
    spin_thread.start()

    footprint_publisher = None
    heartbeat_stop = threading.Event()
    velocity_stop = threading.Event()
    heartbeat_thread = None
    velocity_thread = None

    command = Twist()
    command.linear.x = 0.11
    snapshot_message = String()
    snapshot_message.data = make_gateway_snapshot()

    try:
        footprint_publisher = FootprintTestPublisher(client_node)
        footprint_publisher.start()

        assert wait_until(
            lambda: any(
                item.get("footprint_ready") == "true"
                for item in arbiter_status_messages
            ),
            timeout=5.0,
        ), "Arbiter Footprint gate did not become ready"

        # A fresh Gateway heartbeat establishes a real ROS adapter path:
        # Gateway status topic -> Coordinator -> versioned protocol -> Arbiter.
        heartbeat_thread = start_periodic_publish(
            gateway_pub,
            snapshot_message,
            heartbeat_stop,
        )

        assert wait_until(
            lambda: any(
                item.get("action_type") == "navigate_to_pose"
                and item.get("goal_uuid") == GOAL_UUID
                and item.get("source") == "nav"
                and item.get("authorized") is True
                for item in protocol_messages
            ),
            timeout=5.0,
        ), "Coordinator did not authorize the fresh Gateway snapshot"

        velocity_thread = start_periodic_publish(
            nav_pub,
            command,
            velocity_stop,
            period_sec=0.04,
        )

        assert wait_until(
            lambda: any(
                item.get("active_source") == "nav"
                and item.get("input_fresh") == "true"
                and item.get("lease_fresh") == "true"
                and item.get("output_enabled") == "true"
                for item in arbiter_status_messages
            ),
            timeout=4.0,
        ), "Arbiter did not enable authorized navigation output"

        assert wait_until(
            lambda: (
                len(selected_commands) > 0
                and abs(selected_commands[-1].linear.x - 0.11) < 1e-6
            ),
            timeout=3.0,
        ), "Arbiter did not forward the fresh navigation command"

        # Keep publishing a fresh velocity while the Gateway heartbeat
        # expires. The Arbiter input timeout is deliberately longer than the
        # Coordinator timeout, so the last command would still be fresh during
        # immediate recovery unless the operation transition clears its cache.
        protocol_start = len(protocol_messages)
        status_start = len(arbiter_status_messages)
        command_start = len(selected_commands)

        stop_thread(heartbeat_stop, heartbeat_thread)
        heartbeat_thread = None

        assert wait_until(
            lambda: any(
                item.get("source") == "none"
                and item.get("authorized") is False
                and item.get("action_type") == "none"
                and item.get("phase") == "idle"
                for item in protocol_messages[protocol_start:]
            ),
            timeout=3.0,
        ), "Coordinator did not revoke authority after Gateway timeout"

        assert wait_until(
            lambda: any(
                item.get("active_source") == "none"
                and item.get("output_enabled") == "false"
                for item in arbiter_status_messages[status_start:]
            ),
            timeout=3.0,
        ), "Arbiter did not close output after Coordinator revocation"

        assert wait_until(
            lambda: (
                len(selected_commands) > command_start
                and abs(selected_commands[-1].linear.x) < 1e-9
                and abs(selected_commands[-1].angular.z) < 1e-9
            ),
            timeout=2.0,
        ), "Arbiter did not publish zero after Gateway timeout"

        # Stop velocity only after the revoke has been observed. Because the
        # Arbiter input timeout is 1.0s, the cached command remains fresh
        # temporarily; recovery must clear it based on operation identity.
        stop_thread(velocity_stop, velocity_thread)
        velocity_thread = None

        # Resume the same executing snapshot. Authority may be re-established,
        # but the old Twist cache must remain empty until a new command arrives.
        recovery_protocol_start = len(protocol_messages)
        recovery_status_start = len(arbiter_status_messages)
        recovery_command_start = len(selected_commands)

        heartbeat_stop.clear()
        heartbeat_thread = start_periodic_publish(
            gateway_pub,
            snapshot_message,
            heartbeat_stop,
        )

        assert wait_until(
            lambda: any(
                item.get("action_type") == "navigate_to_pose"
                and item.get("goal_uuid") == GOAL_UUID
                and item.get("source") == "nav"
                and item.get("authorized") is True
                for item in protocol_messages[recovery_protocol_start:]
            ),
            timeout=4.0,
        ), "Coordinator did not recover after fresh Gateway heartbeats"

        assert wait_until(
            lambda: any(
                item.get("active_source") == "nav"
                and item.get("lease_fresh") == "true"
                and item.get("input_fresh") == "false"
                and item.get("output_enabled") == "false"
                for item in arbiter_status_messages[recovery_status_start:]
            ),
            timeout=4.0,
        ), "Arbiter did not require a fresh velocity command after reauthorization"

        time.sleep(0.15)
        recovered_commands = selected_commands[recovery_command_start:]
        assert len(recovered_commands) >= 3, (
            "Arbiter did not publish enough recovery samples to verify zero"
        )
        assert all(
            abs(item.linear.x) < 1e-9
            and abs(item.linear.y) < 1e-9
            and abs(item.angular.z) < 1e-9
            for item in recovered_commands
        ), "A stale navigation command was reused after heartbeat recovery"

        velocity_stop.clear()
        velocity_thread = start_periodic_publish(
            nav_pub,
            command,
            velocity_stop,
            period_sec=0.04,
        )

        assert wait_until(
            lambda: any(
                item.get("active_source") == "nav"
                and item.get("input_fresh") == "true"
                and item.get("lease_fresh") == "true"
                and item.get("output_enabled") == "true"
                for item in arbiter_status_messages[recovery_status_start:]
            ),
            timeout=3.0,
        ), "Arbiter did not reopen after a fresh post-recovery command"

        assert wait_until(
            lambda: (
                len(selected_commands) > recovery_command_start
                and abs(selected_commands[-1].linear.x - 0.11) < 1e-6
            ),
            timeout=3.0,
        ), "Arbiter did not forward the fresh post-recovery command"

    finally:
        stop_thread(velocity_stop, velocity_thread)
        stop_thread(heartbeat_stop, heartbeat_thread)

        if footprint_publisher is not None:
            footprint_publisher.stop()

        executor.shutdown(timeout_sec=None)
        spin_thread.join(timeout=5.0)
        assert not spin_thread.is_alive(), (
            "ROS executor spin thread remained alive after shutdown"
        )

        if footprint_publisher is not None:
            footprint_publisher.destroy()

        gateway_pub.destroy()
        nav_pub.destroy()

        for node in (client_node, arbiter, coordinator):
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()
    