import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from coordinator_protocol_core import CoordinatorProtocolCore, PROTOCOL_VERSION


EPOCH_A = "coordinator-boot-a"
EPOCH_B = "coordinator-boot-b"


def message(**overrides):
    data = {
        "version": PROTOCOL_VERSION,
        "coordinator_epoch": EPOCH_A,
        "sequence": 0,
        "source": "none",
        "action_type": "none",
        "goal_uuid": "",
        "phase": "idle",
        "authorized": False,
    }
    data.update(overrides)
    return json.dumps(data)


def bootstrap(core, epoch=EPOCH_A):
    accepted, source, reason = core.accept(message(coordinator_epoch=epoch))
    assert accepted and source == "none"
    assert reason in ("epoch_bootstrapped", "epoch_switched")


def test_requires_non_authorizing_epoch_bootstrap():
    core = CoordinatorProtocolCore()
    accepted, source, reason = core.accept(message(
        source="nav", action_type="navigate_to_pose",
        goal_uuid="goal-1", phase="executing", authorized=True,
    ))
    assert not accepted and source == "none"
    assert reason == "epoch_requires_idle_bootstrap"


@pytest.mark.parametrize("action,source", [
    ("navigate_to_pose", "nav"),
    ("navigate_through_poses", "nav"),
    ("dock_robot", "nav"),
    ("dock_robot", "docking"),
    ("undock_robot", "docking"),
])
def test_valid_authority_for_action_family(action, source):
    core = CoordinatorProtocolCore()
    bootstrap(core)
    accepted, selected, reason = core.accept(message(
        sequence=1, source=source, action_type=action,
        goal_uuid="goal-uuid-1", phase="executing", authorized=True,
    ))
    assert accepted and selected == source and reason == "accepted"


def test_valid_revocation_clears_source():
    core = CoordinatorProtocolCore()
    bootstrap(core)
    core.accept(message(
        sequence=1, source="nav", action_type="navigate_to_pose",
        goal_uuid="goal-1", phase="executing", authorized=True,
    ))
    accepted, source, _ = core.accept(message(
        sequence=2, source="none", action_type="navigate_to_pose",
        goal_uuid="goal-1", phase="canceling", authorized=False,
    ))
    assert accepted and source == "none"
    assert core.active_source == "none"


@pytest.mark.parametrize("overrides,reason", [
    ({"version": 2}, "unsupported_version"),
    ({"sequence": True}, "invalid_sequence"),
    ({"sequence": -1}, "invalid_sequence"),
    ({"coordinator_epoch": ""}, "invalid_epoch"),
    ({"source": "teleop"}, "invalid_source"),
    ({"source": []}, "invalid_source"),
    ({"action_type": []}, "invalid_action_type"),
    ({"phase": []}, "invalid_phase"),
    ({"phase": "unknown"}, "invalid_phase"),
    ({"authorized": 1}, "invalid_authorized"),
])
def test_invalid_fields_fail_closed(overrides, reason):
    core = CoordinatorProtocolCore()
    bootstrap(core)
    core.accept(message(
        sequence=1, source="nav", action_type="navigate_to_pose",
        goal_uuid="goal-1", phase="executing", authorized=True,
    ))
    invalid_fields = {"sequence": 2}
    invalid_fields.update(overrides)
    accepted, source, actual_reason = core.accept(message(**invalid_fields))
    assert not accepted and source == "none"
    assert actual_reason == reason
    assert core.active_source == "none"


@pytest.mark.parametrize("action,source", [
    ("navigate_to_pose", "docking"),
    ("undock_robot", "nav"),
])
def test_action_source_mismatch_rejected(action, source):
    core = CoordinatorProtocolCore()
    bootstrap(core)
    accepted, selected, reason = core.accept(message(
        sequence=1, source=source, action_type=action,
        goal_uuid="goal-1", phase="executing", authorized=True,
    ))
    assert not accepted and selected == "none"
    assert reason in ("navigation_source_mismatch", "docking_source_mismatch")


@pytest.mark.parametrize("phase", ["reserved", "canceling", "idle"])
def test_authorized_non_executing_phase_rejected(phase):
    core = CoordinatorProtocolCore()
    bootstrap(core)
    accepted, _, reason = core.accept(message(
        sequence=1, source="nav", action_type="navigate_to_pose",
        goal_uuid="goal-1", phase=phase, authorized=True,
    ))
    assert not accepted and reason == "authorized_non_executing_phase"


def test_duplicate_and_out_of_order_sequence_rejected():
    core = CoordinatorProtocolCore()
    bootstrap(core)
    authorized = message(
        sequence=4, source="nav", action_type="navigate_to_pose",
        goal_uuid="goal-1", phase="executing", authorized=True,
    )
    assert core.accept(authorized)[:2] == (True, "nav")
    assert core.accept(authorized) == (False, "none", "non_increasing_sequence")
    assert core.active_source == "none"


def test_delayed_message_from_retired_epoch_rejected():
    core = CoordinatorProtocolCore()
    bootstrap(core, EPOCH_A)
    accepted, source, _ = core.accept(message(
        coordinator_epoch=EPOCH_A, sequence=1,
        source="nav", action_type="navigate_to_pose",
        goal_uuid="goal-a", phase="executing", authorized=True,
    ))
    assert accepted and source == "nav"

    accepted, source, reason = core.accept(message(coordinator_epoch=EPOCH_B))
    assert accepted and source == "none" and reason == "epoch_switched"

    accepted, source, reason = core.accept(message(
        coordinator_epoch=EPOCH_A, sequence=2,
        source="nav", action_type="navigate_to_pose",
        goal_uuid="old-goal", phase="executing", authorized=True,
    ))
    assert not accepted and source == "none"
    assert reason == "retired_epoch"


def test_new_epoch_cannot_authorize_before_idle_bootstrap():
    core = CoordinatorProtocolCore()
    bootstrap(core)
    accepted, source, reason = core.accept(message(
        coordinator_epoch=EPOCH_B, sequence=1,
        source="nav", action_type="navigate_to_pose",
        goal_uuid="goal-b", phase="executing", authorized=True,
    ))
    assert not accepted and source == "none"
    assert reason == "new_epoch_requires_idle_bootstrap"


@pytest.mark.parametrize("payload", ["", "{", "[]", "null", "1"])
def test_malformed_payload_fails_closed(payload):
    core = CoordinatorProtocolCore()
    bootstrap(core)
    core.accept(message(
        sequence=1, source="nav", action_type="navigate_to_pose",
        goal_uuid="goal-1", phase="executing", authorized=True,
    ))
    accepted, source, _ = core.accept(payload)
    assert not accepted and source == "none"
    assert core.active_source == "none"


def test_extra_or_missing_fields_rejected():
    core = CoordinatorProtocolCore()
    bootstrap(core)
    data = json.loads(message(sequence=1))
    data["extra"] = "not-allowed"
    assert core.accept(json.dumps(data))[0] is False
    data.pop("extra")
    data.pop("goal_uuid")
    assert core.accept(json.dumps(data))[0] is False


def test_non_string_payload_rejected():
    core = CoordinatorProtocolCore()
    accepted, source, reason = core.accept(None)
    assert not accepted and source == "none"
    assert reason == "payload_not_string"
