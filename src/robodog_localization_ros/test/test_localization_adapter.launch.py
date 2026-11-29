import time
import unittest

import launch
import launch_ros.actions
import launch_testing
import pytest
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from lifecycle_msgs.msg import Transition
from lifecycle_msgs.srv import ChangeState
from robodog_localization_interfaces.msg import LocalizationStatus
from robodog_localization_interfaces.srv import ResetEstimator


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


class TestLocalizationAdapterLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.shutdown()

    def setUp(self):
        self.node = rclpy.create_node("localization_adapter_test_client")

    def tearDown(self):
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

    def request_reset(
        self,
        request_id,
        expected_epoch=0,
        target_mode=LocalizationStatus.MODE_INPUT_24,
        calibration_profile_id="test-profile",
        initialization_policy_id="test-policy",
    ):
        client = self.node.create_client(
            ResetEstimator,
            "/robodog_localization_adapter/reset_estimator",
        )
        assert client.wait_for_service(timeout_sec=10.0)
        request = ResetEstimator.Request()
        request.request_id = request_id
        request.expected_epoch = expected_epoch
        request.target_mode = target_mode
        request.calibration_profile_id = calibration_profile_id
        request.initialization_policy_id = initialization_policy_id
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        assert future.done()
        response = future.result()
        assert response is not None
        self.node.destroy_client(client)
        return response

    def test_lifecycle_reset_control_and_fail_closed_status(self):
        diagnostics_received = []
        status_received = []
        diagnostics_subscription = self.node.create_subscription(
            DiagnosticArray,
            "/diagnostics/robodog_localization",
            lambda message: diagnostics_received.append(message),
            10,
        )
        status_subscription = self.node.create_subscription(
            LocalizationStatus,
            "/localization/status",
            lambda message: status_received.append(message),
            10,
        )

        self.transition(Transition.TRANSITION_CONFIGURE)
        self.transition(Transition.TRANSITION_ACTIVATE)

        deadline = time.monotonic() + 5.0
        while (
            (not diagnostics_received or not status_received) and
            time.monotonic() < deadline
        ):
            rclpy.spin_once(self.node, timeout_sec=0.1)

        assert diagnostics_received, "adapter did not publish diagnostics after activation"
        assert status_received, "adapter did not publish status after activation"

        diagnostic = diagnostics_received[-1]
        assert len(diagnostic.status) == 1
        diagnostic_status = diagnostic.status[0]
        assert diagnostic_status.level == DiagnosticStatus.WARN
        assert diagnostic_status.message == (
            "backend_not_connected; estimator_output_disabled"
        )

        diagnostic_values = {
            item.key: item.value for item in diagnostic_status.values
        }
        assert diagnostic_values["backend_connected"] == "false"
        assert diagnostic_values["reset_backend_available"] == "false"
        assert diagnostic_values["estimator_output_enabled"] == "false"
        assert diagnostic_values["odometry_published"] == "false"
        assert diagnostic_values["tf_published"] == "false"
        assert diagnostic_values["motion_commands_published"] == "false"

        status = status_received[-1]
        assert status.epoch == 0
        assert status.mode == LocalizationStatus.MODE_UNSPECIFIED
        assert status.phase == LocalizationStatus.PHASE_UNINITIALIZED
        assert not status.output_enabled
        assert not status.backend_connected
        assert not status.reset_backend_available

        # A well-formed request is rejected because this shell has no backend.
        valid_response = self.request_reset("test-reset-valid")
        assert not valid_response.accepted
        assert valid_response.request_id == "test-reset-valid"
        assert valid_response.current_epoch == 0
        assert valid_response.phase == LocalizationStatus.PHASE_UNINITIALIZED
        assert not valid_response.output_enabled
        assert valid_response.reason == "BACKEND_UNAVAILABLE"

        # Repeating the same id and payload returns the cached response.
        duplicate_response = self.request_reset("test-reset-valid")
        assert duplicate_response.reason == valid_response.reason
        assert duplicate_response.current_epoch == valid_response.current_epoch
        assert not duplicate_response.accepted

        # Reusing an id for different request content is rejected.
        conflict_response = self.request_reset(
            "test-reset-valid",
            target_mode=LocalizationStatus.MODE_OUTPUT_30,
        )
        assert conflict_response.reason == "IDEMPOTENCY_CONFLICT"
        assert not conflict_response.accepted

        assert self.request_reset("").reason == "INVALID_REQUEST_ID"
        assert self.request_reset("x" * 129).reason == (
            "INVALID_REQUEST_ID"
        )
        assert self.request_reset(
            "test-reset-unsupported-mode",
            target_mode=255,
        ).reason == "UNSUPPORTED_MODE"
        assert self.request_reset(
            "test-reset-stale-epoch",
            expected_epoch=1,
        ).reason == "STALE_EPOCH"

        # The rejected requests never advance the epoch or open the output gate.
        latest_status_deadline = time.monotonic() + 5.0
        while (
            (not status_received or status_received[-1].last_error_code != "STALE_EPOCH") and
            time.monotonic() < latest_status_deadline
        ):
            rclpy.spin_once(self.node, timeout_sec=0.1)
        assert status_received[-1].last_error_code == "STALE_EPOCH"
        assert status_received[-1].epoch == 0
        assert not status_received[-1].output_enabled
        assert status_received[-1].phase == LocalizationStatus.PHASE_UNINITIALIZED

        publishers = self.node.get_publisher_names_and_types_by_node(
            "robodog_localization_adapter", "/"
        )
        publisher_map = {name: types for name, types in publishers}
        expected_publishers = {
            "/diagnostics/robodog_localization": [
                "diagnostic_msgs/msg/DiagnosticArray"
            ],
            "/localization/status": [
                "robodog_localization_interfaces/msg/LocalizationStatus"
            ],
        }
        for topic, message_types in expected_publishers.items():
            self.assertIn(topic, publisher_map)
            self.assertEqual(publisher_map[topic], message_types)

        forbidden_topics = {
            "/odom",
            "/odometry",
            "/tf",
            "/tf_static",
            "/cmd_vel",
            "/cmd_vel_unstamped",
        }
        forbidden_types = {
            "nav_msgs/msg/Odometry",
            "geometry_msgs/msg/Pose",
            "geometry_msgs/msg/PoseStamped",
            "geometry_msgs/msg/Twist",
            "geometry_msgs/msg/TwistStamped",
            "tf2_msgs/msg/TFMessage",
        }
        self.assertTrue(forbidden_topics.isdisjoint(publisher_map))
        for message_types in publisher_map.values():
            self.assertTrue(forbidden_types.isdisjoint(message_types))

        self.transition(Transition.TRANSITION_DEACTIVATE)
        self.transition(Transition.TRANSITION_CLEANUP)
        self.node.destroy_subscription(diagnostics_subscription)
        self.node.destroy_subscription(status_subscription)
