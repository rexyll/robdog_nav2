import pytest

from docking_coordinator_core import (
    DockFeedbackState,
    DockingCoordinatorCore,
    GoalStatus,
)


@pytest.fixture
def core():
    return DockingCoordinatorCore()


def start_dock(core, uuid="dock-1"):
    assert core.begin_goal(core.ACTION_DOCK, uuid)
    assert core.update_goal_status(uuid, GoalStatus.EXECUTING)
    return uuid


def test_no_goal_is_none(core):
    assert core.desired_source() == "none"


def test_accepted_goal_does_not_authorize(core):
    assert core.begin_goal(core.ACTION_DOCK, "dock-1")
    assert core.desired_source() == "none"


def test_dock_without_feedback_does_not_authorize(core):
    start_dock(core)
    assert core.desired_source() == "none"


def test_staging_feedback_selects_nav(core):
    uuid = start_dock(core)
    assert core.update_feedback(
        uuid, DockFeedbackState.NAV_TO_STAGING_POSE, 0
    )
    assert core.desired_source() == "nav"


def test_first_perception_is_none(core):
    uuid = start_dock(core)
    assert core.update_feedback(
        uuid, DockFeedbackState.INITIAL_PERCEPTION, 0
    )
    assert core.desired_source() == "none"


def test_retry_perception_selects_docking(core):
    uuid = start_dock(core)
    assert core.update_feedback(
        uuid, DockFeedbackState.INITIAL_PERCEPTION, 1
    )
    assert core.desired_source() == "docking"


def test_multiple_retries_still_select_docking(core):
    uuid = start_dock(core)
    assert core.update_feedback(
        uuid, DockFeedbackState.INITIAL_PERCEPTION, 3
    )
    assert core.desired_source() == "docking"


def test_controlling_selects_docking(core):
    uuid = start_dock(core)
    assert core.update_feedback(
        uuid, DockFeedbackState.CONTROLLING, 0
    )
    assert core.desired_source() == "docking"


@pytest.mark.parametrize(
    "state",
    [
        DockFeedbackState.NONE,
        DockFeedbackState.WAIT_FOR_CHARGE,
        DockFeedbackState.RETRY,
        999,
    ],
)
def test_non_motion_or_unknown_feedback_fails_closed(core, state):
    uuid = start_dock(core)
    assert core.update_feedback(uuid, state, 0)
    assert core.desired_source() == "none"


def test_feedback_for_wrong_uuid_is_ignored(core):
    uuid = start_dock(core)
    assert not core.update_feedback(
        "another-goal", DockFeedbackState.CONTROLLING, 0
    )
    assert core.desired_source() == "none"
    assert core.update_feedback(
        uuid, DockFeedbackState.NAV_TO_STAGING_POSE, 0
    )
    assert core.desired_source() == "nav"


def test_status_canceling_revokes_authorization(core):
    uuid = start_dock(core)
    assert core.update_feedback(
        uuid, DockFeedbackState.CONTROLLING, 0
    )
    assert core.desired_source() == "docking"

    assert core.update_goal_status(uuid, GoalStatus.CANCELING)
    assert core.desired_source() == "none"


@pytest.mark.parametrize(
    "terminal",
    [
        GoalStatus.SUCCEEDED,
        GoalStatus.CANCELED,
        GoalStatus.ABORTED,
    ],
)
def test_terminal_status_removes_goal(core, terminal):
    uuid = start_dock(core)
    core.update_feedback(uuid, DockFeedbackState.CONTROLLING, 0)
    assert core.desired_source() == "docking"

    assert core.update_goal_status(uuid, terminal)
    assert core.desired_source() == "none"
    assert core.active_goal_count == 0


def test_unknown_status_fails_closed(core):
    uuid = start_dock(core)
    core.update_feedback(uuid, DockFeedbackState.CONTROLLING, 0)

    assert not core.update_goal_status(uuid, GoalStatus.UNKNOWN)
    assert core.desired_source() == "none"


def test_undock_executing_selects_docking(core):
    assert core.begin_goal(core.ACTION_UNDOCK, "undock-1")
    assert core.desired_source() == "none"

    assert core.update_goal_status("undock-1", GoalStatus.EXECUTING)
    assert core.desired_source() == "docking"


def test_undock_does_not_accept_dock_feedback(core):
    assert core.begin_goal(core.ACTION_UNDOCK, "undock-1")
    assert not core.update_feedback(
        "undock-1", DockFeedbackState.CONTROLLING, 0
    )
    assert core.desired_source() == "none"


def test_overlapping_goals_latch_conflict(core):
    first = start_dock(core, "dock-1")
    core.update_feedback(first, DockFeedbackState.CONTROLLING, 0)
    assert core.desired_source() == "docking"

    assert core.begin_goal(core.ACTION_UNDOCK, "undock-1")
    assert core.conflict_latched
    assert core.desired_source() == "none"

    # Finishing only one of the two goals does not clear the conflict.
    assert core.update_goal_status("undock-1", GoalStatus.ABORTED)
    assert core.conflict_latched
    assert core.desired_source() == "none"

    # Conflict is cleared only after all active goals have ended.
    assert core.update_goal_status(first, GoalStatus.CANCELED)
    assert not core.conflict_latched
    assert core.desired_source() == "none"


def test_conflict_cannot_be_bypassed_by_new_feedback(core):
    first = start_dock(core, "dock-1")
    assert core.begin_goal(core.ACTION_UNDOCK, "undock-1")

    core.update_goal_status(first, GoalStatus.EXECUTING)
    core.update_feedback(first, DockFeedbackState.CONTROLLING, 0)
    core.update_goal_status("undock-1", GoalStatus.EXECUTING)

    assert core.desired_source() == "none"


def test_duplicate_uuid_rejected(core):
    assert core.begin_goal(core.ACTION_DOCK, "dock-1")
    assert not core.begin_goal(core.ACTION_UNDOCK, "dock-1")
    assert core.active_goal_count == 1


@pytest.mark.parametrize(
    "state,retries",
    [
        (True, 0),
        (DockFeedbackState.CONTROLLING, True),
        (DockFeedbackState.CONTROLLING, -1),
        ("3", 0),
    ],
)
def test_invalid_feedback_fails_closed(core, state, retries):
    uuid = start_dock(core)
    assert not core.update_feedback(uuid, state, retries)
    assert core.desired_source() == "none"


def test_feedback_before_executing_is_stored_but_not_authorized(core):
    assert core.begin_goal(core.ACTION_DOCK, "dock-1")
    assert core.update_feedback(
        "dock-1", DockFeedbackState.CONTROLLING, 0
    )
    assert core.desired_source() == "none"

    assert core.update_goal_status("dock-1", GoalStatus.EXECUTING)
    assert core.desired_source() == "docking"


def test_end_goal_removes_only_matching_uuid(core):
    uuid = start_dock(core)
    core.update_feedback(uuid, DockFeedbackState.CONTROLLING, 0)

    assert not core.end_goal("wrong-uuid")
    assert core.desired_source() == "docking"

    assert core.end_goal(uuid)
    assert core.desired_source() == "none"


def test_reset_clears_all_state(core):
    uuid = start_dock(core)
    core.update_feedback(uuid, DockFeedbackState.CONTROLLING, 0)
    assert core.desired_source() == "docking"

    core.reset()
    assert core.desired_source() == "none"
    assert core.active_goal_count == 0
    assert not core.conflict_latched
