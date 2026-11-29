import unittest

import launch
import launch_ros.actions
import launch_testing
import pytest
import rclpy
from lifecycle_msgs.msg import Transition
from lifecycle_msgs.srv import ChangeState
from robodog_localization_interfaces.msg import LocalizationStatus
from robodog_localization_interfaces.srv import ResetEstimator


@pytest.mark.launch_test
def generate_test_description():
    adapter = launch_ros.actions.Node(
        package="robodog_localization_ros",
        executable="localization_adapter_fake_context_failure_test_node",
        name="robodog_localization_adapter",
        output="screen",
    )
    return (
        launch.LaunchDescription([adapter, launch_testing.actions.ReadyToTest()]),
        {"adapter": adapter},
    )


class TestInjectedBackendFailure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.shutdown()

    def setUp(self):
        self.node = rclpy.create_node("localization_backend_failure_test_client")

    def tearDown(self):
        self.node.destroy_node()

    def test_partial_context_failure_faults_closed(self):
        lifecycle = self.node.create_client(
            ChangeState, "/robodog_localization_adapter/change_state"
        )
        self.assertTrue(lifecycle.wait_for_service(timeout_sec=10.0))
        for transition_id in (
            Transition.TRANSITION_CONFIGURE, Transition.TRANSITION_ACTIVATE
        ):
            request = ChangeState.Request()
            request.transition.id = transition_id
            future = lifecycle.call_async(request)
            rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
            self.assertTrue(future.done())
            self.assertTrue(future.result().success)

        client = self.node.create_client(
            ResetEstimator, "/robodog_localization_adapter/reset_estimator"
        )
        self.assertTrue(client.wait_for_service(timeout_sec=10.0))
        request = ResetEstimator.Request()
        request.request_id = "fake-context-failure-001"
        request.expected_epoch = 0
        request.target_mode = LocalizationStatus.MODE_INPUT_24
        request.calibration_profile_id = "synthetic-test-profile"
        request.initialization_policy_id = "synthetic-test-policy"
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        self.assertTrue(future.done())
        response = future.result()
        self.assertFalse(response.accepted)
        self.assertEqual(response.reason, "RESET_BACKEND_FAILURE")
        self.assertEqual(response.current_epoch, 0)
        self.assertEqual(response.phase, LocalizationStatus.PHASE_FAULTED)
        self.assertFalse(response.output_enabled)

        status_messages = []
        subscription = self.node.create_subscription(
            LocalizationStatus, "/localization/status",
            lambda message: status_messages.append(message), 10
        )
        import time
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.1)
            if status_messages and status_messages[-1].phase == LocalizationStatus.PHASE_FAULTED:
                break
        self.assertTrue(status_messages)
        self.assertEqual(status_messages[-1].phase, LocalizationStatus.PHASE_FAULTED)
        self.assertFalse(status_messages[-1].output_enabled)
        self.node.destroy_subscription(subscription)

        self.node.destroy_client(client)
        self.node.destroy_client(lifecycle)
