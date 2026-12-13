import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from command_coordinator_core import CommandCoordinatorCore
from coordinator_protocol_core import CoordinatorProtocolCore


EPOCH = "command-coordinator-test-epoch"


def snapshot(
    action="none",
    goal_uuid="",
    phase="idle",
    cancel_requested=False,
    docking_feedback=None,
    **overrides,
):
    data = {
        "action_type": action,
        "goal_uuid": goal_uuid,
        "phase": phase,
        "cancel_requested": cancel_requested,
        "docking_feedback": docking_feedback,
    }
    data.update(overrides)
    return json.dumps(data)


def decode(core, now):
    return json.loads(core.protocol_message(now))


def authorized_message(core, now, source, action, goal):
    msg = decode(core, now)
    assert msg["authorized"] is True
    assert msg["source"] == source
    assert msg["action_type"] == action
    assert msg["goal_uuid"] == goal
    assert msg["phase"] == "executing"
    return msg


def test_first_message_is_canonical_idle_bootstrap():
    core = CommandCoordinatorCore(EPOCH)
    msg = decode(core, 0.0)

    assert msg == {
        "version": 1,
        "coordinator_epoch": EPOCH,
        "sequence": 0,
        "source": "none",
        "action_type": "none",
        "goal_uuid": "",
        "phase": "idle",
        "authorized": False,
    }


@pytest.mark.parametrize(
    "action",
    ["navigate_to_pose", "navigate_through_poses"],
)
def test_navigation_executing_authorizes_nav(action):
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot(action, "nav-goal-1", "executing"), 1.0
    )
    authorized_message(core, 1.1, "nav", action, "nav-goal-1")


@pytest.mark.parametrize("phase", ["reserved", "canceling"])
def test_navigation_non_executing_phase_does_not_authorize(phase):
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-goal-1", phase), 1.0
    )
    assert decode(core, 1.1)["authorized"] is False


def test_reserved_without_uuid_maps_to_canonical_idle():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot("dock_robot", "", "reserved"), 1.0
    )
    msg = decode(core, 1.1)
    assert msg["action_type"] == "none"
    assert msg["goal_uuid"] == ""
    assert msg["phase"] == "idle"
    assert msg["authorized"] is False


def test_cancel_requested_revokes_even_when_executing():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"), 1.0
    )
    assert decode(core, 1.1)["authorized"] is True

    assert core.update_gateway_snapshot(
        snapshot(
            "navigate_to_pose", "nav-1", "executing",
            cancel_requested=True,
        ),
        1.2,
    )
    assert decode(core, 1.3)["authorized"] is False


def test_dock_staging_feedback_authorizes_nav():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot(
            "dock_robot", "dock-1", "executing",
            docking_feedback={"state": 1, "num_retries": 0},
        ),
        1.0,
    )
    authorized_message(core, 1.1, "nav", "dock_robot", "dock-1")


def test_dock_first_perception_is_not_authorized():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot(
            "dock_robot", "dock-1", "executing",
            docking_feedback={"state": 2, "num_retries": 0},
        ),
        1.0,
    )
    assert decode(core, 1.1)["authorized"] is False


def test_dock_retry_perception_authorizes_docking():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot(
            "dock_robot", "dock-1", "executing",
            docking_feedback={"state": 2, "num_retries": 1},
        ),
        1.0,
    )
    authorized_message(core, 1.1, "docking", "dock_robot", "dock-1")


def test_dock_controlling_authorizes_docking():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot(
            "dock_robot", "dock-1", "executing",
            docking_feedback={"state": 3, "num_retries": 0},
        ),
        1.0,
    )
    authorized_message(core, 1.1, "docking", "dock_robot", "dock-1")


@pytest.mark.parametrize("state", [0, 4, 5, 999])
def test_non_motion_dock_feedback_revokes(state):
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot(
            "dock_robot", "dock-1", "executing",
            docking_feedback={"state": state, "num_retries": 0},
        ),
        1.0,
    )
    assert decode(core, 1.1)["authorized"] is False


def test_missing_dock_feedback_does_not_retain_previous_authority():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot(
            "dock_robot", "dock-1", "executing",
            docking_feedback={"state": 3, "num_retries": 0},
        ),
        1.0,
    )
    assert decode(core, 1.1)["authorized"] is True

    assert core.update_gateway_snapshot(
        snapshot("dock_robot", "dock-1", "executing"), 1.2
    )
    assert decode(core, 1.3)["authorized"] is False


def test_feedback_for_new_uuid_cannot_reuse_old_goal():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot(
            "dock_robot", "dock-old", "executing",
            docking_feedback={"state": 3, "num_retries": 0},
        ),
        1.0,
    )
    assert decode(core, 1.1)["authorized"] is True

    assert core.update_gateway_snapshot(
        snapshot(
            "dock_robot", "dock-new", "executing",
            docking_feedback={"state": 1, "num_retries": 0},
        ),
        1.2,
    )
    msg = decode(core, 1.3)
    assert msg["goal_uuid"] == "dock-new"
    assert msg["source"] == "nav"


