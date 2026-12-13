import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from cmd_vel_protocol_authority_core import (
    CmdVelProtocolAuthorityCore,
)
from cmd_vel_arbiter_core import ZERO_TWIST


NAV = (0.2, 0.0, 0.0, 0.0, 0.0, 0.1)
DOCKING = (0.05, 0.0, 0.0, 0.0, 0.0, -0.1)

EPOCH_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
EPOCH_B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
GOAL = "11111111-1111-4111-8111-111111111111"


def make_core():
    return CmdVelProtocolAuthorityCore(
        input_timeout_sec=0.25,
        lease_timeout_sec=0.5,
    )


def message(
    sequence,
    source="none",
    action_type="none",
    goal_uuid="",
    phase="idle",
    authorized=False,
    epoch=EPOCH_A,
):
    return json.dumps({
        "version": 1,
        "coordinator_epoch": epoch,
        "sequence": sequence,
        "source": source,
        "action_type": action_type,
        "goal_uuid": goal_uuid,
        "phase": phase,
        "authorized": authorized,
    })


def bootstrap(core, now=1.0, epoch=EPOCH_A):
    return core.accept_protocol(
        message(0, epoch=epoch),
        now,
    )


def nav_message(sequence, epoch=EPOCH_A):
    return message(
        sequence,
        source="nav",
        action_type="navigate_to_pose",
        goal_uuid=GOAL,
        phase="executing",
        authorized=True,
        epoch=epoch,
    )


def docking_message(sequence, epoch=EPOCH_A):
    return message(
        sequence,
        source="docking",
        action_type="undock_robot",
        goal_uuid=GOAL,
        phase="executing",
        authorized=True,
        epoch=epoch,
    )


def test_initial_state_is_locked():
    core = make_core()

    assert core.active_source == "none"
    assert core.output(1.0) == ZERO_TWIST


def test_authorized_message_requires_idle_bootstrap():
    core = make_core()

    accepted, source, reason = core.accept_protocol(
        nav_message(1),
        1.0,
    )

    assert accepted is False
    assert source == "none"
    assert reason == "epoch_requires_idle_bootstrap"
    assert core.active_source == "none"


def test_idle_bootstrap_establishes_session_without_authority():
    core = make_core()

    accepted, source, reason = bootstrap(core)

    assert accepted is True
    assert source == "none"
    assert reason == "epoch_bootstrapped"
    assert core.coordinator_epoch == EPOCH_A
    assert core.last_sequence == 0
    assert core.active_source == "none"
    assert core.output(1.0) == ZERO_TWIST


def test_nav_protocol_grants_nav_authority():
    core = make_core()
    assert bootstrap(core)[0]

    accepted, source, reason = core.accept_protocol(
        nav_message(1),
        1.01,
    )

    assert accepted is True
    assert source == "nav"
    assert reason == "accepted"
    assert core.active_source == "nav"


def test_nav_command_flows_only_after_protocol_authorization():
    core = make_core()
    assert bootstrap(core)[0]

    core.update_command("nav", NAV, 1.01)
    assert core.output(1.02) == ZERO_TWIST

    assert core.accept_protocol(nav_message(1), 1.03)[0]

    # A new command is required after source activation.
    assert core.output(1.03) == ZERO_TWIST

    core.update_command("nav", NAV, 1.04)
    assert core.output(1.05) == NAV


def test_docking_protocol_grants_docking_authority():
    core = make_core()
    assert bootstrap(core)[0]

    accepted, source, _ = core.accept_protocol(
        docking_message(1),
        1.01,
    )

    assert accepted is True
    assert source == "docking"
    assert core.active_source == "docking"

    core.update_command("docking", DOCKING, 1.02)
    assert core.output(1.03) == DOCKING


def test_valid_revocation_clears_authority_and_velocity_cache():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)
    assert core.output(1.03) == NAV

    revoked = message(
        2,
        source="none",
        action_type="navigate_to_pose",
        goal_uuid=GOAL,
        phase="canceling",
        authorized=False,
    )

    accepted, source, _ = core.accept_protocol(revoked, 1.04)

    assert accepted is True
    assert source == "none"
    assert core.active_source == "none"
    assert core.output(1.04) == ZERO_TWIST


def test_malformed_json_revokes_existing_authority():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)

    accepted, source, reason = core.accept_protocol(
        "{invalid-json",
        1.03,
    )

    assert accepted is False
    assert source == "none"
    assert reason == "invalid_json"
    assert core.active_source == "none"
    assert core.output(1.03) == ZERO_TWIST


