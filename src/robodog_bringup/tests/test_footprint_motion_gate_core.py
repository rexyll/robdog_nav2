import json
import sys
from pathlib import Path

import pytest

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from cmd_vel_arbiter_core import ZERO_TWIST
from cmd_vel_protocol_authority_core import CmdVelProtocolAuthorityCore
from footprint_motion_gate_core import FootprintMotionGateCore


EPOCH = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
GOAL = "11111111-1111-4111-8111-111111111111"

NAV = (0.2, 0.0, 0.0, 0.0, 0.0, 0.1)
DOCKING = (0.05, 0.0, 0.0, 0.0, 0.0, -0.1)


def make_gate():
    authority = CmdVelProtocolAuthorityCore(
        input_timeout_sec=0.25,
        lease_timeout_sec=0.5,
    )
    return FootprintMotionGateCore(authority)


def message(
    sequence,
    source="none",
    action_type="none",
    goal_uuid="",
    phase="idle",
    authorized=False,
):
    return json.dumps({
        "version": 1,
        "coordinator_epoch": EPOCH,
        "sequence": sequence,
        "source": source,
        "action_type": action_type,
        "goal_uuid": goal_uuid,
        "phase": phase,
        "authorized": authorized,
    })


def bootstrap(gate, now=1.0):
    return gate.accept_protocol(message(0), now)


def authorize(gate, source="nav", sequence=1, now=1.01):
    action_type = (
        "navigate_to_pose" if source == "nav" else "undock_robot"
    )
    return gate.accept_protocol(
        message(
            sequence,
            source=source,
            action_type=action_type,
            goal_uuid=GOAL,
            phase="executing",
            authorized=True,
        ),
        now,
    )


def test_initial_state_is_fail_closed():
    gate = make_gate()

    assert gate.footprint_ready is False
    assert gate.authorized_after_ready is False
    assert gate.output(1.0) == ZERO_TWIST


def test_none_gate_dependency_is_rejected():
    with pytest.raises(ValueError):
        FootprintMotionGateCore(None)


def test_ready_flag_requires_bool():
    gate = make_gate()

    with pytest.raises(ValueError):
        gate.set_footprint_ready(1)


def test_protocol_bootstrap_is_processed_while_footprint_invalid():
    gate = make_gate()

    accepted, source, reason = bootstrap(gate)

    assert accepted is True
    assert source == "none"
    assert reason == "epoch_bootstrapped"
    assert gate.authority.coordinator_epoch == EPOCH
    assert gate.authority.last_sequence == 0
    assert gate.output(1.0) == ZERO_TWIST


def test_authorization_before_readiness_does_not_survive_recovery():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert authorize(gate)[0]
    assert gate.authority.active_source == "nav"

    # A command cannot be admitted while Footprint is invalid.
    assert gate.update_command("nav", NAV, 1.02) is False
    assert gate.output(1.03) == ZERO_TWIST

    # Readiness alone must not activate the earlier authorization.
    assert gate.set_footprint_ready(True) is True
    assert gate.authorized_after_ready is False
    assert gate.output(1.04) == ZERO_TWIST

    # A new protocol sequence is required after readiness.
    assert authorize(gate, sequence=2, now=1.05)[0]
    assert gate.authorized_after_ready is True

    # A new velocity command is also required.
    assert gate.output(1.06) == ZERO_TWIST
    assert gate.update_command("nav", NAV, 1.07) is True
    assert gate.output(1.08) == NAV


@pytest.mark.parametrize(
    "source,command",
    [
        ("nav", NAV),
        ("docking", DOCKING),
    ],
)
def test_nav_and_docking_are_both_gated(source, command):
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert gate.set_footprint_ready(True)
    assert authorize(gate, source=source)[0]

    assert gate.update_command(source, command, 1.02)
    assert gate.output(1.03) == command

    # Closing the common gate blocks both motion sources.
    assert gate.set_footprint_ready(False) is False
    assert gate.output(1.04) == ZERO_TWIST
    assert gate.authorized_after_ready is False


def test_footprint_loss_clears_cached_command_and_requires_reauthorization():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert gate.set_footprint_ready(True)
    assert authorize(gate)[0]

    assert gate.update_command("nav", NAV, 1.02)
    assert gate.output(1.03) == NAV

    # Simulate Footprint timeout or invalid message.
    assert gate.set_footprint_ready(False) is False
    assert gate.output(1.04) == ZERO_TWIST

    # Recovery cannot replay the previous command or authorization.
    assert gate.set_footprint_ready(True)
    assert gate.output(1.05) == ZERO_TWIST
    assert gate.authorized_after_ready is False

    assert authorize(gate, sequence=2, now=1.06)[0]
    assert gate.output(1.07) == ZERO_TWIST

    # Only a newly received command can restore nonzero output.
    assert gate.update_command("nav", NAV, 1.08)
    assert gate.output(1.09) == NAV


def test_repeated_ready_does_not_interrupt_valid_motion():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert gate.set_footprint_ready(True)
    assert authorize(gate)[0]
    assert gate.update_command("nav", NAV, 1.02)

    # A repeated READY observation is not a recovery transition.
    assert gate.set_footprint_ready(True)
    assert gate.authorized_after_ready is True
    assert gate.output(1.03) == NAV


