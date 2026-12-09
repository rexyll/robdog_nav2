import math
import sys
from pathlib import Path

import pytest

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from cmd_vel_authority_core import CmdVelAuthorityCore
from cmd_vel_arbiter_core import ZERO_TWIST


def make_core():
    return CmdVelAuthorityCore(
        input_timeout_sec=0.25,
        lease_timeout_sec=0.5,
    )


NAV = (0.2, 0.0, 0.0, 0.0, 0.0, 0.1)
DOCKING = (0.05, 0.0, 0.0, 0.0, 0.0, -0.1)


def test_initial_state_has_no_authority():
    core = make_core()

    assert core.active_source == "none"
    assert core.is_authorized(1.0) is False
    assert core.output(1.0) == ZERO_TWIST


@pytest.mark.parametrize("source", ["nav", "docking"])
def test_valid_authority_activates_source(source):
    core = make_core()

    assert core.accept_authority(source, 1.0)
    assert core.active_source == source
    assert core.is_authorized(1.1)


def test_nav_command_requires_authority():
    core = make_core()

    core.update_command("nav", NAV, 1.0)
    assert core.output(1.1) == ZERO_TWIST

    core.accept_authority("nav", 1.1)
    core.update_command("nav", NAV, 1.1)

    assert core.output(1.2) == NAV


def test_docking_command_requires_docking_authority():
    core = make_core()

    core.accept_authority("docking", 1.0)
    core.update_command("docking", DOCKING, 1.0)

    assert core.output(1.1) == DOCKING


def test_none_revokes_authority_and_clears_commands():
    core = make_core()

    core.accept_authority("nav", 1.0)
    core.update_command("nav", NAV, 1.0)
    assert core.output(1.1) == NAV

    assert core.accept_authority("none", 1.2)
    assert core.active_source == "none"
    assert core.output(1.2) == ZERO_TWIST


def test_invalid_source_revokes_existing_authority():
    core = make_core()

    core.accept_authority("nav", 1.0)
    core.update_command("nav", NAV, 1.0)

    assert core.accept_authority("teleop", 1.1) is False
    assert core.active_source == "none"
    assert core.output(1.1) == ZERO_TWIST


@pytest.mark.parametrize("bad_time", [
    math.nan, math.inf, -math.inf, None, True, "invalid",
])
def test_invalid_time_revokes_authority(bad_time):
    core = make_core()

    core.accept_authority("nav", 1.0)
    core.update_command("nav", NAV, 1.0)

    assert core.accept_authority("nav", bad_time) is False
    assert core.active_source == "none"
    assert core.output(1.1) == ZERO_TWIST


def test_source_switch_clears_old_commands():
    core = make_core()

    core.accept_authority("nav", 1.0)
    core.update_command("nav", NAV, 1.0)
    assert core.output(1.1) == NAV

    core.accept_authority("docking", 1.2)

    assert core.active_source == "docking"
    assert core.output(1.2) == ZERO_TWIST

    core.update_command("docking", DOCKING, 1.21)
    assert core.output(1.22) == DOCKING


def test_same_source_heartbeat_refreshes_lease():
    core = make_core()

    core.accept_authority("nav", 1.0)
    core.update_command("nav", NAV, 1.0)

    # Refresh the lease while the original velocity command is
    # still within its independent input freshness timeout.
    assert core.accept_authority("nav", 1.1)
    assert core.is_authorized(1.2)
    assert core.output(1.2) == NAV


def test_expired_lease_revokes_and_clears_commands():
    core = make_core()

    core.accept_authority("nav", 1.0)
    core.update_command("nav", NAV, 1.0)

    assert core.is_authorized(1.500001) is False
    assert core.active_source == "none"
    assert core.output(1.500001) == ZERO_TWIST


def test_reauthorization_after_expiry_starts_with_empty_cache():
    core = make_core()

    core.accept_authority("nav", 1.0)
    core.update_command("nav", NAV, 1.0)

    # Lease expires. A new message starts a new authorization epoch.
    assert core.accept_authority("nav", 1.6)
    assert core.active_source == "nav"
    assert core.output(1.6) == ZERO_TWIST

    core.update_command("nav", NAV, 1.61)
    assert core.output(1.62) == NAV


def test_time_reversal_revokes_existing_authority():
    core = make_core()

    core.accept_authority("nav", 10.0)
    core.update_command("nav", NAV, 10.0)

    assert core.accept_authority("nav", 9.9) is False
    assert core.active_source == "none"
    assert core.output(10.0) == ZERO_TWIST


def test_input_command_timeout_still_applies():
    core = make_core()

    core.accept_authority("nav", 1.0)
    core.update_command("nav", NAV, 1.0)

    assert core.output(1.25) == NAV
    assert core.output(1.251) == ZERO_TWIST
    assert core.is_authorized(1.251)


def test_revoke_clears_cache_even_when_already_none():
    core = make_core()

    core.update_command("nav", NAV, 1.0)
    core.revoke()

    core.accept_authority("nav", 1.1)
    assert core.output(1.2) == ZERO_TWIST
