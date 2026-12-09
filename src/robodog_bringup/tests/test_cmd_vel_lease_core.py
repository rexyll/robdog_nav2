import math
from pathlib import Path
import sys

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "scripts")
)

from cmd_vel_lease_core import CoordinatorLeaseCore


def test_initial_lease_is_invalid():
    lease = CoordinatorLeaseCore(0.5)
    assert lease.is_fresh(10.0) is False


def test_heartbeat_activates_lease():
    lease = CoordinatorLeaseCore(0.5)
    assert lease.update_heartbeat(10.0) is True
    assert lease.is_fresh(10.1) is True


def test_lease_is_valid_at_exact_timeout_boundary():
    lease = CoordinatorLeaseCore(0.5)
    lease.update_heartbeat(10.0)
    assert lease.is_fresh(10.5) is True


def test_lease_expires_after_timeout():
    lease = CoordinatorLeaseCore(0.5)
    lease.update_heartbeat(10.0)
    assert lease.is_fresh(10.500001) is False


def test_time_reversal_fails_closed():
    lease = CoordinatorLeaseCore(0.5)
    lease.update_heartbeat(10.0)
    assert lease.update_heartbeat(9.9) is False
    assert lease.is_fresh(9.9) is False


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, None, True])
def test_invalid_heartbeat_is_rejected(value):
    lease = CoordinatorLeaseCore(0.5)
    assert lease.update_heartbeat(value) is False
    assert lease.is_fresh(1.0) is False


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, None, True])
def test_invalid_current_time_fails_closed(value):
    lease = CoordinatorLeaseCore(0.5)
    lease.update_heartbeat(10.0)
    assert lease.is_fresh(value) is False


@pytest.mark.parametrize("timeout", [0.0, -0.1, math.nan, math.inf, -math.inf])
def test_invalid_timeout_is_rejected(timeout):
    with pytest.raises(ValueError):
        CoordinatorLeaseCore(timeout)


def test_reset_invalidates_previous_heartbeat():
    lease = CoordinatorLeaseCore(0.5)
    lease.update_heartbeat(10.0)
    assert lease.is_fresh(10.1) is True

    lease.reset()

    assert lease.last_heartbeat is None
    assert lease.is_fresh(10.1) is False


def test_equal_heartbeat_timestamp_is_allowed():
    lease = CoordinatorLeaseCore(0.5)
    assert lease.update_heartbeat(10.0) is True
    assert lease.update_heartbeat(10.0) is True
    assert lease.is_fresh(10.2) is True
