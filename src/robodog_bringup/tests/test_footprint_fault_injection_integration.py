#!/usr/bin/env python3
"""ROS-node fault injection for Footprint and velocity publisher outages."""

import json
import threading
import time

import pytest
import rclpy

from geometry_msgs.msg import Point32, PolygonStamped, PoseStamped, Twist
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient, ActionServer, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import String

from action_gateway import ActionGateway
from command_coordinator import CommandCoordinator
from cmd_vel_arbiter import CmdVelArbiter
from footprint_test_publisher import FootprintTestPublisher
from rclpy_future_diagnostics import install_rclpy_future_exception_traceback

install_rclpy_future_exception_traceback()


INPUT_TIMEOUT_SEC = 0.25
FOOTPRINT_TIMEOUT_SEC = 0.5
FAULT_DETECTION_MARGIN_SEC = 0.35
ZERO_EPSILON = 1.0e-9

TEST_VELOCITY = (
    0.08,
    -0.02,
    0.01,
    0.03,
    -0.04,
    0.10,
)


def wait_future(future, timeout=8.0):
    deadline = time.monotonic() + timeout
    while not future.done() and time.monotonic() < deadline:
        time.sleep(0.01)

    assert future.done(), "ROS Future timed out"
    return future.result()


def shutdown_test_executor(executor, spin_thread):
    """Drain scheduled callbacks before destroying the executor guard."""
    # Jazzy MultiThreadedExecutor destroys its guard condition in the base
    # shutdown before its spin thread and worker pool have fully exited.
    # A queued handler can then call gc.trigger() on that destroyed guard.
    # Stop periodic sources and let the live executor drain all queued tasks
    # before invoking shutdown.
    for node in executor.get_nodes():
        for timer in node.timers:
            timer.cancel()

    deadline = time.monotonic() + 8.0
    quiet_since = None
    while time.monotonic() < deadline:
        with executor._tasks_lock:
            pending = any(
                not task.done() and not task.cancelled()
                for task in executor._pending_tasks
            )
            ready = any(
                not task.done() and not task.cancelled()
                for task in executor._ready_tasks
            )

        if not pending and not ready:
            if quiet_since is None:
                quiet_since = time.monotonic()
            elif time.monotonic() - quiet_since >= 0.2:
                break
        else:
            quiet_since = None

        time.sleep(0.01)
    else:
        raise AssertionError(
            "ROS executor still had pending callback tasks before shutdown"
        )

    shutdown_complete = executor.shutdown(timeout_sec=None)
    spin_thread.join()

    assert shutdown_complete, "ROS executor did not shut down cleanly"
    assert not spin_thread.is_alive(), (
        "ROS executor spin thread remained alive after shutdown"
    )


