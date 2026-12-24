import time
import unittest

import launch
import launch_ros.actions
import launch_testing
import pytest
import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from lifecycle_msgs.msg import Transition
from lifecycle_msgs.srv import ChangeState
from robodog_localization_interfaces.msg import LocalizationStatus
from robodog_localization_interfaces.srv import ResetEstimator


@pytest.mark.launch_test
def generate_test_description():
    adapter = launch_ros.actions.Node(
        package="robodog_localization_ros",
        executable="localization_adapter_fake_backend_test_node",
        name="robodog_localization_adapter",
        output="screen",
    )
    return (
        launch.LaunchDescription([adapter, launch_testing.actions.ReadyToTest()]),
        {"adapter": adapter},
    )


class TestInjectedFakeBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.shutdown()

    def setUp(self):
        self.node = rclpy.create_node("localization_fake_backend_test_client")

    def tearDown(self):
        self.node.destroy_node()

    def transition(self, transition_id):
        client = self.node.create_client(
            ChangeState, "/robodog_localization_adapter/change_state"
        )
        assert client.wait_for_service(timeout_sec=10.0)
        request = ChangeState.Request()
        request.transition.id = transition_id
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        assert future.done() and future.result() is not None
        assert future.result().success
        self.node.destroy_client(client)

    def reset(self, request_id, expected_epoch=0, profile="synthetic-test-profile",
              policy="synthetic-test-policy"):
        client = self.node.create_client(
            ResetEstimator, "/robodog_localization_adapter/reset_estimator"
        )
        assert client.wait_for_service(timeout_sec=10.0)
        request = ResetEstimator.Request()
        request.request_id = request_id
        request.expected_epoch = expected_epoch
        request.target_mode = LocalizationStatus.MODE_INPUT_24
        request.calibration_profile_id = profile
        request.initialization_policy_id = policy
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        assert future.done() and future.result() is not None
        response = future.result()
        self.node.destroy_client(client)
        return response

    def test_reset_coordinator_is_called_and_output_stays_gated(self):
        self.transition(Transition.TRANSITION_CONFIGURE)
        self.transition(Transition.TRANSITION_ACTIVATE)

        diagnostics_messages = []
        diagnostics_subscription = self.node.create_subscription(
            DiagnosticArray, "/diagnostics/robodog_localization",
            lambda message: diagnostics_messages.append(message), 10
        )

        accepted = self.reset("fake-reset-001")
        assert accepted.accepted
        assert accepted.current_epoch == 1
        assert accepted.phase == LocalizationStatus.PHASE_WAITING_FOR_INITIALIZATION
        assert not accepted.output_enabled
        assert accepted.reason == "RESET_COMMITTED_WAITING_FOR_INITIALIZATION"

        # A successful reset must execute all backend stages in order and
        # verify the exact state/covariance/epoch readback before committing.
        deadline = time.monotonic() + 5.0
        observed_diagnostics = {}
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.1)
            for message in diagnostics_messages:
                for diagnostic in message.status:
                    if diagnostic.name == "robodog_localization_ros/backend":
                        observed_diagnostics = {
                            item.key: item.value for item in diagnostic.values
                        }
            if (
                observed_diagnostics.get("test_operation_trace") ==
                "output_close,state,covariance,context,readback" and
                observed_diagnostics.get("test_readback_matches") == "true"
            ):
                break
        assert observed_diagnostics.get("test_operation_trace") == (
            "output_close,state,covariance,context,readback"
        )
        assert observed_diagnostics.get("test_readback_matches") == "true"

        duplicate = self.reset("fake-reset-001")
        assert duplicate.accepted
        assert duplicate.current_epoch == 1
        assert not duplicate.output_enabled

        # Core coordinator refuses a second reset while first epoch awaits samples.
        rejected = self.reset("fake-reset-002", expected_epoch=1)
        assert not rejected.accepted
        assert rejected.reason == "RESET_REJECTED"
        assert rejected.current_epoch == 1
        assert rejected.phase == LocalizationStatus.PHASE_WAITING_FOR_INITIALIZATION
        assert not rejected.output_enabled

        # Test-only resolver admits only the exact synthetic fixture identifiers.
        bad_profile = self.reset(
            "fake-reset-bad-profile", expected_epoch=1, profile="production-profile"
        )
        assert not bad_profile.accepted
        assert bad_profile.reason == "TEST_PROFILE_OR_POLICY_NOT_ALLOWED"

        stale = self.reset("fake-reset-stale", expected_epoch=0)
        assert not stale.accepted
        assert stale.reason == "STALE_EPOCH"

        status_messages = []
        subscription = self.node.create_subscription(
            LocalizationStatus, "/localization/status",
            lambda message: status_messages.append(message), 10
        )
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.1)
            if status_messages and status_messages[-1].last_error_code == "STALE_EPOCH":
                break
        assert status_messages
        status = status_messages[-1]
        assert status.epoch == 1
        assert status.phase == LocalizationStatus.PHASE_WAITING_FOR_INITIALIZATION
        assert not status.output_enabled
        assert status.backend_connected
        assert status.reset_backend_available
        self.node.destroy_subscription(subscription)
        self.node.destroy_subscription(diagnostics_subscription)

        self.transition(Transition.TRANSITION_DEACTIVATE)
        self.transition(Transition.TRANSITION_CLEANUP)
