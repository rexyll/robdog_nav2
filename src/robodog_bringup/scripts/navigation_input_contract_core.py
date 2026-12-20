"""Pure validation helpers for Nav2 localization and obstacle inputs."""

from dataclasses import dataclass
import math
from typing import Iterable, Optional, Sequence, Tuple


NOT_RECEIVED = "NOT_RECEIVED"
FRESH = "FRESH"
STALE = "STALE"
INVALID = "INVALID"

_SYMMETRY_REL_TOL = 1e-9
_PSD_REL_TOL = 1e-10
_EIGEN_REL_TOL = 1e-14


@dataclass(frozen=True)
class ContractResult:
    """Result of validating one input message."""

    state: str
    reason: str
    metrics: Tuple[Tuple[str, str], ...] = ()


def classify_receive_age(
    last_receive_monotonic: Optional[float],
    now_monotonic: float,
    timeout_sec: float,
) -> Tuple[str, Optional[float]]:
    """Classify a stream using host monotonic receive time."""
    if not math.isfinite(timeout_sec) or timeout_sec <= 0.0:
        raise ValueError("timeout_sec must be finite and greater than zero")
    if not math.isfinite(now_monotonic):
        raise ValueError("now_monotonic must be finite")
    if last_receive_monotonic is None:
        return NOT_RECEIVED, None
    if not math.isfinite(last_receive_monotonic):
        return INVALID, None
    age = now_monotonic - last_receive_monotonic
    if age < 0.0:
        return INVALID, age
    if age > timeout_sec:
        return STALE, age
    return FRESH, age


def _stamp_ns(stamp) -> int:
    sec = int(stamp.sec)
    nanosec = int(stamp.nanosec)
    if sec < 0 or nanosec < 0 or nanosec >= 1_000_000_000:
        raise ValueError("header_stamp_invalid")
    return sec * 1_000_000_000 + nanosec


def _validate_stamp(
    stamp,
    now_ros_ns: Optional[int],
    max_age_sec: float,
    future_tolerance_sec: float,
) -> ContractResult:
    try:
        source_ns = _stamp_ns(stamp)
    except (AttributeError, TypeError, ValueError):
        return ContractResult(INVALID, "header_stamp_invalid")

    if source_ns <= 0:
        return ContractResult(INVALID, "header_stamp_zero")

    if now_ros_ns is None or now_ros_ns <= 0:
        return ContractResult(FRESH, "header_stamp_present")

    age_sec = (now_ros_ns - source_ns) / 1e9
    if age_sec < -future_tolerance_sec:
        return ContractResult(
            INVALID,
            "header_stamp_in_future",
            (("stamp_age_sec", f"{age_sec:.6f}"),),
        )
    if max_age_sec > 0.0 and age_sec > max_age_sec:
        return ContractResult(
            STALE,
            "header_stamp_stale",
            (("stamp_age_sec", f"{age_sec:.6f}"),),
        )
    return ContractResult(
        FRESH,
        "header_stamp_valid",
        (("stamp_age_sec", f"{age_sec:.6f}"),),
    )


def _finite(values: Iterable[float], field_name: str) -> Optional[str]:
    for index, value in enumerate(values):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return f"{field_name}[{index}]_not_numeric"
        if not math.isfinite(number):
            return f"{field_name}[{index}]_not_finite"
    return None


def _minimum_symmetric_eigenvalue(
    matrix: Sequence[Sequence[float]],
    scale: float,
) -> float:
    """Return the minimum eigenvalue using Jacobi rotations for small matrices."""
    dimension = len(matrix)
    work = [list(row) for row in matrix]
    if scale == 0.0:
        return 0.0

    threshold = _EIGEN_REL_TOL * scale
    max_iterations = 100 * dimension * dimension
    for _ in range(max_iterations):
        p, q = 0, 1
        largest = 0.0
        for row in range(dimension):
            for column in range(row + 1, dimension):
                candidate = abs(work[row][column])
                if candidate > largest:
                    largest = candidate
                    p, q = row, column
        if largest <= threshold:
            return min(work[index][index] for index in range(dimension))

        app = work[p][p]
        aqq = work[q][q]
        apq = work[p][q]
        tau = (aqq - app) / (2.0 * apq)
        tangent = math.copysign(1.0, tau) / (
            abs(tau) + math.hypot(1.0, tau)
        )
        cosine = 1.0 / math.sqrt(1.0 + tangent * tangent)
        sine = tangent * cosine

        for index in range(dimension):
            if index == p or index == q:
                continue
            aip = work[index][p]
            aiq = work[index][q]
            new_aip = cosine * aip - sine * aiq
            new_aiq = sine * aip + cosine * aiq
            work[index][p] = new_aip
            work[p][index] = new_aip
            work[index][q] = new_aiq
            work[q][index] = new_aiq

        work[p][p] = app - tangent * apq
        work[q][q] = aqq + tangent * apq
        work[p][q] = 0.0
        work[q][p] = 0.0

    raise ValueError("covariance_eigenvalue_check_did_not_converge")


