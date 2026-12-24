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


CASES = (
    ("state_failure", "localization_adapter_fake_state_failure_test_node",
     "output_close,state", "false"),
    ("covariance_failure", "localization_adapter_fake_covariance_failure_test_node",
     "output_close,state,covariance", "false"),
    ("context_failure", "localization_adapter_fake_context_failure_test_node",
     "output_close,state,covariance,context", "false"),
    ("readback_failure", "localization_adapter_fake_readback_failure_test_node",
     "output_close,state,covariance,context,readback", "true"),
    ("readback_mismatch", "localization_adapter_fake_readback_mismatch_test_node",
     "output_close,state,covariance,context,readback", "false"),
)


@pytest.mark.launch_test
def generate_test_description():
    nodes = []
    for case, executable, _, _ in CASES:
        nodes.append(
            launch_ros.actions.Node(
                package="robodog_localization_ros",
                executable=executable,
                name="adapter_" + case,
                output="screen",
                parameters=[{
                    "reset_service": "/test/" + case + "/reset_estimator",
                    "status_topic": "/test/" + case + "/status",
                    "diagnostics_topic": "/test/" + case + "/diagnostics",
                }],
            )
        )
    return (
        launch.LaunchDescription(nodes + [launch_testing.actions.ReadyToTest()]),
        {},
    )


class TestResetFailureMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.shutdown()

    def setUp(self):
        self.node = rclpy.create_node("localization_reset_failure_matrix_client")

    def tearDown(self):
        self.node.destroy_node()

    def call_transition(self, case, transition_id):
        client = self.node.create_client(
            ChangeState, "/adapter_" + case + "/change_state"
        )
        self.assertTrue(client.wait_for_service(timeout_sec=10.0))
        request = ChangeState.Request()
        request.transition.id = transition_id
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        self.assertTrue(future.done())
        self.assertIsNotNone(future.result())
        self.assertTrue(future.result().success)
        self.node.destroy_client(client)

    def call_reset(self, case):
        client = self.node.create_client(
            ResetEstimator, "/test/" + case + "/reset_estimator"
        )
        self.assertTrue(client.wait_for_service(timeout_sec=10.0))
        request = ResetEstimator.Request()
        request.request_id = "failure-matrix-" + case
        request.expected_epoch = 0
        request.target_mode = LocalizationStatus.MODE_INPUT_24
        request.calibration_profile_id = "synthetic-test-profile"
        request.initialization_policy_id = "synthetic-test-policy"
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=10.0)
        self.assertTrue(future.done())
        self.assertIsNotNone(future.result())
        response = future.result()
        self.node.destroy_client(client)
        return response

    def test_failure_stages_trace_and_readback_are_fail_closed(self):
        for case, _, expected_trace, expected_readback_match in CASES:
            with self.subTest(case=case):
                self.call_transition(case, Transition.TRANSITION_CONFIGURE)
                self.call_transition(case, Transition.TRANSITION_ACTIVATE)

                diagnostics_messages = []
                subscription = self.node.create_subscription(
                    DiagnosticArray,
                    "/test/" + case + "/diagnostics",
                    lambda message, output=diagnostics_messages: output.append(message),
                    10,
                )

                response = self.call_reset(case)
                self.assertFalse(response.accepted)
                self.assertEqual(response.reason, "RESET_BACKEND_FAILURE")
                self.assertEqual(response.current_epoch, 0)
                self.assertEqual(response.phase, LocalizationStatus.PHASE_FAULTED)
                self.assertFalse(response.output_enabled)

                expected_values = {
                    "test_operation_trace": expected_trace,
                    "test_readback_matches": expected_readback_match,
                }
                deadline = time.monotonic() + 5.0
                observed = {}
                while time.monotonic() < deadline:
                    rclpy.spin_once(self.node, timeout_sec=0.1)
                    for message in diagnostics_messages:
                        for status in message.status:
                            if status.name == "robodog_localization_ros/backend":
                                observed = {item.key: item.value for item in status.values}
                    if all(observed.get(key) == value for key, value in expected_values.items()):
                        break

                self.assertEqual(observed.get("test_operation_trace"), expected_trace)
                self.assertEqual(
                    observed.get("test_readback_matches"), expected_readback_match
                )
                self.node.destroy_subscription(subscription)

                self.call_transition(case, Transition.TRANSITION_DEACTIVATE)
                self.call_transition(case, Transition.TRANSITION_CLEANUP)
