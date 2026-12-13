import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from footprint_freshness_core import FootprintFreshnessCore


def make_core():
    return FootprintFreshnessCore(timeout_sec=0.5)


def test_initial_state_is_not_ready():
    core = make_core()

    assert core.is_fresh(1.0) is False
    assert core.last_valid_at is None


def test_valid_footprint_establishes_readiness():
    core = make_core()

    assert core.update(True, 1.0) is True
    assert core.is_fresh(1.0) is True
    assert core.is_fresh(1.5) is True


def test_footprint_expires_after_timeout():
    core = make_core()

    core.update(True, 1.0)

    assert core.is_fresh(1.500001) is False
    assert core.last_valid_at is None
    assert core.is_fresh(1.6) is False


def test_invalid_observation_immediately_revokes_readiness():
    core = make_core()

    core.update(True, 1.0)
    assert core.is_fresh(1.1)

    assert core.update(False, 1.2) is False
    assert core.is_fresh(1.2) is False


@pytest.mark.parametrize("invalid_value", [
    None, 0, 1, "true", [], {},
])
def test_non_boolean_validity_is_rejected(invalid_value):
    core = make_core()

    assert core.update(invalid_value, 1.0) is False
    assert core.is_fresh(1.0) is False


@pytest.mark.parametrize("bad_time", [
    None, True, "invalid", math.nan, math.inf, -math.inf,
])
def test_invalid_update_time_fails_closed(bad_time):
    core = make_core()

    core.update(True, 1.0)

    assert core.update(True, bad_time) is False
    assert core.is_fresh(1.1) is False


def test_time_reversal_during_update_revokes_readiness():
    core = make_core()

    core.update(True, 10.0)

    assert core.update(True, 9.9) is False
    assert core.is_fresh(10.1) is False


def test_time_reversal_during_freshness_check_revokes_readiness():
    core = make_core()

    core.update(True, 10.0)

    assert core.is_fresh(9.9) is False
    assert core.is_fresh(10.1) is False


def test_new_valid_footprint_restores_readiness_after_expiry():
    core = make_core()

    core.update(True, 1.0)
    assert core.is_fresh(1.6) is False

    assert core.update(True, 1.7) is True
    assert core.is_fresh(1.8) is True


def test_reset_requires_a_new_valid_observation():
    core = make_core()

    core.update(True, 1.0)
    core.reset()

    assert core.is_fresh(1.1) is False
    assert core.last_valid_at is None


@pytest.mark.parametrize("timeout", [
    0.0, -0.1, math.nan, math.inf, -math.inf, None, "invalid",
])
def test_invalid_timeout_rejected(timeout):
    with pytest.raises(ValueError):
        FootprintFreshnessCore(timeout_sec=timeout)
