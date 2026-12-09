import pytest

from action_gateway_core import ActionGatewayCore, OperationSnapshot


@pytest.fixture
def core():
    return ActionGatewayCore()


@pytest.mark.parametrize("action_type", sorted(ActionGatewayCore.ACTION_TYPES))
def test_reserve_supported_action_types(core, action_type):
    assert core.reserve(action_type, "reservation-1")
    assert core.active_operation() == OperationSnapshot(
        action_type=action_type,
        reservation_id="reservation-1",
        goal_uuid=None,
        phase="reserved",
        cancel_requested=False,
    )


def test_initial_state_is_idle(core):
    assert core.active_operation() is None


def test_rejects_concurrent_operation(core):
    assert core.reserve("navigate_to_pose", "reservation-1")
    assert not core.reserve("dock_robot", "reservation-2")

    active = core.active_operation()
    assert active.reservation_id == "reservation-1"
    assert active.action_type == "navigate_to_pose"


def test_duplicate_reservation_is_rejected(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert not core.reserve("dock_robot", "reservation-1")


def test_bind_goal(core):
    assert core.reserve("navigate_to_pose", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")

    active = core.active_operation()
    assert active.reservation_id == "reservation-1"
    assert active.goal_uuid == "goal-1"


def test_bind_goal_is_idempotent_for_same_uuid(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")
    assert core.bind_goal("reservation-1", "goal-1")


def test_bind_goal_rejects_different_uuid(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")
    assert not core.bind_goal("reservation-1", "goal-2")


def test_wrong_reservation_cannot_bind_goal(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert not core.bind_goal("reservation-other", "goal-1")
    assert core.active_operation().goal_uuid is None


def test_mark_executing_requires_bound_goal(core):
    assert core.reserve("navigate_to_pose", "reservation-1")
    assert not core.mark_executing("goal-1")


def test_mark_executing(core):
    assert core.reserve("navigate_through_poses", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")
    assert core.mark_executing("goal-1")

    active = core.active_operation()
    assert active.phase == "executing"
    assert not active.cancel_requested


def test_cancel_before_execution_is_preserved(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")
    assert core.request_cancel("goal-1")
    assert core.mark_executing("goal-1")

    active = core.active_operation()
    assert active.phase == "canceling"
    assert active.cancel_requested


def test_cancel_during_execution(core):
    assert core.reserve("undock_robot", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")
    assert core.mark_executing("goal-1")
    assert core.request_cancel("goal-1")

    active = core.active_operation()
    assert active.phase == "canceling"
    assert active.cancel_requested


def test_wrong_uuid_cannot_change_active_operation(core):
    assert core.reserve("navigate_to_pose", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")

    assert not core.mark_executing("goal-other")
    assert not core.request_cancel("goal-other")
    assert not core.finish("goal-other")

    assert core.active_operation().goal_uuid == "goal-1"


def test_finish_releases_slot(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")
    assert core.mark_executing("goal-1")
    assert core.finish("goal-1")

    assert core.active_operation() is None
    assert core.reserve("navigate_to_pose", "reservation-2")


def test_stale_finish_does_not_release_new_operation(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert core.bind_goal("reservation-1", "goal-1")
    assert core.finish("goal-1")

    assert core.reserve("undock_robot", "reservation-2")
    assert core.bind_goal("reservation-2", "goal-2")

    assert not core.finish("goal-1")
    assert core.active_operation().goal_uuid == "goal-2"


def test_release_reservation(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert core.release_reservation("reservation-1")
    assert core.active_operation() is None


def test_wrong_reservation_cannot_release_slot(core):
    assert core.reserve("dock_robot", "reservation-1")
    assert not core.release_reservation("reservation-other")
    assert core.active_operation().reservation_id == "reservation-1"


def test_reset_clears_active_operation(core):
    assert core.reserve("navigate_to_pose", "reservation-1")
    core.reset()

    assert core.active_operation() is None
    assert core.reserve("dock_robot", "reservation-2")


@pytest.mark.parametrize("action_type", [
    "",
    "navigate",
    "follow_waypoints",
    None,
])
def test_invalid_action_type_raises(core, action_type):
    with pytest.raises(ValueError):
        core.reserve(action_type, "reservation-1")


@pytest.mark.parametrize("reservation_id", ["", "  ", None])
def test_invalid_reservation_id_raises(core, reservation_id):
    with pytest.raises(ValueError):
        core.reserve("navigate_to_pose", reservation_id)


@pytest.mark.parametrize("goal_uuid", ["", "  ", None])
def test_invalid_goal_uuid_raises(core, goal_uuid):
    with pytest.raises(ValueError):
        core.bind_goal("reservation-1", goal_uuid)
