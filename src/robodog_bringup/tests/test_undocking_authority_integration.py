import json
import threading
import time

import pytest
import rclpy

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import Twist
from nav2_msgs.action import UndockRobot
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


class HeldUndockingServer(Node):
    """Fake internal UndockRobot server with controllable cancellation."""

    def __init__(self):
        super().__init__("fake_undocking_authority_server")

        self.callback_group = ReentrantCallbackGroup()
        self.started = threading.Event()
        self.cancel_received = threading.Event()
        self.release_cancel = threading.Event()
        self.stop_execution = threading.Event()
        self.finished = threading.Event()

        self.server = ActionServer(
            self,
            UndockRobot,
            "/docking_server_internal/undock_robot",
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
        self.started.set()
        try:
            while (
                not goal_handle.is_cancel_requested
                and not self.stop_execution.is_set()
            ):
                time.sleep(0.01)

            if goal_handle.is_cancel_requested:
                # Keep the internal action alive until authority revocation
                # has been observed by the integration test.
                self.release_cancel.wait(timeout=8.0)

            result = UndockRobot.Result()
            result.success = False
            result.error_code = UndockRobot.Result.UNKNOWN
            result.error_msg = "integration test stopped"

            if goal_handle.is_cancel_requested:
                goal_handle.canceled()
            else:
                goal_handle.abort()

            return result
        finally:
            self.finished.set()


@pytest.fixture
def undocking_authority_stack():
    rclpy.init()

    fake = HeldUndockingServer()
    gateway = ActionGateway()
    coordinator = CommandCoordinator()
    arbiter = CmdVelArbiter()
    client_node = Node("undocking_authority_integration_client")

    action_client = ActionClient(
        client_node,
        UndockRobot,
        "/undock_robot",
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
            "Gateway public UndockRobot server unavailable"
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


def test_gateway_coordinator_arbiter_undocking_authority(
    undocking_authority_stack,
):
    stack = undocking_authority_stack
    fake = stack["fake"]

    # 1. Send a public UndockRobot goal through the real Gateway.
    goal = UndockRobot.Goal()
    goal.dock_type = ""
    goal.max_undocking_time = 30.0

    goal_handle = wait_future(
        stack["action_client"].send_goal_async(goal)
    )

    assert goal_handle.accepted, "Gateway rejected the UndockRobot goal"
    stack["public_goal_handle"] = goal_handle
    assert fake.started.wait(timeout=5.0), (
        "Gateway did not forward UndockRobot to the internal server"
    )

    assert wait_until(
        lambda: any(
            item.get("action_type") == "undock_robot"
            and item.get("phase") == "executing"
            and item.get("goal_uuid")
            for item in stack["gateway_messages"]
        ),
        timeout=5.0,
    ), "Gateway did not publish executing UndockRobot state"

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

    def wait_for_docking_authority(start_index=0):
        return wait_until(
            lambda: any(
                item.get("action_type") == "undock_robot"
                and item.get("source") == "docking"
                and item.get("authorized") is True
                for item in stack["protocol_messages"][start_index:]
            ),
            timeout=5.0,
        )

    def wait_for_revocation(protocol_start, status_start, command_start):
        protocol_revoked = wait_until(
            lambda: any(
                item.get("source") == "none"
                and item.get("authorized") is False
                for item in stack["protocol_messages"][protocol_start:]
            ),
            timeout=5.0,
        )

        arbiter_revoked = wait_until(
            lambda: any(
                "active_source=none" in item
                and "output_enabled=false" in item
                for item in stack["arbiter_status_messages"][status_start:]
            ),
            timeout=5.0,
        )

        zero_output = wait_until(
            lambda: any(
                abs(item.linear.x) < 1e-6
                and abs(item.linear.y) < 1e-6
                and abs(item.angular.z) < 1e-6
                for item in stack["selected_commands"][command_start:]
            ),
            timeout=5.0,
        )

        return protocol_revoked and arbiter_revoked and zero_output

    # 3. UndockRobot has no feedback. EXECUTING itself authorizes docking.
    assert wait_for_docking_authority(), (
        "Coordinator did not grant docking authority during UndockRobot"
    )

    assert wait_until(
        lambda: any(
            "active_source=docking" in item
            and "output_enabled=true" in item
            for item in stack["arbiter_status_messages"]
        ),
        timeout=5.0,
    ), "Arbiter did not enable docking authority"

    assert wait_until(
        lambda: any(
            abs(item.linear.x - 0.16) < 1e-6
            for item in stack["selected_commands"]
        ),
        timeout=4.0,
    ), "Arbiter did not select the docking velocity command"

    # 4. Cancel publicly, but keep the internal action alive.
    protocol_start = len(stack["protocol_messages"])
    status_start = len(stack["arbiter_status_messages"])
    command_start = len(stack["selected_commands"])

    cancel_response = wait_future(
        goal_handle.cancel_goal_async()
    )

    assert cancel_response.goals_canceling, (
        "Gateway did not accept the public UndockRobot cancellation"
    )

    assert fake.cancel_received.wait(timeout=5.0), (
        "Gateway did not forward cancellation to the internal UndockRobot"
    )
    assert not fake.release_cancel.is_set()

    # 5. Authority must be revoked before internal action completion.
    assert wait_for_revocation(
        protocol_start,
        status_start,
        command_start,
    ), (
        "Coordinator/Arbiter did not revoke authority and output zero "
        "before internal UndockRobot completion"
    )

    publisher_stop.set()
    publisher_thread.join(timeout=2.0)
    assert not publisher_thread.is_alive(), (
        "Test velocity publisher did not stop"
    )

    # 6. Release the internal action and verify public terminal status.
    fake.release_cancel.set()

    result_future = goal_handle.get_result_async()
    stack["public_result_future"] = result_future
    wrapped = wait_future(result_future, timeout=8.0)

    assert wrapped.status == GoalStatus.STATUS_CANCELED, (
        f"Expected CANCELED, got status={wrapped.status}"
    )
