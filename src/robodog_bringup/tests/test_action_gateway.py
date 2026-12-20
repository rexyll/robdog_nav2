import json
import threading
import time

import pytest
import rclpy

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from rclpy.action import (
    ActionClient,
    ActionServer,
    CancelResponse,
    GoalResponse,
)
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node

from std_msgs.msg import String

from nav2_msgs.action import (
    DockRobot,
    NavigateThroughPoses,
    NavigateToPose,
    UndockRobot,
)

from action_gateway import ActionGateway


ACTION_TYPES = {
    "navigate_to_pose": (
        NavigateToPose,
        "/nav2_internal/navigate_to_pose",
        "/navigate_to_pose",
    ),
    "navigate_through_poses": (
        NavigateThroughPoses,
        "/nav2_internal/navigate_through_poses",
        "/navigate_through_poses",
    ),
    "dock_robot": (
        DockRobot,
        "/docking_server_internal/dock_robot",
        "/dock_robot",
    ),
    "undock_robot": (
        UndockRobot,
        "/docking_server_internal/undock_robot",
        "/undock_robot",
    ),
}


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


def make_goal(action_type):
    if action_type == "navigate_to_pose":
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.pose.orientation.w = 1.0
        return goal

    if action_type == "navigate_through_poses":
        goal = NavigateThroughPoses.Goal()
        pose = PoseStamped()
        pose.header.frame_id = "map"
        pose.pose.orientation.w = 1.0
        goal.poses = [pose]
        return goal

    if action_type == "dock_robot":
        goal = DockRobot.Goal()
        goal.use_dock_id = True
        goal.dock_id = "fake_dock"
        return goal

    if action_type == "undock_robot":
        goal = UndockRobot.Goal()
        goal.dock_type = "fake_dock"
        return goal

    raise AssertionError(f"Unsupported action type: {action_type}")


class FakeInternalActionServers(Node):
    """Four fake Nav2 internal Action servers for Gateway integration tests."""

    def __init__(self):
        super().__init__("fake_gateway_internal_servers")

        self._callback_group = ReentrantCallbackGroup()
        self.hold = {name: False for name in ACTION_TYPES}
        self.started = {
            name: threading.Event() for name in ACTION_TYPES
        }
        self.cancel_received = {
            name: threading.Event() for name in ACTION_TYPES
        }
        self.feedback_published = {
            name: threading.Event() for name in ACTION_TYPES
        }

        self._servers = {}

        for action_type, (action_class, internal_name, _public_name) in (
            ACTION_TYPES.items()
        ):
            self._servers[action_type] = ActionServer(
                self,
                action_class,
                internal_name,
                execute_callback=(
                    lambda handle, kind=action_type:
                    self._execute(kind, handle)
                ),
                goal_callback=self._accept_goal,
                cancel_callback=(
                    lambda handle, kind=action_type:
                    self._cancel(kind, handle)
                ),
                callback_group=self._callback_group,
            )

    @staticmethod
    def _accept_goal(_request):
        return GoalResponse.ACCEPT

    def _cancel(self, action_type, _goal_handle):
        self.cancel_received[action_type].set()
        return CancelResponse.ACCEPT

    def _make_result(self, action_type, canceled=False):
        action_class = ACTION_TYPES[action_type][0]
        result = action_class.Result()

        if action_type in ("navigate_to_pose", "navigate_through_poses"):
            result.error_code = result.NONE
            result.error_msg = (
                "fake navigation canceled"
                if canceled else "fake navigation success"
            )
        else:
            result.success = not canceled
            result.error_code = (
                result.UNKNOWN if canceled else result.NONE
            )
            result.error_msg = (
                "fake docking operation canceled"
                if canceled else "fake docking operation success"
            )

        return result

    def _publish_feedback(self, action_type, goal_handle):
        action_class = ACTION_TYPES[action_type][0]
        feedback = action_class.Feedback()

        if action_type == "dock_robot":
            feedback.state = DockRobot.Feedback.CONTROLLING
            feedback.num_retries = 0

        goal_handle.publish_feedback(feedback)
        self.feedback_published[action_type].set()

    def _execute(self, action_type, goal_handle):
        self.started[action_type].set()
        self._publish_feedback(action_type, goal_handle)

        while self.hold[action_type] and not goal_handle.is_cancel_requested:
            time.sleep(0.01)

        if goal_handle.is_cancel_requested:
            result = self._make_result(action_type, canceled=True)
            goal_handle.canceled()
            return result

        result = self._make_result(action_type)
        goal_handle.succeed()
        return result


