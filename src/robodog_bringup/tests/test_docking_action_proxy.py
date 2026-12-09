import threading
import time

import pytest
import rclpy

from action_msgs.msg import GoalStatus
from rclpy.action import (
    ActionClient,
    ActionServer,
    CancelResponse,
    GoalResponse,
)
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter

from nav2_msgs.action import DockRobot, UndockRobot

from docking_action_proxy import DockingActionProxy


def wait_future(future, timeout=8.0):
    deadline = time.monotonic() + timeout
    while not future.done() and time.monotonic() < deadline:
        time.sleep(0.01)

    assert future.done(), "ROS Action Future timed out"
    return future.result()


def wait_until(predicate, timeout=8.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


class FakeDockingServer(Node):
    def __init__(self):
        super().__init__("fake_docking_server")

        self.dock_hold = False
        self.undock_hold = False

        self.dock_started = threading.Event()
        self.undock_started = threading.Event()
        self.dock_cancel_received = threading.Event()
        self.undock_cancel_received = threading.Event()

        self.dock_server = ActionServer(
            self,
            DockRobot,
            "/docking_server_internal/dock_robot",
            execute_callback=self.execute_dock,
            goal_callback=self.accept_goal,
            cancel_callback=self.cancel_dock,
        )

        self.undock_server = ActionServer(
            self,
            UndockRobot,
            "/docking_server_internal/undock_robot",
            execute_callback=self.execute_undock,
            goal_callback=self.accept_goal,
            cancel_callback=self.cancel_undock,
        )

    @staticmethod
    def accept_goal(_request):
        return GoalResponse.ACCEPT

    def cancel_dock(self, _goal_handle):
        self.dock_cancel_received.set()
        return CancelResponse.ACCEPT

    def cancel_undock(self, _goal_handle):
        self.undock_cancel_received.set()
        return CancelResponse.ACCEPT

    def execute_dock(self, goal_handle):
        self.dock_started.set()

        feedback = DockRobot.Feedback()
        feedback.state = DockRobot.Feedback.CONTROLLING
        feedback.num_retries = 0
        goal_handle.publish_feedback(feedback)

        if self.dock_hold:
            while not goal_handle.is_cancel_requested:
                time.sleep(0.01)

            result = DockRobot.Result()
            result.success = False
            result.error_code = result.UNKNOWN
            result.error_msg = "fake dock canceled"
            goal_handle.canceled()
            return result

        result = DockRobot.Result()
        result.success = True
        result.error_code = result.NONE
        result.num_retries = 0
        result.error_msg = "fake dock success"
        goal_handle.succeed()
        return result

    def execute_undock(self, goal_handle):
        self.undock_started.set()

        if self.undock_hold:
            while not goal_handle.is_cancel_requested:
                time.sleep(0.01)

            result = UndockRobot.Result()
            result.success = False
            result.error_code = result.UNKNOWN
            result.error_msg = "fake undock canceled"
            goal_handle.canceled()
            return result

        result = UndockRobot.Result()
        result.success = True
        result.error_code = result.NONE
        result.error_msg = "fake undock success"
        goal_handle.succeed()
        return result


@pytest.fixture
def action_stack():
    rclpy.init()

    fake = FakeDockingServer()
    proxy = DockingActionProxy()
    client_node = Node("docking_action_proxy_test_client")

    dock_client = ActionClient(
        client_node, DockRobot, "dock_robot"
    )
    undock_client = ActionClient(
        client_node, UndockRobot, "undock_robot"
    )

    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(fake)
    executor.add_node(proxy)
    executor.add_node(client_node)

    thread = threading.Thread(
        target=executor.spin,
        daemon=True,
    )
    thread.start()

    try:
        assert dock_client.wait_for_server(timeout_sec=8.0)
        assert undock_client.wait_for_server(timeout_sec=8.0)

        assert wait_until(
            lambda: proxy._dock_client.server_is_ready()
            and proxy._undock_client.server_is_ready()
        ), "Proxy did not discover both internal Action servers"

        yield {
            "fake": fake,
            "proxy": proxy,
            "client_node": client_node,
            "dock_client": dock_client,
            "undock_client": undock_client,
            "executor": executor,
        }

    finally:
        executor.shutdown(timeout_sec=3.0)
        thread.join(timeout=3.0)

        dock_client.destroy()
        undock_client.destroy()

        proxy.destroy_node()
        fake.destroy_node()
        client_node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


def test_dock_success_and_feedback_forwarding(action_stack):
    fake = action_stack["fake"]
    client = action_stack["dock_client"]

    feedback_received = threading.Event()
    feedback_values = []

    def feedback_callback(message):
        feedback_values.append(message.feedback)
        feedback_received.set()

    goal = DockRobot.Goal()
    goal.use_dock_id = True
    goal.dock_id = "fake_dock"

    goal_handle = wait_future(
        client.send_goal_async(
            goal,
            feedback_callback=feedback_callback,
        )
    )

    assert goal_handle.accepted
    assert fake.dock_started.wait(timeout=5.0)
    assert feedback_received.wait(timeout=5.0)

    wrapped = wait_future(goal_handle.get_result_async())

    assert wrapped.status == GoalStatus.STATUS_SUCCEEDED
    assert wrapped.result.success is True
    assert wrapped.result.error_msg == "fake dock success"

    assert feedback_values
    assert (
        feedback_values[0].state
        == DockRobot.Feedback.CONTROLLING
    )


def test_undock_success_and_result_forwarding(action_stack):
    fake = action_stack["fake"]
    client = action_stack["undock_client"]

    goal = UndockRobot.Goal()
    goal.dock_type = "fake_dock"

    goal_handle = wait_future(client.send_goal_async(goal))

    assert goal_handle.accepted
    assert fake.undock_started.wait(timeout=5.0)

    wrapped = wait_future(goal_handle.get_result_async())

    assert wrapped.status == GoalStatus.STATUS_SUCCEEDED
    assert wrapped.result.success is True
    assert wrapped.result.error_msg == "fake undock success"


def test_external_cancel_is_forwarded_to_internal_server(action_stack):
    fake = action_stack["fake"]
    fake.dock_hold = True

    client = action_stack["dock_client"]

    goal = DockRobot.Goal()
    goal.use_dock_id = True
    goal.dock_id = "fake_dock"

    goal_handle = wait_future(client.send_goal_async(goal))

    assert goal_handle.accepted
    assert fake.dock_started.wait(timeout=5.0)

    cancel_response = wait_future(
        goal_handle.cancel_goal_async()
    )

    assert cancel_response.goals_canceling
    assert fake.dock_cancel_received.wait(timeout=5.0)

    wrapped = wait_future(
        goal_handle.get_result_async(),
        timeout=8.0,
    )

    assert wrapped.status == GoalStatus.STATUS_CANCELED
    assert wrapped.result.success is False


def test_concurrent_undock_goal_is_rejected(action_stack):
    fake = action_stack["fake"]
    fake.dock_hold = True

    dock_client = action_stack["dock_client"]
    undock_client = action_stack["undock_client"]

    dock_goal = DockRobot.Goal()
    dock_goal.use_dock_id = True
    dock_goal.dock_id = "fake_dock"

    dock_handle = wait_future(
        dock_client.send_goal_async(dock_goal)
    )

    assert dock_handle.accepted
    assert fake.dock_started.wait(timeout=5.0)

    undock_goal = UndockRobot.Goal()
    undock_goal.dock_type = "fake_dock"

    undock_handle = wait_future(
        undock_client.send_goal_async(undock_goal)
    )

    assert not undock_handle.accepted

    cancel_response = wait_future(
        dock_handle.cancel_goal_async()
    )
    assert cancel_response.goals_canceling

    wrapped = wait_future(dock_handle.get_result_async())
    assert wrapped.status == GoalStatus.STATUS_CANCELED


def test_goal_rejected_when_internal_server_is_unavailable():
    rclpy.init()

    # Use unique internal names so DDS discovery state from preceding
    # FakeDockingServer tests cannot make these clients appear ready.
    proxy = DockingActionProxy(
        parameter_overrides=[
            Parameter(
                "internal_dock_action_name",
                value="/docking_proxy_unavailable_test/internal/dock_robot",
            ),
            Parameter(
                "internal_undock_action_name",
                value="/docking_proxy_unavailable_test/internal/undock_robot",
            ),
        ]
    )
    client_node = Node("docking_proxy_unavailable_test_client")

    client = ActionClient(
        client_node,
        DockRobot,
        "dock_robot",
    )

    executor = MultiThreadedExecutor(num_threads=3)
    executor.add_node(proxy)
    executor.add_node(client_node)

    thread = threading.Thread(
        target=executor.spin,
        daemon=True,
    )
    thread.start()

    try:
        assert client.wait_for_server(timeout_sec=8.0)

        assert not proxy._dock_client.server_is_ready()

        goal = DockRobot.Goal()
        goal.use_dock_id = True
        goal.dock_id = "unavailable_internal_server"

        goal_handle = wait_future(
            client.send_goal_async(goal)
        )

        assert not goal_handle.accepted

    finally:
        executor.shutdown(timeout_sec=3.0)
        thread.join(timeout=3.0)

        client.destroy()
        proxy.destroy_node()
        client_node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()