def test_duplicate_sequence_revokes_authority():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)

    accepted, source, reason = core.accept_protocol(
        nav_message(1),
        1.03,
    )

    assert accepted is False
    assert source == "none"
    assert reason == "non_increasing_sequence"
    assert core.active_source == "none"
    assert core.output(1.03) == ZERO_TWIST


def test_lease_expiry_revokes_protocol_and_authority():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)
    assert core.output(1.03) == NAV

    status = core.status(1.510001)

    assert status["lease_fresh"] is False
    assert core.active_source == "none"
    assert core.protocol_source == "none"
    assert core.output(1.510001) == ZERO_TWIST


def test_reauthorization_after_lease_expiry_has_empty_cache():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)
    assert core.output(1.03) == NAV

    core.status(1.6)
    assert core.active_source == "none"

    assert core.accept_protocol(nav_message(2), 1.61)[0]
    assert core.active_source == "nav"
    assert core.output(1.61) == ZERO_TWIST


def test_source_transition_clears_old_velocity_command():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)
    assert core.output(1.03) == NAV

    assert core.accept_protocol(docking_message(2), 1.04)[0]
    assert core.active_source == "docking"
    assert core.output(1.04) == ZERO_TWIST

    core.update_command("docking", DOCKING, 1.05)
    assert core.output(1.06) == DOCKING


def test_new_epoch_requires_idle_bootstrap():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    accepted, source, reason = core.accept_protocol(
        nav_message(0, epoch=EPOCH_B),
        1.02,
    )

    assert accepted is False
    assert source == "none"
    assert reason == "new_epoch_requires_idle_bootstrap"
    assert core.active_source == "none"


def test_new_epoch_bootstrap_retires_old_epoch():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    assert core.accept_protocol(
        message(0, epoch=EPOCH_B),
        1.02,
    )[0]

    assert core.active_source == "none"
    assert core.coordinator_epoch == EPOCH_B

    assert core.accept_protocol(
        nav_message(1, epoch=EPOCH_B),
        1.03,
    )[0]

    accepted, source, reason = core.accept_protocol(
        nav_message(2, epoch=EPOCH_A),
        1.04,
    )

    assert accepted is False
    assert source == "none"
    assert reason == "retired_epoch"
    assert core.active_source == "none"


def test_explicit_revoke_preserves_replay_protection_state():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    old_epoch = core.coordinator_epoch
    old_sequence = core.last_sequence

    core.revoke()

    assert core.active_source == "none"
    assert core.protocol_source == "none"
    assert core.coordinator_epoch == old_epoch
    assert core.last_sequence == old_sequence

    # A newer valid message can recover; the old sequence cannot.
    assert core.accept_protocol(nav_message(1), 1.02)[0] is False
    assert core.accept_protocol(nav_message(2), 1.03)[0]


def test_same_operation_heartbeat_preserves_fresh_command():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)
    assert core.output(1.03) == NAV

    # Same epoch, source, action and goal: ordinary heartbeat.
    assert core.accept_protocol(nav_message(2), 1.04)[0]

    assert core.active_source == "nav"
    assert core.output(1.05) == NAV


def test_same_source_new_goal_clears_old_command():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)
    assert core.output(1.03) == NAV

    new_goal = message(
        2,
        source="nav",
        action_type="navigate_to_pose",
        goal_uuid="22222222-2222-4222-8222-222222222222",
        phase="executing",
        authorized=True,
    )

    assert core.accept_protocol(new_goal, 1.04)[0]
    assert core.active_source == "nav"

    # Old goal's command must not survive the identity transition.
    assert core.output(1.04) == ZERO_TWIST

    # A fresh command for the new goal can be accepted.
    core.update_command("nav", NAV, 1.05)
    assert core.output(1.06) == NAV


def test_same_source_new_action_clears_old_command():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    core.update_command("nav", NAV, 1.02)
    assert core.output(1.03) == NAV

    new_action = message(
        2,
        source="nav",
        action_type="navigate_through_poses",
        goal_uuid=GOAL,
        phase="executing",
        authorized=True,
    )

    assert core.accept_protocol(new_action, 1.04)[0]
    assert core.active_source == "nav"
    assert core.output(1.04) == ZERO_TWIST


def test_explicit_revoke_clears_operation_identity():
    core = make_core()
    assert bootstrap(core)[0]
    assert core.accept_protocol(nav_message(1), 1.01)[0]

    assert core.active_operation_identity is not None

    core.revoke()

    assert core.active_operation_identity is None
    assert core.active_source == "none"