@pytest.fixture
def gateway_stack():
    rclpy.init()

    fake = FakeInternalActionServers()
    gateway = ActionGateway()
    client_node = Node("action_gateway_test_client")

    clients = {
        action_type: ActionClient(
            client_node,
            action_class,
            public_name,
        )
        for action_type, (action_class, _internal, public_name)
        in ACTION_TYPES.items()
    }

    executor = MultiThreadedExecutor(num_threads=8)
    executor.add_node(fake)
    executor.add_node(gateway)
    executor.add_node(client_node)

    thread = threading.Thread(
        target=executor.spin,
        daemon=True,
    )
    thread.start()

    try:
        for action_type, client in clients.items():
            assert client.wait_for_server(timeout_sec=8.0), (
                f"Public Action server unavailable: {action_type}"
            )

        assert wait_until(
            lambda: all(
                client.server_is_ready()
                for client in gateway._action_clients.values()
            ),
            timeout=8.0,
        ), "Gateway did not discover all four internal Action servers"

        yield {
            "fake": fake,
            "gateway": gateway,
            "client_node": client_node,
            "clients": clients,
            "executor": executor,
        }

    finally:
        try:
            executor.shutdown(timeout_sec=3.0)
        finally:
            thread.join(timeout=3.0)

            try:
                for client in clients.values():
                    client.destroy()
            finally:
                try:
                    client_node.destroy_node()
                finally:
                    try:
                        gateway.destroy_node()
                    finally:
                        try:
                            fake.destroy_node()
                        finally:
                            if rclpy.ok():
                                rclpy.shutdown()


@pytest.mark.parametrize("action_type", sorted(ACTION_TYPES))
def test_all_four_public_actions_forward_and_succeed(
    gateway_stack,
    action_type,
):
    fake = gateway_stack["fake"]
    client = gateway_stack["clients"][action_type]

    goal_handle = wait_future(
        client.send_goal_async(make_goal(action_type))
    )

    assert goal_handle.accepted
    assert fake.started[action_type].wait(timeout=5.0)

    wrapped = wait_future(
        goal_handle.get_result_async(),
        timeout=8.0,
    )

    assert wrapped.status == GoalStatus.STATUS_SUCCEEDED

    if action_type in ("dock_robot", "undock_robot"):
        assert wrapped.result.success is True

    assert fake.feedback_published[action_type].is_set()


def test_internal_readiness_is_not_rechecked_after_public_goal_acceptance(
    gateway_stack,
    monkeypatch,
):
    gateway = gateway_stack["gateway"]
    fake = gateway_stack["fake"]
    client = gateway_stack["clients"]["dock_robot"]
    internal_client = gateway._action_clients["dock_robot"]
    readiness_checks = []

    def admission_only_readiness_check():
        readiness_checks.append(True)
        # Simulate a transient discovery/readiness false-negative if the
        # Gateway incorrectly performs a second check during execution.
        return len(readiness_checks) == 1

    monkeypatch.setattr(
        internal_client,
        "server_is_ready",
        admission_only_readiness_check,
    )

    goal_handle = wait_future(
        client.send_goal_async(make_goal("dock_robot"))
    )

    assert goal_handle.accepted
    assert fake.started["dock_robot"].wait(timeout=5.0)
    assert len(readiness_checks) == 1

    wrapped = wait_future(goal_handle.get_result_async())
    assert wrapped.status == GoalStatus.STATUS_SUCCEEDED


def test_dock_feedback_is_forwarded_to_public_client(gateway_stack):
    fake = gateway_stack["fake"]
    client = gateway_stack["clients"]["dock_robot"]

    feedback_received = threading.Event()
    feedback_values = []

    def feedback_callback(message):
        feedback_values.append(message.feedback)
        feedback_received.set()

    goal_handle = wait_future(
        client.send_goal_async(
            make_goal("dock_robot"),
            feedback_callback=feedback_callback,
        )
    )

    assert goal_handle.accepted
    assert fake.started["dock_robot"].wait(timeout=5.0)
    assert feedback_received.wait(timeout=5.0)

    wrapped = wait_future(goal_handle.get_result_async())

    assert wrapped.status == GoalStatus.STATUS_SUCCEEDED
    assert feedback_values
    assert (
        feedback_values[0].state
        == DockRobot.Feedback.CONTROLLING
    )


