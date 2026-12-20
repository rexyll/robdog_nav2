import math
import unittest

from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan

from navigation_input_contract_core import (
    FRESH,
    INVALID,
    NOT_RECEIVED,
    STALE,
    classify_receive_age,
    validate_laser_scan,
    validate_odometry,
)


NOW_NS = 10_000_000_000


def stamped_message():
    message = Odometry()
    message.header.stamp.sec = 9
    message.header.stamp.nanosec = 900_000_000
    message.header.frame_id = "odom"
    message.child_frame_id = "base_link"
    message.pose.pose.orientation.w = 1.0
    return message


def valid_scan():
    message = LaserScan()
    message.header.stamp.sec = 9
    message.header.stamp.nanosec = 900_000_000
    message.header.frame_id = "base_link"
    message.angle_min = -1.0
    message.angle_max = 1.0
    message.angle_increment = 1.0
    message.range_min = 0.1
    message.range_max = 10.0
    message.ranges = [1.0, float("inf"), 3.0]
    return message


class TestReceiveFreshness(unittest.TestCase):
    def test_not_received(self):
        self.assertEqual(
            classify_receive_age(None, 4.0, 0.5),
            (NOT_RECEIVED, None),
        )

    def test_fresh_and_stale(self):
        state, age = classify_receive_age(3.8, 4.0, 0.5)
        self.assertEqual(state, FRESH)
        self.assertAlmostEqual(age, 0.2)
        state, age = classify_receive_age(3.0, 4.0, 0.5)
        self.assertEqual(state, STALE)
        self.assertAlmostEqual(age, 1.0)

    def test_invalid_clock_and_timeout(self):
        self.assertEqual(classify_receive_age(5.0, 4.0, 0.5)[0], INVALID)
        with self.assertRaises(ValueError):
            classify_receive_age(None, 4.0, 0.0)


class TestOdometryContract(unittest.TestCase):
    def test_valid_odometry_with_zero_covariance_is_structurally_valid(self):
        result = validate_odometry(stamped_message(), now_ros_ns=NOW_NS)
        self.assertEqual(result.state, FRESH)
        self.assertEqual(result.reason, "odometry_contract_valid")

    def test_frame_mismatch(self):
        message = stamped_message()
        message.child_frame_id = "wrong_base"
        result = validate_odometry(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "unexpected_base_frame")

    def test_stale_header_stamp(self):
        message = stamped_message()
        result = validate_odometry(
            message, now_ros_ns=NOW_NS, max_stamp_age_sec=0.05
        )
        self.assertEqual(result.state, STALE)
        self.assertEqual(result.reason, "header_stamp_stale")

    def test_future_header_stamp(self):
        message = stamped_message()
        message.header.stamp.sec = 11
        result = validate_odometry(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "header_stamp_in_future")

    def test_non_finite_pose(self):
        message = stamped_message()
        message.pose.pose.position.x = math.nan
        result = validate_odometry(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pose[0]_not_finite")

    def test_asymmetric_covariance(self):
        message = stamped_message()
        message.pose.covariance[1] = 0.5
        result = validate_odometry(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pose_covariance_not_symmetric")

    def test_non_psd_covariance(self):
        message = stamped_message()
        message.pose.covariance[0] = 1.0
        message.pose.covariance[7] = 1.0
        message.pose.covariance[1] = 2.0
        message.pose.covariance[6] = 2.0
        result = validate_odometry(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pose_covariance_not_positive_semidefinite")


class TestLaserScanContract(unittest.TestCase):
    def test_valid_scan_allows_positive_infinity_no_return(self):
        result = validate_laser_scan(valid_scan(), now_ros_ns=NOW_NS)
        self.assertEqual(result.state, FRESH)
        self.assertEqual(result.reason, "laser_scan_contract_valid")

    def test_frame_mismatch(self):
        message = valid_scan()
        message.header.frame_id = "laser_wrong"
        result = validate_laser_scan(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "unexpected_scan_frame")

    def test_nan_range_is_invalid(self):
        message = valid_scan()
        message.ranges[1] = math.nan
        result = validate_laser_scan(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "ranges[1]_invalid")

    def test_negative_infinity_is_invalid(self):
        message = valid_scan()
        message.ranges[1] = -math.inf
        result = validate_laser_scan(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "ranges[1]_invalid")

    def test_invalid_range_bounds(self):
        message = valid_scan()
        message.range_max = message.range_min
        result = validate_laser_scan(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "range_bounds_invalid")

    def test_stale_scan_header(self):
        message = valid_scan()
        result = validate_laser_scan(
            message, now_ros_ns=NOW_NS, max_stamp_age_sec=0.05
        )
        self.assertEqual(result.state, STALE)
        self.assertEqual(result.reason, "header_stamp_stale")


if __name__ == "__main__":
    unittest.main()
