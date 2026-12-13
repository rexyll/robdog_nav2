#!/usr/bin/env python3
"""Validate PolygonStamped footprint messages without ROS dependencies."""

import math


class FootprintMessageValidator:
    """Validate frame, ROS timestamp ordering, and polygon geometry."""

    def __init__(
        self,
        expected_frame_id="odom",
        max_stamp_age_sec=0.5,
        max_future_skew_sec=0.05,
        min_points=6,
        min_area=1.0e-4,
    ):
        if not isinstance(expected_frame_id, str) or not expected_frame_id:
            raise ValueError("expected_frame_id must be a non-empty string")

        self._positive_finite(max_stamp_age_sec, "max_stamp_age_sec")
        self._nonnegative_finite(max_future_skew_sec, "max_future_skew_sec")
        self._positive_finite(min_area, "min_area")

        if isinstance(min_points, bool) or not isinstance(min_points, int):
            raise ValueError("min_points must be an integer")
        if min_points < 3:
            raise ValueError("min_points must be at least 3")

        self.expected_frame_id = expected_frame_id
        self.max_stamp_age_sec = float(max_stamp_age_sec)
        self.max_future_skew_sec = float(max_future_skew_sec)
        self.min_points = min_points
        self.min_area = float(min_area)
        self._last_accepted_stamp = None

    @staticmethod
    def _positive_finite(value, name):
        if isinstance(value, bool):
            raise ValueError(f"{name} must be finite and positive")
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{name} must be finite and positive")
        if not math.isfinite(value) or value <= 0.0:
            raise ValueError(f"{name} must be finite and positive")

    @staticmethod
    def _nonnegative_finite(value, name):
        if isinstance(value, bool):
            raise ValueError(f"{name} must be finite and nonnegative")
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{name} must be finite and nonnegative")
        if not math.isfinite(value) or value < 0.0:
            raise ValueError(f"{name} must be finite and nonnegative")

    @staticmethod
    def _finite_number(value):
        if isinstance(value, bool):
            return None
        try:
            result = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return result if math.isfinite(result) else None

    @classmethod
    def _stamp_to_sec(cls, stamp):
        try:
            sec = stamp.sec
            nanosec = stamp.nanosec
        except AttributeError:
            return None

        if isinstance(sec, bool) or not isinstance(sec, int):
            return None
        if isinstance(nanosec, bool) or not isinstance(nanosec, int):
            return None
        if sec < 0 or nanosec < 0 or nanosec >= 1_000_000_000:
            return None

        value = sec + nanosec / 1_000_000_000.0
        if not math.isfinite(value) or value <= 0.0:
            return None
        return value

    @staticmethod
    def _cross(a, b, c):
        return (
            (b[0] - a[0]) * (c[1] - a[1])
            - (b[1] - a[1]) * (c[0] - a[0])
        )

    @classmethod
    def _segments_intersect(cls, a, b, c, d, eps=1.0e-12):
        """Return true for proper crossings and non-adjacent touching."""
        o1 = cls._cross(a, b, c)
        o2 = cls._cross(a, b, d)
        o3 = cls._cross(c, d, a)
        o4 = cls._cross(c, d, b)

        def on_segment(p, q, r):
            return (
                min(p[0], r[0]) - eps <= q[0] <= max(p[0], r[0]) + eps
                and min(p[1], r[1]) - eps <= q[1] <= max(p[1], r[1]) + eps
            )

        if (
            ((o1 > eps and o2 < -eps) or (o1 < -eps and o2 > eps))
            and ((o3 > eps and o4 < -eps) or (o3 < -eps and o4 > eps))
        ):
            return True

        if abs(o1) <= eps and on_segment(a, c, b):
            return True
        if abs(o2) <= eps and on_segment(a, d, b):
            return True
        if abs(o3) <= eps and on_segment(c, a, d):
            return True
        if abs(o4) <= eps and on_segment(c, b, d):
            return True
        return False

    @classmethod
    def _validate_polygon(cls, polygon, min_points, min_area):
        try:
            points = polygon.points
        except AttributeError:
            return False, "missing_polygon_points"

        try:
            points = list(points)
        except TypeError:
            return False, "invalid_polygon_points"

        if len(points) < min_points:
            return False, "too_few_points"

        xy = []
        for point in points:
            try:
                x = cls._finite_number(point.x)
                y = cls._finite_number(point.y)
                z = cls._finite_number(point.z)
            except AttributeError:
                return False, "invalid_point_structure"

            if x is None or y is None or z is None:
                return False, "non_finite_coordinate"
            xy.append((x, y))

        count = len(xy)

        # Reject zero-length edges, including the closing edge.
        for i in range(count):
            a = xy[i]
            b = xy[(i + 1) % count]
            if math.hypot(b[0] - a[0], b[1] - a[1]) <= 1.0e-12:
                return False, "duplicate_adjacent_points"

        # Shoelace area; winding direction is intentionally unrestricted.
        twice_area = 0.0
        for i in range(count):
            x1, y1 = xy[i]
            x2, y2 = xy[(i + 1) % count]
            twice_area += x1 * y2 - x2 * y1

        area = abs(twice_area) * 0.5
        if not math.isfinite(area) or area < min_area:
            return False, "degenerate_polygon"

        # Compare only non-adjacent edges. Adjacent edges share endpoints.
        for i in range(count):
            a = xy[i]
            b = xy[(i + 1) % count]

            for j in range(i + 1, count):
                if j == i:
                    continue
                if j == (i + 1) % count:
                    continue
                if (j + 1) % count == i:
                    continue

                c = xy[j]
                d = xy[(j + 1) % count]
                if cls._segments_intersect(a, b, c, d):
                    return False, "self_intersecting_polygon"

        return True, "ok"

    def reset(self):
        """Reset accepted timestamp state, e.g. after an explicit clock reset."""
        self._last_accepted_stamp = None

    @property
    def last_accepted_stamp(self):
        return self._last_accepted_stamp

    def validate(self, msg, ros_now_sec):
        """Return (valid, reason); only accepted messages advance the stamp."""
        now = self._finite_number(ros_now_sec)
        if now is None or now < 0.0:
            return False, "invalid_ros_time"

        try:
            frame_id = msg.header.frame_id
            stamp = msg.header.stamp
            polygon = msg.polygon
        except AttributeError:
            return False, "invalid_message_structure"

        if frame_id != self.expected_frame_id:
            return False, "unexpected_frame_id"

        stamp_sec = self._stamp_to_sec(stamp)
        if stamp_sec is None:
            return False, "invalid_or_zero_stamp"

        age = now - stamp_sec
        if age > self.max_stamp_age_sec:
            return False, "stale_stamp"
        if age < -self.max_future_skew_sec:
            return False, "future_stamp"

        if (
            self._last_accepted_stamp is not None
            and stamp_sec <= self._last_accepted_stamp
        ):
            return False, "non_increasing_stamp"

        valid, reason = self._validate_polygon(
            polygon, self.min_points, self.min_area
        )
        if not valid:
            return False, reason

        self._last_accepted_stamp = stamp_sec
        return True, "ok"