def test_global_gate_rejects_other_action_while_navigation_is_active(
    gateway_stack,
):
    fake = gateway_stack["fake"]
    fake.hold["navigate_to_pose"] = True

    nav_client = gateway_stack["clients"]["navigate_to_pose"]
    dock_client = gateway_stack["clients"]["dock_robot"]

    nav_handle = wait_future(
        nav_client.send_goal_async(make_goal("navigate_to_pose"))
    )

    assert nav_handle.accepted
    assert fake.started["navigate_to_pose"].wait(timeout=5.0)

    dock_handle = wait_future(
        dock_client.send_goal_async(make_goal("dock_robot"))
    )

    assert not dock_handle.accepted
    assert not fake.started["dock_robot"].is_set()

    cancel_response = wait_future(nav_handle.cancel_goal_async())
    assert cancel_response.goals_canceling

    wrapped = wait_future(
        nav_handle.get_result_async(),
        timeout=8.0,
    )
    assert wrapped.status == GoalStatus.STATUS_CANCELED


def test_public_cancel_is_forwarded_and_reports_internal_canceled(
    gateway_stack,
):
    fake = gateway_stack["fake"]
    fake.hold["dock_robot"] = True

    client = gateway_stack["clients"]["dock_robot"]

    goal_handle = wait_future(
        client.send_goal_async(make_goal("dock_robot"))
    )

    assert goal_handle.accepted
    assert fake.started["dock_robot"].wait(timeout=5.0)

    cancel_response = wait_future(goal_handle.cancel_goal_async())
    assert cancel_response.goals_canceling

    assert fake.cancel_received["dock_robot"].wait(timeout=5.0)

    wrapped = wait_future(
        goal_handle.get_result_async(),
        timeout=8.0,
    )

    assert wrapped.status == GoalStatus.STATUS_CANCELED
    assert wrapped.result.success is False


def test_gateway_releases_global_gate_after_internal_goal_finishes(
    gateway_stack,
):
    clients = gateway_stack["clients"]
    fake = gateway_stack["fake"]

    internal_navigate_client = gateway_stack["gateway"]._action_clients[
        "navigate_to_pose"
    ]
    assert internal_navigate_client.wait_for_server(timeout_sec=5.0), (
        "Gateway internal NavigateToPose Action server became unavailable"
    )

    first = wait_future(
        clients["navigate_to_pose"].send_goal_async(
            make_goal("navigate_to_pose")
        )
    )
    assert first.accepted

    first_result = wait_future(first.get_result_async())
    assert first_result.status == GoalStatus.STATUS_SUCCEEDED

    # Reconfirm the Gateway's own internal Action client is connected after
    # the preceding goal completed. Public Action readiness alone is not
    # sufficient to prove that this downstream server remains discoverable.
    internal_undock_client = gateway_stack["gateway"]._action_clients[
        "undock_robot"
    ]
    assert internal_undock_client.wait_for_server(timeout_sec=5.0), (
        "Gateway internal Undock Action server became unavailable"
    )

    second = wait_future(
        clients["undock_robot"].send_goal_async(
            make_goal("undock_robot")
        )
    )
    assert second.accepted

    second_result = wait_future(second.get_result_async())
    assert second_result.status == GoalStatus.STATUS_SUCCEEDED
    assert fake.started["undock_robot"].is_set()


def test_status_snapshot_includes_dock_feedback_and_goal_uuid(gateway_stack):
    fake = gateway_stack["fake"]
    client = gateway_stack["clients"]["dock_robot"]
    fake.hold["dock_robot"] = True

    status_messages = []
    gateway_stack["client_node"].create_subscription(
        String,
        "/action_gateway/active_operation",
        lambda message: status_messages.append(json.loads(message.data)),
        10,
    )

    goal_handle = wait_future(
        client.send_goal_async(make_goal("dock_robot"))
    )
    assert goal_handle.accepted
    assert fake.started["dock_robot"].wait(timeout=5.0)

    assert wait_until(
        lambda: any(
            item.get("action_type") == "dock_robot"
            and item.get("goal_uuid")
            and item.get("phase") == "executing"
            and item.get("docking_feedback") == {
                "state": DockRobot.Feedback.CONTROLLING,
                "num_retries": 0,
            }
            for item in status_messages
        ),
        timeout=5.0,
    ), "Gateway status did not expose the active DockRobot feedback"

    cancel_response = wait_future(goal_handle.cancel_goal_async())
    assert cancel_response.goals_canceling
    wrapped = wait_future(goal_handle.get_result_async(), timeout=8.0)
    assert wrapped.status == GoalStatus.STATUS_CANCELED