def wait_until(predicate, timeout=8.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def twist_values(message):
    return (
        message.linear.x,
        message.linear.y,
        message.linear.z,
        message.angular.x,
        message.angular.y,
        message.angular.z,
    )


def is_zero_twist(message):
    return all(abs(value) <= ZERO_EPSILON for value in twist_values(message))


def is_test_velocity(message):
    return (
        message is not None
        and all(
            abs(actual - expected) < 1.0e-6
            for actual, expected in zip(
                twist_values(message),
                TEST_VELOCITY,
            )
        )
    )


def make_footprint_fault(node, fault):
    """Build malformed PolygonStamped messages for ROS fault injection."""
    now_ns = node.get_clock().now().nanoseconds

    msg = PolygonStamped()
    msg.header.frame_id = (
        "base_link" if fault == "wrong_frame" else "odom"
    )

    if fault == "stale_stamp":
        stamp_ns = now_ns - 2_000_000_000
    elif fault == "future_stamp":
        stamp_ns = now_ns + 1_000_000_000
    else:
        stamp_ns = now_ns

    msg.header.stamp.sec = int(stamp_ns // 1_000_000_000)
    msg.header.stamp.nanosec = int(stamp_ns % 1_000_000_000)

    points = [
        (-1.0, -0.2),
        (-0.5, -0.3),
        (0.5, -0.3),
        (1.0, -0.2),
        (1.0, 0.2),
        (0.5, 0.3),
        (-0.5, 0.3),
        (-1.0, 0.2),
    ]

    if fault == "too_few_points":
        points = [
            (0.0, 0.0),
            (1.0, 0.0),
            (1.0, 1.0),
            (0.0, 1.0),
        ]
    elif fault == "self_intersecting":
        points = [
            (-1.0, -1.0),
            (1.0, 1.0),
            (1.0, -1.0),
            (-1.0, 1.0),
            (-0.5, 1.5),
            (-1.5, 0.0),
        ]
    elif fault not in (
        "wrong_frame",
        "stale_stamp",
        "future_stamp",
    ):
        raise ValueError(f"Unknown Footprint fault: {fault}")

    for x, y in points:
        point = Point32()
        point.x = float(x)
        point.y = float(y)
        point.z = 0.0
        msg.polygon.points.append(point)

    return msg


def latest_status(stack):
    messages = stack["arbiter_status_messages"]
    return messages[-1] if messages else ""


def latest_selected(stack):
    messages = stack["selected_commands"]
    return messages[-1] if messages else None


def start_velocity_publisher(stack):
    stop_event = threading.Event()
    command = Twist()
    (
        command.linear.x,
        command.linear.y,
        command.linear.z,
        command.angular.x,
        command.angular.y,
        command.angular.z,
    ) = TEST_VELOCITY

    def publish():
        while not stop_event.is_set():
            stack["command_pub"].publish(command)
            stop_event.wait(0.04)

    thread = threading.Thread(
        target=publish,
        name="fault-injection-cmd-vel-publisher",
        daemon=True,
    )
    thread.start()
    return stop_event, thread


def stop_velocity_publisher(publisher):
    stop_event, thread = publisher
    stop_event.set()
    thread.join(timeout=2.0)
    assert not thread.is_alive(), "Test velocity publisher did not stop"


class HeldNavigationServer(Node):
    """Fake internal NavigateToPose server that remains executing."""

    def __init__(self):
        super().__init__("fake_footprint_fault_navigation_server")
        self.callback_group = ReentrantCallbackGroup()
        self.started = threading.Event()
        self.stop_execution = threading.Event()
        self.finished = threading.Event()

        self.server = ActionServer(
            self,
            NavigateToPose,
            "/nav2_internal/navigate_to_pose",
            execute_callback=self.execute,
            goal_callback=self.accept_goal,
            callback_group=self.callback_group,
        )

    @staticmethod
    def accept_goal(_request):
        return GoalResponse.ACCEPT

    def execute(self, goal_handle):
        self.started.set()
        try:
            while (
                not goal_handle.is_cancel_requested
                and not self.stop_execution.is_set()
            ):
                time.sleep(0.01)

            result = NavigateToPose.Result()
            result.error_code = result.NONE
            result.error_msg = "fault-injection test teardown"
            if goal_handle.is_cancel_requested:
                goal_handle.canceled()
            else:
                goal_handle.abort()
            return result
        finally:
            self.finished.set()


@pytest.fixture
def fault_injection_stack():
    rclpy.init()

    fake = HeldNavigationServer()
    gateway = ActionGateway()
    coordinator = CommandCoordinator()
    arbiter = CmdVelArbiter()
    client_node = Node("footprint_fault_injection_client")

    action_client = ActionClient(
        client_node,
        NavigateToPose,
        "/navigate_to_pose",
    )

    gateway_messages = []
    protocol_messages = []
    arbiter_status_messages = []
    selected_commands = []

    client_node.create_subscription(
        String,
        "/action_gateway/active_operation",
        lambda msg: gateway_messages.append(json.loads(msg.data)),
        10,
    )
    client_node.create_subscription(
        String,
        "/command_coordinator/protocol",
        lambda msg: protocol_messages.append(json.loads(msg.data)),
        10,
    )
    client_node.create_subscription(
        String,
        "/cmd_vel_arbiter/status",
        lambda msg: arbiter_status_messages.append(msg.data),
        10,
    )
    client_node.create_subscription(
        Twist,
        "/cmd_vel_selected",
        lambda msg: selected_commands.append(msg),
        10,
    )

    command_pub = client_node.create_publisher(
        Twist,
        "/cmd_vel_nav",
        10,
    )

    executor = MultiThreadedExecutor(num_threads=8)
    for node in (fake, gateway, coordinator, arbiter, client_node):
        executor.add_node(node)

    spin_thread = threading.Thread(target=executor.spin, daemon=True)
    spin_thread.start()

    footprint_publisher = None
    stack = {
        "fake": fake,
        "gateway": gateway,
        "coordinator": coordinator,
        "arbiter": arbiter,
        "client_node": client_node,
        "action_client": action_client,
        "command_pub": command_pub,
        "gateway_messages": gateway_messages,
        "protocol_messages": protocol_messages,
        "arbiter_status_messages": arbiter_status_messages,
        "selected_commands": selected_commands,
        "executor": executor,
        "spin_thread": spin_thread,
        "footprint_publisher": None,
        "velocity_publisher": None,
        "public_goal_handle": None,
        "public_result_future": None,
    }

    try:
        footprint_publisher = FootprintTestPublisher(client_node)
        stack["footprint_publisher"] = footprint_publisher
        footprint_publisher.start()

        assert action_client.wait_for_server(timeout_sec=8.0), (
            "Gateway public NavigateToPose server unavailable"
        )
        assert wait_until(
            lambda: any(
                item.get("authorized") is False
                and item.get("source") == "none"
                and item.get("phase") == "idle"
                for item in protocol_messages
            ),
            timeout=8.0,
        ), "Coordinator idle bootstrap was not observed"
        assert wait_until(
            lambda: "footprint_ready=true" in latest_status(stack),
            timeout=5.0,
        ), "Arbiter Footprint gate did not become ready"

        yield stack

    finally:
        velocity_publisher = stack.get("velocity_publisher")
        if velocity_publisher is not None:
            stop_velocity_publisher(velocity_publisher)

        if footprint_publisher is not None:
            # Stop publishing now; defer ROS entity destruction until after
            # the executor has stopped and its spin thread has joined.
            footprint_publisher.stop()

        # Let the fake internal ActionServer finish its execute callback,
        # then let Gateway forward the terminal result before destroying nodes.
        teardown_error = None
        fake.stop_execution.set()
        if fake.started.is_set() and not fake.finished.wait(timeout=4.0):
            teardown_error = AssertionError(
                "Fake internal Action execute callback did not finish "
                "before fixture teardown"
            )

        public_goal_handle = stack.get("public_goal_handle")
        if public_goal_handle is not None and public_goal_handle.accepted:
            result_future = stack.get("public_result_future")
            if result_future is None:
                result_future = public_goal_handle.get_result_async()
                stack["public_result_future"] = result_future
            if not wait_until(
                lambda: result_future.done(),
                timeout=8.0,
            ):
                teardown_error = AssertionError(
                    "Gateway did not deliver the public Action result "
                    "before teardown"
                )
            else:
                # Retrieve the result explicitly so an exception on the
                # public result Future cannot remain unobserved at shutdown.
                try:
                    result_future.result()
                except Exception as exc:
                    teardown_error = AssertionError(
                        f"Public Action result Future failed: {exc}"
                    )

                if teardown_error is None and not wait_until(
                    lambda: gateway._active is None,
                    timeout=2.0,
                ):
                    teardown_error = AssertionError(
                        "Gateway execution context remained active "
                        "after public result"
                    )

                if (
                    teardown_error is None
                    and gateway._core.active_operation() is not None
                ):
                    teardown_error = AssertionError(
                        "Gateway core retained an operation after "
                        "public result"
                    )

        shutdown_test_executor(executor, spin_thread)
        try:
            if footprint_publisher is not None:
                footprint_publisher.destroy()
            action_client.destroy()
        finally:
            for node in (
                client_node,
                arbiter,
                coordinator,
                gateway,
                fake,
            ):
                try:
                    node.destroy_node()
                except Exception:
                    pass
            if rclpy.ok():
                rclpy.shutdown()

        if teardown_error is not None:
            raise teardown_error


def test_footprint_and_velocity_publisher_outages_fail_closed(
    fault_injection_stack,
):
    stack = fault_injection_stack
    fake = stack["fake"]

    # 1. Establish a real Gateway -> Coordinator -> Arbiter navigation session.
    goal = NavigateToPose.Goal()
    goal.pose = PoseStamped()
    goal.pose.header.frame_id = "map"
    goal.pose.pose.orientation.w = 1.0

    goal_handle = wait_future(
        stack["action_client"].send_goal_async(goal)
    )
    assert goal_handle.accepted, "Gateway rejected the navigation goal"
    stack["public_goal_handle"] = goal_handle
    assert fake.started.wait(timeout=5.0), "Fake internal action did not start"

    assert wait_until(
        lambda: any(
            item.get("action_type") == "navigate_to_pose"
            and item.get("phase") == "executing"
            and item.get("goal_uuid")
            for item in stack["gateway_messages"]
        ),
        timeout=5.0,
    ), "Gateway did not publish executing navigation state"
    assert wait_until(
        lambda: any(
            item.get("action_type") == "navigate_to_pose"
            and item.get("source") == "nav"
            and item.get("authorized") is True
            and item.get("phase") == "executing"
            for item in stack["protocol_messages"]
        ),
        timeout=5.0,
    ), "Coordinator did not authorize navigation"

    # 2. Confirm all six nonzero Twist components pass through the Arbiter.
    velocity_publisher = start_velocity_publisher(stack)
    stack["velocity_publisher"] = velocity_publisher

    assert wait_until(
        lambda: (
            latest_selected(stack) is not None
            and all(
                abs(actual - expected) < 1.0e-6
                for actual, expected in zip(
                    twist_values(latest_selected(stack)),
                    TEST_VELOCITY,
                )
            )
        ),
        timeout=4.0,
    ), "Arbiter did not output the authorized six-component Twist"

    assert wait_until(
        lambda: (
            "output_enabled=true" in latest_status(stack)
            and "footprint_ready=true" in latest_status(stack)
        ),
        timeout=2.0,
    ), "Arbiter status did not confirm enabled output with a ready Footprint"

    # 3. Stop only the Footprint stream. Keep velocity input alive so that
    #    Footprint loss, rather than input timeout, must close the gate.
    outage_started = time.monotonic()
    stack["footprint_publisher"].stop()

    assert wait_until(
        lambda: (
            "footprint_ready=false" in latest_status(stack)
            and latest_selected(stack) is not None
            and is_zero_twist(latest_selected(stack))
        ),
        timeout=FOOTPRINT_TIMEOUT_SEC + FAULT_DETECTION_MARGIN_SEC,
    ), "Footprint publisher outage did not close the gate and zero output"

    footprint_outage_detection_sec = time.monotonic() - outage_started
    assert footprint_outage_detection_sec <= (
        FOOTPRINT_TIMEOUT_SEC + FAULT_DETECTION_MARGIN_SEC
    ), (
        "Footprint outage detection exceeded timeout plus margin: "
        f"{footprint_outage_detection_sec:.3f}s"
    )
    # The current status contract reports an expired stream as not fresh;
    # the freshness core clears its last-valid timestamp on expiry, so the
    # node cannot distinguish timeout from a stream that has never been fresh.
    assert "footprint_fresh=false" in latest_status(stack)
    assert "footprint_ready=false" in latest_status(stack)

    # 4. Stop velocity input while the gate is closed, then recover Footprint.
    #    The old cached command must not be replayed on readiness recovery.
    stop_velocity_publisher(velocity_publisher)
    stack["velocity_publisher"] = None

    recovery_command_index = len(stack["selected_commands"])
    stack["footprint_publisher"].start()

    assert wait_until(
        lambda: (
            "footprint_ready=true" in latest_status(stack)
            and "footprint_fresh=true" in latest_status(stack)
        ),
        timeout=5.0,
    ), "Footprint publisher recovery did not restore gate readiness"

    # Coordinator publishes monotonic protocol heartbeats. A post-readiness
    # heartbeat may refresh authorization, but it must not recreate the
    # velocity cache that was cleared when the Footprint gate closed.
    assert wait_until(
        lambda: (
            "authorized_after_footprint_ready=true" in latest_status(stack)
        ),
        timeout=2.0,
    ), "No fresh Coordinator protocol snapshot was accepted after recovery"

    assert wait_until(
        lambda: (
            len(stack["selected_commands"]) > recovery_command_index
            and is_zero_twist(latest_selected(stack))
        ),
        timeout=2.0,
    ), "Old velocity command was replayed after Footprint recovery"

    # Remain without a velocity publisher for longer than input timeout.
    time.sleep(INPUT_TIMEOUT_SEC + 0.15)
    assert latest_selected(stack) is not None
    assert is_zero_twist(latest_selected(stack)), (
        "Output became nonzero without a new velocity command"
    )

    # 5. A newly published velocity command may now restore authorized output.
    velocity_publisher = start_velocity_publisher(stack)
    stack["velocity_publisher"] = velocity_publisher

    assert wait_until(
        lambda: (
            latest_selected(stack) is not None
            and abs(
                latest_selected(stack).linear.x - TEST_VELOCITY[0]
            ) < 1.0e-6
            and "output_enabled=true" in latest_status(stack)
        ),
        timeout=3.0,
    ), "Fresh velocity command did not restore output after Footprint recovery"

    # 6. Stop the velocity publisher and verify the 0.25s input timeout.
    velocity_outage_started = time.monotonic()
    stop_velocity_publisher(velocity_publisher)
    stack["velocity_publisher"] = None

    assert wait_until(
        lambda: (
            "input_fresh=false" in latest_status(stack)
            and latest_selected(stack) is not None
            and is_zero_twist(latest_selected(stack))
        ),
        timeout=INPUT_TIMEOUT_SEC + FAULT_DETECTION_MARGIN_SEC,
    ), "Velocity publisher outage did not expire input and zero output"

    velocity_outage_detection_sec = time.monotonic() - velocity_outage_started
    assert velocity_outage_detection_sec <= (
        INPUT_TIMEOUT_SEC + FAULT_DETECTION_MARGIN_SEC
    ), (
        "Velocity outage detection exceeded timeout plus margin: "
        f"{velocity_outage_detection_sec:.3f}s"
    )

    # Explicitly verify every linear and angular component is zero.
    final_output = latest_selected(stack)
    assert final_output is not None
    assert twist_values(final_output) == (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


def test_invalid_footprint_messages_fail_closed(fault_injection_stack):
    """Verify invalid ROS Footprints revoke motion and require recovery."""
    stack = fault_injection_stack
    fake = stack["fake"]

    goal = NavigateToPose.Goal()
    goal.pose = PoseStamped()
    goal.pose.header.frame_id = "map"
    goal.pose.pose.orientation.w = 1.0

    goal_handle = wait_future(
        stack["action_client"].send_goal_async(goal)
    )
    assert goal_handle.accepted, "Gateway rejected navigation goal"
    stack["public_goal_handle"] = goal_handle
    assert fake.started.wait(timeout=5.0)

    assert wait_until(
        lambda: any(
            item.get("source") == "nav"
            and item.get("authorized") is True
            and item.get("phase") == "executing"
            for item in stack["protocol_messages"]
        ),
        timeout=5.0,
    ), "Coordinator did not authorize navigation"

    def wait_for_authorized_motion():
        return wait_until(
            lambda: (
                is_test_velocity(latest_selected(stack))
                and "output_enabled=true" in latest_status(stack)
                and "footprint_ready=true" in latest_status(stack)
            ),
            timeout=4.0,
        )

    velocity_publisher = start_velocity_publisher(stack)
    stack["velocity_publisher"] = velocity_publisher

    assert wait_for_authorized_motion(), (
        "Could not establish authorized nonzero output"
    )

    fault_cases = (
        ("wrong_frame", "unexpected_frame_id"),
        ("stale_stamp", "stale_stamp"),
        ("future_stamp", "future_stamp"),
        ("too_few_points", "too_few_points"),
        ("self_intersecting", "self_intersecting_polygon"),
    )

    for fault, expected_reason in fault_cases:
        assert wait_for_authorized_motion(), (
            f"{fault}: no authorized motion before injection"
        )

        footprint_publisher = stack["footprint_publisher"]
        footprint_publisher.stop()

        invalid_msg = make_footprint_fault(
            stack["client_node"],
            fault,
        )
        footprint_publisher.publisher.publish(invalid_msg)

        assert wait_until(
            lambda: (
                "footprint_valid=false" in latest_status(stack)
                and "footprint_ready=false" in latest_status(stack)
                and (
                    "footprint_rejection_reason="
                    f"{expected_reason}" in latest_status(stack)
                )
                and latest_selected(stack) is not None
                and is_zero_twist(latest_selected(stack))
            ),
            timeout=3.0,
        ), (
            f"{fault}: Arbiter did not reject the message and "
            f"zero output; status={latest_status(stack)!r}"
        )

        stop_velocity_publisher(velocity_publisher)
        stack["velocity_publisher"] = None

        # Restore a stream of valid Footprints.
        footprint_publisher.start()

        assert wait_until(
            lambda: (
                "footprint_ready=true" in latest_status(stack)
                and "footprint_fresh=true" in latest_status(stack)
            ),
            timeout=5.0,
        ), f"{fault}: Footprint stream did not recover"

        assert wait_until(
            lambda: (
                "authorized_after_footprint_ready=true"
                in latest_status(stack)
            ),
            timeout=3.0,
        ), f"{fault}: Coordinator did not reauthorize"

        # Do not allow the previous velocity command to be replayed.
        time.sleep(INPUT_TIMEOUT_SEC + 0.15)
        assert latest_selected(stack) is not None
        assert is_zero_twist(latest_selected(stack)), (
            f"{fault}: old command replayed after recovery"
        )

        velocity_publisher = start_velocity_publisher(stack)
        stack["velocity_publisher"] = velocity_publisher

        assert wait_for_authorized_motion(), (
            f"{fault}: fresh velocity did not restore output"
        )

    stop_velocity_publisher(velocity_publisher)
    stack["velocity_publisher"] = None