def test_invalid_protocol_message_closes_gate_and_clears_command():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert gate.set_footprint_ready(True)
    assert authorize(gate)[0]
    assert gate.update_command("nav", NAV, 1.02)
    assert gate.output(1.03) == NAV

    accepted, source, reason = gate.accept_protocol(
        "{invalid-json",
        1.04,
    )

    assert accepted is False
    assert source == "none"
    assert reason == "invalid_json"
    assert gate.authorized_after_ready is False
    assert gate.authority.active_source == "none"
    assert gate.output(1.04) == ZERO_TWIST


def test_protocol_replay_protection_survives_footprint_loss():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert authorize(gate)[0]

    original_epoch = gate.authority.coordinator_epoch
    original_sequence = gate.authority.last_sequence

    gate.set_footprint_ready(False)
    gate.set_footprint_ready(True)

    assert gate.authority.coordinator_epoch == original_epoch
    assert gate.authority.last_sequence == original_sequence

    # Replaying the old authorization sequence must still be rejected.
    accepted, source, reason = authorize(
        gate,
        sequence=1,
        now=1.02,
    )

    assert accepted is False
    assert source == "none"
    assert reason == "non_increasing_sequence"
    assert gate.output(1.02) == ZERO_TWIST


def test_none_source_revocation_requires_new_authorization():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert gate.set_footprint_ready(True)
    assert authorize(gate)[0]
    assert gate.update_command("nav", NAV, 1.02)

    revoked = message(
        2,
        source="none",
        action_type="navigate_to_pose",
        goal_uuid=GOAL,
        phase="canceling",
        authorized=False,
    )

    accepted, source, _ = gate.accept_protocol(revoked, 1.03)

    assert accepted is True
    assert source == "none"
    assert gate.authorized_after_ready is False
    assert gate.output(1.04) == ZERO_TWIST

    assert authorize(gate, sequence=3, now=1.05)[0]
    assert gate.output(1.06) == ZERO_TWIST


def test_lease_expiry_closes_post_readiness_authorization():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert gate.set_footprint_ready(True)
    assert authorize(gate)[0]
    assert gate.update_command("nav", NAV, 1.02)
    assert gate.output(1.03) == NAV

    # The lease timeout is 0.5 seconds.
    assert gate.output(1.510001) == ZERO_TWIST
    assert gate.authorized_after_ready is False
    assert gate.authority.active_source == "none"


def test_status_reports_gate_and_authority_conditions():
    gate = make_gate()

    status = gate.status(1.0)
    assert status["footprint_ready"] is False
    assert status["authorized_after_footprint_ready"] is False
    assert status["output_enabled"] is False

    assert bootstrap(gate)[0]
    gate.set_footprint_ready(True)
    assert authorize(gate)[0]
    assert gate.update_command("nav", NAV, 1.02)

    status = gate.status(1.03)
    assert status["footprint_ready"] is True
    assert status["authorized_after_footprint_ready"] is True
    assert status["lease_fresh"] is True
    assert status["input_fresh"] is True
    assert status["output_enabled"] is True

    gate.set_footprint_ready(False)
    status = gate.status(1.04)
    assert status["output_enabled"] is False


def test_status_closes_authorization_after_lease_expiry():
    gate = make_gate()

    assert bootstrap(gate)[0]
    gate.set_footprint_ready(True)
    assert authorize(gate)[0]
    assert gate.update_command("nav", NAV, 1.02)

    status = gate.status(1.510001)

    assert status["lease_fresh"] is False
    assert status["authorized_after_footprint_ready"] is False
    assert status["output_enabled"] is False
    assert gate.output(1.510001) == ZERO_TWIST


def test_same_source_new_goal_requires_new_velocity_command():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert gate.set_footprint_ready(True)
    assert authorize(gate)[0]

    assert gate.update_command("nav", NAV, 1.02)
    assert gate.output(1.03) == NAV

    new_goal = message(
        2,
        source="nav",
        action_type="navigate_to_pose",
        goal_uuid="22222222-2222-4222-8222-222222222222",
        phase="executing",
        authorized=True,
    )

    assert gate.accept_protocol(new_goal, 1.04)[0]

    # The same-source goal transition must discard the old command.
    assert gate.output(1.04) == ZERO_TWIST

    # Only a newly received command can restore output.
    assert gate.update_command("nav", NAV, 1.05)
    assert gate.output(1.06) == NAV


def test_same_goal_heartbeat_does_not_interrupt_motion():
    gate = make_gate()

    assert bootstrap(gate)[0]
    assert gate.set_footprint_ready(True)
    assert authorize(gate)[0]

    assert gate.update_command("nav", NAV, 1.02)
    assert gate.output(1.03) == NAV

    # Same operation, newer sequence: normal heartbeat.
    assert authorize(gate, sequence=2, now=1.04)[0]

    assert gate.authorized_after_ready is True
    assert gate.output(1.05) == NAV