def validate_covariance(
    values: Sequence[float],
    field_name: str,
    dimension: int = 6,
) -> Optional[str]:
    """Validate covariance length, finite entries, symmetry, and PSD."""
    if dimension < 2:
        return f"{field_name}_invalid_dimension"
    expected = dimension * dimension
    if len(values) != expected:
        return f"{field_name}_invalid_length"

    non_finite = _finite(values, field_name)
    if non_finite:
        return non_finite

    matrix = [
        [float(values[row * dimension + column]) for column in range(dimension)]
        for row in range(dimension)
    ]
    scale = max((abs(float(value)) for value in values), default=0.0)
    symmetry_tolerance = _SYMMETRY_REL_TOL * max(scale, 1e-30)
    diagonal_tolerance = _PSD_REL_TOL * scale

    for index in range(dimension):
        if matrix[index][index] < -diagonal_tolerance:
            return f"{field_name}_negative_diagonal"

    for row in range(dimension):
        for column in range(row + 1, dimension):
            upper = matrix[row][column]
            lower = matrix[column][row]
            if abs(upper - lower) > symmetry_tolerance:
                return f"{field_name}_not_symmetric"
            average = 0.5 * upper + 0.5 * lower
            matrix[row][column] = average
            matrix[column][row] = average

    try:
        minimum = _minimum_symmetric_eigenvalue(matrix, scale)
    except ValueError:
        return f"{field_name}_eigenvalue_check_failed"
    if minimum < -diagonal_tolerance:
        return f"{field_name}_not_positive_semidefinite"
    return None


def validate_odometry(
    message,
    expected_odom_frame: str = "odom",
    expected_base_frame: str = "base_link",
    now_ros_ns: Optional[int] = None,
    max_stamp_age_sec: float = 1.0,
    future_tolerance_sec: float = 0.05,
) -> ContractResult:
    """Validate the structural input contract for nav_msgs/Odometry."""
    if message.header.frame_id != expected_odom_frame:
        return ContractResult(INVALID, "unexpected_odom_frame")
    if message.child_frame_id != expected_base_frame:
        return ContractResult(INVALID, "unexpected_base_frame")

    stamp_result = _validate_stamp(
        message.header.stamp,
        now_ros_ns,
        max_stamp_age_sec,
        future_tolerance_sec,
    )
    if stamp_result.state in (INVALID, STALE):
        return stamp_result

    pose = message.pose.pose
    twist = message.twist.twist
    pose_values = (
        pose.position.x, pose.position.y, pose.position.z,
        pose.orientation.x, pose.orientation.y,
        pose.orientation.z, pose.orientation.w,
    )
    twist_values = (
        twist.linear.x, twist.linear.y, twist.linear.z,
        twist.angular.x, twist.angular.y, twist.angular.z,
    )
    problem = _finite(pose_values, "pose")
    if problem:
        return ContractResult(INVALID, problem)
    problem = _finite(twist_values, "twist")
    if problem:
        return ContractResult(INVALID, problem)

    quaternion_norm = math.sqrt(sum(float(value) ** 2 for value in pose_values[3:7]))
    if quaternion_norm < 1e-6:
        return ContractResult(INVALID, "orientation_quaternion_degenerate")

    problem = validate_covariance(message.pose.covariance, "pose_covariance")
    if problem:
        return ContractResult(INVALID, problem)
    problem = validate_covariance(message.twist.covariance, "twist_covariance")
    if problem:
        return ContractResult(INVALID, problem)

    return ContractResult(FRESH, "odometry_contract_valid", stamp_result.metrics)


def validate_laser_scan(
    message,
    expected_frame: str = "base_link",
    now_ros_ns: Optional[int] = None,
    max_stamp_age_sec: float = 1.0,
    future_tolerance_sec: float = 0.05,
) -> ContractResult:
    """Validate the structural input contract for sensor_msgs/LaserScan."""
    if message.header.frame_id != expected_frame:
        return ContractResult(INVALID, "unexpected_scan_frame")

    stamp_result = _validate_stamp(
        message.header.stamp,
        now_ros_ns,
        max_stamp_age_sec,
        future_tolerance_sec,
    )
    if stamp_result.state in (INVALID, STALE):
        return stamp_result

    scalar_values = (
        message.angle_min,
        message.angle_max,
        message.angle_increment,
        message.time_increment,
        message.scan_time,
        message.range_min,
        message.range_max,
    )
    problem = _finite(scalar_values, "scan_parameters")
    if problem:
        return ContractResult(INVALID, problem)

    if message.angle_increment <= 0.0:
        return ContractResult(INVALID, "angle_increment_not_positive")
    if message.angle_max <= message.angle_min:
        return ContractResult(INVALID, "angle_bounds_invalid")
    if message.range_min < 0.0 or message.range_max <= message.range_min:
        return ContractResult(INVALID, "range_bounds_invalid")
    if message.time_increment < 0.0 or message.scan_time < 0.0:
        return ContractResult(INVALID, "scan_timing_negative")
    if len(message.ranges) < 2:
        return ContractResult(INVALID, "scan_has_too_few_ranges")
    if message.intensities and len(message.intensities) != len(message.ranges):
        return ContractResult(INVALID, "intensity_length_mismatch")

    problem = _finite(message.intensities, "intensities")
    if problem:
        return ContractResult(INVALID, problem)

    for index, value in enumerate(message.ranges):
        value = float(value)
        if math.isnan(value) or value == -math.inf:
            return ContractResult(INVALID, f"ranges[{index}]_invalid")
        # Positive infinity is a valid no-return measurement in LaserScan.
        # Finite values outside range_min/range_max are ignored by consumers.
    return ContractResult(FRESH, "laser_scan_contract_valid", stamp_result.metrics)