def test_undock_executing_authorizes_docking():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot("undock_robot", "undock-1", "executing"), 1.0
    )
    authorized_message(core, 1.1, "docking", "undock_robot", "undock-1")


def test_idle_snapshot_revokes():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"), 1.0
    )
    assert decode(core, 1.1)["authorized"] is True

    assert core.update_gateway_snapshot(snapshot(), 1.2)
    assert decode(core, 1.3)["authorized"] is False


def test_gateway_timeout_revokes_authority():
    core = CommandCoordinatorCore(EPOCH, gateway_timeout_sec=0.35)
    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"), 1.0
    )
    assert decode(core, 1.2)["authorized"] is True
    assert decode(core, 1.36)["authorized"] is False
    assert core.last_error == "gateway_timeout"


def test_exact_timeout_boundary_is_still_fresh():
    core = CommandCoordinatorCore(EPOCH, gateway_timeout_sec=0.5)
    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"), 1.0
    )
    assert decode(core, 1.5)["authorized"] is True


@pytest.mark.parametrize(
    "payload",
    [
        "{bad-json",
        "[]",
        "{}",
        snapshot("unknown_action", "goal", "executing"),
        snapshot("navigate_to_pose", "", "executing"),
        snapshot("navigate_to_pose", "goal", "unknown"),
        snapshot(
            "navigate_to_pose", "goal", "executing",
            cancel_requested=1,
        ),
        snapshot(
            "dock_robot", "dock-1", "executing",
            docking_feedback={"state": True, "num_retries": 0},
        ),
        snapshot(
            "dock_robot", "dock-1", "executing",
            docking_feedback={"state": 3, "num_retries": -1},
        ),
        snapshot(
            "undock_robot", "undock-1", "executing",
            docking_feedback={"state": 3, "num_retries": 0},
        ),
    ],
)
def test_invalid_snapshot_fails_closed(payload):
    core = CommandCoordinatorCore(EPOCH)
    assert not core.update_gateway_snapshot(payload, 1.0)
    assert decode(core, 1.1)["authorized"] is False


def test_invalid_snapshot_does_not_refresh_gateway_lease():
    core = CommandCoordinatorCore(EPOCH, gateway_timeout_sec=0.35)
    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"), 1.0
    )
    assert not core.update_gateway_snapshot("{invalid", 1.2)
    assert decode(core, 1.21)["authorized"] is False


def test_time_moving_backwards_revokes():
    core = CommandCoordinatorCore(EPOCH)
    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"), 2.0
    )
    assert not core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"), 1.9
    )
    assert decode(core, 2.1)["authorized"] is False


def test_protocol_sequence_strictly_increases_and_bootstraps():
    core = CommandCoordinatorCore(EPOCH)
    receiver = CoordinatorProtocolCore()

    first = core.protocol_message(0.0)
    second = core.protocol_message(0.01)

    assert receiver.accept(first)[0]
    assert receiver.accept(second)[0]
    assert receiver.last_sequence == 1


def test_protocol_receiver_accepts_generated_navigation_authority():
    core = CommandCoordinatorCore(EPOCH)
    receiver = CoordinatorProtocolCore()

    assert receiver.accept(core.protocol_message(0.0))[0]
    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"), 1.0
    )
    accepted, source, reason = receiver.accept(core.protocol_message(1.1))
    assert accepted
    assert source == "nav"
    assert reason == "accepted"


def test_invalid_epoch_rejected():
    with pytest.raises(ValueError):
        CommandCoordinatorCore("")


def test_invalid_timeout_rejected():
    with pytest.raises(ValueError):
        CommandCoordinatorCore(EPOCH, gateway_timeout_sec=0)

@pytest.mark.parametrize(
    "timeout",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_non_finite_gateway_timeout_rejected(timeout):
    with pytest.raises(ValueError):
        CommandCoordinatorCore(
            EPOCH,
            gateway_timeout_sec=timeout,
        )


@pytest.mark.parametrize(
    "now",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_non_finite_snapshot_time_revokes_authority(now):
    core = CommandCoordinatorCore(EPOCH)

    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"),
        1.0,
    )
    assert decode(core, 1.1)["authorized"] is True

    assert not core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"),
        now,
    )

    assert core.last_error == "invalid_time"
    assert decode(core, 1.2)["authorized"] is False


@pytest.mark.parametrize(
    "now",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_non_finite_tick_time_revokes_authority(now):
    core = CommandCoordinatorCore(EPOCH)

    assert core.update_gateway_snapshot(
        snapshot("navigate_to_pose", "nav-1", "executing"),
        1.0,
    )
    assert decode(core, 1.1)["authorized"] is True

    assert core.tick(now) is False

    assert core.last_error == "invalid_time"
    assert decode(core, 1.2)["authorized"] is False