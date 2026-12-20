import json
import threading
import time

import pytest
import rclpy

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import Twist
from nav2_msgs.action import DockRobot
from rclpy.action import ActionClient, ActionServer, CancelResponse, GoalResponse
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
        time.sleep(0.02)
    return False


class HeldDockingServer(Node):
    """Fake internal DockRobot server with controllable feedback and cancel."""

    def __init__(self):
        super().__init__("fake_docking_authority_server")

        self.callback_group = ReentrantCallbackGroup()
        self.started = threading.Event()
        self.cancel_received = threading.Event()
        self.release_cancel = threading.Event()
        self.stop_execution = threading.Event()
        self.finished = threading.Event()

        self._goal_lock = threading.Lock()
        self._goal_handle = None

        self.server = ActionServer(
            self,
            DockRobot,
            "/docking_server_internal/dock_robot",
            execute_callback=self.execute,
            goal_callback=self.accept_goal,
            cancel_callback=self.cancel,
            callback_group=self.callback_group,
        )

    @staticmethod
    def accept_goal(_request):
        return GoalResponse.ACCEPT

    def cancel(self, _goal_handle):
        self.cancel_received.set()
        return CancelResponse.ACCEPT

    def execute(self, goal_handle):
        with self._goal_lock:
            self._goal_handle = goal_handle

        self.started.set()
        try:
            while (
                not goal_handle.is_cancel_requested
                and not self.stop_execution.is_set()
            ):
                time.sleep(0.01)

            if goal_handle.is_cancel_requested:
                # Keep the internal action alive until the test observes revocation.
                self.release_cancel.wait(timeout=8.0)

            result = DockRobot.Result()
            result.success = False
            result.error_msg = "integration test stopped"

            if goal_handle.is_cancel_requested:
                goal_handle.canceled()
            else:
                goal_handle.abort()

            return result
        finally:
            self.finished.set()

    def publish_feedback(self, state, num_retries=0):
        with self._goal_lock:
            goal_handle = self._goal_handle

        assert goal_handle is not None, "No active DockRobot goal"

        feedback = DockRobot.Feedback()
        feedback.state = state
        feedback.num_retries = num_retries
        goal_handle.publish_feedback(feedback)


