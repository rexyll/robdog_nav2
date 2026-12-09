import math
import sys
from pathlib import Path

import pytest

SCRIPT_DIR = (
    Path(__file__).resolve().parents[1] / "scripts"
)
sys.path.insert(0, str(SCRIPT_DIR))

from cmd_vel_arbiter_core import CmdVelArbiterCore, ZERO_TWIST


def make_core(timeout=0.25):
    return CmdVelArbiterCore(input_timeout_sec=timeout)


def test_initial_state_fails_closed():
    core = make_core()
    assert core.active_source == "none"
    assert core.output(1.0) == ZERO_TWIST


def test_nav_command_forwarded_when_selected():
    core = make_core()
    command = (0.2, 0.0, 0.0, 0.0, 0.0, 0.1)

    core.set_active_source("nav")
    assert core.update_command("nav", command, 1.0)
    assert core.output(1.1) == command


def test_non_selected_source_is_ignored():
    core = make_core()
    nav = (0.1, 0.0, 0.0, 0.0, 0.0, 0.0)
    docking = (0.0, 0.0, 0.0, 0.0, 0.0, 0.5)

    core.set_active_source("nav")
    core.update_command("nav", nav, 1.0)
    core.update_command("docking", docking, 1.0)

    assert core.output(1.1) == nav


def test_docking_command_forwarded_when_selected():
    core = make_core()
    command = (0.05, 0.0, 0.0, 0.0, 0.0, -0.1)

    core.set_active_source("docking")
    core.update_command("docking", command, 2.0)

    assert core.output(2.1) == command


def test_source_switch_clears_both_command_caches():
    core = make_core()

    nav = (0.2, 0.0, 0.0, 0.0, 0.0, 0.0)
    docking = (0.1, 0.0, 0.0, 0.0, 0.0, 0.2)

    core.set_active_source("nav")
    core.update_command("nav", nav, 1.0)
    core.update_command("docking", docking, 1.0)

    assert core.output(1.1) == nav

    # Switching source must clear both previously cached commands.
    assert core.set_active_source("docking")
    assert core.output(1.1) == ZERO_TWIST

    # A new command from the newly selected source should be accepted.
    core.update_command("docking", docking, 1.2)
    assert core.output(1.21) == docking
def test_timeout_fails_closed():
    core = make_core(timeout=0.25)
    command = (0.2, 0.0, 0.0, 0.0, 0.0, 0.0)

    core.set_active_source("nav")
    core.update_command("nav", command, 1.0)

    assert core.output(1.25) == command
    assert core.output(1.251) == ZERO_TWIST


def test_future_timestamp_fails_closed():
    core = make_core()
    core.set_active_source("nav")
    core.update_command("nav", (0.1,) * 6, 2.0)

    assert core.output(1.9) == ZERO_TWIST


@pytest.mark.parametrize("bad_value", [math.nan, math.inf, -math.inf])
def test_non_finite_input_rejected_and_cache_cleared(bad_value):
    core = make_core()
    command = (0.2, 0.0, 0.0, 0.0, 0.0, 0.0)

    core.set_active_source("nav")
    core.update_command("nav", command, 1.0)
    assert core.output(1.1) == command

    invalid = (bad_value, 0.0, 0.0, 0.0, 0.0, 0.0)
    assert not core.update_command("nav", invalid, 1.2)
    assert core.output(1.21) == ZERO_TWIST


def test_wrong_vector_length_rejected():
    core = make_core()
    core.set_active_source("nav")

    assert not core.update_command("nav", (0.1, 0.2), 1.0)
    assert core.output(1.1) == ZERO_TWIST


def test_invalid_source_rejected():
    core = make_core()

    with pytest.raises(ValueError):
        core.set_active_source("teleop")


def test_invalid_timeout_rejected():
    with pytest.raises(ValueError):
        CmdVelArbiterCore(float("nan"))

    with pytest.raises(ValueError):
        CmdVelArbiterCore(0.0)


def test_clear_command_cache_requires_new_command():
    core = make_core()
    command = (0.2, 0.0, 0.0, 0.0, 0.0, 0.0)

    core.set_active_source("nav")
    core.update_command("nav", command, 1.0)
    assert core.output(1.1) == command

    core.clear_command_cache()
    assert core.output(1.1) == ZERO_TWIST

    # A fresh command is required after cache invalidation.
    core.update_command("nav", command, 1.2)
    assert core.output(1.21) == command
