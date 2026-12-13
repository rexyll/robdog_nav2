from types import SimpleNamespace as NS

from footprint_message_validator import FootprintMessageValidator


def make_msg(points=None, stamp_sec=10, nanosec=0, frame_id="odom"):
    if points is None:
        points = [
            (-1.0, -0.2, 0.0),
            (-0.5, -0.3, 0.0),
            (0.5, -0.3, 0.0),
            (1.0, -0.2, 0.0),
            (1.0, 0.2, 0.0),
            (0.5, 0.3, 0.0),
            (-0.5, 0.3, 0.0),
            (-1.0, 0.2, 0.0),
        ]

    return NS(
        header=NS(
            frame_id=frame_id,
            stamp=NS(sec=stamp_sec, nanosec=nanosec),
        ),
        polygon=NS(
            points=[NS(x=x, y=y, z=z) for x, y, z in points]
        ),
    )


def test_valid_polygon_is_accepted():
    validator = FootprintMessageValidator()
    assert validator.validate(make_msg(), 10.1) == (True, "ok")
    assert validator.last_accepted_stamp == 10.0


def test_wrong_frame_is_rejected():
    validator = FootprintMessageValidator()
    valid, reason = validator.validate(make_msg(frame_id="base_link"), 10.1)
    assert not valid
    assert reason == "unexpected_frame_id"


def test_zero_stamp_is_rejected():
    validator = FootprintMessageValidator()
    valid, reason = validator.validate(make_msg(stamp_sec=0), 10.1)
    assert not valid
    assert reason == "invalid_or_zero_stamp"


def test_future_stamp_outside_tolerance_is_rejected():
    validator = FootprintMessageValidator()
    valid, reason = validator.validate(make_msg(stamp_sec=11), 10.0)
    assert not valid
    assert reason == "future_stamp"


def test_stamp_within_future_tolerance_is_accepted():
    validator = FootprintMessageValidator(max_future_skew_sec=0.05)
    valid, reason = validator.validate(
        make_msg(stamp_sec=10, nanosec=20_000_000), 10.0
    )
    assert valid
    assert reason == "ok"


def test_stale_stamp_is_rejected():
    validator = FootprintMessageValidator(max_stamp_age_sec=0.5)
    valid, reason = validator.validate(make_msg(stamp_sec=9), 10.0)
    assert not valid
    assert reason == "stale_stamp"


def test_repeated_stamp_is_rejected():
    validator = FootprintMessageValidator()
    assert validator.validate(make_msg(stamp_sec=10), 10.1)[0]
    valid, reason = validator.validate(make_msg(stamp_sec=10), 10.1)
    assert not valid
    assert reason == "non_increasing_stamp"


def test_backward_stamp_is_rejected():
    validator = FootprintMessageValidator()
    assert validator.validate(make_msg(stamp_sec=10), 10.1)[0]
    valid, reason = validator.validate(make_msg(stamp_sec=9, nanosec=900_000_000), 10.1)
    assert not valid
    assert reason == "non_increasing_stamp"


def test_invalid_message_does_not_advance_last_accepted_stamp():
    validator = FootprintMessageValidator()
    assert validator.validate(make_msg(stamp_sec=10), 10.1)[0]

    invalid = make_msg(stamp_sec=11, frame_id="wrong_frame")
    assert not validator.validate(invalid, 11.1)[0]
    assert validator.last_accepted_stamp == 10.0

    assert validator.validate(make_msg(stamp_sec=10, nanosec=100_000_000), 10.2)[0]


def test_too_few_points_are_rejected():
    points = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    validator = FootprintMessageValidator()
    valid, reason = validator.validate(make_msg(points=points), 10.1)
    assert not valid
    assert reason == "too_few_points"


def test_non_finite_coordinate_is_rejected():
    points = [
        (-1, -1, 0), (1, -1, 0), (1, 1, 0),
        (0, float("nan"), 0), (-1, 1, 0), (-0.5, 0, 0),
    ]
    validator = FootprintMessageValidator()
    valid, reason = validator.validate(make_msg(points=points), 10.1)
    assert not valid
    assert reason == "non_finite_coordinate"


def test_duplicate_adjacent_points_are_rejected():
    points = [
        (-1, -1, 0), (1, -1, 0), (1, -1, 0),
        (1, 1, 0), (-1, 1, 0), (-0.5, 0, 0),
    ]
    validator = FootprintMessageValidator()
    valid, reason = validator.validate(make_msg(points=points), 10.1)
    assert not valid
    assert reason == "duplicate_adjacent_points"


def test_degenerate_polygon_is_rejected():
    points = [
        (0, 0, 0), (1, 0, 0), (2, 0, 0),
        (3, 0, 0), (4, 0, 0), (5, 0, 0),
    ]
    validator = FootprintMessageValidator()
    valid, reason = validator.validate(make_msg(points=points), 10.1)
    assert not valid
    assert reason == "degenerate_polygon"


def test_self_intersecting_polygon_is_rejected():
    points = [
        (-1, -1, 0), (1, 1, 0), (1, -1, 0),
        (-1, 1, 0), (-0.5, 1.5, 0), (-1.5, 0, 0),
    ]
    validator = FootprintMessageValidator()
    valid, reason = validator.validate(make_msg(points=points), 10.1)
    assert not valid
    assert reason == "self_intersecting_polygon"


def test_clock_reset_can_be_handled_explicitly():
    validator = FootprintMessageValidator()
    assert validator.validate(make_msg(stamp_sec=100), 100.1)[0]

    validator.reset()

    assert validator.validate(make_msg(stamp_sec=5), 5.1)[0]


def test_invalid_ros_time_is_rejected():
    validator = FootprintMessageValidator()
    for now in (float("nan"), float("inf"), -1.0, True, None):
        valid, reason = validator.validate(make_msg(), now)
        assert not valid
        assert reason == "invalid_ros_time"