@pytest.fixture
def docking_authority_stack():
    rclpy.init()

    fake = HeldDockingServer()
    gateway = ActionGateway()
    coordinator = CommandCoordinator()
    arbiter = CmdVelArbiter()
    client_node = Node("docking_authority_integration_client")

    action_client = ActionClient(
        client_node,
        DockRobot,
        "/dock_robot",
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

    nav_pub = client_node.create_publisher(
        Twist,
        "/cmd_vel_nav",
        10,
    )

    docking_pub = client_node.create_publisher(
        Twist,
        "/cmd_vel_docking",
        10,
    )

    stack = {
        "fake": fake,
        "gateway": gateway,
        "coordinator": coordinator,
        "arbiter": arbiter,
        "client_node": client_node,
        "action_client": action_client,
        "nav_pub": nav_pub,
        "docking_pub": docking_pub,
        "gateway_messages": gateway_messages,
        "protocol_messages": protocol_messages,
        "arbiter_status_messages": arbiter_status_messages,
        "selected_commands": selected_commands,
        "publisher_stop": threading.Event(),
        "publisher_thread": None,
        "executor": None,
        "public_goal_handle": None,
        "public_result_future": None,
    }

    executor = MultiThreadedExecutor(num_threads=8)
    stack["executor"] = executor

    for node in (
        fake,
        gateway,
        coordinator,
        arbiter,
        client_node,
    ):
        executor.add_node(node)

    spin_thread = threading.Thread(
        target=executor.spin,
        daemon=True,
    )
    spin_thread.start()

    try:
        footprint_publisher = FootprintTestPublisher(client_node)
        stack["footprint_publisher"] = footprint_publisher
        footprint_publisher.start()

        assert action_client.wait_for_server(timeout_sec=8.0), (
            "Gateway public DockRobot server unavailable"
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
            lambda: any(
                "footprint_ready=true" in item
                for item in arbiter_status_messages
            ),
            timeout=5.0,
        ), "Arbiter Footprint gate did not become ready"

        yield stack

    finally:
        footprint_publisher = stack.get("footprint_publisher")
        if footprint_publisher is not None:
            # Stop publishing now; defer ROS entity destruction until after
            # the executor has stopped and its spin thread has joined.
            footprint_publisher.stop()

        stack["publisher_stop"].set()
        publisher_thread = stack.get("publisher_thread")
        if publisher_thread is not None:
            publisher_thread.join(timeout=2.0)

        fake.stop_execution.set()
        fake.release_cancel.set()

        teardown_error = None
        if fake.started.is_set() and not fake.finished.wait(timeout=8.0):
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
                    "before fixture teardown"
                )
            else:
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
                        "after public Action result"
                    )

                if (
                    teardown_error is None
                    and gateway._core.active_operation() is not None
                ):
                    teardown_error = AssertionError(
                        "Gateway core retained an operation after "
                        "public Action result"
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


def test_gateway_coordinator_arbiter_docking_authority(
    docking_authority_stack,
):
    stack = docking_authority_stack
    fake = stack["fake"]

    # 1. Send a public DockRobot goal through the real Gateway.
    goal = DockRobot.Goal()

    goal_handle = wait_future(
        stack["action_client"].send_goal_async(goal)
    )

    assert goal_handle.accepted, "Gateway rejected the DockRobot goal"
    stack["public_goal_handle"] = goal_handle
    assert fake.started.wait(timeout=5.0), (
        "Gateway did not forward DockRobot to the internal server"
    )

    assert wait_until(
        lambda: any(
            item.get("action_type") == "dock_robot"
            and item.get("phase") == "executing"
            and item.get("goal_uuid")
            for item in stack["gateway_messages"]
        ),
        timeout=5.0,
    ), "Gateway did not publish executing DockRobot state"

    # 2. Publish distinct commands on both input topics continuously.
    nav_command = Twist()
    nav_command.linear.x = 0.08

    docking_command = Twist()
    docking_command.linear.x = 0.16

    publisher_stop = stack["publisher_stop"]

    def publish_test_velocities():
        while not publisher_stop.is_set():
            stack["nav_pub"].publish(nav_command)
            stack["docking_pub"].publish(docking_command)
            time.sleep(0.04)

    publisher_thread = threading.Thread(
        target=publish_test_velocities,
        daemon=True,
    )
    stack["publisher_thread"] = publisher_thread
    publisher_thread.start()

    def latest_selected_x():
        commands = stack["selected_commands"]
        return commands[-1].linear.x if commands else None

    def wait_for_source(source, start_index=0):
        def matches(item):
            if source == "none":
                # Coordinator emits its canonical idle protocol when revoked.
                return (
                    item.get("source") == "none"
                    and item.get("authorized") is False
                )
            return (
                item.get("action_type") == "dock_robot"
                and item.get("source") == source
                and item.get("authorized") is True
            )

        return wait_until(
            lambda: any(
                matches(item)
                for item in stack["protocol_messages"][start_index:]
            ),
            timeout=5.0,
        )

    def wait_for_arbiter(source, enabled, start_index=0):
        expected_source = f"active_source={source}"
        expected_enabled = f"output_enabled={'true' if enabled else 'false'}"

        return wait_until(
            lambda: any(
                expected_source in item and expected_enabled in item
                for item in stack["arbiter_status_messages"][start_index:]
            ),
            timeout=5.0,
        )

    def wait_for_selected_x(value, start_index=0):
        return wait_until(
            lambda: any(
                abs(item.linear.x - value) < 1e-6
                for item in stack["selected_commands"][start_index:]
            ),
            timeout=4.0,
        )

    def wait_for_zero(protocol_start, status_start, command_start):
        return (
            wait_for_source("none", protocol_start)
            and wait_for_arbiter("none", False, status_start)
            and wait_for_selected_x(0.0, command_start)
        )

    # 3. No feedback must not authorize either source.
    assert wait_for_source("none"), (
        "DockRobot without feedback unexpectedly authorized motion"
    )

    # 4. NAV_TO_STAGING_POSE selects only the Nav velocity input.
    protocol_start = len(stack["protocol_messages"])
    status_start = len(stack["arbiter_status_messages"])
    command_start = len(stack["selected_commands"])

    fake.publish_feedback(
        DockRobot.Feedback.NAV_TO_STAGING_POSE,
        0,
    )

    assert wait_for_source("nav", protocol_start), (
        "Coordinator did not select nav during NAV_TO_STAGING_POSE"
    )
    assert wait_for_arbiter("nav", True, status_start), (
        "Arbiter did not enable nav authority"
    )
    assert wait_for_selected_x(0.08, command_start), (
        "Arbiter did not select the nav velocity command"
    )

    # 5. First INITIAL_PERCEPTION is stationary and must revoke motion.
    protocol_start = len(stack["protocol_messages"])
    status_start = len(stack["arbiter_status_messages"])
    command_start = len(stack["selected_commands"])

    fake.publish_feedback(
        DockRobot.Feedback.INITIAL_PERCEPTION,
        0,
    )

    assert wait_for_source("none", protocol_start), (
        "First INITIAL_PERCEPTION unexpectedly authorized motion"
    )
    assert wait_for_zero(protocol_start, status_start, command_start), (
        "Arbiter did not output zero during first INITIAL_PERCEPTION"
    )

    # 6. CONTROLLING selects only the Docking velocity input.
    protocol_start = len(stack["protocol_messages"])
    status_start = len(stack["arbiter_status_messages"])
    command_start = len(stack["selected_commands"])

    fake.publish_feedback(
        DockRobot.Feedback.CONTROLLING,
        0,
    )

    assert wait_for_source("docking", protocol_start), (
        "Coordinator did not select docking during CONTROLLING"
    )
    assert wait_for_arbiter("docking", True, status_start), (
        "Arbiter did not enable docking authority; "
        f"latest_status={stack['arbiter_status_messages'][-1] if stack['arbiter_status_messages'] else '<none>'!r}; "
        "footprint_publish_count="
        f"{stack['footprint_publisher'].publish_count}; "
        "footprint_last_publish_monotonic="
        f"{stack['footprint_publisher'].last_publish_monotonic!r}; "
        "footprint_thread_exception="
        f"{stack['footprint_publisher'].thread_exception!r}"
    )
    assert wait_for_selected_x(0.16, command_start), (
        "Arbiter did not select the docking velocity command"
    )

    # 7. Cancel publicly, but keep the internal action alive.
    protocol_start = len(stack["protocol_messages"])
    status_start = len(stack["arbiter_status_messages"])
    command_start = len(stack["selected_commands"])

    cancel_response = wait_future(
        goal_handle.cancel_goal_async()
    )

    assert cancel_response.goals_canceling, (
        "Gateway did not accept the public DockRobot cancellation"
    )

    assert fake.cancel_received.wait(timeout=5.0), (
        "Gateway did not forward cancellation to the internal DockRobot"
    )
    assert not fake.release_cancel.is_set()

    # 8. Authority must be revoked before internal action completion.
    assert wait_for_zero(protocol_start, status_start, command_start), (
        "Coordinator/Arbiter did not revoke authority and output zero "
        "before internal action completion"
    )

    # Stop publishing after observing zero output.
    publisher_stop.set()
    publisher_thread.join(timeout=2.0)
    assert not publisher_thread.is_alive(), (
        "Test velocity publisher did not stop"
    )

    # 9. Only now release the internal action and check public result.
    fake.release_cancel.set()

    result_future = goal_handle.get_result_async()
    stack["public_result_future"] = result_future
    wrapped = wait_future(result_future, timeout=8.0)

    assert wrapped.status == GoalStatus.STATUS_CANCELED, (
        f"Expected CANCELED, got status={wrapped.status}"
    )
