import time

import launch
import launch_ros.actions
import launch_testing
import pytest
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from lifecycle_msgs.msg import Transition
from lifecycle_msgs.srv import ChangeState


@pytest.mark.launch_test
def generate_test_description():
    adapter = launch_ros.actions.Node(
        package="robodog_localization_ros",
        executable="localization_adapter_node",
        name="robodog_localization_adapter",
        output="screen",
    )
    return (
        launch.LaunchDescription([
            adapter,
            launch_testing.actions.ReadyToTest(),
        ]),
        {"adapter": adapter},
    )


class TestLocalizationAdapterLifecycle:
    @classmethod
    def setup_class(cls):
        rclpy.init()

    @classmethod
    def teardown_class(cls):
        rclpy.shutdown()

    def setup_method(self):
        self.node = rclpy.create_node("localization_adapter_test_client")

    def teardown_method(self):
        self.node.destroy_node()

    def transition(self, transition_id):
        client = self.node.create_client(
            ChangeState,
            "/robodog_localization_adapter/change_state",
        )
        assert client.wait_for_service(timeout_sec=10.0)
        request = ChangeState.Request()
        request.transition.id = transition_id
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        assert future.done()
        response = future.result()
        assert response is not None
        assert response.success
        self.node.destroy_client(client)

    def test_lifecycle_and_fail_closed_diagnostics(self):
        received = []
        subscription = self.node.create_subscription(
            DiagnosticArray,
            "/diagnostics/robodog_localization",
            lambda message: received.append(message),
            10,
        )

        self.transition(Transition.TRANSITION_CONFIGURE)
        self.transition(Transition.TRANSITION_ACTIVATE)

        deadline = time.monotonic() + 5.0
        while not received and time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.1)

        assert received, "adapter did not publish diagnostics after activation"
        assert len(received[-1].status) == 1
        status = received[-1].status[0]
        assert status.level == DiagnosticStatus.WARN
        assert status.message == "backend_not_connected; estimator_output_disabled"

        values = {item.key: item.value for item in status.values}
        assert values["backend_connected"] == "false"
        assert values["reset_backend_available"] == "false"
        assert values["estimator_output_enabled"] == "false"
        assert values["odometry_published"] == "false"
        assert values["tf_published"] == "false"
        assert values["motion_commands_published"] == "false"

        publishers = self.node.get_publisher_names_and_types_by_node(
            "robodog_localization_adapter", "/"
        )
        assert publishers == [(
            "/diagnostics/robodog_localization",
            ["diagnostic_msgs/msg/DiagnosticArray"],
        )]

        self.transition(Transition.TRANSITION_DEACTIVATE)
        self.transition(Transition.TRANSITION_CLEANUP)
        self.node.destroy_subscription(subscription)
